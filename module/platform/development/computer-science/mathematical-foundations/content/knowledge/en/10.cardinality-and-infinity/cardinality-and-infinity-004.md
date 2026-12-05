# Countability of integers and rational numbers

An infinite set is not necessarily “larger” than another infinite set in the way we usually picture when counting finite elements. For example, the set of integers contains all natural numbers plus negative numbers, yet we can still list all integers in an order such that each number appears exactly once. The same is true for rational numbers, even though between any two rational numbers there are always infinitely many other rational numbers.

The concept of **countability** describes sets whose elements can be paired with a natural number in a one-to-one and exhaustive manner. This lesson belongs to the **Cardinality and Infinity** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, where we use set structures and mappings to compare the sizes of infinite sets, reason about data spaces, and understand the difference between the quantity of elements and how elements are distributed.

After this lesson, you can:

- Define finite sets, countable sets, and countably infinite sets.
- Explain why the set of integers `ℤ` is countable using a duplicate-free enumeration.
- Construct an enumeration of the rational numbers `ℚ` using reduced fractions along finite diagonals.
- Prove that each rational number appears once and only once in the constructed enumeration.
- Understand why `ℤ` and `ℚ` have the same cardinality as the set of natural numbers despite their different representations.
- Distinguish countability from the density of a number set on the number line.

## 1. Cardinality and the concept of countability

Two sets A and B have the **same cardinality** if there exists a bijection between them. A bijection is a function that is both injective (two different inputs give two different outputs) and surjective (every element of the target set is reached).

We write:

\[
|A|=|B|
\]

when A and B have the same cardinality. For finite sets, this corresponds to the two sets having the same number of elements. For infinite sets, we still use bijections to compare sizes.

Let:

\[
\mathbb{N}_0=\{0,1,2,3,\ldots\}.
\]

A set A is called **countably infinite** if there exists a bijection:

\[
f:\mathbb{N}_0\to A.
\]

That means the elements of A can be listed as an infinite sequence:

\[
a_0,a_1,a_2,\ldots
\]

in which each element of A appears exactly once.

In many texts, the word **countable** is used in a sense that includes both finite sets and countably infinite sets. Under this convention:

- Finite sets are countable.
- Countably infinite sets have a bijection with `ℕ₀`.
- Uncountable sets are sets that are not finite and have no bijection with `ℕ₀`.

Some texts use “countable” only for the countably infinite case. When reading a text, check the convention; in this lesson, “countably infinite” always refers to the case having a bijection with `ℕ₀`.

### Enumeration and bijection

An infinite list is not automatically a valid enumeration. To prove that A is countably infinite, one must ensure:

1. **No omission:** each element of A appears at some position.
2. **No duplication:** no two distinct positions contain the same element.

These two conditions are precisely the surjectivity and injectivity of the function from `ℕ₀` to A. If one only proves that each element appears at least once, the list might still repeat elements. If the list has no duplicates yet misses an element, it has not enumerated all of A.

## 2. The set of integers is countably infinite

The set of natural numbers `ℕ₀={0,1,2,...}` can obviously be listed in ascending order. The set of integers:

\[
\mathbb{Z}=\{\ldots,-3,-2,-1,0,1,2,3,\ldots\}
\]

has both negative and positive numbers. If we list integers in ascending order, we cannot start from a smallest integer because there is no smallest integer. We need to alternate positive and negative numbers.

One way to enumerate them is:

\[
0,1,-1,2,-2,3,-3,4,-4,\ldots
\]

Each step adds a pair of opposite numbers. This enumeration covers all of `ℤ` without duplicates.

### Constructing an explicit bijection

Define the function `f:ℕ₀→ℤ` as follows:

\[
f(n)=
\begin{cases}
0,&n=0,\\
\dfrac{n+1}{2},&n\text{ odd},\\
-\dfrac{n}{2},&n>0\text{ even}.
\end{cases}
\]

The first few values:

| n | f(n) |
|---:|---:|
| 0 | 0 |
| 1 | 1 |
| 2 | -1 |
| 3 | 2 |
| 4 | -2 |
| 5 | 3 |
| 6 | -3 |
| 7 | 4 |

We prove f is a bijection.

**Injectivity:** `f(0)=0` occurs only at n=0. For positive odd n, f(n) is a positive integer; for positive even n, f(n) is a negative integer. The two output groups cannot overlap. Within the odd n group, if `f(n₁)=f(n₂)` then `(n₁+1)/2=(n₂+1)/2`, which implies `n₁=n₂`. Within the even n group, if `−n₁/2=−n₂/2` then `n₁=n₂`. Thus f is injective.

**Surjectivity:** take an arbitrary integer z.

