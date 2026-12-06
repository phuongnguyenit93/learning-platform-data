# Paging, caching, and analyzing the LRU policy

## Learning objectives

After this lesson, you can:

- Model a cache as a storage region with finite capacity.
- Distinguish cache hit, cache miss, and page fault.
- Explain why a page replacement policy must decide which item is evicted when the cache is full.
- Compare FIFO, OPT, LRU, and Clock.
- Simulate LRU on an access sequence and count page faults.
- Implement LRU using a hash map combined with a doubly linked list with \(O(1)\) average operation cost.
- Prove the stack property of LRU and explain why LRU does not suffer from Belady's anomaly.
- Analyze LRU via competitive analysis when the algorithm knows only the past.
- Understand the limitations of LRU when access patterns lack locality or the working set exceeds cache capacity.
- Evaluate replacement policies using traces, miss ratio, write counts, and access time.

## 1. Caches and the page replacement problem

A cache is a storage region with smaller capacity yet typically faster access than the backing storage layer behind it. The cache holds copies of data likely to be reused to avoid having to access the slower layer.

Examples:

- CPU cache holds cache lines fetched from RAM.
- Operating system page cache holds file pages or virtual memory pages.
- Database cache holds data pages and index pages.
- Application cache holds frequently accessed results or objects.

When a data access request arrives:

- If the data is already in the cache, a **cache hit** occurs.
- If the data is not present, a **cache miss** occurs; the system must fetch the data from the backing layer.
- If the cache has space, the new data can be loaded in.
- If the cache is full, the system must select an existing item to evict. This is the **page replacement** or cache eviction problem.

In the classical paging model, data is divided into equal-sized pages. We analyze a sequence of page requests and count page faults. In a CPU cache, the replacement unit is usually a cache line; in an operating system, the unit may be a page. Hardware details differ, yet the replacement-policy model shares much in common.

## 2. The online paging model

Assume:

- There is a set of pages that can be requested.
- The cache holds at most \(k\) pages.
- The request sequence is \(\sigma=(r_1,r_2,\ldots,r_m)\).
- The cache is initially empty, unless the problem specifies another initial state.

When request \(r_t\) appears:

1. If \(r_t\) is already in the cache, the request is served as a hit.
2. If \(r_t\) is not in the cache, a fault occurs.
3. If the cache is not full, load the new page.
4. If the cache is full, the page replacement policy chooses a page to evict, then loads the requested page.

A paging algorithm is **online** if the decision at time \(t\) relies only on the cache state and requests observed up to that point. It does not know future requests in advance.

Paging cost is typically measured by the number of faults:

\[
F_A(\sigma)=\text{number of page faults of algorithm }A
\]

on request sequence \(\sigma\).

If all page faults have the same cost, this is a simple and useful model. In real systems, pages can reside on different tiers and costs of loading, dirty writeback, or decompression can differ.

## 3. Cache hits, miss ratio, and average time

Let:

- \(H\): number of cache hits.
- \(F\): number of cache misses or page faults.
- \(m\): total number of requests.

We have:

\[
H+F=m.
\]

The miss ratio is:

\[
\boxed{
MR=\frac Fm.
}
\]

The hit ratio is:

\[
HR=\frac Hm=1-MR.
\]

A low miss ratio is usually a sign that the cache retains useful data, yet it is not sufficient to conclude low runtime. A single miss can be very expensive if it must read from SSD or remote RAM.

A simple average-time model:

\[
T_{\text{avg}}
=
(1-MR)T_{\text{hit}}
+
MR\,T_{\text{miss}}.
\]

For example, if a hit takes 1 ns, a miss takes 80 ns, and the miss ratio is 5%:

\[
T_{\text{avg}}
=
0.95(1)+0.05(80)
=
4.95\text{ ns}.
\]

Even though only 5% of requests miss, the average time is nearly five times the hit time. Therefore, reducing the miss ratio can have a large impact.

In systems with multiple cache levels, one must distinguish L1 miss, L2 miss, LLC miss, and DRAM access. A miss in L1 may still be served by L2 without accessing RAM.

## 4. What does a page replacement policy decide?

When the cache is full and a request for a missing page arrives, the replacement policy must choose a victim page.

A policy can rely on:

- The order in which pages were loaded.
- The most recent access time of each page.
- The number of times each page was accessed.
- Prediction of when a page will be reused.
- Recent reference information or access bits provided by hardware.

