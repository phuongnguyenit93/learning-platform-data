# Resetting a Streams Application and Consequences for Data and State

Resetting a Kafka Streams application can cause input data to be re-read, state stores to be rebuilt, and outputs to be written again. Therefore, a reset is an operation that modifies processing state across multiple places: Kafka input topics, consumer offsets, internal topics, local state directories, and downstream systems.

There is no single command that wipes every trace of an application. Kafka Streams provides tools to reset offsets and internal topics; local state on each machine must be handled separately; output topics and external side effects require their own plans.

This lesson distinguishes between a normal restart, clearing local state, a full application reset, and changing the application ID. It then guides you through choosing the right tool by rebalance protocol, evaluating data consequences, and performing controlled resets.

## 1. What Does Resetting Kafka Streams Actually Mean?

A Kafka Streams application is identified by its `application.id`. This value serves as the consumer group ID, the prefix for internal topics, and the subdirectory inside the state directory. All instances of the same logical application must share the same `application.id`.

A stateful application typically uses the following resources:

- **Input topics:** hold input events read by the topology.
- **Output topics:** hold results emitted by the topology.
- **Intermediate topics:** user-managed topics serving as intermediate hops between pipeline stages, if any.
- **Internal topics:** changelog topics storing state store updates and repartition topics used to redistribute data.
- **Committed offsets:** confirmed processing positions for input partitions.
- **Local state directory:** state stores on each instance's disk, typically using RocksDB or another store implementation.
- **External systems:** databases, HTTP APIs, object storage, or other services that processors may invoke.

~~~mermaid
flowchart TB
    A["Input topics"] --> B["Kafka Streams application"]
    B --> C["Local state stores"]
    C <--> D["Changelog topics"]
    B --> E["Repartition topics"]
    E --> B
    B --> F["Output topics"]
    F --> G["Downstream applications"]
    B --> H["External side effects"]
    I["Committed input offsets"] --> B
~~~

A reset can affect several resources in the diagram, yet it does not automatically wipe all of them. Before running any command, determine precisely whether you intend to change offsets, state stores, internal topics, or outputs as well.

## 2. Distinguishing Restart, Local Cleanup, and Full Reset

The following operations have distinct consequences.

| Operation | Input Offsets | Internal Topics | Local State | Output Topics |
|---|---|---|---|---|
| Normal process restart | Preserved | Preserved | Retained and reused | Preserved |
| `KafkaStreams.cleanUp()` | Not reset | Preserved | Deletes application local state | Preserved |
| Classic Application Reset Tool | Resets input offsets per option and deletes internal topics | Deleted | Not automatically deleted | Not deleted |
| Streams Groups CLI | Resets input offsets; can delete internal topics when specified | Optional | Not automatically deleted | Not deleted |
| Changing `application.id` | Creates new group/resource namespace | Old topics remain; new app creates its own topics | Uses separate state directory | Preserved |
| Manual output topic deletion | Unchanged | Unchanged | Unchanged | Selected topic deleted |

### 2.1. Normal Restart

When a process stops and restarts with the same `application.id`:

- Kafka Streams reads existing committed offsets.
- Internal changelog and repartition topics remain intact.
- Local state stores can be reused.
- If local state is missing or tasks move to another host, state can be restored from changelogs.
- Output continues writing along the processing flow.

Restarting is not resetting. It is a routine operational action when deploying patches or bouncing processes.

### 2.2. Deleting Only Local State

`KafkaStreams.cleanUp()` deletes the application's local state stores inside the state directory. It does not reset committed input offsets and does not delete changelog topics on brokers.

When the application runs again, state stores can be restored from changelogs. Consequently, deleting local state usually increases startup and state restoration time, yet does not mean input topics are re-read from the beginning.

### 2.3. Resetting Full Processing State

A full reset usually requires coordinating multiple steps:

1. Stop all application instances.
2. Reset input offsets to the desired position.
3. Delete internal topics holding state/repartition data as planned.
4. Delete local state directories across all hosts or volumes that ran instances.
5. Decide how to handle output topics and downstream consumers.
6. Restart the application and monitor the rebuild process.

Missing local state can leave the application using stale local data. Deleting internal topics while leaving input offsets at current positions will rebuild state stores only from new events arriving after that position, leading to incomplete state.

## 3. Which Resources Does `application.id` Tie Together?

