# Universal Hashing and Random Selection from a Hash Family

## 1. Problem Statement: What If Keys Always Collide?

A hash table has 8 buckets and uses the simple rule **h(x) = x mod 8** to store integer customer IDs. The keys 8, 16, 24, 32, and 40 all go into bucket 0. If there are many keys of this form, a hash table implemented with **separate chaining** may have to traverse a long chain in that bucket. Even though key comparisons and bucket index calculations remain correct, the fast lookup advantage of the hash table is significantly reduced.

A natural question arises: **Can we design how the hash function is chosen so that a fixed set of keys cannot easily collide en masse?** Instead of using one deterministic hash function for every table initialization, we prepare **a family of hash functions** and **randomly pick one member when creating the table**. This approach is called **universal hashing**.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we study structures such as arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, focusing on **invariants, operations, and time/space complexity** to choose the right structure. This lesson belongs to the **Hash Table Variants** chapter and examines a technique that helps analyze the collision probability of a hash table by randomizing **the choice of function**, rather than randomizing the identity of each key.

After this lesson, you will be able to:

1. State the definition of a universal hash family accurately and identify where the **source of randomness** lies.
2. Distinguish ordinary collisions, collisions caused by structured keys, and **equality/hash** consistency bugs.
3. Explain the prime-modulus linear family and compute concrete examples.
4. Use universality to derive **expected O(1 + α)** lookup cost with separate chaining under explicit assumptions.
5. Distinguish **universal hashing**, **pairwise independence**, and cryptographic hash functions.
6. Implement a hash function selector, an illustrative hash table, and controlled empirical tests.
7. Know when the technique is useful and when you should not build a custom hash table instead of using the standard library.

## 2. Three Conceptual Layers: Key, Hash, and Bucket

Let **U** be the universe of valid keys, **m** be the number of buckets in use, and **n** be the number of stored keys. A hash function mapping to buckets has the form:

\[
h: U\longrightarrow \{0,1,\ldots,m-1\}.
\]

If two **distinct keys x and y** satisfy **h(x) = h(y)**, they suffer a **collision** under function h. Because the key universe can be much larger than the number of buckets, collisions are normal and not necessarily caused by a programming bug.

| Concept | Meaning | What Must Be Guaranteed? |
| --- | --- | --- |
| **Logical key** | The identifier used by the application as a key | Consistent equality; keys do not mutate while inside the table |
| **Hash function** | Maps a key to a hash value or bucket | Two equal keys must produce the same corresponding hash result |
| **Collision policy** | Chaining, open addressing, or another method | Two distinct keys are still stored and looked up accurately |
| **Hash family** | A set of candidate hash functions | Collision probability under random selection can be proven |

Do not confuse two things:

- **Correctness:** If equality considers two keys equal, the table must treat them as one key, even when randomized hashing is used.
- **Performance:** If too many distinct keys land in the same candidate region, lookups may require many comparisons.

Universal hashing is primarily a tool for **analyzing and improving distribution probabilistically**; it **does not replace equality checks**, does not automatically fix mutable keys, and does not eliminate the need for collision handling.

## 3. Why Can a Fixed Hash Function Encounter Adversarial Inputs?

Suppose m = 8 and we choose the function **h(x) = x mod 8**. If the key set is:

~~~text
{1, 2, 3, 4, 5, 6}
~~~

then the keys spread across multiple buckets. But with the set:

~~~text
{8, 16, 24, 32, 40, 48}
~~~

every key collides in bucket 0.

This **does not prove that modulo hashing is always bad**: when keys are nearly uniformly distributed, it can work fine in a simplified model. The problem is that **a fixed rule can interact poorly with the structure of the key set**. If an input sender knows the rule, they can deliberately choose keys that overload the hash table.

When talking about expected-case guarantees, we must clarify whether the input is random or the algorithm is randomized:

- **Analysis based on random inputs:** assumes keys are generated from some distribution. If real-world data violates the assumption, the conclusion may no longer hold.
- **Analysis using universal hashing:** keeps a key set **fixed**, then **randomly selects a function** from a family satisfying a collision probability bound. Expectation is taken over the choice of function, without needing to assume the keys are random.

This is a key advantage of universal hashing: collision control does not rely merely on hoping production data arrives uniformly distributed.

## 4. Formal Definition of a Universal Hash Family

Given a key universe U and a bucket set B with m elements, a **hash family** \(\mathcal{H}\) consists of mappings \(h:U\to B\). We select h **uniformly at random** from this family when creating the table.

A family is called **universal** if for **every pair of distinct keys** \(x\ne y\):

\[
\boxed{
\Pr_{h\sim\mathcal{H}}\big[h(x)=h(y)\big]
\le \frac{1}{m}.
}
\]

### 4.1. Reading the Definition in Plain Words

**For any two distinct keys fixed in advance, the probability that they collide when we choose a function uniformly at random from the family does not exceed 1/m.**

Three points to emphasize:

1. **Every pair x ≠ y:** it is not enough to check a few easy pairs; the property must hold across the entire declared key universe.
2. **Probability over function h:** we choose the function at random, without assuming x or y are random variables.
3. **Upper bound of 1/m:** a pair may collide less often, even with probability 0; the definition does not require the probability to equal 1/m exactly.

For example, with m = 10, a universal family must ensure that any pair of distinct keys **fixed before choosing h** has a collision probability of **at most 10%**.

### 4.2. What the Definition Does Not Promise

Universal hashing **does not** mean:

- There will never be collisions.
- Once one function is chosen, every key set will be nicely distributed.
- Each lookup is allowed to generate a new random hash result.
- Returning the same hash value proves two keys are equal.
- Any adversary who observes the hash function and then picks keys is bounded the same way as a fixed key set.
- Every individual operation has **O(1) worst-case time**.

The \(1/m\) property is a **probabilistic guarantee over the choice of function**. One specific randomly chosen function can still unluckily produce many collisions for a given set of keys.

## 5. Order of Quantifiers: When Is the Function Chosen?

Distinguish two experiments:

**Experiment A — Input fixed in advance:** the designer tests a key set S that does not depend on the choice of h. The table then randomly picks h from a universal family. We analyze the expected cost over h. This is the standard setting for universal hashing guarantees.

**Experiment B — Adversary sees h before choosing keys:** the table has fully exposed the parameters of h; an adversary can compute and choose specific keys that collide. The guarantee for a fixed pair **does not automatically carry over** to pairs chosen adaptively after knowing h.

~~~text
Case A:
    Choose key set S
          |
          v
    Randomly choose h
          |
          v
    Build table, analyze expectation over h

Case B:
    Randomly choose h
          |
          v
    Adversary observes h
          |
          v
    Choose S depending on h  <-- requires a different analysis
~~~

### 5.1. One Function for the Table's Entire Lifecycle

Once the parameters of h are chosen, the table must use **that exact same function** for:

- Inserting keys.
- Looking up keys.
- Deleting keys.
- Checking duplicate keys.
- Redistributing entries when changing the bucket count, under an explicit rehash policy.

