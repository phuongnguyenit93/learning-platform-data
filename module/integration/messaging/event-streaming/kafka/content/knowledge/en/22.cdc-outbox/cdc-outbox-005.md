# Source Table Schema Evolution and Consumer Impact

In a Change Data Capture (CDC) pipeline, altering a table's structure in the source database can change the schema of Kafka records emitted by the connector. Adding columns, dropping columns, changing data types, renaming tables, or modifying primary keys can all affect keys/values, topics, partitions, Schema Registry, and consumer code. A SQL migration running successfully is therefore not enough to conclude the CDC pipeline remains compatible.

With the Outbox Pattern, two additional independent contracts must be checked: the outbox table structure read by the connector or SMT, and the event payload schema received by consumers. Adding a metadata column may be safe, whereas renaming a column used by Event Router can prevent the connector from routing events.

This article explains how to evolve schemas safely from the source database to Kafka consumers, distinguishes connector schema history from Kafka message schemas, and covers rolling out changes using expand-contract to avoid CDC disruptions.

## 1. Which Layers Does a Database Change Pass Through?

A CDC pipeline typically consists of these layers:

1. Source database alters DDL or data.
2. CDC connector reads the transaction log or database capture mechanism.
3. Connector determines the source schema and turns rows/changes into records.
4. Converter serializes keys/values to bytes; if using Schema Registry, schemas are registered or looked up by subject.
5. Kafka stores records in topics and partitions.
6. Consumers deserialize records, map them into models, and execute business logic.

~~~mermaid
flowchart LR
    DDL["Database DDL / DML"] --> DB[("Source database")]
    DB --> CDC["CDC connector"]
    CDC --> SR["Source schema mapping"]
    SR --> CV["Converter / Schema Registry"]
    CV --> K[("Kafka topic")]
    K --> C["Consumer deserializer"]
    C --> M["Consumer model / business logic"]
~~~

A migration can impact multiple layers:

| Layer | Example change | Potential consequence |
|---|---|---|
| Database schema | Add, drop, rename column; change type; change primary key | Queries, CDC parsers, or mappings change |
| Connector schema | Connect Schema/Struct of key and value changes | Serializers or tasks may fail |
| Schema Registry | New schema registered or rejected by compatibility policy | Producer task may fail when emitting records |
| Kafka record | Fields, keys, topics, or tombstones change | Older consumers may fail to deserialize or misprocess |
| Consumer model | Generated classes, DTOs, or validations mismatch new schema | Runtime errors or incorrect business behavior |

Not every connector emits DDL as data records. Some connectors maintain internal schema history to interpret logs; some can emit separate schema change events; behavior depends on the database, plugin, and version. Consumers should not assume subscribing only to data topics gives them all DDL information.

## 2. Distinguishing Schema History, Message Schema, and Business Contract

These three concepts are related but not interchangeable.

| Component | What does it store or define? | Who uses it? |
|---|---|---|
| CDC connector schema history | Schema/DDL information needed to interpret transaction log changes and recover the connector, if the connector uses this mechanism | CDC connector |
| Kafka message schema | Structure of serialized key/value in records, optionally managed by Schema Registry | Producers, converters, and consumers |
| Business data contract | Field meaning, units, null semantics, keys, state transitions, and business rules | Producer owner and consumer owner |

For example, with Debezium:

- The MySQL connector uses a schema history topic to store DDL needed to interpret binlogs and recover schemas at corresponding log positions.
- The connector can emit schema change events to a dedicated topic if enabled and supported by the connector/database.
- Data records in table topics still carry CDC envelopes such as key, `before`, `after`, `source`, `op`, and timestamp; this is the message schema consumers read.

Do not extrapolate MySQL connector details to every connector. PostgreSQL, SQL Server, MongoDB, and third-party connectors differ in how they fetch metadata, record schema history, and emit schema changes. Check documentation for your exact connector/version before designing a DDL rollout.

The schema history topic is not a database backup, not a business event topic, and should not be deleted arbitrarily. Nor does Schema Registry replace a connector's internal schema history: Registry manages serialization schemas, whereas connector history enables reading/recovering source logs via its own mechanism.

