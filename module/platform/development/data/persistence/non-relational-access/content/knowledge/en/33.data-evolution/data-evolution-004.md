# Rate-Limited Batch Backfilling

## 1. Why Is Controlled Backfilling Necessary?

During **data evolution**, applications often add attributes, change representation conventions, or build new query-oriented structures. Data created after a new release may already follow the new structure, while millions of existing records still lack those fields. **Backfill** is the process of reading existing data, computing the missing values, and writing them back without disrupting the serving system.

For example, a Java e-commerce service using MongoDB stores orders as:

~~~json
{
  "_id": "...",
  "shipping": { "countryCode": "vn" },
  "amountCents": 185000
}
~~~

The new version wants to use a normalized **shippingCountry** field for analytics and filtering by country:

~~~json
{
  "_id": "...",
  "shipping": { "countryCode": "vn" },
  "shippingCountry": "VN",
  "amountCents": 185000
}
~~~

Processing the entire collection in one pass is possible, but that approach easily causes spikes in CPU, I/O, replication, and lock/contention, increases API latency, and can even trigger timeouts. A safer approach is **scanning in small batches, rate-limiting operations, saving progress, and supporting pause/resume**.

Within Java NoSQL access, this design applies to document stores like MongoDB, key-value stores like Redis, wide-column stores like Cassandra, and graph databases like Neo4j. Each database engine has different scanning and consistency mechanisms; the shared operational principle is to backfill only verifiable data under an explicit resource budget.

## 2. Defining Data Invariants and Migration Scope

Before running, write down three sets of rules:

| Component | Example Rule |
| --- | --- |
| Target scope | Orders within migration scope that have a valid source country code |
| Target value | `shippingCountry` = uppercase and trimmed `shipping.countryCode`; e.g., `" vn "` becomes `"VN"` |
| Update condition | Update only if `shippingCountry` does not exist yet and the source code still equals the value read |
| Invariant | Do not modify `shipping`, `amountCents`, or other business fields |
| Invalid records | Classify and record; do not guess country values |
| Completion | Entire scope scanned; missing/incorrect count after reconciliation is within acceptable threshold (usually 0 for required data) |

**Three states must be separated**: *unprocessed*, *processed successfully*, and *unhandleable due to missing or invalid source data*. Counting only successfully written records may report completion while many unresolved records remain.

A common release order is **expand → backfill → verify → contract**:

1. **Expand:** allow old and new schemas to coexist; add backward-compatible reading. Deploy the application to write both `shipping.countryCode` and `shippingCountry` consistently, ideally in the same document update operation.
2. **Backfill:** process historical data in batches with rate limiting and checkpoints. The application continues serving normal traffic.
3. **Verify:** compare target values against source values, find missing/mismatched records, resolve exceptions, and monitor system load.
4. **Contract:** switch all read paths to the new field and consider retiring the old read path only after reconciliation, an adequate observation period, and ensuring a rollback path exists.

Skipping dual-write can cause updates occurring during backfill to make newly written values stale immediately afterward. Enabling reads that require the new field before verification finishes can cause historical records to disappear from business results.

## 3. Processing Pipeline and Batch Boundaries

~~~mermaid
flowchart TD
    A[New application writes compatibly] --> B[Initialize scope and checkpoint]
    B --> C[Read next batch by stable key]
    C --> D{Source valid and target missing?}
    D -->|No| E[Record skip or invalid data]
    D -->|Yes| F[Wait for rate budget]
    F --> G[Conditional and idempotent write]
    G --> H{All batch operations ended safely?}
    E --> H
    H -->|No| I[Stop, bounded retry, or handle error]
    I --> C
    H -->|Yes| J[Save durable checkpoint]
    J --> K{More records in scope?}
    K -->|Yes| C
    K -->|No| L[Reconcile and resolve discrepancies]
~~~

A **batch** is the set of records read in one fetch, such as 200 documents; **write rate** is an independent resource budget, such as 40 updates/second per worker. A batch of 200 records does not mean sending 200 concurrent updates.

Proper batch design must ensure:

- **Stable scan order:** use a key with a fixed order and an index. On MongoDB, for example, use `_id` in ascending order; on partitioned tables, split by token range and process within each range.
- **Cursor instead of offset:** avoid `skip`/`offset` pagination when datasets are large or changing, as cost grows and results shift.
- **No skipped records:** checkpoints record the last **completed** key, including records classified as ineligible; do not advance the checkpoint before batch writes are confirmed.
- **Safe repeated writes (idempotency):** re-running a batch after a crash causes no unwanted side effects. Prefer deterministic value assignment with comparison conditions over incrementing counters or inserting new records without deduplication keys.
- **Scope boundaries:** lock an upper bound or logical snapshot at start time, while relying on dual-write for new data and reconciliation passes for records modified after being scanned.

