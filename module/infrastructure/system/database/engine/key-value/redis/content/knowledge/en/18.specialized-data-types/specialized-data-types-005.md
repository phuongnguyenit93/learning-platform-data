# Bloom Filter: Membership Testing and False Positive Probability

When a system has millions of product SKUs, user IDs, email addresses, or cache keys, the application frequently has to answer the question: **"Has this value appeared before?"**. A Redis Set can store each member and check relatively quickly with `SISMEMBER`, but memory cost grows with element count and value size. A **Bloom filter** makes a different trade-off: it stores hashed traces of elements to save memory while accepting a small probability of **false positives**.

This lesson belongs to the **Specialized Data Types** chapter of the Redis module, following String, Hash, Set, Sorted Set, Streams, and operational mechanics. The focus is on understanding probabilistic membership checks, selecting error rates and capacity, and using Redis Bloom filters **safely alongside an authoritative database or cache**. Examples focus on Redis CLI, sizing formulas, Java application architecture, and repeatable tests.

> **Most important rule:** A result of `BF.EXISTS = 0` means the element **has definitely not been added to the current Bloom filter** under normal operating assumptions; `BF.EXISTS = 1` only means the element **might have been added**. Never conclude "the account definitely exists" from a positive result, or "the account definitely does not exist in the database" if the filter is missing, stale, or not fully populated.

## 1. Learning Objectives

After this lesson, you can:

- Explain the **bit array** and **multiple hash functions** structure of a Bloom filter.
- Distinguish **true positive**, **true negative**, **false positive**, and application-level **false negative** caused by improper system integration.
- Use `BF.RESERVE`, `BF.ADD`, `BF.EXISTS`, `BF.MADD`, `BF.MEXISTS`, `BF.INSERT`, and `BF.INFO`.
- Set target `error_rate` and `capacity`, and estimate memory and number of hash functions.
- Understand scaling, `EXPANSION`, `NONSCALING`, behavior when a filter fills up, and why production should not rely on default parameters.
- Design a flow that checks the Bloom filter first and queries the **authoritative data source** on potential false positives.
- Analyze filter synchronization, restarts, TTL, concurrency, retries, ID canonicalization mismatches, and access control.
- Write tests and monitor check counts, positive rates, false-verification rates, and memory costs.

## 2. What Problem Does a Bloom Filter Solve?

Suppose an API must check whether an ID is present in a database. Reading the database on **every request** consumes network, CPU, and I/O, especially when most queried IDs do not exist.

You can place a Bloom filter in front:

```mermaid
flowchart TD
    A["App receives ID to look up"] --> B["BF.EXISTS filter ID"]
    B --> C{"Result?"}
    C -->|"0: definitely not added to valid filter"| D["Skip DB query if filter sync is guaranteed"]
    C -->|"1: might have been added"| E["Query database / source of truth"]
    E --> F{"Record in DB?"}
    F -->|"Yes"| G["Record exists"]
    F -->|"No"| H["False positive or deleted data"]
```

**The main benefit** is saving expensive lookups for elements *definitely absent from the filter*. A Bloom filter is not an unconditional substitute for a database, nor does it create a *unique constraint* under concurrent writes.

Common use cases:

| Problem | How Bloom filter is used | Authoritative source still needed |
| --- | --- | --- |
| Cache penetration: many queries for non-existent keys | Skip cache/DB lookup when a valid filter gives a definite negative | Database or canonical record store |
| Product/ID ever loaded into cache | Prefilter before expensive access | Cache/DB |
| Email or username possibly registered | Prefilter; positive results must be verified | Database with unique constraint |
| Event ID **possibly** seen before | Duplicate hint before exact check | Event log, event ID table, or idempotency store |
| Filtering suspicious codes/behaviors for inspection | Improves candidate screening | Verification engine, never auto-convicting |

**Never use a Bloom filter alone** to approve payments, decide access permissions, lock accounts, reject registrations, or confirm an event was already processed. Such decisions normally cannot tolerate a non-existent element being treated as existing.

## 3. Bit Array and Multiple Hash Functions Model

A basic Bloom filter consists of:

1. An array of `m` bits, all initially `0`.
2. `k` hash functions or a way to derive `k` bit positions from one element.
3. **Add** operation: compute the element's positions and set all those bits to `1`.
4. **Check** operation: recompute the positions; if at least one bit is `0`, the element was definitely never added to the intact filter. If **all bits are `1`**, the element might have been added.

Simple illustrative example with a 12-bit array and three positions per element:

```text
Bit index:       0  1  2  3  4  5  6  7  8  9 10 11
Initial:         0  0  0  0  0  0  0  0  0  0  0  0

Add A:
  h(A) = {1, 5, 9}
After A:         0  1  0  0  0  1  0  0  0  1  0  0

Add B:
  h(B) = {2, 5, 10}
After A, B:      0  1  1  0  0  1  0  0  0  1  1  0

Check C:
  h(C) = {1, 2, 9}
  All three bits are 1 => "may exist" even though C was never added.

Check D:
  h(D) = {3, 5, 9}
  Bit 3 = 0 => "D was definitely never added".
```

The positions in this example are chosen to illustrate the concept, **not** Redis's actual hash outputs. The bit array stores the combined trace of many elements; once collisions occur, you cannot reliably invert the bits to list "which exact elements were added."

### 3.1. Why Can False Positives Occur?

A new element can have hash positions that overlap with bits **already turned on by several other elements**. The filter sees all `1` bits and returns "may exist," even though that element does not exist in the data source.

### 3.2. Why Are There Structurally No False Negatives?

When an element is successfully added, all of its corresponding bits are set to `1`. Other additions can only turn more bits on, never turn set bits off. Therefore, given **the same intact filter, the same hashing, and the same element encoding**, re-checking a successfully added element will never encounter a `0` bit at its positions.

