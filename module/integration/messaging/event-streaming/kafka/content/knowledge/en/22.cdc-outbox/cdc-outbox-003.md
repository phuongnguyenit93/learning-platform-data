# Initial Snapshot, Reading the Transaction Log, and Transitioning to Streaming

Change Data Capture (CDC) streams changes from a database into Kafka without requiring the source application to manually emit an event for every write statement. With Debezium and Kafka Connect, a connector typically goes through two phases: an **initial snapshot** to capture the existing state of tables, followed by **streaming** to read new changes from the transaction log such as PostgreSQL WAL, MySQL binlog, SQL Server transaction log/CDC, or Oracle redo log.

The boundary between these two phases is critical. If the snapshot and streaming do not align at a consistent point, the system can miss changes that happen during the table scan or replay data out of order. CDC connectors are designed to coordinate the snapshot with a log position, persist source offsets, and resume streaming from the appropriate point. However, how snapshots are taken, the type of log position, and recovery mechanisms depend on the database connector/version. Operators must understand consistency boundaries, transaction log retention, source offsets, snapshot record semantics, and how to verify the transition to streaming.

## 1. Why Does CDC Usually Need a Snapshot First?

The transaction log only records changes generated after the database begins logging under the corresponding mechanism. When deploying CDC for the first time, the log may not contain the full current state of the tables. Reading only from the current point in the log tells consumers about new changes, but provides no baseline data to construct the initial state.

For example, the `orders` table already has one million orders before CDC is set up. After the start time, only subsequent changes like creating new orders, updating statuses, or deleting orders are written to the log. An analytics system needs both the existing one million rows and the subsequent changes. The snapshot provides the initial state; streaming continues updating state from the transaction log.

The two phases serve different purposes:

| Phase | Data source | Purpose | Common event type in Debezium |
|---|---|---|---|
| Initial snapshot | Table state at a consistent snapshot | Load data that already existed before CDC started | `op = r` (read) |
| Log streaming | Transaction log generated from a log position | Emit changes after the snapshot point | `op = c`, `u`, `d` (create, update, delete) |

A snapshot is not replaying the transaction log from the beginning. It is reading the current state via a database consistency mechanism. Streaming reads changes recorded in the log. These two sources must be stitched together at a safe log position boundary.

## 2. Snapshot-to-Streaming Architecture

A typical Debezium source connector flow:

```mermaid
flowchart TD
    A[Database tables] --> B[Initial snapshot]
    C[Consistent log position P] --> B
    B --> D[Snapshot records: op = r]
    D --> E[Kafka topics]
    F[WAL / binlog / redo log] --> G[Streaming from P]
    G --> H[Change records: c / u / d]
    H --> E
    E --> I[Downstream consumers / state stores]
    J[Kafka Connect source offsets] --> K[Restart and resume]
    K --> G
```

Conceptually, the connector establishes a consistent snapshot at log position P, reads the rows belonging to that snapshot, and then emits changes from the transaction log starting at position P according to the database connector's semantics. Internal step order and how schemas/offsets are stored vary across connectors, but the goal is always to avoid gaps between the baseline state and changes occurring while the snapshot runs.

During the snapshot, the database can continue accepting writes. Changes occurring after point P must be retained in the transaction log until the connector reads them. Therefore, the longer the snapshot takes, the more critical log retention becomes.

## 3. What is a Consistent Snapshot?

A consistent snapshot is a dataset observed at a single logical database state, rather than reading each table at arbitrary times and stitching together a state that never existed.

Suppose transaction T updates two tables in one transaction:

1. Updates `orders.status` from `NEW` to `PAID`.
2. Updates `payments.status` from `PENDING` to `AUTHORIZED`.
3. Commits the transaction.

If the snapshot reads `orders` before T commits and reads `payments` after T commits, the result could contain `orders=NEW` and `payments=AUTHORIZED`. That is an inconsistent state if both updates were meant to commit together. The connector's snapshot mechanism must ensure tables are read under the same database snapshot or an equivalent locking/watermark procedure.