A good policy tries to keep pages likely to be requested soon, yet an online algorithm does not know the exact future.

Typical policies:

- FIFO: evicts the page loaded earliest.
- OPT or MIN: evicts the page whose next use is furthest in the future.
- LRU: evicts the page that has gone unused for the longest time.
- LFU: prefers keeping pages with high access frequency.
- Clock or Second Chance: uses a reference bit to approximate LRU at low cost.

No single policy is always best for all request sequences. Results depend on locality, cache capacity, write cost, and access pattern.

## 5. FIFO: evicting the first-in page

FIFO (First In, First Out) manages pages in the order they were loaded into the cache.

When the cache is full, FIFO evicts the page that has been in the cache the longest, regardless of whether that page was just accessed.

Example with a 3-frame cache:

~~~text
Yêu cầu: 1, 2, 3, 1, 4

Sau 1: [1]
Sau 2: [1, 2]
Sau 3: [1, 2, 3]
Sau 1: [1, 2, 3]  (hit, thứ tự nạp không đổi)
Sau 4: [4, 2, 3]  (loại 1 vì được nạp sớm nhất)
~~~

Advantages:

- Easy to implement with a queue.
- Each load or eviction can be performed in \(O(1)\).
- No need to update order on hits.

Disadvantages:

- A very frequently accessed page can still be evicted if it has been in the cache long.
- Load order does not reflect recent usage level.
- FIFO can suffer from Belady's anomaly: increasing the number of page frames can sometimes increase the number of faults.

## 6. OPT: the policy that knows the future

OPT, also called MIN or Belady's optimal replacement, evicts the page whose next request is furthest in the future. If a page is never requested again, it is prioritized for eviction.

For the same request sequence and the same cache capacity, OPT produces the smallest number of page faults in the paging model with uniform fault costs.

Intuitive reason: when a frame needs to be freed, keeping pages needed sooner and evicting the page not needed again for the longest time delays the next fault as long as possible.

OPT needs to know the entire future request sequence. Therefore, it is not an online policy usable directly in general systems.

OPT is still very useful:

- As a lower bound to evaluate a practical policy.
- To measure the gap between an online algorithm and the optimum.
- For theoretical analysis and creating a baseline on known trace simulations.

When comparing, the same initial state and the same fault-counting convention must be maintained.

## 7. LRU: evicting the least recently used page

LRU (Least Recently Used) evicts the page whose most recent access time is furthest in the past.

LRU relies on the temporal locality assumption:

> A recently accessed page is more likely to be accessed again sooner than a page that has not been used for a long time.

On each page access:

- If the page is already in the cache, update it to be the most recently used page.
- If the page is not present, a fault occurs.
- If the cache is full, evict the least recently used page.
- Load the new page and mark it as most recently used.

LRU does not need to know the future. It only needs to maintain the recency order of accesses.

LRU usually suits workloads with locality, such as a program looping over a relatively stable working set. It can perform poorly when a program scans a large dataset once and pushes hot pages out of the cache.

## 8. Simulating LRU with 3 page frames

Consider the request sequence:

\[
1,2,3,1,4,1,2,5,1,2,3,4.
\]

The cache has capacity \(k=3\). We record the order from MRU to LRU, meaning the most recently used page comes first.

| Step | Request | Result | Evicted page | Cache after access (MRU → LRU) |
|---:|---:|---|---:|---|
| 1 | 1 | Fault | — | 1 |
| 2 | 2 | Fault | — | 2, 1 |
| 3 | 3 | Fault | — | 3, 2, 1 |
| 4 | 1 | Hit | — | 1, 3, 2 |
| 5 | 4 | Fault | 2 | 4, 1, 3 |
| 6 | 1 | Hit | — | 1, 4, 3 |
| 7 | 2 | Fault | 3 | 2, 1, 4 |
| 8 | 5 | Fault | 4 | 5, 2, 1 |
| 9 | 1 | Hit | — | 1, 5, 2 |
| 10 | 2 | Hit | — | 2, 1, 5 |
| 11 | 3 | Fault | 5 | 3, 2, 1 |
| 12 | 4 | Fault | 1 | 4, 3, 2 |

Total:

- 8 faults.
- 4 hits.
- Miss ratio \(=8/12=2/3\).
- Hit ratio \(=4/12=1/3\).