Important caveat: this guarantee **applies only to the filter itself**. An application can still produce false negatives **relative to the database** if it forgets to update the filter, the filter expires/is lost, backfill is incomplete, canonicalization differs, or it reads from a lagging replica. Separate the mathematical property of the structure from system consistency.

## 4. Four Membership Check Outcomes

Assume the true member set in the database is the reference standard:

| Reality in source | Bloom filter returns | Outcome type | Meaning |
| --- | --- | --- | --- |
| Present | `1` | True positive | May exist; verify source if certainty is needed |
| Absent | `0` | True negative | Skip source lookup **if filter properly covers data** |
| Absent | `1` | **False positive** | Filter says may exist, but database confirms absent |
| Present | `0` | **Application-level false negative** | Sign of unsynced/lost filter or serialization bug; not Bloom filter design error |

This is a **comparison table against the database**. In an ideal model where the filter contains every real element and never loses bits, the last row does not occur.

### 4.1. A False Positive Does Not Mean Redis Added a Member to a Set

A `BF.EXISTS = 1` result does not insert a row into the database, nor does it mean Redis retains the literal member value. It is merely a probabilistic answer based on bits. You cannot use `BF.MEXISTS` to enumerate added IDs because a Bloom filter does not store a traversable list.

### 4.2. Does a False Positive Persist Forever?

In a fixed insert-only Bloom filter, set bits never clear themselves. If an unadded value happens to hit all `1` bits and produce a false positive, re-checking that same value against the unchanged filter **will still return positive**. Repeated checks of the same ID **do not produce independent probability trials**.

Never think "1% error rate means calling `BF.EXISTS` 100 times will reveal the truth." When certainty is needed, check the exact data source.

## 5. Prerequisites for Using BF.* on Redis

The commands `BF.RESERVE`, `BF.ADD`, and `BF.EXISTS` belong to the **Redis Bloom** probabilistic data types family:

- In **Redis 8 Open Source**, probabilistic data types are available as built-in capabilities depending on distribution and configuration.
- In earlier Redis 7.x or Redis Stack releases, this capability typically comes from the **RedisBloom module**.
- Redis Cloud and managed Redis providers vary in support levels; verify your actual deployment environment.

Do not assume any minimal Redis server understands `BF.*` syntax. Verify in your test environment:

```redis
PING
COMMAND INFO BF.RESERVE
COMMAND INFO BF.EXISTS
```

If you receive `unknown command`, check version, whether Bloom is enabled/installed, and ACL permissions. On module-based deployments you can check `MODULE LIST`, though an empty module list on Redis with built-in features is not conclusive proof that the feature is unavailable.

Examples in this lesson use the prefix `demo:bf:` to avoid colliding with real data. **Never run `DEL` on production keys** without authorization.

## 6. BF.RESERVE: Choosing Error Rate and Capacity

Define a new filter:

```redis
BF.RESERVE key error_rate capacity [EXPANSION expansion] [NONSCALING]
```

Where:

| Parameter | Meaning | Example |
| --- | --- | --- |
| `key` | Redis key representing the filter | `demo:bf:users` |
| `error_rate` | Target false positive rate, probability in (0,1) | `0.01` = 1%, `0.001` = 0.1% |
| `capacity` | Expected number of items before scaling is needed | `10000` |
| `EXPANSION` | Growth multiplier for new sub-filters when auto-scaling | `2` |
| `NONSCALING` | Fixed capacity; do not create new sub-filters | Use when enforcing a hard ceiling |

Example:

```redis
BF.RESERVE demo:bf:users 0.01 10000
```

If the key does not exist and parameters are valid, Redis returns `OK`. This creates a filter sized for 10,000 items with a 1% false-positive target.

### 6.1. `error_rate` Is a Probability, Not a Whole Percentage

```text
error_rate = 0.01    → 1%
error_rate = 0.001   → 0.1%
error_rate = 0.0001  → 0.01%
```

Never pass `1` to represent 1%. The error rate parameter must be **greater than 0 and less than 1**, and the server may enforce bounds or rounding rules on edge values.

### 6.2. Capacity Is Expected Element Count, Not Bytes

`capacity 10000` means the filter is designed for roughly **10,000 insertions recognized as new** before needing to expand; it does not mean 10,000 bytes, 10,000 bits, or 10,000 Redis keys.

If capacity is undersized, Redis may append multiple sub-filters (in scaling mode), requiring lookups to inspect multiple layers. If oversized, you waste memory on unused capacity.

### 6.3. BF.RESERVE Is Not an Idempotent Initialization Command

If the filter already exists:

```redis
BF.RESERVE demo:bf:users 0.01 10000
```

it returns an error because the key already exists; it **does not resize or change error rate**. Never handle "key already exists" by calling `DEL` on a live filter and recreating it empty: the gap between losing the filter and reloading it can cause the application to miss real records.

Initialization should use a controlled migration/bootstrap process, or build a versioned new filter and switch reads only after full loading.

## 7. BF.ADD and BF.EXISTS: Basic Operations

### 7.1. Adding an Element

After `BF.RESERVE` on an empty filter:

```redis
BF.ADD demo:bf:users "user:101"
BF.ADD demo:bf:users "user:102"
BF.ADD demo:bf:users "user:101"
```

For the first two new elements:

```text
BF.ADD user:101  → 1
BF.ADD user:102  → 1
BF.ADD user:101  → 0
```

Meaning:

- `1`: Redis recorded the element as newly added.
- `0`: the element **may have been added earlier**, or its bits were already set by other elements.

**Never use `BF.ADD = 0` as exact proof that a user already exists.** Because Bloom filters have false positives, an element never previously added can also cause Redis to return `0`.

