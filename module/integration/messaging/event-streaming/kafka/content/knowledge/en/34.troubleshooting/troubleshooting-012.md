# Connect task failures or slow Streams state restoration

## Isolating connector failures and state restoration status

Both Kafka Connect and Kafka Streams can stop making progress even while brokers are healthy. Connect may display a `RUNNING` connector while a task has `FAILED`; Streams may connect to the cluster and join the group yet process no input because its state stores are restoring from changelog topics.

These two symptoms follow distinct diagnostic paths:

- **Connect task failure:** identify which connector or task failed, which worker runs it, the first exception, the failing record stage, and the last completed offset.
- **Slow Streams restoration:** identify which tasks/stores are restoring, remaining changelog lag, whether restore rate is progressing, whether local state survived or must rebuild from scratch, and whether tasks are waiting on warmup/probing rebalances.

Never restart repeatedly or delete internal topics immediately upon seeing abnormal state. Those actions can erase evidence, trigger extra rebalances, lose offsets, or force Streams to restore from the beginning.

## 1. Distinguishing symptoms before acting

### 1.1 Kafka Connect: connector and task are separate states

The connector coordinates task creation; tasks perform the actual work of reading sources or writing sinks. A connector can be `RUNNING` while one or more tasks are `FAILED`.

Common states:

| State | Meaning |
|---|---|
| `RUNNING` | Connector/task is running |
| `FAILED` | Connector/task failed; REST status typically contains error details |
| `UNASSIGNED` | Not yet assigned to a worker |
| `RESTARTING` | Currently restarting or scheduled to restart |
| `PAUSED` | Paused by administrative request |
| `STOPPED` | Connector stopped and tasks shut down; this state does not apply to tasks removed from status |

Connector and task states can differ briefly. Connect propagates status via `status.storage.topic`, so the REST API may reflect updates with a short delay. Re-read status after rebalances or restarts finish before concluding a worker is stuck.

Connect does not automatically restart a task in `FAILED` state. After identifying and fixing the root cause, an operator must restart the failed task or tasks via the REST API.

### 1.2 Kafka Streams: state restoration does not equal record processing

Stateful tasks use local state stores and changelog topics to recover state. When an instance receives a task:

1. Streams checks the local state store and checkpoint.
2. If local state is valid, it replays the changelog only from the latest checkpoint.
3. If local state does not exist, Streams may have to replay the changelog from the beginning up to the current offset.
4. Only when state reaches readiness can the task process normally.

An instance can join the group yet process zero input for tasks still restoring. Measure restore progress and lag instead of checking only whether the process or thread is alive.

### 1.3 Quick decision tree

```mermaid
flowchart TD
    A[Pipeline makes no progress] --> B{Kafka Connect or Streams?}
    B -->|Connect| C[GET connector status and task status]
    C --> D{Task FAILED?}
    D -->|Yes| E[Read error_trace, worker logs, connector config]
    D -->|No| F[Check RUNNING task with no progress]
    E --> G[Fix root cause then restart exact task]
    F --> H[Check source/sink, offsets, external system, rebalance]
    B -->|Streams| I[Check app state, StateRestoreListener, and restore metrics]
    I --> J{Restore advancing offset/records?}
    J -->|Yes, but slow| K[Measure changelog lag, disk, network, CPU, and warmup]
    J -->|No| L[Check changelog, broker errors, state.dir, and exceptions]
    K --> M[Optimize capacity or standby/warmup]
    L --> N[Fix root error, restore from changelog]
```

## 2. Diagnosing failed Kafka Connect tasks

### 2.1 Checking status via REST API

In distributed mode, the REST API is the fastest starting point:

```bash
# List connectors
curl -sS http://connect-1:8083/connectors

# Connector and all tasks status
curl -sS http://connect-1:8083/connectors/orders-sink/status

# Connector configuration
curl -sS http://connect-1:8083/connectors/orders-sink/config

# List tasks and task configs
curl -sS http://connect-1:8083/connectors/orders-sink/tasks

# Detailed status for a single task
curl -sS http://connect-1:8083/connectors/orders-sink/tasks/0/status

# Plugins recognized by this worker
curl -sS http://connect-1:8083/connector-plugins
```

Substitute host, port, and connector name for your environment. If REST enforces TLS or auth, supply securely managed credentials; never save passwords/tokens in shell history or evidence packs.

In the status response, focus on:

- `connector.state` and `tasks[].state`.
- `worker_id`: the worker owning the connector/task.
- `trace` or `error_trace`: exception and stack trace.
- Which task IDs failed and which are still running.
- When status was last updated and worker cluster rebalance state.

Do not inspect `connector.state` alone. A `RUNNING` connector with a `FAILED` task can still drop or stall pipeline data.

### 2.2 Locating which worker runs the failed task

Once you have `worker_id`:

1. Open logs on that exact worker.
2. Search by connector name, task ID, and timestamp from the REST response.
3. Find the first exception, not just the last exception after repeated retries.
4. Correlate timestamps with Kafka broker logs, external system logs, and Connect rebalance logs.

If the task hops across workers continuously, inspect worker restarts, networking, group rebalances, and plugin/config consistency across all workers.

### 2.3 Distinguishing FAILED from RUNNING with no progress

| Observation | What to inspect |
|---|---|
| Connector `RUNNING`, task `FAILED` | Task exception; read task `error_trace` |
| Connector and task `RUNNING`, source yields no records | Source system, query/filter, source offsets, polling interval |
| Connector and task `RUNNING`, sink does not write | Consumer lag, converter/SMT, sink API/database, retries, or quotas |
| Task `UNASSIGNED` for long time | Worker group, rebalances, internal topics, worker availability |
| Prolonged `RESTARTING` task | Restart loop, plugin loading, external dependency, or worker crashes |
| REST status lags behind action | Status topic propagation delay; re-read shortly afterward |
| REST restart returns HTTP 409 | Connect cluster is rebalancing; wait for rebalance to finish and re-check |

A `RUNNING` task proves only that the task has not crashed. Inspect record rates, offset progress, external side effects, and connector-specific metrics to confirm real work is happening.

## 3. Classifying causes of Connect task failures

### 3.1 Plugin not installed on all workers

Symptoms:

- `ClassNotFoundException`, `NoClassDefFoundError`, or `connector.class` not found.
- Connector creates fine on one worker yet tasks fail when assigned to another worker.
- `/connector-plugins` returns different lists across workers.
- Dependency/JAR errors or classloader conflicts.

Check:

1. Does `plugin.path` on every worker include the required plugin directory?
2. Does every worker have identical connector versions and dependency JARs?
3. Are there two versions of the same library colliding with incompatible binaries?
4. Is the plugin installed following proper plugin isolation layout?
5. Were workers restarted after plugin changes?

`plugin.path` is a worker config, not a connector config. All distributed workers must have compatible plugins; installing a plugin only on the worker receiving REST requests is insufficient.

Example configuration:

```properties
plugin.path=/opt/kafka/plugins,/opt/company/connectors
```

After deploying plugins:

- Sync artifacts and versions to every worker.
- Verify plugin lists on each worker.
- Perform a planned worker restart so the plugin scanner reloads.
- Re-run connector validation and task tests.

Never drop arbitrary JARs onto a running classpath or swap dependencies on a single worker in the cluster.

### 3.2 Wrong or missing connector configuration

Common mistakes:

- Wrong table, schema, database, bucket, or endpoint name.
- Wrong data type or config value.
- Missing resource access permissions.
- `tasks.max` higher than the parallelism the connector can spawn.
- Source query/filter returns no expected rows.
- Incorrect sink topic/table mapping.

`tasks.max` is only an upper bound. A connector may spawn fewer tasks based on partition, shard, table count, or the connector's own concurrency model.

Inspect config via REST, cross-check against docs for the exact connector version, and verify each setting resolved properly via config providers. Never print resolved secrets into logs for debugging.

### 3.3 Converters, schemas, and serialization

Symptoms:

- `SerializationException`, `DataException`, schema lookup failures.
- Task fails upon hitting a specific record.
- Only one topic/partition or event type errors.
- Sink fails to deserialize key/value or schema version.

Check:

- Effective `key.converter` and `value.converter`.
- Schema Registry URL, TLS, authentication, and compatibility policy.
- Schema ID/version of the failing record.
- Whether an SMT changed types or dropped a field required by the sink.
- Whether the topic mixes unexpected formats or schemas.
- Whether a specific record has an abnormal payload or headers.

Use topic, partition, and offset from the error context to reproduce with the failing record in an isolated environment. Never enable full payload logging in production if records hold sensitive data.

### 3.4 External system unavailable or throttled

For source connectors, check:

- Is the database/API/object storage reachable?
- Are credentials, certificates, and read permissions still valid?
- Query timeouts, cursors, snapshots, or source-side transactions.
- Rate limits, quotas, and connection pools.
- Whether source offsets are corrupted or point to expired positions.

For sink connectors, check:

- Is the target database/API accepting writes?
- Authentication, authorization, and TLS.
- Connection pools, transaction timeouts, batch sizes, and quotas.
- Schema/table mappings, unique constraints, and duplicate handling.
- Sink consumer lag and per-batch processing duration.

Distinguish transient failures (timeouts, throttling, service restarts) from permanent data/config failures (missing tables, bad schemas, denied permissions). Infinite retries cannot fix static config bugs.

### 3.5 Connect worker rebalances or internal topic errors

Distributed Connect stores cluster state inside Kafka:

- `config.storage.topic`: connector configurations.
- `offset.storage.topic`: source offsets.
- `status.storage.topic`: connector/task status.

