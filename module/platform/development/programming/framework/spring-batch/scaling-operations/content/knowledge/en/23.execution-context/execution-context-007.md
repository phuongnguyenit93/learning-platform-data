# Context Compatibility When Upgrading Spring Batch

A Spring Batch job that has run reliably for months can fail immediately after deploying a new version, even when the source data has not changed at all. Sometimes the root cause is not in the processor or SQL, but in the **`ExecutionContext` persisted by the previous version**: a class no longer exists, the serializer changed format, a reader was renamed, a checkpoint key changed type, or the interpretation of the read position shifted.

Even more dangerously, there are cases where **deserialization succeeds yet recovery restores the wrong semantics**. For example, the old version saved `position=2500` as *sequential count of records read*, while the new version interprets `position` as *ID of the last committed record*. No exception is guaranteed to be thrown, yet the job can silently skip or duplicate data after restart.

This lesson belongs to the **ExecutionContext** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. Within scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed processing models, the requirement is not only speed, but also **recoverability after failures, thread safety, data preservation, and safe operations across upgrades**. Therefore, context compatibility must be treated as a **durable data contract**, not an internal implementation detail.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **serialization format compatibility**, **Java type compatibility**, **key schema compatibility**, and **checkpoint semantic compatibility**.
- Understand the `ItemStream.update → ExecutionContextSerializer → JobRepository → ItemStream.open` path across restarts.
- Assess risks when upgrading Spring Batch/Spring Boot/JDK, changing readers, renaming Steps, changing `JobRepository` configurations, or changing partitioning algorithms.
- Design state with **`schemaVersion`**, simple values, stable namespaces, and controlled migration mechanisms.
- Write tests that read legacy contexts with new code, post-deployment restart tests, and deployment-rollback tests.
- Choose a rollout strategy: **draining old jobs before upgrading**, dual-version compatibility, verified metadata migration, or idempotent business replay.
- Establish a runbook when legacy jobs cannot recover after software changes.

## 2. Why Can ExecutionContext Be Long-Lived Data?

`ExecutionContext` is a key–value collection managed by Spring Batch at the **`JobExecution`** or **`StepExecution`** level. Information commonly stored includes:

- Current position of a `FlatFileItemReader` or `JdbcPagingItemReader`.
- Offsets, read counts, seek keys, or `ItemStream` state metadata.
- `startId`, `endId`, `bucketId`, tenant, or file assigned to a worker partition.
- `snapshotId`/manifest version to ensure the same dataset is read upon restart.
- References to a prior Step's outputs for a downstream Step to consume.

When chunks commit under the framework lifecycle, the context may be persisted to `JobRepository`. A `JobInstance` that ended as `FAILED` or `STOPPED` today might be restarted days later, after application binaries, dependencies, or data structures have changed.

```mermaid
flowchart LR
    V1["Application v1"] --> S1["ItemStream.update\nExecutionContext v1"]
    S1 --> J[("JobRepository\nserialized context")]
    J --> N["Deploy Application v2"]
    N --> D2["Deserialize context v1"]
    D2 --> L2["ItemStream.open\nv2 state-reading logic"]
    L2 --> O["Accurate recovery?\nNo missing/duplicate data"]
```

**Compatibility at deserialization alone is not enough.** Even when `D2` succeeds, `L2` can still misinterpret values or resume against a different input dataset.

### ExecutionContext Is Not JobParameters

| Data Category | Scope | Example | Upgrade Risk |
| --- | --- | --- | --- |
| `JobParameters` | Inputs and `JobInstance` identity via identifying parameters | `batchId`, data date, snapshot ID | Changing identifying flags/job name can alter `JobInstance` identity |
| `JobExecutionContext` | State shared within a `JobExecution` | File manifest from a prior Step | Renaming keys/types can break downstream Steps |
| **`StepExecutionContext`** | State of a `StepExecution`, typically holding checkpoints | Reader position, range/bucket | Changing reader, seek algorithm, or transactions can break restarts |
| Output data | Databases/APIs/files/brokers outside the framework | Written orders | Restarts can write duplicates if state/output are not atomic |

## 3. Four Layers of Compatibility to Check Independently

Do not ask vaguely “is the context compatible?”—break it down into these four layers.

| Layer | What Must Be Immutable or Migrated | Failure Example |
| --- | --- | --- |
| **1. Physical format** | Byte/string encoding and `ExecutionContextSerializer` | DB stores Base64 Java serialization, but new runtime only reads JSON |
| **2. Types and classes** | `Integer`/`Long`/`String`, class names, classloaders, `serialVersionUID` | Object from an old package can no longer load |
| **3. Key schema** | Key names, namespaces, data types, required/optional flags | `reader.current.count` renamed to `reader.position` |
| **4. Semantics and data source** | Offset vs. ID, inclusive/exclusive bounds, sort order, snapshot, partition mapping | Still reads `2500`, yet starts at the wrong record |

There is also an independent infrastructure layer: **`JobRepository` schema compatibility**. Upgrading Spring Batch versions may require SQL migrations and metadata table/column updates. Database schema compatibility **does not automatically guarantee** serialized context compatibility, or vice versa.

### Three Questions Before Allowing a Restart

1. **Can it be read?** Can the new runtime deserialize the stored bytes?
2. **Is it understood accurately?** Do the new reader/processor interpret the legacy keys, types, and meanings properly?
3. **Is re-running safe?** Given already-committed outputs, the input snapshot, and real transactions, will the job skip, duplicate, or overwrite data?

An upgrade should only be deemed restart-compatible once all three are backed by test evidence.

## 4. State Write and Read Lifecycle Across Versions

For a reader implementing `ItemStream`, a typical chunk cycle includes these milestones:

```mermaid
sequenceDiagram
    participant R as ItemStreamReader v1
    participant C as StepExecutionContext
    participant JR as JobRepository
    participant DB as Database
    participant U as Application v2
    R->>R: read/process/write chunk
    R->>C: update(context) at checkpoint
    C->>JR: Serialize + persist per lifecycle
    JR->>DB: Commit metadata per configuration
    Note over JR,DB: Output DB may live on another resource
    R-xU: JVM stops or deployment replaces it
    U->>JR: Read legacy StepExecution/context
    JR-->>U: Deserialize serialized state
    U->>U: Validate schema version + snapshot
    U->>U: ItemStream.open(context)
    U->>U: Resume from safe position
```

