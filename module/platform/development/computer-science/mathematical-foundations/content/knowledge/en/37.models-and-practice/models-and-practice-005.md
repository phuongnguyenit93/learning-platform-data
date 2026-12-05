# Counting configurations via multiple methods for cross-checking

In computer science, we often need to know how many configurations can occur: the number of valid access codes, ways to choose a testing team, execution schedules, states of a system, or ways to allocate resources. A wrong count can cause us to underestimate the search space, miss cases, or design an algorithm with insufficient coverage.

A counting problem can often be solved in multiple ways. We can build configurations step by step, use permutations or combinations, count the complement, apply the inclusion–exclusion principle, find a bijection with a known set, or set up a recurrence relation. Cross-checking methods is a way to verify reasoning: each perspective illuminates a different aspect of the same set of configurations.

This lesson focuses on the process of modeling, solving, and checking a counting problem using at least two independent methods. The goal is not only to compute a number, but also to clearly explain why each configuration is counted exactly once and no valid configuration is missed.

## 1. Accurately identifying the configurations to count

Before choosing a formula, it is necessary to determine what object is considered a configuration and when two configurations are considered different.

A configuration can be:

- An ordered sequence, such as a four-digit PIN code.
- A subset, such as a team of five people.
- A mapping, such as assigning each task to a server.
- A path, such as a sequence of states in a graph.
- A string of symbols, such as a bit string or a test sequence.

Questions to clarify:

1. **Does order matter?** Code 1234 differs from 4321, but a team of Alice, Binh, and Chi does not differ from a team of Chi, Alice, and Binh.
2. **Is repetition allowed?** Can a digit appear multiple times or can it be used only once?
3. **Are the objects labeled?** Are two servers with different roles considered two different choices?
4. **What are the constraints?** For example, the first character cannot be 0, the team must have at least two members of one type, or two tasks cannot be adjacent.
5. **Counting configurations or counting ways to generate configurations?** Several different generation procedures can lead to the same configuration.

If these questions are ignored, it is easy to misuse permutations instead of combinations, overcount duplicates, or miss constraints.

## 2. Modeling with sets and functions

Let \(\Omega\) be the set of all configurations under consideration. The set of valid configurations is:

\[
S=\{\omega\in\Omega:\omega\text{ satisfies the constraints}\}.
\]

The goal of the problem is to compute the cardinality:

\[
|S|.
\]

There are two common ways to organize the reasoning:

- Directly count the number of elements in S.
- Count a larger set that is easy to compute and then remove or adjust for invalid configurations.

A good direct counting approach needs to specify a configuration generation procedure so that each valid configuration appears exactly once. If a configuration can be generated in multiple different selection orders, that procedure may overcount.

For example, picking three people and recording the selection order can create six different sequences for the same group of three people. If the problem only cares about the group, we must remove the distinction caused by order.

## 3. Addition principle and multiplication principle

### Addition principle

If a set of configurations is partitioned into pairwise disjoint cases \(S_1,S_2,\ldots,S_k\), then:

\[
\boxed{|S_1\cup\cdots\cup S_k|
=|S_1|+\cdots+|S_k|}.
\]

The important condition is that the cases do not overlap. If a configuration appears in two cases, simple addition will double-count it.

Example: a code consists of exactly three characters, either all uppercase letters or all digits. If there are 26 uppercase letters and 10 digits, the number of codes is:

\[
26^3+10^3=17\,576+1\,000=18\,576.
\]

The two cases are disjoint because a string cannot simultaneously consist only of uppercase letters and only of digits.

### Multiplication principle

If a configuration is constructed in k steps, and at step i there are exactly \(n_i\) choices for every partial configuration already constructed, then the total number of configurations is:

\[
\boxed{n_1n_2\cdots n_k}.
\]

Example: a code has four positions, each position independently choosing a digit from 0 to 9 with repetition allowed. Each position has 10 choices:

\[
10\cdot10\cdot10\cdot10=10^4=10\,000.
\]

