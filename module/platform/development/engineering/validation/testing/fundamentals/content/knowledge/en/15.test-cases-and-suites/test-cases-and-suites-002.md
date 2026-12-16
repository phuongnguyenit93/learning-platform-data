# Test Case Names, Identifiers, and Traceability

> **Chapter:** Test Cases and Suites  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — building software testing foundations from distinguishing error, defect, and failure to verification, validation, testing levels, and testing types; designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage.

## 1. Why Does a Test Case Need a Clear Name, Identifier, and Links?

A team testing a movie ticket booking system has hundreds of test cases. During a triage meeting, someone says: "The seat hold test failed in yesterday's run." Another asks: "Which test? Was it the one where two customers pick the last seat simultaneously? Or the hold expiration test?" The team finds several cases with nearly identical names, some tests simply called Test 01, Test 02, and the defect is not linked to the test case that discovered it.

When test cases cannot be accurately identified:
- The team struggles to determine which tests ran on which build.
- A defect may be mistakenly assigned to another test.
- Critical requirements lack clear evidence.
- Tests get duplicated or forgotten during changes.
- New team members find it hard to understand the purpose and scope of the test suite.
- Coverage reports may miscount or create a false sense of completeness.

A **test case name** helps humans quickly understand the case's purpose. An **identifier (ID)** provides a unique and stable reference to that case. **Traceability** connects the test case to related requirements, risks, data, runs, defects, and decisions.

These three elements support each other but are not interchangeable. An understandable name does not guarantee uniqueness; a unique ID does not explain the purpose; good IDs and names alone do not establish traceability without links to the test basis and execution evidence.

### Learning Objectives

After this lesson, learners can:

- Distinguish test case, test scenario, test procedure, test suite, test run, and test result.
- Name test cases concisely, meaningfully, and consistently.
- Design unique, stable IDs independent of status or volatile information.
- Record the information fields necessary for others to understand, execute, and maintain the test.
- Perform bidirectional traceability across requirements, acceptance criteria, risks, test cases, defects, and builds.
- Distinguish a test case ID from the ID of individual executions.
- Evaluate coverage using a clear denominator and identify traceability gaps.
- Manage changes, versions, duplicate tests, and retired test cases.

## 2. Distinguishing Artifacts That Need Identification

In a testing process, many artifacts are related but not synonymous.

| Artifact | Meaning | Example |
|---|---|---|
| **Requirement** | A requirement or rule that must be satisfied. | One seat cannot have two active holds simultaneously. |
| **Test condition** | An aspect/situation to verify. | A second customer requests a seat currently held by the first customer. |
| **Test scenario** | A high-level description of a test flow or situation. | Two customers compete to hold the last seat. |
| **Test case** | A set of conditions, data, steps, and expected results specific enough to execute/evaluate. | Create available seat A12, send two concurrent requests, and verify final state. |
| **Test procedure** | Instructions for the execution sequence of one or more test cases. | Log in, create showtime, set data, run requests, and collect logs. |
| **Test suite** | A group of test cases organized by purpose or scope. | Regression suite for the seat hold flow. |
| **Test run / execution** | A single execution of a case or suite on a specific build/environment. | Run TC-HOLD-014 on build 2.8.1 in staging. |
| **Test result** | The outcome of a single execution. | Pass, fail, blocked, or not run per convention. |
| **Defect** | An issue in the product or artifact requiring resolution. | Two requests both create valid holds for A12. |

### 2.1. Why Distinguish Them?

One test case can be executed multiple times:
- On multiple builds.
- On multiple browsers/devices.
- With different data.
- By multiple people or automated agents.
- Across multiple test cycles.

Therefore, **a test case ID should not change on every run**. Each run needs its own execution/run ID to preserve history and evidence.

Similarly, a test suite can contain multiple test cases; a suite can be reorganized without altering the identifiers of individual cases.

## 3. Characteristics of a Good Test Case Name

