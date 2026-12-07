# Reconciling Measurements Against Test Loads or Controlled Business Data

## Why reconcile metrics with a source of truth?

A metric appearing in the registry or backend does not prove it measures the business accurately. A Counter can increment twice for one order due to retries; a Timer can measure submission time instead of processing time; a Gauge can read a collection not updated synchronously; a histogram can miss buckets due to export configuration. These discrepancies still produce technically valid charts while leading to wrong operational decisions.

Metric reconciliation is the process of comparing Micrometer figures against an independent, controlled source of truth. That source may be a test load with a known request count, a defined business dataset, a transaction table, an event ledger, or counts from a test system capable of accurate accounting.

In module **OBSERVABILITY_INSTRUMENTATION_MICROMETER**, applications use Counter, Gauge, Timer, DistributionSummary, and tags for instrumentation, integrate with Spring Boot, and export metrics to monitoring systems. Reconciliation verifies that instrumentation measures the right events, time boundaries, units, and aggregation scopes.

Three questions must be answered:

1. **What is measured?** Does the metric represent received requests, business successes, processing attempts, or current state?
2. **Where is it counted?** Is the event recorded before the transaction, after commit, when a message is received, or when a task completes?
3. **What is it compared against?** Test data, database, event ledger, or independent counts from a load generator?

Without clarifying these three points, comparing two numbers can be meaningless even when both are called counts.

## Define the measurement contract before running tests

### Describe each metric's boundary

Before reconciling, write out the contract for each meter:

| Component | Must specify | Example |
|---|---|---|
| Meter name | Stable, meaningful name | orders.completed |
| Meter type | Counter, Gauge, Timer, DistributionSummary | Counter |
| Unit | requests, orders, seconds, bytes | orders |
| Recording event | Exact condition changing the meter | Order committed successfully |
| Time boundary | Where measurement starts and ends | From processing start to commit |
| Tags | Classification dimensions with bounded value sets | outcome, channel |
| Scope | One instance, one service, or whole system | Entire checkout service |
| Reconciliation source | Independent data used as ground truth | Committed orders table |
| Retry rule | Count attempts or business operations | One order counted once as completed |
| Data latency | When numbers are considered settled | After queues have drained |

For example, the name **orders.completed** must have one unambiguous definition. If the meter increments when receiving a request while the database persists the order only after commit, it actually measures accepted requests rather than completed orders. You can keep both meters, but name them differently such as orders.accepted and orders.completed.

### Distinguish attempts, requests, and business outcomes

One request can be tried multiple times due to retries. One message can be received multiple times due to redelivery. One order can pass through multiple processing steps before completion.

The following counts are not necessarily equal:

- Requests sent by the client.
- Requests received by the server.
- Handler invocations.
- Successful processing runs.
- Committed transactions.
- Unique business records.
- Acknowledged messages.

When retries are enabled, attempt counts can exceed business operation counts. If a client times out after the server commits, the client may resend the request and generate extra attempts even though the order was created only once via an idempotency key.

Decide whether a meter should reflect individual attempts or unique business outcomes. Do not force metrics with different semantics to be equal.

## Reconcile using a controlled test load

### Prepare the test environment

A load test suitable for reconciliation must control factors that can skew results:

- Use an isolated environment or a dedicated data namespace.
- Identify the application version, Micrometer configuration, and registry.
- Record the number of instances, workers, and retry configuration.
- Use a dataset with dedicated IDs so it can be queried after the test.
- Disable or isolate non-scenario traffic if possible.
- Record start time, end time, and settling wait duration.
- Ensure dashboards or exporters point to the right service and environment.
- Clarify whether metrics are cumulative, step, or windowed before reading values.

Do not run tests in an environment with uncontrolled traffic and compare counter totals against the load generator's sent requests. Metrics may include other traffic, health checks, retries, or background jobs.

### Design a workload with ground truth

A simple scenario might send 1,000 requests with known expected results:

| Scenario | Request count | Expected outcome |
|---|---:|---|
| Successful order placement | 700 | 700 committed orders |
| Rejected by validation | 150 | 150 rejected requests, no orders |
| Business or dependency error | 100 | 100 failed processing runs |
| Client-side timeout | 50 | Must verify whether server continued processing |
| Total | 1,000 | 1,000 requests issued by test |

The numbers in the table are scenario inputs, not an expectation that every metric equals 1,000. If meter orders.completed increments only after commit, the expected count is 700. If meter http.server.requests measures every request handled by the server, its count may differ from 1,000 due to client timeouts, retries, requests never reaching the server, or instrumentation sitting at a different boundary.

For timeouts, inspect the server-side outcome. A client timeout does not prove the server stopped processing. Some requests may complete after the client stopped waiting.

### Divide the workload into phases

An easy-to-analyze test run should be split into phases:

1. **Baseline:** start the application, wait for binders and exporters to stabilize, and record initial measurements.
2. **Warm-up:** send a small batch of requests to initialize connection pools, JIT, and caches; exclude this phase from primary results unless intentional.
3. **Load:** issue the workload with known count and outcome distribution.
4. **Drain:** stop sending requests and wait for async tasks, queues, and transactions to finish.
5. **Snapshot:** capture metrics, database records, and event ledger within the same scope.
6. **Compare:** compute differences and investigate root causes if numbers do not match.

If using a step-based registry, wait for the step containing the final data to publish. If using Prometheus pull, wait for at least one scrape after the workload finishes. With OTLP push, wait for the registry export and Collector processing to complete.

## Reconcile Counters against expected event counts

### Verify counts in a deterministic run

Suppose each order increments the Counter only after the transaction commits:

~~~java
@Service
public class OrderMetrics {

    private final Counter completed;

    public OrderMetrics(MeterRegistry registry) {
        this.completed = Counter.builder("orders.completed")
            .description("Number of orders committed successfully")
            .baseUnit("orders")
            .register(registry);
    }

    public void recordCompleted() {
        completed.increment();
    }
}
~~~

The call site of recordCompleted must match the successful commit event. If called before commit and the transaction rolls back, the metric increments even though no order exists in the business data source.

In systems using transaction events, record after commit via transaction synchronization or events published after commit. Choose a mechanism suited to the framework and avoid recording meters before knowing the final outcome.

### Compare against the business data source

After the workload drains, query the independent data source:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE test_run_id = :run_id
  AND status = 'COMPLETED';
~~~

If the metric carries tag outcome=success and counts only committed orders, the Counter value within the test scope should match the completed record count for that run, after accounting for instances, tags, and timing.

You cannot query a Micrometer Counter by test_run_id unless that tag was designed and controlled. Do not add a unique run ID to metric tags just for reconciliation convenience because each run would create new series. Use a dedicated dataset in the database, log correlation, or an isolated test registry to separate runs.

### Retries and idempotency

Suppose an order goes through three processing attempts yet commits only once. If a Counter measures handler invocations, its value may increase by three. If a Counter measures unique order completions, its value must increase by one.

Maintain separate meters when both figures are valuable:

- orders.processing.attempts: number of times the handler started processing.
- orders.completed: number of unique completed orders.
- orders.processing.failures: number of failed attempts.

Do not share the same meter name for two semantics. When reconciling, determine whether the ledger stores attempts or only the final state of the business operation.

## Reconcile Timers against actual durations

### Timer count and measured operations

Timer records one observation per record call or per stopped sample. If a method is measured once per completed operation, Timer count should match the operation count in the same scope.

Example:

~~~java
Timer processing = Timer.builder("orders.processing")
    .description("Duration to process an order")
    .register(registry);

processing.record(() -> orderProcessor.process(command));
~~~

If the method throws an exception, Timer.record still records the duration of that execution. Therefore, Timer count may include both successes and failures. If you only want successful counts, use a separate Timer or an outcome tag chosen from the final result.

Do not assume Timer count always equals Counter orders.completed. They match only when measuring the exact same set of operations with the same completion rules.