### 7.2. Checking an Element

```redis
BF.EXISTS demo:bf:users "user:101"
BF.EXISTS demo:bf:users "user:999"
```

If the filter operates normally, `user:101` was added so the first query returns `1`. For unadded `user:999`, the result is **usually** `0` but **can be `1`** due to a false positive. That is the inherent trade-off of a Bloom filter.

| `BF.EXISTS` | Correct interpretation |
| --- | --- |
| `0` | Not added to the current filter (given valid data and filter state) |
| `1` | Might have been added; **does not confirm database presence** |

### 7.3. BF.ADD Can Auto-Create a Filter with Default Parameters

If the key does not exist, `BF.ADD` can auto-create a Bloom filter using server defaults (typically target false positive `0.01` and initial capacity `100`, though configurable).

Thus:

```redis
BF.ADD demo:bf:implicit "user:101"
```

can run without calling `BF.RESERVE`. In production, this **does not mean** defaults suit your workload. Explicitly declare `BF.RESERVE` or `BF.INSERT` with initial parameters rather than accidentally creating a tiny filter that constantly scales.

### 7.4. BF.EXISTS Differs from Redis EXISTS

```redis
EXISTS demo:bf:users
BF.EXISTS demo:bf:users "user:101"
```

`EXISTS key` checks only whether **the Redis key holding the filter** exists. `BF.EXISTS key item` tests **probabilistic membership** inside the filter. They answer two different questions; the filter key existing does not guarantee it has loaded all elements from the database.

## 8. BF.MADD and BF.MEXISTS: Batch Operations

When adding or checking multiple IDs, reduce round trips with multi-item commands:

```redis
BF.MADD demo:bf:users "user:103" "user:104" "user:103"
BF.MEXISTS demo:bf:users "user:101" "user:103" "user:999"
```

The response is an **array with one element per item**, preserving input order.

Example on a filter initially containing `user:101`, `user:102`:

```text
BF.MADD user:103 user:104 user:103
→ [1, 1, 0]      # example without collisions on new items

BF.MEXISTS user:101 user:103 user:999
→ [1, 1, 0]      # user:999 could return 1 due to false positive
```

`BF.MADD` does not deduplicate repeated items inside the argument list; each position gets its own return value. `BF.MEXISTS` likewise does not certify exact membership.

If a non-scaling filter is full, add operations may return errors; depending on command/client, errors may appear per item or at the call level. Never assume every element is a valid integer/boolean while ignoring errors.

## 9. BF.INSERT: Create If Needed and Insert Multiple Items

`BF.INSERT` combines **configuring the filter if absent** with multi-item insertion:

```redis
BF.INSERT key [CAPACITY capacity] [ERROR error_rate] [EXPANSION expansion] [NOCREATE] [NONSCALING] ITEMS item [item ...]
```

Example:

```redis
BF.INSERT demo:bf:products CAPACITY 50000 ERROR 0.001 EXPANSION 2 ITEMS "sku-001" "sku-002" "sku-003"
```

If the key does not exist, Redis creates a filter with capacity 50,000, target error rate 0.1%, and expansion factor 2, then adds the items.

`NOCREATE` means **do not auto-create the filter** if the key does not exist:

```redis
BF.INSERT demo:bf:products NOCREATE ITEMS "sku-004"
```

This is useful when you want the application to fail loudly instead of silently creating a fresh empty filter after a restart or key loss. If the key already exists, creation-related parameters generally **do not reconfigure the existing filter**; schema/capacity changes need a separate plan.

## 10. False Positive Probability: Formula and Intuition

Notation:

- `m`: number of bits in the array.
- `n`: number of inserted elements (approximately, assuming hash model).
- `k`: number of hash positions used per element.
- `p`: false-positive probability for querying an **unadded** element under the probabilistic model.

After roughly `n` insertions, the probability that any given bit is still 0 is approximately:

\[
\Pr(\text{bit}=0)\approx e^{-kn/m}
\]

The probability that a bit has been set is approximately `1-e^{-kn/m}`. When an unadded value is checked at `k` positions, the probability that all positions are already set is:

\[
\boxed{p \approx \left(1-e^{-kn/m}\right)^k}
\]

This is an approximation assuming well-distributed hash positions; actual results depend on parameters, item count, implementation, and how values are inserted.

### 10.1. For Fixed Memory, Adding Too Many Elements Increases Error

If `m` and `k` stay fixed in a traditional Bloom filter, as `n` grows:

- More bits become `1`.
- An absent element is more likely to hit all `1` bits.
- False positive probability `p` rises.

If nearly every bit becomes `1`, the Bloom filter almost always returns positive and stops eliminating database queries.

### 10.2. Choosing Optimal k

Given `m` and `n`, the near-optimal number of hash positions is:

\[
k_{\mathrm{opt}}\approx\frac{m}{n}\ln 2
\]

More hash functions are not always better: if `k` is too large, each insert sets too many bits and saturates the filter quickly. If `k` is too small, allocated bits are underutilized.

### 10.3. Choosing Bit Count for a Target `error_rate`

With near-optimal hash count:

\[
\boxed{m\approx-\frac{n\ln p}{(\ln 2)^2}}
\]

And bits per element:

\[
\frac{m}{n}\approx-\frac{\ln p}{(\ln 2)^2}
\]

Theoretical targets:

| Target p | Bits/element (approx.) | Optimal hashes (approx.) |
| --- | ---: | ---: |
| `0.01` = 1% | 9.585 | 7 |
| `0.001` = 0.1% | 14.378 | 10 |
| `0.0001` = 0.01% | 19.170 | 14 |

This is ideal bit-array capacity, **excluding** metadata, sub-filter structures, allocator overhead, Redis key overhead, replication, or application-side overhead.

