# Measuring Provisioning Duration, Pending Tasks, and Oldest Incomplete Task Age

## Context

A service broker implementing the Open Service Broker API (OSB API) handles provision, update, deprovision, and binding requests from the platform. Some operations complete immediately within the HTTP request; longer operations are typically accepted by the broker with a `202 Accepted` response, persisted as an operation, and processed via a queue and workers. As the number of service instances grows, operators need to know whether the broker is provisioning fast or slowly, whether the backlog is growing, and which operation has been waiting too long.

The three metrics in this lesson have distinct meanings:

- **Provision duration:** the elapsed time from when the broker accepts a provision request until the operation reaches a terminal state such as `succeeded` or `failed`.
- **Pending tasks / backlog:** the number of accepted operations not yet completed by a worker, distinguishing queued, retry-wait, running, and reconciling states.
- **Oldest incomplete operation age:** the elapsed time since the oldest accepted operation that has not yet reached a terminal state.

Measuring all three helps distinguish a slow provider, insufficient worker capacity, a congested queue, a retry storm, and a stuck operation. Looking only at CPU or HTTP request latency is insufficient: a request can return `202` in milliseconds while the database is only ready minutes later.

## 1. Defining the Lifecycle to Measure

An asynchronous provision operation can pass through these milestones:

1. `received_at`: the broker receives the HTTP request.
2. `accepted_at`: the broker has authenticated, validated, durably persisted the instance/operation, and committed to processing it.
3. `enqueued_at`: the operation is placed into the processing queue.
4. `claimed_at`: a worker acquires ownership to process it.
5. `provider_started_at`: the broker begins calling the provider.
6. `provider_finished_at`: the provider call finishes.
7. `completed_at`: the broker verifies the outcome and records the terminal operation state.

Not every system needs to store every timestamp. However, `accepted_at` and `completed_at` are necessary to measure operation age and end-to-end duration consistently. If deep diagnostics are needed, also store timestamps for the queue, provider calls, and individual attempts.

~~~mermaid
flowchart LR
    A[HTTP request received] --> B[Validate and persist]
    B --> C[Operation accepted]
    C --> D[Queued]
    D --> E[Worker claimed]
    E --> F[Provider call]
    F --> G[Reconcile target state]
    G --> H[Terminal: succeeded or failed]
    C -. accepted_at .-> H
~~~

### Start Time of Provision Duration

For async operations, measure business duration from `accepted_at` to `completed_at`. Time prior to acceptance belongs to request processing/validation and should be measured by a separate HTTP server timer. If you use `received_at` as the baseline for everything, requests rejected before creating an operation can skew provision metrics.

For synchronous operations, you can measure from the start of provision processing until the response finishes. If you want to compare sync and async, define the metrics clearly and attach `execution_mode` with a bounded set of values (`SYNC`, `ASYNC`).

### Terminal and Non-Terminal

Some reference states:

| Group | Example States | Counted in Incomplete Backlog? |
|---|---|---|
| Waiting for processing | ACCEPTED, QUEUED, PENDING | Yes |
| Running | RUNNING, IN_PROGRESS | Yes |
| Waiting for retry | RETRY_WAIT | Yes |
| Verifying outcome | RECONCILING, UNKNOWN | Yes |
| Completed successfully | SUCCEEDED | No |
| Ended in failure | FAILED, CANCELLED | No |

Actual state names depend on the broker's state machine. Define a single set of terminal states and apply the same rule across database queries, metrics, dashboards, and alerts.

## 2. Minimal Metric Set

A starter metric set can include:

| Logical Metric | Type | Meaning |
|---|---|---|
| service_broker_operation_duration_seconds | Histogram/Timer | Time from acceptance to terminal state |
| service_broker_operation_queue_wait_seconds | Histogram/Timer | Time from enqueue to first worker claim |
| service_broker_provider_call_duration_seconds | Histogram/Timer | Duration of a single provider call |
| service_broker_operations | Gauge | Number of operations by state |
| service_broker_operations_oldest_age_seconds | Gauge | Age of the oldest non-terminal operation |
| service_broker_operation_attempts_total | Counter | Total provider/worker attempts by operation type and outcome |
| service_broker_operation_transitions_total | Counter | Number of state transitions by transition |
| service_broker_operation_failures_total | Counter | Number of terminal failed operations by error category |

