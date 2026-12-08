# Counting Bloom Filters and the Risks of Wrong Counter Updates

## 1. When a Bloom Filter Needs to Support Deletion

A Bloom filter is a probabilistic structure used to test whether an element might belong to a set or definitely does not belong to it. It saves memory compared to an exact set, at the cost of allowing **false positives**:

- Negative response: the element has definitely not been added.
- Positive response: the element might have been added.

A standard Bloom filter uses a bit array. When adding an element, we set certain bits to 1. When deleting an element, we cannot simply set the corresponding bits to 0, because those bits may be shared with other elements. Such a deletion could cause another element still in the set to report negative.

A **Counting Bloom filter** solves this by replacing each bit with a counter. When adding an element, we increment counters at the hash positions; when deleting a known valid insertion, we decrement those counters. Membership testing still only checks whether all corresponding counters are greater than 0.

However, the ability to delete carries an important risk: decrementing counters for an element that was never added can drive counters used by real elements down to 0. When that happens, the filter produces **false negatives**—a more severe error than false positives in many applications.

Within the **Probabilistic Structures** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this lesson develops the counter model, invariants to maintain, error analysis for mistaken deletions, counter overflow/underflow, concurrent updates, and mid-operation crashes. We also implement a reference Python version with an exact tracking ledger to illustrate safe deletion.

**After this lesson, you will be able to:**

1. Explain how a Counting Bloom filter adds, checks, and deletes elements.
2. State the invariant of each counter after a valid sequence of operations.
3. Prove why a positive membership result is insufficient to permit deletion.
4. Analyze the effects of duplicate items, hash collisions, and repeated hash positions.
5. Recognize underflow, overflow, saturation, and lost-update bugs.
6. Design safe updates under concurrency, retries, or crashes.
7. Choose counter policies and verification mechanisms suited to system requirements.

## 2. Reviewing Standard Bloom Filters

A Bloom filter comprises:

- An array of m bits, initially all 0.
- k hash functions or k hash positions derived from a hashing scheme.
- A set of added elements.

For an element x, we compute positions:

\[
h_1(x),h_2(x),\ldots,h_k(x)\pmod m.
\]

When adding x, set all bits at these positions to 1. When checking x:

- If at least one bit is 0, x was definitely not added.
- If all bits are 1, x might have been added.

Another element may have set those bits to 1, so a positive answer does not prove exact existence.

### 2.1. False-Positive Probability

With n distinct elements, m bits, and k independent hash functions, the approximate probability a bit remains 0 after insertions is:

\[
P(bit=0)\approx e^{-kn/m}.
\]

Thus, the approximate false-positive probability is:

\[
p\approx(1-e^{-kn/m})^k.
\]

The approximate optimal value of k is:

\[
k\approx\frac{m}{n}\ln 2.
\]

And the optimal bits per element for target probability p is:

\[
\frac{m}{n}\approx-\frac{\ln p}{(\ln 2)^2}.
\]

These formulas are approximations assuming uniform and independent hashing. In implementations, double hashing can generate k positions from two hash values; actual hash quality should then be measured and verified.

## 3. From Bits to Counters

A Counting Bloom filter replaces the bit array with m non-negative counters:

\[
C[0],C[1],\ldots,C[m-1].
\]

Initially:

\[
C[j]=0\qquad\forall j.
\]

For element x, the hash positions are:

\[
H(x)=(h_1(x),\ldots,h_k(x)).
\]

When adding one instance of x, increment counters at every position produced by the hash functions. When checking x, return possibly present if all corresponding counters are positive:

\[
maybeContains(x)=\bigwedge_{i=1}^{k}(C[h_i(x)]>0).
\]

When deleting a valid insertion of x, subtract the exact contributions that insertion created.

### 3.1. Why Use Counters?

In a standard Bloom filter, a bit only records that at least one element uses that position. We do not know how many elements share the bit.

In a Counting Bloom filter, a counter tracks how many active hash contributions currently point to that position. When deleting a verified element, we subtract one contribution. The position becomes 0 only when no contributions remain.

