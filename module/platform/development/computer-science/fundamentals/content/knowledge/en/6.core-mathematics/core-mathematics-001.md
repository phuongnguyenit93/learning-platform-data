# Sets, Elements, Subsets, and Set Operations

A learning platform manages lists of required lessons, completed lessons, and remaining lessons. To answer "Has the learner completed enough lessons to take the exam?", we could iterate through each lesson, but a more concise and exact phrasing is: **is the set of required lessons a subset of the set of completed lessons?** The same idea appears when finding users with access permissions, detecting duplicate event IDs, combining search results, or comparing two datasets.

A **set** is one of the foundational mathematical concepts of computer science. Mastering elements, subset relations, and set operations helps turn natural-language requirements into clear logical conditions, choose appropriate data structures, analyze algorithms, and understand database queries.

This lesson belongs to the **Core Mathematics** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, a curriculum that builds foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; while connecting concepts to programs running on operating systems, networks, databases, and real-world problems.

## 1. Learning Objectives

After this lesson, you can:

1. Describe sets, elements, the empty set, finite/infinite sets, and the two ways of writing sets.
2. Clearly distinguish **set membership** (`∈`), **non-membership** (`∉`), **subset** (`⊆`), and **proper subset** (`⊊`).
3. Compute **union, intersection, difference, complement, and symmetric difference**, and read expressions combining set operations.
4. Use set identities, especially **De Morgan's laws**, to transform and verify expressions.
5. Compute the number of elements in a union of sets using the **inclusion–exclusion principle**; recognize power sets and Cartesian products.
6. Express condition-checking, data-filtering, and permission-granting problems using sets; implement illustrations with Python's `set` and understand the limitations of practical data structures.

## 2. What Is a Set?

A **set** is a well-defined collection of distinct objects. The objects belonging to a set are called **elements** (or **members**). At an introductory level, we only consider sets and domains of objects described clearly enough to decide whether an object belongs to the set or not.

Examples:

- `A = {1, 2, 3, 4}`: the set of integers from 1 to 4.
- `B = {2, 4, 6, 8, ...}`: the set of positive even integers.
- `C = {"cs-01", "db-01", "net-01"}`: a set of lesson IDs.
- `D = {x ∈ ℤ | x² = 4} = {-2, 2}`: the set of integers satisfying a property.

The symbol `ℤ` denotes the set of integers; `ℕ` usually denotes the set of natural numbers, though some references include 0 and some do not. When a problem depends on 0, the domain `ℕ` being used must be **explicitly defined**.

### 2.1. Two Ways to Describe a Set

**Listing elements** (*roster form*):

```text
A = {1, 2, 3, 4}
L = {"cs-01", "db-01", "net-01"}
```

**Specifying a characteristic condition** (*set-builder notation*):

```text
A = {x ∈ ℤ | 1 ≤ x ≤ 4}
B = {x ∈ ℤ | x > 0 and x is divisible by 2}
```

The bar `|` in set notation is read "such that". Set-builder notation helps describe very large or infinite sets that cannot be listed in full.

### 2.2. Three Important Properties

1. **Order does not matter.** `{1, 2, 3} = {3, 1, 2}`. Changing the listing order does not change the set.
2. **No duplicate elements.** `{1, 1, 2, 2, 3} = {1, 2, 3}`. An element either belongs to the set or does not belong to it.
3. **Equal when they have the same elements.** Two sets `A` and `B` are equal if every element of `A` belongs to `B` and every element of `B` belongs to `A`.

For data that needs to store **order** or **occurrence counts**, a plain set does not carry enough information. Lists and **multisets** have different semantics. For example, `[A, A, B]` holds three recorded entries in a list, whereas the set `{A, B}` contains only two distinct values.

### 2.3. Finite Sets, Infinite Sets, and Cardinality

If a finite number of elements can be counted, the set is a **finite set**. For example, `A = {4, 5, 6}` has three elements, denoted `|A| = 3`. The notation `|A|` is called the **cardinality** of `A`.

The set of integers `ℤ` is an example of an infinite set. For a system with a finite number of learners, lessons, or transactions, the count `|A|` means the number of **distinct elements**, not the number of records that may contain duplicates.

## 3. Elements and Membership: `∈`, `∉`

The notation `x ∈ A` means "x is an element of set A"; `x ∉ A` means "x is not an element of A".

With `A = {2, 4, 6}`:

```text
2 ∈ A        true
3 ∈ A        false
3 ∉ A        true
{2} ∈ A      false
```

In the last line, `2` and `{2}` are two different objects: `2` is **a number**, whereas `{2}` is **a set containing the number 2**. Since `A` only contains the numbers 2, 4, and 6, the set `{2}` is not an element of `A`.

### 3.1. Do Not Confuse "an Element" with "a Subset"

Consider `A = {2, 4, 6}`:

- `2 ∈ A`: true because the number 2 is an element of `A`.
- `{2} ⊆ A`: true because every element of `{2}` lies in `A`.
- `{2} ∈ A`: false because the set `{2}` is not in the element list of `A`.

There are sets that **contain sets as elements**. For example:

```text
X = {1, 2}
Y = {{1, 2}, {3}}

X ∈ Y   true: X is one of the two elements of Y.
X ⊆ Y   false: the numbers 1 and 2 are not elements of Y.
```

The relation `∈` asks "is this object **inside** the set?". The relation `⊆` asks "is **every element** of the first set inside the second set?". They are not interchangeable.

## 4. The Empty Set, Universal Set, and Singleton Set

The **empty set** contains no elements at all, denoted `∅` or `{}`:

```text
∅ = {}
|∅| = 0
```

The set `{∅}` is **not** empty: it has exactly **one element**, and that element is the empty set.

```text
|∅| = 0
|{∅}| = 1
∅ ∈ {∅}     true
∅ = {∅}     false
```

A set containing exactly one element is called a **singleton** set, for example `{42}`.

When discussing **complements**, we need to specify the **universal set** `U` (*universe of discourse*), which is the domain of objects under consideration. If `U` is the set of lessons in one course, then "incomplete lessons" should only be understood within `U`, not all lessons in the world.

Example:

```text
U = {"cs-01", "cs-02", "db-01", "net-01"}
D = {"cs-01", "db-01"}

Lessons belonging to U but not to D:
{"cs-02", "net-01"}
```

Omitting the definition of `U` can make "take all elements not in D" ambiguous or infinite.

## 5. Subsets and Proper Subsets

**A is a subset of B** if **every element** of `A` lies in `B`. Notation:

```text
A ⊆ B  ⇔  for all x: (x ∈ A → x ∈ B)
```

Example:

```text
A = {1, 3}
B = {1, 2, 3}
C = {1, 4}

A ⊆ B   true
B ⊆ A   false
C ⊆ B   false, because 4 ∈ C but 4 ∉ B
```

The subset relation **allows equality**: `A ⊆ A` is always true. To say `A` is strictly smaller than `B` under inclusion, use **proper subset**:

```text
A ⊊ B  ⇔  (A ⊆ B) and (A ≠ B)
```

Some references use the symbol `⊂` for proper subset, while others use it for subset in general. To avoid ambiguity, this lesson uses **`⊆` for a subset that may be equal** and **`⊊` for a proper subset**.

### 5.1. The Empty Set Is a Subset of Every Set

For every set `B`, `∅ ⊆ B` is **true**, even when `B` is also empty. By definition, we consider "every element x of `∅` belongs to B"; there is no element in `∅` to serve as a counterexample. This is **vacuous truth**.

However, `∅ ∈ B` is **not** always true. That is only true if `B` actually contains the empty set as an element.

### 5.2. Two Sets Are Equal Under Mutual Inclusion

```text
A = B  ⇔  (A ⊆ B) and (B ⊆ A)
```

This is the standard method for proving set equality: instead of relying on listing order, we prove inclusion in both directions.

### 5.3. Transitivity

If `A ⊆ B` and `B ⊆ C`, then `A ⊆ C`. Example:

```text
A = set of lessons "completed with distinction"
B = set of lessons "completed"
C = set of lessons "ever studied"

A ⊆ B and B ⊆ C  ⇒  A ⊆ C
```

This relation is useful for reasoning about data groups or access permissions, but it only holds if the set definitions and inclusion rules are enforced in the system.

## 6. Five Basic Operations on Sets

Consider sets within the same universe `U`:

```text
U = {1, 2, 3, 4, 5, 6, 7}
A = {1, 2, 3, 5}
B = {3, 4, 5, 6}
```

### 6.1. Union: `A ∪ B`

The set containing elements belonging to **A or B or both**:

```text
A ∪ B = {x | x ∈ A or x ∈ B}
A ∪ B = {1, 2, 3, 4, 5, 6}
```

**Union does not duplicate** shared elements: 3 and 5 appear only once. In applications, union can merge two ID lists and deduplicate values according to ID equality rules.

### 6.2. Intersection: `A ∩ B`

The set containing elements belonging to **both A and B**:

```text
A ∩ B = {x | x ∈ A and x ∈ B}
A ∩ B = {3, 5}
```

For example, the intersection of "registered learners" and "paid learners" gives those who satisfy **both** conditions simultaneously.

### 6.3. Difference: `A \ B`

The set containing elements belonging to `A` but **not belonging to B**:

```text
A \ B = {x | x ∈ A and x ∉ B}
A \ B = {1, 2}
B \ A = {4, 6}
```

Difference is **not commutative**: in general `A \ B ≠ B \ A`. If `A` is the set of required lessons and `B` is the set of completed lessons, `A \ B` is precisely the set of **missing required lessons**.

### 6.4. Complement: `Aᶜ`

Once the universal set `U` is defined:

```text
Aᶜ = U \ A = {x ∈ U | x ∉ A}
Aᶜ = {4, 6, 7}
```

The complement **depends on U**. For example, if `U` consists only of lessons in one course, the complement of "completed lessons" is "incomplete lessons in that course"; if `U` is every lesson across the entire platform, the result is different.

### 6.5. Symmetric Difference: `A △ B`

The set of elements lying in **exactly one** of the two sets:

```text
A △ B = (A \ B) ∪ (B \ A)
      = (A ∪ B) \ (A ∩ B)
      = {1, 2, 4, 6}
```

