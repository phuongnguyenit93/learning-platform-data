# Distinguishing Probabilistic Filters from Exact Key-Storing Sets

A **probabilistic membership filter** and an **exact key-storing set** (*exact set*) both answer the question “is this key in the dataset?”, yet they provide two different kinds of guarantees. A probabilistic filter saves memory by not storing individual keys; a positive result only means the key *might* exist. An exact set stores keys or sufficient information to confirm keys via equality comparison, thereby answering membership exactly. In large systems, both structures are often combined: the filter quickly eliminates definitely absent cases, while the exact store confirms every possibly present case.

This lesson belongs to the **Probabilistic Structures** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will distinguish the contracts of both structures, explain false positives and false negatives, compare Bloom Filters, Cuckoo Filters, and XOR Filters against hash sets, implement Python examples, and analyze placing a filter in front of a database without corrupting results. The core takeaway is remembering that **a probabilistic filter is an acceleration layer; an exact set is the source of truth for membership** when the application requires absolute accuracy.

## 1. Same Question, Two Kinds of Answers

Suppose a service receives a user key, product code, or URL and needs to know whether that key already exists.

An exact set can answer:

- Yes: the key truly belongs to the set.
- No: the key truly does not belong to the set.

A probabilistic filter typically answers:

- **Definitely not present:** definitely absent, under the structure's assumptions.
- **Possibly present:** might exist; requires further verification if exactness is needed.

The key difference lies in the positive answer. An exact set confirms the key exists. A filter only says the key's footprint matches the filter's current state; another key could produce the same footprint.

## 2. Example: Checking Crawled URLs

A crawler has processed tens of millions of URLs and wants to avoid re-downloading already-seen URLs.

- A hash set stores every processed URL. Checks are exact, yet require storing many strings or normalized keys.
- A Bloom filter stores a much smaller bit array. If it returns “definitely not seen”, the crawler can skip querying the data store. If it returns “possibly seen”, the crawler checks the exact store before deciding to skip the URL.

If the crawler relies solely on the Bloom filter and skips every URL returning positive, false positives can cause new URLs to be skipped. If a new URL holds important content, that is a business bug.

## 3. Probabilistic Filters Are Approximate Membership Structures

A probabilistic filter generally does not store original keys. It maps keys into a smaller amount of state using hash functions, fingerprints, or marker bits.

Common examples:

- **Bloom Filter:** sets multiple bits per key.
- **Counting Bloom Filter:** uses counters instead of bits to support deleting known elements.
- **Cuckoo Filter:** stores fingerprints in buckets and supports deleting inserted fingerprints.
- **XOR Filter:** stores fingerprints arranged via XOR relations, typically built for a static set.

These structures trade absolute accuracy for lower memory or faster checks. They are suited for candidate screening, not automatically replacing an exact key store.

## 4. Exact Sets Store Keys and Confirm via Equality

A hash set stores keys or references to keys. When checking, the structure hashes to locate a candidate bucket/slot, then performs an equality check to confirm the key.

Example:

~~~python
known_users = {
    b"alice",
    b"bob",
    b"carol",
}

assert b"alice" in known_users
assert b"dave" not in known_users

known_users.add(b"dave")
assert b"dave" in known_users

known_users.discard(b"bob")
assert b"bob" not in known_users
~~~

A hash set can encounter a **hash collision**: two distinct keys produce the same hash value. This does not automatically cause a false positive, because the structure still compares keys directly to distinguish them. Collisions can degrade performance, yet equality checking keeps membership results exact.

## 5. False Positives and False Negatives

For a probabilistic membership filter:

| Actual Truth | Filter Returns | Name | Meaning |
| --- | --- | --- | --- |
| In set | Possibly present | True positive | Consistent |
| Not in set | Definitely absent | True negative | Consistent |
| Not in set | Possibly present | False positive | New key is treated as a possible candidate |
| In set | Definitely absent | False negative | Added key is missed |

