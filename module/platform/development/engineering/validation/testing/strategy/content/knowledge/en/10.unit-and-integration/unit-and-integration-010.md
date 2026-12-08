# Setting Time Budgets and Independence Criteria for Each Test Group

## Learning Objectives

After this lesson, learners will be able to:

- Explain why each test group needs explicit time budgets and independence criteria.
- Distinguish test execution time from environment provisioning, data setup, parallel runs, and result collection time.
- Define suitable budgets for unit, component, contract, integration, and broader test groups.
- Design tests that run standalone, repeatedly, in any order, and in parallel without interfering with each other.
- Identify causes of slow, order-dependent, or flaky tests.
- Structure pipelines into feedback loops and track budget usage with real metrics.

## 1. Why Are Time Budgets and Independence Needed?

Within **VALIDATION_TESTING_STRATEGY**, unit tests and integration tests must deliver reliable feedback on a cadence matching development pace. If a test suite takes too long, teams tend to delay running it, skip checks, or run only subsets before merging changes. If tests depend on order, shared data, or environment state, results fluctuate across runs and pinpointing where true bugs reside becomes difficult.

Two aspects must be designed together:

1. **Time budgets** define maximum or target durations for a test group, a run, or a pipeline stage. Budgets tell teams when feedback should arrive, where slowdowns occur, and when optimization is needed.
2. **Test independence** ensures a test's result does not depend on other tests, execution order, leftover state, or data created by another process. Independence lets tests run individually, repeatedly, and in parallel reliably.

A unit test suite can run very fast yet still be untrustworthy if later tests pass only because earlier tests populated static data. An integration suite may verify real business flows yet remain unsuited as a fast feedback gate if every test must boot full infrastructure, load large datasets, and wait on external services. Conversely, optimizing time by skipping checks or sharing mutable state degrades evidence value.

The goal is setting realistic budgets per group and ensuring each test executes under controlled conditions.

## 2. What Is a Time Budget?

A time budget is a limit or target on the duration allocated to a testing activity. It can apply at several levels:

- **One test case:** maximum duration to execute a single test case.
- **One test group:** total time for unit, component, contract, or integration tests in one run.
- **One pipeline stage:** time from stage start until the team receives results and reports.
- **Entire feedback loop:** time from submitting a change until obtaining reliable enough signal to proceed.
- **Specialized testing activities:** time allocated to migration checks, load tests, resilience tests, or shared integration-environment tests.

Budgets may be operational targets or enforced gates. For instance, a team might target finishing unit tests within a few minutes to support frequent feedback, while allowing integration tests longer because they initialize databases or brokers. Exact numbers must come from project size, CI infrastructure, parallelism, and organizational needs; no single limit fits every system.

### 2.1. Distinguishing Time Components

When measuring duration, agree on start and end points. A run may consist of:

1. **Setup:** provisioning environments, containers, schemas, data, and configs.
2. **Execution:** executing test steps and waiting for outcomes.
3. **Teardown:** cleaning up data, closing connections, stopping containers, or releasing resources.
4. **Reporting:** aggregating results, saving logs, traces, coverage, and generating reports.
5. **Queueing / scheduling:** time spent waiting for CI runners or resources to become available.

Test execution time and commit-to-result time are distinct metrics. If a suite executes in 4 minutes yet waits 8 minutes for a runner, developers receive feedback after 12 minutes. Optimizing test code without measuring queue times may fail to improve real experience.

Track at minimum total duration, setup duration, execution duration, and teardown duration. For critical pipelines, also track resource wait times and reporting time.

## 3. Setting Budgets Based on Each Test Group's Goal

Each group differs in scope and cost. Budgets should reflect the group's role in the feedback loop.

| Test Group | Primary Goal | Typical Time Profile | Budgeting Approach |
|---|---|---|---|
| Unit | Verify small logic and independent rules | Many tests, each brief, few external dependencies | Set total suite target and flag abnormally slow tests; prioritize early feedback. |
| Component | Verify a component across internal layers | May need configuration, databases, or test doubles | Separate component startup time from test time; budget per component. |
| Contract | Verify compatibility between consumer and provider | Lighter than full integration, though may need provider verification | Run early when contracts change; bound contract fetch and provider verification time. |
| Integration | Verify interactions among real components | Time spent on environment setup, data, and I/O waits | Split suites by boundary; set separate budgets for setup, execution, and cleanup. |
| System / end-to-end | Verify complete journeys | Usually slow and environment-sensitive | Pick representative subsets, run at suitable stages, and budget separately. |
| Performance / resilience | Measure load, stability, and recovery | Requires warm-up, sustained load, and observation windows | Define measurement duration, stabilization time, and stop criteria before running. |

