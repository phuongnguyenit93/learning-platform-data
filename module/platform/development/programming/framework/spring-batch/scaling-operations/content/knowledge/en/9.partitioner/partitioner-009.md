# PartitionNameProvider on Restart in Spring Batch

Suppose a job processes 80 million transactions, with inputs split into thousands of files or ID ranges. To create partitions initially, the system must scan a manifest, read source metadata, balance shard sizes, and attach an `ExecutionContext` to each worker. Planning can take several minutes. After 998 out of 1,000 partitions complete and only two fail, does a restart really need to **re-partition the entire dataset**?

In Spring Batch, `PartitionNameProvider` solves precisely this performance problem: when a `Partitioner` also implements that optional interface, the splitter mechanism can **request only partition names on restart**, reusing the partition info saved from the prior run in `JobRepository` instead of invoking expensive partitioning logic again. This optimization is safe only if **partition names are stable and match the initial run exactly**.

This lesson belongs to the **Partitioner** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module explores scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed models on large-data workloads, while measuring bottlenecks, ensuring thread safety, handling retries/restarts, and operating within real resources. The focus here is the partition name contract, restart mechanics, immutable manifest design, Java examples, and scenarios to test.

## 1. Learning Objectives

After this lesson, you will be able to:

1. State accurately why `PartitionNameProvider` exists and how it differs from `Partitioner`.
2. Explain the execution path from `PartitionStep` to `SimpleStepExecutionSplitter` and `JobRepository` on an initial run versus a restart.
3. Implement `PartitionNameProvider#getPartitionNames(int)` in Spring Batch 5.2.x.
4. Design stable partition names across changes in file/range listing order, worker counts, or restarts.
5. Recognize limitations: the interface does **not** create new checkpoints, does not prevent duplicate writes on its own, and cannot repair lost metadata.
6. Build an immutable manifest/partition plan store for **fast name lookup** while preserving old contexts.
7. Test that when only one partition fails, the job skips expensive re-partitioning and does not re-run completed slices.
8. Distinguish restart optimization from scaling, chunk size, `gridSize`, and execution concurrency.

## 2. Recap of Partitioning Step Mechanics

Spring Batch partitioning uses a **manager step** coordinating a set of **worker `StepExecution`s**. A `Partitioner` produces a mapping:

~~~java
Map<String, ExecutionContext> partition(int gridSize);
~~~

Example with three files:

~~~text
"file-001" -> { inputUri: "s3://batch/snapshots/v42/001.csv" }
"file-002" -> { inputUri: "s3://batch/snapshots/v42/002.csv" }
"file-003" -> { inputUri: "s3://batch/snapshots/v42/003.csv" }
~~~

The names `file-001`, `file-002`, `file-003` are **partition keys**. The framework combines the worker step name with each key to form a `StepExecution` name, for example:

~~~text
invoiceWorker:file-001
invoiceWorker:file-002
invoiceWorker:file-003
~~~

Each partition's `ExecutionContext` holds the parameters the worker needs to know which file or range to process. With a `@StepScope` reader, the worker `StepExecution` loads these parameters via late binding.

~~~mermaid
flowchart LR
    J["JobExecution"] --> M["Manager PartitionStep"]
    M --> S["StepExecutionSplitter"]
    S --> P["Partitioner"]
    P --> C["Map: name -> ExecutionContext"]
    S --> R[("JobRepository")]
    S --> H["PartitionHandler"]
    H --> W1["worker:file-001"]
    H --> W2["worker:file-002"]
    H --> W3["worker:file-003"]
    W1 --> R
    W2 --> R
    W3 --> R
~~~

**Unlike a multi-threaded step:** partitioning creates a **separate `StepExecution` and `ExecutionContext` per partition**. That is how the framework knows which partitions are `COMPLETED` and which must re-run on restart.

## 3. The Problem: partition() Can Be Very Expensive

A simple `Partitioner.partition(gridSize)` might only split a fixed ID interval. In production systems, however, partitioning may involve:

- Scanning tens of thousands of objects in object storage and fetching checksums/sizes.
- Reading a snapshot manifest and computing key-distribution or record-size histograms.
- Querying `COUNT`, `MIN`, `MAX` per shard across a huge table.
- Computing balanced ranges based on estimated processing cost rather than raw ID counts.
- Writing or locking a partition plan in business metadata.
- Validating input completeness/uniqueness before running.

The initial run **must** compute an `ExecutionContext` for every worker. Yet once the job has created worker `StepExecution`s and persisted metadata, re-running that same partitioning logic can be wasteful or dangerous: input listing order may change, and an algorithm could generate different keys.

### 3.1. Without PartitionNameProvider

With a plain partitioner, during splitting/restarting, the framework may call `partition(gridSize)` again to obtain partition keys. The splitter then inspects `StepExecution` history to select which slices need recovery.

~~~text
Initial run:
  partition(gridSize) -> name/context map -> create StepExecution

On restart:
  partition(gridSize) -> recompute name/context map
                    -> match previous StepExecutions by name
                    -> select incomplete partitions
~~~

Calling `partition` again does not necessarily reprocess every partition, since the splitter still checks metadata. However, the **cost of discovering, sorting, and splitting inputs** recurs.

