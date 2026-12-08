# HyperLogLog for Distinct Element Count Estimation

## 1. The Distinct Element Counting Problem

A service may receive billions of events per day and need to know how many distinct users, distinct IP addresses, or distinct products were viewed. This is the **cardinality counting** problem: counting the number of distinct elements in a stream or dataset.

The straightforward approach puts every key into a set:

~~~python
unique_users = set()
for event in events:
    unique_users.add(event.user_id)

count = len(unique_users)
~~~

The result is exact, yet memory grows with the number of distinct IDs. If cardinality reaches hundreds of millions or billions, the set can consume more RAM than the service's budget.

**HyperLogLog (HLL)** is a probabilistic data structure that uses a small number of registers to estimate cardinality. It does not retain the list of IDs; instead, HLL observes bit patterns of hash values and aggregates that information into an estimate.

Key trade-offs:

- Memory scales with register count m, not linearly with the number of seen elements.
- Relative standard error decreases approximately as \(1/\sqrt{m}\).
- HLL supports merging summaries to count the union of multiple streams.
- The output is a statistical estimate, not an exact count.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on invariants, operations, and time/space complexity to select the right structure. This lesson in the **Probabilistic Structures** chapter focuses on HyperLogLog and how to use it to estimate distinct counts in small memory.

After this lesson, you will be able to:

1. Explain why leading 0 bits of a hash carry information about cardinality.
2. Describe how a hash is split into a register index and a rank.
3. Update registers using the maximum operation.
4. Explain the harmonic estimator and small-cardinality correction.
5. Estimate standard error from register count.
6. Implement HLL with `add`, `estimate`, and `merge`.
7. State hashing assumptions, deletion limitations, and testing against exact sets.

## 2. Why Do Hashes Reveal Set Scale?

Assume a hash function produces uniformly distributed bit strings. Then:

- Probability the first bit is 0 is approximately 1/2.
- Probability the first two bits are 0 is approximately 1/4.
- Probability the first three bits are 0 is approximately 1/8.
- Probability of r consecutive leading 0 bits is approximately \(2^{-r}\).

A hash with many leading 0 bits is a rare event. Observing a string with r leading 0 bits gives the intuition that enough distinct elements were hashed to encounter such a rare pattern.

With n distinct elements hashed independently, the maximum number of leading 0 bits observed typically scales around \(\log_2 n\). HLL refines this rough estimator by partitioning hashes across many buckets and combining observations.

### 2.1. Intuitive Example

Suppose the observed hash portions contain:

~~~text
1010...
0011...
0001...
1001...
0000...
~~~

Leading 0 counts are 0, 2, 3, 0, and 4 respectively. The maximum is 4. A group with more observations has a higher chance of encountering rare strings with more leading zeros.

You should not rely solely on a single global maximum across all hashes; one rare outlier can swing the estimate wildly. HLL splits data across many registers to gather multiple local observations and combine them.

## 3. Splitting a Hash into Register Index and Rank

HLL uses a hash of width b bits. In this example, b = 64.

Choose precision p, giving:

\[
m=2^p
\]

registers.

Each hash is divided into two parts:

1. The first p bits serve as the register index.
2. The remaining b − p bits measure rank, i.e., the number of leading 0 bits plus 1.

For hash h:

\[
index(h)=\text{integer value of the first p bits}
\]

\[
rank(h)=\text{number of leading 0 bits in the remainder}+1.
\]

If the remainder is all 0 bits, rank equals b − p + 1.

### 3.1. Example with an 8-Bit Hash

For illustration, suppose b = 8 and p = 2:

~~~text
Hash:          10 000101
               ^^ ^^^^^^
               |     |
               |     +-- suffix used to compute rank
               +-------- register index

index = binary(10) = 2
suffix = 000101
rank = 3 + 1 = 4
~~~

We update register 2 with the maximum of its old value and the new rank.

