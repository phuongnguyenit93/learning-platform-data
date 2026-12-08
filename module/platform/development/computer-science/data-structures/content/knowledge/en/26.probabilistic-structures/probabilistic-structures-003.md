# False Positives and Conditions Guaranteeing No False Negatives in a Bloom Filter

A **Bloom filter** is a probabilistic data structure used to quickly test whether an element might belong to a set or definitely does not belong to it. It uses a bit array and multiple hash functions; when inserting an element, bits at the hashed positions are turned on. When querying, if at least one bit is 0, the element was definitely never added; if all bits are 1, the element might have been added.

Because multiple elements can turn on overlapping bits, an element that was never added may still find all its required bits set. This is a **false positive**. A standard Bloom filter is designed to produce no **false negatives**: if an element was added and the structure has not had bits cleared or its state corrupted, querying that element must return “possibly present”.

This asymmetry is crucial. A Bloom filter can mistakenly say “possibly present” for an absent element, yet must never say “definitely not present” for an added element, provided operational conditions hold. This lesson explains the mechanism, proves the no-false-negative invariant, derives the false-positive probability, and examines the conditions under which that guarantee holds.

This lesson belongs to the **Probabilistic Structures** chapter of the data structures course. We will analyze the bit array, hash functions, add/query operations, error probabilities, sizing, Python implementation, and scenarios that break the guarantee.

## Learning Objectives

After this lesson, you will be able to:

- Describe how a Bloom filter uses m bits and k hash functions to represent a set of elements.
- Distinguish between “definitely not present” and “possibly present” responses.
- Explain false positives and why they occur.
- Prove that a standard Bloom filter has no false negatives when bits are only set and never lost.
- List the conditions on hash functions, input data, updates, and storage required to preserve the guarantee.
- Compute the approximate false-positive probability in terms of m, n, and k.
- Select bit count and hash count based on capacity and target false-positive rate.
- Implement a Bloom filter with a bit array and stable hash functions.
- Recognize the effects of exceeding capacity, deletion, concurrency, and storage failures.
- Choose a Bloom filter when an occasional wrong “possibly present” answer is acceptable.

## 1. What Problem Does a Bloom Filter Solve?

Suppose a service has a set of millions of processed URLs. Before looking up a URL in a large database, the system wants to know whether the URL has definitely never been seen or might have already appeared.

With an ordinary hash set, the system stores keys or representations for every element, so memory grows with set size. A Bloom filter stores only a bit array fixed by configuration, without retaining individual original elements.

A Bloom filter query has two outcomes:

| Outcome | Meaning |
|---|---|
| **Definitely not present** | Definitely never added to the filter |
| **Possibly present** | May have been added; check the exact data source if certainty is required |

A Bloom filter cannot confirm that an element truly exists. It can only rule out elements that definitely do not exist.

### Example Applications

- Caching: quickly check if a key is likely to exist before querying the storage layer.
- Crawlers: avoid re-fetching known URLs while tolerating a small fraction of new URLs mistakenly flagged as possibly seen.
- Distributed storage systems: reduce disk reads or cross-node queries for keys that are definitely absent.
- Duplicate detection: serve as a preliminary filter before exact comparison steps.

A Bloom filter fits when saving memory and avoiding expensive queries matter more than eliminating false positives completely.

## 2. Internal Structure: m Bits and k Hash Functions

A standard Bloom filter has:

- A bit array of m positions, initially all 0.
- k hash functions or k hash positions derived from an element.
- n, the number of added elements (typically distinct elements in probability analysis).

For an element x, the hash functions yield indices:

\[
h_1(x),h_2(x),\ldots,h_k(x)\in\{0,1,\ldots,m-1\}.
\]

In the ideal model, each index is uniformly distributed across m positions and hashes are sufficiently independent.

### Adding an Element

To add x, set the bits at all hashed positions:

\[
B[h_i(x)]\leftarrow 1,\quad i=1,\ldots,k.
\]