**Calling `context.put(...)` alone does not persist state.** It mutates the in-memory map; durability depends on `JobRepository` updates and committed transactions. If a reader records the wrong offset prior to commit, even a flawless serializer will only persist **a wrong state**.

Moreover, when `JobRepository` and the output database use two separate local transactions, a failure window exists where output commits yet metadata fails to record it. Restarts must then tolerate reprocessing via **idempotency and reconciliation**.

## 5. Real-World Scenario: v1 Fails, v2 Is Deployed

Suppose Job `importOrders` processes snapshot `B2026-11`, where each input yields one output and the writer uses unique key `(batch_id, order_id)`.

```text
T0: Application v1 launches JobInstance #41
    JobExecution #1501, StepExecution #7001
    Reader state: ordersReader.current.count = 2000

T1: v1 commits 20 chunks of 100 items each
T2: chunk #21 fails; Step FAILED, final context persisted

T3: Application v2 is deployed
    - switched JdbcCursorItemReader to JdbcPagingItemReader
    - renamed name("ordersReader") to name("ordersPagingReader")
    - changed sort order / predicate

T4: Restart the same JobInstance #41
    JobExecution #1510, new StepExecution
    v2 reads old context but cannot find the new reader key
```

Risks at T4: the reader may restart from the beginning, or crash on a missing key. If the writer is not idempotent, outputs are duplicated. If the new seek logic assumes a differently defined position, items can be skipped.

**Never “fix” this by blindly defaulting reader position = 2000 in all cases.** The legacy cursor's count `2000` does not necessarily correspond to page offset `2000`, nor to an ID. You must analyze the exact contracts of both readers and the input snapshot.

## 6. Format Compatibility: ExecutionContextSerializer

`ExecutionContextSerializer` converts the context map into a storable format and reads it back from `JobRepository`. In the Spring Batch 5.x family, `DefaultExecutionContextSerializer` uses Java object serialization and commonly yields a Base64 representation in JDBC metadata. Some applications use a JSON serializer such as `Jackson2ExecutionContextStringSerializer` or a custom serializer.

**The actual format must be verified from the deployed configuration.** Never assume two apps use the same serializer simply because they share Spring Boot or the same major version.

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.repository.dao.DefaultExecutionContextSerializer;

public class ContextRoundTrip {
    public static void main(String[] args) throws Exception {
        var serializer = new DefaultExecutionContextSerializer();

        Map<String, Object> original = new LinkedHashMap<>();
        original.put("orders.reader.schemaVersion", 1);
        original.put("orders.reader.nextIndex", 2000L);
        original.put("input.snapshotId", "B2026-11");

        var output = new ByteArrayOutputStream();
        serializer.serialize(original, output);

        Map<String, Object> restored = serializer.deserialize(
                new ByteArrayInputStream(output.toByteArray()));

        if (!original.equals(restored)) {
            throw new IllegalStateException("Round-trip mismatch");
        }
    }
}
```

This example checks reading/writing simple types **within the same runtime**. It does not verify that a new version can deserialize bytes from an old deployment, nor that the reader interprets `nextIndex` accurately.

### Base64 Is Not a Stable Schema Standard

Base64 merely encodes bytes as text—**it does not encrypt secrets**. If Java serialization sits underneath, the new runtime still requires compatible Java classes and types. Switching to a JSON serializer can render legacy contexts unreadable unless compatibility or migration logic is added.

**Never switch serializers directly on a `JobRepository` with restartable jobs pending without a migration plan.** Even if two serializers both handle primitives in a fresh map, they cannot necessarily parse **previously persisted serialized representations**.

### Major Version Upgrade Warnings

When upgrading from one major/minor Spring Batch release to another, review release notes and migration guides **for the exact version pair** regarding:

- Default or optional serializer configurations.
- Framework reader/writer state Java types and keys.
- `JobRepository` schema, DAOs, and DDL migrations.
- `JobParameters` compatibility and identifying flags.
- Moved packages, changed public APIs, or removed classes.
- Job/Step builders and transaction manager configuration.

This lesson does not assume a newer release is compatible with every older release's metadata; **compatibility must be verified against real repository data**.

## 7. Java Class and Data Type Compatibility

An `ExecutionContext` can store serializable objects, yet that is usually far riskier than primitives/strings.

### Preferred Types

| Purpose | Recommended Value | Risk If Changed |
| --- | --- | --- |
| Read record count | `Integer`/`Long` consistent with reader | `getInt()` fails against an arbitrary `String` |
| Last committed ID | `Long` | 32-bit overflow if using `int` |
| Snapshot/version | `String` | Changing semantics from date to UUID can break lookups |
| Time watermark | ISO-8601 UTC string or explicit-unit epoch | Silently switching millis to seconds breaks filters |
| Status enum | Fixed string with mapping/validation | Renaming an enum constant breaks deserialization |
| Partition config | Primitive `startId`/`endId`/`bucketCount` | Changing exclusive to inclusive causes overlap |
| Input file | URI + checksum/snapshot | Local paths do not exist on other workers |

With native Java serialization, renaming/moving a class, deleting it, or altering its serialized form causes `ClassNotFoundException`/`InvalidClassException`. `serialVersionUID` partially governs technical serialization compatibility, **but never verifies business compatibility**.

### Anti-Pattern: Storing Whole Entities

```java
// May contain lazy proxies, changing fields, circular references,
// PII, and a release-coupled serialized form.
executionContext.put("lastOrder", orderJpaEntity);
```

Replace with minimal data:

```java
executionContext.putLong("orders.reader.resumeAfterId", 50000L);
executionContext.putString("input.snapshotId", "B2026-11");
executionContext.putInt("orders.reader.schemaVersion", 2);
```

Even with a `Long`, its **unit and meaning** must remain stable. Saving `50000` alone doesn't tell you whether it is the last committed ID, a row index, or a next-key without an explicit contract.

## 8. Key Schema: Namespaces, Reader Names, and Precedence

`ItemStream` components commonly use the reader/writer name to construct key namespaces in the context. Renaming a bean/reader or switching reader implementations can prevent the new runtime from finding legacy state.

Example before upgrade:

```java
new JdbcCursorItemReaderBuilder<Order>()
        .name("ordersReader")
        .saveState(true)
        // dataSource, sql, rowMapper...
        .build();
