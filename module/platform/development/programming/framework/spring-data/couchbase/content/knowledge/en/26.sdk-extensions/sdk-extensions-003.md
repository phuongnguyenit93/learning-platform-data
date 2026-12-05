# Key-Scoped Atomic Counters and Usage Boundaries

In **Spring Data Couchbase**, many business workflows need to increment or decrement a shared value: page views, processed request counts, reference number generators, or per-tenant/daily statistics. Reading the value via Repository, adding one in Java, and calling `save(...)` again can cause a **lost update** when two requests execute concurrently.

The Couchbase Java SDK provides **KV atomic counters** through `collection.binary().increment(...)` and `decrement(...)`. The server handles each increment/decrement atomically on **a counter document identified by key within a collection**. This is a simple and useful tool, but it has specific guarantee boundaries.

**An atomic increment does not automatically guarantee that a business event is counted exactly once, does not produce a gapless ID sequence, does not enforce quotas or balances, does not execute in a transaction with another document, and does not provide a global atomic counter across bidirectional XDCR datacenters.**

This lesson belongs to the **Extending with the SDK** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase data access layer with document mapping, Repository, `CouchbaseTemplate`, and SQL++, while designing buckets/scopes/collections, TTL, CAS, transactions, and reactive APIs for performance, consistency, and operability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain atomicity at the document-key level and its limits beyond a single key.
2. Use `BinaryCollection.increment` and `decrement`, and read `CounterResult.content()`.
3. Distinguish `initial` from `delta`, including when multiple writers create the key concurrently.
4. Handle unsigned 64-bit values, Java `long` limits, clamping at 0 on decrement, and wrap-around.
5. Distinguish a **non-JSON counter document** from a **counter field inside JSON** updated with `mutateIn`.
6. Choose the right mechanism for metrics, sequences, quotas, inventory, materialized statistics, and transactional data.
7. Design keys by tenant, time window, shard, and cluster scope.
8. Understand that expiry only applies when creating a counter via counter operations, along with the impact of durability and timeouts.
9. Handle ambiguous retries, duplicate events, idempotency, and source-data drift.
10. Write a Spring-managed SDK adapter, a reactive variant, and concurrent integration tests.

## 2. Race Condition in the Read–Add–Write Loop

Suppose a JSON document contains:

~~~json
{
  "tenantId": "tenant-01",
  "views": 10
}
~~~

Two requests simultaneously want to increment the view count:

~~~text
Time           Request A               Request B
----------     --------------------    ---------------------
T0             read views = 10
T1                                     read views = 10
T2             compute 10 + 1 = 11
T3                                     compute 10 + 1 = 11
T4             write views = 11
T5                                     write views = 11

Expected: 12
Result on unconditional overwrite: 11
~~~

Switching `repository.findById(...)` and `save(...)` to SDK `get(...)` then `upsert(...)` **does not make the operation atomic**. The problem is not the API style—it is that reading and updating are split into multiple steps without a concurrency guard.

Alternative mechanisms:

| Mechanism | Unit of Operation | When It Fits |
| --- | --- | --- |
| KV `binary().increment` | Entire **counter document** | Standalone numeric value incremented/decremented by key |
| `mutateIn` increment | Numeric field inside **one JSON document** | Metadata must live in the same document |
| Replace with CAS | Single document | Condition "write only if version has not changed" |
| Transaction | Multiple operations/documents within supported scope | Invariant must hold atomically across multiple objects |
| SQL++ `COUNT` | Rows currently matching a query | Counting live dataset state by filter |

## 3. What Does "Atomic per Key" Mean?

A counter has an address:

~~~text
Cluster/deployment
 └── Bucket: shop
      └── Scope: metrics
           └── Collection: counters
                └── Key: visits::tenant-01::2026-11-25
                     └── Value: 142
~~~

Concurrent operations targeting **the same document key, in the same collection, within the same cluster writer domain** are executed atomically by the server under KV counter semantics.

Things that do **not** follow from this:

- Incrementing two different keys does not automatically form a shared transaction.
- Incrementing a counter and inserting an Order are two independent changes without a transaction or coordination.
- A timeout does not tell you whether the server incremented the counter or not.
- Retrying the same event can produce an extra increment.
- Two collections sharing the same key string hold two independent counters.
- A key that expires via TTL and is recreated does not retain its old history.
- Two clusters writing the same key and syncing via XDCR do not perform a global atomic addition.

Distinguish **atomicity of a single mutation**, **durability of a mutation**, **idempotency of a command**, and **snapshot of a dataset**. They answer different questions.

## 4. A KV Counter Document Is Not a JSON Entity

A KV counter stores a numeric value in a special format (ASCII numeric):

~~~text
142
~~~

It is **not** a JSON object like:

~~~json
{
  "tenantId": "tenant-01",
  "count": 142
}
~~~

This means:

- Do not treat a counter as an ordinary Spring Data Couchbase entity with `@Document`/`@Id`/`@Version`.
- Do not call `repository.save(new CounterEntity(...))` on the same key and expect `binary().increment` to keep working.
- Do not expect SQL++ to index or query non-JSON counters by fields the way it does JSON documents.
- If you need tenant, metric name, timestamp, and multiple counts **in the body**, consider a JSON document with sub-document counters.
- Use a dedicated collection such as `shop.metrics.counters` to avoid mixing write paths with `Customer`, `Order`, and converters.

