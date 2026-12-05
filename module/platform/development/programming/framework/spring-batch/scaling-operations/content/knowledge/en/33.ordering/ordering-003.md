# Stable Partition Keys: Preserving Order and Ownership When Scaling Spring Batch

## 1. Problem: Scaling Out Can Change Which Worker Processes a Record

A Spring Batch job calculates account balances from a stream of transaction events. Account `A` has three events with ascending `eventSequence`:

```text
A / sequence=101 / +100
A / sequence=102 / -30
A / sequence=103 / +20
```

When run sequentially, the balance goes from 0 to 90. However, when scaling via partitioning, the manager might assign event 101 to worker 1, 102 to worker 2, and 103 to worker 3. If worker 2 runs before worker 1, order-dependent logic (balances, order states, versioned updates) can break, even if each event is processed exactly once.

The usual solution is choosing a **stable partition key** so that all events belonging to the same **ordering unit** are routed to a deterministic **logical partition/bucket**. However, three concerns must be separated:

1. **Assigning the same key to the same bucket:** every event for account A belongs to bucket K.
2. **Enforcing order within the bucket:** the worker reads and applies A's events in exact sequence order.
3. **Keeping the mapping stable across restarts, rebalances, and failovers:** the same logical run must not silently move A to another bucket when the worker count changes.

A stable key solves **step 1** and enables steps 2 and 3; it **does not automatically create ordering or exactly-once effects**.

This lesson belongs to the **Ordering** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module focuses on scaling Spring Batch with multi-threaded steps, parallel steps, partitioning, and distributed architectures for large data workloads, while measuring bottlenecks, ensuring thread safety, handling retries/restarts, operating reliably, and selecting strategies grounded in actual resources. A **partition key** is a data-layer contract: choosing it poorly can introduce duplicates, gaps, race conditions, or incompatible checkpoints.

### Learning Objectives

After this lesson, you will be able to:

- Choose an immutable key aligned with **the unit requiring ordering**, rather than the current worker or thread.
- Distinguish **business key**, hash key, logical bucket, partition name, and physical worker.
- Build a deterministic, versioned mapping function with consistent encoding/normalization across systems.
- Pin the partition plan and `ExecutionContext` in Spring Batch 5.2 for safe restarts.
- Use `@StepScope` readers and writers with **sequence guards** and idempotency to protect ordering across retries/failovers.
- Handle worker scaling, skew/hot keys, Kafka/JMS/remote chunking, and rebalancing concerns.
- Write tests verifying *same-key affinity*, coverage, order, replay, and restart behavior.

> **Example Versions:** Spring Batch **5.2.x**, Spring Framework 6.x, Spring Boot 3.x, Java 17+; SQL examples use PostgreSQL. Points related to Kafka/JMS describe integration patterns alongside Spring Batch rather than defaults of every `PartitionHandler`/broker. If using Spring Batch 6.x or another transport, cross-check your actual version's API and semantics.

## 2. What Is a “Partition Key”? Five Distinct Concepts

| Concept | Example | Role |
| --- | --- | --- |
| **Business/ordering key** | `(tenantId=7, accountId=9001)` | Defines which events **must be processed in a single sequence** |
| **Canonical key bytes** | UTF-8 representation of `7:9001` under version v1 | Deterministic input for the hashing algorithm |
| **Hash/bucket mapping** | `bucket = hash(keyBytes) mod 16` | Maps the key to a **logical bucket** from 0 to 15 |
| **Partition identity in Batch** | `bucket-0007` → `workerStep:bucket-0007` | `StepExecution`/`ExecutionContext` identity for tracking and restart |
| **Physical worker** | Thread `batch-worker-3` or pod `worker-5` | *Ephemeral* resource currently executing that bucket |

Worker A today and worker B tomorrow can take turns processing **the same bucket 7** without the business key changing. Conversely, scaling workers from four to eight **should not** automatically change `bucketCount` from 4 to 8 within the same JobInstance.

### 2.1. Stable Key Differs from Stable Partition Assignment

A business key might be `accountId=9001`, unchanging over time. However:

\[
p = \operatorname{floorMod}(H(key), N)
\]

If `N` changes from 4 to 8, many keys **switch partitions** even though `H(key)` and the key itself did not change. Therefore, a stable contract needs at least:

```text
keyFields          = tenantId + accountId
canonicalFormat    = decimal-v1
hashAlgorithm      = sha256-v1
logicalBucketCount = 16
snapshotId         = events-2026-11-26-v3
partitionName      = bucket-0000 ... bucket-0015
```

All values are illustrative. `snapshotId` is only useful if it genuinely points to a frozen, verifiable input set; an arbitrary string does not turn mutating data into a snapshot.

### 2.2. Partition Key Is Not Necessarily the Database Primary Key

Depending on business requirements:

- Orders: if events for **the same order** require ordering, use `(tenantId, orderId)`.
- Accounts: if all balance mutations for **the same account** must serialize, use `(tenantId, accountId)`.
- IoT devices: if state updates for the same device must strictly increment version, use `(tenantId, deviceId)`.
- Per-customer aggregation: if a customer has multiple orders but **shared loyalty points** must not race, the key may be `customerId` instead of `orderId`.

**Choose the key based on the scope of shared side effects**, not on whichever column is easiest to hash. If two accounts both mutate a shared aggregate, partitioning solely by individual account may **not be enough** to serialize updates to that shared resource; you may need locking/transactions or redesigned aggregate boundaries.

### 2.3. Partition Key Differs from `JobParameters`

`JobParameters` (especially identifying parameters) define a **JobInstance**, such as `businessDate` and `manifestId`. The `Partitioner` uses some of those parameters to build the bucket plan for **a single run**.

Here, `partitionKey` is the **record/aggregate** key; never use `JobExecutionId`, container ID, or startup timestamp as a business partition key because they change across retries/restarts. If events for the same account land in different buckets just because the manager restarted, ordering is broken.

## 3. Three Invariants to Preserve

Let `k(e)` be the ordering key of event `e`; `b(e)` be the bucket recorded by the manager or ingestion; and `P_i` be the set of events belonging to bucket `i`.

**Invariant 1 — Same-key affinity:**

\[
\forall e_1,e_2,\quad
k(e_1)=k(e_2)\Rightarrow b(e_1)=b(e_2)
\]

**Invariant 2 — Each event belongs to exactly one logical bucket and the entire input is covered:**

\[
P_i\cap P_j=\varnothing\ (i\neq j),\qquad
\bigcup_i P_i=D
\]

**Invariant 3 — Per-key apply order:**

\[
seq(e_1)<seq(e_2)\ \land\ k(e_1)=k(e_2)
\Rightarrow apply(e_1)\prec apply(e_2)
\]

Where `D` is **the input set of the current snapshot/manifest**. Invariant 3 **does not follow automatically** from Invariant 1: a bucket may hold events for the right key yet process them asynchronously and commit them out of sequence.

### 3.1. Per-Key Ordering Differs from Global Ordering

Suppose:

```text
account A: A1 -> A2 -> A3
account B: B1 -> B2
```

Typically the requirement is **A1 before A2 before A3** and **B1 before B2**, while relative order between `A2` and `B1` does not matter. With 16 buckets, the two accounts can sit in two different buckets and run in parallel.

If the business requires **one unique global order** across all events, parallel partitioning usually cannot guarantee it on its own. In that case, you may need a commit coordinator/sequencer, a sequential thread at the sensitive stage, or a redesigned invariant decomposition.

### 3.2. “Same Bucket” Does Not Mean “Same Thread Forever”

When a worker crashes, a new worker can **take over the bucket**. This failover is valid if:

- The old worker has stopped or been **fenced** from causing side effects.
- The new worker accurately restores the checkpoint/snapshot and event sequence.
- Side effects already committed in the prior attempt are **not duplicated**, via transactions/idempotency.
- There is no window where two workers commit out of order concurrently.

Never bind a business key to a pod/IP address or thread index like `Thread.currentThread().getId()`; those values change on autoscale or redeploy.

## 4. Anti-Patterns When Choosing a Partition Key

| Selection Choice | Problem | Better Alternative |
| --- | --- | --- |
| `random.nextInt(workerCount)` | Events for the same aggregate can go to different workers | Deterministic hash on business key |
| `Thread.currentThread().getId()` | Varies by scheduler/JVM, does not represent data | Infrastructure-independent logical key |
| `JobExecutionId` as key | Changes when restarting a JobInstance | Contractual business key / manifest ID |
| `hash(key) % liveWorkerCount` | Membership changes constantly → events for the same key shift buckets | Fixed logical buckets; worker count is a separate resource concern |
| Default `Object.hashCode()` | May be identity hash, unstable across processes | Canonical bytes + versioned hash algorithm |
| Java `String.hashCode()` without cross-system encoding contract | `String.hashCode()` is deterministic in Java but does not automatically match Kafka/Go/Python or Unicode normalization | Shared codec and hash version, golden vectors |
| Including `eventSequence` in ordering key | Each event for the same account gets a different key → splits across buckets | Use account/aggregate ID; use sequence for **sorting** |
| Using mutable status like `NEW`/`PROCESSED` as key | Key changes during processing | Immutable business key |
| Using only `customerId` in a multi-tenant system | May collide customers with identical IDs across tenants | Composite key including tenant |
| Using `accountId + timestampNow` | Timestamp changes on every retry | Key composed solely of immutable identity |
| Hashing unnormalized user strings directly | Unicode/case/whitespace may map differently for the same logical identity | Versioned canonicalization |
| Querying `ORDER BY event_time` alone | Multiple events share timestamps, non-deterministic order | Key + unique sequence + explicit tie-breaker |

