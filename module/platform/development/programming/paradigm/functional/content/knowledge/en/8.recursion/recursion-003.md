# Recursion on Numbers, Lists, Trees, and Sum Types

Recursion is a technique for defining a computation in terms of computations **of the same nature on smaller data**. In functional programming, it is not merely a way to replace a `for` loop; more importantly, **the shape of a function often follows the shape of its data type**. Natural numbers have zero and a successor step; lists have empty or a first element and the rest; trees have an empty tree or a node and subtrees; sum types have branches carrying different data.

Look at four tasks:

```text
sumTo(4)       = 4 + sumTo(3)
length(A :: B) = 1 + length(B)
size(Node)     = 1 + size(left) + size(right)
eval(Add(a,b)) = eval(a) + eval(b)
```

They share a single template:

1. **Classify the input structure**.
2. Handle one or more **base cases**.
3. For structured cases, call the function again on **smaller parts with proof that they progress toward a base case**.
4. **Combine** the results of those calls to produce the answer.

A complete definition must also answer **why it terminates**, **whether the result is right**, **how much stack memory it uses**, and **when a loop or another algorithm is more suitable**.

This lesson belongs to the **Recursion** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is to master FP thinking at the language-model level: pure functions, immutable data, higher-order functions, composition, handling side effects, and trade-offs when applying them in Java. Recursion over immutable data structures connects naturally with **sum types**, **product types**, **folds**, property-based testing principles, and inductive reasoning.

**Language:** the main programs use **Java 8+** and require no external libraries. Java does not guarantee **tail-call optimization**, so even a mathematically valid computation can throw `StackOverflowError` on deep inputs. The lesson includes a complete Java 8 program illustrating recursion, alongside iterative options and performance considerations for real systems.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Identify base cases and recursive cases in a function.
2. Distinguish **numeric recursion** from **structural recursion** on lists, trees, and ADTs.
3. Explain why recursive calls must move toward **smaller objects according to a clear measure**.
4. Write sum, factorial, and greatest common divisor functions on valid numeric domains.
5. Read and write inductive lists `Nil | Cons(head, tail)` and operations `length`, `sum`, `map`, `filter`.
6. Distinguish **single-branch** recursion on lists from **multi-branch** recursion on trees.
7. Write `size`, `height`, `map`, `contains`, and traversal orders on trees.
8. Recognize syntax expressions `Lit | Add | Mul | Neg` as a **recursive sum type**.
9. Implement `evaluate`/`render` handling **each variant** of an expression.
10. Derive `foldRight`, `foldTree`, and *catamorphism* from data-decomposition rules.
11. Use induction to explain the correctness of recursive functions.
12. Distinguish runtime, stack memory, and result memory.
13. Spot bugs caused by missing base cases, non-decreasing recursion, stack overflow, repeated Fibonacci work, and cyclic data.
14. Choose a loop, explicit stack, memoization, or trampoline when operational safety demands it.
15. Test empty cases, singletons, skewed trees, boundary values, and arithmetic errors.
16. Combine pure functions with a shell responsible for I/O, retries, and resource management.

## 1. "Calling Yourself" Is Not Yet a Good Recursive Definition

A useless function:

```java
static int broken(int n) {
    return broken(n);
}
```

It has a recursive call yet lacks a **termination condition** and does not make the data smaller. In Java, the outcome is exhausting the call stack rather than producing a value.

A correct function on the domain of non-negative integers:

```java
static long sumTo(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be >= 0");
    }
    if (n == 0) {
        return 0L;
    }
    return Math.addExact(n, sumTo(n - 1));
}
```

Evaluation steps:

```text
sumTo(3)
= 3 + sumTo(2)
= 3 + (2 + sumTo(1))
= 3 + (2 + (1 + sumTo(0)))
= 3 + (2 + (1 + 0))
= 6
```

**Three conditions to examine separately:**

- **Valid domain:** `n >= 0`.
- **Base:** `n == 0`.
- **Progress:** each call receives `n - 1`, smaller than `n` and never dropping below `0` before stopping.

`Math.addExact` turns overflow into an exception rather than letting `long` silently wrap; that is a **specific arithmetic policy of the example**, not a default property of all recursive functions.

## 2. Data Shape Guides How Functions Are Written

A very useful inductive table:

| Data | Base-case carrier | Structured case | Next call |
| --- | --- | --- | --- |
| Natural number | `Zero` / `0` | `Successor(n)` / `n > 0` | `n - 1` |
| Linked list | `Nil` | `Cons(head, tail)` | `tail` |
| Binary tree | `Empty` | `Node(value, left, right)` | `left`, `right` |
| Arithmetic expression | `Lit(value)` | `Add(a,b)`, `Mul(a,b)`, `Neg(x)` | Subexpressions |
| Nested categories | No children | `Group(children)` | Each element of `children` |

**Common thread:** the data constructors lay out **all possible shapes**. A general function must know how to handle every shape or intentionally reject a case.

For instance, `Expr` has four variants so `evaluate` needs four branches, where the `Lit` branch **makes no recursive call**; `Add` and `Mul` recurse on **two** subexpressions; and `Neg` recurses **once**.

## 3. Recursion on Natural Numbers and Decreasing Measures

Think of natural numbers inductively:

```text
Nat = Zero | Succ(Nat)
```

The number three:

```text
Succ(Succ(Succ(Zero)))
```

An illustrative computation:

```text
sumNat(Zero)    = 0
sumNat(Succ(n)) = value(Succ(n)) + sumNat(n)
```

In Java we usually use a non-negative `int` and represent the `Succ(n)` step by adding or subtracting `1`, rather than allocating an object for every number.

The **termination measure** can be the natural number \(n\). When every call proceeds to \(n-1\), the measure strictly decreases with lower bound `0`.

Expressed formally:

\[
m(n)=n,\qquad m(n-1)<m(n)\quad \text{for }n>0
\]

When the input is a negative integer, `n-1` moves farther from base `0`, so we **must restrict the domain** or design a branch suited to negative numbers. Never assume every `int` has a decreasing chain to `0` just because `n-1` is written.

### A Subtle Wrong Example

```java
static int badCountdown(int n) {
    if (n == 0) return 0;
    return badCountdown(n + 1); // For positive n: moves away from base.
}
```

If `n` increments until overflow, integer behavior may change, yet that is not a proof of proper termination. A valid termination proof must not rely on overflow to "rescue" an algorithm.

## 4. Factorial: Base Case, Recursive Branch, and Overflow

Mathematical definition for \(n \ge 0\):

\[
0!=1,\qquad n!=n\cdot(n-1)!\quad(n>0)
\]

Java:

```java
static long factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("negative n");
    }
    if (n <= 1) {
        return 1L;
    }
    return Math.multiplyExact(
        (long) n,
        factorial(n - 1)
    );
}
```

With `factorial(4)`:

```text
4 * factorial(3)
4 * (3 * factorial(2))
4 * (3 * (2 * factorial(1)))
4 * (3 * (2 * 1))
= 24
```

**Arithmetic limit:** `20!` fits in `long`, while `21!` exceeds `Long.MAX_VALUE`. With the implementation above, `factorial(21)` throws `ArithmeticException`; not because "recursion is wrong," but because the result type's numeric range is insufficient.

If larger numbers are needed, `BigInteger` can be used with resource bounds and a suitable algorithm. `BigInteger` solves **fixed-width integer overflow**, without eliminating stack overflow when recursion depth is large.

## 5. Greatest Common Divisor: Shrinking by Data, Not Necessarily by One

Euclid's algorithm:

\[
gcd(a,b)=
\begin{cases}
a & \text{when } b=0\\
gcd(b,a\bmod b) & \text{when } b>0
\end{cases}
\]

For \(a\ge0\), \(b\ge0\), not both `0`:

```java
static int gcd(int a, int b) {
    if (a < 0 || b < 0 || (a == 0 && b == 0)) {
        throw new IllegalArgumentException(
            "Expected nonnegative pair, not both zero"
        );
    }
    return b == 0 ? a : gcd(b, a % b);
}
```

Execution:

```text
gcd(48,18)
= gcd(18,12)
= gcd(12,6)
= gcd(6,0)
= 6
```

This is also recursion on numbers, yet the decreasing measure is the **second argument** `b`, because for \(b>0\):

\[
0\le a\bmod b < b
\]

`b` does not have to decrease by `1` each time. A **strictly decreasing non-negative integer variant** suffices for a termination proof.

### Why Use Non-Negative `int` in the Example?

`Math.abs(Integer.MIN_VALUE)` stays negative due to overflow. Restricting the domain to non-negative pairs avoids debates over taking absolute values at boundary cases. If a public API wants to accept negative numbers, it must **define a policy** and handle the `MIN_VALUE` boundary carefully.

## 6. Induction for Termination Differs from Induction for Correctness

Two different questions:

- **Termination:** does the algorithm reach a base case in finitely many steps?
- **Correctness:** does the returned value satisfy the mathematical or business specification?

For example, with `sumTo`:

**Termination:** `n` is non-negative, each call passes `n-1`, and the base case is `n=0`.

**Correctness:** prove by induction:

- For \(n=0\), `sumTo(0)=0`, matching the empty sum.
- Assume `sumTo(n-1)=1+...+(n-1)`.
- Then `sumTo(n)=n+sumTo(n-1)=1+...+n`, assuming addition is representable.

A function can **terminate yet be wrong**:

```java
static int wrongSum(int n) {
    if (n == 0) return 0;
    return wrongSum(n - 1); // Stops yet always returns 0.
}
```

And a function can have a **sound result formula** yet fail to run on overly deep inputs due to stack overflow. Separate mathematical logic from execution-environment limits.

## 7. Lists Are a Recursive Sum Type

An immutable linked list has the structure:

```text
List<A> = Nil | Cons(A, List<A>)
```

Two branches:

- `Nil`: empty list.
- `Cons(head,tail)`: a head element and a **smaller** tail list.

Example:

```text
[2, 4, 6]
= Cons(2, Cons(4, Cons(6, Nil)))
```

This is a **sum type of a payload-free branch and a product-type branch**:

\[
List(A)=1 + A\times List(A)
\]

The `1` stands for the single `Nil` value, while `A × List(A)` is the pair of `head` and `tail`.

**Measure:** list length. For `Cons(x,xs)`, `length(xs) < length(Cons(x,xs))`, provided data is finitely constructed without cycles.

### Note on Java `List`

`java.util.List` is not directly an ADT `Nil | Cons` at the API level; `get(0)` and `subList` operate on an interface with many implementations. The standalone program below builds an immutable `Seq<A>` of shape `Nil | Cons` to illustrate the structure and inductive operations transparently.

## 8. Counting Elements: Empty Branch and `Cons` Branch

Definition:

\[
length(Nil)=0
\]

\[
length(Cons(x,xs))=1+length(xs)
\]

Pseudocode:

```text
length(list):
  case Nil:
    return 0
  case Cons(head, tail):
    return 1 + length(tail)
```

`head` is not needed to count. This shows **structural recursion**: calling the function on `tail`, independent of whether the head value is large or small.

For a 3-element list, there are three calls from `Cons` followed by one base call at `Nil`. Step count scales with node count, using **call stack** proportional to length in Java.

### Is It "Tail Recursion" or Not?

```text
return 1 + length(tail)
```

**is not tail recursion**: after `length(tail)` returns, `1` still has to be added.

The accumulator form:

```text
lengthAcc(list, count):
  case Nil:
    return count
  case Cons(_,tail):
    return lengthAcc(tail, count + 1)
```

is syntactically tail-recursive, yet **Java does not promise to turn tail calls into loops**; on deep lists it can still overflow the stack.

## 9. Summing and Combining Operations

For a list of numbers:

```text
sum(Nil)           = 0
sum(Cons(x, rest)) = x + sum(rest)
```

If values are `int` and the result is `long`, decide on overflow handling:

```text
sum = Math.addExact((long)x, sum(rest))
```

The sum of a finite list in `long` can still overflow if many large numbers are present. The full example uses `Math.addExact` to **surface arithmetic errors explicitly**.

Replacing addition with multiplication gives product:

```text
product(Nil) = 1
product(Cons(x,rest)) = x * product(rest)
```

Notice the **same recursive shape**; only two things change:

- Base value (`0` vs `1`).
- Combining operation (`+` vs `×`).

That is the premise of **`foldRight`**: abstracting "deconstruct the list and aggregate the result."

## 10. `map`: Replacing Elements While Preserving Structure

On lists:

```text
map(f, Nil)            = Nil
map(f, Cons(x, rest))  = Cons(f(x), map(f, rest))
```

Example:

```text
map(x -> x * 2, [1, 2, 3])
= [2, 4, 6]
```

**Important point:** `map` neither changes the number of elements nor their order in this model; it builds a **new list** with transformed elements.

Functor reasoning for **pure functions that are total on the valid domain**:

\[
map(id,xs)\simeq xs
\]

\[
map(g,map(f,xs))\simeq map(g\circ f,xs)
\]

In real Java, a callback might return `null`, mutate state, throw exceptions, or perform I/O. When callbacks have effects, fusing two passes into one can change the **ordering and timing of effects**. The laws above govern the **value model**, not a blank check to refactor arbitrary side-effecting lambdas.

## 11. `filter`: The Result List May Be Shorter

Definition:

```text
filter(p, Nil) = Nil

filter(p, Cons(x,rest)):
  rest' = filter(p, rest)
  if p(x):
    Cons(x, rest')
  else:
    rest'
```

It preserves the relative order of kept elements, yet **does not preserve length**.

In Java, if predicate `p` has side effects, the formulation above evaluates `filter(rest)` **before** `p(x)`, checking the predicate from back to front. A left-to-right loop has a different effect order.

There are two ways to handle this:

1. Maintain the assumption of a **pure predicate** (fitting foundational FP); then call order does not alter the resulting value.
2. If callback order matters, design the implementation to **evaluate `p(x)` before recursing on `rest`** and test full behavior, not just the returned list.

The hands-on example below chooses to **evaluate `p(x)` first**, which is both easier to read and consistent with left-to-right traversal when callbacks are pure.

## 12. From List Recursion to `foldRight`

`length`, `sum`, `product`, and `map` all share the form:

```text
f(Nil)         = z
f(Cons(x,xs))  = combine(x, f(xs))
```

Generalizing:

\[
foldRight(z,combine,Nil)=z
\]

\[
foldRight(z,combine,Cons(x,xs))
=combine(x,foldRight(z,combine,xs))
\]

Given `foldRight`, operations are expressed by **choosing `z` and `combine`**:

| Operation | `z` | `combine(head, foldedTail)` |
| --- | --- | --- |
| `length` | `0` | `1 + foldedTail` |
| `sum` | `0` | `head + foldedTail` |
| `product` | `1` | `head * foldedTail` |
| `copy` | `Nil` | `Cons(head, foldedTail)` |
| `map(f)` | `Nil` | `Cons(f(head), foldedTail)` |

Standard recursive `foldRight` in Java **is not automatically lazy**: the argument `foldRight(tail)` is evaluated before invoking `combine`. If you want early short-circuiting, you may need a specialized function, a lazy `Supplier` variant, or an iterative strategy; do not assume `foldRight` stops traversing just because `combine` ignores the tail result.

## 13. Binary Trees Are a Multi-Branch Recursive Data Type

A finite binary tree:

```text
Tree<A> =
    Empty
  | Node(value: A, left: Tree<A>, right: Tree<A>)
```

This is a **sum type** of `Empty` and `Node`, where `Node` is a **product** of a value and two subtrees.

Example:

```text
        8
       / \
      3  10
     / \   \
    1   6   14
```

In this lesson, for simpler diagrams, empty child branches are **implicitly `Empty`**. The actual data corresponds to:

```text
Node(
  8,
  Node(3, Node(1,Empty,Empty), Node(6,Empty,Empty)),
  Node(10, Empty, Node(14,Empty,Empty))
)
```

### Tree Size

```text
size(Empty)                  = 0
size(Node(value,left,right)) = 1 + size(left) + size(right)
```

Compared to a list, a `Node` contains **two recursive positions** instead of a single `tail`.

### Termination Measure

Use the tree's node count `m(tree)`. For a finite acyclic tree, every subtree strictly has fewer nodes than its parent (in a tree in the usual sense), so calls on `left` and `right` progress toward `Empty`.

**You cannot deduce from the signature `Node(value,left,right)` that the heap graph is acyclic** if mutable pointers or reflection are allowed to build cycles. Maintain the data invariant of a **finite, acyclic tree**.

## 14. Counting Nodes, Counting Leaves, and Height: Same Decomposition, Different Algebras

A tree has three basic measurements:

```text
size(Empty) = 0
size(Node(_,l,r)) = 1 + size(l) + size(r)
```

```text
height(Empty) = 0
height(Node(_,l,r)) = 1 + max(height(l), height(r))
```

```text
leafCount(Empty) = 0
leafCount(Node(_,Empty,Empty)) = 1
leafCount(Node(_,l,r)) = leafCount(l) + leafCount(r)
```

In this lesson, **height is measured by the number of nodes on the longest path**, so an empty tree has height `0`, and a single-node tree has height `1`.

For the example tree:

```text
size      = 6
height    = 3
leafCount = 3   (1, 6, 14)
```

`size` and `height` both recurse on the two subtrees, yet combine differently: **addition** for size, **max** for height.

### Do Not Confuse Height with Level Count or Edge Depth

Some sources define height by **edge count** rather than node count; under that convention a single-node tree has height `0`, while an empty tree may be assigned `-1`. Either policy works, provided you **state the convention explicitly** before checking tests.

## 15. Tree Traversal: Call Order Affects the Output

Given tree:

```text
     2
    / \
   1   3
```

Three common DFS orders:

| Traversal | Processing order | Result |
| --- | --- | --- |
| Preorder | Root → Left → Right | `[2,1,3]` |
| Inorder | Left → Root → Right | `[1,2,3]` |
| Postorder | Left → Right → Root | `[1,3,2]` |

Inorder pseudocode:

```text
inorder(Empty) = []

inorder(Node(v,l,r)):
  return inorder(l) ++ [v] ++ inorder(r)
```

If using an immutable `List` and concatenating `++` by copying lists repeatedly, cost can climb sharply. A Java implementation typically uses a **local accumulator**:

```text
visit(left, output)
output.add(value)
visit(right, output)
```

This has **strictly scoped local mutation**, unexposed before returning a snapshot; with immutable inputs and no I/O, the whole operation can still be treated as observationally pure at the API.

### When Order Matters

In FP, `mapTree` can be designed with a pure callback so call order does not change the result. Yet if the callback logs or writes to a DB, pre/in/post order are **distinct observable behaviors**. Do not alter traversal order simply because formulas look equivalent.

## 16. `contains`: Recursion That Can Short-Circuit

Searching for a value in a tree:

```text
contains(Empty,target) = false

contains(Node(value,left,right),target) =
   value == target
   OR contains(left,target)
   OR contains(right,target)
```

Using Java's `||` operator gives **short-circuit evaluation**: if found at the root, subtrees are not called; if found in `left`, `right` is skipped.

Complexity:

- Best case: \(O(1)\) when found at the root.
- Worst case: \(O(n)\) when all nodes must be visited.
- Stack space: \(O(h)\) in tree height `h`.