### 3.2. Why Are Multiple Registers Needed?

Two elements can map to the same register. Each register stores the largest rank observed in that group. More registers provide more independent observations, reducing the variance of the estimate.

With only one register, one unusual hash can dominate the entire output. With m registers, information from many groups is combined.

## 4. HyperLogLog Invariants

Given m registers \(M[0],M[1],\ldots,M[m-1]\), standard HLL maintains these invariants:

1. Register count always equals \(m=2^p\).
2. Registers only increase or stay the same when adding elements.
3. \(M[j]\) is the largest rank among hashes assigned to register j.
4. Every element is normalized and hashed under the exact same rule.
5. HLL instances to be merged must share the same precision and hash configuration.
6. Register values stay within the valid domain defined by suffix bit count.

Adding an element modifies at most one register:

\[
M[index]\leftarrow\max(M[index],rank).
\]

HLL does not store original elements, so you cannot retrieve IDs or delete an individual ID from registers.

## 5. Updating Registers with Maximum

For each element x:

1. Compute stable hash h(x).
2. Take the first p bits to get register index j.
3. Compute the rank of the suffix.
4. Update \(M[j]=\max(M[j],rank)\).

Example:

~~~text
Current register 2 = 3
Element A gives index=2, rank=4
New register 2 = max(3, 4) = 4

Element B gives index=2, rank=2
Register 2 remains = max(4, 2) = 4
~~~

The maximum operation makes state monotonically non-decreasing. Adding the same element again never reduces a register or alters the recorded result; HLL is idempotent with respect to duplicate insertions.

## 6. Estimating Cardinality from Registers

A register with a high rank suggests its group has seen many elements. We convert each rank to \(2^{-M[j]}\) and take the harmonic mean across registers.

Let:

\[
Z=\sum_{j=0}^{m-1}2^{-M[j]}.
\]

Raw estimate:

\[
E=\alpha_m\frac{m^2}{Z}.
\]

Where \(\alpha_m\) is a bias-correction constant depending on register count:

| m | \(\alpha_m\) |
| ---: | ---: |
| 16 | 0.673 |
| 32 | 0.697 |
| 64 | 0.709 |
| 128 and above | \(0.7213/(1+1.079/m)\) |

### 6.1. Why Use the Harmonic Mean?

The harmonic mean gives smaller values greater weight than an ordinary arithmetic mean. This fits the quantity \(2^{-rank}\), which shrinks exponentially as rank increases.

Taking a direct arithmetic mean over ranks would let a few unusually large registers skew the result too heavily. HLL uses this calibrated estimator to combine observations more stably.

### 6.2. Example Computing Z

Suppose there are four registers:

~~~text
M = [1, 2, 2, 3]

Z = 2^-1 + 2^-2 + 2^-2 + 2^-3
  = 0.5 + 0.25 + 0.25 + 0.125
  = 1.125
~~~

With m = 4, this example only illustrates computing Z; standard alpha formulas are calibrated for larger valid register counts, so m = 4 should not be used as a standard HLL configuration.

## 7. Small Cardinalities and Linear Counting

When item count is small relative to register count, many registers remain 0. The raw estimate can suffer significant bias.

Let V be the number of registers still equal to 0. Linear counting estimates cardinality as:

\[
E_{LC}=m\ln\frac{m}{V}.
\]

Intuition: if hashes distribute uniformly, a new element hits a given register with probability 1/m. When counts are small, the fraction of empty registers provides a good estimate of seen items.

Classical HLL typically switches to linear counting in the small-cardinality regime, e.g., when the raw estimate does not exceed \(2.5m\) and empty registers exist. HLL++ variants employ finer empirical bias corrections and switching thresholds.

### 7.1. Example

Suppose m = 1,024 registers and V = 1,000 registers remain 0:

\[
E_{LC}=1024\ln(1024/1000)\approx24.3.
\]

The estimate puts cardinality around 24, matching the fact that most registers are still empty.

