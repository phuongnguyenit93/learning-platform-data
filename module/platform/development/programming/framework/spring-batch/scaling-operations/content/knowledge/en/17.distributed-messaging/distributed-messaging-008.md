# `ExecutionContext` Serialization in Distributed Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Explain why Spring Batch's `ExecutionContext` must be **serialized** for durable persistence and **deserialized** on restart, especially in multi-worker architectures.
- Distinguish **`JobRepository` metadata serialization** from **message serialization** over RabbitMQ, Kafka, or other message channels.
- Identify suitable values for `ExecutionContext`: Strings, numbers, booleans, snapshot identifiers, data ranges, offsets, or manifest paths; avoid large object graphs and fragile types.
- Describe the role of `ExecutionContextSerializer`, `DefaultExecutionContextSerializer`, and JSON options in the Spring Batch 5.x line.
- Design a state contract stable across restarts and rolling deployments, verified by reading data written by older versions.
- Apply deserialization security requirements, metadata size limits, idempotency, and handling when a worker commits yet its reply is lost.
- Verify compatibility across manager, workers, `JobRepository` schema, transaction managers, and the broker before scaling out large workloads.

## 1. Problem Statement: Checkpoints Must Outlive the JVM

In the **SPRING_BATCH_SCALING_OPERATIONS** module, large data jobs may run with local partitioning, remote partitioning, or remote chunking. These models leverage multiple threads or processes to boost throughput, yet also raise the odds of encountering scenarios such as:

- A worker crashes after committing several chunks.
- The manager restarts while several partitions are still processing.
- A new worker running a different application version needs to read metadata written by an older version.
- The metadata database is migrated to another server or restored from backup.
- Messages between manager and workers time out, redeliver, or arrive after the old worker already finished.

If `ExecutionContext` lived only in RAM, a replacement worker would not know which data range it was assigned or how far the reader had progressed. Spring Batch persists state inside `JobRepository`; to convert an in-memory Java map into durable storage, the framework needs **serialization**.

~~~mermaid
flowchart LR
    P["Partitioner / Reader / Writer"] --> C["ExecutionContext in JVM"]
    C --> S["ExecutionContextSerializer"]
    S --> R["JobRepository: durable metadata"]
    R --> D["Deserializer on restart"]
    D --> N["New Worker StepExecution"]
    N --> P
~~~

**Core message:** serialization is one link in restartability—it is **not** an exactly-once mechanism, does not guarantee proper partitioning on its own, and does not solve distributed communication.

### Foundational Concepts

| Term | Meaning in This Lesson |
| --- | --- |
| `ExecutionContext` | Key–value map storing state tied to a `JobExecution` or `StepExecution` |
| **Serialization** | Converting state into a representation suitable for storage/transmission in a defined format |
| **Deserialization** | Restoring values from a persisted representation |
| **Codec/serializer** | Component governing encoding, data types, and object reconstruction |
| **Checkpoint** | State sufficient to resume work after a valid commit point |
| **Wire format** | Actual message format crossing a broker or network connection |
| **Compatibility** | Ability of a newer version to read and interpret older state with the same semantics |

Not every Java object can or should go into `ExecutionContext`. Calling `put("key", object)` successfully in RAM does not prove the configured serializer can persist and restore that object.

## 2. There Are Two Separate Serialization Layers

The easiest mistake in distributed systems is assuming `ExecutionContextSerializer` is the broker's message serializer.

~~~mermaid
flowchart TD
    M["Manager JVM"] --> P["Partitioner creates StepExecutionContext"]
    P --> A["Layer A: serialize metadata for JobRepository"]
    A --> JR["BATCH_STEP_EXECUTION_CONTEXT"]
    M --> B["Layer B: serialize request/reply for broker"]
    B --> Q["RabbitMQ / Kafka / Middleware"]
    Q --> W["Remote Worker JVM"]
    W --> F["Look up StepExecution metadata per protocol"]
    F --> JR
    W --> A
~~~

**Layer A – metadata serialization:** `JobRepository` converts `ExecutionContext` contents into a durable storage format. When `JobExplorer`, the repository, or a worker reads it back, contents must deserialize under a compatible configuration.

**Layer B – message serialization:** Spring Integration, broker adapters, or application serializers convert **request/reply messages** to bytes. This format depends on the transport and protocol. In a common remote partitioning setup, the request carries only identifiers such as `jobExecutionId`, `stepExecutionId`, and step name, and the worker fetches `ExecutionContext` from the shared repository. That means **the full `ExecutionContext` does not necessarily appear inside the broker payload**.

