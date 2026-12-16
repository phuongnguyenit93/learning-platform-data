# Tracing from Requirements to Test Conditions and Evidence

## 1. Why Trace Requirements in Testing?

A development team building an e-commerce system receives a requirement: **"Customers can place orders and pay safely."** The team creates 40 test cases for the cart, checkout, and confirmation page. All 40 PASS. After release, customers report cases where money was deducted yet the order stayed in awaiting-payment status. Upon investigation, the team discovers no test case verified the scenario where the payment gateway processed the transaction while the callback response to the system was lost.

The problem is not merely one missing test case. The team lacked a clear way to answer:

- Into which concrete rules was "pay safely" decomposed?
- Which test conditions cover each rule?
- Which test cases prove each condition?
- Which cases ran on which build, with what results, and where is the evidence?
- Are any requirements untested, or do any tests lack links to requirements/risks?

**Traceability** maintains verifiable relationships across work artifacts: requirements, objectives, risks, test conditions, test cases, results, and evidence. Through it, teams know why a test exists, which tests protect a requirement, what tests a change affects, and what evidence underpins quality conclusions.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build foundations across error, defect, failure, verification, validation, test levels/types, test case design, data and environment prep, manual/automated testing choices, defect logging, and risk-based coverage evaluation. This lesson belongs to the **Requirements and Criteria** chapter, focusing on turning requirements into testable conditions and transparently tracing results.

After this lesson, you can:

- Explain **requirements traceability** and why bidirectional traceability is needed.
- Distinguish requirements, acceptance criteria, test conditions, test cases, test procedures, test results, and evidence.
- Decompose large requirements into clear, observable test conditions with oracles.
- Design a traceability matrix linking requirements – risks – tests – results – evidence.
- Identify orphan requirements, orphan tests, missing links, or meaningless links.
- Use traceability for impact analysis when requirements change, regression prioritization, and coverage reporting.
- Maintain traceability suited to the project without adding overhead heavier than the value it provides.

## 2. What Is Traceability and Which Questions Does It Answer?

**Requirements traceability** is the ability to identify and track relationships between a requirement and its origin, related requirements, design/implementation, and corresponding testing activities. In testing, traceability commonly connects requirements with test conditions, test cases, results, and evidence.

A common traceability chain:

~~~text
Source / business objective
          |
          v
Requirement
          |
          v
Risks and test objectives
          |
          v
Test condition
          |
          v
Test case
          |
          v
Test procedure / execution
          |
          v
Result + evidence
          |
          v
Defects, decisions, and residual risks
~~~

This is not a one-to-one chain. One requirement can produce many conditions and test cases. One case can provide evidence for multiple requirements. One defect can affect multiple requirements or conditions. Good traceability expresses many-to-many relationships and the conditions governing them.

### 2.1. Traceability Answers Practical Questions

| Question | What Traceability Helps Find |
| --- | --- |
| "Has this requirement been tested?" | Linked test conditions and test cases; design and execution status |
| "Why does this test exist?" | Requirement, risk, objective, and criterion the test protects |
| "If this requirement changes, which tests need review?" | Directly/indirectly linked tests and related dependencies |
| "Which tests proved this requirement on the release?" | Executions, builds, environments, results, and evidence |
| "Are any tests without basis?" | Tests lacking valid links or linked to retired requirements |
| "Do any requirements lack evidence?" | Requirements with no tests, unrun tests, blocked tests, or no oracle |
| "What does this defect impact?" | Affected requirements, risks, user flows, and decisions |

### 2.2. Traceability Is Not Just an Excel Spreadsheet

A Requirements Traceability Matrix (RTM) is a common presentation, yet traceability can also be managed via:

- Links across requirements, issues, test cases, and defects in project management tools.
- IDs and metadata inside test automation repositories.
- Links to builds, CI reports, logs, and artifacts.
- Dependency graphs, relation tables, or automated reports.
- Controlled documents for projects requiring sign-off and audit.

What matters is that **links are meaningful, updatable, and traceable**. A full spreadsheet with wrong IDs, unrelated tests, or results from the wrong build yields no trustworthy evidence.

## 3. Distinguishing Elements in the Traceability Chain

