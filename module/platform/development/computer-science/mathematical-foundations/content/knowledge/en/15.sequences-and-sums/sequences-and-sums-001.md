# Finite sequences, infinite sequences, and indexing

A **sequence** is an ordered list of elements, in which each element is associated with an index. A sequence can end after a finite number of elements or continue infinitely. The index indicates the position of an element in the sequence and is a tool for describing, accessing, comparing, generating, and computing on elements.

In discrete mathematics, a sequence is often viewed as a function from an index set to a set of values. This perspective clarifies the difference between a sequence and a set: a sequence has order and can repeat values, whereas a set does not record the order or the number of occurrences of an element.

In computer science, sequences appear as arrays, lists, character strings, data streams, iterative results of algorithms, and states indexed over time. Understanding the index domain properly helps avoid off-by-one errors, out-of-bounds access, and confusing the number of elements with the last index.

This lesson belongs to the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, which builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. After the lesson, learners can:

- Define a sequence as a function on an index set.
- Distinguish between finite sequences, infinite sequences, and the empty sequence.
- Read and use the notation \(a_i\), starting index, ending index, and sequence length.
- Convert accurately between 0-based indexing and 1-based indexing.
- Distinguish a sequence from a set, a value set, and a subsequence.
- Describe a sequence using an explicit formula or a recurrence formula.
- Use summation notation for finite sequences and partial sums of infinite sequences.
- Apply indexing properly in arrays, loops, and algorithms.

## 1. A sequence is an indexed function

Let \(A\) be a set of values. A sequence over \(A\) is a function from an index set \(I\) to \(A\):

\[
a:I\to A.
\]

For each index \(i\in I\), the value \(a(i)\) is usually written compactly as:

\[
a_i.
\]

We call \(a_i\) the **term** or the **\(i\)-th element** of the sequence.

For example, consider the formula:

\[
a_n=2n+1,\qquad n\in\mathbb{N}_0,
\]

where \(\mathbb{N}_0=\{0,1,2,\ldots\}\). Then:

\[
a_0=1,\quad a_1=3,\quad a_2=5,\quad a_3=7,\ldots
\]

The sequence can be written as:

\[
(a_n)_{n\geq0}=(1,3,5,7,9,\ldots).
\]

The notation \((a_n)\) emphasizes the entire sequence; the notation \(a_n\) denotes a single term at index \(n\).

### 1.1. Order is part of a sequence

A sequence records both values and their positions. For example:

\[
(2,5,2)\ne(2,2,5).
\]

These two sequences have the same set of values \(\{2,5\}\), but are different because the values at each position are not the same.

A value can appear multiple times:

\[
(4,4,4,4)
\]

is a sequence with four terms, even though there is only one distinct value.

Therefore, repeated elements must not be dropped or the sequence reordered if the problem requires preserving the order.

### 1.2. Sequences do not necessarily consist of numbers

The value set \(A\) can contain many kinds of objects:

- Integers: \(0,1,2,3,\ldots\).
- Characters: \(c,a,t\).
- States: idle, running, done.
- Coordinate pairs: \((x_i,y_i)\).
- Nodes or identifiers in a data structure.

For example, the character sequence:

\[
(c_0,c_1,c_2,c_3)=(C,O,S,3)
\]

is also a finite sequence. The index still indicates the position of each character.

## 2. Finite sequences

A **finite sequence** has a finite number of terms. If the sequence has \(n\) terms and is indexed from 0, the index set is:

\[
I_n=\{0,1,\ldots,n-1\}.
\]

The sequence is written:

\[
(a_0,a_1,\ldots,a_{n-1}).
\]

The number \(n\) is the **length** of the sequence, denoted \(|a|=n\) or \(\operatorname{len}(a)=n\).

For example:

\[
a=(7,4,9,4,2)
\]

has length 5. Under 0-based indexing:

| Index \(i\) | 0 | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| Term \(a_i\) | 7 | 4 | 9 | 4 | 2 |

The last index is 4, but the length is 5. These two quantities differ by one unit.

### 2.1. Finite sequences indexed from 1

In many mathematical texts, a finite sequence of \(n\) terms is indexed from 1:

\[
(a_1,a_2,\ldots,a_n).
\]

The index set is then:

\[
\{1,2,\ldots,n\}.
\]

For example, the same sequence above can be written with:

\[
b_1=7,\ b_2=4,\ b_3=9,\ b_4=4,\ b_5=2.
\]

The sequence values do not change; only the index naming convention changes. When solving problems, one must read carefully which index the sequence starts from.

### 2.2. Empty sequence

A finite sequence can have length 0. This sequence is called the **empty sequence**, often denoted \(()\) or \(\varepsilon\) depending on context.

The index set of the empty sequence is the empty set:

\[
I_0=\varnothing.
\]

The empty sequence has no first term or last term. Its length is 0:

\[
\operatorname{len}(())=0.
\]

In programming, an empty array or list is a valid structure. One must check the length before accessing the first element or the last element.

### 2.3. Valid indices and out-of-bounds access

For a sequence with \(n>0\) terms indexed from 0, a valid index is:

\[
0\leq i<n.
\]

The index \(n\) is invalid because the last element has index \(n-1\).

If indexed from 1, the validity condition is:

\[
1\leq i\leq n.
\]

The following table illustrates the same five-element sequence:

| Meaning | 0-based indexing | 1-based indexing |
|---|---:|---:|
| First term | \(a_0\) | \(a_1\) |
| Second term | \(a_1\) | \(a_2\) |
| Last term | \(a_4\) | \(a_5\) |
| Length | 5 | 5 |
| Valid index condition | \(0\leq i<5\) | \(1\leq i\leq5\) |

Length does not depend on the indexing convention.

## 3. Infinite sequences

An **infinite sequence** has one term for each index in an infinite index set, usually:

\[
\mathbb{N}_0=\{0,1,2,\ldots\}
\]

or:

\[
\mathbb{N}=\{1,2,3,\ldots\}.
\]

For example:

\[
a_n=n^2,\qquad n\in\mathbb{N}_0
\]

forms the sequence:

\[
0,1,4,9,16,25,\ldots
\]

This sequence has no last term. For every index \(n\), there always exists an index larger than \(n\), such as \(n+1\).

### 3.1. Sequences starting from an index other than 0 or 1

Not every sequence starts at 0 or 1. A sequence can be defined starting from an index \(n_0\):

\[
(a_n)_{n\geq n_0}.
\]

For example:

\[
a_n=\frac{1}{n},\qquad n\geq1.
\]

The sequence is:

\[
1,\frac12,\frac13,\frac14,\ldots
\]

A sequence of states over time can start at time \(t=5\), in which case the indices are \(5,6,7,\ldots\). When writing a definition, the index domain must be stated explicitly rather than implicitly assuming it always starts at 0.

### 3.2. Every infinite sequence has infinitely many terms, yet a term is still finite

An infinite sequence does not mean each element carries an infinite value. For example:

\[
a_n=\frac{1}{n+1},\qquad n\geq0
\]

has infinitely many terms, but each individual term is a finite real number.

One must distinguish:

- **Number of terms:** infinite.
- **Value of a specific term:** determined by the formula at that index.
- **Value set:** may be finite or infinite, depending on the sequence.

For example, the infinite sequence:

\[
(1,1,1,1,\ldots)
\]

has only one distinct value, which is 1.

### 3.3. A finite sequence is a prefix of an infinite sequence

Given an infinite sequence \((a_n)_{n\geq0}\), we can take the first \(n\) terms to form a finite sequence:

\[
(a_0,a_1,\ldots,a_{n-1}).
\]

This finite sequence is called the **prefix of length \(n\)** (or initial segment of length \(n\)) of the infinite sequence.