This operation is useful when finding IDs that differ between two data snapshots: elements present only in the previous version or only in the next version. If you need to know **which items were added** and **which items were removed** separately, you must keep both directional differences.

### 6.6. Comparison Table

| Operation | Notation | Condition for x to be in the result | Result for A, B above |
| --- | --- | --- | --- |
| Union | `A ∪ B` | `x ∈ A ∨ x ∈ B` | `{1,2,3,4,5,6}` |
| Intersection | `A ∩ B` | `x ∈ A ∧ x ∈ B` | `{3,5}` |
| Difference A minus B | `A \ B` | `x ∈ A ∧ x ∉ B` | `{1,2}` |
| Difference B minus A | `B \ A` | `x ∈ B ∧ x ∉ A` | `{4,6}` |
| Complement of A in U | `Aᶜ` | `x ∈ U ∧ x ∉ A` | `{4,6,7}` |
| Symmetric difference | `A △ B` | x belongs to exactly one of the two sets | `{1,2,4,6}` |

**Tip for reading operations:** "or" suggests `∪`, "simultaneously/both" suggests `∩`, "in A but not in B" suggests `A \ B`. However, always check the meaning of "or": **exclusive or** corresponds to `△`, not `∪`.

## 7. Set Regions and Data Flow Diagrams

For two sets `A` and `B`, the universal set `U` can be partitioned into four **non-overlapping** regions:

| Region | Description | Condition |
| --- | --- | --- |
| Only A | Belongs to A, not B | `A \ B` |
| Shared part | Belongs to both A and B | `A ∩ B` |
| Only B | Belongs to B, not A | `B \ A` |
| Outside both | Belongs to neither A nor B | `U \ (A ∪ B)` |

The union is the first three regions. The intersection is only the shared region. The symmetric difference consists of "only A" and "only B". The complement of the union is the region outside both.

A visualization via data flow:

```mermaid
flowchart LR
    A["Set A"] --> U["Union A ∪ B"]
    B["Set B"] --> U
    A --> I["Intersection A ∩ B"]
    B --> I
    A --> D["Difference A minus B"]
    B --> D
    A --> X["Symmetric difference A △ B"]
    B --> X
```

The diagram shows which input sets produce which results; **it does not accurately represent region areas like a Venn diagram**. When solving Venn exercises, draw two overlapping circles inside a frame `U` and shade the corresponding regions.

## 8. Algebraic Laws of Sets

These laws hold for suitable sets and help transform expressions **without changing the elements of the result**.

| Law | Formula |
| --- | --- |
| Commutative | `A ∪ B = B ∪ A`; `A ∩ B = B ∩ A` |
| Associative | `(A ∪ B) ∪ C = A ∪ (B ∪ C)`; similarly for `∩` |
| Idempotent | `A ∪ A = A`; `A ∩ A = A` |
| Distributive | `A ∩ (B ∪ C) = (A ∩ B) ∪ (A ∩ C)` |
| Dual distributive | `A ∪ (B ∩ C) = (A ∪ B) ∩ (A ∪ C)` |
| Identity | `A ∪ ∅ = A`; `A ∩ U = A` |
| Domination | `A ∪ U = U`; `A ∩ ∅ = ∅` |
| Absorption | `A ∪ (A ∩ B) = A`; `A ∩ (A ∪ B) = A` |
| Complement | `A ∪ Aᶜ = U`; `A ∩ Aᶜ = ∅`; `(Aᶜ)ᶜ = A` |
| Difference as intersection | `A \ B = A ∩ Bᶜ` |

For complements, we assume `A` and `B` are subsets of the **same universal set U**. Identities using `U` are only meaningful when `U` is defined.

### 8.1. De Morgan's Laws

Two very important identities:

```text
(A ∪ B)ᶜ = Aᶜ ∩ Bᶜ
(A ∩ B)ᶜ = Aᶜ ∪ Bᶜ
```

Interpretation:

- "Not in A **or** B" means "not in A **and** not in B".
- "Not in both A **and** B" means "not in A **or** not in B".

For example, if `A` is the set of learners who submitted the assignment and `B` is the set of learners who took the quiz, those who **have not performed either activity** belong to `(A ∪ B)ᶜ`. This is also the intersection of "did not submit the assignment" and "did not take the quiz".

**Element-wise proof** for the first law:

```text
x ∈ (A ∪ B)ᶜ
⇔ x ∉ (A ∪ B)
⇔ (x ∉ A) and (x ∉ B)
⇔ x ∈ Aᶜ and x ∈ Bᶜ
⇔ x ∈ (Aᶜ ∩ Bᶜ)
```

Since the chain of equivalences holds for every `x ∈ U`, the two sets are equal. This proof directly connects **propositional logic** with **set algebra**.

### 8.2. Simplifying and Checking Equality

The following identities are especially useful:

```text
A ⊆ B  ⇔  A ∩ B = A
A ⊆ B  ⇔  A ∪ B = B
A ∩ B = ∅  ⇔  A and B have no common elements
```

For example, if every learner with the "administrator" role is an "employee", then:

```text
Administrators ⊆ Employees
Administrators ∩ Employees = Administrators
```

However, set identities only imply permissions if the sets reflect **the true policy**. A stale ID set due to delayed synchronization can make a computation mathematically correct on sets while relying on outdated state.

## 9. Counting Elements: The Inclusion–Exclusion Principle

If `A` and `B` are both finite, the number of elements in their union is given by:

**`|A ∪ B| = |A| + |B| - |A ∩ B|`.**

Reason: when adding `|A| + |B|`, the elements in the intersection are counted **twice**; subtracting `|A ∩ B|` ensures each element is counted only once.

### 9.1. Learner Survey Example

In a group of 80 learners:

- 42 study algorithms, set `A`.
- 36 study databases, set `B`.
- 15 study both, set `A ∩ B`.

Then:

```text
|A ∪ B| = 42 + 36 - 15 = 63
Only A  = 42 - 15 = 27
Only B  = 36 - 15 = 21
Both    = 15
Neither topic = 80 - 63 = 17
```

Check: `27 + 21 + 15 + 17 = 80`, corresponding to the four regions partitioning the universal set.

### 9.2. Two Disjoint Sets

Two sets are called **disjoint** if `A ∩ B = ∅`. Then:

```text
|A ∪ B| = |A| + |B|
```

For example, records are split into two groups, **succeeded** and **failed**, with the rule that each record belongs to exactly one group. When these groups are truly disjoint, the total number of records equals the sum of the two groups. If a record is classified into both, simple addition will double-count it.

### 9.3. Three Finite Sets

For `A`, `B`, `C`:

```text
|A ∪ B ∪ C|
= |A| + |B| + |C|
  - |A ∩ B| - |A ∩ C| - |B ∩ C|
  + |A ∩ B ∩ C|
```

The region belonging to all three sets is added three times in the initial sum, then subtracted three times in the pairwise intersections, so it must be **added back once**.

Do not apply this formula directly to infinite sets as if all cardinalities were finite integers: operations and properties of infinite cardinalities require a separate theory.

## 10. Power Sets and Cartesian Products

These two concepts connect sets to other structures in computer science.

### 10.1. Power Set

The **power set** `𝒫(A)` is the **set of all subsets** of `A`:

```text
A = {a, b}
𝒫(A) = {∅, {a}, {b}, {a, b}}
|𝒫(A)| = 4
```

If `A` has `n` distinct elements, then it has **`2^n` subsets**. Reason: for each element we have two independent choices — include it or exclude it.

| Set A | Number of elements in A | Number of subsets of A |
| --- | --- | --- |
| `∅` | 0 | 1 |
| `{a}` | 1 | 2 |
| `{a,b}` | 2 | 4 |
| `{a,b,c}` | 3 | 8 |

`𝒫(∅) = {∅}`, because the empty set has **exactly one subset**, namely itself.

Power sets appear when iterating over all feature selections, testing all permission sets, or solving subset-enumeration problems. The count `2^n` grows very fast; enumerating all subsets of a 30-element set already yields `2³⁰ = 1,073,741,824` cases, so algorithmic trade-offs must be considered before trying every possibility.

### 10.2. Cartesian Product

The Cartesian product of `A` and `B` is the set of **ordered pairs**:

```text
A × B = {(a, b) | a ∈ A and b ∈ B}

A = {1, 2}
B = {x, y}
A × B = {(1,x), (1,y), (2,x), (2,y)}
```

An **ordered pair** `(1,x)` differs from `(x,1)` when its components differ. A set itself is unordered, but each **pair element** is ordered.

For finite sets:

```text
|A × B| = |A| × |B|
```

The Cartesian product helps describe all possible `(student_id, lesson_id)` pairs. A table of "which learner has completed which lesson" in practice contains only **a subset** of that Cartesian product: the pairs standing in the completion relation. This is a natural bridge from sets to **relations** and **relational databases**.

## 11. Connecting Sets to Logic and Problem Specification

A set can be represented using a **predicate** — a true/false condition for each object in the domain:

```text
A = {x ∈ U | P(x)}
B = {x ∈ U | Q(x)}

x ∈ A ∩ B  ⇔  P(x) ∧ Q(x)
x ∈ A ∪ B  ⇔  P(x) ∨ Q(x)
x ∈ Aᶜ     ⇔  ¬P(x)
A ⊆ B      ⇔  ∀x ∈ U: P(x) → Q(x)
```

This explains why De Morgan's laws for sets have the same structure as De Morgan's laws in logic. Sets are the view of **objects satisfying conditions**; logic is the view of **which conditions hold for each object**.

### 11.1. "All" and "At Least One"

If `R` is the set of required lesson IDs and `D` is the set of completed lesson IDs:

- "Completed **all** required lessons" is equivalent to `R ⊆ D`.
- "Completed **at least one** required lesson" is equivalent to `R ∩ D ≠ ∅`.
- "Completed **no** required lessons" is equivalent to `R ∩ D = ∅`.
- "There is an **incomplete** required lesson" is equivalent to `R \ D ≠ ∅`.