| Question | Metadata Codec | Broker/Message Codec |
| --- | --- | --- |
| Primary data | Checkpoint maps, partition state | Work requests, results, headers, and correlation |
| Where is it stored? | `JobRepository`, typically a JDBC DB | Queue/log/topic or transport buffers |
| Who reads it? | Repository, explorer, metadata-reading workers | Manager and worker consumers/message handlers |
| Compatibility failure | Cannot open checkpoints, restarts fail | Cannot receive/parse messages, retries or DLQ |
| Impact of version change | Alters structure of previously stored state | Alters request/reply schema during rolling deploys |
| Safeguards | Consistent codec, small state, restart testing | Schema/version contracts, consumer compatibility, retries, idempotency |

**Rule:** before changing a codec, know **which layer** you are changing. Swapping the broker's message converter does not convert metadata already written in `BATCH_STEP_EXECUTION_CONTEXT`; changing the metadata serializer does not change the wire format of older messages still queued in the broker.

## 3. Which `ExecutionContext` Gets Persisted?

Spring Batch manages at least two scopes:

- **`JobExecutionContext`** tied to `JobExecution`, suited for job-level state and data passed across clearly ordered steps.
- **`StepExecutionContext`** tied to each `StepExecution`, suited for partition input keys and reader/writer checkpoints.

In partitioning, every worker partition has its own `StepExecution`, and therefore its own context. Key names such as `startId` or `inputKey` may be identical across partitions, while their values differ per work slice.

~~~text
JobInstance: importOrders(snapshotId=orders-2026-11-25)
  JobExecution
    JobExecutionContext:
      manifestVersion = v7

    workerStep:partition0000
      StepExecutionContext:
        inputKey = orders/2026-11-25/shard-0000
        workerReader.read.count = checkpoint for partition 0

    workerStep:partition0001
      StepExecutionContext:
        inputKey = orders/2026-11-25/shard-0001
        workerReader.read.count = checkpoint for partition 1
~~~

When a worker commits a chunk, components implementing `ItemStream` update `StepExecutionContext` through the `open/update/close` lifecycle, and the repository persists state at framework-managed boundaries. `JobExecutionContext` is not persisted **every chunk** by default the way step state is.

| State | Where to Store | Why |
| --- | --- | --- |
| `snapshotId` / shared business date | Identifying `JobParameters` or referenced manifest | Identifies logical work to restart the right instance |
| `inputKey`, `startId`, `endExclusive` | Worker `StepExecutionContext` | Each partition has its own assignment |
| Reader offset/cursor | `ItemStream` state in worker context | Tied to per-partition progress |
| File ID / manifest group | Worker `StepExecutionContext` | Keeps only small, reproducible references |
| Millions of processed records | Business DB or object storage | Never use metadata context as a data payload store |
| Events published to broker | Outbox/ledger/reconciliation | Context does not replace delivery semantics |

`ExecutionContext` is not a shared-memory channel for workers to send real-time signals to one another. Neither is it a distributed lock nor a dumping ground for lists of every object in flight.

## 4. Formats and Serializers in Spring Batch 5.x

Spring Batch provides the `ExecutionContextSerializer` interface for metadata repositories. In **Spring Batch 5.x**, well-known implementations include:

- `DefaultExecutionContextSerializer`: default serializer based on Java serialization and a repository-appropriate storage representation. Custom values must remain compatible with Java serialization and the reading environment.
- `Jackson2ExecutionContextStringSerializer`: a Jackson JSON option with configurable allowed classes for deserialization. Verify exact dependencies, trusted classes, and APIs for your release.

**What to verify before configuring:** Spring Batch version, Spring Boot auto-configuration, actual active default serializer, repository factory, explorer factory, JDBC schema, and pre-existing stored data. Never assume every release shares identical defaults or automatically picks up an `@Bean ExecutionContextSerializer` if the repository is already auto-configured differently.

### DB Representation Distinction

The standard JDBC metadata schema includes:

- `BATCH_JOB_EXECUTION_CONTEXT` for job-execution-level context.
- `BATCH_STEP_EXECUTION_CONTEXT` for step-execution-level context.

In typical Spring Batch schemas, columns `SHORT_CONTEXT` and `SERIALIZED_CONTEXT` store context representations. `SHORT_CONTEXT` may contain only a truncated summary while full contents live in the large column; selection rules, column lengths, and encodings depend on the specific serializer/schema/DB.

Never assume `SHORT_CONTEXT` is stable application JSON you can parse directly. To inspect or work with state, prefer `JobExplorer` or repository APIs and the matching serializer.

~~~sql
-- Parameter syntax :jobExecutionId depends on your SQL client.
SELECT s.STEP_EXECUTION_ID,
       s.STEP_NAME,
       s.STATUS,
       c.SHORT_CONTEXT