These topics must be created/configured per Connect guidelines: config topic with 1 partition and compacted cleanup; offset/status topics compacted with replication factors matching cluster durability needs.

Check:

- Do workers share `group.id`, bootstrap/security configs, and internal topic names?
- Do internal topics exist with sufficient replication and active leaders?
- Was any topic config accidentally changed to `cleanup.policy=delete`?
- Do brokers report produce/fetch or ACL errors on internal topics?
- Are workers crash-looping or flapping network connections, causing continuous rebalances?

Never delete or recreate `config.storage.topic`, `offset.storage.topic`, or `status.storage.topic` to fix a failing task. Those hold Connect cluster metadata and offsets; deleting them loses connector configs or source connector progress.

### 3.6 Task failing on invalid records

If the same task consistently fails at the exact same topic/partition/offset, suspect a poison record or data conversion bug.

Workflow:

1. Record topic, partition, offset, and exception.
2. Pinpoint whether the error occurs in converter, SMT, or sink connector.
3. Reproduce using a redacted record in a test environment.
4. Fix the schema/SMT/sink mapping or decide how to handle invalid records.
5. Enable error tolerance/DLQ only if the business accepts isolating failing records off the main path.
6. Record the offset and verify how to replay records after fixing.

Never bump `tasks.max` or repeatedly restart tasks when a deterministic record always crashes the task.

## 4. Connect retries, error tolerance, and Dead Letter Queues

### 4.1 Fail-fast by default

Kafka Connect stops tasks by default upon hitting conversion or transformation errors. Key defaults in Kafka 4.2:

```properties
errors.retry.timeout=0
errors.retry.delay.max.ms=60000
errors.log.enable=false
errors.log.include.messages=false
errors.tolerance=none
```

`errors.retry.timeout=0` means the framework does not retry operations covered by the Connect error handling framework. Connectors may still implement their own external-system retry logic; read plugin docs for actual behavior.

### 4.2 Example retry and DLQ configuration

Example for a sink connector that needs to isolate bad records off the main path after assessing impact:

```properties
errors.retry.timeout=600000
errors.retry.delay.max.ms=30000
errors.log.enable=true
errors.log.include.messages=false
errors.deadletterqueue.topic.name=orders-sink-dlq
errors.deadletterqueue.context.headers.enable=true
errors.tolerance=all
```

Meaning:

- Retry up to 10 minutes for operations supported by the error framework.
- Backoff delay between retries increases up to the configured cap.
- Log error context into Connect logs.
- Send failed records with context headers to the DLQ.
- `errors.tolerance=all` skips bad records instead of failing the task.

### 4.3 DLQ does not fix every task failure

DLQs help for record-level failures in converters, SMTs, and sink processing within Connect error-reporter scope. They do not solve:

- Unreachable source databases/APIs before source records are produced.
- Missing or unloadable plugins.
- Misconfigured connectors.
- Workers losing connectivity to Kafka or internal topics.
- Tasks dying from OOM or fatal exceptions outside error-reporter scope.

Source connectors rely on plugin-specific retry/offset/error handling. Never assume source exceptions automatically land in a DLQ because the record may not exist in Kafka yet.

### 4.4 Risks of errors.tolerance=all

`errors.tolerance=all` keeps pipelines running while skipping failing records. Without DLQ monitoring, an application can silently lose subsets of data.

Before enabling:

- Assign a DLQ owner and establish a processing/replay runbook.
- Alert on DLQ rates and record counts.
- Ensure the DLQ topic has proper retention, RF, and ACLs.
- Clarify which records are acceptable to skip.
- Verify whether downstream tolerates out-of-order effects when bad records are routed away.

`errors.log.include.messages=true` can print keys/values/headers into logs. Enable it only in isolated environments or after reviewing sensitive data and log access controls.

## 5. Safely restarting Connect tasks

### 5.1 Fix the root cause first

Before restarting:

1. Save status and `error_trace`.
2. Identify worker and task ID.
3. Fix the plugin, config, credentials, network, schema, or poison record.
4. Confirm dependencies are healthy.
5. Verify the Connect cluster is not currently rebalancing.

### 5.2 Restart with narrow scope

Restart a single task:

```bash
curl -X POST \
  http://connect-1:8083/connectors/orders-sink/tasks/0/restart
```

Restart the connector and only `FAILED` tasks:

```bash
curl -X POST \
  'http://connect-1:8083/connectors/orders-sink/restart?includeTasks=true&onlyFailed=true'
```

Verify exact endpoint paths and query parameters against your Connect version. If REST returns HTTP 409 during a rebalance, wait for rebalancing to finish, re-read status, then retry.

### 5.3 Post-restart verification

- Connector and tasks transition to `RUNNING`.
- Worker ID remains stable without rapid hopping.
- Source offsets or sink consumer progress advance.
- Record throughput rises and external side effects are observed.
- DLQ/error rates stay normal.
- No unexpected duplicates or missing records beyond connector semantics.