### 3.2. With PartitionNameProvider

With the optional interface:

~~~java
public interface PartitionNameProvider {
    Collection<String> getPartitionNames(int gridSize);
}
~~~

In Spring Batch 5.2.x, this interface resides in package `org.springframework.batch.core.partition.support`. When a partitioner implements it, **on restart the framework calls `getPartitionNames(...)` instead of `partition(...)`** and matches names against prior run partitions in the repository. <https://docs.spring.io/spring-batch/reference/5.2/scalability.html>

~~~text
Initial run:
  partition(gridSize) -> full name/context map -> persist metadata

On restart:
  getPartitionNames(gridSize) -> collection of names
                              -> match previous metadata
                              -> restore saved context
                              -> execute only partitions needing restart
~~~

**This optimizes name retrieval**, not writing new `ExecutionContext`s. Original contexts remain stored in `JobRepository`; if that metadata was lost or tampered with, `getPartitionNames` cannot reconstruct them from a list of strings.

### 3.3. Brief Comparison

| Aspect | Implements `Partitioner` Only | Also Implements `PartitionNameProvider` |
| --- | --- | --- |
| Initial run | Calls `partition(gridSize)` | Still calls `partition(gridSize)` |
| Restart with valid metadata | May need to re-run `partition(...)` | Calls `getPartitionNames(...)`, skips rebuilding context map |
| Return type at split step | `Map<String, ExecutionContext>` | On restart needs only `Collection<String>` |
| What is optimized? | Does not separate planning cost | Skips expensive re-partitioning |
| Required for restart? | No | No; optional interface |
| Automatically ensures idempotency? | No | No |
| Core condition | Stable names and ranges | **Names from `getPartitionNames` must match initial partition keys** |

Note: the descriptions above apply to standard partitioning using Spring Batch 5.2.x's `SimpleStepExecutionSplitter`. If an application provides a custom `StepExecutionSplitter`, inspect that implementation's restart contract.

## 4. Restart Mechanics via JobRepository

Suppose job `dailyInvoiceJob` is processing snapshot `v42`:

| Partition | Run #510 | On Restart #511 |
| --- | --- | --- |
| `invoiceWorker:file-001` | `COMPLETED` | Not re-run by default |
| `invoiceWorker:file-002` | `COMPLETED` | Not re-run by default |
| `invoiceWorker:file-003` | `FAILED` | Re-runs; may resume from checkpoint |
| `invoiceWorker:file-004` | `COMPLETED` | Not re-run by default |

Spring Batch persists each partition's `StepExecution` and `ExecutionContext` through `JobRepository`. When restarting the **same `JobInstance`**, the splitter uses names to look up historical `StepExecution`s and decide which ones need to run again.

~~~mermaid
sequenceDiagram
    participant O as JobOperator
    participant M as PartitionStep
    participant N as PartitionNameProvider
    participant R as JobRepository
    participant W as Worker
    O->>M: Restart same JobInstance
    M->>N: getPartitionNames(gridSize)
    N-->>M: [file-001, file-002, file-003, file-004]
    M->>R: Look up StepExecution by name
    R-->>M: COMPLETED, COMPLETED, FAILED, COMPLETED
    M->>R: Fetch saved ExecutionContext for file-003
    M->>W: Re-execute invoiceWorker:file-003
    W->>R: New commit/checkpoint/status
    Note over M,W: COMPLETED partitions preserve their results
~~~

The diagram shows the logical flow and does not assert the exact internal invocation order of the framework.

### 4.1. Two Recovery Layers to Distinguish

**Partition layer:** `StepExecutionSplitter` determines which partitions need re-execution based on name and prior status.

**Chunk layer:** the worker partition's reader/writer restore the `ExecutionContext`/checkpoint of committed chunks. A partition failing at item 8,001 may only need to process the remainder rather than the entire file.

`PartitionNameProvider` **only participates in retrieving the name list**. It does not replace `ItemStream.open/update/close`, the transaction manager, checkpoints, error handling, retry logic, or reconciliation.

### 4.2. Which Metadata Must Remain Intact?

To restart reliably, preserve:

- `JobInstance` along with identifying `JobParameters`.
- `JobExecution` history for that instance.
- `StepExecution`s for the manager and every partition, with unchanged names.
- `BATCH_STEP_EXECUTION_CONTEXT` or equivalent context store holding checkpoints/partition parameters.
- Actual state of workers (especially in remote partitioning where old workers might still be alive).

Never wipe `JobRepository` metadata to "run cleanly" if your goal is to **restart from the failure point**. If metadata is lost, restore from backup or run a **reconciled reprocessing workflow**; never fabricate a dummy name list assuming old checkpoints still exist.

## 5. Immutable Contract of Partition Names

Spring Batch 5.2 Javadoc requires names returned by `PartitionNameProvider` to **match the keys supplied by `Partitioner`**. Not just "similar" or "same partition count", but exact logical identity for the same `JobInstance`.

Valid example:

~~~text
partition(12).keySet():
    range-0001
    range-0002
    range-0003

getPartitionNames(12):
    range-0001
    range-0002
    range-0003
~~~

Invalid example:

~~~text
Initial run:
    partition0 -> file A
    partition1 -> file B
    partition2 -> file C