FROM BATCH_STEP_EXECUTION s
JOIN BATCH_STEP_EXECUTION_CONTEXT c
  ON c.STEP_EXECUTION_ID = s.STEP_EXECUTION_ID
WHERE s.JOB_EXECUTION_ID = :jobExecutionId
  AND s.STEP_NAME LIKE 'workerStep:%'
ORDER BY s.STEP_NAME;
~~~

This query helps inspect which partitions hold metadata—it is **not** a supported interface for editing checkpoints. Never directly mutate serialized strings in the DB to "rewind a cursor," because encoding, types, transactions, and `StepExecution` consistency are involved.

## 5. Java Experiment: Serializing and Deserializing a Small Context

The example below uses Spring Batch 5.x's `DefaultExecutionContextSerializer`, puts simple explicitly typed values, and runs an **in-memory** round-trip. Its goal is illustrating the serialization contract, not replacing a real job.

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.repository.dao.DefaultExecutionContextSerializer;
import org.springframework.batch.core.repository.dao.ExecutionContextSerializer;

public final class ExecutionContextRoundTrip {

    public static void main(String[] args) throws IOException {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("inputKey", "orders/2026-11-25/shard-0001");
        state.put("snapshotId", "orders-2026-11-25");
        state.put("startId", 3_000_001L);
        state.put("endExclusive", 6_000_001L);
        state.put("schemaVersion", 1);

        ExecutionContextSerializer serializer =
                new DefaultExecutionContextSerializer();

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        serializer.serialize(state, bytes);

        byte[] encoded = bytes.toByteArray();
        Map<String, Object> restored = serializer.deserialize(
                new ByteArrayInputStream(encoded));

        if (!state.equals(restored)) {
            throw new IllegalStateException(
                    "ExecutionContext serialization changed state");
        }

        if (!(restored.get("startId") instanceof Long)) {
            throw new IllegalStateException("Lost Long type");
        }

        System.out.println("Round-trip OK");
        System.out.println("Bytes stored: " + encoded.length);
        System.out.println("Restored inputKey: " + restored.get("inputKey"));
    }
}
~~~

With those inputs, the program should print `Round-trip OK` and restore `inputKey` accurately. **Byte size must be measured empirically** for your active serializer/version; never hardcode a fixed size expectation.

This tests **read–write with the same codec in one run**. It does **not** test compatibility when:

- The app version that wrote the state differs from the one reading it.
- Custom object package/class names changed.
- The serializer switched from Java serialization to JSON.
- Trusted types or Jackson dependencies differ.
- Metadata DB rows already exist from a prior release.

Hence you should add **golden fixture** tests: capture real metadata payloads from the currently running release, then deserialize them with the new release and verify both **types and semantics** of every key.

## 6. Types That Should and Should Not Be Stored in `ExecutionContext`

A practical rule for distributed batch is **store immutable identifiers and small checkpoints in context, never live object graphs**.

| Value Type | Examples | Assessment |
| --- | --- | --- |
| String | `inputKey`, `snapshotId`, `fileVersion` | Ideal when semantics are stable |
| Integer/Long | `startId`, `endExclusive`, `fileIndex` | Good; verify type preservation across round-trips |
| Boolean | `headerSkipped` | Good for simple state with explicit defaults |
| Small list of Strings | A few manifest object keys | Usable, though consider storing a manifest ID instead of a list |
| Custom Java record/class | `MyCheckpoint` | Creates class/package/serializer coupling; avoid unless necessary |
| `InputStream`, `Connection`, `EntityManager` | Open resource handles | **Never store**; unusable on a new worker/JVM |
| Spring bean, lambda, `TaskExecutor` | Runtime objects | **Never store**; no restart contract |
| Whole chunks or millions of items | Large data payloads | **Never store**; use DB/object storage |
| Access tokens/passwords | Runtime secrets | **Never store**; use secret managers/worker identity |
| Exception graphs or HTTP clients | Heavily referenced objects | **Never store**; manage error logs separately |

### Watch Numeric Types and Timestamps

A `Long` in context is not an `Integer`, and a timestamp String does not carry a timezone automatically. If `startId` is written with `putLong` and a new version reads it with `getInt`, type errors or truncation can occur.

Standardize the contract:

~~~java
ExecutionContext context = new ExecutionContext();
context.putString("inputKey", "orders/2026-11-25/shard-0001");
context.putLong("startId", 3_000_001L);
context.putLong("endExclusive", 6_000_001L);
context.putInt("stateSchemaVersion", 1);
~~~

On the worker, verify keys exist and read with exact types:

~~~java
String inputKey = context.getString("inputKey");
long startId = context.getLong("startId");
long endExclusive = context.getLong("endExclusive");

if (inputKey == null || inputKey.isBlank()
        || startId >= endExclusive) {
    throw new IllegalStateException("Invalid partition metadata");
}
~~~

For dates/times, use explicit formats (ISO-8601 with explicit timezone) or epochs with clear units, rather than relying on serializing `ZoneId`/`LocalDateTime` objects and implicit host timezones.

## 7. Java: Partitioner Passes Tiny State, Worker Resolves the Source

In remote partitioning, the manager should pass **data slice identifiers**, not serialize an entire reader or millions of items into context.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class StablePartitioner implements Partitioner {

    private final String snapshotId;

    public StablePartitioner(String snapshotId) {
        this.snapshotId = snapshotId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }
        if (snapshotId == null || snapshotId.isBlank()) {
            throw new IllegalArgumentException("snapshotId required");
        }

        Map<String, ExecutionContext> partitions =
                new LinkedHashMap<>();

        // Example: 4 shards of a frozen manifest:
        for (int i = 0; i < 4; i++) {
            ExecutionContext context = new ExecutionContext();
            context.putString("snapshotId", snapshotId);
            context.putString("inputKey",
                    snapshotId + "/shard-" + String.format("%04d", i));
            context.putInt("stateSchemaVersion", 1);

            partitions.put(
                    String.format("partition%04d", i), context);
        }

        return partitions;
    }
}
~~~

The example uses four fixed shards for learning purposes. In production, names and assignments should come from an **immutable manifest**, checksummed/versioned and managed per `JobInstance`. `gridSize` does not directly equal the number of concurrent worker JVMs.

Workers can bind `inputKey` using `@StepScope`:

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

record OrderRow(long orderId, String payload) {}

@Bean
@StepScope
JdbcCursorItemReader<OrderRow> partitionReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['inputKey']}") String inputKey) {

    if (inputKey == null || inputKey.isBlank()) {
        throw new IllegalArgumentException("Missing inputKey");
    }

    return new JdbcCursorItemReaderBuilder<OrderRow>()
            .name("partitionReader")
            .dataSource(dataSource)
            .sql("""
                SELECT order_id, payload
                FROM frozen_order_shard
                WHERE input_key = ?
                ORDER BY order_id
                """)
            .preparedStatementSetter(
                    ps -> ps.setString(1, inputKey))
            .rowMapper((rs, n) ->
                    new OrderRow(rs.getLong("order_id"),
                                 rs.getString("payload")))
            .saveState(true)
            .build();
}
~~~

The bean snippet sits inside a `@Configuration` class. Each partition `StepExecution` receives its own reader when step scope is managed properly; `.saveState(true)` lets the reader persist progress via `ItemStream`.

**What remains invariant from local to remote:** a new worker must receive the exact `inputKey` once metadata deserializes; never pass `JdbcCursorItemReader`, `Connection`, `ThreadLocal` transactions, or singleton beans from manager to worker inside messages.

### Two Ways to Obtain Context in Remote Partitioning

Depending on the handler/protocol:

1. Manager creates `StepExecution`, persists context in the repository, the message carries **ID/metadata sufficient for lookup**, and the worker fetches state from the repository.
2. A custom protocol sends a DTO containing a **dedicated assignment**; in that case, an independent message serializer is also involved.

The first approach is standard in Spring Batch Integration, where `StepExecutionRequest` identifies the step execution. Never assume every transport ships the full context map over the broker.

## 8. Where Is the Metadata Serializer Configured?

For JDBC-based batch metadata in Spring Batch 5.x, the serializer is configured on the repository DAO/factory. `JobRepositoryFactoryBean` accepts a serializer through its configuration API, and **metadata-reading components** like `JobExplorerFactoryBean` must match compatibly.

An *intentional configuration sketch* solely highlighting where the serializer plugs in:

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.repository.dao.DefaultExecutionContextSerializer;
import org.springframework.batch.core.repository.dao.ExecutionContextSerializer;
import org.springframework.batch.core.repository.support.JobRepositoryFactoryBean;
import org.springframework.transaction.PlatformTransactionManager;

static JobRepository createRepository(
        DataSource metadataDataSource,
        PlatformTransactionManager transactionManager) throws Exception {

    ExecutionContextSerializer serializer =
            new DefaultExecutionContextSerializer();

    JobRepositoryFactoryBean factory = new JobRepositoryFactoryBean();
    factory.setDataSource(metadataDataSource);
    factory.setTransactionManager(transactionManager);
    factory.setSerializer(serializer);
    factory.afterPropertiesSet();
    return factory.getObject();
}
~~~

