# Distinguishing Assertion Failures, Setup Errors, and Tool Incidents

**Chapter:** Results and Bug Reports  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners can:

1. Distinguish assertion failures from setup errors, environment errors, and testing tool incidents.
2. Understand the meaning of PASS, FAIL, ERROR, BLOCKED, SKIPPED, and INCONCLUSIVE statuses.
3. Determine whether a test actually reached the check step or stopped beforehand.
4. Use logs, stack traces, reports, artifacts, and environment information to classify results.
5. Avoid blaming the product when the root cause lies in fixtures, configuration, dependencies, or the test runner.
6. Avoid dismissing product defects by labeling them flaky or infrastructure issues without evidence.
7. Perform systematic triage and reproduction workflows.
8. Write reports clearly stating expected, actual, run conditions, impact scope, and conclusion limits.
9. Decide when to fix tests, fix the environment, open a product defect, or conduct a controlled rerun.

## 1. Why Distinguish Failure Types Correctly?

A red test pipeline does not automatically mean the product has a defect. A test may fail because the application returned an incorrect result, but it may also fail to run because the test database did not start, credentials expired, initial data preparation failed, or the runner encountered an incident.

If every case is reported as a "product bug", the development team wastes time investigating in the wrong direction. Conversely, if every hard-to-reproduce failure is dismissed as an "environment error", real defects can be overlooked.

For example, an order creation test expects the API to return 201 and save the order in PENDING_PAYMENT status. The pipeline reports the test failed. There are at least three possibilities:

1. The API returns 500 despite a valid request and healthy database: possibly a product defect.
2. The test cannot connect to the database to seed initial data: the test never reached the target behavior; this is a setup or environment error.
3. The test runner crashes before writing results: this is a tool or execution infrastructure incident.

All three situations can make the job red, yet their handling differs. To conclude accurately, first determine how far the test ran and what evidence proves the cause.

## 2. Result Types to Distinguish

### 2.1. Assertion Failure

An assertion failure occurs when the test executed the target behavior, obtained an actual result, and the actual result did not match the expected result.

Examples:

- Expected HTTP 201, actual 500.
- Expected total amount 250,000, actual 240,000.
- Expected order to remain in PENDING_PAYMENT, actual transitioned to PAID.
- Expected no session created on wrong password, yet the system created a session.

This is direct evidence that observed behavior fails to meet test criteria. The cause may be a product defect, though test data, expected results, contracts, and the environment still need checking to be certain.

### 2.2. Setup Error

A setup error occurs before or during test preparation, preventing the test from reaching the target behavior.

Examples:

- Unable to create a test account.
- Unable to seed initial data.
- Missing required environment variables.
- Unable to load fixtures.
- Unable to create a temporary directory.
- Unable to initialize a database transaction.

A setup error may stem from test preparation code, configuration, or the environment. It does not by itself prove the product is wrong.

### 2.3. Environment Error

An environment error is a failure in the environment the test depends on:

- Test database, broker, or service unavailable.
- DNS, proxy, or firewall blocking connections.
- Provider sandbox disrupted.
- Test credentials expired or lacking permissions.
- Insufficient disk space or memory.
- Environment running the wrong runtime version or configuration.

The environment can be part of the system under test. If the test objective is to verify recovery when the database disconnects, database unavailability is an intentional test condition. However, if the test database accidentally goes down before the test starts, that is an environment error blocking the test.

### 2.4. Tool or Runner Failure

A tool failure occurs when the testing tool or orchestration component fails to function properly:

- Test runner crashes.
- Framework plugin or adapter errors out.
- Browser automation loses connection to the browser.
- Report generator cannot read results.
- Process killed by the OS or CI worker.
- Tool fails to capture screenshots or traces due to an internal error.

A tool failure can leave no reliable result even though the product was never checked. Distinguish tool errors from errors in the application the tool is observing.

### 2.5. Commonly Used Result Statuses

Status names may vary across frameworks and organizations. The table below describes common meanings; prioritize your project's official conventions.