Exported Prometheus names can be normalized from Micrometer names. Choose a naming convention, use the `_seconds` unit suffix for durations and `_total` for counters, and keep them stable across releases.

### Do Not Merge All Durations into One Number

End-to-end provision duration answers how long the user had to wait. Queue wait shows how long the operation waited before a worker started. Provider duration shows how long the dependency took for a single call. Reconciliation duration shows how long the broker took to verify target state. These metrics pinpoint the exact layer causing slowness.

For example:

- Provision p95 increases, queue wait is stable, provider duration increases: investigate the provider.
- Provision p95 increases, queue wait increases, provider duration is stable: investigate worker capacity or the queue.
- Provider calls are fast, yet oldest operation age increases: workers may be stuck in another phase, retry scheduling may be misconfigured, or reconciliation may not be completing.

## 3. Measuring End-to-End Provision Duration

For asynchronous operations, do not hold a `Timer.Sample` in memory from the HTTP request until the worker finishes. The worker may run in another process or after a broker restart. Persist `accepted_at` in the operation record, then calculate duration when the operation transitions to terminal.

Example record:

~~~sql
CREATE TABLE service_operation (
    operation_id       VARCHAR(128) PRIMARY KEY,
    platform_id        VARCHAR(128) NOT NULL,
    tenant_id          VARCHAR(128) NOT NULL,
    instance_id        VARCHAR(128) NOT NULL,
    operation_type     VARCHAR(32) NOT NULL,
    state              VARCHAR(24) NOT NULL,
    accepted_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    enqueued_at        TIMESTAMP WITH TIME ZONE,
    first_claimed_at   TIMESTAMP WITH TIME ZONE,
    completed_at       TIMESTAMP WITH TIME ZONE,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    version            BIGINT NOT NULL DEFAULT 0
);
~~~

This is an illustrative schema. You can split attempts into a separate table to track history across multiple provider calls. `platform_id`, `tenant_id`, and `instance_id` are business data; do not turn them into unbounded metric labels.

When the operation transitions to terminal:

~~~java
Duration duration = Duration.between(
        operation.acceptedAt(),
        clock.instant());

Timer.builder("service.broker.operation.duration")
        .description("Time from operation acceptance to terminal state")
        .tag("operation_type", operation.type().name())
        .tag("outcome", operation.state().name())
        .register(meterRegistry)
        .record(duration);
~~~

This snippet demonstrates recording a `Timer` with Micrometer. In a real application, register `Timer` once via an appropriate component/builder rather than constructing a new meter per request; Micrometer reuses meters with the same name and tag set, but avoid creating dynamic tags.

### Record Exactly Once

An operation may be reprocessed due to queue redelivery, worker retries, or restarts. Only record duration when the state transition genuinely moves from non-terminal to terminal. Use optimistic locking, compare-and-set, or a transaction to ensure only one worker wins the transition.

If a worker receives the event again after the operation has already `SUCCEEDED`, do not record another duration sample for the same operation. Metrics are observability data, not the business source of truth; the database operation record remains the authoritative source for reconciliation.

### Distinguish Success and Failure

Record `outcome` with a bounded value set, such as `SUCCEEDED`, `FAILED`, `CANCELLED`. Do not put exception messages or operation IDs into tags. When computing p95 of successful provision time, filter `outcome=SUCCEEDED`; track time-to-failure separately because failing early does not mean provisioning succeeded quickly.

## 4. Measuring Queue Wait and Provider Duration

### Queue Wait

Initial queue wait can be calculated as:

\[
queue\_wait = first\_claimed\_at - enqueued\_at
\]

Measure only from initial enqueue to the first worker claim. If an operation is retried, retry wait time should be measured separately (`retry_wait_seconds`) or stored per attempt. If all wait intervals are merged into queue wait, dashboards cannot easily distinguish new backlog from retry delays.

### Provider Call Duration

