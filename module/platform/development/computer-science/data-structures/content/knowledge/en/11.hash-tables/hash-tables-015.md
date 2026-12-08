# Collision Attacks and the Role of Hash Randomization

> **Chapter:** Hash Tables  
> **Course:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

A **hash table** is commonly chosen to implement sets and key–value maps because key-based lookup, insertion, and deletion can achieve **expected `O(1)`**. This familiar conclusion rests on conditions about hash quality, bucket count, load factor, and input model. When an actor can deliberately choose many keys causing **collisions**, processing time can spike sharply, even creating a denial-of-service condition called **hash flooding**.

**Hash randomization** is an important tool for keeping external parties from easily predicting where keys land. However, it does not eliminate collisions, does not automatically guarantee `O(1)` worst-case cost, and cannot replace resource limits, collision-handling structures, or secure system design.

This lesson builds from bucket mechanics, adversary models, and cost proofs to multi-layered defenses. Examples use only **small, local, simulated data**, making no requests to external services. Content aligns with `COMPUTER_SCIENCE_DATA_STRUCTURES` objectives: understanding **invariants, operations, and time/memory complexity** to pick properly among arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs.

## 1. Why do collisions affect performance?

Suppose a hash table has `m > 0` buckets and stores `n` distinct keys. A hash function or mapping step sends key `k` to a bucket:

\[
h(k)\in\{0,1,\ldots,m-1\}.
\]

For example, with `m=8` and `h(k)=k\bmod8`:

| Key | Bucket |
|---:|---:|
| 2 | 2 |
| 7 | 7 |
| 10 | 2 |
| 18 | 2 |

Keys `2,10,18` are distinct yet all land in bucket 2. This is a **bucket collision**, not an indication that the three keys are equal.

A correct hash table must resolve collisions. Two common implementation families:

- **Separate chaining:** one bucket can hold multiple entries, e.g., in a linked list or small array; actual keys must be compared to locate the target entry.
- **Open addressing:** each slot holds at most one entry; when the initial slot is taken, the algorithm probes subsequent slots by rule.

```text
Chaining, bucket 2:
bucket[2] → (2, A) → (10, B) → (18, C)

Open addressing (illustrative):
slot 2 holds key 2
key 10 tries slot 2, then another slot along probe sequence
key 18 also follows its probe rule
```

**An isolated collision is normal.** If `n>m`, by the Dirichlet (pigeonhole) principle, collisions are guaranteed when mapping `n` keys into `m` buckets. Performance issues arise when too many keys **concentrate** into the same bucket or probe sequence.

### 1.1. Invariants that must not be sacrificed

Any collision-handling mechanism must preserve:

1. Each logical key appears **once** in a map/set that disallows duplicate keys.
2. If two keys are considered equal, their hash calculations must be compatible: `a=b ⇒ H(a)=H(b)`.
3. Equal hash codes or buckets **never** permit concluding two keys are equal; equality must be checked.
4. Lookup, update, and deletion must locate the right entry across inserts/deletes/rehashes.
5. `size` reflects actual live entries, not bucket count or insertion call count.

A randomized hash function that **violates consistency with equality** still renders the structure broken. Performance only matters after correctness is guaranteed.

## 2. Accidental collisions vs. collision attacks

**Accidental collisions** occur when normal keys naturally share buckets. Any well-designed hash table must tolerate and handle them cleanly.

A **collision attack** (or **hash flooding** in hash-table contexts) happens when an actor can choose input keys deliberately to make bucket scans or probe steps spike abnormally.

The difference does not necessarily lie in **any single key's content**, but in the ability to **actively steer a batch of keys** into an unfavorable layout for the data structure.

### 2.1. Educational example: an overly predictable hash formula

With `h(k)=k\bmod8`, keys `8,16,24,32` all go to bucket 0:

```text
Keys:       8     16     24     32
h(k):       0      0      0      0

bucket 0 → [8, 16, 24, 32]
bucket 1 → []
bucket 2 → []
...
bucket 7 → []
```

