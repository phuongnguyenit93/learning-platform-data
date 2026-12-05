# Expected time of hash tables versus worst-case guarantees

Hash tables are often described as having \(O(1)\) lookup, insertion, and deletion time. This shorthand is only accurate when the analysis model is stated clearly. Under appropriate assumptions about the hash function, load factor, and key distribution, the average or expected number of operations per access can be constant. However, a standard hash table can still encounter cases where every key falls into the same slot or the same collision chain; then a single isolated operation can take linear time in the number of keys.

Therefore, one must distinguish **expected time** from **worst-case guarantees**. Expectation is a probabilistic conclusion based on a stated source of randomness or distribution model. A worst-case guarantee must hold for every input and every allowed state in the model. The two types of conclusions answer different questions and cannot substitute for each other.

This lesson belongs to the **Data Structure Costs** chapter of the course on analyzing correctness, time, and memory of algorithms. The course uses asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability, while also examining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on how to read and prove performance claims of hash tables. After this lesson, the learner can:

- Distinguish averaging over data from expectation over a random hash function.
- Explain the role of load factor and uniform distribution assumptions.
- Analyze expected and worst-case time of chaining and open addressing.
- Understand why collisions can make an operation cost \(O(n)\).
- Use universal hashing or randomization to obtain appropriate expected guarantees.
- Distinguish the expectation of a single operation, total expectation of multiple operations, and amortized cost when expanding the table.
- Choose a data structure when good average performance or clear worst-case guarantees are needed.

## 1. Hash table model

A hash table stores key–value pairs. A hash function maps a key into a position or bucket in the table:

\[
h:U\rightarrow\{0,1,\ldots,m-1\}
\]

Where:

- \(U\) is the domain of possible keys.
- \(m\) is the number of buckets or slots in the table.
- \(n\) is the number of keys currently stored.
- \(h(x)\) is the position computed for key \(x\).

If two different keys have the same hash position, they create a **collision**. Because the key domain is usually larger than the number of table positions, collisions cannot always be avoided if the number of keys can exceed the number of positions.

An important quantity is the **load factor**:

\[
\alpha=\frac{n}{m}
\]

The load factor describes the density of keys relative to table capacity. With chaining, \(\alpha\) is also the average number of keys per bucket. With open addressing, \(\alpha\) is the fraction of occupied slots and is always less than 1 if empty slots remain for insertion.

A low load factor usually helps reduce collisions or probe counts. A high load factor can make chains longer or make finding an empty slot harder. However, knowing \(\alpha\) alone is not enough to infer the time of each operation; how keys are distributed across buckets or probe positions also matters.

## 2. Two different interpretations of expected time

When saying the expected time of a hash table is \(O(1)\), one must ask which random element the expectation is taken over.

### 2.1. Expectation over input distribution

A fixed hash function is used, yet input keys are assumed to be generated from a probability distribution. If keys tend to distribute evenly across buckets, expected collision count can be low.

This conclusion depends on the data distribution. If actual inputs have a different structure, such as many keys sharing the same remainder under the hash function, runtime can be worse than anticipated.

### 2.2. Expectation over hash function choice

A set of keys is fixed beforehand, and then the algorithm randomly selects a hash function from a family of hash functions. We take the expectation over the choice of hash function.

If the hash family has suitable properties, the probability that any two keys collide is bounded. Then one can prove the expected number of keys in a query key's bucket is small, even when the key set was chosen intentionally before the hash function was sampled randomly.

This is a way to construct a stronger probabilistic guarantee compared to merely assuming random input data.

### 2.3. Expectation is not a per-run guarantee

Suppose the number of key checks in an operation is a random variable \(X\), and:

\[
\mathbb{E}[X]\leq c
\]

where \(c\) is a constant. This states that the average under the probabilistic model is bounded by \(c\). It does not state that every run uses at most \(c\) checks.

Some runs can cost significantly more, as long as their probability is small enough that the expectation remains bounded. To obtain a bound on the probability of exceeding a threshold or a per-operation guarantee, additional proof is needed, such as using probabilistic inequalities or a data structure with a worst-case bound.

