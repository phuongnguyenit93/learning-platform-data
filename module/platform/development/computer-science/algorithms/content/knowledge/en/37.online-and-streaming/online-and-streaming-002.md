# Competitive Ratio and Solutions with Full Input Foresight

**Competitive ratio** is a measure of the quality of an **online algorithm** when compared against an **optimal offline solution** that is allowed to **know the entire input sequence in advance**. An online algorithm must make decisions as soon as each event appears, knowing only the past and present; the offline solution can see the entire future, yet **must still obey the exact same constraints, prices, and resources as the online algorithm**.

This lesson belongs to the **Online and Streaming** group in Computer Science Algorithms. Core topics include the online/offline model, definitions of competitive ratio for MIN and MAX problems, additive constants and the OPT=0 case, adversaries and randomized guarantees, three examples with proofs—**Ski Rental**, **LRU Paging vs. offline Belady**, and **Online List Scheduling**—a standalone Java 17+ program, exhaustive oracles to cross-check offline OPT, complexity, counterexamples, and exercises with solutions.

## 1. What Is an Online Algorithm?

An input is revealed one element at a time as a sequence:

`σ=(r₁,r₂,…,r_T)`.

At step t, the online algorithm may use the prefix `r₁,…,r_t`, the state resulting from prior decisions, and pre-announced parameters. It **must not use** unarrived requests `r_(t+1),…,r_T`, unless the problem explicitly grants a lookahead window.

**Examples:**

- Ski Rental: rent or buy gear today, without knowing how many days it will still be used.
- Paging: when the cache is full, which page to evict, without knowing which page will be accessed next.
- Scheduling: when a new job arrives, which machine to place it on, without knowing subsequent jobs.

Decisions may be irrevocable: purchase money paid, a page evicted, a job assigned to a machine. The penalty incurred from not knowing the future is the subject of competitive ratio analysis.

### Offline Does Not Mean Cheating

In Ski Rental, offline still pays B to buy and 1 per rental day. In Paging, offline still has k cache slots and pays a fault when loading an uncached page. In Scheduling, offline still has only m identical machines and cannot split a single job across multiple machines.

**The sole difference in knowledge** is that offline sees all of σ before making decisions. If offline is given extra machines, extra cache, or permission to skip hard requests, that is a **different model** (such as resource augmentation), which must be stated and proved anew.

## 2. Offline Optimal Value OPT

Let the set of feasible plans over the entire sequence be `F(σ)`.

For a **cost minimization** problem:

`OPT(σ)=min_{S∈F(σ)} cost(S,σ)`.

For a **benefit maximization** problem:

`OPT(σ)=max_{S∈F(σ)} value(S,σ)`.

If online algorithm A also produces a feasible plan on **the same σ**, then:

- MIN problem: `A(σ)≥OPT(σ)`.
- MAX problem: `A(σ)≤OPT(σ)`.

**Feasibility must be verified before computing ratios.** An algorithm that drops requests may pay less than OPT because it is not solving the right problem. An offline heuristic solver must also not be labeled OPT without an optimality certificate.

## 3. Competitive Ratio Definition for MIN Problems

Assume nonnegative costs. Algorithm A is called **c-competitive** if there exist `c≥1` and a constant `β≥0` independent of the length and content of σ such that:

`A(σ)≤c·OPT(σ)+β`

for **every valid sequence σ** in the model.

If β=0, it is called **strictly c-competitive**:

`A(σ)≤c·OPT(σ)`.

For OPT>0, this can be interpreted as:

`A(σ)/OPT(σ)≤c`.

**The observed ratio on a single input** is A/OPT for that input; it does not have to equal c. An algorithm proved to be 2-competitive may achieve ratio=1 on many sequences.

### Role of the Additive Constant

From `A≤2OPT+10`, one cannot drop 10 to say `A≤2OPT`. For example, when OPT=1, the right-hand side of the original bound is 12. In many problems with startup costs, an **asymptotic competitive ratio** with an additive constant is used, but β must be explicitly stated.

If β depends on cache size k rather than sequence length T, one must explicitly state that k is treated as a fixed model parameter. Do not call β an absolute constant if in fact β=k can grow when k varies.

### When OPT Equals 0

When σ is empty, it is possible that A=OPT=0. The division `0/0` is **undefined**; the competitive inequality can still be checked by multiplication, but do not arbitrarily assign ratio=1 or 0. The Java program will print `ratio=undefined`.

### When Objectives Can Be Negative

Multiplicative ratios usually assume nonnegative costs. If OPT=−10 and A=−9 in a MIN problem, the two values are very close, yet the condition A≤2OPT turns into −9≤−20, which is absurd. When costs/benefits can be negative, one must normalize, use additive error, or choose an appropriate competitive definition.

## 4. Definition for MAX Problems

With nonnegative benefits, online satisfies `A≤OPT`. One representation is:

`A(σ)≥OPT(σ)/c−β`,

with c≥1. In the strict case, one can set `γ=1/c∈(0,1]`:

`A(σ)≥γ·OPT(σ)`.