### Databases Provide Snapshots Differently

| Database | Common log position | Consistency/snapshot mechanisms to consider |
|---|---|---|
| PostgreSQL | LSN (Log Sequence Number) | MVCC snapshot, replication slot, and WAL position; exported snapshot/transaction details depend on Debezium version and config |
| MySQL | Binlog file/position or GTID | Coordinating binlog position with transaction snapshot and brief locking to establish consistency boundary; details depend on privileges and connector version |
| SQL Server | LSN in transaction log/CDC | Snapshot and CDC capture state per SQL Server connector mechanics, database isolation, and CDC configuration |
| Oracle | SCN (System Change Number) with redo log metadata | Consistent read at SCN and reading redo log via connector mechanisms like LogMiner or XStream depending on configuration |

Do not apply one generic snapshot algorithm to every database. When deploying, read the documentation for your exact connector/database version to understand lock types, isolation levels, database privileges, how log points are established, and behavior when a snapshot is interrupted.

## 4. Log Position P Connects Snapshot to Streaming

The core of snapshot-to-streaming is establishing a log position P that represents the snapshot's consistency boundary.

Conceptual model:

```text
Transaction log:
  ... -- T100 -- T101 -- [ P ] -- T102 -- T103 -- T104 -->
                         |
                         +-- snapshot sees consistent state at P

Snapshot scan:
  reads rows existing at P, may take minutes/hours

Streaming:
  after snapshot, reads log changes from P per connector semantics
```

While the snapshot is scanning, the database can still commit T102, T103, and T104. The connector must ensure the log from P remains available to read once the snapshot finishes. If logs are deleted before the connector catches up, the connector may fail to continue and require recovery or re-snapshotting.

Do not confuse P with a Kafka offset. P is a position in the database's transaction log. The connector stores it in the source offset so it knows where to read the log next. When a CDC record is written to Kafka, it gets its own Kafka topic/partition/offset, which is a completely different coordinate system from the database log.

| Position | Example | Used for |
|---|---|---|
| Database log position | PostgreSQL LSN, MySQL GTID/binlog position, Oracle SCN | Resuming reads in the database |
| Kafka offset | `orders.events` partition 2, offset 9812 | Consumers reading records from Kafka |
| Kafka Connect source offset | Connector-specific metadata stored in offset storage topic | Recovering source connector progress after restart |

These three position types are not interchangeable.

## 5. How Do Snapshot Records Differ from Streaming Change Events?

Debezium typically represents snapshot rows using events with `op = r`. Change events from the log carry operations such as `c` (create/insert), `u` (update), and `d` (delete). The event envelope usually contains `before`, `after`, `source`, `op`, and `ts_ms`; exact structure depends on the connector, version, and converter.

Simplified snapshot record example:

```json
{
  "before": null,
  "after": {
    "order_id": 2048,
    "status": "NEW",
    "amount": 1250000
  },
  "source": {
    "db": "orders_db",
    "schema": "public",
    "table": "orders",
    "snapshot": "true"
  },
  "op": "r",
  "ts_ms": 1795166100000
}
```

Simplified update event example:

```json
{
  "before": {
    "order_id": 2048,
    "status": "NEW",
    "amount": 1250000
  },
  "after": {
    "order_id": 2048,
    "status": "PAID",
    "amount": 1250000
  },
  "source": {
    "db": "orders_db",
    "schema": "public",
    "table": "orders"
  },
  "op": "u",
  "ts_ms": 1795166160000
}
```

These are illustrative payloads; the snapshot indicator field may be a boolean/string or carry different states depending on the Debezium version. Do not hardcode downstream logic against an unverified snapshot metadata value for the connector in use.