```

After upgrade:

```java
new JdbcPagingItemReaderBuilder<Order>()
        .name("ordersPagingReader")
        .saveState(true)
        // dataSource, paging query, sort key, rowMapper...
        .build();
```

**Two different readers do not inherently share checkpoint keys or resume algorithms**, even if both configure `saveState(true)`. Changing the reader implementation is a **checkpoint protocol change**, not merely an SQL optimization.

| Change | Potential Issue | Remedy |
| --- | --- | --- |
| `reader.name` changed | Legacy keys not found | Keep name when contract truly matches, or migrate |
| `StepName` changed | Framework may treat it as a different Step on restart | Keep logical Step name or plan a new `JobInstance` |
| `ExecutionContext` key changed | New reader falls back to wrong default | Versioning + legacy read path |
| Same key name, different type | `ClassCastException` / parse failure | Validate types + explicit conversion |
| Same key name, different meaning | Silent skipped or duplicate items | Bump `schemaVersion`; verified migration |
| Stream registration/call order changed | State overwritten or updated differently | Separate namespaces and run integration tests |

**Never rely on internal keys of built-in readers without checking the exact version contract and implementation.** If you need an implementation-independent checkpoint, build a reader/adapter with its own tested state protocol and upgrade plan.

### Key Namespaces Should Stay Stable

```text
orders.reader.schemaVersion
orders.reader.resumeAfterId
orders.reader.snapshotId

customers.reader.schemaVersion
customers.reader.resumeAfterId
customers.reader.snapshotId
```

Two streams sharing the same `StepExecutionContext` must never both use a generic key like `position`.

## 9. Semantic Compatibility: “Readable” Can Still Mean “Misread”

Suppose v1 saved:

```text
orders.reader.schemaVersion = 1
orders.reader.current.count = 2000
# Meaning: the first 2000 items in the ordered list have committed.
```

v2 uses:

```text
orders.reader.schemaVersion = 2
orders.reader.resumeAfterId = 2000
# Meaning: continue reading WHERE id > 2000.
```

If source IDs are `10001, 10003, 10007, ...`, passing `2000` from v1 into v2's `resumeAfterId` makes the reader **resume from the wrong place**. If new records were inserted mid-table, even converting an offset to an ID using the current table can still be wrong.

### When Is Conversion Valid?

You must have enough facts to prove:

1. v1's source snapshot still exists unchanged.
2. v1's ordering was deterministic with a unique tie-breaker.
3. There is an exact mapping from **legacy offset → new resume key**.
4. Output commits/rollbacks at checkpoint time aligned with v1's position.
5. No filter/skip/aggregation alters what the checkpoint represents.

If any proof is missing, **fail fast and pick a safer recovery strategy** rather than guessing silently.

### Inclusive/Exclusive Boundaries

With range `[startId, endId)`, an ID equal to `endId` belongs to the next partition. If a new version changes the query to `BETWEEN startId AND endId` (inclusive on both ends), adjacent ranges will double-read boundary IDs. An unchanged serialized context cannot save correctness.

Similarly, changing a hash function, key normalization, charset, or `bucketCount` moves records across partitions even if the name `bucket-003` stays identical.

## 10. Designing a Versioned Checkpoint Schema

You can reduce risk by storing **state with explicit names, types, and meanings**, along with a version and snapshot ID.

### Schema v1

```text
orders.reader.schemaVersion = 1
orders.reader.lastCommittedId = 50000
orders.reader.snapshotId = B2026-11

Semantics: items with id <= 50000 completed at a commit boundary;
the reader queries id > lastCommittedId next.
```

### Schema v2

```text
orders.reader.schemaVersion = 2
orders.reader.resumeAfterId = 50000
orders.reader.snapshotId = B2026-11
orders.reader.sortVersion = 1

Semantics: id is a unique monotonic sort key, querying id > resumeAfterId;
sortVersion=1 uses the same comparator and collation.
```

In this specific case, `lastCommittedId` and `resumeAfterId` **can convert by copying the number** once you prove identical semantics, immutable input snapshot, and stable sort order. That is fundamentally different from converting an `offset` to an `ID` in section 9.

**Migration rule:** never rely solely on similar field names; prove both values denote the exact same processing boundary.

## 11. Java: Reading Two State Versions Under Control

This helper example applies to an application-managed `ExecutionContext`; do not meddle directly with private keys owned by Spring Batch's built-in readers. The goal is reading both v1 and v2, then **writing v2 at valid checkpoints**.

```java
import java.util.Objects;
import org.springframework.batch.item.ExecutionContext;

public final class OrdersCheckpointCodec {
    private static final String VERSION =
            "orders.reader.schemaVersion";
    private static final String OLD_LAST =
            "orders.reader.lastCommittedId";
    private static final String NEXT_AFTER =
            "orders.reader.resumeAfterId";
    private static final String SNAPSHOT =
            "orders.reader.snapshotId";
    private static final String SORT_VERSION =
            "orders.reader.sortVersion";

    public record State(
            long resumeAfterId,
            String snapshotId,
            int schemaVersion) {}

