# Serializing Context Values in Spring Batch ExecutionContext

A Spring Batch job running for hours can read millions of records and update state after every chunk. If the process stops partway through, Spring Batch needs to restore the previously saved reader position, partition details, watermarks, or orchestration data. Those values normally live in `ExecutionContext`. However, an `ExecutionContext` in RAM **is not yet a durable checkpoint**: to survive a JVM crash, the data must be **serialized**, persisted to `JobRepository`, and **deserialized** successfully upon restart.

Serialization may look like simply converting objects into strings or bytes, yet when scaling large workloads, it directly impacts **restartability, metadata update performance, version compatibility, security, and job reliability**. A custom object that serializes cleanly today may fail to deserialize after a deployment changes packages or classes; a context holding thousands of items can become a database bottleneck; or two workers overwriting a shared key can corrupt checkpoints even when the serializer works flawlessly.

This lesson belongs to the **ExecutionContext** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for multi-threaded steps, parallel steps, partitioning, and distributed processing models, while measuring bottlenecks, maintaining thread safety, handling retries/restarts, and choosing resource-appropriate architectures.

**After this lesson, you will:**

- Explain the `ExecutionContext → ExecutionContextSerializer → JobRepository → database → deserialize` pipeline.
- Choose appropriate context data types while avoiding large object graphs, unstable types, or sensitive data.
- Distinguish Spring Batch 5.x's default serializer from JSON options and understand compatibility requirements when switching.
- Design state schemas/versions, key namespaces, migrations, and post-deployment restart strategies.
- Analyze serialize/deserialize failures at commit, startup/restart, and in partitioning.
- Write round-trip unit tests, persist/restart integration tests, and operational checklists.

## 1. Where Does ExecutionContext Live?

Spring Batch uses two primary contexts:

| Context | Belongs To | Example Values | Typical Persistence Timing |
| --- | --- | --- | --- |
| **Step ExecutionContext** | A single `StepExecution` | `reader.nextIndex`, `startId`, `endId`, file position, partition watermark | Chunk checkpoints and framework-managed Step update milestones |
| **Job ExecutionContext** | A single `JobExecution` | `snapshotId`, input manifest, shared processing version | Job/Step lifecycle milestones per repository |
| **JobParameters** | Inputs of a `JobExecution`; identifying parameters define `JobInstance` | `batchId`, processing date, batch name | Not a mutable checkpoint store and must not be edited like a context |

`ExecutionContext` can be viewed as a map with `Object` values, yet the metadata repository **does not keep live Java objects in memory**. When updating the repository, values must pass through `ExecutionContextSerializer`.

```mermaid
flowchart LR
    A["Reader / ItemStream.update"] --> B["ExecutionContext\nMap key -> value"]
    B --> C["ExecutionContextSerializer\nserialize"]
    C --> D["JobRepository DAO"]
    D --> E[("BATCH_STEP_EXECUTION_CONTEXT\nor BATCH_JOB_EXECUTION_CONTEXT")]
    E --> F["ExecutionContextSerializer\ndeserialize"]
    F --> G["Restored ExecutionContext"]
    G --> H["ItemStream.open\non restart"]
```

**Key takeaway:** `context.put(...)` mutates the context object in RAM; it does not mean the database has persisted the new value. For recovery, there must be a **successful metadata persistence** and the data must deserialize cleanly in the subsequent process.

### ExecutionContext vs. Business Checkpoint

A serializer can faithfully persist `lastSeenId=10_000`, yet if the last 500 items never committed, a checkpoint resuming at `10_001` will lose data. The serializer **does not know** which value represents committed items; that responsibility belongs to `ItemStream`, transactions, and reader/writer design.

## 2. Three Steps: Update, Serialize, Persist

Suppose a reader processes a file at position 1,200:

```java
ExecutionContext context = stepExecution.getExecutionContext();
context.putInt("ordersReader.nextIndex", 1_200);
context.putString("input.snapshotId", "B2026-11");
```

This snippet **only places data into the active context map**. The subsequent steps are:

1. The framework reaches the appropriate **checkpoint point** of the chunk or lifecycle.
2. Registered `ItemStream`s may receive `update(executionContext)` to record their state.
3. `JobRepository`/DAO converts the map into storable format via `ExecutionContextSerializer`.
4. The database commits the metadata transaction per the repository and transaction manager configuration.
5. On restart, Spring Batch retrieves the serialized content and deserializes it back into an object map for `ItemStream.open(...)`.

```mermaid
sequenceDiagram
    participant S as Chunk Step
    participant R as ItemStreamReader
    participant C as ExecutionContext RAM
    participant J as JobRepository
    participant DB as Database
    S->>R: read/process/write in chunk
    S->>R: update(context) at checkpoint
    R->>C: putInt(position, 1200)
    S->>J: Update StepExecution/context
    J->>J: serializer.serialize(context map)
    J->>DB: SQL save serialized state
    S->>DB: Commit transaction per configuration
    Note over S,DB: Atomicity with output requires aligned resources/transactions
    S->>J: Restart / load metadata
    J->>DB: SELECT serialized context
    J->>J: serializer.deserialize(...)
    J-->>R: open(restored context)
```

This diagram is a conceptual model of a chunk-oriented Step: **it does not guarantee metadata and output tables always share one transaction**. If `JobRepository` uses DB-A while the writer uses DB-B, or output goes to an API/broker, the two systems do not commit atomically by themselves. Even with a working serializer, idempotent writers and reconciliation remain necessary.

### Dirty Flag Does Not Mean Committed

