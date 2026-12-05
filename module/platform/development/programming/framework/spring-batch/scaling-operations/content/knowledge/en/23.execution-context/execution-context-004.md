# Setting Worker Input Keys in Spring Batch Partitioning

## Learning Objectives

After this lesson, you will be able to:

- Explain that an **input key** identifies the data source assigned to a worker, not the partition name, business key, or checkpoint.
- Generate input keys in a `Partitioner` and place them into each partition's `StepExecutionContext`.
- Use `@StepScope` with `#{stepExecutionContext['inputKey']}` so a single reader configuration serves multiple workers without sharing a cursor.
- Design manifests and input keys that remain stable across retries/restarts of the same `JobInstance`, including when moving from local to remote partitioning.
- Configure a Spring Batch 5.x, Java 17 sample: partitioner, reader, writer, manager step, worker step, executor, and job.
- Verify coverage, disjointness, idempotency, transactions, key resolution, security, and performance when scaling large data workloads.

## 1. The Problem: One Worker Step, Multiple Input Sources

A daily job needs to import 8 million orders split into four shards. Writing four separate `Step` definitions with hardcoded paths or SQL queries quickly becomes unmaintainable. When scaling to 16 or 64 shards, adding more beans and managing restarts gets even harder.

Spring Batch lets a **manager step** create partitions. Each partition gets a separate **worker `StepExecution`** and its own **`ExecutionContext`**. The manager can put an `inputKey` attribute into that context, and the worker uses it to select the right source.

| Partition | `inputKey` Value | Dataset |
| --- | --- | --- |
| `partition0000` | `orders/2026-11-25/shard-0000` | Shard 0 |
| `partition0001` | `orders/2026-11-25/shard-0001` | Shard 1 |
| `partition0002` | `orders/2026-11-25/shard-0002` | Shard 2 |
| `partition0003` | `orders/2026-11-25/shard-0003` | Shard 3 |

Here, **`inputKey` is an application-defined attribute name**, not a reserved keyword mandated by Spring Batch. Developers may name it `fileName`, `tenantId`, or `rangeStart` and `rangeEnd`. The critical contract is that the manager writes the exact name, the worker reads the exact name, and both type and semantics remain unchanged across runs requiring recovery.

~~~mermaid
flowchart TD
    J["importOrdersJob(snapshotId)"] --> M["managerStep"]
    M --> P["Partitioner reads immutable manifest"]
    P --> C0["partition0000: inputKey shard-0000"]
    P --> C1["partition0001: inputKey shard-0001"]
    P --> C2["partition0002: inputKey shard-0002"]
    C0 --> W0["workerStep / StepScope reader"]
    C1 --> W1["workerStep / StepScope reader"]
    C2 --> W2["workerStep / StepScope reader"]
    W0 --> D["Target table / idempotent writer"]
    W1 --> D
    W2 --> D
~~~

**Desired outcome:** four workers share one reader/processor/writer definition, yet each worker sees only the data for its assigned input key. Whether one worker finishes faster or slower never alters another worker's input key.

## 2. Five Commonly Confused Key Types

| Concept | Example | Role |
| --- | --- | --- |
| **Identifying `JobParameter`** | `snapshotId=orders-2026-11-25` | Identifies the same `JobInstance` on restart |
| **Partition name** | `partition0002` | Identifies the worker `StepExecution` in metadata |
| **Input key** | `orders/2026-11-25/shard-0002` | Points to the data source/slice a worker must process |
| **Business key** | `(snapshotId, orderId)` | Identifies target records, preventing duplicate writes on replay |
| **Checkpoint key** | Internal `ItemStream` reader state | Remembers how far the reader has read within its input |

The partition name and input key do not have to match. An input key may contain a long path or manifest ID, while a partition name is typically short and stable.

**An input key is not a checkpoint.** `inputKey` answers “which shard is this worker reading?”, whereas the reader checkpoint answers “how far into that shard has it read?”. Overwriting `inputKey` with the last record position after every chunk breaks the assignment contract and can cause restarts to skip data.

For large Spring Batch workloads, you must also distinguish the **unit of assignment** from the **unit of writing**: a single input key may hold 500,000 orders, each with its own business key. The writer cannot assume that deduplicating by input key alone yields one record per order.

## 3. Which ExecutionContext Does the Input Key Belong To?

`Partitioner` returns:

~~~java
Map<String, ExecutionContext> partition(int gridSize);
~~~