## 3. Chaining: handling collisions with lists in buckets

In chaining, each bucket contains a collection of keys with the same hash value, usually organized as a linked list or another small structure.

When looking up key \(x\):

1. Compute \(h(x)\) to identify the bucket.
2. Traverse the entries in that bucket.
3. Compare actual keys to find the matching entry or conclude it does not exist.

Pseudocode:

~~~text
Find(x):
    b = h(x)
    for entry in bucket[b]:
        if entry.key == x:
            return entry.value
    return NOT_FOUND
~~~

If keys fall into buckets relatively evenly, the list to traverse is usually short. Yet if many keys land in the same bucket, the operation must traverse almost the entire list.

### 3.1. Average number of keys in a bucket

If \(n\) keys are distributed evenly across \(m\) buckets, the average number of keys in each bucket is:

\[
\frac{n}{m}=\alpha
\]

Suppose the hash function distributes evenly and independently under a simple model. For a query key not in the table, the number of entries to check in the chosen bucket has expectation roughly \(\alpha\). Adding the cost of computing the hash function and accessing the bucket, the expected time is:

\[
\mathbb{E}[T_{\text{unsuccessful}}]=O(1+\alpha)
\]

For a successful lookup, if the key's position in the list is not adversely biased, the number of entries to check also has bound \(O(1+\alpha)\). The exact constant depends on the convention of inserting at the front or back of the list, access order, and how query keys are chosen.

If \(\alpha\leq c\) is maintained for a constant \(c\), expected lookup time is \(O(1)\).

### 3.2. Worst case of chaining

Suppose \(n\) keys all have the same hash value. Then one bucket contains all \(n\) keys:

\[
\text{length of longest chain}=n
\]

An unsuccessful search must check the entire list; a successful search may have to check up to the last entry. Therefore:

\[
T_{\text{lookup,worst}}(n)=\Theta(n)
\]

Inserting a new key at the front of the list can be \(O(1)\), yet if the operation must check for duplicate keys before inserting, finding the key can cost \(O(n)\). Deletion also needs to locate the exact entry before removing it.

Key point: chaining handles collisions for correctness, but does not eliminate the possibility of one bucket becoming very long.

## 4. Probabilistic analysis for chaining

We can model the number of keys colliding with a query key using random variables.

Suppose \(n\) keys are stored and a query key \(x\) is not in the table. For each stored key \(y_i\), define:

\[
X_i=
\begin{cases}
1,&h(y_i)=h(x)\\
0,&h(y_i)\neq h(x)
\end{cases}
\]

The number of keys in the bucket of \(x\) is:

\[
X=\sum_{i=1}^{n}X_i
\]

By linearity of expectation:

\[
\mathbb{E}[X]=\sum_{i=1}^{n}\mathbb{E}[X_i]
\]

If the collision probability of each key pair is \(1/m\), we have:

\[
\mathbb{E}[X]=\frac{n}{m}=\alpha
\]

This result does not require the variables \(X_i\) to be independent; linearity of expectation still holds. This is an important reason why expected-value analysis is often simpler than computing the full distribution.

The number of comparisons in an unsuccessful lookup is proportional to \(X\), so the expectation is \(O(1+\alpha)\). With \(\alpha=O(1)\), we obtain constant expected time.

### 4.1. What was assumed?

The result above relies on the pairwise collision probability of keys. If a fixed hash function is used and keys are chosen intentionally, the probability is no longer \(1/m\) under this model. If a hash function is chosen randomly from a family with bounded pairwise collision probability, we can take the expectation over the choice of hash function.

One must not omit the source of randomness in a proof. A proof must state clearly:

- Are keys treated as random or fixed?
- Is the hash function fixed or chosen randomly?
- Which distribution is the probability taken over?
- Is the load factor bounded?

## 5. Open addressing: finding an empty slot via probe sequences

In open addressing, all data entries are stored directly in the hash table array. When the initial position is occupied, the algorithm tries other positions according to a probe sequence:

\[
h(x,0),h(x,1),\ldots
\]