Restart after file list order changed:
    partition0 -> file C
    partition1 -> file A
    partition2 -> file B
~~~

Although there are still three `partition0..2` keys, the name-to-file mapping shifted. If code or the manifest uses the new mapping instead of saved contexts, a completed partition could get paired with the wrong file. Even when Spring Batch restores old contexts, deriving names from unstable ordering signals a fragile partition plan that creates risk in other reprocessing flows.

### 5.1. Properties of Good Partition Names

1. **Deterministic:** the same partition plan yields the same names, independent of wall-clock time or unguaranteed listing order.
2. **Unique:** no two distinct shards share a key.
3. **Stable across restarts:** changing pod counts, thread pools, or hosts never alters keys.
4. **Recoverable:** after a JVM crash, the name list can still be retrieved from durable storage.
5. **Meaningful:** informative enough for diagnostics, such as `file-0042` or `tenant-018`; need not embed long paths.
6. **Scoped by `JobInstance`:** names may repeat in a different `JobInstance`, while each plan binds to its corresponding identifying parameters/snapshot.

**Stable partition names are necessary, not sufficient.** Data ranges, snapshot versions, checksums, and processing rules must also stay consistent across restarts.

### 5.2. Error-Prone Naming Practices

| Naming Approach | Risk | Better Approach |
| --- | --- | --- |
| `UUID.randomUUID()` every call | Fails to match initial names | Generate names once and persist in a durable manifest |
| Index from unsorted `File.listFiles()` | File order can shift | Fixed file ID or manifest index |
| `hash(key) % currentWorkerCount` | Changing worker count alters mapping | Fix shard count/algorithm per snapshot |
| Using restart timestamp | Restart generates different names | Derive from the `JobInstance`'s snapshot ID |
| Range index computed from live `MAX(id)` | Ranges shift as new DB rows arrive | Partition from an immutable snapshot/cutoff |
| Renaming worker step | Full `StepExecution` name changes | Preserve compatible names during restart windows |
| Returning only `FAILED` partition names | May break splitter identity contract | Return **all names from the original plan**; let the framework pick what to run |

`getPartitionNames` is not supposed to decide "which partitions `FAILED`". It must provide **the names of the partition plan**, while the splitter consults the repository to decide what executes.

## 6. Designing an Immutable Manifest for Fast Name Lookup

A maintainable solution is to **persist the partition plan when preparing the job**. Suppose we have snapshot `2026-11-25-v42` and a manifest table:

| `snapshot_id` | `partition_key` | `input_uri` | `checksum` | `item_count` |
| --- | --- | --- | --- | ---: |
| `v42` | `file-001` | `s3://batch/v42/a.csv` | `sha256:...` | 100,000 |
| `v42` | `file-002` | `s3://batch/v42/b.csv` | `sha256:...` | 80,000 |
| `v42` | `file-003` | `s3://batch/v42/c.csv` | `sha256:...` | 125,000 |

**Initial run flow:**

1. Finalize the manifest for the exact snapshot/cutoff before the job runs; lock the immutable version.
2. `partition(gridSize)` reads full shard info from the manifest and builds `Map<partitionKey, ExecutionContext>`.
3. Splitter creates `StepExecution`s and persists contexts in `JobRepository`.
4. Workers use URI/checksum/limits from context to read their assigned shards.

**Restart flow:**

1. `getPartitionNames(gridSize)` reads **only the `partition_key` column** of the finalized manifest, e.g., via a quick index scan or durable cache.
2. Splitter uses names to match persisted `StepExecution`s.
3. Failed workers reuse **historical contexts** from `JobRepository`, skipping load-balancing recalculation.

A manifest table/source can be cached, yet **plain JVM memory does not survive crashes**. If cache misses on restart, fall back to durable storage. Version manifests carefully so the same `snapshotId` never returns a different set of shards.

### 6.1. Computational Cost

Suppose the initial run must scan 10 million metadata records to split into 1,000 partitions. Approximate cost:

\[
T_{\mathrm{initial}}
= T_{\mathrm{discover}}+T_{\mathrm{plan}}+T_{\mathrm{persist}}
\]

On restart with `PartitionNameProvider`:

\[
T_{\mathrm{restart\ naming}}
\approx T_{\mathrm{list\ 1000\ names}}
\]

This does not mean `getPartitionNames` is `O(1)`: it still returns one name per partition. The gain comes from skipping heavy input scanning/counting/splitting, while `JobRepository` lookups and worker recovery still take time.

### 6.2. Never Use Live Dynamic Sources to Generate Names on Restart

If `getPartitionNames` re-scans a bucket, lists all current files, and sorts by size, it costs nearly as much as `partition` and risks adding/dropping names outside the original plan. Real optimization demands **lightweight, versioned, stable metadata**, not merely renaming the method.

If the manifest is deleted or checksums mismatch, **fail closed** and require operator intervention. Silently generating a new plan can cause workers to read wrong data while `JobExecution` still reports success.

## 7. Java Example: Partitioner Implementing PartitionNameProvider

The example below uses **Spring Batch 5.2.x** packages and Java 17+. We write a partitioner backed by a durable manifest. `PartitionPlanStore` is a business storage interface implemented via PostgreSQL, an object-storage index, or equivalent. The example separates reading **full contexts** from reading **names only** to highlight the optimization.