### 3.2. Counting Contributions, Not Distinct Elements

A counter does not store element identities. It only stores the total number of times active insertions have contributed to that position.

If two elements hash to the same position, both increment the counter. If an element is inserted twice, it also makes two contributions at each of its hash positions.

Therefore, counters cannot themselves answer “how many times was element x inserted?”. To delete the right number of times, the application needs the history or multiplicity of x from an exact source.

## 4. The Counter Invariant

This is the most critical concept for understanding update risks.

Treat each active insertion as an individual record. For position j, the ideal invariant is:

\[
C[j]=\sum_{x\in ActiveInsertions}
\sum_{i=1}^{k}\mathbf{1}[h_i(x)=j].
\]

Where:

- `ActiveInsertions` is the multiset of insertions not yet validly deleted.
- \(\mathbf{1}[condition]\) is 1 if the condition is true, 0 otherwise.
- If multiple hash functions of the same x collide on a position, each occurrence still counts as one contribution.

In other words, C[j] equals the exact number of active hash contributions at j.

### 4.1. Invariant on Insertion

Adding one instance of x must produce:

\[
C'[j]=C[j]+
\sum_{i=1}^{k}\mathbf{1}[h_i(x)=j].
\]

### 4.2. Invariant on Deletion

Only when an insertion of x is known to be active may we decrement:

\[
C'[j]=C[j]-
\sum_{i=1}^{k}\mathbf{1}[h_i(x)=j].
\]

After a valid operation, every counter must remain non-negative.

### 4.3. Membership Invariant

If x has at least one active insertion, every hash position of x must have a positive counter:

\[
x\in Active\Rightarrow maybeContains(x)=true.
\]

This ensures no false negatives if counters and updates are properly maintained.

The converse does not hold:

\[
maybeContains(x)=true\not\Rightarrow x\in Active.
\]

This is why a positive Bloom filter result must never be used as sole proof to permit deletion.

## 5. Core Operations

### 5.1. Adding an Element

For element x:

1. Normalize the representation of x.
2. Compute k hash positions.
3. Increment the counter at each position according to how many times that position appears.
4. Record the successful insertion in an authoritative data source if deletion must be supported.

### 5.2. Checking Membership

For element x:

1. Normalize x identically to insertion.
2. Recompute the exact k positions using the same hash algorithm, seed, and configuration.
3. If any counter is 0, return definitely absent.
4. If all are positive, return possibly present.

Never interpret a positive result as “definitely exists”.

### 5.3. Deleting an Element

Safe deletion requires two conditions:

- The system knows a corresponding insertion is currently active.
- Every counter to decrement still has enough contributions to subtract without violating the invariant.

Only then decrement the counters and update the exact tracking ledger or authoritative source.

Merely checking that all counters are positive is not enough. An unadded element can still have all positive counters due to hash collisions.

## 6. Core Risk: Deleting a False Positive

Consider a filter with three counters and two hash positions per element. Suppose:

- Real element a uses positions 0 and 1.
- Real element b uses positions 1 and 2.
- Counters after adding a and b are `[1, 2, 1]`.

An element x that was never added happens to collide and use positions 0 and 2. Because both counters are positive, membership testing returns possibly present.

If the system calls `remove(x)` solely because this check returned true:

```text
Before remove(x):
  C = [1, 2, 1]

x uses positions [0, 2]

After erroneous remove(x):
  C = [0, 2, 0]

Check a using [0, 1] -> false
Check b using [1, 2] -> false
```

Both a and b still exist, yet the filter returns negative for both of them. x's false positive has turned into false negatives for a and b.

### 6.1. Checking Positive Counters Does Not Protect

A common buggy implementation:

```python
def unsafe_remove(item):
    positions = hashes(item)
    if all(counters[p] > 0 for p in positions):
        for p in positions:
            counters[p] -= 1
```

That guard only prevents decrementing a counter that is already 0. It does not verify that `item` was ever added.

### 6.2. Cannot Deduce Identity from Aggregated Counters

Counters aggregate contributions from many elements. Nothing in an individual counter reveals whether a contribution came from a, b, or x.

