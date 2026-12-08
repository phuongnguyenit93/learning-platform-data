# Avoiding Midpoint Overflow and Off-by-One Errors

**Binary search** is often summarized in a few lines: pick the middle element, compare, and discard half the search interval. Yet computing the "middle" with integer addition and shifting a boundary off by one position can make a program return wrong results, access out of bounds, or loop forever. Two especially critical bugs are **integer overflow when computing the midpoint** and **off-by-one errors**.

This lesson explains how to design search boundaries, prove termination, handle duplicates, and write Java 17+ code verifiable against tricky boundary cases. These techniques also apply to binary search over an answer domain with a monotonic feasibility condition.

## 1. Conditions for binary search correctness

On an array sorted **nondecreasingly** (equal elements may sit next to each other), the goal may be:

- Finding **any position** holding the search key.
- Finding the **first position** holding the key, called *first occurrence*.
- Finding the **last position** holding the key, called *last occurrence*.
- Finding **lower bound**: the first index whose value is not less than the key, i.e., element \(\ge x\).
- Finding **upper bound**: the first index whose value is greater than the key, i.e., element \(>x\).

If the array is sorted nondecreasingly, the predicate \(a[i]\ge x\) always takes the form **false, false, ..., true, true** by index `i`. So does \(a[i]>x\). Locating the transition point from false to true is a unified and easily provable formulation of binary search.

If the data is unsorted or the condition is not monotonic, discarding half an interval from one comparison can lose the answer. **Optimizing midpoint calculation cannot rescue an algorithm built on a false assumption about the data.**

## 2. Why can the naive midpoint overflow?

The familiar formula:

\[
mid=\frac{left+right}{2}
\]

is often written in Java as:

~~~java
int mid = (left + right) / 2; // Prone to int overflow
~~~

Java uses **32-bit signed `int`**, spanning \(-2^{31}\) to \(2^{31}-1\). Overflowing `int` addition wraps around in 32-bit representation; Java neither promotes the result to `long` nor throws an exception. Thus, even when `left` and `right` are valid nonnegative indices, their sum can exceed `Integer.MAX_VALUE`.

**Concrete example:**

~~~text
left  = 1_800_000_000
right = 2_000_000_000

Mathematical sum = 3_800_000_000
Overflowed int sum = -494_967_296

(left + right) / 2 in Java = -247_483_648  (WRONG)
True mathematical midpoint = 1_900_000_000  (RIGHT)
~~~

A negative index causes array access to fail, or shifts boundaries erroneously to yield wrong answers. The danger is that on small arrays the naive formula works fine; the bug surfaces only on huge inputs or wide answer domains.

Given the invariant **\(0\le left\le right\le \mathrm{Integer.MAX\_VALUE}\)**, the safe formula is:

~~~java
int mid = left + (right - left) / 2;
~~~

Since \(0\le right-left\le\mathrm{Integer.MAX\_VALUE}\), subtraction cannot overflow. The term \((right-left)/2\) is nonnegative and at most \(right-left\), so \(mid\le right\); the final addition cannot overflow. This formula selects the **lower midpoint**, i.e., \(\lfloor(left+right)/2\rfloor\).

Writing **`left + (right-left)/2`** depends on interval assumptions and numeric types. **Do not use it blindly** when `left` can be large negative and `right` large positive: the difference `right-left` itself can then overflow `int`. For instance, with `left = Integer.MIN_VALUE` and `right = Integer.MAX_VALUE`, their mathematical distance exceeds `int` range.

If searching across an **arbitrary signed `int` domain**, widen to `long` **before subtracting**:

~~~java
int left = Integer.MIN_VALUE;
int right = Integer.MAX_VALUE;

long distance = (long) right - (long) left;
int mid = (int) ((long) left + distance / 2L);
~~~

