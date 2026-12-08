# Cuckoo Filters and Storing Key Fingerprints

> **Chapter:** Probabilistic Structures
> **Course:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

A Cuckoo filter is a probabilistic structure used to answer whether a key likely belongs to a dataset. Instead of storing the full key, the filter stores a short *fingerprint* in one of two candidate buckets. Consequently, the filter saves memory and supports element deletion, yet may return “possibly present” for a key that was never added.

The core idea combines **hashing**, **buckets**, **fingerprints**, and **cuckoo kicking**. Each key has one fingerprint and two valid positions. When both buckets are full, the filter kicks an existing fingerprint to its alternate location. Choosing fingerprint bit width, slots per bucket, and table load directly impacts false-positive probability, insertion success, and memory usage.

This lesson situates the Cuckoo filter within the probabilistic data structures group of `COMPUTER_SCIENCE_DATA_STRUCTURES`. The module also covers arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; here we focus on bucket invariants, operations, and time/space complexity to understand when fingerprints are the right choice. `SPECIAL_NOTE` is provided empty, so no extra custom constraints apply.

## 1. The Approximate Membership Problem

Given a set of keys `S` and a query key `x`, a membership structure must answer whether `x` belongs to `S`.

An exact membership structure always answers accurately, yet may need to store full keys or equivalent metadata. A probabilistic membership structure accepts a defined error pattern to reduce memory:

| Outcome | Meaning |
|---|---|
| Negative | The structure asserts the key is not in the set |
| Positive | The structure says the key might be in the set |
| False positive | Key is absent from the set, yet the structure returns positive |
| False negative | Key was inserted successfully, yet the structure returns negative |

In an append-only phase, if every insert succeeds and state is uncorrupted, the filter produces no false negatives for added keys. When deletions occur, fingerprint collisions can cause a deletion to remove the wrong slot; thus preserving no-false-negatives after deletions requires locating metadata or a tightly managed deletion contract. False positives can still occur when two distinct keys produce the same fingerprint and share a candidate bucket.

A Cuckoo filter fits when an application needs fast membership checks, accepts a small false-positive probability, and can manage collision constraints during deletion. It does not store values associated with keys, cannot recover original keys, and does not replace an exact map; if exact per-key deletion is needed, additional locating metadata must be kept.

### 1.1. Usage Example

A service can store fingerprints of processed content IDs. Upon receiving a new ID, the filter performs a fast check:

- If negative, the filter finds no matching fingerprint in either bucket; in append-only mode without mistaken deletions, this confirms the ID has not been added.
- If positive, the ID might already exist; the application queries the exact data store before deciding.

The filter reduces accesses to the exact store, while a positive answer is merely a signal to verify further.

## 2. Fingerprints: Storing a Mark Instead of the Key

A fingerprint is a short representation computed from a key via a hash function:

`fp(x)=H(x) mod 2^f`

where `f` is the number of fingerprint bits. If `f=12`, each fingerprint uses only 12 bits, giving `2^12` possible values.

Two distinct keys can share the same fingerprint. The filter cannot tell them apart solely from the fingerprint, making membership approximate. Increasing `f` reduces fingerprint collisions while increasing memory per slot.

### 2.1. Fingerprints Are Not Encrypted Keys

A fingerprint does not allow recovering the original key. It is a truncated hash digest, not decryptable ciphertext. Whenever displaying data, retrieving values, or verifying key ownership is needed, the application still requires the original data store.

### 2.2. Distinguishing Three Structure Types

| Structure | What It Stores | Answer | Notable Feature |
|---|---|---|---|
| Exact hash set/map | Keys, optionally with values | Exact | Supports lookup and value retrieval |
| Bloom filter | Marker bits from multiple hashes | Approximate membership | Does not support simple element deletion in basic variant |
| Cuckoo filter | Fingerprints in buckets | Approximate membership | Supports deletion by removing a fingerprint from candidate buckets |