If the number of choices in a later step depends on a previous choice, we can still use the multiplication principle by counting choices per branch or splitting into suitable cases. One must not multiply fixed numbers of choices if they do not apply to every prefix.

## 4. Permutations and combinations

### Ordered permutations

The number of ways to select and arrange k distinct elements from n distinct elements is:

\[
\boxed{P(n,k)=\frac{n!}{(n-k)!}}.
\]

When arranging all n elements:

\[
P(n,n)=n!.
\]

For example, choosing a president, secretary, and treasurer from 8 people is a problem with distinct roles:

\[
P(8,3)=8\cdot7\cdot6=336.
\]

### Unordered combinations

The number of ways to choose k elements from n elements, disregarding order, is:

\[
\boxed{\binom nk=\frac{n!}{k!(n-k)!}}.
\]

For example, choosing a team of three people from eight people:

\[
\binom83=56.
\]

The difference between the two formulas is order. For a group of k distinct people, there are \(k!\) ways to arrange that group; hence:

\[
P(n,k)=\binom nk k!.
\]

### With repetition and without repetition

| Model | Number of configurations |
|---|---:|
| Sequence of length k, each position choosing one of n symbols, repetition allowed | \(n^k\) |
| Sequence of length k, choosing symbols without repetition and order matters | \(P(n,k)\) |
| Choosing k elements without repetition, order does not matter | \(\binom nk\) |
| Choosing k elements from n types, repetition allowed, order does not matter | \(\binom{n+k-1}{k}\) |

It is necessary to clearly identify the model before applying the table. For instance, a password is an ordered sequence; a team of people is an unordered set.

## 5. Counting constrained codes using the multiplication principle

**Problem.** A code has four decimal digits. The first digit cannot be 0 and digits cannot repeat. How many codes are there?

### Method 1: Choose position by position

- The first position has 9 choices: from 1 to 9.
- The second position has 9 choices: 9 unused digits remain, including 0.
- The third position has 8 choices.
- The fourth position has 7 choices.

By the multiplication principle:

\[
N=9\cdot9\cdot8\cdot7=4\,536.
\]

### Method 2: Count all and subtract codes starting with 0

Without the leading-digit constraint, the number of four-digit sequences without repetition is:

\[
P(10,4)=10\cdot9\cdot8\cdot7=5\,040.
\]

The number of sequences starting with 0 fixes the first digit and arranges three distinct digits from the remaining nine digits:

\[
P(9,3)=9\cdot8\cdot7=504.
\]

Therefore:

\[
N=P(10,4)-P(9,3)
=5\,040-504
=\boxed{4\,536}.
\]

Both methods give the same result. The first method clarifies the choices at each position; the second method checks by taking the full set minus the set violating the first condition.

## 6. Counting conditional teams by casework

**Problem.** A testing team of 4 people is chosen from 6 developers and 4 testers. The team must have at least 2 testers. Team members have no order.

### Method 1: Split by the number of testers

A valid team can have 2, 3, or 4 testers. Disjoint cases:

- Exactly 2 testers and 2 developers:

\[
\binom42\binom62=6\cdot15=90.
\]

- Exactly 3 testers and 1 developer:

\[
\binom43\binom61=4\cdot6=24.
\]

- Exactly 4 testers:

\[
\binom44\binom60=1.
\]

Adding the three cases:

\[
N=90+24+1=\boxed{115}.
\]

### Method 2: Complementary counting

Total number of 4-person teams from 10 people:

\[
\binom{10}{4}=210.
\]

Invalid teams have 0 or 1 tester:

- No testers: \(\binom40\binom64=1\cdot15=15\).
- Exactly 1 tester: \(\binom41\binom63=4\cdot20=80\).

Thus:

\[
N=\binom{10}{4}-\binom64-\binom41\binom63
=210-15-80
=\boxed{115}.
\]

The two cross-checked methods give the same result. Casework directly counts valid teams; complementary counting is often more concise when the invalid cases are easy to describe.