| Element | Role | E-Commerce System Example |
| --- | --- | --- |
| **Requirement source** | Where the need or decision originates | Contracts, business goals, user interviews, product decisions |
| **Requirement** | Statement of what the system must do or attribute it must meet | A successfully recorded transaction must not be charged twice |
| **Acceptance criteria** | Concrete conditions to judge if a requirement/story is accepted | Resending same event ID creates no extra payment record |
| **Risk** | Undesirable consequence that may occur | Customer gets charged twice |
| **Test objective** | What evidence must be gathered to evaluate | Verify retrying same transaction causes no duplicate side effects |
| **Test condition** | Specific aspect/behavior to verify | Same callback arrives twice; callbacks arrive concurrently |
| **Test case** | Preconditions, data, execution steps, and expected result | Create transaction, send callback with same ID twice, verify single record |
| **Test procedure** | Sequence to execute one or more test cases | Seed order, call sandbox, send callback, query status |
| **Test execution** | A specific test run on a specific build/environment | TC-PAY-04 run on build 1.8.2 in staging at 10:30 UTC |
| **Test result** | Outcome of the execution | PASS, FAIL, BLOCKED, NOT RUN, or INCONCLUSIVE |
| **Evidence** | Data supporting the conclusion | Request ID, response, DB query, redacted logs |
| **Defect** | Flaw logged when deviation evidence exists | Duplicate callbacks create two payment records |

### 3.1. Requirements Differ from Test Conditions

A requirement states **what the system must meet**. A test condition states **a specific aspect that must be checked to evaluate that requirement**.

Example:

- Requirement: "An order must record payment only once per transaction."
- Test condition 1: receive the same success callback twice sequentially.
- Test condition 2: receive two callbacks simultaneously.
- Test condition 3: response lost after DB write, followed by partner retry.
- Test condition 4: callback arrives after order cancellation, per agreed business rule.

A broad requirement may need multiple test conditions because a single case cannot represent every failure mechanism.

### 3.2. Test Conditions Differ from Test Cases

A test condition is the intent or aspect to check. A test case concretizes that condition with data and execution steps.

| Test Condition | Designable Test Cases |
| --- | --- |
| Duplicate callback creates no duplicate payment | TC-PAY-01: same callback ID sent twice in sequence |
| Concurrent callbacks create no duplicate payment | TC-PAY-02: two requests with same ID sent nearly simultaneously |
| Retry after timeout creates no duplicate side effects | TC-PAY-03: server persists DB, response lost, client/partner retries |

Writing a test condition as "test payment" is not specific enough to assess coverage. Describe the concrete behavior, state, or risk.

### 3.3. Test Cases Differ from Test Executions and Evidence

One test case can run many times across builds and environments. **A test case describes the check**, while **a test execution describes a specific run**. Evidence attaches to that run.

Example TC-PAY-01:

- Execution E-101: build 1.8.1, staging, PASS.
- Execution E-115: build 1.8.2, staging, FAIL.
- Execution E-121: build 1.8.3, staging after fix, PASS.

Writing only "TC-PAY-01 = PASS" hides which run, which version, and whether it applies to the release under consideration.

## 4. Requirements Must Be High Quality to Be Traceable and Testable

An unclear requirement weakens every downstream link. Before designing tests, review requirement quality.

### 4.1. Characteristics of Testable Requirements

| Characteristic | Meaning | Example |
| --- | --- | --- |
| **Unambiguous** | Avoids vague or multi-meaning terms | "Respond in 2 seconds" must identify operation and start/end points |
| **Verifiable** | Has a way to observe/measure for evaluation | "95% of order-creation requests have p95 ≤ threshold X under load Y" |
| **Consistent** | Does not conflict with other requirements | Refund policy does not both mandate full refund and keeping fees without conditions |
| **Traceable** | Has ID, source, owner, version, and history | REQ-PAY-03, source policy v2, business owner |
| **Scoped** | States objects, conditions, and exceptions | Applies only to transactions via provider P |
| **Prioritized / risk-linked** | Helps select scope and depth of testing | Protecting payment data is high risk |
| **Controllably changeable** | Has history and approval process | Changing free-shipping threshold needs a change request and effective date |

### 4.2. Decomposing Large Requirements into Smaller Statements

"Safe and reliable payment" is too broad. It can be decomposed into:

- REQ-PAY-01: System verifies callback validity per integration contract.
- REQ-PAY-02: Each successful transaction is recorded at most once.
- REQ-PAY-03: Retries with the same transaction ID create no duplicate business side effects.
- REQ-PAY-04: Order status and payment status never contradict under the state model.
- REQ-PAY-05: Sensitive payment info never appears in application logs.
- REQ-PAY-06: When payment service is unavailable, system shows an understandable status and allows next actions per policy.

Each requirement should express one main idea independent enough to evaluate. Yet do not split to the point where each sentence is a detached technical fragment; related requirements must stay grouped and cross-linked.

### 4.3. Categorizing Requirements to Avoid Omissions