Each provider call should have its own `Timer` with bounded tags such as:

- `provider`: adapter name or provider group.
- `operation_type`: `PROVISION`, `UPDATE`, `DEPROVISION`, `BIND`, `UNBIND`.
- `outcome`: `SUCCESS`, `RETRYABLE_ERROR`, `PERMANENT_ERROR`, `TIMEOUT`.

Do not attach `instance_id`, `tenant_id`, `request_identity`, full URLs, or resource names as tags. These values have high cardinality or may contain sensitive data; log them in controlled structured logs/traces instead of metric labels.

Example:

~~~java
Timer.Sample sample = Timer.start(meterRegistry);
String outcome = "SUCCESS";
try {
    providerAdapter.provision(command);
} catch (ProviderTimeoutException ex) {
    outcome = "TIMEOUT";
    throw ex;
} catch (ProviderTransientException ex) {
    outcome = "RETRYABLE_ERROR";
    throw ex;
} catch (ProviderPermanentException ex) {
    outcome = "PERMANENT_ERROR";
    throw ex;
} catch (RuntimeException ex) {
    outcome = "ERROR";
    throw ex;
} finally {
    sample.stop(Timer.builder("service.broker.provider.call.duration")
            .tag("provider", providerName)
            .tag("operation_type", "PROVISION")
            .tag("outcome", outcome)
            .register(meterRegistry));
}
~~~

Each exception type should map to a bounded outcome. The final `RuntimeException` catch ensures unclassified errors are not mistakenly recorded as `SUCCESS`. The code above is an illustrative skeleton; adapt exception types to your actual provider adapter taxonomy.

## 5. Measuring Pending Tasks

A queue may hold multiple message types: new operations, retries, reconciliations, and event cleanups. Infrastructure queue length and incomplete operations are two different numbers.

- **Queue depth/consumer lag:** number of messages waiting in RabbitMQ, Kafka, or the queue backend.
- **Operation backlog:** number of operations in the database still in a non-terminal state.

A message may already have been popped from the queue while the worker is still processing it; conversely, an operation may sit in `RETRY_WAIT` in the database without a ready message in the queue yet. Dashboards should display both.

### Counting by State

Example query:

~~~sql
SELECT state, COUNT(*) AS operation_count
FROM service_operation
WHERE completed_at IS NULL
GROUP BY state;
~~~

If a terminal state does not always imply `completed_at` is populated, filter according to your normalized state machine. Best practice is an invariant: every terminal transition sets `completed_at` in the same transaction.

Gauge metrics can be exported by state:

~~~text
service_broker_operations{state="QUEUED"} 120
service_broker_operations{state="RUNNING"} 18
service_broker_operations{state="RETRY_WAIT"} 7
service_broker_operations{state="RECONCILING"} 3
~~~

These are example figures. The state set must be fixed; do not generate labels from free-form states or exception messages.

### Taking Backlog Snapshots

Do not run expensive `COUNT/GROUP BY` queries on every Prometheus scrape. You can run a periodic scheduled sampler, execute the aggregate query once, and update an in-memory snapshot. Gauges read the latest snapshot. If the snapshot becomes stale or the query fails, export a snapshot age metric or mark telemetry stale so operators know the dashboard is no longer fresh.

For brokers with multiple replicas, local per-replica snapshots can be double-counted or incomplete. Choose one approach:

- Every replica queries the global aggregate and exports the same value; when scraping multiple targets, dashboards use `max` or select one dedicated collector instead of summing identical copies.
- Use a single metrics collector/leader to export global aggregates.
- Use database/queue exporter metrics and query them in Prometheus.

Pick an appropriate strategy, document its semantics, and avoid summing global gauges across all replicas.

## 6. Measuring Incomplete Operation Age

Operation age is the elapsed time from when the broker accepted the job to the current time:

\[
age = now - accepted\_at
\]

To detect a stuck backlog, the key indicator is the age of the oldest non-terminal operation:

\[
oldest\_age = now - \min(accepted\_at \mid state \notin terminal)
\]

If no non-terminal operations remain, the gauge reports 0 or emits no sample depending on the chosen convention. Keep a consistent convention so alerts do not misinterpret a missing series.