Never restart the entire worker cluster just to fix one failed task if workers and internal topics are healthy.

## 6. Diagnosing slow Kafka Streams state restoration

### 6.1 How are state stores restored?

Kafka Streams maintains local state on each instance and writes changelog topics so state can be rebuilt. When a task starts or moves to another instance:

- If the local state store and checkpoint remain valid, Streams replays the changelog from the checkpoint onward.
- If local state does not exist, Streams may replay from the start of the changelog up to the latest offset.
- With standby replicas, an instance may host a task whose local state is already caught up close to the active task.
- When moving a task to a new instance, a warmup replica can restore in the background before being promoted to active.

Thus, losing local state directories, using ephemeral filesystems, or continuously replacing pods forces massive changelog replays after every restart.

### 6.2 Distinguishing progressing restoration from stalled restoration

Capture for each state store/task:

- Changelog topic-partition.
- Starting offset and ending offset when restoration begins.
- Most recent batch end offset.
- Total records restored.
- Restore rate and restore latency.
- Remaining changelog lag.
- Disk I/O, network throughput, CPU, and GC.

If batch end offset keeps climbing and lag drops, restoration is progressing even if slow. If offsets stay frozen for a long time, check broker errors, fetches, disks, exceptions, or repeated task migrations.

### 6.3 Tracking progress with StateRestoreListener

`StateRestoreListener` provides callbacks when restoration begins, after each batch, and on completion. Example:

```java
streams.setGlobalStateRestoreListener(new StateRestoreListener() {
    @Override
    public void onRestoreStart(
            TopicPartition topicPartition,
            String storeName,
            long startingOffset,
            long endingOffset) {
        log.info(
            "Restore start store={} partition={} start={} end={}",
            storeName, topicPartition, startingOffset, endingOffset);
    }

    @Override
    public void onBatchRestored(
            TopicPartition topicPartition,
            String storeName,
            long batchEndOffset,
            long numRestored) {
        // Export counters/offset progress; avoid expensive work per batch.
    }

    @Override
    public void onRestoreEnd(
            TopicPartition topicPartition,
            String storeName,
            long totalRestored) {
        log.info(
            "Restore complete store={} partition={} total={}",
            storeName, topicPartition, totalRestored);
    }

    @Override
    public void onRestoreSuspended(
            TopicPartition topicPartition,
            String storeName,
            long totalRestored) {
        log.info("Restore suspended store={} partition={} total={}",
                 storeName, topicPartition, totalRestored);
    }
});
```

This is an abbreviated example; add imports and metrics exporters for your application. Never log once per record or perform synchronous I/O inside callbacks, as instrumentation itself can slow restoration.

You can also register `KafkaStreams.StateListener` to observe state transitions such as `REBALANCING`, `RUNNING`, and `ERROR`. Do not assume `KafkaStreams` exposes a dedicated `RESTORING` state enum; use `StateRestoreListener` to observe state store restoration progress.

`StateRestoreListener` tracks only active tasks restoring state; it does not track standby/warmup tasks continuously updating state. To measure standby or warmup progress, register `StandbyUpdateListener` and observe `onUpdateStart`, `onBatchLoaded`, and `onUpdateSuspended`. This distinguishes a task that has caught up and awaits promotion from one making no progress.

Example tracking standby updates:

```java
streams.setStandbyUpdateListener(new StandbyUpdateListener() {
    @Override
    public void onUpdateStart(
            TopicPartition topicPartition,
            String storeName,
            long startingOffset) {
        log.info("Standby update start store={} partition={} offset={}",
                 storeName, topicPartition, startingOffset);
    }

    @Override
    public void onBatchLoaded(
            TopicPartition topicPartition,
            String storeName,
            TaskId taskId,
            long batchEndOffset,
            long batchSize,
            long currentEndOffset) {
        // Record batch progress and remaining changelog lag.
    }

    @Override
    public void onUpdateSuspended(
            TopicPartition topicPartition,
            String storeName,
            long storeOffset,
            long currentEndOffset,
            StandbyUpdateListener.SuspendReason reason) {
        log.info("Standby update suspended store={} reason={}",
                 storeName, reason);
    }
});
```

Listeners are shared across Streams client threads; implementations must be thread-safe. Batch callbacks must stay lightweight without external service calls or excessive logging.

Register `StateRestoreListener`, `StandbyUpdateListener`, and `StateListener` before calling `streams.start()`. `KafkaStreams` does not permit changing listeners after the instance has started.

### 6.4 Streams metrics to observe

Kafka Streams exposes metrics at multiple levels: client, thread, task, processor node, and state store. Useful restoration metrics in Kafka 4.2 include:

| Metric | Level | Meaning |
|---|---|---|
| `record-rate` / `record-total` | Task | Rate/total of restored records |
| `restore-rate` | State store | Store restore operation rate |
| `restore-latency-avg` / `restore-latency-max` | State store | Store restore operation latency |
| `process-rate` / `process-total` | Task | Record processing progress once task is active |
| `commit-latency-avg` / `commit-latency-max` | Thread | Commit duration |
| `poll-latency-avg` / `poll-latency-max` | Thread | Consumer poll duration |
| `record-e2e-latency-avg` / `max` | Processor node | End-to-end record latency |

Detailed state-store metrics often require `metrics.recording.level=DEBUG`; the default `INFO` level omits certain debug metrics. Enable `DEBUG` selectively and monitor overhead.

Example:

```properties
metrics.recording.level=DEBUG
```

Do not look solely at `process-rate`: tasks still restoring may not process input yet. Combine restore rate, batch offsets, changelog lag, task state, and broker metrics.

## 7. Common causes of slow Streams restoration

### 7.1 Local state store lost on every restart

Symptoms:

- Every pod/VM restart experiences nearly identical long restore durations.
- Restore start offset repeatedly resets to the beginning of the changelog.
- Local directory vanishes after container replacement.
- `state.dir` points to a temp directory or unmounted volume.

Check:

- Effective `state.dir` value.
- Disk mounts and ownership/permissions.
- Whether pods use ephemeral filesystems.
- Whether multiple instances share one state directory.
- Whether deployment startup/cleanup scripts wipe the state directory.

Kafka 4.2 derives default `state.dir` from `java.io.tmpdir`. That path is not guaranteed to survive container replacement. Every Streams instance sharing a host filesystem must have its own dedicated path.

Example config:

```properties
state.dir=/var/lib/kafka-streams/instance-01
```

In multi-replica setups, allocate a separate directory/volume per instance. Local state is a rebuildable cache backed by changelogs, yet preserving valid local state avoids replaying entire changelogs on every restart.

### 7.2 Oversized changelogs or excessive lag

Causes:

- State stores hold high key cardinality or large window histories.
- Changelogs contain huge record volumes due to retention/compaction policies.
- Fresh instances lack local checkpoints.
- Standbys cannot keep up with active tasks.
- Restore speed is lower than the rate new records keep arriving in the changelog.

Measure:

- Changelog log end offset and restore batch end offset.
- Lag per changelog partition.
- Restore records/second and bytes/second.
- Ratio of restore rate to changelog arrival rate.
- State store size on disk.

If restore capacity cannot exceed new changelog arrival rate, the task may never catch up. Calculate catch-up time using lag and net drain rate, not just total changelog size.

### 7.3 Broker, network, or disk bottlenecks

Check:

- Do changelog partitions have healthy leaders/ISRs?
- Broker disk read latency and request queues.
- Network between Streams instances and brokers.
- Fetch request latency, bytes consumed, and throttling/quotas.
- Local disk throughput, IOPS, and free filesystem space.
- CPU, GC pauses, heap pressure, and RocksDB compaction.

Slow restoration can be a broker or storage issue rather than a Streams threading issue. Adding `num.stream.threads` when disks are saturated usually fails to help.

### 7.4 Repeated rebalances or task migrations

If instances restart repeatedly, scale up/down, or lose heartbeats, tasks can migrate away before finishing restoration. New instances restart warmup from behind, compounding network/disk load and delaying readiness.

Check:

- `KafkaStreams` state transitions.
- Consumer group rebalance counts and durations.
- Pod restarts/OOMKilled events and deployment rollouts.
- Continuous task assignment churn.
- `application.id`, instance count, and `num.stream.threads`.
- Network disconnects to the group coordinator.

Stabilize instance counts and fix restart/rebalance causes before tuning restore settings.

### 7.5 Warmup replica finished restoring yet awaits promotion

In warmup mechanics, a task restores in the background on a target instance while the active task still runs on the old instance. Once warmup catches up closely enough, Streams needs a probing rebalance to check and promote the task.

Thus, you may observe:

- Restore rate drops near zero because warmup caught up.
- Task is not active on the target instance yet.
- Waiting for the next probing rebalance.

Inspect `acceptable.recovery.lag`, `max.warmup.replicas`, and `probing.rebalance.interval.ms` if using the Classic Streams assignment protocol. Kafka 4.2 defaults `probing.rebalance.interval.ms` to 10 minutes; actual behavior depends on config and protocol.

### 7.6 Changelog topic or internal resource errors

Symptoms:

- Restore consumers receive authorization, unknown topic/partition, or fetch errors.
- Changelog topics lack partitions, lack leaders, or violate ISR policy.
- Internal topics were deleted, switched cleanup policy, or had partition counts altered unexpectedly.
- Incompatible state store schemas/serdes changes.

Check:

1. Changelog topics matching the exact `application.id` and store.
2. Partition count, leader, replicas, and ISR.
3. `cleanup.policy` and retention/compaction settings.
4. ACLs for the Streams application principal.
5. Broker logs and restore consumer errors.
6. Topology/state store changes across app versions.

