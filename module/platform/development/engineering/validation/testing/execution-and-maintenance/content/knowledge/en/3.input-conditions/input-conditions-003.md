# Smoke Testing to Confirm Environment Readiness to Proceed

Before running a long test suite, the team needs to know whether the environment is truly ready. An application may have finished deploying yet still be untestable because of misconfiguration, an un-updated database, an account lacking permissions, an inactive dependent service, or unprepared input data. Skipping this confirmation step often causes downstream tests to fail en masse and creates results where it is difficult to tell product defects apart from environment failures.

A **smoke test** is a small, focused set of fast checks designed to confirm that essential functions and conditions are working after a deployment or before starting a test cycle. In the context of test operations, a smoke test answers the question: *Are the environment, application version, and required dependencies eligible for the team to proceed with testing?*

Smoke tests do not prove the entire system is bug-free. They provide an initial signal to decide whether to continue, stop, or investigate further. A good smoke test suite must be short, stable, repeatable, have clear pass criteria, and produce enough evidence for others to verify the outcome.

After this lesson, learners will be able to:

- Distinguish smoke tests from health checks, sanity tests, and regression testing.
- Identify the minimum conditions for an environment to be considered ready.
- Design smoke tests covering the application, configuration, data, access permissions, and critical dependencies.
- Organize controlled execution within deployment and CI/CD workflows.
- Read results, classify failure causes, and make decisions to proceed with or block a test cycle.
- Retain evidence and keep the smoke test suite stable over time.

## 1. Role of Smoke Testing in Environment Confirmation

Smoke tests are typically run after a build is deployed to a target environment, after critical configuration changes, or immediately before starting a large test cycle. They confirm several critical paths from a user or service-caller perspective while checking foundational conditions that directly affect outcomes.

For example, a staging environment should be handed over to the testing team only when:

- The right application version is deployed and identifiable.
- Essential services have started and are accepting requests normally.
- The application can connect to the database and required dependencies.
- Configuration, feature flags, and credentials match the test objectives.
- Test accounts and data are in a usable state.
- One or a few critical business flows complete with expected results.
- Logs, reports, and run IDs can be retrieved when errors occur.

Smoke tests help catch deployment or configuration errors early that could otherwise invalidate an entire test cycle. Instead of letting hundreds of tests fail together because an API is unreachable, the team detects the unmet condition during the initial check step and routes it to the right owner.

### Distinguishing Common Types of Checks

| Check Type | Primary Objective | Typical Scope | Question to Answer |
|---|---|---|---|
| Health check | Report the health status of a process or service | A single endpoint or operational signal | Is the service alive or ready to receive load? |
| Smoke test | Quickly confirm essential functions and conditions | A few critical paths across multiple components | Is the environment eligible to proceed with testing? |
| Sanity test | Quickly confirm a specific change or area after a modification | Recently changed functionality and closely related areas | Does the specific modification behave reasonably? |
| Regression test | Detect unintended impacts on existing functionality | Broad risk-based test set | Did the change break previously stable behavior? |
| Performance testing | Evaluate speed, throughput, scalability, and stability under load | Designed load levels and durations | Under what conditions does the system meet performance requirements? |

A health check returning HTTP 200 does not mean users can complete a transaction. A service might be running yet unable to reach the database, unable to read configuration, or unable to process business requests. Therefore, smoke tests should combine technical health checks with meaningful operations from a usage perspective.

Nor is a smoke test a mini regression suite created by randomly picking a few tests. Each check must represent an essential condition or high-risk path. The scope should stay small enough to run quickly and diagnose easily.

## 2. Defining Readiness Conditions Before Designing Checks

Before writing tests, clearly define what constitutes a ready environment. Criteria depend on the system type, architecture, environment, and test cycle objectives. Do not apply a generic checklist to every product without examining actual dependencies.

### 2.1. Version and Deployment Status