Common strategies:

- **Linear probing:** sequentially checks subsequent slots by a fixed step.
- **Quadratic probing:** probe step grows according to a quadratic function.
- **Double hashing:** uses a second hash function to determine the step size.

Search pseudocode:

~~~text
Find(x):
    for i = 0 to m - 1:
        p = probe(x, i)
        if table[p] is EMPTY:
            return NOT_FOUND
        if table[p].key == x:
            return table[p].value
    return NOT_FOUND
~~~

In a table without deletions or where deletion markers are handled properly, encountering an empty slot allows concluding that the key was never inserted along the probe sequence. With deletions, a TOMBSTONE state is usually needed so as not to break the probe path of keys inserted after a collision.

### 5.1. Load factor in open addressing

With open addressing, the number of empty slots shrinks as \(\alpha\) approaches 1. An insertion must find an empty slot; when the table is nearly full, probe sequences can be long.

In the ideal uniform hashing model, the expected number of probes for an unsuccessful search or insertion has the bound:

\[
\mathbb{E}[P_{\text{unsuccessful}}]\leq\frac{1}{1-\alpha}
\]

For a successful search, a common bound under the uniform hashing model is:

\[
\mathbb{E}[P_{\text{successful}}]
\leq
\frac{1}{\alpha}\ln\left(\frac{1}{1-\alpha}\right)
\]

These formulas are based on the ideal uniform probing model and assume the table is not full, not guaranteed formulas for every probing method or every key sequence. They show that as \(\alpha\) approaches 1, expected probe counts grow rapidly.

Example:

| Load factor \(\alpha\) | Expected unsuccessful search bound \(1/(1-\alpha)\) |
|---:|---:|
| 0.25 | about 1.33 |
| 0.50 | 2 |
| 0.75 | 4 |
| 0.90 | 10 |
| 0.95 | 20 |

This is a bound under the uniform hashing model, used to illustrate the impact of table load; it is not the measured probe count in every implementation.

### 5.2. Worst case of open addressing

If positions along the probe sequence are already occupied or the probe sequence visits nearly every slot, an operation may check up to \(m\) slots:

\[
T_{\text{lookup,worst}}=O(m)
\]

When \(m=\Theta(n)\), this is \(O(n)\). If the table is full, an insertion may inspect the entire table and then fail for lack of space.

With linear probing, runs of consecutively occupied slots (primary clustering) can lengthen probe sequences. Therefore, expected-value analysis for uniform hashing does not automatically apply verbatim to linear probing.

## 6. Expected time and worst-case time do not contradict

Suppose a hash table has 1,000 keys. With a good hash function and typical key set, most buckets may hold very few keys; most operations check only a few entries.

Yet there exists another key set that sends all 1,000 keys into the same bucket. Then a search operation may have to check 1,000 entries. Both scenarios are consistent with the same data structure and the same number of keys.

The expected-time conclusion states that long cases occur rarely under the probabilistic model. The worst-case conclusion states how large the maximum cost can be if that case occurs.

| Question | Expected time | Worst-case |
|---|---|---|
| What is being averaged over? | Over input distribution or random choice of hash function | No averaging |
| Are slow operations allowed? | Yes, if their probability and cost still yield the proven expectation | Yes, but there must be a maximum bound |
| Chaining | \(O(1+\alpha)\) under suitable distribution assumptions | \(O(n)\) |
| Open addressing | Can be \(O(1)\) when load is bounded below 1 and probing model is suitable | \(O(m)\) probes |
| Is every run constant? | No | No |

Therefore, an accurate statement is usually: “lookup has expected \(O(1)\) time when the load factor is kept below a constant and the hash function satisfies the stated distribution assumptions; the worst-case time of a single operation is \(O(n)\).”

## 7. Universal hashing

One way to build an expected guarantee for chaining is to choose a hash function randomly from a universal family of hash functions.

A family \(\mathcal{H}\) is called universal under the basic definition if for every pair of distinct keys \(x\neq y\):

\[
\Pr_{h\sim\mathcal{H}}[h(x)=h(y)]\leq\frac{1}{m}
\]

