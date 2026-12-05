# Partially ordered sets (posets) and Hasse diagrams

In many problems, we need to compare objects by a criterion, yet not every pair can always be compared. For example, one permission set may contain another; one positive integer may be a divisor of another; one task may have to finish before another. These relations create a **partial order**: some pairs are comparable, some pairs are incomparable, yet the relation still follows consistent rules.

A set accompanied by a partial order is called a **partially ordered set** (abbreviated as poset). For finite sets, a **Hasse diagram** is a visual way to represent the essential order relations without drawing every relation inferred from transitivity.

This lesson belongs to the **Orders and Lattices** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The content focuses on the definition of partial orders, distinguishing partial orders from total orders, covering relations, how to construct and read Hasse diagrams, and applications in set structures and dependency scheduling.

After this lesson, you can:

- Check whether a relation is a partial order.
- Distinguish two comparable elements from two incomparable elements.
- Identify least/greatest elements, minimal/maximal elements, and bounds.
- Determine the covering relation and construct a Hasse diagram for a finite poset.
- Read order relations from a Hasse diagram without confusing direct edges with order relations in general.
- Use posets and Hasse diagrams to model set inclusion, divisibility, and task dependencies.

## 1. Partial order relations

Given a set X and a binary relation `≤` on X. The relation `≤` is a **partial order** if it satisfies the following three properties:

1. **Reflexivity:** every element is related to itself.

\[
\forall x\in X,\quad x\le x.
\]

2. **Antisymmetry:** if x precedes y and y precedes x, then the two elements must be equal.

\[
\forall x,y\in X,\quad
(x\le y\land y\le x)\Rightarrow x=y.
\]

3. **Transitivity:** if x precedes y and y precedes z, then x precedes z.

\[
\forall x,y,z\in X,\quad
(x\le y\land y\le z)\Rightarrow x\le z.
\]

A pair `(X,≤)` satisfying the three properties above is called a **poset**. The symbol `≤` indicates the role of the order relation; it is not necessarily ordinary numerical comparison.

### Example: set inclusion relation

With a base set U, consider the family of subsets of U and the relation `⊆`. This relation is a partial order:

- `A⊆A`, so it is reflexive.
- If `A⊆B` and `B⊆A` then `A=B`, so it is antisymmetric.
- If `A⊆B` and `B⊆C` then `A⊆C`, so it is transitive.

Therefore `(𝒫(U),⊆)` is a poset, where `𝒫(U)` is the power set of U.

### Example: divisibility relation

On the set of positive integers, define `a≤_d b` when a is a divisor of b, meaning there exists a positive integer k such that `b=ka`. This is a partial order:

- Every positive integer a is a divisor of itself because `a=1·a`.
- If a is a divisor of b and b is a divisor of a, then for positive a,b, the two conditions force `a=b`.
- If a is a divisor of b and b is a divisor of c, then a is a divisor of c.

This relation differs from numerical order. For instance, 2 and 3 are incomparable under the divisibility relation: 2 is not a divisor of 3 and 3 is also not a divisor of 2.

## 2. Partial orders and total orders

Two elements x and y in a poset are called **comparable** if `x≤y` or `y≤x`. If both conditions are false, they are **incomparable**.

A partial order is a **total order** (linear order) if every pair of elements is comparable:

\[
\forall x,y\in X,\quad x\le y\lor y\le x.
\]

Examples:

- The usual `≤` order on integers is a total order.
- The inclusion relation `⊆` on `𝒫({a,b})` is a partial order but not total, because `{a}` and `{b}` do not contain each other.
- The divisibility relation on positive integers is a partial order but not total, because 2 and 3 are incomparable.

A total order allows placing all elements in a single line. A partial order allows multiple branches: an element can stand above another element under the relation, without necessarily having a comparable position with every remaining element.

### Chains and antichains

In a poset:

- A **chain** is a subset in which every pair of elements is comparable. The order on a chain is a total order.
- An **antichain** is a subset in which every pair of distinct elements is incomparable.

In the divisibility poset on positive divisors of 12, the set `{1,2,4,12}` is a chain because `1|2`, `2|4`, `4|12`. The set `{2,3}` is an antichain because 2 and 3 are not divisors of each other.

A chain represents a sequence of dependencies or a comparable order; an antichain represents elements that are independent under the relation under consideration.

## 3. Strict orders and the covering relation

From a partial order `≤`, we define the strict order `<` by:

\[
x<y\quad\Longleftrightarrow\quad x\le y\land x\ne y.
\]