Confirm that the deployed build matches the build intended for testing. Collect the commit, build number, image tag, or release version. If there are multiple services, know the versions of interacting components.

Questions to verify:

- Has the deployment pipeline completed and reported success?
- Are required pods, containers, processes, or instances in a stable state?
- Do routes, ingress, DNS, or service addresses point to the right environment?
- Have mandatory migrations or initialization steps completed?
- Are any components still running an old version or in an incomplete rollout?

Do not rely solely on the pipeline's “deploy succeeded” status. That status confirms the tool's deployment operation finished; smoke tests check whether the deployed application is actually usable.

### 2.2. Infrastructure and Accessibility

Check foundational conditions that directly impact execution:

- Required servers, containers, pods, or instances are running.
- Service ports, DNS, TLS, and network routing work properly.
- The application can connect to the required database, cache, message broker, or object storage.
- Disk space, memory, and connection pools are not exhausted.
- Dependent services are not stopped, overloaded, or blocked by network policies.

Check only the dependencies necessary for the smoke test scope. If an external integration is out of scope for the environment or is replaced by a mock, explicitly note that in configuration and reports. Do not mark an environment ready for a scenario requiring real integration when that dependency has not been verified.

### 2.3. Configuration and Feature Flags

Misconfiguration can allow an application to start normally while processing flows incorrectly. Confirm critical configuration groups:

- Execution environment and endpoint addresses for each service.
- Feature flags that need to be enabled or disabled for the test cycle.
- Locale, timezone, date/time formats, and regional settings if relevant.
- Timeout, retry, and connection pool limits related to the test flow.
- Mock integration or sandbox configuration.
- Schema version, migrations, and compatibility settings.

Reports must record the name or version of the applied configuration. Do not log secret values such as passwords, API keys, tokens, or private keys into logs, screenshots, or result files. Use the platform's secret management mechanism and confirm only that credentials can be loaded, without printing values to output.

### 2.4. Test Data and Accounts

An environment may be reachable yet unready if required data does not exist or is in the wrong state. Verify:

- Test accounts exist, are active, and have the right roles.
- Seed data or fixtures have been loaded at the right version.
- Sample entities have initial states matching the scenario.
- Data has not been altered or deleted by a previous run.
- Parallel workers do not share data that could cause conflicts.
- There is a way to recreate and clean up data after checking.

Prefer synthetic or anonymized data. Do not bring personal data or production data into test environments without approved safeguards. Smoke tests should use dedicated, easily identifiable, and reproducible data.

### 2.5. Access Permissions and Security

Confirm that the person or job running tests can access the right resources and has only the needed permissions. Verify login, authorization, and API calling ability using the test account. Do not use a shared admin account if the real scenario requires a standard user role, as that can mask authorization bugs.

If the environment uses automatically issued certificates, tokens, or secrets, confirm they are valid and properly scoped. Evidence should record a masked account identifier or role, never credentials.

## 3. Designing a Valuable Smoke Test Suite

A good smoke test suite focuses on conditions whose failure would render subsequent testing meaningless or unexecutable. Each test should have an objective, prerequisites, actions, expected results, and an evidence collection method.

### 3.1. Selecting Scope by Risk

Start with the most critical flows and dependencies likely to block testing. Use these questions to select tests:

1. If this condition is wrong, how many other tests will fail as a result?
2. Is this an essential flow that the environment must support?
3. What deployment or configuration errors commonly occur in this area?
4. Can the condition be confirmed with a fast, stable, low-impact check?
5. Do the results help pinpoint where to investigate?

For example, for an e-commerce application, a smoke suite might confirm that the home page loads, the catalog API returns data, a test account can log in, the cart can be read and updated, and a test order can be created via a sandbox payment gateway. Running all discount, shipping, and refund variations is unnecessary at this stage.

### 3.2. Covering Necessary Layers