A Cuckoo filter borrows the cuckoo hashing idea to locate and relocate fingerprints, yet it is not a hash table storing full keys. Its primary purpose is compact membership.

## 3. Buckets and Two Valid Positions

A bucket holds up to `b` fingerprints. With `m` buckets, the table has `m b` slots. For key `x`, the filter computes fingerprint `fp(x)`, primary bucket `i_1`, and alternate bucket `i_2`.

Common construction:

`i_1 = H_idx(x) mod m`

`i_2 = i_1 XOR (H_alt(fp(x)) mod m)`

If `m` is a power of 2, bit masking can compute remainders. The crucial property is that the alternate offset is computed solely from the fingerprint, allowing the other bucket to be located when a fingerprint is evicted from its current bucket.

### 3.1. Reversibility of XOR

Let `Delta=H_alt(fp(x)) mod m`. Then:

`i_2=i_1 XOR Delta`

and:

`i_2 XOR Delta = (i_1 XOR Delta) XOR Delta = i_1`.

XORing the same value twice returns the original index. Therefore, if a fingerprint resides in either bucket, the filter can compute the other bucket without knowing the original key.

If the bucket count is not a power of 2, you cannot arbitrarily replace XOR with modulo and assume this reversibility. This lesson selects a power-of-2 bucket count to keep the formula clean.

### 3.2. Domain Separation for Hashes

In real implementations, use distinct hash domains for each purpose, such as `fp || key`, `idx || key`, and `alt || fingerprint`. This ensures fingerprint outputs, primary bucket indices, and alternate offsets do not share hash semantics.

Hashes must distribute uniformly. If keys come from adversarial sources, consider keyed hashes using a secret key to reduce the risk of adversaries intentionally causing bucket clustering or long kick chains.

## 4. Cuckoo Filter Operations

### 4.1. Lookup

To check key `x`:

1. Compute `fp(x)`.
2. Compute the two buckets `i_1` and `i_2`.
3. Compare the fingerprint against slots in both buckets.
4. If any slot matches, return “possibly present”; otherwise, return “absent”.

Each bucket has `b` slots, so lookup inspects at most `2b` slots. With `b` fixed, the number of comparisons is constant and does not depend directly on the number of stored keys.

### 4.2. Insert When an Empty Slot Exists

Compute the fingerprint and two candidate buckets. If either bucket has an empty slot, place the fingerprint there. If both have room, pick the less loaded bucket or follow an implementation rule.

### 4.3. Cuckoo Kicking When Both Buckets Are Full

If both buckets are full:

1. Pick one of the two candidate buckets.
2. Pick a slot inside that bucket.
3. Place the new fingerprint into the slot and evict the old fingerprint.
4. Compute the alternate bucket of the evicted fingerprint.
5. If that alternate bucket has space, place the evicted fingerprint there.
6. If that alternate bucket is also full, evict another fingerprint and continue.

This process is called *cuckoo kicking*. Every fingerprint must always reside in one of its own two valid buckets. This is the placement invariant that must hold after every relocation.

### 4.4. Kick Limit and Insertion Failure

Set a limit `L` on kicks so the algorithm does not loop indefinitely on long relocation chains or cycles. If the limit expires without finding a slot, insertion must report failure.

Implementations must preserve all existing fingerprints upon failure. You can log slot swaps and roll back, use a small stash, or rebuild a larger table from original keys. Never drop the final evicted fingerprint; doing so could turn a previously stored key into a false negative.

Because a Cuckoo filter stores only fingerprints, it cannot recover all original keys to resize itself. The application needs an external source of keys if it intends to rebuild the filter after an insertion failure.

### 4.5. Delete

To delete a key, compute its fingerprint and two candidate buckets as in lookup, find one slot containing the matching fingerprint, and mark that slot empty. Deleting a slot decrements the item count by one.

