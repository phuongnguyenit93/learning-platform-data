# Finding the First and Last Occurrence

The problem of **finding the first and last occurrence** asks for the smallest and largest indices of a search value (*target*) in a sequence that may contain duplicate values. If the sequence does not contain target, we adopt the convention of returning **(-1, -1)**; if it occurs exactly once, both indices are equal.

Two situations must be distinguished:

- **Unsorted sequence:** elements equal to target can be scattered. A single **O(n) linear scan** correctly finds both the first and last positions.
- **Nondecreasing sorted sequence:** elements equal to target lie **contiguously**. We can use **two-boundary binary search**, consisting of *lower bound* and *upper bound*, to find them in **O(log n)** time and **O(1)** auxiliary space.

The algorithms below use **0-based** indexing, like Java arrays, and determine **positions within the sequence being searched**. If you re-sort an unordered sequence, positions in the new sequence are no longer the original positions.

## 1. Definitions and examples

Given an array `a` with `n` elements, we want:

- `first = min {i | 0 <= i < n and a[i] == target}`.
- `last = max {i | 0 <= i < n and a[i] == target}`.
- If no matching index exists: `first = last = -1`.

**Unsorted sequence:**

```text
index:   0  1  2  3  4  5
a:      [5, 2, 5, 3, 5, 2]

target 5: first=0, last=4
target 2: first=1, last=5
target 7: first=-1, last=-1
```

Note that for target 5, elements at indices 0, 2, 4 are 5, yet 2 and 3 lie in between. Therefore you **cannot** count occurrences as `last - first + 1` in an unsorted sequence.

**Nondecreasing sorted sequence:**

```text
index:   0   1   2   3  4  5  6  7  8
a:      [-5, -2, -2, -2, 0, 0, 3, 7, 7]

target -2: first=1, last=3, 3 occurrences
target  0: first=4, last=5, 2 occurrences
target  4: first=-1, last=-1
target  7: first=7, last=8, 2 occurrences
```

Because equal elements in an ordered sequence form a contiguous block, when target exists, **the number of occurrences equals `last - first + 1`**.

## 2. Finding first/last in an unsorted sequence

A single left-to-right scan suffices:

1. Set `first=-1`, `last=-1`.
2. For each index `i`, if `a[i] == target`:
   - If `first` is still `-1`, set `first=i` because this is the first encounter.
   - Always set `last=i` because it is the latest encounter so far.
3. Return the pair of results after inspecting the entire array.

Illustrative Java method snippet (full program in Section 7):

```java
static int[] findLinear(int[] a, int target) {
    int first = -1;
    int last = -1;
    for (int i = 0; i < a.length; i++) {
        if (a[i] == target) {
            if (first == -1) {
                first = i;
            }
            last = i;
        }
    }
    return new int[]{first, last};
}
```

**Correctness proof via invariant:** After processing the prefix from 0 through i, if target has not appeared then both variables are -1. If target has appeared, `first` is the smallest index in the prefix equal to target and `last` is the largest such index. A new element can only append an occurrence at the **end of the prefix**, so updating `last` is valid while `first` is preserved from the first encounter. After scanning all n elements, these are the first and last indices for the whole array.

**Cost:** There are n checks, each O(1), so total time is **O(n)** and auxiliary space is **O(1)**. If only the first position is asked, we can stop after the first encounter. However, when asked for the **last position**, we must continue scanning to the end because copies may appear in the remainder.

An alternative is scanning from the left for `first` and from the right for `last`. That approach is still O(n), and may stop earlier on some inputs, though a single scan is cleaner when both results are needed.

## 3. Sorted sequence: reducing to two boundary-search problems

For an array sorted **nondecreasingly** (duplicates allowed), instead of finding an arbitrary index equal to target, we find:

- **`lowerBound(a, target)`:** the **first** index where `a[i] >= target`.
- **`upperBound(a, target)`:** the **first** index where `a[i] > target`.

If no element qualifies, both functions can return **n** — the position past the end, **not a valid array index**. Both bounds always lie in **[0,n]**.

Example with array `[-5,-2,-2,-2,0,0,3,7,7]`, where n=9:

