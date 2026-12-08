# Minimal Perfect Hashing and Trade-offs When the Key Set Changes

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Building data structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learning invariants, operations, and time/space complexity to choose the right structure for each problem.  
> **Chapter:** Hash Table Variants

## Learning Objectives

After this lesson, you will be able to:

1. Define **perfect hashing** and **minimal perfect hashing (MPHF)** over a known key set.
2. Distinguish **collision-freedom on key set S** from **testing whether an arbitrary key belongs to S**, and distinguish "minimal" from "using the fewest bits".
3. Explain the **static index build** phase, mapping keys to slots, storing payloads, and verifying membership.
4. Analyze the consequences of **inserting, deleting, renaming keys**, or **updating only values**, especially the risk of index changes after a rebuild.
5. Design a **static base MPHF + delta table**, batch merging, and atomic version switching.
6. Choose among an MPHF, dynamic hash table, search tree, or sorted array based on time cost, space, and workload characteristics.

## 1. Why Do We Need Minimal Perfect Hashing?

Suppose a program ships with a dictionary of millions of valid field names, terminology codes, or configuration keys. The program performs millions of lookups, while the **valid name set remains nearly unchanged** until a new dictionary version is released.

An ordinary hash map can offer O(1) average lookup, yet must reserve spare capacity, handle collisions, and update its structure when keys change. With a **fixed, known-in-advance key set**, we can do more work during the **build phase** to create a collision-free mapping specifically on that key set.

Typical goals:

- Every valid key gets its **own** lookup slot, shared with no other key.
- Corresponding values can be stored in an **n-element array**.
- Once built, queries can compute indices very quickly.
- The hash function's metadata can be tightly compressed using suitable algorithms.

**Core trade-off:** An MPHF suits **static** key sets. When keys are inserted or deleted frequently, rebuilding everything or maintaining a mutable overlay alongside it can erode some of the benefits.

## 2. Defining Perfect and Minimal Perfect

Let **S** be a set of **n distinct keys**:

~~~text
S = {k0, k1, ..., k(n-1)}
n = |S|
h(k) = integer position assigned by the hash function to key k
~~~

### 2.1. Perfect Hashing

Function h is **perfect** on S if distinct keys in S **never receive the same position**:

~~~text
For all x, y in S:
    x != y  =>  h(x) != h(y)
~~~

This is **injectivity**. If the index range is **0..m − 1**, we need at least **m ≥ n** to store n keys without collisions.

~~~text
S = {cam, tao, le, xoai}; n = 4

h(cam)  = 1
h(tao)  = 3
h(le)   = 5
h(xoai) = 6

Range 0..6 has m = 7 slots:

Index:   0    1    2    3    4    5    6
         .   cam   .   tao   .    le  xoai
~~~

The function above is **perfect** for S because four keys receive four distinct slots. It is not minimal because there are unused slots.

### 2.2. Minimal Perfect Hashing

A **minimal** perfect hash function maps S into exactly **n positions**, typically **0..n − 1**:

~~~text
h : S -> {0, 1, ..., n-1}

x != y in S => h(x) != h(y)
~~~

Since there are n keys and n slots, injectivity implies a **bijection** between S and the output range: every slot is used exactly once.

~~~text
S = {cam, tao, le, xoai}; n = 4

h(cam)  = 2
h(tao)  = 0
h(le)   = 3
h(xoai) = 1

Index:     0      1      2      3
Array:    tao    xoai   cam     le
~~~

**Index order is neither insertion order nor lexicographic order.** There is no requirement that key `"cam"` precede `"tao"`.

### 2.3. "Minimal" Refers to the Output Range, Not Total Memory

Distinguish:

1. **Minimal perfect:** Only n target slots exist for n keys.
2. **Succinct/compact representation:** The description of function h occupies few **bits**.

An MPHF could be written as a huge explicit lookup table and still be minimal by definition. Specialized MPHF methods can compress **function metadata** down to a few bits per key, yet **payloads, verification keys, build-time temporary data, and runtime overhead** are separate costs.

## 3. Perfect on S Does Not Mean Recognizing Keys Outside S

Remember that the definition only considers **two keys that are both in S**. It **does not guarantee** that h will report an error if a user queries a key absent from the build set.

~~~text
Build set:
    S = {cam, tao, le, xoai}

MPHF:
    h(cam)=2, h(tao)=0, h(le)=3, h(xoai)=1