Example:

~~~properties
application.id=orders-enrichment-v1
bootstrap.servers=kafka-1:9092,kafka-2:9092
state.dir=/var/lib/kafka-streams
~~~

With this configuration, `application.id` serves as:

- The consumer group ID coordinating processing.
- The prefix for default client IDs.
- The prefix for internal topic names.
- The subdirectory name under `state.dir`.

Resources are isolated by `application.id`. Changing the ID to `orders-enrichment-v2` causes Kafka Streams to treat it as a separate logical application.

Doing so does not delete old resources. Internal topics prefixed with `orders-enrichment-v1` can remain on brokers, old output topics remain, and old state directories may linger on disk.

Upon changing `application.id`, the new application has no committed offsets yet. Kafka Streams defaults to `auto.offset.reset=earliest` for its internal consumer. If input data remains, the new application may read from the earliest available offset and re-emit outputs. This is a common cause of duplicate outputs after an ID change.

Only change `application.id` when you intentionally want a separate logical application or need state/topology isolation under a clear migration plan. Do not use an ID change as a casual reset command.

## 4. Consequences for Input Topics and Offsets

Input topics hold the event history Streams applications use to compute results and build state.

### 4.1. Resetting to Earliest

Resetting offsets to `earliest` makes the application re-read from the earliest remaining offset of each partition.

The earliest available offset is not necessarily `0`. If retention has purged older segments, or compaction has removed older key versions, historical data may no longer be complete.

Example:

| Partition | First Ever Offset | Current Earliest | Latest |
|---|---:|---:|---:|
| 0 | 0 | 120 | 950 |
| 1 | 0 | 85 | 1,120 |
| 2 | 0 | 210 | 870 |

Resetting to earliest starts from 120, 85, and 210 respectively. State requiring events prior to these offsets cannot be rebuilt without another archive.

### 4.2. Resetting to Latest

Resetting to `latest` skips existing backlogs and starts consuming only new records written after the reset.

This is useful when intentionally ignoring history and processing only new events, though it can omit data needed for aggregates or state tables. If state stores are recreated empty while input offsets point to the end of the topic, state reflects only post-reset events.

### 4.3. Resetting to a Specific Timestamp or Offset

Starting positions can be chosen using:

- Earliest available offset.
- Latest offset.
- An explicit offset.
- An explicit timestamp.
- A duration relative to now.
- Shifting current offsets forward or backward.
- A CSV file mapping offsets per partition.

Select only one offset strategy per reset execution. Before applying, inspect each partition to verify no partition starts too late or too early for business requirements.

### 4.4. Retention and Compaction Bound Replayability

Resetting offsets does not recover data already deleted by Kafka.

On time/size-retained topics, older events may already be purged. On compacted topics, older versions of a key may have been removed; remaining data typically reflects the latest state per key rather than full change history.

To reconstruct exact historical results, verify input topics retain adequate data or have another snapshot/backup source.

## 5. Consequences for Internal Topics and State Stores

Kafka Streams can create internal topics such as:

- Changelog topics: store state store changes.
- Repartition topics: redistribute records by keys needed for grouping/joining.
- Other internal resources depending on topology and runtime version.

### 5.1. Deleting Changelog Topics

Changelog topics are the source for restoring local state stores. Deleting a changelog removes broker-side backup state.

If input offsets are reset to a suitable position and sufficient input history remains, Kafka Streams can rebuild state by reprocessing events. If offsets are not reset, new state may reflect only events arriving after the current position.

### 5.2. Deleting Repartition Topics

Repartition topics hold intermediate data created by the topology. After deletion, Streams must recreate them and reprocess the pipeline per topology. Never delete these topics while the application is running.

If intermediate topics are user-managed or read by external consumers, handle them separately and confirm impact before deleting.

### 5.3. Internal Topics Are Not Output Topics

Internal topics serve Streams runtime and state. Output topics are data contracts consumed by downstream applications.

Never delete output topics merely to reset internal state. Outputs may serve as business history, audit logs, or sources for multiple other consumers.

## 6. Consequences for Outputs and Downstream Systems

This is the easiest area to overlook during a reset.

The Application Reset Tool does not delete output topics. Resetting input offsets to earliest can cause the application to re-emit outputs that were already written previously.

Example:

| Run | Input | Output |
|---|---|---|
| Initial run | `OrderCreated` at offset 10 | `OrderEnriched` written |
| Reset | Input offset moved to earliest | Old output still exists |
| Rerun | `OrderCreated` re-read | New `OrderEnriched` written again |

Downstream consumers may have read the old output once and then receive replayed outputs afterward. Kafka transactions under exactly-once do not automatically eliminate duplicates created by an intentional replay at a later time.

### 6.1. Three Output Strategies

| Strategy | When Appropriate | Required Actions |
|---|---|---|
| Keep output topic and accept replay | Output is an event log; downstream is idempotent | Keep event IDs stable and deduplicate |
| Create new versioned output topic | Need to rebuild results without mixing with old history | Write to `v2` topic, validate results, then cut over downstream |
| Delete and recreate output topic | Lab environment or approved migration plan | Coordinate/stop downstream; verify retention/ACLs and consumer offsets |

Never delete output topics without inventorying all downstream consumers. Deleting topics can erase historical data, break stored offsets, and disrupt other applications.

### 6.2. Downstream Offsets Do Not Reset Automatically

Resetting a Streams application does not reset consumer groups of downstream applications.

If downstream already read output up to offset 500, upstream replaying and appending records from offset 501 onward will cause downstream to keep consuming them. If the goal is rebuilding all downstream state, plan separate resets for downstream consumer groups and output datasets.

## 7. Consequences for External Side Effects

Kafka Streams exactly-once processing guarantees atomicity among input offsets, output records, and state stores within the Kafka transactions managed by Streams.

It does not roll back actions executed against external systems outside Kafka.

For example, a processor calls an API to send an email or updates a database:

1. An event is read and the API executes the side effect.
2. The application stops before the Kafka commit completes.
3. After reset, the event is reprocessed.
4. The API may receive a second request.

Hence, resetting can trigger duplicate side effects even when the application uses `exactly_once_v2`.

Required safeguards:

- Use stable event IDs as idempotency keys.
- Store processed event IDs in a database with a unique constraint.
- Use the inbox/outbox pattern when coordinating databases and Kafka.
- Distinguish replays meant to rebuild state from business actions meant to re-execute.
- If side effects cannot safely repeat, run a replay mode that writes only internal outputs or disables side effects through a controlled mechanism.

Never rely on Kafka transactions to guarantee an external REST API or database is called only once.

## 8. Consequences for Windowed State and Event Time

State stores may contain time-window aggregates, sessions, or keyed state.

During a reset and replay:

- Old events may be reprocessed using their original timestamps.
- Window aggregates may be re-emitted.
- Window store grace periods and retention still govern which events are accepted.
- Event-time results may differ if the timestamp extractor or topology changed.
- If input history is incomplete, historical window state cannot be rebuilt accurately.

Suppose an application computes daily revenue. Resetting to the earliest available offset rebuilds revenue totals only from remaining events. If last month's events already aged out of retention, last month's results will be incomplete.

If a new topology changes timestamp extraction or window rules, replaying the same inputs can produce different outputs. This is a data rebuild under new logic, not simply a restart.

## 9. Reset Tools by Rebalance Protocol

Kafka 4.4 provides two ways to manage resets depending on the group protocol.

| Rebalance Protocol | Tool |
|---|---|
| Classic protocol | `kafka-streams-application-reset.sh` |
| Streams Rebalance Protocol, configured with `group.protocol=streams` | `kafka-streams-groups.sh` |

The Streams Rebalance Protocol is supported from Kafka 4.2 onward. For the new protocol, use the Streams Groups CLI. Never use the classic reset tool on a Streams group running the new protocol.

Before modifying offsets or deleting internal topics:

1. Stop all instances of the application.
2. Confirm the group has no active members.
3. Identify the exact `application.id` and input topics.
4. Run a dry-run to inspect the scope of changes.
5. Check outputs/downstream and local state.
6. Execute only after verifying the preview output is accurate.

## 10. Resetting with the Classic Rebalance Protocol

For applications using the classic protocol, run `kafka-streams-application-reset.sh` from the Kafka distribution directory.

Example preview resetting input topics to earliest:

~~~bash
bin/kafka-streams-application-reset.sh \
  --application-id orders-enrichment-v1 \
  --bootstrap-server localhost:9092 \
  --input-topics orders,payments \
  --to-earliest \
  --dry-run
~~~

