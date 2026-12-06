# Bounding External Service Lookups Per Record

> **Chapter:** Joining and Enrichment  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while managing state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why calling an external service **once per record** creates an *N+1 lookups* problem, causing high latency, congestion, and cost.
2. Distinguish **record count**, **distinct lookup key count**, **API call count**, **concurrency limits**, and **rate limits**.
3. Design call-reduction approaches: conditional early filtering, extracting distinct keys, batch APIs, caching, request coalescing, and joining against internal reference data.
4. Write Java 17 code to enrich an order set with repeated customer keys using batch lookups, preserving order and verifying output against per-record calls.
5. Explicitly handle missing keys, timeouts, partial responses, retries, load limits, circuit breakers, and late-arriving records.
6. Evaluate correctness and efficiency across batch, streaming, and distributed processing, including controlling effective times of reference data.

## 2. What Is External Service Enrichment?

Suppose a source provides orders `Order(orderId, customerId, status, amountVnd)`. A report needs `customerTier` supplied by a customer profile service. The enrichment stage can be visualized as:

```mermaid
flowchart LR
    S[(Orders)] --> V["Validate + normalize"]
    V --> F["Filter reportable orders"]
    F --> E["Lookup customer profile"]
    P[("Customer Profile API")] --> E
    E --> G["EnrichedOrder"]
    G --> A["groupBy(tier) + sum(amount)"]
    A --> K[(Report sink)]
    V -->|Invalid schema| Q[(Quarantine)]
    E -->|Cannot enrich| R[(Retry / error sink)]
```

When `customerId` is shared between orders and the customer table, this is a **keyed join**. If customer info resides in a local `Map`, database, or readable snapshot, joining is usually cheap. If an HTTP/gRPC or network service must be called for **each** order, external access costs can dwarf parsing, filtering, or `map` inside Java.

For example, five orders carry customer keys in sequence:

```text
c-01, c-02, c-01, c-03, c-02
```

A loop calling `GET /customers/{id}` runs five times even though there are only **three distinct keys**. If the service supports fetching multiple IDs per request, two calls suffice with a two-key-per-request limit; with a prepared local snapshot, network calls inside the order loop drop to 0.

Key insight: optimization is not merely "calling faster", but **eliminating unnecessary lookups while preserving exact data semantics**.

## 3. The N+1 Problem and Real-World Costs

A natural snippet that easily creates a bottleneck:

```java
for (Order order : orders) {
    CustomerProfile profile =
        profileClient.getByCustomerId(order.customerId());
    write(enrich(order, profile));
}
```

With `N` orders and each iteration making one request, total requests equal `N`. The term *N+1* comes from the pattern "one call to fetch a parent list, then N calls for related details"; in pipelines, even without the "+1", there are **N remote lookups**.

Let:

- `N`: source records requiring enrichment.
- `U`: **distinct** lookup keys after normalization and validity filtering.
- `B`: maximum keys allowed per batch request.
- `L`: average/typical single-request latency in the measured context.

In an idealized sequential network-cost model:

| Approach | Approximate lookup calls | Characteristics |
|---|---|---|
| Call per record | `N` | Simple code, many duplicate requests |
| Lookup per distinct key | `U` | Reduced when many records share keys |
| Batched distinct-key lookup | `ceil(U / B)` | Reduced further if the API genuinely supports batching |
| Fully warmed cache | Near 0 requests for cached keys | Requires managing TTL, data staleness, and cache scope |
| Join against local snapshot | 0 network requests **inside per-record loop** | Carries snapshot sync, memory, and consistency costs |

With `N = 1,000,000`, `U = 20,000`, `B = 500`, call counts can drop from **1,000,000** down to **40** if all distinct keys are batched and the API responds in full. This is a modeled call-count comparison, not a real throughput forecast—larger batch responses, payload limits, processing rates, and concurrency all vary.

**Latency, throughput, and API cost are three separate concerns:** fewer requests cut per-request fixed overhead, yet large responses consume parsing CPU and memory, increasing time-to-first-record. Good plans measure request count, response bytes, p95 latency, and pipeline delay together.

## 4. Before Optimizing: Define the Enrichment Contract

Do not turn an API call into a `Map.get` without settling business rules first:

| Question | Example rule to document |
|---|---|
| What is the lookup key? | `(tenantId, customerId)`, not `customerId` alone if IDs can repeat across tenants |
| How are keys normalized? | Trim whitespace / change case **only when contract allows** |
| Which enriched fields are mandatory? | Is `tier` required to publish the report? |
| What does key-not-found mean? | Is `404/NOT_FOUND` valid data or an error needing investigation? |
| May service errors map to `UNKNOWN`? | Usually **no**: network errors differ from nonexistent customers |
| What point in time does reference data represent? | Current customer tier or tier when the order occurred? |
| Can one key yield multiple records? | If lookup returns history, select effective version or model one-to-many join |
| Must output preserve input order? | Must records keep encounter order or emit as completed? |
| Do retries duplicate sink writes? | Require idempotent write keys, checkpoints, and versioning |
| Do inputs contain sensitive data? | Never arbitrarily log PII or credentials |

In particular, **caching by current `customerId`** is not necessarily accurate for "customer tier **at purchase time**". If data has effective times, use *as-of* lookups by `eventTime`, `validFrom/validTo`, or contract-compliant snapshots/versions.

## 5. Strategy 1: Do Not Enrich Unnecessary Records

If a report uses only `PAID` orders, consider placing the `PAID` filter before profile lookups:

```java
var selected = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .toList();

// Enrich only PAID orders for the revenue-reporting branch.
```

This is **safe only when** status is already normalized, the filter does not depend on customer profile fields, and remaining branches (auditing, `PENDING` stats, validation, error sinks) are not clipped off. If every `customerId` must be validated regardless of status, filtering ahead of lookup can skew data-quality reports.

Distinguish:

- **Business filtering:** valid records outside this branch's scope can skip expensive lookups for that branch.
- **Validation:** records violating the source contract must still route to the proper error stream.
- **Routing:** records may feed multiple sinks; optimizing one branch must not break others.

Never push a filter ahead of a join if the predicate actually depends on joined fields. For instance, `customerTier == GOLD` cannot be evaluated before obtaining tier unless another source already supplies it.

## 6. Strategy 2: Look Up Distinct Keys Instead of Repeating Per Record

For a finite order set, extract keys from orders needing enrichment and deduplicate by the **normalized lookup key**:

```java
List<String> uniqueCustomerIds = selected.stream()
    .map(Order::customerId)
    .distinct()
    .toList();
```

`List.stream()` preserves encounter order, so `distinct()` keeps keys in first-seen order. When deterministic API call order is helpful, this is an advantage; if a batch service requires another ordering, sort keys **after** finalizing semantics.

After fetching lookup results:

```java
Map<String, CustomerProfile> profiles = fetchProfiles(uniqueCustomerIds);

List<EnrichedOrder> enriched = selected.stream()
    .map(order -> {
        CustomerProfile profile = profiles.get(order.customerId());
        return merge(order, profile);
    })
    .toList();
```

This is a **many-to-one join** between each order and a unique profile, not a one-to-one join across the whole datasets. Output ordering stays aligned with `selected` when `map` preserves encounter order—unlike iterating `profiles.values()`, which follows the `Map`'s internal ordering.

**Memory cost:** the lookup map holds roughly `O(U)` profiles, in addition to `O(N)` source memory if orders sit in a `List`. For large or unbounded streams, do not accumulate all keys indefinitely; use bounded batches, size-limited caches, or snapshots/state stores as appropriate.

## 7. Strategy 3: Batch Lookups Bounded by Key Count and Byte Size

If the API offers `POST /customer-profiles:batchGet` returning profiles for multiple IDs in one call, chunk distinct keys within limits:

```text
unique keys = [c-01, c-02, c-03, c-04, c-05]
maxKeysPerCall = 2

Request 1: [c-01, c-02]
Request 2: [c-03, c-04]
Request 3: [c-05]  ← partial final batch still must be sent
```

A well-defined batch API should specify:

1. `maxKeysPerCall` and **max request/response bytes**; many long string IDs can still exceed payload limits.
2. How responses map back to **IDs**—never rely on response array position unless explicitly guaranteed.
3. Behavior on **duplicate IDs**, missing IDs, individual item failures, and whole-batch failures.
4. Pagination/continuation tokens if partial results return due to response size caps.
5. Rate limits, timeouts, and retry policies; a failing large batch may need splitting.
6. Snapshot/version rules so profiles aren't returned from inconsistent effective times.

`Batch lookup` does not mean firing B individual requests concurrently; it means **one request carrying multiple keys**. If no batch API exists, you can still cut calls via caching or bringing reference data locally for joins.

## 8. Complete Java 17 Example: Cutting 4 Calls Down to 2