    public State read(
            ExecutionContext ctx, String expectedSnapshot) {
        Objects.requireNonNull(ctx);
        Objects.requireNonNull(expectedSnapshot);

        if (!ctx.containsKey(VERSION)) {
            // Truly fresh context: do not blindly treat as v1.
            if (!ctx.containsKey(OLD_LAST)
                    && !ctx.containsKey(NEXT_AFTER)) {
                return new State(0L, expectedSnapshot, 2);
            }
            throw new IllegalStateException(
                    "Checkpoint exists without schemaVersion");
        }

        int version = ctx.getInt(VERSION);
        String savedSnapshot = ctx.getString(SNAPSHOT);
        if (!expectedSnapshot.equals(savedSnapshot)) {
            throw new IllegalStateException(
                    "Unexpected checkpoint input snapshot");
        }

        if (version == 1) {
            if (!ctx.containsKey(OLD_LAST)) {
                throw new IllegalStateException(
                        "Missing v1 committed key");
            }
            // ONLY valid when v1 lastCommittedId and v2 resumeAfterId
            // use the same ID key and the same id > ... rule.
            long lastCommittedId = ctx.getLong(OLD_LAST);
            return new State(lastCommittedId, savedSnapshot, 1);
        }

        if (version == 2) {
            if (!ctx.containsKey(NEXT_AFTER)
                    || !ctx.containsKey(SORT_VERSION)
                    || ctx.getInt(SORT_VERSION) != 1) {
                throw new IllegalStateException(
                        "Invalid v2 checkpoint schema");
            }
            return new State(
                    ctx.getLong(NEXT_AFTER), savedSnapshot, 2);
        }

        throw new IllegalStateException(
                "Unsupported checkpoint version: " + version);
    }

    public void writeV2(
            ExecutionContext ctx,
            long lastSafelyCommittedId,
            String snapshotId) {
        if (lastSafelyCommittedId < 0
                || snapshotId == null || snapshotId.isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid checkpoint state");
        }
        ctx.putInt(VERSION, 2);
        ctx.putLong(NEXT_AFTER, lastSafelyCommittedId);
        ctx.putString(SNAPSHOT, snapshotId);
        ctx.putInt(SORT_VERSION, 1);
        // Keeping or deleting legacy keys must follow rollout/rollback policy.
    }
}
```

**Reading the code in context:**

- `State` is restored across the two published schemas; any unknown version must **fail loudly**.
- Missing `schemaVersion` alongside existing state keys is an indeterminate state; never treat it as a fresh job to start from the beginning.
- `expectedSnapshot` is checked to prevent reusing a checkpoint from another dataset.
- The v1 → v2 branch holds **only under the identical-ID contract** documented in the comment; if v1 stored a row index, a different migration is mandatory.
- `writeV2(...)` is a **state encoder**; invoke it strictly from a valid checkpoint lifecycle such as `ItemStream.update(...)`, never after every item with ad-hoc persistence.
- In this example, `0L` acts as the **fresh-job sentinel**, assuming valid IDs start at 1. If the source allows negative or zero IDs, design a different initial marker.

### Do Not Use This Helper to “Mark Committed State” Prematurely

In a typical reader, `read()` may advance into items not yet committed. When `ItemStream.update(...)` is invoked at a checkpoint, the implementation must guarantee state reflects the committable chunk boundary and respects rollbacks. In a multi-threaded Step with out-of-order chunk commits, a single pointer **is not automatically safe**.

The snippet below illustrates only the integration points, not a standalone reader:

```java
@Override
public void open(ExecutionContext ctx) {
    var state = codec.read(ctx, snapshotId);
    this.resumeAfterId = state.resumeAfterId();
    // Reopen reader with a query using a deterministic sort key.
}

@Override
public void update(ExecutionContext ctx) {
    // Use only the position properly defined by the reader
    // for the checkpoint of the committing chunk.
    codec.writeV2(ctx, nextCommitSafeBoundary, snapshotId);
}
```

The reader must also implement `read()`, cursor/resource management, and `close()` per the `ItemStream` contract. `nextCommitSafeBoundary` here is a placeholder variable, **not a field provided by Spring Batch**. Do not infer from it that the `update` callback automatically computes valid transaction boundaries for every custom reader.

## 12. Testing the Codec and Schema Constraints

### Unit Test: Reading v1 and Writing v2

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.batch.item.ExecutionContext;

class OrdersCheckpointCodecTest {
    private final OrdersCheckpointCodec codec =
            new OrdersCheckpointCodec();

    @Test
    void readsLegacyCommittedIdOnlyWithMatchingSnapshot() {
        var old = new ExecutionContext();
        old.putInt("orders.reader.schemaVersion", 1);
        old.putLong("orders.reader.lastCommittedId", 50000L);
        old.putString("orders.reader.snapshotId", "B2026-11");

        var state = codec.read(old, "B2026-11");
        assertEquals(50000L, state.resumeAfterId());
        assertEquals(1, state.schemaVersion());

        assertThrows(IllegalStateException.class,
                () -> codec.read(old, "B2026-12"));
    }

    @Test
    void writesNewSchemaWithExplicitSortVersion() {
        var context = new ExecutionContext();
        codec.writeV2(context, 50000L, "B2026-11");

        var restored = codec.read(context, "B2026-11");
        assertEquals(50000L, restored.resumeAfterId());
        assertEquals(2, restored.schemaVersion());
        assertEquals(1,
                context.getInt("orders.reader.sortVersion"));
    }

    @Test
    void doesNotAssumeUnknownStateIsFresh() {
        var context = new ExecutionContext();
        context.putLong("orders.reader.lastCommittedId", 15L);

        assertThrows(IllegalStateException.class,
                () -> codec.read(context, "B2026-11"));
    }
}
```

**Test scope:** validates schema logic in RAM; does not yet test `ExecutionContextSerializer`, `JobRepository`, or restarts after a process crash.

### Unit Test: Serializing/Deserializing State Data

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.util.LinkedHashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.batch.core.repository.dao.DefaultExecutionContextSerializer;

class PersistedContextCompatibilityTest {

