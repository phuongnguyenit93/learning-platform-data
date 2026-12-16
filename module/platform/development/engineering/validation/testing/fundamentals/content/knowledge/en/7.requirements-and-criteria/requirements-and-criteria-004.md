# Acceptance Criteria and Their Relationship with Expected Results

> **Chapter:** Requirements and Criteria  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — building software testing foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types; designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage.

## 1. Why Must Acceptance Criteria Connect to Expected Results?

A movie ticket booking app has a user story:

> "As a ticket buyer, I want to hold a seat for a period of time so that I can complete payment without someone else taking the seat."

The product team adds a criterion: "Customer successfully holds a seat for 10 minutes." QA writes a test case, runs it, and marks it pass when the API returns HTTP 200. Yet upon closer inspection, another customer can still hold the same seat; the UI timer still shows 10 minutes even after the server expired the hold; or the system creates two orders when the customer clicks twice.

The problem is not lacking a test number. The problem is that the acceptance criteria did not describe enough **meaningful behavior**, and the test's expected result checked only a narrow signal.

A well-grounded testing chain needs to connect:

1. **Need / requirement:** What do users or the business need?
2. **Acceptance criteria:** Which observable conditions indicate the requirement has been met?
3. **Test conditions and data:** Which initial states, inputs, roles, environment, and situations need testing?
4. **Expected result:** For a specific test case, what must the system demonstrate to be considered passing?
5. **Actual result:** What was observed after execution?
6. **Evaluation and decision:** Pass, fail, blocked, or not run; what risks and gaps remain?

**Acceptance criteria describe the conditions for a requirement/feature to be accepted. Expected results describe the specific outcomes to observe in a single test execution.** They are closely related, but not the same thing.

### Learning Objectives

After this lesson, learners can:

- Distinguish requirement, acceptance criteria, test condition, test case, expected result, actual result, and test oracle.
- Transform a business requirement into clear, verifiable, and traceable acceptance criteria.
- Derive specific expected results from criteria for normal, error, boundary, and state-transition cases.
- Identify criteria that are ambiguous, subjective, duplicate, infeasible, or missing critical scope.
- Combine criteria with data, environment, test levels/types, and risk-based priorities.
- Record test results with sufficient evidence to support verification, acceptance, and release decisions.

## 2. Distinguishing Concepts in the Testing Chain

| Concept | Question Answered | Example with Seat-Hold Feature |
|---|---|---|
| **Requirement** | Which need or rule must be solved? | Customers can hold an available seat during checkout. |
| **Acceptance criteria** | Which conditions must hold for the requirement/feature to be accepted? | A seat has at most one active hold; expiration time is determined by the server and displayed to the customer. |
| **Test condition** | Which aspect/situation needs to be checked? | Two customers request to hold the last available seat simultaneously. |
| **Test case** | What are the specific data, preconditions, steps, and checks? | Create available seat A12; send two concurrent requests; inspect status and stored data. |
| **Expected result** | For this test case, what must be observed? | At most one request is confirmed; there are no two active holds for A12. |
| **Actual result** | What did the run produce? | Both requests received success status and the database contains two holds. |
| **Test oracle** | What basis is used to compare expected and actual? | The rule that a seat can have only one active hold, verified via API and persisted state. |

### 2.1. Traceability Chain Example

```text
Need:
  Customer needs time to complete payment after selecting a seat.

Requirement REQ-HOLD-01:
  Customer can hold an available seat for 10 minutes.

Acceptance criteria AC-HOLD-01:
  Server creates a hold expiring 10 minutes
  after the hold is successfully confirmed.

Test condition:
  The hold remains valid before the expiration timestamp.

Test case TC-HOLD-01:
  Create available seat A12; request hold at 10:00:00.

Expected result:
  API returns a valid hold ID; server data records expiresAt = 10:10:00;
  status is HELD.

Actual result:
  [Record outcome of the specific run]

Evaluation:
  Pass/Fail/Blocked, link logs, build, and defect if any.
```

Each step adds specificity. If expected result only said "seat hold succeeds," a tester might only look at a UI toast and miss a persistence or expiration bug.

### 2.2. Test Basis and Test Oracle

