# Choosing Bit Count, Hash Count, and Expected Capacity

A Bloom filter can quickly answer “might this element have already appeared?” without storing the elements themselves. The structure uses a bit array and a set of hash functions: when adding an element, we turn on a group of bits; when checking, we verify whether all corresponding bits are turned on. Bloom filters save memory, yet can report **false positives**: an element that was never added may still have all its checked bits already turned on by other elements.

When designing a Bloom filter, three parameters are tightly coupled:

- `n`: expected number of distinct elements to be added.
- `m`: number of bits in the filter.
- `k`: number of hashes (bit positions checked per element).

In addition, we choose a target false-positive rate `p`. From `n` and `p`, we can compute the required bit count to allocate and the near-optimal hash count. If expected capacity is misestimated, the actual false-positive rate can spike sharply when the filter is overloaded.

This lesson belongs to the **Probabilistic Structures** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds data structure fundamentals across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while studying invariants, operations, and time/space complexity to select appropriate structures. This lesson focuses on **choosing bit count, hash count, and expected capacity** when designing a Bloom filter, along with assumptions, formulas, and usage monitoring.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how a Bloom filter represents membership using a bit array.
2. Distinguish false positives from false negatives.
3. Define the roles of expected items `n`, bit count `m`, hash count `k`, and false-positive rate `p`.
4. Use the formula to estimate the false-positive rate.
5. Compute the near-optimal minimum bit count from `n` and `p`.
6. Choose a near-optimal integer hash count and recalculate the expected rate after rounding.
7. Compute expected item capacity from available memory and a target false-positive rate.
8. Estimate the impact of exceeding the designed capacity.
9. Use double hashing to generate multiple bit positions with fewer hash evaluations.
10. Select parameters based on workload, memory budget, and query volume.
11. Identify limitations when deleting elements or resizing capacity.
12. Compare standard Bloom filters with counting and scalable Bloom filters.

## 2. How Does a Bloom Filter Work?

A standard Bloom filter comprises:

- An array of `m` bits, all initially `0`.
- `k` hash functions or `k` hash positions per element.
- A rule mapping hash outputs to indices from `0` to `m-1`.

To add element `x`:

1. Compute `k` bit positions for `x`.
2. Turn all those bits to `1`.

To check `x`:

- If at least one corresponding bit is `0`, `x` was definitely not added.
- If all corresponding bits are `1`, `x` might have been added.

Because multiple elements can turn on overlapping bits, seeing all bits equal to `1` does not prove the element appeared. That is the source of false positives.

## 3. False Positives and False Negatives

For an append-only standard Bloom filter:

| Check Result | Interpretation |
|---|---|
| Returns “definitely absent” | No false negatives if insertion and lookup use identical hashing rules |
| Returns “possibly present” | Could be an added element or a false positive |

**False positive rate (FPR)** is the probability that an element never added passes the check. It is a conditional probability on queries for absent elements under the hash model and filter state.

For example, `p=0.01` means a query for an absent element has roughly a `1%` chance of returning “possibly present”. It does not mean 1% of all queries are wrong; the observed error rate across a full workload also depends on the fraction of queries that are genuinely absent.

A standard Bloom filter produces no false negatives provided:

- No bits are cleared to remove an element.
- Hash functions or parameters do not change between insertion and checking.
- Bit data is not corrupted.

## 4. Four Parameters to Distinguish

| Symbol | Meaning | Unit |
|---|---|---|
| `n` | Distinct elements added or expected to be added | Elements |
| `m` | Number of bits in the bit array | Bits |
| `k` | Number of hash positions per element | Functions/positions |
| `p` | Target or estimated false-positive rate | Probability, from 0 to 1 |

A parameter commonly used to compare memory efficiency is **bits per element**:

\[
b=\frac{m}{n}.
\]

Larger `b` allocates more bits per element and enables lower FPR, though memory increases. `k` controls how many bits are set/checked per element; increasing `k` is not always better because too many hashes saturate the bit array rapidly.

