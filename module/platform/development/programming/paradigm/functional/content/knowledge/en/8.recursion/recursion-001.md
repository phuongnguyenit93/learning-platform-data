# What Recursion Is and How It Relates to Data Definitions

**Recursion** is a way of defining an object or a computation in terms of **smaller objects or computations of the same kind**. In programs, we often see a function calling itself; however, the deeper idea lies in how data is defined: **a list is either empty, or consists of a head element and a remaining list; a tree is either empty, or consists of a node and subtrees**.

For example, to compute the sum of a sequence of numbers, we can say:

> The sum of an empty sequence is 0; the sum of a non-empty sequence is the first element plus the sum of the rest.

That is simultaneously a **data structure definition**, an **algorithm specification**, and a very natural hint for a recursive function.

~~~java
static long sumFrom(List<Integer> values, int index) {
    if (index == values.size()) {
        return 0L;
    }
    return Math.addExact(
        values.get(index).longValue(),
        sumFrom(values, index + 1)
    );
}
~~~

A program should not be called good merely because it uses recursion: we must determine the **termination condition**, prove that **the input decreases according to a measure**, and evaluate the **call stack** cost on the JVM. This lesson starts from the data model and then moves to writing functions, so that recursion does not become a syntactic trick.

This lesson belongs to the **Recursion** chapter in the **FUNCTIONAL_PROGRAMMING** module: learning how to reason about pure functions, immutable data, higher-order functions, composition, lazy evaluation, side effects, and abstractions such as Functor/Monad. Recursion is a foundational tool because it expresses **inductive structure** without necessarily mutating a shared state region. However, functional programming does not require every practical iteration to use direct recursive calls.

The examples use **Java 17** and stable features such as `record`, `sealed interface`, `instanceof` pattern matching, and `Math.*Exact`. Small snippets may need to be placed in a class with added imports; a self-contained example with compile commands is presented at the end.

## 1. Learning Objectives

After completing this lesson, you will be able to:

- Explain recursion using the **base case** and **recursive case**.
- Distinguish between **recursively defined data** and a **recursive function**; understand why the two concepts are related but not identical.
- Recognize the **empty/non-empty** structure of a list and the **empty/node-with-subtrees** structure of a tree.
- Translate a data definition into a processing function by **analyzing each constructor**.
- Use `record` and `sealed interface` in Java 17 to model inductive data types.
- Identify a decreasing measure to explain **why a recursive call terminates**.
- Write `length`, `sum`, `map`, `contains`, and `fold` on finite lists/trees.
- Distinguish between **structural recursion**, **numeric recursion**, **tail recursion**, and **non-tail recursion**.
- Explain the call stack, `StackOverflowError`, recursion depth, and computational cost.
- Know when to use a **loop or explicit stack** instead of recursion on the JVM.
- Distinguish between finite trees, cyclic graphs, and node-sharing graphs (DAGs).
- Write tests for base cases, recursive cases, boundary data, overflow, and immutability.

**Target outcome:** from a type `IntList = Empty | Cons(head,tail)` and a type `IntTree = Empty | Node(value,left,right)`, write the basic pure functions and describe in words why each function produces the correct result on every finite structure in the chosen domain.

## 2. A Definition Can Refer to Itself Without Being Circular

Definition:

> An integer list is an empty list, or an integer followed by an integer list.

This sounds self-referential, but it is not circular because it has a **finite starting point**:

~~~text
[]
[7]             = 7 : []
[4, 7]          = 4 : (7 : [])
[2, 4, 7]       = 2 : (4 : (7 : []))
~~~

The notation `x : xs` means **a head element `x` and a tail list `xs`**; this is conceptual notation, not a Java operator.

We can construct finite lists from:

1. **Base constructor**: `Empty`, containing no sublist.
2. **Recursive constructor**: `Cons(head,tail)`, where `tail` is a list **smaller in element count** than the list just constructed.

Such a definition is called an **inductive definition**. Every finite list generated this way can be decomposed back down to `Empty` in a finite number of steps.

### What If There Is No Base Constructor?

Suppose we describe a "list that always has a head and a tail of the same type," without `Empty`. We cannot construct a **finite list** from that rule alone without a stopping point or a special mechanism for representing infinity. Therefore, the base case is not an accessory for the function; it is part of the **definition of a finite data domain**.

## 3. Two Sides of Recursion: Data Definition and Function Definition

We often encounter two uses of the word "recursion":

| Concept | Question | Example |
| --- | --- | --- |
| **Recursive data type** | From what cases is a value constructed? | `List = Empty \| Cons(value,List)` |
| **Recursive function** | How is a value processed via a call on a smaller part? | `sum(Cons(x,xs)) = x + sum(xs)` |

A recursive data type **does not force** every algorithm on it to use a recursive call stack. We can traverse a linked list with a loop. And a recursive function like `factorial(n)` can operate on `int`, which is not a self-referential Java class.

The point of connection is that **the structure of the data often suggests the structure of the algorithm**:

~~~text
IntList                        sumList
  Empty                  ──►    0
  Cons(head, tail)       ──►    head + sumList(tail)
~~~

This is called **structural recursion**: the function solves a value through the very substructures indicated in the data definition.

## 4. Base Case, Recursive Case, and Progress

A correct recursive function usually needs three parts:

1. **Base case:** knows how to return a result without calling itself again.
2. **Recursive case:** transforms a larger problem into one or more smaller problems.
3. **Progress:** identifies a decreasing quantity so that the base case is eventually reached.

Example computing the sum from 1 to `n`:

~~~java
static long sumTo(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be nonnegative");
    }
    if (n == 0) {
        return 0L;
    }
    return Math.addExact(n, sumTo(n - 1));
}
~~~

Result:

~~~text
sumTo(3)
  = 3 + sumTo(2)
  = 3 + (2 + sumTo(1))
  = 3 + (2 + (1 + sumTo(0)))
  = 3 + (2 + (1 + 0))
  = 6
~~~

At each step `n` decreases by one; for `n≥0`, it reaches `0` in a finite number of steps. The condition `n<0` prevents negative inputs from violating the termination argument.

**Note:** `Math.addExact` only guards against `long` arithmetic overflow; it does not protect the call stack against excessive depth. For `sumTo`, the closed-form formula `n(n+1)/2` or a loop may be a more practical choice.

## 5. Defining Natural Numbers by Inductive Structure

In type theory, natural numbers can be defined as:

\[
Nat = Zero\;|\;Succ(Nat).
\]

Where:

- `Zero` represents 0.
- `Succ(n)` is the successor of an already-constructed natural number `n`.

~~~text
0 = Zero
1 = Succ(Zero)
2 = Succ(Succ(Zero))
3 = Succ(Succ(Succ(Zero)))
~~~

This is a classic example of a **recursive data definition**: each non-zero value contains a smaller `Nat` value inside it.

Java 17 can express the idea:

~~~java
sealed interface Nat permits Nat.Zero, Nat.Succ {
    record Zero() implements Nat {}

    record Succ(Nat previous) implements Nat {
        public Succ {
            java.util.Objects.requireNonNull(
                previous, "previous"
            );
        }
    }
}
~~~

Function to convert `Nat` to an integer:

~~~java
static int toInt(Nat value) {
    if (value instanceof Nat.Zero) {
        return 0;
    }
    Nat.Succ successor = (Nat.Succ) value;
    return Math.addExact(1, toInt(successor.previous()));
}
~~~

This function is **structural recursion on Nat**. It handles the two constructors properly. For a finite `Nat` constructed through valid constructors, each subsequent call receives a smaller `previous`.

### Do Not Use This Model for All Integers in Production

To represent the number 1,000,000 with nested `Succ`, a huge number of objects and traversal steps are needed. This representation is valuable for **teaching inductive structure**, not as an efficient way to replace `int`/`long` in every Java program.

## 6. Defining a List with Two Constructors

A finite immutable list can be represented as:

\[
List(A)=Empty\;|\;Cons(A,List(A)).
\]

For a list of integers:

~~~java
import java.util.Objects;

sealed interface IntList
    permits IntList.Empty, IntList.Cons {

    record Empty() implements IntList {}

    record Cons(int head, IntList tail) implements IntList {
        public Cons {
            Objects.requireNonNull(tail, "tail");
        }
    }
}
~~~

How to construct one:

~~~java
IntList numbers = new IntList.Cons(
    2,
    new IntList.Cons(
        4,
        new IntList.Cons(7, new IntList.Empty())
    )
);
~~~

Diagram:

~~~text
Cons(2, *)
        │ tail
        ▼
     Cons(4, *)
             │ tail
             ▼
          Cons(7, *)
                  │ tail
                  ▼
                 Empty
~~~

### Why Must `tail` Be an `IntList`?

Because a larger list is constructed from **an element and a smaller list**. If `tail` were only an `int`, we could not represent lists of arbitrary length using the same rule.

### Why Forbid `tail = null`?

If `null` is used instead of `Empty`, we introduce a state not written in the definition. With a constructor validating `tail`, every `Cons` value always has a tail of type `IntList`. Java can still pass `null` into an `IntList` variable if not checked at the boundary; functions should define a clear null policy rather than treating it as another data constructor.

## 7. Writing `length` Directly from the List Definition

From:

\[
List(A)=Empty\;|\;Cons(A,List(A))
\]

we have:

\[
length(Empty)=0
\]

and:

\[
length(Cons(x,xs))=1+length(xs).
\]

