# Handling Negative Numbers, Key Lengths, and Character Order in Distribution Sorting

## 1. Why Do These Three Details Determine Correctness?

**Distribution-based sorting** exploits value-domain information or key structure rather than only comparing pairs of elements. Representative families include **counting sort**, **radix sort** (by key digits/positions), and **bucket sort** (grouping into buckets). Under sufficient assumptions, they can achieve linear or near-linear time in input size and key domain.

However, a solution that works for small non-negative integers or fixed-width strings can break when encountering:

- **Negative numbers:** using a value directly as a counting array index triggers negative indexing; extracting digits via division/remainder on negative integers does not produce non-negative digits as expected; the integer sign bit can cause radix sort to place negative numbers after positive numbers.
- **Variable-length keys:** for strings `"a"` and `"aa"`, lexicographic comparison must put `"a"` before `"aa"`. Arbitrarily padding with an unsuitable character or skipping missing positions produces wrong order.
- **Character ordering:** ordering by UTF-16 code units, Unicode code points, and natural-language rules (collation) **are not the same ordering**. `"Z"` precedes `"a"` in standard code order, whereas human-friendly ordering may differ.

This lesson does not aim to “patch” every variant with a single trick. The goal is to **specify keys, ordering relations, bucket/digit mappings, and stability conditions explicitly** before applying any distribution algorithm.

A correct sort must satisfy two postconditions: (1) the output sequence contains the exact same multiset of records/elements as the input; (2) elements are ordered according to the **chosen ordering relation**. If **stability** is required, equal-key records must also retain their relative order of appearance.

## 2. Choosing an Algorithm Based on the Key Domain

| Algorithm | Required Information | Typical Time | Typical Auxiliary Space | Common Pitfalls |
| --- | --- | --- | --- | --- |
| Counting sort | Integer keys in a small domain of `R` values | `O(n + R)` | `O(n + R)` for stable output | Negative keys, wide domain, index offset bugs |
| LSD radix sort | Keys decomposable into `d` digits in base `b`; each pass stable | `O(d(n + b))` | `O(n + b)` | Digit order, stability, signs, key length |
| MSD radix sort | Can group by character/digit from left to right | Depends on key length, bucket sizes, and implementation | Implementation-dependent | Early key termination, empty branches, memory/recursion |
| Bucket sort | Order-preserving mapping from keys into groups | Expected `O(n + k)` possible with suitable distribution and `k` buckets | `O(n + k)` | Negative mapping, bucket boundaries, skewed distribution |
| Comparison sort | Comparator defining a consistent order | Usually `O(n log n)` | Algorithm-dependent | Faulty comparator, unstable when stability needed |

Here `n` is the element count, `R` is the key domain width, `d` is the number of digit passes, `b` is the radix (number of digit values), and `k` is the number of buckets. Never claim counting sort is `O(n)` if `R` is huge; likewise, radix sort is not automatically `O(n)` when `d` grows with key representation length.

**First question before implementing:** are we sorting signed numbers, numeric strings, character strings, or multi-field records? These types can require different key mappings even when superficially written as text.

## 3. Counting Sort with Negatives: Shifting the Domain to Non-Negative Indices

Counting sort relies on key frequencies. For integers that may be negative, we do not index `count[x]` directly. Instead, find **`min`** and **`max`** of the sequence and map:

~~~text
index(x) = x - min
range    = max - min + 1
~~~

Since `min ≤ x ≤ max`, `index(x)` lies in `[0,range-1]` and is always non-negative. After counting, index `d` in `count` represents key `d + min`.

Example with `a = [-3, 2, -1, -3, 0]`:

~~~text
min=-3, max=2, range=6

value:      -3  -2  -1   0   1   2
index:       0   1   2   3   4   5
frequency:   2   0   1   1   0   1

result: [-3, -3, -1, 0, 2]
~~~

**Overflow note:** if `min = Integer.MIN_VALUE` and `max = Integer.MAX_VALUE`, computing `max-min+1` in `int` overflows, whereas the true count is `4,294,967,296` values—far too large for normal allocation. Cast to `long` **before subtracting**:

~~~java
long range = (long) max - (long) min + 1L;
long offset = (long) value - (long) min;
~~~

Convert `range`/`offset` to `int` only after confirming the domain is sufficiently small, non-negative, and valid. An algorithm that is mathematically correct yet tries to allocate a multi-billion-element counting array is still unusable in practice.

### Stable Counting Sort

When sorting plain `int`s, emitting each value per its count suffices to order the values. However, if elements are records `(score, id)` and you must keep the order of `id`s sharing the same `score`, you need **stable counting sort**:

1. Count frequencies of each key index.
2. Compute **inclusive prefix sums**: afterward `count[d]` equals the number of elements with key `≤ d`.
3. Scan the input **from right to left**; for a record with key `d`, place it at `--count[d]` in the output array.
4. Do not mutate key contents during distribution.

Reverse scanning preserves stability when using inclusive end boundaries: a later record fills the rightmost available slot first, while an earlier record fills a slot to its left. If you instead use **exclusive** prefix sums as bucket start indices, scan from left to right and increment the pointer after placement; both variants are stable when implemented consistently.

**Complexity:** `O(n+R)` time, `O(n+R)` memory when a stable output array is needed. With negative keys, accumulating counts in `int` is safe for valid Java array lengths `n`, yet computing the key-domain width must still use `long`.

### When Should Counting Sort Be Avoided?

If `n=100` yet keys range from `-2,000,000,000` to `2,000,000,000`, `R` dwarfs `n`; shifting offsets fixes negative indices **but does not fix memory cost**. Consider fixed-pass radix sort, comparison sorting, or coordinate compression if suitable for downstream operations.

## 4. Radix Sort on Signed Integers: Order-Preserving Key Transform

Radix sort orders keys through multiple digit-distribution passes. In **LSD radix sort** (least significant digit first), we move from the **least significant** digit to the **most significant**. Each pass must use a **stable** sort; otherwise, ordering established on less significant digits is destroyed.

For fixed-width **non-negative** integers, you can use digits `0..9` or 8-bit bytes `0..255`. However, for Java signed `int`s in two's complement, sorting raw bytes as unsigned values puts negative numbers (whose sign bit is `1`) **after** non-negative numbers. That is the opposite of signed ascending order.

### Flipping the Sign Bit via XOR

A convenient transform for **Java 32-bit `int`** is:

~~~java
int key = value ^ Integer.MIN_VALUE;
~~~

`Integer.MIN_VALUE` has its highest sign bit set to `1` and all other bits `0`. XOR flips that exact bit, mapping **signed** integer order onto 32-bit **unsigned** order:

| `int` Value | Bits After XOR (hex) | Position in Unsigned Order |
| --- | --- | --- |
| `Integer.MIN_VALUE` | `0x00000000` | Smallest |
| `-1` | `0x7FFFFFFF` | End of negative group |
| `0` | `0x80000000` | Start of non-negative group |
| `Integer.MAX_VALUE` | `0xFFFFFFFF` | Largest |

We **never** alter the output values; XOR is used solely when extracting digits for distribution. Each digit at pass `shift = 0, 8, 16, 24`:

~~~java
int digit = ((value ^ Integer.MIN_VALUE) >>> shift) & 0xFF;
~~~

`>>>` is Java's **unsigned right shift**, and `& 0xFF` extracts one byte in `0..255`. After four stable passes, the `int` values are sorted in signed ascending order, including `Integer.MIN_VALUE`, duplicate negatives, and `Integer.MAX_VALUE`.

### Why Are Four Stable Passes Sufficient?

After pass 0 (lowest byte), the sequence is ordered by byte 0. After stable pass 1, it is ordered by the **pair** of lowest bytes; stability preserves byte-0 order whenever byte 1 ties. Continuing through byte 3 sorts the entire 32-bit transformed key in unsigned order, which the XOR aligns with original signed `int` order. Each pass uses counting distribution across 256 buckets.

For 32-bit `int`, total time is `O(4(n+256)) = O(n+256)` and auxiliary space is `O(n+256)`. This relies on **fixed key width**. For arbitrary-length keys, pass count `d` is not constant and must be written `O(d(n+b))`.

