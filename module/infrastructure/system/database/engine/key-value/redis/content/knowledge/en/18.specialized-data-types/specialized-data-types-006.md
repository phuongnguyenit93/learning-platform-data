# Cuckoo Filter: Membership Management and Deletion Capability

## 1. The Problem: Fast Membership Checks When Occasional Removal Is Needed

A Java system using Redis may have to answer millions of times a day questions such as: "Might this product SKU be in the synced catalog?", "Could this event ID have been observed already?", or "Might this IP address belong to the watchlist requiring further inspection?". Storing every element in a **Redis Set** allows **SISMEMBER** for exact answers and **SREM** for deletion, yet requires dedicating memory to every original value.

A **Cuckoo filter (CF)** is a probabilistic data structure for **testing whether an element might belong to a set**, not an exact database of elements. Unlike traditional Bloom filters, Cuckoo filters are designed to **support element deletion** by operating on stored *fingerprints*.

Example of how an application uses a CF before querying an authoritative data source:

~~~mermaid
flowchart LR
    A["Request to check product-42"] --> B["CF.EXISTS filter product-42"]
    B --> C{"CF returns?"}
    C -- "0: may skip DB if synced properly" --> D["Skip expensive lookup"]
    C -- "1: might exist" --> E["Check authoritative Redis Set/DB"]
    E --> F["Return exact result"]
~~~

Only skip the DB when you have ensured the filter does not miss data due to mistaken deletions, delayed updates, TTL, or lost state. Without that guarantee, even a `0` response must be evaluated according to business risk.

Cuckoo filters fit when the application tolerates **false positives**: a "may exist" answer even when the element was never added. They are **unsuitable as the sole source** for determining access permissions, billing, financial transactions, exact order counts, or hard user bans.

### Learning Objectives

After this lesson, you can:

1. Distinguish **membership tests** from exact queries, and understand **false positives**, **false negatives**, and deletion consequences.
2. Explain the intuition of **fingerprints**, two candidate buckets, and Cuckoo filter item relocation.
3. Properly use **CF.RESERVE**, **CF.ADD**, **CF.ADDNX**, **CF.EXISTS**, **CF.MEXISTS**, **CF.COUNT**, and **CF.DEL**.
4. Choose batch insertion with **CF.INSERT/CF.INSERTNX**, controlling capacity and operation errors.
5. Design deletion rules, synchronization with an authoritative source, TTL, retries, and safe rebuilds.
6. Use Java clients, practice with `redis-cli`, monitor memory, and choose among **Set**, **Bloom filter**, **Cuckoo filter**, and **HyperLogLog**.

## 2. Where Does Cuckoo Filter Fit in the Redis Ecosystem?

**Redis Core** provides structures such as String, Hash, Set, Sorted Set, and Streams. Commands starting with **CF.** belong to **RedisBloom / Redis probabilistic data structures**, provided by a module or a Redis distribution/service with the feature integrated. Redis Stack and some managed services offer this capability, but **not every Redis instance recognizes CF.ADD or CF.RESERVE**.

Before testing code, verify the environment supports RedisBloom/Cuckoo:

~~~bash
# Diagnostic command in a lab environment with appropriate permissions.
redis-cli -p 6379 COMMAND INFO CF.RESERVE CF.ADD CF.EXISTS CF.DEL
~~~

If the server reports **unknown command** when running `CF.RESERVE`, check the module/capabilities of your Redis server build; **upgrading `redis-cli` does not enable Cuckoo filters on the server**.

### 2.1. Four Problems Commonly Grouped as "Counting/Checking Elements"

| Business question | Suitable structure | Key properties to remember |
| --- | --- | --- |
| Does X **actually** belong to the set? | **Redis Set + SISMEMBER** or database | Exact per stored data, allows listing and exact deletion |
| **Might** X belong to the set, no deletion needed? | **Bloom filter** | Memory-efficient, but direct deletion is not a standard Bloom feature |
| **Might** X belong to the set, occasional deletion needed? | **Cuckoo filter** | Has `CF.DEL`, but identifies by fingerprint; understand collision risks |
| **Roughly how many** distinct elements exist? | **HyperLogLog** | Estimates cardinality; does not answer membership of an ID |

**CF.EXISTS** is not **SISMEMBER**, and **CF.COUNT** is not **SCARD**. A Cuckoo filter does not store IDs in a listable or name-queryable form; all its count figures must be understood within the structure's approximate model.

### 2.2. An Important Design Rule

If a CF serves as a **prefilter**, define:

- **Source of truth:** which database/Set can provide exact verification?
- **Update path:** when real data is added/deleted, in what order is the CF updated?
- **Correction mechanism:** can the CF be rebuilt if collisions, state loss, or divergence from the source occur?
- **Error tolerance:** how many extra lookups do false positives cost? Are false negatives acceptable?
- **Other write paths:** can workers, batch jobs, imports, or migrations alter real data without updating the filter?

Do not decide solely on CF consuming less RAM than Set; correctness impact usually outweighs storage size.

## 3. Algorithmic Intuition: Fingerprints, Buckets, and Relocation

### 3.1. Original Items Are Not Stored

When adding an item to a Cuckoo filter, the algorithm computes a short **fingerprint** from the item's value and identifies candidate **buckets**. The filter stores fingerprints in buckets rather than storing the full item string like a Redis Set.

~~~text
Item: "user:42"
    |
    v
Hash -> short fingerprint + two candidate buckets
    |
    +--> Bucket A: [fpA, fpB, ...]
    |
    +--> Bucket B: [fpC, ...]
~~~

When checking, the CF computes the fingerprint and candidate buckets, then searches for a matching fingerprint. Because fingerprints are shorter than original items, **different items can produce identical fingerprints**. That is the source of false positives.

### 3.2. Why Is It Named "Cuckoo"?

When both candidate buckets are full, the Cuckoo filter can **relocate (kick)** an existing fingerprint from one bucket to its alternate bucket to make room for the new fingerprint. Relocation has a maximum iteration limit to avoid infinite loops.

~~~mermaid
flowchart TD
    I["CF.ADD item X"] --> H["Compute fingerprint and buckets A/B"]
    H --> S{"Bucket has space?"}
    S -- "Yes" --> P["Place fingerprint"]
    S -- "No" --> K["Relocate another fingerprint"]
    K --> R{"Space after relocation?"}
    R -- "Yes" --> P
    R -- "No / limit exceeded" --> F["Need expansion or return full error"]
~~~

Insertion success depends on **capacity, bucket size, max relocation iterations, load factor, and expansion mechanics**. Thus, never assume a filter can grow endlessly just because Redis still has RAM.

### 3.3. False Positives and False Negatives

Clear definitions:

| Scenario | Meaning | Possible with CF? |
| --- | --- | --- |
| **True positive** | Item was added; check returns may exist | Yes |
| **True negative** | Item was not added; check returns absent | Yes |
| **False positive** | Item does not belong to set, yet check returns may exist | **Yes**, due to fingerprint collisions |
| **False negative** | Item belongs to set, yet check returns absent | With successful add and no improper delete: typically **no**; with uncontrolled delete, collisions, or sync bugs: **possible** |

Two sentences to remember:

1. **CF.EXISTS returning 1 only means "might exist"**, not proof that the exact original member was added.
2. **CF.EXISTS returning 0 is trustworthy only when the filter is complete and follows a valid update protocol.** Erroneous deletions or lost filter data can turn an existing item into a false negative.