Do not assume every `ObjectId` `_id` strictly reflects creation time; applications may supply `_id` manually or use other key types. A key-based upper bound defines a **repeatable scan range**, not a guarantee that no new records are inserted with keys below the bound. That is why dual-write and final convergence checks are necessary.

## 4. Rate Limiting Against System Budgets

Rate limiting must account for **reads, writes, and replica impact**. With a 200-document batch and 40 writes/second, minimum processing time for a batch needing 200 writes is about 5 seconds, excluding network and database response times. Rough estimation formulas:

~~~text
Minimum time (seconds) ≈ records needing writes / max writes per second
Actual throughput = min(worker limit, DB capacity, network capacity)
~~~

| Control Knob | Impact | Initial Choice |
| --- | --- | --- |
| Batch size | Worker memory, scan time, and batch length | Start small, e.g., 100–500 |
| Write rate | Write operations sent per second | Pick a low test rate, raise gradually while p95/p99 remain stable |
| Read rate | Queries and bytes read | Limit queries/batches too; avoid continuous full collection scans |
| Workers / concurrency | Parallelism, connection count, and contention | Start with one worker; scale by independent partitions/shards |
| Backoff | Shed load when errors or latency spike | Pause or throttle down; retry with jitter |
| Batch timeout | Bounds how long one batch holds resources | Set based on actual latency and runtime limits |

Two common mechanisms:

- **Fixed pacing:** wait at least a fixed interval between operations. Simple to reason about and suited for sequential workers.
- **Token bucket:** refills tokens at a fixed rate, allowing small bounded bursts. Useful with multiple workers, though a **shared limiter** is required if total cluster load must be capped.

Limiting by operation count alone is insufficient when document sizes vary widely. If operations can write multiple KB/MB, add limits by bytes/second, per partition, and by in-flight operations. A rate of 40 ops/s per worker across 5 workers equals up to roughly 200 ops/s before retries; set an explicit total budget.

**Adaptive throttling:** monitor production API p95/p99 latency, CPU, I/O, connection pool wait, write errors, replication lag, timeout rate, and migration throughput. If signals cross agreed operational thresholds, throttle down or pause. Increase step-by-step only after stability returns for long enough. Specific thresholds depend on each system's baseline and SLOs; no single number fits every NoSQL cluster.

## 5. Java and MongoDB Example: `_id` Scan, Conditional Write, Checkpoint

Assume MongoDB already has its default index on `_id` and the new application is dual-writing. The following backfill uses the **MongoDB Java Sync Driver**, a single worker, batch size 200, and a maximum of roughly 40 updates/second. The **backfill_progress** collection stores the upper bound (**upperId**), last scanned key (**lastId**), and phase. Both document updates and checkpoint saves use **MAJORITY** write concern to reduce the risk of a durable checkpoint outliving a non-durable data update.

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.UpdateOptions;
import org.bson.Document;
import org.bson.conversions.Bson;
import org.bson.types.ObjectId;

import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Sorts.*;
import static com.mongodb.client.model.Updates.*;

public final class ShippingCountryBackfill {
    private static final String JOB = "orders.shippingCountry.v2";
    private static final int BATCH_SIZE = 200;
    private static final int WRITES_PER_SECOND = 40;

