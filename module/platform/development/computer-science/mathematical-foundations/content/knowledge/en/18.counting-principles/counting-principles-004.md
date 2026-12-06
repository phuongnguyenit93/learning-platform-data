# Complementary counting to avoid complex direct counts

In many counting problems, we need to determine the number of objects satisfying a condition such as “has at least one”, “appears one or more times”, “is not isolated”, or “is not divisible by some number”. Counting objects that satisfy the condition directly sometimes forces us to split into many overlapping cases, which easily leads to omissions or double counting.

An often cleaner approach is **complementary counting**: determine the entire space of possible objects, count those objects that do not satisfy the condition, and then subtract that count from the total. This method is especially effective when the complement has a simple structure, such as only one all-zero string, a subset not containing designated elements, or a graph with no edges.

This lesson belongs to the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Modeling the counting space accurately and reasoning with sets helps develop skills in proving correctness, analyzing algorithms, and solving discrete problems.

After this lesson, learners can:

- Identify a finite sample space suitable for a counting problem.
- Represent the condition to be counted as a subset of the sample space.
- Use the complement formula to count objects satisfying a condition.
- Recognize when complementary counting is simpler than direct counting.
- Handle “at least one” and “no object” conditions.
- Combine the complement with the sum rule and the inclusion–exclusion principle when forbidden cases intersect.
- Verify results by checking boundary cases and using an independent counting method.

## 1. Sample space and target set to count

To count accurately, we must first clearly identify **which objects are being counted**.

Let \(U\) be a finite set consisting of all objects allowed to be considered. We call \(U\) the **sample space** or **universal set** of the problem. If the condition to be counted is \(P\), set:

\[
A=\{x\in U\mid x\text{ satisfies condition }P\}.
\]

The number of objects satisfying the condition is the cardinality of the set \(A\), denoted \(|A|\).

For example, consider all binary strings of length 3:

\[
U=\{000,001,010,011,100,101,110,111\}.
\]

There are \(2^3=8\) strings. If \(A\) is the set of strings with at least one digit 1, then:

\[
A=\{001,010,011,100,101,110,111\}.
\]

Therefore \(|A|=7\).

Stating \(U\) clearly is very important. If we change the string length, alphabet, vertex set of a graph, or codomain of a function, the number of objects in the sample space also changes.

### 1.1. Complement of a set

For \(A\subseteq U\), the **complement of \(A\) in \(U\)** is the set of elements in \(U\) that are not in \(A\):

\[
A^c=U\setminus A
=\{x\in U\mid x\notin A\}.
\]

Complement notation can also be written as \(\overline A\) or \(U-A\), depending on the text. In this lesson, \(A^c\) is always understood as the complement relative to the defined sample space \(U\).

For example, if \(U\) is the set of binary strings of length 3 and \(A\) is the strings with at least one digit 1, then:

\[
A^c=\{000\}.
\]

The complement consists precisely of those strings that do not satisfy the condition “has at least one digit 1”.

### 1.2. The complement forms a partition

The two sets \(A\) and \(A^c\) have the properties:

\[
A\cap A^c=\varnothing
\]

and:

\[
A\cup A^c=U.
\]

That means every object in \(U\) lies in exactly one of the two sets: it either satisfies \(P\), or does not satisfy \(P\). No object is omitted or belongs to both sets simultaneously.

Because \(U\) is finite, the sum rule for two disjoint sets gives:

\[
|U|=|A|+|A^c|.
\]

This yields the complementary counting formula:

\[
\boxed{|A|=|U|-|A^c|.}
\]

This is the foundational formula of the method.

### 1.3. Small example by listing

In the set:

\[
U=\{1,2,3,4,5,6,7,8,9,10\},
\]

let \(A\) be the set of numbers not divisible by 2. The complement is the set of numbers divisible by 2:

\[
A^c=\{2,4,6,8,10\}.
\]

Since \(|U|=10\) and \(|A^c|=5\), we have:

\[
|A|=10-5=5.
\]

The result is the numbers \(1,3,5,7,9\).

In this small example, direct listing is also easy. When \(U\) has millions or billions of objects, describing the complement often helps us count without having to list every object.