This is a small arithmetic example to **observe distribution**, not a general recipe to collide real hash libraries. A production hash function may mix bits, use random seeds, resize tables, or handle collisions differently.

If a natural dataset consists mainly of multiples of 8, the exact same effect occurs **without any attacker**. Hence distinguish *cause* (random data, structured data, or adversarial choice) from *effect* (collision pile-up).

### 2.2. Why can deterministic hashing be a vulnerability?

Suppose a service uses a known fixed function `h` that never changes across table creations. If an external party can choose many keys and knows how they map, they can preferentially submit keys falling into a tiny set of buckets, degrading performance below uniform-input expectations.

That does not mean **every deterministic hash is equally weak**, nor that user-supplied data always poses a risk. Risk depends on:

- Does the external party control **keys**, or only unhashed values?
- How predictable are the hash function and bucket selection?
- Does the table ingest **large volumes** of keys within a single request/window?
- Is collision handling linear chaining, probing, or chain-length-bounded?
- Does the system enforce limits on entry count, input size, and processing time?

## 3. Cost analysis when many keys share a bucket

Consider specifically a **chained table whose buckets are linear lists**, where each insert-if-absent must confirm the key is not already present before inserting. Suppose `n` distinct keys all land in the same bucket and insertion order offers no shortcut around equality checks.

Inserting sequentially:

```text
Key 1: compare with 0 existing entries
Key 2: compare with 1 entry
Key 3: compare with 2 entries
...
Key n: compare with n-1 entries
```

Total comparisons are:

\[
0+1+\cdots+(n-1)
=\frac{n(n-1)}2
=\Theta(n^2).
\]

With that same key set stored, looking up an **absent key** that also lands in that bucket inspects `n` entries, costing `\Theta(n)` for a single lookup.

### 3.1. Limits of the argument above

The `\Theta(n^2)` conclusion rests on **specific assumptions**:

- Chaining uses a **linear-search** bucket structure.
- Every insertion checks duplicate keys by scanning the bucket.
- Keys are chosen so they keep hitting the same bucket throughout.
- Each key comparison is treated as constant cost.
- There is no mechanism converting linear buckets to faster structures or capping key count.

If buckets convert to balanced search trees, or another collision strategy is used, time bounds can change. If the table expands and **rehashes**, keys may disperse under the new bucket rule.

With **open addressing**, collision-heavy inputs can produce long probe chains. Still, do not copy "one chain of length `n`" verbatim onto every probing variant; analyze each implementation's probe sequence and load factor.

### 3.2. Real cost can exceed step counts

If keys are very long strings, hashing or equality comparisons can take time proportional to string length. Repeatedly allocating nodes, reallocating tables, or suffering cache misses from scattered nodes also adds real hardware and memory latency.

When assessing risk, account for **key count `n`**, **key length `L`**, **collision handling**, and **update/rehash latency**, not just one Big-O expression.

## 4. Adversary model: what does an attacker know and control?

To evaluate randomization, clarify the randomness source and what the input submitter can observe.

| Input model | Characteristics | Implication for analysis |
|---|---|---|
| Trusted or fixed internal data | Keys come from system logic, no intent to break hash | Measure real distribution and typical performance |
| Key set fixed **before picking random hash** | Key chooser does not know which concrete function gets picked | Expected bounds over choosing from a suitable family apply |
| Actor knowing a fixed deterministic hash | Can pick keys leveraging known hash behavior | Normal-case distribution does not prove collision resistance |
| **Adaptive** actor | Picks subsequent keys based on responses, timing, or observed data | Expected bounds valid only for fixed key sets may no longer hold |
| Actor able to deduce/leak seed | Randomization becomes predictable | Must evaluate seed secrecy and key management |

**Subtle point:** a probabilistic proof of the form "for every **fixed key set** `S`, the expectation over a randomly chosen hash function is good" does not imply "for an actor observing hash behavior and **adaptively choosing `S`**, the expectation stays good".

Those are two different probability models. Any security or performance guarantee must state which assumptions apply.

### 4.1. Timing can leak information indirectly