### 3.4. The Nature of Deletion

To delete an item, a Cuckoo filter computes its fingerprint and buckets, then removes **one matching fingerprint**. It does not necessarily know which original item produced that fingerprint because multiple items can collide. When deleting an item **that was never added**, if its fingerprint matches a real stored item's fingerprint, deletion can mistakenly delete the fingerprint representing the real item.

Therefore, deletion is an advantage over traditional Bloom filters, yet **is not equivalent to exact SREM**. An application requiring zero false negatives after deletions needs strict source-of-truth control, delete authorization, add/delete history, and may need Set instead of CF.

## 4. Initializing a Filter with CF.RESERVE and Capacity

### 4.1. Syntax

~~~text
CF.RESERVE key capacity
  [BUCKETSIZE bucketSize]
  [MAXITERATIONS maxIterations]
  [EXPANSION expansion]
~~~

Parameter meanings:

| Component | Role | Notes |
| --- | --- | --- |
| **key** | Redis key for the Cuckoo filter | Namespace must not collide with String/Hash/Set keys |
| **capacity** | Initial expected capacity | Not an absolute hard ceiling in configurations with expansion |
| **BUCKETSIZE** | Fingerprints each bucket can hold | Affects performance, fill rate, and false positive traits |
| **MAXITERATIONS** | Limit on fingerprint relocation steps on insert | Too low increases full errors; too high slows inserts |
| **EXPANSION** | Expansion multiplier/strategy via sub-filters when full | Trades off memory, lookup cost, and overall false positives |

Advanced options and defaults depend on the RedisBloom version; in operations, **size based on item count, duplicate additions, delete frequency, and real measurements** rather than copying defaults across versions.

### 4.2. Creating a Lab Filter

~~~bash
# Pick a unique name in the lab environment.
redis-cli -p 6379 CF.RESERVE lab:cf:members 1000
redis-cli -p 6379 CF.INFO lab:cf:members
~~~

A successful reserve returns **OK**. **CF.INFO** inspects structural metadata, bucket/filter counts, usage, and version-specific deployment metrics. Some counts in `CF.INFO` represent fingerprints/insertions, **not** an exportable count of unique original items.

**Do not call `CF.RESERVE` repeatedly on an existing key** expecting a safe resize. If the key is already a Cuckoo filter, re-reserving typically returns an error. Never `DEL` a production filter just to "re-run reserve"; that wipes all membership state.

### 4.3. `CF.ADD` Can Auto-Create a Filter: Be Proactive or Not?

When a CF key does not exist, **CF.ADD** can create a filter using RedisBloom defaults. While convenient, this easily leads to unsuitable sizing if workload exceeds defaults.

For production systems with known capacity and expansion needs, **explicitly call `CF.RESERVE` at provisioning**, then let workers write data. To handle concurrent initialization across multiple workers, distinguish "filter already exists with right config" from other errors; never delete and recreate a key serving live traffic.

### 4.4. TTL Applies to the Entire Redis Key

Cuckoo filters do not manage independent per-fingerprint TTLs under standard `CF.*` commands. You can set an expiration on **the entire filter key**:

~~~bash
redis-cli -p 6379 EXPIRE lab:cf:members 86400
redis-cli -p 6379 TTL lab:cf:members
~~~

Once the key expires, all membership state disappears. If a client calls `CF.ADD` again, a fresh filter may be created lacking all older items. **`CF.EXISTS` returning 0 on a recreated filter does not prove an item never belonged earlier.** Design TTL, rebuild, and source-of-truth policies before relying on CF as a negative filter.

## 5. Adding Items with CF.ADD and CF.ADDNX

### 5.1. CF.ADD: Record an Observation Without Uniqueness Checking

Syntax:

~~~text
CF.ADD key item
~~~

Example:

~~~bash
redis-cli -p 6379 CF.ADD lab:cf:members user:42
redis-cli -p 6379 CF.ADD lab:cf:members user:17
redis-cli -p 6379 CF.EXISTS lab:cf:members user:42
~~~

**CF.ADD** inserts a fingerprint representing the item and returns the insert status (typically Integer **1**). If the exact same item is added again, **CF.ADD can insert another copy of the fingerprint**. It is **not like SADD** on a Redis Set, which avoids creating duplicate entries for the same value.

~~~bash
redis-cli -p 6379 CF.ADD lab:cf:members user:42
redis-cli -p 6379 CF.COUNT lab:cf:members user:42
~~~

After calling `CF.ADD user:42` twice, **CF.COUNT** can reflect multiple matching fingerprints. Yet because identification relies on fingerprints, count is **not** an exact occurrence count in an event ledger.

**When to use `CF.ADD`:** each write intentionally represents retaining one occurrence (e.g., managed alongside an external reference counter), or upstream data guarantees each item is written only once. If an event stream sends duplicates while you only want set membership, unlimited repeated `CF.ADD` wastes space and fills the filter prematurely.

### 5.2. CF.ADDNX: Add Only If the Filter Believes Absent

Syntax:

~~~text
CF.ADDNX key item
~~~

Example using a separate key to observe:

~~~bash
redis-cli -p 6379 CF.RESERVE lab:cf:unique 1000
redis-cli -p 6379 CF.ADDNX lab:cf:unique product:1001
redis-cli -p 6379 CF.ADDNX lab:cf:unique product:1001
redis-cli -p 6379 CF.COUNT lab:cf:unique product:1001
~~~

Normally, the first **CF.ADDNX** returns **1** (added), the second returns **0** (filter believes item exists), and the item's count on a small dataset is ~1. However, never treat `0` as exact proof the item was previously added: **a false positive can cause `CF.ADDNX` to skip adding a brand-new item**.

Because `CF.ADDNX` relies on approximate membership to decide, it does not behave like **SET NX** on an exact key or a database unique constraint.

### 5.3. Comparing ADD, ADDNX, and SADD

| Command | When item is genuinely present | Notable behavior | Guarantees exact uniqueness? |
| --- | --- | --- | --- |
| **CF.ADD** | Inserts another fingerprint | Can store multiple copies, increasing filter usage | **No** |
| **CF.ADDNX** | Typically skips adding | A false positive can also block a truly new item | **No** |
| **SADD** | Does not add duplicate member | Checks actual member value, returns count of new members | **Yes**, within the Set |

When an application must **prevent duplicate invoices or duplicate payments**, using `CF.ADDNX` as a unique lock is wrong: a false positive can reject a valid invoice, and the filter is not a durable, complete transaction record.

### 5.4. Handling Insertion Errors

`CF.ADD` can fail due to:

- Cuckoo module absent on server, or user lacks ACL permissions.
- Key already exists as a non-Cuckoo-filter type.
- Filter is full, and relocation/expansion cannot accommodate the item.
- Redis memory errors, read-only replica, network drop, or timeout.

**Consider an item covered by the filter only when the add command is actually accepted.** If the app continues using an incomplete CF as a negative filter to skip the database, missed items become **application-level false negatives**, even though the CF algorithm theoretically has zero false negatives under standard assumptions.

When a CF is full or cannot accept inserts, switch to **querying the exact source directly**, raise an alert, and rebuild/resize rather than silently assuming items were added.

## 6. Checking and Inspecting with CF.EXISTS, CF.MEXISTS, CF.COUNT

