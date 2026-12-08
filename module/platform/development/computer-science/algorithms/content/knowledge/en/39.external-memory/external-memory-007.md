# Hash Partitioning When Data Does Not Fit in Memory

**Hash partitioning** is a technique for splitting a very large collection of records into **smaller partitions** based on a key. When the full dataset cannot fit in RAM, the algorithm reads the input in **blocks**, applies a hash function to route records into per-partition **output buffers**, flushes full buffers to disk files/partitions, and then processes each partition one at a time. The core idea is: **any two records with the same key must be routed to the same partition**, enabling many key-based operations to run on subsets rather than holding the entire dataset in memory simultaneously.

This lesson belongs to **External Memory** (*external-memory / out-of-core algorithms*). Two major applications are **grouping/aggregating by key** (*external hash aggregation / GROUP BY*) and **hash-based key joining** (*Grace hash join*). A solid implementation must account for **memory `M`**, **block size `B`**, **partition count `F`**, **read–write costs**, and **when to repartition or switch algorithms because a partition is still too large**.

This is **not** a promise that after a single partitioning pass, every partition is guaranteed to fit in RAM. Key distribution, heavy duplicate keys (*skew / heavy hitters*), the hash function, and buffer budgets can make a partition larger than expected. Proper engineering must **detect** this condition and provide a continuation plan, such as repartitioning with a fresh hash function, handling heavy keys separately, or falling back to external sorting.

This lesson includes block-by-block examples, invariant proofs, I/O analysis, counterexample scenarios, and a standalone **Java 17+ program** simulating a block device, aggregation, and joins. The code cross-checks results against `TreeMap` and nested loops, runs randomized tests, and detects over-budget partitions rather than pretending to solve them.

## 1. Data Model and Two-Level Memory

We use a two-level I/O model:

```text
N = number of input records.
M = maximum records that fit in RAM allocated to the algorithm.
B = fixed number of records in one data transfer block.
F = number of output partitions opened in one partitioning pass.
```

Typically:

```text
N >> M >= B.
```

One block transfer `readBlock` reads up to B consecutive records from external memory into RAM; `writeBlock` writes one block from RAM out to the device/file. In the simple model, **I/O cost = block reads + block writes**. Operations on records already in RAM are not directly counted as I/O.

**If records have variable lengths**, convert capacities to bytes and estimate average record counts or use actual page layouts. Notation M and B below assumes fixed-size records and an appropriately budgeted metadata allowance.

### 1.1. Why Is a Regular Hash Map Insufficient?

To compute:

```text
SELECT key, SUM(value)
FROM huge_table
GROUP BY key;
```

the in-RAM approach is:

```text
Map<Key,Long> sums
for each record:
    sums[key] += value
```

If there are too many **distinct keys**, the entire hash table exceeds RAM. For an equi-join:

```text
SELECT ...
FROM R JOIN S ON R.key = S.key;
```

an in-RAM hash join typically retains the build side (e.g., R) in RAM. If R exceeds M, building one global hash table is infeasible. Both cases call for organizing I/O via **key partitioning**.

### 1.2. Do Not Confuse "Record Count" with "Distinct Key Count"

Grouping and joining have two different memory criteria:

- **GROUP BY key:** when reading a partition, the hash table needs only **one entry per distinct key** holding the accumulated sum. A partition containing one million records of a single key can be aggregated with one tiny counter.
- **General hash join:** the build table generally must retain **every build-side record**, because records sharing a key carry different payloads and all participate in join output. A partition with one million records of the same key can still be too large.

Thus "`partition.size > M` means no operation can proceed" is too sweeping a claim. What must be checked is whether **the specific operator's processing state** fits in memory.

## 2. Core Invariant: Equal Keys → Same Partition

Choose a deterministic hash function `h(key)` and partition count F. Assign:

```text
partition(key) = h(key) mod F
```

or use another mapping into `0,1,...,F−1`.

Each record `(key,payload)` goes to partition:

```text
P[partition(key)].
```

Mandatory requirement:

```text
key(a) == key(b)
    => partition(key(a)) == partition(key(b)).
```

The converse is not required. **Different keys may land in the same partition** due to hash collisions; they are simply distinguished again during in-partition processing.

### 2.1. Hand-Traceable Example

Take `F=3`, illustrated with:

```text
partition(k) = floorMod(k,3)
```

Stream:

```text
(7,A), (3,B), (4,C), (7,D), (8,E), (3,F),
(10,G), (2,H), (4,I).
```

Result:

| Partition | Emitted records in order |
| --- | --- |
| P0 | `(3,B)`, `(3,F)` |
| P1 | `(7,A)`, `(4,C)`, `(7,D)`, `(10,G)`, `(4,I)` |
| P2 | `(8,E)`, `(2,H)` |

Key 7 always lands in P1, and key 3 always lands in P0. Keys 7, 4, and 10 **share P1 despite being unequal**; the GROUP BY phase must inspect actual keys inside P1 rather than treating all of P1 as one group.

In Java, `%` on negative integers preserves the dividend's sign; `-1 % 3` equals −1, which is not a valid bucket. For direct modulo, use `Math.floorMod(key,F)` or a hash mapper reduced to `[0,F)`.

### 2.2. Partitioning Is Not Sorting

After partitioning, records inside a partition are **not necessarily sorted by key**. Hash partitioning guarantees only **key co-location**. If the result requires:

```text
ORDER BY key
```

you must sort afterward or use a different structure. If only `SUM(value) GROUP BY key` is needed, per-partition hash aggregation suffices. A partition receiving no keys is empty and needs no output block writes.

### 2.3. Hash Quality Matters, Yet Does Not Alter Correctness

As long as equal keys map consistently, group/join results remain correct **even with imbalanced partitions**—provided the system handles oversized partitions properly. A poor hash may pile most records into one partition, slowing execution or exceeding RAM; that is a **resource/performance** issue, not an inherent correctness failure from collisions.

For a two-input join, using the **exact same partition function** for both R and S is required so equal keys land in the same partition index. Using different seeds/salts on the two sides can miss matching pairs.

## 3. Input Buffer and Output Buffers

Do not issue a small write every time one record is read and hashed. Instead, allocate:

```text
1 input buffer holding B records
F output buffers, each holding B records.
```

Memory for these blocks is approximately:

```text
M_buffers = (F+1)*B.
```

Feasibility condition for this basic layout:

```text
(F+1)*B <= M

=> F <= floor(M/B)-1.
```

This is an **ideal upper bound counting only block buffers**. Real systems must reserve additional RAM for hash state, metadata, Java objects, partition tables, queues, filesystem overhead, and temporary structures. Effective fan-in/fan-out may therefore be lower.

### 3.1. Pseudocode for One Partitioning Pass

```text
PARTITION(input, F, B, hash):
    allocate one B-record input page
    allocate F output pages of B records
    open/create F logical output partitions

    while an input page exists:
        read next input page from disk

        for each valid record in input page:
            p = hash(record.key) mod F
            append record to outputBuffer[p]

            if outputBuffer[p] contains B records:
                write complete output page to partition[p]
                clear outputBuffer[p]

    for p=0..F-1:
        if outputBuffer[p] is not empty:
            write its final partial page
            clear outputBuffer[p]
```

**Every record is emitted once** to one bucket. Buffers coalesce B record writes into one block write, while each partition's final page may be partial.

### 3.2. Example: N=20, B=4, M=20, F=4

```text
Input records N=20.
B=4 records/block.
M=20 records.
F=4 partitions.

Input buffer: 4 records.
Output buffers: 4 * 4 = 16 records.
Total buffers = 20 = M.
```

Suppose after hashing, the four partitions hold:

```text
P0 = 4 records
P1 = 4 records
P2 = 2 records
P3 = 10 records.
```

Input blocks read:

```text
Q_read = ceil(20/4)=5.
```

Output blocks written:

```text
Q_write =
    ceil(4/4) + ceil(4/4) +
    ceil(2/4) + ceil(10/4)

  = 1+1+1+3 = 6.
```

Thus:

```text
Partition pass = 5 reads + 6 writes = 11 I/Os.
```

A hasty analysis writing `2*N/B = 10` and claiming **exactly 10** I/Os misses **partial trailing pages**. Asymptotically:

```text
Q_partition = O(N/B + F)
```

since F partitions can each have a partial trailing output page; more precisely, input reads are `ceil(N/B)` and writes are `SUM_i ceil(N_i/B)`. When partitions are sizable and trailing pages are mostly full, writes approach `N/B`; with many sparse partitions, the `+F` term is non-negligible in detailed accounting.

### 3.3. Why Not Make F Arbitrarily Large?

Large F shrinks average records per partition, yet demands F output buffers and introduces more partial trailing pages. Too large an F can also create excessive files/handles, incurring metadata, flush, open/close overhead, and hitting OS limits.

**Optimizing F does not mean picking the largest possible value**; it requires balancing RAM, partition sizes, pass counts, overhead, and skew. A system can partition across multiple levels or keep fewer open writers than logical partitions, in which case buffer, eviction, and interleaved write costs must be recalculated.

## 4. Predicting Partition Sizes and Why Estimates Often Fail

If keys distribute fairly evenly across F buckets, average size is:

```text
N_i ≈ N/F.
```

To process each partition in RAM under working budget M_work, a preliminary choice is:

```text
N/F <= M_work

=> F >= ceil(N/M_work).
```

Combining with the buffer constraint:

```text
ceil(N/M_work) <= F <= floor(M/B)-1.
```

If no F satisfies both inequalities simultaneously, **one partitioning pass is insufficient** with that configuration: **multiple passes** are needed, keeping partitions on disk and repartitioning oversized ones, or switching to another plan.

### 4.1. "Fits on Average" Does Not Prove "Every Bucket Fits"

Even if `N/F < M_work`, a single bucket can exceed M_work. Uniformity **in expectation** is not a worst-case bound on the largest bucket. Consider:

- Input key distribution;
- Number of duplicate-key records;
- Hash quality and independence across passes;
- Modulo bias;
- Partition count and tail bounds if probabilistic bounds are desired;
- In-RAM build/aggregation table overhead.

**Never proceed to build an over-budget hash table simply because N/F predicts a small average.** Inspecting actual partition sizes or using bounded spilling is mandatory.

### 4.2. Large-Dataset Example

Given:

```text
N = 1,000,000 records
M =   100,000 records RAM
B =     1,000 records/block.
```

RAM frames:

```text
M/B = 100 frames.
```

Allocating one input page and F output pages yields:

```text
F <= 99.
```

With F=20, the average partition size assuming uniform hashing is roughly:

```text
N/F = 50,000 records.
```

If the next phase has 80,000 record slots of free RAM for a build table, buckets fit **on average**. Yet if one heavy key has 400,000 records, its bucket contains at least 400,000 records and **cannot fit** an 80,000-record build table.

Even at F=99, the average drops to roughly 10,101 records/bucket, yet still cannot shrink the 400,000 **equal-key** records: equal keys must co-locate in the same partition. This is a structural limit, not a bad seed choice.

## 5. Application 1: Out-of-Memory GROUP BY

Compute:

```text
SELECT key, SUM(weight)
FROM records
GROUP BY key;
```

A two-phase plan:

**Partition phase:**

1. Scan the record stream block-by-block.
2. Hash by `key`.
3. Write records sharing a bucket to the same partition file.
4. No need to keep the global group table in RAM.

**Aggregate phase:**

1. Open one partition at a time for sequential reading.
2. Build a `Map<Key,Sum>` in RAM solely for that partition.
3. Accumulate each record's value.
4. Emit/stream the grouped results to output, release the Map, and move to the next partition.

### 5.1. GROUP BY Correctness Invariant

For every key x:

```text
G(x) =
  SUM_{record r in input, r.key=x} r.weight.
```

Hashing guarantees all records with `key=x` land in the same P_i. When `aggregate(P_i)` reads every record and sums accurately, it computes exact G(x); other partitions lack `key=x` and contribute nothing. Combining outputs across all partitions neither drops nor duplicates groups.

**Handle collisions:** if distinct keys x and y share P_i, the local `Map` must key by the **actual key**, never the partition index, keeping both groups separate.

### 5.2. Many Records in One Bucket Yet Few Distinct Keys

Consider:

```text
100,000 records:
  every record has key=5, weight=1.
```

The bucket has 100,000 records; if `M=20,000`, **the whole bucket does not fit in RAM**. Yet GROUP BY `key=5` needs only one counter:

```text
Map[5]=100000.
```

We can **stream** through the bucket without retaining all records. Hence the true constraint is whether **distinct group entries and Map overhead** fit in RAM, not necessarily the bucket's raw record count.

In the Java program, a bucket of **100 equal-key records** still aggregates successfully under a budget of **one group**, even when simulated M is only 20 records.

### 5.3. Too Many Distinct Keys in One Bucket

If a partition contains too many **distinct keys** for the local group table to fit in RAM, options include:

- **Repartition** that partition using a different hash function and at least one more I/O pass;
- Use **external sort/grouping** to bring equal keys together;
- Use **hybrid aggregation** that pre-aggregates in buffers and spills;
- Use range-partitioned aggregation if appropriate.

The Java program deliberately **throws an error stating "recursive rehash or sort-based grouping"** when distinct keys exceed the budget. This is **spill detection**, not a full recursive solver. Production systems must wire a continuation branch to finish accurately, never treating the error as empty data or dropping groups.

### 5.4. GROUP BY SUM Can Pre-Combine Locally

Because `SUM` is associative (watching for overflow/numeric types), records sharing a key can be pre-summed **in memory prior to flushing**, shrinking intermediate data written. However, `AVG` needs both sum and count, `COUNT(DISTINCT)` needs different state, and `MEDIAN` cannot simply sum partials. Never assume every aggregate is combinable like `SUM`.

If keys are strings or tuples, apply consistent equality/hashing rules; if `NULL` exists, specify grouping semantics per the target DBMS.

## 6. Application 2: Grace Hash Join

Given two relations R and S, compute:

```text
R JOIN S ON R.key = S.key.
```

When the build side (usually the smaller relation) exceeds RAM, a classic algorithm is **Grace hash join**.

### 6.1. Phase 1: Partition Both Inputs

Use the **exact same partition function**:

```text
p = h(key) mod F.
```

Scan R, writing:

```text
R_0, R_1, ..., R_(F-1).
```

Scan S, writing:

```text
S_0, S_1, ..., S_(F-1).
```

For matching keys:

```text
r.key=s.key
    => r goes to R_i and s goes to S_i
       for the same i.
```

Hence we only need to join matching pairs `(R_i,S_i)`; cross pairs `(R_i,S_j)` with i≠j **cannot** contain equal keys when hashing is consistent.

### 6.2. Phase 2: Build and Probe Each Partition Pair

For each i:

1. Read build side `R_i` and build an in-RAM hash table.
2. Read each record of `S_i`.
3. Look up matching `R_i` records and emit every result pair.
4. Free partition i's RAM before moving to i+1.

If `R_i` has duplicate keys, store a **list of records/payloads**, not just key counts—unless the problem only asks for **join pair count**.

### 6.3. Example with Duplicate Keys

Suppose:

```text
R has key=1 appearing 3 times.
S has key=1 appearing 3 times.
```

An equi-join on `key` emits:

```text
3 * 3 = 9
```

pairs from `key=1`, because **each R record pairs with every S record having the same key**. If other keys contribute 4 pairs, total join cardinality is 13.

In the sample code, one solver counts matching pairs only:

```text
countR[key] = number of build records with that key.
joinPairs += countR[s.key] for each probed record s.
```

This computes **exact pair count** without **storing all payloads or materializing join output**. To emit real `(r,s)` pairs, retain build records and write output, which can be massive.

### 6.4. I/O Cost of Single-Pass Grace Hash Join

Let:

```text
N_R = record count of R.
N_S = record count of S.
B   = records/block.
```

With well-balanced partitions, sufficient buffers, and ignoring trailing pages and overhead:

```text
Partition phase for R and S:
  reads  ≈ (N_R+N_S)/B
  writes ≈ (N_R+N_S)/B.

Build/probe phase:
  reads  ≈ (N_R+N_S)/B.

Total (excluding output writes):
  ≈ 3*(N_R+N_S)/B block I/Os.
```

If the join output has `Z` records/pairs that must be **written to external memory**, add roughly:

```text
ceil(Z/B) output block writes,
```

plus serialization/overhead. `Z` can vastly exceed `N_R+N_S`; for instance, one shared key appearing r times in R and s times in S yields `r*s` rows from that key alone.

**Important:** Never treat `3*(N_R+N_S)/B` as an exact guarantee for every hash join, since partial pages, skew requiring repartitioning/fallbacks, and output write costs apply. It is the baseline analysis for a **single valid partitioning pass**.

### 6.5. What If One Build Side Exceeds RAM?

Before building `R_i`, check the actual budget after reserving probe/output buffers and metadata. If `R_i` is too large:

- Repartition `(R_i,S_i)` using the **exact same fresh hash function on both sides**;
- Swap build and probe roles if `S_i` is smaller and fits in RAM;
- Fall back to sort-merge join or block nested-loop with accounted costs;
- Handle heavy keys specially to avoid infinite recursion.

Never silently keep `R_i` in an over-budget `HashMap` and claim it is out-of-core.

## 7. Multi-Pass Repartitioning and Hashing Limits

One pass may be insufficient if `N/F > M_work` or due to skew. We can layer passes:

```text
depth=0: hash h0(key), create F partitions.
depth=1: for oversized buckets, apply fresh hash h1(key).
depth=2: if still oversized, apply fresh hash h2(key).
...
```

**Never reuse the exact same hash and bucket modulus at every depth**: an oversized bucket would simply re-route into one oversized bucket again, making zero progress. Using a differently salted hash at each level reshuffles **distinct keys** and breaks up collisions.

### 7.1. Estimating Partition Depth

In an ideal model distributing keys evenly across F buckets per pass, after d passes the average bucket size is roughly:

```text
N / F^d.
```

Requiring average size ≤ M_work:

```text
N / F^d <= M_work

=> d >= log_F(N/M_work).
```

Counting reads+writes per pass on active buckets gives the intuitive form:

```text
O((N/B) * (1 + log_F(N/M_work)))
```

under good balance when subsets traverse the corresponding depth. This is an **assumption-dependent estimate**, not an unconditional worst-case guarantee under adversarial data or heavy equal keys.

### 7.2. Progress Checks Are Mandatory

A safe recursive solver must measure/track:

```text
largest child size,
number of distinct keys,
available memory for next phase.
```

If bucket size **fails to shrink substantially** after repartitioning, switch strategies. Possible causes:

- Too many records sharing **one identical key**;
- Distinct keys colliding again under the new hash;
- Partition count chosen too small;
- Poor hash distribution on real data;
- Heavy buffer/metadata consumption leaving very little processing budget.

Enforcing a **depth cap** and explicit fallback prevents endless repartition loops.

### 7.3. Heavy Keys Cannot Be Split by Pure `hash(key)`

If every record has `key=5`, then for any hash function depending solely on `key`:

```text
h(5) = the exact same bucket for all records.
```

Changing salts still places every `key=5` record into one bucket at **every level**, so 100,000 equal-key records cannot be split across partitions **under pure key-based partitioning**. Options:

- GROUP BY: stream through the bucket accumulating one counter for `key=5`;
- Hash join: handle heavy keys specially, e.g., chunking payloads for block/nested-loop or sort-merge joining;
- Secondary-key/salted splitting, provided **join reconstruction logic is redesigned** so cross-products are not dropped;
- For statistical aggregates, use associative partial aggregations.

Key takeaway: **skew is not merely a matter of picking a more random hash**. The co-location requirement imposes a real structural bound, especially on r×s join outputs.

## 8. Distinguishing Record Size, Hash Table Size, and Metadata

Having:

```text
M=100000 "record slots"
```

does not mean a build hash table holds 100,000 actual records. A hash table incurs:

- Bucket arrays and entry pointers;
- Keys and payloads;
- Load factor slack;
- Object headers, alignment, and GC overhead on the JVM;
- Probe/output buffers;
- Iterators and page descriptors;
- Indexing/key-extraction structures.

Budget in bytes:

```text
M_build_bytes =
    M_total_bytes - inputBuffers - outputBuffers
    - metadata - reserve.
```

The RAM-fit condition must be:

```text
estimatedBuildMemory(R_i) <= M_build_bytes.
```

For GROUP BY, estimate from **distinct key count and per-aggregate entry size**. For join, estimate from **build records/payloads**, optionally picking the smaller side as build **per partition** if the algorithm allows.

### 8.1. Aligning B and F in Bytes

In real files, B is usually a **page size in bytes**; one record may span multiple bytes. If records do not divide evenly into B records per page, use record-based `N/B` only for illustration and convert in implementation to:

```text
pages ≈ ceil(totalBytes / pageBytes).
```

With compression, variable-length records, or columnar formats, physical I/O depends further on page packing and compression ratios.

## 9. Hash Selection and Equality Consistency

A partition hash function must be:

1. **Deterministic**: identical keys always map to the same partition for fixed salt and F.
2. **Compatible with equality**: any two keys considered equal for grouping/joining must hash to the same bucket. For instance, case-insensitive string equality with case-sensitive hashing is incompatible.
3. **Well-distributed** on real data.
4. **Consistent across streams/shards** of a join.
5. **Recorded with version/salt in metadata** when partitions persist on disk so reloads and recovery match.

### 9.1. Mixing and Modulo

The Java demo uses a **salted 64-bit mixer** followed by:

```text
unsignedHash % F.
```

It handles negative integer keys cleanly and produces repeatable test runs. It is a **deterministic mixer for simulation**, **not** a proof of full hash independence, not a cryptographic hash, and offers no defense against adversarial keys chosen after observing the salt.

When deriving probabilistic bucket-size bounds, state **hash distribution and key independence assumptions** and apply appropriate tail bounds. A fixed seed gives QA reproducibility, not proof of ideal random distribution.

### 9.2. NULL, Collation, and Composite Keys

In SQL joins, `NULL = NULL` typically does not evaluate to TRUE like normal equality, whereas `GROUP BY` often groups all NULLs together. Never apply the same implicit hash/equality rule to both when semantics differ. For composite keys `(a,b)`, serialization and normalization must be consistent across timezone, collation, Unicode normalization, delimiters, and NULL markers.

## 10. Correctness of Partitioning and Subsequent Phases

### 10.1. Emit-Once Invariant

At every moment during the input scan, each read record is in one of two states:

- Sitting in the **output buffer** for its key's bucket;
- Or already **flushed** to that bucket's file.

Each record is appended once, and each buffer clears upon flushing. Thus after reading the entire input and flushing final buffers:

```text
Multiset(input)
  == multiset(P0) union ... union multiset(P(F-1)).
```

**No dropped records, no duplicated records**, provided crashes/writes are handled properly. Equal-key records hash identically and land in the same P_i.

### 10.2. GROUP BY Correctness

For any key x, co-location puts every record with `key=x` in a single P_i. Summing weights in P_i with exact arithmetic yields G(x), while all other partitions contain no `key=x`. Thus the union of local group tables equals the exact global grouping.

When **two distinct keys land in the same P_i**, the local `Map` separates them by actual key. Partitioning never replaces equality checks.

### 10.3. Equi-Join Correctness

For every matching pair `(r,s)` with `r.key=s.key`, consistent hashing places them in the same `(R_i,S_i)`. Local joining checks all pairs in that partition pair, so no match is missed.

Conversely, every emitted pair is verified against exact key equality, so no false pairs are emitted. Each record belongs to one partition, so each matching pair occurs in at most one i and is never duplicated by partitioning. **If original inputs contain duplicate rows with identical values, bag-semantics joins legitimately emit multiple identical output rows**—that is valid bag output, not a partitioning duplicate bug.