Consequently, a pure Counting Bloom filter cannot self-verify an arbitrary deletion request. The application must rely on another source of truth, such as:

- An exact set of active elements.
- A table of IDs or keys with multiplicity.
- An authoritative database backing the filter.
- A reliable transaction log recording insertions and deletions.

## 7. Duplicate Elements and Multiplicity

Suppose x is added twice. Each addition increments x's counters once. After the first deletion, x still has one active insertion.

If the tracking ledger only stores a single bit “x is present”, it cannot distinguish:

- x added once.
- x added three times.
- A deletion already processed.
- A deletion needing retry.

### 7.1. Using Reference Counts

An exact ledger can store:

\[
activeCount[x]=\text{number of insertions of x not yet deleted}.
\]

Rules:

- `add(x)`: increment `activeCount[x]`.
- `remove(x)`: perform only if `activeCount[x] > 0`, then decrement by one.
- When `activeCount[x]` reaches 0, x has no active insertions left.

Each `remove` must subtract exactly one hash contribution, not wipe out all insertions of x.

### 7.2. What If the Filter Represents a Set Instead of a Multiset?

Some applications want set membership semantics, avoiding multiplicity growth when an element is added repeatedly. Then a wrapper should call `add` only when the element transitions from absent to present, and `remove` only when transitioning from present to absent.

This state transition requires an exact data store. The Bloom filter cannot decide this itself because a positive answer may be a false positive.

## 8. Hash Collisions and Repeated Positions

Different elements can share one or more hash positions. That is normal Bloom filter behavior.

Additionally, for a single element, two different hash functions can sometimes yield the same position after modulo m.

### 8.1. Repeated Positions Must Be Handled Consistently

Suppose `H(x)` is `[4, 4, 9]`. If insertion increments per hash function, counter 4 must be incremented twice and counter 9 once.

On deletion, counter 4 must be decremented twice and counter 9 once. If insertion deduplicates positions while deletion counts all three hashes, counters will drift.

There are two valid approaches:

1. Keep the list of positions including duplicates and increment/decrement per occurrence.
2. Aggregate into a map of `position → contribution count` and update by multiplicity.

Never use a `set` to deduplicate on one side without applying the exact same rule on the other side.

### 8.2. Double Hashing

A common way to reduce the cost of computing k hashes is:

\[
h_i(x)=(h_1(x)+i\cdot h_2(x))\bmod m.
\]

This is double hashing. Distribution quality depends on the base hashes and how m and `h2` are chosen. If m shares unfavorable common divisors with `h2`, the sequence can cycle early. Verify configuration and measure distinct position ratios.

## 9. Underflow: Over-Decrementing Counters

Underflow occurs when a decrement drives a counter below 0. With fixed-width unsigned counters, subtraction can wrap around to a very large number.

For example, with a 4-bit counter:

\[
0-1\pmod {16}=15.
\]

A counter that should be 0 becomes 15, causing the filter to return positive for many elements.

### 9.1. Causes

- Deleting an element never added.
- Deleting the same insertion twice.
- Retrying a non-idempotent delete request.
- Decrementing the wrong count when hash positions repeat.
- Two concurrent threads decrementing or losing synchronization.
- Restoring from an inconsistent snapshot between counters and ledger.

### 9.2. Underflow Guards

Implementations should check that enough contributions exist at each position before updating. If a counter is insufficient, reject the operation and alert.

Still, a guard only catches arithmetic errors. It does not prove the deleted element was actually added. For instance, deleting a false positive can decrement positive counters without underflowing, yet still cause false negatives for real elements.

## 10. Overflow and Saturation

Counting Bloom filters often use small counters to save memory, such as 4-bit or 8-bit counters. Counters have a maximum capacity.

With a b-bit unsigned counter:

\[
0\le C[j]\le 2^b-1.
\]

If too many contributions land on one position, the counter can exceed its bound.

### 10.1. Wrap-Around

If addition overflows and wraps modulo `2^b`, a large counter can become 0 or a small number. That can cause existing elements to be reported negative.

