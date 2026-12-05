# Pigeonhole principle viewed through set cardinalities

The pigeonhole principle states a simple fact about quantities: if `n+1` objects are distributed into `n` compartments, at least one compartment must contain two or more objects. The deeper meaning of the principle lies in the relationship between the cardinalities of two sets. When a finite set has more elements than the target set, it is impossible to assign each source element to a distinct target element. Any assignment must have at least two inputs sharing one output.

Viewing the principle through functions and cardinalities helps us recognize it in many computer science problems: hash collisions, data grouping, identifier limits, task distribution, and proving the existence of two elements sharing the same property. This is an existence-proof tool: we do not necessarily have to point out exactly which two objects collide, yet we can prove with certainty that such a pair must exist.

## 1. Cardinality of finite sets

The cardinality of a finite set `A`, denoted `|A|`, is the number of distinct elements in that set. Example:

\[
A=\{a,b,c\}\quad\Rightarrow\quad |A|=3.
\]

Two finite sets have the same cardinality if each element of one set can be paired with exactly one element of the other without leaving any element out. That pairing is a bijection.

For finite sets:

- If `|A| = |B|`, there exists a bijection between `A` and `B`.
- If `|A| ≤ |B|`, there exists an injection from `A` into `B`.
- If `|A| > |B|`, no injection exists from `A` into `B`.

The last statement is the foundation of the pigeonhole principle. A source set with more elements than the target set cannot assign each source element to a separate target.

## 2. Basic statement of the pigeonhole principle

If `n+1` objects are placed into `n` compartments, then at least one compartment contains at least two objects.

It can be written in terms of cardinality:

\[
|A|=n+1,\quad |B|=n,
\]

and if each object in `A` is assigned to a compartment in `B` by a function `f:A→B`, then there exist two distinct elements `a₁,a₂∈A` such that:

\[
a_1\ne a_2\quad\text{and}\quad f(a_1)=f(a_2).
\]

In other words, the function `f` cannot be injective.

**Intuitive example:** there are 13 people and 12 months in a year. Assign each person to their birth month. Because there are more people than months, there must be at least two people born in the same month. The principle guarantees the existence of that pair of people without needing to know specific birthdates.

The principle does not say that all objects must pile into one compartment, nor does it tell which compartment contains the most. It only guarantees that at least one compartment receives two or more objects.

## 3. Proof via the relationship between two cardinalities

Suppose there are `n+1` objects and `n` compartments. Each object is placed into exactly one compartment. We want to prove there are at least two objects in the same compartment.

Suppose to the contrary that each compartment contains at most one object. Then the total number of objects across all `n` compartments does not exceed:

\[
1+1+\cdots+1=n.
\]

Yet initially there are `n+1` objects. We obtain a contradiction. Therefore, there must be at least one compartment containing at least two objects.

This can be expressed using functions. Let `A` be the set of objects, `B` be the set of compartments, and `f:A→B` assign each object to the compartment containing it. If no two objects share a compartment, `f` must be injective. But `|A|>|B|`, so no such injection can exist. Hence `f` is not injective, meaning there exist `a₁≠a₂` such that `f(a₁)=f(a₂)`.

This proof shows that the pigeonhole principle is essentially a consequence of the definition of injectivity and the cardinality relation between two finite sets.

## 4. Generalized version: distributing many objects into many compartments

Suppose `N` objects are distributed into `k` compartments, with `k>0`. Then at least one compartment contains no fewer than:

\[
\boxed{\left\lceil\frac{N}{k}\right\rceil}
\]

objects.

This is the generalized pigeonhole principle. The ceiling symbol appears because the number of objects in each compartment is an integer; if the average is not an integer, one compartment must reach at least the next integer.

**Proof:** suppose every compartment contains fewer than `⌈N/k⌉` objects. Because the counts are integers, each compartment contains at most `⌈N/k⌉ - 1`. The total number of objects therefore does not exceed:

\[
k\left(\left\lceil\frac Nk\right\rceil-1\right)<N,
\]

contradicting the fact that `N` objects were distributed. Therefore at least one compartment contains at least `⌈N/k⌉` objects.

For example, distribute 23 tasks across 5 servers. At least one server receives:

\[
\left\lceil\frac{23}{5}\right\rceil=5
\]

tasks.

### Capacity-bound form

A very useful equivalent statement is: if each compartment contains at most `r` objects, the total number of objects does not exceed `kr`. Therefore, if:

\[
N>kr,
\]

then there must be at least one compartment containing `r+1` or more objects.

For example, if 8 rooms are each allowed to hold at most 4 people, then 33 people cannot be placed into the rooms while respecting the limit. Since `33 > 8×4`, at least one room must have more than 4 people if all 33 people are placed into the 8 rooms.

## 5. Viewing the principle through a function from source to target

In many problems, a “compartment” is not a physical container but a classification value. We can model the process by a function:

\[
f:A\rightarrow B,
\]

where:

- `A` is the set of objects to classify.
- `B` is the set of labels, groups, or possible values.
- `f(a)` indicates which group object `a` belongs to.

If `A` and `B` are finite and `|A|>|B|`, then `f` cannot be injective. Therefore, there are at least two different objects with the same function value.

The following statements are equivalent in the context of finite sets:

- There are more inputs than possible output values.
- One cannot assign a different value to each input.
- The function is not injective.
- There is at least one collision: two distinct inputs have the same output.

This is why the pigeonhole principle arises naturally in problems involving functions, encoding, and data classification.

### Distinguishing from surjectivity

Injectivity states that two different inputs cannot have the same output. Surjectivity states that every element of the codomain is mapped to by at least one input.

For finite sets:

- If `|A|>|B|`, there is no injective function from `A` to `B`.
- If `|A|<|B|`, there is no surjective function from `A` to `B`.
- If `|A|=|B|`, a function from `A` to `B` is injective if and only if it is surjective.

Note: the pigeonhole principle guarantees that a specific function is not injective when the domain has larger cardinality than the codomain. It does not say that every function from a smaller set to a larger set is surjective; that is impossible for finite sets of smaller cardinality.

## 6. Example: collisions in hash functions

Suppose a hash table has 1,000 buckets, indexed from 0 to 999. If we pass 1,001 distinct keys into a hash function mapping each key to a bucket, then by the pigeonhole principle, at least two keys must have the same bucket index.

Model:

\[
f:\text{Keys}\rightarrow\{0,1,\ldots,999\}.
\]

If `|Keys|=1001`, while the bucket set has 1,000 elements, then there exist `k₁≠k₂` such that:

\[
f(k_1)=f(k_2).
\]

That is a *hash collision*. A collision does not necessarily mean the two keys are equal; it only means two different keys are mapped to the same bucket.

```java
import java.util.ArrayList;
import java.util.List;

public class HashBucketExample {
    public static void main(String[] args) {
        int bucketCount = 1_000;
        List<Integer>[] buckets = new List[bucketCount];

        for (int i = 0; i < bucketCount; i++) {
            buckets[i] = new ArrayList<>();
        }

        // 1,001 distinct keys are mapped into 1,000 buckets.
        for (int key = 0; key <= 1_000; key++) {
            int bucket = Math.floorMod(Integer.hashCode(key), bucketCount);
            buckets[bucket].add(key);
        }

        for (int i = 0; i < bucketCount; i++) {
            if (buckets[i].size() >= 2) {
                System.out.println("Collision in bucket " + i + ": " + buckets[i]);
            }
        }
    }
}
```

The example uses `Integer.hashCode` and `floorMod` to illustrate mapping keys into buckets. The conclusion that a collision exists does not depend on the choice of specific hash function: any function mapping 1,001 distinct keys into 1,000 buckets must have a collision.

