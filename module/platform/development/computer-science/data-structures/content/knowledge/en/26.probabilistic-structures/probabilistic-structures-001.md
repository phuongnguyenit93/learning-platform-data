# Trading Accuracy for Memory or Speed

## 1. Why Do We Need Probabilistic Data Structures?

A system may have to process millions or billions of records while both memory and query time are limited. Storing all data exactly with traditional structures can consume too much RAM, require too many accesses, or take too long to update.

A **probabilistic data structure** uses less memory or performs faster operations by accepting a describable and controllable form of error. Instead of storing every detail of the data, it keeps a summary sufficient to answer specific types of queries.

For example:

- A Bloom Filter quickly answers whether an element might have appeared or has definitely not appeared.
- A Count-Min Sketch estimates the frequency of a key in a data stream.
- HyperLogLog estimates the number of distinct elements without storing the entire set.
- Reservoir Sampling maintains a fixed-size uniform random sample from a stream of unknown length.
- MinHash estimates the Jaccard similarity between two sets.

These structures do not replace all exact structures. They are suitable when an application can tolerate a specific error type and knows how to handle approximate results.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build a foundation across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on invariants, operations, and time/space complexity to choose the right structure. This lesson in the **Probabilistic Structures** chapter introduces how probabilistic summaries trade a portion of accuracy for memory or speed.

After this lesson, you will be able to:

1. Distinguish approximate structures from randomized algorithms that still return exact results.
2. Identify false positives, false negatives, overestimates, and statistical error.
3. Choose a structure based on query type and error contract.
4. Estimate memory and parameters for Bloom Filter, Count-Min Sketch, and HyperLogLog.
5. Explain Reservoir Sampling and MinHash.
6. Determine when exact data must be stored alongside a summary.
7. Evaluate trade-offs using workload, data distribution, and practical error thresholds.

## 2. Two Groups of Probabilistic Algorithms to Distinguish

Not every algorithm that uses randomness returns an approximate result.

### 2.1. Randomized Algorithms That Remain Exact

An algorithm may use randomness to choose a pivot, processing order, or internal structure, yet still produce an exact result when executed properly. For example, randomized quicksort sorts accurately; randomness only affects runtime.

### 2.2. Approximate Data Structures

A probabilistic data structure typically compresses information and cannot answer every question exactly. It comes with an error contract:

- It may allow false positives without false negatives.
- It may only estimate frequency with one-sided error.
- It may estimate counts with relative error.
- It may return a representative random sample instead of all data.

It is important to clearly identify which types of error are acceptable before choosing a structure.

## 3. Reading an Error Contract

A description such as “99% accuracy” is usually not enough. You need to ask:

1. Which queries are supported?
2. In which direction can error occur?
3. Is error measured as absolute or relative?
4. What is the probability of violating the guarantee?
5. Does the guarantee hold for a single query or simultaneously across many queries?
6. Do results vary with data order or random seed?

### 3.1. False Positives and False Negatives

- **False positive:** the structure says “yes” when the element is not actually present.
- **False negative:** the structure says “no” when the element is actually present.

A standard Bloom Filter after successful insertions has no false negatives, but can have false positives. It is a good choice for a fast filtering step when a false positive only causes the system to perform an extra check against the original data.

### 3.2. Absolute and Relative Error

If the true value is x and the estimate is x-hat:

\[
e_{abs}=|\hat{x}-x|
\]

\[
e_{rel}=\frac{|\hat{x}-x|}{|x|}
\]

Relative error is unsuitable when x equals 0; in that case, define a separate metric or use absolute error.

### 3.3. Failure Probability

A probabilistic guarantee typically takes the form:

\[
P(\text{error exceeds threshold})\le\delta.
\]

Where delta is the allowable failure probability. Reducing delta generally requires more memory, more hash functions, or more samples.

## 4. Quick Selection Table

| Structure | Primary Query | Error Pattern | Typical Memory |
| --- | --- | --- | --- |
| Bloom Filter | Could this member exist? | False positives; no false negatives if used properly | Bit array |
| Cuckoo Filter | Could this member exist? Supports deletion | False positives; insertion may fail when full | Fingerprints in buckets |
| Count-Min Sketch | What is the key's frequency? | Never underestimates true frequency with non-negative updates | Counter matrix |
| HyperLogLog | How many distinct elements? | Statistical relative error | A number of small registers |
| Reservoir Sampling | Uniform sample from a stream? | Random sample, not a summary of all elements | Array of k elements |
| MinHash | How similar are two sets? | Jaccard estimate | Signature of q values |

You cannot use a Bloom Filter to return occurrence counts, nor can you use HyperLogLog to enumerate elements. Each structure is designed for a specific class of questions.

## 5. Bloom Filter: Membership Testing with a Bit Array

A Bloom Filter represents a set using m bits and k hash functions. Initially, all bits are 0.

When adding an element x:

1. Compute the k hash positions of x.
2. Set the bits at those positions to 1.

When checking x:

1. Recompute the k positions.
2. If at least one bit is 0, x was definitely not added.
3. If all bits are 1, x might have been added.

Multiple elements can set the same bit to 1. Therefore, an element that was never added can still see all its bits equal to 1 due to collisions; that is a false positive.

~~~text
Initial bit array:
0 0 0 0 0 0 0 0 0 0 0 0

Add A: set positions 1, 4, 8
0 1 0 0 1 0 0 0 1 0 0 0

Add B: set positions 2, 4, 10
0 1 1 0 1 0 0 0 1 0 1 0

Check C:
If one of C's positions is 0 -> definitely absent.
If all positions are 1 -> possibly present.
~~~

### 5.1. Computing False-Positive Probability

Assume m bits, n inserted elements, and k independent, uniformly distributed hash functions. After kn bit sets, the probability that a bit remains 0 is approximately:

\[
P(bit=0)\approx\left(1-\frac{1}{m}\right)^{kn}
\approx e^{-kn/m}.
\]

Therefore, the probability that a bit is 1 is:

\[
1-e^{-kn/m}.
\]

A query for an absent element suffers a false positive if all k bits are 1:

\[
f\approx\left(1-e^{-kn/m}\right)^k.
\]

This is an approximation when the hash functions are sufficiently good and m is sufficiently large.

### 5.2. Choosing the Optimal Number of Hash Functions

For fixed m and n, the optimal number of hash functions is approximately:

\[
k^*=\frac{m}{n}\ln 2.
\]

At this point, roughly half the bits are set. Choosing too few hash functions causes many elements to collide; choosing too many turns on nearly every bit and increases false positives.

### 5.3. Computing the Bit Count from a False-Positive Target

To keep the false-positive probability at or below f, the required number of bits is approximately:

\[
m=-\frac{n\ln f}{(\ln 2)^2}.
\]

Bits per element:

\[
\frac{m}{n}=-\frac{\ln f}{(\ln 2)^2}.
\]

For example, with f = 0.01, about 9.6 bits per element are needed and the optimal k is approximately 7. Practical figures require rounding and accounting for implementation overhead.

### 5.4. What a Bloom Filter Can and Cannot Do

A standard Bloom Filter:

- Can answer “definitely not present”.
- Can answer “possibly present”.
- Does not store keys to enumerate elements.
- Does not report occurrence counts.
- Does not safely support deleting individual elements using an ordinary bit array.

If deletion is needed, you can use a Counting Bloom Filter with counters instead of bits, or a Cuckoo Filter. These variants increase memory usage and introduce their own failure cases.

## 6. Simple Bloom Filter Implementation

The example below uses double hashing: deriving k positions from two hash values. This is a practical technique to avoid invoking an independent hash function k times; the theoretical analysis above assumes positions are sufficiently uniformly distributed.

~~~python
import hashlib
import math


def as_bytes(value):
    if isinstance(value, bytes):
        return b"bytes:" + value
    if isinstance(value, str):
        return b"str:" + value.encode("utf-8")
    raise TypeError("key must be str or bytes")