The name should help readers quickly grasp **the subject/behavior and key conditions**. Avoid writing the name as a long procedure or just a generic word.

### 3.1. Suggested Structure

You can use the structure:

**[Action/subject] + [key condition] + [outcome or verification goal]**

For example:

| Weak Name | Better Name |
|---|---|
| Test seat hold | Reject holding a seat already held validly by another customer |
| Test 01 | Do not create two holds when two customers request the same seat concurrently |
| Test timeout | Do not issue duplicate tickets when payment callback is resent |
| Check error | Display correction guidance when email format is invalid |
| Test permission | Deny counter staff access to orders outside granted scope |

A good name does not have to follow a single rigid grammatical template. What matters is consistency, meaning, and lack of ambiguity.

### 3.2. Names Describe Purpose, Not Actual Outcomes

Do not name a test:
- "Test pass".
- "Payment bug".
- "Seat hold fixed".
- "Build 2.8.1 test".
- "An's test".

These describe outcomes, statuses, versions, or executors. They can change from run to run. Names should describe the behavior under test, e.g., "Do not create a second transaction when resending the same payment request."

### 3.3. Names Should Be Stable Over Time

If minor wording tweaks or test status changes force frequent renaming, searching and reporting become harder. Only rename when the case's meaning or scope genuinely changes, and log the change per test management procedure.

Avoid embedding in the name:
- Run date.
- Executor.
- Build/version.
- Pass/fail status.
- Current defect severity.
- Temporary environment.
- Sequence numbers that shift when reordered.

This information belongs in separate metadata fields.

## 4. Designing Unique IDs for Test Cases

A **test case ID** is the identifier used to reference a test case throughout its lifecycle.

A good ID typically has these properties:

1. **Unique:** does not collide with other cases within the defined scope.
2. **Stable:** does not change just because name, priority, owner, or position in a suite changes.
3. **Concise:** convenient for tickets, logs, reports, and communication.
4. **Referenceable:** tools, documents, and humans can use the exact same ID.
5. **Non-reusable:** retired IDs are never reassigned to new cases.
6. **Governed scope:** clear which system/module or repository owns the ID.

### 4.1. Example ID Convention

A team might choose the format:

~~~text
TC-[DOMAIN]-[NUMBER]
~~~

Examples:
- TC-HOLD-014
- TC-PAY-021
- TC-AUTH-008
- TC-REPORT-006

Where:
- TC represents test case.
- HOLD/PAY/AUTH/REPORT is the business domain or functional group code.
- NUMBER is a unique number within the defined namespace.

This is only an illustrative convention. A project may use UUIDs, tool-generated IDs, or another structured code. What matters is that the rule is agreed upon and prevents collisions.

### 4.2. Semantic IDs or Pure IDs?

| Approach | Advantage | Risk |
|---|---|---|
| Domain-prefixed ID, e.g., TC-HOLD-014 | Easy to recognize functional group visually. | If modules are renamed or restructured, prefixes may become outdated. |
| Sequential ID, e.g., TC-00142 | Simple, stable, less dependent on taxonomy. | Cannot infer purpose without looking up metadata. |
| UUID or system-generated ID | Globally unique across wide scope, integration-friendly. | Hard to read and communicate manually. |

They can be combined: a stable system-assigned ID and a short display code. If using domain prefixes, treat them as an initial identification namespace, not a complete description of current structure.

### 4.3. Do Not Embed Volatile Metadata in IDs

Avoid creating IDs like:
- TC-HIGH-OPEN-HOLD-014.
- TC-QA-AN-2026-12-14-01.
- TC-BUILD-281-PASS-014.

Priority, status, owner, run date, and build can change. If they are inside the ID, every update breaks old links or forces an ID change.

Use separate fields:
- Priority: High.
- Status: Active.
- Owner: QA team.
- Build: 2.8.1.
- Execution date: time of run.
- Environment: staging.

### 4.4. Uniqueness Scope and Non-Reuse

