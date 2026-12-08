# Online Algorithms When Future Data Is Unknown

## 1. Context: Having to Decide Before Knowing the Entire Input

In *offline* algorithms, we typically have the entire dataset before computing. For example, to schedule 1,000 jobs onto machines, an offline algorithm gets to inspect all durations before deciding on assignments. An *online algorithm* receives events one by one and **must make decisions when future data is not yet available**.

Real-world scenarios:

- Today you must decide whether to rent or buy equipment without knowing how many more days it will be used.
- A newly arriving job must be assigned immediately to a machine without knowing tomorrow's jobs.
- A data page is requested; a full cache must choose a page to evict before knowing the next request.
- Data is arriving over the network and cannot be stored in full; a small-memory statistic or representative sample must be maintained.
- Customers arrive over time; a request must be accepted/rejected or a price updated immediately.

**The core point is not "running fast"**, but rather **what information is allowed to be known at decision time**. A program that processes elements one by one using a `for` loop after already reading the entire input and using the future to make decisions is not an online algorithm under the proper model.

In this lesson, we use three competitively analyzable online decision examples—**ski rental**, **job scheduling**, **cache page replacement**—and one stream-processing technique—**reservoir sampling**. Each example addresses a different kind of information constraint.

## 2. How Do Online, Offline, and Streaming Differ?

**Offline:** the entire request sequence \(\sigma=(r_1,\dots,r_T)\) is known in advance; the algorithm can look at events at any point in time before deciding. An optimal offline solution is typically used as a **benchmark**, not as something executable online.

**Online:** at step t, the algorithm knows the history \(r_1,\ldots,r_t\), the state already constructed, and possibly public parameters (e.g., purchase price B, number of machines m), but **does not know \(r_{t+1},r_{t+2},\ldots\)**. Decisions may be irrevocable or changeable only at a cost.

**Streaming:** the input is a very long stream or one of unknown length; the primary constraints are **memory, number of passes, and per-element processing time**. A streaming algorithm typically updates its state after each element and thus has an online nature, yet not every streaming algorithm optimizes for a **competitive ratio**. For instance, reservoir sampling is evaluated by the sample's probability distribution, not by rent/buy cost.

**Incremental:** a data structure changes as new events arrive; previous answers can be updated. An incremental algorithm does not necessarily make irrevocable decisions, so the same online proofs do not apply by default.

| Criterion | Offline | Online | Streaming |
|---|---|---|---|
| Knows the future? | Has the entire input | No | No, typically only one or a few passes |
| Evaluation target | Algorithm value/cost | Cost compared to offline OPT | Error, memory, update time, throughput |
| Revocable decisions? | Can optimize globally | Depends on model, usually restricted | Usually keeps only small state |
| Example | Belady optimal page replacement | LRU, ski rental, list scheduling | Reservoir sampling, count-min sketch |

### 2.1. Premises That Must Be Stated Explicitly

In an online problem, answer the following before coding:

1. In what order do events arrive? Can there be empty or duplicate events?
2. Which parameters does the algorithm know from the start?
3. After each event, must a decision be made immediately or can it be deferred?
4. Can past decisions be changed? If changed, what is the cost?
5. Which cost must be minimized, or which objective must be maximized?
6. Does the adversary choose the entire sequence before the algorithm runs, or can it observe randomized decisions?
7. Is the input finite but of unknown length, or potentially infinite?
8. If optimality cannot be achieved in all cases, what level of **guarantee** is acceptable?

If these conditions are unclear, "complexity" or "optimality" can be misunderstood.

## 3. Competitive Analysis

For a **minimization** problem, let:

- \(ALG(\sigma)\): the total cost of the online algorithm on request sequence \(\sigma\).
- \(OPT(\sigma)\): the minimum cost of an offline algorithm that knows **all** of \(\sigma\), subject to **the exact same resource constraints and rules of the game**.

An algorithm is called **c-competitive** (c≥1, with an additive constant) if there exists \(\beta\ge0\) independent of sequence length such that for **every** valid sequence:

**ALG(\(\sigma\)) ≤ c · OPT(\(\sigma\)) + \(\beta\).**

When we can choose \(\beta=0\), we call the guarantee **strict** c-competitive. For maximization problems, the comparison direction must be reversed appropriately, e.g., ALG≥OPT/c−β; one must not copy the minimization formula verbatim to maximization.

### 3.1. This Is Not a Probability of Success

The bound \(ALG≤2OPT\) states that in the worst case, the algorithm spends at most **twice** the optimal cost with hindsight. It does **not** mean a 50% probability of being right, does not mean an absolute difference of two units, and does not claim every run is twice as bad.

For example, if ALG=12 and OPT=6, the actual ratio is 2; if ALG=6 and OPT=6, the actual ratio is 1, even though both use the same 2-bounded algorithm. When OPT=0, the ratio ALG/OPT is undefined: check the inequality directly and handle the empty case.

### 3.2. Adversary Models

- **Oblivious adversary:** chooses the entire request sequence in advance without seeing the algorithm's random choices.
- **Adaptive adversary:** can observe prior behavior and then decide the next request. If it can also observe random numbers or internal state, many expectation arguments no longer hold.
- **Deterministic:** given the same input history and state, produces the same decision.
- **Randomized:** uses internal randomness; in the standard model against an oblivious adversary, the bound is typically stated on \(\mathbb{E}[ALG(\sigma)]\), while OPT is on the fixed sequence \(\sigma\).

Do not attach the word "expected" to a deterministic bound merely because the program contains a Random object; one must define which random variables the expectation is taken over and what the adversary is allowed to know.

### 3.3. Lower Bounds and Competitive Optimality

To prove an online algorithm is c-competitive, we prove an **upper bound** on cost for every sequence. To prove no algorithm achieves a factor smaller than c, we need a **lower bound** constructing an adversarial input for every algorithm in the class under consideration. These are two different tasks.

Often no 1-competitive online algorithm exists because the first decision must be identical on two sequences sharing a prefix whose different futures demand opposite choices. This lack of future knowledge creates the "price of information."