A stable hash **still has collisions**: two distinct business keys can map to the same bucket. This is **not an ownership bug**; the worker processes keys in the same bucket sequentially, and collisions only affect load balance. Do not demand “one key per bucket” unless the business genuinely needs a one-to-one mapping.

### 4.1. Changing a Business Key Is a Migration

If `accountId` values are merged or `tenantId` moves during restructuring, an aggregate's business key may change. Never switch keys silently mid-job. You need:

1. Input set and checkpoints frozen under the old key version.
2. Explicit mapping rules from old key to new key and an effective cutover boundary.
3. Guarantees that no old worker is still committing after cutover.
4. A replay/backfill plan and deduplication by logical operation ID.

An old event must never be applied in both the old bucket and the new bucket simply because an account mapping table was just updated.

## 5. Designing Hash Functions and Canonicalization Contracts

To keep keys stable across multiple JVMs, deployments, and potentially multiple programming languages, specify the exact **input bytes** and **transformation algorithm**. Simply saying “use a hash of the account” is insufficient.

An illustrative contract:

| Property | `sha256-decimal-v1` Convention |
| --- | --- |
| Business key fields | `tenantId` and `accountId`, both positive integers |
| Canonical text | `tenantId + ":" + accountId`, decimal ASCII, no leading zeros |
| Encoding | UTF-8 of canonical text |
| Hash | SHA-256, using all 32 bytes |
| Numeric interpretation | 32 bytes treated as **unsigned integer, big-endian** |
| Bucket | `hashUnsigned % logicalBucketCount` |
| Bucket count | E.g., 16, fixed in partition plan / JobInstance |
| Version | `sha256-decimal-v1`, stored alongside input/manifest/context |

### 5.1. Deterministic Java Bucket Calculation

```java
// StableBucketKey.java
package example.batch.ordering;

import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class StableBucketKey {
    public static final String HASH_VERSION = "sha256-decimal-v1";

    private StableBucketKey() {}

    public static int bucket(
            long tenantId, long accountId, int logicalBucketCount) {
        if (tenantId <= 0 || accountId <= 0 || logicalBucketCount <= 0) {
            throw new IllegalArgumentException("Invalid bucket key/plan");
        }

        String canonical = tenantId + ":" + accountId;
        byte[] bytes = canonical.getBytes(StandardCharsets.UTF_8);

        try {
            byte[] hash = MessageDigest.getInstance("SHA-256")
                    .digest(bytes);
            return new BigInteger(1, hash)
                    .mod(BigInteger.valueOf(logicalBucketCount))
                    .intValueExact();
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
```

Example invocation:

```java
int a = StableBucketKey.bucket(7L, 9001L, 16);
int b = StableBucketKey.bucket(7L, 9001L, 16);
assert a == b; // Same business key + same plan -> same bucket.
assert a >= 0 && a < 16;
```

This code uses a deterministic algorithm for **routing**, not for security or anonymizing accounts. SHA-256 has computational overhead; for high throughput, you can use a faster hash with a versioned contract and cross-language tests, or compute `bucket_id` **once at ingestion** and store it with the row.

### 5.2. Why Not Always Use Java `hashCode()`?

`String.hashCode()` is deterministic in Java and can be useful in pure-Java systems, but:

- Default object types can use **identity hashes**, which vary across processes.
- Java, Python, Kafka producers, and DBs may use **different hash functions and byte encodings**.
- Unicode can have two visually identical strings with different bytes (NFC/NFD), differing case, or whitespace.
- Even with a fixed hash, changing bucket count still shifts keys to different buckets.

For **string** keys like emails or device IDs, define a **versioned** normalization policy: Unicode NFC or not, case sensitivity, trimming, locale, and null/empty handling. Do not arbitrarily lowercase all emails if business identity rules differ.

For composite strings, avoid concatenating `tenant + ":" + customerId` when fields might contain `:`; use escaping or a **length-prefixed**/schema-based binary codec so two distinct pairs cannot produce identical canonical bytes.

### 5.3. Golden Vectors and Compatibility

A “golden vector” file should record:

```yaml
hashVersion: sha256-decimal-v1
logicalBucketCount: 16
cases:
  - tenantId: 7
    accountId: 9001
    # expectedBucket: computed by the reference implementation,
    # then fixed in the contract test before rollout.
  - tenantId: 7
    accountId: 9002
  - tenantId: 8
    accountId: 9001
```

This is a **contract test template**, not pre-computed hash results. When creating the actual test suite, compute once using the reference implementation, freeze expected buckets, and run **every producer/worker** against the same vectors. Never recompute expected values using the very function under test and claim compatibility is proven — such a test misses simultaneous changes to both expected and actual logic.

### 5.4. Bucket Count Is Part of the Plan Version

Worker count **does not equal** logical bucket count:

```text
Logical buckets   : 16, fixed for a JobInstance
Physical workers  : 4 today, 8 tomorrow
Assignments:
  worker A -> buckets [0, 4, 8, 12]
  worker B -> buckets [1, 5, 9, 13]
  worker C -> buckets [2, 6, 10, 14]
  worker D -> buckets [3, 7, 11, 15]
```

When scaling up workers, **reassign bucket ownership** to other workers instead of **changing the per-event bucket formula**. If you need to increase `logicalBucketCount` from 16 to 32, treat it as a **partition plan migration** and choose a safe cutover boundary rather than changing it mid-restart for an incomplete JobInstance.

## 6. Input Schema: Persisting Stable Buckets at Ingestion

PostgreSQL example with a source event table:

```sql
CREATE TABLE account_event_source (
    snapshot_id VARCHAR(120) NOT NULL,
    tenant_id BIGINT NOT NULL,
    account_id BIGINT NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    event_sequence BIGINT NOT NULL,
    delta NUMERIC(20, 2) NOT NULL,
    bucket_id INTEGER NOT NULL,
    hash_version VARCHAR(40) NOT NULL,
    PRIMARY KEY (snapshot_id, tenant_id, event_id),
    UNIQUE (snapshot_id, tenant_id, account_id, event_sequence),
    CHECK (bucket_id >= 0),
    CHECK (event_sequence > 0)
);

CREATE INDEX idx_source_snapshot_bucket_order
    ON account_event_source (
        snapshot_id, bucket_id,
        tenant_id, account_id, event_sequence, event_id
    );
```

At ingestion, compute `bucket_id` using `StableBucketKey.bucket(tenantId, accountId, 16)` and record `hash_version='sha256-decimal-v1'`. **The plan must be finalized before ingesting data**; if the bucket count changes, never mix rows from two plans without versioning or migration.

A logical snapshot can still be **appended to** mid-job if it is merely a label column on rows; that is **not yet an immutable snapshot**. You need a frozen manifest, transactional snapshot/version, or an immutable data-lake object set. When restarting from a checkpoint, both the item set and sort order must remain unchanged.

### 6.1. Defining Order When One Account Has Multiple Events

In this example, `event_sequence` increases **contiguously per `(tenant_id, account_id)`** starting at 1 when the account state is seeded accordingly. The unique constraint prevents two distinct events from sharing the same sequence within a snapshot. If the system spans multiple snapshots, an account's sequence must **continue monotonically across snapshots** with no duplicate events under different IDs, or appropriate versioning/ledger logic must be used.

Read SQL:

```sql
SELECT event_id, snapshot_id, tenant_id, account_id,
       event_sequence, delta, bucket_id
FROM account_event_source
WHERE snapshot_id = :snapshotId
  AND hash_version = :hashVersion
  AND bucket_id = :bucketId
ORDER BY tenant_id, account_id, event_sequence, event_id;
```

`ORDER BY` groups all events for the same account into one contiguous run ordered by sequence. If two accounts share a bucket, the reader can finish all of account A then B; no ordering is required between A and B. **Do not run parallel chunks inside the same bucket step** while strict ordering is required: two independent chunks can commit out of order even when the reader emits sorted rows.

### 6.2. Why Not Filter `processed = FALSE` When Using Positional Checkpoints?

Anti-pattern:

```sql
SELECT event_id, ...
FROM account_event_source
WHERE snapshot_id = :snapshotId
  AND bucket_id = :bucketId
  AND processed = FALSE
ORDER BY tenant_id, account_id, event_sequence;
```

If the writer also flips `processed=TRUE` in the same source table, the result set on restart **shrinks**. A position-checkpointed reader can skip past unprocessed rows. Instead, keep the **input snapshot immutable** and use a business ledger or target state for idempotent replay; if you must query mutable state, design a dedicated checkpoint/keyset protocol.