| Check Layer | Example Check | Pass Criteria |
|---|---|---|
| Access | DNS, TLS, routes, main endpoints | Address matches environment and responds per contract |
| Process/service | Readiness endpoint, instance status | Service is ready to accept requests |
| Application | Core page or API | Properly structured response, no application error |
| Dependencies | Required DB, cache, or broker connection | Allowed read/write operations complete |
| Configuration | Feature flags, locale, schema version | Values match declared test configuration |
| AuthN/AuthZ | Login with test role, call allowed API | Succeeds with right permissions; prohibited actions remain denied |
| Data | Read fixtures and create test object | Data in right state, identifiable, and cleanable |
| Business flow | One critical end-to-end path | Correct business outcome and traceable |

Not every environment needs to check every layer within a single test. You can use a readiness endpoint for service status, a bounded check query for data, and a short API or UI flow to confirm business behavior. Choosing the right layers keeps tests fast and reduces unnecessary dependencies.

### 3.3. Keeping Each Check Small and Diagnostic

Each test should confirm one primary condition. If a long scenario executes ten steps before failing, it is hard to tell which condition failed. You can group tests within a smoke run, but report results separately for each test or dependency group.

A test description should have this structure:

| Component | Content |
|---|---|
| ID and objective | Unique test ID and condition to confirm |
| Prerequisites | Required environment, build, role, data, and state |
| Actions | Steps or requests executed |
| Expected results | Response code, data, status, or behavior to observe |
| Bounds | Timeout, retry count, data scope, and stop conditions |
| Evidence | Run ID, logs, traces, entity IDs, and step-by-step results |
| Cleanup | How test-created data is deleted or reverted |

For example, `SMK-AUTH-001` should not simply state “check login”. It needs to specify which role the test account belongs to, which endpoint or screen is used, expected authentication outcome, what information is saved, and how tokens are kept from leaking.

## 4. Smoke Test Execution Sequence

Execute in order from foundational conditions to business flows. When a critical foundational condition fails, tests dependent on it should be marked `BLOCKED` or `NOT RUN` rather than continuing and generating secondary failures.

```mermaid
flowchart TD
    A[Identify target environment and build] --> B[Check deployment, routes, and infrastructure]
    B --> C{Foundational conditions met?}
    C -->|No| X[Block test cycle and record environment error]
    C -->|Yes| D[Check configuration and dependencies]
    D --> E{Essential dependencies ready?}
    E -->|No| X
    E -->|Yes| F[Check accounts and data]
    F --> G{Data and permissions valid?}
    G -->|No| X
    G -->|Yes| H[Run smoke business flow]
    H --> I[Collect results and evidence]
    I --> J{Readiness criteria met?}
    J -->|No| X
    J -->|Yes| K[Hand over environment for test cycle]
```

### Step 1: Identify the Environment and Build

Record the environment name, URL or environment code, build, commit, and deployment timestamp. If there are multiple services, record the versions of services in the path under test. Confirm the test runner points to the right environment to avoid accidentally running against development, staging, or production.

### Step 2: Check Infrastructure and Endpoints

Check DNS, TLS, routes, and readiness endpoints of essential services. Readiness endpoints must reflect the service's ability to accept work as designed. In multi-instance architectures, confirm the status of instances or use the deployment platform's inspection mechanisms to spot unready instances.

Distinguish:

- **Liveness:** the process is alive and does not need to be restarted.
- **Readiness:** the process is eligible to receive traffic or work.
- **Startup probe:** the process has completed its initial startup phase.

These probes serve service operations. Smoke tests still need to confirm capabilities probes do not cover, such as user authentication or an essential business operation.

### Step 3: Check Dependencies and Configuration

Perform lightweight, bounded checks against databases, caches, brokers, or external services. For example, the application can perform a simple read query or test a write operation in a controlled test data area. Avoid running heavy queries or creating un-cleanable data just to confirm connectivity.

Read published configuration information via safe mechanisms, such as config version or feature flag states. Confirm the application is using the right endpoints and sandbox mode. Do not print secret values to logs.