An append-only standard Bloom Filter has **one-sided error**: false positives can occur, while false negatives never occur provided every insertion and query uses identical hash rules, no bits are wrongly cleared, and the filter misses no updates.

An exact set has neither of these probabilistic error types when keys are normalized consistently and hash/equality are implemented correctly. It can still suffer software bugs, sync lag, or corrupted data; those are not false positives from probabilistic design.

## 6. Hash Collisions Differ from Fingerprint Collisions

Two concepts often confused:

- In a hash set, a hash collision merely puts multiple keys in the same candidate region. Equality checks the original keys to confirm, so distinct keys stay distinguishable.
- In Bloom/Cuckoo/XOR filters, the structure retains no original keys to confirm. If an absent key produces the same bits/fingerprint as an added key, the filter may answer “possibly present”. That is a false positive.

Therefore, you cannot conclude “a hash set is also probabilistic because hashes collide”. A hash set uses hashing to search quickly, yet uses equality to decide membership.

## 7. Bloom Filter: Bits Instead of a Key List

A Bloom Filter has m bits and k hash positions per key. When adding key x, the filter sets the bits:

\[
bit[h_i(x)]\leftarrow 1,\quad i=1,\ldots,k.
\]

When checking:

- Any bit equal to 0: the key was definitely never added.
- All bits equal to 1: the key might have been added.

~~~text
Bit array:
index:  0 1 2 3 4 5 6 7 8 9
bits:   0 1 1 0 1 0 0 1 1 0

Key A uses [1, 4, 7]
Key B uses [2, 4, 8]

A and B both set bit 4.
Another key C could coincidentally check bits that are already on.
~~~

The filter cannot recover key A or list added keys. It keeps only a membership trace.

## 8. False-Positive Probability and Sizing

Let:

- m: number of bits.
- n: number of key insertions (typically expected item count for design).
- k: number of hash positions per key.

Approximate false-positive probability:

\[
p\approx\left(1-e^{-kn/m}\right)^k.
\]

With m and n fixed, optimal hash count is roughly:

\[
k^*=\frac{m}{n}\ln 2.
\]

Given target false-positive rate p and expected keys n, required bit count is roughly:

\[
m=-\frac{n\ln p}{(\ln 2)^2}.
\]

For example, 100,000 keys with a 1% false-positive target requires roughly 958,506 bits and 7 hash positions per key. This is an estimate assuming uniform, independent hashes; systems must measure observed rates and monitor when keys exceed capacity.

## 9. Cuckoo Filters and XOR Filters

**Cuckoo Filter** stores a short fingerprint of each key in one of two candidate buckets. It supports checking and deleting inserted fingerprints. Because only fingerprints are stored, two keys can collide on fingerprints and produce false positives. Deleting a key that does not truly exist may delete another key's colliding fingerprint; verify membership or follow API contracts.

**XOR Filter** stores fingerprints arranged so XORing fingerprints in a structure permits fast membership checks. It usually fits static or rarely changing datasets: build the filter from a key set, then query it. When the set changes, a rebuild or an updatable variant is usually needed.

| Filter | Stored Trace | False Positives | Deletion / Updates |
| --- | --- | --- | --- |
| Bloom | Bit array | Yes | Standard version cannot safely delete |
| Counting Bloom | Counter array | Yes | Can delete if added element is verified |
| Cuckoo | Fingerprints in buckets | Yes | Supports deleting inserted fingerprints; insert can fail when full |
| XOR | Fingerprints in XOR structure | Yes | Typically built for static sets; updates usually need rebuild |

None of the filters above stores full original keys to confirm membership like an exact set.

## 10. Comparison with Exact Key-Storing Sets

| Criterion | Probabilistic Filter | Exact Set |
| --- | --- | --- |
| Stores original keys | No | Yes, or holds references to keys |
| Membership | Approximate | Exact |
| False positives | Possible | Never from hash collisions if equality is correct |
| False negatives | Depends on filter type and updates; none for append-only Bloom | Never from probabilistic design |
| Enumerate keys | No | Yes |
| Fetch data by key | Impossible from filter alone | Possible if storing key-value/index |
| Delete a key | Variant-dependent; unsupported in standard Bloom | Yes |
| Memory | Usually much lower | Usually scales with key count |
| Configuration | Must pick capacity/FPR | No FPR to choose |
| Result | May require extra verification | Acts as verification source |

