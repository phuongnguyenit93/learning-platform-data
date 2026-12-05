# Radix sort by passes, radix, and key length

Radix sort sorts data by processing each digit or each group of bits of the key. Instead of directly comparing every pair of elements, the algorithm classifies elements according to a small part of the key, repeating over multiple passes until all required positions have been processed.

The three factors that determine the cost of radix sort are:

- \(n\): the number of elements to sort.
- \(r\): the radix (base), i.e., the number of possible values of a single digit.
- \(d\): the number of digits or the number of passes needed to represent the key.

If each pass uses a stable classification algorithm with \(\Theta(n+r)\) time, the total time of LSD radix sort is:

\[
\boxed{T(n,d,r)=\Theta(d(n+r)).}
\]

Auxiliary space is usually:

\[
\boxed{S(n,r)=\Theta(n+r).}
\]

Therefore, radix sort can run in linear time in \(n\) when the number of passes and the radix are kept appropriate. However, if keys are long or the radix is too large, both the number of passes and the cost per pass increase. One cannot conclude that radix sort is always \(O(n)\) without stating the key length and the radix.

This lesson belongs to the **Computer Science Algorithm Analysis** course, which studies the correctness, time, and space of algorithms with respect to input size. We will model radix sort in terms of passes, radix, and key length; explain the role of stability; analyze how to choose the radix; apply it to integers and strings; and then compare it with comparison-based sorting algorithms.

After this lesson, you will be able to:

- Explain the principle of radix sort and distinguish LSD from MSD.
- Determine the number of passes from the key length and the radix.
- Derive the \(\Theta(d(n+r))\) time bound and \(\Theta(n+r)\) space bound for LSD radix sort using stable counting sort.
- Explain why each LSD pass must be stable.
- Prove correctness using an invariant after each pass.
- Analyze the effect of increasing or decreasing the radix.
- Apply radix sort to integers, binary keys, strings, and records with keys.
- Clearly state assumptions regarding key size, digit extraction, and data copying cost.

## 1. Principle of radix sort

A key is viewed as a sequence of digits in a base (radix) \(r\). Each digit takes one of \(r\) values:

\[
0,1,\ldots,r-1.
\]

For example, the number \(4725\) in decimal has four digits:

\[
4,\ 7,\ 2,\ 5.
\]

In binary, the same value is represented using bits \(0\) and \(1\). In base \(256\), each digit can correspond to one byte.

Radix sort classifies elements according to the digits of the key. After processing enough positions, the ordering by individual digits combines into the ordering of the entire key.

### Two main processing directions

- **LSD radix sort (Least Significant Digit):** processes from the least significant digit to the most significant digit, typically from right to left.
- **MSD radix sort (Most Significant Digit):** processes from the most significant digit to the least significant digit, typically from left to right, and then continues recursively or classifies within each group.

LSD usually uses a stable classification step for each pass. MSD partitions data into groups by prefix; it can stop early on groups whose keys are already distinct or have no remaining digits.

This lesson focuses on LSD radix sort using stable counting sort, because this form yields a clear time formula in terms of \(n\), \(r\), and \(d\).

## 2. Parameters that determine complexity

Let:

- \(n\): the number of keys.
- \(r\): the radix of each digit.
- \(d\): the number of digits to process.
- \(U\): the maximum key value, if keys are non-negative integers.
- \(B\): the number of bits needed to represent a key, if bit groups are used.

If keys are integers in the range \([0,U]\), the number of digits in base \(r\) is:

\[
\boxed{
d=\left\lceil\log_r(U+1)\right\rceil.
}
\]

If all keys are equal to \(0\), no classification pass is needed; in standard analyses we assume \(U\geq1\).

If keys have fixed length \(B\) bits and each pass processes \(b\) bits, the radix is:

\[
r=2^b
\]

and the number of passes is:

\[
\boxed{
d=\left\lceil\frac{B}{b}\right\rceil.
}
\]

If keys are strings of fixed length \(L\) over an alphabet of \(\sigma\) symbols, each character can be viewed as a digit with radix:

\[
r=\sigma,\qquad d=L.
\]

Key length must be distinguished from the number of elements. Two datasets with the same \(n\) but different key lengths may require different numbers of radix sort passes.

