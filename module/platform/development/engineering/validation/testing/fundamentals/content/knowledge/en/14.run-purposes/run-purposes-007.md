# Rerunning a Test Case and the Meaning of Reproduction Conditions

When a test case fails, the first instinct is often to rerun it to see whether the error happens again. That is a useful step, yet rerun results are only meaningful when the team understands **the purpose of the run**, preserves initial evidence, and controls conditions that can affect the outcome. If you simply click run repeatedly until you see Pass, the team can mask an intermittent bug and draw wrong conclusions about quality.

A failure may reproduce every time, appear only under certain conditions, or disappear when the environment changes. Therefore, testers need to know what happened prior to the run, what state the software and environment were in, what data was used, in what sequence actions occurred, and which factors changed between attempts. The set of factors required to make erroneous behavior appear is called the **reproduction conditions**.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing error, defect, and failure to verification, validation, test levels and types. Learners practice designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage. This lesson focuses on the purpose of rerunning a test case, how to reproduce failures under control, and how to interpret results when defects appear intermittently.

After this lesson, learners can:

- Distinguish rerunning a test case, confirmation testing after a fix, and regression testing.
- Explain why a single passing rerun is insufficient to conclude a defect is gone.
- Identify reproduction conditions involving versions, environments, configurations, data, accounts, timing, and action order.
- Distinguish reliably reproducible defects from intermittent/flaky behaviors and investigate appropriately.
- Construct minimal reproduction scenarios while preserving evidence and varying one factor at a time under control.
- Record individual runs, evaluate outcomes, and update defects based on evidence.
- Use reruns in manual testing, automation, and pipelines without hiding failures.
- Assess risks of hard-to-reproduce defects and determine when to gather more evidence or escalate investigation.

## 1. What Is Rerunning a Test Case?

Rerunning (or re-execution) is executing a previously executed test case again. Testers may rerun to confirm an anomalous result, evaluate failure reproducibility, gather extra diagnostic data, or assess impact after a change.

A test case typically specifies an objective, preconditions, data, execution steps, and expected results. When rerunning, the team must know what stayed the same and what changed. If software version, data, or environment changed without documentation, new results may no longer be directly comparable with old results.

For example, test case `TC-ENR-014` verifies a student enrolling in a course when seats remain. The first run on build `B102` returns success, yet the database creates no record. The tester reruns on the same build, data, and environment. If the error reappears, the team gains evidence of reproducibility. If the next run Passes, the first Fail remains evidence requiring investigation; a Pass result does not erase the previously observed failure.

### 1.1. Common Purposes

Reruns can serve different goals:

| Purpose | Question to Answer | Conditions to Control |
| --- | --- | --- |
| Confirm an anomalous result | Does the observed failure occur again? | Keep build, config, data, and steps identical if possible. |
| Assess reproducibility | Can the failure be triggered consistently or at a measurable rate? | Repeat with logging, controlling conditions and attempt counts. |
| Diagnose root cause | Which factor makes the failure appear or vanish? | Change one factor at a time with a hypothesis and log each attempt. |
| Post-fix confirmation | Has the specific defect been resolved? | Use the build with the fix plus defect reproduction data and steps. |
| Regression testing | Did the change cause bugs in other areas? | Select test set according to impact scope and risk. |
| Environment check | Is the failure tied to a specific config or platform? | Compare environments and vary only the variable under investigation. |

Do not rerun without defining an objective. To confirm a fix, know which defect is being verified. To find root cause, design runs like a controlled experiment. To check regression, select scope broader than the initial failing case.

## 2. Distinguishing Rerun, Retest, and Regression Testing

In everyday conversation, teams may use "rerun" for multiple activities. For accurate reporting, distinguish these three concepts:

