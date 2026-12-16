# Expected Results, Actual Results, and Comparison Basis

An order-creation API returns HTTP 201. At a glance, the request appears successful. Yet was the order actually saved? Is the total amount correct? Was inventory deducted twice? Was the confirmation email accidentally sent to someone else? If the user resends the request after a connection drop, does the system create a second order? An HTTP status code is only part of the outcome; to conclude whether a test case passes or fails, the team must define **what must happen, what actually happened, and the basis for comparing the two**.

In software testing, the **expected result** describes the correct state or behavior according to the case's requirements and conditions. The **actual result** is what is observed during execution. The **comparison basis (test oracle)** is the source of rules, reference data, calculations, contracts, or methods that determine whether the actual result conforms to the expected result.

These three components form the foundation of test case evaluation. If expected results are vague, actual results are gathered from the wrong source, or the oracle depends on the very logic under test, the test can report a false PASS or false FAIL. This lesson guides you on writing verifiable expected results, capturing actual results with sufficient context, choosing an independent oracle, and performing comparisons suited to data, state, time, and distributed systems.

This lesson belongs to the **Test Cases and Suites** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds foundations from distinguishing error, defect, and failure to verification, validation, testing levels, and testing types; learners design test cases, prepare data and environments, choose manual or automated testing, log defects, and evaluate risk-based coverage. This lesson focuses on evidence and result adjudication so that every verdict is explainable, reproducible, and traceable.

## Learning Objectives

After this lesson, you can:

1. Distinguish expected result, actual result, test oracle, observation, evidence, and verdict.
2. Write specific, measurable, or observable expected results, including primary outcomes, post-states, and critical side effects.
3. Select oracles from requirements, acceptance criteria, contracts, business rules, reference data, invariants, or expert judgment.
4. Collect actual results from responses, UI, databases, logs, traces, files, message queues, and authoritative sources.
5. Choose exact, tolerance-based, structural, state-based, or statistical distribution comparisons.
6. Handle time, decimals, ordering, random data, eventual consistency, and non-deterministic outcomes.
7. Distinguish FAIL from BLOCKED, INCONCLUSIVE, execution errors, and flaky tests.
8. Log defects using expected results, actual results, reproduction steps, evidence, and impact.
9. Design automated assertions or manual verification steps without creating an oracle improperly coupled to the implementation.

## 1. Three Core Components of a Test Verdict

### 1.1. Expected Result

The expected result answers the question: **if the software behaves correctly according to requirements under the specified conditions, what must happen?**

An expected result may describe:

- Return values or displayed content.
- An object's state before and after an action.
- Records created, updated, or left unchanged.
- Events, notifications, or side effects that must occur.
- Rejection behavior, error codes, and limits on disclosed information.
- Timing, throughput, latency, or resource thresholds.
- Recovery behavior after timeouts, retries, or interruptions.
- What a user can understand and accomplish in a task.

Expected results must not merely state "succeeds", "correct", "displays well", or "no errors". Those phrases fail to specify what is checked or what evidence suffices to conclude.

Example of a weak expected result:

> Order placed successfully.

Clearer expected result:

> For an ACTIVE customer, a cart with one in-stock item, and sandbox payment returning SUCCESS, the system creates exactly one order in CONFIRMED state, total amount equals 245,000 VND per approved pricing rules, stock decreases by exactly two units, and the response returns a queryable order ID. No additional order or transaction is created when resending the same request with a valid idempotency key.

The second expected result specifies conditions, primary outcome, post-state, and retry behavior. The team still needs to separate into distinct assertions/conditions if parts have different evidence sources or risk levels.

### 1.2. Actual Result

The actual result answers the question: **what actually happened during the specific execution?**

The actual result is not what the tester thinks happened or what the application claims unverified. It must rest on traceable observations and evidence.

Example actual results:

- API returns HTTP 201, body contains order ID ORD-104.
- Record ORD-104 exists in CONFIRMED state.
- Total amount in the record is 250,000 VND.
- Stock decreases from 5 to 3.
- Logs show two request IDs linked to two different order IDs.
- Sandbox mailbox records two confirmation messages.

Actual results must be tied to the run, build, environment, data, timestamp, and account. The same test case across two builds or two environments can produce different actual results.

### 1.3. Test Oracle – The Basis for Knowing the Right Result

A **test oracle** is the source or method used to determine the expected result, or to evaluate whether the actual result satisfies the condition under test.

Oracles can come from:

- Approved requirements and acceptance criteria.
- API contracts, schemas, or specifications.
- Business rules confirmed by the owner.
- Independent calculation from input data.
- Data or state invariants.
- Verified reference datasets.
- Applicable standards, policies, or regulations.
- Expert evaluation or user feedback under a defined methodology.

