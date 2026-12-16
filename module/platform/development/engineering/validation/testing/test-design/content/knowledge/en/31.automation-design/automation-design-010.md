# Preserving Business Intent When Translating Test Cases to Code

Automating a test case is not merely rewriting test steps in a programming language. When translating a test case into code, the author must preserve what the test was designed to prove: which business rule is under test, which input conditions activate the rule, what counts as the right outcome, and what evidence suffices for a conclusion. Automating only the interactions while dropping the original intent yields scripts that run steadily yet no longer protect the requirement.

For example, a test case specifies that members receive a discount when the order total reaches a minimum threshold. A script that simply opens checkout, clicks a button, and checks for a success message fails to prove the discount rule works. The script must create the right customer type, hit the threshold total, execute checkout, and verify the applied amount or discount. When the implementation shifts from a pricing function to a separate service or database query, the test must still verify the exact same business rule.

Within **VALIDATION_TESTING_TEST_DESIGN**, the objective is turning requirements and business rules into test cases with inputs, expected results, and traceability. This article explains how to preserve that intent when translating test cases into automated code: maintaining requirement links, data, conditions, oracles, and outcomes; selecting the right test level; writing meaningful assertions; and structuring tests to stay maintainable across implementation changes.

## 1. Business Intent Must Survive the Entire Translation Chain

A test case exists to check something specific. When automated, that intent must survive in the test name, prepared data, executed action, and assertions.

The translation chain should look like this:

~~~text
Requirement / business rule
        |
        v
Risk and test condition
        |
        v
Test case: precondition + input + steps + expected result
        |
        v
Automation: fixture + action + oracle/assertions
        |
        v
Execution evidence + traceability
~~~

Every transition can lose information if left implicit. Examples:
- The requirement specifies a total at or above a threshold, yet the test case only writes "eligible order."
- The test case specifies an expected 10% discount, yet the script only checks HTTP 200.
- The script creates a default customer without verifying the customer is a member.
- The test passes because a mock returns the expected result directly while production logic computes it wrong.
- The test gets renamed or moved and loses its link to the original requirement.

To avoid these issues, preserve at least five elements: **business intent, triggering conditions, discriminating data, action, and oracle**.

## 2. Distinguishing Business Intent from Implementation Details

Business intent describes the outcome a user or system must receive. Implementation details describe how the code achieves that outcome. Automated tests should verify intent at an appropriate boundary unless the test's explicit goal is checking a technical detail.

Example rule: "An active member's order receives a 10% discount when the pre-discount merchandise subtotal is 500,000 VND or more."

Business intent:
- Buyer must be an active member.
- The subtotal evaluated is the pre-discount merchandise subtotal.
- The 500,000 VND threshold is inclusive.
- Discount rate is 10% per defined rounding rules.
- Ineligible buyers receive no discount.

Implementation details might be:
- A function named `calculateMemberDiscount`.
- A `membership_tier` table.
- A cache storing membership status.
- A separate pricing service.
- An SQL expression or specific code block.

If a test checks only that `calculateMemberDiscount` was called, it couples to the implementation and breaks on refactoring even when behavior remains right. If the requirement genuinely mandates calling that function as an integration contract, document why. For business tests, verify observable outcomes such as discount amount, final total, or order status.

### 2.1. What to Verify at Each Level

| Test level | Appropriate evidence | What not to infer |
|---|---|---|
| Unit | Business logic output under controlled inputs | Whole API or real database integrates properly |
| Component / service | Component behavior via public interface | Real provider shares the exact contract |
| API integration | Requests, responses, persisted state, boundary contracts | User interface works properly |
| UI / end-to-end | User flows and final displayed outcomes | All internal logic branches are covered |
| Contract | Both sides honor schema and communication rules | All operational properties of dependency hold |
| Performance / reliability | Metrics under defined workload and environment | Business correctness if correctness assertions are absent |