For example, with \(a_n=2^n\), the first five terms are:

\[
(1,2,4,8,16).
\]

Each prefix is finite, even though the original sequence is infinite.

## 4. Two common indexing conventions

In mathematics and programming, the two most common conventions are starting from 1 and starting from 0.

### 4.1. 1-based indexing

Notation:

\[
a_1,a_2,\ldots,a_n.
\]

Commonly found in textbooks, mathematical sequence notation, and some summation formulas.

For example, an arithmetic progression has the general term:

\[
a_n=a_1+(n-1)d,\qquad n\geq1.
\]

Here \(a_1\) is the first term and \(d\) is the common difference.

### 4.2. 0-based indexing

Notation:

\[
a_0,a_1,\ldots,a_{n-1}.
\]

Commonly found in programming, arrays, and recursive definitions.

For example, the sequence of powers of 2:

\[
a_n=2^n,\qquad n\geq0
\]

starts with \(a_0=1\).

### 4.3. Converting between the two conventions

Suppose the same sequence is written with 1-based indexing as \(a_1,a_2,\ldots\), and with 0-based indexing as \(b_0,b_1,\ldots\). Then:

\[
\boxed{b_k=a_{k+1}\quad(k\geq0).}
\]

Conversely:

\[
\boxed{a_n=b_{n-1}\quad(n\geq1).}
\]

For example, if:

\[
a_n=3n+2,\qquad n\geq1,
\]

then the sequence starts with:

\[
5,8,11,14,\ldots
\]

Under 0-based indexing, the same sequence is written:

\[
b_k=3(k+1)+2=3k+5,\qquad k\geq0.
\]

One must not change the index while keeping the formula unchanged if the formula depends on position.

### 4.4. Changing indices in sums

If a sequence has corresponding terms, the following two expressions represent the same sum:

\[
\sum_{n=1}^{N}a_n
=
\sum_{k=0}^{N-1}a_{k+1}.
\]

The index variable \(n\) or \(k\) is just a running variable name; the bounds and the term expression determine which elements are added.

This is why special care is needed when translating mathematical formulas into loops in a program.

## 5. Ways to describe a sequence

A sequence can be described in several ways. The choice depends on whether there is a direct formula for a term or a new term is determined from previous terms.

### 5.1. Listing the terms

For a finite sequence, all terms can be listed:

\[
(3,6,9,12,15).
\]

For an infinite sequence, only the first few terms are listed with an ellipsis:

\[
(3,6,9,12,15,\ldots).
\]

The ellipsis only suggests the continuation pattern; if the rule is not clear, a formula or generation rule must also be stated.

### 5.2. Explicit formula

An explicit formula allows computing \(a_n\) directly from the index \(n\), without needing to compute all preceding terms.

For example:

\[
a_n=5n-2,\qquad n\geq0.
\]

We can compute:

\[
a_{10}=5\cdot10-2=48
\]

without listing \(a_0,a_1,\ldots,a_9\).

Another example:

\[
b_n=2^n,\qquad n\geq0.
\]

The term at index 20 is \(b_{20}=2^{20}\), which can be computed directly via exponentiation.

### 5.3. Recurrence formula

A **recurrence formula** defines a new term from one or more preceding terms. To uniquely determine a sequence, a recurrence formula requires appropriate initial values.

For example:

\[
a_0=2,\qquad a_{n+1}=3a_n\quad(n\geq0).
\]

We compute sequentially:

\[
a_0=2,\quad a_1=6,\quad a_2=18,\quad a_3=54,\ldots
\]

The formula \(a_{n+1}=3a_n\) without an initial value does not uniquely determine a sequence.

### 5.4. Fibonacci sequence example

The Fibonacci sequence is defined by:

\[
F_0=0,\qquad F_1=1
\]

and:

\[
F_n=F_{n-1}+F_{n-2},\qquad n\geq2.
\]