    @Test
    void simpleValuesSurviveSerialization() throws Exception {
        var serializer = new DefaultExecutionContextSerializer();
        Map<String, Object> v1 = new LinkedHashMap<>();
        v1.put("orders.reader.schemaVersion", 1);
        v1.put("orders.reader.lastCommittedId", 50000L);
        v1.put("orders.reader.snapshotId", "B2026-11");

        var buffer = new ByteArrayOutputStream();
        serializer.serialize(v1, buffer);

        var restored = serializer.deserialize(
                new ByteArrayInputStream(buffer.toByteArray()));

        assertEquals(v1, restored);
        assertEquals(Long.class,
                restored.get("orders.reader.lastCommittedId")
                        .getClass());
    }
}
```

To test a **real upgrade**, fixture bytes must be generated **by the old binary**, stored under version control, and read **by the new binary**. Having the same code version serialize and deserialize only proves internal round-tripping, not backward compatibility.

## 13. Compatibility Testing Against Real JobRepository Data

The most important test does not invoke the serializer in isolation, but **restarts a `JobInstance`** against committed metadata produced by the older release.

### Steps

1. Run **v1** on an immutable snapshot `B2026-11` with `chunk(100)`.
2. Allow 2–3 chunks to commit, then inject a failure into the next chunk (or stop at a supported point).
3. Record `JobInstanceId`, `JobExecutionId`, `StepExecutionId`, reader/Step names, and persisted context metadata.
4. Create a **copy** of `JobRepository` and the output DB, keeping the matching source dataset version intact.
5. Start **v2** with the intended schema/migrations and serializer configuration.
6. Restart **the same `JobInstance`** via supported `JobOperator`/`JobLauncher` APIs—never create a new `JobInstance` with random parameters.
7. Confirm v2 reads the legacy context accurately, processes only the remaining slice, and causes zero duplicate business effects.
8. Reconcile key sets, totals, and external side effects; also test deployment rollback if required.
9. Test v1 and v2 coexisting in distributed topologies (if rolling out worker-by-worker).

### Minimum Compatibility Matrix

| Fixture / Scenario | Test Case | Passing Criteria |
| --- | --- | --- |
| v1 primitive context → v2 | Deserialization + schema logic | Exact types and semantics |
| v1 custom `Serializable` → v2 | Classpath/UID compatibility | Readable or controlled migration |
| v1 JSON → v2 Java serializer | Raw metadata fixture | No blind deploy; dual-reader/migration present |
| v1 key names → v2 key names | Reader `open` test | Resumes at exact next item |
| v1 reader → different v2 reader type | Restart after commit | Zero missing/duplicate items despite contract change |
| v1 `StepName` → v2 `StepName` | Restart `JobInstance` | Old Step recognized properly; no erroneous rerun |
| v1 range/bucket → v2 changes grid size | Partition mapping test | Same logical work still maps to exact data |
| v1 snapshot → different v2 snapshot | Reader open validation | Fails fast on input contract violation |
| Manager v2, worker v1 | Remote partitioning handshake | Both interpret context/payload consistently |
| Manager v1, worker v2 | Remote partitioning handshake | No deserialization failure or wrong Step |
| Worker rolls back mid-chunk | Metadata + output DB | Checkpoint never advances past committed work |
| DB commits yet metadata fails to persist | Cross-resource crash | Safe replay via idempotency |
| Deploy v2, then roll back to v1 | Forward compatibility | v1 reads v2 state or planned rollback exists |

**Goal:** tests must verify **final output semantics**, not merely assert that the Step reached `COMPLETED`.

## 14. JobRepository Schema Must Also Be Upgraded Properly

`JobRepository` stores metadata tables: `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and the corresponding context tables. Upgrading Spring Batch versions may require database schema migrations tailored to the target version.

Example **read-only** query to inspect `StepExecution` contexts:

```sql
SELECT
    se.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    ctx.SHORT_CONTEXT,
    ctx.SERIALIZED_CONTEXT
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_STEP_EXECUTION_CONTEXT ctx
  ON ctx.STEP_EXECUTION_ID = se.STEP_EXECUTION_ID
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY se.STEP_EXECUTION_ID;
```

Actual schemas may vary in table prefixes, column types, `SHORT_CONTEXT` lengths, LOBs, or cross-version changes. Never guess DDL from a single guide; apply the official migration DDL for your exact Spring Batch version and database vendor.

### Two Independent Concerns

- **DDL migration succeeds**: new tables/columns/indexes match the framework.
- **Context deserializes and resumes accurately**: stored bytes and checkpoint semantics remain understood.

Running a DDL upgrade does not automatically convert JSON to Java serialization; switching serializers does not automatically fix renamed Steps or reader keys. Test both independently.

**Never hand-edit `SERIALIZED_CONTEXT` in production** to “unstick” a job without backups, a migration plan, and tests. A truncated or mistyped serialized value can permanently break restartability for the entire `JobInstance`.

## 15. Mixed-Version Deployments: Manager and Workers on Different Versions

Across multiple JVMs, rolling out workers gradually is realistic. Yet not every upgrade is safe when running **manager v2 with worker v1**, or vice versa.

### Remote Partitioning

Remote partitioning dispatches work to worker Steps; workers may load `StepExecution` and `ExecutionContext` via `JobRepository` depending on the transport implementation.

```mermaid
flowchart LR
    M["Manager v2\nPartitioner/splitter"] --> Q[("Broker")]
    Q --> W1["Worker v1"]
    Q --> W2["Worker v2"]
    W1 --> JR[("JobRepository\nserialized ExecutionContext")]
    W2 --> JR
    JR --> SRC["Snapshot/input"]
```

If manager v2 writes a v2 custom object into the context that worker v1 lacks the class or codec for, worker v1 will fail. If the manager changes `startId/endId` from `Long` to `String`, older workers may fail type checks. If `bucketCount`/hash version changes across restarts, workers may read overlapping slices even if deserialization succeeds.

**For safe rolling deployments**, adopt one of these strategies:

- Maintain a shared context contract readable by both v1 and v2.
- Pause dispatch, drain all v1 worker tasks, and only then switch formats.
- Version protocols/routing to segregate queues or worker pools by version.
- Defer migrations until no legacy workers need to read contexts.
- When necessary, retain legacy binaries to finish legacy `JobInstance`s.

### Remote Chunking

In typical remote chunking, **the manager owns the reader and checkpoint `ExecutionContext`**. Workers receive `ChunkRequest`/item payloads to process/write without inherently owning isolated worker `StepExecution`s like partitioning.

Thus, you need **two independent compatibility contracts**:

1. **Context in manager's `JobRepository`**: reader state, serializer, schema keys.
2. **Message schema/serializer between manager and workers**: `ChunkRequest`, item DTOs, headers/correlation, and `ChunkResponse`.