### 7.2. When No Empty Registers Remain

If V = 0, the linear counting formula is undefined. Use the main estimator or another correction. Never divide by 0 or take `log` when V = 0.

## 8. Relative Error and Register Count

For classical HLL with a good hash function, the relative standard error (RSE) is approximately:

\[
RSE\approx\frac{1.04}{\sqrt{m}}.
\]

Since \(m=2^p\):

\[
RSE\approx\frac{1.04}{2^{p/2}}.
\]

Reference table:

| Precision p | Registers m | Approx. RSE |
| ---: | ---: | ---: |
| 8 | 256 | 6.5% |
| 10 | 1,024 | 3.25% |
| 12 | 4,096 | 1.625% |
| 14 | 16,384 | 0.8125% |
| 16 | 65,536 | 0.40625% |

To halve RSE, you must quadruple the register count. Since m is a power of two, increasing p by 2 quadruples m.

### 8.1. RSE Is Not an Absolute Bound

RSE describes the relative standard deviation of the estimator in a statistical model. It does not mean every single result falls within ±RSE of the true cardinality.

Assuming an approximately normal distribution in the typical operating range, ±1.96 RSE is often used as an approximate 95% reference interval. This is not an absolute guarantee across all inputs or configurations.

### 8.2. Choosing Precision from a Budget

For a target RSE r:

\[
m\gtrsim\left(\frac{1.04}{r}\right)^2.
\]

Then pick m as the nearest power of two no smaller than the required value; precision is \(p=\log_2 m\).

For example, targeting RSE around 2%:

\[
m\gtrsim(1.04/0.02)^2=2704.
\]

Pick m = 4,096, i.e., p = 12, giving an approximate RSE of 1.625%.

## 9. Very Large Cardinalities and Hash-Space Correction

A b-bit hash has only \(2^b\) distinct values. As cardinality approaches the hash space size, hash collisions become significant and the estimator requires correction.

For a b-bit hash, a large-range correction is often written:

\[
E_{large}=-2^b\ln\left(1-\frac{E}{2^b}\right).
\]

This correction is meaningful only when \(0\le E<2^b\). Once the raw estimator reaches or exceeds the hash space, the structure hits its representation limit and cannot reliably estimate larger cardinalities from that b-bit hash.

With a 64-bit hash, large-range correction is typically triggered once the raw estimate exceeds roughly \(2^{64}/30\). Production systems should use proven HLL libraries to handle bias and range limits faithfully per algorithm version.

## 10. Merging Multiple HyperLogLogs

A major strength of HLL is merging two sketches of identical configuration by taking the element-wise maximum per register:

\[
M_{A\cup B}[j]=\max(M_A[j],M_B[j]).
\]

The merged sketch estimates the cardinality of the union A ∪ B, even when A and B share overlapping elements.

### 10.1. Example

~~~text
HLL A registers = [1, 4, 2, 3]
HLL B registers = [2, 2, 5, 3]

Merged registers = [2, 4, 5, 3]
~~~

You do not need to know how many items the two sets share. Register-wise max retains the strongest observation from either stream.

### 10.2. Merge Properties

Register-wise maximum has three algebraic properties:

- Commutative: `merge(A, B) = merge(B, A)`.
- Associative: `merge(merge(A, B), C) = merge(A, merge(B, C))`.
- Idempotent: `merge(A, A) = A`.

Because of this, distributed systems can merge HLLs hierarchically in trees or batches regardless of merge order.

### 10.3. Merge Conditions

Merge directly only when sketches share:

- Precision p and register count.
- Hash width.
- Hash function, version, and input normalization rules.
- Bit-splitting convention for index/rank.

If precision or hash configuration differs, registers no longer have the same meaning. You need a principled conversion or a rebuild from raw data; never blindly combine arbitrary register arrays.

## 11. Operations HLL Supports and Does Not Support