## 4. The Ski Rental Problem

Each day equipment is needed, we must choose:

- **Rent** at cost 1 for that exact day.
- **Buy** once at positive integer cost \(B\), and use it for free on all subsequent days.

The total number of **days needed D** is unknown. The next demand day is revealed only when it actually occurs. D can be 0 (no demand arises). B is known in advance.

An offline algorithm knows D: either rent for D days at cost D, or buy immediately at cost B. Hence:

**OPT(D)=min(D,B).**

There is no offline reason to buy after renting for some days: buying late only adds prior rental costs and is never cheaper than buying immediately.

### 4.1. Simple Threshold Online Strategy

**Rent for at most B days; if on day B+1 the equipment is still needed, buy immediately at the start of that day.** Do not buy early merely out of speculation about the remaining days.

```text
onDemandDay():
    if already bought:
        use equipment for free
    else if already rented B days:
        buy today, pay B
    else:
        rent today, pay 1
```

After D days:

- If \(D≤B\): online rents for D days; **ALG(D)=D**.
- If \(D>B\): online rented for B days, then bought once; **ALG(D)=2B**.

Since \(OPT(D)=min(D,B)\):

- When D≤B: ALG=OPT.
- When D>B: OPT=B and ALG=2B=2OPT.

Thus the strategy above is **strictly 2-competitive**, for all B≥1 and all D≥0. This is an easy bound to prove, though not the best deterministic strategy in terms of constant factor for every integer B: buying on day B after B−1 rental days achieves a maximum ratio of **2−1/B** in this discrete model. The two strategies differ by one day; state the exact rule when comparing bounds.

### 4.2. Example B=5

| Actual days D | Online behavior | ALG | OPT | Ratio when OPT>0 |
|---:|---|---:|---:|---:|
| 0 | No demand days | 0 | 0 | Undefined |
| 3 | Rent days 1,2,3 | 3 | 3 | 1 |
| 5 | Rent all 5 days | 5 | 5 | 1 |
| 6 | Rent 5 days, buy day 6 | 10 | 5 | 2 |
| 8 | Rent 5 days, buy day 6 | 10 | 5 | 2 |

**Do not** let the online solver know D in advance to decide to buy on day 1 when D=8. D is used only by the test harness/offline oracle **after the sequence ends**, while the online object must handle each `onDemandDay` call one at a time.

### 4.3. Analyzing the Choice Between Two Futures

On the first day, two sequences share the prefix "needed today":

- If there is only one day D=1, renting at price 1 is good; buying at B (for large B) is very expensive.
- If many days remain, buying immediately at B is good; renting forever can cost arbitrarily much.

No single choice is optimal for both futures given the same history. The greedy "always rent" fails when D is large, and "always buy" fails when D is very small. A threshold limits risk on both sides.

### 4.4. Variants and Caveats

With rental price r>0 and purchase price B>0, the sensible threshold depends on the ratio B/r; discrete days/prices must be handled and the theorem restated. Do not blindly replace B with B/r while assuming every detail of the r=1 proof holds. If prices change daily, or there are switching fees, depreciation, refunds, or varying daily demand, the standard ski-rental model no longer applies intact.

Some references present a **randomized** ski-rental algorithm with an expected ratio better than 2 in the standard model against an oblivious adversary (in the continuous limit, the famous constant \(e/(e-1)\)). That is a different model/algorithm; the Java code below illustrates the **deterministic** strategy and checks the bound of 2.

## 5. Online List Scheduling

There are m identical machines, all initially empty. Job j arrives with processing time \(p_j≥0\). Upon arrival it must be assigned immediately to **a single machine**, without splitting or migrating later; the objective is to minimize the **makespan** \(C_{\max}\): the largest total load across all machines.

The **List Scheduling / Least Loaded** algorithm:

**When a job arrives, assign it to the machine currently having the smallest total load.**

```text
loads[0..m-1] = 0
onJob(p):
    pick machine i with smallest loads[i]
    loads[i] += p
    return i
makespan = max(loads)
```

If multiple machines tie on load, pick the smallest machine index for reproducibility. The algorithm needs to know the duration \(p_j\) when the job arrives, **not future jobs**.

### 5.1. Example m=2, Jobs [1,1,2]

- Job 1: assign to machine 0 → loads [1,0].
- Job 2: assign to machine 1 → loads [1,1].
- Job 3: tie on load, assign to machine 0 → loads [3,1].

**ALG=3**. Offline, knowing all of [1,1,2] in advance, can assign job 2 to one machine and the two jobs of size 1 to the other, giving loads [2,2], so **OPT=2**. Ratio **3/2**.

This is an example achieving the bound 2−1/m when m=2. A valid online algorithm still always completes all jobs; "feasibility" does not imply optimal makespan.

### 5.2. Proof of the \((2-1/m)\)-Competitive Bound

Let total job processing time be \(P=\sum_j p_j\), and longest job \(p_{\max}\). For any valid schedule:

- \(OPT≥P/m\), because m machines cannot process total work P with a makespan smaller than the average load.
- \(OPT≥p_{\max}\), because a job cannot be split.

Choose a job j that finishes last in the List Scheduling schedule, on a machine whose final load equals the makespan ALG. When j was assigned, that machine had load s and was the least-loaded machine, so:

\(s≤\text{total load of jobs arrived before j}/m≤(P-p_j)/m.\)

Therefore:

\(ALG=s+p_j≤P/m+(1-1/m)p_j≤OPT+(1-1/m)OPT=(2-1/m)OPT.\)

This is **strictly** \((2-1/m)\)-competitive, with no additive constant, and holds for every job order when m≥1. When m=1, both online and offline have the same makespan P, so the ratio equals 1.

**Proof pitfall:** the "job that finishes last" is not necessarily the job that **arrives last**. We pick a job with the latest completion time in the constructed schedule, then examine the load right before that job itself was assigned. Picking the last job in the sequence without considering makespan makes the argument invalid.