## 3. How much does one stable classification pass cost?

LSD radix sort typically uses stable counting sort to sort by a single digit. Suppose each key has its current digit in the range \(0\) to \(r-1\).

One pass of stable counting sort can be performed as follows:

1. Initialize a count array of \(r\) elements.
2. Count the number of occurrences of each digit.
3. Compute prefix sums to determine the target segment for each digit.
4. Traverse the input in the appropriate order and place each element into its target position.
5. Return the array stably sorted by the current digit.

### Step-by-step cost

| Step | Work | Time |
|---|---|---:|
| Initialize counters | Set \(r\) count slots to \(0\) | \(\Theta(r)\) |
| Count digits | Read \(n\) elements | \(\Theta(n)\) |
| Compute prefix sums | Traverse the count array | \(\Theta(r)\) |
| Write output | Place \(n\) elements into the result array | \(\Theta(n)\) |

The total time for one pass is:

\[
\boxed{T_{\mathrm{pass}}(n,r)=\Theta(n+r).}
\]

If an output array of length \(n\) and a count array of length \(r\) are used, auxiliary space is:

\[
\boxed{S_{\mathrm{pass}}(n,r)=\Theta(n+r).}
\]

The output array can be reused across passes instead of allocating a new one on each pass. Reusing reduces the number of allocations but does not change the asymptotic space bound.

## 4. Why does LSD need stable sorting?

A stable sorting algorithm preserves the relative order of elements with the same sort key.

In LSD radix sort, each pass processes one digit while preserving the order already established by less significant digits in earlier passes.

For example, consider two numbers:

\[
21,\qquad 22.
\]

After the ones-digit pass, \(21\) comes before \(22\) because the ones digit \(1\) is smaller than \(2\). In the tens-digit pass, both have digit \(2\). This pass must be stable to keep \(21\) before \(22\). If the tens-digit classification reverses the order of two elements with the same digit, the final result could become \(22,21\), which is wrong.

Similarly, in every pass, elements sharing the same current digit must preserve their order according to the less significant digits processed previously.

### Invariant after each pass

After processing the \(k\) least significant digits, the sequence must be sorted according to the value of the last \(k\) digits.

- **Base case:** before the first pass, no digits have been examined; the invariant holds trivially.
- **Inductive step:** suppose the sequence is already sorted by the last \(k\) digits. The next pass stably classifies by the \((k+1)\)-th digit. Elements with the same new digit preserve their order from the previous \(k\) digits. Therefore, after the new pass, the sequence is sorted by the last \(k+1\) digits.
- **Termination:** after \(d\) passes, all digits of the key have been examined. The sequence is sorted by the entire key.

This is why stability is not merely an optional property. It is the condition that guarantees the correctness of the LSD construction.

## 5. Time and space formulas for LSD radix sort

Each pass takes \(\Theta(n+r)\) time. There are \(d\) passes, so:

\[
T(n,d,r)
=
d\cdot\Theta(n+r).
\]

Hence:

\[
\boxed{T(n,d,r)=\Theta(d(n+r)).}
\]

Auxiliary space consists of a result array of size \(n\) and a counter array of size \(r\):

\[
\boxed{S(n,r)=\Theta(n+r).}
\]

The formulas above assume:

- Extracting a digit from each key costs \(\Theta(1)\).
- Each element has a fixed representation size or is moved by reference.
- Stable counting sort takes \(\Theta(n+r)\) time.
- The radix \(r\) and number of passes \(d\) are determined from the key representation.
- I/O or allocation costs outside the stated model are not counted.

If keys are arbitrary-precision integers, the operation of extracting a digit may no longer take constant time. In that case, the cost of handling bits or big integers must be added.

### When is radix sort linear?

If \(d\) and \(r\) are constants independent of \(n\), then:

\[
T(n,d,r)=\Theta(n).
\]

However, if key length grows with \(n\), the number of passes may grow. For example, if keys have \(B=\Theta(\log n)\) bits and each pass processes a fixed number of bits, then \(d=\Theta(\log n)\), leading to:

\[
T(n)=\Theta(n\log n)
\]

when \(r\) is constant.

Therefore, the statement "radix sort runs in linear time" is only true under appropriate assumptions on key length and radix.

