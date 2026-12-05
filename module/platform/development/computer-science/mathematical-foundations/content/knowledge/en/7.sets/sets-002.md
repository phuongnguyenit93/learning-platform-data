# Empty set, universal set, subsets, and proper subsets

When modeling data with sets, we need to express not only the elements currently present, but also the elements that can be considered, groups of data lying entirely inside other groups, and the case where a group contains no elements. The four concepts of **empty set**, **universal set**, **subset**, and **proper subset** help describe those situations precisely.

In the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, sets are a foundational structure for modeling data domains, filter conditions, relations, and algorithm state sets. This lesson belongs to the **Set Theory** chapter and focuses on the meaning of `∅`, `U`, `⊆`, and `⊊`, how to prove inclusion relations, and how to use them in computing problems.

After this lesson, you will be able to:

- Distinguish the empty set from a set containing only the empty set or a special element.
- Understand that the universal set is always tied to the domain under consideration and determine complements relative to that domain.
- Check and prove that one set is a subset of another.
- Distinguish a subset from a proper subset, including edge cases.
- Use inclusion relations to reason about data, filter conditions, and algorithm states.

## 1. Reviewing how to understand a set

A **set** is a collection of objects treated as a single unit. The objects in the set are called elements. The notation `x ∈ A` means x is an element of A; `x ∉ A` means x does not belong to A.

Example:

\[
A=\{1,2,3\},\qquad 2\in A,\qquad 5\notin A.
\]

In the standard understanding, a set does not care about listing order and does not count how many times an element is written repeatedly:

\[
\{1,2,3\}=\{3,2,1\}=\{1,1,2,3\}.
\]

Two sets are equal when they have the exact same elements. To prove `A=B`, one can prove inclusion in both directions: every element of A belongs to B and every element of B belongs to A.

A set can be described by listing its elements or by a condition:

\[
B=\{x\in\mathbb{Z}\mid x\text{ is even and }0\le x<8\}
 =\{0,2,4,6\}.
\]

The notation `|A|` represents the number of elements in A when A is finite. For the example above, `|B|=4`.

## 2. Empty set

The **empty set** is a set with no elements at all. It is denoted `∅` (sometimes written `{}`). By definition:

\[
\forall x,\quad x\notin\varnothing.
\]

The empty set is a valid set. It describes a filter result with no records, a solution set with no solutions, or a group of objects with no members yet.

### Examples

In the set of integers `ℤ`, the set of integers that are simultaneously greater than 5 and less than 3 is the empty set:

\[
\{x\in\mathbb{Z}\mid x>5\land x<3\}=\varnothing.
\]

No integer satisfies both conditions simultaneously. Similarly, if `A={1,2}` and `B={3,4}`, then:

\[
A\cap B=\varnothing,
\]

because the two sets have no elements in common.

### The empty set differs from the set containing only the empty set

The following two expressions are not the same:

\[
\varnothing\qquad\text{and}\qquad\{\varnothing\}.
\]

- `∅` has no elements, so `|∅|=0`.
- `{∅}` has one element, which is the empty set itself, so `|{∅}|=1`.

Similarly, `{0}` is a set with one element holding the value 0, whereas `∅` has no elements at all. One should not confuse "having no data" with "having one special value representing empty".

### The empty set is a subset of every set

For every set A:

\[
\boxed{\varnothing\subseteq A}.
\]

By the definition of a subset, what must be proved is that every element of `∅` belongs to A. However, `∅` has no elements, so no element can be found that violates the condition. The statement "every element of the empty set belongs to A" is vacuously true.

This does not mean `∅` contains every set. It means the empty set is a subset of every set. The two relations "is an element of" and "is a subset of" have different meanings.

If A is non-empty, then `∅⊊A`, meaning the empty set is a proper subset of A. If A is also empty, then `∅=A`, so it is not a proper subset.

## 3. Universal set

The **universal set**, usually denoted `U`, is the set containing all elements within the scope under consideration in a problem or model. Every subset being considered lies in U:

\[
A\subseteq U.
\]

The universal set depends on the context. When considering students in a class, U may be the set of students in that class. When considering HTTP status codes in a specific model, U may be the set of status codes supported by the system. There is no single universal set suitable for every problem.

### Example by data domain

Suppose a course management system has the universal set:

\[
U=\{\text{all learners registered in the system}\}.
\]

Let:

- `A`: the set of active learners.
- `B`: the set of learners who have completed the course.
- `C`: the set of suspended learners.

Then `A⊆U`, `B⊆U`, and `C⊆U`. If the scope changes to a specific course, the universal set can be restricted to those enrolled in that course. All subsequent set calculations must use the same chosen domain.

### Complement depends on the universal set

For `A⊆U`, the **complement of A in U** is the set of elements belonging to U but not belonging to A:

\[
A^c=U\setminus A=\{x\in U\mid x\notin A\}.
\]

For example, if `U={1,2,3,4,5}` and `A={1,3,5}`, then:

\[
A^c=\{2,4\}.
\]

If the universal set is changed to `V={1,2,3,4,5,6,7}`, the complement of A in V will be `{2,4,6,7}`. Therefore, the universal domain must be stated clearly when referring to a complement.

Some basic identities for `A⊆U`:

\[
A\cup A^c=U,\qquad A\cap A^c=\varnothing,
\]

\[
\varnothing^c=U,\qquad U^c=\varnothing.
\]

In foundational mathematics, one should not interpret "universal set" as a set containing absolutely every conceivable set. Here U is the domain of objects specified for a particular problem or model.

## 4. Subsets

A set A is a **subset** of a set B if every element of A belongs to B. Notation:

\[
A\subseteq B.
\]

Definition in predicate logic:

\[
\boxed{A\subseteq B\;\Longleftrightarrow\;\forall x\,(x\in A\Rightarrow x\in B)}.
\]

The symbol `⊆` does not require A to have fewer elements than B. A may equal B. For example:

\[
\{1,2\}\subseteq\{1,2,3\},
\qquad
\{1,2,3\}\subseteq\{1,2,3\}.
\]

In the second case, the two sets are equal, yet the subset relation still holds.

### How to prove A is a subset of B

To prove `A⊆B`, we usually use the arbitrary-element method:

1. Take an arbitrary element `x∈A`.
2. Use the definition of A and the hypotheses to deduce `x∈B`.
3. Because x was chosen arbitrarily, every element of A belongs to B.
4. Conclude `A⊆B`.

For example, let:

\[
A=\{n\in\mathbb{Z}\mid n\text{ is divisible by }4\},
\]

\[
B=\{n\in\mathbb{Z}\mid n\text{ is even}\}.
\]

Take an arbitrary integer `x∈A`. Because x is divisible by 4, there exists `k∈ℤ` such that `x=4k=2(2k)`. Since `2k` is an integer, x is divisible by 2 and is even. Thus `x∈B`. It follows that `A⊆B`.

### How to disprove a subset relation

To prove `A⊄B`, we only need to find one **counterexample** `x` such that:

\[
x\in A\qquad\text{and}\qquad x\notin B.
\]

For example, `A={1,2,3}` and `B={1,2}`. The element 3 belongs to A but does not belong to B, therefore `A⊄B`.

### Basic properties of the subset relation

For any sets A, B, C in the same domain of discourse:

- **Reflexive:** `A⊆A`.
- **Transitive:** if `A⊆B` and `B⊆C`, then `A⊆C`.
- **Antisymmetric:** if `A⊆B` and `B⊆A`, then `A=B`.
- **Empty set:** `∅⊆A`.
- **Universal set:** if the sets under consideration are all subsets of U, then `A⊆U`.

These properties help construct multi-step proofs. For instance, knowing that every number divisible by 8 is divisible by 4, and every number divisible by 4 is even, we can conclude by transitivity that the set of numbers divisible by 8 is a subset of the set of even numbers.

## 5. Proper subsets

A set A is a **proper subset** of B if A is a subset of B and A is not equal to B. Common notation:

\[
A\subsetneq B\qquad\text{or}\qquad A\subset B.
\]

To avoid confusion, this lesson uses `⊊` for a proper subset and `⊆` for a subset that may be equal. In some texts, `⊂` is used for either meaning; check the text's convention before interpreting it.

Formal definition:

\[
\boxed{A\subsetneq B\;\Longleftrightarrow\;(A\subseteq B)\land(A\ne B)}.
\]

An equivalent way to write this is:

\[
A\subsetneq B
\;\Longleftrightarrow\;
\left(\forall x\,(x\in A\Rightarrow x\in B)\right)
\land\left(\exists y\,(y\in B\land y\notin A)\right).
\]

This means every element of A belongs to B, and at the same time B has at least one element that does not belong to A.

