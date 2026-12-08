# Choosing the Radix and Number of Distribution Passes

In **distribution sorting**, instead of directly comparing every pair of elements, we use information about the **key** to place elements into groups (buckets) and then concatenate them according to a rule. In **radix sort**, an integer key is viewed as a sequence of digits in base `B`; each distribution pass processes one digit position. Choosing `B` determines the **number of groups per pass**, the **number of passes required**, temporary memory usage, and group setup cost. Thus choosing the radix is not simply picking “the largest possible number”.

This lesson focuses on **LSD radix sort** (Least Significant Digit: processing the least significant digit first), where every distribution pass must be **stable**. You will learn how to compute the exact number of passes, choose a radix given data constraints, prove correctness, and build a Java 17+ example supporting negative integers, duplicates, and `int` boundary values.

## 1. What Do “Radix” and “Distribution Pass” Mean?

A non-negative integer `x` written in base `B≥2` has digits `d_0,d_1,...` such that:

```text
x = d_0 + d_1*B + d_2*B^2 + ...
0 <= d_i < B
```

- **Radix (base) `B`:** each digit takes one of `B` values, from `0` to `B−1`. Thus a pass may require up to **`B` buckets**, or a counting array of size `B`.
- **Distribution pass (digit pass):** scan elements and place each into the bucket corresponding to **one digit at the chosen position**, then concatenate the buckets in digit order.
- **LSD radix sort:** distribute by the ones digit first, then the next digit, from least significant to most significant. After the final pass, the entire key is in order.

For example, `275` in base `10` has digits from low to high `5,7,2`; in base `2`, it has a binary representation with more bit positions. The same number can have different representation lengths and numbers of distribution passes.

**Distinguish two operations:** A distribution pass **is not** a comparison. When using stable counting sort for each digit, we count buckets, compute start positions, and move elements to a target array without comparing two full keys to decide order.

## 2. Visual Example: Base 10 with Three Passes

Consider the **non-negative** integers:

```text
[170, 45, 75, 90, 802, 24, 2, 66]
```

The largest value `802` requires **3 decimal digits**, so base-10 LSD radix sort takes three passes: ones, tens, hundreds. Numbers missing higher digits are treated as having leading `0` digits (`2` is treated as `002`).

| Pass | Digit Used as Distribution Key | Order After Stable Bucket Concatenation |
| --- | --- | --- |
| Initial | Undistributed | `[170,45,75,90,802,24,2,66]` |
| 1 | Ones place: `x % 10` | `[170,90,802,2,24,45,75,66]` |
| 2 | Tens place: `(x/10) % 10` | `[802,2,24,45,66,170,75,90]` |
| 3 | Hundreds place: `(x/100) % 10` | `[2,24,45,66,75,90,170,802]` |

Pass 1 groups values by their last digits `0,2,4,5,6`. Both `802` and `2` end in `2`, so they **preserve their initial relative order** in bucket `2`. Pass 2 processes the tens place while preserving the ones-place order within groups sharing the same tens digit. Pass 3 does the same for the hundreds place.

If we chose base `1000`, every number in the example would need only **one base-1000 digit**, meaning **one pass**, yet there would be up to **1000 possible buckets** instead of 10. With only eight elements, the cost of initializing and scanning 1000 buckets is generally not worth saving two passes.

## 3. Formulas for the Number of Distribution Passes

### Non-Negative Keys with Maximum Value U

For base `B≥2` and **at least one positive value** in the sequence, the number of digits needed to represent the largest number `U>0` is:

```text
d = floor(log_B(U)) + 1
  = ceil(log_B(U + 1))
```

This is the number of LSD passes needed if each pass handles **exactly one base-B digit**, including leading zeros in shorter numbers.

Examples:

| Maximum Value `U` | Base `B` | Passes `d` |
| ---: | ---: | ---: |
| `802` | `10` | `3` |
| `802` | `100` | `2` |
| `802` | `1000` | `1` |
| `255` | `2` | `8` |
| `255` | `16` | `2` |
| `255` | `256` | `1` |
| `1000` | `10` | `4` |