## 2. Complementary counting formula and conditions of use

Suppose \(U\) is a finite set and \(A\subseteq U\). Then:

\[
\boxed{|A|=|U|-|U\setminus A|.}
\]

There are three requirements to check before applying it:

1. **The sample space must be completely defined.** Every valid object of the problem must appear in \(U\), and objects outside the scope must not be included.
2. **The condition to be counted must be clearly defined.** Every object in \(U\) must be classified as either satisfying or not satisfying the condition.
3. **The number of objects in the complement must be countable.** The method is useful when \(|U\setminus A|\) is easier to compute than \(|A|\).

For example, if we need to count the number of strings of length \(n\) with at least one digit 1, the total number of strings is easy to compute. The complement has only one all-zero string. Conversely, if the condition is “has exactly one digit 1”, the complement consists of strings with no digit 1 or at least two digits 1; the complement may be harder to count than direct counting.

### 2.1. The sample space must be finite

The formula:

\[
|A|=|U|-|A^c|
\]

is used directly in finite counting problems. If \(U\) is infinite, one cannot arbitrarily take “infinity minus infinity” to deduce a count. In that case, other tools are needed, such as bijections, set cardinality, or analytic methods depending on the problem.

### 2.2. The sample space must not change between the two counts

Both \(|U|\) and \(|A^c|\) must be computed on the same sample space.

For example, when counting strings of length 5 over an alphabet of 10 characters:

- The total number of strings is \(10^5\).
- The number of strings not containing the special character \(x\) is \(9^5\).

One must not take the total number of strings of length 5 minus the number of strings of length 4 not containing \(x\), because the two terms do not count objects in the same sample space.

### 2.3. The complement is the part “not satisfying the entire condition”

If condition \(P\) is “there is at least one element having property \(Q\)”, then the negation of \(P\) is “no element has property \(Q\)”.

This is logical negation:

\[
\neg(\exists x\ Q(x))\iff\forall x\ \neg Q(x).
\]

Examples:

- “Has at least one digit 0” has complement “has no digit 0”.
- “Has at least one edge” has complement “has no edges”.
- “Has at least one element chosen from \(S\)” has complement “chooses no element of \(S\)”.

Accurately translating the condition into its negation is often the most important step of the problem.

## 3. Counting objects with at least one element satisfying a condition

A very common problem pattern is counting configurations that have **at least one** element with a certain property. Direct counting may require splitting into cases with 1, 2, 3, ... elements satisfying the condition. The complement often turns the problem into a single simple case: no element satisfies the condition.

### 3.1. Binary strings with at least one digit 1

A binary string of length \(n\) has \(n\) positions, each with two choices 0 or 1. By the product rule, the total number of strings is:

\[
|U|=2^n.
\]

Let \(A\) be the set of strings with at least one digit 1. The complement \(A^c\) is the set of strings with no digit 1, consisting of only one string:

\[
00\ldots0.
\]

Since \(|A^c|=1\), we get:

\[
\boxed{|A|=2^n-1.}
\]

Example with \(n=4\):

\[
|A|=2^4-1=15.
\]

There are 16 binary strings of length 4; only the string 0000 has no digit 1.

### 3.2. Binary strings with at least one digit 0

Similar reasoning. The total number of strings is \(2^n\). The complement of the set of strings with at least one digit 0 is the set of strings with no digit 0, consisting only of the all-1 string.

Thus the number of strings with at least one digit 0 is:

\[
\boxed{2^n-1.}
\]

Point to note: the complement of “has at least one 0” is “every position is 1”, not “every position is 0”.

### 3.3. Strings over a general alphabet

Given an alphabet \(\Sigma\) with \(q\) characters. The number of strings of length \(n\) is:

\[
q^n.
\]

Choose a special character \(x\in\Sigma\). Let \(A\) be the set of strings with at least one occurrence of \(x\).

The complement consists of strings that do not contain \(x\). Each position has only \(q-1\) choices left, so:

\[
|A^c|=(q-1)^n.
\]

Therefore:

\[
\boxed{|A|=q^n-(q-1)^n.}
\]

For example, how many strings of length 6 over the 26-letter alphabet have at least one letter a?

\[
26^6-25^6.
\]

There is no need to split into cases with exactly 1, 2, 3, 4, 5, or 6 letter a's.

### 3.4. Having at least one character belonging to a character group

Suppose an alphabet has \(q\) characters, including a group \(S\) of \(r\) characters. We want to count strings of length \(n\) that have at least one character belonging to \(S\).

The complement is strings that do not use any character in \(S\). Each position has \(q-r\) choices left. Therefore:

\[
|U|=q^n,\qquad |A^c|=(q-r)^n.
\]

It follows that:

\[
\boxed{|A|=q^n-(q-r)^n.}
\]

For example, the alphabet consists of the 10 digits from 0 to 9. The number of strings of length 5 with at least one digit belonging to the set \(\{0,1,2\}\) is:

\[
10^5-7^5.
\]

The formula assumes positions are independent and character repetition is allowed. If the problem forbids repetition or has a first-position constraint, the sample space and complement must be adjusted.

## 4. Counting subsets with at least one chosen element

Given a set \(U\) with \(n\) elements. Each element has two states: chosen or not chosen. Therefore, the total number of subsets is:

\[
2^n.
\]

### 4.1. Non-empty subsets

Let \(A\) be the set of non-empty subsets of \(U\). The complement of \(A\) in the set of all subsets contains only the empty set \(\varnothing\).

Therefore:

\[
|A|=2^n-1.
\]

Thus the number of non-empty subsets of an \(n\)-element set is:

\[
\boxed{2^n-1.}
\]

For example, a set with 5 elements has:

\[
2^5-1=31
\]

non-empty subsets.

### 4.2. Subsets containing at least one element from a designated set

Given \(U\) with \(n\) elements and \(S\subseteq U\) with \(k\) elements. We need to count the number of subsets \(X\subseteq U\) such that:

\[
X\cap S\ne\varnothing.
\]

The total number of subsets of \(U\) is \(2^n\).

The complement is the subsets \(X\) that contain no element of \(S\), meaning:

\[
X\subseteq U\setminus S.
\]

The set \(U\setminus S\) has \(n-k\) elements, so it has \(2^{n-k}\) subsets. Thus:

\[
\boxed{2^n-2^{n-k}.}
\]

For example, a group has 8 people, of whom 3 are marked as members of the support team. The number of ways to choose any subgroup with at least one support team member is:

\[
2^8-2^{8-3}=256-32=224.
\]

The result includes both subgroups with one support member and subgroups with multiple support members, and also allows choosing the empty group in the initial sample space; the empty group lies in the complement.

### 4.3. Subsets containing at least one element but with a fixed size

If the subset to be chosen has exactly \(m\) elements and must contain at least one element belonging to \(S\), the complement can be used by the same principle.

The total number of subsets of size \(m\) is:

\[
\binom{n}{m}.
\]

The number of subsets of size \(m\) containing no element of \(S\) is:

\[
\binom{n-k}{m}.
\]

Thus the number of subsets of size \(m\) with at least one element belonging to \(S\) is:

\[
\boxed{\binom{n}{m}-\binom{n-k}{m}.}
\]

The convention \(\binom{a}{m}=0\) when \(m>a\) or \(m<0\) allows the formula to apply consistently in boundary cases.

For example, from 10 people where 4 belong to a specialist group, choose 3 people such that there is at least one person from the specialist group:

\[
\binom{10}{3}-\binom{6}{3}=120-20=100.
\]

Direct counting must consider having 1, 2, or 3 people from the specialist group. The complement only needs to count groups consisting entirely of people outside the specialist group.

## 5. Counting functions with at least one used value

The complement method is also very useful when counting functions between two finite sets.

Given a domain \(X\) with \(m\) elements and a codomain \(Y\) with \(q\) elements. Each element of \(X\) has \(q\) choices for its image. By the product rule, the total number of functions \(f:X\to Y\) is:

\[
q^m.
\]

### 5.1. Functions attaining a specific target value at least once