Java 17:

~~~java
static int length(IntList xs) {
    Objects.requireNonNull(xs, "xs");

    if (xs instanceof IntList.Empty) {
        return 0;
    }
    IntList.Cons node = (IntList.Cons) xs;
    return Math.addExact(1, length(node.tail()));
}
~~~

Tracing `length(Cons(2,Cons(4,Empty)))`:

~~~text
length(Cons(2, Cons(4, Empty)))
  = 1 + length(Cons(4, Empty))
  = 1 + (1 + length(Empty))
  = 1 + (1 + 0)
  = 2
~~~

**The function does not need to know all elements of the list at once**: it only inspects the current constructor, then passes the tail to the next call. This is a design form well-suited to recursive data.

## 8. Writing `sum` by the Same Decomposition

Sum of a list:

\[
sum(Empty)=0
\]

\[
sum(Cons(x,xs))=x+sum(xs).
\]

~~~java
static long sum(IntList xs) {
    Objects.requireNonNull(xs, "xs");

    if (xs instanceof IntList.Empty) {
        return 0L;
    }
    IntList.Cons node = (IntList.Cons) xs;
    return Math.addExact(
        node.head(),
        sum(node.tail())
    );
}
~~~

Example:

~~~java
IntList xs = new IntList.Cons(
    2,
    new IntList.Cons(
        4,
        new IntList.Cons(7, new IntList.Empty())
    )
);

System.out.println(sum(xs)); // 13
~~~

### Note on Purity

`sum` only reads a structure made of immutable records, does not mutate `head` or `tail`, performs no I/O, and does not depend on global state. Given the same `xs`, it returns the same result or the same overflow error. **Purity lies in the data contract and effects**, not merely in having a recursive call.

## 9. Proving by Structural Induction: Why the Definition Suffices

One reason recursion is tightly coupled to data definitions is that we have a corresponding way to reason: **structural induction**.

Suppose we need to prove: for every finite integer list constructed with `Empty` and `Cons`, the function `length` returns the exact number of `Cons` nodes.

**Base step:** for `Empty`, there are no `Cons` nodes. The function returns `0`, which is correct.

**Induction hypothesis:** assume `length(xs)` is correct for a smaller list `xs`.

**Inductive step:** the list `Cons(x,xs)` has exactly one more `Cons` node than `xs`. The function computes `1 + length(xs)`, which by the hypothesis is the correct node count.

Because every finite list in the domain is built by applying constructors a finite number of times, the proof covers all values.

### Proving Termination Differs from Proving Value Correctness

Two arguments are needed:

- **Termination:** each time `length` is called again with `tail`, the node count decreases by one; eventually it reaches `Empty`.
- **Value correctness:** the formulas `0` and `1 + length(tail)` reflect the actual number of elements.

A function can terminate yet compute the wrong value; for example, if it returned `2 + length(tail)`, it would still stop but count incorrectly. Conversely, a desired formula may be mathematically right while the implementation fails to terminate because it passes **the same old input** again.

### Why Is This Proof Style Useful During Design?

For a new data type, list **all constructors**. Then ask "what is the function's result on each constructor?" This approach both leads to the code and gives an outline for testing.

## 10. Reusing the Tail: Building a New List Recursively

Recursion does not only produce numbers; it can **rebuild data**:

\[
incrementAll(Empty)=Empty
\]

\[
incrementAll(Cons(x,xs))=
Cons(x+1,incrementAll(xs)).
\]

~~~java
static IntList incrementAll(IntList xs) {
    Objects.requireNonNull(xs, "xs");
    if (xs instanceof IntList.Empty) {
        return new IntList.Empty();
    }

    IntList.Cons node = (IntList.Cons) xs;
    return new IntList.Cons(
        Math.addExact(node.head(), 1),
        incrementAll(node.tail())
    );
}
~~~

Result:

~~~text
Input:  Cons(2, Cons(4, Empty))
Output: Cons(3, Cons(5, Empty))
~~~

`incrementAll` does not modify the old list; it creates new `Cons` nodes. With this representation, `head` is an `int` and `tail` is an `IntList` that is immutable under valid constructors.

### Structural Sharing When No Change Is Needed

A function updating **part** of a structure can share immutable nodes that did not change. For example, replacing the first element:

~~~java
static IntList withFirst(IntList xs, int newHead) {
    if (xs instanceof IntList.Empty) {
        throw new IllegalArgumentException("empty list");
    }
    IntList.Cons node = (IntList.Cons) xs;
    return new IntList.Cons(newHead, node.tail());
}
~~~

The old and new lists can both reference `tail`. That is safe **only when the shared part is genuinely immutable**. This is the foundational idea of *persistent data structures*.

## 11. Defining a Binary Tree from Smaller Trees

A finite binary tree can be defined as:

\[
Tree(A)=Empty\;|\;Node(A,Tree(A),Tree(A)).
\]

That means:

- `Empty` is the empty tree.
- `Node(value,left,right)` holds a value and **two subtrees**.

Java 17:

~~~java
import java.util.Objects;

sealed interface IntTree
    permits IntTree.Empty, IntTree.Node {

    record Empty() implements IntTree {}

    record Node(
        int value,
        IntTree left,
        IntTree right
    ) implements IntTree {
        public Node {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }
}
~~~

A tree:

~~~java
IntTree tree = new IntTree.Node(
    5,
    new IntTree.Node(
        2,
        new IntTree.Empty(),
        new IntTree.Empty()
    ),
    new IntTree.Node(
        8,
        new IntTree.Empty(),
        new IntTree.Empty()
    )
);
~~~

Diagram:

~~~text
                 Node(5)
                /       \
           Node(2)      Node(8)
            /   \        /   \
           ∅     ∅      ∅     ∅
~~~

Each `Node` has two components of type `IntTree`, so a tree can be arbitrarily deep within resource limits. **The definition does not fix the number of levels**, yet instances constructed with finite constructor calls still have a finite number of nodes.

## 12. Writing `size` and `sum` on Trees

A function must handle both constructors:

\[
size(Empty)=0
\]

\[
size(Node(x,l,r))=1+size(l)+size(r).
\]

~~~java
static long size(IntTree tree) {
    Objects.requireNonNull(tree, "tree");
    if (tree instanceof IntTree.Empty) {
        return 0L;
    }
    IntTree.Node node = (IntTree.Node) tree;
    return Math.addExact(
        1L,
        Math.addExact(
            size(node.left()),
            size(node.right())
        )
    );
}
~~~

For the tree example above, `size(tree)` equals `3` because there are three `Node` nodes.

Sum of values:

\[
sum(Empty)=0,\qquad
sum(Node(x,l,r))=x+sum(l)+sum(r).
\]

~~~java
static long sumTree(IntTree tree) {
    Objects.requireNonNull(tree, "tree");
    if (tree instanceof IntTree.Empty) {
        return 0L;
    }
    IntTree.Node node = (IntTree.Node) tree;

    long withLeft = Math.addExact(
        node.value(), sumTree(node.left())
    );
    return Math.addExact(
        withLeft, sumTree(node.right())
    );
}
~~~

The result for tree `5,2,8` is `15`. In each branch, recursive calls apply only to **subtrees**, and the results are combined at the parent node.

### A List Has One Tail; a Tree Has Multiple Branches

| Data | Recursive case | Direct call count |
| --- | --- | --- |
| Linked list | `Cons(x,tail)` | One call for `tail` |
| Binary tree | `Node(x,left,right)` | Two calls for `left`/`right` |
| N-ary tree | `Node(x,children)` | One call per child subtree |

Thus the branching in the data definition usually determines the **shape of the recursive traversal**, not merely how indentation looks in code.

## 13. The Base Case Must Match the Data Constructor

A common mistake is using:

~~~java
// Wrong for IntTree because a leaf node is still a Node:
if (tree == null) {
    return 0L;
}
~~~

In the `IntTree` type just defined, an empty tree is represented by **`IntTree.Empty`**, and `null` is not among the valid constructor values. Checking only `null` will fail to handle `Empty` properly.

A leaf node:

~~~java
new IntTree.Node(
    10,
    new IntTree.Empty(),
    new IntTree.Empty()
)
~~~

**is not an empty tree**: it has one node and two empty subtrees. Therefore:

~~~text
size(Empty) = 0
size(Node(10,Empty,Empty)) = 1
~~~

### Rules for Each Data Type

1. Identify the exact constructors allowed.
2. Write a handling branch for **every case**.
3. Do not arbitrarily add a `null` sentinel state.
4. Test both the base constructor and a constructor with **base subtrees**.

With `sealed interface`, the cases are declared closed, helping developers identify the set of variants. In Java 17, stable `if/instanceof` can be used; **pattern matching in `switch`** is a preview feature in Java 17 and is therefore not used in examples requiring `--release 17`.

## 14. Structural Recursion and Problem-Based Recursion

**Structural recursion:** each call processes a **direct component** of the current structure, such as `tail`, `left`, or `right`.

**Problem-based or numeric recursion:** a call processes a smaller problem computed from the input, such as `factorial(n-1)` or halving an array.

A factorial function:

\[
0!=1,\qquad n!=n\cdot(n-1)!\;(n>0).
\]

~~~java
static long factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException(
            "factorial requires n >= 0"
        );
    }
    if (n == 0) {
        return 1L;
    }
    return Math.multiplyExact(n, factorial(n - 1));
}
~~~

Example:

~~~text
factorial(4)
 = 4 × factorial(3)
 = 4 × 3 × factorial(2)
 = 4 × 3 × 2 × factorial(1)
 = 4 × 3 × 2 × 1 × factorial(0)
 = 24
~~~

This is recursion on an `int` value: the variable `n` decreases toward 0. A `Nat = Zero | Succ(Nat)` model can give an analogous explanation using **inductive structure**, without forcing Java to represent every number with `Succ`.

### Arithmetic Limits

`20!` fits in `long`, while `21!` exceeds `Long.MAX_VALUE`. Using `Math.multiplyExact` makes the error explicit rather than returning a wrapped-around value. Large numbers require `BigInteger`, but changing the numeric representation **does not solve the call stack issue** if recursion remains very deep.

## 15. Decreasing Measures to Prove Termination

To prove that a recursive call on finite input terminates, find a quantity:

\[
\mu(x)\in\mathbb{N}
\]

with two properties:

1. `\mu(x)` is non-negative.
2. Every recursive call from `x` to `y` satisfies `\mu(y)<\mu(x)`.

Examples:

| Problem | Measure `\mu` | How it decreases |
| --- | --- | --- |
| `factorial(n)`, n ≥ 0 | `n` | `n-1` |
| `length(xs)` | Number of `Cons` nodes | Moves to `tail` |
| `sumTree(tree)` | Number of nodes in the tree | Moves to smaller subtrees |
| Binary search | Length of active interval | Keeps only one half that may hold the answer |
| Euclid on non-negative numbers | Positive remainder | `a % b < b` when `b>0` |

This definition only applies when **the problem actually lies in the domain satisfying the conditions**. If a cyclic structure is passed in, "moving to tail" might not reduce the node count; the argument above then ceases to hold.

### Mathematical Termination Does Not Guarantee Execution Always Succeeds

Recursion on a finite list of one million nodes has a clear **termination argument**, yet can trigger `StackOverflowError` before reaching the base case. We must distinguish:

- **Algorithm terminates mathematically** on the valid domain.
- **Implementation completes within JVM resource limits**.

These two requirements are related, not identical.

## 16. Complexity: One Call per Node

For a list of length `n`, `length` has the time recurrence:

\[
T(n)=T(n-1)+O(1)\Rightarrow T(n)=O(n).
\]

For a binary tree with `N` nodes, `size` and `sumTree` visit each node once:

\[
T(N)=O(N).
\]

### Why Do Two Branches Not Automatically Mean `O(2^n)`?

Because `sumTree(left)` and `sumTree(right)` process **two disjoint subtrees** of a normal tree, rather than solving a problem of size `N-1` twice. The total number of visited nodes is `N`.

In contrast, naive Fibonacci:

~~~java
static long fibSlow(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n < 2) {
        return n;
    }
    return Math.addExact(
        fibSlow(n - 1),
        fibSlow(n - 2)
    );
}
~~~

recomputes the same values such as `fibSlow(n-2)` across many branches. The cost grows exponentially at roughly `O(\varphi^n)` before the overflow limit, even though the problem takes only a single integer. **Having two direct recursive calls does not by itself determine complexity**; we must check whether subproblems are recomputed.

## 17. Call Stack: Which Execution Frames Do Recursive Calls Occupy?

Every regular Java method call requires a **stack frame** holding control information and corresponding local values. In a function like:

~~~java
static long factorial(int n) {
    if (n == 0) {
        return 1L;
    }
    return Math.multiplyExact(n, factorial(n - 1));
}
~~~

the outer call must wait for the result of the inner call to multiply:

~~~text
factorial(4) waits for (4 × ...)
  factorial(3) waits for (3 × ...)
    factorial(2) waits for (2 × ...)
      factorial(1) waits for (1 × ...)
        factorial(0) returns 1
      returns 1
    returns 2
  returns 6
returns 24
~~~

While descending to `factorial(0)`, the stack retains information about the pending multiplications. Once the base case is hit, the frames finish in reverse order.

### Why Is the Stack Bounded?

Each Java thread's stack has a memory limit. Excessive depth can cause `StackOverflowError`, which is an `Error` indicating that runtime execution resources were exceeded. Business logic should not rely on catching that error as a base case.

**The exact depth limit** depends on JVM configuration, architecture, JIT compiler optimizations, frame size, and the runtime environment. Therefore, we should not claim "Java can always handle exactly 10,000 recursion levels."

## 18. Tail Recursion and Non-Tail Recursion

A call in **tail position** is a call whose result is **returned directly**, with no remaining computational operations after it completes.

Not tail-recursive:

~~~java
static long sumToNonTail(int n) {
    if (n == 0) {
        return 0L;
    }
    return Math.addExact(n, sumToNonTail(n - 1));
}
~~~

After `sumToNonTail(n - 1)` returns, the caller still has to add `n`. This is **non-tail recursion**.

A tail-recursive form:

~~~java
static long sumToTail(int n, long accumulator) {
    if (n == 0) {
        return accumulator;
    }
    return sumToTail(
        n - 1,
        Math.addExact(accumulator, n)
    );
}
~~~

To prevent calls with negative `n`, provide a wrapper:

~~~java
static long sumTo(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    return sumToTail(n, 0L);
}
~~~

When calling `sumTo(4)`, the accumulator values progress `0 → 4 → 7 → 9 → 10`. The result is passed directly outward from the deepest call.

### Important Caveat

Tail recursion **does not automatically forbid negative numbers**: calling the helper directly with `n=-1` can keep decrementing indefinitely. Distinguish an **internal helper with preconditions** from a public entry point that guards input.

### Java 17 Does Not Guarantee Tail-Call Optimization

Some languages/runtimes provide *tail-call optimization* (TCO) or optimize tail recursion under certain conditions. **Java 17 provides no general guarantee that a tail-recursive call is turned into a loop with non-growing stack**.

Therefore, even after converting to `sumToTail`, sufficiently large inputs can still cause `StackOverflowError` on the JVM. To guarantee that call stack cost does not grow with length, use a loop or another execution structure with an explicit contract.

## 19. Loop with Accumulator: Same Rule, No Deep Stack

For long sequential computations, a loop can express the same inductive relation:

~~~java
static long sumToIterative(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }

    long accumulator = 0L;
    for (int current = n; current > 0; current--) {
        accumulator = Math.addExact(
            accumulator, current
        );
    }
    return accumulator;
}
~~~

On valid inputs, both the recursive and iterative versions express:

\[
S(0)=0,\quad S(n)=n+S(n-1).
\]

Differences:

| Criterion | Direct recursion | Loop |
| --- | --- | --- |
| Alignment with inductive definition | Very direct | Still possible via accumulator/invariant |
| Call stack cost in `n` | Typically grows with depth on JVM | Does not grow with iteration count |
| Expressing branching trees | Natural | Requires explicit worklist/stack |
| Debuggability | Has call chain, though stack may be deep | Easy to inspect state variables |
| Purity of enclosing function | Can be pure | Also pure if local mutation does not escape |

**A function using a mutable local variable does not by default have observable side effects.** If inputs are stable, there is no I/O, and no shared state is modified, `sumToIterative` can still be a pure function under the caller's contract.

## 20. Linked Lists: Switching to a Loop When Very Long

List length computed recursively:

~~~java
static long recursiveLength(IntList xs) {
    if (xs instanceof IntList.Empty) {
        return 0L;
    }
    IntList.Cons node = (IntList.Cons) xs;
    return Math.addExact(1L, recursiveLength(node.tail()));
}
~~~

Iterative version:

~~~java
static long iterativeLength(IntList xs) {
    Objects.requireNonNull(xs, "xs");

    long count = 0L;
    IntList current = xs;
    while (current instanceof IntList.Cons node) {
        count = Math.addExact(count, 1L);
        current = node.tail();
    }
    return count;
}
~~~

The function uses stable `instanceof` pattern matching in Java 17. It still handles **both constructors** properly: each iteration advances to the tail of `Cons` and stops upon encountering `Empty`.

### Benefit in a JVM Environment

A very long `IntList` can be traversed with `O(1)` additional method-call stack space in the loop version. Time remains `O(n)` because every node must be visited.

The implementation choice does not alter the **inductive data definition**. We can use structural thinking to design and then pick a more resource-safe iterative algorithm.

## 21. Deep Trees: Using an Explicit Stack

For a tree, we cannot simply take `tail` as with a list because each node has two branches. To avoid deep recursion, a loop can maintain a **worklist** as an explicit stack:

~~~java
import java.util.ArrayDeque;
import java.util.Deque;

static long sizeIterative(IntTree root) {
    Objects.requireNonNull(root, "root");

    Deque<IntTree> pending = new ArrayDeque<>();
    pending.push(root);
    long count = 0L;

    while (!pending.isEmpty()) {
        IntTree current = pending.pop();
        if (current instanceof IntTree.Node node) {
            count = Math.addExact(count, 1L);
            pending.push(node.right());
            pending.push(node.left());
        }
    }
    return count;
}
~~~

`ArrayDeque` does not accept `null`, and `IntTree.Node` already validates that `left` and `right` are non-null. Thus the stack holds only valid `IntTree` objects, including `Empty`.

**Resource note:** an explicit stack does not make memory free. It uses the heap to hold pending nodes; for wide trees, the number of pending nodes can be large. However, it avoids **automatic call stack depth** growing with tree depth.

### Traversal Order

