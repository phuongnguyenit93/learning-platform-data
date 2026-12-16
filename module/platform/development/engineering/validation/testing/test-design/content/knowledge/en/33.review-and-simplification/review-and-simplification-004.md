# Cross-Checking Tests Against Business Models and Rules

In **VALIDATION_TESTING_TEST_DESIGN**, test cases must accurately reflect how the business domain operates. A test can run stably with reasonable-looking assertions and still verify the wrong thing if it does not match confirmed rules, states, or business flows. Therefore, test review is not just reading each test in isolation; tests must be cross-checked against business models and rules to identify which behaviors are covered, which behaviors are missing, and whether expected results are correct.

A business model represents concepts and relationships in the domain, such as Customer, Order, Payment, ownership, and statuses. A process model describes workflow steps and conditions. A state model describes states along with allowed transitions. A decision model expresses conditions and corresponding actions. Business rules state constraints the system must uphold, such as "an order can only be shipped after successful payment" or "total refunded amount cannot exceed total captured amount."

Cross-checking tests against these models ensures tests use accurate preconditions, actions, expected results, and invariants. It also exposes tests that merely reflect how the current implementation behaves, even when that behavior violates business expectations.

After this lesson, learners will be able to:

- Identify models and rule sources needed when reviewing tests.
- Link test cases to entities, relationships, workflows, states, decisions, and invariants.
- Verify preconditions, inputs, actions, and expected results against business rules.
- Find untested transitions, decision rules, data classes, and invariants.
- Detect tests that no longer fit when models or rules change.
- Distinguish descriptive models, design models, and authoritative requirement sources.
- Evaluate coverage at rule, state, transition, decision, and data-relationship levels.
- Handle cases where models and business documentation conflict.
- Build a traceability matrix from models and rules to tests and evidence.
- Record gaps, assumptions, and review decisions that can be re-verified.

## 1. Why Cross-Check Tests Against Business Models?

Test cases are often written from an individual requirement, a bug report, or a concrete example. Without placing tests in the overall model, teams may miss relationships between rules or create expectations incompatible with an entity's lifecycle.

For example, a test verifies that an API returns 200 OK when updating an order. That alone does not prove:

- Whether the current state permits updates.
- Whether the actor has permissions on that order.
- Whether total amount and payment status remain consistent.
- Whether emitted events match the transition.
- Whether fields disallowed from editing remain unchanged.

Models and rules tell us the relevant conditions. Tests must verify results across that exact scope.

### Commonly Discovered Issues

- Tests using initial states that cannot exist under business rules.
- Tests expecting a forbidden transition.
- Tests omitting a branch in a decision table.
- Tests checking an entity while ignoring ownership or tenant relationships.
- Tests verifying the response without checking data invariants.
- Tests still using old thresholds after business rules changed.
- Tests covering only the main path without checking error branches or rejection conditions.

### Models Supplement the Test Oracle

A test oracle is the basis for deciding which outcome is correct. Business rules, state models, decision tables, and process models can supply expected results independent of the implementation. If expectations are derived from the very code under test, the same bug can appear in both implementation and test.

## 2. Identifying Models and Rule Sources to Cross-Check

Not every project has a complete set of models. Use available sources and clearly record scope, version, owner, and authority level.

### Domain Model

A domain model describes:

- Entities and value objects.
- Attributes and data types.
- Ownership or association relationships.
- Aggregates and update boundaries.
- Domain invariants.

Example: an Order has one Customer, one or more OrderItems, a Payment, and a fulfillment status. Tests must construct valid relationships and verify invariants on the aggregate.

### Process/Workflow Model

A process model describes:

- Business steps.
- Roles executing each step.
- Entry/exit conditions.
- Success and failure branches.
- Effects or events produced.

For example, checkout includes creating an order, reserving stock, paying, confirming, and requesting fulfillment. Tests must check ordering, conditions, and handling when a step fails.

### State Model

A state model describes states and transitions:

- Initial state.
- Triggering event.
- Guard conditions.
- Target state.
- Accompanying side effects or invariants.

For example, an Order can go from PENDING_PAYMENT to CONFIRMED when payment is captured; it must not transition to SHIPPED without fulfillment conditions satisfied.

### Decision Table or Rule Matrix

Decision tables express condition combinations and actions. They are useful when expectations depend on multiple conditions like role, state, amount, deadline, or customer type.

### Data Model and Schema

Data models/schemas indicate types, constraints, relationships, nullability, uniqueness, and referential integrity. They serve as the source for checking fixture feasibility and expected persistence.