### 6.1. CF.EXISTS: Answering "Might Exist"

Syntax:

~~~text
CF.EXISTS key item
~~~

Example:

~~~bash
redis-cli -p 6379 CF.EXISTS lab:cf:unique product:1001
redis-cli -p 6379 CF.EXISTS lab:cf:unique product:9999
~~~

Integer responses:

| Result | Recommended interpretation |
| --- | --- |
| **1** | Item **might** belong to the filter; could be true positive or false positive |
| **0** | Matching fingerprint not found at candidate positions; absence is trustworthy only if filter suffered no erroneous deletes or missed updates |
| **Redis Error reply** | Not a membership result; inspect key, module, permissions, and server status |

An item **never added** can still return `1`; a properly deleted item may return `0` or still return `1` if a colliding fingerprint remains. Do not design business logic expecting `CF.EXISTS` to toggle strictly per exact item.

### 6.2. CF.MEXISTS: Checking Multiple Items in One Call

Syntax:

~~~text
CF.MEXISTS key item [item ...]
~~~

Example:

~~~bash
redis-cli -p 6379 CF.MEXISTS lab:cf:unique product:1001 product:9999 product:1002
~~~

Returns an array of membership flags **in the order of input items**. Each element is `0` or `1` with the same approximate semantics as `CF.EXISTS`. This cuts round trips when checking a batch of IDs, though the reply is **not** an exact list of members stored in the database.

If a batch has 100 IDs and 20 return `1`, do not conclude exactly 20 IDs are stored. Some may be false positives; some real items may be missing due to sync gaps or unsafe deletes.

### 6.3. CF.COUNT: Not an Exact Distinct Count

Syntax:

~~~text
CF.COUNT key item
~~~

Example:

~~~bash
redis-cli -p 6379 CF.COUNT lab:cf:members user:42
redis-cli -p 6379 CF.COUNT lab:cf:members user:999
~~~

**CF.COUNT** reflects how many matching fingerprints for the item can be found in the filter. It helps observe duplicate storage, yet is **not** an exact count of how often the original item appeared in the source. Fingerprint collisions affect counts, and deleting one item can change the count of another item sharing a colliding fingerprint.

Distinguish:

| Command | Return value | Question answered |
| --- | --- | --- |
| **CF.EXISTS key item** | 0/1 | Might the item currently be represented? |
| **CF.MEXISTS key item...** | Array of 0/1 | Which items in the batch might currently be represented? |
| **CF.COUNT key item** | Count by fingerprint | Roughly how many representations of the item might exist? |
| **SCARD setKey** | Exact integer | How many distinct members are in the Set? |
| **PFCOUNT hllKey** | Estimated cardinality | Roughly how many distinct IDs were added to the HLL? |

To count **active products**, query exact statistics from the data source/Set; `CF.COUNT` for one item never returns total cardinality of the whole set.

### 6.4. Cannot Enumerate Original Items

Redis Cuckoo filter **offers no equivalent to `SMEMBERS`** to retrieve original items. After storing a million fingerprints, you cannot extract the million original IDs from the filter alone for reconciliation.

If you need auditing, ID-based lookup, disaster recovery, member export, or filter recalculation, keep an **authoritative data source** outside the filter, such as a Redis Set with clear TTL/retention or a database.

## 7. Deleting with CF.DEL: Most Powerful Feature and Key Limitation

### 7.1. CF.DEL Removes One Representation

Syntax:

~~~text
CF.DEL key item
~~~

Example in a standalone filter:

~~~bash
redis-cli -p 6379 CF.RESERVE lab:cf:deletions 1000
redis-cli -p 6379 CF.ADD lab:cf:deletions user:42
redis-cli -p 6379 CF.EXISTS lab:cf:deletions user:42
redis-cli -p 6379 CF.DEL lab:cf:deletions user:42
redis-cli -p 6379 CF.EXISTS lab:cf:deletions user:42
~~~

**CF.DEL** returns **1 when a matching fingerprint is found and removed**, and **0 when none is found**. Returning `1` does not prove it deleted **the exact original ID**, as the filter does not store full IDs. If two items collide on fingerprint, a delete can indirectly affect the other item.

### 7.2. Deleting an Unadded Item Is Dangerous

Suppose the filter actually contains only `user:42`. Another item `user:999` happens to share a fingerprint and candidate bucket such that `CF.EXISTS user:999` returns `1`. If the app sees `1` and calls **`CF.DEL user:999`**, it can remove the fingerprint representing **`user:42`**. From then on, `CF.EXISTS user:42` may return `0` even though `user:42` still belongs to the real set.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant F as Cuckoo filter
    participant D as Exact database
    A->>F: CF.EXISTS user:999
    F-->>A: 1 (may be false positive)
    A->>F: CF.DEL user:999
    Note over F: May delete fingerprint of user:42
    A->>D: Check user:42
    D-->>A: user:42 still exists
    A->>F: CF.EXISTS user:42
    F-->>A: May return 0 (post-delete drift)
~~~

Therefore, **never decide to delete from CF solely because `CF.EXISTS=1`**. Before deleting, verify via the **exact data source** that the item was genuinely managed and transitioned, and use an update protocol that prevents uncontrolled double-deletes or duplicate adds.

### 7.3. `CF.DEL` Is Not `SREM`, and `COUNT` Cannot Cure Collisions

| Property | **SREM** on Redis Set | **CF.DEL** on Cuckoo filter |
| --- | --- | --- |
| Item identification | Compares actual member value | Compares fingerprint and positions |
| Deleting non-existent member | Does not delete other members | Risk of wrong deletion on false positive |
| Repeated deletion | Safe at Set level: returns 0 on subsequent calls | Can keep deleting another fingerprint on collision/duplicates |
| List remaining items | Possible via `SMEMBERS`/`SSCAN` | Cannot recover original items |
| Source for exact permissions/quotas | Usable with business rules | Should not be used |

A `CF.COUNT item` result does not prove that exact item was added N times. Due to collisions, count is too unreliable to act as an exact reference counter deciding "safe to delete N times."

### 7.4. Safer Deletion Design: Let the Exact Source Decide

Suppose a database manages exact **(tenantId, productId)** relations while the filter is only a cache/prefilter:

1. On add, insert into the database with a **unique constraint** and confirm success.
2. Only when the relation genuinely transitions from **absent → present**, the app/consumer updates the filter.
3. On delete, run a conditional database delete confirming **present → deleted**.
4. Emit **one `CF.DEL` operation** per valid state transition via an outbox or reliable sync mechanism.
5. If uncertain whether `CF.DEL` executed due to a timeout, **do not blindly retry deletion**; inspect the change/request ID log or rebuild from the exact source.
6. Periodically sample-reconcile or rebuild the filter whenever the sync protocol encounters failures.

Confirming presence in the database **reduces accidental deletion of unadded items**, but cannot eliminate fingerprint collisions completely: a `CF.DEL` for a real item can still delete a colliding fingerprint if the filter cannot tell them apart. When business rules forbid any false negatives, **rely on exact data instead of CF**.

### 7.5. Duplicates and Add/Delete Ordering

Wrong example:

~~~text
CF.ADD item-X      -- succeeds
CF.ADD item-X      -- retry, inserts another fingerprint
CF.DEL item-X      -- removes one fingerprint
CF.EXISTS item-X   -- may still return 1 due to remaining copy
~~~