For example, γ=0.8 means the algorithm achieves **at least 80%** of offline benefit on all sequences within the theorem's scope; equivalently c=1.25. Closer to 1 is better for γ, and closer to 1 is better for c in both MIN and MAX.

Do not mechanically apply the MIN inequality `A≤cOPT` to MAX. In a MAX problem, offline OPT is an **upper bound** on every feasible plan.

## 5. How Does Competitive Analysis Differ from Approximation and Regret?

| Method | Comparator | Focus |
| --- | --- | --- |
| Competitive analysis | Offline OPT seeing **the whole sequence** | Making decisions lacking future information |
| Approximation analysis | OPT of an optimization instance | Accepting near-optimality when exact solving is hard |
| Regret analysis | Best comparator within **a class of policies/actions** in hindsight | Learning across a sequence of rounds |
| Benchmark | Experimentally tested inputs | Describing quality on a test suite |

**Low regret** relative to the best fixed action in hindsight does not automatically imply good competitiveness against an offline schedule allowed to vary across the whole sequence.

Testing 100 inputs whose ratios are all below 1.3 also **does not prove** the worst-case competitive ratio is 1.3. A proof is required for **every** sequence in the model.

## 6. Adversary, Upper Bound, and Lower Bound

**Upper bound:** prove a specific algorithm A satisfies `A≤cOPT+β` for all σ.

**Lower bound:** prove **for every algorithm A** in a class, there **exists** a sequence σ forcing A to have a ratio of at least some bound.

The quantifier order `∀A∃σ` is crucial: a sequence that makes algorithm A₁ perform poorly need not make algorithm A₂ perform poorly. When constructing a sequence, the adversary may exploit the known decision rule of a deterministic algorithm.

For randomized algorithms:

- **Oblivious adversary** chooses σ upfront and independently of A's random bits; a bound typically takes the form `E[A(σ)]≤cOPT(σ)+β`.
- **Adaptive adversary** may choose the next request based on observed execution; the comparator and scope of the guarantee must be clearly specified.
- A bound **in expectation** differs from a bound **with high probability** and from a bound for **every seed**.

Do not treat a few nice seeds as proof of an expectation bound.

## 7. Ski Rental: Rent or Buy Without Knowing Season Length

### Model

Each day gear is needed: **rent at price 1** for that day or **buy outright once at integer price B≥1**, using it free from the purchase day onward. The season lasts D≥0 days, but online does not know D in advance. There is no resale value or extra fee.

### Offline Benchmark

Knowing D in advance, offline can rent for D days or buy right on day 1. Renting a few days and then buying is no cheaper than buying immediately when D is known.

`OPT(D)=min(D,B)`.

### Break-Even Online Algorithm

**Rent for the first B−1 days. If day B actually arrives, buy at the start of day B.**

The policy uses only the current day index and B, without needing to know D.

`A(D)=D` if `D<B`,

`A(D)=2B−1` if `D≥B`.

If D=0, A=OPT=0. If 0<D<B, A=OPT=D and ratio=1. If D≥B:

`A/OPT=(2B−1)/B=2−1/B`.

Hence for all D:

`A(D)≤(2−1/B)·OPT(D)`.

This is a **strict competitive guarantee**. When B=5, c=1.8; when B=1, buy on the first day if needed and c=1. As B grows large, c approaches 2 from below.

| B | D | Online action | A | OPT | Ratio |
| ---: | ---: | --- | ---: | ---: | ---: |
| 5 | 0 | No days | 0 | 0 | Undefined |
| 5 | 4 | Rent four days | 4 | 4 | 1 |
| 5 | 5 | Rent four days, buy day five | 9 | 5 | 1.8 |
| 5 | 8 | Rent four days then buy | 9 | 5 | 1.8 |
| 1 | 1 | Buy immediately | 1 | 1 | 1 |

### Deterministic Lower Bound: Why Is Break-Even Optimal?

A deterministic policy will buy on some day t if the season continues, or never buy.

- If 1≤t≤B, the adversary sets D=t. Online pays t−1+B, offline pays t; ratio = `1+(B−1)/t≥2−1/B`.
- If t>B, the adversary also sets D=t. Online pays t−1+B, offline pays B; ratio≥2≥2−1/B.
- If it never buys, let D grow without bound; online=D while OPT=B, so the ratio grows unboundedly.

Since the break-even policy achieves the bound 2−1/B, this is the optimal ratio **in the defined integer deterministic model**. The conclusion does not automatically carry over to randomized ski rental.

### Two Weak Policies

**Always rent:** ratio D/B is unbounded when D is huge. **Buy immediately:** if D=1 then ratio=B; it has a finite bound for fixed B, but **no uniform constant independent of B** if B is an input parameter allowed to grow.

### Off-by-One-Day Bug

If you buy at the **start of day B**, you do not pay rent on day B. The cost is B−1+B=2B−1, **not 2B**. If you change the rule to buying at the end of the day, every formula must change.

## 8. Paging: Online LRU vs. Offline Belady

### Model