When `U=0` and the sequence is non-empty, sorting can be **skipped completely** because every element is `0`; if a uniform LSD skeleton requires at least one pass to process “one digit”, `d=1` is also valid. For an empty array, return immediately with **`0` passes**. Do not mechanically apply the logarithm formula to `U=0` or an empty array and access nonexistent data.

**Avoid floating-point logarithms when exact boundaries matter.** Rounding error near powers of `B` can make the pass count off by one. A safe integer approach for non-negative numbers is counting via repeated division `U/=B` until `U=0` (handling `U=0` separately). Do not compute `B^k` directly in `int` if overflow is possible.

### Fixed-Width w-Bit Keys

For keys capable of taking **all** `2^w` bit combinations with a power-of-2 base:

```text
B = 2^r             (r bits per digit)
d = ceil(w / r)     (number of passes)
```

For example, Java's `int` has width **32 bits**, so:

| Bits per Digit `r` | Base `B=2^r` | Passes `d=ceil(32/r)` | Size of `int` Counting Array of `B` Elements |
| ---: | ---: | ---: | ---: |
| `1` | `2` | `32` | 2 |
| `4` | `16` | `8` | 16 |
| `8` | `256` | `4` | 256 |
| `11` | `2048` | `3` | 2048 |
| `16` | `65,536` | `2` | 65,536 |

If `32` is not divisible by `r`, the last pass contains only a **partial set of real bits**. For `r=11`, passes start at bits `0,11,22`; the highest pass contains only **10 bits**, with upper “padding” bits treated as `0`. Masking with `B−1` after an unsigned right shift naturally handles this case.

**Note:** A fixed pass count based on `w` may exceed the minimum needed for **one specific dataset**. In exchange, a fixed schedule is easy to guarantee correct for negative numbers and boundary values. If you decide to skip upper passes, you must prove the remaining key bits do not alter order and never discard sign information.

## 4. Choosing the Radix: Fewer Passes Is Not Always Faster

Consider LSD radix sort using **stable counting sort** for each digit:

1. Count how many elements fall into each bucket, `O(n)`.
2. Compute each bucket's starting position via prefix sums, `O(B)`.
3. Scan the input and write elements to their proper slots in the target array, `O(n)`.
4. Swap the roles of the two arrays and move to the next higher digit.

Therefore:

```text
Cost of one pass:  Θ(n + B)
Total for d passes: Θ(d * (n + B))
Auxiliary space:    Θ(n + B)
```

For `w`-bit keys and `B=2^r`:

```text
T(r) = Θ(ceil(w/r) * (n + 2^r))
M(r) = Θ(n + 2^r)
```

This is the asymptotic model for an **implementation using a `B`-element counting array and an `n`-element distribution array**. Practical constant factors also depend on CPU caches, memory bandwidth, allocation overhead, loop efficiency, and element type.

- **Small radix:** few buckets, compact counting array, but many passes, reading/writing the entire input repeatedly.
- **Large radix:** fewer passes, but a large counting array with higher clearing/scanning cost that may exceed cache or RAM limits.
- **When `B≫n`:** most buckets are empty, yet array-based counting sort still pays `O(B)` work; an overly large radix can make the algorithm **slower**.
- **When `n` is very large:** scanning all elements over multiple passes can dominate, so increasing `r` can sometimes help while the counting array still fits in cache/memory.
- **When keys are short or have a narrow value range:** you can reduce passes or use **direct counting sort** if the value domain is small enough. Do not choose radix sort merely because the data consists of integers.

With `r=8`, `B=256`, an `int[256]` array holds roughly 1 KiB of counter data; `r=16` requires `int[65536]`, roughly 256 KiB, excluding array headers and the two source/destination arrays. `r=11` is an intermediate point with 2048 buckets and three passes. These figures illustrate the trade-off; **there is no single optimal radix for every JVM, CPU, and dataset**.

A sound criterion for picking a radix is measuring time and memory **on representative data** under the exact same contract and output, rather than assuming “smallest `d` is fastest”. With `B=2^32` to sort all `int`s in one pass, the counting array would need billions of buckets—impractical in standard Java despite `d=1`.

## 5. Why Must LSD Distribution Passes Be Stable?

**Stability** means that within the same bucket for the **currently processed digit**, elements preserve the relative order they had prior to that pass.