## 5. Assumptions of the Analytical Model

Bloom filter design formulas typically assume:

1. Each hash function distributes uniformly across `m` positions.
2. Hash outputs are sufficiently independent or near-independent.
3. Elements are hashed consistently during insertion and checking.
4. The filter is analyzed after adding roughly `n` distinct elements.
5. A standard Bloom filter only sets bits and never clears bits.

This is a probabilistic model, not a hard guarantee for every dataset and hash function. Low-quality hash functions, structured keys, or inconsistent encodings can cause actual FPR to diverge from predictions.

## 6. Probability That a Bit Remains 0

Each hash picks one of `m` bits. Assuming uniform and independent selection, the probability that a single hash does not pick a specific bit is:

\[
1-\frac{1}{m}.
\]

After `kn` hashes from adding `n` elements, the probability that the bit has never been selected is:

\[
\left(1-\frac{1}{m}\right)^{kn}.
\]

For sufficiently large `m`, use the approximation:

\[
\left(1-\frac{1}{m}\right)^{kn}
\approx e^{-kn/m}.
\]

Therefore, the expected fraction of set bits is approximately:

\[
\boxed{q=1-e^{-kn/m}.}
\]

`q` is also called the occupancy or fill ratio of set bits. As inserted items increase, `q` rises; the more bits are set, the easier it is for an absent query to hit all `1` bits by coincidence.

## 7. Formula for Estimating the False Positive Rate

An absent element is hashed to `k` positions. Under the simple model, the probability each position is already a `1` bit is roughly `q`. The probability all `k` positions equal `1` is:

\[
\boxed{p\approx\left(1-e^{-kn/m}\right)^k.}
\]

This is the foundational formula to evaluate a parameter pair `m,k` after adding `n` elements.

The formula can be read in two steps:

1. `e^{-kn/m}` estimates the fraction of bits still equal to 0.
2. `1-e^{-kn/m}` estimates the fraction of bits turned on; raising to the power `k` gives the probability all checked positions are turned on.

FPR does not decrease forever as `k` grows. With `m,n` fixed, initially increasing `k` helps each element mark enough positions; past an optimal point, it sets too many bits and lets absent queries pass more easily.

## 8. Choosing the Optimal Hash Count When m and n Are Known

With `m` and `n` fixed, we want to choose `k` to minimize:

\[
p(k)=\left(1-e^{-kn/m}\right)^k.
\]

Treating `k` as a positive real variable and optimizing the expression yields:

\[
\boxed{k_{\mathrm{opt}}=\frac{m}{n}\ln 2.}
\]

Because the hash count must be a positive integer, in implementation we choose a nearby integer, typically:

\[
k=\max\left(1,\operatorname{round}
\left(\frac{m}{n}\ln2\right)\right).
\]

After rounding, plug the integer `k` back into the FPR formula to estimate the actual rate. Do not assume FPR remains identical to the target after `k` is rounded.

## 9. Optimal State: Roughly Half the Bits Are Set

Substituting `k_{\mathrm{opt}}` into the occupancy expression:

\[
q=1-e^{-k_{\mathrm{opt}}n/m}
=1-e^{-\ln2}
=\frac12.
\]

Thus, at the continuous optimum, approximately half the bits are on and half remain off.

The FPR at this point is:

\[
p_{\mathrm{opt}}\approx\left(\frac12\right)^{k_{\mathrm{opt}}}.
\]

Substituting the formula for `k_{\mathrm{opt}}`, we also obtain:

\[
\boxed{
p_{\mathrm{opt}}\approx(0.6185)^{m/n}.
}
\]

If a target FPR is chosen and we are at the continuous optimum configuration, the corresponding hash count can be written:

\[
k_{\mathrm{opt}}\approx-\frac{\ln p}{\ln2}.
\]