Do not let one group's fast time mask problems in another group. For example, a unit suite meeting its target while the component suite consistently blows its budget must be analyzed separately. Reports should show which group exceeded thresholds and why.

### 3.1. Unit Test Budgets

Unit tests usually sit in developers' and pipelines' fast feedback loops. Budgets should encourage:

- Each test checks one primary behavior or rule.
- No network access, external service calls, or real databases unless test scope explicitly defines otherwise.
- Small input datasets constructed directly or via lightweight fixtures.
- No fixed sleeps waiting on state that can be determined synchronously.
- No dependence on execution order or mutable global resources.
- Clear attribution to setup, logic, or teardown when a test runs slowly.

An unusually slow unit test may be doing more than unit scope: touching the file system, booting heavy frameworks, waiting on threads, hitting networks, or processing large datasets. Inspect the root cause before merely bumping timeouts.

### 3.2. Integration Test Budgets

Integration tests typically require real resources such as databases, message brokers, caches, HTTP servers, or multiple services. Budgets should separate:

- Dependency provisioning and startup time.
- Migration or seed data loading time.
- Scenario execution time.
- Asynchronous event or background processing wait time.
- Data cleanup and environment teardown time.

If setup dominates runtime, consider sharing a container per suite, giving each worker its own schema, or using transactional fixtures if supported by the stack. Ensure these techniques do not compromise independence or hide real integration behaviors under test.

### 3.3. Budgets for Broader Test Groups

End-to-end, load, and resilience tests generally need larger environments and longer windows. They should not be forced into unit or integration budgets. Set separate schedules, triggers, and stop criteria while still ensuring critical risks receive timely feedback before release.

## 4. Establishing Data-Backed Budgets

Do not pick a number just because another project used it. Use current measurements and feedback goals to set budgets.

### 4.1. Measure a Baseline

First, gather timings across multiple runs under representative conditions. Record:

- Total test count and actually executed test count.
- Total duration and duration per group.
- Setup, execution, teardown, and reporting times.
- Number of parallel workers or runners.
- Rates of retried, timed-out, flaky, or skipped tests.
- Machine specs, resources, runtime versions, and dependent services.

Never treat a single fastest run as the baseline. Examine trends, percentiles, or stable runs to understand variance. One slow run caused by runner resource contention should not automatically define normal suite performance.

### 4.2. Identify Feedback Needs

Ask development and operations teams:

- Which results do developers need before moving on to their next edit?
- How quickly must pipelines respond so code reviews or merges are not stalled?
- Which checks must run on every commit, every pull request, on schedules, or pre-release?
- How many runners and environment resources are available?
- Which risks require verification even if execution takes longer?

Budgets must balance speed with protection. Never drop critical checks just to hit a pretty time number.

### 4.3. Break Down Component Budgets

Illustrative breakdown for a pipeline:

| Stage | Illustrative Target Budget | Notes |
|---|---:|---|
| Unit tests | 3 minutes | Run frequently on code changes. |
| Component and contract tests | 5 minutes | Use lightweight fixtures and dependencies. |
| Integration tests | 10 minutes | Includes dependency startup and data cleanup. |
| Representative smoke / end-to-end | 8 minutes | Run post-build or pre-release. |
| Total feedback time | 26 minutes | Assumed target, excluding runner queue waits. |

These numbers merely illustrate how to allocate budgets. Real projects must measure baselines, define feedback expectations, and tune for available resources. If total budgets cannot be met in the current setup, look at parallelization, splitting suites, optimizing setup, or adjusting triggers; never arbitrarily trim test coverage.

### 4.4. Use Percentiles and Trends

Runtimes fluctuate. Averages can hide very slow runs, while minimums fail to reflect typical experience. Track p50, p90, or p95 suite durations alongside sample sizes and measurement conditions.

For example, if integration suite p50 is 7 minutes while p95 is 18 minutes, investigate slow runs: database startup, runner contention, retries, unstable queries, or background tasks. Budgets should reflect the responsiveness teams want to commit to, paired with alert thresholds when trends degrade.

## 5. Independence Criteria for a Test

An independent test must execute and produce the same outcome when run:

- Alone, without running prior tests first.
- Repeatedly under identical conditions.
- Before or after other tests regardless of order.
- Inside a large suite or a filtered subset.
- In parallel with other tests, provided resources are properly partitioned.
- On a clean runner or environment prepared via documented steps.

Independence does not mean tests can never share any component. Multiple tests can share a binary, container image, or background service as long as they do not share mutable state capable of altering outcomes. Distinguish immutable shared resources from mutable state that must be isolated.

### 5.1. Specific Criteria

| Criterion | Meaning | Signs of Violation |
|---|---|---|
| Self-preparing | The test creates or declares required state before checking. | Passes only after another test creates data. |
| Self-verifying | The test checks its own outcomes via clear assertions. | Relies on logs or assertions from another test. |
| Order-independent | Outcomes do not change when run order is shuffled. | Full suite passes, running alone fails. |
| Repeatable | Identical inputs and conditions yield consistent results. | Results depend on wall clock, uncontrolled randomness, or leftover state. |
| State-isolated | The test does not mutate state in ways affecting other tests. | Shares mutable records, files, queues, or global variables. |
| Parallel-safe | Tests do not contend for mutable resources outside isolated scopes. | Flaky when increasing worker counts or running alongside other suites. |
| Controlled cleanup | Resources are freed or reset without disrupting other tests. | Data accumulates, ports collide, or a test deletes another worker's data. |
| Diagnosable outcomes | Failures provide enough context to pinpoint conditions and causes. | Generic timeout errors lacking IDs, logs, or state details. |

## 6. Isolating Data and State

The most common dependency between tests is mutable state: database rows, files, environment variables, caches, queues, shared accounts, or mutable static fields.

### 6.1. Create Per-Test Data

Prefer data carrying identifiers unique to each test or run. For instance, instead of every test using `user@example.test`, each test creates its own user whose identifier ties to a test ID or run ID.

```java
@Test
void createsOrderForCurrentCustomer() {
    Customer customer = customerFixture.createUniqueCustomer();
    Product product = productFixture.createAvailableProduct();

    Order order = orderService.createOrder(customer.id(), product.id(), 2);

    assertEquals(customer.id(), order.customerId());
    assertEquals(2, order.items().get(0).quantity());
}
```

This example assumes fixtures generate unique test data. In real projects, ensure fixtures do not rely on data created by other tests and provide proper cleanup.

### 6.2. Use Dedicated Transactions or Databases When Appropriate

Transaction rollback can clean up test data, yet works only when all operations run inside the managed transaction and produce no external side effects. If the application publishes to a broker, calls external services, or opens separate transactions, rolling back the database does not undo those effects.

Per-worker databases or schemas enable safe parallel runs. When sharing a database, partition data, avoid locking or deleting out-of-scope rows, and avoid hardcoded IDs that collide.

### 6.3. Cleanup Must Not Corrupt Other Tests

Scope cleanup strictly to resources the test owns. Avoid truncating entire tables or resetting the whole environment after each test if other suites share that environment. When full resets are necessary, perform them at suite boundaries or in isolated environments where no other process depends on them.

## 7. Eliminating Dependencies on Time and Randomness

Tests become flaky when tied to wall-clock time, network delays, thread scheduling, or uncontrolled randomness.

### 7.1. Do Not Use Sleep as a Default Synchronization Mechanism

A `Thread.sleep(5000)` merely stalls the test; it does not prove the expected event occurred. On fast machines, tests wait needlessly; on slow machines, 5 seconds is still too short. Wait on observable conditions with bounded timeouts.

```java
await().atMost(Duration.ofSeconds(5))
       .untilAsserted(() ->
           assertEquals("COMPLETED", orderRepository.findStatus(orderId))
       );
```

This example uses bounded-timeout polling. In real projects, pick sensible polling intervals and ensure status queries do not overload the system.

### 7.2. Control Clocks

For time-dependent logic, inject a clock or time abstraction so tests control the current timestamp. This verifies token expiration, order deadlines, or scheduled jobs without waiting in real time.

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-01-15T10:00:00Z"),
    ZoneOffset.UTC
);

