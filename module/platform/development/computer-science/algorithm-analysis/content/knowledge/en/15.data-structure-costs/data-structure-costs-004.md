# Hash tables: key hashing cost, load factor, and collisions

A hash table stores key–value pairs and supports very fast search, insertion, and deletion in many scenarios. In algorithm analysis, hash table operations are often described as having expected \(O(1)\) time. However, this conclusion rests on specific assumptions: the hash function distributes keys uniformly enough, the load factor is controlled, the cost of computing the key's hash code does not grow with data size, and the collision resolution mechanism works effectively.

To analyze accurately, one must separate at least three costs: computing the hash code from the key, probing the position or chain containing the key, and comparing keys to confirm the exact element. For a string key of length \(L\) characters, merely reading the entire key to compute the hash can cost \(O(L)\). For a table with \(n\) elements and \(m\) slots, the load factor \(\alpha=n/m\) affects how many elements must be checked or how many probes are made. When many keys collide, operations can slow down substantially, even reaching \(O(n)\) in the worst case.

This lesson belongs to the **Data Structure Costs** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on key hashing cost, load factor, collisions, and the difference between expected time, worst-case time, and amortized cost.

## 1. Hash table model

A hash table consists of:

- **Key set:** keys used to identify elements, such as user IDs, file names, or identifier strings.
- **Hash function** \(h(k)\): converts key \(k\) into an integer value in the hash domain.
- **Table mapping:** converts the hash value into a valid position, usually via modulo by table capacity \(m\).
- **Collision handling mechanism:** determines how multiple keys mapping to the same position are stored.

If the table has \(m\) positions, the initial index usually has the form:

\[
i=h(k)\bmod m.
\]

Two different keys can have the same hash value or the same table index. This is a **collision**. Collisions are unavoidable when the key domain is larger than the finite set of positions; the goal of the hash function and collision handling mechanism is to distribute and resolve them efficiently.

### 1.1. Main operations

- **Search:** determine whether a key exists and retrieve the corresponding value.
- **Insert:** add a new key–value pair or update the value if the key already exists, depending on specification.
- **Delete:** remove a key and maintain the structure so subsequent searches remain correct.
- **Traverse:** visit all currently stored elements; usually costs \(\Theta(n)\), not \(O(1)\).

A fast average search does not mean every hash table operation is constant. Full table traversal still needs to visit elements; allocating or rebuilding the table can also take linear time.

## 2. Separating hash computation cost from probing cost

A useful model for searching key \(k\) is:

\[
T_{\text{lookup}}(k)
=
H(k)+P(n,m)+E(k),
\]

where:

- \(H(k)\): cost of computing the key's hash code.
- \(P(n,m)\): cost of locating or probing slots that may contain the key.
- \(E(k)\): cost of comparing keys to confirm the element.

If keys have fixed size and the hash function reads a fixed number of machine words, \(H(k)=O(1)\). Yet with a string key of length \(L\), a standard hash function must read the characters to produce the hash code, so:

\[
H(k)=O(L).
\]

Therefore, even when the number of table probes is expected \(O(1)\), lookup time can still be \(O(L)\) in key length.

### 2.1. Example: string keys

Suppose a system stores \(n\) email addresses. A query needs to look up an address of length \(L\) characters.

The process may consist of:

1. Reading \(L\) characters and computing the hash code: \(O(L)\).
2. Computing the table index: \(O(1)\) with fixed-width integer arithmetic.
3. Checking some keys in the bucket or probed positions.
4. Comparing candidate strings against the query key.

If the expected number of candidates is constant, yet each string comparison can cost \(O(L)\), a simple worst-case bound for the comparison part is \(O(L)\) for a constant number of candidates. If there are \(\Theta(n)\) collisions, the comparison part can cost \(O(nL)\) in the case where every comparison must read nearly the entire string.

Thus, the phrase “hash table lookup is \(O(1)\)” usually implicitly assumes fixed-size keys, constant hash and comparison costs, and expected probe count kept constant.

### 2.2. Key comparison can stop early

Comparing two strings usually stops at the first differing character. On real-world data, average time can be smaller than \(O(L)\), yet guaranteed analysis needs the worst-case bound if no assumptions on prefix distribution are made.

Some ways to reduce cost:

- Normalize the key once if many operations use the same key.
- Store length or metadata to quickly reject keys that definitely differ.
- Store the hash code alongside the element to avoid full comparison when hashes differ.
- Only compare full keys when both hash code and position match.

