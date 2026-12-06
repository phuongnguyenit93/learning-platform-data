# Observing Connect Tasks, Streams State Stores, and State Restoration

Both Kafka Connect and Kafka Streams can run steadily at the process level yet still fail to finish their work as expected. A Connect worker can remain alive while a task repeatedly fails; a Kafka Streams instance can report `RUNNING` while tasks stall, processing lag climbs, or standby state fails to catch up. Therefore, monitoring must go deeper than JVM health: you must observe connectors/tasks, record processing rates, errors, lag, state stores, and changelog restoration progress.

This article focuses on three signal layers: **Kafka Connect workers/connectors/tasks**, **Kafka Streams tasks/state stores**, and **state restoration from changelogs**. Exact JMX metrics can vary by Kafka version, connector plugin, and exporter configuration; verify actual MBeans before standardizing dashboards.

## 1. Distinguishing Workers, Connectors, Tasks, and State Stores

Kafka Connect and Kafka Streams have different execution models:

| Component | Role | Signals to Observe |
|---|---|---|
| Connect worker | JVM process running the framework, plugins, REST API, and tasks | Worker availability, startup, CPU/heap, network, connector/task counts |
| Connector | Source or sink integration definition | Connector state, configuration, task count, startup errors |
| Connect task | Execution unit reading a source or writing a sink | Task state, record rate, poll/send latency, lag, and errors |
| Streams application | A Kafka Streams topology sharing an `application.id` | Application/thread state, processing rate, rebalances, errors |
| Streams task | Processing unit for one or more assigned partitions | Process rate/latency, active/standby, commits, record lateness |
| State store | Local state materialized by the topology | Store availability, restore progress, RocksDB/disk, changelog |

A `RUNNING` worker does not mean every connector/task is `RUNNING`. Similarly, a Kafka Streams application in `RUNNING` state does not prove all state store queries are ready or that no partition is processing slowly.

```mermaid
flowchart TB
    subgraph CONNECT[Kafka Connect worker]
        W[Worker JVM / REST / JMX]
        C1[Source connector]
        C2[Sink connector]
        T1[Source task 0]
        T2[Source task 1]
        T3[Sink task 0]
        C1 --> T1
        C1 --> T2
        C2 --> T3
        W --> C1
        W --> C2
    end
    subgraph STREAMS[Kafka Streams application]
        A[Streams instance]
        TH[Stream thread]
        TK[Task / processor topology]
        SS[(Local state store)]
        CH[(Changelog topic)]
        A --> TH --> TK --> SS
        SS <--> CH
    end
```

## 2. Checking Connector and Task Status via REST API

Kafka Connect exposes a REST API to inspect connector and task states. Most commonly used endpoints:

```bash
curl -s http://connect-1.internal:8083/connectors

curl -s http://connect-1.internal:8083/connectors/orders-source/status

curl -s http://connect-1.internal:8083/connectors/orders-source/tasks

curl -s http://connect-1.internal:8083/connectors/orders-source/tasks/0/status
```

`/connectors/{name}/status` returns the connector's state and task list, including state, worker ID, and stack trace if a task failed. Individual task endpoints are useful when a connector has many tasks and only one fails.

Common states include:

| State | Operational Meaning |
|---|---|
| `RUNNING` | Connector/task is actively run by the framework |
| `FAILED` | Startup or execution failed; inspect the trace and worker logs |
| `PAUSED` | Connector has been paused upon request |
| `RESTARTING` | Framework is performing a restart |
| `UNASSIGNED` | Task is not currently assigned to a worker at observation time |
| `STOPPED` | Connector is stopped (supported in newer versions; not all task statuses include this state) |

The exact set of states and their representation can vary by version. Read `state`, `worker_id`, and `trace` rather than only checking HTTP 200 from the REST endpoint.

REST status is a point-in-time snapshot. A connector can transition immediately after the response returns. For sustained alerting, combine controlled polling, JMX metrics, and worker logs. Avoid polling the REST API excessively from every dashboard panel; cache results or use an appropriate collector.

## 3. Kafka Connect Worker-Level Metrics

Worker metrics reveal whether the framework creates and manages connectors/tasks reliably. Common MBeans belong to `kafka.connect:type=connect-worker-metrics`:

