# Prefix Sums for Grouping Range Transitions in Dynamic Programming

In many **dynamic programming (DP)** problems, the current state does not receive contributions from just a few prior states, but from **every state in a contiguous index range**. Iterating through the entire range for each state easily yields **O(n²)** or **O(nK)** time complexity. When the combination operation is **addition**, we can use **prefix sums of the DP array itself** to fetch a range sum in **O(1)**, reducing transitions from millions of loop iterations to a constant number per state.

This is a pattern belonging to **dynamic programming optimization**, not merely a lesson on prefix sums over a static input array. DP values are **computed incrementally**, and the prefix sums must also be **maintained in the correct dependency order**.

This lesson develops four closely related scenarios:

1. **Counting ways to reach position i with step lengths in [L,R]**: each state takes the sum from a range of previous states.
2. **Jump limits depending on the starting position**: each state sends contributions to a **target range**, using a **difference array** as the dual optimization.
3. **Counting ways to select coins with bounded quantities**: using a **sliding window sum per residue class** to group multiple transitions.
4. **Extensions**: multiple intervals, linearly weighted sums, aggregation operations other than addition, and choosing among prefix sum, sliding window, and Fenwick tree.

## 1. When to look at a DP recurrence and think of prefix sums?

Consider the general recurrence:

**dp[i] = ∑ dp[j]**, for all **j in the segment [left(i), right(i)]**, where every j is **less than i**.

If left(i), right(i) vary with i, the direct approach is:

~~~text
for i = 1 .. n:
    dp[i] = 0
    for j = left(i) .. right(i):
        dp[i] += dp[j]
~~~

When an interval has O(n) elements, the total can require **O(n²)** additions.

Characteristics that enable optimization:

- The states to be combined have indices forming **one contiguous interval** or **a small number of contiguous intervals**.
- Each state in the interval contributes with the same coefficient or a separable coefficient.
- The aggregation operation is addition, so the sum of a segment can be obtained from the **difference of two prefix sums**.
- Source states have already been computed before the target state needs them.

If valid indices are **scattered without forming intervals**, or have complex per-j conditions, we **must not** blindly replace them with the sum of all [left,right] because that would include invalid transitions.

### Distinguishing two kinds of prefix sums

**Input prefix sums:** P[i] = sum of a[0..i) of a fixed input. This is a structure for data range-sum queries.

**DP prefix sums:** P[i] = sum of dp[0..i). The values dp[i] are not available from the start; they are computed **step-by-step in order**, then P is updated. This is a structure used to **compute subsequent DP states faster**.

In this lesson, unless otherwise noted, P[i] denotes **DP prefix sums**, not prefix sums of the input array.

## 2. Indexing convention: half-open intervals to avoid off-by-one errors

Suppose the DP array is **0-indexed**. Define:

**P[0] = 0**,

**P[t] = dp[0] + dp[1] + ... + dp[t−1]** for t ≥ 1.

In other words, **P[t] = ∑_{0≤j<t} dp[j]**.

For a half-open index interval **[l,r)** with 0≤l≤r:

**sum(dp[l..r)) = P[r] − P[l]**.

If the problem/recurrence uses a **closed interval [l,r]**, then:

**sum(dp[l..r]) = P[r+1] − P[l]**.

For example, when the computed DP values are:

~~~text
index i:  0  1  2  3  4
dp[i]:    1  0  1  1  1
P[t]:     0  1  1  2  3  4
          0  1  2  3  4  5  <- index t of P
~~~

The sum dp[2]+dp[3]+dp[4] = **3**; by the formula it is **P[5]−P[2] = 4−1 = 3**.

**P has one more slot than dp.** If dp has n+1 states from 0 to n, P needs at least n+2 slots to hold P[n+1].

### Correct update order in DP

When computing dp[i] from states j<i, we already have P[0]..P[i]. Only after computing dp[i] do we write:

**P[i+1] = P[i] + dp[i]**.

Do not update P[i+1] before dp[i] is determined. If the formula for dp[i] accidentally reads P[i+1], it may include **dp[i] itself** in the calculation, creating a circular dependency.

## 3. Main problem: counting ways to reach n using steps of length L to R

There are positions 0,1,...,n. Starting at 0, each step must move forward by an integer length **d∈[L,R]**, with **1≤L≤R**. How many **ordered sequences of steps** take us to exact position n?

For example, with L=2, R=3, and n=8, there are four step sequences:

~~~text
2 + 2 + 2 + 2
2 + 3 + 3
3 + 2 + 3
3 + 3 + 2
~~~

Step order **matters**, so 2+3+3, 3+2+3, and 3+3+2 are three different ways.

### 3.1. State definition

**dp[i] = number of step sequences with total sum exactly i**.

Base case:

**dp[0]=1** because there is exactly **one empty step sequence** reaching position 0.

Do not set dp[0]=0, since every step sequence starts from this state. For i<0, treat dp[i]=0 when writing the general formula; in code it is better to **clamp the interval** rather than access negative array indices.

### 3.2. Direct transition formula

A sequence ending at i has a **last step of length d**, where L≤d≤R. Before the last step, we must stand at **i−d**. Therefore:

**dp[i] = ∑_{d=L..R} dp[i−d]**, summing only i−d≥0.

Substitute **j=i−d**. As d runs from L to R, j runs through the closed interval:

**j∈[i−R, i−L]**.

After clamping to the valid range:

**left = max(0, i−R)**,

**right = i−L**.

If **right<left**, there is no valid last step, so set dp[i]=0. Otherwise:

**dp[i] = ∑_{j=left..right} dp[j]**.