If the app wants **each item at most once**, `CF.ADDNX` reduces duplicate inserts, yet risks skipping a truly new item on false positive. Choose between those two trade-offs based on domain needs; `CF.ADDNX` alone cannot deliver full unique-constraint semantics.

If tracking a **reference count**, keep an exact count store and coordinate adds/deletes consistently. An approximate filter by itself is not a reference-count ledger.

## 8. Batch Insertion with CF.INSERT and CF.INSERTNX

### 8.1. Batch Syntax

RedisBloom provides commands to add multiple items in one call:

~~~text
CF.INSERT key [CAPACITY capacity] [NOCREATE] ITEMS item [item ...]
CF.INSERTNX key [CAPACITY capacity] [NOCREATE] ITEMS item [item ...]
~~~

These are **batch insertion** commands:

- **CF.INSERT**: inserts each item allowing duplicate additions.
- **CF.INSERTNX**: attempts to insert each item only if the filter believes absent, with the same trade-offs as `CF.ADDNX`.
- **CAPACITY**: specifies initial capacity when **creating a new filter**; never resizes an existing filter.
- **NOCREATE**: avoids auto-creating the filter if the key does not exist; useful for detecting missing initialization or expired keys.
- **ITEMS**: begins the list of items to insert; batch size can exceed one.

~~~bash
redis-cli -p 6379 CF.RESERVE lab:cf:batch 200
redis-cli -p 6379 CF.INSERT lab:cf:batch ITEMS event:1 event:2 event:3
redis-cli -p 6379 CF.INSERTNX lab:cf:batch ITEMS event:2 event:4
redis-cli -p 6379 CF.MEXISTS lab:cf:batch event:1 event:2 event:3 event:4
~~~

On a small dataset, `CF.INSERT` records items 1, 2, and 3; `CF.INSERTNX` skips `event:2` and adds `event:4`. Batch commands return **one result per item**, rather than a combined distinct count. Read and process each element of the response according to your deployed RedisBloom version's docs.

### 8.2. Batch Responses Are Not `SCARD`

If `CF.INSERTNX` returns `0` for an element, it typically means the filter believes the item exists and **did not insert it**. Never use `0` to skip charging a fee or granting a new entitlement, because a false positive can cause **a genuinely new item to be skipped**.

A batch succeeding without exceptions **does not mean every entry changed state**. With unconditional inserts, fingerprint writes do not equal distinct ID count. When ingesting from an event stream, canonicalize/deduplicate upstream per business rules.

### 8.3. `NOCREATE` Helps When Key Lifecycle Must Be Controlled

Example:

~~~bash
# Filter already created by CF.RESERVE: write succeeds.
redis-cli -p 6379 CF.INSERTNX lab:cf:batch NOCREATE ITEMS event:5 event:6
~~~

If the filter was deleted or expired unexpectedly, a batch using **NOCREATE** fails explicitly instead of silently creating a brand-new empty filter that drops all historical IDs from membership checks.

For a prefilter used to **skip DB queries when `CF.EXISTS=0`**, detecting a missing filter and falling back directly to the database is far safer than auto-creating an empty filter and trusting negative results.

### 8.4. Mid-Batch Errors and Retries

A batch command may fail to insert every item upon hitting capacity limits or errors; exact per-item vs. whole-command error behavior must be verified against your RedisBloom version. Redis executes commands sequentially, yet **does not provide SQL-style transaction rollback** across runtime failures. Never assume zero fingerprints were written just because a batch errored.

When a timeout occurs after sending `CF.INSERT`:

- Some or all items may already have been inserted before the client lost the response.
- Retrying **`CF.INSERT`** can insert duplicate fingerprints, changing load and counts.
- Retrying **`CF.INSERTNX`** avoids duplicates for recognized items, yet carries false positives and still does not provide exact uniqueness.
- For systems demanding exact state, store event/operation IDs in the authoritative source and perform a **controlled rebuild** whenever CF state becomes untrustworthy.

For heavy workloads, split batches into reasonable chunk sizes to save network overhead without blocking the server; measure latency as the filter nears capacity because relocations slow down inserts.

## 9. Sizing, Expansion, False-Positive Rate, and Memory Cost

### 9.1. Capacity Is Not the Exact Current Database Row Count

Suppose you expect ~500,000 active user–product pairs per day. Reserving capacity 1,000 and adding hundreds of thousands of items forces many expansions or failures depending on configuration.

Size capacity for **peak concurrent occupancy**, not just average new IDs per hour. Adding the same item repeatedly with `CF.ADD` also consumes extra slots. With continuous additions and deletions, effective usable capacity depends on collisions, relocations, load factor, and sub-filters created.

### 9.2. Cuckoo Filter Error Rate Has No Single Fixed Number

**False positive rate** depends on fingerprint length, bucket size, load factor, and filter expansion/implementation. No universal rule like "every Cuckoo filter is under 1% error" holds across all capacities and versions.

Trade-off examples:

| False-positive level | Consequence |
| --- | --- |
| Low | Fewer wasted DB checks, may require more memory/tuning |
| High | Some queries reach DB even for absent items |
| Near full | Inserts slow down due to relocations, or fail if unable to expand |
| Many sub-filters | Higher lookup cost and cumulative false positives |
| Heavy deletes without ledger | Higher risk of membership drift and false negatives |

A target such as **FPR under 0.5% on real data** must be **measured** using unadded IDs across various load levels. Never look only at `CF.INFO` and assert empirical FPR matches a theoretical number.

### 9.3. Why Can Repeated Expansion Raise Total Error?

Expansion appends sub-filters whenever earlier layers fill up. Checking an item may inspect multiple sub-filters. If each sub-filter carries its own false-positive probability, the probability that "any sub-filter matches" rises as sub-filter count grows.

This is a basic probabilistic principle; exact capacity distribution, fingerprint sizing, and optimizations in your RedisBloom version must be verified empirically. **Never assume filter expansion is free** in RAM, CPU, latency, or FPR.

### 9.4. Measuring Real Memory

~~~bash
redis-cli -p 6379 CF.INFO lab:cf:members
redis-cli -p 6379 MEMORY USAGE lab:cf:members
redis-cli -p 6379 TYPE lab:cf:members
redis-cli -p 6379 INFO memory
~~~

**CF.INFO** reports module structural stats; **MEMORY USAGE** estimates Redis memory allocated for the key. Never calculate RAM simply as item count × ID string length: the filter does not store literal IDs like a Set. Still, Redis key overhead, module structures, allocator fragmentation, and replication/persistence buffers remain.

`TYPE` returns a module type, unlike traditional String/Set. Never run **`SET`** or **`HSET`** on a Cuckoo filter key to "attach metadata"; put metadata in a separate key if needed.

### 9.5. Phased Capacity Planning

A practical sizing workflow:

1. Estimate **simultaneously represented IDs** at p95/p99 or worst case.
2. Determine **duplicate insertion rate**, deletion rate, and TTL/rebuild policy.
3. Test capacity/`BUCKETSIZE`/`MAXITERATIONS`/`EXPANSION` combinations on a lab Redis matching production version.
4. Measure RAM, add latency, check latency, and full errors at 25%, 50%, 75%, and 90% expected load.
5. Measure empirical FPR using IDs disjoint from inserted ones.
6. Test deletion behavior when IDs collide and under retries/double-deletes.
7. Set up monitoring and filter rotation procedures before reaching unsafe load zones.