## 6. Example: sorting decimal integers

Consider the sequence:

\[
170,\ 45,\ 75,\ 90,\ 802,\ 24,\ 2,\ 66.
\]

Use LSD radix sort with base \(r=10\). The largest key is \(802\), so it requires:

\[
d=\lceil\log_{10}(803)\rceil=3
\]

passes: ones place, tens place, and hundreds place.

### Pass 1 — Ones place

The last digits are respectively:

\[
0,\ 5,\ 5,\ 0,\ 2,\ 4,\ 2,\ 6.
\]

After stable classification:

\[
170,\ 90,\ 802,\ 2,\ 24,\ 45,\ 75,\ 66.
\]

### Pass 2 — Tens place

Examine the tens digits of the resulting sequence:

\[
7,\ 9,\ 0,\ 0,\ 2,\ 4,\ 7,\ 6.
\]

After stable classification:

\[
802,\ 2,\ 24,\ 45,\ 66,\ 170,\ 75,\ 90.
\]

Note that the order of \(170\) and \(75\) within the group with tens digit \(7\) still preserves the order established in the previous pass.

### Pass 3 — Hundreds place

The corresponding hundreds digits are:

\[
8,\ 0,\ 0,\ 0,\ 0,\ 1,\ 0,\ 0.
\]

After the final pass:

\[
\boxed{
2,\ 24,\ 45,\ 66,\ 75,\ 90,\ 170,\ 802.
}
\]

The sequence is sorted in ascending order. Each pass processes all \(n=8\) elements and the count array has \(r=10\) slots.

## 7. Large radix vs. small radix

The radix \(r\) simultaneously affects both the number of passes and the cost of a single pass.

For keys in the range \([0,U]\):

\[
d=\left\lceil\log_r(U+1)\right\rceil.
\]

Increasing \(r\) decreases the number of passes \(d\). However, each pass must initialize and process a count array of \(r\) elements, so the \(\Theta(n+r)\) cost increases with \(r\).

### Small radix

Advantages:

- Small count array.
- Less memory for counters.
- Low initialization cost per pass.

Disadvantages:

- Requires more passes.
- Must scan the entire dataset multiple times.
- Can increase data reading and writing costs.

### Large radix

Advantages:

- Fewer passes.
- Each pass processes more bits or more digits.
- Can reduce the number of data scans.

Disadvantages:

- Larger count array.
- Initializing and scanning counters takes more time.
- Auxiliary space increases.
- Can put pressure on the cache if the counters are too large.

### Example with 32-bit keys

Suppose keys have \(B=32\) bits.

- Processing \(b=4\) bits per pass: \(r=16\), \(d=8\).
- Processing \(b=8\) bits per pass: \(r=256\), \(d=4\).
- Processing \(b=16\) bits per pass: \(r=65536\), \(d=2\).

The number of passes decreases as the bit group becomes wider, but the count array grows from \(16\) to \(256\), and then to \(65536\) slots. A good radix depends on data size, available memory, access cost, and implementation details.

## 8. Choosing the number of bits per pass

With keys of \(B\) bits and \(b\) bits processed per pass:

\[
r=2^b,\qquad
d=\left\lceil\frac{B}{b}\right\rceil.
\]

Approximate time:

\[
T(n,B,b)
=
\Theta\left(
\left\lceil\frac{B}{b}\right\rceil
(n+2^b)
\right).
\]

Auxiliary space:

\[
S(n,b)=\Theta(n+2^b).
\]

If \(b\) is too small, there are many passes. If \(b\) is too large, the count array is large and may no longer fit in cache. In practice, implementers usually choose \(b\) to balance the number of passes, counter size, and hardware characteristics.

There is no single optimal value of \(b\) for all \(n\), all key lengths, and all machines. One should analyze the model first, then measure empirically with representative data.

### When \(r\) depends on \(n\)

If we choose \(r=\Theta(n)\), the cost per pass is \(\Theta(n)\), while the number of passes can drop to:

\[
d=\Theta\left(\frac{\log U}{\log n}\right).
\]

Then the time can be:

\[
T(n)=
\Theta\left(
n\frac{\log U}{\log n}
\right)
\]

under an appropriate model. However, the count array requires \(\Theta(n)\) slots and can significantly increase memory usage. Increasing the radix is not free.