`ExecutionContext` tracks map mutations made via operations like `put(...)`. Yet the dirty flag is merely a signal to update metadata; it does not represent **transactional durability**. In particular, if you store **a mutable object** in the context and later mutate fields inside that object without calling `put` again, change tracking may fail to detect the mutation. Therefore, use immutable values or explicitly call `putXxx(...)` at checkpoints.

## 3. What Do Serialization and Deserialization Actually Do?

**Serialization** converts a map of Java key–value pairs into a format `JobRepository` can store as strings/bytes in the metadata store. **Deserialization** reconstructs the Java values from that stored format.

```text
ExecutionContext
  "ordersReader.current.index" -> Integer(1200)
  "batchId"                   -> String("B2026-11")
  "rangeStart"                -> Long(80001)
          |
          v
ExecutionContextSerializer.serialize(...)
          |
          v
Serialized representation (binary/base64/JSON depending on serializer)
          |
          v
JobRepository persists durably
          |
          v
ExecutionContextSerializer.deserialize(...)
          |
          v
Map<String,Object> used to initialize ExecutionContext
```

A serializer must satisfy at least two conditions:

- **Accurate round-trip:** `deserialize(serialize(state))` restores the required keys and values with exact types and semantics.
- **Compatibility over time:** a process restarting after a deployment must **be able to read data written by the previous version**, or else have a safe migration/re-initialization plan.

**Merely “serializing without throwing” is not enough.** Test differences between `Integer`/`Long`, decimal precision, timezones, enums, renamed classes, classloaders, and object conversion rules.

## 4. Default Serializer in Spring Batch 5.x

In the Spring Batch 5.x line, `DefaultExecutionContextSerializer` uses **Java object serialization** for the map data, then encodes it in a representation suitable for repository storage (commonly seen as Base64 strings). Custom values placed into the context must satisfy the corresponding serializable requirements.

```java
import org.springframework.batch.core.repository.dao.DefaultExecutionContextSerializer;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.util.HashMap;
import java.util.Map;

public final class SerializerRoundTripDemo {

    public static void main(String[] args) throws Exception {
        var serializer = new DefaultExecutionContextSerializer();

        Map<String, Object> values = new HashMap<>();
        values.put("schemaVersion", 1);
        values.put("reader.nextId", 10_001L);
        values.put("snapshotId", "B2026-11");

        var out = new ByteArrayOutputStream();
        serializer.serialize(values, out);

        byte[] serialized = out.toByteArray();
        Map<String, Object> restored = serializer.deserialize(
                new ByteArrayInputStream(serialized));

        if (!values.equals(restored)) {
            throw new IllegalStateException("Context round-trip failed");
        }
    }
}
```

This is a **pure serializer test**, not running a real Step/Job or writing to `JobRepository`. It demonstrates that this example's values round-trip cleanly with the serializer within the same runtime.

### Crucial Distinctions

- **Base64 is not encryption.** It is strictly an encoding; anyone authorized to read metadata can decode its contents.
- **Java serialization is not a stable schema format across arbitrary code changes.** Moving a class to another package, deleting fields, changing `serialVersionUID`, differing classloaders, or upgrading Java/libraries can break reading legacy contexts.
- Never apply Java deserialization to untrusted inputs: native deserialization carries well-known security risks. Restrict write permissions to metadata and validate deserialized data.
- Guidance here covers **Spring Batch 5.x**; always verify which serializer `JobRepository` **is actually configured to use**, especially in upgraded apps or custom infrastructure. Never infer the active serializer purely from the framework version.

### Why Doesn't Serialized Data Look Like JSON?

A row in `BATCH_STEP_EXECUTION_CONTEXT` may contain a string resembling Base64 rather than human-readable JSON. That is **not an error** if the configured serializer outputs that format. Conversely, switching to a JSON serializer and attempting to deserialize old Base64 rows with the JSON serializer will fail unless a migration or dual-format reader is in place.

## 5. Types of Values Recommended for ExecutionContext

The table below helps select simple, controllable formats that stay far more compatible than custom objects.

| Value to Store | Recommended Storage | Reason |
| --- | --- | --- |
| Reader sequence index | `putInt("reader.nextIndex", index)` | Primitive type, clear semantics |
| Large ID key | `putLong("reader.nextId", nextId)` | Avoids integer overflow, easy recovery |
| File name / URI | `putString("input.uri", uri)` | Reopen resource on restart without storing streams |
| Snapshot version | `putString("snapshotId", version)` | Ties input to exact dataset |
| Stage completion flag | Contracted Boolean or stable enum string | Keeps types and parsing consistent |
| Timestamp | ISO-8601 string or epoch millis | Minimizes serializer type/timezone coupling |
| Monetary amount | Fixed decimal string or tested serializer-supported type | Prevents precision or parsing shifts |
| Partition metadata | `startId`, `endId`, `bucketId`, `hashVersion` | Compact data, restores mapping |
| Large collections of items | **Do not store** entire collections | Bloats context and metadata DB I/O |
| JDBC connections, cursors | **Do not store** | Old resources cannot be reopened after process restart |
| Access tokens / credentials | **Do not store** | Metadata may be queried, logged, or backed up |

Other object types can be used if the active serializer supports them, but evaluate **post-upgrade deserializability**, size, and access controls. For durable checkpoints, **simple types + `schemaVersion`** are generally the lowest-risk option.

### Minimal State Example

