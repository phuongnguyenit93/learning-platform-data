# Test Procedures, Scenarios, and Test Suites

A test case describes what needs to be checked, yet to execute consistently across a team, testers also need to know what to prepare, what sequence to follow, where to observe results, and how to organize cases into groups. A test scenario helps describe a situation or objective at a business level; a test procedure guides how to execute; a test suite gathers cases with a shared relationship or purpose. When these components are properly distinguished and connected, the team can test repeatably, divide work, automate, and report scope clearly.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing error, defect, and failure to verification, validation, testing levels, and testing types. Learners practice designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage. This lesson focuses on how to describe scenarios, build execution procedures, and organize test cases into manageable, reusable, and maintainable suites.

After this lesson, learners can:

- Distinguish test scenario, test condition, test case, test procedure, test script, and test suite.
- Select an appropriate level of detail when describing situations, test cases, and execution steps.
- Write test procedures with clear preconditions, data, execution steps, expected results, and exit conditions.
- Organize test suites by objective, level, test type, risk, or scope of change.
- Manage dependencies, execution order, data setup, and cleanup so cases are independent and reproducible.
- Select cases for smoke tests, regression suites, and change-impact test runs.
- Combine manual testing, automation, parameterized data, and test scripts appropriately.
- Maintain testware, trace requirements, record results, and improve test suite quality.

## 1. From Requirements to Execution Approach

A requirement typically describes a capability or rule the product must satisfy. Testers analyze requirements to identify conditions requiring verification, then design test cases and prepare execution methods. These artifacts connect to each other without replacing one another.

For example, the requirement "an eligible student can enroll in a course with available seats" can be elaborated into:

1. **Test scenario:** student enrolls successfully when eligible and the course has seats.
2. **Test condition:** active account, prerequisites completed, course open and has capacity.
3. **Test case:** student A has prerequisites; course K has one seat left; send enrollment request; expect one confirmed enrollment and seat count decreases by one.
4. **Test procedure:** instructions to create data, log in as A, open course K, send request, check response, and verify data state.
5. **Test script:** code or command sequence executed by a tool to carry out the procedure or part of it.
6. **Test suite:** collection of enrollment-related test cases, such as success, missing prerequisites, full capacity, retry, and race for the last seat.

This chain bridges needs to evidence. One scenario can yield multiple cases; one case can be executed via a manual procedure or automated script; multiple cases can be grouped into one or more suites depending on the objective.

## 2. Distinguishing Key Concepts

Terminology may be defined slightly differently across standards, tools, or organizations. Therefore, teams should agree on usage within the project. The following table gives a practical distinction.

| Component | Purpose | Level of Detail | Example |
| --- | --- | --- | --- |
| **Test scenario** | Describes a situation, flow, or objective to evaluate. | Usually high-level, focused on behavior or goal. | Student enrolls in a course with available seats. |
| **Test condition** | A verifiable aspect of the test basis. | Can be a rule, state, condition, or risk. | System rejects when student has not completed prerequisites. |
| **Test case** | Defines inputs, preconditions, main actions or steps, and expected results. | Specific enough to determine what is tested and the basis for Pass/Fail. | For student A lacking prerequisites, send request and expect rejection, no seat held. |
| **Test procedure** | Describes execution sequence for one or more cases, including setup, run steps, and cleanup. | Operational detail, executable by human or tool. | Create account, configure course, log in, send request, inspect data, and reset. |
| **Test script** | Instructions or code executing test operations. | Can be an automated script or recorded manual action sequence. | API test code creating course, sending request, and asserting response. |
| **Test suite** | Collection of test cases managed or executed together for a purpose. | Group level, with scope, selection criteria, and run method. | Regression suite for course enrollment feature. |

### 2.1. A Scenario Is Not Always a Single Test Case

A scenario typically describes a flow or situation at a general level. To verify thoroughly, a scenario may require multiple cases with different data and outcomes.

For example, the scenario "student enrolls in course" may include:

- Successful enrollment when eligible and seats exist.
- Rejected when prerequisites are unmet.
- Rejected when course enrollment is closed.
- Rejected when seats are full.
- Resending the same request without creating duplicate records.
- Two students competing for the last seat.

