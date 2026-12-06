# Universal hashing and expected collision counts

## Universal hashing and expected collision counts

A hash table needs to map keys into a finite number of buckets. If multiple keys map to the same bucket, the structure must handle collisions via chaining, probing, or another mechanism. A fixed hash function may work well on one set of keys but very poorly on another. Universal hashing solves this problem by randomly choosing a function from a family of functions that guarantees a collision probability bound for each pair of distinct keys.

The key idea is that we do not need to prove every pair of keys always goes to different buckets. We only need to guarantee that, for each pair of distinct keys fixed before choosing the hash function, the probability that they collide does not exceed a small threshold. From the bound for each pair, linearity of expectation lets us deduce bounds for the total number of colliding pairs and the expected bucket length.

This lesson belongs to the **Randomized Algorithms** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also incorporates lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. Universal hashing is a classic example of how a controlled random choice produces an expected guarantee for a data structure, even when the key set is not assumed to be drawn randomly from a favorable distribution.

After this lesson, learners can:

- Define a hash family and the universal property.
- Distinguish a fixed hash function from randomly choosing a function from a family.
- State the collision probability of a pair of distinct keys.
- Use indicator variables and linearity of expectation to compute the expected number of colliding pairs.
- Deduce expected bounds for the bucket length of a fixed key or query.
- Relate the load factor to search cost in chaining.
- Distinguish universal hashing from assuming input keys are uniformly distributed.
- Recognize the difference between a universal family and a family with pairwise independent outputs.
- Understand the limits of the guarantee when an adversary chooses keys after knowing the hash function.
- Distinguish expected bounds for chaining from probing analysis in open addressing.
- Read and prove an affine hash family over a finite field.
- Correctly interpret what is guaranteed and what is not guaranteed by the expected number of collisions.

## 1. Hash table model

A hash table has a key set U and a table of m buckets. We index buckets as:

\[
[m]=\{0,1,\ldots,m-1\}
\]

A hash function is a mapping:

\[
h:U\rightarrow[m]
\]

For a key x, the value h(x) indicates the bucket containing that key.

Let S be the set of n distinct keys currently stored. We use:

- \(n=|S|\): number of keys.
- \(m\): number of buckets.
- \(\alpha=n/m\): load factor.
- \(h(x)\): bucket of key x.
- Collision between x and y: \(h(x)=h(y)\) with \(x\ne y\).

In this lesson, when referring to a colliding pair, we count a pair of distinct keys in the same bucket. If three keys are in the same bucket, they create three colliding pairs, not one.

### 1.1. Chaining

With chaining, each bucket stores a list or a structure containing all keys mapped to that bucket.

Example:

    bucket 0: [k2, k8]
    bucket 1: []
    bucket 2: [k1]
    bucket 3: [k4, k5, k9]

Bucket length is the number of keys currently stored in the bucket. Searching for a key typically inspects the elements in the corresponding bucket. Therefore, bucket length is a key quantity for analyzing the number of comparisons.

### 1.2. Open addressing

With open addressing, all keys are stored directly in the table. When the initial bucket already holds an element, the algorithm probes other slots according to a probe sequence.

A collision is still the event that two keys have the same initial hash value, but search cost also depends on the probing rule, clusters of occupied slots, and table state. A bound on the number of colliding pairs is not automatically a complete bound on the number of probes. The lesson will distinguish these two models.

### 1.3. Fixed hash function and randomly chosen hash function

If we fix a function h, a key set S can fall into very uneven buckets. One bucket might contain almost all keys, even if the table has many buckets.

Universal hashing does not claim that an arbitrary function h always distributes every key set well. Instead, we choose h randomly from a family H and analyze probabilities with respect to that choice.

Expected results are usually stated for a fixed key set S, independent of the choice of h. The key set does not itself need to be generated randomly.

## 2. Hash families

A hash family H is a set of functions all mapping from the key space U to the bucket set [m]:

\[
H=\{h:U\rightarrow[m]\}
\]

The algorithm chooses a function h according to a specified probability distribution on H, usually uniformly from a finite family.

Choosing the function is the random step. Once h is chosen, hashing operations within a phase use that same function, unless the algorithm actively changes the function or rehashes.

### 2.1. Function selection distribution

If H is finite and chosen uniformly, each function has probability \(1/|H|\). The probability that a pair of keys collides is the fraction of functions in H that make them collide.

If the function is chosen according to a non-uniform distribution, probabilities must be computed according to the exact weights of each function. The universal definition applies to the specified function selection distribution; it does not necessarily have to be uniform.