Never delete changelog/repartition topics or alter partition counts to "reset" restoration. They contain the data needed to reconstruct state.

### 7.7 Wrong application.id or incompatible topology changes

`application.id` defines the Streams consumer group and internal topic names. Changing the ID creates a new logical application that will not automatically reuse state stores/changelogs from the old ID.

If changing it:

- Document the exact reason for changing the ID.
- Define the input offset reset policy.
- Identify old/new internal topics and migration steps.
- Verify whether state can rebuild from input topics within retention.
- Never change the ID as a quick fix for slow restoration without a replay plan.

Renaming stores, changing topology, serdes, or repartitions can break state/changelog compatibility. Consult your Kafka Streams version's upgrade/migration guide and test against copied data.

## 8. Optimizing Kafka Streams state restoration

### 8.1 Keep local state persistent

- Place `state.dir` on persistent local disks or volumes suited for the deployment.
- Give every instance a unique path on shared filesystems.
- Do not delete state directories during routine application restarts.
- Monitor disk capacity, IOPS, latency, and RocksDB compaction.
- Wipe local state of a stopped instance only after verifying changelogs retain enough data to rebuild.

Local state is not an independent backup; changelogs remain the source of truth for recovery. Keeping local state shortens recovery yet does not replace Kafka replication/backups.

### 8.2 Use standby replicas

`num.standby.replicas` maintains shadow copies of local state stores on other instances, kept updated from changelogs. When an active task fails, Streams prefers an instance holding warm standby state to cut restoration time.

In Kafka 4.2, the default is `0`. Example:

```properties
num.standby.replicas=1
```

With one standby per task, you need enough instances to spread active and standby tasks; Kafka docs recommend at least `n + 1` Streams instances when configuring `n` standbys. Standbys increase storage, network, and broker traffic; measure cost before enabling broadly.

### 8.3 Warmup replicas and probing rebalances

With the Classic Streams rebalance protocol, relevant settings include:

| Config | Effect |
|---|---|
| `acceptable.recovery.lag` | Max lag for an instance to count as caught up for active assignment |
| `max.warmup.replicas` | Max extra warmup tasks permitted concurrently |
| `probing.rebalance.interval.ms` | Max wait before a rebalance checks whether warmup tasks caught up |

In Kafka 4.2:

- `acceptable.recovery.lag` defaults to 10,000 offsets.
- `max.warmup.replicas` defaults to 2.
- `probing.rebalance.interval.ms` defaults to 600,000 ms (10 minutes), with a minimum of one minute.

These are defaults, not universal targets. Choose `acceptable.recovery.lag` based on real workload throughput; smaller lag does not mean zero remaining work, as the task still replays remaining changelog entries once assigned.

Raising `max.warmup.replicas` allows more concurrent warmups at the cost of higher broker traffic, disk, and network usage. Lowering the probing interval promotes caught-up tasks sooner at the cost of more frequent rebalances.

### 8.4 Notes on the Streams Rebalance Protocol

Kafka 4.2 offers an optional Streams rebalance protocol via `group.protocol=streams`. When enabled, standby count is configured at the group level via `streams.num.standby.replicas`; Classic settings like `acceptable.recovery.lag`, `max.warmup.replicas`, and `probing.rebalance.interval.ms` are ignored. `task.assignor.class` also no longer governs assignment; the new protocol uses `group.streams.assignors` and `streams.assignor.name`.

With the Streams protocol, inspect/set group-level configs like `streams.num.standby.replicas` via `kafka-configs.sh` per your version's docs:

```bash
kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --alter --entity-type groups --entity-name order-streams \
  --add-config streams.num.standby.replicas=1
```

Do not edit client properties and expect them to take effect if the active protocol requires group-level configuration.

### 8.5 Tuning restore capacity by bottleneck

If restore rate is low:

- Broker/network bottleneck: check replica placement, broker read latency, network throughput, and quotas.
- Disk bottleneck: check local disk, IOPS, filesystem, page cache, and RocksDB compaction.
- CPU/GC bottleneck: profile deserialization, state updates, compression, and heap pressure.
- Too many warmups: cap concurrent warmup replicas to fit broker capacity.
- Huge changelogs: review state retention, window retention, key cardinality, and topology.
- Rebalance loops: stabilize instances, deployments, and coordinator connectivity.

Never raise all parameters simultaneously. Change one group of settings, run the same workload, and compare restore rate, lag, task availability, and resource usage.

## 9. Exception handlers in Kafka Streams

Not every stopped task is caused by slow state restoration. Streams separates exception classes:

| Error layer | Where it happens | What to check |
|---|---|---|
| Deserialization | Reading key/value from source topic | Deserialization exception handler, schemas/serdes |
| Processing | Processor/DSL record handling logic | Processing exception handler and app logs |
| Production | Writing output/changelog/repartition | Production exception handler, brokers/ACLs/quotas |
| State restore | Reading changelog and updating store | `StateRestoreListener`, restore consumer, and changelog |
| Uncaught thread exception | Stream thread hits unhandled error | Streams uncaught exception handler and thread state |

