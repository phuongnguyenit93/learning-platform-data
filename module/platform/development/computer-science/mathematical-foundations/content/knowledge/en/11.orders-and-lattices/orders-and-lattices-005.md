# Minimal, maximal, least, and greatest elements

In the **Computer Science Mathematical Foundations** module, order relations help compare objects according to a criterion. In a total order, every pair of elements is comparable; however, in many computer science models, there are objects that cannot be compared directly. In such cases we use a **partial order** and need to distinguish four concepts: minimal, maximal, least, and greatest elements. They help identify elements for which no better element exists in one direction, as well as elements standing below or above the entire set under consideration.

## 1. Partially ordered sets

A **partial order** `≤` on a set `P` is a relation satisfying three properties:

- **Reflexivity:** for all `x ∈ P`, `x ≤ x`.
- **Antisymmetry:** if `x ≤ y` and `y ≤ x`, then `x = y`.
- **Transitivity:** if `x ≤ y` and `y ≤ z`, then `x ≤ z`.

The set `P` together with the relation `≤` is called a **partially ordered set** (abbreviated as poset).

Two elements `x` and `y` are called **comparable** if `x ≤ y` or `y ≤ x`. If both conditions are false, they are incomparable. A partial order does not require every pair of elements to be comparable.

For example, on the set of subsets of `U`, the inclusion relation `⊆` is a partial order. The two sets `{a}` and `{b}` are incomparable because neither set is a subset of the other.

We write `x < y` when `x ≤ y` and `x ≠ y`. This is the corresponding strict order relation, used to define minimal and maximal elements.

## 2. Minimal element and least element

These two concepts look similar but differ in the scope of comparison.

### 2.1. Minimal element

An element `m ∈ P` is **minimal** if there is no other element in `P` smaller than it:

```text
m là tối tiểu
⇔ không tồn tại x ∈ P sao cho x < m
```

The condition only states that no element lies strictly below `m`. It does not require `m` to be comparable with every other element. Therefore, a poset can have multiple minimal elements.

### 2.2. Least element

An element `l ∈ P` is **least** if it is less than or equal to every element in `P`:

```text
l là nhỏ nhất
⇔ ∀x ∈ P, l ≤ x
```

The least element must be comparable with all remaining elements and stand below all of them. If the least element exists, it is the unique minimal element.

### 2.3. Relationship between the two concepts

Every least element is minimal, but a minimal element is not necessarily least.

For example, consider `P = {{a}, {b}, {a, b}}` with the inclusion order `⊆`:

```text
        {a, b}
        /    \
      {a}    {b}
```

`{a}` and `{b}` are both minimal because no other set in `P` lies below them. However, there is no least element: `{a}` is not a subset of `{b}`, and `{b}` is not a subset of `{a}`. The set `{a, b}` is the greatest element of this poset.

Key point to remember: **minimal** means there is no smaller element; **least** means smaller than all elements.

## 3. Maximal element and greatest element

At the top of the order, there are two concepts symmetric to minimal and least.

### 3.1. Maximal element

An element `M ∈ P` is **maximal** if there is no other element in `P` larger than it:

```text
M là tối đại
⇔ không tồn tại x ∈ P sao cho M < x
```

A maximal element is not necessarily larger than every other element. It simply has no element lying strictly above it in the poset.

### 3.2. Greatest element

An element `g ∈ P` is **greatest** if every element in `P` is less than or equal to it:

```text
g là lớn nhất
⇔ ∀x ∈ P, x ≤ g
```

If the greatest element exists, it is the unique maximal element.

### 3.3. Relationship between the two concepts

Every greatest element is maximal, but a maximal element is not necessarily greatest. A poset can have multiple maximal elements.

For example, take `P = {{a}, {b}}` with the inclusion relation. The two sets are incomparable. Each set is minimal because no other element is smaller than it; at the same time, each set is maximal because no other element is larger than it. This poset has no least element and also no greatest element.

## 4. Example with the divisibility relation

Consider the set:

```text
P = {2, 3, 6, 12}
```

We define `a ≤ b` if and only if `a` is a divisor of `b` (denoted `a | b`), meaning there exists an integer `k` such that `b = ak`. The divisibility relation is a partial order on positive integers.

We have:

- `2 | 6` and `2 | 12`.
- `3 | 6` and `3 | 12`.
- `6 | 12`.
- `2` and `3` do not divide each other, so they are incomparable.

Hasse diagram:

```text
       12
        |
        6
       / \
      2   3
```

In this poset:

| Element | Minimal? | Maximal? | Least? | Greatest? |
|---|---:|---:|---:|---:|
| `2` | Yes | No | No | No |
| `3` | Yes | No | No | No |
| `6` | No | No | No | No |
| `12` | No | Yes | No | Yes |

`2` and `3` are two minimal elements. There is no least element because no element in the set divides all remaining elements. `12` is the greatest element because every element in `P` divides `12`; hence `12` is also the unique maximal element.

This example clearly shows that a poset can have multiple minimal elements while still having a greatest element.

## 5. Comparison table of the four concepts

| Concept | Condition | Can there be multiple? |
|---|---|---:|
| Minimal | No other element is smaller than it | Yes |
| Least | Less than or equal to every element | No, if it exists |
| Maximal | No other element is larger than it | Yes |
| Greatest | Greater than or equal to every element | No, if it exists |

We can remember this via two questions:

- **Minimal/maximal:** is there any element lying in the smaller/larger direction? If not, the element under consideration is an extremum in the local sense.
- **Least/greatest:** does the element under consideration compare in the right direction with all elements? If so, it is a global extremum.

## 6. Uniqueness and existence

### 6.1. Least and greatest elements are unique

Suppose `l₁` and `l₂` are both least elements. Because `l₁` is least, `l₁ ≤ l₂`. Because `l₂` is least, `l₂ ≤ l₁`. By antisymmetry, it follows that `l₁ = l₂`.

Therefore, a poset has at most one least element. A similar argument shows that it has at most one greatest element.

### 6.2. Minimal and maximal elements may not be unique

In the divisibility example, both `2` and `3` are minimal. In the example of the two singleton sets `{a}` and `{b}`, both elements are simultaneously minimal and maximal. Therefore, there is no uniqueness for minimal or maximal elements.

### 6.3. Non-empty finite posets always have minimal and maximal elements

In a non-empty finite poset, start from any element. If it is not yet minimal, choose a smaller element. Continue in this way. Because the set has only finitely many elements and the relation `<` cannot form a cycle, the process must stop at an element with no smaller element; that is a minimal element. A symmetric argument holds for maximal elements.

This does **not** guarantee having a least or greatest element. For example, `{{a}, {b}}` is a non-empty finite poset yet has neither.

### 6.4. Infinite posets may have no minimal or maximal elements

Consider the set of integers `ℤ` with the usual order `≤`. For every integer `n`, the number `n - 1` is smaller than `n`, so there is no minimal element. Similarly, for every `n`, the number `n + 1` is larger than `n`, so there is no maximal element. This poset also has no least or greatest element.

Conversely, `ℕ = {0, 1, 2, ...}` with the usual order has the least element `0` but no greatest element.

## 7. Total orders and partial orders

In a **total order**, every pair of elements is comparable. If a finite and non-empty subset of a total order is considered, it always has a least element and a greatest element. Then the minimal and maximal elements coincide with the least and greatest elements, respectively.

In a **partial order**, there may be incomparable elements. Therefore:

- There can be multiple minimal elements and multiple maximal elements.
- There may be no least or greatest element.
- A minimal element is not necessarily smaller than other minimal elements.

For example, on the set of bit strings of length `2`, consider the componentwise order: `x ≤ y` if every bit of `x` is less than or equal to the corresponding bit of `y` (with `0 < 1`). We have `00` as least and `11` as greatest, but `01` and `10` are incomparable. If we consider only the subset `{01, 10}`, both are minimal and maximal, yet there is no least or greatest element.

## 8. Examining elements within a subset

Sometimes we have a base poset `(P, ≤)` but are only interested in a subset `A ⊆ P`. Then we need to consider the **restricted** order on `A`: two elements are only compared against elements currently belonging to `A`.

An element `a ∈ A` is minimal in `A` if there does not exist `x ∈ A` such that `x < a`. A least element in `A` must satisfy `a ≤ x` for all `x ∈ A`.

Considering only elements in `A` is very important. An element may not be minimal in all of `P` yet become minimal in the subset `A` if all elements lying below it are excluded from `A`.

For example, on positive integers with the divisibility relation, `6` is not minimal in the whole set because `2 | 6` and `3 | 6`. However, in the subset `A = {6, 10, 15}`, all three elements are minimal under the divisibility relation, because no element in `A` divides another element in the smaller direction.

## 9. Representation using Hasse diagrams

A Hasse diagram is a way to visualize a finite poset:

- Each element is represented by a vertex.
- If `x < y`, vertex `y` is placed higher than `x`.
- An edge is drawn only when `y` **covers** `x`: `x < y` and there is no `z` such that `x < z < y`.
- Reflexive loops are not drawn, and edges inferred from transitivity are not drawn.

In a Hasse diagram:

- A minimal element is a vertex with no downward edge.
- A maximal element is a vertex with no upward edge.
- The least element, if any, lies below all other vertices via upward paths.
- The greatest element, if any, lies above all other vertices via downward paths.

Note: a vertex placed lowest on the page is not necessarily the least element if there is another vertex not connected to it. Geometric position only assists in observing relations; what decides is the paths in the diagram.

## 10. Finding extremal elements in a finite poset

If a poset is given by a finite set `A` and an order-checking operation `≤`, we can find the minimal and maximal elements by checking each pair.

```text
minimal = empty set
maximal = empty set

for each x in A:
    hasSmaller = false
    hasLarger = false

    for each y in A:
        if y != x and y <= x:
            hasSmaller = true
        if y != x and x <= y:
            hasLarger = true

    if not hasSmaller:
        minimal.add(x)
    if not hasLarger:
        maximal.add(x)
```

With `n = |A|`, the algorithm performs `O(n²)` relation checks. After obtaining the minimal elements, to check for the least element, we check whether there exists an `l` in `A` satisfying `l ≤ x` for all `x ∈ A`. Similarly, the greatest element must satisfy `x ≤ g` for all `x ∈ A`.

If the relation is represented by a directed graph of comparable pairs or by a Hasse diagram, one can exploit the graph structure to find vertices with no predecessors or no successors in the appropriate direction.

## 11. Applications in computer science

**Dependency scheduling.** Tasks with a “must finish before” relation form a partial order. A minimal task in the remaining set of tasks has no unfinished prerequisite task; it can be selected to execute next. There can be multiple minimal tasks at the same time, corresponding to independent tasks that can run in parallel.

**Multi-objective optimization.** For options compared across multiple criteria, we can use the componentwise order. A minimal option is one that is not dominated by another option across all criteria while being strictly better in at least one criterion; this is a form of non-dominated Pareto solution. There can exist multiple minimal options without a single unique least option.

**Permissions.** Permission sets are compared by the inclusion relation. A minimal permission set in a set of options can be an option with no smaller permission set in the set under consideration; a least permission set must be a subset of all other options. These two conditions differ if the options are incomparable.

**Version and configuration analysis.** One version may contain the features of another version, forming an inclusion relation. Maximal configurations are configurations for which no configuration in the considered set contains additional features under the chosen relation; they are not necessarily a single unique greatest configuration.

## 12. Common mistakes

1. **Equating minimal with least:** minimal only requires having no smaller element; least must be smaller than every element.
2. **Equating maximal with greatest:** maximal has no larger element; greatest must be larger than every element.
3. **Assuming a unique minimal element always exists:** a finite poset has at least one minimal element, but an infinite poset may have none.
4. **Assuming a finite poset always has least and greatest elements:** this is only guaranteed for a non-empty finite total order, not for every poset.
5. **Comparing with elements outside the subset under consideration:** when finding extrema of `A`, only consider relations among elements belonging to `A`.
6. **Reading a Hasse diagram by geometric position:** a lowest vertex on the page is not necessarily the least element if it does not lie below all vertices under the relation.
7. **Treating incomparable elements as equal:** incomparable does not mean equal; they can still be two distinct elements.

## 13. Self-check

1. What is the condition for `m` to be a minimal element? Answer: there does not exist `x` distinct from `m` in the set under consideration such that `x < m`.
2. What is the condition for `l` to be the least element? Answer: `l ≤ x` for every element `x` in the set.
3. Is every least element minimal? Yes; if there were an element smaller than it, that would contradict being least.
4. Is every minimal element least? No; for example `{a}` and `{b}` in the poset of subsets are incomparable.
5. Can a poset have multiple maximal elements? Yes; maximality does not require being larger than every other element.
6. Can a poset have two distinct greatest elements? No; antisymmetry guarantees that the greatest element, if it exists, is unique.
7. Does a non-empty finite poset guarantee a minimal element? Yes, but it does not necessarily have a least element.
8. In the set of integers `ℤ` with the usual order, are there minimal or maximal elements? No; there is always a smaller integer and a larger integer for each chosen integer.

Distinguish the four concepts by checking the exact scope of the condition: minimal and maximal only exclude elements lying lower or higher; least and greatest must be comparable in the right direction with the entire set. This distinction is especially useful when data has multiple criteria and the comparison relation is only a partial order.