### Policies and Contracts

Security policies, pricing policies, API contracts, SLAs, and operational rules may impose constraints that tests must follow. Identify the effective version and approval source.

### Model Selection Table

| Review question | Suitable model/source |
|---|---|
| Which entities exist and how do they relate? | Domain model, data model |
| Which step must happen first? | Process/workflow model |
| Which state can transition to which state? | State machine |
| Which conditions determine the outcome? | Decision table, rule matrix |
| Which data is required or unique? | Schema, validation rules |
| Who is allowed to perform which action? | Authorization policy |
| Which responses and side effects form the contract? | API/event contract |

## 3. Identifying Authoritative Sources and Versions

Models can be stale, documentation out of sync, and implementations may contain defects. Before using a model as an oracle, establish which source has authority.

### Recording Source Metadata

For each model or rule, record:

- Document ID or name.
- Version or revision.
- Effective date.
- Business/technical owner.
- Approval status.
- Applicable product or tenant scope.

### Distinguishing Source Types

- **Approved business rule:** rule confirmed by the business owner.
- **Requirement/acceptance criteria:** requirements and acceptance conditions.
- **Domain/process/state model:** representations of structure and behavior.
- **Implementation behavior:** current software behavior.
- **Existing test:** previously recorded assumptions and expectations.

Current implementation and existing tests are evidence of running behavior, not automatically the authoritative source for resolving business conflicts.

### When Sources Disagree

Example:

- State model allows PENDING_PAYMENT to CANCELLED.
- Process document states cancellation is only allowed before sending a shipping request.
- Legacy test allows cancellation at any time.

Do not pick an interpretation yourself. Record the exact sources, versions, differing conditions, and questions needing owner confirmation. Once decided, update models or tests through the change process.

## 4. Standardizing Test Cases into Comparable Parts

To cross-check consistently, map each test into a common structure.

| Component | Content to identify |
|---|---|
| Requirement/Rule ID | Rule under verification |
| Model element | Entity, relation, process step, state, or decision |
| Preconditions | Initial state and relationships |
| Actor/context | Role, tenant, scope, or channel |
| Input/event | Input data or event |
| Action | Triggered action |
| Expected result | Outcome mandated by the rule/model |
| Invariants | Conditions that must always hold |
| Observable evidence | Response, state, event, audit, or persistence |

### Standardizing Phrasing

Suppose an existing test says "confirm order succeeds." To review it, clarify:

~~~text
Rule: Order can be confirmed only after successful payment capture
Initial state: Order = PENDING_PAYMENT
Payment state: CAPTURED
Actor: checkout service
Action: confirm order
Expected: Order = CONFIRMED
Invariant: total and order items remain unchanged
Evidence: order state, payment reference, confirmation event
~~~

If payment state or actor is missing, the test is not yet clear enough for cross-checking.

## 5. Cross-Checking Tests Against Domain Models and Data Relationships

Domain models help verify whether fixtures are valid, which entities an action affects, and which invariants must hold.

### Entities and Attributes

For each test, check:

- Are related entities of the right type?
- Are required fields prepared?
- Are values within valid domains and types?
- Are server-managed fields illegally modified by test inputs?
- Do post-Act values match the rules?

### Relationships

Check:

- Does the owner point to the right entity?
- Are foreign keys valid?
- Do one-to-many or many-to-many relationships match cardinality?
- Is tenant or organization scope consistent?
- Does deleting or updating an entity affect related entities properly?

### Aggregate Invariants

Examples:

- Order total equals sum of line items after discounts and taxes.
- Refunded amount does not exceed captured amount.
- Reserved quantity does not exceed available inventory.
- A payment reference links to operations per uniqueness rules.

Tests must verify invariants after operations, not merely check the field just updated.

### Impossible Fixtures

If a test creates an Order without a Customer while the domain model requires a mandatory relationship, that fixture does not represent a valid state. If the goal is to test corrupted data, explicitly mark it as a corruption state or persistence fault injection.

## 6. Cross-Checking Tests Against Process and Workflow Models

Process models describe order and conditions across steps. Tests must cover both the main flow and error branches.

### Checking Step Ordering

Example checkout:

1. Validate cart.
2. Check inventory.
3. Create order in pending payment state.
4. Request payment.
5. Confirm order after successful capture.
6. Emit fulfillment event.

Tests must verify fulfillment is not emitted before payment conditions are satisfied.

### Checking Guard Conditions