Invariant after `k` LSD passes:

> The array is sorted by the **k least significant digits** of the keys; if two elements share the same `k` least significant digits, their relative order prior to processing is preserved.

**Base case `k=1`:** Stable distribution on the least significant digit forms groups in order `0..B−1`, so the array is sorted by that digit.

**Inductive step:** Assume correctness holds for the `k` lowest digits. Pass `k+1` distributes by the next higher digit: every key with a smaller new digit comes earlier; **within groups sharing the same new digit**, stable distribution preserves the already-sorted order on the `k` lowest digits. Thus after this pass, the array is properly sorted by the `k+1` lowest digits.

**Termination:** Once all `d` digits sufficient to represent the keys are processed, ordering by `d` digits is ordering by the full key. This proves LSD radix sort **correct**, assuming digit extraction and bucket ordering match the required comparison relation.

If any pass scrambles elements within a bucket, lower digits sorted in earlier passes can lose their order; higher-digit passes will not repair that corruption. Thus you must never use an **unstable** distribution step and assume LSD radix sort remains correct.

### Stable Distribution Using Start Positions

After counting, set `next[b]` to the **starting index** reserved for bucket `b` in the destination array. Scan the source array **from left to right**:

```java
int digit = extractDigit(value);
destination[next[digit]++] = value;
```

This is only an **illustrative snippet**; `extractDigit` and both arrays must be declared in the actual implementation. Two elements with the same digit are written in the order they appear in the source: the first takes an earlier slot, and then `next[digit]` increments. Thus the distribution pass is **stable**.

An alternative implementation can use **prefix sums as exclusive end positions** and scan from **right to left** to preserve stability. Both techniques achieve the same goal, but you must **never mix scan directions with pointer conventions** without re-proving correctness.

## 6. Sorting Signed Integers: Avoid Naive Digit Extraction

Java `int` is a **32-bit signed** integer, from `Integer.MIN_VALUE` to `Integer.MAX_VALUE`. Using `x % B` directly for `x<0` yields a **negative** remainder in Java, not a bucket index in `0..B−1`. Dividing or taking absolute value is also insufficient: `Math.abs(Integer.MIN_VALUE)` remains negative because its mathematical magnitude cannot be represented in `int`.

A sound technique for **bitwise LSD in ascending signed order** transforms the key via:

```java
int normalized = value ^ Integer.MIN_VALUE;
```

This XOR **flips the sign bit**:

- `Integer.MIN_VALUE` has unsigned normalized key `0`.
- `−1` has unsigned normalized key `2147483647`.
- `0` has unsigned normalized key `2147483648`.
- `Integer.MAX_VALUE` has unsigned normalized key `4294967295`.

The last two numbers exceed positive signed `int` range, yet their 32-bit patterns exist in `int`; those numbers are interpreted **under unsigned semantics**. When comparing by the **unsigned value of the normalized key**, ascending order matches the original signed `int` order.

For base `B=2^r`, the digit starting at bit `shift` is computed as:

```java
int mask = (1 << bitsPerDigit) - 1;
int digit = ((value ^ Integer.MIN_VALUE) >>> shift) & mask;
```

Here `>>>` is **unsigned right shift**; `& mask` keeps exactly `r` bits of the digit. Never use signed right shift `>>` with this formula, because sign-bit extension corrupts high digits. Restricting `1≤r≤16` in the example keeps `B=1<<r` and `mask` within `int`, while keeping the counting array size practical.

Passes process `shift=0,r,2r,...` while `shift<32`. The last pass may hold only part of `r` bits (such as `r=11`); `>>>` and `mask` still extract the remaining bits cleanly. Never shift by `shift≥32` on an `int`, because Java actually uses only the lowest five bits of the shift distance, making `>>>32` behave like `>>>0` instead of returning `0`.

## 7. How Do LSD and MSD Differ?

A lesson on “number of distribution passes” should distinguish two digit-processing directions:

| Property | **LSD** (low → high) | **MSD** (high → low) |
| --- | --- | --- |
| Processing order | Starts from the least significant digit | Starts from the most significant digit |
| Distribution | Typically runs one pass over the **entire array** per digit | Distributes by highest digit, then processes each bucket separately on the next digit |
| Key requirement | Every pass must be **stable** to preserve already-sorted lower digits | Must properly recurse/process each bucket separately; designs may use in-place or unstable distribution if group order is maintained |
| Depth / rhythm | Global pass sequence is usually known upfront from key length | Can vary across buckets, especially for uneven key lengths |
| Suitable cases | Fixed-width integers, keys with known bit width | Strings/variable-length keys, when branching by prefixes helps |

The formula `d=ceil(w/r)` describes the **number of digits to inspect** for a `w`-bit key; in standard LSD, that equals the number of full-array passes. In MSD, there can be many **small-group distribution passes** at the same depth, so `d` must not be interpreted as the total number of distribution steps executed across the recursion tree.

For strings, choosing a radix also ties into the alphabet and termination rules: shorter strings may need a **sentinel symbol** ordered before real characters to maintain proper lexicographic order. You cannot simply replace “integer digit count” with “string length” while ignoring alignment and length comparisons.

## 8. Java 17+ — Choosing r Bits per Digit and Counting Passes

The following program implements LSD radix sort for all signed `int` values by **flipping the sign bit before extracting digits**, using **stable counting sort** in each pass, and allowing `bitsPerDigit` from `1` to `16`.

To make stability observable, the example also provides `Item(key,label)` and sorts by `key` while preserving label order for equal-key elements. Both methods share the same distribution logic, one for `int[]` and one for `Item[]`. Each returns a **new array** without modifying the input array.

Save as **RadixChoiceDemo.java**:

```java
import java.util.Arrays;

public class RadixChoiceDemo {
    record Item(int key, String label) {
        @Override
        public String toString() {
            return key + ":" + label;
        }
    }

    static int passes(int bitsPerDigit) {
        validateBits(bitsPerDigit);
        return (32 + bitsPerDigit - 1) / bitsPerDigit;
    }

    static void validateBits(int bitsPerDigit) {
        if (bitsPerDigit < 1 || bitsPerDigit > 16) {
            throw new IllegalArgumentException("bitsPerDigit must be 1..16");
        }
    }

    // Flip sign bit so unsigned order of the normalized key
    // matches signed order of the original int.
    static int digit(int value, int shift, int mask) {
        return ((value ^ Integer.MIN_VALUE) >>> shift) & mask;
    }

    static int[] radixSort(int[] input, int bitsPerDigit) {
        validateBits(bitsPerDigit);
        int[] src = input.clone();
        if (src.length < 2) {
            return src;
        }

        int base = 1 << bitsPerDigit;
        int mask = base - 1;
        int[] next = new int[base];
        int[] dst = new int[src.length];

        for (int shift = 0; shift < 32; shift += bitsPerDigit) {
            Arrays.fill(next, 0);

            // Count elements falling into each bucket.
            for (int value : src) {
                next[digit(value, shift, mask)]++;
            }

            // Convert counts to bucket start positions.
            int start = 0;
            for (int b = 0; b < base; b++) {
                int count = next[b];
                next[b] = start;
                start += count;
            }

            // Scan left to right for stable distribution.
            for (int value : src) {
                int b = digit(value, shift, mask);
                dst[next[b]++] = value;
            }

            // Target array becomes source for the next digit pass.
            int[] temp = src;
            src = dst;
            dst = temp;
        }
        return src;
    }

    static Item[] radixSortItems(Item[] input, int bitsPerDigit) {
        validateBits(bitsPerDigit);
        Item[] src = input.clone();
        if (src.length < 2) {
            return src;
        }

        int base = 1 << bitsPerDigit;
        int mask = base - 1;
        int[] next = new int[base];
        Item[] dst = new Item[src.length];

        for (int shift = 0; shift < 32; shift += bitsPerDigit) {
            Arrays.fill(next, 0);
            for (Item item : src) {
                next[digit(item.key(), shift, mask)]++;
            }

            int start = 0;
            for (int b = 0; b < base; b++) {
                int count = next[b];
                next[b] = start;
                start += count;
            }

            for (Item item : src) {
                int b = digit(item.key(), shift, mask);
                dst[next[b]++] = item;
            }

            Item[] temp = src;
            src = dst;
            dst = temp;
        }
        return src;
    }

    // All arrays of length 0..5 with elements in {-2,-1,0,1,2};
    // verify 3 radices against Arrays.sort across 3906 small inputs.
    static int checkSmallCases() {
        int variations = 1;
        int checked = 0;

        for (int n = 0; n <= 5; n++) {
            for (int encoded = 0; encoded < variations; encoded++) {
                int[] input = new int[n];
                int code = encoded;
                for (int i = 0; i < n; i++) {
                    input[i] = code % 5 - 2;
                    code /= 5;
                }

                int[] expected = input.clone();
                Arrays.sort(expected);

                for (int bits : new int[]{4, 8, 11}) {
                    int[] actual = radixSort(input, bits);
                    if (!Arrays.equals(expected, actual)) {
                        throw new AssertionError(
                            "bits=" + bits
                            + ", input=" + Arrays.toString(input));
                    }
                }
                checked++;
            }
            variations *= 5;
        }
        return checked;
    }

    public static void main(String[] args) {
        int[] numbers = {
            170, -5, 75, 90, 802, 24, 2, 66, -5, 0,
            Integer.MIN_VALUE, Integer.MAX_VALUE
        };

        for (int bits : new int[]{4, 8, 11, 16}) {
            int[] sorted = radixSort(numbers, bits);
            System.out.println(
                "bits=" + bits
                + ", base=" + (1 << bits)
                + ", passes=" + passes(bits)
                + ": " + Arrays.toString(sorted));
        }

        System.out.println("Input unchanged: "
                           + Arrays.toString(numbers));

        Item[] tagged = {
            new Item(2, "A"), new Item(-1, "B"),
            new Item(2, "C"), new Item(-1, "D"),
            new Item(0, "E")
        };
        System.out.println(
            "Stable items: " + Arrays.toString(radixSortItems(tagged, 8)));
        System.out.println(
            "Empty: " + Arrays.toString(radixSort(new int[0], 8)));

        System.out.println(
            "Exhaustive small check: OK ("
            + checkSmallCases() + " arrays x 3 bases)");
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 RadixChoiceDemo.java
java RadixChoiceDemo
```