A cache holds at most k≥1 pages, **initially empty**, and each request is a page. A hit costs 0; a miss (**page fault**) costs 1 and requires loading the page. If the cache is full, one page must be evicted. Free prefetching is disallowed. Online and offline have **the same k and the same request sequence**.

### LRU Looks Only at the Past

**Least Recently Used** evicts the page used furthest back in **the past**. On a hit, recency order must be updated; updating only on a miss is a buggy LRU implementation.

### Belady/MIN Sees the Entire Future

When an eviction is required, **Belady picks the page whose next use is farthest in the future**, or one never used again. In the demand-paging model with uniform fault cost, Belady is **offline optimal**.

The optimality proof uses an **exchange argument**: if an offline schedule evicts a page needed sooner while keeping a page needed later, we can swap that eviction choice along with the future schedule without increasing faults; repeating this yields Belady's rule.

Belady is **not an online algorithm** because it requires the request suffix.

### Example k=2

Sequence `[1,2,3,1,2,3]`.

LRU misses on **all six requests**, because after the first two pages, every upcoming page has just been evicted.

Belady loads 1, loads 2, and when 3 arrives evicts 2 because 2 is used later than 1. Request 1 is a hit; the next request 2 is a miss and can evict 1; the final request 3 is a hit. Total **Belady=4**, whereas LRU=6.

Observed ratio: `6/4=1.5`.

### LRU Guarantee

In the standard model, LRU satisfies:

`LRU(σ)≤k·OPT(σ)+k`.

This is **k-competitive with additive constant k**; do not drop the additive constant to claim a strict ratio. When k=1, LRU and offline are forced to behave identically: the cache holds only one page.

## 9. Proving the LRU Bound via Potential Function

Rank the pages in the LRU cache:

- Rank 1 for the most recently used page.
- Ranks 2,…,k for less recent pages.
- Rank k+1 for pages **not in the LRU cache**.

Define the potential:

`Φ=Σ_(p∈cache_OPT) rank_LRU(p)`.

Φ≥0 and initially 0 because both caches are empty. For each request, imagine offline serves first and then LRU serves; the two caches remain independent so the outcome is unchanged.

**Offline hit:** offline cache does not change, Φ is unchanged.

**Offline miss with full offline cache:** replaces a page of rank≥1 with the new page of rank≤k+1, so Φ increases by at most k.

**Offline miss while not full:** adds a page of rank≤k+1; Φ increases by at most k+1. There are **at most k such events**, because offline starts empty and never voluntarily discards a page.

After offline serves, the requested page is in OPT's cache.

**LRU hit:** that page's rank drops to 1; some OPT pages that preceded it in recency order increase in rank by at most 1, and total Φ does not increase.

**LRU miss:** the requested page drops from rank k+1 to rank 1, reducing Φ by k. At most k−1 other OPT pages increase in rank by one, so Φ decreases by at least 1.

Summing over the sequence:

`faults_LRU + (Φ_final−Φ_initial)≤k·faults_OPT+k`.

Since Φ_initial=0 and Φ_final≥0:

`faults_LRU≤k·faults_OPT+k`.

The additive constant k comes from at most k initializations of the offline cache. This is an example of competitive analysis using a **potential function**, tracking the state discrepancy between online and offline.

## 10. Independent Paging Oracle: Bitmask DP

To check the Belady code itself, use an oracle **not based on the farthest-in-future rule**.

When the universe has u≤8 pages, encode the set of cached pages as a bitmask. Let `DP(i,mask)` = **minimum** faults to serve the suffix starting at position i, given cache state `mask`.

- If i=T: DP=0.
- If page p is already present: DP(i+1,mask).
- If miss and cache has room: 1+DP(i+1,mask∪{p}).
- If miss and cache is full: 1+minimum over **all pages q** eligible for eviction: `DP(i+1,(mask\{q})∪{p})`.

The recurrence considers **all eviction choices**, so it computes exact offline OPT for small inputs, independently of Belady's algorithm. The code below checks `beladyFaults==exactPagingDp`.

Oracle complexity is roughly O(T·2^u·k) time and O(T·2^u) memory. Use only on **small inputs** for verification, not as an online implementation for general data.

## 11. List Scheduling: Assigning a New Job to the Lightest Machine

There are m≥1 **identical** machines, and jobs arrive sequentially. When job j arrives, its duration `p_j>0` is known and it must be assigned immediately to a machine. Jobs cannot be split or moved after assignment.

This model uses **reveal order**, with no real release times forcing machines to wait idly. The goal is to minimize **makespan**:

`C_max=max_i load_i`,

where `load_i` is the total duration of jobs on machine i.

**Online List Scheduling:** assign each new job to the machine with the **smallest current load**. Break ties by lowest index.

**Offline OPT:** inspects the entire job sequence and distributes it across the same m machines to minimize makespan.

### Proof of (2−1/m)-Competitive

Let total duration `P=Σp_j`, and longest job `p_max`.

Every offline schedule satisfies:

`OPT≥P/m` and `OPT≥p_max`.