| Operation | Standard HLL |
| --- | --- |
| Add element | Yes |
| Estimate cardinality | Yes |
| Merge to estimate union | Yes, with identical configuration |
| Check whether a specific ID is in the set | No |
| Enumerate added IDs | No |
| Delete an individual ID | No |
| Get exact intersection of two sets | No |
| Estimate intersection from cardinalities | Possible via inclusion-exclusion, though error can be large |

HLL is a cardinality estimator, not a set, membership filter, or database.

### 11.1. Why Cannot We Delete?

A register keeps only the maximum rank observed. If the element that produced the maximum rank is deleted, HLL does not know what the second-largest rank was because that history was discarded.

Hence, you cannot decrement a register when deleting an ID. Practical approaches maintain HLLs in time buckets and drop expired buckets, or rebuild from active data.

### 11.2. Estimating Intersection and Error Amplification

You can write:

\[
|A\cap B|=|A|+|B|-|A\cup B|.
\]

If you have HLLs for A, B, and A ∪ B, you can plug in their estimates. However, errors from three summed/subtracted estimates can amplify, especially when the intersection is small relative to the two sets. Do not treat this result as exact or stable when sets are nearly disjoint.

## 12. Implementing HyperLogLog in Python

We use a 64-bit BLAKE2b hash with a fixed domain tag. Inputs accept `str`, `bytes`, and integers; each type gets a prefix so identical byte payloads never collide across types.

Registers are stored in a `bytearray`. This is more compact than a Python list of integers, though optimized libraries can bit-pack registers into even fewer bits.

~~~python
import hashlib
import math


class HyperLogLog:
    HASH_BITS = 64
    HASH_ID = "blake2b-64-hll-v1"

    def __init__(self, precision=12):
        if type(precision) is not int or not 4 <= precision <= 16:
            raise ValueError("precision must be an integer from 4 to 16")

        self.precision = precision
        self.register_count = 1 << precision
        self.suffix_bits = self.HASH_BITS - precision
        self.registers = bytearray(self.register_count)

    @staticmethod
    def _encode(value):
        if isinstance(value, str):
            return b"str:" + value.encode("utf-8")
        if isinstance(value, bytes):
            return b"bytes:" + value
        if isinstance(value, int) and not isinstance(value, bool):
            return b"int:" + str(value).encode("ascii")
        raise TypeError("item must be str, bytes, or int")

    @classmethod
    def _hash64(cls, value):
        digest = hashlib.blake2b(
            cls._encode(value),
            digest_size=8,
            person=b"hll-v1",
        ).digest()
        return int.from_bytes(digest, "big")

    def add(self, item):
        value = self._hash64(item)

        index = value >> self.suffix_bits
        suffix = value & ((1 << self.suffix_bits) - 1)

        if suffix == 0:
            rank = self.suffix_bits + 1
        else:
            rank = self.suffix_bits - suffix.bit_length() + 1

        if rank > self.registers[index]:
            self.registers[index] = rank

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
        raw = alpha * m * m / harmonic_sum

        zero_count = self.registers.count(0)
        if raw <= 2.5 * m and zero_count > 0:
            estimate = m * math.log(m / zero_count)
        else:
            estimate = raw

        hash_space = 1 << self.HASH_BITS
        if estimate > hash_space / 30:
            if estimate >= hash_space:
                return math.inf
            estimate = -hash_space * math.log1p(-estimate / hash_space)

        return estimate

    def merge(self, other):
        if not isinstance(other, HyperLogLog):
            raise TypeError("other must be HyperLogLog")
        if self.precision != other.precision:
            raise ValueError("cannot merge HLL with different precision")
        if self.HASH_ID != other.HASH_ID:
            raise ValueError("cannot merge HLL with different hash configuration")

        for index, value in enumerate(other.registers):
            if value > self.registers[index]:
                self.registers[index] = value
        return self

    def copy(self):
        duplicate = HyperLogLog(self.precision)
        duplicate.registers[:] = self.registers
        return duplicate

    def validate(self):
        if len(self.registers) != self.register_count:
            raise AssertionError("register count does not match precision")
        if any(
            value > self.suffix_bits + 1
            for value in self.registers
        ):
            raise AssertionError("register rank out of valid bounds")
        return True