### 5.3. Assumptions That Cannot Be Dropped

The theorem requires identical machines, processing time known on arrival, no job splitting, no deadlines/priorities, no individual release times, and the max-load objective. If machines have different speeds, jobs have machine eligibility constraints, precedence, deadlines, or can migrate between machines, the analysis must be redone.

With very large job sizes, summing loads in `int` can overflow; the Java code here uses `long` and overflow-safe addition. Do not pick the machine by **number of held jobs** instead of **total time**: two machines having the same number of jobs does not ensure equal load.

## 6. Cache Page Replacement: Online Cannot See the Next Access

A cache holds at most k pages. Each request asks for a page:

- If the page is in cache: **hit**, cost 0.
- If not: **miss/page fault**, cost 1, the page must be brought into the cache.
- If the cache is full: one page must be evicted before loading the new page.

Because an online algorithm does not know future requests, choosing which page to evict is a hard decision.

### 6.1. LRU (*Least Recently Used*)

LRU evicts the page accessed **furthest back in the past** among those currently present, without predicting the future. With an initially empty cache, k=2, and access sequence:

**[A, B, A, C, B].**

| Step | Page | Hit/miss | Cache after step (old → new) | Total misses |
|---:|---|---|---|---:|
| 1 | A | Miss | [A] | 1 |
| 2 | B | Miss | [A,B] | 2 |
| 3 | A | Hit | [B,A] | 2 |
| 4 | C | Miss, evict B | [A,C] | 3 |
| 5 | B | Miss, evict A | [C,B] | 4 |

**LRU has 4 misses.** An offline algorithm knowing the entire sequence (such as Belady / Farthest-in-Future) when C arrives will evict **A** because it knows B will be used next while A will not; thus the final B is a hit. OPT has **3 misses**.

### 6.2. Why Does LRU Have a Competitive Guarantee?

In the standard paging model (unit miss cost 1, cache capacity k≥1, same initially empty cache), LRU is a **conservative** algorithm: on any segment containing at most k distinct pages, it incurs at most k misses.

Partition the sequence into maximal **phases** containing at most k distinct pages. In each phase, LRU incurs at most k faults; an offline algorithm of the same capacity must incur at least one fault when transitioning across suitable phases (except possibly the first phase). This yields a common, safe bound for all sequences:

**faults_LRU(σ) ≤ k·faults_OPT(σ) + k.**

This is a **competitive bound with an additive constant**. Many theorems write tighter bounds under specific initial-cache/phase conventions; do not drop the additive constant without proving it. If k=1, LRU and OPT coincide in the unit-miss model.

### 6.3. Distinguishing LRU from Belady

Belady evicts the page whose **next use is farthest in the future**; doing so requires knowing the future, so it is an **offline** algorithm, typically used as an oracle rather than an online implementation. Never write "LRU is optimal" or "Belady can be used directly in a system without a future oracle."

### 6.4. When Does the Paging Bound Not Apply?

If pages have different sizes, misses have different costs, preloading exists, caches are multi-tiered, or page pinning constraints apply, a different model is needed. In practice an LRU cache remains useful, but it is no longer automatically k-competitive by the equal-size/equal-cost paging theorem.

## 7. Distinguishing Competitively Optimal Online from CPU-Speed Optimal Online

An online algorithm may consume **very little CPU** per event yet make poor decisions (e.g., always renting equipment), or spend higher compute time to produce a good assignment. **Competitive ratio** measures operational cost / objective value, not directly the CPU time complexity of the code.

For the problems above:

| Problem | Objective cost | Online performance | Simple per-update time |
|---|---|---|---|
| Ski rental | Rent + buy money | ≤2·OPT | O(1) per day |
| List scheduling m machines | Maximum makespan | ≤(2−1/m)·OPT | O(m) to find least-loaded machine |
| LRU cache capacity k | Page fault count | ≤k·OPT+k | O(1) average with hash+list; requires suitable structure |
| 1-element reservoir | No competitive cost used | Uniform sample prob 1/t | O(1) memory, O(1) update |

Reducing List Scheduling's update time to O(log m) can be done using a priority heap ordered by load and machine index; the invariant of picking the **current smallest load** is preserved. If you switch to picking a random machine or the machine with the fewest jobs, the \((2-1/m)\) proof no longer applies verbatim.

## 8. Reservoir Sampling: Long Streams of Unknown Length

Suppose values x₁,x₂,... arrive one at a time and we do not know the final total count T. When asked to stop, we want to hold **a uniform sample** among all elements seen so far, using only **O(1) memory**.

The **size-1 reservoir sampling** algorithm:

1. Upon receiving the t-th element (1-indexed), replace the current sample with the new element with probability **1/t**.
2. Otherwise, keep the existing sample.
3. If the stream is empty, there is no sample yet; do not return a fake placeholder value as a sample.

```text
seen = 0
sample = NONE
onItem(x):
    seen += 1
    if randomInt(seen) == 0:
        sample = x
```

### 8.1. Proof of Uniform Sampling by Induction

At t=1, the first element is selected with probability 1. Suppose after t−1 elements, each old element has probability 1/(t−1) of being the sample.

When the t-th element arrives, it is taken with probability 1/t. For an old element i<t, the probability it remains the sample after step t is:

\((1/(t-1))·(1-1/t)=1/t.\)

Thus after t steps every element that has arrived has probability **1/t**. T does not need to be known in advance. The proof assumes calls to the random generator produce an appropriate uniform distribution over the index range.

### 8.2. Limitations

Reservoir sampling guarantees the **distribution of the sample**, rather than proving a cost ratio against OPT. A single-element sample is insufficient to determine the exact median of an arbitrary stream. To estimate quantiles, identify frequent items, or count distinct elements in small memory, dedicated models, summary structures, and error bounds are required.

The Java code uses `Random.nextInt(seen)`, so the demo caps the counter at `Integer.MAX_VALUE` elements; a production version counting up to `long` needs a proper long-bounded sampling API and overflow handling. `java.util.Random` is suitable for simulation/testing, **not** as a cryptographic randomness source.