This is an intuitive way to remember the relationship: pick the hash count so occupancy stays near 50%, rather than trying to flip as many bits as possible.

## 10. Computing Required Bit Count from n and p

Given expected distinct items `n` and target FPR `p`, the approximate optimal bit count is:

\[
\boxed{
m=-\frac{n\ln p}{(\ln2)^2}
}
\]

In practice, `m` must be an integer and is typically rounded up:

\[
m_{\mathrm{bits}}=
\left\lceil-\frac{n\ln p}{(\ln2)^2}\right\rceil.
\]

Then compute the hash count:

\[
\boxed{
k_{\mathrm{opt}}=\frac{m_{\mathrm{bits}}}{n}\ln2.
}
\]

These two formulas let us design directly from quality requirements:

- `n` tells how many distinct elements the filter must hold.
- `p` specifies the desired false-positive probability.
- `m` gives the bit budget.
- `k` gives how many positions to hash each time.

## 11. Bits per Element

Dividing the bit-count formula by `n`:

\[
\boxed{
b=\frac{m}{n}=-\frac{\ln p}{(\ln2)^2}.
}
\]

Thus, in the ideal model, bits per element depends on target FPR, not directly on total element count. Lowering FPR requires increasing the bit budget per element.

| Target FPR | Approx. Bits per Element | Approx. Optimal Hashes |
|---:|---:|---:|
| 10% (0.1) | 4.79 | 3.32 |
| 1% (0.01) | 9.59 | 6.64 |
| 0.1% (0.001) | 14.38 | 9.97 |
| 0.01% (0.0001) | 19.17 | 13.29 |

A 10× reduction in FPR does not just take a couple of extra bits; it takes roughly `\ln(10)/(\ln2)^2`, or about 4.79 additional bits per element.

## 12. Design Example: One Million Elements, 1% FPR

Suppose a system needs to check about `n=1{,}000{,}000` distinct elements with a target FPR `p=0.01`.

Compute bit count:

\[
m=-\frac{1{,}000{,}000\ln(0.01)}{(\ln2)^2}
\approx9{,}585{,}058\text{ bits}.
\]

Convert to bytes:

\[
\left\lceil\frac{9{,}585{,}058}{8}\right\rceil
=1{,}198{,}133\text{ bytes}.
\]

That is around 1.14 MiB (excluding metadata and runtime overhead).

Optimal hash count:

\[
k_{\mathrm{opt}}=
\frac{9{,}585{,}058}{1{,}000{,}000}\ln2
\approx6.64.
\]

Choose `k=7`. Because `k` was rounded, the estimated FPR should be recalculated via:

\[
p\approx\left(1-e^{-7\cdot1{,}000{,}000/9{,}585{,}058}\right)^7,
\]

which yields approximately 1%. This is the size of the bit array, not total process memory.

## 13. What If the Memory Budget Is Fixed?

Sometimes the system knows upfront that it can allocate `B` bytes. Then:

\[
m=8B
\]

bits, if all `B` bytes go to the bit array.

Given expected elements `n`:

1. Compute `k_{\mathrm{opt}}=(m/n)\ln2`.
2. Round to a positive integer.
3. Calculate expected FPR from the general formula.
4. If FPR is higher than required, lower item capacity or add memory.

To find the maximum `n` for fixed `m,k` such that FPR does not exceed `p` under the approximation model:

\[
\boxed{
n\le-\frac{m}{k}
\ln\left(1-p^{1/k}\right).
}
\]

This is the inverse of the FPR formula solved for `n`. It is useful when memory is a hard limit and you need to know the maximum items the filter can hold for a chosen hash count.

## 14. Expected Capacity Must Count Distinct Elements

`n` in the formula is the number of genuinely distinct elements added, not necessarily the number of `insert` calls.

For instance, if the same key is added 100 times, a standard Bloom filter simply re-sets bits that are already on. Duplicate insertions do not turn on as many distinct bits as adding 100 new keys.