Before issuing IDs, the team must define the namespace:
- Unique within one project?
- Unique within a module?
- Unique across the entire organization?
- Integrated with test/issue management tools?

If a test is deleted or retired, keep the historical record and mark its status as retired/deprecated per process. Never reuse that ID for a different case, because old defects, reports, or audits could mistakenly point to the new content.

## 5. Distinguishing Name, ID, and Metadata Fields

A test case can have a clear name and stable ID, yet still require metadata for filtering, management, and execution.

| Field | Purpose | Example |
|---|---|---|
| Test case ID | Unique, stable reference. | TC-HOLD-014 |
| Name | Describes behavior under test. | Reject holding a seat already held validly by another customer |
| Objective | Why the test is needed. | Verify uniqueness of seat holds. |
| Requirement links | Requirements/criteria verified. | REQ-HOLD-02, AC-HOLD-02 |
| Risk links | Related failure/risk. | RISK-BOOK-03 |
| Level/type | Test level and type. | Integration, functional, concurrency |
| Priority | Ordering by context. | High |
| Preconditions | Required state before running. | A12 is HELD and not expired. |
| Test data | Input data/fixture. | H1, H2, show-2026-12-20, seat A12 |
| Steps/procedure | Actions or requests to execute. | Send seat hold request from H2. |
| Expected result | Results to observe. | H2 is rejected; H1's hold remains valid. |
| Environment | Execution conditions. | Staging, test database, API version. |
| Automation reference | Related script/job if any. | pipeline suite or repository path |
| Owner | Maintaining person/team. | Booking QA |
| Status | Test case lifecycle. | Draft, Active, Deprecated, Retired |
| Version/change history | History of content edits. | Updated after CR-HOLD-08 |

Not every tool has all fields. If the tool is limited, metadata can be stored in links or controlled documents, as long as traceability is preserved.

## 6. Distinguishing Test Case ID and Execution ID

This is a common point of confusion in reporting.

- **Test case ID:** identifies the test definition, e.g., TC-HOLD-014.
- **Execution ID / Test run ID:** identifies one execution, e.g., RUN-2026-1214-037.
- **Build ID:** the product version tested, e.g., build 2.8.1+abc123.
- **Environment ID:** the environment/configuration used, e.g., staging-eu or staging-vn.
- **Defect ID:** the logged issue, e.g., BUG-4821.

One test case can have multiple executions:

| Test case | Execution | Build | Environment | Result |
|---|---|---|---|---|
| TC-HOLD-014 | RUN-037 | 2.8.0 | Staging | Fail |
| TC-HOLD-014 | RUN-052 | 2.8.1 | Staging | Pass |
| TC-HOLD-014 | RUN-061 | 2.8.1 | Pre-production | Pass |

If the team only stores a single "Pass" status on the test case and overwrites old results, failure history and retest evidence are lost. Keep the test definition separate from each execution.

## 7. Content Structure of a Traceable Test Case

A test case should contain enough information for others to understand its purpose, prepare the right conditions, and evaluate results consistently.

### 7.1. Key Sections

1. **Identity:** ID, name, objective, and status.
2. **Traceability:** related requirements, acceptance criteria, risks, or changes.
3. **Scope:** test level, type, component/system, and exclusions.
4. **Preconditions:** system state, accounts, permissions, and dependencies.
5. **Data:** inputs, fixtures, boundary values, and data needing reset.
6. **Procedure:** execution steps or requests.
7. **Expected result:** step-by-step results or final outcome.
8. **Oracle/evidence:** comparison basis and evidence collection method.
9. **Execution context:** build, environment, config, and execution ID.
10. **Maintenance:** owner, version, review date, and change history.

### 7.2. Test Case Template

~~~yaml
testCaseId: TC-HOLD-014
name: Reject holding a seat already held validly by another customer
objective: Verify one seat cannot have two active holds
traceability:
  requirements:
    - REQ-HOLD-02
  acceptanceCriteria:
    - AC-HOLD-02
  risks:
    - RISK-BOOK-03