With only one success test case, the team has not verified all conditions and exceptions of the scenario. Scenarios guide scope; test cases concretize the cases requiring verification.

### 2.2. A Test Case Need Not Contain Full Operational Instructions

A test case can describe data, preconditions, and expected results without repeating lengthy environment creation guides. A test procedure can reference shared steps, fixtures, or data preparation instructions.

For instance, many cases need an active student account. Rather than rewriting the full account-creation process in every case, the team can use fixture `active_student` and document how the fixture is created, checked, and cleaned up in a shared procedure.

Separating what to check from operational execution instructions keeps test cases readable and procedures reusable. However, all dependencies must be explicitly linked so runners do not have to guess.

### 2.3. Test Procedure and Test Script

A procedure is how execution work is organized. A test script is an executable representation or action instruction. A procedure may involve multiple scripts, manual operations, and verification steps; one script may support one step within a procedure.

For example, an enrollment verification procedure may require:

1. Run data-creation script.
2. Log in with test account.
3. Send enrollment request via API test script.
4. Query state via admin tool or automated assertions.
5. Store results and clean up data.

Thus, a procedure should not be equated with a single code file.

## 3. Identifying Test Scenarios from Requirements

Good scenarios start from a clear test basis. The test basis may be requirements, user stories, acceptance criteria, business rules, designs, API contracts, state models, or identified risks.

### 3.1. Finding Key Behaviors and Conditions

When reading requirements, ask:

- Who is the actor and what goal do they want to achieve?
- What conditions must hold before acting?
- What action or event triggers processing?
- What outcomes must be observable?
- What conditions cause the system to reject or branch differently?
- Are there numeric, timing, permission, or state boundaries?
- Which dependent components or systems might affect it?
- What severe consequences occur if behavior is wrong?

From the answers, identify test conditions. A large requirement can have many test conditions, and one condition can be verified by multiple cases.

### 3.2. Include Success, Failure, and Boundary Cases

Do not write only happy-path scenarios. Depending on risk, consider:

- Normal and common cases.
- Invalid or missing conditions.
- Boundary values just before, right at, and just after limits.
- States before and after operations.
- Repeated operations, retries, and cancellations.
- Permissions of different actors.
- Integration failures, timeouts, or unavailable dependencies.
- Concurrency and resource contention.
- Large, empty, Unicode, or special-value data.

Not every scenario needs every category. Select based on requirements and risk level, and record reasons when excluding significant situations.

### 3.3. Writing Scenarios at an Appropriate Level

A scenario can be written in short sentences or Given–When–Then format. For example:

```gherkin
Feature: Course enrollment

Scenario: Eligible student enrolls in a course with available seats
  Given the student account is active
    And the student has completed prerequisite modules
    And the course is open for enrollment and has seats
  When the student submits an enrollment request
  Then the system confirms one enrollment
    And remaining seats decrease by exactly one
```

The scenario states the objective and conditions at a shared-understanding level. Concrete test cases can add account IDs, course IDs, initial seat counts, prerequisite data, API call steps, and record verification methods.

### 3.4. Naming Scenarios Meaningfully

Names should express the behavior and distinguishing conditions. For example:

- `Successful enrollment when eligible and seats remain`.
- `Reject enrollment when course is out of seats`.
- `Do not create duplicate enrollment when resending same request`.
- `Only one student receives the last seat under two concurrent requests`.

Avoid generic names like `Test enrollment 1`, `Case 02`, or `Test feature`. IDs can be short and stable, while titles should let readers grasp the objective without opening details.

## 4. Designing a Clear Test Case

A test case must provide enough information for others to identify test conditions and expected results. Structure may vary by tool, though core components usually include:

| Field | Content to Record |
| --- | --- |
| ID | Unique and stable identifier. |
| Name/objective | Behavior or condition under test. |
| References | Related requirements, acceptance criteria, rules, defects, or risks. |
| Priority/risk | Level of importance and rationale. |
| Preconditions | State required before execution. |
| Data | Input values and related data. |
| Steps or actions | Operations to perform. |
| Expected result | Observable outcome for each key check point. |
| Environment | Version, configuration, or platform required if any. |
| Postconditions/cleanup | State to restore or impacts to handle. |
| Classification tags | Level, type, component, platform, or suite group. |

