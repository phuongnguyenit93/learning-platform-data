# Closed-form formulas and recurrence rules for sequences

Number sequences appear when we describe a value changing over time, across computation steps, or with input size. For example, an account balance after each month, the number of elements processed after each loop iteration, and the number of calls in a recursive algorithm can all be represented by sequences.

There are two common ways to describe them. An **explicit formula** computes the term at a position directly from its index. A **recurrence rule** defines a new term based on one or more preceding terms, together with initial values. Understanding both ways helps us move between mathematical models, proofs by induction, and algorithm implementation.

## 1. A sequence is a function on an index set

A **sequence** is a function whose domain is an index set usually of the form:

\[
\mathbb{N}_0=\{0,1,2,\ldots\}
\]

or:

\[
\mathbb{N}_1=\{1,2,3,\ldots\}
\]

If the terms belong to a set \(A\), we can write:

\[
a:\mathbb{N}_0\to A
\]

and denote the value at index \(n\) as \(a_n\) or \(a(n)\). The sequence is written:

\[
a_0,a_1,a_2,\ldots
\]

If starting from 1, we write \(a_1,a_2,a_3,\ldots\). Both conventions are valid; the important thing is to clearly state the starting index.

For example, the sequence:

\[
2,5,8,11,14,\ldots
\]

can be described by:

\[
a_n=2+3n,\qquad n\ge0
\]

or if the index starts from 1:

\[
a_n=3n-1,\qquad n\ge1
\]

The two expressions generate the same order of values but associate terms with different indices. When using sequences in proofs or programs, index mismatch can cause results to be off by one step.

A sequence can also be finite, such as \(a_0,\ldots,a_m\), when the index domain contains only finitely many values. In this lesson, examples primarily use infinite sequences.

## 2. Explicit formulas

An **explicit formula** (or closed form) allows computing \(a_n\) directly from \(n\), without having to compute previous terms one by one.

For example:

\[
a_n=4n+1,\qquad n\ge0
\]

We have:

\[
a_0=1,\quad a_1=5,\quad a_2=9,\quad a_3=13
\]

To compute the 100th term under 0-based indexing, simply substitute \(n=100\):

\[
a_{100}=4\cdot100+1=401
\]

### Arithmetic sequences

An arithmetic sequence is a sequence in which the difference between two consecutive terms is constant:

\[
a_{n+1}-a_n=d
\]

where \(d\) is the common difference. If the sequence starts at \(a_0\), the explicit formula is:

\[
a_n=a_0+nd
\]

For example, with \(a_0=7\), \(d=3\):

\[
a_n=7+3n
\]

The sequence is \(7,10,13,16,\ldots\).

### Geometric sequences

A geometric sequence is a sequence in which the ratio between two consecutive terms is constant (when division is defined):

\[
a_{n+1}=r a_n
\]

where \(r\) is the common ratio. If starting at \(a_0\), the formula is:

\[
a_n=a_0r^n
\]

For example, with \(a_0=3\), \(r=2\):

\[
a_n=3\cdot2^n
\]

The sequence is \(3,6,12,24,48,\ldots\).

### When is an explicit formula useful?

- Quickly computing a term at a large index.
- Estimating the growth or decay rate of a sequence.
- Comparing two models without generating all terms.
- Analyzing memory and time when an algorithm needs to access a value at an arbitrary index.

Not every sequence has a simple explicit formula. For sequences generated from a previous state, a recurrence rule can be more natural and easier to describe.

## 3. Recurrence rules and initial conditions

A **recurrence rule** (recurrence relation) defines the current term based on one or more preceding terms.

For example:

\[
a_0=5,\qquad a_{n+1}=a_n+4\quad(n\ge0)
\]

We compute sequentially:

\[
a_0=5,\quad a_1=9,\quad a_2=13,\quad a_3=17,\ldots
\]