Here the distance is computed in `long`, avoiding overflow. The formula picks the lower midpoint relative to `left` and produces a value between both `int` endpoints; casting back to `int` is safe because `mid` stays within `int` range. When a search domain in `long` spans nearly the full 64-bit range, separate arithmetic reasoning is needed to prevent `long` subtraction overflow.

**A related bug:** using subtraction to compare integers, such as `a[mid] - target < 0`. Subtraction can also overflow. Write **`a[mid] < target`**, **`a[mid] > target`**, or `Integer.compare`, never turning a comparison into subtraction without proving range bounds.

## 3. Consistently choosing one search interval convention

Two common conventions are the **closed interval** \([left,right]\) and the **half-open interval** \([left,right)\). Both work cleanly as long as initialization, loop condition, and boundary updates follow the same convention.

| Rule | Closed \([left,right]\) | Half-open \([left,right)\) |
|---|---|---|
| Initial left bound | 0 | 0 |
| Initial right bound | n - 1 | n |
| Remaining elements to check | left through right, inclusive | left through right - 1 |
| Loop continuation condition | left <= right | left < right |
| Elements in interval | right - left + 1 | right - left |
| Stopping state | left > right if not found | left == right when narrowed to insertion point |
| Common pitfall | Setting right = mid after discarding mid | Using right = n to index a[right] |

**Closed intervals** are convenient when searching for an exact key match and returning **-1** if absent. **Half-open intervals** are convenient when finding the first boundary satisfying a condition, returning an insertion index in \([0,n]\).

Treat `left` and `right` as part of the **invariant**, not mere loop counters. For instance, in lower bound, `right = n` is an **exclusive bound**, completely valid even though `a[n]` does not exist. Never read `a[right]`; always maintain `mid < right <= n`.

## 4. Finding a position using a closed interval

On a nondecreasing array, finding **one** position equal to `target`:

~~~text
left = 0
right = n - 1

while left <= right:
    mid = left + (right - left) / 2

    if a[mid] == target:
        return mid
    else if a[mid] < target:
        left = mid + 1
    else:
        right = mid - 1

return -1
~~~

**Invariant:** if `target` is in the array and has not been found, at least one index equal to `target` lies inside \([left,right]\). When `a[mid] < target`, every index \(i\le mid\) has value at most `a[mid]`, so none can hold `target`; advance `left` to **`mid + 1`**. When `a[mid] > target`, pull `right` to **`mid - 1`**.

On every iteration that does not return, `mid` is removed from the interval. Thus the remaining count decreases and the loop terminates. Once `left > right`, the candidate interval is empty and `-1` can be returned.

**Never use `right = mid`** in the `a[mid] > target` branch of this model while keeping `while left <= right`: `mid` is not eliminated; if `left = right = mid` and `a[mid] > target`, neither bound changes, causing an infinite loop.

**Empty input:** if `n = 0`, `right = -1`, so `left <= right` is immediately false; the function returns `-1` without reading the array. This is a key reason to check stopping conditions carefully.

Closed-interval exact search **does not guarantee** the first or last occurrence when duplicates exist: it returns whichever index is hit first **by midpoint probing**, which can lie in the middle of an equal-value block.

## 5. Lower bound using a half-open interval

The **lower bound** of `target` is the smallest index `i` satisfying \(a[i]\ge target\). If none exists, the answer is **`n`**. Template using half-open interval:

~~~text
left = 0
right = n

while left < right:
    mid = left + (right - left) / 2

    if a[mid] < target:
        left = mid + 1
    else:
        right = mid

return left
~~~

Three regions are partitioned during execution:

- **[0, left):** every element is known to be **< target**.
- **[left, right):** undecided region, which may still hold the transition point.
- **[right, n):** every element is known to be **>= target**.

Initially `left = 0`, `right = n`, so both known regions are empty: the invariant holds. If `a[mid] < target`, by nondecreasing order all elements up to `mid` are `< target`, so we can move `left = mid+1`. If `a[mid] >= target`, `mid` **may itself be the transition point**, so we must preserve it via `right = mid`, not `mid-1`.