Consider the job j that **finishes last** in the online schedule. When it was assigned, the chosen machine had the smallest load s, so:

`s≤(total work arrived before j)/m≤(P−p_j)/m`.

Online makespan:

`A=s+p_j≤P/m+(1−1/m)p_j`.

From the two lower bounds:

`A≤OPT+(1−1/m)OPT=(2−1/m)OPT`.

Thus List Scheduling is **strictly (2−1/m)-competitive** under this model.

### Tight Inputs

- m=2, jobs `[1,1,2]`. Online loads [3,1], makespan 3. Offline puts [1,1] on one machine and [2] on the other, OPT 2; ratio=3/2.
- m=3, jobs `[1,1,1,1,1,1,3]`. Online loads [5,2,2], makespan 5. Offline puts job 3 alone and splits the six jobs of size 1 onto the remaining two machines, OPT 3; ratio=5/3.

In general, sending m(m−1) jobs of length 1 first followed by one job of length m gives online makespan 2m−1 and offline m, hitting the exact bound `2−1/m`.

### Why Must the Model Be Stated Explicitly?

If there are **real release times**, a machine might have to wait for a job to arrive, and makespan is no longer just total load. If machines have different speeds, picking the smallest-load machine may be wrong. If jobs can be split or migrated, the feasible space changes too. Do not apply the theorem above to those variants without a new proof.

## 12. Comparison Table of the Three Guarantees

| Problem | Online knows only | Offline knows | Guarantee |
| --- | --- | --- | --- |
| Ski Rental | Current day, price B | Full horizon D | Strict `2−1/B` |
| Paging LRU | Access history and cache | Entire suffix, using Belady | `A≤kOPT+k` |
| List Scheduling | Arrived jobs and machine loads | All jobs | Strict `2−1/m` |

The three models share the same comparison principle but have different constraints. One cannot transfer a factor from one model to another merely by renaming the algorithm.

## 13. Complete Java 17+ Program

Save as **`OnlineCompetitiveRatioDemo.java`**. The program includes three online algorithms, three offline baselines, and small verification oracles:

- **Ski:** simulates arriving days; the buy decision relies only on day index and B, without looking ahead at D.
- **Paging:** access-order `LinkedHashMap` for LRU, future-scanning Belady, and bitmask DP exploring all eviction choices.
- **Scheduling:** List Scheduling assigns to the lightest machine; offline oracle exhaustively searches assignments for n≤10 jobs.
- **Testing:** 500 ski seasons, 350 paging traces, and 350 scheduling instances; computes ratio only when OPT>0, checking inequalities even when OPT=0.

~~~java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Random;
import java.util.Set;
import java.util.TreeSet;

public class OnlineCompetitiveRatioDemo {
    record SkiResult(long cost, int rentedDays, boolean bought) {}

    static SkiResult skiRental(int buyCost, int days) {
        if (buyCost < 1 || days < 0)
            throw new IllegalArgumentException("Invalid ski input");
        long cost = 0;
        int rented = 0;
        boolean bought = false;
        // The harness reveals one day at a time; decisions
        // depend only on the current day and known buyCost.
        for (int day = 1; day <= days; day++) {
            if (day == buyCost) {
                cost += buyCost;
                bought = true;
                break; // Remaining days after purchase are free.
            }
            cost++;
            rented++;
        }
        return new SkiResult(cost, rented, bought);
    }

    static long skiOffline(int buyCost, int days) {
        if (buyCost < 1 || days < 0)
            throw new IllegalArgumentException("Invalid ski input");
        return Math.min((long) buyCost, (long) days);
    }

    static String ratio(long online, long offline) {
        return offline == 0 ? "undefined"
                : String.format(Locale.ROOT, "%.3f",
                        (double) online / offline);
    }

    static void showSki(String name, int b, int days) {
        SkiResult a = skiRental(b, days);
        long opt = skiOffline(b, days);
        boolean bound = a.cost() >= opt
                && a.cost() <= (2.0 - 1.0 / b) * opt + 1e-9;
        if (!bound) throw new AssertionError("Ski bound failed");
        System.out.printf(Locale.ROOT,
                "%s rent=%d bought=%s online=%d offline=%d"
                + " ratio=%s bound=%s%n",
                name, a.rentedDays(), a.bought(), a.cost(),
                opt, ratio(a.cost(), opt), bound);
    }

    // Online LRU: get() refreshes order on a hit.
    static int lruFaults(int[] requests, int capacity) {
        if (capacity < 1)
            throw new IllegalArgumentException("Invalid cache");
        LinkedHashMap<Integer, Boolean> cache =
                new LinkedHashMap<>(16, .75f, true);
        int faults = 0;
        for (int page : requests) {
            if (cache.get(page) != null) continue;
            faults++;
            if (cache.size() == capacity) {
                Iterator<Integer> it = cache.keySet().iterator();
                it.next();
                it.remove(); // Least recent first.
            }
            cache.put(page, Boolean.TRUE);
        }
        return faults;
    }