| Metric | Meaning | Usage |
|---|---|---|
| `connector-count` | Number of connectors managed by the worker | Spot unexpected connector count changes |
| `task-count` | Number of tasks managed by the worker | Track load and assignment changes |
| `connector-startup-attempts-total` | Total connector startup attempts | Spot repeated restarts |
| `connector-startup-success-total` | Total successful connector startups | Compare against attempts/failures |
| `connector-startup-failure-total` | Total failed connector startups | Alert on config/plugin/connectivity errors |
| `task-startup-attempts-total` | Total task startup attempts | Detect task churn |
| `task-startup-success-total` | Total successful task startups | Track stability |
| `task-startup-failure-total` | Total failed task startups | Locate faulty workers or plugins |

Startup metrics are cumulative counters; apply `rate()` or `increase()` over time intervals when exporting to Prometheus. Intentional restarts also increment attempts/successes; correlate with deployment events and logs before declaring an incident.

If `task-count` drops unexpectedly, check connector statuses, task assignments, and worker logs. If task counts oscillate continuously, there may be rebalances, restart loops, or frequent connector config updates.

### Connector/Task Lifecycle and Rebalance Metrics

Beyond worker metrics, Kafka Connect provides `connector-metrics`, `connector-task-metrics`, and `connect-worker-rebalance-metrics`:

| MBean / Metric | Meaning |
|---|---|
| `connector-metrics`: `connector-class`, `connector-type`, `connector-version`, `status` | Identify plugin and connector state |
| `connector-task-metrics`: `status`, `task-class`, `task-version` | State and implementation of each task |
| `batch-size-avg` / `batch-size-max` | Average/maximum batch size of a task |
| `offset-commit-avg-time-ms` / `offset-commit-max-time-ms` | Average/maximum offset commit duration |
| `offset-commit-failure-percentage` / `offset-commit-success-percentage` | Offset commit failure/success percentage |
| `pause-ratio` / `running-ratio` | Fraction of time the task spends paused/running |
| `completed-rebalances-total` | Total worker rebalances completed |
| `rebalance-avg-time-ms` / `rebalance-max-time-ms` | Average/maximum rebalance duration |
| `rebalancing` / `time-since-last-rebalance-ms` | Whether the worker is rebalancing and time since last rebalance |

If task startup failures rise together with rebalance counts, inspect worker membership, network connectivity to Kafka, plugin availability, and task startup time. Frequent rebalances disrupt throughput and can cause continuous task movement.

## 4. Source Task Metrics

Source tasks read from external systems and write records to Kafka. Common MBeans belong to `kafka.connect:type=source-task-metrics,connector=...,task=...`.

| Metric | Meaning | Interpretation |
|---|---|---|
| `source-record-poll-total` | Total records obtained by the task from the source via `poll()` | Measures data returned by source |
| `source-record-poll-rate` | Rate of records polled | Source read throughput |
| `source-record-write-total` | Total records successfully written to Kafka per task metrics | Compare against polled records |
| `source-record-write-rate` | Rate of records written to Kafka | Publish throughput |
| `source-record-active-count` / `source-record-active-count-avg` / `source-record-active-count-max` | Records polled but not yet fully written to Kafka | Sustained growth indicates write-path bottleneck |
| `poll-batch-avg-time-ms` | Average time to poll a batch from source | Evaluate source read latency |
| `poll-batch-max-time-ms` | Maximum time to poll a batch | Spot source spikes |
| `transaction-size-avg` / `transaction-size-max` | Size of committed source task transactions | Track batch/transaction size when connector uses transactions |

Names and metric sets can vary by version. Some plugins add custom metrics such as rows read, tables synced, offset commits, snapshot progress, or log positions; these are helpful but not part of a universal contract across all connectors.

`source-record-poll-*` counts records before transformations; `source-record-write-*` counts records after transformations and excludes filtered records. Therefore, `poll-total` exceeding `write-total` does not necessarily mean data loss; inspect SMTs/filters and `source-record-active-count`.

### Interpreting Source Poll and Write Rates

- Low poll rate and high poll batch time: slow source, expensive queries, API rate limits, or connector waiting on data.
- High poll rate with low write rate: slow Kafka write path, producer retries/throttling, or CPU-heavy serialization.
- Poll total rising while write total lags persistently: inspect active records, batch writes, and worker logs.
- Both poll and write rates at 0: source may have no changes, connector may be paused, task may be hung, or source may be unreachable; cross-check state and source offsets.

