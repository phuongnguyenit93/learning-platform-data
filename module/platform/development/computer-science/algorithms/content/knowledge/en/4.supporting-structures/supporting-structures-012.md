# Immutability, Mutation Permissions, and Impact on Solutions

In algorithms, a solution that looks "fast and memory-efficient" sometimes silently mutates the caller's input. Another solution passes isolated unit tests yet fails when the caller reuses the array, when multiple references point to the same object, or when a hash key is modified after insertion. **Permission to mutate data** is therefore part of the algorithm's specification—just as important as inputs, outputs, time, and space.

This lesson explains immutable data, mutable state, ownership and aliasing, the difference between in-place and input-preserving solutions, and how these choices shape **correctness, complexity, testing, and API design**. Examples use Java 17+.

## 1. Two easily confused concepts: data immutability vs. algorithmic invariants

**Data immutability** means the observable state of a value never changes after creation. For example, `String` in Java is immutable: concatenation creates a new string instead of altering characters in the old string. Conversely, `int[]`, `ArrayList`, and `HashMap` are **mutable**: their contents can change.

An **algorithmic invariant** is a logical predicate that **always holds at defined points** during execution, even while variables and data structures are updated. For example, in two-pointers on a sorted array: "every pair not yet ruled out lies within `[left, right]`" is an invariant used to prove correctness.

These two concepts are orthogonal:

- Using an **immutable input** while updating index variables `left` and `right` to scan it: an algorithm can maintain strong loop invariants without mutating original data.
- Mutating an **array in place** during sorting or dynamic programming while maintaining invariants such as "the processed prefix is sorted" or "`dp[c]` holds the best value using processed items."
- Declaring `final int[] a` only prevents **reassigning the variable `a`** within its scope; `a[0] = 7` remains legal. `final` does not make an array immutable.

**Practical rule:** when reading a problem, separate (1) **which data may be mutated?** from (2) **which predicate must always hold for correctness?**. Confusing the two produces solutions that violate contracts or lack proofs.

## 2. Before choosing supporting structures, clarify mutation permissions

In an algorithmic problem, classify data into:

| Data category | Example | Mutation permission to clarify |
| --- | --- | --- |
| **Caller's input** | `int[] values`, event list, passed graph | Mutate only if the spec/API permits; default to asking or preserving when unspecified |
| **Working copy** | `values.clone()`, copied adjacency lists | Owned by the algorithm; safe to sort/mark without directly affecting original input |
| **Local state** | `left`, `right`, `visited`, `dp`, counters | Updated per invariants and backtracking rules; must not leak unexpectedly |
| **Return value** | Solution array, list of combinations, path object | Decide whether the caller may mutate the result, and whether it shares elements with input |
| **Shared data** | Cache, `HashMap` keys, graph reused across calls | Mutation can impact other algorithms or threads, requiring strict contracts |

Two typical contracts:

- **Do not mutate input:** the function only reads input, copying first if sorting is needed. Ideal when inputs are reused, original order/indices matter, or easy testing and composability are desired.
- **In-place mutation allowed:** the function may reorder, overwrite elements, or compact a **valid prefix**. This saves auxiliary copy space and allocation; the caller accepts the post-call state.

*"Allowed to mutate" does not mean "must mutate."* An API should document **what gets modified, what state is guaranteed on return**, and whether throwing an exception can leave the input partially mutated.

For example, given `[4, 1, 3, 2]`, "do two numbers sum to 5?" can return `true` after sorting, yet sorting directly leaves the caller's array as `[1, 2, 3, 4]`. Returning the right boolean can still **violate an input-preservation contract**.

## 3. Aliasing: two variables pointing to the same data

In Java, assigning an array to a second variable **does not copy its elements**:

```java
int[] original = {4, 1, 3, 2};
int[] alias = original;
Arrays.sort(alias); // Also mutates original, since both reference the same array.
```

This is an illustrative snippet; `import java.util.Arrays;` is needed in a full program.

Afterward, both `alias` and `original` observe `[1, 2, 3, 4]`. Similarly, passing an `int[]` to a method that modifies its elements makes those changes visible to the caller because the reference is passed by value while **the underlying array object is shared**.

Distinguish three operations:

- `int[] b = a;`: **adds an alias**, `O(1)`, both share the same array.
- `int[] b = a.clone();`: **copies a 1D array**, `O(n)` time and `O(n)` space for the new array.
- `int[][] b = a.clone();`: copies only the **outer array**; inner rows like `a[0]` and `b[0]` still reference the exact same sub-arrays. A deep copy of nested data requires copying each nested level that needs isolation.

**Reference immutability does not imply content immutability.** If a `List` disallows adding/removing elements yet holds mutable objects, callers can still mutate fields of those objects and alter observable state.

### The `record` and `final` trap

`record Holder(int[] data) {}` generates an accessor `data()` returning a **reference to the same array**. Even though the record component cannot be reassigned, `holder.data()[0] = 42` still mutates the array. To truly protect an array inside an object, defensively copy on construction and on return—or expose only read methods.

## 4. Why mutation permissions change the **right algorithm**

The exact same computational goal can demand different algorithms purely due to mutation constraints.

### Case A — Finding a pair summing to `target`

If only a `boolean` is needed, we can:

1. **In-place sort + two pointers:** Reorders `values`; after sorting, the two-pointer scan uses `O(1)` auxiliary space and `O(n)` time. **Total** cost still includes sorting, whose working memory depends on the sort implementation—never assume the whole algorithm uses `O(1)` space.
2. **Copy + sort + two pointers:** Preserves input. Returns the same boolean, at the cost of `O(n)` space and `O(n)` copy time plus sorting.
3. **Complement lookup via `HashSet`:** Requires no sorting and leaves input untouched; average `O(n)` time and `O(n)` space. Check the set of **already-seen** elements for the complement before adding the current element so the same position is never paired with itself.

If the specification instead asks for **original indices**, sorting the array directly without retaining an index map destroys the needed indices; using `HashMap<value, index>` or sorting `(value, index)` pairs fits better. Output specs and mutation permissions jointly steer the choice.

### Case B — Deduplicating a sorted array

Two pointers `read`/`write` can overwrite the front of the array to compact unique values into a **prefix**. Given `[1, 1, 2, 2, 3]`, the logical length becomes `3` with prefix `[1, 2, 3]`. **The physical Java array length remains `5`**; trailing slots past the logical prefix hold leftover values and carry no result meaning. The API must therefore return the logical length or allocate a trimmed result array.

- If mutating the sorted input is allowed: `O(n)` time and `O(1)` auxiliary space (excluding any separate output allocation).
- If input must stay intact: copy first or build a new result structure. For unsorted inputs, account for sorting or a seen-tracking structure.
- If **first-occurrence order** must be preserved: sorting then compacting alters order; `LinkedHashSet` or another approach may fit depending on space and performance budgets.

### Case C — Sorting or updating data invalidates lookup keys

If a mutable object is placed as a key in a `HashMap`/`HashSet` and fields used by `equals`/`hashCode` are later mutated, the hash table may fail to locate the key under its old bucket. A key should remain **value-stable for the entire time it resides in the hash table**; a `record` is safe in this sense only when its equality/hash-relevant components are also unobservably mutable.

In index-based algorithms, position is part of an element's identity. Sorting, deleting, or inserting into a list renders indices stored in auxiliary structures stale. If input mutates after building **prefix sums** or search indices, precomputed values no longer reflect current data.

**Key question:** does the problem require a **snapshot** at one point in time or must it reflect **every latest mutation**? Across many queries, update permissions determine whether one-time preprocessing works or a dynamic index is needed.

## 5. Algorithmic invariants still require proof when mutating

Swapping, compacting, or updating `dp` is not inherently wrong. You must state **the invariant preserved after each step**.

### Two pointers on a sorted array

When searching for a pair summing to `target`, ascending order justifies: if `a[left] + a[right] < target`, the element at `left` cannot pair with any remaining element in `[left, right]` to reach `target`, so advancing `left` is safe. If the sum is too large, decrement `right`. The pointers move while preserving the invariant **no valid uneliminated pair is ever skipped**.

It is the sortedness assumption—not permission to mutate—that justifies elimination. If input is unsorted and cannot be mutated, sort a copy or choose a different algorithm.

### In-place compaction of a sorted array

Let `write` be the count of distinct values written in the prefix; after inspecting `read` elements, the invariant is **`a[0..write)` holds the exact distinct values in the scanned input prefix, in ascending order**. Whenever a new element differs from the last written value, copy it to `a[write]` and increment `write`. Because `write ≤ read`, unread elements to the right are never overwritten before being read.