    // Offline Belady uses future requests.
    static int beladyFaults(int[] requests, int capacity) {
        if (capacity < 1)
            throw new IllegalArgumentException("Invalid cache");
        Set<Integer> cache = new TreeSet<>();
        int faults = 0;
        for (int i = 0; i < requests.length; i++) {
            int page = requests[i];
            if (cache.contains(page)) continue;
            faults++;
            if (cache.size() == capacity) {
                int victim = 0, farthest = -1;
                for (int q : cache) {
                    int next = requests.length;
                    for (int j = i + 1; j < requests.length; j++) {
                        if (requests[j] == q) {
                            next = j;
                            break;
                        }
                    }
                    if (next > farthest
                            || (next == farthest && q < victim)) {
                        farthest = next;
                        victim = q;
                    }
                }
                cache.remove(victim);
            }
            cache.add(page);
        }
        return faults;
    }

    // Independent offline oracle: explore all legal evictions.
    static int exactPagingDp(int[] requests, int k, int u) {
        if (u < 1 || u > 8 || k < 1 || k > u)
            throw new IllegalArgumentException("Need 1<=k<=u<=8");
        for (int page : requests)
            if (page < 0 || page >= u)
                throw new IllegalArgumentException("Invalid page");
        int[][] memo = new int[requests.length + 1][1 << u];
        for (int[] row : memo) Arrays.fill(row, -1);
        return pagingRec(0, 0, requests, k, u, memo);
    }

    static int pagingRec(int index, int mask,
            int[] requests, int k, int u, int[][] memo) {
        if (index == requests.length) return 0;
        if (memo[index][mask] >= 0)
            return memo[index][mask];
        int bit = 1 << requests[index];
        int result;
        if ((mask & bit) != 0) {
            result = pagingRec(index + 1, mask,
                    requests, k, u, memo);
        } else if (Integer.bitCount(mask) < k) {
            result = 1 + pagingRec(index + 1, mask | bit,
                    requests, k, u, memo);
        } else {
            result = Integer.MAX_VALUE;
            for (int p = 0; p < u; p++) {
                int old = 1 << p;
                if ((mask & old) == 0) continue;
                result = Math.min(result,
                        1 + pagingRec(index + 1,
                            (mask ^ old) | bit, requests, k, u, memo));
            }
        }
        memo[index][mask] = result;
        return result;
    }

    static void showPaging(String name, int k, int u,
            int[] requests) {
        int online = lruFaults(requests, k);
        int offline = beladyFaults(requests, k);
        if (offline != exactPagingDp(requests, k, u))
            throw new AssertionError("Belady vs exact DP");
        boolean bound = online >= offline
                && online <= k * offline + k;
        if (!bound) throw new AssertionError("Paging bound failed");
        System.out.printf(Locale.ROOT,
                "%s k=%d lru=%d offline=%d ratio=%s bound=%s%n",
                name, k, online, offline,
                ratio(online, offline), bound);
    }

    record Schedule(long[] loads, long makespan) {
        Schedule { loads = loads.clone(); }
        @Override
        public long[] loads() { return loads.clone(); }
    }

    static Schedule listSchedule(int[] jobs, int machines) {
        if (jobs == null || machines < 1)
            throw new IllegalArgumentException("Invalid machines");
        long[] loads = new long[machines];
        for (int duration : jobs) {
            if (duration <= 0)
                throw new IllegalArgumentException("Invalid duration");
            int best = 0;
            for (int j = 1; j < machines; j++)
                if (loads[j] < loads[best]) best = j;
            loads[best] += duration;
        }
        long makespan = 0;
        for (long load : loads)
            makespan = Math.max(makespan, load);
        return new Schedule(loads, makespan);
    }

    // Offline optimal assignment oracle for at most 10 jobs.
    static long exactMakespan(int[] jobs, int machines) {
        if (jobs == null || machines < 1 || jobs.length > 10)
            throw new IllegalArgumentException("Too many jobs");
        if (jobs.length == 0) return 0;
        long[] best = {listSchedule(jobs, machines).makespan()};
        searchSchedules(0, jobs, new long[machines], best);
        return best[0];
    }

    static void searchSchedules(int i, int[] jobs,
            long[] loads, long[] best) {
        if (i == jobs.length) {
            long cost = 0;
            for (long v : loads) cost = Math.max(cost, v);
            best[0] = Math.min(best[0], cost);
            return;
        }
        Set<Long> seen = new HashSet<>();
        for (int m = 0; m < loads.length; m++) {
            if (!seen.add(loads[m])) continue;
            loads[m] += jobs[i];
            if (loads[m] < best[0])
                searchSchedules(i + 1, jobs, loads, best);
            loads[m] -= jobs[i];
        }
    }

    static void showSchedule(String name, int machines,
            int[] jobs) {
        Schedule a = listSchedule(jobs, machines);
        long opt = exactMakespan(jobs, machines);
        boolean bound = a.makespan() >= opt
                && a.makespan()
                    <= (2.0 - 1.0 / machines) * opt + 1e-9;
        if (!bound)
            throw new AssertionError("Scheduling bound failed");
        System.out.printf(Locale.ROOT,
                "%s m=%d jobs=%s loads=%s online=%d"
                + " offline=%d ratio=%s bound=%s%n",
                name, machines, Arrays.toString(jobs),
                Arrays.toString(a.loads()), a.makespan(),
                opt, ratio(a.makespan(), opt), bound);
    }

