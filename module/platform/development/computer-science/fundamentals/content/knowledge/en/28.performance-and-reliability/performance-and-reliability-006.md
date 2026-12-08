# Fixed Costs, Batching, and Result Reuse

In the **Performance and Reliability** chapter, many major improvements come from a simple observation: **starting any piece of work has a cost**, even when the amount of data to process is tiny. Opening a connection, calling an API, sending a database query, spawning a process, allocating a buffer, or preparing a computation can all consume resources before the main work even begins.

Two common optimization directions are:

- **Batching:** grouping multiple compatible units of work so startup, coordination, or communication overhead is paid fewer times.
- **Reuse (memoization, caching):** retaining prepared results or state to avoid repeating work when conditions permit.

Both tie directly to computer science fundamentals: complexity analysis, data structures, function correctness, memory, operating systems, networking, and databases. However, reducing call counts or raising cache hit rates does not automatically guarantee a faster, more reliable system. You must evaluate latency, throughput, memory, data freshness, and failure behavior.

## 1. What is fixed cost?

**Fixed cost (setup overhead)** is the cost incurred to initialize or coordinate a unit of work, relatively independent of the number of items inside that execution. Examples:

| Activity | Cost paid upfront before main work | Cost scaling with work volume |
| --- | --- | --- |
| HTTP call | Request setup, dispatch, network round trip; sometimes connection setup | Payload transfer, encode/decode, per-item handling |
| DB query | Sending command, initial planning/execution, round trip | Row reads, joins, filtering, result transfer |
| File I/O | Opening file, buffer setup, metadata | Reading/writing actual bytes |
| Background job | Creating job, scheduling, context switching | Computation and I/O of each job |
| Computation | Initializing structures, preprocessing, compiling/preparing | Main algorithmic steps |
| Data encryption | Preparing cipher context and buffers | Encrypting each byte or record |

A simple model for `n` items processed in **a single call** is:

```text
T(n) ≈ F + n × c

F: fixed cost per call (ms)
c: average variable processing cost per item (ms/item)
n: number of items in the call
```

Suppose hypothetically `F = 8 ms` and `c = 0.2 ms`. Processing 1 item takes ~`8.2 ms`; processing 100 items together takes ~`28 ms` under this model.

**Model assumptions:** `F` is only roughly constant within a certain size range and environment; `c` is assumed constant; operations do not overlap; queue pressure, payload limits, and algorithmic shifts are excluded. In real tasks, the cost function may be nonlinear, stepped, or dependent on cache state.

### 1.1. Fixed *per call* vs. fixed *per lifecycle*

Not all startup costs are paid on every request:

- **Per call:** network round trip or query dispatch.
- **Per connection:** TCP/TLS handshake, authentication, or session setup; can be shared across many calls.
- **Per process:** loading libraries, creating thread pools, initializing the runtime.
- **Per deployment:** building indexes, generating precomputed tables, ahead-of-time compilation.

If using a connection pool, do not keep adding TCP/TLS setup cost to **every** query. When measuring, distinguish new connections, reused connections, and pool acquisition wait time.

### 1.2. Big-O and fixed costs

Big-O describes asymptotic cost growth, whereas users wait in wall-clock time. An `O(1)` function can trigger a network call taking many milliseconds; an `O(n)` loop over in-RAM data can be faster in a small workload.

For instance, making `n` calls each with fixed cost `F` yields cost around `nF`, even if internal logic per call is `O(1)`. That is why examining **call boundaries, I/O, and round-trip counts** matters just as much as picking the right algorithm.

## 2. Why does batching save cost?

Consider `n` small tasks sent **sequentially**, each with fixed cost `F` and variable cost `c`:

```text
Individual calls:  T_separate(n) ≈ n × (F + c)
Batched call:      T_batch(n)    ≈ F + n × c + G(n)

G(n): extra overhead to collect, organize, process,
      and distribute batch results (if any)
```

Temporarily assuming `G(n) = 0`, for 100 items, `F = 8 ms`, `c = 0.2 ms`:

| Approach | Expression | Total model time |
| --- | --- | ---: |
| 100 sequential calls | `100 × (8 + 0.2)` | 820 ms |
| One batch of 100 items | `8 + 100 × 0.2` | 28 ms |
| Ratio | `820 / 28` | ~29.3x |