Here `contains` is a **general tree search**, assuming no binary search tree ordering. If `Tree` is a binary search tree with an explicit ordering invariant, we can choose one branch to visit fewer nodes; however, that is a **different algorithm requiring its own invariant**.

## 17. `mapTree`: Replacing All Values While Preserving Shape

Definition:

```text
mapTree(f, Empty) = Empty

mapTree(f, Node(v,l,r)) =
  Node(f(v), mapTree(f,l), mapTree(f,r))
```

For a numeric tree:

```text
       2                 20
      / \      ×10      /  \
     1   3    ---->   10  30
```

The result has the **same shape** and node count; only node values change.

For pure functions `f`, `g` on the valid domain, two model properties hold:

\[
mapTree(id,t) \simeq t
\]

\[
mapTree(g,mapTree(f,t))
\simeq mapTree(g\circ f,t)
\]

This is the Functor idea for tree-shaped data types. Yet **trees vary widely in real languages**, and not every API named `map` uses the same traversal strategy. The laws compare **shape and values**, not promising that node object identities stay identical.

## 18. `foldTree`: Generalizing Tree Recursion

Analogous to `foldRight` for lists:

```text
foldTree(z, combine, Empty) = z

foldTree(z, combine, Node(v,l,r)) =
    combine(v,
            foldTree(z, combine, l),
            foldTree(z, combine, r))
```

With `combine : (A,B,B) -> B` and `z : B`:

```text
size:
  z = 0
  combine = (value, leftSize, rightSize) ->
      1 + leftSize + rightSize

height:
  z = 0
  combine = (value, leftHeight, rightHeight) ->
      1 + max(leftHeight, rightHeight)

sumTree:
  z = 0
  combine = (value, leftSum, rightSum) ->
      value + leftSum + rightSum
```

**Not every tree computation fits an eager fold conveniently.** A `contains` check wanting to stop at the root or left branch may need lazy evaluation to avoid traversing the rest. An eager `foldTree` evaluating recursive results before `combine` will **traverse the entire tree**, even if `combine` could return `true` early.

### `foldTree` Does Not Solve Huge Trees on Its Own

Call depth depends on tree height. A balanced tree has \(h=O(\log n)\) when balanced by size appropriately; a chain-like skewed tree has \(h=O(n)\). In Java, stack overflow depends on depth, not merely total node count.

## 19. From Lists/Trees to Recursive Sum Types

A simple arithmetic expression:

```text
Expr =
    Lit(value: Long)
  | Add(left: Expr, right: Expr)
  | Mul(left: Expr, right: Expr)
  | Neg(child: Expr)
```

This is a **recursive sum type**. `Lit` has no children; `Add` and `Mul` have two children; `Neg` has one child.

Example expression:

\[
(2+3)\times(-4)
\]

Abstract syntax tree (AST) form:

```text
             Mul
            /   \
          Add    Neg
         /  \      \
       Lit2 Lit3    Lit4
```

Evaluation:

```text
eval(Lit(2)) = 2
eval(Add(a,b)) = eval(a) + eval(b)
eval(Mul(a,b)) = eval(a) * eval(b)
eval(Neg(x)) = -eval(x)
```

Here all operations can use `Math.addExact`, `Math.multiplyExact`, and `Math.negateExact` to **signal overflow instead of silently wrapping `long`**.

### Sum Types Guide Processing Functions

Because `Expr` has four constructors, `eval` must have a branch for each constructor. Adding `Div(left,right)` is not just adding another class: you must decide on division by `0`, rounding, and update everywhere the AST is handled, including `eval`, `render`, formatters, and tests.

In Java 8, a **Visitor** or a `match` method for each branch surfaces all cases more clearly than scattered `if (obj instanceof ...)` chains.

## 20. Recursive Structure Lies in Variants, Not in the Type Name

A simple `Result<T,E>`:

```text
Result<T,E> = Ok(T) | Err(E)
```

is a **sum type**, yet not necessarily recursive. A sum type only becomes **recursive** when one or more variants contain that same type (directly or indirectly).

Example:

```text
FileNode =
    File(name, size)
  | Directory(name, List<FileNode>)
```

`Directory` holds a list of `FileNode`, so this is a recursive structure.

A structure that **has branches without containing itself**, such as:

```text
Contact = Email(address) | Phone(number)
```

does not require recursion to handle a single value; matching each branch suffices.

### When Encountering Multi-Level Sum Types

Organizational example:

```text
Widget =
   Text(text)
 | Container(List<Widget>)
 | Link(url, Widget)
```

Thinking process:

```text
render(Text)      -> process text payload
render(Container) -> render each Widget in the list
render(Link)      -> render child Widget along with URL
```

**The set of variants tells you what cases can occur; where `Widget` appears inside each variant tells you where to recurse.**

## 21. Recursion on ADTs: Using `match` as Structural Case Analysis

In Java 8 we can build:

```java
abstract static class Expr {
    interface Cases<R> {
        R lit(long value);
        R add(Expr left, Expr right);
        R mul(Expr left, Expr right);
        R neg(Expr child);
    }

    abstract <R> R match(Cases<R> handlers);
}
```

This is an illustrative type snippet inside an enclosing class; the concrete variants and factories are not shown yet. The complete program will implement private variants and `match`.

A visitor evaluating expressions:

```java
static long evaluate(Expr expr) {
    return expr.match(new Expr.Cases<Long>() {
        public Long lit(long v) {
            return v;
        }

        public Long add(Expr l, Expr r) {
            return Math.addExact(evaluate(l), evaluate(r));
        }

        public Long mul(Expr l, Expr r) {
            return Math.multiplyExact(evaluate(l), evaluate(r));
        }

        public Long neg(Expr child) {
            return Math.negateExact(evaluate(child));
        }
    });
}
```

Each callback handles **one constructor**, recursing only on **components of type `Expr`**. This is *structural recursion*.

### Visitor and Branch Exhaustiveness

If `Cases<R>` gains a `div` branch, existing anonymous visitors will fail to implement all methods and compilation will catch them. Extending the syntax thus exposes every function that needs updating.

Do not confuse **exhaustive handling** with **proving correctness**: having all four handlers does not guarantee addition/multiplication logic is right or that overflow is handled.

## 22. Recursion Through Product and Sum Types: A Unified Pattern

The `Node` branch of a tree is a product:

```text
Node(value, left, right)
```

while `Tree` overall is a sum:

```text
Tree = Empty | Node(...)
```

Similarly for ASTs:

```text
Expr =
    Lit(Long)
  | Add(Expr,Expr)
  | Mul(Expr,Expr)
  | Neg(Expr)
```

An analysis framework:

1. **Sum:** select a `case` branch.
2. **Product:** inspect the fields of that branch.
3. **Recursive positions:** recurse on fields of the same data type (or containers holding it).
4. **Algebra:** combine child results with local data.

```mermaid
flowchart TD
  A["Value of recursive sum type"] --> B{"Which constructor?"}
  B -->|No children| C["Return base result"]
  B -->|One child| D["Recurse on one subvalue"]
  B -->|Multiple children| E["Recurse on subvalues"]
  D --> F["Combine results per constructor"]
  E --> F
  C --> G["Result"]
  F --> G
```

This shifts writing an ad-hoc "self-calling" function to **writing functions guided by type structure**.

## 23. A Well-Typed Recursive Function Can Still Lack Termination

Consider a mutable structure:

```java
final class MutableNode {
    MutableNode next;
}
```

It is possible to build:

```java
MutableNode a = new MutableNode();
a.next = a;
```

Then `count(a)` calls `count(a.next)` and never reaches `null` even though the code has a base branch. The actual data is a **cyclic graph**, not a finite linked list.

### Valid Measures for Recursive Data

| Data | Candidate measure | Condition |
| --- | --- | --- |
| Number | `n` | Non-negative and decreasing |
| List | Remaining nodes | Finite, acyclic |
| Tree | Node count or height | Finite, acyclic |
| AST | Constructor/node count | Every child is a strictly smaller subexpression |
| Filesystem directory | Unvisited entries | May encounter symlinks/cycles; needs visited set |
| Graph | Unprocessed vertices | Must manage visited/cycles |

If the data no longer belongs to a **finite inductive structure**, list/tree formulas cannot prove termination. You need a graph traversal algorithm with **visited identity/key**, depth bounds, or cycle detection.

## 24. Structural Induction: Proving Functions on Lists and Trees

For `length`:

**Base:** `Nil` has length `0`, and the implementation returns `0`.

**Inductive step:** assume `length(xs)` is right. For `Cons(head,xs)`, length is defined as `1+length(xs)`, and the code returns that exact formula. Because every finite list is built from `Nil` and `Cons`, `length` is right on all valid lists within the chosen arithmetic limits.

For `size(tree)`:

- `Empty` has 0 nodes.
- Assume `size(left)` and `size(right)` are right for the two subtrees.
- `Node(value,left,right)` has 1 root node plus all nodes of the two subtrees, so `1 + size(left) + size(right)` is right.

This is **structural induction**: the induction hypothesis applies to each **smaller recursive component**, not only `n-1`.

### Proving Compatibility with Data Laws

A property we may need to prove:

\[
size(mapTree(f,t))=size(t)
\]

- For `Empty`, `mapTree` stays `Empty`.
- For `Node`, `mapTree` constructs a node and two mapped subtrees; by the induction hypothesis the sizes of both subtrees are unchanged, so the total tree size is unchanged.

This illustrates how to verify laws of `map` without executing all possible values.

## 25. Complete Java 8 Program: `RecursionDataDemo.java`

The following program brings together **four recursive domains** in one file:

- **Numbers:** `sumTo`, `factorial`, `gcd`.
- **Inductive list:** `Seq<T> = Nil | Cons(head,tail)`, `length`, `sum`, `map`, `filter`, `foldRight`, `foldLeftIter`.
- **Tree:** `Tree<T> = Empty | Node(value,left,right)`, `size`, `height`, `sum`, `contains`, `mapTree`, `inorder`, `foldTree`.
- **Recursive sum type:** `Expr = Lit | Add | Mul | Neg`, Visitor to evaluate and render structure.

The program uses value objects with only `final` fields and forbids `null` where required. `toList`/`inorder` use a **local** accumulator and return an unmodifiable list: callers never observe mutated intermediate state.

Save verbatim as `RecursionDataDemo.java`, compile, and run on **JDK 8+**:

```text
javac RecursionDataDemo.java
java RecursionDataDemo
```

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Supplier;

public final class RecursionDataDemo {

    private RecursionDataDemo() { }

    // -------------------------------------------------
    // 1. Number recursion
    // -------------------------------------------------

    static long sumTo(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("negative n");
        }
        if (n == 0) {
            return 0L;
        }
        return Math.addExact((long) n, sumTo(n - 1));
    }

    static long factorial(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("negative n");
        }
        if (n <= 1) {
            return 1L;
        }
        return Math.multiplyExact(
            (long) n,
            factorial(n - 1)
        );
    }

    static int gcd(int a, int b) {
        if (a < 0 || b < 0 || (a == 0 && b == 0)) {
            throw new IllegalArgumentException(
                "Nonnegative arguments, not both zero"
            );
        }
        return b == 0 ? a : gcd(b, a % b);
    }

    // -------------------------------------------------
    // 2. Immutable recursive list: Nil | Cons
    // -------------------------------------------------

    static abstract class Seq<A> {
        private Seq() { }

        abstract <R> R match(
            Supplier<R> onNil,
            BiFunction<A, Seq<A>, R> onCons
        );

        static <A> Seq<A> nil() {
            return new Nil<>();
        }

        static <A> Seq<A> cons(
            A head,
            Seq<A> tail
        ) {
            return new Cons<>(
                Objects.requireNonNull(head, "head"),
                Objects.requireNonNull(tail, "tail")
            );
        }

        private static final class Nil<A> extends Seq<A> {
            @Override
            <R> R match(
                Supplier<R> onNil,
                BiFunction<A, Seq<A>, R> onCons
            ) {
                return onNil.get();
            }
        }

        private static final class Cons<A> extends Seq<A> {
            final A head;
            final Seq<A> tail;

            private Cons(A head, Seq<A> tail) {
                this.head = head;
                this.tail = tail;
            }

            @Override
            <R> R match(
                Supplier<R> onNil,
                BiFunction<A, Seq<A>, R> onCons
            ) {
                return onCons.apply(head, tail);
            }
        }
    }

    static <A, R> R foldRight(
        Seq<A> source,
        R zero,
        BiFunction<A, R, R> combine
    ) {
        Objects.requireNonNull(source);
        Objects.requireNonNull(combine);

        return source.match(
            () -> zero,
            (head, tail) -> combine.apply(
                head,
                foldRight(tail, zero, combine)
            )
        );
    }

    static int length(Seq<?> source) {
        return source.match(
            () -> 0,
            (head, tail) ->
                Math.addExact(1, length(tail))
        );
    }

    static long sum(Seq<Integer> source) {
        return foldRight(
            source,
            0L,
            (head, tailSum) ->
                Math.addExact((long) head, tailSum)
        );
    }

    static <A, B> Seq<B> mapSeq(
        Seq<A> source,
        Function<A, B> mapper
    ) {
        Objects.requireNonNull(mapper);

        return source.match(
            () -> Seq.<B>nil(),
            (head, tail) -> Seq.cons(
                mapper.apply(head),
                mapSeq(tail, mapper)
            )
        );
    }

    static <A> Seq<A> filterSeq(
        Seq<A> source,
        Predicate<A> predicate
    ) {
        Objects.requireNonNull(predicate);

        return source.match(
            () -> Seq.<A>nil(),
            (head, tail) -> {
                // Predicate on head runs before recursive call.
                boolean keep = predicate.test(head);
                Seq<A> filteredTail =
                    filterSeq(tail, predicate);
                return keep
                    ? Seq.cons(head, filteredTail)
                    : filteredTail;
            }
        );
    }

    // An iterative fold: does not grow Java call stack depth.
    static <A, R> R foldLeftIter(
        Seq<A> source,
        R zero,
        BiFunction<R, A, R> combine
    ) {
        Objects.requireNonNull(source);
        Objects.requireNonNull(combine);

        R accumulator = zero;
        Seq<A> cursor = source;

        while (cursor instanceof Seq.Cons<?>) {
            Seq.Cons<A> current = (Seq.Cons<A>) cursor;
            accumulator = combine.apply(
                accumulator,
                current.head
            );
            cursor = current.tail;
        }

        return accumulator;
    }

    // Uses a loop solely to build and present the result.
    static <A> List<A> toList(Seq<A> source) {
        List<A> result = new ArrayList<>();
        Seq<A> cursor = source;

        while (cursor instanceof Seq.Cons<?>) {
            Seq.Cons<A> current = (Seq.Cons<A>) cursor;
            result.add(current.head);
            cursor = current.tail;
        }

        return Collections.unmodifiableList(result);
    }

    static Seq<Integer> seqOf(int... values) {
        Seq<Integer> result = Seq.nil();

        for (int i = values.length - 1; i >= 0; i--) {
            result = Seq.cons(values[i], result);
        }

        return result;
    }

    // -------------------------------------------------
    // 3. Immutable binary tree
    // -------------------------------------------------

    @FunctionalInterface
    interface TriFunction<A, B, C, R> {
        R apply(A first, B second, C third);
    }

    static abstract class Tree<A> {
        private Tree() { }

        abstract <R> R match(
            Supplier<R> onEmpty,
            TriFunction<A, Tree<A>, Tree<A>, R> onNode
        );

        static <A> Tree<A> empty() {
            return new Empty<>();
        }

        static <A> Tree<A> node(
            A value,
            Tree<A> left,
            Tree<A> right
        ) {
            return new Node<>(
                Objects.requireNonNull(value, "value"),
                Objects.requireNonNull(left, "left"),
                Objects.requireNonNull(right, "right")
            );
        }

        private static final class Empty<A> extends Tree<A> {
            @Override
            <R> R match(
                Supplier<R> onEmpty,
                TriFunction<A, Tree<A>, Tree<A>, R> onNode
            ) {
                return onEmpty.get();
            }
        }

        private static final class Node<A> extends Tree<A> {
            final A value;
            final Tree<A> left;
            final Tree<A> right;

            private Node(
                A value,
                Tree<A> left,
                Tree<A> right
            ) {
                this.value = value;
                this.left = left;
                this.right = right;
            }

            @Override
            <R> R match(
                Supplier<R> onEmpty,
                TriFunction<A, Tree<A>, Tree<A>, R> onNode
            ) {
                return onNode.apply(value, left, right);
            }
        }
    }

    static <A, R> R foldTree(
        Tree<A> tree,
        R emptyResult,
        TriFunction<A, R, R, R> combine
    ) {
        Objects.requireNonNull(tree);
        Objects.requireNonNull(combine);

        return tree.match(
            () -> emptyResult,
            (value, left, right) -> combine.apply(
                value,
                foldTree(left, emptyResult, combine),
                foldTree(right, emptyResult, combine)
            )
        );
    }

    static int size(Tree<?> tree) {
        return foldTree(
            tree,
            0,
            (value, leftSize, rightSize) ->
                Math.addExact(
                    1,
                    Math.addExact(leftSize, rightSize)
                )
        );
    }

    static int height(Tree<?> tree) {
        return foldTree(
            tree,
            0,
            (value, leftHeight, rightHeight) ->
                Math.addExact(
                    1,
                    Math.max(leftHeight, rightHeight)
                )
        );
    }

    static long sumTree(Tree<Integer> tree) {
        return foldTree(
            tree,
            0L,
            (value, leftSum, rightSum) ->
                Math.addExact(
                    (long) value,
                    Math.addExact(leftSum, rightSum)
                )
        );
    }

    static boolean contains(
        Tree<Integer> tree,
        int sought
    ) {
        return tree.match(
            () -> false,
            (value, left, right) ->
                value == sought
                    || contains(left, sought)
                    || contains(right, sought)
        );
    }

    static <A, B> Tree<B> mapTree(
        Tree<A> source,
        Function<A, B> mapper
    ) {
        Objects.requireNonNull(mapper);

        return source.match(
            () -> Tree.<B>empty(),
            (value, left, right) ->
                Tree.node(
                    mapper.apply(value),
                    mapTree(left, mapper),
                    mapTree(right, mapper)
                )
        );
    }

    static <A> void appendInorder(
        Tree<A> tree,
        List<A> output
    ) {
        tree.<Void>match(
            () -> null,
            (value, left, right) -> {
                appendInorder(left, output);
                output.add(value);
                appendInorder(right, output);
                return null;
            }
        );
    }

    static <A> List<A> inorder(Tree<A> tree) {
        List<A> output = new ArrayList<>();
        appendInorder(tree, output);
        return Collections.unmodifiableList(output);
    }

    // -------------------------------------------------
    // 4. Recursive sum type: expression AST
    // -------------------------------------------------

    static abstract class Expr {
        private Expr() { }

        interface Cases<R> {
            R lit(long value);
            R add(Expr left, Expr right);
            R mul(Expr left, Expr right);
            R neg(Expr child);
        }

        abstract <R> R match(Cases<R> cases);

        static Expr lit(long value) {
            return new Lit(value);
        }

        static Expr add(Expr left, Expr right) {
            return new Add(left, right);
        }

        static Expr mul(Expr left, Expr right) {
            return new Mul(left, right);
        }

        static Expr neg(Expr child) {
            return new Neg(child);
        }

        private static final class Lit extends Expr {
            final long value;

            private Lit(long value) {
                this.value = value;
            }

            @Override
            <R> R match(Cases<R> cases) {
                return cases.lit(value);
            }
        }

        private static final class Add extends Expr {
            final Expr left;
            final Expr right;

            private Add(Expr left, Expr right) {
                this.left = Objects.requireNonNull(left);
                this.right = Objects.requireNonNull(right);
            }

            @Override
            <R> R match(Cases<R> cases) {
                return cases.add(left, right);
            }
        }

        private static final class Mul extends Expr {
            final Expr left;
            final Expr right;

            private Mul(Expr left, Expr right) {
                this.left = Objects.requireNonNull(left);
                this.right = Objects.requireNonNull(right);
            }

            @Override
            <R> R match(Cases<R> cases) {
                return cases.mul(left, right);
            }
        }

        private static final class Neg extends Expr {
            final Expr child;

            private Neg(Expr child) {
                this.child = Objects.requireNonNull(child);
            }

            @Override
            <R> R match(Cases<R> cases) {
                return cases.neg(child);
            }
        }
    }

    static long evaluate(Expr expr) {
        Objects.requireNonNull(expr);

        return expr.match(new Expr.Cases<Long>() {
            @Override
            public Long lit(long value) {
                return value;
            }

            @Override
            public Long add(Expr left, Expr right) {
                return Math.addExact(
                    evaluate(left),
                    evaluate(right)
                );
            }

            @Override
            public Long mul(Expr left, Expr right) {
                return Math.multiplyExact(
                    evaluate(left),
                    evaluate(right)
                );
            }

            @Override
            public Long neg(Expr child) {
                return Math.negateExact(
                    evaluate(child)
                );
            }
        });
    }

    static String render(Expr expr) {
        Objects.requireNonNull(expr);

        return expr.match(new Expr.Cases<String>() {
            @Override
            public String lit(long value) {
                return Long.toString(value);
            }

            @Override
            public String add(Expr left, Expr right) {
                return "(" + render(left)
                    + " + " + render(right) + ")";
            }

            @Override
            public String mul(Expr left, Expr right) {
                return "(" + render(left)
                    + " * " + render(right) + ")";
            }

            @Override
            public String neg(Expr child) {
                return "(-" + render(child) + ")";
            }
        });
    }

    // -------------------------------------------------
    // 5. Runnable checks
    // -------------------------------------------------

    static int checks = 0;

    static void require(
        boolean condition,
        String label
    ) {
        if (!condition) {
            throw new AssertionError(label);
        }
        checks++;
    }

    static void requireLong(
        long expected,
        long actual,
        String label
    ) {
        require(expected == actual,
            label + ": expected=" + expected
                + ", actual=" + actual);
    }

    public static void main(String[] args) {
        requireLong(0L, sumTo(0), "sumTo zero");
        requireLong(10L, sumTo(4), "sumTo four");
        requireLong(1L, factorial(0), "factorial zero");
        requireLong(120L, factorial(5), "factorial five");
        requireLong(6L, gcd(48, 18), "gcd");
        requireLong(5L, gcd(0, 5), "gcd zero");

        Seq<Integer> list = seqOf(2, 4, 6);
        require(length(list) == 3, "list length");
        requireLong(12L, sum(list), "list sum");

        require(
            toList(mapSeq(list, n -> n * 3))
                .equals(Arrays.asList(6, 12, 18)),
            "mapSeq"
        );

        require(
            toList(filterSeq(list, n -> n >= 4))
                .equals(Arrays.asList(4, 6)),
            "filterSeq"
        );

        require(
            toList(list).equals(Arrays.asList(2, 4, 6)),
            "original list unchanged"
        );

        requireLong(
            12L,
            foldLeftIter(list, 0L,
                (acc, n) -> Math.addExact(acc, (long) n)),
            "iterative foldLeft"
        );

        require(length(Seq.<Integer>nil()) == 0,
            "empty list length");

        Tree<Integer> empty = Tree.empty();
        Tree<Integer> tree = Tree.node(
            8,
            Tree.node(
                3,
                Tree.node(
                    1,
                    Tree.<Integer>empty(),
                    Tree.<Integer>empty()
                ),
                Tree.node(
                    6,
                    Tree.<Integer>empty(),
                    Tree.<Integer>empty()
                )
            ),
            Tree.node(
                10,
                Tree.<Integer>empty(),
                Tree.node(
                    14,
                    Tree.<Integer>empty(),
                    Tree.<Integer>empty()
                )
            )
        );

        require(size(empty) == 0, "empty tree size");
        require(height(empty) == 0, "empty tree height");
        require(size(tree) == 6, "tree size");
        require(height(tree) == 3, "tree height");
        requireLong(42L, sumTree(tree), "tree sum");
        require(contains(tree, 14), "contains 14");
        require(!contains(tree, 99), "does not contain 99");

        require(
            inorder(tree).equals(
                Arrays.asList(1, 3, 6, 8, 10, 14)
            ),
            "inorder"
        );

        require(
            inorder(mapTree(tree, n -> n * 2)).equals(
                Arrays.asList(2, 6, 12, 16, 20, 28)
            ),
            "mapTree"
        );

        require(size(tree) == 6, "original tree unchanged");

        Expr expression = Expr.mul(
            Expr.add(Expr.lit(2), Expr.lit(3)),
            Expr.neg(Expr.lit(4))
        );

        requireLong(
            -20L,
            evaluate(expression),
            "recursive AST evaluation"
        );

        require(
            render(expression).equals(
                "((2 + 3) * (-4))"
            ),
            "AST rendering"
        );

        boolean factorialOverflow = false;
        try {
            factorial(21);
        } catch (ArithmeticException expected) {
            factorialOverflow = true;
        }
        require(factorialOverflow, "factorial overflow");

        boolean expressionOverflow = false;
        try {
            evaluate(Expr.add(
                Expr.lit(Long.MAX_VALUE),
                Expr.lit(1)
            ));
        } catch (ArithmeticException expected) {
            expressionOverflow = true;
        }
        require(expressionOverflow, "AST overflow");

        System.out.println(
            "Numbers: sumTo(4)=" + sumTo(4)
                + ", factorial(5)=" + factorial(5)
                + ", gcd(48,18)=" + gcd(48, 18)
        );
        System.out.println("List: " + toList(list));
        System.out.println(
            "Tree inorder: " + inorder(tree)
        );
        System.out.println(
            "Expression: " + render(expression)
                + " = " + evaluate(expression)
        );
        System.out.println(
            "All recursion checks passed: " + checks
        );
    }
}
```

### Expected Output

```text
Numbers: sumTo(4)=10, factorial(5)=120, gcd(48,18)=6
List: [2, 4, 6]
Tree inorder: [1, 3, 6, 8, 10, 14]
Expression: ((2 + 3) * (-4)) = -20
All recursion checks passed: 27
```

The total number of checks in the program is **27**, covering normal computations, empty structures, multi-level trees, preservation of source data, and overflow errors.

**Demo limitation:** the data constructed in `main` is small and finite, so stack depth is low. This does **not** mean `length`, `foldRight`, `foldTree`, `mapTree`, or `evaluate` are safe for inputs with millions of nodes. The functions use Java call stack proportional to structural depth. Nor do they parse JSON input or automatically handle cyclic graphs.

## 26. Reading a Call Stack on a List

For:

```text
length(Cons(2, Cons(4, Cons(6, Nil))))
```

diagram:

```mermaid
flowchart TD
    A["length([2,4,6])"] --> B["1 + length([4,6])"]
    B --> C["1 + length([6])"]
    C --> D["1 + length([])"]
    D --> E["0: base case"]
    E --> F["1 for [6]"]
    F --> G["2 for [4,6]"]
    G --> H["3 for [2,4,6]"]
