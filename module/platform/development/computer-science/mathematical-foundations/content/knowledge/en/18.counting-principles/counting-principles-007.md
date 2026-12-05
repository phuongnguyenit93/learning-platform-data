# Ordered vs. unordered counting

In counting problems, the same set of elements can produce different numbers of outcomes depending on whether positions carry meaning. Choosing three people to form a team without assigned roles is different from choosing three people to serve as team leader, secretary, and treasurer respectively. The first case only cares about who is chosen; the second case also cares about who holds which position. Correctly identifying this distinction is an important step to choose the right counting formula and avoid undercounting or overcounting.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, which builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Distinguishing ordered and unordered counting helps accurately model the outcome space in scheduling, role assignment, group selection, string generation, and configuration count analysis.

## 1. The deciding question: does swapping positions create a new outcome?

Suppose there are three distinct elements \(A,B,C\), and we choose two elements. There are two interpretations:

- If order is meaningful, \(AB\) and \(BA\) are two different outcomes.
- If order is not meaningful, \(AB\) and \(BA\) are just the same group \(\{A,B\}\).

Therefore, before calculating, ask yourself:

**If we keep the same chosen elements but swap their positions, does the problem consider that a different outcome?**

If yes, order is meaningful. If no, order is not meaningful.

Examples:

| Situation | Order | Reason |
|---|---|---|
| A four-digit PIN code | Yes | Swapping digits creates a different code |
| Arranging five different books in a row | Yes | Positions on the shelf differ |
| Choosing three people to join a team without roles | No | The team is determined only by the three members |
| Choosing a team leader, secretary, and treasurer | Yes | Each office is a different position |
| Choosing three features to enable in a configuration | No | Only the set of enabled features matters |
| Determining the processing order of three tasks | Yes | Execution order changes the processing schedule |

The deciding point lies in the definition of a valid outcome, not in how the problem lists the elements. A list may be written in an order and still only represent a set if order carries no meaning.

## 2. Modeling outcomes with ordered tuples and sets

When order is meaningful, we model the outcome using an **ordered tuple**, for example:

\[
(A,B)\neq(B,A)\quad\text{when }A\neq B.
\]

Two ordered tuples are equal when the components at each corresponding position are equal.

When order is not meaningful, we model the outcome using a **set**:

\[
\{A,B\}=\{B,A\}.
\]

A set does not store order and does not store the repeated occurrence count of an element.

### Distinguishing sets from lists

- A list or sequence records positions; swapping two elements can create a different outcome.
- A set only records which elements belong to the group; changing how it is written does not create a new group.
- If the occurrence count of an element type is meaningful while order does not matter, we need a multiset model or a description of the quantity of each type.

For instance, the list \((A,A,B)\) differs from \((A,B,A)\) if position is meaningful. If order does not matter but quantity matters, both represent the multiset consisting of two \(A\)'s and one \(B\). Meanwhile, the ordinary set \(\{A,A,B\}\) is just \(\{A,B\}\), because a set removes duplicate elements.

## 3. Product rule for positional choices

If an outcome is formed through multiple steps and each step has a definite number of choices, the **product rule** states that the total number of outcomes is the product of the number of choices at each step, provided each sequence of choices corresponds to exactly one outcome.

Suppose:

- The first position has \(n_1\) choices.
- The second position has \(n_2\) choices for each choice in the first step.
- Continuing up to the \(k\)-th position, which has \(n_k\) choices.

Then the number of outcome tuples is:

\[
n_1n_2\cdots n_k.
\]

For example, a code consisting of one uppercase letter followed by two digits. If there are 26 letters and each digit has 10 choices, the number of codes is:

\[
26\cdot10\cdot10=2600.
\]

Here order is meaningful because codes A12 and A21 represent two different strings. The product rule is the foundation for deriving the k-permutation formula and the number of strings with repetition.

## 4. Ordered selection without repetition: k-permutations

Given \(n\) distinct elements. We choose \(k\) different elements and place them into \(k\) positions, with \(0\leq k\leq n\). The number of outcomes is:

\[
P(n,k)=n(n-1)(n-2)\cdots(n-k+1).
\]

Written using factorials:

\[
\boxed{P(n,k)=\frac{n!}{(n-k)!}.}
\]

