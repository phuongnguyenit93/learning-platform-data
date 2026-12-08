# Failed-State Memoization and Usage Limits

## 1. From Pure Backtracking to Remembering Unsolvable Branches

In **backtracking**, we build a solution step by step, try choices, recurse into a branch, and return to try another branch. The search tree can be huge: with n independent take/skip elements, there can be up to 2^n leaves.

Sometimes **multiple different paths** reach the exact same subproblem. If a state has already been proven **unable to complete into a solution**, re-exploring that entire equivalent subtree is wasteful. We can store that state in a set known as:

- **Failed-state memoization:** remembering states proven to fail.
- **Dead-state cache:** set of states with no valid completions.
- **Negative caching:** storing "no" results for reuse; not necessarily storing "yes" results.

For example, **subset sum**: choose a subset of `a` summing to exact `target`, using each index at most once. Having considered `i` elements with `r` remaining sum needed, state `(i,r)` asks:

> Can a subset of `a[i],a[i+1],...,a[n-1]` sum to exact `r`?

If every branch from `(i,r)` has been explored without success, save `(i,r)` as failed. When another decision path hits `(i,r)` again, we can return false immediately without re-searching.

**The idea is not "if visiting a node twice, skip it".** We skip a branch only when **proven no valid solution exists from that state**, and when the state key captures every factor affecting subsequent choices.

Within **Backtracking**, this technique keeps DFS's trial/undo mechanics while using memory to avoid repeating provably futile subtrees. When states overlap heavily and have a compact representation, this combination approaches **memoized dynamic programming**; when states are not equivalent or solution reconstruction depends on path history, naive caching can produce wrong answers.

## 2. "Same State" Must Mean Same Remaining Problem

The fundamental condition for reusing a failed result is **suffix equivalence**:

> Two prefixes can share failure information if, from the current point onward, they have the **exact same set of next choices and exact same acceptance conditions** for the remainder.

We do not need two paths to look identical. We must prove that **every completion valid from one path is also valid from the other**, and vice versa, at least for the existence question being solved.

### Key `(index, remaining)` in Subset Sum

Suppose array `a` is **immutable throughout the search**, elements are used at most once, and we may choose only from indices `i..n-1`. Let:

~~~text
remaining = target - sum of already chosen elements

state = (index, remaining)

canFinish(index, remaining):
    does any subset of indices from index to n-1
    have sum equal to remaining?
~~~

What was chosen before `index` does not need to appear in the key, because it affects the future problem solely through **remaining**. All remaining elements are identical for a given `index`. For example, two paths picking different-position `2`s early on can both arrive at `(index=4,remaining=3)`. From here, whether `3` can be formed from the remainder does not depend on which earlier position supplied `2`.

This condition **does not automatically hold** if other rules apply, such as "cannot pick two positions of the same color", "elements in the same group must go together", or "cannot pick two adjacent vertices". In those cases, choice history directly alters future validity; key `(index,remaining)` lacks sufficient information.

### Checklist Before Selecting a Key

- Which **objects** remain eligible to be chosen? Index, bitmask, used set, or grid layout?
- Are there constraints depending on the **immediately preceding digit/char/vertex**, group, color, usage count, or path?
- Does the same key always have the **same answer** at every point during a single run?
- Does the source data mutate during or between cache uses?
- Do we want to know **existence of one solution**, **solution count**, **all solutions**, or **best solution**?

Only when the answers yield a fully informative state may subtrees be merged under one key. Pruning on an under-specified key can **drop existing solutions completely**.

## 3. Why Do States Repeat in a Backtracking Tree?

Consider `a=[2,2,2,2,2,2]`, `target=7`, all elements positive. Because every number is even, **no subset** sums to 7.

In a take/skip tree, different prefixes still share the same count of examined elements and same accumulated sum. For instance, after considering the first four elements:

~~~text
Path 1: take index 0, skip 1,2,3 -> sum=2
Path 2: skip 0, take index 1, skip 2,3 -> sum=2
Path 3: skip 0,1, take index 2, skip 3 -> sum=2

All three lead to:
    index = 4
    remaining = 7 - 2 = 5
~~~

At `(4,5)`, only two `2`s remain; there is no way to form 5. If DFS from Path 1 already checked both take/skip branches of the remaining two elements and returned false, the latter two paths need not repeat that search.

The take/skip tree can be viewed as **merging into a state DAG**:

~~~text
          (0,7)
          /   \
      take 2   skip 2
       /          \
     (1,5)       (1,7)
        ...        ...
          \        /
             (4,5)    <- multiple paths share state
               |
         proven FALSE
               |
             DEAD
~~~

This diagram is **conceptual**, not claiming direct edges at the same level from `(1,5)` and `(1,7)` both reach `(4,5)` in one step. The point is that **many decision sequences** collapse onto one `(i,r)` pair. If the key is sufficient, the subtree result there can be shared.

### Never Merge Two Paths When Emitting Solutions