This is precisely the **sum of a contiguous segment of previous states**.

### 3.3. From an O(R−L+1) loop to an O(1) prefix difference

From the definition of P:

**dp[i] = P[right+1] − P[left]** if right≥left.

After computing:

**P[i+1] = P[i] + dp[i]**.

Pseudocode:

~~~text
dp[0] = 1
P[0] = 0
P[1] = 1

for i = 1 .. n:
    left  = max(0, i-R)
    right = i-L

    if right < left:
        dp[i] = 0
    else:
        dp[i] = P[right+1] - P[left]

    P[i+1] = P[i] + dp[i]
~~~

Since L≥1, **right=i−L≤i−1**, meaning **right+1≤i**. Thanks to that, when computing dp[i], both prefix sums being read already exist. This is the decisive point ensuring the algorithm has a **valid dependency order**.

### 3.4. Tracing the example L=2, R=3, n=8

| i | Source range [left,right] | Formula | dp[i] |
| ---: | --- | --- | ---: |
| 0 | Base | Empty sequence | 1 |
| 1 | Empty | No step that short | 0 |
| 2 | [0,0] | dp[0] | 1 |
| 3 | [0,1] | dp[0]+dp[1] | 1 |
| 4 | [1,2] | dp[1]+dp[2] | 1 |
| 5 | [2,3] | dp[2]+dp[3] | 2 |
| 6 | [3,4] | dp[3]+dp[4] | 2 |
| 7 | [4,5] | dp[4]+dp[5] | 3 |
| 8 | [5,6] | dp[5]+dp[6] | 4 |

Result array:

~~~text
dp = [1, 0, 1, 1, 1, 2, 2, 3, 4]
~~~

Sums of previous states continue to be fetched from P without re-scanning [left,right]. The result dp[8]=4 matches the four listed step sequences.

### 3.5. Complexity

If computed directly by looping over d, each state must check up to K=R−L+1 step lengths, so total time is **O(nK)**, which for K=Θ(n) is O(n²).

Using P:

- Each state reads only **two elements of P**, subtracts, and updates one slot.
- Time **O(n)**.
- Memory **O(n)** for dp and P (can be reduced if only nearby values are needed to update a window).

This is a classic example of **transition optimization**: without changing the states or the answer, repeated addition is replaced by a prefix sum.

## 4. Proving correctness of the recurrence and optimization

There are two layers of reasoning.

### 4.1. Proving the recurrence is correct

Every valid step sequence to i has a **unique last step** of length d∈[L,R]. Removing that last step leaves a step sequence to i−d. Conversely, appending d to the end of a valid sequence to i−d produces a unique sequence to i.

Groups of solutions partitioned by the **last step value** are disjoint and cover all solutions to i. Therefore:

**dp[i] = sum of dp[i−d] over all valid last steps**.

The base case dp[0]=1 represents the empty sequence. Induction on i proves every dp[i] is correct.

### 4.2. Proving prefix sums do not change the value

Suppose P[t] already equals the sum dp[0..t) for all t≤i. The substitution j=i−d maps the exact set of valid sources onto the **contiguous interval [left,right]**. Hence:

**∑_{j=left..right} dp[j] = P[right+1]−P[left]**.

After computing dp[i] using this equal value, updating P[i+1]=P[i]+dp[i] makes the prefix definition hold for t=i+1. Induction maintains both dp and P.

**Hidden condition to verify:** the formula is valid only when **every j in [left,right] is a valid predecessor with the same coefficient 1**. If there is an additional constraint like "paths may not pass through forbidden cells" or "cannot repeat the step type just chosen," that constraint must be reflected in the state/transition, or an appropriate predecessor set must be used. One must not unconditionally sum the whole interval.

## 5. Source range depending on target i

In real problems, each position i may have its own **last-step range [Lᵢ,Rᵢ]**, or the problem directly gives the predecessor interval **[aᵢ,bᵢ]**.

If the formula is still:

**dp[i] = ∑_{j=aᵢ..bᵢ} dp[j]**, with **0≤aᵢ≤bᵢ<i**,

then we simply write:

**dp[i] = P[bᵢ+1]−P[aᵢ]**.

Each state remains **O(1)** once the two endpoints are known, even when aᵢ and bᵢ vary arbitrarily with i.

For example, for dp[5], if the valid states are only [1,4], we compute **P[5]−P[1]**. If for dp[6] the range changes to [0,2], we compute **P[3]−P[0]**. There is no need to reorder source indices or build a new prefix array for each i.

### Multiple source intervals

If valid predecessors are the **union of two disjoint intervals**:

**[a,b] ∪ [c,d]**, with b<c,

then:

**dp[i] = (P[b+1]−P[a]) + (P[d+1]−P[c])**.

Time is O(number of intervals) instead of O(total elements across intervals).

If intervals **overlap** while each source state must be counted **once**, we must first **merge** them or adjust the intersection. Otherwise, states in the intersection will be counted twice.

### Example of a non-contiguous constraint

If we are only allowed to jump **even** lengths in [L,R], predecessors form indices spaced by 2, **not every index of a segment**. Depending on the problem, we can:

- Maintain **separate prefixes for each residue class modulo 2**.
- Re-index variables so valid sources become contiguous.
- Use another structure suited to the index set.

One must prove that the re-grouping covers **the exact set of valid transitions**, without adding wrong elements.

## 6. Modulo: prefix subtraction must be normalized

Counts can be very large. Many problems ask for the result **mod M**, with M>0. Then maintain all dp[i], P[i] **mod M**:

**dp[i] ≡ P[right+1]−P[left] (mod M)**,