Since `left < right`, the lower midpoint always satisfies `left <= mid < right`. Updating `left = mid+1` or `right = mid` strictly shrinks the undecided interval; the algorithm terminates at `left == right`. Then every element before `left` is `< target` and every element from `left` onward (if any) is `>= target`, making `left` the exact lower bound.

**Upper bound** is analogous, finding the first index with value **> target** by changing the advancing condition for `left`:

~~~text
if a[mid] <= target:
    left = mid + 1
else:
    right = mid
~~~

Since both `lowerBound` and `upperBound` can return `n`, always check the index before reading an element. For example:

~~~text
first = lowerBound(a, target)
if first < n AND a[first] == target:
    first position found is first
else:
    target is absent

after = upperBound(a, target)
last = after - 1
if last >= 0 AND a[last] == target:
    last position found is last
else:
    target is absent
~~~

Reading `a[first]` and `a[last]` is valid only when indices are in bounds; in Java, short-circuit evaluation of **`&&`** from left to right prevents out-of-bounds reads.

## 6. How do off-by-one errors happen?

An *off-by-one* error happens when a loop condition, left/right boundary, or update is off by a single unit. A tiny slip can yield wrong answers or infinite loops.

| Wrong pattern | Consequence | Correct fix |
|---|---|---|
| Half-open interval yet setting `right = n - 1` | Misses last element or insertion position `n` | Start with `right = n` |
| Closed interval yet setting `right = n` | Risks reading `a[n]` | Start with `right = n - 1` |
| Closed interval, `a[mid] < target` sets `left = mid` | `mid` is not removed when `left = mid` | Use `left = mid + 1` |
| Closed interval, `a[mid] > target` sets `right = mid` | Makes no progress when `left = right = mid` | Use `right = mid - 1` |
| Lower bound, `a[mid] >= target` sets `right = mid - 1` | Can skip the first qualifying element | Use `right = mid` |
| Lower bound, `a[mid] < target` sets `left = mid` | Can loop forever when `right = left + 1` | Use `left = mid + 1` |
| Checking `a[lowerBound] == target` without `lowerBound < n` | Out-of-bounds read if all values `< target` | Check bounds first |
| Using `while left < right` for closed exact search without checking last element | Can miss the final remaining candidate | Use `while left <= right` or check the leftover element separately |

**Infinite-loop example:** `left = 4`, `right = 5`, and `mid = (4+5)/2 = 4`. If the code has a branch "when true, set `left = mid`", `left` stays 4 and `right` stays 5; every following iteration repeats the exact same state.

If a problem finds the **last position satisfying a condition** using the `left = mid` rule, pick the **upper midpoint** so `mid > left` whenever `left < right`:

\[
mid=\left\lceil \frac{left+right}{2}\right\rceil.
\]

Do not blindly write **`left + (right - left + 1) / 2`** in `int`: `right-left` can equal `Integer.MAX_VALUE`, and adding 1 makes the parenthesized expression overflow even though the difference itself was safe. Under \(0\le left\le right\le\mathrm{Integer.MAX\_VALUE}\), write:

~~~java
int gap = right - left;
int mid = left + gap / 2 + gap % 2; // Safe upper midpoint
~~~

Because `gap` is nonnegative, `gap % 2` is only 0 or 1; `mid` never exceeds `right`. Use this formula only for variants genuinely needing `left = mid`. For standard lower bound, **lower midpoint + `left = mid+1` or `right = mid`** guarantees progress and is simpler.

## 7. Java 17+: safe implementation handling duplicates and missing keys

The full example uses a nondecreasing sorted array. We implement three operations: find any position, `lowerBound`, and `upperBound`. First and last occurrence helpers build on the two bounds. The program also prints both the buggy and safe midpoint calculations for comparison.

