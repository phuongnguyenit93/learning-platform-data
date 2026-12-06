# Distinguishing Product Defects from Flaky Tests

A failing test job in GitLab CI/CD does not automatically mean the product has a bug. The root cause may lie in application code, the test itself, shared data, backing services, or the Runner environment. Conversely, a test that fails only intermittently can still be uncovering a real bug, such as a race condition, deadlock, or synchronization flaw in a distributed system.

A **flaky test** is a test that yields inconsistent results when re-run under ostensibly equivalent conditions without corresponding changes in code or inputs. This term describes the instability of the outcome; it does not yet identify the root cause. To classify it accurately, the team must gather evidence, reproduce under controlled conditions, and inspect both the product and the test implementation.

In GitLab CI/CD workflows, making this distinction tells you when to fix the application, fix the test, address Runner/service issues, or temporarily quarantine a noisy test. The goal is preserving reliable quality signals without letting retries hide real bugs.

## 1. Distinguishing Product Defects, Test Defects, and Environment Failures

Three common root cause categories:

| Category | Nature | Common Symptoms |
| --- | --- | --- |
| Product defect | The application fails to meet requirements or violates correctness invariants | Wrong actual output, lost or duplicate data, wrong API status, race condition, crash, or deadlock |
| Test defect / flaky test | The test makes invalid assumptions or depends on order, timing, or shared state | Same commit and inputs alternate between pass and fail; passes alone but fails in the full suite |
| Environment / infrastructure failure | Runner, OS, network, backing services, or resources fail to meet execution conditions | Runner system failure, image pull errors, database not ready, out of disk/RAM, timeout due to host overload |

Categories can overlap. For instance, a slow API response might stem from an overly tight test timeout, or from an application deadlock or degraded database query. You cannot draw a conclusion merely because a second run succeeded.

### Product Defects Do Not Always Reproduce Identically Every Time

Some product defects are probabilistic or schedule-dependent:

- Two requests updating the same record can cause a lost update.
- Two threads accessing shared state can trigger a race condition.
- An asynchronous task may finish after the application already read stale state.
- Distributed systems can encounter timeouts, retries, or out-of-order messages.
- Resource leaks may appear only after multiple runs or under higher load.

Therefore, a test failing once and then passing is insufficient to label it a flaky test. Verify whether the test actually exposed incorrect product behavior under a valid execution schedule.

## 2. Identifying Signals from Pipeline Results

Several signals help steer the investigation:

| Signal | Potential Area to Check |
| --- | --- |
| Same test, commit, and environment yields varying outcomes | Flaky test, timing/order dependency, or concurrency bug in the product |
| Test fails consistently on every run | Reproducible product defect, faulty assertion, or invalid input data |
| Test passes in isolation but fails in the full suite | Shared state, test ordering, leaked resources, or parallel execution |
| Fails only on one Runner type or OS | Differences in environment, filesystem, timezone, locale, shell, or JDK config |
| Multiple unrelated jobs fail around the same time | Runner, network, registry, shared database, or infrastructure service |
| Fails during job setup before tests start | Runner/executor, image pull, dependency download, or job configuration |
| Assertion reports incorrect business outcome reproducible with an isolated request | Strong grounds to suspect a product defect |
| Test times out waiting on an unbounded event with no status logs | Test may be poorly designed; also rule out an application hang |

Signals are only initial hypotheses. Always verify with logs, input data, traces, and controlled runs.

## 3. Collecting Evidence Before Re-Running

Before clicking retry or re-running a pipeline, preserve evidence from the first failure. Keeping only the final run can erase crucial clues about intermittent issues.

Information to collect:

- Commit SHA, branch/tag, pipeline ID, job ID, and failing test name.
- Runner ID, executor, image, OS, CPU architecture, JDK version, and build tool.
- Exact test command, arguments, non-sensitive configuration variables, and start/end timestamps.
- Stack trace, assertion expected/actual values, application logs, and backing service logs.
- Whether the test ran in isolation or in parallel; preceding test order if provided by the framework.
- Input data, test record IDs, random seed, and cleanup state.
- JUnit report, screenshots, browser trace, thread dump, or network trace as appropriate.

Never write tokens, passwords, private keys, or personal data into reports/artifacts. If logs may contain sensitive details, scrub them before storing or sharing.

## 4. Controlled Investigation Workflow

