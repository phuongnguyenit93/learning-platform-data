# Identifying, Prioritizing, and Tracing Tests to Requirements

## Objectives and Scope

A test suite can contain hundreds or thousands of test cases. As volume grows, a team needs to answer three questions: which test case is being referenced, which ones must run first, and which requirement each case verifies. These three questions correspond to **test case identification**, **test prioritization**, and **requirements-to-test traceability**.

Identification provides stable references to individual test cases across plans, defect reports, and execution histories. Prioritization allocates time and resources to the highest-value checks. Traceability reveals which requirements are already tested, which test cases prove a specific rule, and which parts of the suite are affected when a requirement changes.

Within **VALIDATION_TESTING_TEST_DESIGN**, these three activities help turn requirements and business rules into test cases with clear inputs, expected results, and traceability. A well-written test case without a stable ID is hard to manage; an identified suite without priority is hard to schedule under time pressure; a large suite unlinked to requirements cannot demonstrate coverage.

After this lesson, learners will be able to:

- Design test case identification conventions that are stable, readable, and not overly coupled to project layout.
- Distinguish test case IDs from titles, requirement IDs, run IDs, and defect IDs.
- Determine priority levels based on risk, business impact, and execution conditions.
- Distinguish test case priority from defect severity and requirement priority.
- Build a bidirectional traceability matrix across requirements, test conditions, and test cases.
- Detect untested requirements, ungrounded test cases, and stale links.
- Perform impact analysis when requirements, designs, or test data change.
- Maintain identification, priority, and traceability throughout the test lifecycle.

## 1. What Is Test Case Identification?

**Test case identification** is assigning a unique identifier to each test case so it can be referenced consistently across documentation, test management tools, execution reports, defects, and change histories.

A test case typically has at least two identifying components:

- **Test case ID:** a unique, stable code used for referencing.
- **Test case title:** a descriptive name summarizing the objective or behavior to verify so humans quickly grasp the content.

Example:

| Attribute | Value |
|---|---|
| Test case ID | TC-ORD-014 |
| Title | Reject order creation when cart is empty |
| Requirement ID | REQ-ORD-003 |
| Test condition ID | COND-ORD-007 |
| Priority | High |
| Test level | System |
| Test type | Functional |

Code TC-ORD-014 uniquely identifies the case. The title describes the behavior. REQ-ORD-003 indicates the requirement source. Remaining fields describe the objective and how the test case is managed. Do not pack all metadata into one long ID string, because attributes like priority, level, or requirement links can change over time.

### 1.1. Why Are Stable IDs Needed?

Stable IDs enable:

- Referencing test cases in discussions and reports independently of editable titles.
- Linking test cases to requirements, defects, test runs, test suites, and evidence.
- Tracking revision history when test case content or titles are updated.
- Distinguishing cases with similar-sounding titles.
- Searching, filtering, and aggregating results across multiple product versions.
- Avoiding confusion when multiple teams collaborate on a single test suite.

If a test case title changes from "Test order creation error" to "Reject order creation when cart is empty," its ID can stay the same provided the underlying test objective and core scope remain unchanged. Historical reports therefore continue pointing to the exact same case.

### 1.2. Distinguishing Different Identifier Types

| Identifier Type | What It Identifies | Example |
|---|---|---|
| Requirement ID | Requirement or rule to satisfy. | REQ-ORD-003 |
| Test condition ID | Condition or aspect to verify. | COND-ORD-007 |
| Test case ID | Designed test case. | TC-ORD-014 |
| Test suite ID | Group of test cases managed or executed together. | TS-ORDER-SMOKE |
| Test run ID | One execution of a test suite on a specific build and environment. | RUN-2026-12-10-01 |
| Defect ID | Logged defect. | BUG-4821 |
| Test data ID | Reusable dataset or fixture. | DATA-ORDER-EMPTY-01 |

These identifiers are related yet non-interchangeable. One test case may run many times across many test runs; each run holds its own outcome and evidence. One test case can also uncover multiple defects across different runs.

## 2. Principles for Designing an ID Convention

An ID convention needs to be clear enough for uniform adoption while avoiding volatile information.

### 2.1. Properties of a Good ID

A good ID typically satisfies:

- **Unique:** no two active test cases share the same ID.
- **Stable:** does not change simply because a title is edited, a folder moves, or an owner changes.
- **Easy to reference:** concise enough to read, copy, and discuss.
- **Convention-driven:** the team knows how new IDs are allocated and how collisions are resolved.
- **Extensible:** supports growing test counts without renumbering existing IDs.
- **Non-misleading:** the ID should not imply priority or status if those attributes can change.

### 2.2. Common ID Patterns

A simple pattern:

~~~text
TC-<DOMAIN>-<SEQUENCE>
~~~

Examples:

~~~text
TC-ORD-001
TC-ORD-002
TC-PAY-001
TC-AUTH-015
~~~

Where:

- TC is the prefix indicating a test case.
- DOMAIN is the business domain or feature code.
- SEQUENCE is a unique sequential number within that domain.

A project may use a global sequence instead of domain-scoped sequences:

~~~text
TC-000001
TC-000002
TC-000003
~~~

Global numbering is simpler under centralized management. Domain codes help readers recognize the product area directly from the ID. Pick one convention suited to the tooling, scale, and project structure; avoid mixing multiple ad-hoc styles.

### 2.3. Should Priority Be Embedded in the ID?

Do not encode priority into IDs like TC-HIGH-ORD-014 when priority can change. When risk is reassessed, a test case might shift from High to Medium, yet its ID must not be forced to change.

Similarly, avoid embedding volatile information such as:

- Owner's name.
- Current sprint or release.
- Environment name.
- Execution status.
- Execution date.
- Defect severity.

These attributes belong in dedicated metadata fields inside the test management system.

### 2.4. Rules for Issuing and Managing IDs

The team should define:

1. Who or which system is authorized to issue IDs.
2. Whether IDs are allocated per domain or globally.
3. Whether used IDs may ever be reused after deleting a test case.
4. How duplicate IDs are resolved when merging two test suites.
5. When splitting one test case into several, which case retains the old ID.
6. When merging two test cases, which ID survives and how the other is marked.
7. How retired or superseded test cases are managed.

A safe rule is never reusing an issued ID. If a test case is removed, retain a historical record marked retired or deprecated and reference its replacement if any. Reusing old IDs can cause historical reports to point to new content erroneously.

### 2.5. When Should a New ID Be Issued?

Issue a new ID when the objective, test condition, or behavioral scope changes significantly enough that old and new cases must be managed as two distinct test cases.

You can keep the existing ID when:

- Rewording text for clarity.
- Updating data while still verifying the same rule.
- Adjusting steps while the objective and verification outcomes stay unchanged.
- Updating requirement links because a document was renumbered while the rule remains the same.

Issue a new ID when:

- Splitting a composite case into independent cases with different objectives.
- Adding a business branch requiring separate outcome tracking.
- Changing input conditions so the test case verifies a different rule.
- Merging or replacing cases under a tracked management decision.

When splitting a test case, the original ID can stay with the case continuing the original objective while new IDs are issued for derived cases. Record "derived from," "replaced by," or equivalent relationships to preserve history.

## 3. Writing Clear Test Case Titles

IDs support referencing; titles support understanding. A test case title should describe the key behavior or condition, avoiding vague headings.

Unclear titles:

- Check order.
- Test payment.
- Check invalid data.
- Case 14.

Clearer titles:

- Reject order creation when shopping cart is empty.
- Confirm payment only when transaction amount matches order total.
- Do not record twice when receiving duplicate payment webhooks.
- Release inventory when canceling a valid awaiting-payment order.

You can use the structure:

~~~text
<Behavior verb> + <object> + <key condition>
~~~

Examples:

- Accept discount code when order meets minimum threshold.
- Reject login when account is locked.
- Keep balance unchanged when transaction is declined.
- Transition order to PAID status after receiving valid confirmation.

Titles should be concise yet distinguish between cases. Avoid stuffing full data into the title; concrete data belongs in preconditions and test data.

## 4. What Is Test Case Priority?

**Test case priority** expresses the relative necessity or order in which a team should allocate resources to design, prepare, and execute a test case. Priority helps decide which checks must run first when time, environments, or staffing are constrained.