Repository/`CouchbaseTemplate` remain the right choice for JSON entities. Direct Java SDK counters are a low-level extension when a specialized KV operation is needed.

## 5. Using the Spring-Managed `Cluster`

Assume Spring Boot/Spring Data already creates a shared `Cluster` bean. The SDK adapter obtains the proper collection:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import org.springframework.stereotype.Component;

@Component
public final class CounterSdkAdapter {

    private final Collection counters;

    public CounterSdkAdapter(Cluster cluster) {
        this.counters = cluster.bucket("shop")
                .scope("metrics")
                .collection("counters");
    }

    // Methods using counters.binary().
}
~~~

In production, bucket/scope/collection names should come from **trusted application configuration**, not scattered hard-coded strings or arbitrary client input.

Do not call `Cluster.connect(...)` per request, do not call `Cluster.disconnect()` inside a business method, and do not create a second client when Repository/Template already have Spring-managed infrastructure. In intentional multi-cluster setups, use `@Qualifier` beans and explicit ownership/lifecycle.

## 6. Incrementing an Existing Counter

The SDK exposes `BinaryCollection` through `Collection.binary()`:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.CounterResult;

public long incrementExisting(
        Collection counters,
        String key) {

    CounterResult result = counters.binary().increment(key);
    return result.content();
}
~~~

Suppose the previous value is 41. If the mutation succeeds, `result.content()` returns **42**, i.e., the value **after** the increment.

If the document key does not yet exist and no `initial` is provided, the operation can throw `DocumentNotFoundException`. It does not automatically initialize the counter to 1 in all cases.

To add a specific amount:

~~~java
import static com.couchbase.client.java.kv.IncrementOptions.incrementOptions;

public long addExisting(
        Collection counters,
        String key,
        long amount) {

    if (amount < 1 || amount > 1000) {
        throw new IllegalArgumentException("Invalid amount");
    }

    return counters.binary().increment(
            key,
            incrementOptions().delta(amount))
        .content();
}
~~~

The `amount <= 1000` check is only an **example application policy**, not an SDK limit. If the existing value is 100 and `delta(5)` is passed, the new value is 105.

## 7. `initial` Is Not the `delta` of the First Call

To create the counter when the key is missing:

~~~java
long result = counters.binary().increment(
        "visits::tenant-01::2026-11-25",
        incrementOptions()
                .initial(1)
                .delta(1))
        .content();
~~~

Key semantics:

- **Key does not exist:** the counter is created with the **`initial` value**; `delta` is not added on top of `initial` during creation.
- **Key already exists:** `initial` is ignored; `delta` is added to the current value.
- Creation and incrementing across concurrent writers on the same key are handled by the server with atomic counter semantics.

| Before Call | `initial` | `delta` | Result |
| --- | ---: | ---: | --- |
| Key missing | 1 | 1 | **1** |
| Currently 1 | 1 | 1 | **2** |
| Currently 2 | 1 | 1 | **3** |
| Key missing | 100 | 5 | **100** |
| Currently 100 | 100 | 5 | **105** |
| Key missing | 0 | 1 | **0**, not 1 |
| Key missing, no initial passed | — | 1 | Document not found error |

If each request represents a new event and the counter does not exist yet, `initial(1)` is a simple way to ensure the first event is counted. If you want a fixed starting baseline of 100, choose `initial(100)` intentionally per business rules.

**Do not use "check exists → insert → increment"** as the default counter-creation pattern: it introduces unnecessary races. When special initialization conditions must be controlled, explicitly design for existing keys, concurrent creation, and consistency requirements.

## 8. Decrementing with `decrement`

Example:

~~~java
import static com.couchbase.client.java.kv.DecrementOptions.decrementOptions;

long after = counters.binary().decrement(
        "active-sessions::tenant-01",
        decrementOptions().delta(3))
    .content();
~~~

If the old value was 10, the new value is 7.

**KV full-document counters are unsigned** and non-negative. Decrementing below 0 **clamps the result at 0**. For example, subtracting 5 from 2 does not return -3, nor does it automatically report "fewer than 5 slots remaining" in business terms.

Therefore `decrement(delta=5)` cannot be used directly as a "deduct 5 items if enough remain" operation. Preserving inventory, quota, or balance invariants requires an atomic **conditional mutation**.

`DecrementOptions` can accept `initial(...)` to initialize a missing key. Just as with increment, `initial` applies at creation time while `delta` applies when the key already exists. Define clearly whether a missing counter should be an error, 0, or a valid baseline.

## 9. Unsigned 64-Bit and Java `long`

Couchbase KV counter values span:

~~~text
0 ... 18446744073709551615
    = 0 ... (2^64 - 1)
~~~

Java `long`, however, is **signed 64-bit**:

~~~text
-9223372036854775808 ... 9223372036854775807
~~~

`CounterResult.content()` returns `long`. If the unsigned value exceeds `Long.MAX_VALUE`, its signed representation in Java can appear negative. You can format it via:

~~~java
long rawBits = result.content();
String asUnsigned = Long.toUnsignedString(rawBits);
~~~

However, business identifier systems should not depend on decoding unsigned bits unless the entire JSON/API/database path is designed for it.

Another crucial distinction:

- KV full-document `decrement` is **non-negative**, clamping at 0.
- KV full-document `increment` can **wrap around** when exceeding the maximum unsigned 64-bit value.
- Post-wrap numbers drop back to low values, causing ID collisions if the key allocates identifiers.

If a product requires long-lived sequences, proactively cap the safe range (typically below `Long.MAX_VALUE` in Java), monitor thresholds, and plan a replacement strategy before wrap-around happens. Never "fix" overflow by resetting a counter that is still allocating IDs.

## 10. CAS and Atomic Increment Solve Different Problems

For the requirement "increment by one," a counter does not need a CAS get–replace loop:

~~~java
long next = counters.binary().increment(key).content();
~~~

Conversely, the requirement "increment **only if** still under quota" is not protected by atomic increment alone.

`CounterResult` inherits mutation metadata such as CAS, but **that does not make `binary().increment(...)` a business-level CAS-conditional operation**. CAS checks that a document's version has not changed before a replace or mutation.

With JSON documents, Spring Data `@Version` or SDK `replaceOptions().cas(expected)` can prevent lost updates at the single-document level. They do not automatically preserve atomicity when business rules require updating **multiple documents**.

## 11. Counter in a JSON Field via Sub-Document Mutation

If the count must live alongside metadata:

~~~json
{
  "tenantId": "tenant-01",
  "dayUtc": "2026-11-25",
  "views": 42,
  "likes": 8
}
~~~

Use `mutateIn` with `MutateInSpec.increment`:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.java.kv.MutateInSpec;
import java.util.List;

public long incrementViews(
        Collection metrics,
        String documentId) {

    MutateInResult result = metrics.mutateIn(
            documentId,
            List.of(MutateInSpec.increment("views", 1)));

    return result.contentAs(0, Long.class);
}
~~~

This command increments the `views` field on the server without performing a full-document read–modify–replace in Java.

Things to know:

1. This document is **JSON**, not a full-document binary counter.
2. `"views"` is the actual JSON field name/path, which may differ from the Java property name if `@Field` is used.
3. Multiple sub-document mutation specs in **one** `mutateIn` execute with **single-document** atomic semantics.
4. If the field does not exist yet, field/parent path creation follows specific sub-document API rules; test your schema.
5. Never run `mutateIn` on a non-JSON counter document as though it had JSON fields.
6. Raw SDK mutations do not automatically execute Spring Data auditing/lifecycle converters.
7. If Repository also performs full replaces on the same document, use CAS/`@Version` properly to avoid overwriting SDK updates.

## 12. KV Counters and Sub-Document Counters Have Different Numeric Ranges

| Aspect | KV Counter | Sub-Document JSON Counter |
| --- | --- | --- |
| Command | `binary().increment/decrement` | `mutateIn(...increment/decrement...)` |
| Body | Non-JSON scalar | JSON object |
| Range | Unsigned 64-bit | Signed 64-bit per sub-document semantics |
| Decrement below 0 | Clamped to 0 | Can become negative within valid range |
| Overflow | Can wrap around | Error when exceeding allowed range |
| Metadata fields in same body | No | Yes |
| Entity mapping | Should not be treated as a JSON entity | Can map JSON, though raw SDK does not auto-run converters |
| Result | `CounterResult.content()` | `MutateInResult.contentAs(index, ...)` |
| Multiple updates in one document | Not structured by fields | Can combine multiple sub-doc specs |

Sub-document counters have signed bounds and overflow/underflow errors you must check for your SDK version. Never swap one counter type for another and expect negative or overflow behavior to stay identical.

## 13. A KV Counter Is Not SQL++ `COUNT(1)`

To count Orders currently in `PAID` status:

~~~sql
SELECT COUNT(1) AS totalPaidOrders
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = "PAID";
~~~

The `COUNT` query computes over **source data matching the predicate** subject to the query's index and scan consistency. It does not read a materialized counter maintained by the application.

An event-updated counter:

~~~text
paid-count::tenant-01 = 178392
~~~

can differ from `COUNT(1)` if:

- Events are lost or arrive late.
- Events are processed twice.
- An Order transitions out of `PAID` without decrementing.
- An Order is deleted or expires via TTL without adjusting the counter.
- The counter is deleted, reset, or modified by another writer.
- The data query and counter are read at two different moments.

Do not claim a KV counter "counts more accurately" just because its mutation is atomic. It tells you **the current value of that counter key**. Staying accurate relative to the dataset is the responsibility of the counter-maintenance architecture.

## 14. Using Counters as Sequence IDs: Only When Gaps Are Acceptable

Example Order reference allocator:

~~~java
import static com.couchbase.client.java.kv.IncrementOptions.incrementOptions;