**Edge case:** if `R = ∅`, the statement `R ⊆ D` is still true by definition. If product policy requires at least one required lesson to earn certification, we must add the constraint `R ≠ ∅`. This is an example of why mathematical truth alone is **not enough** to conclude business correctness.

### 11.2. Domain and Negation

Consider the condition "the learner has not completed any lesson in the course". Let `U` be the set of lessons currently in the course and `D` be the set of completed lessons **within U**. Then:

```text
Completed no lesson in U    ⇔  D = ∅
Unfinished lessons in U     =  U \ D
```

If `D` also contains lessons from other courses, we must restrict to `D ∩ U` before evaluating. Set operations do not automatically know business boundaries; **the domain must be explicitly specified** in the specification.

## 12. Running Example: Tracking Learning Progress

Suppose a course has the sets:

```text
U = {"cs-01", "cs-02", "db-01", "net-01", "logic-01"}
R = {"cs-01", "cs-02", "logic-01"}          (required)
D = {"cs-01", "db-01", "logic-01"}          (completed)
```

Questions:

| Question | Operation | Result |
| --- | --- | --- |
| Which required lessons are missing? | `R \ D` | `{"cs-02"}` |
| Which required lessons are completed? | `R ∩ D` | `{"cs-01","logic-01"}` |
| Which lessons are completed but not required? | `D \ R` | `{"db-01"}` |
| Which lessons in the course are incomplete? | `U \ D` | `{"cs-02","net-01"}` |
| Completed all required lessons? | `R ⊆ D` | **False** |
| Completed at least one required lesson? | `R ∩ D ≠ ∅` | **True** |

If `D` is updated to `D' = D ∪ {"cs-02"}`, then `R ⊆ D'` becomes true. The state transition can be checked with **a single subset relation**, without creating three separate Boolean variables for each required lesson.

### 12.1. Separating Data, Rules, and Results

To meet real business requirements, we must clarify:

1. Does **U** include hidden or unpublished lessons?
2. At what point in time is **R** the set of required lessons? Are there curriculum versions?
3. By what criterion is **D** recorded: merely opening the lesson, watching to the end, or passing a quiz?
4. If a lesson is removed from `U`, is its completion status in `D` removed as well?
5. When multiple devices update concurrently, does data union actually preserve the completion rules?

**Mathematics handles the computation once the sets are defined; the specification handles the meaning and quality of the input sets.**

## 13. Implementation with `set` and `frozenset` in Python

Python provides the `set` type for mutable sets and `frozenset` for immutable sets. The snippet below illustrates how mathematical notation translates directly to code:

```python
universe = {"cs-01", "cs-02", "db-01", "net-01", "logic-01"}
required = {"cs-01", "cs-02", "logic-01"}
completed = {"cs-01", "db-01", "logic-01"}

assert required - completed == {"cs-02"}        # Difference
assert required & completed == {"cs-01", "logic-01"}  # Intersection
assert required | completed == {
    "cs-01", "cs-02", "logic-01", "db-01"
}  # Union
assert required ^ completed == {"cs-02", "db-01"}  # Symmetric difference
assert (required <= completed) is False           # Not all required lessons done
assert required.issubset(completed) is False
assert "cs-01" in completed

not_completed = universe - completed
assert not_completed == {"cs-02", "net-01"}
```

**Note on writing `<=` in Python:** `required <= completed` checks subset inclusion when both operands are sets. When combined with `is False`, you must **parenthesize** the subset expression to avoid Python's chained comparison syntax; alternatively, use `not (required <= completed)`. Explicit checks are:

```python
assert (required <= completed) is False
assert (required < universe) is True  # Proper subset
assert required.isdisjoint({"optional-01"}) is True
```

Corresponding operations:

| Mathematics | Python | Meaning |
| --- | --- | --- |
| `x ∈ A` | `x in a` | Membership check. |
| `A ⊆ B` | `a <= b` or `a.issubset(b)` | Subset. |
| `A ⊊ B` | `a < b` | Proper subset. |
| `A ∪ B` | `a.union(b)` | Union. |
| `A ∩ B` | `a & b` | Intersection. |
| `A \ B` | `a - b` | Difference. |
| `A △ B` | `a ^ b` | Symmetric difference. |
| `A ∩ B = ∅` | `a.isdisjoint(b)` | No common elements. |

In Python, you can use the **`|`** operator instead of the `union` method as shown in the first example. This operator is unrelated to the `|A|` cardinality bars in mathematical notation.

### 13.1. A Progress-Report Function with a Clear Contract