Consumers building current state typically apply snapshot rows as baseline records (upsert), then apply change events. For updates, `after` is typically used; for deletes, handle `op=d` and tombstones if emitted by the connector. Do not treat a snapshot row as a newly created business insert that triggers sending emails, calculating revenue, or firing side effects like an application-level `OrderCreated` event.

## 6. Snapshot and Streaming Ordering

Snapshots typically scan by table and chunk/batch, which does not represent the original business transaction order. A snapshot might read row A before row B simply due to scan/index order, not because A was created before B.

Streaming change events reflect the order in which the connector reads the transaction log within the scope of the source and the connector's partitioning. However:

- Kafka only guarantees ordering within a single partition.
- Events from different tables usually land in different topics; there is no global order across topics.
- Events for the same entity require a stable key to consistently land in the same partition.
- Snapshot and streaming records may have different timestamps; do not use `ts_ms` alone to deduce exact commit order.
- Connectors may emit transaction metadata if configured, but consumers must actively use it to reconstruct transaction boundaries.

If a consumer builds state, design processing to be idempotent and keyed/versioned. If business logic requires ordering across multi-table transactions, consider transaction metadata, source log positions, or a suitable materialization model; do not rely on arrival order across separate Kafka topics.

## 7. Do Duplicates Occur When Transitioning from Snapshot to Streaming?

A snapshot row followed by a change event for the same primary key is not necessarily an erroneous duplicate. For example:

1. Snapshot at P reads order 2048 with status `NEW`.
2. After P, the database commits an update changing status to `PAID`.
3. Connector emits the snapshot row `NEW`.
4. Connector emits the update event `PAID` from the transaction log.

Applying them sequentially yields the final state `PAID`. This is expected behavior: the snapshot describes state at P, and streaming describes changes after P.

True duplicates can still happen due to retries, restarts, rebalances, or replays. Source connectors store offsets in Kafka Connect, but records may have been written to Kafka before offsets are durably committed; after recovery, the connector can re-emit records. Therefore, downstream should be idempotent, typically using the primary key as the Kafka record key and upserting by version/source position when needed.

Do not generate a new `eventId` upon consumer receipt for deduplication. If a stable ID is needed, use a business key/record identifier or appropriate source position metadata; note that a single row can emit many distinct change events over its lifetime.

## 8. Kafka Connect Source Offsets

Kafka Connect persists source offsets so the connector can resume from the source position after a worker restart or task reassignment. With Debezium, the offset typically holds database log position info and connector-specific metadata such as transaction/GTID/LSN, snapshot state, or recovery info.

In distributed mode, internal topics usually include:

| Topic | Role |
|---|---|
| `config.storage.topic` | Stores connector configurations in the Connect cluster |
| `offset.storage.topic` | Stores source offsets and connector progress |
| `status.storage.topic` | Stores connector/task statuses |

These are Kafka Connect metadata topics, not table-level CDC data topics. Never delete or reset `offset.storage.topic` to fix a failing connector without understanding the consequences: the connector can lose source progress and re-run a snapshot or read logs from a different position.

Source offsets also differ from consumer group offsets. Downstream consumer groups commit Kafka offsets to `__consumer_offsets`; source connectors write source progress to the Connect offset storage topic. Deleting or resetting one type does not automatically alter the other.

## 9. What Happens When a Worker Restarts Mid-Snapshot?

Restart behavior depends on the snapshot mode, database connector, crash timing, and persisted source offsets. Some connectors can resume a snapshot from saved state/offsets; other cases may re-run the snapshot or move to streaming if the snapshot had already finished. Do not assume every connector resumes from the exact last row without re-reading.

When checking a restart, examine:

- Has the connector written snapshot completion state to the source offset?
- Was source log position P saved and does it still exist in the database log?
- Does the Connect offset topic have adequate replication/retention and is it healthy?
- Did `snapshot.mode`, database identity, or connector name change?
- Did someone reset source offsets or delete internal topics?
- Is the task repeatedly restarting due to schema, permission, or database connection errors?