The example below uses a **simulated service** implementing `fetchBatch` to focus on the strategy; it runs in Java 17 **without real HTTP**. Input has five orders: one `PENDING` order is excluded from **this revenue-reporting branch** after validation; the remaining four `PAID` orders have **three** distinct `customerId`s. Batch limit is **2** keys.

For a fair comparison, naive and optimized paths hit **the exact same immutable profile catalog**, and their ordered outputs must match.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class BoundedEnrichmentExample {
    enum Status { PAID, PENDING, FAILED }

    record Order(
        String orderId,
        String customerId,
        Status status,
        BigDecimal amountVnd
    ) {}

    record CustomerProfile(String customerId, String tier) {}
    record EnrichedOrder(Order order, String customerTier) {}

    interface ProfileService {
        // Returns profiles by key; absent IDs are omitted.
        // Service errors must throw exceptions, never masquerade as "not found".
        Map<String, CustomerProfile> fetchBatch(List<String> customerIds);
    }

    static final class FakeProfileService implements ProfileService {
        private final Map<String, CustomerProfile> source;
        private final int maxBatchSize;
        private int requestCount;

        FakeProfileService(
                Map<String, CustomerProfile> source, int maxBatchSize) {
            if (maxBatchSize <= 0) {
                throw new IllegalArgumentException("maxBatchSize > 0");
            }
            this.source = Map.copyOf(source);
            this.maxBatchSize = maxBatchSize;
        }

        @Override
        public Map<String, CustomerProfile> fetchBatch(
                List<String> customerIds) {
            if (customerIds.isEmpty()
                    || customerIds.size() > maxBatchSize) {
                throw new IllegalArgumentException("BATCH_LIMIT");
            }
            requestCount++;
            Map<String, CustomerProfile> result = new HashMap<>();
            for (String id : customerIds) {
                CustomerProfile profile = source.get(id);
                if (profile != null) {
                    result.put(id, profile);
                }
            }
            return result;
        }

        int requestCount() {
            return requestCount;
        }
    }

    // Lesson rule: genuinely missing profile -> tier UNKNOWN.
    // Real systems must distinguish NOT_FOUND from service failures.
    static EnrichedOrder merge(
            Order order, CustomerProfile profile) {
        String tier = profile == null ? "UNKNOWN" : profile.tier();
        return new EnrichedOrder(order, tier);
    }

    // N+1 approach: one service call per order.
    static List<EnrichedOrder> perRecord(
            List<Order> orders, ProfileService service) {
        List<EnrichedOrder> out = new ArrayList<>();
        for (Order order : orders) {
            CustomerProfile profile = service
                .fetchBatch(List.of(order.customerId()))
                .get(order.customerId());
            out.add(merge(order, profile));
        }
        return List.copyOf(out);
    }

    // Two-step approach: extract unique keys -> batch API -> join.
    static List<EnrichedOrder> batched(
            List<Order> orders,
            ProfileService service,
            int maxKeysPerCall) {
        if (maxKeysPerCall <= 0) {
            throw new IllegalArgumentException("maxKeysPerCall > 0");
        }
        List<String> uniqueIds = orders.stream()
            .map(Order::customerId)
            .distinct()
            .toList();

        Map<String, CustomerProfile> byId = new HashMap<>();
        for (int start = 0; start < uniqueIds.size();
                start += maxKeysPerCall) {
            int end = Math.min(start + maxKeysPerCall, uniqueIds.size());
            List<String> batch = uniqueIds.subList(start, end);
            byId.putAll(service.fetchBatch(batch));
        }

        return orders.stream()
            .map(order -> merge(order, byId.get(order.customerId())))
            .toList();
    }

    public static void main(String[] args) {
        List<Order> all = List.of(
            new Order("o-01", "c-01", Status.PAID,
                new BigDecimal("120000")),
            new Order("o-02", "c-02", Status.PENDING,
                new BigDecimal("50000")),
            new Order("o-03", "c-01", Status.PAID,
                new BigDecimal("30000")),
            new Order("o-04", "c-03", Status.PAID,
                new BigDecimal("70000")),
            new Order("o-05", "c-02", Status.PAID,
                new BigDecimal("10000"))
        );

        Map<String, CustomerProfile> catalog = Map.of(
            "c-01", new CustomerProfile("c-01", "GOLD"),
            "c-02", new CustomerProfile("c-02", "SILVER"),
            "c-03", new CustomerProfile("c-03", "BASIC")
        );

        // Assume all Orders passed validation/normalization in an earlier stage.
        List<Order> paid = all.stream()
            .filter(order -> order.status() == Status.PAID)
            .toList();

        FakeProfileService baselineService =
            new FakeProfileService(catalog, 2);
        FakeProfileService optimizedService =
            new FakeProfileService(catalog, 2);

        List<EnrichedOrder> baseline = perRecord(
            paid, baselineService);
        List<EnrichedOrder> optimized = batched(
            paid, optimizedService, 2);

        if (!baseline.equals(optimized)) {
            throw new AssertionError("ENRICHMENT_CHANGED_RESULT");
        }
        Map<String, BigDecimal> byTier = optimized.stream()
            .collect(Collectors.toMap(
                EnrichedOrder::customerTier,
                row -> row.order().amountVnd(),
                BigDecimal::add
            ));

        System.out.println("Paid records: " + paid.size());
        System.out.println("Per-record calls: "
            + baselineService.requestCount());
        System.out.println("Batch calls: "
            + optimizedService.requestCount());
        System.out.println("Same ordered result: "
            + baseline.equals(optimized));
        new TreeMap<>(byTier).forEach((tier, amount) ->
            System.out.println(tier + ": " + amount.toPlainString()));
    }
}
```

Expected output:

```text
Paid records: 4
Per-record calls: 4
Batch calls: 2
Same ordered result: true
BASIC: 70000
GOLD: 150000
SILVER: 10000
```

### Details to Examine in the Example

- `filter(PAID)` removes one order outside **this reporting branch**, because business rules call only for `PAID` revenue.
- `distinct()` shrinks four enrichable orders to three keys: `c-01`, `c-03`, `c-02`. At batch size 2, two calls suffice.
- `byId` holds one profile per key, then `map` over `orders` preserves **original order sequence** and reuses profiles for orders sharing customers.
- Both variants use independent simulated services so call counts do not mix. In live services, also measure latency, payload sizes, retries, and errors.
- `HashMap` does not guarantee iteration order; this **does not affect output** because results stream from `orders.stream()`, never iterating `byId.values()`.
- The `UNKNOWN` rule in `merge` applies only to a **missing key returned cleanly by the service** per the illustrative contract. Turning timeouts or HTTP 500/429 into `UNKNOWN` masks operational outages and corrupts reports.
- `batched` illustrates a **finite dataset already in a List**, not a bounded-memory streaming design. Large sources require batch buffers, bounded caches, or local joins.

## 9. Strategy 4: Caching, Negative Caching, and Request Coalescing

Batch APIs are not the only option. When orders arrive at different times with the same `customerId`, **keyed caching** avoids repeat calls across batches:

| Cache type | Benefit | Risks / constraints |
|---|---|---|
| **Intra-batch** cache | Avoids looking up the same key multiple times in one batch | Not reused across batches |
| **Job-scoped** cache | Cuts requests across chunks of a batch job | Memory grows with key count; needs refresh policy |
| **Bounded TTL** cache | Practical for long-running streams | Data can go stale; evicted keys must be re-fetched |
| **NOT_FOUND** cache (*negative cache*) | Avoids repeatedly querying genuinely absent keys | Never cache indefinitely since entities may be created later |
| Keyed **single-flight** | Concurrent tasks requesting one key share one in-flight request | Must handle failed futures and clean pending state promptly |
| **Reference snapshot**/local lookup | Local reads, zero per-record API calls | Snapshot load cost, versioning, memory, and effective-time rules |

A **cache key** must include every attribute affecting output: potentially `tenantId`, `customerId`, `profileVersion`, `effectiveDate`, locale, or access rights. Using `customerId` alone in a multi-tenant service risks data leakage and wrong profiles.

### Cache Hits Do Not Equal Correctness

A profile upgrades from `SILVER` to `GOLD` at 10:00. A "current tier" report needs fresh data per policy; a 24-hour TTL cache can serve stale `SILVER`. Conversely, a "tier at purchase time" report requires historical snapshots, not always the current `GOLD`.

When sources can mutate, define cache policies by **acceptable staleness** or **version**. TTL is a technical mechanism; freshness is a business commitment.

### Do Not Mechanically Use `computeIfAbsent` for Remote I/O

`Map.computeIfAbsent` works nicely for simple in-memory caches, yet performing network calls inside the mapping function can block threads for long durations, cause lock contention in certain structures, and complicate timeout/retry handling. Concurrent caches must address single-flight-per-key semantics, exception cleanup, failing-future eviction, and global in-flight caps. In distributed streams, per-worker caches do not form a global cache.

## 10. Strategy 5: Local Joins or Snapshot-Based Enrichment

When lookup data updates infrequently and key volume is bounded, you can:

1. Fetch a versioned, effective-time-stamped snapshot from the reference source before processing.
2. Build `Map<Key, Profile>` or a local lookup table, enforcing key uniqueness.
3. Scan the order source and enrich via `Map.get(key)`, making zero per-record network calls.
4. Reconcile the snapshot, record the version used, and establish a controlled refresh process.

```mermaid
flowchart TB
    R[(Reference service / database)] --> S["Fetch snapshot/version"]
    S --> M["Map<Key, Profile> or local table"]
    O[(Orders source)] --> V["Validate + filter"]
    V --> J["Local keyed join"]
    M --> J
    J --> A["Group / aggregate"]
    A --> D[(Sink)]
