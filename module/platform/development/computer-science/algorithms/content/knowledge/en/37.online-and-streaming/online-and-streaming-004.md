# Page Replacement and Caching Strategies

**Page replacement** and **cache replacement** answer a shared question: when fast memory can hold only a limited number of items and a new item needs to be accessed, **which items should be kept and which evicted** to reduce future access costs?

In operating systems, items may be **memory pages** residing in RAM; in application caches, items may be disk blocks, objects, HTTP responses, query results, data chunks from an event stream, or records needing reuse. Different environments have their own mechanisms and costs, yet many replacement algorithms share a common model.

This lesson belongs to the **Online and Streaming** group, emphasizing that an **online algorithm** must decide when a request arrives **without knowing the future access sequence**. That is why we distinguish:

- **FIFO (First-In, First-Out):** replaces the item loaded into the cache earliest.
- **LRU (Least Recently Used):** replaces the item left unaccessed for the longest time.
- **Belady OPT/MIN:** given the full future access sequence, replaces the item whose next use is **farthest in the future**, or never used again; establishes the offline optimal bound under simple assumptions.
- **CLOCK / Second Chance:** uses a reference bit to approximate recency with suitable management overhead.
- **LFU and variants:** uses frequency instead of only most recent access time.
- **Adaptive strategies:** add item age, scan resistance, multiple cache levels, memory limits, and write-back policies.

The focus is on **correctness, page faults (misses), Belady's anomaly, the stack property, competitive analysis**, adversarial workloads, and a **standalone Java 17+ program** comparing FIFO/LRU/OPT on the same access sequence.

Guarantees and algorithms in the theoretical sections primarily use the model of **demand paging, a single k-frame cache, equal-sized pages, unit cost 1 per miss, no prefetching, no pinned pages, and an initially empty cache**. When extending to real systems, the changed assumptions must be stated anew.

## 1. The Online Paging Model

Given a page access request sequence:

**σ=(p₁,p₂,...,pₙ).**

The cache can hold at most **k distinct pages**. For each request pᵢ:

1. If pᵢ is already in the cache, it is a **hit**: served immediately without loading a page into a new frame.
2. If pᵢ is not in the cache, it is a **miss**: the needed page must be loaded into the cache (or handled directly if k=0).
3. When the cache is full and a miss occurs, choose a page currently in the cache to **evict** before admitting the new page.
4. After each step, the cache holds at most k distinct pages.

In the simple model, the objective is:

**minimize the number of misses over the entire sequence σ.**

If n>0, the hit rate is computed as:

**hitRate=hits/n**,

and:

**missRate=misses/n**.

When n=0, both rates have a zero denominator and must be defined separately or marked "not applicable"; do not print 0/0 and treat it as an exact measurement.

### Two Components Not to Confuse

**Replacement policy** decides the **victim page** when a frame must be freed.

**Admission policy** decides **whether the newly requested page should enter the cache at all**. Classical demand paging assumes every missed page must be admitted; an application cache may allow bypassing admission for low-value objects.

When changing the admission policy, you are studying a different problem; optimality proofs for demand paging do not necessarily apply unchanged.

## 2. Online, Offline, and Future Information

An **online** algorithm must decide at step i using information known up to that point:

**p₁,...,pᵢ**, current cache contents, and internal state.

It must not know the exact pᵢ₊₁,...,pₙ, unless predictive information is explicitly specified in the problem.

An **offline** algorithm may know all of σ before making decisions. In the model of equal-sized pages, a single k-frame cache, and equal miss costs, **Belady MIN** is an optimal offline policy.

### Why Still Need OPT If It Cannot Run Online?

- Serves as a **lower bound** on the number of misses any valid policy can achieve on that trace.
- Measures the gap between a current policy and an **ideal baseline**.
- Verifies correctness of simulation algorithms.
- Serves as the benchmark for studying **competitive analysis**.

OPT is **not** an oracle operating system that can be deployed directly for unseen future traces. Using OPT results on a past log to claim a real system will always achieve OPT in the future is wrong.

## 3. Hits, Misses, and Real-World Costs

**Hit** means the page/item is served from the cache layer under analysis.

**Miss** means having to look in a lower layer or perform extra work. In virtual memory, a page fault may trigger disk I/O or only a mapping update depending on cause and state; not all page faults have the same cost.

In a model with miss cost c_m and hit cost c_h, a rough time cost may be:

**TotalCost≈hits·c_h + misses·c_m + cache management overhead.**

If an evicted page is dirty and requires write-back, eviction cost may also include **writing data out to storage**. In that case, minimizing misses alone need not minimize latency or I/O bytes.

### Three Miss Categories for Diagnosis

- **Compulsory/cold miss:** the first access to an item, when it has never been loaded.
- **Capacity miss:** the working set of needed data exceeds cache capacity.
- **Conflict miss:** in set-associative or restricted-mapping caches, multiple items compete for the same frame group even though space remains in other groups.

This lesson's **k-frame fully associative cache** model has no conflict misses from set mapping. Do not extrapolate a miss trace in that model as a complete explanation of real CPU caches or TLBs.

## 4. FIFO: First-In, First-Out

**FIFO** tracks the order in which pages **were loaded into the cache**. When a miss occurs on a full cache, it evicts the page loaded earliest, regardless of whether that page was recently accessed.

Each time a new page is loaded, it is placed at the tail of the queue. The page at the head of the queue is the first candidate for eviction.

### Pseudocode

~~~text
FIFO(requests, capacity):
    resident = empty set
    queue = empty FIFO queue
    misses = 0

    for page in requests:
        if page in resident:
            continue

        misses++

        if capacity == 0:
            continue

        if resident has capacity pages:
            victim = queue.pop_front()
            resident.remove(victim)

        resident.add(page)
        queue.push_back(page)

    return misses
~~~

### Invariants

After every request:

- `resident` and `queue` contain the exact same pages.
- Each page appears at most once.
- `queue` is ordered by **most recent load time** (not hit time).
- Page count never exceeds `capacity`.

### Complexity

With a standard hash set and deque, each request takes **O(1) expected** time, so **O(n) expected** total, with O(k) auxiliary memory beyond input.

If implemented with an array where every hit check scans k pages, a different implementation can take **O(nk)** time even though the policy name is still FIFO. Distinguish the **policy** from the **implementation data structure**.

## 5. Fundamental Weakness of FIFO