### 4.1. Writing Verifiable Expected Results

Expected results must not merely state "works right", "displays well", or "no errors". Describe what is observable:

| Weak Writing | Clearer Writing |
| --- | --- |
| Enrollment succeeds. | Response shows `CONFIRMED` status; exactly one record exists for student/course pair; seat count decreases by one. |
| System shows error. | Request rejected per agreed error code; no confirmed enrollment created and seat count unchanged. |
| Page loads fast. | API response p95 under approved load profile and environment does not exceed defined threshold. |
| Others cannot view data. | Unauthorized account receives denial response and cannot read protected data fields via API. |

Expected results must rely on test oracles such as approved requirements, business rules, API contracts, data invariants, or quality thresholds. If the oracle is unclear, log an open question instead of inventing an outcome.

### 4.2. A Test Case Should Have Appropriate Scope

If one test case checks too many independent behaviors, upon Fail it is hard to isolate the root cause and hard to reuse. If split too finely, the team may create duplicate cases and excessive management overhead.

A practical rule is that each case should have one primary objective and one clear conclusion. Multiple assertions supporting the same invariant can coexist, such as response, record, and seat count after enrollment. Yet if a case simultaneously tests enrollment, cancellation, refund, and email sending, consider splitting into separate cases or an end-to-end scenario with explicit checkpoints.

### 4.3. Using Parameterization When Cases Differ Only in Data

When multiple cases share the same steps and differ in input values, a data table or `Scenario Outline` can be used.

```gherkin
Scenario Outline: Reject enrollment when conditions are unmet
  Given student has prerequisite status "<prerequisite_status>"
    And course is open for enrollment and has seats
  When student submits enrollment request
  Then system returns result "<result>"

Examples:
  | prerequisite_status | result   |
  | NOT_COMPLETED       | REJECTED |
  | IN_PROGRESS         | REJECTED |
  | COMPLETED           | ACCEPTED |
```

This example is valid only if business policy defines these exact statuses. Parameterization reduces duplication, though each data row still needs clear meaning and confirmed expected outcomes.

## 5. Writing Test Procedures

A test procedure describes how to prepare, execute, observe, and conclude an activity. Good procedures enable consistent execution across people, reduce reliance on memory, and support automation.

### 5.1. Components of a Procedure

A procedure may include:

1. **Purpose and scope:** which case or group of cases is executed, and why.
2. **Roles and permissions:** who executes, which accounts are needed.
3. **Environment:** build, URL/endpoint, device, config, and dependent services.
4. **Preconditions:** system state prior to running.
5. **Data preparation:** how to create, verify, and identify data.
6. **Execution steps:** ordered actions, including checkpoints.
7. **Expected results:** outcomes at each checkpoint and final outcome.
8. **Deviation handling:** how to save evidence, stop, or continue on failure.
9. **Postconditions and cleanup:** how to restore data, close sessions, and release resources.
10. **Links:** test cases, test scripts, defects, and related documents.

Not every procedure needs many pages. A unit test procedure can be very brief; a multi-system integration test procedure may need detailed config, recovery steps, and error-handling guides.

### 5.2. Writing Clear Execution Steps

Each step should:

- Use concrete verbs such as create, log in, send, select, query, verify.
- State the target object and data to use.
- Specify where to act when multiple interfaces or tools exist.
- Include expected results at critical checkpoints.
- Avoid subjective words like "quickly", "normally", "properly".
- Avoid packing multiple independently failable operations into one long step.

Weak step example: "Create course and enroll student."

Clearer example:

1. Create course K with max capacity 1 and open enrollment status.
2. Create active student A and record completion of K's prerequisites.
3. Verify A has no enrollment record for K yet.
4. Log in as A and send enrollment request for K.
5. Verify response has status `CONFIRMED`.
6. Query data and verify exactly one enrollment record exists for A/K.
7. Verify remaining seats equal 0.