**P[i+1] ≡ P[i]+dp[i] (mod M)**.

Languages have different remainder rules. In Java, the expression **(a−b)%M** can be negative if a−b is negative. Thus one commonly uses:

~~~java
static long normalize(long x, long mod) {
    long r = x % mod;
    return r < 0 ? r + mod : r;
}
~~~

If **a and b are both in [0,M)**, one can compute **(a−b+M)%M** provided adding M does not overflow the numeric type. The `normalize` function in the program uses `long` and a modulus constant much smaller than `Long.MAX_VALUE`.

### What does a modulo value of 0 mean?

**ways[i] mod M = 0 does not mean i is unreachable.** The true number of ways could be M, 2M, or another multiple of M. If the problem also asks **whether a state is reachable**, do not infer reachability from the modulo count; store a separate **reachable[]** array or use state-reachability logic independent of the modulo count.

### When is BigInteger needed?

If the problem requires **exact counts** and the number of ways is too large for `long`, `BigInteger` can be used. The prefix formula and subtraction remain valid, though each `BigInteger` addition/subtraction costs time depending on the **bit length of the count**. Thus the O(n) time statement above is a bound under the **unit-cost arithmetic model** or when using modulo with constant-time operations.

## 7. Sliding window: same aggregation, potentially less memory

For a fixed step interval [L,R]:

**dp[i] = dp[i−R]+...+dp[i−L]** (valid indices only).

When increasing i by 1, the source window also shifts right. If we define **window[i]** as the sum of states in the valid range for dp[i], algebraically we have:

**window[i+1] = window[i] + dp[i+1−L] − dp[i−R]**,

where negative indices are treated as zero contribution and subtracted/added only when the source is valid.

This approach is called a **sliding window sum**; each step only adds a new element and drops an old one, also achieving **O(n)** time.

It is especially useful when:

- The window width K is small compared to n.
- We only need to keep a circular buffer of states still within usable range.
- We do not need to re-query arbitrary historical prefixes.

However, if endpoints vary **non-monotonically** (e.g., one step queries [1,10], another queries [0,3]), "shifting the current window" is no longer simple. The prefix array P lets us fetch **any completed segment** with two reads, making it easier to implement and less error-prone for varying source ranges.

**Do not confuse sliding window sum with a monotonic deque.** Window sum uses **addition/subtraction**; if DP needs the **min or max of a window**, a **monotonic deque** can be used to push elements and expire old ones. Prefix subtraction cannot directly compute min/max.

## 8. Dual form: one source sends contributions to an entire target range

So far, each vertex i **pulls the sum from a source range**:

**dp[i] = sum(dp[j] over j in a range before i)**.

There is an inverse problem form:

> Once dp[j] is known, we need to **add dp[j] to all dp[i] for i in a target range**.

For example, at position j, one is allowed to jump forward by lengths in **[Lⱼ,Rⱼ]**, varying by **starting position**. That is, dp[j] sends a contribution to every target i in:

**[j+Lⱼ, j+Rⱼ]**.

Iterating over every target i for each j can take O(n²) because one source broadcasts to many targets.

### Difference array to group range additions

Maintain a **diff[]** array so that adding a value x to every target in **[l,r]** is represented by:

**diff[l] += x**,

**diff[r+1] -= x**.

When scanning target indices from small to large, maintain **running += diff[i]**. Then `running` is the **sum of all contributions broadcast into position i**.

For paths starting from 0:

1. Set **dp[0]=1** as the base case.
2. At each position i, add diff[i] to `running` to get total contributions reaching i.
3. For i>0, set **dp[i]=running**.
4. If i<n, broadcast dp[i] to the valid target range **[i+Lᵢ, min(n,i+Rᵢ)]** via two diff updates.
5. Do not send contributions past n; if the target range lies completely beyond n, skip it.

The condition **Lᵢ≥1** guarantees every update targets indices **strictly greater than i**. Consequently, by the time we reach target i, all sources j<i have already had a chance to broadcast their contributions to i.

### Concrete example

We want to reach position 5. Each starting position has step bounds as follows:

| Position j | Allowed steps | Reachable targets |
| ---: | --- | --- |
| 0 | [1,2] | 1,2 |
| 1 | [1,2] | 2,3 |
| 2 | [2,3] | 4,5 |
| 3 | [1,2] | 4,5 |
| 4 | [1,1] | 5 |

Ordered path counting results:

~~~text
Position: 0  1  2  3  4  5
Ways:     1  1  2  1  3  6
~~~

Explanation:

- dp[1]=dp[0]=1.
- dp[2]=dp[0]+dp[1]=2.
- dp[3]=dp[1]=1.
- dp[4]=dp[2]+dp[3]=2+1=3.
- dp[5]=dp[2]+dp[3]+dp[4]=2+1+3=**6**.

In the small example we can still list them easily; for large n, diff lets each position perform **two boundary updates** instead of iterating through all targets.

**Distinguish clearly:** prefix sums quickly handle **querying the sum of a source range**; a difference array quickly handles **adding a value to a target range** and recovering via a running sum. Both techniques rely on addition, but serve **two opposite transition directions**.

## 9. Bounded coin counting: grouping by residue classes

A subtler pattern appears in **bounded knapsack / bounded coin change**.

There are m coin denominations; type t has:

- Positive integer denomination **wₜ**.
- Maximum usage limit **cₜ** coins.

How many **unordered combinations** make the exact total T? Denominations are assumed **distinct**, and each type can be chosen 0..cₜ times.

Let **prev[s]** be the number of ways using already processed types to make sum s. When adding a new coin type of denomination w and limit c:

**next[s] = ∑_{k=0..c, kw≤s} prev[s−k×w]**.

Base case before processing any type:

**prev[0]=1**, and for s>0 it is 0.

Every combination after adding type w contains an exact number k coins of type w. Removing those k coins leaves a combination of old types summing to s−kw. The groups by k are disjoint, so the sum formula is valid.

### 9.1. Direct computation can cost O(Tc) per type

If we compute each next[s] by looping k from 0 to c, the time can be **O(Tc)** per denomination. With m types, this becomes **O(mTc_max)** by a simple bound, though the condition kw≤s may reduce actual additions.

### 9.2. Grouping indices by remainder modulo w

The states that can contribute to next[s] are:

**s, s−w, s−2w, ...**.

They all share the same **s mod w**. Therefore, for each remainder r∈[0,w−1], consider the sequence:

**prev[r], prev[r+w], prev[r+2w], ...**.

Let t be the index within this residue sequence. We have:

**next[r+t×w] = sum of at most the last c+1 consecutive elements in the prev sequence of the same remainder**.

This is precisely a **sliding window** problem.

### 9.3. Sliding window formula

When scanning sums s=r+t×w in increasing order:

1. **Add prev[s]** to the window sum.
2. If an element falls past the window of c+1 positions, **subtract prev[s−(c+1)×w]**.
3. Assign **next[s]=window**.

Different remainders r are independent; every sum s belongs to **exactly one residue class**, so each state s is processed once per coin type.

Therefore:

- Time per coin type: **O(T)**.
- Total for m types: **O(mT)** additions/subtractions.
- Memory: **O(T)** to store prev and next.

### 9.4. Example of denominations and limits

Denominations:

~~~text
Denomination: 1  2  3
Max coins:    2  2  1
Target sum T = 5
~~~

There are **3 combinations** making exactly 5:

~~~text
3 + 2
3 + 1 + 1
2 + 2 + 1
~~~

The answer does not count permutations "2+3" and "3+2" as two different combinations.

If T=4, there are three different combinations: **2+2**, **3+1**, **2+1+1**.

If T=0, there is one empty combination using 0 coins. If a coin type has c=0, there is only the k=0 choice so **next[s]=prev[s]**; the window formula still works by adding prev[s] and subtracting the just-expired element of the same residue class.

## 10. Java 17+: three range-transition grouping methods in one program

The following program implements:

- **countByLastStep(n,L,R)**: source is a predecessor range for each dp[i], using prefix sums.
- **countWithVariableJumps(minStep,maxStep)**: each dp[i] broadcasts to a target range, using a difference array.
- **countBoundedCoins(target,values,limits)**: bounded knapsack transition, using sliding windows on residue classes.

Counts are taken **mod 1,000,000,007**, so `long` is safe for addition/subtraction in individual modulo operations. Only **positive step lengths/denominations** are used; there are no self-transitions back to the same state.

~~~java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;

public class PrefixGroupedTransitionsDemo {

    private static final long MOD = 1_000_000_007L;

    private static long norm(long x) {
        long r = x % MOD;
        return r < 0 ? r + MOD : r;
    }

    // dp[i] = sum(dp[j]) with j in [i-R, i-L] intersect [0,i).
    // Returns the whole DP table for inspection.
    static long[] countByLastStep(int target, int minStep, int maxStep) {
        if (target < 0 || minStep <= 0 || minStep > maxStep) {
            throw new IllegalArgumentException("Invalid step range");
        }

        long[] dp = new long[target + 1];
        long[] prefix = new long[target + 2];

        dp[0] = 1;
        prefix[0] = 0;
        prefix[1] = 1;

        for (int i = 1; i <= target; i++) {
            int left = (int) Math.max(0L, (long) i - maxStep);
            int right = i - minStep;

            if (right >= left) {
                dp[i] = norm(prefix[right + 1] - prefix[left]);
            } else {
                dp[i] = 0;
            }

            prefix[i + 1] = norm(prefix[i] + dp[i]);
        }
        return dp;
    }

    // Vertex 0 starts with one path; vertex n is the target.
    // Vertex i in [0,n) can jump d in [minStep[i],maxStep[i]].
    // A range update of dp[i] is recorded in delta.
    static long[] countWithVariableJumps(
            int[] minStep, int[] maxStep) {
        if (minStep == null || maxStep == null
                || minStep.length != maxStep.length) {
            throw new IllegalArgumentException("Invalid jump arrays");
        }

        int n = minStep.length;
        for (int i = 0; i < n; i++) {
            if (minStep[i] <= 0 || minStep[i] > maxStep[i]) {
                throw new IllegalArgumentException("Invalid jump rule");
            }
        }

        long[] dp = new long[n + 1];
        long[] delta = new long[n + 2];
        long running = 0;

        for (int i = 0; i <= n; i++) {
            running = norm(running + delta[i]);
            dp[i] = (i == 0) ? 1 : running;

            if (i == n) {
                continue;
            }

            // Calculate endpoints in long to avoid int overflow.
            long first = (long) i + minStep[i];
            long last = Math.min((long) n,
                                 (long) i + maxStep[i]);
            if (first > last) {
                continue;
            }

            int left = (int) first;
            int right = (int) last;

            delta[left] = norm(delta[left] + dp[i]);
            delta[right + 1] = norm(delta[right + 1] - dp[i]);
        }
        return dp;
    }