| Activity | Goal | Typical Build Used | Scope |
| --- | --- | --- | --- |
| **Rerun / re-execution** | Re-execute the same test case to verify outcome, assess reproducibility, or investigate. | Same build or different build; must state clearly. | Typically one case or a small set. |
| **Confirmation testing / retesting** | Confirm a specific defect is fixed. | Build containing the fix. | Test case that found the defect plus needed confirmation variants. |
| **Regression testing** | Find side effects caused by changes on previously working parts. | Build with changes. | Features, components, and flows at risk of impact. |

Example: a test case fails because a user can view another account's profile.

1. **Rerun on old build:** re-run the same test under recorded conditions to see if the failure reproduces and capture more traces.
2. **Retest after fix:** run the test on the build with the access-control fix to confirm unauthorized access is denied.
3. **Regression:** also check valid roles, viewing one's own profile, related APIs, and features sharing the authorization mechanism.

Retesting answers "is the specific defect fixed?". Regression answers "did the change break other behaviors?". A rerun can be a technical step in both, yet its objective and scope must be recorded clearly.

### 2.1. Rerunning on the Same Build vs. a New Build

**Same build:** useful to tell whether a failure depends on timing, data, load, or environment state. If application source code and configuration did not change yet results flip between Fail and Pass, the team must investigate instability.

**New build:** useful to verify impact of a fix or change. However, if the outcome differs, you cannot assume the fix alone caused it; a new build may contain other changes, and configs or data may differ. Record all differences and use appropriate confirmation tests.

A report should never merely state "reran and Passed." Write "reran `TC-ENR-014` on build `B103` containing fix `commit ...`, staging environment config version X, data re-initialized per fixture Y; result Passed in this run." That detail tells readers what was actually verified.

## 3. What Do Reproduction Conditions Mean?

Reproduction conditions are the set of states, data, configurations, sequences, and environment factors required to make erroneous behavior appear. The more clearly conditions are described, the easier it is for the team to reproduce failures, compare results, and find root causes.

A description like "sometimes enrollment fails" is insufficient to reproduce. A more useful description would be:

> On build `B102` in staging, with active student accounts having completed prerequisites, course K having exactly one seat left, and two independent logged-in sessions, submit two enrollment requests within the same time window. In some runs, both requests return success and final data contains two confirmed records despite capacity of one seat.

The second description gives version, environment, data state, actor count, actions, and the wrong outcome. The team can recreate conditions and focus investigation on concurrency mechanisms.

### 3.1. Condition Categories to Consider

Not every bug requires all factors below. Pick those relevant to the failure and document enough for others to reproduce.

| Condition Group | Information to Record | Example |
| --- | --- | --- |
| Software version | Build, commit, packages, service versions, and migrations. | API running build `B102`, database schema `v18`. |
| Environment | Dev, test, staging; OS, containers, browsers, devices. | Staging on recorded Chromium version. |
| Configuration | Feature flags, config vars, timeouts, retries, caches, resource limits. | Feature `new-enrollment-flow` on; timeout 2 seconds. |
| Initial data | Related records, states, counts, relationships, and boundary values. | Course has exact 1 seat left; student not enrolled. |
| Identity and permissions | Accounts, roles, permission groups, session state, data scope. | Two distinct students both permitted to enroll. |
| Action sequence | Prior steps, subsequent steps, repeats, refresh, back, retry. | Send request, client timeout, resend same request ID. |
| Timing | Timestamp, timezone, system clock, deadlines, and latency. | Request processed right at enrollment-close boundary. |
| Concurrency | Threads, sessions, synchronization points, load, completion order. | Two requests competing for final seat. |
| Network and dependencies | Latency, packet loss, DNS, external services, queue state. | Payment service responds slowly and client retries. |
| Randomness and generated data | Random seeds, data order, auto-generated data. | Data generator uses saved seed. |
| Resources | CPU, memory, connections, disk space, threads, queue depth. | Error only appears when connection pool is nearly full. |

### 3.2. Preconditions and Post-Run State

A test case normally states preconditions, yet reproducing bugs requires recording post-run state as well. If the first attempt mutated data, the second run may no longer face the same starting conditions.