### Step 4: Check Accounts and Data

Log in with the appropriate test account and confirm roles and permissions. Read a fixture or create a test entity with a unique ID for the run. If the smoke test must update data, the operation must be tightly scoped with a clear rollback method.

Prefer APIs or supported setup mechanisms to create data. If UI actions are required, keep the script short and use stable selectors. Do not depend on data manually created days ago by another tester.

### Step 5: Run a Representative Business Flow

Choose a path sufficient to confirm that critical components work together. For example, an ordering flow might include reading the catalog, creating a cart, confirming shipping info, and creating a sandbox test transaction. Expected results must be verifiable via order status, mock transaction ID, or API response.

Do not test every business rule in a smoke test. Edge cases, data variations, and broad regression belong in specialized suites after the environment is ready.

### Step 6: Aggregate and Make a Decision

Aggregate results by condition, check dependent tests, and determine the overall status. Hand over the environment only when mandatory conditions pass or all exceptions have been evaluated and approved per team process. Clearly record the recipient person or team, build, timestamp, and remaining limitations.

## 5. Pass Criteria, Blocking, and Result Statuses

Criteria must be defined before running to avoid subjective result interpretation. The following statuses can be used:

| Status | Meaning | Next Action |
|---|---|---|
| `PASS` | Condition checked and meets expected outcome | Allow dependent steps to proceed |
| `FAIL` | Executed, but outcome does not meet expectations | Analyze and log appropriate error |
| `BLOCKED` | Cannot execute because a prerequisite condition is unmet | Resolve blocking condition and re-run |
| `NOT RUN` | Not executed in this cycle | Record reason and assess scope impact |
| `WARN` | Non-blocking anomaly under defined policy | Document risk, owner, and acceptance decision |

Do not lump `BLOCKED`, `NOT RUN`, or `WARN` into `PASS`. If a mandatory check fails, the overall smoke test status must block starting dependent tests. If a non-mandatory check warns, the report must explicitly state who accepted the risk and which scope is affected.

### Defining Thresholds and Timeouts

Set timeouts based on service characteristics, environment conditions, and operational goals. Use separate timeouts for connection, response, and overall flow to know which step is slow. If retries are needed for transient errors, define a bounded retry count and wait interval; save the initial failure as well. Retries must not mask instability.

For lightweight performance checks inside smoke tests, use thresholds grounded in requirements or operational data. Do not pick an arbitrary number and treat it as a universal quality criterion across all environments. The goal here is to detect a service failing agreed minimum conditions, not to replace performance testing.

### Early-Stop Conditions

Stop early when a foundational condition renders subsequent checks meaningless, such as:

- Wrong target build or environment.
- Main endpoint unreachable.
- Essential database unready or migration failed.
- Test account cannot authenticate due to permission or configuration errors.
- Prepared data is in the wrong state and cannot be safely recreated.
- An operation risks causing impact outside the test scope.

Stopping early reduces noise and avoids creating bad data. The report must state which tests ran, which were blocked, and the root blocking condition.

## 6. Example: Confirming Staging Environment Before Payment Testing

Suppose the team is preparing to test a new version of a retail application. The goal is to confirm staging can support a payment testing cycle using a sandbox service.

### Smoke Test Scope

| ID | Check | Expected Result | Severity |
|---|---|---|---|
| `SMK-DEPLOY-001` | Identify running build | Build and commit match the requested build | Mandatory |
| `SMK-NET-001` | Access application endpoint over TLS | DNS, certificate, and route are valid | Mandatory |
| `SMK-APP-001` | Check API readiness | Service is ready to receive requests | Mandatory |
| `SMK-DB-001` | Read required test data | Connectivity and schema match | Mandatory |
| `SMK-AUTH-001` | Log in with test account | Authentication succeeds with expected role | Mandatory |
| `SMK-CATALOG-001` | Read a seeded product | Product exists and is in expected state | Mandatory |
| `SMK-PAY-001` | Create test transaction in sandbox | Mock transaction succeeds and order has right status | Mandatory for payment cycle |
| `SMK-OBS-001` | Check logs and traces | Events can be found by run ID or correlation ID | Mandatory per traceability process |