If the preview looks right, apply:

~~~bash
bin/kafka-streams-application-reset.sh \
  --application-id orders-enrichment-v1 \
  --bootstrap-server localhost:9092 \
  --input-topics orders,payments \
  --to-earliest \
  --execute
~~~

Several offset options:

~~~bash
# Reset to latest
bin/kafka-streams-application-reset.sh \
  --application-id orders-enrichment-v1 \
  --bootstrap-server localhost:9092 \
  --input-topics orders,payments \
  --to-latest \
  --dry-run

# Reset to timestamp
bin/kafka-streams-application-reset.sh \
  --application-id orders-enrichment-v1 \
  --bootstrap-server localhost:9092 \
  --input-topics orders,payments \
  --to-datetime 2026-11-01T00:00:00.000 \
  --dry-run

# Shift offset back 500 records
bin/kafka-streams-application-reset.sh \
  --application-id orders-enrichment-v1 \
  --bootstrap-server localhost:9092 \
  --input-topics orders \
  --shift-by -500 \
  --dry-run
~~~

These flags illustrate syntax only. Check `--help` for your exact Kafka distribution and verify timestamps/offsets exist in every partition.

### 10.1. What Does the Classic Tool Do?

Per Kafka 4.4 documentation, the application reset tool:

- Resets committed offsets for input topics to the chosen position; if no position is specified, defaults to earliest.
- Deletes internal topics belonging to the application.
- Does not delete output topics.
- Does not delete local state directories on machines running instances.

Do not accidentally pass topics belonging to another application. A wrong application ID or input topic list can disrupt unrelated consumer groups and topics.

### 10.2. Resetting Internal State Without Replaying Input

To start fresh internal state without re-reading historical inputs, omit the input-topic flags when running the reset tool. Understand the consequence: state stores are wiped while input offsets stay unchanged.

The application processes only events arriving after current offsets. Aggregates or state tables relying on history will start empty and miss older data.

This is only suitable when business rules allow initializing fresh state from future events or reloading state from a snapshot source.

## 11. Resetting with the Streams Rebalance Protocol

For Kafka 4.2+ applications using `group.protocol=streams`, use `kafka-streams-groups.sh`.

Preview resetting all input topics to earliest:

~~~bash
bin/kafka-streams-groups.sh \
  --bootstrap-server localhost:9092 \
  --group orders-enrichment-v1 \
  --reset-offsets \
  --all-input-topics \
  --to-earliest \
  --dry-run
~~~

Apply after verifying the preview:

~~~bash
bin/kafka-streams-groups.sh \
  --bootstrap-server localhost:9092 \
  --group orders-enrichment-v1 \
  --reset-offsets \
  --all-input-topics \
  --to-earliest \
  --execute
~~~

You can target a single input topic:

~~~bash
bin/kafka-streams-groups.sh \
  --bootstrap-server localhost:9092 \
  --group orders-enrichment-v1 \
  --reset-offsets \
  --input-topic orders \
  --to-earliest \
  --dry-run
~~~

First, preview offset scope by running the reset command without the flag to delete internal topics. Once verified and when you truly want to rebuild state from inputs, execute the reset along with deleting internal topics:

~~~bash
bin/kafka-streams-groups.sh \
  --bootstrap-server localhost:9092 \
  --group orders-enrichment-v1 \
  --reset-offsets \
  --all-input-topics \
  --to-earliest \
  --delete-all-internal-topics \
  --execute
~~~

The internal-topic deletion flag should appear only in the execute command after verifying the offset preview. Deleting these topics wipes state-backing topics and forces the application to rebuild state.

### 11.1. Deleting a Streams Group

The Streams Groups CLI can delete broker-side group metadata. You can delete only metadata or also delete internal topics.

Example deleting group and internal topics:

~~~bash
bin/kafka-streams-groups.sh \
  --bootstrap-server localhost:9092 \
  --delete \
  --group orders-enrichment-v1 \
  --delete-all-internal-topics
~~~

This has a broader impact than resetting offsets. Use it only when removing broker-side Streams metadata and the application's state-backing topics. Output topics still require separate management.

### 11.2. Inspecting the Group Before and After Reset

Inspect group state:

~~~bash
bin/kafka-streams-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group orders-enrichment-v1 \
  --state \
  --verbose
~~~

Inspect input offsets and lag:

~~~bash
bin/kafka-streams-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group orders-enrichment-v1 \
  --offsets
~~~

Confirm the group is inactive/empty prior to resetting, and re-verify offsets after the application restarts.

## 12. Deleting the Local State Directory

The application reset tool does not delete local state on machines or containers that ran the application. Each local state directory must be handled individually.

### 12.1. Using `KafkaStreams.cleanUp()`

`cleanUp()` deletes the application's local state. Call it only when the `KafkaStreams` instance has not started or has already closed.

Example calling before `start()` in a test environment:

~~~java
KafkaStreams streams = new KafkaStreams(topology, props);

streams.cleanUp();
streams.start();
~~~

If the instance has already started, close it first:

~~~java
streams.close(Duration.ofSeconds(30));
streams.cleanUp();
~~~

Never call `cleanUp()` while stream threads are actively processing records.

### 12.2. `cleanUp()` Behavior in Kafka 4.4

Starting in Kafka 4.4, `cleanUp()` may preserve the application state directory if it contains only valid metadata files such as:

- `kafka-streams-process-metadata`
- `.lock`

This does not mean local state stores failed to delete. Kafka preserves this metadata to retain process identity and manage locking.

If a full local reset including metadata is required, close the `KafkaStreams` instance and manually delete the application directory under `state.dir`.

### 12.3. Deleting Local State Across Every Instance

Example `state.dir`:

~~~properties
state.dir=/var/lib/kafka-streams
application.id=orders-enrichment-v1
~~~

The application directory usually resides at:

~~~text
/var/lib/kafka-streams/orders-enrichment-v1
~~~

If `state.dir` is unconfigured, Kafka Streams uses a folder under `java.io.tmpdir`, formatted as `kafka-streams/<application.id>`. Inspect each service's actual `state.dir` rather than assuming all hosts share the same path.

If the application previously ran on 3 hosts or 3 persistent volumes, check all 3 locations. Deleting state on one host does not delete state on others.

In Kubernetes:

- With `emptyDir`, local state is usually deleted when a pod is deleted.
- With persistent volumes, data can persist across pod replacements.
- Each replica must have its own dedicated local state area.
- Never allow two processes to share one state directory.
- Delete volumes only after verifying the exact `application.id` and confirming pods have stopped.

Never delete the entire shared `state.dir` if that parent directory holds state for other Kafka Streams applications.

## 13. Is Changing `application.id` a Reset?

Changing `application.id` creates a new logical application rather than cleaning up the old application.

Example:

~~~properties
# Before
application.id=orders-enrichment-v1

# After
application.id=orders-enrichment-v2
~~~

Consequences:

- A new consumer group is created.
- New internal topics are created under the new prefix.
- Local state lives in a separate directory.
- Committed offsets of the old `application.id` are not used.
- Kafka Streams defaults to `earliest` when a new group has no offsets.
- Old output topics are not deleted.
- Old internal topics and old local state may remain.

If `v2` writes to the same output topic as `v1`, downstream may receive replayed or recalculated data from the start. To run side-by-side for comparison, use a new versioned output topic and separate downstream consumer group.

Once migration completes, plan to decommission the old application's resources after confirming no consumers or operators still depend on them.

## 14. Reset and Exactly-Once Semantics

`exactly_once_v2` guarantees that input offsets, output records, and state updates within a processing transaction commit atomically inside Kafka.

It does not prevent the same inputs from being reprocessed after an intentional reset.

Example:

1. First run writes output for `order-100`.
2. Application resets to earliest.
3. Input `order-100` is re-read.
4. Application writes new output for `order-100`.
5. The output topic may hold two representations of the result.

Two outputs are not a transaction bug. They stem from two valid runs of the application.

If downstream should avoid duplicate processing, maintain stable event IDs, deduplication, or a new versioned output topic. For external databases/APIs, separate idempotency is required.

## 15. Resetting After Topology Changes or Bug Fixes

Resets are commonly considered in scenarios such as:

- A bug in an aggregation corrupted state stores.
- Changing join logic or grouping keys.
- Changing Serdes or schemas so old state can no longer be read.
- Changing timestamp extractors or window logic.
- Needing to regenerate results from event history.
- Altering topology structure so task/state mappings no longer match.

Not every code change requires a reset. If changes are purely stateless and compatible with existing state, a planned rolling deploy can be used.