public String allocateOrderRef(
        Collection counters,
        String tenantId) {

    String key = "order-seq::" + tenantId;

    long next = counters.binary().increment(
            key,
            incrementOptions().initial(1).delta(1))
        .content();

    if (next <= 0) {
        throw new IllegalStateException(
                "Counter out of application range");
    }
    return "ORD-" + tenantId + "-" + next;
}
~~~

`tenantId` requires validation and must originate from an authenticated context. In this example, the simple ID rule is illustrative only; production code must control encoding, separators, and sequence policy.

What you must accept:

- A request allocates a number but creating the Order fails → **a number is lost**.
- A client times out after the increment and requests a new number → an extra number may be allocated.
- An allocated number does not prove an entity actually exists.
- Never apply TTL to a sequence that must persist long-term.
- Never reset, restore, or wrap a counter while the system continues allocating IDs in that space.
- Use `insert` when creating the Order under the new ID to detect collisions rather than `upsert` overwriting an old document.

If you only need unique IDs without sequential ordering, UUID/ULID may fit better because they avoid a centralized hot counter key.

### Gapless Sequences Are a Different Requirement

~~~text
increment(order-seq) -> 105
insert(order::105)   -> error
increment(order-seq) -> 106
~~~

Skipping 105 is **expected possible behavior**, not an atomic-counter bug. Satisfying strict sequential document-numbering regulations requires a dedicated business specification and auditable allocation/recording mechanism; a standalone KV counter does not provide that on its own.

## 15. Quotas and Inventory: Never Increment Then Check

Suppose quota is 100 and counter `used=99`:

~~~java
long after = counters.binary().increment(key).content();

if (after > 100) {
    // Already incremented past the limit.
}
~~~

With two concurrent requests, checking only after incrementing does not stop the counter from exceeding the quota. A compensating decrement after detecting overflow can fail, be retried, or interleave with other requests.

Similarly, calling `decrement` from 2 down to 0 when attempting to deduct 5 does not prove five units were available.

The requirement **"update only if the condition still holds"** needs an atomic conditional mutation on the same document, or a transaction/alternative design if multiple documents are involved.

## 16. CAS Pattern for Quotas in a Single JSON Document

Replace the non-JSON counter with a JSON document:

~~~json
{
  "tenantId": "tenant-01",
  "used": 99,
  "capacity": 100
}
~~~

Example bounded-retry CAS loop:

~~~java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public boolean reserveOne(
        Collection quotas,
        String quotaKey) {

    for (int attempt = 0; attempt < 5; attempt++) {
        GetResult current = quotas.get(quotaKey);
        JsonObject body = current.contentAsObject();

        long used = body.getLong("used");
        long capacity = body.getLong("capacity");

        if (used < 0 || capacity < 0 || used > capacity) {
            throw new IllegalStateException("Bad quota state");
        }
        if (used == capacity) {
            return false;
        }

        body.put("used", used + 1);
        try {
            quotas.replace(
                    quotaKey,
                    body,
                    replaceOptions().cas(current.cas()));
            return true;
        } catch (CasMismatchException conflict) {
            // Another writer won; re-read the new state.
        }
    }
    throw new IllegalStateException("Quota too contended");
}
~~~

For **a single JSON document**, `replace` succeeds only if CAS still matches the read version. If another writer updated first, the loop re-reads and checks the quota against the latest data.

However, if you must both reserve quota **and create an Invitation document**, that is a **two-document** invariant. This CAS loop still does not make creating the Invitation transactional; you need idempotency, a transaction, or another design.

When replacing a full document, account for TTL, schema, auditing, tenant permissions, and any other Spring Data writers. Do not retry infinitely on CAS mismatch, and do not swallow timeout or permission errors as ordinary CAS conflicts.

## 17. TTL: Counter Expiry Applies at Creation Time

Example of a daily page-view counter key:

~~~text
visits::tenant-01::2026-11-25
visits::tenant-01::2026-11-26
~~~

The SDK can set expiry:

~~~java
import java.time.Duration;
import static com.couchbase.client.java.kv.IncrementOptions.incrementOptions;

long dayCount = counters.binary().increment(
        "visits::tenant-01::2026-11-25",
        incrementOptions()
                .initial(1)
                .delta(1)
                .expiry(Duration.ofDays(8)))
    .content();
~~~

**Important:** Per SDK `IncrementOptions`, `expiry(...)` applies when the counter is **newly created**. If the key **already exists**, the expiry option is ignored and the existing expiration is kept. Increment does not automatically turn TTL into "8 days from the latest increment."

Consequences:

1. TTL may count from when the key was created, not from the start of the reporting day.
2. If expiration must occur at a fixed timestamp, consider `expiry(Instant)` where supported by your version.
3. Late events arriving after key expiration can **recreate** the counter from `initial`, losing the prior value.
4. Bucket/collection `maxTTL` and other operations can affect effective expiry.
5. If you need to change the TTL of an existing counter, inspect the appropriate `touch` API rather than expecting increment to refresh it.
6. Never put TTL on long-lived ID sequence counters if expiration/reset would break uniqueness.

`DecrementOptions.expiry(...)` carries the same caveat when the counter already exists.

## 18. Time Buckets Must Have a Business Definition

The key `2026-11-25` might mean UTC date or store-local date. Those two meanings diverge for events near midnight.