Upon termination, `write` is the logical result length. This is a proof over **mutable** state, not input immutability.

### Dynamic programming updates: loop direction can change the **problem semantics**

In 0/1 knapsack, each item may be chosen **at most once**. When collapsing a 2D table into a 1D `dp[capacity + 1]` array, iterate capacity in **descending order** per item:

```java
// Illustrative snippet: weight > 0, value >= 0, capacity >= 0;
// dp is long[capacity + 1] holding best value.
for (int c = capacity; c >= weight; c--) {
    dp[c] = Math.max(dp[c], dp[c - weight] + value);
}
```

**Invariant after each item:** `dp[c]` uses only processed items, each at most once. Iterating `c` downward guarantees `dp[c - weight]` still holds the state **prior to considering the current item**, preventing reuse of the same item.

Iterating `c` **upward** reads `dp[c - weight]` already updated with the **current item**, allowing multiple uses. For instance, with one item `(weight = 2, value = 3)` and `capacity = 4`: 0/1 knapsack is `3`, whereas upward iteration yields `dp[4] = 6`—unbounded knapsack behavior. Here, mutating **a single state array in place** demands the right iteration order to preserve the invariant.

## 6. Copies, views, and immutable collections in Java

Java offers several constructs that look "unmodifiable" yet carry different semantics:

| Creation expression | Directly mutable? | Reflects changes to the source? |
| --- | --- | --- |
| `List.of("A", "B")` | Cannot add, remove, or replace via list API | No mutable backing list to track |
| `List.copyOf(existing)` | Cannot structurally mutate via returned list | Captures structural snapshot at copy time; **does not deep-copy** element objects |
| `Collections.unmodifiableList(existing)` | Cannot mutate through returned view | **Yes**: mutating `existing` elsewhere shows up in the view |
| `Arrays.asList(array)` for object arrays | Cannot add/remove (fixed size), yet `set` works | **Yes**: list and backing array reflect each other's changes |
| `new ArrayList<>(existing)` | Can add, remove, and replace elements | Copies list structure at creation time; mutable elements are still shared |
| `int[] copy = original.clone()` | Elements of `copy` can be modified | 1D `int[]` has independent backing storage, unaffected by element writes to `original` |

**Subtlety:** a list immutable in **structure** is not automatically immutable in **element contents**. A `List.copyOf` containing mutable objects still allows those objects to be mutated through external references. Ensuring a deep snapshot requires copying element data where necessary; if elements are already immutable, deep copying is unnecessary.

`List.copyOf` and `List.of` reject `null` elements. `Collections.unmodifiableList` is a **read-only view through that reference**, not a snapshot. Picking the wrong one leads to "re-reading the list shows unexpected changes" bugs.

For `record Snapshot(int[] data)` or array-holding classes, perform **defensive copies** on both input and output. The example below uses a class exposing `get(index)` and `copy()` without leaking internal array references.

## 7. Java 17+ — standalone program comparing contracts

The program intentionally contrasts clearly named methods:

- `hasPairWithoutMutation` treats input as read-only and sorts a copy.
- `hasPairInPlace` is permitted to sort input directly, reordering it.
- `twoSumOriginalIndexes` returns **original indices** using a hash map without altering input.
- `uniqueSortedInPlace` compacts the **valid prefix** rather than shrinking physical array length.
- `IntSnapshot` protects its array by copying on construction and retrieval.
- `knapsack01` updates a single `dp` array downward to preserve 0/1 knapsack semantics.