Each step may have conditions:

- Customer is active.
- Product is in stock.
- Payment is captured.
- Shipping address is valid.
- Actor is authorized.

Review tests to see if guards are checked at the right boundaries and expected results correspond when guards are false.

### Checking Error Branches and Compensation

If payment fails after inventory was reserved:

- Is the reservation released?
- Which state does the order transition to?
- Which events are emitted?
- Can retries continue the workflow?
- Is there a compensation record or audit entry?

A test checking only the payment failure response without checking reservation state can miss workflow bugs.

### Process Coverage

Counting tested steps is insufficient. Determine:

- Does every key step have tests?
- Does every guard have both true and false branches?
- Does every mid-step failure have expected recovery?
- Are there tests for out-of-order or late-arriving events?

## 7. Cross-Checking Tests Against State Models

State models are key sources for checking allowed transitions, forbidden transitions, and final states.

### Transition Components

Each transition should specify:

- Source state.
- Event/command.
- Guard condition.
- Target state.
- Side effects.
- Invariants.

Example:

~~~text
PENDING_PAYMENT
    -- PaymentCaptured [amount matches order total] -->
CONFIRMED

PENDING_PAYMENT
    -- CancelRequested [not shipped] -->
CANCELLED

SHIPPED
    -- CancelRequested -->
REJECTED
~~~

### Checking Valid Transitions

For each transition:

- Is there a test for the right source state?
- Is there a test for the triggering event/command?
- Are true and false guards tested?
- Is the target state checked?
- Are side effects and invariants checked?

### Checking Forbidden Transitions

Do not test only allowed paths. Verify that commands in invalid states neither alter state nor emit unauthorized side effects.

For instance, SHIPPED must not revert to CANCELLED if prohibited by rule. Expectations must specify the returned error, unchanged state, and absence of out-of-process refunds or shipment reversals.

### Checking State Coverage and Transition Coverage

| Coverage type | Question |
|---|---|
| State coverage | Is every important state observed in tests? |
| Transition coverage | Does every valid transition have a test? |
| Invalid transition coverage | Are forbidden transitions rejected? |
| Guard coverage | Are true/false guard conditions tested? |
| Transition pair | Are important consecutive two-transition sequences checked? |

100% state coverage does not mean 100% transition coverage. Tests may visit every state while skipping many paths between them.

## 8. Cross-Checking Tests Against Decision Tables and Business Rules

When outcomes depend on multiple conditions, decision tables reveal missing combinations or wrong expectations.

### Discount Rule Example

Assume:

- VIP members get 10% off.
- Regular members get 5% off.
- Non-members get no discount.
- Orders below minimum threshold receive no discount.

| Member | Order meets threshold | Expected |
|---|---|---|
| VIP | Yes | 10% discount |
| VIP | No | No discount |
| Regular | Yes | 5% discount |
| Regular | No | No discount |
| None | Yes | No discount |
| None | No | No discount |

Test reviews must compare existing combinations against the table. If tests exist only for VIP and Regular meeting the threshold, the below-threshold and non-member branches are missing.

### Rule Precedence

If multiple rules can apply simultaneously, determine priority order:

- Do coupons and membership discounts stack?
- Does refund policy take precedence over promotions?
- Do admin permissions override resource-level restrictions?

Tests must check conflicting combinations and assert expectations per confirmed precedence.

### Rule Boundaries

For monetary, time, or quantity thresholds, test:

- Just below threshold.
- Right at threshold.
- Just above threshold.

Do not test only an example sitting in the middle of the valid partition.

## 9. Cross-Checking Tests Against Invariants and Constraints

An invariant is a condition that must always remain true within a defined scope. Constraints may be enforced at domain, database, or service boundaries.

### Invariant Examples

- Total balance does not change after an internal transfer.
- Total refunds do not exceed total captured.
- An order has at most one successful payment capture per policy.
- Users only access resources within tenant scope.
- Reserved quantity does not exceed available inventory.
- Terminal states do not revert to earlier states without an explicit recovery workflow.

### How to Cross-Check

1. List invariants from domain rules.
2. Identify operations that can alter invariants.
3. Check whether tests have before/after assertions or corresponding properties.
4. Check success, failure, and concurrency cases where relevant.
5. Verify evidence from authoritative data sources.

### Cross-Entity Invariants

A test reading only Order may miss inconsistent Payment or Inventory. For cross-aggregate invariants, use integration tests or appropriate evidence queries to observe the full scope.