Define explicitly:

- Do you bucket by event timestamp or processing timestamp?
- Which timezone applies—for example, `UTC` or `Asia/Ho_Chi_Minh`?
- How long are late-arriving events accepted?
- Should an event arriving after period close modify an old counter?
- When changing timezone policy, do you version the key schema?
- How many days of data must be retained before TTL cleanup?

Example key format:

~~~text
metric :: tenant-id :: yyyy-MM-dd :: timezone/version

visits::tenant-01::2026-11-25::UTC
~~~

Do not rely on an arbitrary server's default timezone for date bucketing in multi-instance deployments across timezones. Distinguish **data-cleanup TTL** from **event-time counting rules**.

## 19. Durability Strengthens Write Acknowledgment, Not Transactions

KV counters support durability options:

~~~java
import com.couchbase.client.java.durability.DurabilityLevel;
import static com.couchbase.client.java.kv.IncrementOptions.incrementOptions;

long next = counters.binary().increment(
        key,
        incrementOptions()
                .initial(1)
                .delta(1)
                .durability(DurabilityLevel.MAJORITY))
    .content();
~~~

`DurabilityLevel.MAJORITY` requires replication acknowledgment per durable write semantics, which can increase latency and cost.

Do not conflate guarantees:

| Property | Automatically Guaranteed by Atomic Counter? |
| --- | --- |
| Two increments on same key do not lose updates like get–upsert | Yes, within single-cluster KV operation scope |
| Reaches requested durability level | Per option and mutation outcome |
| Counter and Order commit together | No |
| Retried business request is not counted twice | No |
| No gaps in sequence numbers | No |
| Zero data loss across all disasters/restores | No |
| Identical sum across two XDCR datacenters | No |

When enabling durability, measure p95/p99 latency and handle ambiguous errors/timeouts. If a counter carries accounting values or critical IDs, you also need backup/restore plans, auditing, and reconciliation—not merely higher durability.

## 20. Timeouts and Retries: An Atomic Mutation Can Still Be Doubled

Scenario:

~~~text
Client sends increment(+1).
Server increments 40 -> 41 successfully.
Response is lost / client times out.
Client does not know whether the operation executed.
Client retries increment(+1).
Server may increment 41 -> 42.
~~~

Each individual increment **is atomic**, yet **one logical event has been counted twice**.

Separate outcomes cleanly:

- **Success:** received `CounterResult` and the new value.
- **Clear failure before mutation:** evaluate retry based on cause.
- **Ambiguous timeout:** cannot assume the increment did not happen; blind retry is dangerous.
- **Durability ambiguity:** uncertain whether the mutation reached required durability; apply a reconciliation policy.

Never use `onErrorResume(... -> Mono.just(0L))` or `catch (Exception) { return 0; }` to mask uncertainty: returning 0 misleads downstream consumers into thinking 0 is the real count.

### When Business-Event Exactly-Once Is Required

You need an idempotency key/event ID and durably persisted processing state. If you must update an event marker **and** a counter across two documents, "check marker then increment" is **not atomic** and suffers from races/partial failures.

Consider transactions, or an event-log and deduplicated materialized-view design, or reprocessing from a reconcilable source. Business-level exactly-once is harder than atomicity of a single increment.

## 21. A Counter Maintained from Source Data Can Drift

Suppose `paid-count::tenant-01` increments when an Order becomes `PAID`. There are two operations:

~~~text
Order.status -> PAID
             \
              +--> Increment paid-count
~~~

Without coordination:

- Saving Order succeeds while increment fails → undercount.
- Increment succeeds while saving Order fails → overcount.
- Duplicate event → overcount.
- Transitioning `PAID` to `CANCELLED` without decrementing → overcount.
- Order TTL/deletion not reflected in counter → drift.
- Late events leave the counter lagging behind current state.

A dashboard accepting eventual consistency can use a materialized counter with periodic **reconciliation** via SQL++ `COUNT(1)`/aggregation over source data.

If metrics drive billing or strict inventory, design an appropriate source of truth, outbox/transaction/idempotency, and change history. A per-key counter does not turn into a ledger on its own.

## 22. XDCR: Do Not Write the Same Counter in Two Datacenters

Couchbase XDCR replicates documents between clusters. However, **two clusters concurrently writing the same counter key do not combine two increments into a global addition**.

Example:

~~~text
Cluster A has x = 10
Cluster B has x = 10

A increments x -> 11
B increments x -> 11

XDCR syncs: final x = 12 is not guaranteed.
~~~

Safer patterns:

1. Designate a **single-writer** per critical counter domain.
2. Or split keys by datacenter—for example `visits::dc-a` and `visits::dc-b`—and aggregate totals per policy.
3. Design failover carefully so two writers do not allocate numbers simultaneously during region switchover.
4. Never use active-active per-key sequences for globally unique IDs without additional coordination.

**Per-key atomicity within one cluster does not imply a global atomic counter across XDCR.**

## 23. Hot Keys: One Key Does Not Scale Infinitely

If every request calls:

~~~text
increment("visits::global")
~~~

all mutation traffic concentrates on **one key**. Queueing, high tail latency, timeouts, or pressure on the node/vBucket owning that key can follow.