Deletion has collision limits: if delete is called for a key that was never added yet its fingerprint matches another key's slot in a candidate bucket, the operation can delete that other key's fingerprint by mistake. Two distinct keys sharing both a fingerprint and an overlapping candidate bucket also create ambiguity over which key owns a slot. To guarantee exact deletion, the application must maintain locating metadata or use a structure carrying distinguishing information.

The reference implementation below consumes one slot per `insert`. If an application wants set semantics and may insert the same key repeatedly, it must define duplicate handling rules; a filter storing only fingerprints cannot tell how many times an original key was added.

## 5. Pseudocode for Operations

```text
FINGERPRINT(x):
    return HASH_FINGERPRINT(x) mod 2^f

INDEXES(x):
    fp = FINGERPRINT(x)
    i1 = HASH_INDEX(x) mod m
    delta = HASH_ALTERNATE(fp) mod m
    i2 = i1 XOR delta
    return fp, i1, i2

CONTAINS(x):
    fp, i1, i2 = INDEXES(x)
    return fp occurs in bucket[i1] or bucket[i2]

INSERT(x):
    fp, i1, i2 = INDEXES(x)

    if bucket[i1] has empty slot:
        place fp there
        return SUCCESS

    if bucket[i2] has empty slot:
        place fp there
        return SUCCESS

    index = random_choice(i1, i2)
    current = fp

    repeat at most MAX_KICKS times:
        evicted = random_slot(bucket[index])
        swap(current, evicted)
        current = evicted
        index = index XOR HASH_ALTERNATE(current)

        if bucket[index] has empty slot:
            place current there
            return SUCCESS

    rollback swaps, or preserve current in a stash
    return FAILURE

DELETE(x):
    fp, i1, i2 = INDEXES(x)
    if fp occurs in bucket[i1] or bucket[i2]:
        remove one matching slot
        return SUCCESS
    return NOT_FOUND
```

The filter invariant is that every successfully inserted fingerprint must reside in one of the two candidate buckets of the key that produced it. Each kick only moves a fingerprint between its two valid locations; no fingerprint may be dropped when a kick chain ends.

## 6. Reference Python Implementation

The example below uses Python 3.10+ and accepts only `bytes` keys. Applications can UTF-8 encode strings before calling. The bucket count is always a power of 2 so XOR alternate-bucket lookups remain reversible.

The implementation uses BLAKE2b to produce domain-separated 64-bit hashes; `random.Random` selects buckets/slots during kicking so the example is reproducible. This is a reference implementation for understanding the algorithm, not a production-optimized library. For adversarial inputs, use a secret-keyed hash.