## 11. Sizing Example: One Million IDs

Suppose we need to prefilter `n = 1,000,000` IDs with target `p = 0.01` (1%).

Using the formula:

\[
m\approx 1{,}000{,}000\times 9.585
\approx 9{,}585{,}000\ \text{bits}
\]

Convert:

\[
\frac{9{,}585{,}000}{8}\approx1{,}198{,}125\ \text{bytes}
\approx1.14\ \text{MiB}
\]

Roughly **1.14 MiB** is only the theoretical bit array; Redis consumes extra metadata and memory in practice. Dropping the false positive target from 1% to 0.1% increases bit demand from ~9.585 to ~14.378 bits/element, which is roughly 50% more.

| ID count | Target `error_rate` | Approx. theoretical bit capacity |
| ---: | ---: | ---: |
| 10,000 | 1% | ~11.7 KiB |
| 10,000 | 0.1% | ~17.6 KiB |
| 100,000 | 1% | ~117 KiB |
| 1,000,000 | 1% | ~1.14 MiB |
| 1,000,000 | 0.1% | ~1.71 MiB |

**Do not rely on this table to claim Redis will use that exact byte count.** Use `BF.INFO` and memory monitoring tools to inspect your actual Redis build, sub-filter count, and real load.

### 11.1. Why Does 1% Not Mean "1% of `1` Answers Are Wrong"?

`error_rate 0.01` targets the probability that **an item outside the set still returns positive**, not the conditional probability "given `1`, 99% are real members."

Suppose there are 10,000 **distinct** queries, of which:

- 100 queries check elements actually added.
- 9,900 queries check elements never added.
- False positive target is ~1% on the absent group.

Then we expect roughly:

```text
True positives  ≈ 100
False positives ≈ 99  (1% of 9,900)
Total positives ≈ 199

Share of false positives among positive answers
≈ 99 / 199 ≈ 49.7%
```

This is a **statistical estimate example**, not a guaranteed count for a specific test run. It illustrates that when the base rate of truly present items is low, many positive results can be false even when `error_rate` seems small.

### 11.2. Choosing `error_rate` Based on System Cost

A lower false-positive target:

- Requires more bits and more memory.
- Typically increases hash count and per-operation CPU cost.
- Reduces trips to verify the data source caused by false positives.

If database verification is very expensive, lowering `p` may pay off. If the database is relatively cheap or the filter is a secondary optimization, 1% may be reasonable. Measure **QPS, true/false ID ratio, DB lookup cost, memory, and latency** rather than picking a tiny number by intuition.

## 12. Scaling, EXPANSION, and NONSCALING

Redis Bloom supports **scalable Bloom filters**: when the current filter reaches capacity, Redis can allocate a new **sub-filter**. Lookups must check relevant sub-filters because an older item might reside in an earlier sub-filter.

```mermaid
flowchart LR
    A["Bloom filter key"] --> B["Sub-filter 1: capacity 1000"]
    A --> C["Sub-filter 2: capacity 2000"]
    A --> D["Sub-filter 3: capacity 4000"]
    E["BF.EXISTS item"] --> A
    A --> F["Check necessary layers"]
```

The diagram illustrates `EXPANSION 2`; it does not represent the exact internal bit layout of the engine.

### 12.1. Default Auto-Scaling

```redis
BF.RESERVE demo:bf:scaling 0.01 1000 EXPANSION 2
```

This creates a filter with initial capacity 1,000 items; when scaling is needed, each new sub-filter has 2× the capacity of the previous layer. Default `EXPANSION` is typically `2`, though production should specify it explicitly once sizing is chosen.

More sub-filters cause:

- Extra metadata and memory.
- Higher membership check work because multiple layers are inspected.
- Less predictable latency if item volume is continually underestimated.

**Prefer reserving capacity close to the expected ID count** when a reasonably reliable estimate exists.

### 12.2. NONSCALING: Do Not Expand

```redis
BF.RESERVE demo:bf:fixed 0.01 1000 NONSCALING
```

The filter does not create new sub-filters when full. Once the limit is reached, adding new items can return a **filter full** error; you cannot assume every `BF.ADD` always succeeds.

This mode fits workloads with bounded counts, known ceilings, and clear handling when full. Never use `NONSCALING` and **ignore add errors**, as the application could then return negative for a real stored ID that failed to enter the filter.

### 12.3. Can Capacity or `error_rate` Be Changed After Creation?

`BF.RESERVE` does not modify an existing filter. When policies change significantly, you can:

1. Create a new versioned filter with the new parameters.
2. Reload IDs from the authoritative data source.
3. Keep new writes synchronized during backfill, or temporarily disable negative shortcutting.
4. Verify completion and switch the read key/config to the new version.
5. Delete the old filter only after confirming no client still depends on it.

Creating a new filter **does not copy** elements from the old filter, because a Bloom filter does not store an enumerable member list.

## 13. BF.INFO and BF.CARD: Inspecting the Filter

### 13.1. Configuration Information

```redis
BF.INFO demo:bf:users
```

This command can return fields such as:

| Field | Interpretation |
| --- | --- |
| `Capacity` | Configured/recorded capacity across the filter and sub-filters |
| `Size` | Memory in bytes reported as used by the filter structure |
| `Number of filters` | Current sub-filter count |
| `Number of items inserted` | Insertions recognized by Redis as new items |
| `Expansion rate` | Expansion factor |

To view an individual property:

```redis
BF.INFO demo:bf:users CAPACITY
BF.INFO demo:bf:users SIZE
BF.INFO demo:bf:users FILTERS
BF.INFO demo:bf:users ITEMS
BF.INFO demo:bf:users EXPANSION
```

### 13.2. Inserted Item Count Is Not Exact Source Cardinality