```

In **batch**, snapshots ensure every record in a job references the same data version, aiding verification and re-runs. In **distributed** setups, small snapshots can be broadcast to workers; large ones require partitioning or external state stores. In **streaming**, swapping snapshots demands version/broadcast-state strategies and clear rules on which version each event uses.

Avoid local snapshots when data needs ultra-low freshness without an update path, or when the reference table exceeds worker resources. For one-to-many joins, a single-value `Map<Key, Profile>` drops rows; model the full relationship or effective-time profile instead of picking arbitrarily.

## 11. Rate Limits vs. Concurrency Limits vs. Batch Size Limits

Three mechanisms are often lumped together as "rate limits", yet each controls something different:

| Mechanism | What does it bound? | Example |
|---|---|---|
| **Batch size** | Keys inside **one request** | Max 100 IDs/request |
| **Concurrency / in-flight limit** | Requests **running simultaneously** | Max 4 requests |
| **Rate limit** | Requests or quota units **per time interval** | Max 20 requests/second |

A concurrency limit `C` does not guarantee staying below `R` requests/second. If the server replies instantly, 4 concurrent requests can generate hundreds of requests/second. Conversely, a 20 requests/second cap does not keep in-flight counts low when latency spikes.

A rough throughput model with average request duration `L` seconds:

\[
\text{throughput requests/sec} \lesssim \min\left(R,\frac{C}{L}\right)
\]

This is a steady-state approximation, not a substitute for measuring p95/p99 latency, load bursts, queue wait times, and actual quotas. Limit **request counts, ID counts, and payload bytes** whenever the API enforces all three quotas.

### Controlled Execution Plan

Suppose a service allows at most 20 requests/second, four concurrent requests, and 100 keys per batch:

```text
Source → gather 100 keys or wait timeout expires
       → enqueue into BOUNDED queue
       → acquire request-rate quota (20 req/s)
       → run only when an in-flight slot is free (4)
       → validate response + map results back to records
       → write sink / checkpoint per contract