This example shows that a hit also changes the LRU order. At step 4, page 1 is accessed again and thus becomes MRU; when page 4 is loaded at step 5, page 2 is now the LRU page and is evicted.

## 9. Implementing LRU with a hash map and doubly linked list

A common implementation combines:

1. A hash map mapping page keys to the corresponding node.
2. A doubly linked list maintaining the order from MRU to LRU.

Structure:

~~~text
MRU
 |
 v
[page A] <-> [page B] <-> [page C]
                                  |
                                  v
                                 LRU
~~~

When accessing a page:

- If the hash map finds the page, unlink the node from its current position and move it to the front of the list.
- If not found, create a new node at the front.
- If the number of pages exceeds capacity, remove the tail node of the list and delete the key from the hash map.

Pseudocode:

~~~text
get(page):
    if page exists in map:
        node = map[page]
        remove node from list
        insert node at MRU front
        return HIT

    node = new Node(page)
    insert node at MRU front
    map[page] = node

    if size(map) > capacity:
        victim = remove LRU tail
        delete map[victim.page]

    return FAULT
~~~

Insertion, deletion, and moving a node in a doubly linked list are all \(O(1)\). Hash map lookup takes \(O(1)\) expected time.

Therefore, each request has \(O(1)\) expected average cost, and processing \(m\) requests takes \(O(m)\) expected time.

In the worst case of a hash table, lookup can be slower; the \(O(1)\) bound is usually understood as average or expected under appropriate hashing assumptions.

## 10. Why is a doubly linked list needed?

A singly linked list can insert a node at the front in \(O(1)\), yet to delete an arbitrary node given direct access to that node, we still need to find its predecessor.

A doubly linked list stores both previous and next pointers:

- Can unlink a node from any position in \(O(1)\).
- Can move that node to the front in \(O(1)\).
- Can evict the tail node in \(O(1)\).

The hash map finds the exact node in \(O(1)\) expected time. The two structures work together to achieve low LRU update cost.

Some implementations use sentinel head and tail nodes to reduce special cases when the list is empty or has only one element.

## 11. Memory overhead of LRU

LRU needs to store more metadata than a simple FIFO queue.

With \(k\) pages in the cache, the structure typically requires:

- \(O(k)\) entries in the hash map.
- \(O(k)\) list nodes.
- Two link pointers per node.
- Page keys and possibly timestamps or other metadata.

Thus, metadata space is \(O(k)\), yet the constant factor can be substantial compared to storing just a page queue.

In hardware caches with many lines and very high speed requirements, updating exact LRU order on every access can cost significant state bits and logic. Therefore, many caches use pseudo-LRU or approximate policies.

## 12. The stack property of LRU

LRU has the stack property.

Consider two LRU caches running on the same request sequence, with the same empty initial state, yet having capacities \(k\) and \(k+1\).

At every moment, the set of pages in the smaller cache is a subset of the set of pages in the larger cache:

\[
\boxed{
C_k(t)\subseteq C_{k+1}(t).
}
\]

Intuition: LRU orders pages by their most recent access time. A cache of capacity \(k\) keeps the top \(k\) pages in that order; a cache of capacity \(k+1\) keeps one additional less recent page.

Therefore, increasing cache capacity cannot cause a page kept in the smaller cache to disappear from the larger cache.

Consequence:

\[
F_{\text{LRU}}(k+1)\leq F_{\text{LRU}}(k).
\]

Increasing the number of page frames does not increase LRU's fault count on the same request sequence and same initial convention.

## 13. Belady's anomaly and the stack property

Belady's anomaly is the phenomenon where some replacement policies can produce more page faults when given more page frames.

FIFO can suffer from this phenomenon because cache insertion order does not guarantee that the small cache's page set is always a subset of the large cache's.

LRU does not suffer from Belady's anomaly in the standard paging model because it has the stack property.

OPT also has the stack property in the standard page replacement model.

This does not mean LRU always produces fewer faults than FIFO on every sequence. It only means that when comparing LRU against LRU itself on the same sequence, increasing cache capacity does not increase faults.

## 14. LRU and competitive analysis

An online algorithm does not know future requests. Competitive analysis compares the cost of the online algorithm with an optimal offline algorithm knowing the entire sequence.

Let:

- \(A(\sigma)\): number of faults of online algorithm \(A\) on sequence \(\sigma\).
- \(OPT(\sigma)\): minimum number of faults of the offline algorithm with the same cache capacity.