`BF.INFO ... ITEMS` and `BF.CARD` rely on how many items the filter **recognized as new upon insertion**. Due to false positives, a genuinely unadded ID may be misidentified as "already present" and fail to increment the count.

Therefore:

- Do not use `BF.CARD` to report exact unique user counts.
- Do not infer `Number of items inserted == row count` of the database.
- Do not rely on `BF.INFO ... ITEMS` alone to catch every synchronization gap.

`BF.CARD` was added in RedisBloom 2.4.4; older builds may not support it. When exact counts are required, the primary data source or a properly maintained Redis Set is more appropriate.

## 14. Never Use a Bloom Filter as a Full Set

| Criterion | Redis Set | Bloom filter |
| --- | --- | --- |
| Stores items for listing | Yes | **No** |
| Membership check | Exact `SISMEMBER` for intact Set | `BF.EXISTS` has false positives |
| Negative result | Exact for Set at read time | Exact for **current filter** if operating properly |
| Delete one item | `SREM` | Standard Bloom filter **has no per-item delete** |
| Exact member count | `SCARD` | No exact cardinality from filter |
| Memory at very high ID counts | Stores members plus overhead | Primarily bit array and metadata |
| Best suited for | Exact sets, unions/intersections | Prefiltering before expensive operations |

**There is no `BF.DEL item` command** in a basic Redis Bloom filter. If individual deletions are required, consider **Cuckoo filter** (`CF.DEL`) or another Set/index design, understanding the specific probabilistic traits and risks of that choice.

### 14.1. What Happens When an Item Is Deleted in the Database?

Suppose `user:101` was added to both the filter and the database, and later the database deletes that user:

- Redis Bloom will still return `BF.EXISTS user:101 = 1` because those bits were never cleared.
- This remains consistent with "previously added," yet **no longer confirms the user exists in the database**.
- The positive path must check the source, or the filter must be rebuilt periodically/by version.

If the use case is "ever seen this ID," keeping old traces may be right. If the use case is "currently active ID," the lack of deletion must be handled architecturally from the start.

## 15. Cache Penetration Scenario: Designing the Read Path

An e-commerce system has:

- Product database: **source of truth**.
- Redis cache for product details.
- Bloom filter containing IDs of products whose read path should be optimized.

Read path:

```mermaid
flowchart TD
    A["GET /products/{id}"] --> B{"Is Bloom filter ready and synced?"}
    B -->|"Unsure"| F["Read cache / DB via standard path"]
    B -->|"Yes"| C["BF.EXISTS products:bf id"]
    C -->|"0"| D["Not in loaded ID set: may skip DB per sync contract"]
    C -->|"1"| F
    F --> G{"Cache hit?"}
    G -->|"Yes"| H["Return product"]
    G -->|"No"| I["Query database"]
    I --> J["Return true result, present or absent"]
```

This flow is valid only when **no real ID is missing from the filter** at the moment the application trusts negative results. In continuously written systems lacking that guarantee, fall back to DB instead of returning false 404s.

### 15.1. How Should Synchronization Work?

Common approaches:

1. **Initialize from a consistent snapshot:** load all existing IDs before enabling the filter on the read path.
2. **Controlled dual-write:** update source and filter; handle cases where one step succeeds and the other fails.
3. **Outbox/CDC:** stream committed source changes to update the filter; account for lag and trust negatives only when zero missed changes are guaranteed within scope.
4. **Versioned filter build:** backfill while capturing new writes during transition, switching only once zero gaps are verified.

A Redis Bloom filter does not participate in an SQL database transaction merely because both systems are called by the same Java service.

### 15.2. Risk of Committing Database First Then Calling `BF.ADD`

```text
T0: DB does not have product:999
T1: DB INSERT product:999 succeeds
T2: Client reads BF.EXISTS product:999 -> 0
T3: API assumes product:999 does not exist and skips DB
T4: BF.ADD product:999 finally runs
```

At T2, the Bloom filter is not "wrong" about its contents, yet **the application is wrong** if it treats a negative as proof the ID is absent in the DB. Without synchronization guarantees, use fallback or a safe state-transition protocol.

### 15.3. Writing to the Filter Before Database Commit?

Calling `BF.ADD` before committing to the database narrows certain application-level false-negative windows, but if the database later rolls back, the filter can return positive for an ID that never persisted. That usually only triggers extra source lookups if the positive path always verifies.

However, this alone **still does not guarantee every DB ID is loaded** across network faults, restarts, request races, or failovers; a complete sync/reconciliation protocol is still needed.

## 16. Java: Using Bloom Filter as an Optimization Gate, Not Source of Truth

The Java snippet below uses small interfaces to remain independent of specific Jedis/Lettuce/Spring Data Redis signatures. A real adapter must map `BF.EXISTS` to the API supported by your library and Redis server.

```java
import java.util.Optional;
import java.util.Objects;

public final class ProductLookupService {

    public interface BloomGateway {
        // true: BF.EXISTS = 1; false: BF.EXISTS = 0.
        // Throws exception on Redis timeout/unavailable.
        boolean mightContain(String filterKey, String id);
    }

    public interface ProductRepository {
        Optional<Product> findById(String id);
    }

    public record Product(String id, String title) {}

    private final BloomGateway bloom;
    private final ProductRepository products;
    private final String filterKey = "products:bf:v3";

    public ProductLookupService(BloomGateway bloom,
                                ProductRepository products) {
        this.bloom = Objects.requireNonNull(bloom);
        this.products = Objects.requireNonNull(products);
    }

    // Caller passes true only when the filter is fully backfilled,
    // no keys are lost, and the new-write sync protocol is guaranteed.
    public Optional<Product> lookup(String id, boolean filterTrusted) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id is required");
        }

        if (!filterTrusted) {
            return products.findById(id);
        }

        try {
            boolean maybePresent = bloom.mightContain(filterKey, id);
            if (!maybePresent) {
                // Skip DB only when filter completeness is guaranteed.
                return Optional.empty();
            }
        } catch (RuntimeException redisFailure) {
            // Filter is only an optimization: on failure, query exact source.
            return products.findById(id);
        }

        // Positive only means "might exist".
        return products.findById(id);
    }
}
```

