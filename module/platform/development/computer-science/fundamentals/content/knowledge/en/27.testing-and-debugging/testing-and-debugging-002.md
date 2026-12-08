# Unit, Integration, System, and Acceptance Testing

## 1. Why are multiple levels of testing needed?

In software development, **testing** is the process of executing or evaluating a system to gather evidence that the software meets its stated requirements while uncovering defects. A test typically specifies **inputs or initial conditions**, **actions to perform**, and **expected results** (test oracle). When actual results differ from expected results, the development team has a basis to investigate defects.

A price-calculation function may return the right result when run in isolation, yet the checkout page still fails because the application persists data incorrectly, fails to reach the payment service, or misunderstands a business rule. Therefore, testing must be performed at different **test levels**, ranging from a small component to the complete product and user objectives.

Four common levels are:

1. **Unit testing:** verifies the behavior of a unit of source code within an appropriately isolated scope.
2. **Integration testing:** verifies that components coordinate and exchange data with one another properly.
3. **System testing:** verifies the behavior of the complete system across end-to-end user flows and required attributes.
4. **Acceptance testing:** determines whether the product meets the agreed acceptance criteria and usage needs.

This is a **classification by testing scope and purpose**. It differs from classifying by what is being tested (functional, performance, security, usability), how it is executed (manual, automated), or source-code visibility (black-box, white-box). For example, at the system level one can test both the ordering flow and response time; at the acceptance level one can use automated scripts or have business users interact directly.

## 2. A running example: an ordering application

Suppose an e-commerce application has the following rules:

- Customers select a product, quantity, and discount code.
- For a product priced at **120,000 VND**, buying **2 items** with a **10%** discount yields an item subtotal of **216,000 VND**; this example does not include shipping fees yet.
- The system must check inventory, save the order, and send a request to the payment gateway.
- An order is only confirmed when required business steps succeed; if payment fails, the application must handle order status appropriately, avoiding false confirmations or incorrect stock deductions.
- Business staff only accept the feature when customers can place orders according to rules and see clear messages.

We can observe the same feature across multiple scopes:

| Test level | Core question | Example in the ordering application |
| --- | --- | --- |
| Unit | Does a function/class compute correctly? | The pricing function returns **216,000 VND** for the given inputs. |
| Integration | Do components coordinate properly? | The order processor writes the right total to the database and can read it back. |
| System | Does the complete flow work? | A customer places an order via UI/API, completes sandbox payment, and gets the accurate order status. |
| Acceptance | Does the behavior match business needs? | The product owner confirms discount policy, error reporting, and order confirmation conditions meet agreed criteria. |

Testing levels **complement** each other. A bug may only appear when multiple components are wired together, and a technically sound system might still fail to meet real-world needs.

## 3. Unit testing

### 3.1. Goals and boundaries

The unit under test is usually a function, method, class, or small module with well-defined behavior. Unit testing focuses on logic and boundary cases; it seeks to limit dependencies on networks, system clocks, filesystems, databases, or external services so tests run fast and produce deterministic results.

For instance, a pricing function only needs price, quantity, and discount rate. There is no need to open a browser, log in, or call a payment gateway to verify that calculation.

### 3.2. Python example with `unittest`

To avoid binary floating-point representation errors when representing money, the example uses `Decimal`:

```python
from decimal import Decimal
import unittest


def tinh_tien_hang(don_gia: Decimal, so_luong: int,
                   ty_le_giam: Decimal) -> Decimal:
    if don_gia < 0:
        raise ValueError("Unit price cannot be negative")
    if so_luong <= 0:
        raise ValueError("Quantity must be greater than 0")
    if not Decimal("0") <= ty_le_giam <= Decimal("1"):
        raise ValueError("Discount rate must be between 0 and 1")

    tong = don_gia * so_luong * (Decimal("1") - ty_le_giam)
    return tong.quantize(Decimal("0.01"))


class TestTinhTienHang(unittest.TestCase):
    def test_giam_muoi_phan_tram(self):
        self.assertEqual(
            tinh_tien_hang(Decimal("120000"), 2, Decimal("0.10")),
            Decimal("216000.00"),
        )

    def test_khong_giam_gia(self):
        self.assertEqual(
            tinh_tien_hang(Decimal("50000"), 1, Decimal("0")),
            Decimal("50000.00"),
        )

    def test_so_luong_khong_hop_le(self):
        with self.assertRaises(ValueError):
            tinh_tien_hang(Decimal("120000"), 0, Decimal("0.10"))

    def test_ty_le_giam_vuot_muc(self):
        with self.assertRaises(ValueError):
            tinh_tien_hang(Decimal("120000"), 2, Decimal("1.1"))


if __name__ == "__main__":
    unittest.main()
```

Each `test_...` method has a specific scenario and expected result. The example can be saved as `test_tinh_tien.py` and run with `python -m unittest test_tinh_tien.py`. In a real system, rounding rules and currency units must follow business specifications; using two decimal places here is purely illustrative.

### 3.3. Choosing effective test cases

Instead of testing only the happy path, consider:

- **Equivalence partitioning:** valid quantities (1, 2, 3, ...) and invalid ones (0, negative numbers).
- **Boundary values:** discount rates at `0`, `1`, and immediately outside the valid interval.
- **Error paths:** invalid parameters must raise controlled errors.
- **Invariants:** given non-negative/valid price and quantity, item subtotal must not be negative; as the discount rate increases, the total must not increase if other factors remain fixed.

When a unit depends on another service, that service can be replaced by a **test double** such as a stub or mock to produce controlled responses. For example, simulating a failed payment response to verify order state-transition logic. However, a test using only mocks **does not prove** that communication with the real payment service is accurate; that responsibility belongs to integration testing or contract testing.

**Strengths:** fast execution, easy fault localization, supports code changes and refactoring. **Limitations:** cannot automatically detect configuration errors, protocol mismatches, database query bugs, or multi-module interaction issues.

## 4. Integration testing

### 4.1. Goals and common risks

Integration testing focuses on **communication boundaries**: data structures, parameters, call ordering, transactions, message formats, access permissions, configuration, and error handling. Components that work properly in isolation can still fail when combined.

Examples of integration points in the sales application:

1. Order processing layer ↔ database access layer.
2. Ordering API ↔ inventory service.
3. Payment service ↔ external payment gateway.
4. Order service ↔ message queue for sending notifications.

Integration testing can proceed pair-by-pair or in small component groups, then expand gradually. For distributed systems, one also needs to account for timeouts, retries, idempotency (repeating a request causes no unintended side effects), and whether data reaches eventual consistency.

### 4.2. SQLite integration example

The following example actually executes SQL statements over a SQLite connection, unlike merely mocking an `INSERT` call:

```python
from decimal import Decimal
import sqlite3
import unittest


def luu_don_hang(conn, ma_don: str, tong: Decimal):
    with conn:
        conn.execute(
            "INSERT INTO don_hang (ma_don, tong) VALUES (?, ?)",
            (ma_don, str(tong)),
        )


def doc_tong_tien(conn, ma_don: str):
    row = conn.execute(
        "SELECT tong FROM don_hang WHERE ma_don = ?", (ma_don,)
    ).fetchone()
    return Decimal(row[0]) if row else None


class TestLuuDonHang(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute(
            "CREATE TABLE don_hang (ma_don TEXT PRIMARY KEY, tong TEXT NOT NULL)"
        )

    def tearDown(self):
        self.conn.close()

    def test_ghi_va_doc_lai(self):
        luu_don_hang(self.conn, "DH001", Decimal("216000.00"))
        self.assertEqual(
            doc_tong_tien(self.conn, "DH001"), Decimal("216000.00")
        )

    def test_khong_cho_trung_ma_don(self):
        luu_don_hang(self.conn, "DH001", Decimal("216000.00"))
        with self.assertRaises(sqlite3.IntegrityError):
            luu_don_hang(self.conn, "DH001", Decimal("100000.00"))


if __name__ == "__main__":
    unittest.main()
```