These are **illustrative model numbers**, not benchmark measurements. In real applications, calls may run in parallel, batching adds overhead, backends enforce limits, and large payloads raise transfer time or memory usage. Thus you cannot conclude every system speeds up 29.3x by batching 100 requests.

### 2.1. The essence of batching

```mermaid
flowchart LR
    subgraph S[Individual execution]
      A1[Item 1] --> R1[Call 1]
      A2[Item 2] --> R2[Call 2]
      A3[Item 3] --> R3[Call 3]
    end
    subgraph B[Batched execution]
      C1[Item 1] --> Q[Batch collector]
      C2[Item 2] --> Q
      C3[Item 3] --> Q
      Q --> R[Single call carrying many items]
    end
```

Batching does not necessarily reduce **total per-item operations**. It typically cuts shared overhead such as call counts, round trips, open/close ops, or scheduling. If per-item computation dominates runtime, batching yields little gain.

### 2.2. Average cost per item

When a batch contains `n` items, average cost under the model is:

```text
Average cost per item ≈ F/n + c + G(n)/n
```

As `n` grows, `F/n` shrinks. This is the idea of **amortizing fixed cost** across many units of work.

However, **low average cost** does not mean **low per-item latency**. If you wait until 100 items arrive before sending a batch, the first item may wait far too long before processing starts. For interactive requests, batch-collection wait time can outweigh execution savings.

## 3. Where does batching appear in systems?

| Domain | Individual approach | Batched approach | Risks to check |
| --- | --- | --- | --- |
| Database | Query one product ID at a time | Query a list of IDs in a batch | Query size, parameter limits, missing results |
| API | Call endpoint per object | Endpoint accepting object list | Payload size, partial error status |
| File writes | Many tiny writes | Buffer and write in blocks | Unflushed data loss on crash |
| Event queues | Send one message at a time | Send a batch of messages | Individual acks, duplicates, ordering |
| Data analytics | Process one record per call | Vectorized/batch processing | RAM capacity, batch wait latency |
| ML inference | Infer one sample at a time | Dynamic batching of samples | Device memory, tail latency |
| Networking | Many tiny packets/payloads | Coalesce records when protocol allows | Message size, protocol compatibility |

Systems often stack multiple layers. For example, a web service batches ID lookups into one SQL query, while the driver or database also has internal batching. Do not assume two batching layers always add benefits; measure end-to-end.

### 3.1. Avoiding N+1 queries

Suppose a page lists 50 orders. The application runs 1 query for orders, then 50 more queries for customer names: **51 round trips**.

```python
# Pseudocode, independent of specific DB library:
orders = db.fetch_orders(limit=50)

for order in orders:
    order.customer = db.fetch_customer(order.customer_id)
```

Solutions include joining data in the DB or fetching required customers in a single batch query. What matters is **reducing round trips** while preserving accurate data:

```python
# Pseudocode: returns a mapping from customer_id to customer.
orders = db.fetch_orders(limit=50)
customer_ids = list({o.customer_id for o in orders})
customers = db.fetch_customers_by_ids(customer_ids)

for order in orders:
    order.customer = customers.get(order.customer_id)
```

If some `customer_id` does not exist, define handling rules: return an error, show “not found,” or omit the record? If one customer appears on multiple orders, deduplicating saves work, yet **the output for every order must preserve original positions and count**.

## 4. Python example: batching queries while preserving behavior

To separate **functional correctness** from **call counts**, we simulate a product catalog with two interfaces. This is an illustrative example without a real DB or network:

```python
class Catalog:
    def __init__(self, records: dict[str, str]):
        self.records = records
        self.calls = 0

    def get_one(self, sku: str) -> str | None:
        self.calls += 1
        return self.records.get(sku)

    def get_many(self, skus: list[str]) -> dict[str, str]:
        self.calls += 1
        return {
            sku: self.records[sku]
            for sku in skus
            if sku in self.records
        }


def find_individually(skus: list[str], catalog: Catalog):
    return [catalog.get_one(sku) for sku in skus]


def find_in_batches(
    skus: list[str], catalog: Catalog, batch_size: int = 100
):
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")

    # Preserve first-seen order when deduplicating.
    unique_skus = list(dict.fromkeys(skus))
    by_sku = {}

    for start in range(0, len(unique_skus), batch_size):
        chunk = unique_skus[start:start + batch_size]
        by_sku.update(catalog.get_many(chunk))

    # Restore exact input order and multiplicity, including duplicates.
    return [by_sku.get(sku) for sku in skus]
```