### 10.4. Different-Salt Counterexample

Suppose `R.key=42`, `S.key=42`. If R uses hash/salt A routing 42 to P0 while S uses hash/salt B routing 42 to P3, joining only matching `(R_i,S_i)` pairs **never compares** these two records and returns missing results.

**Checking actual keys inside buckets later cannot fix this**, because the equal-key records were separated into non-matching partitions. Using the same partition function is a correctness prerequisite, not merely an optimization.

## 11. I/O Cost: Writing the Formulas Properly

Given N total records, F partitions, and actual partition sizes `N_i` with `SUM_i N_i=N`, block input reads and full/trailing output page flushes give:

```text
Q_read = ceil(N/B).

Q_write = SUM_{i=0..F-1} ceil(N_i/B).

Q_partition = Q_read + Q_write.
```

For large N and moderate F:

```text
Q_partition ≈ 2N/B + O(F).
```

During the subsequent processing pass over partitions:

```text
Q_read_processing
    = SUM_i ceil(N_i/B)
```

when each partition is read sequentially once. For GROUP BY, add **writing grouped outputs**; for join, add **writing Z result pairs**; for recursive spills, add all extra read/write passes.

### 11.1. Why Is There an `O(F)` Term for Trailing Pages?

Each partition has at most one partial trailing block. Across F partitions, up to F output blocks incur slack. Never count a 1-record bucket write as "1/B writes"; if the device writes pages, a full page write occurs.

In the simulator, input N=20, B=4 yields bucket sizes `[4,4,2,10]`:

```text
Reads  = 5.
Writes = 1+1+1+3 = 6.
```

The grouping pass re-reads each bucket:

```text
GroupReads = 6.
```

Simulated total for partitioning + reading groups:

```text
5+6+6 = 17 logical I/Os,
```

**excluding writing GROUP BY outputs**.

### 11.2. Join I/O with Massive Outputs

If R has 10,000 `key=x` records and S has 10,000 `key=x` records, x alone produces:

```text
Z_x = 10,000 * 10,000 = 100,000,000 output rows.
```

No join algorithm can **physically materialize** 100 million output rows in fewer blocks than needed to store them. Evaluating input I/O while ignoring **output size** is misleading.

If only **`COUNT(*)` of the join** is needed, group counts and multiplication avoid materializing 100 million rows. That is a **different output problem** from returning all rows.

### 11.3. When One Scan Suffices

If all distinct groups or the build side already fits in RAM, a single direct scan can process without **spilling partitions to disk**, saving I/O. External partitioning is a tool to **meet memory budgets**, not something to force when unneeded.

### 11.4. CPU Complexity

One partitioning pass also performs:

```text
O(N) hash evaluations and buffer appends
```

assuming O(1) per-record processing. Grouping adds expected hash-table work, join adds build/probe work, and sort fallbacks add CPU comparisons. Present **I/O complexity** and **CPU complexity** separately; reducing I/O via compression or heavier hashing may spend extra CPU.

## 12. Skew Handling and Oversized Partition Strategies

| Situation | Impact | Appropriate approach |
| --- | --- | --- |
| Uniform keys, every bucket fits | One partition pass suffices | Partition then group/join per bucket |
| Bucket oversized due to many distinct keys | Local table exceeds RAM | Rehash bucket with fresh salt, multi-pass |
| One heavy key, GROUP BY SUM | Bucket has many rows, few groups | Stream and accumulate per-key counter |
| One heavy key, hash join | Build rows huge, output may be r×s | Skew-aware join, block nested-loop, sort-merge/chunking |
| F too large causing many partial pages | Extra writes and metadata overhead | Reduce F, batch buffers, multi-level partitioning |
| Incompatible hash/equality | Wrong join/group output | Normalize keys, share partition function |
| M too small for F input/output buffers | Cannot keep enough frames open | Reduce F or switch algorithms |
| Buckets fail to shrink on repartition | Endless I/O without progress | Detect progress, switch to fallback |

### 12.1. Repartitioning Is Not a Universal Cure

An unsafe pattern:

```text
if bucket.size > M:
    repartition(bucket, new hash)
    recursively repeat forever
```

If a bucket consists purely of records with the same key, its size **never shrinks**. Sound designs cap depth or detect `maxChildSize >= parentSize` across passes, then dispatch by operator semantics. Group `SUM` can stream with a single counter; heavy equi-joins must probe/chunk appropriately.

### 12.2. Choosing Build Side Per Partition

For a pair `(R_i,S_i)`, if `R_i` is large while `S_i` is smaller and fits in RAM, **swap the build side** to save memory. This preserves equality-join correctness when output formatting handles the swap. For outer joins, null-preservation and ordering semantics require separate care rather than swapping blindly like an inner join.

### 12.3. Continuously Updating Streams

Static partition files work well for batch jobs. For unbounded streams, systems must manage writer buffers, checkpoints, partition closing, watermarks/windows, and crash recovery. Mutating open partition files can introduce random writes; plan append/log or compaction structures instead. These lie outside the finite-input single-pass model.

## 13. Java 17+ Demonstration Program

**File: `ExternalHashPartitionDemo.java`.**

To run self-contained tests **without writing files outside the workspace**, the program uses `VirtualDisk` backed by Java lists/arrays, yet forces all input reads through `readBlock`, allocates **one input page and F output pages** inside `partition`, and increments I/O counters per page read/written. The `diskBuckets` lists stand in for **external partition files** in the simulator only; everything remains in JVM heap for verification.

**Never** claim this demo processes terabytes in fixed RAM: it is an **I/O cost and invariant simulator**, not a real storage engine. For real storage, replace `VirtualDisk` and bucket lists with `FileChannel`/file page buffers, handling I/O errors, open-file limits, partial blocks, and durability.

The program includes:

1. **Buffered partitioner**: `partition()` reads from `VirtualDisk`, rejects `(F+1)*B > M`, writes buckets in B-record blocks plus partial final blocks.
2. **Exact GROUP BY**: `groupPartitions()` reads each partition, aggregates in a temporary per-key `HashMap`, and merges into `TreeMap`; if distinct keys in a partition exceed the configured budget, it explicitly reports needing **recursive rehash or sort-based grouping** instead of silently exceeding RAM.
3. **Grace hash join cardinality**: `joinCardinality()` requires matching F, B, and salt on both partitioned inputs; rejects build buckets exceeding budget, and counts exact matching pairs without materializing all output rows.
4. **Independent oracles**: `exactGroups()` computes group sums directly on small data; `exactJoinCount()` uses nested loops over R×S.
5. **QA**: 300 random GROUP BY streams verifying partitioning and I/O counts; 400 random joins verified against the oracle; a 100-record single-key skew test showing GROUP BY succeeds while join build spill is detected; and rejection of mismatched salts.

### 13.1. Complete Java Code