```python
def progress_report(
    catalog: frozenset[str],
    required: frozenset[str],
    completed: frozenset[str],
) -> dict[str, object]:
    """Summarize progress within a course."""
    for name, values in (
        ("catalog", catalog),
        ("required", required),
        ("completed", completed),
    ):
        if not isinstance(values, frozenset):
            raise TypeError(f"{name} must be a frozenset")
        if any(
            not isinstance(item, str)
            or not item
            or item != item.strip()
            for item in values
        ):
            raise ValueError(f"{name} contains an invalid ID")

    if not required <= catalog:
        raise ValueError("required must be a subset of catalog")
    if not completed <= catalog:
        raise ValueError("completed must be a subset of catalog")

    missing = required - completed
    return {
        "missing_required": missing,
        "completed_required": required & completed,
        "optional_completed": completed - required,
        "unfinished": catalog - completed,
        # Illustrative policy: at least one required lesson must exist.
        "finished_required": bool(required) and not missing,
    }


catalog = frozenset({
    "cs-01", "cs-02", "db-01", "net-01", "logic-01"
})
required = frozenset({"cs-01", "cs-02", "logic-01"})
completed = frozenset({"cs-01", "db-01", "logic-01"})

report = progress_report(catalog, required, completed)
assert report["missing_required"] == {"cs-02"}
assert report["optional_completed"] == {"db-01"}
assert report["finished_required"] is False

done = completed | {"cs-02"}
assert progress_report(catalog, required, frozenset(done))[
    "finished_required"
] is True
```

Here, `frozenset` prevents the function from mutating the input sets directly. Despite being immutable, they still support operations that produce new sets; for example, subtracting two `frozenset` objects returns a `frozenset`. Equality comparisons with regular `set` objects still work by **element content**, regardless of order.

**Important distinction:** `set()` creates an empty set in Python; the literal `{}` creates an **empty dictionary** (`dict`). Write:

```python
empty_set = set()
empty_dict = {}
assert isinstance(empty_set, set)
assert isinstance(empty_dict, dict)
```

### 13.2. Requirements on Elements and Identifiers

Elements of a Python `set` must be **hashable** — having a stable hash value consistent with equality while stored in the set. Strings, integers, tuples of hashable elements, and `frozenset` objects can be used as elements. A mutable `list` or `set` cannot be placed directly into a `set`:

```python
ids = {"sv-01", "sv-02"}
ids.add("sv-03")            # Add an element.
ids.discard("sv-00")        # Does not raise KeyError if absent.

pairs = {("sv-01", "cs-01"), ("sv-02", "cs-01")}
groups = {frozenset({"sv-01", "sv-02"})}
```

In real systems, the IDs `"SV-01"` and `"sv-01"` are two different strings unless a normalization rule is applied. When using a set for deduplication, **element equality is the rule for recognizing "duplicates"**; casing, whitespace, and ID formatting must be standardized before counting or comparing.

### 13.3. Sets Do Not Preserve Business-Meaningful Order

Do not rely on `set` iteration order to decide who "came first" or which lesson "should be taken first". In Python, `set` ordering is not guaranteed as an API contract; results can vary across data or runs.

If stable output is needed:

```python
missing = {"cs-02", "logic-01", "net-01"}
ordered = sorted(missing)
assert ordered == ["cs-02", "logic-01", "net-01"]
```

If you need to store both **order and uniqueness**, choose an appropriate data structure and algorithm; do not assume a mathematical set inherently carries ordering information.

## 14. Complexity and Data Structure Selection

Set mathematics describes **results**, whereas algorithmic complexity depends on **representation and implementation**. Python's `set` typically uses a hash table. Let `a = |A|` and `b = |B|`. Assuming hashing and key comparison have constant average cost and the hash table behaves normally:

| Operation on Python `set` | Estimated average time |
| --- | --- |
| `x in A` | `O(1)` |
| `A.add(x)`, `A.discard(x)` | `O(1)` |
| `A.union(B)` | `O(a + b)` |
| `A & B` | `O(min(a, b))` average, when optimized to iterate over the smaller set |
| `A - B` | Typically `O(a)` with fast lookup in `B`; may depend on implementation and sizes |
| `A <= B` | `O(a)` average, can short-circuit early |
| `sorted(A)` | `O(a log a)` with appropriately bounded comparison cost |

These are **average algorithmic estimates**, not runtime guarantees for every system. Unfavorable hash collisions, long keys, memory limits, or alternative implementations can change timings. Furthermore, operations creating new sets generally require **memory to store the result**, not just computation time.

### 14.1. Why Are Sets Well Suited for Membership Testing?

Suppose you need to check whether an ID belongs to one million distinct IDs:

- An unsorted list may have to scan many elements, up to `O(n)`.
- A hash-table-backed set can check membership in roughly `O(1)` average time once built.

In exchange, building the set takes `O(n)` average time and extra memory. If you only check **once** on a very small list, converting to a set may offer no benefit. If you check repeatedly many times, the build cost can usually be amortized.

### 14.2. Do Not Confuse Complexity with Operator Character Count

The expression `A & B` looks like a single operator, yet the system must iterate through and look up elements. Likewise, writing `R <= D` is a single line of code, which does not mean the subset check executes in a single machine step.

When evaluating performance, identify the element count, key size, query count, memory usage, and where data resides. A set operation in RAM behaves very differently from querying the same concept over distributed data.

## 15. Sets in Databases and Real Systems

### 15.1. Set Operations and Relational Data

A relation can be viewed as a **set of tuples**. For example, a table recording completed `(student_id, lesson_id)` pairs is a subset of:

```text
Students × Lessons
```

We can view the **set of learners who completed lesson cs-01** by filtering rows with `lesson_id = "cs-01"`. To find learners who completed **both** cs-01 and db-01, conceptually we take the **intersection** of two ID sets.

