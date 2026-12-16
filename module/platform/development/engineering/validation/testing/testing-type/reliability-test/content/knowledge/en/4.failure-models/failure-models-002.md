# Transient, Persistent, Intermittent, and Periodic Failures

When testing reliability, it is not enough to know which component fails; you must also understand how long the failure lasts and what cadence it follows. A dependency may lose connectivity for a few seconds and recover automatically, stay down continuously until fixed, alternate randomly between healthy and failing, or degrade only at a recurring time every hour. These four progression patterns require different detection, handling, and testing approaches.

In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, failure models help design tests for dependencies, overload, long-running stability, fault injection, failover, and recovery. The goal is to predict system behavior under each failure pattern, limit user impact, protect data consistency, and collect recovery evidence against RTO/RPO.

## 1. What does a failure model describe?

A **failure model** describes how a component or dependency path can stop meeting its contract. A useful model must state at least:

- **Component and boundary:** is the fault at the client, service, database, network, deployment zone, or external system?
- **Manifestation:** timeout, connection refusal, error response, wrong data, slow response, or no response?
- **Duration:** how long does the failure last, and when does it start and end?
- **Frequency and cadence:** does it happen once, occasionally, or repeat periodically?
- **Scope:** a single request, a node, a tenant, a zone, or the entire system?
- **Correlation:** are failures independent, or do they tend to occur together due to shared network, zone, or provider?
- **Recoverability:** self-healing, requires retry, requires failover, requires intervention, or requires data recovery?

Classifying by time helps the team choose how to test. However, the categories are not mutually exclusive: a persistent failure can be accompanied by brief interruptions, and a periodic failure can create a prolonged degradation phase if each scheduled task run overloads the system.

## 2. Transient failure

A transient failure appears for a brief interval and then disappears on its own or resolves without configuration changes or manual repair. Examples:

- A network connection experiences brief packet loss or a reset.
- A node has just restarted and is not yet ready to accept requests.
- A database rejects some connections while switching primary.
- An external service experiences a brief latency spike.
- A request encounters contention or a lock timeout, while subsequent requests work normally.

Transient failures are usually suited for bounded retries if the operation is safe to retry and sufficient request deadline remains. Retries should use exponential backoff and jitter so clients do not retry simultaneously. Retry count, total retry duration, and retry budgets must be bounded on both client and service sides; unbounded retries can turn a brief fault into prolonged overload.

Not every operation can be retried blindly. For write operations, the client may not know whether the server completed execution before the connection dropped. Idempotency keys, transaction semantics, or status-query mechanisms are needed before retrying to avoid creating duplicate records or transactions.

**Example:** a profile read request fails due to a connection reset. The client retries after a short wait and receives the correct result. Testing must verify that the request completes within the deadline, retry count does not exceed the budget, no retry storm is created, and other requests still meet the SLO.

## 3. Persistent failure

A persistent failure continues to exist until corrective action is taken or an external condition changes. Examples:

- A database loses connectivity due to misconfiguration or running out of disk space.
- An expired TLS certificate causes all new connections to be rejected.
- A dependency goes down for an extended period.
- A queue is not consumed because workers have stopped.
- Credentials are revoked or access permissions are misconfigured.

Continuous retries usually do not resolve this type of failure. They only consume resources, inflate logs, and can amplify load onto the failing component. The system needs to recognize persistent failures, stop or throttle retries, open a circuit breaker, isolate affected resources, and provide appropriate fallback behavior.

A circuit breaker typically has three states:

- **Closed:** allows requests through and monitors failures.
- **Open:** blocks calls for a period of time or until recovery conditions are re-evaluated.
- **Half-open:** lets a small number of probe requests through to check whether the dependency has recovered.

If the dependency still fails, the breaker returns to Open; if stable, the breaker transitions back to Closed. Half-open probe traffic must be controlled so a large load spike is not generated right as the dependency comes back online.

**Example:** the pricing service goes down for 15 minutes. Clients should not send thousands of retries per second. The system can temporarily pause new quote functionality, keep pending operations in a clear state if business rules allow, and maintain functions that do not depend on the pricing service. Testing must measure blast radius, circuit breaker state, released resources, and how queued requests are handled after recovery.

## 4. Intermittent failure

An intermittent failure appears discontinuously: the same operation sometimes succeeds and sometimes fails, while external conditions appear similar. Failure timing can be hard to predict and lacks a stable cycle.

Common causes include:

- An unstable node or instance in a cluster, causing requests to fail only when routed to that node.
- Packet loss or flaky network connections.
- Race conditions, lock contention, or deadlocks that appear only when operations overlap in time.
- A resource pool that occasionally exhausts and is later freed.
- Replica lag that fluctuates with load or processing history.
- Hardware or process bugs that surface only under specific conditions.

Intermittent failures are hard to diagnose because a rerun may succeed. Looking only at logs of failed requests without comparative data from successful requests lacks context. Correlation IDs, per-call traces, node/replica identifiers, synchronized timestamps, and metrics grouped by instance, zone, tenant, or dependency are needed.

Retries can make failures less visible to users while masking an unstable node. Therefore, record both first-attempt outcomes, total attempt counts, end-to-end latency, and final outcomes—do not evaluate only post-retry success rates.

**Example:** 1 out of 10 instances has an under-configured connection pool. Some requests randomly time out depending on load balancer routing. Cluster-wide error rates may look small, yet requests hitting that instance fail frequently. Testing must break down results by instance and verify that the system detects, removes the faulty node from the pool, or isolates impact properly.

## 5. Periodic failure

A periodic failure appears on a relatively steady cadence: every minute, every hour, every day, during backup windows, or when a scheduled task runs. This is a temporally predictable pattern, even if impact severity varies each time.

Common causes:

- Cron jobs, batch processing, or scheduled reports consuming CPU, I/O, and database connections.
- Backups, snapshots, compaction, or log rotation creating heavy I/O load.
- Periodic token, certificate, or credential refreshes.
- Synchronized cache refreshes causing many clients to call a dependency simultaneously.
- Scheduled autoscaling, scale-in, or cleanup tasks.
- Provider quota limits resetting or being consumed within fixed time windows.

The difference from intermittent failures is that periodic failures have an observable or predictable cadence. An issue can be missed if a test runs for only a few minutes and misses the scheduled task window. Observation must last long enough to cover multiple cycles, record timestamps, and compare corresponding windows.

**Example:** at the top of every hour, a heavy data-scanning batch job increases database I/O and drives API p99 up for three minutes. If tests run only between batch runs, the system appears stable. A soak test across multiple cycles will reveal the relationship between batch timing, queue depth, I/O latency, and tail latency.

## 6. Comparing the four progression patterns

| Failure type | Temporal characteristic | Typical signs | Handling to verify |
|---|---|---|---|
| Transient | Brief, self-resolving or quick recovery | Short burst of timeouts/resets | Bounded retry, deadlines, idempotency |
| Persistent | Continuous until remediated | Sustained high error rate, open breaker, unhealthy dependency | Stop futile retries, isolation, fallback, failover, or intervention |
| Intermittent | Sporadic, no steady cadence | Errors scattered by node/request or race conditions | Correlation, segmentation, per-attempt tracking, stability checks |
| Periodic | Reappears on a schedule or cycle | Repeated spikes by hour/day or scheduled events | Multi-cycle soak tests, schedule/load tuning, jitter, and work distribution |

A failure model should further describe intensity and scope. For instance, "intermittent database errors" is not specific enough. A better description is: "one replica in the cluster rejects connections for about 2% of read requests, without a fixed cadence, lasting several minutes without affecting the primary." The more specific the description, the more reproducible and evaluable the test scenario becomes.

## 7. Designing test scenarios from a failure model

A reliability test scenario should link fault injection conditions to expected behavior and measurable evidence. Reference sequence:

1. **Select journey and SLI/SLO.** Define user operations, success rate, p95/p99, correctness, data freshness, and recovery time limits.
2. **Describe the fault model.** Document component, failure symptom, duration, frequency, scope, correlation, and recovery conditions.
3. **Establish baseline.** Collect metrics, logs, traces, queue depth, resources, replica states, and business outcomes before injecting faults.
4. **Inject faults controllably.** Start with one primary variable: latency, packet loss, connection reset, instance stop, resource limit, or scheduled task. Increase intensity stepwise.
5. **Verify protection mechanisms.** Observe timeouts, retry budgets, circuit breakers, bulkheads, load shedding, failover, and fallback behavior.
6. **Recover and reconcile.** Remove the fault, monitor queue drain, replica catch-up, transaction states, and acknowledged data. Determine when the service truly returns to SLO.
7. **Save evidence and conclude.** Compare results against defined pass/fail criteria; store timeline, configuration, workload, traces, and reconciliation data for repeatability.

Fault model specification template:

```yaml
failure_scenario:
  name: dependency-intermittent-timeout
  journey: checkout
  target:
    component: inventory-service
    scope: selected-instance
  pattern:
    type: intermittent
    symptom: request-timeout
    frequency: "<controlled rate>"
    duration: "<injection window>"
    recovery: automatic
  expected_behavior:
    - bounded_retry_with_jitter
    - no_duplicate_order
    - unrelated_journeys_remain_within_slo
  measurements:
    - first_attempt_error_rate
    - final_journey_success_rate
    - end_to_end_p99
    - error_rate_by_instance
    - order_inventory_consistency
  recovery_evidence:
    - dependency_health_restored
    - queue_drained
    - business_invariants_hold
```

Values in angle brackets must be replaced with agreed values for the test environment. Do not use an assumed failure rate as a universal threshold for every system.

## 8. Practical example: periodic and intermittent failures in the same system

Suppose an order processing platform has a primary database and two read replicas. Every night, a report aggregation job runs and creates high I/O load. During the day, one replica occasionally loses connectivity for a few seconds.

The two failure models must be tested separately:

**Scenario A — Periodic failure:**

1. Run representative read/write load across multiple runs of the reporting job.
2. Record batch start times, CPU, disk I/O, queue depth, replication lag, and API p95/p99.
3. Verify the reporting job does not push the ordering journey past SLO or push replication lag past limits.
4. Check whether the batch has resource limits, work chunking, or staggered scheduling to reduce contention.

**Scenario B — Intermittent failure:**

1. Inject connection resets into a selected replica at a controlled frequency and window.
2. Monitor first-attempt errors, retries, selected node, end-to-end latency, and per-replica error rates.
3. Verify clients do not retry infinitely, the faulty replica is detected, and read traffic shifts according to policy.
4. Once connectivity recovers, check replica catch-up, read data accuracy, and that the node receives traffic again only after passing health checks.

After both scenarios, reconcile confirmed orders, inventory states, and reporting data. The test passes only when the core journey stays within SLO, no duplicate writes or lost confirmed writes occur, and the service returns to a stable state after the fault is removed.

## 9. Relationship to soak testing, failover, and RTO/RPO

Long-running tests (soak tests) are especially important for intermittent and periodic failures. Test duration must be long enough to observe multiple repetitions, token refreshes, batches, backups, or relevant autoscaling cycles. Watch for upward drift in memory, file descriptors, queues, connections, and replication lag; a system may pass one cycle yet degrade after many cycles.

Failover is typically triggered by persistent failures or node loss. Testing must distinguish fault detection time, decision time, traffic switchover time, and the time when the user journey meets criteria again. An overly sensitive health check can evict a healthy node on a brief transient error; an overly slow health check can keep traffic on a broken node. Both false positives and late detection must be tested.

RTO and RPO provide two distinct recovery bounds:

- **RTO (Recovery Time Objective):** the target time for the service to return to an acceptable operational level. Measured from the agreed incident start milestone until journeys and SLIs actually return to criteria, not just until the process finishes restarting.
- **RPO (Recovery Point Objective):** the maximum acceptable data loss. Reconcile the consistent data point after recovery against operations confirmed before the incident.

For periodic failures, check whether the system returns to normal before the next cycle. For intermittent failures, ensure retries and failover do not create duplicate transactions. For persistent failures, verify fallback, failover, and data recovery procedures. In all cases, post-recovery consistency must be checked.

## 10. Mistakes when applying failure models

- **Treating every brief error as harmless.** A failure lasting only a few seconds can still lose transactions or trigger a retry storm.
- **Retrying every error.** Configuration errors, revoked credentials, or prolonged dependency outages usually do not self-heal; continuous retries increase load and mask the root cause.
- **Running only short tests.** Can miss batches, backups, token rotations, resource leaks, and scheduled recurring failures.
- **Conflating intermittent with periodic failures.** Intermittent failures lack a steady cadence; periodic failures correlate with an identifiable schedule or cycle. Evidence collection and test duration differ.
- **Observing only final post-retry outcomes.** Per-attempt data must be kept to detect unstable nodes and masked latency.
- **Checking only that the endpoint responds again.** Must verify queues, replicas, data, transactions, and SLI/SLO have recovered.
- **Injecting faults without bounds.** Experiments need scope, stop conditions, and recovery procedures to prevent unintended impact.

A good failure model helps the team turn vague descriptions like "the dependency is occasionally slow" into a testable hypothesis: which component, what symptom, for how long, at what frequency, affecting which group of requests, and how the system must respond. When combining failure models with SLI/SLO, fault injection, soak tests, failover, and data reconciliation, the team can prove the system withstands faults within design bounds and recovers according to committed targets.
