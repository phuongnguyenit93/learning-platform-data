# LSD Radix Sort (Least Significant Digit First)

## 1. Essence of Digit-Based Distribution Sorting

**Radix sort** belongs to the **distribution sorting** family: rather than merely comparing pairs of keys, the algorithm exploits key structure (digits, bytes, or characters) to distribute elements into groups. In **LSD radix sort (Least Significant Digit first)**, we process positions from the **least significant digit** to the **most significant digit**: ones place, tens place, hundreds place, and so on if base 10 is chosen.

Each pass sorts elements by **one digit**. The critical condition for correctness is: **every distribution pass must be stable**, meaning elements sharing the same digit in that pass preserve their relative order from the previous pass. Consequently, as we move to higher digits, the order established on lower digits is not lost.

This is a key distinction between LSD and “sorting by hundreds first, then sorting by ones”: sorting the whole sequence by higher digits first in a global pass can destroy earlier work. LSD proceeds from low to high and **preserves prior passes** via stable sorting.

Radix sort does not drop elements, does not automatically deduplicate, and does not require all elements to have the same number of digits. Missing digits on the left are treated as **leading zeros**: `7` can be viewed as `007` when the largest number has three digits.

## 2. Base and Digits of a Key

Suppose a sequence has `n` **non-negative** integers. Choosing base `b=10`, an integer key `x` has the form:

\[
x=\sum_{k=0}^{d-1}x_k b^k,\qquad 0\le x_k<b.
\]

Digit \(x_0\) is the least significant digit. With `b=10`, the digit at position `k` (0-indexed) is computed as:

\[
digit_k(x)=\left\lfloor\frac{x}{10^k}\right\rfloor\bmod10.
\]

In Java, for non-negative `x`, we can take `exp=1,10,100,...` and write integer division **(x / exp) % 10**. Each digit lies in `0..9`.

The number of passes `d` is the number of digits needed to represent the **largest key** in the chosen base. When the largest key is simply `0`, all passes can be skipped because an array of all zeros is already sorted.

**Do not naively apply this digit-extraction formula to negative `int` values:** division and remainder on negative numbers in Java do not produce a `0..9` digit in the same way. If negative numbers must be sorted, use an order-preserving key mapping or handle the sign with a proper proof.

## 3. Pass-by-Pass Example

Input:

~~~text
[170, 45, 75, 90, 802, 24, 2, 66, 45, 0]
~~~

The largest value `802` has three digits, so we run three passes:

| Pass | Digit | Order After Stable Distribution |
|---|---|---|
| Initial | Unprocessed | `[170, 45, 75, 90, 802, 24, 2, 66, 45, 0]` |
| 1 | Ones place, `exp=1` | `[170, 90, 0, 802, 2, 24, 45, 75, 45, 66]` |
| 2 | Tens place, `exp=10` | `[0, 802, 2, 24, 45, 45, 66, 170, 75, 90]` |
| 3 | Hundreds place, `exp=100` | `[0, 2, 24, 45, 45, 66, 75, 90, 170, 802]` |

Analyzing a few groups:
- After pass 1, `170`, `90`, and `0` share ones digit `0`, so they appear in their original order `170 → 90 → 0`.
- In pass 2, `0`, `802`, and `2` have tens digit `0` and keep pass 1's order. `170` and `75` share tens digit `7`; they retain `170 → 75` established by their ones digits.
- In pass 3, numbers under `100` have hundreds digit `0`, `170` has hundreds digit `1`, `802` has `8`. Lower digits were already resolved in prior passes, so the final sequence is ascending.

Both copies of `45` remain present; radix sort is not a deduplication algorithm. If these were **records** sharing the same numeric key but carrying different payloads, stability would also require preserving the relative order of those records.

## 4. One Stable Pass Using Counting Sort

With base `b=10`, each LSD pass can use **stable counting sort on the current digit**, not counting sort on the entire value `x`.

