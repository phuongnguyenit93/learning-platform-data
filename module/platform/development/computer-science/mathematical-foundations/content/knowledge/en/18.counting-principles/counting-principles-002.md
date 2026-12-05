# Sum rule and disjoint cases

In the **Counting Principles** chapter, this lesson presents the sum rule: if a choice can be made in multiple mutually exclusive cases, the number of ways to make it is the sum of the numbers of ways of each case. The key condition is that the cases must be disjoint, meaning no outcome is counted in two cases at the same time. When cases overlap, we must re-partition the classification or use the inclusion–exclusion formula to avoid double-counting.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; it also trains the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. The sum rule is the foundation for counting configurations, analyzing cases in algorithms, calculating the number of choices of data formats, and determining the size of state spaces.

After this lesson, learners can:

- State the sum rule for two or more disjoint cases.
- Model choices using sets and the cardinality of a union.
- Distinguish disjoint cases from cases that cover the entire outcome space.
- Detect and eliminate double-counting when cases intersect.
- Apply the inclusion–exclusion formula for two sets.
- Partition a counting problem into cases that are both disjoint and exhaustive.
- Combine the sum rule with the product rule in multi-step problems.
- Check assumptions and interpret counting results in computer science contexts.

## 1. Idea of the sum rule

Suppose a task can be performed in case `A` or case `B`. If:

- There are `m` ways to perform case `A`.
- There are `n` ways to perform case `B`.
- No way belongs to both `A` and `B` simultaneously.

then the total number of ways to perform the task is:

\[
\boxed{m+n.}
\]

This is the **sum rule** (*addition rule* or *sum rule*). We add the number of ways of each case because each outcome appears in exactly one case.

For example, a student chooses exactly one elective course from a list of 4 data science courses or 3 design courses. If the two course groups have no course in common, the student has:

\[
4+3=7
\]

ways to choose.

The word “or” in counting problems needs to be understood carefully. If choosing an option from `A` or an option from `B`, and an outcome can belong to both, simple addition may count that outcome twice. The disjointness condition is precisely what makes direct addition valid.

## 2. Formulation using sets

Let `A` and `B` be two finite sets of outcomes. If they are **disjoint**, meaning:

\[
A\cap B=\varnothing,
\]

then:

\[
\boxed{|A\cup B|=|A|+|B|.}
\]

The notation `|A|` is the cardinality, that is, the number of elements of set `A`.

For `k` pairwise disjoint finite sets `A₁,A₂,...,Aₖ`, we have:

\[
A_i\cap A_j=\varnothing\quad(i\ne j)
\]

and:

\[
\boxed{\left|\bigcup_{i=1}^{k}A_i\right|
=\sum_{i=1}^{k}|A_i|.}
\]

The “pairwise disjoint” condition means every pair of distinct sets does not intersect. Checking only a few pairs is not enough if there are more than two cases.

### Example: choosing an account type

A system provides three account types: free, standard, and administrator. Suppose each account has only one type at creation time. If the numbers of valid configurations for the three groups are 12, 8, and 3 respectively, the total number of configurations is:

\[
12+8+3=23.
\]

The account type groups are disjoint by definition, so no configuration is counted twice.

## 3. Distinguishing disjointness and exhaustiveness

Two properties are commonly used when dividing a problem into cases:

- **Disjoint:** an outcome does not belong to two different cases simultaneously.
- **Exhaustive:** every valid outcome belongs to at least one case.

A collection of cases that is both disjoint and exhaustive forms a **partition** of the outcome space. If `Ω` is the set of all possible outcomes, the sets `A₁,...,Aₖ` form a partition when:

\[
\bigcup_{i=1}^{k}A_i=\Omega
\]

and:

\[
A_i\cap A_j=\varnothing\quad\text{for all }i\ne j.
\]

Then:

\[
|\Omega|=\sum_{i=1}^{k}|A_i|.
\]

If the cases are disjoint but not exhaustive, addition only counts the listed outcomes and may miss some valid outcomes. If they are exhaustive but not disjoint, some outcomes are counted multiple times.

### Example: classifying integers

Consider the integers from 1 to 10. We divide them into:

- `A`: the even numbers `{2,4,6,8,10}`.
- `B`: the odd numbers `{1,3,5,7,9}`.

The two sets are disjoint and their union is all of `{1,2,...,10}`. Therefore the number of elements is:

\[
|A|+|B|=5+5=10.
\]

If we only take the even numbers without the odd number group, the cases remain disjoint but do not cover the entire original space.

## 4. Checking whether cases are disjoint

To use the sum rule, we must prove that an outcome cannot fall into two cases at the same time. This can be checked in one of the following ways:

1. **By definition:** the groups are defined by mutually exclusive conditions, such as even and odd numbers.
2. **Using set intersection:** prove `Aᵢ∩Aⱼ=∅` for all `i≠j`.
3. **By contradiction:** assume an outcome belongs to both cases, then show that leads to an impossible condition.
4. **Standardizing classification:** choose a single criterion so that each outcome is assigned to exactly one group.