## 7. Complementary counting

If \(S\subseteq\Omega\), then:

\[
\boxed{|S|=|\Omega|-|\Omega\setminus S|}.
\]

This is the principle of complementary counting. It is especially useful when the validity condition is hard to count directly while the violation condition is simple.

For example, the number of bit strings of length 8 containing at least one pair of adjacent 1 bits can be computed as:

\[
2^8-\text{number of strings without two consecutive 1 bits}.
\]

We will compute the number of strings without two consecutive 1 bits using a recurrence in a later section.

One note: the complement must be taken within the exact universe \(\Omega\). If the universe already applies certain constraints, one must not subtract configurations violating conditions outside that scope or omit violating cases.

## 8. Inclusion–exclusion principle

When violation conditions can overlap, adding the sizes of each violating set will count a configuration multiple times. The inclusion–exclusion principle corrects for the intersections.

For two sets A and B:

\[
\boxed{|A\cup B|=|A|+|B|-|A\cap B|}.
\]

For three sets:

\[
\begin{aligned}
|A\cup B\cup C|
=&|A|+|B|+|C|\\
&-|A\cap B|-|A\cap C|-|B\cap C|\\
&+|A\cap B\cap C|.
\end{aligned}
\]

We add the individual sets, subtract pairwise intersections because they were counted twice, and then add back the triple intersection because it was subtracted too much.

### Example: Numbers from 1 to 30 divisible by 2 or 3

Let:

- A be the set of numbers divisible by 2.
- B be the set of numbers divisible by 3.

We have:

\[
|A|=\left\lfloor\frac{30}{2}\right\rfloor=15,
\qquad
|B|=\left\lfloor\frac{30}{3}\right\rfloor=10.
\]

The intersection of A and B consists of numbers divisible by 6:

\[
|A\cap B|=\left\lfloor\frac{30}{6}\right\rfloor=5.
\]

Therefore:

\[
|A\cup B|=15+10-5=\boxed{20}.
\]

### Checking via complementary counting

Among the first 30 positive integers, the numbers not divisible by 2 or 3 are those divisible by neither 2 nor 3. One can list those numbers or count by cycles of 6: in each group of six numbers, there are two numbers not divisible by 2 or 3 (of the form \(6k+1\) and \(6k+5\)). There are five groups of six numbers, so there are \(2\cdot5=10\) numbers not divisible by 2 or 3.

Hence the number of integers divisible by at least one of the two numbers is:

\[
30-10=20,
\]

matching the inclusion–exclusion result.

## 9. Bijection: counting by pairing configurations

A **bijection** between two sets S and T is a function that is both injective and surjective. Each element of S is paired with exactly one element of T and vice versa. If there exists a bijection:

\[
S\leftrightarrow T,
\]

then:

\[
\boxed{|S|=|T|}.
\]

This is a powerful counting method: instead of counting a hard set directly, we construct a pairing with a set whose size is already known.

### Example: Bit strings with exactly k 1 bits

Consider all bit strings of length n having exactly k positions containing bit 1. Each string uniquely determines the set of positions with bit 1:

\[
\{i: b_i=1\}\subseteq\{1,\ldots,n\}.
\]

This set of positions has exactly k elements. Conversely, each k-element subset uniquely determines a bit string by placing 1 at the positions in the set and 0 at the remaining positions.

The two mappings are inverses of each other, so there is a bijection. Therefore the number of strings is:

\[
\boxed{\binom nk}.
\]

For example, the number of bit strings of length 6 with exactly two 1 bits is:

\[
\binom62=15.
\]

Bijections help explain why the combination formula applies, rather than merely memorizing the formula.

## 10. Counting strings without two consecutive 1 bits using recurrence

Let \(a_n\) be the number of bit strings of length n containing no two consecutive 1 bits.

Consider the first character:

- If the first character is 0, the remainder is a valid string of length \(n-1\), giving \(a_{n-1}\) ways.
- If the first character is 1, the second character must be 0. The remainder after the first two characters is a valid string of length \(n-2\), giving \(a_{n-2}\) ways.