### Alternative: Distributing Negatives and Non-Negatives Separately

You can separate negative and non-negative values, sort each group, and concatenate **negatives first, non-negatives second**. Within negatives, however, ordering must be handled properly: by **absolute magnitude**, larger magnitudes must come first (e.g., `-12` before `-3`). In Java, `Math.abs(Integer.MIN_VALUE)` stays negative because `+2,147,483,648` does not fit in `int`. Computing magnitudes safely requires widening to `long` or using a bit transform as above.

XOR works well for fixed-width `int`s; never apply `value ^ Integer.MIN_VALUE` verbatim to `long`, `BigInteger`, floating-point numbers, or decimal numeric strings. Each type requires its own key design.

## 5. Numeric Keys Represented as Strings: Numeric vs. Lexicographic Order

Distinguish **character strings** from **numeric values**:

- Lexicographic character comparison: `"10"` precedes `"2"` because `'1' < '2'`.
- Numeric value comparison: `2` precedes `10`.
- `"02"` and `"2"` may represent the **same numeric value** yet are unequal strings; sorting records requires a rule for leading zeros.
- `"-12"` and `"-3"`: character-wise after `'-'`, `'1' < '3'` puts `"-12"` before `"-3"`; that happens to match numeric order here, yet you cannot generalize ordinary character comparison to all negative numeric strings (for example, `"-2"` vs. `"-10"` gives the wrong arithmetic order).

If strings are **canonical non-negative decimal integers** (no extraneous leading zeros except `"0"`), numeric comparison is equivalent to:

1. Shorter strings (fewer digits) come first.
2. At equal length, compare lexicographically across digits `0..9`.

For **negative numeric strings**, place negatives before non-negatives; between two negative numbers, compare absolute magnitudes in **reverse**, without converting to `int`/`long` if numbers can be arbitrarily long. Input might also contain `'+'`, `"-0"`/`"0"`, whitespace, or extra zeros; normalization, equality, and stability rules must be specified upfront.

Never strip `'-'` and radix-sort all strings like positive numbers: that would sort `-3` before `-12` since `3 < 12`, reversing true integer order.

## 6. Variable-Length Strings: End-of-String Sentinel and Prefix Order

Lexicographic order over **the same alphabet** is defined as:

1. Compare characters/key units from left to right.
2. At the first differing position, the string with the smaller character comes first.
3. If one string is a proper prefix of the other, the **shorter string comes first**.

Example:

~~~text
"" < "a" < "aa" < "ab" < "aba" < "b" < "bat"
~~~

If a distribution algorithm requires every key to have fixed length `L`, shorter strings need a representation for missing positions. For standard lexicographic order, choose an **end-of-string (EOS) sentinel** strictly smaller than every valid character. Then:

~~~text
alphabet: EOS=0, 'a'=1, 'b'=2, ..., 'z'=26

"a"   -> ['a', EOS, EOS, ...]
"aa"  -> ['a', 'a', EOS, ...]
"ab"  -> ['a', 'b', EOS, ...]
""    -> [EOS, EOS, ...]
~~~

After processing from left to right at key significance levels, EOS ensures shorter prefix strings precede longer ones. You do not need to actually append EOS to strings: simply have the digit extractor return `0` when the position exceeds string length.

**Condition:** EOS must precede all valid characters in key order. Padding arbitrarily with `'z'` or spaces can break ordering. If `U+0000` itself is permitted in data, do not reuse `U+0000` ambiguously as EOS; use a distinct digit (such as `codepoint + 1`) when memory permits.

### LSD Radix Sort for Variable-Length Strings

With a small character set (e.g., `a..z`), you can process from position `L-1` down to `0`, where `L` is the **maximum length**. At position `p`, the digit is:

~~~text
digit(s,p) = 0                   if p >= length(s)
digit(s,p) = s[p] - 'a' + 1      if 'a' <= s[p] <= 'z'
~~~

Each pass uses **stable** counting sort on the current digit. Because EOS is smallest, after pass `p=0` the final order is lexicographic order over `a..z`, including empty strings and prefix-related strings.