    // Counts combinations, not ordered sequences.
    // Each denomination is distinct and has a bounded quantity.
    static long countBoundedCoins(
            int target, int[] values, int[] limits) {
        if (target < 0 || values == null || limits == null
                || values.length != limits.length) {
            throw new IllegalArgumentException("Invalid coin arrays");
        }

        Set<Integer> seen = new HashSet<>();
        for (int i = 0; i < values.length; i++) {
            if (values[i] <= 0 || limits[i] < 0
                    || !seen.add(values[i])) {
                throw new IllegalArgumentException(
                        "Denominations must be distinct and positive");
            }
        }

        long[] previous = new long[target + 1];
        previous[0] = 1;

        for (int type = 0; type < values.length; type++) {
            int value = values[type];
            int limit = limits[type];
            long[] next = new long[target + 1];

            // Each residue has an independent sliding window.
            for (int residue = 0;
                    residue < value && residue <= target;
                    residue++) {
                long window = 0;

                for (long s = residue; s <= target; s += value) {
                    int index = (int) s;
                    window = norm(window + previous[index]);

                    long expired = s - ((long) limit + 1L) * value;
                    if (expired >= 0) {
                        window = norm(
                                window - previous[(int) expired]);
                    }

                    next[index] = window;
                }
            }
            previous = next;
        }

        return previous[target];
    }

    public static void main(String[] args) {
        System.out.println("Fixed steps [2,3], target 8: "
                + Arrays.toString(countByLastStep(8, 2, 3)));
        System.out.println("Fixed steps [2,3], target 0: "
                + Arrays.toString(countByLastStep(0, 2, 3)));
        System.out.println("Fixed steps [3,5], target 1: "
                + Arrays.toString(countByLastStep(1, 3, 5)));

        int[] low = {1, 1, 2, 1, 1};
        int[] high = {2, 2, 3, 2, 1};
        System.out.println("Variable jumps: "
                + Arrays.toString(countWithVariableJumps(low, high)));

        int[] coins = {1, 2, 3};
        int[] limits = {2, 2, 1};
        System.out.println("Bounded coins, target 5: "
                + countBoundedCoins(5, coins, limits));
        System.out.println("Bounded coins, target 4: "
                + countBoundedCoins(4, coins, limits));
        System.out.println("Bounded coins, target 0: "
                + countBoundedCoins(0, coins, limits));
        System.out.println("Bounded [2] x1, target 4: "
                + countBoundedCoins(4,
                        new int[] {2}, new int[] {1}));
    }
}
~~~

Save the source code as **PrefixGroupedTransitionsDemo.java** and run with **JDK 17 or higher**:

~~~bash
javac PrefixGroupedTransitionsDemo.java
java PrefixGroupedTransitionsDemo
~~~

**Exact output:**

~~~text
Fixed steps [2,3], target 8: [1, 0, 1, 1, 1, 2, 2, 3, 4]
Fixed steps [2,3], target 0: [1]
Fixed steps [3,5], target 1: [1, 0]
Variable jumps: [1, 1, 2, 1, 3, 6]
Bounded coins, target 5: 3
Bounded coins, target 4: 3
Bounded coins, target 0: 1
Bounded [2] x1, target 4: 0
~~~

### Why the three functions are not arbitrarily interchangeable

**countByLastStep:** At each position i, **target i collects from a source interval** [i−R,i−L]. The prefix array already holds results for all j<i. Each dp[i] reads two prefix values and updates prefix[i+1].

**countWithVariableJumps:** At position i, **source i broadcasts to a target interval** [i+minStep[i],i+maxStep[i]]. Instead of looping over targets to add dp[i], we mark +dp[i] at the start of the interval and −dp[i] right after the end of the interval. When reaching target k, `running` is the sum of contributions broadcast to k from all earlier sources.

**countBoundedCoins:** A source for sum s can come from **s−k×value** for multiple k. These sources are **not contiguous in index s**, but become contiguous when considering only one **residue class modulo value**. The sliding window retains at most limit+1 elements of the same residue class, corresponding to coin counts k from 0 to limit.

All three use **addition** to combine transitions, yet the **source index set, update direction, and traversal order** differ. These are the factors that must be identified before choosing an optimization structure.

## 11. Java correctness details and edge cases

### Step sequences and prefix sums

- **target=0:** dp[0]=1 for the single empty step sequence.
- **i<L:** no valid last step so dp[i]=0.
- **L=R:** only one step length allowed; the recurrence has at most one source.
- **L>R or L≤0:** the program rejects it because it violates the forward-moving positive-step model.
- **R>target:** harmless; left=max(0,i−R) clips away negative positions.
- **Modulo:** prefix stores remainders, so dp[i] must be normalized after subtraction.

### Jumps depending on starting position

- Arrays minStep/maxStep have length **n**, describing rules for positions **0..n−1**. Position **n is the target**, with no outgoing jump rule.
- If n=0, empty arrays yield dp=[1]: already standing at the target with zero steps.
- Every step must be **positive**, so every transition goes from smaller index to larger index; no backward dependencies.
- Target ranges are clipped at n; targets beyond n do not affect the question of reaching exact position n.
- Use **`long`** when computing i+maxStep[i] to avoid `int` overflow before clamping to n.
- If multiple different sources reach the same target, paths are **summed in count**; do not merely set a boolean reachable flag.
- When ways[i] modulo M equals 0, broadcasting a modulo-0 contribution suffices for the modulo count; to know whether the target is actually reachable, track feasibility separately.

### Bounded coin change