### 6.3. True Ordering Depends on Sequence Numbers and Event Sources

If the source contains events 101 and 103 while 102 has not arrived yet, the reader only sees 101 and 103. An `ORDER BY` will still return 103 after 101, **without knowing there is a gap at 102** unless there is a sequence invariant. In business logic requiring contiguous sequences, the writer must detect the gap and fail/retry with bounds, wait for backfill, or quarantine; never silently apply 103.

With event time or sources lacking a global per-aggregate sequence, you must define a valid total order **per key**: database transaction log position, version, or source-issued monotonic sequence. Timestamp alone is not always enough, especially with clock skew or multiple events sharing identical timestamps.

## 7. Spring Batch `Partitioner` Returning Immutable Logical Buckets

In Spring Batch 5.2, `Partitioner` implements:

```java
Map<String, ExecutionContext> partition(int gridSize);
```

**Map keys** are logical partition names. Spring Batch uses them to create `StepExecution`s named like `bucketWorkerStep:bucket-0007`; `ExecutionContext` carries `bucketId`, `bucketCount`, `hashVersion`, and `snapshotId` to the worker.

**`gridSize` is only a hint** for `Partitioner`/`StepExecutionSplitter` sizing; it does not force changing the hash modulo to match running JVM counts. Here, we **fix 16 logical buckets** and let worker parallelism remain a separate resource parameter.

### 7.1. Implementing `Partitioner` + `PartitionNameProvider`

```java
// StableBucketPartitioner.java
package example.batch.ordering;

import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.partition.support.PartitionNameProvider;
import org.springframework.batch.item.ExecutionContext;

public final class StableBucketPartitioner
        implements Partitioner, PartitionNameProvider {

    private final int logicalBucketCount;
    private final String snapshotId;

    public StableBucketPartitioner(int logicalBucketCount, String snapshotId) {
        if (logicalBucketCount <= 0 || snapshotId == null
                || snapshotId.isBlank()) {
            throw new IllegalArgumentException("Invalid bucket plan");
        }
        this.logicalBucketCount = logicalBucketCount;
        this.snapshotId = snapshotId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int ignoredGridSize) {
        Map<String, ExecutionContext> plan = new LinkedHashMap<>();
        for (int bucket = 0; bucket < logicalBucketCount; bucket++) {
            ExecutionContext context = new ExecutionContext();
            context.putLong("bucketId", bucket);
            context.putLong("bucketCount", logicalBucketCount);
            context.putString("hashVersion", StableBucketKey.HASH_VERSION);
            context.putString("snapshotId", snapshotId);
            plan.put(name(bucket), context);
        }
        return plan;
    }

    @Override
    public Collection<String> getPartitionNames(int ignoredGridSize) {
        List<String> names = new ArrayList<>(logicalBucketCount);
        for (int i = 0; i < logicalBucketCount; i++) {
            names.add(name(i));
        }
        return names;
    }

    private static String name(int bucket) {
        return String.format(Locale.ROOT, "bucket-%04d", bucket);
    }
}
```

**Important note on `PartitionNameProvider`:** Spring Batch can call `getPartitionNames(...)` on restart instead of re-invoking `partition(...)` to save plan computation. The returned name list **must match exactly** the keys returned by `partition(...)` on the initial run; historical contexts are restored from the repository by name. If the naming function changes between restarts, the framework may fail to correlate completed/failed partitions properly. <https://docs.spring.io/spring-batch/reference/5.2/scalability.html>

### 7.2. Why Ignoring `gridSize` Is Intentional

Suppose 16 buckets were created and `bucket-0005` holds a checkpoint mid-way through account A. If you restart with `gridSize=8` and the `Partitioner` changes the formula to `hash % 8`:

- Many keys from old bucket 5 move to other buckets.
- The old `bucket-0005` checkpoint **no longer represents the new dataset**.
- A partition already marked `COMPLETED` in metadata may mask events newly routed into it.
- Two partitions can contend over the same aggregate, causing reordering/duplicates.

Therefore, `gridSize` here only influences **handler resource allocation**, not partition mapping or names. The manager can schedule 16 logical partitions across 4 or 8 worker threads based on executor capacity.

**Sample limitation:** with 16 buckets and only 4 worker threads, some partitions must queue. Ensure the executor/handler has proper queue capacity and backpressure so tasks exceeding concurrency are not rejected. Do not feed 16 partitions into an executor with `maxPoolSize=4` and `queueCapacity=0` and wonder why submissions fail.

### 7.3. From `Partitioner` to Manager Step

```java
// Illustrative Spring Batch 5.2 wiring: the JobRepository,
// partitioner, bucketWorkerStep, and executor beans are configured separately.
@Bean
public Step bucketManagerStep(
        JobRepository jobRepository,
        @Qualifier("stableBucketPartitioner") Partitioner partitioner,
        @Qualifier("bucketWorkerStep") Step workerStep,
        @Qualifier("bucketExecutor") TaskExecutor executor) {

    return new StepBuilder("bucketManagerStep", jobRepository)
            .partitioner("bucketWorkerStep", partitioner)
            .step(workerStep)
            .gridSize(4) // Resource hint, does NOT change the 16 buckets.
            .taskExecutor(executor)
            .build();
}
```

Key imports include `org.springframework.batch.core.Step`, `org.springframework.batch.core.repository.JobRepository`, `org.springframework.batch.core.step.builder.StepBuilder`, `org.springframework.batch.core.partition.support.Partitioner`, and `org.springframework.core.task.TaskExecutor`.

In a real application, `StableBucketPartitioner` must be constructed from **the JobInstance's own plan**: `snapshotId`, `hashVersion`, and `logicalBucketCount` stored/verified at launch time. The snippet omits full job-scoped partitioner initialization because it depends on application/`JobParameters` strategy. **Never pull a fresh snapshot from the system clock or mutated config on restart.**

### 7.4. Distinguishing Partition Name, Worker Thread, and Consumer Instance

`bucketWorkerStep:bucket-0007` is a metadata identifier for a **logical partition**. It does not mean pod 7 or thread 7. When a task finishes and a thread picks up another bucket, the business partition key stays unchanged. After failover, a new instance can claim bucket 7 and resume from its checkpoint if scope/ownership is valid.

In **remote partitioning**, the manager sends `StepExecution`/context to worker processes rather than running a local executor, yet the principle of **stable partition names and context** remains identical. Backend metadata must see the same logical `JobRepository` to coordinate restarts.

## 8. `@StepScope` Worker Reading the Right Bucket and Preserving Order

First define the DTO passed across reader, processor, and writer:

```java
// AccountEvent.java
package example.batch.ordering;

import java.math.BigDecimal;

public record AccountEvent(
        String eventId,
        String snapshotId,
        long tenantId,
        long accountId,
        long sequence,
        BigDecimal delta,
        int bucketId
) {}
```

The reader receives the context of **the current partition**. Never use a singleton reader bean sharing a cursor across partitions, and never recompute bucket count from the number of live workers:

```java
// BucketReaderConfig.java
package example.batch.ordering;

import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BucketReaderConfig {

    @Bean("bucketEventReader")
    @StepScope
    public JdbcCursorItemReader<AccountEvent> bucketEventReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['bucketId']}") Long bucketId,
            @Value("#{stepExecutionContext['bucketCount']}") Long bucketCount,
            @Value("#{stepExecutionContext['hashVersion']}") String hashVersion,
            @Value("#{stepExecutionContext['snapshotId']}") String snapshotId) {

        if (bucketId == null || bucketCount == null
                || bucketCount <= 0 || bucketId < 0
                || bucketId >= bucketCount
                || !StableBucketKey.HASH_VERSION.equals(hashVersion)
                || snapshotId == null || snapshotId.isBlank()) {
            throw new IllegalArgumentException("Invalid partition context");
        }

        return new JdbcCursorItemReaderBuilder<AccountEvent>()
                .name("bucketEventReader")
                .dataSource(dataSource)
                .sql("""
                    SELECT event_id, snapshot_id, tenant_id, account_id,
                           event_sequence, delta, bucket_id
                    FROM account_event_source
                    WHERE snapshot_id = ? AND hash_version = ?
                      AND bucket_id = ?
                    ORDER BY tenant_id, account_id, event_sequence, event_id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setString(1, snapshotId);
                    ps.setString(2, hashVersion);
                    ps.setLong(3, bucketId);
                })
                .rowMapper((rs, rowNum) -> new AccountEvent(
                        rs.getString("event_id"),
                        rs.getString("snapshot_id"),
                        rs.getLong("tenant_id"),
                        rs.getLong("account_id"),
                        rs.getLong("event_sequence"),
                        rs.getBigDecimal("delta"),
                        rs.getInt("bucket_id")))
                .saveState(true)
                .build();
    }
}
```

**Why is `@StepScope` needed?** Bucket 3's context differs from bucket 7's, and `JdbcCursorItemReader` holds stateful cursor state. Each `StepExecution` must have its own reader instance under partitioning. However, `@StepScope` **does not make a reader thread-safe if multiple threads share the same StepExecution**. For strict ordering, the sample worker step **does not attach `taskExecutor(...)` to run concurrent chunks**.

