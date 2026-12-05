# Cardinality of power sets and Cantor's theorem

When counting a finite set, we usually only need to determine how many elements the set has. But for an infinite set, the question “do two sets have the same number of elements?” requires a different understanding: we compare them by pairing each element of one set with exactly one element of the other. If there is a one-to-one pairing that exhausts both sets, the two sets have the same **cardinality**.

An important structure when studying cardinality is the **power set**. For a set A, the power set \(\mathcal P(A)\) consists of all subsets of A. If A has n elements, then \(\mathcal P(A)\) has \(2^n\) elements. Even more remarkable is Cantor's result: for every set A, including infinite sets, the power set of A always has a larger cardinality than A.

Cantor's theorem shows that there is no way to enumerate all subsets of A using the elements of A itself. It is a foundational result of set theory, and also explains why combinatorial structures and state spaces can be vastly larger than the initial set of elements.

This lesson belongs to the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, helping learners use set cardinality to analyze configuration counts, search spaces, and the growth of problems in computer science.

## Learning objectives

After this lesson, learners can:

- Define the power set \(\mathcal P(A)\) and distinguish elements of A from elements of \(\mathcal P(A)\).
- Compute the power set and its cardinality for a finite set.
- Explain why a set with n elements has exactly \(2^n\) subsets.
- Use bijections to compare the cardinalities of two sets.
- Interpret subsets using characteristic functions or bit strings.
- State and prove Cantor's theorem using a diagonal argument.
- Explain why the power set of an infinite set still has a larger cardinality than the original set.
- Relate the number of subsets to state spaces, bitmasks, and algorithm complexity.

## 1. Cardinality of a set

The **cardinality** of a set A, denoted \(|A|\), is the number of elements of A if A is finite. Example:

\[
A=\{red,green,blue\}\quad\Longrightarrow\quad |A|=3
\]

For infinite sets, cardinality cannot be determined by counting to a last element. Instead, we use the concept of a bijection.

### 1.1. Two sets with the same cardinality

A function \(f:A\rightarrow B\) is a **bijection** if it is simultaneously:

- Injective: two different elements of A are not mapped to the same element of B.
- Surjective: every element of B is the image of at least one element in A.

If there exists a bijection from A to B, we say A and B have the same cardinality, denoted:

\[
|A|=|B|
\]

For example, the set of positive natural numbers \(\mathbb N^+=\{1,2,3,\ldots\}\) and the set of positive even numbers \(E=\{2,4,6,\ldots\}\) have the same cardinality. The function:

\[
f(n)=2n
\]

is a bijection from \(\mathbb N^+\) to E. Each positive natural number is paired with exactly one positive even number, and every positive even number appears.

This result can be surprising: the set E is a proper subset of \(\mathbb N^+\), yet the two sets still have the same cardinality. This is a characteristic of infinite sets; for finite sets, a proper subset always has fewer elements than the original set.

### 1.2. Injections and comparing cardinalities

If there is an injective function from A into B, we can view A as embedded into B without merging two different elements into one. Denoted:

\[
|A|\leq|B|
\]

In standard cardinality theory, if there is an injection from A into B but no bijection between the two sets, then B has a larger cardinality than A:

\[
|A|<|B|
\]

Cantor's theorem gives us a special case: there is always an injection from A into \(\mathcal P(A)\), yet there can never be a bijection from A to \(\mathcal P(A)\).

## 2. Power sets

For a set A, the **power set** of A is the set consisting of all subsets of A:

\[
\mathcal P(A)=\{S\mid S\subseteq A\}
\]

Each element of \(\mathcal P(A)\) is a subset of A. Therefore, one must distinguish:

- \(a\in A\): a is an element of set A.
- \(S\subseteq A\): S is a subset of A.
- \(S\in\mathcal P(A)\): S is an element of the power set, meaning S is a subset of A.

### 2.1. Example with the empty set

The empty set has no elements:

\[
A=\varnothing
\]

The only subset of the empty set is the empty set itself. Therefore:

\[
\mathcal P(\varnothing)=\{\varnothing\}
\]