### Execution

**1. Confirm the build.** The operator retrieves the build number and commit from deployment results and compares them against the test cycle specs. If the build mismatches, stop here to avoid running on an unrequested version.

**2. Check the access path.** The test runner calls the endpoint via the configured staging hostname, verifying TLS and routing. If DNS points to the wrong environment or the certificate is invalid, record `FAIL` for the access check and do not proceed to business tests.

**3. Check API and database.** Call the readiness endpoint, then run a bounded read query on seed data. The report records status and correlation ID; do not save connection info or secrets.

**4. Check permissions and data.** Log in using a QA account with a test customer role. Read the seeded product, confirm it is active and can be added to a cart. Create data tagged with the run ID to avoid colliding with other jobs.

**5. Check the payment flow.** Create a test order and call the sandbox payment service. Confirm the response, mock transaction ID, and order status. Clean up or flag test data per environment policy.

**6. Handover.** If all mandatory checks `PASS`, the QA team can begin functional and regression suites as planned. If the sandbox payment service is unavailable, tests requiring payment are marked `BLOCKED`; the team logs the failed dependency and notifies the environment owner to resolve it.

### Example Result Record

```yaml
smoke_run_id: SMOKE-STG-2026-12-11-004
environment: staging
build: build-1842
commit: 7f3a2c1
started_at: "2026-12-11T09:00:00+07:00"
scope: checkout-readiness
checks:
  - id: SMK-DEPLOY-001
    status: PASS
  - id: SMK-NET-001
    status: PASS
  - id: SMK-APP-001
    status: PASS
  - id: SMK-DB-001
    status: PASS
  - id: SMK-AUTH-001
    status: PASS
  - id: SMK-CATALOG-001
    status: PASS
  - id: SMK-PAY-001
    status: PASS
  - id: SMK-OBS-001
    status: PASS
overall_status: PASS
decision: READY_FOR_TESTING
evidence:
  report: smoke-report.html
  correlation_id: smoke-20261211-004
```

This is illustrative data describing the report structure. Field names can be adapted to the test management system. In an actual report, save the end timestamp, duration, step-by-step results, log links, and executing person or job; do not record tokens, passwords, or personal data.

## 7. Integrating Smoke Tests into CI/CD and Operational Workflows

Smoke tests are most valuable when run automatically at the right moment and able to block dependent steps when conditions are unmet. A deployment workflow can be structured as follows:

1. Build and run static code analysis.
2. Deploy the build to the target environment.
3. Wait for components to complete startup and readiness.
4. Run environment smoke tests.
5. If passed, open the gate for functional, regression, or in-depth testing.
6. If failed, keep the test cycle in a blocked state, save evidence, and route the failure to the appropriate owner.

```mermaid
flowchart LR
    A[Build] --> B[Deploy]
    B --> C[Readiness]
    C --> D[Smoke test]
    D -->|PASS| E[Functional / Regression]
    D -->|FAIL or BLOCKED| F[Stop gate and triage]
    F --> G[Fix environment or build]
    G --> C
```

### Separating the Smoke Gate from Deep Testing Steps

The smoke gate should run fast and produce easily understood results. Time-consuming checks or tests with many data variations belong in later stages. If smoke tests contain too many cases, the pipeline slows down and pinpointing failure causes becomes harder.

When a smoke test fails, the pipeline should:

- Save individual check results, logs, and traces before the job exits.
- Preserve the initial failure state even if retries are executed.
- Attach run ID, build, and environment to the report.
- Mark dependent jobs as blocked or prevent them from launching.
- Provide links to deployment logs and environment owner info.