Save to **`BinarySearchBoundaries.java`**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public class BinarySearchBoundaries {
    static int findAny(int[] a, int target) {
        Objects.requireNonNull(a, "array");
        int left = 0;
        int right = a.length - 1;

        while (left <= right) {
            int mid = left + (right - left) / 2;
            if (a[mid] == target) {
                return mid;
            }
            if (a[mid] < target) {
                left = mid + 1;
            } else {
                right = mid - 1;
            }
        }
        return -1;
    }

    static int lowerBound(int[] a, int target) {
        Objects.requireNonNull(a, "array");
        int left = 0;
        int right = a.length;

        while (left < right) {
            int mid = left + (right - left) / 2;
            if (a[mid] < target) {
                left = mid + 1;
            } else {
                right = mid;
            }
        }
        return left;
    }

    static int upperBound(int[] a, int target) {
        Objects.requireNonNull(a, "array");
        int left = 0;
        int right = a.length;

        while (left < right) {
            int mid = left + (right - left) / 2;
            if (a[mid] <= target) {
                left = mid + 1;
            } else {
                right = mid;
            }
        }
        return left;
    }

    static int firstIndex(int[] a, int target) {
        int i = lowerBound(a, target);
        return i < a.length && a[i] == target ? i : -1;
    }

    static int lastIndex(int[] a, int target) {
        int i = upperBound(a, target) - 1;
        return i >= 0 && a[i] == target ? i : -1;
    }

    public static void main(String[] args) {
        int[] a = {
            Integer.MIN_VALUE, -4, -4, 0,
            2, 2, 2, Integer.MAX_VALUE
        };

        System.out.println("Array: " + Arrays.toString(a));
        System.out.println("First 2: " + firstIndex(a, 2));
        System.out.println("Last 2: " + lastIndex(a, 2));
        System.out.println("Lower bound 1: " + lowerBound(a, 1));
        System.out.println("Upper bound -4: " + upperBound(a, -4));
        System.out.println("Find missing 3: " + findAny(a, 3));
        System.out.println("Lower bound MAX: "
            + lowerBound(a, Integer.MAX_VALUE));
        System.out.println("Lower bound empty: "
            + lowerBound(new int[0], 7));

        int left = 1_800_000_000;
        int right = 2_000_000_000;
        System.out.println("Unsafe midpoint: " + ((left + right) / 2));
        System.out.println("Safe midpoint: " + (left + (right - left) / 2));
    }
}
~~~

Compile and run commands:

~~~bash
javac BinarySearchBoundaries.java
java BinarySearchBoundaries
~~~

**Exact stdout:**

~~~text
Array: [-2147483648, -4, -4, 0, 2, 2, 2, 2147483647]
First 2: 4
Last 2: 6
Lower bound 1: 4
Upper bound -4: 3
Find missing 3: -1
Lower bound MAX: 7
Lower bound empty: 0
Unsafe midpoint: -247483648
Safe midpoint: 1900000000
~~~

Results to note:

- Value 2 appears at indices 4, 5, 6. **`lowerBound(a,2) = 4`** and **`upperBound(a,2) = 7`**, so the first position is 4 and the last position is \(7-1=6\).
- Value 1 is absent, yet `lowerBound(a,1) = 4` is the exact insertion position keeping the array nondecreasing.
- Values -4 sit at indices 1 and 2, so `upperBound(a,-4) = 3`.
- There is no 3; `findAny` returns -1. Never confuse the return value of `lowerBound` (an insertion point) with "found".
- An empty array has lower bound 0 and reads no elements.
- Naive midpoint calculation overflows `int`; the distance-based formula yields 1,900,000,000 accurately even with huge endpoints.
- **`Integer.MIN_VALUE`** and **`Integer.MAX_VALUE`** inside the array do not break the algorithm, because the code uses direct comparisons instead of subtracting `a[mid]-target`.

Inputs to the three search methods are assumed **sorted nondecreasingly**. The code intentionally avoids sorting or scanning the array on each call, because doing so would cost O(n) time and alter the contract of using binary search.

## 8. Proving termination and complexity

Let the length of the unresolved interval be \(d\).