Steps of one pass:
1. Initialize `count[0..9]` to `0`. For each element `x`, compute digit `d=(x/exp)%10` and increment `count[d]`.
2. Compute prefix sums from left to right: `count[d] += count[d−1]` for `d=1..9`. After this step, `count[d]` is the **number of elements with digit ≤ d**.
3. Traverse the current sequence **from right to left**. For element `x` in digit group `d`, write to `output[--count[d]]`, then move to the preceding element.
4. Copy `output` back into the source array as input for the next digit pass.

### Why Traverse from Right to Left?

Suppose before the pass the sequence has two records `A` then `B` sharing digit `d`. Because `count[d]` initially points **immediately after the end of the group**, scanning backwards places `B` in the last slot first, and then `A` in the slot before `B`. Hence **`A` remains before `B`** in the result.

If you scan forward while still using `output[--count[d]]`, `A` takes the last slot first and `B` lands before `A`, breaking stability. You can write a forward-scanning stable counting sort using **group start positions and incrementing**, but the two formulas must never be mixed.

Invariant of one pass: `output` is non-decreasing by the considered digit, and among elements with equal digits, `output` preserves their order from that pass's input.

Cost of one pass: counting `n` elements `O(n)`, prefix sums `O(b)`, distributing `n` elements `O(n)`, copying `n` elements `O(n)`. Total **\(\Theta(n+b)\)** time, auxiliary space **\(\Theta(n+b)\)** for `output` and `count`.

## 5. Proof of LSD Radix Sort by Induction

Let \(D_k(x)=x\bmod b^k\) be the key portion consisting of the `k` least significant digits. We prove:

> After processing the `k` least significant digits via `k` **stable** passes, the sequence is non-decreasing by \(D_k(x)\).

**Base case `k=1`:** counting sort on the ones digit yields ascending order by \(x_0=D_1(x)\).

**Inductive step:** assume after `k` passes, the sequence is non-decreasing by \(D_k(x)\). In pass `k+1`, we stably distribute by digit \(x_k\):
- If two elements differ in \(x_k\), that digit determines their order on the `k+1` least significant digits.
- If they share the same \(x_k\), stability preserves their order on the `k` lower digits established in prior passes.

Thus after pass `k+1`, the sequence is non-decreasing by \(D_{k+1}(x)\). After `d` passes, every key is represented in `d` digits (possibly with leading zeros), so \(D_d(x)=x\), and the sequence is sorted by the **entire key**.

This argument shows exactly why stable sorting is mandatory. An unstable distribution in a higher-digit pass can reorder elements with the same high digit, erasing the already-correct lower-digit ordering.

### Distinguishing LSD and MSD

- **LSD:** sorts the whole sequence from low digits to high digits; per-pass stability is the basis of the proof.
- **MSD (Most Significant Digit first):** inspects high digits first, typically partitioning data into groups and processing lower digits **inside each group**. Its grouping/recursion strategy differs from LSD.

## 6. Complete Java 17+ Implementation

The program below uses base-10 stable counting sort. It provides two interfaces:
- **`sortNonNegative`** accepts non-negative integers and throws on negative values.
- **`sortSigned`** accepts any `int`, including `Integer.MIN_VALUE`. To handle signs properly, it maps `x` to a non-negative key \(key(x)=(long)x-(long)Integer.MIN_VALUE\). Keys lie in `[0,4294967295]` and **preserve order**: `x<y` if and only if `key(x)<key(y)`.

The core routine extracts digits from the `long` key, while **copying original `int` values** across passes. The `exp` variable also uses `long` to avoid overflow across the `int` range.

Save as **LsdRadixSortDemo.java**:

~~~java
import java.util.Arrays;

public final class LsdRadixSortDemo {
    private static final int BASE = 10;

    private LsdRadixSortDemo() {
    }