An oracle does not have to be a fixed scalar value. For performance, the oracle may be a P95 threshold under a described load. For usability, the oracle may be task completion criteria and required assistance level. For randomized testing, the oracle may be a set of invariants that must always hold.

### 1.4. Observation, Evidence, and Verdict

| Component | Question | Example |
| --- | --- | --- |
| **Observation** | What was seen? | Response returned 201 and order ID ORD-104 |
| **Evidence** | What data supports the observation? | Saved response, read-only query, trace, timestamp |
| **Oracle** | What is the basis for knowing correctness? | Order rules and approved price table |
| **Expected** | What must happen? | One CONFIRMED order, total 245,000 VND |
| **Actual** | What happened? | One CONFIRMED order, total 250,000 VND |
| **Verdict** | What is the conclusion? | FAIL because total amount mismatches oracle |

A 201 response is an observation; it does not by itself prove the order was persisted properly. A screenshot is evidence of UI content at the moment of capture; it does not prove database state or sent notifications. Each source has its own value and limitations.

## 2. Writing Verifiable Expected Results

### 2.1. Start from Test Condition and Preconditions

Expected results must tie to a specific test condition. Before writing, determine:

1. Which object or behavior is being verified?
2. What are the initial state and preconditions?
3. Which action and input data are used?
4. Which rule or requirement defines the right result?
5. Which states and side effects must be checked?
6. When is completion recognized and is there a timeout?

If a test case does not specify initial state, the expected result may be invalid. For example, "stock decreases by one" only makes sense when prior stock, order quantity, reservation mechanism, and update timing are known.

### 2.2. Expected Results Include Primary Outcomes and Post-States

For data-writing operations, examine all of these:

- **Primary outcome:** direct response or behavior.
- **Persisted state:** state saved in the authoritative source.
- **Related state:** related records that must remain consistent.
- **Side effects:** events, notifications, payments, audits, or background jobs.
- **Forbidden effects:** things that must not happen.

Example when cancelling an order:

| Aspect | Expected |
| --- | --- |
| Response | Returns cancellation result per contract |
| Order state | Transitions from CONFIRMED to CANCELLED |
| Inventory | Restores exact reserved quantity per rule |
| Payment | Refunds or voids per transaction state and policy |
| Notification | Emits one cancellation notification if required |
| Forbidden effect | Does not create a new order, does not refund twice |

One case may require multiple test conditions so each post-state is verified explicitly.

### 2.3. Expected Results for Rejected Behavior

The expected result of a negative test is not merely "request errors". Describe:

- Action is rejected per contract.
- Sensitive data is not returned.
- Data state remains unchanged.
- No unauthorized side effects are created.
- Response has appropriate code and message.
- Audit/logs are written per policy if required.

Example: student B requests to view student A's submission. Expected is that B receives no private content or metadata, records remain unchanged, and the system responds per access policy. The contract may use 403 or 404; the test must follow the approved design decision.

### 2.4. Expected Results for Non-Functional Conditions

Expected results can be quantitative thresholds or criteria:

| Attribute | Expected Result to Define |
| --- | --- |
| Performance | P95/P99, throughput, concurrency, measurement window, load profile |
| Reliability | Completion rate, recovery time, post-failure invariants |
| Security | Allowed/denied actions, undisclosed data, unchanged state |
| Compatibility | Behavior across supported browsers/devices/OS and versions |
| Usability | Task completion criteria, assistance level, operation errors, and collection method |
| Accessibility | Criteria for keyboard, focus, labels, structure, and assistive tech per requirements |

Never use "fast", "stable", or "secure" without defining conditions, measurements, and thresholds.

## 3. Choosing Reliable Oracles

### 3.1. Oracles from Requirements and Acceptance Criteria

Approved requirements are a common source for building expected results. Determine:

- Which requirement version applies to the build?
- Which conditions and exceptions are defined?
- Are there measurable criteria or illustrative examples?
- Who has authority to clarify conflicting text?
- Did requirements change after the test case was written?

If a requirement says "system responds quickly" without a threshold, the team lacks a clear quantitative oracle. Clarify with the product owner/BA or authorized stakeholder before declaring performance passed.

### 3.2. Oracles from API Contracts or Schemas

A contract can define:

- HTTP status and response structure.
- Types, required fields, enums, and constraints.
- Authentication, authorization, and error rules.
- Idempotency, retry, and version compatibility behavior.
- Event schemas and message semantics.

A contract is only an oracle for what it describes. If a schema says the `status` field is a string without defining valid state transitions, the test still needs another business rule source.

### 3.3. Oracles from Independent Calculations

For calculations, expected results should be derived from approved rules and computed independently of the implementation.

For example:

~~~text
goods_total = 2 x 125,000 = 250,000 VND
discount = min(10% x 250,000, 50,000) = 25,000 VND
shipping = 20,000 VND
expected_total = 250,000 - 25,000 + 20,000 = 245,000 VND
~~~

If the test calls the application's own `calculateTotal` function to generate the expected value, a single defect can make both actual and expected identically wrong. This is an **implementation-dependent oracle**. For critical calculations, use independent formulas, verified reference tables, or examples approved by product/finance.

### 3.4. Oracles from Invariants

An invariant is a condition that must always hold within a state scope.

For example:

- Total CONFIRMED students does not exceed class capacity.
- Total refunded amount does not exceed total paid amount.
- One idempotency key produces only one unique business outcome per contract.
- A submission belongs to exactly one owner per the data model.
- Users cannot read resources outside their permission scope.
- Balances are non-negative if the business forbids negative balances.

Invariants are useful when multiple valid outcomes exist or enumerating individual values is hard. In property-based testing, tests can generate many inputs and verify invariants instead of comparing a single fixed expected value.

### 3.5. Oracles from Reference Data

Reference data can be catalogs, price lists, exchange rates, code sets, classification tables, or standard datasets. Record:

- Data source and responsible owner.
- Version or effective timestamp.
- Cleaning and normalization rules.
- How missing or conflicting data is handled.
- How updates occur when underlying data changes.

Do not treat a production record as the expected value merely because it exists. That data may already be wrong or have changed over time.

### 3.6. Expert Oracles and User Oracles

For domain content, UX, or judgment-based outcomes, the oracle may require experts or representative users:

- Experts confirm business rules, classifications, or expected outcomes.
- Users execute tasks and are observed against defined criteria.
- Evaluation panels use an agreed rubric or rating scale.

Record the evaluator, methodology, criteria, and limitations. Do not turn a personal opinion into a universal rule without basis.

## 4. Anti-Patterns: When Expected Results Are Dependent or Unclear

### 4.1. Using the Same Implementation to Compute Expected Results

For instance, a test calls the application's tax calculation function to obtain the expected value, then calls the API and compares actual to expected. If the tax function has a bug, both values can be equally wrong and the test still PASSES.

Remediation:

- Compute expected results with an independent formula.
- Use business-confirmed example sets.
- Check boundary cases against a separate reference source.
- If differential testing is needed, compare multiple independent implementations while still verifying the root rule.

### 4.2. Overly Vague Expected Results

Expected results like "displays properly", "no error", "saved successfully", or "good security" do not specify verifiable criteria.

Fix by explicitly stating:

- Which field or state?
- Which value or range?
- Which data source?
- Which point in time?
- Which side effects are allowed or forbidden?
- Which conditions make the case BLOCKED/INCONCLUSIVE?

### 4.3. Taking Current Unapproved Behavior as Expected

If the product currently charges 250,000 VND while the approved requirement specifies 245,000 VND, do not edit the expected result to 250,000 just to make the test green. Current behavior is the actual result; it does not automatically become the oracle.

When requirements and implementation conflict:

1. Preserve the actual result evidence.
2. Verify requirement version and scope.
3. Ask the authorized decision-maker to resolve.
4. Log a defect or change request as appropriate.
5. Update expected results only after an official decision.

### 4.4. Checking Only the Response and Ignoring Post-States

An API returning 200 without saving data can still be marked PASS by a test whose assertion only checks status. For write operations, check the authoritative data source or corresponding events/states.

### 4.5. Expected Results Tighter Than the Contract

If a contract allows an unsorted result list without guaranteeing order, the test should not enforce exact ordering just because one current run happened to return it that way. If timestamps have second-level precision, the test should not compare milliseconds. Expected results must reflect **what is promised**, not impose implementation details outside the contract.

## 5. Collecting Actual Results from Appropriate Sources

Actual results must be gathered from sources capable of proving what is under test. Each source may reflect only one layer of the system.

| Actual Source | Can Prove | Cannot Prove on Its Own |
| --- | --- | --- |
| UI/screenshot | Displayed content and state at observation time | Durable persisted data or correct backend permissions |
| HTTP/API response | Returned status, headers, and body | Completed side effects or consistency across other sources |
| Database/read model | Persisted state in the queried source | Whether the user actually sees or understands the result |
| Logs | Events recorded by the application | That events reflect final state if logged too early |
| Distributed trace | Request path, spans, timing, and instrumented errors | Business data correctness if payload is unchecked |
| Queue/event broker | Observed message publish/consume | That consumer processed properly or final side effects completed |
| File/object storage | Content, metadata, checksum, and access permissions | That UI/DB synchronized state |
| Metrics | Trends, distributions, and rates within a window | Root cause of a specific individual request |
| User observation | Behavior, completion level, and feedback in session | That all users share the exact same experience |