### 5.3. Designing Cleanup Steps

Tests can create data, send notifications, hold spots, or mutate state. Without proper cleanup, subsequent tests may fail due to prior side effects.

Procedures must state:

- Which data is deleted, reverted, or marked expired.
- Whether temporary accounts or tokens need revoking.
- Whether queues, caches, or temp files need resetting.
- Whether data must be retained on Fail for investigation.
- Whether cleanup is safe if the test halts midway.

Do not clean up immediately when a failure occurs if doing so destroys evidence. Save state, logs, and snapshots first, then run cleanup steps.

### 5.4. Procedures for Humans vs. Tools

Manual procedures need easy-to-follow instructions, checkpoints, and observable outcomes. Automated procedures need definitions for fixtures, configurations, timeouts, assertions, cleanup, and error reporting.

You do not always need to maintain two completely separate descriptions. One test case can serve as the shared source of objective and outcomes; manual procedure and automated script are two execution implementations linked to the same test case.

## 6. Organizing Test Suites

A test suite is a collection of test cases grouped by a shared objective, scope, or execution method. Suites help testers pick the right cases for an activity, assign work, automate runs, and report.

Example suites in an enrollment platform:

- `ENROLLMENT_SMOKE`: quick checks on core flows after deployment.
- `ENROLLMENT_FUNCTIONAL`: checks enrollment rules, prerequisites, capacity, and cancellation.
- `ENROLLMENT_REGRESSION`: protects previously working behaviors against changes.
- `ENROLLMENT_SECURITY`: checks authentication, authorization, and data protection.
- `ENROLLMENT_PERFORMANCE`: checks latency and throughput under load profiles.
- `ENROLLMENT_ACCEPTANCE`: business scenarios for acceptance testers.

One case can belong to multiple suites. For example, `TC-ENR-VALID-001` can reside in both the functional suite and smoke suite if it is a critical flow needing quick post-deploy checks.

### 6.1. Ways to Group Suites

| Grouping Approach | Goal | Example |
| --- | --- | --- |
| By level | Separate test scope and environment. | Component suite, integration suite, system suite. |
| By type | Focus on quality attributes. | Functional suite, security suite, performance suite. |
| By feature | Manage tests by business area. | Enrollment suite, payment suite, profile suite. |
| By risk | Prioritize high-consequence cases. | Critical transaction suite, access-control suite. |
| By run purpose | Support quick or deep decisions. | Smoke suite, sanity suite, regression suite. |
| By platform/config | Test supported environment combinations. | Browser matrix suite, mobile compatibility suite. |
| By release milestone | Gather evidence for a release. | Release candidate suite. |

Do not create a suite for every taxonomy if it does not aid management or decision-making. Tags and dynamic queries in tools can be better than duplicating the same case into too many static suites.

### 6.2. Smoke Suite

A smoke suite is a small, fast test set confirming a build or environment is healthy enough for further testing. It typically targets core paths and severe blocker defects.

For example:

- Application starts and health API responds.
- User can log in.
- Course list loads.
- An eligible student can enroll in a test course.
- Transaction status can be queried.

A smoke suite does not prove the product is thoroughly tested. It is solely a quick gate check. If smoke fails, the team can halt costlier suites and investigate the build or environment.

### 6.3. Sanity Suite

Sanity testing is typically a narrow check focused on a specific area or change to confirm a fix or build appears to work within the related scope. Terminology usage can vary across organizations; define it clearly in your process.

For example, after fixing a remaining-seats display bug, a sanity suite might verify display, update after enrollment, and update after cancellation. It does not replace the regression suite for the entire enrollment flow.

### 6.4. Regression Suite

A regression suite gathers cases that help detect unintended side effects of changes. The suite should be selected via impact analysis and risk, then updated as requirements, architecture, or defects change.

Do not turn the regression suite into an infinitely growing list. Duplicate, obsolete, or low-value cases lengthen runtimes and degrade maintainability. Periodically review coverage, duration, stability, and defect-detection value.

### 6.5. Manual and Automated Suites

