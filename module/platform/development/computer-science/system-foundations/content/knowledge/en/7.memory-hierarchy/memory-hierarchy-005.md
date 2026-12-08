# Replacement Policies, Write-Through, Write-Back, and Write Allocation

Caches keep copies of data close to the CPU to reduce average memory access time. Because cache capacity is finite, the system must decide **which cache line to keep and which line to evict when space is needed**. When the CPU writes data, the cache must also decide **when to update lower memory tiers** and **whether to bring a new line into the cache on a write miss**.

Three policy groups are often mentioned together, yet they answer three distinct questions:

- **Replacement policy:** when a set is full and a new line must be loaded, which line is chosen as the *victim*?
- **Write policy:** when the CPU writes to a line already in the cache, is the lower tier updated immediately or deferred?
- **Write-miss allocation policy:** when writing to an address not present in the cache, is that line loaded into the cache or written straight through to the lower tier?

This lesson belongs to the **Memory Hierarchy** chapter in the Computer Science System Foundations track. Learners will examine LRU, FIFO, LFU, and hardware approximations; distinguish write-through from write-back; distinguish write-allocate from no-write-allocate; track dirty bits and eviction costs; and select policies suited to different workloads.

## 1. Why Do Caches Need Policies?

Caches store data in **cache lines**, not just individual bytes. When the CPU accesses an address, the cache controller identifies the line containing that address. If the line is in the cache, a hit occurs; otherwise, a miss occurs and the system fetches the data from a lower tier.

In a set-associative cache, each address maps to one set and can reside in any of several ways in that set. If the set has a free way, the new line can be placed there. If all ways are occupied, the cache must select a line to replace.

~~~mermaid
flowchart TD
    A["CPU requests address"] --> B{"Cache hit?"}
    B -->|"Yes"| C["Read or write existing line"]
    B -->|"No"| D["Cache miss"]
    D --> E{"Free way in set?"}
    E -->|"Yes"| F["Load line into free way"]
    E -->|"No"| G["Select victim per replacement policy"]
    G --> H["Handle victim: discard or write back if dirty"]
    H --> F
~~~

The **replacement policy** determines victim selection within a set. The **write policy** determines how a write propagates to lower tiers. **Write allocation** governs behavior on a write miss. These three decisions relate to the same access, yet their names are not interchangeable.

## 2. Cache Mapping and Victim Selection Scope

Before discussing replacement, distinguish three cache organizations:

- **Direct-mapped:** each memory block maps to exactly one cache line. When a new address maps to an occupied line, the existing line is replaced at that fixed slot; there is no choice among multiple ways.
- **Set-associative:** each block maps to one set and can reside in any of \(N\) ways in that set. When the set is full, the replacement policy selects one way.
- **Fully associative:** a block can reside in any line in the cache. When the cache is full, the policy selects a line across the entire cache.

~~~mermaid
flowchart LR
    subgraph DM["Direct-mapped"]
        D0["Set 0: 1 way"]
        D1["Set 1: 1 way"]
    end
    subgraph SA["4-way set-associative"]
        S0["Set 0: ways 0, 1, 2, 3"]
        S1["Set 1: ways 0, 1, 2, 3"]
    end
    subgraph FA["Fully associative"]
        F["Single pool of lines holding any block"]
    end
~~~

The replacement policy is primarily meaningful when there are multiple candidates within a set or in a fully associative cache. In a direct-mapped cache, the victim slot is fixed by the address mapping.

An address is typically split into fields:

\[
\text{Address}=\text{Tag}\;|\;\text{Set index}\;|\;\text{Block offset}.
\]

The tag identifies the memory block; the set index selects the set; the block offset selects the byte inside the cache line. When a line is loaded, the cache stores the tag along with state bits such as valid and dirty.

## 3. What Is a Replacement Policy?

When a set is full, the cache must pick the line least likely to be used in the future to make room for a new line. Hardware does not know the future exactly, so replacement policies rely on access history or an approximate rule.

Common policies include:

- **LRU (Least Recently Used):** replaces the line that has not been accessed for the longest time.
- **FIFO (First In, First Out):** replaces the line that was loaded into the cache earliest.
- **LFU (Least Frequently Used):** replaces the line with the fewest accesses within a window or since tracking began.
- **Random:** selects a way at random.
- **Pseudo-LRU (PLRU):** uses a small number of state bits to approximate LRU.
- **RRIP (Re-Reference Interval Prediction):** predicts the interval until next reuse to avoid retaining lines that are only scanned once.

Algorithms differ in metadata, complexity, power, and adaptability. There is no single best policy for every workload.

## 4. LRU — Replacing the Least Recently Used Line

