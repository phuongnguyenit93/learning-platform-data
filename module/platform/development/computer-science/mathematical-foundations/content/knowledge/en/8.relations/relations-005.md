# Reflexivity, irreflexivity, symmetry, and antisymmetry

A relation on a set describes which pairs of elements are related to each other. When studying relations, we often need to know whether each element is related to itself, whether the direction of a connection can be reversed, and whether connections in both directions force the two elements to be equal. Four fundamental properties that answer these questions are **reflexivity**, **irreflexivity**, **symmetry**, and **antisymmetry**.

These properties form the foundation for classifying order relations, equivalence relations, graphs, and data structures. They also help express rules in computer science using precise notation, rather than relying on the ambiguous interpretations of natural language.

## 1. Binary relations on a set

Given a set `A`. A binary relation `R` on `A` is a subset of the Cartesian product `A × A`:

\[
R\subseteq A\times A.
\]

If the ordered pair `(a,b)` belongs to `R`, we say `a` is related to `b` by `R` and write:

\[
aRb\quad\Longleftrightarrow\quad(a,b)\in R.
\]

Because pairs are ordered, `(a,b)` is in general different from `(b,a)`. Having one direction belong to the relation does not automatically mean that the reverse direction also belongs to the relation.

For example, on the set of integers `ℤ`, the relation `≤` consists of pairs `(a,b)` satisfying `a ≤ b`. On a set of users, the relation `Follows(u,v)` can indicate that user `u` follows user `v`. On the set of vertices of a graph, the adjacency relation can indicate that two vertices are connected by an edge.

The four properties in this lesson are defined on a binary relation `R` and an underlying set `A`. When reading the definitions, the domain `A` must be kept fixed, because changing the domain can change whether a property holds or fails.

## 2. Reflexivity (reflexive)

A relation `R` on `A` is **reflexive** if every element is related to itself:

\[
\boxed{\forall a\in A,\quad aRa}
\]

or equivalently:

\[
\forall a\in A,\quad(a,a)\in R.
\]

In other words, every diagonal pair `(a,a)` must belong to the relation.

**Examples:**

- The relation `≤` on `ℤ` is reflexive because `a ≤ a` for every integer `a`.
- The equality relation `=` on any set `A` is reflexive because `a = a`.
- The relation “has the same birthday as” on a set of people is reflexive if every person's birthday is defined, because every person has the same birthday as themselves.

**Counterexample:** the relation `<` on `ℤ` is not reflexive, because no integer is less than itself: `a < a` is always false.

To disprove reflexivity, it suffices to find one element `a ∈ A` such that `(a,a) ∉ R`. To prove reflexivity, one must prove the condition holds for every element of `A`.

## 3. Irreflexivity (irreflexive)

A relation `R` on `A` is **irreflexive** if no element is related to itself:

\[
\boxed{\forall a\in A,\quad\neg(aRa)}
\]

or:

\[
\forall a\in A,\quad(a,a)\notin R.
\]

All diagonal pairs do not belong to the relation.

**Examples:**

- The relation `<` on `ℤ` is irreflexive because `a < a` is never true.
- The relation “is a proper ancestor of” on a set of people is irreflexive: no one is a proper ancestor of themselves.
- The adjacency relation in a simple undirected graph without loops is irreflexive, because a vertex is not adjacent to itself.

**Counterexample:** the relation `≤` is not irreflexive, because `a ≤ a` holds for every `a`.

To disprove irreflexivity, it suffices to find one element `a` such that `aRa`. The presence of just one diagonal pair is enough to make the relation not irreflexive.

### How do reflexivity and irreflexivity differ?

| Property | Condition for all `a ∈ A` | Diagonal pairs |
|---|---|---|
| Reflexive | `aRa` | All present |
| Irreflexive | `¬(aRa)` | All absent |

If `A` is nonempty, a relation cannot be both reflexive and irreflexive: taking any `a ∈ A`, the two properties would simultaneously require `aRa` and `¬(aRa)`. If `A = ∅`, both universal statements are vacuously true because there are no elements to check. This is an edge case worth remembering when working with general definitions.

## 4. Symmetry (symmetric)

A relation `R` on `A` is **symmetric** if whenever `a` is related to `b`, `b` is also related to `a`:

\[
\boxed{\forall a,b\in A,\quad aRb\Rightarrow bRa}
\]

Equivalently:

\[
(a,b)\in R\Rightarrow(b,a)\in R.
\]