```java
import org.springframework.batch.item.ExecutionContext;

public final class ContextCheckpoint {
    public static final String KEY_VERSION =
            "orders.reader.schemaVersion";
    public static final String KEY_NEXT_ID =
            "orders.reader.nextId";
    public static final String KEY_SNAPSHOT =
            "orders.reader.snapshotId";

    public void save(ExecutionContext context,
                     long nextId, String snapshotId) {
        if (nextId < 0 || snapshotId == null || snapshotId.isBlank()) {
            throw new IllegalArgumentException("Invalid checkpoint");
        }
        context.putInt(KEY_VERSION, 1);
        context.putLong(KEY_NEXT_ID, nextId);
        context.putString(KEY_SNAPSHOT, snapshotId);
    }

    public long load(ExecutionContext context,
                     String expectedSnapshotId) {
        int version = context.getInt(KEY_VERSION, 1);
        if (version != 1) {
            throw new IllegalStateException(
                    "Unsupported checkpoint schema: " + version);
        }

        String stored = context.getString(
                KEY_SNAPSHOT, expectedSnapshotId);
        if (!expectedSnapshotId.equals(stored)) {
            throw new IllegalStateException(
                    "Input snapshot changed between executions");
        }

        return context.getLong(KEY_NEXT_ID, 0L);
    }
}
```

In this example, `nextId` means **the first incomplete key after the checkpoint**, not the highest ID ever read. A real reader must update it in the context via `ItemStream.update()` at a **committable boundary**. For datasets with ID gaps, clearly distinguish next-key from lower-bound/seek semantics.

## 6. Why Shouldn't You Store Full Domain Objects?

Suppose an application stores a Java instance:

```java
// Common anti-pattern for state that must survive across releases:
context.put("lastOrder", anOrderDomainObject);
```

If `anOrderDomainObject` does not implement `Serializable` (under the native serializer), the job fails when the framework persists the context. Even if the object is serializable, code deployed the next day might rename a package/class, add fields with new invariants, or reshape the object graph. Upon restart, legacy data can fail deserialization or yield an invalid state under the new logic.

### Implementing Serializable Alone Is Not Upgrade-Safe

```java
import java.io.Serializable;

public final class LegacyCheckpoint implements Serializable {
    private static final long serialVersionUID = 1L;

    private final long lastPosition;
    private final String inputId;

    public LegacyCheckpoint(long lastPosition, String inputId) {
        this.lastPosition = lastPosition;
        this.inputId = inputId;
    }
}
```

A fixed `serialVersionUID` helps certain changes stay compatible with Java serialization, yet **it does not guarantee semantic compatibility**. If a new version changes `lastPosition` from a 0-based index to a 1-based ID, the old object still deserializes cleanly yet **its meaning is now wrong**. If the class is deleted or renamed, you hit `ClassNotFoundException`; if serial versions mismatch, you hit `InvalidClassException`.

**Better solution:** store separate primitive fields with an explicit `schemaVersion` and fixed semantics.

```java
context.putInt("orders.checkpoint.version", 2);
context.putLong("orders.checkpoint.nextId", 50_001L);
context.putString("orders.checkpoint.snapshotId", "B2026-11");
```

When field semantics change, support reading both v1/v2 or plan a safe context migration; never “just rename the key” when legacy `JobInstance`s still need to restart.

## 7. Choosing a JSON Serializer and Differences from Java Serialization

One option when you want an inspectable representation or reduced coupling to native object serialization is a **JSON serializer**, such as `Jackson2ExecutionContextStringSerializer` in Spring Batch 5.x releases that provide it.

### Questions to Answer Before Switching Serializers

1. Which serializer does the project currently use, and what format is persisted context data in?
2. Does the new format preserve the **Java types** expected by readers (especially `Long`, `Integer`, `Date`, enums, custom types)?
3. What **trusted types/type metadata** policies and deserialization risks does the JSON serializer carry?
4. Are there `FAILED`/`STOPPED` `JobInstance`s that still need to restart against legacy data?
5. Do all worker/manager JVMs share **the same serializer and compatible class/library versions** when accessing `JobRepository`?
6. Is a migration required to read legacy metadata previously written with Base64 Java serialization?

**Never treat “switching to JSON” as a zero-data-impact change.** If the repository contains type-A contexts while new code only reads type-B, restarts will fail before the Step even gets a chance to reprocess items.

### Safe Migration Strategy

- First, inventory active or restartable `JobInstance`s.
- Standardize context key schema versions and serializer settings in a test environment.
- Use a copy of real metadata or representative fixtures to verify **deserializing legacy data** under the new binaries/libraries.
- Choose a policy: keep the old serializer until legacy jobs finish; run a controlled migration; or build a bounded, tested dual-format reader.
- Switch over only after taking backups, preparing a deployment rollback runbook, and verifying data integrity.
- Never manually edit serialized context columns via ad-hoc SQL; a single wrong byte can render an entire `JobInstance` unrestartable.

### JSON Does Not Automatically Make Everything Safe

JSON helps when you want a schema-friendly format, yet when a serializer must reconstruct typed Java objects, it relies on **type metadata**, custom converters, or trusted class allowlists. Never permit unrestricted polymorphic deserialization on untrusted input; trust only explicitly required classes. Never treat JSON readability in logs as an excuse to store credentials or sensitive payloads in `ExecutionContext`.

## 8. Customizing the Serializer in Spring Batch Infrastructure

`ExecutionContextSerializer` is the contract `JobRepository` uses to store and load contexts. When using Java configuration extending `DefaultBatchConfiguration` in Spring Batch 5.x, a common extension point is overriding the serializer configuration method, for example:

```java
import org.springframework.batch.core.configuration.support.DefaultBatchConfiguration;
import org.springframework.batch.core.repository.ExecutionContextSerializer;
import org.springframework.batch.core.repository.dao.DefaultExecutionContextSerializer;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BatchInfrastructureConfiguration
        extends DefaultBatchConfiguration {

    @Override
    protected ExecutionContextSerializer getExecutionContextSerializer() {
        return new DefaultExecutionContextSerializer();
    }
}
```

