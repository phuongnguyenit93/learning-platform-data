# Cardinality of finite sets and element counting

In **Computer Science Mathematical Foundations**, the cardinality of a set indicates how many distinct elements are in that set. The ability to count accurately is the foundation for analyzing the number of inputs, configurations, states, keys, paths, and the size of a search space. Instead of enumerating every case, we can use counting principles to compute quantities systematically.

This lesson focuses on finite sets and how to determine their cardinalities. We begin with the definition using bijections, then learn the sum rule, the product rule, complement counting, the inclusion-exclusion principle, permutations, k-permutations, combinations, and the number of subsets. Examples tied to character strings, software configurations, and data selection help show how these formulas are used in computer science.

## 1. Cardinality of a finite set

A set is **finite** if it can be paired one-to-one with the set of the first natural numbers consisting of a finite number of elements. If a set \(A\) has exactly \(n\) distinct elements, we say the cardinality of \(A\) is \(n\), denoted:

\[
|A|=n.
\]

A precise definition is: \(A\) has cardinality \(n\) when there exists a bijection from \(A\) to \(\{1,2,\ldots,n\}\). A bijection ensures that each element of \(A\) is paired with exactly one number and each number in the target set is paired with exactly one element.

For the empty set:

\[
|\varnothing|=0.
\]

For a set with only one element, such as \(A=\{x\}\), we have \(|A|=1\).

Example:

\[
A=\{red,green,blue\}\quad\Rightarrow\quad |A|=3.
\]

Listing order does not affect cardinality. The expressions \(\{red,green,blue\}\) and \(\{blue,red,green\}\) represent the same set, so they have the same cardinality.

### Repeated elements do not increase cardinality

A set only records distinct elements. Therefore:

\[
|\{2,2,3,3,3,5\}|=3.
\]

The set above has only three elements: 2, 3, and 5. This differs from a list or sequence, where each occurrence can occupy its own position. When counting data, one must determine whether the object being modeled is a set or a list before choosing a calculation method.

## 2. Counting by one-to-one pairing

Sometimes we do not need to list all elements directly. If the elements of two finite sets can be paired in a one-to-one correspondence without leaving any element out, the two sets have the same cardinality.

Two sets \(A\) and \(B\) have the same cardinality when there exists a bijection:

\[
f:A\rightarrow B.
\]

In that case:

\[
|A|=|B|.
\]

For example, consider the set of even positive integers not exceeding 10:

\[
E=\{2,4,6,8,10\}
\]

and the set:

\[
N=\{1,2,3,4,5\}.
\]

The function \(f(k)=2k\) pairs 1 with 2, 2 with 4, 3 with 6, 4 with 8, and 5 with 10. Each element of \(N\) is paired with exactly one element of \(E\), and every element of \(E\) is paired. Therefore:

\[
|E|=|N|=5.
\]

Proof by bijection is useful when elements are hard to count directly but can be paired with a familiar set. In this lesson, we consider finite sets; the bijection idea is also an important tool when studying the sizes of infinite sets in the next topic.

## 3. Direct counting and partitioning a set

For small sets, we can list each element. For larger sets, it is better to divide them into clear groups so as not to miss any element or count any twice.

A **partition** of a set \(A\) is a collection of pairwise disjoint subsets whose union equals \(A\). If:

\[
A=A_1\cup A_2\cup\cdots\cup A_k
\]

and the sets \(A_i\) are pairwise disjoint, then:

\[
|A|=|A_1|+|A_2|+\cdots+|A_k|.
\]

For example, a class has 30 students, of whom 18 study Java, 12 study Python, and nobody studies both courses. The two groups form a partition of the class, so the total number of students is:

\[
18+12=30.
\]

If some students study both courses, the two groups are no longer disjoint and cannot be added directly like that. We need to adjust using the inclusion-exclusion principle in a later section.

When counting by grouping, check two things: every object belongs to at least one group, and no object belongs to multiple groups if we intend to use direct addition.