Stdout:

```text
bits=4, base=16, passes=8: [-2147483648, -5, -5, 0, 2, 24, 66, 75, 90, 170, 802, 2147483647]
bits=8, base=256, passes=4: [-2147483648, -5, -5, 0, 2, 24, 66, 75, 90, 170, 802, 2147483647]
bits=11, base=2048, passes=3: [-2147483648, -5, -5, 0, 2, 24, 66, 75, 90, 170, 802, 2147483647]
bits=16, base=65536, passes=2: [-2147483648, -5, -5, 0, 2, 24, 66, 75, 90, 170, 802, 2147483647]
Input unchanged: [170, -5, 75, 90, 802, 24, 2, 66, -5, 0, -2147483648, 2147483647]
Stable items: [-1:B, -1:D, 0:E, 2:A, 2:C]
Empty: []
Exhaustive small check: OK (3906 arrays x 3 bases)
```

### Program Explanation

- `passes(bitsPerDigit)` uses ceiling integer division, yielding `4→8` passes, `8→4`, `11→3`, `16→2` for **32 bits**.
- `base` sets the exact size of `next`; `next` is zeroed each pass so previous counts never bleed into another digit.
- After counting, `next[b]` becomes the **first position of bucket `b`**, then increments while scattering from left to right. This guarantees **stability**, the core condition for LSD correctness.
- `src` and `dst` swap roles after each pass; the method returns a reference to the **final `src`** array. Both working arrays differ from `input` because `input.clone()` creates a copy.
- Negatives and extreme values sort properly due to sign-bit XOR and `>>>`; no `Math.abs` is used and no negative remainder indexes a bucket.
- Each `Item` carries `key` and `label`. For the two elements sharing key `−1`, label `B` stays before `D`; for the two with key `2`, `A` stays before `C`. This provides observable evidence of **stability**.
- `checkSmallCases` tests all `1+5+25+125+625+3125=3,906` input arrays over the value alphabet across three choices `bits=4,8,11` (total **11,718 radix runs**), checking against `Arrays.sort`. Exhaustive testing helps catch bugs, though it does not replace an invariant proof across all 32-bit keys.
- Empty and single-element arrays immediately return a copy without allocating buckets. Passing `bitsPerDigit` outside `1..16` throws `IllegalArgumentException` before processing.