This demonstrates **manual repository creation**, not code to inject alongside Spring Boot's auto-configured `JobRepository`. In a real application, unify **one** configuration governing repository, explorer, schema, transaction manager, and table prefix. Never accidentally instantiate a second repository pointing at the same metadata with diverging behavior.

If using `Jackson2ExecutionContextStringSerializer`, **do not** simply replace `new DefaultExecutionContextSerializer()` in production with existing old data and restart immediately. The two formats cannot read each other; switching codecs requires a migration strategy or supporting reading both old and new state.

### Verify Matching Serializers Across Every State Reader

| Component | Action | Risk on Mismatch |
| --- | --- | --- |
| Manager `JobRepository` | Persists context after splitting, checkpoints | Writes format workers cannot decode |
| Remote worker metadata access | Looks up worker `StepExecution` / context | Fails deserialization or misreads types |
| `JobExplorer` / `JobOperator` | Inspects/restarts executions | Cannot read historical contexts |
| Operational tooling | Queries state | Read failures or misinterpretation |
| Database migration process | Backs up/converts format | Can break restartability if old state is dropped |

Never parse `SHORT_CONTEXT` with regex/SQL and hand-edit serialized payloads. In environments running multiple framework versions concurrently, run **cross-version, cross-process** tests before rolling upgrades.

## 9. Versioning: Yesterday's State Must Be Readable Today

A job may run for 8 hours and fail after committing 7 hours of data. Deploying a new version between runs that renames classes/packages, context keys, or serializer defaults can render yesterday's state unreadable.

There are three separate compatibility levels:

1. **Codec-level:** can old bytes be deserialized by the new codec?
2. **Type-level:** do old data types still have matching classes, field names, and instantiation rules?
3. **Semantic-level:** does a key like `lastProcessedId` or `inputKey` still carry the same meaning?

For example, version 1 stores:

~~~text
inputKey = "orders-2026-11-25/shard-1"
nextOffset = 1800  (Integer)
stateSchemaVersion = 1
~~~

Version 2 plans to use:

~~~text
inputKey = "orders-2026-11-25/shard-1"
lastCommittedOrderId = 875000L  (Long)
stateSchemaVersion = 2
~~~

`nextOffset` and `lastCommittedOrderId` are **not equivalent**: offsets shift when rows are inserted/deleted in the source, whereas IDs follow distinct ordering/uniqueness and resume rules. Even if both deserialize cleanly, the new version must **never assume** they represent the same checkpoint.

### Safe Evolution Strategies

- **Keep the old schema while restartable `JobInstance`s remain.** Usually the lowest-risk option.
- When changes are needed, include `stateSchemaVersion` or an equivalent marker in **application-owned state**, without overwriting framework reader keys.
- Support reading both old and new keys **when semantic translation is proven sound**; never invent arbitrary fallbacks that skip items.
- Migrate metadata on a **backed-up repository copy**, verifying restore and restart before production.
- Maintain an explicit **rolling-compatibility window** across old and new serializers/workers.
- When no safe migration exists, let the old job finish on the old version or launch an **explicit new reprocess instance** backed by idempotent writers and reconciliation—do not call that reprocessing a restart.

Changing `run.id` or an identifying timestamp to mint a new instance merely skips reading the old checkpoint; it **does not** erase already-committed data. That is a distinct business operation requiring duplicate protection and side-effect handling.

## 10. Deserialization Security and Sensitive Data

Serialization and deserialization usually execute with the application's privileges. Especially with Java object serialization or polymorphic JSON mechanisms, decoding untrusted object types risks **code execution, gadget chains, denial-of-service, or semantically corrupted objects** if data/codecs/trusted types go unguarded.

Principles:

- Protect `JobRepository` with **least-privilege DB permissions**, authentication, network policies, and backup controls. Never treat metadata as untrusted public input.
- Prefer **primitives/Strings/numbers/IDs** over graphs of complex business classes; shrink the deserialization attack surface.
- When using Jackson-based serializers, configure **minimal trusted classes/packages** per your version's API; avoid overly broad trust lists.
- Never blindly enable global polymorphic deserialization with unrestricted classes just to "silence class-not-allowed errors."
- Never deserialize bytes from a broker/HTTP via default Java object serialization without authenticating/restricting source, schema, and allowed classes.
- Cap context size; never stuff millions of items, exception graphs, binary payloads, or tokens into state.
- Never write secrets (`password`, API tokens, private keys) into `ExecutionContext`. Metadata may persist and remain in backups far longer than the execution.
- Validate `inputKey`/paths/URLs before use: guard against path traversal, SQL injection (use prepared statements), and out-of-allowlist URLs.
- Test with invalid objects, abnormally large payloads, and disallowed classes; errors must fail loudly rather than falling back to an empty context.