Comparing on identical data:

```python
records = {"A": "Shirt", "B": "Pen", "C": "Bag"}
requested = ["A", "B", "A", "missing"]

single = Catalog(records)
batched = Catalog(records)

original = find_individually(requested, single)
optimized = find_in_batches(requested, batched, batch_size=10)

assert original == ["Shirt", "Pen", "Shirt", None]
assert optimized == original
assert single.calls == 4
assert batched.calls == 1
```

What we verified here is **output equivalence** and **interface call count** in the model. There is not yet proof the batched version is faster over a real network or DB. Optimization is only validated after measuring with representative data sizes, query volumes, and indexing strategies.

Notable details:

- **Ordering:** a dictionary serves as lookup table, while the output list is reconstructed following `skus`.
- **Duplicates:** batching looks up `"A"` once yet still returns both corresponding results.
- **Not found:** both versions return `None`. This is a chosen example contract, not a universal rule for all APIs.
- **Empty batch:** triggers zero `get_many` calls.
- **Size limit:** `batch_size` prevents oversized requests; real limits must match backend constraints.
- **Consistency:** the example assumes records do not mutate mid-flight. With a real DB, individual calls may read at different points in time; switching to one batch query can alter the observed snapshot.

### 4.1. What to test when switching from individual to batched?

Cover at least: empty input, single item, duplicate items, missing items, inputs larger than `batch_size`, partial final batch, partial failures, and total backend failure. If output ordering is contractual, verify order preservation.

If operations have side effects like writing orders, requirements grow subtler. A multi-record write might have **all-or-nothing** semantics or **partial success**, depending on the API and transactions. Never assume batching has identical error semantics to individual calls.

## 5. Batch size: larger is not always better

As batches grow, `F/n` drops. Yet the following can rise:

- Time spent waiting for enough items to form a batch.
- Memory holding buffered items and responses.
- Request/response sizes, transfer time, and deserialization cost.
- Risk of hitting DB, broker, RPC, or device memory limits.
- Duration a large job occupies a worker, lock, or connection.
- Volume of work retried if an entire batch fails.
- Latency of small items stuck behind an oversized batch.

Suppose requests arrive at 2 items/second on average and policy waits for 100 items before sending. Collecting 100 items takes roughly 50 seconds from an empty batch under uniform arrivals; early items wait far too long. Thus dynamic batching typically combines a **size threshold** with a **wait-time threshold**.

```mermaid
flowchart TD
    A[Receive new item] --> B[Insert into bounded buffer]
    B --> C{Enough items or bytes?}
    C -- Yes --> F[Send batch]
    C -- No --> D{Max wait time or deadline reached?}
    D -- Yes --> F
    D -- No --> E[Keep buffering while space remains]
    E --> C
    F --> G[Handle results / partial errors]
```

Thresholds commonly coordinated:

| Threshold | What does it protect? |
| --- | --- |
| `max_items` | Record count in a batch |
| `max_bytes` | Payload size, RAM, transfer limits |
| `max_wait` | Batch-formation waiting latency |
| `deadline` | Avoid processing work past its useful expiration |
| `max_in_flight_batches` | Number of concurrently executing batches |
| `max_pending` | Total buffered work pending |

**There is no universal optimal batch size.** In offline batch jobs, throughput and total cost may dominate. In interactive interfaces, p95/p99 and deadlines usually outweigh shaving a few percent off average compute cost.

### 5.1. Batching break-even point

If forming a batch adds fixed coordination cost `G`, and per-item work cost is identical, we have:

```text
T_separate(n) = n(F + c)
T_batch(n)    = F + G + nc

Batching saves sequential total time when:
(n - 1)F > G
```

For example, `F = 5 ms`, `G = 12 ms`: we need `(n - 1) × 5 > 12`, so `n >= 4` in this integer model. At `n = 3`, saving two setup costs (10 ms) does not offset the 12 ms added to assemble the batch.

When variable per-item costs differ between approaches, use `c_single` and `c_batch` in the equation and measure rather than assuming equality. Parallelizable workloads make comparing sequential total times even less representative of **user-perceived latency**.

### 5.2. Chunking

