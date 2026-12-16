# JUnit to Describe Hypotheses and Pass Criteria

A reliability test must answer two questions: how is the system expected to respond when a failure condition occurs, and what evidence is sufficient to conclude that this behavior has passed? JUnit helps turn these two questions into an executable specification. The test name, input data, fault condition, workload, observations, and assertions must express the same hypothesis; the test result must indicate what was verified, within what scope, and under what limits.

JUnit does not create a complete reliability experiment on its own. It orchestrates the test, prepares the fixture, invokes the system, verifies the results, and reports. Generating load, injecting network faults, switching primary nodes, collecting metrics, or reconciling data typically requires an accompanying harness and infrastructure tooling. Therefore, a reliable JUnit test must confirm that the fault was actually activated, the workload actually met the required conditions, the observation data is complete, and cleanup finished. If any of those conditions is missing, the test should not declare that the system PASSED.

This lesson explains how to write hypotheses and pass criteria in JUnit 5 for SLI/SLO testing, soak testing, dependency failures, overload, failover, data consistency, and recovery against RTO/RPO. The focus is on measurable assertions, clear time boundaries, traceable evidence, and how to distinguish FAIL from INCONCLUSIVE.

## 1. The Role of JUnit in Reliability Testing

JUnit is a testing framework for Java. JUnit Jupiter provides annotations, lifecycle hooks, assertions, parameterized tests, extensions, and suite organization mechanisms. These capabilities help express a reliability scenario as repeatable steps:

1. Prepare the environment and data.
2. Record a baseline before inducing the fault.
3. Trigger the fault condition or workload.
4. Observe the behavior of the application and its dependencies.
5. Check SLIs/SLOs and business invariants.
6. Remove the fault and verify recovery.
7. Save evidence and release resources.

JUnit is well suited as the orchestration and verification layer. A test can call a fault injector management API, start a load profile, read metrics from a collector, query a database, and inspect business state. Those systems must have clear contracts so the test knows when the fault is active, the workload target is met, and the recovery state has stabilized.

A test method finishing with exit code 0 should not be treated as the sole proof. The test might have targeted the wrong service, the fault injector might have had no effect, the load generator might have saturated, or telemetry might have been lost. Those conditions must be verified before assertions about system behavior become meaningful.

## 2. Writing the Hypothesis Before Writing Assertions

A reliability hypothesis should clearly state the initial conditions, the experimental stimulus, the expected response, and the scope of the conclusion.

Expression template:

**When** a specific dependency fails or slows down under a defined workload, **then** the business journey must respond according to its designed contract, **within** latency, error rate, and data bounds, **and after** the dependency recovers, the system must converge to a stable state within the configured deadline.

Examples:
- When the Inventory API times out, the Order service must reject or transition to degraded behavior per contract, without holding request threads indefinitely.
- While the Payment provider fails, the number of retries to the provider does not exceed the retry budget and does not create duplicate charges.
- When the database primary fails over, the system must restore write capability within the defined RTO and must not lose acknowledged transactions beyond the RPO.
- During a long-running workload, post-GC heap, queue age, and error rate must not grow uncontrollably.

A good hypothesis avoids vague words such as "fast", "stable", or "unaffected" unless tied to a measurement method. Replace them with verifiable conditions: p99 below a threshold, zero duplicates in the test transaction set, replication watermark reached, or oldest queue age reduced to the specified level.

## 3. Turning a Hypothesis into Measurable Pass Criteria

Pass criteria need to define at least six components:

| Component | Question to Answer |
|---|---|
| Target | Which service, route, tenant, dependency, or data domain is being tested? |
| Initial state | What are the initial baseline, topology, version, and data? |
| Stimulus | Which fault or workload is triggered, where, and for how long? |
| Observation | Which metric, log, trace, event, or query proves the behavior? |
| Threshold | What are the threshold, measurement window, denominator, and deadline? |
| Recovery | What condition confirms the system has recovered and cleanup is complete? |

Examples of pass criteria:
- The fault injector confirms the rule is active on the right dependency.
- The load generator reaches at least the defined offered rate during the measurement window.
- The journey success rate is no lower than the approved threshold.
- p99 latency does not exceed the limit during the fault window, or the degraded response matches the contract.
- Retry attempts per request do not exceed the limit.
- There are zero duplicate business transactions in the test set.
- After the fault is removed, the backlog returns below the threshold within the recovery deadline.
- All resource leases and fault rules are released.

Each criterion must specify a data source and unit. For example, "low retries" is insufficient; specify retry count per original request, retry ratio over total requests, or total attempts at a dependency.

## 4. Structure of a JUnit Reliability Test