LRU rests on the **temporal locality** assumption: recently accessed data is likely to be accessed again soon. When replacement is needed, the line with the oldest most-recent access timestamp is evicted.

Example: a 3-way set, initially empty. Consider access sequence A, B, C, A, D:

| Step | Access | Result | Order from MRU to LRU after step |
|---:|---|---|---|
| 1 | A | Miss, load A | A |
| 2 | B | Miss, load B | B, A |
| 3 | C | Miss, load C | C, B, A |
| 4 | A | Hit, move A to front | A, C, B |
| 5 | D | Miss, replace B | D, A, C |

At step 4, A is reused and becomes the MRU (*Most Recently Used*) line. When D arrives, B is the least recently used line and is evicted.

~~~mermaid
flowchart LR
    A1["A, B, C"] --> A2["Access A"]
    A2 --> A3["Order: A, C, B"]
    A3 --> A4["Access D"]
    A4 --> A5["Evict B"]
    A5 --> A6["Remaining: D, A, C"]
~~~

LRU works well when the workload has strong temporal locality. However, a sequential scan over a region larger than the cache can push useful lines out even though they will be needed again later. This phenomenon is known as *scan pollution*.

## 5. FIFO — Replacing the Earliest-Loaded Line

FIFO ignores which line was accessed most recently. It tracks only insertion order into the cache. The earliest-inserted line is replaced first when space is needed, even if that line was accessed recently.

With the same sequence A, B, C, A, D in a 3-way set:

| Step | Access | Result | Insertion age order (oldest to newest) |
|---:|---|---|---|
| 1 | A | Miss | A |
| 2 | B | Miss | A, B |
| 3 | C | Miss | A, B, C |
| 4 | A | Hit, FIFO order unchanged | A, B, C |
| 5 | D | Miss, replace A | B, C, D |

At step 5, FIFO evicts A even though A was just accessed at step 4. This is the key difference from LRU.

FIFO is simple and easy to implement, yet reflects neither access frequency nor recency. For certain reference strings, increasing the number of frames can paradoxically increase page faults; this phenomenon is known as **Belady's anomaly** in certain FIFO page-replacement models.

## 6. LFU, Random, and Approximate Policies

**LFU** prioritizes keeping lines with high access counts. If a line was once very hot but the workload shifts, accumulated counters can keep that line resident for too long. Implementations can use aging or counting windows to decay old history.

**Random** selects a victim randomly from valid ways. Despite its simplicity, random replacement can perform reasonably well on some workloads and avoid certain pathological conflict patterns. It also requires less history-tracking state than exact LRU.

**Pseudo-LRU** approximates recency using a bit tree or compact metadata. Exact LRU in a set with many ways can be expensive to update on every hit; PLRU lowers overhead, though it occasionally picks a different victim than true LRU.

**RRIP** assigns a predicted re-reference value to each line. Lines predicted to be far from reuse become eviction candidates. Some RRIP variants help when workloads perform large one-time scans that would otherwise pollute the cache.

Commercial CPUs often use proprietary or tuned variants tailored to cache size, way count, cache type, and power targets. Ordinary software cannot assume L1, L2, or LLC uses exact LRU.

## 7. Comparing Replacement Policies

| Policy | Tracked Information | Advantages | Limitations |
|---|---|---|---|
| LRU | Recency order of accesses | Exploits temporal locality | Metadata and updates can be costly; vulnerable to scan pollution |
| FIFO | Load order | Simple, minimal state | Ignores recent reuse of a line |
| LFU | Access count | Retains high-frequency data | Stale history can dominate; requires aging |
| Random | Random selector | Simple, avoids certain pathological patterns | Does not directly exploit locality |
| Pseudo-LRU | Few approximation bits | Lower cost than exact LRU | May choose a victim other than true LRU |
| RRIP | Predicted reuse interval | Can resist scan pollution | More complex and requires tuning |

Do not pick a policy by name alone. Consider access pattern, working set size, associativity, hit/miss rate, miss penalty, and whether the cache is shared across cores.

## 8. Write Policy: Write-Through and Write-Back

When the CPU writes to an address present in the cache, the cache must determine when to update data in the lower memory tier.

Two basic policies:

- **Write-through:** every write to the cache is simultaneously forwarded down to the lower tier according to the system's ordering and mechanism.
- **Write-back:** updates the line in the cache first; modified data is written to the lower tier only when the line is evicted or when an appropriate synchronization/write-back operation occurs.

In a multi-tier hierarchy, the "lower tier" may be L2/L3 cache or the memory controller, not necessarily DRAM immediately.

## 9. Write-Through — Updating Lower Tiers Immediately on Write