With alphabet size `b` and `L` positions, simple LSD takes **O(L(n+b))** time and `O(n+b)` auxiliary space, potentially spending effort reading missing positions on very short strings. Its advantage is ease of verification when `L` and `b` are small. Drawbacks include needing to validate the alphabet, ensuring every pass is stable, and avoiding huge `b` allocations when many characters rarely occur.

### MSD Radix Sort for Strings

**MSD radix sort** distributes by the most significant character first, then continues sorting only **buckets sharing a prefix** on the next character. Upon reaching EOS, the string has terminated and needs no deeper distribution. MSD suits keys with shared prefixes and varying lengths, though care is needed for early termination, size-0/1 buckets, recursion depth, and very long strings.

**LSD vs. MSD:** both can yield identical lexicographic order when properly designed. Never claim they have identical costs, since LSD typically inspects every string up to `L` positions while MSD branches per prefix group and implementation details differ.

## 7. What Does “Character Order” Actually Mean?

This is where distribution algorithms are most easily misunderstood for text. Before assigning digits or buckets to characters, choose **one order definition**.

### 7.1 ASCII or Restricted Alphabets

When data is guaranteed to contain only lowercase ASCII `'a'..'z'`, you can map `'a'=1,...,'z'=26` (`EOS=0`). Then code-unit lexicographic order matches English lowercase alphabetical order. This is the deliberate restriction of the Java demo below—**not a general solution for Vietnamese or Unicode**.

Once uppercase letters, digits, or punctuation appear, code-unit order can surprise you: in Java, `"Z".compareTo("a") < 0`. For case-insensitive sorting, define case folding and tie-breaking explicitly; calling `toLowerCase()` without specifying a `Locale` or handling Unicode may violate business requirements.

### 7.2 Java `String.compareTo` and UTF-16 Code Units

Java `String` stores and compares **UTF-16 code units** (`char`), not Unicode code points by default. For characters outside the Basic Multilingual Plane, a code point is encoded as a **surrogate pair**. Therefore:

- `String.length()` counts UTF-16 code units, not necessarily Unicode code points or user-perceived “characters”.
- `String.charAt(i)` returns a `char`, which may be half of a surrogate pair.
- `String.codePoints()` or `codePointAt(...)` iterates by code point (using UTF-16 indices carefully).
- `String.compareTo` order can **differ** from code point order: `U+1F600` begins with high surrogate `0xD83D`, which is smaller than `U+E000` in UTF-16 code-unit order even though `U+1F600 > U+E000` as code points.

If the specification requires “matching Java's `String.compareTo`”, radix sort must process **UTF-16 code units in their order**; if it requires code points, extract code points and design a matching mapping. Never mix code-point length with UTF-16 `charAt` indexing.

### 7.3 Vietnamese, Diacritics, and Language Rules

Natural-language text sorting is even subtler:

- Accented characters can exist in **precomposed** Unicode (e.g., `U+00E9`) or a base letter plus **combining diacritics** (e.g., `U+0065 U+0301`). Two visually identical strings can consist of different code point sequences.
- Distinguishing case, base letters, tone marks, and Vietnamese alphabet rules is a **collation** requirement, not simple code-unit comparison.
- In Java, you can use `java.text.Normalizer` for NFC/NFD normalization when needed, and `java.text.Collator` with `Locale.forLanguageTag("vi-VN")` for locale-aware comparison. Always test under your target locale/JDK and configure collation strength for diacritic/case sensitivity per requirements.
- What a user perceives as one “character” can span multiple code points (a grapheme cluster). Sorting by code point alone does not automatically produce valid name/language order.

If a task requires natural Vietnamese order or complex naming rules, **comparison sorting via `Collator`/`Comparator`** is usually simpler and far easier to guarantee correct than a custom radix sort. Using radix sort for collation requires building verified order-preserving collation keys, not assigning arbitrary per-`char` indices.

## 8. Bucket Sort with Negative Values and Interval Boundaries

Bucket sort partitions the key domain into ordered intervals, sorts each bucket with an appropriate algorithm, and concatenates buckets in ascending order. What matters is not merely “equal-sized splits” but that **every key in an earlier bucket is ≤ every key in a later bucket**.