Being able to read `JobRepository` context **does not guarantee** worker v1 understands item DTOs sent by manager v2. Conversely, a working wire protocol does not prove legacy reader checkpoints can resume.

## 16. Is Changing the Partitioning Algorithm During an Upgrade Dangerous?

Yes. A worker context may store:

```text
partition.name = bucket-003
partition.bucketId = 3
partition.bucketCount = 8
partition.hashVersion = 1
input.snapshotId = B2026-11
```

If v2 changes `bucketCount` from 8 to 16 on restart, some items shift to different buckets. Because already-`COMPLETED` `StepExecution`s are skipped on restart, **data loss** can occur. The same name `bucket-003` no longer denotes the same item set once the hash function or `bucketCount` changes.

### Deployment Rules

- Keep `partitionName → logical input` immutable **within the same `JobInstance`**.
- `gridSize` may act as a Partitioner/handler hint, yet must never alter data slicing while old checkpoints exist.
- Persist `snapshotId`, `bucketCount`, hash algorithm/version, or range plans in durable metadata when needed.
- Introduce new partitioning strategies in a **new `JobInstance`** after settling legacy runs.
- If migrating inside an existing `JobInstance` is unavoidable, prove which items committed vs. didn't and apply migration/reconciliation rather than merely renaming keys.

### ID Ranges Carry Risks Too

A v1 Job splits `[1,1001)` and `[1001,2001)`. v2 merges them into `[1,2001)` while reusing one of the old partition names. If v1 already finished the first half, `JobRepository` may consider the legacy partition done while the expanded range's second half never ran. **Never infer completion of a new range from the `COMPLETED` status of an old range.**

## 17. Input Snapshots Must Be Pinned Across Upgrades

Even when Java code and context serializers stay untouched, mutating source data breaks checkpoint semantics.

| Source | Saved State | Dangerous Change |
| --- | --- | --- |
| CSV | Line number / byte offset | Inserting lines, changing encoding, changing delimiter |
| JDBC paging | Sort key / page position | Changing `ORDER BY`, inserting/deleting rows before offset |
| JDBC cursor | Logical cursor position | Changing query/filter; table no longer matches old snapshot |
| S3 / object storage | URI + line offset | Overwriting object at the same URI |
| Kafka / event stream | Topic / partition / offset | Retention expires old offsets, topic recreated, format changed |
| Hash bucket | Bucket ID / count / version | Changing hash function or normalization |

Exact state keys vary by reader. What matters is keeping **input identity + ordering + resume rules** reproducible.

### Safeguards

- Lock down input manifests, snapshots, and versions.
- Record checksums or object versions where appropriate.
- Never point jobs at mutable paths like `latest.csv` or un-watermarked queries.
- Define a **unique** sort order, especially for paging readers.
- When changing parsing/normalization rules, version the contract and test against old fixtures.
- When inputs cannot be kept immutable, rely on business idempotency/deduplication and explicit reconciliation rather than a bare offset.

## 18. Multi-Threaded Step: Compatible Format, Still Broken State

A single `StepExecution` running multiple chunk threads may share one `ExecutionContext` and stateful reader. Under out-of-order commits, a single pointer can advance past an uncommitted chunk.

```text
Chunk A: reads items 1..100, not yet committed.
Chunk B: reads items 101..200, commits first.
Context persists position = 200.
Chunk A rolls back; process crashes.
Restart begins at 201 => items 1..100 are skipped.
```

Even though v1 and v2 use **the same serializer and same keys**, this checkpoint is still invalid. `@StepScope` binds to `StepExecution`, not per thread. `synchronized read()` only serializes reads; it does not enforce commit ordering.

**When scaling up concurrency:**

- Never assume enabling `TaskExecutor` or raising thread counts is harmless to existing checkpoints.
- Test with out-of-order commits, rollbacks, and restarts.
- Prefer partitioning so each worker gets its own `StepExecution`/context, or use a key-based durable work queue.
- If disabling state persistence (`saveState(false)`), supply an alternative reread/idempotent-output strategy.
- Change concurrency architectures only for new `JobInstance`s or via a proven migration plan.

## 19. Upgrade and Recovery Strategies: Choosing by Risk

No single strategy fits every job.

| Strategy | When Appropriate | Advantages | Risks / Prerequisites |
| --- | --- | --- | --- |
| **Drain legacy jobs before deploy** | Few restartable jobs; maintenance window available | Simple; new code never reads old state | Needs sufficient drain time and zero pending runs |
| **Keep old binary/runtime to resume** | Legacy contexts hard to migrate | Preserves old implementation and serializer | Must maintain old runtime/security patches and source access |
| **Backward-compatible reader/codec** | Versioned schema, modest changes | v2 can read v1 state | Must test and maintain legacy code paths |
| **Dual-format reader** | Changing serializers/encodings | Reads both legacy and new metadata | Increases complexity; must distinguish formats reliably |
| **Offline metadata migration** | Finite contexts, fully understood schemas | Normalizes contexts prior to restart | Needs backups, proven mapping, and tested scripts |
| **Full replay with idempotent writer** | Immutable snapshot, duplicate-safe output | Avoids migrating fine-grained checkpoints | Can be costly; external side effects must be handled |
| **Create new `JobInstance`** | Fundamental logic/snapshot change | Isolates new outputs cleanly | Must handle partial outputs from old instance; not a true restart |

### Safe Default Strategy When Proof Is Lacking

1. Never deploy compatibility-breaking changes onto a `JobRepository` with restartable jobs pending.
2. Build a representative copy of metadata and inputs/outputs, and test v2 there first.
3. If v2 cannot read v1 contexts, finish jobs on v1 or execute a proven migration.
4. If replaying, reconcile already-committed outputs and enforce idempotency/compensation.
5. Publish downstream only after independent data verification passes.

## 20. Deployment Rollback Is Not Transaction Rollback

An easily missed hazard: **deploying v2 and then rolling the binary back to v1** does not guarantee v1 can read contexts just written by v2.

```mermaid
flowchart TD
    V1["v1 writes context schema 1"] --> U["Deploy v2"]
    U --> WR["v2 commits chunk\nand writes context schema 2"]
    WR --> R["Roll back binary to v1"]
    R --> Q{"Can v1 read schema 2?"}
    Q -- "Yes, tested" --> GO["Continue per runbook"]
    Q -- "No" --> STOP["Halt; use controlled migration/restore"]
```

