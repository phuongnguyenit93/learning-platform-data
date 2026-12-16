# Preserving Repeatability with Identical Inputs

A reliable test must yield consistent outcomes when rerun with the same inputs and defined conditions. If the same commit, data, configuration, and environment produce alternating PASS and FAIL results, the team cannot tell whether a code change actually introduced a bug or whether the outcome was skewed by timing, shared data, execution order, or external state.

**Determinism** describes whether an execution produces the same result when relevant inputs and conditions are held constant. **Repeatability** describes rerunning a test under the same conditions and observing consistent results. **Reproducibility** typically requires another person or environment to recreate the result from the same source code, data, configuration, and documented instructions. Teams may use slightly different terminology; what matters is specifying which conditions are held fixed and what level of evidence is required.

This article explains how to identify sources of nondeterminism; control clocks, randomness, ordering, concurrency, data, and environments; isolate tests; create replayable seeds; and retain evidence so any run can be investigated or recreated.

## 1. Determinism, Repeatability, and Reproducibility

Three related concepts answer distinct questions:

| Concept | Question | Conditions Typically Held Fixed |
|---|---|---|
| Determinism | Do identical inputs and state yield the same outcome? | Inputs, state, algorithm, and relevant conditions |
| Repeatability | Does rerunning the test under the same conditions yield consistent outcomes? | Same machine/worker, build, data, and configuration |
| Reproducibility | Can another person or environment recreate the outcome? | Same source, dependencies, data, configuration, and recorded procedure |

A deterministic test may still fail to be reproducible if dependency versions or environment details go unrecorded. A test may be repeatable on a developer laptop yet fail in CI due to differing timezones, locales, filesystems, or concurrency.

The practical goal is building tests with controlled inputs, minimal hidden dependencies, and enough captured context to recreate the run. Not every distributed system can match byte-for-byte in every respect; in those cases, define which parts must be deterministic and which are verified by invariants, tolerance ranges, or statistical criteria.

## 2. What Constitutes the Inputs of a Test Run?

Test method arguments are not the only inputs. Outcomes also depend on state and environmental conditions.

A test run can depend on:

- Source code, commit, and build artifacts.
- JDK, runtime, compiler, and test framework versions.
- Dependency and plugin versions.
- Test data, fixtures, seeds, and database state.
- Environment variables, system properties, and feature flags.
- Clock, timezone, locale, and character encoding.
- Random seeds and data-generation algorithms.
- Test order, collection order, and thread scheduling.
- Network responses, service availability, and latency.
- Filesystem, working directory, and file permissions.
- CPU, memory, thread scheduling, and resource limits.
- Browser, operating system, container image, and architecture.

Any factor capable of changing the outcome without being declared or controlled by the test is a hidden dependency. Hidden dependencies are a primary source of flaky tests and hard-to-reproduce bugs.

## 3. Recognizing Symptoms of Nondeterministic Tests

Common warning signs:

- On the same commit, a test alternates PASS and FAIL without code changes.
- Running the test alone passes; running the full suite fails.
- Rerunning immediately makes the failure vanish.
- Failures occur only in CI or on specific worker types.
- Outcomes depend on time of day, day of month, or timezone.
- The test depends on previously executed tests.
- Failures appear only under parallel execution.
- Duplicate data or shifting IDs break assertions.
- Tests rely on fixed sleeps and occasionally time out.
- Tests call external APIs or shared databases.
- Assertions compare collections lacking a stable order.
- Failures emerge after multiple runs due to accumulated state.

Not every intermittent failure is a test flaw. A genuine concurrency defect or external-dependency bug may also surface only intermittently. Retain seeds, environment details, events, and logs to separate unstable tests from product defects.

## 4. Inventorying Sources of Nondeterminism

You can start with the following inventory table:

| Source of Variation | Example | How to Control |
|---|---|---|
| Time | `now()`, expiration dates, timeouts | Inject `Clock`, use fixed clocks |
| Randomness | UUIDs, random numbers, fuzz data | Explicit seeds, record seeds |
| Ordering | Hash maps, queries without `ORDER BY` | Sort by stable keys |
| Concurrency | Race conditions, shared mutable state | Isolation, synchronization |
| Asynchrony | Sleeping fixed durations, delayed callbacks | Await conditions with deadlines |
| External services | Responses, latency, rate limits | Contract-tested stubs or controlled sandboxes |
| Database | Leftover data from prior runs | Dedicated fixtures, rollbacks, or cleanup |
| Environment | Locale, timezone, env vars | Pin configuration and record manifest |
| Filesystem | Paths, file order, line endings | Dedicated temp directories, normalize |
| Resources | CPU, memory, thread pools | Explicit limits and saturation monitoring |

Do not pin everything mechanically. Identify which factors affect the test's outcome, then either promote them to explicit inputs or isolate them from the test.

## 5. Controlling Time via Clock Injection

A test reading system time directly varies with when it executes:

~~~java
public boolean isExpired(Instant expiresAt) {
    return Instant.now().isAfter(expiresAt);
}
~~~

Tests may pass or fail depending on execution timing, especially when fixture data sits close to expiration boundaries.

The fix is injecting `Clock` as a dependency:

~~~java
public final class ExpiryService {
    private final Clock clock;

    public ExpiryService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return clock.instant().isAfter(expiresAt);
    }
}
~~~

Tests supply a fixed clock:

~~~java
@Test
void marksResourceExpiredAtExpectedInstant() {
    Instant now = Instant.parse("2026-12-11T04:00:00Z");
    Clock fixedClock = Clock.fixed(now, ZoneOffset.UTC);

    ExpiryService service = new ExpiryService(fixedClock);

    assertTrue(service.isExpired(
        Instant.parse("2026-12-11T03:59:59Z")
    ));
}
~~~

Tests pin the exact point in time and verify boundary conditions accurately. For logic requiring time progression, use a controllable fake clock rather than waiting on the real clock.

Avoid mutating a process-wide global clock when tests run in parallel. Per-test clock dependencies are safer.

## 6. Testing Time Boundaries

Time-related bugs frequently cluster at boundaries:

- Exactly at the expiration instant.
- Midnight day transitions.
- Month-end, year-end, and leap years.
- Daylight Saving Time transitions.
- Timestamps with or without timezones.
- Millisecond, microsecond, or nanosecond precision.
- Clock skew between services.
- Database-stored timestamps vs. JVM time.

Explicitly define whether comparisons are `isBefore`, `isAfter`, or boundary-inclusive. For example, "expired at or after `expiresAt`" differs from "expired strictly after `expiresAt`".

Use `Instant` for absolute points on the timeline and `ZoneId` when business rules bind to a local timezone. Never rely on the test runner's default timezone.

## 7. Controlling Randomness with Explicit Seeds

Randomness helps generate broad datasets and uncover edge cases, yet failing to store the seed makes failures hard to replay.

Deterministic seed example:

~~~java
long seed = 4815162342L;
Random random = new Random(seed);

int quantity = random.nextInt(100);
String suffix = Integer.toString(random.nextInt(1_000_000));
~~~

With the same algorithm and seed, the generated sequence can be recreated. On failure, record the seed in output or test reports.

Do not use unseeded `new Random()` in tests needing exact replay. Also record the algorithm or data-generation library version if replay depends on a specific implementation.

For random UUIDs, inject an ID generator or use fixed IDs in tests. Do not depend on exact random UUID values when the goal is solely verifying structure or uniqueness.

## 8. Property-Based Testing and Replay Seeds

Property-based testing generates numerous inputs to verify a general invariant instead of one example. For example, for any list of numbers, a sort function must return a non-decreasing list preserving all original elements.

Record:

- Generator seed.
- Case or iteration count.
- Data size bounds.
- Shrinking path or minimized counterexample if provided by the framework.
- Framework and generator versions.
- Configuration parameters.

On failure, rerun using the recorded seed. When the framework supports shrinking, save the final counterexample as well, since it is usually easier to read and replay than the entire random stream.