If the snapshot re-runs, downstream may receive many snapshot rows again. Consumers must upsert idempotently and distinguish snapshot records from business events. If the source offset is lost and the transaction log has moved past the required position, the connector may need a fresh snapshot to restore the baseline.

## 10. Snapshot Modes and Operational Choices

Debezium offers several snapshot modes to choose how initial data is captured or recovered. Mode names and semantics change across connectors/versions; some legacy modes have been renamed or replaced. Common options across Debezium versions include:

| Mode / mode group | General purpose | Notes |
|---|---|---|
| `initial` | Run initial snapshot when no valid offset exists, then stream | Common choice for new deployments |
| `initial_only` | Take snapshot then stop, without continuing to stream | Used when only a one-time baseline is needed |
| `no_data` | Skip snapshot rows and start streaming from a log point per connector semantics | Only suitable if downstream already has a baseline or does not need historical state |
| `when_needed` | Snapshot when the connector cannot resume from existing offsets under supported conditions | Requires understanding connector/version trigger conditions |
| `recovery` / schema recovery | Recover metadata/schema history in supported connectors | Not a substitute for regular data snapshots in all connectors |
| Incremental snapshot | Read snapshot in chunks while streaming can continue | Has dedicated signaling/watermark mechanisms and semantics |

Never copy a `snapshot.mode` from MySQL to PostgreSQL or from an older Debezium version to a newer one without checking documentation for the exact connector. Before changing modes in production, check current source offsets and expected outcome: re-snapshot, stream-only, or schema history recovery.

### When Should Snapshots Not Be Skipped?

Only use a snapshot-skipping mode if downstream already holds an accurate baseline or business logic only cares about changes from the start time forward. If you skip the snapshot on a populated table, new consumers will not automatically know the state of older rows that do not change after CDC starts.

## 11. Blocking Snapshots and Incremental Snapshots

Traditional initial snapshots typically finish reading the baseline before the connector fully transitions to streaming change events. During that time, transaction logs must be retained to avoid missing new changes.

Incremental snapshots allow reading data in chunks while coordinating with streaming via connector-supported mechanisms. Debezium incremental snapshots commonly use watermarks to mark chunk boundaries and resolve races with concurrent change events while the snapshot runs.

Characteristics:

- Large tables are split into chunks instead of one long scan.
- Can reduce the duration a long snapshot transaction is held, depending on connector/database.
- Change events continue being processed while the incremental snapshot runs.
- The connector tracks watermark/chunk state to avoid letting an older snapshot row overwrite a newer change event.
- Incremental snapshots are typically triggered via a signaling mechanism; configuration and signal channels depend on the connector.

Incremental snapshots do not mean data is emitted in exact database commit order. Consumers still need primary keys, source metadata, or versions to safely merge state.

### What Do Watermarks Solve?

Suppose a snapshot chunk is reading order 2048. During the scan, the database updates that order from `NEW` to `PAID` and streaming emits the change event. If the snapshot row `NEW` is processed after the change event `PAID`, state could regress to `NEW`. The watermark and collision-handling mechanism of incremental snapshots helps the connector identify which snapshot records might be superseded or discarded by newer change events.

Watermark details and how snapshot windows are emitted depend on the connector/version. Do not implement custom event-discard logic based on an assumed watermark field; use the metadata and algorithms documented by Debezium for that connector.

## 12. Transaction Log Retention Is Critical

While the snapshot scans tables, the database keeps writing to the transaction log. If the log is truncated/purged before the connector catches up, position P may become unreadable.

For example:

- Snapshot is expected to run for 4 hours.
- The database generates binlog/WAL at a high rate.
- Retention only keeps logs for 2 hours.
- The snapshot finishes after the needed logs have been deleted.