### 2.2. Why choose a family?

A fixed function can be exploited by a special key set. For example, if h(x)=x mod m, all keys with the same remainder modulo m will fall into one bucket.

Choosing randomly from a family of functions with the universal property ensures that each pair of distinct keys has a bounded collision probability. This provides a probabilistic guarantee over the choice of function, rather than relying on the assumption that data happens to be nicely distributed.

## 3. Definition of universal hashing

A family of functions H mapping U into m buckets is called universal if for every pair of distinct keys x,y:

\[
\boxed{
\Pr_{h\sim H}[h(x)=h(y)]\le\frac1m
}
\]

The notation \(h\sim H\) means that the function h is chosen randomly according to the specified distribution on family H.

The condition is quantified over:

\[
\forall x,y\in U,\quad x\ne y
\]

It speaks about each pair of distinct keys individually, without requiring different collision pairs to be independent.

Some references use the notion \(\varepsilon\)-universal with the condition:

\[
\Pr[h(x)=h(y)]\le\varepsilon
\]

Standard universal hashing in the m-bucket model typically takes \(\varepsilon=1/m\).

### 3.1. What is randomized?

In the definition, the keys x,y are held fixed, while h is chosen randomly. Thus the probability is over the choice of the hash function.

This differs from the model in which keys x,y themselves are drawn randomly from U and the function h is fixed. The two models may yield the same number in some cases, but the assumptions and scope of the guarantee are different.

### 3.2. Not every function is required to be good

A universal family may contain functions that cause collisions for a specific pair. The condition only bounds the probability weight of the functions causing collisions for that pair.

Therefore:

- There is no guarantee that every choice of h gives a low collision count.
- There is no guarantee that no collisions occur.
- There is a probabilistic guarantee for each fixed pair of keys.
- Expected bounds on the total number of collisions can be derived.

### 3.3. Comparison with uniform distribution of keys

The assumption that "keys are hashed independently and uniformly into m buckets" usually gives collision probability 1/m. Universal hashing achieves a similar guarantee for each fixed pair of keys by randomizing the hash function.

The difference is that universal hashing does not need to assume that the keys in set S are drawn independently from a uniform distribution. The key set can have structure or be chosen deliberately, as long as it is fixed independently of the chosen function h.

## 4. Indicator variables for collisions

To count the number of colliding pairs, we create an indicator variable for each pair of keys.

For each unordered pair \(\{x,y\}\subseteq S\) with x distinct from y, define:

\[
I_{xy}=
\begin{cases}
1 & \text{if }h(x)=h(y)\\
0 & \text{if }h(x)\ne h(y)
\end{cases}
\]

The expectation of an indicator variable equals the probability of the corresponding event:

\[
\mathbb{E}[I_{xy}]
=\Pr[h(x)=h(y)]
\]

Since H is universal:

\[
\mathbb{E}[I_{xy}]\le\frac1m
\]

This is the step that turns the universal definition into an additive quantity.

### 4.1. Number of colliding pairs

Let C be the total number of colliding pairs of distinct keys:

\[
C=\sum_{\{x,y\}\subseteq S,\ x\ne y}I_{xy}
\]

There are:

\[
\binom n2=\frac{n(n-1)}2
\]

pairs of distinct keys.

### 4.2. Linearity of expectation

Applying linearity:

\[
\begin{aligned}
\mathbb{E}[C]
&=\sum_{\{x,y\}\subseteq S}\mathbb{E}[I_{xy}]\\
&=\sum_{\{x,y\}\subseteq S}\Pr[h(x)=h(y)]\\
&\le\binom n2\frac1m
\end{aligned}
\]

Therefore:

\[
\boxed{
\mathbb{E}[C]\le\frac{n(n-1)}{2m}
}
\]

This is the most important expected bound on the number of colliding pairs in universal hashing.

### 4.3. No independence needed between indicator variables

The variables \(I_{xy}\) may be dependent. For example, pairs {x,y} and {x,z} share key x. A choice of h making x collide with y may affect the joint probability of other events.

Linearity of expectation does not require independence. We only need to sum the expectations of individual indicator variables.

This is why the indicator variable method is so useful: to compute the expectation of the total number of colliding pairs, we do not need to find the full joint distribution of all pairs.

## 5. Example computing the expected number of colliding pairs

Suppose there are n = 6 distinct keys and m = 12 buckets. The hash family satisfies the universal condition:

\[
\Pr[h(x)=h(y)]\le\frac1{12}
\]

for every pair x distinct from y.

Number of key pairs:

\[
\binom62=15
\]

Hence:

\[
\mathbb{E}[C]\le15\cdot\frac1{12}=1.25
\]

The result states that the expected number of colliding pairs is at most 1.25. It does not say that every function selection will have exactly one or two colliding pairs, nor does it say the count is always less than or equal to 1.25 since C is an integer.

### 5.1. Changing table size

If we keep n = 6 but increase m = 60:

\[
\mathbb{E}[C]\le\frac{15}{60}=0.25
\]

A larger table reduces the expected collision bound.

If m = 3:

\[
\mathbb{E}[C]\le\frac{15}{3}=5
\]

The bound remains valid even though it may not be tight. A larger expected bound does not mean every function in the family causes many collisions.

### 5.2. Reading the units properly

C is the number of colliding pairs of keys. If a bucket contains three keys, that bucket contributes:

\[
\binom32=3
\]

colliding pairs. One should not equate the number of colliding pairs with the number of occupied buckets or the number of buckets with at least two keys.

## 6. Bound on the bucket length of a fixed key

Suppose x is a key already in set S. The length of the bucket containing x is:

\[
L_x=\left|\{y\in S:h(y)=h(x)\}\right|
\]

Because x is always in its own bucket, we can write:

\[
L_x=1+\sum_{y\in S,\ y\ne x}I_{xy}
\]

Taking expectation:

\[
\begin{aligned}
\mathbb{E}[L_x]
&=1+\sum_{y\ne x}\mathbb{E}[I_{xy}]\\
&\le1+\frac{n-1}{m}
\end{aligned}
\]

Therefore:

\[
\boxed{
\mathbb{E}[L_x]\le1+\frac{n-1}{m}
}
\]

The bound applies to a fixed key x, with set S fixed independently of h.

### 6.1. Meaning of the bound

If m = n, we have:

\[
\mathbb{E}[L_x]\le1+\frac{n-1}{n}<2
\]

If m = \(\Theta(n)\), the expected bucket length of a fixed key is O(1).

If m is much smaller than n, the bound grows as n/m. This matches the intuition that many keys across few buckets make chains longer.

### 6.2. Not a bound for the longest bucket

The result above speaks about the bucket containing a fixed key x. It does not directly say that the longest bucket in the entire table has expectation smaller than the same bound.

To analyze:

\[
L_{\max}=\max_{x\in S}L_x
\]

we must handle joint probabilities or use a union bound, tail bounds, and additional tools. One cannot replace L_x with max L_x while keeping the same proof.

## 7. Bound for an unsuccessful query

Consider a query key q not in S and fixed independently of the choice of h.

The length of the bucket to which q maps is:

\[
L_q=\sum_{y\in S}I_{qy}
\]

where \(I_{qy}=1\) when h(q)=h(y).

By linearity and universality:

\[
\begin{aligned}
\mathbb{E}[L_q]
&=\sum_{y\in S}\Pr[h(q)=h(y)]\\
&\le\frac{n}{m}
\end{aligned}
\]

Thus:

\[
\boxed{
\mathbb{E}[L_q]\le\frac nm
}
\]

With chaining, an unsuccessful query must inspect the entire corresponding bucket in a simple list implementation. The expected number of comparisons is bounded by O(1+n/m), including the cost of computing the hash function and checking for termination.

### 7.1. If the query may belong to the key set

If q is a stored key, the bucket containing q has expected length at most:

\[
1+\frac{n-1}{m}
\]

If q is not in the key set, the bound is n/m. The two cases differ by one element because the successful case always has the key q itself in the bucket.

### 7.2. Non-fixed query

If q is chosen based on an already observed function h, the condition of the universal definition for a fixed q does not automatically apply. One must model how q is chosen and when q becomes known.

## 8. Load factor and chaining cost

Load factor:

\[
\alpha=\frac nm
\]

is the average number of keys per bucket by overall count. Universal hashing gives expected bounds:

- Fixed stored key x: \(\mathbb{E}[L_x]\le1+(n-1)/m\).
- Fixed unstored query q: \(\mathbb{E}[L_q]\le n/m\).

Therefore, with chaining:

\[
\mathbb{E}[\text{search cost}]
=O(1+\alpha)
\]

in a cost model where inspecting one element takes O(1).

### 8.1. Keeping the load factor constant

If the table is allocated a number of buckets such that m = \(\Theta(n)\), then \(\alpha=\Theta(1)\). Then the expected search bound is O(1).