**Test basis** is the information source used to design and evaluate tests: requirements, acceptance criteria, API contracts, business rules, state models, designs, standards, or user needs.

**Test oracle** is the mechanism/basis deciding whether a result is right or wrong. An oracle can be:

- An independently calculated value.
- A business rule or data invariant.
- An API contract and schema.
- Reconcilable persisted state.
- Output of a reference model.
- Predefined task completion criteria.

Do not use the output of the program under test itself as the sole oracle. For example, if the system displays "Seat held successfully," that does not prove the database contains only one valid hold. An independent basis is needed to verify.

## 3. Writing Requirements Before Writing Criteria

Good criteria start from sufficiently clear requirements. A statement like "the system must be fast, friendly, and stable" states a wish, not testable conditions.

### 3.1. Separating Need, Rule, and Solution

- **Need:** Users need to finish ticket purchase without losing their seat during payment.
- **Business rule:** A seat has at most one active hold at any given time.
- **Functional requirement:** Customers can hold an available seat; server records expiration timestamp.
- **Quality requirement:** State remains consistent when two requests arrive concurrently.
- **Design solution:** May use transactions, unique constraints, locks, or an equivalent mechanism.

Do not turn a specific technical choice into a requirement without reason. "Must use a Redis lock" is a design decision; "there cannot be two valid holds for the same seat at the same time" is a behavioral rule verifiable independently of implementation.

### 3.2. Using a Traceable Requirement Structure

A requirement should express:

| Component | Question |
|---|---|
| ID and name | Is there a unique code to link tests/defects? |
| Actor and action | Who performs which action? |
| Condition | Under what state, role, time, or context? |
| Outcome | What must the system do or guarantee? |
| Exception | When to reject, transition state, or recover? |
| Rationale / source | Which need, regulation, contract, or risk produced this requirement? |
| Priority | What is the consequence if not satisfied? |

Example:

> **REQ-HOLD-02:** When a seat has an unexpired hold, the system must reject a hold request for that seat from another customer and preserve the existing hold.

This requirement has clearer actor, condition, and outcome than "disallow duplicate booking."

## 4. Characteristics of Good Acceptance Criteria

Acceptance criteria do not have to be long, but they must align stakeholders on **passing conditions** and be verifiable.

### 4.1. Clear and Unambiguous

Avoid words like "fast," "easy," "reasonable," "stable," "complete," "friendly" unless an agreed evaluation method exists.

| Ambiguous Criterion | More Concrete Wording |
|---|---|
| Seat-hold page loads fast. | On the agreed environment and load level, p95 response time of the seat-hold API does not exceed the target threshold. |
| Users see an appropriate message. | After holding succeeds, the UI shows status "Held, awaiting payment" along with the expiration timestamp. |
| Never oversell. | For two concurrent requests for the same seat, the system creates no more than one active hold. |
| Errors are handled well. | When the payment service times out, transaction status can be re-queried and the system does not generate a second charge for the same request. |

Quantitative thresholds need **units, scope, environment, load conditions, and measurement method**. Do not invent thresholds on behalf of the product owner or business without basis.

### 4.2. Observable and Verifiable

A criterion must indicate what evidence proves it is met:

- Specific states/values.
- Observable events or behaviors.
- Before and after data.
- Timestamps or boundary conditions.
- User-facing outputs.
- Agreed metrics and measurement methods.

For example, "customers feel reassured" is not a directly measurable expected result. It can be translated into observable targets: customers recognize order status, know whether payment completed, and find how to look up their order again. Then use task testing, interviews, or suitable measurements; do not claim a single metric completely represents a feeling.

### 4.3. Small Enough to Test Without Losing Context

Criteria should avoid bundling multiple independent behaviors into one sentence. For example, "holding seats, paying, issuing tickets, and refunding all work" makes it hard to pinpoint which part failed.

It can be split into:

1. System creates a valid hold.
2. System prevents duplicate holds.
3. System transitions status on payment success.
4. System does not issue tickets on payment failure.
5. System sends/retrieves tickets per rules after payment.

Still, an end-to-end criterion or acceptance scenario is needed to prove **the behaviors combine into a correct journey**.

### 4.4. Achievable and Testable Under Defined Conditions

