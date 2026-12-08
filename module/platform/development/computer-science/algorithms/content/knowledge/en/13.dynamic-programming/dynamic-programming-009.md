# Traceback to Reconstruct a Solution in Dynamic Programming

## 1. Computing the Optimal Value Differs from Reconstructing a Solution

**Dynamic programming (DP)** is often introduced as a table recording the best value, such as maximum knapsack value, longest common subsequence length, or minimum edit steps. However, real tasks often ask for more than a single number:

- For 0/1 knapsack: **which items** are taken?
- For LCS (longest common subsequence): what is the **actual common subsequence**, rather than only its length?
- For minimum-cost path: **which coordinates or vertices** are visited?
- For strings and edit distance: **which sequence of insert/delete/replace operations** transforms string A into B?
- For scheduling: **which jobs** yield the maximum profit?

For instance, knowing the knapsack optimal value is `12` does not tell us which items were selected. To return **a witness** proving that value is achievable, we must perform **traceback** from a target state, following the decisions that produced the optimal value back to a base state.

Here **DP traceback** differs from exhaustive backtracking search: once DP finishes, traceback usually **follows a single determined optimal path**, without re-exploring all combinations.

### Three Parts of a Complete DP Solution

1. **State definition:** what does `dp[state]` represent, and on which data?
2. **State transitions:** from which smaller states and choices is `dp[state]` obtained?
3. **Reconstruction:** starting from the target state, pick a transition achieving `dp[state]`, record the decision, and move to the predecessor state; repeat until a base case.

To reconstruct accurately, you must keep **values**, **transitions**, **table-filling direction**, and **tie-breaking conventions** consistent. Many programs compute `dp` accurately yet fail traceback because they discarded needed information or reused a space-optimized table.

## 2. Two Strategies for Recording Decisions

There are two main ways to reconstruct a solution after computing the DP table.

### Approach A — Store Parent Pointers or Choice Decisions

Whenever picking a best branch for `dp[s]`, record how to step backward:

- `prev[s]`: the state preceding `s`.
- `choice[s]`: the action taken (take/skip item, move up/left/diagonal).
- Some problems only need 1–2 direction bits per cell instead of full parent indices, when transition shapes are fixed.

After completing the table, start at `s_target`; read `choice`/`prev`, record the action, and update `s ← prev[s]` until reaching a base case.

**Pros:** traceback is simple, typically `O(decisions in one solution)`, without re-evaluating branches. **Cons:** uses extra memory for `parent`/`choice`, and requires guaranteeing that this metadata matches the exact **DP version** used to compute the state.

### Approach B — Infer Backward from Stored DP Values

If **all needed DP values remain intact**, we can compare `dp[s]` against candidate predecessor values. For example, in 0/1 knapsack at row `i` and capacity `c`:

- If `dp[i][c] == dp[i-1][c]`, there is an optimal solution that **skips** item `i-1`, so we can move to `(i-1,c)`.
- If skipping does not reach `dp[i][c]`, we must take item `i-1` (with valid weight) and move to `(i-1,c-w[i-1])`.

When multiple branches tie for the same value, pick a consistent tie-breaking policy. Comparing values **suffices to construct one optimal solution**, though it generally **does not uniquely determine the solution**.

**Pros:** avoids a separate parent array when the DP table is already kept. **Cons:** requires prior DP rows/columns to remain intact, must match the recurrence exactly, and cannot read overwritten values. With floating-point rounding, exact equality checks during traceback can also be fragile; storing decisions during computation is often cleaner.

## 3. Standard Traceback Workflow

Before writing code, answer:

- Which state is the target state? `dp[n][W]`, `dp[0][0]`, the best state in an entire row, or the min across several final states?
- Is there one or multiple valid base states? When do we stop?
- How does each transition change indices/state?
- Which **item, character, or edge** corresponds to a choice?
- Should output be ordered forward or backward?
- When branches tie for optimality, which branch is chosen for reproducible results?

Pseudocode skeleton:

~~~text
reconstruct(target):
    current = target
    reversedActions = []

    while not isBaseCase(current):
        action, previous = chooseOptimalTransition(current, dp, choice)
        if action contributesToAnswer:
            reversedActions.append(action)
        current = previous

    reverse(reversedActions) if transitions were followed backwards
    return reversedActions