Seeds replay the data-generation stream, yet they do not control other nondeterministic sources such as wall clocks, networks, thread scheduling, or shared databases. Replay requires holding those relevant conditions consistent too.

## 9. Avoiding Reliance on Collection Ordering

Some collections make no iteration-order guarantee. Database queries likewise make no ordering guarantee without `ORDER BY`.

Assertions like the following can flake:

~~~java
assertEquals(List.of("alpha", "beta", "gamma"),
             new ArrayList<>(resultSet));
~~~

If order is not part of the contract, compare as sets:

~~~java
assertEquals(
    Set.of("alpha", "beta", "gamma"),
    new HashSet<>(resultSet)
);
~~~

If order is a business requirement, enforce ordering explicitly in code or queries:

~~~sql
SELECT id, created_at
FROM orders
WHERE run_id = :run_id
ORDER BY created_at ASC, id ASC;
~~~

Add a unique secondary key so results stay stable when multiple rows share the same `created_at`. Never rely on insertion order or incidental database engine order.

## 10. Isolating Test Data and Shared State

Tests can depend on records created or deleted by earlier tests. When a suite executes in a different order, results change.

Measures:

- Give each test or test run its own namespace or tenant.
- Create explicit fixtures before the test runs.
- Never rely on leftover data from previous runs.
- Use transaction rollback when all operations run within the same database transaction.
- Clean up by `run_id` respecting foreign-key order when rollback is unsuitable.
- Avoid fixed IDs in shared databases.
- Never let tests mutate shared reference data.
- Reset caches or stateful dependencies when needed.
- Document which resources are shared and which belong solely to the test.

An isolated test must pass whether run alone, inside the suite, or after any other test while satisfying the same acceptance criteria.

## 11. Transaction Rollback Is Not a Universal Solution

Transaction rollback works well for database tests when every mutation occurs within the same connection and transaction. However, it does not automatically roll back:

- Transactions opened on separate connections.
- Messages published to a broker.
- Emails or webhooks dispatched externally.
- Files written to object storage.
- Side effects in external services.
- Background workers processing after the test transaction ends.

In those cases, use dedicated namespaces, fake dependencies, outbox test harnesses, or ownership-scoped cleanup. Never assume a test exiting means every side effect vanished.

When using transaction-scoped fixtures, ensure application code and test code join the same transaction as supported by the framework. If a service opens an independent connection, the test's transaction will not cover those operations.

## 12. Controlling Parallel Test Execution

Parallel execution accelerates feedback yet exposes shared state and race conditions.

Common conflict sources:

- Two tests using the same username or business key.
- Two tests deleting the same fixture.
- Shared mutable static variables.
- Writing to the same file.
- Mutating system properties or default timezones simultaneously.
- Sharing one queue, topic, or database schema.
- One test modifying data while another reads it.

Mitigations:

- Scope data and namespaces per test or run.
- Use isolated temporary directories.
- Avoid mutable static state.
- Restore system properties in `finally`.
- Apply locks when a resource must be shared.
- Flag tests unsafe for parallel execution.
- Verify suites in both parallel and serial modes.

Do not disable parallelism across the entire suite simply to hide bugs. If a test genuinely requires exclusive access to a resource, declare an explicit resource lock or dedicated serial group and document why.

## 13. Synchronizing Async Work with Conditions Instead of Sleep

Tests using fixed sleeps suffer two flaws: wasting time when tasks finish early, and still failing when CI slows down.

Flaky pattern:

~~~java
startBackgroundJob();
Thread.sleep(1000);
assertTrue(job.isCompleted());
~~~

Instead, await a condition with a deadline:

~~~java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .until(job::isCompleted);
~~~

This follows the Awaitility style; use your framework's equivalent primitive. The deadline should match the test SLA; on timeout, reports should capture final state, poll count, and job details.

Avoid tight busy loops or overly aggressive polling that spikes load. Synchronize via latches, futures, events, or conditions whenever possible; use bounded polling when no direct completion signal exists.

## 14. Controlling Concurrency in Tests