Proceed step by step, changing one factor at a time so you can pinpoint what alters the outcome:

1. **Freeze inputs:** lock the commit SHA, tests, dependency lockfile, and relevant configuration.
2. **Re-run the failing test:** use the same command and environment if possible; record the outcome of every attempt, including passes.
3. **Run the test in isolation:** rule out interference from other tests and suite ordering.
4. **Run the full suite sequentially:** compare against parallel execution to uncover shared state.
5. **Keep the Runner fixed or swap environments:** test on another Runner or standardized image to see if the issue is tied to a specific environment.
6. **Reproduce product behavior independently:** use API requests, integration tests, logs, or a minimal harness to verify business outcomes independent of the original test assertion.
7. **Identify root cause and fix:** fix the application, test, or infrastructure; then re-run affected tests and the suite to verify.

If a test fails only in parallel mode, do not stop at "disabling parallelism fixes it." Sequential execution can mask a real concurrency bug in the application. Check both whether tests share data and whether the product handles concurrency safely as required.

## 5. Common Sources of Flaky Tests

### Timing Dependencies and Fixed Waits

Tests using `sleep` or fixed wait intervals behave inconsistently across fast and slow machines. Waiting 500 ms before asserting an asynchronous task may pass locally yet fail on a busy Runner.

Instead of sleeping for a fixed period, wait for the expected condition with a bounded timeout and contextual failure messages:

~~~java
await().atMost(Duration.ofSeconds(10))
    .until(() -> orderRepository.findById(orderId)
        .map(Order::isProcessed)
        .orElse(false));
~~~

This example uses Awaitility to wait until the order status updates. Choose timeouts aligned with SLAs and system characteristics; do not inflate timeouts endlessly to mask performance regressions. If the condition is not met, the report should log final state, wait duration, and test record ID.

### Shared Data or State

Tests may depend on leftover data from a prior run, reuse a shared account, or update the same record. When tests run concurrently, operations interleave and break assertions.

Recommended practices:

- Generate unique data per test using unique IDs.
- Clean up after tests and ensure cleanup runs even when assertions fail.
- Avoid sharing accounts or mutable resources unnecessarily.
- Use isolated transactions or fixtures where appropriate.
- Avoid depending on test execution order; each test must establish its own preconditions.

### Randomness, Clocks, Timezones, and Locales

Tests generating random data without logging the seed are hard to reproduce. Tests relying on the real system clock can fail around midnight, timezone boundaries, or month-end transitions. Date and decimal formatting can also vary by locale.

Fix random seeds in tests needing reproducibility, inject a `Clock` to control time, specify timezone/locale explicitly, and log seeds on failure. For tests explicitly checking randomness, define appropriate statistical criteria and trial counts instead of expecting a fixed output sequence.

### External Service Dependencies

Databases, message brokers, browsers, third-party APIs, or registries can be slow, rate-limited, or temporarily unreachable. Integration tests should verify service readiness before sending requests and collect service logs on failure.

When the goal is testing business logic, use controlled fakes/mocks to eliminate unnecessary network dependencies. When testing real integration, keep services inside an isolated test environment and configure timeouts/retries matching service contracts.

### Resources and Concurrency

Runners short on CPU/RAM, full disks, lingering background processes, or occupied network ports can slow tests down and trigger failures. Check resource metrics, active processes, disk space, and concurrency limits before relaxing assertions.

If tests stabilize only when parallelism is disabled, determine whether tests share resources or the application is not concurrency-safe. Reduce concurrency only as a temporary mitigation while logging the risk and scheduling a fix.

## 6. Distinguishing Assertion Failures from Infrastructure Failures

Assertion failures typically show evidence that actual values did not match expected values. Infrastructure failures usually happen before or during environment startup, service connections, or Runner execution.

| Failure Type | Example | Initial Investigation Step |
| --- | --- | --- |
| Assertion failure | Expected PAID, actual PENDING | Inspect business logic, data state, and synchronization |
| Application exception | NullPointerException, IllegalStateException | Use stack trace and inputs to locate code bug |
| Test timeout | Event not received within deadline | Inspect app logs, wait conditions, resources, and deadlocks |
| Runner system failure | Runner disconnected or executor failed | Inspect Runner, host machine, and executor logs |
| Dependency/service startup failure | Database not ready or image failed to pull | Check health checks, network, registry, and service config |
| Environment mismatch | Different Java version or timezone | Standardize image, toolchain, and environment variables |