**For half-open lower bound:**

- Initially \(d=right-left=n\).
- Whenever `left < right`, \(d\ge1\).
- The lower midpoint satisfies \(left\le mid<right\).
- The `left = mid+1` branch produces new \(d = right-mid-1\), strictly smaller than `d`.
- The `right = mid` branch produces new \(d = mid-left\), also strictly smaller than `d`.

Because `d` is a nonnegative integer that strictly decreases while looping, the loop must terminate. Halving roughly by two each step gives **O(log(n+1))** comparisons for `n >= 0`. Auxiliary space is **O(1)** beyond the input array; there is no recursion stack.

**For closed-interval exact match:** each iteration either returns a match or eliminates `mid` while retaining at most roughly half the candidates. If absent, `left` passes `right`; auxiliary space stays O(1) and time is O(log(n+1)).

When literature states "O(log n) complexity", it implicitly assumes `n >= 1`; writing `log(n+1)` covers empty arrays cleanly without taking `log 0`.

**On lower bound correctness:** the invariant that all positions left of `left` are `< target` and all positions from `right` to `n-1` are `>= target` holds after every update. When `left = right`, this position cleanly splits both regions, making it the first index reaching `>= target` or `n` if none exists. An analogous argument with `<=` proves upper bound.

## 9. Binary search on the answer: still maintain the invariant

Binary search is not restricted to arrays. Suppose `feasible(x)` checks whether resource level `x` meets a requirement, and feasibility is monotonic: if `x` is feasible then every `y >= x` is also feasible.

To find the **smallest feasible value** in a nonnegative integer domain `[low, high]`, when `high` is known feasible and the answer lies in this range:

~~~text
while low < high:
    mid = low + (high - low) / 2

    if feasible(mid):
        high = mid     // mid might be the answer
    else:
        low = mid + 1  // mid definitely fails

return low
~~~

This is the exact same lower-bound structure, checking `feasible(mid)` instead of reading `a[mid]`.

**Indispensable preconditions:** at least one feasible answer must exist in the range (e.g., `high` is feasible), and `feasible` must be monotonic in the chosen direction. If `high` is infeasible, the loop above can return an **infeasible** number even though every boundary update is bug-free. If `low` is negative and `high` is large positive, adjust midpoint arithmetic so the difference never overflows, as shown in Section 2.

For **finding the largest feasible value** where `feasible` forms a true region on the left and false on the right, reverse the update direction; typically use the **upper midpoint** when keeping `low = mid` to avoid infinite loops. Before coding, clarify the exact boundary type: *first true*, *last true*, *first >= target*, or *last <= target*.

## 10. Boundary-focused test suite

Apply the following cases to `lowerBound`, `upperBound`, `firstIndex`, and `lastIndex`; cross-check against a simple linear scan when needed.

| Array | Key | lowerBound | upperBound | First index | Last index |
|---|---:|---:|---:|---:|---:|
| [] | 5 | 0 | 0 | -1 | -1 |
| [3] | 3 | 0 | 1 | 0 | 0 |
| [3] | 2 | 0 | 0 | -1 | -1 |
| [3] | 4 | 1 | 1 | -1 | -1 |
| [2,2,2] | 2 | 0 | 3 | 0 | 2 |
| [1,3,5] | 0 | 0 | 0 | -1 | -1 |
| [1,3,5] | 4 | 2 | 2 | -1 | -1 |
| [1,3,5] | 9 | 3 | 3 | -1 | -1 |
| [-5,-1,0,8] | -1 | 1 | 2 | 1 | 1 |
| [MIN,0,MAX] | MAX | 2 | 3 | 2 | 2 |

In the last row, **MIN = Integer.MIN_VALUE** and **MAX = Integer.MAX_VALUE**. Huge arrays may be impractical to allocate in unit tests; still test midpoint arithmetic directly with large boundary pairs like in the Java example to catch index overflow bugs.

Beyond specific cases, verify three properties on any sorted array:

1. **0 <= lowerBound <= upperBound <= n.**
2. With \(p=lowerBound(a,x)\), all `i < p` have `a[i] < x`, and all `i >= p` have `a[i] >= x`.
3. With \(q=upperBound(a,x)\), all `i < q` have `a[i] <= x`, and all `i >= q` have `a[i] > x`.

These invariants expose subtle off-by-one mistakes even when returned indices look plausible.

## 11. Common pitfalls and how to prevent them

- **Using `(left+right)/2` for large `int` bounds:** replace with `left+(right-left)/2` when `0 <= left <= right` holds; if negative numbers with large magnitudes are possible, compute the distance in `long`.
- **Widening too late:** `(long)(right-left)` still overflows `int` before casting. Write `(long)right - (long)left`.
- **Mixing closed and half-open interval rules:** initialization, loop condition, and boundary updates must align with one convention.
- **Not discarding `mid` when `mid` is proven false:** can stall interval shrinkage and loop forever.
- **Discarding `mid` when `mid` may be the boundary answer:** e.g., using `right=mid-1` in lower bound when `a[mid]>=target` drops the first qualifying element.
- **Forgetting to guard index `n`:** `lowerBound` legitimately returns `n`, yet `a[n]` is always out of bounds.
- **Ignoring duplicates:** standard equality search does not guarantee first/last; use `lowerBound`/`upperBound` for both boundaries.
- **Computing upper midpoint with `right-left+1` in `int`:** `+1` can overflow; compute `gap` first and add `gap%2` to round up.
- **Comparing via subtraction `a[mid]-target`:** `int` subtraction can overflow; compare directly.
- **Skipping monotonicity verification of predicates:** if true/false alternate, interval-halving lacks justification.
- **Testing only large random arrays:** off-by-one bugs show up far more clearly on `n=0`, `n=1`, two elements, all-equal arrays, and keys outside the value range.
- **Right loop, wrong contract:** lower bound is an insertion point, not confirmation that the key exists; check bounds and equality explicitly.

## 12. Self-check exercises

**Exercise 1.** With `left = 1,800,000,000` and `right = 2,000,000,000`, which midpoint formula is right in Java `int`? Why?

**Answer:** `left + (right-left)/2 = 1,900,000,000`. The difference `right-left = 200,000,000` fits in `int`, whereas `left+right` exceeds `Integer.MAX_VALUE` and overflows before dividing.

**Exercise 2.** With array `[1,2,2,2,4]` and key `2`, find `lowerBound` and `upperBound`.

**Answer:** `lowerBound = 1`; `upperBound = 4`; the three positions equal to 2 are 1, 2, 3. The range of elements equal to the key is **`[lowerBound,upperBound)`**.

**Exercise 3.** In half-open lower bound, when `a[mid] >= target`, why set `right = mid` instead of `mid-1`?

**Answer:** `mid` itself may be the **first** element reaching `>= target`. Dropping `mid` risks losing the answer; setting `right=mid` keeps the candidate while still shrinking the interval.

**Exercise 4.** A loop uses `while left < right` with lower midpoint, and one branch updates only `left = mid`. What happens if `right = left+1` and that branch runs?

**Answer:** `mid = left`, neither bound changes, and the loop runs forever. Update `left=mid+1` when `mid` is excluded, or choose the upper midpoint if the variant genuinely must keep `left=mid` and its invariant allows it.

**Exercise 5.** Can `lowerBound` return `n`? May you read `a[n]` to check for the key?

**Answer:** It can return `n` when no element is `>= target`; that is the insertion point after the last element. Never read `a[n]`, because valid array indices are `0..n-1`.

**Key takeaway:** binary search safety does not lie in one midpoint formula alone, but in **all three together: overflow-free value ranges, interval invariants, and progress-guaranteeing boundary updates**. Specifying the exact answer type (exact match, lower bound, upper bound, first/last) eliminates most off-by-one bugs right at design time.