# What Software Reliability Means Under Defined Conditions and Time Intervals

Software reliability describes the ability of a system to perform its required function correctly, under specified operating conditions and within a specified period of time, without encountering failures that disrupt service or corrupt results. Therefore, one cannot conclude that a system is "reliable" from a single successful run. Any conclusion must be tied to the specific load, environment, configuration, dependencies, and observation duration.

Reliability testing evaluates the ability to maintain correct behavior when a system runs for a long duration, handles load, encounters failures in dependent components, switches over to fallback mechanisms, and recovers after an incident. SLI/SLO targets, fault injection results, failover behavior, and recovery against RTO/RPO provide the basis for evaluating that evidence.

## 1. Reliability Is Always Tied to Conditions and Time

A verifiable statement about reliability needs to clarify four factors:

- **Function to maintain:** for example, an ordering service must accept valid requests, record an order exactly once, and return a deterministic result.
- **Operating conditions:** workload type, request rate, data size, configuration, software version, infrastructure, and the state of dependent services.
- **Failure model:** the incidents under consideration, such as lost connectivity, slow responses, a node stopping, running out of storage capacity, or data replication lag between replicas.
- **Time interval:** the duration over which the system must maintain the required behavior, such as an extended load test run or an SLO evaluation window.

Reliability under chosen conditions can be expressed as a probability:

R(t) = P(T > t | E, W, C)

Where T is the time to failure, t is the observation interval, E is the environment, W is the workload profile, and C is the configuration. This expression emphasizes that results are meaningful only under the described conditions. Changing traffic, data type, or configuration can change the outcome.

For example, an API may operate stably at 100 requests per second for 30 minutes but produce errors when sustaining 500 requests per second for several hours. The two results do not contradict each other: they describe two different test conditions.

### Distinguishing Related Concepts

| Concept | Question to Answer | Common Perspective |
| --- | --- | --- |
| Reliability | Does the system maintain correct functionality without failing over the time interval under consideration? | Probability or frequency of failure under specified conditions |
| Availability | When users need it, is the service ready to serve? | Proportion of time or requests for which the service meets availability criteria |
| Resilience | Can the system withstand disruption and return to an acceptable serving state? | Error detection, impact isolation, failover, and recovery |
| Data durability | Is confirmed data preserved? | Ability to avoid data loss or corruption after a failure |

A system can have high availability even if it experiences many brief errors if it self-recovers quickly. Conversely, a system with few errors where each outage lasts a long time can have low availability. Therefore, metrics should be chosen based on risk and user experience rather than using one metric as a substitute for all others.

MTTF (Mean Time To Failure) is the average time until a failure occurs; MTTR (Mean Time To Repair/Recover) is the average time to repair or recover; MTBF (Mean Time Between Failures) typically describes the average time between failures of a repairable system. Averages are useful for tracking trends, but they can mask rare incidents, long recovery times, or differences across request groups. They should not be used alone to prove that an SLO has been met.

## 2. Measuring with SLIs and Setting Targets with SLOs

An **SLI (Service Level Indicator)** is a metric that measures a specific aspect of a service. An **SLO (Service Level Objective)** is the target set for an SLI over a time window. An SLI tells you what is happening; an SLO defines what level is considered acceptable.

Common SLIs include:

- **Request success rate:** the number of valid requests completing with the correct result divided by the total number of valid requests.
- **Latency:** processing time, usually tracked at percentiles such as p50, p95, and p99 to see both common experience and the slow tail.
- **Dependency error rate:** the rate of timeouts, failed connections, error responses, or invalid responses from databases, queues, or external APIs.
- **Background processing lag:** the age of the oldest unprocessed message, queue wait time, or data replica synchronization lag.
- **Data integrity:** the number of records lost, duplicated, or violating business invariants after processing and recovery.

For example, a service might set an illustrative SLO of at least 99.9% valid requests succeeding over a 30-day window and p95 latency not exceeding 300 ms. This is only an example; actual thresholds must derive from service commitments, user needs, and the level of risk the system accepts.

For an SLO based on success rate, the portion of requests allowed to fail forms the **error budget**. A 99.9% SLO corresponds to a 0.1% error budget over the same window and across the same set of counted requests. When the error budget burns down quickly, the operations team has a basis for prioritizing stability work before accelerating releases.

For an SLI to be meaningful, it is necessary to clearly define:

