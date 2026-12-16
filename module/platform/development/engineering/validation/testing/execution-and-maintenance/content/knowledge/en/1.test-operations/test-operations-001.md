# What Is Test Execution and Maintenance in the Software Lifecycle

**Test execution and maintenance** is the activity of organizing a controlled test cycle, collecting sufficiently reliable evidence to evaluate the software, processing results, and keeping the test suite useful as the product changes. This is the operational part of the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** service: from preparing environments, data, and configuration to running tests, analyzing failures, managing defects, regression testing, and maintaining the test suite in CI/CD.

A well-designed test case can still produce misleading results if run on an unsuitable environment, using non-deterministic data, missing configuration, or without saving evidence. Similarly, a test suite that once ran stably can become slow, outdated, or frequently produce false failures as the UI, APIs, data, and architecture change. Therefore, execution and maintenance must be managed as a continuous, reproducible, and traceable cycle.

## 1. Role in the Software Development Lifecycle

Testing activities typically go through interconnected steps:

1. Analyze requirements and risks to determine the scope to be tested.
2. Design scenarios, data, and acceptance criteria.
3. Prepare the environment, software version, and run configuration.
4. Execute manual or automated tests.
5. Collect results and evidence.
6. Triage failures, create, and track defects.
7. Retest the fixed part and run regression for the affected areas.
8. Update the test suite, data, documentation, and pipeline to fit the next version.

These steps form a loop. A new defect may change the regression scope; a product change may make old test cases no longer valid; an environment error may require rerunning after service recovery. The result of a test cycle must therefore be tied to the exact software version, environment, configuration, data, and test suite used.

### Overall Operational Flow

~~~mermaid
flowchart TD
    A["Determine scope and version"] --> B["Prepare environment"]
    B --> C["Prepare data and configuration"]
    C --> D["Check entry criteria"]
    D --> E["Execute test suite"]
    E --> F["Collect results and evidence"]
    F --> G["Analyze failures"]
    G --> H{"Is there a product defect?"}
    H -- "Yes" --> I["Log and track defect"]
    I --> J["Fix bug and deploy new build"]
    J --> K["Retest and regression"]
    K --> F
    H -- "No" --> L["Evaluate exit criteria"]
    L --> M["Report and release decision"]
    M --> N["Maintain test suite and pipeline"]
    N --> A
~~~

In this flow, "finishing a test run" does not mean "ready for release." The team needs to evaluate coverage, the severity of open defects, the reliability of results, and compliance with the agreed entry/exit criteria.

## 2. Distinguishing Test Execution and Test Maintenance

**Test execution** is the process of running a set of tests on a specific build with a defined environment, data, and configuration. The work includes checking entry criteria, launching tests, monitoring progress, recording statuses, and saving evidence.

**Test maintenance** is the process of keeping test cases, automation code, fixtures, data, environments, and pipelines accurate, stable, understandable, and operating at a reasonable cost. Maintenance can take place after each product change or on a periodic schedule.

The two activities interact with each other:

- Execution uncovers outdated tests, invalid data, increasing runtimes, or flaky tests.
- Maintenance improves the test suite so that subsequent executions accurately reflect product behavior.
- Execution results provide evidence for the team to decide whether to fix the product, fix the test, or address the environment.
- Maintenance history helps explain why scope, results, or runtimes change between releases.

## 3. A Test Run Needs to Be Identified and Traceable

A test run is an identifiable execution instance. When investigating a result, the team must be able to answer: which build was tested, with which test suite, on which environment, with what data and configuration, triggered by whom or which pipeline, and where the evidence is located.

Minimum information that should be in a test run record:

| Field | Meaning |
|---|---|
| Run ID | Unique identifier of the run |
| Build or commit | Source code version or artifact tested |
| Branch and pull request | Source of the change leading to the run |
| Test suite version | Version of test cases and automation code |
| Environment | Environment, service versions, and dependencies |
| Configuration | Feature flags, configuration variables, browser, locale, and run parameters |
| Dataset or fixture | Dataset, seed version, and initialization method |
| Trigger and actor | Event, person, or pipeline that triggered the run |
| Time | Start time, end time, and time zone |
| Result | Overall status and status of each test |
| Evidence | Links to logs, screenshots, traces, reports, and related artifacts |

Reproducibility can be viewed as the ability to restore the set of conditions that produced a result:

**Build + test suite + environment + configuration + data + execution method = context of the test run.**