    static void randomCheck() {
        Random r = new Random(4842026L);
        for (int t = 0; t < 500; t++) {
            int b = 1 + r.nextInt(100);
            int days = r.nextInt(3 * b + 1);
            long actual = skiRental(b, days).cost();
            long expected = days < b ? days : 2L * b - 1;
            if (actual != expected
                    || actual > (2.0 - 1.0 / b)
                            * skiOffline(b, days) + 1e-9)
                throw new AssertionError("Random ski");
        }
        System.out.println("skiRandom=PASS (500 cases)");

        for (int t = 0; t < 350; t++) {
            int k = 1 + r.nextInt(3);
            int u = k + 1 + r.nextInt(4);
            int len = 1 + r.nextInt(12);
            int[] req = new int[len];
            for (int i = 0; i < len; i++) req[i] = r.nextInt(u);
            int a = lruFaults(req, k);
            int b = beladyFaults(req, k);
            int opt = exactPagingDp(req, k, u);
            if (b != opt || a < opt || a > k * opt + k)
                throw new AssertionError("Random paging");
        }
        System.out.println("pagingRandom=PASS (350 cases)");

        for (int t = 0; t < 350; t++) {
            int machines = 1 + r.nextInt(4);
            int n = 1 + r.nextInt(9);
            int[] jobs = new int[n];
            for (int i = 0; i < n; i++)
                jobs[i] = 1 + r.nextInt(9);
            long a = listSchedule(jobs, machines).makespan();
            long opt = exactMakespan(jobs, machines);
            if (a < opt
                    || a > (2.0 - 1.0 / machines) * opt + 1e-9)
                throw new AssertionError("Random scheduling");
        }
        System.out.println("scheduleRandom=PASS (350 cases)");
    }

    public static void main(String[] args) {
        showSki("skiNoDays", 5, 0);
        showSki("skiFour", 5, 4);
        showSki("skiFive", 5, 5);
        showSki("skiEight", 5, 8);
        showSki("skiBuyOne", 1, 1);

        showPaging("pagingCycle", 2, 4,
                new int[]{1, 2, 3, 1, 2, 3});
        showPaging("pagingHits", 2, 3,
                new int[]{1, 2, 1, 2});
        showPaging("pagingTriple", 3, 5,
                new int[]{1, 2, 3, 4, 1, 2, 3, 4});
        showPaging("pagingEmpty", 2, 3, new int[0]);

        showSchedule("scheduleTight2", 2,
                new int[]{1, 1, 2});
        showSchedule("scheduleTight3", 3,
                new int[]{1, 1, 1, 1, 1, 1, 3});
        showSchedule("scheduleMixed", 3,
                new int[]{2, 3, 1, 4});
        showSchedule("scheduleEmpty", 2, new int[0]);

        try {
            skiRental(5, -1);
            throw new AssertionError("Expected ski error");
        } catch (IllegalArgumentException expected) {
            System.out.println("negativeDays=rejected");
        }
        try {
            exactPagingDp(new int[]{0, 3}, 2, 3);
            throw new AssertionError("Expected page error");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidPage=rejected");
        }
        try {
            listSchedule(new int[]{1, 0, 2}, 2);
            throw new AssertionError("Expected job error");
        } catch (IllegalArgumentException expected) {
            System.out.println("zeroJob=rejected");
        }
        randomCheck();
    }
}
~~~

### Compile and Run

~~~bash
javac -encoding UTF-8 OnlineCompetitiveRatioDemo.java
java OnlineCompetitiveRatioDemo
~~~

**Expected output:**

~~~text
skiNoDays rent=0 bought=false online=0 offline=0 ratio=undefined bound=true
skiFour rent=4 bought=false online=4 offline=4 ratio=1.000 bound=true
skiFive rent=4 bought=true online=9 offline=5 ratio=1.800 bound=true
skiEight rent=4 bought=true online=9 offline=5 ratio=1.800 bound=true
skiBuyOne rent=0 bought=true online=1 offline=1 ratio=1.000 bound=true
pagingCycle k=2 lru=6 offline=4 ratio=1.500 bound=true
pagingHits k=2 lru=2 offline=2 ratio=1.000 bound=true
pagingTriple k=3 lru=8 offline=5 ratio=1.600 bound=true
pagingEmpty k=2 lru=0 offline=0 ratio=undefined bound=true
scheduleTight2 m=2 jobs=[1, 1, 2] loads=[3, 1] online=3 offline=2 ratio=1.500 bound=true
scheduleTight3 m=3 jobs=[1, 1, 1, 1, 1, 1, 3] loads=[5, 2, 2] online=5 offline=3 ratio=1.667 bound=true
scheduleMixed m=3 jobs=[2, 3, 1, 4] loads=[2, 3, 5] online=5 offline=4 ratio=1.250 bound=true
scheduleEmpty m=2 jobs=[] loads=[0, 0] online=0 offline=0 ratio=undefined bound=true
negativeDays=rejected
invalidPage=rejected
zeroJob=rejected
skiRandom=PASS (500 cases)
pagingRandom=PASS (350 cases)
scheduleRandom=PASS (350 cases)
~~~

