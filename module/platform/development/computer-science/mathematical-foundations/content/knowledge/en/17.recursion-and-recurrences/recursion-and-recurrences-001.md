# Recursive definitions and well-foundedness conditions

Recursion is a way of defining an object or a function in terms of simpler cases of that same object or function. We often encounter this style of definition when describing sequences, sets, strings, trees, expressions, and algorithms. For example, factorial is defined starting from the case \(0!\), and then uses the value from the previous step to determine the next value.

A recursive definition is meaningful only when its rules uniquely determine the desired object. It requires base cases, a recursive rule consistent with the domain, and a principle ensuring that the construction process does not depend on itself in an infinite loop. For many forms of recursion, we also need to prove that the object exists and is unique.

In computer science, these conditions distinguish a valid mathematical definition from a recursive algorithm that can run to termination. This lesson focuses on the structure of recursive definitions, well-definedness, existence, uniqueness, and how to prove those properties.

## 1. What is recursion?

### 1.1. Basic idea

A recursive definition usually has two components:

1. **Base case:** describes one or more of the simplest objects that we know directly.
2. **Recursive rule:** describes how to construct a new object from objects that have already been defined.

For example, factorial on non-negative integers is defined as:

\[
0!=1,
\qquad
n!=n\cdot(n-1)!\quad(n\geq1).
\]

The base case specifies \(0!\). The recursive rule uses the factorial value of a smaller number to determine the next value.

From the definition:

\[
\begin{aligned}
1!&=1\cdot0!=1,\\
2!&=2\cdot1!=2,\\
3!&=3\cdot2!=6,\\
4!&=4\cdot3!=24.
\end{aligned}
\]

Each step relies on an already established case.

### 1.2. Recursion in definitions and recursion in programs

The two uses are related but not entirely the same:

- **Recursive definition:** describes a mathematical object using base cases and rules for constructing objects.
- **Recursive function in a program:** a function that calls itself, directly or indirectly, to solve a smaller problem.

For example, the factorial formula is a mathematical definition. A Python function that calls itself with a smaller argument to compute factorial is one way of implementing that definition.

A mathematical definition can be valid while a program implementing it still fails due to stack overflow, incorrect stopping conditions, or handling inputs outside the domain. Conversely, the fact that a program terminates on a few inputs does not prove that the mathematical definition is completely specified.

## 2. Recursive definitions on natural numbers

### 2.1. One-step recursion form

A basic form for defining a function \(f:\mathbb{N}_0\rightarrow A\) is:

\[
f(0)=a_0,
\]

\[
f(n+1)=G(n,f(n))\quad(n\geq0),
\]

where \(a_0\in A\) and \(G:\mathbb{N}_0\times A\rightarrow A\) is a well-defined rule.

The first case determines \(f(0)\). Each subsequent value depends only on the smaller index and the already determined value.

Example:

\[
f(0)=3,\qquad f(n+1)=f(n)+2.
\]

We successively obtain \(f(1)=5\), \(f(2)=7\), \(f(3)=9\). The corresponding closed-form formula is:

\[
f(n)=3+2n.
\]

### 2.2. Recursion theorem on \(\mathbb{N}_0\)

Given a set \(A\), an element \(a_0\in A\), and a function:

\[
G:\mathbb{N}_0\times A\rightarrow A.
\]

Then there exists a unique function \(f:\mathbb{N}_0\rightarrow A\) satisfying:

\[
f(0)=a_0,\qquad
f(n+1)=G(n,f(n)).
\]

This result is the foundational principle for defining functions by recursion on the natural numbers. It guarantees that given an initial value and a rule determining the next value from the existing data, we obtain a unique function on all of \(\mathbb{N}_0\).

### 2.3. Example: arithmetic sequence

Consider the sequence:

\[
a_0=4,\qquad a_{n+1}=a_n+3.
\]

The first terms are:

\[
4,\ 7,\ 10,\ 13,\ 16,\ldots
\]

We can conjecture the formula:

\[
a_n=4+3n.
\]

To prove the formula, use induction:

- Base case: \(a_0=4=4+3\cdot0\).
- Inductive step: assume \(a_n=4+3n\). Then

\[
a_{n+1}=a_n+3=4+3n+3=4+3(n+1).
\]

Thus the formula holds for all \(n\geq0\).

## 3. Base cases must cover the domain

### 3.1. A base does not always mean only one case

A definition may require multiple base cases. For example, the Fibonacci sequence:

\[
F_0=0,\qquad F_1=1,
\]

\[
F_n=F_{n-1}+F_{n-2}\quad(n\geq2).
\]

We need two initial values because the rule uses the two preceding terms. Giving only \(F_0\) is not enough to uniquely determine \(F_1,F_2,\ldots\).

The first terms are:

\[
0,\ 1,\ 1,\ 2,\ 3,\ 5,\ 8,\ 13,\ldots
\]

### 3.2. The number of initial conditions depends on the recurrence order

If:

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k}
\quad(n\geq k),
\]

then typically \(k\) initial values are needed:

\[
a_0,a_1,\ldots,a_{k-1}.
\]

Once the coefficients and initial conditions are specified, each subsequent term is computed from the preceding terms.

Example:

\[
a_0=1,\quad a_1=2,\quad
a_n=3a_{n-1}-2a_{n-2}\quad(n\geq2).
\]

The two initial conditions determine the first two terms; the formula then successively determines \(a_2,a_3,\ldots\).

### 3.3. The base must match the domain

If the function is defined on \(\mathbb{N}_0\), the base case usually starts at 0. If defined on the positive integers, the base may be 1. If the domain is trees or strings, the base is usually the empty tree, a leaf node, or the empty string.

We must not omit the smallest element of the domain or a branch of the rule. For example, if \(f(n)\) is defined only for \(n\geq1\) without stating \(f(1)\), there is no starting value to begin applying the rule.

## 4. The recursive rule must be well-defined

### 4.1. The rule must yield exactly one result

For each input in an applicable case, the rule must determine a single value. If an input can receive multiple different results without a distinguishing condition, the definition may fail to uniquely determine a function.

For example, the rule:

\[
f(0)=1,\qquad f(n+1)=2f(n)+1
\]

determines a unique value for each \(n\in\mathbb{N}_0\).

Conversely, the statement “\(f(n)\) is a number greater than \(f(n-1)\)” does not uniquely determine the next value: infinitely many numbers could satisfy that condition.

### 4.2. The rule must keep results within the codomain

If defining \(f:\mathbb{N}_0\rightarrow\mathbb{N}_0\), every step must produce a non-negative integer.

Example:

\[
f(0)=0,\qquad f(n+1)=f(n)-1
\]

does not produce a function from \(\mathbb{N}_0\) to \(\mathbb{N}_0\), because at the very first step \(f(1)=-1\).

If we want to use subtraction, we must change the domain, change the rule, or clearly specify the input domain so that all values stay within the codomain.

### 4.3. Applicability conditions must be clear

For the Fibonacci sequence, the formula \(F_n=F_{n-1}+F_{n-2}\) is only applied when \(n\geq2\). If applied for \(n=1\), we would need \(F_{-1}\), a value not in the defined domain.

A valid definition must state:

- Which base cases are used.
- Which indices or objects the recursive rule applies to.
- That all symbols on the right-hand side are already defined at the time they are used.

## 5. Dependency on smaller cases and termination

### 5.1. Indices must move toward the base cases

For definitions on natural numbers, a common condition is that each recursive step depends on values at smaller indices:

\[
f(n)\text{ depends on }f(m)\text{ with }m<n.
\]

If the index decreases through the natural numbers, the process cannot decrease forever without reaching a smallest value. Because \(\mathbb{N}_0\) has no infinite descending chains, depending in this way allows constructing values bottom-up.

For example, the factorial formula uses \(n-1\), and repeating enough times reaches \(0!\).

### 5.2. Strictly decreasing measure

More generally, we can assign to each object a **measure**:

\[
\mu(x)\in\mathbb{N}_0.
\]

Each time the recursive rule is applied, the measure of every sub-object must be smaller:

\[
\mu(x_i)<\mu(x).
\]

Because there is no infinite descending chain in the natural numbers, the recursive process must reach a base case if every branch obeys this decreasing rule.

Examples:

- For a non-negative integer \(n\), use \(\mu(n)=n\).
- For a finite list, use the length of the list.
- For a finite tree, use the number of nodes or the height.
- For a finite syntax expression, use the number of nodes in the syntax tree.

### 5.3. Well-founded relation

In theory, the general condition is that the dependency relation must be **well-founded**. For a strictly decreasing relation, well-foundedness means there is no infinite chain:

\[
x_0\succ x_1\succ x_2\succ\cdots.
\]

On the natural numbers with the usual greater-than relation, this property is guaranteed. On other structures, we must choose and prove an appropriate measure or relation.

Not every expression that looks “smaller” guarantees termination. For example, if a function on non-negative integers calls itself with \(n+1\), the argument increases and does not move toward the base case at 0.

## 6. Existence and uniqueness of the defined object

A good recursive definition must answer two questions:

- **Existence:** does there exist any object or function satisfying the rules?
- **Uniqueness:** is there exactly one object or function satisfying the rules?

These two questions are related, yet they are two separate proof obligations.

### 6.1. Proving existence by construction

For a function on natural numbers:

\[
f(0)=a_0,\qquad f(n+1)=G(n,f(n)),
\]

we construct successively:

\[
f(0), f(1), f(2),\ldots
\]

At each step, the previous value already exists and \(G\) returns an element of the codomain. Therefore we can continue constructing for every finite index.

The recursion theorem on \(\mathbb{N}_0\) formalizes this argument and guarantees a function on the entire domain.

### 6.2. Proving uniqueness by induction

Suppose \(f\) and \(g\) both satisfy the same definition:

\[
f(0)=g(0)=a_0,
\]

\[
f(n+1)=G(n,f(n)),\qquad
g(n+1)=G(n,g(n)).
\]

We prove \(f(n)=g(n)\) for all \(n\):

**Base case:** at \(n=0\), \(f(0)=a_0=g(0)\).

**Inductive step:** assume \(f(n)=g(n)\). Then:

\[
\begin{aligned}
f(n+1)
&=G(n,f(n))\\
&=G(n,g(n))\\
&=g(n+1).
\end{aligned}
\]

By the principle of induction, \(f(n)=g(n)\) for all \(n\in\mathbb{N}_0\). Thus the function satisfying the definition is unique.

### 6.3. The role of induction

Induction is commonly used to:

- Prove that a recursive definition determines a value for every input.
- Prove that two functions defined in two different ways are equal.
- Prove a closed-form formula for a recurrence sequence.
- Prove that a property holds for every object constructed by recursive rules.

Recursion uses already established cases to build objects; induction uses that structure to prove properties of all objects. The two methods often directly complement each other.

## 7. Recursive definitions of sets

### 7.1. Sets generated by rules

A set can be defined by:

1. One or more base elements.
2. One or more rules for forming new elements from existing elements.
3. The condition that the defined set is the **smallest set** containing the base elements and closed under the rules.

The “smallest” condition is very important. Merely stating that a set contains the base elements and is closed under the rules may allow many different sets.

### 7.2. Example: the set of even natural numbers

Define \(E\) as the smallest set satisfying:

- \(0\in E\).
- If \(n\in E\), then \(n+2\in E\).

We generate:

\[
0,\ 2,\ 4,\ 6,\ 8,\ldots
\]

Therefore:

\[
E=\{2k\mid k\in\mathbb{N}_0\}.
\]

If we omit the “smallest” condition, the entire set \(\mathbb{N}_0\) also contains 0 and is closed under adding 2. Thus, closure rules alone do not uniquely specify the set of even numbers.

### 7.3. Proving an element belongs to a recursively defined set

To prove \(x\in E\), we can provide a **finite derivation** from the base cases by applying the rules.

For example, to prove \(6\in E\):

\[
0\in E,\quad
2=0+2\in E,\quad
4=2+2\in E,\quad
6=4+2\in E.
\]