Pick the test level matching what needs proving. Do not push every rule into UI tests, nor rely on unit tests to draw conclusions about real database transactions.

## 3. Preserving Test Case Structure in Code

A test case should map to corresponding parts in automation:

| Test case element | Representation in automated code |
|---|---|
| Test ID | ID in test name, tag, or metadata |
| Requirement ID | Link, annotation, tag, or traceability field |
| Objective | Test name describing the verified behavior |
| Preconditions | Fixtures, setup, or initial state |
| Input data | Factories, builders, data tables, or parameters |
| Execution steps | API calls, UI actions, or domain operations |
| Expected result | Assertions and oracles |
| Cleanup | Teardown or fixture finalizers |
| Evidence | Reports, logs, traces, artifacts, and test results |

Not all metadata needs encoding directly into function names. Requirement IDs can live in test management tools or annotations. What matters is tracing from a failed test back to the requirement and from a requirement to the tests protecting it.

### 3.1. Test Names Express Purpose Clearly

Good test names state condition and expected outcome. Examples:

- `member_order_at_minimum_threshold_receives_discount`
- `guest_order_at_same_threshold_receives_no_member_discount`
- `expired_coupon_is_rejected_without_changing_order_total`
- `duplicate_payment_request_does_not_create_second_charge`

Avoid generic names like:
- `test_checkout`
- `test_api_success`
- `test_discount`
- `test_case_01`

Test names do not replace requirements, yet help readers grasp which behavior a test guards without reading the whole implementation.

## 4. Preserving Conditions and Discriminating Data

Test data must make the rule under test distinguishable. If data fails to exercise the business branch, tests can pass without verifying anything meaningful.

In the member discount example, distinguish:
- Member vs. guest.
- Subtotal just below threshold.
- Subtotal exactly at threshold.
- Subtotal just above threshold.
- Expired or inactive member if the rule checks status.
- Combined coupons or promotions if within scope.

Data table:

| Test ID | Customer type | Membership | Eligible subtotal | Expected discount |
|---|---|---|---:|---:|
| DISC-01 | Member | Active | 499.999 | 0 |
| DISC-02 | Member | Active | 500.000 | 10% |
| DISC-03 | Member | Active | 500.001 | 10% |
| DISC-04 | Guest | None | 500.000 | 0 |
| DISC-05 | Member | Expired | 500.000 | 0 |

This dataset distinguishes boundaries, actors, and statuses. If every test used an active member with a 600,000 VND subtotal, tests would never catch changing greater-than-or-equal to strictly greater-than.

### 4.1. Never Let Fixtures Silently Alter Conditions

Fixtures or factories must build the exact state required by the test. If a factory applies active membership by default, a guest test may accidentally become a member test. If a factory computes expiry dates from the current clock, outcomes may shift depending on execution date.

Best practices:
- Explicitly declare attributes that drive behavior.
- Use defaults only for attributes unrelated to the test goal.
- Allow overriding boundary fields.
- Use fixed clocks for time-based rules.
- Document where data is created and how cleanup works.
- Avoid sharing mutable fixtures across parallel tests without isolation.

## 5. Writing Assertions That Check Business Outcomes

Assertions are where automation proves whether the test case passes or fails. Weak assertions let tests pass even when rules are broken.

Weak assertion examples:
- Response has status 200.
- Page contains the word "Success."
- Function throws no exception.
- At least one row exists in the database.

These checks may be necessary yet are insufficient to prove discount rules. Stronger assertions:
- Discount amount equals the value calculated per rules.
- Final total equals subtotal minus discount plus fees per contract.
- Order references the exact customer and membership.
- Guests receive no member discount.
- No discount record is created when conditions are unmet.

### 5.1. Translation Example from Test Case to Code

Test case:
- ID: DISC-02
- Requirement: REQ-PRICE-014
- Precondition: customer is an active member.
- Input: subtotal 500,000 VND.
- Action: calculate pricing or create order.
- Expected: 10% discount; final total reflects discount per rounding rules.