Example query:

~~~sql
SELECT EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MIN(accepted_at)))
       AS oldest_age_seconds
FROM service_operation
WHERE state IN (
    'ACCEPTED',
    'QUEUED',
    'RUNNING',
    'RETRY_WAIT',
    'RECONCILING'
);
~~~

State names in the example should be replaced with your broker's actual states. If the database stores `completed_at`, you can filter `completed_at IS NULL` provided the terminal invariant is enforced.

### Why Does Oldest Age Differ from Backlog Count?

100 operations received within one second may be normal load if workers are draining them fast. A high count alone does not prove an incident. Conversely, a single operation stuck for hours can be critical even when queue depth is near zero.

Combined view:

- Backlog count shows volume.
- Oldest age shows worst-case wait time.
- Provision duration histogram shows the distribution of completed experiences.
- Queue wait and provider duration show bottlenecks.

You can also measure p95 age of open operations by computing a percentile over `now - accepted_at`, but evaluate query cost first. Oldest age is cheap to compute and effective for stuck-operation alerts; terminal duration histograms are suited for completed distributions.

## 7. Implementing Metrics with Micrometer in Spring Boot

Spring Boot Actuator and Micrometer provide abstractions for `Timer`, `Counter`, `Gauge`, and registries. Example Prometheus configuration:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

Dependency versions should be managed by the project's Spring Boot dependency management. Do not override versions away from the BOM without checking compatibility.

Example endpoint configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    prometheus:
      access: read-only
  metrics:
    tags:
      application: spring-cloud-service-broker
~~~

Actuator properties may vary across Spring Boot versions. Expose only necessary endpoints; protect metrics endpoints with network policies, authentication, or a dedicated scrape network. Do not expose all Actuator endpoints to the public Internet.

### Component Recording Operation Duration

~~~java
@Component
public class OperationMetrics {

    private final MeterRegistry registry;

    public OperationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordTerminal(
            String operationType,
            String outcome,
            Duration duration) {

        Timer.builder("service.broker.operation.duration")
                .description("Accepted operation duration")
                .tag("operation_type", operationType)
                .tag("outcome", outcome)
                .register(registry)
                .record(duration);
    }

    public void incrementAttempt(
            String operationType,
            String outcome) {

        Counter.builder("service.broker.operation.attempts")
                .tag("operation_type", operationType)
                .tag("outcome", outcome)
                .register(registry)
                .increment();
    }
}
~~~

Before calling `recordTerminal`, the application service must confirm the state transition succeeded. If the database update fails or another worker already terminated the operation, do not record the duration sample again.

### Gauge for Backlog Snapshot

~~~java
public final class BacklogSnapshot {
    private final AtomicLong queued = new AtomicLong();
    private final AtomicLong running = new AtomicLong();
    private final AtomicLong retryWait = new AtomicLong();
    private final AtomicLong reconciling = new AtomicLong();
    private final AtomicLong oldestAgeSeconds = new AtomicLong();

    public long queued() { return queued.get(); }
    public long running() { return running.get(); }
    public long retryWait() { return retryWait.get(); }
    public long reconciling() { return reconciling.get(); }
    public long oldestAgeSeconds() { return oldestAgeSeconds.get(); }

    public void update(
            long queuedCount,
            long runningCount,
            long retryWaitCount,
            long reconcilingCount,
            long oldestAge) {
        queued.set(queuedCount);
        running.set(runningCount);
        retryWait.set(retryWaitCount);
        reconciling.set(reconcilingCount);
        oldestAgeSeconds.set(oldestAge);
    }
}
~~~

Register Gauges from the singleton snapshot:

~~~java
Gauge.builder("service.broker.operations", snapshot, s -> s.queued())
        .tag("state", "QUEUED")
        .register(registry);
Gauge.builder("service.broker.operations", snapshot, s -> s.running())
        .tag("state", "RUNNING")
        .register(registry);
Gauge.builder("service.broker.operations", snapshot, s -> s.retryWait())
        .tag("state", "RETRY_WAIT")
        .register(registry);