### 10.2. Saturating Counters

One option is clamping at the maximum value:

\[
C[j]\leftarrow\min(C[j]+1,C_{max}).
\]

However, saturation loses information about contributions beyond the cap. Later normal decrements can drive the counter to 0 while active contributions still exist.

Example: true value is 20, 4-bit counter saturates at 15. After 15 deletions, the counter hits 0 even though 5 contributions remain. This is a false negative.

### 10.3. Safer Policies

- Choose counter width large enough based on expected peak load.
- Use an overflow table to store excess counts beyond the cap.
- Use a sticky overflow flag: once a counter overflows, keep it permanently positive until rebuild. This preserves no-false-negatives on overflow at the cost of higher false positives.
- Monitor near-max counters and schedule a rebuild before overflow occurs.

Never assume plain saturation still permits accurate deletion.

## 11. Concurrent Updates

One insertion or deletion updates k counters. Even if individual increments/decrements are atomic, the entire group update may not be atomic.

### 11.1. Lost Updates

Two threads both read a counter as 5 and each wants to add 1. If both write 6, the final result is 6 instead of 7. This is a lost update.

Using atomic `fetch_add`/`fetch_sub` per counter prevents lost updates at a single cell, yet does not make all k positions update as a single transaction.

### 11.2. Readers Observing Partial Updates

Suppose an insertion must increment positions `[2, 5, 8]`. A concurrent query may execute after position 2 increments but before 5 and 8 update. It could see zero counters and return negative for an element being inserted.

If the application requires linearizable queries per operation, synchronization is needed so readers never observe half-finished states.

### 11.3. Options

- Lock the entire filter during updates and queries.
- Use striped locks over counter groups, combined with lock ordering to avoid deadlocks.
- Use transactions or versioned snapshots so readers only see complete states.
- Append updates to a delta log and apply in versioned batches.

Atomic counters help, but do not automatically create multi-counter transactions.

## 12. Mid-Operation Crashes and Retries

A process may crash after updating some counters but before updating all of them.

### 12.1. Partial Insertions

If only some positions were incremented, the new element can report negative because the remaining positions are still 0.

### 12.2. Partial Deletions

If only some positions were decremented, the filter enters a state inconsistent with active elements. Other elements sharing positions may report negative.

### 12.3. Non-Idempotent Retries

If an `add` updates counters successfully but its response is lost, a client retry can increment counters a second time. If a `remove` executes twice, it can over-decrement.

### 12.4. Protections

- Use unique operation IDs and track processing state.
- Write to a write-ahead log before mutating counters.
- Record all positions and multiplicities of an operation for rollback or replay.
- Commit counters and ledger in the same transaction if the storage engine supports it.
- On detecting inconsistency, rebuild from the authoritative source instead of guessing counter fixes.

## 13. Hash Seeds, Key Normalization, and Configuration Versioning

A Counting Bloom filter works properly only if the same element always maps to the same positions throughout the filter's lifetime.

Information that must stay consistent:

- Size m.
- Hash count k.
- Hash algorithm.
- Seed or secret key.
- Data normalization rules.
- Byte encoding.
- Duplicate-position handling rules.

Changing the seed or hash algorithm while retaining old counters causes queries to read different positions and risk false negatives.

### 13.1. Data Normalization

For example, strings `"Cafe"` and `"cafe"` may count as the same key or two different keys depending on the application. If `add` lowercases while `query` does not, the filter becomes inconsistent.

Use a single shared canonicalization function for `add`, `query`, and `remove`.

### 13.2. Changing Configuration

When changing m, k, or hash seed:

1. Create a new filter with the new configuration.
2. Scan the active authoritative data source.
3. Re-add each element with its required multiplicity.
4. Verify the result.
5. Switch readers to the new filter.
6. Retire the old filter once no readers use it.

You cannot simply change the hash configuration and continue reading old counters.

## 14. Reference Python Implementation

The example below uses Python's unbounded integer counters to focus on logic. It also keeps an exact `Counter` by key to verify deletions and multiplicity.