For integer keys and bucket width `w > 0`, one mapping is:

~~~text
bucket(x) = floor((x - min) / w)
~~~

Here `min` is a lower bound of the domain containing all values, and subtraction/division must avoid overflow. For negative numbers, distinguish **floor** from Java integer division: Java truncates toward zero. For example, `-1/10` is `0` in Java, whereas `Math.floorDiv(-1,10)` is `-1`. When a bucket mapping spans both negative and positive values, this difference sends keys into wrong buckets. Build the formula in a wide type, use `Math.floorDiv` when flooring is intended, or shift by `min` to make the difference non-negative before controlled division.

For real numbers, a common formula is `bucket = floor(k × (x-min)/(max-min))` for `min≤x≤max`, clamping the upper index when `x=max` if it yields `k`. Handle `max=min` separately to avoid division by zero. `NaN` and infinities do not belong to ordinary finite real ordering; define a policy before bucketing.

**Complexity:** if data is nearly uniform and each bucket holds few elements, bucket sort can reach expected time near `O(n+k)` with a suitable in-bucket sort. If all elements land in one bucket sorted by insertion sort, worst-case time can be `O(n²)`. Never claim `O(n)` without stating distribution assumptions and internal bucket-sorting cost.

**Stability:** for bucket sort as a whole to be stable, distribution must preserve arrival order inside each bucket and the internal sorter must be stable on equal keys. Bucket sort is not inherently stable simply because it is called a “distribution sort”.

## 9. Java 17+: Three Runnable and Verifiable Examples

The following program covers three distinct scenarios:

1. **Counting sort with negatives** using an offset from `min`, computing domain width in `long`, and rejecting overly wide domains for the demo.
2. **LSD radix sort for signed `int`**, four passes over 256 buckets, using sign-bit XOR.
3. **LSD radix sort for variable-length strings**, accepting only lowercase ASCII `'a'..'z'` with `EOS=0`. It does not pretend to support general Vietnamese or Unicode collation.

Every distribution pass is **stable**: counting sort scans backward with inclusive prefix sums, while both radix methods use exclusive prefix sums and scan forward through the source.