A symmetric relation requires every off-diagonal pair to appear as a two-way pair. Pairs `(a,a)` impose no extra constraint because reversing them yields themselves.

**Examples:**

- The equality relation `=` is symmetric: if `a = b` then `b = a`.
- The relation “has the same birthday as” is symmetric: if `a` has the same birthday as `b`, then `b` also has the same birthday as `a`.
- The adjacency relation in an undirected graph is symmetric: if there is an edge connecting `a` and `b`, then `a` can be viewed as adjacent to `b` and `b` adjacent to `a`.

**Counterexample:** the relation `≤` on `ℤ` is not symmetric. We have `2 ≤ 5`, whereas `5 ≤ 2` is false.

To prove that a relation is not symmetric, it suffices to find a pair `(a,b)` such that `aRb` is true while `bRa` is false. Conversely, to prove symmetry, one must take an arbitrary pair and prove that the reverse direction always holds.

## 5. Antisymmetry (antisymmetric)

A relation `R` on `A` is **antisymmetric** if whenever two elements are related to each other in both directions, they must be equal:

\[
\boxed{\forall a,b\in A,\quad(aRb\land bRa)\Rightarrow a=b}
\]

An equivalent reading: for two distinct elements `a ≠ b`, it is impossible to have both `aRb` and `bRa`.

Antisymmetry does **not** mean that the relation must always be one-way. It allows `aRb` without `bRa`; it also allows `aRa` on the diagonal. What is forbidden is having two distinct elements related to each other in both directions.

**Examples:**

- The relation `≤` on `ℤ` is antisymmetric. If `a ≤ b` and `b ≤ a`, then `a = b`.
- The divisibility relation `|` on positive integers is antisymmetric. If `a | b` and `b | a`, then `a = b`.
- The subset relation `⊆` on the set of subsets of a ground set is antisymmetric. If `X ⊆ Y` and `Y ⊆ X`, then `X = Y`.

**Counterexample:** the relation “has the same birthday as” on a set of people is not antisymmetric in general. Two different people can have the same birthday, so the relation holds in both directions even though the two people are not equal.

To disprove antisymmetry, find `a ≠ b` such that both `aRb` and `bRa` hold. To prove it, assume both directions hold and deduce `a = b`.

## 6. Antisymmetric does not mean “not symmetric”

This is a common confusion because the two terms have similar names. Symmetry and antisymmetry are two independent definitions.

| Property | Condition | Interpretation |
|---|---|---|
| Symmetric | `aRb → bRa` | If one direction holds, the reverse direction must also hold |
| Antisymmetric | `(aRb ∧ bRa) → a=b` | If both directions hold, the two elements must be equal |

A relation can be both symmetric and antisymmetric. In that case, every pair `(a,b)` in the relation must satisfy `a = b`; the relation can only contain diagonal pairs. The equality relation is a classic example.

A relation can also be not symmetric yet still antisymmetric. The relation `≤` is an example: `2 ≤ 5` without `5 ≤ 2`; at the same time, if both directions hold then the two numbers must be equal.

Conversely, the relation “has the same birthday” is symmetric but not antisymmetric, because two different people can still have the same birthday.

## 7. Comparing the four properties through examples

The following table examines several familiar relations on their stated domains.

| Relation | Reflexive | Irreflexive | Symmetric | Antisymmetric |
|---|---:|---:|---:|---:|
| `=` on any set | Yes | No | Yes | Yes |
| `≤` on `ℤ` | Yes | No | No | Yes |
| `<` on `ℤ` | No | Yes | No | Yes |
| `|` on positive integers | Yes | No | No | Yes |
| Adjacency in a simple undirected graph | No | Yes | Yes | No, if there is an edge between two distinct vertices |
| Empty relation on a nonempty set | No | Yes | Yes | Yes |
| Complete relation `A × A` on `A` | Yes | No | Yes | Only when `|A| ≤ 1` |

Notes:

- For the adjacency relation of a simple undirected graph, we assume the graph has at least one edge connecting two distinct vertices when marking “No” in the antisymmetric column. If the graph has no edges, the empty relation is antisymmetric.
- The empty relation on a nonempty set is not reflexive because all pairs `(a,a)` are missing, whereas irreflexivity, symmetry, and antisymmetry all hold.
- The complete relation `A × A` contains every pair. If `A` has at least two distinct elements, then both `(a,b)` and `(b,a)` with `a ≠ b` are present, so it is not antisymmetric.

One should not assign a property to a relation based solely on its name or everyday meaning. Check the formal definition on the exact domain.