    public static void sortNonNegative(int[] values, boolean trace) {
        if (values == null) {
            throw new IllegalArgumentException("Array must not be null");
        }
        for (int x : values) {
            if (x < 0) {
                throw new IllegalArgumentException(
                        "Only nonnegative integers are supported");
            }
        }
        sortByShiftedKey(values, 0L, trace);
    }

    public static void sortSigned(int[] values, boolean trace) {
        if (values == null) {
            throw new IllegalArgumentException("Array must not be null");
        }
        sortByShiftedKey(values, (long) Integer.MIN_VALUE, trace);
    }

    private static void sortByShiftedKey(
            int[] values, long offset, boolean trace) {
        long maxKey = 0;
        for (int x : values) {
            long key = (long) x - offset;
            if (key > maxKey) {
                maxKey = key;
            }
        }

        int[] output = new int[values.length];

        // maxKey == 0: all keys are 0, no passes needed.
        for (long exp = 1; maxKey / exp > 0; exp *= BASE) {
            int[] count = new int[BASE];

            // Count digit frequencies.
            for (int x : values) {
                long key = (long) x - offset;
                int digit = (int) ((key / exp) % BASE);
                count[digit]++;
            }

            // Exclusive end position (1-based count) of each group.
            for (int d = 1; d < BASE; d++) {
                count[d] += count[d - 1];
            }

            // Reverse scan to preserve order of elements sharing the same digit.
            for (int i = values.length - 1; i >= 0; i--) {
                int x = values[i];
                long key = (long) x - offset;
                int digit = (int) ((key / exp) % BASE);
                output[--count[digit]] = x;
            }

            System.arraycopy(output, 0, values, 0, values.length);

            if (trace) {
                System.out.println(
                        "Buoc " + exp + ": " + Arrays.toString(values));
            }
        }
    }