Even if a program never exposes bucket indices, differences in processing latency can leak statistical clues about table state or probe counts, depending on the environment. This **does not mean** every API has a practical vulnerability; networks, caches, and surrounding stages introduce heavy noise.

Still, do not argue "not exposing the hash function" suffices against all adaptive actors. Where high assurance is needed, apply defenses and evaluations suited to the threat model.

## 5. How does hash randomization work?

Instead of relying forever on one fixed public hash function, a program can **pick a function at random** from a family, usually when initializing a table or process:

```text
Initialization:
    choose random seed / parameters r
    h_r(key) = hash function parameterized by r

During operations:
    use the same h_r for insert, lookup, update, delete
    until a proper rehash / re-seeding procedure runs
```

Protection comes from making it hard for an external submitter to **predict beforehand** how keys fall into buckets, assuming sufficient seed entropy and secrecy.

### 5.1. Why must the seed stay stable over the table's lifetime?

If a key is inserted using `h_{r_1}` and later looked up with `h_{r_2}` without **relocating entries**, lookup can go to a different bucket and wrongly report "absent".

Thus a required invariant is:

> Every currently stored key must reside at a valid location under the table's **current hash/probe rule**.

Changing seeds or changing bucket counts must be accompanied by **rehashing** affected entries, or a state-transition mechanism keeping all entries reachable.

### 5.2. Randomization does not eliminate collision probability

With `m` buckets and `n>m` distinct keys, collisions are **guaranteed**. Even when `n≤m`, random locations can still overlap.

Randomization does not create a one-to-one mapping for large key spaces. Its role is **preventing pre-chosen key sets from forcing bad layouts**, and enabling expected-cost analysis in the right model.

### 5.3. From "random seed" to "keyed hash"

Two distinct concepts must be separated:

1. **Randomly chosen hash families in probability analysis:** prove pairwise collision probability bounds when drawing from a family; primary goal is expected performance analysis.
2. **Secret-keyed hashes designed for adversarial inputs:** goal is making it hard under a security model to predict or construct useful collisions even when the algorithm is public.

A simple *universal* hash family **is not automatically a secure cryptographic/keyed hash**. Conversely, slapping a seed onto a poorly distributing function does not prove desired expected bounds.

In practice, suitable keyed hashes for external string keys (one example family is **SipHash**) are used in some ecosystems to mitigate hash flooding. Whether a given runtime uses it is a version/platform detail; do not assume every `dict` or `unordered_map` shares the exact same protection.

## 6. Universal hashing: from a function family to a collision bound

Let `\mathcal H` be a family of functions mapping keys into `m` buckets. A common definition of **universal** is:

\[
\forall x\ne y,\qquad
\Pr_{h\leftarrow\mathcal H}[h(x)=h(y)]\le\frac1m.
\]

Probability is over **drawing `h` randomly** from the family. It neither claims a given key set will have zero collisions, nor that every individual function in the family distributes uniformly.

### 6.1. Proving the expected bound for an absent query

Suppose key set `S` holds `n` distinct keys and query key `q\notin S` **is fixed independently of choosing the hash function**.

Define indicator variables:

\[
X_k=
\begin{cases}
1,& h(k)=h(q),\\
0,&\text{otherwise}.
\end{cases}
\]

Number of stored keys colliding in the query's bucket:

\[
C_q=\sum_{k\in S}X_k.
\]

By linearity of expectation and universality:

\[
\mathbb E[C_q]
=\sum_{k\in S}\Pr[h(k)=h(q)]
\le\frac{n}{m}
=\alpha.
\]

Here `\alpha=n/m` is the load factor.

With **linear chaining** and constant-cost hashing/key comparison, an unsuccessful lookup finds the bucket and compares entries inside it:

\[
\mathbb E[T_{\mathrm{miss}}]=O(1+\alpha).
\]

If resizing keeps `\alpha=O(1)`, unsuccessful lookup costs **`O(1)` expected** in this model.

### 6.2. What is not covered by the proof?

The proof above **does not** assert:

- Every single lookup runs in `O(1)`.
- A single drawn `h` is good on every imaginable key set.
- The table resists an actor who **observes `h` before choosing keys**.
- Every probing method has the same bound as chaining.
- Hashing a long key takes constant time.
- Rehashing is free.

Analyzing **successful** lookups or insertion time in a concrete table also requires examining bucket layout, insertion policy, key order, resizing, and query selection. Still, pairwise collision bounds remain a core tool for expected-cost arguments.

### 6.3. Universal does not mean full mutual independence

A universal family bounds only **pairwise collision** probabilities. Idealized *simple uniform hashing* typically assumes key locations are **uniform and mutually independent**; that assumption is much stronger than universality.

In particular, a universal family can contain individual functions causing many collisions on a specific key set. The guarantee holds **in expectation over drawing the function**. That is one reason to state explicitly what the probability is taken over.

## 7. Example of a randomly chosen hash family

For integer keys in `\{0,1,\ldots,p-1\}`, pick prime `p` and `1≤m≤p`. Choose:

\[
a\in\{1,\ldots,p-1\},\qquad
b\in\{0,\ldots,p-1\}
\]

uniformly at random, and use:

\[
h_{a,b}(x)=\big((ax+b)\bmod p\big)\bmod m.
\]

This family is universal for distinct keys in the domain above. For any fixed pair of keys, their collision probability over parameter choice is bounded; yet **a single random draw** can still produce collisions.

### 7.1. Offline experiment on a small domain

The Python snippet below merely observes **arithmetic buckets of a small ID set**. It takes no network input, calls no services, and attempts no attack on any real hash table.

```python
from collections import Counter
from random import SystemRandom


def fixed_bucket(key: int, m: int) -> int:
    if m <= 0:
        raise ValueError("m must be positive")
    return key % m


def universal_bucket(
    key: int, *,
    a: int, b: int, prime: int, m: int
) -> int:
    if not (0 <= key < prime):
        raise ValueError("key outside supported domain")
    if not (1 <= a < prime and 0 <= b < prime and 1 <= m <= prime):
        raise ValueError("invalid parameters")
    return ((a * key + b) % prime) % m


def bucket_histogram(keys: list[int], m: int, bucket_func) -> list[int]:
    counts = [0] * m
    for key in keys:
        counts[bucket_func(key)] += 1
    return counts


def collision_pairs(lengths: list[int]) -> int:
    return sum(n * (n - 1) // 2 for n in lengths)


# Structured toy data, only 6 keys.
keys = [8, 16, 24, 32, 40, 48]
m = 8

fixed = bucket_histogram(
    keys, m, lambda key: fixed_bucket(key, m)
)
assert fixed == [6, 0, 0, 0, 0, 0, 0, 0]
assert collision_pairs(fixed) == 15

# Draw one random function from the family on [0, 100].
rng = SystemRandom()
prime = 101
a = rng.randrange(1, prime)
b = rng.randrange(0, prime)

randomized = bucket_histogram(
    keys, m,
    lambda key: universal_bucket(
        key, a=a, b=b, prime=prime, m=m
    )
)

assert sum(randomized) == len(keys)
assert len(randomized) == m
assert 0 <= collision_pairs(randomized) <= 15

print("Bucket lengths, deterministic:", fixed)
print("Bucket lengths, one random choice:", randomized)
```

Outputs from the randomized branch **can differ across runs**. Do not write an assertion `assert collision_pairs(randomized) < collision_pairs(fixed)`: a single randomly drawn function can still produce many collisions on a specific key set; the universal guarantee concerns **pairwise probability**, not "every trial beats fixed".

**Illustration limits:**

- `prime=101` and `m=8` are only for a tiny example, not a real security config.
- `a,b` are internal parameters. Linear arithmetic over a finite field **must not serve as a cryptographic secret** against strong adversaries just because `SystemRandom` picked them.
- `bucket_histogram` counts distribution only; it does not implement a map/set or prove resistance to adaptive inputs.
- A histogram helps diagnostics, yet cannot prove a hash function withstands real-world attacks.

### 7.2. One collision metric is not enough

Given bucket lengths `c_0,c_1,\ldots,c_{m-1}`, total **key pairs** sharing a bucket is:

\[
P_{\mathrm{pairs}}=\sum_{j=0}^{m-1}\binom{c_j}{2}
=\sum_{j=0}^{m-1}\frac{c_j(c_j-1)}2.
\]

If one bucket holds six keys, that bucket alone yields `6\cdot5/2=15` colliding pairs. Yet pair counts **do not** directly tell CPU steps in a probing table, key comparison times, or resource exhaustion risk. It is just one **distribution metric**.

## 8. Expected, amortized, and worst-case are not the same conclusion

Three commonly conflated concepts:

| Concept | Meaning | Example |
|---|---|---|
| **Expected** | Average over a clearly defined random source | Draw hash from universal family, fixed key set, miss lookup takes `O(1+\alpha)` expected |
| **Amortized** | Spreading expensive operation costs over **a sequence** of operations | Rehash occasionally takes `O(n)`, yet exponential growth can make resize cost amortized constant per insert |
| **Worst-case** | Upper bound over all inputs/states in the model, without averaging | A chained bucket holding `n` keys can make one lookup cost `O(n)` |

A hash table usually has two separate cost sources:

1. **Collisions:** cost of finding the right key in a bucket or probe chain.
2. **Capacity changes:** cost of allocating a larger table and redistributing entries (*rehash*).

Even when randomization keeps expected collisions small, an insert triggering rehash can still take `\Theta(n)`. Conversely, a good resize policy cannot rescue queries if a fixed hash dumps data into one bucket.

### 8.1. Model comparison table

Let `n` be key count and `\alpha=n/m`. Assume constant-cost hash and equality.

| Representation / scenario | Key lookup | Notes |
|---|---|---|
| Chaining with good hash distribution, load `\alpha=O(1)` | `O(1)` expected | Under stated probability assumptions |
| Linear chaining, all keys in one bucket | `\Theta(n)` worst-case for miss in that bucket | Poor distribution or adverse input |
| Chaining with suitable balanced-tree buckets | Potentially `O(log n)` in bucket size | Requires key-ordering condition and tree mechanics |
| Open addressing, low load, suitable probing | Typically fast under fitting probability models | Near full or heavy clustering raises probe steps |
| Balanced search tree for whole map | `O(log n)` worst case | Ordered keys, different node/link memory than hash tables |
| Direct-address array on small ID domain | `O(1)` | Memory usually scales with ID-domain size |

Hence "hash table lookup is `O(1)`" must be understood as **a qualified conclusion**, not a universal worst-case theorem for every hash table.

## 9. Defense in depth: do not rely on a single seed

In real systems, risk is not just "which hash collides", but **how much CPU/memory can be burned before the system responds or rejects a request**. A design can combine:

### 9.1. Pick hashing mechanics suited to data origin

- For **trusted** internal keys, a fast hash distributing well on real data may suffice.
- For keys from **untrusted** sources, consider secret-keyed hashing designed to resist bucket manipulation.
- Manage seed/secret lifecycles carefully; avoid leaking them or reusing them in ways that defeat unpredictability.
- Verify hash/equality consistency and seed-rotation policies during rehashes.

Randomization reduces risk, yet **must not be claimed immune to all adaptive adversaries** without solid justification.

### 9.2. Resource bounds on inputs

Enforce limits tied to business requirements:

- Number of keys permitted per request or session.
- Maximum length of a key or total bytes to hash.
- Memory, time, and CPU budgets for parsing a batch.
- Request rate limits, concurrency caps, and overload rejection/throttling.

These bounds contain blast radius even when heavy collisions happen, while also mitigating risks from **other costly algorithms** outside the hash table.

### 9.3. Worst-case bucket handling mechanisms

A system can monitor bucket lengths or probe costs. When a bucket grows overly crowded, depending on design, it can switch to a better-bounded representation such as a **balanced search tree** if keys have a compatible comparator, or trigger table rebuild policies.

Not every map supports this transition. Converting has overhead too; factor it into latency bounds and invariant proofs. Also, balanced trees do not remove comparison costs for very long keys when comparisons are non-constant.