### 8.3. Is Reservoir an "Irrevocable Decision"?

It updates the sample per element without seeing the future, yet **it can replace the old sample**. This reminds us that online does not necessarily mean all state is forever immutable. We must specify **which decisions cannot be retracted** and **which resources are bounded**; in streaming, these are usually memory and number of passes.

## 9. Adversaries, Randomization, and Leaked Futures

An algorithm that uses `Random` does not automatically achieve a smaller competitive cost. For instance, List Scheduling choosing a random machine can pile long jobs onto one machine, losing the \((2−1/m)\) bound of least-loaded selection. To claim "randomized c-competitive," one needs a theorem holding in expectation **over the random choices**, under a clearly specified adversary model.

**Data leakage in testing:** if an `OnlineRental` class accepts `totalDays` right in its constructor, it can choose optimally from the start—that is offline in disguise. If cache replacement is called with future next-occurrence indices for every page, it is offline. Only the **oracle** uses the full sequence for evaluation; never pass the oracle into the online object.

**Reproducibility:** a fixed seed makes reservoir samples and tests reproducible, but a fixed sample on a specific seed does not prove a statistical uniform distribution. Mathematical proof and PRNG API verification are required; finite tests supplement rather than replace them.

## 10. Information Bounds and Variants

Some online problems cannot achieve any finite competitive bound without extra assumptions. For example, deciding to accept/reject requests with varying rewards and capacity 1: accepting a small first request may forfeit a huge later reward; rejecting it may be followed by the sequence ending immediately, leaving online with 0 while OPT collects the small reward. The model must specify whether preemption, partial rewards, or a prior random distribution is allowed.

Common variants that aid algorithm design:

- **Lookahead:** knows the next L requests in advance, bridging online and full offline.
- **Advice complexity:** provided a number of bits of information about the future; the advice amount must be accounted for.
- **Recourse:** allowed to revise past decisions while paying a modification cost.
- **Resource augmentation:** grants the online algorithm extra resources (e.g., a larger online cache than offline) and measures the resulting competitive ratio.
- **Stochastic/prophet setting:** knows the data distribution or random structure, unlike adversarial worst case.
- **Learning-augmented online:** receives predictions from an ML model; evaluated on both consistency when predictions are good and robustness when predictions are wrong.

Each variant requires defining the adversary and OPT baseline consistently; never mix promises from one model with solutions from another.

## 11. Workflow for Solving a "Future-Unknown" Problem

1. **Describe the stream:** how do events arrive, when must answers be given, and is T known?
2. **Specify allowable state:** memory, machine count, cache capacity, budget, and public parameters.
3. **Specify decisions:** rent/buy, machine assignment, page eviction, sample replacement—which decisions are irrevocable?
4. **Set the metric:** money, makespan, faults, or statistical error; do not force a competitive ratio on sampling when no suitable OPT exists.
5. **Construct offline OPT** under the same rules so you know what you are comparing against.
6. **Propose an online update rule** reading only history; never put D or future data into the API.
7. **Prove feasibility/invariants** after every step.
8. **Prove the bound**, e.g., splitting D≤B / D>B, average load / longest job, or paging phases.
9. **Check edge cases**: empty sequence, single event, identical elements, ending right before/after a threshold.
10. **Test independently** against an oracle seeing the full sequence on small sizes, without turning the oracle into part of the online decision logic.
11. **Report the exact guarantee type:** strict or additive competitive, expected or deterministic, and which adversary model.
12. **Analyze computational resources** separately from competitive cost and per-event latency.



## 12. Complete Java 17: Four Models and Offline Oracles

Save the program as `OnlineUnknownFutureDemo.java`. The code cleanly separates **online classes receiving one event at a time** from oracle functions allowed to inspect the whole sequence. The oracle functions are used only in tests and never pass future data to the online algorithm.