A key outside S:
    h(chuoi) may still return 0, 1, 2, or 3.
~~~

If h(chuoi) = 2 and the program immediately returns **values[2]**, it may return **cam's value** for chuoi even though chuoi is invalid.

> **An MPHF is a mechanism for assigning collision-free slots on a known set; the index h(k) alone does not prove key k belongs to the set.**

### 3.1. Verifying with Stored Keys

One way to build an **exact** lookup dictionary:

~~~text
i = h(query)
if stored_keys[i] == query:
    return FOUND(values[i])
return NOT_FOUND
~~~

This approach requires storing the keys or exact verification information, so total memory is **not just** the bits describing the MPHF.

### 3.2. Checking with a Fingerprint

Some structures store an **f-bit fingerprint** instead of the full key to reduce cost. If an out-of-set key matches the fingerprint of the key at h(query), the system can suffer a **false positive**.

Under near-uniform hash assumptions, the probability of fingerprint collision on a single check may be around **2^(-f)**. That is not a zero-error guarantee; real distributions and adversarial inputs can alter the risk.

For keys sensitive to correctness or access control, a membership check **that forbids false returns** is required. If an upstream layer **guarantees query belongs to S**, extra checking might be omitted, provided that precondition is explicitly stated.

## 4. Separating the Build Phase from the Query Phase

~~~text
         BUILD PHASE (infrequent or offline)

Key set S
    |
    v
Deduplicate and canonicalize key representation
    |
    v
MPHF construction algorithm
    |
    +----> seed/metadata/auxiliary graph of function h
    |
    v
Place payload at slot h(k)
    |
    v
Package versioned index and data

         QUERY PHASE (frequent)

query -> h(query) -> index -> verify membership -> value
~~~

The **build phase** must inspect all keys, find a collision-free configuration, store metadata, and arrange payloads into their chosen positions. It may need substantial temporary memory or try multiple configurations.

The **query phase** is typically very lean: many MPHF designs compute the position in **O(1) operations/accesses in the number of keys n**. Even so, if a key is L bytes long, **reading/hashing the key can take O(L)**, and exact key verification can also take O(L).

Saying "MPHF query is O(1)" must be understood precisely: **constant in n under the stated key-processing/comparison model**, not zero time to read the key.

## 5. Intuition Behind MPHF Construction and the Limits of Global Seed Search

Specialized algorithm families can use **bucketing**, **graphs**, auxiliary hash functions, and index-assignment rules to build an MPHF. They trade off build time, bits per key, locality, partitionability, and evaluation speed.

### 5.1. Global Seed Search Example for Small Sets

An easy-to-understand approach—though **unsuitable at large scale**—is searching for a hash seed:

~~~text
h_seed(k) = hash(seed, k) mod n

for seed = 0, 1, 2, ...:
    compute n candidate positions for all keys in S
    if all positions are distinct:
        pick seed and stop
~~~

If n keys fall independently and nearly uniformly into n slots, the probability that all are distinct in **one trial** is:

~~~text
P(no collision) = n! / n^n
~~~

This value drops precipitously as n grows, so finding a **global seed** by brute force is not a practical strategy for millions of keys.

### 5.2. Practical Algorithms Avoid "Global Luck"

One idea is to **partition the key set into buckets**, find configurations per bucket, and coordinate them so index ranges do not overlap. Another approach uses graph/hypergraph structures and edge-based assignments to recover indices.

There is no single algorithm or build-time bound covering every MPHF. Some families can build in **expected time near O(n)** under appropriate assumptions; others spend extra build time to shrink function metadata size.

### 5.3. Metrics to Measure When Choosing a Library

- Key count n and average byte size of a key.
- **Peak memory during build** and metadata size after build.
- Build time and evaluation time of h.
- Whether input needs pre-canonicalization or pre-sorting.
- Ability to fix a seed for reproducibility.
- Ability to batch-build when the key set changes versions.

## 6. Python Illustration of MPHF on a Small Key Set

The class below intentionally uses **global seed search** to directly verify injectivity and minimality. This is an **educational model**, not competing in speed or space with dedicated MPHF libraries.

~~~python
import hashlib