Never use `CONTINUE` to mask data errors without knowing which records are dropped. If skipping bad records is intended, pair it with a DLQ/audit or corrective workflow; otherwise, state stores diverge from input history.

## 10. Quick diagnostic table

| Symptom | Likely cause | Evidence to inspect | Resolution |
|---|---|---|---|
| Connect connector `RUNNING`, one task `FAILED` | Task exception | REST task status, `error_trace` | Fix root error then restart task |
| Connect task fails when moving workers | Mismatched plugins/JARs | `/connector-plugins`, `plugin.path`, worker logs | Sync plugins and restart workers cleanly |
| Connect fails at same offset | Poison record/schema/SMT | Topic-partition-offset, converter/SMT logs | Fix mapping or handle record per DLQ policy |
| Connect task `RUNNING` yet writes no sink data | Slow sink/downstream or empty consumer | Lag, sink metrics, DB/API latency | Recover downstream or fix topic/offset/config |
| Connect REST restart returns 409 | Connect rebalance in progress | Worker logs, group rebalance | Wait for stability then re-check status |
| Streams restoration always restarts from zero | Lost `state.dir` or missing checkpoints | Restore start offset, filesystem/pod volumes | Persist local state and stabilize instances |
| Streams restore rate is low | Broker/network/disk/CPU bottleneck | `restore-rate`, disk I/O, fetch latency | Fix measured bottleneck |
| Streams restore progresses yet task stays inactive | Warmup/probing awaiting promotion | Warmup lag, probing interval, assignment | Check recovery lag and probing schedule |
| Streams restore offsets freeze | Changelog fetch/auth/topic failure | Restore consumer logs, topic leader/ISR, ACLs | Restore changelog access and broker path |
| Streams repeatedly restarts restoration | Rebalance/restart loop | State transitions, pod restarts, task assignment | Stabilize deployment and group membership |
| Streams task hits `ERROR` right after restore | Processing/production exception | Thread exception, handler logs | Fix processing/produce bug; never wipe state blindly |
| Streams state rebuilds after app ID change | New internal topic/group identity | `application.id`, changelog topic names | Revert ID or execute planned migration |

## 11. Runbook for Connect task FAILED

### Step 1 — Preserve evidence

- Capture connector status, task status, and redacted config.
- Record task ID, worker ID, error trace, and timestamp.
- Record last source offset or sink topic/partition/offset.
- Collect worker logs and external system logs for the same timeframe.

### Step 2 — Isolate cause

- Plugin/classloader.
- Connector config/`tasks.max`.
- Converter/schema/SMT/poison record.
- Source or sink external system.
- Connect internal topics, ACLs, and rebalances.
- Worker OOM/restarts/network.

### Step 3 — Fix root cause

- Sync plugins/configs across all workers.
- Fix credentials, schemas, endpoints, or permissions.
- Restore external systems.
- Decide retry/DLQ handling for bad records.
- Restore internal topics/ACLs if impacted.

### Step 4 — Selective restart

- Restart only the failing task or `FAILED` tasks of the connector.
- If REST returns 409, wait for rebalancing to complete.
- Never restart all workers without cause.

### Step 5 — Verify

- Task returns to `RUNNING` without a restart loop.
- Offsets/record rates resume climbing.
- Sink/source side effects are accurate.
- DLQ/error rates stay within bounds.
- No data skipped outside approved policies.

## 12. Runbook for slow Streams restoration

### Step 1 — Identify restoring tasks/stores

- Record application ID, instance ID, thread ID, and task ID.
- Capture `StateRestoreListener` start/batch/end events.
- Identify changelog topic-partitions and offset ranges.
- Inspect restore rate, restore latency, and remaining lag.

### Step 2 — Determine whether restoration is progressing

- Batch end offset rising: restoration is progressing.
- Restore rate > 0 yet lag fails to shrink: arrival rate may equal or exceed restore capacity.
- Restore rate = 0 and offsets frozen: check fetches, ACLs, leaders, exceptions, and task migrations.
- Restore finished yet task inactive: check warmup promotion/probing rebalances.

### Step 3 — Check local state and resources

- Verify `state.dir` path is valid, persistent, and unique.
- Confirm local state/checkpoints are not wiped on pod restarts.
- Verify disk free space, IOPS, and latency meet targets.
- Check whether brokers/network are throttling or overloaded.
- Check for CPU/GC/RocksDB bottlenecks.

### Step 4 — Check assignment and standbys

- Are rebalances occurring continuously?
- Are standby tasks configured with enough instances to host them?
- Do `acceptable.recovery.lag`, warmup replicas, and probing interval match the active protocol?
- If using Streams protocol, are group-level configs set properly?