SQL engines provide operations close to set algebra, but care is required with **multiset (bag) semantics**: ordinary SQL queries can return **duplicate rows** unless there is a uniqueness constraint or `DISTINCT` / an operator with explicit deduplication rules is used.

Conceptual example finding distinct learner IDs who completed either lesson:

```sql
SELECT DISTINCT student_id
FROM completions
WHERE lesson_id IN ('cs-01', 'db-01');
```

The result represents a set of IDs, though efficiency and accuracy also depend on source data, key constraints, concurrency, and the engine's string comparison rules.

### 15.2. SQL `NULL` and Three-Valued Logic

Basic set algebra assumes an element can be definitively classified as in or not in a set. In SQL, `NULL` represents missing or unknown data, and comparing against `NULL` can yield **UNKNOWN**. Consequently, certain SQL expressions using `NOT IN` can produce unexpected results if a subquery returns `NULL`.

When translating `A \ B` into a query, specify how missing IDs or `NULL` values should be handled and choose the corresponding query form (such as `NOT EXISTS` with well-defined join conditions). Do not treat SQL operators as exact replicas of mathematical set operations in every situation.

### 15.3. Networks and Concurrent Data

When two processes concurrently add a learner to a list, guaranteeing "each ID appears once" must be enforced at the **shared data source**. Using a `set` inside a single process does not prevent another process from writing duplicates to the database.

Similarly, if the `Required` set is read from an old curriculum version while `Completed` is read from a new version, `Required ⊆ Completed` may evaluate **mathematically correctly** yet lead to the wrong business decision. Versioning, observation timestamps, and consistency rules must be defined when working with live data.

**Set operations are tools for specifying rules; storage, communication, and synchronization are the conditions ensuring input data reflects reality.**

## 16. Pitfalls to Avoid

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| `x ∈ A` is the same object-level statement as `{x} ⊆ A` | They are two different relations, even when both are true. | `∈` tests an element; `⊆` relates two sets. |
| `A ⊆ B` means A is strictly smaller than B | Subset allows equality. | Use `A ⊊ B` when a proper subset is meant. |
| `∅` and `{∅}` are the same | The second contains one element, which is the empty set. | Cardinalities: `card(∅)=0`; `card({∅})=1`. |
| Complement is meaningful without specifying a universe | "Not in A" depends on the domain under consideration. | Choose `U`, then use `U \ A`. |
| `A \ B = B \ A` | Set difference is directional. | Compute each side explicitly or use symmetric difference if both directions are needed. |
| `card(A ∪ B) = card(A) + card(B)` always holds | The shared part is counted twice. | Subtract `card(A ∩ B)`. |
| "Or" always means exactly one side | In logic/sets, union uses inclusive or. | For exactly one side, use `A △ B`. |
| Using a set preserves duplicate counts and order | Sets drop duplicates and have no logical order. | Use lists/multisets when counts or order matter. |
| If `R = ∅`, then `R ⊆ D` is false | The empty set is a subset of every set. | Add `R ≠ ∅` if business rules require it. |
| Python set operators run in `O(1)` because they are single characters | Operators must iterate and look up elements. | Analyze in terms of `card(A)` and `card(B)`. |
| SQL always deduplicates like mathematical sets | SQL results can be multisets. | Use unique keys/`DISTINCT` when needed and account for `NULL`. |

## 17. Practice Exercises with Reference Answers

### Exercise 1 — Subsets and the Empty Set

**Problem:** Given `A = {1, 2}`, `B = {1, 2, 3}`. Determine true/false: `A ∈ B`, `A ⊆ B`, `A ⊊ B`, `∅ ⊆ A`, `∅ ∈ A`.

**Answer:**

| Statement | True/False | Explanation |
| --- | --- | --- |
| `A ∈ B` | False | Elements of B are the numbers 1, 2, 3; B does not contain set A. |
| `A ⊆ B` | True | Both 1 and 2 belong to B. |
| `A ⊊ B` | True | A is a subset of B and A ≠ B. |
| `∅ ⊆ A` | True | The empty set is a subset of every set. |
| `∅ ∈ A` | False | A does not contain the empty set as an element. |

### Exercise 2 — Performing Set Operations

**Problem:** With `U = {1, 2, 3, 4, 5, 6}`, `A = {1, 3, 5}`, `B = {3, 4, 5}`, compute `A ∪ B`, `A ∩ B`, `A \ B`, `B \ A`, `Aᶜ`, and `A △ B`.

**Answer:**

```text
A ∪ B = {1, 3, 4, 5}
A ∩ B = {3, 5}
A \ B = {1}
B \ A = {4}
Aᶜ    = {2, 4, 6}   (with respect to the given U)
A △ B = {1, 4}
```

### Exercise 3 — Verifying De Morgan's Law

**Problem:** With `U={a,b,c,d}`, `A={a,c}`, and `B={b,c}`, verify `(A ∪ B)ᶜ = Aᶜ ∩ Bᶜ`.

**Answer:** `A ∪ B = {a,b,c}`, so its complement is `{d}`. Meanwhile `Aᶜ = {b,d}` and `Bᶜ = {a,d}`, whose intersection is also `{d}`.

### Exercise 4 — Two-Group Survey

