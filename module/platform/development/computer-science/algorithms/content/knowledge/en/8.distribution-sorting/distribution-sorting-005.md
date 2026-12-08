# MSD Radix Sort (Most Significant Digit First)

**MSD radix sort** (*Most Significant Digit radix sort*) is a **distribution sorting** algorithm: instead of directly comparing every pair of elements, it inspects **digits/key units from the most significant position to the least significant position**, distributes elements into **buckets** according to the current unit, and **recursively sorts each bucket separately** at the next position.

For non-negative decimal numbers, the “most significant digit” is the highest place value (thousands, hundreds, tens, ones...). For strings, it is the **leftmost** character. MSD is particularly well suited when many keys share prefixes: once two elements land in **different high-digit buckets**, their relative order is already settled; there is no need to inspect lower digits to compare those two groups.

This lesson covers the algorithm's mechanics, stable grouping via counting distribution, handling variable-length numbers and prefix-sharing strings, invariants/proofs, costs, differences from LSD radix sort, and runnable Java 17+ examples.

## 1. Model: Digits, Radix, and Precedence

Consider the sequence of non-negative integers:

```text
[170, 45, 75, 90, 802, 24, 2, 66, 45, 0]
```

Viewing them in a **three-digit** representation (conceptually padded with leading zeros for shorter numbers):

```text
170   045   075   090   802   024   002   066   045   000
 ^     ^     ^     ^     ^     ^     ^     ^     ^     ^
hundreds -> tens -> ones
```

MSD begins at the **hundreds place**:

- Group 0: 45, 75, 90, 24, 2, 66, 45, 0.
- Group 1: 170.
- Group 8: 802.

Groups are ordered by digit 0, 1, ..., 9. Because any number with hundreds digit 0 is smaller than any number with hundreds digit 1, the order **between groups is settled immediately**. However, group 0 still mixes 45, 75, 90, 24, 2, 66..., so we must inspect the **tens place inside group 0 alone**. Subgroups with multiple elements continue to be partitioned by the ones place.

**Radix R (base):** Using decimal digits, `R=10`; digits range from `0` to `9`. Using binary bytes, `R=256`; the key unit is a byte `0..255`. For strings of lowercase `'a'..'z'` only, a step has 26 valid characters **plus an end-of-string sentinel**.

The hallmark of MSD is: **process the highest digit first, then recurse within each prefix-sharing group**. You must never merge all elements back together to sort globally on the next digit while ignoring group boundaries, as that destroys the ordering decided by the higher digit.

## 2. Comparing MSD and LSD Radix Sort

| Criterion | MSD: High → Low Digit | LSD: Low → High Digit |
| --- | --- | --- |
| First digit examined | Most significant, e.g., hundreds place | Least significant, e.g., ones place |
| Pass organization | Partition into groups, then process **recursively inside each group** | Usually scans the entire sequence across each digit position |
| How order is preserved | High-digit groups are never mixed once formed | Each higher-digit pass must be **stable** to preserve lower-digit order |
| Can stop early per group? | Yes: groups with 0/1 element need no further splitting | Basic version passes over all digit positions |
| Variable-length strings | Can use an end-of-string sentinel ordered before all characters | Needs a padding/length convention to maintain desired order |
| Best suited for | Keys with shared prefixes, strings, branching on leading characters | Fixed-width keys, straightforward iterative stable passes |

**Common confusion:** If you group numbers by their highest digit and on the next step **combine all numbers** to sort the tens place globally, you are no longer running proper MSD. In MSD, the tens place must be processed **separately for each hundreds bucket**; each bucket is a contiguous slice of the array.

Both MSD and LSD can use **stable counting sort** per pass, though the role of stability and group management differ. MSD also has unstable in-place partitioning implementations; not every MSD variant automatically preserves the relative order of equal-key elements.

## 3. One Stable Distribution Pass Using Counters

Suppose we are processing the half-open slice **[lo, hi)** at a specific digit position with `R` buckets (`0..R-1`). To distribute stably:

1. **Count** how many elements have digit `d` into `count[d]`.
2. **Compute start positions** of bucket `d` as the sum of counts of buckets smaller than `d`:
   - `start[0]=0`.
   - `start[d]=count[0]+...+count[d-1]` for `d>0`.
3. Create `next[d]=start[d]`, the next free slot for bucket `d` (relative to `lo`).
4. **Scan the input slice from left to right**. For an element with digit `d`, place it at `aux[lo + next[d]]` and increment `next[d]`.
5. Copy slice `aux[lo..hi)` back into `a[lo..hi)`.
6. Recurse on each bucket containing at least two elements, at the **next digit position**, unless the key has ended.

At this point, all elements in bucket `d` sit contiguously, and every bucket `d` precedes any larger bucket. **Intra-pass stability** comes from scanning left to right and filling slots in increasing index order: two elements landing in the same bucket keep their relative order.

Example using the hundreds digit of `170, 45, 802, 24, 2`:

```text
hundreds:        1    0    8    0   0
count[0] = 3, count[1] = 1, count[8] = 1
start[0]=0, start[1]=3, start[8]=4

after scatter:  [45, 24, 2 | 170 | 802]
                  bucket0    b1     b8
```

Group 0 preserves **45 before 24 before 2**, matching their input order in that group. Later, group 0 is processed on its tens digit.

**No need to allocate 10 separate lists:** Using a single shared auxiliary array `aux`, `count`, and bucket start positions keeps groups in **contiguous slices**. This avoids excessive object allocation in Java.

## 4. MSD for Non-Negative Base-10 Integers

Assume all values lie in **[0, Integer.MAX_VALUE]**. If `max` is the maximum value, choose `place` as the largest power of 10 not exceeding `max`, always setting `place=1` when `max=0`.

The current digit of a number `x`:

```text
digit(x, place) = (x / place) % 10

place = 100  -> extracts hundreds digit
place = 10   -> extracts tens digit
place = 1    -> extracts ones digit
```

For `x=45` and `place=100`: `(45/100)%10=0`, which **implicitly treats missing leading digits as 0**. There is no need to convert numbers to strings and pad `'0'` characters. For **non-negative** numbers, fixed-width leading-zero representation preserves numeric order.

After distributing by `place`, the algorithm recurses on **each bucket** with `place/10`. When `place=1`, all digits have been examined; if a bucket has `≤1` element, no further recursion is needed.

**Special note:** Because the algorithm divides directly for decimal digits, **do not apply it directly to negative numbers**. In Java, negative division/remainder follows different rules, producing negative bucket indices that do not reflect signed order. To support negative `int` values, one sound approach is using a fixed binary key representation with `key = value ^ Integer.MIN_VALUE` and treating `key` as an **unsigned** byte sequence from high to low; this maps signed order onto unsigned key order. Another option is separating negative and non-negative groups with reversed magnitude order for negatives and careful handling of `Integer.MIN_VALUE`. The integer code in Section 9 explicitly **rejects negative numbers**.

## 5. MSD for Variable-Length Strings

For strings, the highest digit position corresponds to the **leftmost character**, followed by subsequent characters. A crucial issue arises: **one string may end before another**.

Desired lexicographic order (for lowercase ASCII):

```text
""  <  "a"  <  "an"  <  "ann"  <  "b"
```

If at depth `d` a string has run out of characters, it must carry an **end-of-string sentinel** smaller than every real character. In the Java example, we define:

- Bucket **0** = end of string at depth `d`.
- Buckets **1..26** = characters `'a'..'z'` at depth `d`.
- Strings in bucket 0 **do not recurse** because they have no more characters to inspect.
- Only buckets `1..26` with at least two elements are processed at depth `d+1`.

Comparing `"a"` and `"an"`:

1. At `d=0`, both have `'a'`, landing in the `'a'` bucket.
2. At `d=1`, `"a"` has ended so it enters bucket 0; `"an"` has `'n'` so it enters bucket 14.
3. Bucket 0 precedes bucket `'n'`, so `"a" < "an"` in the right order.

**Why is a sentinel mandatory?** Without an explicit rule for early string termination, code could index past the end of a string or produce wrong order: a string that is a **prefix** of another must precede the longer string in standard lexicographic order.

**Scope of the example:** The string code below accepts only **ASCII `'a'..'z'`** and empty strings. That keeps `R` small and ordering clear. Buckets `1..26` cannot be used verbatim for uppercase letters, Vietnamese diacritics, emojis, general Unicode characters, or locale-specific collation. For Unicode/Vietnamese, a **collation key** or actual collation rule must be defined to design appropriate bucketing; UTF-16/Unicode code point order does not match Vietnamese dictionary order.

## 6. Invariant and Proof of Correctness

One way to prove MSD correct is by induction on the **digit position being processed** and the bucket-slice structure.

**Distribution step invariant:**

- For each bucket `b`, every element in bucket `b`'s slice has the **same digit** at the current position.
- If `b<c`, all elements of bucket `b` lie **before** bucket `c` after distribution.
- Within each bucket, initial relative order is preserved if distribution is stable.
- Total element count across buckets equals the slice's initial count; every element is copied **exactly once**.

**Base case:** When no digits remain to inspect, or a slice has 0 or 1 element, that slice is already sorted on the remaining key suffix.

**Inductive step:** Assume all elements in the current slice share the same prefix prior to position `d`. Distributing by the digit at `d` places every smaller digit before every larger digit. Because **digit `d` takes precedence over all digits after `d`**, elements in different buckets never need to be compared: their inter-bucket order is already right. Within each bucket sharing the digit at `d`, recursion at position `d+1` sorts the suffixes. Concatenating buckets in ascending order yields a properly sorted slice.

**Preserving equal keys:** With a stable counting distribution implementation, two identical-key elements always enter the same bucket at every level and keep their relative order. In `int[]` or `String[]`, two identical values look indistinguishable; stability becomes clearly observable when sorting **records carrying keys and secondary IDs**. An in-place swapping MSD variant may be **unstable** while still sorting correctly.

### Why Does the Algorithm Terminate?

For non-negative integers, each recursive call reduces `place` from `10^d` to `10^(d-1)` down to `1`; there are finitely many digit positions (a non-negative `int` has at most 10 decimal digits). Buckets at each level are finite slices; recursion occurs only when a bucket has at least two elements and digits remain.

For strings, each recursive step increments character depth `d` by `1`. Every string has finite length; once exhausted, it enters sentinel bucket `0` and **does not recurse further**. Because groups are finite and branches descend only through existing characters, maximum depth is bounded by the longest string's length. Hence recursion always terminates algorithmically.

**Java execution limit:** Although mathematically finite, extremely long strings sharing long prefixes can cause deep recursion and trigger `StackOverflowError` on the JVM. When designing systems for very long keys, consider depth-limited recursion, an explicit stack, or hybrid strategies.

## 7. Complexity and Best/Worst Cases

Let:

- `n`: number of elements.
- `R`: number of buckets per pass.
- `w`: maximum number of digit positions to inspect (e.g., `≤10` for base-10 non-negative `int`; maximum length for strings).
- `G`: number of actual distribution calls on groups with `≥2` elements.

If one call processes `m` elements, **count + prefix + scatter + copy** costs **O(m+R)**. Total cost is:

```text
T = O(sum of distributed group sizes + R * G)
  <= O(n*w + R*G)
```

Each element belongs to **at most one group at any given depth**, so the sum of group sizes across one depth level never exceeds `n`. `G` reflects the cost of initializing counting arrays and scanning buckets per group—especially significant when `R` is large.