1. Which requests belong in the denominator; for example, excluding malformed requests sent erroneously by callers if the goal is to measure the service's processing quality.
2. What conditions count as success; receiving HTTP 200 is not necessarily a success if the returned payload is wrong or the transaction has not been durably persisted.
3. Measurement sources and correlation method; using metrics, logs, and traces sharing the same request ID or transaction ID.
4. Time window and aggregation method; do not let averages hide p99, regional errors, or errors affecting a specific customer segment.

## 3. Testing Dependency Failures and Overload Behavior

A service rarely operates in isolation. It may depend on a database, cache, identity system, payment service, queue, or third-party API. Dependency failures can appear in many forms: inability to connect, slow responses, timeouts, rate limiting, stale data, malformed responses, or partial functional failures.

When testing, monitor both the primary service's metrics and dependency metrics. For example, if database latency increases, observe connection wait time, active queries, queue depth, timeout rate, retry count, and user-visible latency. Unbounded retries can amplify load on an already degraded dependency. Overly long timeouts can hold onto resources and block other requests.

Overload testing should step up load gradually to identify the point where the system begins to degrade and how it protects core functionality. Behaviors to observe include:

- Rejecting or throttling load beyond serving capacity with actionable messages, rather than letting queues grow unboundedly.
- Applying intentional backpressure, rate limiting, or load shedding.
- Keeping wait times and retry counts within bounds; avoiding retry loops that worsen incidents.
- Maintaining data invariants and avoiding confirming a transaction that has not been durably recorded.
- Recovering normal traffic after pressure subsides without requiring manual restarts outside defined procedures.

## 4. Long-Running Tests to Find Cumulative Faults

Long-running testing (soak or endurance testing) maintains a selected workload profile long enough to expose issues that are hard to see in short tests. The goal is to check whether the system maintains committed SLI levels as state and resources change over time.

Signs to monitor:

- Memory, thread count, file descriptors, or connections growing steadily without returning to a stable level.
- Accumulating queues, gradually slowing background jobs, or processing latency increasing over time.
- Caches, cleanup mechanisms, checkpoints, compaction, or replica synchronization causing periodic degradation spikes.
- Lifecycle-bound tokens, sessions, connections, or resources leaking or expiring.
- Logs and metrics missing, suffering clock skew, or no longer retaining sufficient data for investigation after several hours.

A practical procedure includes: recording a baseline; generating representative load; keeping load steady through critical processing cycles; collecting SLIs and resource usage periodically; and then reducing load and verifying whether the system returns to normal state. The duration must be long enough to cover relevant system cycles; there is no single fixed number of hours suitable for every product.

## 5. Fault Injection and Failover Verification

**Fault injection** is proactively creating a controlled fault to test hypotheses about how the system detects, isolates, and handles incidents. Examples include increasing network latency, severing connectivity to a dependency, stopping a node, filling a test storage volume, or making a service zone unreachable.

Before each experiment, define the hypothesis, blast radius, observation signals, stop conditions, and recovery procedure. Start with a single fault in a controlled environment; expand scope only once results are understood and mechanisms are in place to prevent impact from exceeding bounds.

**Failover** is switching processing to a standby component or zone when an active component fails. A failover test needs to verify:

1. The system detects failures using appropriate health signals, not merely relying on whether the process is still running.
2. The failover decision happens within target time and traffic routing actually reaches the standby component.
3. Active sessions, in-flight transactions, and write operations have deterministic behavior; operations that may be re-sent must be retry-safe or idempotent.
4. No unintended dual-write authority, quorum loss, or split-brain state causing data conflicts occurs.
5. When the old component comes back online, the process of synchronizing and rejoining it to the cluster does not overwrite newer data or cause another disruption.

Do not conclude failover succeeded simply because a dashboard reports the standby node as healthy. Generate real requests, check end-to-end results, observe outage duration, verify data, and confirm queues have drained after the switchover.

## 6. Data Consistency and Incident Recovery

Reliability testing must verify that data remains correct after faults. For systems with multiple replicas or asynchronous processing, check properties aligned with the design, such as read-your-writes, preserved update ordering, no loss of confirmed records, and no duplicate transactions created. For critical business flows, verify invariants such as order total equaling the sum of line items and payment states not transitioning backward outside defined rules.