ExpiryPolicy policy = new ExpiryPolicy(fixedClock);
assertTrue(policy.isValid(Instant.parse("2026-01-15T10:05:00Z")));
```

Tests must explicitly specify time zones, boundary timestamps, and inclusive/exclusive comparisons. Never rely on the runner's system clock when logic requires exact timing.

### 7.3. Control Random Data

Random tests or property-based tests can explore diverse inputs, yet must log seeds or failing inputs for reproduction. Never generate random data without recording how to replay it. When using UUIDs, ensure they serve only as data identifiers rather than making expected outcomes nondeterministic.

### 7.4. Avoid Undeclared Environment Dependencies

Tests must not implicitly rely on locales, time zones, file ordering, fixed ports, personal environment variables, or service state on one developer's machine. Declare required settings explicitly and provision consistent environments in pipelines.

## 8. Independence in Each Test Group

Different groups isolate differently. Define group-specific criteria rather than forcing one method on all groups.

### 8.1. Unit Tests

- Each test creates its own inputs and needed dependencies.
- Never call networks or real services when the goal is verifying unit logic.
- Never rely on declaration order or execution order.
- Never mutate static fields or shared singletons without safe restoration.
- Never share stateful mocks across tests.
- Capable of running alone and in parallel without resource contention.

### 8.2. Component Tests

- Components initialize with deterministic configurations.
- Out-of-boundary dependencies are deliberately substituted or provisioned separately.
- Initialized data stays scoped to the test or suite.
- Tests verify behavior through component interfaces, avoiding fragile internal details.
- Cleanup does not disrupt other component tests.

### 8.3. Contract Tests

- Contracts and provider versions are identified explicitly.
- Each tested interaction is independent, or contract data does not rely on state created by earlier interactions.
- Verification results trace cleanly to contract and provider versions.
- If provider verification needs a shared environment, data and state must be isolated.
- Contract changes yield clear results without relying on stale caches or outdated artifacts.

### 8.4. Integration Tests

- Real dependencies are provisioned or pinned to explicit versions.
- Data and namespaces are partitioned per test, suite, or worker.
- Tests never rely on state left over from prior runs.
- Asynchronous events are awaited using explicit conditions and timeouts.
- Cleanup deletes only resources owned by the test.
- Tests can run alone, repeatedly, and in parallel within designed resource bounds.

### 8.5. End-to-End Tests

- Journeys start from known initial states.
- Accounts, data, and tenants are provisioned separately or reset under control.
- Tests do not depend on a previous journey having executed.
- Side effects like email, SMS, or payments route to sandboxes or test inboxes.
- Final state can be identified and cleaned up without impacting users or other suites.

An end-to-end test may not be completely independent of shared infrastructure, yet dependency limits must be documented and controlled. Never label an environment-flaky test independent merely because it usually passes when running the full suite.

## 9. Grouping Tests and Structuring Pipelines

For budgets to matter, teams must explicitly define where and when each test group runs. Use tags, packages, source sets, or build configurations to separate groups.

Example grouping:

| Group | Common Trigger | Feedback Goal |
|---|---|---|
| Unit | Every code change or commit | Catch logic and rule defects fast. |
| Component / contract | Pull request or when components/contracts change | Catch component and interface mismatches. |
| Integration | Pull request, main build, or suitable schedule | Verify interactions with real dependencies. |
| System / end-to-end | Post-integration build or pre-release | Verify representative journeys. |
| Performance / resilience | Scheduled, pre-release milestones, or infra changes | Assess load targets and recovery capability. |

JUnit example using tags to select groups:

```java
@Tag("unit")
class PriceCalculatorTest {
    // Tests pricing calculation logic within unit scope.
}

