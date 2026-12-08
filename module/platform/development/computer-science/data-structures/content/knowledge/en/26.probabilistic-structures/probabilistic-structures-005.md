# Why Standard Bloom Filters Do Not Support Arbitrary Deletion

A **Bloom filter** is a probabilistic data structure used to quickly check whether an element might have appeared in a set or definitely has not appeared. It is highly memory-efficient and does not store the original elements. In return, a standard Bloom filter only turns bits on when adding elements; multiple elements can share a bit. If you delete an element by turning its bits off, you may inadvertently turn off a bit that another element still relies on, creating a **false negative**. Therefore, a standard Bloom filter supports insertion and lookup, but does not safely support deleting an arbitrary element.

This lesson belongs to the **Probabilistic Structures** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will construct a Bloom filter from a bit array and hash functions, trace a concrete collision to see why deletion fails, analyze false positives and bit/hash sizing, implement a standard Bloom filter in Python, and compare it with Counting Bloom Filters and Cuckoo Filters—structures that do have deletion mechanisms. The core focus is distinguishing two facts: a standard Bloom filter has no false negatives when only adding and querying properly; however, deleting by clearing bits can break that guarantee.

## 1. The Low-Memory Membership Testing Problem

A service may need to check whether a URL, email, product code, or key has been seen before. Storing the entire set in a hash set yields exact results, but memory can grow huge when element counts reach hundreds of millions.

A Bloom filter provides an approximate answer:

- If the filter returns **definitely not present**, the element was definitely never added (assuming no invalid deletion and no implementation bug).
- If the filter returns **possibly present**, the element might have been added or this is a false positive.

A Bloom filter accepts false positives to save memory. It does not accept false negatives in append-only mode: an added element must always be recognized as “possibly present”.

## 2. Basic Structure: Bit Array and Multiple Hash Functions

A Bloom filter has:

- An array of m bits, all initially 0.
- k independent hash functions or hash positions simulated using double hashing.
- A set of added elements, without storing the original elements in the filter.

For each element x, the hash functions produce k positions:

\[
h_1(x),h_2(x),\ldots,h_k(x)\in\{0,\ldots,m-1\}.
\]

When adding x, we turn on the bits at those positions. When checking x, we read those k bits back:

- If at least one bit is 0, x was definitely not added.
- If all bits are 1, x might have been added.

~~~text
Initial bit array:
index:  0 1 2 3 4 5 6 7 8 9
bits:   0 0 0 0 0 0 0 0 0 0

Add element A at positions [1, 4, 7]:
bits:   0 1 0 0 1 0 0 1 0 0

Add element B at positions [2, 4, 8]:
bits:   0 1 1 0 1 0 0 1 1 0
~~~

Bit 4 is used by both A and B. The filter only records that bit 4 is on; it does not store how many elements depend on this bit.

## 3. Why Cannot We Delete by Turning Bits Off?

Suppose A has hash positions [1, 4, 7] and B has [2, 4, 8]. After adding both:

~~~text
index:  0 1 2 3 4 5 6 7 8 9
bits:   0 1 1 0 1 0 0 1 1 0
                  ^
             A and B share bit 4
~~~

To delete A, the seemingly natural approach is turning off bits 1, 4, and 7:

~~~text
After clearing A's bits:

index:  0 1 2 3 4 5 6 7 8 9
bits:   0 0 1 0 0 0 0 0 1 0
~~~

However, B still needs bit 4 to be recognized as possibly present. Because bit 4 was turned off, checking B sees a 0 bit and concludes B is definitely absent. This is a false negative: B was added yet the filter answers “no”.

The cause is not poor hash functions. The cause is that **bits are shared across multiple elements, yet a standard Bloom filter stores neither ownership nor reference counts per bit**.

## 4. False Positives and False Negatives

Two distinct error types:

| Result | Meaning | Append-Only Standard Bloom Filter |
| --- | --- | --- |
| True positive | Added element, filter returns “possibly present” | Can occur |
| False positive | Unadded element, filter returns “possibly present” | Can occur |
| True negative | Unadded element, filter returns “definitely absent” | Can occur |
| False negative | Added element, filter returns “definitely absent” | Never occurs if append-only and error-free |

False positives are a pre-designed trade-off. False negatives break the fundamental contract of a Bloom filter and are usually far more dangerous, because the system may skip data that genuinely exists.

For example, if a Bloom filter decides whether to query a database:

- False positive: the system makes one extra DB query, slower but still correct.
- False negative: the system skips the DB and wrongly reports that the record does not exist.

## 5. What Information Is Lost When Storing Only Bits?