```java
import java.util.*;

public class ExternalHashPartitionDemo {
    record Row(int key, long weight) {}

    static final class VirtualDisk {
        final List<Row> rows;
        final int blockSize;
        long blockReads;

        VirtualDisk(List<Row> rows, int blockSize) {
            if (blockSize <= 0) throw new IllegalArgumentException("B <= 0");
            this.rows = List.copyOf(Objects.requireNonNull(rows));
            this.blockSize = blockSize;
        }

        int blockCount() {
            return (int) ((rows.size() + (long) blockSize - 1) / blockSize);
        }

        List<Row> readBlock(int index) {
            if (index < 0 || index >= blockCount())
                throw new IndexOutOfBoundsException("invalid block");
            blockReads++;
            int from = index * blockSize;
            return rows.subList(
                    from, Math.min(from + blockSize, rows.size()));
        }
    }

    record Partitioned(
            int fanOut, int blockSize, long salt,
            List<List<Row>> buckets, long reads, long writes,
            int maxBufferRecords) {
        int size() {
            int sum = 0;
            for (List<Row> bucket : buckets) sum += bucket.size();
            return sum;
        }

        int largestBucket() {
            int best = 0;
            for (List<Row> bucket : buckets)
                best = Math.max(best, bucket.size());
            return best;
        }
    }

    // A deterministic mixer is used for repeatable tests.
    // It is not a proof of fully independent random hashing.
    static int bucket(int key, long salt, int fanOut) {
        if (fanOut <= 0) throw new IllegalArgumentException("fanOut <= 0");
        long x = ((long) key ^ salt) + 0x9E3779B97F4A7C15L;
        x = (x ^ (x >>> 30)) * 0xBF58476D1CE4E5B9L;
        x = (x ^ (x >>> 27)) * 0x94D049BB133111EBL;
        x ^= x >>> 31;
        return (int) Long.remainderUnsigned(x, fanOut);
    }

    // One input block plus fanOut output blocks of B records.
    // The bucket lists stand in for external files: they are
    // stored in Java heap ONLY to make the simulator testable.
    static Partitioned partition(
            VirtualDisk source, int memoryRecords,
            int fanOut, long salt) {
        Objects.requireNonNull(source);
        int b = source.blockSize;
        if (fanOut < 1
                || (long) (fanOut + 1) * b > memoryRecords) {
            throw new IllegalArgumentException(
                    "Need (fanOut+1)*B <= M");
        }

        List<List<Row>> diskBuckets = new ArrayList<>();
        for (int p = 0; p < fanOut; p++) {
            diskBuckets.add(new ArrayList<>());
        }
        Row[][] outputBuffers = new Row[fanOut][b];
        int[] used = new int[fanOut];
        long writes = 0;

        for (int inputBlock = 0;
                inputBlock < source.blockCount(); inputBlock++) {
            for (Row row : source.readBlock(inputBlock)) {
                Objects.requireNonNull(row);
                if (row.weight() < 0)
                    throw new IllegalArgumentException(
                            "Negative weight not supported in demo");
                int p = bucket(row.key(), salt, fanOut);
                outputBuffers[p][used[p]++] = row;
                if (used[p] == b) {
                    for (int j = 0; j < b; j++)
                        diskBuckets.get(p).add(outputBuffers[p][j]);
                    Arrays.fill(outputBuffers[p], null);
                    used[p] = 0;
                    writes++;
                }
            }
        }
        for (int p = 0; p < fanOut; p++) {
            if (used[p] > 0) {
                for (int j = 0; j < used[p]; j++)
                    diskBuckets.get(p).add(outputBuffers[p][j]);
                Arrays.fill(outputBuffers[p], null);
                used[p] = 0;
                writes++; // partial final page still costs one I/O
            }
        }
        List<List<Row>> result = new ArrayList<>();
        for (List<Row> each : diskBuckets) {
            result.add(List.copyOf(each));
        }
        return new Partitioned(
                fanOut, b, salt, List.copyOf(result),
                source.blockReads, writes, (fanOut + 1) * b);
    }

    static int blocks(int n, int b) {
        return (n + b - 1) / b;
    }

    static long expectedPartitionWrites(Partitioned p) {
        long sum = 0;
        for (List<Row> each : p.buckets()) {
            sum += blocks(each.size(), p.blockSize());
        }
        return sum;
    }

    static Map<Integer, Long> exactGroups(List<Row> rows) {
        Map<Integer, Long> result = new TreeMap<>();
        for (Row row : rows) {
            result.merge(row.key(), row.weight(), Math::addExact);
        }
        return result;
    }

    record GroupResult(Map<Integer, Long> groups,
                       long readBlocks, int largestDistinctKeys) {}

    // Read each partition sequentially and aggregate in RAM.
    // If a partition has too many DISTINCT keys, fail explicitly
    // rather than pretending the hash table fits M.
    static GroupResult groupPartitions(
            Partitioned p, int maxDistinctKeysInMemory) {
        if (maxDistinctKeysInMemory < 1)
            throw new IllegalArgumentException("max groups < 1");
        Map<Integer, Long> global = new TreeMap<>();
        long reads = 0;
        int largestDistinct = 0;

        for (List<Row> diskBucket : p.buckets()) {
            Map<Integer, Long> local = new HashMap<>();
            for (int begin = 0; begin < diskBucket.size();
                    begin += p.blockSize()) {
                reads++; // one page read
                int end = Math.min(
                        begin + p.blockSize(), diskBucket.size());
                for (int j = begin; j < end; j++) {
                    Row row = diskBucket.get(j);
                    if (!local.containsKey(row.key())
                            && local.size() == maxDistinctKeysInMemory) {
                        throw new IllegalStateException(
                                "Partition needs recursive rehash or "
                                + "sort-based grouping");
                    }
                    local.merge(row.key(), row.weight(), Math::addExact);
                }
            }
            largestDistinct = Math.max(largestDistinct, local.size());
            for (Map.Entry<Integer, Long> e : local.entrySet()) {
                if (global.put(e.getKey(), e.getValue()) != null)
                    throw new AssertionError(
                            "Equal keys were split across partitions");
            }
        }
        return new GroupResult(
                Collections.unmodifiableMap(global),
                reads, largestDistinct);
    }

    record JoinResult(long matchingPairs, long readBlocks) {}

    // Count join rows, WITHOUT materializing them.
    // Each build-side bucket must fit the explicit row budget.
    static JoinResult joinCardinality(
            Partitioned left, Partitioned right,
            int maxBuildRowsInMemory) {
        if (maxBuildRowsInMemory <= 0)
            throw new IllegalArgumentException("bad build memory");
        if (left.fanOut() != right.fanOut()
                || left.blockSize() != right.blockSize()
                || left.salt() != right.salt()) {
            throw new IllegalArgumentException(
                    "Join requires identical partition functions");
        }
        long pairs = 0, reads = 0;
        for (int p = 0; p < left.fanOut(); p++) {
            List<Row> build = left.buckets().get(p);
            List<Row> probe = right.buckets().get(p);
            if (build.size() > maxBuildRowsInMemory) {
                throw new IllegalStateException(
                        "Build bucket exceeds RAM; repartition or "
                        + "use sort-merge / skew-aware join");
            }
            reads += blocks(build.size(), left.blockSize());
            reads += blocks(probe.size(), left.blockSize());

            Map<Integer, Long> count = new HashMap<>();
            for (Row row : build)
                count.merge(row.key(), 1L, Math::addExact);
            for (Row row : probe) {
                pairs = Math.addExact(
                        pairs, count.getOrDefault(row.key(), 0L));
            }
        }
        return new JoinResult(pairs, reads);
    }

    static long exactJoinCount(List<Row> left, List<Row> right) {
        long matches = 0;
        for (Row a : left) {
            for (Row b : right) {
                if (a.key() == b.key()) matches++;
            }
        }
        return matches;
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static void example() {
        final int B = 4, M = 20, F = 4;
        final long SALT = 20261110L;
        List<Row> rows = List.of(
                new Row(7, 2), new Row(2, 5),
                new Row(-3, 1), new Row(7, 3),
                new Row(18, 4), new Row(2, 1),
                new Row(42, 2), new Row(-3, 8),
                new Row(7, 4), new Row(18, 2),
                new Row(2, 6), new Row(42, 1),
                new Row(5, 9), new Row(5, 1),
                new Row(18, 1), new Row(42, 2),
                new Row(7, 1), new Row(2, 2),
                new Row(5, 2), new Row(18, 3)
        );
        Partitioned p = partition(
                new VirtualDisk(rows, B), M, F, SALT);
        GroupResult grouped = groupPartitions(p, 6);
        check(p.size() == rows.size()
                && grouped.groups().equals(exactGroups(rows)),
                "Group-by lost or duplicated input records");
        check(p.reads() == blocks(rows.size(), B)
                && p.writes() == expectedPartitionWrites(p)
                && grouped.readBlocks() == p.writes(),
                "Wrong partition/read transfer count");
        System.out.println(
                "Config: N=" + rows.size() + ", M=" + M
                + ", B=" + B + ", fanOut=" + F
                + ", bufferRecords=" + p.maxBufferRecords());
        System.out.println(
                "Partition sizes: "
                + p.buckets().stream().map(List::size).toList());
        System.out.println(
                "Partition I/O: reads=" + p.reads()
                + ", writes=" + p.writes()
                + ", groupReads=" + grouped.readBlocks());
        System.out.println("Exact grouped sums: "
                + grouped.groups());

        List<Row> r = List.of(
                new Row(1, 10), new Row(2, 11),
                new Row(1, 20), new Row(3, 12),
                new Row(4, 13), new Row(5, 14),
                new Row(1, 15), new Row(6, 16),
                new Row(8, 17)
        );
        List<Row> s = List.of(
                new Row(1, 99), new Row(1, 98),
                new Row(2, 55), new Row(4, 56),
                new Row(7, 22), new Row(5, 77),
                new Row(1, 100), new Row(6, 101)
        );
        Partitioned pr = partition(
                new VirtualDisk(r, B), M, F, SALT);
        Partitioned ps = partition(
                new VirtualDisk(s, B), M, F, SALT);
        JoinResult join = joinCardinality(pr, ps, M - B);
        check(join.matchingPairs() == exactJoinCount(r, s)
                && join.matchingPairs() == 13L,
                "Grace hash join missed equal-key rows");
        System.out.println("Equality join: pairs="
                + join.matchingPairs() + ", buildMaxBucket="
                + pr.largestBucket() + ", probeReads="
                + join.readBlocks());

        List<Row> skew = new ArrayList<>();
        for (int i = 0; i < 100; i++) {
            skew.add(new Row(5, 1));
        }
        Partitioned skewP = partition(
                new VirtualDisk(skew, B), M, F, SALT);
        GroupResult skewGroup = groupPartitions(skewP, 1);
        check(skewP.largestBucket() == 100
                && skewGroup.groups().get(5) == 100L,
                "Single heavy key should aggregate with one group");
        boolean joinSpill = false;
        try {
            joinCardinality(skewP, ps, M - B);
        } catch (IllegalStateException expected) {
            joinSpill = true;
        }
        check(joinSpill, "Skewed build side must be detected");
        System.out.println("Heavy key: maxBucket="
                + skewP.largestBucket() + ", distinctGroups="
                + skewGroup.largestDistinctKeys()
                + ", joinBuildSpillDetected=" + joinSpill);

        boolean incompatible = false;
        try {
            Partitioned different = partition(
                    new VirtualDisk(s, B), M, F, SALT + 1);
            joinCardinality(pr, different, M - B);
        } catch (IllegalArgumentException expected) {
            incompatible = true;
        }
        check(incompatible, "Hash mismatch must fail");
        System.out.println(
                "Different hash salts rejected: " + incompatible);
    }

    static void randomOracleTests() {
        SplittableRandom rng = new SplittableRandom(5172026L);
        final int B = 4, M = 20, F = 4;
        long groupUpdates = 0, groupQueries = 0;
        for (int trial = 0; trial < 300; trial++) {
            int n = rng.nextInt(1, 201);
            List<Row> data = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                data.add(new Row(rng.nextInt(-20, 21),
                        rng.nextLong(0, 11)));
            }
            Partitioned p = partition(
                    new VirtualDisk(data, B), M, F, 9000L + trial);
            GroupResult result = groupPartitions(p, 50);
            Map<Integer, Long> expected = exactGroups(data);
            check(result.groups().equals(expected)
                    && p.size() == n
                    && p.reads() == blocks(n, B)
                    && p.writes() == expectedPartitionWrites(p)
                    && result.readBlocks() == p.writes(),
                    "Random partitioned group-by mismatch");
            groupUpdates += n;
            groupQueries += expected.size();
        }
        int joinCases = 0;
        for (int trial = 0; trial < 400; trial++) {
            List<Row> left = new ArrayList<>(), right = new ArrayList<>();
            int nr = rng.nextInt(1, 13), ns = rng.nextInt(1, 17);
            for (int i = 0; i < nr; i++) {
                left.add(new Row(rng.nextInt(-6, 7), 1));
            }
            for (int i = 0; i < ns; i++) {
                right.add(new Row(rng.nextInt(-6, 7), 1));
            }
            long salt = 40_000L + trial;
            Partitioned pr = partition(
                    new VirtualDisk(left, B), M, F, salt);
            Partitioned ps = partition(
                    new VirtualDisk(right, B), M, F, salt);
            JoinResult got = joinCardinality(pr, ps, M - B);
            check(got.matchingPairs() == exactJoinCount(left, right),
                    "Random grace-hash join count mismatch");
            joinCases++;
        }
        System.out.println("Random oracle QA: PASS (300 group streams, "
                + groupUpdates + " records, "
                + groupQueries + " group keys, "
                + joinCases + " joins)");
    }

    public static void main(String[] args) {
        example();
        randomOracleTests();
    }
}
```