Algorithm \(A\) is \(c\)-competitive if there exists an additive constant \(b\), independent of the request sequence, such that:

\[
A(\sigma)\leq c\,OPT(\sigma)+b.
\]

The additive constant allows ignoring startup effects or initial state.

In the standard paging model with a cache holding \(k\) pages, LRU is \(k\)-competitive:

\[
\boxed{
F_{\text{LRU}}(\sigma)
\leq
kF_{\text{OPT}}(\sigma)+b.
}
\]

This result states that LRU cannot be worse than OPT by more than a proportional factor of \(k\), apart from an additive constant.

## 15. Intuition of the competitive analysis of LRU

A typical analysis splits the request sequence into phases. Each phase is a maximal segment containing at most \(k\) distinct pages.

Within one phase, LRU can fault at most \(k\) times because at most \(k\) distinct pages are requested in that segment.

The optimal algorithm must also pay fault costs across consecutive phases as the requested page set changes while capacity is only \(k\). Phase analysis allows comparing LRU's faults against the faults that OPT is forced to incur.

From this follows the competitive factor \(k\), with an additive constant to handle the first phase and initial state.

The meaning of the result is not that LRU is always within a few faults of OPT. When \(k\) is large, the competitive factor can still be large. The competitive ratio is a worst-case guarantee over all sequences, not a prediction of the average miss ratio on a specific workload.

## 16. Examples of why LRU can perform poorly

LRU relies on recency, yet recency does not always predict the next access.

One example is sequentially scanning a set of \(k+1\) pages when the cache only holds \(k\) pages, and then repeating that sequence.

Each time the next page is requested, the needed page may have just been evicted in the previous round. LRU can fault on almost every request.

Another workload may repeatedly access a small group of hot pages interspersed with large data scans. If a scan pushes hot pages out of the cache, LRU can suffer from scan pollution.

In these situations, policies capable of recognizing frequency, distinguishing one-time scanned data, or protecting the hot working set can be better.

## 17. LRU, LFU, and FIFO

| Policy | Information used for decisions | Advantages | Limitations |
|---|---|---|---|
| FIFO | Load order | Simple, low update cost | Ignores recent accesses |
| LRU | Most recent use time | Exploits temporal locality | Vulnerable to scan pollution; updates metadata on every hit |
| LFU | Access frequency | Retains heavily used items | Formerly hot pages may stay too long; requires aging handling |
| OPT | Next use in the future | Optimal fault count for known traces | Not online |
| Clock | Reference bit and circular pointer | Approximates LRU at low cost | Does not maintain exact recency order |

LFU (Least Frequently Used) evicts the item with the lowest access frequency. It can retain a page that was once very hot even if no longer used, so it usually needs an aging mechanism or historical weight decay.

FIFO cares only about load time, whereas LRU cares about most recent access time. These two orders can differ greatly.

## 18. Clock and Second Chance

Clock is an approximation policy for LRU, typically described as a circular ring of page frames and a pointer (hand).

Each frame has a reference bit \(R\):

- When a page is accessed, set \(R=1\).
- When a page needs to be replaced, inspect the frame at the pointer position.
- If \(R=0\), choose that frame as the victim.
- If \(R=1\), set \(R=0\), give the page a second chance, and advance the pointer to the next frame.

Conceptual pseudocode:

~~~text
chooseVictim():
    while true:
        frame = frames[hand]

        if frame.referenceBit == 0:
            victim = frame
            hand = next(hand)
            return victim

        frame.referenceBit = 0
        hand = next(hand)
~~~

Clock does not need to update an exact recency-order list after every hit. It uses the reference bit to approximate whether a page was used recently.

In the worst case, the pointer may scan across many frames before finding a victim. However, average cost is usually low and suited for systems managing many pages.

## 19. Reuse distance and LRU hits

The reuse distance of an access is the number of distinct pages accessed since the previous access to that same page.

With an LRU cache of capacity \(k\), an access is a hit if its reuse distance is smaller than \(k\), assuming the page was previously accessed and the cache started empty.

Example:

~~~text
A, B, C, A
~~~

Between the two accesses to A there are two distinct pages: B and C. The reuse distance of A is 2.

- With a 3-page cache, A can still remain in the cache: hit.
- With a 2-page cache, A has been pushed off the stack: fault.