This is the number of k-permutations of \(n\) elements, also commonly called the number of permutations of \(k\) elements taken from \(n\) elements.

### Why does this formula hold?

The first position has \(n\) choices. After choosing one element, the second position has \(n-1\) choices left because repetition is not allowed. The third position has \(n-2\) choices left. Continuing this way, the \(k\)-th position has \(n-k+1\) choices left.

By the product rule:

\[
P(n,k)=n(n-1)\cdots(n-k+1).
\]

### Example: assigning offices

From 8 candidates, a team leader, secretary, and treasurer need to be chosen. The three offices are different so who holds each office is meaningful. One person cannot simultaneously hold two offices, therefore:

\[
P(8,3)=8\cdot7\cdot6=336.
\]

Swapping the people serving as team leader and secretary gives a different assignment.

### Case of arranging all elements

When \(k=n\):

\[
P(n,n)=\frac{n!}{0!}=n!,
\]

because \(0!=1\). Therefore, the number of ways to arrange \(n\) distinct elements in a row is \(n!\).

For example, five independent, distinct tasks have \(5!=120\) linear execution orders.

## 5. Ordered selection with repetition

If each position can choose the same element again, the number of choices does not decrease after each step. With \(n\) element types and a string of length \(k\), the number of outcomes is:

\[
\boxed{n^k.}
\]

Each position has \(n\) choices, so the product rule is applied \(k\) times.

For example, a 4-digit code, where each position is allowed to reuse previous digits, has:

\[
10^4=10,000
\]

codes. Code 1221 differs from 2121 because the positions of the digits differ. If the problem forbids repeated digits, the formula must switch to \(P(10,4)\).

The case \(n^k\) describes ordered strings. It is not the formula for the number of unordered groups.

## 6. Unordered selection without repetition: combinations

Given \(n\) distinct elements, we choose a group of \(k\) elements and do not care about the order of selection. The number of groups is the binomial coefficient:

\[
\boxed{\binom{n}{k}=\frac{n!}{k!(n-k)!}},
\qquad 0\leq k\leq n.
\]

Read as “\(n\) choose \(k\)”.

### Why divide by \(k!\)?

If choosing and arranging \(k\) elements, there are \(P(n,k)\) ordered tuples. However, a group of \(k\) elements has exactly \(k!\) different arrangements. When ignoring order, all \(k!\) tuples become the same group.

Therefore:

\[
\binom{n}{k}
=\frac{P(n,k)}{k!}
=\frac{n!}{k!(n-k)!}.
\]

Dividing by \(k!\) is only valid in this model: the chosen elements are distinct and each group has exactly \(k!\) corresponding orders.

### Example: forming a team

From 8 candidates, choose 3 people for a team without assigned roles. A team of An, Binh, and Chi does not differ from a team of Chi, An, and Binh. The number of teams is:

\[
\binom{8}{3}
=\frac{8!}{3!\,5!}
=56.
\]

Compared to the office assignment example, both choose three people from eight people, but:

- With distinct offices: \(P(8,3)=336\).
- Without distinct offices: \(\binom{8}{3}=56\).

The ratio \(336/56=6=3!\) is precisely the number of ways to permute three people among three offices.

## 7. Four common cases

When choosing \(k\) times from \(n\) element types, determine two independent things: whether order matters and whether elements can repeat.

| Order | Element repetition | Model | Number of outcomes |
|---|---|---|---|
| Yes | No | k-permutations | \(\frac{n!}{(n-k)!}\) |
| No | No | Combinations | \(\binom{n}{k}\) |
| Yes | Yes | Ordered strings/tuples | \(n^k\) |
| No | Yes | Combinations with repetition | \(\binom{n+k-1}{k}\), with \(n\geq1\) |

The two questions “is order meaningful?” and “is repetition allowed?” do not replace each other. For example, a PIN code allows repetition yet order still matters; choosing a group of people usually does not allow a person to appear twice and order does not matter.

## 8. Unordered selection with repetition: combinations with repetition

Suppose there are \(n\) types of items and \(k\) items need to be chosen, allowing multiple items of the same type; only the quantity of each type matters, and the order of taking them does not matter. The number of ways to choose is:

\[
\boxed{\binom{n+k-1}{k}.}
\]