## 3. How Do CDC Records Change When Source Tables Evolve?

With Debezium relational connectors, change records typically have a key identifying the row and an envelope value. A common envelope contains:

| Field | Role |
|---|---|
| `before` | Row state prior to change, if available |
| `after` | Row state after change, if available |
| `source` | Metadata about database, table, log position, and snapshot |
| `op` | Operation type, e.g., create, update, delete, or snapshot read |
| `ts_ms` / timestamp fields | Time related to capture as defined by connector |
| `transaction` | Transaction metadata if provided by connector/configuration |

Common operations in Debezium relational events:

| `op` | General meaning |
|---|---|
| `c` | Insert/create |
| `u` | Update |
| `d` | Delete |
| `r` | Read during snapshot |

Field names and envelope details vary by Debezium version, connector, and configuration. Consumers should use the matching schema/serializer and documentation for the deployed version.

When adding a column, post-DDL events can include the new field in the schema and inside `after`. Historical events written before the DDL still carry the old schema. A consumer replaying a topic may therefore encounter multiple schema versions in the same stream.

When dropping a column, new events may omit that field, while historical records still retain it. When changing a type, the new schema differs from the old one and the serializer/Registry may reject it if policy forbids it. Consumers must handle all schemas still within retention or have a corresponding migration strategy.

## 4. Adding a Column: Usually the Easiest Rollout, Still Needs Verification

Suppose the `orders` table currently is:

~~~sql
CREATE TABLE orders (
    id           BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    total_minor  BIGINT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL
);
~~~

The business needs to add the order source:

~~~sql
ALTER TABLE orders
ADD COLUMN sales_channel VARCHAR(30);
~~~

In the database, the new column can be null for existing rows. The CDC connector can emit the new schema for subsequent events; older rows read during snapshot/replay may have null or a default value depending on DDL, database, and connector.

Older consumers might:

- Ignore unknown fields if the deserializer/model tolerates unknown fields.
- Fail deserialization if generated models or schema readers expect a fixed structure.
- Deserialize successfully yet apply wrong defaults if they interpret `null` as a specific channel.

New consumers must explicitly define whether a null `sales_channel` means unknown historical data, channel not applicable, or producer has not populated it yet. Do not silently assign a business value if the source does not prove it.

Safe rollout steps:

1. Add a nullable column or one with a well-defined default.
2. Verify the connector reads the DDL and emits the new schema in a test environment.
3. Deploy consumers that accept both older records missing the field and newer records with it.
4. Deploy the application writing `sales_channel`.
5. Backfill old rows if business logic requires it; assess database load and how CDC captures the backfill.
6. Monitor null rates, invalid values, and deserialization errors.

Do not add a `NOT NULL` column without a default to a populated table without evaluating database DDL behavior, locks, and migration duration. Some databases/versions may rewrite the table or hold significant locks.

## 5. Dropping a Column: Consumers May Still Need Historical Data

Suppose the `legacy_code` column is no longer written by the application. Dropping it immediately can cause:

- Older consumers failing to deserialize new-schema events.
- Consumers deserializing successfully yet failing in logic reading `legacy_code`.
- A consumer replaying history seeing both old records with the field and new records without it.
- Outbox/SMTs or queries depending on that column to fail.

Before dropping the column:

1. Identify all consumers and connectors depending on the column.
2. Deploy consumers that drop the dependency while still reading the old schema.
3. Stop producers from writing or using the column in logic.
4. Wait through the required rollback/replay window and verify no old consumers remain.
5. Drop the column in a separate migration.
6. Verify CDC tasks, Schema Registry, and consumers after the DDL.

Do not remove the field from consumer models right away if the topic still holds older records and consumers can replay. With generated classes, keep support for reading historical schemas as supported by your serializer/deserializer.

## 6. Renaming a Column Usually Lacks Safe Rename Semantics

A database rename command can be represented by the connector as an incompatible schema change. Not every CDC connector understands a rename as preserving field identity; some logs only emit DDL metadata, or the connector may represent the outcome as the old field disappearing and a new field appearing.

Example:

~~~sql
ALTER TABLE orders
RENAME COLUMN customer_id TO buyer_id;
~~~

Older consumers expecting `customer_id` may fail immediately upon receiving new events. Newer consumers reading only `buyer_id` may fail to read older historical records. Schema Registry compatibility may also reject a rename depending on format and policy.

### Use Expand-Contract Instead of Direct Renames

A safer strategy:

1. Add `buyer_id` as nullable while keeping `customer_id`.
2. Update the application to write both fields consistently during the transition or use a database sync mechanism.
3. Backfill `buyer_id` from `customer_id` for existing rows.
4. Deploy consumers that read `buyer_id` first, falling back to `customer_id` for historical records.
5. Switch producers and queries over to `buyer_id`.
6. Verify no consumers or producers still depend on `customer_id`.
7. Drop `customer_id` in a later release.

If dual-writing two columns, ensure they do not diverge. Use a controlled migration, a temporary trigger, or a unified application write path; avoid two independent writers producing conflicting values.

## 7. Data Type Changes and Compatibility Limits

Type changes can alter the message schema. Safety depends on change direction, format, connector mapping, and the types used by consumers.

| Change | Risks to evaluate |
|---|---|
| `INT` → `BIGINT` | New values may exceed `int` range; older consumers may overflow or fail reading new schema |
| `BIGINT` → `INT` | Risk of data loss if values exceed `int` limits; usually dangerous |
| `VARCHAR(30)` → `VARCHAR(100)` | Message schema may remain string, yet consumer constraints/validations may differ |
| `DECIMAL` precision/scale | Changing precision or scale can alter representation and cause rounding |
| `DATE` → `TIMESTAMP` | Time semantics and timezone can change, not just the type |
| `TIMESTAMP` local → `TIMESTAMPTZ` | Requires defining timezone and how existing data is converted |
| `Nullable` → `NOT NULL` | Consumers and producers must handle historical/null rows during transition |
| `NOT NULL` → `Nullable` | Consumers assuming non-null may fail or apply wrong defaults |

Example changing an amount column:

~~~sql
ALTER TABLE orders
ALTER COLUMN total_minor TYPE NUMERIC(20, 0);
~~~

Even though the goal is widening the value range, the Connect schema may shift from `int64` to a `decimal` logical type depending on connector/converter. A Java consumer expecting `Long` may fail to map the new type directly. Inspect the actual schema emitted by the connector rather than inferring purely from DDL.

Specifically for `DECIMAL`, verify precision, scale, rounding mode, byte encoding, and the connector's decimal handling configuration. Never convert monetary amounts to floating point just to simplify deserialization; floating point introduces financial precision loss.

## 8. Primary Key Changes Affect Kafka Keys and Partitions

CDC connectors commonly use the primary key or configured key columns to build the Kafka record key. Changing the primary key can change the key schema, not just the value schema.

For example, previously the key was `order_id`; after migration, it becomes a composite key of `tenant_id` and `order_id`. Consumers may receive the new key schema while historical records retain the old key.

Impacts:

- Partitioning may change because serialized keys or hash inputs change.
- Per-entity ordering may split across different partitions.
- Compacted topics may retain two distinct keys for the same logical entity.
- Consumer state stores or caches keyed by the old key do not automatically migrate.
- Sink connectors using the record key as a primary key may write to different rows or hit schema errors.

If the key represents row identity, do not alter key semantics casually on the same topic. Evaluate a new topic, dual-key mapping, state migration, and tombstone handling. On databases supporting primary key updates, CDC may emit a delete for the old key and a create for the new key; test exact behavior per connector.

## 9. Renaming Tables or Moving Schemas/Databases

Table names often form part of the topic name in CDC connectors. Renaming a table or moving schemas can cause the connector to emit into a new topic, alter routing, or require updating include/exclude lists.

Before changing:

- Check connector topic naming rules and `topic.prefix`.
- Determine whether consumers subscribe by explicit topic name or regex.
- Verify permissions and ACLs for the new topic.
- Check snapshots, source partitions/offsets, and schema history.
- Plan consumer state migration and retention of the old topic.
- Confirm whether the connector supports table renames/transfers or requires new config.