JUnit Jupiter uses annotations to define tests and lifecycles. A basic test can be organized into Arrange, Act, Assert, and Cleanup:

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class DependencyReliabilityTest {

    private ReliabilityFixture fixture;

    @BeforeEach
    void setUp() {
        fixture = ReliabilityFixture.openIsolated();
    }

    @Test
    void dependencyTimeoutDoesNotBreakTheWholeService() {
        // Arrange: baseline and isolated test data
        fixture.captureBaseline();

        // Act: inject a bounded dependency timeout
        fixture.failDependency("inventory", 2_000);

        // Assert: verify the declared behavior
        assertTrue(fixture.orderEndpointRemainsResponsive());
        assertTrue(fixture.retryBudgetWasRespected());
        assertEquals(0, fixture.duplicateOrderCount());
    }

    @AfterEach
    void tearDown() {
        if (fixture != null) {
            fixture.removeFaultsAndClose();
        }
    }
}
~~~

`ReliabilityFixture` is an illustrative abstraction for the environment harness; it is not a built-in JUnit API. In a real project, a fixture may include an HTTP client, database access, a fault injector client, metrics queries, and run metadata.

A test must ensure cleanup even when assertions fail. For critical resources, use `try`/`finally` and TTL-backed leases on the orchestration side so cleanup can still occur if the JVM test runner is killed. Relying solely on `@AfterEach` is insufficient for process crashes or runner disconnects.

## 5. Naming Tests to Express the Hypothesis

Test names should describe the condition and expected behavior. Names like `shouldWork` or `testReliability` do not help readers understand what is being proven.

Examples:
- `dependencyTimeoutDoesNotExhaustRequestWorkers`
- `retryAttemptsStayWithinTheConfiguredBudget`
- `failoverRestoresWritesWithinTheRecoveryObjective`
- `acknowledgedTransactionsSurvivePrimaryPromotion`
- `outboxEventsArePublishedAfterDatabaseCommit`
- `staleReplicaIsNotPromotedBeforeCatchUp`
- `soakRunDoesNotShowUnboundedHeapGrowth`
- `recoveredDependencyDrainsBacklogWithoutRetryStorm`

A method name does not replace a full description. Add a display name or nested classes to express the journey, fault, and environmental conditions.

~~~java
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

@DisplayName("Dependency failure reliability")
class DependencyFailureTests {

    @Nested
    @DisplayName("Inventory timeout")
    class InventoryTimeout {

        @Test
        @DisplayName("Request workers remain available while inventory is slow")
        void requestWorkersRemainAvailable() {
            // Scenario assertions
        }
    }
}
~~~

Display names should clearly state the test scope. Avoid putting sensitive data, tokens, or customer identifiers into test names and reports.

## 6. Separating Setup, Fault, Observation, and Recovery

Do not merge an entire scenario into one long, hard-to-read block of code. Split the test into phases with explicit states and evidence:

- **Setup:** create the run ID, data, workload profile, and resource leases.
- **Baseline:** measure state prior to the fault.
- **Arm fault:** send the fault injection request.
- **Confirm fault:** verify the target is actually experiencing the impact.
- **Exercise:** run requests or the workload.
- **Observe:** collect SLIs, metrics, logs, traces, and business state.
- **Remove fault:** remove the rule and verify removal.
- **Recover:** wait for the system to converge.
- **Reconcile:** reconcile data and side effects.
- **Cleanup:** release leases, fixtures, and temporary artifacts.

Each phase should have its own timeout. If the fault is not confirmed, the test cannot conclude the system endured the fault and passed. If the fault cannot be removed, resources must not be released as if the environment were clean.

Phases can be represented by an enum in the harness:

~~~java
enum ScenarioPhase {
    SETUP,
    BASELINE,
    FAULT_ARMED,
    FAULT_CONFIRMED,
    EXERCISE,
    OBSERVE,
    FAULT_REMOVED,
    RECOVER,
    RECONCILE,
    CLEANUP
}
~~~

Logging phase transitions with a run ID and timestamp helps investigation when a test times out or the runner stops mid-execution.

## 7. Using JUnit Assertions Appropriately

JUnit provides common assertions:
- `assertTrue` / `assertFalse` for boolean conditions.
- `assertEquals` / `assertNotEquals` for expected values.
- `assertThrows` for exceptions.
- `assertDoesNotThrow` for operations expected not to throw.
- `assertAll` for a group of independent conditions.
- `assertTimeout` for execution duration.
- `assertTimeoutPreemptively` for timeouts with thread interruption.

Do not choose an assertion merely for convenience. For instance, `assertTrue(response.isSuccessful())` is insufficient if the contract requires the transaction to be committed. You must inspect the business record or ledger state after the request.

Example of verifying a set of independent postconditions:

~~~java
import static org.junit.jupiter.api.Assertions.*;

assertAll(
    "recovered order service",
    () -> assertTrue(observation.successRate() >= 0.995),
    () -> assertTrue(observation.p99Millis() <= 800),
    () -> assertEquals(0, observation.duplicateTransactions()),
    () -> assertEquals(0, observation.unresolvedTransactions())
);
~~~