Do not treat `poll-rate = 0` as an error if the source genuinely has no changes. For CDC, additionally monitor source log positions such as PostgreSQL LSN or MySQL binlog position via plugin metrics/logs.

## 5. Sink Task Metrics

Sink tasks read records from Kafka and write them to target systems. Common MBeans belong to `kafka.connect:type=sink-task-metrics,connector=...,task=...`.

| Metric | Meaning | Interpretation |
|---|---|---|
| `sink-record-read-total` | Total records the task read from Kafka | Sink input throughput |
| `sink-record-read-rate` | Record read rate | Compare against target write capacity |
| `sink-record-send-total` | Total records sent/written per sink task metrics | Target processing throughput |
| `sink-record-send-rate` | Rate of records sent to target | Detect slow sinks |
| `sink-record-active-count` / `sink-record-active-count-avg` / `sink-record-active-count-max` | Records read but not yet fully committed/flushed/acknowledged by sink | Sustained growth indicates slow target writes |
| `sink-record-lag-max` | Maximum lag in records the task trails behind consumer position on assigned partitions | Spot far-behind partitions/tasks |
| `put-batch-avg-time-ms` | Average time for the task to send a batch to the sink | Evaluate target write latency |
| `put-batch-max-time-ms` | Maximum time to send a batch to the sink | Spot spikes or timeouts |
| `offset-commit-completion-rate` / `offset-commit-completion-total` | Rate/total of successfully completed offset commits | Check sink commit progress |
| `offset-commit-skip-rate` / `offset-commit-skip-total` | Rate/total of late completions skipped | Detect delayed commit completions |

In standard Kafka 4.4 metrics, `sink-record-lag-max` is record lag relative to consumer position on assigned partitions; there is no corresponding `sink-record-lag-avg` in that standard metric table. Do not equate it with consumer group lag computed as log end offset minus committed offset. Connector plugins may expose additional custom metrics.

`sink-record-read-*` measures records before transformations; `sink-record-send-*` measures records after transformations excluding filtered records. Thus, a difference between read and send can be expected SMT behavior rather than the sink dropping records.

### Interpreting Sink Read/Send Rates

- High read rate with persistently low send rate: target system, batch flushing, or connector transformations may be the bottleneck.
- Both read and send rates low while consumer lag climbs: task may be failing, retrying, or downstream may be rejecting writes.
- `put-batch-avg-time-ms` or `put-batch-max-time-ms` rising alongside lag: inspect target connection pools, database locks, API rate limits, and timeouts.
- One task lagging high while peer tasks stay normal: uneven partition assignment, partition key skew, or a slow target endpoint.

For database sinks, also monitor connection pools, transaction duration, deadlocks, commit latency, and retry counts. Kafka Connect only shows the path up to the target; database metrics explain why writes are slow.

## 6. Error Metrics, Retries, and Dead-Letter Queues

Kafka Connect includes task error metrics to observe record failures and DLQs. Common metrics:

| Metric | Meaning |
|---|---|
| `total-record-errors` | Total record errors recorded by the framework |
| `total-record-failures` | Total record failures per error-handling policy |
| `total-records-skipped` | Total records skipped per tolerance policy |
| `deadletterqueue-produce-requests` | Number of requests sending records to the DLQ |
| `deadletterqueue-produce-failures` | Number of failed DLQ sends |
| `total-errors-logged` | Total errors logged |
| `last-error-timestamp` | Epoch timestamp of the task's most recent error |
| `total-retries` | Total retried operations |

Metrics and exact accounting vary by version. Combine with error-handling configs like `errors.tolerance`, `errors.deadletterqueue.topic.name`, `errors.deadletterqueue.context.headers.enable`, and task logs.

DLQ does not mean records succeeded in business processing. When records are skipped or routed to a DLQ, offsets may continue advancing per framework policy. Establish a workflow to investigate, remediate data, and replay DLQ records; otherwise, tasks can stay `RUNNING` while target data remains incomplete.

Not every exception inside a connector plugin automatically becomes a DLQ-routable record error. Database connectivity failures or fatal task exceptions can put the task into `FAILED`. Distinguish conversion/record errors from infrastructure or connector implementation errors.

## 7. Observing Connect Internal Topics and Worker Groups

In distributed mode, Kafka Connect uses internal topics to store configs, source offsets, and status. If these topics are unhealthy, tasks may struggle to start, recover, or synchronize state.