It follows that:

\[
|\mathcal P(\varnothing)|=1=2^0
\]

Note that \(\varnothing\) is an element of \(\mathcal P(\varnothing)\), even though it contains no elements itself.

### 2.2. Example with a two-element set

Let:

\[
A=\{a,b\}
\]

The subsets of A are:

\[
\mathcal P(A)=
\{\varnothing,\{a\},\{b\},\{a,b\}\}
\]

There are four subsets, so:

\[
|\mathcal P(A)|=4=2^2
\]

### 2.3. Example with three elements

Let:

\[
A=\{a,b,c\}
\]

The power set consists of:

\[
\begin{aligned}
\mathcal P(A)=\{&
\varnothing,\\
&\{a\},\{b\},\{c\},\\
&\{a,b\},\{a,c\},\{b,c\},\\
&\{a,b,c\}\}
\end{aligned}
\]

There are 8 subsets, equal to:

\[
|\mathcal P(A)|=2^3=8
\]

The subsets are grouped by number of elements: there is one empty set, three one-element sets, three two-element sets, and one three-element set. The total is \(1+3+3+1=8\).

## 3. Why does a set with n elements have \(2^n\) subsets?

Suppose A has n distinct elements:

\[
A=\{a_1,a_2,\ldots,a_n\}
\]

To form a subset S of A, for each element \(a_i\), we have exactly two choices:

1. Choose \(a_i\) to include in S.
2. Do not choose \(a_i\), meaning \(a_i\) is not in S.

These decisions are independent of one another. By the product rule, the number of ways to choose is:

\[
\underbrace{2\times2\times\cdots\times2}_{n\text{ times}}=2^n
\]

Since each choice uniquely determines a subset and each subset corresponds to exactly one choice, it follows that:

\[
\boxed{|\mathcal P(A)|=2^n\quad\text{when }|A|=n}
\]

### 3.1. Proof by induction

We can also prove the formula by induction on n.

**Base case.** When n = 0, A is the empty set. We already know:

\[
|\mathcal P(A)|=1=2^0
\]

**Inductive step.** Assume every set with n elements has \(2^n\) subsets. Add a new element x not in A to A, obtaining:

\[
A'=A\cup\{x\}
\]

The subsets of A' are divided into two groups:

- The group not containing x: precisely the subsets of A, having \(2^n\) elements.
- The group containing x: each set has the form \(S\cup\{x\}\), where S is a subset of A; this group also has \(2^n\) elements.