class BloomFilter:
    def __init__(self, expected_items, false_positive_rate=0.01):
        if type(expected_items) is not int or expected_items < 1:
            raise ValueError("expected_items must be a positive integer")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate must be between 0 and 1")

        self.expected_items = expected_items
        self.target_fpr = false_positive_rate
        self.bit_count = math.ceil(
            -expected_items * math.log(false_positive_rate)
            / (math.log(2) ** 2)
        )
        self.hash_count = max(
            1,
            round(self.bit_count / expected_items * math.log(2)),
        )
        self.bits = bytearray((self.bit_count + 7) // 8)
        self.inserted_count = 0

    def _positions(self, value):
        data = as_bytes(value)
        digest = hashlib.blake2b(
            data,
            digest_size=16,
            person=b"bloom-filter",
        ).digest()
        first = int.from_bytes(digest[:8], "big")
        second = int.from_bytes(digest[8:], "big") % self.bit_count
        if second == 0:
            second = 1
        while math.gcd(second, self.bit_count) != 1:
            second += 1
            if second >= self.bit_count:
                second = 1

        for index in range(self.hash_count):
            yield (first + index * second) % self.bit_count

    def add(self, value):
        for position in self._positions(value):
            byte_index, bit_index = divmod(position, 8)
            self.bits[byte_index] |= 1 << bit_index
        self.inserted_count += 1

    def might_contain(self, value):
        for position in self._positions(value):
            byte_index, bit_index = divmod(position, 8)
            if not (self.bits[byte_index] & (1 << bit_index)):
                return False
        return True
~~~

### 6.1. Example

~~~python
members = BloomFilter(expected_items=100_000, false_positive_rate=0.01)
members.add("user-100")
members.add("user-200")

assert members.might_contain("user-100") is True
maybe_present = members.might_contain("user-999")
~~~

`maybe_present` may be `False` (definitely absent) or `True` (potentially a false positive). Never write a test requiring an uninserted key to always return `False`; that violates the Bloom Filter contract.

### 6.2. Expected Items and Overload

The `expected_items` parameter is the designed capacity. If significantly more elements are inserted, the fraction of set bits increases and the false-positive probability rises above the target.

A Bloom Filter does not automatically expand when full. If scale grows, you need to allocate a new larger filter, use multiple generational filters, or choose a scalable structure.

## 7. Cuckoo Filter and Counting Bloom Filter

A standard Bloom Filter cannot delete an element because multiple elements may set the same bit. Clearing a bit could cause another element to be reported as non-existent.

### 7.1. Counting Bloom Filter

A Counting Bloom Filter replaces each bit with a counter:

- Insert increments counters at the hash positions.
- Delete decrements the corresponding counters.
- Query checks whether all counters are greater than 0.

It supports deletion, but counters require more bits than single bits. If a counter overflows or delete is called multiple times for an absent element, the structure can produce false negatives. Insert/delete lifecycles and counter bounds must be carefully controlled.

### 7.2. Cuckoo Filter

A Cuckoo Filter stores a short fingerprint of each element in buckets. When adding an element:

1. Compute the fingerprint.
2. Compute a primary bucket and an alternate bucket from the fingerprint.
3. If a bucket has space, store the fingerprint.
4. If both are full, relocate an existing fingerprint to its alternate bucket via a cuckoo relocation chain.

Query checks for the fingerprint in the two buckets. Short fingerprints can collide, so false positives still occur.

An important advantage is that a Cuckoo Filter supports deleting stored fingerprints, whereas a standard Bloom Filter does not support safe deletion. However:

- Insert can fail if relocation cannot find an empty slot.
- Fingerprint size and bucket load affect the false-positive probability.
- Deleting by an absent key may collide with another key's fingerprint; the API and application must understand this risk.

### 7.3. Which Filter to Choose?

| Need | Common Choice |
| --- | --- |
| Only insert and membership checks | Bloom Filter |
| Need deletion, load not too close to threshold | Cuckoo Filter |
| Need insert/delete counting per hash position | Counting Bloom Filter |
| Need to enumerate elements or fetch exact data | Structure storing original data |

A filter is typically a fast screening layer in front of an exact data store. When the filter answers “possibly present”, the application still queries the underlying store to confirm.

## 8. Count-Min Sketch: Frequency Estimation

A Bloom Filter only answers membership questions. When you need to know how many times a key appears in a stream, you can use a **Count-Min Sketch (CMS)**.

A CMS is a counter matrix with w columns and d rows, each row having its own hash function. For key x, on each update:

1. Hash x in each row.
2. Increment the corresponding counter.

To estimate the frequency of x, take the minimum across the d selected counters:

\[
\hat{f}(x)=\min_{1\le j\le d}C[j,h_j(x)].
\]

### 8.1. Why Take the Minimum?

Hash collisions only increase counters due to other keys. With non-negative updates, each selected counter is never smaller than the true frequency of x. Taking the minimum reduces the excess inflation caused by collisions.

Therefore, a standard CMS with non-negative updates has the property:

\[
\hat{f}(x)\ge f(x).
\]

It can overestimate, but it never underestimates under this update model.

### 8.2. Parameters and Error Guarantees

To bound additive error within epsilon times total weight N with probability at least 1 − delta, choose approximately:

\[
w=\left\lceil\frac{e}{\epsilon}\right\rceil,\qquad
d=\left\lceil\ln\frac{1}{\delta}\right\rceil.
\]

Then, for a fixed query key and non-negative updates:

\[
P\left(\hat f(x)\le f(x)+\epsilon N\right)\ge 1-\delta.
\]

Here N is the total number of updates (or total non-negative weight), epsilon controls the additive error, and delta controls the probability of exceeding the bound.

### 8.3. Example

An event stream has 10 million hits. If epsilon = 0.01, the additive error is bounded at 1% of the total updates, i.e., 100,000 hits, with probability controlled by delta.

This is a theoretical upper bound, not a prediction that every key will be off by exactly 100,000. Frequent keys often have estimates closer to their true values.

## 9. Count-Min Sketch Implementation

The example uses integer counters and per-row salted hash functions:

~~~python
import hashlib
import math


class CountMinSketch:
    def __init__(self, epsilon=0.01, delta=0.001):
        if epsilon <= 0:
            raise ValueError("epsilon must be positive")
        if not 0 < delta < 1:
            raise ValueError("delta must be between 0 and 1")

        self.width = math.ceil(math.e / epsilon)
        self.depth = math.ceil(math.log(1 / delta))
        self.table = [
            [0] * self.width
            for _ in range(self.depth)
        ]
        self.total = 0

    def _index(self, item, row):
        data = as_bytes(item)
        digest = hashlib.blake2b(
            data,
            digest_size=8,
            person=("cms-" + str(row)).encode("ascii"),
        ).digest()
        return int.from_bytes(digest, "big") % self.width

    def add(self, item, count=1):
        if type(count) is not int or count < 0:
            raise ValueError("count must be a non-negative integer")
        for row in range(self.depth):
            column = self._index(item, row)
            self.table[row][column] += count
        self.total += count

    def estimate(self, item):
        return min(
            self.table[row][self._index(item, row)]
            for row in range(self.depth)
        )
~~~

### 9.1. Usage Example

~~~python
frequencies = CountMinSketch(epsilon=0.01, delta=0.001)
for event in ["search", "view", "search", "purchase", "search", "view"]:
    frequencies.add(event)

assert frequencies.estimate("search") >= 3
assert frequencies.estimate("view") >= 2
assert frequencies.estimate("purchase") >= 1
assert frequencies.total == 6
~~~

The assertions use greater-than-or-equal because collisions can make the estimated result higher than the true frequency.

### 9.2. Update Limitations

The no-underestimation guarantee relies on non-negative updates. If frequencies must be decremented using negative updates, this property is no longer guaranteed in the simple model above; error bounds and the possibility of negative counters require a different model.

CMS also does not store a list of keys. It only answers the frequency of a queried key; to find top-k keys, an additional candidate generation mechanism or candidate-tracking structure is needed.

## 10. HyperLogLog: Estimating Distinct Elements

Suppose a system receives billions of events and needs to know how many distinct users visited. An exact set must retain every ID, which can consume a lot of memory.

**HyperLogLog (HLL)** estimates cardinality by observing bit patterns in hash values:

- Hash each element into a nearly uniformly distributed bit string.
- Use the leading bits to select a register.
- Observe the number of leading 0 bits in the remaining part.
- Each register keeps the maximum value observed so far.
- Combine registers to estimate the number of distinct elements.

Intuition: a hash string with many leading 0 bits is a rare event. If we observe a string with many leading zeros, the dataset has likely seen many elements.

### 10.1. Register Count and Error

HLL uses m = 2^p registers. With classical HLL and sufficient data, the relative standard error is approximately:

\[
RSE\approx\frac{1.04}{\sqrt{m}}.
\]

For example:

| Register Count m | Approximate Relative Standard Error |
| ---: | ---: |
| 256 | 6.5% |
| 1,024 | 3.25% |
| 4,096 | 1.625% |
| 16,384 | 0.8125% |

To halve the standard error, you need to quadruple the number of registers. This is a clear memory trade-off.

### 10.2. Merge

Two HLLs with the same precision p and the same hashing rules can be merged by taking the element-wise maximum across registers:

\[
M_{merged}[i]=\max(M_A[i],M_B[i]).
\]

This is very useful in distributed systems: each machine builds a local sketch and sends its registers to be merged without sending every raw ID.

Sketches using different hash functions, seeds, or precisions cannot be merged directly without an appropriate conversion step.

## 11. Basic HyperLogLog Implementation

The example below uses a 64-bit hash and the first p bits to select the register. It illustrates the core algorithm and small-cardinality correction using linear counting. Production libraries typically include additional bias corrections and handle very large cardinality ranges.

~~~python
import hashlib
import math


class HyperLogLog:
    def __init__(self, precision=10):
        if type(precision) is not int or not 4 <= precision <= 16:
            raise ValueError("precision must be in [4, 16]")
        self.precision = precision
        self.register_count = 1 << precision
        self.registers = [0] * self.register_count

    def _hash64(self, item):
        data = as_bytes(item)
        digest = hashlib.blake2b(
            data,
            digest_size=8,
            person=b"hyperlog",
        ).digest()
        return int.from_bytes(digest, "big")

    def add(self, item):
        value = self._hash64(item)
        remaining_bits = 64 - self.precision
        index = value >> remaining_bits
        suffix = value & ((1 << remaining_bits) - 1)

        if suffix == 0:
            rank = remaining_bits + 1
        else:
            rank = remaining_bits - suffix.bit_length() + 1

        self.registers[index] = max(self.registers[index], rank)

    def estimate(self):
        m = self.register_count
        if m == 16:
            alpha = 0.673
        elif m == 32:
            alpha = 0.697
        elif m == 64:
            alpha = 0.709
        else:
            alpha = 0.7213 / (1 + 1.079 / m)

        harmonic_sum = sum(
            2.0 ** (-register)
            for register in self.registers
        )
        raw_estimate = alpha * m * m / harmonic_sum

        zero_registers = self.registers.count(0)
        if raw_estimate <= 2.5 * m and zero_registers:
            return m * math.log(m / zero_registers)
        return raw_estimate
~~~

### 11.1. Example

~~~python
visitors = HyperLogLog(precision=10)
for user_id in ["u1", "u2", "u3", "u1", "u2", "u4"]:
    visitors.add(user_id)

estimate = visitors.estimate()
assert estimate > 0
~~~

The result is an estimate, so you should not write a test asserting it equals exactly 4. For small sets, linear counting reduces bias; for large datasets, the standard error is approximately 1.04/sqrt(m).

### 11.2. Limitations of the Example

- A 64-bit hash has a finite range; extremely large cardinalities require large-range correction or wider hashes.
- The alpha formula and linear counting do not include all bias corrections found in HLL++ implementations.
- Standard error is a statistical description, not an absolute bound for every dataset.
- Hashes must be stable across machines if sketches are merged.

## 12. Reservoir Sampling: Uniform Sampling from a Stream

There are problems where you do not need all the data, only a random sample of size k:

- Sampling 1,000 logs for manual inspection from a massive stream.
- Sampling transactions for analysis.
- Displaying a representative group of records without knowing the final record count in advance.

If the total number of elements N is known upfront, you can sample randomly from an array. In a stream, however, N is unknown and storing all elements is impossible. **Reservoir Sampling** maintains a reservoir of exactly k elements and guarantees that every seen element has probability k/N of being selected.

### 12.1. Reservoir Sampling Algorithm R

1. Place the first k elements into the reservoir.
2. For each subsequent i-th element (1-indexed), pick a random integer j in [0, i−1].
3. If j < k, replace the element at position j in the reservoir with the new element.
4. If j ≥ k, ignore the new element.

Memory is O(k), independent of total stream length.

### 12.2. Why Is the Sample Uniform?

After seeing i elements, assume each element has probability k/i of being in the reservoir.

For the (i+1)-th element:

- It is selected with probability k/(i+1).
- An existing element currently in the reservoir is replaced with probability (1/k) × (k/(i+1)) = 1/(i+1).
- Therefore, an existing element remains with probability (k/i) × (1 − 1/(i+1)) = k/(i+1).

Thus, after every step, every seen element has the same probability k/i of being retained. This is the inductive proof of uniformity.

## 13. Reservoir Sampling Implementation

~~~python
import random


def reservoir_sample(stream, sample_size, seed=None):
    if type(sample_size) is not int or sample_size < 0:
        raise ValueError("sample_size must be a non-negative integer")

    rng = random.Random(seed)
    reservoir = []
    seen = 0

    for item in stream:
        seen += 1
        if len(reservoir) < sample_size:
            reservoir.append(item)
            continue

        if sample_size == 0:
            continue

        position = rng.randrange(seen)
        if position < sample_size:
            reservoir[position] = item

    return reservoir
~~~

### 13.1. Example

~~~python
sample = reservoir_sample(range(1_000_000), sample_size=100, seed=7)
assert len(sample) == 100
assert len(set(sample)) == 100
~~~

Every element in a single run has an equal chance of entering the reservoir. Two runs with different seeds typically produce different samples.

### 13.2. Conditions and Limitations

- The sample is uniform by element position in the stream, not automatically uniform by group or by time.
- If a user appears 1,000 times, they have a higher chance of appearing than a user who appears once.
- If you need stratified sampling by region or event type, you must maintain separate reservoirs per group or use an appropriate sampling algorithm.
- The function above holds Python objects in RAM; if items are very large, store IDs or references to a data store instead.
- Standard random generators are suitable for statistical sampling, not for generating tokens or secrets requiring cryptographic security.

## 14. MinHash: Estimating Jaccard Similarity

Given two sets A and B, the Jaccard similarity is:

\[
J(A,B)=\frac{|A\cap B|}{|A\cup B|}.
\]

J = 1 when the two sets are identical (and their union is non-empty), and J = 0 when they are disjoint.

Storing both sets completely makes comparison expensive in memory and time. **MinHash** creates a compact signature for each set using multiple random hash functions.

Given a random permutation pi over the element domain, define:

\[
h_\pi(A)=\min_{x\in A}\pi(x).
\]

An important property holds:

\[
P(h_\pi(A)=h_\pi(B))=J(A,B).
\]

Intuition: the smallest element under the permutation in the union A ∪ B has probability of belonging to the intersection A ∩ B equal to the ratio of intersection size to union size.

### 14.1. Signature of q Values

Use q independent or sufficiently diverse hashes:

\[
sig(A)=(h_1(A),h_2(A),\ldots,h_q(A)).
\]

Estimate Jaccard similarity by the fraction of matching positions:

\[
\hat J(A,B)=
\frac{|\{i:sig_i(A)=sig_i(B)\}|}{q}.
\]

With ideal independent hashes, the variance of the estimator is:

\[
Var(\hat J)=\frac{J(1-J)}{q}.
\]

The standard deviation decreases as 1/sqrt(q). Increasing signature length makes the estimate more stable, at the cost of memory and signature generation time.

### 14.2. Applications

- Finding near-duplicate documents in search engines.
- Clustering web pages with similar content.
- Comparing token sets of two texts.
- Detecting datasets with high overlap.

MinHash estimates the Jaccard similarity of sets of elements. If you need cosine similarity of weighted vectors, another method such as SimHash or suitable random projections is needed.

## 15. Simple MinHash Implementation

The following example creates q deterministic hashes using different salts. It approximates q random permutations using near-independent hash functions; estimate quality depends on the quality of the hash family.

~~~python
import hashlib


def minhash_signature(items, num_hashes=128):
    if type(num_hashes) is not int or num_hashes < 1:
        raise ValueError("num_hashes must be a positive integer")

    unique_items = {as_bytes(item) for item in items}
    if not unique_items:
        return tuple([None] * num_hashes)

    signature = []
    for seed in range(num_hashes):
        person = b"minhash" + seed.to_bytes(4, "big")
        minimum = None

        for item in unique_items:
            digest = hashlib.blake2b(
                item,
                digest_size=8,
                person=person,
            ).digest()
            value = int.from_bytes(digest, "big")
            if minimum is None or value < minimum:
                minimum = value

        signature.append(minimum)

    return tuple(signature)


def estimate_jaccard(signature_a, signature_b):
    if len(signature_a) != len(signature_b):
        raise ValueError("both signatures must have the same length")
    if not signature_a:
        raise ValueError("signatures must not be empty")
    return sum(
        a == b
        for a, b in zip(signature_a, signature_b)
    ) / len(signature_a)
~~~

### 15.1. Example

~~~python
document_a = {"graph", "tree", "hash", "queue"}
document_b = {"graph", "tree", "heap", "queue"}

signature_a = minhash_signature(document_a, num_hashes=256)
signature_b = minhash_signature(document_b, num_hashes=256)

similarity = estimate_jaccard(signature_a, signature_b)
assert 0 <= similarity <= 1
~~~

The exact Jaccard similarity in the example is 3/5 = 0.6. The estimate from 256 positions is usually close to this value, though not guaranteed to be exact.

### 15.2. Implementation Limitations

The code computes each hash for every element and every seed, so signature generation costs O(q × |S|). Large systems typically use optimized libraries, represent tokens as integers, and batch hash computations.

For empty inputs, two empty signatures are represented by all `None` values so the estimated Jaccard similarity is 1; one empty set and one non-empty set yield 0. This is a convention for the empty-empty case, since the original Jaccard definition has a denominator of 0.

## 16. Parameter and Cost Comparison

Let:

- n: number of elements or updates.
- m: number of bits in a Bloom Filter or number of registers in HLL depending on context.
- k: number of hash positions in a Bloom Filter or reservoir size.
- w, d: width and depth of a Count-Min Sketch.
- q: number of hashes in a MinHash signature.

| Structure | Main Memory | Update Time | Query |
| --- | --- | --- | --- |
| Bloom Filter | O(m) bits | O(k) | O(k) membership |
| Counting Bloom | O(m) counters | O(k) | O(k) membership |
| Cuckoo Filter | O(number of buckets × bucket size × fingerprint bits) | Usually expected constant; relocation may take multiple steps | Check two buckets |
| Count-Min Sketch | O(wd) counters | O(d) | O(d) estimate |
| HyperLogLog | O(m) registers | O(1) per element | O(m) estimate/merge |
| Reservoir Sampling | O(k) elements | Expected O(1) per element | O(k) to read sample |
| MinHash | O(q) hashes per set | O(q|S|) in naive approach | O(q) signature comparison |

These are asymptotic costs and ignore payload size, hashing cost, allocation, and memory access patterns. In real implementations, those factors can determine speed.

## 17. Choosing a Structure by the Question to Answer

Start from the product question:

| Question | Suitable Structure | Reason |
| --- | --- | --- |
| Could this key already exist? | Bloom/Cuckoo Filter | Compact membership |
| Roughly how many times does this key appear? | Count-Min Sketch | Stream frequency estimation |
| How many distinct users are there? | HyperLogLog | Cardinality with small memory |
| Take k random records from an unknown-length stream | Reservoir Sampling | Uniform sample, fixed memory |
| How similar are the token sets of two documents? | MinHash | Jaccard estimation |
| Need to enumerate all elements or confirm with certainty? | Exact set/database | Sketches do not store full original data |

### 17.1. Can the Question Tolerate False Positives?

If a false positive only causes an extra lookup to an exact store, a Bloom Filter is very useful. For example, a cache can query a filter before hitting a database; a “possibly present” answer triggers a database check.

If a false positive would wrongly reject a valid user, skip access permissions, or lose a transaction, do not use a filter as the sole decision source.

### 17.2. Does the Question Require Non-Underestimation?

Count-Min Sketch is suitable when overestimates are acceptable, such as preliminary ranking of frequent keys. If the system needs symmetric estimates or lower bias, consider Count Sketch or another structure with a different contract.

### 17.3. Do You Need a Total Count or a List?

HyperLogLog returns cardinality, not a list of IDs. If you later need to know who visited, you still have to store identifying data in another store.

## 18. Combining Approximate Structures with Exact Data

A common architecture uses sketches to filter or summarize while original data is persisted in an exact system:

~~~text
                  Event Stream
                       |
             +---------+---------+
             |                   |
             v                   v
      Exact Data Store     Sketch/Filter
             |                   |
             |            Fast result
             |                   |
             +------ verify -----+
                       |
                       v
                Product Result
~~~

Examples:

- Query the database only when the Bloom Filter reports “possibly present”.
- Use CMS to find keys with high estimated frequencies, then count the candidates exactly in the log store.
- Use HLL to track daily unique visitors; billing systems still use exact data when absolute charging accuracy is required.
- Use MinHash to find candidate near-duplicate document pairs; run exact comparison on candidates afterward.

This preserves speed and memory benefits while keeping a verification path when needed.

## 19. Hashing, Seeds, and Randomness Quality

The analysis of these structures assumes hash values are sufficiently uniformly distributed and rows/hash functions have appropriate independence.

In implementation:

- Use a stable hash if sketches must be shared or merged across processes.
- Do not use Python's default `hash()` as a persistent format because string hashing can be randomized across processes.
- Ensure CMS rows have distinct salts.
- Use the same hash, seed, and parameters when merging sketches.
- Avoid weak hashes that cause structured keys to produce skewed distributions.

The examples in this lesson use salted BLAKE2b to demonstrate stable hashing. This does not automatically make the structure secure against adversaries; public-facing systems may need keyed hashes or dedicated anti-attack mechanisms.

### 19.1. Hash Collisions Are Not an Out-of-Model Bug

Collisions are part of the design:

- Bloom/Cuckoo Filters use fingerprints or bit positions, resulting in false positives.
- CMS has collisions that inflate counters.
- HLL relies on hash bit distributions.
- MinHash relies on permutation/hash properties to estimate intersection/union.

What needs to be controlled is the probability and impact of collisions, rather than assuming collisions never occur.

## 20. Growing Data Over Time and Sliding Windows

Some structures accumulate state over time:

- Bloom Filters have more and more bits set; the false-positive rate increases.
- CMS counters grow with updates and may need periodic reset/rotation.
- HLLs can be merged by day or partition, but cannot individually delete a single element.
- A reservoir holds a uniform sample of the entire stream seen so far; it does not automatically represent only the last 24 hours.

If statistics over a time window are needed:

1. Divide state into buckets by minute/hour/day.
2. Maintain a sketch per bucket.
3. Merge buckets within the query window.
4. Discard old buckets upon expiration.

Not every sketch supports subtraction or deletion. HLLs can merge via max, but you cannot subtract an old day's HLL from a total HLL to recover the remainder accurately. CMS with counters also requires caution with subtraction due to collisions. Separate bucketed designs are generally safer.

## 21. Choosing Parameters from an Error Budget

Do not choose parameters merely because a popular example uses them. Start from product requirements:

1. Identify expected number of elements or total updates.
2. Identify the acceptable error type.
3. Identify the maximum failure probability.
4. Calculate memory using the formulas.
5. Measure on representative data and test overload scenarios beyond expectations.

### 21.1. Bloom Filter Selection Example

Suppose you need membership for 1 million keys with a target false-positive rate of 0.1%:

\[
n=10^6,\qquad f=0.001.
\]

Approximate bit count:

\[
m=-\frac{10^6\ln(0.001)}{(\ln 2)^2}
\approx 14.38\times 10^6\text{ bits}.
\]

This is roughly 1.8 MB for the bit array, excluding object and allocation overhead. Optimal hash count:

\[
k\approx\frac{m}{n}\ln 2\approx 10.
\]

This is an initial estimate; benchmarks should measure the actual false-positive rate after inserting the expected workload.

### 21.2. Count-Min Sketch Selection Example

Suppose epsilon = 0.005 and delta = 0.001:

\[
w=\lceil e/0.005\rceil,\qquad
d=\lceil\ln(1000)\rceil.
\]

Width is around 544 counters, depth is 7 rows. Total is roughly 3,808 counters. If each counter is a 64-bit integer, counter payload is around 30 KB, excluding Python list and object overhead.

The additive error is bounded within 0.5% of total updates with at least 99.9% probability for a fixed key query under the standard guarantee.

### 21.3. HyperLogLog Selection Example

To target a standard error of about 2%:

\[
\frac{1.04}{\sqrt m}\le 0.02
\Rightarrow m\ge 2704.
\]

Choose m as a power of two, such as 4,096 registers. Then precision p = 12. This is an approximate standard error, not a guarantee that every estimate falls within ±2%.

## 22. Quality Measurement and Testing

A probabilistic structure needs both functional and statistical testing.

### 22.1. Functional Checks

- Bloom: every added key must be reported as possibly present.
- CMS: with non-negative updates, estimates must be no lower than true frequency.
- HLL: results must be non-negative and tend close to true cardinality when element count is large enough.
- Reservoir: sample has exact size min(k, N), with no duplicate stream positions.
- MinHash: estimates must lie in [0, 1], and more similar sets should yield higher estimates than less similar sets across multiple trials.

### 22.2. Statistical Checks

Generate multiple datasets with:

- Uniform distributions.
- Heavily skewed distributions (heavy hitters).
- Many duplicate keys.
- Structured keys like prefixes or sequential numbers.
- Expected load and overload.

Measure:

- Filter false-positive rate.
- Absolute/relative cardinality error.
- CMS overestimation.
- Reservoir uniformity across multiple runs.
- MinHash Jaccard error compared to exact computation.

A single run is not enough to evaluate a probability distribution. Repeat across multiple seeds or independent datasets.

### 22.3. Using an Exact Structure as an Oracle

In tests, maintain an exact set or dictionary alongside the sketch. Use it to compute ground truth:

~~~python
exact_members = set()
for item in incoming_items:
    exact_members.add(item)
    bloom.add(item)

for item in known_absent_items:
    if bloom.might_contain(item):
        false_positive_count += 1

observed_fpr = false_positive_count / len(known_absent_items)
~~~

For CMS, compare `estimate` with an exact `Counter`. For HLL, compare `estimate` with `len(set)`. For MinHash, compare with exact Jaccard. Ground-truth data is only used in testing and need not exist on the production hot path.

## 23. Common Pitfalls

| Pitfall | Consequence | How to Avoid |
| --- | --- | --- |
| Treating Bloom “possibly present” as definitely present | Accepting absent elements | Verify against an exact data store |
| Thinking a standard Bloom Filter has no false positives | Broken business logic | Set an FPR threshold and measure in practice |
| Directly clearing Bloom bits to delete | Creates false negatives for other elements | Use a deletion-supporting variant or rebuild |
| Inserting far beyond `expected_items` | False-positive rate rises | Monitor load and expand/rebuild |
| Using CMS with negative updates while trusting old guarantees | Estimates may underestimate or skew | Only rely on non-negative guarantees for non-negative updates |
| Thinking CMS returns top-k keys | No key list to rank | Combine with candidate tracking or key store |
| Thinking HLL stores IDs | Cannot enumerate users | Store raw data elsewhere |
| Comparing HLLs with different precisions/hashes | Wrong merge or estimate | Standardize precision, hash, and seed |
| Using Reservoir as a sample of a recent window | Sample represents the whole stream seen | Use bucketed/windowed reservoirs |
| Using MinHash for cosine similarity | Wrong metric estimated | Choose a sketch matching the similarity metric |
| Using unstable hashes for merging | Machines map to different positions/registers | Use deterministic hashes and unified config |
| Testing with only one seed | Fails to catch distributional bias | Repeat across multiple seeds and workloads |
| Confusing standard error with an absolute bound | Promising unguaranteed accuracy | State confidence/probability and bound type clearly |
| Ignoring language overhead | Underestimating actual RAM usage | Measure RSS/heap of the real implementation |
| Using a sketch as the sole data source when auditing is needed | Cannot recover original records | Keep logs or exact stores as required |

## 24. Security and Operational Limits

Probabilistic structures are not automatically safe against adversarial inputs. Attackers can deliberately craft keys that cause collisions, saturate filters, or inflate counters.

Some principles:

- Rate-limit and bound input sizes.
- Monitor item counts, bit fill ratios, and counter loads.
- Use keyed hashes or hash-flooding defenses when inputs are externally controlled.
- Do not use a Bloom Filter in place of access control checks.
- Do not use sketches for billing or legal decisions without exact verification.
- Record version, parameters, hash algorithm, and seeds when persisting sketches.

Sketches can still be sensitive aggregate data. For instance, HLL does not hold IDs directly, yet still reflects user scale; access control and retention policies must still be governed.

## 25. Workflow for Introducing Probabilistic Structures

A practical workflow:

1. **Define the query:** membership, frequency, cardinality, sample, or similarity.
2. **Define the error:** false positive, overestimate, relative error, or sampling probability.
3. **Select the structure:** use the selection table in Section 4.
4. **Compute the budget:** memory, hash count, counter/register count, and sample size.
5. **Choose the exact data source:** define fallback or audit steps if needed.
6. **Test:** validate against an exact oracle on representative workloads.
7. **Monitor:** track load, error, false-positive rate, and update latency.
8. **Plan lifecycle:** reset, merge, rotate, or rebuild across data windows.

### 25.1. When Should You Not Use Them?

Do not use approximate structures as the sole source when:

- Every result must be strictly exact.
- You need to enumerate or recover all elements.
- A false positive/overestimate would cause unacceptable damage.
- Data is too small for sketch overhead to pay off.
- Update rates or scale shifts far exceed design assumptions.

In those cases, an exact structure or hybrid model may be more suitable.

## 26. Mini Project: Event Stream Analytics Dashboard

**Context:** A service receives event streams from multiple servers. Operations wants to know roughly how many distinct users are active, which event keys occur frequently, and collect a sample of logs for inspection.

### 26.1. Requirements

- Bloom Filter checks whether a user ID might have appeared.
- HyperLogLog estimates distinct user IDs.
- Count-Min Sketch estimates event key frequencies.
- Reservoir Sampling collects a sample of up to 500 events.
- MinHash compares token sets of two document groups.
- An exact data store or log archive exists to verify when needed.

### 26.2. Processing Flow

~~~text
             Event stream
                  |
       +----------+-----------+
       |          |           |
       v          v           v
    Bloom        HLL         CMS
 membership   cardinality  frequency
       |          |           |
       +----------+-----------+
                  |
             Reservoir
              sample
                  |
          Dashboard summary

Document sets ---> MinHash ---> Similarity estimate
~~~

### 26.3. Invariants and Checks

- Every user ID is added to Bloom and HLL using the same normalization rule.
- CMS only receives non-negative updates in the basic model.
- Reservoir never exceeds 500 elements.
- HLLs are merged only when using the same precision/hash.
- MinHash compares signatures with the same number of positions and same hash family.
- Critical decisions use exact data for verification.

### 26.4. Completion Criteria

The project is complete when you can explain the error type of each component, estimate memory before deployment, test against exact data as an oracle, and define a reset/merge/monitoring strategy as the stream grows.

## 27. Practice Exercises and Hints

### Exercise 1 — False Positive

A Bloom Filter returns `True` for a key that was never inserted. What kind of error is this?

**Hint:** False positive.

### Exercise 2 — False Negative

Can a standard Bloom Filter return `False` for a successfully inserted key?

**Hint:** No, provided bits are not deleted, there is no memory corruption, and the same hashing rules are used.

### Exercise 3 — Bloom Bits

With m bits and n elements, does increasing the number of hash functions k indefinitely always improve the filter?

**Hint:** No; too many hashes turn on too many bits, increasing the false-positive rate.

### Exercise 4 — Bloom Memory

To reduce the false-positive rate while keeping n fixed, what usually needs to change?

**Hint:** Increase bit count m; the optimal hash count changes as well.

### Exercise 5 — Cuckoo Filter

What is a notable advantage of a Cuckoo Filter over a standard Bloom Filter?

**Hint:** It supports deleting stored fingerprints.

### Exercise 6 — Count-Min

Why does CMS take the minimum of the hashed counters?

**Hint:** Collisions only inflate counters under non-negative updates; taking the minimum reduces overestimation.

### Exercise 7 — CMS Direction

With non-negative updates, can CMS underestimate the true frequency?

**Hint:** Not in the standard model; every selected counter is at least the true frequency.

### Exercise 8 — CMS Width

How does width depend on epsilon?

**Hint:** `w = ceil(e/epsilon)`.

### Exercise 9 — CMS Depth

To make failure probability delta smaller, how does depth change?

**Hint:** Increases proportionally to `ln(1/delta)`.

### Exercise 10 — HyperLogLog

What type of query does HLL answer?

**Hint:** Distinct element count estimation (cardinality).

### Exercise 11 — HLL Error

If the number of registers is quadrupled, how does the relative standard error change?

**Hint:** Roughly halves, because it is proportional to `1/sqrt(m)`.

### Exercise 12 — HLL Merge

Why do two HLLs need the same precision and hash configuration to merge directly?

**Hint:** Registers must represent the same hash partitioning and scale.

### Exercise 13 — Reservoir

With N elements and a reservoir of size k, what is the probability each element is selected?

**Hint:** `k/N`.

### Exercise 14 — Reservoir Memory

Why is Reservoir Sampling suitable for a stream of unknown length?

**Hint:** Memory is always O(k), without storing the entire stream.

### Exercise 15 — MinHash

What similarity metric does MinHash estimate?

**Hint:** Jaccard similarity.

### Exercise 16 — MinHash Signature

If a signature has q positions, how is the Jaccard estimate computed?

**Hint:** The fraction of positions where both signatures match out of q.

### Exercise 17 — Sketches vs. Raw Data

Why cannot HLL replace a user ID store?

**Hint:** HLL only retains a cardinality summary and does not store the list of elements.

### Exercise 18 — Hash Stability

Why should Python's default `hash()` not be used as a persistent hash for merging sketches across processes?

**Hint:** String hashes can be randomized between processes.

### Exercise 19 — Sliding Windows

Why cannot you subtract an old day's HLL from a total HLL to get the cardinality of the remaining days?

**Hint:** Merging uses element-wise `max` on registers, which has no inverse subtraction operation to recover prior information.

### Exercise 20 — Structure Selection

An application needs exact transaction counts for billing. Should it rely solely on CMS?

**Hint:** No; exact data must be used as the source of truth, while CMS only supports approximate analytics.

## 28. Checklist and Summary

Before deploying a probabilistic structure into a system, verify:

1. **Query:** does the structure support the right query type?
2. **Error type:** is error a false positive, overestimate, or relative error?
3. **Direction:** is any error direction guaranteed not to occur?
4. **Probability:** how is delta or failure probability defined?
5. **Capacity:** does data scale fit within design assumptions?
6. **Memory:** are payload and actual runtime overhead accounted for?
7. **Hash:** is the hash function stable and appropriately distributed?
8. **Merge:** do sketches share precision, seed, and hash configuration?
9. **Delete:** does the structure support safe deletion?
10. **Window:** is there a plan to reset/rotate/bucket over time?
11. **Oracle:** is exact data available for testing?
12. **Monitoring:** are FPR, bias, latency, and memory tracked?
13. **Fallback:** do results need verification before critical decisions?
14. **Security:** could adversarial input overload hashes or filters?
15. **Use case:** do memory/speed savings justify the accepted error?

### Key Takeaways

- Probabilistic data structures compress information to trade memory or speed for a describable error model.
- Bloom Filters answer membership with false positives and no false negatives under standard conditions.
- Cuckoo Filters support fingerprint deletion; Counting Bloom uses counters to support deletion but requires careful management.
- Count-Min Sketch estimates frequencies and never underestimates under non-negative updates.
- HyperLogLog estimates cardinality with relative standard error approximately `1.04/sqrt(m)`.
- Reservoir Sampling draws a uniform sample of size k using O(k) memory.
- MinHash estimates Jaccard similarity via the fraction of matching signature positions.
- Hashes, seeds, parameters, and normalization rules must remain consistent across updates and merges.
- Sketches do not store raw data; keep an exact source when enumeration, auditing, or strict decisions are needed.

**Conclusion:** No single probabilistic structure fits every query. Bloom Filters optimize membership, Count-Min Sketch estimates frequency, HyperLogLog estimates distinct counts, Reservoir Sampling keeps uniform samples, and MinHash estimates set similarity. Each structure carries its own error contract tied to memory, hashing, and workload parameters. Start from the question to answer, quantify acceptable error, test against exact data, and preserve a verification path for decisions requiring absolute accuracy.