In real implementations, hash table data structures must handle collisions, such as via chaining (each bucket holds a list) or open addressing (probing for another slot according to a rule). The pigeonhole principle tells us that collisions cannot be completely avoided when the number of keys exceeds the number of buckets; good design focuses on controlling collision cost and distribution.

## 7. Example: two numbers with the same remainder

Given any `n+1` integers. Consider the remainder of each number when divided by `n`. There are only `n` possible remainders:

\[
0,1,2,\ldots,n-1.
\]

Treat each remainder as a compartment and each integer as an object. There are `n+1` numbers but only `n` remainders, so there exist two numbers distinct by position, say `a` and `b`, that have the same remainder when divided by `n`.

Therefore:

\[
a\equiv b\pmod n
\quad\Rightarrow\quad
n\mid(a-b).
\]

Hence, among any `n+1` integers, there is always a pair whose difference is divisible by `n`. If the two numerical values are also different, the difference is a nonzero multiple of `n`.

For example, consider 6 integers and take remainders modulo 5. Since there are only 5 remainders, at least two numbers have the same remainder. If the numbers are `2, 7, 11, 18, 22, 27`, the pair `2` and `7` both leave remainder 2 when divided by 5; their difference `7-2=5` is divisible by 5.

This is a common existence-proof technique in number theory and discrete mathematics: classify objects by remainder, color, or a finite property.

## 8. Example: number of people and birth months

There are 12 months in a year. If a group has 13 people, assign each person to their corresponding birth month. Since 13 is greater than 12, at least two people are born in the same month.

If there are 25 people and 12 months, the generalized version tells us at least one month has:

\[
\left\lceil\frac{25}{12}\right\rceil=3
\]

people born in that month.

This is a deterministic guarantee, not a probabilistic conclusion. With 12 people, we cannot conclude with certainty that two people share a month; all 12 people could still be born in 12 different months. The probability of matching months is a different question, requiring a probability model.

## 9. Graph example: two vertices with the same degree

In a simple undirected graph with `n ≥ 2` vertices, the degree of each vertex is an integer from 0 to `n-1`. However, a graph cannot simultaneously have a vertex of degree 0 and a vertex of degree `n-1`: a vertex of degree `n-1` is connected to all other vertices, so a vertex of degree 0 cannot exist.

Therefore, the degree values that can appear lie in one of two sets:

\[
\{0,1,\ldots,n-2\}
\quad\text{or}\quad
\{1,2,\ldots,n-1\}.
\]

Each set has `n-1` possible values, yet the graph has `n` vertices. By the pigeonhole principle, at least two vertices have the same degree.

This example shows that sometimes one must prove that the actual number of compartments is smaller than the apparent range of values. If we only count `n` values from 0 to `n-1`, we do not yet have enough basis to conclude two vertices have the same degree. Ruling out the simultaneous occurrence of the two extreme values is what produces `n-1` compartments.

## 10. How to construct a proof using the pigeonhole principle

When wanting to prove that two objects must share a property, follow these steps:

1. **Identify the set of objects:** which elements are being classified?
2. **Choose the classification property:** which group is each object assigned to, e.g., birth month, remainder, bucket, color, or degree?
3. **Identify the set of groups:** list all possible values of the property.
4. **Count both cardinalities:** compute the number of objects and the number of groups; if needed, prove certain values cannot occur to reduce the number of groups.
5. **Compare:** if the number of objects exceeds the number of groups, apply the pigeonhole principle.
6. **Interpret the conclusion:** translate having two objects in the same group into the conclusion of the problem.

Choosing the grouping is the most important step. A grouping that is too broad may not yield enough cardinality difference; an appropriate grouping will expose the collision to be proved.

## 11. Limitations and cases requiring care

### There must be a well-defined assignment

To apply the principle, each object must be assigned to one compartment. If an object could belong to multiple groups, one must choose a specific assignment rule or model it with an appropriate relation. One cannot merely say “there are many objects and few groups” without specifying how objects are classified.