The thresholds in this example are illustrative. In real tests, take thresholds from an approved test specification rather than picking numbers to make the test pass.

Use `assertAll` for conditions that can be evaluated independently after the scenario completes. Do not group interdependent steps into `assertAll` if one step failing makes subsequent steps unsafe or meaningless.

## 8. Checking Timing Without Creating Flaky Tests

JUnit provides `assertTimeout` to verify that an execution block does not exceed a `Duration`. This assertion waits for the code block to finish before reporting if it exceeded the time limit; it does not stop the work when the deadline expires.

~~~java
import java.time.Duration;
import static org.junit.jupiter.api.Assertions.assertTimeout;

assertTimeout(Duration.ofSeconds(5), () -> {
    scenario.executeBoundedRequest();
});
~~~

`assertTimeoutPreemptively` can interrupt the execution thread when the timeout is exceeded, but the operation runs on a different thread. Interruption is not guaranteed to stop network calls, native code, or server-side work; it can also cause issues with `ThreadLocal` or transaction contexts. Do not rely on it as the sole mechanism to protect the system from hung requests.

For reliability tests:
- Configure timeouts on HTTP clients, database clients, and dependency calls.
- Propagate deadlines across hops if the system supports it.
- Set timeouts for the harness itself and the fault injector.
- Use `System.nanoTime()` to measure elapsed time within the same process.
- Use UTC timestamps to correlate events across machines.
- Verify that server-side work stopped or completed after a client timeout.

Do not use fixed `Thread.sleep()` calls to assume the system has recovered. Poll an observable condition with a reasonable deadline and poll interval.

## 9. Waiting for Convergence Using Observable Conditions

Many reliability behaviors are eventual: replicas catching up, circuit breakers closing, queues draining, or services returning to readiness. An immediate assertion can cause a false failure.

A polling library such as Awaitility can be used in integration tests. It is an additional library, not part of JUnit core:

~~~java
import static org.awaitility.Awaitility.await;
import java.time.Duration;

await()
    .atMost(Duration.ofSeconds(30))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() ->
        assertTrue(replica.appliedWatermark()
            .isAtLeast(requiredWatermark))
    );
~~~

The condition must reflect actual state. Do not poll a generic health endpoint if the goal is to verify data convergence. For replication, check the watermark or record version; for queues, check oldest message age and pending message count; for recovery, check synthetic transactions.

When the deadline expires, the report should save the last observed value, poll count, and elapsed wait time. This helps distinguish a slow state from a state that will never converge.

## 10. Writing Pass Criteria for SLIs/SLOs

An SLI/SLO test must define:
- Which journey is measured.
- Which requests belong in the denominator.
- Which errors count as failures.
- The measurement window and workload.
- The percentile or ratio to check.
- The telemetry source and completeness.
- How in-flight requests at the end of the window are handled.

Example hypothesis: during a 10-minute fault window, the service maintains the read journey success rate above the configured threshold and p99 does not exceed the latency objective. This condition is meaningful only if the generator achieves the offered load, the request sample size is large enough, and metrics are not dropped.

Do not compute p99 from a handful of requests and treat it as representative. Sample counts, histogram buckets, and percentile calculation methods must align with the threshold. If the collector drops samples or the generator fails to reach the target rate, the result may be `INCONCLUSIVE`.

JUnit example with an observation object:

~~~java
@Test
void readJourneyStaysWithinItsServiceObjective() {
    LoadRun load = loadHarness.start(readProfile);
    try {
        load.awaitTargetRate();

        Observation result = metrics.collectFor(Duration.ofMinutes(10));

        assertAll(
            () -> assertTrue(result.sampleCount() >= minimumSamples),
            () -> assertTrue(result.successRate() >= successThreshold),
            () -> assertTrue(result.p99Millis() <= p99Threshold),
            () -> assertTrue(result.telemetryComplete())
        );
    } finally {
        load.stopAndAwait();
    }
}
~~~

The interfaces and thresholds in this example represent a project-specific harness. Always verify that `stopAndAwait` actually stops the generator and does not leave load running after the test.

## 11. Testing Dependency Failures

A dependency failure scenario must distinguish the error seen by the caller from the confirmed fault at the callee. For example, if a test intends to verify an Inventory timeout but only observes Order returning 503, it is not yet known whether the fault injector actually affected Inventory.

Steps:
1. Record the dependency's baseline latency, error rate, and request rate.
2. Create a fault with a specific target: endpoint, namespace, instance, or request class.
3. Confirm the injector reports active status and the dependency shows the expected observable change.
4. Send a workload carrying a run ID and correlation ID.
5. Check timeouts, retries, circuit breakers, fallbacks, and business state.
6. Remove the fault and verify the dependency returns to normal.
7. Verify caller recovery and ensure no orphaned requests remain.