This does not mean every bucket has constant length under every choice of h. It is an expected bound for a fixed query or key under the model.

### 8.2. When the load factor increases

If the number of keys increases while m stays constant, \(\alpha\) increases. The O(1+\alpha) bound for chaining also increases.

An implementation may expand the table when the load factor exceeds a threshold, then choose a new hash function and redistribute keys. Rehashing cost is an additional issue; collision analysis for a single table with m buckets does not automatically account for the entire resizing cost.

### 8.3. Update cost

With chaining, inserting a new key can prepend to the bucket list in O(1) after computing h(x), if checking for duplicates in the list is not needed. If it is necessary to determine whether the key already exists, searching the bucket is required, with expected cost O(1+\alpha) by the length bound.

Deleting a key requires finding the key in the bucket and removing it. The search bound is similar. Universal hashing helps control expected bucket length, while memory management and rehashing costs must be accounted for separately.

## 9. Probability of having at least one collision

Let C be the number of colliding pairs. The event "there is at least one collision" is precisely \(C\ge1\).

Because C is a non-negative integer variable:

\[
\mathbf{1}_{\{C\ge1\}}\le C
\]

Taking expectation:

\[
\Pr[C\ge1]\le\mathbb{E}[C]
\]

Combining with the proven bound:

\[
\boxed{
\Pr[\text{at least one colliding pair}]
\le\min\left(1,\frac{n(n-1)}{2m}\right)
}
\]

This can also be deduced by a union bound over all pairs of keys.

### 9.1. Interpretation

If n(n-1)/(2m) is small, the probability of having at least one collision is bounded by a small number. If the bound is greater than 1, we only retain the trivial bound of 1.

This bound can be quite loose. It does not give the exact probability of having a collision and does not tell how many collisions occur if the event happens.

### 9.2. Markov bound for many collisions

For any t > 0, Markov's inequality gives:

\[
\Pr[C\ge t]\le\frac{\mathbb{E}[C]}{t}
\]

Therefore:

\[
\Pr[C\ge t]\le
\frac{n(n-1)}{2mt}
\]

and one can take the minimum with 1.

This bound indicates the probability that the number of colliding pairs exceeds a large threshold. It remains a tail bound based on expectation, often not as tight as stronger concentration tools when additional assumptions hold.

### 9.3. What cannot be concluded

From a small \(\mathbb{E}[C]\), one cannot conclude that:

- Every chosen function h has few collisions.
- The probability that C equals 0 is a specific exact value.
- The longest bucket is always small.
- Collision indicator variables are independent.
- Probe length in open addressing has the same bound.

Each conclusion requires its own separate argument.

## 10. Universal families and pairwise independent families

A universal family only requires:

\[
\Pr[h(x)=h(y)]\le\frac1m
\]

for every x distinct from y.

A family with pairwise independent outputs requires something stronger: for every x distinct from y and every buckets a,b:

\[
\Pr[h(x)=a\land h(y)=b]=\frac1{m^2}
\]

Then h(x) and h(y) are independent and uniformly distributed on [m]. In particular:

\[
\Pr[h(x)=h(y)]=\frac1m
\]

Thus, a pairwise independent family is an example of a universal family, but a universal family does not necessarily have the full pairwise independence property.

### 10.1. Why distinguish the two definitions?

The universal guarantee suffices to bound the expected number of colliding pairs and the bucket length of a fixed key.

Pairwise independence provides additional information about the joint distribution of two hash values, useful for certain other analyses. However, even pairwise independence does not imply full mutual independence of hash values across many keys.

### 10.2. Terminology in the literature

Some references use "2-universal" to refer to the collision probability condition; some references use "pairwise independent" or "strongly universal" for the pairwise independent uniform joint distribution condition. When reading literature, check the exact definition rather than relying solely on the name.

## 11. A pairwise independent hash family over a finite field

One can construct a pairwise independent hash family when the number of buckets is a prime number p and keys are represented as elements of the finite field \(\mathbb{F}_p\).

Choose two parameters independently and uniformly at random:

\[
a,b\sim\mathbb{F}_p
\]

and define:

\[
h_{a,b}(x)=(ax+b)\bmod p
\]

The family consists of p² functions, corresponding to all parameter pairs (a,b).

### 11.1. Proof that a single key's output is uniform

For fixed x, as b varies uniformly over \(\mathbb{F}_p\), the value ax+b also varies uniformly over \(\mathbb{F}_p\). Thus h(x) is uniformly distributed over p buckets.