If FPR, latency, and deletion safety targets fail even as capacity increases, evaluate Redis Set or a hybrid architecture instead of infinitely tuning CF.

## 10. TTL, Source of Truth, and State Recovery

### 10.1. An Expiring CF Key Differs from Deleting Individual Items

~~~text
CF.DEL filter item-A   -> tries to remove one fingerprint of item-A
EXPIRE filter 3600     -> sets expiration for the whole filter key
DEL filter             -> deletes the entire Cuckoo filter immediately
~~~

These three operations have three distinct meanings. `EXPIRE` does not know when each item was added; items have no per-item TTL in standard `CF.*`. If "each membership expires after 15 minutes" is needed, consider:

- Partitioning filters by **time buckets**; note you cannot deduce which bucket holds an item from the filter alone without separate metadata.
- Using a Redis Set/Sorted Set with IDs and timestamps or a database to know which items expired.
- Rebuilding periodically from the source rather than issuing `CF.DEL` for each expired item when safe delete guarantees are lacking.

### 10.2. Writes and Deletes Cannot Be Atomic with External Databases via `CF.*` Alone

Suppose the database is the authoritative source:

~~~mermaid
flowchart TB
    A["Membership change in database"] --> B["Transaction/outbox writes change event"]
    B --> C["Idempotent consumer reads event"]
    C --> D["Update CF or trigger rebuild"]
    D --> E["App uses CF as helper filter"]
    E --> F["Check DB when exact answer is needed"]
~~~

If a DB commit succeeds while the consumer fails to update the CF, the CF **misses an item**. An app blindly trusting `CF.EXISTS=0` to skip the database will miss a real item. Therefore, a safer pattern uses a **filter-ready/coverage version** flag: trust negatives only when the filter was built from a consistent snapshot and all subsequent updates have applied completely.

While sync lags or a rebuild runs, route to the **exact source verification path**, even at higher query cost.

### 10.3. Distinguish Add Timeouts from Delete Timeouts

| Scenario | Risk on retry | Handling |
| --- | --- | --- |
| **CF.ADD** timeout | May add duplicate fingerprint | Verify/track operation; consider rebuild if uncertain |
| **CF.ADDNX** timeout | May already be added; retry skips, subject to false positives | Never treat as exact uniqueness proof |
| **CF.DEL** timeout | **Double-delete can corrupt membership** on fingerprint collision | Never blindly retry; rely on source of truth and recovery |
| **CF.RESERVE** timeout | Key may already exist | Check key/module/metadata; never blindly `DEL` and re-reserve |
| **CF.EXISTS** timeout | No membership answer | Fall back to DB per policy; never treat timeout as `0` |

If missing a real item is strictly unacceptable, **any filter update error** should disable trusting negative results from that filter until verified/rebuilt.

### 10.4. Rebuilding and Cutting Over to a New Filter

A sound workflow when source data is intact:

1. Choose a **new versioned key name**, e.g., **catalog:cf:v2**.
2. Reserve appropriate capacity and load from an exact source snapshot—never from the old CF because IDs cannot be dumped.
3. Apply changes occurring during backfill via changelog/outbox or a planned write-pause window.
4. Measure stats and sample-check against Set/database to certify coverage up to a watermark.
5. Switch the application to the new CF only via a **cutover** mechanism guaranteeing zero missed changes.
6. Retain the old filter for an adequate rollback window; delete only after proving the switch succeeded safely.

Never build a new CF by testing **`CF.EXISTS`** on the old filter across arbitrary IDs and treating that as ground truth: false positives carry over and missing items never recover.

## 11. Java with Spring Data Redis: Sending CF.* Commands and Proper Error Handling

### 11.1. Why Check Module Command Support?

RedisBloom is not part of the basic command set in every Redis build. A Java client may not expose typed methods named `cfAdd`, `cfDel`, or `cfExists` in a given API version. You can then use the **module/raw command execution path** supported by the client, while verifying argument encoding, RESP decoding, and Redis Cluster routing.

The example below uses **Spring Data Redis** with **`StringRedisTemplate`** configured in a Spring Boot application. Some drivers/versions support module execution via **`RedisConnection.execute`**. Do not assume this works identically across every provider: verify on your exact Spring Data Redis and client versions, and run integration tests against a server with RedisBloom.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class CuckooMembershipService {
    private final StringRedisTemplate redis;

    public CuckooMembershipService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] utf8(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    private long intReply(String command, String key, String item) {
        // Use only command names chosen by application code;
        // never let clients pass arbitrary commands.
        Long value = redis.execute((RedisCallback<Long>) connection -> {
            Object raw = connection.execute(
                    command,
                    utf8(key),
                    utf8(item));

            if (raw instanceof Number n) {
                return n.longValue();
            }
            throw new IllegalStateException(
                    "Unexpected Redis reply for " + command);
        });
        return Objects.requireNonNull(value, "Missing Redis response");
    }

    public boolean mayContain(String key, String item) {
        return intReply("CF.EXISTS", key, item) == 1L;
    }

    public boolean addIfProbablyMissing(String key, String item) {
        // false means CF skipped adding because it thinks the item exists;
        // it does not prove the item actually exists in the database.
        return intReply("CF.ADDNX", key, item) == 1L;
    }

    public boolean deleteFingerprint(String key, String item) {
        // Call only after the exact source recorded a conditional delete.
        // Never blindly retry this command if no reply is received!
        return intReply("CF.DEL", key, item) == 1L;
    }
}
~~~

Assumptions of this code:

- A Redis server supporting **`CF.*`** commands with sufficient permissions.
- Filter already initialized with proper schema/capacity; **`CF.EXISTS`** called on a valid key.
- Caller validated non-empty **key/item**, acceptable lengths, and authorized key namespace.
- Key/item strings encoded consistently as UTF-8 across services.

**Never automatically turn exceptions into `false`.** If RedisBloom is disabled, the key is missing, connection times out, or Redis errors, treat it as **filter unavailable** and consider querying the exact source. Returning **`false`** on all errors can cause the system to miss real items.

### 11.2. Business Layer Should Consult an Authoritative Final Source

Example safer flow for checking exact membership:

~~~java
public boolean memberExists(String tenantId, String productId) {
    // tenantId/productId must be validated beforehand.
    String filterKey = "catalog:cf:tenant:" + tenantId;

    if (filterCoverage.isCertified(filterKey)) {
        try {
            if (!cuckooMembershipService.mayContain(filterKey, productId)) {
                // Optimize with negative answer only when filter is
                // fully certified and deletions do not break reliability.
                return false;
            }
        } catch (RuntimeException ex) {
            // Log/meter CF error, then fall back to exact source.
            metrics.markFilterUnavailable(filterKey);
        }
    }

    return productRepository.existsForTenant(tenantId, productId);
}
~~~

This is **illustrative code inside a service that already injects** `filterCoverage`, `cuckooMembershipService`, `metrics`, and `productRepository`; it is not a standalone compilable snippet without those dependencies.

Here **`isCertified`** represents a **real operational contract**: the filter was completely built from source data, all critical updates are reflected, no unsafe/erroneous deletes occurred, TTL remains valid, and incidents are resolved. Never hardcode a constant `filterReady=true` boolean and pretend that guarantee holds.

When zero false negatives cannot be proven, designs can **always check the DB**, or use CF purely for non-critical caching/prioritization rather than dropping real data on `0`.