There is no universal increments/second threshold valid across all deployments. Measure on your actual topology, replication, durability, network, and concurrent load.

### Sharded Counters

Spread events across multiple keys:

~~~text
visits::global::shard-00
visits::global::shard-01
...
visits::global::shard-31
~~~

Each event increments one shard; reading the total sums the shards.

**Tradeoffs:**

- Can raise write throughput by relieving hot-key contention.
- Reading the total requires multiple KV gets or a dedicated aggregation path.
- Sequential reads across shards do not produce an atomic point-in-time snapshot.
- Changing the shard count requires a versioning/migration policy.
- Timeouts, duplicate events, XDCR, and correctness still require handling.

Shard only when benchmarks prove a hot key is the bottleneck rather than adding complexity prematurely.

## 24. Key Design and Multi-Tenancy

A common structure:

~~~text
type :: tenant :: time-window :: optional-shard

visits::tenant-01::2026-11-25::s03
paid-count::tenant-01
order-seq::tenant-01
likes::post-abc123
~~~

Rules:

- Take the tenant from the **authenticated context**—never trust raw client-supplied strings.
- Normalize key components, delimiters, Unicode, and UTF-8 byte lengths.
- Never allow clients to pick arbitrary buckets/scopes/collections.
- Omit PII/secrets from keys and logs unless strictly required.
- Explicitly define which timezone governs date keys.
- Use a dedicated collection to isolate RBAC permissions and counter lifecycles where appropriate.
- Add validation and rate limiting on incrementing endpoints, especially when counts affect billing or quotas.
- Remember that identical key strings in two collections are two distinct documents.

Knowing a counter key **does not mean** the caller is authorized to increment or decrement it. The service's SDK credentials may have broad RBAC; the application must enforce tenant and business authorization.

## 25. SDK Adapter Behind a Domain Port

Do not scatter `BinaryCollection` and collection names into controllers. Define a port expressing intent:

~~~java
public interface VisitCounterPort {
    long recordVisit(String tenantId, String dayUtc);
}
~~~

SDK adapter:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import org.springframework.stereotype.Component;

import static com.couchbase.client.java.kv.IncrementOptions.incrementOptions;

@Component
public final class CouchbaseVisitCounterAdapter
        implements VisitCounterPort {

    private final Collection counters;

    public CouchbaseVisitCounterAdapter(Cluster cluster) {
        this.counters = cluster.bucket("shop")
                .scope("metrics")
                .collection("counters");
    }

    @Override
    public long recordVisit(String tenantId, String dayUtc) {
        // Illustrative: tenantId and dayUtc have already been authenticated
        // and normalized at the application boundary.
        String key = "visits::" + tenantId + "::" + dayUtc;

        return counters.binary().increment(
                key,
                incrementOptions().initial(1).delta(1))
            .content();
    }
}
~~~

This is a structural example, not a complete production endpoint: add authorization, key validation, expiry, durability, timeouts, monitoring, and retry policy.

Benefits: every caller shares the same `initial` and key format, changing sharding strategy is easier, unit tests can mock the port, and integration tests target real Couchbase.

## 26. Reactive Atomic Counters

The Java SDK exposes a reactive API on the collection:

~~~java
import com.couchbase.client.java.Collection;
import reactor.core.publisher.Mono;

import static com.couchbase.client.java.kv.IncrementOptions.incrementOptions;

public Mono<Long> recordVisitReactive(
        Collection counters,
        String key) {

    return counters.reactive()
            .binary()
            .increment(
                    key,
                    incrementOptions().initial(1).delta(1))
            .map(result -> result.content());
}
~~~

`Mono<Long>` emits the post-mutation counter value on success. Reactive execution does not alter server atomicity and **does not add idempotency**.

### Avoid Blocking in WebFlux

~~~java
// WRONG: Mono.just executes the blocking expression eagerly when creating the Mono.
Mono<Long> bad = Mono.just(
        counters.binary().increment(key).content());
~~~

~~~java
// WRONG on the event loop: blocking a reactive operation.
Long bad = counters.reactive().binary()
        .increment(key)
        .map(result -> result.content())
        .block();
~~~

If multiple mutations are needed:

~~~java
Flux.fromIterable(counterKeys)
        .flatMap(key ->
                counters.reactive().binary().increment(key),
                16);
~~~

`flatMap(..., 16)` bounds concurrent inner publishers; it does **not** turn multiple increments into a transaction, preserve result ordering, or deduplicate events. Manage subscriptions, lifecycle, results, and errors cleanly in the application pipeline.

## 27. Errors to Distinguish in SDK Counters

| Situation | Response to Design |
| --- | --- |
| Missing key, no `initial` passed | Not found; decide between initializing vs. data error |
| Key contains JSON or invalid counter format | Report schema error; never overwrite blindly |
| `delta`/`initial` violates policy | Validate before sending mutation |
| Timeout/ambiguous | Never blindly retry; use idempotency/reconciliation |
| Durability unmet | Classify by operation and policy |
| Insufficient permissions | Return error/audit; never fall back to broader privileges |
| Counter reset by TTL | Verify time-window lifecycle |
| Value approaching overflow | Block or switch strategy |
| Hot key | Benchmark, then consider sharding |
| Multi-datacenter writers | Single-writer or per-DC keys |
| Counter diverges from source `COUNT` | Reconciliation / materialized projection repair |