**This illustrates query decision logic**, not the protocol confirming filter sync. The `filterTrusted` flag should never be supplied arbitrarily by API callers; it must come from a system-managed, verified state.

Points to note:

- If unsure whether the filter is intact, **fall back to the database**.
- On `BF.EXISTS = 1`, still query authoritative data when an exact answer is required.
- On `BF.EXISTS = 0`, skip DB only when certain the filter covers every possible existing ID.
- Never turn Redis errors, timeouts, or missing keys into "product does not exist."
- Never use a Bloom filter to replace a product/account table unique constraint.

### 16.1. Canonicalizing IDs Before Adding and Checking

In real applications, `"USER:001"`, `"user:001"`, and `" user:001 "` are three distinct strings. A Bloom filter hashes item bytes; inserting one form and checking another causes negative results even when the app considers them the same user.

Define a **single** canonicalization rule:

```java
import java.util.Locale;

public final class UserIdCodec {
    public static String canonical(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("missing user id");
        }
        String id = raw.strip().toLowerCase(Locale.ROOT);
        if (id.isEmpty()) {
            throw new IllegalArgumentException("empty user id");
        }
        return "user:" + id;
    }
}
```

This is only an illustrative rule; **do not apply it blindly** to case-sensitive IDs, internationalized emails, Unicode, or sensitive data. For each data type, canonicalization must match across write and read paths, with versioning/migration whenever rules change.

### 16.2. Adding Data in Java

An adapter can expose:

```java
interface BloomWriter {
    // BF.ADD filterKey item
    boolean add(String filterKey, String item);
}
```

The boolean return of `add` represents "recognized by the filter as new" and **does not confirm the app inserted into the database successfully**. Never use `false` to reject a transaction assuming the ID definitely collided.

## 17. Concurrency, Retries, and Idempotency

### 17.1. BF.ADD Is a Redis Operation, Not Uniqueness Enforcement

Two clients can simultaneously check a new ID:

```text
Client A: BF.EXISTS id = 0
Client B: BF.EXISTS id = 0
Client A: INSERT row id
Client B: INSERT row id
```

The filter does not lock IDs or create a distributed transaction between Redis and the database. If an ID must be unique, **database unique constraints or exact synchronization** still decide which request wins.

### 17.2. Retrying `BF.ADD` After a Timeout

If `BF.ADD` executed on the server but the response dropped, the client may retry:

- Because the bits were already set, the retry normally returns `0`.
- The final filter state still indicates "may exist" for that item.
- Yet the caller **must not infer** from `0` that the first attempt definitely succeeded, due to possible false positives.

With a filter used solely for optimization, retries are safer than non-idempotent counter increments, though clear error handling is still required for full non-scaling filters, missing filters, and source sync.

### 17.3. Event Deduplication Requiring Strong Accuracy

Suppose a consumer wants to process each `eventId` exactly once:

```text
if BF.EXISTS seenEvents eventId == 1:
    skipEvent()
else:
    processEvent()
    BF.ADD seenEvents eventId
```

**This pattern is unsuitable for guaranteeing exactly-once processing**:

- False positives cause **unprocessed** events to be skipped.
- A consumer can crash after `processEvent()` and before `BF.ADD`, causing reprocessing.
- Two consumers can both see `0` before either writes.

Use an event ID table, unique key, transaction/outbox, or acknowledgment/idempotency workflow matching requirements. A Bloom filter may **reduce exact lookup load**, but cannot replace the guarantee.

## 18. TTL, Restarts, Replication, and Filter Loss

A Bloom filter exists as a Redis key with Redis key lifecycle:

```redis
EXPIRE demo:bf:users 3600
TTL demo:bf:users
```

When the key expires, **the entire filter vanishes**; individual items do not expire one hour after insertion. A standard Bloom filter offers no per-member deletion or expiration.

Risks:

1. **Expired/missing filter:** `BF.EXISTS` on a missing key can return `0`; never treat that as proof the database lacks the ID.
2. **Eviction:** if Redis runs an eviction policy under memory pressure, the filter may be evicted before the app notices.
3. **Restart/restore:** without persistence, or if a snapshot misses recent writes, a restored filter may no longer reflect the source set.
4. **Replica lag/failover:** a replica may not yet have a recent `BF.ADD`; relying strictly on replicas causes application-level false negatives.
5. **Filter rebuild:** loading millions of records over minutes/hours creates a window where the filter is **incomplete**.

### 18.1. Versioned Key Strategy

```text
products:bf:v3     (serving live traffic, verified)
products:bf:v4     (building from snapshot + live updates)

Read path:
  read only v3 while v4 is incomplete

Once v4 is verified:
  switch read configuration to v4
  monitor errors and retire v3 on schedule
```

This avoids any window where the app reads a new filter **not yet loaded with all IDs**. Ensure writes occurring during backfill are captured; a one-time snapshot copy without tracking deltas can leave gaps.

### 18.2. Bloom Filters Do Not Store Data for Reverse Rebuild

To create a larger-capacity filter, pull IDs from the **database or an exact source list**. There is no Bloom command to dump original members like `SMEMBERS` on a Redis Set.

Redis provides `BF.SCANDUMP` and `BF.LOADCHUNK` to save/restore the filter representation in chunks, but this does not export literal members; use them carefully while maintaining chunk-wide consistency.