### Technical Constraints and Business Rules

A database unique constraint may partially enforce "one account per email," yet tests must also verify the API returns an appropriate error and creates no side effects. Do not treat technical constraints as the entirety of business behavior.

## 10. Finding Coverage Gaps from Models

After mapping tests to models, list uncovered elements.

### Model-Based Coverage

| Model component | How to find gaps |
|---|---|
| Entity | Key entity lacks create/read/update/delete tests |
| Relationship | Ownership, cardinality, or tenant relation untested |
| Process step | Important step lacks tests |
| Process branch | Success/failure branch lacks tests |
| State | Important state not observed |
| Transition | Valid or forbidden transition lacks tests |
| Guard | True/false condition untested |
| Decision rule | Condition combination unrepresented |
| Invariant | Missing post-operation assertion |
| Event/side effect | Message or side effect unverified |

### Do Not Rely on a Single Coverage Number

A report can separate:

- Requirement coverage.
- Business rule coverage.
- State coverage.
- Transition coverage.
- Decision/condition coverage.
- Invariant coverage.
- Risk coverage.

Each metric answers a different question. High coverage in one dimension does not prove sufficiency in others.

### Prioritizing Gaps

Prioritize gaps by:

- Business impact.
- Likelihood of occurrence.
- Exposure level.
- Defect history.
- Difficulty of detection or recovery.
- Recent churn in the rule/model.

## 11. Detecting Outdated Tests When Models Change

When rules or models change, related tests can become wrong, incomplete, or redundant.

### Rule Change Example

The previous version allowed cancelling orders up to CONFIRMED. The new version only allows cancellation before payment capture.

Legacy tests may still:

- Create a CONFIRMED order.
- Call cancel.
- Expect CANCELLED.

That test no longer aligns with the new rule unless an exception condition exists.

### Impact Analysis

When a model changes:

1. Identify changed model elements and rule IDs.
2. Locate tests linked to those elements/rules.
3. Inspect affected preconditions, actions, and expectations.
4. Check tests indirectly depending on the entity or transition.
5. Update, add, or remove tests with justification.
6. Run relevant regressions.

### Versioning Tests and Models

Record the model or requirement version each test relies on. When tests span multiple versions, distinguish which tests serve as regressions for old versions and which verify current behavior.

Never silently change expected results without logging the rule change or business decision.

## 12. Handling Contradictions Among Models, Rules, and Tests

Contradictions must be described precisely under the exact same conditions, not just based on similar names or phrasing.

### Types of Contradictions

- Domain model and schema describe relationships differently.
- Process model permits a step that the state model forbids.
- Decision table has two rules matching the same conditions with different actions.
- Business rule and acceptance criteria set different thresholds.
- Test expectation differs from current rules.
- Test precondition constructs an impossible state.

### Example

Business rule: "Only unshipped orders may be cancelled."

State model: SHIPPED → CANCELLED is forbidden.

Legacy test: SHIPPED + CancelRequested → CANCELLED.

This is a direct contradiction. Record:

- Rule ID and version.
- Related state transition.
- Test ID and precondition.
- Conflicting expectation.
- Impact if the test is kept.
- Owner needed to confirm or fix.

### Resolution Rules

- Do not alter models yourself without ownership.
- Do not use current implementation as an oracle while investigating defects.
- If the authoritative source is unclear, mark blocked/clarification required.
- Once decided, update tests and traceability together.

## 13. Practical Example: Checkout and Payment

### Process Model

~~~text
CartValidated
    -> InventoryReserved
    -> OrderCreated(PENDING_PAYMENT)
    -> PaymentRequested
    -> PaymentCaptured
    -> OrderConfirmed
    -> FulfillmentRequested
~~~

Failure branch:

~~~text
PaymentDeclined
    -> Order remains unconfirmed
    -> Inventory reservation released
    -> No fulfillment event
~~~

### Cross-Checked Test Suite

| Test ID | Precondition/event | Expected | Model element |
|---|---|---|---|
| TC-CHECKOUT-01 | Valid cart, sufficient inventory, payment captured | Order CONFIRMED | Main process |
| TC-CHECKOUT-02 | Insufficient inventory | No confirmed order created | Inventory guard |
| TC-CHECKOUT-03 | Payment declined | Order not CONFIRMED, reservation released | Failure branch |
| TC-CHECKOUT-04 | Duplicate payment callback | No duplicate capture/confirm | Idempotency invariant |
| TC-CHECKOUT-05 | Cancel after SHIPPED | Rejected per state policy | Invalid transition |