If a bit is already 1, the assignment keeps it as 1. Multiple elements can set the same position.

### Querying an Element

To query whether x is in the filter:

- If there exists i such that B[h_i(x)] = 0, return **definitely not present**.
- If all B[h_i(x)] = 1, return **possibly present**.

~~~text
Bit array B:
index:  0 1 2 3 4 5 6 7 8 9
bit:    0 1 1 0 1 0 0 1 1 0

Query x with hash positions: 1, 4, 8
All three bits are 1 -> possibly present.

Query y with hash positions: 1, 3, 8
Bit at position 3 is 0 -> definitely not present.
~~~

## 3. Why Do False Positives Happen?

Suppose x was never added. However, other elements have already turned on all bits at positions h₁(x),...,hₖ(x). When querying x, the filter sees all 1s and answers “possibly present”.

This does not prove x was added. Bits merely record that at least one element turned them on; the filter stores no association between a bit and a specific element.

### Example with a 10-Bit Array

Suppose:

- Add element A with hash positions 1, 4, 7.
- Add element B with hash positions 2, 4, 8.
- Element C has not been added, yet C's hash positions are 1, 4, 8.

After adding A and B:

~~~text
index:  0 1 2 3 4 5 6 7 8 9
bit:    0 1 1 0 1 0 0 1 1 0
~~~

Querying C checks bits 1, 4, 8; all are 1. The filter returns “possibly present”, even though C was never added. This is a false positive.

### False Positives Are Not a Hashing Bug

Collisions are an accepted property of Bloom filters. The structure intentionally compresses many elements into a small number of bits, discarding information about which element set which bit. False positives are a consequence of this compression, not evidence of a broken hash function.

What must be controlled is the **probability** of false positives, via bit count m, hash count k, and element count n.
## 4. The Invariant Guaranteeing No False Negatives

The key guarantee of a standard Bloom filter comes from a simple invariant:

> For every element x that has been added, all bits at x's hash positions are equal to 1.

Let S denote the set of added elements. After every insert operation, the invariant is:

\[
\forall x\in S,\ \forall i\in\{1,\ldots,k\}:\quad B[h_i(x)]=1.
\]

### Proof by Induction on the Number of Insertions

**Base case:** Initially S is empty, so the statement holds trivially.

**Inductive step:** Assume the invariant holds before inserting element y. The operation `insert(y)` sets B[h_i(y)]=1 for all i. No other bits are cleared or changed from 1 to 0. Therefore:

- Previously added elements still have all their hash bits equal to 1.
- The new element y also has all its hash bits equal to 1.

The invariant continues to hold after the insertion.

Consequently, if x was added, querying x checks the exact positions h_i(x) that `insert(x)` set. All bits there are 1, so the query cannot return “definitely not present”.

### Conclusion

A standard Bloom filter can err in the direction:

- Element absent → “possibly present” (false positive).

But cannot err in the direction:

- Element present → “definitely not present” (false negative).

This conclusion is a logical guarantee based on how bits are updated, independent of whether the false-positive rate is high or low. Even if all bits are set and the filter always returns “possibly present”, it still produces no false negatives.

Note: independence of hash functions is not required for the no-false-negative proof. The core requirement is that insert and query use the same positions and no set bit is ever cleared. The uniform/independent hashing assumption is used in deriving the false-positive probability.

## 5. Conditions Required to Guarantee No False Negatives

The invariant above holds only when insertion and querying are consistent, bits are not lost, and no operation destroys state. The following conditions must be maintained.

### 5.1. Set All k Hash Positions on Insert

When calling `insert(x)`, all positions h₁(x),...,hₖ(x) must be turned on. Missing even one position allows querying x to hit a 0 bit and return “definitely not present”.

Common bugs include running the insert loop only k−1 times, using the wrong bound, or exiting early upon seeing a bit already set to 1. Even if a bit is already on, the loop may continue, but all positions must be processed.

### 5.2. Use Identical Hashing Rules for Insert and Query

