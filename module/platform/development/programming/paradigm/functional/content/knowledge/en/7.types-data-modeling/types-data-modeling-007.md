# Recursive Types for Representing Lists, Trees, and Expressions

A list can be described as an **empty list** or **a leading element paired with the remainder of the list**. A tree can be an **empty tree** or **a node containing child subtrees**. An arithmetic expression can be a **constant**, a **variable**, or an **operation containing smaller expressions**. All three share one foundational idea: **a data type can reference itself inside its own structural components**.

That is a **recursive type**. Combined with **sum types**, **product types**, and immutable data, recursive types become a tool for modeling structure in the language of the domain: valid states are represented by explicit branches, traversals are defined case by case, and updates can produce new structures rather than mutating old trees.

This lesson belongs to the **Types and Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is to understand how functional programming uses **type structure** to explain models, verified in **Java 17+** with `sealed interface`, `record`, and `instanceof` pattern matching. The same principles apply to languages with richer algebraic data types (ADTs) and pattern matching.

> **Core takeaway:** recursion in a **type** is not recursion in a **function**. A recursive type describes data shape; a recursive function is one way to process that data, not the only way.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Identify **direct recursive types** and **indirect (mutually) recursive types**, and distinguish them from recursive function calls.
2. Explain **base cases** and **recursive cases**, and why finite structures are needed in standard inductive models.
3. Describe `List<T>` via the two branches **`Nil` or `Cons(head,tail)`**.
4. Describe binary trees via the two branches **`Empty` or `Node(value,left,right)`**.
5. Describe expression ASTs via **Literal, Variable, Add, Multiply, and Negate** branches.
6. Read the meaning of type expressions like \(List<T>\cong 1+T\times List<T>\) without confusing sum types with numeric addition.
7. Use Java 17 `sealed interface` and `record` to represent variants with clear types.
8. Implement **length, map, filter, fold, and reverse** operations on recursive lists.
9. Implement **size, height, traversals, and map/mirror** on immutable trees.
10. Implement **evaluate, pretty print, collect variables**, and a safe simplification pass on ASTs.
11. Explain the relationship between **Functor map**, **fold/catamorphism**, and structural processing.
12. Distinguish **value-based traversal**, **structural updates**, and **effect execution**.
13. Spot **`StackOverflowError` risks**, \(O(n)\) and \(O(h)\) costs, and copying/structural sharing costs.
14. Identify pitfalls involving **`null`**, mutable references, shared-node trees, cyclic graphs, overflow, and unbound variables.
15. Test data laws and transformation invariants with JUnit 5 and hands-on examples.

## 2. What Is a Recursive Type?

Consider the conceptual definition:

```text
List<T> =
    Empty
  | Cons(head: T, tail: List<T>)
```

The right-hand side of the `Cons` branch refers back to `List<T>`. A list value can hold **another value of the same type**, until `Empty` is reached.

Example:

```text
Cons(10,
  Cons(20,
    Cons(30,
      Empty)))
```

This corresponds to `[10, 20, 30]` ordered from head to tail.

### Type recursion vs. function recursion

- **Recursive type:** defines a **data structure** in terms of itself, e.g., `tail: List<T>`.
- **Recursive function:** during execution, a function **calls itself** (directly or mutually), e.g., `length(tail)`.
- **Iterative function:** can traverse a recursive type using a `while` loop or `Deque` **without recursive function calls**.

A recursive type is a **modeling** choice; algorithms processing it do not have to use recursion.

## 3. Sum Types, Product Types, and Algebraic Notation

From an algebraic data types perspective:

- **Sum type**: chooses **one of several variants**. For example `Nil | Cons`.
- **Product type**: a variant holds **multiple components together**. For example `Cons` holds both `head` and `tail`.
- **Recursive type**: a component's type refers back to the type being defined.

A list is expressed as:

\[
List(A)\;\cong\;1+A\times List(A).
\]

Where:

- \(1\): a unit case `Nil` carrying no extra payload;
- \(+\): alternation between two variants, **not arithmetic addition**;
- \(\times\): pairing an `A` together with a `List(A)`;
- \(\cong\): **structural** isomorphism within the model.

A binary tree storing a value per node:

\[
Tree(A)\;\cong\;1+A\times Tree(A)\times Tree(A).
\]

An arithmetic expression with literals, variables, addition, multiplication, and negation:

\[
Expr\;\cong\;Long+Name+(Expr\times Expr)
 +(Expr\times Expr)+Expr.
\]

The two \(Expr\times Expr\) summands correspond to **two distinct constructors**: `Add` and `Multiply`. Even though their payloads have the same types, their meanings differ.

### Why represent data this way?

Rather than stuffing every state into one object with nullable fields like `kind`, `left`, `right`, and `value`, we model **each variant** as a structure holding only its relevant fields. That eliminates nonsensical field combinations such as "Literal with left/right children" or "Add missing right operand".

## 4. Base Cases Give Structures a Stopping Point

A finite inductive recursive type needs a way to construct **values without depending on an existing value of the same type**.

For lists:

```text
Nil                         // Base case
Cons(1, Nil)                // One step.
Cons(2, Cons(1, Nil))       // Two steps.
```

For trees:

```text
Empty                       // Base case
Node(5, Empty, Empty)       // Single node.
Node(9, Node(5,...), Empty) // Multiple nodes.
```

For expressions:

```text
Literal(5)                  // Base case
Add(Literal(2), Literal(3)) // Recursive case.
```

If a type only defines:

```text
Loop = Next(Loop)
```

it is impossible to construct **a finite closed value** inductively without cyclic references, lazy/coinductive evaluation, or another representation. That is why you must check **base-case constructibility** when designing ADTs.

## 5. Direct and Indirect Recursive Types

Direct recursion:

```text
Node = Value + List<Node>
```

For instance, a node holding a list of child nodes.

Indirect recursion (mutually recursive types):

```text
Expression = Literal | Conditional(Condition, Expression, Expression)
Condition  = Equal(Expression, Expression) | Not(Condition)
```

`Expression` contains `Condition`, and `Condition` refers back to `Expression`. The two types are **mutually recursive**.

### Applications

- ASTs: `Expression`, `Statement`, and `Pattern` referencing one another.
- JSON models: a `Value` can be an array of `Value`s or an object mapping keys to `Value`s.
- UI trees: a `ViewNode` containing child `ViewNode`s.
- Business rule trees: a `Rule` combining child `Rule`s via `And`, `Or`, and `Not`.

**Not every reference relationship forms a tree.** When a node is shared across multiple parents, it forms a DAG; if edges cycle back to ancestors, it is a cyclic graph. Naive tree recursion may fail on those shapes.

## 6. Java 17: Using `sealed interface` and `record` for ADTs

Java 17 offers `sealed interface` to restrict direct implementing variants and `record` to store immutable component fields.

```java
sealed interface MiniList<T> permits MiniNil, MiniCons {}

record MiniNil<T>() implements MiniList<T> {}

record MiniCons<T>(T head, MiniList<T> tail)
        implements MiniList<T> {
    MiniCons {
        java.util.Objects.requireNonNull(head, "head");
        java.util.Objects.requireNonNull(tail, "tail");
    }
}
```

Constructing a list:

```java
MiniList<Integer> values =
    new MiniCons<>(10,
        new MiniCons<>(20,
            new MiniNil<>()));
```

Advantages:

- `MiniList<T>` acts as the **sum type** at the interface level.
- `MiniNil` represents the **empty** variant.
- `MiniCons` holds **one `T` element** and **a tail of the same `List<T>` type**.
- `permits` bounds the direct variants in the hierarchy.
- Records automatically provide accessors, `equals`, `hashCode`, and `toString` across components.

### Limitations

- Records provide **shallow immutability**: `head` could point to a mutable bean.
- `tail` is guarded non-null to prevent broken recursive chains.
- `MiniNil` is a **record class that can have multiple instances**, so never rely on singleton identity (`==`).
- `sealed` does not automatically prove every `if/else` chain covers all variants if written without proper fallbacks.
- In Java 17, **pattern matching for `switch` is a preview feature**, so it should not be assumed in standard non-preview Java 17 examples. We use standardized `instanceof` pattern matching instead.

## 7. Recursive Lists: `Nil` and `Cons`

A functional list has this linked structure:

```mermaid
flowchart LR
  A["Cons(10, tail)"] --> B["Cons(20, tail)"]
  B --> C["Cons(30, tail)"]
  C --> D["Nil"]
```

`Nil` marks an empty list. `Cons` means at least one element plus a tail that is also a list.

### Why not use `null` to represent `Nil`?

Representing an empty tail with `null` works mechanically, yet easily conflates:

- "end of the list" with
- "missing data caused by a bug".

When a domain expects every list to be structurally valid, an explicit **`Nil` variant** forces callers to handle emptiness intentionally. This matters especially for recursion and transformation laws.

### Custom recursive lists are not `java.util.List`

`MiniList<T>` is a **cons-list**; it does not out-of-the-box offer `ArrayList`'s indexed operations or standard APIs. You can convert between them, keeping performance, stack limits, and element ownership in mind.

## 8. Accessing `head`/`tail`: Must Handle `Nil`

Reading the first element makes no sense on an empty list.

In Java, runtime generic checks face **type erasure**. One illustrative runtime branch uses wildcards with a controlled cast:

```java
static <T> java.util.Optional<T> headOption(MiniList<T> list) {
    if (list instanceof MiniCons<?> cons) {
        @SuppressWarnings("unchecked")
        T head = (T) cons.head();
        return java.util.Optional.of(head);
    }
    return java.util.Optional.empty();
}
```

That cast is **unchecked**; its soundness relies on every `MiniList<T>` being constructed via properly typed generic APIs without raw types or invalid casts. A cleaner library design declares `headOption()` on the interface and overrides it in each variant to avoid casts at call sites. **In the final lab**, we use a specialized integer ADT so branches require no unchecked casts.

### Never call `Optional.get()` unconditionally

`Optional.get()` throws `NoSuchElementException` on `Nil`. When emptiness is valid domain state, handle it via `ifPresent`, `orElse`, or an explicit result type.

## 9. List Length via Structural Recursion

Conceptual definition:

\[
length(Nil)=0
\]

\[
length(Cons(x,tail))=1+length(tail).
\]

A simplified Java version using a specialized type:

```java
sealed interface IntList permits EmptyInt, LinkInt {}

record EmptyInt() implements IntList {}

record LinkInt(int head, IntList tail) implements IntList {
    LinkInt {
        java.util.Objects.requireNonNull(tail, "tail");
    }
}

static int recursiveLength(IntList list) {
    if (list instanceof EmptyInt) {
        return 0;
    }

    LinkInt cons = (LinkInt) list;

    return Math.addExact(
        1,
        recursiveLength(cons.tail())
    );
}
```

### Structural correctness

- **Base case:** `EmptyInt` (`Nil`) has length 0.
- **Inductive step:** given the tail's length, prepending one `Cons` node increments the result by 1.
- **Termination:** each call descends into `tail`, shrinking the remaining nodes toward `Nil`, assuming a finite acyclic list.

### Java runtime risk

Call stack depth for `recursiveLength` is \(O(n)\). On lists with hundreds of thousands of nodes, Java can throw `StackOverflowError`. Java **does not guarantee tail-call optimization**, so never assume tail-recursive code is stack-safe.

## 10. Iterative Length: Data Remains Recursive

We can traverse the exact same `IntList` without a recursive function:

```java
static int iterativeLength(IntList list) {
    int length = 0;
    IntList cursor = list;

    while (cursor instanceof LinkInt cons) {
        length = Math.addExact(length, 1);
        cursor = cons.tail();
    }

    if (!(cursor instanceof EmptyInt)) {
        throw new IllegalStateException("Unknown list branch");
    }

    return length;
}
```

`cursor` is a reassigned local variable, yet **no list nodes are mutated**. This aligns with functional value semantics: scoped local mutation with clear ownership implements an externally side-effect-free computation.

### Comparison

| Approach | Time | Extra JVM stack | Characteristics |
| --- | --- | --- | --- |
| Recursive length | \(O(n)\) | \(O(n)\) | Mirrors the inductive definition |
| Iterative length | \(O(n)\) | \(O(1)\) | Safe for long lists |
| Cached length at nodes | Potentially \(O(1)\) read | Adds stored metadata and invariant duties | Requires redesign |

**Defining data recursively does not force traversal algorithms to be recursive.**

## 11. `map` Over a Recursive List

`map` transforms each element of type `A` into `B` while preserving list **shape**:

\[
map(f,Nil)=Nil
\]

\[
map(f,Cons(x,xs))=Cons(f(x),map(f,xs)).
\]

```text
Cons(1, Cons(2, Nil))
        | map(n -> n * 10)
        v
Cons(10, Cons(20, Nil))
```

A specialized `IntList` implementation:

```java
static IntList mapInts(
        IntList list,
        java.util.function.IntUnaryOperator f) {
    java.util.Objects.requireNonNull(f, "f");

    if (list instanceof EmptyInt) {
        return new EmptyInt();
    }

    LinkInt cons = (LinkInt) list;

    return new LinkInt(
        f.applyAsInt(cons.head()),
        mapInts(cons.tail(), f)
    );
}
```

### Conditions on the supplied function

An `IntUnaryOperator` could log, touch the network, or increment a counter. `mapInts` compiles with it, yet **cannot guarantee purity** if the callback performs side effects.

For Functor laws to apply:

- The callback must be pure with respect to values.
- Application must remain within valid value domains.
- Results are compared structurally by value, not object identity.
- Callbacks must not mutate inputs or shared state.

### Functor laws

\[
map(id,xs)=xs
\]

\[
map(g,map(f,xs))=map(g\circ f,xs).
\]

In Java, `mapInts` allocates new nodes, so equality refers to **record `equals` across values**, not `==`.

## 12. `filter` Can Change Shape

`map` preserves element count. `filter` may drop nodes:

\[
filter(p,Nil)=Nil
\]

\[
filter(p,Cons(x,xs))=
\begin{cases}
Cons(x,filter(p,xs)), & p(x)\\
filter(p,xs), & \neg p(x).
\end{cases}
\]

Example:

```text
Cons(1, Cons(2, Cons(3, Cons(4, Nil))))
             |
        filter(even)
             v
Cons(2, Cons(4, Nil))
```

Specification implementation:

```java
static IntList filterInts(
        IntList list,
        java.util.function.IntPredicate predicate) {
    java.util.Objects.requireNonNull(
        predicate, "predicate"
    );

    if (list instanceof EmptyInt) {
        return new EmptyInt();
    }

    LinkInt cons = (LinkInt) list;

    IntList filteredTail = filterInts(
        cons.tail(), predicate
    );

    return predicate.test(cons.head())
        ? new LinkInt(cons.head(), filteredTail)
        : filteredTail;
}
```

**Ordering note:** the code above processes `tail` first and evaluates `predicate` on `head` afterward, so an effectful predicate runs **from back to front**. Testing the predicate before recursing runs effects in the opposite order. For a **pure predicate**, both return identical structures; for an effectful predicate, execution traces differ.

This shows why **algebraic reasoning requires purity assumptions**, not merely syntactic formulas.

## 13. Fold: Collapsing Constructors into One Result

A list has just two constructors: `Nil` and `Cons`. Thus `foldRight` is specified by:

- A base value `zero` for `Nil`.
- A combining function `combine` for `Cons`.

\[
foldRight(z,f,Nil)=z
\]

\[
foldRight(z,f,Cons(x,xs))
=f(x,foldRight(z,f,xs)).
\]

Example:

```text
Cons(1, Cons(2, Cons(3, Nil)))

foldRight(0, add)

1 + (2 + (3 + 0)) = 6
```

In Java, a clear specialized form is:

```java
static long sum(IntList list) {
    if (list instanceof EmptyInt) {
        return 0L;
    }

    LinkInt cons = (LinkInt) list;

    return Math.addExact(
        cons.head(),
        sum(cons.tail())
    );
}
```

`sum` is a concrete fold. A general `fold` parameterizes the base and combiner so the same traversal handles `sum`, `length`, `product`, or building other structures.

### Folding is not limited to arithmetic sums

Fold uses a **function combining a node's element with its sub-result**, so it can produce a `String`, a `Map`, a result carrying errors, or a new tree. The **structural recursion** stays the same; only **the algebra per constructor** changes.

## 14. `foldLeft`: Accumulators and Order Preservation

On `[1,2,3]` with subtraction:

- `foldLeft(0, subtract)` computes `((0-1)-2)-3 = -6`.
- `foldRight(0, subtract)` computes `1-(2-(3-0)) = 2`.

Because subtraction is not associative, the outcomes differ.

```java
static long foldLeftSum(IntList list) {
    long accumulator = 0L;
    IntList cursor = list;

    while (cursor instanceof LinkInt cons) {
        accumulator = Math.addExact(
            accumulator,
            cons.head()
        );
        cursor = cons.tail();
    }

    return accumulator;
}
```

This runs a specialized `foldLeft` without allocating a deep call stack.

### Implications for parallel reduction

To split data into chunks and recombine subgroups, the combiner needs properties such as **associativity** and an identity element. In Java, integer addition via `Math.addExact` can **throw overflow exceptions depending on intermediate grouping**; bounds and error policies must be defined rather than assuming arbitrary regrouping behaves identically. With `double`, addition is not strictly bit-associative due to rounding.

## 15. `reverse`, `append`, and Cons-List Immutability

An immutable cons-list supports **`prepend`** in \(O(1)\):

```java
IntList before = new LinkInt(
    2, new EmptyInt()
);

IntList after = new LinkInt(1, before);
```

`after` is `[1,2]`, while `before` remains `[2]`. Both share the `before` tail safely because nodes are never mutated.

### `append` is not `O(1)` on standard singly linked cons-lists

To compute `append(xs,ys)` preserving order, you must rebuild the **prefix spine** of `xs` pointing to `ys`:

```text
append(Cons(1, Cons(2, Nil)), Cons(3, Nil))
   = Cons(1, Cons(2, Cons(3, Nil)))
```

`ys`'s nodes can be shared, while the prefix nodes of `xs` must be reallocated without mutating old tails. Time complexity is normally \(O(|xs|)\).

### `reverse`

Using an accumulator:

```text
reverse([1,2,3])
acc = []
read 1 → acc = [1]
read 2 → acc = [2,1]
read 3 → acc = [3,2,1]
```

You can iterate with `while` creating fresh `LinkInt` nodes without mutating existing ones. This runs in \(O(n)\) time, allocates \(O(n)\) nodes, and uses \(O(1)\) extra call stack.

## 16. Binary Trees Are Branching Recursive Types

Unlike a list with **one tail**, a binary tree has **two child subtrees**:

```text
Tree<T> =
    Empty
  | Node(value: T, left: Tree<T>, right: Tree<T>)
```

Example tree:

```text
           10
          /  \
         5    20
             /  \
            15   30
```

This tree has **5 nodes** and height **3** if `Empty` has height 0 and a leaf node has height 1.

```mermaid
flowchart TD
  A["Node 10"] --> B["Node 5"]
  A --> C["Node 20"]
  B --> E1["Empty"]
  B --> E2["Empty"]
  C --> D["Node 15"]
  C --> F["Node 30"]
  D --> E3["Empty"]
  D --> E4["Empty"]
  F --> E5["Empty"]
  F --> E6["Empty"]
```

### Do not equate "binary tree" with "binary search tree"

The type definition only states that each `Node` has `left` and `right` subtrees. It **does not automatically ensure**:

- Every left value is less than the node's value;
- Every right value is greater than the node's value;
- The tree is balanced;
- Values are distinct;
- Traversal output is sorted.

Those are **invariants of a specialized tree variant (BST)**, not automatic properties of the recursive type.

## 17. Representing `Tree<T>` in Java 17

A generic binary tree ADT:

```java
sealed interface Tree<T> permits EmptyTree, TreeNode {}

record EmptyTree<T>() implements Tree<T> {}

record TreeNode<T>(
        T value,
        Tree<T> left,
        Tree<T> right) implements Tree<T> {

    TreeNode {
        java.util.Objects.requireNonNull(
            value, "value"
        );
        java.util.Objects.requireNonNull(
            left, "left"
        );
        java.util.Objects.requireNonNull(
            right, "right"
        );
    }
}
```

Constructing a tree:

```java
Tree<Integer> tree =
    new TreeNode<>(10,
        new TreeNode<>(5,
            new EmptyTree<>(),
            new EmptyTree<>()),
        new TreeNode<>(20,
            new EmptyTree<>(),
            new EmptyTree<>()));
```