In a poset, `<` is irreflexive (`x<x` is never true) and transitive. We use `<` when saying x is less than y but not equal to y.

An element y is said to **cover** x if:

\[
\boxed{x<y\quad\text{and there does not exist }z\in X\text{ such that }x<z<y.}
\]

When y covers x, we say x is covered by y. The covering relation keeps only direct order steps, with no intermediate element lying in between.

For example, in the divisibility order on positive divisors of 12:

- 2 covers 1 because `1|2` and there is no divisor of 12 lying strictly between 1 and 2 under divisibility.
- 4 covers 2 because `2|4` and there is no element z in the poset such that `2|z`, `z|4` with z distinct from 2 and 4.
- 12 does not cover 2 because there is an intermediate element 4: `2|4|12`.

The covering relation is the basic building block for constructing a Hasse diagram.

## 4. What is a Hasse diagram?

A **Hasse diagram** is a graph representation of a finite poset. Each element is drawn as a node. We connect two nodes x and y with a line segment when the larger element covers the smaller element.

By standard convention:

- Smaller elements are placed lower.
- Larger elements are placed higher.
- A line connecting two nodes represents a covering relation.
- Arrows are not drawn; the bottom-to-top direction indicates the increasing direction of the order.
- Reflexive loops are not drawn, and edges that can be inferred from transitivity are not drawn.

Thus, a Hasse diagram is a reduced representation of an order. Not having a direct edge between x and z does not mean x and z are unrelated; there may exist an upward path from x to z through intermediate elements.

## 5. Example of constructing a Hasse diagram: positive divisors of 12

Consider the set:

\[
P=\{1,2,3,4,6,12\}
\]

with the divisibility relation `|`. We write `a≤_d b` when `a|b`.

### Step 1: identify related pairs

Since 1 is a divisor of every element in P, we have `1|2`, `1|3`, `1|4`, `1|6`, and `1|12`. In addition:

\[
2|4,\quad 2|6,\quad 2|12,
\]

\[
3|6,\quad 3|12,\quad 4|12,\quad 6|12.
\]

We do not draw all these pairs yet because many relations can be inferred through intermediate elements.

### Step 2: keep the covering relations

The covering relations are:

\[
1\prec2,\quad 1\prec3,
\]

\[
2\prec4,\quad 2\prec6,\quad 3\prec6,
\]

\[
4\prec12,\quad 6\prec12.
\]

Do not draw the edge `1–4` because 2 is in between; do not draw the edge `2–12` because 4 or 6 is in between; do not draw the edge `3–12` because 6 is in between.

### Step 3: arrange the elements in layers

One way to lay out the Hasse diagram:

```mermaid
flowchart BT
    one[1] --- two[2]
    one --- three[3]
    two --- four[4]
    two --- six[6]
    three --- six
    four --- twelve[12]
    six --- twelve
```

Each node below is a divisor of the nodes connected directly above it. The spacing or horizontal positions of the nodes can be changed, as long as the covering relations and the bottom-to-top increasing direction are preserved.

### Reading relations from the diagram

- There is an upward path from 1 to 12, so `1|12`.
- There is a path from 2 to 12 via 4 or via 6, so `2|12`.
- There is no upward path between 2 and 3 in either direction, so the two elements are incomparable.
- 4 and 6 are also incomparable: 4 is not a divisor of 6 and 6 is not a divisor of 4.

A path in a Hasse diagram represents a transitive order relation; a single edge represents only a covering relation.

## 6. Example of a Hasse diagram under set inclusion

Consider the base set `U={a,b}` and the poset `(𝒫(U),⊆)`. The power set is:

\[
\mathcal P(U)=\{\varnothing,\{a\},\{b\},\{a,b\}\}.
\]

The inclusion relation gives a diamond-shaped Hasse diagram:

```mermaid
flowchart BT
    empty[∅] --- aonly[{a}]
    empty --- bonly[{b}]
    aonly --- both[{a,b}]
    bonly --- both
```

The empty set is at the bottom because `∅⊆A` for all A. The set `{a,b}` is at the top because every subset of U is a subset of `{a,b}`. The two sets `{a}` and `{b}` are incomparable because neither set contains the other.

This diagram clearly shows the branching structure of a partial order: from the empty set one can add a or b; afterward both branches lead to the set `{a,b}`.

## 7. Minimal, maximal, least, and greatest elements

These concepts appear similar but are not synonymous.

Given a poset `(P,≤)`:

- `m` is the **least** (minimum) element if `m≤x` for all `x∈P`.
- `M` is the **greatest** (maximum) element if `x≤M` for all `x∈P`.
- `m` is **minimal** if there does not exist `x∈P` such that `x<m`.
- `M` is **maximal** if there does not exist `x∈P` such that `M<x`.

A least element is always minimal, but a minimal element is not necessarily a least element. Similarly, a greatest element is always maximal, but a maximal element is not necessarily a greatest element.

### Example: a poset with two minimal elements

Consider `P={2,3,6}` with the divisibility relation. We have:

- 2 and 3 are both minimal because no other element in P is a divisor of them.
- 6 is maximal because no other element in P is a multiple of 6.
- There is no least element: 2 is not a divisor of 3 and 3 is not a divisor of 2.
- 6 is the greatest element because both 2 and 3 are divisors of 6.

This example shows that a poset can have multiple minimal elements without having a least element. For a non-empty finite poset, there always exists at least one minimal element and at least one maximal element; however, a least or greatest element does not necessarily exist.

### How to read on a Hasse diagram

Under the convention that larger elements are placed higher:

- A node with no downward edge to a lower node is a minimal element.
- A node with no upward edge to a higher node is a maximal element.
- The least element, if it exists, lies below all nodes and has an upward path to every element.
- The greatest element, if it exists, lies above all nodes and has an upward path from every element.

A node at the bottom of the diagram may only be minimal and not necessarily the least; one must check whether it lies below all nodes.

## 8. Upper bounds, lower bounds, and boundary elements

Given a subset `S⊆P` of a poset `(P,≤)`.

- `u∈P` is an **upper bound** of S if `s≤u` for all `s∈S`.
- `l∈P` is a **lower bound** of S if `l≤s` for all `s∈S`.
- The **least upper bound** (supremum) is an upper bound that is less than or equal to every other upper bound.
- The **greatest lower bound** (infimum) is a lower bound that is greater than or equal to every other lower bound.

An upper bound or lower bound may lie outside S while still belonging to P. The least upper bound and greatest lower bound, if they exist, are unique by antisymmetry.

For example, in the poset of positive divisors of 12 under divisibility, consider `S={2,3}`:

- 6 and 12 are both upper bounds because both 2 and 3 are divisors of those numbers.
- 6 is the least upper bound because `6|12` and there is no upper bound smaller than 6 under divisibility.
- 1 is the greatest lower bound because 1 is a common divisor of 2 and 3; there is no lower bound larger than 1 under this relation.

On a Hasse diagram, an upper bound of S is a node that has an upward path from every element in S. The least upper bound is the upper bound lying lowest in the order, not necessarily the node with the lowest geometric coordinate if the diagram is laid out non-standardly.

The concepts of least upper bound and greatest lower bound form the foundation for studying **lattices**. A poset is a lattice if every pair of elements has a least upper bound and a greatest lower bound. This lesson uses the bound concepts to read Hasse diagrams; lattice properties will be analyzed more deeply in the material on lattice structures.

## 9. Procedure for constructing a Hasse diagram

For a finite poset `(P,≤)`, proceed in order:

1. **Check the relation:** verify reflexivity, antisymmetry, and transitivity on P.
2. **Find the strict relation:** consider `x<y` when `x≤y` and `x≠y`.
3. **Find the covering relation:** keep a pair `x<y` if there is no z lying between x and y.
4. **Arrange layers:** lower elements at the bottom, higher elements at the top; incomparable elements can be placed on the same layer if the layout fits.
5. **Connect edges:** connect exactly the covering relation pairs; do not draw arrows.
6. **Review transitivity:** if a relation is already represented by a path, do not add a direct edge between the two endpoints.
7. **Double-check:** read from the diagram to ensure every original order relation is inferred by an upward path.

### Tip for identifying covering edges

When examining `x<y`, find all elements z satisfying `x<z<y`. If there is at least one such z, do not draw a direct edge x–y. If there is no such z, x and y form a covering pair and must be connected.

One should not rely solely on numerical distance or line segment length to decide whether an edge exists. The covering relation depends on the elements lying inside the poset, not on objects outside the set P.

## 10. Applications in computer science

### Task dependencies and execution order

Suppose a project has tasks A, B, C, D. Task A must finish before B and C; both B and C must finish before D. We have the relations:

\[
A<B,\quad A<C,\quad B<D,\quad C<D.
\]

B and C are incomparable: the partial order does not require them to have a before-after order with each other. The Hasse diagram has A at the bottom, B and C in the middle, and D at the top.

A valid execution schedule can be `A, B, C, D` or `A, C, B, D`. Each schedule is a linear extension (total order extension) of the original partial order. The Hasse diagram shows the mandatory constraints; it does not impose an order on independent tasks.