Pushing `right` first and then `left` onto a LIFO stack ensures **left is processed before right** during preorder traversal. For `size`, order does not change the result; for operations producing ordered elements, it can alter the output and must be specified.

## 22. Fold: Packaging the Recursive Pattern into a Single Aggregation

In structural recursion, `length` and `sum` share the same **shape**:

~~~text
Empty           → base result
Cons(head,tail) → combine head with result of tail
~~~

They differ only in:

- Base value: `0` for `length` and `sum`.
- Combining function: `1 + accumulated` or `head + accumulated`.

We can abstract this into a **fold**:

~~~java
import java.util.function.BiFunction;

static <R> R foldRight(
    IntList xs,
    R onEmpty,
    BiFunction<Integer, R, R> onCons
) {
    Objects.requireNonNull(xs, "xs");
    Objects.requireNonNull(onCons, "onCons");

    if (xs instanceof IntList.Empty) {
        return onEmpty;
    }

    IntList.Cons node = (IntList.Cons) xs;
    R rest = foldRight(node.tail(), onEmpty, onCons);
    return onCons.apply(node.head(), rest);
}
~~~

Usage:

~~~java
long sum = foldRight(
    numbers,
    0L,
    (value, rest) -> Math.addExact(value.longValue(), rest)
);

long length = foldRight(
    numbers,
    0L,
    (ignored, rest) -> Math.addExact(1L, rest)
);
~~~

`foldRight` expresses **one processing rule per constructor**, while the caller supplies how to turn constructors into results. This is an example of a higher-order function tightly coupled to the **shape of inductive data**.

### Recursive Fold Still Has Stack Limits

`foldRight` here **still calls itself recursively**; moving the call into a generic helper does not automatically ensure safety for extremely long lists. A `foldLeft` can be designed with a loop for singly linked lists and appropriate operations.

### When the Combining Function Has Effects

`onCons` is an ordinary Java callback, which can perform I/O or mutate external variables. Hence `foldRight` **is only a pure aggregation when the callbacks and input data are sufficiently pure**. Do not infer from the name `fold` that all side effects are controlled.

## 23. Structural Recursion on Trees: Generalizing with Fold

For a tree:

\[
Tree(A)=Empty\;|\;Node(A,Tree(A),Tree(A)),
\]

the fold must receive the results of **two subtrees**:

~~~java
@FunctionalInterface
interface TreeNodeAlgebra<R> {
    R apply(int value, R leftResult, R rightResult);
}

static <R> R foldTree(
    IntTree tree,
    R onEmpty,
    TreeNodeAlgebra<R> onNode
) {
    Objects.requireNonNull(tree, "tree");
    Objects.requireNonNull(onNode, "onNode");

    if (tree instanceof IntTree.Empty) {
        return onEmpty;
    }

    IntTree.Node node = (IntTree.Node) tree;
    R left = foldTree(node.left(), onEmpty, onNode);
    R right = foldTree(node.right(), onEmpty, onNode);

    return onNode.apply(node.value(), left, right);
}
~~~

Examples:

~~~java
long size = foldTree(
    tree,
    0L,
    (value, left, right) ->
        Math.addExact(1L, Math.addExact(left, right))
);

long sum = foldTree(
    tree,
    0L,
    (value, left, right) ->
        Math.addExact(value, Math.addExact(left, right))
);
~~~

**Key insight:** the data type has two constructors, so the fold has **two handling branches**. `Node` has two subtrees, so the `onNode` callback receives two child results. Specific processing functions emerge as **algebras** attached to the same data shape.

### Connection to Other FP Concepts

Later, when learning Functor, Applicative, and Monad, mastering the pattern of **transforming structure**, **aggregating results**, and **placing rules on constructors** helps clarify more complex abstractions. Yet not every fold is a Monad, nor is category theory required before writing `size` correctly.

## 24. Returning a Structured Value: `mapTree`

Beyond aggregating a tree into a number, we can also **transform the value at each node while preserving structure**:

~~~java
import java.util.function.IntUnaryOperator;

static IntTree mapTree(
    IntTree tree,
    IntUnaryOperator mapper
) {
    Objects.requireNonNull(tree, "tree");
    Objects.requireNonNull(mapper, "mapper");

    if (tree instanceof IntTree.Empty) {
        return new IntTree.Empty();
    }
    IntTree.Node node = (IntTree.Node) tree;

    return new IntTree.Node(
        mapper.applyAsInt(node.value()),
        mapTree(node.left(), mapper),
        mapTree(node.right(), mapper)
    );
}
~~~

For tree `5,2,8` when calling:

~~~java
IntTree plusOne = mapTree(
    tree,
    value -> Math.addExact(value, 1)
);

System.out.println(sumTree(plusOne)); // 18
System.out.println(sumTree(tree));    // 15
~~~

`mapTree` builds a new structure without mutating old nodes. With a pure mapper and a finite tree, the transformation can be reasoned about by induction. If the mapper logs or mutates global state, a result may still be computed, but **overall behavior is no longer pure**.

### Do Not Assume Map Always Preserves Every Property

If `IntTree` is used to represent a **binary search tree** with the invariant "every value on the left is smaller than the root, every value on the right is larger," an arbitrary mapper can break the invariant even while preserving node shape. In that case, you must restrict the mapper or rebuild the structure according to BST rules rather than simply calling `mapTree`.

## 25. Tree Height: Choosing a Base Case Convention

A tree's height can be measured by **edge count** or **node count** along the longest path. The two conventions differ, so when writing the function, the choice must be stated explicitly.

In this lesson, height is defined as the **number of nodes on the longest path from root to leaf**:

\[
height(Empty)=0
\]

\[
height(Node(x,l,r))=1+\max(height(l),height(r)).
\]

~~~java
static long height(IntTree tree) {
    Objects.requireNonNull(tree, "tree");

    if (tree instanceof IntTree.Empty) {
        return 0L;
    }

    IntTree.Node node = (IntTree.Node) tree;
    return Math.addExact(
        1L,
        Math.max(
            height(node.left()),
            height(node.right())
        )
    );
}
~~~

For the tree in Section 11:

~~~text
         5
        / \
       2   8
~~~

`height(tree)` equals `2` because the longest path has two nodes. A tree with a single `Node` has height `1`, not `0`, under this convention.

### The Data Definition Guides the Right Stopping Case

Since the base constructor is `Empty`, the base formula is also `height(Empty)=0`. Replacing the base case with "return 0 on a leaf node" switches to a different convention and can introduce an off-by-one bug.

## 26. Abstract Syntax Trees: Data Describing Expressions Themselves

Programming languages also use recursive structures. An arithmetic expression can be:

\[
Expr=Literal(value)\;|\;Add(Expr,Expr)\;|\;Mul(Expr,Expr).
\]

Java 17:

~~~java
sealed interface Expr
    permits Expr.Literal, Expr.Add, Expr.Mul {

    record Literal(long value) implements Expr {}

    record Add(Expr left, Expr right) implements Expr {
        public Add {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    record Mul(Expr left, Expr right) implements Expr {
        public Mul {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }
}
~~~

An expression:

~~~java
Expr expression = new Expr.Mul(
    new Expr.Add(
        new Expr.Literal(2),
        new Expr.Literal(3)
    ),
    new Expr.Literal(4)
);
~~~

represents:

\[
(2+3)\times4.
\]

### Recursive Evaluator by Constructor

~~~java
static long evaluate(Expr expression) {
    Objects.requireNonNull(expression, "expression");

    if (expression instanceof Expr.Literal literal) {
        return literal.value();
    }
    if (expression instanceof Expr.Add add) {
        return Math.addExact(
            evaluate(add.left()),
            evaluate(add.right())
        );
    }
    Expr.Mul mul = (Expr.Mul) expression;
    return Math.multiplyExact(
        evaluate(mul.left()),
        evaluate(mul.right())
    );
}
~~~

`evaluate(expression)` returns `20`. The definition of `Expr` has three constructors, so the evaluator has **three handling cases**. Calling `evaluate` recursively on `left/right` follows the data structure directly.

### Composing a New Rule

If `Neg(Expr)` is added later, we must:

1. Add the constructor and valid expression form.
2. Define the computational meaning of `Neg`.
3. Update the evaluator and any other visitors/formatters.
4. Write tests for the new base/recursive cases.

Changing a **recursive data definition** drives changes in recursive operations. This is a benefit of an ADT with a closed set of variants: it makes existing cases easy to identify and audit.

## 27. Mutual Recursion: Two Definitions Referring to Each Other

Not all recursion is a single function calling **itself**. Two functions can call back and forth:

~~~java
static boolean isEven(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n == 0) {
        return true;
    }
    return isOdd(n - 1);
}

static boolean isOdd(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n == 0) {
        return false;
    }
    return isEven(n - 1);
}
~~~

This is **mutual recursion**. Both functions decrement `n` and thus terminate on non-negative inputs, but for large integers they still carry the same stack risks as direct recursion.

In practice, checking even/odd with `(n & 1) == 0` is simpler and requires no recursion. This example is meant to clarify **how definitions can depend on one another**.

### Data Can Also Be Mutually Inductive

A grammar can define `Expression` containing `Term`, while `Term` contains `Factor`, where `Factor` can in turn contain a parenthesized `Expression`. The parser definition mirrors this relationship, while still needing to handle:

- Where to stop and consume tokens.
- Where the unparsed input shrinks.
- How syntactically invalid input reports errors.
- Whether **left recursion** causes a recursive descent parser to call itself immediately on the same input.

Two parsers should not call each other at the same input position without consuming tokens or applying an appropriate parsing technique; such recursion may fail to make progress.

## 28. Cyclic Structures Are No Longer Ordinary Finite Trees

A **finite tree** can be decomposed into subtrees until reaching a base case. A **graph**, however, can have edges pointing back to an already-visited node:

~~~text
     A → B → C
     ↑       │
     └───────┘
~~~

If we write:

~~~java
void traverse(GraphNode node) {
    for (GraphNode neighbor : node.neighbors()) {
        traverse(neighbor);
    }
}
~~~

then recursion will loop when walking `A → B → C → A`. There is no "remaining node count" measure decreasing on every call.

### A Safer Graph Traversal

~~~java
import java.util.ArrayDeque;
import java.util.Collections;
import java.util.Deque;
import java.util.IdentityHashMap;
import java.util.Set;

static int countReachable(GraphNode start) {
    Objects.requireNonNull(start, "start");

    Set<GraphNode> seen =
        Collections.newSetFromMap(new IdentityHashMap<>());
    Deque<GraphNode> pending = new ArrayDeque<>();
    pending.push(start);

    while (!pending.isEmpty()) {
        GraphNode current = pending.pop();
        if (!seen.add(current)) {
            continue;
        }
        for (GraphNode next : current.neighbors()) {
            pending.push(Objects.requireNonNull(next, "neighbor"));
        }
    }
    return seen.size();
}
~~~

`GraphNode` here is an illustrative interface/class with `neighbors()` returning a list of nodes. We use `IdentityHashMap` because this example aims to count **distinct node objects by identity**, rather than merging two nodes just because they share the same label/value. If the problem has an explicit graph node identifier, using a key matching that contract may be more appropriate.

**Cyclic graphs require a visited mechanism, whereas finite inductive trees do not when modeled properly**. Adding `visited` changes the meaning from "count occurrence positions" to "count distinct reachable nodes."

## 29. Shared-Branch Trees and DAGs: "Counting Occurrences" vs. "Counting Objects"

Even without cycles, two branches of a structure can reference the **same immutable subtree**:

~~~java
IntTree shared = new IntTree.Node(
    10,
    new IntTree.Empty(),
    new IntTree.Empty()
);

IntTree root = new IntTree.Node(
    1,
    shared,
    shared
);
~~~

Diagram:

~~~text
        Node(1)
        /     \
       ↘       ↙
        Node(10)
         /   \
        ∅     ∅
~~~

`size(root)` under the **unfolded tree definition** `1+size(left)+size(right)` returns `3`: one root node and two **occurrence positions** of the `shared` subtree. By **object identity**, however, there are only two distinct `Node` objects: the root and `shared`.

### Which Meaning Is Correct?

It depends on the problem:

- **Tree semantics:** the subtree is used in two positions, contributing each time to the fold; `sum(root)` is `1+10+10=21`.
- **Graph identity semantics:** visit each node object only once; the distinct node count can be `2`.

A memoization algorithm keyed by **node identity** can avoid recomputing a shared subtree, yet must not silently drop the **contribution of the second occurrence** if the computation is supposed to count by unfolded structure.

This is a critical boundary when shifting thinking from **inductive trees** to **graphs or DAGs**.

## 30. Memoization: Avoiding Re-Solving Subproblems

Naive Fibonacci:

\[
fib(0)=0,\quad fib(1)=1,\quad
fib(n)=fib(n-1)+fib(n-2)
\]

recomputes many values repeatedly. We can use a **local cache**:

~~~java
import java.util.Arrays;

static long fibMemoized(int n) {
    // Fibonacci(92) fits in signed long;
    // Fibonacci(93) overflows the range.
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException(
            "supported n: 0..92"
        );
    }

    long[] cache = new long[n + 1];
    Arrays.fill(cache, -1L);
    return fibRec(n, cache);
}

static long fibRec(int n, long[] cache) {
    if (n < 2) {
        return n;
    }
    if (cache[n] >= 0L) {
        return cache[n];
    }
    long result = Math.addExact(
        fibRec(n - 1, cache),
        fibRec(n - 2, cache)
    );
    cache[n] = result;
    return result;
}
~~~

Here all Fibonacci values are **non-negative**, so the sentinel `-1L` cannot collide with a valid result. The `cache` array is newly created for each `fibMemoized` call and never escapes. Consequently, even though the helper uses local mutation, the outer function can still be reasoned about as **a pure computation on `n`** within the defined domain.

### Complexity

- Naive recursion: call count grows exponentially.
- Memoization computing each `n` once: `O(n)` time and `O(n)` cache space; here there is also recursive call stack proportional to `n`.
- A loop keeping the two most recent Fibonacci numbers: can use `O(1)` auxiliary space and avoid a recursive stack.

**Memoization does not fix an algorithm that fails to terminate due to a dependency cycle**, and a system-wide shared cache requires consideration of concurrency, eviction, memory, and error policies.

## 31. Recursion and Lazy Evaluation: Avoiding Immediate Infinite Construction

A structure can describe a **potentially infinite sequence** by deferring the rest. Idea:

~~~text
LazySeq = Empty | Cons(head, thunkReturningTail)
~~~

`thunkReturningTail` is a zero-argument function returning the next structure, invoked only when needed. That contrasts with:

~~~java
// Counterexample: eager call with no base case.
static IntList infiniteOnTheStack() {
    return new IntList.Cons(1, infiniteOnTheStack());
}
~~~

In Java, constructor arguments are evaluated before the constructor runs, so this counterexample **never finishes building the first node**: it keeps calling itself and will eventually overflow the stack.

### Using `Stream.iterate` When Only a Finite Prefix Is Needed

~~~java
List<Integer> firstFive =
    java.util.stream.Stream
        .iterate(1, x -> Math.addExact(x, 1))
        .limit(5)
        .toList();

System.out.println(firstFive); // [1, 2, 3, 4, 5]
~~~

`Stream.iterate` creates a lazy source; `limit(5)` and terminal `toList()` ensure we only evaluate a finite prefix. **A potentially infinite source is no excuse to ignore termination**: do not invoke terminal `count()` on an unbounded source without truncation, as it may never complete.

### Caution with `Supplier`

`Supplier<T>` can defer a computation, but it **does not automatically memoize**: calling `get()` twice can run the computation twice. If the thunk has side effects, re-evaluating it can also alter external state. Lazy evaluation, memoization, and purity are three **distinct** properties.

## 32. Recursion with Errors: What to Return on Invalid Input?

A recursive function may not be defined on every JVM value. For example:

~~~java
static long factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n == 0) {
        return 1L;
    }
    return Math.multiplyExact(n, factorial(n - 1));
}
~~~

Three distinct situations:

| Situation | Meaning | Illustrative handling |
| --- | --- | --- |
| `n<0` | Outside factorial's domain | `IllegalArgumentException` |
| `n=0` | Valid base case | Return `1` |
| `n=21` with `long` | Mathematical result exists but exceeds representation | `ArithmeticException` |
| Very large `n` on JVM | Call stack resources exceeded | Avoid via loop/different algorithm |

### Mistake: Turning Every Error into a Base Case

~~~java
// Counterexample:
if (n <= 0) {
    return 1L;
}
~~~

For `n=-4`, this function returns a result as if the input were valid, hiding a domain error. An algorithm with a proper base case must define **which inputs are valid** before treating a case as a stopping point.

### Explicit Error Return Types

If an application needs to report errors as data, it can use `Result<Long,MathError>` or a sealed sum type `Success(value) | Failure(error)`. Such a type helps separate input errors, overflow, and infrastructure failures, though it does not mean recursion must always return `Result`; choose the error reporting style fitting the API.

### Exceptions and Purity

A deterministic function can throw a deterministic exception on invalid input, provided it **documents the contract** and does not let stack overflow become normal control flow. Separating validation from the recursive algorithm often makes progress assumptions clearer.

## 33. Self-Contained Java 17 Program: Data and Recursive Functions Together

To see the examples connected in a single program, save the following snippet as `RecursionLab.java`. It contains:

- Inductive list `IntList = Empty | Cons(head,tail)`.
- Inductive tree `IntTree = Empty | Node(value,left,right)`.
- Inductive expression `Expr = Literal | Add | Multiply`.
- Structural recursion functions, a fold, and an iterative version.
- Checks for base cases, recursive cases, and preservation of old values.

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.IntUnaryOperator;

public final class RecursionLab {
    private RecursionLab() {}

    sealed interface IntList
        permits IntList.Empty, IntList.Cons {

        record Empty() implements IntList {}

        record Cons(int head, IntList tail)
            implements IntList {
            public Cons {
                Objects.requireNonNull(tail, "tail");
            }
        }
    }

    sealed interface IntTree
        permits IntTree.Empty, IntTree.Node {

        record Empty() implements IntTree {}

        record Node(int value, IntTree left, IntTree right)
            implements IntTree {
            public Node {
                Objects.requireNonNull(left, "left");
                Objects.requireNonNull(right, "right");
            }
        }
    }

    sealed interface Expr
        permits Expr.Literal, Expr.Add, Expr.Multiply {

        record Literal(long value) implements Expr {}

        record Add(Expr left, Expr right)
            implements Expr {
            public Add {
                Objects.requireNonNull(left, "left");
                Objects.requireNonNull(right, "right");
            }
        }

        record Multiply(Expr left, Expr right)
            implements Expr {
            public Multiply {
                Objects.requireNonNull(left, "left");
                Objects.requireNonNull(right, "right");
            }
        }
    }