Each entry in the map has a **partition name** and a **fresh `ExecutionContext`**. That context serves as the input parameters for the worker `StepExecution`.

~~~java
Map<String, ExecutionContext> partitions = new LinkedHashMap<>();

ExecutionContext a = new ExecutionContext();
a.putString("inputKey", "orders/2026-11-25/shard-0000");
partitions.put("partition0000", a);

ExecutionContext b = new ExecutionContext();
b.putString("inputKey", "orders/2026-11-25/shard-0001");
partitions.put("partition0001", b);
~~~

Because `a` and `b` are two distinct contexts, using the same key name `inputKey` does **not** overwrite values between workers.

Comparing scopes:

| Location | Characteristics | Should worker-specific input keys go here? |
| --- | --- | --- |
| `JobParameters` | Shared parameters, identifying or non-identifying | Not the primary place when each partition has a different input |
| `JobExecutionContext` | Job-execution-level context | Do not use as a concurrent dispatch map for all workers |
| Manager `StepExecutionContext` | Context of the manager step | Does not automatically replace individual worker contexts |
| **Worker `StepExecutionContext`** | Isolated per worker `StepExecution` | **Yes**, place `inputKey` and boundaries here |

Never reuse **the same `ExecutionContext` object** across multiple map entries while changing its input key in a loop; depending on how references are held, every partition may end up pointing to the last value.

### From Manager to Reader

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant P as Partitioner
    participant R as JobRepository
    participant W as Worker
    participant I as Reader
    M->>P: partition(gridSize)
    P-->>M: partitionName + EC[inputKey]
    M->>R: Create / manage StepExecution
    M->>W: Dispatch worker StepExecution
    W->>I: Instantiate bean in StepScope
    I->>I: Bind stepExecutionContext[inputKey]
    loop Chunk processing
      I-->>W: Read records belonging to shard
      W->>R: Persist checkpoint via ItemStream
    end
    W-->>M: Return status
~~~

`JobRepository` retains the metadata needed for recovery. In remote partitioning, workers may look up `StepExecution` by ID and query the repository per the framework protocol; never assume the entire context is always embedded verbatim inside the message.

## 4. Designing Stable and Recoverable Input Keys

A well-designed input key should satisfy these criteria:

1. **Precisely identifies one data slice** inside a snapshot. No two keys point to the same record unless business rules permit overlap.
2. **Sufficiently unique within `snapshotId`**; the same shard string may be reused across two snapshots if the composite contract `(snapshotId,inputKey)` is explicit.
3. **Preserves meaning on restart**: the same key must never point to newly overwritten data.
4. **Resolvable from any worker**: must not depend on heap memory, temporary local paths, or objects living only in the manager JVM.
5. **Small and easily serializable**: a String or ID; never embed payloads of millions of records.
6. **Verified for existence and version**: manifest, checksum, object version, or closed snapshot data.
7. **Contains no credentials** and cannot turn into an unvalidated arbitrary URL/path.
8. **Defined by a versioned contract** between manager and workers during rolling deployments.

### Choosing by Source Type

| Source | Suggested Key | Risk |
| --- | --- | --- |
| Shard-tagged DB table | `inputKey=orders/.../shard-0001` | Missing index forces full scans on every worker |
| One file per shard | `objectKey=orders/.../part-1.csv` | File modified in place; remote workers cannot see local paths |
| Partitioned by tenant | `tenantId=tenant-42` | One massive tenant or cross-tenant dependencies |
| Partitioned by ID | `startId`, `endExclusive` | Overlapping bounds or bounds shifting across restarts |
| Time window | `fromInclusive`, `toExclusive` | Timezones, late arrivals, inclusive boundary bugs |
| Multi-file group | `manifestGroupId=group-17` | File list changes on restart |

You do not have to force every input type into a single String. For numeric ranges, two typed numeric keys make boundary checks clearer. For files/objects, the input key acts as a **pointer**; for reproducibility, preserve the corresponding object version or manifest.

## 5. Data Example: Freezing the Manifest Before Running

Suppose PostgreSQL has a manifest table storing snapshot shards and a source record table. Each `order_id` belongs to only one shard within the same snapshot.

~~~sql
CREATE TABLE batch_input_manifest (
    snapshot_id VARCHAR(100) NOT NULL,
    shard_id    INTEGER      NOT NULL,
    input_key   VARCHAR(256) NOT NULL,
    PRIMARY KEY (snapshot_id, shard_id),
    UNIQUE (snapshot_id, input_key)
);