### Possible values must be counted accurately

If there are 100 objects belonging to 100 possible groups, the basic principle does not yet guarantee a collision. If there are 101 objects and 100 groups, a collision is guaranteed. Sometimes one must prove some groups cannot occur in order to reduce the number of compartments.

### Do not infer that two objects are equal

The conclusion is that two different objects have the same label or belong to the same group. In the hash function problem, two keys can be different yet share the same bucket. In the birth month example, two different people share the same birth month. Do not confuse “same classification value” with “same object.”

### Distinguish deterministic existence guarantee from probability

The pigeonhole principle is a deterministic conclusion based on counts. It does not need to assume objects are randomly distributed. Probability problems ask how likely a configuration is to occur; the pigeonhole principle proves a duplicate configuration is forced to occur when the count exceeds the limit.

## 12. When quantities are infinite

The basic principle is usually stated for finitely many objects and finitely many compartments. It can be partially extended when the number of objects is infinite while the number of compartments is finite: if an infinite set is partitioned into finitely many compartments, at least one compartment must contain infinitely many objects. If every compartment were finite, a union of finitely many finite sets would be finite, contradicting that the set of objects is infinite.

The situation with infinitely many compartments requires more care. One can pair each natural number with its own compartment numbered by that very number:

\[
f:\mathbb{N}\rightarrow\mathbb{N},\qquad f(n)=n.
\]

Then there are infinitely many objects and infinitely many compartments, yet no compartment contains two objects. Both sets have countable cardinality and the function above is a bijection.

Therefore, for infinite sets, the core question remains the cardinality relationship. If `|A|>|B|` in the sense of cardinality and there is a mapping `f:A→B`, that mapping cannot be injective. But one cannot rely merely on “both are infinite” to conclude there is a collision; one must compare their cardinalities.

## 13. Self-check

1. There are 31 objects distributed into 30 groups. What minimum conclusion is guaranteed?
2. There are 100 tasks distributed across 9 servers. At least how many tasks does at least one server receive?
3. Can a function mapping 51 distinct keys into 50 buckets be injective? Why?
4. If `|A|<|B|` and `f:A→B`, what cannot happen with `f` if the sets are finite?
5. Among any 11 integers, prove there exist two numbers with the same remainder when divided by 10.
6. Why must two vertices have the same degree in a simple undirected graph with `n` vertices?
7. If there are infinitely many objects and finitely many compartments, what can be concluded? Why does that argument not apply directly when there are infinitely many compartments?
8. Does a hash collision mean two keys are equal? Explain.

**Suggested answers:**

1. At least one group contains 2 or more objects.
2. At least `⌈100/9⌉ = 12` tasks.
3. No. Because the number of keys exceeds the number of buckets, every mapping has at least two different keys sharing a bucket.
4. `f` cannot be surjective, because the codomain has more elements than the domain.
5. There are only 10 remainders from 0 to 9 yet 11 numbers; two numbers must share the same remainder.
6. Degrees can range from 0 to `n-1`, but degree 0 and degree `n-1` cannot appear simultaneously; hence there are at most `n-1` degree values for `n` vertices.
7. At least one compartment contains infinitely many objects. If the number of compartments is infinite, each object can be paired with its own compartment like the identity map on `ℕ`.
8. No. Two distinct keys can be mapped to the same bucket; that is precisely a collision.

## Conclusion

The pigeonhole principle is a direct consequence of cardinality relations: for two finite sets `A` and `B`, if `|A|>|B|` then every function `f:A→B` is non-injective, so there exist two distinct inputs with the same output. The generalized version tells us that when distributing `N` objects into `k` compartments, some compartment contains at least `⌈N/k⌉` objects. By choosing an appropriate classification property, we can prove hash collisions, two numbers with the same remainder, two vertices of the same degree, or a load bound in a system. For infinite sets, one must compare cardinalities rather than relying merely on both sides being infinite.