### 5.1. Choosing Authoritative Sources

An authoritative source is the designated source of truth for a given type of state. For example:

- The primary database may be the source of truth for order status.
- The payment provider reference may be the source of truth for payment transaction results.
- Object storage checksum may be the source for verifying file integrity.
- The audit store may be the source for sensitive action history.
- The API contract defines the response clients may rely upon.

No single source answers every question. An order may be confirmed in the database while the payment transaction remains pending at the provider. Check relevant systems according to final state and synchronization rules.

### 5.2. Collecting Traceable Actual Results

An observation should link to:

- Test run ID and test case ID.
- Build/commit/version.
- Relevant environment and configuration.
- Fixture, seed, or input data.
- Test account/role, without recording credentials.
- Timestamp and timezone.
- Request/correlation ID, entity ID, or message ID.
- Tool and version if affecting the outcome.
- Evidence reference and cleanup status.

If responses cannot be linked to records or traces, the team may not know which run produced the actual result, especially when tests execute in parallel.

### 5.3. Collecting Both Before and After States

For data-mutating tests, record:

1. **Before state:** state prior to execution.
2. **Action:** executed request or operation.
3. **Immediate response:** immediate return.
4. **After state:** state after processing.
5. **Related side effects:** events, notifications, payments, audits, or jobs.

Looking only at after state may miss that data was already wrongly altered beforehand. Looking only at the response may miss unpersisted updates or duplicate updates.

## 6. How to Compare Expected and Actual Results

Not every value should be compared using strict equality. Choose comparison methods based on semantics and contracts.

### 6.1. Exact Equality

Suitable when values must match strictly:

- Defined status codes or enums.
- Fixed IDs in fixtures.
- Integer quantities.
- String contents with an exact contract.
- Number of records to be created.
- File content checksums when bytes must be identical.

Example: if expected state is CONFIRMED and actual is PENDING, it FAILS if the contract requires synchronous processing to CONFIRMED before responding.

### 6.2. Structural and Semantic Comparison

JSON objects may not guarantee key ordering. If the contract does not specify ordering, parse and compare structurally rather than comparing raw strings.

Lists may be:

- Strictly ordered, such as event history.
- Unordered, such as permission sets.
- Ordered by a specific key, such as creation date lists.

Expected results must specify semantics. Do not sort actual results just to make a test PASS if ordering is part of the contract; conversely, do not FAIL solely because JSON key order changes when ordering has no meaning.

### 6.3. Tolerance-Based Comparison

Some measurements have bounded error or limited precision:

- Floating-point numbers.
- Timing measurements.
- Sensor measurements or approximate metrics.
- Arithmetic calculations with rounding rules.

Absolute or relative tolerance can be used:

~~~text
abs(actual - expected) <= epsilon
~~~

Where `epsilon` must be grounded in promised precision, not an arbitrary number chosen to make tests PASS easily.

For monetary amounts, avoid arbitrary floating point. Use the smallest currency unit (e.g., VND or cents per currency rules) or exact decimal types with approved rounding rules.

### 6.4. Range or Threshold Comparison

For example:

- Response time less than or equal to threshold.
- Temperature within range.
- Error rate not exceeding limit.
- File size not exceeding max size.

Expected results must define whether boundaries are inclusive. "Under 2 seconds" may mean strictly less than 2.0; "at most 2 seconds" usually means less than or equal to 2.0. Do not allow differing interpretations between test and product.

### 6.5. Invariant-Based Comparison

When multiple valid results exist, verify properties that must always hold:

- Total CONFIRMED students does not exceed capacity.
- Total refunds do not exceed total payments.
- No two active records share the same business key if uniqueness is required.
- A rejected request does not mutate data.

This is useful for concurrency and property-based testing.

### 6.6. Statistical Distribution Comparison

For performance or reliability, expected results are often criteria over a sample set:

- P95/P99 latency.
- Request success rate.
- Error rate within a time window.
- Recovery time.
- Duplicate record rate across a large number of attempts.

A single actual value is insufficient to conclude a percentile. Record load model, sample size, duration, warm-up, environment, percentile, and outlier handling per the agreed plan.

## 7. Comparison Scenarios Prone to Mistakes

### 7.1. Decimals and Currency

For instance, `0.1 + 0.2` in floating-point arithmetic may not equal `0.3` exactly. If the domain is money, use decimal or integer types in smallest units and apply rounding rules.

Expected results must state:

- Currency unit.
- Number of decimal places.
- Rounding point: per line item or on the final total.
- Rounding rule.
- Handling of taxes, fees, discounts, and allocations.

Do not round actual values in tests merely to ignore discrepancies disallowed by the business.

### 7.2. Time and Timezones