Save as **MutationContractDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class MutationContractDemo {
    // Precondition: input is sorted ascending. Method does not mutate array.
    static boolean hasPairOnSorted(int[] sorted, int target) {
        int left = 0;
        int right = sorted.length - 1;
        while (left < right) {
            long sum = (long) sorted[left] + sorted[right];
            if (sum == target) {
                return true;
            }
            if (sum < target) {
                left++;
            } else {
                right--;
            }
        }
        return false;
    }

    // Preserves all elements and order of input.
    static boolean hasPairWithoutMutation(int[] input, int target) {
        int[] copy = input.clone();
        Arrays.sort(copy);
        return hasPairOnSorted(copy, target);
    }

    // Contract: permitted to reorder input.
    static boolean hasPairInPlace(int[] input, int target) {
        Arrays.sort(input);
        return hasPairOnSorted(input, target);
    }

    // Returns indices in the original input; does not sort input.
    static int[] twoSumOriginalIndexes(int[] input, int target) {
        Map<Long, Integer> firstIndex = new HashMap<>();
        for (int i = 0; i < input.length; i++) {
            long complement = (long) target - input[i];
            Integer j = firstIndex.get(complement);
            if (j != null) {
                return new int[]{j, i};
            }
            firstIndex.putIfAbsent((long) input[i], i);
        }
        return new int[0];
    }

    // Precondition: sorted is ascending.
    // Returns logical length; only a[0..write) holds the result.
    static int uniqueSortedInPlace(int[] sorted) {
        if (sorted.length == 0) {
            return 0;
        }
        int write = 1;
        for (int read = 1; read < sorted.length; read++) {
            if (sorted[read] != sorted[write - 1]) {
                sorted[write] = sorted[read];
                write++;
            }
        }
        return write;
    }

    static int[] uniqueValuesWithoutMutation(int[] input) {
        int[] copy = input.clone();
        Arrays.sort(copy);
        int used = uniqueSortedInPlace(copy);
        return Arrays.copyOf(copy, used);
    }

    // Does not expose references to internal array.
    static final class IntSnapshot {
        private final int[] data;

        IntSnapshot(int[] source) {
            data = source.clone();
        }

        int get(int index) {
            return data[index];
        }

        int[] copy() {
            return data.clone();
        }
    }

    // weights > 0, values >= 0, capacity >= 0;
    // weights.length == values.length.
    static long knapsack01(int[] weights, int[] values, int capacity) {
        if (capacity < 0 || weights.length != values.length) {
            throw new IllegalArgumentException("Invalid dimensions");
        }
        long[] dp = new long[capacity + 1];
        for (int i = 0; i < weights.length; i++) {
            if (weights[i] <= 0 || values[i] < 0) {
                throw new IllegalArgumentException("Invalid item");
            }
            for (int c = capacity; c >= weights[i]; c--) {
                dp[c] = Math.max(dp[c],
                                 dp[c - weights[i]] + values[i]);
            }
        }
        return dp[capacity];
    }

    public static void main(String[] args) {
        int[] numbers = {4, 1, 3, 2};
        int[] alias = numbers;

        System.out.println("Pure pair: "
                           + hasPairWithoutMutation(numbers, 5));
        System.out.println("After pure: "
                           + Arrays.toString(numbers));
        System.out.println("Original indexes: "
                           + Arrays.toString(twoSumOriginalIndexes(numbers, 5)));
        System.out.println("In-place pair: "
                           + hasPairInPlace(numbers, 5));
        System.out.println("Alias sees: "
                           + Arrays.toString(alias));

        int[] withDuplicates = {3, 1, 3, 2, 1};
        System.out.println("Unique copy: "
                           + Arrays.toString(
                               uniqueValuesWithoutMutation(withDuplicates)));
        System.out.println("Original duplicates: "
                           + Arrays.toString(withDuplicates));

        int[] sortedDuplicates = {1, 1, 2, 2, 3};
        int used = uniqueSortedInPlace(sortedDuplicates);
        System.out.println("Logical prefix: "
                           + Arrays.toString(
                               Arrays.copyOf(sortedDuplicates, used)));
        System.out.println("Physical length: "
                           + sortedDuplicates.length);

        int[] mutableSource = {7, 9};
        IntSnapshot snapshot = new IntSnapshot(mutableSource);
        mutableSource[0] = 99;
        int[] outwardCopy = snapshot.copy();
        outwardCopy[1] = 55;
        System.out.println("Defensive snapshot: "
                           + snapshot.get(0) + "," + snapshot.get(1));

        List<String> base = new ArrayList<>(List.of("A"));
        List<String> liveView = Collections.unmodifiableList(base);
        List<String> snapshotList = List.copyOf(base);
        base.add("B");
        System.out.println("Read-only view: " + liveView);
        System.out.println("Snapshot list: " + snapshotList);

        System.out.println("0/1 knapsack: "
                           + knapsack01(new int[]{2}, new int[]{3}, 4));
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac -encoding UTF-8 MutationContractDemo.java
java MutationContractDemo
```

Stdout:

```text
Pure pair: true
After pure: [4, 1, 3, 2]
Original indexes: [0, 1]
In-place pair: true
Alias sees: [1, 2, 3, 4]
Unique copy: [1, 2, 3]
Original duplicates: [3, 1, 3, 2, 1]
Logical prefix: [1, 2, 3]
Physical length: 5
Defensive snapshot: 7,9
Read-only view: [A, B]
Snapshot list: [A]
0/1 knapsack: 3
```

### Reading the output

- Both `hasPairWithoutMutation` and `hasPairInPlace` return `true`. Only the second mutates the input. Since `alias` references the same array, it observes the sorted order.
- `twoSumOriginalIndexes` returns `[0, 1]` because `numbers[0] = 4` and `numbers[1] = 1` sum to `5`; this runs **before** the array is sorted.
- `uniqueValuesWithoutMutation` leaves `withDuplicates` intact; `uniqueSortedInPlace` returns only a **logical length** rather than shrinking the array.
- `IntSnapshot` copies on construction and retrieval, so mutating `mutableSource` or `outwardCopy` leaves internal data untouched.
- `Collections.unmodifiableList(base)` reflects `base.add("B")`, whereas `List.copyOf(base)` captured the list structure prior to the mutation.
- The knapsack example has one item `(weight = 2, value = 3)` and `capacity = 4`: the **0/1** answer is `3`, not `6`. Iterating `c` downward prevents reusing the item.

The code assumes non-null `input` and, for `uniqueSortedInPlace`, already-sorted data. Add explicit precondition checks at **public API boundaries** in production libraries. Summing two `int`s promotes to `long` to avoid overflow; the map stores `Long` complements to stay faithful to mathematical integer values.

## 8. Trade-offs in time, space, and reliability

There is no universal rule that "immutable is always better" or "in-place is always faster"; it depends on data size, reuse frequency, and system constraints.

| Decision | Extra time | Extra space | Impact |
| --- | --- | --- | --- |
| Alias assignment `b = a` | `O(1)` | `O(1)` | Both references view the same object; mutation through one affects the other |
| `int[] b = a.clone()` | `O(n)` | `O(n)` | Independent 1D primitive arrays; element writes do not cross-affect |
| Sort copy + two pointers | `O(n)` copy + sort cost + `O(n)` scan | `O(n)` copy + sort scratch space | Preserves input order, at extra copy cost |
| In-place sort + two pointers | Sort cost + `O(n)` scan | No **input copy** allocated; sort itself may use working memory | Reorders input, potentially invalidating external indices/structures |
| `HashMap` for original Two Sum indices | Average `O(n)` | `O(n)` | Preserves input, retains indices, allocates hash table |
| In-place sorted compaction | `O(n)` | `O(1)` auxiliary for compaction | Only logical prefix holds result; trailing elements persist |
| Deep snapshot of nested structures | Proportional to total copied data | Proportional to total copied data | Can be costly, yet eliminates shared-mutation coupling between owners |

If an input serves **many queries**, building a single copy or index upfront can pay off; however, subsequent mutations invalidate that index. Never compare single-call complexity while forgetting **initialization, update, and copy costs**.

### Purity does not mean "zero mutable variables"

A function that **does not mutate its input** may still mutate local variables or temporary scratch arrays. A truly *pure* function yields identical outputs for identical inputs with no observable side effects; reading a mutable global cache, wall-clock time, RNG, or I/O makes it impure even if parameters go untouched. In algorithmic problems, the practical contract is usually **do not mutate input data**; do not automatically conflate that with full functional purity.

Reducing shared mutation brings clear benefits: easier testing without call-order coupling, reusable baseline results, and lower risk of race conditions. **Immutable snapshots alone do not make multi-threaded algorithms thread-safe** if other shared mutable state remains.

## 9. API conventions to prevent contract violations

A clear method contract documents:

1. **Preconditions:** must the array be sorted? Are `null`s allowed? Negative values? Must paired lists match in length?
2. **Mutation permissions:** can it sort, overwrite, add/remove? Elements only or structure too? Can input end up mutated if an exception is thrown?
3. **Return semantics:** returns a new value, a live view, a snapshot, or a reference into input? Can the result mutate after the call returns?
4. **Index semantics:** do indices refer to pre-sort or post-sort positions? What logical length does an in-place compaction return?
5. **Costs:** does it copy in `O(n)`, sort in `O(n log n)`, allocate a hash table, or retain `capacity`-sized backing memory?
6. **Stability across reuse:** can external code mutate the input? If caching/indexing old data, when must indices be rebuilt?

Explicit names like `sortInPlace`, `sortedCopy`, `removeDuplicatesInPlace`, or `getImmutableSnapshot` communicate intent clearly. Descriptive names help, yet **do not replace documented behavior specifications**.

### Keeping inputs safe on errors

An in-place algorithm may have **partially** mutated the input before throwing an exception. If atomicity is required, compute on a copy, validate all preconditions upfront, and only then commit updates—trading memory and/or time. In multi-threaded systems, copying **concurrently with mutations** also requires proper synchronization or snapshot semantics; `clone()` alone does not guarantee a consistent snapshot under concurrent writes.

In graph algorithms, temporarily adding/removing edges during search must be undone cleanly along every branch and exit path. Supporting state like `visited` can and **should** be mutable; what matters is avoiding unintended state leaks across calls and upholding the search invariant.

## 10. Common pitfalls and testing checklist

- **Overlooking aliases:** calling `Arrays.sort(a)` thinking only a local variable changed, while the caller still holds a reference to that array.
- **Misinterpreting `final`:** prevents reassigning the variable, not mutating array elements or mutable object fields.
- **Confusing views with snapshots:** `Collections.unmodifiableList(list)` does not freeze `list`'s state.
- **Shallow-copying nested structures:** 2D arrays or lists of objects still share mutable sub-arrays or elements.
- **Using mutable keys in hash tables:** modifying fields affecting `equals`/`hashCode` breaks subsequent lookups.
- **Losing original indices after sorting:** returning sorted-array indices instead of original input positions.
- **Treating the entire array as valid after in-place compaction:** trailing slots are unzeroed and array length stays unchanged.
- **Iterating the wrong direction when optimizing 2D DP to 1D:** reuses the same item in 0/1 knapsack, breaking the "at most once" invariant.
- **Concluding every in-place algorithm is `O(1)` space:** sort scratch buffers, recursion stacks, hash tables, and outputs can still consume memory.

**Checklist for a new problem:**

1. Clarify which caller-supplied inputs may be mutated and whether original order/indices must be preserved.
2. Identify aliased references, shared structures, and required copy depth.
3. Choose the strategy: in-place mutation, working copy, or input-preserving auxiliary structure; account for actual costs.
4. State the algorithmic invariant and prove every update—especially skips, pruning, and DP loop order—preserves it.
5. Check inputs before and after calls; for "non-mutating" methods, verify **full contents** remain unchanged, not just the return value.
6. Test shared aliases, nested structures, hash keys, empty arrays, single-element arrays, duplicates, and numeric boundaries.
7. If using preprocessing, run follow-up data updates and check whether indices/caches must be invalidated or rebuilt.

## 11. Practice exercises

**Exercise 1 — Two Sum contracts.** Given `[4, 1, 3, 2]`, return a `boolean` while keeping the input intact. Present two valid approaches, their complexities, and why sorting in place is inappropriate. If changed to returning **original indices**, what must change?

**Exercise 2 — Aliasing.** Given `int[][] grid = {{1}, {2}}; int[][] copy = grid.clone(); copy[0][0] = 9;`, what is `grid[0][0]`? How do you construct a copy that shares no sub-arrays? Explain the cost in terms of total element count.

**Exercise 3 — Unmodifiable view.** Create an `ArrayList`, then wrap it with `Collections.unmodifiableList` and `List.copyOf`. Mutate the original list; describe what each reference observes, including the case where elements are mutable objects.

**Exercise 4 — 1D DP.** Suppose there is only one item `(weight = 2, value = 3)` and capacity `4`. Hand-trace `dp[0..4]` under ascending and descending loops. Explain why each direction corresponds to different assumptions on item reuse.

**Exercise 5 — In-place compaction.** Given `[1, 1, 2, 2, 3]`, prove the prefix of length `write` always contains the exact distinct values seen so far. Upon finishing, why can't you promise the trailing portion of the array is empty?

**Exercise 6 — Hash table keys.** Define `record Key(List<Integer> values)` and insert it into a `HashSet`. If the underlying list can still mutate, what can happen to `hashCode` and `contains` checks? Propose how to construct keys with stable data.

**Completion criteria:** You can distinguish **data immutability** from **algorithmic invariants**; pinpoint ownership and mutation rights for every structure; spot aliases and shallow copies; choose in-place vs. copy strategies per spec; prove updates preserve correctness; and analyze full time, space, and caller-visible effects.