### Immutability

`TreeNode` and `EmptyTree` are records whose component references cannot be reassigned. However:

- `T` could still be a mutable object; immutable values or strict ownership are needed for deep immutability.
- `Tree<T>` subtrees can be shared across multiple positions. With immutable nodes, structural sharing is value-safe.
- If code interacts with cyclic graphs through other abstractions, simple tree recursion will loop forever. Standard record constructors model finite trees, yet **structural contracts must be upheld across the whole API**, not just individual fields.

## 18. Size, Height, and Tree Traversals

Node count definition:

\[
size(Empty)=0
\]

\[
size(Node(x,l,r))=1+size(l)+size(r).
\]

Height definition:

\[
height(Empty)=0
\]

\[
height(Node(x,l,r))=1+\max(height(l),height(r)).
\]

A general algorithm visits **both subtrees**. Without memoization on \(n\) distinct nodes:

- `size`: \(O(n)\) time.
- `height`: \(O(n)\) traversal time; \(O(h)\) call stack depth where \(h\) is height.
- Balanced trees can have \(h=O(\log n)\).
- Skewed trees can have \(h=O(n)\), risking stack overflow if recursive.

### Traversal orders

For the sample tree:

| Traversal | Rule | Output |
| --- | --- | --- |
| **Preorder** | Node → Left → Right | `[10,5,20,15,30]` |
| **Inorder** | Left → Node → Right | `[5,10,15,20,30]` |
| **Postorder** | Left → Right → Node | `[5,15,30,20,10]` |

Inorder happens to yield ascending order **on this sample tree**. It produces sorted output only when the tree satisfies the corresponding BST invariant.

## 19. Tree `map` and Shape Preservation

Given a function `f:A→B`, `mapTree(f,tree)`:

- Keeps `Empty` as `Empty`.
- Transforms each `Node`'s value with `f`.
- Recursively maps `left` and `right`.
- **Preserves branching structure**.

\[
mapTree(f,Empty)=Empty
\]

\[
mapTree(f,Node(x,l,r))
=Node(f(x),mapTree(f,l),mapTree(f,r)).
\]

```text
       Node(3)                 Node(30)
       /     \       map(*10)  /       \
   Node(1) Node(5)  ------> Node(10)  Node(50)
```

### Functor-style laws

\[
mapTree(id,t)=t
\]

\[
mapTree(g,mapTree(f,t))=mapTree(g\circ f,t).
\]

These assert **structural value equality** when `f` and `g` are pure and defined on valid elements. If callbacks read globals or mutate caches/DBs, you cannot claim identical effect traces.

### Watch out with BSTs

If a tree starts as a sorted integer BST, mapping `x -> -x` preserves tree shape yet **breaks the BST ordering invariant**. `mapTree` being valid as a generic tree transformation **does not guarantee** it preserves specialized BST invariants.

## 20. Tree Fold: Aggregating Bottom-Up

Given the two tree constructors `Empty` and `Node`, we define a structural fold:

\[
foldTree(z,f,Empty)=z
\]

\[
foldTree(z,f,Node(x,l,r))
=f(x,foldTree(z,f,l),foldTree(z,f,r)).
\]

Unlike list fold, the function at `Node` takes **the node value** plus **both aggregated subtree results**.

### Size example

Choose:

- `z = 0`;
- `f(value,leftSize,rightSize) = 1 + leftSize + rightSize`.

This computes tree size.

### Sum example

Choose:

- `z = 0`;
- `f(value,leftSum,rightSum) = value + leftSum + rightSum`.

This sums node values, applying appropriate overflow checks.

### Height example

Choose:

- `z = 0`;
- `f(value,leftHeight,rightHeight) = 1 + max(leftHeight,rightHeight)`.

All three algorithms differ only in **how constructor results are combined**, sharing the exact same recursion scheme.

### What is a catamorphism?

In functional programming, a general `fold` structured over the constructors of an inductive recursive type is called a **catamorphism**: decomposing a structure by its shape and combining results using an **algebra** corresponding to each constructor.

This is a **conceptual lens**, not a requirement to name Java methods `catamorphism` or import a category-theory framework. Practically, it avoids rewriting traversal boilerplate every time per-node aggregation changes.

## 21. Trees and Structural Sharing on Update

Immutable trees support creating a new version by **rebuilding only nodes along the path from the root to the edited location**.

Suppose we replace `15` with `16`:

```text
Old tree                    New tree
       10                         10'
      /  \                       /   \
     5    20                    5    20'
         /  \                       /  \
        15   30                    16   30
```

Unchanged subtrees `5` and `30` can be **shared**. Nodes `10` and `20` must be reconstructed because child references are final.

```mermaid
flowchart TD
  O["Old root: 10"] --> L["Node 5 (shared)"]
  O --> R["Old node: 20"]
  R --> A["Old node: 15"]
  R --> S["Node 30 (shared)"]
  N["New root: 10"] --> L
  N --> R2["New node: 20"]
  R2 --> A2["New node: 16"]
  R2 --> S
```

### Complexity

When the path is known and each node along it is recreated:

- Number of newly allocated nodes is \(O(h)\), where \(h\) is path length.
- Balanced trees have \(h=O(\log n)\).
- Skewed trees have \(h=O(n)\).
- Locating **the path to the target** can still take \(O(n)\) without ordering invariants or indices.

This avoids an \(O(n)\) deep copy of the entire tree. Still, if any "shared" subtree contains mutable objects, both versions can observe mutations through aliases. **Structural sharing is safe only for contractually immutable data.**

## 22. DAGs, Cyclic Graphs, and Shared Subtrees

A variant holding `left` and `right` fields does not guarantee **both subtrees are distinct non-aliased objects**.

```java
Tree<Integer> child = new TreeNode<>(
    5, new EmptyTree<>(), new EmptyTree<>()
);

Tree<Integer> root =
    new TreeNode<>(10, child, child);
```

Here `left` and `right` point to **the exact same `child` instance**. Identity-wise, this is a **shared DAG**, though unfolded as a tree it looks like two identical branches.

### Computational consequences

- `size(root)` under **tree-occurrence semantics** returns 3: root + left child + right child.
- Counting **distinct node objects by identity** returns 2, requiring a `visited` set.
- With immutable nodes, sharing creates no data races on the node itself.
- Identity-based memoization can alter traversal complexity, provided inputs and functions remain pure and stable.

### What if cycles exist?

A cyclic graph has no leaf along a cycle to terminate traversal. Naive recursion loops forever or hits stack overflow. Clearly specify whether **the domain is a finite tree, a DAG, or a general graph**. Graphs require `visited` tracking and cycle-handling policies rather than reusing plain tree `foldTree`.

## 23. Expressions as Abstract Syntax Trees (ASTs)

A small arithmetic expression language might consist of:

```text
Expr =
    Lit(long)
  | Var(name)
  | Add(Expr, Expr)
  | Mul(Expr, Expr)
  | Neg(Expr)
```

Each branch carries distinct semantics:

- `Lit` holds a **constant numeric value**.
- `Var` holds a **variable name**, requiring an environment during evaluation.
- `Add` represents **addition** of two expressions.
- `Mul` represents **multiplication** of two expressions.
- `Neg` represents **arithmetic negation** of an expression.

Example expression:

\[
x + 2\times(-3)
\]

modeled as:

```text
           Add
          /   \
       Var(x)  Mul
              /   \
           Lit(2)  Neg
                     \
                    Lit(3)
```

```mermaid
flowchart TD
  A["Add"] --> V["Var: x"]
  A --> M["Mul"]
  M --> L2["Lit: 2"]
  M --> N["Neg"]
  N --> L3["Lit: 3"]
```

An AST is a **syntactic data structure**, not yet an evaluated result. Its value is determined only after selecting an **evaluation semantics**.

## 24. Java 17: Sum Type for an AST

We can model the AST using a `sealed interface` and variant records:

```java
sealed interface Expr
        permits Lit, Var, Add, Mul, Neg {}

record Lit(long value) implements Expr {}

record Var(String name) implements Expr {
    Var {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                "Blank variable name"
            );
        }
    }
}

record Add(Expr left, Expr right) implements Expr {
    Add {
        java.util.Objects.requireNonNull(left, "left");
        java.util.Objects.requireNonNull(right, "right");
    }
}

record Mul(Expr left, Expr right) implements Expr {
    Mul {
        java.util.Objects.requireNonNull(left, "left");
        java.util.Objects.requireNonNull(right, "right");
    }
}

record Neg(Expr inner) implements Expr {
    Neg {
        java.util.Objects.requireNonNull(inner, "inner");
    }
}
```

Building an expression:

```java
Expr expression = new Add(
    new Var("x"),
    new Mul(
        new Lit(2L),
        new Neg(new Lit(3L))
    )
);
```

### Benefits of the sum type

We avoid:

```java
class ExprBean {
    String kind;
    Long value;
    String variable;
    ExprBean left;
    ExprBean right;
}
```

with inconsistent field combinations. In an ADT, each constructor **carries the exact payload for its variant**. For example, `Lit` cannot "accidentally" hold both a variable and two operands.

### Limits of `sealed` in Java 17

`sealed` restricts direct subtypes allowed to implement/extend, yet **does not automatically grant exhaustive checks on `if` chains**. In Java 17 without preview flags, use `instanceof` patterns plus an explicit fallback branch for predictable code.

## 25. Evaluating an AST with an Explicit Environment

An expression containing `Var("x")` evaluates only when we know which number `x` maps to.

We define:

\[
eval : Expr\times Env\rightarrow Long
\]

where `Env` maps variable names to integers.

```java
static long eval(
        Expr expression,
        java.util.Map<String, Long> environment) {

    if (expression instanceof Lit literal) {
        return literal.value();
    }

    if (expression instanceof Var variable) {
        Long value = environment.get(variable.name());

        if (value == null) {
            throw new IllegalArgumentException(
                "Unknown variable: " + variable.name()
            );
        }

        return value;
    }

    if (expression instanceof Add add) {
        return Math.addExact(
            eval(add.left(), environment),
            eval(add.right(), environment)
        );
    }

    if (expression instanceof Mul multiply) {
        return Math.multiplyExact(
            eval(multiply.left(), environment),
            eval(multiply.right(), environment)
        );
    }

    if (expression instanceof Neg negation) {
        return Math.negateExact(
            eval(negation.inner(), environment)
        );
    }

    throw new IllegalStateException(
        "Unrecognized expression branch"
    );
}
```