Pseudocode:

~~~python
from decimal import Decimal

def test_active_member_receives_discount_at_minimum_threshold():
    customer = customer_factory(membership="ACTIVE")
    cart = cart_factory(customer=customer, subtotal=500_000)

    result = pricing_service.calculate(cart)

    assert result.discount_rate == Decimal("0.10")
    assert result.discount_amount == 50_000
    assert result.final_total == expected_total(
        subtotal=500_000,
        discount=50_000,
        fees=result.fees,
    )
~~~

Function, factory, and service names are illustrative. Tests should use public interfaces matching the layer under test. What matters is that data surfaces the conditions and assertions verify business-meaningful outcomes.

For money and calculation rates, avoid binary floating-point numbers for exact comparisons. Store money as integers in the currency's minor unit or use decimals with defined precision. Expected values must be calculated independently per requirement rounding rules; never call the production function itself to generate expected results.

### 5.2. Invariant-Based Assertions

Some tests need to verify more than responses:
- One idempotency key creates only one payment.
- Total debits equal total credits.
- Reservations never exceed capacity.
- A `SUCCEEDED` job has an accessible result.
- A successfully updated record increments version per contract.

In those cases, check state or ledgers at the right data source. Avoid checking only mock calls when invariants live in real persistence or side effects.

## 6. Avoiding Tests That Simply Mirror Implementation

Tests overly tied to internals are called brittle or implementation-coupled. They break when functions are renamed, class structures shift, or algorithms change even while external behavior holds steady.

Warning signs:
- Asserting private method call order without a contract requirement.
- Inspecting private variables or unpublished object internals.
- Mocking nearly every collaborator so the test barely executes real logic.
- Verifying a function was called instead of verifying business outcomes.
- Snapshotting entire responses without separating contract fields from volatile metadata.
- Asserting exact SQL statements when the goal is a business rule.

Not every interaction assertion is wrong. For adapters, event publishers, or boundaries, confirming that the right request/command was sent can be valid. Ask: if the implementation is refactored without changing contracts or behavior, should this test keep passing? If yes, assertions should focus on contracts or observable outcomes.

### 6.1. Before and After Example

Implementation-coupled test:

~~~python
def test_discount_uses_member_helper():
    cart = eligible_cart()
    pricing_service.calculate(cart)

    member_helper.apply_discount.assert_called_once()
~~~

Business-intent-preserving test:

~~~python
def test_eligible_member_order_has_ten_percent_discount():
    cart = eligible_member_cart(subtotal=500_000)

    result = pricing_service.calculate(cart)

    assert result.discount_amount == 50_000
    assert result.final_total == 450_000
~~~

The latter keeps passing if the implementation moves to a rule engine, query, or different pure function as long as results match. If fees or rounding rules exist, expected final total must account for the full contract rather than omitting them as in this minimal example.

## 7. Using Test Doubles Without Losing Meaning

Stubs, mocks, and fakes help isolate tests, yet can cause tests to validate their own assumptions. If a mock payment provider always returns `SUCCESS`, the test proves the service handles `SUCCESS` responses; it does not prove outbound requests match the contract or that the real provider accepts them.

Divide responsibilities:
- Unit tests: double dependencies to verify logic against controlled outcomes.
- Contract tests: verify schemas, request/response structures, or event contracts.
- Integration tests: use real dependencies or compatible environments to verify required semantics.
- End-to-end tests: verify select high-value business flows across multiple boundaries.

### 7.1. When Are Mocks Appropriate?

Mocks fit when:
- Verifying component handling of rare, reproducible faults.
- Dependencies are costly or unstable and the goal is strictly internal logic.
- Controlling timing or outcomes to exercise a specific branch.
- Verifying an explicit interaction contract.

Mocks are insufficient to prove:
- Real database transactions, locks, or constraints.
- Broker redelivery and acknowledgment semantics.
- Authentication or serialization with real providers.
- Cross-system idempotency.
- Actual consistency and side effects.