    static long length(IntList list) {
        Objects.requireNonNull(list, "list");
        if (list instanceof IntList.Empty) {
            return 0L;
        }
        IntList.Cons cons = (IntList.Cons) list;
        return Math.addExact(1L, length(cons.tail()));
    }

    static long sum(IntList list) {
        Objects.requireNonNull(list, "list");
        if (list instanceof IntList.Empty) {
            return 0L;
        }
        IntList.Cons cons = (IntList.Cons) list;
        return Math.addExact(cons.head(), sum(cons.tail()));
    }

    static IntList mapList(
        IntList list,
        IntUnaryOperator mapper
    ) {
        Objects.requireNonNull(list, "list");
        Objects.requireNonNull(mapper, "mapper");
        if (list instanceof IntList.Empty) {
            return new IntList.Empty();
        }
        IntList.Cons cons = (IntList.Cons) list;
        return new IntList.Cons(
            mapper.applyAsInt(cons.head()),
            mapList(cons.tail(), mapper)
        );
    }

    static long iterativeLength(IntList list) {
        Objects.requireNonNull(list, "list");
        long count = 0L;
        IntList current = list;
        while (current instanceof IntList.Cons cons) {
            count = Math.addExact(count, 1L);
            current = cons.tail();
        }
        return count;
    }

    static <R> R foldRight(
        IntList list,
        R onEmpty,
        BiFunction<Integer, R, R> onCons
    ) {
        Objects.requireNonNull(list, "list");
        Objects.requireNonNull(onCons, "onCons");
        if (list instanceof IntList.Empty) {
            return onEmpty;
        }
        IntList.Cons cons = (IntList.Cons) list;
        R rest = foldRight(cons.tail(), onEmpty, onCons);
        return onCons.apply(cons.head(), rest);
    }

    static long size(IntTree tree) {
        Objects.requireNonNull(tree, "tree");
        if (tree instanceof IntTree.Empty) {
            return 0L;
        }
        IntTree.Node node = (IntTree.Node) tree;
        long leftAndRight = Math.addExact(
            size(node.left()), size(node.right())
        );
        return Math.addExact(1L, leftAndRight);
    }

    static long sumTree(IntTree tree) {
        Objects.requireNonNull(tree, "tree");
        if (tree instanceof IntTree.Empty) {
            return 0L;
        }
        IntTree.Node node = (IntTree.Node) tree;
        return Math.addExact(
            node.value(),
            Math.addExact(
                sumTree(node.left()),
                sumTree(node.right())
            )
        );
    }

    static long height(IntTree tree) {
        Objects.requireNonNull(tree, "tree");
        if (tree instanceof IntTree.Empty) {
            return 0L;
        }
        IntTree.Node node = (IntTree.Node) tree;
        return Math.addExact(
            1L,
            Math.max(height(node.left()), height(node.right()))
        );
    }

    static long iterativeSize(IntTree root) {
        Objects.requireNonNull(root, "root");
        Deque<IntTree> pending = new ArrayDeque<>();
        pending.push(root);
        long count = 0L;
        while (!pending.isEmpty()) {
            IntTree current = pending.pop();
            if (current instanceof IntTree.Node node) {
                count = Math.addExact(count, 1L);
                pending.push(node.right());
                pending.push(node.left());
            }
        }
        return count;
    }

    static long evaluate(Expr expression) {
        Objects.requireNonNull(expression, "expression");
        if (expression instanceof Expr.Literal literal) {
            return literal.value();
        }
        if (expression instanceof Expr.Add add) {
            return Math.addExact(
                evaluate(add.left()),
                evaluate(add.right())
            );
        }
        Expr.Multiply multiply = (Expr.Multiply) expression;
        return Math.multiplyExact(
            evaluate(multiply.left()),
            evaluate(multiply.right())
        );
    }