class TinyStaticMPH:
    """Example for a very small set of str keys."""

    MAX_SEEDS = 50_000

    @staticmethod
    def _position(key, seed, n):
        digest = hashlib.blake2b(
            key.encode("utf-8"),
            digest_size=8,
            key=seed.to_bytes(8, "little"),
        ).digest()
        return int.from_bytes(digest, "little") % n

    def __init__(self, records):
        items = list(records.items())
        if not items:
            raise ValueError("requires at least one key")
        if any(not isinstance(k, str) for k, _ in items):
            raise TypeError("keys must be strings")

        n = len(items)
        keys = [k for k, _ in items]

        for seed in range(self.MAX_SEEDS):
            positions = [self._position(k, seed, n) for k in keys]
            if len(set(positions)) == n:
                break
        else:
            raise RuntimeError("no collision-free seed found")

        self._n = n
        self._seed = seed
        self._keys = [None] * n
        self._values = [None] * n

        for key, value in items:
            index = self._position(key, seed, n)
            self._keys[index] = key
            self._values[index] = value

    def index_for(self, key):
        if not isinstance(key, str):
            raise TypeError("query key must be str")
        return self._position(key, self._seed, self._n)

    def lookup(self, key):
        """Returns (found, value): value may be None."""
        index = self.index_for(key)
        if self._keys[index] == key:
            return True, self._values[index]
        return False, None


catalogue = TinyStaticMPH({
    "cam": 12,
    "tao": 5,
    "le": 3,
    "xoai": 8,
})

indexes = [catalogue.index_for(k)
           for k in ("cam", "tao", "le", "xoai")]
assert sorted(indexes) == [0, 1, 2, 3]
assert catalogue.lookup("cam") == (True, 12)
assert catalogue.lookup("xoai") == (True, 8)
assert catalogue.lookup("chuoi") == (False, None)
~~~

### Reading the Output Properly

This class finds a seed mapping four keys to **four distinct positions**, satisfying the MPHF definition for the constructed key set. However:

- **_keys** stores full keys for membership verification, not succinct metadata.
- Querying an unknown key still produces a valid **index_for**, so **lookup** must check the key in that slot.
- The seed-search loop will fail on large sets, matching the probabilistic analysis.
- **hashlib.blake2b** is used to simulate a deterministic hash in the example; it does not turn brute-force search into a production MPHF algorithm.

If a key's true value is **None**, returning **(True, None)** still differs from **(False, None)**. This contract avoids conflating a None value with not-found.

## 7. Cost Must Be Evaluated Across the Entire Dictionary

An application using an MPHF typically has at least four cost components:

| Component | What Must Be Stored/Implemented? | Evaluation Question |
| --- | --- | --- |
| **MPHF construction** | Algorithm building h from all of S | Are build time and temporary RAM acceptable? |
| **Metadata of h** | Seeds, auxiliary tables, or graph representation | How many bits per key does it take? |
| **Payload** | Array of values at index h(k) | How many bytes does each value occupy? |
| **Membership check** | Original keys, fingerprints, or other check | Is strict exactness needed, or is probabilistic error acceptable? |

Some libraries construct MPHFs with **a few bits of metadata per key**, yet that figure **excludes the full payload**. For instance, with 1 million 8-byte values, the payload array alone already needs roughly **8,000,000 bytes** (about 7.63 MiB), before counting metadata and key-verification data.

### Build Cost

If an algorithm has O(n) expected build time on a class of inputs, that **does not imply** every MPHF algorithm is O(n), nor that build-phase cost equals the cost of **one lookup**.

During build, peak memory may include:

~~~text
Input key set
    + algorithm workspace
    + MPHF seed/metadata under construction
    + payloads arranged under new h
    + old index version if still serving queries
~~~

Peak memory at build time can be much larger than the final MPHF size.

### Query Cost

In many designs, the steps to compute the index can be O(1) **in n**. However, hashing an L-byte key can take O(L); comparing a full key against a stored key can also take O(L). End-to-end latency depends on all parts:

~~~text
T_lookup = T_hash(key) + T_evaluate_MPHF
         + T_verify_membership + T_read_payload
~~~

If another layer guarantees the input belongs to S, verification can be omitted under an explicit contract. If accepting arbitrary input, do not drop verification and still treat the result as an exact dictionary.

## 8. Do Insert, Delete, Rename Key, and Edit Value Have the Same Impact?

Suppose the initial MPHF is:

~~~text
S0 = {A, B, C}
h0(A) = 1
h0(B) = 2
h0(C) = 0

Output range: {0, 1, 2}
~~~

### 8.1. Inserting a New Key D

After adding D, the key set has **4 distinct elements**, whereas function h0 still returns indices in **3 slots**.