### 7.2. Never Mock the Oracle Itself

If a test case requires verifying final balance in the database, never mock the repository to return the expected balance and assert that same value. The test would not verify the system persisted anything accurately. Oracles must remain independent of the logic under test at the appropriate layer.

## 8. Selecting the Right Automation Layer

Each layer carries different cost, speed, and evidence scope.

| Layer | Appropriate target | Example |
|---|---|---|
| Unit | Pure rules, partitions, boundaries, decisions | Calculating discount at threshold |
| Component/service | Service behavior with controlled collaborators | Expired coupon rejected |
| API integration | Contracts, validation, auth, persistence | Create order and read back status |
| UI | Key user interaction flows | Customer checks out and sees exact total |
| E2E | Select high-value cross-system journeys | Place order, sandbox pay, receive confirmation |
| Performance | NFRs under workload | p95 and throughput at target load |

Do not automate every combination through the UI. Rules with wide data classes belong in unit/service/API tests; UI tests focus on journeys and key integration points. One E2E test catches cross-system issues, yet rarely replaces dozens of focused tests with crisp oracles.

## 9. Keeping Tests Independent, Deterministic, and Reproducible

Automated tests must produce stable results when re-run under identical conditions. Tests relying on shared data, real clocks, execution order, or uncontrolled services turn flaky.

Principles:
- Every test prepares its own required state.
- Never depend on earlier tests running first.
- Use unique identifiers or dedicated namespaces.
- Reset or clean up data after tests.
- Fix clocks when testing expiration dates, deadlines, or schedules.
- Control concurrency with barriers/hooks instead of sleeps.
- Wait on bounded conditions rather than arbitrary delays.
- Limit test retries so defects are never masked.
- Separate tests with external side effects from frequent suites if necessary.

### 9.1. Do Not Hide Bugs with Test Runner Retries

A flaky test can be configured to retry to cut false alarms, yet retries never make a test trustworthy. If a test passes on the second try, record the initial failure and investigate root causes. Notably, retrying tests with side effects can create duplicate data or transactions.

## 10. Automating Test Design Techniques

Test design techniques must retain their meaning when turned into parameterized or data-driven tests.

### 10.1. Equivalence Partitioning

Each equivalence class needs a fitting representative. Do not create near-identical tests adding no new coverage; conversely, do not merge classes with different expected outcomes.

Examples:
- Active member.
- Guest.
- Expired member.
- Locked customer.

Data tables work well, provided each row carries a name or ID so failures identify the affected class.

### 10.2. Boundary Value Analysis

Keep values just below, at, and just above boundaries. Never round or cast values inside factories so much that distinct boundary points collapse into the same value.

Example with 500,000 threshold:
- 499,999.
- 500,000.
- 500,001.

If currency precision or rounding rules differ, use the smallest valid unit and derive expected outcomes per contract.

### 10.3. Decision Tables

Each rule combination translates into a test row with clear conditions and actions. Never write tests named after rules while omitting condition combinations.

### 10.4. State Transitions

Each transition needs pre-state, event, guard, and post-state. Automation must verify persisted or observable state after the event rather than merely verifying a handler was called.

### 10.5. Risk-Based Testing

Retain risk metadata to prioritize tests:
- Impact if rule breaks.
- Likelihood of condition.
- Exposure and detectability.
- Appropriate test layer.
- CI/release execution cadence.

Never delete high-risk tests merely because they are slow or hard to automate; find the right layer and explicitly record any evidence gaps.

## 11. Test Data and Fixtures Must Reflect Intent

Test data is part of the test specification. If fixtures fail to surface critical conditions, readers struggle to see what the test verifies and tests can pass mistakenly.

Use:
- Builders/factories with explicit parameters for deciding attributes.
- Object mothers or template fixtures for common cases, allowing overrides.
- Data tables for value sets with distinct expected results.
- Fixed seeds for random or property-based tests.
- IDs linked to requirements/test cases.
- Scoped cleanup preventing cross-test interference.