**Problem:** There are 120 learners. 68 join the Python group, 55 join the databases group, and 27 join both. How many join at least one group, only Python, only databases, and neither group?

**Answer:**

```text
At least one group: 68 + 55 - 27 = 96
Only Python:        68 - 27 = 41
Only databases:     55 - 27 = 28
Neither group:      120 - 96 = 24
```

Check: `41 + 27 + 28 + 24 = 120`.

### Exercise 5 — Power Set and Cartesian Product

**Problem:** Given `A = {x, y, z}` and `B = {1, 2}`. How many subsets does `A` have? How many pairs are in `A × B`? List all pairs of the Cartesian product.

**Answer:** `|𝒫(A)| = 2³ = 8`; `|A × B| = 3 × 2 = 6`. The six pairs are `(x,1)`, `(x,2)`, `(y,1)`, `(y,2)`, `(z,1)`, and `(z,2)`.

### Exercise 6 — Specifying a Completion Condition

**Problem:** A course policy states: "A learner is eligible for the exam only when there is at least one required lesson and they have completed **all** required lessons." Use sets `R` (required) and `D` (completed) to write the formula. Give the result if `R = ∅`, or if `R = {a,b}` and `D = {a,c}`.

**Answer:**

```text
Eligible ⇔ (R ≠ ∅) ∧ (R ⊆ D)
```

With `R=∅`, the `R≠∅` clause is false, so not eligible. With `R={a,b}` and `D={a,c}`, `b∉D` so `R⊈D`, not eligible; the missing required lesson is `R\D={b}`.

### Exercise 7 — Comparing Two Data Snapshots

**Problem:** The old dataset has ID set `Old={a,b,c,d}`; the new one has `New={b,c,e}`. Find the new IDs, deleted IDs, retained IDs, and IDs whose presence/absence status changed between the two snapshots.

**Answer:**

```text
New:      New \ Old = {e}
Deleted:  Old \ New = {a,d}
Retained: Old ∩ New = {b,c}
Changed:  Old △ New = {a,d,e}
```

This only compares **ID presence**; it does not detect a record whose ID stayed the same while its internal fields changed. When content comparison is needed, the element type or record comparison method must be clearly defined.

### Exercise 8 — Subset Reasoning

**Problem:** Given `A ⊆ B` and `B ∩ C = ∅`. Can we deduce `A ∩ C = ∅`?

**Answer:** **Yes.** If there existed `x ∈ A ∩ C`, then `x ∈ A`, which implies `x ∈ B` since `A ⊆ B`. At the same time `x ∈ C`, so `x ∈ B ∩ C`, contradicting `B ∩ C = ∅`. Therefore no common element exists between `A` and `C`.

## 18. Self-Check Checklist for Set Problems

When analyzing a problem using sets, ask yourself:

1. **What are the elements?** Lesson IDs, learners, events, or ordered pairs? When are two objects considered equal?
2. **What is the universe U?** Within what domain are complements, "all", and "not yet" bounded?
3. **Does the data have duplicates or order?** If so, does converting to a set lose important information?
4. **Which operator does the question call for?** Or → union; both → intersection; only in A → difference; exactly one side → symmetric difference.
5. **Is the question about an element or a subset?** `x ∈ A` differs from `A ⊆ B`.
6. **Are there empty edge cases?** Especially for "all elements" checks and completion conditions.
7. **Is there double-counting?** Use inclusion–exclusion when groups overlap.
8. **Are ordering, performance, or data synchronization needed?** Set operators specify the logical result; the implementation must satisfy system constraints.

### Quick Formula Table

In the following table, `card(A)` is an alternative notation for cardinality `|A|` to make formulas inside table cells easier to read.

| Concept | Notation |
| --- | --- |
| Element | `x ∈ A` |
| Subset | `A ⊆ B` |
| Proper subset | `A ⊊ B` |
| Equality | `A ⊆ B` and `B ⊆ A` |
| Union | `A ∪ B` |
| Intersection | `A ∩ B` |
| Difference | `A \ B` |
| Complement in U | `Aᶜ = U \ A` |
| Symmetric difference | `A △ B = (A \ B) ∪ (B \ A)` |
| Two disjoint sets | `A ∩ B = ∅` |
| Size of union of two finite sets | `card(A ∪ B) = card(A) + card(B) - card(A ∩ B)` |
| Number of subsets of finite A | `card(𝒫(A)) = 2^card(A)` |
| Number of pairs in finite Cartesian product | `card(A × B) = card(A) × card(B)` |

## 19. Conclusion

Sets let us reason about data through **membership**, **inclusion relations**, and **precisely defined transformations**. The relation `∈` answers whether an object belongs to a set; `⊆` answers whether all elements of one set lie in another. Union, intersection, difference, complement, and symmetric difference turn requirements like "combine", "common", "missing", "absent", and "different" into easily verifiable formulas.

Laws such as De Morgan's laws, subset identities, and the inclusion–exclusion principle help prove correctness and count results without guessing. When implementing in code, distinguish **mathematical sets** from **concrete data structures**: rules on duplicates, ordering, complexity, identity, and consistency across networks or databases determine how results are used safely in practice.