Gauge.builder("service.broker.operations", snapshot, s -> s.reconciling())
        .tag("state", "RECONCILING")
        .register(registry);
Gauge.builder("service.broker.operations.oldest.age.seconds", snapshot,
        s -> s.oldestAgeSeconds())
        .register(registry);
~~~

This is a structural example. Register Gauges exactly once during the application lifecycle. The snapshot must be updated from an aggregate query or metrics source with global semantics; do not create new Gauges on every scheduler run.

### Scheduled Sampler

~~~java
@Component
public class BacklogSampler {

    private final OperationRepository repository;
    private final BacklogSnapshot snapshot;
    private final Clock clock;

    @Scheduled(fixedDelay = 15000)
    public void refresh() {
        var counts = repository.countOpenOperationsByState();
        var oldestAcceptedAt = repository.findOldestOpenAcceptedAt();
        long oldestAge = oldestAcceptedAt
                .map(at -> Math.max(0,
                        Duration.between(at, clock.instant()).toSeconds()))
                .orElse(0L);

        snapshot.update(
                counts.queued(),
                counts.running(),
                counts.retryWait(),
                counts.reconciling(),
                oldestAge);
    }
}
~~~

This is Spring pseudocode. Add constructor injection, enable scheduling in a controlled way, and handle exceptions so a single query failure does not permanently halt the scheduler. With multiple replicas, adopt global aggregate semantics as discussed earlier; do not have every replica export the same gauge and then sum them all.

## 8. Histogram Buckets and Percentiles

Timers/histograms allow tracking p50, p90, p95, and p99 instead of just averages. Averages can conceal a subset of very slow operations.

Example bucket thresholds for provision:

| Bucket | Meaning |
|---:|---|
| 5 seconds | Very fast provision |
| 15 seconds | Completed in a short time |
| 30 seconds | A wait level worth monitoring |
| 60 seconds | May exceed expectations for some plans |
| 180 seconds | Long operation |
| 600 seconds | Needs analysis by service type |
| 1800 seconds | Very long provision, may approach deadline |

These are only example buckets. Creating a new database, provisioning a cluster, or services needing backup/restore have different timing profiles. Choose buckets based on SLOs, actual latency distributions, and platform-accepted deadlines.

In Micrometer, you can configure percentile histograms:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        service.broker.operation.duration: true
      slo:
        service.broker.operation.duration: 5s,15s,30s,60s,180s,600s
~~~

Verify property bindings for your Spring Boot/Micrometer version. With Prometheus, histogram buckets are aggregated across `_bucket` series; percentiles are typically calculated in PromQL with `histogram_quantile`.

Do not enable histograms on every metric with dynamic tags. Every tag combination multiplies series count by the number of buckets, increasing memory, scrape payload, and storage cost.

## 9. PromQL and Dashboards

The following examples assume Prometheus scrapes metrics exported with matching names. Actual names may differ depending on Micrometer's naming conventions.

### p95 Successful Provision Duration

~~~promql
histogram_quantile(
  0.95,
  sum by (le, operation_type) (
    rate(service_broker_operation_duration_seconds_bucket{
      operation_type="PROVISION",
      outcome="SUCCEEDED"
    }[5m])
  )
)
~~~

The chart shows that 95% of successful provision operations in the window had a duration not exceeding the estimated value. View trends over time and against the SLO rather than judging from a single data point.

### Open Operations Count

~~~promql
sum by (state) (service_broker_operations)
~~~

Displays queued, running, retry-wait, and reconciling counts. If the exported metric is a global gauge duplicated across replicas, do not sum directly across instances; use a single collector or semantically appropriate aggregation.

### Oldest Operation Age

~~~promql
max(service_broker_operations_oldest_age_seconds)
~~~

If each replica exports a different snapshot, `max` is useful for seeing the largest value, though you should still clarify which replica owns global aggregation. For a duplicated global gauge, using `max` avoids multiplying counts; a cleaner approach is a single clear global metric source.

### p95 Queue Wait

~~~promql
histogram_quantile(
  0.95,
  sum by (le, operation_type) (
    rate(service_broker_operation_queue_wait_seconds_bucket[5m])
  )
)
~~~

