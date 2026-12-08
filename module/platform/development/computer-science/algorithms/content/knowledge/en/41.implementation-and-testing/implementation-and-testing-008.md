# Testing Empty, Minimum, Maximum, and Duplicate Cases

## 1. Goal of Boundary Testing

An algorithm can pass hundreds of random inputs and still fail on an **empty array**, a **single element**, **values at numeric-type limits**, **lengths hitting Nmax**, or **many elements sharing the same key**. These are the transition points for loop conditions, array indices, comparisons, and occurrence counts.

**Boundary-value testing** hunts bugs at thresholds capable of altering behavior. **Equivalence partitioning** splits the input domain into groups sharing similar characteristics; we pick representatives and specifically test values right at the edges. Both techniques must work together rather than merely throwing in more random numbers.

This lesson uses algorithms on **int arrays sorted in nondecreasing order** to illustrate:

- `lowerBound(A,x)`: first index with A[i]≥x; returns n if none exists.
- `upperBound(A,x)`: first index with A[i]>x; returns n if none exists.
- `countEqual(A,x)`: number of occurrences of x, equal to `upperBound−lowerBound`.
- `uniqueSorted(A)`: distinct keys in ascending order.
- `intersectDistinct(A,B)`: set intersection of two sorted arrays without duplicates.

The Java 17 examples require no libraries outside the JDK. The test suite uses an oracle from a different algorithm, exhaustive enumeration of small arrays, fixed-seed random tests, null/unsorted contract checks, and an n=200,000 stress test.

## 2. Boundary Axes Must Be Separated

There are at least four independent axes:

**Empty:** element count n=0. A valid empty array `new int[0]` can differ completely from `null`; never conflate the two in test design.

**Minimum size:** typically n=1 or n=2 if empty is disallowed; conditions like `i+1<n`, range [0,n), first, and last become special.

**Maximum size:** n=Nmax per problem constraints, stressing complexity, memory, stack, and runtime. Nmax is not necessarily 200,000 or `Integer.MAX_VALUE`.

**Values and multiplicity:** `Integer.MIN_VALUE`/`Integer.MAX_VALUE` test comparison overflow; negative values, 0, and heavy duplicates test set/bag semantics and pointer advancement.

A case of n=200,000 filled with 0s tests scale without testing value extremes. A case holding two MIN/MAX keys tests value extremes without testing scale. You need both.

## 3. Valid and Invalid Contracts

Before asserting any output, specify the input contract:

| Property | Example Contract | Expected |
|---|---|---|
| Data | Nondecreasing `int` array | Duplicates allowed |
| Empty array | Valid | Bound 0; unique and intersection return [] |
| Null | Invalid | `NullPointerException` |
| Unsorted input | Precondition violation | Dedicated validator rejects |
| Searching for absent x | Valid | Returns insertion point, never reads A[n] |
| Intersection output type | Distinct set | Each shared key appears once |
| Side effects | Function does not mutate input | Input after call matches before |
| Index bounds | Result domain [0,n] | n can be a valid answer |
| Test failure | `AssertionError` or expected exception | Never print PASS when a test fails |

An O(log n) binary search function may **assume sortedness** to avoid an O(n) scan on every lookup. For untrusted external inputs, call a standalone O(n) `requireSorted` step once before running queries.

In other APIs, n=0 may be invalid. There, tests for n=0 must verify **proper error reporting** rather than forcing every API to accept empty inputs.

## 4. Empty Arrays, Null, and Singletons

In Java:

```java
int[] empty = new int[0]; // length 0
int[] missing = null;     // no array
```

An API returning a collection of values can return [] on empty input, whereas `min(empty)` needs an explicit policy since no minimum exists. A graph query API cannot allow start=0 as a valid vertex on a zero-vertex graph.

For lower/upper bound, the `while` loop checks `lo<hi` with `hi=n`. When n=0, the condition is immediately false and returns 0 safely. For n=1 and A=[5]:

| Target | Lower | Upper |
|---:|---:|---:|
| 4 | 0 | 0 |
| 5 | 0 | 1 |
| 6 | 1 | 1 |

Testing n=1 only with x=5 misses bugs when queries fall left or right of the lone element. Testing only n=0 misses midpoint bugs on n=1. Both are needed.

**Basic bug to catch:**

```java
int first = a[0];         // fails if n=0
int last = a[a.length-1]; // fails if n=0
```

The right fix depends on the contract: return empty, use `Optional`, or throw an exception — no single sentinel 0 fits every problem.

## 5. Index Boundaries and Half-Open Ranges

In an n-element array, element accesses span indices 0 through n−1. A half-open interval [l,r) satisfies **0≤l≤r≤n**:

- [0,0), [n,n): valid empty ranges.
- [0,n): full array.
- [n−1,n): last element when n>0.
- [−1,0), [0,n+1), [3,2): invalid.