**On allocation cost:** For `n≥2`, the program allocates `src` and `dst`, each of length `n`, plus `next` of length `B`; that is `O(n+B)` auxiliary memory. One can design variants that swap/reuse buffers, but do not call this implementation “in-place”. For tiny inputs, `B=65536` may make little sense despite taking only two passes; that directly illustrates the radix trade-off.

## 9. Distinguishing Radix Sort from Single-Pass Counting Sort

**Counting sort** directly counts each **key value** over a small domain `[min,max]`; if there are `K` possible keys, it can run in `O(n+K)` time and `O(n+K)` space with stable distribution. When `K` is small, a single pass over full keys can outperform multiple radix passes.

**Radix sort** decomposes keys into **digits**. When the value domain is huge—such as all 32 bits—we only need `B=256` buckets per pass and perform `4` passes. This avoids the `2^32`-element counting array of direct counting sort.

With negative values, direct counting sort usually shifts bucket indices to `value−min`, requiring a wide type to compute the difference without overflow. With bitwise radix, we use the transform `value ^ Integer.MIN_VALUE` and extract `r` bits without needing to know `min` or `max` of the input.

### When Can the Number of Passes Be Reduced?

If all keys are **non-negative** and the input is known to be bounded by a small `U`, you can run only the `d` passes sufficient for `U` (or a single direct counting sort). If keys are 32-bit signed integers and the sign-bit-flipping technique is used, dropping upper passes without a valid proof **can break ordering between negative and non-negative numbers**.

A careful optimization might compute the **maximum normalized key under unsigned order** to find how many high bits are actually needed; however, that adds a scan pass, must handle all-equal keys, and must not use signed `int` comparison to find the maximum of normalized keys. The sample fixes passes for `w=32` so the contract is straightforward to verify across the full `int` domain.

## 10. Common Pitfalls When Choosing Radix or Counting Passes

**1. Picking the largest possible radix.** Large `B` lowers `d` yet creates a huge bucket array; clearing and prefix-summing `O(B)` each pass can overwhelm `O(n)`, especially for small datasets.

**2. Miscomputing pass counts at boundaries.** `U=999` in base 10 needs three digits; `U=1000` needs four. With `w=32,r=11`, **three passes** at shifts `0,11,22` are required, not two. Even though the last pass has only 10 bits, it still must run.

**3. Using floating-point logarithms for pass counts while ignoring rounding error.** For integers, use repeated integer division or bit-width formulas to avoid off-by-one errors at powers of `B`.

**4. Extracting negative digits with `value % base`.** Remainders can be negative; negative buckets cause out-of-bounds errors, and signed key ordering is not handled properly either.

**5. Using `Math.abs` to dodge negatives.** `Math.abs(Integer.MIN_VALUE)` fails to produce a positive `int`; moreover, absolute value does not preserve the desired ordering of negative numbers.

**6. Forgetting stability in each LSD pass.** If a bucket emits equal-digit elements in a different order, higher-digit passes can destroy lower-digit ordering; the LSD proof breaks down.

**7. Forgetting to reset the counting array between passes.** The next pass must recount on a different digit. Leftover counts corrupt distribution positions, causing out-of-bounds writes or dropped elements.

**8. Mismatching prefix and scatter directions.** With `next[b]` holding **bucket start positions**, scatter from **left to right** to maintain stability. If using bucket end positions, scan direction must change accordingly.

**9. Treating `d` as the entire cost.** Account for `O(B)` bucket setup, `O(n)` reads/writes per pass, cache effects, and input copying. Fewer passes do not guarantee lower total runtime.

**10. Shifting bits incorrectly.** In Java, `>>>` and `>>` behave differently when the sign bit is 1; `int` shift distances `≥32` are taken modulo 32. Keep `shift<32` and apply the right mask `B−1`.