Comparing timestamps requires knowing:

- UTC or local time?
- Precision to seconds, milliseconds, or microseconds?
- Client or server time source?
- Are clocks synchronized?
- Is the deadline timestamp inclusive?
- How does the system handle DST or differing timezones?

If the expected value is when the server received the request, actual values from a client clock may drift. Use the appropriate time source and document timezone/precision.

### 7.3. Strings, Unicode, and Locale

Two strings may look identical visually yet differ in Unicode code points or normalization form. Comparisons must follow the contract:

- Case-sensitive or insensitive?
- Trim whitespace?
- Unicode normalization?
- Locale- or language-dependent?
- Sensitive to punctuation or visible whitespace?

Do not auto-normalize if exact content is part of the requirement, such as verification codes or signatures. For display names, rules may differ.

### 7.4. Ordering and Non-Deterministic Data

Database queries without `ORDER BY` generally do not guarantee order. If an API does not promise ordering, the test should compare element sets or inspect items by key. If the UI must sort by date, expected results must state the sort direction and tie-breaking rule when two timestamps are equal.

### 7.5. Generated IDs, Timestamps, and Auto-Generated Fields

Generated IDs or timestamps are usually unknown ahead of time. Instead of hardcoding values, check:

- ID exists and matches expected format.
- ID is unique within required scope.
- Timestamp falls within a reasonable range.
- ID links properly to the test run's resource.
- No extra records are created.

This is structural and relational checking, not exact value comparison.

### 7.6. Random Data and Property-Based Testing

When tests generate random data, save the seed, generator version, and generated inputs for reproduction. The oracle can be properties/invariants instead of fixed expected values.

For example:

- For all positive quantities within bounds, order total is non-negative.
- For all out-of-range inputs, the system rejects and creates no transaction.
- For any permutation of an item set where order is meaningless, calculated total remains unchanged.

If a test fails, record the specific seed and input; otherwise, results may be irreproducible.

## 8. Asynchronous Outcomes and Eventual Consistency

Many systems do not complete all side effects before returning a response. An API may return `202 Accepted`, after which a worker processes a message, updates the database, and sends notifications. In this situation, comparing actual results immediately against the final state can create false FAILS.

### 8.1. Defining Completion Conditions

Expected results must state clearly:

- Does the API confirm request acceptance or business completion?
- Which intermediate states are allowed?
- Which event signals processing completion?
- Which data source is the authoritative source?
- What is the maximum wait timeout?
- If timed out, is the verdict FAIL or BLOCKED per test objective?

Example: an API returning 202 means the request was accepted, not that the file is stored and downloadable. The test must wait for state `PROCESSING` to transition to `SUBMITTED` under defined conditions and timeout.

### 8.2. Conditional Polling Instead of Fixed Sleep

Do not use a 5-second sleep and assume everything finished. Instead, poll state conditionally with a timeout:

~~~python
deadline = monotonic_now() + timeout_seconds

while monotonic_now() < deadline:
    state = read_submission(submission_id)
    if state == "SUBMITTED":
        break
    if state == "FAILED":
        raise AssertionError("Submission failed")
    wait_short_interval()
else:
    raise TimeoutError("Submission did not reach a terminal state")
~~~

This is illustrative pseudocode; real implementations must control query frequency and distinguish test timeouts from product timeouts. Polling must be bounded and not overload the system.

### 8.3. Checking Event Ordering and Final State

A system may emit events late or repeatedly. Expected results must define:

- Which events must appear?
- Can duplicates occur?
- Is ordering mandatory?
- Can consumers handle duplicate events idempotently?
- Which final state must be reached?

Do not merely confirm a message entered a queue and conclude the business flow succeeded. Check the consumer and final state if that is the objective.

## 9. Non-Deterministic, Unstable Results, and Flaky Tests

### 9.1. Nondeterminism

Some outcomes vary legitimately across time or environments:

- Job processing order.
- Auto-generated IDs.
- Timestamps.
- Latency distributions.
- Outcomes dependent on external services.
- Parallel scheduling and resource contention.

Not every difference is a defect. Tests must specify what must be fixed, what has a valid range, and what invariants must hold.

### 9.2. Flaky Tests

A flaky test is a test that intermittently PASSES and FAILS under supposedly equivalent conditions, with no product change explaining it. Causes may include:

- Race conditions or improper synchronization.
- Shared test data across tests.
- Insufficient or excessive fixed sleeps.
- External environment/service dependencies.
- Unstable oracles or system clock issues.
- Self-cleanup or another test deleting data currently in use.
- Unstable UI locators.

Do not solve flakiness with infinite retries or arbitrary timeout increases. Capture logs, seeds, traces, timestamps, and fixture states to identify the source of variance.