scope:
  level: integration
  type:
    - functional
    - concurrency
preconditions:
  - Seat A12 is held by H1 and has not expired
data:
  seat: A12
  firstCustomer: H1
  secondCustomer: H2
steps:
  - H2 sends a request to hold seat A12
expected:
  - H2 does not receive a successful hold
  - H1's hold remains valid
  - No two valid holds exist for A12
oracle:
  - Booking API contract
  - Uniqueness rule in hold data
status: Active
owner: Booking QA
~~~

This is an illustrative template, not a mandatory schema for every tool. Real content must use consistent encoding/language and be able to link to source documents.

### 7.3. Expected Results Must Be Specific

Avoid:
- "System works properly."
- "Displays error."
- "No duplicates."
- "Result as expected."

Instead specify:
- Response/status/error code per contract.
- Record states before and after.
- Invariants to maintain.
- Allowed or forbidden side effects.
- User data or messages to observe.

For example, "H2 is rejected" is insufficient if the system still creates a second hold record. When the risk relates to uniqueness, the expected result must verify both the response and the final state.

## 8. What Is Traceability and Why Does It Need to Be Bidirectional?

**Traceability** is the ability to link an artifact to its origin, objectives, dependent artifacts, and related evidence.

In testing, two directions are typically needed:

- **Forward traceability:** from requirements/risks to test cases, suites, and executions to know whether requirements have evidence.
- **Backward traceability:** from test cases/findings/results back to requirements, risks, or objectives to know whether a test is grounded and still needed.

~~~mermaid
flowchart LR
    R["Requirement / Acceptance Criteria"] --> C["Test Condition / Scenario"]
    K["Risk"] --> C
    C --> T["Test Case ID"]
    T --> S["Test Suite"]
    T --> X["Execution / Run"]
    X --> E["Evidence / Result"]
    X --> D["Defect"]
    D --> T
    CH["Change Request"] --> R
    CH --> T
~~~

One requirement can link to multiple test cases; one test case can also verify multiple requirements or risks. This is a many-to-many relationship, not always one-to-one.

### 8.1. Forward Traceability

For example:
- REQ-HOLD-02 has tests TC-HOLD-014, TC-HOLD-015, and TC-HOLD-019.
- TC-HOLD-014 is in suite ST-HOLD-REGRESSION.
- Executions RUN-037 and RUN-052 record results across two builds.
- RUN-037 links to BUG-4821.

Managers can determine whether a requirement has been tested, which tests have not run, and which failures are currently impacting it.

### 8.2. Backward Traceability

From TC-HOLD-014, the reader needs to know:
- Why does the test exist?
- Which requirement/acceptance criteria need evidence?
- Which risk is mitigated?
- Which rule/contract does the oracle come from?
- Is the test still valid after a change?

If no test basis can be found, the test may be outdated, duplicated, or testing an unapproved assumption.

## 9. Requirement–Risk–Test Traceability Matrix

A matrix is a common presentation format; test management systems can store equivalent links as graphs or data relations.

For example:

| Requirement / AC | Risk | Test case | Level/type | Suite | Evidence Status |
|---|---|---|---|---|---|
| REQ-HOLD-01: hold seat for duration | Seat held too long | TC-HOLD-010, TC-HOLD-011 | Unit, integration | ST-HOLD-CORE | TC-HOLD-010 pass; TC-HOLD-011 not run |
| REQ-HOLD-02: no duplicate holds | Double-selling seat | TC-HOLD-014, TC-HOLD-015 | Integration, system | ST-HOLD-REGRESSION | One fail, one pass |
| REQ-PAY-03: retry does not double-charge | Charged twice | TC-PAY-021, TC-PAY-022 | Integration, system | ST-PAY-CRITICAL | TC-PAY-022 blocked |
| REQ-AUTH-04: only order owner can view | Data leak | TC-AUTH-008 | API/system security | ST-AUTH | Pass on recorded build |
| REQ-UX-05: clear hold status | Customer thinks ticket is bought | TC-UX-003 | Acceptance/usability | ST-USER-JOURNEY | Finding needs re-evaluation |