Therefore, there are two directions of compatibility:

- **Backward compatibility:** v2 can read v1 contexts.
- **Forward compatibility:** v1 can read contexts written by v2.

A rollout strategy may only guarantee the first direction. If rolling back to v1 is mandatory, either keep writing the old format during a transition period or ensure v1 understands the new format. Never assume a new `schemaVersion` automatically makes old code compatible.

**Never roll back a `JobRepository` database by restoring an older snapshot while ignoring outputs committed afterward**, unless you have a reconciliation plan across both resources. Old metadata paired with new outputs triggers mass replays.

## 21. Designing a Verified Rollout

Release pipelines for changes affecting contexts should enforce explicit gates:

### Before Release

1. List restartable `JobInstance`s and affected Step names.
2. Confirm exact Spring Batch, Boot, JDK, serializer, repository schema, and reader implementations in use.
3. Inventory keys, types, and semantics of critical contexts, including worker partitions.
4. Capture representative serialized context fixtures, scrubbed of sensitive data.
5. Verify v2 has a compatibility/migration path for v1 data.
6. Test restarts, rollbacks, writer failures, mutating sources, and mixed-version remote setups.
7. Verify version/vendor-specific database migrations and rollback plans.

### During Release

1. Pause or limit launching new `JobInstance`s if changes are not backward-compatible.
2. Never let different worker versions write incompatible context formats into the same repository without compatibility guarantees.
3. Canary-test on a staging `JobInstance` carrying legacy metadata.
4. Monitor deserialization errors, `ItemStream.open` failures, `JobRepository` latency, and output reconciliation.
5. Widen rollout only once data correctness is verified.

### After Release

1. Track restart success vs. failure counts.
2. Reconcile restored checkpoints against source data and committed outputs.
3. Retain legacy recovery binaries/tools as long as needed.
4. Complete migrations or remove legacy code **only after zero old contexts remain to be read**.

## 22. Metrics and Logging to Detect Incompatibility

| Metric / Log | Value to Record | Alert |
| --- | --- | --- |
| `context_deserialize_failure` | Failure count by job/step/version | Spike immediately after deploy |
| `checkpoint_schema_version` | Distribution of state versions (low cardinality) | Legacy schemas still active before removing reader |
| `job_restart_failure` | Failed restart attempts | `JobInstance` stuck |
| `job_repository_update_duration` | p95/p99 metadata write latency | Oversized serializer/context causing bottlenecks |
| Serialized context bytes | Metadata payload size | Sudden jump after adding objects |
| `reader_open_failure` | Missing keys, type or snapshot mismatches | Broken reader contract |
| `partition_context_mismatch` | Unstable partition mappings | Risk of skipped/duplicate partitions |
| Output reconciliation errors | Missing/extra keys, wrong checksums/amounts | Risk of silent data corruption |
| Remote worker versions | Are manager/workers compatible? | Invalid mixed-version state |

Diagnostic logs should include `jobName`, `jobExecutionId`, `stepName`, `stepExecutionId`, and `checkpointSchemaVersion`. Never dump raw serialized contexts, tokens, or sensitive payloads into logs.

In high-cardinality metrics, avoid attaching `JobExecutionId`, `StepExecutionId`, or individual item IDs to every timer/counter. High-detail fields belong in structured logs and batch reports.

## 23. Runbook When Restart Fails After an Upgrade

1. **Halt dangerous automated actions**: do not spawn duplicate `JobInstance`s over the same inputs, do not delete contexts, and do not blindly replay.
2. **Pinpoint the error:** deserialization failure, missing class, type mismatch, missing key, changed Step name, reader opening at wrong position, or corrupted output.
3. **Record identities:** `JobInstanceId`/`JobExecutionId`/`StepExecutionId`, identifying `JobParameters`, snapshot, partition name, and binary versions.
4. **Inspect metadata safely:** determine the active serializer and serialized state before/after deploy; never hand-edit rows.
5. **Audit transactions/outputs:** what already committed? Is the output DB separate from `JobRepository`? Were external messages/API side effects triggered?
6. **Compare schemas/semantics:** keys, types, reader names, sort orders, hash/bucket/range logic, input snapshots.
7. **Pick a recovery path:** resume on v1, convert via verified code, migrate metadata, or run an idempotent replay.
8. **Test on a full copy** with matching inputs/outputs/metadata before touching production.
9. **Restart via supported Spring Batch APIs** once safety preconditions hold.
10. **Run final reconciliation:** key counts, checksums/business totals, and side effects; publish only after passing checks.

### Actions to Avoid

- Setting `STATUS=COMPLETED` in `BATCH_STEP_EXECUTION` manually to “skip the error”.
- Deleting serialized contexts and re-running without an idempotent writer.
- Converting offsets to IDs without an immutable snapshot and unique sort order.
- Changing `bucketCount`/ranges while keeping old partition names.
- Assuming `COMPLETED` means final outputs are accurate.
- Rolling back binaries without checking whether new code already wrote schema-v2 contexts.

## 24. Case Study: Still Readable, Yet Corrupted After Upgrade

**Context:** a job aggregates transactions by `accountId` across 8 hash buckets, with each worker owning an isolated `StepExecutionContext`. v1 computes `hash(accountId) % 8` and stores `bucketId=3`, `bucketCount=8`, and its positional checkpoint.

**v2 change:** an engineer wants to utilize 16 workers, directly modifies the formula to `hash(accountId) % 16`, and keeps the name `bucket-003` for one of the new slices. The serializer and Java types stay unchanged.

**What happens:** the framework may resume or skip `StepExecution`s based on legacy partition statuses. However, the set of accounts in bucket 3 out of 16 **differs** from bucket 3 out of 8. Unprocessed accounts can mistakenly fall under a `COMPLETED` partition and be skipped; other accounts get processed twice.

**Why didn't the serializer catch it?** `bucketId` is still an `Integer` and `bucketCount` can even be rewritten cleanly. The bug broke the **logical work → data subset invariant** by altering the partitioning plan of an in-flight `JobInstance`.