### 7.1. Defining the Partition Plan

~~~java
import java.util.List;

public record ShardSpec(
        String partitionKey,
        String inputUri,
        String checksum,
        long itemCount) {
}

public interface PartitionPlanStore {

    // Full query used only during initial partition creation.
    List<ShardSpec> loadShardSpecs(String snapshotId);

    // Lightweight query fetching only persisted keys, used on restart.
    List<String> loadPartitionKeys(String snapshotId);
}
~~~

Both methods must read **the exact same immutable snapshot manifest**; never synthesize shards from live data on later calls. If the snapshot does not exist, the store should throw an explicit error rather than returning an empty list and letting the job falsely "succeed".

### 7.2. Implementing Both Interfaces

~~~java
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.partition.support.PartitionNameProvider;
import org.springframework.batch.item.ExecutionContext;

public class ManifestPartitioner
        implements Partitioner, PartitionNameProvider {

    private final PartitionPlanStore store;
    private final String snapshotId;

    public ManifestPartitioner(
            PartitionPlanStore store, String snapshotId) {
        if (snapshotId == null || snapshotId.isBlank()) {
            throw new IllegalArgumentException("snapshotId required");
        }
        this.store = store;
        this.snapshotId = snapshotId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        List<ShardSpec> specs = store.loadShardSpecs(snapshotId);
        if (specs.isEmpty()) {
            throw new IllegalStateException(
                    "No shards for snapshot " + snapshotId);
        }

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        for (ShardSpec spec : specs) {
            String name = spec.partitionKey();
            if (name == null || name.isBlank()) {
                throw new IllegalStateException("Blank partition name");
            }

            ExecutionContext ctx = new ExecutionContext();
            ctx.putString("snapshotId", snapshotId);
            ctx.putString("inputUri", spec.inputUri());
            ctx.putString("checksum", spec.checksum());
            ctx.putLong("itemCount", spec.itemCount());

            if (result.putIfAbsent(name, ctx) != null) {
                throw new IllegalStateException(
                        "Duplicate partition name: " + name);
            }
        }
        return result;
    }

    @Override
    public Collection<String> getPartitionNames(int gridSize) {
        // Must be ALL keys of the original plan, not only FAILED keys.
        List<String> names = store.loadPartitionKeys(snapshotId);
        if (names.isEmpty()) {
            throw new IllegalStateException(
                    "Manifest names missing: " + snapshotId);
        }

        Set<String> unique = new LinkedHashSet<>(names);
        if (unique.size() != names.size()
                || unique.stream().anyMatch(
                        n -> n == null || n.isBlank())) {
            throw new IllegalStateException(
                    "Invalid partition name list for " + snapshotId);
        }
        return List.copyOf(names);
    }
}
~~~

Notable details:

- `implements Partitioner, PartitionNameProvider` represents **two distinct contracts**. `partition(...)` returns contexts; `getPartitionNames(...)` returns names only.
- `gridSize` is a hint, not the sole basis for generating a plan. Here, the snapshot manifest is already fixed, so both methods **intentionally ignore** the passed value.
- `Map` and `Collection` reject duplicate keys. This check catches problems within a single read, though it alone cannot prove **identical name sets across two calls** if the manifest can be mutated.
- `String snapshotId` is the identifying context of the dataset cycle. Tie it to the `JobInstance` and an immutable manifest store.
- `getPartitionNames` creates no dummy `ExecutionContext`s, opens no data files, and runs no splitting algorithm.
- `loadPartitionKeys` still needs DB/network fault tolerance and latency metrics; faster does not mean no timeouts are needed.
- If workers require more context keys (`minId`, `maxId`, `tenantId`, ...), store them during the initial `partition(...)` call. Never expect `getPartitionNames` to supply missing keys on restart.

### 7.3. Bean Wiring with JobParameters

Example registering the partitioner with `@StepScope` to bind the `JobInstance`'s `snapshotId`:

~~~java
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PartitionerConfiguration {

    @Bean
    @StepScope
    public ManifestPartitioner manifestPartitioner(
            PartitionPlanStore store,
            @Value("#{jobParameters['snapshotId']}") String snapshotId) {
        return new ManifestPartitioner(store, snapshotId);
    }
}
~~~

`@StepScope` lets the bean be created once the manager step's context is ready; never replace it with a singleton holding a mutable `snapshotId` overwritten across concurrent jobs. This example assumes `snapshotId` is an **identifying `JobParameter`** and that snapshot's manifest is immutable.

If custom infrastructure does not support scoping the partitioner properly, construct the partitioner from context when the manager step starts via an appropriate factory, while avoiding storing a mutable "current snapshot" on a singleton shared across `JobExecution`s.

### 7.4. Manager Step Using the Partitioner

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;

@Bean
public Step invoiceManagerStep(
        JobRepository jobRepository,
        @Qualifier("manifestPartitioner") ManifestPartitioner partitioner,
        @Qualifier("invoiceWorkerStep") Step workerStep,
        @Qualifier("partitionTaskExecutor") TaskExecutor executor) {

    return new StepBuilder("invoiceManagerStep", jobRepository)
            .partitioner("invoiceWorkerStep", partitioner)
            .step(workerStep)
            .gridSize(12)
            .taskExecutor(executor)
            .build();
}
~~~