### Examples

\[
\{1,2\}\subsetneq\{1,2,3\},
\qquad
\varnothing\subsetneq\{a\}.
\]

In the second example, `{a}` has the element a, whereas the empty set has no elements. Conversely:

\[
\{1,2,3\}\not\subsetneq\{1,2,3\},
\]

because the two sets are equal. A set is never a proper subset of itself.

### Edge cases to remember

| Relation | Conclusion |
|---|---|
| `∅⊆A` | Always true for every A |
| `∅⊊A` | True if and only if A is non-empty |
| `A⊆∅` | True if and only if A is empty |
| `A⊊∅` | Never true |
| `A⊆A` | Always true |
| `A⊊A` | Always false |

If `A⊊B`, A must have fewer elements than B when both are finite. For infinite sets, one cannot rely on element counts in this intuitive way: an infinite set can have the same cardinality as a proper subset of itself, such as `ℕ` and the set of non-negative even numbers.

## 6. Distinguishing element, subset, and superset

A common source of error is mixing up the symbols `∈` and `⊆`.

- `x∈A`: x is an element of A.
- `A⊆B`: A is a subset of B.
- `A⊊B`: A is a proper subset of B.

For example, let `A={1,2}` and `B={{1,2},3}`. Then:

\[
A\in B,
\]

because A (as a set) is an element of B. However:

\[
A\not\subseteq B,
\]

because the elements 1 and 2 of A do not belong to B. A set can be an element of another set without being a subset of it.

Consider also `C={1,2,{1,2}}`. Then:

\[
1\in C,\qquad A\subseteq C,\qquad A\in C.
\]

Here A is both an element of C and a subset of C; both relations hold because C is defined to contain both the set element A and the two elements 1, 2. One should not infer an `∈` relation from a `⊆` relation or vice versa without checking the specific definition.

## 7. Relations between sets and set operations

Subsets are often used together with union, intersection, difference, and complement.

For two sets A, B:

\[
A\cup B=\{x\mid x\in A\lor x\in B\},
\]

\[
A\cap B=\{x\mid x\in A\land x\in B\},
\]

\[
A\setminus B=\{x\mid x\in A\land x\notin B\}.
\]

Some important inclusion relations:

\[
A\cap B\subseteq A\subseteq A\cup B,
\]

\[
A\setminus B\subseteq A,
\qquad A\cap B\subseteq B.
\]

If `A⊆B`, then:

\[
A\cup B=B,\qquad A\cap B=A.
\]

If `A⊆U`, the complement `A^c` is always understood relative to U. We have:

\[
A\cap A^c=\varnothing,\qquad A\cup A^c=U.
\]

### Example with filter conditions

Suppose U is the set of all orders in an online store, A is the set of paid orders, and B is the set of shipped orders. Then:

- `A∩B` is the orders that are both paid and shipped.
- `A\B` is the orders that are paid but not yet shipped.
- `U\A` is the unpaid orders.
- `B⊆U` and `A⊆U` because both sets draw elements from the order domain.

If a filter returns no orders, its result is `∅`. An empty result is still a set and can participate in subsequent operations.

## 8. Subsets and the power set

For a set A, the **power set** `𝒫(A)` is the set consisting of all subsets of A:

\[
\mathcal{P}(A)=\{X\mid X\subseteq A\}.
\]

The power set always contains the empty set and A itself:

\[
\varnothing\in\mathcal{P}(A),\qquad A\in\mathcal{P}(A).
\]

Note the use of `∈` here: the elements of the power set are the subsets of A.

For example, if `A={a,b}`, then:

\[
\mathcal{P}(A)=\{\varnothing,\{a\},\{b\},\{a,b\}\}.
\]

If A has n finite elements, the power set has `2^n` elements:

\[
|\mathcal{P}(A)|=2^{|A|}.
\]

Each element of A has two independent choices when forming a subset: selected or not selected. Therefore, there are `2×2×...×2=2^n` subsets. For the empty set, `𝒫(∅)={∅}` has exactly one element.

## 9. Applications in computer science

The concepts of empty set, universal set, and subset relations appear in data modeling, search, permission checking, and algorithm state analysis.

### Query results and filters

A query filtering records by a condition can be modeled as a subset of the initial dataset. If D is the set of all records and P is the filter condition, the result:

\[
R=\{x\in D\mid P(x)\}
\]