If an insert uses h1 while a later lookup uses h2 without relocating entries, lookups can fail. Therefore, **random selection at initialization** does not mean **re-drawing randomness on each hash computation**.

A seeded initializer creates the parameters of h; these parameters are **container state**, not temporary per-operation state.

## 6. Constructing a Universal Family with a Prime and Linear Transformation

Consider the key universe:

\[
U=\{0,1,\ldots,p-1\},
\]

where **p is a prime number**, and the bucket count **m satisfies \(1\le m\le p\)**. Independently and uniformly at random, choose two parameters:

\[
a\in\{1,\ldots,p-1\},\qquad
b\in\{0,\ldots,p-1\}.
\]

The function corresponding to parameter pair (a, b) is:

\[
\boxed{
h_{a,b}(x)=\big((ax+b)\bmod p\big)\bmod m.
}
\]

Here:

- **a must not be 0**, so that the transformation \(ax+b\bmod p\) is a permutation on the field \(\mathbb{F}_p\).
- **b** may be 0; both a and b must be chosen uniformly at random from their respective domains.
- **Prime p** enables division modulo p in the sense that every nonzero element has a multiplicative inverse.
- **x lies in 0 to p − 1**. If you accept arbitrary integer keys and blindly take x mod p, two distinct keys with the same remainder modulo p will have the same hash with **probability 1**: the universal guarantee no longer holds on the broader declared key universe.
- **m** is the final number of buckets and does not need to be prime.

### 6.1. Hand-Calculated Example

Choose \(p=11\), \(m=5\), \(a=3\), \(b=2\):

\[
h(x)=((3x+2)\bmod 11)\bmod 5.
\]

| Key x | 3x + 2 | After mod 11 | Bucket after mod 5 |
| ---: | ---: | ---: | ---: |
| 1 | 5 | 5 | 0 |
| 2 | 8 | 8 | 3 |
| 3 | 11 | 0 | 0 |
| 4 | 14 | 3 | 3 |
| 5 | 17 | 6 | 1 |
| 6 | 20 | 9 | 4 |

With these **specific parameters**, 1 and 3 collide in bucket 0; 2 and 4 collide in bucket 3. This does not contradict universal hashing, because the definition is about **the probability over choosing (a, b)**, and does not promise that a single chosen function always avoids collisions.

If we try another parameter pair such as a = 4, b = 1, the key locations change. The strength lies in randomly choosing from **an entire family**, rather than relying permanently on one fixed rule.

## 7. Why Does This Linear Family Have a Collision Guarantee?

Let us sketch the argument to understand the essence, rather than merely memorizing the formula.

For two distinct keys \(x\ne y\) in \(\mathbb{F}_p\), set:

\[
u=(ax+b)\bmod p,\qquad
v=(ay+b)\bmod p.
\]

Because x ≠ y and p is prime, y − x has a multiplicative inverse modulo p. For **any distinct pair u, v**, we uniquely solve:

\[
a\equiv(v-u)(y-x)^{-1}\pmod p,
\qquad
b\equiv u-ax\pmod p.
\]

When u ≠ v, a must be nonzero, so the solution lies in the exact parameter selection domain. Hence, if a and b are chosen uniformly at random, **the pair (u, v) is uniformly distributed over all ordered pairs of two distinct elements** of \(\{0,\ldots,p-1\}\).

After taking mod m, u and v collide when they lie in the **same residue class modulo m**. Each residue class contains at most:

\[
\left\lceil\frac{p}{m}\right\rceil
\]

values in 0 to p − 1. For a fixed u, there are at most **ceil(p/m) − 1** values v ≠ u in the same class. Since v is uniform over the p − 1 choices other than u:

\[
\Pr[h(x)=h(y)]
\le
\frac{\lceil p/m\rceil-1}{p-1}
\le \frac{1}{m}.
\]

**Thus, this family is universal** on the stated key universe.

### 7.1. Illustrating the Probability with Small Numbers

With **p = 11** and **m = 5**, the residue classes modulo 5 in the set 0 to 10 have sizes **3, 2, 2, 2, 2**. The number of ordered pairs \((u,v)\) with u ≠ v in the same class is:

\[
3\cdot2+4\cdot(2\cdot1)=14.
\]

The total number of ordered pairs of two distinct elements is \(11\cdot10=110\). Therefore, for any two fixed distinct keys x ≠ y:

\[
\Pr[h(x)=h(y)]=\frac{14}{110}
=\frac{7}{55}\approx 0.1273
<\frac{1}{5}.
\]

We can verify this by enumerating all 10 × 11 = 110 parameter pairs (a, b). This is a concrete example showing how the proof applies directly to a small universe.

## 8. Python: Selecting a Family Member When Creating the Table

The code below implements the exact family formula from Section 6. The **secrets.randbelow** function provides a way to draw parameters uniformly at random over the specified integer range. Using this randomness source does not make the hash table design a cryptographic system.

~~~python
from secrets import randbelow


class ModularUniversalHash:
    """Family h(x) = ((a*x+b) mod p) mod m.

    Precondition: p is prime, keys belong to [0, p).
    This class does not check primality of p.
    """

    def __init__(self, p: int, m: int, a=None, b=None):
        if type(p) is not int or p < 2:
            raise ValueError("p must be a prime >= 2")
        if type(m) is not int or not 1 <= m <= p:
            raise ValueError("bucket count must be in [1, p]")
        if (a is None) != (b is None):
            raise ValueError("must pass both a,b or neither")

        if a is None:
            a = 1 + randbelow(p - 1)  # Uniform on 1..p-1.
            b = randbelow(p)          # Uniform on 0..p-1.
        if (type(a) is not int or type(b) is not int
                or not 1 <= a < p or not 0 <= b < p):
            raise ValueError("invalid parameters a or b")

        self.p = p
        self.m = m
        self.a = a
        self.b = b

    def __call__(self, key: int) -> int:
        if type(key) is not int or not 0 <= key < self.p:
            raise ValueError("key must be an integer in [0, p)")
        return ((self.a * key + self.b) % self.p) % self.m


# Specify a,b to demonstrate reproducible output.
toy = ModularUniversalHash(p=11, m=5, a=3, b=2)
assert [toy(x) for x in range(1, 7)] == [0, 3, 0, 3, 1, 4]

# When a,b are omitted, the object draws parameters once.
selected = ModularUniversalHash(p=101, m=8)
first = selected(17)
assert selected(17) == first   # Same instance: same hash.
assert 0 <= first < 8
~~~

### 8.1. Why Is Domain Checking Mandatory?

If p = 11 and we accept both key x = 1 and key x = 12, then:

\[
(a\cdot1+b)\bmod11
=
(a\cdot12+b)\bmod11
\]

for **all** a, b. These two distinct keys have collision probability **1**, exceeding the 1/m bound when m > 1. The fault is not in the proof of the hash family, but in **using it outside the proven key universe**.

In real systems with large IDs, you must choose an appropriate prime domain or use a hash family proven for the **entire actual key type**, rather than just adding mod p to arbitrary inputs and calling it universal over an infinite set.

### 8.2. Random Selection Differs from Random Results per Key