To prove an element does not belong to the set, we can use an invariant: prove that every generated element has property \(P\), and then show that the element in question does not have \(P\).

### 7.4. Inductive definition and closure rules

For a set generated by rules, we usually need two directions:

- **Closure:** every base element belongs to the set; applying the rules to elements in the set still produces elements in the set.
- **Minimality:** every other set containing the base elements and closed under the rules must contain the generated set.

These two properties determine precisely the smallest set described by the rules.

## 8. Recursion on data structures and syntax

### 8.1. Finite lists

A list over a set of elements \(A\) can be defined recursively:

- The empty list \([]\) is a list.
- If \(x\in A\) and \(L\) is a list, then \(x::L\) is a list.

Example:

\[
[a,b,c]=a::(b::(c::[])).
\]

Every non-empty list can be decomposed into a head element and a shorter tail.

### 8.2. Binary trees

A binary tree can be defined as:

- The empty tree \(\varnothing\) is a binary tree.
- If \(L,R\) are binary trees and \(x\) is a node label, then \(\operatorname{Node}(x,L,R)\) is a binary tree.

Example:

\[
\operatorname{Node}(a,\varnothing,\varnothing)
\]

is a tree with only a single root node.

A finite tree is constructed after finitely many applications of the rules. The tree structure allows defining the number of nodes recursively:

\[
\operatorname{size}(\varnothing)=0,
\]

\[
\operatorname{size}(\operatorname{Node}(x,L,R))
=1+\operatorname{size}(L)+\operatorname{size}(R).
\]

### 8.3. Arithmetic expressions

A set of expressions can be generated from:

- Every integer is an expression.
- If \(E_1,E_2\) are expressions, then \((E_1+E_2)\) is an expression.
- If \(E_1,E_2\) are expressions, then \((E_1\cdot E_2)\) is an expression.

The expression evaluation function is also defined structurally:

\[
\operatorname{eval}(n)=n,
\]

\[
\operatorname{eval}(E_1+E_2)
=\operatorname{eval}(E_1)+\operatorname{eval}(E_2),
\]

\[
\operatorname{eval}(E_1\cdot E_2)
=\operatorname{eval}(E_1)\cdot\operatorname{eval}(E_2).
\]

Each recursive call processes a subexpression with fewer nodes than the original expression.

## 9. Functions defined recursively on structures

### 9.1. Structural recursion

For lists or trees, it is not necessary to use a numerical index. We define the function according to how the object is constructed:

- Specify the result on the base structures.
- Specify the result on a newly constructed structure from the results on its subcomponents.

This is **structural recursion**.

For example, list length:

\[
\operatorname{len}([])=0,
\]

\[
\operatorname{len}(x::L)=1+\operatorname{len}(L).
\]

Each step drops the head element, so the sublist is shorter.

### 9.2. List sum function

Definition:

\[
\operatorname{sum}([])=0,
\]

\[
\operatorname{sum}(x::L)=x+\operatorname{sum}(L).
\]

For the list \([2,5,7]\):

\[
\begin{aligned}
\operatorname{sum}([2,5,7])
&=2+\operatorname{sum}([5,7])\\
&=2+5+\operatorname{sum}([7])\\
&=2+5+7+\operatorname{sum}([])\\
&=14.
\end{aligned}
\]

### 9.3. Validity and uniqueness

For a structural recursion function to be valid, we need:

1. Each base structure form has a defined result.
2. Each constructed structure form has a corresponding result rule.
3. The subcomponents on the right-hand side are already defined.
4. Recursive calls only descend to smaller substructures according to a finite measure.

Uniqueness can be proved by structural induction: two functions satisfying the same equations agree on the base structures, and if they agree on the subcomponents then they agree on the structure constructed from them.

## 10. From recursive definitions to recursive algorithms

### 10.1. Example: computing factorial

A direct implementation:

~~~python
def factorial(n):
    if not isinstance(n, int) or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n == 0:
        return 1
    return n * factorial(n - 1)
~~~