This snippet illustrates **explicitly declaring the default serializer**, changing no behavior relative to the default itself. It is **not** a complete configuration for datasources, transaction managers, repository schemas, and Jobs: the application must supply infrastructure aligned with its Spring Batch version and Boot/non-Boot setup.

**Avoid conflicting configurations:** if using Spring Boot Batch auto-configuration or `@EnableBatchProcessing`, do not casually add a second `DefaultBatchConfiguration` without checking how the repository is initialized. Use a single consistent infrastructure path matching your version and starter.

In environments sharing a repository, changing the serializer on one JVM while another worker JVM still runs the old serializer can cause them to **read/write incompatible metadata formats**. Never rolling-deploy metadata format changes without a compatibility plan.

### Don't Write a Custom Serializer Unless Needed

A custom `ExecutionContextSerializer` must handle versioning, malformed data, stream lifecycles, security, backward compatibility, and allowed value types. If your need is just checkpointing `nextIndex`/`snapshotId`, **sticking with the default plus primitives/strings** is usually simpler and lower-risk.

## 9. Where Is the Metadata Schema Stored?

With `JdbcJobRepository` and standard relational schemas, the primary tables are:

- `BATCH_STEP_EXECUTION_CONTEXT`: ties a context to `STEP_EXECUTION_ID`.
- `BATCH_JOB_EXECUTION_CONTEXT`: ties a context to `JOB_EXECUTION_ID`.
- Columns such as `SHORT_CONTEXT` and `SERIALIZED_CONTEXT` store the representation depending on schema, database vendor, and version.
- `BATCH_STEP_EXECUTION` and `BATCH_JOB_EXECUTION` store statuses/metrics and execution references.

```sql
-- Read-only query illustrating a common JDBC schema.
SELECT se.STEP_EXECUTION_ID,
       se.STEP_NAME,
       se.STATUS,
       sec.SHORT_CONTEXT,
       sec.SERIALIZED_CONTEXT
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_STEP_EXECUTION_CONTEXT sec
  ON sec.STEP_EXECUTION_ID = se.STEP_EXECUTION_ID
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY se.STEP_EXECUTION_ID;
```

**Note:** `SERIALIZED_CONTEXT` may be a large text/LOB column declared differently across databases and schemas. Never assume the entire context fits in `SHORT_CONTEXT` or that its value is JSON. To know the exact format, inspect the deployed serializer and schema rather than parsing directly without a contract.

### Why Is SHORT_CONTEXT Bounded?

Some schemas size `SHORT_CONTEXT` with a fixed limit, and the repository spills longer contents into the larger column when needed. Exact limits depend on the database, encoding, schema, and configuration. **Do not design bloated contexts just because a LOB column exists**: every checkpoint may have to serialize and write that data again, raising I/O, locking, and backup costs.

Measure size **after serialization**, not just key counts or in-RAM object sizes. Base64 expands raw binary size; JSON adds field-name and type-metadata overhead; both incur CPU/GC and storage costs.

## 10. What Problems Do Large Contexts Cause at Scale?

Suppose a Job runs 100 partitions, each committing 1,000 chunks. If every `ExecutionContext` serializes to tens of kilobytes and the repository updates contexts frequently, metadata operations and I/O bytes can become the main bottleneck.

| Design | Advantage | Cost / Risk |
| --- | --- | --- |
| Context with only 5–20 primitive keys | Fast reads/writes, high compatibility | Actual data must be referenced externally |
| Storing a list of 100,000 IDs in context | Convenient JVM access | Bloated metadata, high serialization CPU, slow restarts |
| Storing a JPA entity graph in context | Seems convenient without re-querying | May hold proxies/lazy data, non-serializable, fragile across versions |
| Storing manifest URI + checksum | Compact context, external file can be versioned | Requires immutable manifest and valid access permissions |
| Storing `snapshotId` and range | Recovers exact locked dataset | Requires coverage/range checks and idempotent writers |

**Rule of thumb:** `ExecutionContext` should hold only **compact position/state descriptors needed for recovery**, never the entire workload.

### Example: Separating Metadata from Data

Instead of:

```java
// Anti-pattern: do not store large lists in checkpoints.
context.put("orders", allOrders);
```

Store stable references:

```java
context.putString(
        "input.manifestUri",
        "s3://etl-input/B2026-11/orders-manifest-v3.json");
context.putString("input.manifestSha256", "sha256:...verified");
context.putLong("reader.nextId", 50_001L);
```

The manifest must be **immutable** or versioned, and workers must be able to access it on restart. If the URI points to a mutable “latest” object, even flawless serialization cannot recover the exact snapshot.

## 11. Partitioning: Serialization Must Work for Every Worker Context

In **local partitioning**, each worker `StepExecution` has an `ExecutionContext` carrying its own range, bucket, or input file. A `StepExecution` may commit many chunks while the framework updates reader state inside that worker's context.

```mermaid
flowchart TB
    M["Manager PartitionStep"] --> P["Partitioner"]
    P --> A["StepExecution A\nrange 1..2500"]
    P --> B["StepExecution B\nrange 2501..5000"]
    P --> C["StepExecution C\nrange 5001..7500"]
    A --> CA["ExecutionContext A\nreader position"]
    B --> CB["ExecutionContext B\nreader position"]
    C --> CC["ExecutionContext C\nreader position"]
    CA --> R[("JobRepository contexts")]
    CB --> R
    CC --> R
```

**Rules:**