| Target | lowerBound | upperBound | Conclusion |
| --- | ---: | ---: | --- |
| -2 | 1 | 4 | Occurrences at 1, 2, 3 |
| 0 | 4 | 6 | Occurrences at 4, 5 |
| 4 | 7 | 7 | 4 is absent; this is the insertion position before 7 |
| 7 | 7 | 9 | Occurrences at 7, 8 |
| 10 | 9 | 9 | Past the end of the array |
| -10 | 0 | 0 | Before the first element |

If `lowerBound < upperBound`, the indices equal to target form the **half-open interval `[lowerBound, upperBound)`**. Thus `first = lowerBound`, `last = upperBound - 1`, and the occurrence count is `upperBound - lowerBound`. When the result is empty, both bounds are equal; never confuse an insertion boundary with an actual occurrence.

### Why are two bounds sufficient for finding first/last?

In a nondecreasing sequence, all elements smaller than target precede elements equal to target, and all elements larger than target follow that group. Lower bound is the boundary between "less than" and "not less than"; upper bound is the boundary between "not greater than" and "greater than". The intersection between the two boundaries is precisely the group of elements **equal to target**.

## 4. Finding lower bound with binary search

Use two variables `left=0` and `right=n`, representing the **half-open search interval [left, right)**.

```java
static int lowerBound(int[] a, int target) {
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
```

In each iteration:

- If `a[mid] < target`, since the array is sorted, all indices up through mid are too small. Discard mid via `left=mid+1`.
- If `a[mid] >= target`, mid **could be the first boundary**, so keep mid and discard the right side via `right=mid`.
- When left=right, the search interval has no elements left; `left` is the desired boundary.

**Loop invariant:**

1. Indices `i < left` have `a[i] < target`.
2. Indices `i >= right` have `a[i] >= target`.
3. The first boundary with value >= target lies in the **candidate boundary segment [left,right]**, including the result n.

At initialization, both excluded regions are empty, so the invariant holds. Both update branches discard only elements that cannot be the result by array order. When left=right, all positions before left are smaller than target, while all positions from left onward are at least target, so left is the first qualifying position.

**Termination proof:** The quantity `right-left` is nonnegative and strictly decreases each iteration because `left<right` always implies `left<=mid<right`. The left branch moves `left` past `mid`; the right branch sets `right` to `mid` which is smaller than the old `right`. A nonnegative integer cannot decrease forever.

With target=-2, n=9:

```text
left right mid a[mid]  update
  0    9    4      0   right=4
  0    4    2     -2   right=2
  0    2    1     -2   right=1
  0    1    0     -5   left=1

lowerBound(-2) = 1
```

Choosing the exact condition **`a[mid] < target`** is central. Changing it to `<=` would skip past elements equal to target and find the boundary *after* the equal group.

## 5. Finding upper bound with binary search

Upper bound differs in just one condition: finding the **first element greater than target**.

```java
static int upperBound(int[] a, int target) {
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
```

If `a[mid] <= target`, then mid and everything before it cannot be the first element **greater than target**; set `left=mid+1`. If `a[mid] > target`, keep mid via `right=mid`.

The corresponding invariant is: every `i < left` satisfies `a[i] <= target`, and every `i >= right` satisfies `a[i] > target`. Upon termination, `left` is the first boundary of values greater than target, or `n` if none exist.

Example target=-2:

```text
left=0, right=9, mid=4, a[mid]= 0: right=4
left=0, right=4, mid=2, a[mid]=-2: left=3
left=3, right=4, mid=3, a[mid]=-2: left=4
upperBound(-2) = 4
last = 4 - 1 = 3
```

### Combining bounds and handling not found

For a nondecreasing sequence:

```java
int first = lowerBound(a, target);
if (first == a.length || a[first] != target) {
    return new IndexRange(-1, -1);
}
int afterLast = upperBound(a, target);
return new IndexRange(first, afterLast - 1);
```

The snippet above is **part of a method** in the full program below, not standalone code. Checking `first == a.length` **before** `a[first]` is critical: Java evaluates `||` with short-circuiting; if `first=n`, the array is never accessed at index n.

To find only the **first occurrence**, use lower bound and verify equality. To find only the **last occurrence**, call upper bound and check `p>0 && a[p-1]==target`; if true, `last=p−1`, otherwise `last=−1`. To merely **count occurrences** in a sorted sequence, compute `upperBound − lowerBound`, which equals 0 when target is absent.

## 6. Correctness, termination, and complexity