## 4. Sum rule

The **sum rule** applies when a choice is made from one of several disjoint groups of options.

If \(A\) and \(B\) are two disjoint finite sets, meaning \(A\cap B=\varnothing\), then:

\[
|A\cup B|=|A|+|B|.
\]

In general, if \(A_1,\ldots,A_k\) are pairwise disjoint:

\[
\left|\bigcup_{i=1}^{k}A_i\right|
=\sum_{i=1}^{k}|A_i|.
\]

### Example: choosing an account type

An application allows creating a personal account using one of two non-overlapping code groups:

- 120 codes belong to the internal group.
- 80 codes belong to the customer group.

If the two code groups are disjoint, the total number of codes that can be issued is:

\[
120+80=200.
\]

The sum rule also applies to an “or” choice: choosing an option from the first group or an option from the second group. The important condition is that options must be categorized so that the same case is not counted multiple times.

### Multiple groups that may overlap

If the groups are not disjoint, adding cardinalities counts the overlapping elements multiple times. In that case, the repeated count must be removed. For two sets, the exact formula is presented in the section on the inclusion-exclusion principle.

## 5. Product rule

The **product rule** applies when a choice consists of multiple consecutive steps. If the first step has \(m\) ways and for each of those ways the second step has \(n\) ways, the total number of choice pairs is:

\[
m\cdot n.
\]

In set terminology, the number of elements in the Cartesian product of two finite sets is:

\[
|A\times B|=|A|\cdot|B|.
\]

For multiple steps with independent numbers of options:

\[
|A_1\times A_2\times\cdots\times A_k|
=\prod_{i=1}^{k}|A_i|.
\]

### Example: alphanumeric access code

Suppose a code has the form of one uppercase English letter followed by three digits. There are 26 choices for the letter and 10 choices for each digit position. If digit repetition is allowed, the number of codes is:

\[
26\cdot10\cdot10\cdot10=26\cdot10^3=26\,000.
\]

If digit repetition is not allowed, the number of choices is 10, 9, and 8 respectively, so:

\[
26\cdot10\cdot9\cdot8=18\,720.
\]

The two results differ because the repetition condition changes the number of choices in the subsequent steps.

### Choice tree

When a problem has multiple steps, a choice tree helps verify the product rule. Each branch represents a choice; the number of paths from the root to the leaves is the number of complete outcomes.

For example, if you choose one of 2 environments (test, production), then choose one of 3 deployment regions, there are \(2\cdot3=6\) configurations:

```mermaid
flowchart TD
    A[Cấu hình triển khai] --> B[Test]
    A --> C[Production]
    B --> D[Test - vùng 1]
    B --> E[Test - vùng 2]
    B --> F[Test - vùng 3]
    C --> G[Production - vùng 1]
    C --> H[Production - vùng 2]
    C --> I[Production - vùng 3]
```

The product rule still works when the number of choices at a later step depends on an earlier choice, provided that we multiply by the exact conditional number of options at each branch. If the numbers of options differ across branches, add the number of leaves of each branch instead of multiplying by a single common number.

## 6. Counting by complement

When the set to be counted is hard to describe directly but its complement is easy to count, we can count the entire domain and subtract the number of unwanted cases.

If \(A\subseteq U\) and \(U\) is finite:

\[
|A|=|U|-|U\setminus A|.
\]

### Example: binary strings with at least one 1 bit

There are \(2^n\) binary strings of length \(n\), because each position has two choices, 0 or 1.

To count strings with at least one 1 bit, we take all strings and subtract the strings with no 1 bit. There is only one string consisting entirely of 0s, so:

\[
2^n-1.
\]

For \(n=5\), there are:

\[
2^5-1=31
\]

binary strings with at least one 1 bit.

Counting by complement is especially useful for conditions like “at least one,” “not all,” or “at least one violating position,” when the opposite case is simpler.

## 7. Inclusion-exclusion principle

When two sets share common elements, adding their cardinalities counts the intersection twice. We must subtract the intersection once:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