A timeout is not automatically an infrastructure issue. If the application deadlocks or runs slower than its SLA, the timeout is evidence of a product defect. Inspect thread dumps, traces, and service state before categorizing.

## 7. GitLab CI Retries: Scoped Properly

GitLab supports job-level `retry` to re-run jobs on certain failure types. Retries help recover from confirmed Runner execution errors, but should never be the default response to all test failures.

Example retrying only on Runner system failures:

~~~yaml
unit-tests:
  stage: test
  script:
    - ./gradlew --no-daemon test
  retry:
    max: 1
    when:
      - runner_system_failure
~~~

In this example, the job retries at most once when GitLab classifies the failure as `runner_system_failure`. An assertion failure causing the script to return a non-zero exit code will not be retried under this policy.

Avoid setting unconditional `retry: 2` or `retry: 1` across entire test jobs just to make pipelines turn green on a second attempt. If the first run fails from a product defect and the second passes, a green pipeline masks the defect. When measuring test stability, record every attempt's outcome and track the first-attempt failure rate.

### Test-Framework Retries

Some frameworks provide test retry plugins. If used, log the attempt count, first outcome, final outcome, and retried test name. Never report only the final passing state.

Retries can gather extra diagnostic evidence, but they do not fix root causes. If a test passes only on its second attempt, file an investigation issue, find the root cause, and set a resolution deadline. For concurrency tests, retries can obscure failure observability and require extra caution.

## 8. Managing Flaky Tests Without Losing Quality Signals

If a test severely disrupts pipelines, the team may temporarily quarantine it while fixing the root cause. Quarantining must include an owner, rationale, linked issue, and review deadline.

A sound management workflow:

1. Record the test, commit, failures, passes, and reproduction evidence.
2. Open an issue with an owner and impact assessment.
3. If quarantine is required, move the test to a separate job or tag it using framework mechanisms.
4. Keep the quarantined job reporting results and failure trends; never delete the test from tracking.
5. Set a deadline and exit criteria for restoring the test to the mandatory gate.
6. After fixing, run the test repeatedly across multiple pipelines/Runners to verify stability.

Do not apply `allow_failure: true` to an entire critical test job without controls. Doing so lets pipelines proceed even while tests detect real bugs. If a non-blocking quarantine job is necessary, name it clearly, retain reports, track it with an issue, and surface its status during reviews.

Example separating stable tests from tests under investigation:

~~~yaml
stages:
  - test