Priority is neither an execution outcome nor the severity of a discovered defect. A high-priority test case can still pass; a critical defect can be uncovered by test cases of varying priority levels.

For example, a test verifying payment amount accuracy typically carries high priority because errors directly impact financial transactions. A test checking how a secondary icon renders may carry lower priority if business impact is limited.

### 4.1. Why Prioritize?

Prioritization helps:

- Select test cases for smoke suites or post-deployment sanity checks.
- Order testing when regression time is constrained.
- Focus on high-impact areas or major changes.
- Decide which cases need special environments, data, or specialists.
- Support release-level test planning.
- Explain residual risk when the full suite cannot be executed.

Priority is a risk- and context-driven decision. It needs re-evaluation when the product, requirements, data, environment, or defect history changes.

## 5. Basis for Assessing Priority

A common approach evaluates risk using **likelihood of failure** and **impact if failure occurs**.

### 5.1. Likelihood of Failure

Factors that increase defect likelihood:

- New or recently modified functionality.
- Complex logic, heavy branching, or numerous conditions.
- Multiple interacting components and external dependencies.
- History of frequent or recurring defects.
- Frequently changing source code or configuration.
- Diverse, hard-to-control input data.
- Concurrency, asynchronous processing, or time-dependent behavior.
- Limited team familiarity with that area.

Do not judge likelihood purely by intuition. Base it on defect metrics, change history, complexity, operational feedback, and domain knowledge.

### 5.2. Impact Severity

If a defect occurs, consequences may include:

- Incorrect monetary amounts, transactions, or revenue.
- Data loss, corruption, or exposure.
- Access control or regulatory violations.
- Disruption of core functionality.
- Broad impact across many users or workflows.
- Inability to recover or reconcile.
- Degraded experience on critical user journeys.
- Reputational damage or contractual SLA breaches.

Impact must be assessed within product context. A minor bug in a specialized admin feature can cause massive impact if it affects system-wide access control.

### 5.3. Illustrative Risk Scoring

Teams can use a 1-to-5 scale for likelihood and impact:

\[
RiskScore = Likelihood \times Impact
\]

Example:

| Score | Likelihood | Impact Level |
|---:|---|---|
| 1 | Very rare, few signs of failure | Negligible |
| 2 | Low | Minor, easily remedied |
| 3 | Medium | Affects one feature or user group |
| 4 | High | Affects critical workflow or many users |
| 5 | Very high | Could cause major loss, data loss, or severe outage |

Scores can be grouped as follows, though thresholds must be agreed upon by the team:

| Risk Score | Illustrative Risk Level |
|---:|---|
| 1–4 | Low |
| 5–9 | Medium |
| 10–16 | High |
| 17–25 | Very High |

Numeric scores are not absolute precision measurements. Two risks with equal scores may differ fundamentally; e.g., a security flaw carries irreversible impact despite low likelihood. Thus, safety, security, compliance, and sensitive-data risks may require dedicated prioritization rules.

### 5.4. Additional Factors

Beyond likelihood and impact, consider:

- **Degree of change:** recently changed code, configuration, or data may need early verification.
- **Usage frequency:** frequently used flows affect more users.
- **Dependency blast radius:** a shared component can impact many features.
- **Detectability:** hard-to-observe defects may require proactive testing.
- **Execution cost:** required time, data, environment, and access permissions.
- **Automatability:** whether the test runs fast and stably or requires manual inspection.
- **When results are needed:** pre-deploy, post-deploy, or before a business milestone.
- **Incident history:** areas with past outages may warrant higher priority.

Never prioritize a test case solely because it runs cheaply. Priority reflects value and risk; execution cost informs scheduling and scoping under real resource constraints.

## 6. Priority Levels and Usage Conventions

Teams should standardize a simple priority scale with definitions and examples. Options include P0–P3 or Critical–High–Medium–Low. What matters is shared understanding.

### 6.1. Example P0–P3 Scale

| Level | Meaning | Handling Guidance |
|---|---|---|
| P0 – Urgent | Verifies core flows or severe risks; skipping could render the release unsafe or unusable. | Run first; results required before deployment decisions. |
| P1 – High | High risk or critical feature; defects significantly affect users or business. | Run early in the test cycle. |
| P2 – Medium | Standard functionality, limited impact, or workarounds exist. | Run after P0/P1 checks per plan. |
| P3 – Low | Low risk, rarely used, or minor impact. | Run as capacity permits or within appropriate regression scope. |