This is the **inclusion-exclusion principle** for two finite sets.

### Example: users subscribed to two services

Out of 100 users:

- 60 users subscribe to the email service, set \(E\).
- 45 users subscribe to the SMS service, set \(S\).
- 20 users subscribe to both.

The number of users subscribed to at least one service is:

\[
|E\cup S|=60+45-20=85.
\]

If we add 60 and 45 without subtracting 20, the users subscribed to both are counted twice.

The number of users subscribed only to email is:

\[
|E\setminus S|=|E|-|E\cap S|=60-20=40.
\]

The number of users not subscribed to any service in the domain of 100 users is:

\[
100-|E\cup S|=100-85=15.
\]

### Three sets

For three sets \(A,B,C\), we add the cardinalities of the individual sets, subtract the pairwise intersections, and add back the three-way intersection:

\[
\begin{aligned}
|A\cup B\cup C|
={}&|A|+|B|+|C|\\
&-|A\cap B|-|A\cap C|-|B\cap C|\\
&+|A\cap B\cap C|.
\end{aligned}
\]

This formula corrects the duplicate counts at each level of overlap. For more sets, the principle continues with alternating plus and minus signs over the intersections of non-empty subsets.

## 8. Factorials and ordering

For a positive integer \(n\), the **factorial** of \(n\) is the product of positive integers from 1 to \(n\):

\[
n!=n(n-1)\cdots2\cdot1.
\]

Convention:

\[
0!=1.
\]

Factorials appear when arranging distinct objects. For \(n\) different objects, the number of ways to arrange all of them in \(n\) positions is:

\[
n!.
\]

Reason: the first position has \(n\) choices, the second position has \(n-1\) remaining, continuing until the last position has 1 choice left. By the product rule, the number of ways is \(n(n-1)\cdots1\).

For example, arranging 4 distinct tasks in a queue has:

\[
4!=4\cdot3\cdot2\cdot1=24
\]

different orderings.

If there are identical indistinguishable objects, the formula \(n!\) overcounts the ways of swapping identical objects. With \(n\) positions consisting of repeated groups of sizes \(n_1,n_2,\ldots,n_k\), whose sum equals \(n\), the number of distinct arrangements is:

\[
\frac{n!}{n_1!n_2!\cdots n_k!}.
\]

## 9. Permutations: ordered selection

When choosing \(k\) different objects from \(n\) objects and the order of selection matters, we use **k-permutations of \(n\)**:

\[
P(n,k)=\frac{n!}{(n-k)!},\qquad 0\leq k\leq n.
\]

There are \(n\) ways to choose the first position, \(n-1\) ways to choose the second position, and so on until \(k\) objects have been chosen.

For example, from 5 different services, choose 3 services to assign to three priority slots (first, second, third). Since order matters:

\[
P(5,3)=5\cdot4\cdot3=60.
\]

If repetition is allowed and each position can take any one of \(n\) values, the number of sequences of length \(k\) is:

\[
n^k.
\]

For example, a 4-digit PIN has \(10^4=10\,000\) possibilities if repeated digits and leading 0s are allowed.

## 10. Combinations: unordered selection

When choosing \(k\) different objects from \(n\) objects where order does not matter, we use **k-combinations of \(n\)**:

\[
\binom{n}{k}=\frac{n!}{k!(n-k)!},\qquad 0\leq k\leq n.
\]

The formula comes from k-permutations: each group of \(k\) objects can be ordered in \(k!\) different ways. Since we only care about the chosen group, we need to divide \(P(n,k)\) by \(k!\):

\[
\binom{n}{k}=\frac{P(n,k)}{k!}.
\]

### Example: choosing a testing team

A team has 8 engineers and needs to choose 3 people for a testing group. If the members have the same role and selection order does not matter, the number of groups is:

\[
\binom{8}{3}
=\frac{8!}{3!\,5!}
=56.
\]