The probability is taken over the random choice of function \(h\) from the family. This property bounds the pairwise collision probability of keys.

For a fixed set of \(n\) keys, the expected number of keys colliding with a query key is bounded by:

\[
\mathbb{E}[X]\leq\frac{n}{m}=\alpha
\]

Therefore, chaining lookup has expected \(O(1+\alpha)\) time over the choice of hash function. If \(\alpha=O(1)\) is maintained, the expectation is \(O(1)\).

### 7.1. What does universal hashing guarantee?

- The key set can be fixed before choosing the hash function.
- Expectation is taken over the random choice of hash function.
- Pairwise collision probability is bounded.
- An expected bound can be derived for the number of entries in the query key's bucket.

### 7.2. What does universal hashing not guarantee?

- Does not guarantee every chosen function distributes perfectly.
- Does not completely eliminate the possibility of long chains.
- Does not turn an expected bound into a worst-case bound for every run.
- Does not automatically defend against every type of adaptive adversary that observes hash outcomes and then chooses subsequent keys.

Thus, one must distinguish probabilistic guarantees of a function family from deterministic guarantees of a data structure.

## 8. Adversarial inputs and fixed hash functions

If a hash function is public and fixed, a data creator can intentionally choose many keys with the same hash value. Then a chaining table can degenerate into a long list; open addressing may have to probe across a large region.

This is not merely a theoretical problem. If a program processes data supplied by users or external systems, adversarially structured data can cause runtime to spike sharply.

Some mitigation measures:

- Choose a hash function with a secret key or a per-process random seed.
- Use a hash family with appropriate probabilistic guarantees.
- Limit input size or number of keys in the table.
- Monitor load factor and chain length or probe count.
- Convert overly long buckets into a structure with a better bound if the library supports it.
- Use balanced trees when a logarithmic worst-case bound matters more than average constant factor.

A keyed hash function can make precomputing an intentional collision set hard, yet is not a proof that every lookup is \(O(1)\). If an explicit worst-case guarantee is needed, one must choose a structure providing that guarantee or state appropriate operational limits.

## 9. Table resizing and amortized cost

As the number of keys grows, a dynamic hash table usually expands capacity when the load factor exceeds a threshold. One expansion may:

1. Allocate a new larger array of buckets or slots.
2. Recompute positions for current keys.
3. Move entries to the new table.
4. Free the old table.

If there are \(n\) keys, a rehash can cost \(O(n)\). Therefore, a single isolated insertion can take linear time.

If capacity grows geometrically, such as doubling each time, the total number of entries moved across multiple expansions up to \(n\) insertions is:

\[
1+2+4+\cdots+2^k=O(n)
\]

Thus, the total expansion cost over \(n\) insertions is \(O(n)\), and the amortized expansion cost per insertion is \(O(1)\).

This is **amortized analysis**, which differs from probabilistic expectation:

- Expectation depends on a random variable, such as hash function choice or key distribution.
- Amortization distributes the total cost of an operation sequence across each operation, even when the sequence involves no randomness.

An insertion causing a rehash can still cost \(O(n)\), even though amortized insertion cost is \(O(1)\). Amortized cost should not be phrased as an \(O(1)\) worst-case time guarantee for every individual insertion.

## 10. Separating three kinds of guarantees when analyzing hash tables

When reporting hash table timing, one should separate:

1. **Expected lookup cost:** average number of comparisons or probes under a probabilistic model.
2. **Worst-case cost of a single operation:** maximum steps when keys collide or the table nears full.
3. **Amortized cost of updates:** total cost over a sequence of insertions or expansions divided by operation count.

For example, with a chaining table using a universal hash function and bounded load factor:

- Lookup has expected \(O(1)\) over the choice of hash function.
- A single isolated lookup can still be \(O(n)\) in the worst case.
- If the bucket structure is a list and inserting at the front does not check for duplicates, inserting after computing position can be \(O(1)\); if duplicate checking is needed before insertion, lookup must be added.

With a dynamic hash table:

- Insertion usually has small expected or amortized cost.
- A single expansion can cost \(O(n)\).
- Both analyses can hold simultaneously because they describe different quantities.

## 11. Comparison with structures having worst-case guarantees

If an application requires a logarithmic worst-case lookup bound, a balanced search tree is a common choice:

\[
T_{\text{lookup,worst}}(n)=O(\log n)
\]

An AVL tree or red–black tree maintains \(O(\log n)\) height after update operations. In return, each lookup must traverse a path from root to leaf, and each node usually has its own allocation and memory access cost.

General comparison:

| Structure | Expected or typical lookup | Worst-case lookup | Order support |
|---|---|---|---|
| Hash table | \(O(1)\) expected under appropriate assumptions | \(O(n)\) | No |
| Balanced tree | \(O(\log n)\) | \(O(\log n)\) | Yes |
| Direct array over small domain | \(O(1)\) | \(O(1)\) | By index |
| Unsorted list | \(O(n)\) | \(O(n)\) | No |

A direct-address array has a constant bound when keys are indices in a small allocatable domain. Yet if the key domain is huge and sparse, the memory required can be unacceptable.

No option is best for every application. If load is large, exact lookup and average performance matter, a hash table is usually suitable. If ordering or worst-case bounds are needed, a balanced tree may be more suitable.

## 12. Concrete analysis example

Suppose there are \(n=12\,000\) keys and \(m=16\,000\) buckets. The load factor is:

\[
\alpha=\frac{12\,000}{16\,000}=0.75
\]

With chaining and uniform distribution assumed:

\[
\mathbb{E}[\text{chain length}]=0.75
\]

An unsuccessful lookup checks the expected number of keys in the same bucket, so the list-traversal part has constant expectation. A successful lookup also has expected bound \(O(1+\alpha)=O(1)\).

However, if all keys collide into the same bucket, the list is 12,000 entries long. Looking up a key at the end or a nonexistent key can require about 12,000 comparisons. The worst-case bound is \(O(n)\).

With open addressing at the same load factor, the table still has 25% empty slots. Under the uniform hashing model, the expected number of probes for an unsuccessful search is bounded by:

\[
\frac{1}{1-0.75}=4
\]

The number 4 is an expected bound under the ideal model, not a maximum limit. A concrete probe sequence can still be much longer and the worst case can check up to \(m\) slots.

This example shows that the same load factor can help predict expected cost, yet is insufficient to deduce the maximum bound.

## 13. Empirical measurement and reading results

Measuring runtime on random data can show that a hash table performs well on the tested distribution. Yet those results do not prove the worst-case bound.

A useful experiment should include multiple data groups:

- Keys distributed uniformly over the domain.
- Keys with repeated patterns or structure.
- Keys chosen to cause many collisions with a fixed hash function.
- Tables at low, medium, and high load factors.
- Long operation sequences with multiple expansions.

One should measure separately:

- Successful and unsuccessful lookup times.
- Number of comparisons or probes per operation.
- Maximum chain length and chain length distribution.
- Load factor at the time of measurement.
- Regular insertion time and insertion time that triggers rehashing.
- Time percentiles such as median, 95th and 99th percentiles, and maximum value.
- Total time for an operation sequence and key count.

Measured averages can hide a few very slow operations. High percentiles and maximum values help detect distribution tails. However, empirical measurement still only observes tested cases; mathematical proof establishes bounds under the model.

## 14. Procedure for analyzing hash table timing

When encountering a claim that a hash table operation is \(O(1)\), check:

1. Does the structure use chaining or open addressing?
2. What are the key count \(n\), bucket/slot count \(m\), and load factor \(\alpha\)?
3. Is the source of randomness the key distribution, hash function choice, or both?
4. Which assumption is used: uniform hashing, simple uniform hashing, or universal hashing?
5. Is the stated bound expected, average over inputs, amortized, or worst-case?
6. Are key hashing and comparison costs assumed to be \(O(1)\)?
7. Are expansion and rehashing costs included?
8. Can inputs be chosen adversarially after knowing the hash function?
9. Is the load factor kept below a constant, or can the table become nearly full?
10. Does the application require a per-operation time bound, or only care about total expected time?