Save as **DistributionKeysDemo.java**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public class DistributionKeysDemo {
    private static final long MAX_COUNT_RANGE = 1_000_000L;

    static int[] countingSortSigned(int[] input) {
        Objects.requireNonNull(input, "input");
        if (input.length == 0) {
            return new int[0];
        }

        int min = input[0];
        int max = input[0];
        for (int x : input) {
            min = Math.min(min, x);
            max = Math.max(max, x);
        }

        long range = (long) max - (long) min + 1L;
        if (range > MAX_COUNT_RANGE) {
            throw new IllegalArgumentException("range too large for counting sort");
        }

        int[] count = new int[(int) range];
        for (int x : input) {
            int digit = (int) ((long) x - (long) min);
            count[digit]++;
        }

        // Inclusive prefix sums: count[d] is the end of bucket d.
        for (int d = 1; d < count.length; d++) {
            count[d] += count[d - 1];
        }

        int[] result = new int[input.length];
        for (int i = input.length - 1; i >= 0; i--) {
            int digit = (int) ((long) input[i] - (long) min);
            result[--count[digit]] = input[i];
        }
        return result;
    }

    // Four passes, each inspecting 8 bits of the sign-flipped key.
    static int[] radixSortSigned(int[] input) {
        Objects.requireNonNull(input, "input");
        int[] source = input.clone();
        int[] target = new int[source.length];

        for (int shift = 0; shift < 32; shift += 8) {
            int[] start = new int[256];

            for (int x : source) {
                int digit = ((x ^ Integer.MIN_VALUE) >>> shift) & 0xFF;
                start[digit]++;
            }

            // Exclusive prefix sums: start[d] is the start position of bucket d.
            int offset = 0;
            for (int d = 0; d < start.length; d++) {
                int amount = start[d];
                start[d] = offset;
                offset += amount;
            }

            // Forward scan: values sharing a digit keep their previous order.
            for (int x : source) {
                int digit = ((x ^ Integer.MIN_VALUE) >>> shift) & 0xFF;
                target[start[digit]++] = x;
            }

            int[] temporary = source;
            source = target;
            target = temporary;
        }
        return source;
    }

    // Supports only lowercase ASCII strings a..z, including empty string.
    private static int digitAt(String s, int position) {
        return position < s.length() ? s.charAt(position) - 'a' + 1 : 0;
    }

    static String[] lsdLowercase(String[] input) {
        Objects.requireNonNull(input, "input");
        int maxLength = 0;
        for (String word : input) {
            Objects.requireNonNull(word, "word");
            maxLength = Math.max(maxLength, word.length());
            for (int i = 0; i < word.length(); i++) {
                char c = word.charAt(i);
                if (c < 'a' || c > 'z') {
                    throw new IllegalArgumentException("only a-z supported");
                }
            }
        }

        String[] source = input.clone();
        String[] target = new String[source.length];

        for (int position = maxLength - 1; position >= 0; position--) {
            int[] start = new int[27]; // 0=EOS, 1..26='a'..'z'

            for (String word : source) {
                start[digitAt(word, position)]++;
            }

            int offset = 0;
            for (int d = 0; d < start.length; d++) {
                int amount = start[d];
                start[d] = offset;
                offset += amount;
            }

            for (String word : source) {
                target[start[digitAt(word, position)]++] = word;
            }

            String[] temporary = source;
            source = target;
            target = temporary;
        }
        return source;
    }

    public static void main(String[] args) {
        int[] signed = {-3, 2, -1, -3, 0};
        System.out.println("counting = " +
                Arrays.toString(countingSortSigned(signed)));
        System.out.println("original = " + Arrays.toString(signed));

        int[] wide = {
                Integer.MAX_VALUE, -1, 0, Integer.MIN_VALUE, 7, -7
        };
        System.out.println("radix = " +
                Arrays.toString(radixSortSigned(wide)));

        String[] words = {"bat", "a", "ab", "", "aba", "aa", "a", "b"};
        String[] sortedWords = lsdLowercase(words);
        System.out.println("strings = " + Arrays.toString(sortedWords));
        System.out.println("first is empty = " + sortedWords[0].isEmpty());
        System.out.println("UTF16 Z before a = " + ("Z".compareTo("a") < 0));

        try {
            lsdLowercase(new String[]{"a", "é"});
        } catch (IllegalArgumentException ex) {
            System.out.println("unsupported = " + ex.getMessage());
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac DistributionKeysDemo.java
java DistributionKeysDemo
~~~

**Exact stdout** (in the `"strings"` line, the leading empty slot represents the empty string):

~~~text
counting = [-3, -3, -1, 0, 2]
original = [-3, 2, -1, -3, 0]
radix = [-2147483648, -7, -1, 0, 7, 2147483647]
strings = [, a, a, aa, ab, aba, b, bat]
first is empty = true
UTF16 Z before a = true
unsupported = only a-z supported
~~~

### Why the Code Is Correct

- `countingSortSigned` checks for an empty array before reading `input[0]`; computes `min`/`max` from the data, checks `range` in `long` before allocating; cost `O(n+R)`. `MAX_COUNT_RANGE` is a **memory safeguard policy for the example**, not a mathematical limit of counting sort.
- In `countingSortSigned`, inclusive prefix sums and the backward loop pinpoint each element's slot. For records sharing the same key, the exact same mechanism preserves record order if full records are distributed instead of just `int` arrays.
- `radixSortSigned` only transforms the key representation when extracting digits without altering `x`; after four stable passes, unsigned order of the XORed key equals ascending signed `int` order. Extreme negatives avoid `Math.abs`, preventing magnitude overflow.
- `lsdLowercase` validates every character against the alphabet before extracting digits; missing positions receive `EOS=0`. Each distribution pass is stable, yielding lexicographic order on `a..z` even across variable lengths. Both copies of `"a"` appear twice.
- All three methods **do not mutate the input array**. That costs `O(n)` output space, while making the API contract clean to test.
- Java's `String.compareTo` compares UTF-16 code units, so `"Z" < "a"` holds in code order; `lsdLowercase` **deliberately rejects** `"é"` instead of falsely claiming unsupported Unicode semantics.

### Cost Analysis

| Method | Time | Auxiliary Space (incl. output) | Condition |
| --- | --- | --- | --- |
| `countingSortSigned` | `O(n+R)` | `O(n+R)` | `R≤1,000,000` per example policy |
| `radixSortSigned` | `O(4(n+256))` | `O(n+256)` | 32-bit `int`, four stable passes |
| `lsdLowercase` | `O(L(n+27) + total validation length)` | `O(n+27)` | Lowercase `a..z` only, `L` max length |

String LSD can waste work on highly skewed lengths because every string participates at every position up to `L`; with many short strings and one very long string, consider MSD or comparison sorting.

## 10. Comparing Approaches Across Different Data Types

| Data and Goal | Suitable Approach | What to Avoid |
| --- | --- | --- |
| One million integers in `[-100,100]` | Counting sort with offset `100`; `R=201` | Do not index `count[x]` when `x` is negative |
| One million arbitrary `int`s, ascending | 4-pass byte radix with sign-bit XOR, or comparison sort | Do not allocate `count` spanning the full 32-bit domain |
| Records with negative `score` keeping `id` order on ties | **Stable** counting sort if `R` is small; stable radix if domain is wide | Do not use unstable distribution |
| Strings `"a"`, `"aa"`, `"ab"`, `""` over `a..z` | Stable LSD with `EOS=0` or string MSD | Do not pad with large characters |
| Numeric strings `"2"`, `"10"`, `"0010"` needing **numeric order** | Normalize then sort by length/digits with tie rule; or parse to numbers if in range | Do not use character order as numeric order |
| Vietnamese names needing natural language order | Locale-appropriate `Collator`, testing diacritic/case rules | Do not treat raw UTF-16 or ASCII as name order |
| Unicode strings needing code-point order | Extract code points and pick a code-point-based algorithm | Do not equate `charAt` with code points |
| Uniform reals on a finite interval | Bucket sort if mapping/boundaries and bucket handling are right | Do not overlook `x=max`, `NaN`, or infinity |
| Very small array or unknown key domain | Standard comparison sort | Do not overcomplicate with radix/counting |

**Practical rule:** start with a clear reference comparator to establish expected output; switch to a distribution algorithm only when performance/memory benefits are significant and you have proved the bucket/digit mapping **preserves that exact reference order**.

## 11. Common Pitfalls and How to Detect Them

1. **Using negative numbers directly as `count` indices:** throws exceptions; use an offset from `min` and prevent subtraction overflow.
2. **Allocating by `max-min` in `int`:** extreme values overflow; compute `range` in `long` and check capacity first.
3. **Calling `Math.abs` on `Integer.MIN_VALUE`:** result stays negative; compute magnitude in `long` or use a sign-bit transform.
4. **Radix-sorting signed `int`s as unsigned without flipping the sign bit:** negative numbers appear after non-negatives in ascending order.
5. **Unstable radix passes:** later passes scramble digit order from earlier passes, yielding wrong output even though each pass looks “grouped”.
6. **Extracting digits with `%` on negatives without sign handling:** bucket indices can become negative; never treat negative remainders as `0..b-1` digits.
7. **Padding missing string positions with arbitrary characters:** `"a"` can order wrongly against `"aa"`; use an EOS smaller than all alphabet characters.
8. **Assuming all strings share the same length:** calling `s.charAt(position)` when `position≥s.length` fails; check length first.
9. **Confusing numeric order and lexicographic order:** `"10"` precedes `"2"` character-wise yet follows `"2"` numerically.
10. **Assuming `String.length()` equals visible character count:** Unicode has surrogate pairs and combining marks; `char` and code point are not equivalent.
11. **Using code-unit order to sort Vietnamese names:** violates language rules; pick collation matching the specification.
12. **Overlooking the maximum element when bucketing:** `x=max` can yield index `k`, out of bounds for `0..k-1`; clamp or handle endpoints explicitly.
13. **Claiming every bucket sort is `O(n)`:** cost depends on data distribution and per-bucket sorting.
14. **Failing to test multiset preservation and stability:** output that looks ascending can still drop records or invert equal-key order.

## 12. Property-Based Testing and Edge-Case Suite

### General Invariants

- **Multiset preservation:** every value/record appears in output the exact number of times it appeared in input.
- **Sorted order:** after sorting by key, `key(out[i]) ≤ key(out[i+1])` under the **chosen comparator**, not intuition.
- **Stability when required:** two equal-key records retain their relative input order.
- **Digit bounds:** every digit used as an index must lie in `[0,b-1]`.
- **For LSD:** each pass is stable and after pass `j`, the sequence is sorted by the `j` least significant digits processed.
- **For signed radix:** unsigned order of `(value ^ Integer.MIN_VALUE)` matches signed order of `value`.
- **For strings:** if `s` is a proper prefix of `t`, `s` must appear before `t` in lexicographic order.

### Suggested Test Cases

| Input | Result or Behavior to Verify |
| --- | --- |
| `[]` | All three demo functions return empty arrays |
| `[-3,2,-1,-3,0]` | `[-3,-3,-1,0,2]` |
| `[Integer.MIN_VALUE,0,Integer.MAX_VALUE,-1]` | `[Integer.MIN_VALUE,-1,0,Integer.MAX_VALUE]` via radix |
| `[-1,-1,-1]` | Preserves all three copies |
| `[1,1,1]` | Counting sort with `R=1` works |
| `[Integer.MIN_VALUE,Integer.MAX_VALUE]` with `countingSortSigned` | Reports domain too wide; does not allocate a giant array |
| `["a","aa","ab",""]` | `["","a","aa","ab"]` |
| `["b","bat","a","a"]` | `["a","a","b","bat"]`, no duplicates lost |
| `["Z"]` or `["é"]` with `lsdLowercase` | Rejected as outside alphabet `a..z` |
| Null array or null string element | Rejected by `Objects.requireNonNull` |
| Numeric strings `["2","10"]` | Numeric order differs from lexicographic order; spec must choose |
| `U+1F600` and `U+E000` | Test to expose UTF-16 vs. code-point order differences |

You can generate random `int` arrays (including negatives and duplicates) and compare `radixSortSigned` against a copy sorted with `Arrays.sort`. For `countingSortSigned`, test arrays whose `range` fits the declared limit. For `lsdLowercase`, compare against `Arrays.sort` on copies of `a..z` and empty strings; both must produce identical lexicographic order across the supported domain.

### Practice Exercises

1. Write stable counting sort for records `(score,id)` with `score` from `-5` to `5`. Verify `id` order is preserved for tied scores.
2. Given `[-10,-1,0,4,-2]`, list the order of keys `x ^ Integer.MIN_VALUE` and explain why all four byte passes must be stable.
3. Trace LSD radix sort on `["ab","a","b","", "aba"]` with `EOS=0, a=1, b=2`. Write the list after each position from right to left.
4. Given numeric strings `["2","10","02","-10","-2"]`. State how to sort **numerically** vs. **character-wise**; specify explicitly how `"02"` and `"2"` tie numerically.
5. Explain why `"😀"` (`U+1F600`) vs. `U+E000` can sort differently under UTF-16 vs. code points. If the task is sorting Vietnamese names, explain why code-point order alone is still insufficient.
6. Design bucket sort on `[-20,20]` with bucket width `10`; determine the bucket for every value, including `-20`, `-1`, `0`, `20`, and boundary values.
7. Estimate counting sort cost when `n=1,000` and `R=10`, `R=10^6`, `R=2^32`; choose an appropriate algorithm instead of relying on the “linear” label.

**Conclusion:** in distribution sorting, speed cannot be separated from **key semantics**. Negative numbers need sound non-negative, overflow-free mappings; variable-length strings need key-termination rules; character order requires explicitly specifying ASCII/UTF-16/code point/collation. Only when those properties hold—with stable passes where needed—do counting sort, radix sort, and bucket sort deliver results that are both correct and fast.