Hash positions must match across both operations:

- Same set and order of hash functions.
- Same seed or hash key if parameterized.
- Same size m and modulo operation.
- Same data normalization/serialization before hashing.
- Same algorithm version and encoding convention.

For example, if strings are lowercased during insert but treated case-sensitively during query, the two inputs can yield different positions. That can cause false negatives relative to the application's definition of “same element”.

### 5.3. Do Not Clear Bits in a Standard Bloom Filter

Bits can be shared across multiple elements. If you delete an element by setting its bits to 0, you may also clear bits needed by other added elements.

For example, if A and B share bit 4, deleting A by setting bit 4 to 0 will cause a query for B to see bit 4 as 0, even though B still belongs to the inserted set.

Thus, a standard Bloom filter only supports add and query. It cannot safely delete by resetting an element's bits.

### 5.4. Do Not Lose or Overwrite Bit State

Set bits must remain 1 throughout the filter's lifetime. Causes of lost bits include:

- Writing to the wrong byte or bit offset.
- Restoring a snapshot older than an insert operation.
- Concurrent writes causing lost updates.
- Disk/network corruption or data loss.
- Reinitializing the bit array without loading saved state.

If multiple threads update the same byte concurrently, non-atomic read-modify-write operations can overwrite a newly set bit with an older copy. Atomic OR operations, locks, or safe update mechanisms are required.

### 5.5. Keep Configuration Together with Data

When persisting a filter for reuse, metadata such as m, k, hash seed/version, and normalization rules must be saved alongside it. When loading back, never instantiate a fresh empty filter and query old data as though recovery succeeded.

A filter full of bits interpreted with a different hash configuration during querying can also falsely report “absent”. The no-false-negative guarantee depends on both the bit array and the rules interpreting it.

### 5.6. Do Not Confuse Logical Items with Input Representations

The application must define when two values count as the same element. For instance:

- URLs may require normalizing scheme, host, or trailing slashes.
- Unicode strings may have multiple equivalent encodings.
- Numeric keys may require fixed byte layouts rather than arbitrary string conversions.

A Bloom filter provides its guarantee for the exact byte sequence inserted. If the application wants the guarantee for a normalized concept, both insert and query must apply the exact same canonicalization function before hashing.

## 6. Situations That Can Produce False Negatives

A standard Bloom filter produces no false negatives when used properly, but an implementation can break the conditions above.

| Scenario | Why False Negatives Can Occur | Prevention |
|---|---|---|
| Insert misses a hash position | One of the element's bits was never set | Share the same position generator for insert/query |
| Hash seed changes after persistence | Query checks different positions | Store seed and metadata alongside the filter |
| Different input normalization | Same logical object yields different bytes | Use a single canonicalization pipeline |
| Resetting bits on delete | May erase shared bits | Do not delete in standard filters; use a counting Bloom filter if needed |
| Concurrent lost update | One write overwrites a bit set by another thread | Atomic OR or synchronization |
| Restoring an old snapshot | Bits from recent inserts are missing | Consistent snapshots and log/replay |
| Reading wrong version or array size | Maps indices to wrong bits | Validate metadata and version |
| Bit corruption in storage/transmission | A 1 bit flips to 0 | Checksums, replication, integrity checks |

It is important to distinguish **theoretical Bloom filter false negatives** from operational false negatives. A standard Bloom filter has no false negatives within its model; implementation bugs, unsafe deletions, or state loss can invalidate that guarantee.

## 7. False-Positive Probability

Suppose:

- The array has m bits.
- There are k hash functions.
- n elements have been added.
- Each hash picks one of the m positions uniformly and independently.

After kn bit sets, the probability that a specific bit remains 0 is:

\[
\left(1-\frac{1}{m}\right)^{kn}.
\]

Thus, the probability that the bit has been set is:

\[
q=1-\left(1-\frac{1}{m}\right)^{kn}
\approx 1-e^{-kn/m}.
\]