## 9. Radix sort for binary keys

For binary keys, each bit is a digit in base \(2\). If keys have \(B\) bits:

\[
r=2,\qquad d=B.
\]

Each pass classifying by one bit can use a small counter or a stable partition into two groups. The general time is:

\[
T(n,B)=\Theta(Bn)
\]

if each pass processes \(n\) elements and counter cost is constant.

If instead of one bit, we process \(b\) bits per pass, the radix is \(2^b\) and the number of passes drops to \(\lceil B/b\rceil\). This is how radix sort is commonly implemented for machine integers.

### Fixed-length keys

If all keys have the same \(B\) bits, passes can use the same bitmask and shift operations. Each element has constant digit-extraction cost in the machine-integer model.

### Variable-length keys

If integers have different bit lengths, one can:

- Normalize to the maximum length by padding leading \(0\) bits.
- Use a number of passes based on the maximum key length.
- Use MSD to process prefixes and stop early on groups that are already distinct.

If normalizing, the cost of creating the representation or handling variable-length keys must be accounted for.

## 10. Radix sort for strings and variable-length keys

For strings over an alphabet of \(\sigma\) symbols, each character can be viewed as a digit in base \(\sigma\).

If all strings have the same length \(L\), LSD processes from the last character to the first character. Each pass uses stable counting sort according to the current character.

Number of passes:

\[
d=L.
\]

Time:

\[
T(n,L,\sigma)=\Theta(L(n+\sigma)).
\]

Auxiliary space:

\[
S(n,\sigma)=\Theta(n+\sigma).
\]

### Strings of different lengths

For LSD to handle lexicographical order correctly, one must define how missing characters are represented. One approach is to pad on the right/missing positions with a special symbol smaller than all valid characters, and then process from right to left.

For example, if the terminator symbol is smaller than every letter, a shorter string will come before a longer string when the shorter string is a prefix of the longer one.

If the maximum length is \(L_{\max}\), full padding and processing may require:

\[
O(L_{\max}(n+\sigma))
\]

time.

### MSD for strings

MSD processes the first character first, splits strings into groups by that character, and continues within each group. The algorithm can stop when a group has only one key remaining or all keys in the group have run out of characters.

MSD can save work on data with early-distinguishing prefixes, but its cost depends on the distribution of lengths and prefixes. One should not blindly apply the LSD formula to every MSD implementation.

## 11. Sorting records by key

Radix sort does not only sort integers. Each element can be a record containing multiple fields, one of which is the sort key.

For example, an employee record has:

- Employee ID.
- Full name.
- Hire date.
- Salary.

We can sort by employee ID by applying radix sort to the digits of the ID field, while moving the entire record or moving only indices/references to the records.

If each record has size \(R\) bytes and the entire record must be copied on each pass, the data movement cost can be:

\[
\Theta(dnR).
\]

If only machine-word-sized references or indices are moved, the movement part can be reduced to \(\Theta(dn)\), though an additional step to access the original records is needed.

When keys have duplicates, stability preserves the relative order of records with the same key. This is important when an earlier sort has already established an order by a secondary criterion.

## 12. Signed integers and key order

Radix sort is typically introduced first for non-negative integers. For signed integers, the representation must be mapped so that the lexicographical order of digits corresponds to numerical order.

For fixed-width signed integers represented in two's complement, a common approach is to flip the sign bit in the key representation before running radix sort. This transformation places negative numbers in the lower half and non-negative numbers in the upper half under unsigned order, while preserving the order within each group.

Another approach is to separate negative and non-negative numbers:

1. Partition into two groups.
2. Sort the non-negative group in ascending order.
3. Sort the magnitudes of the negative numbers in descending order.
4. Concatenate the negative group before the non-negative group.

If using the group-separation approach, attention must be paid to the case where the minimum value of the signed type has an absolute magnitude that cannot be represented in the same signed type. A wider type or a safe bit transformation can be used.

Do not ignore the sign when keys include negative numbers, because radix sort on unsigned digits can produce incorrect results under numerical order.

## 13. LSD and MSD: choosing by key structure