| Requirement Type | Examples | Testing Approach |
| --- | --- | --- |
| **Functional** | Create order, confirm payment, cancel order | Flows, conditions, states, data, and outcomes |
| **Non-functional** | Performance, reliability, usability | Load models, thresholds, environment, and measurements |
| **Interface / integration** | APIs, webhooks, event schemas | Contracts, types, error codes, compatibility, and retries |
| **Data** | Normalization, uniqueness, persistence, migration | Data boundaries, integrity, permissions, and reconciliation |
| **Security / privacy** | Authentication, authorization, data protection | Role matrices, unauthorized access, logs, and data handling |
| **Operations** | Backup, recovery, monitoring, alerting | OAT, fault drills, runbooks, and SLOs |
| **Compliance / contractual** | Legal clauses or customer commitments | Evidence per clauses, scope, and approvers |

Do not trace only functional requirements. A feature can work functionally yet fail performance, security, or operational requirements.

## 5. Running Example: Tracing Order Placement and Payment

Suppose an e-commerce system has components: web/mobile, checkout API, inventory service, third-party payment service, event queue, and orders database.

The requirements below are **illustrative assumptions approved in this learning scenario**, not universal rules for all systems:

| Requirement ID | Requirement Content | Illustrative Source / Owner | Primary Risk |
| --- | --- | --- | --- |
| REQ-ORD-01 | Only create order with valid cart and prices calculated per active policy | Product owner / pricing policy | Ordering with wrong price |
| REQ-INV-02 | Never confirm sold quantity exceeding available stock | Inventory business owner | Overselling stock |
| REQ-PAY-03 | A successful payment transaction is recorded only once | Payment owner / payment contract | Double charging or double recording |
| REQ-PAY-04 | Retrying with same idempotency key creates no duplicate order or side effects | API owner / checkout design | Duplicate order after timeout |
| REQ-SEC-05 | Users can read only orders within their permission scope | Security owner / access policy | Order data exposure |
| REQ-OPS-06 | When payment service temporarily fails, order status remains queryable and recoverable | Operations / service design | Stuck or irreconcilable orders |
| REQ-PERF-07 | Under defined load and environment, checkout API p95 does not exceed approved threshold | Product + performance owner | User abandonment due to slowness |

### 5.1. From Requirements to Test Conditions

| Requirement | Test Condition ID | Condition to Check |
| --- | --- | --- |
| REQ-ORD-01 | COND-ORD-01 | Valid cart with normal prices creates order |
| REQ-ORD-01 | COND-ORD-02 | Price change between quote and confirmation handled per policy |
| REQ-INV-02 | COND-INV-01 | Two orders compete for final stock unit |
| REQ-INV-02 | COND-INV-02 | Rollback or cancellation releases stock exactly once |
| REQ-PAY-03 | COND-PAY-01 | Success callbacks repeated sequentially |
| REQ-PAY-03 | COND-PAY-02 | Callbacks with same ID arrive concurrently |
| REQ-PAY-04 | COND-PAY-03 | Retry after server persisted data yet response lost |
| REQ-SEC-05 | COND-SEC-01 | User A accesses B's order details |
| REQ-OPS-06 | COND-OPS-01 | Payment provider timeout leaves order status queryable |
| REQ-PERF-07 | COND-PERF-01 | Measure p95 under approved load model and config |

One requirement can link multiple conditions. Conditions must be specific enough to design test cases from.

### 5.2. From Test Conditions to Test Cases

| Test Case ID | Condition | Preconditions / Action | Expected Result |
| --- | --- | --- | --- |
| TC-ORD-01 | COND-ORD-01 | Valid cart, confirmed price, submit create-order request | Order created exactly once with total per policy |
| TC-ORD-02 | COND-ORD-02 | Quote issued, price changes before confirmation | System applies quote expiry / re-consent rule per spec |
| TC-INV-01 | COND-INV-01 | Stock is 1; two nearly concurrent requests order 1 item | No more than 1 order confirmed |
| TC-INV-02 | COND-INV-02 | Order holds stock then cancels/rolls back | Stock released exactly once per state model |
| TC-PAY-01 | COND-PAY-01 | Send same success callback twice | One transaction recorded; side effects do not repeat |
| TC-PAY-02 | COND-PAY-02 | Send two concurrent callbacks with same ID | Status and record count stay consistent |
| TC-PAY-03 | COND-PAY-03 | Server recorded yet response lost; resend same key | No duplicate order/payment created |
| TC-SEC-01 | COND-SEC-01 | A's token requests B's order details | Rejected per contract, B's data not leaked |
| TC-OPS-01 | COND-OPS-01 | Payment provider timeout | Order status queryable; retry/reconciliation flow works |
| TC-PERF-01 | COND-PERF-01 | Run agreed workload in performance environment | Record p95, throughput, error rate vs. thresholds |

Example TC-PAY-03:

~~~text
ID: TC-PAY-03
Requirement: REQ-PAY-04
Condition: COND-PAY-03
Risk: Duplicate order/payment recorded after timeout

Precondition:
  - Build and config recorded
  - Order unpaid, idempotency key K-001 unused
  - Payment sandbox returns success

Steps:
  1. Send checkout request with key K-001
  2. Let server record result yet drop response to client
  3. Resend request with same key K-001
  4. Inspect order status, transaction, and emitted events

Expected:
  - One order and one corresponding business transaction
  - Retry returns response matching contract
  - No duplicate payment side effects emitted

Evidence:
  - Redacted request/correlation IDs, response, DB snapshot, event IDs
~~~

### 5.3. Linking Execution Results and Evidence

A traceability matrix listing only TC-PAY-03 is not enough to claim the requirement is verified. You must know which build ran it:

| Execution ID | Test Case | Build / Environment | Result | Evidence |
| --- | --- | --- | --- | --- |
| EX-101 | TC-PAY-03 | Build 2.4.0 / staging | PASS | CI run 101, trace T-901, DB check D-901 |
| EX-128 | TC-PAY-03 | Build 2.4.1 / staging | FAIL | CI run 128, trace T-944, defect BUG-217 |
| EX-139 | TC-PAY-03 | Build 2.4.2 / staging | PASS | CI run 139, trace T-972, DB check D-972 |

IDs and paths are examples. In projects, point to real artifacts with appropriate access controls and avoid secrets or unnecessary personal data.

## 6. Requirements Traceability Matrix (RTM)

An RTM is a table showing relationships between requirements and related artifacts. A simple structure can include:

| Column | Content |
| --- | --- |
| Requirement ID / version | Requirement identifier and version |
| Requirement description | Brief distinguishing summary |
| Source / owner | Origin and accountable owner |
| Risk ID / priority | Related risk and priority level |
| Test condition IDs | Conditions requiring verification |
| Test case IDs | Concrete test cases |
| Test execution / build | Run and build version |
| Result / status | PASS, FAIL, BLOCKED, NOT RUN, INCONCLUSIVE |
| Evidence link | Reports, logs, traces, screenshots, query checks |
| Defect / decision | Defect, waiver, or risk acceptance decision |

### 6.1. Abbreviated Sample RTM

| Requirement | Risk | Condition / Test Case | Illustrative Result | Evidence / Notes |
| --- | --- | --- | --- | --- |
| REQ-ORD-01 | R-ORD-01 | COND-ORD-01 / TC-ORD-01 | PASS | EX-100, API + DB |
| REQ-ORD-01 | R-ORD-02 | COND-ORD-02 / TC-ORD-02 | NOT RUN | Dynamic pricing env not ready |
| REQ-INV-02 | R-INV-01 | COND-INV-01 / TC-INV-01 | PASS | EX-103, concurrent run |
| REQ-INV-02 | R-INV-01 | COND-INV-02 / TC-INV-02 | FAIL | BUG-215, stock released twice |
| REQ-PAY-03 | R-PAY-01 | COND-PAY-01 / TC-PAY-01 | PASS | EX-110, DB + event |
| REQ-PAY-03 | R-PAY-01 | COND-PAY-02 / TC-PAY-02 | BLOCKED | Sandbox lacks parallel callback support |
| REQ-PAY-04 | R-PAY-02 | COND-PAY-03 / TC-PAY-03 | PASS | EX-101 on old build; needs run on current build |
| REQ-SEC-05 | R-SEC-01 | COND-SEC-01 / TC-SEC-01 | PASS | EX-112, redacted response |
| REQ-OPS-06 | R-OPS-01 | COND-OPS-01 / TC-OPS-01 | INCONCLUSIVE | Post-timeout state oracle unagreed |
| REQ-PERF-07 | R-PERF-01 | COND-PERF-01 / TC-PERF-01 | NOT RUN | Load environment not ready |

This matrix intentionally displays mixed statuses. Never see REQ-PAY-03 with one PASS case and declare the whole requirement met while the concurrency condition is BLOCKED.

### 6.2. Unidirectional vs. Bidirectional Traceability

**Forward traceability:** moves from source/requirement to conditions, test cases, executions, and evidence. Question: "How is this requirement tested?"

**Backward traceability:** moves from tests, results, or defects back to grounded requirements/risks. Question: "Why does this case exist? Which goal does this result serve?"

~~~mermaid
flowchart LR
    A["Source / Requirement"] --> B["Risk / Objective"]
    B --> C["Test condition"]
    C --> D["Test case"]
    D --> E["Execution"]
    E --> F["Result / Evidence"]
    F --> G["Defect / Decision"]
    G -. "Backward traceability" .-> A