Here the test confirms that the application layer and the database agree on tables, columns, conventional data types, SQL queries, and primary key constraints. However, SQLite `:memory:` **does not fully substitute** for the production database management system: SQL syntax, transaction mechanics, concurrent access, and data-type behavior can differ. For database-dependent risks, additional tests using the same database engine and a version close to the deployment environment should be included.

### 4.3. Designing integration test cases

A good integration case clearly identifies which components are **real**, which are simulated, and which interface is being verified. Valuable scenarios include:

- Valid data: the application writes total amount and status, and querying reads them back accurately.
- Contract mismatch: a partner omits a required field or changes a data type.
- Connection failure: the database or service times out, and the application returns a controlled error.
- Duplicate calls: a payment webhook is resent, and the system does not record the payment twice.
- Mid-process failure: saving the order succeeds, but updating inventory fails; the system rolls back or compensates according to design.

If external dependencies are hard to control, the team can use a sandbox environment or a substitute with an explicit contract. Test doubles help control rare scenarios, yet some tests with real interactions remain necessary to catch compatibility defects.

## 5. System testing

### 5.1. Testing the software as a complete product

System testing verifies whether a fully integrated system operates according to specification. Observation points are usually **public interfaces** such as web pages, mobile apps, or APIs; tests can exercise many internal components without the tester calling individual functions directly.

An end-to-end ordering scenario might be:

1. Prepare a test account, a product with at least two units in stock, and a 10% discount code.
2. Log in and add two items priced at 120,000 VND to the cart.
3. Apply the discount code and confirm the item subtotal shown is 216,000 VND (shipping fees checked separately per requirements).
4. Submit the order; use the payment gateway in sandbox mode to complete a test payment.
5. Verify the order has a unique ID, correct status, accurate item breakdown, and inventory updated per system rules.
6. Revisit order history to confirm the state is durably persisted.

A system test case can also be a **negative case**: payment is declined, the user sees an understandable message, and the order does not transition to paid status. Preparing preconditions and specifying observable outcomes make the test repeatable.

### 5.2. System testing is not just clicking through the UI

System testing can include **non-functional** attributes:

| Attribute | Question to verify | Example of measurable criteria |
| --- | --- | --- |
| Performance | Does the system handle expected load? | Most ordering requests in a defined load scenario complete under an agreed threshold. |
| Security | Can users bypass authorization? | Account A cannot read Account B's private orders. |
| Resilience | How does the system handle component failures? | Payment connection loss does not produce falsely confirmed orders. |
| Usability | Can users understand and complete tasks? | The ordering flow shows clear error messages and instructions to fix input. |
| Compatibility | Does the product run in target environments? | Supported browsers, screen sizes, and versions work correctly. |

Quantitative thresholds must come from specific requirements; illustrative numbers should not be treated as universal standards for every system.

### 5.3. Environment and data

System test results are only meaningful when test conditions are well-known: application version, configuration, input data, database version, related services, and bug reproducibility. A **staging** environment closer to production is more useful, though it need not match identically. Strictly avoid processing real payments or accidentally sending test data to real users.

**Strengths:** uncovers end-to-end flow bugs, authorization issues, configuration flaws, and real-world behavior. **Limitations:** slower execution, harder root-cause isolation when many components participate; UI-based tests can easily become unstable if dependent on timing or shared data.

## 6. Acceptance testing

### 6.1. Who decides a feature passes?

Acceptance testing answers the question: **does the product meet the criteria to be accepted?** These criteria may be defined beforehand by the customer, product owner, business users, or an authorized body. This is a difference in **evaluation objective**, not necessarily technical scale: an acceptance test can also run through the full-system interface.

For example, the system computes prices accurately per the programmed formula, yet real business rules require **disallowing discount codes on a certain product group**. If that rule was not implemented, unit or system tests following the old specification may all pass, while an acceptance test against the new business criteria still fails.

Common forms include:

- **UAT (User Acceptance Testing):** users or business representatives evaluate real-world tasks.
- **Operational acceptance testing:** evaluates operational readiness such as monitoring, backups, recovery, and deployment support.
- **Alpha/Beta testing:** trials with selected user groups under appropriate conditions and stages.

Not every organization uses all of these forms, and having acceptance testing **does not automatically guarantee** the system is bug-free.

### 6.2. Writing clear criteria with Given–When–Then

Good acceptance criteria must be observable and verifiable. Example:

```gherkin
Feature: Apply discount when placing an order

Scenario: Customer gets 10% off item subtotal
  Given product A is priced at 120000 VND with 5 items in stock
  And code SALE10 is valid for 10% off product A
  When the customer buys 2 units of product A and applies SALE10
  Then the item subtotal before shipping is 216000 VND
  And the confirmation screen displays the applied discount code

Scenario: Expired discount code
  Given code SALE10 has expired
  When the customer enters code SALE10
  Then the system reports that the code has expired
  And the total is not discounted by that code
```

**Given** describes initial conditions; **When** describes the action; **Then** describes observable outcomes. Gherkin syntax creates a clear structure for collaboration across business, testing, and engineering. It only becomes an automated test when backed by tooling and corresponding step definitions; writing Gherkin does not automatically execute tests.

Before sign-off, stakeholders need to agree on **test targets, test data, pass/fail criteria, acceptable defect scope, and who approves**. If a criterion is vague such as "the checkout page must be fast," clarify it into specific measurable conditions and load targets.

## 7. Comparing the four test levels

| Criterion | Unit | Integration | System | Acceptance |
| --- | --- | --- | --- | --- |
| Focus | Component logic | Interaction between components | Behavior of the fully assembled product | Degree of meeting agreed expectations |
| Typical scope | Function, class, module | Two or more components | Complete application/system | Business scenarios, acceptance conditions |
| External dependencies | Usually isolated | Some real dependencies | Close to real deployment | Per acceptance scenario and chosen environment |
| Typical speed | Fast | Medium | Usually slower | Depends on organization/execution method |
| On failure | Usually easy to localize | Trace along integration interfaces | May require multiple logs/traces | Compare criteria against behavior |
| Participants | Primarily developers | Developers, QA | QA, test engineers, developers | Business stakeholders, user representatives, QA, product |

The characteristics in the table are tendencies, **not absolute rules**. A unit test can run slowly if poorly designed; an acceptance test can be fully automated and run frequently. Do not determine test levels solely by framework or tool names.

### From small to large: fault-localization ability and execution cost

```mermaid
flowchart TB
    U["Unit: small logic, fast feedback"]
    I["Integration: contracts and data flows"]
    S["System: end-to-end behavior"]
    A["Acceptance: business criteria"]
    U --> I --> S --> A
```

The diagram illustrates **broadening observation scope**, rather than implying every project must execute strictly in linear order or that a higher-level test always replaces lower-level ones. In practice, teams may write acceptance criteria first (acceptance test–driven development) and then implement unit tests to guide the code.

## 8. Coordinating test levels in the development workflow

A reference workflow for the ordering feature:

1. **Clarify requirements and risks.** Lock down pricing policies, discounts, inventory, and payment states; define acceptance criteria with business owners.
2. **Write and run unit tests.** Verify calculations, validation rules, state transitions, and boundary cases on every code change.
3. **Run integration tests.** Verify SQL, inter-service APIs, events, transactions, and behavior when dependencies fail.
4. **Run system tests.** Deploy the candidate build to a controlled test environment; execute full flows and check key non-functional requirements.
5. **Perform acceptance testing.** Compare outcomes against agreed criteria and record unmet items; responsible stakeholders decide acceptance status.
6. **Maintain regression tests.** When fixing bugs or adding features, rerun related tests to detect broken existing behavior.

In CI/CD, teams often run many unit tests on every code change, run integration tests at key checkpoints, and run a set of critical automated system/acceptance tests before deployment. The **test pyramid** model encourages having many small, fast tests and fewer expensive end-to-end tests; exact ratios depend on architecture, risk, and maintenance cost, with no single formula fitting every project.