Concurrency tests verify contention behavior, yet they should not rely on incidental thread scheduling.

Use `CountDownLatch`, `CyclicBarrier`, `Phaser`, or equivalent primitives to coordinate starting points and synchronization gates.

Example:

~~~java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);
ExecutorService pool = Executors.newFixedThreadPool(2);

try {
    Future<?> first = pool.submit(() -> {
        ready.countDown();
        start.await();
        performConcurrentOperation();
        return null;
    });
    Future<?> second = pool.submit(() -> {
        ready.countDown();
        start.await();
        performConcurrentOperation();
        return null;
    });

    boolean bothReady = ready.await(5, TimeUnit.SECONDS);
    start.countDown();
    assertTrue(bothReady, "Workers did not reach the barrier");

    first.get(5, TimeUnit.SECONDS);
    second.get(5, TimeUnit.SECONDS);
} finally {
    start.countDown();
    pool.shutdownNow();
    assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
}
~~~

This synchronizes both workers before executing the operation simultaneously. §Future.get§ propagates worker exceptions back to the test thread; §finally§ releases the barrier and shuts down the executor even when an assertion or worker fails. In production-grade tests, select appropriate deadlines and ensure cleanup does not mask the original exception.

A solid concurrency test defines invariants that must hold—such as only one transaction created or zero lost updates. It should not require Thread A to always finish before Thread B unless that specific ordering is under test.

## 15. Controlling External Dependencies

External services can alter responses, data, quotas, and latency. To keep logic tests stable:

- Use versioned stubs or mocks for responses.
- Verify stubs against contracts or schemas.
- Never call production endpoints in unit tests.
- Reserve sandboxes for targeted integration tests.
- Record endpoint environments and provider versions.
- Create isolated synthetic test data.
- Control retry and timeout configurations.
- Never depend on public APIs lacking SLAs in mandatory test suites.

Tests using mocks verify only how the consumer handles simulated responses. For critical flows, pair them with contract verification or integration tests to confirm compatibility with the real provider.

Do not mock away everything in end-to-end tests. Keep real dependencies at the boundaries you intend to verify and stub out only components outside test scope.

## 16. Pinning Environments and Dependencies

Tests can behave differently between developer laptops and CI due to runtime or dependency mismatches.

Record and control:

- JDK/runtime version.
- Build tool and plugin versions.
- Dependency lockfiles or version catalogs.
- Container image digests.
- Database and broker versions.
- Browser and driver versions.
- Operating system/architecture when relevant to outcomes.
- Locale, timezone, and charset.
- Non-secret environment variables and feature flags.

Prefer pinned versions or lockfiles over unconstrained version ranges. Container tags can be overwritten; digests uniquely identify exact images. Never embed secrets in manifests; record only variable names or safe fingerprints.

## 17. Standardizing Locales, Timezones, and Encoding

Tests handling text, dates, and numbers can depend on host defaults.

Examples:

- Decimals using periods vs. commas.
- `03/04/2026` parsed as April 3 vs. March 4.
- Text sorting varying by collation.
- Unicode normalization producing visually identical strings with different bytes.
- Files using CRLF vs. LF.
- Default charsets other than UTF-8.

In tests, declare locales and timezones explicitly. Use unambiguous formats like ISO-8601 for timestamps and UTF-8 for files. When testing locale rules, pass the target locale explicitly rather than relying on OS settings.

Do not alter global default locales or timezones during parallel execution if other tests could be affected. Pass configuration directly into components under test.

## 18. Making Tests Hermetic

A hermetic test controls all required dependencies and relies on zero undeclared external state. The goal is that with unchanged inputs, the test runs reliably without depending on unrelated external services.

A near-hermetic test typically:

- Uses fixtures stored in the repository or versioned artifacts.
- Spins up dedicated databases or containers.
- Uses fake clocks and seeded randomness.
- Uses local servers or stubs for dependencies.
- Makes no outbound Internet calls.
- Uses isolated temporary directories and cleans them up.
- Does not rely on pre-existing files or processes on the host.
- Declares all required configuration within test setup.