Reuse distance helps construct miss ratios across multiple cache capacities from a single trace, without needing to re-simulate every capacity from scratch once the distance histogram has been collected.

## 20. Working set and thrashing

The working set is the set of pages used within a recent time window.

If the working set has \(w\) distinct pages:

- A cache with at least \(w\) frames can hold most of the working set.
- A cache smaller than \(w\) may continuously replace pages.
- When multiple processes compete for RAM, the combined working set can exceed the number of allocated physical frames.

Thrashing occurs when the system spends too much time handling page faults and replacing pages instead of doing useful work.

Some signs:

- Page faults surge sharply.
- I/O wait time increases.
- CPU utilization may drop even though the system is busy.
- Pages are continually loaded and then evicted again.
- Increasing load further can reduce throughput.

LRU or approximate policies can help maintain the working set, yet cannot overcome a combined working set exceeding RAM unless the system reduces the degree of multiprogramming or adjusts memory allocation.

## 21. LRU in hardware caches

CPU caches are typically organized by sets and associativity.

An address maps to a set; within that set there are several ways holding cache lines that can replace one another.

Ideal LRU in an \(a\)-way set needs to know the recent access order of at most \(a\) lines. When associativity is large, maintaining exact order can require significant metadata and logic.

Therefore, hardware may use:

- Tree-PLRU (pseudo-LRU).
- Reference bits.
- Approximate age-based policies.
- Random replacement.
- Adaptive policies based on access type.

One should not assume every CPU uses exact LRU. When analyzing hardware cache misses, check the architecture documentation or performance counters of the specific system.

## 22. LRU in operating systems and file caches

Operating systems may manage a page cache for file data and memory pages.

A page can be marked as referenced or modified (dirty). When evicting a page:

- A clean page can be evicted without writing back.
- A dirty page may need to be written to the device before reusing the frame.
- A page currently pinned or in use for I/O may not yet be eligible for eviction.

Therefore, practical policies do not only minimize page fault counts. They must also consider write cost, page reclaimability, pending I/O, and fairness among processes.

Many operating systems use multiple lists or reference counters to approximate recency instead of maintaining an exact LRU list for every page at all times.

## 23. Variants against scan pollution

A large scan can push hot items out of the cache. Several variants attempt to distinguish new accesses, repeated accesses, and high-frequency accesses.

Examples:

- **LRU-K:** uses the timestamps of the last \(K\) accesses to evaluate reuse level.
- **2Q:** uses multiple queues to separate newly entered items from items that have been reused.
- **ARC:** adapts between recency and frequency groups.
- **Segmented LRU:** splits the cache into regions to control new items and reused items.

These variants have more complex metadata and logic. They can improve certain workloads yet are not guaranteed to beat LRU on all sequences.

When selecting a policy, use representative traces and compare miss ratio, write count, latency, and management overhead.

## 24. Simulating page replacement policies

A simulator can accept:

- Page sequence.
- Cache capacity.
- Replacement policy.
- Initial cache state.

Simple pseudocode simulating LRU using list order:

~~~text
simulateLRU(requests, capacity):
    cache = empty list
    faults = 0

    for page in requests:
        if page is in cache:
            remove page from cache
            insert page at front
        else:
            faults = faults + 1

            if size(cache) == capacity:
                remove last page

            insert page at front

    return faults
~~~

Using a plain list can take \(O(k)\) to find and remove a page. It is suitable for explaining or simulating small caches.

High-performance implementations use a hash map and doubly linked list for \(O(1)\) expected cost per request.

## 25. Comparing LRU with OPT on a trace

For the sequence:

\[
1,2,3,1,4,1,2,5,1,2,3,4
\]

and a 3-page cache:

- LRU has 8 faults according to the simulation above.
- OPT can have 7 faults by evicting the page whose next use is furthest away.

OPT uses future information, so it can choose better victims on a known trace.

A difference of one fault in this example does not prove LRU is always within a small ratio of OPT. Competitive analysis provides a worst-case guarantee for all sequences; a specific trace only reflects that workload.

## 26. Evaluating policies using traces

A page replacement experiment should record:

- Total number of requests.
- Number of distinct pages.
- Cache capacity.
- Number of hits and faults.
- Miss ratio.
- Number of evicted pages.
- Number of dirty-page writes, if any.
- Metadata cost of the policy.
- Simulation time or actual access time.