For the same **selected** object, the parameters a and b are immutable through its interface; calling selected(17) again yields the same bucket. Another **ModularUniversalHash** instance may pick different parameters and yield a different bucket for key 17, but that does not mean key equality has changed.

A hash table using **selected** must keep a reference to this object, and must not arbitrarily replace it without reorganizing the stored entries.

## 9. Verifying on a Small Universe by Enumerating the Entire Family

When p is small, we can **enumerate every parameter pair a, b** instead of running Monte Carlo measurements. The following snippet counts the number of functions causing a collision for the pair x = 1, y = 3, with p = 11, m = 5.

~~~python
p = 11
m = 5
x, y = 1, 3

collisions = 0
total = 0
for a in range(1, p):
    for b in range(p):
        h = ModularUniversalHash(p, m, a=a, b=b)
        total += 1
        if h(x) == h(y):
            collisions += 1

assert total == 110
assert collisions == 14
assert collisions / total <= 1 / m
~~~

**Why is the result 14/110?** Because with a ≠ 0 and arbitrary b, the pair of values before mod m is uniformly distributed over the 110 distinct pairs of the field \(\mathbb{F}_{11}\); 14 of those pairs share the same remainder modulo 5.

If you want to avoid floating-point comparison when running tests, you can use an integer inequality:

~~~python
assert collisions * m <= total
~~~

### 9.1. Checking All Key Pairs in a Small Universe

~~~python
def verify_universal_small(p, m):
    family = [
        ModularUniversalHash(p, m, a=a, b=b)
        for a in range(1, p)
        for b in range(p)
    ]
    total = len(family)

    for x in range(p):
        for y in range(x + 1, p):
            count = sum(h(x) == h(y) for h in family)
            assert count * m <= total, (x, y, count, total)
    return True


assert verify_universal_small(11, 5)
~~~

This is an **exhaustive test on a small finite field**, not a proof for all p. The algebraic argument in Section 7 is what enables generalization. When p is large, enumerating the entire family costs O(p²) function objects and many key-pair checks; in that case, rely on the proof and sampled/statistical tests.

## 10. From Collision Probability to the Number of Items in the Same Bucket

Suppose the table uses **separate chaining** with m buckets and currently stores **n distinct keys** in set S. This set **is already fixed and independent of the randomly drawn function h**. Choose h uniformly from a universal family.

For a key x in S, let \(I_{x,y}\) be the indicator variable:

\[
I_{x,y}=
\begin{cases}
1 & \text{if }h(x)=h(y),\\
0 & \text{otherwise},
\end{cases}
\]

for each key y ≠ x. The number of keys **other than x** in the same bucket as x is:

\[
C_x=\sum_{y\in S\setminus\{x\}} I_{x,y}.
\]

By universality:

\[
\mathbb{E}[I_{x,y}]
=\Pr[h(x)=h(y)]\le\frac{1}{m}.
\]

Using **linearity of expectation**:

\[
\mathbb{E}[C_x]
=\sum_{y\ne x}\mathbb{E}[I_{x,y}]
\le\frac{n-1}{m}.
\]

Set the **load factor** \(\alpha=n/m\). Then:

\[
\mathbb{E}[C_x]\le \alpha.
\]

**Crucial point:** This argument **does not require collision events across multiple pairs to be independent**. We only need the collision probability bound for **each pair** and linearity of expectation.

### 10.1. Meaning of the Result

On average over the chosen function, a key x has **no more than about α other keys** sharing the same bucket. If a bucket is a linearly scanned list and we do not know the position within the bucket, finding x will require examining at most roughly:

\[
\boxed{\mathbb{E}[\text{successful lookup cost}]=O(1+\alpha)}
\]

in a model where computing the hash, checking equality, and scanning each candidate all cost O(1).

**What this does not mean:** that any specific chosen h produces exactly α collisions or that every lookup checks at most α candidates.

### 10.2. Unsuccessful Lookup

For a query key q **not in S**, fixed in advance and independent of the choice of h, the number of entries in q's bucket is:

\[
C_q=\sum_{y\in S} [h(q)=h(y)].
\]

Because every y differs from q:

\[
\mathbb{E}[C_q]\le\frac{n}{m}=\alpha.
\]

Hence an unsuccessful lookup has expected cost **O(1 + α)**, including the initial hashing/bucket access time.

If q is chosen **after observing** h or depends on previous answers through an adaptive mechanism, a different analysis is needed; you cannot automatically reuse the inequality for fixed key pairs.

## 11. Why Must the Load Factor Be Controlled?

If m is fixed while n grows continuously, then:

\[
\alpha=\frac{n}{m}
\]

also grows. The \(O(1+\alpha)\) guarantee is no longer equivalent to O(1) in n when \(\alpha\) is unbounded.

| n | m | α = n/m | Observation |
| ---: | ---: | ---: | --- |
| 100 | 128 | 0.78125 | Fewer than one key per bucket, on average |
| 1000 | 128 | 7.8125 | Many more candidates if the table is not grown |
| 1000 | 2048 | 0.48828125 | Uses more buckets but reduces expected candidates |

A common strategy is to increase the number of buckets when \(\alpha\) exceeds a chosen threshold. If m is kept proportional to n, \(\alpha=O(1)\) and each lookup achieves:

\[
\mathbb{E}[T_{\text{lookup}}]=O(1).
\]

**This result is still an expectation**, not a worst-case bound for each individual lookup. A resize/rehash event may have to read and redistribute many entries, taking O(n) work.

### 11.1. Re-selecting from the Family When Changing the Bucket Count

In the construction of Section 6, m is a parameter of the hash function. When m changes to a new m, the bucket formula also changes. We can:

1. Keep a and b, change m per policy, and **redistribute all entries**; or
2. Choose a new pair a, b and new m, then **redistribute all entries**.

If a new random function is chosen, all stored entries must be placed into buckets according to the **new h** before lookups begin using the new h. This is a **rehash** operation, not merely reassigning variables a and b.

**Note on probabilistic arguments over time:** If decisions on resizing, choosing keys, or when to rehash are made based on collisions observed under the current h, you cannot casually treat the entire process as one experiment with a fixed key set independent of all function choices. Dynamic analysis must specify how keys are chosen and rehashed. Correctness invariants remain mandatory at all times.

### 11.2. Space Cost

Separate chaining uses:

- **O(m)** space for m buckets or list heads.
- **O(n)** space for n entries and links/metadata.

Total space is typically analyzed as **O(m + n)**, excluding the payloads of keys and values. Keeping \(\alpha\) small via a very large m can reduce collisions at the cost of empty bucket memory. This is a trade-off that should be measured.

## 12. Universal Hashing and Pairwise Independence

In the hashing literature, the terms **universal**, **2-universal**, **strongly universal**, and **pairwise independent** are sometimes used with varying conventions. To avoid ambiguity, this lesson defines them explicitly:

- **Universal:** for all x ≠ y, the **collision** probability is at most \(1/m\).
- **Pairwise independent with uniform output on B:** for all x ≠ y and all pairs u, v in B,