Do not assume P0 always maps mechanically to a single RiskScore threshold. Teams need explicit criteria and exception rules, particularly for contractual or regulatory mandates.

### 6.2. Classification Examples

| Test Case | Primary Risk | Illustrative Priority | Rationale |
|---|---|---|---|
| Verify payment amount matches order total | Wrong charge or wrong transaction confirmation | P0 | Direct financial and reconciliation impact. |
| User cannot view orders belonging to another account | Data leak and access control breach | P0 | Severe security impact. |
| Reject expired promo code | Promotion applied against policy | P1 | Affects revenue and business rules. |
| Verify list filtering by status | Partial incorrect data display | P2 | Limited functional impact. |
| Verify secondary icon on help page | Minor display misalignment | P3 | Does not affect core business flows. |

This classification is illustrative. Every project determines priority based on user reach, impact, policy, and actual risks.

### 6.3. Priority Is Not a Rigid Execution Order

P0 and P1 typically run first, yet actual execution order also depends on:

- Is test data ready?
- Are environments or dependent services running?
- Which test is a prerequisite for another?
- Can tests run safely in parallel?
- Which results are needed ahead of a release gate?
- Which tests have long setup lead times and should start early?

Therefore, priority is one scheduling input. Execution schedules also account for dependencies, resources, and timing.

## 7. Distinguishing Test Priority, Requirement Priority, and Defect Severity

These three concepts are frequently confused:

| Concept | Description | Example |
|---|---|---|
| Requirement priority | Business importance or implementation order of a requirement. | Payment feature is a high-priority requirement. |
| Test case priority | Necessity of running a test case to mitigate risk. | Checking payment amount matches order is P0. |
| Defect severity | Seriousness of consequences caused by a defect. | A bug recording wrong payment amounts has Critical severity. |
| Defect priority | Urgency to fix a defect in release context. | A minor display bug on a campaign homepage may be bumped up in fix priority. |

A high-priority requirement does not mean every associated test case shares the same priority. A critical requirement may have many test cases, some covering core transaction paths and others checking low-risk display details.

Likewise, a high-priority test case does not guarantee every defect it finds will be high severity. Severity is evaluated once the defect is observed and its real impact is understood.

## 8. What Is Requirements-to-Test Traceability?

**Test traceability** is the ability to link bidirectionally among requirements, business rules, test conditions, test cases, execution results, and defects. Traceability shows what a test case was created to verify and which cases cover a given requirement.

A common traceability chain:

~~~text
Requirement
    |
    v
Business Rule / Acceptance Criterion
    |
    v
Test Condition
    |
    v
Test Case
    |
    v
Test Run / Evidence
    |
    v
Defect (if discovered)
~~~

Not every project needs every intermediate layer, yet the link between requirements and test cases must be clear enough to assess coverage and perform change-impact analysis.

### 8.1. Forward and Backward Traceability

- **Forward traceability:** tracing from requirements to test conditions and test cases. Goal: ensure every in-scope requirement is examined and appropriately tested.
- **Backward traceability:** tracing from test cases back to source requirements or risks. Goal: ensure every test case has a reason to exist and eliminate purposeless tests.

Forward traceability example: REQ-PAY-004 stipulates the same transaction must not be recorded twice. The team locates test cases checking duplicate webhooks and resending requests with the same idempotency key.

Backward traceability example: TC-PAY-018 tests late-arriving payment notifications. Tracing backward, this test case must point to a rule on delayed events, state model, or accepted risk.

### 8.2. One-to-Many and Many-to-Many Relationships

A single requirement may need multiple test cases to verify:

- Success flows.
- Rejection flows.
- Boundary values.
- Different roles.
- Pre- and post-states.
- Integration failures and recovery.

A single test case can also verify multiple related requirements—for instance, a payment flow verifying amount, order status, and transaction uniqueness together. However, avoid linking one test case to too many requirements if you cannot clearly explain which evidence proves which requirement.