    public static void main(String[] args) {
        int[] data = {170, 45, 75, 90, 802, 24, 2, 66, 45, 0};
        sortNonNegative(data, true);
        System.out.println("Ket qua: " + Arrays.toString(data));

        int[] signed = {
            3, -1, Integer.MIN_VALUE, 0, Integer.MAX_VALUE, -9
        };
        sortSigned(signed, false);
        System.out.println("Co dau: " + Arrays.toString(signed));

        int[] zeros = {0, 0, 0};
        sortNonNegative(zeros, false);
        System.out.println("Toan 0: " + Arrays.toString(zeros));

        try {
            sortNonNegative(new int[] {2, -1}, false);
        } catch (IllegalArgumentException ex) {
            System.out.println("Loi: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac LsdRadixSortDemo.java
java LsdRadixSortDemo
~~~

Exact stdout:

~~~text
Buoc 1: [170, 90, 0, 802, 2, 24, 45, 75, 45, 66]
Buoc 10: [0, 802, 2, 24, 45, 45, 66, 170, 75, 90]
Buoc 100: [0, 2, 24, 45, 45, 66, 75, 90, 170, 802]
Ket qua: [0, 2, 24, 45, 45, 66, 75, 90, 170, 802]
Co dau: [-2147483648, -9, -1, 0, 3, 2147483647]
Toan 0: [0, 0, 0]
Loi: Only nonnegative integers are supported
~~~

**Reading the output:**
- For the non-negative sequence, the largest key is `802`, so the program runs `exp=1,10,100` and stops when `802/1000=0`.
- The signed sequence is shifted to non-negative `long` keys. `Integer.MIN_VALUE` becomes key `0`, while `Integer.MAX_VALUE` becomes `4294967295`; this places all negatives before `0` and positives in exact `int` order.
- The all-zeros array and empty arrays require zero passes: `maxKey` starts at `0` and the order is already valid.
- `sortNonNegative`'s negative-value check runs **before** mutating the array. If a negative exists, the method throws `IllegalArgumentException` with a clear message.
- `output` is reused across passes; `count` is recreated on each pass. Each pass writes exactly `n` elements to `output` before copying back, leaving no stale elements in the result.

For an **`int` array**, two duplicate `45`s have no distinguishing identity. If adapting this to sort records with numeric keys, move **the whole record** through `output` and extract digits from each record's key; thanks to backward scanning, equal-key records keep their input order.

## 7. Watch Out for Negatives and Boundary Values

The usual digit-extraction method for non-negative integers fails on negative keys. Do not apply `Math.abs` carelessly: `Math.abs(Integer.MIN_VALUE)` still returns a negative number due to `int` overflow. Nor should you simply reverse negative values after sorting by magnitude without analyzing stability.

The domain-shifting approach in the program has three advantages:
1. **Order-preserving:** subtracting the same constant in `long` ensures `x<y` is equivalent to `key(x)<key(y)`.
2. **No overflow when creating keys:** the `int` domain maps cleanly into `long` keys in `[0,4294967295]`.
3. **No special per-pass rules:** stable counting sort on digits `0..9` works uniformly for both signs.

Another base-256 alternative is to operate on the four bytes of a 32-bit `int`, handling the sign byte properly (or transforming the key via XOR with the sign bit and sorting as unsigned). **Never** sort the four bytes as ordinary unsigned keys and assume the result is automatically right for signed integers.

If objects must be sorted by `String` keys, composite keys, arbitrary-precision integers, or floating-point numbers, you must define an explicit digit/character mapping and ordering rule. Radix sort does not automatically understand every data type.

## 8. Complexity

Let `n` be the number of elements, `b` the base, and `d` the number of digits of the largest key in base `b`. One stable counting sort pass takes:
- `O(n)` to count.
- `O(b)` to compute prefix sums.
- `O(n)` to distribute and copy back.

With `d` passes, plus `O(n)` to find the largest key:

\[
T(n,b,d)=O(n+d(n+b)).
\]

For `n≥1` and `d≥1`, we can write **\(\Theta(d(n+b))\)** for an implementation performing `d` counting sort passes, because each pass scans `n` and `b`. Auxiliary space is **\(\Theta(n+b)\)**: `output` has `n` slots and `count` has `b` slots.

When `b=10` is fixed, time is **O(dn)** and auxiliary space is `O(n)`. For **32-bit `int`** keys with the shift above, `d≤10`, so under a fixed-width machine-word integer operation model, time can be regarded as **O(n)**. That does not automatically extend to keys whose digit count `d` grows unboundedly, such as strings or arbitrary-precision integers.

The `Ω(n log n)` lower bound for **purely comparison-based** sorting does not apply directly to radix sort: radix sort exploits digits and group distribution, using stronger information than pairwise key comparisons. However, it needs extra memory and multiple read/write passes, so it is not necessarily faster than a comparison sort in every practical scenario.

If choosing \(b=2^r\) for `w`-bit keys, the number of passes is approximately \(\lceil w/r\rceil\). Increasing `b` can reduce passes at the cost of a larger `count` array; weigh memory, cache behavior, and digit-extraction cost.

## 9. When Should LSD Radix Sort Be Used?

Suitable when:
- There are many numeric keys or fixed-position digits/records that are easy to extract.
- The key domain or width is known upfront so an appropriate base can be chosen.
- Stable sorting of keyed records is needed and `O(n+b)` auxiliary space is acceptable.
- There is enough data for multi-pass distribution overhead to pay off.

Consider another algorithm when:
- Extra memory is very tight.
- Keys require a complex `Comparator` with no order-preserving digit mapping.
- `n` is small and initializing `count`/`output` across multiple passes outweighs the benefit.
- Keys have variable lengths, or alphabet/diacritic/locale collation rules are undefined.

**LSD vs. direct counting sort:** direct counting sort over full values needs a counting array sized to the **value domain**, which can be huge if keys reach billions. LSD counts only `b` digits per pass, in exchange for `d` passes. This is a trade-off between bucket count and number of distribution passes.

## 10. Common Mistakes

1. **Unstable distribution:** a higher-digit pass can scramble order already established on lower digits, invalidating the LSD proof.
2. **Scanning forward while still using `output[--count[digit]]`:** assigns slots from the end of each group, reversing equal-digit elements.
3. **Forgetting to prefix-sum `count`:** raw frequencies are not group end positions; elements overwrite wrong locations.
4. **Failing to copy `output` back between passes:** the next pass does not see the previous pass's sorted result.
5. **Omitting conceptual leading zeros:** `7` must be treated as having tens/hundreds digits equal to `0` if the array has three-digit numbers.
6. **Dropping zeros or duplicates:** the output must retain all `n` elements, including copies of `0` or `45`.
7. **Forgetting a rule for negative numbers:** the minus sign cannot be treated as an ordinary decimal digit. Use a proven mapping or dedicated sign handling.
8. **Using `int` for `exp` when overflow is possible:** use `long` or a stopping condition that avoids multiplication overflow.
9. **Counting only `O(b)` space:** there is also the `n`-element `output` array, so auxiliary memory is `O(n+b)`.
10. **Confusing stability with deduplication:** stability preserves the order of equal-key records rather than deleting them.
11. **Claiming `O(n)` for arbitrary key lengths:** the pass count `d` remains a parameter and can grow with the data.
12. **Confusing LSD with MSD:** processing the highest digit first while sorting the entire array on later passes is a different algorithm without the same invariant.

## 11. Testing

Test cases should cover:
- **Empty, single-element, all zeros:** no invalid index accesses.
- **Already ascending, descending, many equal elements:** accurate result preserving element counts.
- **Varying digit lengths:** `[2,24,802,0,170]`, testing leading zeros.
- **Signed integers:** `Integer.MIN_VALUE`, `-9`, `-1`, `0`, `3`, `Integer.MAX_VALUE`.
- **Invalid range:** negative numbers passed to `sortNonNegative` must be rejected.
- **Randomized:** compare against `Arrays.sort` on a copy of the input array to catch corner bugs.

For objects carrying a **key** plus distinct payload fields, attach the original index to each record; after sorting, every equal-key group must keep its original order if stability is required. Inspecting only integer arrays with duplicate values cannot verify stability because identical ints have no distinct identity.

You can also assert the per-pass invariant: after pass `k`, elements are non-decreasing by **`key(x) mod b^k`**. If the invariant breaks at some pass, inspect `count`, traversal direction, and `output` copying.

## 12. Self-Check

**Question 1.** Why must a higher-digit pass preserve the previous order among elements sharing the current digit?  
**Answer:** Because the previous order reflects the lower digits correctly. Reordering elements with equal higher digits loses the results of earlier passes.

**Question 2.** Given `[21,13,11,2]`, what is obtained after the ones-digit pass?  
**Answer:** `[21,11,2,13]`. The ones-digit `1` group keeps `21` before `11`; after the tens-digit pass, the result is `[2,11,13,21]`.

**Question 3.** If `n` integers have `d`-digit keys in base `b`, what is the time complexity of LSD using stable counting sort?  
**Answer:** `O(n+d(n+b))`, commonly written `Θ(d(n+b))` for `d≥1` when running all `d` passes. Auxiliary space is `Θ(n+b)`.

**Question 4.** Why can't we use the digit count of the first element as `d`?  
**Answer:** Later elements may have more digits; we must inspect the maximum key or apply an appropriate key-length rule so all significant digits are processed.

**Question 5.** Why does the mapping \(key(x)=(long)x-(long)Integer.MIN_VALUE\) let LSD sort negative numbers correctly?  
**Answer:** Subtracting the same constant in `long` preserves `int` ordering while shifting all keys into a non-negative domain; stable radix sort on those keys yields the original signed integer order.

**Key takeaway:** LSD radix sort processes **from low to high**, and **stability on every pass** is what keeps lower-digit results intact. Choose the key domain, base, numeric type, and pass count carefully before optimizing.