| Scenario | Time | Memory |
| --- | --- | --- |
| One pass distributing `m` elements over `R` buckets | `O(m+R)` | `O(m+R)` counting the slice's auxiliary array |
| MSD for `n` non-negative integers, `w` digits, `R=10` | `O(nw + R G)`; with fixed `R=10` often written `O(nw)` | Aux array `O(n)` + counters/stack `O(Rw)` |
| MSD for `n` strings, max length `w`, fixed `R=27` | `O(nw + R G)`; skips passes on singleton groups | Aux array `O(n)` + counters/stack `O(Rw)` |
| Many keys distinct at the very first digit | Few subgroups recurse, potentially near `O(n+R)` | Aux array + counters |
| Many identical keys with very long prefixes | Must descend through many positions before reaching sentinel | Stack depth up to `O(w)` |

**Interpretation:** With small fixed `R` and fixed `w` (such as up to 10 decimal digits for non-negative `int`), runtime is often considered **linear in `n`** under an `O(1)` integer operation/access model. With long keys, `w` is not constant: do not casually call the algorithm `O(n)` while ignoring digit-reading and recursion overhead.

**Comparison with comparison sorting:** Purely comparison-based algorithms have an `Ω(n log n)` worst-case lower bound for distinguishing `n` arbitrary keys. Radix sort leverages **digit key structure** and a finite digit alphabet, so it can run faster on fitting key domains; however, it requires auxiliary arrays, digit extraction, and often multiple passes.

**Trade-off between LSD and MSD:** LSD is usually simpler, iterates `w` passes over the entire array, and requires every pass to be stable; MSD can stop early on small buckets and suits prefix-heavy data, but is more complex to implement due to bucket slices, recursion, and termination rules.

## 8. Steps to Choose and Apply MSD

1. **Identify sorting keys and order:** Non-negative or signed? Strings in ASCII, Unicode, or collation? Numeric or character order?
2. **Determine radix `R` and digits:** Decimal `R=10`; bytes `R=256`; characters require a finite mapping and termination rule.
3. **Determine the highest digit:** For non-negative integers, pick the largest power of `R` needed. For strings, start at index `0`.
4. **Choose a distribution mechanism:** Stable counting distribution with an auxiliary array is a clean way to keep groups contiguous. In-place swapping saves space but is not inherently stable.
5. **Track bucket boundaries:** Using `start`/`count` arrays; never let one bucket's recursion touch outside its slice.
6. **Recurse only on groups with `≥2` elements and remaining characters/digits:** Bucket `0` denoting end-of-string must be skipped.
7. **Verify with tests:** empty array, single element, all equal values, many leading zeros, very large numbers, empty strings, prefix words, duplicate keys, invalid key domains.

Never inadvertently mix **numeric values** and **string representations**. For instance, `"10"` comes **before** `"2"` in character lexicographic order, whereas **10 is greater than 2** numerically. For integers, MSD must treat numbers as having the **same digit width** (conceptually leading-zero padded) or use a proper fixed-width binary representation; do not sort strings `"10"` and `"2"` and call it numeric sorting.

## 9. Complete Java 17+ Program

The program demonstrates **two standalone MSD implementations**:

- `sortNonnegativeIntegers` sorts non-negative `int[]` from highest decimal place down, automatically selecting the highest place, equivalent to leading-zero padding.
- `sortLowercaseWords` sorts `String[]` containing only `'a'..'z'` or empty strings in lexicographic order; the end-of-string sentinel is bucket `0`.

Both use a **shared auxiliary array**, counters, and bucket start positions. Input validation runs **before modifying the array**; invalid inputs throw `IllegalArgumentException` or `NullPointerException` accordingly. The program uses basic types and APIs and runs on Java 17+.

Save as **`MsdRadixSortDemo.java`**:

```java
import java.util.Arrays;
import java.util.Objects;

public class MsdRadixSortDemo {
    // Base 10: accepts non-negative integers only.
    public static void sortNonnegativeIntegers(int[] a) {
        Objects.requireNonNull(a, "array must not be null");

        int max = 0;
        for (int x : a) {
            if (x < 0) {
                throw new IllegalArgumentException("negative number: " + x);
            }
            if (x > max) {
                max = x;
            }
        }

        int place = 1;
        while (max / place >= 10) {
            place *= 10;
        }

        int[] aux = new int[a.length];
        msdIntegers(a, aux, 0, a.length, place);
    }

    // Process only the half-open slice [lo, hi).
    private static void msdIntegers(
            int[] a, int[] aux, int lo, int hi, int place) {
        if (hi - lo <= 1 || place == 0) {
            return;
        }

        final int radix = 10;
        int[] count = new int[radix];
        for (int i = lo; i < hi; i++) {
            int digit = (a[i] / place) % radix;
            count[digit]++;
        }

        int[] start = new int[radix];
        for (int d = 1; d < radix; d++) {
            start[d] = start[d - 1] + count[d - 1];
        }

        int[] next = start.clone();
        for (int i = lo; i < hi; i++) {
            int digit = (a[i] / place) % radix;
            aux[lo + next[digit]++] = a[i];
        }
        System.arraycopy(aux, lo, a, lo, hi - lo);

        if (place > 1) {
            for (int d = 0; d < radix; d++) {
                int from = lo + start[d];
                int to = from + count[d];
                if (to - from > 1) {
                    msdIntegers(a, aux, from, to, place / 10);
                }
            }
        }
    }

    // Strings: bucket 0 = end of string; buckets 1..26 = 'a'..'z'.
    private static int wordBucket(String s, int depth) {
        if (depth == s.length()) {
            return 0;
        }
        return s.charAt(depth) - 'a' + 1;
    }

    public static void sortLowercaseWords(String[] words) {
        Objects.requireNonNull(words, "array must not be null");
        for (String word : words) {
            Objects.requireNonNull(word, "word must not be null");
            for (int i = 0; i < word.length(); i++) {
                char c = word.charAt(i);
                if (c < 'a' || c > 'z') {
                    throw new IllegalArgumentException(
                            "only lowercase a-z: " + word);
                }
            }
        }
        String[] aux = new String[words.length];
        msdWords(words, aux, 0, words.length, 0);
    }

    // Process only slice [lo, hi) sharing prefix before depth.
    private static void msdWords(
            String[] words, String[] aux, int lo, int hi, int depth) {
        if (hi - lo <= 1) {
            return;
        }

        final int buckets = 27;
        int[] count = new int[buckets];
        for (int i = lo; i < hi; i++) {
            count[wordBucket(words[i], depth)]++;
        }

        int[] start = new int[buckets];
        for (int b = 1; b < buckets; b++) {
            start[b] = start[b - 1] + count[b - 1];
        }

        int[] next = start.clone();
        for (int i = lo; i < hi; i++) {
            int bucket = wordBucket(words[i], depth);
            aux[lo + next[bucket]++] = words[i];
        }
        System.arraycopy(aux, lo, words, lo, hi - lo);

        // Do not recurse into bucket 0 since strings have ended.
        for (int b = 1; b < buckets; b++) {
            int from = lo + start[b];
            int to = from + count[b];
            if (to - from > 1) {
                msdWords(words, aux, from, to, depth + 1);
            }
        }
    }

    public static void main(String[] args) {
        int[] numbers = {170, 45, 75, 90, 802, 24, 2, 66, 45, 0};
        sortNonnegativeIntegers(numbers);
        System.out.println("Numbers: " + Arrays.toString(numbers));

        int[] equal = {7, 7, 7, 7};
        sortNonnegativeIntegers(equal);
        System.out.println("Equal numbers: " + Arrays.toString(equal));

        int[] boundaries = {Integer.MAX_VALUE, 0, 1};
        sortNonnegativeIntegers(boundaries);
        System.out.println("Boundaries: " + Arrays.toString(boundaries));

        int[] emptyNumbers = {};
        sortNonnegativeIntegers(emptyNumbers);
        System.out.println("Empty numbers: " + Arrays.toString(emptyNumbers));

        String[] words = {"tea", "to", "a", "ten", "in",
                "inn", "", "tea", "i"};
        sortLowercaseWords(words);
        System.out.println("Words: " + Arrays.toString(words));

        String[] prefixes = {"an", "a", "ann", "", "an", "b"};
        sortLowercaseWords(prefixes);
        System.out.println("Prefixes: " + Arrays.toString(prefixes));

        String[] single = {"z"};
        sortLowercaseWords(single);
        System.out.println("Single word: " + Arrays.toString(single));
    }
}
```