With write-through, when the CPU writes to a line present in cache:

1. The cache updates the corresponding byte or word in the line.
2. The write is sent to the lower tier.
3. The system may use a write buffer so the CPU does not have to wait for every write transaction to finish immediately.

~~~mermaid
sequenceDiagram
    participant CPU
    participant C as Cache
    participant L as Lower memory tier
    CPU->>C: Store new data
    C->>C: Update cache line
    C->>L: Forward write to lower tier
    L-->>C: Accept write / complete per protocol
    C-->>CPU: Store completes per architectural rules
~~~

Advantages:

- Lower tiers are updated more frequently, reducing the chance of stale copies when a line leaves cache.
- Evicting a clean line normally requires no data write-back.
- Some designs are simpler to manage because no dirty bit is needed for write-back in that cache.

Limitations:

- Many small writes can generate heavy write traffic down to the lower tier.
- Stores may become limited by write buffer capacity or lower-tier bandwidth.
- Repeated writes to the same line can repeat redundant downstream write operations.

Write-through does not mean data is durably persisted to an SSD or storage device. It refers only to updating lower memory tiers in the cache hierarchy; durability requires separate mechanisms.

## 10. Write-Back — Deferring Writes to Lower Tiers

With write-back, the CPU updates the line in the cache. The cache marks that line as **dirty** because its current contents differ from the copy in the lower tier. When the line is replaced, the cache writes the entire dirty line down to the lower tier before or during eviction completion.

~~~mermaid
flowchart TD
    STORE["CPU writes on cache hit"] --> UPDATE["Update data in line"]
    UPDATE --> DIRTY["Set dirty bit = 1"]
    DIRTY --> KEEP["Line stays in cache"]
    KEEP --> EVICT{"Line evicted?"}
    EVICT -->|"No"| KEEP
    EVICT -->|"Yes"| CHECK{"Dirty bit = 1?"}
    CHECK -->|"Yes"| WRITEBACK["Write line down to lower tier"]
    CHECK -->|"No"| DISCARD["Line can be discarded"]
    WRITEBACK --> REUSE["Way reused for new line"]
    DISCARD --> REUSE
~~~

The **dirty bit** is per-cache-line state. If a line has not been written since its most recent load or write-back, it can remain clean. When a dirty line is evicted, the updated data must be transferred to the lower tier so updates are not lost.

Advantages:

- Multiple writes to the same line can coalesce into a single write-back.
- Reduces write traffic to lower tiers when data is written repeatedly before eviction.
- The CPU can continue working while a write-back buffer handles dirty evictions, resources permitting.

Limitations:

- Evicting dirty lines can cost extra time and bandwidth.
- Lower tiers may hold stale data until the line is written back.
- Requires tracking dirty state, managing write-back buffers, and coordinating with coherence.
- Write-backs can occur in bursts when many dirty lines are evicted together.

## 11. Dirty Evictions and Write Buffers

When a cache selects a line as a victim:

- If the line is **clean**, the cache can discard it without writing data back to the lower tier.
- If the line is **dirty**, the cache must transfer the modified data to the lower tier before reusing that slot, or place the data into a write-back buffer so the transaction proceeds asynchronously.

A write-back buffer decouples victim selection from write completion. However, if the buffer fills up or the lower tier is too slow, the CPU may have to wait and eviction becomes part of the critical path.

Write buffers also appear in write-through caches to hold pending stores waiting to propagate downstream. Exact naming and functionality vary by architecture; do not assume all CPUs share the same buffer structure.

## 12. Write-Allocate and No-Write-Allocate

Write-through and write-back describe **how writes to cached lines are handled and how lower tiers are updated**. Another question arises when the CPU writes to an address absent from the cache: should that line be brought into the cache?

- **Write-allocate (allocate on write miss):** on a write miss, the cache loads the line containing the address into the cache, then performs the write on that line. If the set is full, the replacement policy may have to choose a victim.
- **No-write-allocate (write-around):** on a write miss, the write is sent to the lower tier without bringing a new line into the cache.

~~~mermaid
flowchart TD
    MISS["CPU writes to address absent from cache"] --> POLICY{"Write-miss policy"}
    POLICY -->|"Write-allocate"| FETCH["Fetch cache line from lower tier"]
    FETCH --> UPDATE["Update written bytes"]
    UPDATE --> CACHE["Line stays in cache"]
    POLICY -->|"No-write-allocate"| BYPASS["Write directly to lower tier"]
    BYPASS --> LOWER["Do not allocate new line in cache"]
~~~