Choose an element \(y_0\in Y\). Let \(A\) be the set of functions for which there is at least one \(x\in X\) such that \(f(x)=y_0\).

The complement is the functions that never attain the value \(y_0\). Then each element of \(X\) has only \(q-1\) choices for its image, so the number of functions in the complement is:

\[
(q-1)^m.
\]

Therefore:

\[
\boxed{|A|=q^m-(q-1)^m.}
\]

For example, the number of functions from a 4-element set to a 3-element set where at least one source element is mapped to the target value \(y_0\) is:

\[
3^4-2^4=81-16=65.
\]

### 5.2. Non-surjective functions

A function \(f:X\to Y\) is **surjective** if every element of \(Y\) is the image of at least one element in \(X\).

Therefore, a non-surjective function is a function that omits at least one target value. Let \(A\) be the set of non-surjective functions. The complement of \(A\) is the set of surjective functions.

Formula:

\[
|A|=q^m-|\{\text{surjective functions }X\to Y\}|.
\]

However, the number of surjective functions usually cannot be counted by a single simple multiplication. If we want to count non-surjective functions, we may need the inclusion–exclusion principle to handle omitting one or more target values.

Key takeaway: **using the complement does not automatically make a problem easier**. It only shifts the problem to the remaining part; we must check whether the remaining part is easy to count.

## 6. Counting graphs with at least one edge

A simple undirected graph on \(n\) vertices may or may not have each edge between two distinct vertices. The number of vertex pairs is:

\[
\binom{n}{2}.
\]

Each pair has two independent choices, so the number of labeled simple undirected graphs on \(n\) vertices is:

\[
2^{\binom{n}{2}}.
\]

### 6.1. Graphs with at least one edge

Let \(A\) be the set of graphs with at least one edge. The complement consists only of the graph with no edges, also called the empty graph. With a fixed and labeled vertex set, there is only one empty graph.

Therefore:

\[
\boxed{|A|=2^{\binom{n}{2}}-1.}
\]

For example, with \(n=4\), there are \(\binom42=6\) vertex pairs, for a total of \(2^6=64\) graphs. There are 63 graphs containing at least one edge.

### 6.2. Graphs with at least one edge connected to a designated vertex

Choose a vertex \(v\). There are \(n-1\) potential edges connecting \(v\) to the remaining vertices.

We want to count the number of graphs with at least one edge incident to \(v\), meaning \(v\) is not isolated.

The total number of graphs is:

\[
2^{\binom n2}.
\]

The complement is graphs in which \(v\) is isolated. When removing edges incident to \(v\), only edges among the other \(n-1\) vertices remain, with:

\[
2^{\binom{n-1}{2}}
\]

ways to choose.

Thus the number of graphs in which \(v\) is not isolated is:

\[
\boxed{
2^{\binom n2}-2^{\binom{n-1}{2}}.
}
\]

This is an example showing that the complement can be simpler than directly counting graphs by the number of edges incident to \(v\).

## 7. When the complement consists of multiple forbidden cases

Some problems require an object to satisfy multiple conditions simultaneously. The complement is then often the union of multiple violating sets.

Suppose the validity condition is:

- Does not violate condition \(P_1\).
- Does not violate condition \(P_2\).
- ...
- Does not violate condition \(P_k\).

Let \(B_i\) be the set of objects violating condition \(P_i\). The set of invalid objects is:

\[
B_1\cup B_2\cup\cdots\cup B_k.
\]

The number of valid objects is:

\[
\boxed{
|U|-\left|B_1\cup B_2\cup\cdots\cup B_k\right|.
}
\]

If the sets \(B_i\) are pairwise disjoint, the number of violating objects equals the sum of the cardinalities:

\[
|B_1\cup\cdots\cup B_k|
=|B_1|+\cdots+|B_k|.
\]

However, if the violating cases intersect, adding directly will count an object multiple times. In that case, the inclusion–exclusion principle must be used.

### 7.1. Two forbidden conditions that may intersect

Let \(U\) be the set of strings of length \(n\) over the alphabet \(\Sigma\), with \(q\) characters. Suppose there are two disjoint character groups:

- \(S_1\) has \(r_1\) characters.
- \(S_2\) has \(r_2\) characters.

We need to count strings that have at least one character belonging to \(S_1\) and at least one character belonging to \(S_2\).

Set:

- \(B_1\): strings containing no character belonging to \(S_1\).
- \(B_2\): strings containing no character belonging to \(S_2\).

The set of invalid strings is \(B_1\cup B_2\). By inclusion–exclusion:

\[
|B_1\cup B_2|
=|B_1|+|B_2|-|B_1\cap B_2|.
\]

We have:

\[
|B_1|=(q-r_1)^n,
\]

\[
|B_2|=(q-r_2)^n,
\]

and because the two character groups are disjoint:

\[
|B_1\cap B_2|=(q-r_1-r_2)^n.
\]

The number of valid strings is:

\[
\boxed{
q^n-(q-r_1)^n-(q-r_2)^n+(q-r_1-r_2)^n.
}
\]

### 7.2. Example of a password with at least one uppercase letter and one digit

Suppose a password has length \(n\), formed from a character set consisting of:

- 26 lowercase letters.
- 26 uppercase letters.
- 10 digits.

Total \(q=62\) characters. We need to count strings with at least one uppercase letter and at least one digit.

Let:

- \(B_1\): no uppercase letters, number of ways is \(36^n\).
- \(B_2\): no digits, number of ways is \(52^n\).
- \(B_1\cap B_2\): neither uppercase letters nor digits, only lowercase letters, number of ways is \(26^n\).

Thus the number of valid strings is:

\[
\boxed{62^n-36^n-52^n+26^n.}
\]

If counting directly, we would have to classify by the number of uppercase letters, the number of digits, and the positions of each type. Complementary counting combined with inclusion–exclusion avoids lengthy classification.

This formula assumes every character can appear at any position and repetition is allowed. If the password has other rules, such as the first character cannot be a digit or repetition is not allowed, the corresponding counting terms must be reconstructed.

## 8. Connection between complement and probability

If an element is chosen uniformly at random from a finite set \(U\), the probability that an element belongs to \(A\) is:

\[
P(A)=\frac{|A|}{|U|}.
\]

Since \(A\) and \(A^c\) partition \(U\), we have:

\[
P(A)+P(A^c)=1.
\]

It follows that:

\[
\boxed{P(A)=1-P(A^c).}
\]

This is the complement rule for probability.

For example, choose a binary string of length \(n\) at random. The probability that the string has at least one digit 1 is:

\[
1-\frac{1}{2^n},
\]

because there is only one all-zero string out of a total of \(2^n\) strings.

Probability and counting are closely related, but must be distinguished:

- Counting elements: the result is an integer \(|A|\).
- Probability: the result is the ratio between the number of favorable cases and the total number of cases under uniform selection.

If elements are not chosen with equal probability, one cannot divide the count by the total count to compute the probability.

## 9. Procedure for solving problems using the complement

When encountering a counting problem, the following procedure can be used.

**Step 1 — Identify the object.** Write clearly what components an object is formed from: string, subset, function, graph, integer, or another configuration.

**Step 2 — Determine the sample space \(U\).** Count the total number of possible objects without applying the condition to be counted.

**Step 3 — Write the condition to be counted in words and symbols.** For example, “there is at least one position having property \(P\)” corresponds to the existence of a position satisfying \(P\).

**Step 4 — Negate the condition.** Use quantifier and propositional negation rules. “At least one” becomes “none”; “all” becomes “at least one element does not”.

**Step 5 — Evaluate difficulty.** Compare direct counting with complementary counting. Choose the part with the simpler structure.

**Step 6 — Count the complement.** Use the product rule, sum rule, combinations, or appropriate tools.

**Step 7 — Handle intersections.** If the invalid part is a union of multiple sets and they can intersect, use inclusion–exclusion or partition into disjoint cases.

**Step 8 — Take the difference and verify.** Compute \(|U|-|A^c|\), check that the result is non-negative, does not exceed \(|U|\), and test boundary cases.

### 9.1. How to write a verifiable solution

A good solution should state four things completely:

1. How many elements the sample space has.
2. Which objects belong to the complement.
3. Why the complementary counting formula is valid.
4. The final subtraction giving the desired result.

For example, for binary strings of length \(n\) with at least one digit 1:

- The sample space has \(2^n\) strings.
- Strings with no digit 1 consist only of the all-0 string.
- The complement has exactly 1 element.
- The desired number of strings is \(2^n-1\).

This solution explains both the model and the calculation, making it easier to verify than an unexplained subtraction.

## 10. When should the complement not be used?

The complement is a tool, not a mandatory choice for every problem.

### 10.1. The complement is harder to count than the target set

If the complement consists of many complex configuration types, while the target set has a simple combinatorial formula, direct counting should be used.

For example, counting binary strings of length \(n\) with exactly \(k\) digits 1 has the answer:

\[
\binom nk.
\]

The complement consists of strings with 0, 1, 2, ..., or at least \(k+1\) digits 1; summing these cases is usually more complicated than the direct formula.

### 10.2. The condition “exactly one” differs from “at least one”

The negation of “there is exactly one element satisfying \(P\)” is:

- No element satisfies \(P\), or
- At least two elements satisfy \(P\).

One cannot replace the complement with “no element satisfies \(P\)”.

Similarly:

- The negation of “at least two” is “none or only one”.
- The negation of “all satisfy” is “there is at least one element that does not satisfy”.
- The negation of “no element satisfies” is “there is at least one element that satisfies”.

One must negate the entire proposition, not just replace a single keyword.

### 10.3. The complement has many overlapping cases

If violating cases are counted separately and then added, an object violating multiple conditions can be counted multiple times.

For example, a password with no uppercase letters and no digits belongs to both the “no uppercase letters” set and the “no digits” set. When adding these two sets, passwords with only lowercase letters are counted twice. The intersection must be subtracted according to the inclusion–exclusion principle.

### 10.4. The sample space is inconsistent or incomplete

If a configuration can be represented in multiple ways, counting representations may not equal counting objects. One must decide whether configurations or descriptions of configurations are being counted.

For example, a group of people has no order. If permutations are used to represent the group, the same group may be counted multiple times in different orders. The complement cannot fix an initial modeling error.

## 11. Common mistakes

**Failing to define the sample space.** Subtraction is only meaningful when the total count and the complement count the same type of object, with the same constraints.

**Negating the condition incorrectly.** “At least one” negates to “none”; “all” negates to “at least one case does not”.

**Confusing the complement with an arbitrary subset.** The complement must include all elements in \(U\) not belonging to \(A\), without omitting any type of violation.

**Adding overlapping forbidden cases.** If an object can violate multiple conditions, adding the counts of each type will double-count. It is necessary to subtract intersections or partition into disjoint cases.

**Miscounting choices at each position.** For strings over an alphabet of \(q\) characters, if one character is forbidden then each position has \(q-1\) choices left, but only when the positions are independent and there are no other constraints.

**Forgetting repetition conditions.** The formula \(q^n\) assumes character repetition is allowed. If repetition is not allowed, the number of strings may be \(q(q-1)\cdots(q-n+1)\).

**Forgetting the first-position condition.** If a string represents an \(n\)-digit number, the first digit cannot be 0. One cannot use \(q^n\) as with ordinary character strings without adjustment.

**Subtracting the wrong object.** In problems on non-empty subsets or strings with at least one special character, the complement may have only one object. That object must be identified accurately.

**Using the complement for infinite sets without appropriate reasoning.** Finite cardinality subtraction cannot be applied in the usual way to infinite sets.

**Not checking boundary cases.** When \(n=0\), \(k=0\), \(k=n\), or the forbidden character group is empty, the formula must give results consistent with how the problem is defined.

## 12. Self-check exercises

**Exercise 1 — Binary strings.** How many binary strings of length 8 have at least one digit 1?

**Exercise 2 — Alphabet.** An alphabet has 12 characters. How many strings of length 5 contain at least one occurrence of a designated character \(x\)?