This matrix shows:
- Some requirements have tests but lack sufficient results.
- Some risks may involve multiple tests.
- One test can belong to multiple suites by purpose.
- Status must tie to a specific execution, not just the test case definition.

## 10. Tracing from Test Case to Defect and Evidence

When a test fails, the defect must reference the exact execution and test case.

For example:
- Test case: TC-HOLD-014.
- Execution: RUN-2026-1214-037.
- Build: 2.8.0+abc123.
- Environment: staging.
- Result: Fail.
- Defect: BUG-4821.
- Evidence: two request IDs, timestamps, responses, and DB state.
- Requirement: REQ-HOLD-02.
- Risk: RISK-BOOK-03.

When the defect is fixed:
- Keep the same test case ID if the test objective and content remain the same case.
- Create a new execution for confirmation/retest.
- Record the new build and link the fixed defect.
- Run regression across the impacted area.
- Do not overwrite the original failed run.

### 10.1. A Failing Test Is Not Always a Product Defect

Triage is needed:
- Is the test case accurate and up to date?
- Are the build/environment/data correct?
- Is the expected result grounded?
- Could the failure be caused by a dependency or environment?
- Is it reproducible?
- Does it violate an actual requirement/risk?

If the test is wrong, fix the test under control and record the reason. If the product is wrong, log a defect. If the environment blocks it, mark it blocked. Traceability prevents misattributing issues to the wrong target.

## 11. Organizing Test Suites Without Losing Test Case IDs

A **test suite** is a group of test cases organized by purpose, scope, level, type, or run.

For example:
- ST-HOLD-CORE: core tests for seat holds.
- ST-PAY-REGRESSION: regression for payments.
- ST-SECURITY-API: API access control checks.
- ST-RELEASE-SMOKE: pre/post-deploy smoke tests.
- ST-USER-ACCEPTANCE: user acceptance scenarios.

One test case can belong to multiple suites. Do not duplicate a test case just to include it in another suite; use suite links/membership.

### 11.1. Suite IDs and Test Case IDs Are Different

For example:
- Suite: ST-HOLD-REGRESSION.
- Test case: TC-HOLD-014.
- Execution: RUN-052.

Suites can be restructured, renamed, or have members added/removed. Test case IDs should remain stable if the test definition has not fundamentally changed.

### 11.2. Suites Should Describe Purpose and Selection Rules

Each suite should state:
- Purpose.
- Scope and exclusions.
- Entry/exit criteria.
- Members or member query criteria.
- Order/dependencies if any.
- Required environment and data.
- Owner and review frequency.

Avoid generically named suites like "All tests" without clear definitions of contents and update schedules.

## 12. Identifying Parameterized Tests and Data Variants

One test case can use multiple datasets. You need to decide when datasets are variants of the same case and when they represent different test objectives.

### 12.1. One Definition, Multiple Data Rows

Example testing ticket limit from 1 to 6:

| Case ID | Data set | Input | Expected |
|---|---|---:|---|
| TC-QTY-006 | D01 | 1 | Accept |
| TC-QTY-006 | D02 | 6 | Accept |
| TC-QTY-006 | D03 | 0 | Reject |
| TC-QTY-006 | D04 | 7 | Reject |

If data rows verify the same rule and test structure, a parameterized test case with distinct data row IDs can be used. Each execution must store both the case ID and the data row ID.

### 12.2. When to Split Test Cases?

Split into separate IDs when:
- Objectives/requirements differ.
- Preconditions and oracles differ significantly.
- Execution procedures differ.
- Risk levels or ownership differ.
- Independent pass/fail reporting is needed for release decisions.
- One variant needs separate maintenance or scheduling.

Do not split just because an input value differs if the variants share the same objective and structure; equally, do not lump distinct behaviors into one case where outcomes cannot be clearly evaluated.