Do not automatically proceed with the entire regression suite just because a smoke test step passed on retry. Apply the defined policy: which checks allow retries, which cases need investigation, and who is authorized to approve exceptions.

### Re-Running After Remediation

When the environment is fixed, re-run smoke tests on the same build if the build did not change and test conditions remain valid. If a new build was deployed or configuration changed, create a new run ID and record the new version. Do not overwrite the previous failed report, as it serves as evidence of the initial state and helps track resolution time.

If an environment failure recurs frequently, create a defect or operational ticket linked to the affected runs. This helps separate application bugs from systemic infrastructure issues.

## 8. Failure Analysis and Anomaly Handling

A failed smoke test does not automatically mean the product has a defect. Identify the failing layer and examine evidence in order from foundational conditions to the application.

| Cause Group | Symptoms | Investigation Direction |
|---|---|---|
| Wrong environment or build | URL, build, or commit mismatch | Check pipeline parameters and deployment results |
| Infrastructure/network | DNS, TLS, route, or connection failure | Check network, ingress, firewall, and platform status |
| Application | Exceptions, handling errors, or wrong responses | Cross-check application logs, traces, and commits |
| Dependencies | DB, cache, broker, or sandbox unavailable | Check service status, credentials, and version compatibility |
| Configuration | Wrong feature flag, endpoint, or locale | Compare actual configuration with approved configuration |
| Data | Missing fixtures, wrong state, or conflicts | Recreate isolated data and check seeding |
| Access permissions | Unexpected 401, 403, or denied actions | Check roles, scopes, and credential lifetimes |
| Smoke test code | Broken selector, assertion, or setup | Review test code, helpers, and UI/API changes |
| Instability | Varying outcomes under identical conditions | Collect multiple runs; inspect timeouts, synchronization, and shared resources |

### Triage Process

1. Confirm run ID, build, environment, and execution timestamp.
2. Identify the first failing test and subsequent blocked tests.
3. Read deployment logs, application logs, service responses, and traces by correlation ID.
4. Compare configuration and data against defined conditions.
5. Attempt to reproduce in a controlled run, avoiding changing multiple variables at once.
6. Classify the failure as product, environment, data, configuration, dependency, or test code.
7. Record owner, corrective action, and prerequisites to re-run.

If root cause is not yet determined, keep the appropriate `FAIL` or `BLOCKED` status and note what remains unknown. Do not flip the result to `PASS` simply because a re-run happened to succeed.

### Distinguishing Transient Errors from Flaky Tests

A brief network glitch may be handled by a retry policy, but if the same smoke test frequently flips between pass and fail, the suite may be flaky. Common causes include overly short fixed timeouts, unstable dependencies, shared data, incomplete cleanup, or tests running before services are truly ready.

To address this:

- Use meaningful wait conditions instead of merely sleeping a fixed duration.
- Create dedicated data per run and per worker.
- Control time, timezones, and external dependencies.
- Set per-step timeouts and record actual durations.
- Keep evidence from both passing and failing runs for comparison.
- Assign an owner and resolution deadline if a test must be temporarily quarantined.

Smoke tests are a critical pipeline gate and therefore require high stability. A flaky test erodes trust in the entire readiness signal and can cause the team to ignore real alerts.

## 9. Evidence and Traceability

An “environment ready” conclusion must be backed by evidence. Each run should retain at minimum:

- Run ID and start/end timestamps.
- Environment name, URL, or environment code.
- Build, commit, and versions of related services.
- Applied configuration or configuration version.
- Test list, status, and duration of each test.
- Expected and actual outcomes for failed steps.
- Logs, traces, correlation IDs, and test data entity IDs.
- Executing person or job, error resolution owner, and final decision.

For failures, store enough evidence to reproduce while filtering sensitive info. Do not put tokens, passwords, cookies, personal data, or real transaction payloads into shared screenshots and logs. If request/response inspection is needed, mask sensitive fields before saving.