- Each coin type has a **positive denomination**, a **nonnegative limit**, and types are distinct by denomination.
- Limit 0 means that type cannot be used; the formula keeps only k=0.
- If denomination >T, only residue classes 0..T can appear; no need to allocate an array of size denomination.
- When T=0, the empty choice is counted as 1.
- Two entries with the same denomination need clarification: if they represent one coin type with a combined allowed quantity, **merge the limits** first; if they represent distinct item groups, the counting model by group may differ. For instance, duplicate denominations in input do not automatically create a new combination.
- If counts must be exact without modulo, switch the number type to `BigInteger` and reassess addition/subtraction costs; do not keep `long` when overflow is possible.

## 12. Proving correctness of difference arrays for range transitions

Let **dp[i]** be the number of paths from 0 to i. Each already computed source j<i broadcasts dp[j] to all targets within j's valid range.

An update diff[l]+=x, diff[r+1]−=x yields a running sum of:

- **0** before l;
- **x** at every index from l to r;
- **0** after r.

This is a consequence of taking prefix sums over the difference array: the + takes effect starting at l, and the − ends the effect after r. With multiple broadcast intervals, effects add linearly so the running sum at i equals the **sum of dp[j] over all sources j<i having an edge j→i**.

Base case dp[0]=1. Because all edges go to strictly larger indices, scanning i in increasing order ensures all sources j<i have finished broadcasting before dp[i] is determined. Hence dp[i] receives the **exact sum of paths to i**, without omission or duplication; this proves correctness by induction on i.

**Why not use diff to handle every DP type automatically?** Diff supports **adding the same value over a target interval**, and cannot directly perform **min over distinct candidates**, conditional optimization, or transitions whose coefficients depend on individual targets without further decomposition. Likewise, prefix sums cannot directly solve range minimums.

## 13. Proving the residue-class sliding window for bounded knapsack

When adding coin type (w,c), every combination summing to s has a **uniquely determined number k of coins of type w**, 0≤k≤c. Removing k coins of type w leaves a combination of previously processed types summing to s−kw.

Thus the recurrence:

**next[s] = ∑_{k=0..min(c,⌊s/w⌋)} prev[s−kw]**

covers all combinations and the groups by k are disjoint.

Consider each remainder r=s mod w separately. Writing **s=r+t×w**, the sources in the formula take the form:

**r+t×w, r+(t−1)×w, ..., r+(t−c)×w**,

omitting negative indices. These are **c+1 consecutive elements** in the `prev` sequence sharing remainder r.

When t increases by 1:

- Add the new element **prev[r+t×w]**.
- If t−c−1≥0, drop the element that is more than c steps behind: **prev[r+(t−c−1)×w]**.

That is exactly the window formula in Java, since:

**r+(t−c−1)×w = s−(c+1)×w**.

Each s in 0..T belongs to exactly one residue class r; the scans neither miss nor overwrite any state twice. After finishing a coin type, `next` becomes `previous` for the next type, ensuring we **count combinations by coin type**, regardless of coin ordering.

**Point to note:** if written in a single array where newly updated values are immediately reused instead of `previous[s−kw]`, one can **reuse the same coin type beyond its limit** or miscount. The code uses **separate `previous` and `next`** per type.

## 14. Weighted prefix sums: extending when contributions are unequal

Not every formula is a sum of dp[j] with coefficient 1. Suppose:

**dp[i] = ∑_{j=l(i)..r(i)} (a×i + b×j) × dp[j]**,

with constants a,b and sources j<i.

We can split it into:

**dp[i] = a×i × ∑dp[j] + b × ∑j×dp[j]** over the same interval.

Maintain **two prefix arrays**:

**P[t] = ∑_{0≤j<t} dp[j]**,

**W[t] = ∑_{0≤j<t} j×dp[j]**.

Then:

**dp[i] = a×i×(P[r+1]−P[l]) + b×(W[r+1]−W[l])**.

Each state can still be computed in O(1) if the coefficients suit the arithmetic used and the prefixes are built incrementally.

After computing dp[i]:

**P[i+1]=P[i]+dp[i]**,

**W[i+1]=W[i]+i×dp[i]**.

This is an important general pattern: when the weight depends on j as a **linear combination of a few simple functions**, we can maintain **one prefix per component**.

For instance, if the weight in j is a quadratic polynomial **A+Bj+Cj²**, one may need prefixes of **dp[j]**, **j×dp[j]**, and **j²×dp[j]**, provided the expansion fits numeric limits and modulo rules.

**Do not infer that every weight function splits into a few components.** If the coefficient depends arbitrarily on both i and j, a small number of prefix arrays may not suffice.

## 15. Addition is not the only DP aggregation

Range transition optimization usually relies on an algebraic structure matching the query.

| Transition formula over source range | Commonly suitable technique | Notes |
| --- | --- | --- |
| **Sum of dp[j]** | Prefix sum | Answered by difference P[r+1]−P[l] |
| **XOR of dp[j]** | Prefix XOR | Uses XOR of two prefixes |
| **Count of reachable[j] states** | Prefix count of booleans | Counts `true` entries in interval |
| **Does any reachable j exist? (OR)** | Prefix count, or OR-supporting structure | Only checks if count of `true` in range >0 |
| **Min dp[j]** | Monotonic deque if sliding window; sparse table if static | Cannot subtract min of two prefixes |
| **Max dp[j]** | Monotonic deque, segment tree, suitable structure | Depends on update and query pattern |
| **Sum over certain residue classes** | Separate prefix/sliding window per residue | Source set non-contiguous in original indexing |
| **Complex state merge with associative op** | Segment tree or suitable monoid | Inverse may not exist |

### Why can we not use prefix min to compute range min?

Suppose we know the **minimum of dp[0..r)** and the minimum of dp[0..l)**. There is no subtraction operation to remove the minimum before l and recover the remaining minimum. For example, arrays [1,10,9] and [1,2,9] have the same minimums for prefixes of length 1 and length 3, yet their minimums on [1,3) differ (9 vs 2).

