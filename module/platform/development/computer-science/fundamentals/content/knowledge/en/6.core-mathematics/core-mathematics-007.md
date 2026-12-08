# Mathematical Induction and Structural Induction

A program can pass ten datasets and still fail on the eleventh. When claiming an algorithm is correct for **every valid input**, we need an argument that goes beyond testing individual cases. **Mathematical induction** and **structural induction** are two proof methods that cover vast—even infinite—collections of objects using a finite number of reasoning steps.

Mathematical induction typically follows **integer size or index**: true at the starting point and preserved at the next step implies true for the entire index sequence. Structural induction follows **how objects are constructed**: true for basic objects and preserved when combining smaller objects into larger ones implies true for every object built by those rules.

This is a foundational pillar of computer science. It proves the correctness of loops, recursive functions, list/tree operations, expression optimizers, graph algorithms, and data-processing rules in real systems.

## 1. Why Must We Use Induction?

Consider the statement:

\[
1+2+\cdots+n=\frac{n(n+1)}2,\qquad n\ge1.
\]

Testing \(n=1,2,3\) only confirms three cases. Since positive integers are infinite, testing finitely many cases can never constitute a general proof. Induction solves this by establishing:

1. **A starting point:** the statement holds at the smallest value.
2. **Propagation of truth:** if the statement holds at an arbitrary value, it holds at the next value.

Intuitively, it resembles a row of dominoes: the first domino falls, and whenever the \(k\)-th domino falls, the \((k+1)\)-th domino also falls. However, that is only an analogy; a **proof** must explicitly demonstrate both the base condition and a valid transition step.

Do not confuse **mathematical induction** with **inductive reasoning from observations** in everyday life. From a series of successful trials, you only gain empirical evidence; in mathematical induction, you establish a rigorous deductive rule covering every case in the stated domain.

## 2. Principle of Mathematical Induction

Suppose \(P(n)\) is a proposition defined for every integer \(n\ge n_0\). To prove:

\[
\forall n\in\mathbb Z,\ n\ge n_0:\ P(n),
\]

we carry out two parts.

**Base case:** prove \(P(n_0)\) holds.

**Inductive step:** for an **arbitrary** integer \(k\ge n_0\), assume \(P(k)\) holds (this is the **inductive hypothesis**) and prove from it that \(P(k+1)\) holds:

\[
P(k)\Longrightarrow P(k+1).
\]

Once both parts are proven, the principle of mathematical induction allows concluding \(P(n)\) holds for **all** \(n\ge n_0\).

~~~text
P(n0) is true
   |
   v
P(n0+1) is true
   |
   v
P(n0+2) is true
   |
  ...
   |
   v
P(n) is true for all n >= n0
~~~

An important distinction: in the inductive step, we are **permitted to assume** \(P(k)\) holds in order to prove an implication. We are **not permitted** to simply assert \(P(k+1)\) holds or implicitly rely on the conclusion being proved without argument.

### 2.1. Example: Sum of the First Odd Numbers

**Proposition:** For every integer \(n\ge1\):

\[
1+3+5+\cdots+(2n-1)=n^2.
\]

**Base case:** \(n=1\); the left-hand side is \(1\), and the right-hand side is \(1^2=1\). The proposition holds.

**Inductive hypothesis:** for an arbitrary \(k\ge1\), assume:

\[
1+3+\cdots+(2k-1)=k^2.
\]

**Inductive step:** the sum of the first \(k+1\) odd numbers equals the sum of the first \(k\) odd numbers plus the next odd number:

\[
\begin{aligned}
1+3+\cdots+(2k-1)+(2(k+1)-1)
&=k^2+(2k+1)\\
&=(k+1)^2.
\end{aligned}
\]

This is precisely \(P(k+1)\). Thus by the principle of induction, the formula holds for all \(n\ge1\).

**Why is this argument valid?** Because in the inductive step, we only replace **the prefix sum assumed true** with \(k^2\), then transform algebraically to obtain the expression for the next case.

### 2.2. Example: Divisibility

**Proposition:** For every integer \(n\ge1\), \(7^n-1\) is divisible by \(6\).

**Base case:** \(7^1-1=6\), which is divisible by \(6\).

**Inductive hypothesis:** assume \(7^k-1=6m\) for some \(m\in\mathbb Z\).

**Inductive step:**

\[
\begin{aligned}
7^{k+1}-1
&=7\cdot7^k-1\\
&=7(7^k-1)+6\\
&=7\cdot6m+6\\
&=6(7m+1).
\end{aligned}
\]