### 11.2. Proof that two outputs are independent

Take two distinct keys x and y. Consider the mapping from parameters (a,b) to the output pair:

\[
(a,b)\mapsto(u,v)=(ax+b,ay+b)
\]

For any output pair u,v, the system of equations:

\[
ax+b=u
\]

\[
ay+b=v
\]

has a unique solution because x-y is nonzero in the field \(\mathbb{F}_p\):

\[
a=(u-v)(x-y)^{-1}
\]

\[
b=u-ax
\]

Therefore, the mapping is one-to-one and onto all of \(\mathbb{F}_p^2\). When (a,b) is chosen uniformly, the pair (h(x),h(y)) is also uniform over all p² value pairs.

It follows that:

\[
\Pr[h(x)=u\land h(y)=v]=\frac1{p^2}
\]

for all u,v. The two outputs are independent and uniform.

### 11.3. Collision probability

There are p diagonal value pairs (u,u) among the p² output pairs. Therefore:

\[
\Pr[h(x)=h(y)]=\frac{p}{p^2}=\frac1p
\]

This family satisfies the universal condition with m = p.

### 11.4. Scope of the construction

The construction above requires keys to be encoded as distinct elements of \(\mathbb{F}_p\). If the key space has more elements than p, one must choose a sufficiently large field or have an appropriate mapping step that still preserves the required property to be proved.

One must not take an arbitrary hash formula and claim it is universal merely because it has random parameters. The collision probability must be proved for every pair of distinct keys.

## 12. Universal hashing is not cryptographic hashing

Universal hashing is designed to provide probabilistic guarantees for data structures and algorithm analysis. It does not automatically provide security properties such as:

- Preimage resistance.
- Collision resistance against a computationally bounded adversary.
- Resistance to cryptanalysis.
- Not leaking information about keys.
- Prevention of message forgery.

A universal family may have functions that are simply described and easy to analyze. That does not make it a cryptographic hash function.

### 12.1. Different goals

| Universal hashing | Cryptographic hashing |
|---|---|
| Controls collision probability for fixed key pairs | Resists preimage/collision attacks under a security model |
| Serves analysis of hash tables and data structures | Serves integrity, signatures, authentication, and security applications |
| Typically picks a random function from a proven family | Uses cryptographic design and dedicated security assumptions |
| Mathematical probability bounds over function selection distribution | Computational guarantees and cryptographic adversary models |

One should not use a universal hashing result as proof that data is protected against an adversary.

## 13. Adversary models and when keys are chosen

The universal guarantee holds for a pair x,y fixed before choosing h. This order of choices is important.

### 13.1. Input fixed before choosing the function

Suppose set S is determined first, and then the algorithm chooses h randomly from H. For every pair of fixed keys in S, the collision probability is at most 1/m. The proven expected bounds apply.

Set S can be structured, non-uniform, or chosen by a party, provided that party does not know the choice of h when deciding the keys.

### 13.2. Adversary knows the function before choosing keys

If an adversary observes h and then chooses keys, the adversary can find keys in the same bucket. Then the key pair is no longer fixed independently of h.

For example, with a known function h from U into m buckets, if U is sufficiently large, one can find many keys in one bucket. Collision probability over the choice of h is no longer an appropriate model for a pair chosen after observing h.

### 13.3. Adaptive adversary

In a dynamic system, an adversary may observe query results or table state and then decide the next key. If that information reveals enough about h, subsequent choices may depend on h.

In that case, one must analyze the adaptive adversary model, how much information about h is leaked, and mechanisms for changing the seed or hash function. One cannot mechanically apply bounds for a fixed key set.

### 13.4. Security and seeds

If the seed or parameters of h can be leaked, an adversary can choose inputs deliberately. In multi-user environments, one must consider how seeds are generated and protected, observation limits, and rehashing capabilities.

This is a matter of system design and adversary modeling. The universality of a function family is a mathematical component, not a replacement for the entire defense mechanism against attacks.

## 14. Number of collisions, buckets with multiple keys, and longest bucket

Three quantities are often confused:

1. Number of colliding pairs C.
2. Number of buckets with at least two keys.
3. Maximum length of a bucket.

If a bucket has k keys, it contributes:

\[
\binom{k}{2}
\]

colliding pairs.

Therefore, a bucket with many keys generates a number of colliding pairs growing quadratically in k.

### 14.1. Relationship between pair counts and long buckets