Avoid:
- Massive fixtures packed with unrelated state.
- Hidden default values steering business branches.
- Sensitive production data.
- Current timestamps for time-boundary tests.
- Sharing a mutable record across parallel tests.

### 11.1. Builder Example Expressing Intent

~~~python
cart = CartBuilder()
    .for_active_member(customer_id="C-100")
    .with_subtotal(500_000)
    .with_currency("VND")
    .build()
~~~

Builder method names clarify conditions. Using generic factories with positional booleans like `create_cart(True, False, True)` makes data hard to read and error-prone.

## 12. Traceability from Requirements to Automated Results

Traceability shows which requirements are automated, which tests protect them, and which execution runs supply evidence.

A simple traceability map:

| Requirement | Business rule | Test case | Automated test | Evidence |
|---|---|---|---|---|
| REQ-PRICE-014 | Active member, subtotal >= 500,000 gets 10% off | DISC-02 | test_active_member_receives_discount_at_minimum_threshold | CI run, assertion output |
| REQ-PRICE-015 | Guest gets no member discount | DISC-04 | test_guest_does_not_receive_member_discount | CI run, response/result |
| REQ-PAY-009 | One idempotency key creates no second payment | PAY-03 | test_duplicate_payment_key_replays_result | payment reference, DB state |
| REQ-ORDER-021 | Cancelled order cannot transition to delivered | STATE-08 | test_cancelled_order_rejects_delivery_transition | state history |

Links can be stored using:
- Tags or annotations in tests.
- Metadata in test management tools.
- Requirement links in test names or descriptions.
- Reports showing test IDs and requirement IDs.
- CI artifacts attached to commits/builds.

Do not rely solely on filenames or directory paths because code organization evolves. IDs must be stable and managed.

## 13. Organizing Automation for Maintainability

Automation structure aims to keep tests readable in business terms while avoiding technical boilerplate duplication.

Separate:
- **Test intent:** test name, preconditions, action, and assertions.
- **Domain fixtures/builders:** creating meaningful data.
- **Clients/adapters:** calling APIs, databases, or UI.
- **Assertions/oracles:** verifying business outcomes and contracts.
- **Environment/config:** endpoints, test credentials, timeouts, and feature flags.
- **Evidence helpers:** saving traces, responses, screenshots, or query outputs on failure.

A test can read like:
1. Create an active member cart with subtotal at threshold.
2. Calculate price.
3. Verify 10% discount.
4. Verify final total.

Readers do not need to see raw HTTP client plumbing, SQL fixtures, or browser selectors inside the test body. Helpers should encapsulate technical details without hiding business conditions.

### 13.1. Page Objects and Helpers Must Not Hide Oracles

In UI automation, Page Objects gather selectors and page actions. However, a helper like `checkoutAndAssertSuccess()` obscures what is actually being verified. Separate actions and assertions:
- `checkoutPage.submitOrder()`
- `orderPage.expectStatus("CONFIRMED")`
- `orderPage.expectTotal(expectedTotal)`

Method names should denote either an action or a check, avoiding giant helpers combining numerous steps with hidden assertions.

## 14. Verifying the Quality of Automated Tests Themselves

Test code needs review too. A test can pass while lacking the power to catch the very defect it was written to detect.

Questions to ask:
- If the rule changes, does the test fail?
- If a critical field is ignored, does the test catch it?
- If the expected result is wrong, is there an independent source to verify it?
- If the implementation is refactored while behavior holds, does the test stay passing?
- If a fixture builds the wrong state, does the test notice?
- If tests run in parallel, does data get shared or collide?
- If a dependency returns an off-contract response, does the test catch it?

Mutation testing supplies one form of evidence on assertion strength: if tiny logic mutations leave tests passing, revisit data or oracles. Still, mutation scores never replace requirement coverage or prove all rules are automated.