**Meaning of each output group.** Ski Rental compares A against `min(D,B)`; B=5, D=5 or D=8 both have ratio 1.8. Paging compares LRU against **Belady and exact DP**; sequence [1,2,3,1,2,3] yields 6 vs. 4. Scheduling compares against the optimal offline assignment; [1,1,2] and six jobs of size 1 followed by job 3 both hit the theoretical factor. Empty inputs with OPT=0 report an undefined ratio instead of dividing by zero. Invalid-data tests confirm the API **rejects** out-of-model inputs.

**Random testing.** 500 ski cases compare directly against the closed-form formula; 350 paging traces compare Belady against the DP oracle and check the LRU bound; 350 scheduling instances compare against the exact oracle and the 2−1/m bound. This is **empirical verification on tested inputs**, not a substitute for a mathematical proof over all sequences.

## 14. Complexity

| Component | Time | Auxiliary Space |
| --- | --- | --- |
| Ski Rental iterating up to purchase/end day | O(min(D,B)) | O(1) |
| LRU with LinkedHashMap | O(T) average | O(k) |
| Simple Belady scanning suffix | O(T²k) | O(k) |
| Offline paging DP with u pages | O(T·2^u·k) | O(T·2^u) |
| List Scheduling scanning m machines per job | O(nm) | O(m) |
| Exact Scheduling searching assignments | O(m^n) worst case | O(m+n) for stack/loads, excluding auxiliary structures |

List Scheduling can be sped up with a priority queue to O(n log m), and Belady by preprocessing next-access indices, but the demo prioritizes clarity of **online vs. offline** and quality proofs.

## 15. When the Model Changes

- **Ski Rental with rental price r different from 1:** the buy threshold depends on B/r; do not reuse the `2−1/B` formula from the unit-rent model.
- **Paging with unequal fault costs:** uniform-fault proofs for LRU and Belady may no longer hold.
- **Paging where offline has a larger cache:** changes to the resource augmentation model; do not compare directly using the old bound.
- **Scheduling with different machine speeds:** the least-loaded machine is not necessarily the fastest; the 2−1/m bound does not apply automatically.
- **Scheduling with release times:** makespan depends on waiting, not just total load; a different comparator is needed.
- **Scheduling allowing job splitting:** the feasible space differs from the nonpreemptive model; do not apply the proof unchanged.
- **Randomized online:** must specify whether the adversary chooses the sequence upfront or adaptively, and whether the bound is in expectation, high probability, or worst case over all runs.

## 16. Common Pitfalls

1. Letting online know D or the request suffix before deciding.
2. Comparing against an offline algorithm with extra cache or machines without stating so.
3. Using an unoptimal offline heuristic as OPT.
4. Computing A and OPT on two different sequences.
5. Confusing the competitive ratio formulas for MIN and MAX problems.
6. Dividing by OPT=0.
7. Dropping the additive β from a competitive bound.
8. Measuring a ratio on a benchmark and calling it the worst-case bound.
9. Confusing competitiveness with regret against a different comparator.
10. Inferring a per-seed bound from an expected bound.
11. Failing to define oblivious vs. adaptive adversary.
12. Ski: buying at the end of day B while computing cost as if bought at the start of the day.
13. Ski: letting offline rent first and then buy even though offline knows D.
14. Ski: forgetting the B=1 or D=0 cases.
15. Paging: failing to update LRU order on a hit.
16. Paging: calling Belady online.
17. Paging: allowing offline free prefetching.
18. Paging: failing to independently verify Belady with DP on small inputs.
19. Paging: counting hits instead of faults for the MIN objective.
20. Scheduling: computing makespan as sum of jobs instead of max load.
21. Scheduling: assigning jobs based on unrevealed jobs.
22. Scheduling: letting offline split jobs while online cannot.
23. Scheduling: applying the identical-machines bound to heterogeneous-speed machines.
24. Not checking feasibility before comparing with OPT.
25. Not testing tight worst-case sequences.
26. Treating a handful of random tests as a proof for all inputs.
27. Not stating model assumptions before citing a theorem.
28. Failing to distinguish an upper bound for one algorithm from a lower bound for a whole class.

## 17. Exercises with Solutions

**Exercise 1.** What does online know when processing r_t? **Answer:** the prefix r₁..r_t and pre-announced parameters.

**Exercise 2.** What is offline OPT allowed to know? **Answer:** the full sequence, while keeping the same resources and constraints.

**Exercise 3.** In a MIN problem with feasible A, how do A and OPT relate? **Answer:** A≥OPT.

**Exercise 4.** What is the relation in a MAX problem? **Answer:** A≤OPT.