Write-allocate is helpful if the written data will soon be read or written again, since subsequent accesses can hit. No-write-allocate is helpful when a program writes a large streaming region unlikely to be reused soon; bypassing the cache avoids evicting useful data.

Write-allocate does not mean writing only a single byte into cache. Caches normally load the entire line and then update the stored byte/word portion. This can trigger a read-for-ownership or exclusive-line acquisition transaction in a coherent multicore system.

## 13. Combining Write Policies and Write-Miss Policies

Write policy and write-miss allocation are two orthogonal axes. They can be combined as follows:

| Write-Hit Policy | Write-Miss Policy | High-Level Behavior | Typical Use Cases |
|---|---|---|---|
| Write-through | Write-allocate | Load line, update cache, and forward write downstream | When lines should be cached after writes and lower tier updated frequently |
| Write-through | No-write-allocate | Miss writes go downstream without caching line; hits update both cache and lower tier | Streaming writes with low reuse |
| Write-back | Write-allocate | Load line, modify in cache, and mark dirty | Common in many CPU caches for data with reuse potential |
| Write-back | No-write-allocate | Miss writes bypass cache; hits still update cache and mark dirty | When preserving cache for hot data and avoiding allocating write-once lines |

In many references, write-back is commonly paired with write-allocate and write-through with no-write-allocate. These are common pairings, not strict laws. Architecture, cache level, and device policies determine the actual combination.

## 14. Example Comparing a Write Sequence

Suppose a cache line is not yet in cache; the CPU writes a new value to address X, and immediately afterward reads X.

### Case A — Write-allocate

1. Writing X causes a write miss.
2. The cache fetches the line containing X from the lower tier.
3. The cache updates X in the line.
4. The subsequent read of X can be a cache hit if the line has not been evicted or invalidated.

### Case B — No-write-allocate

1. Writing X causes a write miss.
2. The cache does not load the line containing X.
3. The write is forwarded down to the lower tier.
4. The subsequent read of X can still be a cache miss because the line was not allocated in cache.

| Access | Write-allocate | No-write-allocate |
|---|---|---|
| Store X on miss | Load line then write | Write to lower tier, do not load line |
| Load X immediately after | Can hit | Usually misses and must load line |
| Impact on other cache lines | May trigger eviction | Avoids eviction from this write miss |

If a workload writes once and reads back many times, write-allocate can be beneficial. If a workload sequentially writes a very large region without reading it back, no-write-allocate can avoid cache pollution. Check whether hardware provides write combining, non-temporal stores, or dedicated streaming instructions.

## 15. Trace Example: Write-Back, Write-Allocate, and Dirty Eviction

Suppose a 2-way set uses write-back + write-allocate with an LRU replacement policy. Initially the set is empty. Lines A, B, and C map to the same set:

| Step | Operation | Result | Set contents after operation |
|---:|---|---|---|
| 1 | Load A | Read miss, load A clean | A(clean) |
| 2 | Load B | Read miss, load B clean | A(clean), B(clean) |
| 3 | Store A | Hit, update A and mark dirty | A(dirty), B(clean) |
| 4 | Load C | Miss, set full; B is LRU so replaced | A(dirty), C(clean) |
| 5 | Store C | Hit, C becomes dirty | A(dirty), C(dirty) |
| 6 | Load B | Miss, A is LRU so replaced and written back | B(clean), C(dirty) |

At step 4, B is the victim and needs no write-back because B is clean. At step 6, A is the victim and the cache must write A's modified data down to the lower tier. This trace illustrates two independent decisions: LRU picks which line to replace, while dirty state determines whether a write-back is required.

## 16. Cache Coherence and CPU Cores

In multicore systems, each core can have private caches. A line may be cached in multiple cores; when one core writes, copies in other cores must be coordinated to prevent reading stale data under the system's consistency model.

Coherence protocols such as MESI use line states to coordinate sharing, exclusivity, modification, and invalidation. A store may require exclusive line ownership; other caches may have to be invalidated or updated per the protocol.

Write-back does not allow other cores to use stale copies indefinitely. The coherence protocol ensures the necessary transactions to preserve consistency across caches per the architectural model. When a dirty line transfers ownership or is evicted, fresh data can be supplied to another cache or written down to a lower tier depending on the protocol.

Replacement, write policy, and coherence work together, yet remain separate mechanisms:

- Replacement decides which line leaves the cache when space is needed.
- Write-back/write-through decides how updates propagate to lower tiers.
- Coherence decides how line copies across cores stay synchronized.

## 17. Performance Impact

These policies affect multiple metrics:

- **Miss rate:** fraction of accesses not finding the line in cache.
- **Miss penalty:** cost of handling a miss, including fetching the line, selecting a victim, and possibly writing back a dirty victim.
- **Write traffic:** amount of data written down to lower tiers.
- **Eviction rate:** number of lines evicted per unit time.
- **Write-back rate:** number of dirty lines written back.
- **Memory bandwidth:** read/write bandwidth consumed at lower tiers.
- **Average memory access time (AMAT):** average access time accounting for hit time and miss penalty.

A simple model for a single-level cache:

\[
AMAT=HitTime+MissRate\times MissPenalty.
\]

If a miss causes a dirty eviction, the miss penalty can grow because the old line must be written back in addition to loading the new line. Write buffers can hide part of this cost, but do not eliminate the volume of data that must move downstream.

Write-through can increase write traffic when the same line is written repeatedly. Write-back can coalesce multiple writes to the same line, yet create write-back bursts when many dirty lines are evicted. Neither policy is universally optimal without knowing the access pattern.

## 18. When Should Each Policy Be Chosen?

Guiding principles:

- **LRU or pseudo-LRU:** suitable when temporal locality is significant and the cache can hold the hot dataset.
- **RRIP or scan-resistant policies:** worth considering when workloads perform many large one-time scans causing scan pollution.
- **Write-back:** generally advantageous when the same line is written multiple times or when reducing downstream write traffic matters.
- **Write-through:** may fit when lower tiers need frequent updates and the workload does not generate excessive write traffic.
- **Write-allocate:** appropriate when newly written lines are likely to be read or written again soon.
- **No-write-allocate:** appropriate for write streams with little reuse where evicting hot cache lines should be avoided.

In software, programmers usually do not directly choose the CPU cache's replacement policy. However, they can adjust access patterns, blocking/tiling, data structures, traversal order, and write behavior to improve locality. Some ISAs offer non-temporal stores or streaming instructions to hint at bypassing certain cache levels; their use should be guided by architecture documentation and measurement.

## 19. Measuring and Observing Cache Behavior

On Linux, you can start with:

~~~bash
lscpu -C
perf list | grep -i cache
perf stat -e cycles,instructions,cache-references,cache-misses ./program
~~~

Generic counters may not directly reveal write-backs or victim selection policies. Deeper analysis requires vendor-specific hardware events, vendor profilers, or cache simulators. Event names and access permissions vary across CPUs.

To compare two write approaches, keep the dataset, operation count, and working set size identical. Record separately:

- Write throughput and completion time.
- Cache misses and cycle counts.
- Downstream write volume if supported by tooling.
- Fraction of lines read back after being written.
- Contention levels with competing workloads.

Do not infer write-through versus write-back solely from an aggregate `cache-misses` count. Know the cache geometry, CPU architecture, and exact event definitions.

## 20. Common Misconceptions

1. **Confusing replacement policy with write policy:** one picks the victim; the other determines how writes update lower tiers.
2. **Confusing write-allocate with write-back:** write-allocate governs write misses; write-back governs when lower tiers are updated.
3. **Assuming LRU always picks the least-frequently accessed line:** LRU picks the line unused for the longest time, not by total frequency count.
4. **Assuming FIFO considers the most recent access:** FIFO tracks only insertion order.
5. **Assuming all CPUs use exact LRU:** hardware typically uses approximations or custom policies.
6. **Assuming write-through guarantees data on SSD:** write-through only describes updates to lower tiers in the cache hierarchy.
7. **Assuming dirty evictions always write straight to DRAM:** lines may be written to a lower cache level or a write-back buffer.
8. **Assuming no-write-allocate bypasses cache for all writes:** it applies to write misses; write hits still update the resident line.
9. **Assuming write-allocate is always better:** low-reuse streaming writes can cause cache pollution.
10. **Assuming write-back leaves other cores seeing stale data:** coherence protocols coordinate copies across caches per the architectural model.
11. **Assuming cache flushes equal durable storage:** distinguish cache write-backs, memory ordering, and storage persistence mechanisms.

## 21. Key Takeaways

The replacement policy chooses the victim when space is needed in a full set. LRU uses recency, FIFO uses insertion order, LFU uses frequency, and Random picks randomly; hardware may use pseudo-LRU or RRIP to lower cost and resist scan pollution.

Write-through forwards writes downstream frequently; write-back updates the cache, marks lines dirty, and writes them back when needed. Write-allocate loads lines on write misses; no-write-allocate writes downstream without caching the missed line. These are two independent policy axes combinable by workload.

When evaluating performance, examine hit/miss rates, miss penalties, dirty evictions, write traffic, locality, and cache coherence. **No single policy is best for every program; the right choice depends on data reuse, write patterns, and the cost of lower memory tiers.**