### 13.2. Compile and Run

Save to `ExternalHashPartitionDemo.java` and run with JDK 17 or newer:

```bash
javac ExternalHashPartitionDemo.java
java ExternalHashPartitionDemo
```

**Exact stdout with the program's seed:**

```text
Config: N=20, M=20, B=4, fanOut=4, bufferRecords=20
Partition sizes: [4, 4, 2, 10]
Partition I/O: reads=5, writes=6, groupReads=6
Exact grouped sums: {-3=9, 2=14, 5=12, 7=10, 18=10, 42=5}
Equality join: pairs=13, buildMaxBucket=6, probeReads=8
Heavy key: maxBucket=100, distinctGroups=1, joinBuildSpillDetected=true
Different hash salts rejected: true
Random oracle QA: PASS (300 group streams, 28815 records, 9652 group keys, 400 joins)
```

### 13.3. Reading the Output Accurately

**Config:** `N=20`, `M=20`, `B=4`, `F=4`. This is a small sample easy to trace page by page. Allocating one input buffer and four output buffers uses all 20 record slots in the model. The test suite below runs streams with `N` up to **200** (larger than `M=20`) and a 100-record heavy-key case. Do not treat `N=20` in the first example as a design restriction of the algorithm.

**Partition sizes:** `[4,4,2,10]` come from the fixed-salt mixer on 20 records. **Do not derive these from simple `key % 4`**, because the code uses a hash mixer; the 3-bucket modulo example in section 2 was purely for hand calculation.

**Partition I/O:** Input has 20/4 = 5 pages; buckets write 1, 1, 1, 3 pages respectively for 6 writes. When aggregating each partition, the simulator re-reads 6 pages. Combined across both phases, this yields 17 logical transfers, **excluding writing group outputs**.

**Exact grouped sums:** Result map includes negative key −3. Each key appears once in the groups map, and weight sums match the full-scan oracle.

**Equality join:** 13 matching pairs, verified against the nested-loop oracle. `buildMaxBucket=6` fits inside the example's `M−B=16` record budget; `probeReads=8` is the total re-read pages across **both** partitioned inputs per demo page counting, not output rows.

**Heavy key:** 100 equal-key records land in one bucket larger than M. GROUP BY needs only one group and computes sum 100. However, building a join table retaining records/payloads hits `100 > M−B`, so the program detects **spill**. The code **does not implement a fallback solver**, so it never pretends to materialize that join.

**Different hash salts:** The join solver rejects inputs using differing salts, preventing correctness bugs from equal keys landing in mismatched partitions.

**Random oracle QA:** 300 group-by streams totaling **28,815 records** verified across **9,652 group keys**; 400 random joins with positive/negative keys verified against nested loops. Each check also confirms partition size totals, input page reads, and per-bucket output page writes.

## 14. Pseudocode for Real Out-of-Memory Systems

The code above is a simulator, so a real implementation separates two layers:

```text
EXTERNAL_PARTITION(inputFile, partitionFiles, B, F):
    allocate 1 B-byte input page
    allocate F B-byte output pages

    while read(inputFile, inputPage):
        for each decoded record in inputPage:
            p = partitionHash(key, schemaSalt, F)
            serialize record to outputPage[p]
            if outputPage[p] full:
                append exactly one page to partitionFile[p]
                reset outputPage[p]

    for each p:
        if outputPage[p] nonempty:
            write final partial page with length metadata
            reset outputPage[p]
    close / flush according to durability contract
```