## 15. Complete Translation Example from Test Case to Automation

Requirement:
> An active member's order receives a 10% discount when the pre-discount subtotal is greater than or equal to 500,000 VND. Guests and expired members do not receive this discount.

### 15.1. Test Condition Analysis

- Actors: active member, guest, expired member.
- Input: subtotal.
- Boundary: 500,000 VND.
- Rule: `subtotal >= 500,000` and `membership == active`.
- Expected: 10% discount if eligible, else 0%.
- Rounding: per system currency rules.
- Scope: member discount; other coupons lie outside this example.

### 15.2. Test Cases

| Test ID | Actor | Subtotal | Expected discount |
|---|---|---:|---:|
| DISC-01 | Active member | 499.999 | 0 |
| DISC-02 | Active member | 500.000 | 10% |
| DISC-03 | Active member | 500.001 | 10% |
| DISC-04 | Guest | 500.000 | 0 |
| DISC-05 | Expired member | 500.000 | 0 |

### 15.3. Illustrative Automation

~~~python
from decimal import Decimal

@pytest.mark.parametrize(
    "membership, subtotal, expected_rate",
    [
        ("ACTIVE", 499_999, Decimal("0.00")),
        ("ACTIVE", 500_000, Decimal("0.10")),
        ("ACTIVE", 500_001, Decimal("0.10")),
        ("GUEST", 500_000, Decimal("0.00")),
        ("EXPIRED", 500_000, Decimal("0.00")),
    ],
)
def test_member_discount_rule(membership, subtotal, expected_rate):
    customer = customer_factory(membership=membership)
    cart = cart_factory(customer=customer, subtotal=subtotal)

    result = pricing_service.calculate(cart)

    assert result.discount_rate == expected_rate
~~~

In real projects, each row can carry a distinct test ID for clearer reporting and traceability. If using a single parameterized test, the runner must print full parameters so failures identify the exact row. Assertions should also verify discount amount, final total, and rule-application status when part of the contract.

### 15.4. Checking Whether a Test Preserves Its Intent

- If the threshold changes from 500,000 to 600,000, DISC-02 must fail.
- If `>=` changes to `>`, DISC-02 must fail.
- If guests receive the discount, DISC-04 must fail.
- If expired members still get discounted, DISC-05 must fail.
- If the implementation swaps calculation mechanics while preserving contractual outcomes, all tests stay passing.

This evaluates whether tests truly guard the rule rather than merely executing code.

## 16. Automating Asynchronous Tests with Side Effects

For jobs, payments, messages, or callbacks, tests must preserve intent across steps without mistaking intermediate states for final outcomes.

Export job example:
- Requirement: accepted job must return a job ID and be trackable.
- Test case: send valid request, receive 202, poll status.
- Expected: status reaches terminal; result is ready only when `SUCCEEDED`.
- Oracle: status resource, result resource, file contents, and correlation ID.

Automation should:
- Poll up to a deadline with reasonable intervals.
- Stop upon reaching terminal state.
- Avoid fixed sleeps as completion proof.
- Verify result content rather than status alone.
- Clean up jobs/files after the test.
- Attach idempotency keys when requests can retry.
- Record transition history on failure.

For payments or messages, verify real side effects in sandbox/integration environments when testing cross-boundary idempotency. Mocks suffice only for logic reacting to controlled responses.

## 17. When Not to Automate a Test Case Immediately

Not every test case is ready for immediate automation. First resolve whether:
- Requirements are vague or expected results remain unagreed.
- Data cannot be created stably.
- Oracles lack an observation mechanism.
- Environments or dependencies lack sandboxes.
- Tests require subjective human judgment, such as certain usability aspects.
- Maintenance costs outweigh bug-detection value.
- Operations create irreversible real-world side effects.

In these cases, keep manual or exploratory tests, or add instrumentation/contracts first. Never automate unconfirmed expected results, as tests will inadvertently turn guesses into "specifications."