When adding an element, a standard Bloom filter performs an OR operation:

\[
bits[h_i(x)]\leftarrow 1.
\]

An OR only records “turned on at least once”. It does not store:

- Which element turned the bit on.
- How many elements turned the bit on together.
- Whether a bit is used by one element or many.
- Which bit can be safely turned off after deleting an element.

Thus, from the current bit state, it is impossible to deduce whether a bit is still needed. Two different sets of elements can produce the exact same bit array.

This is intentional information loss to save memory, and also the reason arbitrary deletion cannot be done safely on a standard Bloom filter.

## 6. A Small Counterexample You Can Compute by Hand

Suppose a filter has 5 bits and each element uses 2 positions:

- A uses bits 0 and 2.
- B uses bits 2 and 4.

After adding A and B:

~~~text
bit index: 0 1 2 3 4
bit value: 1 0 1 0 1
~~~

Delete A by setting bits 0 and 2 to 0:

~~~text
bit index: 0 1 2 3 4
bit value: 0 0 0 0 1
~~~

Checking B requires bits 2 and 4. Bit 2 is 0, so B is reported as absent even though B was never deleted.

A single bit can represent multiple elements; a clear operation cannot know which bits other elements still require.

## 7. Why Cannot This Be Fixed by Checking Before Deleting?

One might think: before deleting A, call `might_contain(A)`. If it returns true, clear A's bits.

This does not solve the problem:

1. `might_contain(A)` only confirms all of A's bits are on.
2. It does not indicate which bits belong exclusively to A.
3. It does not indicate whether another element shares those bits.
4. Turning off a bit can still break B.

Moreover, Bloom filters have false positives. An element never added can still return true. Therefore, `might_contain` cannot be used as exact proof that an element exists to permit deletion.

## 8. False-Positive Probability Depends on m, n, and k

Let:

- m: number of bits in the filter.
- n: number of element insertions (roughly distinct elements if no duplicates are inserted).
- k: number of hash positions per element.

After inserting n elements, a specific bit remains 0 with approximate probability:

\[
\left(1-\frac{1}{m}\right)^{kn}
\approx e^{-kn/m}.
\]

Therefore, the probability a bit is 1 is approximately:

\[
1-e^{-kn/m}.
\]

An absent element suffers a false positive if all k checked bits are 1. Approximately:

\[
p\approx\left(1-e^{-kn/m}\right)^k.
\]

The formula assumes hash positions are nearly independent and uniformly distributed across m bits. This is an approximate sizing model, not a strict guarantee for every dataset and hash function.

## 9. Choosing the Optimal Hash Count

For fixed m and n, the optimal number of hash functions is approximately:

\[
k^*=\frac{m}{n}\ln 2.
\]

At this point, about half of the bits are set, balancing collision probability against the number of checks.

If k is too small:

- Each element flips only a few bits.
- Many absent elements can match those positions.
- False positives increase.

If k is too large:

- Each insertion flips many bits.
- The bit array saturates quickly.
- Checks cost extra hashes and false positives can rise as well.

More hash functions is not always better; k must be chosen relative to m/n.

## 10. Choosing Bit Count from a False-Positive Target

Given a target false-positive probability p for n expected elements, the approximate minimum bit count is:

\[
m=-\frac{n\ln p}{(\ln 2)^2}.
\]

Then choose:

\[
k=\operatorname{round}\left(\frac{m}{n}\ln 2\right).
\]

For example, with n = 100,000 and p = 0.01:

- m is approximately 958,506 bits.
- k is approximately 7 hash functions.
- Raw bit memory is around 120 KB (excluding object overhead).

If actual elements far exceed expected n, the set-bit ratio increases and false positives exceed the initial target. Standard Bloom filters do not auto-expand; you can use a Scalable Bloom Filter or allocate a new filter as capacity approaches.

## 11. Standard Bloom Filter Implementation in Python

The example below accepts items of type `bytes`. Each position uses a BLAKE2b hash prefixed by the hash index. This is a simple illustrative approach, not the only choice; high-performance systems often use double hashing to reduce hash invocations.

~~~python
import hashlib
import math