**Partial correctness:** The lower bound invariant ensures the result is the first boundary with an element not less than target. The upper bound invariant ensures the result is the first boundary with an element greater than target. Sortedness forces the group equal to target to lie strictly between those two boundaries. Verifying the element at lower bound prevents mistaking an insertion point for an occurrence.

**Termination:** Each binary search loop shrinks the candidate segment `right-left`. After finitely many iterations, `left=right`. Since every step strictly reduces the segment and in practice halves it roughly by two, the loop cannot run forever.

**Cost:** One binary search eliminates about half the candidate indices, taking O(log n) iterations for n≥1, each O(1). Two consecutive searches are still **O(log n) + O(log n) = O(log n)** time; auxiliary space is O(1) since only a few integer variables are used. When n=0, both loops execute 0 iterations (O(1)); this can be written uniformly as O(log(n+1)+1).

| Data condition and requirement | Method | Time/query | Auxiliary space |
| --- | --- | --- | --- |
| Unsorted, need first and last | Linear scan | O(n) | O(1) |
| Sorted, need only first | lowerBound + verification | O(log n) | O(1) |
| Sorted, need only last | upperBound + verification | O(log n) | O(1) |
| Sorted, need both | lowerBound + upperBound | O(log n) | O(1) |
| Sorted, need only occurrence count | upperBound − lowerBound | O(log n) | O(1) |

**Precondition is essential:** The binary search code **does not check whether the array is sorted**. Running an O(n) order check before *every* query prevents total time from staying O(log n). In real applications, ensure data is ordered beforehand, or validate/sort **once** and account for that cost separately.

If an array is unsorted and we **sort it**, the first/last positions in the sorted array do not reflect original positions. If positions in the original sequence are required, use a linear scan or store *(value, original index)* pairs and select the appropriate original indices during queries.

## 7. Complete Java 17+ program

The following program uses `record IndexRange` to return a pair of indices. `record` is available in Java 17 and provides `IndexRange[first=..., last=...]` formatting. The binary search versions require a **nondecreasing sorted array** and avoid subtracting two values to compare (preventing overflow with `Integer.MIN_VALUE`/`MAX_VALUE`).

Save to file **`FirstLastOccurrence.java`**:

```java
import java.util.Objects;

public class FirstLastOccurrence {
    record IndexRange(int first, int last) {}

    static IndexRange findLinear(int[] a, int target) {
        Objects.requireNonNull(a, "array must not be null");
        int first = -1;
        int last = -1;
        for (int i = 0; i < a.length; i++) {
            if (a[i] == target) {
                if (first == -1) {
                    first = i;
                }
                last = i;
            }
        }
        return new IndexRange(first, last);
    }

    // Requires a to be sorted nondecreasingly.
    static int lowerBound(int[] a, int target) {
        Objects.requireNonNull(a, "array must not be null");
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

    // Requires a to be sorted nondecreasingly.
    static int upperBound(int[] a, int target) {
        Objects.requireNonNull(a, "array must not be null");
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

    static IndexRange findSorted(int[] a, int target) {
        Objects.requireNonNull(a, "array must not be null");
        int first = lowerBound(a, target);
        if (first == a.length || a[first] != target) {
            return new IndexRange(-1, -1);
        }
        int afterLast = upperBound(a, target);
        return new IndexRange(first, afterLast - 1);
    }

    static int countSorted(int[] a, int target) {
        Objects.requireNonNull(a, "array must not be null");
        return upperBound(a, target) - lowerBound(a, target);
    }

    public static void main(String[] args) {
        int[] unsorted = {5, 2, 5, 3, 5, 2};
        int[] sorted = {-5, -2, -2, -2, 0, 0, 3, 7, 7};

        System.out.println("unsorted 5: " + findLinear(unsorted, 5));
        System.out.println("unsorted 2: " + findLinear(unsorted, 2));
        System.out.println("unsorted 7: " + findLinear(unsorted, 7));

        System.out.println("sorted -2: " + findSorted(sorted, -2));
        System.out.println("sorted 0: " + findSorted(sorted, 0));
        System.out.println("sorted 4: " + findSorted(sorted, 4));
        System.out.println("sorted 7: " + findSorted(sorted, 7));
        System.out.println("count -2: " + countSorted(sorted, -2));
        System.out.println("lowerBound(4): " + lowerBound(sorted, 4));
        System.out.println("upperBound(4): " + upperBound(sorted, 4));

        System.out.println("empty: " + findSorted(new int[0], 2));
        System.out.println("all equal: "
                + findSorted(new int[]{5, 5, 5, 5}, 5));
        System.out.println("single hit: " + findSorted(new int[]{9}, 9));
        System.out.println("single miss: " + findSorted(new int[]{9}, 8));

        int[] extreme = {
            Integer.MIN_VALUE, Integer.MIN_VALUE, 0, Integer.MAX_VALUE
        };
        System.out.println("min int: "
                + findSorted(extreme, Integer.MIN_VALUE));
        System.out.println("max int: "
                + findSorted(extreme, Integer.MAX_VALUE));
    }
}
```