| Status | Meaning | Common Action |
|---|---|---|
| PASS | Test executed and actual met expected | Record evidence and continue |
| FAIL | Test executed but assertion failed | Triage defect or recheck expected/test |
| ERROR | Test did not complete due to exception or execution error outside assertions | Determine setup, environment, tool, or product error |
| BLOCKED | Cannot start or continue because dependent conditions are not ready | Record blocker and responsible owner |
| SKIPPED | Test intentionally bypassed per condition or config | Record reason, ensure scope is not missed |
| INCONCLUSIVE | Ran, but evidence is insufficient to conclude | Add observations or rerun under controlled conditions |

Do not merge ERROR, BLOCKED, and FAIL into one status if the workflow needs to distinguish causes and resolution ownership.

## 3. What Does an Assertion Failure Tell Us?

An assertion failure indicates the test compared a result against a criterion. To conclude there is a defect, verify three components:

1. **Valid expected result:** expected originates from the right version of requirements, acceptance criteria, business rules, or contract.
2. **Reliable actual result:** result was gathered from the right build, environment, and data.
3. **Test matches objective:** setup, action, and assertion actually test the stated rule.

### 3.1. Example Assertion Failure Likely to Be a Defect

~~~text
Test: Reject order cancellation when order is already shipped
Precondition: Order ORD-TEST-01 in SHIPPED status
Action: Send cancel request as the order owner
Expected: HTTP 409, code ORDER_NOT_CANCELLABLE
Actual: HTTP 200, order status changes to CANCELLED
Evidence: Response body, database state, trace ID
~~~

If requirements confirm SHIPPED orders cannot be cancelled, this is strong evidence of a business-logic defect.

### 3.2. Assertion Failures Can Be Caused by Wrong Tests

For example, a test expects HTTP 400 while the API contract was updated to 422 for validation errors. The product may be working properly per the new contract; the test expectation is outdated.

Other causes:

- Fixture did not establish the right state.
- Test used the wrong tenant or account.
- Data was altered by another test.
- Test performed locale-dependent string comparison.
- Assertion checked implementation details not part of the contract.
- Test used current time while expected assumed a fixed date.

Thus, FAIL is the status of the test check; defect is a conclusion reached after verifying cause and basis.

## 4. Setup Error: The Test Never Reached Target Behavior

### 4.1. Common Setup Phases

A test may need to:

1. Read configuration.
2. Initialize client or browser.
3. Connect to database, broker, or API.
4. Create user, order, or fixtures.
5. Set up state and permissions.
6. Prepare data or files.
7. Verify preconditions.
8. Execute actions and assertions.

If an error occurs in steps 1–7, the test may not have actually checked the target behavior.

### 4.2. Setup Error Example

~~~text
Test: Allow order creation with valid cart
Setup:
  - Create test customer
  - Create test product
  - Seed inventory
Actual:
  - Seed script returns unique constraint error
  - Test stops before calling Checkout API
Result: ERROR / BLOCKED depending on convention
~~~

Do not report "Checkout API fails to create orders" because the API was never called.

### 4.3. Check Whether Setup Is Idempotent

Setup may run multiple times in CI or during retries. If data seeding creates duplicate records, subsequent runs may fail even though the product has not changed.

A good setup should:

- Use unique IDs or namespaces per test run.
- Create data safely and repeatably.
- Verify preconditions before actions.
- Clean up data within proper scope.
- Not delete another test's data.
- Explicitly log which setup step failed.

### 4.4. Setup Errors Can Point to Test Harness Defects

If a fixture builder creates invalid data per contract or cleanup deletes the wrong records, that is a defect in the test code/harness. It still needs fixing, but must not be misattributed to the application under test.

## 5. Environment Error: Checking Execution Conditions

### 5.1. Environment Information to Collect

- Environment name and endpoint.
- Application build/version.
- Runtime and OS.
- Database, broker, or dependent service versions when relevant.
- Health check status.
- Network/DNS/proxy.
- Credential references and permissions, without logging secrets.
- Relevant feature flags and configuration.
- Execution time, timezone, and locale.
- CPU, memory, and disk resources if there are signs of exhaustion.