\[
\Pr[h(x)=u\ \land\ h(y)=v]=\frac{1}{m^2}.
\]

Pairwise independence is **stronger** than universality. If two hash values are uniformly random and independent over m buckets, then:

\[
\Pr[h(x)=h(y)]
=\sum_{u\in B}\Pr[h(x)=u,h(y)=u]
=m\cdot\frac{1}{m^2}
=\frac{1}{m}.
\]

Conversely, a family whose collision probability does not exceed 1/m is **not required** to have uniformly independent distributions over output pairs.

### 12.1. Example of a Pairwise Independent Family over a Finite Field

Consider outputs directly in \(\mathbb{F}_p\), meaning **m = p**. This time choose:

\[
a,b\in\{0,1,\ldots,p-1\}
\]

**uniformly and independently**, allowing **a = 0**, and define:

\[
g_{a,b}(x)=(ax+b)\bmod p.
\]

For two distinct x ≠ y, the system of equations:

\[
ax+b=u,\qquad ay+b=v
\quad(\bmod p)
\]

has **a unique solution (a, b)** for every output pair u, v, **even when u = v**. Since we choose uniformly from \(p^2\) parameter pairs:

\[
\Pr[g(x)=u,\ g(y)=v]=\frac{1}{p^2}.
\]

Therefore this family g is **pairwise independent**, and the collision probability for two distinct keys is \(1/p\).

### 12.2. Why Does the a = 0 Part Matter?

For g, when a = 0, every key produces the same output b, so a single function choice can cause mass collisions. That event happens with probability **1/p** for a. It is accounted for in the probabilistic analysis of the whole family.

If we **forbid a = 0** and use m = p, the mapping \(ax+b\bmod p\) is a permutation: two distinct keys **never collide**. Then the family satisfies universality, yet is **not** pairwise independent on \(\mathbb{F}_p\), because equal output pairs have probability 0 rather than \(1/p^2\).

This is a clear counterexample to the false claim **"universal is equivalent to pairwise independent"**.

### 12.3. Caution When Compressing from p Values Down to m Buckets

Starting from a pairwise independent family g over p values, if we additionally take **mod m** with \(m<p\), two output values after compression are **not necessarily uniform over m buckets**, because residue classes may have different sizes.

For instance, with p = 11 and m = 5, the residue classes have sizes 3, 2, 2, 2, 2; the collision probability of **two independent uniform outputs on 0..10** after mod 5 is:

\[
\frac{3^2+4\cdot2^2}{11^2}
=\frac{25}{121}
>\frac{1}{5}.
\]

So one must not claim that **any pairwise independent family over p values, after mod m, is automatically universal at threshold 1/m**. For the family with a ≠ 0 in Section 6, we provided a **separate proof** for the collision bound after mod m.

## 13. A Family with Random Parameters Can Still Be Non-Universal

Simply adding the word "random" to a formula is not enough. Consider:

\[
h_b(x)=(x+b)\bmod m,
\]

with b chosen uniformly at random from 0 to m − 1.

Pick x = 1 and y = m + 1. Regardless of what b is:

\[
h_b(1)=h_b(m+1).
\]

Two distinct keys **collide with probability 1**. If m > 1 then \(1>1/m\), violating the universal definition.

**Conclusion:** Randomizing solely by adding an offset modulo m **does not break** congruence classes that already collide.

### 13.1. Three Examples to Classify

| Design | Is It Randomized? | Does It Have the Universal Guarantee as Defined? |
| --- | --- | --- |
| h(x) = x mod m | No | Not a universal selection family over a large integer universe |
| h_b(x) = (x+b) mod m | Has parameter b | No, on a domain containing x and x+m |
| Affine family modulo p, then modulo m, with a ≠ 0 and valid key domain | Has a, b | Yes, by the proof in Section 7 |
| A specific cryptographic hash function | May use a secret key | Not automatically equivalent to the same universal definition; check its specific structure and guarantees |

**Do not treat a few nicely spread hash tests as a proof of universality.** The property requires bounding the probability **for every pair of distinct keys** in the declared universe.

## 14. Keys That Are Not Small Integers: Valid Encoding Is Required

The affine example in Section 6 uses the domain \(U=\{0,\ldots,p-1\}\). In practice, keys may be:

- Unicode SKU strings.
- Pairs `(tenant_id, product_id)`.
- File paths.
- Network addresses or binary keys.
- Integers larger than p.

You must not merely convert a string into a number **using an arbitrary pre-hash** and assume universality still holds for distinct strings.

### 14.1. One-to-One Encoding and Pre-existing Collisions

Suppose there is an encoding function \(E:K\to\{0,\ldots,p-1\}\) that is **one-to-one** across the entire key universe K. We can use:

\[
h(k)=h_{a,b}(E(k)).
\]

If k1 ≠ k2, then E(k1) ≠ E(k2), so the universal proof of the affine family still applies.

But if two distinct keys **share the same code E**, they collide under **every** choice of a, b. Therefore, a many-to-one mapping does not preserve the \(1/m\) bound over all of K.

A practical way to use the affine model is when the application already has **unique integer IDs** within the p range, and hashes those IDs. If arbitrary strings must be mapped to unique IDs, managing that mapping has overhead and must guarantee uniqueness via another structure or system.

### 14.2. Multi-Field Keys

If records are distinguished by the pair **(tenant_id, item_id)**, you must not omit `tenant_id` when constructing the identifier if two tenants are allowed to have the same `item_id`. You can use a tuple encoding with explicit field boundaries and valid mapping, or directly choose a hash family suitable for tuples.

Concatenating strings without field lengths:

~~~text
("ab", "c") -> "abc"
("a", "bc") -> "abc"
~~~

already creates a collision **before** entering the hash function. Randomizing the function in a later step cannot recover lost field boundaries.

### 14.3. Polynomial Hashing for Strings: Another Direction

For byte strings of maximum length L, we can represent a string as a polynomial over the field \(\mathbb{F}_p\), then **randomly choose an evaluation point a**:

\[
P_a(s)
=c_0+c_1a+c_2a^2+\cdots+c_La^L\pmod p.
\]

The coefficients \(c_i\) encode the length and each byte in a way that ensures **two distinct strings yield two distinct polynomials** over the field (for example, p sufficiently large, a dedicated length coefficient, and a fixed encoding rule). For two distinct polynomials of degree at most L, their difference is a nonzero polynomial and has **at most L roots** over the field:

\[
\Pr_a[P_a(s)=P_a(t)]\le\frac{L}{p}.
\]

This is a type of **randomized collision guarantee**, though it **does not automatically equal the 1/m threshold** of universal hashing when we subsequently compress into m buckets. Choosing the formula, string encoding, maximum length, and compression step requires a complete proof suited to the application.

**Key takeaway:** Universality is a property of **an entire function family over a defined key universe**, not a label you can attach to any formula that adds a random seed.

## 15. Cost of Computing the Hash Function and Arithmetic Bounds

The O(1) proofs for computing \(h_{a,b}(x)\) typically assume the **word-RAM model**: x, a, b, and modular operations are small enough to be handled in a constant number of machine steps.