- Separate the shared `JobExecutionContext` from each partition's dedicated `StepExecutionContext`.
- Supply range/bucket keys as consistent primitives/strings, e.g., `startId`, `endId`, and `snapshotId`.
- Keep partition names and data mappings **stable across restarts of the same `JobInstance`**.
- Annotate readers with `@StepScope` so each worker receives its own metadata at runtime instead of sharing mutable singleton state.
- All JVMs reading/writing the same `JobRepository` must use compatible serializer configurations.
- Never store a `Thread`, `Executor`, `Connection`, or service bean inside a worker context.

### Pitfalls in Remote Partitioning

In **remote partitioning**, workers run in separate JVMs and may load their `StepExecution` and context from `JobRepository`. Therefore, workers must have classes, schemas, and serializers capable of **reading whatever the manager wrote**. If the context contains a custom class that exists only on the manager's classpath, workers will fail deserialization before the reader even starts.

A sound design passes only simple, version-stable values rather than serializing internal manager beans or DTOs. In addition, file paths stored in context must be valid on the **worker host**; a file on the manager's local disk will not magically appear on remote workers.

## 12. Multi-Threaded Step: Correct Serialization Can Still Yield Wrong Checkpoints

In a multi-threaded chunk Step, multiple chunks can share one `StepExecution` and `ExecutionContext`. Wrapping a stateful reader with `synchronized` prevents races when fetching items, yet **it does not make chunk commit order match read order**.

```text
Chunk A reads items 1..100, processes slowly, not yet committed.
Chunk B reads items 101..200, processes fast, commits first.
Context records "reader.position = 200".
Chunk A rolls back and then the process crashes.
Restart starts from 201 => items 1..100 may be skipped.
```

Even though `reader.position` serializes and deserializes cleanly, it is still a checkpoint that **fails to represent the committed item set**. Therefore:

- `@StepScope` scopes beans per **`StepExecution`**, not per worker thread.
- Mutable readers, counters, and contexts can be accessed concurrently; audit thread safety carefully.
- Setting `saveState(false)` avoids persisting bogus positions in certain designs, yet does not solve restarts on its own; a dedicated replay/idempotency strategy is required.
- When strong checkpointing is required, **partitioning with dedicated worker `StepExecution`s/contexts** or a durable work queue is far easier to prove correct than a shared cursor.
- Tests must actively force **out-of-order commits**, crash/restart, and compare output sets.

The serializer's job is preserving **state bytes**; it does not validate that your checkpointing logic is semantically sound.

## 13. Remote Chunking: Manager Context vs. Broker Messages

In **remote chunking**, the manager typically owns the `ItemReader` and manages reader checkpoints inside the manager's `StepExecutionContext`. Workers receive a `ChunkRequest` containing items, execute processor/writer, and return a reply. Chunk handler workers **do not inherently own a worker `StepExecutionContext` for storing reader positions**.

| Aspect | Remote Chunking | Remote Partitioning |
| --- | --- | --- |
| Reader | Manager | Worker Step |
| Reader checkpoint | Manager `StepExecutionContext` | Worker `StepExecutionContext` |
| Repository serializer | Must read/write manager state | Manager and workers may both read/write worker state in repository |
| Payload transport | Item/chunk requests and responses | `StepExecutionRequest`/worker metadata |
| Crash risk | Worker DB commits while manager reply/checkpoint isn't recorded | Worker state/`JobRepository` and reply/ack may diverge |
| Safeguards | Idempotent writer, message correlation, reply deduplication | Stable partition mapping, idempotent writer, compatible serializer |

**Message serialization and `ExecutionContextSerializer` are two separate concerns.** A job may serialize `ExecutionContext` with Java/Base64 into `JobRepository` while sending `ChunkRequest` payloads over a JSON/Avro broker. Never infer from working broker message converters that DB contexts will deserialize after an upgrade.

## 14. Schema Versioning for State Across Application Upgrades

When checkpoints live for days or weeks, treat them as **schema-bound data**. For example:

```text
v1:
  orders.reader.schemaVersion = 1
  orders.reader.position = 1200  (0-based index)

v2:
  orders.reader.schemaVersion = 2
  orders.reader.nextId = 50101  (first incomplete ID)
  orders.reader.snapshotId = B2026-11
```

You cannot simply copy `1200` from v1 into v2's `nextId`. The two fields carry different meanings. A migration must inspect the original snapshot to map `position` to the right `nextId`, or intentionally replay the input idempotently.

### Versioned Reader Helper Example

```java
import org.springframework.batch.item.ExecutionContext;

public final class VersionedCheckpointReader {
    public long nextId(ExecutionContext context) {
        int version = context.getInt(
                "orders.reader.schemaVersion", 1);

        if (version == 2) {
            return context.getLong("orders.reader.nextId");
        }
        if (version == 1) {
            throw new IllegalStateException(
                    "Legacy position checkpoint requires migration");
        }
        throw new IllegalStateException(
                "Unknown context schema version: " + version);
    }
}
```

**Failing with a clear error is far better than silently restarting from the beginning.** In financial, payment, or completeness-critical systems, a flawed migration can produce duplicate or missing outputs discovered only after hours of processing.

### Rollout Plan

1. Inventory `FAILED`, `STOPPED`, or running `JobInstance`s that may require restart.
2. Identify the current serialization format, schema keys, class versions, and Spring Batch version.
3. Capture realistic metadata fixtures; test that the new process can deserialize legacy contexts.
4. If incompatible, design a dual-reader, controlled migration, or keep the old runtime for legacy `JobInstance`s.
5. Roll out in phases; never allow different serializers to write incompatible formats into the same repository without a compatibility plan.
6. Maintain a deployment rollback plan and perform post-upgrade data reconciliation.