For example, the first successful enrollment drops remaining seats from 1 to 0. If rerun without restoring data, the second test fails due to zero seats; that is accurate behavior for the new state, not proof the original bug vanished.

Therefore, record:

- State before execution.
- Actions that mutate state.
- Final state after execution.
- How to restore initial state.
- Side effects of prior test runs on subsequent runs.

### 3.3. Observation Conditions and Oracles

Reproducing a failure is not just seeing an error banner in the UI. The team must identify which evidence proves erroneous behavior: response, database record, transaction state, events, logs, metrics, traces, or user-observable results.

A test oracle is the source determining expected results. An oracle may be approved requirements, business rules, API contracts, data invariants, or quality thresholds. If the oracle is unclear, two people can look at the same output and reach opposite conclusions. Before rerunning, confirm Pass/Fail criteria remain valid and unaltered by newer requirements.

## 4. Reliable Reproduction, Intermittent Reproduction, and Flaky Tests

Not every failure appears on every run. Classifying repeatability guides investigation and prevents premature conclusions.

### 4.1. Reliably Reproducible Failure

A failure is reliably reproducible when the same set of conditions and steps consistently produce the erroneous behavior across attempts. For example, sending a negative value to an API always returns HTTP 500 even though the contract specifies HTTP 400.

Once a stable reproduction scenario exists, the team should keep a minimal scenario and representative evidence to support investigation, fixing, and confirmation testing. You do not need hundreds of repetitions once a few controlled runs confirm stability and consequences are clear.

### 4.2. Intermittent Failure

An intermittent failure appears only in some runs or when a specific combination of conditions aligns. Examples:

- Requests occasionally time out under increased load.
- Two concurrent actions sometimes create duplicate records.
- UI test fails when animations or data have not finished loading.
- A background task processes an event later than the test's wait window.
- Error appears only when the cache holds stale data.

Intermittent does not mean unimportant. Data loss or overselling capacity even at a small percentage can still carry severe impact.

### 4.3. Flaky Test vs. Flaky Product Behavior

A **flaky test** is a test whose results vary across runs under supposedly equivalent conditions, usually due to insufficient test or environment control. **Flaky product behavior** is genuinely unstable product behavior, such as race conditions or time-dependent defects. Both can look similar on the surface yet require different handling.

For example, a test checking notifications immediately after emitting an event may Fail because the handler has not finished processing. If the test used a fixed wait that is too short, this may be a test synchronization bug. Yet if the product fails to guarantee notification creation within the required SLA, it may be a product defect. Check timing contracts and observe queues/handlers before concluding.

Common causes of flaky tests:

- Shared data across tests.
- Execution-order dependencies.
- Using fixed `sleep` instead of waiting for conditions.
- Uncontrolled clocks, timezones, or random seeds.
- Unstable network or external dependencies.
- UI tests relying on animations, brittle selectors, or async states.
- Incomplete cleanup or leaked resources.

Common causes of flaky product behavior:

- Race conditions, deadlocks, or lost updates.
- Inconsistent timeouts and retries.
- Unsynchronized caches or distributed data.
- Connection pool, thread, or resource limits.
- Event ordering bugs or duplicate message handling.
- Resource contention or external service dependencies.

### 4.4. Repeatability and Reproducibility

These two words are sometimes used interchangeably depending on the organization. To prevent confusion, teams should define their usage internally. One practical distinction:

- **Repeatability:** the same executor, using the same test system and kept-equivalent conditions, can repeat the result.
- **Reproducibility:** another person or an equivalent environment can set up the described conditions and observe the same failure.

What matters is not arguing over terminology, but clearly recording who executed, on which environment, under what conditions, and whether the result can be recreated independently.

## 5. Controlled Test Case Rerun Workflow

Effective rerunning requires a clear goal and evidence-collection discipline. The following workflow fits both manual and automated testing.

### Step 1: Preserve Original Results

Before refreshing the page, restarting services, wiping data, or rerunning, save evidence from the first Fail:

- Test run ID, timestamp, executor, and status.
- Build, commit, configuration, and environment.
- Input data and initial state if still retrievable.
- Steps taken and expected/actual results.
- Screenshots, videos, requests/responses, logs, traces, and error messages.
- Data state after the failure.

Do not erase the failure state before capturing it, as cleanup can destroy traces needed for investigation.

### Step 2: Define the Rerun Question

Write clearly what you want to learn. Examples:

- Does the failure reproduce when keeping identical conditions?
- Does the bug occur only on a specific browser?
- Does request retry create duplicate transactions?
- Did the fix eliminate the defect?
- Is the test flaky due to async waiting?

A clear question helps the team decide which variables stay fixed and which may change.

### Step 3: Restore Initial Conditions

Re-establish required data and state. Verify that:

- The right build and configuration are selected.
- Data, accounts, and permissions are in the right state.
- Dependent services are ready.
- Queues, caches, sessions, or resources are reset if part of the scenario.
- Prior test runs left no side effects altering the outcome.

Do not wipe the entire environment mechanically. Reset only what is necessary and log reset actions, because overly broad resets can wipe out the exact condition triggering the bug.

### Step 4: Rerun Following the Same Procedure

Execute the exact recorded steps, data, and order. For concurrency bugs, use the same synchronization mechanism and thread count. For timing bugs, use the same timezone and clock controls. For async bugs, wait on contract conditions instead of arbitrary intervals.

### Step 5: Log Each Run Independently

Every run deserves its own record. Never overwrite a Fail status with the latest Pass. Save results, conditions, evidence, and differences from the prior run.

### Step 6: Compare and Form Hypotheses

If outcomes differ, compare conditions and evidence to find variables likely causing influence. Form testable hypotheses, such as "the failure only occurs when two requests arrive within the same window" or "the bug depends on uninvalidated cache entries."

### Step 7: Change One Factor at a Time Under Control

When investigating, vary one factor at a time whenever possible. For example, keep build and data fixed while changing browser; then keep browser fixed while changing cache config. Changing build, data, browser, and environment simultaneously prevents knowing which factor caused the difference.

### Step 8: Conclude Within Evidence Limits

Record whether the failure reproduces reliably, only under specific conditions, failed to reproduce after the logged attempts, or lacks enough evidence to conclude. "Did not reproduce in 10 runs" does not mean "the bug does not exist."

## 6. Building a Minimal Reproduction Scenario

A minimal reproduction is the smallest set of conditions and actions that still triggers the failure. The tighter the scenario, the easier it is to isolate root cause and convert into a post-fix regression test.

### 6.1. Start from the Full Failure

First record all steps leading to the failure, including actions that seem unrelated. Do not trim too early or you may drop the triggering condition.

### 6.2. Remove Unnecessary Steps One by One

Try omitting one step or auxiliary datum, then rerun. If the failure still occurs, that step may be unnecessary. If the failure vanishes, restore that step and examine its role. Repeat until left with the smallest reproducing step set.

### 6.3. Reduce Variable Cardinality

Reduce record counts, account counts, request counts, or payload sizes while keeping reproduction intact. For concurrency bugs, you cannot always reduce to a single request; instead identify minimum threads, synchronization points, and timing windows needed.

### 6.4. Keep Meaningful Conditions

Minimal does not always mean fewest steps. A bug appearing only after hours or near memory exhaustion may require keeping load, duration, and resource levels. Do not discard conditions just because they are hard to simulate.

### 6.5. Rewrite as Reproduction Instructions

Good reproduction instructions can be executed by a colleague without needing to ask the finder. Record:

1. Version and environment.
2. How to create data and preconditions.
3. Required configuration or feature flags.
4. Steps in sequence.
5. Timing or concurrency setup if applicable.
6. Expected result.
7. Actual result and observable evidence.
8. Frequency or reproduction count.

## 7. Designing Reruns by Failure Type

Different failure types require tailored condition control. No single rerun method fits every bug.

### 7.1. Data and Business Rule Bugs

Example: the system miscalculates remaining seats when cancelled enrollments exist.

