# © 2015 ACSONE SA/NV (<http://acsone.eu>)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo.exceptions import UserError
from odoo.tests import Form
from odoo.tests.common import TransactionCase
from odoo.tests import tagged


@tagged('post_install', '-at_install')
class TestPosCashMoveReason(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.PosSession = cls.env["pos.session"]
        cls.WizardReason = cls.env["wizard.pos.move.reason"]
        cls.AccountMoveLine = cls.env["account.move.line"]

        cls.company = cls.env.company
        # Data of the tests (the OCA demo data is not available in databases without demo data)
        cls.cash_journal = cls.env["account.journal"].search(
            [("type", "=", "cash"), ("company_id", "=", cls.company.id)], limit=1
        ) or cls.env["account.journal"].create(
            {"name": "Cash test", "code": "CSHT", "type": "cash", "company_id": cls.company.id}
        )
        cls.config = cls.env["pos.config"].create({"name": "Cash move reason POS"})
        cls.expense_account = cls.env["account.account"].create(
            {"name": "Bank deposit", "code": "PCMR01", "account_type": "asset_current"}
        )
        cls.deposit_reason = cls.env["pos.move.reason"].create(
            {
                "name": "Bank Deposit",
                "is_income_reason": False,
                "is_expense_reason": True,
                "expense_account_id": cls.expense_account.id,
                "journal_ids": [(6, 0, cls.cash_journal.ids)],
                "company_id": cls.company.id,
            }
        )

    def test_onchange_expense_reason(self):
        move_reason_form = Form(self.deposit_reason)
        move_reason_form.is_expense_reason = True
        move_reason_form.save()
        self.assertTrue(self.deposit_reason.expense_account_id)

    def test_take_money(self):
        # Open New Session
        self.config._action_to_open_ui()
        session = self.PosSession.search(
            [("state", "=", "opening_control"), ("config_id", "=", self.config.id)]
        )

        # Take money to put in Bank
        wizard = self.WizardReason.with_context(
            active_id=session.id, default_move_type="expense"
        ).create(
            {
                "move_reason_id": self.deposit_reason.id,
                "journal_id": self.cash_journal.id,
                "session_id": session.id,
                "amount": 500,
                "name": "Test Bank Deposit",
            }
        )
        wizard.onchange_reason()
        wizard.apply()
        session.action_pos_session_closing_control()

        # I get all move lines of this statement
        move_line = self.env["account.move.line"].search(
            [
                ("account_id", "=", self.deposit_reason.expense_account_id.id),
                ("debit", "=", 500.0),
                ("move_id", "in", session.statement_line_ids.mapped("move_id").ids),
            ]
        )
        # I check the created move line from the cash in
        self.assertEqual(len(move_line), 1)

    def test_take_invalid_amount(self):
        # Open New Session
        self.config._action_to_open_ui()
        #
        session = self.PosSession.search(
            [("state", "=", "opening_control"), ("config_id", "=", self.config.id)]
        )
        # Enter Invalid money
        with self.assertRaises(UserError):
            self.WizardReason.with_context(
                active_id=session.id, default_move_type="expense"
            ).create(
                {
                    "move_reason_id": self.deposit_reason.id,
                    "journal_id": self.cash_journal.id,
                    "amount": -100,
                    "session_id": session.id,
                    "name": "Test Deposit",
                }
            )

    def test_button_put_money(self):
        self.config._action_to_open_ui()
        session = self.PosSession.search(
            [("state", "=", "opening_control"), ("config_id", "=", self.config.id)]
        )
        wiz = session.button_move_income()
        self.assertEqual(wiz["context"]["default_move_type"], "income")