### Finding Gaps

Without TC-CHECKOUT-03, the process failure branch is uncovered. Testing only the main process fails to prove inventory reservations are released when payment fails.

If TC-CHECKOUT-05 expects cancellation to succeed while the state model forbids it, clarify and fix the expectation per the authoritative source.

## 14. Practical Example: Refund Rules

Assume business rules:

- Only CAPTURED payments can be refunded.
- Refund amount must be greater than 0.
- Total refunds cannot exceed captured amount.
- Refunds above a threshold require manager approval.

### Decision Model

| Payment captured? | Valid amount? | Exceeds approval threshold? | Expected |
|---|---|---|---|
| No | Yes | No | Rejected |
| Yes | No | No | Rejected |
| Yes | Yes | No | Proceed with processing |
| Yes | Yes | Yes | Pending manager approval |

### Invariants

- Refunded total does not exceed captured total.
- Each refund has a unique reference.
- Refunds pending approval have not yet been sent to the provider.
- Successful refunds must have a transaction/provider reference.

### Tests to Cross-Check

- DECLINED payment + refund request → rejected.
- Amount equal to 0 or negative → validation error.
- Amount exceeding remaining refundable balance → rejected.
- Amount below threshold → processed per policy.
- Amount right at threshold → expectation per confirmed boundary rule.
- Amount above threshold → pending approval, provider not yet called.
- Unauthorized manager → cannot approve.

Reviews must verify every rule and boundary has tests and expectations do not conflict.

## 15. Evaluating Mapping and Evidence Quality

A test linked to a model can still be weak if it does not genuinely verify the linked element.

### Weak Mapping

For example, a test linked to "Order state transition" that only asserts response status 200. The test proves neither target state, guard, invariant, nor event.

### Good Mapping

The test clearly states:

- Initial state.
- Event/command.
- Guard condition.
- Target state.
- Invariant.
- Side effects.
- Observation source.

### Evaluating Evidence

Ask:

- Do assertions observe the right boundary?
- Is data read from a trustworthy source?
- Are forbidden side effects checked?
- Are events or audits verified when required by rules?
- Does it distinguish response success from persistence success?

### Test Doubles and Models

Mocks can verify interactions, yet they do not prove database constraints or transactions. If a model includes persistence invariants, appropriate repository/integration tests are needed. Each test layer provides its own type of evidence.

## 16. Prioritizing Reviews by Change and Risk

Not every test needs the same depth of review on every change. Focus on affected models and rules.

### Broad-Impact Changes

- Changes to state machines or transitions.
- Changes to pricing, tax, or refund rules.
- Changes to roles/permissions or tenant boundaries.
- Changes to schemas and relationships.
- Changes to event contracts or workflow orchestration.
- Changes to retry, timeout, or consistency rules.

### Selecting Tests to Review

Prioritize:

- Tests directly linked to changed rules.
- Tests at the boundaries of affected services.
- Regression tests that previously caught related bugs.
- Tests whose expectations or fixtures are duplicated in many places.
- High-risk tests indirectly depending on changed model elements.

### Recording Unreviewed Scope

If reviewing only part of a workflow or a subset of tests, record the scope and remaining gaps. Never conclude an entire model is covered based on a subset.

## 17. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Matching test names to rule names only | Unknown if test checks exact conditions | Compare preconditions, actions, expectations, and evidence |
| Using implementation as authoritative source | Risks legalizing existing defects | Identify authoritative requirement/model source |
| Checking only state coverage | Misses transitions and guards | Measure state, transition, invalid transition, and guard separately |
| Testing only the happy path | Misses error branches and compensation | Cross-check all process branches |
| Ignoring entity relationships | Invalid fixtures or missed tenant/owner checks | Verify domain relations and invariants |
| Treating schema as all business rules | Misses responses and side effects | Check API/domain contracts too |
| Expectations using undocumented assumptions | Contradictory and hard-to-review tests | Record rule ID, version, and assumptions |
| Failing to update tests when models change | Stale regression tests | Impact analysis and version traceability |
| Mapping tests lacking suitable assertions | Artificially inflated coverage reports | Evaluate actual evidence |
| Deleting overlapping tests across layers | Loses evidence at other boundaries | Keep tests with independent objectives and evidence |
| Arbitrarily resolving source conflicts | Tests may confirm wrong behavior | Log clarification and await owner |

## 18. Model-Rule-Test Cross-Check Templates and Traceability Matrix