## 13. Naming and IDs by Level, Type, and Business Domain

IDs can reflect functional domains for easier searching. Level and type should be stored as metadata or tags if they can change depending on how tests are organized.

For example, a test case might:
- Initially be run manually at the integration level.
- Later be automated via API.
- Be placed into regression and release gate suites.

If the ID embeds "MANUAL-INTEGRATION", automating it will render the ID inaccurate. Therefore, prefer stable IDs; metadata describes the current execution method.

### 13.1. Consistent Naming Rules

A practical convention can:
- Use specific nouns/actions.
- State the distinguishing condition.
- State the result to verify if it reduces ambiguity.
- Use consistent terminology for business states.
- Avoid uncommon abbreviations.
- Avoid containing personal info, secrets, or real data.
- Keep names concise enough to read on dashboards.

For example:
- "Reject holding an already sold seat."
- "Release seat after hold expires."
- "Do not create a second transaction when callback is sent repeatedly."
- "Only order owner can view ticket details."
- "Clearly notify pending confirmation payment status."

## 14. Managing Test Case Lifecycle and Changes

Test cases are also assets requiring maintenance. When the product and requirements change, test content may need updating, replacement, or retirement.

### 14.1. Suggested Lifecycle Statuses

| Status | Meaning |
|---|---|
| Draft | Being authored, not yet approved for official use. |
| Review | Undergoing review of content, oracle, and traceability. |
| Active | Approved for execution. |
| Deprecated | Discouraged from use; may be kept during transition. |
| Retired | No longer in active run scope; history is preserved. |
| Blocked | Cannot execute due to specific conditions; this is usually an execution status rather than a test definition status. |

Distinguish test definition status from individual run status. A test case can be Active while its latest execution is Blocked.

### 14.2. When to Keep an ID vs. Create a New ID?

**Keep the ID** when:
- Fixing wording while the test objective remains unchanged.
- Updating data or steps to fit a new implementation.
- Adding evidence or metadata.
- Changing execution method while verifying the same behavior and oracle.

**Consider creating a new ID** when:
- The test objective changes significantly.
- New requirements/oracles turn the test into a different case.
- Splitting an overly large test into independently reportable cases.
- Merging duplicate cases per process while preserving links and history.

Do not delete traces of old IDs. If replaced, record `superseded-by` or `merged-into` relationships per tool capability.

### 14.3. Versioning and Change History

Each significant change should record:
- Who changed it and when.
- Reason/change ID.
- Before/after content or change description.
- Affected requirements/risks/test suites.
- Tests requiring re-execution.
- Reviewer/approver if required by process.

A test case run on an older build must retain its corresponding content or version so past results remain understandable.

## 15. Traceability When Automating Tests

When a test case is automated, link:
- Test case ID.
- Automation script/test method ID or path.
- Pipeline/job/suite.
- Data fixture or parameter set.
- Build, commit, and environment.
- Execution ID and result.
- Resulting defects.

Do not equate the test function name in code with the test case ID if the mapping is unmanaged. Refactoring or renaming methods can break links in reports.

### 15.1. Mapping Example

| Test case ID | Automation reference | Suite/job |
|---|---|---|
| TC-HOLD-014 | booking/hold/concurrency.spec | booking-integration |
| TC-PAY-021 | payment/idempotency.spec | payment-regression |
| TC-AUTH-008 | auth/order-access.spec | api-security |

If a script is deleted or renamed, update the mapping and verify whether the test case can still be executed by another method if needed.

### 15.2. When Do Manual and Automated Share an ID?

If manual and automated tests verify the exact same objective, conditions, and oracle, they can reference the same test case ID while distinguishing the execution method. If the two execution methods check different scopes or oracles, split the test case or clearly document the variants.

Do not create a new ID merely because a test transitions from manual to automation if the verification content has not fundamentally changed.

## 16. Measuring Coverage from Traceability

