# Power sets and the collection of all subsets

The power set of a set is the set containing **all subsets** of the original set. If `A` is a set, the power set is usually denoted `P(A)` or `2^A`. Because each element of `P(A)` is itself a set, the power set is an important example of a "set of sets" structure.

This concept helps describe all possible choices that can be formed from a group of objects: all permission groups of a user, all sets of enabled features, all sets of selected vertices in a graph, or all subsets of data. In computer science, the number of elements in the power set also explains why many brute-force search problems have exponentially growing state spaces.

## 1. Definition of power set

For a set `A`, the power set of `A` is:

\[
\mathcal{P}(A)=\{X\mid X\subseteq A\}.
\]

This means `X` belongs to `P(A)` if and only if `X` is a subset of `A`. Every element of the power set is a subset, including the empty set and the original set itself.

For example, given:

\[
A=\{a,b\}.
\]

The subsets of `A` are:

- `∅`: choose no elements.
- `{a}`: choose only `a`.
- `{b}`: choose only `b`.
- `{a,b}`: choose both elements.

Therefore:

\[
\mathcal{P}(A)=\{\emptyset,\{a\},\{b\},\{a,b\}\}.
\]

Note the difference between an element and a subset:

- `a ∈ A`: `a` is an element of `A`.
- `{a} ⊆ A`: the set containing only `a` is a subset of `A`.
- `{a} ∈ P(A)`: the set `{a}` is an element of the power set.

The following two statements are equivalent by definition of the power set:

\[
X\in\mathcal{P}(A)\quad\Longleftrightarrow\quad X\subseteq A.
\]

One should not write `a ∈ P(A)` simply because `a ∈ A`; an element of `P(A)` must be a subset of `A`. To say that the singleton set `{a}` belongs to `P(A)`, one must write `{a} ∈ P(A)`.

## 2. The empty set and the original set always belong to the power set

For every set `A`, we have:

\[
\emptyset\subseteq A\qquad\text{and}\qquad A\subseteq A.
\]

Therefore:

\[
\emptyset\in\mathcal{P}(A),\qquad A\in\mathcal{P}(A).
\]

These two cases still hold when `A` is empty. If `A = ∅`, the only subset of `A` is `∅` itself, so:

\[
\mathcal{P}(\emptyset)=\{\emptyset\}.
\]

Thus `P(∅)` has one element. One must distinguish `∅` and `{∅}`:

- `∅` is the set with no elements.
- `{∅}` is the set with exactly one element, and that element is the empty set.

This example often helps avoid confusing a set with the set containing that set.

## 3. Number of subsets of a finite set

If `A` has `n` distinct elements, each element has exactly two independent choices:

1. Present in the subset.
2. Not present in the subset.

Because there are `n` independent binary choices, the number of subsets is:

\[
|\mathcal{P}(A)|=2^n.
\]

Examples:

| Number of elements in `A` | Number of subsets `2^n` |
|---:|---:|
| 0 | 1 |
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 10 | 1,024 |
| 20 | 1,048,576 |
| 30 | 1,073,741,824 |

With `A = {a,b,c}`, we have eight subsets:

\[
\begin{aligned}
\mathcal{P}(A)=\{&\emptyset,\{a\},\{b\},\{c\},\\
&\{a,b\},\{a,c\},\{b,c\},\{a,b,c\}\}.
\end{aligned}
\]

### Why is the formula `2^n`?

It can be proved by induction on `n`.

- **Base case:** if `n = 0`, the empty set has only one subset, which is `∅`. We have `1 = 2^0`.
- **Inductive step:** assume a set with `n` elements has `2^n` subsets. Add one new element `x`. Each old subset generates exactly two new subsets: one not containing `x`, and one with `x` added. Therefore the new number of subsets is `2 × 2^n = 2^(n+1)`.

By induction, every finite set with `n` elements has `2^n` subsets.

## 4. Power sets and the inclusion relation

The power set directly reflects the subset relation. If `A ⊆ B`, every subset of `A` is also a subset of `B`. Therefore:

\[
A\subseteq B\quad\Rightarrow\quad\mathcal{P}(A)\subseteq\mathcal{P}(B).
\]

The converse also holds:

\[
\mathcal{P}(A)\subseteq\mathcal{P}(B)\quad\Rightarrow\quad A\subseteq B.
\]

To see this, take an arbitrary element `a ∈ A`. Then the singleton set `{a}` is a subset of `A`, so `{a} ∈ P(A)`. Since `P(A) ⊆ P(B)`, we have `{a} ∈ P(B)`, meaning `{a} ⊆ B`. It follows that `a ∈ B`. Since `a` was chosen arbitrarily, `A ⊆ B`.

Thus:

\[
\boxed{A\subseteq B\quad\Longleftrightarrow\quad\mathcal{P}(A)\subseteq\mathcal{P}(B)}.
\]

A consequence is:

\[
\mathcal{P}(A)=\mathcal{P}(B)\quad\Longleftrightarrow\quad A=B.
\]

If `A` is a proper subset of `B`, i.e., `A ⊂ B`, then `P(A)` is also a proper subset of `P(B)`. An element `x ∈ B \ A` creates the set `{x}` which belongs to `P(B)` but does not belong to `P(A)`.

## 5. Set operations on power sets

For two sets `A` and `B`, some useful relations are:

### Intersection

\[
\mathcal{P}(A\cap B)=\mathcal{P}(A)\cap\mathcal{P}(B).
\]

A set `X` belongs to the left-hand side if and only if `X ⊆ A ∩ B`, which means `X ⊆ A` and `X ⊆ B`. That is equivalent to `X` belonging to both `P(A)` and `P(B)`.

### Union

We always have:

\[
\mathcal{P}(A)\cup\mathcal{P}(B)
\subseteq\mathcal{P}(A\cup B).
\]

If `X ⊆ A` or `X ⊆ B`, obviously `X ⊆ A ∪ B`. However, the converse does not hold in general: a subset of `A ∪ B` can simultaneously contain elements from `A` and `B`, and thus not be a subset of `A` alone or `B` alone.

For example, `A = {1}` and `B = {2}`. Then `{1,2} ∈ P(A ∪ B)`, but `{1,2}` does not belong to `P(A) ∪ P(B)`.

Equality occurs when one of the two sets is a subset of the other:

\[
\mathcal{P}(A)\cup\mathcal{P}(B)=\mathcal{P}(A\cup B)
\]

if `A ⊆ B` or `B ⊆ A`.

### Difference

\[
\mathcal{P}(A)\cap\mathcal{P}(B)
=\mathcal{P}(A\cap B).
\]

Therefore, a set belonging to `P(A)` but not belonging to `P(B)` is a subset of `A` that is not a subset of `B`. We can write:

\[
\mathcal{P}(A)\setminus\mathcal{P}(B)
=\{X\subseteq A\mid X\nsubseteq B\}.
\]

## 6. Iterated power sets and sets of sets

Because the elements of `P(A)` are sets, we can continue taking the power set of the power set itself:

\[
\mathcal{P}(\mathcal{P}(A)).
\]

This is the set containing all subsets of `P(A)`, i.e., families of subsets of `A`.

For example, if `A = {a}`, then:

\[
\mathcal{P}(A)=\{\emptyset,\{a\}\}.
\]

The power set of this set is:

\[
\mathcal{P}(\mathcal{P}(A))=
\{\emptyset,\{\emptyset\},\{\{a\}\},\{\emptyset,\{a\}\}\}.
\]

Here there are multiple layers of curly braces because each layer represents a different set. For instance, `{a}` is an element of `P(A)`, whereas `{{a}}` is a singleton set containing `{a}` and is an element of `P(P(A))`.

If `|A| = n` is finite, then:

\[
|\mathcal{P}(\mathcal{P}(A))|=2^{2^n}.
\]

The count grows very quickly even when `n` is still small. With `n = 3`, `P(A)` has 8 elements and `P(P(A))` has `2^8 = 256` elements.

## 7. Power sets and Cartesian products

The two structures `P(A × B)` and `P(A) × P(B)` are not the same.

- `P(A × B)` is the set of all subsets of the set of ordered pairs `(a,b)`.
- `P(A) × P(B)` is the set of pairs `(X,Y)`, where `X ⊆ A` and `Y ⊆ B`.

An element of the first structure is an arbitrary relation between `A` and `B`. An element of the second structure is a pair consisting of two subsets, one from each domain.

For example, let `A = {a}` and `B = {1}`. Then `A × B = {(a,1)}` and:

\[
\mathcal{P}(A\times B)=\{\emptyset,\{(a,1)\}\}.
\]

Meanwhile:

\[
\mathcal{P}(A)\times\mathcal{P}(B)
=\{(\emptyset,\emptyset),\;(\emptyset,\{1\}),\;(\{a\},\emptyset),\;(\{a\},\{1\})\}.
\]

These two sets differ in element type and number of elements. For finite `|A|=m`, `|B|=n`:

\[
|\mathcal{P}(A\times B)|=2^{mn},
\qquad
|\mathcal{P}(A)\times\mathcal{P}(B)|=2^m\cdot2^n=2^{m+n}.
\]

One should not distribute the power set over the Cartesian product as if these two expressions were identical.

## 8. Power sets and characteristic functions

Each subset `X ⊆ A` can be represented by a characteristic function:

\[
\chi_X:A\rightarrow\{0,1\},
\]

where:

\[
\chi_X(a)=
\begin{cases}
1,&a\in X,\\
0,&a\notin X.
\end{cases}
\]

Each subset uniquely determines a characteristic function, and conversely, each function from `A` to `{0,1}` determines a subset consisting of elements assigned the value 1. Therefore, there is a one-to-one correspondence between `P(A)` and the set of functions `A → {0,1}`:

\[
\mathcal{P}(A)\cong\{f\mid f:A\rightarrow\{0,1\}\}.
\]

If `A` has `n` elements, each function has `n` input positions and each position has two choice values, so the number of functions is `2^n`. This is another perspective for understanding the subset count formula.

In programs, characteristic functions can be stored using Boolean arrays or bitmasks. Bit `1` indicates the element is selected; bit `0` indicates the element is not selected.

## 9. Representing power sets with bitmasks

For a finite set with `n` elements indexed from `0` to `n-1`, each subset corresponds to an `n`-bit binary mask. The `i`-th bit equals 1 when the element at position `i` belongs to the subset.

For example, given `A = {a,b,c}` and the convention that the lowest bit corresponds to `a`:

| Bitmask | Subset |
|---|---|
| `000` | `∅` |
| `001` | `{a}` |
| `010` | `{b}` |
| `011` | `{a,b}` |
| `100` | `{c}` |
| `101` | `{a,c}` |
| `110` | `{b,c}` |
| `111` | `{a,b,c}` |

All subsets can be enumerated by iterating through integers from `0` to `2^n - 1` and checking each bit.

```java
import java.util.ArrayList;
import java.util.List;

public class PowerSetExample {
    // values must contain distinct elements; n is limited to 20 here.
    static <T> List<List<T>> powerSet(List<T> values) {
        int n = values.size();
        if (n > 20) {
            throw new IllegalArgumentException("Too many elements to enumerate");
        }

        int subsetCount = 1 << n;
        List<List<T>> result = new ArrayList<>(subsetCount);

        for (int mask = 0; mask < subsetCount; mask++) {
            List<T> subset = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                if ((mask & (1 << i)) != 0) {
                    subset.add(values.get(i));
                }
            }
            result.add(subset);
        }

        return result;
    }
}
```

The function assumes the input list contains no duplicate elements, because a mathematical set has no duplicates. The limit `n ≤ 20` in the example is meant to avoid creating an excessively large result list and ensure the bit shift `1 << n` stays within a safe usage range here.

If each subset is built by checking up to `n` bits, the enumeration time is `O(n·2^n)`. The number of subsets itself is `2^n`, so merely outputting all subsets already requires time at least proportional to the output size. Memory to store all subsets can also grow exponentially; if only iteration is needed, one can generate each subset one at a time instead of storing all of them simultaneously.

## 10. Applications of power sets in computer science

### Configuration spaces

Suppose an application has `n` independent toggleable features. Each configuration is a subset of the feature set. Therefore the number of possible configurations is `2^n`. As `n` grows, testing all configurations quickly becomes infeasible.

### Permission sets and roles

If a system has a permission set `Permissions`, a role can be modeled by a subset of `Permissions`. The set of all possible roles can be represented by `P(Permissions)`. With `n` permissions, there are `2^n` possible permission groups, including the group with no permissions.

### Brute-force search and optimization problems

In an element-selection problem, each candidate choice is a subset of the input set. If there are `n` elements, an algorithm trying every subset may need to examine `2^n` choices. This is a common source of exponential time complexity in brute-force algorithms.

For example, the subset sum problem asks whether there exists any subset whose sum equals a target value. The naive brute-force approach iterates over every element of `P(A)` and computes the sum of that subset. If each sum computation iterates over up to `n` elements, the time can be `O(n·2^n)`.

### Relations and graphs

A relation from `A` to `B` is a subset of the Cartesian product `A × B`. Therefore, the set of all relations from `A` to `B` is precisely `P(A × B)`. For a graph with vertex set `V`, the edge set of a simple undirected graph can be chosen from suitable vertex pairs; the set of all edge choices is a subset structure of candidate edges.

Thus, the power set is not just an abstract definition. It describes the space of possible choices, configurations, relations, and states.

## 11. Power sets of infinite sets and Cantor's theorem

For finite sets, the number of elements in the power set is `2^n`. For infinite sets, we use the concept of cardinality to compare set sizes.

Cantor's theorem states that for any set `A`, its power set has strictly greater cardinality than the original set:

\[
|A|<|\mathcal{P}(A)|.
\]

The proof idea consists of two parts:

1. We can map each element `a ∈ A` to the singleton set `{a} ∈ P(A)`, so there is an injective mapping from `A` into `P(A)`.
2. There exists no surjective mapping from `A` onto `P(A)`.