Suites can contain manual, automated, or mixed cases. An automated suite needs execution configuration, environment, fixtures, timeouts, cleanup, and reporting. A manual suite needs instructions, access permissions, and consistent evidence logging.

Do not label a suite "automated" if only part of its cases are automated. Track the status of each case and the remaining manual portion.

## 7. Defining Execution Order and Dependencies in a Suite

Ideally, test cases are independent and can run in any order. However, some workflows have real dependencies, such as needing to create data before testing updates or confirming a state after a prior step.

### 7.1. Prioritize Independence

Independent tests enable:

- Running in parallel without data contention.
- Running a single case standalone when investigating a defect.
- Reusing cases across multiple suites.
- Avoiding order-dependent or stale-state outcomes.
- Reducing recovery time when one test fails.

Each case should declare or create its own required preconditions and clean up state it created. If independence is impossible, explicitly document dependencies and coordination.

### 7.2. Managing Real Dependencies

For example, a multi-step workflow needs account creation first, then account verification, before course enrollment. You can organize it as an end-to-end scenario or split into independent tests using state-creating fixtures.

If a suite has sequential dependencies, record:

- ID of the prerequisite case or step.
- Condition for the subsequent step to execute.
- How to handle when a prior step is Fail or Blocked.
- How to restore state if the workflow halts midway.
- Whether the dependency can be replaced by fixtures or API setup.

Do not let one test case silently create data for many other tests without documenting it. When that test is skipped, downstream cases fail mysteriously.

### 7.3. Ordering Execution

When prioritization is needed, cases can be ordered by:

1. Ability to catch build-blocking bugs.
2. Risk level and business impact.
3. Runtime and environment cost.
4. Data or system dependencies.
5. Isolation and diagnosability.

Smoke tests usually run before broader suites. High-risk cases can be prioritized in the pipeline. However, execution ordering must not replace coverage requirements; deferred cases still need execution per plan or documented exclusion reasons.

## 8. Selecting Suites for Each Run

Not every run needs to execute the entire test suite. Selected scope should match objectives, changes, and risks.

### 8.1. After Every Commit or Pull Request

Typically choose fast, stable checks providing early feedback:

- Static analysis and code quality checks.
- Relevant unit/component tests.
- Key contract or integration tests.
- Short smoke/regression suite for changed area.

Tests needing special environments or long durations can run in separate pipelines or on schedules, yet must be included in the pre-release plan.

### 8.2. After Deploying to a Test Environment

Run the smoke suite to confirm environment, configuration, and core services are ready. If smoke fails due to environment, record it explicitly to avoid filing multiple misattributed product defects.

### 8.3. After Fixing a Defect

Run the defect confirmation test first, then select the regression suite per impacted area. If the defect is in a shared authorization mechanism, regression scope may cover multiple features and roles, not just the screen where the bug was spotted.

### 8.4. Before Release

Run required suites according to risk and release criteria, potentially including functional, regression, security, performance, compatibility, system integration, and acceptance. Unexecuted cases, blocked cases, and evidence limitations must be reported.

### 8.5. Impact Analysis for Test Selection

A suite selection process can include:

1. Identify changed files, components, APIs, data, and configs.
2. Find related requirements, test conditions, and test cases.
3. Examine direct and indirect dependent components.
4. Review defect history and high-risk areas.
5. Select appropriate smoke, confirmation, and regression tests.
6. Record unexecuted parts along with reasons and residual risks.

Traceability matrices and tags in test management tools help automate case selection. If impact is unclear, broaden scope or consult an architecture expert.

## 9. Data, Environments, and Fixtures in Procedures

Even good test cases can yield unstable results if data or environments are unmanaged. Procedures must specify how to prepare and verify conditions prior to execution.

### 9.1. Test Data

Data can be created manually, via scripts, fixtures, factories, or snapshots. Whichever method is chosen, ensure:

- Data of each test run can be identified and traced.
- Initial state matches preconditions.
- Data does not collide across parallel test runs.
- Data can be recreated after cleanup.
- Sensitive data is replaced or protected.
- Boundary and error data are intentional, not uncontrolled random values.