Coverage is a useful metric if its definition and denominator are clear. Multiple types can be measured:

- Requirement coverage.
- Acceptance criteria coverage.
- Risk coverage.
- Test design coverage.
- Test execution coverage.
- Automation coverage.
- Defect-to-test traceability.

### 16.1. Formula Example

A definition that can be used:

$$
\text{Requirement trace coverage} =
\frac{\text{Number of in-scope requirements with at least one linked test case}}{\text{Total in-scope requirements}} \times 100\%
$$

For example, if there are 20 in-scope requirements and 18 have at least one linked test case, requirement trace coverage is 90%.

This figure does **not** mean 90% of requirements have been executed or passed. Reports should separate:
- Having designed tests.
- Having executed tests.
- Having passing tests.
- Having defects/findings.
- Having untested risks.

### 16.2. Risk-Based Coverage

One risk may require multiple test cases and multiple types of evidence. For example, the risk of double-selling a seat may require:
- State unit tests.
- Concurrency integration tests.
- Two-customer journey system tests.
- Final data checks.
- Operational monitoring for anomalies.

A link to a single test case does not prove the risk is controlled. Evidence quality and status must be evaluated.

### 16.3. Avoid Gaming Metrics

Do not:
- Inflate test counts by fragmenting cases without increasing evidence value.
- Remove requirements from the denominator to boost coverage.
- Link one generic test to many requirements without matching expected results.
- Count blocked/not run as executed pass.
- Treat automation coverage as requirement coverage.

Every report must state scope, definitions, statuses, and limitations.

## 17. Tools and ID Governance Rules

Test management tools can support:
- Automatic ID issuance.
- Searching by ID, name, tag, and requirement.
- Linking tests to issues/requirements/defects.
- Saving revision history.
- Organizing suites and executions.
- Exporting traceability/coverage reports.
- Syncing with automation pipelines.

Whether using a spreadsheet, test management platform, or issue tracker, the team needs unified rules.

### 17.1. Minimum Governance Rules

- One authoritative source for issuing IDs.
- No duplicates and no reuse of retired IDs.
- Names and metadata follow conventions.
- Every Active test has an owner or maintaining team.
- Requirement/risk links are reviewed.
- Test changes have history.
- Executions record build, environment, data, and result.
- Defects link to the execution/test case.
- Obsolete tests are deprecated/retired with a reason.

### 17.2. Reviewing Test Case Quality

Before marking Active, a reviewer can ask:
- Is the ID unique?
- Does the name accurately state the objective?
- Does the test have a test basis and risk links?
- Are preconditions/data sufficient and reproducible?
- Can the steps be executed consistently?
- Does the expected result have a specific oracle?
- Does the scope overlap with other tests?
- Can the test run independently, or are dependencies needed?
- Are evidence storage and failure handling clear?

## 18. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Using names like "Test 01", "Test login" | Cannot distinguish objectives and conditions. | Name after the behavior and conditions to verify. |
| Using IDs that change with priority/status/build | Old links break when metadata changes. | Keep IDs stable; store metadata separately. |
| Reusing deleted IDs | Defect/report history points to the wrong new case. | Keep old IDs in retired status. |
| Confusing test case ID with execution ID | Overwrites run history and loses evidence. | Separate test definitions from individual runs. |
| One test case bundles too many objectives | Unclear failure cause, hard to assess coverage. | Split by independent objectives/oracles. |
| Creating duplicate tests just to put in another suite | Maintaining multiple copies, results diverge. | Use suite membership/links. |
| Not linking tests to requirements/risks | Unknown what the test exists to prove. | Maintain bidirectional traceability. |
| Linking requirements only, not recording executions | Tests exist on paper without run evidence. | Link runs, builds, environments, and results. |
| Editing tests without saving version/history | Cannot explain historical results. | Record change history and keep snapshots/versions. |
| Attaching every warning/defect to the nearest test | Loss of investigative capability and accurate reporting. | Link defects to the execution that actually detected them. |