If we need to choose a team lead, a deputy lead, and a third member, the roles are different so the order of role assignment matters; in that case use permutations:

\[
P(8,3)=8\cdot7\cdot6=336.
\]

### Symmetry of combinations

Choosing \(k\) elements to include in a group is equivalent to choosing \(n-k\) elements to leave outside the group. Therefore:

\[
\binom{n}{k}=\binom{n}{n-k}.
\]

Some boundary values:

\[
\binom{n}{0}=1,\qquad
\binom{n}{n}=1,\qquad
\binom{n}{1}=n.
\]

## 11. Counting subsets

Each subset of a set \(A\) is formed by deciding separately for each element: include it or do not include it in the subset. If \(|A|=n\), each element has two choices, so:

\[
|\mathcal{P}(A)|=2^n.
\]

For example, a product has 4 independent on/off options. Each configuration is a subset of the set of options and there are:

\[
2^4=16
\]

configurations.

The number of subsets with exactly \(k\) elements is:

\[
\binom{n}{k}.
\]

Therefore, the total number of subsets can also be computed by summing the number of subsets by size:

\[
\sum_{k=0}^{n}\binom{n}{k}=2^n.
\]

This formula states that every subset has a size from 0 to \(n\), and the groups by size form a partition of the power set.

## 12. Dirichlet principle (pigeonhole principle)

The **Dirichlet principle**, also known as the pigeonhole principle, states that if more than \(n\) objects are placed into \(n\) compartments, then at least one compartment contains two or more objects.

Basic form:

If \(|A|>|B|\) and there is a function assigning each element of \(A\) to an element of \(B\), then the assignment cannot be one-to-one; at least two elements of \(A\) must be assigned to the same element of \(B\).

### Example: birth months

In a group of 13 people, each person has a birth month belonging to the set of 12 months. Because 13 people are distributed into 12 month groups, at least two people have the same birth month.

### General form

If \(N\) objects are distributed into \(k\) compartments, there exists at least one compartment containing at least:

\[
\left\lceil\frac{N}{k}\right\rceil
\]

objects.

For example, distribute 25 tasks across 4 processing machines. At least one machine receives:

\[
\left\lceil\frac{25}{4}\right\rceil=7
\]

tasks. This principle is often used to prove the existence of a collision, repeated elements, or a group of sufficiently large size without needing to identify that specific group.

## 13. Choosing the right counting formula

Before applying a formula, answer three questions:

1. **How many steps or choice groups are there?** If choosing one case from disjoint groups, consider the sum rule. If building one outcome through multiple steps, consider the product rule.
2. **Is repetition allowed?** If not, the number of choices in later steps usually decreases. If yes, the number of choices can remain the same at each position.
3. **Does order matter?** If yes, use permutations or k-permutations. If no, use combinations or subset counting.

The table below summarizes common situations:

| Problem | Formula | Condition |
|---|---|---|
| Union of two disjoint sets | \(|A|+|B|\) | \(A\cap B=\varnothing\) |
| Union of any two sets | \(|A|+|B|-|A\cap B|\) | Subtract the intersection counted twice |
| Forming a pair from two sets | \(|A|\cdot|B|\) | Each outcome is an ordered pair |
| Arranging \(n\) distinct objects | \(n!\) | Use all objects, order matters |
| Choosing and ordering \(k\) from \(n\) | \(P(n,k)\) | No repetition, order matters |
| Choosing \(k\) from \(n\) | \(\binom{n}{k}\) | No repetition, order does not matter |
| Sequence of length \(k\) from \(n\) values | \(n^k\) | Repetition allowed, order matters |
| All subsets of \(n\) elements | \(2^n\) | Each element is chosen or not |
| Counting by complement | \(|U|-|A|\) | \(A\subseteq U\), \(U\) finite |

## 14. Applications in computer science

Counting principles help quantify data sizes and search spaces before implementing algorithms.

### Counting strings and passwords

If an alphabet has \(m\) characters and strings have length \(k\) with repetition allowed, the number of strings is \(m^k\). If repetition is not allowed and \(k\leq m\), the number of strings is:

\[
P(m,k)=\frac{m!}{(m-k)!}.
\]

This result indicates the number of cases that must be examined in a brute-force search. As length increases, the candidate space can grow very rapidly.

### Counting feature configurations

If there are \(n\) independent Boolean flags, each flag on or off, the number of configurations is \(2^n\). With 10 flags, there are 1,024 configurations. If the flags have dependency constraints, the number of valid configurations is the number of subsets satisfying the constraints and does not exceed \(2^n\).

### Counting paths and choices

If a workflow has steps with numbers of options \(a_1,a_2,\ldots,a_k\) respectively, and all combinations are permitted, the total number of workflows is:

\[
a_1a_2\cdots a_k.
\]

If branches have conditions or are mutually exclusive, one must split into cases and add the number of valid outcomes of each branch. Modeling conditions accurately is often more important than memorizing formulas.

### Connection to algorithm complexity

A brute-force algorithm over \(2^n\) subsets has a candidate count that grows exponentially. An algorithm examining every possible pair of elements has a pair count that grows quadratically. Set cardinality and counting principles help determine the number of candidates an algorithm may have to process, thereby supporting time and memory analysis.

## 15. Common mistakes in counting

| Mistake | Fix |
|---|---|
| Counting repeated elements as different elements in a set | Count only distinct values. If occurrences need to be counted, model with a list or multiset. |
| Adding two overlapping groups | Use the inclusion-exclusion formula or partition into disjoint groups. |
| Multiplying option counts without considering conditions in later steps | Compute actual choices at each step or add across branches. |
| Confusing permutations with combinations | Ask whether changing the order produces a different outcome. |
| Forgetting the empty case when counting subsets | The empty set is always a subset; hence there are \(2^n\), not \(2^n-1\), subsets. |
| Not checking whether repetition is allowed | State clearly whether an element can appear multiple times before choosing a formula. |
| Counting outcomes that violate constraints | Specify the domain and validity conditions before counting; use complement or inclusion-exclusion when appropriate. |

## 16. Self-check

**Question 1.** What is the cardinality of the set \(A=\{1,1,2,3,3,3\}\)?

**Hint:** The set has only three distinct elements 1, 2, and 3, so \(|A|=3\).

**Question 2.** A configuration consists of one of 4 operating systems and one of 3 deployment regions. How many configurations are there if all combinations are valid?

**Hint:** Use the product rule: \(4\cdot3=12\).

**Question 3.** There are 30 users, 18 enable email, 12 enable SMS, and 5 enable both. How many users enable at least one channel?

**Hint:** \(18+12-5=25\) users.

**Question 4.** How many ways are there to choose 2 people from 6 people if order does not matter?

**Hint:** Use combinations: \(\binom{6}{2}=15\).

**Question 5.** How many 3-digit codes are there if repetition is allowed and the first digit can be 0?

**Hint:** Each position has 10 choices, so there are \(10^3=1,000\) codes.

**Question 6.** How many subsets of exactly 2 elements does a 5-element set have?

**Hint:** There are \(\binom{5}{2}=10\) subsets.

**Question 7.** If 19 tasks are distributed across 6 processing machines, at least how many tasks must at least one machine receive?

**Hint:** By the Dirichlet principle, at least one machine receives \(\lceil19/6\rceil=4\) tasks.

## 17. Connecting to upcoming topics

The cardinality of finite sets is the foundation for studying infinite sets and comparing their sizes. Bijections give us a way to recognize when two sets have the same cardinality; the sum and product rules break a complex counting problem into small parts; permutations and combinations describe ordered and unordered selections.

In computer science, these tools help estimate the number of records, configurations, states, strings, and candidates an algorithm must process. When solving a counting problem, clearly identify the set to be counted, check whether elements are distinct, see if groups overlap, determine order and repetition allowance, and only then select a formula. That approach makes counting results well-grounded and verifiable.