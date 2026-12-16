# Using Specifications, Business Rules, or Invariants as Oracles

## Objectives

A test case can only conclude pass or fail when the tester knows which result is right. That expected result needs a basis: a clause in a specification, an approved business rule, an integration contract, or an invariant that the system must always maintain. The basis used to determine the correct result is called a *test oracle*.

Within `VALIDATION_TESTING_TEST_DESIGN`, an oracle helps translate requirements and business rules into test cases with clear inputs, expectations, and traceability. It answers the question: given initial conditions and a specified action, what must the system return, which state must change, what effects must be created, and what must remain unchanged? Without a sufficiently clear oracle, test outcomes easily depend on the test author's guesswork or on the very implementation under test.

This lesson presents how to select oracle sources, derive expected results, use invariants to verify state and data relationships, handle non-deterministic results, and manage unspecified points.

## 1. What Is a Test Oracle?

A test oracle is an information source or mechanism that decides whether an observed result conforms to required behavior. An oracle can be a simple rule such as "total quantity must not be negative", a fee calculation formula, a decision table, an API contract, or an independent reference model.

For example, a reservation system receives a request to hold an available spot. The test case must specify at least:

- **Input:** spot ID, requester, timestamp, and required details.
- **Preconditions:** the spot is currently available and the user has permission to reserve.
- **Action:** send a reservation request.
- **Expected result:** the request is accepted, the spot transitions to reserved state, and a confirmation code is returned per specification.
- **Must preserve:** the same spot must not be simultaneously granted to two requests if business rules guarantee uniqueness.

The specification can supply expected responses and states; business rules determine who can reserve and when; invariants specify relationships that must always hold between state and data. These three bases can complement one another.

### 1.1. Why Can't We Look Only at Current Output to Decide Right or Wrong?

If the system displays "Reservation successful", that does not yet prove the spot was held properly, data was persisted, or another request did not claim the same spot. If a calculation returns the same number as the previous run, that also does not prove the formula is right.

Actual results are what must be checked. The oracle is the independent basis used to determine which result must occur. Do not take the output of the system under test itself as the answer key and then conclude the system is right because it matches itself.

### 1.2. How Do Oracles and Expected Results Relate?

- **Oracle:** the source or rule used to determine correctness.
- **Expected result:** the specific result derived from the oracle for a test case.
- **Actual result:** the actual result obtained during execution.
- **Verdict:** the conclusion when comparing the actual result against the expected result per defined criteria.

For example: a source rule states that an order gets free shipping when the address is within the eligible area and eligible merchandise value meets the threshold. With test case data of a domestic address and merchandise value equal to the threshold, the expected result is that the code/eligibility is accepted and shipping fee equals 0, provided remaining conditions are also met.

## 2. Selecting Appropriate Oracle Sources

Not all sources with information carry equal authority. Before writing expectations, identify which source is approved, which version it applies to, and who has authority to resolve conflicts.

### 2.1. Specifications and Acceptance Criteria

Functional specifications, user stories, acceptance criteria, and approved designs usually describe the behavior the system must provide. They are suitable for determining:

- Preconditions and valid inputs.
- Supported actions.
- Results, messages, and post-operation states.
- Success, rejection, and exception branches.
- Performance or response time limits if specified.

When using specifications, record requirement ID, version, approval status, and relevant clauses. If a document has multiple versions, do not pick the latest solely by modification date; confirm the version applicable to the test scope.

### 2.2. Business Rules

Business rules determine conditions and decision-making in product operation. For example:

- Only customers in a specific tier may use a promotion.
- An order is only confirmed when available inventory has sufficient quantity.
- Refund requests are only accepted within the specified deadline.
- Users can only view records within their granted permissions.

Rules may reside in policy documents, decision tables, approved configurations, or operational procedures. Confirmed business rules must be distinguished from current implementation. A running configuration can be wrong or outdated; it does not automatically become an oracle.

### 2.3. Invariants

An invariant is a condition that must always hold within a defined scope and state. It describes a property that the system must maintain across multiple operations, rather than only checking a single response.

For example:

- Balance must not be negative if the product disallows overdraft.
- An active reservation code belongs to only one spot at a time.
- Total allocated quantity does not exceed available quantity.
- Every successful payment transaction must have a unique transaction ID.
- Users cannot read data outside their permission scope.
- A request with the same idempotency key creates no additional business effects beyond published rules.