After answering, write a conclusion with full conditions. For example:

> With chaining, if the hash function is chosen from a universal family, the key set is fixed before choosing the function, and the load factor \(\alpha=O(1)\), expected lookup time is \(O(1)\). The worst-case time of a single lookup remains \(O(n)\).

This statement is clearer than “hash table lookup is \(O(1)\)” because it states the probabilistic model and the worst-case limit.

## 15. Common mistakes

- **Equating expectation with a per-run guarantee.** Constant expectation does not rule out a linear operation.
- **Omitting the source of randomness.** One must state whether expectation is over data or over hash function choice.
- **Ignoring load factor.** If \(\alpha\) grows with \(n\), the bound \(O(1+\alpha)\) is no longer constant.
- **Assuming every hash function distributes evenly.** A fixed hash function can encounter key sets causing mass collisions.
- **Applying uniform hashing formulas to every probing method.** Linear probing suffers from clustering and needs separate analysis.
- **Saying search trees are always logarithmic.** Only trees with balancing guarantees have logarithmic worst-case bounds.
- **Confusing amortization with expectation.** Amortization analyzes total over an operation sequence; expectation averages over probability.
- **Ignoring rehash cost.** A single expansion can cost linear time even when amortized cost is small.
- **Ignoring key length.** Hashing or comparing long strings may not be \(O(1)\).
- **Using random data to conclude worst-case behavior.** Experiments do not replace proofs.
- **Ignoring adaptive adversaries.** A randomized hashing model suited for fixed inputs may be insufficient for data chosen after observing the system.

## 16. Practice exercises

**Exercise 1.** A chaining table has \(n\) keys and \(m\) buckets. Suppose keys are distributed evenly. Express the average number of keys per bucket in terms of load factor and state the expected time bound for an unsuccessful search.

**Suggested answer:** The load factor is \(\alpha=n/m\). The average number of keys in a bucket is \(\alpha\). Adding the cost of computing the hash function and accessing the bucket, expected time is \(O(1+\alpha)\). If \(\alpha=O(1)\), the bound is \(O(1)\).

**Exercise 2.** Why does a chaining table still have \(\Theta(n)\) worst-case search time, even when expected time is \(O(1)\)?

**Suggested answer:** If all keys have the same hash value, one bucket holds \(n\) keys. Finding the key at the end or searching for a nonexistent key must traverse a list of \(n\) entries. Expected-value analysis does not eliminate this case.

**Exercise 3.** With open addressing and the uniform hashing model, the load factor is \(\alpha=0.8\). Use the bound \(1/(1-\alpha)\) to estimate the maximum expected number of probes for an unsuccessful search. Why should the result not be treated as an absolute maximum probe count?

**Suggested answer:** The expected bound is \(1/(1-0.8)=5\). This is an expectation under the uniform hashing model; an individual probe sequence can still need more than 5 slots, and the worst case can check up to the entire table.

**Exercise 4.** A dynamic hash table doubles capacity when full. An insertion causing the table to rehash can cost \(O(n)\). Why can one still say amortized insertion cost is \(O(1)\)?

**Suggested answer:** Over \(n\) insertions, rehashes move a total of \(O(n)\) entries because capacity grows geometrically. Distributing this total cost across \(n\) insertions yields \(O(1)\) amortized cost each. That does not make the rehash-triggering insertion \(O(1)\) individually.

## Conclusion

Hash tables usually have good expected performance when the load factor is controlled and the hash function distributes keys appropriately. With chaining, the expected number of keys in a bucket is proportional to \(\alpha=n/m\); with open addressing, expected probe counts grow rapidly as the table nears full. However, collisions can cause a bucket or probe sequence to grow linearly, so a single isolated operation still has a worst-case bound of \(O(n)\). When analyzing or choosing a structure, state clearly the source of randomness, hashing assumptions, load factor, and type of guarantee being used. If an application needs a per-operation worst-case bound, consider a structure like a balanced search tree rather than relying on hash table expectation.