**Pigeonhole principle:** You cannot assign 4 distinct keys into 3 slots so that every key has its own slot.

~~~text
S1 = {A, B, C, D}
|S1| = 4

If only 3 slots 0, 1, 2 remain:
    At least one pair of keys shares a slot.
~~~

To obtain an MPHF on S1, you must **expand the output range and build a new mapping**, or keep h0 as a base index and place D into an **auxiliary structure**. You cannot assume h0 as-is remains an MPHF for all four keys.

### 8.2. Deleting Key C

If only A and B remain, h0 is still **injective on the subset**, because no key changes position or collides:

~~~text
h0(A) = 1
h0(B) = 2
~~~

However, the new set has **2 keys** and the standard range for an MPHF would be **0..1**. The old function still uses slot 2, so it is **not minimal on the new range**.

Do not overgeneralize to "every deletion necessarily breaks minimality": if you delete only the element assigned the last index n − 1, the image of the remaining set happens to be 0..n − 2. The general conclusion is that **deletion is not guaranteed to preserve minimality**, even though it preserves injectivity on the subset.

### 8.3. Renaming Key C to D

Changing the bytes/representation of a key changes **set S**. h0 might happen to map D to C's old slot, but there is **no perfection guarantee for the new set** without rebuilding or re-verifying. Unicode normalization rules, case sensitivity, and key equality definitions must also stay consistent.

### 8.4. Updating Only the Payload

If the **key set does not change**, h0 remains an MPHF:

~~~text
Before: values[h0(A)] = 10
After:  values[h0(A)] = 99
~~~

There is no need to rebuild the function merely because a value changes. This is a vital distinction between **key** and **payload**. In systems with concurrent readers/writers, value updates must follow a consistency policy; an MPHF does not provide transactions by itself.

### Summary of Impacts

| Change | Collision-Free on Live Set? | Still Minimal? | Common Handling |
| --- | --- | --- | --- |
| Edit only value of existing key | Preserved | Preserved | Update payload at slot |
| Insert new key | Old function cannot cover new set if range stays n slots | No | Rebuild or delta |
| Delete key | Restriction of old h remains injective | Not guaranteed | Mark deleted, batch rebuild |
| Rename key | Not guaranteed on new set | Not guaranteed | Treat as delete + insert |

## 9. Warning: MPHF Indices Are Not Durable IDs

A newly built MPHF on a changed set S can **reassign the positions of every old key**, even when business values did not change.

~~~text
Version v1 with {A,B,C}:
    A -> 1, B -> 2, C -> 0

Version v2 with {A,B,C,D}:
    A -> 3, B -> 0, C -> 2, D -> 1
~~~

Both versions can be valid MPHFs. Yet **h_v1(A) != h_v2(A)**.

### Three Concepts to Keep Separate

- **Business key:** e.g., product code A, stable by application contract.
- **Public ID:** if needed, assigned and managed under its own rules, not tied accidentally to internal slot positions.
- **MPHF index:** a lookup slot within the **current index version**.

If an external file stores "A's ID is 1" because h_v1(A) = 1, that information can become wrong after a rebuild. If a durable ID is genuinely needed, store the ID as **payload at values[h(k)]**; the index merely locates that ID.

### Do Not Rebuild Only h; Reorder values Too

Suppose v1's values array was arranged according to h_v1. When switching to h_v2:

~~~text
For each live key k:
    new_values[h_v2(k)] = value_of(k)
~~~

If you update only the hash function while keeping the old values array, lookups will compute the right new slot yet **read another key's value by mistake**.

The value array, membership verification data, and MPHF metadata must be treated as **one consistent version**.

## 10. Three Ways to Adapt to Dynamic Key Sets

| Strategy | Idea | Benefit | Cost / Limitation |
| --- | --- | --- | --- |
| **Full rebuild** | Create a new MPHF over the new live set | Keeps static index compact, no long-term overlay | Build cost, temporary RAM, every index can change |
| **Base MPHF + delta table** | Use MPHF for immutable base, hash map for changes | Fast small updates, defers rebuild | Extra lookup layer, deletion tracking, and version sync |
| **Fully dynamic structure** | Hash map, search tree, or other structure | Supports inserts/deletes naturally per contract | May consume more metadata/memory than static MPHF |

### 10.1. Batch Rebuilding

Suited for data published in versions:

~~~text
New key set S_new
    |
    v
Build collision-free h_new on S_new
    |
    v
Reposition payloads according to h_new
    |
    v