### 5.2. Environment Error Example

~~~text
Test: Send payment request to sandbox
Precondition: Payment sandbox must be reachable
Actual:
  - DNS lookup fails for sandbox hostname
  - No HTTP response
  - Payment adapter has not received a response from provider
Result: BLOCKED / ERROR
~~~

The test has not proven whether response mapping logic is right or wrong. Restore DNS/endpoint and rerun; if you want to test DNS failure handling, design a dedicated fault-injection test.

### 5.3. Distinguish Intentional Test Conditions from Unintended Incidents

Disconnection can be:

- **Test condition:** test intentionally cuts network to check timeout/fallback.
- **Environment incident:** CI network drops before the test starts.

The same technical symptom carries different meanings depending on objective and timing. Test reports must record whether the condition was intentionally induced or occurred unexpectedly.

## 6. Tool Failure and Runner Failure

### 6.1. Common Signs

- No test result, yet process terminated abnormally.
- Runner cannot initialize browser or driver.
- Framework reports plugin, reporter, or serializer error.
- Worker killed due to out-of-memory.
- Test process loses connection with coordinator.
- Final report does not match test execution logs.

### 6.2. Tool Failure Does Not Rule Out Product Defects

A tool failure can occur alongside an application error. For example, browser automation crashes after a page hangs. Preserve evidence prior to the crash and determine whether the page hang is product behavior or caused by the browser/driver.

### 6.3. Check the Tool Independently

When possible:

- Run a minimal test verifying runner/browser functionality.
- Check browser and driver version compatibility.
- Inspect process logs and exit codes.
- Compare results on another worker or stable environment.
- Check whether the reporter dropped results.

Do not change multiple tool versions at once, as it becomes hard to tell which change had an effect.

### 6.4. Distinguish Test Timeout from Runner Timeout

- Test timeout: a single test's time limit is exceeded.
- Runner/job timeout: the entire process or job is stopped by CI.
- Request timeout: a call to a dependency exceeds its limit.

These three timeout types can have different causes and remedies. Reports should specify which layer timed out and when.

## 7. Triage Workflow: From Red Result to Root Cause

Triage is the process of classifying, collecting evidence, and deciding next steps. Do not start by guessing which team is responsible.

### 7.1. Recommended Workflow

~~~mermaid
flowchart TD
    A["Receive non-passing test result"] --> B["Did the test start and reach the action?"]
    B -->|No| C["Check setup, environment, and runner"]
    C --> D["Classify setup/environment/tool failure"]
    B -->|Yes| E["Was the assertion executed?"]
    E -->|No| C
    E -->|Yes| F["Is expected grounded and right version?"]
    F -->|No| G["Fix test/requirement mapping"]
    F -->|Yes| H["Was actual collected reliably?"]
    H -->|No| I["INCONCLUSIVE: add evidence"]
    H -->|Yes| J["Compare actual with expected and state"]
    J --> K["Verify defect or classify other cause"]
~~~

### 7.2. Step 1: Identify the Stopping Point

Read logs and reports to find out whether the test stopped at:

- Discovery/collection.
- Configuration.
- Setup/fixture.
- Browser/app startup.
- Action.
- Assertion.
- Teardown.
- Report generation.

The stopping point helps isolate the area. A teardown error after an assertion already PASSED must be logged separately, not automatically interpreted as an assertion failure.

### 7.3. Step 2: Check Expected Results

Confirm the applicable requirement, contract, and version. If expected is outdated, update the test after confirmation from the business or technical owner.

### 7.4. Step 3: Collect Actual and Evidence

Keep:

- Request/response.
- Assertion message.
- Screenshots or video when appropriate.
- Logs, traces, and correlation IDs.
- Data state before/after.
- Build, environment, and configuration.
- Seed/input if the test uses random data.

### 7.5. Step 4: Controlled Reproduction