Link the smoke run to the deployment run and subsequent test cycle. When a regression suite fails, analysts can determine which smoke gate the environment passed, which build was used, and which conditions had previously been confirmed.

## 10. Maintaining the Smoke Test Suite

Environments, architectures, and business flows change over time. The smoke test suite must be reviewed periodically so it continues to reflect current essential conditions.

Maintenance activities should include:

- Reviewing the test list when architecture, services, or critical flows change.
- Removing duplicate checks and keeping each test focused on one clear objective.
- Updating fixtures, accounts, and data when schemas or business rules change.
- Verifying that readiness endpoints accurately reflect ability to accept work.
- Tracking run time, flaky rate, failure causes, and block counts.
- Assigning owners to tests and critical environment dependencies.
- Auditing data cleanup, secret management, and evidence retention.
- Re-evaluating timeout thresholds based on actual data and environment goals.

Do not bloat the smoke suite by adding every regression test into it. If a condition requires extensive data, many variations, or long runtimes, place it in the appropriate suite and keep smoke tests focused on readiness confirmation.

### Useful Operational Metrics

| Metric | Meaning | How to Use |
|---|---|---|
| Smoke suite completion time | Wait time before starting deep testing | Track trends and spot tests slowing down the gate |
| First-pass smoke run success rate | Stability of deployments and environments | Analyze by build, environment, and dependency group |
| Per-test flaky rate | Reliability of the signal | Prioritize investigating tests with inconsistent results |
| Block count by cause | Sources disrupting test cycles | Identify recurring issues in infrastructure, data, or configuration |
| Time from fail to ready | Speed of environment recovery | Analyze detection, triage, and fix durations |
| Skipped/quarantined test rate | Gaps in readiness confirmation | Track owner, reason, and restoration deadline |

Read metrics in context. A high pass rate is meaningless if the smoke suite misses an essential dependency. Short runtime is not a goal either if critical conditions must be cut. Prioritize reliability and diagnosability.

## 11. Pre-Handover Environment Checklist

The responsible lead can use this checklist to confirm smoke testing is complete:

- [ ] Target environment, URL, and build confirmed.
- [ ] Deployment complete; essential services and instances ready.
- [ ] Required DNS, TLS, routes, and endpoints working.
- [ ] Mandatory dependencies reachable and compatible.
- [ ] Configuration, feature flags, and sandbox mode appropriate.
- [ ] Test accounts, roles, and access permissions valid.
- [ ] Seed data and initial states confirmed.
- [ ] Mandatory smoke flows meet expected results.
- [ ] Failed, blocked, warn, or not-run tests have reasons and owners.
- [ ] Logs, traces, run IDs, and reports retrievable; secrets protected.
- [ ] Data created by smoke tests cleaned up or flagged per policy.
- [ ] `READY_FOR_TESTING` or `NOT_READY` decision recorded and handed over.

The checklist must be tailored to the product and environment. Any non-applicable item must have its reason recorded rather than being assumed passed by default.

## 12. Operational Principles to Remember

- Define readiness conditions before running smoke tests.
- Verify from build, infrastructure, and dependencies through accounts, data, and business flows.
- Combine health/readiness probes with meaningful operations; a healthy endpoint does not prove the whole flow works.
- Keep the smoke test suite small, fast, stable, and diagnostic.
- Set clear timeouts, retries, and stop conditions; preserve initial failures too.
- Do not treat `BLOCKED`, `WARN`, or `NOT RUN` as `PASS`.
- Hand over the environment only when mandatory conditions pass or exceptions are explicitly accepted.
- Retain contextual evidence, protect secrets, and link results to the build, deployment, and test cycle.
- Maintain the smoke suite as architecture, data, and risks evolve.

Smoke testing creates a reliable control point between deployment and deep testing. When readiness criteria are clearly defined, data is isolated, and results are traceable, the team can start the test cycle under known conditions, reduce cascading failures, and focus investigation on the true cause when an environment falls short.