Since \(7m+1\) is an integer, \(7^{k+1}-1\) is divisible by \(6\). Hence the statement holds for all \(n\ge1\).

This example illustrates a common technique: **rewrite the expression at step \(k+1\)** so that the exact expression known from the inductive hypothesis appears.

### 2.3. Example: Proving an Inequality

**Proposition:** For every integer \(n\ge0\):

\[
2^n\ge n+1.
\]

**Base case:** \(n=0\), \(2^0=1=0+1\).

**Inductive hypothesis:** \(2^k\ge k+1\) for \(k\ge0\).

**Inductive step:** from the hypothesis:

\[
2^{k+1}=2\cdot2^k\ge2(k+1)\ge k+2.
\]

The final inequality holds because \(2k+2\ge k+2\) when \(k\ge0\). This gives \(P(k+1)\).

When proving inequalities, explain why **each multiplication or comparison preserves direction**. Multiplying an inequality by a negative number without flipping the sign invalidates the reasoning.

## 3. Strong Induction: Using All Smaller Cases

**Strong induction** has an inductive step that differs in how the hypothesis is stated. To prove \(P(n)\) for all \(n\ge n_0\), we:

1. Prove the necessary base cases.
2. For \(n>n_0\), assume **all** statements \(P(m)\) hold for \(n_0\le m<n\).
3. Use those assumptions to prove \(P(n)\).

We write:

\[
\left(\forall m\in\mathbb Z,\ n_0\le m<n:\ P(m)\right)\Longrightarrow P(n).
\]

Strong induction is **no more powerful in proving ability** than ordinary induction on non-negative integers: the two principles are equivalent. The word "strong" merely indicates that **the inductive hypothesis available at the transition step covers more cases**, which is often more natural when a problem depends on multiple smaller sizes.

### 3.1. Example: Every Integer ≥ 2 Factors into Primes

**Proposition:** Every integer \(n\ge2\) is either prime or a product of finitely many prime numbers.

**Base case:** \(n=2\) is prime.

**Strong inductive step:** consider \(n>2\). Assume the proposition holds for **all** integers \(m\) satisfying \(2\le m<n\).

- If \(n\) is prime, the proposition holds immediately.
- If \(n\) is composite, there exist \(a,b\in\mathbb Z\) with \(n=ab\) and \(2\le a<n,\ 2\le b<n\).
- By the strong inductive hypothesis, both \(a\) and \(b\) factor into products of primes.
- Combining those two factorizations yields a prime factorization of \(n\).

Thus the proposition holds for \(n\), and hence for all integers \(n\ge2\).

This proof establishes **existence** of a prime factorization; it **does not yet prove uniqueness** of that factorization. The two conclusions must not be conflated.

### 3.2. Why Is Ordinary Induction Awkward Here?

When \(n\) is composite, the subproblems have sizes \(a\) and \(b\), not necessarily \(n-1\). Knowing only \(P(n-1)\) does not directly apply to both factors. Strong induction permits using **every size smaller than \(n\)**, matching the structure of factorization.

Similarly, to prove correctness of a recursive algorithm that calls itself on inputs of arbitrarily smaller sizes, strong induction on input size is usually the natural formulation.

### 3.3. When a Formula Depends on Multiple Preceding Indices

The Fibonacci sequence is defined by:

\[
F(0)=0,\quad F(1)=1,\quad F(n)=F(n-1)+F(n-2)\ (n\ge2).
\]

To prove a property via the **two** preceding terms, we need hypotheses for both \(F(k)\) and \(F(k-1)\). We can use strong induction, or ordinary induction with **two base cases** and a hypothesis strengthened to a pair of properties. Which method is clearer depends on the statement being proved.

There is no rule that "induction only ever needs one base case". The base cases must suffice for the transition steps to **actually cover** every object in the domain.

## 4. Why Is Induction Valid? Connection to the Well-Ordering Principle

The set of non-negative integers has the **well-ordering** property: every **non-empty** subset of it has a smallest element. From this we can see why induction yields a universal conclusion.

Suppose we proved \(P(n_0)\) and \(P(k)\Rightarrow P(k+1)\) for all \(k\ge n_0\), yet there still existed some \(n\ge n_0\) where \(P(n)\) is false.

Consider the set of **counterexamples**. Because this set is non-empty and bounded below by \(n_0\), it has a smallest element \(m\).