### 11.3. Never Abuse `CF.ADDNX` for Business Deduplication

Suppose a workflow says "create at most one order per request ID":

~~~text
Request to process payment-901
    -> CF.ADDNX payments:filter payment-901
    -> if 0, reject processing
~~~

This pattern is **unsafe**: a new ID can hit a false positive, making `CF.ADDNX` return `0` and rejecting a valid payment. Conversely, if it returns `1` and the service crashes, the filter still cannot tell whether the database or payment partner committed.

The right solution is a **unique constraint / idempotency record** in an appropriate store, or a transactional state machine with explicit request IDs. A Cuckoo filter can help reduce lookup traffic only when error and fallback paths are controlled, never replacing exact idempotency.

### 11.4. Redis Cluster and Raw Commands

In Redis Cluster, a CF key maps to **one hash slot**; fingerprints of one key do not split across shards. With raw module commands, the client must **route by key** and handle `MOVED`/`ASK` or topology refreshes properly. A standalone client hitting a random Cluster node may receive redirects or errors.

If partitioning by tenant in Redis Cluster:

~~~text
catalog:cf:{tenant-42}:products
catalog:db-cache:{tenant-42}:meta
~~~

Both keys share hash tag **`tenant-42`** so they reside in the same slot if multi-key Redis coordination is needed; however, **`CF.ADD/CF.EXISTS/CF.DEL`** themselves operate on **one key**. Putting every tenant into one shared tag forces all load onto one shard and scales poorly.

## 12. Practice with redis-cli: Adding, Checking, Deleting, and Observing Errors

This lab uses a lab Redis on port 6379 **with RedisBloom/Cuckoo enabled**. Use only keys prefixed with **`lab:cf:`**. Never run `DEL`/`EXPIRE` on production or shared filters. Because CF results are probabilistic, small datasets generally behave as expected, yet **never assume every membership query behaves identically to an exact Set**.

### Step 1 — Initialize an Isolated Filter

~~~bash
# Delete only the filter owned by this lab to start clean.
redis-cli -p 6379 DEL lab:cf:lesson
redis-cli -p 6379 CF.RESERVE lab:cf:lesson 1000
redis-cli -p 6379 CF.INFO lab:cf:lesson
~~~

`CF.RESERVE` returns **OK** on creation. Record `CF.INFO` before adding items. If the server reports `unknown command`, stop the lab and verify RedisBloom support; do not try creating a Set and running `CF.*` on it.

### Step 2 — Add and Check

~~~bash
redis-cli -p 6379 CF.ADD lab:cf:lesson user:42
redis-cli -p 6379 CF.ADD lab:cf:lesson user:17
redis-cli -p 6379 CF.EXISTS lab:cf:lesson user:42
redis-cli -p 6379 CF.EXISTS lab:cf:lesson user:9999
redis-cli -p 6379 CF.MEXISTS lab:cf:lesson user:17 user:42 user:9999
~~~

Typically `CF.EXISTS user:42` and `user:17` return **1**, while `user:9999` returns **0**. Getting **1 for `user:9999` is still a valid false positive**, not a Redis bug requiring a fix. `CF.MEXISTS` returns a list of 0/1 in matching ID order.

### Step 3 — Observe Duplicate Insertion

~~~bash
redis-cli -p 6379 CF.COUNT lab:cf:lesson user:42
redis-cli -p 6379 CF.ADD lab:cf:lesson user:42
redis-cli -p 6379 CF.COUNT lab:cf:lesson user:42
~~~

The second `ADD` can insert another fingerprint copy. `CF.COUNT` usually rises from near 1 to near 2 on tiny datasets; **never** treat that number as an exact transaction counter.

### Step 4 — Compare `CF.ADDNX`

~~~bash
redis-cli -p 6379 CF.RESERVE lab:cf:lesson:nx 1000
redis-cli -p 6379 CF.ADDNX lab:cf:lesson:nx product:1001
redis-cli -p 6379 CF.ADDNX lab:cf:lesson:nx product:1001
redis-cli -p 6379 CF.ADDNX lab:cf:lesson:nx product:1002
redis-cli -p 6379 CF.MEXISTS lab:cf:lesson:nx product:1001 product:1002
~~~

Normally, the first `CF.ADDNX` for `product:1001` returns 1, the second returns 0, and `product:1002` returns 1. If `product:1002` hit a false positive, it would be skipped, which is why **`ADDNX` does not enforce exact uniqueness**.

### Step 5 — Try Deleting Once

~~~bash
redis-cli -p 6379 CF.RESERVE lab:cf:lesson:delete 1000
redis-cli -p 6379 CF.ADD lab:cf:lesson:delete task:11
redis-cli -p 6379 CF.EXISTS lab:cf:lesson:delete task:11
redis-cli -p 6379 CF.DEL lab:cf:lesson:delete task:11
redis-cli -p 6379 CF.EXISTS lab:cf:lesson:delete task:11
~~~

In simple cases, `DEL` returns 1 and `CF.EXISTS` afterward usually returns 0. **Do not repeatedly run `CF.DEL` for the same item** to test retries on a filter holding valuable data: repeated deletes are not safely idempotent.

### Step 6 — Batch Insert

~~~bash
redis-cli -p 6379 CF.RESERVE lab:cf:lesson:batch 1000
redis-cli -p 6379 CF.INSERT lab:cf:lesson:batch ITEMS evt:1 evt:2 evt:3
redis-cli -p 6379 CF.INSERTNX lab:cf:lesson:batch NOCREATE ITEMS evt:2 evt:4
redis-cli -p 6379 CF.MEXISTS lab:cf:lesson:batch evt:1 evt:2 evt:3 evt:4
redis-cli -p 6379 CF.INFO lab:cf:lesson:batch
~~~

Observe per-item responses and compare with membership checks. Passing **CAPACITY** in `CF.INSERT` when a key does not yet exist applies only to initialization; it never changes an existing filter's capacity.

### Step 7 — Test Wrong Type and TTL

~~~bash
redis-cli -p 6379 SET lab:cf:lesson:wrongtype plain-string
redis-cli -p 6379 CF.EXISTS lab:cf:lesson:wrongtype task:11
redis-cli -p 6379 DEL lab:cf:lesson:wrongtype

redis-cli -p 6379 EXPIRE lab:cf:lesson 300
redis-cli -p 6379 TTL lab:cf:lesson
redis-cli -p 6379 CF.INFO lab:cf:lesson
redis-cli -p 6379 MEMORY USAGE lab:cf:lesson
~~~

Calling `CF.EXISTS` on an ordinary String key is expected to return a type/format error; **never** treat that error as `0`. The 300-second TTL applies to the whole filter, not individual user IDs inside it.

### Step 8 — Compare Against Redis Set

~~~bash
redis-cli -p 6379 SADD lab:cf:lesson:exact user:42 user:17
redis-cli -p 6379 SISMEMBER lab:cf:lesson:exact user:42
redis-cli -p 6379 SISMEMBER lab:cf:lesson:exact user:9999
redis-cli -p 6379 SCARD lab:cf:lesson:exact
redis-cli -p 6379 SMEMBERS lab:cf:lesson:exact
~~~

Set gives exact counts and can enumerate/check exact members. Cuckoo filter gives approximate membership and cannot list items. Extension exercise: generate many test IDs in an isolated environment, add them to both Set and CF, then check a disjoint ID set to measure empirical false positive rate; never run heavy scripts on shared Redis.