```java
import java.util.Arrays;
import java.util.HashMap;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Random;

public final class OnlineUnknownFutureDemo {
    private OnlineUnknownFutureDemo() {}

    enum RentalDecision { RENT, BUY, OWN }

    static final class SkiRental {
        private final long buyCost;
        private long daysSeen = 0;
        private long rentedDays = 0;
        private long total = 0;
        private long buyDay = 0;
        private boolean owned = false;

        SkiRental(long buyCost) {
            if (buyCost < 1 || buyCost > 1_000_000_000L) {
                throw new IllegalArgumentException("buyCost must be 1..1e9");
            }
            this.buyCost = buyCost;
        }

        RentalDecision onDemandDay() {
            daysSeen++;
            if (owned) return RentalDecision.OWN;
            if (rentedDays == buyCost) {
                total = Math.addExact(total, buyCost);
                owned = true;
                buyDay = daysSeen;
                return RentalDecision.BUY;
            }
            rentedDays++;
            total++;
            return RentalDecision.RENT;
        }

        long totalCost() { return total; }
        long buyDay() { return buyDay; }
        long daysSeen() { return daysSeen; }

        static long offlineOpt(long days, long buyCost) {
            if (days < 0 || buyCost < 1) {
                throw new IllegalArgumentException("invalid horizon or price");
            }
            return Math.min(days, buyCost);
        }
    }

    // Each arriving job is assigned irrevocably to a least-loaded
    // identical machine. Ties go to lower machine index.
    static final class LeastLoaded {
        private final long[] loads;

        LeastLoaded(int machines) {
            if (machines < 1 || machines > 1000) {
                throw new IllegalArgumentException("machines must be 1..1000");
            }
            loads = new long[machines];
        }

        int onJob(long processingTime) {
            if (processingTime < 0 || processingTime > 1_000_000_000L) {
                throw new IllegalArgumentException("invalid processing time");
            }
            int best = 0;
            for (int i = 1; i < loads.length; i++) {
                if (loads[i] < loads[best]) best = i;
            }
            loads[best] = Math.addExact(loads[best], processingTime);
            return best;
        }

        long makespan() {
            long result = 0;
            for (long load : loads) {
                result = Math.max(result, load);
            }
            return result;
        }

        long[] snapshot() { return loads.clone(); }
    }

    // Offline exact oracle for tiny scheduling instances. It enumerates
    // every assignment, not using the online least-loaded rule.
    static long offlineBestSchedule(int machines, long[] jobs) {
        if (machines < 1 || machines > 3 || jobs.length > 8) {
            throw new IllegalArgumentException("oracle size exceeded");
        }
        for (long p : jobs) {
            if (p < 0) throw new IllegalArgumentException("negative job");
        }
        return exactAssignments(jobs, 0, new long[machines],
            Long.MAX_VALUE);
    }

    private static long exactAssignments(
            long[] jobs, int index, long[] load, long best) {
        if (index == jobs.length) {
            long makespan = 0;
            for (long x : load) makespan = Math.max(makespan, x);
            return Math.min(best, makespan);
        }

        // Symmetry: equivalent equal-load machines need one branch only.
        for (int machine = 0; machine < load.length; machine++) {
            boolean duplicateLoad = false;
            for (int earlier = 0; earlier < machine; earlier++) {
                if (load[earlier] == load[machine]) {
                    duplicateLoad = true;
                    break;
                }
            }
            if (duplicateLoad) continue;

            load[machine] += jobs[index];
            long partialMax = 0;
            for (long x : load) partialMax = Math.max(partialMax, x);
            if (partialMax < best) {
                best = exactAssignments(
                    jobs, index + 1, load, best);
            }
            load[machine] -= jobs[index];
        }
        return best;
    }

    // LRU paging with fixed capacity and unit fault costs.
    static final class LruCache {
        private final int capacity;
        private final LinkedHashMap<Integer, Boolean> entries =
            new LinkedHashMap<>(16, 0.75f, true);
        private int faults = 0;

        LruCache(int capacity) {
            if (capacity < 1 || capacity > 1000) {
                throw new IllegalArgumentException("invalid capacity");
            }
            this.capacity = capacity;
        }

        boolean onRequest(int page) {
            if (entries.containsKey(page)) {
                entries.get(page); // access-order moves it to MRU
                return false;
            }
            faults++;
            if (entries.size() == capacity) {
                Iterator<Integer> iterator =
                    entries.keySet().iterator();
                iterator.next();
                iterator.remove();
            }
            entries.put(page, Boolean.TRUE);
            return true;
        }

        int faults() { return faults; }
    }

    // Offline optimal paging oracle for pages 0..5, capacity <=3.
    // Each cache-state bitmask maps to the least possible fault count.
    static int offlineBestPaging(int capacity, int[] requests) {
        if (capacity < 1 || capacity > 3) {
            throw new IllegalArgumentException("oracle capacity");
        }
        Map<Integer, Integer> dp = new HashMap<>();
        dp.put(0, 0);

        for (int page : requests) {
            if (page < 0 || page >= 6) {
                throw new IllegalArgumentException("oracle page range");
            }
            int bit = 1 << page;
            Map<Integer, Integer> next = new HashMap<>();

            for (Map.Entry<Integer, Integer> e : dp.entrySet()) {
                int state = e.getKey();
                int cost = e.getValue();

                if ((state & bit) != 0) {
                    next.merge(state, cost, Math::min);
                } else if (Integer.bitCount(state) < capacity) {
                    next.merge(state | bit, cost + 1, Math::min);
                } else {
                    for (int victim = 0; victim < 6; victim++) {
                        int vbit = 1 << victim;
                        if ((state & vbit) != 0) {
                            int updated = (state & ~vbit) | bit;
                            next.merge(updated, cost + 1, Math::min);
                        }
                    }
                }
            }
            dp = next;
        }

        int optimal = Integer.MAX_VALUE;
        for (int value : dp.values()) {
            optimal = Math.min(optimal, value);
        }
        return optimal;
    }

    // One uniform random sample from the prefix seen so far.
    static final class ReservoirOne<T> {
        private final Random rng;
        private int seen = 0;
        private T sample = null;

        ReservoirOne(Random rng) {
            this.rng = Objects.requireNonNull(rng, "rng");
        }

        void offer(T item) {
            Objects.requireNonNull(item, "item");
            if (seen == Integer.MAX_VALUE) {
                throw new IllegalStateException(
                    "counter too large for nextInt(bound)"
                );
            }
            seen++;
            if (rng.nextInt(seen) == 0) {
                sample = item;
            }
        }

        int seen() { return seen; }
        T sample() { return sample; }
    }

    private static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError(what);
    }

    public static void main(String[] args) {
        SkiRental shortTrip = new SkiRental(5);
        for (int day = 0; day < 3; day++) {
            shortTrip.onDemandDay();
        }
        System.out.println(
            "Rent B=5,D=3: online=" + shortTrip.totalCost()
                + ", offline=" + SkiRental.offlineOpt(3, 5)
                + ", buyDay=" + shortTrip.buyDay()
        );

        SkiRental longTrip = new SkiRental(5);
        for (int day = 0; day < 8; day++) {
            longTrip.onDemandDay();
        }
        System.out.println(
            "Rent B=5,D=8: online=" + longTrip.totalCost()
                + ", offline=" + SkiRental.offlineOpt(8, 5)
                + ", buyDay=" + longTrip.buyDay()
        );

        long[] jobs = {1, 1, 2};
        LeastLoaded machines = new LeastLoaded(2);
        for (long p : jobs) machines.onJob(p);
        System.out.println(
            "Scheduling [1,1,2]: loads="
                + Arrays.toString(machines.snapshot())
                + ", online=" + machines.makespan()
                + ", offline=" + offlineBestSchedule(2, jobs)
        );

        int[] trace = {0, 1, 0, 2, 1};
        LruCache lru = new LruCache(2);
        for (int page : trace) lru.onRequest(page);
        System.out.println(
            "LRU [0,1,0,2,1]: faults=" + lru.faults()
                + ", offline=" + offlineBestPaging(2, trace)
        );

        ReservoirOne<Integer> sample =
            new ReservoirOne<>(new Random(483L));
        ReservoirOne<Integer> sameSeed =
            new ReservoirOne<>(new Random(483L));
        for (int item = 1; item <= 6; item++) {
            sample.offer(item);
            sameSeed.offer(item);
        }
        System.out.println(
            "Reservoir: seen=" + sample.seen()
                + ", valid=" + (sample.sample() >= 1
                    && sample.sample() <= 6)
                + ", sameSeed=" +
                sample.sample().equals(sameSeed.sample())
        );

        // Every fixed finite horizon: a true online simulation.
        for (int buy = 1; buy <= 30; buy++) {
            for (int days = 0; days <= 90; days++) {
                SkiRental run = new SkiRental(buy);
                for (int t = 0; t < days; t++) {
                    run.onDemandDay();
                }
                long opt = SkiRental.offlineOpt(days, buy);
                long expected = days <= buy ? days : 2L * buy;
                check(run.totalCost() == expected,
                    "wrong rental threshold");
                check(run.totalCost() <= 2 * opt,
                    "rental bound violated");
                check(run.buyDay() == (days > buy ? buy + 1 : 0),
                    "wrong buy day");
            }
        }

        Random random = new Random(2026483L);
        for (int trial = 0; trial < 900; trial++) {
            int m = 1 + random.nextInt(3);
            int n = random.nextInt(9);
            long[] tinyJobs = new long[n];
            LeastLoaded online = new LeastLoaded(m);

            for (int j = 0; j < n; j++) {
                tinyJobs[j] = 1 + random.nextInt(9);
                online.onJob(tinyJobs[j]);
            }
            long opt = offlineBestSchedule(m, tinyJobs);
            long got = online.makespan();

            check(got >= opt, "schedule beats OPT");
            check(m * got <= (2L * m - 1) * opt,
                "scheduling competitive bound");
        }

        for (int trial = 0; trial < 1_200; trial++) {
            int capacity = 1 + random.nextInt(3);
            int n = random.nextInt(13);
            int[] requests = new int[n];
            LruCache online = new LruCache(capacity);

            for (int i = 0; i < n; i++) {
                requests[i] = random.nextInt(6);
                online.onRequest(requests[i]);
            }
            int opt = offlineBestPaging(capacity, requests);
            check(online.faults() >= opt, "LRU beats OPT");
            check(online.faults() <= capacity * opt + capacity,
                "paging bound violated");
        }

        for (int trial = 0; trial < 1_500; trial++) {
            int n = random.nextInt(51);
            long seed = random.nextLong();
            ReservoirOne<Integer> x =
                new ReservoirOne<>(new Random(seed));
            ReservoirOne<Integer> y =
                new ReservoirOne<>(new Random(seed));

            for (int i = 0; i < n; i++) {
                x.offer(i);
                y.offer(i);
            }
            check(x.seen() == n && y.seen() == n,
                "reservoir counter");
            check(Objects.equals(x.sample(), y.sample()),
                "seed reproducibility");
            check(n == 0 ? x.sample() == null
                : x.sample() >= 0 && x.sample() < n,
                "reservoir must pick from stream");
        }

        System.out.println("Ski rental exhaustive: 2730 PASS");
        System.out.println("Scheduling exact oracle: 900 PASS");
        System.out.println("Paging offline DP: 1200 PASS");
        System.out.println("Reservoir invariants: 1500 PASS");
    }
}
```