This ledger increases memory to O(n) in active distinct keys. In real systems, the verification source may already exist as a database or exact registry; do not treat this ledger as free memory.

The implementation assumes keys are UTF-8 strings normalized by the caller. Hashes are domain-separated per function index by feeding `i` into BLAKE2b. The position list may contain duplicates and preserves multiplicity.

```python
from collections import Counter
import hashlib


class CountingBloomFilter:
    def __init__(self, m, k):
        if m <= 0:
            raise ValueError("m must be positive")
        if k <= 0:
            raise ValueError("k must be positive")

        self.m = m
        self.k = k
        self.counters = [0] * m

        # Exact ledger to delete only genuinely active insertions.
        # This illustrates correctness, not zero-cost memory.
        self.active_counts = Counter()

    def _positions(self, item):
        if not isinstance(item, str):
            raise TypeError("item must be a normalized string")

        data = item.encode("utf-8")
        positions = []

        for i in range(self.k):
            payload = i.to_bytes(4, "big") + data
            digest = hashlib.blake2b(payload, digest_size=8).digest()
            positions.append(int.from_bytes(digest, "big") % self.m)

        return positions

    def add(self, item):
        positions = self._positions(item)

        # Keep duplicates: each hash occurrence is one contribution.
        for position in positions:
            self.counters[position] += 1

        self.active_counts[item] += 1

    def might_contain(self, item):
        positions = self._positions(item)
        return all(self.counters[position] > 0 for position in positions)

    def remove(self, item):
        # Positive membership is insufficient to prove item was added.
        if self.active_counts.get(item, 0) == 0:
            return False

        positions = self._positions(item)
        needed = Counter(positions)

        # Verify sufficient multiplicity at every position before mutating any cell.
        for position, amount in needed.items():
            if self.counters[position] < amount:
                raise RuntimeError("counter invariant is corrupted")

        for position, amount in needed.items():
            self.counters[position] -= amount

        self.active_counts[item] -= 1
        if self.active_counts[item] == 0:
            del self.active_counts[item]

        return True

    def exact_active_count(self, item):
        # Used only for examples and testing; not a Bloom query.
        return self.active_counts.get(item, 0)


cbf = CountingBloomFilter(m=100, k=4)
cbf.add("alpha")
cbf.add("beta")
cbf.add("alpha")

assert cbf.might_contain("alpha")
assert cbf.exact_active_count("alpha") == 2

assert cbf.remove("alpha")
assert cbf.exact_active_count("alpha") == 1
assert cbf.might_contain("alpha")

assert cbf.remove("alpha")
assert cbf.exact_active_count("alpha") == 0
assert not cbf.remove("alpha")

assert cbf.might_contain("beta")
```

### 14.1. Why Does `remove` Use `Counter(positions)`?

If two hash functions produce the same position, e.g., `[4,4,9]`, a single `add` increments counter 4 twice. When removing, we must decrement position 4 twice. `Counter(positions)` checks and subtracts by multiplicity.

### 14.2. Why Is `active_counts` Needed?

If `item` was never added yet happens to have all positive counters, `might_contain` still returns true. `active_counts` serves as the exact confirmation source in this example.

### 14.3. Implementation Limitations

- Does not support concurrent updates; requires external locking or synchronization.
- Python integers do not overflow, so they do not model fixed 4-bit/8-bit counters in memory-constrained systems.
- The `active_counts` ledger consumes memory proportional to distinct keys.
- Does not implement a write-ahead log or crash recovery.
- Does not support changing hash seed/config on existing data.

This is a reference implementation for studying invariants and deletion risks, not a complete production library.

## 15. Failure Example: Positive Membership Yet Unsafe Deletion

Let us simulate three counters directly:

```python
counters = [1, 2, 1]

positions_a = [0, 1]
positions_b = [1, 2]
positions_absent_x = [0, 2]

assert all(counters[p] > 0 for p in positions_absent_x)

# Bug: x was never added yet gets deleted purely because membership was positive.
for p in positions_absent_x:
    counters[p] -= 1

assert counters == [0, 2, 0]
assert not all(counters[p] > 0 for p in positions_a)
assert not all(counters[p] > 0 for p in positions_b)
```