**Correct approach:**

- Keep the old `bucketCount` and hash algorithm when restarting the legacy `JobInstance`.
- Apply 16 buckets only to a new `JobInstance` with an independent snapshot/batch.
- To increase concurrency on an existing job, scale executor/handler capacity **without changing partition mappings** when the architecture permits.
- If the plan was already changed, reconcile outputs by business key, isolate missing/duplicate records, and execute an explicit recovery plan.

The lesson here is that **semantic compatibility matters just as much as byte compatibility**.

## 25. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| “Deserialization succeeded, so restart is safe” | Ordering, keys, snapshot, or commit boundaries can still be wrong |
| “Keeping the same key names is enough” | Key types or meanings can still drift |
| “Fixed `serialVersionUID` makes every upgrade safe” | Governs Java serialized form only, never business semantics |
| “Context is RAM-only, so new deploys don't care” | `JobRepository` persists contexts specifically for restarts |
| “Switching cursor reader to paging is just SQL tuning” | Reader checkpoint contracts can differ completely |
| “Matching DB schema is sufficient” | Serialized bytes or semantics can still be incompatible |
| “Rolling back code rolls back v2 contexts” | Old runtimes may fail to read schema-v2 state |
| “Just delete the context to restart from scratch” | Can lose progress and duplicate side effects |
| “Same partition name means same slice of work” | Data mapping also depends on range/hash/snapshot |
| “`@StepScope` creates one reader per thread” | Scoped per `StepExecution`; concurrency can share state |
| “Increasing grid size doesn't affect restarts” | Major impact if `Partitioner` alters mappings |
| “Context serializer protects DB/broker transactions” | No; transactions and idempotency are independent |
| “Unit round-trip tests are enough” | You need cross-version fixtures and restart integration tests |
| “Job `COMPLETED` means output is right” | Must verify business keys and checksums |

## 26. Production Checklist: Context Compatibility

- [ ] Identified **the exact serializer** actually writing `ExecutionContext`.
- [ ] Captured serialized state fixtures from the old release, not just new code.
- [ ] Tested that v2 deserializes v1 state and interprets types and semantics accurately.
- [ ] Every custom checkpoint carries an explicit `schemaVersion` and unknown-version guard.
- [ ] State uses primitives/strings, stable key namespaces, and avoids large domain objects.
- [ ] Never change reader names/types while ignoring legacy checkpoint contracts.
- [ ] Never arbitrarily alter `StepName` or identifying `JobParameters` on restartable `JobInstance`s.
- [ ] Input snapshots and sort/parse/query orders remain immutable for legacy `JobInstance`s.
- [ ] Partition names, range/bucket/hash algorithms, and metadata preserve identical meanings across restarts.
- [ ] Tested out-of-order commits when running multi-threaded Steps.
- [ ] Distinguished backward compatibility from forward compatibility when rolling back binaries.
- [ ] Planned version/vendor-specific `JobRepository` schema migrations separately from serializer migrations.
- [ ] Evaluated transaction topology between `JobRepository` and output DBs.
- [ ] Built idempotent writers and reconciliation for replays or uncertain commits.
- [ ] In remote partitioning, ensured manager and workers share context compatibility.
- [ ] In remote chunking, validated message protocols independently from manager reader contexts.
- [ ] Tested v1-to-v2 restarts against real repository metadata, not only unit tests.
- [ ] Prepared plans to retain old runtimes, migrate metadata, or replay offline for breaking changes.
- [ ] Prepared runbooks, backups, canary releases, and tested rollback strategies.
- [ ] Added metrics/logs for deserialization failures, schema mismatches, and data divergence.
- [ ] Never hand-edit production metadata or delete checkpoints to force jobs forward.
- [ ] Reconciled committed data before and after upgrades using business keys and checksums.

## 27. Questions and Hands-On Exercises

1. A `FAILED` `JobInstance` has an `ExecutionContext` saved by v1. Does v2 need the same `JobExecutionId` to restart? What changes and what stays the same?
2. What are the four compatibility layers of `ExecutionContext`? Give an example of how each layer can break independently.
3. If deserializing legacy Java/Base64 contexts with a new JSON serializer, what conditions are required to avoid failure?
4. A reader is renamed from `ordersReader` to `ordersPagingReader`. Why is having `saveState(true)` on both insufficient to prove compatibility?
5. v1 saved `current.count=2000`, while v2 needs `resumeAfterId`. Can you assign `2000` directly? When is migration permissible?
6. Why can keeping `serialVersionUID` constant while changing a field's semantics still lose data?
7. What risks arise from changing `bucketCount` from 8 to 16 while restarting the same `JobInstance`?
8. Why doesn't `@StepScope` automatically solve checkpointing in a multi-threaded Step?
9. A remote chunking manager upgrades to v2 while workers remain on v1: which two compatibility contracts must be tested?
10. `JobRepository` lives in DB-A and output in DB-B. When v2 crashes after output commit but before metadata commit, what conditions ensure a safe restart?
11. Design a **cross-version fixture test** taking real serialized context from v1, reading it in v2, and verifying semantic resume behavior.
12. If you must roll the application back to v1 after v2 already wrote schema-2 checkpoints, what strategy would you apply?
13. Write a test matrix covering a `FAILED` Job/Step, a `STOPPED` one, a `COMPLETED` partition, and a retryable partition during an upgrade.
14. In a CSV-reading job, lines are prepended to the file before restart. Can the serializer prevent reading from the wrong offset? What is the real solution?
15. Define the mandatory criteria before removing schema-1 context support code from production.

## Conclusion

**`ExecutionContext` compatibility across upgrades is not just whether the new version can read bytes written by the old version.** It is also whether it recovers **the right checkpoint, the right source dataset, the right logical partition, and the right set of committed outputs**. Treat state persisted in `JobRepository` as a versioned data contract; use stable key schemas, simple types, clear snapshot metadata, and proven migrations. For parallel or distributed Spring Batch workloads, ship changes only after testing **cross-version restarts, deployment rollbacks, fault injection, and end-to-end business output reconciliation**.