~~~

This is **pseudocode**, not runnable Java. In practice, some transitions like "skip item" contribute nothing to the output list, whereas "take item" appends an index. In LCS, steps that skip a character advance an index without appending to the string.

### Three Traceback Invariants

1. **Remaining value stays achievable:** the current state and chosen decision remain on an optimal transition path.
2. **Each step moves toward a base case:** index `i` decreases, or `i`/`j` increase in a suffix table, or some well-ordered measure strictly decreases so traceback cannot loop infinitely.
3. **Output consists of real transition decisions:** never emit items/characters outside the solved domain, and never use an option twice if the model permits only single use.

If any of these three invariants fails, the reconstructed solution can be infeasible even if the final `dp` value was exact.

## 4. Example 1 — 0/1 Knapsack: State, Transition, and Traceback

Problem: given `n` items, where item `i` has weight `w[i] > 0` and value `v[i] ≥ 0`, and integer capacity `W ≥ 0`. Each item can be taken **at most once** without fractional splitting. Maximize total value without exceeding `W`.

State definition:

~~~text
dp[i][c] = maximum value using only the first i items
           with capacity at most c

0 <= i <= n
0 <= c <= W
~~~

Base case: `dp[0][c]=0` for all `c` (with zero items, maximum value is 0).

For item `i` (1-indexed in the formula, array index `i-1`):

~~~text
notTake = dp[i-1][c]

if w[i-1] <= c:
    take = dp[i-1][c-w[i-1]] + v[i-1]
    dp[i][c] = max(notTake, take)
else:
    dp[i][c] = notTake
~~~

Notice the `take` branch reads from **row `i-1`**, not row `i`, so the current item cannot be used multiple times.

### Concrete Example Table

Pick four items in their original order:

| 0-Based Index | Weight | Value |
| --- | ---: | ---: |
| 0 | 2 | 3 |
| 1 | 3 | 4 |
| 2 | 4 | 5 |
| 3 | 5 | 8 |

For `W=8`, the `dp` table across `c=0..8` is:

~~~text
capacity c:    0  1  2  3  4  5  6  7  8
i = 0:         0  0  0  0  0  0  0  0  0
i = 1 (w2):    0  0  3  3  3  3  3  3  3
i = 2 (w3):    0  0  3  4  4  7  7  7  7
i = 3 (w4):    0  0  3  4  5  7  8  9  9
i = 4 (w5):    0  0  3  4  5  8  8 11 12
~~~

Target value is `dp[4][8]=12`. To find the items:

1. Start at `(i=4,c=8)`. Taking item `3` yields `dp[3][3]+8=4+8=12`, beating skipping `dp[3][8]=9`. Pick index `3`, move to `(3,3)`.
2. At `(3,3)`, item `2` weighs `4 > 3`, cannot fit. Move to `(2,3)`.
3. At `(2,3)`, take item `1`: `dp[1][0]+4=4 > dp[1][3]=3`. Pick index `1`, move to `(1,0)`.
4. At `(1,0)`, item `0` weighs `2 > 0`, skip and move to `(0,0)`.
5. Stop at `i=0`. Because traceback ran backward, collected indices are `[3,1]`. Reverse to get **`[1,3]`**.

Check: weight `3+5=8 ≤ W` and value `4+8=12`, matching `dp[4][8]`. Note that `dp[4][8]` itself **does not** contain the selection list; the sequence of transitions reveals the two chosen items.

## 5. Storing Decisions `take[i][c]` and Handling Ties

An easy-to-verify implementation uses two tables:

- `dp[i][c]`: best value.
- `take[i][c]`: `true` if at state `(i,c)` the algorithm chose to take **item `i-1`** to achieve the best value.

When evaluating a state:

~~~text
best = dp[i-1][c]
take[i][c] = false

if w[i-1] <= c:
    candidate = dp[i-1][c-w[i-1]] + v[i-1]
    if candidate > best:
        best = candidate
        take[i][c] = true

dp[i][c] = best
~~~

Using **`>`** rather than **`≥`** means when two choices tie in value, we **prefer skipping the current item**. This tie-breaking rule:

- Does not reduce the optimal value, since both branches tie.
- Makes output deterministic/reproducible for the same data and item order.
- **Does not guarantee** fewest items, smallest total weight, or lexicographically smallest index list. If a secondary criterion is required, incorporate it into result comparison and prove correctness.

Tracing back via `take`:

~~~text
i = n
c = W
chosen = []

while i > 0:
    if take[i][c]:
        chosen.append(i-1)
        c -= w[i-1]
    i -= 1

reverse(chosen)
~~~

A common bug is updating **`c` only when `take=true`** while leaving `c` unchanged when `take=false`. `i--` always happens because each DP row represents having examined one more item. Failing to subtract weight when taking item `i-1` can produce selections exceeding capacity.

### Must We Store Both `dp` and `take`?

Not strictly. If full `dp` is retained, traceback can compare `dp[i][c]` with `dp[i-1][c]`. If equal, skip item `i-1`; if unequal and item `i-1` fits and yields `dp[i][c]`, take it. Still, a `take` table is explicit and less prone to tie-breaking mistakes during reconstruction.

**Memory:** `dp` uses `O(nW)` and `take` also uses `O(nW)` states. Java's `boolean[][]` is not bit-packed; if memory is tight, decisions can be packed into bitsets or recomputed, though complexity and reconstruction feasibility must be analyzed.

## 6. Why Compressing DP to 1D Can Destroy Traceback

0/1 knapsack asking only for the **optimal value** can use a single array `dp[c]`:

~~~text
dp[0..W] = 0

for each item i:
    for c from W down to w[i]:
        dp[c] = max(dp[c], dp[c-w[i]] + v[i])
~~~

**Descending `c`** is mandatory for 0/1: while processing item `i`, `dp[c-w[i]]` must belong to items **before `i`**. Scanning upward risks reusing values updated in the same pass, picking one item multiple times.

After compression, the final `dp[c]` no longer holds **the historical rows `dp[i][c]`**. Consequently, you cannot simply compare `dp[i][c]` with `dp[i-1][c]` for traceback: rows `i-1` have been overwritten.

**Common mistake:** while updating `dp[c]`, storing `parent[c] = i` and jumping to `c-w[i]` in one final traceback pass. `parent[c-w[i]]` may subsequently be **overwritten by a later item**, no longer reflecting the decision chain that created `dp[c]`. The reconstructed list can even reuse an item twice or yield a value mismatching `dp[W]`.

Valid alternatives:

1. **Keep the 2D `dp` table** and trace back from `(n,W)`. Easiest to verify.
2. **Keep a 2D `take` decision table** while computing 1D `dp`, ensuring `take[i][c]` records the exact transition at **pass `i`**. Tracing downward in `i` remains valid.
3. **Checkpoint or recompute selected rows** during traceback, trading extra time for lower peak space.
4. **Maintain immutable/versioned parent nodes** on updates; avoid pointers to mutated state. Manage node allocations and complexity carefully.
5. If a problem has a dedicated space-efficient reconstruction algorithm, use that rather than guessing parents from the final 1D array.

Space takeaway: **`O(W)` space to compute the optimal value does not automatically mean `O(W)` space to recover the item list**. Output requirements can dictate the best DP strategy.

## 7. Example 2 — LCS: Reconstructing a Common Subsequence, Not Just Its Length

Given two strings `A` and `B`. A **subsequence** preserves relative character order without requiring contiguity. An LCS is a common subsequence of maximum length.

Example:

~~~text
A = "ABCDE"
B = "ACE"

LCS length = 3
One LCS    = "ACE"
~~~

Define `dp[i][j]` as the **LCS length of suffixes `A[i..)` and `B[j..)`**, for `0≤i≤|A|`, `0≤j≤|B|`.

~~~text
if i == len(A) or j == len(B):
    dp[i][j] = 0
else if A[i] == B[j]:
    dp[i][j] = 1 + dp[i+1][j+1]
else:
    dp[i][j] = max(dp[i+1][j], dp[i][j+1])
~~~

Fill the table from **the end of the strings toward the beginning** so states below and to the right are already ready. Optimal length sits at `dp[0][0]`.