The first terms:

\[
0,1,1,2,3,5,8,13,21,\ldots
\]

To compute a term, we need the two preceding terms. Because the recurrence depends on two terms, two initial values must be provided.

### 5.5. Comparing explicit and recurrence formulas

| Criterion | Explicit | Recurrence |
|---|---|---|
| How it is defined | Computed directly from the index | Based on previous terms |
| Initial values | Not needed if the formula is sufficiently specified | Requires sufficient initial conditions |
| Computing a distant term | Usually direct | May require computing intermediate terms |
| Example | \(a_n=2^n\) | \(a_0=1,\ a_{n+1}=2a_n\) |
| Applications | Direct computation, formula analysis | Simulation, dynamic programming, state generation |

Two descriptions can be mathematically equivalent. For example, the recurrence \(a_0=1,\ a_{n+1}=2a_n\) produces the same sequence as the explicit formula \(a_n=2^n\).

## 6. Equal sequences, prefixes, and subsequences

### 6.1. Equal sequences

Two sequences with the same index set are considered equal if their corresponding terms are equal at every index.

For two sequences \(a:I\to A\) and \(b:I\to A\):

\[
\boxed{
a=b\iff \forall i\in I,\ a_i=b_i.
}
\]

For finite sequences, two equal sequences must have the same length and the same value at every position.

For example:

\[
(1,3,5)=(1,3,5),
\]

but:

\[
(1,3,5)\ne(5,3,1).
\]

If two sequences use two different indexing conventions, their indices must be shifted to the same domain before comparing.

### 6.2. Prefix of a sequence

Given the sequence:

\[
a=(a_0,a_1,\ldots,a_{n-1}),
\]

the prefix of length \(k\), where \(0\leq k\leq n\), is:

\[
(a_0,a_1,\ldots,a_{k-1}).
\]

- When \(k=0\), we have the empty sequence.
- When \(k=n\), we have the entire sequence.
- When \(0<k<n\), we have a proper prefix shorter than the original sequence.

For example, with \(a=(4,7,2,9,5)\), the prefix of length 3 is \((4,7,2)\).

### 6.3. Subsequences

A **subsequence** is formed by selecting some positions in increasing order, without requiring the positions to be contiguous.

Given the sequence \(a_0,a_1,a_2,\ldots\), choosing indices:

\[
i_0<i_1<i_2<\cdots
\]

then the sequence:

\[
(a_{i_0},a_{i_1},a_{i_2},\ldots)
\]

is a subsequence.

For example, from:

\[
a=(2,5,7,5,9,4)
\]

we can choose positions 0, 2, 4 to form the subsequence:

\[
(2,7,9).
\]

A subsequence preserves the relative order of the chosen elements. It cannot swap positions.

### 6.4. Subsequences and contiguous subarrays in programming

In programming, it is necessary to distinguish:

- **Subsequence:** selecting elements in order, possibly skipping elements in between.
- **Contiguous subarray:** selecting elements at consecutive indices.

For the sequence \((2,5,7,5,9,4)\):

- \((2,7,9)\) is a subsequence.
- \((5,7,5)\) is a contiguous subarray.
- \((2,7,5)\) is a subsequence but not a contiguous subarray.

This distinction is very important in problems such as longest increasing subsequence, maximum subarray sum, and string processing.

## 7. Summation notation on sequences

A sequence is an ordered list; when adding its terms, we use Sigma summation notation:

\[
\sum_{i=m}^{n}a_i.
\]

This notation means adding the terms \(a_i\) as the index \(i\) runs from \(m\) to \(n\), inclusive of both endpoints.

For example:

\[
\sum_{i=1}^{4}i=1+2+3+4=10.
\]

For a 0-based sequence:

\[
\sum_{i=0}^{3}2^i=1+2+4+8=15.
\]

### 7.1. Sum of a finite sequence