    public static void main(String[] args) throws InterruptedException {
        String uri = System.getenv("MONGO_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("MONGO_URI is required");
        }

        try (MongoClient client = MongoClients.create(uri)) {
            MongoDatabase db = client.getDatabase("shop");
            MongoCollection<Document> orders = db.getCollection("orders")
                    .withWriteConcern(WriteConcern.MAJORITY);
            MongoCollection<Document> progress = db.getCollection("backfill_progress")
                    .withWriteConcern(WriteConcern.MAJORITY);

            // Example runs with a single worker; needs a lease if multi-worker.
            Document state = progress.find(eq("_id", JOB)).first();
            if (state == null) {
                Document newest = orders.find().sort(descending("_id")).first();
                if (newest == null) return;

                progress.insertOne(new Document("_id", JOB)
                        .append("upperId", newest.getObjectId("_id"))
                        .append("phase", "running"));
                state = progress.find(eq("_id", JOB)).first();
            }

            ObjectId upperId = state.getObjectId("upperId");
            ObjectId lastId = state.getObjectId("lastId");

            while (true) {
                Bson range = (lastId == null)
                        ? lte("_id", upperId)
                        : and(gt("_id", lastId), lte("_id", upperId));

                List<Document> batch = orders.find(range)
                        .sort(ascending("_id"))
                        .limit(BATCH_SIZE)
                        .into(new ArrayList<>());

                if (batch.isEmpty()) break;

                // Do not advance checkpoint if any write throws an exception.
                for (Document order : batch) {
                    Document shipping = order.get("shipping", Document.class);
                    if (shipping == null || order.containsKey("shippingCountry")) {
                        continue;
                    }

                    Object source = shipping.get("countryCode");
                    if (!(source instanceof String)) continue;
                    String raw = (String) source;
                    String code = raw.trim().toUpperCase(Locale.ROOT);
                    if (!code.matches("[A-Z]{2}")) continue;

                    // Max pace ~40 writes/s for single worker; actual writes
                    // may be slower due to MongoDB response time.
                    Thread.sleep(Math.max(1L, 1000L / WRITES_PER_SECOND));

                    orders.updateOne(
                            and(eq("_id", order.getObjectId("_id")),
                                eq("shipping.countryCode", raw),
                                exists("shippingCountry", false)),
                            set("shippingCountry", code)
                    );
                }

                ObjectId completedThrough =
                        batch.get(batch.size() - 1).getObjectId("_id");

                progress.updateOne(
                        eq("_id", JOB),
                        combine(set("lastId", completedThrough),
                                set("updatedAt", new Date())),
                        new UpdateOptions().upsert(false)
                );
                lastId = completedThrough;
            }

            // scan_done only means scanned, not yet reconciled.
            progress.updateOne(
                    eq("_id", JOB),
                    combine(set("phase", "scan_done"),
                            set("updatedAt", new Date()))
            );
        }
    }
}
~~~

**How to run and preconditions:**

1. Configure the `MONGO_URI` environment variable, test on an environment with representative data, then run the worker with a least-privilege account authorized to read `orders`, update only the required field, and manage `backfill_progress`.
2. Run **only one instance** of this code. If multiple instances share a checkpoint without a lease/ownership mechanism, ranges and progress can overwrite one another.
3. If the worker stops after some updates succeed but before the checkpoint is saved, restarting re-reads the batch. The condition **`shippingCountry` does not exist** prevents duplicate overwrites.
4. The condition **`shipping.countryCode = raw`** guards against source data changing between read and write. If the condition no longer matches, the write is skipped; any remaining discrepancies must be caught and resolved in reconciliation.
5. Each batch checkpoints only after all batch operations return safely. On exception, the worker stops at that batch; operational tooling should additionally log attempt counts, error types, and updated/skipped counts for diagnostics.
6. With heterogeneous sources or complex schemas, the snippet above only illustrates the valid-data path. Explicitly classify records missing `shipping`, having wrong-type `countryCode`, invalid `countryCode`, or existing-but-wrong `shippingCountry`, and handle them according to data policy.

**Why not filter immediately for all records missing the field in the read query?** Querying solely for documents where `shippingCountry` does not exist can leave corrupted or concurrently updated records missing the field after the cursor passes. The example uses **fixed-range key scanning**, makes per-record update decisions, and performs a separate reconciliation pass. This reads more records but simplifies checkpoint semantics and total-inspected reporting.

In production, batched `bulkWrite` can reduce round trips, but you must handle **partial success** and save checkpoints only after knowing the entire batch succeeded or is safe to replay. Sending a bulk request without error is not proof that every document updated.

## 6. Resumption, Retries, and Error Handling

A backfill can run for hours or days; it must be designed for interruption from the start.

| Situation | Recommended Behavior |
| --- | --- |
| Worker crashes mid-batch | Re-read from the latest checkpoint; idempotent operations protect data |
| Connection loss / timeout | Bounded retry with exponential backoff and jitter; if write outcome is unknown, replay conditionally |
| Auth / permission / schema error | Stop, alert, and fix root cause; do not retry indefinitely |
| High replication lag or API latency | Reduce rate or pause; resume when load recovers |
| Missing/malformed source | Log reason and count; route to reconciliation queue, do not guess |
| Target exists but differs from source | Do not silently overwrite; record conflict and determine which field is authoritative |
| Rebalance, failover, or topology change | Retry per driver guidance, re-read state, do not advance checkpoint on unknown outcome |
| Job re-run after `phase = scan_done` | Proceed to verify/reconciliation; do not treat one scan as business completion |