This is a Spring Batch 5.2.x snippet for **local partitioning**. The worker step and executor are defined separately and omitted here to stay focused on partition names. Likewise, remote partitioning can use this same partitioner while swapping the handler/transport; partition naming mechanics in the repository follow the same principles.

**Important:** `gridSize(12)` neither caps worker threads nor forces exactly 12 partitions. Partition count comes from the manifest; executor and `PartitionHandler` dictate concurrency. On restart, the splitter uses historical size/plan per its contract; never rename partitions just because pod count scaled up or down.

## 8. Designing a Snapshot-Verifying Reader

In the example above, the worker `ExecutionContext` contains:

~~~text
snapshotId = v42
inputUri   = s3://batch/v42/a.csv
checksum   = sha256:...
itemCount  = 100000
~~~

The reader can use `@StepScope` to late-bind `inputUri` and verify the checksum before reading:

~~~java
@Bean
@StepScope
public FlatFileItemReader<InvoiceRow> invoiceReader(
        @Value("#{stepExecutionContext['inputUri']}") String inputUri,
        @Value("#{stepExecutionContext['checksum']}") String checksum) {

    // Storage pseudocode: the resource must be resolved from the URI
    // via an appropriate adapter and verified for checksum/version before reading.
    Resource resource = resolveAndVerifyResource(inputUri, checksum);

    return new FlatFileItemReaderBuilder<InvoiceRow>()
            .name("invoiceReader")
            .resource(resource)
            .delimited()
            .names("invoice_id", "amount")
            .fieldSetMapper(this::toInvoiceRow)
            .saveState(true)
            .build();
}
~~~

`resolveAndVerifyResource`, `toInvoiceRow`, and `InvoiceRow` are supplied by the application; this is a **logic sketch**, not a standalone compilable snippet. Key takeaway: **checksum/snapshot and URI are restored from saved context**, never from a fresh directory listing on restart.

When a worker fails mid-file, `ItemStream` manages checkpoints via Spring Batch's mechanism. Read position can recover cleanly provided data has not changed and `ExecutionContext` was saved consistently with committed transactions.

### 8.1. Stateful Readers and Consistency

In local/remote partitioning, each partition has its own `StepExecution`, so a `@StepScope` reader can safely keep its own state. This **differs** from a multi-threaded step, where multiple chunk threads share the same `StepExecution` and `@StepScope` bean.

Even so, do not infer that an isolated reader equals exactly-once output:

- A chunk can roll back and be re-read/re-processed.
- A worker can crash after calling an external API before committing metadata.
- An input file can be altered between runs.
- A writer can duplicate rows without an idempotency key.

Always combine transactions, unique business keys, and reconciliation where needed.

## 9. Testing the Name Contract Between Both APIs

Write a test against a fixed snapshot:

~~~java
@Test
void namesMustEqualPartitionKeys() {
    ManifestPartitioner p =
            new ManifestPartitioner(store, "snapshot-v42");

    Set<String> fromPartition =
            p.partition(12).keySet();

    Set<String> fromNames =
            new LinkedHashSet<>(p.getPartitionNames(12));

    assertEquals(fromPartition, fromNames);
}
~~~

The example assumes `store` is an immutable test fixture and JUnit/collections are imported. Also test that:

- All keys are unique, non-blank, and free of characters ambiguous in logs/metrics.
- `getPartitionNames` and `partition` do not depend on unstable ordering.
- Other snapshots maintain separate plans and never collide.
- Calling `getPartitionNames` after a fresh JVM restart returns the exact same list.
- `loadPartitionKeys` never touches heavy computation or re-scans sources.
- Both methods fail explicitly if the manifest is missing or illegally mutated.

### 9.1. Testing That partition() Is Not Called on Restart

Another vital test must prove **execution behavior and optimization**, not just unit behavior of the two methods:

~~~text
Run #1:
    create JobInstance(snapshot=v42)
    partition() is called to create initial contexts
    file-001 -> COMPLETED
    file-002 -> FAILED after several committed chunks
    file-003 -> COMPLETED

Restart same JobInstance:
    getPartitionNames() is called
    partition() is NOT called again on the standard restart path
    file-001 / file-003 do not re-execute
    file-002 resumes from valid context/checkpoint
    final output equals a clean run
~~~

You can use a `PartitionPlanStore` spy to count calls to `loadShardSpecs` and `loadPartitionKeys`, combined with a real job test backed by a durable `JobRepository`. There is no need to mock `SimpleStepExecutionSplitter` at every layer if end-to-end tests verify it cleanly.

**Observation condition:** only assert that `partition` is not re-invoked when the same `JobInstance` restarts through standard splitter mechanics with valid metadata. Launching a **new** `JobInstance` must run initial partitioning for that instance; that is not a restart of the old instance.

## 10. Failure Scenarios and Expected Behavior