### 8.1. Ordering From SQL Through Commit

To achieve per-key ordering, all of these must hold together:

1. The reader query has `ORDER BY tenant_id, account_id, event_sequence, event_id`.
2. A worker step processes **chunks sequentially** for its bucket.
3. The processor does not spawn async work that lets the writer commit results out of order.
4. The writer checks the **expected sequence** at the DB rather than blindly trusting arrival order.
5. On retry/restart, an already-committed event may be re-read without re-applying its side effect.

If a tasklet/processor triggers an async REST call and returns before the future finishes, writer invocation order may diverge from side-effect order. When external systems truly require ordering, you need a **downstream queue/operation sequencer** or APIs supporting conditional versioning/idempotency.

### 8.2. Limits of Cursor Checkpoints

`saveState(true)` lets `ItemStream` persist checkpoints via the reader's built-in tracking. This is safe only when **the input snapshot and record order are immutable**. If an event with a smaller sequence is inserted into an already-running snapshot, the old cursor position no longer accurately reflects progress.

The goal is not “never re-read an event”; the goal is **never miss a sequence** and **never double-apply a side effect**. Combine context checkpoints with an operation ledger and sequence guard in the writer.

## 9. Writer Protecting Order, Bucket Scope, and Replay

A sorted `ORDER BY` read is not enough: a stale worker could commit after failover, two processes could attempt the same event, or a broker could redeliver the same chunk. Therefore, the **DB commit** must verify both sequence and operation ID.

### 9.1. Target Table and Idempotency Ledger

```sql
CREATE TABLE account_state (
    tenant_id BIGINT NOT NULL,
    account_id BIGINT NOT NULL,
    balance NUMERIC(20, 2) NOT NULL,
    last_sequence BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, account_id)
);

CREATE TABLE applied_account_event (
    tenant_id BIGINT NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    account_id BIGINT NOT NULL,
    event_sequence BIGINT NOT NULL,
    delta NUMERIC(20, 2) NOT NULL,
    PRIMARY KEY (tenant_id, event_id),
    UNIQUE (tenant_id, account_id, event_sequence)
);
```

Accounts must be **seeded** with consistent `balance` and `last_sequence` before the job runs. For brand-new accounts starting at sequence 1, `last_sequence=0`. For accounts with history from prior batches, seed the last committed value — **never reset to 0** if incoming events continue the sequence.

**Business semantics of the two unique constraints:**

- `(tenant_id,event_id)`: one logical event ID is applied at most once, even if it appears across multiple batch runs.
- `(tenant_id,account_id,event_sequence)`: one sequence slot for an account belongs to only one logical event; two different event IDs sharing the same sequence are rejected.

If inputs allow **updating/correcting** an already-committed event, do not reuse the old ID with a different payload to overwrite it. Design a **compensating event** or a new business version with explicit identity.

### 9.2. `@StepScope` Writer Enforcing Key and Sequence

Example using Spring JDBC. The writer **does not start its own transaction** because `StepBuilder.chunk(..., transactionManager)` already manages one transaction per chunk. `JdbcTemplate` must share the worker step's DataSource/transaction manager.

```java
// BucketWriterConfig.java
package example.batch.ordering;

import java.math.BigDecimal;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
public class BucketWriterConfig {

    private record StoredEvent(
            long accountId, long sequence, BigDecimal delta) {}

    @Bean("bucketEventWriter")
    @StepScope
    public ItemWriter<AccountEvent> bucketEventWriter(
            JdbcTemplate jdbc,
            @Value("#{stepExecutionContext['bucketId']}") Long bucketId,
            @Value("#{stepExecutionContext['bucketCount']}") Long bucketCount,
            @Value("#{stepExecutionContext['hashVersion']}") String hashVersion,
            @Value("#{stepExecutionContext['snapshotId']}") String snapshotId) {

        if (bucketId == null || bucketCount == null
                || bucketCount <= 0 || bucketCount > Integer.MAX_VALUE
                || bucketId < 0 || bucketId >= bucketCount
                || !StableBucketKey.HASH_VERSION.equals(hashVersion)
                || snapshotId == null || snapshotId.isBlank()) {
            throw new IllegalArgumentException("Invalid worker partition");
        }
        int bucketCountValue = Math.toIntExact(bucketCount);
        int assignedBucket = Math.toIntExact(bucketId);

        return chunk -> {
            for (AccountEvent e : chunk.getItems()) {
                if (e == null || e.eventId() == null
                        || e.eventId().isBlank()
                        || e.tenantId() <= 0 || e.accountId() <= 0
                        || e.sequence() <= 0 || e.delta() == null
                        || !snapshotId.equals(e.snapshotId())
                        || e.bucketId() != assignedBucket
                        || StableBucketKey.bucket(
                                e.tenantId(), e.accountId(),
                                bucketCountValue) != assignedBucket) {
                    throw new IllegalStateException(
                            "Event outside assigned bucket/snapshot");
                }

                // PostgreSQL: claim event ID in the same transaction as the business write.
                int inserted = jdbc.update("""
                    INSERT INTO applied_account_event
                        (tenant_id, event_id, account_id,
                         event_sequence, delta)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT (tenant_id, event_id) DO NOTHING
                    """,
                    e.tenantId(), e.eventId(), e.accountId(),
                    e.sequence(), e.delta());

                if (inserted == 0) {
                    // Redelivery of the same logical event. Verify payload.
                    StoredEvent old = jdbc.queryForObject("""
                        SELECT account_id, event_sequence, delta
                        FROM applied_account_event
                        WHERE tenant_id = ? AND event_id = ?
                        """,
                        (rs, rowNum) -> new StoredEvent(
                                rs.getLong("account_id"),
                                rs.getLong("event_sequence"),
                                rs.getBigDecimal("delta")),
                        e.tenantId(), e.eventId());

                    if (old == null
                            || old.accountId() != e.accountId()
                            || old.sequence() != e.sequence()
                            || old.delta().compareTo(e.delta()) != 0) {
                        throw new IllegalStateException(
                                "Duplicate event ID with different payload");
                    }
                    continue; // Already committed previously; do not add to balance.
                }

                // Accept only the next event for this exact account.
                long expectedPrevious = Math.subtractExact(e.sequence(), 1L);
                int updated = jdbc.update("""
                    UPDATE account_state
                       SET balance = balance + ?,
                           last_sequence = ?
                     WHERE tenant_id = ?
                       AND account_id = ?
                       AND last_sequence = ?
                    """,
                    e.delta(), e.sequence(),
                    e.tenantId(), e.accountId(), expectedPrevious);

                if (updated != 1) {
                    // Missing previous event, stale writer, or unseeded account.
                    // Exception causes the chunk transaction to roll back the marker as well.
                    throw new IllegalStateException(
                            "Out-of-order event or missing account: "
                            + e.eventId());
                }
            }
        };
    }
}
```

**Transactions are vital.** If the marker were inserted and committed separately before updating `account_state`, a crash would leave a “done” marker while the balance remained unchanged. In the sample, the Spring Batch worker step opens one transaction per chunk; if `UPDATE` fails, the just-inserted marker also rolls back. Never put `REQUIRES_NEW` on the marker operation.

**Per-account order is proven by the DB condition:** event sequence 103 is applied only if `last_sequence=102`. If 102 has not committed yet, `UPDATE` returns 0, and the worker fails/rolls back the chunk. Retrying after 102 is applied can succeed. Never skip event 102 just to “keep throughput moving”.

**Worker contention:** if A and B both try event sequence 102, the unique marker/transaction and `last_sequence` guard prevent both transactions from committing a double effect in the database. This **does not replace** fencing when a stale worker could cause external HTTP/email side effects outside the DB.

**Replay scenarios:** if event 102 already committed in a prior attempt, the ledger contains the same event ID and payload, so the writer skips it. But if a new attempt receives a **different** ID for the same `(tenant,account,sequence)`, the second unique constraint rejects it; never treat it as a “valid duplicate” merely because the sequence matches.

### 9.3. Wiring Reader/Writer Into a Sequential Worker Step

```java
// BucketWorkerStepConfig.java
package example.batch.ordering;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class BucketWorkerStepConfig {

    @Bean("bucketWorkerStep")
    public Step bucketWorkerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("bucketEventReader")
            JdbcCursorItemReader<AccountEvent> reader,
            @Qualifier("bucketEventWriter")
            ItemWriter<AccountEvent> writer) {

        return new StepBuilder("bucketWorkerStep", jobRepository)
                .<AccountEvent, AccountEvent>chunk(100, transactionManager)
                .reader(reader)
                .writer(writer)
                .build(); // Do not attach .taskExecutor(...) inside the bucket step.
    }
}
```

This is an **illustrative worker step**, not a complete application. When the metadata DB and business DB use different DataSources/transaction managers, **business commits and checkpoints are not automatically atomic**. An idempotent writer handles replay when checkpoints lag behind; if metadata gets ahead of business data due to WAL loss on another DB, you need **manifest-to-ledger reconciliation** to detect lost events.

### 9.4. What Happens When Processing 100 Events in One Chunk?