Do not assume the old topic automatically redirects to the new topic or that consumer groups treat both topics as the same entity.

## 10. Schema Registry and CDC Event Schema Versions

When converters use Schema Registry, keys and values usually have separate subjects. With the common `TopicNameStrategy`, default subjects take the form `<topic>-key` and `<topic>-value`; other naming strategies organize subjects by record name or topic/record.

When DDL changes, the connector can produce a new schema. The serializer registers the new schema under the subject; Registry checks its compatibility policy. If incompatible, new records fail serialization and the source task may fail or retry depending on error/runtime.

Common policies:

| Policy | Check direction |
|---|---|
| `BACKWARD` | New consumer schema can read older data |
| `FORWARD` | Old consumer schema can read newer data |
| `FULL` | Both directions |
| `*_TRANSITIVE` | Checks against multiple historical versions, not just the immediately preceding one |

Rollout direction must be chosen deliberately:

- New consumers deployed before producers/connectors: usually need backward compatibility to read old records.
- Producers/connectors emitting new schemas before consumers: need forward compatibility so old consumers read new records.
- Topics with long retention or multi-month replays: consider transitive compatibility and test against all schemas still likely to appear.

Schema Registry only checks structural compatibility per format and policy. Registry does not know whether renaming `customer_id` to `buyer_id` preserves identity or whether `amount` switched from dollars to cents. Semantic contracts still require separate review and testing.

If using JSON converters without Schema Registry, consumers still face schema evolution without an automated compatibility gate. Enforce versioning, validation, and contract tests in CI.

## 11. Snapshots and Replay After Source Schema Changes

CDC connectors can run an initial snapshot or incremental snapshots and then transition to log streaming. Snapshot records are typically marked with a dedicated operation (e.g., `op=r` in Debezium relational events), not as new application inserts.

When the source schema changes:

- A new snapshot may read rows using the current schema.
- The topic still contains historical records under pre-migration schemas.
- A consumer group resetting offsets may replay old records before hitting new ones.
- Schema Registry must retain schema versions matching all existing records.
- Connector schema history/offset storage must suffice to recover at the proper log position per connector mechanics.

Do not delete the schema history topic or reset source offsets just to "refresh the schema" without a runbook. That can strip the connector of log-decoding context or cause massive re-reads, duplicates, and database load.

Before a large snapshot, evaluate source load, locks/isolation, runtime duration, topic retention, consumer lag, and downstream's ability to handle snapshot events. Test incremental snapshots and restarts/rebalances on your exact connector version.

## 12. Outbox Table Schema Evolution

The outbox table is part of the contract between the application writing to the database and the CDC connector/SMT. A common schema has columns:

~~~sql
CREATE TABLE outbox_events (
    id             UUID PRIMARY KEY,
    aggregatetype  VARCHAR(100) NOT NULL,
    aggregateid    VARCHAR(200) NOT NULL,
    type           VARCHAR(150) NOT NULL,
    payload        JSONB NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

In Debezium Outbox Event Router, columns are typically mapped to these roles:

| Column | Typical role |
|---|---|
| `id` | Event ID, usable for tracing/deduplication |
| `aggregatetype` | Aggregate type, typically involved in topic routing |
| `aggregateid` | Event key, helps preserve per-aggregate ordering |
| `type` | Event type, typically placed in headers |
| `payload` | Emitted event content |
| `created_at` | Timestamp metadata if configured in SMT |

Column names and mappings are configurable. Verify actual Event Router configuration rather than assuming every outbox table uses default names.

### Safe Changes in the Outbox Table

Adding metadata columns unused by the SMT, such as a nullable `trace_id`, generally has minimal impact if the connector and converter handle the new schema. However, still check Schema Registry and consumers if raw CDC records of the outbox table are emitted to a topic.

Renaming or dropping columns that the SMT relies on can cause:

- Connector failing to initialize the SMT or tasks failing during record processing.
- Events failing to route to the right topic.
- Keys becoming null or changing identity, breaking per-aggregate ordering.
- Missing or renamed event type headers.
- Failure to extract payloads properly.

Therefore, changes to `id`, `aggregatetype`, `aggregateid`, `type`, or `payload` must be treated as Outbox contract migrations, not routine DDL.

### Payload Schema Is a Separate Contract

JSON/Avro/Protobuf payloads have their own schema separate from the outbox table schema. You can keep the outbox table structure stable for a long time while event payload versions evolve independently.

Example:

- Outbox table retains its `payload` `JSONB` column.
- Event `OrderCreated` v1 has `customerId` and `totalMinor`.
- Event `OrderCreated` v2 adds `salesChannel`.
- New consumers read both v1 and v2; older consumers continue reading v1 during rollout.

Do not silently change event meaning by altering the payload column type or tweaking SMTs. Version payload contracts, verify Schema Registry when using schema-aware converters, and test consumers with historical events.

## 13. Expand-Contract Rollout for Source Changes

A general workflow:

### Phase 1 — Discover

1. List affected tables, columns, primary keys, and CDC topics.
2. List connectors, plugin versions, converters, SMTs, and schema subjects.
3. Identify consumer owners, consumer versions, and retention/replay windows.
4. Document field semantics, keys, nullability, units, and timestamps.

### Phase 2 — Expand

1. Add the new column compatibly, usually nullable or with an explicit default.
2. Keep the old column so older consumers keep working.
3. Test DDL on the same database engine/version and connector as production.
4. Verify the new schema serializes and registers in Registry cleanly.
5. Deploy tolerant consumers before producers begin emitting new values.

### Phase 3 — Migrate

1. Update producers/applications to write the new column.
2. Dual-write or synchronize old/new columns if needed.
3. Backfill historical data in a controlled manner.
4. Monitor CDC throughput, schema errors, consumer lag, and null/error rates.
5. Reconcile row and event counts by business key.

### Phase 4 — Contract

1. Verify all consumers have stopped depending on the old column.
2. Wait through the required rollback and replay window.
3. Stop dual-writing and drop the old column in a separate migration.
4. Verify connectors/tasks after DDL and consumers once the new schema appears.
5. Archive schema/contract history and recovery runbooks.

~~~mermaid
flowchart TD
    A["Discover consumers, topics, keys and schemas"] --> B["Expand: add new nullable column"]
    B --> C["Deploy tolerant consumers"]
    C --> D["Deploy writers: populate new column"]
    D --> E["Backfill and reconcile"]
    E --> F{"All consumers migrated and replay window passed?"}
    F -->|No| E
    F -->|Yes| G["Contract: stop old field and drop later"]
    G --> H["Verify CDC, Registry and consumers"]
~~~

Not every migration fits dual-writing. If two fields can diverge, define a clear source of truth and synchronization rules. For primary key or table routing changes, a new topic and consumer state migration may be required instead of expand-contract on the same topic.

## 14. Testing Before Running Production DDL

A thorough test suite must span the database, connector, converter/Registry, and consumers—not just verify SQL migration syntax.

| Test category | Coverage |
|---|---|
| Database migration | DDL succeeds, locks/downtime, defaults, nulls, and backfills |
| Connector capture | Task stays healthy, reads DDL/DML and source offsets properly |
| Schema evolution | New schema registers; historical schemas still deserialize |
| Key evolution | Key schema, partitioning, and ordering behave as expected |
| Consumer compatibility | Old/new consumers handle both old and new records |
| Snapshot/replay | Snapshot events, replays, and restarts do not drop or duplicate business actions |
| Outbox routing | Event Router still extracts key, topic, type, payload, and headers properly |
| Failure recovery | Task/worker restarts during DDL or capture; verify offsets/schema history |

A concrete test scenario:

1. Create the `orders` table with schema v1 and run the connector.
2. Write inserts/updates/deletes and save fixture records.
3. Add a nullable column; inspect the schema of new records.
4. Run consumer v1 and v2 against both old and new fixtures.
5. Test type changes or renames in the test environment to observe exact errors.
6. Check Schema Registry compatibility and serialization errors.
7. Restart the connector at various points; check duplicates and source offsets.
8. If using Outbox SMT, add/modify metadata columns and verify routing/payloads.

Do not stop at checking that the task is `RUNNING`. Confirm records have the right key/value, topic, schema, and consumer business outcomes.

## 15. Post-DDL Monitoring and Troubleshooting

After migration, monitor:

- Connector/task state and schema/serialization errors.
- Source log position or source offset lag.
- Kafka topic throughput, partition distribution, and consumer lag.
- Schema Registry registration/compatibility errors.
- Consumer deserialization exceptions and unknown/nullable field rates.
- Rate of records missing fields, using defaults, or failing validation.
- Outbox backlog, age of uncaptured rows, and routing failures.
- Duplicates by event ID and consumer idempotency errors.

| Symptom | Investigation path |
|---|---|
| CDC task `FAILED` after DDL | Read connector stack trace, check column types, DDL support, converter, and schema history |
| Schema Registry rejects schema | Check subject, compatibility policy, writer/reader direction, and schema diff |
| Consumer deserialization errors | Check schema ID/version, generated classes, nullability/defaults, and enums |
| Consumer runs but data is wrong | Check units, timezones, null semantics, keys, and state transitions |
| Events go to a different topic | Check table/topic naming, routing SMT, and schema/table changes |
| Sink writes wrong rows | Check key schema, primary key mapping, and upserts |
| Outbox stops emitting events | Check SMT columns, connector status, transaction commit, and outbox cleanup |

When rolling back DDL, remember new events may already be written to Kafka. Rolling back the database does not automatically delete emitted Kafka records. Consumers must tolerate already-emitted events or require a compensating event/forward fix; never delete topics to hide data discrepancies.

## 16. Common Misconceptions

- **"ALTER TABLE succeeded, so CDC is unaffected."** Connectors, converters, Registry, and consumers can all be impacted.
- **"The schema history topic is Schema Registry."** Some connectors use internal history to read logs; Registry manages message serialization schemas.
- **"All connectors emit DDL events."** Behavior depends on connector, database, and configuration.
- **"Renaming a column is always understood as renaming the field."** Connectors may represent it as the old field disappearing and a new field appearing.
- **"Adding a nullable column is always safe."** Strict consumers, SMTs, or Registry policies can still reject the new schema.
- **"Changing the primary key only affects the database."** Kafka keys, partitions, ordering, compaction, and sink upserts can all change.
- **"After dropping a column, replay still uses the old schema."** Historical records carry the old schema, so consumers must remain able to read it.
- **"Outbox payload and outbox table share one schema."** Table structure and event payload are two separate contracts.
- **"Rolling back DDL rolls back events already in Kafka."** Committed Kafka records do not vanish when the database rolls back.
- **"Connector `RUNNING` proves consumers process accurately."** Records and business outcomes must be reconciled.

## 17. Production Checklist

- [ ] Inventory source tables, CDC topics, schema subjects, connectors/SMTs, and consumer owners.
- [ ] Separate internal schema history, Kafka message schemas, and business contracts.
- [ ] Verify DDL capture capabilities for the exact database, connector, and version.
- [ ] Evaluate field, type, nullability, default, timestamp, and primary key changes.
- [ ] Do not rename/drop/change keys directly while consumers still depend on them.
- [ ] Align Schema Registry policy with rollout direction and replay window.
- [ ] Ensure new consumers read old records; retain old consumers only when forward compatibility is ensured.
- [ ] Confirm Outbox SMT still maps `id`, `aggregatetype`, `aggregateid`, `type`, and `payload` properly.
- [ ] Version payload contracts independently from the outbox table.
- [ ] Test DDL, snapshots, streaming, restarts, and replays in a production-like environment.
- [ ] Plan expand-contract, backfill, dual-write, and rollback/forward-fix procedures.
- [ ] Monitor connectors, Registry, consumer lag, deserialization errors, and business data.
- [ ] Never delete schema history, source offsets, or historical topics casually to resolve incidents.

Source table schema evolution spans from the database to consumers. Separately verify connector DDL capture, Kafka key/value schemas, Registry compatibility, and consumer semantics. For Outbox, keep SMT-dependent columns stable and version payloads independently. Roll out via expand-contract, test both historical and new records, and only drop legacy fields once all consumers and the replay window have cleared.