~~~

### 12.1. How Rank Is Computed

For a q-bit suffix:

- If suffix equals 0, there are q leading 0 bits, so `rank = q + 1`.
- If suffix is non-zero with its highest 1 bit corresponding to `bit_length` L, the number of leading 0 bits is `q − L`.
- Since rank adds 1, we get `q - suffix.bit_length() + 1`.

That is why the code uses `bit_length()` instead of converting the suffix into a binary string.

### 12.2. Why Must Hashes Be Stable?

HLL splits hash bits into index and rank. If two machines use different hashes, the same ID updates different registers; merging then fails to represent the union under a single consistent mapping.

Never use Python's default `hash()` as a persistent hash across processes because string hashes can be randomized. Use the same algorithm, domain tag, and encoding rules when building any sketches meant to merge.

## 13. Usage and Testing Example

~~~python
users = HyperLogLog(precision=12)
for user_id in ["u1", "u2", "u3", "u1", "u2", "u4"]:
    users.add(user_id)

estimate = users.estimate()
assert estimate > 0
assert users.validate()

# Duplicate insertions do not alter registers.
before = users.copy()
users.add("u1")
assert users.registers == before.registers

# Merge two streams; result represents the union of both sets.
region_a = HyperLogLog(precision=12)
region_b = HyperLogLog(precision=12)

for user_id in ["u1", "u2", "u3"]:
    region_a.add(user_id)
for user_id in ["u3", "u4", "u5"]:
    region_b.add(user_id)

region_a.merge(region_b)
assert region_a.validate()
assert region_a.estimate() > 0
~~~

Do not assert `estimate == 5`, because HLL is an estimator. In functional tests, verify register invariants and merge properties; in statistical tests, evaluate error across multiple datasets and scales.

## 14. Comparing Against an Exact Set

When testing, maintain an exact set alongside as an oracle:

~~~python
exact = set()
sketch = HyperLogLog(precision=12)

for user_id in incoming_user_ids:
    exact.add(user_id)
    sketch.add(user_id)

true_cardinality = len(exact)
estimated_cardinality = sketch.estimate()

if true_cardinality:
    relative_error = (
        abs(estimated_cardinality - true_cardinality)
        / true_cardinality
    )
else:
    relative_error = 0.0
~~~

Exact sets are only for testing or small scales. Never maintain a parallel exact set in production if HLL's goal is saving memory.

### 14.1. Test Datasets

Test multiple scales and data patterns:

- Empty input.
- Single element.
- Heavy duplicates.
- Strings, bytes, and integers.
- Cardinalities small compared to m.
- Cardinalities near m and many times larger than m.
- Disjoint streams.
- Partially overlapping or completely identical streams.
- Matching hash configs and deliberately mismatched precision merge attempts.

Error from a single run is insufficient to judge quality. Iterate over multiple datasets/seeds or independent key sets and inspect the error distribution.

## 15. HLL in Distributed Systems

A common architecture:

~~~text
          Event stream
               |
       +-------+-------+
       |       |       |
       v       v       v
      HLL A   HLL B   HLL C
       |       |       |
       +-------+-------+
               |
        register-wise max
               |
               v
        HLL for A union B union C
               |
               v
       cardinality estimate
~~~

Each worker processes a slice of data and updates a local HLL. A coordinator takes the element-wise maximum across registers to build the union sketch.

### 15.1. Disjoint Partitioning Is Not Required

If the same user hits multiple workers, register-wise max still properly estimates the union's cardinality. HLL never sums per-worker counts, so it never double-counts IDs appearing in multiple places.