@Tag("integration")
class OrderRepositoryIT {
    // Tests interactions with the test database.
}
```

Example run commands (depending on project build configuration):

```bash
./gradlew test
./gradlew integrationTest
```

An `integrationTest` task usually must be declared explicitly in Gradle configuration. In JUnit 5, filtering `@Tag` requires configuring `useJUnitPlatform` or a dedicated task; `-Dgroups` does not automatically filter tags across all setups. Use the exact tasks and filtering mechanisms configured in the project.

Pipelines can run groups in parallel once resources and data are isolated. If an integration suite shares one database or tenant, parallel runs may boost speed while eroding reliability. Solve isolation before scaling up worker counts.

## 10. Timeouts, Retries, and Handling Slow Tests

Timeouts prevent a test from hanging a runner forever, yet timeouts do not substitute for diagnosing slowness. Overly long timeouts stall pipelines; overly short timeouts trigger false failures on loaded runners.

### 10.1. Setting Timeouts by Operation Type

- Pure logic generally needs no per-test timeout when the suite is monitored.
- I/O, databases, and HTTP need timeouts aligned with contracts and environments.
- Async tests need bounded timeouts waiting on final state, never infinite waits.
- Load tests need predefined warm-up, measurement, and cooldown windows.

An operation timeout should stay less than or equal to overall test and suite limits, accounting for cleanup time. If every layer sets large independent timeouts, total failure duration can exceed the budget many times over.

### 10.2. Do Not Use Retries to Mask Flaky Tests

Retries help when verifying transient errors of a real system, yet automatically rerunning failed tests and reporting only a final Pass hides instability. If retries are used, log the first failure, attempt count, cause, and final state. Track retry rates as a suite quality metric.

### 10.3. Classifying Slow Tests

When a test exceeds its budget, determine which bucket it falls into:

- Slow setup from environment startup or data seeding.
- Slow execution from queries, algorithms, or I/O.
- Inefficient async waiting.
- Slow teardown or cleanup.
- Waiting on runner resources or shared dependencies.
- Test exercising too many behaviors and needing a scope split.

Only after pinpointing the cause should you choose optimizations such as shrinking fixtures, reusing immutable environments, splitting suites, parallelizing, or fixing queries. Avoid automatically raising budgets whenever tests slow down.

## 11. Running in Parallel While Staying Independent

Parallel execution shrinks total duration yet is safe only when tests do not contend for mutable state.

### 11.1. Resources Requiring Partitioning

- Databases, schemas, tenants, and records.
- Temp files, output directories, and filenames.
- Ports, sockets, and server processes.
- Queues, topics, subscriptions, and consumer groups.
- Accounts, tokens, and sessions.
- Cache keys and distributed locks.
- Bucket names, objects, and cloud resources.

Namespace resources by `runId`, `workerId`, or `testId` to avoid collisions. For ports, prefer dynamic port allocation or server mechanisms picking free ports. For files, create isolated temp folders and delete only the test's own folder.

### 11.2. Safely Shared Resources

Some resources can be shared if immutable or properly synchronized, such as container images, read-only contract schemas, or build artifacts. However, caches mutate, configs get updated, and seed data can be modified. Classify resources before sharing them.

### 11.3. Limiting Parallelism

Adding more workers does not always speed up suites. Once databases, CPU, memory, or dependent services saturate, extra workers lengthen individual test times, increase timeouts, and destabilize outcomes. Measure total duration alongside resource utilization to find the sweet spot for parallelism.

## 12. Detecting and Fixing Order-Dependent Tests

Order-dependent tests typically show up as passing when running the whole suite yet failing when run alone or in reversed order.

Common causes:

- Earlier tests create data that later tests implicitly rely on.
- Tests mutate global configuration without restoring it.
- Tests share stateful mocks or singletons.
- Tests leave queues, caches, files, or databases uncleaned.
- Tests assume the host machine's clock, time zone, or locale.
- Tests spawn background work without awaiting or stopping threads.
- Tests rely on query return ordering lacking `ORDER BY`.

### 12.1. How to Locate the Bug

1. Run the failing test alone in a clean environment.
2. Run the test repeatedly to see if outcomes vary.
3. Run the test before and after suspected tests to identify state interference.
4. Reverse or shuffle execution order if the framework supports it.
5. Run with varying worker counts to expose resource contention.
6. Log setup, data, timestamps, threads, and relevant resources.

### 12.2. How to Fix It

- Create required data directly inside the test.
- Use dependency injection instead of stateful global variables.
- Reset or isolate state before and after each test.
- Use dedicated transactions or namespaces where appropriate.
- Wait on explicit conditions and stop background processes.
- Sort query results explicitly if order is part of expected behavior.
- Move environment-dependent behaviors to integration tests with managed setup.

Never fix order dependence by forcing tests into a fixed sequence when order is not part of product behavior. That merely masks coupling and hinders scaling the suite.

## 13. Monitoring Budgets and Independence

Teams should track metrics revealing budget consumption and declining independence.

| Metric | What to Observe | Signs Requiring Investigation |
|---|---|---|
| Total suite duration | Actual duration vs. budget | Upward trend across builds. |
| Duration by test or group | Slowest tests and groups | A single test consumes most of the budget. |
| Setup and teardown | Ratio of environment time to execution time | Provisioning or cleanup dominates runtime. |
| Flaky rate | Frequency of unstable results | Rising retries or differing results across runners. |
| Order dependence | Results when run alone, shuffled, and in full suite | Test passes only when another test precedes it. |
| Parallel safety | Results when scaling workers | Data, port, or resource collision errors. |
| Queue time | Wait time for runners and environments | Developers wait long despite fast suite execution. |
| Failure diagnosis time | Time to find root cause on test failure | Logs lack context or tests own too many responsibilities. |

Track trends and percentiles rather than looking at a single run. When budgets are exceeded, reports should show which group, which time component, and known or unknown root causes.

## 14. Practical Example: Budgets and Independence for Order Service

Suppose Order Service has unit tests for pricing rules, component tests for order handling, contract tests with Payment Service, and integration tests with databases and message brokers.

### 14.1. Illustrative Budgets

| Group | Target Time | Control Approach |
|---|---:|---|
| Unit | 2 minutes | No network access; lightweight fixtures; track slow tests. |
| Component | 4 minutes | Initialize service once per suite; per-test isolated data. |
| Contract | 3 minutes | Versioned contract artifacts; provider verification clearly separated. |
| Integration | 8 minutes | Database and broker containers; measure setup, execution, cleanup separately. |

These are example budgets for a hypothetical project. When test counts, CI capacity, or complexity differ, measure and establish new targets.

### 14.2. Independence Criteria

- Each unit test creates its own customer, product, and pricing data.
- Component tests use dedicated namespaces or transactions and do not rely on orders from other tests.
- Contract tests use explicit schemas and provider versions without relying on stale contract caches.
- Integration tests create order data with unique IDs, verifying database state and emitted messages.
- Cleanup deletes only data from the current run.
- Under parallel execution, each worker gets isolated database and queue namespaces.

### 14.3. An Order-Dependence Bug

Suppose `createsOrder` creates a customer with a fixed email and leaves it behind after the test. `rejectsDuplicateEmail` assumes that email does not yet exist. Run alone, the second test passes; run in the full suite after `createsOrder`, it fails.

The fix is for each test to generate a unique email or use isolated fixtures while cleaning up created data. Never force `rejectsDuplicateEmail` to run before `createsOrder`, as ordering is not a business rule.

### 14.4. A Suite Exceeding Budget

Suppose the integration suite jumps from 8 to 17 minutes. Detailed profiling shows 6 minutes starting the broker and database, 2 minutes running migrations, and the rest in execution and cleanup. The team can explore reusing containers across a suite run, running migrations once on an isolated database, splitting suites by boundary, or tuning queries. After changes, re-verify independence and parallel safety.

## 15. Process for Establishing and Maintaining Budgets

Teams can apply this workflow:

1. **Classify test groups:** define unit, component, contract, integration, and broader groups by real scope.
2. **Measure baseline:** record total time, per-phase time, runner queue time, and cross-run variance.
3. **Define feedback goals:** agree on target turnaround times per pipeline trigger.
4. **Allocate component budgets:** split budgets across setup, execution, teardown, and reporting; set alert thresholds.
5. **Define independence criteria:** establish data setup, state isolation, clock control, resource partitioning, and cleanup rules.
6. **Verify independence:** run standalone, repeatedly, in shuffled order, and in parallel at representative worker counts.
7. **Structure pipelines:** place groups at appropriate stages, prioritizing fast feedback while still protecting critical risks.
8. **Monitor and optimize:** analyze slow tests, flakiness, queue times, and resource contention before altering budgets.
9. **Review periodically:** update budgets as test counts, architecture, infrastructure, or feedback needs evolve.

## 16. Self-Check

Before adding a test group to a pipeline, ask:

- Does the test group have clear goals and a time budget?
- Are measurement start and end points agreed upon?
- Are setup, execution, teardown, and queueing times tracked separately?
- Is the budget grounded in real data and feedback needs?
- Can every test run alone and prepare its own required data?
- Are results stable across repeated runs and shuffled ordering?
- Are data, files, queues, ports, and mutable resources isolated?
- Is cleanup strictly scoped to test-owned resources?
- Can the group run in parallel within designed resource limits?
- Do timeouts and retries aid diagnosis rather than masking defects?
- When budgets are exceeded, can the team identify the time component and root cause?

## Conclusion

Time budgets help each test group deliver feedback on a cadence matching its role; independence criteria ensure outcomes never depend on ordering, leftover state, or other tests. Unit tests need rapid feedback and isolated logic; component, contract, and integration tests need dedicated budgets for environments, data, and real interactions. By measuring time per phase, isolating state, verifying repeatability, and monitoring trends, teams keep pipelines fast while maintaining reliable test evidence.