The connector may fail reporting a missing log position/GTID/LSN and cannot safely resume streaming. Handle this per connector guidelines: increase retention/slot capacity, restore from backup, or run a new snapshot. Do not ignore the error and jump to the current log position if downstream requires complete data.

### PostgreSQL

Debezium PostgreSQL commonly uses a logical replication slot to retain WAL required for the connector. An inactive slot or slow connector can cause WAL to accumulate and grow disk usage. Monitor slot lag, retained WAL, and storage headroom. Never drop a replication slot in use by a connector just to free disk space without a snapshot/resync plan.

### MySQL

Binlogs must be retained long enough for the connector to catch up after snapshots/restarts. The GTID or file/position must still exist within available binlogs. Purging binlogs too early can prevent the connector from resuming from its saved offset.

### Other Databases

SQL Server CDC cleanup, Oracle archive log/redo retention, and other capture mechanisms must likewise be sized for snapshot duration, outages, and recovery. Use each database's native metrics/monitoring rather than assuming all connectors retain logs identically.

## 13. Optimizing the Initial Snapshot

Large snapshots can put significant load on both the database and Kafka Connect. Benchmark on production-like data and tune within database limits.

Factors affecting performance:

- Number of tables and rows to snapshot.
- Row size, LOBs/BLOBs, and record width.
- Indexes and table query plans.
- Batch/fetch size and number of snapshot threads if supported by the connector.
- Network bandwidth between database, Connect workers, and brokers.
- Kafka producer throughput, compression, and topic partition count.
- Rate of transaction log generation during the snapshot.
- Retention/replication of WAL, binlog, or redo logs.

### Selecting Snapshot Scope

Only snapshot the required schemas/tables. Use include/exclude lists to avoid scanning log/audit tables or large tables not needed downstream. However, changing table filters after a connector has already run can affect snapshots and topic mappings; check connector behavior and source offsets before updating filters.

### Tuning Batch/Fetch Size

Large batches reduce round-trip overhead but increase memory usage and pressure on the database/workers. Small batches lower memory usage but increase query count and snapshot duration. Property names and defaults depend on the connector; do not apply one generic property across every Debezium connector.

### Parallel Snapshots

Some connectors support parallel snapshots or multiple snapshot threads. Increasing concurrency can shorten duration but also increases query load, transaction/resource usage, and log retention pressure. Test with your database administrator before increasing it.

## 14. DDL and Schema Evolution During Snapshots

The snapshot needs to know the table schema at read time. If DDL changes during the snapshot or streaming, the connector needs a mechanism to track schemas matching the database. Some connectors use a schema history topic or internal metadata; exact mechanisms vary.

Principles:

- Avoid uncontrolled DDL changes during a large initial snapshot.
- Coordinate database schema deployment schedules with connectors and consumers.
- Do not drop or rename columns that downstream still depends on.
- Check how the connector handles `ALTER TABLE`, column type changes, and table renames.
- Protect the schema history topic/configuration if required by the connector; losing schema history can break decoding of older logs.
- When schema recovery is supported, follow the connector's official procedure; do not delete the schema history topic to try to fix errors.

Kafka's Schema Registry and Debezium's internal schema history are two distinct concepts. Schema Registry manages Kafka message schemas by subject/version; connector-specific schema history helps certain connectors interpret database structure when reading transaction logs. A system may use both.

## 15. Verifying Whether the Connector Has Transitioned to Streaming

Checking only that the connector state is `RUNNING` is not enough. You need to confirm the snapshot has completed and streaming is making progress.

Check:

1. Connector/task state in the Kafka Connect REST API.
2. Worker logs for snapshot start/completion messages and transition to streaming.
3. Source offset for saved snapshot completion and an appropriate log position.
4. Database log position/LSN/GTID/SCN continuing to advance.
5. Kafka topics receiving snapshot records (`op=r`) and change events (`c/u/d`) as expected.
6. Kafka Connect source offset topic and internal topics operating normally.
7. Downstream consumers receiving records, stable lag, and state matching the database.