Invariants are especially useful when multiple paths lead to the same state, when the system processes asynchronously, or when listing all exact outputs is difficult. However, an invariant must be grounded in requirements, data models, or approved rules. Do not invent an "always true" condition merely because it seems technically plausible.

### 2.4. API Contracts and Integration Contracts

Contracts between components describe request/response structures, error codes, data types, limits, and handling behavior. Contracts are suitable oracles for checking:

- Required fields, optional fields, and default values.
- Formats, types, units, and data limits.
- Status codes and response structures.
- Behavior on missing fields, extra fields, or invalid data.
- Timeouts, rate limits, retries, and idempotency keys if specified.

Technical contracts must be consistent with business rules. If an API returns `200` while the body indicates the transaction was rejected, do not conclude business success solely from the HTTP code. Both protocol layer and business meaning of the response must be verified.

### 2.5. Standards, Policies, and External Requirements

Some behaviors are constrained by standards, regulations, customer contracts, or security policies. These sources can impose mandatory conditions on permissions, data retention, auditing, formats, or processing times.

Only use documents within the right applicability scope and effective version. If legal requirements or specialized policies require interpretation, escalate the question to an authorized person; do not turn an unconfirmed interpretation into an expected result.

### 2.6. Golden Data and Reference Models

For lookup data, price tables, area codes, working calendars, or calculation outputs, an approved golden dataset can serve as an oracle. An independent reference model can also compute results from the same rules for comparison.

When using golden data, record version, effective time, source, and loading method. When using a reference model, ensure it does not copy the bugs or algorithms of the system under test. A result table exported from the system itself and used to re-verify the system does not provide independent evidence.

### 2.7. Resolution Order When Sources Conflict

Sources can be inconsistent: acceptance criteria say one thing, a configuration table says another; old API docs differ from a new contract; business rules and UI descriptions disagree.

When encountering a conflict:

1. Record the exact two sources, versions, and conflicting clauses.
2. Identify the applicability scope and approval status of each source.
3. Find the requirement owner or decision-maker to confirm the authoritative source.
4. Record the decision, confirmation date, and impact on test cases.
5. Only finalize expected results after obtaining a sufficiently clear basis.

Do not assume the running UI is more accurate than documentation, or that an old document remains valid simply because it was formally written. If a conflict cannot yet be resolved, mark the test condition as blocked or provisional per project process.

## 3. Translating Oracles into Expected Results

An oracle source typically describes rules at a general level. The test designer must apply those rules to concrete data and determine what can be observed.

### Step 1: Lock Scope and Initial State

Identify the target object, user role, feature version, and initial data state. For update operations, pre-operation values must be known in order to determine whether changes are right or wrong.

### Step 2: Identify Applicable Oracles and Rules

Record document IDs or rule IDs, versions, validity conditions, and dependent conditions. If multiple rules apply together, determine the priority order or approved conflict-resolution rules.

### Step 3: Compute or Derive Results from Inputs

Apply formulas, decision tables, state models, or invariants to concrete data. For calculations, explicitly note units, precision, rounding method, and order of application. For access control, identify owner, role, and record scope. For state transitions, identify prior state, event, and transition guard conditions.

### Step 4: Identify Observation Points

Expected results must indicate where verification can occur:

- UI or API response.
- Business object state.
- Created, updated, or preserved data.
- Dependency calls or emitted messages.
- Logs, correlation IDs, or events needed for traceability.
- Completion time or convergence condition if processed asynchronously.

Do not merely write "success" or "failure". Specify data fields, states, result codes, or relationships to verify.

### Step 5: Record Both What Must Happen and What Must Not Happen

A complete expectation usually has two sides:

- **Positive assertion:** what must appear or change.
- **Negative assertion:** what must not happen or must remain unchanged.

For example, when a user lacks permission to cancel an order, the system must reject the operation and the order state must remain unchanged; no cancellation event may be created or cancellation notification sent. Negative assertions help detect unintended side effects.

### Step 6: Attach Traceability Links

Link expected results to source criteria, rules, or invariants. When a source changes, the team can identify which test cases need updates and why. Avoid writing only generic document names; include specific IDs, versions, or clauses.

## 4. Types of Oracles and How to Use Them

### 4.1. Specification-Based Oracles

Specification-based oracles use explicitly described behaviors to determine results. This is a direct choice when requirements clearly state inputs, conditions, and outcomes.

Example: "If requested quantity exceeds available quantity, the system rejects confirmation and leaves allocated quantity unchanged." A test case can prepare available quantity 5, request 6, and verify the rejection response and unchanged allocation data.