**11. Confusing LSD with MSD.** LSD stably distributes the entire sequence from low digits upward; MSD partitions recursively by group with different rules. Do not copy formulas or stopping conditions between them without re-proving correctness.

**12. Applying radix to keys without an order-preserving representation.** For strings, floating-point numbers, composite keys, or custom comparators, define a digit mapping whose lexicographic order **matches the desired comparison relation**. You cannot grab raw `float` bits and assume arithmetic order holds, especially with negatives, `NaN`, or `−0.0`.

## 11. Practice Exercises

**Exercise 1 — Compute passes yourself.** For `U=999999`, compute `d` for `B=10`, `100`, `1000`. Using stable counting sort with `B` buckets per pass, evaluate `d(n+B)` for `n=100` and `n=100000`.

*Hint:* `6, 3, 2` passes respectively. When `n=100`, increasing `B` can cost more than saving passes helps.

**Exercise 2 — Trace base-10 LSD.** Run three passes on `[170,45,75,90,802,24,2,66]`; show how the order of equal-digit elements must be preserved and why complete ordering emerges after the hundreds pass.

**Exercise 3 — Choosing bit groups.** For 32-bit `int`, write the `(r,B,d)` table for `r=4,8,11,16`, and list pros/cons regarding cache and counting array size. Is one radix optimal on every machine? Explain.

**Exercise 4 — Proving stability.** Given prefix positions `next[b]` and a left-to-right source loop, prove two elements with the same digit appear in the destination in their exact input order. Deduce LSD correctness by induction.

**Exercise 5 — Signed numbers.** Write in hex the normalized keys of `Integer.MIN_VALUE`, `−1`, `0`, and `Integer.MAX_VALUE`. Explain why **unsigned** key order after XORing `Integer.MIN_VALUE` matches the original signed integer order.

*Hint:* `0x00000000`, `0x7FFFFFFF`, `0x80000000`, `0xFFFFFFFF`.

**Exercise 6 — Shift boundary case.** For `r=11`, determine how many useful bits exist in the `shift=22` pass. Why is that pass still required? What would Java do if the loop used `>>>32`?

**Exercise 7 — Comparing with counting sort.** Given `n=1,000,000` integers in `[0,99]`. Compare direct counting sort (`K=100` buckets) with fixed 32-bit radix sort using `B=256`; which avoids unnecessary passes? State the conditions for your conclusion.

**Exercise 8 — Testing.** Generate test data covering empty array, single element, all equal numbers, negative numbers, positive numbers, `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, and values sharing many digits. Compare every choice of `r` against `Arrays.sort`, and attach labels to duplicate keys to verify stability.

## 12. Process for Choosing a Radix on a New Problem

1. **Identify key type and desired order.** Non-negative integers, signed integers, strings, or other keys? Are stability and input immutability required?
2. **Determine key domain/width.** Is there a small finite `U`, or must all `w` bits be supported? If fixed-width bits, choose `B=2^r` suitable for shifting/masking.
3. **Compute pass count with the exact formula.** For non-negative `U>0`: `d=ceil(log_B(U+1))` (using integer math in implementation); for `w` bits: `d=ceil(w/r)`.
4. **Estimate total per-pass cost.** With stable counting sort over `B` buckets, budget `O(n+B)` per pass and `O(n+B)` auxiliary memory; multiply time by `d`.
5. **Choose a radix balancing memory/cache and passes.** Benchmark several candidate `r` values on representative data; never assume the largest `r` is fastest.
6. **Prove correctness and stability.** Each pass must preserve previous order among equal-digit elements; after `k` passes data is sorted by the `k` lowest digits; finally the whole key is sorted.
7. **Handle limits and exceptions.** Empty arrays, duplicates, negatives, bit shifts, varying lengths, input preservation, and output allocation cost.
8. **Differential testing.** Run multiple radices on the same input, compare against a reference sort, verify duplicate-key label ordering, and measure performance at realistic sizes.

**Completion criteria:** You can explain **why a larger radix yields fewer passes yet more buckets**, compute `d` for both bounded keys and `w`-bit keys, prove the role of stability in each LSD pass, choose `r` from `d(n+B)` costs, and write a Java 17+ implementation working cleanly on negative integers and boundary values.