| Internal Topic | Role | Signals to Check |
|---|---|---|
| `config.storage.topic` | Connector/task configurations | Topic exists, single partition, healthy replication and ISR |
| `offset.storage.topic` | Source offsets | Log compaction, replication, write availability, and offset progress |
| `status.storage.topic` | Connector/task statuses | Workers updating states, topic free of ISR errors |

These are control-plane topics. Never delete, truncate, or manually edit their records to fix a failing task. Monitor broker health, under-replicated partitions, request errors, and disk usage on brokers hosting internal topics.

When workers leave or rejoin the group, Connect may rebalance tasks. Correlate rebalance timestamps with task restarts, throughput dips, and connector statuses. If plugin versions are inconsistent across workers, tasks may be assigned to a worker lacking the plugin and fail on startup.

## 8. Kafka Streams Application and Task Metrics

Kafka Streams provides JMX metrics at application, thread, task, processor node, and state store scopes. Common MBean groups:

```text
kafka.streams:type=stream-metrics,...
kafka.streams:type=stream-thread-metrics,...
kafka.streams:type=stream-task-metrics,...
kafka.streams:type=stream-processor-node-metrics,...
kafka.streams:type=stream-state-metrics,...
```

Key metrics:

| Metric | Meaning | When Anomalously Rising/Falling |
|---|---|---|
| `process-rate` / `process-total` | Rate/total of processed records | Sudden drop may indicate idle input, paused task, or slow processor |
| `process-latency-avg` / `process-latency-max` | Record processing duration | Increases may point to CPU, Serde, state store, or downstream calls |
| `poll-rate` / `poll-latency-avg` | Kafka poll rate and latency | Slow polls reduce throughput and increase lag |
| `commit-rate` / `commit-latency-avg` | Commit frequency and latency | Slow commits may relate to brokers, transactions, or state |
| `punctuate-rate` / `punctuate-latency-avg` | Punctuation frequency and duration | Heavy callbacks can block the stream thread |
| `active-process-ratio` | Fraction of time thread/task spends actively processing | Low values may indicate waiting on input, I/O, or no active tasks |
| `record-lateness-avg` / `record-lateness-max` | Record timestamp lag behind stream time | Rising values indicate out-of-order/late events |
| `skipped-records-total` | Records skipped due to errors or policy | Increases warrant inspecting logs, deserialization, and timestamps |
| `record-rate` / `record-total` | Rate/total records restored on a task | Track task restoration progress |
| `update-rate` / `update-total` | Rate/total state updates applied | Track state update intensity |

Not all metrics exist at every scope or in every version. For example, task metrics carry `thread-id` and `task-id`, while processor node metrics add `processor-node-id`. When building dashboards, retain these labels to identify bottlenecked tasks or processors, while bounding export cardinality.

## 9. State Stores, Changelogs, and the Restoration Process

Stateful operations such as `count()`, `aggregate()`, windowed aggregations, and joins can materialize state stores. Kafka Streams typically maintains local state stores—such as RocksDB—and writes to changelog topics so state can be rebuilt after task migration or process restarts.

Restoration typically proceeds as follows:

1. Task is assigned to a stream thread.
2. Kafka Streams determines the changelog partition and offset range to restore.
3. State store is created or opened in the local directory.
4. Records from the changelog are fetched and applied to the store.
5. Once restoration completes, the task transitions to active processing (or proceeds per standby task lifecycle).

```mermaid
sequenceDiagram
    participant A as Kafka Streams task
    participant K as Changelog topic
    participant R as Local state store
    A->>K: Fetch from checkpoint/offset to restore
    K-->>A: Changelog records
    A->>R: Apply state updates
    loop Until caught up
        A->>K: Fetch next batch
        K-->>A: Records
        A->>R: Apply batch
    end
    A->>A: Mark restore complete
    Note over A,R: Task resumes processing input once lifecycle allows
```

Restore time depends on changelog volume, broker/network speed, partition count, local disk write speed, RocksDB compaction, and CPU. A slow-restoring task can stall processing of new input on its partitions; if the application serves Interactive Queries, the corresponding store may remain temporarily unqueryable.

### Active Tasks and Standby Tasks

Active tasks process input partitions and update state. Standby tasks maintain warm copies of state by reading changelogs, shortening recovery time when an active task moves to another instance. Configure standby counts with `num.standby.replicas`. Standbys do not process input like active tasks, and their state can lag slightly behind the active task.