Verify and publish new version
~~~

Queries do not necessarily have to stop during the build: the system can keep serving from the old version if designed to do so. However, you must **switch both the hash function and the data array atomically** when the new version is ready.

### 10.2. Base MPHF + Delta

Suited when most keys remain unchanged and only a small fraction change:

~~~text
                   lookup(k)
                       |
                       v
                  In updates?
                   /        \
                 Yes         No
                 |            |
                 v            v
             New value    In deleted?
                           /        \
                         Yes         No
                         |            |
                         v            v
                     NOT_FOUND    Base MPHF
                                      |
                                      v
                            Verify key and read value
~~~

**Updates** can hold new keys and overriding values for base keys. **Deleted** records base keys that have been logically deleted so lookups do not see stale base entries.

### 10.3. Fully Dynamic Structure

If many keys arrive and disappear every second, a static MPHF may be unsuitable as the primary structure. A **dynamic hash map** can support expected O(1) inserts/deletes with controlled load. **Balanced trees** help if key ordering is needed. **Tries** can suit prefix queries.

**Dynamic perfect hashing** designs are a specialized field supporting updates with specific guarantees/trade-offs. That **does not mean** any static MPHF automatically supports inserts/deletes without changing index ranges or metadata.

## 11. Overlay Design: Handling Upsert, Delete, and Lookup Correctly

Suppose:

~~~text
base:
    A -> 10
    B -> 20
    C -> 30

updates = {}        # Key -> new value, including delta-only keys.
deleted = set()     # Base keys masked from the logical view.
~~~

### Lookup

~~~text
lookup(k):
    if k in updates:
        return FOUND(updates[k])
    if k in deleted:
        return NOT_FOUND
    return base.lookup_exact(k)
~~~

Do not use an expression like **updates.get(k) is None** to determine if k is absent: **None can be a valid value**. Use membership tests or a result type separating **found** and **value**.

### Upsert

~~~text
upsert(k, value):
    deleted.discard(k)
    updates[k] = value
~~~

If k is a new key, it lives only in the delta. If k exists in base, `updates` **overrides** its value. If k was previously deleted, this operation **restores** k.

### Delete

~~~text
delete(k):
    if k does not exist in logical view:
        report NOT_FOUND or ignore per contract

    updates.pop(k, if present)

    if base has k:
        deleted.add(k)
    else:
        deleted.discard(k)
~~~

If k existed only in `updates` and **not in base**, removing it from `updates` suffices. If k exists in base, a tombstone in **deleted** is required so subsequent lookups do not fall back to the base record.

### Tracing an Example

~~~text
Base:
    A -> 10
    B -> 20
    C -> 30

Operations:
    upsert(D, 40)
    upsert(B, 99)
    delete(C)
    delete(D)

Afterward:
    updates = {B: 99}
    deleted = {C}

lookup(A) -> 10
lookup(B) -> 99
lookup(C) -> NOT_FOUND
lookup(D) -> NOT_FOUND
~~~

This is a single-threaded, single-overlay model. Production systems must add concurrency policies, durability, write-failure handling, data versioning, and compaction/merge strategies.

## 12. When to Rebuild and How to Merge Safely

Signals for rebuilding:

- **Number of keys in updates/deleted** or delta ratio relative to base exceeds a measured threshold.
- **Number of overlay layers** forces a lookup to check many sources.
- **Memory cost** of the delta grows large, or a new release version needs packaging.
- **Time since last build** and data publication schedule.
- **Latency requirements** and available capacity for building a new index.

For example, with 1,000,000 base keys and 20,000 delta entries, the ratio is **2%**. That number **does not prove by itself** that a rebuild is needed: the choice depends on build time, capacity to hold two versions, update frequency, and query characteristics.

### Merge Procedure

1. **Take a consistent snapshot** of base and delta at a defined version or point in time.
2. Construct the **live key set**: take base keys not deleted, apply updates, and exclude deleted keys.
3. Build a **new MPHF h_new** over the distinct keys of the snapshot.
4. **Reorder the payload array** according to h_new, and generate matching membership verification data.
5. **Verify**: every valid key gets a unique index and right value; deleted/unseen keys are not falsely matched.
6. Publish **h_new + new values + verification data** as **one unified version**, avoiding mixing files from two versions.
7. Writes occurring **during the build** must be retained in a new delta or replayed from a log/version; never lose post-snapshot changes.
8. Reclaim the old version only when **no active queries** still use it.