A criterion like "the system always responds instantaneously under all network conditions" is unrealistic. Specify load, environment, network bounds, measurement method, and behavior when limits are exceeded.

If a condition cannot be tested directly, state assumptions or alternative evidence such as design review, analysis, simulation, fault injection testing, or post-release monitoring.

### 4.5. Sourced and Change-Managed

Each criterion should trace back to a requirement, need, risk, or regulation. When changed, know:

- Who requested it and why?
- Where do the old and new criteria differ?
- Which test cases, data, and oracles need updating?
- Does it impact backward compatibility, existing users, or previous reports?
- Who approved the change?

Do not edit expected results merely to flip a failing test to passing. If a requirement validly changes, record the decision, criterion version, and re-evaluation evidence.

## 5. Acceptance Criteria Differ from Definition of Done and Test Cases

These three concepts are related but serve different purposes.

| Concept | Scope | Example |
|---|---|---|
| **Acceptance criteria** | Acceptance conditions for a specific requirement/feature. | A seat has only one active hold; expiration display is consistent. |
| **Definition of Done (DoD)** | Shared team standard for completing a work item / product increment. | Code review done, mandatory tests pass, docs updated, no blocker defects remain. |
| **Test case** | Execution method for a specific check with data and expected results. | Send two concurrent requests for seat A12 and verify states. |

DoD does not replace acceptance criteria. A feature may meet the team's DoD yet fail business acceptance criteria; conversely, a functional criterion may pass while missing shared quality conditions like security, review, or documentation.

Acceptance criteria are also not a list of every test case. One criterion can generate multiple test cases: valid data, invalid data, boundaries, error states, access rights, retries, and concurrency.

## 6. Writing Criteria with Given / When / Then

A common way to describe behavior is **Given / When / Then**:

- **Given:** Context and initial conditions.
- **When:** Action or event occurring.
- **Then:** Observable outcome.

Example:

```gherkin
Feature: Hold seat before payment

  Scenario: Successfully hold an available seat
    Given seat A12 is in status AVAILABLE
    And customer H1 is validly logged in
    When customer H1 requests to hold seat A12
    Then the system creates a hold for customer H1
    And the expiration time is recorded as 10 minutes after successful hold
    And seat A12 cannot be held concurrently by another customer

  Scenario: Reject second customer while seat is still held
    Given seat A12 is held by customer H1 and has not expired
    When customer H2 requests to hold seat A12
    Then the system rejects customer H2's request per contract
    And customer H1's hold remains active
```

The example is **illustrative**; expiration timestamp calculation, error codes, and status payloads must be aligned in a real system.

### 6.1. Given/When/Then Does Not Replace a Full Specification

Gherkin makes prose readable and automatable, but if criteria are unclear, syntax will not rescue them. For example, "Then the system works well" has no oracle. Not all acceptance criteria must be written in Gherkin; rule tables, data examples, state transitions, or non-functional conditions can be clearer.

### 6.2. Decision-Table Criteria

For checkout, outcomes depend on seat-hold status and gateway response:

| Seat Hold Still Valid? | Payment Succeeded? | Illustrative Expected Behavior |
|---|---|---|
| Yes | Yes | Confirm order, move seat to SOLD, and issue tickets per rules. |
| Yes | No | Do not issue tickets; keep or release seat per defined policy. |
| No | Yes | Must not silently issue tickets for an expired hold; handle transaction via safe process and reconciliation. |
| No | No | Display appropriate status; do not create tickets. |

This table forces the team to clarify combinations that "payment succeeds then issue ticket" can miss.

## 7. Deriving Expected Results from Acceptance Criteria

This is the most important step in test design: **do not copy criteria verbatim into every expected result**. Specialize them for each test condition.

### 7.1. Conversion Process

1. Pick the criterion and identify its ID.
2. Identify preconditions, roles, data, and states.
3. Choose a variant: normal, error, boundary, state transition, concurrency, or access control.
4. Identify observable outputs: response, persisted data, events, UI state, side effects.
5. Determine an independent oracle or reconciliation check.
6. Specify expected results for the **concrete scenario** and pass/fail conditions.

### 7.2. Example Converting One Criterion into Multiple Tests

**AC-HOLD-01:** A seat has at most one active hold at any given time.