Rerun with the same build, input, and configuration. Change one factor at a time if needed to isolate the cause. Clearly record which run is the original and which is the replay.

### 7.6. Step 5: Classify and Hand Off

Choose one primary cause category, optionally noting contributing factors:

- Product defect.
- Test code/fixture defect.
- Setup/configuration error.
- Environment/dependency failure.
- Tool/runner failure.
- Requirement/expected mismatch.
- Inconclusive/insufficient evidence.

Assign to the right owner with evidence, reproduction steps, and next actions.

## 8. Distinguishing Flaky Tests from Product Defects

A flaky test is a test with unstable results under supposedly equivalent conditions. Flaky describes result instability, not root cause.

### 8.1. Common Causes

- Race conditions in the product.
- Test timing dependencies or fixed sleeps.
- Shared data across tests.
- Execution order affecting state.
- Unstable network or external services.
- Unstable UI selectors.
- Incomplete cleanup.
- Unsaved random inputs.

### 8.2. How to Investigate

1. Preserve the original failure.
2. Record build, worker, seed, and input.
3. Replay under the same conditions.
4. Run on another worker if comparison is needed.
5. Check ordering and concurrency.
6. Separate test harness from application.
7. Do not auto-retry endlessly just to make the job green.

### 8.3. Retries Are Not a Fix for Flakiness

Retries may help identify instability or temporarily reduce pipeline noise, but they do not eliminate the cause. If retries are used, record the count, per-attempt results, and final status under a transparent policy.

### 8.4. Flakiness Can Hide Real Defects

If a race condition in the application only occurs under high load, the test might FAIL once in ten runs. Do not dismiss it because the other nine runs PASSED. Keep the failure and find the trigger condition.

## 9. Reading Test Reports and Logs Systematically

### 9.1. Read from Overview to Detail

1. Total tests and status counts.
2. Which tests are FAIL, ERROR, BLOCKED, or SKIPPED.
3. Start/end timestamps and duration.
4. First relevant failure message.
5. Stack trace and test location.
6. How far setup/action/assertion ran.
7. Application logs and traces.
8. Artifacts such as screenshots, HAR, video, or input records.

Do not read only the last line of the job. The last line may be a reporter or teardown error, while the initial cause appeared earlier.

### 9.2. Find the Root Error Rather Than Cascading Errors

A database connection error can cause a cascade of later errors:

- Fixture cannot be created.
- API cannot find data.
- Assertion receives 404.
- Teardown cannot delete records.

The first error may be the root cause; subsequent errors are consequences. Reconstruct the event sequence and avoid opening multiple product defects from a single environment incident.

### 9.3. Correlate Timestamps and Correlation IDs

When a test calls multiple services, use correlation IDs to stitch logs together. Compare timestamps of the test action, request leaving client, response, and event processing. Ensure timezones and clock skew are understood properly.

## 10. Classification Examples Across Scenarios

| Scenario | How Far Did the Test Run? | Initial Classification | Required Evidence |
|---|---|---|---|
| API returns 500 instead of 201 for valid request | Called API and assertion ran | FAIL, possibly product defect | Request, response, logs, trace, expected |
| Cannot create fixture due to missing env var | Stopped at setup | ERROR/BLOCKED | Missing config key, setup log |
| Test database unreachable | Did not reach action | BLOCKED/environment | Health check, connection error |
| Browser driver crashes before opening page | Did not run UI action | ERROR/tool failure | Driver log, version, exit code |
| API returns 422, test expects 400 per old contract | Assertion ran | FAIL due to stale expected/test | Contract version and test history |
| Test fails only when run in parallel | Likely ran action | Flaky; needs investigation | Worker, shared data, trace, schedule |
| Teardown fails to delete fixture after test PASS | Assertion passed, cleanup failed | Post-test ERROR or teardown failure | Separate assertion result and cleanup log |
| Screenshot not saved even though API assertion PASS | Behavior may have passed | Tool/artifact failure | Test result, screenshot tool log |
| Timeout when test intentionally disconnects network | Fault injection executed | PASS if expected timeout/fallback met | Fault setup, actual state, logs |