### 9.4. Monitoring anomaly signals

Useful telemetry includes:

- Distribution of bucket lengths or probe steps.
- Load factor `\alpha` and tombstone counts in open addressing.
- `p95/p99` latencies for insert, lookup, and delete.
- Rehash rates, peak memory, and entry counts.
- Key volumes and input-processing cost per request.

Telemetry detects performance degradation, yet those signals can stem from **normal business data**, misconfiguration, or traffic spikes rather than an attack. Diagnose root causes before reacting.

## 10. When is randomization insufficient?

### 10.1. Adversaries able to observe and adapt

If an actor can learn characteristics of the active hash function and tailor further inputs, an expected bound proved for a key set **fixed before choosing the hash** no longer suffices. Security mechanisms must model **observation and adaptive learning**, not merely pick any random seed.

### 10.2. Easily inverted algebraic structures

A function like `(a k+b)\bmod p` is great for proving universality with random parameters. Yet it is a **simple algebraic formula**, unsuitable as a secret cryptographic shield against determined adversaries. Good seed entropy does not turn an easily analyzed formula into a cryptographic hash.

### 10.3. High table load or weak probing strategies

When open addressing nears capacity, even a well-dispersed hash can need many probes to find a free slot or confirm absence. Cost depends on **load factor**, slot clustering shapes, and tombstone handling.

As `\alpha\to1`, probing bounds in many models surge. Randomization does not excuse neglecting expansion/slot-cleanup policies.

### 10.4. Long keys, allocations, and other bottlenecks

Even when only a single entry is inspected, hashing a huge key or comparing two nearly identical long keys can take considerable time. Large key volumes also consume RAM, allocator churn, and occasional rehashes.

Defending against collisions therefore does not automatically protect against **all resource exhaustion**.

## 11. Runtime hashes and cross-run stability

Some runtimes or key types randomize hash seeds per process. That can cause hash values or hash-dependent iteration order to vary across runs. Do not rely on a runtime's internal hash function as:

- **Persistent** IDs stored in a database.
- Data-sharding keys that must agree across machines and runs.
- Signatures or security integrity tags.
- A cross-language wire format.

If an application needs a **stable, versioned** hash, define the algorithm, key encoding, and parameters explicitly. Then "stable hash for storage" and "hash protecting in-memory structures from adversarial inputs" stay **two separate needs**, never conflated.

### 11.1. Seeds must be used consistently

A hash table must ensure all operations use the same hash rule within a given state. If the application rotates seeds:

```text
Before: key sits at bucket h_old(key)
Rotate seed:
    must redistribute key under h_new(key)

If only the lookup formula changes without moving data,
keys can "disappear" from lookups.
```

That is a **representation-invariant bug**, regardless of how strong the old or new seed is.

## 12. Connection to other data structures

Collision attacks remind us that **no single structure is best for every problem**. Alternatives can fit better when worst-case guarantees or different operations matter.

| Problem | Suitable structure | Reason |
|---|---|---|
| Key lookup on normal inputs | Hash map / hash set | Expected fast when hash and load fit |
| Key lookup needing predictable worst-case bounds | Balanced search tree | `O(log n)` worst case under comparison and balance assumptions |
| Integer IDs in small contiguous domain | Direct-address array / bitset | Zero hash collisions; space scales with ID domain |
| Nearly static keys needing fast search | Sorted array | `O(log n)` binary search, strong locality; mid-array updates `O(n)` |
| Chronological in/out order | Queue or stack | FIFO/LIFO rather than hash lookup |
| Fetching highest-priority item | Heap | Priority differs from key order; delete-by-ID may need position map |
| LRU cache | Hash map + doubly linked list | Key lookup paired with `O(1)` node move once located |
| Tracking visited graph vertices | Bitset/boolean array or hash set | Depends on contiguous vs. sparse IDs |

### 12.1. LRU cannot escape key-lookup costs

In an LRU cache, a doubly linked list moves a known node in `O(1)`. Yet if the hash map locating the node suffers severe collisions, whole key-based operations still slow down. Analyzing composite structures must sum both **key lookup and relinking costs**.