Equal hash codes do not prove two keys are equal. The original keys must still be checked to ensure correctness.

## 3. Load factor

Let:

- \(n\): number of elements currently stored.
- \(m\): table capacity, i.e., number of buckets or slots.
- \(\alpha\): load factor.

Definition:

\[
\alpha=\frac{n}{m}.
\]

The load factor describes how full the table is on average. Its interpretation depends on the collision handling mechanism.

- With **chaining** (linked lists or buckets holding multiple elements), \(\alpha\) can be greater than 1.
- With **open addressing**, each slot holds at most one occupying element, so usually \(\alpha<1\) is required to leave empty slots for insertion.

For example, if there are \(n=900\) elements and \(m=1200\) buckets:

\[
\alpha=\frac{900}{1200}=0.75.
\]

In chaining, \(\alpha=0.75\) means the average number of elements per bucket is 0.75 under uniform distribution. In open addressing, it means 75% of slots hold elements, leaving 25% empty slots if tombstones are not yet counted.

### 3.1. Load factor does not mean every bucket is the same

A table with \(\alpha=0.75\) does not mean every bucket contains exactly 0.75 elements. There are empty buckets, single-element buckets, and multi-element buckets. Load factor is an average; performance also depends on the concrete distribution.

If the hash function distributes uniformly, bucket lengths are usually well controlled. If the hash function is poor or data has clustering structure, many keys can pile into a few buckets even when overall table load factor is low.

## 4. Chaining: resolving collisions with buckets

In chaining, each table position points to a list or structure containing all elements mapped to that bucket.

Example:

~~~text
bucket 0:  key A -> key F
bucket 1:  empty
bucket 2:  key C
bucket 3:  key B -> key D -> key E
...
~~~

Searching for key \(k\):

1. Compute bucket \(i=h(k)\bmod m\).
2. Traverse elements in bucket \(i\).
3. Compare each element's key.
4. Return result when found or conclude absent when the bucket ends.

### 4.1. Expected time

Suppose the hash function distributes keys uniformly and independently enough across \(m\) buckets. The expected number of elements in a bucket is:

\[
\mathbb{E}[X]=\frac{n}{m}=\alpha.
\]

Thus, the number of elements to check in a bucket has expectation \(O(1+\alpha)\), where the 1 accounts for computing the position and checking the bucket.

If \(\alpha=O(1)\), search, insertion, and deletion have expected \(O(1)\) time when hashing and key comparison costs are treated as constant.

If \(m\) is fixed while \(n\) grows, \(\alpha\) grows with \(n\). Then expected time under the chaining model can grow to:

\[
O(1+\alpha)=O(1+n/m).
\]

### 4.2. Worst case

If all keys fall into a single bucket, that bucket has \(n\) elements. Searching or deleting requires traversing up to \(n\) elements:

\[
T_{\text{worst}}(n)=O(n)
\]

ignoring key-processing cost.

Therefore, expected \(O(1)\) time is not a worst-case guarantee. To obtain stronger guarantees, assumptions on the hash function, the data, or a structure with an appropriate worst-case bound are needed.

### 4.3. Memory

Chaining requires:

- \(O(m)\) bucket slots.
- \(O(n)\) nodes or stored elements.
- Metadata and pointers depending on implementation.

Total memory is usually:

\[
S(n,m)=O(m+n).
\]

If each bucket uses a dynamically allocated list, each node may carry pointer and allocation costs. The bucket array can occupy substantial memory when \(m\) is large, even when the table is still sparse.

## 5. Open addressing: finding another slot on collision

In open addressing, every element is stored directly in the table array. If the initial position is already occupied, the algorithm tries subsequent positions along a probe sequence.

A probe function has the form:

\[
p(k,i),
\]

where \(i=0,1,2,\ldots\) is the attempt number. The position checked is:

\[
(h(k)+p(k,i))\bmod m.
\]

Searching stops when:

- The key is found.
- A genuinely empty slot is encountered, proving the key has not been inserted along the probe sequence.
- The allowed number of positions has been probed.

### 5.1. Linear probing

Linear probing tries consecutive slots one by one:

\[
p(k,i)=i.
\]

Pseudocode:

~~~text
FIND(table, key):
    start = HASH(key) mod capacity

    for step = 0 to capacity - 1:
        index = (start + step) mod capacity

        if table[index] is EMPTY:
            return NOT_FOUND

        if table[index].key == key:
            return table[index].value

    return NOT_FOUND
~~~

This approach is simple and has good memory locality, since consecutive slots usually sit close together in RAM. However, it can create **primary clustering**: runs of occupied slots grow longer, forcing many different keys to probe the same region.