For example, fixture `course_with_one_seat` creates an open course with one seat left. Fixture `eligible_student` creates an active student who completed prerequisites. When using fixtures, the test case must still state the meaning and established conditions.

### 9.2. Setup and Teardown

Setup prepares the environment and data; teardown or cleanup restores state after the test. Setup and cleanup must be reliable even when a test Fails or aborts midway.

Pseudocode example:

```text
beforeEach:
    student = createEligibleStudent()
    course = createCourse(remainingSeats = 1)

test:
    result = enroll(student, course)
    assert result.status == CONFIRMED
    assert countEnrollments(student, course) == 1
    assert remainingSeats(course) == 0

afterEach:
    captureFailureEvidenceIfNeeded()
    deleteTestEnrollment(student, course)
    deleteTestCourse(course)
    deactivateTestStudent(student)
```

This is illustrative, not directly runnable code. In real systems, cleanup must safely handle partially completed setup steps. If data needs retention for investigation, procedures must support controlled retention.

### 9.3. Environment and Configuration

Procedures should reference environments by name or versioned config, without embedding secrets directly. Factors to record include build, endpoints, database/schema version, feature flags, browser, device, dependent service configs, and access rights.

Do not assume all environments are identical. If tests ran only on staging, reports must not claim all production behaviors are verified. State differences that could affect outcomes.

## 10. Combining Manual Testing and Automation

A test case can be executed manually or automatically. The choice depends on objective, frequency, stability, observability, maintenance cost, and risk level.

| Situation | Typically Appropriate Approach | Rationale |
| --- | --- | --- |
| New exploratory flows or shifting requirements | Guided manual | Testers can adapt based on observations. |
| Repeated calculation rules, clear oracle | Automated | Fast execution and consistent comparison. |
| Contract-based API verification | Automated | Easy to verify schema, status, and data. |
| Usability evaluation | Manual with target users | Requires observing behavior and feedback. |
| Frequent regression in pipeline | Automated for stable parts | Reduces repetition and delivers early feedback. |
| Deep security testing | Combined tools and experts | Tools aid discovery, humans assess context. |

### 10.1. Selecting Automation Candidates

A good automation candidate typically has:

- Clear objective and expected result.
- Controllable data and environment.
- High enough run frequency or risk to justify cost.
- Results observable via stable assertions.
- Acceptable maintenance cost.
- Minimal reliance on subjective judgment.

Do not automate merely because an operation can be scripted. If tests change frequently with the UI, selectors are unstable, or the oracle is unclear, maintenance costs may outweigh value.

### 10.2. Organizing Automated Scripts and Procedures

Test scripts should separate configuration, data, and verification logic sensibly. Avoid duplicating the same action sequence across many files. Shared helpers, fixtures, page objects, API clients, or assertion libraries can be used, without over-abstracting to the point where test steps become hard to understand.

Each automated run must save test run ID, build, environment, data, status, logs, and needed artifacts. If retries occur, preserve results of every attempt so flaky tests are not masked.

## 11. Managing and Maintaining Test Suites

Test suites are living assets. Requirements, architecture, data, and UI change over time; suites need review to preserve accuracy and value.

### 11.1. Identification and Tagging Conventions

IDs should be stable, unique, and not overly coupled to mutable screen names. For example:

- `TC-ENR-001`: enrollment test case.
- `TP-ENR-001`: execution procedure for enrollment cases.
- `TS-ENR-SMOKE`: smoke suite for enrollment.
- `TS-ENR-REG`: regression suite for enrollment.

These conventions are illustrative only. Projects may use IDs from test management tools. Never reuse IDs of deleted cases for a different objective, as it breaks historical traceability.

Tags can represent level, type, risk, component, platform, duration, or automation state. Use a clearly defined tag vocabulary and avoid creating synonymous tags.

### 11.2. Traceability and Change History

Each case should link to related requirements, criteria, risks, or defects. When requirements change:

1. Identify affected cases and procedures.
2. Check if expected results remain accurate.
3. Update data, scripts, and fixtures.
4. Review suites containing the case.
5. Run appropriate confirmation and regression checks.
6. Record change history and versions used for each test run.