```python
from __future__ import annotations

from hashlib import blake2b
from math import ceil
import random


class CuckooFilter:
    def __init__(
        self,
        capacity: int,
        bucket_size: int = 4,
        fingerprint_bits: int = 12,
        max_kicks: int = 500,
        target_load: float = 0.90,
        seed: int = 0,
    ):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        if bucket_size <= 0:
            raise ValueError("bucket_size must be positive")
        if not 1 <= fingerprint_bits <= 64:
            raise ValueError("fingerprint_bits must be in [1, 64]")
        if max_kicks < 0:
            raise ValueError("max_kicks must be non-negative")
        if not 0 < target_load < 1:
            raise ValueError("target_load must be between 0 and 1")

        required = max(1, ceil(capacity / (bucket_size * target_load)))
        self.bucket_count = 1 << (required - 1).bit_length()
        self.index_mask = self.bucket_count - 1
        self.bucket_size = bucket_size
        self.fingerprint_bits = fingerprint_bits
        self.fingerprint_mask = (1 << fingerprint_bits) - 1
        self.max_kicks = max_kicks

        self.buckets = [
            [None] * bucket_size
            for _ in range(self.bucket_count)
        ]
        self.size = 0
        self.rng = random.Random(seed)

    @staticmethod
    def _hash64(payload: bytes) -> int:
        digest = blake2b(payload, digest_size=8).digest()
        return int.from_bytes(digest, "little")

    @staticmethod
    def _check_key(key: bytes) -> None:
        if not isinstance(key, bytes):
            raise TypeError("key must be bytes")

    def _fingerprint(self, key: bytes) -> int:
        return self._hash64(b"fp:" + key) & self.fingerprint_mask

    def _index1(self, key: bytes) -> int:
        return self._hash64(b"idx:" + key) & self.index_mask

    def _alternate_index(self, index: int, fingerprint: int) -> int:
        width = (self.fingerprint_bits + 7) // 8
        fp_bytes = fingerprint.to_bytes(width, "little")
        offset = self._hash64(b"alt:" + fp_bytes) & self.index_mask
        return (index ^ offset) & self.index_mask

    def _indexes(self, key: bytes) -> tuple[int, int, int]:
        self._check_key(key)
        fingerprint = self._fingerprint(key)
        first = self._index1(key)
        second = self._alternate_index(first, fingerprint)
        return fingerprint, first, second

    def _empty_slot(self, bucket_index: int) -> int | None:
        for slot, value in enumerate(self.buckets[bucket_index]):
            if value is None:
                return slot
        return None

    def _find_slot(
        self,
        fingerprint: int,
        first: int,
        second: int,
    ) -> tuple[int, int] | None:
        for bucket_index in dict.fromkeys((first, second)):
            for slot, value in enumerate(self.buckets[bucket_index]):
                if value == fingerprint:
                    return bucket_index, slot
        return None

    @property
    def load_factor(self) -> float:
        total_slots = self.bucket_count * self.bucket_size
        return self.size / total_slots

    def contains(self, key: bytes) -> bool:
        fingerprint, first, second = self._indexes(key)
        return self._find_slot(fingerprint, first, second) is not None

    def insert(self, key: bytes) -> bool:
        fingerprint, first, second = self._indexes(key)

        for bucket_index in dict.fromkeys((first, second)):
            slot = self._empty_slot(bucket_index)
            if slot is not None:
                self.buckets[bucket_index][slot] = fingerprint
                self.size += 1
                return True

        index = self.rng.choice((first, second))
        current = fingerprint
        swaps = []

        for _ in range(self.max_kicks):
            slot = self.rng.randrange(self.bucket_size)
            evicted = self.buckets[index][slot]

            if evicted is None:
                raise RuntimeError("kick invariant violated")

            self.buckets[index][slot] = current
            swaps.append((index, slot, evicted))

            current = evicted
            index = self._alternate_index(index, current)

            empty = self._empty_slot(index)
            if empty is not None:
                self.buckets[index][empty] = current
                self.size += 1
                return True

        # No space found: revert all slot swaps.
        for bucket_index, slot, old_value in reversed(swaps):
            self.buckets[bucket_index][slot] = old_value

        return False

    def delete(self, key: bytes) -> bool:
        fingerprint, first, second = self._indexes(key)
        location = self._find_slot(fingerprint, first, second)

        if location is None:
            return False

        bucket_index, slot = location
        self.buckets[bucket_index][slot] = None
        self.size -= 1
        return True


# Usage example
filter_ = CuckooFilter(
    capacity=100,
    bucket_size=4,
    fingerprint_bits=12,
    max_kicks=500,
    seed=7,
)

keys = [b"alice", b"bob", b"carol", b"dave"]

for key in keys:
    assert filter_.insert(key)

for key in keys:
    assert filter_.contains(key)

# Remove one matching fingerprint in the two candidate buckets.
deleted = filter_.delete(b"alice")
assert deleted

print("load factor:", round(filter_.load_factor, 3))
```

### 6.1. Why Is Rollback Needed?

Each kick records `(bucket_index, slot, old_value)`. If the kick limit runs out without finding a slot, walking the log in reverse restores the old values. Thus a failed insert neither loses any existing fingerprint nor increments `size`.