### 12.2. Visited sets in BFS/DFS

If vertices are numbered `0..V-1`, a boolean array or bitset stores `visited` directly by ID without hashing. If IDs are sparse strings hard to map to compact integers, a hash set is convenient, yet check exposure to adversarial inputs if vertex labels come from outside.

Either way, graph traversal complexity still depends on explored vertices/edges and visited-check cost; you cannot call full BFS/DFS `O(1)` just because single lookups are fast on average.

## 13. Testing design quality against realistic scenarios

### Scenario A — Internal map holding sequentially generated codes

Keys are integers allocated sequentially by the system itself, never from external input. The hash distributes well on those keys, entry counts are bounded, and there are no ultra-strict worst-case latency requirements.

**Design direction:** standard hash map works well. Still monitor load, memory, and resizes; no need to pay for heavier hash mechanics purely for an attack outside the input model.

### Scenario B — Service accepting user-supplied key names

A service ingests large batches of key–value pairs from external requests. Key traits are unpredictable and inputs untrusted.

**Design direction:** use structures and hashing mechanics built for untrusted inputs, cap input sizes/volumes, monitor tail latency, and enforce overload rejection. Do not rely solely on "hash tables are `O(1)` on average".

### Scenario C — Hard real-time completion deadlines

A real-time component cannot tolerate an unexpected call stalling on a rehash or a thousand-item bucket.

**Design direction:** consider pre-allocated buffers/capacities, balanced trees with worst-case bounds, or another fitting structure. If hashing is still used, analyze worst-case **lookup, insert, delete, and redistribution**, not just expected time.

### Scenario D — Keys in a small integer domain

An ID set spans 0 through 4095, needing only membership flags.

**Design direction:** a bitset takes about `4096/8=512` bytes for bit flags with direct indexing and zero collisions. This is where **changing data representation** beats tweaking a hash function.

## 14. Common mistakes

| Mistake | Correct understanding |
|---|---|
| "Collisions mean we are under attack." | Collisions are normal; check cause, distribution, and input behavior. |
| "A good hash never collides." | With more keys than buckets, collisions are mandatory. |
| "Same hash code means same key." | Must check equality; collisions do not merge keys. |
| "Hash map lookup is always `O(1)`." | Usually **expected** under suitable distribution/load; worst case can be high. |
| "Adding a random seed eliminates collisions." | Seeds do not prevent collisions and still need a suitable hash function/family. |
| "Universal hashing is cryptographically secure." | Universality only bounds pairwise collision probability under random hash selection. |
| "Proofs for fixed key sets also hold against adaptive attackers." | Not automatically; an adaptive adversary model is needed. |
| "Hiding bucket indices means zero leakage." | Responses/timings may still leak clues depending on environment; evaluate carefully. |
| "Chaining insert is always `O(1)`." | If checking duplicates down a long chain, insert can be linear. |
| "Rehashing never affects lookup." | Changing seeds or capacity without relocating entries breaks lookups. |
| "A strong hash rescues an overfull table." | Nearly full open addressing still probes long; manage load factor. |
| "Counting colliding pairs tells the whole story." | Also measure latency, hash cost, probes, memory, and input distributions. |
| "Fast average insertion means every insertion is fast." | Rehashing can cause a large cost spike on a single call. |
| "User-supplied data is always an attack." | Data may simply have natural structure; diagnose causes and risk model. |
| "Runtime hashes work as stored IDs." | May use random seeds/version specifics; use stable hashes under a dedicated contract. |

## 15. Practice exercises and hints

**Exercise 1 — Mandatory collision?** A table has `m=12` buckets and `n=13` distinct keys. Can a hash put every key in a separate bucket? Explain.

*Hint:* No. By the pigeonhole principle, at least two keys must share a bucket.

**Exercise 2 — Impact on chaining.** A list-backed bucket receives `n` distinct keys, each insert-if-absent checking all prior keys in that bucket. Compute total comparisons across inserting all `n` keys.