### Time and Space Costs During Version Transition

A merge may temporarily require:

~~~text
Old running base index
  + delta table
  + keys and build workspace
  + new index and new values array
~~~

Thus a system can have a very compact MPHF in steady state while still requiring **high peak RAM** during rebuilds.

## 13. Reproducibility, Key Canonicalization, and Cross-Version Index Usage

When saving an MPHF to disk or loading it across processes, **logical keys** and **byte representations** must agree.

### 13.1. Visually Identical Keys May Differ in Bytes

For instance, an accented character can be encoded as:

~~~text
"é" = U+00E9
"é" = U+0065 + U+0301
~~~

Two strings can look alike yet differ in code-point/byte sequence without Unicode normalization. If a system builds the index using representation A while a query passes representation B, h can return a different slot.

**Define before building:**

- String encoding (such as UTF-8).
- Whether Unicode NFC/NFD normalization is applied.
- Whether uppercase and lowercase are treated as the same key.
- Whether leading/trailing whitespace, separators, and special characters are preserved or normalized.
- Whether a key can mutate while stored.

### 13.2. Metadata and Seed Are Part of the Version

Some runtimes randomize internal hashes across processes. You should not use **internal `hash()` outputs lacking stability guarantees** as a storage format without explicit rules.

An index package needs enough information so the same key gives the same output upon reload: hash algorithm, seed, MPHF metadata, and format version.

### 13.3. Build Reproducibility

Even when **set S is unchanged**, two runs of a randomized build algorithm can yield **two different MPHFs**, both valid. If output files must be byte-for-byte identical or key indices must not change across two builds, you must fix the pipeline, input ordering/canonicalization, seed, tool version, and relevant parameters.

More importantly, if stable internal indices are unnecessary, you only need **each h + values pair to travel together** and load as a consistent version.

## 14. Comparing MPHF with Other Data Structures

Let **n** be the number of keys and **L** be key length. Bounds in the table reflect typical models; key byte-processing cost and hash quality can alter real-world results.

| Structure | Lookup | Key Insert/Delete | Iteration Order | Reasonable Use Case |
| --- | --- | --- | --- | --- |
| **Static MPHF + array** | Often O(1) in n to compute index; plus key hashing/verification cost | Not directly supported under old h in n slots | Not guaranteed | Fixed key set, very heavy lookups |
| **Dynamic hash map** | O(1) expected with good hash/load | O(1) expected; occasional expensive rehash | Container-dependent | Key set changes frequently |
| **Balanced search tree** | O(log n) comparisons | O(log n) comparisons | By comparator | Lookups together with ordered key queries |
| **Sorted key array** | O(log n) comparisons via binary search | Often O(n) due to shifting | Ascending/descending by key | Static set, ordering needed, locality optimized |
| **Trie / prefix tree** | Usually depends on key length/alphabet | Updatable along branches | Supports prefix queries | Autocomplete, prefix lookup |

If each string comparison takes up to O(L), binary search can take up to **O(L log n)** in general. An MPHF also needs to hash the key and may compare strings during verification: count total cost rather than looking solely at metadata accesses.

### Does an MPHF Guarantee Membership Better Than an Ordinary Hash Map?

Not automatically. An **ordinary hash map** uses both hash and key comparison to verify membership. A **bare MPHF** maps any key to an index and only guarantees no collisions among keys in S; to get an exact dictionary, you must store or derive proof of membership.

### Does an MPHF Let You Iterate Keys in Ascending Order?

No. MPHF indices can be an arbitrary permutation of 0..n − 1. If frequent sorted key iteration is needed, an **ordered search tree** or **sorted key array** may serve better. You can use an MPHF for lookups and a separate structure for ordered output, trading off memory and maintenance.

## 15. Practical Selection Scenarios

### 15.1. Keyword Catalog Packaged with Software

A parser receives a set of command names fixed per release. The key set rarely changes, while lookups happen continuously.

**Approach:** Build an MPHF offline, store the command info array by h(k), and load read-only at runtime. If inputs come from users, still verify valid keys or guarantee membership at the parsing layer.

### 15.2. Product Dictionary Released Weekly

There are millions of product codes, 1% of keys change weekly, and lookups are heavy. If rebuilding a new MPHF on weekend nights is acceptable, **versioned rebuilds** can fit well.

If updates must appear immediately, place changes in a **delta hash map** and compact in the next cycle.