Usage:

```java
long result = eval(
    expression,
    java.util.Map.of("x", 11L)
);

System.out.println(result); // 5
```

Because:

\[
11+2\times(-3)=5.
\]

### Why pass `Env` instead of reading globals?

If `eval` read a mutable `static Map<String,Long> currentEnv`, results would depend on hidden global state. Passing `Map` as an explicit argument makes the dependency **transparent**. When callers supply an immutable map like `Map.of`, the function behaves purely over stable values.

**Note:** accepting `Map<String,Long>` in the signature does not enforce immutability; if a mutable map is modified concurrently during evaluation, results become inconsistent. Boundary snapshots need stable read contracts and clear ownership.

## 26. Evaluation Failures Are Not Data-Type Errors

An AST can be **structurally valid** yet **fail to evaluate in a given environment**.

Example:

```java
Expr missing = new Add(
    new Var("y"),
    new Lit(1)
);
```

`missing` is a completely valid AST. Yet:

```java
eval(missing, java.util.Map.of("x", 10L));
```

must report `Unknown variable: y`.

Different failure kinds have distinct meanings:

| Error | Stage | Example |
| --- | --- | --- |
| Constructor violation | Model construction | `Add(null, right)` |
| Undeclared variable | Evaluation | `Var("y")` missing from `Env` |
| Arithmetic overflow | Evaluation | `Long.MAX_VALUE + 1` |
| Unsupported operation | Parser/type-checker/evaluator | Added a `Div` variant not yet handled |
| Overly deep tree | Execution | Stack overflow in recursive `eval` |
| External `Env` lookup failure | Boundary | DB/SDK failure fetching variables |

### Errors as values

An application reporting structured evaluation issues to users can define an outcome type:

```text
EvalResult =
    Success(long)
  | UnknownVariable(name)
  | ArithmeticOverflow(details)
```

In Java 17, this maps cleanly to `sealed interface` and records, enabling `Result`/`Either`-style error composition; note that wrapping results in a container **does not turn DB calls inside an evaluator into pure code**.

### Evaluation order and errors

In `Add`, Java evaluates arguments to `Math.addExact` **left to right**. If the left subtree throws, the right subtree is never evaluated. If callbacks or node evaluation perform side effects, evaluation order becomes observable.

## 27. Pretty-Printing ASTs: Syntax Structure vs. Display Formatting

To render an AST as text, traverse every branch:

```java
static String show(Expr expression) {
    if (expression instanceof Lit literal) {
        return Long.toString(literal.value());
    }

    if (expression instanceof Var variable) {
        return variable.name();
    }

    if (expression instanceof Add addition) {
        return "(" + show(addition.left())
            + " + " + show(addition.right()) + ")";
    }

    if (expression instanceof Mul multiply) {
        return "(" + show(multiply.left())
            + " * " + show(multiply.right()) + ")";
    }

    if (expression instanceof Neg negation) {
        return "(-" + show(negation.inner()) + ")";
    }

    throw new IllegalStateException("Unknown expression");
}
```

For Section 23's AST:

```text
(x + (2 * (-3)))
```

### Why parenthesize everything?

A sophisticated pretty-printer drops parentheses based on operator precedence and associativity. When teaching recursive types, **full parenthesization** makes AST structure unmistakable and prevents semantic ambiguity.

Example:

```text
Add(1, Mul(2, 3))  → (1 + (2 * 3))
Mul(Add(1, 2), 3)  → ((1 + 2) * 3)
```

These are two distinct trees even though both hold literals 1, 2, 3.

## 28. Traversing an AST to Collect Variables

A transformation **that does not evaluate the expression** is extracting the set of referenced variable names:

\[
vars(Lit(n))=\varnothing
\]

\[
vars(Var(x))=\{x\}
\]

\[
vars(Add(a,b))=vars(a)\cup vars(b)
\]

and similarly for `Mul`; `Neg` returns its inner child's variables.

```java
static java.util.Set<String> variables(Expr expr) {
    if (expr instanceof Lit) {
        return java.util.Set.of();
    }

    if (expr instanceof Var var) {
        return java.util.Set.of(var.name());
    }

    if (expr instanceof Neg neg) {
        return variables(neg.inner());
    }

    if (expr instanceof Add add) {
        return union(
            variables(add.left()),
            variables(add.right())
        );
    }

    if (expr instanceof Mul mul) {
        return union(
            variables(mul.left()),
            variables(mul.right())
        );
    }

    throw new IllegalStateException("Unknown expression");
}

static java.util.Set<String> union(
        java.util.Set<String> a,
        java.util.Set<String> b) {
    var set = new java.util.HashSet<>(a);
    set.addAll(b);
    return java.util.Set.copyOf(set);
}
```

`Set.copyOf` makes no iteration-order guarantee. It returns an unmodifiable Set; with immutable `String` elements, the resulting set is value-stable.

### Avoiding repeated intermediate set allocations

You can traverse into a **local** mutable `HashSet<String>` and freeze with `Set.copyOf` at the end. That uses internal local mutation without changing the AST or exposing mutable state to callers. For large ASTs, this cuts temporary allocations significantly, though stack safety still applies.

## 29. Simplifying ASTs: Structural Transformations

Because ASTs are **values**, you can build simplified ASTs from existing ones:

```text
Add(expr, Lit(0)) → expr
Add(Lit(0), expr) → expr

Mul(expr, Lit(1)) → expr
Mul(Lit(1), expr) → expr
```

Example:

```text
Add(Lit(0), Mul(Lit(1), Var("x")))
                |
                v
            Var("x")
```

This defines **simplify** recursively: simplify children first, then apply rules at the current node.

### Algebraic rules do not automatically preserve all error behaviors

In pure integer arithmetic over \(\mathbb Z\):

\[
0\times e=0.
\]

However, under a strict evaluator:

```java
new Mul(new Lit(0), new Var("missing"))
```

**fails with an unknown variable error**, because the evaluator evaluates both operands. Collapsing it directly to `Lit(0)` **silently hides the error**. Similarly, if `e` had side effects, dropping `e` alters observable behavior.

Therefore:

- `x + 0 → x` preserves errors here since `x` is still evaluated under checked integer arithmetic.
- `0 * e → 0` **does not** preserve error/effect semantics when `e` can fail.
- Constant folding could **shift overflow timing** from evaluation time to simplification time unless wrapped in a proper error type.
- Production optimizers must preserve equivalence under the **language's concrete operational semantics**, not merely abstract math identities.

## 30. Expression Fold: Interpreting and Transforming One Structure

`Expr` has five constructors, so a general fold accepts five handlers:

- `onLit : Long → R`;
- `onVar : Name → R`;
- `onAdd : (R,R) → R`;
- `onMul : (R,R) → R`;
- `onNeg : R → R`.

Diagram:

```text
              Expr
               |
               v
        Inspect constructor
           /    |    \
        Lit    Add    Neg    ...
         |      |      |
       onLit  onAdd   onNeg
              / \
        fold(left) fold(right)
               |
               v
               R
```

With `R=Long` and `onVar` reading `Env`, fold **evaluates the expression**.

With `R=String`, fold **pretty-prints the expression**.

With `R=Set<String>`, fold **collects variable names**.

With `R=Expr`, fold **builds a transformed AST** (e.g., simplification or variable renaming).

### One caveat to keep in mind

Standard eager fold evaluates all children before combining at the parent, whereas some semantics require **short-circuiting or custom evaluation order**. For instance, adding boolean `And`/`Or` may skip evaluating the right child. A naive eager fold doesn't capture lazy short-circuiting; use **thunks/lazy folds** or a dedicated evaluator with explicit control flow instead.

## 31. Generic Trees and ASTs Are Not Always Equivalent

Both are recursive types, yet key differences exist:

| Property | Generic binary tree | Expression AST |
| --- | --- | --- |
| Constructors | Typically `Empty` and `Node` | `Lit`, `Var`, `Add`, `Mul`, `Neg`, ... |
| Payload | Homogeneous `T` per node | Per-variant tailored payloads and meanings |
| Arity | Fixed 0 or 2 at `Node` | 0, 1, or 2 depending on operator |
| Semantics | Data container and traversal | Syntax and domain interpretation |
| Extra invariants | May be BST/balanced | May require type-checking and valid operators |
| Fold outcomes | Sum, size, height, map | Eval, pretty-print, vars, simplify, compile |
| Typical errors | Shape/cycle/stack | Missing variable, type error, overflow |
| Node sharing | Possible | Possible, sometimes DAG representation |
| Parser | Not necessarily needed | Usually parsed from text/tokens |

Do not force every AST into `Tree<Object>` and infer constructors from a `String kind`. Dedicated ADT variants express valid syntax clearly and let the compiler catch structural mistakes.

## 32. Recursive Types and Side-Effect Boundaries

An immutable AST does not automatically make operations on it pure. Purity depends on **processing behavior** and **passed inputs**.

```java
// Can be pure when expr is immutable,
// env is a stable snapshot, and no hidden effects occur.
long result = eval(expr, java.util.Map.of("x", 11L));
```

By contrast:

```java
// Sketch: queries DB every time Var is encountered.
// Not a pure evaluator over Expr alone.
long current = repository.lookupVariable(name);
```

The second snippet illustrates an I/O dependency, not a built-in Java SE method.

### Two-layer design

```mermaid
flowchart TD
  A["[R] Load expression / bindings"] --> B["[B] Validate + immutable snapshot"]
  B --> C["[V] Expr + Env"]
  C --> D["[P] eval / simplify / variables"]
  D --> E["[V] Evaluation result"]
  E --> F["[W] Persist / publish"]
  F --> G{"[C] Success / Conflict / Error"}
```

Capturing mutable database, config, or clock values into **stable value inputs** makes the pure core easy to reason about and test. Still, snapshots can go stale, so conditional writes require transactions, versions, and idempotency as needed.

### When the environment depends on real-time state

If a variable like `stock` must be checked at commit time, you cannot rely blindly on an old captured `Map`. Separate pure preliminary calculation from **dynamic precondition checks at the write boundary**. In-memory immutability **never replaces** external data consistency.

## 33. Java 17+ Lab: Three Recursive Types in One Program

In this lab, we define three recursive type families:

1. **`IntSeq`**: integer list, `Nil | Cons(head,tail)`.
2. **`IntTree`**: integer binary tree, `Empty | Branch(value,left,right)`.
3. **`Expr`**: expression AST, `Literal | Variable | Plus | Times | Negative`.

We use concrete `int`/`long` types in the lab so learners focus on **recursive structure** without distraction from Java generic type erasure and unchecked casts. The earlier `MiniList<T>` and `Tree<T>` examples show how to generalize them.

### Data contracts

- All recursive branches are strictly non-null.
- `IntSeq` and `IntTree` hold no mutable element objects since payloads are primitive `int`s.
- `Expr` holds no references to globals or mutable symbol tables.
- `map`, `filter`, and `replaceAt` return **new values** without mutating originals.
- Addition, multiplication, and negation on `long` use `Math.*Exact` to catch overflow.
- `eval` takes an explicit `Map<String,Long>`; tests supply immutable maps.
- `simplify` uses only rules preserving error semantics under the strict evaluator, avoiding unsafe `0 * e` folding.
- Recursive tree/AST operations in the lab are **not stack-safe for arbitrary depths**—an intentional trade-off to keep structural clarity front and center.

## 34. Complete `RecursiveTypesLab.java` Program

Save as `RecursiveTypesLab.java`, using Java 17 or newer:

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.function.IntPredicate;
import java.util.function.IntUnaryOperator;
import java.util.function.LongBinaryOperator;

public class RecursiveTypesLab {

    // ====== 1. Recursive List ======

    sealed interface IntSeq permits Nil, Cons {}

    record Nil() implements IntSeq {}

    record Cons(int head, IntSeq tail) implements IntSeq {
        Cons {
            Objects.requireNonNull(tail, "tail");
        }
    }

    static IntSeq of(int... source) {
        Objects.requireNonNull(source, "source");

        // Input array is never retained as state.
        IntSeq result = new Nil();

        for (int i = source.length - 1; i >= 0; i--) {
            result = new Cons(source[i], result);
        }

        return result;
    }

    static List<Integer> toJavaList(IntSeq source) {
        Objects.requireNonNull(source, "source");

        ArrayList<Integer> result = new ArrayList<>();
        IntSeq cursor = source;

        while (cursor instanceof Cons c) {
            result.add(c.head());
            cursor = c.tail();
        }

        if (!(cursor instanceof Nil)) {
            throw new IllegalStateException(
                "Unknown list branch"
            );
        }

        return List.copyOf(result);
    }

    static IntSeq reverse(IntSeq source) {
        Objects.requireNonNull(source, "source");

        IntSeq reversed = new Nil();
        IntSeq cursor = source;

        while (cursor instanceof Cons c) {
            reversed = new Cons(c.head(), reversed);
            cursor = c.tail();
        }

        if (!(cursor instanceof Nil)) {
            throw new IllegalStateException(
                "Unknown list branch"
            );
        }

        return reversed;
    }

    static IntSeq map(
            IntSeq source,
            IntUnaryOperator transform) {

        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(transform, "transform");

        IntSeq reversed = new Nil();
        IntSeq cursor = source;

        while (cursor instanceof Cons c) {
            reversed = new Cons(
                transform.applyAsInt(c.head()),
                reversed
            );
            cursor = c.tail();
        }

        // Prepended while scanning forward, so reverse once.
        return reverse(reversed);
    }

    static IntSeq filter(
            IntSeq source,
            IntPredicate condition) {

        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(condition, "condition");

        IntSeq reversed = new Nil();
        IntSeq cursor = source;

        while (cursor instanceof Cons c) {
            if (condition.test(c.head())) {
                reversed = new Cons(c.head(), reversed);
            }
            cursor = c.tail();
        }

        return reverse(reversed);
    }

    static long foldLeft(
            IntSeq source,
            long initial,
            LongBinaryOperator combine) {

        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(combine, "combine");

        long result = initial;
        IntSeq cursor = source;

        while (cursor instanceof Cons c) {
            result = combine.applyAsLong(
                result,
                c.head()
            );
            cursor = c.tail();
        }

        return result;
    }

    // ====== 2. Recursive Binary Tree ======

    sealed interface IntTree permits Empty, Branch {}

    record Empty() implements IntTree {}