### 4.2. Business-Rule-Based Oracles

Rule-based oracles use business conditions or formulas to derive results. Example: service fee equals a percentage of eligible value, subject to a minimum and maximum. Expected results must be calculated from confirmed rules and data, not by taking the number displayed by the system as the answer.

When there are multiple conditions, decision tables help identify corresponding branches. When there are thresholds, equivalence partitioning and boundary value analysis help select data. When behavior depends on state, state transition models determine allowed results.

### 4.3. Invariant-Based Oracles

Invariant-based oracles verify a property that must hold before and after an operation or across all valid states.

Example with inventory:

\[
 Q_{\text{available}} = Q_{\text{on hand}} - Q_{\text{reserved}}
\]

Suppose a product rule defines available quantity as on-hand quantity minus reserved quantity. When reserving 2 more units, if on-hand quantity is 10 and prior reserved quantity is 3, the expected result is reserved quantity becoming 5 and available quantity remaining 5. Beyond checking both values, verify that the overall relation still holds after the operation.

Some common invariants:

| Domain | Illustrative Invariant | What to Verify |
|---|---|---|
| Inventory | Available quantity is non-negative and does not exceed on-hand | Reserve, release, and confirm order |
| Finance | Total debits and credits balance in double-entry ledger per rules | Create, cancel, and reverse transactions |
| Reservations | One resource cannot have two overlapping active bookings if prohibited by rules | Concurrent bookings and schedule changes |
| Identity | Records can only be accessed within permission scope | Read, edit, export, and API access |
| Relational data | Referencing records must point to valid objects per constraints | Create, delete, and update links |
| Transactions | A unique transaction ID maps to one business outcome per contract | Retries and duplicate message handling |

Invariants must be stated with scope, timing, and exceptions. For example, available quantity might temporarily go negative in a system that permits backorders; in that case, "non-negative" is not an invariant across all states.

### 4.4. Reference-Model-Based Oracles

A reference model is an independent calculation or simulation, simpler than the real system yet based on the same approved specification. It is useful when results involve many combinations or are hard to calculate manually.

For example, the team can build an independent spreadsheet to calculate tiered fees, then compare API results against the spreadsheet. Formulas in the spreadsheet must be checked using verified examples and its version saved. If the spreadsheet was built by copying logic from the source code under test, defects can be repeated on both sides.

### 4.5. Comparison Oracles and Differential Testing

Differential testing compares the results of two or more implementations expected to be equivalent on the same inputs. For example, a new data parser and an approved version both process a set of inputs.

Discrepancies are signals to investigate, not automatic proof that the new implementation is wrong. Confirm whether the two versions share the same scope, configuration, data, and rules. If the reference version is outdated, comparison results cannot serve as the final oracle.

### 4.6. Relation-Based Oracles (Metamorphic Testing)

When knowing the exact result for a single input is difficult, you can verify relations between results of multiple related inputs. Such a relation is called a *metamorphic relation*.

For example:

- If reserved quantity increases while on-hand inventory and other conditions remain unchanged, available quantity must not increase.
- If input elements are reordered where business logic is order-independent, the result set must be equivalent.
- If the same request is resent with the same idempotency key within its validity scope, the number of business effects does not increase per published rules.
- If a user's permissions are reduced, the dataset they can access must not expand.

Relations must be derived from product rules. For instance, "increasing quantity always increases total price" can be false if the system has tiered discounts. State the preserved conditions and exceptions before using a relation to draw conclusions.

## 5. Writing Invariants as Concrete Test Conditions

An invariant must be precise enough to be verified with data. You can use the structure:

> Within scope [object and conditions], at [time or state], relation [condition] must always hold.

For example:

- In a warehouse disallowing over-allocation, at all times after an operation completes, reserved quantity must not exceed on-hand quantity.
- For a paid order, the total amount recorded in transactions must match the amount due according to the confirmed order version.
- For a user lacking permission to view a record, all supported access channels must reject access and disclose no protected data fields.

### 5.1. Verifying Invariants Before and After an Operation

Record the initial state, perform the operation, read the post-state, and recompute the relation. With the inventory example:

| Quantity | Before Operation | Operation | Expected After Operation |
|---|---:|---|---:|
| On-hand | 10 | Unchanged | 10 |
| Reserved | 3 | Reserve 2 more | 5 |
| Available | 7 | Recomputed per rule | 5 |