~~~

Bidirectional traceability helps detect:

- **Requirement without tests:** could be missing coverage, or out-of-test-scope requirement with documented justification.
- **Test without requirement/risk:** could be an orphan test, or a technical test needing linkage to a relevant risk/constraint.
- **Evidence from wrong build:** conclusions fail to prove quality of the version under review.
- **Defect unlinked to requirements:** hard to determine impact and regression scope.

### 6.3. Do Not Force Every Link to Be One-to-One

A security requirement may be tested via unit tests, integration tests, security tests, and acceptance tests. An access-control test case may protect multiple requirements covering read, update, and export. Allow many-to-many links, while stating the **link rationale** to avoid connecting everything blindly.

## 7. Tracing Functional and Non-Functional Requirements

A common mistake is putting only user stories and functional tests in the RTM. Non-functional requirements must also have conditions, measurements, and evidence.

### 7.1. Performance Traceability Example

Illustrative requirement:

> On the designated checkout build, in the defined performance environment, at 300 concurrent requests and agreed test data distribution, checkout API p95 response time does not exceed 2 seconds; error rate does not exceed approved threshold.

Traceability:

| Element | Example |
| --- | --- |
| Requirement | REQ-PERF-07 |
| Risk | R-PERF-01: slow checkout causes user abandonment or timeouts |
| Test condition | COND-PERF-01: 300 concurrent requests under defined workload |
| Test case / procedure | PERF-01: ramp up, sustain load, collect metrics, and shut down safely |
| Oracle | p95 ≤ 2 seconds; error rate ≤ specific approved threshold |
| Environment | Recorded build, CPU/RAM, DB, network, config, and data |
| Evidence | Report of latency distribution, throughput, error rate, resource metrics |

Writing only "performance test = PASS" without saving workload profile, duration, data, and environment is insufficient to compare across builds.

### 7.2. Security Traceability Example

Requirement: users may view only orders within their permission scope.

- Risk: exposing customer data by altering ID in URL or calling API directly.
- Condition: account A requests resource belonging to account B; store staff role from another branch.
- Test case: try GET/PUT/DELETE across role and object matrix.
- Oracle: reject per contract, no sensitive body data leaked, DB unaltered.
- Evidence: redacted requests/responses, audit logs, and DB check results.

Checking only that a UI button is hidden does not prove the API protects data. Traceability must point to the **actual control point**.

### 7.3. Usability / Validation Traceability Example

Requirement/goal: new customers can complete checkout and understand total price before confirming.

- Risk: customers fail to notice shipping fees or expired vouchers.
- Condition: displaying totals with/without voucher, voucher errors, fee updates.
- Test case: verify UI price display and API totals; UAT assigns tasks to new users to verify and explain price items.
- Evidence: screenshots/UI, responses, task completion rate, help counts, and observations.

A passing API test cannot replace evidence that users understand accurately. Traceability should clarify which evidence supports verification and which supports validation.

## 8. From Traceability to Coverage Evaluation

Traceability is the basis for computing and explaining coverage, yet **having links does not mean testing passed**.

### 8.1. Coverage Levels to Distinguish

| Coverage Type | Question | Example Calculation |
| --- | --- | --- |
| **Requirement design coverage** | How many requirements link to at least one test condition/case? | 8/10 requirements have designed tests |
| **Requirement execution coverage** | How many requirements have at least one linked test executed? | 7/10 requirements have executed cases |
| **Requirement pass coverage** | How many requirements satisfy defined PASS rules? | 5/10 requirements have all mandatory cases run and passing |
| **Risk coverage** | Which priority risks have suitable tests and evidence? | 4/5 High risks have executed tests |
| **Condition coverage** | How many test conditions have executed? | 12/15 conditions ran |
| **Code coverage** | Which code ran per statement/branch/... metrics? | 85% branch coverage |

Denominators differ, so never add or collapse them into one unexplained "coverage" percentage.

### 8.2. Example Calculating Coverage from RTM

Suppose there are 10 requirements:

- 8 requirements have at least one test condition: **80% requirement design coverage**.
- 7 requirements have executed tests: **70% requirement execution coverage**.
- 5 requirements have all mandatory cases run and PASS: **50% requirement pass coverage**.

These three numbers describe three distinct states. A requirement may have tests not yet run; one passing case alongside another BLOCKED case; or open defects. Never use 80% design coverage to claim "tested 80% pass."

### 8.3. Coverage Must Consider Link Quality

A requirement linked to a test named "test checkout" lacking assertions relevant to that requirement should not count as substantive coverage. Check:

- Does the test condition directly evaluate the requirement?
- Do expected results have a valid oracle source?
- Does the data actually trigger the needed condition?
- Do observation points prove critical outcomes?
- Did the test run on the relevant build/environment?
- Are any failed, blocked, or unrun cases reported separately?

Coverage is an indicator aiding decisions, not an absolute certificate of quality.

## 9. Using Traceability for Impact Analysis When Requirements Change

Requirements change due to new policies, user feedback, discovered defects, legal shifts, architecture, or integrations. When a requirement changes, know **which links are impacted**.

### 9.1. Impact Analysis Process

1. Identify requirement ID, old/new versions, and exact delta.
2. Locate linked test conditions, test cases, procedures, and evidence.
3. Locate related risk IDs, components, APIs, data, and dependent requirements.
4. Classify links: directly changed, indirectly potentially affected, unaffected with justification.
5. Determine tests needing updated oracles, new data, added conditions, fixture updates, or retirement.
6. Select targeted tests and regression by risk level.
7. Record results on the new build and update the RTM.

### 9.2. Example Requirement Change

REQ-PAY-03 previously stated only "success callback updates order." The new version adds "callbacks may arrive multiple times; each transaction is recorded once."

| Related Element | Changes to Review |
| --- | --- |
| Requirement | Clarify idempotency and side-effect rules |
| Risk | Add/evaluate duplicate-recording risk |
| Test condition | Add duplicate callbacks, concurrent callbacks, retry after lost response |
| Test case | Add TC-PAY-01/02/03 |
| Test data | Transaction IDs, event IDs, before/after states, reset data |
| Test environment | Support parallel callbacks and timeout simulation |
| Oracle | One business transaction, accurate final state and side effects |
| Evidence | DB, event logs, request/correlation IDs, and build |

Updating only requirement text without reviewing tests makes the matrix show a new requirement existing with zero evidence. Hence traceability must stay coupled with change management.

### 9.3. Determining Regression Scope via Links

Not every change demands running the entire test suite, yet chosen scope needs justification. Prioritize:

- Tests directly linked to changed requirements.
- Tests linked to the same service, API, data, or state model.
- Tests protecting other requirements sharing components.
- High-risk tests, defect-prone areas, or severe-impact paths.
- Integration and end-to-end tests verifying side effects.

If a critical test cannot run due to missing environment, mark BLOCKED and residual risk; never assume other tests covered it.

## 10. Managing Orphan Requirements/Tests and Weak Links

### 10.1. Orphan Requirements

Requirements lacking links to test conditions/cases or appropriate evidence within required scope. Possible causes:

- New requirement not yet test-designed.
- Non-functional requirement overlooked.
- Tests written without linking IDs.
- Requirement changed while RTM was not updated.
- Requirement needs no standalone test yet lacks a documented decision/explanation.

Not every requirement without tests is automatically a mistake. Some requirements are verified through review, analysis, inspection, or other activities. In that case, record **the alternative method and evidence**, never leave cells blank.

### 10.2. Orphan Tests

Tests lacking clear links to requirements, risks, or test objectives may be:

- Technical tests needing links to risks/constraints.
- Old tests for retired features.
- Redundant tests no longer adding value.
- Tests created from defects/incidents missing links.

Do not delete a test immediately upon seeing no requirement ID. Identify its purpose, owner, and protected evidence; then link, merge, or retire with review.

### 10.3. Wrong or Overly Broad Links

One "login succeeds" test does not automatically cover every account-security requirement. One "checkout end-to-end" test may walk many steps, yet without checking prices, states, and side effects it does not prove those corresponding requirements.

Good traceability must be **specific enough for reviewers to see which part of a requirement a case checks**, not merely attaching IDs for numbers.

## 11. Attaching Evidence to Traceability Reliably

A test result is valuable when others can understand and verify it. Evidence needs enough context to answer: **who ran it, what ran, on which version, under what conditions, what was observed, and against which oracle?**

### 11.1. Metadata of a Single Execution

| Field | Example |
| --- | --- |
| Execution ID | EX-139 |
| Test case ID / version | TC-PAY-03 v2 |
| Build / commit | 2.4.2 / recorded commit |
| Environment | Staging, payment sandbox config |
| Timestamp | Timezone-aware timestamp |
| Runner / executor | QA or specific CI pipeline |
| Test data | Fixture ID, synthetic transaction ID, initial state |
| Result | PASS / FAIL / BLOCKED / NOT RUN / INCONCLUSIVE |
| Actual / expected | Observed outcome and applied oracle |
| Artifact | Logs, traces, screenshots, reports, query outputs |
| Defect / issue | BUG-217 if any |

### 11.2. Evidence Must Be Safe and Sufficient