Hash sets typically have expected O(1) add, lookup, and delete; worst-case collisions can slow them down. Bloom filters take O(k) for add/check and use m bits. Memory comparisons must include actual language and key-type overhead.

## 11. When to Use a Filter vs. When to Use an Exact Set

Choose a probabilistic filter when:

- The set is very large and memory is a critical constraint.
- You only need fast elimination of definitely absent cases.
- False positives are tolerable.
- An exact data store exists to verify positive results, or business logic tolerates approximate decisions.
- The dataset changes infrequently or the filter variant supports the required updates.

Choose an exact set when:

- Exact membership is required.
- You need to add, delete, enumerate, or retrieve keys.
- False positives could lose data, drop transactions, or reject valid users.
- Key count is small enough to store accurately.

In many systems, the best choice is using both together rather than forcing one structure to do everything.

## 12. Safe Combined Pattern: Filter First, Exact Store Second

A common architecture:

```text
                  Check key
                      |
                      v
                Bloom Filter
                 /       \
       Definitely absent  Possibly present
              |                  |
              v                  v
         Return no        Query exact store
                                  |
                            +-----+-----+
                            |           |
                           Yes         No
                            |           |
                            v           v
                        Return yes  Return no
```

Rules:

1. If the filter returns definitely absent, you may skip the exact store **only if the filter is guaranteed to have received every key present in the exact store**.
2. If the filter returns possibly present, query the exact store to confirm.
3. Never treat a filter's positive result as proof the key exists.

When synchronization assumptions hold, the final answer remains exact; the Bloom Filter merely reduces exact-store reads.

## 13. Synchronization Condition: Filter Must Be a Superset of the Exact Store

Let E be the set of keys in the exact store and F be the set of keys added to the Bloom Filter. To use negative answers as a reason to skip the exact store, we need:

\[
E\subseteq F.
\]

That is, every key currently in the exact store has already been added to the filter. The filter may contain extra keys later deleted from the exact store; those merely cause false positives, which the exact store answers with no.

The gravest danger is a key committed to the exact store that has not yet been added to the filter. The filter may return “definitely absent”, causing the system to skip the exact store and answer wrongly.

Ways to preserve this condition:

- Add keys to the filter before publishing/committing them in the exact store; if the latter fails, extra bits in the filter only create false positives.
- Use transactions/outbox patterns to update the filter durably and handle retries.
- Track watermarks/versions; if the filter lags behind the data source, bypass the filter and query the exact store directly.
- On startup or recovery, rebuild the filter from an exact snapshot before allowing negative answers to skip lookups.

## 14. Simple Bloom Filter Implementation in Python

The example accepts `bytes` keys. Each position uses BLAKE2b prefixed by the hash index. This class provides only `add` and `might_contain`, with no `remove`.

~~~python
import hashlib
import math