If a component is not recorded, reproducing the bug becomes harder. For example, a test that only fails on a browser with a Vietnamese locale may not be reproducible if the report only saves the test name and failure status.

Three concepts need to be distinguished:

- **Test run:** the entire execution of a suite or a group of tests.
- **Test attempt:** a single execution attempt of a specific test within a test run.
- **Retry:** a re-attempt after a failed or interrupted attempt.

Retry history must be saved. If only the final result is recorded as PASS, the team might miss the fact that the test failed on the first attempt and only succeeded after a rerun.

## 4. Preparation Before Execution

Good preparation reduces unreliable results and avoids wasting time investigating errors caused by run conditions.

### 4.1. Defining Scope and Criteria

Before running, it is necessary to determine:

- Which features, business flows, and risks are in scope.
- Which test suites will run: smoke, sanity, integration, end-to-end, regression, or specialized testing.
- The target build and commit.
- Entry criteria, such as artifacts being built, dependent services being ready, and data being seeded.
- Exit criteria, such as all mandatory tests having results, critical defects being evaluated, and evidence being saved.
- Constraints of the run, such as time, environment, supported browsers, or devices.

Scope should be based on risk and the impact of changes. A modification to the login mechanism may require regression testing of authentication, authorization, and session flows; a static content change may only require checking display and related links.

### 4.2. Preparing the Environment

The test environment needs to resemble the target conditions to a degree appropriate for the type of testing. Components that typically must be checked include:

- Application version and deployed artifacts.
- Database version, schema, and migrations.
- Internal services, external APIs, message brokers, caches, and queues.
- Accounts, roles, and access permissions for testing.
- Browser, operating system, device, or runtime versions.
- Network connectivity, DNS, certificates, and resource limits.
- System clock, time zone, and locale when functionality depends on time or formatting.

Dedicated environments or shared environments with clear scheduling rules, data partitioning, and cleanup should be used. If multiple tests run concurrently on the same account or the same record, they can interfere with each other and create hard-to-reproduce errors.

A health check step should confirm that critical services are actually ready before running the suite. "Process started" does not always mean "service is ready to receive and process requests."

### 4.3. Preparing Test Data

Test data needs to represent business cases, be re-initializable, and not depend on random state left over from previous runs.

Common management approaches:

- **Fixed fixtures:** small, clearly structured datasets suitable for tests requiring deterministic results.
- **Seed data:** baseline data loaded before each test run or before a group of tests.
- **Synthetic data:** simulated data to test boundaries, load, or rare scenarios.
- **Anonymized data:** used only when a structure close to real data is needed and sensitive information has been processed according to organizational regulations.
- **Factories or builders:** generate data as needed by the test, allowing each test to declare its own input conditions.

Data should have the following properties:

1. Can be freshly created or restored to its initial state.
2. Has unique identifiers to avoid conflicts between parallel runs.
3. Covers valid, invalid, empty, boundary, and relational data.
4. Has cleanup rules after the test completes.
5. Does not depend on records created by another test, unless that relationship is intentional in the scenario.

Personal data or live production data should not be used in test environments without an appropriate basis and protective measures. Logs and artifacts can also contain sensitive data and therefore require similar controls.

### 4.4. Preparing Configuration

Configuration can change results even when source code does not change. Factors that need to be controlled include:

- Endpoints and service connection details.
- Feature flags and environment variables.
- Roles, permissions, and account types.
- Locale, time zone, and date/time formats.
- Concurrency thread counts, timeouts, retries, and resource limits.
- Browser, driver, and runtime versions.
- Mock or sandbox configurations for external integrations.

A non-secret configuration snapshot should be saved with the test run. Secrets must be provided via a secret manager or CI/CD security mechanism; do not write tokens, passwords, or private keys into logs, reports, or repositories.

### 4.5. Checking Entry Criteria

Before running the main suite, perform a preflight check to confirm:

| Check | Question to answer |
|---|---|
| Artifact | Are the build, commit, and checksum as expected? |
| Environment | Do essential services pass health checks? |
| Data | Is seeding complete and is the initial state correct? |
| Configuration | Are feature flags, endpoints, and access permissions correct? |
| Tools | Are the test runner, drivers, and dependencies at the right versions? |
| Resources | Are there sufficient storage capacity, connections, and runtime budget? |
| Evidence | Are logs and artifacts enabled, written, and saved in the right place? |

If entry criteria are not met, mark the run as BLOCKED or NOT STARTED according to team convention and clearly record the reason. Failing to run tests should never be treated as a PASS result.