## 18. Reviewing and Maintaining Tests When Requirements Change

When requirements change, review simultaneously:
- Test conditions and equivalence classes.
- Boundary values.
- Expected results and rounding.
- Fixtures, factories, and test data.
- API contracts or state transitions.
- Requirement/test mappings.
- Automation assertions.
- CI selection and test frequency.

If a test is updated to pass after a change, document which requirement changed and why the new expected outcome is valid. Avoid merely tweaking numbers in assertions without updating source requirements and traceability.

Deprecated tests that no longer apply should be marked deprecated or retired per process rather than leaving stale tests asserting outdated rules.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Scripting test steps while dropping expected results | Test runs without proving behavior | Define oracle before coding |
| Asserting only HTTP 200 or Success messages | Misses wrong business outcomes | Assert data, state, and side effects |
| Checking private methods or internal call order | Tests break on refactoring | Prefer public contracts and outcomes |
| Mocking all dependencies | Test may only validate mock setup | Use integration/contract tests at key boundaries |
| Fixtures with hidden defaults | Tests fail to build right conditions | Explicitly declare deciding attributes |
| Merging equivalence classes into one unreadable test | Hard to tell which class failed | Use named parameters or separate test IDs |
| Using fixed sleeps for async | Tests become flaky | Poll bounded conditions |
| Runner retries masking flakiness | Real defects slip past | Investigate root causes and log failures |
| Omitting requirement IDs | Cannot trace which rule a test guards | Add traceability tags or metadata |
| Updating assertions without updating requirements | Specs and tests drift apart | Review requirement-to-test mappings |
| Using E2E for every rule | Slow, hard-to-diagnose suites | Pick the right layer per goal |
| Using mutation score instead of requirement coverage | Unmodeled rules stay untested | Track requirement coverage separately |

## 20. Process for Translating Test Cases to Code

1. **Read requirements and business rules:** identify actors, conditions, actions, expected results, and exceptions.
2. **Define test objective:** write one sentence describing the behavior to protect.
3. **Select discriminating data:** equivalence classes, boundaries, condition combinations, and states.
4. **Select test layer:** unit, component, API, UI, integration, or E2E.
5. **Define oracles:** responses, state, invariants, side effects, or metrics.
6. **Design fixtures:** build clear, independent, reproducible state.
7. **Write automation:** keep test names and Arrange/Act/Assert structure readable.
8. **Verify assertions:** ensure tests fail when rules break in wrong ways.
9. **Add traceability:** link requirements, test cases, code, and execution evidence.
10. **Run and review:** check baselines, isolation, cleanup, and parallel safety.
11. **Maintain:** update tests alongside requirements instead of patching scripts blindly to pass.

### 20.1. Review Checklist

- Does the test name express business behavior?
- Is the Requirement ID linked?
- Do preconditions and data accurately recreate conditions?
- Does the test use data distinguishing classes and boundaries?
- Does the action cross the boundary matching the objective?
- Does the oracle check business outcomes rather than purely technical steps?
- Are assertions independent of implementation details?
- Do test doubles over-simulate to the point of self-confirming assumptions?
- Are there integration/contract tests for real dependency semantics?
- Is the test independent, deterministic, and cleanable?
- Do async tests enforce clear deadlines and terminal conditions?
- Can failures identify which requirement was impacted?
- Are execution evidence and related build/commit recorded?

## 21. Conclusion

Translating test cases to code is the process of preserving business intent through data, actions, oracles, and evidence. Test names must state behavior; fixtures must establish exact conditions; assertions must verify meaningful outcomes; traceability must connect requirements to tests and execution runs. Automation must never become a mirror of implementation, because when code evolves, tests must continue guarding the exact same contract.

Choose appropriate test layers, apply test doubles purposefully, verify real boundaries where needed, and keep tests independent and reproducible. An automated test delivers value when it catches the deviations the original test case was designed to find while still welcoming refactorings that leave business behavior intact.