Hermetic does not mean mock-only. Integration tests can run against real containers built from pinned digests with controlled datasets. Tests that genuinely require shared sandboxes or live environments should be grouped into a separate suite with documented operating conditions.

## 19. Avoiding Test-Order Dependencies

A test suite should never require Test A to run before Test B to prepare implicit state. If sequence is part of a business scenario, model it inside a single test or explicitly managed workflow fixture.

Symptoms of order dependency:

- Running a class alone passes; running the full suite fails.
- A test fails only when placed after a specific preceding test.
- Rerunning after the suite completes passes.
- Static caches or singletons retain state.
- Prior test data was not cleaned up.
- Tests hardcode fixed IDs or ports.

How to diagnose:

1. Run the failing test standalone.
2. Run the enclosing class or package.
3. Run the suite in its original order.
4. Try reverse order or shuffled order if supported by the runner.
5. Record the order seed and identify the test leaking state.
6. Inspect setup/teardown hooks and shared resources.

Fix the root cause by isolating fixtures and state. Do not lock test execution order just to mask hidden coupling unless sequence is an explicit requirement of a workflow test.

## 20. Making Seeds and Test Data Traceable

Each run can emit a manifest:

~~~yaml
test_run:
  run_id: RUN-2026-042
  commit: 4a81d9c
  runtime: "JDK 21.0.x"
  build_tool: "Gradle 8.x"
  timezone: UTC
  locale: en-US
  random_seed: 4815162342
  dataset_version: orders-fixture-v7
  database_image: postgres@sha256:example-digest
  parallelism: 4
~~~

This structure is illustrative; populate real versions and digests. Never record credentials, tokens, or personal data. Record profile names, versions, and reference IDs instead of sensitive values.

Link manifests to test reports, logs, and artifacts. When a failure occurs, the team can pull the exact commit, seed, dataset, and dependency versions to replay it.

## 21. Test Retries Do Not Replace Determinism

Retries can help detect intermittent bugs, yet reporting only the final pass hides defects.

For example, a test fails on attempt one and passes on retry. Recording only `PASS` erases the fact that the first attempt failed.

When retries are used:

- Retain the outcome of every attempt.
- Record the seed, environment, and timestamp of each attempt.
- Distinguish infrastructure retries from assertion-failure retries.
- Enforce clear retry limits.
- Keep inputs unchanged across attempts unless testing retry logic itself.
- Track flaky rates and file defects when thresholds are exceeded.
- Never use retries to treat an unstable test as reliable.

A test passing only after retry still demands investigation. Retries are a diagnostic tool or short-term mitigation, not a cure for nondeterminism.

## 22. Distinguishing Flaky Tests from Real Concurrency Defects

A flaky test produces inconsistent results under supposedly identical conditions. However, real concurrency bugs can also manifest intermittently.

Verify:

- Is there a race condition in the product code?
- Does the test rely on shared state or shared fixtures?
- Did a dependency alter its response or data?
- Are wait thresholds too short?
- Can requests or events arrive out of order?
- Is the CI runner resource-constrained?
- Does the failure reproduce under different seeds or schedules?

If the root cause is a race condition in product code, never dismiss it as merely a "flaky test" because it is hard to trigger. Preserve logs, traces, and concurrency evidence for remediation.

## 23. Verifying Test Independence

A healthy test suite satisfies these checks:

- Runs standalone per test.
- Runs as a full class.
- Runs as a full suite.
- Runs across varying parallelism levels.
- Repeats cleanly multiple times on the same build.
- Runs on a clean worker.
- Runs identically given the same manifest and seed.
- Runs across supported environments when reproducibility is required.

Outputs do not need byte-for-byte equality when permitted timestamps or random IDs vary. In those cases, normalize outputs or assert defined invariants—without ignoring meaningful business discrepancies.

## 24. Example Flaky-Test Investigation Workflow

Suppose `OrderExpiryTest` fails intermittently in CI:

~~~text
Expected: EXPIRED
Actual:   ACTIVE
~~~