The argument of the recursive call decreases from \(n\) to \(n-1\). For \(n\) a non-negative integer, after finitely many steps we reach \(0\).

### 10.2. Structure of a recursive function

A recursive function usually needs to:

- Check whether the input belongs to the supported domain.
- Handle the base cases.
- Break the problem into one or more subproblems.
- Ensure each subproblem is smaller under an appropriate measure.
- Combine the subresults into the result for the current problem.

Not every recursive function makes only a single call. The recursion tree may have multiple branches, but every branch must terminate and the total number of calls must be finite if the program is to complete.

### 10.3. Example: list length

~~~python
def length(items):
    if items == []:
        return 0
    return 1 + length(items[1:])
~~~

The base case is the empty list. Each call removes one leading element, so the length decreases by one.

With a linked list, taking the tail usually only requires moving to the next node; with an array or dynamic list, creating a slice may copy data. The same mathematical definition can have different implementation costs.

## 11. Termination conditions for recursive algorithms

### 11.1. Having a base case is not enough

A function that has a base branch but never reaches that branch can still recurse infinitely.

Example:

~~~python
def bad(n):
    if n == 0:
        return 0
    return bad(n + 1)
~~~

For positive inputs, the argument increases indefinitely and never reaches 0. Thus having a base case does not imply every call terminates.

### 11.2. Proving termination with a decreasing measure

To prove a recursive function terminates, find a measure function:

\[
\mu:\text{Input}\rightarrow\mathbb{N}_0
\]

such that:

1. \(\mu\) is always a non-negative integer.
2. Each recursive call strictly decreases \(\mu\).
3. When \(\mu\) reaches the base value, the function makes no further recursive calls.

Since we cannot strictly decrease indefinitely in \(\mathbb{N}_0\), the call must terminate.

For example, with factorial, choose \(\mu(n)=n\). Each call transitions from \(n\) to \(n-1\), and \(n=0\) is the base case.

### 11.3. Multi-branch recursion

Fibonacci example:

~~~python
def fib(n):
    if not isinstance(n, int) or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

For \(n\geq2\), both arguments \(n-1\) and \(n-2\) are smaller than \(n\). Therefore every branch eventually reaches 0 or 1.

This function terminates, but the direct implementation repeats many computations. Termination does not mean efficiency; using memoization or dynamic programming can reduce computation time.

## 12. Invalid or underspecified forms of recursive definitions

### 12.1. Missing base case

Consider:

\[
f(n)=2f(n-1)\quad(n\geq1).
\]

There is no initial value such as \(f(0)\), so a unique sequence is not determined. Every choice \(f(0)=c\) produces a sequence:

\[
f(n)=c\,2^n.
\]

There are multiple solutions, so the given rule does not uniquely define a function.

### 12.2. Depending on the very value being defined

Consider:

\[
f(n)=f(n)+1.
\]

No number satisfies this equation. This is not a definition that produces valid values.

### 12.3. Depending on a larger index

Consider the rule:

\[
f(n)=f(n+1)+1.
\]

If the domain is \(\mathbb{N}_0\), the codomain is \(\mathbb{N}_0\), and the rule applies for all \(n\geq0\), then there is no solution. Indeed, we have:

\[
f(0)>f(1)>f(2)>\cdots,
\]

contradicting the fact that all values are non-negative integers. This rule gives no way to construct from smaller cases and cannot be satisfied on the stated domain and codomain.

This example shows that a rule needs a dependency direction compatible with the domain, or additional boundary conditions proved to be sufficiently strong.

### 12.4. Failing to specify the smallest set

If we only state “\(S\) contains 0 and if \(n\in S\) then \(n+2\in S\)” without saying \(S\) is the smallest set satisfying the condition, many sets satisfy it: the set of non-negative even numbers, all natural numbers, and several other larger sets.

To specify the generated set, we must explicitly state that we take the smallest set closed under the rules, or equivalently that it contains only elements producible by a finite derivation from the base.

### 12.5. Rule failing to preserve the codomain

If a function is required to take values in a set, but the rule can produce an element outside that set, the definition does not form a function of the declared type.