Two prefixes can hold **different chosen index lists** even while sharing `(i,r)`. If only an existence boolean is needed, those two prefixes share the same Boolean future. If **enumerating index sets**, they can produce two distinct solutions even when sharing the exact same suffix decisions. Then "already saw `(i,r)`, skip entirely the second time" is unsafe.

Remembering **proven failure** differs from marking a state **visited**; Section 8 examines this difference closely.

## 4. DFS Workflow with a Failed-State Set

Maintain a `failed` set holding **only states proven to have no successful suffix**. Never insert a state into `failed` upon first entering the node.

Algorithm template for `a[i]>0` and `target≥0`:

~~~text
dfs(i, remaining):
    if remaining == 0:
        return true     // Found a subset reaching target.

    if i == n:
        return false    // Out of elements without reaching target.

    state = (i, remaining)
    if state in failed:
        return false    // Already proven this branch unsolvable.

    if a[i] <= remaining:
        choose i
        if dfs(i+1, remaining-a[i]):
            undo or copy answer as required
            return true
        undo i

    if dfs(i+1, remaining):
        return true

    failed.add(state)  // ONLY after both branches failed.
    return false
~~~

**Order of checks matters:**

1. `remaining==0` succeeds for **finding one solution** with positive values; record/snapshot `path` if needed.
2. `i==n` while `remaining>0` fails.
3. Check `failed` only after goal/base conditions are clear.
4. Try taking and skipping; if either branch succeeds, return true **without** marking state failed.
5. Add `state` to `failed` only after every tried choice returns false.

With `a[i]>0`, the take branch when `a[i]>remaining` can be skipped: adding only positive numbers means excess sum cannot be reduced by remaining items. However, the **skip branch** must still be explored unless proven futile.

### Undo Must Not Leak `path`

When sharing `ArrayList<Integer> path` across calls, the take branch should look like:

~~~text
path.add(i)
found = dfs(i+1, remaining-a[i])
path.remove(path.size()-1)

if found:
    return true
~~~

Upon finding a solution, snapshot `path` into an immutable list **before** returning true. Writing it this way keeps the parent's `path` clean even upon success. Returning true straight before `remove` might still return a valid answer in one narrow case, yet leaves un-reverted mutations in the shared structure, easily causing bugs if the code grows.

**Never mark failure along a successful path:** from a solvable state, one earlier choice failing **does not** turn the state itself into a failed state. Insert into `failed` only after **all valid candidates** have been tried and all failed.

## 5. Hand-Traced Example: Memoization Avoids Re-Searching a Subtree

Consider `[2,2,2,2,2,2]` and `target=7`. Choosing **take-first, skip-second**:

- First visit at `(0,7)` tries taking 2, reaching `(1,5)`, continuing to deeper states.
- A state like `(4,5)` cannot complete with only two `2`s left; after exhausting branches, save in `failed`.
- When another prefix reaches `(4,5)`, the `failed` lookup hits and returns false immediately without expanding children under `(4,5)`.
- Every path eventually fails. Finding one solution returns false with no index list.

With `a=[3,3,5,5]`, `target=8`, in **take-first, skip-second** order:

1. Take index 0 (value 3), `remaining=5`.
2. Try taking index 1 (3), `remaining=2`; remaining `5`s are too big, branch fails.
3. Undo index 1, skip index 1, try taking index 2 (5), `remaining=0`.
4. Return solution `[0,2]`, sum `3+5=8`.

Once a solution is found, DFS stops early. `failed` may hold only a few failed states visited beforehand; **there is no need to prove all remaining states**. Thus cached state counts do not reflect total possible failing states across the whole space.

### Operation Counts for a Concrete Implementation

In the standalone Java code in Section 11, we count one `dfs` call upon entering the function, one `memoHit` when `(index,remaining)` is already in `failed`, and one `failedState` when actually adding a new key to the set.

| Input | Result | DFS calls | Memo hits | Failed states saved |
| --- | --- | ---: | ---: | ---: |
| `[3,3,5,5]`, target=8 | Solution `[0,2]` | 7 | 0 | 2 |
| Six `2`s, target=7 | No solution | 34 | 9 | 18 |
| `[]`, target=0 | Empty solution | 1 | 0 | 0 |

These counts depend on the **exact traversal order and counter placement in code**, not fixed mathematical properties of the problem. Switching from take-first to skip-first changes call and hit counts without changing correctness.

## 6. Safety Conditions for Recording a Failure

For `failed.add(state)` to be logically sound, three conditions must hold simultaneously.

**A. Key captures all information affecting the future.** If two branches share a key yet differ in remaining permitted elements, side conditions, forbidden prefixes, or remaining turns, failure of one branch cannot be generalized to the other.

**B. State was solved exhaustively.** False must mean "**every completion** fails", not "we tried one candidate and it failed". Stopping due to timeout, cancellation, exhausted quota, or an incomplete heuristic cannot serve as proof of unsolvability.