Compile and run:

```bash
javac FirstLastOccurrence.java
java FirstLastOccurrence
```

Exact stdout:

```text
unsorted 5: IndexRange[first=0, last=4]
unsorted 2: IndexRange[first=1, last=5]
unsorted 7: IndexRange[first=-1, last=-1]
sorted -2: IndexRange[first=1, last=3]
sorted 0: IndexRange[first=4, last=5]
sorted 4: IndexRange[first=-1, last=-1]
sorted 7: IndexRange[first=7, last=8]
count -2: 3
lowerBound(4): 7
upperBound(4): 7
empty: IndexRange[first=-1, last=-1]
all equal: IndexRange[first=0, last=3]
single hit: IndexRange[first=0, last=0]
single miss: IndexRange[first=-1, last=-1]
min int: IndexRange[first=0, last=1]
max int: IndexRange[first=3, last=3]
```

**Explanation:** In the unsorted array, 5 appears at 0, 2, 4, so first=0, last=4. In the ordered array, -2 sits at 1, 2, 3, so the occurrence count is 3. Value 4 is absent, though both `lowerBound` and `upperBound` return insertion position 7. The empty array returns `(-1,-1)` without out-of-bounds access. When all elements equal target, the pair is `(0,3)`; a single element gives `(0,0)`. Extreme `int` values are handled via direct comparison without subtraction.

## 8. Boundary cases and logic traps

| Input | Expected result | Reason |
| --- | --- | --- |
| Empty array, any target | (-1, -1) | No elements exist |
| Single element equal to target | (0, 0) | Both first and last |
| Single element not equal to target | (-1, -1) | Not found |
| All elements equal to target | (0, n−1) when n>0 | Equal group spans the whole sequence |
| Target smaller than all elements | (-1,-1) | Both bounds equal 0 |
| Target larger than all elements | (-1,-1) | Both bounds equal n |
| Target between two distinct values | (-1,-1) | Both bounds coincide at the insertion point |
| Target at start or end of array | Boundary 0 or n−1 | Must handle boundary elements properly |
| Null array | Example program throws NullPointerException | Parameter check with `Objects.requireNonNull` |
| Descending sequence, code written for ascending | No guarantee of correctness | Must reverse comparisons for actual order |

**Mistake 1: returning immediately when `a[mid] == target`.** Standard binary search can return an arbitrary occurrence; it does not guarantee first or last. For first, upon seeing equality you must keep shifting the boundary leftward; for last, keep shifting rightward. The lower/upper bound technique standardizes this idea.

**Mistake 2: confusing `>=` with `>`.** `lowerBound` finds the first `>= target`, while `upperBound` finds the first `> target`. Differing by a single equality sign produces completely different results on duplicate groups.

**Mistake 3: confusing insertion position with occurrence position.** On `[1,3,5]` and target=4, `lowerBound=upperBound=2` yet `a[2]=5`. Therefore check `a[first] == target` before returning an index pair.

**Mistake 4: overflow or out-of-bounds access.** `(left+right)/2` can overflow `int` if the sum is very large; use `left+(right-left)/2`. When `lowerBound=n`, `a[n]` is invalid; check `first==n` before accessing. Also avoid comparing two `int` values via subtraction `a[mid]-target`, because the difference can overflow.

**Mistake 5: loop failing to shrink.** With `while (left < right)`, the branch excluding mid on the left must set `left=mid+1`, while the branch retaining mid must set `right=mid`. Setting `left=mid` when `right=left+1` leaves `mid` equal to `left`, preventing loop progress.

**Mistake 6: changing the interval model without updating the code.** Here `right` starts at `n` using **[left,right)**. A variant with `right=n-1` and `while(left<=right)` is a closed interval; it requires a different proof and updates. Never mix halves of the two models arbitrarily.