### 12.1. Compiling and Running

Install JDK 17 or later, save as a UTF-8 file:

```bash
javac -encoding UTF-8 OnlineUnknownFutureDemo.java
java OnlineUnknownFutureDemo
```

**Deterministic stdout:**

```text
Rent B=5,D=3: online=3, offline=3, buyDay=0
Rent B=5,D=8: online=10, offline=5, buyDay=6
Scheduling [1,1,2]: loads=[3, 1], online=3, offline=2
LRU [0,1,0,2,1]: faults=4, offline=3
Reservoir: seen=6, valid=true, sameSeed=true
Ski rental exhaustive: 2730 PASS
Scheduling exact oracle: 900 PASS
Paging offline DP: 1200 PASS
Reservoir invariants: 1500 PASS
```

### 12.2. Invariants of Each Class

| Class/method | What is known when deciding | Invariant/result | Limitation |
|---|---|---|---|
| `SkiRental.onDemandDay` | B, days seen so far, whether owned | Buys only once, on day B+1 if still needed | B in 1..1e9 |
| `SkiRental.offlineOpt` | **Full D** | min(D,B) | Oracle only, not called from `onDemandDay` |
| `LeastLoaded.onJob` | Current loads, new job size | Assigns immediately to least-loaded machine | m in 1..1000, job≥0 |
| `offlineBestSchedule` | **All jobs** | Exhaustive assignment search, takes smallest makespan | m≤3, n≤8; oracle only |
| `LruCache.onRequest` | Current cache, hit/miss history | Evicts LRU; capacity preserved | k in 1..1000 |
| `offlineBestPaging` | **Full trace** | DP over all cache states; minimum faults | k≤3; page IDs 0..5 |
| `ReservoirOne.offer` | Sample, count seen, new item | Each prefix has one sample, ideal prob 1/t | int count, demo PRNG |

**Ski rental:** Once owned, subsequent events still increment the day counter without increasing cost. Field `buyDay=0` means "not yet bought," not "bought on day 0." When D=B, the algorithm has not bought yet. When D>B, it buys on day B+1, total cost at most 2B.

**Scheduling:** `LeastLoaded` scans m machines to choose the smallest load, breaking ties by lowest index. `offlineBestSchedule` uses exhaustive search with symmetry pruning: machines with equal load are equivalent branches. This changes traversal order without changing the optimum. The test suite uses the **integer** comparison `m*ALG <= (2*m−1)*OPT`, independent of double rounding.