```

Calls must **wait for the tail's result** before adding `1`. In Java, each unreturned frame occupies stack resources until its child call completes.

### Recursion and Stack Computation Are Not the Same Thing

From a *denotational semantics* standpoint, we can define `length` via inductive equations. From a Java runtime standpoint, executing that formula with recursive method calls carries stack memory limits.

We can keep the **recursive model** for proving correctness while choosing a **loop** to execute on long lists. That is not abandoning FP; an iterative function over immutable data using a local accumulator and returning a value can still have no externally observable side effects.

## 27. How Much Do These Algorithms Cost?

Let `n` be the number of elements/nodes, `h` be the tree height, and `m` be the number of AST nodes:

| Algorithm | Time | Stack | Additional result memory |
| --- | --- | --- | --- |
| `sumTo(n)` | \(O(n)\) | \(O(n)\) | \(O(1)\) besides stack |
| `factorial(n)` | \(O(n)\) | \(O(n)\) | \(O(1)\) besides stack |
| `gcd(a,b)` | \(O(\log \max(a,b))\) within standard bounds | \(O(\log \max(a,b))\) | \(O(1)\) besides stack |
| `length(list)` | \(O(n)\) | \(O(n)\) | \(O(1)\) besides stack |
| `sum(list)` via foldRight | \(O(n)\) | \(O(n)\) | \(O(1)\) besides stack |
| `mapSeq` | \(O(n)\) | \(O(n)\) | \(O(n)\) for new list |
| `filterSeq` | \(O(n)\) | \(O(n)\) | \(O(k)\) for \(k\) kept elements |
| `foldLeftIter` | \(O(n)\) | \(O(1)\) | Depends on accumulator |
| `size(tree)` | \(O(n)\) | \(O(h)\) | \(O(1)\) besides stack |
| `height(tree)` | \(O(n)\) | \(O(h)\) | \(O(1)\) besides stack |
| `mapTree` | \(O(n)\) | \(O(h)\) | \(O(n)\) for new tree |
| `contains(tree)` | \(O(n)\) worst case | \(O(h)\) | \(O(1)\) besides stack |
| `inorder` | \(O(n)\) | \(O(h)\) | \(O(n)\) for result list |
| `evaluate(AST)` | \(O(m)\) | \(O(h)\) | \(O(1)\) besides stack |

These estimates assume **each node is visited once**, operations on simple values take constant time, the graph is acyclic, and no large trees/lists are copied at each step.

**Note on `gcd`:** the number of Euclidean steps is logarithmically bounded in the input value magnitude, not proportional to `a` itself; the table assumes non-negative integers and constant-time `%` at the `int` level.

**Hidden cost:** Visitor implementations in Java may allocate an anonymous-class object per recursive step, and generic `Long` can box values. These are performance details requiring **benchmarking/profiling** on a real JVM, not inferences from Big-O complexity alone.

## 28. Tail Recursion and Java's Limitations

A function is **tail-recursive** if the recursive call is the **very last thing to do** along the corresponding execution path.

Not tail-recursive:

```java
static long sumTo(int n) {
    if (n == 0) return 0L;
    return n + sumTo(n - 1); // Still adds n after call.
}
```

In tail-recursive form:

```java
static long sumToTail(int n, long acc) {
    if (n < 0) {
        throw new IllegalArgumentException("negative n");
    }
    if (n == 0) {
        return acc;
    }
    return sumToTail(
        n - 1,
        Math.addExact(acc, (long) n)
    );
}
```

At the final call, all additions have already been performed before calling the helper; no operations remain after the subcall returns.

**However, Java 8–21 does not guarantee optimizing tail calls** into jumps/loops. A compiler/JVM may optimize certain cases depending on implementation details, yet programs **cannot rely on that as a contract**. For sufficiently large `n`, `sumToTail` still risks `StackOverflowError`.

### Value-Equivalent Loop on Valid Inputs

```java
static long sumToLoop(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("negative n");
    }
    long acc = 0L;
    for (int value = n; value > 0; value--) {
        acc = Math.addExact(acc, (long) value);
    }
    return acc;
}
```

The iterative version uses \(O(1)\) call stack memory. This is an example of **local mutation invisible from the outside**. From the API perspective, with no external effects and no overflow, the same `n` yields the same result.

**Do not replace recursion with a loop without comparing error conditions:** a version using default `+` (silent overflow) is not equivalent to a version using `Math.addExact` on out-of-range inputs.

## 29. Long Lists: Recursive `foldRight` vs. Iterative `foldLeft`

Summing:

```java
long totalRight = foldRight(
    values,
    0L,
    (head, tailSum) ->
        Math.addExact((long) head, tailSum)
);
```

or:

```java
long totalLeft = foldLeftIter(
    values,
    0L,
    (acc, value) ->
        Math.addExact(acc, (long) value)
);
```

For small lists whose sum is representable, both approaches yield the same value. Yet:

- `foldRight` on `Seq` in this lesson recurses across **every element**, to depth \(O(n)\).
- `foldLeftIter` executes via a `while` loop, using \(O(1)\) stack.
- Association order differs: `foldRight` associates to the right, `foldLeft` associates to the left.

For non-overflowing integer addition, re-association does not alter the result. For **subtraction**, string concatenation, floating-point arithmetic, side-effecting callbacks, or operations throwing on overflow, order and results can differ.

Subtraction example:

```text
foldRight(0, subtract, [1,2,3])
    = 1 - (2 - (3 - 0)) = 2