| Scenario | Risk | Correct Response |
| --- | --- | --- |
| `getPartitionNames` omits `file-002` | Failed partition disappears from reconciliation name set | Fail/alert on invalid plan; never declare job complete |
| Extra `file-999` returned without saved context | Introduces an identity absent from original plan | Reject drift; restore manifest/version |
| `file-002` renamed to `partition2` | Fails to match historical `StepExecution` | Keep original names or perform reconciled migration |
| `gridSize` changed from 12 to 24 on restart | Attempts repartitioning while old checkpoints exist | Never alter a `JobInstance`'s plan; scale workers independently |
| Manifest overwritten | Names stay same yet `inputUri`/checksum are wrong | Use immutable/versioned manifests; verify checksums |
| `JobRepository` loses context tables | Cannot recover worker checkpoints | Restore from backup or run reconciled reprocessing |
| Worker step renamed | `workerStep:partitionKey` no longer matches | Preserve compatible step names across restarts |
| DB/API congested during restart | Retried partitions overload downstream | Bounded backoff, cap concurrency, monitor downstream |
| Old worker still running after manager fails | Two generations process the same shard | Fencing/stop confirmation, idempotency, liveness checks |
| `allowStartIfComplete(true)` enabled | Already-succeeded partitions may re-run | Keep default policy if only failed partitions should restart |
| Incrementing `run.id` to continue | Creates a new `JobInstance`, losing restart mapping | Use `JobOperator.restart(...)` on the target execution |
| Scanning files inside `getPartitionNames` | Loses optimization and risks drift | Query a durable manifest key index |

### 10.1. Case Study: Changing Pod Count on Restart

On the initial run, the manager splits manifest `v42` into 64 partitions running across eight worker pods; 60 partitions finish and four fail. On restart, operations scales worker pods up to 16.

**Right:** `getPartitionNames` still returns all 64 names of `v42`; the splitter picks the four partitions needing execution; the handler can spread them across 16 pods if quotas allow.

**Wrong:** changing the partitioner to emit 128 new keys because "we now have 16 pods", breaking alignment with historical `StepExecution`s. Pod count is an execution-layer concurrency decision, **never a reason to alter the identity of a restarting partition plan**.

### 10.2. Case Study: File Listing Order Shifts

Initially `file-A`, `file-B`, `file-C` were mapped by listing order to `partition0`, `partition1`, `partition2`. After an outage, object storage returns `file-C`, `file-A`, `file-B`. Even if `getPartitionNames` still emits `partition0..2`, if any external code resolves paths using the new listing order, reconciliation and logging break.

The fix is persisting an **immutable mapping** from `partitionKey` to `URI/checksum` from the start. Restarting workers read saved contexts. If operators inspect the manifest, tooling must read version `v42`, never a mutable "latest" folder.

## 11. Do Not Confuse PartitionNameProvider with Scaling

This interface addresses **re-partitioning cost on restart**, which is distinct from concurrent task execution.

| Parameter / Tool | Function |
| --- | --- |
| `Partitioner.partition(gridSize)` | Creates partition names and `ExecutionContext`s |
| `PartitionNameProvider.getPartitionNames(gridSize)` | Fetches **names only** on restart to skip re-partitioning |
| `StepExecutionSplitter` | Creates/restores `StepExecution`s and decides what runs |
| `gridSize` | Partition count hint, not a thread ceiling |
| `TaskExecutor` | Caps concurrent worker steps in local partitioning |
| Remote `PartitionHandler` | Distributes `StepExecution`s to remote worker JVMs |
| `chunk(size)` | Read/process/write and commit boundary per worker |
| `JobRepository` | Checkpoint/status metadata for restarts |

If a job runs for 2 hours and spent 5 minutes on initial splitting, adding `PartitionNameProvider` **will not noticeably speed up normal runs**; it prevents restarts from repeating that expensive split. If reads/writes still bottleneck on the DB, optimize queries, worker concurrency, batching, or partition balance.

### 11.1. Restart Overhead Affects SLAs

Suppose 20 minutes remain before an SLA deadline. Two failed partitions need 8 minutes to finish; recomputing the partition plan takes 15 minutes; startup/reconciliation adds 3 minutes:

~~~text
Without optimization:
  15 min repartition + 8 min processing + 3 min reconciliation
  = 26 min -> misses deadline.

With PartitionNameProvider (10s name lookup):
  ~0.17 min + 8 min + 3 min
  = ~11.17 min -> within headroom.
~~~

This is an **illustrative calculation**, not a Spring Batch benchmark. Measure `partition`, `getPartitionNames`, repository lookup, worker startup, remaining work, retries, and publishing in your real environment.

## 12. Choosing Partition Count and gridSize Over a JobInstance Lifecycle

**Initial run:** the partitioner may pick shard count from a manifest, with `gridSize` merely as a hint. You can create 128 logical partitions while running eight concurrent workers to balance load and reduce skew.

**On restart:** the splitter recovers partitions from the prior run. Never expect a new `gridSize` to rename or resize partitions that already have checkpoints. To completely change a partitioning plan, launch a clearly defined new `JobInstance`/reprocess run rather than disguising it as a restart.

Viable levers to adjust load **within the same plan**:

- Scale remote worker pod count.
- Tune bounded executor concurrency in local partitioning.
- Optimize queries or writers without changing input order or saved context semantics.
- Ease DB pressure via rate limiting, connection budgets, or job scheduling.