The rule \(a_{n+1}=a_n+4\) specifies how to transition from one term to the next. The condition \(a_0=5\) specifies the starting point.

**Initial conditions** are the given terms so that the recurrence rule can produce a well-defined sequence. Stating only the rule without sufficient initial conditions usually does not uniquely determine a sequence.

For example, the same rule:

\[
a_{n+1}=2a_n
\]

can produce multiple sequences:

- If \(a_0=1\), we get \(1,2,4,8,\ldots\).
- If \(a_0=3\), we get \(3,6,12,24,\ldots\).
- If \(a_0=0\), every term equals 0.

Therefore, the recurrence rule and initial conditions must be read as a single specification.

### First-order and higher-order recurrences

A first-order recurrence uses the immediately preceding term:

\[
a_{n+1}=F(a_n,n)
\]

A second-order recurrence can use the two preceding terms:

\[
a_n=F(a_{n-1},a_{n-2},n)
\]

In general, a \(k\)-th order recurrence usually uses the \(k\) preceding terms. To determine the sequence in increasing index order, one usually needs to provide \(k\) consecutive initial values.

For example:

\[
a_0=1,\quad a_1=1,\quad
a_n=a_{n-1}+a_{n-2}\quad(n\ge2)
\]

This rule requires two initial values because each new term depends on the two previous terms.

## 4. Examples: converting between formulas and recurrences

### Arithmetic sequence

Given:

\[
a_n=7+3n,\qquad n\ge0
\]

We have:

\[
a_0=7
\]

and:

\[
a_{n+1}=7+3(n+1)=a_n+3
\]

Therefore, an equivalent description is:

\[
\boxed{a_0=7,\qquad a_{n+1}=a_n+3}
\]

### Geometric sequence

Given:

\[
a_n=5\cdot2^n,\qquad n\ge0
\]

The first term is \(a_0=5\), and:

\[
a_{n+1}=5\cdot2^{n+1}=2a_n
\]

Thus:

\[
\boxed{a_0=5,\qquad a_{n+1}=2a_n}
\]

### Cumulative sum sequence

Suppose \(S_n\) is the sum of the first \(n+1\) terms of a sequence \(a_n\):

\[
S_n=\sum_{i=0}^{n}a_i
\]

Then:

\[
S_0=a_0,\qquad S_n=S_{n-1}+a_n\quad(n\ge1)
\]

The recurrence rule directly expresses the cumulative meaning: the new sum equals the previous sum plus the newly added term.

## 5. The Fibonacci sequence

The Fibonacci sequence is a classic example of a second-order recurrence:

\[
F_0=0,\qquad F_1=1
\]

\[
F_n=F_{n-1}+F_{n-2},\qquad n\ge2
\]

Computing sequentially:

| \(n\) | \(F_n\) | Calculation |
|---:|---:|---|
| 0 | 0 | Initial condition |
| 1 | 1 | Initial condition |
| 2 | 1 | \(F_1+F_0=1+0\) |
| 3 | 2 | \(F_2+F_1=1+1\) |
| 4 | 3 | \(F_3+F_2=2+1\) |
| 5 | 5 | \(F_4+F_3=3+2\) |
| 6 | 8 | \(F_5+F_4=5+3\) |
| 7 | 13 | \(F_6+F_5=8+5\) |

The recurrence rule describes the sequence concisely and reflects the relationship between terms. It also suggests an iterative computation method: only the two most recent terms need to be kept to compute the next number.

~~~text
fib(n):
    if n == 0:
        return 0
    if n == 1:
        return 1

    previous = 0
    current = 1
    for i from 2 to n:
        next = previous + current
        previous = current
        current = next
    return current
~~~

The above iterative algorithm computes \(F_n\) in \(O(n)\) additions and uses \(O(1)\) auxiliary variables (not counting the bit size of the integers). A direct recursive implementation that calls both branches can recompute many Fibonacci values repeatedly and take exponential time without memoization.