### Model Element Template

| Field | Content |
|---|---|
| Model ID | Model identifier |
| Model type | Domain, process, state, decision, or data |
| Element ID | Entity, relation, step, state, transition, or rule |
| Description | Business meaning |
| Preconditions/guards | Applicability conditions |
| Expected behavior | Behavior mandated by the model |
| Invariants | Conditions that must hold |
| Version/owner | Version and owner |

### Test Review Template

~~~text
Review ID:
Test ID:
Requirement / Business Rule ID:
Model ID / Element ID:
Model version:

Model expectation:
Precondition in test:
Input/event:
Action:
Expected result:
Invariant:
Side effects:
Evidence source:

Alignment:
- Aligned
- Partial
- Missing
- Contradictory
- Blocked

Gap/conflict:
Impact/risk:
Recommendation:
Owner:
Decision:
~~~

### Example Traceability Matrix

| Model element | Business rule | Test ID | Coverage | Evidence |
|---|---|---|---|---|
| Order state: PENDING_PAYMENT | Confirm only after successful capture | TC-CHECKOUT-01 | Covered | Order state, payment reference |
| Payment failure branch | Declined must release reservation | TC-CHECKOUT-03 | Covered | Reservation state, event |
| Transition SHIPPED → CANCELLED | Not allowed | TC-CHECKOUT-05 | Covered | Rejection, state unchanged |
| Refund threshold decision | Above threshold requires approval | TC-REFUND-06 | Partial | Approval state; missing provider-call assertion |
| Order total invariant | Total equals adjusted sum of line items | — | Missing | Missing invariant assertion |

### Alignment Statuses

- **Aligned:** test matches model/rule with appropriate evidence.
- **Partial:** checks only part of the conditions or outcomes.
- **Missing:** model element has no suitable test yet.
- **Contradictory:** test preconditions/expectations conflict with model/rule.
- **Blocked:** source unclear or decision pending to determine expectation.

Do not mark Covered merely because a Test ID is filled into the matrix.

## 19. Process for Cross-Checking Tests Against Models and Rules

1. **Lock scope:** identify feature, workflow, and version under review.
2. **Gather sources:** authoritative domain/process/state/decision/data models and business rules.
3. **List elements:** entities, relations, steps, states, transitions, guards, decisions, and invariants.
4. **Standardize tests:** record preconditions, actor, inputs, actions, expectations, and evidence.
5. **Map:** link each test to corresponding model elements and rules.
6. **Assess alignment:** aligned, partial, missing, contradictory, or blocked.
7. **Find gaps:** check entities, branches, transitions, guards, decisions, boundaries, and invariants lacking tests.
8. **Evaluate evidence:** verify assertions observe the right states, responses, and side effects.
9. **Analyze changes:** locate tests affected when models/rules change.
10. **Resolve contradictions:** record source, version, owner, and decision.
11. **Prioritize:** focus on high-impact rules and risks.
12. **Update traceability:** record new/updated tests, evidence, and coverage delta.

## 20. Pre-Completion Checklist

- [ ] Model/rule scope and versions are locked.
- [ ] Authoritative sources and owners are identified.
- [ ] Important entities and relationships are cross-checked.
- [ ] Fixtures and preconditions can exist per the domain model.
- [ ] Important process steps and error branches have tests.
- [ ] States, valid transitions, and forbidden transitions have coverage.
- [ ] Guard conditions are checked for both true and false where needed.
- [ ] Decision tables have tests for important combinations.
- [ ] Boundaries and rule precedence are verified.
- [ ] Invariants are verified after operations.
- [ ] Responses, persisted state, events, and side effects are consistent.
- [ ] Test expectations do not rely solely on the implementation as truth.
- [ ] Tests affected by model changes have been reviewed.
- [ ] Contradictions among models, rules, and tests are clearly logged.
- [ ] No expected result is chosen arbitrarily when official sources disagree.
- [ ] Every mapping has genuinely suitable evidence.
- [ ] Coverage gaps are prioritized by risk.
- [ ] Requirements, models, rules, risks, tests, and evidence are linked.

## Conclusion

Cross-checking tests against business models and rules confirms that tests verify the exact data structures, workflows, state transitions, decisions, and invariants the system must uphold. Mapping is only meaningful when preconditions, inputs, actions, expectations, and evidence truly match the linked model element. Once versions and authoritative sources are established, the team can uncover missing tests, outdated tests, and contradictory expectations, then prioritize fixes by risk and maintain end-to-end traceability.