For a sequence \(a_1,\ldots,a_n\), the sum of the entire sequence is:

\[
S=\sum_{i=1}^{n}a_i.
\]

If 0-based indexing is used:

\[
S=\sum_{i=0}^{n-1}a_i.
\]

The two formulas add the same \(n\) terms if the indexing is converted properly.

### 7.2. Empty sum

If the lower bound is greater than the upper bound, no terms are added. By convention:

\[
\sum_{i=m}^{n}a_i=0\qquad\text{when }m>n.
\]

This is called the **empty sum**. This convention matches the role of 0 as the additive identity.

For example:

\[
\sum_{i=1}^{0}a_i=0.
\]

In a program, a loop that runs zero times also produces a sum of 0 if the accumulator variable is initialized to 0.

### 7.3. Partial sums of an infinite sequence

For an infinite sequence \((a_n)\), we can consider the sum of the first \(n\) terms:

\[
S_n=\sum_{i=0}^{n-1}a_i.
\]

The sequence \((S_n)\) is called the **sequence of partial sums**.

For example, with \(a_n=1\) for all \(n\geq0\):

\[
S_n=\sum_{i=0}^{n-1}1=n.
\]

The sequence of partial sums is:

\[
0,1,2,3,4,\ldots
\]

where \(S_0=0\), \(S_1=1\), \(S_2=2\), etc.

An infinite sequence does not automatically have a finite sum. To speak of an infinite sum or a convergent series, one must study the limit of the sequence of partial sums; this is a separate matter from merely defining the sequence of terms.

## 8. Sequences in algorithms and data structures

### 8.1. 0-based arrays

Many programming languages index arrays starting from 0. For an array with \(n\) elements:

- The first element has index 0.
- The last element has index \(n-1\).
- The validity condition is \(0\leq i<n\).

Python example:

~~~python
values = [7, 4, 9, 4, 2]

n = len(values)
for i in range(n):
    print(i, values[i])
~~~

The loop range(n) generates indices 0 to \(n-1\). When \(n=0\), the loop does not execute, so no out-of-bounds element is accessed.

### 8.2. Iterating from 1 in mathematical models

If a mathematical formula uses \(a_1,\ldots,a_n\), it can be mapped to a 0-based array via:

\[
\text{values}[i]=a_{i+1}.
\]

Python example:

~~~python
# Mathematical terms: a_1, a_2, ..., a_n
values = [5, 8, 11, 14, 17]

# values[0] represents a_1
for i in range(len(values)):
    mathematical_index = i + 1
    print(mathematical_index, values[i])
~~~

The variable name mathematical_index clarifies the index according to the mathematical formula, avoiding confusion with the array index.

### 8.3. Off-by-one errors

A common mistake is confusing the number of elements with the last index.

For an array of length \(n=5\), the valid indices are 0, 1, 2, 3, 4. The following loop will skip the first element and try to access index 5 on the final iteration:

~~~python
for i in range(1, n + 1):
    print(values[i])
~~~

The correct way to traverse the entire array is:

~~~python
for i in range(n):
    print(values[i])
~~~

If you want to iterate over the mathematical index from 1 to \(n\), use:

~~~python
for i in range(1, n + 1):
    print(values[i - 1])
~~~

### 8.4. State sequences over time

An iterative algorithm can generate a sequence of states:

\[
x_0,x_1,x_2,\ldots
\]

where \(x_0\) is the initial state, \(x_1\) is the state after the first update, etc.

If the state transition rule is:

\[
x_{n+1}=F(x_n),
\]

then this is a sequence defined by recurrence. This sequence helps describe the execution process and prove properties of the algorithm step by step.

For example, the number of elements in a queue can be recorded as a sequence \(q_0,q_1,\ldots\), where each term is the number of elements after an operation. The index is the number of steps performed, not necessarily the position of an element in the queue.

## 9. Indexing and proofs by induction