### 9.3. Verdicts When Evidence Is Insufficient

| Verdict | When Used | Example |
| --- | --- | --- |
| **PASS** | Actual satisfies expected per oracle and defined scope | Order saved properly, total matches, and no extra side effects |
| **FAIL** | Verified deviation of actual from expected | Wrong total or unauthorized user reads data |
| **BLOCKED** | Cannot execute due to missing mandatory preconditions | Payment sandbox environment unavailable |
| **INCONCLUSIVE** | Executed/observed but evidence or oracle insufficient to conclude | API returned 202 but no source confirms final state |
| **NOT RUN** | Case not yet executed | Not yet run on in-scope mobile browser |

A test timeout can be FAIL if timeout itself is the product behavior under test and the threshold is defined. It can be BLOCKED if the test environment lost connectivity out of scope. It can be INCONCLUSIVE if the timeout source cannot be determined. Examine the objective and evidence before classifying.

## 10. Process for Comparing Expected and Actual Results

A repeatable process can follow these steps:

1. **Define objective:** condition, requirement/risk, and build to verify.
2. **Lock oracle:** rule source, version, formula, or threshold.
3. **Prepare fixtures:** data, initial state, accounts, and dependencies.
4. **Record before state:** capture state before execution.
5. **Execute:** run action per procedure.
6. **Collect actual:** gather response, UI, records, logs, traces, files, or metrics from proper sources.
7. **Wait for completion:** per business conditions and defined timeout if asynchronous.
8. **Normalize validly:** handle format, timezone, precision, or ordering per contract.
9. **Compare:** exact, structural, tolerance, range, invariant, or statistical.
10. **Evaluate verdict:** PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT RUN based on evidence.
11. **Store evidence and clean up:** attach metadata, mask sensitive data, and clean up fixtures.
12. **Respond:** log defects or update tests/oracles when needed.

~~~mermaid
flowchart TD
    A["Test condition and requirement"] --> B["Lock oracle / expected"]
    B --> C["Prepare fixture and record before state"]
    C --> D["Execute test procedure"]
    D --> E["Collect actual from appropriate sources"]
    E --> F{"Completion condition reached?"}
    F -- "Not yet, within timeout" --> E
    F -- "Timed out / missing evidence" --> G["BLOCKED or INCONCLUSIVE by cause"]
    F -- "Yes" --> H["Normalize per contract"]
    H --> I["Compare against expected"]
    I --> J{"Matches oracle?"}
    J -- "Yes" --> K["PASS"]
    J -- "No" --> L["FAIL and log defect"]
    K --> M["Store evidence and clean up"]
    G --> M
    L --> M
~~~

## 11. End-to-End Example: Ordering and Calculating Total

### 11.1. Assumed Rules

A store has these rules:

- Product P-100 price is 125,000 VND.
- Customer orders 2 items.
- Code SAVE10 reduces goods total by 10%, up to 50,000 VND.
- Shipping fee is 20,000 VND and is not discounted.
- Sandbox payment returns SUCCESS.
- One valid request creates exactly one CONFIRMED order.
- Stock decreases by exactly 2 units.

### 11.2. Building an Independent Expected Result

~~~text
goods_total = 2 x 125,000 = 250,000 VND
discount = min(10% x 250,000, 50,000) = 25,000 VND
shipping = 20,000 VND
expected_total = 250,000 - 25,000 + 20,000 = 245,000 VND
~~~

Expected results for the test case:

| Aspect | Expected |
| --- | --- |
| API | Returns status and order ID per contract |
| Order | Exactly one order in CONFIRMED state |
| Total | 245,000 VND |
| Discount | 25,000 VND |
| Shipping | 20,000 VND |
| Inventory | Decreases from 5 to 3 |
| Payment | One successful sandbox transaction linked to order |
| Retry | Same idempotency key creates no second order/transaction |

### 11.3. Collected Actual Results

Suppose the run records:

- API returns 201 and order ID ORD-104.
- Database has one order ORD-104 in CONFIRMED.
- Total amount is 250,000 VND.
- Discount is stored as 25,000 VND.
- Shipping is stored as 20,000 VND.
- Stock decreased from 5 to 3.
- Payment sandbox has one SUCCESS transaction.

### 11.4. Comparison and Verdict

| Condition | Expected | Actual | Verdict |
| --- | --- | --- | --- |
| Order creation | One CONFIRMED order | One CONFIRMED order | PASS |
| Total amount | 245,000 VND | 250,000 VND | FAIL |
| Discount | 25,000 VND | 25,000 VND | PASS |
| Shipping | 20,000 VND | 20,000 VND | PASS |
| Inventory | 5 → 3 | 5 → 3 | PASS |
| Payment | One SUCCESS transaction | One SUCCESS transaction | PASS |