FIFO ignores recent usage times. A hot page accessed repeatedly yet loaded long ago can still sit at the front of the queue and get evicted.

Example with cache k=3, initially holding in FIFO order:

**[A,B,C]** from oldest to newest.

If A gets hit many times, the order remains:

**[A,B,C]**.

When a miss occurs on page D:

- FIFO evicts **A**.
- Cache becomes **[B,C,D]**.

The policy does not realize A may have been used right before D. This can increase misses on workloads with strong **temporal locality**.

### FIFO Is Simple but Not Always Optimal

Pros:

- Easy to implement with a queue.
- No order updates needed on hits.
- Low management cost per eviction with suitable structures.

Cons:

- Ignores recent reuse information.
- Can exhibit **Belady's anomaly**: increasing cache capacity increases FIFO misses on the same trace.
- Certain repeating patterns cause poor victim selection.

## 6. LRU: Least Recently Used

**LRU** evicts the page whose **most recent access lies furthest in the past**.

On every hit, the accessed page is moved to **most recent**. On a miss when the cache is full, it evicts the page **oldest by access time**, then inserts the new page as most recent.

### Pseudocode

~~~text
LRU(requests, capacity):
    cache = ordered map from LRU to MRU
    misses = 0

    for page in requests:
        if page in cache:
            move page to MRU end
            continue

        misses++

        if capacity == 0:
            continue

        if cache is full:
            remove LRU entry

        insert page as MRU

    return misses
~~~

**LRU ≠ FIFO**: both maintain an order, but FIFO changes order **only on load**, whereas LRU updates order **on hits too**.

### Java Implementation

`LinkedHashMap` with **`accessOrder=true`** maintains access order; calling `get` on an existing key updates the order and moves the entry to the MRU end. When the cache is full, the first entry of the iterator is the LRU entry.

With standard `HashMap`/`LinkedHashMap`, lookup and update cost **O(1) expected** time, **O(n) expected** total, and O(k) memory.

### When LRU Helps

LRU exploits **temporal locality**: a recently used page tends to be reused soon.

However, LRU does not understand data semantics. A sequential scan over many fresh pages can push old hot pages out of the cache.

## 7. Belady OPT/MIN: Farthest Next Use

With the entire sequence σ known upfront, after a miss when the cache is full, **Belady OPT** evicts the page whose next access lies **farthest in the future**.

If a page will **never be accessed again**, prioritize evicting it: its next access time is **+∞**.

### Pseudocode

~~~text
OPT(requests, capacity):
    cache = empty set
    misses = 0

    for each position i:
        page = requests[i]

        if page is already cached:
            continue

        misses++

        if capacity == 0:
            continue

        if cache is full:
            for each cached page q:
                next(q) = first position j>i with requests[j]=q
                          or +infinity if no later use
            victim = a cached page maximizing next(q)
            evict victim

        insert page

    return misses
~~~

### Victim Selection Example

Cache k=3 currently holds A, B, C; a miss occurs on page D. Future segment:

~~~text
... A, B, X, A, Y, C, ...
~~~

Next reuse times:

- A: earliest.
- B: next.
- C: latest.

OPT evicts **C** because keeping C yields no benefit before A and B are reused. If a page never appears again, OPT evicts that page even more readily.

### Computational Cost

A naive version scanning the whole suffix for every victim can be very slow. The Java implementation below:

1. Scans the trace **from right to left** to precompute `nextUse[i]`.
2. Stores the next occurrence time for each resident page.
3. On a full-cache miss, scans at most k pages to pick the farthest `nextUse`.

Runtime is **O(nk) expected** with a hash map for preprocessing and lookup, and O(n+k) memory. This is the cost of the **offline simulator**; it does not alter the miss optimality of the policy.

## 8. Why Is OPT Offline Optimal?

The **exchange argument** is the classic proof.

Consider the first point where an optimal replacement schedule O* differs from MIN's rule on a full-cache miss. Suppose:

- MIN wants to evict page x with the farthest next use.
- O* evicts a different page y, keeping x.

The next use of y is **no later than** x's, because MIN chose x as the farthest.

We can modify schedule O* to evict x at that step and keep y, then resynchronize with the original schedule at an appropriate point at or before the next request for x. Before that time, keeping y instead of x causes no extra miss since x has not yet been requested, while requests to y may be served better.

Because total misses do not increase, there exists an optimal schedule agreeing with MIN's choice at that step. Repeating this exchange for subsequent differences yields an optimal schedule matching every choice of MIN.

### Scope of the Proof

The argument assumes:

- Pages have **the same size**.
- Every miss has **the same cost**.
- No differing prefetch/writeback costs.
- Cache holds at most k pages and serves **on demand**.
- The request sequence is known **in full**.

With variable-sized pages or unequal fetch costs, the farthest-next-use eviction policy is **not automatically optimal**. One must formulate weighted caching, file caching, or another suitable model.

## 9. Classic Sequence Demonstrating Belady's Anomaly

Consider the 12-request sequence:

~~~text
1 2 3 4 1 2 5 1 2 3 4 5
~~~

The cache starts empty. The table below records **miss (M)** or **hit (H)** for FIFO k=3 and FIFO k=4. Queue order is written **old → new**.

| Step | Page | FIFO k=3 | Queue k=3 | FIFO k=4 | Queue k=4 |
| ---: | ---: | :---: | --- | :---: | --- |
| 1 | 1 | M | [1] | M | [1] |
| 2 | 2 | M | [1,2] | M | [1,2] |
| 3 | 3 | M | [1,2,3] | M | [1,2,3] |
| 4 | 4 | M | [2,3,4] | M | [1,2,3,4] |
| 5 | 1 | M | [3,4,1] | H | [1,2,3,4] |
| 6 | 2 | M | [4,1,2] | H | [1,2,3,4] |
| 7 | 5 | M | [1,2,5] | M | [2,3,4,5] |
| 8 | 1 | H | [1,2,5] | M | [3,4,5,1] |
| 9 | 2 | H | [1,2,5] | M | [4,5,1,2] |
| 10 | 3 | M | [2,5,3] | M | [5,1,2,3] |
| 11 | 4 | M | [5,3,4] | M | [1,2,3,4] |
| 12 | 5 | H | [5,3,4] | M | [2,3,4,5] |

Total:

**FIFO k=3 has 9 misses**.

**FIFO k=4 has 10 misses**.

Increasing cache size from 3 to 4 frames **increases misses from 9 to 10** on the same request sequence and same FIFO policy.