Without updating the test basis, suites may continue verifying old behavior and report meaningless Passes.

### 11.3. Detecting Duplicate and Obsolete Cases

Warning signs to review:

- Multiple cases share identical preconditions, steps, and outcomes.
- A case no longer references any current requirement.
- A test is perpetually skipped or no longer applicable.
- Tests fail due to outdated selectors, data, or environments.
- Suites run too long while catching few bugs or aiding few decisions.
- Multiple tests check the exact same behavior at the same scope without risk justification.

Do not delete a test merely because it rarely runs. It may protect a rare yet severe risk. Before removing, inspect defect history, impact level, and whether other evidence can replace it.

### 11.4. Tracking Suite Quality

Useful metrics:

- Execution duration of each suite and each case.
- Pass, Fail, Blocked, and Flaky rates.
- Rate of cases maintained and updated after changes.
- Requirement and risk coverage.
- Number and severity of defects detected by the suite.
- Rate of skipped or non-applicable tests.
- Failure diagnosis time and maintenance cost.

Do not use test count as the sole metric. A small, stable, high-risk-covering suite can be far more valuable than a massive yet redundant and unreliable suite.

## 12. Complete Example: Course Enrollment Test Suite

Suppose the team needs to test the enrollment feature. The test suite is broken down into scenarios, cases, procedures, and suites.

### 12.1. High-Level Scenarios

| Scenario ID | Scenario |
| --- | --- |
| SC-ENR-01 | Eligible student enrolls in a course with available seats. |
| SC-ENR-02 | System rejects when student is ineligible. |
| SC-ENR-03 | System rejects when course is full or enrollment closed. |
| SC-ENR-04 | Resending request does not create duplicate enrollment. |
| SC-ENR-05 | Two students compete for one last seat. |
| SC-ENR-06 | Students can view only enrollment data belonging to them. |

### 12.2. Test Cases

| Test case ID | Scenario | Key Data/Conditions | Expected Result |
| --- | --- | --- | --- |
| TC-ENR-001 | SC-ENR-01 | Active account, prerequisites met, 2 seats left | One confirmed enrollment; 1 seat left. |
| TC-ENR-002 | SC-ENR-02 | Missing one prerequisite | Rejected; no seat held. |
| TC-ENR-003 | SC-ENR-03 | Remaining seats equal 0 | Rejected; no confirmed enrollment created. |
| TC-ENR-004 | SC-ENR-03 | Course is closed | Rejected per time rule. |
| TC-ENR-005 | SC-ENR-04 | Same request ID sent twice | Only one logical transaction. |
| TC-ENR-006 | SC-ENR-05 | Two students, one seat | At most one confirmed enrollment. |
| TC-ENR-007 | SC-ENR-06 | Student A accesses B's record | Rejected and no protected data leaked. |

### 12.3. Procedure for TC-ENR-001

**Objective:** verify the successful enrollment flow when all conditions are met.

**Preconditions:** test environment ready; student account A active; A completed prerequisites for K; course K open with 2 seats left; A has no existing enrollment for K.

**Steps:**

1. Verify build and environment match the run's version.
2. Create or restore student A and course K data per defined fixtures.
3. Verify initial seat count is 2 and no A/K enrollment record exists.
4. Log in with account A.
5. Open course K and submit enrollment request.
6. Record response and test run ID.
7. Query enrollment status and remaining seats.

**Expected result:** response indicates confirmation; exactly one `CONFIRMED` record exists; remaining seats equal 1.

**Cleanup:** save evidence; delete or revert test data per policy; verify fixtures are released.

### 12.4. Suite Organization

| Suite | Selected Cases | When to Run |
| --- | --- | --- |
| `TS-ENR-SMOKE` | TC-ENR-001, TC-ENR-003 | After deployment or new build. |
| `TS-ENR-FUNCTIONAL` | TC-ENR-001 through TC-ENR-005 | When enrollment rules change. |
| `TS-ENR-CONCURRENCY` | TC-ENR-006 and load variants | When capacity or transactions change. |
| `TS-ENR-SECURITY` | TC-ENR-007 and role variants | When auth, permissions, or data change. |
| `TS-ENR-REGRESSION` | Functional cases and impact-related cases | Pre-release or after wide-impact fixes. |