When a function returns an **insertion point** in [0,n], n is valid as an insertion point yet must never index `A[n]`. Off-by-one bugs commonly stem from confusing [l,r] with [l,r) or writing `i<=n` in an element loop.

When checking solutions, assert **exact expected indices**; checking merely whether the value at the returned index equals target is insufficient because `lowerBound` requires **the first index**.

## 6. Minimum/Maximum Values and Overflow

In Java, `int` spans −2³¹ to 2³¹−1. Many comparators fail when subtracting:

```java
int wrong = a - b;              // can overflow
int order = Integer.compare(a,b);
```

For example, `a=Integer.MIN_VALUE`, `b=Integer.MAX_VALUE`: subtraction overflows and flips sign. Small-number tests miss this.

Similarly, avoid midpoint `(lo+hi)/2` where `lo+hi` can exceed `int`:

```java
int mid = lo + (hi - lo) / 2;
```

With 0≤lo≤hi≤n, this avoids adding two large indices directly.

When summing multiple `int` values, widen to `long` **before adding**, not after:

```java
long sum = 0L;
for (int value : a) sum += value;
long pair = (long) a[0] + a[1];
```

`long pair=a[0]+a[1]` still adds in `int` before widening. Extreme-value tests expose this distinction.

### 6.1. Two Independent Upper Bounds

**Large size** uncovers O(n²), OOM, stack overflow, and output-size issues. **Large values** uncover arithmetic overflow and sentinel collisions. Include both long duplicate-heavy arrays and tiny arrays containing MIN/MAX. Do not attempt to allocate arrays exceeding system resources merely to prove machine limits; test Nmax validation at the API boundary separately.

## 7. Duplicates: Sets, Bags, Stability, and Order

A key can appear 0, 1, 2, or many times. Depending on the operator:

- Set: [2,2,2] has one distinct key 2.
- Multiset/bag: [2,2,2] has three occurrences.
- Arbitrary binary search: in [1,2,2,2,5], indices 1, 2, 3 all hold 2; yet **`lowerBound` must return 1** and `upperBound` must return 4.
- Sorting stability: when records share a key with distinct payloads/IDs, preserving original relative order may be required.
- Inner join: two left occurrences and three right occurrences yield **six pairs**; distinct intersection emits the key once.

Representative duplicate test shapes:

```text
[]                   empty
[7]                  single element
[7,7]                two equal values
[7,7,7,7]            all equal
[1,1,2,3]            duplicates at start
[1,2,3,3]            duplicates at end
[1,2,2,3,3,4]        multiple duplicate groups
[MIN,MIN,0,MAX,MAX]  duplicates at int extremes
```

One classic two-pointer bug fails to advance an index on equal heads, causing an infinite loop; another advances one pointer yet emits duplicates violating a distinct contract.

## 8. Binary Search with `lowerBound` and `upperBound`

Given nondecreasing A:

- `lowerBound(A,x)`: smallest i with A[i]≥x, or n if none.
- `upperBound(A,x)`: smallest i with A[i]>x, or n if none.
- `countEqual(A,x)=upperBound−lowerBound`.

`lowerBound` pseudocode:

```text
lo=0; hi=n
while lo<hi:
    mid=lo+(hi-lo)/2
    if A[mid]<x: lo=mid+1
    else:        hi=mid
return lo
```

`upperBound` changes the condition to `A[mid]<=x`. In particular, if all elements are smaller than target, both `lower` and `upper` return n.

**`lowerBound` invariant:** every index j<lo has A[j]<x; every j≥hi has A[j]≥x. When A[mid]<x, the entire prefix through `mid` is <x so `lo=mid+1` holds. When A[mid]≥x, the entire suffix from `mid` onward is ≥x so `hi=mid` holds. The interval shrinks every step; at `lo=hi` we get the first index ≥x.

**Complexity:** time O(log(n+1)), space O(1). The function does not scan O(n) to verify sortedness on every query, as that would violate the O(log n) promise.

### 8.1. Concrete Boundary Matrix

With A=[1,2,2,2,5], test x=0,1,2,3,5,6:

| x | lower | upper | count |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 1 | 0 | 1 | 1 |
| 2 | 1 | 4 | 3 |
| 3 | 4 | 4 | 0 |
| 5 | 4 | 5 | 1 |
| 6 | 5 | 5 | 0 |

Testing only targets present in the array while skipping 0, 3, 6 misses insertion-point bugs.

## 9. Deduplicating a Sorted Sequence

Because equal values are adjacent, `distinct` runs in a single scan:

```text
output=[]
for value in A:
    if output empty or output.last!=value:
        output.append(value)
return output
```

**Invariant:** after prefix A[0..i), `output` contains the exact distinct values of the prefix in strictly increasing order without repeats. If the next value equals the last output value, skipping is right; otherwise, append a new distinct value.

Time O(n), output space O(d) where d is distinct key count. Empty yields []; singleton stays unchanged; all-equal yields a one-element array.

Three key properties:

1. **Idempotence:** D(D(A))=D(A).
2. **Conservation of values:** the value set of D(A) equals that of A.
3. **Strict order:** adjacent elements in D(A) are strictly increasing.

If the contract forbids mutating input, tests must clone beforehand and compare afterward.

## 10. Distinct Intersection of Two Sorted Sequences

Keep pointer i in A and j in B. When A[i]<B[j], A[i] cannot appear in the unread tail of B since all remaining values there are ≥B[j]; advance i. When A[i]>B[j], advance j. When equal, it is a shared key: append only if different from the last emitted value, then advance both i and j.

```text
i=0; j=0; output=[]
while i<len(A) and j<len(B):
    if A[i]<B[j]: i++
    else if A[i]>B[j]: j++
    else:
        if output empty or output.last!=A[i]:
            output.append(A[i])
        i++;j++
return output
```

Every iteration advances at least one pointer, terminating in O(n+m) steps. Output has at most min(n,m) elements in strictly increasing order.

**Correctness proof:** invariant: every key smaller than `min(headA,headB)` has been decided accurately. When a<b, no match for `a` exists further in B; when equal, the key belongs to both sets. Duplicate suppression checks the last output element, emitting each shared key once.

**Warning:** this is intersection under **set semantics**. For `INTERSECT ALL`, the multiplicity of x is `min(countA(x),countB(x))`, not one.

## 11. Independent Oracles

A test must never reuse **the function under test** to compute expected outputs. If both calls share the same bug, the comparison can pass despite being wrong.

Oracles in the Java program:

- `LowerBound`: linear scan from the start for the first position ≥x.
- `UpperBound`: linear scan from the start for the first position >x.
- `Count`: direct loop counting every occurrence.
- `Unique`: insert values into `TreeSet<Integer>` and emit in sorted order.
- `Intersection`: two `TreeSet`s with `retainAll`, completely independent of two pointers.
- No mutation: clone inputs and verify `Arrays.equals` after execution.

These oracles may run in O(n) or O(n log n); that is appropriate in tests where datasets are small and independent logic matters more than oracle speed.

### 11.1. Metamorphic Testing

Beyond oracles, verify relationships between inputs and outputs:

- D(D(A))=D(A) (idempotence).
- I(A,B)=I(B,A) (commutativity).
- I(A,A)=D(A).
- I(A,[])=[].
- `LowerBound≤UpperBound` and both lie in [0,n].
- Inserting another occurrence of an existing key leaves `distinct` unchanged while increasing that key's `count` by 1.
- Shifting all values and target by the same constant without overflow leaves bound positions unchanged.

**Metamorphic** properties broaden coverage, though they do not replace independent oracles or concrete expected-value cases.

## 12. Exhaustive Small-Domain Testing

Pick domain `{−1,0,1}`. There are 3ⁿ raw arrays of length n. Over n=0..6, the total is:

**1+3+9+27+81+243+729 = 1,093 arrays**.

Generate each sequence in base 3, sort it, then test lower/upper bounds, counts, and unique. Even though distinct raw sequences sort to identical sorted arrays, that does not harm coverage.

For two-array intersection, use lengths 0..4 to keep runtime moderate. Array count is:

**1+3+9+27+81=121**.

Testing every pair yields **121²=14,641 pairs**. Each pair checks the `TreeSet` oracle, commutativity, self-intersection, and input immutability.

**Why not exhaustively test up to n=100?** Because counts grow as 3ⁿ; use exhaustive testing on small sizes to catch subtle patterns, then pair with random and stress tests at larger scales.

## 13. Seeded Random Testing

The program generates **4,000 array pairs**, each of length 0..80. Values are drawn from a domain weighted with negatives, repeated zeros, ±1, and `Integer.MIN_VALUE`/`MAX_VALUE`. After `Arrays.sort`, inputs satisfy the sorted precondition.

`Random(542L)` guarantees re-running the same code and seed reproduces the exact test sequence. Save any random failure as a **regression test** recording seed, trial index, and concrete input. Shrink failing arrays by removing unnecessary elements or reducing value magnitudes until a minimal counterexample remains.

4,000 passing cases do not prove all inputs work. Bug-finding power depends on generator design; never sample only distinct positive numbers while missing duplicates, negatives, and extremes.

## 14. Large-Input Stress Testing

The demo uses n=200,000, consisting of 100,000 `MIN`s, 99,999 `0`s, and one `MAX`. Expected:

```text
lowerBound(MIN)=0
upperBound(MIN)=100000
lowerBound(0)=100000
upperBound(0)=199999
countEqual(MAX)=1
uniqueSorted length=3
```

This simultaneously exercises large scale, massive duplicate runs, and both extreme `int` values. Note that n=200,000 is an **illustrative stress size**, not a universal limit for all problems or Java.

To validate performance properly, measure exponentially increasing sizes within CPU/RAM budgets, warm up the JVM, separate oracle time from algorithm time, monitor memory/GC, and compare against O(log n), O(n), O(n+m) bounds rather than a single timing measurement.