**RTO (Recovery Time Objective)** is the maximum recovery duration a service is allowed to take after a disruption. **RPO (Recovery Point Objective)** is the maximum acceptable data loss, measured backward from the time of the incident to the most recent consistent data point that can be recovered.

For example, an incident starts at 10:00. The most recent consistent data recoverable is from 09:56, and the service returns to an acceptable serving level at 10:22. In that case, measured RPO is 4 minutes and measured RTO is 22 minutes. If the system's targets are RPO no more than 5 minutes and RTO no more than 30 minutes, this drill meets both objectives, provided transactions and business invariants have also been verified.

A recovery drill should execute all steps completely: create or select a recovery point; simulate a data-loss or zone-loss scenario; restore from an appropriate backup or replica; record timestamps; verify the application can serve; reconcile data and business state; and then measure actual RTO/RPO. A backup is only considered useful once the recovery procedure has been tested and the restored data has been verified.

## 7. Building an Evaluable Test Scenario

A good scenario clearly specifies initial conditions, fault-injection actions, expected outcomes, metrics to measure, and evidence to retain. The following table illustrates test groups for an ordering service; specific thresholds must be replaced by the actual system's SLOs and recovery objectives.

| Scenario | Injected Impact | Metrics and Data to Observe | Illustrative Pass Criteria |
| --- | --- | --- | --- |
| Slow dependency | Increase latency or timeouts on a test database | Success SLI, p95/p99, timeouts, retries, connection pool | Errors are bounded; no unbounded retries; core functionality stays within set thresholds |
| Disconnected dependency | Sever connectivity to a dependent service | Error rate, detection time, fallback, transaction traces | System reports errors or uses fallback per design; does not confirm incomplete results |
| Overload | Gradually increase traffic beyond expected level | Throughput, latency, queue depth, resources, errors | Overload is controlled; data stays accurate; system recovers when load drops |
| Long-running | Sustain representative load across multiple cycles | Memory, connections, queues, SLIs over time | No uncontrolled degradation trend; SLIs and resources remain within thresholds |
| Failover | Render an active node or zone unable to serve | Switchover time, user errors, replica state, transactions | Traffic switches to standby within target; no lost or duplicated confirmed transactions |
| Data recovery | Restore from a backup or recovery point | Data timestamp, recovery duration, business reconciliation | RTO/RPO meet targets; data and business invariants are verified |

For results to be repeatable, each run must record the application version, configuration, environment, workload profile, test data, start/end timestamps, fault-injection action, and run identifier. Changing only one fault factor per initial experiment makes root-cause identification clearer. Once individual faults are understood, combined faults can be tested according to an approved risk scenario.

## 8. Evidence and Forming Conclusions

A reliability test conclusion should answer: under what conditions the system ran, what faults were injected, how users were affected, whether data remained correct, and how long recovery actually took. Evidence typically includes:

- Configuration, versions, dependency diagram, and workload profile description.
- SLI/SLO metrics over time, including latency percentiles, error rates, and resource utilization.
- Logs and traces correlated with sample requests or transactions.
- Timestamps for fault injection, detection, failover initiation, service recovery, and queue drain completion.
- Data reconciliation results, invariant checks, and recovery point timestamp.
- Comparison of measured RTO/RPO against agreed targets, along with any deviations.

Common evaluation mistakes include looking only at process status, using only average success rate, ignoring dependency errors, stopping tests immediately when the service just begins responding again, or treating successful backup creation as proof of recovery. A service is considered recovered only when it can handle the required workflows, data meets requirements, and key metrics return to acceptable thresholds.

## 9. Checklist Before Concluding a Test

- [ ] Conditions, load, configuration, failure model, and test duration have been clearly documented.
- [ ] SLIs and SLOs have defined denominators, success criteria, and measurement windows.
- [ ] Dependency failures, overload, and degradation signs during long-running tests have been monitored.
- [ ] Fault injection has a hypothesis, scope, stop conditions, and recovery procedure.
- [ ] Failover has been verified with end-to-end requests and data checks.
- [ ] Recovery has been rehearsed; actual RTO/RPO are measured and compared against targets.
- [ ] Evidence is sufficient for others to understand and repeat the test run.

Reliability is a property proven through conditional observation and evidence over time. By combining SLIs/SLOs with long-running tests, dependency failure testing, fault injection, failover, and recovery drills, development teams can clearly determine which functions the system preserves, within what limits, and what needs improvement before putting it into operation.