In Python, integers have arbitrary precision. The formula remains mathematically correct for large integers if p is prime and the domain is checked, but the cost of modular multiplication/division on numbers with very many bits is not automatically O(1).

In C/C++ or Java, **overflow** must be controlled when computing `a*x+b`:

- If p fits in 32 bits, multiplying two numbers near p can exceed **32 bits**; a sufficiently wide intermediate type is needed.
- If p is very large near the 64-bit limit, even a 64-bit type may not suffice; safe modular multiplication or multi-precision integers are required.
- Do not rely on C++ signed integer overflow to emulate modulo p; undefined behavior must never be assumed safe.
- If negative keys are accepted, remainder normalization must be explicitly defined; examples in this lesson **forbid negative keys** to stay strictly within \([0,p)\).

### 15.1. C++: Illustration Choosing p Small Enough for uint64_t

~~~cpp
#include <cassert>
#include <cstdint>
#include <stdexcept>

struct UniversalHash {
    std::uint64_t p;
    std::uint64_t m;
    std::uint64_t a;
    std::uint64_t b;

    std::uint64_t operator()(std::uint64_t x) const {
        if (x >= p || m == 0 || m > p || a == 0 || a >= p || b >= p) {
            throw std::invalid_argument("invalid hash domain/params");
        }
        // Extra precondition: a*x+b must fit in uint64_t.
        return ((a * x + b) % p) % m;
    }
};

int main() {
    UniversalHash h{11, 5, 3, 2};
    assert(h(1) == 0);
    assert(h(2) == 3);
    assert(h(3) == 0);
}
~~~

In the small example p = 11, multiplication does not overflow. In a general implementation for large p, **multiplication/overflow must be guarded** before applying the formula; checking `x < p` in code is **not enough** to prevent overflow.

This example does not yet include a random selector for a and b, as its purpose is merely to illustrate bucket computation on unsigned integers. When choosing a and b randomly in C++, they must be drawn uniformly over the appropriate ranges using a proper random number generator.

## 16. Equality/Hash Consistency Remains a Mandatory Invariant

Suppose two objects a and b are considered the same logical key (for example, normalized SKU codes). The hash table has randomly chosen a universal function h. For looking up a using b to succeed, we still need:

\[
a=b\quad\Longrightarrow\quad h(a)=h(b).
\]

If two equal objects are encoded into integers that yield two different IDs, and then passed through an affine universal function, the results may land in two different buckets. **Universality across two distinct IDs cannot fix a broken logical key definition.**

One design approach:

1. Define a **canonical key form** that is business-invariant.
2. Pass the canonical form through an encoding/representation in the valid domain, ensuring equal keys yield the same representation.
3. Choose one function from the hash family once upon table initialization.
4. Use the same function and equality rule for insert/lookup/delete.
5. Do not mutate fields participating in key identity while the key remains in the table.

If the function/seed must change, entries must be **rehashed**. If a key's identity itself must change, it must be **deleted and re-inserted** or updated according to a specified procedure.

## 17. Python: Chaining Hash Table Using the Selected Family

To see the connection between hash function selection and container operations, let us write a minimal hash table for **distinct integer keys in 0 to p − 1**. Each bucket is a list of **(key, value)** pairs. We use the function from Section 8.

~~~python
class UniversalChainingMap:
    def __init__(self, p, bucket_count, a=None, b=None):
        self._hasher = ModularUniversalHash(p, bucket_count, a, b)
        self._buckets = [[] for _ in range(bucket_count)]
        self._size = 0

    def __len__(self):
        return self._size

    def put(self, key, value):
        """True if new key inserted; False if existing key updated."""
        bucket = self._buckets[self._hasher(key)]
        for entry in bucket:
            if entry[0] == key:
                entry[1] = value
                return False
        bucket.append([key, value])
        self._size += 1
        return True

    def get(self, key):
        bucket = self._buckets[self._hasher(key)]
        for saved_key, value in bucket:
            if saved_key == key:
                return value
        raise KeyError(key)

    def remove(self, key):
        bucket = self._buckets[self._hasher(key)]
        for index, (saved_key, value) in enumerate(bucket):
            if saved_key == key:
                bucket.pop(index)
                self._size -= 1
                return value
        raise KeyError(key)

    def bucket_lengths(self):
        return [len(bucket) for bucket in self._buckets]

    def reseed_and_rehash(self, new_bucket_count=None):
        """Choose a new seed and reorganize all entries."""
        p = self._hasher.p
        m = (self._hasher.m if new_bucket_count is None
             else new_bucket_count)
        new_hasher = ModularUniversalHash(p, m)
        new_buckets = [[] for _ in range(m)]

        for old_bucket in self._buckets:
            for key, value in old_bucket:
                new_buckets[new_hasher(key)].append([key, value])

        # Publish the new structure only after construction completes.
        self._hasher = new_hasher
        self._buckets = new_buckets


table = UniversalChainingMap(p=11, bucket_count=5, a=3, b=2)
assert table.put(1, "one")
assert table.put(3, "three")  # 1 and 3 share a bucket.
assert table.put(2, "two")
assert table.get(1) == "one"
assert table.get(3) == "three"
assert len(table) == 3

assert not table.put(3, "THREE")  # Updates key 3 properly.
assert table.get(3) == "THREE"
assert len(table) == 3
assert table.remove(1) == "one"
assert len(table) == 2

table.reseed_and_rehash(new_bucket_count=7)
assert table.get(2) == "two"
assert table.get(3) == "THREE"
assert sum(table.bucket_lengths()) == len(table)
~~~

### 17.1. Important Invariants

1. **A logical key has at most one entry** under key equality.
2. Every entry (k, v) resides in bucket **h(k)** under the **table's current function**.
3. **size** equals the total number of entries across all buckets.
4. When `put` encounters an existing key, it only updates the value and **does not increment size**.
5. When `remove` succeeds, the entry disappears and **size decreases by 1**.
6. On rehash, every entry is routed according to the **new function**, preserving keys and values.

The `reseed_and_rehash` method builds a new bucket structure before swapping the parameters, thereby avoiding a state where the active function changes while most entries still sit at their old locations. In a multithreaded system, **synchronization** is also needed so other operations do not observe an intermediate state.

### 17.2. Why This Illustration Is Not a Production Container

- No **multithreaded synchronization**.
- Does not automatically grow bucket count by load factor.
- Does not handle complex rollback when callers or values raise unexpected exceptions.
- Uses Python lists and objects, giving much larger memory overhead than a low-level optimized hash table.
- Restricts keys to **integers 0..p − 1**; does not accept strings or arbitrary large integers.
- Lacks stable iterator APIs, concurrent access rules, seed protection, persistence, or system-wide resource limits.

The goal is to clarify **the mechanism of choosing a function once and reusing it**, not to replace Python's optimized **dict** or **set**.

## 18. Reseeding, Resizing, and Independence of the New Choice

Suppose a table uses an old h and m = 8. When changing to m = 16 or picking a new seed, a key k may move buckets even though **k has not changed**:

~~~text
Before:
    h_old(k) = 2
    bucket 2 holds (k, value)

New m or seed chosen:
    h_new(k) = 11

Right:
    move (k, value) to bucket 11

Wrong:
    only change variable h_old -> h_new
    while leaving entry in bucket 2
~~~

### 18.1. Sources of Rehashing

| Situation | Action Needed | Reason |
| --- | --- | --- |
| Increasing buckets to lower α | Redistribute entries | Bucket index depends on m |
| Changing parameters a, b | Redistribute entries | Active hash function has changed |
| Changing key canonicalization rules | Requires migration/duplicate evaluation, then index rebuild | May have changed **identity semantics** |
| Only changing the value of an immutable key | No rehash needed | Key's hash/equality did not change |
| Deleting an entry | Update the bucket holding the key | No need to reseed the entire table |

When choosing a new seed **independently** from the same universal family with a fixed key set, the probabilistic guarantee applies anew to the new seed. However, you must not assume that a "keep retrying until it looks good" strategy yields a **uniform distribution over the family**; the accept/reject rule alters the distribution of the chosen function.

This does not mean a quality-checking seed-selection strategy is **always wrong**. It can be reasonable, but it needs a **new probabilistic analysis** rather than automatically citing the definition proved for uniform selection.

### 18.2. What If Bucket Indices Need to Stay Stable?

A hash bucket index is an **internal implementation detail of the container**, and should not be used as a long-term persisted ID or sent across systems assuming it will not change. During a rehash, indices can change.

If an application needs **durable identifiers**, store the canonical key or business ID. If you need **stable partitioning across multiple machines**, that is a distributed systems problem with its own contract, where techniques like consistent hashing or rendezvous hashing may apply and membership changes must be analyzed; that is not the goal of universal hashing for a single in-RAM table.

## 19. When Do Experiments Help, and When Is a Proof Required?

There are two ways to observe behavior:

1. **Theoretical proof:** verifies the collision probability bound for every pair of keys in the domain; this is the source of the universal guarantee.
2. **Empirical measurement:** runs representative key sets and tracks bucket distributions and timings. This helps evaluate overhead and operational quality, but does not prove universality.

### 19.1. Statistics to Record

- Entry count **n** and bucket count **m**.
- Load factor **α = n/m**.
- Maximum bucket length, average bucket length, and distribution of buckets with 0, 1, 2, ... entries.
- Empirical average/expected number of key comparisons for successful and unsuccessful lookups.
- Table build time, hash computation time, rehash cost, and bucket memory.
- Error or timeout rates in the application across structured input patterns.

### 19.2. Reproducible Tests and Random Selection

In regression tests, you can **fix a and b** as in the p = 11, m = 5 example to always get deterministic results. Correctness tests should include heavy collision cases.

In statistical tests, you can draw many independent seeds and measure outcomes, but:

- Do not infer universality from a few thousand trials.
- Do not re-invoke the seed selector **for every lookup**.
- Do not compare timings across tables with different entry counts and load factors without stating them.
- Do not treat one lucky collision-free run as a guarantee for all data.

### 19.3. An Experiment You Can Run Yourself

Choose a fixed key set **S** in 0..p − 1 with bucket count m smaller than p. Repeat many times: draw fresh a, b, record the maximum bucket length and the number of collisions. Compare against the fixed function `x mod m` on a structured key set, such as keys sharing the same remainder modulo m.

The most informative result is **the distribution of collision counts across many seeds**, not a single measurement. Clearly state the constraints: whether the key set is independent of the seed, whether the bucket count stays constant, and whether each trial rebuilds the table properly.

## 20. How Does Universal Hashing Differ from Cryptographic Hashing?

Universal hashing is a mathematical concept about **collision probability over the choice of a function**. Cryptographic hash functions are designed to resist attacks such as finding preimages or collisions under a published security model. The two groups can relate in real-world engineering, yet are **not equivalent**.

| Question | Universal Hashing | Cryptographic Hash / Keyed Hash |
| --- | --- | --- |
| Typical guarantee | For a fixed pair of distinct keys, collision probability over choice of h is at most 1/m | Depends on algorithm and security model: collision resistance, pseudorandomness, MAC, etc. |
| Where is the randomness? | Choosing h from a family | May have a secret key/nonce; there are also unkeyed hashes |
| Must the seed be kept secret? | Not needed for the argument with fixed keys independent of h | Many designs resisting adaptive adversaries rely on a secret key |
| Does it stop an adversary who knows h from causing collisions? | **Not automatically guaranteed** | Requires an algorithm proven/evaluated against that attack model |
| Suitable for passwords or digital signatures? | No, not merely for being universal | Must use dedicated algorithms and appropriate protocols |

### 20.1. What If an Adversary Can Choose Keys Adaptively?

Suppose an adversary sees a, b, m of the affine function. Since the key universe may be larger than the bucket count, the adversary can find distinct keys sharing a bucket by trial or deduction. The universal definition for pairs **fixed before choosing the seed** does not prevent this.

In applications exposed to **untrusted** data, such as servers processing many client-supplied keys, use **library hash maps hardened appropriately for the environment**, or **keyed hash functions** and evaluated DoS mitigations, rather than assuming a simple affine formula provides full protection.

### 20.2. Do Not Mix Up the Two Goals

- **Academic goal of this lesson:** prove collision probability over function choice and expected entries per bucket.
- **Production security goal:** resist adaptive attacks, seed probing, CPU/memory exhaustion, rate-limit requests, and sanitize untrusted inputs.

A real system may need **both modes of thinking**, but a \(1/m\) statement does not automatically guarantee all security properties.

## 21. Comparing Hash Table Variants in Design

| Option | Strengths | Limitations to Consider |
| --- | --- | --- |
| Simple fixed hash function, e.g., mod m | Easy to implement and fast to compute | Can interact poorly with patterned keys |
| **Universal hashing**, randomly chosen h | Bounded collision probability for fixed key pairs; supports expected-case analysis | Does not eliminate worst cases; requires seed, key domain, and proof |
| Standard library hash map | Complete API, CPU/memory optimized, handles collisions and resizing | Exact guarantees depend on runtime; do not guess internal algorithms |
| Separate chaining | Easy to model expectation via entries per bucket | Node/link overhead, scattered memory accesses |
| Open addressing | Can use contiguous slot arrays, good locality | Probing/load factor analysis is subtler; deletions and tombstones need handling |
| Balanced search tree | O(log n) lookup and updates under tree guarantees | Requires comparator and structural overhead |
| Sorted array | O(log n) binary search, cache-friendly iteration | Middle insertions/deletions typically cost O(n) |

### 21.1. Choosing a Strategy by Requirement

**If you need normal fast lookups:** prefer the language's standard hash map. Universal hashing matters mainly when **studying, proving, or designing specialized hash structures**.

**If inputs have collision-prone structure:** examine key distribution, seeded hash choices, and load limits; do not merely increase m blindly.

**If strict worst-case time guarantees are required:** the expected O(1) of universal hashing does not replace the worst-case O(log n) guarantee of balanced trees, or specialized structures with stronger bounds.