Compile and run:

```bash
javac MsdRadixSortDemo.java
java MsdRadixSortDemo
```

Exact expected stdout:

```text
Numbers: [0, 2, 24, 45, 45, 66, 75, 90, 170, 802]
Equal numbers: [7, 7, 7, 7]
Boundaries: [0, 1, 2147483647]
Empty numbers: []
Words: [, a, i, in, inn, tea, tea, ten, to]
Prefixes: [, a, an, an, ann, b]
Single word: [z]
```

**Output explanation:**

- `2` and `24` precede `45` despite having fewer digits, because high-digit extraction **implicitly treats missing leading digits as 0**.
- Both copies of `45` appear twice; they are not lost across distribution passes.
- `Integer.MAX_VALUE=2147483647` has 10 digits, verifying the `place`-selection loop does not overflow `int`: `place` stops at `1,000,000,000`.
- `Arrays.toString(String[])` displays an empty string as an empty slot between bracket and comma, e.g. `[, a, i]`. That is the default formatting of `Arrays.toString`, not a null element.
- `"i"` precedes `"in"`, and `"in"` precedes `"inn"` because **end-of-string is ordered before any following character**.
- `"tea"` appears twice and both come before `"ten"`; `"to"` follows the `"te..."` group because `'o'` is greater than `'e'`.
- Empty and single-element arrays return validly without needing distribution.

### Why Does the Implementation Use an Auxiliary Array?

Counters and bucket positions only know the **number** of elements carrying each digit; they cannot move every element into place in situ without risking overwriting unread elements. The `aux` array supports stable scattering before copying the processed slice back. Every subgroup reuses **the same `aux` array of length `n`** instead of allocating a new auxiliary array per group. In exchange, `count`/`start`/`next` arrays are allocated in each recursive call; along one call path, the number of those arrays is proportional to recursion depth.

## 10. Common Mistakes and How to Avoid Them

1. **Sorting lower digits after merging all buckets back together:** Destroys high-digit priority. MSD must process **each bucket individually** before combining results.
2. **Not using uniform width for numbers:** Treating numbers directly as digit strings puts `"10"` before `"2"` even though `10 > 2`. Logically pad leading zeros or use fixed-width numeric keys.
3. **Failing to handle terminated numbers/strings:** When sorting strings, a shorter prefix word must precede a longer word; use sentinel `0` and do not recurse on that bucket.
4. **Recursing on the end-of-string bucket:** Identical exhausted strings have no characters left, yet recursing causes infinite calls or out-of-bounds indexing if not stopped properly.
5. **Mixing up slice bounds `[lo,hi)` and `[lo,hi]`:** The Java code uses half-open intervals, so `hi` is one past the last element and element count is `hi−lo`.
6. **Losing stable distribution:** To ensure stability, scan input left to right and increment each bucket's next free slot; arbitrary swapping is not inherently stable.
7. **Copying the wrong range from the auxiliary array:** Only execute `System.arraycopy(aux,lo,a,lo,hi-lo)` for the active slice; never overwrite other buckets' elements.
8. **Wrong bucket offset formula:** `start[d]` is the total number of elements with digit **strictly less than `d`**, excluding `count[d]` itself.
9. **Sorting negative numbers with the same `%10` division:** In Java, negative integers yield negative remainders, resulting in invalid buckets and wrong order. Preprocess/map keys properly or reject negatives like the sample code.
10. **Using huge buckets without accounting for cost:** Initializing and scanning `R` buckets per group costs `O(R)`. For Unicode or large keys, a more suitable distribution mechanism is needed.
11. **Concluding MSD is always faster than quicksort:** Actual performance depends on digit count `w`, alphabet size, group count, auxiliary memory, cache locality, and prefix distribution.
12. **Assuming every radix sort is stable:** Stability is a property of the **distribution mechanism**. MSD can be implemented via stable counting distribution or via unstable in-place partitioning.
13. **Using `charAt` without considering Unicode:** In Java, `char` is a UTF-16 code unit, which does not represent every Unicode code point directly, let alone Vietnamese collation rules.
14. **Ignoring depth limits on very long strings:** Recursion is finite yet may exceed the JVM's practical stack limit; use an appropriate implementation for unusually long keys.