- \(m\) cannot equal \(n_0\), because the base case holds.
- Therefore \(m>n_0\), and \(m-1\ge n_0\).
- Because \(m\) is the **smallest** counterexample, \(P(m-1)\) is true.
- By the inductive step, \(P(m)\) must be true, contradicting that \(m\) is a counterexample.

Hence no counterexample exists, so the statement holds for all \(n\ge n_0\).

This is the **minimal counterexample proof**, linking induction with **proof by contradiction**. In computer science, the same idea appears when proving there cannot be a smallest failing input if every strictly smaller subproblem is handled correctly.

## 5. From Induction on Numbers to Structural Induction

Not all data is naturally described by a single integer \(n\). Program structures are often **nested**:

- Lists consist of the empty list or an element attached to a remaining list.
- Trees consist of a base node or a node holding subtrees.
- Expressions consist of constants, variables, or operators combining subexpressions.
- Syntax trees, program statements, and other data structures are built by **generative rules**.

For such objects, **structural induction** proves a property \(P(x)\) by following **how \(x\) is built**.

Suppose a data type is defined by **constructors** (rules for building objects). The general method:

1. **Base cases:** prove the property for every object built by constructors **with no recursive components**.
2. **Structural step:** for each constructor taking recursive subcomponents of the same type, **assume the property holds on all those subcomponents**, then prove it holds for the combined object.
3. Conclude the property holds on **every finite object** generated by the defining rules.

~~~text
Basic constructors
      |
      v
Property P holds for smallest objects
      |
      v
For each combining constructor:
  assume P holds for all subcomponents
  prove P holds for the newly built structure
      |
      v
P holds for every valid finite structure
~~~

The key point is that **the inductive hypothesis is attached to subcomponents**, rather than simply an "index \(k\)" as in ordinary induction. Structural induction can be viewed as induction over the relation "constructed from smaller subcomponents".

## 6. Induction on Lists: Proving Append Preserves Length

Consider finite lists built by two constructors:

\[
\operatorname{List}(A) ::= \operatorname{Nil}\mid
\operatorname{Cons}(x,xs),
\]

where \(x\in A\) and \(xs\) is a list of the same type.

- \(\operatorname{Nil}\) is the empty list.
- \(\operatorname{Cons}(x,xs)\) is a list with head element \(x\) and tail \(xs\).

Operations are defined recursively:

\[
\begin{aligned}
\operatorname{len}(\operatorname{Nil})&=0,\\
\operatorname{len}(\operatorname{Cons}(x,xs))&=1+\operatorname{len}(xs),\\
\operatorname{append}(\operatorname{Nil},ys)&=ys,\\
\operatorname{append}(\operatorname{Cons}(x,xs),ys)
&=\operatorname{Cons}(x,\operatorname{append}(xs,ys)).
\end{aligned}
\]

**Proposition to prove:** For all finite lists \(xs\) and \(ys\):

\[
\boxed{\operatorname{len}(\operatorname{append}(xs,ys))
=\operatorname{len}(xs)+\operatorname{len}(ys).}
\]

We perform **structural induction on \(xs\)**, while \(ys\) is an **arbitrary but fixed** list.

### 6.1. Base Case: Empty List

For \(xs=\operatorname{Nil}\):

\[
\begin{aligned}
\operatorname{len}(\operatorname{append}(\operatorname{Nil},ys))
&=\operatorname{len}(ys)\\
&=0+\operatorname{len}(ys)\\
&=\operatorname{len}(\operatorname{Nil})+\operatorname{len}(ys).
\end{aligned}
\]

Thus the property holds at the base case.

### 6.2. Structural Step: Prepending an Element

Suppose \(xs\) is an arbitrary list, and the **inductive hypothesis** states:

\[
\operatorname{len}(\operatorname{append}(xs,ys))
=\operatorname{len}(xs)+\operatorname{len}(ys).
\]

We prove the property for \(\operatorname{Cons}(x,xs)\):

\[
\begin{aligned}
&\operatorname{len}(
  \operatorname{append}(\operatorname{Cons}(x,xs),ys))\\
&=\operatorname{len}(
  \operatorname{Cons}(x,\operatorname{append}(xs,ys)))\\
&=1+\operatorname{len}(\operatorname{append}(xs,ys))\\
&=1+\operatorname{len}(xs)+\operatorname{len}(ys)\\
&=\operatorname{len}(\operatorname{Cons}(x,xs))+\operatorname{len}(ys).
\end{aligned}
\]

The third line applies the **inductive hypothesis**. The proposition holds for the new list. Because every finite list is built from `Nil` and `Cons`, the property holds for all of them.

### 6.3. Illustrative Python Implementation