Suites can share cases. When a case changes, update all referencing suites or use dynamic tags to prevent diverging copies.

## 13. Execution Reporting and Handling Failures in a Suite

Each test run must be recorded independently. A case may Pass on one build and Fail on another; never overwrite historical results.

Common statuses:

- **Pass:** actual result matches expected result.
- **Fail:** verified discrepancy between actual and expected.
- **Blocked:** cannot execute or conclude due to dependencies, data, or environment.
- **Not run:** not executed in this cycle.
- **Not applicable:** does not apply to the defined scope or configuration.
- **Inconclusive:** executed, yet evidence or oracle is insufficient to conclude.

When a case Fails in a suite:

1. Save evidence before cleanup.
2. Verify test basis, data, environment, and procedure.
3. Create a defect or link to an existing defect.
4. Assess other cases that might be affected.
5. Run post-fix confirmation and appropriate regression.
6. Update suite status and risk report.

Do not automatically mark a suite Pass if a test Failed and was retried until succeeding. Reports must preserve individual attempt history and classify as flaky until root cause is determined.

## 14. Common Mistakes

- **Conflating scenario, case, procedure, and suite into one concept:** makes documentation hard to use and hard to trace.
- **Scenarios with only the happy path:** omits rejection conditions, boundaries, and exceptions.
- **Test cases lacking an oracle:** runners do not know which result counts as right.
- **Procedures relying on memory:** newcomers cannot execute consistently.
- **Overly long test steps:** hard to isolate where failures occurred.
- **Missing cleanup:** prior case data corrupts subsequent case outcomes.
- **Suites packed with unrelated cases:** increases runtimes and makes reports hard to interpret.
- **Duplicate suites:** the same case gets copied into multiple versions and gradually drifts.
- **Implicit order dependencies:** Passes standalone, Fails when running the full suite.
- **Automating too early:** unstable requirements or oracles force constant script rewrites.
- **Failing to update suites when requirements change:** tests keep verifying old behavior.
- **Measuring only test count:** fails to reflect coverage and risk.
- **Retries hiding failures:** green dashboards while history hides uninvestigated bugs.

## 15. Checklist for Building and Maintaining Testware

### Scenarios and Test Cases

- [ ] Every scenario has a clear objective or business flow.
- [ ] Scenarios are decomposed into appropriate test conditions and cases.
- [ ] Success, rejection, boundary, and exception cases exist per risk.
- [ ] Every case has preconditions, data, actions, and expected results.
- [ ] Oracles rely on confirmed requirements or rules.
- [ ] IDs and names aid identification, traceability, and maintenance.

### Procedures and Scripts

- [ ] Procedures specify environment, permissions, data, and setup.
- [ ] Execution steps are concrete, ordered, and have checkpoints.
- [ ] Outcomes are observable and evidence can be gathered.
- [ ] Cleanup is safe and handles mid-run Failures.
- [ ] Scripts are versioned and repeatable.
- [ ] Test retries do not obscure failure history.

### Test Suites

- [ ] Every suite has a clear purpose, scope, and run criteria.
- [ ] Cases are selected by risk and change impact.
- [ ] Dependencies and execution order are declared.
- [ ] Data and environments are isolated when parallel runs are needed.
- [ ] Duplicate or obsolete cases are reviewed periodically.
- [ ] Results, limitations, and untested risks are reported.
- [ ] Requirement changes trigger updates to related cases, procedures, scripts, and suites.

## Conclusion

Test scenarios describe situations or objectives to evaluate; test cases concretize conditions, data, actions, and expected results; procedures guide preparation, execution, and cleanup; test scripts support execution; and test suites organize multiple cases around a shared purpose or scope. When components are clearly named, linked, and maintained, teams can choose exact scopes for smoke, regression, and risk-based runs, reuse data and procedures, automate selectively, and preserve reliable evidence across every execution.