When an active instance fails, Kafka Streams can promote an eligible standby or spin up a new task and restore from the changelog. If a standby is caught up, failover is generally faster than restoring the entire state from scratch. However, standby replicas consume CPU, network, disk, and broker resources.

## 10. Restore Metrics and State Restore Listeners

Kafka Streams provides state store/restore metrics, generally under `stream-state-metrics`, with some record-progress metrics under `stream-task-metrics`. In Kafka 4.4, representative metrics include:

| Metric | Meaning |
|---|---|
| `restore-rate` | State store restoration rate |
| `restore-latency-avg` / `restore-latency-max` | Average/maximum restore execution time, measured in nanoseconds in Kafka Streams metrics |
| `record-rate` / `record-total` | Rate/total records restored on the task |
| `commit-latency-avg` / `commit-latency-max` | Average/maximum state store commit time |
| `put-rate`, `put-all-rate`, `get-rate`, `range-rate`, `all-rate` | Frequency of state store operations; reveals store access patterns |
| `record-e2e-latency-avg` | Record end-to-end latency at state store scope; recorded at `trace` level |

State store metrics are predominantly recorded at `debug` level; `record-e2e-latency-*` requires `trace`, whereas `num-open-iterators` and `num-keys` use `info`. You can set `metrics.recording.level=debug` during deep investigations, but assess overhead and cardinality before enabling broadly in production. `restore-rate` is a store-specific metric; do not assume it represents bytes/second or records/second unless the version's metric description specifies so.

Beyond JMX, register a `StateRestoreListener` to receive restore lifecycle callbacks:

```java
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.streams.processor.StateRestoreListener;

public final class RestoreObserver implements StateRestoreListener {

    @Override
    public void onRestoreStart(TopicPartition partition,
                               String storeName,
                               long startingOffset,
                               long endingOffset) {
        log.info("Restore started: store={}, partition={}, range={}..{}",
                storeName, partition, startingOffset, endingOffset);
    }

    @Override
    public void onBatchRestored(TopicPartition partition,
                                String storeName,
                                long batchEndOffset,
                                long numRestored) {
        log.debug("Restore batch: store={}, partition={}, end={}, records={}",
                storeName, partition, batchEndOffset, numRestored);
    }

    @Override
    public void onRestoreEnd(TopicPartition partition,
                             String storeName,
                             long totalRestored) {
        log.info("Restore completed: store={}, partition={}, records={}",
                storeName, partition, totalRestored);
    }
}
```

Register the listener before calling `streams.start()`:

```java
streams.setGlobalStateRestoreListener(new RestoreObserver());
streams.start();
```

`StateRestoreListener` tracks active task restoration. It does not track standby/warm-up tasks continuously updating state from changelogs. To observe standbys, use `StandbyUpdateListener`:

```java
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.streams.processor.StandbyUpdateListener;
import org.apache.kafka.streams.processor.TaskId;

streams.setStandbyUpdateListener(new StandbyUpdateListener() {
    @Override
    public void onUpdateStart(TopicPartition partition,
                              String storeName,
                              long startingOffset) {
        log.info("Standby update started: store={}, partition={}, offset={}",
                storeName, partition, startingOffset);
    }

    @Override
    public void onBatchLoaded(TopicPartition partition,
                              String storeName,
                              TaskId taskId,
                              long batchEndOffset,
                              long batchSize,
                              long currentEndOffset) {
        long offsetGapEstimate = Math.max(0, currentEndOffset - batchEndOffset - 1);
        log.debug("Standby batch: store={}, task={}, loaded={}, remainingOffsetGap={}",
                storeName, taskId, batchSize, offsetGapEstimate);
    }

    @Override
    public void onUpdateSuspended(TopicPartition partition,
                                  String storeName,
                                  long storeOffset,
                                  long currentEndOffset,
                                  StandbyUpdateListener.SuspendReason reason) {
        log.info("Standby update suspended: store={}, partition={}, reason={}",
                storeName, partition, reason);
    }
});
```

Set both listeners before `streams.start()`. `offsetGapEstimate` is only an offset-based estimate; compacted changelogs can contain gaps, so it does not always match remaining record counts. Listeners are shared across state updater threads, so implementations must be thread-safe; keep callbacks brief and free of blocking I/O. Record metrics/logs and offload heavy work to an application executor. Standby updates are continuous and have no completion callback equivalent to `onRestoreEnd`.