## 5. Execution and Monitoring Results

Execution can be manual, automated, or combined. Manual testing is suited for evaluating user experience, exploratory behavior, and cases requiring human judgment. Automated testing is suited for repetitive flows, regression checks, and machine-verifiable conditions.

During execution, the team needs to:

1. Record the run ID and confirm the correct target build.
2. Run quick checks to catch deployment or environment errors early.
3. Run tests according to the agreed order and priority.
4. Monitor progress, duration, resources, and errors from dependent services.
5. Save the status of each test along with corresponding logs and evidence.
6. Record retries, skipped tests, and blocked tests.
7. Aggregate results by suite and risk level.

The meaning of statuses should be standardized:

| Status | Meaning |
|---|---|
| PASS | Actual result meets expected conditions |
| FAIL | Actual result differs from expected conditions or an assertion failed |
| BLOCKED | Cannot execute because dependencies or entry criteria are not ready |
| SKIPPED | Test was intentionally skipped according to a known rule |
| NOT RUN | Test has not been executed |
| FLAKY | Result varies across runs under supposedly equivalent conditions; requires investigation |

Do not group BLOCKED, SKIPPED, or NOT RUN into PASS. When reporting pass rates, clearly state the denominator and calculation method so readers do not mistake a suite with many unrun tests for a high-quality suite.

Parallel execution can shorten runtime, but it is only safe when tests are independent regarding data, accounts, resources, and environment state. For order-dependent tests, declare dependencies or redesign them so each test prepares its own state.

## 6. Collecting Evidence and Reporting

Evidence allows others to verify results without relying on subjective descriptions. Depending on the test type, evidence may include:

- Logs from the application, test runner, and dependent services.
- Screenshots or videos of UI errors.
- Sanitized HTTP requests/responses with sensitive information removed.
- Distributed traces, correlation IDs, and event timestamps.
- Assertion reports, stack traces, and test attempt information.
- Before/after data states, if collection is permitted.
- Related artifacts, configurations, and environment versions.

Evidence needs a clear link to the run ID, test ID, and attempt. File naming can follow a convention such as:

~~~text
<run-id>/<test-id>/<attempt>/application.log
<run-id>/<test-id>/<attempt>/screenshot.png
<run-id>/<test-id>/<attempt>/trace.json
~~~

When collecting evidence, balance investigability and data protection. Mask tokens, passwords, cookies, personally identifiable information, and sensitive data before saving or sharing. Retention periods should align with testing purposes, audit requirements, and organizational policies.

A good test run report should provide scope, build, environment, total tests by each status, runtime, critical defects, blocked tests, retries, and links to evidence. The report also needs to clearly note what was not tested so decision-makers understand the limits of the results.

## 7. Failure Analysis and Defect Management

A FAIL test is a signal for investigation, not automatic proof that the product has a defect. The team must classify the root cause before handing it off for resolution.

### 7.1. Root Cause Classification

| Cause Category | Common Symptoms | Handling Approach |
|---|---|---|
| Product defect | Application behavior deviates from requirements or contract | Create a defect, provide reproduction steps and evidence |
| Environment failure | Services, network, resources, or environment unavailable | Restore environment, record impact, and rerun in a controlled manner |
| Test data issue | Missing, wrong-state, or conflicting data | Fix seed/fixture, verify input conditions |
| Test automation issue | Incorrect selector, assertion, timeout, or synchronization | Fix test code and add supporting evidence |
| Flaky behavior | Unstable results across equivalent runs | Investigate synchronization, time dependencies, and shared state |
| External dependency | External service rate-limited, disrupted, or changed | Use appropriate sandbox/mock or log dependency incident |

When investigating, start from verifiable facts: time of failure, build, environment, data, logs, and reproduction steps. Comparing the most recent passing run with the failing run helps identify related changes. Only rerun when there is a clear hypothesis or when reproducibility needs to be determined; rerunning many times without recording attempts can obscure the root cause.

### 7.2. Contents of a Reproducible Defect

A defect should include:

- A title describing the incorrect behavior and functional area.
- Environment, build, commit, and configuration.
- Preconditions and required data.
- Sequential reproduction steps.
- Expected result and actual result.
- Frequency of occurrence and scope of impact.
- Severity and priority.
- Logs, screenshots, traces, or link to the test run.
- Assignee, status, and target fix version.