### 15.2. Safe Repeated Merging

Because merging is idempotent, receiving the same sketch twice does not raise registers after the first merge. This property is valuable under at-least-once message delivery, provided sketches share configuration.

## 16. Time Windows and Data Expiration

HLL supports adding and merging, not deleting individual elements. If you need cardinality over the last 24 hours:

1. Divide time into buckets, e.g., one HLL per hour.
2. Each bucket receives only events belonging to that hour.
3. On query, merge HLLs falling within the 24-hour window.
4. When an old bucket expires, drop that bucket's entire sketch.

You cannot subtract an old hour's HLL from a total HLL to recover the remaining registers. Maximum has no inverse subtraction.

Window granularity depends on bucket size. Smaller buckets give sharper time boundaries at the cost of storing more sketches.

## 17. Memory and Performance

With m registers:

- Add one element: O(1) hash evaluation and one register update.
- Estimate cardinality: O(m).
- Merge two HLLs: O(m).
- Register memory: O(m), independent of cardinality n.

If each register needs r bits, theoretical payload is around:

\[
Memory\approx m\cdot r\text{ bits}.
\]

With a 64-bit hash and typical precision p, maximum rank fits in a small number of bits; many libraries bit-pack registers to save RAM.

The Python example uses a `bytearray`, taking roughly m bytes for registers excluding object overhead. A C/C++ implementation can pack registers into fewer bits.

### 17.1. Hashing Cost

Update Big-O is O(1) for fixed hash width, yet actual runtime depends on:

- Length of keys being hashed.
- Hash algorithm.
- Input normalization rules.
- Function call and register access overhead.

For very long string keys, hashing scales with string length. Never interpret O(1) as runtime independent of payload size.

## 18. Classical HLL, HLL++, and Sparse Representation

Classical HLL allocates fixed registers upfront. That is simple and easy to merge, yet for very small cardinalities most registers sit at 0.

HLL++ implementations typically add:

- Sparse representation for small cardinalities, storing sparse observations rather than immediately allocating dense state.
- Empirically calibrated bias correction.
- Linear counting or tuned transition thresholds.
- Optimized register encoding and serialization.

Sparse representation cuts memory when data is small. As items grow, the sketch promotes to dense registers.

Do not assume every library called HyperLogLog uses the exact same estimator or compatible serialization. Check library docs, precision, hash function, and version before merging data across systems.

## 19. Comparing HyperLogLog with Alternatives

| Structure | Distinct Count | Stores Elements | Delete Individual Element | Merge |
| --- | --- | --- | --- | --- |
| Set / hash set | Exact | Yes | Yes | Exact set union |
| Sort + unique | Exact | Must store/read data | Batch | Merge raw data then unique |
| Linear Counting | Approximate | No | No | Has variants |
| HyperLogLog | Approximate | No | No | Register-wise max |
| Bloom Filter | Does not return cardinality directly | No | Not in standard version | Bitwise OR if same config |

If data is small or exact results are required, a set is usually simpler. HLL shines when cardinality is huge, memory is tight, and statistical error is acceptable.

## 20. Common Pitfalls

| Pitfall | Consequence | How to Avoid |
| --- | --- | --- |
| Thinking HLL stores an ID list | Cannot retrieve original elements | Keep a separate store if enumeration is needed |
| Unstable hashes across workers | Merge no longer shares hash space | Fix hash algorithm and encoding |
| Swapping index and suffix bits | Wrong register/rank | Consistently use leading p bits as index |
| Wrong rank when suffix is 0 | Rank off by one | Handle zero suffix explicitly |
| Adding rank to registers | Estimate inflates on duplicates | Use maximum |
| Using arithmetic mean instead of estimator | Wrong estimate distribution | Use proper HLL estimator |
| Skipping linear counting at small cardinality | Large bias when many registers are empty | Apply small-range correction |
| Dividing by zero empty registers when V = 0 | Arithmetic error | Use linear counting only when V > 0 |
| Merging HLLs with different precisions | Registers lose aligned meaning | Check precision before merge |
| Merging different hash functions | Invalid sketch union | Verify hash/version/encoding |
| Treating RSE as an absolute bound | False accuracy promises | State standard error and probability clearly |
| Deleting an ID by decrementing registers | Can erase observations of other IDs | Rebuild or use time buckets |
| Subtracting HLLs for sliding windows | Cannot invert max | Merge active buckets |
| Using HLL to count small intersections | Subtraction amplifies error | Use suitable methods and report uncertainty |
| Ignoring hash collisions | Large cardinality estimates break | Choose wide enough hash and know hash range |