If state schemas or topology changes are incompatible, a new `application.id` may be needed to isolate new state. However, evaluate input replay, output duplication, internal topic cleanup, and rebuild duration.

When upgrading Kafka Streams versions, read the upgrade guide first. Some upgrades alter task IDs or state store mappings and restore state automatically from changelogs; that does not mean a full application reset is required.

## 16. Safe Reset Runbook

A complete runbook should be executed in the following order.

### Step 1: Define the Objective

Clearly answer:

- Must all inputs be re-read?
- Must state stores be rebuilt?
- Must internal topics be deleted?
- Will output topics be kept, versioned, or deleted?
- Do downstream consumers require resets?
- Can external side effects be re-invoked safely?

Never start with reset commands before answering these questions.

### Step 2: Inventory Resources

Record:

- `application.id` and `group.protocol`.
- Input, output, and intermediate topics.
- Internal changelog/repartition topics.
- Committed offsets by partition.
- Local `state.dir` on each instance.
- Downstream consumer groups.
- Databases/APIs that may receive side effects.

Save topic configs, offset snapshots, and incident details for reconciliation.

### Step 3: Stop the Application

Stop all instances and wait for shutdown to finish. Verify the group is empty/inactive using the appropriate CLI.

Never run a reset while instances are still processing. If stale members have not timed out yet, consider forced removal only after confirming all processes have genuinely stopped.

### Step 4: Preview the Reset

Choose the tool matching the group protocol. Run `--dry-run` and verify:

- Correct `application.id`.
- Correct input topics.
- Correct partitions/offsets/timestamps.
- Correct internal topics slated for deletion.
- No unintended impact on other groups/topics.

If anything is wrong, stop and fix parameters.

### Step 5: Handle Local State

Delete local state for the exact application across all hosts or volumes. For a full reset on Kafka 4.4, close instances and delete the application directory containing metadata too.

### Step 6: Handle Outputs and Downstream

Follow your plan to keep outputs, use a new output version, or delete/recreate. Determine whether downstream will continue from existing offsets or re-read.

If replays could trigger duplicate side effects, enable deduplication or run a rebuild mode that suppresses side effects.

### Step 7: Execute and Restart

Execute the reset after the preview passes. Start a canary instance first if possible, watching state restoration and outputs. Then scale up to the full instance count.

### Step 8: Reconcile

Verify:

- Input offsets start at the expected position.
- Internal topics are recreated.
- State stores restore/rebuild cleanly.
- Output counts and business aggregates match expectations.
- Downstream experiences no unexpected duplicates.
- External side effects do not repeat outside policy.
- Consumer lag and processing latency stabilize.

## 17. Metrics and Signals to Monitor After Reset

| Metric | Meaning |
|---|---|
| Input consumer lag | Volume of data remaining to replay |
| Records consumed rate | Input processing throughput |
| State restoration duration | Time to recover local state from changelogs |
| Changelog restore lag | Remaining records to read to recover state |
| Rebalance count/duration | Frequency and duration of task redistributions |
| Output records rate | Rate of emitted results after reset |
| Transaction abort/commit | Health of Kafka transaction processing |
| Processing exception count | Errors arising during replay |
| External API/database errors | Failing or repeatedly invoked external side effects |
| Disk usage | Local state/RocksDB and internal topic storage |

When resetting to earliest, consumer lag can become huge. Verify broker, disk, network, and downstream capacity before letting the application run at full throttle.

## 18. Lab: Observing Consequences of Three Reset Types

Objective: distinguish normal restarts, local cleanup, and full resets.

### Step 1: Create Input Topic

Create topic `orders` with 3 partitions. Send several events keyed by order ID.

### Step 2: Create Stateful Topology

Build a topology reading `orders`, grouping by customer ID, aggregating total orders, and writing results to `customer-order-counts`.

### Step 3: Run Application

Set `application.id=orders-count-lab`. Wait for the application to process inputs and create state stores/changelogs. Record input offsets, state values, and output records.

### Step 4: Normal Restart

Stop the process and restart with the same `application.id` and same state directory. Confirm input offsets are preserved and the application continues processing new events.

### Step 5: Delete Local State

Stop the application. Call `cleanUp()` or delete the exact local application directory. Keep input offsets and internal changelog topics untouched. Restart and observe state restoration from the changelog.

### Step 6: Full Reset