For example, \(f:\mathbb{N}_0\rightarrow\mathbb{N}_0\) with \(f(0)=0\) and \(f(n+1)=f(n)-1\) fails immediately at \(n=0\), because \(f(1)=-1\notin\mathbb{N}_0\).

## 13. Proving properties of recursive objects

### 13.1. Induction on the index

For a sequence \(a_0,a_1,\ldots\), to prove \(P(n)\) holds for all \(n\geq0\):

1. Prove \(P(0)\).
2. Assume \(P(n)\) holds.
3. Use the recursive definition to prove \(P(n+1)\).
4. Conclude by the principle of induction.

For example, with \(a_0=1\), \(a_{n+1}=2a_n\), we prove:

\[
a_n=2^n.
\]

The base case holds since \(a_0=1=2^0\). If \(a_n=2^n\), then:

\[
a_{n+1}=2a_n=2\cdot2^n=2^{n+1}.
\]

### 13.2. Structural induction

For a set generated by multiple constructors, prove according to each construction rule:

- Prove the property holds for each base form.
- Assume the property holds for the subcomponents.
- Prove the property still holds after applying the constructor.

For example, for finite binary trees, to prove that the size function always returns a non-negative integer:

- The empty tree has size 0.
- If the sizes of both subtrees are non-negative, then \(1+\operatorname{size}(L)+\operatorname{size}(R)\) is also non-negative.

Thus the property holds for every finitely generated tree.

### 13.3. Strong induction

In some definitions, the current value depends on multiple smaller cases rather than only \(n-1\). In that case, strong induction is often convenient:

- Base case: prove the initial cases.
- Inductive step: assume the statement holds for all indices smaller than \(n\), then prove it at \(n\).

For example, when proving that an integer greater than 1 can be factored into a product of primes, consider a number \(n\): if \(n\) is prime we are done; if composite, \(n=ab\) with \(1<a,b<n\), and apply the hypothesis to \(a,b\).

## 14. Distinguishing recursive definitions and recurrence relations

### 14.1. Recurrence relations

A **recurrence relation** is an equation describing a term of a sequence in terms of preceding terms.

Example:

\[
a_n=3a_{n-1}+2\quad(n\geq1).
\]

This relation does not uniquely determine a sequence unless an initial value is given. When we add:

\[
a_0=1,
\]

we determine:

\[
a_1=5,\quad a_2=17,\quad a_3=53,\ldots
\]

### 14.2. Complete recursive definition

A complete recursive definition of a sequence usually includes:

- Index domain.
- One or more initial values.
- Recurrence relation for the remaining indices.

Example:

\[
a_0=1,\qquad a_n=3a_{n-1}+2\quad(n\geq1).
\]

The recurrence relation is the rule; the initial condition completes the definition.

### 14.3. Higher-order recurrences

For a recurrence of order \(k\), the value \(a_n\) depends on at most \(k\) preceding terms. Typically \(k\) initial conditions are needed to determine the sequence.

For example, Fibonacci is a second-order recurrence:

\[
F_n=F_{n-1}+F_{n-2}\quad(n\geq2),
\]

with \(F_0=0,F_1=1\).

If one initial condition is missing, there will be multiple sequences satisfying the same recurrence relation.

## 15. Evaluating the validity of a recursive definition

When encountering a new recursive definition, check in turn:

1. **Domain:** is the input object a natural number, string, list, tree, or some other structure?
2. **Codomain:** which set must the result belong to?
3. **Base cases:** do all minimal forms already have a defined result?
4. **Coverage:** do the base cases and rules handle the entire domain?
5. **Determinism:** does each input have a unique result?
6. **Closure:** does the rule always produce a result inside the codomain?
7. **Dependency direction:** is each call or dependent component smaller under a well-founded relation?
8. **Existence:** can the object be constructed by finitely many applications of the rules?
9. **Uniqueness:** are any two objects satisfying the definition forced to be equal?
10. **Termination in implementation:** does every recursive call branch move toward a base case?

Not every definition requires a lengthy separate proof if it is a direct instance of a known recursion theorem. However, learners need to recognize the hypotheses required by that theorem.