**C. The problem stays unchanged throughout cache lifetime.** Data `a`, `target`, validity constraints, and goal must match between cache write and lookup. If any change, clear/version the cache, or include those changes in the key.

Expressed functionally:

~~~text
feasible(state, problemVersion) in {true, false}

failed may record state if:
    feasible(state, problemVersion) = false
    and that result was proven over all valid branches.
~~~

Caching only `(i,r)` while calling again with a **different array `a`**, say `a=[2,4]` then `a=[3,3]`, gives different answers for the same `(0,6)`; a cross-run cache must bind to the array, target, and relevant parameters, or allocate a fresh cache per search.

### Why Is Using Only `index` Wrong?

With `a=[3,5]` and `target=5`:

- State `(index=1,remaining=5)` has a solution taking `a[1]=5`.
- State `(index=1,remaining=2)` has no solution from `a[1]=5`.

If the key were just `index=1`, caching failure at `remaining=2` would wrongly discard the state with `remaining=5`. Likewise, keying only by `remaining` while dropping `index` conflates states with different remaining elements.

**Principle:** omit a state component from the key only after proving it has no effect on selectable suffixes or goal conditions.

## 7. Critical Counterexample: Same Vertex, Different `visited` Sets

A subtle bug is caching `failed[vertex]` in **simple path** search (no repeated vertices) with history-dependent constraints. Current vertex name is usually **insufficient** to describe remaining usable vertices.

Consider the directed graph:

~~~text
S -> A
S -> B
A -> X
A -> T
B -> X
X -> A
~~~

Find a path from S to T **that must pass through X**, without repeating any vertex.

- First branch **S → A → X** fails: from X the only outgoing edge goes to A, which is already visited; cannot revisit A. Branch A→T before visiting X also fails the condition.
- Alternate path **S → B → X → A → T** is valid: upon reaching X here, A is **not yet** in `visited`, so it can proceed through A to T.

Both branches reached `vertex=X` after visiting X. Setting `failed[X]=true` after the first branch and skipping all future arrivals at X would **miss the valid solution** on the second branch.

**Fully informative state** must include at least current vertex, `visited` set, and remaining path conditions (here whether X has been visited). On small graphs, `visited` can be bitmask-encoded; on large graphs, `BitSet` or another structure can be used; the number of `(vertex,visited)` states in the worst case can **grow exponentially**.

The key point is not always storing the full path list in the key. One stores **the exact history slice affecting future choices**. For another path problem requiring only reachability on a static graph without path-sensitive rules, BFS/DFS with vertex-only `visited` is completely valid; never infer that this example invalidates all vertex-based `visited` sets.

## 8. Another Mistake: Counting/Enumerating by Skipping Every Seen State

Suppose `a=[1,1,1]`, `target=2`. There are three index subsets:

~~~text
[0,1]
[0,2]
[1,2]
~~~

Two prefix paths:

~~~text
Take index 0, skip index 1 -> state (index=2,remaining=1)
Skip index 0, take index 1 -> state (index=2,remaining=1)
~~~

both have one completion from the suffix: taking index 2. Yet the two final results **[0,2] and [1,2]** are distinct index sets.

Using a `visited` Set saying "`(2,1)` already seen, skip the second time" causes the program to emit only one of the two solutions; **enumeration or counting will undercount**.

### Failed-State Memoization Can Still Assist Enumeration

If a state genuinely has **0 completions** from all equivalent paths, pruning that subtree loses no solutions. Thus caching **only states proven to fail** remains safe pruning during enumeration, provided the key is fully informative and no branch was marked false due to early stopping.

What is **unsafe** is using a shared `seen` set to skip any previously visited state, including states with one or more completions, since different prefixes must combine to produce **distinct complete solutions**.

### To Count, Store the Number of Completions

Instead of storing only a boolean `failed`, define:

~~~text
ways(i, remaining) =
    number of index sets in suffix a[i..n)
    summing to exact remaining

ways(i,r) =
    ways(i+1,r) +
    (r>=a[i] ? ways(i+1,r-a[i]) : 0)
~~~

Every time a new prefix reaches `(i,r)`, **add** the suffix count into that prefix's result; never skip the second arrival as with `visited`. This is counting DP with **value-storing memoization**, not merely negative caching.

Zeros (`a[i]=0`) deserve special attention: for `a=[0,0,2]`, `target=2`, there are **4** valid index sets because each `0` can be independently taken or skipped. If a counting function returns 1 immediately when `remaining==0` before scanning all elements, it will **undercount** index sets containing extra zeros. For counting, the safe base case waits until all n elements are decided and returns 1 if `remaining==0`, else 0.

The Java example in Section 11 implements both **finding one solution via failed states** and **counting solutions via `BigInteger` memoization** so the two result models are never confused.

## 9. Other Limitations of Failed-State Memoization

### 9.1 Path-Dependent Constraints

Permutations forbidding adjacent equal values, simple paths, N-Queens with column/diagonal flags, Sudoku with filled digits, or scheduling with used resources typically require **more than depth** to describe the future.