**Max/min lack an additive-style inverse**, so a different structure is required. If the source range [i−R,i−L] shifts monotonically, using a **monotonic deque** to hold extremum candidates over the window can reduce O(nR) to O(n) in the spirit of sliding windows, though one must prove element-eviction rules and handle expired indices.

## 16. Prefix sum, Fenwick tree, and segment tree: which to choose?

**DP prefix sum** is especially strong when:

- Values dp[i] are **finalized** once in increasing i order.
- Every query for dp[i] only uses **finalized states j<i**.
- We need range sums of finalized states.
- Already computed dp[j] are never modified.

Then we only need to update P[i+1] after each state; both building and querying take **O(n)** total time.

**Fenwick tree (Binary Indexed Tree)** is useful when:

- **Already processed positions** must be updated multiple times.
- Prefix-sum/range-sum queries are interleaved with updates.
- New values cannot merely be appended at the end of a fixed prefix.

With Fenwick, point updates and prefix queries are typically **O(log n)**. If DP has additive transitions targeting positions in a less favorable order, Fenwick may fit better than array P.

**Segment tree** works when combining **min/max/sum** or a **multi-field state** alongside updates; time is typically O(log n) per query/point update.

**Difference array** is especially suitable when transitions **add to a target range** and we scan targets sequentially to accumulate; it reduces each range broadcast to O(1), as in section 8.

**Do not choose a heavier structure unnecessarily.** If states are simply appended sequentially and queries are always the sum over a finalized source segment, array P is usually simpler and faster than a Fenwick or segment tree in both runtime and code complexity.

## 17. Two dimensions and rectangular transition patterns

The prefix idea extends to 2D DP if many transitions are **sums over a rectangle of already completed states**.

For instance, a state dp[i][j] needs the sum of dp[x][y] in the rectangle:

**x∈[r1,r2), y∈[c1,c2)**,

and all those source states **have already been computed** in the chosen DP order.

Define the 2D prefix sum:

**P[i+1][j+1] = dp[i][j] + P[i][j+1] + P[i+1][j] − P[i][j]**.

Then the rectangle sum is:

**P[r2][c2] − P[r1][c2] − P[r2][c1] + P[r1][c1]**.

If results are modulo M, normalize after addition/subtraction.

### Dependency warning

The O(1) rectangle formula **does not by itself guarantee a valid 2D DP**. If the rectangle includes **dp[i][j] itself** or uncomputed "future" states, aggregating creates circular dependencies or reads uninitialized values.

Write out the **topological order** of states first, and build prefix structures strictly following that order. In some problems, using **row-wise cumulative DP** or prefix arrays only over completed rows is less error-prone than maintaining a global 2D P table from the start.

## 18. Common mistakes when optimizing range transitions

1. **Confusing input prefix sums with DP prefix sums.** A prefix of the input array does not give the sum of ways dp[j].
2. **Mixing up closed/open bounds.** Sum of dp[l..r] must be P[r+1]−P[l], not P[r]−P[l].
3. **Forgetting to initialize dp[0]=1 in step-counting problems.** Loses all ways starting from 0.
4. **Forgetting to update P[i+1] after computing dp[i].** Subsequent states read prefixes missing dp[i].
5. **Reading P[i+1] to compute dp[i] when L=0.** Self-dependency on the state being computed; not standard forward 1D DP.
6. **Allowing negative source indices.** Must clamp `left` with max(0,i−R), or check each j.
7. **Not handling empty intervals.** When right<left, the sum is 0; do not read a meaningless P[right+1].
8. **Summing an entire interval when only some indices in the interval are valid transitions.** Overcounts; must partition sources by the true condition.
9. **Counting a state multiple times due to overlapping intervals.** Interval unions must match duplicate/non-duplicate semantics.
10. **Applying modulo and leaving negative results in Java.** Normalize subtraction.
11. **Concluding unreachability from a modulo-0 count.** The true count can be nonzero.
12. **Summing values before modulo in `int` when overflow is possible.** Use `long` or operations safe for modulus M.
13. **Using prefix subtraction for min/max.** No inverse like addition exists.
14. **Swapping source/target transition direction.** "Target pulls sum from source range" differs from "source adds into target range"; one suits prefixes, the other difference arrays.
15. **Forgetting the minus sign at r+1 in a difference array.** Contributions leak to targets outside the range.
16. **Broadcasting transitions to i or indices smaller than i.** Without cycle-handling structures, left-to-right order is invalid.
17. **Running bounded knapsack like unbounded coin change.** Can exceed the quantity limit of a coin type.
18. **Treating two entries with the same denomination as two distinct types.** Clarify whether counting is by item/type or by denomination combination.
19. **Forgetting the expired element s−(c+1)w when sliding the window.** Uses more than c coins.
20. **Processing only remainder 0 in bounded coins.** Every s belongs to a class s mod w; skipping other classes breaks the answer.
21. **Failing to separate `prev` and `next` per coin type.** Reading updated values of the same type causes duplicate counting or limit violations.
22. **Claiming O(n) when aggregation is not constant time.** `BigInteger`, large state structs, or complex maps can increase cost.
23. **Ignoring memory limits.** 1D prefix is O(n), 2D prefix is O(RC), and multiple residue classes need proper memory sizing.
24. **Optimizing before proving the recurrence.** A fast algorithm for a wrong recurrence still gives the wrong answer.

## 19. Testing by cross-checking against direct transitions

To ensure optimization changes only **how it computes**, not **the result**, keep a slow but clear version for small cases.