To see the second part, suppose there is a surjective function `f:A → P(A)`. Consider the set:

\[
D=\{a\in A\mid a\notin f(a)\}.
\]

Since `D ⊆ A`, we have `D ∈ P(A)`. Because `f` is surjective, there must exist `d ∈ A` such that `f(d)=D`. Does `d` belong to `D`?

- If `d ∈ D`, by definition of `D`, we have `d ∉ f(d) = D`, a contradiction.
- If `d ∉ D`, by definition of `D`, we have `d ∈ f(d) = D`, also a contradiction.

No such surjective function can exist. Combined with the injective mapping above, we conclude `P(A)` has strictly greater cardinality than `A`.

A consequence is that there is no set of largest cardinality: for any set, its power set always has greater cardinality. This is a foundational result of set theory.

## 12. Common misconceptions

**Confusing an element of a set with an element of the power set.** If `a ∈ A`, then `{a} ∈ P(A)`. One cannot automatically conclude `a ∈ P(A)` because the elements of the power set are subsets.

**Forgetting the empty set and the original set itself.** Both `∅` and `A` are always elements of `P(A)`. For `A = ∅`, `P(A) = {∅}`, not `∅`.

**Counting the number of subsets as `n` instead of `2^n`.** Each element has two independent choices: selected or not selected. Therefore the number of subsets grows exponentially.

**Assuming the power set of a union equals the union of the power sets.** In general, we only have `P(A) ∪ P(B) ⊆ P(A ∪ B)`. A subset of the union can contain elements from both sets.

**Confusing `P(A × B)` with `P(A) × P(B)`.** One contains subsets of pairs; the other contains pairs of two subsets. Their element types and cardinalities differ.

**Assuming all subsets of an infinite set can be enumerated by a finite loop.** The formula `2^n` applies directly to finite sets. For infinite sets, arguments about cardinality and set theory theorems must be used.

## 13. Procedure for solving power set problems

When encountering a problem involving `P(A)`, follow these steps:

1. **Identify the base set:** clearly state the elements and domain of `A`.
2. **Identify elements of the power set:** each element to consider is a set `X`, not a single element of `A`.
3. **Convert to a subset relation:** use `X ∈ P(A) ⇔ X ⊆ A`.
4. **If the set is finite, count choices:** each element is either chosen or not chosen, leading to `2^n` subsets.
5. **If comparing two power sets:** use the relation `A ⊆ B ⇔ P(A) ⊆ P(B)`.
6. **If set operations are involved:** verify each identity by taking an arbitrary set `X` and converting the condition into an inclusion relation.
7. **If implementing:** choose a bitmask or suitable structure while accounting for exponential output size.

## 14. Self-check

1. If `A = {1,2}`, list `P(A)` and state its number of elements.
2. What is `P(∅)`? Why is `P(∅)` not equal to `∅`?
3. If `A ⊆ B`, what relation always holds between `P(A)` and `P(B)`?
4. Is `P(A ∪ B) = P(A) ∪ P(B)` in every case? Give a counterexample.
5. How many subsets does a set with 8 distinct elements have?
6. Why is the set of all relations from `A` to `B` equal to `P(A × B)`?
7. For a set with 20 elements, why can storing all subsets consume a lot of memory?
8. What is the core statement of Cantor's theorem about `P(A)`?

**Suggested answers:**

1. `P(A) = {∅, {1}, {2}, {1,2}}`; it has 4 elements.
2. `P(∅) = {∅}` because the empty set has exactly one subset, which is itself. `P(∅)` contains one element, whereas `∅` contains no elements.
3. `P(A) ⊆ P(B)` because every subset of `A` is also a subset of `B`.
4. No. With `A={1}`, `B={2}`, the set `{1,2}` belongs to `P(A∪B)` but does not belong to `P(A)∪P(B)`.
5. `2^8 = 256` subsets.
6. A relation from `A` to `B` is any subset of `A × B`.
7. There are `2^20 = 1,048,576` subsets; each subset also needs memory to store its contents or representation.
8. For every set `A`, the power set `P(A)` has strictly greater cardinality than `A`.

## Conclusion

The power set `P(A)` is the set consisting of all subsets of `A`, including the empty set and `A` itself. For a finite set with `n` elements, it has `2^n` elements; the inclusion relation is preserved under taking power sets: `A ⊆ B` if and only if `P(A) ⊆ P(B)`. The power set also connects to characteristic functions, bitmasks, relations, and configuration spaces. In computer science, this structure serves both as a tool for modeling choices and as an explanation for the exponential growth of many brute-force algorithms; for infinite sets, Cantor's theorem states that the power set always has strictly greater cardinality than the original set.