*Hint:* `0+1+\cdots+(n-1)=n(n-1)/2=\Theta(n^2)` if every key must compare against existing entries.

**Exercise 3 — Structured keys.** Given `h(k)=k\bmod8` and set `\{8,16,24,32\}`, list their buckets. Is this automatically proof of an attacker?

*Hint:* All go to bucket 0; naturally structured datasets can produce this too.

**Exercise 4 — Fixed key set.** A system draws `h` randomly from a universal family after `S` is already chosen. Why does "`S` is chosen independently of `h`" matter in the expected-cost proof?

*Hint:* If allowed to observe `h` before picking `S`, an actor could tailor keys unfavorable to that specific `h`.

**Exercise 5 — Expected collisions.** There are `n=600` keys in a chained table with `m=300` buckets. Using a universal family, what is the upper bound on expected colliding keys for a query key **distinct from all stored keys**?

*Hint:* At most `n/m=2`, by linearity of expectation and pairwise collision probability ≤ `1/m`.

**Exercise 6 — Lookup cost.** If a chained table maintains `\alpha≤0.75` and uses a hash with suitable pairwise collision bounds, what order is the expected bound for an absent-key lookup?

*Hint:* `O(1+\alpha)=O(1)`, treating hash/equality cost as constant under the fixed-query model.

**Exercise 7 — Does universal guarantee every run is good?** When running the universal-hash example on six keys, can you assert `max(randomized) < max(fixed)` on every run?

*Hint:* No. A single random draw can still collide unfavorably; universality bounds **pairwise probability**, not every single outcome.

**Exercise 8 — Separating expected and amortized.** An insertion can hit collisions or trigger a rehash. Which part belongs to expected analysis and which to amortized analysis?

*Hint:* Hash distribution governs expected probes/comparisons; rehashing costs `O(n)` occasionally and can be amortized across insertions if growth policy fits.

**Exercise 9 — Seed rotation.** A hash map changes its seed without relocating entries. What can happen to lookups? Which invariant breaks?

*Hint:* Old entries sit at buckets computed by the old hash; lookups compute with the new hash and may miss. The invariant that entries sit where the active hash rule points is violated.

**Exercise 10 — Long keys.** Why can a hash mechanism with great distribution still process a request very slowly when keys are huge strings?

*Hint:* It must read characters to hash/compare, alongside memory and input-processing costs. Good hashing does not remove cost scaling with key length.

**Exercise 11 — Choosing a structure.** An application stores integer IDs from 0 to 2047 and only checks membership. Why can a bitset fit better than a hash set if memory matters?

*Hint:* A bitset uses around `2048/8=256` bytes for flags with zero collisions, provided the value domain is known and compact.

**Exercise 12 — Worst-case bounds.** A service requires key lookups with relatively predictable worst-case bounds and sorted key traversal. Which structure is preferable to a standard hash table?

*Hint:* A balanced search tree gives `O(log n)` worst-case key bounds and supports ordered traversal.

**Exercise 13 — Defense in depth.** If an application uses a suitable secret-keyed hash for untrusted inputs, can it drop all limits on key count and input length?

*Hint:* No. It can still be overloaded by massive input volume, hashing huge strings, memory allocation, or other algorithms.

**Exercise 14 — Evaluating performance.** A table shows a fairly uniform bucket histogram on 1,000 test keys. Have we proved safety against adaptive inputs? Name three additional measurements or checks to perform.

*Hint:* Not yet. Check tail latency, probe steps, load factor, key length, resizes, real data distributions, and adversary models.

---

**Key takeaway:** Collision attacks exploit **how keys are distributed and handled inside a hash table**, potentially turning operations fast in expectation into linear cost per lookup or quadratic cost for a batch of insertions under linear chaining. **Randomization** helps keep pre-chosen key sets from forcing bad layouts; **universal hashing** bounds pairwise collision probabilities, yet is not by itself cryptographic defense against adaptive adversaries. Distinguish **expected, amortized, and worst-case**, uphold hash/equality/rehash invariants, and pair suitable hashing with **resource limits, bucket handling, monitoring, and alternative structure choices**.