For variable-length records, output pages need a **length/offset directory**, checksums, or appropriate metadata. Partial trailing pages must distinguish **valid record counts** from padding so fake records are never emitted upon re-reading.

### 14.1. Safe Pipeline for Group-By

```text
for each bucket:
    attempt in-memory hash aggregation with explicit memory budget

    if aggregation fits:
        emit each (key,sum) once
    else:
        spill bucket and recursively repartition
        OR switch to external sort-based grouping
```

When data contains a heavy key, exploit aggregation semantics: counting one key can stream instead of forcing every bucket to contain fewer than M records.

### 14.2. Safe Pipeline for Joins

```text
partition R and S with SAME hash function
for each corresponding pair (R_i,S_i):
    choose smaller feasible build side
    if build side fits working memory:
        build hash table, probe other side
        emit matching rows through buffered output
    else:
        recursively repartition BOTH sides with SAME NEW hash
        OR process skew/choose sort-merge/block nested-loop
```

If `R_i` and `S_i` are repartitioned with **different salts**, correctness breaks. If they share a new salt yet have a heavy key, fall back rather than repartitioning indefinitely.

### 14.3. File Management, Crashes, and Checkpoints

For production datasets:

- Record partition count, salt/version, schema, record format, and final-page valid length.
- Verify all buffered outputs are flushed before reading buckets back.
- If a process crashes mid-partition, never treat temp files as complete; require commit markers/manifests or safe restart.
- Clean up temp files **after** results are committed; never delete inputs before outputs are valid.
- Bound open file handles; many logical partitions may require a writer pool.
- Check free disk space, I/O errors, and checksums if required.
- Distinguish flushing to OS cache from `fsync`/durability.
- If global ordering is required, hash partitioning **does not produce sorted order**.

## 15. Comparing Hash Partitioning, Range Partitioning, and Sorting

| Technique | Split mechanism | Best fit | Limitations |
| --- | --- | --- | --- |
| **Hash partition** | `hash(key) -> bucket` | Group-by, equi-join, key-sharded workloads | Does not preserve key order; skew/collisions |
| **Range partition** | Split by key value ranges | Range queries, sort/merge, ordered processing | Boundary selection is hard under skewed data |
| **External merge sort** | Build sorted runs then multiway merge | `ORDER BY`, sort-based `GROUP BY`, sort-merge join | Multiple read/write passes when N≫M |
| **Hybrid hash aggregation** | Pre-aggregate in RAM then spill | Cuts temp writes when keys repeat heavily | Managing flushes and merging partial state |
| **Block nested-loop join** | Scan one side in chunks against the other | Fallback when hash build does not fit | Can incur repeated scans and heavy I/O |
| **Skew-aware hash join** | Handle heavy/popular keys separately | Strong data skew, large output | Must preserve exact bag semantics |

**No single choice dominates everywhere.** If a query needs ordering, sorting may fit better. For pure equality/grouping with balanced distribution, hash partitioning excels. For heavy keys, dedicated strategies are required.

## 16. Common Mistakes

1. Holding all N records in a `HashMap` and calling it an external-memory algorithm.
2. Treating every disk record read as a separate block I/O, ignoring B-record page scans.
3. Failing to define N, M, B, and record/byte units clearly.
4. Allocating F output buffers while forgetting the input buffer, causing `(F+1)B>M`.
5. Setting F equal to M/B instead of reserving at least one input frame.
6. Leaving out RAM for metadata, hash tables, page descriptors, and runtime.
7. Issuing one small I/O per record instead of buffering outputs.
8. Forgetting to flush non-empty output buffers at the end of a pass.
9. Treating partial-page padding as valid records.
10. Computing block writes as `floor(N/B)` instead of summing `ceil(N_i/B)`.
11. Dropping the O(F) overhead of partial trailing pages.
12. Assuming output partition sizes always equal N/F.
13. Assuming an average bucket fitting in RAM means every bucket fits in RAM.
14. Failing to check for oversized buckets before building a hash table.
15. Using different hashes for R and S in an equi-join.
16. Treating two keys in the same bucket as the same key.
17. Using `%F` directly on negative keys, producing negative bucket indices.
18. Using hashing incompatible with equality, normalization, or collation.
19. Splitting one key across multiple partitions without redesigning the join/aggregation.
20. Thinking increasing F will split a single key with millions of records.
21. Rehashing an oversized bucket using the same salt and modulus.
22. Infinitely repartitioning a bucket containing all identical keys.
23. Omitting progress checks and recursion depth limits.
24. Claiming a good hash eliminates skew caused by heavy keys.
25. Confusing bucket record count with distinct key count needed for `GROUP BY`.
26. Forcing `GROUP BY` on one heavy key to hold all its records in RAM.
27. Assuming few distinct keys means a hash join's build side fits all payloads in RAM.
28. Retaining only one record per key when a join needs bag semantics.
29. Forgetting that a key with r records in R and s in S yields r*s pairs.
30. Omitting join output write cost for Z records from total I/O.
31. Assuming hash partitioning sorts records by key.
32. Calling a join pair count a materialized join result.
33. Merging `GROUP BY` results by bucket index rather than true key.
34. When partial aggregates spill, forgetting to combine partial sums per key on recovery.
35. Computing `SUM` in `int` and silently overflowing.
36. Holding an entire result `TreeMap` in RAM in production when output is huge; stream output instead.
37. Treating a fixed test random seed as a bucket-distribution guarantee for all inputs.
38. Treating a non-cryptographic mixer as resistant to adversarial key selection.
39. Omitting hash version/seed when checkpointing partition files.
40. Reading buckets before writers flush trailing outputs.
41. Opening tens of thousands of file handles at once past OS limits.
42. Ignoring temp file I/O and multi-level write amplification.
43. Claiming `3(N_R+N_S)/B` is the exact join cost in all cases.
44. Equating heap-based simulator results with physical SSD external I/O.
45. Ignoring differences between INNER JOIN, OUTER JOIN, and NULL semantics when swapping build sides.
46. Relying on a single benchmark without testing skew, duplicates, and negative keys.
47. Not verifying that equal-key records land in the same bucket across all inputs.
48. Failing to compare group sums against a Map oracle and join counts against nested loops on small data.
49. Using uncommitted bucket files after a crash as if complete.
50. Deleting temp files before output is verified successful.

## 17. Practice Exercises with Answers

**Exercise 1.** In the out-of-RAM model, what do N, M, and B represent?

**Answer:** N input records; M working-RAM records; B records per I/O transfer block.

**Exercise 2.** If B=100 records and N=1050 records, how many blocks must be read during a scan?

**Answer:** `ceil(1050/100)=11` blocks.

**Exercise 3.** Why is hash partitioning useful when N>M?

**Answer:** It splits records by key into multiple on-disk partitions so subsets can be processed within limited RAM.

**Exercise 4.** Can two records with the same key go to two different partitions?

**Answer:** No, under consistent key-based partitioning; equal keys must co-locate.

**Exercise 5.** Can two different keys land in the same partition?

**Answer:** Yes, due to hash collisions; in-partition processing must still compare actual keys.

**Exercise 6.** With M=20 and B=4, what is the maximum number of output buffers if one input buffer is reserved?

**Answer:** `floor(20/4)-1=4`.

**Exercise 7.** With F=4 and B=4, how many record slots do input+output buffers occupy?

**Answer:** `(4+1)*4=20`.

**Exercise 8.** For N=20 and B=4, how many input block reads does one scan take?

**Answer:** 5.

**Exercise 9.** Four partitions have sizes `[4,4,2,10]` with B=4; how many writes?

**Answer:** `1+1+1+3=6` block writes.

**Exercise 10.** If aggregation re-reads those exact four partitions in Exercise 9, how many block reads?

**Answer:** 6.

**Exercise 11.** Total I/O for partitioning + reading groups in Exercises 8–10?

**Answer:** `5+6+6=17` logical I/Os, excluding output writes.