In Python, lists are normally stored using `list`, but the constructor idea can be illustrated with **tuples**:

~~~python
NIL = None


def cons(head, tail):
    return (head, tail)


def length(xs):
    if xs is NIL:
        return 0
    head, tail = xs
    return 1 + length(tail)


def append(xs, ys):
    if xs is NIL:
        return ys
    head, tail = xs
    return cons(head, append(tail, ys))


xs = cons(4, cons(7, NIL))
ys = cons(2, NIL)

assert length(append(xs, ys)) == length(xs) + length(ys) == 3
~~~

The snippet directly mirrors the two cases in the proof. It is suitable for small lists to learn the concept; very deep linear recursion can hit Python's call-stack limit. In real applications, loops and standard data structures are more appropriate for joining or traversing long lists.

## 7. Induction on Trees: Every Branch Needs a Hypothesis

A **full binary tree** (meaning every internal node has **exactly two** children) can be built by:

\[
\operatorname{Tree}::=
\operatorname{Leaf}(v)\ \mid\
\operatorname{Fork}(left,right).
\]

Here every object is a **finite, non-empty** tree. There are two kinds of nodes:

- **Leaf:** leaf node, with no children.
- **Fork:** internal node, with exactly two subtrees.

Let \(L(T)\) be the **number of leaves** and \(I(T)\) be the **number of internal nodes** of tree \(T\). We want to prove:

\[
\boxed{L(T)=I(T)+1.}
\]

### 7.1. Base Case: Single-Leaf Tree

For \(T=\operatorname{Leaf}(v)\), we have:

\[
L(T)=1,\qquad I(T)=0.
\]

Hence \(L(T)=I(T)+1\). Base case holds.

### 7.2. Structural Step: Combining Two Subtrees

Assume the proposition holds for **both** subtrees \(A,B\):

\[
L(A)=I(A)+1,\qquad L(B)=I(B)+1.
\]

Consider \(T=\operatorname{Fork}(A,B)\). The numbers of leaves and internal nodes are:

\[
L(T)=L(A)+L(B),
\]

\[
I(T)=1+I(A)+I(B).
\]

Applying both inductive hypotheses:

\[
\begin{aligned}
L(T)&=I(A)+1+I(B)+1\\
&=I(A)+I(B)+2\\
&=[1+I(A)+I(B)]+1\\
&=I(T)+1.
\end{aligned}
\]

Thus the property holds for `Fork`, and by structural induction, for every finite tree defined as above.

### 7.3. Why Must the Tree Definition Be Stated Exactly?

If an internal node is allowed to have **only one** child, \(L=I+1\) can fail. For example, a tree with one root having one leaf child has \(L=1\) and \(I=1\), yet \(1\ne1+1\).

This counterexample does not refute the proof just given: it lies **outside the proposition's domain**, because it does not satisfy the full binary tree definition. Thus specifying the object domain is part of the proof, not a minor detail.

### 7.4. Diagrammatic Intuition

~~~text
               Fork              Internal nodes: 3
              /    \             Leaf nodes:     4
           Fork     Leaf(D)
          /    \
       Leaf(A)  Fork
               /   \
           Leaf(B) Leaf(C)

L = 4; I = 3; L = I + 1
~~~

In a learning platform, trees can represent lesson menus or expression syntax. Structural induction helps prove that **traversal, counting, and transformation** rules work for every valid tree without enumerating every tree shape.

## 8. Structural Induction on Expressions: Does an Optimizer Preserve Results?

Compilers and formula evaluators frequently operate on an **abstract syntax tree (AST)**. Consider a pure integer expression language:

\[
e ::= \operatorname{Num}(n)\mid\operatorname{Add}(e_1,e_2),
\]

where \(n\in\mathbb Z\). Evaluation semantics are defined by:

\[
\begin{aligned}
\operatorname{eval}(\operatorname{Num}(n))&=n,\\
\operatorname{eval}(\operatorname{Add}(a,b))
&=\operatorname{eval}(a)+\operatorname{eval}(b).
\end{aligned}
\]

Suppose an **expression optimizer** removes additions with 0. Working bottom-up from subexpressions, it applies the rules:

\[
\operatorname{Add}(\operatorname{Num}(0),x)\to x,
\]

\[
\operatorname{Add}(x,\operatorname{Num}(0))\to x.
\]

Otherwise, it keeps an `Add` node with both branches simplified. We must prove:

\[
\boxed{\forall e:\ \operatorname{eval}(\operatorname{simplify}(e))
=\operatorname{eval}(e).}
\]