If a system receives 10,000 IDs while the backend accepts at most 500 IDs per call, split them into chunks of up to 500 instead of sending one giant request. Still, concurrent chunks must be capped per backend capacity. Chunking is a resource-management tool; it does not magically reduce total time if the backend is weak or concurrency exceeds limits.

## 6. Reusing results: avoiding recomputing the same work

Batching reduces **startup overhead across distinct tasks**; reuse reduces **repeating equivalent work**.

Examples:

- Calling the same math expression with identical inputs repeatedly.
- Multiple screens needing rarely changing catalog metadata.
- Compiling a template or building an index structure once for repeated use.
- An expensive reporting query viewed by many users over the same data scope.
- Repeated lookups of the same SKU within one request.

Common mechanisms:

| Mechanism | What is reused? | Example scope |
| --- | --- | --- |
| **Memoization** | Function output keyed by input | Pure functions, repeated calls |
| **In-process cache** | Data in process memory | Lookups, read-heavy configs |
| **Shared/distributed cache** | Data shared across processes | Catalogs, designed session state |
| **HTTP cache/CDN** | Policy-compliant responses | Static assets, public content |
| **Connection pool** | Established connections | DB queries, HTTP calls |
| **Prepared statement / plan reuse** | Statement parsing/planning work | Repeated identically structured queries |
| **Precomputation/materialization** | Precalculated results | Summary tables or lookup tables |

These mechanisms carry **different semantics and reliability guarantees**. Reusing a connection does not mean reusing returned data; HTTP caches follow different rules than a dictionary holding computed values; materialized views require explicit refresh policies.

### 6.1. Memoization with pure functions

A pure function's output depends solely on its inputs, with no observable side effects. For identical inputs, results can be retained for reuse.

```python
from functools import lru_cache

@lru_cache(maxsize=256)
def fibonacci(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n < 2:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)

assert fibonacci(10) == 55
first_info = fibonacci.cache_info()
assert fibonacci(10) == 55
second_info = fibonacci.cache_info()
assert second_info.hits > first_info.hits
```

In this recursive example, caching avoids recomputing overlapping subproblems. `maxsize=256` caps entry count, not absolute memory size. Recursion depth limits still apply for large `n`; real applications may prefer iterative dynamic programming to save stack space.

**Never blindly memoize** functions reading current time, live prices, payment state, permissions, or functions with side effects. If outputs vary by time, user, or config version, include those factors in the key or enforce appropriate expiration/invalidation.

### 6.2. Avoiding duplicate work within a single request

In the catalog example, `dict.fromkeys(skus)` strips duplicate SKUs before querying. This is **deduplication**, a form of result reuse scoped to a single request. Unlike cross-request caching, it avoids holding long-lived state, simplifying expiration concerns.

Three distinct ways to save work:

1. **Deduplicate:** avoid executing the same request twice within one work set.
2. **Batch:** process *different* requests in fewer calls.
3. **Cache:** store results for *subsequent* calls while conditions hold valid.

You can combine all three, though more layers are not automatically better.

## 7. When is caching safe, and when is it dangerous?

A cache typically relies on a **key**, **value**, **validity/expiration rule**, and **eviction/invalidation mechanism**. To use it safely, define what permits two requests to share a result.

### 7.1. Designing cache keys

Suppose a pricing API depends on `product_id`, `currency`, `customer_tier`, and `price_version`. If the cache key uses only `product_id`, a customer in another tier or currency may receive the wrong price.

A key could be structured as:

```text
price:{product_id}:{currency}:{customer_tier}:{price_version}
```

This is a conceptual representation. In real code, encode/normalize values to prevent collisions or delimiter ambiguity. If data is scoped by tenant, region, locale, or permissions, include those factors. Never place tokens, passwords, or sensitive data into unprotected keys or logs.

### 7.2. TTL and invalidation

- **TTL (Time to Live):** data is usable only for a permitted duration, after which it must be refreshed.
- **Invalidate on write:** when the source of truth changes, affected cache entries are deleted or updated.
- **Versioned key:** results include a data/config version; changing versions naturally shifts to a new key.
- **Explicit refresh:** recompute via schedule, events, or business triggers.
- **No-cache for sensitive data:** information requiring strict consistency or security may not suit the available cache.

TTL alone does not guarantee freshness. With a 5-minute TTL, values can be stale within that window depending on when the source updates. Caches backing checkout pricing or inventory need contracts defining acceptable staleness and pre-commit revalidation.