### Step 9 — Clean Up Exact Lab Keys

~~~bash
redis-cli -p 6379 DEL lab:cf:lesson lab:cf:lesson:nx lab:cf:lesson:delete
redis-cli -p 6379 DEL lab:cf:lesson:batch lab:cf:lesson:exact
~~~

Never use `FLUSHDB`/`FLUSHALL` to clean up an exercise. When deleting a filter, all fingerprints vanish; if an app relies on negative results from that filter, deleting it immediately changes business behavior.

## 13. Operating Redis Cuckoo Filter: Observability, Errors, and Recovery

### 13.1. Monitor Filter Trustworthiness, Not Just RAM

A CF can be tiny and fast yet **untrustworthy** if workers missed updates, TTL expired, or deletes ran twice. Essential metrics:

| Metric/tool | Question to answer |
| --- | --- |
| **CF.INFO** | How many buckets/sub-filters, load level, and configuration params does the filter have? |
| **MEMORY USAGE** | What is the real RAM cost of one CF? |
| **INFO memory** | Does Redis have headroom or face OOM/eviction pressure? |
| **INFO commandstats** | What are the call rates and costs of `CF.ADD`, `CF.DEL`, `CF.EXISTS`, and other commands? |
| **SLOWLOG GET** | Which module commands are noticeably slow on the server? |
| **Insert error rate** | Are there capacity exhaustion, full errors, OOMs, or module-unavailable errors? |
| **Sampled false-positive rate** | How many items did CF flag positive that the DB confirmed absent? |
| **Sampled false-negative rate** | Are there items present in DB for which CF returned `0`? If so, investigate immediately |
| **Sync lag** | How long after a DB commit does the filter receive the change? |
| **Repeated/uncertain `CF.DEL` count** | Is there risk of double-delete corrupting membership? |
| **Rebuild/cutover timestamp** | Up to what watermark is the current filter certified to cover data? |

Measure performance on both Redis and the Java application: p50/p95/p99 of CF calls, connection wait time, timeouts, DB fallback count, and DB load when the filter is unavailable.

### 13.2. Never Treat CF Positive Rate as True Existence Rate

Suppose out of 10,000 `CF.EXISTS` calls, 4,000 return `1`. That **does not** mean 40% of IDs truly exist: the `1`s include both true positives and false positives. To measure quality:

1. Sample queries matching real traffic distribution.
2. For each `CF.EXISTS=1`, check the database to separate true vs. false positives.
3. Sample items **confirmed present in the database** and check `CF.EXISTS` to catch system-level false negatives.
4. Break down results by tenant, filter age, fill ratio, and add/delete paths.
5. Stop trusting negative results from the filter whenever missed updates or unsafe deletes appear.

Never report "positive rate" as FPR: **FPR = false positives / total truly negative items tested**, not `1` replies divided by total requests.

### 13.3. Common Errors

| Symptom | Possible meaning | Remediation |
| --- | --- | --- |
| **unknown command CF.ADD** | RedisBloom/Cuckoo not enabled on endpoint | Check distribution/module and routing |
| **Key already exists on `CF.RESERVE`** | Filter already initialized or key name collision | Check metadata/type; never `DEL` production data |
| **WRONGTYPE / invalid filter** | Key holds a non-Cuckoo-filter type/format | Fix namespace and write paths; do not overwrite blindly |
| **CF.ADD/INSERT full error** | Insufficient capacity/expansion/relocation | Fall back, alert, and rebuild/resize |
| **`CF.ADDNX` returns `0`** | Filter thinks item is present | Do not infer exact uniqueness |
| **`CF.EXISTS` returns `1` for absent DB ID** | False positive or stale CF data after delete | Acceptable as prefilter; verify exact source |
| **`CF.EXISTS` returns `0` for present DB ID** | Post-delete drift, missed update, lost key, or lifecycle bug | Disable negative shortcut, investigate, and rebuild |
| **`CF.DEL` returns `0`** | Matching fingerprint not found | Inspect prior ops; do not infer DB state |
| **`CF.DEL` timeout** | Unknown whether deletion executed | Never blindly retry; reconcile via operation log/truth source |
| **NOAUTH/NOPERM** | Missing auth/ACL for module command | Grant least-privilege permissions |
| **OOM** | Redis out of memory | Inspect RAM, filter counts, capacity, eviction policy |
| **READONLY** | Write command sent to replica | Route to primary/master |
| **MOVED/ASK** | Cluster slot redirect | Use a cluster-aware client for module commands |
| **TTL expired** | Entire filter state lost | Fall back to truth source, redesign retention |
| **Count mismatches insert count** | Fingerprint collisions, duplicates, or approx semantics | Never use `CF.COUNT` as a business ledger |

Upon receiving any Redis error reply, **never coerce the error to `0`** and report "item not in set." The boundary between **a valid negative membership check** and **unable to check** is the safety boundary of the entire design.

### 13.4. Redis Cluster, Replicas, and Durability

Each Cuckoo filter is **one Redis key** belonging to **one hash slot** in Redis Cluster. A heavily loaded CF does not split its fingerprints across multiple masters. You can shard by tenant or time window to spread load, though the app must then know which filter owns an ID; `CF.EXISTS` does not search across all filters.

Redis replication is normally asynchronous, so a `CF.ADD` acknowledged by the primary might not reach a replica before failover. Likewise, persistence/backups depend on Redis configuration and module data compatibility. Either can leave a CF missing updates and lacking full coverage.

When CF is purely a **rebuildable helper index**, losing state is tolerable if an exact source and fallback exist. If CF were treated as the sole source of truth, replica loss or module load failure could render membership unrecoverable because the filter **does not store original items**.

### 13.5. Backup, Migration, and Chunk Commands

Some RedisBloom versions provide **CF.SCANDUMP** and **CF.LOADCHUNK** to export/import filter state as binary chunks:

~~~text
CF.SCANDUMP key iterator
CF.LOADCHUNK key iterator data
~~~

This is not a way to list original items. `SCANDUMP` returns iterator state and binary payloads to **restore the structural state**, which cannot be converted back into a unique ID list. `LOADCHUNK` requires intact binary payloads, matching iterator sequence, and compatible module versions.

Never copy/paste binary `SCANDUMP` payloads as text from a terminal expecting a safe backup. To migrate filters between environments, use binary-safe tools/clients and test restoration on compatible servers; when the original source is intact, rebuilding from the exact source is usually easier to verify for correctness.

### 13.6. Security and Personal Data

Filters store fingerprints, yet **do not automatically satisfy all security/privacy duties**. Key names can leak tenants, environments, or data types; application command/argument logs can leak raw items. Source data, outboxes, backups, and related systems must still follow proper data lifecycle governance.

Never use a CF as an authoritative IP/user blocklist where false positives could wrongly block legitimate users or deletions could let blocked items slip through. Use CF to **screen candidates for exact lookup**, then make enforcement decisions at the authoritative source.

## 14. Comparing Cuckoo Filter with Alternatives

### 14.1. Decision Matrix