Initial classification may change after investigation. Record confidence level and remaining unknowns.

## 11. Practice Example: Investigating a Failed Order Creation Test

### 11.1. Initial Result

~~~text
Test ID: ORDER-CREATE-01
Name: Create order when cart is valid and product has sufficient stock
Expected: HTTP 201, order status = PENDING_PAYMENT
Actual: Setup failed before request
Runner result: ERROR
~~~

### 11.2. Evidence

~~~text
Setup step: seedProductInventory
Error: database connection refused
API request: not sent
Assertion: not executed
Database health check: unhealthy
~~~

### 11.3. Analysis

The test did not send the order creation request and did not execute assertions. Therefore, there is no evidence about Checkout API behavior. The immediate cause is test database unavailability during setup.

### 11.4. Actions

1. Report BLOCKED or ERROR per convention, classified as environment/setup.
2. Hand off to the environment owner to check the database.
3. Preserve logs and run ID.
4. After the environment recovers, rerun the test with the same build and fixture.
5. If the test subsequently sends the request and the API returns an incorrect result, open a new investigation based on the new actual result.

Do not create a defect "Checkout API fails to create orders" from this run because the API was never called.

## 12. Practice Example: A Genuine Assertion Failure

### 12.1. Result

~~~text
Test ID: ORDER-CANCEL-04
Precondition: order status = SHIPPED
Action: POST /orders/ORD-TEST-04/cancel
Expected: HTTP 409, code ORDER_NOT_CANCELLABLE
Actual: HTTP 200, status = CANCELLED
Assertion: failed
~~~

### 12.2. Verification

- Current requirements confirm SHIPPED orders cannot be cancelled.
- Fixture verified SHIPPED status before the action.
- Request was sent to the right build and endpoint.
- Both response and database show status CANCELLED.
- No feature flag permits this exception.

### 12.3. Conclusion

This is strong enough evidence to open a product defect: the system permits a state transition that violates business rules. The report must state impact, conditions, actual, expected, and relevant data.

## 13. Writing Reports Tailored to the Issue Type

Do not use a product defect template for every test error. Content must fit the cause.

### 13.1. Reporting an Assertion Failure

~~~text
Title: Shipped orders can still transition to CANCELLED

Environment:
  - Build: <build-id>
  - Environment: <test-env>

Precondition:
  - Order status = SHIPPED
  - Requester is order owner

Steps:
  1. Send order cancellation request.

Expected:
  - HTTP 409
  - Code ORDER_NOT_CANCELLABLE
  - Order remains in SHIPPED status

Actual:
  - HTTP 200
  - Order transitions to CANCELLED

Evidence:
  - Masked request/response
  - Order reference
  - Correlation ID
  - Logs/traces

Impact:
  - Order status violates business rules.
~~~

### 13.2. Reporting a Setup/Environment Error

~~~text
Title: Order creation test blocked because test database is unavailable

Test:
  - ORDER-CREATE-01

Failure point:
  - seedProductInventory

Actual:
  - Connection refused
  - API request not sent
  - Assertion not executed

Evidence:
  - Health check
  - Setup log
  - CI run ID

Next action:
  - Restore test database and replay test.

Product conclusion:
  - No conclusion on Checkout API yet.
~~~

### 13.3. Reporting a Tool Failure

~~~text
Title: Browser runner stopped before completing UI test

Test:
  - COURSE-REGISTRATION-E2E-02

Failure point:
  - Browser startup

Actual:
  - Driver process exited unexpectedly
  - UI action not executed

Evidence:
  - Runner log
  - Browser/driver version
  - Process exit code

Next action:
  - Check compatibility and runner worker.

Product conclusion:
  - No evidence yet on UI behavior.
~~~

## 14. How to Decide Whether to Rerun?

Rerunning can be useful, but requires a clear objective.

### 14.1. When to Rerun

- Environment has been restored.
- Credentials or configuration have been fixed.
- Tool/runner has been verified.
- Need to check failure reproducibility.
- Test setup changed and needs confirmation.