**Distinguish incompatible data errors from transient errors:** a renamed package or altered JSON schema will not heal after 1,000 retries. Apply deliberate fixes/migrations rather than triggering a retry storm that floods the broker and DB.

## 11. Transactions, Checkpoints, and Failures Between Two Commits

Even when a serializer round-trips perfectly, recovered state can diverge from business data if metadata and business output live in separate transactions.

Consider this failure sequence:

~~~mermaid
sequenceDiagram
    participant W as Worker
    participant B as Business DB
    participant R as JobRepository
    participant M as Manager
    W->>B: Write items/chunk
    B-->>W: COMMIT succeeds
    Note over W,R: Worker crashes / metadata error before checkpoint
    M->>R: Read stale status
    R-->>M: Chunk completion unconfirmed
    M->>W: Restart / reprocess uncertain slice
    W->>B: Rewrite business key
    B-->>W: UPSERT / dedup keeps output accurate
~~~

When metadata and business DBs use separate transaction managers, never assume a single physical transaction covers both. The serializer itself **creates zero atomicity** across two DBs, nor distributed transactions between broker and DB.

### Writing Safely on Replay

A PostgreSQL writer example using a business key:

~~~sql
CREATE TABLE imported_order (
    snapshot_id VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);
~~~

~~~sql
INSERT INTO imported_order(snapshot_id, order_id, source_version, payload)
VALUES (:snapshotId, :orderId, :sourceVersion, :payload)
ON CONFLICT (snapshot_id, order_id) DO UPDATE
SET source_version = EXCLUDED.source_version,
    payload = EXCLUDED.payload
WHERE imported_order.source_version < EXCLUDED.source_version;
~~~

With a monotonic version rule, replaying an older record never overwrites a newer one. Still, account for triggers, audits, and external API side effects. If the writer runs `UPDATE total = total + :delta`, replaying adds twice; use an operation-key ledger, partial aggregates, or other idempotent write designs.

### `StepExecutionContext` Boundaries

`ItemStream` readers should save checkpoints through Spring Batch's lifecycle rather than calling `context.put(...)` arbitrarily and assuming durability. With `JdbcCursorItemReader`, keep input immutable and read ordering deterministic so offset state restores reliably.

Never use `ExecutionContext` values as a "payments completed ledger" or sole source of truth for out-of-transaction side effects.

## 12. Request/Reply Serialization in Distributed Processing

In **remote partitioning**, messages typically describe a worker `StepExecution` to execute. In **remote chunking**, requests carry items read on the manager; payloads can be far larger and must serialize items, headers, correlation, or retry details.

| Model | Where Input Is Read | Typical Message Content | What to Verify |
| --- | --- | --- | --- |
| Local partitioning | Worker threads in same JVM | No broker needed to dispatch partitions | Context/checkpoint in repository |
| Remote partitioning | Worker JVM | `StepExecution` ID/partition request per protocol | Metadata codec and message converter **separately** |
| Remote chunking | Manager | Item chunks sent via broker, worker result replies | Item serializer, schema, request/reply, backlog |
| Custom coordinator | Per design | DTO with `inputKey`/range or work ID | Self-managed versioning, ACKs, ownership, restarts |

An illustrative message *representing the intent* of remote partitioning:

~~~json
{
  "jobExecutionId": 1204,
  "stepExecutionId": 9331,
  "stepName": "workerStep",
  "schemaVersion": 1
}
~~~

**This is not a guaranteed default JSON format** of Spring Batch Integration. Actual `StepExecutionRequest` structure and transport serialization follow your active library.

### Losing a Reply Does Not Mean the Worker Never Committed

1. Manager sends request K.
2. Worker K writes output and commits.
3. Worker sends reply, yet network/broker drops the acknowledgement or manager fails to process it.
4. Manager may retry/recover K.
5. A new worker may reread the same `StepExecutionContext` and rerun part of the work.

Every component must separate **message ID**, **step execution ID**, **partition name**, and **business key**. `StepExecutionId` is great for correlation, yet if a restart mints a new execution ID, it must never serve as the sole business idempotency key. Use a stable key like `(snapshotId, orderId, sourceVersion)`.

When swapping message codecs while older messages remain in the broker, new consumers can fail to deserialize old requests/replies. Use schema versioning, compatible rollouts, and safe backlog draining/migration rather than deleting unprocessed messages.

## 13. Resources and Throughput: Oversized Contexts Are Not Harmless

Every worker/partition has a `StepExecution` and context. In a job with 50,000 partitions, storing big objects or bloated serialized payloads turns metadata I/O and CPU into a bottleneck.