Severity describes the impact of the bug; priority reflects the order in which it should be addressed given product context and release plans. The two attributes are related but not necessarily identical. A bug with high technical impact that few users encounter may be prioritized differently from a bug directly affecting the checkout flow for many users.

### 7.3. Defect Lifecycle

A common lifecycle includes: New → Triaged → In Progress → Fixed → Ready for Retest → Verified → Closed. If retesting still fails, the defect can return to a state requiring resolution. If it cannot be reproduced, the team needs to record the conditions tried and evidence, then agree on next steps rather than closing the bug based on a single passing run.

When verifying a fix:

1. Rerun the test that detected the bug on the exact build containing the fix.
2. Confirm the original error condition no longer occurs.
3. Check boundary cases close to the root cause.
4. Run regression tests in potentially affected areas.
5. Link the new results to the defect and the original test run to preserve history.

## 8. Regression Testing

Regression testing confirms that new changes do not break previously working behavior. Regression can be triggered by defect fixes, new features, API changes, library upgrades, data migrations, configuration updates, or infrastructure changes.

Not every change requires running the entire suite. Scope can be selected based on:

- Changed components or services.
- Business flows dependent on those components.
- Criticality and likelihood of failure.
- Defect history and frequently changing areas.
- Related API contracts, schemas, permissions, and integrations.
- Execution cost and desired feedback time.

A multi-layered strategy is often helpful:

| Test Layer | Purpose | Appropriate Timing |
|---|---|---|
| Smoke | Confirm the build and core flows can operate | After deployment or at the start of the pipeline |
| Sanity | Quickly check the recently changed area | After a narrowly scoped modification |
| Targeted regression | Check directly affected flows and close dependencies | Pull request or after a defect fix |
| Full regression | Check broad coverage across the product | On a schedule, before release milestones, or when risk is high |

Test selection should be explainable and traceable to changes or risks. If a critical area lacks automated tests, the team can add evidenced manual check steps while working to improve coverage.

## 9. Identifying and Handling Flaky Tests

A flaky test is a test that can produce different results across runs under supposedly equivalent conditions, without a product change explaining the difference. Flaky tests erode trust in the pipeline: the team may ignore real alerts, waste time rerunning, or delay releases.

Common causes:

- Improper synchronization with asynchronous processing.
- Using fixed sleeps instead of waiting for actual conditions.
- Tests depending on execution order or state left by other tests.
- Shared data being modified concurrently.
- Dependencies on time, time zones, calendars, or random numbers.
- Unstable or overloaded environment resources.
- Unisolated network and external service integrations.
- Brittle UI selectors or selectors based on visual layout position.

A handling process should include these steps:

1. Record PASS/FAIL history by test ID, build, and environment.
2. Identify common conditions across failed runs.
3. Collect logs, traces, wait times, and data states.
4. Reproduce in a controlled environment.
5. Fix the root cause, such as synchronization, data isolation, or replacing unstable dependencies.
6. Monitor results across multiple runs after fixing.
7. Remove quarantine status when the test meets agreed stability criteria.

Retries can be helpful for collecting more evidence or mitigating transient disruptions, but they should not turn a failed test into a PASS without saving the initial failure. If quarantining is needed, there must be an owner, reason, scope of impact, review date, and remediation plan. Quarantined tests still need to be displayed in reports so the team does not confuse "not checked" with "passed."

## 10. Test Suite Maintenance

The test suite should be treated like product source code: with owners, reviews, change history, and quality criteria. The goal is to keep tests aligned with current requirements, stable enough to trust, and fast enough to provide timely feedback.

Regular maintenance activities:

- Update tests when requirements, UI, APIs, or business rules change.
- Remove duplicate tests or tests that no longer add verification value.
- Fix overly strict assertions that cause valid changes to fail.
- Improve selectors, helpers, and fixture structures for readability.
- Decouple data and state so tests can run independently.
- Update dependencies, runtimes, drivers, and reporting tools.
- Monitor runtime, stability, and usage of each test.
- Document local run instructions, data conventions, and failure investigation steps.
- Link tests to corresponding requirements, defects, components, or risks.

Do not delete a test simply because it fails frequently or slows down the pipeline. Before removing it, determine whether the test protects a critical behavior, whether other tests cover the same risk, and whether the replacement is documented.

A useful test suite typically has these characteristics:

| Characteristic | Manifestation |
|---|---|
| Accurate | Assertions reflect the requirements and behavior to be protected |
| Stable | Results vary little when run conditions remain unchanged |
| Independent | Tests prepare and clean up their own required state |
| Understandable | Names, steps, and data clearly express intent |
| Traceable | Linkable to requirements, defects, or risks |
| Cost-effective | Runtime and maintenance effort are proportional to value |
| Diagnosable | Upon failure, evidence helps pinpoint the root cause |

## 11. Integrating Execution and Maintenance into CI/CD

CI/CD enables consistent test execution across development lifecycle events. A pipeline can divide testing into multiple tiers to balance feedback speed and coverage.

| Trigger Point | Suggested Test Group | Goal |
|---|---|---|
| Commit or pull request | Unit, lint, contract checks, and small smoke tests | Early feedback for developers |
| After build or deploy to test environment | Integration and smoke | Confirm artifacts and services operate |
| Scheduled | Broad regression, compatibility, or load testing | Detect accumulated bugs and degradation trends |
| Pre-release | Risk-based suite and release criteria checks | Provide evidence for the release decision |

An illustrative pipeline structure:

~~~yaml
pipeline:
  build:
    steps:
      - compile
      - package
  test:
    preflight:
      - verify_artifact
      - check_environment
      - seed_test_data
    stages:
      - name: smoke
        required: true
      - name: targeted_regression
        required: true
      - name: full_regression
        trigger: scheduled_or_release
    artifacts:
      - test_report
      - application_logs
      - failure_traces
  publish:
    condition: required_checks_passed
~~~

This is a conceptual structure, not a configuration for direct use on a specific CI platform. When implementing, map the steps to the tools in use and ensure:

- Each job receives the exact versioned artifact and configuration.
- Data is uniquely created or partitioned during parallel runs.
- Jobs have timeouts, resource limits, and cleanup handling.
- Logs and reports are saved even when a job fails.
- Secrets are supplied via secure mechanisms and never written to output.
- Retries are logged and have clear limits.
- Release-blocking criteria are defined upfront and not arbitrarily changed after seeing results.
- The pipeline distinguishes test failures, infrastructure errors, and configuration errors to route them to the right owner.

Do not put all tests into a single job if doing so makes feedback too slow or root cause identification difficult. Jobs can be split by test type, service area, or risk level, while preserving links between individual job results and the overall test run.

## 12. Metrics for Tracking Operational Quality

Metrics help identify trends and bottlenecks, but they must be interpreted with context. Some useful metrics:

| Metric | Interpretation | Usage |
|---|---|---|
| Execution rate | Ratio of executed tests to total planned tests | Detect unrun scope |
| Pass rate | Ratio of PASS over the stated denominator | Track results; always state the formula |
| Failure rate | Ratio of FAIL over attempts or test runs | Detect areas with rising errors |
| Flaky rate | Ratio of tests with unstable results in an observation window | Prioritize fixing unreliable tests |
| Duration | Execution time; can track median and high percentiles | Find suites or jobs slowing down feedback |
| Defect reopen rate | Ratio of verified defects that are reopened | Evaluate fix and retest quality |
| Escaped defects | Defects discovered after release | Identify gaps in testing |
| Evidence completeness | Ratio of results with all required links and evidence | Evaluate traceability |

For example, an increasing pass rate does not necessarily reflect better quality if many tests were skipped or quarantined. A decrease in runtime could result from effective optimization, or from a group of tests no longer being executed. Therefore, metrics should be viewed together and segmented by product, suite, environment, branch, and pipeline stage.

## 13. Operational Example: Testing an Order Creation Flow

Suppose the team just changed the order creation flow. The goal of the test cycle is to confirm that users can create orders with valid data, the system rejects invalid data, and related flows continue to work.

**Preparation:** the team identifies the build to test, deploys to the integration environment, checks the order API and inventory service, seeds an in-stock product, creates an account with purchasing permissions, and configures a sandbox payment method.

**Preflight:** service health checks pass; migrations are complete; feature flags are correct; data can be re-initialized; the test runner writes logs and reports. A Run ID is created and linked to the commit.

**Execution:** run smoke tests for login and catalog access, then run tests for valid order creation, quantity exceeding stock, address missing required fields, and duplicate request submission. Each test uses isolated data to avoid conflicts in parallel execution.

**Analysis:** if the valid order creation test fails because the API returns a server error, the team cross-references traces between the order and inventory services. If the failure stems from the inventory service not being ready, the run is marked as environment-impacted. If services are healthy but orders are created twice on duplicate submissions, the team creates a product defect with the request ID, logs, and reproduction steps.