Both genuine elements a and b are reported absent after the erroneous operation. This example demonstrates that underflow checks cannot substitute for identity verification.

## 16. Memory and Probability Analysis

A Counting Bloom filter uses m counters instead of m bits. If each counter uses b bits, main memory is:

\[
M=m\cdot b\text{ bits}.
\]

For the same false-positive target p and n active distinct keys, approximately:

\[
\frac{m}{n}\approx-\frac{\ln p}{(\ln 2)^2}
\]

and:

\[
k\approx\frac{m}{n}\ln 2.
\]

### 16.1. Example with 1% False Positives

With p = 0.01:

- `m/n` is approximately 9.59 counters per distinct key.
- `k` is approximately 6.64, typically chosen as 7.
- If each counter uses 4 bits, counter memory is roughly 38.4 bits per key.

For one million distinct keys, this estimate corresponds to about 4.8 decimal MB for the 4-bit counter array, excluding metadata, alignment, and overflow structures.

A standard Bloom filter with the same p needs about 9.6 bits per key, or roughly 1.2 MB for one million keys. A Counting Bloom filter spends extra memory to support deletion.

### 16.2. How Do Duplicate Elements Affect It?

For occupancy and false positives, the active distinct key count is what matters: inserting the same key repeatedly does not create new hash positions.

However, multiplicity still increases counter values. Therefore, duplicate elements can push some counters toward their cap faster even when the false-positive probability from distinct keys does not rise accordingly.

### 16.3. Choosing Counter Width

Width b must be chosen for the peak contribution load that could land on a single position, not merely the average key count. Hash skew, repeated keys, and colliding hash positions can all push specific counters higher than average expectations.

Measure counter histograms, near-max counter fractions, and overflow counts. If no-false-negatives must be guaranteed, never allow counters to silently wrap or saturate and then decrement as though values were exact.

### 16.4. Operation Complexity

Let k be the number of hash positions, m the number of counters, and n the active distinct keys:

| Operation | Time | Notes |
| --- | ---: | --- |
| `add(x)` | O(k) | Computes k positions and increments contributions |
| `might_contain(x)` | O(k) | Checks k counters |
| `remove(x)` | O(k) | Includes exact verification step |
| Counters | O(m) space | m counters, each b bits |
| Exact active-count registry | O(n) space | Stores keys and multiplicity |

If a position map aggregates repeated hash indices, building the map takes O(k) time and O(k) temporary space. With a hash-table registry, key lookup takes expected O(1) time, though key/ID/log storage costs still count. A Counting Bloom filter retains its memory advantage only when the authoritative verification source already exists for another reason or is managed separately under an acceptable trade-off.

The O(k) bounds above count counter accesses and assume constant hash evaluation cost. For long keys of L bytes where the implementation reads the whole key per digest, hashing costs O(kL); double hashing can reduce the constant factor while still reading the key at least once.

## 17. Counting Bloom Filters vs. Alternatives

| Structure | False Positives | Structural False Negatives | Deletion |
| --- | --- | --- | --- |
| Standard Bloom filter | Yes | No if append-only and hashing is consistent | Not directly supported |
| Counting Bloom filter | Yes | Possible on wrong delete/update | Yes, if insertions are verified and counters kept exact |
| Exact hash set | No | Not probabilistic | Yes |
| Cuckoo filter | Yes | Possible on wrong fingerprint delete/misconfiguration | Supports deletion by fingerprint |
| Exact database/index | Not from Bloom | Depends on storage correctness | Yes |

### 17.1. When Is a Counting Bloom Filter Suitable?

- Large datasets needing approximate membership.
- Requirement to delete elements.
- An exact data source exists to verify deletion operations.
- False positives are tolerable, while update-induced false negatives are unacceptable.
- Counter width, synchronization, and rebuilds can be managed.

### 17.2. When Should You Avoid It?