This is the number of **combinations with repetition**.

### Stars and bars idea

Let \(x_i\) be the number of items taken from type \(i\). We need to count non-negative integer solutions of:

\[
x_1+x_2+\cdots+x_n=k.
\]

Represent \(k\) items by \(k\) stars and use \(n-1\) bars to divide them into \(n\) groups. In total there are \(n+k-1\) positions. Choosing \(k\) positions to place stars (or choosing \(n-1\) positions to place bars) gives:

\[
\binom{n+k-1}{k}
=\binom{n+k-1}{n-1}
\]

ways.

For example, there are 4 types of pastries and 3 pieces need to be chosen, allowed to choose multiple pieces of the same type, regardless of order. The number of ways is:

\[
\binom{4+3-1}{3}=\binom{6}{3}=20.
\]

If each pastry is a separate physical object and the same piece cannot be chosen again, the problem becomes choosing without repetition \(\binom{N}{k}\), where \(N\) is the total number of distinct pastries. One must determine whether the problem distinguishes individual objects or only distinguishes types.

## 9. Duplicate item types and permutations of a multiset

Another case is when we already have a set of items containing identical elements by type and want to arrange all of them. If there are \(n\) positions in total, in which the first type appears \(n_1\) times, the second type appears \(n_2\) times, ..., the \(r\)-th type appears \(n_r\) times, with:

\[
n_1+n_2+\cdots+n_r=n,
\]

then the number of distinct arrangements is:

\[
\boxed{\frac{n!}{n_1!n_2!\cdots n_r!}.}
\]

We start from \(n!\) arrangements if every item were individually labeled. However, swapping items of the same type does not create a new order. Each arrangement is overcounted \(n_1!n_2!\cdots n_r!\) times, so we must divide by this product.

For example, the number of different strings formed from the letters of the word MAMA is:

\[
\frac{4!}{2!\,2!}=6,
\]

because the letter M repeats twice and the letter A repeats twice. If the two M's are treated as two separately labeled objects, we are solving a different problem and will count each displayed string multiple times.

## 10. Dividing into groups: labeled and unlabeled groups

A common source of confusion is dividing people or objects into groups. Determine whether the groups are assigned names or roles.

Suppose we divide \(n=6\) distinct people into two groups of 3 people each.

### Two labeled groups

If group A and group B have fixed names, we choose 3 people for group A; the remaining three people automatically go into group B:

\[
\binom{6}{3}=20.
\]

Swapping members between groups A and B creates a different outcome because the group labels differ.

### Two unlabeled groups

If we only need to divide into two groups, without distinguishing which group is the first group, each division is counted twice when using \(\binom{6}{3}\): once when choosing the first group and once when choosing the remaining group. Therefore:

\[
\frac{1}{2}\binom{6}{3}=10.
\]

In general, dividing \(n\) distinct elements into two unlabeled groups of sizes \(k\) and \(n-k\), when \(k\neq n-k\), the number of ways is \(\binom{n}{k}\) if the two group sizes are specified and the group of size \(k\) is identified by its size. If \(k=n-k\), the two groups have the same size and are unlabeled, so we must additionally divide by \(2\):

\[
\frac{1}{2}\binom{n}{k}.
\]

With multiple unlabeled groups, dividing by the number of permutations of the groups is only valid when the groups have the same size and every way of swapping groups produces the same overcount. Always analyze the exact number of times an outcome is overcounted before dividing.

## 11. Some special situations regarding order

### Circular arrangements

When arranging \(n\) distinct elements around a circle, if two arrangements differing only by rotating the entire circle are considered the same, we fix one element as a reference and arrange the remaining \(n-1\) elements:

\[
(n-1)!.
\]

If flipping the circle over is also considered the same, for \(n\geq3\) we also divide by \(2\), obtaining:

\[
\frac{(n-1)!}{2}.
\]

This is an additional convention about which two orders are considered equivalent. Not every linear arrangement problem applies the circular formula.

### Partial order

Sometimes not all positions have equal meaning. For example, a set of tasks with dependency relationships only allows certain execution orders. Then one cannot take \(n!\) as if all permutations were valid; one must count the orders satisfying the constraints, such as topological orders of the dependency graph.

## 12. Process for choosing the right counting model