| Test ID | Condition and Action | Specific Expected Result |
|---|---|---|
| `TC-HOLD-01` | Seat A12 is available; H1 sends hold request. | One valid hold for H1 is created; A12 transitions to HELD. |
| `TC-HOLD-02` | A12 is held by H1; H2 sends request. | H2 does not receive a successful hold; H1's hold is not replaced. |
| `TC-HOLD-03` | H1 resends the same request due to client timeout. | Does not create duplicate holds; response complies with defined idempotency rules. |
| `TC-HOLD-04` | H1 and H2 send concurrent requests while A12 is available. | At most one request succeeds; database has no two active holds. |
| `TC-HOLD-05` | H1's hold just expired, H2 sends request. | Behavior follows agreed expiration rule; if allowed, H2 gets a new valid hold. |

One test case may have several related expected results. For example, `TC-HOLD-04` must check responses of both requests **and** final persisted state. Checking only one response can miss bugs.

### 7.3. Expected Results Must State Observation Scope

For service test cases, you may need:

- **Response:** HTTP status, body, error code, headers, or message.
- **Persistence:** how records are created/updated/deleted.
- **Invariant:** counts, uniqueness, totals, or state relationships.
- **Side effect:** events, emails, external transactions, background jobs.
- **Timing:** deadlines, timeouts, retry timing, or latency per criteria.
- **Security:** which callers are/aren't allowed to access resources.

Not every test checks every layer. Choose observation layers by risk, without omitting key effects of the requirement.

## 8. Expected Results Must Be Specific Enough to Distinguish Pass and Fail

### 8.1. Avoid Expected Results That Merely Repeat the Action

| Weak Expected Result | More Useful Expected Result |
|---|---|
| System processes the request. | API returns hold ID; database records accurate customer, seat, and expiresAt; seat status is HELD. |
| Displays error message. | When seat is held by another person, UI informs that seat is no longer available and does not display held by current customer. |
| Payment is executed. | For successful transaction, one payment reference is linked to one order; amount equals confirmed total; no duplicate charge on retry. |
| Response time is good. | Endpoint p95 is below the approved threshold at the recorded load, environment, and measurement window. |
| Data is accurate. | Number of issued tickets equals successfully paid seats; no duplicate tickets per order ID. |

### 8.2. Expected Results Must Be Consistent Across Layers

For example, after successful payment:

| Layer | Expected Outcome |
|---|---|
| API | Returns order status per contract. |
| Database | Order is marked paid; seat transitions to SOLD. |
| Payment | Exactly one confirmed transaction exists by payment reference. |
| Ticket service | Issues corresponding number of tickets, no duplicates. |
| UI / email | Customer sees completed status and accurate ticket details. |

If layers cannot all be observed in one test, separate integration/reconciliation tests are needed. Never assume one HTTP response proves the whole chain completed.

### 8.3. Do Not Turn Assumptions into Criteria

If there is no decision on what happens when payment succeeds after a hold expires, QA should not pick "auto-refund" or "issue ticket" on their own. Instead:

1. Log the undecided question.
2. Identify the impact if each option occurs.
3. Ask the product owner / business / authoritative partner.
4. Record the decision and update requirements/acceptance criteria.
5. Create test cases and expected results per the agreed decision.

**There is no reliable expected result without an agreed basis.** Tests in that situation should be marked as needing clarification or blocked by business decision rather than guessed.

## 9. Designing Criteria for Errors, Boundaries, and States

Requirements often describe normal flows. Adequate criteria must consider scenarios that can cause failures.

### 9.1. Equivalence Partitioning

For allowed ticket purchase quantity from 1 to 6:

| Partition | Sample Data | Expected Outcome |
|---|---|---|
| Valid | 1, 3, 6 | Accepted per rule. |
| Below range | 0, -1 | Reject input. |
| Above range | 7, 10 | Reject or require splitting transactions per policy. |
| Malformed | `"abc"`, `null`, decimals | Handle per input contract. |

There is no need to test every value if elements in the same partition behave equivalently on sound basis; boundary values still need checking.

### 9.2. Boundary Values

If maximum quantity is 6, values 5, 6, 7 are far more valuable than random values in the middle. With a 10-minute hold duration, clarify and test:

- Before expiration point.
- Exactly at expiration point.
- After expiration point.
- Request started before expiration but completing after expiration.
- Client clock differing from server clock.

Expected results at exactly 10:00 must come from approved rules, not test-author guesswork.

### 9.3. State Transitions

For a state machine, criteria must define:

- Initial state.
- Event / trigger.
- Permitted conditions.
- Target state.
- Side effects.
- Invalid transitions and how to respond.

Example:

```text
AVAILABLE --hold succeeds--> HELD
HELD --payment succeeds--> SOLD
HELD --expires--> EXPIRED
EXPIRED --new valid hold--> HELD (new hold ID)
SOLD --hold request--> REJECTED
```

This is an illustrative model. If the system has `PAYMENT_PENDING`, `CANCELLED`, or `REFUND_PENDING` states, include them when relevant to requirements and risks.

### 9.4. Security and Access Control

A criterion should not just say "only logged-in users can book tickets." Clarify:

- Who can operate on which resources?
- Can they access another user's orders/seats?
- If someone edits the ID in the URL or request body, how does the system respond?
- How are expired, revoked, or wrong-role tokens handled?
- Do logs accidentally contain sensitive data?

Expected results must verify **both access denial** and the absence of unauthorized side effects. An API returning 403 while still writing a record behind the scenes fails security criteria.

## 10. Combining Functional and Non-Functional Criteria

Acceptance criteria may cover:

| Criterion Group | What Needs Definition | Example Expected Result |
|---|---|---|
| Functional | What exact business behavior does the system do? | A validly held seat cannot be held by another customer. |
| Performance | Load level, response time, throughput, and error rate? | Seat-hold endpoint p95 meets approved threshold at 200 req/s in specified environment. |
| Security | Permissions, data, authentication, and controls? | Customer A cannot read B's order; zero side effects. |
| Reliability | Behavior on timeouts, retries, dependency errors? | Resending same request creates no duplicate hold or charge. |
| Compatibility | Which devices/browsers/versions are supported? | Journey completes across agreed device matrix. |
| Usability / Accessibility | Can target users understand and complete the task? | Hold status and expiration are communicated clearly via UI and assistive tech. |
| Operations / Recoverability | How to detect, recover, and reconcile? | Alerts fire when stale holds or inconsistent payment states occur. |

Quantitative criteria must state **measurement conditions**. For example, "p95 under 300 ms" must specify endpoint, load, config, run duration, data, and which samples the percentile is computed from. Otherwise, two teams might both claim "pass" based on incomparable measurements.

## 11. Prioritizing Criteria and Tests by Risk

Not all criteria hold equal importance. Assess the consequence of failure, exposure likelihood/scope, detectability, and confidence level of evidence.

### 11.1. Illustrative Matrix

| ID | Criterion | Consequence If Wrong | Test Priority |
|---|---|---|---|
| `AC-HOLD-01` | One seat has no two active holds. | Double-selling, cancelled orders, reputation loss. | Very High |
| `AC-PAY-02` | Retries create no duplicate charges or orders. | Multiple charges, complex reconciliation. | Very High |
| `AC-AUTH-03` | Users cannot view others' orders. | Personal data leak. | Very High |
| `AC-UI-04` | Hold expiration notice is easy to understand. | Customers misread state, abandon, or misoperate. | High |
| `AC-THEME-05` | Button colors follow brand guidelines. | Aesthetic impact, possible brand/identity impact. | Context-dependent |

Ordering is illustrative. Determine according to policy, domain, and real users. Do not treat self-invented risk scores as exact probabilities without data.

### 11.2. Using Priority to Select Evidence

- High-impact criteria require strong oracles and testing right at failure-prone boundaries.
- Criteria with dependencies or concurrency require integration/system tests rather than unit tests alone.
- Experience criteria need user observation; UI test assertions do not replace validation.
- Criteria that are still unclear must be clarified before marking pass.
- Blocked/not-run criteria must be reported as gaps, not counted as achieved.

### 11.3. Coverage Must Have a Definition

You can track:

- **Requirement coverage:** which requirements have linked tests?
- **Criteria coverage:** which test cases and statuses exist for each acceptance criterion?
- **Scenario coverage:** which risk/boundary/error scenarios were executed?
- **Code coverage:** code/branches executed within test scope.