Workflow:

1. Capture commit, Run ID, worker, timezone, and timestamp.
2. Check whether the test or product calls `Instant.now()` directly.
3. Check whether fixture `expiresAt` sits too close to execution time.
4. Rerun with a fixed clock.
5. Run the test standalone and inside the suite.
6. Check parallel execution and shared database rows.
7. Capture test order and random seed if applicable.
8. Add a regression test for the identified boundary.
9. Rerun the suite under identical conditions on a clean worker.

If a fixed clock stabilizes the test, the root cause is likely a time dependency. If it fails only in parallel, check shared state or races. If it still fails on a single worker with an identical manifest, inspect runtime, filesystem, resource pressure, and external data.

## 25. Checklist for Preserving Repeatability

~~~markdown
# Deterministic and repeatable test checklist

## Inputs and environment
- [ ] Commit and build artifacts are uniquely identified
- [ ] Runtime, dependency, and plugin versions are pinned
- [ ] Datasets and fixtures are versioned
- [ ] Environment variables and feature flags are recorded
- [ ] Locale, timezone, and encoding are explicitly set
- [ ] Container/image versions or digests are recorded

## Sources of nondeterminism
- [ ] Clocks are injected or controlled
- [ ] Random seeds are declared and saved
- [ ] ID generation is controllable when required
- [ ] Collection and query ordering are deterministic
- [ ] External dependencies are controlled
- [ ] Async tests await conditions with explicit deadlines
- [ ] Concurrency and shared state are verified

## Isolation
- [ ] Each test owns isolated fixtures and namespaces
- [ ] No reliance on preceding tests
- [ ] Cleanup/rollback covers all side effects
- [ ] Temp files, ports, queues, and databases do not collide
- [ ] Parallel mode exposes no shared mutable state

## Evidence and replay
- [ ] Run ID, seed, and environment manifest are saved
- [ ] Attempt history is preserved when retries occur
- [ ] Failure logs/traces link to the test case
- [ ] Exact seed and dataset can be replayed
- [ ] CI supports repeated runs and clean workers as needed
~~~

Tailor the checklist to the test layer: unit, integration, browser, load, and distributed workflow tests carry distinct sources of variation.

## 26. Integrating Repeatability Checks into CI/CD

Structure verification across layers:

- Unit tests run frequently with fixed clocks, seeded randomness, and isolated fixtures.
- Critical tests run repeatedly to catch latent nondeterminism.
- Suites run in both serial and parallel modes on appropriate schedules.
- Integration tests use pinned dependencies or dedicated containers.
- Nightly suites run on clean workers to verify reproducibility.
- Property-based tests archive seeds and counterexamples.
- Test reports store manifests, attempt histories, and environment fingerprints.

You do not need to rerun the entire suite dozens of times on every pull request. Target tests with flaky history or concurrency risk for repeated runs; run full suites periodically. When instability surfaces, pipelines must retain logs and flag it clearly rather than hiding failures behind retries.

Track key metrics:

- Pass/fail rate per attempt.
- Count of new and open flaky tests.
- Percentage of tests passing on clean workers.
- Percentage of tests passing both standalone and in-suite.
- Failures linked to clocks, randomness, ordering, concurrency, or external dependencies.
- Time from flaky detection to root-cause resolution.

## 27. Closing Principles

Preserving repeatability begins by making inputs explicit and eliminating hidden dependencies. Clocks, randomness, data, ordering, concurrency, external services, and environments must all be controlled or recorded. Tests must prepare their own data, isolate state, synchronize async work via bounded conditions, and save complete manifests for replay.

Repeatability is more than rerunning a command and seeing `PASS`. You must know whether the run shared the same commit, seed, dataset, dependencies, timezone, and resource profile. Reproducibility goes further, ensuring another engineer or clean worker can recreate results from captured records.

Maintain traceability across **test input → environment manifest → clock/random seed → fixture/state → execution order/concurrency → test result → attempt history → replay evidence**. With these links intact, teams can separate product defects from unstable tests and trust regression signals in CI/CD.