## 15. Common Deserialization Errors

| Error / Symptom | Likely Cause | Investigation Direction |
| --- | --- | --- |
| `NotSerializableException` on save | Custom value doesn't implement `Serializable` under native serializer | Identify key/type; replace with primitives or safe DTO |
| `ClassNotFoundException` on restart | Class missing on new worker/runtime | Check classpath, package renames, serialization version |
| `InvalidClassException` | Incompatible Java serialized form / serial UID | Check `serialVersionUID`, migration/compatibility |
| JSON parse error | Switched serializer, schema changed, legacy JSON mismatch | Compare pre/post-deployment formats |
| Class trust/type mapping error | JSON serializer restricts types or maps wrongly | Allowlist only required trusted types; test round-trip |
| `ClassCastException` when opening reader | Deserialized type differs from code expectation | Standardize key types; parse/validate |
| `ExecutionContext` missing key | Bean renamed, `ItemStream` unregistered, old context lacks field | Provide sensible default or fail loudly |
| SQL length / LOB error | Serialized context too large or schema mismatch | Measure bytes; check DB schema/encoding |
| Fast initially, slows down over time | Context grows unboundedly or metadata updated too often | Shrink state; measure DAO/DB I/O |
| First run succeeds, restart fails | Class/serializer/reader name changed | Add restart integration test after redeploy |
| Remote worker fails loading Step | Worker lacks compatible class/serializer | Align classpath/serializer contracts across JVMs |
| Context looks fine, output missing/duplicated | Flawed checkpoint logic, split transaction, mutating input | Reconcile commits and business keys |

**Never delete contexts automatically to “fix” deserialization errors** before assessing target data: deleting state can cause the job to re-read everything or skip portions that needed recovery.

## 16. Security and Sensitive Data in Serialized State

`JobRepository` is a high-value operational asset. Because contexts may contain URIs, tenants, watermarks, internal IDs, or sensitive metadata, you should:

- Restrict **read/write** permissions on `JobRepository` tables and backups.
- Never store passwords, private keys, access tokens, or unnecessary personal data.
- Never log raw serialized contents, even if they look like “meaningless” Base64 strings.
- Encrypt data at rest at the database/storage layer when required by your threat model.
- When using Java native deserialization, never allow an untrusted source to tamper with serialized contexts and trigger deserialization.
- When using JSON type metadata, restrict trusted types and avoid unrestricted polymorphic deserialization.
- Validate file paths/URIs retrieved from context before accessing them: stale or tampered contexts could point to unauthorized resources.
- Log structured fields with Job/Step IDs and key names; never print sensitive values into logs.

**`ExecutionContext` is not a secrets vault.** If a job needs credentials to open a data source, store a safe reference or fetch credentials from a secret manager/workload identity at runtime rather than serializing long-lived tokens into `JobRepository`.

## 17. Unit Testing: Round-Trips and Type Mismatches

### 17.1. Round-Trip with the Default Serializer

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.util.LinkedHashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.batch.core.repository.dao.DefaultExecutionContextSerializer;

class ExecutionContextSerializationTest {

    @Test
    void preservesSimpleCheckpointTypes() throws Exception {
        var serializer = new DefaultExecutionContextSerializer();
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("checkpoint.version", 1);
        state.put("checkpoint.nextId", 50_001L);
        state.put("input.snapshot", "B2026-11");

        var bytes = new ByteArrayOutputStream();
        serializer.serialize(state, bytes);

        var restored = serializer.deserialize(
                new ByteArrayInputStream(bytes.toByteArray()));

        assertEquals(state, restored);
        assertInstanceOf(Long.class, restored.get("checkpoint.nextId"));
        assertInstanceOf(Integer.class,
                restored.get("checkpoint.version"));
    }

    @Test
    void rejectsNonSerializableCustomValue() {
        var serializer = new DefaultExecutionContextSerializer();

        Map<String, Object> state = new LinkedHashMap<>();
        state.put("unsafe", new Object());

        assertThrows(Exception.class, () ->
                serializer.serialize(state, new ByteArrayOutputStream()));
    }
}
```

These tests only verify **the serializer API in a single JVM**. They do not prove `JobRepository` persisted state on commit, do not simulate a new worker's classpath, and do not test compatibility of a deployed release.

### 17.2. Cross-Version Compatibility Testing

Save a serialized context fixture **actually produced by the previous application version**, then run the new code to deserialize it and validate keys, types, and semantics:

```text
Fixture from old release:
  Spring Batch version = 5.x
  serializer format = DefaultExecutionContextSerializer
  schemaVersion = 1
  readerName = ordersReader
  snapshot = B2026-11

New release:
  Does deserialization succeed?
  Does the reader still recognize the checkpoint?
  Does the next item match the snapshot?
  Are previously committed outputs safe from erroneous replay?