| Characteristic | LSD | MSD |
|---|---|---|
| Processing direction | From least significant digit to most significant | From most significant digit to least significant |
| Common mechanism | Iterate over all positions, each pass stable | Partition into groups by digit, then process groups |
| Key requirement | Every pass must be stable | Must handle groups and prefixes properly |
| Fixed key length | Well-suited, number of passes usually predetermined | Well-suited |
| Variable key length | Requires padding or a terminator-symbol rule | Can stop early once groups are distinct |
| Execution structure | Usually iterative, easy to analyze via \(d\) passes | Usually recursive or uses a group queue |

LSD is convenient when keys have fixed length and digits can be extracted by position. MSD is useful when keys have variable length or many distinct prefixes.

With MSD, time also depends on the number of groups actually created, the sizes of those groups, and bucket initialization costs. Analyze according to the specific key structure rather than assigning a single formula to all variants.

## 14. Comparison with comparison-based sorting

Algorithms such as merge sort, heap sort, and quicksort rely on comparisons between keys. In the comparison model, there is an \(\Omega(n\log n)\) lower bound for general sorting of distinct keys.

Radix sort does not contradict that lower bound because it exploits key representation. The algorithm does not merely ask which key is smaller than another; it reads digits or bit groups and classifies within a finite value domain.

| Algorithm | Primary model | Typical time |
|---|---|---:|
| Merge sort | Comparison | \(\Theta(n\log n)\) |
| Heap sort | Comparison | \(\Theta(n\log n)\) |
| Quicksort | Comparison | Average \(\Theta(n\log n)\), worst-case \(\Theta(n^2)\) |
| LSD radix sort | Digit-based classification | \(\Theta(d(n+r))\) |

Radix sort is advantageous when:

- Keys have a finite representation or moderate length.
- Digits can be extracted at low cost.
- The radix is not too large relative to the data.
- Sufficient auxiliary memory is available for stable classification passes.

Comparison-based sorting may be more suitable when keys are complex objects, ordering is defined by an expensive comparison function, or the representation length is large and inconvenient for digit-based classification.

## 15. Detailed memory cost analysis

One pass of LSD radix sort using counting sort typically requires:

- An input array of length \(n\).
- An output array of length \(n\).
- A count array of length \(r\).
- A constant-sized set of control variables.

If input and output are allocated separately, auxiliary space is:

\[
S(n,r)=\Theta(n+r).
\]

If input and output arrays are alternated across passes, creating a new array on every pass can be avoided. However, a result buffer of size \(n\) is still needed.

If elements are large records, the output array memory can be \(\Theta(nR)\) bytes. If the array stores only references, the record payloads are kept elsewhere and must be accounted for separately.

The count array has \(r\) elements. When \(r\) grows very large, it can become the dominant part of memory usage, even when \(n\) is not large.

### Memory and cache

A small count array can fit in cache, enabling fast access. When \(r\) is large, counters may exceed cache capacity, and random updates cause many slow memory accesses. This is a practical reason not to pick a large radix solely to reduce the number of passes.

Asymptotic analysis describes operation counts and storage size; empirical measurement helps evaluate the impact of cache, allocators, and memory bandwidth.

## 16. Computing complexity from key length

A clear presentation keeps the parameters \(n,d,r\) in the expression:

\[
T(n,d,r)=\Theta(d(n+r)).
\]

Then substitute \(d\) according to the key type.

### Non-negative integers in \([0,U]\)

\[
d=\left\lceil\log_r(U+1)\right\rceil.
\]

Hence:

\[
T(n,U,r)
=
\Theta\left(
(n+r)\left\lceil\log_r(U+1)\right\rceil
\right).
\]

### \(B\)-bit keys, processing \(b\) bits per pass

\[
r=2^b,\qquad
d=\left\lceil\frac{B}{b}\right\rceil.
\]

Therefore:

\[
T(n,B,b)
=
\Theta\left(
(n+2^b)\left\lceil\frac{B}{b}\right\rceil
\right).
\]

### Strings of length \(L\) over an alphabet of size \(\sigma\)

\[
r=\sigma,\qquad d=L.
\]

Therefore:

\[
T(n,L,\sigma)=\Theta(L(n+\sigma)).
\]

The formulas above assume that each pass extracts digits and moves elements in constant time. If keys or records are large, corresponding read, write, or copy costs must be added.