The proper verdict is that the test case has one FAIL condition on total amount, even though many other conditions PASS. Do not declare the entire order placement PASS merely because the API returned 201 and payment succeeded. Also do not jump to root-cause assumptions immediately; inspect total persistence, response rendering, and actual formula.

### 11.5. Logging the Defect

~~~text
Title: Order total does not subtract SAVE10 discount
Test case: TC-ORDER-04
Build/environment: B-12 / integration
Precondition: P-100 price 125,000 VND, stock 5, SAVE10 valid
Steps: Add 2 items, apply SAVE10, shipping fee 20,000 VND, sandbox payment
Expected: 245,000 VND per approved formula
Actual: 250,000 VND in order record
Evidence: order ID ORD-104, sanitized payment reference, request ID, fixture price table
Impact: Customers may be overcharged 5,000 VND in this scenario
Verdict: FAIL
~~~

Defects need sufficient evidence to reproduce, without putting real payment details or credentials into the report.

## 12. Example: Comparing Access-Denied Results

Suppose student A owns submission S-A. Student B sends a request to read S-A.

Expected:

- Server rejects per contract.
- Response contains no private content or metadata of S-A.
- Database does not change.
- No download link or access-granted message is produced.
- Audit event is logged if required by policy.

Actual may include:

- HTTP 403.
- Returned body has only error code `ACCESS_DENIED`.
- No submission data in response.
- Record unchanged.
- Audit has denied event with actor B and resource S-A.

If the API returns 403 yet the body still contains filename and private content, the test still FAILS on confidentiality. If the response is 404 by design to avoid disclosing resource existence, that can be PASS when all other conditions hold. Status codes cannot replace checking payload content and side effects.

## 13. Automating Assertions and Comparisons

### 13.1. Each Assertion Should Check One Meaningful Thing

A test can have multiple assertions, and each assertion should clearly express a condition:

~~~python
assert response.status_code == 201
assert order.status == "CONFIRMED"
assert order.total_minor_units == 245000
assert inventory.available_quantity == 3
assert payment.successful_transaction_count == 1
~~~

The illustrative example assumes smallest currency units per the application schema. In practice, verify each authoritative actual source and ensure assertions check the exact same test run.

### 13.2. Helpful Assertion Messages

When a test fails, the message should state:

- Which condition failed.
- What expected and actual were.
- Related entity/request IDs.
- Build, fixture, and environment.
- Evidence source or artifact link.

Avoid generic messages like "assertion failed" or printing full payloads containing sensitive data.

### 13.3. Comparing Objects with Non-Deterministic Fields

If a response has auto-generated IDs or timestamps, you can:

- Check the field exists and matches format.
- Check timestamp falls within an allowed range.
- Compare business fields with clear expected values.
- Explicitly ignore fields outside the test objective.
- Still verify the ID links to the exact record of the test run.

Do not ignore the entire response because of a few dynamic fields. Also do not exclude sensitive fields from assertions if those fields are the target under test.

### 13.4. Avoid Self-Updating Expected Results to Pass

Do not automatically update snapshots or expected values whenever actual output changes without review. Snapshot testing can be helpful for UI or data structures, but snapshots require inspection upon update. If the actual result is wrong, overwriting expected results merely hides defects.

## 14. Reporting Verdicts and Managing Uncertainty

### 14.1. PASS Does Not Mean Everything Is Correct

PASS means a specific condition met the oracle under the recorded build, environment, data, and scope. It does not prove other unexecuted conditions or that all behavior in production is correct.

### 14.2. FAIL Requires a Verifiable Deviation

FAIL applies when actual differs from expected per oracle under valid test conditions. If the environment was unready or fixtures were faulty, there may not be grounds to blame the product.

### 14.3. BLOCKED and INCONCLUSIVE

- **BLOCKED:** cannot execute because prerequisites or dependencies are unavailable.
- **INCONCLUSIVE:** partial observations obtained, but insufficient oracle/evidence to conclude.
- **NOT RUN:** not yet executed.

Do not use PASS to fill gaps. Do not use FAIL to blame the product when test setup is wrong.

### 14.4. When Expected Results Change

If requirements are revised during testing:

1. Identify the requirement version applicable to the build and test time.
2. Preserve old expected and collected actual results.
3. Record the change decision, approver, and effective date.
4. Update the test case and oracle for subsequent runs.
5. Do not alter historical verdicts to pretend prior runs used the new requirement.

History distinguishes product defects from requirement changes.

## 15. Practice Exercise: Comparing Expected and Actual for a Refund Flow

An order paid 500,000 VND. Approved rules:

- Only PAID orders can be refunded.
- Total refunded amount cannot exceed paid amount minus previously refunded amount.
- One successful refund request creates one refund ID.
- When provider confirms success, refunded total is updated.
- Retry with the same idempotency key does not create a second refund.

Fixture:

- Order O-TEST-01: PAID, paid 500,000 VND, refunded 0.
- Provider sandbox can return SUCCESS.
- Test account has permission to request refunds.

Run actual results:

- API returns 200 and refund ID RF-101.
- Refund record RF-101 has amount 200,000 VND and status SUCCESS.
- Order record states `refunded_total = 200,000 VND`.
- Payment sandbox has two successful refund transactions, each 200,000 VND.
- User receives one refund notification.

### Questions

1. What components must the expected result include?
2. Which actual results were observed and which sources are needed to verify them?
3. Which conditions PASS and which conditions FAIL?
4. Why would checking only HTTP 200 and refund ID yield a wrong conclusion?
5. How should the defect be logged for reproducibility and investigation?

### Guided Solution

**1. Expected:**

- One refund ID for the request.
- One successful refund transaction worth 200,000 VND.
- `refunded_total` increases from 0 to 200,000 VND.
- No second refund transaction created.
- Notification per rule sent only once for the business outcome.

**2. Actual and sources:**

- 200 response/refund ID: API gateway/service.
- Refund record: authoritative database.
- Two refund transactions: payment sandbox reference.
- `refunded_total`: order/payment read model.
- One notification: notification sandbox/outbox or delivery record.

**3. Verdict:**

- API response and refund ID: PASS per response contract.
- Refund record: PASS if one record has matching amount/status.
- Total refunded: PASS if 200,000 VND.
- Provider transaction count: FAIL because two transactions succeeded, totaling 400,000 VND actually refunded.
- Notification: PASS if expected is one and actual is one.
- Overall business verdict: FAIL due to duplicate refund.

**4. Why checking response alone is insufficient:** the response reflects only one request/response path; the provider may have processed two transactions while the application saved only one refund record. External side effects and final state must be reconciled.

**5. Sample defect:**

~~~text
Title: Refund retry creates two provider transactions
Test case: TC-REFUND-IDEMPOTENCY-02
Precondition: O-TEST-01 PAID 500,000 VND, refunded_total = 0
Action: Send refund request for 200,000 VND, simulate lost response, retry with same idempotency key
Expected: One successful refund of 200,000 VND, refunded_total = 200,000 VND
Actual: Two provider refund transactions succeeded, each 200,000 VND
Evidence: Refund IDs, provider sandbox references, request/correlation IDs, timestamps
Impact: Risk of over-refunding and reconciliation discrepancy
Verdict: FAIL
~~~

This is a sandbox example. Do not run similar experiments with real transactions without proper approvals and controls.

## 16. Pre-Verdict Checklist for a Test Case

### Expected and Oracle

- [ ] Is expected result written from requirements, contracts, rules, or authoritative sources?
- [ ] Are conditions, preconditions, and initial state clear?
- [ ] Does expected result cover primary outcomes, post-states, and key side effects?
- [ ] Is the oracle independent of the implementation under test?
- [ ] Are boundaries, units, precision, timezone, and ordering defined?

### Actual and Evidence

- [ ] Is actual result collected from appropriate, authoritative sources?
- [ ] Are before state, response, and after state recorded when needed?
- [ ] Is evidence tied to test run, build, fixture, timestamp, and request ID?
- [ ] Are logs/screenshots/responses masked for sensitive data?
- [ ] Have side effects and asynchronous states been verified?

### Comparison and Verdict

- [ ] Does comparison method match semantics: exact, structural, tolerance, range, invariant, or statistical?
- [ ] Is a single sample avoided when concluding percentiles or long-term reliability?
- [ ] Were completion conditions awaited with a grounded timeout?
- [ ] Does FAIL rest on a verified deviation?
- [ ] Are BLOCKED, INCONCLUSIVE, and NOT RUN distinguished accurately?
- [ ] Are expected values/snapshots never auto-updated merely to make tests PASS?

### Reporting and Feedback

- [ ] Are expected, actual, oracle, and evidence presented clearly?
- [ ] Does the defect include reproduction steps, impact, build, and related data?
- [ ] Are risks or conditions lacking sufficient evidence stated?
- [ ] Are owner and next actions identified?
- [ ] Are test cases/oracles updated when requirement changes take effect?

**Key Takeaway:** expected results describe what must happen; actual results record what happened; the oracle provides the basis to judge conformance. Reliable conclusions require all three components, alongside defined data and environment, appropriate actual sources, and semantically accurate comparison methods. Split verdicts by condition, keep traceable evidence, and state explicitly when grounds are insufficient. A test is only valuable when others can understand why it PASSES, why it FAILS, or why it cannot yet be concluded.