```

Fixture data must be scrubbed of sensitive information. If the serializer changed, the test must run the proper migration reader rather than throwing the new serializer at legacy bytes and hoping for compatibility.

## 18. Integration Testing: Real Persistence and Restart

An end-to-end test requires a durable JDBC `JobRepository` and a representative data source. Never rely on passing the same in-RAM context object to conclude a checkpoint would survive a process crash.

### Core Scenario

1. Prepare 1,000 items with a fixed `batchId`/snapshot, each having a unique business key.
2. Run a Step with `chunk(100)` and a stateful reader.
3. Let chunks 1 and 2 commit; inject a writer failure while processing chunk 3.
4. Verify the output DB holds only committed results and context metadata reflects a recoverable checkpoint.
5. Shut down the entire process, boot a fresh JVM, and restart **the same `JobInstance`** using identical identifying `JobParameters`.
6. Verify the serializer deserializes state, `ItemStream.open()` receives the right position, and the job completes.
7. Reconcile outputs: no missing keys, no duplicated side effects, and accurate values.
8. Repeat the test after upgrading classes/schemas/serializers against a copy of metadata.

### Test Matrix

| Scenario | Injected Fault | Expected Outcome |
| --- | --- | --- |
| Primitive state | Store Integer, Long, String | Round-trip preserves exact types and values |
| Non-serializable custom object | Store arbitrary object | Fails on persist; never marks false completion |
| Oversized context | Store list of thousands of items | Surfaces metadata I/O or SQL limits |
| Serializer change | Write Base64, read directly as JSON | Fails predictably; clear migration/compatibility path |
| Package/class rename | Restart with different runtime | Test catches `ClassNotFound`/serialVersion error |
| Schema key change | New reader misses legacy key | Migration or fail-fast |
| Reader rollback | Writer fails after reading ahead of checkpoint | No uncommitted items lost |
| Output DB differs from repo DB | Crash at commit boundary | Idempotency/reconciliation handles replay |
| Multi-threaded Step | Later chunk commits before earlier chunk | Detects position-checkpoint corruption |
| Local partitioning | Worker A commits, B fails | Isolated contexts; B restarts on right range |
| Remote partitioning | Worker runtime differs in version | Context deserializes cleanly on worker |
| Remote chunking | Worker commits, manager drops reply | Manager checkpoint + writer dedupe stay accurate |
| Mutating source data | Modify input snapshot then restart | Blocks blind run or enforces controlled procedure |
| Real process crash | Kill JVM mid-chunk | Recovers from durable metadata |
| Metadata SQL timeout | Prevents `JobRepository` update | Never treats RAM state as durable |

**Acceptance criteria:** not merely `JobExecution` reaching `COMPLETED`. Verify output key sets, valid record counts, business totals/values, and external side effects.

### Read-Only Investigation Query

```sql
SELECT se.STEP_EXECUTION_ID, se.STEP_NAME,
       se.STATUS, se.READ_COUNT, se.WRITE_COUNT,
       se.COMMIT_COUNT, se.ROLLBACK_COUNT,
       sec.SHORT_CONTEXT, sec.SERIALIZED_CONTEXT
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_STEP_EXECUTION_CONTEXT sec
  ON se.STEP_EXECUTION_ID = sec.STEP_EXECUTION_ID
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY se.STEP_EXECUTION_ID;
```

While inspecting the DB, never manually edit `SERIALIZED_CONTEXT`, `STATUS`, or `STEP_EXECUTION_ID` to “patch” metadata. For migrations, take backups, use validated migration scripts, and respect `JobRepository` invariants.

## 19. Metrics and Tuning for JobRepository

| Metric | Meaning | Action on Anomaly |
| --- | --- | --- |
| Serialized context bytes | State size per Step/Job | Shrink payload; use URIs/snapshot IDs |
| Serialize/deserialize latency | CPU/GC, type conversion | Prefer simple types; optimize serializer |
| `JobRepository` update duration | Time spent persisting checkpoints | Check DB I/O/locks, job/partition counts |
| Context DB row / LOB growth | Storage and backup footprint | Apply compliant retention/archival policy |
| Chunk commits per second | Metadata update pressure | Tune chunk size while preserving correctness |
| Partition count / active workers | Total concurrent metadata writers | Cap concurrency; measure contention |
| Restart failures by cause | Serializer/schema/input mismatches | Enforce compatibility tests and rollout gates |
| DB lock/pool waits | Repository saturation | Tune connection pool; reduce metadata write load |
| Output reconciliation errors | Missing/duplicate keys, wrong values | Fix checkpointing/idempotency before tuning throughput |

If scaling from 4 to 64 workers turns `JobRepository` into a bottleneck, adding even more workers can **slow the job down** due to transaction contention and serialization overhead. Never size concurrency by CPU cores alone; measure end-to-end **committed** items/sec and metadata latency.

### How Chunk Size Affects Persistence Frequency

Smaller chunks bound how much work is replayed after failure, yet demand more frequent commits and context updates. Larger chunks reduce update frequency while increasing transaction duration, RAM usage, and replay scope. Benchmark with a fixed snapshot and target database, measuring both throughput **and failure-recovery behavior**.

## 20. Runbook When Restart Fails Due to Context

1. **Gather facts:** `JobInstanceId`, `JobExecutionId`, `StepExecutionId`, `StepName`, partition name, application/Spring Batch version, and the initial deserialization exception.
2. **Identify the active serializer** and existing metadata format; never guess from dependency names alone.
3. **Inspect metadata safely:** context size, schema/version, involved classes/keys; avoid printing sensitive payloads.
4. **Compare the two deployments:** package/class renames, `serialVersionUID`, custom serializers, `ObjectMapper`/type trust, reader state shape.
5. **Verify the input snapshot** and key namespace; a context that deserializes cleanly yet binds to the wrong snapshot is still dangerous.
6. **Reconcile committed outputs** before altering checkpoints, especially when output and repository live on different resources.
7. **Select a recovery path:** finish the job on the previous runtime; run a controlled migration; or replay with an idempotent writer.
8. **Test the recovery procedure on a data copy**; never modify production metadata directly without a plan.
9. **Restart through supported mechanisms** and confirm the right Steps/partitions re-execute.
10. **Run final output reconciliation** and publish downstream only after business checks pass.

## 21. Common Anti-Patterns

| Anti-pattern | Consequence | Better Approach |
| --- | --- | --- |
| Storing full item lists in context | Slow serialization, bloated metadata | Store positions/snapshots/URIs |
| Storing beans, connections, threads, or file streams | Cannot deserialize on restart | Store resource descriptors; reopen at runtime |
| Storing secret tokens as Base64 | Exposed via DB/backups/logs | Secret manager + least privilege |
| Storing release-coupled domain objects | Class/schema incompatibility | Primitives + `schemaVersion` |
| Changing serializer right before restarting legacy jobs | Legacy contexts unreadable | Migration/compatibility plan |
| Assuming `serialVersionUID` is enough | Deserializes yet semantics break | Versioned schemas and migration logic |
| Mutating fields inside a mutable object without calling `put` | Dirty flag may miss changes | Immutable values, `putXxx` at checkpoints |
| Sharing generic key `position` across streams | Overwrites checkpoints | Distinct namespaces, stable names |
| Using `JobExecutionContext` for all workers | Races and clobbered state | Dedicated worker `StepExecutionContext` |
| Assuming `put(...)` means persisted | Crashes lose state | Follow `JobRepository` checkpoint lifecycle |
| Serializing a single checkpoint under out-of-order commits | Skipped items | Choose aligned architecture/checkpointing |
| Inferring DB serializer compatibility from message serializer | Restart metadata read fails | Test both contracts independently |
| Treating `commitCount` as guaranteed output correctness | Misses missing/duplicate/corrupted values | Business output reconciliation |
| Skipping deployment compatibility tests | Legacy jobs cannot restart | Fixtures and restart integration tests |
| Hand-editing serialized DB rows | Long-term metadata corruption | Tested, controlled migrations |

## 22. Production Checklist: Serializing Context Values

- [ ] Clearly separated `StepExecutionContext`, `JobExecutionContext`, and `JobParameters`.
- [ ] Documented the actual `JobRepository` serializer, library/version, and metadata schema.
- [ ] Context keys use stable namespaces; reader names never change arbitrarily across restarts.
- [ ] Values hold only required metadata, preferring primitives/strings.
- [ ] Zero large object graphs, connections, streams, executors, credentials, or secrets in context.
- [ ] Tested Java serialization/JSON compatibility and trusted-type policies.
- [ ] Defined `schemaVersion` for state maintained across releases.
- [ ] Never change serializers while restartable `JobInstance`s remain without a migration plan.
- [ ] `ItemStream.open/update/close` are registered and checkpoints occur at valid commit boundaries.
- [ ] Never mistake `ExecutionContext.put(...)` or dirty flags for durable persistence.
- [ ] Verified atomicity (or lack thereof) between `JobRepository` and output resources under real configuration.
- [ ] Writers are idempotent when restarts replay committed items/chunks.
- [ ] Multi-threaded Steps avoid single-pointer checkpoints unless commit ordering is proven.
- [ ] Partition contexts are isolated, with immutable partition mappings and source snapshots.
- [ ] Remote partition workers can read the exact context format/classes/schema when sharing a repository.
- [ ] Remote chunking keeps message serialization distinct from manager `ExecutionContext` serialization.
- [ ] Monitoring covers serialized state size, DAO latency, DB pool/locks, and retries.
- [ ] Tested with unit round-trip tests, cross-version fixture tests, and integration restart tests.
- [ ] Fault-tested deserialization errors, metadata update failures, output commits, and worker/JVM crashes.
- [ ] Runbooks and backups exist to recover contexts without violating data correctness.

## 23. Self-Assessment Questions and Exercises

1. Is calling `executionContext.putLong("position", 200)` sufficient to guarantee restarting from 200? What additional steps are required?
2. Why can serializing a `HashMap` succeed today yet fail after a new deployment?
3. What format/mechanism does `DefaultExecutionContextSerializer` use in Spring Batch 5.x? Is Base64 encryption?
4. If `JobRepository` holds Java/Base64 contexts and you switch to a JSON serializer, what happens on restart?
5. Is storing an `Order` object implementing `Serializable` safer than storing `orderId`/`snapshotId`? Why or why not?
6. When `serialVersionUID` stays unchanged yet the `position` field changes meaning, what bug arises?
7. When a context holds a mutable list and code only appends to that list, what risk does dirty tracking face?
8. A job runs 200 partitions and each context serializes to 100 KB; could the repository become a bottleneck? What should you measure to confirm?
9. Why can a multi-threaded Step committing chunk B before A restart incorrectly even when state bytes serialize flawlessly?
10. In remote partitioning, what happens if the manager stores a custom object whose class is absent on the worker JVM?
11. Contrast `JobRepository`'s `ExecutionContextSerializer` with the serializer used for `ChunkRequest` sent over Kafka.
12. If a serialized context stores a URL containing an access token, what security risks arise and what should replace it?
13. Build a v1/v2 fixture to test migrating checkpoints from `nextIndex` to `nextId`.
14. Design an integration test that kills the JVM after two committed chunks, upgrades the application, restarts the same `JobInstance`, and reconciles the output data.
15. When output lives in DB-B and metadata in DB-A, how do you handle the case where output commits yet the checkpoint fails to persist?

## Conclusion

**Serializing values in `ExecutionContext` is part of Spring Batch's recovery contract, not just converting objects into bytes or strings.** The serializer must preserve keys/values and remain compatible with restarting processes; `JobRepository` must persist state at proper lifecycle points; and readers, writers, and transactions must ensure checkpoints reflect committed progress. To scale Spring Batch safely, keep contexts small, use simple types with explicit schema versions, test deserialization across releases, lock down metadata access, and prove correctness through crash/restart tests and final data reconciliation.