Before applying a formula, perform these steps:

1. **Define what an outcome is.** Describe precisely what data forms a complete outcome.
2. **Check the role of position.** Does changing the order of elements create a new outcome?
3. **Check the possibility of repetition.** Can an element or an element type appear multiple times?
4. **Distinguish objects and types.** Are objects of the same type considered identical or still individually labeled?
5. **Find a step-by-step way to count.** If choosing into positions, use the product rule to count ordered tuples.
6. **Eliminate overcounting if needed.** If multiple ordered tuples represent the same group, determine precisely how many tuples correspond to each group.
7. **Check small cases.** List a small example directly to confirm the formula and interpretation.

A division to eliminate overcounting is only valid when every outcome to be counted has the same number of repeated representations. If the repetition counts differ, one must classify into cases or use another counting method.

## 13. Common mistakes

- **Using combinations for positions with roles:** choosing a team leader and a secretary is not the same as choosing two members without assigned roles.
- **Using k-permutations when order does not matter:** the group \(\{A,B,C\}\) does not become a new group when written as \(C,A,B\).
- **Confusing with repetition and without repetition:** PIN codes usually allow repeated digits, whereas choosing people for independent positions usually does not allow one person to hold multiple positions.
- **Dividing by \(k!\) in the wrong case:** this division is used when each group of \(k\) distinct elements has exactly \(k!\) ordered representations.
- **Confusing sets with multisets:** a set removes duplicate elements, whereas a multiset retains occurrence counts.
- **Forgetting group labels:** group A and group B with different names can produce different outcomes when swapping members.
- **Ignoring constraints:** not every permutation is valid if there are precedence conditions or fixed positions.
- **Using the circular formula for a straight row:** only eliminate rotations when the problem truly treats rotations as the same arrangement.

## 14. Self-check exercises

**Exercise 1.** From 7 students, choose 3 people for a team without assigned roles. Which formula is used and how many teams are there?

**Exercise 2.** From 7 students, choose a class monitor, vice monitor, and treasurer. Each person holds at most one office. How many ways are there to assign them?

**Exercise 3.** A 5-digit code, with each digit from 0 to 9 and repetition allowed. How many codes are there?

**Exercise 4.** From 6 distinct elements, form a sequence of length 3 without repeating elements. How many sequences are there?

**Exercise 5.** There are 5 types of candy and 4 pieces need to be chosen, allowing multiple pieces of the same type, regardless of order. How many ways are there?

**Exercise 6.** How many different strings can be formed from the letters of the word LEVEL?

**Exercise 7.** Divide 8 distinct people into two unlabeled groups of 4 people each. How many ways are there?

**Exercise 8.** State the reason why choosing 2 people to hold two different offices has twice as many ways as choosing 2 people for a team without assigned roles.

### Suggested answers

1. Order does not matter, without repetition: \(\binom{7}{3}=35\) teams.
2. The three offices are different so role order matters, without repetition: \(P(7,3)=7\cdot6\cdot5=210\) ways.
3. Each position has 10 choices, with repetition: \(10^5=100,000\) codes.
4. Order matters, without repetition: \(P(6,3)=6\cdot5\cdot4=120\) sequences.
5. Order does not matter, with repetition: \(\binom{5+4-1}{4}=\binom{8}{4}=70\) ways.
6. The word LEVEL has 5 letters, where L repeats 2 times and E repeats 2 times: \(5!/(2!2!)=30\) strings.
7. If one group of 4 people is chosen, the remaining group is automatically determined, but the two groups are unlabeled so each division is counted twice: \(\binom{8}{4}/2=35\) ways.
8. Each team of two distinct people has \(2!=2\) ways to assign the two people to the two offices. Therefore, the number of assignment ways is \(2\binom{n}{2}=P(n,2)\).

## Conclusion

Distinguishing whether order is meaningful or not depends on how the problem defines an outcome. Ordered tuples suit codes, sequences, and role assignments; sets suit groups where member order does not matter. Combining the order criterion with the possibility of repetition leads to k-permutations, combinations, strings with repetition, or combinations with repetition. With duplicate item types and unlabeled groups, one must additionally account for how many times an outcome is overcounted. Identifying the right model before using a formula is a reliable way to solve counting problems in computer science.