In N-Queens, caching `failed[row]` is wrong: the same `row` with different occupied columns and diagonals leaves different valid columns on later rows. A valid key must include occupied columns/diagonals affecting the remainder, e.g., bitmasks when n is small.

When keys must carry full history, state count can approach tried node counts; hashing, allocation, and key comparison overhead can outweigh savings from avoiding recomputation.

### 9.2 Pruning by Best Known Solution Does Not Equal "Unsolvable"

In branch-and-bound optimization, a branch can be pruned because it **cannot beat the current best solution**. That differs from containing **no valid solution at all**.

Caching `failed` for a state merely because it couldn't beat `best` under current context, then reusing that flag in **find any solution** or **enumerate all**, yields wrong conclusions. Even within optimization, bounds depend on accumulated cost, `best`, side constraints, and tie-handling rules. Clearly specify what is cached: "no solution", "no solution meeting threshold", or "optimal suffix value".

In path optimization, arriving at the same vertex twice with **different accumulated costs** may require dominance comparison rather than blindly setting `failed[vertex]` on the first visit.

### 9.3 Mutating Data and Constraints

A state unsolvable before an update can become solvable after adding items, editing weights, relaxing constraints, or changing target. Caches do not automatically detect mutations.

Safe practices:

- Create a fresh cache for **each** call on immutable data.
- Include a data version ID in keys or cache namespace.
- Evict affected entries on updates if impact scope is proven.

A `Map` inside a singleton shared across multiple problems is **unsafe** unless keys include problem context.

### 9.4 Search Graphs with Cycles

When searching graphs with cycles, a state can be revisited while its **first call is still in progress**. Never mark it failed merely because it is "in progress". Confusing "currently exploring" with "proven false" can wrongly drop valid paths.

On cyclic graphs, pick a suitable algorithm: standard graph `visited` for plain reachability; DFS with `visiting`/`finished` states and cycle rules; DP on DAGs; or specialized graph algorithms. If paths can be infinite due to cycles with revisits allowed, define the counting problem clearly before memoizing.

### 9.5 Heuristics, Timeouts, and Unknown States

A branch cut short by timeout is not proof of failure. Prefer three-valued logic **TRUE, FALSE, UNKNOWN** when resource limits can interrupt search; store FALSE only when exhaustively checked and proven. If distinguishing "unvisited" and "exploring", never treat either as FALSE.

### 9.6 No Overlapping States

If every decision path produces a unique state, caching only adds lookup time and memory with zero memo hits. In a permutation tree where keys encode the exact chosen sequence, two paths never share a key; memoization achieves virtually nothing there.

The technique pays off only when **equivalent states recur frequently**, especially when their subtrees are costly enough that lookup costs less than recomputation.

## 10. Cache Key Design, Lifecycle, and Write Policy

### Using Records or Immutable Objects as Keys

In Java, `record` suits small states:

~~~java
record State(int index, int remaining) {}
~~~

Such a record generates field-based `equals`/`hashCode`; `HashSet<State>` looks up by value content rather than object identity. The premise is that state genuinely depends only on `index` and `remaining`.

**Avoid using mutable arrays directly as keys:** `int[]` uses identity `equals`/`hashCode` rather than element equality, and mutating a key after inserting into a `HashMap` breaks subsequent lookups (for content-hashed types). For large bitmasks, copy `BitSet` with an immutable policy or wrap in an immutable key class.

### When to Add a Failed State?

Only after:

1. Checking base cases are not met.
2. Examining all valid candidates or having a sufficiently strong pruning proof.
3. All completions returned false.
4. Constructing the key from state **before mutating for child choices**, not from flag arrays temporarily dirtied in child branches.

Base-case states guaranteed to fail need not be inserted if they do not recur enough to matter; that is a performance choice without affecting correctness. In the Java example, `index==n` returns false directly.

### Cache Limits and Eviction Policies

In a feasibility problem where the cache stores only false, evicting some cache entries **never breaks correctness**: revisiting an evicted state simply recomputes it. Thus bounding entry count or evicting to save RAM is safe, provided remaining entries match current data.

Conversely, **wrong** entries (from incomplete keys or stale data) are never fixed by enlarging the cache. Larger caches only increase the chance of reusing wrong conclusions.

Under tight memory, one can cache only states at certain depths, states with high branching, or frequently hit states; measure actual effectiveness on real workloads.

## 11. Java 17 — Finding One Solution and Counting Solutions with Two Memo Types

The program below demonstrates two APIs with clear contracts:

1. **`findOneSubset`** accepts only positive integers and `target≥0`, returning existence and **one index set** summing to target. It uses `HashSet<State>` storing **only failed states**.
2. **`countSubsets`** accepts **non-negative** integers (including 0), uses `HashMap<State,BigInteger>` storing **completion counts**, and returns the count of distinct index sets summing to exact target.