Let \(L_b\) be the number of keys in bucket b. Then:

\[
C=\sum_{b=0}^{m-1}\binom{L_b}{2}
\]

Every colliding pair belongs to exactly one bucket, so the sum above counts every pair exactly once.

This identity shows that C measures the total degree of pairwise collision, whereas the longest bucket measures the maximum concentration case.

### 14.2. A simple bound for the longest bucket

If the longest bucket has k keys, that bucket creates at least \(\binom{k}{2}\) colliding pairs. Therefore:

\[
\binom{L_{\max}}2\le C
\]

This inequality relates L_max to C for each individual choice of h. However, to obtain the expectation of L_max from the expectation of C, one must handle the square root function and the distribution of C; one cannot simply plug in the expectation arbitrarily.

### 14.3. Expected bounds do not describe the entire distribution

Two hash families can both satisfy the pairwise collision bound while having different distributions of multi-key collisions. To obtain strong probabilistic bounds on the longest bucket, additional assumptions such as higher-degree independence, tail bounds, or a stronger family structure are usually needed.

## 15. Universal hashing and open addressing

With chaining, the number of keys in a bucket directly determines the number of elements that must be traversed. Thus, the expected bucket-length bound translates naturally into a search bound.

With open addressing, when two keys share the same initial bucket, their probe sequences also depend on the probing rule. Clusters of occupied slots can cause an operation to require many probes, even when the number of initial colliding pairs is not very large.

### 15.1. Linear probing

In linear probing, if the initial slot is already occupied, the algorithm checks consecutive slots. Keys with nearby initial positions can form contiguous clusters.

Search cost depends on:

- Load factor.
- Distribution of initial hash positions.
- Deletion handling and tombstones.
- Shapes of formed clusters.
- Insertion order.

The universal bound for a single colliding pair does not automatically control all of those factors.

### 15.2. Universal hashing does not replace probing analysis

To prove expected bounds for open addressing, one must analyze the specific probing policy. Some results require higher-degree independence assumptions or use stronger random hashing models.

One should not take the O(1+\alpha) conclusion for chaining and apply it verbatim to linear probing.

## 16. Choosing a new hash function when expanding the table

When the number of keys grows, the load factor may exceed a threshold. One strategy is:

1. Allocate a table with a new number of buckets.
2. Choose a new function h from a universal family.
3. Recompute the bucket for each key.
4. Reinsert all keys into the new table.
5. Replace the old table after the process completes.

### 16.1. Cost of one rehash

If there are n keys, a single rehash typically requires O(n) hash function evaluations and insertions, assuming each bucket operation has appropriate constant or expected cost.

An insertion that triggers expansion can therefore be very expensive.

### 16.2. Separating collision cost and resize cost

Two issues need separate analysis:

- Universal hashing controls collision probability for a fixed key set with m buckets.
- Amortized analysis controls the total cost of multiple expansions if capacity grows according to an appropriate rule.

One cannot use collision bounds to directly deduce total rehashing cost. Nor can one use amortized resize bounds to prove a good bucket distribution.

### 16.3. Choosing a new function

If h is reselected independently on expansion, we need to determine whether the current key set was chosen independently of the new function. If the key set was formed based on old functions but the new h is independent of history, one can condition on the current key set and apply the guarantee to the new h.

If selecting the new h depends on data or observed information in a way that leaks results, more explicit modeling is needed.

## 17. Comprehensive example: hash table with chaining

Suppose:

- There are n = 1,000 distinct keys.
- The table has m = 500 buckets.
- h is chosen from a universal family.
- The key set is fixed before choosing h.

Load factor:

\[
\alpha=\frac{1000}{500}=2
\]

### 17.1. Bucket length of a stored key

For a fixed key x:

\[
\mathbb{E}[L_x]
\le1+\frac{999}{500}
=2.998
\]

Therefore, the number of elements in the bucket containing x has expectation less than 3 under this bound.

### 17.2. Bucket length for an unsuccessful query

For a fixed q not in the key set:

\[
\mathbb{E}[L_q]\le\frac{1000}{500}=2
\]

An unsuccessful query must traverse the entire bucket, so the expected number of key checks is bounded by 2 under the element-counting model.

### 17.3. Expected number of colliding pairs

There are:

\[
\binom{1000}{2}=499500
\]

key pairs. Therefore:

\[
\mathbb{E}[C]\le\frac{499500}{500}=999
\]

This bound does not contradict the small bucket length of a single key. The total number of colliding pairs summed over the entire table can be large, while the bucket containing a fixed key still has constant expected length.