## 17. Implementation conditions that affect results

### Digit extraction

For machine integers, the digit at position \(k\) can be extracted using division, modulo, or bit shifts and masks. In the RAM model, these operations are usually regarded as \(\Theta(1)\).

For big integers, extracting a group of bits may depend on the number of words to access and how numbers are stored. Constant cost should not be assumed when key length is not fixed.

### Reusing counters

The count array must be reset before each pass. The cost of resetting \(r\) slots is \(\Theta(r)\), which is already included in the \(\Theta(n+r)\) bound.

Resetting only the slots that were actually used can reduce practical work when few distinct digits appear, but requires maintaining a list of used buckets and analyzing its management overhead.

### Stability

Stable counting sort typically traverses the input from right to left when using cumulative end positions. If the traversal order is changed, stability must be re-verified.

### Overflow and data types

When computing powers of the radix, bitmasks, or digit positions, overflow must be avoided. For fixed-width keys, determine the exact number of bits and how to handle the last digit if \(B\) is not divisible by \(b\).

### Duplicate keys

Radix sort still sorts correctly when duplicate keys exist. Stability also preserves the original order among records with the same key.

## 18. Radix sort analysis workflow

When evaluating radix sort for a problem, follow these steps:

1. **Identify the key:** is the key an integer, a string, or a field of a record?
2. **Determine the value domain:** for integers, find \(U\) or bit width \(B\); for strings, find the alphabet and maximum length.
3. **Choose the radix:** determine \(r\), or the number of bits \(b\) per pass.
4. **Compute the number of passes:** use \(d=\lceil\log_r(U+1)\rceil\), \(d=\lceil B/b\rceil\), or the string length.
5. **Choose the variant:** LSD or MSD; if using LSD, ensure each pass's classification is stable.
6. **Compute the cost of one pass:** typically \(\Theta(n+r)\) with stable counting sort.
7. **Multiply by the number of passes:** deduce \(\Theta(d(n+r))\).
8. **Compute space:** account for the output array, counters, and how records are stored.
9. **Check key types:** handle negative numbers, variable length, terminator characters, and overflow.
10. **State the model:** specify assumptions on digit extraction, data movement, and memory access costs.

### Sample report

"There are \(n\) non-negative integer keys, each in the range \([0,U]\). Choosing radix \(r\), each pass uses stable counting sort with \(\Theta(n+r)\) time. The number of passes is \(d=\lceil\log_r(U+1)\rceil\). Therefore, time is \(\Theta((n+r)\lceil\log_r(U+1)\rceil)\) and auxiliary space is \(\Theta(n+r)\). The conclusion assumes that digit extraction and moving one element take constant time."

## 19. Common mistakes

**Writing only that radix sort is \(O(n)\).** This conclusion omits the number of passes and the radix. Both \(d\) and \(r\) must be kept in the formula before substituting assumptions.

**Confusing the radix with the number of passes.** The radix \(r\) is the number of values each digit can take; the number of passes \(d\) is the number of digits to process. Increasing the radix usually decreases the number of passes but increases the cost per pass.

**Using unstable counting sort in LSD.** Doing so can break the order of digits already processed. Each LSD pass must preserve the relative order of elements that share the same current digit.

**Forgetting the counter initialization cost.** The count array has \(r\) slots, so one pass takes \(\Theta(n+r)\), not just \(\Theta(n)\).

**Ignoring key length.** A \(B\)-bit key with \(b\) bits processed per pass needs \(\lceil B/b\rceil\) passes. If \(B\) grows with \(n\), time is no longer linear in \(n\) alone.

**Choosing too large a radix.** The number of passes decreases, but the counters may consume a lot of memory and cause cache-inefficient accesses.

**Treating signed numbers as unsigned.** The unsigned representation order of two's complement numbers does not match signed numerical order. Keys must be transformed or groups separated.

**Not specifying a padding symbol for variable-length strings.** When using LSD, how missing positions are handled must preserve lexicographical order, especially when one string is a prefix of another.

**Moving only keys while forgetting records.** If sorting records by a field, the corresponding records or references must be moved to keep data attached to the keys.

**Confusing the comparison-sort lower bound with radix sort.** The \(\Omega(n\log n)\) bound applies to models that only compare keys. Radix sort exploits digit or bit representations, so it uses a different computational model.