The two cases are disjoint and cover all valid strings. Therefore:

\[
\boxed{a_n=a_{n-1}+a_{n-2}}.
\]

Initial conditions:

\[
a_0=1,\qquad a_1=2.
\]

Here \(a_0=1\) because there is exactly one empty string; this convention keeps the recurrence relation consistent.

Compute sequentially:

| n | \(a_n\) | Explanation |
|---:|---:|---|
| 0 | 1 | Empty string |
| 1 | 2 | 0, 1 |
| 2 | 3 | 00, 01, 10 |
| 3 | 5 | \(2+3\) |
| 4 | 8 | \(3+5\) |
| 5 | 13 | \(5+8\) |
| 6 | 21 | \(8+13\) |
| 7 | 34 | \(13+21\) |
| 8 | 55 | \(21+34\) |

The total number of bit strings of length 8 is \(2^8=256\). The number of strings with at least one consecutive pair of 1s:

\[
256-55=\boxed{201}.
\]

This is a way of combining two methods: using a recurrence to count the complement, then subtracting the complement from the total.

## 11. Cross-checking the bit string problem by counting by the number of 1 bits

We can verify the result of 55 valid strings of length 8 by partitioning by the number of 1 bits.

If a string has exactly k 1 bits and no two consecutive 1 bits, the number of ways to choose positions is:

\[
\boxed{\binom{n-k+1}{k}}.
\]

To see the formula, let the positions of the 1 bits be:

\[
1\leq i_1<i_2<\cdots<i_k\leq n,
\]

and the non-adjacency condition requires \(i_{j+1}\geq i_j+2\). Set:

\[
j_r=i_r-(r-1).
\]

Then:

\[
1\leq j_1<j_2<\cdots<j_k\leq n-k+1.
\]

Therefore we only need to choose k positions out of \(n-k+1\) positions, giving \(\binom{n-k+1}{k}\) ways.

For n=8:

\[
\begin{aligned}
a_8
&=\sum_{k=0}^{4}\binom{8-k+1}{k}\\
&=\binom90+\binom81+\binom72+\binom63+\binom54\\
&=1+8+21+20+5\\
&=\boxed{55}.
\end{aligned}
\]

The result matches the recurrence. This is an independent cross-check: one method counts by the leading character, while the other groups by the total number of 1 bits.

## 12. Direct counting with a program to check small cases

For small configuration spaces, one can enumerate all configurations and count those satisfying the condition. Enumeration is not always the optimal solution, but it is very useful for checking formulas.

For example, counting bit strings of length n without two consecutive 1 bits:

~~~python
from itertools import product


def brute_force_count(n):
    valid = 0
    for bits in product((0, 1), repeat=n):
        has_adjacent_ones = any(
            bits[i] == 1 and bits[i + 1] == 1
            for i in range(n - 1)
        )
        if not has_adjacent_ones:
            valid += 1
    return valid


print(brute_force_count(8))  # 55
~~~

We can also check using the recurrence:

~~~python
def recurrence_count(n):
    if n == 0:
        return 1
    if n == 1:
        return 2

    previous_two = 1
    previous_one = 2

    for _ in range(2, n + 1):
        current = previous_one + previous_two
        previous_two = previous_one
        previous_one = current

    return previous_one


print(recurrence_count(8))  # 55
~~~

The two code snippets use two different approaches:

- Brute force iterates through all \(2^n\) strings and checks the condition.
- The recurrence only updates two previous values, using \(O(n)\) time and \(O(1)\) auxiliary space.

For small n, brute force is a useful reference check. For large n, the recurrence is far more efficient.

## 13. Cross-checking with case tables and counting invariants

A reliable count needs to guarantee three things:

1. **Completeness:** every valid configuration is included in some case.
2. **Disjointness:** a configuration is not counted in multiple cases, unless inclusion–exclusion has been used to adjust.
3. **Accurate counting within each case:** the formula or configuration-generation procedure must match the actual number of choices.