### Terminal Failure Rate

~~~promql
sum(rate(service_broker_operation_transitions_total{
  to_state="FAILED"
}[5m]))
/
clamp_min(
  sum(rate(service_broker_operation_transitions_total{
    to_state=~"SUCCEEDED|FAILED|CANCELLED"
  }[5m])),
  1e-9
)
~~~

This example requires the transition metric to have a `to_state` label with a bounded set of values. If your implementation uses a different counter, adapt the query to the actual metric schema.

### Dashboard Layout

An operational dashboard should include:

1. Provision duration p50/p95/p99 by operation type.
2. Operation count by state.
3. Oldest incomplete operation age.
4. Queue depth/consumer lag of the queue backend.
5. p95 queue wait and p95 provider call duration.
6. Retry attempts, retry exhaustion, and provider error categories.
7. Operation completed/failed rate.
8. Worker active count, throughput, and error rate.

Place oldest age and backlog at the top of the dashboard because they are the clearest signals that work is piling up. Drill down from metrics to logs/traces using `operation_id` in log context, without attaching `operation_id` as a metric label.

## 10. Alerts and SLOs

Alerts should rely on business thresholds sustained over a duration to avoid noise from brief spikes. Do not apply the same provision threshold to all plans.

Illustrative policy examples:

| Signal | Example Condition | Action |
|---|---|---|
| Oldest operation age | Greater than 10 minutes for 5 continuous minutes | Check workers, queue, and provider |
| Queue backlog | Continuously rising and throughput cannot keep up | Check capacity/consumer lag |
| Provision p95 | Exceeds plan SLO for 15 minutes | Analyze queue/provider phase |
| Retry exhaustion | Sudden spike | Check provider errors and retry policy |
| RECONCILING age | An operation exceeds deadline | Check unknown outcomes/orphaned resources |
| Snapshot stale | Not updated for multiple cycles | Check sampler/database |

These thresholds are not production defaults. Set SLOs by service type, plan, provider, and Platform commitments.

### Example Alert Rule

~~~yaml
groups:
  - name: service-broker-operations
    rules:
      - alert: ServiceBrokerOldestOperationTooOld
        expr: max(service_broker_operations_oldest_age_seconds) > 600
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: Oldest service broker operation is too old
          description: Check queue backlog, worker health and provider status.
~~~

Alerts need a runbook: check dashboards, operation state distribution, queue lag, worker availability, provider status, and database latency. Never auto-delete old operations just to make the gauge drop; first reconcile or process them through recovery procedures.

### SLO for Provision Duration

For example, an SLO might state that 95% of standard-plan provisions complete within 5 minutes over a 30-day window. Define clearly:

- Starts from `accepted_at`.
- Ends at terminal `succeeded`.
- Failed operations are tracked separately in availability/error budgets.
- Provider and queue retries count toward end-to-end time.
- Caller cancellations have separate semantics.
- Only valid accepted operations are counted.

Do not exclude slow or failed operations from reports just to make percentiles look better.

## 11. Measuring Backlog in Multi-Replica Systems

Brokers typically run multiple API replicas and worker replicas. Metrics must have clear semantics across instances.

### Per-Instance and Global Metrics

| Metric | Appropriate Scope |
|---|---|
| HTTP request rate/latency | Per instance, then aggregated |
| Worker active count | Per instance |
| Provider call duration | Per instance or aggregated global histogram |
| Operation state count | Global by database, or per-shard with bounded shard label |
| Oldest incomplete age | Global or by queue/operation type |
| Queue consumer lag | By queue/topic/consumer group |

Do not sum a global database count duplicated across every replica. If every replica runs a sampler querying the same table, Prometheus receives multiple samples of the same value; use `max`/`min` appropriately or deploy a dedicated collector.

### Leader Election and Collectors

Leader election can ensure only one replica updates the global snapshot, though you must handle leader loss and avoid stale gauges. Alternatively, use a dedicated exporter reading the database/queue. If using a singleton collector, dashboards need an alert when that target goes down.

### Sharding

