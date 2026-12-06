# Permutations, k-permutations, and combinations

When counting the number of ways to arrange or select objects, the first important step is to determine **whether order changes the outcome**. If all distinct objects are used and order matters, we count permutations. If `k` objects are selected from `n` objects and order matters, we count k-permutations. If we only care about the selected group and not the order, we count combinations.

These three concepts are fundamental tools of counting principles in discrete mathematics. They help calculate the number of passwords, assignment schedules, ways to choose groups, possible states of an algorithm, and the size of a search space. In the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module, accurately distinguishing permutations, k-permutations, and combinations helps model problems using sets, functions, and counting rules, thereby reasoning accurately about the number of cases to consider.

## 1. Two foundational counting rules

Before using factorial formulas, it is necessary to recognize two counting rules.

### Sum rule

If a task is performed according to one of mutually exclusive choices, where:

- The first way has `m` possibilities.
- The second way has `n` possibilities.

then the total number of possibilities is `m+n`.

For example, a classification code can start with one of 4 letter characters or one of 6 digit characters, and the two types of choices do not overlap. The number of ways to choose the first character is `4+6=10`.

### Product rule

If a process consists of multiple consecutive steps, and:

- Step 1 has `m₁` choices.
- For each choice in step 1, step 2 has `m₂` choices.
- ...
- Step `r` has `mᵣ` choices.

then the number of ordered outcomes is:

\[
\boxed{m_1m_2\cdots m_r.}
\]

For example, a 3-digit code, where each position can take one of 10 digits and repetition is allowed, has:

\[
10\cdot10\cdot10=10^3=1000
\]

codes.

Permutations and k-permutations arise when the choice steps no longer have the same number of possibilities because an object was already used in a previous step.

## 2. Factorials

For a non-negative integer `n`, the factorial is defined as:

\[
\boxed{n!=n(n-1)(n-2)\cdots2\cdot1,}
\]

with the convention:

\[
0!=1.
\]

For example:

\[
1!=1,\quad 3!=6,\quad 5!=120.
\]

The convention `0!=1` fits the interpretation that there is exactly one way to arrange the empty set: choosing no elements and creating no additional choices. It also keeps combinatorial formulas working consistently at the boundaries.

Some commonly used properties:

\[
n!=n(n-1)!,\qquad n\ge1,
\]

and for `0≤k≤n`:

\[
\frac{n!}{(n-k)!}=n(n-1)\cdots(n-k+1).
\]

Factorials grow very quickly. In implementation, one should not assume a standard integer type is large enough to hold `n!` for large `n`; arbitrary-precision integers or modulo arithmetic may be needed.

## 3. Permutations of n distinct objects

A **permutation** of `n` distinct objects is an arrangement of all `n` objects in order.

In the first position there are `n` choices. After choosing one object, the second position has `n-1` choices left. Continuing this way, the last position has only 1 choice left. By the product rule:

\[
\boxed{P(n)=n!}
\]

For example, 4 different books have:

\[
4!=4\cdot3\cdot2\cdot1=24
\]

ways to be arranged in a row.

For the set `A={A,B,C}`, the six permutations are:

\[
ABC,\ ACB,\ BAC,\ BCA,\ CAB,\ CBA.
\]

Each permutation uses every object exactly once. If only a subset of objects is selected, we use k-permutations or combinations.

## 4. k-permutations of n objects

A **`k`-permutation** of `n` distinct objects is a way of choosing `k` objects and arranging them in order. We use the notation:

\[
A_n^k\quad\text{or}\quad P(n,k).
\]

In the first position there are `n` choices; in the second position there are `n-1` left; ...; in the `k`-th position there are `n-k+1` left. Therefore:

\[
\begin{aligned}
A_n^k
&=n(n-1)\cdots(n-k+1)\\
&=\boxed{\frac{n!}{(n-k)!}},
\end{aligned}
\]

with `0≤k≤n`.