## 8. Relations with Boolean matrices

For a finite set `A = {a₁, a₂, ..., aₙ}`, a relation `R` can be represented by a Boolean matrix `M`, where:

\[
M[i][j]=
\begin{cases}
1,&a_iRa_j,\\
0,&\text{otherwise}.
\end{cases}
\]

Then, the four properties can be identified via the matrix:

| Property | Condition on the matrix |
|---|---|
| Reflexive | Every diagonal entry `M[i][i]` equals 1 |
| Irreflexive | Every diagonal entry `M[i][i]` equals 0 |
| Symmetric | `M[i][j] = M[j][i]` for all `i,j` |
| Antisymmetric | For `i ≠ j`, `M[i][j]=1` and `M[j][i]=1` cannot hold simultaneously |

For example, the relation `≤` on the set `{1,2,3}` has the matrix:

\[
M=\begin{bmatrix}
1&1&1\\
0&1&1\\
0&0&1
\end{bmatrix}.
\]

The diagonal is all 1s, so the relation is reflexive. The matrix is not symmetric because `M[1][2]=1` whereas `M[2][1]=0` (using 1-based indexing in mathematical matrices). There is no off-diagonal symmetric pair both equal to 1, so the relation is antisymmetric.

Matrices help check properties on finite domains systematically. However, a matrix only represents the relation on the listed set of elements; it does not by itself prove a property on an infinite domain.

## 9. Checking properties programmatically

For a relation on a finite set stored as a square Boolean matrix, the four properties can be checked by scanning the entries. The following Java snippet assumes `relation` is an `n × n` square matrix:

```java
static boolean isReflexive(boolean[][] relation) {
    int n = relation.length;
    for (int i = 0; i < n; i++) {
        if (!relation[i][i]) {
            return false;
        }
    }
    return true;
}

static boolean isIrreflexive(boolean[][] relation) {
    int n = relation.length;
    for (int i = 0; i < n; i++) {
        if (relation[i][i]) {
            return false;
        }
    }
    return true;
}

static boolean isSymmetric(boolean[][] relation) {
    int n = relation.length;
    for (int i = 0; i < n; i++) {
        for (int j = i + 1; j < n; j++) {
            if (relation[i][j] != relation[j][i]) {
                return false;
            }
        }
    }
    return true;
}

static boolean isAntisymmetric(boolean[][] relation) {
    int n = relation.length;
    for (int i = 0; i < n; i++) {
        for (int j = i + 1; j < n; j++) {
            if (relation[i][j] && relation[j][i]) {
                return false;
            }
        }
    }
    return true;
}
```

All four methods return `true` when the domain is empty, matching the universal quantifier definition in classical logic. In real applications, one should validate that the matrix is square before calling these methods; the code above does not handle inputs with missing rows or inconsistent row lengths.

For a matrix with `n²` entries, checking reflexivity and irreflexivity takes `O(n)` time because only the diagonal is examined. Checking symmetry and antisymmetry takes `O(n²)` time in the worst case. The auxiliary space of these methods is `O(1)` excluding the input matrix.

## 10. Connection to order relations and equivalence relations

These four properties are often combined to define important types of relations.

### Equivalence relations

An equivalence relation must satisfy all three properties:

1. Reflexive: `aRa`.
2. Symmetric: `aRb → bRa`.
3. Transitive: `(aRb ∧ bRc) → aRc`.

For example, the relation “has the same remainder when divided by `m`” on the integers is an equivalence relation when `m` is a positive integer. This relation partitions the set of integers into equivalence classes by remainder.

### Partial order relations

A partial order relation must satisfy:

1. Reflexivity.
2. Antisymmetry.
3. Transitivity.

The subset relation `⊆` on a family of sets is an example. The relation `≤` on the integers is also an order relation (in fact, a total order because any two integers are comparable).

### Strict order relations

The relation `<` on the integers is irreflexive and transitive. It is also asymmetric: if `a < b` then it is impossible to have `b < a`. Asymmetry is stronger than merely saying a relation is not symmetric.

These combinations show that the four properties do not exist in isolation. They are building blocks for constructing larger mathematical structures.

## 11. How to prove or disprove each property

When classifying a relation, use the right quantifiers and find an appropriate counterexample.