If operations are partitioned by shard/tenant region, metrics can carry a shard or region label when the value set is bounded and governed. Dashboards calculate total backlog and oldest age with appropriate aggregations. Never use arbitrary tenant IDs as labels.

## 12. Reliability of Timestamps and Metrics

Timestamps should be stored in UTC using a consistent convention. `Instant` is appropriate in Java for absolute timestamps. To measure a single in-process call, use a monotonic clock (`System.nanoTime`) via Micrometer `Timer`; do not use wall-clock time if clock adjustments can occur between reads.

For operations surviving restarts or spanning replicas, durable timestamps like `accepted_at` are required. When computing oldest age, use synchronized clocks and consider reading `CURRENT_TIMESTAMP` from the database to avoid clock skew across broker replicas.

Principles:

- Never allow `completed_at` before `accepted_at`; validate timestamps and log clock anomalies.
- Use transactions to write terminal state and `completed_at` together.
- If a terminal update is retried, do not overwrite `completed_at` or record duration a second time.
- If the sampler query fails, retain the last snapshot but mark it stale.
- Process-local metrics reset on restart; the database remains the source of truth to rebuild gauges.
- Prometheus counters resetting on process restart are normal; never use process-local counters as exact long-term audit figures.

### Metrics Are Not the Business Data Source

Metrics can be lost during process crashes or scrape interruptions. If you need exact daily/monthly counts of successful provisions, query the operation ledger or analytics store. Do not use in-memory `Counter`s for billing or auditing.

## 13. Logs and Traces Complementing Metrics

Metrics show trends; logs and traces help investigate a specific operation.

Structured logs should include:

- `operation_id`
- `instance_id`
- `platform_id`/tenant reference per policy
- `operation_type`
- `state_from`, `state_to`
- `attempt`
- `queue_name` or worker pool
- `provider`
- `duration_ms`
- `error_category`

These IDs belong in controlled logs, not metric labels. Never log passwords, tokens, private keys, or binding credentials.

Traces can split spans:

~~~text
osb.provision
  ├── operation.persist
  ├── queue.publish
  ├── worker.claim
  ├── provider.create
  └── provider.reconcile
~~~

For async workers, propagate trace context via messages or start a new trace linked to the initial request trace. Do not depend on the HTTP request's `ThreadLocal`. Maintain a sampling policy to avoid excessive trace volume during heavy polling or retries.

## 14. Testing Metrics and Alerts

Do not only test that a metric exists. Tests must verify values and update timing upon state transitions.

| Scenario | What to Verify |
|---|---|
| Accept provision | Non-terminal count increases; oldest age starts from `accepted_at` |
| Worker claim | Queued decreases, running increases; queue wait recorded on first claim |
| Provider retry | Attempt counter increments; operation remains non-terminal |
| Retry wait | Operation still counts toward backlog and oldest age keeps rising |
| Provision succeeded | Non-terminal count decreases; terminal duration recorded once |
| Provision failed | Failed count increases; failure duration recorded separately |
| Duplicate queue event | Terminal duration is not recorded a second time |
| Broker restart | Gauges are reconstructed from the operation repository |
| Sampler failure | Stale snapshot is detected |
| No open operations | Oldest age returns to 0 or absent per convention |
| Multiple API replicas | Global backlog is not multiplied by scraping multiple targets |
| New tenant ID | No new metric series created per tenant |

### Unit Test with SimpleMeterRegistry

~~~java
@Test
void recordsProvisionDurationOnTerminalTransition() {
    var registry = new SimpleMeterRegistry();
    var metrics = new OperationMetrics(registry);

    metrics.recordTerminal(
            "PROVISION",
            "SUCCEEDED",
            Duration.ofSeconds(42));

    Timer timer = registry.find("service.broker.operation.duration")
            .tag("operation_type", "PROVISION")
            .tag("outcome", "SUCCEEDED")
            .timer();

    assertThat(timer).isNotNull();
    assertThat(timer.count()).isEqualTo(1);
    assertThat(timer.totalTime(TimeUnit.SECONDS)).isEqualTo(42);
}
~~~