For example, the two groups “active users” and “registered users” are not necessarily disjoint: a user can be both registered and active. Adding the number of people in the two groups will count people belonging to both groups twice.

Conversely, the two groups “accounts with status `ACTIVE`” and “accounts with status `DISABLED`” are disjoint if the system guarantees each account has only one unique status in that status set.

## 5. When cases intersect: the inclusion–exclusion formula

If two finite sets `A` and `B` are not disjoint, adding `|A|+|B|` counts the elements in the intersection `A∩B` twice. We must subtract the intersection once:

\[
\boxed{|A\cup B|=|A|+|B|-|A\cap B|.}
\]

This is the **inclusion–exclusion** formula for two sets.

### Example: users using two features

A group has 40 people using the search feature and 28 people using the report export feature, among whom 10 use both. The number of people using at least one of the two features is:

\[
40+28-10=58.
\]

If we only add `40+28`, the 10 shared users are counted twice.

We can also divide into three disjoint cases:

- Using only search: `40−10=30`.
- Using only report export: `28−10=18`.
- Using both: `10`.

Then:

\[
30+18+10=58.
\]

Both ways of calculating give the same result. The second method illustrates turning intersecting groups into disjoint cases.

## 6. Dividing into disjoint cases to count more easily

An initial problem may be described using overlapping groups. We can create new cases based on a classification criterion so that they become disjoint.

For example, consider binary strings of length 3 with at least one bit equal to 1. We can split by whether the first bit equals 1 or equals 0:

- Case 1: the first bit equals 1. The remaining two bits are arbitrary, giving `2²=4` strings.
- Case 2: the first bit equals 0 and at least one of the remaining two bits equals 1. Giving `2²−1=3` strings.

The two cases are disjoint because the first bit cannot simultaneously equal 0 and 1. They cover all strings with at least one bit equal to 1. The total number of strings is:

\[
4+3=7.
\]

We can also count directly by subtracting the all-0 string from the total number of strings:

\[
2^3-1=7.
\]

This is an example showing that the sum rule can be combined with the complement rule or the product rule.

## 7. Combining the sum rule with the product rule

The sum rule is used when choosing **one of the disjoint cases**. The product rule is used when performing **multiple consecutive steps**, in which each choice in an earlier step is combined with a choice in a later step.

Suppose a code can belong to one of two formats:

- Format A: consists of 2 letters, with 26 choices for each position. There are `26²` codes.
- Format B: consists of 1 letter followed by 3 digits. There are `26·10³` codes.

Since the two formats have distinct lengths or structures so that no code belongs to both formats, the total number of codes is:

\[
26^2+26\cdot10^3.
\]

Within each format, the product rule counts the choices by position. Between the two formats, the sum rule combines two disjoint groups.

What needs to be checked is whether the format definitions produce truly disjoint sets of strings. If both formats can generate the same string, the sum above will double-count.

## 8. Sum rule for choices with multiple types

A useful classification is dividing outcomes by an attribute with mutually exclusive values. For example, when counting character strings of length `n`, we can split by the first character:

- The first character is a lowercase letter.
- The first character is an uppercase letter.
- The first character is a digit.
- The first character belongs to the allowed symbol group.

If the first-character groups do not intersect and cover the entire valid input alphabet, the cases form a partition. We count the strings in each group and add them together.

If each group has `cᵢ` choices for the first character and `r` choices for each remaining position, the number of strings in group `i` is:

\[
c_i r^{n-1}.
\]

The total number of strings is:

\[
\sum_i c_i r^{n-1}
=\left(\sum_i c_i\right)r^{n-1}.
\]

This is a combination of partitioning into cases and the product rule for the remaining positions.

## 9. Case-by-case counting in algorithms

The sum rule often appears when analyzing the number of possibilities or cost across mutually exclusive branches.

### Example: analyzing two conditional branches

Suppose an algorithm processes input in two cases:

```text
if input is empty:
    handle_empty()
else:
    process_nonempty()
```

The two cases “empty” and “nonempty” are disjoint and cover all string inputs. If we need to count the number of inputs in a finite domain `Ω`, we can compute:

\[
|\Omega|=|\Omega_{empty}|+|\Omega_{nonempty}|.
\]

When analyzing running time, we usually examine each branch separately and take the largest bound to describe the worst case; we do not add the input counts of the two branches to infer running time. We must distinguish **counting input cases** from **summing execution costs**.

### Example: number of states by type

A protocol has 5 initialization states, 8 processing states, and 3 termination states. If each state belongs to only one group, the total number of states is `5+8+3=16`. If a state can simultaneously be labeled “processing” and “needs verification”, the two label groups are not disjoint; we must re-classify or subtract the intersection.

## 10. Formula for multiple cases

If `A₁,...,Aₖ` are pairwise disjoint finite sets, the number of elements in their union is:

\[
\left|A_1\cup A_2\cup\cdots\cup A_k\right|
=|A_1|+|A_2|+\cdots+|A_k|.
\]

If the sets may intersect, the more general formula must add single cardinalities, subtract pairwise intersections, add triple intersections, and continue alternating signs:

\[
\begin{aligned}
\left|\bigcup_{i=1}^{k}A_i\right|
={}&\sum_i|A_i|
-\sum_{i<j}|A_i\cap A_j|\\
&+\sum_{i<j<\ell}|A_i\cap A_j\cap A_\ell|
-\cdots\\
&+(-1)^{k+1}|A_1\cap\cdots\cap A_k|.
\end{aligned}
\]

For three sets:

\[
\begin{aligned}
|A\cup B\cup C|
={}&|A|+|B|+|C|\\
&-|A\cap B|-|A\cap C|-|B\cap C|\\
&+|A\cap B\cap C|.
\end{aligned}
\]

This is the general inclusion–exclusion formula. When the sets are pairwise disjoint, every intersection of two distinct sets is empty; all intersection terms vanish and the formula simplifies to the sum rule.

## 11. Proving the sum rule by counting elements

Suppose `A` and `B` are two disjoint finite sets. Because they are disjoint, each element of `A∪B` belongs to exactly one of the two sets.

We can list the elements of `A` first, then list the elements of `B`. No element appears twice between the two lists because `A∩B=∅`. The combined list contains all elements of `A∪B`, each exactly once.

Therefore, the number of elements in the combined list equals the sum of the lengths of the two lists:

\[
|A\cup B|=|A|+|B|.
\]

For multiple pairwise disjoint sets, repeating the argument for each set yields:

\[
\left|\bigcup_{i=1}^{k}A_i\right|
=\sum_{i=1}^{k}|A_i|.
\]

This argument also shows why the disjointness condition is essential: if an element appears in both lists, the combined list is no longer a listing of each outcome exactly once.

## 12. Common mistakes

| Mistake | Why is it wrong or insufficient? | How to fix |
|---|---|---|
| Adding the counts of two overlapping groups | Outcomes in the intersection are counted twice | Check the intersection or use inclusion–exclusion |
| Thinking mutually exclusive cases automatically cover all outcomes | There may still be outcomes belonging to no case | Check both disjointness and exhaustiveness |
| Checking each case with only one example | Does not prove that two sets are disjoint | Use set definitions or a general argument |
| Confusing “A or B” in natural language with exclusive OR | Ordinary logical OR allows both A and B to be true simultaneously | Clearly determine the intersection of the two cases |
| Counting an object by multiple labels | Classification groups by label may overlap | Choose a single grouping criterion or separate the intersection group |
| Using the sum rule for consecutive steps | Consecutive steps need to combine choices | Use the product rule within each branch, then add across disjoint branches |
| Adding the running times of two branches to get the worst case | The worst case depends on which branch is executed | Use the maximum bound among branch costs when appropriate |
| Forgetting to subtract the intersection | Outcomes are double-counted | Apply `|A∪B|=|A|+|B|−|A∩B|` |

## 13. Procedure for applying the sum rule

When solving a counting problem, perform the following steps:

1. **Determine the outcome space:** clearly list the objects or configurations to be counted.
2. **Divide into cases:** choose a classification criterion that is meaningful and easy to count.
3. **Check disjointness:** prove that an outcome cannot belong to two cases simultaneously.
4. **Check exhaustiveness:** ensure every valid outcome belongs to at least one case.
5. **Count each case:** use the sum rule, product rule, or an appropriate method within each group.
6. **Combine the results:** if the cases are disjoint, add the numbers of ways; if there is an intersection, handle the intersection first.
7. **Check for double-counting and omissions:** test small cases or list directly when the space is small enough.
8. **Interpret the result:** state clearly whether the result is the number of objects, choices, or configurations.

Before concluding, ask yourself:

- Has each outcome been counted exactly once?
- Is there any valid outcome that does not belong to any case?
- Are the groups truly pairwise disjoint?
- If the groups intersect, has the intersection been subtracted properly?
- Within each case, are there alternative choices or consecutive steps?
- Is the result counting possibilities or describing algorithm cost?

## 14. Key takeaways

- Sum rule: if cases are disjoint, the number of outcomes in the union equals the sum of the numbers of outcomes in each case.
- For two disjoint finite sets, `|A∪B|=|A|+|B|`.
- For multiple pairwise disjoint sets, the cardinality of the union equals the sum of the cardinalities of the sets.
- A partition is both disjoint and covers the entire outcome space.
- If two sets intersect, use `|A∪B|=|A|+|B|−|A∩B|` to avoid double-counting.
- Overlapping groups can be turned into disjoint cases by classifying according to a single criterion.
- The product rule counts consecutive steps; the sum rule combines alternative and disjoint cases.
- Always check disjointness, exhaustiveness, and the possibility of double-counting before adding results.