Conditions to record:

- Maximum capacity.
- Count of enrollments in each status.
- Rules for which statuses count toward capacity.
- Data before and after the action.
- Build and data schema.

When rerunning, restore exact record states. Rerunning on data already mutated by the prior attempt may yield unrepresentative results.

### 7.2. UI and User Interaction Bugs

Example: the "Enroll" button sometimes fails to respond after clicking.

Record browser, version, device, viewport size, login state, displayed data, network speed, console errors, triggered requests, and button state. Check whether the bug depends on double-clicking, focus, animations, data loading, or back/refresh navigation.

Do not capture only the final screenshot. Video or interaction traces reveal event ordering and when the UI transitions states.

### 7.3. API and Integration Bugs

Example: API returns 502 when the academic service is slow.

Record endpoint, method, sanitized payload, relevant headers, request ID, timeout, retry policy, response, and cross-service traces. When rerunning, reuse the same request or idempotency key if testing retries; generate a new key if testing an independent transaction.

### 7.4. Time and Boundary Bugs

Example: enrollment is rejected at opening time even though requirements allow enrolling from that exact timestamp.

Record clock source, timezone, timestamp precision, server receipt time, and business decision time. Whenever possible, use clock abstractions or mock clocks in tests to control time instead of waiting for real wall-clock timestamps.

Test before, at, and after boundaries. For example, if a window is inclusive of start time and exclusive of end time, tests must verify both endpoints.

### 7.5. Concurrency and Race Condition Bugs

Example: two students simultaneously enroll for the last seat and sometimes both get confirmed.

Conditions to control:

- Initial seat count.
- Number of accounts and state of each account.
- Number of concurrent threads/requests.
- How send timing is synchronized.
- Wait times, retries, and locking/transaction mechanisms.
- Data state after all requests finish.

Sequential runs cannot replace concurrency testing. To reproduce race conditions, you may need barriers or load tools so threads enter the critical section nearly simultaneously. Save traces and final state, not just per-request responses.

### 7.6. Performance or Resource Bugs

Example: an API times out only after hours of operation.

Record load profile, concurrent sessions, duration, data volume, machine specs, CPU, memory, connections, queue depth, and dependency latency. Rerunning too briefly may fail to reproduce resource leaks or degradation over time.

When investigating memory or connection leaks, track trends across multiple cycles and define observation thresholds. Never conclude fixed solely from one short error-free run.

### 7.7. Async and Message Processing Bugs

Example: an enrollment confirmation event is processed twice.

Record event ID, correlation ID, queue, delivery count, consumer version, retries, receipt timestamp, and processing status. Reruns must clarify whether testing duplicate producer emission, broker redelivery, or non-idempotent consumers. Never purge queues or drop dead-letter messages before saving evidence.

## 8. Interpreting Rerun Outcomes

Rerun results must be read alongside conditions and history. The table below suggests cautious handling:

| Outcome | Cautious Interpretation | Next Action |
| --- | --- | --- |
| Fails repeatedly under identical conditions | Failure is reliably reproducible. | Keep minimal scenario, create/maintain defect, investigate root cause. |
| Alternates Fail and Pass on the same build | Indicates instability or uncontrolled hidden conditions. | Log every run, compare traces, investigate races, timing, data, or environment. |
| Fails only in one environment | May depend on configuration, platform, or environment data. | Compare differences and reproduce in an equivalent environment. |
| Failed before fix, Passes on fixed build | Evidence supports the fix, yet scope and conditions need checking. | Perform appropriate confirmation testing and regression. |
| Passes solo, Fails inside full suite | Possible order dependency, shared data, or resource contention. | Run in groups, reverse order, isolate data, and check cleanup. |
| Does not reproduce over several tries | No new failure observed in the tested sample. | Record attempt count and conditions; weigh probability, impact, and further investigation. |
| Inconclusive result | Oracle, environment, or evidence is insufficient. | Clarify requirements, add observability, or re-prepare environment. |