**LRU:** `LinkedHashMap` with `accessOrder=true` moves accessed entries to MRU. On a miss when the cache is full, the keyset iterator's first element gives the LRU page. The offline DP encodes the resident page set as a bitmask; each state keeps the **minimum number of faults**. It tries all victims on a full cache, making it a sound oracle for short traces. Storing only the page set in the oracle suffices because the offline optimum is allowed to choose evictions with full future knowledge; in the unit-cost miss model, past access order does not affect the feasibility of future replacement choices.

**Reservoir:** Each call to `offer` sees only the current item and counter, not the stream length. Two instances using the same seed on the same sequence produce the same sample—that checks **reproducibility**, not that the sample was uniformly distributed in a single run. Uniform distribution is proved by induction in Section 8.

### 12.3. Tests Against "Offline in Disguise"

- Run ski rental for B=1..30 and D=0..90: **30×91=2,730** cases. Each case creates a fresh online object, calls `onDemandDay` exactly D times, and only **at the end** fetches OPT from D to verify.
- Run **900** job schedules with m=1..3, n=0..8; online assigns each job on arrival, while offline brute-force checks the statement \(m·ALG≤(2m−1)·OPT\) with the same machines and jobs.
- Run **1,200** cache traces with k=1..3 and 0..12 requests for pages 0..5; LRU uses no future, the DP oracle reads the whole trace, checking `OPT≤faults_LRU≤k*OPT+k`.
- Run **1,500** streams of 0..50 items; checks counter, that the sample comes from the stream, and same-seed reproducibility. The test does not claim all samples occur with equal frequency over a finite number of trials.

**Program limitations:** this is a pedagogical demonstration; the offline exact solvers intentionally restrict inputs to small sizes. Do not run brute force on long real-world sequences and expect it to stay fast. Online theorems do not depend on whether OPT can be computed quickly.

## 13. Proving Correctness vs. Competitive Guarantees

### 13.1. Ski Rental

**Feasibility:** Every demand day is satisfied by renting, buying, or using owned equipment. Never pays purchase price twice; never uses equipment before acquiring the right to use it. **Guarantee:** cost at most 2 min(D,B), proved via the two cases D≤B and D>B.

### 13.2. Least-Loaded Scheduling

**Feasibility:** Every job is assigned to exactly one machine, without splitting, and total loads are updated accurately. **Guarantee:** makespan ≤(2−1/m)OPT via average load and longest job. A feasible schedule with makespan greater than OPT is not a logic bug; it is the nature of lacking future knowledge.

### 13.3. LRU Cache

**Feasibility:** After each request, the requested page is in the cache; page count never exceeds capacity. **Competitive guarantee:** misses do not exceed kOPT+k under the standard paging model. On a specific trace, LRU may match OPT or do worse; we do not claim LRU always picks the same eviction as Belady.

### 13.4. Reservoir

**Feasibility:** Once t≥1 items have been seen, the sample belongs to the items seen so far. **Guarantee:** with an ideal uniform random source, each position has probability 1/t of being the sample. This is distributional correctness, **not** competitiveness against an offline cost.

## 14. Common Mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Letting online read all of D, jobs, or trace | Violates the unknown-future model | Event-by-event API, separate oracle |
| Treating competitive cost as CPU time | Two different metrics | Report operational cost and update complexity separately |
| Computing ratio when OPT=0 | 0/0 is undefined | Use direct inequality, handle empty case |
| "2-competitive" means 50% probability | Confuses cost ratio with probability | Read as ALG≤2OPT+β |
| Omitting additive β | Can state a false bound | Specify strict vs. additive |
| Comparing against an oracle with more resources | Unfair comparison | Same capacity, machines, and rules |
| Ski rental buying before knowing next day is needed | Leaks future | Buy only when day B+1 **actually arrives** |
| B=5 but buying on day 5 in "rent B days" strategy | Confuses threshold timing | After B rental days, buy on day B+1 |
| Claiming every ski rental method has ratio exactly 2 | Different thresholds exist | Prove on the **specific rule** |
| Picking machine by job count | Differs from total load | Pick machine with smallest total time |
| Forgetting m=1 or n=0 | Results/ratios easily break | OPT=ALG is valid, handle empty |
| Saying last-**arriving** job always finishes last | Confuses order with makespan | Pick the job determining makespan |
| Not guarding `long` overflow when adding loads | Load can turn negative on wrap | `Math.addExact` or bound proof |
| LRU evicting MRU | Reverses the policy | Evict least recently used page |
| LRU using "next use" | That is an offline algorithm | Use history for LRU, future for oracle |
| Saying LRU is optimal on all sequences | Counterexample has 4 misses vs. 3 | Check against offline DP/Belady |
| Dropping factor k or +k from paging bound | Loses theorem conditions | State full ≤kOPT+k |
| Reservoir replacing sample with fixed probability | No longer uniform over prefix | Replacement probability must be 1/t |
| Calling `Random.nextInt(0)` on empty stream | API fails on non-positive bound | Call only after incrementing count |
| Using fixed-seed `Random` as statistical proof | One run does not prove distribution | Prove 1/t by induction |
| Thinking every streaming algorithm needs a competitive ratio | Wrong metric | Evaluate error, memory, throughput |
| Mixing oblivious and adaptive adversaries | Expected bound need not hold | Specify the adversary |
| Equating lookahead/recourse with uninformed online | Conditions have changed | Explicitly state lookahead and revision capabilities |
| Reading future test data and passing it to online code | Masks model violations | Use future only in offline verification |

## 15. Exercises with Answers

**Exercise 1.** How does an online algorithm differ from an offline one? *Answer:* online must decide from history without the full future.

**Exercise 2.** Is a program that reads the entire input and loops over it with `for` automatically online? *Answer:* no, if it uses future data to make decisions.

**Exercise 3.** What is the competitive ratio for minimization with an additive constant? *Answer:* ALG(σ)≤cOPT(σ)+β for all σ.

**Exercise 4.** Does 2-competitive mean 50% success probability? *Answer:* no; it is a cost-ratio bound.