A set of assertions can include:
- Correct fault target.
- Fault duration within the expected window.
- Caller liveness does not restart due to dependency failure unless required by policy.
- Readiness/degraded behavior matches the contract.
- Retry attempts stay within budget.
- Request deadlines are respected.
- Zero duplicate side effects.
- Recovery completes within the deadline.

If the injector cannot confirm the fault, the test must stop and report inconclusive. Do not record `PASS` simply because the endpoint still returns success when the dependency may never have experienced the fault.

## 12. Testing Retry and Timeout Amplification

Retries can multiply call counts across multiple tiers. JUnit should verify attempt counts at each hop rather than counting only original requests.

Example:
- 1,000 original requests to Order.
- Each request generates at most 2 attempts to Inventory.
- Total attempts to Inventory do not exceed the limit corresponding to the retry policy.
- Retry ratio does not exceed the retry budget.
- Requests whose deadline has expired do not continue issuing new attempts.
- Client timeouts do not create duplicate transactions if the server has already committed.

Correlation between original requests and attempts is required. If only the total request count at the gateway is available, amplification at the dependency cannot be calculated.

JUnit can check an observation:

~~~java
@Test
void retryAttemptsStayWithinTheBudget() {
    RetryObservation result = scenario.runWithInventoryTimeout();

    assertAll(
        () -> assertTrue(result.originalRequests() > 0),
        () -> assertTrue(result.attemptsPerOriginalRequest()
            <= configuredAttemptLimit),
        () -> assertTrue(result.retryRatio() <= retryBudgetRatio),
        () -> assertEquals(0, result.duplicateBusinessEffects())
    );
}
~~~

Do not set retry counts based solely on assumptions about a library. Verify whether `maxAttempts` includes the initial call or only additional retries. Check retries at the client, gateway, service mesh, and callee.

## 13. Testing Overload and Admission Control

Overload must be tested under controlled conditions. JUnit orchestrates the generator and assertions; the load generator must prove it produced sufficient load.

Factors to define:
- Target/offered RPS.
- Achieved/sent RPS.
- Concurrent in-flight requests.
- Ramp-up and steady-state windows.
- Payload mix and business journeys.
- Generator CPU, memory, network, and socket saturation.
- Dependency quotas and capacity.
- Safe abort thresholds.

Pass criteria can include:
- The system rejects early when over capacity according to the status/response contract.
- Queues do not exceed bounds.
- Thread and connection pools do not grow unboundedly.
- Error rate and latency for the accepted portion of load still meet objectives.
- When load decreases, the backlog drains and the service recovers within the deadline.
- Rejected requests do not produce partial side effects outside the contract.

Do not mark an overload test as `PASS` if the load generator saturates before the SUT. In that case, the system has not endured the target load and the result must be `INCONCLUSIVE`.

## 14. Long-Running Testing (Soak Testing)

Soak tests uncover issues that accumulate over time: memory retention, thread leaks, connection leaks, queue growth, log volume, cache growth, retry accumulation, and gradual degradation.

JUnit can initiate, monitor, and terminate a soak run; do not cram a short loop into a test and call it a long-running test. A sustained workload profile, continuous telemetry, and time-series artifacts are required.

A hypothesis might be: under a steady workload for a defined duration, post-GC heap used, thread count, connection pool pending count, and oldest queue age show no uncontrolled upward trend; SLIs remain within objectives.

Criteria:
- Achieved workload rate stays within bounds.
- Samples and telemetry are complete.
- Post-GC heap shows a stable trend after warm-up.
- RSS does not approach the memory limit on an uncontrolled trend.
- Thread/connection counts do not grow abnormally.
- Queue oldest age and depth do not rise continuously.
- Error rate, retry ratio, and p99 do not drift beyond thresholds.
- Zero lost or duplicate transactions.
- After stopping load, the system drains and recovers.

Separate the warm-up window from steady-state measurement. Do not compare metrics before cache/JIT warm-up with steady-state if the goal is long-term trend analysis. Record the windows and how warm-up was excluded in the report.

## 15. Testing Failover and RTO

Failover tests must define the start point and end point of RTO. A practical definition can measure from the time the fault is confirmed to have removed service availability until representative synthetic transactions succeed steadily on the new target.

Do not use the time the failover command was sent as the sole start marker if failover has not yet occurred. Nor should you use the time the new process starts up as the end marker if users still cannot read/write.

A JUnit scenario needs to:
1. Record the baseline and transaction markers.
2. Trigger the fault on the primary within the approved scope.
3. Verify the primary loses availability or is fenced per the hypothesis.
4. Observe failover and role transition.
5. Send synthetic reads/writes according to the contract.
6. Record the recovery time.
7. Reconcile data and confirm only a valid writer exists.
8. Verify SLIs stabilize during the post-failover window.