| Property | How to prove | How to disprove |
|---|---|---|
| Reflexive | Take an arbitrary `a` and prove `aRa` | Find `a` such that `¬(aRa)` |
| Irreflexive | Take an arbitrary `a` and prove `¬(aRa)` | Find `a` such that `aRa` |
| Symmetric | Take arbitrary `a,b`; assume `aRb`, deduce `bRa` | Find `a,b` such that `aRb` is true but `bRa` is false |
| Antisymmetric | Take arbitrary `a,b`; assume `aRb` and `bRa`, deduce `a=b` | Find `a≠b` with both `aRb` and `bRa` |

A counterexample must belong to the stated domain and satisfy all hypotheses of the problem. For instance, to disprove antisymmetry of a relation on the integers, one must present two distinct integers related in both directions.

## 12. Common misconceptions

**Confusing irreflexive with not reflexive.** “Not reflexive” only means reflexivity fails, i.e., there exists at least one element not related to itself. Irreflexivity is stronger: no element is related to itself.

**Confusing antisymmetric with not symmetric.** Antisymmetry only forbids two-way connections simultaneously between two distinct elements; it still allows one-way connections. The relation `≤` is both antisymmetric and not symmetric.

**Thinking a symmetric relation cannot be antisymmetric.** Both properties can hold at the same time, such as the equality relation. When both hold, the pairs in the relation can only be diagonal pairs.

**Checking only a few elements.** A supporting example does not prove a universal property. To prove, one must reason with arbitrary elements; to disprove, a single valid counterexample suffices.

**Ignoring the domain of the relation.** The divisibility relation on positive integers may have different properties when considered on all integers. Every conclusion must be tied to the stated domain.

**Confusing a relation with a function.** A relation can pair one element with multiple other elements or with no element at all. A function has the additional requirement that each input in the domain has exactly one output.

## 13. Procedure for analyzing a relation

When encountering a relation `R` on a set `A`, proceed as follows:

1. Determine the exact underlying set `A` and how `aRb` is defined.
2. Check the diagonal to evaluate reflexivity and irreflexivity.
3. For an arbitrary pair, compare `aRb` and `bRa` to evaluate symmetry.
4. Assume both `aRb` and `bRa`; check whether `a=b` follows to evaluate antisymmetry.
5. If the relation is finite, list its pairs or construct its Boolean matrix to aid verification.
6. Find a counterexample if a property fails; do not draw conclusions from a few sample cases.
7. If the problem asks for an equivalence relation or an order relation, also check transitivity and the remaining conditions.

## 14. Self-check

1. On `ℤ`, which of the four properties learned does the relation `aRb` when `a ≤ b` have?
2. On `ℤ`, is the relation `aRb` when `a < b` reflexive or irreflexive? Is it antisymmetric?
3. Given `A = {1,2}` and `R = {(1,1),(2,2),(1,2),(2,1)}`. Is this relation symmetric and antisymmetric?
4. Why is the empty relation on a nonempty set both symmetric and antisymmetric, yet not reflexive?
5. Does “antisymmetric” mean that if `aRb` then `bRa` is false? Explain.
6. For the adjacency relation in a simple undirected graph with at least one edge, which of the four properties hold?
7. Can a relation be both reflexive and irreflexive? Consider the case of an empty underlying set separately.

**Answer key:**

1. `≤` is reflexive and antisymmetric; it is not irreflexive and not symmetric.
2. `<` is irreflexive and antisymmetric; it is not reflexive and not symmetric. Antisymmetry holds because no two numbers satisfy both `a < b` and `b < a` simultaneously.
3. It is symmetric because both directions are present; it is not antisymmetric because `1 ≠ 2` yet both `(1,2)` and `(2,1)` belong to `R`.
4. Symmetry and antisymmetry hold vacuously because no pairs violate the conditions; reflexivity fails because the pairs `(a,a)` are missing when the domain is nonempty.
5. No. Antisymmetry only requires that if both `aRb` and `bRa` hold, then `a=b`. A single one-way connection can still exist.
6. The adjacency relation is irreflexive and symmetric. It is not reflexive; if there is an edge between two distinct vertices, it is not antisymmetric.
7. If the underlying set is nonempty, it is impossible; if the underlying set is empty, both hold vacuously.

## Conclusion

Reflexivity requires every element to be related to itself; irreflexivity forbids all diagonal pairs; symmetry requires every pair to have its reverse; antisymmetry requires both directions to hold only when the two elements are equal. Antisymmetry is not the negation of symmetry, and a relation can simultaneously possess both properties. When analyzing a relation, identify its domain, apply the definitions with proper quantifiers, use counterexamples to disprove properties, and combine properties to recognize equivalence relations or order relations. These tools help model data and reason about mathematical structures in computer science.