Traceability relationships are often many-to-many. Test management tools should store lists of links rather than a single requirement ID field when granular traceability is needed.

## 9. Building a Traceability Matrix

A Requirements Traceability Matrix (RTM) is a table linking requirements with test conditions, test cases, and outcomes.

### 9.1. Minimal Structure

| Requirement ID | Requirement / Rule | Test Condition ID | Test Case ID | Priority | Coverage Status |
|---|---|---|---|---|---|
| REQ-ORD-001 | Only active accounts may create orders | COND-ORD-001 | TC-ORD-001, TC-ORD-002 | P1 | Designed |
| REQ-ORD-002 | Cart must contain at least one item | COND-ORD-002 | TC-ORD-003 | P1 | Designed |
| REQ-PAY-001 | Payment amount must match order total | COND-PAY-001 | TC-PAY-001, TC-PAY-002 | P0 | Executed |
| REQ-PAY-002 | Do not record the same transaction twice | COND-PAY-002 | TC-PAY-003 | P0 | Not run |

Statuses in the matrix must follow a consistent convention. For example:

- Not designed: no test case exists yet.
- Designed: designed but not yet executed.
- Ready: data and environment prepared.
- Executed: executed; refer to separate execution outcome.
- Blocked: unable to execute due to dependency or environment.
- Passed / Failed: execution result for a specific test run.
- Deferred / Out of scope: postponed or excluded per justified decision.

Avoid collapsing design status and execution status into a single field if doing so loses information. A test case may be designed yet not ready, or run in one environment yet not in another.

### 9.2. Bidirectional Traceability Example for Ordering

Suppose illustrative requirements:

- REQ-ORD-001: Account must be active and hold order creation permission.
- REQ-ORD-002: Cart must not be empty.
- REQ-INV-001: Must not reserve beyond available stock.
- REQ-PAY-001: Transaction amount must match amount payable.
- REQ-PAY-002: One payment notification must not produce duplicate effects.

Matrix:

| Requirement ID | Test Case ID | Verification Objective |
|---|---|---|
| REQ-ORD-001 | TC-ORD-001 | Create order with active account. |
| REQ-ORD-001 | TC-ORD-002 | Reject locked account. |
| REQ-ORD-002 | TC-ORD-003 | Reject empty cart. |
| REQ-INV-001 | TC-ORD-004 | Order exact available inventory quantity. |
| REQ-INV-001 | TC-ORD-005 | Reject quantity exceeding inventory. |
| REQ-PAY-001 | TC-PAY-001 | Accept transaction with matching amount. |
| REQ-PAY-001 | TC-PAY-002 | Reject transaction with mismatched amount. |
| REQ-PAY-002 | TC-PAY-003 | Handle repeated webhook without duplicate recording. |

From this matrix, the team can trace forward: REQ-PAY-001 is tested by two test cases. And backward: TC-PAY-003 exists to verify REQ-PAY-002.

### 9.3. Detecting Untested Requirements

A requirement with no linked test cases is a signal requiring inspection. However, it is not always a defect:

- The requirement may be verified via review, static analysis, or checks other than test cases.
- The requirement may be excluded from scope with approval.
- The requirement may not yet be clear enough for test design.
- The requirement may be a governance constraint not needing a standalone test case.

Record status and rationale for each untested requirement. Never mark a requirement covered merely because of a generic link; verify which properties the test case actually checks.

### 9.4. Detecting Ungrounded Test Cases

A test case unlinked to a requirement may still be valid if it stems from a risk, regulation, defect history, or quality attribute. In that case, document the alternative source.

For instance, a duplicate-webhook test may link to an inconsistency risk or a technical idempotency requirement. Never retain a test case simply because "it has always run" without an identified objective.

## 10. Traceability at the Appropriate Level of Detail

Not every project needs traceability down to individual test steps. Granularity should match risk, regulations, and change-analysis needs.

Choose among these levels:

| Level | Links | Suitable When |
|---|---|---|
| Basic | Requirement ↔ Test case | Small test suite, few rules and changes. |
| Intermediate | Requirement ↔ Test condition ↔ Test case | Many conditions requiring clearer coverage assessment. |
| Detailed | Requirement ↔ Rule / Model ↔ Condition ↔ Test case ↔ Test run / Evidence ↔ Defect | Complex systems, multiple teams, audit mandates, or high risk. |