foldLeft(0, subtract, [1,2,3])
    = ((0 - 1) - 2) - 3 = -6
```

**Never swap `foldRight` for `foldLeft` solely for stack safety** unless you have proved the combining operation preserves semantics across the accepted input domain.

## 30. Deep Trees: Explicit Stack Instead of Call Stack

A balanced tree has far smaller height than a chain-like tree. A **completely skewed** tree can hold hundreds of thousands of nodes with a height just as large:

```text
Node(1)
  -> left Node(2)
      -> left Node(3)
          -> ...
```

Recursive `size(tree)` requires a call frame per level down to `Empty`. We can use a **self-managed stack** with `Deque`:

```java
static int sizeIter(Tree<?> root) {
    Deque<Tree<?>> pending = new ArrayDeque<>();
    pending.push(root);

    int count = 0;

    while (!pending.isEmpty()) {
        Tree<?> current = pending.pop();

        if (current instanceof Tree.Node<?>) {
            Tree.Node<?> node =
                (Tree.Node<?>) current;

            count = Math.addExact(count, 1);

            // Push right before left so left is processed first.
            pending.push(node.right);
            pending.push(node.left);
        }
    }

    return count;
}
```

This snippet can be added to **`RecursionDataDemo`** along with imports `java.util.Deque` and `java.util.ArrayDeque`; `Tree.Node` is a private nested class, so code outside that class **cannot access it directly**.

Instead of storing JVM call frames, we store pending nodes in an application-managed `Deque`. The algorithm still needs memory proportional to the **width of the pending frontier** in DFS: on a finite binary tree, the DFS stack is typically \(O(h)\); it avoids call stack limits, yet does not imply \(O(1)\) memory in general.

### Why Not Throw Everything into `parallelStream`?

Parallelism does not resolve a cyclic tree or a computation lacking a base case. It can also add task overhead, contention, and alter side-effect order. **Start with a correct algorithm, a valid data domain, and cost measurements.**

## 31. Trampoline: Representing the Next Call as Data

A technique often mentioned in FP is the **trampoline**:

```text
Step<T> =
    Done(T)
  | More(() -> Step<T>)
```

Recursion does not make a deep call immediately; instead, it returns a `More` object describing the next step. A loop invokes each step until encountering `Done`.

Pseudocode:

```text
run(step):
    current = step
    while current is More:
        current = current.next()
    return current.value
```

Example converting a counter:

```text
countDown(n,acc):
    if n == 0:
        return Done(acc)
    return More(() -> countDown(n-1,acc+1))
```

A trampoline can keep the **JVM call stack small**, since each step returns to the loop before creating the next call. However:

- Allocating thunks/closures, dispatching, and looping carry overhead.
- If **recursion runs eagerly before creating `More`**, the stack still grows; the next step must genuinely be deferred.
- An algorithm with **multiple branches** must represent combining results or pending work, not just a single `More`.
- It does not automatically prevent overflow or speed up an algorithm.

In Java, for simple tasks, a **clear loop** is usually easier to maintain than a hand-rolled trampoline framework. Use a trampoline when an abstraction makes sense and benchmarks justify it over alternatives.

## 32. Fibonacci: Right Formula, Insufficient Complexity

Definition:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2)\ (n\ge2)
\]

A direct implementation:

```java
static long fibNaive(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("negative n");
    }
    if (n <= 1) {
        return n;
    }
    return Math.addExact(
        fibNaive(n - 1),
        fibNaive(n - 2)
    );
}
```

Although short and correct for small domains, it **recomputes many subproblems**:

```text
fib(5)
  fib(4)
    fib(3)
      fib(2) ...
    fib(2)
  fib(3)
    fib(2) ...