An RTO pass criterion can require recovery duration to be less than the objective, but data and split-brain conditions must also be included. Recovering quickly while writing to two primaries is not a successful failover.

## 16. Testing RPO and Data Consistency

RPO concerns the amount of data that may be lost after an incident. Tests must distinguish sent transactions, committed/acknowledged transactions, and transactions with unknown outcomes.

Create transaction markers with monotonically increasing IDs or reconcilable sequences:
- Record the command ID and timestamp.
- Wait for commit acknowledgement from the system.
- Record the last acknowledged watermark.
- Trigger failover.
- Query the new target.
- Compare acknowledged transactions against recovered data.
- Measure the data loss interval according to the RPO definition.
- Check uniqueness and business invariants.

Do not conclude zero RPO simply from seeing no data loss in a small trial run. Record the replication mode, durability semantics, workload, failover point, and transaction count. For timed-out transactions with unknown outcomes, query status or reconcile before classifying them as lost.

Example assertions:

~~~java
assertAll(
    () -> assertTrue(recovery.rpoSeconds() <= rpoObjectiveSeconds),
    () -> assertEquals(0, recovery.missingAcknowledgedTransactions()),
    () -> assertEquals(0, recovery.duplicateTransactionIds()),
    () -> assertTrue(recovery.businessInvariantsHold())
);
~~~

The fields of the recovery observation are illustrative. Each criterion must be computed from an authoritative source and be traceable back to transaction markers.

## 17. Testing Eventual Consistency

In distributed systems, a write may commit at the source before appearing on a replica or read model. Tests must define the consistency contract:
- Read-your-writes.
- Monotonic reads.
- Eventual consistency within a deadline.
- Causal ordering.
- Version/sequence monotonicity.
- Older events not overwriting newer state.

An assertion reading immediately after a write may legitimately fail if the contract allows propagation delay. Conversely, waiting arbitrarily until data appears can mask an SLO violation.

Poll up to a specific deadline and record convergence time. Check versions or sequences rather than only checking whether a row exists. For event-driven projections, verify the event ID was processed and the read model applied the correct version.

Pass criteria can include:
- The read model converges to the committed version within 5 seconds.
- Versions do not regress across repeated reads.
- Duplicate events do not create duplicate side effects.
- Out-of-order events do not revert final state to an older version.
- After recovery, all required projections converge within the deadline.

## 18. Using ParameterizedTest for a Fault Matrix

JUnit 5 `ParameterizedTest` allows running the same hypothesis across multiple fault types or configurations. Ensure each invocation uses an independent fixture and data.

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

@ParameterizedTest
@ValueSource(strings = {
    "connection-reset",
    "slow-response",
    "http-503"
})
void dependencyFaultRespectsTheRequestContract(String faultType) {
    try (ReliabilityFixture fixture =
             ReliabilityFixture.openIsolated()) {
        ScenarioResult result = fixture.runDependencyFault(faultType);

        assertTrue(result.faultWasConfirmed(), faultType);
        assertTrue(result.requestContractWasRespected(), faultType);
        assertTrue(result.recoveredWithinObjective(), faultType);
    }
}
~~~

`ParameterizedTest` is useful for testing the same contract across multiple fault classes, timeouts, or retry settings. Do not expand the matrix too large if invocations share the same environment and create contention. Concurrency limits, resources, and runtime must be planned ahead.

If a fault type is unsupported by the environment, record it as `NOT RUN`/`INCONCLUSIVE` per policy. Do not silently skip it and report the whole matrix as `PASS`.

## 19. RepeatedTest and Stability Across Multiple Runs

`RepeatedTest` can verify whether a scenario is repeatable under similar conditions—for example, repeatedly cycling a circuit breaker from `CLOSED` to `OPEN` and recovering. However, repeating a test does not by itself create a soak test or provide full statistical verification.

~~~java
import org.junit.jupiter.api.RepeatedTest;
import org.junit.jupiter.api.RepetitionInfo;

@RepeatedTest(5)
void recoveryScenarioIsRepeatable(RepetitionInfo repetition) {
    try (ReliabilityFixture fixture =
             ReliabilityFixture.openIsolated(
                 "repetition-" + repetition.getCurrentRepetition())) {
        RecoveryResult result = fixture.executeRecoveryScenario();

        assertTrue(result.recovered());
        assertTrue(result.dataIsConsistent());
    }
}
~~~

Each repetition must have its own run ID, data, and resource scope, or be completely reset. If state from the previous run persists, later results may become order-dependent. Record each repetition's result separately rather than reporting only an aggregate result.

`RepeatedTest` does not replace soak duration, workload profiles, or confidence analysis. It only helps detect instability across independent runs.