Sequences are usually defined on non-negative integers or positive integers, so mathematical induction is a natural tool to prove a statement holds for every term.

For example, consider the sequence:

\[
a_n=2n+1,\qquad n\geq0.
\]

We want to prove that every term is an odd number.

- **Base case:** for \(n=0\), \(a_0=1\), which is odd.
- **Inductive step:** assume \(a_n=2n+1\). Then:
  \[
  a_{n+1}=2(n+1)+1=2n+3=a_n+2.
  \]
  The sum of an odd number and 2 is still odd.

Therefore, every term \(a_n\) is odd.

### 9.1. Induction and the starting index

If a sequence starts at \(n=0\), the induction base case is usually \(n=0\). If the sequence starts at \(n=1\), the base case is usually \(n=1\).

For example, the Fibonacci sequence uses two initial values \(F_0,F_1\) and a recurrence starting from \(n=2\). When proving a statement about Fibonacci, one must choose enough base cases to cover the number of initial values used by the recurrence.

This is why the index domain must be explicitly stated in the sequence definition and in the theorem statement.

## 10. Procedure for reading and constructing a sequence

When encountering a sequence problem, one can follow these steps:

1. **Identify the value set:** do the terms belong to integers, real numbers, characters, states, or what set of objects?
2. **Identify the index domain:** does it start from 0, 1, or some index \(n_0\); is the sequence finite or infinite?
3. **Determine the length if finite:** if there are \(n\) terms indexed from 0, the last index is \(n-1\).
4. **Read how it is defined:** is the sequence listed, given by an explicit formula, or by a recurrence?
5. **Check initial data:** for a recurrence, are enough initial terms provided?
6. **Compute a few terms:** substitute indices into the formula or apply the recurrence in order.
7. **Check indexing conventions:** when translating to arrays or loops, map mathematical indices to program indices.
8. **Distinguish operations:** prefixes, subsequences, and contiguous subarrays have different meanings.
9. **When computing sums:** clearly state the lower bound, upper bound, and which terms are included.

For example, if the problem gives \(a_n=3n+1\) with \(0\leq n<4\), then the index set is \(\{0,1,2,3\}\), the length is 4, and the sequence is:

\[
(1,4,7,10).
\]

There is no term \(a_4\) in the specified finite sequence, even though the formula could compute the value \(a_4\) if the domain were extended.

## 11. Common misconceptions

**Confusing the index with the term value.** In \(a_3=10\), 3 is the index; 10 is the term value.

**Confusing length with the last index.** A 5-element sequence indexed from 0 has last index 4, not 5.

**Assuming a sequence and a set are the same.** A sequence preserves order and multiplicity; a set preserves neither.

**Assuming an infinite sequence must have infinitely many distinct values.** The constant sequence \(1,1,1,\ldots\) has infinitely many terms but only one distinct value.

**Using an ellipsis when the pattern is not clear.** An ellipsis does not replace a definition; a formula or generation rule must be given when there may be multiple ways to continue.

**Writing a recurrence without initial conditions.** A formula that depends on previous terms usually needs enough initial terms to uniquely determine the sequence.

**Converting from 1-based to 0-based without changing the formula.** If \(a_n\) starts from 1, a 0-based array requires the mapping \(\text{values}[i]=a_{i+1}\).

**Using the wrong loop condition.** For a 0-based array of length \(n\), the condition \(i<n\) is safer than \(i\leq n\).

**Confusing a subsequence with a contiguous subarray.** A subsequence is allowed to skip positions in between; a contiguous subarray is not.

**Assuming an infinite sequence always has a finite sum.** Partial sums form a new sequence; an infinite sum requires examining the limit of the sequence of partial sums.

## 12. Self-check exercises

**Exercise 1 — Reading indices.** Given the sequence \(a_n=2n+3\) with \(0\leq n\leq4\). Write the entire sequence, and state its length and last index.