Never turn all errors into "0 views" or "no data," because doing so hides an ambiguous mutation that may already have succeeded.

## 28. Integration Testing Atomicity Across Concurrent Writers

Seed a fresh test key, fire `N=100` concurrent increments, and wait for **all** to succeed:

~~~text
Given:
  test key does not exist yet
  N=100 calls with initial=1, delta=1

When:
  run N calls concurrently and wait for all calls to succeed

Then:
  final counter value is N
  N returned values are all distinct
~~~

Do not assert that task A "must receive 1" or task B "must receive 2": **completion** order differs from server execution order.

Test conditions:

1. Dedicated key per run, untouched by writers outside the test.
2. No ignored timeouts.
3. Run against real Couchbase / Testcontainers / a test cluster matching pinned versions.
4. Do not read the final value while publishers/futures are still in flight.
5. Clean up test keys safely without touching production data.

Also test: two requests racing to create the key, delta greater than 1, missing counter, same key in two collections, malformed counter value, underflow clamping at 0, TTL expiration/recreation, and durability policies.

## 29. Testing Invariants That Counters Do Not Guarantee

### Test A — Quota

~~~text
Given used=99, capacity=100
When  two requests concurrently reserve one slot
Then  only one request succeeds
And   used never exceeds 100
~~~

Use CAS conditional mutation or an appropriate transaction—**never** raw increment that merely errors after exceeding 100.

### Test B — Sequence Gaps

~~~text
When  increment order-seq -> 105
And   creating the Order fails
Then  number 105 may remain skipped
~~~

If requirements forbid gaps, this technique is **insufficient**.

### Test C — Retrying the Same Event

~~~text
Given eventId="evt-42"
When  the same event is sent twice
Then  count only once if required by contract
~~~

Atomic increment alone **cannot satisfy Then**; test idempotency/transactions at the business layer.

### Test D — XDCR

Two clusters write the same key under bidirectional XDCR. Do not assume two increments merge into a sum of two units.

### Test E — Sync with Source Data

Seed `PAID` Orders, compare `COUNT(1)` with the materialized counter; simulate duplicate events, order cancellations, and TTL/deletions, and verify the reconciliation mechanism.

## 30. Benchmarks and Operational Observability

Metrics to track:

| Metric | Purpose |
| --- | --- |
| Increments/s on hot keys | Detect per-key bottlenecks |
| p50/p95/p99 mutation latency | Tail latency under load |
| Timeout/ambiguity rate | Risk of uncertain retries |
| Durability overhead | Cost of `MAJORITY` |
| CPU/heap/network | Client and server resource usage |
| Shard skew | Is load distributed evenly across shards? |
| TTL resets | Keys expiring/recreating against policy |
| Drift vs. source SQL++ `COUNT` | Detect materialized counter divergence |
| Duplicate event rate | Verify idempotency |
| Values nearing numeric limits | Prevent overflow/wrap-around |

Never benchmark throughput of a single increment against a multi-document transaction and conclude the atomic counter approach is "better": they satisfy different correctness requirements.

## 31. Selection Matrix

| Requirement | Starting Choice | Limitation |
| --- | --- | --- |
| Near-real-time view metrics | KV counter | Requires duplicate policy and reconciliation |
| Daily visit counts | KV counter with time-bucket + TTL | Expiry only at creation; late events can reset |
| `views` field in a JSON entity | Sub-document increment | Not a KV full-document counter |
| Internal ID sequence tolerating gaps | KV counter without TTL | Must manage overflow, restore, timeouts |
| Gapless regulatory document numbers | Dedicated business design | Single counter is insufficient |
| Quota not exceeding N | CAS/transaction | Raw increment is not check-and-set |
| Deducting inventory only when sufficient | CAS/transaction/inventory model | Decrementing to 0 does not prove stock |
| Counting current documents matching a filter | SQL++ `COUNT` | Index/query cost; live state semantics |
| Fast dashboard counts | Materialized counter/projection | Must be maintained and reconciled |
| Global counter on active-active XDCR | Single-writer / per-DC keys | No default global atomic increment |
| Extremely high per-key write throughput | Benchmark / sharded counters | Sum reads are not atomic snapshots |
| Logical event counted once across retries | Idempotency + transaction/log | Atomic mutation is only one piece |

## 32. Code Review Checklist

### API, Data, and Numeric Range

- [ ] Counter keys/collections are separated from JSON entities using Repository mapping.
- [ ] `initial` and `delta` semantics are documented clearly.
- [ ] `CounterResult.content()` values are validated against business range limits.
- [ ] Policy prevents unsigned wrap-around if used for ID allocation.
- [ ] Floor-zero decrement is never used as "deduct if sufficient."
- [ ] Unconditional get–upsert without CAS is never used to simulate atomic increment.
- [ ] When targeting a JSON field, `mutateIn` is used with signed/overflow behavior understood.

### Scope and Lifecycle