class BloomFilter:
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
        self.bits = bytearray((self.m + 7) // 8)

    def _positions(self, key):
        if not isinstance(key, bytes):
            raise TypeError("key must be bytes")

        for i in range(self.k):
            digest = hashlib.blake2b(
                i.to_bytes(4, "big") + key,
                digest_size=8,
            ).digest()
            yield int.from_bytes(digest, "big") % self.m

    def add(self, key):
        for position in self._positions(key):
            byte_index, bit_index = divmod(position, 8)
            self.bits[byte_index] |= 1 << bit_index

    def might_contain(self, key):
        for position in self._positions(key):
            byte_index, bit_index = divmod(position, 8)
            if not (self.bits[byte_index] & (1 << bit_index)):
                return False
        return True


bloom = BloomFilter(100_000, 0.01)
bloom.add(b"user:100")
bloom.add(b"user:200")

assert bloom.might_contain(b"user:100")
assert bloom.might_contain(b"user:200")

# Result may be True or False; True does not confirm key exists.
candidate = bloom.might_contain(b"user:300")
~~~

In this example, BLAKE2b is invoked k times for readability. An optimized implementation can use double hashing to generate multiple positions from two base hashes. Either way, `add` and `query` must share the exact same rule.

## 15. Exact Set and Verification Pipeline

An exact set retains true keys and verifies via equality:

~~~python
class ExactKeySet:
    def __init__(self):
        self._keys = set()

    def add(self, key):
        self._keys.add(key)

    def contains(self, key):
        return key in self._keys

    def remove(self, key):
        self._keys.remove(key)


exact = ExactKeySet()
exact.add(b"user:100")
exact.add(b"user:200")

assert exact.contains(b"user:100")
assert not exact.contains(b"user:300")
exact.remove(b"user:200")
assert not exact.contains(b"user:200")
~~~

Combining the filter with an exact set:

~~~python
def contains_exact(key, bloom, exact_store):
    # Trust negatives only when Bloom is a superset of exact_store.
    if not bloom.might_contain(key):
        return False

    # Positives are merely candidates; exact store decides the result.
    return exact_store.contains(key)


exact = ExactKeySet()
bloom = BloomFilter(1000, 0.01)

def add_key(key):
    # Add trace to filter first. If exact add fails,
    # extra bits in the filter only increase false positives.
    bloom.add(key)
    exact.add(key)


add_key(b"account:42")
assert contains_exact(b"account:42", bloom, exact)
assert not contains_exact(b"account:99", bloom, exact)
~~~

This is a simple single-process model. Distributed systems must ensure write ordering, durability, retries, and filter recovery; whenever it is uncertain that the filter has caught up to the exact store, query the exact store directly.

## 16. Key Normalization Must Match Across Both Structures

Suppose an application treats emails case-insensitively. Then `Alice@example.com` and `alice@example.com` represent the same key. Both the filter and the exact set must apply the same canonicalization rule before hashing or comparing.

Example:

~~~python
def canonical_email(value):
    return value.strip().casefold().encode("utf-8")


key = canonical_email(" Alice@Example.com ")
bloom.add(key)
exact.add(key)
~~~

Do not apply `casefold` or `strip` if business logic treats those strings as distinct. For Unicode data, also specify Unicode normalization (e.g., NFC) if differing code point sequences must represent the same key.

If Bloom receives raw bytes while the exact set receives normalized strings, an existing key can hash differently and the filter can return negative. That is an integration bug, not an inherent false-negative probability of Bloom Filters.

## 17. Exact Hash Sets Still Have Performance Limits

An exact set is accurate in results, yet not every operation is guaranteed O(1):

- Hash sets typically offer expected O(1) for add, lookup, and delete.
- Heavy hash collisions can slow operations down.
- Memory storing keys and metadata can be many times larger than Bloom bit data.
- If sorted order, range queries, or prefix lookups are needed, ordered sets, B-trees, or tries may be needed instead of hash sets.

Exactness is a semantic property; Big-O is a performance property. Never equate “exact” with “always fast” or “probabilistic” with “always slow”.

## 18. Workload Decision Table

| Workload | Suitable Choice |
| --- | --- |
| Small set, exact membership and frequent deletion | Exact hash set |
| Very large set, mostly append, fast negative filtering | Bloom Filter |
| Large set, deleting known elements, fingerprints acceptable | Cuckoo Filter or Counting Bloom Filter |
| Static set, heavy membership queries, compact fingerprints | XOR Filter |
| Need to enumerate keys or fetch values by key | Exact set/map or database |
| False positives tolerable, false negatives unacceptable | Append-only Bloom Filter, fully synchronized |
| Positives must be confirmed before critical actions | Filter + exact store |

Example: a filter ahead of an SSTable avoids reading files when a key is definitely absent; when the filter returns positive, the system reads the real index/block to confirm. In payment or access-control systems, never use a probabilistic positive result as sole proof to grant access or record a transaction.

## 19. Common Mistakes and Testing

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Treating “possibly present” as “definitely present” | False positives become business bugs | Verify with an exact store |
| Thinking hash collisions in a hash set cause false positives | Misunderstanding hash set semantics | Remember equality distinguishes keys |
| Trusting negatives when filter misses updates | Skips keys present in exact store | Maintain `E ⊆ F` or bypass filter |
| Using different normalization rules | Same key hashes differently across filter and set | Share one canonicalization function |
| Clearing bits on standard Bloom to delete | Creates false negatives for other keys | Rebuild or pick a deletion-capable filter |
| Exceeding designed capacity | False-positive rate rises | Monitor load and expand/rebuild |
| Using a filter to enumerate keys | Cannot recover original keys | Use exact store |
| Assuming exact sets are O(1) worst-case | Wrong performance estimates | Distinguish expected vs. worst-case |
| Treating Counting/Cuckoo Filters as exact | Counter/fingerprint collisions can still err | Verify deletions and positive results |
| Ignoring synchronization lag | Filter can return negative for recent keys | Use watermarks, outbox, or fallback |

Key tests to run:

- Every key in the exact store must test positive in the filter.
- Absent keys may produce false positives; the pipeline must still return exact results after verification.
- Deleting a key from the exact store while leaving its trace in Bloom may only add false positives, never break other keys.
- Simulate filter update lag/failure and verify the read path falls back to exact lookup.
- Verify the same key across all canonicalization paths.

## 20. Selection Process and Self-Check Questions

Before picking a membership structure:

1. **Define result contract:** is absolute accuracy required, or are false positives acceptable?
2. **Define allowable errors:** can false positives be resolved by an extra lookup; are false negatives permitted?
3. **Define operations:** add/query only, or also delete, enumerate, and retrieve values?
4. **Estimate scale:** key count, key size, memory, and false-positive target.
5. **Select filter:** Bloom for add/query; Cuckoo or Counting Bloom if deletion is needed; XOR for suitable static sets.
6. **Select exact store:** hash set, ordered set, trie, or database based on access patterns.
7. **Design read path:** negative filter skips exact lookup only when the filter is a superset of exact data; positive filter verifies when exactness is required.
8. **Design write path:** ensure filter updates never lag behind the exact store; use transactions/outbox, watermarks, or fallback.
9. **Normalize keys:** apply identical encoding and canonicalization on every insert/lookup path.
10. **Measure in practice:** track false-positive rate, avoided exact lookups, memory, and latency.

### Self-Check Questions

1. What two types of results does a probabilistic filter return?
2. Why does a positive Bloom Filter result not prove a key exists?
3. How does an exact hash set use equality to handle hash collisions?
4. How do false positives differ from false negatives?
5. Why does an append-only Bloom Filter have no false negatives when updated properly?
6. Where does a Cuckoo Filter store fingerprints and how does it support deletion?
7. What kind of dataset does an XOR Filter typically suit?
8. Why cannot probabilistic filters enumerate original keys?
9. When is a hash set a simpler and better choice than a Bloom Filter?
10. What does the condition `E ⊆ F` mean in a filter + exact store pipeline?
11. Why is a filter missing updates more dangerous than a filter with stale extra traces?
12. How do false positives only increase exact-store reads without corrupting final output?
13. Why must both structures share identical canonicalization rules?
14. When should you bypass the filter and query the exact store directly?
15. If you need both memory savings and exact membership answers, which structures can be combined?

**Summary:** probabilistic filters store compact footprints of keys and can return false positives; exact sets store keys and confirm via equality. Hash collisions in a hash set do not corrupt results because original keys are compared. A safe pipeline uses the filter to skip definitely absent keys, then verifies every possibly present result against the exact store. The critical condition is that every key in the exact store must already be in the filter; whenever uncertain, bypass the filter and query the authoritative source.