`onRestoreStart` provides starting and ending offsets at restoration start. The offset difference can estimate remaining volume, though offsets do not always equal exact record counts due to compacted changelog gaps. Use batch callbacks and actual restore metrics to track progress.

### RocksDB and State-Store Operation Metrics

For RocksDB-backed state stores, `stream-state-metrics` also provides store operation and local I/O metrics:

| Metric | Meaning |
|---|---|
| `put-latency-avg` / `put-latency-max`, `get-latency-avg` / `get-latency-max` | Key-value state read/write latency |
| `bytes-written-rate` / `bytes-written-total` | Bytes written to RocksDB |
| `bytes-read-rate` / `bytes-read-total` | Bytes read from RocksDB |
| `memtable-bytes-flushed-rate` | Rate of memtable flushes to disk |
| `memtable-flush-time-avg` / `memtable-flush-time-max` | Memtable flush duration |
| `block-cache-data-hit-ratio` / `block-cache-index-hit-ratio` | Cache hit ratio for data/index blocks |
| `write-stall-duration-avg` / `write-stall-duration-total` | Duration RocksDB spent in write stalls |
| `compaction-time-avg` / `compaction-time-max` | Compaction duration |
| `num-open-iterators`, `oldest-iterator-open-since-ms` | Number of open iterators and creation timestamp of oldest open iterator |

Most RocksDB statistics use `debug` recording level; collecting detailed statistics can affect performance and some values update periodically. Metrics like `num-open-iterators` use `info` recording level. Enable debug when investigating:

```properties
metrics.recording.level=debug
```

Avoid enabling `trace` or all debug metrics across every application without evaluating overhead. If iterator counts or open durations rise continuously, check whether Interactive Queries code closes every `KeyValueIterator` inside `try-with-resources`.

## 11. Monitoring the Kafka Streams Lifecycle

Kafka Streams has application states such as `CREATED`, `REBALANCING`, `RUNNING`, `PENDING_SHUTDOWN`, `NOT_RUNNING`, and `ERROR` (exact set depends on version). You can register a state listener:

```java
streams.setStateListener((newState, oldState) -> {
    log.info("Kafka Streams state changed: {} -> {}", oldState, newState);
    stateGauge.set(newState == KafkaStreams.State.RUNNING ? 1 : 0);
});
```

`RUNNING` means the instance entered the running lifecycle state in the framework; it does not prove every task achieves healthy throughput, standby replicas are caught up, or output records are timely. During rebalances, an instance can briefly leave `RUNNING`; active tasks must finish restoring before processing new input, while standbys may keep catching up in the background. Therefore, also track restore callbacks, task assignments, processing rates, and query readiness.

Do not use a single `RUNNING` gauge as the readiness probe for all state stores. With Interactive Queries, check specific stores via `KafkaStreams.store(...)`, handle `InvalidStateStoreException` when stores are not yet ready, and report readiness only once mandatory stores are queryable.

## 12. JMX Exporter and Prometheus for Connect and Streams

Kafka Connect workers and Kafka Streams applications can both emit JMX metrics. Use the Prometheus JMX Exporter Java agent or your platform's metrics mechanism to scrape each process.

Example scraping Connect workers and Streams instances:

```yaml
scrape_configs:
  - job_name: kafka-connect
    static_configs:
      - targets:
          - connect-1.internal:9404
          - connect-2.internal:9404

  - job_name: kafka-streams
    static_configs:
      - targets:
          - streams-1.internal:9405
          - streams-2.internal:9405
```

Exported metric names depend on JMX Exporter rules. Standardize labels such as `cluster`, `worker`, `connector`, `task`, `application`, `thread`, `task_id`, and `store` within cardinality limits. Never put stack traces, payloads, event IDs, or per-record varying labels into metrics.

### Illustrative PromQL Examples

The metric names below are assumed standardized exporter names, not mandatory defaults across all Kafka versions.

Connect task startup failure rate:

```promql
sum by (cluster, worker) (
  rate(kafka_connect_task_startup_failure_total[5m])
)
```

Sink record send rate by connector/task:

```promql
sum by (cluster, connector, task) (
  rate(kafka_connect_sink_record_send_total[5m])
)
```

Total Connect record errors:

```promql
sum by (cluster, connector, task) (
  increase(kafka_connect_total_record_errors[10m])
)
```

Streams processing rate by application/task:

```promql
sum by (application, task_id) (
  rate(kafka_streams_process_total[5m])
)
```

Restore record rate:

```promql
sum by (application, task_id, store) (
  rate(kafka_streams_task_record_total[5m])
)
```

State store restore rate (if the exporter maps the MBean meter to a gauge):

```promql
sum by (application, task_id, store) (
  kafka_streams_state_store_restore_rate
)
```

If the exporter emits a metric as a gauge or meter rate, do not apply `rate()`/`increase()` as you would to a counter. Always confirm metric type, units, and reset behavior before building dashboards.

## 13. Recommended Dashboards and Alerts

| Dashboard | Key Panels | Operational Question |
|---|---|---|
| Connect cluster | Worker availability, connector/task count, startup success/failure | Is the cluster stable and are tasks evenly distributed? |
| Connector/task | REST state, task state, trace/errors, restart count | Which tasks are `FAILED` or restarting continuously? |
| Source pipeline | Poll rate, write rate, poll/write latency, source offset progress | Is the source readable and is Kafka receiving data? |
| Sink pipeline | Read/send rate, sink lag, send latency, consumer group lag | Is the target keeping up with Kafka? |
| Error handling | Record errors/failures/skipped, DLQ requests/failures | Which records are skipped or sent to DLQ? |
| Streams application | State, active threads/tasks, process/poll/commit rate and latency | Is the topology processing evenly? |
| State store restore | `restore-rate`, `restore-latency-*`, task `record-rate/total`, callback offset gap, store readiness | How long are tasks restoring and how much state remains? |
| RocksDB/local disk | `bytes-read/written-rate`, memtable flush, compaction time, block-cache hit ratio, write-stall duration, open iterators | Are state stores I/O-bottlenecked or leaking open iterators? |
| Changelog topics | Bytes in/out, ISR, under-replicated partitions, consumer lag | Are brokers serving restoration reliably? |

Valuable alerts:

- Connector or task in `FAILED` state longer than allowed.
- Continuously rising task startup failures or restart loops.
- Source poll/write rate dropping to 0 unexpectedly while source data exists.
- Sink lag growing persistently, read rate exceeding send rate, or send latency climbing.
- Rising DLQ produce failures or skipped records.
- Streams application in `ERROR`, dead threads, or continuous rebalances.
- Restore duration exceeding SLO or active/standby restore offset gap failing to shrink.
- State stores unready beyond expected startup window.
- Changelog topics showing under-replicated partitions or broker disks nearing full.

Set thresholds based on baselines and state size. A newly started application restoring substantial state can be normal; alerts should evaluate restore duration, progress rate, and lag rather than firing merely on restore activity.

## 14. Investigating Failed Tasks or Data-Starved Pipelines

### Connect Task `RUNNING` with Zero Records

1. Check connector/task status via the REST API.
2. Identify whether it is a source or sink task and inspect poll/read/write/send rates.
3. For sources, check whether the source has data, source offsets advance, poll latency, and connector-specific metrics.
4. For sinks, check Kafka consumer group lag, topic/partition assignments, sink send latency, and downstream health.
5. Inspect task logs, error metrics, retries, and DLQ.
6. Check worker group rebalances, internal topics, and network/authentication.

`RUNNING` is only a process/task lifecycle state; it does not prove the pipeline has throughput or that records are not being skipped.

### Prolonged Kafka Streams Restore

1. Identify which task/store is restoring via JMX and `StateRestoreListener`.
2. Measure changelog volume to read, `restore-rate`, `restore-latency-*`, task `record-rate/total`, and callback offset gap.
3. Check changelog partition leaders, ISR, broker request latency, and network throughput.
4. Inspect local disk, RocksDB writes/compaction, CPU, and memory pressure.
5. Determine whether repeated rebalances or task migrations are restarting restoration from scratch.
6. Check whether standby replicas keep up and whether standby counts fit available resources.
7. Scale parallelism or standbys only after pinpointing the bottleneck; adding tasks can increase broker load and restore traffic.

### Interactive Query Returning `InvalidStateStoreException`

This error can occur when a store is not yet created, is restoring, a task just rebalanced, or the instance is shutting down. Check application state, task assignments, restore callbacks, and store readiness. APIs should return a transient error or perform bounded short retries; never block request threads indefinitely.