Suppose an account has sequences 1..100, returned by the reader in sequence order:

- `chunk(100, tx)` starts a transaction in the worker step.
- The writer sequentially inserts markers + updates `last_sequence=1,2,...,100` within **the same transaction**.
- If event 80 is invalid, the transaction rolls back all 79 preceding markers/updates.
- If the DB commits successfully but the worker crashes before metadata is updated, a restart may re-read the 100 events; the writer sees the markers and does not re-apply them.

In PostgreSQL, SQL statements sharing the same connection/transaction see earlier updates from that same transaction. Thus `last_sequence = expectedPrevious` continues to hold for 2,3,...,100 within one chunk.

Do not use this exact check if the business allows **intentional sequence gaps**; replace `expectedPrevious=seq-1` with an invariant/version contract matching the source. In this example, **contiguous sequence** is an explicit assumption used to catch out-of-order and missing events.

### 9.5. Why Is Correctness Better Than Locking by Account Alone?

`SELECT ... FOR UPDATE` can serialize transactions per account, but if worker B arrives first with sequence 103, the lock merely lets B run **first** without knowing it should wait for 102. You need an **expected sequence/previous version guard** or an explicit sequencer. Locks solve contention; sequence guards enforce **valid ordering**.

In some systems, item processing runs in parallel and results are **resequenced** before commit. That is a different architecture: it requires per-key buffers, gap timeouts, duplicate detection, watermarks, and ownership/fencing. Simply adding executor threads and hoping DB locks create proper ordering is never enough.

## 10. Kafka, JMS, and Remote Chunking: A Stable Key Alone Does Not Preserve Order

In a system reading through a broker, the term “partition” can refer to a **Kafka topic partition**, a **Spring Batch `StepExecution` partition**, or an **application logical bucket**. These three concepts do not automatically align.

| System | Distribution Unit | Default Ordering Usually Available | What Is Not Automatically Guaranteed |
| --- | --- | --- | --- |
| **Spring Batch local/remote partitioning** | `StepExecution` + `ExecutionContext` | Sequential worker step reading with `ORDER BY` | If the worker runs async internally or partitions wrongly, per-key order breaks |
| **Spring Batch remote chunking** | `ChunkRequest<T>` sent via message broker | Order in which the manager reads/assembles chunks | Competing consumer workers can commit chunks out of order |
| **Kafka** | Topic partitions + offsets | Record order within **one topic partition** | Global order across partitions; same key staying in partition when partition count/partitioner changes |
| **JMS queue** | Message deliveries | Depends on broker, consumer session, and concurrency | A business key automatically pinned to one worker and committed by event sequence |
| **Custom DB worker/task queue** | Task claim/lease | Claim, lock, transaction, and sequence guard rules | A consumer polling extra work while preserving exact order |

### 10.1. Kafka Only Has Partition Order, Not Automatic Per-Business-Key Order

When a Kafka producer sends events for the same account with **the same record key**, a fixed partitioner, and a stable partition count, they normally land in **the same topic partition**. Kafka maintains an offset order **within that partition**; a consumer group assigns topic partitions to consumers.

However, distinguish two statements:

1. A Kafka partition stores records **ordered by offset**.
2. A Spring Batch/consumer application **applies side effects in exact business sequence**.

The first statement does not prove the second if the consumer spawns async tasks, fires APIs without awaiting completion, retries cause redelivery, or a record goes to another partition because key/hash topology changed.

Furthermore, independent producers can emit events for the same account out of expected business order. Kafka appends in partition arrival order rather than rewriting them into `eventSequence=101,102,103`. If exact **business sequence** is required, you still need authoritative sequences and guards at the destination.

### 10.2. When Increasing Kafka Topic Partition Count

Suppose a topic starts with 8 partitions and the producer hashes modulo partition count. After scaling to 16, some keys map to new partitions. Records for the same account before and after cutover can sit **in two different partitions**, and consumers can process them concurrently.

Options:

- Keep topic partition count fixed for stages requiring strict ordering and scale via **consumer assignments** rather than changing partition counts.
- Plan a migration/cutover: stop or fence old producers/consumers, drain/commit offsets, switch to versioned routing, and start fresh once the boundary is confirmed.
- Use **logical buckets** decoupled from Kafka partition counts along with a routing layer/explicit partition contract to map buckets stably.
- Use a **sequence-aware sink** enforcing `last_sequence` to detect misordering on incidents; do not treat sink guards as self-healing without recovering missing records.

**Never assume `StableBucketKey` from Section 5 produces the same Kafka partition as Kafka's default partitioner.** If alignment is required, configure an explicit partitioner and test with the same codec/algorithm. For an existing Kafka topic, changing the producer's hashing algorithm is also a data-topology change.

### 10.3. JMS Queues: `JMSXGroupID` Is Broker-Dependent

Basic JMS defines queues and deliveries, while some brokers like ActiveMQ/Artemis support **message groups** routing messages with the same group affinity to one consumer:

```text
event.accountId = 9001
JMSXGroupID     = "tenant-7:account-9001"

event.accountId = 9002
JMSXGroupID     = "tenant-7:account-9002"
```

Behavior depends on broker/provider, message producer, listener/session, acknowledgement, and consumer failure handling. **Never treat `JMSXGroupID` as an exactly-once or cross-failover DB commit ordering guarantee.** If a listener hands messages off to an executor for async processing, delivery order to the listener can still be broken at the side-effect layer.

Having one message group per account with huge numbers of keys can create overhead; conversely, one shared group for all accounts eliminates parallelism. Measure against your broker's topology and retention/group-eviction behavior.

### 10.4. Remote Chunking Can Break Order Even If the Manager Reader Sorts

For example, the manager reads `A101, A102, A103` and creates:

```text
ChunkRequest #11 : [A101, A102]
ChunkRequest #12 : [A103]
```

The broker delivers `#11` to worker X and `#12` to worker Y. Worker Y runs faster and attempts to commit A103 **before A101/A102**. The `sequence guard` in Section 9 rejects A103 because `last_sequence` is not 102 yet.

The guard protects **correctness**, but that does not mean the workload will finish if request #12 keeps retrying ahead of #11 or gets sent to a DLQ. When business logic demands strict ordering, you need a **key-based serialization/routing** mechanism:

- Assemble chunks so each chunk holds only one aggregate or a group of keys with clear ownership, then route by bucket/group.
- A logical bucket has only **one active consumer/owner allowed to commit** at a time, with fencing when ownership changes.
- If a bucket has multiple in-flight requests, enforce sequence order or use a per-key buffer/resequencer with gap/timeout policies.
- Maintain idempotency for request redelivery and a ledger for business operations.

Spring Batch's **default remote chunking** does not automatically turn a payload `business key` into a Kafka partition/JMS group key or guarantee that all chunks for an account are processed sequentially by one worker. If those semantics are needed, design and test the messaging/dispatch layer accordingly.

### 10.5. Do Not Confuse Correlation with Partition Key

`ChunkRequest.sequence`/`jobId`, `JMSCorrelationID`, and `event.accountId` serve different purposes:

| Value | Used For | Cannot Substitute For |
| --- | --- | --- |
| `jobId` / run identity | Identifying the manager's job | Per-account ordering unit |
| `ChunkRequest.sequence` | Matching requests/replies in a job context | System-wide monotonic business event sequence |
| `JMSCorrelationID` | Routing/correlating responses | Business operation ID preventing duplicate commits |
| `(tenantId,accountId)` | Determining aggregate owner | Chunk/manager reply correlation |
| `eventId` | Unique logical event/idempotency | Bucket affinity or absolute order |

One chunk can contain **multiple accountIds**. Tagging it with the first account's `JMSXGroupID` does not prove all remaining items are routed properly. To keep strict per-account order, adjust **chunk assembly** or use a well-defined owner-per-key/bucket architecture.

## 11. Rebalance and Failover: Move Workers, Never Mutate Logical Buckets

A solid plan has more logical buckets than workers, allowing buckets to move without changing record hashes:

```mermaid
flowchart TB
    M["Manager / JobInstance: snapshot=v3, 16 buckets"] --> P["StableBucketPartitioner"]
    P --> B0["bucket-0000"]
    P --> B1["bucket-0001"]
    P --> B2["bucket-0002"]
    P --> BX["... bucket-0015"]
    B0 --> WA["Worker A"]
    B1 --> WB["Worker B"]
    B2 --> WC["Worker C"]
    BX --> WD["Worker D"]
    DB[("Business DB: event ledger + last_sequence")]
    WA --> DB
    WB --> DB
    WC --> DB
    WD --> DB
```

When worker B dies, the manager can reassign `bucket-0001` to another worker after verifying ownership and metadata state. **There is no need to recompute `hash % newWorkerCount`.**

### 11.1. Five Steps for Ownership Handover

1. **Stop dispatching work to the old owner** of the logical bucket, or verify the old owner is truly dead/fenced.
2. **Establish the latest verified checkpoint/sequence** from the database, not merely in-memory logs.
3. **Restore the bucket with the same name, hashVersion, bucketCount, and snapshotId** within the same JobInstance.
4. **Controlled replay** of events whose commit state is uncertain; operation ID + unique ledger prevent double effects.
5. **Allow new concurrency only** when no two workers can commit for the same aggregate in two places without transactional coordination.