This is a **semantics-preservation** theorem: changing internal structure without changing observable value.

### 8.1. Proof by Constructors

**Base case — `Num(n)`:** the optimizer leaves constants unchanged. Thus both sides of the equality equal \(n\).

**Structural step — `Add(a,b)`:** assume:

\[
\operatorname{eval}(\operatorname{simplify}(a))
=\operatorname{eval}(a),
\]

\[
\operatorname{eval}(\operatorname{simplify}(b))
=\operatorname{eval}(b).
\]

Let \(a'=\operatorname{simplify}(a)\) and \(b'=\operatorname{simplify}(b)\).

- If \(a'\) is `Num(0)`, `simplify(Add(a,b))` returns \(b'\). Its value equals \(\operatorname{eval}(b)=0+\operatorname{eval}(b)=\operatorname{eval}(\operatorname{Add}(a,b))\).
- If \(b'\) is `Num(0)`, by symmetry the result \(a'\) has the same value as the original expression.
- Otherwise, the result is `Add(a',b')`. By both inductive hypotheses, its value equals the sum of the values of \(a\) and \(b\), matching the original expression.

Thus the optimizer preserves value for `Add`. By structural induction, it holds for every finite expression in the defined language.

### 8.2. Illustrative Implementation

~~~python
# Expressions have the form ("num", n) or ("add", left, right).
def evaluate(expr):
    if expr[0] == "num":
        return expr[1]
    if expr[0] == "add":
        return evaluate(expr[1]) + evaluate(expr[2])
    raise ValueError("Invalid expression")


def simplify(expr):
    if expr[0] == "num":
        return expr
    if expr[0] != "add":
        raise ValueError("Invalid expression")

    left = simplify(expr[1])
    right = simplify(expr[2])
    if left == ("num", 0):
        return right
    if right == ("num", 0):
        return left
    return ("add", left, right)


expr = ("add", ("num", 0),
        ("add", ("num", 7), ("num", 0)))
assert evaluate(expr) == 7
assert evaluate(simplify(expr)) == 7
assert simplify(expr) == ("num", 7)
~~~

The proof above assumes **finite, well-formed expressions over mathematical integers with no side effects**. When extending to floating-point numbers, operations may obey rounding rules or have special values; if expressions have side effects, removing or reordering operations can alter behavior. Hence when applying an optimization rule to a real language, consider **the actual language semantics**, not just idealized algebra.

## 9. Induction and Program Correctness

Induction appears directly in two familiar programming patterns:

1. **Loops:** induction over iteration count, expressed via a **loop invariant**.
2. **Recursive functions:** induction over input size or data structure, expressed via the **assumption that subproblem calls return correct results**.

### 9.1. Loop Example: Proving a Summation Function

~~~python
def sum_values(values):
    total = 0
    for value in values:
        total += value
    return total
~~~

Suppose `values` is a list of \(n\) integers and addition is **overflow-free** integer addition. Let:

\[
P(k):\quad total=\sum_{i=0}^{k-1}values[i]
\]

**immediately before** processing element \(k\), for \(0\le k\le n\).

- **Base case \(k=0\):** no elements processed yet; `total=0` matches the empty sum.
- **Inductive step:** if before step \(k\), `total` equals the sum of the first \(k\) elements, after `total += values[k]`, it equals the sum of the first \(k+1\) elements.
- **Termination:** after \(n\) steps, `total` equals the sum of the entire list.

This proves **partial correctness** when the loop terminates. Because the list is finite and `for` visits each element once, we also have grounds to conclude **termination**.

### 9.2. Recursive Example: Proving Tree Sum

For a tree whose nodes hold values and subtrees, define:

\[
\operatorname{treeSum}(T)=value(T)+
\sum_{C\in children(T)}\operatorname{treeSum}(C).
\]

Prove the algorithm returns the correct sum of node values by **structural induction**:

- **Leaf node:** has no children; the function returns the node's own value, which is correct.
- **Internal node:** assume recursive calls on **each subtree** return that subtree's exact sum. Adding the children's sums to the current node's value yields the total sum because every node belongs to exactly one part.

This correctness assumes the input is a **finite tree**. If the input contains cycles or shared nodes under graph semantics, the function could loop forever or double-count shared nodes. The specification and input structure determine whether the proof applies.

### 9.3. Correctness of Output vs. Termination

A proof might only show "**if the program terminates, the output is correct**". To prove the program **definitely terminates**, an additional **progress** argument is needed.