When the load factor approaches 1, the expected number of probes can rise sharply. Therefore, open addressing usually needs a load threshold below 1 and must resize before the table nears full.

### 5.2. Quadratic probing

Quadratic probing uses probe steps growing quadratically, for example:

\[
p(k,i)=c_1i+c_2i^2.
\]

This reduces the phenomenon where keys with the same initial position follow the exact same consecutive chain. However, parameters and table capacity must be chosen so the probe sequence can reach enough needed positions. If chosen poorly, some empty slots may never be visited even when the table is not full.

### 5.3. Double hashing

Double hashing uses a second hash function to determine the step size:

\[
p(k,i)=i\,h_2(k).
\]

Key-dependent step sizes help reduce some forms of clustering. The step size must be compatible with table capacity; with a prime-sized table, a step size nonzero modulo capacity usually allows the probe sequence to visit every slot.

No probing method automatically eliminates all collisions. Methods differ in how they spread probe sequences and in access cost.

## 6. How load factor affects open addressing

In open addressing, the load factor is the fraction of slots holding elements:

\[
\alpha=\frac{n}{m},\qquad 0\le\alpha<1.
\]

When \(\alpha\) is small, there are many empty slots and probe sequences usually terminate quickly. When \(\alpha\) approaches 1, empty slots become scarce and unsuccessful searches may have to inspect many positions.

Example:

| Load factor | Empty slots by percentage | Note |
|---:|---:|---|
| 0.25 | 75% | Plenty of empty space remains |
| 0.50 | 50% | Half the table is empty |
| 0.75 | 25% | Need to monitor probe sequence length |
| 0.90 | 10% | Unsuccessful search can take many attempts |
| 0.99 | 1% | Risk of long probes and difficult insertion |

This table only describes the fraction of empty slots, not an exact time formula. Actual attempt counts also depend on probing type, key distribution, clustering, and tombstones.

### 6.1. Why does a nearly full table slow down?

Suppose a query does not find the key. In open addressing, the algorithm must encounter a valid empty slot to know the key is not along the probe sequence. If few empty slots remain, the query may traverse a long stretch before hitting an empty slot.

An insertion also needs to find an empty slot. When the table nears full, attempt counts rise, and if the table is full it must resize or report inability to insert.

Therefore, keeping \(\alpha\) below a fixed threshold is part of complexity design, not merely an arbitrary capacity choice.

## 7. Deleting elements and tombstones

In open addressing, a deleted slot cannot always be turned into an ordinary empty slot.

Suppose keys A, B, and C share the same initial position and are stored in consecutive slots. If B is deleted and B's slot is marked EMPTY, a query searching for C could stop at that slot and falsely conclude C does not exist, even though C sits at the next position.

The common solution is using a **tombstone** (deleted marker):

- EMPTY: a slot never used in the current chain; search may stop.
- OCCUPIED: a slot currently holding an element.
- DELETED: a slot that held an element now deleted; search must continue past this slot.

During insertion, a tombstone can be reused after verifying no duplicate key appears later in the probe sequence.

### 7.1. Tombstones alter the effective load factor

Let:

- \(n\): number of live elements.
- \(t\): number of tombstones.
- \(m\): total number of slots.

The fraction of live elements is \(n/m\), yet the occupancy affecting empty-slot search also depends on tombstones:

\[
\alpha_{\text{effective}}=\frac{n+t}{m}.
\]

If many elements are deleted without clearing tombstones, the table can become slow even when the number of live elements is small. A mechanism to rebuild the table is needed to remove deleted markers and redistribute keys.

## 8. Resizing and rehashing

When the load factor exceeds a threshold, the table usually increases capacity. A common strategy is doubling:

\[
m_{\text{new}}=2m_{\text{old}}.
\]

After allocating the new table, every key must be rehashed and reinserted according to the new capacity. One cannot simply copy old positions verbatim because modulo by capacity has changed.

This process is called **rehashing**.

### 8.1. Cost of a single resize

If there are \(n\) elements, rehashing must process each element at least once. Assuming computing the hash and reinserting each key has constant cost, the time is:

\[
T_{\text{rehash}}(n)=O(n).
\]

A typical insertion may cost expected \(O(1)\), yet the exact insertion that triggers a resize can cost \(O(n)\).

This is why one must distinguish:

- Time of a single isolated operation.
- Expected time under key distribution.
- Amortized time over an operation sequence.

### 8.2. Amortized analysis when doubling