### 7.3. Cache hit, miss, and average cost

Suppose:

- `H`: read cost on a cache hit.
- `M`: cost on a cache miss, including source lookup and populating cache if applicable.
- `h`: hit rate, fraction of lookups hitting the cache in a sample.

Average lookup cost model:

```text
E[T] ≈ h × H + (1 - h) × M
```

Illustrative example: `H = 1 ms`, `M = 40 ms`, `h = 0.90`. Then `E[T] ≈ 0.9 × 1 + 0.1 × 40 = 4.9 ms`, assuming lookups belong to a uniform group with stable costs.

This number **excludes** write cost, refresh, invalidation, memory, and contention. Nor does a high hit rate prove correctness: a cache can serve stale or unauthorized data. Measure **miss rate, data age, memory, error rate, and p95/p99 latency** too.

### 7.4. Cache stampede and expiration load

If a hot key expires and 1,000 concurrent requests all hit the DB simultaneously, cache misses can create a load spike. This is a **cache stampede** or thundering herd.

Mitigations to consider:

- **Single-flight / request coalescing:** one process or coordinator allows only one query to refresh a key while concurrent callers wait or share the result.
- **Jittered TTL:** stagger expiration times across keys.
- **Early refresh:** recompute hot items shortly before expiration.
- **Stale-while-revalidate** when contracts permit serving slightly stale data briefly.
- **Concurrency limits and backpressure** protecting the underlying data source.

Waiting mechanisms also need timeouts and error handling; if one refresh hangs, waiting callers can stall together. Never serve stale data when business rules require verifying latest state.

## 8. Reusing prepared resources: connection pools and precomputation

Not every optimization stores outputs. You can reuse **prepared resources**:

**Connection pooling:** a pool of DB/HTTP connections is reused instead of opening a fresh connection per call, amortizing setup cost. Pools have finite size; when many requests need connections simultaneously, pool wait can become a bottleneck. Oversized pools can flood the DB with concurrent queries.

**Prepared statements or plan reuse:** repeating structurally identical queries can cut parsing/planning overhead depending on DB and driver. Do not assume gains if the backend already caches plans or query shapes vary wildly.

**Precomputation/materialization:** instead of computing revenue reports from raw history on every page open, systems maintain summary tables updated per policy. The trade-off is update cost, storage, and refresh lag. If real-time exactness is required, confirm whether materialized views satisfy it.

**Reusing data structures:** e.g., building a `set` once for many lookups instead of scanning a `list` every query. Constructing a `set` takes `O(n)` average time and extra memory; average membership checks run near `O(1)`, though worst-case constant time is not guaranteed.

All these share the pattern **pay setup once, reuse many times**. They differ in unit of reuse, lifetime, and correctness invariants.

## 9. Comparing batching, caching, and better algorithms

Suppose a service needs 20 product SKUs: 5 are duplicates, leaving 15 distinct SKUs fetched from a networked database.

| Option | What it saves | Remaining costs/conditions |
| --- | --- | --- |
| Call individually 20 times | No optimization | 20 round trips and DB cost |
| Deduplicate then call individually | 5 duplicate lookups | 15 round trips |
| Batch 15 SKUs into one query | Multi-round-trip overhead | Output remapping, missing-item handling |
| Cache 15 SKUs in app | Subsequent lookups may skip DB | Cache misses, freshness, memory, invalidation |
| Better DB structure/index | Cuts query cost inside DB | Index storage and write-update cost |
| Combine approaches | Can reduce multiple cost sources | Added complexity, harder isolated measurement |

The **bottleneck** decides. If CPU result processing dominates runtime, cutting round trips helps little. If the DB chokes on tiny queries, caching and batching ease load sharply. If data mutates constantly with strict consistency needs, cross-request caching can add more risk than value.

### 9.1. Amdahl's Law perspective

Suppose a request takes 200 ms, with 150 ms in optimizable queries and 50 ms unchanged. Even speeding queries up 5x yields expected total time:

```text
T_new = 150/5 + 50 = 80 ms
Speedup_total = 200/80 = 2.5x
```

You cannot claim the request becomes 5x faster merely because one component sped up 5x. Same for batching and caching: measure the actual time eliminated from the **whole request**.

## 10. How do batching and caching affect reliability?

Performance optimizations can alter system semantics, especially around data, transactions, and retries.

### 10.1. Partial failures in a batch