Too little traceability obscures what test cases check. Overly granular traceability that goes unmaintained creates overhead and stale data. Choose a level sufficient to answer real managerial and technical questions.

### 10.1. Tracing Individual Examples Rows

If a Scenario Outline has multiple Examples rows, each row may represent a distinct case. When tools support it, store case IDs or example names to trace individual executions.

Linking an entire Scenario Outline solely to one requirement can leave the team unsure which row tests a threshold and which tests a cap. Add test case IDs per row or split Examples groups by rule for clear reporting.

### 10.2. Tracing Data Tables

A Data Table typically supplies data for a single run, so tracing usually sits at the test case containing the step using the table. If individual rows carry independent test significance—such as each row representing a rule or entity with its own verdict—consider splitting into separate test cases or assigning row IDs for tracking.

Never assume every Data Table row is automatically a test case. Determine the objective and unit of pass/fail evaluation.

## 11. Impact Analysis When Requirements Change

One of the highest-value benefits of traceability is determining impact scope when a requirement changes.

For instance, the discount code threshold changes from 500,000 to 600,000 VND. The team can trace through:

1. Requirement containing the threshold.
2. Business rules and decision tables.
3. Test conditions verifying the threshold.
4. Test cases below, at, and above the threshold.
5. Related Examples rows or test data.
6. Historical test runs and reports that must be preserved for auditability.

Then update expected results and rerun affected cases. Unrelated test cases need no edits when justified, yet indirect impacts through combined rules must be reviewed.

### 11.1. Impact Analysis Workflow

1. Identify the changed Requirement ID or Rule ID.
2. Locate all linked test conditions and test cases.
3. Identify dependent test data, fixtures, oracles, and expected results.
4. Check test cases indirectly related via state or workflow.
5. Update documentation and links.
6. Assess rerun priority based on risk.
7. Record results in a new test run without overwriting historical records.

### 11.2. Changes That Do Not Require Changing IDs

If requirement wording changes while the test case verifies the exact same objective and scope, keep the test case ID and update links or data. If changes give the test case a different objective, create a new ID and mark the old case as replaced.

Never change a test case ID merely because a requirement ID was renumbered while content and traceability remain intact. Update the source link and keep change history.

## 12. Managing Test Cases Across Their Lifecycle

Identification, priority, and traceability must be maintained from test creation through retirement.

Illustrative lifecycle:

~~~text
Draft
  |
  v
Reviewed
  |
  v
Approved
  |
  v
Ready
  |
  v
Executed
  |       \
  v        v
Maintained  Retired
~~~

Status names may vary across tools. Distinguish among:

- **Design status:** Draft, Reviewed, Approved, Retired.
- **Readiness status:** Ready, Blocked, Needs data.
- **Execution outcome:** Passed, Failed, Blocked, Not run.
- **Priority level:** P0, P1, P2, P3.

These are distinct data dimensions. Never overload a single status field to represent "approved," "executed," and "high priority" simultaneously.

### 12.1. When a Test Case Is No Longer Relevant

A test case can be retired when:

- The requirement is removed.
- The feature no longer exists.
- The test case is superseded by a clearer case.
- Verification shifted to a different test level.
- Data or environment is no longer supported.

Before retiring, identify dependent links and reports. Preserve history, rationale, and replacement test case if applicable. Never delete old IDs or past results if still needed for audits, defect investigation, or cross-version comparison.

## 13. Organizing Test Suites by Priority and Scope

Prioritization helps construct different execution suites:

- **Smoke suite:** small set checking core functions after a build or deployment.
- **Sanity suite:** quick check of recently changed areas and directly related flows.
- **Regression suite:** checks existing behaviors to catch side effects.
- **Release-critical suite:** high-risk test cases needing results prior to release.
- **Full suite:** broadest set executable within available environment and resource limits.

Suites are execution groupings, not priority levels. One P0 test case may belong to multiple suites; one suite may include multiple priority levels. Manage suite–test case mappings separately.

### 13.1. Selecting Tests Under Time Constraints