### 8.1. Risk-based test suite design

It is impossible to test every input combination. Prioritize high-impact functionality: money, user data, authorization, data safety, and frequently changing integration points. For each requirement, ask:

- Where would a failure cause the most severe consequences?
- Are there boundary cases, negative conditions, or state transitions easily overlooked?
- At which level should verification occur to catch errors earliest while keeping evidence reliable?
- Is an additional higher-level test needed to cover real interactions?

For example, discount math should be heavily tested at the unit level, while end-to-end checkout correctness still requires controlled integration and full-flow tests.

### 8.2. Avoiding unstable tests

A **flaky test** is a test that alternates between passing and failing even though the application code and test intent have not changed. Common causes include shared data modified by another test, reliance on current clock time, execution ordering, fixed wait durations, unstable networks, and random outputs.

Common mitigations: isolate data per case, prepare and clean up data deterministically, control time when needed, assign unique identifiers, wait for actual conditions instead of fixed `sleep` calls, and capture logs/traces to identify root causes. **Never simply delete a repeatedly failing test** before understanding the underlying issue.

### 8.3. Interpreting test results accurately

- **Pass:** the checked condition passed under that environment and dataset; it does not claim the entire software is bug-free.
- **Fail:** there is a deviation from expectations or a setup error needing analysis; distinguish product bugs from defects in the test or environment itself.
- **Skipped/Blocked:** the test was not executed or could not complete; must not be counted as evidence that the feature works.
- **Code coverage:** the percentage of code executed by tests; high coverage does not guarantee strong assertions, alignment with requirements, or full boundary coverage.

A useful bug report should include version, environment, input data, reproduction steps, expected result, actual result, and appropriate logs or screenshots. Once fixed, add a regression case at the lowest level that reliably catches the bug, then run higher levels as needed to verify interactions.

## 9. Misconceptions to avoid

**"Unit tests are green, so the system is definitely correct."** False: isolated tests do not guarantee database interactions, protocols, or configuration.

**"Integration tests only test APIs."** False: database connections, queues, filesystems, libraries, and cross-module exchanges can all be integration targets.

**"System tests and acceptance tests are always two different technical pipelines."** Not necessarily: the same ordering scenario can serve as both a system test and acceptance evidence; the difference lies in **the goal and who decides the pass criteria**.

**"The more UI tests, the better."** Not necessarily: UI tests are expensive to run and maintain. Test logic at lower levels when possible, then add end-to-end scripts for high-risk journeys.

**"100% coverage means zero bugs remain."** False: coverage shows which code executed under a metric, not whether the datasets and assertions are adequate.

## 10. Knowledge self-check

1. A discount-code function returns the wrong result when quantity equals 0. At which level should this be caught first, and why?
2. The order persistence class works in isolation but breaks because a database column was renamed. Which test level is best suited to catch this early?
3. A customer places an order successfully in the browser, but the order status disappears after refreshing the page. Describe a system test to reproduce this.
4. The application computes prices accurately per the coded formula, yet the formula does not match the discount policy approved by the customer. What kind of test evidence detects this discrepancy?
5. If 100 unit tests pass and 3 system tests fail intermittently, should those 3 tests be deleted to keep the pipeline green? Which causes would you check first?

**Hints:** (1) unit, because it is an input logic defect; (2) integration, because it involves the database contract; (3) place the order, then reload or query history to check persisted state; (4) acceptance testing criteria; (5) no, investigate shared data, asynchronous synchronization, environment dependencies, and test stability.

## 11. Conclusion

Unit testing verifies small logic with fast feedback; integration testing checks communication and data between components; system testing observes the behavior of the fully assembled product; acceptance testing evaluates fulfillment of usage and business criteria. Combining levels according to **risk, technical boundaries, and evaluation purpose**, together with reproducible test data and clear expected results, builds far more trustworthy quality evidence than relying on any single type of test.