## 11. Review Questions with Answers

**Question 1.** Given `[401, 12, 305, 39, 7]` viewed as three-digit numbers, what is the first grouping by the hundreds place?

**Answer:** Hundreds digit of `401` is `4`, of `12/39/7` is `0`, of `305` is `3`. After a stable pass: `[12, 39, 7 | 305 | 401]`, corresponding to buckets 0, 3, 4. Bucket 0 then needs tens/ones processing.

**Question 2.** Why must we not merge groups after partitioning by the highest digit to run a global tens-digit pass across the whole array?

**Answer:** Higher digits take precedence over lower digits. Merging groups can move elements with larger high digits before/after elements with smaller high digits in the wrong numeric order. MSD must keep high-digit buckets separate and process suffixes only within each bucket.

**Question 3.** Between `"a"` and `"an"`, how is the second character handled?

**Answer:** `"a"` has ended so it goes into end-of-string bucket 0; `"an"` has character `'n'` so it goes into bucket 14. Bucket 0 precedes bucket 14, so `"a" < "an"`.

**Question 4.** Given 1,000 non-negative `int` numbers, each up to 10 digits. Using fixed base 10, what is the typical complexity in `n`?

**Answer:** Each element is processed at most `w=10` levels; `R=10` is also fixed. Time can be described as `O(nw)`, which is linear in `n` when `w` is constant. However, bucket allocation/scanning and system overhead still affect practical runtime.

**Question 5.** Why does one stable counting distribution pass not reorder two records belonging to the same bucket?

**Answer:** We scan input from left to right and place each record into the bucket's next free slot; a record appearing earlier always receives a smaller index than a later record in the same bucket.

**Question 6.** Can negative elements in `int[]` be bucketed using the sample code's `(x/place)%10`?

**Answer:** No. Negative numbers can produce negative digits and an ordering incompatible with the defined unsigned representation. The sample rejects negative elements; supporting them requires redesigning the key transform (such as XORing the sign bit for a 32-bit unsigned key representation).

**Question 7.** Do two identical strings that both terminate at position `d` need deeper recursion?

**Answer:** No. Both belong to sentinel bucket 0; no digits remain to distinguish them. We must **not recurse into bucket 0** to terminate properly.

**Question 8.** With long strings sharing a 10,000-character prefix, even though MSD is proved to terminate, is there a Java implementation concern?

**Answer:** Yes. Recursion can become very deep and cause `StackOverflowError`. To support long keys, use an explicit stack or a depth-limited hybrid algorithm.

## Key Takeaways

MSD radix sort examines the **most significant digit/character first**, stably distributes elements into buckets by the current digit, and **recurses separately inside each bucket** on the next digit. Buckets with different higher digits are already in their final relative order and must not be merged back together. For non-negative integers, fixed-width digit representation via conceptual leading zeros preserves numeric order; for variable-length strings, an **end-of-string sentinel ordered before all characters** ensures shorter strings precede their extensions. One pass over `m` elements and `R` buckets takes `O(m+R)`; total time depends on processed digits, group count, and counter cost, while memory includes an auxiliary array plus the recursion stack.