Suppose capacity starts from a constant and doubles whenever the table reaches the load threshold. Rehashes occur when the number of elements reaches levels near:

\[
1,2,4,8,\ldots,2^j.
\]

The total number of elements moved across all rehashes up to size \(n\) is bounded by:

\[
1+2+4+\cdots+2^j<2^{j+1}=O(n).
\]

Besides moving cost, each normal insertion requires expected \(O(1)\) work. Over \(n\) insertions, total work is \(O(n)\), so the average amortized cost per insertion is:

\[
O(1).
\]

This does not mean every insertion takes \(O(1)\). An insertion that triggers a resize can still cost \(O(n)\); the amortized result states that the total cost of the entire sequence of \(n\) insertions is \(O(n)\).

### 8.3. Resizing by load threshold

Suppose the table doubles when \(\alpha>\alpha_{\max}\), where \(\alpha_{\max}\) is a constant chosen by the implementation.

With chaining, the threshold may allow \(\alpha\) near or above 1 depending on desired memory cost and performance. With open addressing, the threshold must be below 1 to keep empty slots and avoid overly long probing.

There is no single optimal load threshold for every application. The threshold depends on collision mechanism, key size, memory cost, and timing targets.

## 9. Expected, worst-case, and amortized are three different concepts

Hash tables are commonly described using three types of analysis:

| Analysis type | Question | Example conclusion |
|---|---|---|
| Expected | Given assumptions on key distribution or hash function, what is the probabilistic average cost? | Chaining lookup expected \(O(1+\alpha)\) |
| Worst-case | How much can a single most unfavorable input or state make the operation cost? | Collisions piling into one bucket can make lookup \(O(n)\) |
| Amortized | How is the total cost of an operation sequence distributed? | Insertion with doubling resize has \(O(1)\) amortized cost under appropriate assumptions |

Expected and amortized do not replace each other.

- Expected analyzes uncertainty due to key distribution or hash function choice.
- Amortized analyzes a sequence of operations, even when there is no randomness.
- Worst-case considers a single most unfavorable state or input.

An insertion can have expected \(O(1)\) time due to controlled collisions and amortized \(O(1)\) cost due to resizing, while still having an isolated insertion that costs \(O(n)\).

## 10. Hash function quality

A good hash function must satisfy several requirements.

### 10.1. Consistency

If two keys are equal according to the data structure's definition, they must have the same hash code:

\[
k_1=k_2\implies h(k_1)=h(k_2).
\]

If this fails, the table may fail to find a stored key even when querying with an equivalent key.

The converse is not required:

\[
h(k_1)=h(k_2)
\centernot\implies k_1=k_2.
\]

Different keys can collide; the structure must check the actual keys.

### 10.2. Sufficiently uniform distribution

The hash function should distribute likely keys evenly enough across buckets or probe sequences. If a common key pattern always maps to one region, chain lengths can grow.

One should not test a hash function on only a few sample keys. One must examine the distribution of real-world data, including keys with common prefixes, structured integers, or user-controlled data.

### 10.3. Reasonable computation cost

A hash function reading an entire string of length \(L\) usually costs \(O(L)\). A more complex hash function may improve distribution yet increase CPU cost.

Design must balance:

- Distribution quality.
- Hash computation cost.
- Key comparison cost.
- Collision handling cost.
- Resistance to adversarial inputs.

### 10.4. Do not use hash codes as unique identifiers

Hash codes have a finite domain and thus cannot uniquely represent arbitrary keys. One must not store or compare using hash codes alone if correctness requires distinguishing original keys.

Hashes can be used to pick buckets or filter candidates, yet an actual key comparison is required when confirming equality.

## 11. Collisions and adversarial inputs

If users can actively choose keys, they may find or craft many keys mapping to the same bucket. Then a hash table with good expected performance on ordinary data can be slowed down substantially.

With chaining, if many keys share a bucket, operations may have to traverse a list of length \(O(n)\). With open addressing, long probe chains can slow many operations at once.

Mitigation measures:

- Use a hash function with a secret seed or one resistant to intentional collisions suited to the environment.
- Limit input key sizes.
- Limit element counts or request rates where appropriate.
- Monitor abnormal bucket lengths and probe counts.
- Resize or rehash when poor distribution is detected.
- Switch to a structure with an appropriate worst-case guarantee if needed.

Not every cryptographic hash function is suitable as a hash table hash because computation cost can be high. Choose based on threat model and performance requirements.

## 12. Analyzing total time of an operation sequence