- No way to verify an insertion before deleting.
- Arbitrary deletion based solely on the filter's own membership check.
- Strict exactness required without an authoritative backing store.
- High concurrent update load without transactional mechanisms.
- Small counters at overflow risk without an overflow strategy.

If deletion is unnecessary, a standard Bloom filter is simpler and more memory-efficient. If deletion is needed and fingerprints with their trade-offs fit, consider a Cuckoo filter; it still requires a carefully designed deletion API.

## 18. Safe Update Workflow

A production API should clearly distinguish:

- `add(item)`: records a new insertion.
- `might_contain(item)`: approximate query.
- `remove(item)`: deletes a verified insertion.

Never let `remove` call `might_contain` and treat `true` as sufficient authorization to delete.

### 18.1. Deletion Workflow

1. Verify `item` is active via the exact data source.
2. Determine the multiplicity or ID of the insertion to delete.
3. Compute exact hash positions and occurrence counts per position.
4. Verify counters are large enough for all contributions to subtract.
5. Apply the update transactionally or via a recoverable mechanism.
6. Mark the deletion committed so retries do not run a second time.
7. Emit metrics and detect anomalous states.

### 18.2. When No Exact Membership Store Exists

If the system lacks an exact verification source, there are three paths:

- Do not support `remove`; use a standard Bloom filter or rebuild from snapshots.
- Add an exact registry for elements eligible for deletion.
- Switch to another filter structure with appropriate semantics while still evaluating collision risks on deletion.

No internal check on aggregated counters can prove a key was added.

## 19. Monitoring and Invariant Verification

Useful metrics:

| Metric | Purpose |
| --- | --- |
| Counter zero ratio | Fraction of positions with zero contributions |
| Counter histogram | Distribution of counter values |
| Near-overflow count | Number of counters approaching cap |
| Overflow events | Number of cap hits or overflow table uses |
| Underflow attempts | Operations rejected due to insufficient contributions |
| False-positive estimate | Estimated false-positive rate |
| Active key count | Active distinct keys from the exact source |
| Add/remove operations | Reconcile total operations and logs |
| Rebuild count | Frequency of filter reconstruction |

### 19.1. Cross-Checking

In test environments, maintain an exact set S. After every sequence of operations:

- For all x in S, the filter must return `might_contain(x) = true`.
- For x not in S, the filter may return `true` or `false`.
- After a valid removal, if x has zero remaining multiplicity, the filter is not required to return `true`; false positives may still occur via other elements.
- Every counter must be non-negative and match recomputed hash contributions from S and multiplicities.

Validating counters by recomputing from the exact set is a strong way to catch lost updates, duplicate removals, or wrong multiplicities.

### 19.2. Property-Based Testing

Generate random `add`/`remove`/`query` sequences, maintain an exact `Counter` as an oracle, and check after every operation:

1. Counters are non-negative.
2. Counters match recomputation from active insertions.
3. No false negatives for active keys.
4. Removing inactive keys leaves the filter unchanged.
5. Repeated `add`/`remove` calls follow defined multiplicity rules.

For fixed-width filters, add boundary tests at 0, `max-1`, `max`, and overflow.

## 20. Common Mistakes

### Mistake 1 — Deleting Just Because `might_contain` Returned `true`

A positive can be a false positive. An exact verification source is required before decrementing counters.

### Mistake 2 — Thinking Each Counter Belongs to One Element

A counter can aggregate contributions from many elements. The filter does not retain element identities.

### Mistake 3 — Ignoring Duplicate Inserts

Inserting a key multiple times creates multiplicity. One `remove` should undo only one `add`.

### Mistake 4 — Using a `set` for Hash Positions

If `add` counts repeated positions while `remove` deduplicates them, or vice versa, counters drift. Keep identical semantics on both sides.

### Mistake 5 — Guarding Only `counter > 0`

That condition neither guarantees sufficient multiplicity for repeated positions nor proves the item was inserted.

### Mistake 6 — Allowing Unsigned Underflow

Wrap-around can turn 0 into a large value and corrupt membership. Use checked decrements.

### Mistake 7 — Saturating and Then Decrementing Normally