## 19. Monitoring and Empirical False Positive Testing

### 19.1. Recommended Metrics

| Metric | Purpose |
| --- | --- |
| `BF.EXISTS` / `BF.MEXISTS` call count | Measure check traffic |
| Rate of `0` responses | Estimate DB queries potentially avoided |
| Rate of `1` where DB has no record | Estimate false positive rate on verified queries |
| Sub-filter count from `BF.INFO` | Detect multi-layer scaling |
| `SIZE` and `ITEMS` metrics | Track allocation and newly recognized items |
| Key existence / filter readiness state | Prevent reading unbackfilled state |
| Redis and DB latency | Prove the filter actually helps |
| Add/full/timeout errors | Detect filter falling out of sync with source |

Do not mistake the **rate of `1` responses** for the false-positive rate: it includes true positives as well. To estimate actual FPR, test against a sample **known to be absent from the set**, or verify against the primary source accounting for sampling bias.

### 19.2. Testing False Positives with Deterministic Data

Test procedure:

1. Create a test filter with `BF.RESERVE` and appropriate capacity.
2. Generate `N` unique IDs in set A; insert them in batches with `BF.MADD`.
3. Verify add commands return no errors and the filter key was not lost.
4. Spot-check IDs from A: `BF.EXISTS` must return `1`.
5. Generate a set B of IDs **guaranteed disjoint** from A.
6. Run `BF.MEXISTS` on B and count how many return `1`.
7. Estimate `false_positive_rate = false_positive_count / |B|`.

Hypothetical example:

```text
N = 100000 items loaded
B = 100000 items guaranteed not loaded
Positives on B = 923

Observed FPR = 923 / 100000 = 0.00923 = 0.923%
```

This is an **illustrative** figure, not a measurement from a live server. Never assert an exact count like 1,000 false positives out of 100,000 queries in automated tests, because outcomes are probabilistic and depend on data and hashing.

### 19.3. Key Tests to Include

- **Zero filter-level false negatives:** every successfully added item must be found in an intact filter.
- **Canonicalization consistency:** identical IDs encode identically on add and exists.
- **Missing filter state:** app does not return bogus 404s when `EXISTS filterKey = 0`.
- **Backfill incomplete:** read gate does not trust negatives to skip DB.
- **Non-scaling full:** insert errors are handled, never silently ignored.
- **Scaling:** `BF.INFO FILTERS` increases when items exceed capacity.
- **Retry/concurrency:** positive responses never enforce unique constraints.
- **TTL/restart:** recreation/recovery never causes the app to treat an empty filter as an empty database.

### 19.4. Do Not "Measure" Probability by Repeating One ID

Never do:

```text
repeat 10000 times:
    BF.EXISTS filter "the-same-missing-id"
```

and take the `1` rate as an FPR estimate. On an unchanged filter, the same ID hashes to the same bit positions and gives the same result every time. Use **many distinct, independent absent values**.

## 20. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `BF.EXISTS = 1` as real DB presence | Wrong rejections/approvals from false positives | Verify against exact source |
| Treating `BF.EXISTS = 0` on a missing key as empty DB | Application-level false negatives | Check filter readiness and fall back |
| Interpreting `0.01` as 0.01% | Off-by-100× error target | `0.01` = 1%; `0.0001` = 0.01% |
| Treating `capacity` as bytes | Wrong memory sizing | Capacity is expected item count |
| Calling default `BF.ADD` for huge filters | Many sub-filters, wasted resources | Size properly with `BF.RESERVE` |
| Treating `BF.ADD = 0` as "ID already exists" | False positive skips valid inserts | Use DB unique constraints |
| Using Bloom filter as primary membership store | Cannot list or delete members accurately | Use Redis Set/DB |
| Using filter for exactly-once event processing | Skipped events and races | Event ID + exact idempotency |
| DB insert succeeds while `BF.ADD` fails | Filter lacks source ID | Sync/reconcile; distrust negatives |
| Reading lagging replica to conclude negative | Misses recent writes | Consistency policy or fallback |
| Changing ID canonicalization between add and exists | Same entity hashes differently | Share versioned codec |
| Raising `error_rate` blindly to save RAM | Excessive unnecessary DB lookups | Tune against workload |
| Treating `BF.CARD` as exact user count | Inaccurate analytics reports | Query primary data source |
| Running `DEL` on production keys to test | Filter lost, queries impacted | Use isolated demo keys only |
| Not monitoring `BF.INFO FILTERS` | Many scaling layers, higher latency | Alert and resize via rebuild |

## 21. Practice Exercises

### Exercise 1 — Analyzing `BF.EXISTS` Results

A filter returns:

```text
BF.EXISTS userFilter user:100 -> 1
BF.EXISTS userFilter user:999 -> 0
```

**Question:** Can you conclude with certainty that `user:100` is in the database?

**Answer:** No. `1` only means it *might* have been added. `0` means `user:999` was not added to the current filter; inferring the database lacks the user requires ensuring the filter is ready and fully synchronized.

### Exercise 2 — `error_rate`

An application requires a 0.1% false-positive target and expects 500,000 IDs. Write the command to create the filter.

**Answer:**

```redis
BF.RESERVE exam:bf:users 0.001 500000
```

### Exercise 3 — Calculating Bit Capacity

Estimate the bit array needed for 100,000 IDs at a 1% target.

**Answer hint:** `100000 × 9.585 ≈ 958500 bits`, or roughly `119812.5 bytes ≈ 117 KiB`, excluding overhead.

### Exercise 4 — Reading `BF.ADD` Return Values

`BF.ADD key "A"` returns `0`. Can you be certain `"A"` was added previously?

**Answer:** No. It could be a false positive caused by bits already set by other items.