With **local partitioning**, Spring Batch's `StepExecutionSplitter` and repository help identify which partitions need restarting. However, a new manager must not assume an old worker is dead solely from a heartbeat timeout; in topologies prone to split-brain, operational-level coordination/fencing is required.

### 11.2. Is Changing `gridSize` Across Restarts Always Dangerous?

Changing the **`gridSize` hint** or worker count does not necessarily break correctness if `Partitioner` and `PartitionNameProvider` still return **the exact same logical partition identities** and Spring Batch reuses persisted contexts. What is dangerous is changing **the actual partition plan**: bucket count, ranges, naming, snapshot, or hash algorithm of the same JobInstance.

Per Spring Batch 5.2 APIs, `SimpleStepExecutionSplitter` may ignore the grid size hint on restart in order to recover the `StepExecution`s that must re-run. Never write logic assuming every call to `partition(gridSize)` will run fresh and regenerate the exact same context set.

### 11.3. When Changing `hashVersion` or `bucketCount`

A migration can follow this sequence:

```text
v1: hash=sha256-decimal-v1, bucketCount=16, snapshot=v3
  1. Stop accepting new input into the v1 plan.
  2. Drain/fence v1 workers.
  3. Finalize committed watermark by eventId/sequence; reconcile gaps.
  4. Create new snapshot/manifest and v2 plan.

v2: hash=sha256-decimal-v1, bucketCount=32, snapshot=v4
  5. Write new bucket_id for the v2 event set.
  6. Create a valid JobInstance/version per business rules.
  7. Run v2 with sequence guards and idempotency.
```

If business rules require an account to continue from `last_sequence=200`, the v2 job must start at 201; do not reset to 1 just because the bucket mapping changed. Previously committed events retain old `eventId`s for deduplication; legitimate adjustment events need new IDs/versions with clear semantics.

**Consistent hashing** reduces the fraction of keys remapped when node counts change, but does not solve event ordering/restart by itself: ring membership, virtual node counts, hash versions, and ownership cutover must still be managed. For an active JobInstance, fixed logical buckets are usually easier to audit and recover than silently shifting a ring based on live workers.

### 11.4. Remote Worker Receiving Duplicate Assignments for the Same Bucket

If manager A times out and manager B reassigns a bucket while A is still running, **the same key can be committed concurrently**, even if the hash function is completely sound. This is an **ownership/fencing** failure, not a hashing bug.

At the DB layer, `last_sequence` compare-and-set and unique ledgers mitigate double business commits. For external APIs or messaging, you need a **run/partition epoch** checked by downstream, or route side effects through an outbox/command sequencer. Never rely on an in-memory “I am owner” flag alone as proof of safety during failover.

## 12. Hot Keys and Skewed Load Distribution

A stable partition key can cause **skew**: one account has 500,000 events while thousands of others have only 1–2 events. If all events for that hot account must follow strict order, they **cannot be arbitrarily split across concurrent workers and committed in arbitrary order**.

### 12.1. Optimizing Without Breaking Invariants

| Situation | Improvement | What Must Be Preserved |
| --- | --- | --- |
| Many accounts packed into too few buckets | Increase **logical bucket count in a new run/version** | Never alter mapping across restarts of the current run |
| One bucket holds many small accounts | Move **the whole bucket** to a healthier worker; rebalance assignments | Only one active owner per bucket |
| One huge account requires strict ordering | Optimize I/O, batch SQL, caching, or split *pure* compute before serial commit | Business commit order by sequence |
| Aggregate uses truly associative/commutative operations | Map-reduce across sub-partitions then merge systematically | Prove associativity/commutativity and business semantics |
| Account/event processing hits API rate limits | Tune concurrency to quota, apply backpressure | Never apply duplicates or skip sequences |
| Hot DB row lock | Shorten transaction duration, use staged processing/reducers | `last_sequence` and idempotency remain source of truth |

### 12.2. The Mistake of “Salting Keys” to Split a Hot Account

`bucket = hash(accountId + randomSalt) % N` scatters events A101, A102, A103 across multiple workers. If the business only counts events via commutative addition with a final reducer, salting **can be valid** under a redesigned pipeline.

But for sequential state transitions like `OPEN → PAID → REFUNDED` or sequence-dependent balance updates:

```text
A101 -> A102 -> A103
     becomes
bucket 1: A101, A103
bucket 7: A102
```

You cannot simply “sort each bucket” and recover global per-account ordering. When high throughput is needed for a hot account, **redesign the compute/commit model** rather than randomly breaking the key.

### 12.3. Choosing Logical Bucket Count

Too few buckets: a handful of workers hog the work, starving parallelism. Too many buckets: `JobRepository` creates excessive `StepExecution`s, causing heavy metadata transaction and dispatch overhead. You can choose more buckets than your target worker concurrency to aid load balancing, though there is no rigid rule like “always 4 × CPU count”.

Measure histograms of event counts and processing times **per bucket and per key**, not just total row counts. Equal-sized ID ranges can still have vastly different **weights** if event logic or downstream latencies differ.

## 13. Post-Run Audits and SQL Checks for Partition Keys

A `COMPLETED` job does not prove events for the same account actually landed in the same bucket. Verify at **the source, the assignment plan, and the target data**.

### 13.1. Detecting a Key Routed to Multiple Buckets in the Same Snapshot

```sql
SELECT snapshot_id,
       tenant_id,
       account_id,
       COUNT(DISTINCT bucket_id) AS distinct_buckets,
       MIN(bucket_id) AS min_bucket,
       MAX(bucket_id) AS max_bucket,
       COUNT(*) AS event_count
FROM account_event_source
WHERE snapshot_id = :snapshotId
GROUP BY snapshot_id, tenant_id, account_id
HAVING COUNT(DISTINCT bucket_id) > 1;
```

Expected result is **0 rows**. This query verifies **same-key affinity of written data** within the snapshot, though if all events for a key were uniformly assigned to **the wrong bucket**, it will not catch that. Hence ingestion also needs a validator recomputing buckets via an independent implementation/golden vectors.

### 13.2. Detecting Records That Mismatch the Plan

Suppose the system maintains a manifest mapping table verified in a separate step:

```sql
CREATE TABLE approved_key_bucket (
    snapshot_id VARCHAR(120) NOT NULL,
    tenant_id BIGINT NOT NULL,
    account_id BIGINT NOT NULL,
    expected_bucket INTEGER NOT NULL,
    hash_version VARCHAR(40) NOT NULL,
    PRIMARY KEY (snapshot_id, tenant_id, account_id)
);
```

Compare:

```sql
SELECT e.snapshot_id, e.tenant_id, e.account_id,
       e.event_id, e.bucket_id, m.expected_bucket
FROM account_event_source e
LEFT JOIN approved_key_bucket m
  ON m.snapshot_id = e.snapshot_id
 AND m.tenant_id = e.tenant_id
 AND m.account_id = e.account_id
WHERE e.snapshot_id = :snapshotId
  AND (
       m.account_id IS NULL
       OR e.bucket_id <> m.expected_bucket
       OR e.hash_version <> m.hash_version
  );
```

Result should also be **empty**. The mapping table must be built from an approved and verified plan/manifest; if both source and mapping table were computed using **the exact same buggy implementation**, this query will “match” even when routing is wrong. That is why Section 5 emphasizes golden vectors and cross-language tests.

### 13.3. Finding Uncommitted Business Events

In the sample model, markers are keyed by `(tenant_id,event_id)`:

```sql
SELECT e.tenant_id,
       e.account_id,
       e.event_sequence,
       e.event_id
FROM account_event_source e
LEFT JOIN applied_account_event a
  ON a.tenant_id = e.tenant_id
 AND a.event_id = e.event_id
WHERE e.snapshot_id = :snapshotId
  AND a.event_id IS NULL
ORDER BY e.tenant_id, e.account_id, e.event_sequence;
```

For a fully processed snapshot with no permitted skips, expected result is **0 rows**. If events were legitimately skipped, the audit must capture the skip reason; never silently treat missing rows as success.

If `account_event_source` and `applied_account_event` reside in **two different databases**, a direct JOIN on one DB is unavailable without federation/staging. Export two consistent snapshots or build a reconciliation service; never assume distributed transactions merely from writing an SQL query.

### 13.4. Finding Payload Mismatches on Committed Events

```sql
SELECT e.tenant_id, e.account_id, e.event_id,
       e.event_sequence, e.delta,
       a.account_id AS applied_account,
       a.event_sequence AS applied_sequence,
       a.delta AS applied_delta
FROM account_event_source e
JOIN applied_account_event a
  ON a.tenant_id = e.tenant_id AND a.event_id = e.event_id
WHERE e.snapshot_id = :snapshotId
  AND (
       e.account_id <> a.account_id
       OR e.event_sequence <> a.event_sequence
       OR e.delta <> a.delta
  );
```