If an empty slot is found, the final fingerprint is placed there and the relocation chain completes. Occupied slots increase by exactly one, so `size` increments once.

### 6.2. API Return Semantics

- `insert(key) == True`: the fingerprint for this insertion was placed successfully.
- `insert(key) == False`: no slot found within the kick limit; table is unchanged.
- `contains(key) == True`: key might have been added; this is not absolute proof.
- `contains(key) == False`: key has no matching fingerprint in either candidate bucket.
- `delete(key) == True`: removed one matching fingerprint in the two candidate buckets; callers must track add/delete history to curb accidental deletion from collisions.

The reference code does not deduplicate on insert: each successful insert occupies one more slot. This models insertion counts, while applications wanting set semantics should manage duplicates via an external exact source. Do not rely on `contains` to confirm with certainty that a key exists because `contains` has false positives.

## 7. False-Positive Probability and Choosing Fingerprint Size

Lookup only compares fingerprints across two candidate buckets. If every slot holds an independent fingerprint distributed uniformly over `2^f` values, the probability that a random fingerprint matches at least one of up to `2b` slots is approximately:

`p_fp = 1 - (1 - 2^{-f})^{2b}`.

When `2b/2^f` is small, use the approximation:

`p_fp ≈ 2b/2^f`.

This is an approximate model assuming uniform hashes and sufficiently independent fingerprints. If one or both buckets are not full, fewer slots can match; if hashes are skewed or inputs have special structure, observed probabilities can differ.

### 7.1. Choosing Bit Width from an Error Target

To keep false positives at or below target `epsilon` under the approximation above, choose:

`f >= ceil(log2(2b/epsilon))`.

For example, with `b=4` slots per bucket and target roughly `epsilon=0.001`:

`f >= ceil(log2(8/0.001)) = ceil(log2(8000)) = 13`.

A 13-bit fingerprint gives an approximate probability of `8/8192 ≈ 0.000977` under this model. Increasing fingerprint width to 16 bits lowers the approximate probability to `8/65536 ≈ 0.000122`, at the cost of more bits stored per slot.

Do not pick fingerprint size from a single example alone. Determine allowable false positives, bucket size, table load, and hash independence upfront.

### 7.2. Slot Count and Table Load

Let `alpha` be the load factor:

`alpha = number_of_stored_fingerprints / (m * b)`.

Higher load uses fewer slots per item yet makes finding free slots during kicking harder. A Cuckoo filter can hit long kick chains or insertion failures before all slots are full. Thus a kick limit and a plan for a stash or rebuild are needed.

In the reference code, `target_load` estimates the initial bucket count. It is an allocation target, not a promise that every insertion sequence succeeds right up to that threshold.

### 7.3. Memory Estimate per Key

If each slot stores `f` bits and occupancy is `alpha`, ideal fingerprint cost per entry is approximately:

`bits_per_item ≈ f/alpha`.

For instance, `f=13` and `alpha=0.90` give roughly `14.44` bits per fingerprint, excluding metadata, padding, seeds, stashes, and implementation overhead.

The Python code uses lists, integers, and objects, so actual memory is much larger than a bit-packed representation. High-performance implementations typically pack fingerprints into fixed-width integer arrays or tightly packed memory regions.

## 8. Invariants and Operational Correctness

A Cuckoo filter must maintain these invariants:

1. Every fingerprint is stored in one of the two candidate buckets of the key that produced it.
2. Each bucket has at most `b` occupied slots.
3. Successful `insert` increments stored item count by exactly one.
4. Failed `insert` loses no existing fingerprint and does not increment item count.
5. `Lookup` inspects both candidate buckets.
6. `Delete` removes only one matching fingerprint slot, under the deletion contract accepted by the application.

### 8.1. Why Does Lookup Never Miss a Successfully Added Key?

On a successful `insert`, the initial fingerprint is placed into one of its two valid buckets. When kicked, each evicted fingerprint moves to the alternate bucket computed from that fingerprint. Due to XOR reversibility, the new location remains a valid candidate bucket.