CREATE TABLE batch_input_order (
    snapshot_id VARCHAR(100) NOT NULL,
    input_key   VARCHAR(256) NOT NULL,
    order_id    BIGINT       NOT NULL,
    payload     TEXT         NOT NULL,
    PRIMARY KEY (snapshot_id, order_id),
    FOREIGN KEY (snapshot_id, input_key)
        REFERENCES batch_input_manifest(snapshot_id, input_key)
);

CREATE INDEX idx_batch_input_by_key
    ON batch_input_order(snapshot_id, input_key, order_id);

CREATE TABLE processed_order (
    snapshot_id VARCHAR(100) NOT NULL,
    order_id    BIGINT       NOT NULL,
    payload     TEXT         NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);
~~~

Illustrative manifest:

~~~sql
INSERT INTO batch_input_manifest(snapshot_id, shard_id, input_key)
VALUES
 ('orders-2026-11-25', 0, 'orders/2026-11-25/shard-0000'),
 ('orders-2026-11-25', 1, 'orders/2026-11-25/shard-0001'),
 ('orders-2026-11-25', 2, 'orders/2026-11-25/shard-0002'),
 ('orders-2026-11-25', 3, 'orders/2026-11-25/shard-0003');
~~~

Assume the source table has been populated and **snapshot-closed** before the manager runs. Loaded records must not move between shards, have payloads modified, or be deleted arbitrarily until all valid attempts of the `JobInstance` complete.

The `PRIMARY KEY(snapshot_id, order_id)` constraint guarantees an order belongs to at most one input key. The foreign key ensures keys exist in the manifest. Yet the schema alone does not prove the manager created a partition for **every** shard; you still need partitioner tests and output reconciliation.

If data across multiple tables must be frozen at the same point in time, define consistent snapshot isolation rather than relying merely on threads sharing the same `snapshotId` string.

## 6. Java 17, Spring Batch 5.x: End-to-End Configuration

The following example sets the input key in `Partitioner`, binds it in a `@StepScope` reader, and builds a local partitioning job. It assumes Spring Boot has already configured `JobRepository`, `DataSource`, `JdbcTemplate`, and `PlatformTransactionManager`. `snapshotId` is passed at launch time as an **identifying `JobParameter`**.

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

record InputShard(int shardId, String inputKey) {}
record OrderRow(String snapshotId, long orderId, String payload) {}

@Configuration
public class InputKeyPartitionConfiguration {

    @Bean("inputKeyPartitioner")
    @StepScope
    Partitioner inputKeyPartitioner(
            JdbcTemplate jdbc,
            @Value("#{jobParameters['snapshotId']}") String snapshotId) {

        if (snapshotId == null || snapshotId.isBlank()) {
            throw new IllegalArgumentException("Missing snapshotId");
        }

        return gridSize -> {
            if (gridSize <= 0) {
                throw new IllegalArgumentException("Invalid gridSize");
            }

            List<InputShard> shards = jdbc.query("""
                SELECT shard_id, input_key
                FROM batch_input_manifest
                WHERE snapshot_id = ?
                ORDER BY shard_id
                """,
                (rs, n) -> new InputShard(
                    rs.getInt("shard_id"), rs.getString("input_key")),
                snapshotId);

            if (shards.isEmpty()) {
                throw new IllegalStateException("Snapshot has no shards");
            }

            Map<String, ExecutionContext> partitions =
                    new LinkedHashMap<>();

            for (InputShard shard : shards) {
                if (shard.shardId() < 0
                        || shard.inputKey() == null
                        || shard.inputKey().isBlank()) {
                    throw new IllegalStateException("Invalid input shard");
                }

                // Shard ID in the manifest must remain immutable on restart.
                String name = String.format(
                        Locale.ROOT, "partition%04d", shard.shardId());

                ExecutionContext context = new ExecutionContext();
                context.putString("inputKey", shard.inputKey());
                partitions.put(name, context);
            }

            // Partition count follows the manifest; gridSize is only a hint.
            return partitions;
        };
    }