### Step 5 — Recover and verify

- Fix broker/changelog/ACL/network or storage bottlenecks.
- Stabilize deployments and avoid continuous restarts.
- Wait for restore lag to drop within threshold and tasks to enter `RUNNING`.
- Verify outputs, state stores, and business invariants.
- Record actual restoration time and update capacity targets.

Never delete changelog topics or reset all application offsets merely to force tasks to run again. If local state must be wiped, stop the instance, confirm changelogs hold enough data to rebuild, and follow a tested state-rebuild runbook.

## 13. Actions to avoid

| Action | Risk |
|---|---|
| Repeatedly restarting tasks without reading `error_trace` | Triggers restart loops and loses root error evidence |
| Setting `errors.tolerance=all` so every task continues | Can silently drop records |
| Enabling full payload logging in production | Exposes sensitive data |
| Deleting Connect internal topics | Loses connector configs, source offsets, or status |
| Deleting Streams changelog topics | Destroys the source required to rebuild state |
| Changing `application.id` to dodge restore errors | Spawns new group/internal topics and may replay inputs |
| Deleting `state.dir` while the instance runs | Corrupts state or causes repeated restores |
| Sharing `state.dir` across multiple instances | Corrupts local state via contention |
| Raising `num.stream.threads` when disk/network is saturated | Increases resource contention without improving restore throughput |
| Lowering `acceptable.recovery.lag` or probing interval unmeasured | Increases rebalances or unexpectedly shifts task availability |
| Scaling warmup/standby replicas indefinitely | Inflates broker traffic, disk, and cluster state |
| Manually resetting offsets/internal topics | Risks replaying wrong ranges or losing state |

## 14. Production checklist

**Kafka Connect**

- [ ] REST endpoints and logs accessible for every worker.
- [ ] Connector state and individual task states monitored separately.
- [ ] Logs include connector name, task ID, worker ID, and error trace.
- [ ] Plugin and dependency versions consistent across all workers.
- [ ] `plugin.path` accurate and verified after deployments.
- [ ] Connect config/offset/status topics configured with compaction, partitions, and proper RF.
- [ ] Retry/DLQ policies defined per error category with assigned DLQ owner.
- [ ] Sensitive payload logging disabled unless necessary.
- [ ] Alerts configured for `FAILED` tasks, restart loops, stalled offsets, and DLQ growth.

**Kafka Streams**

- [ ] `application.id` stable and managed as a stateful application identity.
- [ ] `state.dir` unique with appropriate disk capacity and persistence.
- [ ] Changelog/repartition topics have healthy leaders, ISR, ACLs, and cleanup policies.
- [ ] `StateRestoreListener` or metrics track restoration progress.
- [ ] Task/store restore rates and latencies captured during investigations.
- [ ] Rebalances, pod restarts, OOMs, and task migrations monitored.
- [ ] Standby replicas sized against RTO and storage/network budgets.
- [ ] Warmup/probing/recovery lag aligned with active protocol and version.
- [ ] Internal topics/state stores never deleted without a rebuild plan.
- [ ] State restoration and business invariants tested after failover.

## Conclusion

Troubleshooting Connect task failures starts from the REST status of the connector and individual tasks, then traces worker IDs, error traces, plugins/configs, converters/SMTs, and external systems. Fix root causes before scoping restarts. Retries and DLQs must align with data policies; `errors.tolerance=all` can drop records and never fixes broken plugins, workers, or source systems.

Slow Streams restoration must be measured per state store and changelog partition. Separate progressing restores from stalled restores by checking local `state.dir`, disk/network/brokers, changelog health, and task rebalances. Standby and warmup replicas shorten failover windows at higher resource cost and use distinct configs depending on the active Streams rebalance protocol.

Conclude incident resolution only when Connect tasks advance again, Streams tasks actively process, offsets/lag shrink, outputs are accurate, and business state is verified. Never delete internal topics or reset offsets to mask symptoms.

## References

- Apache Kafka 4.2 — Kafka Connect User Guide: https://kafka.apache.org/42/kafka-connect/user-guide/
- Apache Kafka 4.2 — Kafka Connect Administration: https://kafka.apache.org/42/kafka-connect/administration/
- Apache Kafka 4.2 — Kafka Connect Configs: https://kafka.apache.org/42/configuration/kafka-connect-configs/
- Apache Kafka 4.2 — Kafka Streams Running Applications: https://kafka.apache.org/42/streams/developer-guide/running-app/
- Apache Kafka 4.2 — Kafka Streams Configs: https://kafka.apache.org/42/configuration/kafka-streams-configs/
- Apache Kafka 4.2 — Streams Rebalance Protocol: https://kafka.apache.org/42/streams/developer-guide/streams-rebalance-protocol/
- Apache Kafka 4.2 — Monitoring: https://kafka.apache.org/42/operations/monitoring/