Suppose you send a batch of 100 DB writes. Possible outcomes:

- The batch is one transaction: all commit or all roll back.
- Backend processes item by item: 97 succeed, 3 fail.
- Request times out after the backend processed some or all items, leaving the client uncertain.
- One constraint-violating record affects others depending on API behavior.

**Read and specify the exact backend contract.** With partial success, the API should report status per item ID; if atomicity is required, use transactions or suitable guarantees. Retrying an entire batch after a timeout can duplicate records without idempotency.

### 10.2. Caching and access control

When data belongs to users or organizations, reusing results across requests must respect authorization boundaries. Two accounts sharing a URL or resource ID may not be allowed to share cached responses.

Check:

- Do cache keys include access scope, tenant, and permissions?
- Could responses contain private or sensitive fields?
- Do HTTP cache headers permit storing in shared caches?
- When permissions change or accounts are revoked, could stale data still be served improperly?
- Do logs or metrics accidentally expose sensitive data inside keys or payloads?

A fast cache hit leaking unauthorized data is a **correctness and security failure**.

### 10.3. Batching and tail latency

A large batch can let one slow item stall the entire batch's response, or let one partial error delay many requests. Monitor **p50, p95, p99**, batch-collection wait time, and per-item failure rate—not just average batch time.

### 10.4. Cache misses under overload

Caching can dramatically cut DB queries during normal operation. Yet if caches expire en masse, restart, or go down, the DB may suddenly receive full traffic. Reliable designs measure backend capacity at degraded hit rates, bound concurrent backfill queries, and provide graceful degradation.

## 11. Measurement: optimizing real cost instead of counting calls

A measurement plan can follow these steps:

1. **Choose workload:** items/request, duplication rate, payload size, hit/miss ratio, small vs. large inputs, concurrency.
2. **Lock down contract:** output format, ordering, missing items, versions, access rights, partial failures.
3. **Measure baseline:** p50/p95/p99, throughput, CPU, RAM, query count, round trips, DB load, error rate.
4. **Change one mechanism:** e.g., only batching or only caching under matching conditions.
5. **Re-measure:** watch batch-formation wait, refresh cost, memory, and failed requests.
6. **Test correctness:** compare outputs, edge cases, consistency, and retry behavior.
7. **Adverse load testing:** cold cache, bursts, backend failures, oversized batches, concurrent data mutations.
8. **Scoped conclusion:** state experimental conditions and cases where gains shrink or reverse.

| Metric | What does it show? | Pair with |
| --- | --- | --- |
| DB calls/request | Impact of batching and dedup | DB duration, rows scanned, lock waits |
| Items/batch | Actual batching factor | Batch wait time, p95/p99 |
| Cache hit rate | Reuse effectiveness | Freshness, miss latency, memory |
| P95/p99 latency | Slow-request experience | Timeouts, error rate, workload breakdown |
| Successful throughput | Useful completed work | Rejection rate, duplicates/retries |
| RAM and cache evictions | Storage cost of reuse | GC, OOM, rebuild cost |
| DB CPU/IOPS and query plan | True backend load | Concurrency and queue wait |
| Stale/wrong data rate | Consistency risk | Business contract, invalidation |

**Benchmarks do not replace analysis:** if test traffic achieves a 99% hit rate on a handful of repeating keys while production sees millions of fresh keys, tests wildly overestimate gains. If batch tests use 10 items while production sends 50,000, RAM or payload limits may go unnoticed.

### 11.1. Measuring startup cost separately

Compare three groups on equal total work:

- 100 individual calls over a warmed connection.
- One batch of 100 items over the same connection.
- Repeat with cold connections or cold caches if applicable in production.

Separating warm/cold connections from warm/cold data prevents confusing connection-pooling gains with batching or data-caching gains. Examine variance across multiple runs rather than claiming speed from one trial.

### 11.2. Measuring “useful” work

Systems often involve retries and duplicates. Completed HTTP requests do not necessarily equal completed business tasks. Submitting the same order twice with two HTTP 200 responses may still represent only one valid order. Track work IDs, incoming requests, unique business jobs, and final state to evaluate accurately.

## 12. Decision checklist before optimizing