This is **Belady's anomaly**.

### Conditions to Call It an Anomaly

One must compare using the same:

- Access sequence.
- FIFO policy.
- Corresponding initial state, here an empty cache.
- Same miss-counting model.

Do not compare two different workloads and attribute it to an anomaly from increasing cache size.

## 10. LRU and OPT on the Same Sequence

On the classic Belady trace:

~~~text
1 2 3 4 1 2 5 1 2 3 4 5
~~~

Results:

| Algorithm | k=3 | k=4 |
| --- | ---: | ---: |
| FIFO | **9** | **10** |
| LRU | **10** | **8** |
| OPT | **7** | **6** |

**Do not conclude LRU always has fewer misses than FIFO.** At k=3 on this trace, FIFO has 9 misses while LRU has **10 misses**. LRU does not dominate FIFO on all inputs.

**Do not conclude OPT can be used online.** OPT achieves the ideal bounds 7 or 6 by knowing the future. Using OPT to evaluate online policy costs is valid, but never treat OPT as an executable solution when the trace is unknown.

### When Does Increasing k for the Same Policy Never Increase Misses?

Not every policy has the **stack property**. LRU does; FIFO does not. Hence LRU avoids this kind of anomaly in the standard demand paging model.

## 11. The Stack Property of LRU

A policy has the **stack/inclusion property** if, after the same request prefix with matching initial states, the cache set of capacity k is always a **subset** of the cache of capacity k+1:

**C_k(t)⊆C_{k+1}(t)**.

LRU satisfies this condition because:

- Cache k stores the **k most recently accessed distinct pages**.
- Cache k+1 stores the **k+1 most recently accessed distinct pages**.
- The list of k most recent pages is part of the list of k+1 most recent pages.

Therefore if an access hits in cache k, it also hits in cache k+1; equivalently:

**misses_LRU(k+1)≤misses_LRU(k)**

for the same trace and cold-start.

### Does Not Mean "LRU Always Beats Every Policy"

The stack property only compares **LRU with LRU itself** across capacities. It does not prove LRU always incurs fewer misses than FIFO, CLOCK, or LFU at the same k.

### OPT Also Never Increases Misses With a Larger Cache

Even without invoking a specific OPT simulator, the set of feasible replacement schedules with k+1 frames includes all schedules with k frames. Hence:

**OPT(k+1)≤OPT(k)**.

This is a property of **optimal values**, not a guarantee that every online policy shares the same monotonicity.

## 12. Using OPT to Measure Online Policy Gap

Given trace σ and capacity k, let:

**F_A(σ,k)** be the number of misses of algorithm A.

**F_OPT(σ,k)** be the offline optimal number of misses.

Because OPT is optimal for this objective:

**F_OPT(σ,k)≤F_A(σ,k)**

for every valid policy A in the same model.

If OPT>0, an experimental ratio can be computed:

**ratio(σ)=F_A(σ,k)/F_OPT(σ,k)≥1**.

On the Belady trace with k=3:

- FIFO/OPT = 9/7 ≈ 1.2857.
- LRU/OPT = 10/7 ≈ 1.4286.

With k=4:

- FIFO/OPT = 10/6 ≈ 1.6667.
- LRU/OPT = 8/6 ≈ 1.3333.

These ratios describe only **one specific trace**. They **do not by themselves prove** a worst-case competitive ratio for all traces.

### When OPT=0

With an initially empty cache, there are no misses on an empty trace; the ratio 0/0 is undefined. In a warm-start model, OPT=0 can occur on traces that access only pre-cached pages.

When OPT=0, report counts directly, or use a guarantee definition **with an additive constant** instead of arbitrarily setting ratio=1.

## 13. Competitive Analysis: Against an Offline Adversary

An online paging algorithm A is called **c-competitive** in miss count if there exists a constant b (independent of trace length/details) such that for all valid σ:

**F_A(σ,k)≤c·F_OPT(σ,k)+b**.

Here A and OPT have **the same capacity k**, unless resource augmentation is explicitly stated.

Meaning:

- **c** describes the multiplicative worst-case factor.
- **b** absorbs startup discrepancies, the first phase, or fixed costs.
- The quantifier **"all traces"** makes the definition much stronger than averaging over a few real logs.

### Classic Results

In the standard paging model with k≥1:

- LRU has a **k-competitive** guarantee (with an appropriate additive constant).
- FIFO also has a **k-competitive** guarantee under standard analysis, though its proof and state invariants need not resemble LRU's.
- Factor **k** is a classic lower bound for **deterministic** paging algorithms with k frames in the appropriate adversary model.

The factor k can be quite large, yet remains useful because it requires no assumptions about future traces or input distributions.

Do not apply this statement to k=0, to caches with weighted/variable-sized pages, or to workloads allowing prefetching without rebuilding the model.

## 14. Analyzing LRU via Phases and Marking

One way to understand LRU's competitive result is to partition the trace into **phases**, each containing **at most k distinct pages** and maximal under that condition.

When a new request introduces the (k+1)-th distinct page, a new phase begins.

Within each phase, LRU never needs to evict a page already accessed in that phase to serve a page **not yet seen in that phase**, because it can always evict an "unmarked" page from the previous phase or less recent pages.

Therefore LRU incurs at most **k misses per phase**.

A standard argument over consecutive phases—the k pages of a complete phase plus the new page starting the next phase—gives an offline lower bound **linear in the number of phases** (up to a startup constant). Combining the two bounds yields:

**F_LRU(σ)≤k·F_OPT(σ)+O(k)**.

### Avoid Confusing FIFO's Proof

FIFO may have a k-competitive guarantee, yet **it is not a stack policy**. Do not take LRU's invariant ("the cache always holds the k most recently accessed pages") and attach it to FIFO.

When a formal proof for FIFO is needed, use an analysis tailored to page faults/queues, without pretending FIFO marks pages by recency like LRU.

### Why Must Deterministic Online Suffer Adversarial Inputs?

With a universe of at least k+1 pages, an adversary knowing a deterministic algorithm's cache state can repeatedly request a page missing from that cache, causing frequent online faults. Offline sees the entire sequence and can choose better victims.

Lower-bound statements must specify the adversary model, initial cache, capacity, and randomness model; they do not imply every real workload hits ratio k.

## 15. Randomized Paging and Randomness-Aware Adversaries

Randomized algorithms choose victims probabilistically or use randomized structures.