## 16. Summary table of common structures

| Object | Base case | Recursive rule | Decreasing measure |
|---|---|---|---|
| Factorial | \(0!=1\) | \(n!=n(n-1)!\) | Value \(n\) |
| Fibonacci | \(F_0=0,F_1=1\) | \(F_n=F_{n-1}+F_{n-2}\) | Index \(n\) |
| List | \([]\) | \(x::L\) | Length |
| Binary tree | Empty tree | \(\operatorname{Node}(x,L,R)\) | Number of nodes |
| Expression | Constant | Combining subexpressions with operators | Number of syntax nodes |
| Non-negative even numbers | \(0\) | \(n\mapsto n+2\) | When checking backward, \(n\mapsto n-2\) |

The measure in the table is used in the direction of analyzing sub-objects or the proof process. For set-generating rules, the new object is larger than the previous element; to prove an element is generated, we consider a finite derivation chain backward to the base.

## 17. Common mistakes

- **Missing base cases:** the rule has no starting point to determine the first value.
- **Insufficient initial conditions:** a second-order recurrence given only one initial term.
- **Omitting the index domain:** the formula may refer to \(a_{-1}\) or an undefined value.
- **Non-deterministic rule:** one input has multiple possible outcomes.
- **Result outside the codomain:** the formula fails to preserve the declared value domain.
- **Having a base but not progressing toward it:** recursive calls increase the argument or enter a cycle.
- **Confusing closure with minimality:** a set closed under the rules is not necessarily the smallest generated set.
- **Not proving uniqueness:** multiple functions or sets may satisfy the same stated conditions.
- **Confusing recursion with induction:** one defines or constructs, the other proves properties.
- **Assuming program termination is enough:** we must check that the result matches the specification and inputs belong to the supported domain.
- **Ignoring cost:** a recursive function may terminate yet repeat too many computations or use excessive stack depth.

## 18. Self-check

1. What are the two basic components a recursive definition usually has?
2. Why does the Fibonacci definition need two base cases?
3. What does the recursion theorem on \(\mathbb{N}_0\) guarantee?
4. Why must the rule keep results inside the codomain?
5. What does a strictly decreasing measure help prove?
6. What is a well-founded relation?
7. Why does a set defined by generating rules need the “smallest set” condition?
8. Distinguish an existence proof from a uniqueness proof.
9. How does structural recursion differ from recursion on indices?
10. Why is having a base case still insufficient to guarantee program termination?
11. How many initial conditions does a third-order recurrence typically need?
12. Distinguish a recursive definition from mathematical induction.

**Suggested answers:**

1. Base cases and a recursive rule.
2. Because each term from \(n=2\) onward depends on the two preceding terms.
3. Given an initial value and a rule determining the next step within the codomain, there exists a unique function on all non-negative integers.
4. So that the function has the declared mapping type and every value is valid.
5. It guarantees there cannot be an infinite descending chain of calls in the natural numbers, thereby proving termination.
6. A relation that does not permit infinite descending chains.
7. Because many larger sets can also be closed under the rules; the smallest set selects precisely the finitely generated elements.
8. Existence proves at least one object satisfies the conditions; uniqueness proves any two objects satisfying them are equal.
9. Structural recursion follows the subcomponents of a list, tree, or syntax; recursion on indices follows the order of the natural numbers.
10. Because a branch may never progress toward a base case.
11. Typically three initial conditions are needed.
12. Recursion defines or constructs objects from simpler cases; induction proves properties across all constructed objects.

## 19. Connection to upcoming topics

Recursive definitions provide a common language for describing sequences, sets, lists, trees, expressions, and algorithms. A reliable definition must clearly state the domain, base cases, construction rules, closure, and dependency direction. For objects generated from rules, the smallest-set condition avoids ambiguous descriptions.

Induction is the natural tool for proving properties of recursive objects; decreasing measures and well-founded relations help prove that construction processes or program calls terminate. These ideas form the foundation for studying recurrence relations, solving recurrences, and analyzing the complexity of recursive algorithms.