1. **Bottleneck:** do profiles, traces, or metrics show which cost dominates?
2. **Fixed cost:** is overhead per call, per connection, or per initialization?
3. **Batch compatibility:** can tasks be grouped while preserving contracts and required ordering?
4. **Size limits:** are max items, bytes, wait time, deadlines, and concurrency bounded?
5. **Side effects:** does batching alter transactions, rollbacks, retries, or idempotency?
6. **Reuse conditions:** which inputs, permissions, time bounds, and versions affect outputs?
7. **Freshness:** are TTL, invalidation, and acceptable staleness defined?
8. **Memory:** are cache size, batch buffers, and pooled connections bounded?
9. **Failure behavior:** are stampedes, slow backends, and partial item errors handled?
10. **Measurement:** are comparisons run on identical workloads covering p95/p99, throughput, errors, and resources?
11. **Regression:** do tests guard output equivalence, staleness, access control, and intentional behavior?
12. **Rollout:** are post-enablement monitoring and rollback mechanisms in place?

## 13. Practice exercises

### Exercise A — Amortizing fixed costs

A service processes 120 records. Each call incurs 6 ms setup, and each record takes 0.1 ms processing. Assume sequential execution and one batch has zero extra assembly overhead.

1. Calculate total time for 120 individual calls.
2. Calculate time for one batch of 120 records.
3. Calculate the model speedup.
4. Name at least three reasons real-world measurements might differ.

*Reference answer:* individual `120 × 6.1 = 732 ms`; one batch `6 + 120 × 0.1 = 18 ms`; model speedup `732/18 ≈ 40.7x`. Real results depend on concurrency, payloads, batching overhead, and backend behavior.

### Exercise B — Break-even point

Each call has a 4 ms fixed cost. Forming a batch adds 10 ms coordination overhead; variable per-item cost is identical. Find the minimum item count where batching saves time in the sequential model.

*Reference answer:* `(n - 1) × 4 > 10`, so `n >= 4`. At `n = 3`, saving 8 ms does not cover the 10 ms coordination cost.

### Exercise C — Preserving contract when deduplicating and batching

Given `["A", "B", "A", "missing", "C"]`, write the expected output if `A`, `B`, `C` exist and `missing` does not. Explain why returning a dictionary directly instead of a list fails if callers need results in original positional order. Add tests for batches larger than `batch_size` and empty batches.

### Exercise D — Designing cache keys

Product price depends on product ID, currency, customer tier, and price-list version. Propose a cache key, refresh rule, and test ensuring two customer tiers never get mixed prices. Explain why product ID alone is insufficient.

### Exercise E — Choosing max wait and max size

A service receives 2 jobs/second on average, and each job needs a response within 500 ms of arrival. Why does waiting strictly for 100 jobs cause trouble? Propose size limits, wait-time limits, and deadline checks. Explain why bounding `max_wait` alone does not guarantee total response time stays under 500 ms.

### Exercise F — Cache stampede

A report key is accessed by 2,000 users nearly simultaneously right as its TTL expires. Describe how DB query volume can surge if every miss queries the DB directly, and propose single-flight, jitter, or early refresh. Add a DB failure condition to evaluate recovery behavior.

### Exercise G — Choosing optimizations from measurements

An API takes 300 ms total: 20 ms compute, 230 ms DB queries, 50 ms serialization and transfer. The team considers making compute 4x faster, or cutting DB time from 230 to 70 ms by batching queries. Assuming other parts stay fixed, compute new totals for each option and explain which to benchmark first.

*Reference answer:* CPU optimization yields `20/4 + 230 + 50 = 285 ms`; DB reduction yields `20 + 70 + 50 = 140 ms`. Numbers are model predictions; verify correctness and measure in practice.

**Self-assessment criteria:** Can distinguish per-call overhead from variable cost; compute batching gains under clear assumptions; recognize when reuse is valid; articulate risks of stale data, memory, ordering, and partial failures; and measure impact on end-to-end latency.

## 14. Key takeaways

**Fixed costs** can make small, algorithmically simple tasks expensive when split into too many separate calls. **Batching** amortizes overhead across items; **deduplication and caching** avoid repeating equivalent work; **pooling and precomputation** reuse prepared resources or results.

These techniques pay off only when aligned with business contracts and workloads. Oversized batches raise wait latency and memory; caches can serve stale or unauthorized data; retrying a failed batch can cause duplicate side effects. Start from measurement evidence, verify correctness, and re-measure the full processing path. That is how knowledge of algorithms, data, networking, and databases turns into reliable performance gains.