If too few logical partitions cause severe skew, design a new partitioning plan for the next cycle; never silently alter mappings on a failing `JobInstance`.

## 13. Metrics, Logging, and Protecting JobRepository

To prove `PartitionNameProvider` helps, measure:

| Group | Suggested Metrics | Question |
| --- | --- | --- |
| Partition planning | `partition()` duration, count, metadata queries | How long did initial splitting take? |
| Restart naming | `getPartitionNames()` duration, returned count | Is name lookup fast and complete? |
| Repository | `StepExecution`/context lookup latency, status counts | Is metadata durable and fast to query? |
| Worker | Failed/completed partition counts, remaining work, checkpoint lag | Are only failed slices re-running? |
| Throughput | Committed items/s, chunk duration, DB locks | Do restarted workers bottleneck downstream? |
| Data quality | Distinct business keys, expected totals, checksums | Any duplicates/omissions after restart? |
| SLA | ETA, recovery buffer, deadline | Did restart optimization preserve the SLA? |

`PartitionNameProvider` does not emit these metrics automatically; instrument your repository/partitioner/handler or log with partition name and `JobExecution` ID.

### 13.1. Read-Only Metadata Query

Example inspecting partition history in a specific `JobExecution` using the default schema:

~~~sql
SELECT
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT,
    se.START_TIME,
    se.END_TIME
FROM BATCH_STEP_EXECUTION se
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
  AND se.STEP_NAME LIKE 'invoiceWorker:%'
ORDER BY se.STEP_NAME;
~~~

On restarts, examine **all `JobExecution`s belonging to the same `JobInstance`**, not just the latest execution: partitions that `COMPLETED` in an earlier execution may not appear as re-executed workers in the later execution.

Never directly edit `STATUS` or `ExecutionContext` to "mark done". Whenever metadata disagrees with output, investigate transactions, worker liveness, and run controlled recovery.

## 14. Practical Test Plan

Prepare an immutable manifest for a snapshot with 20 partitions and an output table with a unique business key. Run integration tests against a real `JobRepository` and database.

| Test | Scenario | Expected Result |
| --- | --- | --- |
| Name contract | Compare `partition(...).keySet()` with `getPartitionNames(...)` | Identical name sets; no duplicates/blanks |
| Listing order | Permute object-storage listing order | Partition identities remain unchanged |
| Initial run | Clean run recording invocations | `partition(...)` is called to create contexts |
| Single-partition restart | Fail `file-007` after several commits | `getPartitionNames` is used; no re-partitioning; only incomplete partition runs |
| Checkpoint | Kill worker mid-chunk after earlier chunks commit | Context intact; zero missing/duplicated records |
| Manifest drift | Delete/alter URI/checksum in pinned manifest | Failure detected; unsafe restart rejected |
| Lost metadata | Wipe context in an isolated test environment | Job does not falsely "recover successfully" |
| Pod/pool change | Keep plan, raise concurrency from 4 to 8 | Names/coverage unchanged; speed measured |
| `gridSize` change | Alter hint on restart | Splitter restores old plan; does not auto-repartition |
| Worker step renamed | Use a new name no longer matching history | Caught before publishing outputs |
| Side-effect replay | Simulate commit before crash/restart | Unique key/idempotency keeps output accurate |
| DB contention | Slow DB during restart | Bounded retry/backoff; queue does not explode |
| Version rollout | Restart after deploying new worker code | Context/schema/reader contracts stay compatible |

### 14.1. Acceptance Criteria

Integration test results should prove:

~~~text
1. Original partition keys == restart partition keys
2. No new partition identities were silently introduced
3. Completed partitions were not executed again by default
4. Incomplete partitions resumed from valid historical context
5. Output after restart == output of a clean run
6. No duplicated external business effects
7. Expensive partition() path was not rerun at restart
8. JobRepository retains a verifiable execution history
~~~

Do not assert only total `readCount` or `BatchStatus.COMPLETED`. Double-reads and skipped records can cancel out in raw counts while business data is corrupt. Reconcile by IDs, versions, checksums, or meaningful invariants.

## 15. Common Misconceptions

| Claim | Correction |
| --- | --- |
| "`PartitionNameProvider` makes partitions run faster." | It optimizes **name retrieval on restart**; it adds no CPU, JDBC capacity, or threads. |
| "With `PartitionNameProvider`, you don't need `Partitioner`." | Implementations usually implement both; the initial run still needs the context map. |
| "`getPartitionNames` returns `Map<String, ExecutionContext>`." | It returns `Collection<String>`; contexts are restored from persisted metadata. |
| "Returning only failed partition names is enough." | The contract requires all names of the original plan; the splitter filters status itself. |
| "Names can change as long as the count stays the same." | `StepExecution`s and checkpoints are keyed by name identity. |
| "Changing `gridSize` is enough to re-split on restart." | Restarts reuse historical partitions, not a fresh plan. |
| "Random UUIDs are safe because they don't collide." | Uniqueness does not imply stability across runs. |
| "With `JobRepository`, changing inputs won't hurt." | Old checkpoints over modified files/queries corrupt data. |
| "The provider recovers deleted metadata." | It only supplies names; it cannot recreate lost contexts/checkpoints. |
| "The provider guarantees exactly-once." | Retries, chunk rollbacks, and external side effects still require idempotency. |
| "In remote partitioning, only the manager needs context." | Remote workers must read saved `StepExecution`/contexts or properly delivered data. |
| "If `getPartitionNames` is fast, the job always meets SLA." | Worker re-execution, validation, publishing, and contention still take time. |