**Exercise 5.** What is strictly c-competitive for MIN? **Answer:** `A≤cOPT` on every sequence.

**Exercise 6.** What does a bound with an additive constant look like? **Answer:** `A≤cOPT+β`, with β not growing with sequence length.

**Exercise 7.** From A≤2OPT+10, does A≤2OPT follow? **Answer:** no.

**Exercise 8.** When A=OPT=0, what is A/OPT? **Answer:** undefined.

**Exercise 9.** For MAX, what does γ=0.8 mean? **Answer:** A≥0.8OPT on all inputs in the model.

**Exercise 10.** Which c corresponds to γ=0.8? **Answer:** c=1.25.

**Exercise 11.** How does competitive ratio differ from regret? **Answer:** the full-sequence offline comparator usually differs from regret's comparator class.

**Exercise 12.** With B=5, D=4, what is ski offline OPT? **Answer:** 4.

**Exercise 13.** With B=5, D=5, what is ski offline OPT? **Answer:** 5.

**Exercise 14.** On which day does the B=5 break-even policy buy? **Answer:** start of day 5 if the season continues.

**Exercise 15.** With B=5, D=5, how much does online spend? **Answer:** 9.

**Exercise 16.** What is the corresponding ratio? **Answer:** 9/5=1.8.

**Exercise 17.** With B=5, D=8, how much does online spend? **Answer:** still 9, because it already bought.

**Exercise 18.** What ratio does deterministic break-even Ski Rental achieve? **Answer:** 2−1/B.

**Exercise 19.** Why does always-rent have no finite ratio when D is unbounded? **Answer:** D grows arbitrarily large while OPT≤B.

**Exercise 20.** What information does LRU use? **Answer:** past page usage history.

**Exercise 21.** What information does Belady need? **Answer:** farthest next use in the future.

**Exercise 22.** With k=2 and sequence [1,2,3,1,2,3], how many LRU faults occur? **Answer:** 6.

**Exercise 23.** What is offline Belady on that sequence? **Answer:** 4.

**Exercise 24.** What is the actual ratio of the two results? **Answer:** 1.5.

**Exercise 25.** What is the LRU bound with additive constant? **Answer:** `LRU≤kOPT+k`.

**Exercise 26.** Why does paging DP help verify Belady? **Answer:** it examines all eviction choices instead of repeating Belady's rule.

**Exercise 27.** Which machine does List Scheduling assign a new job to? **Answer:** the machine with the smallest current load.

**Exercise 28.** With total P and m machines, OPT≥what? **Answer:** OPT≥P/m.

**Exercise 29.** With longest job p_max, OPT≥what? **Answer:** OPT≥p_max.

**Exercise 30.** What is the List Scheduling bound? **Answer:** `A≤(2−1/m)OPT`.

**Exercise 31.** With m=2 and jobs [1,1,2], what is A/OPT? **Answer:** 3/2=1.5.

**Exercise 32.** With m=3, six jobs of size 1 then job 3, what are A and OPT? **Answer:** A=5, OPT=3.

**Exercise 33.** Does an expected bound hold for every single seed? **Answer:** no.

**Exercise 34.** When does an oblivious adversary choose the sequence? **Answer:** fixed upfront, independent of A's random bits.

**Exercise 35.** Do 350 passing paging tests prove the bound for all inputs? **Answer:** no, a mathematical proof is required.

**Exercise 36.** Can the scheduling bound be transferred directly to non-identical machines? **Answer:** no, because the model has changed.

## 18. Checklist

1. Have you defined how and when events are revealed?
2. Does online truly avoid looking at the suffix when deciding?
3. Does offline OPT use the exact same sequence, resources, and costs?
4. Is OPT a certified optimal solution?
5. Is every online action feasible?
6. Are MIN/MAX and inequality directions right?
7. Is the bound strict or with β, and stated explicitly?
8. Are OPT=0 and negative values handled?
9. Are competitive upper and lower bounds distinguished?
10. If randomized, are the adversary and guarantee type defined?
11. Does Ski satisfy B≥1, D≥0, buy at start of day B, and compute `min(D,B)`?
12. Does Paging have identical cache size k and empty initial state?
13. Does LRU refresh recency on a hit?
14. Is Belady used only as offline, and checked against a small DP oracle?
15. Does Scheduling have m identical machines, positive jobs, no preemption, and no real release times?
16. Does makespan equal the maximum load?
17. Have worst-case tight sequences been tested?
18. Have empty sequences, invalid inputs, and OPT=0 been tested?
19. Are A, OPT, ratio, bound, and bound reasoning printed when reporting?
20. Do you remember that empirical tests do not replace a proof for all σ?

**Conclusion:** Competitive ratio compares an **online algorithm lacking future information** against an **offline OPT knowing the entire sequence** yet **granted no extra resources**. Ski Rental achieves strict factor `2−1/B`, LRU satisfies `kOPT+k` in the standard paging model, and List Scheduling achieves strict factor `2−1/m`. One must separate **guarantees over all sequences** from **empirical ratios**, while explicitly stating additive constants, adversaries, and the OPT=0 case.