### 15.3. User Accounts Changing Continuously

Accounts are created, renamed, and deleted every second. Lookup and update correctness matter far more than saving a few bits of static metadata.

**Approach:** A dynamic hash map or mutable indexing system is usually far more practical than an MPHF needing constant rebuilds.

### 15.4. Code Table with Static Keys but Mutable Values

Business keys are fixed, while associated values are hit counters updated continuously.

**Approach:** Keep the MPHF to locate positions in the counter array. Only update **values[h(k)]**; if multithreaded, use atomic updates or synchronization per contract.

### 15.5. Range Scans or Prefix Queries Needed

Requirements ask to "list all codes from A to M" or "find all keys starting with `abc`."

**Approach:** Consider sorted arrays, balanced trees, or tries, because an MPHF does not organize data by lexicographic or prefix order.

## 16. Common Misconceptions

1. **"Perfect means zero collisions for any key ever."** False: the guarantee holds only on the set S used for construction.
2. **"Minimal means the entire dictionary uses as few bits as possible."** False: minimal refers to the output slot range of size n.
3. **"An MPHF automatically tells whether a key belongs to S."** False: unknown keys can still receive a valid index.
4. **"With an MPHF, you don't need to store values."** False if the application must return payloads; the values array still needs storage.
5. **"Because MPHF lookups are fast, building must also be fast."** False: build cost depends on the algorithm, data, and configuration.
6. **"Just search for one global seed for millions of keys."** Impractical in a model randomly mapping into exactly n slots.
7. **"Adding key n + 1 still stays collision-free within n slots."** False by the pigeonhole principle.
8. **"Deleting a key automatically breaks perfection."** False: h remains injective on the subset, though minimality is no longer guaranteed.
9. **"Changing an existing key's value requires a rebuild."** False: if the key set is unchanged, h remains valid.
10. **"Old keys are guaranteed to keep the same indices after a rebuild."** False: the new h can be a different permutation.
11. **"You can swap MPHF metadata first and swap values later."** Dangerous: lookups can read the wrong key's value across versions.
12. **"With a delta, tombstones are unnecessary."** False: deleted base keys must be masked from base lookups.
13. **"Fingerprints cannot collide."** False: they can produce probabilistic false positives.
14. **"O(1) lookup means reading long keys is free."** False: hashing and verification can depend on L.
15. **"MPHF is always better than trees or dynamic hash maps."** False: it depends on key churn, ordering, prefixes, build time, and peak RAM.
16. **"The same S always builds the exact same h."** Not necessarily, unless the algorithm and seed are fixed.

## 17. Testing and Implementation Checklist

### 17.1. Invariants to Verify

For an MPHF built on set S:

~~~text
1. n = number of DISTINCT keys.
2. For all k in S: 0 <= h(k) < n.
3. For all x != y in S: h(x) != h(y).
4. The image of S covers all of {0, ..., n-1}.
5. For all k in S: values[h(k)] belongs to k.
6. Keys not in S must not falsely return matches if the API promises exact lookup.
7. Metadata, values, and verification keys/fingerprints belong to the same version.
~~~

### 17.2. Minimal Test Suite

**Build tests:**

- Single-key set: h(k) must be 0.
- Multiple distinct keys: every index 0..n − 1 appears exactly once.
- Duplicate keys in input: must specify deduplication or error before building.
- Empty set: specify behavior clearly; the Python class in Section 6 raises an error.
- Unicode keys with different representations: verify consistent canonicalization.

**Query tests:**

- Every valid key returns the right value.
- Unknown keys must not be mistaken for valid keys.
- Value `None` remains distinguishable from `NOT_FOUND`.
- Long keys are hashed and compared accurately.

**Mutation and versioning tests:**

- Editing a value while keeping S unchanged does not alter h outputs.
- Adding a new key via delta makes it queryable.
- Deleting a delta-only key removes it cleanly.
- Deleting a base key masks it properly without "reappearing."
- Deleting and re-adding a base key yields the new value.
- Rebuilding on a new snapshot produces a collision-free mapping and aligned payloads.
- Queries during version cutover never mix metadata from one version with values from another.

### 17.3. Why Testing Indices Alone Is Insufficient

If you only assert that each key gets a distinct index, the program can still **return wrong payloads** by reading from a stale values array. Always verify **full key–value pairs**, not just the index set.

### 17.4. Decision Checklist