Allowing 0 in `countSubsets` intentionally highlights why **counting** base cases differ from **find-one** base cases. Both examine each element at most once and return original input array indices.

Save the full code to **FailedStateMemoDemo.java**:

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class FailedStateMemoDemo {

    record State(int index, int remaining) {}

    record SearchResult(boolean found, List<Integer> indices,
                        long calls, long memoHits, int failedStates) {}

    private static final class Search {
        final int[] a;
        final Set<State> failed = new HashSet<>();
        final List<Integer> path = new ArrayList<>();
        List<Integer> answer = List.of();
        long calls;
        long memoHits;

        Search(int[] input) {
            this.a = input.clone();
        }

        boolean dfs(int index, int remaining) {
            calls++;

            if (remaining == 0) {
                answer = List.copyOf(path);
                return true;
            }
            if (index == a.length) {
                return false;
            }

            State state = new State(index, remaining);
            if (failed.contains(state)) {
                memoHits++;
                return false;
            }

            // Take branch: only try if not exceeding remaining target.
            if (a[index] <= remaining) {
                path.add(index);
                boolean found = dfs(index + 1, remaining - a[index]);
                path.remove(path.size() - 1); // Undo even when found.

                if (found) {
                    return true;
                }
            }

            // Skip branch: leaves path unchanged.
            if (dfs(index + 1, remaining)) {
                return true;
            }

            // All branches returned FALSE: only now is this a DEAD state.
            failed.add(state);
            return false;
        }
    }

    // Find ONE solution; all values must be positive.
    static SearchResult findOneSubset(int[] values, int target) {
        Objects.requireNonNull(values, "values");
        if (target < 0) {
            throw new IllegalArgumentException(
                    "target must be nonnegative");
        }
        for (int value : values) {
            if (value <= 0) {
                throw new IllegalArgumentException(
                        "all values must be positive");
            }
        }

        Search search = new Search(values);
        boolean found = search.dfs(0, target);
        return new SearchResult(
                found,
                search.answer,
                search.calls,
                search.memoHits,
                search.failed.size());
    }

    // Count all INDEX SETS, allowing 0, returning BigInteger.
    static BigInteger countSubsets(int[] values, int target) {
        Objects.requireNonNull(values, "values");
        if (target < 0) {
            throw new IllegalArgumentException(
                    "target must be nonnegative");
        }
        for (int x : values) {
            if (x < 0) {
                throw new IllegalArgumentException(
                        "all values must be nonnegative");
            }
        }

        return countDfs(
                values, 0, target, new HashMap<State, BigInteger>());
    }

    private static BigInteger countDfs(
            int[] values, int index, int remaining,
            Map<State, BigInteger> memo) {

        // ONLY after deciding all elements is an index set complete.
        if (index == values.length) {
            return remaining == 0
                    ? BigInteger.ONE : BigInteger.ZERO;
        }

        State state = new State(index, remaining);
        BigInteger cached = memo.get(state);
        if (cached != null) {
            return cached;
        }

        // Skip current value.
        BigInteger ways = countDfs(
                values, index + 1, remaining, memo);

        // Take current value; with x=0, this branch still forms
        // a DIFFERENT index set from the skip branch.
        if (values[index] <= remaining) {
            ways = ways.add(countDfs(
                    values, index + 1,
                    remaining - values[index], memo));
        }

        memo.put(state, ways);
        return ways;
    }

    public static void main(String[] args) {
        SearchResult ok = findOneSubset(
                new int[]{3, 3, 5, 5}, 8);
        System.out.println("found = " + ok.found()
                + ", indices = " + ok.indices());
        System.out.println("success stats: calls=" + ok.calls()
                + ", hits=" + ok.memoHits()
                + ", failed=" + ok.failedStates());

        SearchResult no = findOneSubset(
                new int[]{2, 2, 2, 2, 2, 2}, 7);
        System.out.println("impossible = " + no.found());
        System.out.println("failure stats: calls=" + no.calls()
                + ", hits=" + no.memoHits()
                + ", failed=" + no.failedStates());

        SearchResult empty = findOneSubset(new int[0], 0);
        System.out.println("empty target: found=" + empty.found()
                + ", indices=" + empty.indices());

        System.out.println("count three ones = " +
                countSubsets(new int[]{1, 1, 1}, 2));
        System.out.println("count two zeros = " +
                countSubsets(new int[]{0, 0, 2}, 2));

        try {
            findOneSubset(new int[]{2, 0}, 2);
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid search: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac FailedStateMemoDemo.java
java FailedStateMemoDemo
~~~

**Exact stdout** for take-first, skip-second branch order and counter placement in code:

~~~text
found = true, indices = [0, 2]
success stats: calls=7, hits=0, failed=2
impossible = false
failure stats: calls=34, hits=9, failed=18
empty target: found=true, indices=[]
count three ones = 3
count two zeros = 4
invalid search: all values must be positive
~~~

### Analyzing `findOneSubset`

- Accepts `int[]` and `target`; rejects null arrays, negative target, and zero or negative values. This is a **find-one-solution with positive numbers** contract, without trying to cram every variant into one function.
- `Search` clones the input array so a search's state cannot depend on the caller mutating the array mid-search. The cache belongs to **one `Search` instance**, preventing cross-call leakage.
- Each `dfs` call increments `calls`; if `remaining==0`, snapshots `List.copyOf(path)` and returns true.
- At an unfinished state, checks `failed` before trying branches. On a cache hit, increments `memoHits` and returns false.
- The take branch appends `index` to `path` and **removes it right after the child returns**, even when the child returns true. On success, the `answer` snapshot is already independent of the undone `path`.
- Only after both the take branch (when eligible) and skip branch return false is `state` added to `failed`.

With `target=7` and six `2`s, every subset sum is even so no solution exists. `memoHits=9` proves states were reused; `calls` still counts calls reaching cached states, though those calls expand no subtree.

### Analyzing `countSubsets`

- Counts by **index sets**: picking or skipping two `1`s at different positions are distinct choices even though their values match.
- For `a=[1,1,1]`, `target=2`, there are three index pairs `(0,1)`, `(0,2)`, `(1,2)`, returning 3.
- For `a=[0,0,2]`, `target=2`, the index of `2` must be chosen while each `0` has two independent choices; totaling `2×2=4` ways.
- `countDfs` finalizes only at `index==n`, since stopping at `remaining==0` earlier would miss ways picking extra `0`s.
- `HashMap` caches **way counts** including `BigInteger.ZERO`, so each suffix is computed once and counts are summed across multiple prefixes **without losing solutions**.
- `BigInteger` prevents count overflow for large `n`. The program still has `O(n)` recursion depth; extremely large `n` may need an iterative algorithm.

### Why Not Share One Cache Type?

`HashSet<State>` storing "proven unsolvable" suffices to **find one solution** and backtrack early. `HashMap<State,BigInteger>` returning **completion counts** is needed to **count all**. Skipping every repeated key hit would be wrong in counting.

**A state can have multiple solutions:** caching `true` when needing an index set still requires storing decisions or reconstructing the path. Caching a suffix index list requires stitching it properly onto the current prefix. Caching only `false` is simpler because `false` needs no witness reconstruction.

## 12. Complexity Analysis and Practical Efficiency

For subset sum with `a[i]>0` and non-negative integer `target` `T`, every valid state has form `(i,r)` with `0≤i≤n`, `0≤r≤T`. Hence **distinct states total at most O(nT)**. With a failed-state table where each unsolvable state is expanded at most once:

| Metric | Without memoization | With full failed-state memoization |
| --- | --- | --- |
| Potential decision paths | Up to 2^n leaves | Up to O(nT) distinct states fully processed |
| Worst-case search time | O(2^n) nodes, excluding result copying | Expected O(nT) with O(1) hashing, under the problem's state/key assumptions |
| Auxiliary space excluding output | O(n) stack + path | O(n) stack/path + O(nT) cache |
| Witness reconstruction | Can maintain `path` | Can maintain `path`; false cache stores no witnesses |
| Practical trade-off | Zero hash overhead | Cuts retries when many paths hit identical states |

**O(nT) is pseudo-polynomial:** `T` is the numeric value of target, not its bit length. If target is huge, state count can be enormous; a `HashSet` does not make every combinatorial problem easy. Hashing, allocation, garbage collection, and record object size can also outweigh boolean/bitset arrays.

In the Java example, `a` and `target` are `int`, so `remaining` stays in `[0,T]`. DFS depth is `O(n)`, `path` memory `O(n)`. Excess branches are skipped early when an element exceeds `remaining`. Call count can still be far smaller than `O(nT)` if a solution is found early.

**When only existence is needed**, bottom-up DP with `boolean[T+1]` and reverse sum loop uses `O(T)` space and `O(nT)` time, often with less overhead than `HashSet<State>`. Yet DFS with a failed cache can win when visiting only a tiny fraction of the state space or hitting a solution early.

### When Is Memoization Not Worth It?

- `n` is small and the search space is already tiny.
- Branches rarely repeat states, or keys must carry long paths.
- Constraints change too dynamically, forcing frequent cache clears.
- Processing a state is cheap while key creation/hashing is expensive.
- Memory is tightly constrained and failed state counts grow fast.
- Goal is **printing all solutions** and most branches yield solutions; failed cache gets few hits.

Measure **call counts, memo hits, stored failed states, runtime, and memory** on real data. A high hit rate alone does not prove lower total runtime if `HashMap`/`HashSet` overhead is heavy.

## 13. Correctness Proof of the Failed-State Cache

Consider finding one subset reaching target with `a[i]>0` and `target≥0`. Claim to prove:

> For all `(i,r)`, `dfs(i,r)` returns true if and only if a subset of elements from `i` to `n-1` sums to `r`; if `(i,r)` is added to `failed`, no such subset exists.

**Base cases:**

- If `r=0`, the empty suffix subset sums to exact 0; `dfs` returns true. For finding **one** solution with all `a[i]>0`, no further elements need picking.
- If `i=n` and `r>0`, no elements remain to form a positive sum; `dfs` returns false.

**Inductive step:** assume the claim holds for states at `i+1`. For element `a[i]`, any suffix subset starting at `i` either:

1. **Takes `i`:** can reach `r` only if `a[i]≤r`, requiring subsequent elements to form `r-a[i]`.
2. **Skips `i`:** subsequent elements must form `r`.

These two cases cover all valid suffix subsets. DFS tries both feasible cases unless one already returned true. Thus DFS returns true whenever at least one subset reaches `r`; if both return false, none exists. Hence recording `failed.add(i,r)` is sound.

**Soundness of memo hits:** key `(i,r)` together with immutable `a` specifies the same suffix problem; since `failed` holds only states proven false, every future lookup of that key can return false without altering outcomes. This holds regardless of differing `path` prefixes before `i`, because future choices are unaffected by path history apart from the sum already reflected in `r`.

**Path soundness:** every take branch appends `i` and advances to `i+1`; hence indices strictly increase with no duplicates. `remaining` decreases by exact `a[i]`. When `remaining` hits 0, chosen values sum to exact target; `List.copyOf(path)` captures the solution before undo, so the returned solution is a valid witness.

The proof above **does not** carry over verbatim when elements can be negative, when `visited` constraints exist, when exactly k elements are required, or when finding all solutions changes stopping/counting conditions. Those cases need augmented state and fresh proofs.

## 14. Property Testing and Brute-Force Cross-Verification

A backtracking algorithm with a cache can fail silently: returning false even on solvable cases. Test suites should therefore cross-verify against a simple independent solver on small datasets.

### For `findOneSubset`

- If `found=true`, `indices` is a valid list of strictly increasing, non-duplicate indices whose `a[index]` values sum to exact target.
- If `found=false` and `n≤20`, brute force over `2^n` subsets confirms none reaches target.
- With `target=0` and positive values, returns `found=true, indices=[]`.
- With empty array, `target>0`, returns `found=false`.
- Equal values at two distinct positions remain two distinct items.
- A call on a different array `a` must not be affected by caches from earlier calls.
- Every state in `failed` must have 0 suffix completions; verify by suffix brute force for small `n`.
- Toggling cache on/off must return the **same `found`**, even if call counts differ.
- `SearchResult` stays unaffected by later caller mutations to input arrays or internal paths.

### For `countSubsets`

- For `n≤20`, count all bitmasks summing to target and compare `BigInteger` totals.
- `count([1,1,1],2)=3`; do not merge duplicate-value elements.
- `count([0,0,2],2)=4`; each zero doubles the count.
- `count([0,0],0)=4`; do not stop early at `remaining=0`.
- `count([],0)=1`, as there is one empty index subset.
- `count([],1)=0`.
- With `a[i]≥0`, counts are non-negative and at most `2^n`.
- Memo map may store `BigInteger.ZERO` for zero-way states; `0` must **not** be treated as "uncomputed".

### Verifying the Path-Sensitive Counterexample

Write a test for the `S,A,B,X,T` graph in Section 7:

- Path `S→A→X` must fail under the simple-path-via-X rule.
- Path `S→B→X→A→T` must succeed.
- A cache keyed solely by `vertex=X` drops the valid path and must be caught by tests.
- A cache keyed by full state `(vertex,visited,passedX)` must not drop that valid path.

### Short Test Cases

| Case | Expected result |
| --- | --- |
| `[3,3,5,5]`, target=8 | `found=true`, indices `[0,2]` in take-first order |
| Six `2`s, target=7 | `found=false`, cache records memo hits |
| `[]`, target=0 | `found=true`, `indices=[]` |
| `[]`, target=1 | `found=false` |
| `[4]`, target=4 | `found=true`, `indices=[0]` |
| `[1,1,1]`, target=2 (count) | `BigInteger` 3 |
| `[0,0,2]`, target=2 (count) | `BigInteger` 4 |
| `[0,0]`, target=0 (count) | `BigInteger` 4 |
| `[2,0]`, target=2 in `findOneSubset` | Rejected due to non-positive value |
| `[-1,2]`, target=1 in `countSubsets` | Rejected due to negative value |
| Negative target | Rejected per contract |
| Same state yet different `a` data | No reuse of old cache |

**Brute-force cross-check:** for small `n`, a bitmask represents an index subset. Iterate masks from 0 to `2^n-1`, sum `a[i]` for set bits, and compare against target. To test find-one, check whether at least one matching mask exists; to test counting, sum all matching masks. This oracle is independent of recursion order and memoization.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Marking `failed` immediately on entering state | Skips unexamined subtrees | Save only after all branches fail |
| Caching false after one candidate fails | Drops other candidates that work | Explore all valid choices |
| Key has only `index`, omitting `remaining` | Merges suffix problems with different targets | Use complete state like `(index,remaining)` |
| Key has only `vertex`, omitting `visited` | Fails on simple/path-sensitive paths | Include `visited` set or equivalent |
| Reusing cache across changed inputs | Reuses stale conclusions | Reset or version cache |
| Equating "visited" with "failed" | Drops solutions on solvable states | Cache only genuinely dead states, not `seen` |
| Using visited-state pruning in enumeration | Loses solutions with distinct prefixes | Prune only 0-way states; or store way counts |
| Counting using boolean false/true | Fails to distinguish 1 from multiple ways | Memoize `BigInteger` way counts |
| Stopping count at `remaining=0` with zeros left | Undercounts combinations containing zeros | For counting, process down to `i=n` |
| Treating "fails to beat best" as unsolvable | Breaks find-any or count-all goals | Distinguish infeasible from non-improving |
| Caching `failed` on timeout | Unproven false conclusion | Separate FALSE from UNKNOWN |
| Forgetting to undo `path` or flags | Next branch sees dirty state | Undo all mutations |
| Storing `ArrayList` reference on success | Saved result mutates during backtracking | Use `List.copyOf(path)` |
| Mutable keys lacking stable equality | `HashSet`/`HashMap` lookups fail | Use records or immutable keys |
| Not measuring cache cost | Higher RAM with no speedup | Measure hit rate, calls, memory, runtime |
| Caching `true` without storing choices | Hard to reconstruct a witness | Store parent/decision or reconstruct |
| Using DAG memo on cyclic graphs | Wrong while state is active | Separate in-progress/completed, handle cycles |
| Assuming memo is always polynomial | Overlooks exponential state spaces | Analyze state space and key size |

**Particularly useful test:** a deliberately buggy version adding state to `failed` **right before trying the take branch** can still pass tiny inputs yet fail when hitting the same state while still active. Never treat "passed one example" as proof the cache is sound.

## 16. Self-Practice Exercises

1. Draw the take/skip tree for `a=[2,2,2,2]`, `target=5`. Mark every repeated `(index,remaining)` pair and which states enter `failed` after their branches finish.
2. Using `a=[3,3,5,5]`, `target=8`, trace **take-first, skip-second**, recording every `path.add`, `path.remove`, and failed-state insertion; explain why `[0,2]` is returned.
3. Write a **non-memoized** DFS version, comparing `found` and `calls` against the failed-`HashSet` version on all-even inputs with odd targets.
4. Modify `findOneSubset` to allow `0` while still needing **one** solution. Must the `remaining==0` base case change? Why does this differ from **counting all index sets**?
5. For `a=[1,1,1]`, `target=2`, show two prefixes reaching `(index=2,remaining=1)`. Why does a `visited` Set undercount, while `HashMap<State,BigInteger>` counts 3?
6. Switch from finding one solution to **enumerating all index sets** summing to target. State when failed-only pruning is safe and why previously seen solvable states cannot be skipped.
7. Draw the `S,A,B,X,T` graph from Section 7, listing `visited` sets upon reaching X from both prefixes. Identify what the key misses if using only `vertex`.
8. An N-Queens search reaches `row=4` in two different branches. Design a cache key capturing occupied columns and diagonals; assess potential state count and whether caching pays off.
9. In branch-and-bound optimization, distinguish "no solution", "solution exists but worse than best", and "unknown due to timeout". Which can share one `failed` Set?
10. Write a property-based test generating positive arrays up to length 16 with random targets; compare `found` from memo DFS against `2^n` brute force and verify all returned indices.
11. Extend `countSubsets` to count modulo positive M. Ensure intermediate additions never overflow and remainder 0 is never mistaken for "not yet memoized".
12. Replace `HashSet<State>` with `boolean failed[index][remaining]` for small targets. Compare actual memory, lookup cost, and allocation risk as target grows.
13. Suppose `a` changes between queries yet you want to reuse one cache store. Show how to encode a version into keys or clear cache, and write a test catching stale results.
14. For a cyclic path problem, explain why "currently exploring" does not mean "proven false". Propose three states `UNVISITED`, `IN_PROGRESS`, `FINISHED` where appropriate.
15. Analyze an input of huge distinct values where `(index,remaining)` rarely repeats. When does a failed `HashSet` cost more than recomputing?
16. Given a problem needing **one** solution and one needing **all** solutions, contrast stopping conditions, caching, output costs, and completeness testing.

**Conclusion:** failed-state memoization is sound only when **(1) state captures everything affecting future steps, (2) all choices from the state were solved to prove unsolvability, and (3) data and goal remain unchanged over cache lifetime**. In backtracking, it prevents re-searching dead subtrees, yet should never be turned into a catch-all "visited" set. For counting, enumerating, `visited`-dependent paths, or dynamic-bound optimization, design state and memo payloads accordingly — otherwise a program may run faster only because it **dropped valid solutions**.