### 8.1. Never Use One Pass to Erase One Fail

Suppose a test fails once and Passes on rerun. There are at least three possibilities:

1. Failure caused by transient environment conditions.
2. Failure caused by unstable product behavior.
3. Failure caused by uncontrolled test or data setup.

Only when evidence identifies the root cause and proper remediation occurs can the team update conclusions. While unclear, preserve history and investigation status. Do not flip a Fail to Pass just to make dashboards look better.

### 8.2. Interpreting "Unable to Reproduce"

"Unable to reproduce" is a bounded investigation outcome, not absolute proof that no defect exists. Reports should state:

- Number of attempts and how runs were distributed.
- Build, environment, and data used.
- Which conditions stayed fixed and which changed.
- Differences from the initial run or environment.
- Evidence collected.
- Risk level if the bug still exists.
- Next decision and accountable owner.

For high-impact bugs, even if hard to reproduce, teams may need ongoing investigation or added monitoring instead of closing the defect.

## 9. Reruns in Automated Testing and CI

Automated reruns can save time yet also hide failures if systems report only the final result.

### 9.1. Retries in Test Runners

Some test runners automatically rerun failed tests. This helps collect extra diagnostic evidence or reduce noise from transient infrastructure issues, yet must be configured transparently.

Principles:

- Save the status of the initial run and every retry attempt.
- Explicitly report when a test only Passed on retry.
- Do not treat "Pass on retry" as identical to passing on the first attempt.
- Track flaky rates and root causes.
- Avoid infinite retries or retrying to ignore product bugs.
- Maintain thresholds and SLAs for resolving flaky tests.

Example report:

~~~text
Test: TC-ENR-014
Build: B102
Attempt 1: FAIL - enrollment record missing
Attempt 2: PASS
Attempt 3: PASS
Final classification: FLAKY / INVESTIGATION REQUIRED
Evidence: run-101, run-102, run-103
~~~

If a dashboard shows only the final Pass status, the team can miss a meaningful failure. Ensure reporting preserves per-attempt history.

### 9.2. Application-Layer Retries Differ from Test Retries

Distinguish:

- **Test retry:** the test runner re-executes all or part of a test case.
- **Application retry:** the application itself resends a request or message after a transient error.

The two mechanisms can compound and multiply executions. For example, the test runner retries a test whose application code already retried requests. If operations are not idempotent, duplicate transactions can arise. When investigating, record both test attempt count and actual request count.

### 9.3. Isolation Conditions in Pipelines

For reliable automated reruns:

- Generate isolated data per test run or worker.
- Reset state via controlled fixtures.
- Use traceable environment and dependency versions.
- Avoid test order dependencies.
- Use condition-based waits and finite timeouts for async operations.
- Save logs, traces, and artifacts from the first Fail as well.
- Classify product errors, test errors, environment errors, and infrastructure errors.

### 9.4. When Should Automated Reruns Be Used?

Automated reruns are acceptable when infrastructure errors are clearly identified and retries collect results after environment recovery. For reproducible product failures, prioritize preserving the failure for investigation. For unexplained flaky tests, perform controlled reruns to gather evidence while visibly reporting instability.

Do not apply one blanket retry policy to all tests. Payment, order-creation, or data-mutating tests require special caution regarding side effects and idempotency.

## 10. Rerun Logs and Evidence to Preserve

A rerun record should enable anyone to understand why the test was rerun, which conditions applied, and what happened on each attempt.

### 10.1. Run Recording Template

~~~text
TEST CASE ID:
TEST RUN ID:
RERUN PURPOSE:
RELATED DEFECT / REQUIREMENT:

SOFTWARE
- Build / commit:
- Dependent component versions:

ENVIRONMENT
- Environment / OS / browser / device:
- Config / feature flags / timeout / retry:
- Dependent services:

REPRODUCTION CONDITIONS
- Account / role / permissions:
- Initial data:
- Preconditions:
- Action sequence:
- Timing / timezone / concurrency:
- Random seed / load / network (if relevant):