Specific log fields and metrics depend on the connector/version. Use connector logs, JMX/metrics, and database monitoring together.

### Checking via REST API Example

```bash
curl -s http://connect-1:8083/connectors/orders-db-source/status
curl -s http://connect-1:8083/connectors/orders-db-source/offsets
```

The offsets endpoint is available in Kafka Connect versions that support the corresponding API; verify your version. Offset payloads may contain sensitive database details such as hostname, database/schema/table, or log position, so protect the endpoint and do not share output publicly.

To inspect records in a topic:

```bash
kafka-console-consumer.sh \
  --bootstrap-server kafka-1:9092 \
  --topic dbserver1.public.orders \
  --from-beginning \
  --property print.key=true
```

Topic names depend on `topic.prefix`, naming strategy, and connector config. Do not run `--from-beginning` on a large production topic just to inspect a few records; use a bounded test consumer or a partition/offset inspection tool.

## 16. Deployment Process for Initial Snapshot and Streaming

A controlled rollout plan:

1. **Inventory:** identify databases, tables, primary keys, data sizes, write rates, and downstream requirements.
2. **CDC prerequisites:** enable appropriate log modes, create replication users/slots or CDC access, and configure retention and required privileges.
3. **Capacity planning:** estimate snapshot duration, log generation rate, WAL/binlog retention, worker memory, Kafka throughput, and topic storage.
4. **Contract:** define topic naming, keys, schemas, delete/tombstone semantics, and event envelopes.
5. **Staging:** run the snapshot on production-like data, measure load, and verify consistency.
6. **Deploy connector:** pin plugin/version, configure table include/exclude lists, and set the appropriate snapshot mode.
7. **Observe snapshot:** monitor progress, errors, database load, retained logs, and Kafka throughput.
8. **Verify handoff:** confirm snapshot completion, streaming starting from the saved log position, and change events appearing.
9. **Reconcile:** compare row counts/keys/checksums between the database and downstream state at a consistent point.
10. **Operate:** monitor log lag, source offsets, task state, WAL/binlog retention, and consumer lag.

Never begin a production snapshot before verifying transaction log retention covers the snapshot duration plus outage/recovery margin.

## 17. End-to-End Scenario Example

Suppose the `orders` table has three rows:

| order_id | status | amount |
|---:|---|---:|
| 1001 | NEW | 500000 |
| 1002 | PAID | 750000 |
| 1003 | NEW | 250000 |

The connector establishes a snapshot at log position P and reads the three rows. During the snapshot:

- Transaction T1 updates order 1001 from `NEW` to `PAID`.
- Transaction T2 inserts order 1004.
- Transaction T3 deletes order 1002.

After applying the full snapshot and log stream, downstream should reach this state:

| order_id | Expected final state |
|---:|---|
| 1001 | PAID |
| 1003 | NEW |
| 1004 | new state written by T2 |
| 1002 | deleted |

The snapshot may have read order 1001 as `NEW`, order 1002 as `PAID`, and not yet seen order 1004. Streaming after P must emit an update for 1001, an insert for 1004, and a delete for 1002. Consumers must treat snapshot rows as the baseline and change events as subsequent updates. If consumers process asynchronously or retries reorder events within the same key, a version/source position mechanism is required so older state does not overwrite newer state.

## 18. Post-Snapshot Reconciliation

Snapshot completion alone does not prove downstream matches the database. Reconcile against a consistent point:

- Count rows per table or per partition/range.
- Compare primary key sets.
- Compare checksums/hashes over normalized data groups.
- Inspect rows inserted/updated/deleted during the snapshot window.
- Verify consumers have processed up to the chosen source position or reconciliation timestamp.
- Handle continuously changing data with an appropriate watermark/cutoff rather than comparing two systems at two different points in time.

For large tables, reconcile in chunks/ranges and store partial results. Hashing must normalize data types, timezones, decimal precision, nulls, and collations; otherwise identical logical data can produce mismatched checksums.