1. **How stable is the key set?** Hours, months, or changing every second?
2. **Are queries guaranteed members or arbitrary keys?** Is exact membership verification required?
3. **Are indices exposed externally?** If so, use a separate stable ID mechanism.
4. **How much RAM do payloads and function descriptions take?** Is there enough RAM for building and holding two versions?
5. **Can builds run offline or in batches?** If not, consider dynamic structures.
6. **Are ordering, range queries, or prefix searches needed?** If so, a pure MPHF may not suffice.
7. **Can new versions be published atomically?** How will writes occurring during the build be replayed?

## 18. Self-Check

**Question 1.** Given S = {A, B, C}, h(A)=1, h(B)=3, h(C)=4 over range 0..4. Is this function perfect? Is it minimal?

**Question 2.** If S has n = 5 keys, what is the standard 0-based MPHF output range?

**Question 3.** Why does h(k) returning a valid index not prove k belongs to S?

**Question 4.** If h(cam)=2 and h(chuoi)=2, yet chuoi is not in S, does that violate perfect hashing on S?

**Question 5.** Besides MPHF metadata, name two types of data that may need to be stored to build an exact lookup dictionary.

**Question 6.** Why is trying multiple global seeds with `hash(seed,k) mod n` ineffective for large n?

**Question 7.** An MPHF has range 0..99 on 100 keys. Can it map 101 keys without collisions using the exact same function and range?

**Question 8.** After deleting a key, is the old h still injective on the remaining set? Is it guaranteed minimal?

**Question 9.** Does updating only the value of an existing key require rebuilding h?

**Question 10.** What can rebuilding an MPHF change for old keys? What must happen to the `values` array?

**Question 11.** Why does deleting base key B require a tombstone in the overlay even after removing B from `updates`?

**Question 12.** Why might deleting delta-only key D not require a tombstone?

**Question 13.** Why can an application that frequently looks up an immutable standard code table benefit from an MPHF?

**Question 14.** A system continuously adds and deletes accounts and cannot rebuild. Which alternative is suitable?

**Question 15.** Why must MPHF metadata and `values` be published as the same version?

**Question 16.** Which important input parameter can the statement "MPHF lookup is O(1)" overlook?

**Question 17.** Does an f-bit fingerprint guarantee absolute detection of every key outside S?

**Question 18.** When frequent ascending key iteration is required, which structure may be more suitable than a pure MPHF?

<details>
<summary>Answer Hints</summary>

1. **Perfect** because three keys get three distinct positions; **not minimal** over a five-slot range.
2. Positions **0, 1, 2, 3, 4**, each corresponding to exactly one key.
3. The guarantee applies only to **keys in S**; other keys can still receive an index in 0..n − 1.
4. **No**, because chuoi is not in the key set on which perfection was defined.
5. **Payloads** and **keys/fingerprints for membership verification**, alongside metadata/runtime overhead.
6. The collision-free probability is **n!/n^n** under uniform hashing, which is tiny when n is large.
7. **No**; 101 distinct keys in 100 slots must collide.
8. h remains **injective on the subset**; not guaranteed **minimal** on the new set.
9. **No**, provided the key set and evaluation rule of h stay unchanged.
10. **Positions of old keys can change**; payloads must be reassigned by **h_new(k)**.
11. Without masking, lookup falls through to base and finds the deleted record B again.
12. Because D is not in base; removing it from `updates` suffices to leave no live record.
13. One-time build cost is amortized across many lookups, and function metadata can be compact.
14. A **dynamic hash map** is a simple, commonly suitable choice.
15. Using h_new with old values can return **another key's value**.
16. **Key length L** and the cost of hashing/comparing bytes.
17. **No**; fingerprints can collide, causing false positives.
18. A **comparator-based balanced search tree** or **sorted key array** may be more suitable.

</details>

## Summary

**Perfect hashing** guarantees **no collisions on a known key set**; **minimal perfect hashing (MPHF)** assigns n distinct keys to exactly n slots 0..n − 1, forming a bijection on the key set. "Minimal" refers only to the **slot range**, not to minimum bit size for the function description; **a valid index h(k) also does not prove k belongs to the set**.

MPHF fits when **the key set is static, lookup volume is high, and offline build cost is acceptable**. When keys change, evaluate **rebuilding**, **overlaying with a dynamic hash table**, or switching to a **directly updatable structure**. Always manage membership verification, payloads, index changes after rebuilds, and cross-version consistency accurately; choose structures based on time, space, and invariants across the full data lifecycle.