Verify both the calculation and related impacts. If reservation fails, reserved and available quantities must remain unchanged per confirmed rules.

### 5.2. Verifying Invariants Across Operation Sequences

An individual state may be valid while a sequence of operations triggers a defect. Example:

1. A user reserves 2 units.
2. The user cancels the reservation.
3. Another user reserves 2 units.
4. The system receives a duplicate redelivery of the old cancellation message.

After each step and after the system finishes processing the message, invariants on reserved and available quantities must still hold. Testing operation sequences helps catch duplicate update or out-of-order handling defects that a single test case might miss.

### 5.3. Invariants in Concurrent Processing

When multiple requests occur nearly simultaneously, each individual request's result may look valid while their combined outcome violates rules. For example, two users simultaneously book the last spot. If rules permit only one user to hold the spot, the system must ensure at most one request succeeds.

Test cases must specify initial data, number of concurrent requests, synchronization of send timing, and combined outcome. The oracle here is resource uniqueness, not necessarily a specific response order if the specification defines no tie-breaking winner order.

## 6. Precision and Determinism of Expected Results

Not every result can be compared using exact equality. Comparison methods must match the data type and contract.

### 6.1. Exact Results

Use exact comparison when values have a finite domain and the contract requires exact matching, such as status codes, identifiers, enum values, integer quantities, or normalized strings.

Example: order status after confirmed payment must be `PAID` if the specification mandates that exact status. Do not use a "contains PAID" string check because it might accept wrong content.

### 6.2. Floating-Point Numbers and Allowed Error

For floating-point results from approximate calculations, absolute or relative error bounds may be needed. Tolerances must be specified from the specification or business requirements, not chosen ad hoc just to make tests pass.

Absolute error:

\[
|actual - expected| \leq \epsilon
\]

Relative error:

\[
\frac{|actual - expected|}{|expected|} \leq \epsilon
\]

For expected values equal to or near 0, separate handling rules must be defined to avoid unstable division. For currency, prioritize defining storage rules, smallest unit, and business rounding; do not use arbitrary floating-point tolerances to mask a one-unit currency discrepancy.

### 6.3. Value Ranges and Conditions

Some results are specified as ranges or conditions, such as response time not exceeding a threshold in a defined measurement environment, or an evaluation score falling within an interval. Expected results need to document inclusive vs. exclusive bounds, measurement methods, and environmental conditions.

If a requirement only says "fast" or "stable", that is insufficient to establish a quantitative oracle. Approved thresholds, load, environment, and measurement methods are required.

### 6.4. Sets and Ordering

If order does not matter, compare sets by elements and duplication rules. If order has business meaning, verify positions as well. Do not compare lists in arbitrary order when the contract makes no ordering guarantee; conversely, do not ignore order if rules require prioritization or sorting.

### 6.5. Time and Time Zones

For dates and times, the oracle must specify time zone, format, precision, and boundary-time handling. The same instant can be displayed differently across time zones. For deadlines, clarify whether the condition is before, through, or inclusive of the exact expiration instant.

For reproducible testing, fix the clock or use simulated time when supported by the system. Specify exact input timestamps and time zones instead of using undefined phrases like "today" or "end of day".

## 7. Oracles for Asynchronous Systems and Non-Deterministic Results

### 7.1. Intermediate States and Completion Conditions

In asynchronous systems, the initial response may only confirm request receipt. The oracle needs to distinguish:

- Request acknowledged.
- Job in progress.
- Business operation completed successfully.
- Business operation rejected or failed.
- Result undetermined because final evidence is not yet available.

Expected results should specify expected states at each point or conditions indicating completion. Do not demand that the final state appear immediately after the acknowledgement response if the contract permits deferred processing.

### 7.2. Eventual Consistency

For eventually consistent systems, data across components may differ for an acceptable duration. The oracle must describe:

- Which intermediate states are valid.
- Which condition indicates synchronization is complete.
- Maximum convergence time limit if committed.
- Which invariants must hold even before convergence.

For example, after an order is confirmed, a read replica may update with delay. The test case must check that data converges within the specified limit, while also verifying the system did not create two orders or lose transaction links in the meantime.

### 7.3. Probabilistic or Environment-Dependent Results

Some features do not return identical results across every run, such as recommendations, random allocation, optimization algorithms, or processing dependent on real-time data. In those cases, the oracle can check:

- Mandatory constraints that must be satisfied.
- Specified result ranges or distributions.
- Validity of each individual result.
- Relations between inputs and outputs.
- Statistical quality across a sufficiently large number of runs, if the specification has quantitative criteria.