## 16. Implementation Checklist

- [ ] Confirmed `Partitioner.partition(...)` is genuinely expensive on restart and worth optimizing.
- [ ] Persisted an **immutable partition manifest** tied to the snapshot/`JobInstance`.
- [ ] Both `partition(...)` and `getPartitionNames(...)` read from that same manifest.
- [ ] Names are unique, non-blank, and **match identically** across both APIs.
- [ ] Names do not depend on listing order, current worker count, random IDs, or wall clock.
- [ ] `getPartitionNames(...)` returns **all names** in the plan, never pre-filtering `FAILED`.
- [ ] Ensured `JobRepository`/`ExecutionContext` durability, backups, and retention.
- [ ] Workers use historical contexts and an immutable input snapshot.
- [ ] Writers use transactions/idempotency, with reconciliation for external side effects.
- [ ] Worker step name, partition keys, and mappings stay unchanged within a `JobInstance`.
- [ ] Instrumented `partition`/`getPartitionNames` timing and re-executed worker `StepExecution` counts.
- [ ] Tested crash/restart, manifest drift, missing metadata, and concurrency changes without renaming.
- [ ] Factored restart time into SLAs and recovery budgets.
- [ ] Established a dedicated reprocess/migration procedure when repartitioning is needed instead of faking a restart.

## 17. Self-Check Questions

1. What return type does `PartitionNameProvider#getPartitionNames(int)` have in Spring Batch 5.2.x? How does it differ from `Partitioner.partition(int)`?
2. On the initial run, is `partition(...)` still called if the class implements `PartitionNameProvider`?
3. On restart, why must the name list equal the original key set from `partition(...)`, not merely have the same size?
4. If `partition(...)` takes 12 minutes scanning a huge manifest while `getPartitionNames(...)` takes 2 seconds, what improvement is achieved in **restart overhead**?
5. Out of 100 partitions, only 2 are `FAILED`. Should `getPartitionNames` return 2 or 100 names? Who decides which partitions re-run?
6. Why should raising `gridSize` from 8 to 16 on the same `JobInstance` not alter partition keys and contexts on restart?
7. When scaling from 4 to 12 worker pods, should partition names change with pod count?
8. If the manifest is lost while `JobRepository` still has old contexts, can you simply generate fresh names and continue?
9. A worker committed output yet crashed before persisting completion status. Why doesn't `PartitionNameProvider` prevent duplicate writes?
10. Why does `@StepScope` help per-partition readers yet not automatically make a singleton writer thread-safe?
11. What is the difference between **restarting the same `JobInstance`** and **creating a new `JobInstance` to reprocess**?
12. What is the single most important integration test proving the provider optimization actually works?

**Hints:** (1) `Collection<String>` vs. `Map<String,ExecutionContext>`. (2) Yes, the initial run needs full contexts. (3) Names serve as identities to match `StepExecution`s/checkpoints. (4) Saves roughly 11 minutes 58 seconds in re-partitioning, all else equal. (5) 100 names; the splitter checks the repository and selects what needs running. (6) Existing plans/checkpoints must stay stable. (7) No, only adjust execution concurrency. (8) No, restore the matching manifest version or stop. (9) Retries can still replay side effects; idempotency/transactions are needed. (10) Scoped per `StepExecution`; singletons still share state. (11) Restart preserves checkpoints and original identity; reprocessing is a new logical business run. (12) Fail one partition, restart the exact instance, and use a spy to verify `partition(...)` was skipped, `getPartitionNames(...)` was called, and final output matches.

## References

- [Spring Batch Reference 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): `Partitioner`, `PartitionNameProvider`, partition names, and restart mechanics.
- [Spring Batch 5.2 Javadoc — PartitionNameProvider](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/PartitionNameProvider.html): optional interface and `Collection<String> getPartitionNames(int)` contract.
- [Spring Batch 5.2 Javadoc — Partitioner](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/Partitioner.html): `Map<String, ExecutionContext> partition(int)`.
- [Spring Batch 5.2 Javadoc — SimpleStepExecutionSplitter](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/SimpleStepExecutionSplitter.html): determines worker executions on restart.
- [Spring Batch Reference — Step Scope and Late Binding](https://docs.spring.io/spring-batch/reference/step/late-binding.html): reading `stepExecutionContext` from worker readers/`StepExecution`s.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints, `ItemStream`, and state recovery.

> **Core takeaway:** `PartitionNameProvider` is a **restart performance optimization for partitioned steps**. Initially `Partitioner.partition(...)` still builds full contexts; once metadata is saved, restarts can call `getPartitionNames(...)` to retrieve names and restore historical contexts instead of re-splitting inputs. Correctness depends on **stable names, an immutable partition manifest, durable `JobRepository`, sound checkpoints, and replay-safe writers**. Use this interface when initial partitioning is costly, and verify with a crash/restart test including full data reconciliation.