## 6. From recurrence to explicit formula

A common way to find an explicit formula is to expand the recurrence over several steps, recognize the pattern, and then verify by induction.

Consider:

\[
a_0=2,\qquad a_{n+1}=a_n+3
\]

Expanding:

\[
a_1=2+3
\]

\[
a_2=(2+3)+3=2+2\cdot3
\]

\[
a_3=2+3+3+3=2+3\cdot3
\]

We conjecture:

\[
a_n=2+3n
\]

To prove this, use induction:

**Base case:** for \(n=0\), \(a_0=2=2+3\cdot0\).

**Inductive step:** assume \(a_n=2+3n\). Then:

\[
a_{n+1}=a_n+3=(2+3n)+3
=2+3(n+1)
\]

The statement holds for \(n+1\). Thus the formula holds for all \(n\ge0\).

### Recurrence adding a constant

With:

\[
a_0=A,\qquad a_{n+1}=a_n+c
\]

we have:

\[
a_n=A+cn
\]

### Recurrence multiplying by a constant

With:

\[
a_0=A,\qquad a_{n+1}=r a_n
\]

we have:

\[
a_n=Ar^n
\]

### Recurrence both multiplying and adding

Consider:

\[
a_0=A,\qquad a_{n+1}=r a_n+c
\]

Expanding a few steps:

\[
a_1=rA+c
\]

\[
a_2=r(rA+c)+c=r^2A+rc+c
\]

\[
a_3=r^3A+r^2c+rc+c
\]

For \(r\ne1\), the geometric sum gives:

\[
a_n=r^nA+c(1+r+\cdots+r^{n-1})
\]

Therefore:

\[
a_n=r^nA+c\frac{r^n-1}{r-1}
\]

If \(r=1\), the formula becomes:

\[
a_n=A+cn
\]

This formula is useful in growth models with a retained proportion \(r\) and a fixed increment \(c\) at each step.

## 7. Recurrence rules in algorithm analysis

The running time of a recursive algorithm is often described by a recurrence. Instead of describing data values, the sequence \(T(n)\) describes the number of steps or cost when the input has size \(n\).

For example, an algorithm that halves the input size and performs an additional constant amount of work may have:

\[
T(n)=T(n/2)+c
\]

with \(n\) being a power of 2 and base condition \(T(1)=d\). Expanding:

\[
T(n)=T(n/2)+c
=T(n/4)+2c
=\cdots
\]

After \(\log_2 n\) reductions, the size becomes 1. Thus:

\[
T(n)=d+c\log_2 n
\]

and:

\[
T(n)=\Theta(\log n)
\]

This example shows that a recurrence is a tool for describing the cost of an algorithm. When analyzing an algorithm, one must clearly identify the subproblem size, the number of recursive calls, the work outside the calls, and the base condition.

A recurrence can describe running time, memory, number of calls, or number of objects created. Different quantities can have different recurrences for the same algorithm.

## 8. How to check a recurrence definition

When given a sequence defined by a recurrence, check:

1. **Index domain:** from which \(n\) does the rule apply? Does the sequence start at 0 or 1?
2. **Recurrence order:** how many previous terms does the new term depend on?
3. **Initial conditions:** have enough terms been provided to start computing?
4. **Well-definedness:** does each step produce exactly one new term?
5. **Validity:** are the operations defined on the chosen value domain?
6. **A few initial terms:** compute manually to detect off-by-one errors or incorrect initial conditions.

For example, the rule:

\[
a_n=a_{n-1}+a_{n-2}
\]

does not determine a sequence if two initial values are not given and the starting index of application is not stated.

## 9. Implementing sequences with loops and recursion

A recurrence rule can be implemented in two common ways.

### Bottom-up iterative computation

We start from the initial conditions, then compute the terms in increasing order of index. This approach usually avoids recomputing the same value.