With multiple workers, partition data into **non-overlapping** ranges, each with its own checkpoint. Time-bounded leases with generation numbers (fencing tokens) prevent an old worker from writing after a new worker takes ownership. With Redis or databases lacking multi-record transactions, idempotency and independent checkpoints are even more critical.

Checkpoints must also be backed up or stored durably. If updating progress while emitting external events, add an outbox or deduplication keys on the receiver; a checkpoint alone does not make an entire chain of side effects exactly-once.

## 7. Variations Across NoSQL Engines

The principles remain the same, while scanning and update mechanics adapt to storage characteristics.

| Engine | Batch Reading | Safe Writes / Limits to Watch |
| --- | --- | --- |
| **MongoDB** | Indexed `_id` traversal with upper bound; `batchSize`/`limit` | Conditional `updateOne`; consider `bulkWrite`, write concern, replication lag, and shard load |
| **Redis** | `SCAN`/`HSCAN` with cursor; `COUNT` is only an element-count hint | `HSETNX` where appropriate; Lua/`WATCH` for complex conditions; bounded pipelining; preserve key TTL and watch latency |
| **Cassandra** | Split by token ranges or partition keys; paginate with paging state | Write per partition; watch write amplification, compaction, tombstones, TTL, consistency level, and LWT cost |
| **Neo4j** | Traverse by indexed business key or key ranges; small transactions | Conditional `SET` on nodes/relationships; avoid huge transactions, heap pressure, page cache churn, and lock contention |

### Redis: `SCAN` Can Repeat Elements

For a hash adding a **countryCodeNormalized** field, **HSETNX** populates the field only if it does not yet exist:

~~~text
SCAN cursor MATCH order:* COUNT 200
HGET order:123 countryCode
HSETNX order:123 countryCodeNormalized VN
~~~

`SCAN` does not provide a stable snapshot: keys can appear multiple times, change, or be deleted during iteration. Writes must therefore be idempotent, reconciliation is needed after `SCAN` reaches cursor `0`, and `COUNT` must not be treated as a hard per-call limit. On Redis Cluster, scan per appropriate node; pipelines should batch only moderate numbers of commands. An `HSET` on a hash field typically preserves the key's TTL, whereas recreating or replacing keys can lose TTL conventions; verify the exact operation used.

### Cassandra: Partition Work Rather Than Arbitrary Table Scans

Cassandra is optimized for queries by partition key. Large backfills need planned token ranges or known partition key lists, distributing ranges across nodes/workers while tuning page size and concurrency. Do not default to `ALLOW FILTERING` to scan an entire production table. Paging state helps resume a compatible query within a reasonable timeframe, but for long-lived resumption store explicit partition/token boundaries and independent progress metadata; paging state is not an immutable long-term checkpoint across query, driver, or schema changes.

Updating a new column can generate extra writes, tombstones, or TTL interactions. If source data has a TTL, decide upfront whether the new field must expire at the same time. LWT (`IF NOT EXISTS`/conditions) increases overhead; use it only when write-contention safety requires it and after load testing. Tune consistency levels to data guarantees and operational cost.

### Neo4j: Splitting by Indexed Keys

Use an immutable business key, such as `customerId`, to select a node range, read in ascending order, and process in small transactions:

~~~cypher
MATCH (c:Customer)
WHERE c.customerId > $lastId AND c.customerId <= $upperId
RETURN c.customerId, c.countryCode, c.countryCodeNormalized
ORDER BY c.customerId
LIMIT $batchSize
~~~

Then update conditionally when the node still lacks the new field and the source still matches the value read; advance the checkpoint only after commit. Index/constrain `customerId`. Do not use internal node IDs as long-term resume keys because internal identifiers can be reused. Running a single transaction over millions of nodes puts heavy pressure on heap, transaction logs, and locks.

## 8. Tracking Progress and Proving Completion

**Minimum metrics** should reflect both job status and database health:

- **Progress:** total records scanned, updated, already holding target field, missing source, invalid source values, conflicts, retries, latest errors, current checkpoint, and records/second.
- **Operational impact:** queries/reads and writes per second, business API p95/p99 latency, CPU, disk throughput/IOPS, connection pool wait, replication lag, timeouts, and per-shard/partition performance.
- **Data quality:** missing target fields, recomputed value mismatches, records with TTLs or special states still unhandled, and new records still failing dual-write.