    static long factorial(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n < 0");
        }
        if (n == 0) {
            return 1L;
        }
        return Math.multiplyExact(n, factorial(n - 1));
    }

    static void check(boolean condition, String name) {
        if (!condition) {
            throw new AssertionError(name);
        }
    }

    public static void main(String[] args) {
        IntList xs = new IntList.Cons(
            2,
            new IntList.Cons(
                4,
                new IntList.Cons(7, new IntList.Empty())
            )
        );

        check(length(new IntList.Empty()) == 0L, "empty length");
        check(sum(new IntList.Empty()) == 0L, "empty sum");
        check(length(xs) == 3L, "list length");
        check(sum(xs) == 13L, "list sum");
        check(iterativeLength(xs) == length(xs), "loop length");

        long folded = foldRight(
            xs,
            0L,
            (value, rest) ->
                Math.addExact(value.longValue(), rest)
        );
        check(folded == 13L, "foldRight sum");

        IntList increased = mapList(
            xs, value -> Math.addExact(value, 1)
        );
        check(sum(increased) == 16L, "mapped sum");
        check(sum(xs) == 13L, "input unchanged");

        IntTree tree = new IntTree.Node(
            5,
            new IntTree.Node(
                2,
                new IntTree.Empty(),
                new IntTree.Empty()
            ),
            new IntTree.Node(
                8,
                new IntTree.Empty(),
                new IntTree.Empty()
            )
        );
        check(size(new IntTree.Empty()) == 0L, "empty tree");
        check(size(tree) == 3L, "tree size");
        check(sumTree(tree) == 15L, "tree sum");
        check(height(tree) == 2L, "tree height");
        check(iterativeSize(tree) == size(tree), "iterative tree");

        Expr expr = new Expr.Multiply(
            new Expr.Add(
                new Expr.Literal(2L),
                new Expr.Literal(3L)
            ),
            new Expr.Literal(4L)
        );
        check(evaluate(expr) == 20L, "expression");
        check(factorial(5) == 120L, "factorial");

        boolean invalidRejected = false;
        try {
            factorial(-1);
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        check(invalidRejected, "negative factorial input");

        System.out.println("listLength = " + length(xs));
        System.out.println("listSum = " + sum(xs));
        System.out.println("treeSize = " + size(tree));
        System.out.println("treeHeight = " + height(tree));
        System.out.println("expressionValue = " + evaluate(expr));
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Compile and run with JDK 17, without preview features:

~~~bash
javac --release 17 RecursionLab.java
java RecursionLab
~~~

Expected output:

~~~text
listLength = 3
listSum = 13
treeSize = 3
treeHeight = 2
expressionValue = 20
ALL CHECKS PASSED
~~~

### What the Program Demonstrates

`IntList` and `IntTree` are defined by constructors with base/recursive cases. The processing functions **directly mirror the structural cases**; `foldRight` abstracts list traversal; the iterative versions produce the same results without a recursive call stack proportional to length. `Expr` reminds us that recursion is not only for numbers or collections, but also for **data languages with self-nesting syntax**.

This is a runnable example, **not proof that arbitrarily large inputs are safe for the call stack**. The small tests mainly verify formulas and invariants; when workloads have very deep structures, an appropriate implementation must be chosen.

## 34. Designing an Operation on New Data: The Four-Step Method

Suppose we have a structure for directories:

~~~text
FileSystemNode =
    File(name, sizeBytes)
  | Directory(name, List<FileSystemNode>)
~~~

This is a **sum type** between two product forms. A `Directory` can hold a list of child nodes of the same type `FileSystemNode`, so the definition is recursive.

To compute total size, follow these steps:

**Step 1 — List the constructors.** `File` and `Directory`.

**Step 2 — Define the result for each constructor.**

\[
bytes(File(name,n))=n
\]

\[
bytes(Directory(name,children))
=\sum_{child\in children}bytes(child).
\]

**Step 3 — Check progress.** Each call processes a child node rather than the parent; on a finite directory tree without cyclic links, the algorithm has base cases at files and empty directories.

**Step 4 — Check limits and errors.** `sizeBytes` is non-negative; summing uses `Math.addExact`; if symlinks can create cycles, we must define a policy for following links and maintaining a visited set; extremely deep structures may require an explicit stack.

### What Must Be Known Before Writing Code?

If a directory can contain a link to itself, it is **no longer a pure finite tree** when following links. If the size of the same file is referenced in two places, we must decide whether to **count each reference** or **count each physical file once**. Those choices are **data semantics**, not questions to be answered by adding arbitrary `if` statements inside a recursive function.

### Connecting to Functional Core / Imperative Shell

A real filesystem scanner involves **I/O** with permissions, symlinks, and concurrent modifications. We can design:

~~~text
readFilesystemSnapshot (I/O)
          │
          ▼
   FileSystemNode tree
          │
          ▼
 calculateBytes (pure structural recursion)
          │
          ▼
      SizeReport
          │
          ▼
 writeReport / HTTP (I/O)
~~~

**Only call the middle part pure when the tree data is captured as a snapshot and kept stable**. A tree with mutable children or a callback reading the filesystem inside a fold can make results depend on external state.

## 35. Testing Recursion: Check Base Data First, Then Deep Structures

A helpful testing approach is to **follow the constructors**:

| Test type | Value | Expectation |
| --- | --- | --- |
| Base list | `Empty` | `length=0`, `sum=0` |
| Single element | `Cons(7,Empty)` | `length=1`, `sum=7` |
| Multiple elements | `Cons(2,Cons(4,Cons(7,Empty)))` | `length=3`, `sum=13` |
| Base tree | `Empty` | `size=0`, `height=0` |
| Single leaf node | `Node(5,Empty,Empty)` | `size=1`, `height=1` |
| Three-node tree | Root 5, left 2, right 8 | `size=3`, `sum=15`, `height=2` |
| AST literal | `Literal(4)` | `evaluate=4` |
| Nested AST | `Mul(Add(2,3),4)` | `evaluate=20` |
| Base factorial | `factorial(0)` | `1` |
| Valid factorial | `factorial(5)` | `120` |
| Invalid input | `factorial(-1)` | `IllegalArgumentException` |
| Overflow | `factorial(21)` | `ArithmeticException` |

### Property 1 — Length Increases by Exactly One When Prepending an Element

\[
length(Cons(x,xs))=1+length(xs).
\]

Property-based tests can generate finite `xs` of moderate length so as not to overflow the stack. Any `x` does not affect length.

### Property 2 — Sum After Incrementing All Elements by One

For a list `xs` of `n` elements without overflow:

\[
sum(incrementAll(xs))=sum(xs)+n.
\]

We must clearly define the integer domain and the no-overflow condition for both incrementing each element and summing.

### Property 3 — `size` and `fold` Produce the Same Result

\[
size(tree)=foldTree(tree,0,node\mapsto1+left+right).
\]

If we only compare two implementations without checking independent expectations, **both functions might have the same bug**. Keep a few hand-calculated small trees and also test general properties.

### Property 4 — Recursion and Loop Agree

For finite lists/trees within stack limits:

\[
recursiveLength(xs)=iterativeLength(xs)
\]

\[
size(tree)=iterativeSize(tree).
\]

This is a good cross-check when refactoring from recursion to a loop. Very deep cases should focus on the **iterative implementation** to verify it does not use call stack proportional to depth.

### Property 5 — Immutable Input Does Not Change

Keep `xs`, call `mapList(xs,f)`, and verify the old list retains its original values. If a structure contains mutable elements, tests must check **deep immutability/ownership** rather than merely comparing references.

### Do Not Use `StackOverflowError` Tests as an API Contract

The depth causing stack overflow depends on the JVM. Instead of asserting a hard number, bound recursion depth at the boundary when appropriate or choose an iterative algorithm for unbounded data. Test the correctness of the iterative version and measure time/memory on representative workloads.

## 36. Practice Exercises

The exercises use **Java 17**, favoring immutable data types and computations with clear inputs/outputs. For each exercise, state the **base constructor, recursive constructor, progress measure, error policy, and tests** before writing code. If data can be very deep, do not assume direct recursive calls belong in production.

### Exercise 1 — Restating the Meaning of Recursion

Explain in words why `List = Empty | Cons(head,List)` is not a circular definition. Draw how to construct the lists `[]`, `[5]`, and `[3,5]` using finite constructors. Distinguish a recursive type from a recursive function.

### Exercise 2 — Base Definition and Inductive Step

Write the two formulas for `sumTo(n)` with `n≥0`. Hand-trace `sumTo(4)` by expanding calls down to the base case. If the `n=0` branch is removed, what happens? If `n=-1` is allowed, does the termination argument still hold?

### Exercise 3 — Natural Numbers of Type `Zero | Succ`

Create `Nat.Zero` and `Nat.Succ(previous)` using `sealed interface`/`record`. Write `toInt(Nat)`. Verify `Zero→0`, `Succ(Zero)→1`, `Succ(Succ(Zero))→2`. State why this representation is inefficient for storing large numbers compared to `int`.

### Exercise 4 — Immutable List

Design `IntList.Empty` and `IntList.Cons(int head,IntList tail)`; forbid `tail=null`. Build the list `[2,4,7]` and draw the tail diagram. Point out the subvalues appearing inside the definition of the larger list.

### Exercise 5 — Writing `length` by Constructor

Write `length(Empty)=0` and `length(Cons(x,xs))=1+length(xs)` in Java. Test an empty list, a one-element list, and a three-element list. State the decreasing measure. Does `length` need to read `head`?

### Exercise 6 — Summing Recursively

Write `sum(IntList)` using `Math.addExact`. The result for `[2,4,7]` should be `13`. Test a list with negative numbers, zeros, and a case where the sum exceeds `long`. Distinguish a computation error from an invalid list.

### Exercise 7 — Structural Induction

Prove by structural induction that `length(Cons(x,xs))=1+length(xs)` holds for all finite `xs`. Present the base case, hypothesis, and inductive step. Why is testing three concrete examples not a general proof?

### Exercise 8 — Incrementing Each Element into a New List

Write `incrementAll(IntList)` without modifying the old list. For `[2,4,7]`, obtain `[3,5,8]`; keep the input and verify it still holds its original values. If an element equals `Integer.MAX_VALUE`, what should the overflow-checking policy be?

### Exercise 9 — Structural Sharing

Write `withFirst(IntList,int)` replacing only the first element and sharing the immutable `tail`. Draw the old/new lists pointing to the same tail. Explain why sharing is safe if nodes are immutable, yet unsafe if `tail` has a setter.

### Exercise 10 — Finite Binary Tree

Define `IntTree = Empty | Node(value,left,right)`. Build a tree with root 5, left 2, right 8. Write `size` and `sumTree`, expecting `3` and `15`. What is the base case of a leaf node?

### Exercise 11 — Height Under Two Conventions

Write `height` measuring the number of nodes on the longest path, with `height(Empty)=0`. Test that a single leaf node has height 1. Then describe the edge-counting convention and its policy for empty trees: why must the convention be documented rather than simply naming the function `height`?

### Exercise 12 — Decreasing Input to Terminate

For `factorial(n)`, `length(xs)`, `size(tree)`, and Euclid's function, find a non-negative quantity `\mu` that decreases at each step. Give a counterexample that passes the same input unchanged and fails to terminate.

### Exercise 13 — Factorial and Overflow

Write `factorial` for input `n≥0`, base case `0! = 1`, and `Math.multiplyExact`. Test `factorial(5)=120`, `factorial(-1)` rejected, and `factorial(21)` overflowing `long`. Why does using `BigInteger` not automatically prevent `StackOverflowError` at very large depth?

### Exercise 14 — Call Stack Diagram

Draw the stack frames when calling `factorial(4)` down to `factorial(0)` and the unwinding return values. Compare with `sumToTail(4,0)`: is any operation still pending after each tail call? Does Java 17 guarantee TCO?

### Exercise 15 — Converting to a Loop

Write `iterativeLength(IntList)` without recursion. Compare results with `length` on 10 small lists. Reason about time complexity and call stack. For extremely long lists, why can a loop be more resource-safe?

### Exercise 16 — Tree Traversal with an Explicit Stack

Write `iterativeSize(IntTree)` using `ArrayDeque`. Push the right branch then the left branch, counting nodes. Compare with recursive `size`. When replacing `Deque` with a queue, how does traversal order change and does it affect the count result?

### Exercise 17 — Fold on Lists

Write `foldRight(IntList,onEmpty,onCons)`, then use it to implement `length` and `sum`. Point out where the base and recursive rules live in the fold. Why can a recursively written `foldRight` still overflow the stack?

### Exercise 18 — Fold on Trees

Write `foldTree` with a callback receiving `value`, `leftResult`, and `rightResult`. Use it once for `size`, once for `sum`, and once for `height`. For `height`, the callback formula must use `Math.max` instead of adding the two heights.

### Exercise 19 — AST and Evaluator

Define `Expr = Literal | Add(Expr,Expr) | Mul(Expr,Expr)`. Build `(2+3)*4`, write an evaluator using Java 17 `instanceof`, and check that the result is `20`. Try adding `Neg(Expr)`, update the evaluator, and test the new constructor too.

### Exercise 20 — Mutual Recursion

Write `isEven`/`isOdd` calling each other for `n≥0`. Test n = 0, 1, 2, 7. Identify the decreasing measure. Explain why `n % 2` or `(n & 1)` is better for production code.

### Exercise 21 — Cyclic Graphs

Consider three nodes with edges `A→B→C→A`. Why does ordinary recursive tree traversal fail to terminate? Design a visited set by **identity or ID** and state why the choice of equality semantics changes the count of distinct nodes.

### Exercise 22 — Referencing the Same Subtree Twice

Let `root = Node(1,shared,shared)`, where `shared = Node(10,Empty,Empty)`. Ask for `size(root)`, `sumTree(root)`, and the number of distinct `Node` objects. Under structural semantics the answers are `3`, `21`, and `2`, respectively. Why is a visited set not an equivalent replacement for every tree fold?

### Exercise 23 — Fibonacci and Memoization

Count the calls of `fibSlow(10)` using a counter in an **illustrative test**. Write a locally cached version with domain `0..92`, verify results, and compare complexities. State how the sentinel is controlled and why a local cache array does not necessarily break the purity of the outer function.

### Exercise 24 — Potentially Infinite Data

Compare `infiniteOnTheStack()` with `Stream.iterate(1,x->x+1).limit(5).toList()`. Why does the first fail before constructing its first value, while the second only evaluates a prefix? Use `Supplier` to describe a thunk and explain why a supplier does not automatically cache.

### Exercise 25 — Directory Case Study

Design `File(name,sizeBytes) | Directory(name,List<Node>)`, and write the formula for total bytes. List the base/recursive cases and test an empty directory, one file, and two-level nesting. Then add symlinks: when is a visited set needed, and under what policy should a shared file be counted?

### Exercise 26 — Analyzing Design Bugs

A `count(node)` function fails on deep data, sometimes loops infinitely, and sometimes returns the wrong count. Build a table of at least three distinct causes: wrong base case, lack of progress due to cycles, call stack overflow, or counting a DAG with unintended semantics. For each cause, propose a test and a fix at the right layer.

### Exercise 27 — Optimizing Without Losing Correctness

A system processes millions of AST nodes. Compare three approaches: direct recursion, a loop with an explicit stack, and fold with callbacks. Identify when benchmarking is needed, what depth limits should be checked, and why call count is not the sole performance metric.

### Exercise 28 — Writing a Design Decision

Choose a structure in your project: a list, menu tree, expression, department hierarchy, or directory. Write a short design note answering:

1. From which constructors is the data built?
2. Which constructor is the base case?
3. Which cases contain the same data type again?
4. What should the function compute for each constructor?
5. What measure proves progress and termination?
6. Can the data contain cycles or subtree sharing?
7. How large can inputs get, and is there a call stack risk?
8. What conditions must raise errors or handle overflow?
9. Are there side effects to push to the boundary?
10. Which base, structural, and invariant tests are needed?

**A good solution is not necessarily the longest or the one using the most recursive functions.** Its main value lies in clarifying the data structure, contract, and algorithmic choice suited to the runtime environment.

## 37. Common Misconceptions

| Claim or mistake | Why it is wrong | Better way to reason |
| --- | --- | --- |
| "Recursion is just a function calling itself." | There are also inductive data definitions | Start from the type's constructors |
| "Every self-referential definition is infinite." | Base cases enable building finite values | Distinguish `Empty` from recursive constructors |
| "Having a base case guarantees termination." | Calls may fail to progress toward the base | Find a decreasing measure |
| "If a function stops, it returns the right answer." | The formula may still be wrong | Prove both termination and value correctness |
| "The base case is `null`." | Many types use an `Empty` constructor | Follow the exact data definition |
| "A leaf node is Empty." | A leaf is still a `Node` with two empty subtrees | Test `Empty` and leaf separately |
| "A tree with two calls is always O(2ⁿ)." | Subtrees usually do not recompute overlapping work | Examine node count and subproblem shape |
| "Naive Fibonacci is O(n) because n decreases." | Subproblems are recomputed repeatedly | Examine the recurrence and memoization |
| "Tail recursion always saves stack." | Java 17 does not guarantee TCO | Use a loop when stable stack is needed |
| "Raising `-Xss` solves every deep tree." | Only shifts resource limit, does not fix algorithm | Consider an explicit stack |
| "Catch `StackOverflowError` as a base case." | Resource error does not express a domain rule | Limit depth or change traversal strategy |
| "`BigInteger` eliminates stack overflow." | Only expands numeric representation range | Separate arithmetic from recursion depth |
| "Trees and graphs are handled identically." | Graphs have cycles and sharing | Define graph semantics/visited policy |
| "A visited set keeps every tree fold right." | May drop contributions of shared branches | Distinguish occurrences from identities |
| "`record` makes all children deeply immutable." | Mutable elements can still be modified | Use defensive copies and immutable children |
| "Using Fold makes code automatically pure." | Callbacks can still cause side effects | Control mappers/algebras and inputs |
| "A generic fold always avoids stack overflow." | It can still be implemented recursively | Inspect the fold's implementation |
| "Every map preserves BST invariants." | An arbitrary mapper can break ordering | Re-verify domain invariants after transformation |
| "Memoization solves every loop." | Cycles may have no stable result | Define cycle/fixpoint policies |
| "`Supplier` is a memoized value." | `get()` can re-execute | Distinguish thunks from caches |
| "Lazy Stream means unbounded runs finish." | Terminals can demand infinite traversal | Slice a prefix or bound consumption |
| "Pure recursion cannot throw exceptions." | Can raise deterministic input/overflow errors | Document domain and error contract |
| "Recursion is the only FP style." | Pure functions can also use loops | Choose based on clarity and resource safety |
| "All traversal is pure because data is a tree." | Callbacks may perform I/O | Separate functional core and shell |
| "Testing one three-node tree is enough." | Misses `Empty`, leaf, deep, and skewed trees | Test by constructor, boundary, and property |

Good recursion begins with **structure and invariants**. If a piece of code is hard to prove terminating or its base case is hard to explain, writing it shorter with lambdas does not make the design better.

## 38. Decision Matrix: Recursion or Loop?

| Problem | Direct recursion fits when | Consider a loop/worklist when |
| --- | --- | --- |
| Linear list traversal | List is small, goal is expressing fold/definition | Length has no small bound and stable stack is needed |
| Tree traversal | Tree is shallow/balanced, structural code is clear | Tree can be very deep or comes from untrusted sources |
| AST evaluation | Expressions have bounded nesting | Language allows very deep expressions |
| Fibonacci | Illustrating recurrence, memoized with bounded n | Production with large n/long inputs; use loop/other algorithm |
| Factorial | Teaching inductive definition on small n | Long computations wanting bounded call stack |
| Graphs | Small structures with visited/cycle policy | Large graphs, avoiding overly deep recursive DFS |
| Parsers | Self-nesting grammars with progress and input bounds | Left recursion, unbounded nesting; parser needs dedicated mechanism |
| Shared structures | Folding per occurrence matches intended semantics | Unique node semantics and caching/visited are needed |

### A Sound Decision Must Consider at Least Five Dimensions

1. **Semantic correctness:** is the data a tree, DAG, or graph? Counting occurrences or identities?
2. **Termination:** do recursive calls decrease toward a base case?
3. **Depth:** what is the maximum acceptable structural depth?
4. **Cost:** time, call stack, heap worklist, allocations, and repeated subproblems.
5. **Understandability and testability:** which implementation is easier for the team to explain and maintain?

If the recursive version is clearer yet cannot handle real data depths, **the recursive definition remains valuable as a specification** while the implementation uses a loop.

## 39. Checklist Before Writing a Recursive Function

1. **Which constructors define the input data domain?**
2. **Which constructor is the base case?**
3. **Where do non-base values hold nested values of the same type?**
4. **Does the function have a branch handling every constructor?**
5. **What does the function return in the base case, and why is it right?**
6. **In the recursive case, how are child results combined?**
7. **Which measure `\mu` decreases on every call?**
8. **Are there out-of-domain inputs, such as negative `n` or `null` references?**
9. **Can a call receive the exact same input again?**
10. **Can the data contain cycles?**
11. **Are nodes shared across multiple branches?**
12. **Should we count by tree position or by node identity?**
13. **Do arithmetic operations have overflow limits?**
14. **Do we need `BigInteger`, domain bounds, or an error-carrying result type?**
15. **Can real depths overflow the JVM call stack?**
16. **Are we assuming Java 17 optimizes tail recursion automatically?** If so, drop that assumption.
17. **Would a loop or explicit stack be clearer and safer?**
18. **Are subproblems recomputed, requiring memoization?**
19. **Does memo/cache have policies for cycles and concurrency?**
20. **Do callbacks perform I/O, logging, or shared-state mutation?**
21. **Are inputs and outputs truly immutable along caller-accessible paths?**
22. **Does a map function preserve domain structure invariants?**
23. **Does a fold use the right base value and callbacks for each constructor?**
24. **Are `Empty`, leaf, single-node, multi-level, and skewed trees tested?**
25. **Are overflow, domain errors, and large-number cases covered by tests?**
26. **Do we have independent expectations rather than only comparing two possibly buggy implementations?**
27. **Do property tests enforce preconditions and reasonable depth bounds?**
28. **When using lazy data, is consumed data bounded?**
29. **Are we confusing a `Supplier` with a memoized result?**
30. **Are height/count/units and traversal order clearly documented?**
31. **Is external reading/writing separated from the pure recursive computation?**
32. **Can the function still be explained in one sentence per constructor?**

## 40. Takeaways

**Recursion is not merely a function calling itself.** In functional programming, it is tied to how self-nesting data structures are defined: **`List = Empty | Cons(head,List)`**, **`Tree = Empty | Node(value,left,right)`**, or **`Expr = Literal | Add(Expr,Expr) | Mul(Expr,Expr)`**. Each base constructor provides a stopping point; recursive constructors build larger structures from smaller ones.

**A correct structural recursive function typically mirrors each data constructor.** From the List/Tree definitions we can derive `length`, `sum`, `height`, `map`, and `fold`. Explaining correctness requires both **structural induction** and an argument for **progress and termination**, not just spotting an `if` that looks like a base case.

**Theoretical termination and safe JVM execution are two different matters.** Java 17 does not guarantee tail-call optimization, deep structures can overflow the stack, and cyclic graphs cannot be handled like simple finite trees. Loops, explicit stacks, memoization, or different data structures may fit better depending on workload and semantics.

In **FUNCTIONAL_PROGRAMMING**, recursion helps us **view data as a decomposable definition**, construct computations from small meaningful steps, and test according to structure. It pairs naturally with immutable data and pure functions, yet does not automatically make I/O pure, guarantee optimal performance, or replace decisions about errors, concurrency, or resource boundaries. **Use recursion as a reasoning tool first, then choose an implementation that is right and safe enough for real data.**