When forecasting capacity, estimate:

- Distinct keys across the filter's entire lifetime.
- Peak concurrent keys if the filter is reset periodically.
- Likelihood of duplicate data, normalization, and canonicalization.
- Future data growth rate.

When uncertain, size for peak distinct count plus a safety margin. Using raw event counts or request counts can throw off capacity projections considerably.

## 15. What Happens When Inserting Beyond Expected Capacity?

Suppose a filter was designed for `n` elements but actually receives a larger `n'`. With `m,k` unchanged:

\[
p(n')\approx\left(1-e^{-kn'/m}\right)^k.
\]

As `n'` increases, occupancy rises and FPR increases rapidly. The filter does not automatically expand and does not warn that the target FPR has been exceeded.

For example, a filter designed for one million elements with roughly 9.59 million bits and 7 hashes: if items climb to 1.5 million on the same bit array, the estimated FPR rises to several percent—roughly 5.8% instead of 1%.

Therefore, expected capacity is an operational decision. Track added element counts or bit occupancy to detect overloading early.

## 16. Using Occupancy to Estimate Added Element Count

If you measure the fraction of set bits `q`, from:

\[
q\approx1-e^{-kn/m}
\]

we can derive:

\[
\boxed{
\hat n\approx-\frac{m}{k}\ln(1-q).
}
\]

This estimates distinct added elements from occupancy. As `q` nears 1, many distinct states produce an array that is nearly all 1 bits; the estimate becomes very sensitive to measurement noise and the filter nears saturation.

`\hat n` or `q` can serve as an operational signal:

- Alert when approaching designed capacity.
- Provision a new filter before FPR crosses a threshold.
- Trigger switching to a scalable Bloom filter.

This is a model-based estimate, not an exact counter. Standard Bloom filters do not retain enough information to recover the exact set of added elements.

## 17. Time Cost When Increasing Hash Count

Each add or check requires computing and accessing `k` bit positions:

- Add: `O(k)` bit operations.
- Check: at most `O(k)` bit operations; can short-circuit on a 0 bit.
- Memory: `O(m)` bits for the bit array.

Increasing `k` can lower FPR before the optimal point, yet also:

- Increases CPU per insert/query.
- Increases memory accesses.
- Saturates the bit array faster if pushed past `k_{\mathrm{opt}}`.

Therefore, do not pick an excessively large `k` just “to be safe”. Balance FPR, latency, and throughput for the workload.

## 18. Double Hashing: Generating k Positions from Two Hashes

Computing `k` separate independent hash functions can be CPU-intensive. A practical approach is **double hashing**:

\[
\boxed{
h_i(x)=(h_1(x)+i\cdot h_2(x))\bmod m,
\quad i=0,\ldots,k-1.
}
\]

Only two initial hash values are computed, then `k` positions are generated via addition and modulo.

For the position sequence to have a full period across an `m`-bit array, the step `h_2(x)` should be coprime with `m`:

\[
\gcd(h_2(x),m)=1.
\]

If `m` is prime, every non-zero step modulo `m` satisfies this. If `m` is a power of 2, picking an odd step satisfies this. For general `m`, adjust the step until the gcd equals 1.

Double hashing does not produce truly independent hash functions; it is a practical technique that performs well under appropriate assumptions. Use a sufficiently well-dispersed underlying hash and test against real key distributions.

## 19. Hash Consistency

Inserted and queried elements must generate the exact same sequence of positions. Be consistent on:

- How strings are encoded to bytes.
- Case folding, Unicode normalization, or key formatting.
- Data types and serialization.
- Hash seed and algorithm version.
- Filter `m` and `k` values.

Do not use Python's built-in `hash()` as a persistent format if the filter must be read across another process: string hashes can be randomized across runs. Use a stable hash function and persist version/seed metadata as required.