An uninserted element suffers a false positive if all k of its hash positions are set. Under the independence model, the approximate probability is:

\[
p_{fp}\approx q^k
=\left(1-e^{-kn/m}\right)^k.
\]

This is an **approximate probability** assuming uniform and sufficiently independent hashes. It represents the probability that a query for an absent element reports “possibly present”, rather than the percentage of all queries. Hash positions may collide; the formula is the standard approximation for multiple writes hitting overlapping positions.

### Interpretation

- Increasing m with n and k fixed: more bits, fewer collisions, lower false positives.
- Increasing n with m and k fixed: more bits set, higher false positives.
- Increasing k initially lowers false positives by checking more positions, but if k is too large, each insert sets too many bits and saturates the array rapidly.
- There is an optimal k for chosen m and n.

## 8. Choosing Bit Count and Hash Count

Given expected items n and target false-positive rate p (0 < p < 1), the approximate optimal bit count is:

\[
m=-\frac{n\ln p}{(\ln 2)^2}.
\]

Corresponding optimal number of hash functions:

\[
k=\frac{m}{n}\ln 2.
\]

In implementation, k must be a positive integer, so it is usually rounded to the nearest integer and the expected rate re-evaluated. It can also be expressed directly in terms of n and p:

\[
k\approx-\frac{\ln p}{\ln 2}.
\]

### Meaning of the Formulas

- Smaller p requires more bits per element.
- Larger m/n makes the filter sparser and lowers false positives.
- Too small k underutilizes the bits; too large k turns on many bits and saturates the filter quickly.
- The formulas assume n is close to the actual number of elements inserted. If element count exceeds expectations, the false-positive rate increases.

### Sizing Example

Suppose we need to store roughly n = 10,000 elements with a target false-positive rate p = 1% = 0.01.

\[
m\approx-\frac{10000\ln(0.01)}{(\ln2)^2}
\approx 95\,850\text{ bits}.
\]

Converting to bytes:

\[
95\,850/8\approx 11\,982\text{ bytes}\approx 11.7\text{ KiB}.
\]

Number of hash functions:

\[
k\approx\frac{95\,850}{10\,000}\ln2\approx 6.64,
\]

so choose k = 7.

This is the estimated size under the probabilistic model. Real systems must add metadata overhead, storage structure overhead, and headroom if element counts might exceed n.

### Formulas Do Not Replace Measurement

The formulas give expected rates assuming uniform and independent hashing. If hashes are poor, data has unusual structure, or hash positions are strongly correlated, the observed rate can differ. Measure false positives on representative workloads and monitor inserted counts.

## 9. Expected Capacity and Saturation

A Bloom filter does not automatically expand when elements exceed its designed capacity. The array still has m bits and `insert` still sets k bits; there is no logic error, yet as more bits become 1, more queries for absent elements receive “possibly present”.

The fraction of bits equal to 1 can be estimated by:

\[
q\approx1-e^{-kn/m}.
\]

As q approaches 1, the false-positive probability q^k also approaches 1. If every bit equals 1, every query returns “possibly present”; the no-false-negative guarantee still holds, yet the filter loses almost all filtering utility.

If expected item counts grow substantially, you can:

- Allocate a new larger filter and reload elements from the exact source.
- Use a scalable Bloom filter with multiple filter layers of increasing capacity and budgeted error rates.
- Accept a higher false-positive rate if downstream verification costs remain acceptable.

You cannot simply enlarge the existing bit array, keep old bits in place, and expect old hash positions to stay valid: the modulo m changes whenever m changes. Changing m requires rebuilding or using a layered design.

## 10. Implementing a Bloom Filter in Python

The example below accepts expected capacity and target false-positive rate. The bit array is stored in a `bytearray`; each byte holds eight bits.

To ensure insert and query always produce the same positions, the code uses SHA-256 prefixed by the hash function index. This separation creates k distinct deterministic hash streams for the same element. In theoretical analysis, probability formulas still assume uniform and sufficiently independent hash functions; real deployments should verify hash quality on real data.