For instance, recursion on a list of \(n\) elements recurses on a tail of length \(n-1\), so the measure \(n\) strictly decreases toward 0. For tree recursion, the measure can be **subtree node count**, which shrinks when moving to a strict subtree of a finite tree. In a graph with cycles, "moving to a neighbor" does not automatically make progress.

In summary:

\[
\text{Total correctness}
=\text{Partial correctness}+\text{Termination}.
\]

This summarizes two proof obligations that must both be met, not arithmetic addition.

### 9.4. Complexity Analysis Using Induction

If a function processes one element and recurses on the rest, step count may satisfy:

\[
T(n)=T(n-1)+c,\quad T(0)=d,
\]

with non-negative constants \(c,d\). Expanding or proving by induction shows:

\[
T(n)=d+cn=\Theta(n)\quad\text{when }c>0.
\]

An algorithm that halves the input and recurses on **one half** may satisfy \(T(n)=T(\lfloor n/2\rfloor)+\Theta(1)\), yielding \(O(\log n)\). Merge sort typically satisfies \(T(n)=2T(n/2)+\Theta(n)\), giving \(\Theta(n\log n)\) in the standard model.

**Recurrences** describe cost; **induction** can prove a closed formula or upper bound on cost is valid. Do not confuse a recursive formula for **computing a value** with a recurrence for **counting steps**.

## 10. How Do Size Induction and Structural Induction Differ?

The two methods are closely related yet differ in presentation.

| Aspect | Ordinary mathematical induction | Strong induction | Structural induction |
| --- | --- | --- | --- |
| Object | Index \(n\ge n_0\) | Index \(n\ge n_0\) | Lists, trees, expressions, recursively generated structures |
| Base case | \(P(n_0)\) | All required starting values | Every constructor with no recursive subcomponents |
| Hypothesis | \(P(k)\) | \(P(m)\) for all \(m<k\) in domain | \(P\) for each recursive subcomponent |
| Proof step | \(P(k+1)\) | \(P(k)\) from smaller cases | \(P\) for the combined object from its parts |
| Suited for | Sums over \(n\), linear loops | Algorithms using multiple smaller sizes | Trees, ASTs, lists, nested expressions |

One can prove a tree property by **strong induction on node count**, since each subtree has fewer nodes than the parent tree. Conversely, structural induction is often shorter because it directly mirrors constructors `Leaf` and `Fork`, avoiding separate reasoning about every tree of a given node count.

Do not conflate "tree depth" with "tree node count". Many different trees share the same height, and an argument based solely on height must verify that subtrees have strictly smaller height and that the hypothesis suffices for the combining step.

## 11. Induction on Dependency Structures and Graphs

Directed graphs can model **course prerequisites**, **software package dependencies**, or **task workflows**. However, graphs are not automatically trees.

Example:

~~~text
    A
   / \
  B   C
   \ /
    D
~~~

If edges mean "depends on", node \(D\) can be shared by \(B\) and \(C\). A naive recursive traversal from \(A\) can visit \(D\) **twice**. If an edge creates a cycle, recursion without visited tracking may not terminate at all.

For a **directed acyclic graph (DAG)**, properties can be proved along a **topological order** or by a well-founded measure such as maximum remaining path length to a sink. At a node, assume the property holds at its already-processed dependencies, then prove it for the current node.

This extends the spirit of induction: **an acyclic dependency relation** allows organizing a proof from established cases. Unlike trees, special attention is needed for **shared nodes**, whether to "count once or count per path", and cycle detection.

### 11.1. Example: Study Order Satisfying Prerequisites

If every edge \(u\to v\) means "lesson \(u\) must be taken before lesson \(v\)", a topological order \(v_1,\ldots,v_n\) ensures every edge has its source before its target.

This can be proved by induction on the number of scheduled lessons:

- **Base case:** zero lessons scheduled; "every edge among scheduled lessons is in proper order" holds.
- **Step:** pick an unscheduled lesson **with no remaining unscheduled prerequisites** and place it next. All its prerequisites appeared earlier, preserving the property.

To guarantee such a lesson exists at every step while vertices remain, use the fact that every non-empty finite DAG has at least one vertex with in-degree 0 in the remaining subgraph. If a dependency cycle exists, the procedure can get stuck with no eligible lesson.

Note that edge orientation must stay consistent from the start; reversing edge meaning reverses which vertex is eligible next.

## 12. Common Mistakes in Induction Proofs