## 20. Organizing Suites with Nested and Tag

Suites can be organized by journey or fault type:

~~~java
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Tag;

@Tag("reliability")
class OrderReliabilitySuite {

    @Nested
    class DependencyFailure {
        // Timeout, 5xx, connection reset
    }

    @Nested
    class Overload {
        // Admission, queue and recovery
    }

    @Nested
    class Failover {
        // Role change, RTO and RPO
    }

    @Nested
    class DataConsistency {
        // Replication, ordering and reconciliation
    }
}
~~~

Tags can distinguish smoke, integration, reliability, destructive, or long-running tests. A CI pipeline can run smoke tests on every commit, while running failover or soak tests in appropriate environments and maintenance windows.

Do not let tags hide unexecuted tests. Pipeline reports must show which tests were selected, which were excluded, and why. A suite running only unit tests does not prove distributed system reliability.

## 21. Managing Shared Resources During Parallel Execution

JUnit provides `@ResourceLock` to coordinate conflicts among tests within the same JUnit execution. It can be used for resource keys shared by tests in the same process:

~~~java
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(
    value = "staging-primary-failover",
    mode = ResourceAccessMode.READ_WRITE
)
@Test
void primaryFailoverIsSafe() {
    // Exclusive scenario
}
~~~

`ResourceLock` is not a distributed lock. It does not protect a resource when another pipeline or runner executes concurrently. For environments shared across multiple processes/CI jobs, an external orchestration semaphore or lease is required, with appropriate owner, expiry, and fencing.

A failover or restore test may need an exclusive lease. Independent read-only tests can use bounded quotas. Each test must release its lease after cleanup; if the runner is killed, lease TTLs and watchdogs must keep the environment safe.

Do not run two tests that simultaneously alter the primary, network policy, or authoritative data on the same target without a coordination design.

## 22. Extensions for Attaching Metadata and Lifecycle

JUnit Extensions allow reusing setup logic, parameter injection, and reporting. Extensions can be used to:
- Generate a run ID.
- Acquire a resource lease.
- Record test metadata.
- Start an evidence collector.
- Collect results when a test succeeds or fails.
- Execute cleanup and verify resources were released.

An extension needs a clear contract and must avoid swallowing cleanup exceptions. If the test fails and cleanup also fails, the report must preserve both pieces of information. Do not mask the root failure with a cleanup failure.

A simple approach is creating the fixture in `BeforeEach` and closing it in `AfterEach`. Extensions are helpful when multiple suites share the same workflow and need standardized metadata. Avoid building an overly complex generic framework for a few simple tests.

## 23. Fault Injection Assertions Must Confirm a Real Fault

A test might call the fault injector API, yet that request only confirms the command was sent. An active-state verification step is needed:
- The injector returns a resource ID and fault ID.
- The target selector matches the intended service/instance.
- Metrics or probes at the target show the fault is taking effect.
- Start and end times are recorded.
- The fault does not exceed its blast radius.
- After removal, state returns to normal.

If the test exercises the application while the fault is not yet active, the result does not prove the hypothesis. If the fault is active on the wrong target, the result is likewise invalid.

The fault controller should have a TTL and a kill switch. The test must store the fault ID for precise cleanup. Do not use a generic cleanup command that might remove another test's fault.

## 24. Assertions for Recovery and Cleanup

Recovery is not merely an endpoint returning 200 after the fault is removed. Verify that:
- The dependency truly recovered.
- Readiness and synthetic transactions pass.
- Retry rate returned to a reasonable baseline.
- The circuit breaker is not flapping.
- Queues/backlogs drained within the deadline.
- In-flight requests and workers were released.
- Data consistency and business invariants hold.
- No fault rules or leases created by the test remain.
- Resources can be allocated to the next run.

A test can `PASS` on SUT behavior yet `FAIL` on cleanup. That is still an operational failure of the test and can corrupt subsequent tests. Reports should separate the scenario outcome from the cleanup outcome.

Cleanup must be idempotent: calling it again must not cause additional effects and must not delete resources belonging to another run. For data, delete only fixtures carrying the test's ownership key.

## 25. Collecting Evidence from Multiple Sources

JUnit assertions need to rest on sourced observations. An evidence bundle typically includes:

| Source | Data |
|---|---|
| JUnit report | Test ID, start/end, assertions, exceptions, and outcome |
| Run metadata | Run ID, scenario, environment, version, and owner |
| Load generator | Offered/achieved rate, concurrency, errors, and saturation |
| Metrics | SLIs, latency histograms, CPU, memory, pools, and queues |
| Logs | Fault events, application errors, retries, and recovery transitions |
| Traces | Request paths, hop latencies, attempts, and correlation |
| Database | Transaction markers, versions, replication watermarks, and reconciliation |
| Broker | Publish acknowledgements, offsets, consumer lag, and redelivery |
| Fault controller | Fault requested, confirmed, removed, and target |
| Orchestrator | Pod/instance role, readiness, restarts, and endpoint routing |