## 15. Common Causes of Slow Restoration

| Cause | Signs | Remediation |
|---|---|---|
| Changelog too large | Large `record-total` to restore, prolonged restore, and high offset gap | Evaluate state retention, compaction, and aggregate design |
| Slow broker/network | Low restore rate, high request/fetch latency | Check broker load, ISR, network, and partition leaders |
| Slow local disk | Changelog fetch normal while apply/restore is slow | Check disk latency, IOPS, filesystem, and RocksDB |
| RocksDB compaction/write stall | CPU/disk spikes, rising write stalls | Check RocksDB metrics, cache, and disk capacity |
| Repeated rebalances | Multiple restore starts, tasks bouncing across hosts | Find causes of instance restarts, heartbeats, GC pauses, or deployments |
| Unstable state store | Store opening/closing repeatedly or lock errors | Check local state directory, file permissions, and shutdown lifecycle |
| Standbys falling behind | High standby offset gap when active moves hosts | Evaluate changelog throughput, standby count, and resources |

Never delete state directories or changelog topics to "refresh" without understanding the consequences. Deleting local state forces full restoration; deleting changelog topics can make state unrecoverable. Use planned reset/rebuild procedures that preserve required data.

## 16. Practical Investigation Workflow

When a Kafka Streams instance restarts and state query APIs are not yet ready:

1. Confirm the process is alive and check current `KafkaStreams.State`.
2. Identify which tasks are assigned and which stores are restoring.
3. Record `onRestoreStart` offsets, batch progress, and `onRestoreEnd`.
4. Correlate `restore-rate`, `restore-latency-*`, task `record-rate/total`, and estimated offset gap against changelog partition end offsets.
5. Check broker throughput, ISR, disk, and network over the same time range.
6. Check local RocksDB/disk latency, `bytes-read/written-rate`, compaction, write stalls, and instance CPU.
7. Determine whether tasks are caught in repeated rebalances/restarts.
8. Expose query endpoint readiness only once mandatory stores are ready.
9. After restore finishes, verify process rate and query latency return to baseline.

For Kafka Connect, the workflow is similar: start from REST task status, then compare source/sink throughput, error metrics, worker logs, and internal topic health.

## 17. Connect and Streams Observability Checklist

- Track worker, connector, and task states separately; capture worker ID and failure trace.
- Collect Connect startup attempts/successes/failures and connector/task counts.
- Monitor source poll/write rates, batch times, source offset progress, and connector-specific metrics.
- Monitor sink read/send rates, lag, send latency, and consumer group lag.
- Collect record errors, failures, skipped records, and DLQ failures.
- Monitor Connect config/offset/status internal topics, replication, and ISR.
- Monitor Kafka Streams application/thread/task states and processing/poll/commit latencies.
- Name materialized stores stably and monitor state stores by task/store.
- Collect `restore-rate`, `restore-latency-*`, task `record-rate/total`, callback offset gap, and standby update progress.
- Monitor changelog topics, broker/network, local disk, and RocksDB over the same time window.
- Distinguish active tasks from standby replicas and understand standbys can be stale.
- Mark query readiness only after required stores are ready.
- Set alerts based on sustained duration and progress rates rather than single snapshots.
- Never delete internal topics, changelogs, or local state directories to fix errors without a rebuild/restore plan.

Observing Connect tasks requires combining REST status with worker/task JMX metrics, record throughput, lag, and error handling. Observing Kafka Streams state stores requires monitoring task lifecycles, restore callbacks, standby updates, changelog progress, and local store resources. By linking these signals to broker/network metrics, operations teams can distinguish tasks that are running without data, tasks failing due to plugins/downstream systems, and state stores restoring slowly after restarts or rebalances.

## References

- [Apache Kafka 4.4 Monitoring: Connect and Streams metrics](https://kafka.apache.org/44/operations/monitoring/)
- [Kafka Streams 4.4 StateRestoreListener API](https://kafka.apache.org/44/javadoc/org/apache/kafka/streams/processor/StateRestoreListener.html)
- [Kafka Streams 4.4 StandbyUpdateListener API](https://kafka.apache.org/44/javadoc/org/apache/kafka/streams/processor/StandbyUpdateListener.html)
- [Kafka Streams 4.4 Running Applications: State restore and standby updates](https://kafka.apache.org/44/streams/developer-guide/running-app/)
