# Pigeonhole principle and its generalized form

In the **Counting Principles** chapter, this lesson presents the pigeonhole principle: if more objects are distributed into fewer boxes than the number of objects, at least one box must contain two or more objects. The generalized form gives the minimum number of objects guaranteed to appear in a box when the total number of objects and the number of boxes are known. This is a very powerful existence proof tool: we can assert that a duplication or a sufficiently large group must appear without needing to identify its exact location.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds the mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it develops the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. The pigeonhole principle helps prove collisions in hash functions, data duplication, limits of finite encodings, and existence properties in algorithms.

After this lesson, learners can:

- State and apply the basic pigeonhole principle.
- Model objects and boxes using two finite sets.
- Use the generalized form to determine the minimum number of objects in at least one box.
- Prove results using averaging or proof by contradiction.
- Transform a duplication problem into a problem of distributing objects into classes.
- Apply the principle to remainders modulo, birthdays, finite arrays, and hash functions.
- Distinguish the certain conclusion of the principle from the probability of a collision occurring.
- Identify the necessary conditions to use the principle accurately.

## 1. Idea of the pigeonhole principle

Imagine there are 6 pigeons that need to be placed into 5 pigeonholes. Since there are only 5 pigeonholes, it is impossible for each pigeonhole to hold at most one pigeon. Therefore, there must be at least one pigeonhole containing two or more pigeons.

In counting problems, we substitute:

- **Pigeons:** the objects to be classified or distributed.
- **Pigeonholes:** the groups, categories, labels, or values to which each object is assigned.

The principle does not depend on the physical shape of a pigeonhole. A "pigeonhole" can be a day of the year, a remainder modulo, an output value of a hash function, or a slot in a storage table.

The key point is that the number of objects is greater than the number of groups. When each object is assigned to exactly one group, at least one group must receive more than one object.

## 2. Mathematical statement of the basic principle

**Pigeonhole principle (basic form):** if `n+1` objects are distributed into `n` boxes, then there is at least one box containing two or more objects.

It can be stated in terms of functions. Let `X` be the set of objects and `Y` be the set of boxes, with:

\[
|X|=n+1,\qquad |Y|=n.
\]

If each object `x∈X` is assigned to a box `f(x)∈Y`, then the function:

\[
f:X\to Y
\]

cannot be injective. Therefore, there exist two distinct objects `x₁≠x₂` such that:

\[
f(x_1)=f(x_2).
\]

In other words, at least two objects lie in the same box.

### Proof by contradiction

Suppose no box contains two objects. Then each box contains at most one object. With `n` boxes, the total number of objects that can be held does not exceed `n`, contradicting the fact that `n+1` objects must be held.

Thus, there must be at least one box containing two or more objects.

## 3. Generalized form: distributing `N` objects into `k` boxes

Suppose `N` objects are distributed into `k` boxes, where `N,k` are positive integers. Then there is at least one box containing no fewer than:

\[
\boxed{\left\lceil\frac Nk\right\rceil}
\]

objects. The notation `⌈x⌉` is the ceiling function, namely the smallest integer greater than or equal to `x`.

This is the **generalized pigeonhole principle**.

For example, distributing 25 students into 4 groups. We have:

\[
\left\lceil\frac{25}{4}\right\rceil
=\lceil6.25\rceil=7.
\]

Therefore, there is definitely at least one group with 7 or more students. We do not necessarily know which group, but the existence of such a group is guaranteed.

### Proof by contradiction

Suppose every box contains fewer than `⌈N/k⌉` objects. Since the number of objects in each box is an integer, each box contains at most:

\[
\left\lceil\frac Nk\right\rceil-1
\]

objects. The total number of objects then does not exceed:

\[
k\left(\left\lceil\frac Nk\right\rceil-1\right).
\]

Because `⌈N/k⌉−1 < N/k`, we have:

\[
k\left(\left\lceil\frac Nk\right\rceil-1\right)<N.
\]