## 19. Practice Exercise

### Scenario

A team is building login and ticket booking features. The current list has:
- Test 1: Login.
- Test 2: Login error.
- Test 3: Book ticket.
- Test 4: Payment.
- Test 5: Hold seat.

There are no ID conventions, no requirement links, and run builds are not saved. A defect "customer can view another person's order" is discovered, but it is unclear which test was run.

**Tasks:**

1. Propose an ID rule and naming convention for the five existing tests.
2. Add requirement/risk links for at least three tests.
3. Distinguish test case ID, suite ID, execution ID, and defect ID.
4. Design a complete test case record for preventing unauthorized order access.
5. Describe how to trace from the defect back to the test and requirement.
6. State how to preserve history when the test is automated or changed.

### Suggested Solution

Example convention:
- TC-AUTH-001 — Log in with valid credentials.
- TC-AUTH-002 — Reject login when password is invalid.
- TC-BOOK-001 — Create booking order with available seat.
- TC-PAY-001 — Confirm order after successful payment.
- TC-HOLD-001 — Hold available seat within defined duration.

Test for preventing unauthorized order access:
- ID: TC-AUTH-008.
- Requirement: REQ-AUTH-04 — only order owner or authorized role views details.
- Risk: RISK-SEC-02 — order/ticket data leak.
- Preconditions: H1 has an order; H2 is validly logged in but does not own the order.
- Steps: H2 calls API to read H1's order.
- Expected: API rejects per contract; returns no sensitive data; no unauthorized side effects; access event logged per policy.
- Oracle: access-control policy, API contract, and audit requirements.

Trace:
REQ-AUTH-04 → TC-AUTH-008 → suite ST-AUTH-REGRESSION → execution RUN-2026-1214-008 → defect BUG-4821 → build/environment/evidence. When fixed, create a new execution and preserve old results.

If transitioning to automation without changing objective/oracle, keep TC-AUTH-008 and add an automation reference. If the verification objective changes, create a new ID and link `superseded-by`.

## 20. Naming, ID, and Traceability Checklist

### Identifiers and Names
- [ ] Is the ID unique within the agreed namespace?
- [ ] Is the ID stable and free of status, owner, date, or build?
- [ ] Are retired IDs never reused?
- [ ] Does the name describe behavior/conditions rather than outcome or executor?
- [ ] Are terminology and phrasing consistent?

### Test Case Content
- [ ] Are objective and test basis clear?
- [ ] Are requirement/acceptance criteria and risk links present?
- [ ] Are preconditions, data, steps, and expected results specific enough?
- [ ] Are oracle and evidence collection method defined?
- [ ] Are level/type/priority/owner stored as appropriate metadata?

### Traceability and Execution
- [ ] Is there both forward and backward traceability?
- [ ] Are suite ID, test case ID, and execution ID separated?
- [ ] Do executions record build, environment, data, and result?
- [ ] Do defects link to the exact execution and test case?
- [ ] Do test changes have history/versions?
- [ ] Does coverage have a clear definition and denominator?

### Maintenance
- [ ] Are duplicate tests identified?
- [ ] Are obsolete tests deprecated/retired with reasons?
- [ ] Are automation references updated when scripts change?
- [ ] Are owner and review cadence defined?

## 21. Key Takeaways

**Names help humans understand test cases; IDs provide unique, stable references; traceability explains what a test case proves and where the evidence lives.** Never conflate test cases with executions, suites, or defects. Keep IDs stable, name after behaviors, store metadata separately, and connect requirements/risks to tests, executions, builds, evidence, and defects.

Traceability is valuable when maintained bidirectionally and updated alongside changes. A designed but unrun test is not passing evidence; a passing test does not prove every related requirement has been tested; a unique ID without a test basis still fails to explain the case's value.

Before placing a case into an official suite, ask: **"Can someone else understand what this case tests, locate it by ID, know which requirement/risk needs evidence, and identify which run proves the result?"**