Suppose each serialized context averages `2 KiB`:

~~~text
50,000 partitions × 2 KiB ≈ 97.7 MiB serialized context data
~~~

If each context is `200 KiB`:

~~~text
50,000 partitions × 200 KiB ≈ 9.54 GiB serialized context data
~~~

That counts only *raw content bytes*, excluding indexes, DB row/column overhead, transaction logs, multiple execution rows across restarts, replication, and backups. Large contexts also slow down serialization/deserialization and checkpoint updates even when payloads barely change.

### Practical Sizing Rules

- Store **`snapshotId` / `objectKey` / `manifestVersion`** instead of embedding huge manifests inside context.
- Pick partition counts from processing duration, skew, worker concurrency, and metadata overhead—not simply maxing out `gridSize`.
- Measure serializer latency, `JobRepository` query/update latency, row sizes, and transaction logs as partition counts grow.
- Measure `readCount`, `writeCount`, rollbacks/retries, per-partition duration, and useful business throughput.
- Monitor manager/worker CPU/heap/GC, JDBC pools, DB locks/I/O, and broker backlogs.
- If metadata shares the business DB, overly frequent checkpoints compete for resources with writers.
- Never disable `saveState` just to cut I/O if the job still needs accurate checkpoint resume; weigh restart cost honestly.

### Quick Diagnostic Table

| Symptom | Hypothesis | Verification Metric |
| --- | --- | --- |
| First run succeeds, restart fails | Old codec/class/format unreadable | Deserialization errors, golden fixtures |
| New worker fails opening context | Repository version mismatch or invalid trusted types | Manager/worker serializer config |
| Broker DLQ grows while DB metadata stays readable | Incompatible message codec/schema | Consumer errors, payload version |
| Repository CPU climbs with partition count | Large context, frequent checkpoints, metadata writes | Byte sizes, latency, DB profiling |
| Worker re-reads duplicates after crash | Checkpoint/DB commit mismatch or input drift | Step state and business key reconciliation |
| Adding workers yields no throughput gain | DB/API/broker became the bottleneck | Connection waits, locks, in-flight, broker lag |

## 14. Compatibility Testing Before Rolling Deployments

A trustworthy test suite for distributed state covers **round-trip**, **restart**, and **cross-version** behavior:

1. **Serializer round-trip:** write/read state holding String, Long, Integer, Boolean; verify both values and types.
2. **Empty/default state:** context missing required keys must fail explicitly; never fall back to reading the entire source if `inputKey` is missing.
3. **Custom types:** if business classes are genuinely used, verify `Serializable`/trusted package/class compatibility; prefer switching to typed IDs.
4. **Old metadata fixtures:** use the new release's serializer to decode DB bytes from the old release on a **copied dataset**.
5. **Old message fixtures:** have new consumers deserialize queued broker requests/replies per contract.
6. **Rolling upgrade:** old manager–new worker and new manager–old worker within the support window without violating protocol boundaries.
7. **Post-commit checkpoint:** worker commits 120 chunks then crashes; restart resumes cleanly with zero duplicates.
8. **Separate metadata and business DBs:** inject failure between data commit and checkpoint; verify replay-safe writer.
9. **Schema/version changes:** rename keys or change types in staging; verify rejections or tested migrations.
10. **Serializer security:** payloads containing disallowed/invalid classes must be rejected rather than instantiating untrusted objects.
11. **Size limits:** contexts with abnormally many keys or oversized Strings; verify rejection thresholds and column/memory limits.
12. **Remote partitioning:** new worker JVM looks up `StepExecutionContext` after manager JVM restarts.
13. **Remote chunking:** item codecs and reply correlation stay compatible; lost ACKs cause zero duplicate side effects.
14. **Reconciliation:** compare business key sets, payloads/versions, and missing/extra outputs after fault runs.
15. **Backup/restore:** restore metadata repository alongside business data snapshot; verify workers read checkpoints post-restore.

Include tests with **one completed partition** and **one failed partition**. Upon restarting the same `JobInstance`, completed partitions are normally skipped under default policy while failed partitions resume from their context/checkpoint. If a context fails deserialization, never silently fabricate an empty context and rerun from scratch without idempotency/reprocessing policies.

## 15. Runbook When Deserialization Fails in Production

If new workers repeatedly fail opening `ExecutionContext` or the broker cannot decode messages, proceed step by step:

1. **Identify the failing layer:** repository metadata or broker messages? Inspect stack traces, serializer classes, exception codes, and version rollout timing.
2. **Isolate scope:** `JobInstance`, step/partition, `JobExecutionId`/`StepExecutionId`, worker pod, and software version.
3. **Stop infinite retries:** throttle admission/concurrency to prevent retry storms from filling DLQs and DBs.
4. **Preserve evidence:** back up metadata and capture message references safely; never directly edit serialized DB columns.
5. **Inspect codecs:** writer configuration used previously, active reader configuration, Jackson trusted types/classpath, or Java class compatibility.
6. **Check running workers:** ensure older workers are no longer writing the same business keys before proceeding or rolling back.
7. **Test rollback/migration on a copy:** prove old checkpoints deserialize cleanly and already-committed output stays intact.
8. **Recover deliberately:** roll back to a compatible version or apply a tested migration; never tweak identifying `JobParameters` just to bypass metadata.
9. **Business reconciliation:** committed records, outbox/events, and external API side effects—never judge solely by `COMPLETED` status.
10. **Add regression tests:** save failing fixtures, enforce version contracts, and add rolling-deploy tests.

Never adopt a workaround like "catch all deserialization exceptions and return an empty map." If a reader restarts from the beginning while business writes partially committed, duplicates or out-of-order updates will follow.

## 16. Self-Check Exercise

A remote partitioning job runs across three worker JVMs, each processing shards from snapshot `orders-2026-11-25`. The manager uses `DefaultExecutionContextSerializer` backed by a shared repository. After 70 minutes:

- `partition0000` is `COMPLETED`.
- `partition0001` committed 100 chunks, then `FAILED`.
- `partition0002` committed 80 chunks, yet the worker died before the manager received the result.
- The team deploys a new worker version. The new version renames custom class `com.acme.batch.CheckpointV1` to `com.acme.batch.state.CheckpointV2`, and simultaneously switches the broker message converter from format A to format B.
- The broker still holds several older requests in format A.

**Questions:**

1. Why can renaming the checkpoint class stop new workers from reading state from the repository?
2. Why does changing the message converter cause a **different** failure from failing to read `ExecutionContext`?
3. Even without changing the metadata codec, if the worker lacks the old class, can round-tripping with the same serializer still fail?
4. Should you edit `SHORT_CONTEXT` directly or reset the context to empty so the job keeps running?
5. If `partition0002` already committed yet the reply was lost, is using the new `stepExecutionId` as the sole business idempotency key safe enough?
6. What state design choice from day one prevents this risk?
7. What should be tested before deploying the next release?

**Suggested Answers:**

- (1) Java serialization often depends on class names/`serialVersionUID` and compatible graphs; renaming packages/classes breaks restoring older persisted objects.
- (2) Broker message converters handle requests/replies on the wire, whereas the repository serializer handles checkpoints persisted in the DB; the two layers serve distinct formats and consumers.
- (3) Yes. Even with the exact same codec configured, missing classes or incompatible types still fail deserialization.
- (4) No. Back up first, use tested APIs/framework mechanisms/migrations, and preserve committed business progress.
- (5) No. Execution IDs can change across attempts; you need a stable business key tied to snapshot/record/operation.
- (6) Persist only Strings/Longs/manifest IDs/offsets with explicit contracts—avoid storing runtime objects or complex custom classes.
- (7) DB and message golden fixtures, rollback/forward compatibility, post-commit worker crashes, restores, security checks, and reconciliation.

## References

- [Spring Batch Reference – ExecutionContext](https://docs.spring.io/spring-batch/reference/domain.html): `JobExecution`, `StepExecution`, and restart state.
- [Spring Batch Reference – Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): repository, transactions, and persistence options.
- [Spring Batch Reference – Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): metadata tables and execution context columns.
- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, remote workers, and `ExecutionContext`.
- [Spring Batch Reference – Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): request/reply, remote chunking, and partitioning.
- [Spring Batch 5.2 Reference](https://docs.spring.io/spring-batch/reference/5.2/index.html): checking serializer APIs and exact 5.x release settings.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): serialization, message channels, and middleware adapters.
- [Oracle Java Serialization Specification](https://docs.oracle.com/en/java/javase/17/docs/specs/serialization/index.html): properties and constraints of Java object serialization.

## Key Takeaway

**`ExecutionContext` serialization enables Spring Batch to persist and restore state for restarts; it is distinct from message serialization between manager and workers.** In large distributed workloads, keep contexts small and stably typed, store input keys/snapshots/checkpoints per `StepExecution`, configure matching codecs across `JobRepository` and every metadata reader, lock down deserialization security, and test reading state from prior releases. Lost replies or codec changes do not erase committed data: workers must replay safely via business keys/idempotency and reconcile outputs. Only after metadata, message protocols, transactions, and restart behavior are verified should you add more workers to scale Spring Batch.