These metrics do not substitute for each other. For example, 100% of acceptance criteria having at least one linked test does not mean all variants ran; 100% code coverage does not prove expected results are right. Reports must state **denominator, execution status, and limitations**.

## 12. Managing Criterion Changes

Requirements can change from user feedback, policy shifts, discovered risks, or technical constraints. When a criterion changes, review the entire chain:

1. Record rationale and approver of the change.
2. Preserve version/ID of old and new criteria.
3. Identify which test cases become invalid, need updating, or must be added.
4. Assess whether test data and environments need updating.
5. Select regression tests for dependent behaviors.
6. Record new results and new limits.

Example: seat hold duration changes from 10 minutes to 8 minutes. Do not just change the number in the UI; update server expiry, API, scheduler, notifications, boundary tests, checkout flow, and related docs. If only the UI shows 8 minutes while the server still holds for 10 minutes, the criterion is not satisfied.

### 12.1. Do Not Edit Expected Results to Hide Failures

When a test fails, the proper process is:

- Verify whether the test uses the right build, data, environment, and current criteria.
- If the test is buggy, fix the test with justification and record the reason.
- If the product is buggy, log a defect and preserve evidence.
- If the criterion is wrong/ambiguous, clarify and log the change decision; re-run affected tests.

Every adjustment to expected results must have a traceable source. Never change expected results simply because actual differs.

## 13. Test Results and Evidence to Record

One test case execution needs at minimum:

| Field | Content |
|---|---|
| Test ID and criterion ID | Links test to the criterion being verified. |
| Build / commit | Actual version executed. |
| Environment / config | Staging, database, service, feature flags, browser. |
| Data and preconditions | Users, seat states, prices, timestamps, transactions. |
| Execution steps | Actions/requests, order, and timestamps. |
| Expected result | Specific outcome per agreed oracle. |
| Actual result | Observed output, logs, state, and reconciliation checks. |
| Status | Pass, fail, blocked, or not run per team convention. |
| Evidence / defect | Masked logs/traces/screenshots, defect ID. |

### 13.1. Distinguishing Statuses

- **Pass:** executed and actual satisfies expected within recorded scope.
- **Fail:** executed and actual does not satisfy expected; requires analyzing product failure/defect or test issue.
- **Blocked:** cannot complete due to obstructing conditions like environment, accounts, or dependencies.
- **Not run:** not yet executed at reporting time.

Blocked and not run cannot be interpreted as pass. A test passing on staging does not automatically prove production matches staging.

### 13.2. Example of a Defect from a Failed Expected Result

**Test:** `TC-HOLD-04` sends two concurrent requests for seat A12.

- Expected: at most one request confirmed; database has at most one active hold.
- Actual: both responses succeed; two HELD records coexist.
- Result: **Fail**.
- Evidence: build `rc-4`, two request IDs, submission timestamps, DB records, and transaction logs.
- Risk: double-selling seats, cancelled orders, or refunds needed.
- Action: log defect, investigate race condition, fix, and run confirmation + regression.

Expected results define meaningful failures, while evidence enables another team to reproduce and verify.

## 14. Common Mistakes When Writing Criteria and Expected Results

| Mistake | Consequence | Fix |
|---|---|---|
| Criteria only use words like "fast," "easy," "stable." | Everyone interprets differently; no oracle. | Agree on conditions, thresholds, measurement methods, or observable behaviors. |
| Acceptance criteria describe only the happy path. | Misses errors, boundaries, permissions, retries, and states. | Add high-risk scenarios and exception conditions. |
| Expected result only states HTTP 200. | Can miss wrong data or side effects. | Check states, persistence, invariants, and related impacts. |
| Criteria bundle multiple features. | Hard to isolate failure and hard to trace. | Split into independent criteria while keeping E2E journey tests. |
| Expected results rely on guesswork. | QA and dev disagree without basis. | Clarify requirements with business owners. |
| Criteria change without updating tests. | Test suite tests an obsolete requirement version. | Manage versions, impact analysis, and regression. |
| Measuring only count-based coverage. | Test set may be large yet miss critical risks. | Evaluate by requirement/scenario/risk and oracle quality. |
| Recording "Pass" without storing evidence. | Cannot reproduce, audit, or verify after changes. | Store build, data, expected/actual, logs, and timestamp. |
| Equating DoD with acceptance criteria. | Shared team standards obscure feature-specific business conditions. | Track DoD and per-requirement criteria separately. |