    record Branch(
            int value,
            IntTree left,
            IntTree right) implements IntTree {

        Branch {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    static IntTree sampleTree() {
        return new Branch(
            10,
            new Branch(
                5, new Empty(), new Empty()
            ),
            new Branch(
                20,
                new Branch(
                    15, new Empty(), new Empty()
                ),
                new Branch(
                    30, new Empty(), new Empty()
                )
            )
        );
    }

    static int treeSize(IntTree tree) {
        Objects.requireNonNull(tree, "tree");

        if (tree instanceof Empty) {
            return 0;
        }

        if (tree instanceof Branch b) {
            return Math.addExact(
                1,
                Math.addExact(
                    treeSize(b.left()),
                    treeSize(b.right())
                )
            );
        }

        throw new IllegalStateException(
            "Unknown tree branch"
        );
    }

    static int treeHeight(IntTree tree) {
        Objects.requireNonNull(tree, "tree");

        if (tree instanceof Empty) {
            return 0;
        }

        if (tree instanceof Branch b) {
            return Math.addExact(
                1,
                Math.max(
                    treeHeight(b.left()),
                    treeHeight(b.right())
                )
            );
        }

        throw new IllegalStateException(
            "Unknown tree branch"
        );
    }

    private static void appendInOrder(
            IntTree tree,
            List<Integer> output) {

        if (tree instanceof Empty) {
            return;
        }

        if (tree instanceof Branch b) {
            appendInOrder(b.left(), output);
            output.add(b.value());
            appendInOrder(b.right(), output);
            return;
        }

        throw new IllegalStateException(
            "Unknown tree branch"
        );
    }

    static List<Integer> inOrder(IntTree tree) {
        Objects.requireNonNull(tree, "tree");

        ArrayList<Integer> output = new ArrayList<>();
        appendInOrder(tree, output);

        return List.copyOf(output);
    }

    // Path: "" = root, "L" = left child,
    // "RL" = left child of right child, etc.
    static IntTree replaceAt(
            IntTree tree,
            String path,
            int newValue) {

        Objects.requireNonNull(tree, "tree");
        Objects.requireNonNull(path, "path");

        return replaceAt(tree, path, 0, newValue);
    }

    private static IntTree replaceAt(
            IntTree tree,
            String path,
            int index,
            int newValue) {

        if (!(tree instanceof Branch b)) {
            throw new IllegalArgumentException(
                "Path does not name a node"
            );
        }

        if (index == path.length()) {
            return new Branch(
                newValue, b.left(), b.right()
            );
        }

        char direction = path.charAt(index);

        if (direction == 'L') {
            return new Branch(
                b.value(),
                replaceAt(
                    b.left(), path, index + 1, newValue
                ),
                b.right()
            );
        }

        if (direction == 'R') {
            return new Branch(
                b.value(),
                b.left(),
                replaceAt(
                    b.right(), path, index + 1, newValue
                )
            );
        }

        throw new IllegalArgumentException(
            "Only L and R are valid path characters"
        );
    }

    // ====== 3. Recursive Expression AST ======

    sealed interface Expr
            permits Literal, Variable, Plus, Times, Negative {}

    record Literal(long value) implements Expr {}

    record Variable(String name) implements Expr {
        Variable {
            name = Objects.requireNonNull(
                name, "name"
            ).strip();

            if (name.isEmpty()) {
                throw new IllegalArgumentException(
                    "Blank variable"
                );
            }
        }
    }

    record Plus(
            Expr left,
            Expr right) implements Expr {

        Plus {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    record Times(
            Expr left,
            Expr right) implements Expr {

        Times {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    record Negative(Expr inner) implements Expr {
        Negative {
            Objects.requireNonNull(inner, "inner");
        }
    }

    static long eval(
            Expr expression,
            Map<String, Long> environment) {

        Objects.requireNonNull(
            expression, "expression"
        );
        Objects.requireNonNull(
            environment, "environment"
        );

        if (expression instanceof Literal l) {
            return l.value();
        }

        if (expression instanceof Variable v) {
            Long value = environment.get(v.name());

            if (value == null) {
                throw new IllegalArgumentException(
                    "Unknown variable: " + v.name()
                );
            }

            return value;
        }

        if (expression instanceof Plus a) {
            return Math.addExact(
                eval(a.left(), environment),
                eval(a.right(), environment)
            );
        }

        if (expression instanceof Times m) {
            return Math.multiplyExact(
                eval(m.left(), environment),
                eval(m.right(), environment)
            );
        }

        if (expression instanceof Negative n) {
            return Math.negateExact(
                eval(n.inner(), environment)
            );
        }

        throw new IllegalStateException(
            "Unknown expression branch"
        );
    }

    static String show(Expr expression) {
        Objects.requireNonNull(
            expression, "expression"
        );

        if (expression instanceof Literal l) {
            return Long.toString(l.value());
        }

        if (expression instanceof Variable v) {
            return v.name();
        }

        if (expression instanceof Plus a) {
            return "(" + show(a.left())
                + " + " + show(a.right()) + ")";
        }

        if (expression instanceof Times m) {
            return "(" + show(m.left())
                + " * " + show(m.right()) + ")";
        }

        if (expression instanceof Negative n) {
            return "(-" + show(n.inner()) + ")";
        }

        throw new IllegalStateException(
            "Unknown expression branch"
        );
    }

    private static void collectVariables(
            Expr expression,
            Set<String> result) {

        if (expression instanceof Literal) {
            return;
        }

        if (expression instanceof Variable v) {
            result.add(v.name());
            return;
        }

        if (expression instanceof Plus a) {
            collectVariables(a.left(), result);
            collectVariables(a.right(), result);
            return;
        }

        if (expression instanceof Times m) {
            collectVariables(m.left(), result);
            collectVariables(m.right(), result);
            return;
        }

        if (expression instanceof Negative n) {
            collectVariables(n.inner(), result);
            return;
        }

        throw new IllegalStateException(
            "Unknown expression branch"
        );
    }

    static Set<String> variables(Expr expression) {
        Objects.requireNonNull(
            expression, "expression"
        );

        HashSet<String> result = new HashSet<>();
        collectVariables(expression, result);

        return Set.copyOf(result);
    }

    // Only rules that never skip evaluating a child
    // expression that might fail.
    static Expr simplify(Expr expression) {
        Objects.requireNonNull(
            expression, "expression"
        );

        if (expression instanceof Literal
                || expression instanceof Variable) {
            return expression;
        }

        if (expression instanceof Negative n) {
            return new Negative(simplify(n.inner()));
        }

        if (expression instanceof Plus a) {
            Expr left = simplify(a.left());
            Expr right = simplify(a.right());

            if (left instanceof Literal l
                    && l.value() == 0L) {
                return right;
            }

            if (right instanceof Literal r
                    && r.value() == 0L) {
                return left;
            }

            return new Plus(left, right);
        }

        if (expression instanceof Times m) {
            Expr left = simplify(m.left());
            Expr right = simplify(m.right());

            if (left instanceof Literal l
                    && l.value() == 1L) {
                return right;
            }

            if (right instanceof Literal r
                    && r.value() == 1L) {
                return left;
            }

            // Do not fold 0 * e to 0 because e might throw
            // when evaluated.
            return new Times(left, right);
        }

        throw new IllegalStateException(
            "Unknown expression branch"
        );
    }

    static Expr sampleExpression() {
        // x + 2 * (-3)
        return new Plus(
            new Variable("x"),
            new Times(
                new Literal(2L),
                new Negative(new Literal(3L))
            )
        );
    }

    public static void main(String[] args) {
        // Recursive List: preserve old list and create new ones.
        IntSeq seq = of(1, 2, 3, 4);
        IntSeq doubled = map(
            seq, n -> Math.multiplyExact(n, 2)
        );
        IntSeq even = filter(
            seq, n -> n % 2 == 0
        );

        System.out.println(toJavaList(seq));
        // [1, 2, 3, 4]

        System.out.println(toJavaList(doubled));
        // [2, 4, 6, 8]

        System.out.println(toJavaList(even));
        // [2, 4]

        System.out.println(
            foldLeft(seq, 0L, Math::addExact)
        ); // 10

        // Recursive Tree: path copying.
        IntTree originalTree = sampleTree();
        IntTree changedTree = replaceAt(
            originalTree, "RL", 16
        );

        System.out.println(treeSize(originalTree));
        // 5

        System.out.println(treeHeight(originalTree));
        // 3

        System.out.println(inOrder(originalTree));
        // [5, 10, 15, 20, 30]

        System.out.println(inOrder(changedTree));
        // [5, 10, 16, 20, 30]

        // Recursive AST: evaluate, show, simplify.
        Expr expr = sampleExpression();
        Map<String, Long> env = Map.of("x", 11L);

        System.out.println(show(expr));
        // (x + (2 * (-3)))

        System.out.println(eval(expr, env));
        // 5

        System.out.println(
            variables(expr).equals(Set.of("x"))
        ); // true

        Expr redundant = new Plus(
            new Literal(0L),
            new Times(
                new Literal(1L),
                new Variable("x")
            )
        );

        Expr reduced = simplify(redundant);

        System.out.println(show(reduced));
        // x

        System.out.println(eval(reduced, env));
        // 11

        System.out.println(show(redundant));
        // (0 + (1 * x))
    }
}
```

### Notable Highlights

- `IntSeq` uses `Cons` and `Nil`, while `map`/`filter` iterate cleanly to avoid holding long call stacks.
- `map` uses a local reversed accumulator followed by one `reverse` to preserve element order.
- `foldLeft` accepts combining behavior via `LongBinaryOperator`, computing varied outcomes over the same data.
- `IntTree` illustrates **two recursive branches** without assuming the tree is a BST.
- `replaceAt` allocates nodes along the path, sharing unchanged branches, and rejects invalid paths.
- `Expr` defines constructors of varying arity, dispatched via Java 17 `instanceof` patterns.
- `eval` reads only the **passed** `environment`; with an immutable `Map`, there are no hidden configuration reads.
- `variables` accumulates in a local `HashSet`, returning an unmodifiable `Set.copyOf` view.
- `simplify` eliminates additive identity 0 and multiplicative identity 1 while preserving child error paths.
- `Math.addExact`, `multiplyExact`, and `negateExact` turn overflow into explicit errors.

### Program Scope

This is a **hands-on exercise for modeling and processing recursive types**, not a full parser, production interpreter, or optimized persistent collection library. Very deep trees/ASTs can still overflow the stack in `eval`, `show`, `simplify`, `treeSize`, or `replaceAt`. Although the sample `env` map is immutable, taking the `Map` interface does not statically enforce immutability.

## 35. Expected Output and How Immutability Is Verified

From `main`:

| Section | Call | Output |
| --- | --- | --- |
| Original list | `toJavaList(seq)` | `[1, 2, 3, 4]` |
| Mapped double | `toJavaList(doubled)` | `[2, 4, 6, 8]` |
| Filter evens | `toJavaList(even)` | `[2, 4]` |
| Fold sum | `foldLeft(seq,0,addExact)` | `10` |
| Tree size | `treeSize(originalTree)` | `5` |
| Tree height | `treeHeight(originalTree)` | `3` |
| Original inorder | `inOrder(originalTree)` | `[5, 10, 15, 20, 30]` |
| Updated inorder | `inOrder(changedTree)` | `[5, 10, 16, 20, 30]` |
| Print Expr | `show(expr)` | `(x + (2 * (-3)))` |
| Evaluate | `eval(expr, Map.of("x",11L))` | `5` |
| Variable set | `variables(expr).equals(Set.of("x"))` | `true` |
| Print simplified Expr | `show(reduced)` | `x` |
| Evaluate simplified | `eval(reduced,env)` | `11` |

### Old vs. new versions

`replaceAt(originalTree,"RL",16)` calls no setters. It allocates:

- A new root;
- A new right child;
- A new leaf `16`.

It safely shares:

- Node `5` and its `Empty` leaves;
- Node `30` and its `Empty` leaves.

Sharing is safe here because nodes store only primitive `int`s and immutable `IntTree` references.

### Original `IntSeq`

`map` and `filter` return new `IntSeq` values without touching `seq`. These are value transformations, not mutations of caller collections.

### Original `Expr`

`simplify(redundant)` does not mutate operands inside `redundant`; it constructs a separate `Expr`. Calling `show(redundant)` afterward still shows the original `+` and `*` nodes.

## 36. JUnit 5: Testing Models and Base Cases

JUnit 5 requires external dependencies beyond Java SE. `RecursiveTypesLabTest.java` below assumes the same package as `RecursiveTypesLab`.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class RecursiveTypesLabTest {

    @Test
    void emptyListIsTheBaseCase() {
        var empty = new RecursiveTypesLab.Nil();

        assertEquals(List.of(),
            RecursiveTypesLab.toJavaList(empty));
        assertEquals(0L,
            RecursiveTypesLab.foldLeft(
                empty, 0L, Math::addExact
            ));
    }

    @Test
    void mapAndFilterKeepTheOriginalList() {
        var input = RecursiveTypesLab.of(1, 2, 3, 4);

        var doubled = RecursiveTypesLab.map(
            input, n -> Math.multiplyExact(n, 2)
        );
        var even = RecursiveTypesLab.filter(
            input, n -> n % 2 == 0
        );

        assertEquals(
            List.of(1, 2, 3, 4),
            RecursiveTypesLab.toJavaList(input)
        );
        assertEquals(
            List.of(2, 4, 6, 8),
            RecursiveTypesLab.toJavaList(doubled)
        );
        assertEquals(
            List.of(2, 4),
            RecursiveTypesLab.toJavaList(even)
        );
    }

    @Test
    void reversingTwiceRestoresTheSameValues() {
        var input = RecursiveTypesLab.of(3, 1, 4);

        var twice = RecursiveTypesLab.reverse(
            RecursiveTypesLab.reverse(input)
        );

        assertEquals(
            RecursiveTypesLab.toJavaList(input),
            RecursiveTypesLab.toJavaList(twice)
        );
    }

    @Test
    void treeBaseCaseHasZeroSizeAndHeight() {
        var empty = new RecursiveTypesLab.Empty();

        assertEquals(
            0, RecursiveTypesLab.treeSize(empty)
        );
        assertEquals(
            0, RecursiveTypesLab.treeHeight(empty)
        );
        assertEquals(
            List.of(), RecursiveTypesLab.inOrder(empty)
        );
    }

    @Test
    void updatingTreePathKeepsOldTree() {
        var before = RecursiveTypesLab.sampleTree();
        var after = RecursiveTypesLab.replaceAt(
            before, "RL", 16
        );

        assertEquals(
            List.of(5, 10, 15, 20, 30),
            RecursiveTypesLab.inOrder(before)
        );
        assertEquals(
            List.of(5, 10, 16, 20, 30),
            RecursiveTypesLab.inOrder(after)
        );
        assertEquals(5, RecursiveTypesLab.treeSize(after));
    }

    @Test
    void invalidPathIsRejected() {
        var tree = RecursiveTypesLab.sampleTree();

        assertThrows(
            IllegalArgumentException.class,
            () -> RecursiveTypesLab.replaceAt(
                tree, "LR", 99
            )
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> RecursiveTypesLab.replaceAt(
                tree, "LX", 99
            )
        );
    }

    @Test
    void expressionUsesExplicitEnvironment() {
        var expr =
            RecursiveTypesLab.sampleExpression();
        var env = Map.of("x", 11L);

        assertEquals(5L,
            RecursiveTypesLab.eval(expr, env));
        assertEquals(Set.of("x"),
            RecursiveTypesLab.variables(expr));
        assertEquals(
            "(x + (2 * (-3)))",
            RecursiveTypesLab.show(expr)
        );
    }

    @Test
    void missingVariableIsNotSilentlyTreatedAsZero() {
        var expr = new RecursiveTypesLab.Variable("y");

        assertThrows(
            IllegalArgumentException.class,
            () -> RecursiveTypesLab.eval(
                expr, Map.of("x", 1L)
            )
        );
    }

    @Test
    void checkedArithmeticRejectsOverflow() {
        var expr = new RecursiveTypesLab.Plus(
            new RecursiveTypesLab.Literal(
                Long.MAX_VALUE
            ),
            new RecursiveTypesLab.Literal(1L)
        );

        assertThrows(
            ArithmeticException.class,
            () -> RecursiveTypesLab.eval(
                expr, Map.of()
            )
        );
    }

    @Test
    void simplifyPreservesValueAndOldStructure() {
        var original = new RecursiveTypesLab.Plus(
            new RecursiveTypesLab.Literal(0L),
            new RecursiveTypesLab.Times(
                new RecursiveTypesLab.Literal(1L),
                new RecursiveTypesLab.Variable("x")
            )
        );

        var reduced =
            RecursiveTypesLab.simplify(original);

        assertEquals("x",
            RecursiveTypesLab.show(reduced));
        assertEquals(
            "(0 + (1 * x))",
            RecursiveTypesLab.show(original)
        );
        assertEquals(
            RecursiveTypesLab.eval(
                original, Map.of("x", 8L)
            ),
            RecursiveTypesLab.eval(
                reduced, Map.of("x", 8L)
            )
        );
    }

    @Test
    void multiplyZeroDoesNotHideMissingVariable() {
        var expr = new RecursiveTypesLab.Times(
            new RecursiveTypesLab.Literal(0L),
            new RecursiveTypesLab.Variable("missing")
        );

        var reduced = RecursiveTypesLab.simplify(expr);

        assertThrows(
            IllegalArgumentException.class,
            () -> RecursiveTypesLab.eval(
                expr, Map.of()
            )
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> RecursiveTypesLab.eval(
                reduced, Map.of()
            )
        );
    }
}
```

### Distinct failure categories to separate

- **Constructor error:** null child or blank variable name.
- **Evaluation error:** variable absent from `Env`.
- **Arithmetic error:** result outside `long` bounds.
- **Traversal error:** tree path does not exist.
- **Resource limitation:** deeply nested structures exhausting recursion stack.

These tests cover contracts for **common cases**, without proving every arbitrary AST or graph is safe. In particular, consistency against live databases or lazy external sources belongs to boundary integration tests, not the in-memory value model.

## 37. Property-Based Testing and Recursive Structure Laws

Beyond concrete examples, we can test universal laws over valid domain inputs:

### List: map identity

\[
map(id,xs)=xs.
\]

### List: map composition

\[
map(g,map(f,xs))=map(g\circ f,xs).
\]

### List: reverse involution

\[
reverse(reverse(xs))=xs.
\]

### List: filter never grows length

\[
length(filter(p,xs))\le length(xs).
\]

### Tree: size invariant under value replacement

\[
size(replaceAt(t,p,v))=size(t)
\]

where `p` names an existing node path.

### Tree: double mirror

\[
mirror(mirror(t))=t.
\]

### Expr: pretty-printing is not evaluation

`show(expr)` returns syntactic text. Never treat `show` as evidence that `expr` evaluates without error in every `Env`.

### Expr: simplification preserves value on defined domains

\[
eval(simplify(e),env)=eval(e,env)
\]

provided simplification rules match **error and overflow semantics** on valid inputs. Whenever subexpressions may fail, properties should verify **identical success or matching failure kind**, rather than filtering only numeric outcomes.

### Generating bounded random structures

Use depth-bounded inductive generators:

```text
genExpr(depth = 0):
    Lit(random)
    | Var(name)

genExpr(depth > 0):
    Lit
    | Var
    | Add(genExpr(depth-1), genExpr(depth-1))
    | Mul(genExpr(depth-1), genExpr(depth-1))
    | Neg(genExpr(depth-1))
```

This is generator **pseudocode**, not complete Java SE code. Depth bounds keep tests finite and avoid huge ASTs or unrelated stack overflows.

To test `long` laws free of overflow, bound generated numbers to safe sub-ranges or lift outcomes and arithmetic errors into a comparable `Result` type. Finite property trials remain empirical checks, not formal proofs over all values.

## 38. Depth, Stack Safety, and Large Data Processing

An elegant recursive definition **does not guarantee** a recursive Java implementation will run safely across millions of nodes.

### Baseline costs

| Operation | Structure | Typical time | Extra call stack |
| --- | --- | --- | --- |
| Recursive `length` | \(n\)-element cons-list | \(O(n)\) | \(O(n)\) |
| `while` `length` | Cons-list | \(O(n)\) | \(O(1)\) |
| `map` via reversed builder | Cons-list | \(O(n)\) | \(O(1)\), allocates \(O(n)\) nodes |
| `filter` via reversed builder | Cons-list | \(O(n)\) | \(O(1)\), allocates kept nodes |
| `treeSize` | \(n\)-node tree | \(O(n)\) | \(O(h)\) |
| `treeHeight` | \(n\)-node tree | \(O(n)\) | \(O(h)\) |
| `inOrder` with builder | \(n\)-node tree | \(O(n)\) | \(O(h)\) plus \(O(n)\) output |
| `replaceAt` with path | Tree, path length \(h_p\) | \(O(h_p)\) | \(O(h_p)\), allocates \(O(h_p)\) nodes |
| `eval` | \(n\)-node AST | Typically \(O(n)\) | \(O(h)\) |
| Naive string-concat `show` | \(n\)-node AST | Can degrade past \(O(n)\) | \(O(h)\) plus output strings |

In the table, \(h\) is tree height and \(h_p\) is path depth.

**Note:** naive `show` concatenating strings at each node copies substring contents repeatedly, degrading toward \(O(n^2)\) on skewed trees. A local `StringBuilder` threaded through traversal eliminates repeated string copies.

### Handling deep structures

1. **Loops and local cursors** for single-branch lists.
2. **Explicit `Deque` stacks** for trees/ASTs instead of relying on JVM call frames.
3. **Depth limits at parsers/inputs**, especially from untrusted sources.
4. **Chunking** over large collections.
5. **Trampolines/thunks** when framework-level recursion control is needed, trading off allocations and complexity.
6. **Persistent data structures** tuned to workload (e.g., wide-branching tries instead of singly linked Cons lists for random access).

### Java does not guarantee tail-call optimization

Even when the recursive call sits in tail position:

```java
static long sumTail(IntList list, long acc) {
    if (list instanceof EmptyInt) {
        return acc;
    }

    LinkInt node = (LinkInt) list;

    return sumTail(
        node.tail(),
        Math.addExact(acc, node.head())
    );
}
```

this method **can still throw `StackOverflowError`** on long lists in the JVM. Rewriting as a `while` loop is usually the simplest fix.

## 39. Immutability Design and Ownership of Recursive Values

A `record` holding `final` child references **does not automatically ensure** deep immutability across the entire graph.

### Dangerous example

```java
final class MutableToken {
    String text;
    MutableToken(String text) {
        this.text = text;
    }
}

record TokenTree(
    MutableToken value,
    java.util.List<TokenTree> children) {

    TokenTree {
        children = java.util.List.copyOf(children);
    }
}
```

Although `children` is unmodifiable through the resulting List API, `value` remains a mutable `MutableToken`.

```java
MutableToken token = new MutableToken("original");
TokenTree tree = new TokenTree(
    token,
    java.util.List.of()
);

token.text = "changed";

System.out.println(tree.value().text); // changed
```

### Value-oriented alternative

```java
record TokenValue(String text) {
    TokenValue {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Blank token");
        }
    }
}

record ValueTree(
    TokenValue value,
    java.util.List<ValueTree> children) {

    ValueTree {
        java.util.Objects.requireNonNull(value);
        children = java.util.List.copyOf(children);
    }
}
```

Since child nodes are `ValueTree`s and payloads are contractually immutable `TokenValue`s, unchanged subtrees can be shared across versions without hidden mutation.

### Snapshotting mutable sources consistently

If building a `ValueTree` from a DOM, ORM entity, or SDK bean currently being modified by another writer, the mapper could read fields at **inconsistent points in time**. Once built, the resulting tree is immutable yet captures a chimeric snapshot that never existed atomically. Transactions, coordinated locks, or snapshot APIs are needed at boundaries.

### Caching and equality

Record `equals`/`hashCode` recurses over component fields and child record nodes. On very deep structures or cyclic designs, equality/printing can become expensive or non-terminating. Never assume `record` makes tree equality \(O(1)\).

## 40. Common Misconceptions and Design Pitfalls

| Misconception / mistake | Consequence | Fix |
| --- | --- | --- |
| "Recursive types require recursive functions." | Stack overflows on JVM | Use loops or explicit stacks |
| "Finite lists work without a base case." | No termination point in inductive models | Define `Nil`/`Empty`/`Literal` |
| "Represent `Nil` as `null` everywhere." | Confuses valid emptiness with bugs | Explicit `Nil` variant |
| "`sealed` guarantees every `if` chain is exhaustive." | Variants missed when schema evolves | Fallbacks, tests, or language exhaustiveness |
| "`record` means deeply immutable." | Payloads can hold mutable beans | Deep domain snapshotting |
| "`List.copyOf` deep-clones elements." | Element aliases survive | Convert mutable items to values |
| "Cons-lists match `ArrayList` with `O(1)` indexing." | Indexing k walks k nodes | Pick the right structure |
| "Appending to an immutable cons-list is `O(1)`." | Must rebuild prefix | Prepend `O(1)`, append typically `O(n)` |
| "`map` preserving shape preserves BST invariants." | Mapped values can violate ordering | Check invariants on transformations |
| "Left and right branches always have distinct identities." | DAGs can alias children | Separate occurrences from object identity |
| "`size` always counts distinct objects." | Aliased DAGs change counts | Define counting semantics explicitly |
| "Inorder traversal on any binary tree is sorted." | True only for valid BSTs | Separate Tree ADT from BST invariant |
| "ASTs are precomputed numeric values." | ASTs capture syntax only | `eval` requires `Env` and semantics |
| "Missing `Var` defaults to 0." | Masks undeclared-variable bugs | Explicit error or `Result` |
| "Simplifying `0 * e` is always safe." | Can drop failures or side effects in `e` | Respect strict evaluation semantics |
| "`map`/reduce guarantees pure callbacks." | Lambdas may do I/O or mutate state | Audit callbacks |
| "Functor laws hold even with stateful callbacks." | Composed vs. chained paths differ in effect trace | Assume purity explicitly |
| "Adding a node updates the database." | Value models have no I/O | Shell persists with versions/transactions |
| "Immutability keeps snapshots fresh." | Snapshots go stale | Check versions on write |
| "Folding always requires category-theory libraries." | Unnecessary abstraction overhead | Start from constructors + base case |
| "`show` on large ASTs is always `O(n)`." | Repeated String concatenation degrades toward `O(n²)` | Use `StringBuilder` / explicit traversal |
| "Java 17 has standard sealed pattern `switch`." | Pattern `switch` is preview in Java 17 | Use `instanceof` patterns |
| "Tail recursion is stack-safe on JVM." | JVM gives no TCO guarantee | Rewrite as a loop |
| "Hash/equality on record trees is `O(1)`." | Traverses full structure | Guard size and cycles |

## 41. Practice Exercises

### Exercise 1 — Identifying type recursion

In `Cons<T>(head:T,tail:List<T>)`, which component makes the type recursive? Must you call a recursive function to construct a `Cons`?

### Exercise 2 — Base case

Given `OnlyNode = Node(OnlyNode)` with no base constructor, why is building a finite value inductively impossible?

### Exercise 3 — Sums and products

In \(List(A)=1+A\times List(A)\), explain what \(+\) and \(\times\) denote.

### Exercise 4 — Three-element list

Write the cons-list containing `4, 5, 6` in order, terminated by `Nil`.

### Exercise 5 — Length

Compute `length(Cons(4,Cons(5,Nil)))` by hand. Write both recursive and iterative versions.

### Exercise 6 — Map identity

If `map(id,[1,2,3])` allocates a new list, why does the Functor identity law say the output equals the input?

### Exercise 7 — Filter and side effects

If a predicate prints logs, why can two `filter` implementations differing in recursion order produce different log output despite identical return values?

### Exercise 8 — `foldLeft` vs. `foldRight`

On `[1,2,3]` with subtraction, compute `foldLeft(0,subtract)` and `foldRight(0,subtract)`.

### Exercise 9 — `reverse`

Explain how to reverse a list using an accumulator without mutating existing nodes.

### Exercise 10 — `append`

Why must appending to the end of an immutable cons-list copy the prefix while prepending takes \(O(1)\)?

### Exercise 11 — Size and height

Given `Node(10,Node(5,Empty,Empty),Empty)`, calculate size and height with `height(Empty)=0`.

### Exercise 12 — Three traversal orders

For a tree with root 10, left child 5, and right child 20, list preorder, inorder, and postorder sequences.

### Exercise 13 — BSTs

If you apply `mapTree(x -> -x)` to an integer BST, does the resulting tree remain a valid BST under standard numeric order?

### Exercise 14 — Path copying

In the lab's sample tree, updating path `"RL"` from 15 to 16 requires allocating which nodes, and which subtrees can be shared?

### Exercise 15 — DAGs

`Node(10,child,child)` holds two references to the same `child`. Does occurrence-based `size` match the count of distinct objects?

### Exercise 16 — ASTs

Sketch the AST structure of `x + 2 * (-3)` and identify nodes with 0, 1, and 2 children.

### Exercise 17 — Evaluation environment

With `x=11`, what is `x + 2*(-3)`? If `Env` lacks `x`, what should happen?

### Exercise 18 — Overflow

Why does `eval(Plus(Literal(Long.MAX_VALUE),Literal(1)))` need an arithmetic error policy?

### Exercise 19 — Simplification

Why is `Add(0,e)→e` sound while `Mul(0,e)→0` can break error semantics in a strict evaluator?

### Exercise 20 — Variables

Write a function returning `Set<String>` of variables occurring in an `Expr`. Does the AST need to be modified?

### Exercise 21 — Cycles

If mutable nodes are wired into a cycle, what happens when calling recursive `treeSize` without a `visited` set?

### Exercise 22 — Java 17

Why does this guide use `instanceof` patterns instead of exhaustive `switch` patterns on sealed hierarchies for default Java 17 builds?

### Exercise 23 — Performance

If you must traverse a 100,000-node deep tree, what replaces direct recursion?

### Exercise 24 — Equality

Two record trees have identical node values and shapes constructed from separate objects. Should you use `==` or `equals` for value equivalence?

### Exercise 25 — Purity

An AST evaluator queries a DB on each `Var`. Even though `Expr` is immutable, is the evaluator pure? How would you redesign it?

### Exercise 26 — Extending the ADT

If adding `Divide(left,right)`, which operations across the system must be reviewed, including division by zero?

## 42. Exercise Solutions

**Exercise 1.** The `tail:List<T>` field makes `List` reference itself structurally. Constructing `Cons` only requires an existing tail such as `Nil`—no recursive **function call** is needed.

**Exercise 2.** Every constructor needs an existing `OnlyNode` value, leaving no starting point to build a finite value inductively. Lazy/coinductive structures or cyclic references are different models, not automatic solutions for finite inductive ADTs.

**Exercise 3.** \(+\) denotes **variant choice** between `Nil` and `Cons`. \(\times\) means `Cons` pairs an `A` together with a `List(A)`. `1` denotes a unit variant carrying no payload.

**Exercise 4.** `Cons(4,Cons(5,Cons(6,Nil)))`. In the Java lab: `of(4,5,6)`.

**Exercise 5.** Length 2. Recursive: `length(Nil)=0; length(Cons(_,tail))=1+length(tail)`. Iterative: loop `while(cursor instanceof Cons)`, incrementing a counter and advancing to `tail`.

**Exercise 6.** Functor laws compare **structural value equality**, not object identity. Every element keeps its value and order; newly created nodes equal old nodes via `equals`.

**Exercise 7.** Effectful predicates execute in opposite orders when checking head first vs. tail first. Filter laws assume pure predicates, so identical return values do not imply identical log traces.

**Exercise 8.** `foldLeft(0,subtract)` = \(((0-1)-2)-3=-6\). `foldRight(0,subtract)` = \(1-(2-(3-0))=2\).

**Exercise 9.** Start with `acc = Nil`; walk each head and allocate `Cons(head,acc)`, reassigning local variable `acc`. Old nodes stay unchanged while order reverses.

**Exercise 10.** Prepending just constructs `Cons(newHead,oldList)`; appending must recreate prefix nodes so the final prefix node links to the suffix without mutating existing nodes.

**Exercise 11.** Size 2 (nodes 10 and 5). Height 2 where `Empty=0` and leaf = 1.

**Exercise 12.** Preorder `[10,5,20]`; inorder `[5,10,20]`; postorder `[5,20,10]`.

**Exercise 13.** Not necessarily. Negation reverses numeric ordering; you must rebuild the BST or apply order-preserving transformations per invariant.

**Exercise 14.** Allocate new leaf `16`, new node `20`, and new root `10`. Node `5`, node `30`, and unchanged `Empty` leaves are shared because nodes are immutable.

**Exercise 15.** They differ. Occurrence-based size: root + left child + right child = 3. Distinct object identity count: root and child = 2 objects.

**Exercise 16.** `Add(Var("x"),Mul(Lit(2),Neg(Lit(3))))`. `Var`/`Lit` have 0 children, `Neg` has 1, and `Add`/`Mul` have 2.

**Exercise 17.** \(11 + 2\times(-3)=5\). If `Env` lacks `x`, throw/return an explicit `UnknownVariable` error rather than defaulting to `0`.

**Exercise 18.** The sum overflows `long`, where ordinary `+` wraps silently. `Math.addExact` throws `ArithmeticException` to signal failure cleanly.

**Exercise 19.** `Add(0,e)` still evaluates `e`, and adding 0 introduces no new overflow if `e` evaluates to a valid `long`. Under strict evaluation, `Mul(0,e)` must still evaluate `e`; dropping `e` could erase missing-variable or overflow errors inside `e`.

**Exercise 20.** Traverse constructors: `Lit` returns empty, `Var` returns its name, `Add`/`Mul` union child sets, `Neg` returns its inner set. Do not modify the AST; you can populate a local Set builder and freeze it.

**Exercise 21.** Traversal loops around the cycle until stack overflow or infinite non-termination. General graphs need `visited` sets and cycle rules.

**Exercise 22.** `instanceof` pattern matching is finalized in Java 17; pattern matching for `switch` is still preview and requires preview flags unsuitable for default examples.

**Exercise 23.** Use an explicit `Deque` stack, iterative DFS/BFS, or depth-bounded/chunked processing. For complex folds, store traversal frames on an explicit stack to combine results bottom-up.

**Exercise 24.** Use `equals` to compare record tree structure and values, not `==` reference identity.

**Exercise 25.** No. A DB is stateful I/O. Have the shell load required variables into an `Env` snapshot first, then run pure `eval(expr,env)` with appropriate consistency policies on read and commit.

**Exercise 26.** Update the AST sealed hierarchy, evaluator, pretty-printer, variable collector, simplifier, type checker, parser, tests/generators, and error rules. Division by zero needs an explicit policy (domain error or `Result`), and integer edge cases like `Long.MIN_VALUE / -1` must align with arithmetic rules.

## 43. Summary

**Recursive types** express data structures containing smaller instances of themselves: lists are **`Nil` or `Cons(head,tail)`**; binary trees are **`Empty` or `Node(value,left,right)`**; expressions alternate among **literals, variables, and operators over subexpressions**. **Base cases** provide termination, while **recursive cases** build arbitrarily sized structures inductively.

In Java 17, `sealed interface` paired with `record` models ADT variants cleanly, while keeping **type erasure**, shallow immutability, branch coverage, and `instanceof` pattern matching in mind. Recursion neatly implements `length`, `size`, `height`, `eval`, or `show`, while **loops and explicit stacks** handle deep structures safely. **Recursive types do not require recursive algorithms**, especially on a JVM without guaranteed tail-call optimization.

`map` preserves shape, `filter` drops elements, and `fold` reduces each constructor with an algebra. Functor laws and algebraic identities support equational reasoning **when callbacks are pure**; I/O or mutable state inside lambdas breaks trace equivalence. Immutable trees also enable **path copying** and **structural sharing**, provided shared subtrees are genuinely immutable by contract.

For ASTs, keep **syntax** (`Expr`) separate from **semantics** (`eval` given `Env`). A structurally valid AST can still fail due to missing variables or overflow. Optimizations and simplifications must preserve **error semantics and evaluation timing**—never blindly apply \(0\times e=0\) under strict evaluation if `e` may fail.

**Closing rule of thumb:** whenever modeling a recursive type, ask: **"What are the valid constructors? Where is the base case? How does each step reduce the structure? Is processing pure or effectful? Is depth small enough for JVM recursion?"**. Answering these five questions yields list, tree, and expression models that are **clear, verifiable, and easy to evolve** in functional design.