## 15. Contract Violations and Validation

A low-level API can rely on a sorted precondition for O(log n) binary search. To guard untrusted file/HTTP inputs, invoke `requireSorted` in O(n) **once** prior to a batch of queries.

- Null: `Objects.requireNonNull` throws `NullPointerException`.
- Empty: valid input for these sample algorithms.
- Decreasing pair: `requireSorted` throws `IllegalArgumentException`.
- Out-of-range indices: element-access APIs must check and reject.
- Sizes exceeding Nmax: validate before huge allocations.

Never claim a binary search is O(log n) if it secretly scans the entire array in O(n) on every query. Nor should you assert expectations on invalid inputs that a low-level function explicitly **does not** promise to check.

### 15.1. Java `assert` Can Be Disabled

Java's `assert expression;` is skipped by default unless `-ea` is enabled. The program at the end uses a `check` helper throwing `AssertionError` directly, running reliably via `java EdgeCaseAlgorithmTests` without extra JVM flags.

## 16. Complexity and Testing Strategy

| Operation | Time | Extra Memory |
|---|---|---|
| `lowerBound` / `upperBound` | O(log(n+1)) | O(1) |
| `countEqual` | O(log(n+1)) | O(1) |
| `uniqueSorted` | O(n) | O(d) output |
| `intersectDistinct` | O(n+m) | O(min(n,m)) output |
| `requireSorted` | O(n) | O(1) |
| Linear scan oracle | O(n) per query | O(1) |
| `TreeSet` oracle | O(n log n) overall | O(d) |
| Small exhaustive | Proportional to pattern count | Small inputs |
| Stress | Per algorithm under test | Within RAM budget |

Never treat PASS counts or line coverage as absolute proof of correctness. Combine invariants, oracles, boundary cases, exception checks, and load tests.

## 17. Regression Fixtures Worth Keeping

| Code | Input | Expected |
|---|---|---|
| E0 | `lowerBound([],7)` | 0 |
| E1 | `uniqueSorted([])` | [] |
| E2 | `I([],[1,2])` | [] |
| S0 | `lowerBound([5],4)` | 0 |
| S1 | `lowerBound([5],5)` | 0 |
| S2 | `lowerBound([5],6)` | 1 |
| D0 | `countEqual([2,2,2],2)` | 3 |
| D1 | `uniqueSorted([2,2,2])` | [2] |
| D2 | `I([1,1,2,3,3],[1,2,2,3])` | [1,2,3] |
| V0 | `lowerBound([MIN,MAX],MIN)` | 0 |
| V1 | `upperBound([MIN,MAX],MAX)` | 2 |
| N0 | `lowerBound([1,3,5],4)` | 2 |
| N1 | `lowerBound([1,3,5],6)` | 3 |
| C0 | `requireSorted([2,1])` | `IllegalArgumentException` |
| C1 | `lowerBound(null,0)` | `NullPointerException` |
| L0 | Length 200,000 input | Bounds & distinct per Sec. 14 |

Whenever a test catches a real bug, never delete it after fixing; preserve it as a permanent regression fixture.

## 18. Self-Running Java 17 Suite: Boundary Data Testing

Save the file `EdgeCaseAlgorithmTests.java` below. The program uses `check` and `same` to throw `AssertionError` directly on failure, so it **does not depend on Java's `-ea` flag**. Oracles deliberately use algorithms distinct from the code under test.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.Random;
import java.util.TreeSet;

public final class EdgeCaseAlgorithmTests {
    private EdgeCaseAlgorithmTests() {}