### 17.4. Why do the two bounds look different?

- C is a sum over nearly n²/2 pairs.
- L_x only considers n-1 pairs sharing the endpoint x.

Therefore, the bound on C is of order O(n²/m), whereas the bound on L_x is of order O(1+n/m). They measure two different quantities.

## 18. Conditions to state in a proof

A universal hashing proof should clearly state:

- The key space U.
- The number of buckets m.
- The function family H and selection distribution of h.
- The collision property for every pair of distinct keys.
- Whether the key set S is fixed before choosing h.
- The quantity being counted: number of colliding pairs, bucket length, or query cost.
- Whether the collision resolution structure is chaining or open addressing.
- Which function choice the expectation is taken over.
- Whether rehashing or allocation costs are included.

If these conditions are omitted, a conclusion may be interpreted more broadly than the scope of the proof.

## 19. Universal hashing analysis procedure

When analyzing a hash table using universal hashing, follow this sequence:

1. Identify the key space U and the current key set S.
2. Record the number of keys n and the number of buckets m.
3. Identify the function family H along with the selection distribution of h.
4. Verify the universal definition for every pair x distinct from y.
5. For each pair, create a collision indicator variable \(I_{xy}\).
6. Write the total number of colliding pairs \(C=\sum I_{xy}\).
7. Apply linearity to compute \(\mathbb{E}[C]\).
8. If interested in the bucket containing a key x, write \(L_x=1+\sum_{y\ne x}I_{xy}\).
9. If interested in a query q not in the table, write \(L_q=\sum_yI_{qy}\).
10. Convert bucket-length bounds into chaining costs.
11. If needing the probability of a collision or many collisions, use union bound or Markov.
12. Do not assume independence between indicator variables unless proved.
13. Check when the adversary chooses keys and when the function h is revealed.
14. Analyze probing separately if using open addressing.
15. Analyze resizing and amortized cost separately if the table is dynamic.
16. State the limits of the result and the probability model clearly.

## 20. Common mistakes

1. **Confusing universal hashing with all keys being uniformly distributed.** Universal hashing randomizes the function and guarantees probabilities for fixed key pairs.
2. **Assuming there are no collisions.** The definition only bounds collision probability, it does not eliminate collisions.
3. **Counting a bucket with k keys as k collisions.** The number of colliding pairs is \(\binom{k}{2}\).
4. **Forgetting the number of key pairs.** There are \(\binom n2\) unordered pairs, not n² pairs.
5. **Summing probabilities and assuming indicator variables are independent.** Linearity of expectation does not require independence.
6. **Using an expected bound as a guarantee for every choice of h.** Some chosen functions can still cause many collisions.
7. **Confusing the number of colliding pairs with the longest bucket.** The two quantities are related but not identical.
8. **Using the bound for a fixed key to draw conclusions for a key chosen after seeing h.** The adversary's information order is crucial.
9. **Splitting the expectation of a product without checking independence.** One must analyze the joint distribution or appropriate conditioning.
10. **Applying chaining results to open addressing.** Probing cost requires separate analysis.
11. **Calling a hash function universal just because it has a random seed.** Collision probability must be proved for every distinct pair.
12. **Confusing universal hashing with cryptographic hashing.** The two have different goals and guarantees.
13. **Ignoring the load factor.** Expected chaining cost depends on n/m.
14. **Lumping resize cost into the collision bound.** Rehashing requires a separate analysis, possibly using amortization.
15. **Assuming full independence from pairwise independence.** The two concepts are different.
16. **Not stating the function selection distribution.** Collision probability depends on the rule for sampling h from H.

## 21. Self-check exercises

### Exercise 1: Universal definition

A family of functions maps U into m buckets. What is the standard universal condition for a pair of distinct keys x and y?

**Answer:**

\[
\Pr_{h\sim H}[h(x)=h(y)]\le\frac1m
\]

The probability is taken over the choice of h from family H.

### Exercise 2: Number of key pairs

There are n = 8 distinct keys. How many unordered pairs need to be considered?

**Answer:**

\[
\binom82=\frac{8\cdot7}{2}=28
\]

### Exercise 3: Expected collisions

There are n = 8 keys and m = 16 buckets, with a universal hash family. What is the expected bound on the number of colliding pairs?

**Answer:**

\[
\mathbb{E}[C]\le\binom82\frac1{16}
=\frac{28}{16}=1.75
\]

### Exercise 4: Bucket length of a stored key