~~~python
import hashlib
import math


class BloomFilter:
    def __init__(self, capacity, false_positive_rate):
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        if (
            isinstance(false_positive_rate, bool)
            or not isinstance(false_positive_rate, (int, float))
            or not math.isfinite(false_positive_rate)
        ):
            raise ValueError("false_positive_rate must be finite")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate must be between 0 and 1")

        self.capacity = capacity
        self.target_rate = false_positive_rate

        ln2 = math.log(2)
        self.m = math.ceil(
            -capacity * math.log(false_positive_rate) / (ln2 ** 2)
        )
        self.k = max(1, round((self.m / capacity) * ln2))
        self.bits = bytearray((self.m + 7) // 8)

    def _positions(self, item):
        if not isinstance(item, bytes):
            raise TypeError("item must be bytes")

        for index in range(self.k):
            prefix = index.to_bytes(4, "big")
            digest = hashlib.sha256(prefix + b"\0" + item).digest()
            yield int.from_bytes(digest[:8], "big") % self.m

    def add(self, item):
        for position in self._positions(item):
            byte_index = position // 8
            bit_mask = 1 << (position % 8)
            self.bits[byte_index] |= bit_mask

    def might_contain(self, item):
        for position in self._positions(item):
            byte_index = position // 8
            bit_mask = 1 << (position % 8)
            if not (self.bits[byte_index] & bit_mask):
                return False
        return True


bf = BloomFilter(capacity=10_000, false_positive_rate=0.01)
bf.add(b"apple")
bf.add(b"banana")

# Added elements must always return True (possibly present).
assert bf.might_contain(b"apple") is True
assert bf.might_contain(b"banana") is True

# For uninserted elements:
# False means definitely absent.
# True means possibly present; cannot conclude with certainty.
answer = bf.might_contain(b"cherry")
if answer:
    print("Possibly present: verify in the source set")
else:
    print("Definitely not present")
~~~

### Why Is the API Named `might_contain`?

If the method were named `contains`, users could easily misinterpret `True` as guaranteed existence. The name `might_contain` emphasizes that `True` is merely a possibility. Only `False` is a definite conclusion of absence, provided the filter is used properly.

### Why Does the Code Only Accept `bytes`?

Hash functions operate on byte sequences. Requiring the caller to decide how to convert data into `bytes` makes canonicalization explicit and consistent between insert and query.

Example with a UTF-8 string:

~~~python
bf.add("café".encode("utf-8"))
assert bf.might_contain("café".encode("utf-8"))
~~~

If the application treats uppercase and lowercase as identical, normalize before encoding in both places.

### Why Is There No `remove` Operation?

This class is a standard Bloom filter: bits are only turned on, never turned off. Adding a `remove` method that resets bits to 0 would break the no-false-negative guarantee proved above.

## 11. Variants When Deletion or Scaling Is Needed

### Counting Bloom Filter

A Counting Bloom filter replaces each bit with a small counter. When adding an element, increment counters at its hash positions; when deleting, decrement them.

This supports approximate deletion, but requires conditions:

- Counters must not overflow or drop below 0.
- Only delete elements that were genuinely added.
- Additions and deletions must match exactly.
- Decrement the exact counters corresponding to recorded insertions; if multiple hash functions of the same element map to one position, preserve the exact count at that position.

If a counter underflows or an invalid deletion occurs, a needed position may drop to 0 and create false negatives. Counting Bloom filters can support deletion, yet still require safe count management.

### Scalable Bloom Filter

A Scalable Bloom filter adds new filter layers as the element count exceeds expected capacity. Each layer has its own configuration and false-positive budget. On query, all layers are checked; if any layer returns “possibly present”, the overall result is “possibly present”.

If all layers return “definitely not present”, the element was not added to any layer, provided each layer upholds the no-false-negative conditions. Total false positives depend on how error budgets are distributed across layers.

### Do Not Grow an Array by Changing the Modulo

When m changes, `hash mod m` positions change as well. You cannot simply expand the bit array and keep using old positions as though the structure had not changed. You must rehash all elements from the exact source or use multiple independent filters with separate metadata.

## 12. Time and Space Complexity

Let:

- m be the number of bits.
- k be the number of hash positions per element.
- n be the number of added elements.
- L be the byte length of the input representation.

| Operation | Time | Notes |
|---|---:|---|
| Initialization | O(m) bits | Creates a zeroed bit array |
| Add | O(k·H(L)) | H(L) is the cost of hashing the input once |
| Might contain | O(k·H(L)) | Exits early upon seeing a 0 bit |
| Bit array memory | O(m) bits | Equivalent to O(m/8) bytes |
| Metadata | O(1) | Stores m, k, and configuration |

For hashes whose cost scales linearly with input length, H(L) = O(L); thus add/query takes O(kL). For fixed-size inputs, the cost can be viewed as O(k).

A Bloom filter uses O(m) memory, independent of total element byte sizes. However, it does not store original elements and cannot enumerate added items.

### Do Not Mistake Expected Capacity for a Hard Limit

`capacity` in the constructor is used to calculate m and k; it does not automatically block calls to `add`. Adding beyond `capacity` continues working per bit logic, while false positives rise. If a hard limit is required, the application must track item counts externally and decide when to build a new filter.

## 13. When Should You Use a Bloom Filter?

A Bloom filter is suitable when:

- The dataset is large and memory for an exact hash set is too expensive.
- The system can perform an extra verification step on a “possibly present” result.
- False positives at the chosen rate p have acceptable cost.
- The set is mostly append-only; standard filters do not need single-element deletion.
- The application needs reliable negative answers to skip expensive reads/lookups.

It is unsuitable when:

- Every “yes” answer must be strictly exact without a backing verification source.
- Enumerating elements, retrieving values, or recovering original items is mandatory.
- Arbitrary deletion is needed without a counting Bloom filter or deletion-supporting structure.
- False-positive rates rise to the point where nearly every query hits the exact source anyway.
- The system cannot guarantee consistency of hash configuration and bit state.

### Bloom Filter vs. Hash Set

| Criterion | Bloom Filter | Hash Set |
|---|---|---|
| Memory | Small, configured by m and p | Stores keys/elements |
| Negative query | Exact: definitely absent | Exact |
| Positive query | Possibly present | Definitely present |
| False positive | Possible | None structurally |
| False negative | None if standard conditions hold | None if data and equality are correct |
| Enumerate elements | No | Yes |
| Delete | Unsafe in standard version | Yes |
| Common role | Pre-filter before exact lookup | Exact membership storage |

A common pattern is placing a Bloom filter ahead of a hash set or database: if the filter says “definitely absent”, skip the lookup; if it says “possibly present”, query the exact source.

## 14. Common Mistakes

1. **Interpreting “possibly present” as “definitely present”:** Bloom filters do not confirm membership.
2. **Confusing false positives with false negatives:** false positive is an absent element reported as possibly present; false negative is an added element reported as definitely absent.
3. **Claiming no false negatives while ignoring conditions:** the guarantee holds only if insert/query are consistent and set bits are never lost.
4. **Failing to set all k bits on insert:** an element can be falsely reported as definitely absent.
5. **Using different hash seeds or m between insert and query:** queried positions no longer match inserted positions.
6. **Inconsistent input normalization:** the same logical entity becomes two different byte sequences.
7. **Directly clearing bits to delete an element:** can wipe out bits shared with other elements.
8. **Thinking hash collisions break the no-false-negative guarantee:** collisions increase false positives; collisions themselves never unset bits that are already 1.
9. **Choosing m too small:** filter saturates quickly and false-positive rate stays high.
10. **Choosing k too large:** each insert sets many bits, saturating the filter faster.
11. **Underestimating real item counts:** exceeding capacity raises false positives even while keeping no false negatives.
12. **Treating formulas as exact guarantees:** formulas are approximations assuming uniform and independent hashing.
13. **Changing m without rebuilding:** modulo changes and old hash positions become invalid.
14. **Unsafe concurrent byte updates:** lost updates can revert a 1 bit back to 0.
15. **Restoring snapshots without metadata:** a bit array cannot be interpreted properly without m, k, seed, or hash version.
16. **Using a Bloom filter to store original data:** the structure stores only bits and cannot return elements.
17. **Using a standard filter when exact deletion is required:** consider a counting Bloom filter, Cuckoo filter, or an exact membership structure depending on requirements.

## 15. Self-Check Exercises

**Q1.** What two types of results can a standard Bloom filter return? What does each mean?

**Q2.** Why can an element that was never added still receive a “possibly present” result?

**Q3.** State the bit invariant that guarantees no false negatives.

**Q4.** Why does adding a new element not break the invariant for previously added elements?

**Q5.** If insert uses seed A but query uses seed B, what can happen?

**Q6.** Why cannot an element be deleted from a standard Bloom filter by resetting its bits to 0?

**Q7.** Given m = 1000 and k = 4, as n increases while m and k stay constant, which direction does the false-positive rate move?

**Q8.** Write the approximate formula for false-positive probability in terms of m, n, and k.

**Q9.** With p = 1%, roughly how many bits per element does the approximation formula require? Why does the example choose around 7 hash functions?

**Q10.** If all bits are 1, how does the Bloom filter respond? Does the no-false-negative guarantee still hold?

**Q11.** Why can a counting Bloom filter support deletion, and under what conditions can deletion create false negatives?

**Q12.** Why is a Bloom filter often placed in front of a hash set or database?

### Answer Hints

1. “Definitely absent” if at least one hashed bit is 0; “possibly present” if all hashed bits are 1.
2. Other elements may have coincidentally turned on all bits checked for that element.
3. For every added element x and every hash function i, `B[h_i(x)] = 1`.
4. Insert only flips bits from 0 to 1, never resetting old bits; positions of older elements remain on.
5. Query checks different positions from insert, risking hitting a 0 bit and falsely returning “definitely absent”.
6. Bits may be shared by multiple elements; resetting a bit can erase evidence of another element.
7. False-positive rate rises because more bit writes make the array increasingly full.
8. \(p_{fp}\approx(1-e^{-kn/m})^k\), assuming uniform and sufficiently independent hashes.
9. \(m/n\approx-\ln(0.01)/(\ln2)^2\approx9.6\) bits per element; \(k\approx(m/n)\ln2\approx6.64\), rounded to 7.
10. Every query returns “possibly present”. No false negatives still holds, though the filter can no longer screen out absent elements.
11. Counters track how many times a position is used; erroneous deletes, underflow, or counter overflow can drive a counter to 0 while another element still needs that position.
12. The filter quickly eliminates most absent keys; “possibly present” cases are verified against the exact source.

## Key Takeaways

A Bloom filter stores m bits and uses k hash functions. `Insert(x)` turns on all bits at the hash positions; `query(x)` returns “definitely absent” if at least one bit is 0, and returns only “possibly present” if all bits are 1. False positives occur when an uninserted element happens to check bits already turned on by other elements.

The core invariant is that every added element always has all its hash bits equal to 1. Because insertion only sets bits and queries use the same hash functions, standard Bloom filters have no false negatives. This guarantee requires setting all positions on insert, keeping m/k/seed/canonicalization identical, never clearing bits, preventing concurrent lost updates, and never restoring stale or corrupted state.

For n elements, the approximate false-positive rate is \(p_{fp}\approx(1-e^{-kn/m})^k\). Approximate optimal sizing and hash count are \(m=-n\ln p/(\ln2)^2\) and \(k=(m/n)\ln2\). Exceeding capacity raises false positives without creating false negatives on its own. Bloom filters excel as pre-filters ahead of exact membership sources; when deletion is needed, consider counting Bloom filters with careful counter management.