## 19. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Snapshot finishes but no change events appear | Connector has not switched to streaming, log capture disabled, or missing log permissions | Check connector logs, source offset, and CDC/log configuration |
| Connector reports log position no longer exists | WAL/binlog/redo log purged before connector caught up | Increase retention, recover per guide, or re-snapshot; do not arbitrarily skip logs |
| Snapshot drags on and DB load spikes | Scanning too many tables, suboptimal batch/concurrency | Narrow table scope, tune batch/threads per connector, and measure load |
| Snapshot record and update appear for same key | Baseline at P followed by change after P | Upsert snapshot and apply changes by order/version; do not treat every pair as a duplicate bug |
| Downstream state regresses | Snapshot row arrives after change event or async consumer processing | Use incremental snapshot collision handling or appropriate version/source position |
| Restart re-runs snapshot | Source offset/snapshot state not saved or reset; mode triggers re-snapshot | Check Connect offset topic, connector config, and snapshot mode |
| Consumer misses deletes | `op=d`, tombstones, or envelope unwrapping not handled | Check delete/tombstone config and consumer semantics |
| Missing data after initial load | Bad snapshot/stream handoff, insufficient log retention, or wrong table filter | Reconcile by key, check position P and connector logs; run planned snapshot/resync |
| DDL breaks connector | Schema history or incompatible database schema change | Check schema history, DDL handling, and migration sequence |
| WAL grows continuously | Replication slot not consumed or connector lagging | Check slot, connector task, DB disk, and log throughput |
| Some tables have no snapshot records | Wrong table include/exclude, read privileges, or snapshot selection | Check filters, schema/table privileges, and snapshot logs |

## 20. Production Checklist

**Before snapshot:**

- Identify exact database connector and Debezium version.
- Verify database log mode, replication slot/binlog/CDC/redo prerequisites.
- Choose snapshot mode matching the goal; do not skip snapshot if downstream lacks a baseline.
- Define primary keys and Kafka record key generation.
- Restrict tables/schemas to snapshot.
- Ensure transaction log retention covers snapshot duration plus outage margin.
- Estimate database load, worker memory, Kafka throughput, and storage.

**During snapshot and handoff:**

- Monitor snapshot progress, log position, and source offsets.
- Verify snapshot consistency per the database connector.
- Retain transaction logs from point P until the connector catches up.
- Distinguish `op=r` from `c/u/d` change events.
- Process snapshot rows idempotently and avoid unintended business side effects.
- Verify streaming actually advances after the snapshot completes.

**After streaming begins:**

- Reconcile database and downstream state.
- Monitor source log lag, Connect task state, consumer lag, and WAL/binlog retention.
- Keep Connect offset/config/status topics protected with proper replication.
- Test restarts, task rebalances, log retention exhaustion, and snapshot recovery in staging.
- Maintain a resnapshot/resync runbook and assess duplicate impact.
- Manage DDL/schema evolution in coordination with producers/consumers.

## 21. Key Takeaways

The initial snapshot provides the baseline state of tables at a consistent point; transaction log streaming continues emitting changes from the corresponding log position. Debezium typically represents snapshot rows with `op=r`, and log-based inserts/updates/deletes with `c/u/d`. Log positions such as LSN, GTID/binlog position, or SCN are database coordinates; Kafka offsets and Kafka Connect source offsets track different forms of progress.

For a lossless handoff, the connector must tie the snapshot to a point P and the database must retain transaction logs long enough for streaming to catch up. Snapshots can be re-emitted after restarts, and downstream still needs upserts/idempotency. Incremental snapshots split data into chunks and use watermarks/collision handling to coordinate with change events. Before production, verify consistency, log retention, schema/DDL handling, source offsets, task states, and reconcile results; checking only that a connector is `RUNNING` is not enough to confirm CDC is working properly.