If untrusted user-controlled inputs are accepted, consider keyed hashing or defenses against adversarial inputs. A Bloom filter is a probabilistic membership structure, not a security mechanism or authentication signature.

## 20. Python Implementation Example

The class below takes expected distinct items and target FPR, automatically computing `m` and `k`. The example uses BLAKE2b to derive two base hashes, then double hashing for positions. The API accepts only `bytes` to make explicit that key normalization and encoding belong to the caller.

```python
import hashlib
from math import ceil, gcd, exp, log


class BloomFilter:
    def __init__(self, expected_items, target_fpr):
        if (not isinstance(expected_items, int)
                or isinstance(expected_items, bool)
                or expected_items <= 0):
            raise ValueError("expected_items must be positive")
        if not 0 < target_fpr < 1:
            raise ValueError("target_fpr must be between 0 and 1")

        self.capacity = expected_items
        self.target_fpr = target_fpr

        bits = -expected_items * log(target_fpr) / (log(2) ** 2)
        self.num_bits = max(1, ceil(bits))
        optimal_hashes = (self.num_bits / expected_items) * log(2)
        self.num_hashes = max(1, int(optimal_hashes + 0.5))

        self.bits = bytearray((self.num_bits + 7) // 8)

    def _hash_pair(self, item):
        if not isinstance(item, bytes):
            raise TypeError("BloomFilter keys must be bytes")

        digest = hashlib.blake2b(item, digest_size=16).digest()
        h1 = int.from_bytes(digest[:8], "big")
        h2 = int.from_bytes(digest[8:], "big")

        if self.num_bits == 1:
            return 0, 0

        step = h2 % self.num_bits
        if step == 0:
            step = 1
        while gcd(step, self.num_bits) != 1:
            step = (step + 1) % self.num_bits
            if step == 0:
                step = 1

        return h1 % self.num_bits, step

    def _positions(self, item):
        first, step = self._hash_pair(item)
        for i in range(self.num_hashes):
            yield (first + i * step) % self.num_bits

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

    @property
    def memory_bytes(self):
        return len(self.bits)

    def estimated_fpr(self, inserted_distinct_items):
        n = inserted_distinct_items
        return (1 - exp(-self.num_hashes * n / self.num_bits)) ** self.num_hashes
```

This is an illustrative implementation. It does not store the key list, does not support safe deletion, and does not auto-grow when capacity is exceeded. In production systems, manage version/seed/parameters when serializing the filter and test hash quality against real data.

## 21. Usage and Inspecting Parameters

```python
bf = BloomFilter(expected_items=1_000_000, target_fpr=0.01)

bf.add(b"user:1001")
bf.add(b"user:1002")

print(bf.might_contain(b"user:1001"))  # True
print(bf.might_contain(b"user:9999"))  # Could be True or False

print(bf.num_bits)
print(bf.num_hashes)
print(bf.memory_bytes)
print(bf.estimated_fpr(1_000_000))
```

If `might_contain` returns `False`, the element was definitely never added under standard Bloom filter assumptions. If it returns `True`, the application can check a more authoritative source before confirming existence.

## 22. Bloom Filters in a Lookup Pipeline

A common pattern is placing a Bloom filter ahead of an exact data store:

```text
               Query key x
                    |
                    v
              Bloom filter
               /       \
         bit is 0     all bits are 1
             |               |
             v               v
     Definitely absent;   Query exact
           skip           data store
                             |
                      +------+------+
                      |             |
                   Found        Not found
                      |             |
                 Return hit   False positive
```

A Bloom filter prevents many costly data-store reads when most queries are for non-existent keys. A false positive merely causes one extra lookup; it must never cause the application to wrongly claim a key definitely exists.

If an exact-store lookup is very expensive, lowering FPR can yield substantial I/O savings. If absent queries are rare, extra memory to reduce FPR may not be worthwhile.

## 23. Choosing p Based on Business Cost

Do not pick an FPR merely for a round number. Consider:

- Volume of absent queries per unit of time.
- Average cost of a single false positive (e.g., a disk read or service call).
- Memory available for the filter.
- Acceptable latency.
- CPU cost of `k` hash evaluations.

If there are `Q` absent queries and approximate FPR `p`, the expected number of false positives is:

\[
E[FP]\approx Qp.
\]

For instance, `Q=10^7` absent queries and `p=0.01` yield roughly `10^5` expected false positives. If each triggers an expensive read, the cost can be substantial.

This is an expectation, not a strict guarantee of exact false-positive counts. Queries and bit states may not be completely independent in real workloads.

## 24. Standard Bloom Filters Do Not Support Element Deletion

When adding elements, multiple keys can set the same bit. If you delete an element and turn off its bits, you may inadvertently turn off a bit another element still relies on. An added element could then return “definitely absent”, creating a false negative.

Therefore, standard Bloom filters only support insert and query; they cannot safely delete individual elements.

If deletion is required:

- **Counting Bloom filters** replace bits with small counters at each position; insert increments, delete decrements.
- Counters can overflow if too small.
- Counting filters use more memory than standard bit arrays.
- Deletion is only safe if multiplicity is managed accurately and counters never drop below 0.

Another option is periodically building a fresh filter from the current dataset instead of deleting directly.

## 25. Scalable Bloom Filters When Capacity Is Unknown

If item counts grow unpredictably, a fixed Bloom filter can exceed capacity. A **Scalable Bloom filter** uses multiple filter layers:

1. Start with a filter of initial capacity.
2. When the current filter nears full, allocate a new larger filter.
3. On query, check filters sequentially; return “definitely absent” only if all return negative.
4. Partition the FPR budget across layers so total FPR stays bounded.

If layer `i` has FPR `p_i`, total false-positive probability does not exceed the sum of layer probabilities by the union bound:

\[
P(FP_{\mathrm{total}})\le\sum_i p_i.
\]

Thus, choose a sequence `p_i` such that:

\[
\sum_i p_i\le p_{\mathrm{total,target}}.
\]

Scalable filters trade predicting a single capacity upfront for extra metadata and multiple layer checks. Query cost grows with the number of layers.

## 26. Mistakes When Choosing m, k, and n

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Using insert count instead of distinct keys | Wrong capacity forecast | Estimate unique items |
| Picking m without specifying target p | Unclear acceptable false-positive level | Pick FPR requirement from business cost |
| Maximizing k as much as possible | Bit array saturates fast and CPU rises | Use near-optimal k, then recalculate FPR |
| Forgetting to round k to an integer | Configuration cannot be implemented | Pick near-optimal positive integer k |
| Not recalculating FPR after rounding | Misjudging actual quality | Plug chosen m, k, n back into formula |
| Computing m in bits but allocating bytes as if m were bytes | Wrong allocation size | Convert bytes to 8B bits and round bytes |
| No headroom for growth | FPR spikes when exceeding capacity | Design for peak + margin or use scalable filter |
| Believing Bloom filters can delete by clearing bits | Creates false negatives | Use counting filter or rebuild |
| Using unstable hashes across processes | Add and query generate different positions | Use stable hashes and persist metadata |
| Neglecting data normalization | Same logical key produces different bytes | Canonicalize before hashing |
| Treating FPR as the error rate of all queries | Mispredicts extra lookup volume | Multiply p by absent query count |
| Treating FPR as a hard guarantee | Ignores random assumptions | Treat as an estimate and measure empirically |

## 27. Practice Exercises

**Exercise 1 — Parameters.** In a Bloom filter, what do `m` and `k` represent respectively?

**Hint:** `m` is bit count; `k` is hash positions per element.

**Exercise 2 — False Positive.** If an uninserted element has all its checked bits equal to 1, can the filter definitively conclude the element exists?

**Hint:** No; it only returns “possibly present”.