- If `z=0`, choose `n=0`.
- If `z>0`, choose `n=2z−1`, which is odd. Then `f(n)=((2z−1)+1)/2=z`.
- If `z<0`, choose `n=−2z`, which is positive even. Then `f(n)=−(−2z)/2=z`.

Every integer has an element in `ℕ₀` mapped to it, so f is surjective. Therefore:

\[
\boxed{|\mathbb{Z}|=|\mathbb{N}_0|.}
\]

The set of integers is countably infinite, even though it contains both a negative half and a positive half.

## 3. Why are rational numbers harder to enumerate?

The set of rational numbers is:

\[
\mathbb{Q}=\left\{\frac{p}{q}\;\middle|\;p,q\in\mathbb{Z},\ q\ne0\right\}.
\]

We can choose q to be positive by flipping the signs of both numerator and denominator if necessary. One rational number has many ways of being written:

\[
\frac12=\frac24=\frac36=\frac{-1}{-2}.
\]

If we list all pairs of numerator and denominator without normalizing, the same rational number will appear multiple times. To obtain a duplicate-free list, we use reduced fractions with positive denominators.

Each positive rational number has a unique representation:

\[
\frac pq,\qquad p,q\in\mathbb{Z}_{>0},\qquad \gcd(p,q)=1.
\]

The condition `gcd(p,q)=1` means the numerator and denominator are coprime. This is the reduced fraction form, and the denominator is chosen positive to eliminate duplicates from sign flipping.

Negative rational numbers are uniquely represented in the form `−p/q` with p, q positive and coprime. The number 0 appears only once, with the canonical representation `0/1`.

## 4. Enumerating positive rational numbers along diagonals

We consider pairs of positive integers `(p,q)`, where p is the numerator and q is the denominator. Each pair represents the fraction `p/q`. Order the pairs by increasing sum `p+q`; for the same sum, order by increasing p. Keep only coprime pairs.

We obtain finite diagonals:

| Sum p+q | Coprime pairs (p,q) | Corresponding fractions |
|---:|---|---|
| 2 | (1,1) | 1 |
| 3 | (1,2), (2,1) | 1/2, 2 |
| 4 | (1,3), (3,1) | 1/3, 3 |
| 5 | (1,4), (2,3), (3,2), (4,1) | 1/4, 2/3, 3/2, 4 |
| 6 | (1,5), (5,1) | 1/5, 5 |

At sum 4, the pair `(2,2)` is discarded because `gcd(2,2)=2`, so `2/2` is not a reduced representation. Similarly, pairs like `(2,4)` are discarded because they represent a fraction already present in reduced form `1/2`.

The diagonals continue infinitely. Each diagonal has only finitely many pairs because for a fixed sum s, p only takes integer values from 1 to s−1 and `q=s−p`.

### Why does this enumeration not miss any positive rational number?

Take any positive rational number r. Write r in reduced form:

\[
r=\frac pq,\qquad p,q\ge1,\qquad\gcd(p,q)=1.
\]

Set `s=p+q`. Since p and q are both positive integers, s is a finite integer greater than or equal to 2. The pair `(p,q)` will appear on the diagonal with sum s. Since `gcd(p,q)=1`, that pair is not discarded. Therefore r appears in the list.

### Why does this enumeration not repeat any positive rational number?

Each fraction included in the list is in reduced form and has a positive denominator. If two pairs `(p,q)` and `(a,b)` represent the same rational number:

\[
\frac pq=\frac ab,
\]

and both pairs are coprime positive integers, the uniqueness of reduced fractions gives `p=a` and `q=b`. Therefore the two pairs cannot be two different pairs. Each positive rational number appears only once.

We have constructed an infinite duplicate-free list covering all of `ℚ_{>0}`. Therefore the set of positive rational numbers is countably infinite.

## 5. Enumerating all rational numbers

Call the sequence of positive rational numbers just constructed:

\[
r_1,r_2,r_3,\ldots
\]

We form a sequence covering 0, positive rational numbers, and negative rational numbers by alternating each positive number with its opposite:

\[
0,r_1,-r_1,r_2,-r_2,r_3,-r_3,\ldots
\]

For example, the first few elements can be:

\[
0,1,-1,\frac12,-\frac12,2,-2,\frac13,-\frac13,3,-3,\ldots
\]

The order of positive fractions here is the chosen diagonal order, not ascending order by numerical value. That does not affect countability; an enumeration only needs to cover each element exactly once.

### Proof of coverage and no repetition

**Coverage:** every rational number x belongs to exactly one of three cases:

- `x=0`, appearing at the first element.
- `x>0`, appearing in the sequence `r₁,r₂,...` because the diagonal enumeration covers every positive rational number.
- `x<0`, in which case `−x>0` appears at some position `rₖ`; its opposite `−rₖ=x` is placed right after it.

**No repetition:** 0 appears only once. Positive numbers do not repeat because each reduced fraction appears exactly once. Negative numbers also do not repeat because negation is a one-to-one transformation. A positive number cannot equal a negative number, and no number other than 0 can equal 0.

Therefore we have a bijection between `ℕ₀` and `ℚ`:

\[
\boxed{|\mathbb{Q}|=|\mathbb{N}_0|.}
\]

The set of rational numbers is countably infinite.

## 6. Another perspective: Cartesian product of two countable sets

Each rational number can be represented by a pair of integers `(p,q)` with `q≠0`. This suggests considering the product `ℤ×(ℤ\{0})`.

If A and B are two countably infinite sets, the Cartesian product `A×B` is also countably infinite. For `ℕ₀×ℕ₀`, we can list pairs along diagonals:

\[
(0,0),
(0,1),(1,0),
(0,2),(1,1),(2,0),
(0,3),(1,2),(2,1),(3,0),\ldots
\]

Each diagonal `i+j=s` has finitely many pairs. When traversing diagonals in increasing order of s, every pair of natural numbers appears.

Since `ℤ` is countable and `ℤ\{0}` is also countable, the pairs `(p,q)` with nonzero q can be enumerated. The set of rational numbers is the image of this set of pairs under the mapping:

\[
\varphi(p,q)=\frac pq.
\]

The image of a countable set under a function is also countable or finite, because we can take the list of inputs and map each element to an output; if outputs repeat, discard the duplicates. Thus `ℚ` is countable.

This argument is concise, while the enumeration using reduced fractions in the earlier sections also clearly shows how to avoid duplicates and construct an explicit bijection.

## 7. Why is the countability of rational numbers remarkable?

A surprising fact is that rational numbers lie densely on the number line yet are still countable. These two properties concern two different aspects.

- **Countable:** all elements can be listed in a sequence indexed by natural numbers.
- **Dense in ℝ:** between any two distinct real numbers there is always at least one rational number.

In fact, between any two real numbers `a<b` there are infinitely many rational numbers. We can see the existence of a rational number by choosing a positive integer n large enough so that `n(b−a)>1`. Choose the integer m to be the smallest integer greater than `na`; then:

\[
na<m\le na+1<nb.
\]

Dividing by positive n:

\[
a<\frac mn<b.
\]

Thus there is a rational number between a and b. By continuing to subdivide the interval or choosing larger denominators, we can find infinitely many rational numbers in that interval.

Therefore, being able to find rational numbers in every small interval does not mean the set of rational numbers is uncountable. “Dense” describes the relative position of elements; “countable” describes how elements are paired with natural numbers.

## 8. Comparing integers and rational numbers

We have proved that both sets have a bijection with `ℕ₀`:

\[
|\mathbb{Z}|=|\mathbb{N}_0|,
\qquad
|\mathbb{Q}|=|\mathbb{N}_0|.
\]

By transitivity of having the same cardinality:

\[
\boxed{|\mathbb{Z}|=|\mathbb{Q}|.}
\]

Therefore, the set of integers and the set of rational numbers have the same countably infinite cardinality.

This result does not mean the two sets are equal. We have `ℤ⊊ℚ` because every integer is a rational number (`n=n/1`), yet there exist rational numbers that are not integers, such as `1/2`. Two different sets can still have the same infinite cardinality.

This is an important difference compared to finite sets. For finite sets, a proper subset always has fewer elements than the original set. For infinite sets, a set can have the same cardinality as a proper subset of itself. For example, the mapping:

\[
f:\mathbb{N}_0\to\{2,4,6,8,\ldots\},\qquad f(n)=2n+2
\]

is a bijection. Thus the set of positive even numbers has the same cardinality as `ℕ₀`, even though it is a proper subset of `ℕ₀`.

## 9. Algorithm for enumerating rational numbers

The diagonal idea can be turned into an algorithm that generates the sequence of positive rational numbers. We iterate the sum `s=p+q` in ascending order, then iterate p from 1 to s−1; set `q=s−p`. Only emit the fraction if p and q are coprime.

```text
enumeratePositiveRationals():
    for s = 2, 3, 4, ...:
        for p = 1 to s - 1:
            q = s - p
            if gcd(p, q) == 1:
                emit p / q
```

To enumerate all rational numbers, one can emit 0 first, then for each generated positive fraction, emit that fraction and its negative in turn:

```text
enumerateRationals():
    emit 0
    for r in enumeratePositiveRationals():
        emit r
        emit -r
```

This is an infinite enumeration algorithm: after finitely many steps, it only emits an initial prefix of the sequence. It does not terminate with a finite list because the set of rational numbers is infinite. However, every fixed rational number will appear after finitely many steps because its reduced fraction has a finite sum of numerator and denominator.

### Why does each element appear after finitely many steps?

For a positive rational number `p/q` already in reduced form, the sum `s=p+q` is a finite integer. The algorithm will complete the diagonals with sum less than s and then reach the pair `(p,q)` on diagonal s. Each diagonal has finitely many pairs, so that pair is processed after finitely many steps.

This is an important distinction between “having an enumeration rule” and “a finite-running program being able to print the entire set.” For a countably infinite set, there is no finite moment at which the algorithm has finished printing all elements.

## 10. Common mistakes

- **Only writing a list without proving coverage:** a few initial numbers are not enough to prove all elements appear.
- **Listing integers in ascending order:** one cannot start from a smallest integer because `ℤ` has no smallest number.
- **Listing all fractions without handling duplicates:** `1/2`, `2/4`, and `3/6` are the same rational number.
- **Not fixing the sign of the denominator:** the same number can be written with both numerator and denominator negated.
- **Forgetting 0:** when enumerating rational numbers, 0 must be added separately because it has no representation `p/q` with positive p.
- **Only enumerating positive rational numbers:** negative numbers must be added by taking negatives.
- **Confusing diagonal order with value order:** an enumerated sequence does not need to increase by numerical value.
- **Confusing dense with uncountable:** a set can be dense on the number line yet still be countable.
- **Assuming a proper subset always has smaller cardinality:** this property holds for finite sets, not in general for infinite sets.
- **Saying an infinite enumeration algorithm will terminate:** each element appears after finitely many steps, yet the overall process does not terminate in finitely many steps.

## 11. Procedure for proving a set is countable

When asked to prove a set A is countably infinite, consider this procedure:

1. **Choose the standard set:** usually `ℕ₀`, since this is the set of natural number indices.
2. **Construct an enumeration or mapping:** define a function from `ℕ₀` to A.
3. **Prove no repetition:** check injectivity, or prove two different positions cannot give the same element.
4. **Prove no omission:** take an arbitrary element of A and find an index mapped to it.
5. **Conclude bijection:** if both conditions hold, A has the same cardinality as `ℕ₀`.

If one only constructs an injective map from A into `ℕ₀`, one has proved A is no larger than a countable set and therefore A is finite or countable. If A is infinite, conclude A is countably infinite. If a bijection is constructed, the conclusion is more direct.

## 12. Self-check exercises

**Exercise 1 – Integer mapping.** Write the first six values of the function `f:ℕ₀→ℤ` in the lesson. For the integer `−8`, find the index n such that `f(n)=−8`. For the integer 11, find the corresponding index.

**Exercise 2 – Bijection proof.** Present separate proofs of injectivity and surjectivity for the integer enumeration mapping. Why are both properties needed?

**Exercise 3 – Reduced fractions.** Explain why the condition `gcd(p,q)=1` together with `q>0` gives each rational number a unique canonical representation. Give several different representations of `3/5` and its reduced form.

**Exercise 4 – Diagonals.** List all coprime pairs `(p,q)` on the diagonals `p+q=2`, `3`, `4`, `5` and write the corresponding fractions.

**Exercise 5 – Position of a rational number.** On which diagonal does `7/5` appear in the positive rational enumeration? How many coprime pairs are emitted before it? Determine its position in the sequence of positive rational numbers.

**Exercise 6 – Covering negative numbers.** Explain why if every positive rational number appears exactly once in the sequence `r₁,r₂,...`, then the sequence `0,r₁,−r₁,r₂,−r₂,...` covers every rational number exactly once.

**Exercise 7 – Countable and dense.** Explain in words the difference between “the set of rational numbers is countable” and “the set of rational numbers is dense in the real numbers.” Why do these two statements not contradict each other?

**Synthesis exercise:** A system needs to sequentially generate all positive ratios representable by fractions, then generate negative values and 0 to test a numerical processor. Design a generator based on reduced numerator/denominator pairs along diagonals; explain how to avoid duplicates, prove every rational ratio appears after finitely many steps, and show why the overall process cannot terminate with a finite list.

Both the integers and the rational numbers are countably infinite sets. The core of the proof does not lie in writing down the first few elements, but in constructing a numbering scheme that can continue indefinitely, without duplicates and without omissions. For integers, we alternate positive and negative numbers; for rational numbers, we normalize fractions and traverse pairs along finite diagonals.