For example, from 5 candidates choose the first, second, and third place winners. The order of awards is meaningful, so the number of ways is:

\[
A_5^3=\frac{5!}{2!}=5\cdot4\cdot3=60.
\]

If we only choose 3 people for a group without distinguishing roles, these 60 ways are counting each group multiple times. In that case, combinations must be used.

### Boundary cases

- `A_n^0=1`: there is exactly one way to choose and arrange zero elements.
- `A_n^n=n!`: choosing and arranging all `n` objects is a permutation.
- If `k>n`, it is impossible to choose `k` distinct objects from `n` objects; the number of ways is 0.

## 5. k-combinations of n objects

A **`k`-combination** of `n` distinct objects is a group of `k` objects, where order does not matter. Notation:

\[
\binom nk\quad\text{or}\quad C_n^k.
\]

To derive the formula, first choose and arrange `k` objects, which has `A_n^k` ways. However, each group of `k` objects is counted `k!` times because `k` objects can be arranged in `k!` different orders while remaining the same group.

Therefore:

\[
\binom nk=\frac{A_n^k}{k!}
=\boxed{\frac{n!}{k!(n-k)!}},
\]

with `0≤k≤n`.

For example, choose 3 people from 5 people to form a committee, without distinguishing roles:

\[
\binom53=\frac{5!}{3!2!}=10.
\]

The group `{An, Binh, Chi}` is the same whether we list the names in the order An–Binh–Chi or Chi–An–Binh. Because order does not create a new group, k-permutations cannot be used directly.

## 6. Distinguishing permutations, k-permutations, and combinations

| Concept | How many chosen? | Are all `n` elements used? | Does order matter? | Formula |
|---|---:|---:|---:|---|
| Permutation | `n` | Yes | Yes | `n!` |
| `k`-permutation | `k` | Not necessarily | Yes | `n!/(n-k)!` |
| `k`-combination | `k` | Not necessarily | No | `n!/[k!(n-k)!]` |

A helpful set of questions when choosing a formula:

1. Are all objects used? If yes and order matters, it is a permutation.
2. Are only `k` objects used and does order matter? If yes, it is a k-permutation.
3. Do we only care about the chosen subset? If yes, it is a combination.

For example, with the letters `A,B,C` and choosing 2 letters:

- k-permutation: `AB` and `BA` are two different outcomes.
- Combination: `{A,B}` is only one outcome, regardless of order.

## 7. Relationship between k-permutations and combinations

From the formulas:

\[
A_n^k=\frac{n!}{(n-k)!}
\]

and:

\[
\binom nk=\frac{n!}{k!(n-k)!},
\]

we have:

\[
\boxed{A_n^k=\binom nk k!.}
\]

Interpretation: choose a group of `k` elements first, in `C(n,k)` ways; then arrange the `k` elements in the group, in `k!` ways. Every k-permutation is uniquely generated by this process.

This relationship is also a way to check whether a solution counts order twice. If a problem asks for a group and then assigns roles to all members, it can be counted by combinations multiplied by the number of ways to assign roles.

## 8. Symmetry property of combinations

We have:

\[
\boxed{\binom nk=\binom n{n-k}.}
\]

Proof from the formula:

\[
\binom n{n-k}
=\frac{n!}{(n-k)!k!}
=\binom nk.
\]

In meaning, choosing `k` elements to put into a group is equivalent to choosing `n-k` elements to leave outside the group. For example, choosing 2 people from 8 people has the same number of ways as choosing 6 people to be excluded from the group:

\[
\binom82=\binom86=28.
\]

Symmetry helps reduce the number of calculations when `k` is larger than `n/2` and serves as a way to check results.

## 9. Pascal's identity

For `1≤k≤n-1`, we have:

\[
\boxed{\binom nk=\binom{n-1}k+\binom{n-1}{k-1}.}
\]

**Proof by counting two cases:** fix a special element, say element `x`, in a set of `n` elements. When choosing a group of `k` elements:

- Not choosing `x`: choose all `k` elements from the remaining `n-1` elements, in `C(n-1,k)` ways.
- Choosing `x`: choose `k-1` additional elements from the remaining `n-1` elements, in `C(n-1,k-1)` ways.

The two cases are mutually exclusive and cover all groups, so the total number of ways is the sum of the two numbers above.

Pascal's identity generates Pascal's triangle and is used to compute combinations via dynamic programming:

\[
C[n][k]=C[n-1][k]+C[n-1][k-1].
\]

The boundary values are `C[n][0]=C[n][n]=1`.

## 10. Permutations with identical objects

If there are `n` positions but some objects are indistinguishable, using `n!` directly will overcount.

Suppose there are `n` objects, among which:

- `n₁` identical objects of type 1.
- `n₂` identical objects of type 2.
- ...
- `nᵣ` identical objects of type `r`.

with `n₁+n₂+...+nᵣ=n`. The number of distinct arrangements is:

\[
\boxed{\frac{n!}{n_1!n_2!\cdots n_r!}.}
\]

We start with `n!` ways by treating all copies as distinct. However, swapping `nᵢ` copies of the same type does not create a new arrangement, so we must divide by `nᵢ!` for each type.

**Example:** from the letters of the word `BANANA`, there are 6 letters, in which `A` appears 3 times, `N` appears 2 times, and `B` appears 1 time. The number of distinct strings is:

\[
\frac{6!}{3!2!1!}=\frac{720}{12}=60.
\]

If the three A's and two N's were treated as separate distinct objects, we would have counted each string multiple times.

## 11. Circular permutations

When arranging `n` distinct objects around a circle and two arrangements that differ only by a rotation are considered the same, we fix one object as a reference point. Arranging the remaining `n-1` objects around that reference point gives:

\[
\boxed{(n-1)!}
\]

ways.

For example, 5 people sit around a round table, where arrangements differing only by rotating chairs are considered the same. The number of seating arrangements is:

\[
(5-1)!=4!=24.
\]