### 14.2. When Not to Rerun Just to Get a PASS

- Assertion failure with clear evidence.
- Failure could cause data loss or side effects.
- Test may have created real transactions.
- Root cause has not been saved yet.
- Retry may alter state, making the original bug irreproducible.

### 14.3. Recording Multiple Runs

If rerunning:

- Keep the first run's run ID.
- Record each run and its conditions.
- Do not overwrite the original failure report.
- State the retry reason.
- Distinguish replaying the same input from running a new input.
- Record the final result and confidence level.

### 14.4. Final Status Must Be Transparent

A policy may allow a test to succeed on retry while still logging a flaky event. Do not turn "PASS after retry" into "PASS on first run". Follow agreed quality gate calculations.

## 15. Separating Product Bugs, Test Bugs, and Environment Bugs

A result may have multiple contributing factors. Distinguish immediate causes from root causes.

| Category | Example | Typically Appropriate Owner |
|---|---|---|
| Product defect | Incorrect state transition logic | Product development team |
| Test defect | Wrong assertion, wrong fixture builder | Testing team or test author |
| Test data/setup defect | Seed script creates invalid data | Test harness/data owner |
| Environment issue | Test database down, DNS failure | Platform/environment team |
| Tool/runner issue | Browser driver crash, reporter error | CI/tooling owner |
| Requirement/contract issue | Unclear or changed expected result | Product/BA/API owner |
| Dependency issue | Provider sandbox failure | Integration/partner owner |

This table only suggests assignment. In an organization, specific responsibility follows agreed ownership.

### 15.1. An Error May Have Linked Causes

For example, a test fixture cannot create a user because the seed API changed its contract and the test harness has not updated yet. Causes may involve both the API change and test maintenance. Document the causal chain instead of picking just one generic label.

### 15.2. Do Not Blame Individuals

The goal of triage is to identify what system, test, or environment needs fixing. Reports should describe evidence and conditions, without speculating about an individual's competence or carelessness.

## 16. Anti-Patterns in Classifying Results

| Poor Practice | Consequence | Improvement |
|---|---|---|
| Opening product bugs for every red job | Misrouted triage | Check stopping point and assertions first |
| Labeling every unstable failure flaky | Masks races/defects | Store failure and investigate conditions |
| Merging ERROR and FAIL | Loses whether test reached assertions | Use separate statuses |
| Reading only the last line of CI | Misses root cause | Read logs along the timeline |
| Retrying repeatedly and discarding fails | Loses evidence | Keep all runs and retry reasons |
| Omitting build/environment | Cannot reproduce | Record execution metadata |
| Disabling failing tests without reason | Coverage loss | Record owner, reason, deadline, and scope |
| Blaming setup errors on an uncalled API | Unsupported conclusion | Explicitly note action/assertion did not run |
| Logging secrets in reports | Data leakage | Mask and minimize artifacts |
| Counting all ERRORs as defects | Distorts product quality metrics | Classify by cause |

## 17. Checklist for Triaging a Non-Passing Result

### Determine Execution Scope

- [ ] Was the test discovered and started?
- [ ] Did setup/fixtures complete?
- [ ] Was the target action sent/executed?
- [ ] Did the assertion run?
- [ ] Did teardown/reporting raise a separate error?

### Verify Expected and Actual

- [ ] Expected is based on the right version of requirements/contracts.
- [ ] Data and preconditions are valid.
- [ ] Actual was collected from the right build and environment.
- [ ] Data state before/after was checked when needed.
- [ ] Evidence includes appropriate correlation IDs, requests, or artifacts.

### Classification

- [ ] Assertion failure.
- [ ] Test/setup error.
- [ ] Environment/dependency error.
- [ ] Tool/runner failure.
- [ ] Requirement/expected mismatch.
- [ ] Flaky or concurrency issue needing investigation.
- [ ] Inconclusive due to missing evidence.

### Reporting and Follow-Up