### Exercise 5 — Non-Scaling

A `NONSCALING` filter with capacity 1,000 is full. The app ignores `BF.ADD` errors yet still inserts new records into the database. What is the risk?

**Answer:** A real record never enters the filter; `BF.EXISTS` can return `0`, causing false negatives relative to the DB if the app trusts the filter. Handle errors and fall back/rebuild before trusting negatives.

### Exercise 6 — Retention and Deletion

A user is deleted from the DB. Can you call `BF.DEL userId` to remove them from a standard Bloom filter?

**Answer:** No. Standard Bloom filters do not support per-member deletion. Redesign the filter lifecycle, rebuild by version, or choose a structure supporting deletion/exact membership.

### Exercise 7 — Cache Penetration

If 90% of requests ask for non-existent IDs and the filter is fully synchronized, why is the filter helpful?

**Answer:** Most absent requests return negative, avoiding many DB queries. Some absent requests still hit false positives and query the DB; do not treat that as an exactness bug in the source.

### Exercise 8 — Deduplication

Why cannot `BF.EXISTS seenEvents event-1` be the sole condition for skipping a message?

**Answer:** False positives can skip unprocessed messages, and races/timeouts cause duplicate processing. An exact idempotency store or suitable transaction is required.

### Exercise 9 — Probability and Base Rate

Out of 10,000 queries, 100 are real items and 9,900 are absent. If the filter has a 1% FPR, roughly how many false positives are expected?

**Answer:** Around `99`, i.e., 1% of the 9,900 absent items. Not 1% of all positive results, and not an exact guaranteed count in a single run.

### Exercise 10 — Expired Key

A backfilled filter had a TTL and just expired. `BF.EXISTS` on the missing key returns `0`. Should this be treated as a valid negative result from the database?

**Answer:** No. The filter key is gone, so readiness must be revoked; the app must fall back to the DB or rebuild before trusting negatives.

### Exercise 11 — Scaling

A filter has initial capacity 1,000 and `EXPANSION 2`. Why might multiple sub-filters appear?

**Answer:** Once initial capacity fills up, Redis creates a new layer (e.g., capacity 2,000) and additional layers as needed. Lookups must check multiple layers, so many layers increase cost and should be monitored via `BF.INFO`.

### Exercise 12 — Testing FPR

You insert 10,000 distinct IDs into a filter. You then query **the same unadded ID** 10,000 times and get `1` every time. Does this mean FPR is 100%?

**Answer:** No. That single ID happens to be a persistent false positive. Estimating FPR requires testing many distinct, unadded IDs and understanding statistical variance.

## 22. Pre-Production Checklist for Bloom Filters

- [ ] Server supports Redis Bloom and the needed `BF.*` commands.
- [ ] Distinguished authoritative dataset from probabilistic structure; filter is not source of truth.
- [ ] Chose `error_rate` as a probability (e.g., `0.001` = 0.1%) and `capacity` matching expected IDs.
- [ ] Estimated bit-array size, overhead, sub-filter count, and lookup cost during scaling.
- [ ] Decided when to use `EXPANSION` vs. `NONSCALING` and how to handle full-filter errors.
- [ ] Never treat `BF.EXISTS = 1` or `BF.ADD = 0` as exact proof of ID existence.
- [ ] Trust negatives only with a **ready, intact, and fully synchronized filter** per system contract.
- [ ] Implemented DB fallback on Redis errors, missing keys, or incomplete backfill.
- [ ] Standardized identical ID/byte canonicalization across write and read paths.
- [ ] Designed initial load, source updates, retries, failover, and versioned-key rebuilds.
- [ ] Never use Bloom filters alone for unique constraints, payments, permissions, or exactly-once guarantees.
- [ ] Understood standard Bloom filters cannot enumerate or delete individual members by ID.
- [ ] Considered TTL/eviction for the **entire filter key**, with no per-item TTL.
- [ ] Monitored `BF.INFO`, empirical false positives, DB bypass rate, and latency.
- [ ] Tested missing data, key loss, scaling, non-scaling full, restarts, replica lag, and concurrency.
- [ ] If exact counting or value search is the real goal, evaluated Redis Set/DB/other structures.

**Conclusion:** A Bloom filter is a **probabilistic membership filter** that saves memory and avoids expensive queries to underlying data sources. It gives asymmetric answers: **definite negatives for items never added to an intact filter**, while positives mean only **may exist**, with false-positive probability governed by configuration and item count. In Redis, size `BF.RESERVE` by capacity and error rate, use `BF.ADD`/`BF.EXISTS` properly, and always build fallback/reconciliation paths so the filter never replaces the exactness your business requires.

## References

- [Redis — Bloom filter: principles, use cases, commands](https://redis.io/docs/latest/develop/data-types/probabilistic/bloom-filter/)
- [Redis — BF.RESERVE: error rate, capacity, scaling, and memory formula](https://redis.io/docs/latest/commands/bf.reserve/)
- [Redis — BF.ADD: insertion results and false positive possibility](https://redis.io/docs/latest/commands/bf.add/)
- [Redis — BF.EXISTS: membership check](https://redis.io/docs/latest/commands/bf.exists/)
- [Redis — BF.MADD and BF.MEXISTS: batch operations](https://redis.io/docs/latest/commands/bf.madd/)
- [Redis — BF.INSERT: create filter if needed](https://redis.io/docs/latest/commands/bf.insert/)
- [Redis — BF.INFO: capacity, memory, and filter count stats](https://redis.io/docs/latest/commands/bf.info/)
- [Redis — BF.CARD: items recognized as new, not exact cardinality](https://redis.io/docs/latest/commands/bf.card/)
- [Redis — probabilistic data types configuration](https://redis.io/docs/latest/develop/data-types/probabilistic/configuration/)