    // Precondition: sorted ascending (duplicates allowed).
    static int lowerBound(int[] a, int x) {
        Objects.requireNonNull(a, "a");
        int lo = 0, hi = a.length;
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (a[mid] < x) lo = mid + 1;
            else hi = mid;
        }
        return lo;
    }

    static int upperBound(int[] a, int x) {
        Objects.requireNonNull(a, "a");
        int lo = 0, hi = a.length;
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (a[mid] <= x) lo = mid + 1;
            else hi = mid;
        }
        return lo;
    }

    static int countEqual(int[] a, int x) {
        return upperBound(a, x) - lowerBound(a, x);
    }

    static int[] uniqueSorted(int[] a) {
        Objects.requireNonNull(a, "a");
        int[] out = new int[a.length];
        int size = 0;
        for (int value : a) {
            if (size == 0 || out[size - 1] != value) {
                out[size++] = value;
            }
        }
        return Arrays.copyOf(out, size);
    }

    static int[] intersectDistinct(int[] a, int[] b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        int[] out = new int[Math.min(a.length, b.length)];
        int i = 0, j = 0, size = 0;
        while (i < a.length && j < b.length) {
            if (a[i] < b[j]) i++;
            else if (a[i] > b[j]) j++;
            else {
                if (size == 0 || out[size - 1] != a[i]) {
                    out[size++] = a[i];
                }
                i++;
                j++;
            }
        }
        return Arrays.copyOf(out, size);
    }

    // Optional O(n) validator for untrusted input.
    static void requireSorted(int[] a) {
        Objects.requireNonNull(a, "a");
        for (int i = 1; i < a.length; i++) {
            if (a[i] < a[i - 1]) {
                throw new IllegalArgumentException(
                    "expected nondecreasing array");
            }
        }
    }

    // Independent linear scan oracles.
    static int linearLower(int[] a, int x) {
        for (int i = 0; i < a.length; i++) {
            if (a[i] >= x) return i;
        }
        return a.length;
    }

    static int linearUpper(int[] a, int x) {
        for (int i = 0; i < a.length; i++) {
            if (a[i] > x) return i;
        }
        return a.length;
    }

    static int linearCount(int[] a, int x) {
        int result = 0;
        for (int v : a) if (v == x) result++;
        return result;
    }

    static int[] toArray(TreeSet<Integer> set) {
        int[] result = new int[set.size()];
        int i = 0;
        for (int x : set) result[i++] = x;
        return result;
    }

    static int[] uniqueOracle(int[] a) {
        TreeSet<Integer> set = new TreeSet<>();
        for (int x : a) set.add(x);
        return toArray(set);
    }

    static int[] intersectionOracle(int[] a, int[] b) {
        TreeSet<Integer> left = new TreeSet<>();
        TreeSet<Integer> right = new TreeSet<>();
        for (int x : a) left.add(x);
        for (int x : b) right.add(x);
        left.retainAll(right);
        return toArray(left);
    }

    static void check(boolean ok, String why) {
        if (!ok) throw new AssertionError(why);
    }

    static void same(int[] actual, int[] expected, String why) {
        if (!Arrays.equals(actual, expected)) {
            throw new AssertionError(why
                + " actual=" + Arrays.toString(actual)
                + " expected=" + Arrays.toString(expected));
        }
    }

    static void expectException(
            Class<? extends Throwable> expected, Runnable task) {
        boolean found = false;
        try {
            task.run();
        } catch (Throwable error) {
            if (!expected.isInstance(error)) {
                throw new AssertionError(
                    "unexpected exception " + error);
            }
            found = true;
        }
        check(found, "missing exception " + expected.getName());
    }

    static void verifyArray(int[] a) {
        requireSorted(a);
        int[] original = a.clone();
        int[] unique = uniqueSorted(a);
        same(unique, uniqueOracle(a), "unique oracle");
        same(uniqueSorted(unique), unique, "unique idempotence");

        int[] queries = {
            Integer.MIN_VALUE, -101, -2, -1, 0, 1, 2, 101,
            Integer.MAX_VALUE
        };
        for (int x : queries) {
            int lo = lowerBound(a, x);
            int hi = upperBound(a, x);
            check(lo == linearLower(a, x),
                "lowerBound target=" + x);
            check(hi == linearUpper(a, x),
                "upperBound target=" + x);
            check(0 <= lo && lo <= hi && hi <= a.length,
                "bounds invariant");
            check(countEqual(a, x) == linearCount(a, x),
                "count target=" + x);
        }
        same(a, original, "mutated input array");
    }

    static void verifyPair(int[] a, int[] b) {
        requireSorted(a);
        requireSorted(b);
        int[] originalA = a.clone();
        int[] originalB = b.clone();
        int[] result = intersectDistinct(a, b);
        same(result, intersectionOracle(a, b),
            "intersection oracle");
        same(result, intersectDistinct(b, a),
            "intersection commutativity");
        same(intersectDistinct(a, a), uniqueSorted(a),
            "intersection with self");
        same(a, originalA, "modified first input");
        same(b, originalB, "modified second input");
    }

    static int pow3(int n) {
        int result = 1;
        for (int i = 0; i < n; i++) result *= 3;
        return result;
    }

    static int[] fromBase3(int n, int digits) {
        int[] a = new int[n];
        for (int i = 0; i < n; i++) {
            a[i] = digits % 3 - 1;
            digits /= 3;
        }
        Arrays.sort(a); // Only test generator sorts input.
        return a;
    }

    public static void main(String[] args) {
        int[] empty = {};
        verifyArray(empty);
        verifyPair(empty, empty);
        check(lowerBound(empty, 7) == 0
                && upperBound(empty, 7) == 0,
            "empty bound");
        System.out.println("Case empty: PASS");

        int[] single = {5};
        verifyArray(single);
        check(lowerBound(single, 4) == 0
                && lowerBound(single, 5) == 0
                && lowerBound(single, 6) == 1,
            "singleton");
        System.out.println("Case singleton: PASS");

        int[] duplicates = {-2, -2, 0, 0, 0, 3, 3};
        int[] partner = {-2, -2, 1, 3, 3};
        verifyArray(duplicates);
        verifyPair(duplicates, partner);
        same(intersectDistinct(duplicates, partner),
            new int[] {-2, 3}, "duplicate intersection");
        check(countEqual(duplicates, 0) == 3, "duplicate count");
        System.out.println("Case duplicates: PASS");

        int[] extremes = {
            Integer.MIN_VALUE, Integer.MIN_VALUE,
            0, Integer.MAX_VALUE, Integer.MAX_VALUE
        };
        verifyArray(extremes);
        check(lowerBound(extremes, Integer.MIN_VALUE) == 0
                && upperBound(extremes, Integer.MIN_VALUE) == 2
                && lowerBound(extremes, Integer.MAX_VALUE) == 3
                && upperBound(extremes, Integer.MAX_VALUE) == 5,
            "extreme int");
        System.out.println("Case integer extremes: PASS");

        expectException(NullPointerException.class,
            () -> lowerBound(null, 0));
        expectException(NullPointerException.class,
            () -> uniqueSorted(null));
        expectException(IllegalArgumentException.class,
            () -> requireSorted(new int[] {2, 1}));
        System.out.println("Null / unsorted contracts: PASS");

        int arrays = 0;
        for (int n = 0; n <= 6; n++) {
            for (int code = 0; code < pow3(n); code++) {
                verifyArray(fromBase3(n, code));
                arrays++;
            }
        }
        check(arrays == 1093, "exhaustive array count");
        System.out.println(
            "Exhaustive sorted arrays: " + arrays + " PASS");

        List<int[]> patterns = new ArrayList<>();
        for (int n = 0; n <= 4; n++) {
            for (int code = 0; code < pow3(n); code++) {
                patterns.add(fromBase3(n, code));
            }
        }
        long pairs = 0;
        for (int[] a : patterns) {
            for (int[] b : patterns) {
                verifyPair(a, b);
                pairs++;
            }
        }
        check(patterns.size() == 121 && pairs == 14641,
            "exhaustive pair count");
        System.out.println(
            "Exhaustive sorted pairs: " + pairs + " PASS");

        Random rng = new Random(542L);
        int[] domain = {
            Integer.MIN_VALUE, Integer.MIN_VALUE,
            -100, -1, -1, 0, 0, 0, 1, 1,
            100, Integer.MAX_VALUE, Integer.MAX_VALUE
        };
        for (int t = 0; t < 4000; t++) {
            int[] a = new int[rng.nextInt(81)];
            int[] b = new int[rng.nextInt(81)];
            for (int i = 0; i < a.length; i++) {
                a[i] = domain[rng.nextInt(domain.length)];
            }
            for (int i = 0; i < b.length; i++) {
                b[i] = domain[rng.nextInt(domain.length)];
            }
            Arrays.sort(a);
            Arrays.sort(b);
            verifyArray(a);
            verifyArray(b);
            verifyPair(a, b);
        }
        System.out.println("Random differential pairs: 4000 PASS");

        int[] big = new int[200_000];
        Arrays.fill(big, 0, 100_000, Integer.MIN_VALUE);
        Arrays.fill(big, 100_000, 199_999, 0);
        big[199_999] = Integer.MAX_VALUE;
        verifyArray(big);
        verifyPair(big, big);
        check(lowerBound(big, Integer.MIN_VALUE) == 0
                && upperBound(big, Integer.MIN_VALUE) == 100_000
                && lowerBound(big, 0) == 100_000
                && upperBound(big, 0) == 199_999
                && countEqual(big, Integer.MAX_VALUE) == 1
                && uniqueSorted(big).length == 3,
            "large duplicate input");
        System.out.println(
            "Large repeated input length 200000: PASS");
        System.out.println("All edge-case checks: PASS");
    }
}
```

### 18.1. Compile and Run

```bash
javac -encoding UTF-8 EdgeCaseAlgorithmTests.java
java EdgeCaseAlgorithmTests
```

**Stdout when all cases pass:**

```text
Case empty: PASS
Case singleton: PASS
Case duplicates: PASS
Case integer extremes: PASS
Null / unsorted contracts: PASS
Exhaustive sorted arrays: 1093 PASS
Exhaustive sorted pairs: 14641 PASS
Random differential pairs: 4000 PASS
Large repeated input length 200000: PASS
All edge-case checks: PASS
```

If any case fails, `AssertionError` or an unexpected exception aborts execution before the final summary line. That is the right behavior for CI.

### 18.2. Meaning of Each Test Group

**Case empty:** avoids reading element 0 of an empty array; lower/upper return 0, unique/intersection return [].

**Case singleton:** catches bugs specific to single-element arrays. Three targets below, equal to, and above the element produce distinct positions/results.

**Case duplicates:** duplicate runs in both streams count three occurrences of 0 accurately while distinct intersection emits each shared key once.

**Case integer extremes:** verifies `MIN_VALUE`/`MAX_VALUE` never break comparators, first/last bounds, or counts.

**Null / unsorted contracts:** empty is valid, `null` is rejected, and the validator catches decreasing pairs. `lowerBound` stays O(log n) without scanning the array per query.

**Exhaustive arrays:** 1,093 sorted arrays generated from `{−1,0,1}` verifying bounds/counts against linear scan, unique against `TreeSet`, idempotence, and no-mutation.

**Exhaustive pairs:** 14,641 short-array pairs verified against `TreeSet` intersection; checks commutativity, self-intersection, and untouched sources.

**Random:** 4,000 pairs of 0..80-element arrays biased toward duplicates, negatives, 0, and both `int` extremes using the same oracles.

**Large repeated:** 200,000 elements in three large groups verifying positions 0, 100,000, 199,999, and `n` across bounds.

### 18.3. Do Not Mistake Test PASS Counts for Absolute Proof

4,000 PASS cases do not guarantee all inputs are bug-free. They establish only that the tested inputs matched the oracle in that run. Combine:

- Algorithmic invariant proofs.
- Small-domain exhaustive checks.
- Seeded diverse random cases.
- Handwritten boundary cases with explicit expected outputs.
- Budgeted stress and benchmark tests.
- Regression fixtures for every bug ever found.

If porting to JUnit 5, parameterized tests fit the table in Section 17 and property-based libraries provide generators/shrinking; what matters is preserving **clear contracts and independent oracles**, not the framework name.

## 19. Common Testing Mistakes

| Mistake | Why It Is Dangerous | How to Avoid |
|---|---|---|
| Testing only n≥10 | Misses empty/singleton bugs | Test n=0/1/2 and Nmax |
| Treating `null` like empty | Masks API bugs | Separate test categories |
| Testing only present targets | Misses insertion points | Targets <min, between, >max |
| Checking only `a[idx]==target` | Misses first occurrence | Assert exact lower/upper |
| Skipping all-equal arrays | Misses duplicate-loop bugs | Test [x,x,x,...] |
| Confusing set with multiset | Wrong counts | State distinct vs. bag explicitly |
| Comparing via `a-b` | Integer overflow | Use `Integer.compare` |
| Midpoint via `(lo+hi)/2` | Can overflow | Use `lo+(hi-lo)/2` |
| Casting `int` to `long` after adding | Overflows before cast | Cast before adding |
| Reusing function under test as oracle | Both fail together and PASS | Linear scan / `TreeSet` |
| Not checking input mutation | Function corrupts source | Clone and compare afterward |
| Generating unsorted random arrays | Violates precondition | Sort inputs before calling |
| Random only with distinct positive keys | Misses negatives/duplicates/extremes | Use biased domains |
| Unseeded randomness | Failures impossible to replay | Log seed/trial/input |
| Deleting tests after fixing a bug | Bug regresses later | Keep regression cases |
| Stressing until CI runner hits OOM | Unstable CI | Separate resource budgets |
| Benchmarking at a single size | Fails to verify complexity | Benchmark across multiple n |
| Relying on Java `assert` without `-ea` | Assertions silently skipped | Use `check` or JUnit |
| Catching everything and printing PASS | Hides real exceptions | Catch only expected exception type |
| Checking only output length | Values/order can be wrong | Use `Arrays.equals` |
| Equating 100% coverage with correctness | Still misses boundary inputs | Combine oracles and boundaries |
| Ignoring preconditions | Tests expect wrong behavior | Define contract before tests |
| Including oracle time in benchmark | Mismeasures algorithm runtime | Separate algorithm and tests |

## 20. Exercises with Answers

**Exercise 1.** What is `lowerBound([],5)`? *Answer:* 0.

**Exercise 2.** `upperBound([],5)`? *Answer:* 0.

**Exercise 3.** `uniqueSorted([])`? *Answer:* [].

**Exercise 4.** Intersection of [] and [1,2]? *Answer:* [].

**Exercise 5.** `lowerBound([7],6)`? *Answer:* 0.

**Exercise 6.** `lowerBound([7],8)`? *Answer:* 1.

**Exercise 7.** `upperBound([7],7)`? *Answer:* 1.

**Exercise 8.** `countEqual([2,2,2],2)`? *Answer:* 3.

**Exercise 9.** `lowerBound([1,2,2,2,5],2)`? *Answer:* 1.

**Exercise 10.** `upperBound([1,2,2,2,5],2)`? *Answer:* 4.

**Exercise 11.** `countEqual([1,2,2,2,5],2)`? *Answer:* 3.

**Exercise 12.** `lowerBound([1,3,5],4)`? *Answer:* 2.

**Exercise 13.** `lowerBound([1,3,5],6)`? *Answer:* 3.

**Exercise 14.** `uniqueSorted([3,3,3])`? *Answer:* [3].

**Exercise 15.** Intersection of [1,1,2,3,3] and [1,2,2,3]? *Answer:* [1,2,3].

**Exercise 16.** Why test `Integer.MIN_VALUE` and `MAX_VALUE`? *Answer:* exposes comparator overflow and faulty sentinels.

**Exercise 17.** Safe midpoint for binary search? *Answer:* `lo+(hi-lo)/2`.

**Exercise 18.** Is `new int[0]` the same as `null`? *Answer:* no.

**Exercise 19.** If the contract requires n≥1, what should a test for n=0 expect? *Answer:* the appropriate input error, not necessarily returning [].

**Exercise 20.** What does D(D(A)) equal? *Answer:* D(A).

**Exercise 21.** Are I(A,B) and I(B,A) equal under set semantics? *Answer:* yes.

**Exercise 22.** What does I(A,A) equal? *Answer:* D(A).

**Exercise 23.** Oracle for binary search? *Answer:* independent linear scan.

**Exercise 24.** Oracle for distinct and intersection? *Answer:* `TreeSet`.

**Exercise 25.** With a 3-value domain and n=0..6, how many arrays exist? *Answer:* 1,093.

**Exercise 26.** With a 3-value domain and n=0..4, how many arrays exist? *Answer:* 121.

**Exercise 27.** Total ordered pairs from 121 arrays? *Answer:* 14,641.

**Exercise 28.** Benefit of a fixed random seed? *Answer:* deterministic replay for debugging.

**Exercise 29.** Do 4,000 passing random cases prove no bugs remain? *Answer:* no.

**Exercise 30.** Is testing n=200,000 equivalent to testing `MAX_VALUE`? *Answer:* no; one tests scale, the other tests value extremes.

**Exercise 31.** Why compare source arrays before and after? *Answer:* catches out-of-contract mutation.

**Exercise 32.** Does Java `assert` always run by default? *Answer:* no, not without `-ea`.

**Exercise 33.** When fuzzing finds a bug, what should be saved? *Answer:* seed, trial, failing input, then shrink and add a regression test.

**Exercise 34.** Why do duplicates differ between inner join and distinct intersection? *Answer:* inner join emits all matching pairs, whereas distinct intersection emits each shared key once.

**Exercise 35.** In a 1-vertex graph with no edges, how many vertices does BFS from that vertex visit? *Answer:* one.

**Exercise 36.** Is an empty input considered sorted? *Answer:* under nondecreasing order, it has no violating pair; validity still depends on the n contract.

## 21. Applying to Other Algorithm Domains

**Strings:** empty string, single character, all identical characters, pattern longer than text, empty pattern per contract, Unicode normalization, and surrogate pairs. Java `String.length()` counts UTF-16 code units, not always perceived characters.

**Graphs:** 0/1 vertex, isolated vertices, no edges, self-loops, parallel edges, complete graphs within bounds, negative/zero/large weights. For Dijkstra, negative weights violate preconditions; test rejection or switch algorithms.

**Trees:** single node, long path tree, star tree, balanced tree, duplicate keys, root/leaf queries, and identical nodes. Long path trees easily overflow recursive DFS stacks even when balanced trees of the same n run fine.

**DP:** n=0/1, base cases, infeasible cases, multiple optimal solutions, valid zero results, infinity sentinels, and cost addition overflow.

**Sorting:** empty arrays, singletons, all equal, sorted, reverse-sorted, negatives, and extremes; if stability is required, attach IDs to equal-key records and check relative order.

**APIs:** offset 0, limit 0/1/max, single-element last page, empty results, duplicate IDs, null, invalid values, and boundary timestamps.

Every domain requires locking down the contract before judging whether a boundary case passes or fails.

## 22. QA Completion Checklist

1. Separate empty, null, minimum valid size, and maximum valid size.
2. Check n=0, 1, 2 and Nmax/Nmax−1 where applicable.
3. Check indices 0, n−1, n, −1 according to semantics.
4. Check MIN/MAX values, negatives, 0, and absent keys.
5. Check all-equal and duplicates at start/middle/end.
6. Specify concrete expected values for first/last occurrence.
7. Use independent oracles, never self-checking with the same algorithm.
8. Verify idempotence, commutativity, and no-mutation.
9. Run small-domain exhaustive checks and seeded random tests.
10. Save counterexamples when failures occur.
11. Verify invalid inputs throw the exact contracted exception types.
12. Run large-scale stress tests within resource budgets.
13. Never let oracle overhead distort algorithm benchmarks.
14. Ensure assertions actually execute.
15. Retain regression tests after fixing bugs.
16. Never treat PASS counts as a mathematical proof.
17. Cross-check against invariant proofs and complexity bounds.
18. Verify set, multiset, and stability semantics under duplicates.

**Conclusion:** testing empty, minimum, maximum, and duplicate cases uncovers flaws invisible in ordinary data. The effective recipe combines **clear contracts**, **boundary matrices**, **independent oracles**, **small-input exhaustive checks**, **seeded random tests**, and **budgeted stress tests**. Do not just check whether a program crashes: verify exact results, invariants, exceptions, and side effects.