    @Bean("workerReader")
    @StepScope
    JdbcCursorItemReader<OrderRow> workerReader(
            DataSource dataSource,
            @Value("#{jobParameters['snapshotId']}") String snapshotId,
            @Value("#{stepExecutionContext['inputKey']}") String inputKey) {

        if (snapshotId == null || snapshotId.isBlank()
                || inputKey == null || inputKey.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing snapshotId or inputKey");
        }

        return new JdbcCursorItemReaderBuilder<OrderRow>()
                .name("workerReader")
                .dataSource(dataSource)
                .sql("""
                    SELECT order_id, payload
                    FROM batch_input_order
                    WHERE snapshot_id = ?
                      AND input_key = ?
                    ORDER BY order_id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setString(1, snapshotId);
                    ps.setString(2, inputKey);
                })
                .rowMapper((rs, n) -> new OrderRow(
                    snapshotId,
                    rs.getLong("order_id"),
                    rs.getString("payload")))
                .saveState(true)
                .build();
    }

    @Bean("workerWriter")
    ItemWriter<OrderRow> workerWriter(JdbcTemplate jdbc) {
        return chunk -> {
            for (OrderRow row : chunk) {
                jdbc.update("""
                    INSERT INTO processed_order(snapshot_id, order_id, payload)
                    VALUES (?, ?, ?)
                    ON CONFLICT (snapshot_id, order_id) DO UPDATE
                    SET payload = EXCLUDED.payload
                    WHERE processed_order.payload IS DISTINCT FROM
                          EXCLUDED.payload
                    """, row.snapshotId(), row.orderId(), row.payload());
            }
        };
    }

    @Bean("workerStep")
    Step workerStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("workerReader") JdbcCursorItemReader<OrderRow> reader,
            @Qualifier("workerWriter") ItemWriter<OrderRow> writer) {

        return new StepBuilder("workerStep", repository)
                .<OrderRow, OrderRow>chunk(200, transactionManager)
                .reader(reader)
                .writer(writer)
                .build();
    }

    @Bean("inputKeyExecutor")
    ThreadPoolTaskExecutor inputKeyExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("input-key-");
        executor.initialize();
        return executor;
    }

    @Bean("managerStep")
    Step managerStep(
            JobRepository repository,
            @Qualifier("workerStep") Step workerStep,
            @Qualifier("inputKeyPartitioner") Partitioner partitioner,
            @Qualifier("inputKeyExecutor") TaskExecutor executor) {

        return new StepBuilder("managerStep", repository)
                .partitioner("workerStep", partitioner)
                .step(workerStep)
                .gridSize(4)
                .taskExecutor(executor)
                .build();
    }

    @Bean("importOrdersJob")
    Job importOrdersJob(
            JobRepository repository,
            @Qualifier("managerStep") Step managerStep) {

        return new JobBuilder("importOrdersJob", repository)
                .start(managerStep)
                .build();
    }
}
~~~

### Steps in Passing the Input Key

1. The manager starts `managerStep` and invokes `inputKeyPartitioner`.
2. The partitioner reads shards for `snapshotId` from the manifest ordered by `ORDER BY shard_id`.
3. For each shard, it creates **one `ExecutionContext`** and calls `putString("inputKey", shard.inputKey())`.
4. Spring Batch creates/manages the `StepExecution` for `workerStep:partitionXXXX`.
5. When a worker step runs, the `@StepScope` reader bean is instantiated with the `inputKey` of **that specific partition**.
6. The reader uses the prepared statement `snapshot_id = ? AND input_key = ?` to read only its shard.
7. `JdbcCursorItemReader` reads in stable `order_id` order, while `ItemStream` persists progress to the worker's context.
8. The writer persists output keyed by business key `(snapshot_id,order_id)`; replaying the same snapshot produces no duplicate rows.
9. The manager aggregates worker statuses according to the configured flow/step transitions.

Because this lesson focuses on passing input keys, snapshot creation and post-manager reconciliation steps are omitted. In a real application, run the snapshot preparation/closing step **before** the manager, and publish results **after** the manager succeeds.

### Why Is `@StepScope` Essential?

If the reader were a singleton, all partitions could share **the same cursor/state**, even if they had different input keys. `@StepScope` instantiates the reader per `StepExecution`; in partitioning, each worker step execution owns its own reader and checkpoint.

`@StepScope` **does not mean `@ThreadScope`**. If an application runs multiple threads inside **the same `StepExecution`**, those threads can still reference the same step-scoped reader. That is a different thread-safety problem and is not solved by annotations alone.

The bean return type in the example is `JdbcCursorItemReader<OrderRow>`, a concrete type implementing `ItemStream`, enabling the framework to recognize its `open/update/close` lifecycle and checkpointing.

## 7. Input Key as a File, Object Key, or Group of Sources

The example above uses a DB table. Another application might pass a file key:

~~~text
snapshotId=orders-2026-11-25
inputKey=orders/2026-11-25/shard-0001.csv
~~~

The worker uses the input key to resolve a resource under an allowed prefix/bucket:

~~~text
StepExecutionContext[inputKey]
          ↓
Step-scoped resource resolver
          ↓
Versioned object / shared file / manifest group
          ↓
FlatFileItemReader or MultiResourceItemReader
          ↓
ItemProcessor / ItemWriter
~~~

| Source Type | Condition for Other Workers to Read | Restart Consideration |
| --- | --- | --- |
| Shared filesystem | Workers mount the same file at a valid path | Immutable file with stable offsets |
| Object storage | Appropriate bucket/key/version, IAM, and network | Keep object version/checksum |
| Multi-file manifest | Frozen file list in fixed order | Checkpoint includes file index and offset |
| Sharded DB table | Proper SQL predicate and key index | Immutable snapshot, unique `ORDER BY` |
| Time/range | Typed bounds, source supports filtering | Never shift bounds on restart |

Never use a manager's local path like `C:\temp\orders.csv` or `/tmp/orders.csv` as an input key and expect a pod on another machine to see the file. Never assume `FileSystemResource` can read every object storage URI; use a compatible resource adapter or staging storage.

You can use separate `startId` and `endExclusive` keys instead of packing a range into a single string. Regardless of naming, **key meanings and types must be versioned in the contract** whenever manager and workers may run two different application versions.

## 8. Restart: Partition Names and Input Keys Must Keep the Same Meaning

Suppose the initial run produced:

| Partition | Input Key | Status |
| --- | --- | --- |
| `partition0000` | `.../shard-0000` | `COMPLETED` |
| `partition0001` | `.../shard-0001` | `COMPLETED` |
| `partition0002` | `.../shard-0002` | `FAILED` after 120 committed chunks |
| `partition0003` | `.../shard-0003` | JVM died mid-processing |

When restarting **the same `JobInstance`**, Spring Batch uses persisted metadata and contexts to identify partitions that need to continue; already-completed partitions are typically skipped under default restart policies.

If `partition0002` read `shard-0002` on the first run, but after a deployment gets mapped to `shard-0099`, the checkpoint from the old 120 chunks **no longer corresponds to the new input**. That is a critical bug even though the Java code runs without throwing.

### Six Recovery Invariants

1. **Keep identifying `snapshotId` unchanged** when the goal is restarting the same logical run; never add an identifying UUID/timestamp just to bypass job state.
2. **Stable partition names**: `partition0002` still points to the same shard; manifest `shard_id` values are never renumbered.
3. **Immutable input content**: the same key resolves to the same snapshot/file version/checksum, not merely the same string path.
4. **Compatible reader and checkpoint**: deterministic `ORDER BY`, and `ItemStream` names/state are not arbitrarily changed.
5. **Replay-safe writer**: reprocessing the same record creates no duplicates or invalid side effects.
6. **Persistent metadata repository**: job/step state is never deleted or switched to another DB mid-recovery.

### `PartitionNameProvider`

Spring Batch provides the `PartitionNameProvider` interface to supply just the list of partition names. When used, the names returned by the provider on restart must **match the names from `Partitioner`** in the prior run. It is useful when constructing full input contexts is expensive, yet it does not permit changing the name → input key mapping arbitrarily.

Similarly, never change `gridSize` or the splitting algorithm so that the same partition name carries a different shard/range without a tested restart-compatibility strategy.

### Commit Desynchronization Window

If a worker commits data to the business DB, yet its metadata checkpoint/ack fails to persist, a restart may re-read and re-write some items. This demands special care whenever `JobRepository` uses a different datasource/transaction from the business DB.

**A correct input key does not guarantee exactly-once.** DB writers require unique keys, conditional upserts/versioning, or an operation ledger. Out-of-transaction APIs/messages/files also require idempotency keys, transactional outboxes, and proper reconciliation.

## 9. Static Input Keys vs. Dynamic Checkpoints

A worker's `ExecutionContext` can hold both assignment and runtime state:

| Component | Example | Who Updates It? | Should It Change Every Chunk? |
| --- | --- | --- | --- |
| Static assignment | `inputKey=.../shard-0002` | `Partitioner` | No |
| Job identity | `snapshotId=orders-2026-11-25` | Job launcher/JobParameters | No |
| Reader checkpoint | `workerReader.read.count` or reader internal key | `ItemStream` | Yes, per lifecycle |
| Writer checkpoint | Stateful writer's internal key | `ItemStream` writer | Yes, if needed |
| Business output | Committed `processed_order` rows | Business DB | Yes, per transaction |
| Transient metrics | read/write/rollback counts | Framework/monitoring | Yes, not a substitute for DB |

Never store entire item payloads inside `ExecutionContext`. Contexts are persisted/serialized in `JobRepository`, may be backed up, and must be deserialized on restart. Large objects or custom classes slow down metadata and raise serializer upgrade risks.

### Reader State Lifecycle

~~~mermaid
sequenceDiagram
    participant S as Worker Step
    participant I as ItemStream Reader
    participant E as StepExecutionContext
    participant D as DB / JobRepository
    S->>I: open(E)
    loop Each chunk
        S->>I: read() items
        S->>D: Writer inside chunk transaction
        S->>I: update(E)
        S->>D: Persist checkpoint / commit per config
    end
    S->>I: close()
~~~

This diagram is conceptual. Data commit and metadata persistence points may belong to different physical transactions depending on configuration. Therefore, test failures right at commit boundaries and build idempotent writes.

If you must save a custom watermark yourself, use a checkpoint key **separate from `inputKey`**, update it in the proper lifecycle hook, and prove the state never advances ahead of committed records.

## 10. Ensuring Security and Validity of Input Keys

An input key is persisted configuration data; validate it before the worker uses it to access a DB or resource.

- **Missing key:** null/blank `inputKey` must fail fast; never fall back to reading the entire source.
- **Namespace:** the key must belong to the locked `snapshotId` and manifest.
- **SQL:** use prepared parameters; never concatenate keys directly into SQL.
- **Path traversal:** if constructing paths from keys, canonicalize and accept only allowed prefixes/directories.
- **Object URI:** allow only approved endpoints/buckets/hosts to prevent SSRF if inputs are untrusted.
- **Secrets:** never store passwords, tokens, or access keys in the context; fetch them from runtime credentials.
- **Immutable content:** verify checksum, generation/version, or manifest before resuming.
- **Logs:** mask tenant or sensitive identifiers if input keys carry identifying data; avoid unconditional context dumps.
- **Protocol/schema:** manager and workers agree on key names/types and support rolling upgrades.

An anti-pattern:

~~~java
// Wrong: if the key is missing, read the entire input.
String sql = inputKey == null
        ? "SELECT * FROM batch_input_order"
        : "SELECT * FROM batch_input_order WHERE input_key = ?";
~~~

Replace with fail-fast validation:

~~~java
if (inputKey == null || inputKey.isBlank()) {
    throw new IllegalArgumentException("Missing worker inputKey");
}
~~~

A worker that lacks an input key and scans the entire table can both **corrupt data** and trigger full scans that degrade the entire system.

## 11. Local vs. Remote Partitioning: Same Contract, Different Infrastructure

| Aspect | Local Partitioning | Remote Partitioning |
| --- | --- | --- |
| Where do workers run? | Threads in a single JVM | JVMs/pods on other machines |
| Where does `inputKey` come from? | Worker `StepExecution` context | `StepExecution` context sent/queried per protocol |
| Where is the reader created? | Worker thread in the same process | Worker JVM inside `@StepScope` |
| Data source | Local/DB within same infra | Every worker must have network/resource permissions |
| Fault model | JVM crash stops all workers inside it | Worker/broker/network timeouts, lost replies |
| Metadata store | `JobRepository` shared across steps | Repository and protocol must stay consistent across manager/workers |

A remote worker **does not receive the manager's reader object, JDBC connection, or transaction**. It receives/looks up partition details and constructs its own reader with its own input key. With certain Spring Batch Integration mechanisms, messages carry the `StepExecution` ID and the worker uses the repository to restore its context; verify the exact message structure for your deployed version.

**Remote chunking is a different pattern:** the manager typically owns the reader and sends item chunks, while workers process/write them. Do not force remote partitioning's reader input-key pattern onto remote chunking when workers do not own a reader.

When a worker commits yet its reply/ACK is lost, a partition/chunk may be re-dispatched. The new worker must write idempotently; if the old worker is still alive after a timeout, ownership/fencing or a safe takeover mechanism is required.

## 12. Evaluating Performance: A Correct Key Is Not Enough to Scale

A proper key partitions data accurately, but throughput still depends on:

| Metric | Risk | How to Verify |
| --- | --- | --- |
| Item count per `inputKey` | Skewed shards turn one worker into a straggler | Measure count, bytes, and duration per shard |
| Query plan | Every worker full-scans due to missing index | Run `EXPLAIN` and index `(snapshot_id,input_key,order_id)` |
| JDBC active/pending | Adding workers exhausts connection pool | Measure pools and cluster-wide DB quotas |
| DB locks/commit latency | Outputs contend on one aggregate row | Upsert by business key, partial aggregates |
| Checkpoint/metadata | Too many tiny partitions slow down repository | Group shards at an appropriate cost granularity |
| Heap/GC, cursors | Many readers hold memory/connections | Bounded executors, chunk/fetch sizes |
| Retry/restart duration | Input drift, non-idempotent writer | Immutable manifests and fault injection |

Suppose there are 2,000 tiny files, each taking 0.2 seconds to process. Creating one `StepExecution` per file lets dispatch/metadata overhead outweigh parallelism gains. Consider grouping them into 40 fixed groups, each with a `manifestGroupId` and locked file list. In that setup, the reader must persist both file index and offset for valid restarts.

`gridSize=40` does not mean 40 threads or 40 JVMs run concurrently. `TaskExecutor`/`PartitionHandler`, CPU, DB/API limits, brokers, and worker slot counts determine actual concurrency.

## 13. Observing Partitions in JobRepository

With a standard JDBC repository, metadata typically resides in `BATCH_STEP_EXECUTION` and `BATCH_STEP_EXECUTION_CONTEXT`. PostgreSQL query example:

~~~sql
SELECT
    s.STEP_EXECUTION_ID,
    s.STEP_NAME,
    s.STATUS,
    s.READ_COUNT,
    s.WRITE_COUNT,
    s.COMMIT_COUNT,
    s.ROLLBACK_COUNT,
    c.SHORT_CONTEXT
FROM BATCH_STEP_EXECUTION s
JOIN BATCH_STEP_EXECUTION_CONTEXT c
  ON c.STEP_EXECUTION_ID = s.STEP_EXECUTION_ID
WHERE s.JOB_EXECUTION_ID = :jobExecutionId
  AND s.STEP_NAME LIKE 'workerStep:%'
ORDER BY s.STEP_NAME;
~~~

`SHORT_CONTEXT` is a serialized/abbreviated state representation and **is not a stable JSON schema** for application SQL to parse input keys. Use `JobExplorer` APIs and instrumentation when exact state inspection is needed.

Logs can carry:

~~~text
jobExecutionId=1234
step=workerStep:partition0002
inputKey=orders/2026-11-25/shard-0002
workerHost=worker-pod-03
status=COMPLETED
readCount=300000
writeCount=300000
~~~

This is a suggested log format, not a default metric. With large shard counts, avoid attaching high-cardinality labels like `inputKey`/`orderId` to time-series metrics; use bounded logs/traces and protect sensitive fields.

## 14. Common Mistakes and Prevention

| Anti-pattern | Consequence | Remedy |
| --- | --- | --- |
| All workers share a singleton reader with hardcoded key | Everyone reads the same input | `@StepScope` + context |
| Reusing a single `ExecutionContext` object in partitioner | Final key may overwrite all entries | `new ExecutionContext()` per partition |
| Falling back to full DB scan when key is null | Ignores assignment, causes duplicates | Fail fast |
| Naming partitions with current UUIDs | Restart fails to match old metadata | Deterministic names from manifest |
| Keeping partition name while swapping input key | Checkpoint points to wrong source | Immutable manifest per `JobInstance` |
| Overwriting object at key in place | Old offset becomes invalid | Versioning/checksums/snapshots |
| Putting huge payloads in context | Slow metadata, serializer failures | Store only small IDs/URIs |
| Using `JobExecutionContext` for concurrent worker key updates | Races and improper save cadence | Dedicated `StepExecutionContext` |
| Confusing input key with business dedup key | Duplicate orders across shards | Unique `(snapshotId,orderId)` |
| Assuming `@StepScope` isolates threads | Still shared within one `StepExecution` | Design proper execution model |
| Increasing partitions without reader indexes | Multiple full scans competing for I/O | Add indexes and benchmark queries |
| Worker commits then drops reply | Replay causes double side effects | Idempotent writer/reconciliation |
| Passing local paths to remote workers | File not found | Shared/versioned storage |
| Duplicate checkpoint key across two ItemStreams | State gets overwritten | Distinct stream names |

## 15. Essential Test Suite

1. **Manifest:** no null/duplicate keys, immutable `shard_id`, complete shard count, and snapshot closed.
2. **Partitioner:** test 1, 4, and many shards; each name has its own context and right `inputKey`.
3. **Late binding:** two workers receive distinct keys and read only rows from their respective shards.
4. **Missing key:** a worker missing `inputKey` must fail rather than scanning the entire DB.
5. **Coverage:** every source record belongs to exactly one shard, and every shard is assigned.
6. **Checkpoint:** worker commits a few chunks then fails; restart preserves the right `inputKey` and resumes valid state.
7. **Manifest drift:** intentionally alter mapping and verify the guard rejects or prevents changes.
8. **Retry after commit:** simulate successful business commit followed by metadata/reply failure; writer does not duplicate business effects.
9. **JVM crash:** recover incomplete partitions while verifying old workers stopped and repository status is sound.
10. **Remote visibility:** workers on different pods access the input source using the same key/version.
11. **Resource limits:** scale concurrency 1 → 2 → 4 → 8 and measure throughput, connections, locks, heap, and stragglers.
12. **Reconciliation:** destination has all business keys, right payloads/versions, and no extraneous side effects.

For an input-to-output copy example, verify missing records with SQL:

~~~sql
SELECT order_id
FROM batch_input_order
WHERE snapshot_id = :snapshotId
EXCEPT
SELECT order_id
FROM processed_order
WHERE snapshot_id = :snapshotId;
~~~

Check for extra target rows by swapping the two sides. Check for mismatched payloads:

~~~sql
SELECT s.order_id
FROM batch_input_order s
JOIN processed_order t
  ON t.snapshot_id = s.snapshot_id
 AND t.order_id = s.order_id
WHERE s.snapshot_id = :snapshotId
  AND t.payload IS DISTINCT FROM s.payload;
~~~

If business logic legitimately transforms payloads, reconcile against **expected results** rather than requiring output to match raw input.

## 16. Case Study Exercise

A snapshot has three shards:

~~~text
partition0000 -> orders/2026-11-25/A
partition0001 -> orders/2026-11-25/B
partition0002 -> orders/2026-11-25/C
~~~

First run:

- `partition0000` is `COMPLETED`.
- `partition0001` committed 50 chunks, then `FAILED`.
- `partition0002` was stopped mid-chunk.
- Before restarting, an admin edits the manifest so `partition0001` now points from `B` to `D`; meanwhile, object `C` was overwritten in place while keeping the same key.

**Questions:**

1. Why must you not change `B` to `D` when resuming the same `JobInstance`?
2. Why is keeping key `C` as the same string insufficient for a safe restart?
3. Write the late-binding expression for a worker to retrieve `inputKey`.
4. Do multiple workers using the same key name `inputKey` overwrite each other?
5. If the writer runs `UPDATE total = total + :delta`, is chunk replay idempotent?
6. When moving to remote partitioning, can you send the `JdbcCursorItemReader` object itself from manager to worker?
7. If a snapshot contains 5,000 tiny files, how do you reduce partition overhead while keeping restarts accurate?

**Hints:** (1) The old checkpoint is tied to B; switching to D can skip or duplicate records. (2) You need versions/checksums and an immutable snapshot. (3) `@Value("#{stepExecutionContext['inputKey']}")` inside a `@StepScope` bean. (4) No, provided each worker has its own `StepExecutionContext`. (5) No; you need a ledger/partial aggregate or idempotent write operation. (6) No; pass identifiers/state and let the worker build its own reader. (7) Group into fixed manifest groups, checkpoint file index/offset, and measure total overhead.

## References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): `Partitioner`, `ExecutionContext`, and assigning inputs to workers.
- [Spring Batch 5.2 Reference – Scaling](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): 5.x partition manager/worker syntax.
- [Spring Batch Reference – Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope`, `stepExecutionContext`, and `ItemStream` proxies.
- [Spring Batch 5.2 Reference – Late Binding](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html): Spring Batch 5.x step-scoped bean examples.
- [Spring Batch Reference – Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `StepExecution`, and `ExecutionContext`.
- [Spring Batch Reference – Item Readers and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers/index.html): reader state and checkpointing.
- [Spring Batch Reference – Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote manager/worker over middleware.

## Remember

**Setting a worker's input key means attaching a stable data-source identifier to each partition's `StepExecutionContext`, then letting a `@StepScope` reader resolve that value at worker execution time.** The key name is an application contract; its value must correspond to the `JobInstance`'s snapshot/manifest and retain its meaning on restart. Keep readers/checkpoints isolated, make writers idempotent, validate source access, reconcile data, and control resources before scaling workers across one or many machines.