There are n keys and m buckets. What is the expected bound on the length of the bucket containing a fixed key x?

**Answer:**

\[
\mathbb{E}[L_x]\le1+\frac{n-1}{m}
\]

One unit is key x itself; the remaining keys are counted using collision indicator variables.

### Exercise 5: Unsuccessful query

For a fixed q not in the set S of n keys, what is the expected bound on the number of keys in bucket h(q)?

**Answer:**

\[
\mathbb{E}[L_q]\le\frac nm
\]

### Exercise 6: Load factor

A table has 2,400 keys and 800 buckets. Compute the load factor and the bucket-length bound of a fixed key.

**Answer:**

\[
\alpha=\frac{2400}{800}=3
\]

\[
\mathbb{E}[L_x]\le1+\frac{2399}{800}<4
\]

### Exercise 7: Probability of collision

If \(\mathbb{E}[C]\le0.2\), what is the simple Markov bound on the probability of having at least one colliding pair?

**Answer:**

Because C is a non-negative integer:

\[
P(C\ge1)\le\mathbb{E}[C]\le0.2
\]

### Exercise 8: Is independence needed?

When computing the expected total number of colliding pairs by summing the expectations of indicator variables, do the indicator variables need to be independent?

**Answer:**

No. Linearity of expectation holds even when the variables are dependent.

### Exercise 9: Three keys in the same bucket

A bucket contains three distinct keys. How many colliding pairs does it contribute?

**Answer:**

\[
\binom32=3
\]

The pairs are the first key with the second, the first with the third, and the second with the third.

### Exercise 10: Pairwise independence

A family has outputs h(x), h(y) independent and uniform over m buckets for all x distinct from y. What is the collision probability?

**Answer:**

\[
P(h(x)=h(y))=\sum_{b=0}^{m-1}\frac1m\frac1m
=\frac1m
\]

### Exercise 11: Choosing keys after knowing the function

Why does the universal guarantee for a fixed pair of keys not automatically apply when an adversary chooses the pair of keys after observing h?

**Answer:**

In that case, the pair of keys depends on h. The assumption that the pair is fixed independently of choosing the function no longer holds; the adversary can find keys in the same bucket of the known function.

### Exercise 12: Chaining and probing

Which structure's analysis does the expected bucket-length bound O(1+n/m) directly support?

**Answer:**

Chaining, because search traverses the keys in the bucket. With open addressing, the number of probes also depends on the probing rule and clusters of occupied slots, so a separate proof is required.

### Exercise 13: Rehashing

Does universal hashing automatically prove that the total cost of multiple table expansions is O(n)?

**Answer:**

No. It controls collision probability for a single table with m buckets. The cost of allocating and moving keys during expansion requires separate analysis, usually using amortized analysis.

### Exercise 14: Affine family

Over the finite field \(\mathbb{F}_p\), choose a,b uniformly and independently and set h(x)=ax+b mod p. For two distinct keys, why is the output pair uniformly distributed?

**Answer:**

The system of equations ax+b=u and ay+b=v has a unique solution for every u,v because x-y is nonzero and has an inverse in the field. Since the mapping from (a,b) to (u,v) is a bijection, the output pair is uniform over p² possibilities.

## 22. Conclusion on universal hashing and expected collision counts

Universal hashing randomly chooses a function from a family H such that for any fixed pair of distinct keys, the probability that the two keys share the same bucket does not exceed 1/m. This property does not eliminate collisions and does not guarantee every chosen function is good; it controls collision probability under the defined model.

By assigning an indicator variable to each pair of keys and using linearity of expectation, we have:

\[
\mathbb{E}[C]\le\binom n2\frac1m
\]

The collision indicator variables do not need to be independent. Similarly, for a fixed stored key x, the expected bucket length is at most \(1+(n-1)/m\); for a fixed query q not in the table, the expected number of keys in q's bucket is at most n/m. With chaining and a constant load factor, these bounds yield O(1) expected search cost.

One must distinguish the number of colliding pairs, bucket length, longest bucket, and number of probes. Guarantees for chaining do not automatically apply to open addressing. Guarantees also depend on the order of choosing keys and the hash function: the key set must be fixed independently of the chosen function if one wishes to apply the universal definition directly. When the table expands, rehashing cost requires separate analysis.

A good analysis always states the function family, the function selection distribution, the key set, the number of buckets, the quantity being counted, and the adversary model. That way, expected results can be interpreted within their proper scope and used as a basis for choosing data structures.