Suppose there are:

- \(q\) searches.
- \(u\) insertions.
- \(d\) deletions.
- \(n\) maximum elements.
- \(L\) as the maximum key length or length that must be read to hash.

If the load factor is kept constant, hashing and key comparison cost \(O(L)\), and sufficiently uniform distribution is assumed, expected time for basic operations can be modeled as:

\[
T_{\text{expected}}
=
O((q+u+d)L+nL).
\]

The \(nL\) term accounts for total rehash cost in a sequence of insertions with geometric capacity growth, when each key is re-read to compute its hash in \(O(L)\) time. If the implementation caches hash codes and can reuse them during rehashing, moving cost can be lower; in that case recomputing hashes and moving entries should be modeled separately.

If keys have fixed size, \(L=O(1)\), the model simplifies to:

\[
T_{\text{expected}}=O(q+u+d+n).
\]

This is the total expected time of the operation sequence under the stated model. Without key distribution assumptions, this bound cannot automatically be applied to arbitrary inputs.

### 12.1. Separating hashing, probing, and equality

A more detailed breakdown for a single operation:

\[
T(k)=H(k)+N_{\text{probe}}\cdot C_{\text{probe}}
+N_{\text{eq}}\cdot C_{\text{eq}},
\]

where:

- \(N_{\text{probe}}\): number of buckets or slots visited.
- \(C_{\text{probe}}\): cost of reading and checking one slot's state.
- \(N_{\text{eq}}\): number of key comparisons.
- \(C_{\text{eq}}\): cost of one comparison.

This decomposition is useful when benchmarking. If probe counts are low yet string keys are long, hash computation may dominate. If hashing is cheap yet clustering occurs, probe count is the bottleneck.

## 13. Memory and CPU cache cost

Chaining usually requires pointers and nodes may be scattered in the heap. This can generate many non-contiguous memory accesses and cache misses.

Open addressing stores elements in a contiguous array, usually having better spatial locality. However, when the load factor is high, an operation may visit many consecutive slots or multiple regions along a probe chain.

Two tables with the same \(O(n)\) memory can still have different real-world runtimes due to:

- Allocation count.
- Per-element metadata size.
- Cache locality.
- Pointer dereference count.
- Cache hit/miss ratio.
- Table size relative to CPU cache.

Therefore, asymptotic notation should be combined with empirical measurement when choosing between chaining and open addressing.

## 14. Table traversal and index construction

Searching for a key can take expected \(O(1)\), yet traversing the entire table still requires:

\[
\Theta(n)
\]

to visit the \(n\) stored elements.

If traversing all m buckets rather than only populated elements, cost can be \(O(m+n)\) for chaining or \(O(m)\) when scanning the entire open-addressing array. When \(\alpha\) is very low, scanning a large capacity can cost significantly relative to the actual element count.

If all elements must be output, the lower bound is \(\Omega(n)\) because at least \(n\) elements must be written out. A hash table cannot turn full-output operations into \(O(1)\).

## 15. Comparing chaining and open addressing

| Criterion | Chaining | Open addressing |
|---|---|---|
| Storage location | Buckets holding lists or auxiliary structures | Elements reside directly in the array |
| Load factor | Can be greater than 1 | Must be less than 1 |
| Collisions | Multiple elements in the same bucket | Probe other positions |
| Expected time | \(O(1+\alpha)\) under uniform distribution | Depends on \(\alpha\) and probing type |
| Worst case | \(O(n)\) when one bucket is too long | May probe \(O(m)\) slots |
| Deletion | Usually removes node from bucket | Needs tombstones or an equivalent mechanism |
| Memory | Buckets + nodes + pointers | Array with empty slots |
| Cache locality | Can be poor due to scattered pointers | Usually better due to contiguous array |
| Resize | Redistribute elements into new buckets | Rehash all elements into new table |

One cannot conclude that one method is always faster. Chaining can fit when element count fluctuates widely or simple deletion is needed. Open addressing can save allocations and improve locality, yet is more sensitive to load factor and tombstones.

## 16. Procedure for analyzing a hash table

When analyzing or choosing a hash table for an algorithm, answer:

1. **Are keys fixed-size or variable-size?** If strings or large objects, account for hash cost by key length.
2. **What distribution assumption does the hash function have?** State uniform hashing or an appropriate assumption explicitly.
3. **What is the collision mechanism?** Chaining, linear probing, quadratic probing, or double hashing?
4. **What is the table capacity?** Compute load factor \(\alpha=n/m\).
5. **What is the resize threshold?** Identify when the table grows capacity.
6. **Is there rehashing?** Compute single-event cost and total cost across the operation sequence.
7. **Are there deletions?** With open addressing, include tombstones in effective occupancy.
8. **Which bound is needed?** Distinguish expected, worst-case, and amortized.
9. **What is auxiliary memory?** Account for buckets, nodes, arrays, pointers, and metadata.
10. **Are there adversarial inputs?** Consider the risk of many keys colliding and choose an appropriate hash function.
11. **How to measure empirically?** Record probe counts, bucket lengths, hash time, comparison time, and peak memory.

## 17. Common mistakes

- **Claiming all hash operations are \(O(1)\).** One must state assumptions on distribution, load factor, and key size.
- **Ignoring hash computation cost.** Long string keys of length \(L\) usually need \(O(L)\) to read and hash.
- **Treating hash codes as unique.** Different keys can collide; the original keys must be compared.
- **Confusing load factor with the fraction of populated buckets.** \(\alpha\) is average elements per bucket, not a description of per-bucket distribution.
- **Letting open addressing fill the table.** As \(\alpha\) approaches 1, probing can become very long; when full, insertion requires resizing.
- **Deleting to EMPTY in open addressing.** Can cause queries to stop early and miss keys located further along.
- **Ignoring tombstones.** Tombstones reduce effective empty slots and can lengthen probing.
- **Confusing expected with amortized.** One relies on probability, the other distributes cost over an operation sequence.
- **Assuming resizing makes every insertion \(O(n)\).** One resize can cost \(O(n)\), yet doubling gives \(O(1)\) amortized cost per insertion in an appropriate model.
- **Not counting rehash cost of long keys.** If each key costs \(O(L)\) to rehash, that cost must be included.
- **Evaluating a hash function with only a few sample keys.** Structured or adversarial data can produce a different distribution.
- **Using a single benchmark to conclude.** One must scale input sizes, repeat measurements, and record load factor, key distribution, and environment.

## 18. Self-practice exercises

1. A table has \(n=1500\) elements and \(m=2000\) buckets. What is the load factor?
2. Why can chaining have \(\alpha>1\), while open addressing requires \(\alpha<1\)?
3. If keys are strings of length \(L\), what is the usual cost of computing the hash?
4. With chaining and uniform distribution, what is the order of expected bucket length?
5. Why does chaining still have worst-case \(O(n)\)?
6. What clustering phenomenon can linear probing encounter?
7. Why does open addressing need tombstones when deleting elements?
8. If there are \(n\) insertions and capacity doubles, why is total rehash cost \(O(n)\)?
9. Distinguish expected \(O(1)\) time and amortized \(O(1)\) time in hash tables.
10. An open-addressing table has \(n\) live elements, \(t\) tombstones, and \(m\) slots. What is the effective load factor?

**Suggested answers**

1. \(\alpha=1500/2000=0.75\).
2. Chaining allows one bucket to hold multiple elements; open addressing stores at most one element per slot so empty slots must remain.
3. \(O(L)\) if the hash function must read the entire string.
4. \(O(\alpha)=O(n/m)\) elements per bucket in expectation under uniform distribution assumptions.
5. If all keys map to the same bucket, a chain of \(n\) elements must be traversed.
6. Primary clustering: consecutive runs of occupied slots grow longer and attract more probes.
7. If a deleted slot is marked EMPTY, search may stop before a key placed later in the probe sequence.
8. Moves have sizes near \(1,2,4,\ldots\); the geometric sum is smaller than a constant multiple of \(n\).
9. Expected is based on a probabilistic model of keys/hash functions; amortized distributes total cost of an operation sequence, such as resizes.
10. \(\alpha_{\text{effective}}=(n+t)/m\).

## 19. Takeaways

Hash table performance depends on hash computation cost, key comparison cost, collision resolution mechanism, and load factor. With chaining, the expected number of elements in a bucket is \(\alpha=n/m\) under uniform distribution; with open addressing, the table must retain empty slots and performance degrades as load factor approaches 1. Collisions can cause a bucket or probe sequence to grow linearly, so a single isolated operation still has a worst-case bound of \(O(n)\).

When the table grows capacity geometrically, one rehash can cost \(O(n)\), yet total rehash cost of an insertion sequence is \(O(n)\), giving \(O(1)\) amortized cost per insertion in an appropriate model. Always separate expected, worst-case, and amortized; and account for long-key costs, tombstones, memory, and cache access rather than merely stating generically that hash operations are constant.