## 21. Mini Project: Daily Distinct User Counter

**Context:** A platform receives events from multiple workers and needs to display daily distinct users. Each worker maintains its own HLL; the system aggregates per day and retains multi-week history.

### 21.1. Requirements

- Normalize user IDs to uniform type and encoding.
- Each worker keeps one HLL for the current day bucket.
- All workers share identical precision and hash version.
- Coordinator merges daily HLLs.
- Dashboard displays estimated cardinality alongside precision/RSE.
- Retain daily buckets for historical queries and time windows.

### 21.2. Invariants

- Every sketch uses identical precision and hash configuration.
- Registers only increase within a bucket.
- Merge uses element-wise maximum per register.
- Each bucket accepts only events within its designated time interval.
- Never decrement individual registers when users leave the system.
- Dashboard labels results as estimates.

### 21.3. Example

~~~python
worker_a = HyperLogLog(precision=12)
worker_b = HyperLogLog(precision=12)

for user_id in ["u1", "u2", "u3", "u4"]:
    worker_a.add(user_id)

for user_id in ["u3", "u4", "u5", "u6"]:
    worker_b.add(user_id)

daily = worker_a.copy()
daily.merge(worker_b)

assert daily.validate()
daily_unique_users_estimate = daily.estimate()
assert daily_unique_users_estimate > 0
~~~

The union across both workers has six distinct IDs in this example. HLL produces an estimate near six; never assert exact equality to six.

### 21.4. Completion Criteria

The project is complete when:

- Every worker produces sketches with identical configuration.
- Coordinator merges via register-wise maximum.
- IDs seen by multiple workers are not double-counted like summed counters.
- Daily buckets handle data expiration.
- Dashboard publishes precision and expected standard error.
- Tests compare against exact sets across multiple cardinalities.

## 22. Practice Exercises and Hints

### Exercise 1 — Cardinality

A stream has IDs a, b, a, c, b, d. What is the exact cardinality?

**Hint:** 4.

### Exercise 2 — Hash Prefix

Why does HLL require a nearly uniformly distributed hash function?

**Hint:** Leading-zero probabilities must stay close to \(2^{-r}\) so rank reflects scale.

### Exercise 3 — Register Count

How many registers does precision p = 10 create?

**Hint:** \(2^{10}=1024\).

### Exercise 4 — Splitting the Hash

With a 64-bit hash and p = 12, how many bits remain for the suffix?

**Hint:** 64 − 12 = 52 bits.

### Exercise 5 — Rank

An 8-bit suffix is `00010110`. What is the rank?

**Hint:** There are 3 leading 0 bits, so rank = 4.

### Exercise 6 — All-Zero Suffix

A q-bit suffix is all zeros; what is the rank?

**Hint:** q + 1.

### Exercise 7 — Register Update

A register currently equals 5, and a new item produces rank 3. What is the new value?

**Hint:** `max(5, 3) = 5`.

### Exercise 8 — Estimator

Which sum does HLL use to compute the harmonic estimator?

**Hint:** \(Z=\sum_j2^{-M[j]}\).

### Exercise 9 — Linear Counting

m = 1024 and V = 1000. What is the small-range estimation formula?

**Hint:** \(m\ln(m/V)\).