This contradicts the fact that all `N` objects were distributed. Therefore, there is at least one box containing `⌈N/k⌉` or more objects.

## 4. Equivalent form using a threshold `r`

Another convenient way to state it is:

If more than `k(r−1)` objects are distributed into `k` boxes, then there is at least one box containing `r` or more objects.

Written in symbols:

\[
\boxed{N>k(r-1)\Rightarrow
\text{there is a box containing at least }r\text{ objects}.}
\]

Since quantities are integers, the condition is equivalent to:

\[
N\ge k(r-1)+1.
\]

Reason: if every box contains at most `r−1` objects, the total number of objects cannot exceed `k(r−1)`. Having more than that forces at least one box to reach `r`.

### Example: guaranteeing a group of at least 5 elements

To guarantee that one of 4 groups has at least 5 elements, we need:

\[
N>4(5-1)=16.
\]

Hence, at least 17 objects are needed. With 16 objects, it is still possible to distribute 4 elements evenly to each group, so a group of 5 elements is not yet guaranteed.

## 5. Most balanced distribution and the meaning of division with remainder

Write the Euclidean division:

\[
N=qk+s,\qquad 0\le s<k.
\]

If we distribute as evenly as possible, we have:

- `s` boxes containing `q+1` objects.
- The remaining `k−s` boxes containing `q` objects.

Therefore, the fullest box contains exactly:

\[
\left\lceil\frac Nk\right\rceil
=\begin{cases}
q,&s=0,\\
q+1,&s>0.
\end{cases}
\]

For example, 23 objects into 5 boxes: `23=4·5+3`. We can distribute 5 objects into each of 3 boxes and 4 objects into each of 2 boxes. The fullest box has 5 objects, which equals `⌈23/5⌉`.

The pigeonhole principle only guarantees the existence of a box reaching this lower bound. It does not claim that every distribution is balanced or that there is a specific number of boxes containing `q+1` objects.

## 6. How to identify "objects" and "boxes" in a problem

To apply the principle, the hardest step is often choosing the right two components:

1. **Objects:** the things being counted, such as people, integers, strings, data keys, or requests.
2. **Boxes:** the classes to which each object is assigned, such as birthdays, remainders, hash values, or state types.

We need a rule that assigns each object to exactly one box. If an object can belong to multiple boxes, define a unique classification rule or switch to an appropriate overlapping-set model.

A helpful question is: "If no two objects share a box, what is the maximum number of objects possible?" If the answer is smaller than the actual number of objects, the pigeonhole principle applies.

## 7. Example: matching birthdays

Suppose there are 367 people and consider calendar birthdays with at most 366 distinct days (including February 29). Treat each day as a box and each person as an object.

We have 367 people but only 366 possible days as birthdays. By the pigeonhole principle, at least two people share the same birthday.

If only non-leap years are considered, there are 365 days; then 366 people are already enough to guarantee two people share a birthday.

This is a **certain** conclusion, not a probabilistic statement. The principle does not say what the probability of a match is when the number of people is smaller than the number of days; it only gives a guaranteed threshold when the number of objects exceeds the number of boxes.

## 8. Example: two numbers with the same remainder modulo `n`

Given any `n+1` integers. When dividing each number by `n`, the remainder can only be one of `n` values:

\[
0,1,2,\ldots,n-1.
\]

Treat the `n+1` integers as objects and the `n` remainders as boxes. By the pigeonhole principle, there exist two numbers at different positions in the list with the same remainder modulo `n`.

Call those two numbers `a` and `b`. Then:

\[
a\equiv b\pmod n,
\]

so:

\[
n\mid(a-b).
\]

**Conclusion:** among any `n+1` integers, there are always two numbers whose difference is divisible by `n`.

For example, with any 6 integers and `n=5`, there are two numbers with the same remainder when divided by 5; their difference is divisible by 5.