**Exercise 2 — Switching conventions.** A sequence is given by \(b_n=4n-1\), \(n\geq1\). Write the first three terms. Rewrite the same sequence using 0-based indexing.

**Exercise 3 — Finite or infinite sequence.** Classify the following descriptions:
- \(a_n=n^2\), \(n\geq0\).
- \((3,6,9,12)\).
- \(c_n=1\), \(n\geq0\).
- Empty sequence.

**Exercise 4 — A sequence is not a set.** Explain why \((1,2,1)\) differs from \((1,1,2)\), even though both sequences have the same value set.

**Exercise 5 — Recurrence.** Given \(a_0=3\), \(a_{n+1}=2a_n+1\). Compute \(a_1,a_2,a_3\).

**Exercise 6 — Fibonacci.** Given \(F_0=0,F_1=1\) and \(F_n=F_{n-1}+F_{n-2}\) for \(n\geq2\). Compute \(F_2,F_3,F_4,F_5,F_6\).

**Exercise 7 — Subsequence.** Given \(a=(4,7,2,9,5,8)\). Is \((4,2,5)\) a subsequence? Is it a contiguous subarray? Explain.

**Exercise 8 — Finite sum.** Compute:

\[
\sum_{i=0}^{4}(i+1).
\]

**Exercise 9 — Empty sum.** By the empty sum convention, what is the value of \(\sum_{i=3}^{2}a_i\)? Why?

**Exercise 10 — Array indices.** An array has 8 elements and is indexed from 0. What are the smallest and largest valid indices? What is the general condition for valid access?

**Exercise 11 — Index mapping.** A mathematical sequence has \(a_1=10,a_2=20,a_3=30\). If stored in a 0-based array, at which indices are the elements placed?

**Exercise 12 — Proof by index.** For \(a_n=5n\), \(n\geq0\), explain why every term is divisible by 5.

**Suggested answers:**

1. The sequence is \((3,5,7,9,11)\), length 5, last index 4.
2. The first three terms are 3, 7, 11. Shifting index \(k=n-1\), we get \(c_k=b_{k+1}=4k+3\), \(k\geq0\).
3. The sequence \(n^2\) is infinite; \((3,6,9,12)\) is finite of length 4; the constant sequence \(c_n=1\) is infinite; the empty sequence is finite of length 0.
4. Because the terms at each position are different: index 1 of the first sequence is 2, whereas index 1 of the second sequence is 1.
5. \(a_1=7\), \(a_2=15\), \(a_3=31\).
6. \(F_2=1,F_3=2,F_4=3,F_5=5,F_6=8\).
7. Yes. Choose positions 0, 2, 4 to obtain \((4,2,5)\). It is not a contiguous subarray because the chosen indices are not consecutive.
8. \(1+2+3+4+5=15\).
9. Equal to 0 because the lower bound is greater than the upper bound, so no terms are added.
10. The smallest index is 0, largest is 7; the validity condition is \(0\leq i<8\).
11. values[0] = 10, values[1] = 20, values[2] = 30.
12. For all \(n\geq0\), \(a_n=5n\) is a multiple of 5 by the definition of divisibility.

## 13. Learning conclusion

A sequence is a function on an index set, so specifying the index domain is part of the definition. A finite sequence has a definite length, an infinite sequence has no last term, and the empty sequence has length 0. A sequence preserves order and the number of occurrences of values, so it cannot be treated as a set.

Indices can start from 0, from 1, or from another explicitly stated value. When converting conventions, both the index and the formula must be changed to keep the corresponding terms unchanged. An explicit formula allows direct calculation; a recurrence formula requires initial data and a rule to generate new terms.

In computer science, properly understanding length, valid indices, prefixes, subsequences, and sums over sequences helps design loops and process arrays accurately. When reading or constructing a sequence, clearly state the value set, index domain, how terms are defined, and the indexing convention before performing calculations.