Do not compare random output against a fixed string if the contract does not guarantee determinism. Seeds or environmental data may be fixed in tests when supported by the system and appropriate for the objective.

## 8. Complete Example: Testing Inventory Reservation

Suppose an approved business specification states:

- A SKU in a warehouse has an on-hand quantity and a reserved quantity.
- Available quantity is calculated as on-hand quantity minus reserved quantity.
- The system accepts reservations only when the requested quantity is a positive integer and does not exceed available quantity.
- When reservation succeeds, reserved quantity increases by exactly the requested quantity.
- When rejected, reserved quantity remains unchanged.
- Each reservation request has a unique request ID; repeated processing of the same ID creates no additional reserved quantity per contract.

This is an illustrative rule set. Real projects must confirm availability calculation, reservation hold duration, expiration handling, and uniqueness scope of request IDs.

### 8.1. Identifying Oracles

| Source | Rule | Used to Verify |
|---|---|---|
| Specification `INV-AC-01` | Accepts only positive integer quantities | Valid input data |
| Rule `INV-BR-02` | Requested quantity does not exceed available | Accept or reject branch |
| Invariant `INV-INV-01` | Available = on-hand − reserved | Pre- and post-operation data relation |
| Rule `INV-BR-03` | Rejection does not change reserved quantity | Negative impact on failure |
| Contract `INV-API-01` | Request ID identifies reservation operation | Duplicate submission handling per contract |

IDs in the table are solely to illustrate traceability.

### 8.2. Deriving Expected Results

Initial state:

- SKU: `SKU-01`.
- Warehouse: `WH-01`.
- On-hand: 10.
- Reserved: 3.
- Available: (10 - 3 = 7).
- Request ID: `REQ-1001`.

| Test Case | Requested Quantity | Expected Result per Oracle |
|---|---:|---|
| TC-INV-01 | 1 | Accepted; reserved = 4; available = 6 |
| TC-INV-02 | 7 | Accepted; reserved = 10; available = 0 |
| TC-INV-03 | 8 | Rejected; reserved remains = 3; available remains = 7 |
| TC-INV-04 | 0 | Rejected for not being a positive integer; reservation data unchanged |
| TC-INV-05 | -1 | Rejected; reservation data unchanged |
| TC-INV-06 | 1, resent with same request ID | Only one reservation effect per contract; query result reflects same request |

### 8.3. Detailed Test Case

**TC-INV-02 — Reserve Exact Total Available Quantity**

- **Oracle links:** `INV-AC-01`, `INV-BR-02`, `INV-INV-01`.
- **Objective:** Verify reservation acceptance condition when requested quantity equals available quantity.
- **Preconditions:** Warehouse `WH-01` has SKU `SKU-01`, on-hand is 10, reserved is 3.
- **Data:** Request to reserve 7 units, request ID `REQ-1001`.
- **Steps:** Send request to reserve 7 units; read response; query inventory state after operation completes.
- **Expected results:** Request is accepted; reserved quantity equals 10; available quantity equals 0; invariant (10 - 10 = 0) is satisfied.
- **Must not happen:** Must not reserve 8 units; must not create an additional duplicate reservation record for the same request ID.
- **Evidence:** Request ID, API response, and sanitized before/after inventory state.

### 8.4. Verifying Operation Sequences

After a successful reservation, perform a reservation release if supported by the product. The oracle must explicitly state by how much reserved quantity decreases, by how much available quantity increases, and to which state the reservation record transitions. If the release request is resent repeatedly, quantity invariants must continue to hold; inventory must not be credited back multiple times.

This example shows that specifications define acceptance conditions, business rules determine behavior under sufficient or insufficient stock, and invariants verify data relationships across every operation.

## 9. When Oracles Are Missing, Ambiguous, or Unobservable

Not all requirements have sufficiently detailed expected results. You may encounter phrases like "the system handles appropriately", "displays fast", "data must be consistent", or "appropriate users are allowed access". These phrases do not fully specify conditions, thresholds, or observation methods.

### 9.1. Turning Ambiguities into Confirmation Questions