## 9. Example: remainders and the difference between two elements of a sequence

Given a sequence of `n+1` integers:

\[
a_1,a_2,\ldots,a_{n+1}.
\]

By the remainder modulo `n` result, there are two indices `i≠j` such that:

\[
a_i\equiv a_j\pmod n.
\]

Therefore, the difference `aᵢ−aⱼ` is a multiple of `n`. This result can be used to prove the existence of two elements whose difference has a divisibility property, even when we do not know in advance where those two elements are located.

A common variant considers prefix sums modulo `n`. Set:

\[
s_0=0,\qquad s_j=a_1+\cdots+a_j\pmod n.
\]

If among `s₀,s₁,...,sₙ` there is a remainder equal to 0, then there exists a prefix whose sum is divisible by `n`. If no remainder is 0, there are `n` nonzero remainders but `n+1` prefix values; by the pigeonhole principle, two values are equal. Then the difference of those two prefix sums, namely the sum of a contiguous segment, is divisible by `n`.

Therefore, in every sequence of `n` integers, there always exists a nonempty contiguous segment whose sum is divisible by `n`.

## 10. Example: duplicate elements in an array

An array has `n+1` elements, each element being an integer in the set:

\[
\{1,2,\ldots,n\}.
\]

There are `n+1` positions but only `n` possible values that can appear. Treat positions as objects and values as boxes. By the pigeonhole principle, at least two positions hold the same value.

Therefore, the array definitely has a repeated element. This conclusion does not depend on whether the array is sorted or not.

If the values belong to a set of `k` elements and the array has `N` elements, the generalized form tells us that some value appears at least:

\[
\left\lceil\frac Nk\right\rceil
\]

times.

## 11. Applications in hash functions and finite spaces

A hash function maps input keys into a finite set of hash values:

\[
h:K\to H.
\]

If the key set `K` has more elements than the hash-value set `H`, that is:

\[
|K|>|H|,
\]

then `h` cannot be injective. There exist two distinct keys `x≠y` such that:

\[
h(x)=h(y).
\]

This is a **hash collision**. The conclusion does not depend on how the hash function is designed; it follows from the key domain being larger than the hash-value range.

If a hash function produces `b`-bit outputs, there are at most `2ᵇ` hash values. Therefore, any set of `2ᵇ+1` distinct keys must have at least one colliding pair.

This principle does not tell us whether finding a colliding pair is fast or hard. It only proves that such a pair exists. The speed of finding a collision depends on the structure of the hash function, how keys are chosen, and the search algorithm.

## 12. Applications in storage and finite identifiers

A system may use `b`-bit identifiers to distinguish records. Since there are only `2ᵇ` distinct bit strings, if the system needs to assign identifiers to more than `2ᵇ` objects, it cannot assign a unique identifier to all of them.

With `N` objects and `M` available identifiers, if `N>M`, at least one collision must occur. To guarantee unique identifiers, the system needs one of the following approaches:

- Increase the identifier space so there are at least `N` distinct identifiers.
- Use variable-length identifiers or a larger identifier space.
- Allow collision handling by checking and assigning another identifier.
- Combine the identifier with an additional domain or context if the actual identifier is a pair of values.

The pigeonhole principle gives a lower bound on the number of identifiers needed, while designing the identifier assignment mechanism is a separate engineering problem.

## 13. Infinite pigeonhole principle

A version for infinite sets states: if an infinite set is partitioned into finitely many groups, then at least one group must be infinite.

Suppose an infinite set `X` is divided into `k` subsets:

\[
X=A_1\cup A_2\cup\cdots\cup A_k.
\]

If every `Aᵢ` were finite, a union of finitely many finite sets would also be finite. This contradicts the fact that `X` is infinite. Therefore, at least one `Aᵢ` must be infinite.

For example, the set of natural numbers is divided into even numbers and odd numbers. Both groups are infinite. This version is useful when classifying infinitely many objects into a finite number of categories.