**Exercise 3 — Character group.** The alphabet has 10 digits. How many strings of length 4 have at least one digit belonging to the set \(\{0,1,2,3\}\)?

**Exercise 4 — Non-empty subsets.** A set has 9 elements. How many non-empty subsets does it have?

**Exercise 5 — Subsets intersecting a designated set.** Set \(U\) has 10 elements, set \(S\subseteq U\) has 3 elements. How many subsets \(X\subseteq U\) satisfy \(X\cap S\ne\varnothing\)?

**Exercise 6 — Choosing a group of fixed size.** Out of 12 people, 5 belong to a volunteer group. How many ways are there to choose 4 people such that there is at least one volunteer?

**Exercise 7 — Functions attaining a designated value.** How many functions from a 5-element set to a 4-element set attain a target value \(y_0\) at least once?

**Exercise 8 — Graphs.** How many labeled simple undirected graphs on 5 vertices have at least one edge?

**Exercise 9 — Non-isolated vertex.** On a fixed vertex set of 6 vertices, how many simple undirected graphs are there in which a designated vertex \(v\) is not isolated?

**Exercise 10 — Two character groups.** An alphabet has 20 characters, including 5 characters in group \(A\) and 4 characters in group \(B\), with the two groups disjoint. How many strings of length 3 contain at least one character from group \(A\) and at least one character from group \(B\)?

**Exercise 11 — Integers not divisible by 2.** Among the integers from 1 to 100, how many are not divisible by 2?

**Exercise 12 — Choosing a method.** For each of the following requirements, explain whether to count directly or use the complement:
- Binary strings of length \(n\) with exactly 3 digits 1.
- Binary strings of length \(n\) with at least one digit 1.
- Subsets with exactly \(k\) elements.
- Non-empty subsets.

**Suggested answers:**

1. The total number of strings is \(2^8\), the complement has only the all-0 string. Result \(2^8-1=255\).
2. The total number of strings is \(12^5\), strings not containing \(x\) have \(11^5\) ways. Result \(12^5-11^5\).
3. There are 10 digits, leaving 6 digits outside the forbidden set. Result \(10^4-6^4=8704\).
4. \(2^9-1=511\).
5. The total number of subsets is \(2^{10}\). Subsets containing no element of \(S\) have \(2^7\) ways. Result \(2^{10}-2^7=896\).
6. The total number of ways to choose is \(\binom{12}{4}\). Having no volunteers means choosing all 4 people from the remaining 7 people. Result \(\binom{12}{4}-\binom74=495-35=460\).
7. The total number of functions is \(4^5\). Functions avoiding \(y_0\) have \(3^5\) ways. Result \(4^5-3^5=781\).
8. There are \(\binom52=10\) vertex pairs, so the total number of graphs is \(2^{10}\). Subtracting the empty graph gives \(2^{10}-1=1023\).
9. The total number of graphs is \(2^{\binom62}=2^{15}\). If \(v\) is isolated, only graphs on the other 5 vertices remain, with \(2^{\binom52}=2^{10}\) ways. Result \(2^{15}-2^{10}=31744\).
10. Using inclusion–exclusion: \(20^3-15^3-16^3+11^3=8000-3375-4096+1331=1860\).
11. The complement is the even numbers from 1 to 100, of which there are 50. Result \(100-50=50\).
12. Strings with exactly 3 digits 1 and subsets with exactly \(k\) elements should be counted directly using combinations; for strings with at least one digit 1 and non-empty subsets, the complement is simpler.

## 13. Learning conclusion

Complementary counting is based on partitioning a finite sample space into two disjoint sets: objects satisfying the condition and objects not satisfying the condition. Because the total number of objects is the sum of the two parts, we can subtract the complement from the total to find the desired result.

The method is particularly effective for “at least one” conditions, where the complement turns into “no element”. Typical examples include strings with at least one designated character, non-empty subsets, functions attaining a target value, and graphs with at least one edge.

When the invalid part consists of multiple forbidden conditions that may intersect, the intersection must be handled using the inclusion–exclusion principle or by partitioning cases to avoid double counting. Before computing, define the same sample space, negate the condition accurately, and check whether the complement is truly easier to count.