**Exercise 3 — Occupancy.** With `n` elements and `k` hashes, what is the approximate formula for the fraction of set bits?

**Hint:** `q=1-e^{-kn/m}`.

**Exercise 4 — FPR.** Write the approximate FPR formula in terms of `m,n,k`.

**Hint:** `p=(1-e^{-kn/m})^k`.

**Exercise 5 — Optimal Hash Count.** When `m` and `n` are known, what is the continuous optimal `k`?

**Hint:** `k=(m/n)\ln2`.

**Exercise 6 — Bit Count.** To design from `n` and target FPR `p`, which formula computes `m`?

**Hint:** `m=-n\ln p/(\ln2)^2`.

**Exercise 7 — Bits per Element.** A target FPR of 1% requires roughly how many bits per element?

**Hint:** About 9.59 bits/element.

**Exercise 8 — Exceeding Capacity.** Why does adding more elements than expected increase FPR?

**Hint:** Occupancy increases; the probability that all checked bits equal 1 rises.

**Exercise 9 — Double Hashing.** What formula generates the i-th position from two base hashes?

**Hint:** `h_i(x)=(h_1(x)+i h_2(x)) mod m`.

**Exercise 10 — Deletion.** Why cannot a key's bits simply be turned off upon deletion?

**Hint:** Other keys may share those bits.

**Exercise 11 — Workload.** Given Q absent queries and FPR p, what is the expected number of false positives?

**Hint:** `Qp`.

**Exercise 12 — Scalable.** If a filter grows into multiple layers, what constraint is needed on component FPRs?

**Hint:** Ensure the sum `\sum p_i` does not exceed the total FPR budget.

## 28. Bloom Filter Design Checklist

Before allocating a filter, determine:

1. **Unique capacity:** what is the expected peak number of distinct elements?
2. **FPR target:** what false-positive rate is acceptable for the business case?
3. **Memory budget:** how many bytes are actually available for the bit array?
4. **Bit count:** has `m` been calculated from `n,p` or byte budget?
5. **Hash count:** is `k` near `(m/n)\ln2` and a positive integer?
6. **Rounded FPR:** was FPR recalculated after rounding `m,k`?
7. **Hash quality:** is the hash well-distributed and consistent?
8. **Double hashing:** is the step size compatible with modulo `m`?
9. **Encoding:** are keys consistently canonicalized and serialized?
10. **Growth:** is there a safety margin if data exceeds expectations?
11. **Monitoring:** are occupancy or estimated item counts tracked?
12. **Deletion:** do individual items need deletion or is it insert/check only?
13. **Scalability:** is a scalable filter needed when capacity is unknown?
14. **Workload:** what are the absent query volume and false-positive cost?
15. **Validation:** has empirical FPR been measured on representative data?
16. **Persistence:** are metadata m, k, hash version, and seed stored with the filter?

## 29. Summary

**Designing a Bloom filter is a balancing problem between expected distinct elements, bit budget, hash count, and false-positive rate.** With `n` elements, `m` bits, and `k` hashes, FPR is approximately:

\[
\boxed{p\approx(1-e^{-kn/m})^k.}
\]

When `m,n` are known, the near-optimal hash count is `k=(m/n)\ln2`. Given `n` and target FPR `p`, the near-optimal bit count is:

\[
\boxed{m=-\frac{n\ln p}{(\ln2)^2}.}
\]

Round `m` up, pick a near-optimal integer `k`, and recalculate FPR using the actual configuration. Capacity `n` must reflect peak distinct keys; exceeding capacity increases bit occupancy and FPR. Double hashing derives multiple positions from two base hashes, while occupancy estimates usage for alerting.

Standard Bloom filters excel when memory-efficient membership checks tolerating false positives are needed, yet they do not support safe deletion. When deletion is needed, consider counting Bloom filters; when growth is unpredictable, consider scalable Bloom filters. **Choose parameters from actual workloads and budgets, then measure FPR to validate the model.**