Do not attach passwords, tokens, card numbers, OTPs, personal data, or environment secrets to RTMs and test reports. Mask/anonymize, restrict access, and store artifacts in controlled locations. For DB evidence, query only fields needed to verify the requirement.

Evidence need not be screenshots. Depending on the goal, it can be:

- Assertion results and runner reports.
- Redacted API requests/responses.
- DB state, transaction IDs, event IDs.
- Logs/traces and metrics.
- Performance or security measurement results.
- UAT minutes, task observations, and authorized sign-off.
- Review records or acceptance decisions when using static testing/reviews.

### 11.3. Do Not Confuse Evidence with Conclusion

A screenshot showing "Payment successful" proves only that the UI displayed that text at capture time. It does not prove funds were recorded accurately, only one order was created, or the payment partner confirmed. Select evidence matching the exact claim the requirement makes.

## 12. Using Traceability Across Test Levels and Types

One requirement may require multiple test levels/types for sufficient evidence:

| Requirement | Unit | Integration | System / E2E | Acceptance / UAT |
| --- | --- | --- | --- | --- |
| Accurate total calculation | Isolated calculation rules | Pricing + voucher + tax | Complete checkout | Buyer confirms total is clear |
| No duplicate payment | Idempotency function | DB/queue/consumer | System-wide retry flow | Business reconciles transactions |
| Order authorization | Policy function | API + identity store | User flow | Confirm operational roles fit |
| Checkout performance | Less suited for whole-system conclusion | Measure relevant component | Load/performance test | Evaluate experience in realistic context |

Traceability does not demand every requirement have tests at every level. Choose levels capable of catching requirement failures at reasonable cost with sufficient risk evidence. Good unit tests do not replace integration checks if failures occur in cross-service transactions.

## 13. Tools and Organizing Traceability

### 13.1. Choosing an Appropriate Management Level

| Scale / Context | Suitable Management Approach |
| --- | --- |
| Small team, compact scope | RTM table with IDs, owners, tests, results, and evidence links |
| Multiple teams, multiple versions | Requirement/test/defect management tools with controlled links |
| Test automation in repository | ID annotations/tags, metadata files, CI reports, and issue links |
| Audit / compliance projects | Requirement baselines, change history, approvals, access-controlled evidence |
| Continuous-release products | Automated aggregation linking issues, test runners, builds, and defect trackers |

Do not pick a tool merely for feature count. Define who updates, when, which data is authoritative, how versions are handled, and how broken links are detected.

### 13.2. ID and Versioning Rules

A useful ID convention:

~~~text
REQ-PAY-03      Requirement
R-PAY-01        Risk
COND-PAY-02     Test condition
TC-PAY-02       Test case
EX-128          Test execution
BUG-217         Defect
EVID-128-01     Evidence artifact
~~~

IDs should be stable and independent of fragile line numbers or filenames. When requirement content changes substantially, preserve versions/baselines so tests know which version they target. Never reuse an old ID for a completely different requirement.

### 13.3. RTM Update Workflow

1. When creating a requirement, assign ID, owner, source, version, and status.
2. When analyzing requirements, link risks, objectives, and test conditions.
3. When designing tests, link test cases/procedures and oracles.
4. When running tests, attach execution ID, build, environment, result, and evidence.
5. When logging defects, link defects to affected tests, requirements, and risks.
6. When requirements change, review all forward/backward links.
7. Before release, generate coverage reports and list unresolved gaps/risks.

## 14. Common Mistakes in Traceability

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Linking test IDs to requirements without conditions | Unclear which aspect the test verifies | Decompose requirements into concrete conditions |
| Linking one broad test to too many requirements | Inflates apparent coverage | Identify which assertions/evidence prove each requirement |
| Tracing only forward from requirements to tests | Fails to spot orphan tests or wrong-build evidence | Maintain bidirectional traceability |
| Tracing only functional requirements | Misses performance, security, ops, usability | Classify and trace non-functional requirements too |
| Having tests without oracles | Cannot reliably conclude right/wrong | Confirm acceptance criteria and expected sources |
| Recording PASS without build/environment | Results fail to prove the releasing version | Attach execution IDs and metadata |
| Failing to update RTM on requirement changes | Tests keep validating old policies | Pair change management with impact analysis |
| Treating linked requirements as PASS | Confuses design coverage with execution/pass coverage | Report design, execution, results, and defects separately |
| Deleting orphan tests immediately | May lose protection for risks or historical defects | Verify purpose, owner, and replacement tests |
| Maintaining overly detailed manual RTM never used | Wastes effort, data quickly goes stale | Focus on decision-valuable links and automate where sensible |

## 15. Practice Exercises

### Exercise 1 — Decomposing a Large Requirement

Requirement: **"Customers can refund paid orders per policy."**