required-tests:
  stage: test
  script:
    - ./gradlew --no-daemon stableTest
  artifacts:
    when: always
    reports:
      junit: build/test-results/test/*.xml

quarantined-tests:
  stage: test
  allow_failure: true
  script:
    - ./gradlew --no-daemon flakyTest
  artifacts:
    when: always
    reports:
      junit: build/test-results/test/*.xml
~~~

This example illustrates splitting test scopes; `stableTest` and `flakyTest` are custom tasks defined in Gradle configuration to select the two distinct test groups. Do not let `required-tests` re-run tests that were moved to the quarantine job. If the framework uses tags, configure filters so quarantined tests are excluded from the mandatory gate and run only in the separate job.

## 9. Exporting JUnit Reports to Preserve Evidence in GitLab

GitLab can render JUnit test reports from artifacts. With Gradle, JUnit outputs typically reside in `build/test-results/test/`; with Maven Surefire, they typically reside in `target/surefire-reports/`.

Gradle example:

~~~yaml
java-tests:
  stage: test
  image: eclipse-temurin:17-jdk
  script:
    - ./gradlew --no-daemon test
  artifacts:
    when: always
    reports:
      junit: build/test-results/test/*.xml
    paths:
      - build/test-results/test/
    expire_in: 7 days
~~~

`when: always` saves reports even when tests fail. Reports reveal which tests failed, runtimes, and framework assertion details. You can supplement them with sanitized application logs or traces to assist debugging.

Maven example:

~~~yaml
maven-tests:
  stage: test
  image: maven:3.9-eclipse-temurin-17
  script:
    - ./mvnw -B test
  artifacts:
    when: always
    reports:
      junit: target/surefire-reports/TEST-*.xml
    paths:
      - target/surefire-reports/
    expire_in: 7 days
~~~

Never include directories holding credentials, `.env` files, or sensitive test data in artifacts. Set appropriate retention periods and verify report access permissions in the project.

## 10. Tracking Flake Rates and Quality Trends

A single fail-then-pass event is not enough to quantify instability. Track results across multiple runs with consistent data.

Useful metrics:

| Metric | Meaning |
| --- | --- |
| First-attempt failure rate | Rate at which initial runs fail before any retry |
| Flaky-test rate | Share of tests yielding both pass and fail outcomes across equivalent runs |
| Retry recovery rate | Rate of jobs/tests failing initially but passing on retry |
| Failure recurrence | Rate at which previously fixed defects reappear |
| Quarantine age | How long a test has remained in quarantine |
| Mean time to diagnose | Average time required to pinpoint root cause |

Break metrics down by test, commit, Runner, OS, image, and pipeline type. If multiple unrelated tests fail together on a single Runner, the cause likely lies in that Runner or a shared service. If one specific test fluctuates across multiple environments, inspect the test logic and application behavior.

Do not game metrics by adding retries or deleting tests. Quality improves when root causes are fixed and first-attempt results become trustworthy.

## 11. Quick Investigation Decision Tree

~~~mermaid
flowchart TD
    A[Test fails in pipeline] --> B{Did the job start running script?}
    B -->|No| C[Check Runner, executor, image, network]
    B -->|Yes| D{Does it reproduce with same commit and inputs?}
    D -->|Yes| E[Inspect assertions, data, and product behavior]
    D -->|No| F[Re-run under control and record every attempt]
    F --> G{Fails only in parallel or specific order?}
    G -->|Yes| H[Inspect shared state, cleanup, races, and concurrency]
    G -->|No| I[Inspect timing, randomness, services, and resources]
    E --> J{Does product violate requirements?}
    J -->|Yes| K[Fix product defect and add regression test]
    J -->|No| L[Fix test or environment]
    H --> M[Classify as test defect or concurrency defect]
    I --> M
~~~

Decision trees guide triage; they do not replace technical analysis. Whenever a race condition or synchronization bug is suspected, preserve traces and run controlled experiments before quarantining.

## 12. Walkthrough: Investigating an Unstable Test

Suppose `OrderServiceTest.shouldMarkOrderAsPaid` intermittently sees `PENDING` instead of `PAID` on GitLab Runner.

1. Record the commit SHA, test order ID, JUnit report, and order-processing worker logs.
2. Run the test repeatedly in isolation with fresh data, logging request submission time and worker completion time.
3. Run the suite sequentially and then in parallel. If it fails only in parallel, check for shared order IDs or fixture state.
4. Query the API and state using an independent check. If the app still returns `PENDING` beyond the SLA contract, it may be an async processing or worker bug.
5. Inspect consumer lag, retry queues, and transaction logs. If messages are delayed or dropped, investigate the product; if the test checked too early, switch to condition-based waiting.
6. After fixing, add a regression test and run across multiple pipelines. Monitor first-attempt failure rate to confirm stability.

Never conclude it is merely a flaky test just because a retry passed. The second pass might simply mean the worker finished late after the first test attempt already checked.

## 13. Hands-On Practice

Create a Java test simulating an asynchronous operation: submit an order processing request and wait for its status to become `COMPLETED`. Start with a fixed sleep interval and run the test repeatedly both locally and on GitLab Runner. Record pass/fail counts alongside processing durations.

Replace the sleep with a bounded condition wait, isolate data per test, and ensure cleanup. Run the test alone, run the suite sequentially, and then run it in parallel. If failures appear only in parallel, examine both shared test state and service thread safety.

Next, configure JUnit reporting in GitLab via `artifacts:reports:junit` and preserve reports on failure. Add `retry` restricted to `runner_system_failure`, then intentionally fail an assertion to verify that test failures are not retried under that policy. Record the initial outcome, retry count, and final root cause.

Finally, pick an unstable test in a lab environment, file an issue with an owner and due date, move it out of the mandatory gate temporarily if needed while keeping reports and tracking quarantine age. Return the test to the gate after fixing and verify multiple clean first-attempt runs.

## References

- [GitLab Docs: Unit test reports](https://docs.gitlab.com/ci/testing/unit_test_reports/)
- [GitLab Docs: Retry failed jobs](https://docs.gitlab.com/ci/yaml/#retry)
- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/)
- [Awaitility Usage Guide](https://github.com/awaitility/awaitility/wiki/Usage)