| Unclear Phrasing | Question to Confirm | Impact on Oracle |
|---|---|---|
| "Responds fast" | What is the time threshold, where is it measured, and under what load? | Cannot determine performance pass/fail |
| "Consistent data" | Which fields must be consistent, between which systems, within what deadline? | Cannot determine intermediate states and completion conditions |
| "Appropriate user" | Which role, permission, or ownership relation is checked? | Cannot create representative authorization test data |
| "Calculate total accurately" | What are the calculation order, unit, and rounding rules? | Cannot derive expected amount |
| "Cancel successfully" | Which data, events, and side effects must change? | Cannot fully determine post-operation outcomes |

Ask questions answerable with concrete rules or values. Avoid generic questions like "is this requirement clear?".

### 9.2. Distinguishing Assumptions from Confirmed Requirements

If analysis must continue while awaiting confirmation, record assumptions separately along with the confirming person, deadline, and affected test cases. Do not put assumptions into the official oracle section as if they were approved rules.

Depending on project process, the test case can be marked `BLOCKED`, `PENDING CLARIFICATION`, or an equivalent status. Once decided, update expected results and link the source before executing or drawing conclusions.

### 9.3. When Results Cannot Be Observed Directly

Some effects occur inside queues, external services, or controlled data stores. Identify valid observation points such as correlation IDs, transaction status, emitted events, audit records, or authorized queries. If there is no way to collect evidence, document the limitation rather than claiming verification.

In black-box testing, it is not necessarily required to read the database directly if the contract only permits verification via API or UI. Choose evidence appropriate to the test's scope and access permissions.

## 10. Ensuring Oracle Quality

A reliable oracle should satisfy the following characteristics:

1. **Authoritative:** originates from approved specifications, rules, contracts, or invariants.
2. **Independent:** does not use the SUT's own output as the answer key without independent verification.
3. **Specific:** defines data, conditions, results, and applicability scope.
4. **Consistent:** does not conflict with other authoritative sources; if conflicts occurred, a resolution decision exists.
5. **Versioned:** clearly states which release, configuration, or point in time the oracle applies to.
6. **Observable:** has a way to collect evidence to compare actual results.
7. **Reproducible:** data and conditions are clear enough for others to rerun and reach the same conclusion within the scope of determinism.
8. **Traceable:** linkable back to source requirements or rules.

Not every oracle yields a single value. An oracle can be a range, a set of valid results, a relation, or an invariant condition. What matters is that evaluation rules are defined before looking at actual results.

## 11. Common Mistakes When Constructing Expected Results

| Mistake | Consequence | Fix |
|---|---|---|
| Using current SUT output as the answer key | Implementation bugs can be legitimized | Use verified requirements or independent models |
| Writing only "success" or "failure" | Unclear which data and states must be verified | State values, states, side effects, and what must not occur |
| Using wrong document versions | Expectations do not match active requirements | Record ID, version, and approval status |
| Inventing invariants | May flag valid behavior as defects | Confirm scope, exceptions, and source of invariant |
| Ignoring units or rounding | Hard-to-explain calculation discrepancies | Document units, precision, and rounding rules |
| Exact comparison on non-deterministic outputs | Tests fail randomly or are flaky | Use specified ranges, sets, relations, or statistical criteria |
| Checking final state too early | Misinterprets async processing as failure | Define intermediate states and completion conditions |
| Failing to check negative impacts | May miss unintended data changes or events | Explicitly state data to preserve and effects not to create |
| Not saving source links | Hard to update tests when requirements change | Attach source ID and version to test case |
| Hiding unclear points behind assumptions | Test conclusions lack grounding | Log questions, pending status, and confirming owner |

## 12. Checklist Before Finalizing Oracles and Expected Results

- [ ] Every expected result has an identified oracle source.
- [ ] The source has a clear version, approval status, and applicability scope.
- [ ] Business rules and dependent conditions are applied correctly.
- [ ] Invariants have specific scope, timing, and exceptions.
- [ ] Inputs, preconditions, and initial state are sufficient to derive results.
- [ ] Expected results specify relevant responses, states, data, and impacts.
- [ ] Conditions that must remain unchanged or must not occur are recorded.
- [ ] Units, precision, time zones, ordering, and rounding are specified when needed.
- [ ] Asynchronous results have intermediate states and completion conditions.
- [ ] Non-deterministic results are evaluated using appropriate ranges, sets, relations, or criteria.
- [ ] Conflicts and assumptions are recorded with an owner responsible for confirmation.
- [ ] Evidence can be collected and traced to both test cases and oracle sources.

When oracles are clear, testers can explain why a result is considered right, wrong, or lacking sufficient evidence. Specifications state required behavior, business rules determine decisions to execute, and invariants help verify relationships that must be maintained throughout processing.