All artifacts should be linked by run ID and time window. Use trace IDs for request-level correlation; avoid using unbounded IDs as metric labels. Synchronize timestamps across machines and record clock skew if present.

The JUnit report should contain safe paths or references to artifacts, without embedding secrets or large heap dumps into the shared report.

## 26. Classifying PASS, FAIL, INCONCLUSIVE, and ABORTED

Not every non-green test proves a SUT defect. Distinguish outcomes:

- **PASS:** the stimulus was confirmed, the workload was achieved, observations are complete, and all pass criteria are met.
- **FAIL:** test conditions were valid, but one or more system criteria were not met.
- **INCONCLUSIVE:** the fault was not confirmed, the generator did not reach target load, telemetry was missing, or the target was wrong, so no conclusion can be drawn.
- **ABORTED:** a safety guard or operator stopped the test before completion.
- **CLEANUP_FAILED:** the scenario finished, but resources/faults have not been verified as released.

JUnit can represent some cases as failed, aborted, or skipped, but reliability reports should store a separate classification so unexecuted tests are not confused with tests that `PASS`. JUnit `Assumptions` can abort a test when a prerequisite is absent; use them only when it is genuinely an unmet environmental precondition and the reason is recorded.

Do not turn every setup failure into skipped. If test configuration is wrong or the fixture fails to initialize due to a test harness regression, that may be a defect that needs fixing.

## 27. Avoiding Flaky Tests and False Conclusions

A flaky reliability test usually stems from one of these causes:
- Lack of data and resource isolation.
- Using fixed sleeps instead of convergence conditions.
- Relying on unsynchronized clocks.
- Unstable workloads or generators.
- Assertions based on too small a sample size.
- Failing to separate warm-up from the measurement window.
- Unconfirmed faults.
- Cleanup not completing before the next test.
- Parallel runs causing out-of-budget contention.
- Using preemptive timeouts while server-side work continues.
- Checking only a health endpoint instead of a business journey.

Ways to reduce flakiness:
1. Use independent fixtures and run IDs.
2. Set deadlines per phase.
3. Poll observable state.
4. Measure elapsed time with a monotonic clock.
5. Record baseline and achieved load.
6. Verify telemetry completeness.
7. Isolate or lock conflicting resources.
8. Verify both fault injection and cleanup.
9. Use thresholds sourced from SLOs or test specifications.
10. Retain artifacts from failed runs for investigation.

Do not keep increasing timeouts just to make a test green. If a test repeatedly needs more time, investigate workload, queues, resource contention, or environmental conditions.

## 28. Complete Test Example for Dependency Recovery

The following example illustrates the structure; harness interfaces must be implemented in the project:

~~~java
import java.time.Duration;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class InventoryRecoveryReliabilityTest {

    @Test
    void serviceRecoversAfterInventoryTimeoutIsRemoved() {
        try (ReliabilityFixture fixture =
                 ReliabilityFixture.openIsolated()) {

            Baseline baseline = fixture.captureBaseline();
            FaultHandle fault = fixture.injectTimeout(
                "inventory",
                Duration.ofSeconds(2)
            );

            try {
                assertTrue(fixture.faultIsConfirmed(fault));

                ScenarioObservation duringFault =
                    fixture.runOrderWorkload(Duration.ofMinutes(2));

                assertAll(
                    () -> assertTrue(duringFault.generatorReachedTarget()),
                    () -> assertTrue(duringFault.retryRatio()
                        <= fixture.retryBudget()),
                    () -> assertTrue(duringFault.orderContractRespected()),
                    () -> assertEquals(
                        0,
                        duringFault.duplicateBusinessEffects()
                    )
                );
            } finally {
                fixture.removeFault(fault);
            }

            RecoveryObservation recovery =
                fixture.awaitRecovery(Duration.ofSeconds(60));

            assertAll(
                () -> assertTrue(recovery.dependencyIsHealthy()),
                () -> assertTrue(recovery.syntheticOrderSucceeded()),
                () -> assertTrue(recovery.queueDrained()),
                () -> assertTrue(recovery.sliReturnedToObjective()),
                () -> assertTrue(recovery.noActiveFaults()),
                () -> assertTrue(recovery.noOutstandingLease())
            );
        }
    }
}
~~~

This example illustrates separating baseline, fault, workload, removal, and recovery. In a real implementation, save the baseline to the report, use approved deadlines and thresholds, ensure `removeFault` has confirmation, and if cleanup in `finally` fails, do not ignore that error.

## 29. Test Example for Failover and RTO/RPO