### Fixed-step problem

~~~text
slow[0] = 1
for i = 1..n:
    slow[i] = 0
    for d = L..R:
        if i-d >= 0:
            slow[i] += slow[i-d]
~~~

Compare **every slow[i]** against dp[i] from prefixes, not only dp[n].

### Source-broadcasting-to-target-range problem

~~~text
slow[0] = 1
for i = 0..n-1:
    for d = minStep[i]..maxStep[i]:
        if i+d <= n:
            slow[i+d] += slow[i]
~~~

Because all steps are positive, source i is processed before its targets, making this a valid reference.

### Bounded coin problem

~~~text
prev[0] = 1; prev[s>0] = 0

for each type (w,c):
    next[*] = 0
    for s = 0..T:
        for k = 0..c:
            if k*w <= s:
                next[s] += prev[s-k*w]
    prev = next
~~~

The slow version can run on small T to check sliding-window DP. Remember to use **the same modulo or exact-integer rule** in both compared versions.

### Priority edge cases

| Case | Expected outcome / check |
| --- | --- |
| target=0 | One empty way, dp[0]=1 |
| L=R | Only one step length |
| target<L | Positive target unreachable |
| R much larger than target | Clamp negative sources and targets beyond n properly |
| Position with minStep > remaining distance | Broadcasts nothing beyond n |
| Multiple sources hitting the same target | Must sum all |
| Empty source range | dp[i]=0 |
| Bounded coin type with limit=0 | Does not change way count |
| Bounded denomination > target | Type cannot be picked |
| Bounded target=0 | One empty combination |
| Transitions with negative/zero weights | Do not blindly apply forward DP if dependencies are no longer acyclic |
| Modulo producing sum 0 | Do not infer no solution exists |

## 20. Self-check exercises

**Q1.** Given dp[0..4]=[1,0,1,1,1], P[0]=0. Which prefix difference gives dp[2]+dp[3]+dp[4]?  
**Answer:** **P[5]−P[2]=4−1=3**.

**Q2.** Steps of length 2 or 3 are allowed; how many ways to reach position 8?  
**Answer:** **4**: 2+2+2+2, 2+3+3, 3+2+3, 3+3+2.

**Q3.** With last step in [L,R], what is the source index range j for dp[i]?  
**Answer:** **[max(0,i−R), i−L]** if left endpoint does not exceed right endpoint; otherwise no sources.

**Q4.** Why must L≥1 hold in forward index-ordered DP?  
**Answer:** So every source j=i−d < i, meaning source values are already computed; a step of 0 can introduce self-dependency.

**Q5.** Given P[7]=5 and P[3]=2 modulo M=7. What is the sum dp[3..6] modulo 7?  
**Answer:** **(5−2) mod 7 = 3**.

**Q6.** If P[r+1]=2 and P[l]=5 modulo 7, what is the range sum?  
**Answer:** **(2−5) mod 7 = 4**, not −3.

**Q7.** When a source j sends the same contribution to targets [l,r], how is the difference array updated?  
**Answer:** **diff[l]+=dp[j]**, **diff[r+1]−=dp[j]**; during the target scan, take the running sum of diff.

**Q8.** In the start-dependent jump variant of section 8, what is dp[5]?  
**Answer:** **6** because dp[5]=dp[2]+dp[3]+dp[4]=2+1+3.

**Q9.** In bounded coins, why group by remainder s mod w?  
**Answer:** The sources s−k×w of the same state all share the same remainder modulo w; they form a contiguous window when traversing that residue class.

**Q10.** With coins [1,2,3], limits [2,2,1], how many combinations make sum 5?  
**Answer:** **3**: 3+2, 3+1+1, 2+2+1.

**Q11.** Can we take prefix minimums and subtract to find a range minimum like sums?  
**Answer:** **No**, because min has no inverse operation to undo an excluded prefix.

**Q12.** If dp[i] receives sums from two disjoint source intervals, do we have to iterate over all indices?  
**Answer:** No. Compute **two prefix differences** and add them; time O(2)=O(1).

**Q13.** When state j contributes weight (a×i+b×j)×dp[j] to dp[i], which prefixes can be maintained?  
**Answer:** Prefix of **dp[j]** and prefix of **j×dp[j]**, since the weight splits into two linear components.

**Q14.** When the modulo-M count is 0, can we conclude the state is unreachable?  
**Answer:** No. The true count may be a positive multiple of M; track reachability separately if required.

## 21. Takeaways

**Prefix sums for grouping range transitions** is a technique that views a DP recurrence at the **predecessor set** level:

- If **dp[i] is the sum of a range of previous states**, maintain **P[t]=sum(dp[0..t))** and compute **dp[i]=P[right+1]−P[left]** in O(1).
- If **dp[i] adds to a target range**, use a **difference array**: add at the range start, subtract right after the range end, and scan once to receive accumulated contributions.
- If sources have the form **s,s−w,s−2w,...**, **group by residue class modulo w**; bounded knapsack can use a sliding window instead of looping over quantity k.
- When counting modulo a number, **normalize subtraction** and do not equate a modulo-0 count with an impossible state.
- **Prove the exact source set and valid dependency order** before optimizing: never include invalid transitions, self-dependencies, or double counting.
- Optimization reduces only the cost of **computing the same recurrence**, and must never silently change the meaning of dp or how solutions are counted.

When encountering a DP that is too slow because **each state repeats additions over an index region**, try **changing variables so predecessors form an interval**, and ask: "Can this entire segment be fetched using **two prefix sums**?" This is often the step that turns an O(n²) solution into a simple, provable **O(n)** one.