**Mistake 7: using binary search when the array is unsorted.** Discarding half the array relies on the sortedness assumption. For unsorted sequences, use a scan or another properly maintained search structure.

**Mistake 8: counting with `last-first+1` on an arbitrary sequence.** That formula is valid only when every element between `first` and `last` equals target, which is guaranteed by a sequence sorted under the same comparison key.

**Mistake 9: not specifying 0-based vs. 1-based indexing.** Java uses 0-based indexing. If a problem requires 1-based numbering, shift only valid indices by adding 1; do not turn -1 into 0.

**Mistake 10: sorting and then claiming original indices were found.** Sorting changes element positions. If first/last positions in the original sequence are required, scan the original or maintain a mapping back to original indices.

### Descending sequences and other data types

For a sequence sorted **nonincreasingly** (descending allowing duplicates), invert the comparison logic: the left boundary of the group equal to target is the first element `<= target`, and the boundary past the end is the first element `< target`. Do not reuse the two ascending functions directly.

For lists of objects, similar boundaries apply when sorted by the same comparator and defining "equal to target" under the same key. For Java `String`, clarify whether you are searching for a character, a substring, or a `String` element in a list: these are different problems. When searching for a character position in a Java string, `char` indices count UTF-16 code units, which do not always align with Unicode code point indices.

**Java API:** `Arrays.binarySearch` can return **an** index found when duplicates exist, without promising first or last. If both boundary positions are required, implement them directly or use an API with explicit lower/upper bound guarantees.

## 9. Exercises with solutions

**Exercise 1.** Given the ordered array `[1,2,2,2,4,5,5]` and target=2. Find `lowerBound`, `upperBound`, `first`, `last`, and occurrence count.

**Solution:** `lowerBound=1`, `upperBound=4`, `first=1`, `last=3`, occurrence count=3.

**Exercise 2.** On the same array, target=3. Why can we not return `first=4`?

**Solution:** `lowerBound=4`, `upperBound=4`, yet `a[4]=4` differs from target=3. Position 4 is an insertion position, so the result must be `(-1,-1)`.

**Exercise 3.** Unsorted sequence `[8,1,8,2,8,3]`, target=8. What are `first` and `last`? Can `last−first+1` be used to count?

**Solution:** `first=0`, `last=4`; there are three positions equal to 8, namely 0, 2, 4. The difference `last−first+1=5` is **not the occurrence count** because the sequence is unordered.

**Exercise 4.** Given the ordered array `[4,4,4,4]`, target=4, determine both bounds.

**Solution:** `lowerBound=0`, `upperBound=4`, `first=0`, `last=3`, `count=4`.

**Exercise 5.** Find only `last` using `upperBound`. Write the existence verification condition.

**Solution:** Let `p=upperBound(a,target)`; if `p>0 && a[p-1]==target` then `last=p-1`, otherwise `last=-1`. If `p=0`, do not access `a[-1]`.

**Exercise 6.** Does running binary search twice increase time complexity from O(log n) to O(n)?

**Solution:** No. Two O(log n) runs added together remain O(log n), increasing only the constant factor; each run halves the search interval by roughly a factor of 2.

**Exercise 7.** For ordered array `[-5,-2,-2,-2,0,0,3,7,7]`, what are `lowerBound(10)` and `upperBound(-10)`?

**Solution:** `lowerBound(10)=9`, because all elements are less than 10; `upperBound(-10)=0`, because the first element is already greater than -10.

**Exercise 8.** Why should you not find `first` with `Arrays.binarySearch` and assume the result is the first occurrence?

**Solution:** With multiple copies of target, `binarySearch` makes no guarantee to return the earliest copy. To guarantee the right result, search for the first boundary with binary search or scan as required.

## Key takeaways

- **Unsorted:** linear scan to get first/last, O(n) time.
- **Sorted nondecreasing:** `lowerBound` is the first index with value **≥ target**, `upperBound` is the first index with value **> target**.
- If target exists, **first=lowerBound, last=upperBound−1**, and occurrence count equals **upperBound−lowerBound**. If absent, return **(-1,-1)**.
- Both boundary functions return a number in **[0,n]**; never access `a[n]`. Confirm existence before returning a position.
- Correctness proof rests on **array sortedness**, the invariant of the two excluded regions, and decreasing search-interval length on each step. Two binary searches still take **O(log n)** time and **O(1)** auxiliary space.