Multiple trace types should be tested:

1. Repeating a small working set.
2. Sequential scan of a large set.
3. Uniform random accesses.
4. Skewed distribution accesses with some hot pages.
5. Working set changing across phases.
6. Sequences with hot phases interspersed with long scans.

The same trace and same cache capacity must be run for all policies. If the initial cache is non-empty, the initial state must be standardized.

## 27. Procedure for selecting a cache policy

When designing or evaluating a cache, carry out:

1. Identify the replacement unit: page, cache line, block, or object.
2. Identify cache capacity and initial state.
3. Collect representative request sequences.
4. Compute hit ratio and miss ratio of the current policy.
5. Use OPT on known traces as a reference benchmark if appropriate.
6. Simulate FIFO, LRU, and approximate policies.
7. Check working set and reuse distance.
8. Consider write cost when evicting dirty items.
9. Measure metadata and policy update overhead.
10. Check for scan pollution and thrashing.
11. Test multiple cache capacities to observe the relationship between capacity and faults.
12. Use the stack property to verify LRU results.
13. Evaluate actual execution time, not only fault counts.
14. Select a policy suited to the workload and system constraints.

## 28. Common mistakes

- **Confusing cache miss with page fault in every system.** Page fault is a virtual/page management concept; cache misses can occur at many other levels.
- **Treating LRU as knowing the future.** LRU only uses access history.
- **Treating OPT as a directly deployable policy.** OPT needs to know the future request sequence.
- **Not updating recency on a hit.** This is an error that breaks LRU simulation.
- **Running FIFO and drawing conclusions about LRU.** The two policies have different replacement rules.
- **Assuming increasing cache always reduces faults for every policy.** FIFO can suffer from Belady's anomaly; LRU has the stack property.
- **Assuming LRU is always optimal.** LRU does not achieve minimum faults on every trace.
- **Ignoring metadata cost.** Exact LRU needs to update state on every hit.
- **Failing to handle duplicate keys or dirty pages.** Real systems may have to consider write-back and I/O cost.
- **Testing only a single trace.** A single workload does not represent all access patterns.
- **Optimizing only miss ratio.** Miss latency, write counts, and policy update costs also matter.
- **Ignoring working set.** If the working set exceeds cache capacity, continuous page replacement can occur even if the policy is implemented correctly.

## 29. Self-check

### Question 1

A cache has 3 frames and uses the LRU policy. With sequence \(1,2,3,1,4\), which page is evicted when request 4 appears?

**Answer:** Page 2. After request 1 at step 4, the MRU-to-LRU order is 1, 3, 2; therefore page 2 is the least recently used page.

### Question 2

On what information does LRU decide the victim page?

**Answer:** Most recent access time in the past. The page that has gone unused for the longest time is evicted.

### Question 3

Why is OPT not an online algorithm?

**Answer:** OPT chooses the page whose next use is furthest away, so it needs to know future requests.

### Question 4

Which data structures help implement LRU with \(O(1)\) expected cost per request?

**Answer:** A hash map to locate nodes by key and a doubly linked list to move a node to MRU or remove the LRU node in \(O(1)\).

### Question 5

What does the stack property of LRU state?

**Answer:** For the same request sequence and empty initial state, the page set of an LRU cache of capacity \(k\) is always a subset of an LRU cache of capacity \(k+1\). Therefore, increasing capacity does not increase faults.

### Question 6

Why can a large data scan cause LRU to push hot pages out of the cache?

**Answer:** Each scanned page becomes recently used. If the number of scanned pages exceeds cache capacity, they can sequentially push out hot pages that were not accessed during the scan.

## Conclusion

Page replacement is the decision of choosing which data to evict when the cache is full. FIFO relies on load order, OPT relies on the future and serves as the offline optimal benchmark, while LRU evicts the page unused for the longest time. LRU exploits temporal locality and can be implemented with a hash map and doubly linked list, achieving \(O(1)\) expected cost per request. The stack property guarantees that increasing cache capacity does not increase LRU's faults; in the standard paging model, LRU also has a \(k\)-competitive guarantee against OPT when the cache holds \(k\) pages. However, LRU can suffer from scan pollution, working sets exceeding the cache, or high metadata overhead. Choosing a policy should be based on real traces, miss ratio, write cost, capacity, locality, and access latency at each memory tier.