| Need | What to choose? | Why |
| --- | --- | --- |
| Exact membership checks, frequent adds/deletes | **Redis Set** | `SISMEMBER`, `SADD`, `SREM` operate on exact original values |
| Huge ID count, false positives acceptable, no single-item delete | **Bloom filter** | Memory-efficient probabilistic structure; no delete mechanism needed |
| Huge ID count, false positives acceptable, controlled delete wanted | **Cuckoo filter** | `CF.DEL` removes fingerprints, though collisions must be managed |
| Approximate count of distinct IDs | **HyperLogLog** | `PFCOUNT` estimates cardinality; no membership checks |
| Event or total view counting | **INCR/INCRBY** | Counts events; does not distinguish unique IDs |
| Rank storage by score | **Sorted Set** | `ZADD`/`ZRANGE` by score; not probabilistic membership |
| Payment deduplication, auth, hard quotas | **Exact database/Set + business protocol** | Needs deterministic results and clear idempotency |

### 14.2. Bloom Filter vs. Cuckoo Filter: Choosing Around Deletion

**Traditional Bloom filters** do not support direct element deletion because multiple items share bits; clearing one item's bits corrupts other items' membership. **Cuckoo filters** can remove a fingerprint, fitting sets that change over time.

Nevertheless, "has a delete command" **does not** mean "100% exact deletion." When item counts are modest and frequent deletions need strong consistency, Redis Set is usually simpler, easier to operate, and less risky despite higher RAM usage.

### 14.3. Scenario Where Cuckoo Filter Fits

A system has 10 million product SKUs (stored authoritatively in a database), and every request asks "might this SKU exist?" before hitting the database:

- Since absent SKUs are common, CF cuts DB load via negative answers.
- When CF returns `1`, the app **still queries the DB** to filter out false positives.
- When SKUs are added/deleted, a consumer syncs the CF from an outbox with lag monitoring.
- If the consumer lags or a delete errors, **disable the negative optimization** and query the DB directly until rebuilt/reconciled.

If the business cannot tolerate temporary DB load spikes while the filter is unsynced, provision extra DB capacity/readiness safeguards rather than hiding risk by returning `false` on CF failures.

## 15. Design Checklist, Misconceptions, and Self-Check

### 15.1. Pre-Production Checklist

| Question | What must be verified |
| --- | --- |
| Does Redis support `CF.*`? | RedisBloom module/feature active on all required nodes |
| How are items canonicalized? | Identical IDs yield identical UTF-8 bytes across producers/consumers |
| What decision does the filter drive? | Prefilter only, or gating permissions/billing? |
| Where is the exact source? | Can you reconcile and rebuild from it? |
| Use `CF.ADD` or `CF.ADDNX`? | Tolerate duplicate inserts or risk skipping new items on false positives? |
| Using `CF.DEL`? | Who can delete, and how are unadded deletes/double-deletes prevented? |
| Is capacity adequate? | Tested near full and expansion errors handled? |
| How are memory and latency? | Measured `CF.INFO`, `MEMORY USAGE`, and p95/p99? |
| Can negatives be trusted? | Certified sync completeness and delete safety? |
| What about TTL/eviction/failover? | Fallback and rebuild ready if keys vanish/miss data? |
| What about add/delete timeouts? | Clear rules on when to retry vs. rebuild? |
| Does the Java app support module commands? | Tested on real driver/server/Redis Cluster? |
| Is data sensitive? | ACL/TLS, key names, logs, and retention appropriate? |

### 15.2. Pitfalls to Avoid

| Misconception | Correct understanding |
| --- | --- |
| "`CF.EXISTS` returning 1 means the item definitely exists." | False positives can make non-existent items return 1. |
| "`CF.EXISTS` returning 0 is always exact across all faults." | Wrong deletes, lost keys, or missed updates cause system-level false negatives. |
| "`CF.ADD` is like `SADD` and deduplicates automatically." | `CF.ADD` can add another fingerprint per call. |
| "`CF.ADDNX` equals a unique constraint." | False positives can block adding genuinely new items. |
| "`CF.DEL` equals `SREM` and is always idempotent." | Fingerprint collisions and double-deletes can cause unintended deletions. |
| "`CF.COUNT` is exact system occurrence count." | It is an approximate fingerprint count, not a ledger. |
| "`CF.MEXISTS` returns new item count." | It returns 0/1 membership per input item. |
| "Cuckoo filter can list all members." | It does not store original items in a listable form like Set. |
| "Capacity is the sole fixed limit." | Expansion and settings affect usable capacity, performance, and FPR. |
| "If Redis has enough RAM, adds cannot fail." | Relocation/structural limits can still fail inserts. |
| "Cluster automatically distributes one CF key's fingerprints across masters." | One key belongs to one slot; partitioning must be designed. |
| "TTL applies per individual item." | `EXPIRE` applies to the entire filter key. |
| "Errors only matter on reads." | Membership errors also affect `ADDNX` and `DEL`, altering future state. |

### 15.3. Self-Check Questions

1. How does `CF.EXISTS` returning `1` differ from `SISMEMBER` returning `1`?
2. Why is `CF.DEL` a major difference between Cuckoo filters and traditional Bloom filters?
3. If `user:999` was never added yet `CF.EXISTS user:999` returns `1`, how can that be explained?
4. Why does calling `CF.DEL user:999` in Question 3 risk dropping another user's membership?
5. How do `CF.ADD` and `CF.ADDNX` differ when an item has already been added?
6. Does `CF.ADDNX` returning `0` prove an exact record exists in the database?
7. Can `CF.COUNT user:42` serve as an exact counter of how many times an event was sent?
8. When `CF.RESERVE` reports key already exists, should production immediately delete and re-reserve?
9. When a CF key expires, what does `CF.EXISTS` returning `0` mean for previously stored data?
10. Why is retrying `CF.DEL` after a timeout riskier than retrying `CF.EXISTS`?
11. When a filter nears full and `CF.ADD` errors, what should an app do if it uses CF to skip DB on negatives?
12. How does `CF.INSERTNX` over a list of items differ from a single `CF.ADDNX`?
13. Why must empirical FPR be measured on a set of unadded IDs?
14. If the business must ban an exact IP, should the decision rely solely on CF?
15. Propose a process to rebuild a CF from the exact source without missing changes that occur during the rebuild.

**Hints:** (1) CF has false positives; Set checks original values; (2) CF supports fingerprint deletion; (3) fingerprint collision; (4) deletion can affect a real item; (5) ADD allows duplicate additions, ADDNX adds only if filter thinks absent; (6) no; (7) no; (8) no, inspect state and ownership first; (9) filter lost its history, fall back/rebuild; (10) double-delete is not safely idempotent; (11) fall back to DB and alert; (12) handles multiple items with per-item replies; (13) FPR depends on data/load/config; (14) no; (15) snapshot + changelog/outbox + catch-up + reconciliation + cutover.

**Conclusion:** A Cuckoo filter is a useful probabilistic structure when you want **memory-efficient membership checks with deletion support**. Commands **`CF.ADD`/`CF.ADDNX`**, **`CF.EXISTS`/`CF.MEXISTS`/`CF.COUNT`**, **`CF.DEL`**, and **`CF.INSERT`/`CF.INSERTNX`** serve distinct operations without replacing the exactness of Redis Set or a database. The hardest part is not writing `CF.DEL`, but **maintaining correctness amid fingerprint collisions, duplicate operations, timeouts, TTLs, and concurrent workers**. In Java systems, use CF as a verifiable/rebuildable optimization layer, keep an authoritative source of truth, and fall back to exact verification whenever the filter becomes untrustworthy.