**Retest and regression:** after fixing the duplicate order prevention mechanism, the team reruns the related test, checks retry-after-timeout cases, and runs regression for order creation, inventory updates, and order cancellation. New results are linked to the original defect and run.

**Maintenance:** if UI changes make old selectors unstable, the team updates selectors to use meaningful attributes, adds failure evidence, and monitors stability in subsequent runs.

This example shows that a run only has value when the team distinguishes product bugs from run-condition errors, saves evidence, and uses results to improve both the product and the test suite.

## 14. Responsibility Coordination

Depending on team size, one person may wear multiple hats. However, responsibilities must be clear so bugs are not dropped between steps.

| Role | Common Responsibilities |
|---|---|
| QA or test engineer | Define scope, prepare tests, execute, analyze, and report |
| Developer | Investigate source code defects, fix bugs, and support retesting |
| Platform or DevOps | Maintain environments, pipelines, access permissions, and artifact storage |
| Product owner or business lead | Clarify expected behavior, impact severity, and acceptance criteria |
| Release owner | Evaluate evidence, residual risk, and release conditions |

The defect reporter must provide enough information to reproduce; the fixer must indicate which build contains the fix; the retester must verify on the right build and update results. Clear assignment preserves an unbroken chain of evidence from requirements to release decisions.

## 15. Checklist for Operating a Test Run

**Before running**

- [ ] Define scope, risks, build, and test suite.
- [ ] Confirm entry criteria and exit criteria.
- [ ] Check environment, dependent services, and resources.
- [ ] Initialize data, confirm configuration, and verify access permissions.
- [ ] Check test runner, dependencies, and evidence storage mechanism.
- [ ] Generate Run ID and record execution context.

**During running**

- [ ] Track status of each test and each attempt.
- [ ] Record retries, blocked, skipped, and infrastructure errors.
- [ ] Save logs, traces, screenshots, and reports by test ID.
- [ ] Monitor resources and effects of parallel execution.
- [ ] Do not alter run conditions without recording them.

**After running**

- [ ] Aggregate results by suite and risk level.
- [ ] Classify failures before creating or routing defects.
- [ ] Link defects to the test run and evidence.
- [ ] Run retests and regression according to affected scope.
- [ ] Clean up temporary data and resources per procedure.
- [ ] Update test suite, flaky statuses, and operational guides.
- [ ] Archive reports for future traceability.

## 16. Common Operational Mistakes

**Running tests on an unidentified environment:** results cannot be compared across runs. Environment versions and configurations must be saved in the test run.

**Sharing data across multiple tests:** causes conflicts and order-dependent errors. Isolate data, use unique identifiers, and perform controlled cleanup.

**Saving only the final status after retries:** hides the initial failure. Save each attempt and explain the reason for retrying.

**Treating every FAIL as a product defect:** distorts metrics and routes work to the wrong team. Classify root causes based on evidence.

**Ignoring flaky tests:** erodes trust in the pipeline and can mask real bugs. Track them, assign owners, and fix root causes.

**Running full regression after every change:** slows feedback and consumes resources. Select based on risk while maintaining scheduled broad regression milestones.

**Deleting outdated tests without evaluating coverage:** can create testing gaps. Confirm the protected behavior, replacement tests, and traceability links before removal.

**Not saving evidence or not linking to the build:** prevents the team from reproducing and auditing results. Standardize Run IDs, test IDs, and artifact links.

## 17. Core Operational Principles

A reliable test execution and maintenance process must uphold the following principles:

1. **Reproducible:** record sufficient build, suite, environment, configuration, and data details to understand the conditions that produced a result.
2. **Traceable:** link requirements, tests, runs, attempts, defects, fixes, and evidence.
3. **Diagnosable:** failures must be accompanied by information that helps pinpoint the root cause.
4. **Independent:** tests minimize reliance on execution order, shared state, and leftover data.
5. **Change-controlled:** test suites, fixtures, dependencies, and pipelines are updated alongside the product.
6. **Appropriate feedback:** fast tests run where early feedback is needed; broad tests run on schedules or risk milestones.
7. **Clear ownership:** defects, flaky tests, environments, and evidence all have designated owners.

Test execution provides evidence of a version's quality under a specific set of conditions. Test maintenance keeps that evidence reliable across changes. When both activities operate together, the team can detect bugs early, investigate quickly, reduce false results, and make release decisions based on verifiable data.