### Tracing Back LCS from the Target State

Start at `i=0,j=0`; while `i<|A|` and `j<|B|`:

- If `A[i]==B[j]`, append that character to the result and increment **both `i` and `j`**.
- If they differ, compare `dp[i+1][j]` with `dp[i][j+1]`:
  - If `dp[i+1][j] ≥ dp[i][j+1]`, skip `A[i]`, increment `i`.
  - Otherwise, skip `B[j]`, increment `j`.
- Stop when either string ends.

In this suffix DP, whenever the current characters match, there is always an optimal LCS starting with that character; taking the diagonal is valid. When they differ, at least one branch skipping the leading character of one string achieves the optimal value. When both tie, either branch may be taken per the tie-breaking rule.

LCS answers are not necessarily unique. With `A="ab"`, `B="ba"`, the length-1 LCSs are `"a"` and `"b"`. The rule **prefer incrementing `i` on a tie** in the Java example below produces **`"b"`**. Same optimal length does not imply every traceback strategy outputs the same string.

### Table-Filling Direction Dictates Traceback Direction

An alternative formulation defines `dp[i][j]` over **prefixes** `A[0..i)` and `B[0..j)`. There you fill front-to-back and trace backward from `(len(A),len(B))` **decrementing indices**. Both conventions are valid, but you cannot use a prefix formula and trace as if it were a suffix table, or vice versa.

**Complexity:** an `(n+1)×(m+1)` LCS table builds in `O(nm)` time and `O(nm)` space; tracing one solution takes `O(n+m)` time and `O(L)` output space where `L` is the LCS length. If only the **length** is needed, space shrinks to `O(min(n,m))`; reconstructing the string directly requires retaining info or using a specialized algorithm such as Hirschberg's.

### On Unicode and Java

In the Java code, `String.length()` and `charAt()` work on **UTF-16 code units**, not necessarily Unicode code points or user-perceived grapheme clusters. Tests use ASCII for an unambiguous contract. If LCS over true code points is required, convert inputs to code-point arrays and run DP on those; if linguistic equivalence is required, specify Unicode normalization and comparison rules.

## 8. Java 17 — Complete Program Reconstructing Two Solutions

The example provides two standalone solvers: 0/1 knapsack returning **value, weight, and chosen item indices**; LCS returning **one longest common subsequence**. Neither mutates input data. Sample inputs are small enough for 2D tables.