~~~java
@Test
void failoverRestoresServiceWithinObjectives() {
    try (FailoverFixture fixture = FailoverFixture.openIsolated()) {
        TransactionWatermark acknowledged =
            fixture.writeAcknowledgedMarkers();

        long startNanos = System.nanoTime();
        fixture.triggerPrimaryFailure();

        fixture.awaitNewPrimaryAndSyntheticWrite(
            Duration.ofSeconds(90)
        );

        long recoveryNanos = System.nanoTime() - startNanos;
        double recoverySeconds = recoveryNanos / 1_000_000_000.0;

        RecoveryEvidence evidence =
            fixture.reconcileAgainst(acknowledged);

        assertAll(
            () -> assertTrue(recoverySeconds
                <= fixture.rtoObjectiveSeconds()),
            () -> assertTrue(evidence.rpoSeconds()
                <= fixture.rpoObjectiveSeconds()),
            () -> assertEquals(0, evidence.missingAcknowledgedWrites()),
            () -> assertEquals(0, evidence.duplicateWrites()),
            () -> assertTrue(evidence.singleWriterInvariantHolds()),
            () -> assertTrue(evidence.syntheticJourneySucceeded())
        );
    }
}
~~~

The RTO start point in this example should be replaced by the timestamp when the fault is confirmed, not merely when the trigger was called if the injector has latency. The end point is a successful synthetic write with verified state, not merely the new primary reporting healthy.

RPO must be calculated from commit-acknowledged transactions and recovered data. For systems with unknown transactions, reconciliation must determine outcomes before classifying data as lost.

## 30. CI, Environments, and Execution-Time Tiering

Not every reliability test should run on every pull request. Suites can be tiered:
- **Fast contract/smoke:** checks configuration, API contracts, and non-destructive test logic.
- **Integration:** verifies transactions, dependencies, and data in an isolated environment.
- **Reliability fault tests:** controlled fault injection with leases and safety guards.
- **Long-running soak:** runs on a schedule or in a dedicated environment.
- **Failover/restore:** runs in prepared test windows with appropriate orchestration permissions.

CI must clearly report which suite ran. Do not conflate a green smoke result into a claim that the entire reliability suite passed. Destructive tests must have environment guards, target allowlists, resource leases, and overall timeouts.

A pipeline can use JUnit tags to select test groups, but an external scheduler still needs to limit concurrency per cluster, database, and fault domain. `@ResourceLock` only protects tests within the same execution; it does not replace distributed leases across runners.

## 31. Assertions Insufficient to Prove Reliability

Some checks look reasonable but are insufficient:
- Health endpoint returns 200: does not prove business journeys succeed.
- Process is still running: does not prove request threads still have capacity.
- New primary is promoted: does not prove the old writer was fenced.
- Broker received event: does not prove the consumer committed the effect.
- Queue depth dropped: does not prove data was neither lost nor duplicated.
- API returns 202: does not prove asynchronous work completed.
- Test did not throw an exception: does not prove the fault was active.
- Test finished under timeout: does not prove server-side work stopped.
- Replication lag is near 0: does not prove all acknowledged transactions exist on the replica.
- One test run succeeded: does not prove long-term behavior or rare probabilities.

Tie assertions to business invariants and evidence from authoritative sources. Every conclusion must state its scope, window, workload, and measurement limits.

## 32. Pre-Merge Checklist for a JUnit Reliability Test

- [ ] Test name expresses the hypothesis and expected behavior.
- [ ] Target, initial state, stimulus, observation, threshold, and recovery are described.
- [ ] Relevant service/module context and SLIs/SLOs are identified.
- [ ] Fixture uses isolated data and run IDs.
- [ ] Fault injector confirms the right target and active duration.
- [ ] Load generator proves achieved rate and absence of saturation.
- [ ] Timeouts and deadlines are placed at the appropriate hops.
- [ ] Retries, idempotency, and side effects are verified.
- [ ] Assertions use measurable thresholds and clear data sources.
- [ ] Eventual consistency is polled against a deadline, not arbitrarily slept.
- [ ] RTO/RPO have start/end markers and transaction evidence.
- [ ] Cleanup runs when tests fail and has a watchdog/TTL for runner crashes.
- [ ] Resource locks are appropriate; resources shared across CI runners have distributed coordination.
- [ ] Telemetry completeness and artifact references are checked.
- [ ] Outcomes distinguish `PASS`, `FAIL`, `INCONCLUSIVE`, `ABORTED`, and `CLEANUP_FAILED`.
- [ ] The test does not claim broader scope than actually measured.

JUnit helps express reliability hypotheses as executable and reviewable conditions. A test's value comes from consistency among hypothesis, stimulus, workload, observation, and assertions. Only when the fault is confirmed, load meets conditions, SLIs/SLOs and data invariants are measured from reliable sources, recovery is verified, and cleanup is complete does a JUnit result become useful evidence for system reliability.