Thus, after a successful kick chain, the key's fingerprint still lies in one of the two buckets checked by that key's lookup. Lookup therefore never misses a successfully inserted key, assuming no mistaken deletions or corrupted state.

### 8.2. Why Must Rollback Proceed in Reverse Order?

A kick chain may revisit the same bucket or slot. The log records the old state of each swap. Restoring in reverse order ensures the most recent swap is undone first, followed by earlier swaps. Restoring in forward order could let an intermediate value overwrite the original state.

### 8.3. False Positives Are Not Proof a Key Exists

If lookup returns positive, the filter merely found a matching fingerprint in a candidate bucket. Another key may have generated that fingerprint. The application must verify against an exact store whenever downstream decisions carry significant cost or consequences.

## 9. Time and Space Complexity

Let `b` be slots per bucket, `L` the kick limit, `m` the bucket count, and `n` the number of stored fingerprints.

| Operation | Cost |
|---|---:|
| Compute fingerprint and two buckets | Depends on key length; hashing an `s`-byte key takes `O(s)` |
| Lookup | `O(b)` to inspect at most two buckets |
| Delete | `O(b)` to locate a slot across two buckets |
| Insert without kick | `O(b)` to find an empty slot |
| Insert with kicks | At most `O(Lb)` with simple bucket scanning |
| Fingerprint memory | `O(mbf)` bits |
| Memory by item count | `O(nf/alpha)` bits, ignoring metadata |

When `b` and `L` are constants, lookup, delete, and insert have constant step bounds after hashing. Insertion can fail if a kick chain hits a cycle or the table nears full; failure does not imply every slot is occupied.

### 9.1. Comparison with Bloom Filters

| Criterion | Basic Bloom Filter | Cuckoo Filter |
|---|---|---|
| Storage unit | Bits in a bit array | Fingerprints in buckets |
| Lookup | Check multiple bits | Check two buckets |
| False positive | Yes | Yes |
| False negative when append-only | No, if operated properly | No, if insert succeeds and state is uncorrupted |
| Delete one entry | Absent in basic variant | Has `delete`, requires collision management |
| Insert near full | Continues working, FPR rises | May hit long kicks or insertion failure |
| Recovering data | Does not store keys | Does not store keys |

Cuckoo filters are useful when deletion is needed and you want membership checks with a small number of bucket accesses. Bloom filters can fit better if append-only without deletion and simplicity is preferred. Neither wins universally; compare target false positives, update volume, memory, and implementation cost.

## 10. Common Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Using too-short fingerprints | False positives spike | Choose `f` from `epsilon` and bucket size |
| Checking only the first bucket | Misses fingerprints kicked to alternate bucket | Lookup both buckets |
| Computing alternate index from original key during kicks | Cannot locate alternate bucket of evicted fingerprint without the key | Compute offset solely from the fingerprint |
| Breaking alternate index reversibility | Fingerprint moves to a bucket lookup never checks | Use XOR with power-of-2 `m` |
| Unlimited kicking | Insertion may never terminate | Cap `max_kicks` |
| Dropping the last evicted fingerprint on kick exhaustion | Causes false negatives for older keys | Rollback or keep a stash |
| Incrementing `size` on every kick | Stored item counter becomes wrong | Increment `size` once when insert succeeds |
| Calling `delete` on unverified keys | Can mistakenly remove colliding fingerprints | Track add/delete history or locating metadata |
| Treating positive as guaranteed existence | Wrong business decisions on false positives | Verify against exact store |
| Resizing solely from fingerprints | Cannot rebuild original keys | Keep original data source externally |

## 11. When Should You Use a Cuckoo Filter?

A Cuckoo filter is worth considering when:

- The application needs approximate membership and tolerates controlled false positives.
- Entry deletion is required, which basic Bloom filters do not directly support.
- Original keys live in another system; the filter only acts as a fast screening layer.
- Data can be stably and uniformly hashed.
- Capacity, fingerprint bits, bucket size, and insert-failure policies can be planned upfront.

Do not use the filter as the sole source of truth if false positives have severe consequences, if original keys must be recovered, or if exact deletion without extra metadata is mandatory. For exact membership requirements, use a hash set/map or an appropriate key-storing structure.

## 12. Practice Exercises and Hints

**Exercise 1 — Fingerprints.** If a fingerprint has 10 bits, how many possible values exist?

*Hint:* `2^10=1024`.

**Exercise 2 — Bucket Slots.** There are 64 buckets with 4 slots each. What is the total slot count?

*Hint:* `64*4=256`.

**Exercise 3 — Alternate Index.** If `i_1=6` and `Delta=3`, compute `i_2` using XOR.

*Hint:* `6 XOR 3 = 5`.

**Exercise 4 — Reversing XOR.** Taking the result from Exercise 3 and XORing again with 3 yields which index?

*Hint:* 6, because XORing the same value twice returns the input.

**Exercise 5 — Lookup.** Why must both candidate buckets be checked?

*Hint:* The fingerprint may sit in the primary bucket or may have been kicked to the alternate bucket.

**Exercise 6 — False Positive.** A key was never inserted, yet its fingerprint matches a slot in a candidate bucket. What does lookup return?

*Hint:* False positive; the filter says “possibly present”.

**Exercise 7 — Estimating FPR.** With `b=4` and `f=12`, what is the approximation `2b/2^f`?

*Hint:* `8/4096≈0.001953`, or about 0.195%.

**Exercise 8 — Choosing Fingerprint Size.** With bucket size 4 and target false-positive rate roughly 0.001, how many bits are needed minimally by the approximation formula?

*Hint:* `ceil(log2(8/0.001))=13` bits.

**Exercise 9 — Kicking.** Why must an evicted fingerprint move to its own alternate bucket?

*Hint:* Those two buckets are the exact valid locations inspected by the original key's lookup.

**Exercise 10 — Kick Limit.** If `max_kicks` runs out without finding a slot, why must the currently evicted fingerprint not be discarded?

*Hint:* It represents a previously inserted key; dropping it causes a false negative.

**Exercise 11 — Rollback.** Why must the log be reverted in reverse order?

*Hint:* Swaps may touch the same slot multiple times; reversing order accurately restores pre-insert state.

**Exercise 12 — Deletion.** Why can deleting an absent key wipe out another key's fingerprint?

*Hint:* Fingerprints and candidate buckets can collide; the filter does not retain original keys to distinguish them.

**Exercise 13 — Load Factor.** As table load increases, why do inserts hit longer kick chains more easily?

*Hint:* Fewer empty slots remain, so evicted fingerprints keep hopping across full buckets.

**Exercise 14 — Comparing Bloom.** When an application only appends items and never deletes, how does a Bloom filter compare?

*Hint:* It may be simpler; compare memory and FPR for the workload.

**Exercise 15 — Testing.** Why should you not write a test asserting every uninserted key returns negative?

*Hint:* The structure allows false positives; tests should verify inserted keys are never missed and measure the false-positive rate on an appropriate sample.

---

**Key Points:** A Cuckoo filter stores short fingerprints in place of original keys. Each key has two candidate buckets; the alternate index is computed from the fingerprint via XOR so the other location can be found during kicking. Lookup checks both buckets, insert places the fingerprint into an empty slot or relocates other fingerprints along a bounded chain, and delete removes one matching slot. Fingerprint bit count governs false positives; with bucket size b, the approximate probability is `2b/2^f`. The critical invariant is that every successfully inserted fingerprint always stays in a valid candidate bucket, and failed inserts must roll back or keep a stash. The filter saves memory and supports deletion, yet returns only approximate membership, does not store original keys, and requires careful collision management when deleting.