Decompose into at least four testable requirements/conditions. Each condition needs a test case and expected result.

**Hint:**

- Unpaid orders cannot be refunded.
- Paid orders within deadline can request refund.
- Fully refunded orders cannot be refunded a second time.
- Provider-declined refund requests preserve appropriate state and data.
- Retrying the same refund request creates no duplicate refund.

Clarify what "per policy" covers: deadline, roles, item types, restocking/retained fees, and partial vs. full handling; do not guess oracles.

### Exercise 2 — Finding Orphan Requirements and Orphan Tests

An RTM shows:

| Requirement | Linked Tests |
| --- | --- |
| REQ-01 Create order | TC-01, TC-02 |
| REQ-02 View-order permissions | None |
| REQ-03 Checkout p95 ≤ 2 seconds | TC-03 (asserts only HTTP 200) |

Additionally, TC-99 tests retries with no linked requirement or risk.

Identify the issues and actions.

**Hint:** REQ-02 is a requirement lacking test evidence or an alternative verification method. TC-03 is linked yet its assertion fails to prove p95; workload and latency measurements are needed. TC-99 is a traceability orphan test; locate retry/idempotency risks/requirements or confirm a valid technical objective.

### Exercise 3 — Calculating Coverage Properly

Given 8 requirements:

- 7 have at least one test condition.
- 6 have designed test cases.
- 5 have at least one executed test.
- 3 have all mandatory tests PASS.

Calculate the four corresponding ratios and explain why you cannot call all of them "87.5% coverage."

**Hint:**

- Requirement design coverage: 7/8 = 87.5%.
- Requirements with test cases: 6/8 = 75%.
- Requirement execution coverage: 5/8 = 62.5%.
- Requirement pass coverage under "all mandatory tests PASS": 3/8 = 37.5%.

Each ratio uses a different definition and denominator. Reports must state calculation rules.

### Exercise 4 — Impact Analysis When Requirements Change

REQ-INV-02 changes from "never oversell inventory" to "PENDING orders do not reserve stock; only CONFIRMED orders reserve stock." Identify links to review.

**Hint:** State model, test conditions on PENDING/CONFIRMED, inventory data, concurrent requests, cancel/timeout, retries, DB transactions, API showing available counts, and staff confirmation flows. Review old tests that assumed PENDING already reserved inventory.

### Exercise 5 — Attaching the Right Evidence to a Requirement

A security test PASSes because the UI hides the "View someone else's order" button. What additional evidence do you need to conclude the API does not leak data?

**Hint:** Use A's token to call B's endpoint directly, verify status code and body, confirm no sensitive data appears, confirm DB remains unchanged on write attempts, store redacted request/response, and link to build.

### Exercise 6 — Designing a Small RTM

Pick a feature in a product you know. Create at least three requirements, each with risk, test condition, test case, expected result, execution status, and evidence to retain. Intentionally include one BLOCKED case to practice reporting residual risk.

**Hint:** No need to pick many features. Favor clear requirements with at least one boundary, error state, or access rule. Ensure every test has a sound basis and never let one PASS represent all conditions.

## 16. Project Adoption Checklist

- [ ] Every requirement has an ID, source, owner, version, and scope.
- [ ] Requirements were reviewed for clarity, consistency, verifiability, and acceptance criteria.
- [ ] Large requirements are decomposed into sufficiently concrete test conditions.
- [ ] Key risks and test objectives are linked to requirements.
- [ ] Every test condition/case has an oracle and expected-result source.
- [ ] Test cases include preconditions, data, steps, observation points, and status.
- [ ] Executions tie to build, environment, timestamp, and executor/runner.
- [ ] Evidence suffices for others to audit conclusions and is stored safely.
- [ ] Bidirectional traceability is maintained; orphan requirements and orphan tests have dispositions.
- [ ] Coverage distinguishes design, execution, PASS, and risk coverage.
- [ ] Requirement changes include impact analysis across tests, data, environment, and regression.
- [ ] FAIL, BLOCKED, NOT RUN, INCONCLUSIVE, and residual risks are reported separately.
- [ ] RTM stays updated alongside the change lifecycle rather than being filled only at project end.

## 17. Key Takeaways

**Traceability connects what needs to be built with what needs to be tested and the evidence showing how it was tested.** A requirement does not automatically turn into a test; it must be decomposed into conditions, specified via test cases with oracles, executed on a defined build/environment, and attached to results/evidence.

Bidirectional traceability reveals whether a requirement is protected, whether a test still has a basis, how far changes ripple, and what coverage figures truly mean. Maintained in right proportion, it transforms testing from a loose list of cases into **an explainable, auditable chain of evidence supporting sound decisions**.