**Exercise 12.** With F=3 and `partition(key)=floorMod(key,3)`, which bucket receives key −1?

**Answer:** Bucket 2.

**Exercise 13.** Does hash partitioning sort records by key?

**Answer:** No; it only brings equal keys into the same bucket.

**Exercise 14.** In `GROUP BY SUM`, must a bucket containing 100,000 records of one key fit all records in RAM?

**Answer:** No; it can stream and maintain a single sum for that key.

**Exercise 15.** If a bucket has too many distinct keys for a local `Map` to fit in RAM, what can be done?

**Answer:** Repartition with a new hash plus progress checks, or switch to sort-based grouping / hybrid spilling.

**Exercise 16.** Why can a single key not be split across buckets using pure `hash(key)`?

**Answer:** All records with that key produce the exact same hash value, routing them to the same bucket on every pass.

**Exercise 17.** What must relations R and S share in Grace hash join?

**Answer:** The exact same partition function, including key normalization, hash, salt/seed, and F.

**Exercise 18.** If `R.key=1` has three records and `S.key=1` has two records, how many join pairs come from `key=1`?

**Answer:** `3*2=6` pairs.

**Exercise 19.** If `key=1` has three records on each side, how many pairs does join produce?

**Answer:** 9.

**Exercise 20.** If all join pairs must be returned, does `COUNT(*)` substitute for materialization?

**Answer:** No. `COUNT` only returns the pair count, whereas materialization must emit/stream every pair and pay output costs.

**Exercise 21.** What is the single-pass partitioning cost of Grace join on inputs R and S, ignoring partial pages?

**Answer:** Roughly `2(N_R+N_S)/B` I/Os (one read and one write per record).

**Exercise 22.** What is the additional cost of re-reading partitions during build/probe, excluding output?

**Answer:** Roughly `(N_R+N_S)/B`.

**Exercise 23.** What is the basic three-step join cost excluding writing Z output pairs?

**Answer:** Roughly `3(N_R+N_S)/B`, assuming buckets fit and omitting overhead.

**Exercise 24.** If output has Z records written to disk, roughly how much extra I/O?

**Answer:** `ceil(Z/B)` block writes, plus trailing-page overhead.

**Exercise 25.** With N=1,000,000 and M_work=50,000, what is the minimum bucket count **on average**?

**Answer:** `ceil(1,000,000/50,000)=20`, though actual skew must still be checked.

**Exercise 26.** With M=100,000 and B=1000, what is the ideal max fan-out with one input buffer?

**Answer:** `floor(100000/1000)-1=99`.

**Exercise 27.** With N=1,000,000 and F=20, what is the average bucket size under uniform hashing?

**Answer:** 50,000 records/bucket.

**Exercise 28.** Does an average bucket of 50,000 with M_work=80,000 prove every bucket fits?

**Answer:** No; an individual bucket can exceed 80,000 due to skew or collisions.

**Exercise 29.** After d uniform F-way partitioning passes, roughly how large is an average bucket?

**Answer:** `N/F^d`.

**Exercise 30.** If repartitioning fails to shrink bucket sizes, what should be done?

**Answer:** Detect the stall / cap depth; change hashes properly or fall back to skew-aware/sort-based execution instead of looping endlessly.

**Exercise 31.** Does the memory condition of a hash join build bucket depend on distinct groups or record count?

**Answer:** Total memory of build records/payloads and the hash table—not just group count, unless only a count is requested.

**Exercise 32.** With `GROUP BY SUM`, what cost can local pre-combining reduce?

**Answer:** Intermediate records written, by merging partial sums before spilling.

**Exercise 33.** If R and S share a key yet different hash salts route them to different buckets, what happens?

**Answer:** Matching join pairs can be missed, breaking correctness.

**Exercise 34.** Does the Java demo really use `FileChannel` to handle datasets exceeding heap?

**Answer:** No; it is an in-heap **virtual-disk simulator** for measuring logical block I/O and verifying invariants.

**Exercise 35.** Why does the program reject a 100-record build bucket when `M−B=16`?

**Answer:** The build table exceeds the RAM budget; a fallback algorithm or suitable repartitioning is required.

**Exercise 36.** In the heavy-key example of 100 records sharing one key, can `GROUP BY SUM` succeed?

**Answer:** Yes, using one aggregate entry while scanning records sequentially.

**Exercise 37.** Name two independent verification checks for partitioning.

**Answer:** Compare multiset/group sums against an exact oracle, and compare join cardinality against nested loops while verifying equal keys map to the same bucket.

**Exercise 38.** Why sum `ceil(N_i/B)` rather than taking `ceil(N/B)` for outputs?

**Answer:** Each partition has its own trailing page, and partial pages from separate partitions cannot share a single logical write in independent files.

**Exercise 39.** If all data and the group table already fit in RAM, must we partition to disk?

**Answer:** Not required; direct aggregation avoids temporary write I/O.

**Exercise 40.** Are CPU and I/O costs of partitioning always in the same units?

**Answer:** No; CPU hashes/processes records in O(N), while I/O counts block reads/writes at O(N/B+F) per pass.

## 18. Implementation and QA Checklist

- [ ] Are N, M, B, actual record sizes, and buffer budgets defined?
- [ ] Does F satisfy `(F+1)*B<=M` after reserving overhead?
- [ ] Is every record emitted **exactly once** to its key's partition?
- [ ] Do equal keys always reach the same partition, including negative and composite keys?
- [ ] Do both sides R and S of a join use the **exact same** hash, salt, F, and equality?
- [ ] Are full B-record output buffers flushed immediately, and final partial buffers flushed?
- [ ] Are valid record counts/bytes tracked for trailing partial pages?
- [ ] Is I/O counted via `ceil(N/B)` and `SUM_i ceil(N_i/B)`?
- [ ] Are actual partition sizes checked rather than trusting averages alone?
- [ ] Does the next phase's state (group entries or build records) fit in M_work?
- [ ] When oversized, is real recursive repartitioning or a sort/skew fallback implemented?
- [ ] Does each rehash level use a fresh salt and progress check to prevent infinite loops?
- [ ] Are heavy keys that `hash(key)` cannot split handled properly?
- [ ] Do duplicate-key joins emit all r×s pairs under bag semantics?
- [ ] Is I/O for writing Z join output rows accounted for?
- [ ] Does `GROUP BY` compare actual keys and combine partial aggregates accurately?
- [ ] Are NULLs, collation, normalization, and key serialization handled?
- [ ] Are open file-handle limits, disk space, and metadata managed?
- [ ] Are checkpoints, commits, and temp cleanup safe on I/O errors or crashes?
- [ ] Have skewed data, single heavy keys, empty buckets, negative records, and non-B-divisible lengths been tested?
- [ ] Have exact oracles for `GROUP BY` and nested-loop oracles for joins passed on small data?
- [ ] Is it clearly stated whether metrics report simulated logical block I/O or physical SSD I/O?

## Conclusion

**Hash partitioning** solves RAM shortages by turning "hold all data at once" into "read in blocks, route to bucket files, and process bucket by bucket." Three pillars to uphold:

1. **Correctness:** Equal-key records must route to the same partition; for equi-joins both sides must share the same hash and still verify actual key equality.
2. **Memory/I/O:** Allocate one input buffer and F output buffers within M; one partitioning pass incurs `ceil(N/B)` reads and `SUM_i ceil(N_i/B)` writes, roughly `2N/B+O(F)` in the page model.
3. **Skew/fallback:** Average bucket size does not guarantee every bucket fits in RAM. When oversized, analyze the operator's exact state: `GROUP BY` can stream heavy keys with few distinct group entries, whereas hash join may need chunking, repartitioning, or sort-merge; a single heavy key cannot be split by `hash(key)` alone.

Partitioning is an invaluable **I/O organization tool** for `GROUP BY` and Grace hash join, yet becomes a reliable external-memory algorithm only when **buffering, read–write counts, repartition progress, duplicate-key correctness, and spill handling** are explicitly engineered. The Java code here lets you test those invariants with exact verification before building a file-backed engine for truly massive data.