Avoid relying on **scanned / estimated total** as sole proof. Scanned records may have been skipped due to invalid input or conflicts. Separate counters into explicit buckets and verify totals balance.

In the MongoDB example, check how many records have a string source country code yet still lack `shippingCountry`:

~~~javascript
db.orders.countDocuments({
  "shipping.countryCode": { $type: "string" },
  "shippingCountry": { $exists: false }
})
~~~

And check mismatches between the source code and the normalized target code:

~~~javascript
db.orders.aggregate([
  { $match: { "shipping.countryCode": { $type: "string" } } },
  { $project: {
      expected: { $toUpper: { $trim: { input: "$shipping.countryCode" } } },
      actual: "$shippingCountry"
  }},
  { $match: { $expr: { $ne: ["$expected", "$actual"] } } },
  { $count: "mismatched" }
])
~~~

Both verification queries above can scan large amounts of data and impose substantial load on large collections. Run them by key range, sample first, schedule within load budgets, and reconcile completely according to a proper plan. Real checks must also define valid value sets, handle `null` fields, and enforce domain-specific Unicode/locale normalization rules; for instance, two-letter country codes here use ASCII characters only.

Once the first scan finishes, run a **reconciliation pass** to locate and fix any remaining missing or mismatched entries, rate-limited just like the backfill. Close the migration only with sufficient evidence: the input scope is covered, exceptions have dispositions, dual-write works, mismatch counts meet criteria, and the system remains stable. Track verification status separately from `scan_done` to avoid false conclusions.

## 9. Pre-Production Test Scenarios

Test with a dataset containing valid records, missing sources, wrong types, pre-existing target fields, target-vs-source conflicts, and out-of-range keys. Critical tests:

1. **Re-run the entire job:** does not alter already-correct data and creates no duplicates.
2. **Stop mid-batch:** restarts from checkpoint, misses no records, and applies no duplicate side effects.
3. **Mutate `shipping.countryCode` while job runs:** concurrent application updates and backfill do not regress the new field to an older value.
4. **Simulate DB errors and timeouts:** bounded retries run, checkpoint does not advance prematurely, and dashboards show error counts.
5. **Near-realistic load test:** API SLOs and replication lag stay within budget when combining application traffic with backfill.
6. **End-to-end reconciliation:** target data satisfies rules, and source errors are categorized with clear ownership.

Consider a feature flag or dynamic configuration parameter to adjust batch size, rate limit, and pause/resume without redeploying the entire application. Every run should record job ID, transform version, owner, start boundary, and explicit success criteria.

## 10. Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Single statement updating all records during peak hours | Load spikes, slow APIs, lagging replicas | Batch and rate-limit per SLOs |
| Large `skip`/`offset` on changing data | Slow scans, duplicated or skipped records | Stable-key cursors and checkpoints |
| Saving checkpoint before batch updates finish | Crashes can skip records | Checkpoint after confirmed write success |
| Limiting batch size without limiting QPS/concurrency | Multiple batches or workers still cause bursts | Global rate limiter and concurrency caps |
| Assuming backfill runs exactly once | Duplicate writes or bad data after retries | Design for idempotency and conditional writes |
| Updating source during backfill without dual-write | New values quickly go stale | Consistent dual-write and repeated reconciliation |
| Treating `scan_done` as migration completion | Invalid records and conflicts go unnoticed | Verify, reconcile, and monitor SLOs |

## 11. Applied Exercise

Simulate an `orders` collection with tens of thousands of documents spanning varied source shapes, and backfill the `shippingCountry` field. Configure a Java worker with: 200 documents per read, at most 40 updates/second, checkpoint per batch, conditional writes, and pause/resume support. After an initial pass, simulate concurrent application updates and an unexpected worker termination; re-run and reconcile missing/incorrect records.

Deliverables: a table of **scanned / updated / skipped / invalid / conflicts / retried** metrics, checkpoint state before and after restart, latency and database load graphs during backfill, and final mismatch counts with resolution steps. Explain why records are not overwritten twice, why no records are lost after a crash, and why a per-second record limit alone may not suffice in a multi-shard cluster.

**Takeaway:** Safe backfilling is a data transformation process that can be paused, resumed, verified, and bounded in its impact on the serving system. Completion speed is only one metric; data correctness and production SLOs govern how you operate.