Stop all instances. Run the reset tool matching your group protocol, preview resetting offsets to earliest and internal topic cleanup. Delete local state across all hosts that ran the application.

### Step 7: Observe Outputs

Restart and verify inputs are re-read, state is rebuilt, and outputs may be emitted again. Compare outputs before and after reset.

### Step 8: Test Downstream

Create a consumer group reading `customer-order-counts`. Confirm the downstream group does not reset automatically when upstream resets and can receive replayed outputs.

### Step 9: Try Changing `application.id`

Run the application with a new `application.id` and observe the new group/internal topics. Check that inputs are read per `auto.offset.reset` and the old output topic remains intact.

### Step 10: Record Results

Document every operation executed, offsets before/after, internal topics, local state, output records, and downstream status.

## 19. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Thinking restart equals reset | Old state and offsets remain in use | Distinguish lifecycle from reset |
| Deleting only local state | State restores right back from changelog | Reset broker-side state properly when needed |
| Deleting only internal topics | Old local state may linger on disk | Clean state directories on every instance |
| Resetting input while keeping outputs | Replayed outputs may be double-processed downstream | Use deduplication or versioned output topics |
| Changing `application.id` to reset | Creates new group/internal topics while old resources linger | Manage lifecycles of both old and new IDs |
| Resetting while instances still run | Group rebalance or invalid application state | Stop all instances and verify group is empty |
| Skipping `--dry-run` | Risk resetting the wrong topic or group | Always preview before executing |
| Resetting to earliest after input retention expired | Cannot reconstruct full historical state | Check earliest offset and backups |
| Deleting state while keeping latest input offset | New state misses historical data | Align offsets with rebuild strategy |
| Relying on EOS to prevent duplicates across replays | Outputs and side effects can still repeat across runs | Implement idempotency and deduplication |
| Deleting entire shared `state.dir` | Wipes state for other applications | Delete only the subdirectory matching `application.id` |
| Using classic reset tool for Streams protocol | Tool does not manage the new group type properly | Use Streams Groups CLI when `group.protocol=streams` |

## 20. Pre-Production Reset Checklist

- [ ] Defined reset objective and scope of data to reprocess.
- [ ] Recorded `application.id` and `group.protocol`.
- [ ] Inventoried input, output, intermediate, and internal topics.
- [ ] Saved offset snapshots per partition.
- [ ] Checked input retention and earliest available offsets.
- [ ] Inventoried local state directories across all instances/volumes.
- [ ] Inventoried downstream consumer groups and external side effects.
- [ ] Stopped all application instances.
- [ ] Confirmed group is empty/inactive.
- [ ] Selected the right reset tool for the rebalance protocol.
- [ ] Ran `--dry-run` and verified full topic/offset scope.
- [ ] Prepared plan for output replay, deduplication, or versioned output topics.
- [ ] Deleted local state for the exact application across all hosts.
- [ ] Deleted internal topics only when truly rebuilding state.
- [ ] Avoided deleting output topics without downstream coordination.
- [ ] Started canary instance and monitored restore/lag/output.
- [ ] Reconciled state and business results post-reset.
- [ ] Archived audit logs and reset outcomes.

## 21. References

- [Apache Kafka 4.4 – Application Reset Tool](https://kafka.apache.org/44/streams/developer-guide/app-reset-tool/)
- [Apache Kafka 4.4 – Kafka Streams Groups Tool](https://kafka.apache.org/44/streams/developer-guide/kafka-streams-group-sh/)
- [Apache Kafka 4.4 – Streams Rebalance Protocol](https://kafka.apache.org/44/streams/developer-guide/streams-rebalance-protocol/)
- [Apache Kafka 4.4 – Configuring a Streams Application](https://kafka.apache.org/44/streams/developer-guide/config-streams/)
- [Apache Kafka 4.4 – KafkaStreams Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/streams/KafkaStreams.html)
- [Apache Kafka 4.4 – Upgrade Guide](https://kafka.apache.org/44/streams/upgrade-guide/)

Resetting Kafka Streams is a coordinated operation across input offsets, internal topics, local state, and outputs/downstream consumers. Stop all instances, identify the group protocol, preview changes, clean local state on every host, and prepare output reconciliation before restarting. Only when you understand clearly which data gets re-read, which state gets rebuilt, and which side effects may repeat can you safely reset an application in production.