A case table helps check this:

| Problem | Case partition | Cross-check method |
|---|---|---|
| 4-digit code without repetition, first digit non-zero | Position by position | Total minus codes starting with 0 |
| 4-person team with at least 2 testers | By number of testers | Total teams minus teams with 0 or 1 tester |
| Numbers divisible by 2 or 3 | By condition sets | Inclusion–exclusion and complementary counting |
| Bit strings without 11 | By leading character | By number of 1 bits |

When two methods give different results, one should not immediately pick the preferred result. Re-check the configuration definition, case boundaries, whether repetition is allowed, and the calculation in each branch.

## 14. When are two counting methods not truly independent?

Two solutions may look different yet rely on the same wrong assumption. For example:

- The first method uses a combination formula.
- The second method rewrites that same combination formula in factorial form.

These two presentations are not two independent checks of the model.

A stronger cross-check should use two different perspectives:

- Direct position-by-position counting and complementary counting.
- Casework and inclusion–exclusion.
- Bijection and brute-force enumeration on small cases.
- Recurrence relation and combinatorial formula.

The goal is to check both the modeling and the arithmetic. If two methods differ only in notation yet rely on the same reasoning step, they can share the same error.

## 15. Counting configurations in computer science problems

### Test space

Suppose a test configuration selects values for three parameters:

- Parameter A has 4 choices.
- Parameter B has 3 choices.
- Parameter C has 5 choices.

If the choices are independent, the number of configurations is:

\[
4\cdot3\cdot5=60.
\]

If there is a constraint such as A and B cannot simultaneously choose their first value, we need to count the violating part and subtract it or split into cases. We cannot keep using the product 60 as if every combination were valid.

### Task assignment

If there are n distinct tasks and n distinct servers, each task is assigned to exactly one server and each server receives exactly one task, the number of assignments is:

\[
n!.
\]

If each server can receive multiple tasks and there is no requirement to use all servers, the model changes to the number of mappings from the task set to the server set:

\[
n^n.
\]

The two numbers differ because the one-to-one condition changed.

### System states

If a system has k independent Boolean variables, the number of states is:

\[
2^k.
\]

If some states are forbidden by constraints, we need to count the set of valid states. Complementary counting, recurrence, or inclusion–exclusion can help determine the size of the state space.

### Search complexity

If a brute-force algorithm inspects every configuration, the number of configurations is an important input for estimating runtime. For example, if there are \(2^n\) configurations, increasing n by 1 doubles the number of cases. A counting mistake turning \(2^n\) into \(n^2\) can lead to a completely wrong assessment of scalability.

## 16. Workflow for solving and cross-checking a counting problem

When given a new counting problem, one can follow these steps:

1. **Define the configuration:** state clearly what components make up a configuration.
2. **Determine distinguishability:** whether order, labels, and repetition matter.
3. **Write the universe set:** identify all configurations before applying constraints.
4. **Record the constraints:** translate wording into checkable conditions.
5. **Choose the first counting method:** multiplication principle, addition principle, permutations, combinations, or recurrence.
6. **Find a second counting method:** complement, inclusion–exclusion, bijection, or small-case enumeration.
7. **Check completeness and disjointness:** prove each configuration is counted the right number of times.
8. **Cross-check the result:** recompute independently or use a brute-force program for small sizes.
9. **Check boundaries:** try small parameters such as 0, 1, or cases where constraints make the set empty.
10. **Explain complexity:** if there is a counting program, analyze the number of configurations traversed and memory used.

## 17. Common mistakes