When full regression cannot run, you can:

1. Run P0 and P1 test cases.
2. Run tests directly tied to modified code or configuration.
3. Run tests covering dependent components.
4. Run cases that previously uncovered severe defects.
5. Run checks capable of catching broad-impact failures.
6. Explicitly record skipped test cases and residual risk.

Never select tests solely by short runtime. A slower test verifying a severe risk may warrant higher priority than many fast, low-value tests.

### 13.2. Balancing Priority with Dependencies

A test case may not yet be runnable because it needs data, state, or environment produced by another test. During scheduling, identify dependencies and prepare fixtures beforehand.

If test cases run independently, favor parallel execution when environment and data do not collide. If multiple tests mutate a shared resource, isolate data or sequence execution so results do not interfere.

## 14. Comprehensive Example: Identification, Priority, and Traceability for Payments

Suppose an e-commerce system has illustrative requirements:

- REQ-PAY-001: Payment amount must equal the order's payable amount.
- REQ-PAY-002: Transaction is confirmed only when the payment response is valid.
- REQ-PAY-003: Repeated payment notifications must not create duplicate business effects.
- REQ-PAY-004: A canceled order must not transition to paid without an approved exception workflow.

### 14.1. Test Case List

| Test Case ID | Test Case Name | Requirement ID | Priority |
|---|---|---|---|
| TC-PAY-001 | Accept payment when amount matches order | REQ-PAY-001, REQ-PAY-002 | P0 |
| TC-PAY-002 | Reject confirmation when payment amount is less than payable | REQ-PAY-001 | P0 |
| TC-PAY-003 | Reject confirmation when payment response is invalid | REQ-PAY-002 | P0 |
| TC-PAY-004 | Do not record duplicate when receiving the same webhook twice | REQ-PAY-003 | P0 |
| TC-PAY-005 | Handle payment notification arriving after order is canceled | REQ-PAY-004 | P1 |

IDs do not contain priority. If risk reassessment elevates TC-PAY-005 to P0, its ID remains unchanged.

### 14.2. Details of One Test Case

| Field | Value |
|---|---|
| Test case ID | TC-PAY-002 |
| Title | Reject confirmation when payment amount is less than payable |
| Requirement ID | REQ-PAY-001 |
| Test condition ID | COND-PAY-002 |
| Priority | P0 |
| Preconditions | Order is awaiting payment; payable amount is 1,000,000 VND; transaction is authenticated. |
| Test data | Payment notification carrying amount 900,000 VND. |
| Steps | Send a payment notification with a valid signature but an amount lower than the order total. |
| Expected result | Do not confirm order as paid; record mismatch per rule; financial state and data are not updated to success against contract. |
| Oracle | Approved payment rules and integration contract. |
| Evidence | Masked request, response, order status, and transaction record. |

### 14.3. Traceability Matrix

| Requirement ID | Test Condition | Test Case | Coverage |
|---|---|---|---|
| REQ-PAY-001 | Compare transaction amount vs. payable amount | TC-PAY-001, TC-PAY-002 | Positive and negative |
| REQ-PAY-002 | Validate payment response | TC-PAY-001, TC-PAY-003 | Positive and negative |
| REQ-PAY-003 | Handle duplicate notification | TC-PAY-004 | Duplicate event |
| REQ-PAY-004 | Handle event arriving after canceled state | TC-PAY-005 | Late event |

From this table, every requirement has associated test cases and each test case has a source. If REQ-PAY-003 changes, the team can locate TC-PAY-004 and related fixtures, oracles, or test runs.

## 15. Metrics for Tracking Identification, Priority, and Traceability

Several metrics help evaluate test suite health:

### 15.1. Requirement Coverage

\[
RequirementCoverage =
\frac{\text{Number of requirements with appropriate tests}}
{\text{Total number of in-scope requirements}}
\times 100\%
\]

Define what "appropriate tests" means. A requirement counts as covered only when linked test cases genuinely verify key conditions, not merely because an arbitrary link exists.

### 15.2. Traceability Rate

\[
TraceabilityRate =
\frac{\text{Number of test cases with valid traceability sources}}
{\text{Total number of active test cases}}
\times 100\%
\]