Same logical event ID with a different payload violates the contract. Do not “fix” it by deleting the marker and re-executing if old side effects already committed; use **compensation or an adjustment event with its own identity**.

### 13.5. Observing Load Skew Across Buckets

```sql
SELECT bucket_id,
       COUNT(*) AS event_count,
       COUNT(DISTINCT (tenant_id, account_id)) AS key_count,
       MIN(event_sequence) AS min_sequence,
       MAX(event_sequence) AS max_sequence
FROM account_event_source
WHERE snapshot_id = :snapshotId
GROUP BY bucket_id
ORDER BY event_count DESC, bucket_id;
```

`MIN/MAX(event_sequence)` here is **strictly observational** and must never be interpreted as ordering across different accounts. Even with identical event counts, one bucket may run heavier if DB queries, business processing, or external API calls for its keys are slower.

### 13.6. Inspecting `StepExecution` and Partition Timing

```sql
SELECT STEP_NAME,
       STATUS,
       READ_COUNT,
       WRITE_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT,
       START_TIME,
       END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
  AND STEP_NAME LIKE 'bucketWorkerStep:bucket-%'
ORDER BY STEP_NAME;
```

`StepExecution` reflects execution status from Spring Batch's perspective, **not a per-event audit**. To verify whether specific records committed in exact sequence, inspect `applied_account_event`/`account_state` and the source manifest.

## 14. Testing Stability of Keys, Plans, and Ordering

### 14.1. Unit Tests for `Partitioner`

```java
// StableBucketPartitionerTest.java
package example.batch.ordering;

import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class StableBucketPartitionerTest {

    @Test
    void partitionNamesAndScopesDoNotDependOnWorkerGridSize() {
        StableBucketPartitioner partitioner =
                new StableBucketPartitioner(16, "snapshot-v3");

        var first = partitioner.partition(4);
        var afterScale = partitioner.partition(8);

        assertEquals(16, first.size());
        assertEquals(first.keySet(), afterScale.keySet());
        assertEquals(Set.copyOf(first.keySet()),
                     Set.copyOf(partitioner.getPartitionNames(2)));

        for (String name : first.keySet()) {
            assertEquals(first.get(name).getLong("bucketId"),
                         afterScale.get(name).getLong("bucketId"));
            assertEquals(first.get(name).getLong("bucketCount"),
                         afterScale.get(name).getLong("bucketCount"));
            assertEquals("snapshot-v3",
                         afterScale.get(name).getString("snapshotId"));
        }
    }

    @Test
    void sameBusinessKeyMapsToSameBucket() {
        int original = StableBucketKey.bucket(7, 9001, 16);
        for (int i = 0; i < 100; i++) {
            assertEquals(original, StableBucketKey.bucket(7, 9001, 16));
        }
        assertTrue(original >= 0 && original < 16);
    }
}
```

This test proves **the current function returns consistent results** and the plan does not depend on `gridSize`, but it **does not detect** if both producer and worker versions changed the algorithm simultaneously. Therefore, add *golden vector tests* with expected buckets **frozen in contract docs**, alongside cross-language/codec tests.

### 14.2. Testing the Writer With Out-of-Order Events

Assume `account_state(tenant=7, account=9001, balance=0, last_sequence=0)` in a real PostgreSQL integration test:

| Writer Invocation Order | Expected DB Outcome |
| --- | --- |
| `A1` | Commit, balance changes, `last_sequence=1` |
| `A1` second time with same eventId/payload | Idempotent no-op, `last_sequence` remains 1 |
| `A3` when A2 has not arrived | Out-of-order error; transaction rolls back A3 marker |
| `A2` | Commit, `last_sequence=2` |
| `A3` after A2 | Commit, `last_sequence=3` |
| `A2'` with different eventId but `sequence=2` | Unique/mismatch error, no commit |
| `A3` with same eventId but different amount | Fails mismatch check, balance unchanged |
| Event from another account claiming A's bucketId | Scope/hash guard rejects if hash does not match |

**Warning:** events from two different accounts can genuinely share a bucket. An item for account B carrying the same `bucketId` as A is valid **if** hash(B) == assigned bucket. Tests must pick key pairs that deterministically hash to different buckets rather than assuming every distinct accountId hashes to a distinct bucket.

### 14.3. Testing Full Chunk Rollback

Send a chunk containing `A1` and `A3` while `last_sequence=0`. A1 can update state inside the transaction, but A3 lacks A2 so the writer throws an exception. After rollback:

- `account_state.last_sequence` remains 0;
- `balance` retains its initial value;
- `applied_account_event` contains no A1/A3 markers;
- retrying the chunk after fixing input and completing sequences succeeds.

If marker A1 persists after rollback, check whether the writer accidentally used a different transaction manager or `REQUIRES_NEW`.

### 14.4. Restart / Rebalance / Failover Tests

| Scenario | How to Test | Pass Criteria |
| --- | --- | --- |
| Change worker count 4→8 across **runs** | Keep 16 buckets and `hashVersion` | Same key keeps same bucket; worker assignments may differ |
| Restart **same JobInstance** | Keep manifest, hash version, logical buckets | Partition names/contexts and checkpoints restore |
| Change `gridSize` while keeping plan | Configure different executor/handler on restart | Partition names and per-event bucket ownership stay unchanged |
| Intentionally change `bucketCount` mid-restart | Inject wrong config | Validation/plan contract rejects the change |
| Intentionally alter canonicalization | One producer uses different trim/case | Golden vectors catch drift |
| Worker crashes before commit | Kill mid-chunk | Rollback; replay preserves scope and order |
| Worker crashes **after commit** before metadata/reply | Kill in failure window | Idempotency prevents double effect |
| Two owners on same bucket | Induce timeout/failover while old worker keeps running | Fencing/DB guard blocks double/out-of-order writes |
| Remote chunk #12 finishes before #11 | Delay worker handling chunk #11 | Sequence guard detects; dispatcher/resequencer ensures eventual progress |
| Kafka increases topic partition count | Test cutover with same key | Detects partition-shift risk; never applies out of sequence |
| Hot account with 80% of records | Skew load test | Capture p95/throughput metrics; never arbitrarily salt key |
| DB RPO causes checkpoint skew | Independent metadata/business DB failover | Reconciliation detects both duplicates **and** missing events |

### 14.5. Correctness Tests Differ From Performance Tests

A benchmark showing a 2x speedup from 4 to 8 workers **is not enough**. Also verify:

1. Does the committed `eventId` set match the snapshot's event IDs, excluding valid skips?
2. Is `last_sequence` for every account contiguous and equal to the final event?
3. Are there any two markers sharing `(tenantId,accountId,eventSequence)`?
4. After replay, was balance never added twice?
5. Was any later event committed **before** an earlier event?
6. Were identical keys ever split across two buckets within one snapshot?

Only after the correctness suite passes should you tune throughput, queue sizes, DB pools, and worker concurrency.

## 15. Observability and Measuring Bottlenecks by Key/Bucket

Do not count only messages or aggregate `READ_COUNT`/`WRITE_COUNT`. With stable partition keys, metrics must prove **ownership and ordering correctness** while exposing bottleneck keys/buckets.

### 15.1. Structured Logging

```text
jobName=accountEventRebuild
jobInstanceId=501
jobExecutionId=902
stepExecutionName=bucketWorkerStep:bucket-0007
snapshotId=events-2026-11-26-v3
hashVersion=sha256-decimal-v1
logicalBucketCount=16
bucketId=7
workerInstance=worker-c
tenantId=7
accountId=9001
eventId=event-1002
eventSequence=102
previousCommittedSequence=101
businessOutcome=COMMITTED
redeliveryAttempt=1
```

These are **suggested log fields**, not all standard Spring Batch fields. If account/customer IDs are sensitive data, use authorized correlation or pseudonymization per policy rather than logging PII, tokens, or full payloads.

### 15.2. Key Metrics

| Group | Metric | What to Detect |
| --- | --- | --- |
| **Ownership** | `keyBucketMismatchCount` | Events whose stored bucket mismatches hash/plan |
| **Ordering** | `outOfOrderRejectedCount` | Event sequences arriving ahead of required state |
| **Missing sequence** | `sequenceGapCount`, gap age | Missing or lost events after failover/RPO |
| **Replay** | `duplicateSuppressedCount` | Worker re-received an already-committed event |
| **Correctness** | `manifestMissingEventCount` | Job metadata finished while ledger is missing items |
| **Performance** | `eventsProcessedPerSecond` per bucket | Load imbalance |
| **Queueing** | `bucketWaitP95`/`bucketDurationP95` | Hot buckets, executor saturation |
| **DB** | `connectionWait`, `lockWait`, `commitLatency` | DB is the bottleneck rather than hashing/workers |
| **Orchestration** | Concurrent owners per bucket | Risk of two workers committing the same logical scope |
| **Messaging** | Redelivery, stale replies, DLQ count | Replayed requests, unmatched replies |

**Do not label metrics with every `accountId` by default** when dealing with millions of keys, as extreme cardinality can overload the metrics backend. For per-key investigation, use sampled tracing/logs and stored audit tables; aggregate metrics by bucket, job, worker, tenant group, or bounded error reasons.