This is an example unit test for the recorder. State transition tests should also prove the recorder is called only when the database compare-and-set succeeds.

### Testing Oldest Age with a Fake Clock

Use `Clock.fixed` or a controllable clock to create an accepted operation at a fixed time. After advancing the clock by 120 seconds, the sampler must report oldest age near 120 seconds. This avoids `Thread.sleep` and reduces flaky tests.

### Integration Testing with a Database

Use a production-compatible test database to:

- Create operations in each state.
- Verify aggregate counts by state.
- Verify oldest `accepted_at` considers only non-terminal operations.
- Transition an operation to terminal and confirm counts/age update.
- Verify transaction rollbacks do not corrupt snapshots.
- Run concurrent worker transitions to confirm only one terminal event is recorded.

## 15. Common Observability Pitfalls

### Measuring Only HTTP Latency

A fast `202` response does not mean the service finished provisioning. Measure end-to-end operation duration and oldest age.

### Counting Only Queue Messages

A message claimed by a worker may no longer sit in the queue while the operation is still running or stuck. Track operation backlog from durable state.

### Excluding RETRY_WAIT from Backlog

An operation waiting to retry is still incomplete. Excluding it from the gauge can make dashboards show an empty queue while hundreds of operations wait for retry.

### Recording Duration on Every Poll

`GET last_operation` may be called many times. Do not record provision duration on the polling endpoint; record it once when the operation transitions to terminal.

### Putting Instance/Tenant IDs into Metric Labels

Cardinality grows rapidly and risks exposing metadata. Put IDs into controlled logs/traces and use bounded metric labels.

### Summing Global Gauges Across All Replicas

A global database count exported identically by five replicas can be summed fivefold by Prometheus. Define global/per-instance semantics and aggregation rules.

### Keeping Metrics Only in Memory

Restarts wipe process-local gauges and counters. Backlog gauges and oldest age must be rebuildable from the operation store; observability counters do not replace the ledger.

### Measuring Provider Calls While Forgetting Reconciliation

Provider calls may be fast while the resource is not yet READY. Track the time from provider response until the broker verifies the target state.

## 16. Implementation Checklist

- [ ] Define `accepted_at`, `completed_at`, and the terminal state set.
- [ ] Measure provision duration from acceptance to terminal state.
- [ ] Measure HTTP request latency, queue wait, and provider call duration separately.
- [ ] Record terminal duration exactly once after a successful state transition.
- [ ] Count operations by state, including retry-wait and reconciling.
- [ ] Measure oldest incomplete operation age from `accepted_at`.
- [ ] Distinguish operation backlog from queue depth/consumer lag.
- [ ] Rebuild global gauges from the durable operation store after restarts.
- [ ] Define global vs. per-instance metrics and prevent double-counting across replicas.
- [ ] Use `Timer`/histograms with buckets aligned to plan SLOs.
- [ ] Use bounded labels; never attach tenant, instance, binding, or operation IDs.
- [ ] Secure Prometheus/Actuator endpoints.
- [ ] Provide dashboards for p95/p99, backlog, oldest age, retries, and provider latency.
- [ ] Configure alerts with runbooks and service-specific thresholds.
- [ ] Write tests using `SimpleMeterRegistry`, a fake `Clock`, and database aggregates.
- [ ] Test stale snapshots, duplicate events, and restart recovery.
- [ ] Use logs/traces to drill down without recording credentials.

## Conclusion

To operate a service broker effectively, measure end-to-end provision duration from operation acceptance to terminal state, open operations by state, and the age of the oldest non-terminal operation. Queue depth, queue wait, and provider duration add the perspective needed to pinpoint bottlenecks. In Spring Boot, Micrometer `Timer`/`Counter`/`Gauge` can export telemetry through Actuator/Prometheus; backlog gauges must be built from durable state with clear multi-replica semantics. Recording duration exactly once, accounting for retry-wait and reconciliation, avoiding high metric cardinality, and testing with simulated clocks and databases allow operators to detect backlogs and stuck operations before marketplace users suffer prolonged impact.

## References

- [Spring Boot Reference — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer Documentation — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Prometheus Documentation — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus Documentation — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