```

Call counts grow **exponentially**; commonly analyzed as \(O(\varphi^n)\) with \(\varphi\approx1.618\), while stack depth is \(O(n)\).

### Memoization

Store the result of `(n -> F(n))` to avoid recomputing subproblems:

```java
static long fibMemo(
    int n,
    Map<Integer, Long> cache
) {
    if (n < 0) {
        throw new IllegalArgumentException("negative n");
    }
    if (n <= 1) return n;

    Long cached = cache.get(n);
    if (cached != null) return cached;

    long answer = Math.addExact(
        fibMemo(n - 1, cache),
        fibMemo(n - 2, cache)
    );
    cache.put(n, answer);

    return answer;
}
```

This snippet assumes `Map` was created and owned exclusively by the call/processor, avoiding an unbounded global cache. For values representable in `long`, time is roughly \(O(n)\), cache space \(O(n)\), and stack \(O(n)\).

**Memoization does not eliminate stack overflow on a deep recursive path**, nor should it be applied blindly to a function reading clocks, DBs, or mutable state without a cache policy.

### Two-Accumulator Loop

```java
static long fibIter(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("negative n");
    }
    long previous = 0L;
    long current = 1L;

    for (int i = 0; i < n; i++) {
        long next = Math.addExact(previous, current);
        previous = current;
        current = next;
    }

    return previous;
}
```

For `n<=92`, `F(n)` fits in `long`; however, this implementation computes an extra **`F(n+1)` on the last iteration**. Thus **`n=92` tries to compute `F(93)` and throws overflow even though `F(92)` is valid**. This is a subtle bug in ordering computation steps.

A version avoiding the redundant addition:

```java
static long fibIterExact(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("negative n");
    }
    if (n == 0) return 0L;
    if (n == 1) return 1L;

    long prev = 0L;
    long curr = 1L;

    for (int i = 2; i <= n; i++) {
        long next = Math.addExact(prev, curr);
        prev = curr;
        curr = next;
    }
    return curr;
}
```

`fibIterExact(92)` returns `F(92)`; `fibIterExact(93)` throws `ArithmeticException`. We intentionally use only the **fixed version** in practice, keeping the first as a **counterexample** for overflow boundaries.

**Broader lesson:** "converting from recursion to a loop" does not automatically preserve error boundaries; always test values right up against numeric type limits.

## 33. DAGs, Cycles, and Memoization on Shared Structures

An immutable tree can **share the same subtree**:

```text
Tree.left  -> shared
Tree.right -> shared
```

As an object graph, that is a **DAG** (*directed acyclic graph*) if there is no path returning to the same node.

If `size` interprets the structure as an **unfolded tree expression by position**, it counts `shared` twice (once per child edge). If the business meaning is "count **distinct node objects**," that result fails the required definition.

Distinguish:

| Goal | How to compute |
| --- | --- |
| Occurrences in the unfolded structure | Recurse down each child path |
| Distinct node objects in a DAG | Traverse with `visited` by identity/key |
| Reusing a pure subtree value | Memoize per subtree if contract allows |
| Graph possibly containing cycles | Visited / cycle detection / graph algorithm |

### Why Identity-Based Memoization Can Change Semantics

If `mapTree` takes a **pure** callback, sharing the mapped result of the same node may fit value semantics; yet returning a new DAG that **preserves aliasing** differs from creating two distinct branch objects. If the caller observes `==` or the callback has side effects, behavior differs.

If data has cycles, a conventional cache that stores results **only after computing finishes** can still loop infinitely during evaluation. Handling general graphs requires **visiting/visited states**, a cycle policy, and sometimes fixed-point algorithms; you cannot merely rename `tree` to `graph`.

## 34. Practice Exercises Across Four Data Kinds, with Solutions

The exercises use the notation and `RecursionDataDemo` program from this lesson. Pseudocode snippets that are **not standalone runnable Java** are marked clearly.

### Exercise 1. Identifying the Base Case of Factorial

For \(n!\), which base case is suitable?

**Solution:** `n==0` returning `1`; `n<=1` returning `1` can be combined once `n` is validated non-negative. That is the multiplicative identity.

### Exercise 2. Evaluating `factorial(4)` Call by Call

**Solution:** `4 * factorial(3) = 4 * 3 * 2 * 1 = 24`. There are four main frames across `4,3,2,1` (depending on the exact base case).

### Exercise 3. Why Must `factorial(-1)` Have an Explicit Policy?

**Solution:** Factorial here is defined on natural numbers. Recursing `n-1` from `-1` never approaches `0`; reject negative values at the boundary instead of waiting for stack overflow.

### Exercise 4. Why Does `factorial(21)` Fail in the Demo?

**Solution:** `21!` exceeds `long`; `Math.multiplyExact` throws `ArithmeticException`. This is a **numeric domain** issue, not proof that the recursive definition is wrong.

### Exercise 5. Result of `sumTo(4)`?

**Solution:** `4+3+2+1+0 = 10`.

### Exercise 6. Termination Measure for `gcd(48,18)`?

**Solution:** Use the second argument `b`: `18 → 12 → 6 → 0`. For `b>0`, remainder `a%b` lies in `[0,b)`, so it strictly decreases.

### Exercise 7. Policy for `gcd(0,0)` in the Demo?

**Solution:** Throws `IllegalArgumentException`; the lesson's algorithm leaves GCD undefined when both arguments are `0`. Another library may adopt a different convention, provided it states it clearly.

### Exercise 8. Reading `Nil | Cons`

What shape does the list `[5,7]` have?

**Solution:**

```text
Cons(5, Cons(7, Nil))
```

The base branch is `Nil`, and the recursive part of each `Cons` is `tail`.

### Exercise 9. Length of an Empty List?

**Solution:** `length(Nil)=0`. No recursive call needed.

### Exercise 10. Write the `length` Formula for `Cons`

**Solution:** `length(Cons(x,xs)) = 1 + length(xs)`, regardless of the value `x`.

### Exercise 11. `mapSeq` on `[2,4,6]` with `x -> x*3`?

**Solution:** `[6,12,18]`. The original list stays `[2,4,6]` because `Seq` is immutable.

### Exercise 12. `filterSeq` Keeping Elements Greater Than or Equal to 4?

**Solution:** `[4,6]`, preserving relative order from the input.

### Exercise 13. Which Properties Does `mapSeq` Preserve?

**Solution:** Preserves element count and positional order, though it can change element type/values for valid callbacks. For pure callbacks, `map(id,xs)` equals `xs` by value.

### Exercise 14. Does `filter` Handle Business Errors by Itself?

**Solution:** No. The predicate only decides keep/drop under a boolean contract. To retain error reasons, use a typed result like `Result` or a dedicated reporting structure.

### Exercise 15. How Does `foldRight` Count Length?

**Solution:**

```java
int count = foldRight(
    list,
    0,
    (head, foldedTail) -> 1 + foldedTail
);
```

Use `Math.addExact` if numeric overflow should be explicitly reported.

### Exercise 16. `foldRight` Summing a List?

**Solution:**

```java
long sum = foldRight(
    list,
    0L,
    (head, foldedTail) ->
        Math.addExact((long) head, foldedTail)
);
```

This is also how `sum(list)` works in the demo program.

### Exercise 17. When Do `foldLeft` and `foldRight` Differ?

With `[1,2,3]`, subtraction, and zero equal to 0.

**Solution:** `foldRight` gives `1-(2-(3-0))=2`; `foldLeft` gives `((0-1)-2)-3=-6`. Do not swap one fold for the other unless the combining operation satisfies the conditions preserving the result.

### Exercise 18. Does `foldRight` Always Short-Circuit When `combine` Returns `true`?

**Solution:** No. In an eager implementation, `foldRight(tail,...)` is evaluated before invoking `combine`; short-circuiting requires a specialized `any` strategy or a lazy fold.

### Exercise 19. Which Tree Constructor Is the Base Case?

**Solution:** `Empty`. With `Tree<T> = Empty | Node(value,left,right)`, `size(Empty)=0` and `height(Empty)=0` under the lesson's convention.

### Exercise 20. Count Nodes in a Three-Element Tree

```text
   2
  / \
 1   3
```

**Solution:** `size=1+1+1=3`.

### Exercise 21. Height of a Three-Element Tree?

**Solution:** `height=2` counting nodes on the longest path; not `1` counting edges.

### Exercise 22. How Deep Is a Skewed Tree of `n` Nodes?

**Solution:** `h=n` if every node has only one non-empty branch. Recursion on such a tree can use \(O(n)\) stack, even though work per node is trivial.

### Exercise 23. Why Can `contains` Stop at the Root?

**Solution:** The expression `value == sought || contains(left,...) || contains(right,...)` uses short-circuit evaluation; if the first condition is true, neither subtree is checked.

### Exercise 24. Does `foldTree` Short-Circuit Like `contains`?

**Solution:** Not in the lesson's implementation. `foldTree` evaluates both subtrees before calling `combine`, so it can visit all nodes even if `combine` intends to return early.

### Exercise 25. Inorder Sequence of the Example Tree?

```text
       8
      / \
     3  10
    / \   \
   1   6   14
```

**Solution:** `[1,3,6,8,10,14]`.

### Exercise 26. Distinguish Preorder and Postorder

Given tree:

```text
   2
  / \
 1   3