### Exercise 10 — Empty Registers

When V = 0, can linear counting be used?

**Hint:** No; `log(m/0)` is undefined.

### Exercise 11 — Standard Error

If m quadruples, how does RSE change?

**Hint:** Roughly halves.

### Exercise 12 — Precision

To get m = 4096, what must precision p be?

**Hint:** 12.

### Exercise 13 — Merge

Two corresponding registers hold 3 and 7. What is the merged value?

**Hint:** 7.

### Exercise 14 — Merging Duplicates

An ID appears on both workers. Does merging count it twice?

**Hint:** No; register-wise max estimates the cardinality of the union.

### Exercise 15 — Idempotence

Does merging the same HLL twice raise registers after the first merge?

**Hint:** No; `max(M, M) = M`.

### Exercise 16 — Deletion

Why cannot you decrement a register when deleting an ID?

**Hint:** HLL stores neither the second-largest rank nor the list of elements that produced that register.

### Exercise 17 — Hash Configuration

Can two HLLs with identical precision but different hash functions merge directly?

**Hint:** No; registers do not represent the same mapping.

### Exercise 18 — Sliding Windows

To count distinct elements over the past 24 hours, what can you do?

**Hint:** Maintain time-bucketed HLLs and merge buckets inside the window.

### Exercise 19 — RSE

Does RSE guarantee every run errs by at most `1.04/sqrt(m)`?

**Hint:** No; it is an approximate relative standard error.

### Exercise 20 — Structure Selection

If you need to list all distinct user IDs, can HLL satisfy that?

**Hint:** No; an exact set or data store is required.

## 23. Checklist and Summary

Before deploying HyperLogLog, verify:

1. **Cardinality:** do you truly need only the distinct element count?
2. **Precision:** does `m = 2^p` fit your RAM budget and target RSE?
3. **Hash:** is the hash stable, wide enough, and well distributed?
4. **Encoding:** does the same ID produce identical bytes on every worker?
5. **Index:** are the first p bits consistently used as register index?
6. **Rank:** is a zero suffix handled as q + 1?
7. **Update:** do registers use maximum rather than addition?
8. **Estimator:** are small cardinalities and large hash ranges handled?
9. **Merge:** do precision, hash, and version match?
10. **Delete:** is a bucket/rebuild strategy in place rather than decrementing registers?
11. **Window:** do time buckets have clear boundaries and lifecycles?
12. **Error:** does the dashboard distinguish estimates from exact counts?
13. **Test:** has it been validated against exact sets across multiple cardinalities?
14. **Memory:** is actual runtime overhead accounted for?
15. **Serialization:** are version and configuration persisted with the sketch?

### Key Takeaways

- HyperLogLog estimates distinct element counts by observing hash ranks.
- The leading p bits select one of \(m=2^p\) registers; the remaining suffix determines rank.
- Each register maintains the maximum rank via `max`.
- The HLL estimator uses the sum \(Z=\sum 2^{-M[j]}\) and constant \(\alpha_m\).
- Linear counting improves small-cardinality accuracy when empty registers remain.
- Relative standard error is approximately \(1.04/\sqrt m\).
- Merging takes register-wise maximum and estimates union cardinality.
- HLL cannot enumerate, test membership, or delete individual IDs.
- Hashing, precision, and encoding must remain consistent across workers.
- HLL fits when large cardinalities must fit in small memory and statistical error is acceptable.

**Conclusion:** HyperLogLog turns rare hash bit patterns into a compact cardinality estimate. It splits hashes across multiple registers, retains the maximum rank per register, and combines them through a calibrated estimator. Increasing registers reduces standard error as \(1/\sqrt m\) while increasing memory linearly in m. Max-based merging makes HLL well suited to distributed streams, though the structure cannot enumerate or delete individual elements. Choose precision from your error budget, keep hash configurations consistent, and use exact data as an oracle during testing.