**Note on reflection:** the formula `(n-1)!` only identifies arrangements under rotation. If seating arrangements that look like mirror images are also considered the same, one must additionally account for identification under reflection. For distinct objects and `n>2`, the number of ways in the circular model without distinguishing direction is usually `(n-1)!/2`; for general necklace problems or those with repeated objects, appropriate symmetry reasoning (such as Burnside's lemma) must be used, rather than dividing by two mechanically.

## 12. k-permutations with repetition

If choosing `k` positions in order from `n` types of values and **reusing a type multiple times is allowed**, each position has `n` independent choices. The number of sequences is:

\[
\boxed{n^k.}
\]

For example, a 4-digit PIN, with each digit from 0 to 9 and repetition allowed, has:

\[
10^4=10000
\]

codes.

If repetition is not allowed, the number of ways is the k-permutation `A_n^k`. Therefore, read the repetition condition in the problem statement carefully.

## 13. Combinations with repetition

If choosing `k` elements from `n` types, regardless of order, and allowing a type to be chosen multiple times, the number of ways is:

\[
\boxed{\binom{n+k-1}{k}.}
\]

This is the problem of choosing a *multiset* of size `k` from `n` types.

### Explanation using the stars and bars method

Let `xᵢ` be the number of times type `i` is chosen. We need to count the number of non-negative integer solutions of:

\[
x_1+x_2+\cdots+x_n=k.
\]

Represent the `k` chosen elements by `k` stars and use `n-1` bars to divide them into `n` groups. The total number of symbols is `k+n-1`; choosing positions for the `k` stars (or `n-1` bars) gives:

\[
\binom{k+n-1}{k}
\]

ways.

**Example:** choose 4 candies from 3 types, regardless of order, and multiple candies of each type can be taken. The number of ways is:

\[
\binom{3+4-1}{4}=\binom64=15.
\]

If there is a maximum quantity limit for each type, the basic stars and bars formula needs to be adjusted.

## 14. Choosing a group then assigning roles

Many problems combine combinations and k-permutations. For example, from `n` people choose `k` people and then assign them to `k` different positions:

1. Choose the group: `C(n,k)` ways.
2. Assign the `k` people to the positions: `k!` ways.

Total number of ways:

\[
\binom nk k!=A_n^k.
\]

For example, from 10 employees choose 3 people to be team leader, secretary, and QA lead:

\[
A_{10}^3=10\cdot9\cdot8=720.
\]

If only forming a group of 3 people without positions, the result is:

\[
\binom{10}{3}=120.
\]

The difference between 720 and 120 comes from whether roles are distinguished or not.

## 15. Application: password and identifier spaces

Suppose a password has length `k`, each position is chosen from an alphabet of `n` characters, and characters are allowed to repeat. The number of passwords is:

\[
n^k.
\]

If character repetition is not allowed, the number of passwords is:

\[
A_n^k=\frac{n!}{(n-k)!}.
\]

For example, a 4-character string from a 26-letter alphabet, allowing repetition, has `26⁴` possibilities. Without repetition, the number of possibilities is `26·25·24·23`.

This counts the size of the candidate space, not directly whether a system is secure. Security evaluation also depends on how passwords are generated, user choice distribution, guessing rate, login rate limits, password hashing algorithms, and many other factors.

## 16. Application: search space of an algorithm

Permutations and combinations often describe the number of configurations a brute-force algorithm must examine.

### Trying all orders

If a problem asks to find the best order of `n` tasks, brute-forcing all orders has `n!` cases. As `n` grows, the number of cases grows very rapidly.

### Trying all subsets

Each element has two choices: belonging or not belonging to the subset. The number of subsets of an `n`-element set is:

\[
\sum_{k=0}^{n}\binom nk=2^n.
\]

If only examining subsets with exactly `k` elements, the number of cases is `C(n,k)`.

### Example: choosing edges or pairs of elements

The number of unordered pairs from `n` objects is:

\[
\binom n2=\frac{n(n-1)}2=\Theta(n^2).
\]

An algorithm that examines every pair of elements usually has a quadratic number of cases. Conversely, examining all permutations has `n!` cases and grows faster than any fixed polynomial function.

When analyzing algorithms, one must distinguish the number of configurations from the cost of processing each configuration. If there are `n!` configurations and each configuration takes `Θ(n)` time to check, the total time is `Θ(n·n!)`.

## 17. Generating permutations and combinations with backtracking

Formulas give the number of results, while backtracking algorithms can enumerate each result.

### Generating permutations

Idea: build the sequence from left to right; at each step choose an unused element. When `n` elements have been chosen, record a permutation.

```text
generatePermutations(position):
    if position == n:
        output(current)
        return

    for each item in items:
        if item is not used:
            mark item as used
            current[position] = item
            generatePermutations(position + 1)
            unmark item
```

With `n` distinct elements, the algorithm generates `n!` results. If copying or outputting each sequence takes `Θ(n)` time, the total enumeration time is at least `Θ(n·n!)` including output cost. If there are duplicate elements, duplicate choices at the same level must be skipped or a frequency representation must be used to avoid generating identical permutations.

### Generating combinations

To list groups of `k` elements from `n` elements, we build an increasing sequence of indices. Increasing indices ensure the same group does not appear in multiple orders.

```text
generateCombinations(start, chosen):
    if size(chosen) == k:
        output(chosen)
        return

    remaining = k - size(chosen)
    for i from start to n - remaining:
        chosen.add(items[i])
        generateCombinations(i + 1, chosen)
        chosen.removeLast()
```

The algorithm generates exactly `C(n,k)` groups. If outputting each group takes `Θ(k)` time, the total output cost is `Θ(k·C(n,k))`.

Backtracking can prune branches when a choice cannot lead to a valid solution. Then the number of nodes actually visited may be smaller than the full search tree, but the formula `n!` or `C(n,k)` still describes the number of results to consider without pruning.

## 18. Cases with constraints

Basic formulas assume distinct objects and no special constraints beyond the stated conditions. When there are constraints, separate analysis is needed.

### Two objects must stand next to each other

If two distinct objects `A,B` must stand next to each other in a row of `n` objects, treat the pair `(A,B)` as one block. Then there are `n-1` units to arrange, giving `(n-1)!` ways; inside the block there are 2 orders `AB` or `BA`. Total:

\[
2(n-1)!.
\]

### Two objects must not stand next to each other

One can take the total number of permutations and subtract the number of violating permutations. With `n` distinct objects and two specific objects `A,B`:

\[
n!-2(n-1)!.
\]

### Choosing at least one element

The total number of subsets of an `n`-element set is `2^n`. Excluding the empty set, the number of non-empty subsets is:

\[
2^n-1.
\]

If required to choose at least `r` elements, one can sum:

\[
\sum_{k=r}^{n}\binom nk.
\]

### Choosing from multiple groups

If choosing `k₁` elements from the first group with `n₁` elements, `k₂` from the second group with `n₂` elements, and the choices are independent, the number of ways is:

\[
\binom{n_1}{k_1}\binom{n_2}{k_2}.
\]

If the total number of chosen elements must equal `k`, one must sum over all valid allocations `k₁+k₂=k`.

## 19. Newton's binomial theorem

Expansion:

\[
\boxed{(x+y)^n=\sum_{k=0}^{n}\binom nk x^{n-k}y^k.}
\]

Each term corresponds to choosing `k` times to take `y` among `n` identical factors, and `n-k` times to take `x`. There are `C(n,k)` ways to choose the positions for the `k` factors taking `y`, so the coefficient is `C(n,k)`.

Setting `x=y=1`, we obtain:

\[
\boxed{\sum_{k=0}^{n}\binom nk=2^n.}
\]

This is also a combinatorial proof that a set with `n` elements has `2^n` subsets: partitioning the subsets by number of elements `k`, there are `C(n,k)` subsets of size `k`.

## 20. Computing combinations in programs

Computing `n!/(k!(n-k)!)` directly using three factorials can cause overflow before division is performed. One can reduce the risk using symmetry `k=min(k,n-k)` and multiplying/dividing step by step:

```text
binomial(n, k):
    if k < 0 or k > n:
        return 0
    k = min(k, n - k)
    result = 1
    for i from 1 to k:
        result = result * (n - k + i) / i
    return result
```

To ensure exact integer division at each step, an appropriate order of multiplication/division or a sufficiently large number type must be used; in general implementations, arbitrary-precision integers such as `BigInteger` can be used and reduced by gcd before multiplying. If the result is only needed modulo a prime number, factorials and modular inverses can be used provided the modulus is greater than `n`; if the modulus does not satisfy that condition, another method must be used.

When `n` is large, the combination result itself can have very many digits. No algorithm can output the entire exact result with cost smaller than the output size.

## 21. Quick formula selection table

| Situation | Formula |
|---|---|
| Arranging all `n` distinct objects | `n!` |
| Choosing and arranging `k` from `n`, without repetition | `n!/(n-k)!` |
| Choosing `k` from `n`, without order, without repetition | `n!/[k!(n-k)!]` |
| Forming a sequence of length `k` from `n` types, with repetition | `n^k` |
| Choosing a multiset of size `k` from `n` types | `C(n+k-1,k)` |
| Arranging `n` elements with identical groups of sizes `nᵢ` | `n!/(n₁!⋯nᵣ!)` |
| Circular arrangement, identifying rotations only | `(n-1)!` |
| Choosing a group of `k` then arranging the group | `C(n,k)·k! = A(n,k)` |

## 22. Workflow for solving counting problems

1. **Identify the objects:** how many objects or types of values are there? Are they distinct?
2. **Identify the outcome to count:** an ordered sequence, an unordered group, or a full arrangement?
3. **Check repetition:** can an object be chosen multiple times?
4. **Check constraints:** are there fixed positions, required elements, elements forbidden to be adjacent, or identical objects?
5. **Break into steps:** use the product rule for consecutive steps; use the sum rule for mutually exclusive cases.
6. **Select the formula:** permutation, k-permutation, combination, or formula with repetition.
7. **Eliminate overcounting:** if the same outcome is generated by multiple selection orders, divide by the number of duplicate ways or construct a unique canonical rule.
8. **Check boundaries:** test `k=0`, `k=n`, `n=0`, and small cases.
9. **Check computability:** consider overflow, output size, and modulo requirements.

## 23. Common mistakes

**Confusing whether order is meaningful.** Choosing a president and a secretary is a k-permutation because swapping roles creates a different outcome; choosing two members for a group is a combination.

**Forgetting the no-repetition condition.** PIN codes allowing repetition usually have `n^k` possibilities; without repetition, use `A(n,k)`.

**Using `n!` for identical objects.** If there are indistinguishable copies, you must divide by the factorial of the repetition count of each type.

**Dividing by `k!` in the wrong place.** Combinations divide k-permutations by `k!` because every group has `k!` orders. If order or roles are meaningful, do not divide.

**Confusing circular permutations with linear permutations.** In a circle, rotations are considered the same arrangement; hence there are `(n-1)!`, not `n!`.

**Halving every circular problem.** Only divide by two when reflections are also considered equivalent and the assumptions hold; do not apply it mechanically to all necklace problems.

**Using the combinations-with-repetition formula for bounded problems.** The formula `C(n+k-1,k)` assumes each type can be chosen without limit; if there is a maximum capacity, the constraint must be handled additionally.

**Computing factorials with small integer types.** `n!` and `C(n,k)` can overflow integer types; choose an appropriate data type or algorithm.

## 24. Self-check

1. How many ways are there to arrange 6 distinct books on a shelf?
2. From 8 candidates, how many ways are there to choose 3 people for three different positions?
3. From 8 candidates, how many ways are there to choose a group of 3 people without assigning roles?
4. A 5-digit code, with each digit from 0 to 9 and repetition allowed. How many codes are there?
5. How many distinct strings can be formed from the letters of `LEVEL`?
6. How many ways are there to seat 7 people around a round table if arrangements differing only by rotation are considered the same?
7. Choose 5 candies from 4 types, regardless of order and allowing repetition. How many ways are there?
8. How many subsets of exactly 3 elements does a 10-element set have?
9. Explain why `C(n,k)=C(n,n-k)`.
10. An algorithm enumerates all permutations of `n` elements and takes `Θ(n)` time to process each permutation. What is the order of the total time?

**Answer hints:**

1. `6!=720`.
2. `A(8,3)=8·7·6=336`.
3. `C(8,3)=56`.
4. `10^5=100000` codes.
5. `LEVEL` has 5 letters, where L repeats 2 times and E repeats 2 times, so `5!/(2!2!)=30`.
6. `(7-1)!=720`.
7. `C(4+5-1,5)=C(8,5)=56`.
8. `C(10,3)=120`.
9. Choosing `k` elements for the group is equivalent to choosing `n-k` elements outside the group.
10. There are `n!` permutations, each taking `Θ(n)`, so the total is `Θ(n·n!)`.

## Conclusion

Permutations count the ways to arrange all `n` distinct objects and have `n!` outcomes. `k`-permutations count the ways to choose and then order `k` objects, having `n!/(n-k)!` outcomes. `k`-combinations count groups of `k` objects without regard to order, having `n!/[k!(n-k)!]` outcomes. When repetition is allowed, one may encounter `n^k` ordered sequences or `C(n+k-1,k)` unordered multisets; when there are identical objects, overcounting must be removed. Correctly identifying the role of order, repetition conditions, and constraints is the most important step in choosing a formula. These counts also give the size of the search space and help evaluate the cost of enumeration algorithms.