## 15. Hands-On Exercise

### Scenario

An e-commerce website has a requirement:

> "Customers can apply a promo code to eligible orders."

The QA team receives a test case:

- Given customer has a cart.
- When entering promo code.
- Then system displays success.

The test passes because the UI shows "Code applied successfully." Later it is discovered the charged amount is still the undiscounted price; some expired codes are still accepted.

**Tasks:**

1. Point out ambiguities/omissions in the current requirement and acceptance criteria.
2. Write at least three concrete acceptance criteria.
3. Create expected results for one valid case, one expired case, and one ineligible case.
4. Identify oracles to verify across UI, API, and order data.
5. Name one remaining risk if only unit testing the discount calculation function.

### Suggested Solution

**Points needing clarification:** minimum order requirement, validity period, product scope, usage limit, maximum discount cap, rounding method, shipping/tax inclusion, and code stacking rules. Do not assume these rules.

Example acceptance criteria (assuming business approval):

- **AC-DISC-01:** Active codes on orders meeting the minimum condition are accepted; total is calculated per configured discount rate.
- **AC-DISC-02:** Expired codes are rejected; the order preserves the pre-code amount.
- **AC-DISC-03:** Orders below the minimum requirement are rejected; the UI explains the unmet condition and does not record the code on the order.

Expected results:

| Test | Hypothetical Data | Expected Result |
|---|---|---|
| Valid | Order 500,000 VND; 10% code; no other fees per example. | API returns discount 50,000 VND; total 450,000 VND; UI and order data match. |
| Expired | Code expired at server processing timestamp. | API rejects with contract error code; total unchanged; order does not record successful code. |
| Ineligible | Order 80,000 VND; minimum condition 100,000 VND. | API rejects; UI explains condition; zero discount applied. |

Oracles should cross-check **business rules, API response, order data, and final amount**. Unit testing only the discount calculation function can still miss the service passing wrong values, applying expired codes due to timezone bugs, wrong UI display, or payment collecting a mismatched amount.

## 16. Checklist Before Approving Acceptance Criteria

### Requirement Quality

- [ ] Does the requirement have an ID, source, owner, and business rationale?
- [ ] Are actor, action, conditions, and outcomes clearly described?
- [ ] Are terms and statuses used consistently?
- [ ] Have exception rules, permissions, errors, and key boundaries been reviewed?

### Criterion Quality

- [ ] Is each criterion observable/verifiable with an oracle?
- [ ] Are there no vague terms without defined evaluation methods?
- [ ] Are criteria granular enough to pinpoint what passed/failed?
- [ ] Are they linked to needs, requirements, and risks?
- [ ] Have important functional and non-functional criteria been considered?

### Expected Results and Test Cases

- [ ] Are expected results specific to each test's data and conditions?
- [ ] Do checks sufficiently cover responses, states, data, and side effects per risk?
- [ ] Are normal, error, boundary, state-transition, and access-control cases included?
- [ ] Are data, environment, build, and dependencies recorded?
- [ ] Is it reproducible and able to distinguish pass/fail?

### Execution and Changes

- [ ] Do actual results have evidence, test ID, and build?
- [ ] Are pass/fail/blocked/not run clearly distinguished?
- [ ] When criteria change, are affected tests and expected results updated?
- [ ] Do defects and risk gaps have owners/next actions?

## 17. Key Takeaways

**Acceptance criteria define the conditions for a requirement to be accepted; expected results define the specific outcomes to observe in a single test case.** Criteria are the bridge between needs and testing; expected results turn that bridge into an executable and evaluable check.

Good criteria must be clear, observable, traceable, achievable, and grounded. Good expected results must tie to data, conditions, oracles, and observation scope. When these two align, pass/fail outcomes are meaningful; when they are vague, even a large test count produces no trustworthy evidence.

Before marking a test pass, ask: **"Which criterion is being verified? With what data and conditions? What is the exact expected result, and which oracle proves actual meets it?"**