## 20. Self-check exercises

### Exercise 1 — Computing the number of passes

There are non-negative integers in the range \([0,9999]\). Radix sort with base \(10\) is used. How many passes are needed?

**Answer:** \(d=\lceil\log_{10}(10000)\rceil=4\) passes.

### Exercise 2 — General complexity

One pass of stable counting sort takes \(\Theta(n+r)\). Radix sort needs \(d\) passes. Write the time and auxiliary space.

**Answer:** Time \(\Theta(d(n+r))\), auxiliary space \(\Theta(n+r)\).

### Exercise 3 — Bit groups

Keys have \(64\) bits. Each pass processes \(8\) bits. Determine the radix and the number of passes.

**Answer:** \(r=2^8=256\), \(d=64/8=8\) passes.

### Exercise 4 — Stability

Why does LSD radix sort need to use stable counting sort in each pass?

**Answer:** To preserve the order already established by less significant digits. Thereby, after each pass, the sequence is sorted by one more digit without breaking the previous result.

### Exercise 5 — Choosing the radix

For \(32\)-bit keys, compare two choices: processing \(4\) bits per pass and \(8\) bits per pass. State the main trade-off.

**Answer:** \(4\) bits gives \(r=16,d=8\); \(8\) bits gives \(r=256,d=4\). The second choice reduces the number of passes but requires a larger count array.

### Exercise 6 — Strings

There are \(n\) strings of equal length \(L\) over an alphabet of \(\sigma\) symbols. Use LSD character by character. Determine the time.

**Answer:** Each pass takes \(\Theta(n+\sigma)\), and there are \(L\) passes, so the time is \(\Theta(L(n+\sigma))\).

### Exercise 7 — Growing key length

A radix sort algorithm processes one bit per pass. Keys have \(B=\Theta(\log n)\) bits. With \(r=2\), what is the time?

**Answer:** There are \(\Theta(\log n)\) passes, each taking \(\Theta(n)\), so the time is \(\Theta(n\log n)\).

### Exercise 8 — Signed keys

Why can direct unsigned radix sort misorder signed integers? State one way to handle this.

**Answer:** The unsigned order of two's complement representation places negative numbers after the non-negative group. One can flip the sign bit before radix sort, or separate the negative and non-negative groups and concatenate them in the right order.

### Exercise 9 — LSD correctness

State the invariant after \(k\) LSD passes and explain the inductive step.

**Answer:** After \(k\) passes, the sequence is sorted by the \(k\) least significant digits. The next pass stably classifies by the following digit, thus preserving the order of the previous \(k\) digits and producing the correct order for \(k+1\) digits.

### Exercise 10 — Model comparison

Why does radix sort not violate the \(\Omega(n\log n)\) lower bound of comparison-based sorting?

**Answer:** Radix sort exploits key representations in terms of digits or bits, rather than being restricted to pairwise key comparisons. The comparison lower bound does not apply directly to this model.

## 21. Lesson completion criteria

You have mastered radix sort by passes, radix, and key length when you can:

- Describe radix sort in terms of digit-based classification passes.
- Distinguish LSD and MSD.
- Identify \(n\), \(r\), and \(d\) in a concrete problem.
- Compute the number of passes for integer keys in the range \([0,U]\).
- Compute the number of passes for \(B\)-bit keys when each pass processes \(b\) bits.
- Explain why stable counting sort is necessary for LSD.
- Prove the sorting invariant after each pass.
- Derive \(\Theta(d(n+r))\) time and \(\Theta(n+r)\) space.
- Analyze the trade-off when increasing or decreasing the radix.
- Apply it to integers, strings, and records with keys.
- Handle negative keys, variable length, and representation assumptions.
- Distinguish radix sort from comparison-based sorting and its corresponding lower bound.

Radix sort exploits the representational structure of keys to sort across multiple classification passes. The number of passes depends on key length and radix; the cost per pass depends on the number of elements and the number of possible digit values. By keeping the three parameters \(n\), \(d\), and \(r\) explicit while ensuring stability in every LSD pass, one can accurately evaluate the time, space, and conditions under which radix sort outperforms comparison-based sorting algorithms.