**If ordering is needed:** an ordinary hash map does not define ascending key order just because the hash formula looks mathematically neat. Use an ordered map, BST, or separate ordered index.

**If scale is large and memory is sensitive:** measure bucket overhead, node overhead, load factor, locality, and hash computation cost before choosing.

## 22. Common Misconceptions

### 22.1. "Choosing a random function eliminates collisions"

False. A chosen function can still have many collisions. Universality only bounds **the collision probability of each fixed pair** under random function selection.

### 22.2. "Picking a new function on every lookup makes it even more random"

False regarding hash table mechanics. Inserts and lookups must use **the same routing rule**. Changing the function requires rehashing every entry.

### 22.3. "The input data looks random, so I am using universal hashing"

False. Universal hashing is a property of **a function family** and the distribution from which functions are chosen, not randomness of the data.

### 22.4. "Any function with a random seed is automatically universal"

False. The offset family \(h_b(x)=(x+b)\bmod m\) is not universal over a domain containing two distinct numbers with the same remainder modulo m.

### 22.5. "Universal is equivalent to pairwise independent"

Not under our definitions. Pairwise independence with uniform outputs over m buckets implies universality; the converse does not hold.

### 22.6. "Universality gives O(1) worst-case lookup"

False. Under an unlucky choice of h, a bucket can still contain many entries. The conclusion is **expected O(1 + α)** for chaining under appropriate assumptions.

### 22.7. "All distinct keys must have distinct hashes"

False. If \(|U|>m\), every mapping from U to m buckets must have collisions by the pigeonhole principle.

### 22.8. "We can pass any string through a default hash and treat it as a number in Fp"

Insufficient. If the pre-processing step merges two distinct keys, the overall collision probability becomes 1 for that pair. You must design and prove over the **full real key domain**.

### 22.9. "Allowing a = 0 in the affine family still satisfies the proven family"

Incorrect for **the proof of the a ≠ 0 family** compressed mod m. Allowing a = 0 changes collision probabilities and can exceed 1/m after compression; distinguish the universal affine family with a ≠ 0 from the pairwise independent family over p buckets that permits a = 0.

### 22.10. "Universal hashing solves all security issues by itself"

False. Guarantees for fixed pairs do not automatically stop an adversary who can observe the seed and pick keys adaptively. Use structures/libraries suited to the threat model.

## 23. Mini Project: Function Selector and Collision Statistics

**Context:** You are tasked with building an educational tool comparing **a fixed hash h(x) = x mod m** against **a function randomly chosen from a universal family**. Users supply a set of integer IDs in the range 0..p − 1 and choose m buckets.

### 23.1. Functional Requirements

1. Validate that p is prime (using a verified list of primes or adding a primality check; do not assume the class in Section 8 does this automatically).
2. Ensure m is valid, all IDs lie in range, and deduplicate logical keys before measuring.
3. With the same set S and m, build the bucket distribution of the fixed function.
4. Randomly pick a, b per the family in Section 6, rebuild the table, and record the distribution.
5. Repeat across many independent seeds, collecting **maximum bucket size** and **collision pair count** each run.
6. Allow fixing a, b to **reproduce test cases**; do not re-draw seeds per key.
7. Include successful and unsuccessful lookup modes; count key comparisons, not just wall-clock time.

### 23.2. Measuring the Number of Collision Pairs

If bucket j contains \(t_j\) keys, the number of **unordered pairs** in that bucket is:

\[
\binom{t_j}{2}=\frac{t_j(t_j-1)}{2}.
\]

Total colliding pairs:

\[
C=\sum_{j=0}^{m-1}\frac{t_j(t_j-1)}{2}.
\]

~~~python
def collision_pairs(bucket_lengths):
    return sum(length * (length - 1) // 2
               for length in bucket_lengths)

assert collision_pairs([3, 0, 2]) == 4
# Bucket of length 3 has 3 pairs; bucket of length 2 has 1 pair.
~~~

### 23.3. Expected Number of Collision Pairs

With **n fixed distinct keys** and a universal family:

\[
\mathbb{E}[C]
\le \binom{n}{2}\cdot\frac{1}{m}.
\]

Because every distinct pair of keys has collision probability at most 1/m, apply linearity of expectation over all pairs. This conclusion **does not require collision events to be independent**.

### 23.4. Key Sets to Test

- S consisting of **n consecutive keys**.
- S consisting of keys with the **same remainder modulo m** (adversarial input for fixed modulo hashing).
- S consisting of n distinct keys spaced widely within 0..p − 1.
- S with n near m and n larger than m; observe load factor effects.
- S with exactly **one element**, where no collisions are possible under any function.

**Avoid this pitfall:** If you deliberately pick a set S **depending on a newly drawn random h**, and then apply the fixed-key bound, the experiment has changed its assumption. To compare across seeds, **keep S identical across trials**.

### 23.5. Mini Project Completion Criteria

A strong solution distinguishes: **probabilistic guarantees from proofs**, **observed metrics from several runs**, and **the worst case of a specific function**. The tool must preserve key identities, report the seed and bucket count clearly, never treat equal hashes as equal keys, and verify all entries after rehashing.

## 24. Practice Exercises and Hints

### Exercise 1 — Stating the Definition

Given m = 20, a student says: "A universal function must ensure every pair of distinct keys gets distinct hashes with at least 95% probability."

**Question:** Is this statement acceptable? What conditions are missing?

**Hint:** Numerically, collision at most 1/20 means no collision at least 95%. However, it must specify that this probability is **over choosing h uniformly at random from the entire family**, for **a pair of distinct keys fixed in advance**, not a probability for a single fixed function or for inputs chosen adaptively after seeing h.

### Exercise 2 — Computing Buckets for the Affine Family

Choose p = 11, m = 5, a = 3, b = 2. Compute h(x) for x = 0, 1, 3, 7. Which two keys in this group collide?

**Hint:** Applying both modulo steps: h(0) = 2, h(1) = 0, h(3) = 0, h(7) = 1. Keys 1 and 3 collide.

### Exercise 3 — Detecting a Domain Violation

An application uses p = 11 yet accepts keys 1 and 12, computing h(x) via the affine formula modulo 11 then modulo m = 5.

**Question:** What is the collision probability of these two keys? Does this contradict the theorem?

**Hint:** It is 1, because 1 and 12 have the same remainder modulo 11. There is no contradiction: the theorem applies only when two keys are **distinct within the range 0..p − 1**.

### Exercise 4 — Counting Collision Pairs

A table has bucket lengths `[4, 1, 0, 3, 2]`. How many unordered pairs of keys collide?

**Hint:** \(\binom42+\binom12+\binom02+\binom32+\binom22=6+0+0+3+1=10\).

### Exercise 5 — Successful Lookup Cost

Separate chaining holds n = 400 distinct keys in m = 200 buckets. The key set is fixed before choosing a universal h. Give an upper bound on the expected **number of other keys** sharing the bucket with a key x and the expected lookup cost.