Saturation discards overflow counts. An overflow table, sticky policy, or rebuild is required.

### Mistake 8 — Thinking Atomic Counters Make an Atomic Filter

Updating k counters is a group of mutations. Readers can observe partial states without synchronization.

### Mistake 9 — Retrying `add`/`remove` Without Operation IDs

Retries can increment or decrement multiple times. Use idempotency keys or transaction logs.

### Mistake 10 — Changing Hash Seeds While Keeping Old Counters

New positions do not match old counters. Rebuild from the exact source.

### Mistake 11 — Testing Only Membership Without Verifying Counters

False positives are valid behavior. Verify counter invariants against an exact oracle in tests.

### Mistake 12 — Confusing False Positives with False Negatives

False positives cause extra verification work; false negatives can make the system skip genuinely existing elements. Wrong deletions can turn a false-positive-only filter into one producing false negatives.

## 21. Self-Check Exercises

**Exercise 1 — Structure.** What data type does a Counting Bloom filter substitute for bits, and why?

**Exercise 2 — Membership.** If all counters at the hash positions are positive, what can we conclude?

**Exercise 3 — Invariant.** Write the meaning of `C[j]` after a valid sequence of `add`/`remove` operations.

**Exercise 4 — Deleting a False Positive.** Why can checking all `counters > 0` before `remove` still produce false negatives for other elements?

**Exercise 5 — Duplicate Elements.** If x is added twice and removed once, what is x's proper multiplicity state?

**Exercise 6 — Repeated Positions.** If `H(x) = [4,4,9]`, how must a single `add` update counters?

**Exercise 7 — Underflow.** What value can an unsigned 4-bit counter decremented from 0 wrap around to modulo 16?

**Exercise 8 — Saturation.** Why cannot a counter saturated at 15 be decremented accurately after its true value exceeded 15?

**Exercise 9 — Concurrency.** Does atomic `fetch_add` on individual counters guarantee readers never see a half-finished `add`?

**Exercise 10 — Retries.** Why is an operation ID useful when a client does not know whether an `add` request committed?

**Exercise 11 — Hash Version.** What happens if the hash seed changes while keeping the existing counter array?

**Exercise 12 — Design.** If an application needs deletion without an exact set or insertion log, how should the API or structure choice change?

### Selected Answer Hints

- **Exercise 1:** Uses m counters to record hash contribution counts, allowing contributions to be decremented when deleting a valid insertion.
- **Exercise 2:** Only conclude the element is possibly present; it could still be a false positive.
- **Exercise 3:** `C[j]` equals the total number of times active insertions have a hash function mapping to j.
- **Exercise 4:** An unadded key can collide with positive counters; decrementing them can drive a shared counter to 0.
- **Exercise 5:** One active insertion remains.
- **Exercise 6:** Increment counter 4 twice and counter 9 once; `remove` must decrement identically.
- **Exercise 7:** 15, since `0 - 1 mod 16 = 15`.
- **Exercise 8:** The counter lost information about contributions above 15; decrementing from the saturated value can hit 0 prematurely.
- **Exercise 9:** No. Readers can still observe some counters incremented while others have not yet updated.
- **Exercise 10:** So retrying the same operation does not cause an unintended second increment.
- **Exercise 11:** Queries compute different positions than `add` did and can return false negatives.
- **Exercise 12:** Do not allow `remove` based purely on membership; use an exact verification source, a multiplicity registry, or choose a non-deleting filter.

## 22. Summary

A Counting Bloom filter replaces bit arrays with counters to support deleting verified insertions. Every counter must equal the sum of active hash contributions at that position. Seeing all positive counters only means an element is possibly present; a false positive is not proof for deletion. Wrong removals can decrement shared counters and cause false negatives for real elements. You must manage multiplicity, repeated hash positions, underflow, overflow, saturation, concurrency, crashes, and retries. Safe deletion requires an exact data source or insertion log; multi-counter updates need transactions or proper recovery mechanisms. Treat the counter invariant as the core correctness condition and verify it with an exact oracle in tests.