### Compare total time and mean

Timer exposes count and total time. For a given set of operations:

~~~text
mean duration = total time / count
~~~

You can compare total time against an independent timer in a test harness, though the two measurements need not match identically. The test harness may include network, serialization, or client wait time; the service Timer may measure only processing inside the method.

Align start/end boundaries before comparing. For real latency, use tolerances rather than exact equality because schedulers, clocks, JIT, and instrumentation overhead introduce small variations.

Example test with deterministic recorded durations:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
Timer timer = registry.timer("test.operation");

timer.record(50, TimeUnit.MILLISECONDS);
timer.record(150, TimeUnit.MILLISECONDS);

assertThat(timer.count()).isEqualTo(2);
assertThat(timer.totalTime(TimeUnit.MILLISECONDS))
    .isCloseTo(200.0, within(0.001));
~~~

This tests the recording API and unit conversion. It does not replace a load test measuring real application timings.

### Check histogram buckets and SLOs

If a Timer exports histograms, buckets are cumulative counts of observations not exceeding each threshold. For buckets 100 ms, 300 ms, and +Inf:

- The 100 ms bucket must be less than or equal to the 300 ms bucket.
- The 300 ms bucket must be less than or equal to the +Inf bucket.
- The +Inf bucket must match the total histogram count.
- Buckets must share the same units and boundaries across instances.

If a scenario produces 700 operations and all complete, the total count in the histogram must reflect 700 observations if the Timer measures that exact operation set. Counts in SLO buckets help verify the ratio of operations finishing under threshold.

Example rate of completion within 300 ms:

~~~promql
sum(rate(orders_processing_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(orders_processing_seconds_count[5m]))
~~~

Adjust the query for the exporter's actual metric names and labels. If there are no observations in the window, the division has no samples to interpret; do not treat missing results as zero latency.

## Reconcile Gauges against state snapshots

Gauge describes a current value, such as waiting jobs, active connections, or busy workers. A Gauge is not an event counter.

To verify a Gauge, snapshot the underlying source and read the Gauge at nearly the same instant. Example:

~~~java
AtomicInteger queueDepth = new AtomicInteger();

Gauge.builder("jobs.queue.depth", queueDepth, AtomicInteger::get)
    .register(registry);
~~~

In a test, you can set queueDepth to 7 and verify the Gauge returns 7. With a real queue, check whether size() is thread-safe and reflects true state at read time.

Do not sum Gauge values across multiple scrapes to infer total jobs. If queue depth fluctuates 10, 4, 12, those are three state snapshots; their sum of 26 has no business meaning.

Across multiple instances, system-wide queue depth can be the sum of queue depths if each job resides in only one queue. However, max queue depth can be more useful for detecting a bottlenecked instance. Choose the aggregation based on the operational question.

## Reconcile DistributionSummary

DistributionSummary fits numeric values such as payload size, records per batch, or file size. Each record call creates one observation.

With a dataset of known sizes 100, 200, and 500 bytes:

~~~java
DistributionSummary payloadSize =
    DistributionSummary.builder("request.payload.size")
        .baseUnit("bytes")
        .register(registry);

payloadSize.record(100);
payloadSize.record(200);
payloadSize.record(500);
~~~

Expectations in a cumulative registry:

- Count equals 3.
- Total amount equals 800 bytes.
- Mean equals approximately 266.67 bytes.
- Max in a window still holding the samples equals 500 bytes.

Max and percentiles can be affected by expiry/buffer windows; count and total amount depend on registry temporality. When reconciling, specify whether the registry is cumulative or step and which statistics are being compared.

Do not compare total payload bytes with total request count if the metric records sizes multiple times per request or records only after successful request processing.

## Reconcile against a database or event ledger

### Choose an independent source of truth

The reconciliation source should be independent of the exact code updating the metric. If a Counter and a summary table are incremented inside the same buggy branch, they can both be wrong yet still match each other.

Good sources include:

- Committed transaction tables.
- Immutable event ledgers.
- Audit tables written by transactions.
- Datasets created and verified post-run by the test harness.
- Message broker offsets or acknowledged message counts, if that is the measured quantity.

The data source must answer the same question as the metric. If the metric counts completed orders, the source table must filter by the matching completed status and time range.

### Align time ranges

A common mistake is comparing metrics by scrape time against database rows by record creation time. Two systems can use different timestamps:

- Event time: when the business event actually occurred.
- Processing time: when the application processed the event.
- Commit time: when the transaction committed.
- Ingestion time: when data entered the analytics system.
- Scrape/export time: when the metric was collected or shipped.

With asynchronous processing, an event can occur earlier and commit later. If you query the database by created_at while the metric increments at completed, windows can shift apart.

Use half-open time intervals [from, to) and one consistent timezone. Record test run start/end timestamps, and wait for queues to drain or processing lag to settle before finalizing results.

### Eventual consistency and late-arriving data

Some systems update databases, search indexes, or data warehouses asynchronously. Metrics can increment right after processing completes, while analytical records appear several minutes later.

If you reconcile too early, metrics will look higher than the database. This may be synchronization lag rather than faulty instrumentation.

Determine the data freshness SLA of the reconciliation source. You can perform bounded polling until the dataset stabilizes, or use a more synchronous event ledger. Record the snapshot timestamp and acceptable lag.

### Transaction rollback and metric recording

If a metric increments before commit, a rollback can leave the Counter higher than final database rows. Recording only after commit avoids counting failed transactions, though you must account for the process crashing right after commit before updating the metric.

In-memory metrics are not a durable transaction storage system. When absolute accounting accuracy is required, the source of truth must be the database/event ledger; metrics are operational signals. A transactional outbox or post-commit events help synchronize events, while still requiring idempotency and retry handling.

## Handle multiple instances and counter resets

When running multiple instances, each instance can have a meter with the same name and tags yet distinct series per resource or instance label. Service-wide ground truth must be compared against the sum across instances over the same window.

For cumulative counters, compute rate or increase on each series first before aggregating so Prometheus handles per-instance resets individually:

~~~promql
sum by (service) (
  increase(orders_completed_total[10m])
)
~~~

Do not sum raw counters before taking rate if per-instance resets must be detected. If an instance restarts during a test, the counter in the new process starts over.

For step/delta registries, sum deltas belonging to the same interval and verify instances use compatible step intervals. Do not apply cumulative-counter queries to delta data unless the backend converts temporality.

If the same event is processed on two instances due to retry or redelivery, attempt metrics may increment twice while the business ledger holds only one outcome. That is a semantic difference to explain, not automatically a bug.

## Quantify discrepancies and set tolerances

### Absolute and relative differences

When comparing a metric against ground truth, compute:

~~~text
absolute_difference = observed - expected

relative_difference =
    (observed - expected) / expected * 100%
~~~

If expected equals 0, do not calculate relative difference with the formula above; use absolute difference or a custom rule.

For example, expected is 700 orders and the observed metric is 698:

- Absolute difference: -2.
- Relative difference: approximately -0.286%.

Do not apply the same tolerance across all meters. Counts in a deterministic test after drain generally need to match exactly if semantics match. Timer durations may need tolerance. Gauge snapshots need synchronized read times. Backend rates are estimates based on scrape intervals and query windows.

### Tolerances must derive from system behavior

You can define acceptance categories:

| Check type | Expectation | Reasonable tolerance |
|---|---|---|
| Business Counter in deterministic test | Unique committed events | Typically exact match after drain |
| Timer count | Measured observations | Exact if boundaries match |
| Timer total time | Sum of durations of same code path | Small error from clock and overhead |
| Gauge | Snapshot of current state | Synchronized timing or bounded error from concurrent updates |
| Rate | Throughput over window | Error from scrape interval, sampling, and interpolation |
| Histogram percentile | Quantile estimated from buckets | Depends on bucket width and sample size |
| Warehouse data | Late business aggregations | Per source synchronization SLA |

Document tolerances in test reports. Loosening tolerances just to make tests pass without explaining the source of discrepancy hides instrumentation bugs.

## Example reconciliation test in Spring Boot

You can write an integration test that runs a deterministic set of commands and then compares the registry with business results. The example below illustrates checking count and total time; the business fixture must supply the committed result count:

~~~java
@SpringBootTest
class OrderMetricsReconciliationTest {

    @Autowired
    OrderService orderService;

    @Autowired
    MeterRegistry registry;

    @Autowired
    OrderRepository orderRepository;

    @Test
    void metricsMatchCommittedOrders() {
        List<OrderCommand> commands = TestOrders.createSuccessfulCommands(20);

        commands.forEach(orderService::placeOrder);

        long committed = orderRepository.countByTestRunIdAndStatus(
            TestRun.currentId(),
            OrderStatus.COMPLETED
        );

        Counter counter = registry.find("orders.completed").counter();

        assertThat(counter).isNotNull();
        assertThat(counter.count()).isEqualTo((double) committed);
        assertThat(committed).isEqualTo(20);
    }
}
~~~

This is a test skeleton; repository names, statuses, and test fixtures must match the actual application. Ensure the registry is cleared or tests use controlled dedicated meter names/tags so data from prior tests does not skew counts. Do not use unique test run IDs as production tags solely to isolate tests.

If the Counter is recorded after commit, the test must invoke the service across a real transaction boundary and wait for the transaction to finish before reading the meter. If events are processed asynchronously, wait for consumer drain or completion conditions instead of arbitrary sleeps.

### Check Timer count and duration

You can extend the test to verify the Timer measures the right number of operations:

~~~java
Timer timer = registry.find("orders.processing")
    .tag("outcome", "success")
    .timer();

assertThat(timer).isNotNull();
assertThat(timer.count()).isEqualTo(20);
assertThat(timer.totalTime(TimeUnit.MILLISECONDS))
    .isGreaterThan(0.0);
~~~

Count can be asserted exactly when each successful order creates exactly one observation. Total time should be compared against a bound or reference measurement sharing the same boundary, not strictly equated to the wall-clock duration of the whole test.

## Full reconciliation workflow

A repeatable workflow for any instrumentation change:

1. **Read meter definition:** confirm name, type, unit, tags, and measured event.
2. **Identify ground truth:** choose an independent dataset, transaction table, or event ledger.
3. **Create a run ID in test data:** use it to filter database/logs; never put unique IDs into metric tags.
4. **Initialize registry and capture baseline:** ensure counts from prior tests are not mixed in.
5. **Run controlled workload:** know expected request count, outcomes, retries, and concurrency.
6. **Wait for completion:** drain queues, wait for commits, and wait for exporter/scrape/step publication.
7. **Snapshot metrics:** pull the exact service, instances, labels, and time window.
8. **Snapshot business source:** query the same run and same time rules.
9. **Compare by semantics:** count against count, duration against same boundary, Gauge against snapshot, buckets against thresholds.
10. **Compute discrepancies:** apply pre-defined tolerances.
11. **Investigate differences:** check retries, rollbacks, duplicates, sampling, resets, late events, and cardinality.
12. **Record test results:** log application version, registry, configuration, and conclusions.

## When metrics do not match ground truth

Do not patch a Counter or add a compensating increment just to make dashboards match the database. First find the cause in event boundaries and lifecycles.

| Symptom | Possible cause | How to verify |
|---|---|---|
| Counter higher than record count | Retries, duplicate delivery, metric incremented before commit | Compare attempt logs, idempotency keys, and transaction outcomes |
| Counter lower than record count | Missed success branch, event listener skipped, meter filtered | Inspect code paths and registry |
| Timer count higher than business completions | Timer records failures or retry attempts too | Check recording boundary and outcome tag |
| Timer count lower than request count | Only some routes/methods measured, async not stopped | Check proxies, callbacks, and instrumentation |
| Timer sum differs from test harness | Different measurement boundaries or units | Compare start/stop points and unit conversions |
| Gauge fluctuates erratically | Non-thread-safe source or replaced object | Check lifecycle and concurrency |
| Histogram buckets do not match count | Different bucket config, labels, or export | Check exposition and +Inf bucket |
| Backend lower than registry | Export failure, missed scrapes, unpublished step | Check exporter, Collector, and scrape times |
| Database lower than metrics right after test | Eventual consistency or incomplete transactions | Wait for drain and sync SLA |
| Multi-instance totals off | Counter resets, duplicate instances, or wrong query | Inspect individual series before aggregation |

## Cardinality in reconciliation tests

Tests may need to separate scenarios, but should not generate a unique tag value per request or per run. A test creating 10,000 request IDs and putting all of them into tags can make the registry allocate 10,000 meters in a single run.

Use tags with bounded value sets such as:

- scenario: success, validation_failure, dependency_timeout.
- outcome: success, failure, timeout.
- operation: create_order, cancel_order, refund.
- region: defined deployment regions.

Use run IDs in the database, logs, or test reports to filter data. If you need to test meters per scenario in an isolated registry, you can use test-only names/tags in test environments, but do not carry that convention to production.

## Common pitfalls

**Comparing every Counter to requests sent by the load generator.** Requests may never reach the server, be retried, or end before/after the measurement boundary. Pick a source of truth with matching semantics.

**Reconciling too early.** Queues, transactions, and exporters may not have finished. Wait for clear drain and publish conditions.

**Counting attempts as business completions.** Retries can create multiple calls for one business result. Separate meters by meaning.

**Incrementing Counter before commit and comparing with committed records.** Rollbacks create discrepancies. Pick a recording point aligned with the desired outcome.

**Expecting Timer sum to equal total test wall-clock.** Timers may measure individual operations, while test harnesses include network, queues, and wait times. Compare across identical boundaries.

**Summing Gauges over time.** Gauges are state snapshots, not event counts.

**Comparing max or percentiles without considering windows.** Expiry, buffer length, and histogram settings affect results.

**Using run ID as a metric tag.** Cardinality grows with every run. Keep IDs in test data sources and logs.

**Reusing one accumulating registry across tests without baselines.** Stale counts corrupt test results. Isolate registries or compute deltas properly.

**Verifying meters only in memory.** Exporters, Collectors, scrape intervals, and backends can delay or drop data. Verify the entire pipeline when validating operations.

## Metric reconciliation checklist

Before concluding instrumentation is accurate, verify:

1. Does the metric have a clear event definition and recording boundary?
2. Is the ground truth source independent of the metric-updating code?
3. Does the workload have known counts, outcomes, retries, and concurrency?
4. Have baselines and data from prior test runs been isolated?
5. Is the Counter counting attempts, requests, or business outcomes?
6. Does the Timer measure the right interval and have the matching count?
7. Is the Gauge compared against a near-simultaneous state snapshot?
8. Does DistributionSummary use the same unit and dataset?
9. Are histogram buckets monotonic and does +Inf match count?
10. Have transactions, async queues, and eventual consistency settled?
11. Are metrics cumulative, step, or windowed; have scrapes/exports completed?
12. Have multiple instances and counter resets been handled properly?
13. Are tolerances defined upfront with technical justification?
14. Are tags low-cardinality and free of unique IDs?
15. Are reconciliation results saved with version, configuration, and data sources?

## Conclusion

Reconciling metrics against test loads or controlled business data confirms that meters reflect the right events and measurement boundaries. Define semantics first, build a workload with ground truth, wait for transactions/queues/exports to finish, and compare each meter type against its matching independent source.

Counters must be reconciled against matching event types; Timers need the same operation set and time boundaries; Gauges need state snapshots; DistributionSummaries and histograms need matching units and sample scopes. When numbers diverge, inspect retries, rollbacks, eventual consistency, resets, steps, scrapes, and exporters before altering instrumentation. A repeatable reconciliation workflow catches measurement bugs early and builds confidence in dashboards, SLOs, and operational alerts.