```

For large sources, never submit all one million tasks at once and rely solely on thread count: executors with unbounded queues exhaust memory. **Bound pending requests**, or admit new data only as prior requests finish.

### Java 17 Sketch: Bounding In-Flight Tasks

The snippet below illustrates only bounded in-flight execution over a finite set of `request`s. It is not a full HTTP client and omits a per-second rate limiter:

```java
ExecutorService pool = Executors.newFixedThreadPool(4);
ExecutorCompletionService<BatchResult> done =
    new ExecutorCompletionService<>(pool);
int inFlight = 0;

try {
    for (BatchRequest request : requests) {
        if (inFlight == 4) {
            BatchResult finished = done.take().get();
            persist(finished); // Must distinguish errors/commits per contract.
            inFlight--;
        }
        done.submit(() -> callBatchApi(request));
        inFlight++;
    }
    while (inFlight > 0) {
        persist(done.take().get());
        inFlight--;
    }
} finally {
    pool.shutdown();
}
```

The snippet assumes application-defined `BatchRequest`, `BatchResult`, `requests`, `persist`, and `callBatchApi`, plus imports from `java.util.concurrent`. With `CompletionService`, results arrive in **completion order**, not guaranteed source order. If the sink requires ordering, tag each item with `sequenceId` and re-order before writing, using bounded reorder buffers and policies for stalled requests.

In real systems, enforce **timeouts** on every request and cancellation/abort paths on failure so hanging requests never pin slots forever. Per-second rate limiting sits as **a separate layer** alongside this.

## 12. Timeouts, Retries, Backoff, Circuit Breakers, and Backpressure

The weakness of remote lookups is making a high-speed data pipeline depend on external infrastructure. Classify failures before reacting:

| Situation | Recommended response | What not to do |
|---|---|---|
| Key missing and API returns valid `NOT_FOUND` | Apply missing policy: `UNKNOWN`, quarantine, or separate route | Treat it as a timeout |
| `429 Too Many Requests` | Respect `Retry-After` where applicable, throttle, backoff with jitter | Immediate unbounded retries |
| Timeout, transient network error | Bounded retries, explicit timeouts, idempotency if request writes | Block all workers indefinitely |
| Transient `5xx` | Exponential backoff + jitter within retry budget and API policy | Crank up concurrency while server is overloaded |
| `400` because batch contains malformed ID | Fix/quarantine data, split batch to isolate bad IDs if API supports | Retry identical payload endlessly |
| `401/403` | Fix permissions/credentials/config, alert operations | Retry infinitely or assign `UNKNOWN` |
| Partial ID response | Reconcile requested/returned/error IDs, retry only failed items | Assume every missing ID "does not exist" |

A request can **time out on the caller side after the server already processed it**. For read-only lookups without side effects, retries are usually safe; if the lookup logs usage, bills, mutates state, or triggers writes, strict idempotency policies are required.

### Retries Must Have a Budget

For example, retry a request at most three times with increasing backoff plus jitter so workers don't stampede simultaneously. Total retry time must fit within the record/job SLA. Under rate limits, **shed/reduce load** rather than simply injecting extra requests. Count retry-generated requests against the quota.

### Circuit Breakers and Bulkheads

- **Circuit breaker:** when error/timeout rates breach thresholds, temporarily pause calls to an unhealthy service; probe recovery carefully after a cooldown. Thresholds must be tuned from real measurements.
- **Bulkhead:** cap workers/connections/slots dedicated to the profile service so its congestion cannot starve the entire pipeline.
- **Backpressure:** if the lookup queue or output sink fills up, slow or pause source reads; never hold an unbounded backlog in RAM.

```mermaid
flowchart TD
    A["Validated record"] --> Q{"Space in bounded queue?"}
    Q -->|No| B["Backpressure / pause reads"]
    Q -->|Yes| C["Batch & acquire quota"]
    C --> D{"Circuit breaker allows?"}
    D -->|No| E["Defer / fallback per contract"]
    D -->|Yes| F["Call service with timeout"]
    F --> G{"Outcome"}
    G -->|Success| H["Join & write sink"]
    G -->|Not found| I["Dedicated missing path"]
    G -->|Transient error| J{"Retry budget left?"}
    J -->|Yes| K["Backoff + jitter"]
    K --> C
    J -->|No| L[(DLQ / alert)]