- [ ] Record expected, actual, and failure point.
- [ ] Preserve run ID and original evidence.
- [ ] Do not include secrets or sensitive data.
- [ ] Route to the appropriate owner.
- [ ] If retried, log all runs and reasons.
- [ ] Do not claim a defect when the test never executed the target behavior.

## 18. Practice Exercises

### Exercise 1 — Classifying Pre-Assertion Failures

**Scenario:** A login test cannot create a user fixture because the seed API returns 503. The test has not sent the login request.

Choose a status and state the conclusion.

**Answer Hints:**

ERROR or BLOCKED depending on convention. This is a setup/dependency/environment failure. There is no evidence about the login feature because the login request was never sent. Save the seed response, health status, and run ID; restore the dependency and rerun.

### Exercise 2 — Assertion or Outdated Expected?

**Scenario:** A test expects 400 for a validation error. The API returns 422 and the response body has code INVALID_QUANTITY. The newly approved contract uses 422.

Is this a product defect?

**Answer Hints:**

No evidence of a product defect. The test's expected result is outdated relative to the current contract. Update the test after verifying the contract version and keep assertions for error code, schema, and postconditions.

### Exercise 3 — Runner Crash After Action

**Scenario:** The browser runner crashes after clicking the pay button but before saving a screenshot. It is unknown whether the request reached the server.

Describe how to handle this.

**Answer Hints:**

Do not immediately conclude product PASS or FAIL. Look for correlation IDs, server logs, payment sandbox transactions, and browser/network traces. Classify as a tool failure with an undetermined business state; if evidence is insufficient, record INCONCLUSIVE. Do not blindly retry if it could create duplicate transactions.

### Exercise 4 — Test Fails Once in Multiple Runs

**Scenario:** An order state transition test fails only when run in parallel with a refund test.

List hypotheses to check.

**Answer Hints:**

- Both tests share an order or fixture.
- Cleanup from one test affects the other.
- There is a race condition in state transitions.
- Isolation/transactions are improper.
- Async events arrive out of order.
- Tests share global state or a shared clock.

Save worker, event order, data, traces, and run ID; try running in isolation to compare, but do not treat a single isolated PASS as proof disproving a defect.

## 19. Self-Check Questions

**Question 1.** How does an assertion failure differ from a setup error?  
**Answer:** An assertion failure occurs after the test executes the behavior and compares actual with expected; a setup error prevents the test from preparing conditions to reach the target behavior.

**Question 2.** Does a red CI job always prove the product has a defect?  
**Answer:** No. It could be a test, environment, dependency, tool, or reporter error.

**Question 3.** Why is it necessary to record whether a test sent the request?  
**Answer:** So we do not draw conclusions about an API or feature when the target behavior was never actually executed.

**Question 4.** Is "flaky" a root cause or a symptom description?  
**Answer:** Flaky describes unstable results; root causes may be race conditions, shared data, environment issues, or test harness bugs.

**Question 5.** When should INCONCLUSIVE be recorded?  
**Answer:** When partial evidence exists but is insufficient to conclude, such as being unable to determine whether a transaction processed after a timeout.

**Question 6.** Why should you not read only the last line of a CI log?  
**Answer:** The final error may be a consequence of an earlier error; follow the timeline to find the first cause.

**Question 7.** Does a successful retry erase the initial failure?  
**Answer:** No. Keep the original run, record the retry reason, and investigate the instability.

## Key Takeaways

A non-passing test result can be an assertion failure, setup error, environment/dependency failure, or tool/runner failure. The critical distinction is whether the test executed the target behavior and whether assertions ran. FAIL describes the test outcome; a defect is a conclusion to be verified using requirements, actual results, and evidence.

Triage along the timeline: identify the stopping point, verify preconditions, confirm expected results, collect actual results, compare states, and replay under control. Keep logs, traces, run IDs, and artifacts; distinguish root errors from cascading errors. Do not blame the product when the API was never called, and do not ignore failures just because a subsequent run PASSED. Report the exact issue type, confidence level, conclusion limits, and next actions so the team addresses the right cause.
