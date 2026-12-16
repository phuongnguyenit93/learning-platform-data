# Smoke Testing and Quick Build Usability Checks

> **Chapter: Run Purposes** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> After building or deploying a new version, the team needs to know whether the build is stable enough to continue testing. **Smoke testing** runs a brief check on critical features and paths to catch severe defects that would prevent deeper testing from proceeding. **Quick build usability checks** add a practical perspective: can the application start up, sign in, navigate, and complete a core task? This is an initial gate check, not a conclusion that the entire product meets quality standards or is ready for release.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain smoke testing and the purpose of a quick check after a build/deployment.
2. Distinguish smoke testing from sanity testing, regression testing, build verification testing, and acceptance testing.
3. Select valuable minimal functions, flows, and conditions for a smoke suite.
4. Prepare the build, environment, data, and dependencies before running checks.
5. Design manual or automated smoke tests with clear expected results and postconditions.
6. Decide whether to continue testing, reject the build, or pause because the environment is not ready.
7. Record evidence, defects, and run limitations so others can reproduce and make decisions.

## 2. What Is Smoke Testing?

**Smoke testing** is a quick check of a build or deployed version using a selective set of cases focused on core features and major risks. Its purpose is to answer the question:

> **Does this build work well enough for the team to continue deeper testing?**

Smoke tests typically share these characteristics:

- **Broad coverage at the main-flow level with shallow depth:** checks essential features rather than all boundary cases.
- **Short execution time:** helps detect broken builds or misconfigurations early.
- **Focus on blocking defects:** application fails to start, login fails, main features are inaccessible, core data is not saved.
- **Repeatable:** typically run after every significant build, deployment to a test environment, or major configuration change.
- **Decision-supporting results:** continue testing, return the build for fixes, or investigate the environment.

Naming and granularity may differ across organizations. Some teams use the term *build verification test (BVT)* for the check set verifying a build meets basic criteria to proceed. Teams should agree on internal definitions and quality gates rather than debating names alone.

### 2.1. Smoke Testing Is Not Comprehensive Testing

An e-commerce application might have hundreds of screens, multiple payment methods, devices, roles, and order statuses. A smoke test might only check:

1. The application starts and the main page loads.
2. A test user signs in with a valid account.
3. A product page can be searched and opened.
4. A product can be added to the cart.
5. Checkout confirmation can be reached via the payment sandbox.
6. A test order is created and shows the expected status.

This set does not prove all payment methods, discount codes, permissions, high-load performance, security, or boundary values are correct. It simply catches major blocking defects early before investing time in deeper tests.

## 3. Distinguishing Smoke, Sanity, Regression, and Acceptance Testing

These terms are sometimes used differently across teams and organizations. The table below describes a practical distinction; projects should document the definitions they apply.

| Activity | Primary Purpose | Typical Scope | Typical Timing |
| --- | --- | --- | --- |
| **Smoke testing** | Determine whether a build works well enough for further testing | A few core features/flows, blocking defects | After a new build or deployment |
| **Build verification testing (BVT)** | Verify an artifact/build meets basic pipeline criteria | Startup, health, config, core tests | In CI/CD or post-deployment |
| **Sanity testing** | Quickly check a specific area after a minor change or bug fix | Narrower, focused on recently changed feature and related areas | After a fix or scoped change |
| **Regression testing** | Detect unintended side effects caused by changes | Tests related to impacted areas, potentially broad | After fixes, refactoring, feature additions |
| **Acceptance testing** | Confirm the solution meets user needs and acceptance criteria | Tasks/business workflows and handover conditions | Before sign-off, pilot, or release |
| **Exploratory testing** | Explore behaviors, risks, and previously undocumented scenarios | Flexible based on observation and hypotheses | While investigating features or risks |

### 3.1. Illustrative Distinction Example

After the team deploys a new build:

- Running checks for login, product search, and creating a test order to decide whether deeper testing can start: **smoke testing**.
- After fixing a discount-code bug, quickly checking scenarios directly related to the code: **sanity testing** (in that team's terminology).
- Re-running test suites for cart, totals, payment, and refunds that might be impacted: **regression testing**.
- Having sales staff execute order creation and exception handling per approved criteria: **acceptance/UAT**.

Smoke tests may be part of a regression suite or BVT pipeline, yet their objective and scope still need distinction. Passing smoke tests does not mean regression has passed; passing regression does not by itself prove users accept the workflow.

## 4. Goals and Limitations of Quick Checks

### 4.1. What Smoke Testing Should Detect

- Build fails to install, fails to start, or crashes immediately on launch.
- Key services are unhealthy or core endpoints do not respond.
- Configuration errors prevent the app from connecting to databases or mandatory dependencies.
- Users cannot sign in or are redirected incorrectly.
- A core business flow cannot be completed at a basic level.
- Critical data is not persisted or displayed status is severely wrong.
- Error messages or access permissions block users from performing main tasks.

### 4.2. What Should Not Be Expected from Smoke Testing

- Coverage of all requirements, code branches, or data combinations.
- Replacing detailed functional, security, performance, and accessibility testing.
- Proving zero defects remain.
- Confirming all partner systems behave like production if only sandboxes/mocks are used.
- Replacing UAT or release decisions by authorized stakeholders.
- Automatically confirming a test environment is defect-free just because an endpoint returns HTTP 200.

A good smoke suite helps the team avoid deep testing on a broken build. However, if the suite is too small or only checks the homepage, it can report green even when core functionality is broken. Selection must be based on risk and build objectives.

## 5. When Should Smoke Tests Be Run?

Smoke testing is typically performed after changes that can affect basic operability:

| Event | Why Is a Quick Check Needed? |
| --- | --- |
| New build from CI | Verify the artifact can run and essential paths are intact |
| Deploy to QA/staging | Verify configuration, environment variables, secrets, and dependencies are correct |
| Config or feature flag update | Catch changes that accidentally disable features or break startup |
| Library/runtime upgrade | Quickly check compatibility and core operation |
| Critical bug fix/hotfix | Confirm the fix did not break essential flows |
| Schema or migration change | Verify app startup and basic data read/write |
| Environment recovery after incident | Confirm required services and data are operational |

It is not always necessary to run the full smoke suite after documentation-only changes or changes not affecting artifacts. Teams can select a reduced set based on change scope, provided rules and rationales are clear.

## 6. Designing a Valuable Smoke Suite

A smoke suite should be small yet capable of catching defects that would make deeper testing wasteful. It can be designed in six steps.

### Step 1 — Identify the Build's Objective

Ask:

- Which changes was this build created to test?
- Which features must the team confirm still work?
- Were there infrastructure, dependency, schema, or config changes?
- Which severe risks could block testing?

### Step 2 — Select Critical Paths

Prioritize:

- Application startup and health checks.
- Basic authentication and authorization.
- Navigation to primary features.
- Performing an action that produces an observable outcome.
- Reading back saved state.
- Handling a basic error case if it is an essential path.

Do not pick tests merely because they are easy to automate. A rarely used feature that halts the entire business if broken may belong in the smoke suite.

### Step 3 — Set Clear Pass Conditions

Each smoke test should specify:

- Specific build and environment.
- Reproducible preconditions and data.
- Primary action.
- Observable expected result.
- Reasonable wait time or agreed timeout.
- Postconditions, e.g., test order saved with expected status.

"Page shows no errors" or "API returns 200" is usually not enough. Verify minimal business outcomes and critical data where applicable.

### Step 4 — Keep Execution Time Short

Smoke tests usually favor:

- Minimal data and pre-prepared accounts.
- API or service-level checks for most stable verifications.
- Selected UI checks for critical flows where APIs cannot fully represent the experience.
- Avoiding long waits, unnecessary external dependencies, or complex data setups.
- Cleaning up data post-test so runs stay repeatable.

There is no universal time threshold for every system. Teams should agree on runtime targets based on pipeline speed and environment complexity.

### Step 5 — Control Dependencies

Document which services are real and which use sandboxes, mocks, or simulators. If the payment gateway uses a sandbox, results only prove the sandbox flow under tested configuration. Never report that production payment has been verified.

### Step 6 — Define Post-Run Decisions

- **Pass:** the build is eligible to proceed to deeper tests within the defined scope.
- **Fail:** a blocking product/build defect occurred; log a defect or return the build for fixing.
- **Blocked:** unable to conclude because environment, data, permissions, or dependencies are unavailable.
- **Not run:** test was not executed; do not count as pass.

## 7. Example Smoke Suite for an E-Commerce Application

Suppose a new build updates the shopping cart page and total-price calculation. The team wants to confirm the application works well enough for testers to begin detailed testing.

### 7.1. Smoke Test Scope

**In scope**

- Application and core APIs start up.
- Test user signs in.
- Product listing and detail pages load.
- A product can be added to the cart.
- Basic total price is displayed.
- A test order can be created via payment sandbox and its status read back.

**Out of scope**

- All discount codes and promotional rules.
- High-load testing and in-depth security testing.
- Reconciliation with banks or production payment gateways.
- All devices/browsers and refund flows.

### 7.2. Sample Smoke Test Cases

| Test ID | Preconditions | Action | Expected Result | Risk Checked |
| --- | --- | --- | --- | --- |
| SMK-01 | Build deployed, health endpoint configured | Call health check | Application reports ready status per contract | Service fails to start or required dependency fails |
| SMK-02 | Valid test account | Sign in | Valid session created, user enters main page | Authentication or session is broken |
| SMK-03 | Active test product exists | Open product list and details | Basic data loads, no blocking errors | Catalog API or navigation broken |
| SMK-04 | User signed in | Add one product to cart | Cart displays right product and quantity | Cart feature non-functional |
| SMK-05 | Cart has one product | Open checkout confirmation step | Total price and basic order info displayed | Calculation bug or data not passed |
| SMK-06 | Payment sandbox ready | Create test order and complete sandbox flow | Order created, status reflects sandbox outcome | Core flow is blocked |
| SMK-07 | Order ID from SMK-06 | Look up the order | Order exists and core data is consistent | API reports success but data is not persisted |

This is an illustrative set. A real project must replace endpoints, roles, statuses, data, and criteria with approved contracts. If creating orders or transactions is not permitted in the smoke environment, use sandboxes and safe test-data mechanisms.

### 7.3. Why Not Just Check the Homepage?

The homepage can load while:

- Login returns errors because the session store is down.
- Product APIs are unreachable.
- The cart does not persist data.
- Checkout does not create orders.
- The database is readable but not writable.

A smoke suite should traverse **a sufficiently representative business slice** to detect critical blockers. You do not need to test every case; you need to check a few essential connection points.

## 8. Quick Build Usability Checks

Smoke tests usually emphasize technical operability and core paths. Quick usability checks add the perspective of **whether a user can start and complete a basic task**.

This is not a full usability study. A short check can catch obvious blockers before organizing a deeper user-experience evaluation.

### 8.1. Questions to Observe

- Can the user open the app and recognize which screen they are on?
- Can they find the main feature from the navigation?
- Are labels, buttons, and messages clear enough to know the next action?
- Can a core task be completed without hitting a blocker?
- When invalid data is entered, does the message explain the issue and how to resolve it?
- After an action, can the user tell whether the status was saved/succeeded?
- Is any content clipped, obscured, or inoperable on the target device configuration?

### 8.2. Example Quick Usability Check

Assign the task:

> "Find an available product, add one unit to the cart, and tell me the total amount before confirming the order."

Quick observation:

| Observation Point | Pass Signal for Quick Check | Signal Needing Investigation |
| --- | --- | --- |
| Finding the feature | User recognizes how to search for products | Cannot see search box or categories |
| Recognizing state | Cart displays added quantity | Unclear whether product was added |
| Understanding total | Total label and currency unit are clear | Cannot tell item subtotal, fees, and discounts apart |
| Proceeding | Can reach next step with valid data | Button obscured or action unresponsive |
| Error handling | Message states the problem and next step | Shows only "An error occurred" with no guidance |

If the user completes the task, it is only an initial signal within the tested context and participant count. It cannot be extrapolated to conclude the product is easy to use for all user groups. Accessibility, overall UX, and satisfaction issues require more appropriate evaluation activities.

### 8.3. Combining Technical Checks and Task Checks

A build might pass health checks while users cannot locate the start button. Conversely, the UI might look functional while actions fail to persist. Therefore:

- Technical checks verify that the app, APIs, and core data function.
- Task checks verify that a user can execute a representative action and understand the result.
- When either fails, clearly record whether it is a technical defect, a content/UX issue, or a missing requirement basis.

## 9. Pre-Run Preparation

Smoke tests are fast yet still require preparation to avoid false conclusions from environment or data issues.

### 9.1. Verify the Build

Record:

- Build number, commit, or artifact ID.
- Application/API version and build timestamp.
- Deployed environment.
- Key feature flags and configurations.
- Migration/schema version if applicable.

Do not test one build and report results against another. If a redeployment occurs while smoke testing is underway, identify which test run belongs to which artifact.

### 9.2. Verify Environment and Dependencies

Check:

- Application has started and health checks pass per contract.
- Database, cache, queue, and mandatory services are ready.
- Endpoints, DNS, certificates, permissions, and secrets are accurate.
- Sandboxes or simulators are reachable.
- Logs, traces, and monitoring are sufficient to investigate if a test fails.

If an external dependency is under maintenance, record a blocked status or adjust scope with approval. Do not skip the dependency and report the full smoke flow as passed.

### 9.3. Prepare Data and Accounts

- Test accounts with appropriate roles and permissions.
- Sample products, orders, or data in a known state.
- Data does not conflict with other test runs.
- Reset or cleanup mechanisms are available.
- Do not use real customer data or unnecessary secrets.
- Record identifiers clearly to look up logs and records after the run.

## 10. Smoke Test Execution Workflow and Build Decisions

```mermaid
flowchart TD
    A["Receive new build / deployment"] --> B["Record build ID, environment, configuration"]
    B --> C["Check environment and dependencies"]
    C --> D{"Environment ready?"}
    D -->|"No"| X["Blocked: notify environment owner"]
    D -->|"Yes"| E["Run selected smoke suite"]
    E --> F["Record actual, logs, timestamp, and evidence"]
    F --> G{"Any test failed?"}
    G -->|"Yes"| H["Triage: build, app, data, or environment issue"]
    H --> I["Log defect or environment issue"]
    I --> J["Return build / fix / redeploy"]
    J --> B
    G -->|"No"| K["Confirm smoke pass within scope"]
    K --> L["Begin deeper testing"]
```

### Step 1 — Receive and Identify the Build

Ensure the team knows the exact artifact to test. If the build ID is missing or the environment is unclear, pause to verify before producing a report.

### Step 2 — Check the Environment

Verify services, accounts, data, and dependencies. If the environment is not ready, record **blocked**; do not conclude the product failed just because the test server is shut down.

### Step 3 — Run High-Priority Tests

Execute in order from startup/health checks to core business flows. If the first test uncovers a blocking failure, the team can halt dependent tests to save time.

### Step 4 — Record Evidence

Each test run should record:

- Test ID and objective.
- Build, environment, configuration.
- Data/preconditions.
- Execution timestamp and steps.
- Expected result and actual result.
- Pass/fail/blocked/not run.
- Logs, trace IDs, screenshots, or necessary records.

### Step 5 — Classify Results and Triage

Determine whether a failure belongs to the application, build, configuration, data, dependencies, or test script. Collaborate with developers and operations when investigating. Do not automatically blame every failure on the application, nor ignore hard-to-reproduce failures.

### Step 6 — Decide to Proceed or Return the Build

A smoke pass allows deeper testing to begin within the defined scope. A smoke fail on a blocking feature usually leads to rejecting or pausing the build. If blocked by the environment, assign an owner and resolution deadline.

## 11. Entry and Exit Criteria

### 11.1. Entry Criteria

- Identified build/artifact is available.
- Build is deployed to the right environment.
- Required environment and dependencies are ready.
- Test accounts, permissions, and data are prepared.
- Smoke suite is versioned with clear expected results.
- Means to collect logs/evidence and contacts for issues are established.

### 11.2. Exit Criteria

- Mandatory smoke tests have been executed or have documented reasons for not running.
- No blocking failures remain within the defined smoke scope, or a formal disposition decision exists per process.
- Defects/environment issues are logged with owners.
- Build, environment, results, and evidence are saved.
- Limitations and untested areas are explicitly stated.
- A decision to proceed with deeper testing or return the build is made.

**Do not set exit criteria simply as "all tests green"** if tests were not run, skipped, or scope is too narrow. State the denominator: how many mandatory tests, and how many passed, failed, blocked, and not run.

## 12. Automating the Smoke Suite

Smoke tests are often strong candidates for automation because they must run quickly and repeatedly across builds. However, automation only adds value when tests are stable, have clear oracles, and avoid unintended side effects.

### 12.1. Selecting Suitable Tests

Prioritize automating:

- Health/readiness checks.
- Basic authentication and data retrieval APIs.
- A test-data creation flow with cleanup.
- Post-action persisted state checks.
- Core contract checks between services.

Keep some selective manual or automated UI checks to confirm the application is actually usable. Avoid putting too many brittle UI interactions into the smoke suite if API checks already provide stable evidence for backend logic.

### 12.2. Conceptual Pipeline Example

```yaml
stages:
  - build
  - deploy_test
  - smoke
  - deeper_tests

smoke:
  stage: smoke
  script:
    - check_health_endpoint
    - verify_test_login
    - verify_catalog_read
    - verify_create_test_order
  rules:
    - if: build_deployed_to_test
```

This is illustrative pseudoconfiguration, not valid syntax for a specific CI provider. In a real pipeline, replace commands with scripts, jobs, and conditions matching your tool; ensure safe test data and cleanup even when jobs fail.

### 12.3. Python API Check Example

```python
import requests


def check_health(base_url: str) -> None:
    response = requests.get(
        f"{base_url}/health/ready",
        timeout=5,
    )
    response.raise_for_status()

    payload = response.json()
    assert payload.get("status") == "ready"
```

This example only illustrates checking a readiness endpoint. The `/health/ready` path and `status` field must match the real contract. Health endpoints should be designed to reflect appropriate mandatory dependencies; if they only check that the process is alive, they may report healthy even when the app cannot handle business requests.

### 12.4. Avoiding Flaky Smoke Tests

An unstable smoke test can undermine team confidence in the pipeline. Ensure you:

- Use deterministically created and cleaned-up data.
- Avoid order dependencies or shared data across parallel jobs.
- Use system-appropriate timeouts rather than arbitrary waits.
- Distinguish application defects from dependency/environment issues.
- Avoid infinite retries to turn failures into passes.
- Save logs and traces for investigation.
- Track flaky rates and fix root causes.

If a retry is necessary, record the count and reason. A pass after retry should not mask the initial failure if that failure impacts reliability.

## 13. Logging Defects from Smoke Tests

Defects discovered during smoke testing usually carry high priority because they can block subsequent activities. Reports should be concise yet sufficient to reproduce:

| Field | Example |
| --- | --- |
| Defect ID | SMK-DEF-014 |
| Build | web-2026.12.14-rc2 |
| Environment | QA |
| Test ID | SMK-06 |
| Preconditions | Valid test account, payment sandbox ready |
| Steps | Add product, open checkout, submit order creation request |
| Expected | Test order created with pending payment status |
| Actual | API returns 500 error and does not create order |
| Evidence | Request ID, sanitized response (secrets stripped), logs/traces, and timestamp |
| Impact | Core ordering flow cannot be tested further |
| Initial triage | Potential application or dependency issue; needs investigation |

Do not put tokens, passwords, card details, or unnecessary personal data into defects. If the actual result is caused by a payment sandbox outage, log an environment/dependency issue and blocked status instead of concluding a definite code bug.

### 13.1. Distinguishing Fail and Blocked

| Result | When to Use | Example |
| --- | --- | --- |
| **Pass** | Executed and actual met expected under recorded conditions | Login succeeded, valid session created |
| **Fail** | Executed and actual did not meet grounded expected result | Cart did not save item despite API reporting success |
| **Blocked** | Unable to execute or conclude due to external conditions/test basis not ready | Payment sandbox unreachable |
| **Not run** | Test has not been executed | Mobile test not run during desktop smoke pass |
| **Skipped** | Intentionally skipped per documented rule/condition | Payment test skipped because build omits payment feature |

Do not lump blocked, not run, or skipped into pass. If a test did not run, state the reason and its impact on the build decision.

## 14. Reporting Smoke Test Results

A concise report should answer:

- Which build, which environment, and at what time?
- Which smoke suite version and how many mandatory tests?
- How many passed, failed, blocked, not run?
- Which failures block further testing?
- What defects or environment issues exist, and who owns them?
- What scope remains untested?
- Is the next decision to proceed, return the build, or await investigation?

### 14.1. Example Report

> **Build:** web-2026.12.14-rc2  
> **Environment:** QA  
> **Smoke suite:** smoke-web-v4  
> **Illustrative results:** 7 mandatory tests; 5 pass, 1 fail, 1 blocked.  
> **Failure:** SMK-06 — creating test order returned HTTP 500, no order created. Defect SMK-DEF-014 logged, awaiting developer investigation.  
> **Blocked:** checking post-callback payment status because sandbox is unresponsive.  
> **Untested scope:** mobile web, refunds, promotional codes, performance, and in-depth security.  
> **Recommended build status:** do not advance checkout flows to system/regression testing until the failure is resolved and smoke is re-run. Independent unaffected tests may proceed if approved by the test owner.

The numbers and build names above are **illustrative examples**, not actual execution results. A good report does not just provide a pass rate; it also highlights blockers and areas lacking evidence.

### 14.2. When Can Deeper Testing Proceed?

Deeper testing can proceed when:

- Mandatory smoke checks pass within the agreed scope.
- No unresolved blocking defects remain, or a clear process disposition exists.
- The environment and data are sufficiently stable for subsequent activities.
- Blocked tests have owners and resolution plans; they do not invalidate conclusions for independent tests.

Not every optional smoke test must pass before testing anything at all. However, if a failure affects flows or data that deeper tests depend on, pause those dependent areas to avoid unreliable results.

## 15. Common Mistakes

| Anti-pattern | Consequence | How to Improve |
| --- | --- | --- |
| Only checking if homepage loads | Core flows may be broken while smoke still passes | Select a representative business slice |
| Putting too many detailed tests into smoke | Slow execution, loses fast-feedback goal | Keep tests short, prioritize blockers; move deep tests to appropriate suites |
| Not recording build ID | Unknown which artifact results apply to | Tie every run to build, commit, and environment |
| Asserting only HTTP 200 | Data or business state may still be wrong | Verify minimal postconditions |
| Using shared unreset data | Tests depend on each other, unstable results | Create isolated data and clean up |
| Retrying until pass | Masks intermittent bugs or unstable dependencies | Log each attempt, investigate cause, and limit retries |
| Treating blocked as pass | Misreports level of evidence | Separate pass/fail/blocked/not run |
| Treating smoke pass as release approval | Skips regression, security, performance, and acceptance | Use smoke strictly as a gate to further testing |
| Ignoring basic usability checks | Technically healthy yet users cannot finish tasks | Add targeted quick task-based checks |
| Continuing despite blocking errors | Wastes time on an unqualified build | Define stop criteria and test dependencies |

## 16. Practice Exercises and Reference Answers

### Exercise 1 — Selecting Tests for a Smoke Suite

A learning management application has a new build. Key features include login, viewing courses, enrolling in a course, and opening a lesson.

**Question:** Select four to six smoke checks and explain why.

**Suggested answer:**

1. Application and API health/readiness.
2. Sign in with a test student account.
3. Open the active course list.
4. Enroll in a test course.
5. Open the first lesson and verify basic content loads.
6. Read back enrollment status to verify data persisted.

These tests traverse an essential business slice. There is no need to include all lessons, media formats, payments, and load tests in the smoke suite.

### Exercise 2 — Smoke or Regression?

After fixing a shipping fee calculation defect, the team:

- Quickly checks three values around the 500,000 VND threshold.
- Re-runs the full cart, discount code, checkout, and refund suites.
- Checks the main page, login, and basic order creation on the new build.

**Question:** Classify the three activities.

**Suggested answer:** Quickly checking three directly related values may be called a sanity test per team convention; re-running potentially affected tests is regression testing; checking main page/login/basic order creation on a new build is smoke testing.

### Exercise 3 — Distinguishing Fail and Blocked

The order creation smoke test returns a 500 error. At the same time, logs show the payment sandbox is unreachable.

**Question:** Should you immediately conclude an application defect?

**Suggested answer:** Not yet. Actual did not meet expected, but the cause may be the dependency. Record evidence, investigate the sandbox endpoint/health, and classify as blocked or failure based on scope of responsibility. If the error reproduces after the dependency recovers, continue investigating the application defect. Do not report pass.

### Exercise 4 — Evaluating an Undersized Smoke Suite

The smoke suite only calls `/health` and receives HTTP 200. The build passes, yet users cannot sign in.

**Question:** What is missing in the design?

**Suggested answer:** A health check does not represent the authentication flow. Add a login test using a test account, verifying the session/token per contract and confirming access to core features. Also define clearly which dependencies the health endpoint actually checks.

### Exercise 5 — Honest Reporting

A smoke suite has 10 tests: 8 pass, 1 fails on checkout, 1 not run on mobile.

**Task:** Write a non-misleading summary statement.

**Suggested answer:** "On the recorded build and environment, 8/10 smoke tests passed; 1 checkout test failed and 1 mobile test was not run. The build is not ready to advance full checkout testing to deeper stages until the failure is resolved; mobile lacks evidence."

### Exercise 6 — Quick Usability Check

A test user can add a product to the cart but does not realize it was added because there is no visible notification or state change.

**Question:** Is this a smoke failure? How should it be recorded?

**Suggested answer:** If recognizing the outcome is part of the core task in the quick usability check, this is an issue to log and investigate. Record the task, participant within permitted scope, steps taken, what they observed/understood, actual UI, and relevant criteria. Do not generalize from one tester to universal usability conclusions; deeper UX evaluation may be needed.

### Exercise 7 — Deciding Whether to Continue Testing

Login and catalog smoke tests pass, while order creation fails. The team wants to begin testing product search.

**Question:** Must all testing stop?

**Suggested answer:** Not necessarily. If search tests are independent of checkout and the environment/data are sufficiently stable, the team may continue that part per the test owner's decision. However, do not report an overall build smoke pass; checkout must remain marked fail and tests depending on order creation should pause.

## 17. Pre- and Post-Smoke Run Checklist

### Before Running

- [ ] Clear build ID, artifact, and environment.
- [ ] Mandatory dependencies, health, and configuration are ready.
- [ ] Test accounts, permissions, and data are prepared.
- [ ] Smoke suite has clear objective, scope, and expected results.
- [ ] Tests can run repeatedly and clean up safely.
- [ ] Stop conditions for blocking defects are defined.

### After Running

- [ ] Results accurately record pass/fail/blocked/not run/skipped.
- [ ] Logs, traces, timestamps, and evidence are linked to the build.
- [ ] Defects/environment issues have descriptions, owners, and next steps.
- [ ] Untested scope and sandbox/mock limitations are explicitly stated.
- [ ] Decision to continue, return build, or await resolution is recorded.
- [ ] Smoke pass is not interpreted as regression, acceptance, or release pass.

---

## Key Takeaways

**Smoke testing** is a short, selective check after a build or deployment to determine whether the build works well enough to continue testing. A valuable smoke suite verifies essentials such as startup, health, login, access to core features, executing a representative action, and verifying saved state. **Quick build usability checks** add a task perspective: can users start, understand state, and complete a core operation? Smoke differs from sanity, regression, and acceptance in objective and scope; passing only means the executed checks passed under recorded conditions. Identify the build, prepare environment and data, use clear expected results, save evidence, distinguish fail from blocked, and state what was not tested. Doing so turns smoke testing into a useful feedback gate rather than a misleading green number.