```

**Solution:** Preorder `[2,1,3]`; postorder `[1,3,2]`. Callback order matters if callbacks have side effects.

### Exercise 27. Does `mapTree` Change Node Count?

**Solution:** No, by the definition of `mapTree` in this lesson; each `Empty` stays unchanged and each `Node` creates exactly one new `Node`. Therefore `size(mapTree(f,t))=size(t)` for valid callbacks.

### Exercise 28. Why Is an AST a Recursive Sum Type?

**Solution:** `Expr = Lit | Add | Mul | Neg` is a sum of four constructors, where `Add/Mul/Neg` carry one or more fields of type `Expr`, so the definition contains itself.

### Exercise 29. Evaluate Expression

```text
Mul(
    Add(Lit(2), Lit(3)),
    Neg(Lit(4))
)
```

**Solution:** `(2+3) * (-4) = -20`.

### Exercise 30. Why Doesn't `Lit` Call `evaluate` Again?

**Solution:** It is a constructor **with no recursive component**; its `long` payload is already the base result.

### Exercise 31. What Needs to Happen If `Div` Is Added to `Expr`?

**Solution:** Add the variant and `div` handler, update the evaluator/renderer/tests, and define division by `0`, rounding/overflow, and evaluation order. With a closed Visitor interface, locations missing the new handler will be flagged by the compiler.

### Exercise 32. Is Every Sum Type Recursive?

**Solution:** No. `Either<L,R> = Left(L) | Right(R)` does not contain `Either` in its default payloads; you only match on its variants without recursing.

### Exercise 33. Sketch Induction for `size(tree)`

**Solution:** Base `size(Empty)=0`. Assume correctness on `left` and `right`. Adding the root node yields `1+size(left)+size(right)`, matching the total nodes.

### Exercise 34. Frame Count of `sumToTail` on Java?

**Solution:** Syntactically tail-recursive, yet **with no TCO guarantee**, so call stack depth can still be \(O(n)\). Use a loop for large inputs when stack safety is required.

### Exercise 35. What Does `fibNaive` Repeat?

**Solution:** The same `fib(k)` appears across multiple branches, causing call counts to grow exponentially. Memoization/iteration reduces cost assuming pure results and a bounded domain.

### Exercise 36. Why Did the Initial `fibIter` Fail at `n=92`?

**Solution:** It still computed `F(93)` on the final iteration even though only `F(92)` was needed. Stop before the extra addition as in `fibIterExact`; boundary tests catch off-by-one overflow bugs.

### Exercise 37. Does a Tree Sharing a Subtree Count as a Graph?

**Solution:** An object graph can be a DAG when two branches point to the same subtree. Unfolded tree `size` counts positions twice, while counting distinct identities requires a visited set.

### Exercise 38. What If Data Has Cycles?

**Solution:** You cannot deduce termination from finite tree/list assumptions. You need a visited set, cycle detection, or graph bounds/query rules instead of recursing until stack overflow.

### Exercise 39. Processing a Very Long Chain

Should you pick recursive `length` or a loop?

**Solution:** Pick a loop or iterative `foldLeft` if avoiding Java call stack limits is required. You can still keep the inductive definition as the **mathematical specification**.

### Exercise 40. `map` with a Callback Performing I/O

Can we reorder callback execution to optimize?

**Solution:** No, if I/O ordering or count is part of the contract. Functor laws over pure callbacks do not permit arbitrarily altering the behavior of side-effecting callbacks.

## 35. Acceptance Test Matrix

The cases below examine each data kind and common bugs. Tests usable directly with `RecursionDataDemo` are marked **"demo"**; stress tests require separate test harnesses and resource policies.

| ID | Scope | Input | Result / expectation |
| --- | --- | --- | --- |
| T01 | Number (demo) | `sumTo(0)` | `0` |
| T02 | Number (demo) | `sumTo(4)` | `10` |
| T03 | Number (demo) | `factorial(0)` | `1` |
| T04 | Number (demo) | `factorial(5)` | `120` |
| T05 | Number (demo) | `gcd(48,18)` | `6` |
| T06 | Number (demo) | `gcd(0,5)` | `5` |
| T07 | Number | `gcd(0,0)` | `IllegalArgumentException` per policy |
| T08 | Number | `sumTo(-1)` | `IllegalArgumentException` |
| T09 | Number (demo) | `factorial(21)` | `ArithmeticException` |
| T10 | List (demo) | `Seq.nil()` | `length=0` |
| T11 | List (demo) | `[2,4,6]` | `length=3`, `sum=12` |
| T12 | List (demo) | `mapSeq(x*3)` | `[6,12,18]` |
| T13 | List (demo) | `filterSeq(x>=4)` | `[4,6]` |
| T14 | List (demo) | `foldLeftIter` sum | `12` |
| T15 | List | Very many nodes | Compare recursion vs. iteration stack safety |
| T16 | Tree (demo) | `Empty` | `size=0`, `height=0` |
| T17 | Tree (demo) | Six-node tree | `size=6`, `height=3`, `sum=42` |
| T18 | Tree (demo) | `contains(14)` | `true` |
| T19 | Tree (demo) | `contains(99)` | `false` |
| T20 | Tree (demo) | `inorder(tree)` | `[1,3,6,8,10,14]` |
| T21 | Tree (demo) | `mapTree(x*2)` | Same shape, values ×2 |
| T22 | Tree | Deep skewed tree | Do not rely on recursive method for unbounded inputs |
| T23 | AST (demo) | `(2+3)*(-4)` | `-20` |
| T24 | AST (demo) | `render` expression | `"((2 + 3) * (-4))"` |
| T25 | AST (demo) | `Long.MAX_VALUE + 1` | `ArithmeticException` |
| T26 | AST | `Expr.neg(Long.MIN_VALUE)` | `ArithmeticException` |
| T27 | AST | New `Div` variant | Compiler/tests enforce division policy |
| T28 | Property | `mapSeq(id,xs)` | Equal to `xs` by value |
| T29 | Property | `size(mapTree(f,t))` | Equal to `size(t)` |
| T30 | Property | `length(filterSeq(p,xs))` | Not greater than `length(xs)` |
| T31 | Property | `inorder(mapTree(f,t))` | Equal to `map(f,inorder(t))` by value |
| T32 | Graph | Shared nodes / cycle | Distinguish tree structure from visited semantics |
| T33 | Performance | Growing Fibonacci n | Naive vs. memo vs. iterative |
| T34 | Concurrency | Reading immutable tree across threads | Safe if properly published and callbacks are pure |

T28–T31 are useful **property tests**. With generators, produce valid finite lists/trees and pure callbacks. Do not claim the demo tested every possible value; stress, graph, and concurrency cases must be implemented separately for the target environment.

### Induction Generates Test Cases Rather Than Replacing Tests

For every ADT constructor, include at least one case:

```text
Seq:
  Nil
  Cons(x,Nil)
  Cons(x,Cons(y,Nil))

Tree:
  Empty
  Node(x,Empty,Empty)
  Node(x,left,Empty)
  Node(x,left,right)

Expr:
  Lit
  Add
  Mul
  Neg
  multi-level nesting and overflow cases
```

Because these are the **structural** branches, tests based on them catch missing base cases or wrong child usage. Add **large depth**, **arithmetic bounds**, **shared data**, and **cycle** cases per system contract.

## 36. Anti-Patterns and Safety Checklist

### Mistakes to Avoid

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Self-call without base case | Infinite recursion / stack overflow | Prove base case and decreasing measure |
| Calling `n+1` when aiming for `0` | Moves away from base | Use a measure decreasing over the valid domain |
| Failing to validate negative numbers | Recurses out of domain | `IllegalArgumentException` or `Result` |
| Treating tail recursion as always stack-safe in Java | Stack overflows on deep input | Loop, explicit stack, or trampoline if justified |
| Using `int/long` without checking overflow | Wrong value or unexpected error | Explicit arithmetic policy |
| `fib(n-1)+fib(n-2)` for large `n` | Call count explosion | Memoization/iteration or better formula |
| Repeated `subList` on unknown `List` implementation | Unpredictable cost/retention | Use index, iterator, or proper `Nil/Cons` |
| Reordering `filter` when predicate has side effects | Altered execution trace | Pure predicate or order per contract |
| Eager `foldRight` to check "any" | Over-traversal | Dedicated short-circuiting function |
| Re-associating subtraction or floating-point | Changed result | Prove algebraic laws / check precision |
| Traversing deep skewed tree via method calls | `StackOverflowError` | `Deque`/iteration/depth limit |
| Confusing inorder and preorder | Wrong output sequence | State traversal contract explicitly |
| Treating cyclic graph as a finite tree | Non-termination / stack overflow | Cycle detection, graph algorithm |
| Arbitrary identity memoization | Alters aliasing/call count | Define value semantics and purity |
| Unhandled new AST branch | Evaluation/rendering failure | Visitor / exhaustive matching |
| Callback holding mutable global state | Result depends on hidden effects | Explicit input dependency / snapshot / ownership |
| Testing only non-empty cases | Missed base cases | Mandatory `Empty`/`Nil`/`Lit` cases |
| Using recursion to replace every loop | Harder to read / stack risk | Pick practical implementation |

### Checklist Before Accepting a Recursive Function

1. **Which constructors/cases does the input type have?**
2. **Are all base cases handled?**
3. **Does every recursive branch descend into a smaller substructure?**
4. **Is there a strictly decreasing non-negative integer measure?**
5. **Can the valid domain contain negatives, `null`, or cycles?**
6. **Is the function known to terminate on all valid inputs?**
7. **Are the termination proof and correctness proof kept distinct?**
8. **Are `0`, `Nil`, `Empty`, and `Lit` tested?**
9. **Is a single recursive step (`n=1`, `Cons(x,Nil)`, single node) tested?**
10. **Are multi-branch and deeply nested data tested?**
11. **Does the result depend on evaluation order?**
12. **If side effects exist, is callback invocation order preserved?**
13. **Do arithmetic operations have a clear overflow policy?**
14. **Does the function recompute overlapping subproblems?**
15. **Is memoization/DP or a different algorithm needed?**
16. **Does input maximum depth have a trustworthy bound?**
17. **Does it rely on TCO that Java does not promise?**
18. **Should it switch to a loop or explicit stack?**
19. **For trees, are `n` nodes and `h` height distinguished?**
20. **For lists, are repeated tail copies avoided?**
21. **For sum types, does every variant have an appropriate handler?**
22. **For branches with two subvalues, are both handled in the right order?**
23. **For `contains`/`any`, does it short-circuit when needed?**
24. **For eager fold, is it understood that `combine` does not prevent prior recursion?**
25. **For DAGs, is it clear whether occurrences or distinct nodes are counted?**
26. **For graphs, is there a visited/cycle policy?**
27. **For immutable data, do constructors prevent mutable aliases?**
28. **Are there inductive property tests exercising pure callbacks?**
29. **Are performance and stack measured under representative load?**
30. **Is I/O/database access kept out of the recursive function when unnecessary?**
31. **Is ownership of resources, transactions, and cancellation clear?**
32. **Would a loop be simpler while preserving the same contract?**
33. **If refactored, were outputs, errors, and side effects compared?**
34. **Do helper names/types reflect structure or business rules?**
35. **Are Java runtime limits documented for API users?**

## 37. Summary: Letting Data Structure Guide Recursion

The four data types in this lesson yield four patterns:

```text
Natural numbers:
  f(0)   = base
  f(n)   = combine(n, f(n-1))

Lists:
  f(Nil) = base
  f(Cons(x,xs)) = combine(x, f(xs))

Trees:
  f(Empty) = base
  f(Node(x,l,r)) = combine(x, f(l), f(r))

Recursive sum types:
  f(Variant1(nonrecursive payload)) = base(payload)
  f(Variant2(children...)) =
      combine(payload, f(child1), f(child2), ...)
```

**Good recursion does not start from `return f(...)`**, it starts from the **input type, base cases, and a decreasing measure**. On finite inductive data, this decomposition enables concise pure functions, with **structural induction** explaining correctness. `foldRight` and `foldTree` generalize common patterns; `map` preserves data shape, while `filter` can change element counts.

**In Java, conceptual elegance does not erase operational limits.** Tail-call optimization is not guaranteed; skewed trees, long lists, and deep ASTs still risk `StackOverflowError`. Naive Fibonacci incurs exponential call growth. Cyclic structures require graph algorithms, not just an `Empty` case. Overflow and callback order are also parts of the contract that must be tested.

**Conclusion:** studying recursion over numbers, lists, trees, and sum types reveals the shared structure of FP algorithms. We can **reason by induction**, **compose via fold/map**, and **design data types that make all possible cases explicit**. When building real software, retain those benefits while choosing **loops, explicit stacks, memoization, or persistent structures** whenever stack, time, or memory bounds require them. The goal is **correct, verifiable functions that are safe across real data domains**, not using recursive calls at all costs.