## 14. The pigeonhole principle is not a probability formula

The pigeonhole principle is a deterministic theorem: if the hypotheses about the number of objects, number of boxes, and assignment rule are satisfied, the conclusion must be true.

Meanwhile, probability problems ask for the likelihood of an event under a random model. For example, the birthday problem typically asks for the probability that at least two people share a birthday when a group has a certain number of people. That is a different question from "how many people are needed to guarantee a match?".

With 366 possible days, 366 people are not enough for the principle to guarantee a matching birthday; each person could still be born on a different day. But 367 people definitely have at least two people sharing a birthday. The probability of a match can be high even before the guaranteed threshold, but computing probabilities requires additional assumptions about the birthday distribution.

## 15. Common mistakes

| Mistake | Why it is wrong or insufficient? | How to fix |
|---|---|---|
| Failing to clearly identify objects and boxes | Unclear what is being distributed into which groups | Explicitly write the set of objects, set of boxes, and assignment rule |
| Using the principle when the number of objects is not greater than the number of boxes | Duplication is not yet guaranteed | Compare `N` and `k` accurately |
| Forgetting the ceiling function in the generalized form | The number of objects in a box must be an integer | Use `⌈N/k⌉` |
| Concluding every box has at least the average | The principle only guarantees one box meets the lower bound | Use the phrase "at least one box" |
| Confusing existence with probability | The principle does not describe a random distribution | Distinguish deterministic guarantees from probability |
| Counting labels when an object belongs to multiple labels | The model assigning one object to exactly one box no longer applies | Create mutually exclusive classes or model with a different set |
| Concluding the principle identifies the specific matching pair | The theorem only guarantees a collision exists, not its location | Use a search algorithm if specific objects must be found |
| Ignoring a function's finite codomain | May misjudge the possibility of injectivity | Compare the cardinalities of domain and codomain |

## 16. Procedure for applying the pigeonhole principle

When you need to prove that a duplication or a sufficiently large group must exist, follow these steps:

1. **Identify the objects:** list exactly what is being classified or distributed.
2. **Identify the boxes:** determine the possible groups, classes, labels, or values.
3. **Define the assignment:** ensure each object is assigned to one box by a clear rule.
4. **Count the quantities:** compute `N`, the number of objects, and `k`, the number of boxes.
5. **Choose the form of the principle:** use the basic form if proving two objects match; use `⌈N/k⌉` or threshold `r` if needing a count bound in one box.
6. **Write the existence conclusion:** indicate that some group must reach the bound, even if the specific group is unknown.
7. **Check the hypotheses:** ensure the boxes cover all possibilities and every object has a valid classification.
8. **Distinguish the conclusion:** state clearly that the theorem guarantees existence, and does not automatically provide a search algorithm or occurrence probability.

Before concluding, ask yourself:

- How many objects and how many boxes are there?
- Is each object assigned to exactly one box?
- Is the bound to be proved 2, `r`, or `⌈N/k⌉`?
- If we assume every box is smaller than the bound, what is the maximum total capacity?
- Can a contradiction be formed by comparing total capacity with `N`?
- Is the conclusion claiming more than what the principle guarantees?

## 17. Key takeaways

- If `n+1` objects are distributed into `n` boxes, at least one box contains two or more objects.
- If `N` objects are distributed into `k` boxes, at least one box contains `⌈N/k⌉` or more objects.
- If `N>k(r−1)`, at least one box contains `r` or more objects.
- The bound `⌈N/k⌉` is the guaranteed lower bound; the most balanced distribution can achieve this bound.
- The principle is often used to prove the existence of collisions, matching remainders, or sufficiently large groups.
- If a finite function's input domain is larger than its output codomain, the function cannot be injective.
- Infinite version: partitioning an infinite set into finitely many groups means at least one group is infinite.
- The pigeonhole principle is a deterministic conclusion, distinct from computing the probability of a duplication occurring.