**Hint:** \(\mathbb{E}[C_x]\le399/200<2\). Expected lookup cost is O(1 + α), with α = 2; this holds only assuming per-key hash/equality cost is constant.

### Exercise 6 — Linearity of Expectation

When proving \(\mathbb{E}[C_x]\le(n-1)/m\), do we need to prove that the collision indicator variables for all pairs are mutually independent?

**Hint:** No. Linearity of expectation holds **without independence**, and universality already provides the probability bound for each individual pair.

### Exercise 7 — Counterexample to a Random Seed

A developer chooses b randomly and uses \(h_b(x)=(x+b)\bmod 8\). Find two distinct keys that always collide for every b.

**Hint:** x = 1 and y = 9; their difference is divisible by 8, so the collision probability is 1.

### Exercise 8 — Distinguishing Two Affine Families

Family A chooses a from 1..p − 1 and b from 0..p − 1; family B chooses both a and b from 0..p − 1. Before compressing mod m, with outputs in \(\mathbb{F}_p\):

**Question:** Which family can produce two equal outputs for two distinct keys? Which family is pairwise independent? Why?

**Hint:** Family A never produces equal outputs when x ≠ y over \(\mathbb{F}_p\), so it is not pairwise independent; family B includes a = 0 and produces uniform output pairs over all \(p^2\) possibilities, so it is pairwise independent.

### Exercise 9 — Does the Final Modulo Preserve the Stronger Property?

Given p = 11, m = 5, a family yields two **independent, uniform** outputs on 0..10, then takes mod 5.

**Question:** What is the collision probability after compression, and is it at most 1/5?

**Hint:** The classes have sizes 3, 2, 2, 2, 2. The probability \(25/121\) exceeds 1/5. Do not mechanically apply pre-compression guarantees.

### Exercise 10 — Changing Seed Without Rehashing

A table already holds 100 keys stored under h1. A programmer updates the seed to use h2 without redistributing entries.

**Question:** Which invariants are broken? What is the right fix?

**Hint:** An entry k may no longer be in bucket h2(k). You must rebuild buckets under h2 for **all entries** before publishing h2 as the active function.

### Exercise 11 — Changing Value vs. Changing Key

A map stores ProductKey → inventory. After insertion, inventory changes and one product changes its SKU code.

**Question:** Which case requires rehashing or delete–reinsert? Why?

**Hint:** Changing inventory does not change the key, only updates the value. Changing the SKU alters the identity, requiring a key-update workflow that ensures the new equality/hash and handles key collisions/duplicates.

### Exercise 12 — String Keys and Non-Injective Mapping

An application converts a string to an integer by summing its character codes, then applies the affine family we studied.

**Question:** Can we conclude the family is universal over **all strings**? Give a counterexample.

**Hint:** No. Two strings with swapped characters such as `"ab"` and `"ba"` have the same sum, and thus hash identically under every seed. You need an appropriate encoding and a proof over the full string universe.

### Exercise 13 — Guarantees Against an Adaptive Adversary

A server publishes a, b, p, m to all clients. One client repeatedly tests keys and keeps keys that land in the same bucket.

**Question:** Does the 1/m collision bound for fixed key pairs guarantee the server will not be overloaded?

**Hint:** No. The client selects keys **after observing h**; this is no longer an experiment with a fixed key pair independent of the random choice.

### Exercise 14 — Worst-Case vs. Expected Time

A chaining table with universal hashing has α = 0.7 and n = 100,000. Can we claim every lookup always takes O(1)? Which structure is worth considering if a worst-case bound in n is needed?

**Hint:** No; a single draw of h can still create a long bucket. Balanced search trees provide an O(log n) worst-case guarantee under their structural preconditions.

### Exercise 15 — Empirical Statistics

Write a program drawing 500 independent seeds from the same family, with the same set of 100 keys and m = 128. Compute the maximum bucket length and total collision pairs in each run.

**Question:** If the average matches theory, what can we conclude? Does it prove the family is universal?

**Hint:** That is empirical evidence on the chosen sample; **it is not a proof for every key pair across the entire universe**. You need a mathematical proof or an exhaustive check of the family on a small finite universe.

## 25. Design Checklist and Summary

Before selecting or building a hash family for a table:

1. **Key universe:** What is the actual set U? Are arbitrary integers being confused with 0..p − 1?
2. **Equality:** Do two equal logical keys yield the same representation for hashing?
3. **Function family:** Are the exact set of functions and selection distribution stated?
4. **Proof:** Is \(\Pr[h(x)=h(y)]\le1/m\) bounded for **every** pair x ≠ y?
5. **Parameters:** Is p prime, m valid, and a ≠ 0 in families requiring it?
6. **Lifecycle:** Is h chosen once and kept stable across insert, lookup, and delete?
7. **Changing function:** When changing seed or m, are all entries reorganized?
8. **Key set:** Is expectation analyzed over a fixed key set independent of h, or over adaptive inputs?
9. **Collisions:** Does the table check equality and handle distinct keys in the same bucket properly?
10. **Load factor:** Is n/m kept reasonable so expected O(1 + α) remains useful?
11. **Arithmetic:** Are modular multiplication and addition overflow-safe and suited to machine word size?
12. **Strings/tuples:** If there is a pre-encoding step, is it proven not to break the guarantee on the key universe?
13. **Security:** Can an adversary observe the seed and pick adaptive keys; is a keyed hash or hardened library needed?
14. **Measurement:** Have you compared against a standard hash map, recording bucket distributions, collisions, and memory across multiple seeds?
15. **Required guarantee:** Does the application need **expected** performance or a **worst-case bound** per operation?

### Key Takeaways

- **Universal hashing randomizes the selection of a function from a family**, rather than returning random hash values on each call.
- For any **pre-determined distinct keys x ≠ y**, a universal family guarantees:

\[
\boxed{\Pr_{h\sim\mathcal H}[h(x)=h(y)]\le1/m.}
\]

- The family \(h_{a,b}(x)=((ax+b)\bmod p)\bmod m\), with **p prime**, **x in 0..p − 1**, **1 ≤ a < p**, **0 ≤ b < p**, and uniform random choices of a, b, is a concrete construction achieving this guarantee.
- With **separate chaining**, fixed keys independent of h, and constant-cost word operations, the expected number of colliding candidates is close to **α = n/m**, and lookups take **expected O(1 + α)**.
- **Pairwise independence** is stronger than the universal collision condition; output compression must not be applied without a proof.
- Correctness requirements for **equality, immutable keys, collision handling, and rehashing** must still be upheld even when choosing a well-proven function family.
- Guarantees for fixed key sets do not automatically defend against **adaptive adversaries** or replace security evaluations.

**Conclusion:** Universal hashing provides a mathematically grounded approach to structured keys and the collision risk of a single fixed hash function: **design a suitable family, pick one function at random, keep it stable, and analyze expectation over that choice**. This technique exemplifies combining **structural invariants, probability, and complexity analysis** to select and evaluate a hash table variant. It does not eliminate every worst case, but it enables us to state clearly what is guaranteed, under what conditions, and what further testing and measurement are needed in production.