class BloomFilter:
    def __init__(self, expected_items, false_positive_rate):
        if expected_items <= 0:
            raise ValueError("expected_items must be > 0")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate must be in (0, 1)")

        self.expected_items = expected_items
        self.target_rate = false_positive_rate
        self.m = max(
            1,
            math.ceil(
                -expected_items * math.log(false_positive_rate)
                / (math.log(2) ** 2)
            ),
        )
        self.k = max(
            1,
            round((self.m / expected_items) * math.log(2)),
        )
        self.bits = bytearray((self.m + 7) // 8)
        self.insertions = 0

    def _positions(self, item):
        if not isinstance(item, bytes):
            raise TypeError("BloomFilter expects bytes items")

        for i in range(self.k):
            payload = i.to_bytes(4, "big") + item
            digest = hashlib.blake2b(
                payload,
                digest_size=8,
            ).digest()
            yield int.from_bytes(digest, "big") % self.m

    def add(self, item):
        for position in self._positions(item):
            byte_index, bit_index = divmod(position, 8)
            self.bits[byte_index] |= 1 << bit_index
        self.insertions += 1

    def might_contain(self, item):
        for position in self._positions(item):
            byte_index, bit_index = divmod(position, 8)
            if not (self.bits[byte_index] & (1 << bit_index)):
                return False
        return True

    def estimated_false_positive_rate(self):
        n = self.insertions
        return (1 - math.exp(-self.k * n / self.m)) ** self.k


bloom = BloomFilter(
    expected_items=100_000,
    false_positive_rate=0.01,
)
bloom.add(b"alice@example.com")
bloom.add(b"bob@example.com")

assert bloom.might_contain(b"alice@example.com")
assert bloom.might_contain(b"bob@example.com")

# May be False: if True, it only means "possibly present".
maybe_present = bloom.might_contain(b"carol@example.com")
~~~

This class intentionally has no `remove` or `delete` method. That is part of the data contract: setting bits alone does not retain enough information to safely delete an individual element.

## 12. Counting Bloom Filter: Adding Counters Instead of Bits

A **Counting Bloom Filter** replaces each bit with a small counter:

- Add x: increment counters at x's hash positions.
- Delete x: decrement the corresponding counters.
- Check x: if any counter is 0, definitely absent; if all are positive, possibly present.

~~~text
Standard Bloom filter:
index:     0 1 2 3 4 5
bits:      0 1 0 1 1 0

Counting Bloom Filter:
index:     0 1 2 3 4 5
counters:  0 2 0 1 3 0
~~~

If A and B both use position 4, its counter rises to 2. When A is deleted, the counter drops to 1, so B remains recognized.

A Counting Bloom Filter supports deleting elements known to be in the set. However, it uses more memory because each position needs a multi-bit counter instead of a single bit.

## 13. Counting Bloom Filter Implementation with Controlled Deletion

A Counting Bloom Filter still has false positives. If deletion is called for an uninserted element, its hash positions may all have positive counters due to collisions with other elements. Decrementing counters then can cause false negatives.

The example below keeps `known_counts` to verify exact element membership and insertion counts before decrementing counters. This map is an exact tracking ledger that increases memory; in real systems, an external authoritative data store can handle that verification.

~~~python
import hashlib
import math
from collections import Counter


class CountingBloomFilter:
    def __init__(self, expected_items, false_positive_rate):
        if expected_items <= 0:
            raise ValueError("expected_items must be > 0")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate must be in (0, 1)")

        self.m = max(
            1,
            math.ceil(
                -expected_items * math.log(false_positive_rate)
                / (math.log(2) ** 2)
            ),
        )
        self.k = max(
            1,
            round((self.m / expected_items) * math.log(2)),
        )
        self.counters = [0] * self.m
        self.known_counts = Counter()

    def _positions(self, item):
        if not isinstance(item, bytes):
            raise TypeError("CountingBloomFilter expects bytes")

        for i in range(self.k):
            payload = i.to_bytes(4, "big") + item
            digest = hashlib.blake2b(
                payload,
                digest_size=8,
            ).digest()
            yield int.from_bytes(digest, "big") % self.m

    def add(self, item):
        positions = list(self._positions(item))
        for position in positions:
            self.counters[position] += 1
        self.known_counts[item] += 1

    def might_contain(self, item):
        return all(
            self.counters[position] > 0
            for position in self._positions(item)
        )

    def remove(self, item):
        # Only delete when the tracking ledger confirms this element was added.
        if self.known_counts[item] == 0:
            return False

        for position in self._positions(item):
            if self.counters[position] <= 0:
                raise RuntimeError("Counter invariant violated")

        for position in self._positions(item):
            self.counters[position] -= 1

        self.known_counts[item] -= 1
        if self.known_counts[item] == 0:
            del self.known_counts[item]
        return True


counting = CountingBloomFilter(1000, 0.01)
counting.add(b"A")
counting.add(b"B")
assert counting.might_contain(b"A")
assert counting.remove(b"A")
assert counting.might_contain(b"B")
assert not counting.remove(b"A")
~~~

Note: if the same element is added twice, it must be removed twice to undo all its contributions. `known_counts` ensures the example never decrements counters for an uninserted element. Without this ledger, the delete API must require callers to only delete elements guaranteed to exist; checking that all counters are positive is insufficient.

## 14. Counter Risks

A Counting Bloom Filter solves bit-sharing by storing counts, yet introduces limitations:

- **Counter overflow:** counters have limits if using 4-bit or 8-bit fields. A heavily incremented position can overflow.
- **Counter underflow:** excessive deletions can drive counters negative or cause wrap-around.
- **False positive on delete:** an unadded element may have all positive counters due to collisions; deleting it can corrupt other elements.
- **Duplicate inserts:** exact insertion counts must be tracked if deleting one occurrence at a time.
- **Memory:** each counter needs multiple bits compared to a single standard Bloom bit.
- **Concurrency:** counter updates need atomicity or proper locking to prevent lost increments/decrements.

In the illustrative code, Python integers do not overflow fixed bit widths, yet an exact ledger is still needed. In systems using small counters, bit width and overflow policies must be clearly specified.

## 15. Cuckoo Filter: Storing Fingerprints to Support Deletion

A **Cuckoo Filter** stores a short fingerprint of each element in one of two candidate buckets. When deleting, it searches for a matching fingerprint in those buckets and removes one fingerprint entry.

Advantages:

- Supports approximate checks and deletion of inserted elements.
- Can save memory at certain target false-positive rates.
- Supports dynamic insert/delete more conveniently than standard Bloom filters.

Limitations:

- Insertion can fail when buckets are full and fingerprint relocation finds no empty slot.
- Short fingerprints can collide, so false positives still occur.
- Deleting a non-existent element may accidentally delete another element's matching fingerprint; callers still must know the element actually belongs to the set.
- Handling duplicates requires explicit rules on copy counts.

Both Counting Bloom Filters and Cuckoo Filters support deletion in their own ways, yet neither turns probabilistic testing into exact testing.

## 16. Comparing the Options

| Structure | Add | Check | Arbitrary Delete of Known Element | Relative Memory |
| --- | --- | --- | --- | --- |
| Standard Bloom filter | Yes | Yes, false positives | Unsafe | Lowest |
| Counting Bloom Filter | Yes | Yes, false positives | Yes, requires verifying element exists | Higher |
| Cuckoo Filter | Yes, can fail when full | Yes, false positives | Yes, requires exact fingerprint/element | Typically low to moderate |
| Hash set | Yes | Exact | Yes | Substantially higher in many cases |

With k hash functions and m positions:

| Structure | Add | Check | Delete | Main Memory |
| --- | --- | --- | --- | --- |
| Standard Bloom filter | O(k) | O(k) | Not safely supported | m bits |
| Counting Bloom Filter | O(k) | O(k) | O(k), if element is known to exist | m counters |
| Cuckoo Filter | Expected O(1) buckets, may have kick chains | O(1) buckets | O(1) buckets | Fingerprints in buckets |
| Hash set | Expected O(1) | Expected O(1) | Expected O(1) | O(n) elements and overhead |

If a Counting Bloom Filter uses an extra `known_counts` ledger to guard deletions, actual memory also includes O(n) exact tracking entries. The table above describes only the probabilistic structure's counters; verification store costs must be accounted for separately.

Choose the structure according to requirements:

- Only need fast checks and a mostly growing set: Standard Bloom filter.
- Need deletion, accept counters, and have an element verification source: Counting Bloom Filter.
- Need a probabilistic structure with deletion and fingerprints: Cuckoo Filter.
- Need strictly exact membership results: hash set or suitable database.

## 17. Standard Bloom Filter Applications

Bloom filters fit scenarios where data is mostly append-only:

- **Cache admission:** check whether a key might have appeared before querying an expensive data source.
- **URL crawling:** screen seen URLs to avoid redundant downloads; if URLs must be removed, use another structure or accept rebuilding.
- **Databases/SSTables:** quickly check whether a key might reside in an immutable data file.
- **Preliminary deduplication:** filter duplicate candidates before exact checking against the data store.
- **Distributed data routing:** reduce network queries to shards that definitely lack a key.

If a set undergoes continuous add/delete lifecycles, a standard Bloom filter may be unsuitable. One operational pattern is creating fresh filters over time windows and replacing an entire old filter upon expiration; that is batch deletion/rebuilding, not arbitrary single-element deletion.

## 18. Rebuilding, Partitioning, and Other Variants

When elements must be removed from a standard Bloom filter, a safe option is rebuilding the filter from the remaining active set:

1. Take a snapshot of the authoritative source set.
2. Create a new empty Bloom filter.
3. Re-insert all remaining elements.
4. Swap to the new filter once built.

Rebuild cost is O(nk) bit updates, yet it never corrupts other elements. For large datasets, filters can be partitioned by time or shard to drop an entire expired partition at once.

**Scalable Bloom Filter** appends sub-filters as element counts grow, expanding capacity while controlling the overall false-positive rate. It solves exceeding capacity, not arbitrary deletion.

**Stable Bloom Filter** continuously decrements a subset of counters to forget old data, suited to data streams prioritizing recent elements. Forgetting is probabilistic, so old elements can vanish; it is not an exact key-based deletion mechanism.

## 19. Common Mistakes and Testing

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Turning off bits when deleting an element | Causes false negatives for elements sharing bits | Do not expose delete on standard Bloom |
| Treating `might_contain` as proof an element was added | False positives can trigger wrong deletions | Verify against an exact data source |
| Using a Bloom filter as a hash set | Cannot recover original items or confirm exactly | Use only for approximate membership |
| Choosing m too small | Bits saturate, high false positives | Compute m from expected n and p |
| Choosing k too large | Raises cost and saturates bits faster | Use k near (m/n) ln 2 |
| Exceeding expected item count | False positives exceed target | Monitor load and expand/rebuild |
| Deleting in a Counting Bloom Filter without verifying membership | Other elements' counters get decremented | Use exact source or tracking ledger |
| Mishandling duplicate inserts | One delete may remove too much if counts are off | Track multiplicity |
| Small counter overflow | Filter returns wrong results | Choose wide-enough counters and handle overflow |
| Assuming Cuckoo Filters have no false positives | Can accidentally delete colliding fingerprints | Only delete elements known to exist |
| Confusing Stable Bloom Filter with exact deletion | Data is forgotten probabilistically | Pick according to application semantics |

Tests to include:

- Insert an element and verify the filter never returns false.
- Insert two elements sharing at least one bit, simulate bit clearing, and observe the false negative.
- Test false positives using many uninserted elements.
- Counting Bloom Filter: add A/B sharing a counter, delete A, and verify B remains possibly present.
- Repeated deletions or deleting uninserted elements must be rejected by the ledger-guarded class.
- Insert past expected capacity and observe estimated false-positive rate.

## 20. Selection Process and Self-Check Questions

Before choosing a Bloom filter:

1. **Define semantics:** do you need “definitely absent” or exact membership?
2. **Define data lifecycle:** append-only, batch expiration, or single-element add/delete?
3. **Estimate load:** element count n, false-positive target p, and growth rate.
4. **Calculate configuration:** pick m via formula, then near-optimal k.
5. **Protect invariants:** only set bits on add; never clear individual bits on standard Bloom.
6. **If deletion is needed:** use a Counting Bloom Filter with a verification source, Cuckoo Filter, or exact structure.
7. **Check duplicates:** decide whether an element can be inserted multiple times and needs per-occurrence deletion.
8. **Monitor false positives:** measure empirically and scale/rebuild when load exceeds expectations.
9. **Evaluate memory and concurrency:** account for counter costs, atomic updates, and authoritative sources.

### Self-Check Questions

1. What information does a standard Bloom filter store?
2. Why can multiple elements turn on the same bit?
3. What happens if you delete A by turning off all bits A set?
4. Why does an append-only standard Bloom filter have no false negatives?
5. How do false positives differ from false negatives?
6. Why does checking A before deleting not tell you which bits belong exclusively to A?
7. How does false-positive probability depend on m, n, and k?
8. What is the formula for choosing bit count m from n and p?
9. Why is the optimal hash count approximately (m/n) ln 2?
10. What extra information does a Counting Bloom Filter store compared to standard Bloom?
11. Why does a Counting Bloom Filter still require verifying an element before deletion?
12. How do duplicate inserts affect Counting Bloom Filter deletion?
13. Where does a Cuckoo Filter store fingerprints and how does it support deletion?
14. When is rebuilding a filter safer than deleting individual elements?
15. What problems do Scalable Bloom Filters and Stable Bloom Filters solve?

**Summary:** A standard Bloom filter only stores set bits, not which element needs which bit. Because multiple elements share bits, clearing bits when deleting an element can cause another element to be reported as absent—creating a false negative. Thus the standard structure supports **add** and **might_contain**, not safe **delete**. When deletion is needed, use a Counting Bloom Filter with membership verification, a Cuckoo Filter, or an exact structure; always account for false positives, duplicate inserts, and memory costs.