always satisfies `R⊆D`. If no record satisfies P, `R=∅`. If every record satisfies P, `R=D`.

SQL example:

```sql
SELECT *
FROM orders
WHERE status = 'SHIPPED';
```

The query result is a subset of the rows in the `orders` table according to the chosen condition. When no rows have status `SHIPPED`, the result has zero elements; that case corresponds to the empty set.

### Authorization and inclusion

Suppose U is the set of all actions in a system, R is the set of actions permitted for the reader role, and E is the set of actions permitted for the editor role. If every action of the reader role is also permitted for the editor role, we have:

\[
R\subseteq E\subseteq U.
\]

The inclusion relation expresses that the editor permissions include all reader permissions along with some additional permissions. If `R⊊E`, there exists at least one action permitted for the editor role that is not permitted for the reader role.

When comparing two roles, the same universal set U and the same definition of "action" must be used. If each role is evaluated over different domains, the inclusion conclusion may no longer be meaningful.

### Invariants in algorithms

Suppose an algorithm maintains a set of candidates C during a search over a domain U. An invariant can be stated as:

\[
C\subseteq U.
\]

This means every candidate currently stored belongs to the valid domain. When the algorithm filters candidates, the new set `C'` can be a subset of C, so it remains a subset of U by transitivity. If no candidates remain, `C'=∅`; the algorithm must handle this case explicitly instead of assuming a result always exists.

### Checking the state domain

In a system, U can be the set of all valid states, while S is the set of states that a specific component can reach. The statement `S⊆U` expresses that the component does not produce states outside the specified domain. If a state `s∈S` is found with `s∉U`, that is a counterexample to inclusion and may indicate a bug in the model or algorithm.

## 10. Procedure for checking a set relation

When asked to determine or prove the relation between two sets A and B, follow these steps:

1. **Identify the domain:** what is the universal set U? Do A and B draw elements from the same domain?
2. **Write the definition:** `A⊆B` is equivalent to `∀x(x∈A⇒x∈B)`.
3. **If proving inclusion:** take an arbitrary x in A and prove x belongs to B.
4. **If disproving inclusion:** find an element belonging to A that does not belong to B.
5. **If needing a proper subset:** in addition to inclusion, find at least one element belonging to B that does not belong to A.
6. **Check edge cases:** can A or B be empty? Can the two sets be equal?
7. **Verify notation:** use `∈` for element membership, `⊆` for subset, and `⊊` for proper subset.

## 11. Self-check exercises

**Exercise 1 – Distinguishing the empty set.** Compare `∅`, `{∅}`, `{0}`, and `{{0}}`. Which set has no elements? Which sets have exactly one element? What is that element?

**Exercise 2 – Subset of the empty set.** Prove that `A⊆∅` if and only if `A=∅`. Why does there exist no set A satisfying `A⊊∅`?

**Exercise 3 – Universal set and complement.** Given `U={1,2,3,4,5,6}` and `A={2,4,6}`. Find `A^c`. If the universal set is changed to `V={1,2,3,4,5,6,7,8}`, how does the complement change?

**Exercise 4 – Proving inclusion.** Let A be the set of integers divisible by 6 and B be the set of integers divisible by 3. Prove `A⊆B` using the arbitrary-element method.

**Exercise 5 – Counterexamples.** Given `A={1,2,4}` and `B={1,2,3}`. Prove `A⊄B` and `B⊄A` by finding a counterexample element for each direction.

**Exercise 6 – Proper subset.** Given `A={a,b}` and `B={a,b,c}`. Prove `A⊊B`. Then explain why `A⊆A` is true while `A⊊A` is false.

**Exercise 7 – Power set.** For `A={1,2,3}`, list `𝒫(A)`, count the number of elements, and indicate where the empty set appears in the power set.

**Comprehensive exercise:** An application has a universal set U consisting of all operation permissions. Set R is the permissions of the reader role, set E is the permissions of the editor role, and set A is the permissions of the admin role. The specification requires `R⊆E⊆A⊆U`, and the editor role must have at least one permission that the reader does not have. Interpret each relation, write the condition for `R⊊E`, and state how to detect a permission violating the specification using a counterexample.

When working with sets, always identify the domain under consideration and read the correct type of relation. `∅` is a set with no elements; `U` is the domain of the problem; `A⊆B` states that every element of A belongs to B; and `A⊊B` additionally requires an element of B outside A. These distinctions keep data models and mathematical reasoning consistent.