- **Not determining order:** using permutations for a team-selection problem overcounts by a factorial factor.
- **Ignoring the possibility of repetition:** the formula changes significantly between choosing with repetition and without repetition.
- **Multiplying non-independent choice counts:** the number of choices in a later step may depend on earlier steps.
- **Adding overlapping cases:** the direct addition principle applies only to disjoint cases.
- **Subtracting the complement from the wrong universe:** the full set must be identified accurately before removing configurations.
- **Using inclusion–exclusion while missing intersections:** when violation conditions overlap, intersections must be subtracted or added with the correct signs.
- **Counting one configuration multiple times through multiple generation orders:** canonical case splitting or removing meaningless order is needed.
- **Confusing necessary conditions with sufficient conditions:** a configuration satisfying a few conditions does not necessarily satisfy all constraints.
- **Using brute force for an overly large space:** enumeration can grow exponentially; use it only as a check at small sizes.
- **Believing two identical formulas are independent verification:** the two counting methods should rely on different arguments.

## 18. Self-check exercises

**Exercise 1.** A code consists of 5 characters, each character being a digit from 0 to 9 with repetition allowed. How many codes are there?

**Answer:** Each position has 10 independent choices:

\[
10^5=100\,000.
\]

**Exercise 2.** A code consists of 5 distinct digits, and the first digit cannot be 0. Count in two ways.

**Answer, method 1:** Choose position by position:

\[
9\cdot9\cdot8\cdot7\cdot6=27\,216.
\]

**Method 2:** Total sequences without repetition minus sequences starting with 0:

\[
P(10,5)-P(9,4)
=30\,240-3\,024
=27\,216.
\]

**Exercise 3.** Choose 3 people from 5 engineers and 4 analysts. The team must have at least one analyst. How many teams are there?

**Answer, method 1:** Split by the number of analysts:

\[
\binom41\binom52
+\binom42\binom51
+\binom43\binom50
=40+30+4=74.
\]

**Method 2:** Complementary counting:

\[
\binom93-\binom53=84-10=74.
\]

**Exercise 4.** Among integers from 1 to 60, how many numbers are divisible by 4 or 6?

**Answer:** Let A be the set divisible by 4, B be the set divisible by 6. Then:

\[
|A|=15,\quad |B|=10,\quad
|A\cap B|=\left\lfloor\frac{60}{12}\right\rfloor=5.
\]

By inclusion–exclusion:

\[
|A\cup B|=15+10-5=20.
\]

**Exercise 5.** Explain why the number of bit strings of length n with exactly k 1 bits equals \(\binom nk\).

**Answer:** Each string determines a set of k positions containing bit 1; each set of k positions also uniquely determines a string. This is a bijection with the k-element subsets of an n-position set.

**Exercise 6.** Let \(a_n\) be the number of bit strings of length n without two consecutive 1 bits. Set up the recurrence and compute \(a_5\).

**Answer:** Consider starting with 0 or 10:

\[
a_n=a_{n-1}+a_{n-2},
\qquad a_0=1,\ a_1=2.
\]

It follows that:

\[
a_2=3,\ a_3=5,\ a_4=8,\ a_5=\boxed{13}.
\]

**Exercise 7.** A system has 4 Boolean flags. How many states have at least one flag enabled? Compute in two ways.

**Answer, method 1:** Split by the number of enabled flags:

\[
\binom41+\binom42+\binom43+\binom44
=4+6+4+1=15.
\]

**Method 2:** Total number of states is \(2^4=16\), with only one state having no flags enabled:

\[
16-1=\boxed{15}.
\]

**Exercise 8.** A direct counting method and a complementary counting method yield two different results. State the checking steps before concluding that one of the two solutions is wrong.

**Answer:** Re-check the universe set, configuration definition, order, and possibility of repetition; determine whether the cases are disjoint; check whether the excluded set is truly the complement within the universe; recompute each branch and try brute-force enumeration at a small size. Then compare the two modeling approaches to find the missing assumption.

Counting configurations is a set-modeling problem before it is a formula-substitution problem. The addition and multiplication principles, permutations and combinations, complementary counting, inclusion–exclusion, bijections, and recurrences provide different perspectives. When two independent counting methods yield the same result and each proves completeness without double counting, we have a solid basis to trust the number and use it in state-space analysis, test design, or algorithm evaluation.