Save the entire file as **`DpTracebackDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class DpTracebackDemo {

    record Item(int weight, int value) {
        Item {
            if (weight <= 0 || value < 0) {
                throw new IllegalArgumentException(
                        "weight must be positive and value nonnegative");
            }
        }
    }

    record KnapsackAnswer(long value, int usedWeight,
                          List<Integer> indices) {}

    // Returns optimal value AND 0-based indices of chosen items.
    static KnapsackAnswer knapsack(Item[] items, int capacity) {
        Objects.requireNonNull(items, "items");
        if (capacity < 0) {
            throw new IllegalArgumentException("capacity must be >= 0");
        }
        for (Item item : items) {
            Objects.requireNonNull(item, "item");
        }

        int n = items.length;
        long[][] dp = new long[n + 1][capacity + 1];
        boolean[][] take = new boolean[n + 1][capacity + 1];

        for (int i = 1; i <= n; i++) {
            Item item = items[i - 1];
            for (int c = 0; c <= capacity; c++) {
                long best = dp[i - 1][c];
                if (item.weight() <= c) {
                    long candidate = dp[i - 1][c - item.weight()]
                            + item.value();

                    // On tie, prefer NOT taking the item.
                    if (candidate > best) {
                        best = candidate;
                        take[i][c] = true;
                    }
                }
                dp[i][c] = best;
            }
        }

        List<Integer> chosenReversed = new ArrayList<>();
        int remaining = capacity;

        for (int i = n; i >= 1; i--) {
            if (take[i][remaining]) {
                chosenReversed.add(i - 1);
                remaining -= items[i - 1].weight();
            }
        }
        Collections.reverse(chosenReversed);

        return new KnapsackAnswer(
                dp[n][capacity],
                capacity - remaining,
                List.copyOf(chosenReversed));
    }

    // LCS comparing strings by UTF-16 code units (char).
    static String lcs(String a, String b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");

        int n = a.length(), m = b.length();
        int[][] dp = new int[n + 1][m + 1];

        // dp[i][j] is the LCS length of suffixes a[i..], b[j..].
        for (int i = n - 1; i >= 0; i--) {
            for (int j = m - 1; j >= 0; j--) {
                if (a.charAt(i) == b.charAt(j)) {
                    dp[i][j] = dp[i + 1][j + 1] + 1;
                } else {
                    dp[i][j] = Math.max(dp[i + 1][j], dp[i][j + 1]);
                }
            }
        }

        StringBuilder answer = new StringBuilder();
        int i = 0, j = 0;

        while (i < n && j < m) {
            if (a.charAt(i) == b.charAt(j)) {
                answer.append(a.charAt(i));
                i++;
                j++;
            } else if (dp[i + 1][j] >= dp[i][j + 1]) {
                i++; // Tie-breaker: prefer skipping character of a.
            } else {
                j++;
            }
        }
        return answer.toString();
    }

    public static void main(String[] args) {
        Item[] items = {
                new Item(2, 3),
                new Item(3, 4),
                new Item(4, 5),
                new Item(5, 8)
        };
        KnapsackAnswer ans = knapsack(items, 8);

        System.out.println("knapsack value = " + ans.value());
        System.out.println("knapsack weight = " + ans.usedWeight());
        System.out.println("knapsack indices = " + ans.indices());
        System.out.println("empty capacity = " +
                knapsack(items, 0).indices());

        System.out.println("LCS(ABCDE,ACE) = " + lcs("ABCDE", "ACE"));
        System.out.println("LCS(ab,ba) = " + lcs("ab", "ba"));
        System.out.println("empty LCS = '" + lcs("", "ABC") + "'");

        try {
            knapsack(items, -1);
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid capacity: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with JDK 17 or newer in the directory containing the file:

~~~bash
javac DpTracebackDemo.java
java DpTracebackDemo
~~~

**Exact stdout:**

~~~text
knapsack value = 12
knapsack weight = 8
knapsack indices = [1, 3]
empty capacity = []
LCS(ABCDE,ACE) = ACE
LCS(ab,ba) = b
empty LCS = ''
invalid capacity: capacity must be >= 0
~~~

### Step-by-Step Output Verification

- `knapsack` uses four items `(w,v)=(2,3),(3,4),(4,5),(5,8)` and `W=8`. Choosing indices `1` and `3` gives total weight `3+5=8` and total value `4+8=12`. `dp[4][8]` is also `12`, so the reconstructed plan is both feasible and optimal.
- With `W=0` and all weights positive, no item fits, so the chosen list is empty.
- `LCS("ABCDE","ACE")` is `"ACE"`. For `A="ab"`, `B="ba"` where both branches tie in length, the rule incrementing `i` returns `"b"`; `"a"` is equally longest but not selected under this rule.
- LCS with an empty string returns `""`. Negative capacity is rejected before allocating tables.

### Why Is This Code Easy to Trace Correctly?

- `knapsack` indexes the table by both **row `i` and capacity column `c`**, so `take[i][c]` binds to the exact state just computed. In traceback, `i` always decreases; `remaining` decreases only when `take=true`.
- Values use `long` to avoid overflow when summing `int` item values; for any valid `Item[]`, the sum of nonnegative `int` values fits in `long` given Java's finite array sizes.
- Returned indices are **0-based**, matching the input `items` order; `Collections.reverse` puts them in ascending order.
- `lcs` builds a **suffix** table from `n-1,m-1` down to `0`, then walks **forward** in `i,j`. Because every loop iteration advances `i` or `j`, it finishes in at most `n+m` steps.
- The code does not claim to produce the **lexicographically smallest** LCS, nor handle complex Unicode grapheme rules: those require an explicit contract and additional logic.

### Cost

| Function | DP Construction | Traceback | Auxiliary Space |
| --- | --- | --- | --- |
| `knapsack` with `n` items, integer `W` | `O(nW)` | `O(n)` | `O(nW)` for `dp` and `take`, plus `O(chosen items)` |
| `lcs` with strings of length `n,m` | `O(nm)` | `O(n+m)` | `O(nm)` for table, plus `O(L)` output |

Java multidimensional arrays also incur per-row object overhead. If `n` or `W` is large enough that an `O(nW)` table cannot fit, the program may run out of memory; another algorithmic approach is required rather than scaling `W` arbitrarily. `O(nW)` for integer-capacity knapsack is **pseudo-polynomial**, not polynomial in the bit length of `W`.

## 9. Traceback in Other DP Patterns

### Optimal Path in a Grid

Suppose movement on a matrix is restricted to right or down, minimizing path cost from `(0,0)` to `(R-1,C-1)`. With cell cost `cell[r][c]`:

~~~text
dp[r][c] = cell[r][c] +
    min(dp[r-1][c], dp[r][c-1])    (boundary row/col handled separately)
~~~

Each cell can store `parent = UP` or `LEFT`, indicating which predecessor gave the minimum. Tracing back from `(R-1,C-1)`, follow `parent` to `(0,0)`, record coordinates, and reverse the list. Each step decrements `r` or `c`, taking at most `O(R+C)` steps. If only one path is needed and full `dp` is kept, you can also compare the two predecessors directly.

**Correctness condition:** this assumes right/down moves only with no cycles. Allowing arbitrary four-directional weighted moves changes the state/algorithm requirements (e.g., graph shortest-path algorithms), so the grid table formula cannot be applied unchanged.

### Edit Distance and Operation Sequences

In Levenshtein edit distance, each state typically has choices:

- Keep matching characters or substitute from the diagonal cell.
- Delete a character from the cell above/beside depending on index orientation.
- Insert a character from the other adjacent cell.

The `dp` table stores **optimal cost**, while a `parent` table or comparison against predecessors recovers **one edit sequence**. When multiple paths tie in cost, operation priority dictates the output sequence. To guarantee a meaningful sequence, each step must advance the **string indices** properly and distinguish zero-cost matches from unit-cost substitutions.

### LIS — Longest Increasing Subsequence

For LIS, an `O(n²)` design uses `len[i]` = length of the LIS ending at index `i`, and `parent[i]` = index immediately preceding `i` in that chosen solution. After finding the ending position with largest `len`, follow `parent[i]` to `-1` and reverse to obtain the elements in order.

In the `O(n log n)` LIS algorithm using a `tail` array, **the `tail` array values themselves are not an actual LIS**. To reconstruct, you must store the ending element index for each length and a predecessor link for each index when updated. Thus a structure sufficient for length is not automatically sufficient for reconstruction.

### Counting Ways vs. Finding One Way

**Counting ways** and **optimizing + reconstructing one way** have different goals. If `dp[s]` holds only **a count of ways**, that number does not point to a concrete path. To build one valid way, find a branch with `count > 0` and step along matching conditions; to list **all ways**, you must branch across all positive transitions, incurring output cost proportional to the number of solutions, which can be exponential.

Likewise, outputting **all** optimal LCSs requires exploring tied branches, deduplicating if required, and accepting potentially large output size.

## 10. Proving Traceback Correctness

Proving a DP program with traceback splits naturally into two propositions.

**Proposition 1 — DP values are accurate.** By induction along evaluation order: base cases are right, every transition considers all valid choices, and the best value comes from `min`/`max`. In 0/1 knapsack, every optimal solution on `i` items either excludes the last item or includes it, with no third option; hence the transition is exhaustive.

**Proposition 2 — Traceback produces a feasible solution matching the optimal value.** At current state `s`, prove for every step chosen:

1. The selected transition is genuinely a valid branch from a smaller state.
2. The cost/value of the current choice plus the predecessor's DP value equals `dp[s]` (matching `min`/`max`).
3. A measure progresses monotonically toward a base case (e.g., `i` decreases from `n` to `0`).
4. Recorded decisions violate no constraints; in 0/1 knapsack, decreasing `i` prevents taking any item twice.
5. Upon reaching a base case, the combined choices form a valid global solution whose value equals `dp[target]`.

**Knapsack traceback invariant:** at state `(i,c)`, the items already chosen from indices `≥i` have total weight `W-c`, and their total value plus `dp[i][c]` equals `dp[n][W]`. When `take=true`, updating `c←c-w[i-1]` and adding `v[i-1]` preserves the invariant by the DP formula. When `take=false`, `dp[i][c]=dp[i-1][c]` preserves the invariant. At `i=0`, `dp[0][c]=0`, so the chosen items' total value equals `dp[n][W]`.

**LCS traceback invariant:** at `(i,j)`, the already-written string is a prefix of **some** optimal LCS of the original strings consistent with choices made so far, and the remaining length to construct equals `dp[i][j]`. When characters match, appending one character and stepping diagonally maintains this; on mismatch, stepping to a branch retaining `dp[i][j]` maintains it. At the boundary, `dp=0` and the constructed string has length `dp[0][0]`.

You cannot conclude traceback is correct merely because "total weight does not exceed `W`." A feasible solution is not necessarily optimal; its value must also match `dp[target]`.

## 11. Time–Space Trade-Offs When Solutions Are Needed

| Approach | Data Stored | Advantage | Trade-Off |
| --- | --- | --- | --- |
| Keep full 2D `dp` | Value per state | Traceback via cell comparison; easy to prove | `O(states)` memory |
| Full DP + `choice` table | Values and chosen branches | Explicit traceback; fixed tie-breaking | Extra memory for `choice` |
| 1D compressed DP | Values of one slice only | Saves memory when only scalar answer needed | No history for direct traceback |
| Compressed DP + layered `choice` | Current values plus per-pass decisions | Reconstructs without keeping all values | `choice` can still take `O(states)` |
| Recomputation / checkpoints | Partial states, recomputing segments on demand | Lowers peak memory | Higher runtime / code complexity |
| Specialized traceback algorithm | Problem-specific auxiliary structure | Can reduce memory dramatically | Requires dedicated proof, not general |

For example, **Hirschberg's algorithm** for LCS runs 1D-space DP passes from both ends around a midpoint to locate where an optimal LCS splits, then recurses to reconstruct. It achieves `O(nm)` time and `O(min(n,m))` working space (beyond output) when properly designed. This proves traceback does not always require keeping an entire 2D table, at the cost of higher algorithmic complexity.

**Traceback requirements can shape state design from the start.** If asked for the optimal solution with the fewest items among co-optimal plans, you must track/compare item counts; if asked for the lexicographically smallest solution, tie-breaking must examine solution structure rather than DP values alone.

## 12. Data Constraints, Common Mistakes, and Fixes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Keeping only final 1D `dp` with no history | Cannot trace back using prior rows/cols | Choose reconstruction strategy before compressing |
| Tracing from the wrong target state | Reconstructs solution to a different subproblem | Identify exact `dp[target]` or final `argmax` |
| Reading current row `i` in 0/1 knapsack | Can reuse the same item | `take` branch must read row `i-1` |
| Forgetting to decrease `c` on `take` | Solution can exceed capacity | Subtract taken weight from `remaining` |
| Mixing prefix and suffix LCS tables | Walks in wrong direction and builds wrong string | Align definition, fill order, and traceback |
| Inconsistent tie-breaking in traceback | Non-reproducible results, brittle tests | Set a clear tie policy and apply it everywhere |
| Treating DP value as the selection list | Output is just a scalar | Store `parent`/`choice` or infer transitions |
| Overwritten parent pointers in 1D compression | Generates invalid plans or duplicates items | Version parents per layer or keep 2D table |
| Not reversing backward-traced results | Items/chars/vertices appear backwards | Reverse when tracing target-to-origin |
| Neglecting empty cases | Out-of-bounds or infinite traceback | Explicit base cases and stopping checks |
| Exact float equality comparisons | Broken by floating-point rounding | Store explicit choices or use tolerance |
| Failing to verify reconstructed output | Correct `dp`, wrong item list slips through | Recompute weight/value/length from witness |
| Ignoring memory cost | Out-of-memory for `O(nW)`, `O(nm)` | Estimate state counts and choose storage |
| Confusing `char` with code point | Wrong Unicode LCS outside BMP | Convert to code points if spec requires |

**Note on determinism:** when multiple co-optimal solutions exist, tests demanding one exact item list are overly strict unless the problem specifies a tie-breaker. Tests should usually verify **feasibility** and **matching the optimal value**, checking exact witness equality only once a tie policy is published.

## 13. Property-Based Testing and Boundary Cases

### Testing 0/1 Knapsack with Traceback

- No index outside `[0,n)`, no duplicate indices.
- Sum of weights of reconstructed items equals `usedWeight` and `≤ W`.
- Sum of values of items at `indices` equals `dp[n][W]`.
- For small `n`, compare optimal value against enumerating all `2^n` subsets; item lists may differ if multiple optima tie.
- With `W=0` and positive weights, `indices` is empty and value is `0`.
- With `n=0`, result is `0` with no indices.
- Multiple items with equal values or tied plans: the "skip on tie" policy yields deterministic output.
- Input arrays remain untouched; negative capacity is rejected.

### Testing LCS

- Output string must be a **subsequence of both `A` and `B`**.
- Output length must equal `dp[0][0]`.
- If either string is empty, output is empty.
- If both strings are identical, that string itself is the LCS.
- With `A="ab"`, `B="ba"`, either `"a"` or `"b"` is optimal; the sample picks `"b"` per its tie policy.
- Over a small alphabet, randomize short pairs and verify against brute force.
- For Unicode, define whether "character" means UTF-16 `char`, code point, or grapheme before asserting expectations.

### Sample Test Cases

| Case | Expected Result |
| --- | --- |
| Knapsack `w=[2,3,4,5]`, `v=[3,4,5,8]`, `W=8` | Value `12`; indices `[1,3]`; weight `8` |
| Knapsack same items, `W=0` | Value `0`; indices `[]` |
| Knapsack single item weight `5`, `W=3` | No item taken; value `0` |
| Knapsack single item weight `5`, `W=5` | Take index `0` |
| Knapsack two items tying for optimum | Valid witness and exact `dp` value; tie policy determines indices |
| `LCS("ABCDE","ACE")` | `"ACE"` |
| `LCS("ab","ba")` | `"b"` under sample's tie policy |
| `LCS("","ABC")` | `""` |
| `LCS("HELLO","HELLO")` | `"HELLO"` |
| Negative capacity | `IllegalArgumentException` |
| Null string or null `Item[]` | `NullPointerException` from `Objects.requireNonNull` |

### Self-Practice Exercises

1. For knapsack `n=4` and `W=8` in the table, compute all `dp` rows by hand. Trace back from `(4,8)`, listing each state, take/skip decision, and final check.
2. Change the knapsack tie policy to "prefer taking when `candidate==best`." Compare chosen indices on an example with tied optima; prove the value stays optimal.
3. Rewrite `knapsack` **without `take[][]`**, using only `dp[][]` and inferring backward by comparing `dp[i][c]` with `dp[i-1][c]`. Test especially zero-value items and multiple optima.
4. Convert `knapsack` to 1D DP. Explain why a final `parent[c]` array can no longer represent the same decision chain; propose a checkpoint or layered `choice` design.
5. Given `A="ABCBDAB"`, `B="BDCABA"`. Compute LCS length and reconstruct **one** LCS, stating which side was skipped on ties and whether the result is unique.
6. For a `3×3` grid with cell costs, build a min-cost path table moving down/right only; store `UP`/`LEFT` directions and reconstruct coordinates from start to destination.
7. For LIS, extend a length-only `len[i]` solver to return indices using `parent[i]`. Why is the `tail` value array in the `O(n log n)` method not itself the LIS answer?
8. Design an automated test: from the reconstructed output, recompute value/weight/length and compare with `dp[target]`. Deliberately corrupt one index to verify your test catches it.
9. Research a memory-saving LCS reconstruction method such as Hirschberg's algorithm. Present time, space, and implementation-complexity trade-offs.

**Conclusion:** a DP table gives the **value** but does not automatically yield a **concrete solution**. To trace back, you need the target state, optimal transitions, a tie-breaking rule, and stopping conditions; you can store `parent`/`choice` metadata or infer backward from a full table. Memory compression must be designed alongside reconstruction requirements, because discarding DP history can discard the very data needed to rebuild the solution.