| Mistake | Symptom | Why is it wrong? | How to fix |
| --- | --- | --- | --- |
| Missing base case | Only proving \(P(k)\Rightarrow P(k+1)\). | No starting truth from which any real case follows. | Prove \(P(n_0)\) and every needed base case. |
| Step not for arbitrary \(k\) | Only checking from \(n=3\) to \(n=4\). | Fails to prove the rule for all \(k\) in the domain. | Write explicitly "for arbitrary \(k\ge n_0\)". |
| Assuming the conclusion | Substituting \(P(k+1)\) into the manipulation. | Circular reasoning. | Use only the inductive hypothesis and established facts. |
| Base case mismatches domain | Claim starts at 0 but only checks \(n=1\). | The \(n=0\) case goes unproved. | State \(n_0\) clearly before starting. |
| Insufficient base cases | Recurrence needs \(P(n-1),P(n-2)\) with only one base value. | The first transition lacks enough hypotheses. | Provide enough base cases or use strong induction. |
| Invalid algebraic step | Multiplying an inequality by a negative number without flipping it. | The operation does not preserve truth as used. | Justify every step and sign condition. |
| Skipping constructors | Proving for leaves while ignoring two-child nodes. | Fails to cover all ways of building the structure. | List every constructor of the data type. |
| Missing hypothesis on a branch | For a binary tree, only using \(P(left)\). | No basis for the right subtree's property. | State hypotheses for **every recursive component**. |
| Changing structure domain mid-proof | Proving for full trees then applying to single-child trees. | Object definition changed midway. | Keep definitions consistent or prove a new proposition. |
| Confusing trees with graphs | Revisiting shared nodes or hitting cycles. | "Child" relation might not strictly shrink. | Handle shared nodes, cycles, and proper progress measures. |
| Confusing testing with proof | Checking 1,000 examples and concluding "all cases". | Finite tests cannot cover an infinite domain. | Give a proof; use tests as implementation evidence. |

### 12.1. A Famous Flawed "Proof": All Horses Are the Same Color

Suppose we try to prove "in any group of \(n\ge1\) horses, all have the same color".

- For \(n=1\), the claim holds.
- Assume in every group of \(n\) horses, all share the same color.
- For \(n+1\) horses, take the first \(n\) horses and the last \(n\) horses. Both groups are monochromatic by hypothesis. The **flawed** proof claims the two groups share at least one horse, so both groups must have the same color.

When transitioning from \(n=1\) to \(n=2\), "the first 1 horse" and "the last 1 horse" **have no horse in common**. Therefore, the overlap step **fails at \(n=1\)** and does not hold for all \(n\ge1\). The inductive step breaks precisely at the link from the base case.

Lesson: an inductive step must hold for **every case in the domain**, especially right at the boundary next to the base case. Having the template "base + hypothesis + step" is not enough if a hidden assumption in the step fails.

### 12.2. When the Inductive Statement Must Be Strengthened

Sometimes the original claim is too weak for the inductive hypothesis to carry the step. For example, to prove that `reverse` reverses a list and reversing twice restores the original list, we typically need a lemma:

\[
\operatorname{reverse}(\operatorname{append}(xs,ys))
=\operatorname{append}(\operatorname{reverse}(ys),
\operatorname{reverse}(xs)).
\]

This lemma involves **two lists** and is stronger and more useful than merely assuming `reverse(reverse(xs)) = xs` for one list. When a recursive proof gets stuck, check whether **stating a more general lemma or strengthening the invariant** helps, rather than smuggling an unproved result into the middle of a derivation.

## 13. Guided Practice Exercises

### Exercise 1 — Sum of Natural Numbers

**Problem:** Prove by induction:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}{2}\quad(n\ge1).
\]

**Solution hint:** base case \(n=1\) has both sides equal to 1. Assume sum up to \(k\) is \(k(k+1)/2\). Then:

\[
\begin{aligned}
\sum_{i=1}^{k+1}i
&=\frac{k(k+1)}2+(k+1)\\
&=\frac{(k+1)(k+2)}2.
\end{aligned}
\]

This is the statement at \(k+1\).

### Exercise 2 — Number of Bit Strings of Length \(n\)

**Problem:** Prove that the set of bit strings of length \(n\) has \(2^n\) elements, for \(n\ge0\).

**Solution hint:** for \(n=0\), there is exactly one empty string, equal to \(2^0\). Assume there are \(2^k\) strings of length \(k\). Each string of length \(k+1\) is formed uniquely by appending 0 or 1 to a string of length \(k\). There are \(2\cdot2^k=2^{k+1}\) strings. This also illustrates the connection between induction and **bit-level information representation**.