- [ ] Uses Spring-managed `Cluster`/`Collection`.
- [ ] Keys include tenant/time-window/shard where needed; tenant is authenticated.
- [ ] Clients cannot pick arbitrary keyspaces or unbounded amounts.
- [ ] No TTL on sequences that must persist long-term.
- [ ] Team understands counter operation expiry applies only at creation.
- [ ] XDCR single-writer/failover strategy is defined.
- [ ] Hot keys are benchmarked and monitored.

### Correctness and Operations

- [ ] Appropriate durability option chosen.
- [ ] Ambiguous timeouts are never retried blindly.
- [ ] Critical business events enforce idempotency.
- [ ] Materialized counters have reconciliation/rebuild mechanisms.
- [ ] Quotas/inventory never rely solely on raw increment/decrement.
- [ ] Concurrency, error, TTL, and security tests exist.
- [ ] Reactive code never calls `block()` on the event loop.

## 33. Hands-On Exercise

**A. Daily Visit Counter**

1. Create collection `shop.metrics.counters`.
2. Define keys as `visits::{tenant}::{dayUtc}`.
3. Inject the Spring-managed `Cluster`.
4. Increment with `incrementOptions().initial(1).delta(1)`.
5. Set an 8-day TTL and verify subsequent increments do not refresh expiry.
6. Fire 100 concurrent increments and verify the total once all succeed.
7. Write a reactive variant using `counters.reactive().binary().increment`.
8. Simulate a timeout followed by a retry and explain why double-counting can occur.

**B. Order Reference Allocation**

1. Use key `order-seq::tenant-01` with no TTL.
2. Increment and create the Order using `insert` with the new ID.
3. Simulate an insert failure after increment and observe the gap.
4. Design idempotency for the create command.
5. Describe how to detect if the counter was reset after a restore/failover.
6. Compare with UUID/ULID when only uniqueness is required.

**C. Quotas and Conditions**

1. Create a JSON document with `used` and `capacity`.
2. Write a bounded CAS loop to reserve one slot.
3. Fire two concurrent requests when `used = capacity - 1`.
4. Verify only one request succeeds.
5. Add the requirement to create an `Invitation` document and specify what mechanism keeps quota and `Invitation` consistent.
6. Explain why raw decrement cannot replace check-and-set.

### Self-Check Questions

1. Does "atomic per key" automatically ensure two documents commit together?
2. How does a KV counter differ from a JSON sub-document counter?
3. When a key is missing, what does `initial(100).delta(5)` return?
4. When the key already holds 100, what does that same call return?
5. Does decrementing 5 from a value of 2 return -3?
6. Why can a Java `long` display large unsigned values as negative numbers?
7. Is CAS required for a simple increment?
8. Why can incrementing first and checking quota afterward fail?
9. Does TTL in `IncrementOptions` refresh on every increment?
10. Why can a timeout followed by a retry double-count?
11. Why can a counter-based sequence have gaps?
12. How do SQL++ `COUNT(1)` and a KV counter differ in source of truth?
13. How does sharding improve write throughput, and what are the tradeoffs?
14. Why does bidirectional XDCR lack automatic global atomic counters?
15. Which tests prove atomicity without confusing it with exactly-once processing?

## 34. Official Documentation and Version Cross-Check

- [Couchbase Java SDK — KV Data Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): atomic counters, expiry, durability, and XDCR.
- [Couchbase Java SDK — Documents/Counters](https://docs.couchbase.com/java-sdk/current/concept-docs/documents.html): counter format, unsigned range, and increment/decrement semantics.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): field counters, intra-document atomicity, and signed ranges.
- [Java SDK API — BinaryCollection](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/BinaryCollection.html): `increment/decrement`.
- [Java SDK API — IncrementOptions](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/IncrementOptions.html): `initial`, `delta`, `expiry`, and durability.
- [Java SDK API — DecrementOptions](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/DecrementOptions.html): `delta`, `initial`, and expiry.
- [Java SDK API — CounterResult](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/CounterResult.html): `content()` returning post-mutation value.
- [Java SDK API — ReactiveBinaryCollection](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/ReactiveBinaryCollection.html): `Mono<CounterResult>` for reactive counters.
- [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): entity mapping/operations and SDK extension capabilities.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): entity CRUD and optimistic locking.
- [Couchbase Server — SQL++ Aggregate Functions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/aggregatefun.html): `COUNT` and aggregations over source data.

Examples use common **Couchbase Java SDK 3.x** APIs. When implementing, verify API signatures, converters, durability/expiry options, and integration results against your pinned Couchbase Server, Java SDK, and Spring Data Couchbase versions. Full academic/compilation integration QA belongs to the testing phase following content authoring.

> **Key Takeaway:** **KV atomic counters protect increments/decrements on a single key from lost updates—they do not protect an entire business workflow.** Choose KV counters for simple per-key numbers, sub-document counters for JSON fields, CAS when conditional checks are needed, and transactions/idempotency when invariants span multiple operations. Always understand `initial`, `delta`, unsigned ranges, creation-only TTL, XDCR risks, and ambiguous retries before using counters for quotas, inventory, or critical identifiers.