~~~text
a[0] = initialValue
for n from 0 to target - 1:
    a[n + 1] = nextValue(a[n], n)
~~~

If only the most recent terms are needed, a few variables can be stored instead of the entire array.

### Top-down recursive computation

We define a function to compute \(a_n\) by calling previous values:

~~~text
sequence(n):
    if n is a base index:
        return initial value
    return recurrence(sequence(n - 1), ...)
~~~

This style is close to the mathematical definition, but one must consider the number of calls, stack depth, and repeated computation. Memoization can be used to store already computed results.

### Choosing an implementation approach

| Computation method | Strengths | Things to watch out for |
|---|---|---|
| Explicit formula | Computes a term directly | May be hard to find or involve large arithmetic |
| Bottom-up iteration | Avoids recomputation, controls memory | Must iterate through preceding indices |
| Direct recursion | Reflects recurrence structure naturally | May repeat calls and use lots of stack |
| Memoized recursion | Preserves recursive style and avoids recomputation | Requires memory to store results |

There is no single best implementation for every sequence. The choice depends on whether one term or many terms are needed, whether an explicit formula exists, the input size, and memory limits.

## 10. Common mistakes

- **Not stating the starting index:** \(a_0\) and \(a_1\) can be two different values.
- **Missing initial conditions:** the recurrence lacks sufficient data to uniquely determine the sequence.
- **Missing an initial value for higher-order recurrences:** a second-order recurrence usually needs two consecutive values.
- **Wrong domain of application:** the formula \(a_n=a_{n-1}+a_{n-2}\) only starts after the two preceding terms have been defined.
- **Confusing explicit formulas with recurrences:** an explicit formula uses the index to compute directly; a recurrence uses previous terms.
- **Extrapolating from a few initial terms:** different sequences can start with the same finite segment.
- **Not verifying the found formula:** after guessing a formula from a recurrence, one must prove it, usually by induction.
- **Repeated computation in recursion:** direct recursive calls can recompute the same term multiple times.
- **Ignoring number magnitude:** the number of operations may be linear in \(n\), but the number of bits needed to store \(a_n\) can still grow with \(n\).

## 11. Self-check

**Exercise 1.** Given \(a_n=6+2n\), \(n\ge0\). Compute \(a_0,a_1,a_4\).

\[
a_0=6,\qquad a_1=8,\qquad a_4=14
\]

**Exercise 2.** Given \(a_0=3\), \(a_{n+1}=2a_n\). Write the first four terms and the explicit formula.

The sequence is \(3,6,12,24,\ldots\), with:

\[
a_n=3\cdot2^n
\]

**Exercise 3.** How many initial conditions does the recurrence \(F_n=F_{n-1}+F_{n-2}\) need?

It needs two consecutive initial conditions, such as \(F_0\) and \(F_1\), because each new term depends on the two preceding terms.

**Exercise 4.** Find the explicit formula for:

\[
a_0=4,\qquad a_{n+1}=a_n+5
\]

We have:

\[
a_n=4+5n
\]

**Exercise 5.** Solve the recurrence:

\[
T(1)=1,\qquad T(n)=T(n/2)+2
\]

with \(n\) a power of 2.

Each time the size is halved, the cost increases by 2. There are \(\log_2n\) reductions to reach 1, so:

\[
T(n)=1+2\log_2n=\Theta(\log n)
\]

**Exercise 6.** Why is knowing only the first three terms not enough to uniquely determine a sequence?

Because there can exist many different formulas or recurrence rules that produce the same first three terms but differ at subsequent indices. A full specification of the formula or rule along with the index domain and initial conditions is required.

Explicit formulas and recurrence rules are two complementary views of the same sequence. Explicit formulas are convenient when direct access to a term is needed; recurrences clearly describe how a state evolves from one step to the next. By combining precise definitions, initial conditions, induction, and cost analysis, we can use sequences to model data, prove correctness, and analyze algorithms.