A **randomized marking** strategy can achieve an expected competitive ratio of **O(log k)** in a suitable **oblivious** adversary model (where the trace does not change in reaction to the algorithm's random choices).

Exact bounds also depend on the competitive ratio definition, additive constants, and algorithm construction.

### Why Does the Adversary Model Matter?

- **Oblivious adversary** chooses the trace independently of the algorithm's actual coin flips.
- **Adaptive adversary** can react to the algorithm's decisions; depending on observability, guarantees may be weaker.

Do not transfer an O(log k) bound from one adversary model blindly to all models, especially if the adversary knows the random bits upfront.

### RANDOM Eviction Does Not Automatically Have a Good Bound

"Picking a random page to evict" is one specific policy, not synonymous with a proved **randomized marking algorithm**. Claiming a competitive factor requires the specific algorithm and its corresponding proof.

## 16. CLOCK / Second Chance

**CLOCK** reduces the overhead of maintaining exact LRU order by storing a **reference bit** per frame and a "clock hand" pointing to the next slot to inspect.

When a page is accessed:

- On a hit, set that page's reference bit to 1.
- When an eviction is needed, scan from the hand position:
  - Bit=1: reset to 0, advance, giving a "second chance."
  - Bit=0: select that page as the victim.
- After replacement, advance the hand according to a consistent implementation rule.

### Pseudocode

~~~text
CLOCK_ON_MISS(page):
    if cache still has an empty slot:
        place page in a free slot
        reference_bit[slot] = 1
        return

    while reference_bit[hand] == 1:
        reference_bit[hand] = 0
        hand = (hand + 1) mod capacity

    evict slot at hand
    store page in that slot
    reference_bit[hand] = 1
    hand = (hand + 1) mod capacity
~~~

### This Is an Approximation of LRU, Not LRU

CLOCK does not maintain exact access order. Two pages both having bit=1 can differ greatly in recency. CLOCK's miss count can differ from LRU on the same trace.

A single miss step may have to scan many slots; with a sweep clearing bits to find a victim, worst-case management cost can be **O(k)** in a typical implementation, though average cost on many workloads is small.

### Real Systems

CLOCK variants may consider dirty bits, referenced bits, aging, multiple lists, and kernel-specific strategies. Do not equate the two-line CLOCK model here with the full memory management implementation of a specific operating system.

## 17. LFU: Least Frequently Used

**LFU (Least Frequently Used)** finds the page with the smallest cumulative or windowed access count and evicts it.

Pros:

- If popularity is stable, frequently used pages can stay cached long-term.
- Can resist occasional one-off accesses better than LRU.

Cons:

- **Cache pollution from old history:** a once-hot page now cold can keep a high counter indefinitely.
- Requires **aging/decay** so recent data outweighs distant history.
- Tie-breaking among equal-frequency pages must be defined.
- A policy counting only global frequency can miss workload phase shifts.

### Windowed / Aging LFU

Counters can be decayed over time, tracked over a sliding window, or kept in an approximate frequency sketch. Each option trades off CPU, RAM, and estimation accuracy.

One cannot infer from the name LFU alone that it always beats LRU or has a good competitive ratio on **all** traces.

## 18. Temporal Locality, Working Set, and Phase Changes

**Temporal locality:** an item accessed recently is likely to be accessed again soon.

**Spatial locality:** items near the accessed location may be used next; relates to choosing block/page sizes and prefetching.

**Working set** is the set of pages used within a recent reference window. If the cache is large enough to hold the current phase's working set, misses can drop sharply after initial compulsory loads.

### Workload Phase Changes

For example, an application initially uses mostly:

**A,B,C**,

then shifts to:

**D,E,F**.

LRU can adapt by pushing out the old phase's pages as the new phase repeats.

LFU without aging may cling to old pages with large counts, slowing adaptation.

### No Single Policy Wins Every Sequence

On scan workloads, LFU or admission control can beat LRU. On repeating workloads with strong recency, LRU can beat FIFO. On adversarial traces, every online policy has limits.

Policy choice should therefore be driven by **locality type and cost objectives**, not a generic ranking table.

## 19. Scan Pollution and Scan-Resistant Strategies

An application often reuses two hot pages A, B, yet occasionally reads a sequence of fresh pages:

~~~text
A B A B | X1 X2 X3 X4 X5 X6 ... | A B
~~~

If the cache is small and every new scan page is loaded, LRU may evict A and B during the scan. Upon returning to A and B, both miss.

Some practical strategies:

- **Bypass / admission policy:** do not cache pages predicted to be used only once.
- **2Q, segmented LRU:** use probationary and protected segments to separate new pages from reused ones.
- **ARC or adaptive variants:** balance recency and frequency signals based on workload history.
- **Readahead / prefetch:** reduces latency on sequential reads, but must weigh I/O cost, bandwidth, and pollution.

These policies have important implementation details. Do not assume they share LRU's competitive ratio without a proof under the chosen model.

### Why Are Scans Hard for LRU?

LRU looks only at **last access time**, without knowing whether new page X_i will be reused. Seeing a single X_i newer than A, it may keep X_i and evict A even though A is truly more important.

## 20. Write-Through, Write-Back, and Dirty Eviction

In caches holding mutable data, the write policy affects total cost:

**Write-through:** writes changes down to the lower layer immediately according to a defined synchronization policy.

**Write-back:** keeps dirty data in the cache and writes it to the lower layer only on eviction/flush or another trigger.

**Write-allocate:** on a write miss, loads the block into cache and then updates it.

**No-write-allocate:** on a write miss, may forward the write to the lower layer without caching the block.

### Implications for Replacement

If evicting a dirty page requires writing data back, two victims with the same reuse probability can have different eviction costs.

In the unit-miss model, "farthest next use" OPT minimizes miss count. In a dirty/writeback model, the same policy **need not minimize total I/O cost**.

One cannot compare fault counts while ignoring dirty writes and conclude which policy is faster in wall-clock time.

## 21. Variable Item Sizes and Cache Hierarchies

The k-frame model implicitly assumes **every page occupies one frame**. In an object cache, item sizes can vary wildly:

- Object A: 1 KB.
- Object B: 1 MB.
- Cache limit: 2 MB.

Evicting "one object" is not equivalent to freeing one frame. The policy must consider **byte size**, admission, fragmentation, and possibly hit costs.

In multi-level caches like L1/L2/L3 or RAM/SSD/disk:

- A miss at one level may be a hit at a lower level.
- Policies at different levels interact.
- System inclusion/exclusion properties may differ from pure LRU's stack property.
- The system-wide goal may be latency, bandwidth, energy, or tail latency, not merely miss count.

Therefore **do not transfer single-level paging theory straight to multi-level systems** without redefining the cost model.

## 22. Prefetching, Prediction, and Online Nature

**Prefetching** loads a page before it is directly requested. When predictions are right, request latency can drop; when wrong, cache pollution and I/O rise.

A policy using a learned prediction model is still online in the sense that decisions rely on past information and imperfect forecasts. It **is not offline OPT**, unless it knows the exact entire future trace.

### Can Predictions Be Leveraged in Competitive Analysis?

There exist **learning-augmented online algorithms** models measuring prediction error, robustness when predictions are bad, and consistency improvements when predictions are accurate. Guarantees depend on how prediction quality is defined, the comparison framework, and the specific algorithm.

Do not simply replace true future with predicted `nextUse` and claim Belady MIN's optimality bound still holds. Wrong predictions can evict the wrong page.

## 23. Policy Comparison Table

| Policy | Data used to choose victim | Pros | Limitations |
| --- | --- | --- | --- |
| FIFO | Load time | Simple, low overhead | Ignores recent hits; Belady anomaly |
| LRU | Recent access time | Exploits temporal locality; stack property | Scan pollution; recency updates |
| OPT/MIN | Next future access | Fewest offline misses in standard model | Cannot run online when future is unknown |
| CLOCK | Reference bit and hand scan | Approximates recency, moderate overhead | Not exact LRU; scan overhead |
| LFU | Access frequency | Retains popular pages | Historical counts can go stale; aging |
| 2Q / segmented | Recency across multiple segments | Separates new pages from reuse | More parameters and state |
| Random eviction | Randomness | Simple in some setups | No strong guarantee by itself |

### Simulation Cost on n Requests, k Frames

**Java FIFO:** O(n) expected time, O(k) auxiliary memory.

**Java LRU:** O(n) expected time, O(k) auxiliary memory.

**Java OPT:** O(nk) expected time and O(n+k) auxiliary memory via `nextUse` preprocessing.

These are costs of **specific implementations**, not lower bounds for all ways to simulate each policy. When n=0 or k=0, the methods have safe dedicated handling paths.

## 24. Java 17+ Example: Same Trace, Three Policies

The following program accurately simulates the **demand paging, equal-size pages, unit cost 1 per miss, initially empty cache** model.

- **`fifo`:** uses `HashSet` resident + `ArrayDeque` in load order.
- **`lru`:** uses `LinkedHashMap` with `accessOrder=true` to evict least-recently-used.
- **`beladyOpt`:** preprocesses `nextUse` via a reverse scan; maintains future `nextUse` for resident pages and evicts the page with the farthest next use.
- **`show`:** runs all three on the same input and prints miss counts; checks the invariant that offline OPT cannot do worse than a valid policy.
- **`main`:** 9 test suites covering the anomaly, reuse, negative page IDs, k=0, empty input, and caches larger than distinct pages; then prints the Belady anomaly comparison.

**Save file: OnlinePagingPoliciesDemo.java**

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class OnlinePagingPoliciesDemo {

    record Stats(int hits, int misses) {}

    static void validate(int[] requests, int capacity) {
        Objects.requireNonNull(requests, "requests");
        if (capacity < 0) {
            throw new IllegalArgumentException(
                    "capacity must be nonnegative");
        }
    }

    // FIFO: hits DO NOT change the loading order.
    // Expected O(n) time, O(k) extra memory.
    static Stats fifo(int[] requests, int capacity) {
        validate(requests, capacity);

        Set<Integer> resident = new HashSet<>();
        Deque<Integer> queue = new ArrayDeque<>();
        int misses = 0;

        for (int page : requests) {
            if (resident.contains(page)) {
                continue;
            }

            misses++;

            if (capacity == 0) {
                continue;
            }

            if (resident.size() == capacity) {
                int victim = queue.removeFirst();
                resident.remove(victim);
            }

            resident.add(page);
            queue.addLast(page);
        }

        return new Stats(requests.length - misses, misses);
    }

    // LRU: accessOrder=true means get() refreshes recency.
    // Expected O(n) time, O(k) extra memory.
    static Stats lru(int[] requests, int capacity) {
        validate(requests, capacity);

        LinkedHashMap<Integer, Boolean> cache =
                new LinkedHashMap<>(16, 0.75f, true);
        int misses = 0;

        for (int page : requests) {
            if (cache.get(page) != null) {
                continue;
            }

            misses++;

            if (capacity == 0) {
                continue;
            }

            if (cache.size() == capacity) {
                Iterator<Integer> iterator =
                        cache.keySet().iterator();
                iterator.next();
                iterator.remove();
            }

            cache.put(page, Boolean.TRUE);
        }

        return new Stats(requests.length - misses, misses);
    }

    // MIN/OPT: needs the ENTIRE future request sequence.
    // O(n*k) expected time, O(n+k) memory.
    static Stats beladyOpt(
            int[] requests, int capacity) {

        validate(requests, capacity);

        int n = requests.length;

        // nextUse[i]: next index j>i with same page,
        // or n when page is never requested again.
        int[] nextUse = new int[n];
        Map<Integer, Integer> nextPosition =
                new HashMap<>();

        for (int i = n - 1; i >= 0; i--) {
            int page = requests[i];
            nextUse[i] =
                    nextPosition.getOrDefault(page, n);
            nextPosition.put(page, i);
        }

        // Insertion order only fixes victim tie-breaking.
        Map<Integer, Integer> resident =
                new LinkedHashMap<>();

        int misses = 0;

        for (int i = 0; i < n; i++) {
            int page = requests[i];

            if (resident.containsKey(page)) {
                // Future index must change even after a hit.
                resident.put(page, nextUse[i]);
                continue;
            }

            misses++;

            if (capacity == 0) {
                continue;
            }

            if (resident.size() == capacity) {
                int victim = 0;
                int farthest = -1;

                for (Map.Entry<Integer, Integer> entry
                        : resident.entrySet()) {

                    if (entry.getValue() > farthest) {
                        farthest = entry.getValue();
                        victim = entry.getKey();
                    }
                }

                resident.remove(victim);
            }

            resident.put(page, nextUse[i]);
        }

        return new Stats(n - misses, misses);
    }

    static void show(
            String label, int[] requests, int capacity) {

        Stats fifoStats = fifo(requests, capacity);
        Stats lruStats = lru(requests, capacity);
        Stats optStats = beladyOpt(requests, capacity);

        if (optStats.misses() > fifoStats.misses()
                || optStats.misses() > lruStats.misses()) {
            throw new AssertionError(
                    "OPT cannot be worse than online");
        }

        System.out.println(
                label + " k=" + capacity
                + ": FIFO=" + fifoStats.misses()
                + ", LRU=" + lruStats.misses()
                + ", OPT=" + optStats.misses()
                + ", requests=" + requests.length);
    }

    public static void main(String[] args) {

        int[] classic = {
                1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5
        };

        int[] repeated = {
                1, 2, 1, 3, 1, 2, 4, 1, 2
        };

        show("Belady", classic, 3);
        show("Belady", classic, 4);

        show("Repeated", repeated, 2);
        show("Repeated", repeated, 3);

        show("Negative IDs",
                new int[] {-1, 0, -1, 2, -1, 0}, 2);

        show("Single page", new int[] {7, 7, 7, 7}, 1);

        show("Zero frames", repeated, 0);
        show("Empty", new int[] {}, 3);
        show("Roomy", repeated, 10);

        int fifo3 = fifo(classic, 3).misses();
        int fifo4 = fifo(classic, 4).misses();
        int lru3 = lru(classic, 3).misses();
        int lru4 = lru(classic, 4).misses();

        if (fifo3 != 9 || fifo4 != 10
                || lru3 != 10 || lru4 != 8) {
            throw new AssertionError(
                    "Unexpected Belady demonstration");
        }

        System.out.println(
                "Belady anomaly: FIFO(3)=" + fifo3
                + ", FIFO(4)=" + fifo4);

        System.out.println(
                "LRU monotonic example: LRU(3)=" + lru3
                + ", LRU(4)=" + lru4);
    }
}
~~~

Compile and run with **JDK 17 or higher**:

~~~bash
javac -encoding UTF-8 OnlinePagingPoliciesDemo.java
java OnlinePagingPoliciesDemo
~~~

**Exact sample output for the traces:**

~~~text
Belady k=3: FIFO=9, LRU=10, OPT=7, requests=12
Belady k=4: FIFO=10, LRU=8, OPT=6, requests=12
Repeated k=2: FIFO=8, LRU=7, OPT=6, requests=9
Repeated k=3: FIFO=6, LRU=4, OPT=4, requests=9
Negative IDs k=2: FIFO=5, LRU=4, OPT=4, requests=6
Single page k=1: FIFO=1, LRU=1, OPT=1, requests=4
Zero frames k=0: FIFO=9, LRU=9, OPT=9, requests=9
Empty k=3: FIFO=0, LRU=0, OPT=0, requests=0
Roomy k=10: FIFO=4, LRU=4, OPT=4, requests=9
Belady anomaly: FIFO(3)=9, FIFO(4)=10
LRU monotonic example: LRU(3)=10, LRU(4)=8
~~~

### Why Does OPT's Hit Handling Differ from FIFO's?

OPT must update the **next occurrence time** of a resident page whenever that page is accessed, including on a hit. If the cache holds p and we just accessed p at position i, the old `nextUse` may point to i, which is no longer in the future; failing to update it leads to choosing the wrong victim.

FIFO does not change load order on a hit. LRU updates access order on a hit. **The three policies have different state transitions despite all using maps/sets.**

### Tie-Breaking in OPT

If multiple pages never appear again, all have `nextUse=n`. Evicting any page in that group still achieves the optimal miss count for the remainder. The program chooses the first encountered when iterating the `LinkedHashMap` so results are deterministic.

### Zero-Capacity Cache

With k=0, there is nowhere to hold pages. Every request is a miss, even repeating the same page. This is a **reasonable simulation convention** for boundary testing; in a real system, "having no RAM frames" may prevent a process from serving requests, requiring different behavior specs.

### Are Negative Page IDs Valid?

Here page IDs are simply **`int` labels**. Negative labels have no physical memory meaning, yet they are valid inputs for a **general simulator**, verifying the code does not assume page IDs are always positive.

## 25. Verifying OPT via Exhaustive Dynamic Programming

Because OPT is such an important offline baseline, we should verify that the Belady implementation itself truly achieves the **minimum number of misses**.

For small traces, an independent oracle can be used:

**DP(i,C)** = minimum misses to serve the suffix from position i when the cache currently holds page set C.

Cases:

1. If i=n: **DP(i,C)=0**.
2. If pᵢ∈C: **DP(i,C)=DP(i+1,C)**.
3. If pᵢ∉C and |C|<k: **DP(i,C)=1+DP(i+1,C∪{pᵢ})**.
4. If pᵢ∉C and |C|=k>0:
   
   **DP(i,C)=1+min_{q∈C} DP(i+1,(C\\{q})∪{pᵢ})**.

5. If k=0: **DP(i,∅)=n−i**.

The oracle tries every victim on each miss, memoizes by (i, set C), and returns the lowest value.

### Why Is It Independent?

Belady greedily evicts the page with the farthest future next-use. DP **does not use this rule**; it tries **all victim choices**. Thus matching results across many short traces carry far higher testing value than duplicating the same greedy rule.

### Oracle Complexity

The number of cache states can grow combinatorially with page count and capacity, so DP is an **expensive oracle on large inputs**. Run it only on short traces with few distinct page IDs.

The Java demo does not invoke this oracle in its regular flow; a separate test harness can be built to cross-check random cases.

## 26. Random Testing and Metamorphic Testing

A good test suite should include:

- Empty sequence.
- Cache k=0, k=1, k larger than the number of distinct pages.
- One page repeated many times.
- Negative IDs, IDs equal to `Integer.MIN_VALUE`/`Integer.MAX_VALUE`.
- Two or more alternating pages.
- Sequences with cycles longer than capacity.
- Classic Belady's anomaly trace.
- Hot/cold phase shifts.
- Traces from 4–6 page IDs of length 5–12 to compare OPT against exhaustive DP.

### General Invariants

For the same request list and k:

**0≤misses≤n**.

**hits+misses=n**.

**misses_OPT≤misses_FIFO**.

**misses_OPT≤misses_LRU**.

If the cache starts empty and k is at least the number of distinct pages in the trace:

**misses=number of distinct pages** for all three policies.

If k=0:

**misses=n**.

### Metamorphic Properties

**Bijective page renaming:** miss counts remain unchanged for FIFO/LRU/OPT, because the algorithms compare page IDs only for equality.

**Increasing LRU capacity:** misses must not increase for the same trace.

**Increasing OPT capacity:** optimal misses must not increase.

**Increasing FIFO capacity:** **lacks** the property above, as Belady's anomaly proves.

**Inserting a duplicate request right after the same page:** for k>0 in demand paging, the added request may be a hit if no other eviction intervenes, yet it can still alter LRU recency and thus affect subsequent misses. Do not claim total misses across every suffix stay unchanged.

### Do Not Treat Random Tests as Proofs

Random tests can uncover bugs in simulations, yet only the **exchange proof** explains why Belady OPT holds for all traces in the model. Likewise, a thousand traces without an anomaly do not prove FIFO avoids anomalies.

## 27. Measuring Caches with Trace Replay and Benchmarks

To compare policies in practice:

1. Record the access sequence at the same granularity: page/block/object.
2. Specify cold-start vs. warm-start; whether prefetching is enabled.
3. Run every policy on **the same trace** and **the same capacity**.
4. Report misses, hits, and miss rate.
5. If dirty/write-back exists, also report write counts, bytes written, and I/O cost.
6. With multi-level caches, measure hits/misses per level and end-to-end latency.
7. Test phased workloads, sequential scans, bursts, loops, and key distributions.
8. Account for policy control overhead: data structures, synchronization, contention, GC.
9. Test varying capacities; FIFO in particular is not guaranteed monotonic in miss count.
10. If using offline OPT, clearly label it as a **future-knowing baseline**, not a directly deployable policy.

### Be Careful with Trace Sampling

If only a subset of accesses is sampled, the sampled sequence need not preserve temporal locality and working-set size. A policy may look better on a sampled trace yet perform worse on the full workload.

If a trace contains requests with different sizes and service times, miss count alone is insufficient to judge effectiveness. **Cost-weighted metrics** are needed.

## 28. Choosing a Strategy for Real Systems

**Choose FIFO** when simplicity and low overhead matter, miss count is not overly sensitive, or the workload lacks clear reuse patterns. Still test for anomalies and check SLAs.

**Choose LRU** when temporal locality is strong, cache metadata allows updating access order, and the workload is not overly vulnerable to scan pollution.

**Choose CLOCK** when you want to leverage reference bits and reduce exact LRU order maintenance overhead in an appropriate design.

**Choose aging LFU** when popularity is stable yet still needs to adapt over time; windowing and counter handling must be defined.

**Choose policies with probation/protected segments** when the hot set must be shielded from scans or one-off requests.

**Use OPT** for **offline evaluation on known logs**, not for making online decisions in production.

### No Single Workload-Independent "Best" Policy

A policy optimal in miss count on log A may not be optimal in latency on log B. A sound choice must weigh:

- Capacity and item sizes.
- Access patterns.
- Hit/miss/writeback costs.
- Tail latency and SLAs.
- Concurrent metadata update capability.
- CPU/RAM/I/O priorities.
- Stability during workload phase shifts.

## 29. Common Mistakes When Learning and Implementing

1. **Confusing FIFO with LRU:** FIFO hits do not change queue position.
2. **Calling OPT an online algorithm:** in reality it requires knowing the future.
3. **Evicting the earliest-used page in OPT:** must pick the farthest future reuse.
4. **Failing to prioritize pages never used again:** future next use must be treated as +∞.
5. **Forgetting to update OPT's `nextUse` on a hit:** leaves a stale future index.
6. **Not checking if the cache is full before evicting:** discards a page while free slots remain.
7. **Counting a hit as a miss just because the page was loaded earlier:** a miss occurs only if not resident at request time.
8. **Not bounding resident pages≤k:** simulation produces wrong results.
9. **Skipping k=0 handling:** fails with `queue.removeFirst` or iterator on an empty map.
10. **Computing `hitRate=hits/0` on an empty trace:** meaningless.
11. **Failing to specify cold vs. warm initial cache:** miss counts differ.
12. **Using a FIFO queue and re-enqueuing on hit:** accidentally turns it into another policy.
13. **Using `LinkedHashMap` with `accessOrder=false` for LRU:** gives only insertion order, not LRU.
14. **Using `cache.get` without proper null/return checking:** hit detection breaks if the map stores null.
15. **Claiming FIFO has no Belady's anomaly:** the 12-element example proves otherwise.
16. **Claiming LRU always has fewer misses than FIFO on every trace:** the k=3 trace gives LRU 10, FIFO 9.
17. **Claiming increasing k always reduces misses for every policy:** false for FIFO.
18. **Confusing LRU's stack property with requiring the code to "use a stack":** it is inclusion of resident sets across capacities.
19. **Measuring one trace and inferring a worst-case competitive ratio:** insufficient.
20. **Forgetting the additive constant in competitive analysis:** stating `c·OPT` can miss startup conditions.
21. **Applying the k-competitive bound to k=0 or weighted caches:** lacks required assumptions.
22. **Attaching the randomized marking bound to random victim eviction:** two different algorithms.
23. **Omitting the adversary type when stating expected bounds:** can make the claim false.
24. **Using CLOCK and assuming bit=1 means most recently accessed:** the reference bit stores only coarse information.
25. **Using LFU without aging and assuming it adapts well to phase shifts:** old counters cause pollution.
26. **Reporting only miss count without dirty writebacks:** misses total cost.
27. **Using the equal-size page model for variable-sized object caches:** evicting a victim may not free enough bytes.
28. **Confusing demand paging with prefetching:** admission policies and I/O counts differ.
29. **Confusing RAM cache hits with TLB hits:** two different caching layers.
30. **Thinking a cache of k=10 can hold 10 duplicate IDs:** capacity counts distinct pages.
31. **Calling OPT's miss count an upper bound:** it is a lower bound on misses of valid policies.
32. **Using Belady MIN to evaluate cost-weighted misses without proof:** no longer guaranteed optimal.
33. **Not reading only the prefix in online checks:** policy may accidentally peek at the future.
34. **Not testing negative page IDs or extreme IDs:** may expose bugs using IDs directly as array indices.
35. **Treating O(nk) OPT simulation cost as the complexity of every online policy:** two different tasks.
36. **Claiming `HashMap` operations are unconditionally worst-case O(1):** must distinguish expected vs. worst-case.
37. **Confusing cold misses with capacity misses:** misdiagnoses root causes.
38. **Counting repeated accesses to one page as multiple resident items:** caches store by distinct key.
39. **Not separating eviction policy from admission policy:** some caches do not necessarily cache every miss.
40. **Not checking feasibility before comparing with OPT:** a policy holding >k pages can look artificially low-miss.
41. **Equating a Java policy simulator's output with a specific OS kernel's behavior:** kernels have many layers and variants.
42. **Evaluating caches solely by asymptotic CPU complexity:** metadata overhead, locks, and tail latency also matter.

## 30. Practice Exercises with Answers

**Q1.** How does online paging differ from offline paging?  
**Answer:** Online does not know exact future requests; offline can inspect the entire trace.

**Q2.** On a FIFO hit, does queue order change?  
**Answer:** No.

**Q3.** On an LRU hit, what changes?  
**Answer:** That page becomes the newest by access time.

**Q4.** Which page does OPT evict when the cache is full?  
**Answer:** The page with the farthest next access or one never used again.

**Q5.** On the classic Belady trace, how many misses do FIFO k=3 and k=4 have?  
**Answer:** 9 and 10.

**Q6.** On the same trace, how many misses do LRU k=3 and k=4 have?  
**Answer:** 10 and 8.

**Q7.** What are OPT k=3 and k=4 on that trace?  
**Answer:** 7 and 6.

**Q8.** What is Belady's anomaly?  
**Answer:** Under the same policy/trace, increasing frame count increases misses; e.g., FIFO 9→10.

**Q9.** Does LRU have this kind of anomaly?  
**Answer:** No in the standard model, thanks to the stack/inclusion property.

**Q10.** What if k=0 and there are 100 requests?  
**Answer:** The demand-paging simulation defines every request as a miss, totaling 100.

**Q11.** What if k is large enough to hold all distinct pages with cold-start?  
**Answer:** Each distinct page misses once on first access, and hits thereafter.

**Q12.** Why can't OPT be a directly executable online policy?  
**Answer:** It needs to know the future next-use of resident pages.

**Q13.** Suppose a trace gives FIFO=10, OPT=5; what is the empirical ratio?  
**Answer:** 2, though not automatically the worst-case competitive ratio.

**Q14.** What inequality does competitive analysis use?  
**Answer:** F_A(σ)≤c·F_OPT(σ)+b over all valid traces.

**Q15.** Does k-competitive LRU mean LRU always faults k times OPT?  
**Answer:** No, it is an upper bound with an additive constant; it can perform much better.

**Q16.** Does CLOCK maintain the exact LRU order?  
**Answer:** No, it uses reference bits and a clock hand to approximate it.

**Q17.** Why can LFU perform poorly when workloads change phase?  
**Answer:** Formerly hot pages keep high counters even after turning cold unless aged.

**Q18.** What is the complexity of the OPT simulator preprocessing `nextUse` and scanning k pages?  
**Answer:** O(nk) expected time, O(n+k) memory.

**Q19.** When objects have different sizes, is Belady MIN guaranteed optimal for total cost?  
**Answer:** No; the basic proof requires equal-sized pages and equal miss costs.

**Q20.** If a cache has dirty writes, is comparing miss counts alone enough?  
**Answer:** Not yet; writebacks and cost/latency must be considered.

**Q21.** Why does a long scan pollute LRU?  
**Answer:** Recently accessed new pages displace old hot pages before they are reused.

**Q22.** On an empty trace, how is hit rate computed?  
**Answer:** Do not divide by 0; report not applicable or follow an explicit convention.

**Q23.** If OPT=0, is the ratio faults_A/OPT meaningful?  
**Answer:** No; report counts or use a competitive inequality with additive b.

**Q24.** Can DP trying all victims be used as an OPT oracle for small n?  
**Answer:** Yes; it is independent of the farthest-next-use rule.

**Q25.** Does LRU cache K+1 always contain all pages of cache K?  
**Answer:** Yes, for the same trace and cold-start; that is the stack property.

## 31. Checklist and Conclusion

Before selecting or proving a page replacement policy:

1. **Define the request sequence** and page/block/object unit.
2. **State capacity k**, initial cache state, and k=0 handling.
3. **Define the objective:** misses, I/O bytes, latency, dirty writes, or energy.
4. **State whether miss costs are uniform** and whether page sizes are equal.
5. **Separate online and offline**: online algorithms must not peek at the future.
6. **Verify hit rules:** FIFO does not alter order; LRU refreshes order.
7. **Verify OPT rules:** evict the farthest future next use.
8. **Maintain cache size≤k** at every step.
9. **Measure on the same trace/same initial state** before comparing policies.
10. **Test Belady's anomaly trace**, never assuming FIFO is monotonic in capacity.
11. **Leverage LRU's stack property** when analyzing multiple capacities.
12. **Use OPT as a baseline lower bound** without claiming it can be deployed online.
13. **If using competitive analysis**, state k, additive constant, and adversary model.
14. **If randomness is involved**, distinguish expected from high-probability guarantees.
15. **If phase changes/scans occur**, evaluate LFU aging and admission/protected segments.
16. **If dirty data exists**, count writebacks and flush costs.
17. **If variable object sizes**, evaluate in bytes, not just object counts.
18. **If prefetching**, analyze bandwidth/pollution and avoid applying MIN's proof directly.
19. **If benchmarking**, avoid mixing traces or faulty input sampling.
20. **If QA testing**, use DP/exhaustive offline oracles on short traces and test invariants and metamorphic properties.
21. **Test empty input, k=0, large k, negative IDs, and duplicates**.
22. **Report time/space for the actual implementation**, distinguishing O(n) expected hashing from O(nk) OPT simulation.
23. **State model limitations**, avoiding equating a simple policy with full operating system behavior.
24. **Select policies based on workload and real costs**, not just a miss-count table.

**Conclusion:** Page replacement is an **online** decision problem under a capacity constraint. FIFO uses **load** history, LRU uses **access** history, while Belady OPT uses **future** knowledge to form the lowest ideal baseline for misses. Belady's anomaly reminds us that growing the cache does not guarantee fewer misses for every policy, whereas the stack property explains LRU's monotonicity. When moving to real systems, also evaluate locality, workload shifts, admission, prefetching, dirty writes, and multi-level costs before choosing a caching strategy.