**Exercise 5.** What is offline OPT for ski rental with rent 1, buy price B, and horizon D? *Answer:* min(D,B).

**Exercise 6.** With B=5, D=3, what does the "rent B days" threshold online policy cost? *Answer:* 3.

**Exercise 7.** With B=5, D=8, on which day does online buy and what is the cost? *Answer:* day 6, total cost 10.

**Exercise 8.** With B=5, D=5, has that strategy bought yet? *Answer:* no, it only rented for 5 days.

**Exercise 9.** Why is the threshold-B ski rental algorithm 2-competitive? *Answer:* for D≤B, ALG=OPT; for D>B, ALG=2B=2OPT.

**Exercise 10.** When D=0, what are the costs and ALG/OPT ratio? *Answer:* both costs are 0, and 0/0 is undefined.

**Exercise 11.** Where does List Scheduling place a job? *Answer:* on the machine with the smallest current total load.

**Exercise 12.** With m=2 and jobs [1,1,2], what are the final loads? *Answer:* [3,1] when ties pick the lower machine index.

**Exercise 13.** What is the optimal offline makespan for [1,1,2], m=2? *Answer:* 2.

**Exercise 14.** What is the competitive ratio of List Scheduling on m identical machines? *Answer:* 2−1/m.

**Exercise 15.** What are two lower bounds for OPT in job scheduling? *Answer:* P/m and p_max.

**Exercise 16.** Why not pick the "last arriving job" in the proof? *Answer:* the job determining makespan may arrive earlier yet finish later.

**Exercise 17.** Which page does an LRU cache evict? *Answer:* the least recently accessed page.

**Exercise 18.** With k=2, how many misses does LRU incur on [A,B,A,C,B]? *Answer:* 4.

**Exercise 19.** How many misses does offline optimal incur on that trace? *Answer:* 3.

**Exercise 20.** What information does Belady use that LRU lacks? *Answer:* the next access time in the future.

**Exercise 21.** What is a safe competitive bound for an LRU cache of size k? *Answer:* faults_LRU≤k·OPT+k in the standard model.

**Exercise 22.** What is the goal of reservoir sampling? *Answer:* a uniform sample over all elements of the seen prefix using constant memory.

**Exercise 23.** With what probability is the t-th element chosen as the sample? *Answer:* 1/t.

**Exercise 24.** What is the probability an earlier element remains chosen after t steps? *Answer:* (1/(t−1))·(1−1/t)=1/t.

**Exercise 25.** Does reservoir sampling need to know total length T? *Answer:* no.

**Exercise 26.** Does reservoir sampling guarantee a competitive ratio for rent/buy cost? *Answer:* no; it guarantees a sample distribution.

**Exercise 27.** How does an oblivious adversary differ from an adaptive adversary? *Answer:* oblivious chooses the whole sequence upfront; adaptive can depend on observed execution.

**Exercise 28.** Is a randomized algorithm automatically better against an adaptive adversary? *Answer:* no, it must be analyzed under the adversary model.

**Exercise 29.** If online is given 3-request lookahead, is it still the same no-lookahead model? *Answer:* no, extra information has been added.

**Exercise 30.** If jobs can migrate between machines at zero cost, does the original proof apply intact? *Answer:* the model has changed; it must be re-analyzed.

**Exercise 31.** Why must `LRU.onRequest` not use the whole trace? *Answer:* because that leaks future data, turning online into offline.

**Exercise 32.** When m=1, what is the bound 2−1/m? *Answer:* 1, and online always matches OPT.

**Exercise 33.** What is the purpose of an offline oracle in online testing? *Answer:* to know the optimal value once full data is available in order to check the ratio, without participating in online decisions.

**Exercise 34.** When can we not claim an algorithm is c-competitive? *Answer:* when the metric, OPT, and adversary have not been properly defined and the bound has not been proved for all valid sequences.

## 16. Pre-Implementation Checklist

1. Identify which events arrive one at a time and when decisions must be made.
2. Explicitly write down initial known parameters and information **not** allowed to be known.
3. Specify irrevocable vs. recourse decisions and the cost of revising decisions.
4. Define the metric: money, makespan, faults, statistical error, or throughput.
5. Define offline OPT with the **same** rules and resources.
6. For minimization, state ALG≤cOPT+β correctly; specify β.
7. If randomized, specify expectation and adversary type.
8. Ski rental: do not buy before day B+1 demand arrives; handle D=0, B=1.
9. List scheduling: pick smallest **load**, not fewest jobs; check m=1 and 0-length jobs.
10. Cache: maintain capacity, update recency on hit, evict LRU on miss.
11. Do not confuse future-using Belady with history-using LRU.
12. Streaming: bound memory, number of passes, and per-element updates.
13. Reservoir: pick probability of the t-th item is 1/t; handle empty stream and count overflow.
14. Check arithmetic overflow, negative/invalid costs, and abnormal demand.
15. Build tests with an offline oracle **separate from the online API**, including small exhaustive/DP cases.
16. Distinguish a bound proved for all sequences from empirical averages.
17. Do not transfer standard-model guarantees to variants with heterogeneous machine speeds, variable page sizes, or recourse.
18. Report update latency, memory, and competitive cost as three distinct measures.

## Conclusion

**Online algorithms** must decide from history when the future is unavailable. **Competitive analysis** places their cost beside an offline solution that knows the entire sequence upfront, under the same rules and resources. Threshold-B ski rental has a **2-competitive** bound; assigning jobs to the least-loaded machine has a **2−1/m** bound; an LRU cache has a simple **k·OPT+k** bound. These numbers are cost bounds, not probabilities of success.

**Streaming algorithms** like reservoir sampling also operate without knowing future data, but their guarantees may be **exact sample distribution** and **O(1) memory** rather than a competitive ratio. What matters most is understanding **what is known at decision time**, **what is being optimized**, and **which bound has been proved**. Keep future data out of the online API, and use offline oracles only for post-sequence testing.