RESULTS
- Expected result:
- Actual result:
- Status: PASS / FAIL / BLOCKED / INCONCLUSIVE
- Evidence: logs / traces / screenshots / video / responses:
- Differences from previous run:
- Notes and hypotheses:

RUN HISTORY
- Attempt 1:
- Attempt 2:
- Attempt 3:

CONCLUSION AND NEXT STEPS
- Reproducibility level:
- Remaining risks:
- Owner:
- Next action:
~~~

### 10.2. Protecting Data in Evidence

Requests, responses, screenshots, and logs may contain passwords, tokens, personal data, or proprietary business information. Before storing or sharing:

- Use synthetic or anonymized data when possible.
- Mask tokens, passwords, API keys, and unnecessary personal data.
- Restrict access by role.
- Store evidence in organizationally managed repositories.
- Document retention periods and delete per policy.

Never put secrets into defect reports or test cases. Evidence must suffice for investigation while complying with data protection principles.

## 11. Worked Example: Duplicate Enrollment Bug on Request Retry

Suppose a student clicks "Enroll." The UI waits for a response, yet the request times out. The student clicks again, and occasionally the system creates two enrollment records.

### 11.1. Recording the Initial Failure

The tester records:

- Build and environment.
- Test student ID and test course ID.
- Request ID or idempotency key.
- Timestamps of initial request and retry request.
- Responses to each request.
- Record count and enrollment statuses after completion.
- Traces across API, service, and repository.

Expected result: resending the same logical operation must not create a second enrollment; the system returns a consistent response per contract.

Actual result: in some runs, two `CONFIRMED` records are created for the same student and course.

### 11.2. Setting Up Reproduction Conditions

1. Create a test student not enrolled in the course.
2. Create a course with plenty of seats to rule out out-of-capacity bugs.
3. Configure a test proxy to trigger a timeout after the server receives the initial request.
4. Send the request with idempotency key K.
5. Resend the same request with the same key K before receiving a success response.
6. Query the database after both requests finish.

Keep build, configuration, data, and key identical across runs. To test a fresh transaction, initialize new data and use a fresh key.

### 11.3. Rerunning and Interpreting

| Attempt | Condition | Result | Interpretation |
| --- | --- | --- | --- |
| 1 | Timeout after server receives request; resend same key | Two records | Failure reproduced. |
| 2 | Same build, data, key, and sequence | One record | Outcome inconsistent; preserve both traces. |
| 3 | Same build, yet retry arrives after first request commits | Two records | Suggests an issue in post-commit retry handling. |
| 4 | Same build, resend same key before commit | One record | Not yet enough to pinpoint cause; compare transaction states and idempotency store. |

You cannot conclude from this table alone that the idempotency key is the sole root cause. Inspect code, transaction boundaries, locks, traces, and commit timing. Still, the reruns narrowed conditions and formed testable hypotheses.

### 11.4. Confirming the Fix and Regression

After the team fixes the idempotency mechanism:

- Retest: repeat the timeout-and-retry scenario with the same key; confirm only one logical transaction occurs.
- Regression: send a new request with a new key; confirm an independent transaction still succeeds.
- Regression: test two different students enrolling in the same course.
- Regression: test invalid requests and out-of-capacity handling.
- Check data states and emitted events to ensure no duplicate side effects occur.

A post-fix Pass applies only to the tested build, conditions, and scope. If the bug was intermittent, weigh attempt count, risk level, and extra evidence before closing the defect.

## 12. Worked Example: Intermittent Failure in UI Testing

An automated test opens the course catalog, selects a course, and clicks enroll. The test occasionally reports the button was not found even though a user can see it after waiting briefly.

Hypotheses may include:

- The catalog API responds inconsistently.
- The UI renders asynchronously and the test searches for the button too early.
- Selectors depend on changing DOM structure.
- Login state or permissions are inconsistent.
- Animations or overlays block interaction.
- Course data is absent in some runs.

Investigation workflow:

1. Preserve video, DOM snapshot, console logs, and network logs from the first Fail.
2. Rerun on the same build, browser, viewport, and data.
3. Replace fixed waits with waits on observable UI conditions.
4. Verify selectors rely on stable attributes and enabled/visible state.
5. Run the test solo, then within the full suite to check order dependencies.
6. Compare API responses and login state between Pass and Fail runs.

If the test stabilizes after fixing wait conditions and no product failure remains, it may have been a test defect. If the API or UI genuinely fails to respond within agreed criteria, log a product defect. Never disable the test or retry until Pass without identifying the cause.

## 13. When to Stop Rerunning and Escalate Investigation?

Rerunning has limits. If continuing to rerun yields no new information, switch to another investigation method.

Consider escalating when:

- A high-impact failure cannot be reproduced in the test environment.
- The defect involves lost data, duplicate transactions, permissions, or safety.
- Accessing logs, configs, or telemetry requires privileges testers lack.
- The failure depends on load, infrastructure, or external systems requiring specialist support.
- Signs point to race conditions, deadlocks, resource leaks, or distributed bugs.
- Evidence suggests both test and product may be unstable.
- Rerunning risks side effects or impacting real data.

When escalating, supply the minimal reproduction, attempts tried, conditions, evidence, hypotheses, and questions for the receiving team to answer. Never send a report containing only "bug happens occasionally."

## 14. Common Mistakes When Rerunning Tests

- **Rerunning until Pass:** hides initial failure and distorts quality reporting.
- **Not saving evidence before reset:** loses state and traces needed for investigation.
- **Not restoring data:** subsequent runs face altered states and cannot be compared.
- **Changing multiple factors simultaneously:** impossible to tell which factor changed the outcome.
- **Confusing retest with regression:** confirms only the specific bug while skipping impacted areas.
- **Treating non-reproduction as non-existence:** ignores rare yet high-impact failures.
- **Using auto-retries to hide flaky tests:** pipeline looks green despite historical failures.
- **Failing to distinguish test bugs from product bugs:** fixes the wrong place or closes defects without basis.
- **Not recording build and configuration:** unknown which version results belong to.
- **Checking only responses without side effects:** misses duplicate records, half-finished transactions, or wrong events.
- **Running too many attempts without a hypothesis:** wastes resources without gaining insight.
- **Sharing logs containing secrets:** introduces security risks during investigation.

## 15. Pre- and Post-Rerun Checklist

### Before Rerunning

- [ ] Identified purpose: verify result, assess reproducibility, diagnose, retest, or regression.
- [ ] Saved evidence from the previous run.
- [ ] Recorded build, commit, configuration, and environment.
- [ ] Recorded preconditions, data, and initial state.
- [ ] Identified relevant accounts, permissions, timing, order, and concurrency factors.
- [ ] Know how to restore data and handle side effects.
- [ ] Expected results and oracle remain valid.

### After Rerunning

- [ ] Each attempt has a separate record without overwriting history.
- [ ] Recorded actual results and corresponding evidence.
- [ ] Compared conditions against the previous run.
- [ ] Distinguished product, test, and environment errors when evidence suffices.
- [ ] Updated reproducibility rate and remaining risks.
- [ ] If fixed, completed retesting and identified regression scope.
- [ ] If not reproduced, recorded attempt count, conditions, and conclusion limits.
- [ ] Protected sensitive data inside evidence.
- [ ] Clear owner and next steps assigned.

## Conclusion

Rerunning a test case is a way to collect additional evidence, yet it is only useful when purpose and conditions are controlled. Reproduction conditions encompass version, environment, configuration, data, identity, sequence, timing, concurrency, and relevant dependency states. Preserve evidence from the first Fail, restore proper state, record each attempt separately, and vary one factor intentionally when investigating. Distinguishing rerun from retest and regression helps pick the right scope; distinguishing unstable product behavior from flaky tests prevents hiding real issues. When a failure cannot be reproduced, reports must state attempt counts and evidence limits rather than concluding the defect vanished.