### Exercise 3 — Strong Induction: Making Change with 3 and 5

**Problem:** Prove every integer \(n\ge8\) can be written as \(3a+5b\) with non-negative integers \(a,b\).

**Solution hint:** multiple base cases are needed: \(8=3+5\), \(9=3+3+3\), \(10=5+5\). For \(n\ge11\), \(n-3\ge8\) is smaller than \(n\); by the strong inductive hypothesis, \(n-3=3a+5b\). Then \(n=3(a+1)+5b\). Three consecutive base cases are required so that stepping by +3 covers every integer from 8 onward.

### Exercise 4 — Structural Induction on Lists

**Problem:** Given `map(f,xs)` applying `f` to every element of a finite list \(xs\), prove:

\[
\operatorname{len}(\operatorname{map}(f,xs))
=\operatorname{len}(xs).
\]

**Solution hint:** for the empty list, both lengths are 0. For `Cons(x,xs)`, `map` produces `Cons(f(x),map(f,xs))`; taking length gives \(1+\operatorname{len}(\operatorname{map}(f,xs))\), which equals \(1+\operatorname{len}(xs)\) by the inductive hypothesis. Assume `f` is defined on every element in the domain and does not alter list structure.

### Exercise 5 — Structural Induction on Trees

**Problem:** For trees `Leaf(v) | Fork(left,right)` as in Section 7, prove the total number of nodes \(N(T)\) is always odd.

**Solution hint:** base case `Leaf` has 1 node, which is odd. For `Fork(A,B)`, both subtrees have odd node counts by the inductive hypothesis; total nodes equal \(1+N(A)+N(B)\). Since the sum of two odd numbers is even, adding 1 yields an odd number. This also follows from \(N=I+L=2I+1\) when \(L=I+1\).

### Exercise 6 — Spotting the Flaw in a Proof

**Problem:** Someone writes: "\(P(1)\) is true; assume \(P(k)\) is true; since \(k+1>k\), \(P(k+1)\) is also true. Hence \(P(n)\) holds for all \(n\)." Is this valid?

**Solution hint:** no. From \(k+1>k\) alone, **one cannot deduce** that property \(P\) is preserved. A specific link \(P(k)\Rightarrow P(k+1)\) must be proved from the definition of \(P\).

### Exercise 7 — Correctness and Termination

**Problem:** A recursive function returns \(0\) when \(n=0\), and otherwise returns \(n+f(n+1)\). Can induction be used to claim it computes the sum from 1 to \(n\)?

**Solution hint:** for \(n>0\), the subproblem \(n+1\) is **larger**, not moving toward base case \(0\). The function does not terminate on positive inputs in an unbounded integer model. The right formula recurses on \(n-1\), with domain \(n\ge0\): \(f(0)=0,\ f(n)=n+f(n-1)\).

### Exercise 8 — Proving Limits of an Optimization

**Problem:** Why does the proof `eval(simplify(e))=eval(e)` in Section 8 **not automatically** apply to a language with a print-to-screen operation?

**Solution hint:** the definition of `eval` only returns an integer and does not model a trace of side effects. If a subexpression prints something and the optimizer deletes it, the final return value may match while **observable behavior** differs. Proving semantic preservation for the richer language requires extending the specification and proving side-effect preservation too.

## 14. Procedure for Choosing an Induction Method

When starting a proof, ask:

~~~text
1. What objects am I proving P for?
   - Integers n?            -> Mathematical induction.
   - All sizes < n?         -> Strong induction may help.
   - Recursively built?     -> Structural induction.

2. What are the valid domain and smallest cases?
   - n0, n0+1, ...?
   - Nil, Leaf, Num, ...?

3. What hypotheses does the transition step need?
   - P(k)?
   - All P(m) with m < k?
   - P for every subtree/sublist/subexpression?

4. At which line does the combining step use the hypothesis?
   - Did I prove the property for EVERY constructor/branch?

5. Does the conclusion cover the entire domain?
   - Empty case, single element, multiple branches, duplicates?

6. If this is an algorithm:
   - Correct result upon termination?
   - Guaranteed to terminate?
   - Any arithmetic, stack, memory, concurrency, or I/O limits?
~~~

Mathematical induction lets us move from a starting value to infinitely many indices; strong induction lets us use all smaller cases; structural induction lets us move from **basic constructors** to every finite nested data structure. All three are tools to **turn a local step-by-step argument into a universal guarantee**, provided the hypotheses, base cases, and transition steps are stated accurately.