```

**Fallbacks must preserve semantics:** if `customerTier` is purely decorative UI metadata, returning "unavailable" on lookup failure may be acceptable. If reports calculate `GOLD`/`SILVER` revenue, substituting `UNKNOWN` on HTTP 500 corrupts numbers; typically hold records pending, raise errors, or halt per data SLA.

## 13. Batch, Streaming, and Distributed: Multi-Level Optimization

### Finite Batch

In nightly jobs, extract distinct customer keys, fetch profiles into a snapshot, and join locally. For huge inputs, group keys in chunks or use temporary tables of distinct keys; avoid `collect(toList())` over the entire input without memory bounds.

**Chunk boundaries are not cache boundaries:** if the same key appears in chunk 1 and chunk 100, an intra-chunk cache re-fetches it; a job-level cache or snapshot reuses it. In return, bound cache size, TTL, and snapshots/versions to avoid stale profiles.

### Continuous Streaming

You cannot wait for all distinct keys of an endless stream. Use **micro-batches capped by key count or max wait time**, TTL caches, request coalescing, and bounded in-flight async I/O.

If enrichment must preserve order **per partition or per key**, parallel requests can finish out of event order. Attach sequence/offset IDs, reorder at the proper boundary, and bound the reorder buffer. Never assume `CompletableFuture` preserves order automatically.

For **event-time** joins, the current profile may not fit a late-arriving event. Use effective-time or versioned reference tables, especially when customer status changed after the event occurred.

### Distributed

If each worker has a concurrency limit of 4 across **20 workers**, the cluster can fire **80 concurrent requests** at the service. Likewise, 20 workers at 20 req/s each generate up to 400 req/s, blowing past shared quotas.

Quota design must be **cluster-wide**: use a shared rate limiter, per-worker quota allocations, or a centralized gateway/adapter. For latency, avoid single bottlenecks; for correctness, records shifting partitions on retry or rescale must still honor identical key/cache/version contracts.

In distributed setups, per-worker caches improve local hit rates yet still trigger duplicate calls to the source across workers. Partition by `customerId` or broadcast reference data where appropriate, weighing shuffle and state-maintenance costs.

## 14. Correctness Bugs Easily Missed When Optimizing Lookups

### 14.1. Missing Differs from Unavailable

If the service returns `404` for `c-404`, the customer may simply be unregistered—a valid fact. If it returns `503`, it is **unknown** whether `c-404` exists. Both should not collapse into `tier=UNKNOWN` if the contract distinguishes them.

### 14.2. Batch Returns Data Out of Request Order

Suppose you send `[c-01, c-02]` and the API returns `[profile(c-02), profile(c-01)]`. Matching by **array index** assigns orders the wrong tiers. Always build a keyed map and verify the response contains no unrequested IDs.

### 14.3. One-to-Many Join Changes Row Counts

If the API returns **multiple** active contracts for one customer, joining can emit multiple rows. Putting them into a single-value `Map<String, Profile>` silently drops records. Either select the right profile by time or model `Map<Key,List<Profile>>` with explicit row-multiplication semantics.

### 14.4. Mixing Profiles Across Tenants

A cache keyed only by `customerId` returns wrong tiers and leaks data if `c-01` exists in two tenants. Include full scope in cache keys and verify service authorization; never share unpartitioned caches across incompatible access groups.

### 14.5. Race When Profile Mutates

If half the orders in one job enrich while `c-01` is `SILVER` and the other half after it turns `GOLD`, tier groupings become irreproducible on replay. Ensure **snapshot consistency**, versions, or effective timestamps per use case. Caching only shifts read timing; it does not guarantee consistency.

### 14.6. Filtering and Deduplicating Out of Order

When all orders need validation, filtering `PAID` ahead of validation masks bad records. If one order has multiple valid payments, deduping by `orderId` drops data; if the same `eventId` replays, failing to dedup before aggregating doubles amounts. Order filters and dedup per contract before optimizing request counts.

### 14.7. Retries Writing Duplicates to Sink

Even when profile lookups are read-only, an enriched record already written to the sink can be reprocessed after a checkpoint failure. Sink writes should use idempotent/upsert keys or transactions. Reducing API calls **does not automatically ensure end-to-end exactly-once** for the pipeline.

## 15. Benchmarking Performance and Verifying Results

To evaluate an optimization, hold **source data, profile version, and enrichment rules identical** between runs. Verify correctness first, then benchmark performance:

| Verification area | What to compare |
|---|---|
| Business output | `orderId`, `customerId`, `tier`, `amount`, and **row counts** |
| Ordering | Whether order encounter order is preserved or contract permits reordering |
| Aggregations | `groupBy(tier)`, sums/counts, and global totals match |
| Error paths | Missing IDs, partial responses, `429/500`, timeouts, malformed payloads |
| Request metrics | `request_count`, `batch_size`, unique IDs, `cache_hit_rate` |
| Limits | Peak in-flight, req/s, response bytes, queue length |
| Latency | Time to first result, p50/p95/p99 lookup latency, throughput |
| Resources | Heap, CPU, GC, cache entry count, and pending queue depth |
| Freshness | Profile version/age, expired-data rate |
| Recovery | Replay outputs, retry counts, sink idempotency, and checkpoints |

### Recommended Test Cases

| Case | Input | Expectation |
|---|---|---|
| No orders needing lookup | `[]` or all orders filtered out | 0 requests; 0 outputs on this branch |
| Same key repeated across orders | `[c-01,c-01,c-01]` | One lookup if cached/batched in same scope |
| Three keys, batch size 2 | `[c-01,c-02,c-03]` | 2 requests, partial final batch of 1 key handled |
| API returns profiles out of order | `[c-02,c-01]` | Joined by ID, never misaligned |
| Nonexistent ID | `c-404` | Defined missing policy, never mixed with service errors |
| Partial response | Some requested IDs absent | Distinguish missing from partial failure; check coverage |
| `429` and `Retry-After` | Service over quota | Back off per policy, bounded retries |
| Timeout/`503` | Transient lookup failure | Never assign business tier that corrupts totals |
| Profile changes version mid-job | `SILVER → GOLD` | Output matches committed snapshot/as-of rule |
| Two tenants share customerId | `tenant-A/c-01` and `tenant-B/c-01` | No shared cache or cross-tenant leakage |
| Multiple concurrent workers | 20 workers, 4 slots each | Global limit stays within real quota |
| Replay after checkpoint failure | Same order re-enriched | Sink does not receive duplicate contributions for same key if disallowed |

### Count Reconciliation

In a validated stage, if every valid record routes to exactly one branch:

\[
\text{recordsValid}=\text{recordsSelected}+\text{recordsNotSelected}.
\]

Post-enrichment, if the contract is **one-to-one or many-to-one** and each order is classified exactly once:

\[
\text{recordsSelected}=\text{enrichedSuccess}
+\text{missingOrDeferred}
+\text{enrichmentFailed}.
\]

Categories must be **mutually exclusive**. Never count a retried record as a new order during reconciliation. For one-to-many joins, design separate row-count reconciliation since each order can emit multiple outputs.

### Checking API Budget

A rough request budget for a finite job can be estimated as:

\[
\text{requestsExpected}
\approx
\left\lceil \frac{\text{uniqueKeysMissCache}}{\text{maxKeysPerBatch}}\right\rceil
+\text{retries}.
\]

In practice, byte-based batch splitting, per-tenant quotas, partial-error responses, and multi-worker contention push counts higher. Measure actual `request_count` to validate assumptions instead of relying solely on formulas.

## 16. Design Process for Bounding Per-Record Lookups

1. **Lock enrichment requirements:** fields to add, join key, mandatory vs. optional, effective time, and missing-data handling.
2. **Measure baseline:** record count, unique keys, potential hit rate, calls/record, p95 latency, and errors/quotas.
3. **Shrink lookup inputs:** validate/normalize keys; filter early only when output semantics and audit branches stay intact.
4. **Pick reuse scope:** dedup keys per chunk, TTL/versioned cache, batch API, or snapshot/local join.
5. **Bound resources:** request size, concurrency, rate limit, queue depth, timeout, and retry budget across the cluster.
6. **Design error paths:** missing, unavailable, partial failure, schema mismatch, circuit breaker, DLQ, and staleness policies.
7. **Preserve semantics:** join by key (not response index), preserve order if required, preserve tenant/snapshot/as-of rules, and retain valid rows.
8. **Verify and operate:** compare against baseline, inject failures, measure requests/CPU/latency, reconcile sink, and test replay/checkpoints.

Design deliverables should include the API/key contract, flow diagram, quota budget, cache policy, failure test cases, and a result comparison on an identical data snapshot.

## 17. Practice Exercises

**Exercise 1 — Calculating Call Counts.** A job reads 2 million orders, 10% in a reportable status. Among reportable orders there are 15,000 distinct customer keys. The API allows 250 IDs/request and up to 30 requests/second. Calculate theoretical requests for per-record calls, distinct-key lookups, and batched lookups. Explain factors causing actual duration to differ from `requests/30`.

**Exercise 2 — Completing the Java Example.** Update `BoundedEnrichmentExample` so `ProfileService.fetchBatch` returns a structure separating `found`, `notFound`, and `failed` per key. Write tests proving a timeout or `503` is never turned into `UNKNOWN` and never silently alters `GOLD/SILVER/BASIC` totals.

**Exercise 3 — Streaming Reads.** A Kafka source delivers 5,000 events/second, many sharing `customerId`. Design a micro-batch of up to 100 keys, a reasonable flush timeout, a TTL cache, a bounded queue, and a global rate limiter. Describe when backpressure must throttle the source and how to handle a stalled request.

**Exercise 4 — Time-Varying Reference Data.** Customer `c-01` upgrades from `SILVER` to `GOLD` on Nov 28. A transaction created on Nov 27 is processed on Nov 29. The report needs customer tier **at purchase time**. Choose a cache key/as-of join or snapshot version; explain why `GET current-tier(c-01)` can fail.

**Exercise 5 — Distributed.** 25 workers are each configured with 5 in-flight slots and 10 req/s. The service permits only 50 in-flight and 100 req/s account-wide. Identify quota-breach risks and propose cluster-wide coordination accounting for retries and autoscaling worker counts.

**Exercise 6 — Pipeline Verification.** Build a dataset with repeated `customerId`, one nonexistent ID, one out-of-order API response, and one transient batch error. Compare per-record vs. batched when the API is healthy; then write an expected-results table when the API fails. Do not compare only grand totals—compare per-order tiers, row counts, ordering, request counts, and error sinks.

### Takeaways

**Bounding external service lookups per record improves both performance and correctness.** Filter the right branches, reuse lookups across distinct keys, prefer batch lookups or local joins where appropriate, and govern caches, quotas, concurrency, timeouts, retries, and backpressure. Always separate **not found** from **service unavailable**, preserve proper snapshots/effective times, and verify outputs before declaring reduced call counts a safe optimization.