### 15.3. Throughput Distribution and Checkpoint Overhead

Let:

- `N`: number of concurrently active worker steps.
- `B`: number of logical buckets.
- `t_b`: processing time for bucket `b`.

Without sub-splitting buckets, a simple lower bound on makespan is:

\[
T_{\mathrm{job}} \geq
\max\left(\max_b t_b,\ \frac{\sum_b t_b}{N}\right)
\]

If one bucket takes 30 minutes while all other buckets combined take 5 minutes, scaling workers from 4 to 16 **cannot finish the job below roughly 30 minutes** under the existing bucket layout alone. You must optimize the hot key or revise the computation model.

On the other hand, creating 100,000 buckets instead of 100 forces `JobRepository` to manage huge numbers of `StepExecution`/context records. Choose bucket counts based on metadata overhead, key distribution, and expected concurrency; test under realistic data skew.

### 15.4. Scope Guards Over Ad-Hoc Rerouting Under Backpressure

If a worker encounters an event for the wrong bucket, **fail-fast/audit** is better than ad-hoc rerouting to another queue. Blindly “rerouting to keep going” can cause records to lose checkpoint tracking in their origin bucket and duplicate in the new bucket. To fix erroneous mappings, execute **data-quality quarantine and plan migration** through ownership-aware orchestration.

## 16. Runbook for Ordering Errors or Key Drift After Failover

### Phase A — Contain

1. Pause or constrain **affected jobs/partitions**; avoid indiscriminately killing every worker if doing so widens uncertain commit windows.
2. Record `jobName`, identifying `JobParameters`, `JobInstance ID`, `snapshotId`, `hashVersion`, bucket count, partition names, and worker owners.
3. Check producer/ingestion versions, codecs, and broker partition topology around the incident time.
4. Collect traces for `eventId`, `eventSequence`, `bucketId`, DB markers, and `StepExecution` states.

### Phase B — Stop Further Corruption

1. If two owners hold the same bucket, **fence the old owner** at side-effecting resources rather than guessing by killing a pod.
2. Stop feeding events under a mismatched plan version; never hot-swap bucket counts mid-JobInstance.
3. Never disable sequence guards to “clear the backlog”; doing so risks committing later events ahead of earlier ones.
4. Route records with mismatched buckets/key codecs to quarantine/audit rather than pulling them into another bucket ad-hoc.

### Phase C — Reconcile Root Cause

1. Compare source data against `approved_key_bucket`/golden vectors: was same-key affinity broken?
2. Compare source `eventSequence` against `account_state.last_sequence` and `applied_account_event`: are there gaps, duplicates, or payload mismatches?
3. Inspect checkpoint metadata and partition statuses; determine which worker committed prior to the crash.
4. Check broker replies/redeliveries/correlations if using remote chunking.
5. Classify non-DB side effects such as payments or emails as **committed / not-applied / unknown**; never blind-replay.

### Phase D — Controlled Recovery

1. If **the plan is still valid**, restart the exact JobInstance/partition via Spring Batch metadata after confirming the old owner is stopped/fenced.
2. If **the plan/hash changed**, migrate at a new run/version boundary rather than manually patching old `ExecutionContext` rows via ad-hoc SQL.
3. Replay missing events with **stable event IDs** and an idempotent writer; keep sequence guards active to detect any remaining gaps.
4. For events already committed while metadata lagged behind, allow valid no-op replays; verify the ledger remains on one consistent primary.
5. If events were lost due to DB RPO while checkpoints advanced past them, repair from the manifest rather than simply restarting and assuming the framework will re-read them.

### Phase E — Verify Results

1. No key spans multiple buckets within the same snapshot.
2. Committed events cover the exact input set with zero payload mismatches.
3. `last_sequence` for every account matches the source chain, and balances/states are reconciled.
4. `JobExecution`/`StepExecution` shows a clean restart history with no orphaned messages.
5. Document root cause: hash change, bucket count change, codec drift, stale owner, out-of-order transport, input mutation, or WAL loss.

**Restore throughput only after correctness is verified.** A fast job with sequence gaps is not a successful failover.

## 17. Pre-Production Stable Partition Key Checklist

- [ ] Ordering unit is defined according to business invariants: account, order, device, or shared aggregate.
- [ ] Business key is **immutable** within a logical event/run; versioning/migration policy exists if keys change.
- [ ] Composite keys include tenant/namespace where needed, preventing cross-tenant ID collisions.
- [ ] Canonical bytes, Unicode/case, numeric formatting, hash algorithm, and `hashVersion` are documented as a contract.
- [ ] Frozen golden vectors exist across producers, managers, workers, and different languages/codecs.
- [ ] `logicalBucketCount` and key → bucket mapping are fixed per JobInstance/manifest.
- [ ] `gridSize`/worker count is never used as a **runtime bucket modulo** during restarts or autoscaling.
- [ ] `Partitioner.partition(...)` and `PartitionNameProvider.getPartitionNames(...)` return **identical partition names**.
- [ ] `ExecutionContext` carries bucket ID/count, snapshot ID, and hash version; workers fail fast if invalid or missing.
- [ ] Readers filter exact bucket/snapshot and sort by **business sequence + deterministic tie-breaker**.
- [ ] Input snapshots are genuinely immutable so reader checkpoints never misread on restart.
- [ ] Multi-threaded chunk processing is **not** used inside the same bucket step without a resequencing/commit protocol.
- [ ] Writers enforce bucket-by-key, event ID, expected sequence, and transaction boundaries.
- [ ] Unique ledger shares the exact DB transaction with business writes; duplicate IDs with differing payloads fail/audit.
- [ ] If sequences must be contiguous, gap detection and backfill/recovery sources are in place.
- [ ] Ownership/fencing protects buckets across worker/manager failover, not heartbeat timeouts alone.
- [ ] Kafka/JMS routing and broker partition/group semantics are tested; business keys are never assumed to trigger broker affinity automatically.
- [ ] Remote chunking prevents two chunks for the same aggregate from committing out of order via routing/serialization or a resequencer.
- [ ] Hash/bucket-count changes are planned at **controlled cutover boundaries**, never mid-job.
- [ ] Hot keys/skew, `StepExecution` metadata overhead, DB lock waits, and per-bucket throughput have been evaluated.
- [ ] Tested worker crashes before/after commit, redeliveries, stale replies, metadata/business RPO mismatches, and restarts.
- [ ] Audit SQL queries detect key drift, missing events, payload mismatches, duplicate attempts, and sequence gaps.
- [ ] Metrics avoid extreme cardinality on account/event IDs; traces/correlation exist for investigation when needed.
- [ ] Runbook covering stop owner → verify plan/snapshot → reconcile → repair/restart → verify has been rehearsed.

## 18. Summary

A **stable partition key** is a contract connecting **data, the mapping algorithm, and logical partition identity**. The right key reflects the aggregate requiring ordering; hashing/codecs are explicitly versioned; and bucket counts plus `Partitioner` name mappings must never silently change across restarts. **Physical workers may come and go**, but **logical buckets and checkpoints** for a JobInstance must be preserved.

However, **a stable key alone does not guarantee ordered commits**. You need a reader sorted by event sequence, an appropriate single owner/commit stream per bucket, **sequence guards + idempotency** inside transactions, and recovery mechanisms for worker/DB/broker failovers. When Kafka/JMS or remote chunking is involved, verify exact message routing and concurrency; otherwise, the same key can still be processed out of order.

Finally, **ordering and throughput involve trade-offs**. Do not break keys to scale worker counts unless you have proven the business permits commutative computation or ordered merging. Measure skew, size logical buckets thoughtfully, optimize hot keys, and maintain a clear migration plan.

### Official References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html) — partitioning, `Partitioner`, `ExecutionContext`, `gridSize`, and restarts.
- [Spring Batch 5.2 — Partitioner API](https://docs.spring.io/spring-batch/docs/5.2.3/api/org/springframework/batch/core/partition/support/Partitioner.html).
- [Spring Batch 5.2 — PartitionNameProvider API](https://www.springframework.org/spring-batch/docs/5.2.3/api/org/springframework/batch/core/partition/support/PartitionNameProvider.html).
- [Spring Batch 5.2 — SimpleStepExecutionSplitter API](https://docs.spring.io/spring-batch/docs/5.2.3/api/org/springframework/batch/core/partition/support/SimpleStepExecutionSplitter.html) — distinguishing grid-size hints from restart partition identity.
- [Spring Batch — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html) — `@StepScope` and `stepExecutionContext`.
- [Spring Batch 5.2 — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/externalizing-execution.html) — remote chunking/partitioning.
- [Apache Kafka — Introduction and Ordering](https://kafka.apache.org/documentation/#introduction) — topic partitions, offsets, and in-partition ordering.
- [Apache Kafka — Protocol / Partitioning](https://kafka.apache.org/11/design/protocol/) — producer responsibility for consistent partition mapping.
- [Spring Integration — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html) — JMS inbound/outbound adapters and transactions.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html) — idempotent inserts and unique constraints.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) — concurrency and row-level locks.