Valid sources may be approved requirements, risks, regulations, or model elements. Not every test case must link directly to a requirement if another clear test source exists.

### 15.3. Untested Requirement Rate

\[
UncoveredRequirementRate =
\frac{\text{Number of in-scope requirements lacking appropriate tests}}
{\text{Total number of in-scope requirements}}
\times 100\%
\]

Analyze this metric alongside out-of-scope, awaiting-clarification, and alternative-verification statuses. Never lump approved exclusions together with accidentally missed requirements.

### 15.4. Priority Distribution

Tracking counts of P0, P1, P2, and P3 test cases reveals where the suite concentrates. If nearly every test is P0, the scale is likely overused and no longer differentiates urgency.

Also monitor execution rates by priority. Many unexecuted P0 tests indicate significant release risk; unexecuted P3 tests may be acceptable depending on scope.

### 15.5. Metric Limitations

Ratios alone do not prove test case quality. A test case may link to a requirement yet have weak data, vague expected results, or verify only part of the behavior. Traceability metrics must accompany content reviews, oracle quality, execution outcomes, and risk assessments.

## 16. Common Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Embedding priority in ID. | Forces ID changes when priority shifts, breaking historical links. | Keep IDs stable and store priority in a separate field. |
| Reusing IDs of deleted test cases. | Old reports may mistakenly point to new test cases. | Never reuse issued IDs; use retired status. |
| Overly generic test case titles. | Obscures objective and makes cases hard to distinguish. | Use behavioral verbs with objects and key conditions. |
| Evaluating priority solely by run cost. | Skips high-risk tests that take longer. | Assess impact, failure likelihood, and dependencies first; use cost for scheduling. |
| Confusing test priority with defect severity. | Misaligns test ordering and bug triage. | Manage test priority and defect severity separately. |
| Doing only forward traceability. | Leaves ungrounded test cases or redundant checks. | Perform both forward and backward traceability. |
| Linking test cases to requirements without reviewing content. | Creates false confidence in coverage. | Verify which requirement the expected result actually proves. |
| Linking one test case to too many requirements. | Hard to tell which evidence proves which requirement. | Split test cases or state assertions and links per objective. |
| Failing to update matrix when requirements change. | Stale links and missed regressions. | Apply impact analysis workflow and update traceability by version. |
| Treating every untested requirement as a defect. | Ignores alternative verification or valid exclusions. | Record status, rationale, and alternative verification method. |
| Measuring coverage by test count. | High counts yet critical rules remain untested. | Evaluate by conditions, branches, data, states, and risks. |
| Not preserving history of retired test cases. | Loses ability to explain results from past releases. | Retain ID, retirement rationale, and replacement links. |

## 17. Review Checklist Before Handing Off a Test Suite

Before moving a test suite into execution or handing it off to another team, confirm:

- [ ] Every active test case has a unique and stable ID.
- [ ] IDs follow the project's agreed convention.
- [ ] IDs exclude priority, status, or volatile details.
- [ ] Test case titles describe the behavior and key condition.
- [ ] Test case, requirement, test condition, test run, and defect IDs are clearly distinguished.
- [ ] Each test case has a priority with documented rationale.
- [ ] Priority scale has agreed definitions and examples.
- [ ] Test priority, requirement priority, and defect severity are distinguished.
- [ ] All in-scope requirements have forward traceability.
- [ ] Every test case has backward traceability or an independent testing rationale.
- [ ] Many-to-many links are thoroughly recorded and explainable.
- [ ] Untested requirements or ungrounded tests have documented handling status.
- [ ] Impacts are identified when requirements or rules change.
- [ ] Retired test cases retain history and replacement links where needed.
- [ ] Traceability matrix tracks design status and execution status separately.
- [ ] Coverage metrics are interpreted alongside test quality and residual risk.

## Conclusion

Test case identification establishes unique, stable references; test prioritization focuses resources on high-risk-reduction checks; traceability links tests with requirements and related sources to prove coverage and support change-impact analysis.

When all three activities are managed as distinct yet interconnected attributes, test suites become easier to search, organize, audit, and maintain. Stable IDs preserve history, grounded priorities guide execution decisions, and bidirectional traceability tells the team what has been verified and what still needs attention.