In software build systems, compilation, testing, and packaging steps also have dependency relations. A directed acyclic graph (DAG) can be used to represent the order; a topological sort produces an execution order satisfying all dependencies.

### Permission inclusion and feature sets

Suppose each role has a set of permissions. Set `R₁≤R₂` when the permission set satisfies `R₁⊆R₂`. If the reader role's permissions are `{view}`, the editor role's permissions are `{view,edit}`, and the admin role's permissions are `{view,edit,delete}`, we have a chain:

\[
\{view\}\subseteq\{view,edit\}
\subseteq\{view,edit,delete\}.
\]

If there are two roles with permissions `{view,export}` and `{view,edit}`, they can be incomparable: each role has a permission that the other role lacks. Posets help represent inclusion relations without assigning a single universal score to all roles.

### Divisibility relations and divisor structures

The Hasse diagram of the divisor relation helps observe how a number is formed from factors and intermediate divisors. This is foundational for certain problems on factorization, common divisors, and common multiples. For positive numbers, the divisibility relation forms a poset; the nodes and paths show direct and indirect divisor relations.

### States and completion levels

In a workflow, state x can be considered smaller than state y if y contains all the information or completed steps already present in x. The state inclusion relation can form a poset. Incomparable states can reflect two different branches of progress, such as two configurations that have completed different parts of the work.

## 11. Common mistakes

- **Checking only reflexivity and transitivity:** antisymmetry must also be checked to have a partial order.
- **Confusing antisymmetry with symmetry:** antisymmetry does not say that `x≤y` implies `y≤x`; it only requires that if both directions hold then x=y.
- **Assuming every pair must be comparable:** that only holds for a total order.
- **Drawing all relations into a Hasse diagram:** the diagram only draws covering relations; transitive relations are represented by paths.
- **Omitting a covering edge:** if there is no intermediate element, the two elements must be connected directly.
- **Confusing a minimal node with the least element:** minimal only means there is no element lower than it; the least element must be lower than every element.
- **Confusing an upper bound with the greatest element:** an upper bound only needs to be greater than every element in the subset S under consideration; the greatest element must be greater than every element of the entire poset P.
- **Relying on geometric position instead of the relation:** height and spacing in the diagram are just layout choices; relations are determined by edges and paths.
- **Forgetting the domain of the relation:** the same relation formula can have different properties on different underlying sets.

## 12. Self-check exercises

**Exercise 1 – Checking a partial order.** On the set of integers, consider the relation `aRb` when `a≤b` under numerical order. Prove that R is reflexive, antisymmetric, and transitive. Is this relation a total order?

**Exercise 2 – Set inclusion.** With `U={a,b,c}`, consider the family `𝒫(U)` under the relation `⊆`. Given two elements `{a}` and `{b,c}`. Are they comparable? State the reason.

**Exercise 3 – Divisibility.** On `P={1,2,3,4,6,12}`, use the divisibility relation. List all covering pairs and explain why there is no direct edge from 2 to 12.

**Exercise 4 – Minimal and least.** Consider `P={2,3,6}` under the divisibility relation. Identify the minimal elements, maximal elements, least element, and greatest element (if they exist).

**Exercise 5 – Bounds.** In the poset of positive divisors of 12 under divisibility, consider `S={2,3}`. Find all upper bounds in P, the least upper bound, the lower bounds, and the greatest lower bound.

**Exercise 6 – Constructing a Hasse diagram.** Consider the set `𝒫({a,b})` under the inclusion relation. Draw the Hasse diagram, and identify the least element, greatest element, and two incomparable elements.

**Exercise 7 – Task dependencies.** A workflow has the constraints A before C, B before C, C before D, and C before E. Draw the Hasse diagram and list two valid total orders. Which pairs of tasks have no direct order constraint?

**Comprehensive exercise:** A permission system has roles with permission sets `R₁={read}`, `R₂={read,write}`, `R₃={read,export}`, and `R₄={read,write,export,admin}`. Define the order relation by permission set inclusion; verify that this is a poset; construct the Hasse diagram; identify the incomparable pairs; and explain why all roles cannot be arranged into a single chain by permission level without losing information.

When reading or constructing a Hasse diagram, start from the three properties of a partial order. Then identify the covering pairs and connect only those pairs with no intermediate elements. Read an upward path as an order relation inferred through transitivity; clearly distinguish minimal/maximal nodes from least/greatest elements to avoid drawing wrong conclusions from the drawing.