The two groups are disjoint and cover all of \(\mathcal P(A')\). Therefore:

\[
|\mathcal P(A')|=2^n+2^n=2^{n+1}
\]

By the principle of induction, the formula holds for all non-negative integers n.

### 3.2. Representation using bit strings

If we fix an ordering of the elements of A, each subset can be encoded by an n-bit string:

- The i-th bit is 1 if \(a_i\) belongs to the subset.
- The i-th bit is 0 if \(a_i\) does not belong to the subset.

For example, with \(A=\{a,b,c\}\), choosing the order a, b, c:

| Bit string | Subset |
|---|---|
| 000 | \(\varnothing\) |
| 001 | \(\{c\}\) |
| 010 | \(\{b\}\) |
| 011 | \(\{b,c\}\) |
| 100 | \(\{a\}\) |
| 101 | \(\{a,c\}\) |
| 110 | \(\{a,b\}\) |
| 111 | \(\{a,b,c\}\) |

Each bit string determines exactly one subset and vice versa. Since there are n positions, each having two values, the number of bit strings is \(2^n\).

### 3.3. Representation using characteristic functions

A subset S of A can also be represented by a **characteristic function**:

\[
\chi_S:A\rightarrow\{0,1\}
\]

defined by:

\[
\chi_S(x)=
\begin{cases}
1 & \text{if }x\in S,\\
0 & \text{if }x\notin S.
\end{cases}
\]

Each subset S produces a unique characteristic function. Conversely, each function from A to \(\{0,1\}\) defines a subset consisting of those elements assigned the value 1. Hence there is a bijection:

\[
\mathcal P(A)\longleftrightarrow\{0,1\}^{A}
\]

The notation \(\{0,1\}^{A}\) denotes the set of all functions from A to \(\{0,1\}\). When A is finite with n elements, there are \(2^n\) such functions.

## 4. From finite sets to infinite sets

For finite sets, the formula \(2^n\) gives the number of subsets. For infinite sets, one cannot replace n with a finite integer. We need cardinality notation and must use arguments about functions.

If \(|A|=\kappa\), the cardinality of the power set is denoted:

\[
|\mathcal P(A)|=2^\kappa
\]

Here \(2^\kappa\) is cardinal exponentiation, which can be understood as the cardinality of the set of all functions from A to \(\{0,1\}\). When \(\kappa\) is finite, this notation coincides with ordinary exponentiation.

For example, the set of natural numbers \(\mathbb N\) is countably infinite. The set \(\mathcal P(\mathbb N)\) consists of all subsets of natural numbers: finite sets, infinite sets, and sets such as the even numbers or prime numbers (when considering the corresponding domain).

Cantor's theorem asserts that \(\mathcal P(\mathbb N)\) cannot have the same cardinality as \(\mathbb N\). Therefore, one cannot list all subsets of natural numbers as a sequence \(S_0,S_1,S_2,\ldots\) such that every subset appears.

## 5. Cantor's theorem

**Cantor's Theorem.** For every set A, the power set of A has a larger cardinality than A:

\[
\boxed{|A|<|\mathcal P(A)|}
\]

The theorem holds for both finite and infinite sets. The finite part matches the formula \(2^n>n\) when n is a non-negative integer. The crucial part of the theorem is that the general proof does not rely on A being finite.

We will prove two things:

1. There is an injection from A into \(\mathcal P(A)\).
2. There is no surjection from A to \(\mathcal P(A)\).

### 5.1. There is an injection from A into \(\mathcal P(A)\)

Consider the function:

\[
g:A\rightarrow\mathcal P(A),\qquad g(a)=\{a\}
\]

The function g maps each element a to the singleton set \(\{a\}\).

If \(g(a)=g(b)\), then:

\[
\{a\}=\{b\}
\]

It follows that a = b. Therefore, g is injective.

Hence:

\[
|A|\leq|\mathcal P(A)|
\]

This shows that A can be embedded into its power set. To prove the inequality is strict, we need to prove there is no bijection.

### 5.2. There is no surjection from A to \(\mathcal P(A)\)

Suppose to the contrary that there exists a surjective function:

\[
f:A\rightarrow\mathcal P(A)
\]

Since the value f(a) is always a subset of A, we can ask one question for each a:

“Does a belong to the set f(a) or not?”

Based on this question, construct the set:

\[
D=\{a\in A\mid a\notin f(a)\}
\]

Since D is a subset of A, by definition:

\[
D\in\mathcal P(A)
\]

Because f is assumed to be surjective, there must exist an element \(d\in A\) such that:

\[
f(d)=D
\]

Consider whether d belongs to D or not. By definition of D:

\[
d\in D\quad\Longleftrightarrow\quad d\notin f(d)
\]

But \(f(d)=D\), so:

\[
d\in D\quad\Longleftrightarrow\quad d\notin D
\]

We obtain a contradiction: d belongs to D if and only if d does not belong to D. Therefore, the assumption that f is surjective is false.

It follows that no surjection exists from A to \(\mathcal P(A)\).

### 5.3. Conclusion of the theorem

We have proved:

- There is an injection \(g:A\rightarrow\mathcal P(A)\).
- There is no surjection \(f:A\rightarrow\mathcal P(A)\), so there cannot be a bijection from A to \(\mathcal P(A)\).

Therefore, \(\mathcal P(A)\) has a larger cardinality than A:

\[
|A|<|\mathcal P(A)|
\]

This is Cantor's theorem. \(\square\)

## 6. Intuition behind the diagonal argument

Cantor's proof is also called the **diagonal argument**. The idea is to assume all subsets have been enumerated, then construct a new set that differs from each set in the list in at least one element.

In this example, adopt the convention \(\mathbb N=\{0,1,2,\ldots\}\). Suppose A is the set of natural numbers and we try to list all subsets:

\[
S_0,S_1,S_2,\ldots
\]

We form the set D by:

\[
n\in D\quad\Longleftrightarrow\quad n\notin S_n
\]

Compare D with each set in the list:

- D differs from \(S_0\) at least at element 0.
- D differs from \(S_1\) at least at element 1.
- D differs from \(S_2\) at least at element 2.
- In general, D differs from \(S_n\) at element n.

Therefore, D cannot match any set in the list. Every proposed list omits at least one subset.

| Index n | Listed set | Rule for forming D | D and \(S_n\) |
|---:|---|---|---|
| 0 | \(S_0\) | 0 is in D when 0 is not in \(S_0\) | Differ at 0 |
| 1 | \(S_1\) | 1 is in D when 1 is not in \(S_1\) | Differ at 1 |
| 2 | \(S_2\) | 2 is in D when 2 is not in \(S_2\) | Differ at 2 |
| n | \(S_n\) | n is in D when n is not in \(S_n\) | Differ at n |

The argument does not need to know which specific sets are in the list. It only needs to assume each subset is assigned a position and then form D by flipping the membership decision at the corresponding position.

## 7. Why is \(\mathcal P(\mathbb N)\) uncountable?

A set is called **countable** if it is finite or can be placed in a bijection with the set of natural numbers \(\mathbb N\). A countably infinite set can be listed as a sequence:

\[
x_0,x_1,x_2,\ldots
\]

Suppose \(\mathcal P(\mathbb N)\) is countable. Then all subsets of \(\mathbb N\) can be listed:

\[
S_0,S_1,S_2,\ldots
\]

Applying the diagonal argument, form:

\[
D=\{n\in\mathbb N\mid n\notin S_n\}
\]

D is a subset of \(\mathbb N\), yet differs from \(S_n\) at element n for all n. Therefore D does not appear in the list, contradicting the assumption that the list contains all subsets.

Thus:

\[
\mathcal P(\mathbb N)\text{ is an uncountable set}
\]

This shows there are more subsets of natural numbers than natural numbers, even though \(\mathbb N\) itself is already infinite.

### 7.1. Connection to infinite binary strings

Each subset S of \(\mathbb N\) corresponds to an infinite bit string:

\[
b_0b_1b_2\ldots
\]

in which \(b_n=1\) if n belongs to S and \(b_n=0\) if n does not belong to S.

Therefore, the set of all infinite bit strings has the same cardinality as \(\mathcal P(\mathbb N)\). Cantor's theorem states that it is impossible to list all infinite bit strings as a countable list.

This is a meaningful result in theoretical computer science: objects described by infinitely many binary decisions can form a space larger than the set of finite indices used to enumerate them.

## 8. Corollaries and significance of Cantor's theorem

### 8.1. There is no largest infinite set

For any set A, we can form its power set \(\mathcal P(A)\), which has a larger cardinality than A. Then again:

\[
|\mathcal P(\mathcal P(A))|>|\mathcal P(A)|
\]

And this process can continue. Therefore, there is no largest set cardinality in the standard system of sets.

### 8.2. Strictly increasing sequence of cardinalities

Starting from a set A, we have the chain:

\[
A,\quad\mathcal P(A),\quad
\mathcal P(\mathcal P(A)),\quad\ldots
\]

Cardinality strictly increases after each power-set operation. This holds whether the initial A is finite or infinite.

For finite A with n elements, the first step gives \(2^n\) subsets. For infinite A, Cantor's theorem still guarantees the power set is larger, even though the result cannot be described by a finite counting number alone.

### 8.3. Distinguishing countably infinite and uncountable

Common examples:

- \(\mathbb N\): countably infinite.
- \(\mathbb Z\): countably infinite.
- \(\mathbb Q\): countably infinite.
- \(\mathcal P(\mathbb N)\): uncountable by Cantor's theorem.

Infinite sets do not necessarily have the same cardinality. The fact that one infinite set is a subset of another also does not guarantee whether they have the same cardinality or different cardinalities; one must use bijections, injections, and appropriate theorems to compare.

## 9. Applications in computer science

Power-set cardinality appears whenever a system needs to represent all choices, all on/off configurations, or all subsets of a group of objects.

### 9.1. Bitmask state spaces

Suppose an application has n features, each of which can be on or off. A configuration is represented by the set of enabled features. Since each feature has two independent choices, the number of configurations is:

\[
2^n
\]

With 10 features there are \(2^{10}=1024\) configurations. With 30 features there are over one billion configurations. The number of configurations grows exponentially, so enumerating all of them can quickly become expensive.

An n-bit bitmask represents a subset by using bit 1 for a chosen element and bit 0 for an unchosen element. Set operations can be performed using OR, AND, XOR, and NOT on bitmasks, depending on the defined bit domain.

### 9.2. Enumerating all subsets

An algorithm that enumerates all subsets of an n-element array can use masks from 0 to \(2^n-1\):

~~~text
for mask from 0 to (1 << n) - 1:
    subset = []
    for i from 0 to n - 1:
        if bit i of mask is 1:
            add A[i] to subset
    output subset
~~~

There are \(2^n\) masks. If we only need to generate bitmask representations, the number of states to traverse is \(2^n\). If we must output all elements of each subset, the total time also depends on the number of elements output; the total number of element outputs across all subsets is \(n2^{n-1}\) for positive n.

### 9.3. Choose-or-skip problems

Problems such as selecting projects, selecting items, selecting features, or selecting a set of vertices often involve a binary decision for each element. Without constraints, n elements produce \(2^n\) selection sets.

A brute-force algorithm can try all subsets. This is a simple and useful approach when n is small, but unsuitable when n is large. Many dynamic programming algorithms, backtracking with pruning, or heuristics are developed to avoid traversing this entire space in structured cases.

### 9.4. Space of Boolean functions

A Boolean function on n variables takes as input one of \(2^n\) bit tuples. Each tuple has two choices for the output, 0 or 1. Therefore, the number of distinct Boolean functions on n variables is:

\[
2^{2^n}
\]

Each Boolean function can be understood as a truth table consisting of \(2^n\) rows; each row has two output choices. Thus, the number of possible truth tables is \(2^{2^n}\).

This result is another example of taking a power set: Boolean functions correspond to subsets of the set of all input tuples.

### 9.5. Limits of enumeration

Cantor's theorem is a result about set cardinality; it does not directly assert that every problem over infinite sets is uncomputable. It tells us that all subsets of A cannot be enumerated by a surjective mapping from A to \(\mathcal P(A)\). Questions about computability, algorithms, and complexity require an additional model of computation and a definition of how inputs are represented.

In practice, a finite program can only process finite data and representations within available resources. Distinguishing mathematical cardinality from computability helps avoid overdrawing conclusions from Cantor's theorem.

## 10. Common mistakes

**Confusing an element of A with an element of the power set.** An element of \(\mathcal P(A)\) is a subset of A. For example, if \(A=\{a,b\}\), then \(\{a\}\in\mathcal P(A)\), whereas a is an element of A.

**Forgetting the empty set.** The empty set is always a subset of every set A, including the empty set itself.

**Counting subsets with repetition.** Two different listing orders do not create two subsets if they have the same elements. Sets do not care about order or multiplicity.

**Assuming a proper subset always has smaller cardinality.** This holds for finite sets but does not hold for infinite sets. The set of positive even numbers is a proper subset of the positive natural numbers yet has the same cardinality.

**Assuming all infinite sets have the same cardinality.** There are countably infinite sets and uncountably infinite sets. Cantor's theorem provides an uncountable example, \(\mathcal P(\mathbb N)\).

**Confusing no surjection with no injection.** Cantor proved there is no surjection from A to \(\mathcal P(A)\), yet there is still the injection \(a\mapsto\{a\}\). It is precisely the combination of the two results that shows the power set has a larger cardinality.

**Assuming the diagonal argument is just an enumeration.** It does not try to list all subsets; it proves that any list assumed to be complete omits a set constructed from that very list.

**Using \(2^n\) for infinite sets as ordinary exponentiation.** For infinite sets, \(2^{|A|}\) is cardinal exponentiation notation, not a finite integer calculation.

**Inferring computability from cardinality alone.** Uncountability does not mean every element is indescribable or every related problem is unsolvable. One must specify the computation model and concrete representation.

## 11. Procedure for solving problems on power sets and cardinality

When encountering a problem, proceed as follows:

1. **Identify the base set A.** Write out the elements or domain under consideration clearly.
2. **Write the definition of the power set correctly.** \(\mathcal P(A)\) consists of all subsets, including the empty set and A itself.
3. **If A is finite, identify n.** Use \(2^n\) to calculate the number of subsets; if needed, enumerate or use bitmasks to verify.
4. **If A is infinite, avoid finite-style counting.** Compare cardinalities using injections, surjections, and bijections.
5. **To prove two sets have the same cardinality, construct a bijection.** Check both injectivity and surjectivity.
6. **To apply Cantor, check both directions.** Use \(a\mapsto\{a\}\) to obtain an injection; use the diagonal set to prove no surjection exists.
7. **Interpret consequences within the proper scope.** A conclusion about set cardinality is not automatically a conclusion about the computability of every element.

## 12. Self-check exercises

### Exercise 1: Listing a power set

Given \(A=\{1,2\}\). Write \(\mathcal P(A)\) and determine its cardinality.

**Answer:** \(\mathcal P(A)=\{\varnothing,\{1\},\{2\},\{1,2\}\}\), so it has 4 elements.

### Exercise 2: Counting configurations

A system has 8 independent Boolean flags. How many on/off configurations are there?

**Answer:** Each flag has 2 states, so the number of configurations is \(2^8=256\).

### Exercise 3: Characteristic function

For \(A=\{a,b,c\}\), which bit string corresponds to the subset \(S=\{a,c\}\) if the element order is a, b, c?

**Answer:** The string 101, because a and c belong to S while b does not belong to S.

### Exercise 4: Comparing two infinite sets

Explain why the set of positive natural numbers and the set of positive even numbers have the same cardinality.

**Answer:** The function \(f(n)=2n\) is a bijection from \(\mathbb N^+\) to the set of positive even numbers.

### Exercise 5: Diagonal idea

Suppose the subsets of \(\mathbb N\) have been listed as \(S_0,S_1,\ldots\). Which set D should be defined to prove the list omits a subset?

**Answer:** Set \(D=\{n\in\mathbb N\mid n\notin S_n\}\). For each n, D differs from \(S_n\) at element n, so D does not match any set in the list.

### Exercise 6: Distinguishing injection and surjection

In Cantor's proof, what is the role of the function \(g(a)=\{a\}\)? Does it contradict the theorem?

**Answer:** g is an injection from A into \(\mathcal P(A)\), proving \(|A|\leq|\mathcal P(A)|\). It is not surjective because Cantor's theorem proves there is no surjective function from A to \(\mathcal P(A)\). The two results complement each other.

### Exercise 7: Number of Boolean functions

How many distinct Boolean functions are there on 3 variables?

**Answer:** There are \(2^3=8\) input tuples. Each tuple has two output choices, so there are \(2^8=256\) Boolean functions.

## Conclusion

The power set \(\mathcal P(A)\) consists of all subsets of A. If A has n elements, then each element has two independent choices—to be selected or not selected—so \(|\mathcal P(A)|=2^n\). For infinite sets, Cantor's theorem gives a stronger result: there is always an injection from A into \(\mathcal P(A)\), yet there is no surjection from A to its power set. The diagonal argument constructs a subset different from every set in any proposed list. This result explains the existence of multiple levels of infinity and helps recognize exponential growth in configuration spaces, subsets, and combinatorial problems in computer science.