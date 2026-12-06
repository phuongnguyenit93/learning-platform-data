# Upper bounds, lower bounds, supremum, and infimum

When comparing elements in an ordered set, we often want to find elements that lie above or below a given group of elements. An **upper bound** is an element greater than or equal to every element in the group; a **lower bound** is an element less than or equal to every element in the group. Among those bounds, the **supremum** (or least upper bound) is the smallest upper bound, while the **infimum** (or greatest lower bound) is the largest lower bound.

These concepts extend finding the maximum and minimum values. The supremum may not belong to the set under consideration, and a set may have upper bounds yet have no supremum in the underlying set. They appear in limit analysis, inclusion relations, union/intersection operations, type systems, dataflow analysis, and lattice structures in computer science.

## 1. Order relations and the subset under consideration

A partially ordered set is a pair `(P, ≤)`, where `P` is a set of elements and `≤` is a partial order relation. This relation has three properties:

- **Reflexivity:** `a ≤ a` for all `a ∈ P`.
- **Antisymmetry:** if `a ≤ b` and `b ≤ a`, then `a = b`.
- **Transitivity:** if `a ≤ b` and `b ≤ c`, then `a ≤ c`.

The symbol `≤` is just a generic name for an order relation; it is not necessarily the usual numerical order. For example:

- On integers, `≤` is the order by value.
- On the set of subsets of `U`, the relation `⊆` is the order by inclusion.
- On positive integers, the “divisibility” relation is a partial order if we define `a ⪯ b` when `a | b`.

We consider a subset `S ⊆ P`. Bounds of `S` are always understood relative to the underlying set and the order relation being used. The same set of elements can have different bounds when placed in different underlying sets.

## 2. Upper bound

An element `u ∈ P` is an **upper bound** of `S` if every element of `S` is less than or equal to `u`:

\[
\boxed{\forall s\in S,\quad s\le u.}
\]

The set of all upper bounds of `S` can be denoted:

\[
UB(S)=\{u\in P\mid \forall s\in S,\ s\le u\}.
\]

A set can have multiple upper bounds. For example, for `S={1,2,3}` in the usual order on `ℤ`, the numbers `3,4,5,...` are all upper bounds. An upper bound does not necessarily have to belong to `S`.

In a partial order, “lying above” may not be comparable with every other element. The upper bound condition still requires `s ≤ u` for each `s`; it is not enough that `u` merely appears large under an intuitive interpretation.

## 3. Lower bound

An element `l ∈ P` is a **lower bound** of `S` if it is less than or equal to every element of `S`:

\[
\boxed{\forall s\in S,\quad l\le s.}
\]

The set of all lower bounds is:

\[
LB(S)=\{l\in P\mid \forall s\in S,\ l\le s\}.
\]

For example, for `S={1,2,3}` in `ℤ`, every integer not greater than 1 is a lower bound. The number `1` is also a lower bound even though it belongs to `S`.

A set can have multiple lower bounds. Just like upper bounds, a lower bound does not necessarily belong to the set under consideration.

## 4. Least upper bound: supremum

The supremum of `S`, denoted `sup S`, is the smallest upper bound under the order relation. Specifically, `u*` is the supremum if:

1. `u*` is an upper bound of `S`.
2. `u*` is less than or equal to every other upper bound of `S`.

Written in notation:

\[
\boxed{
u^*=\sup S
\iff
u^*\in UB(S)\ \land\ \forall u\in UB(S),\ u^*\le u.
}
\]

In the usual order of real numbers, this is the least upper bound. If `S={1,2,3}`, the set of upper bounds is `{3,4,5,...}` in `ℤ`, and:

\[
\sup S=3.
\]

Important point: `sup S` is not required to belong to `S`. For `S=(0,1)` in `ℝ`, every number `u≥1` is an upper bound and the least upper bound is 1:

\[
\sup(0,1)=1,
\]

yet `1∉(0,1)`.

## 5. Greatest lower bound: infimum

The infimum of `S`, denoted `inf S`, is the largest lower bound. An element `l*` is the infimum if:

1. `l*` is a lower bound of `S`.
2. Every other lower bound of `S` is less than or equal to `l*`.

Written in notation:

\[
\boxed{
l^*=\inf S
\iff
l^*\in LB(S)\ \land\ \forall l\in LB(S),\ l\le l^*.
}
\]

For `S={1,2,3}` in `ℤ`, the greatest lower bound is 1, so `inf S=1`.

For the open interval `S=(0,1)` in `ℝ`, every number `l≤0` is a lower bound. The greatest lower bound is 0:

\[
\inf(0,1)=0,
\]

yet `0∉(0,1)`.

## 6. Table distinguishing the four concepts

| Concept | Condition | How to choose among candidates |
|---|---|---|
| Upper bound | `s ≤ u` for all `s ∈ S` | Any element satisfying the condition |
| Lower bound | `l ≤ s` for all `s ∈ S` | Any element satisfying the condition |
| Supremum `sup S` | Is an upper bound and `sup S ≤ u` for all upper bounds `u` | Smallest upper bound |
| Infimum `inf S` | Is a lower bound and `l ≤ inf S` for all lower bounds `l` | Largest lower bound |

Remember the comparison direction:

- Among the upper bounds, we look for the **smallest** element.
- Among the lower bounds, we look for the **largest** element.

“Least upper bound” (or supremum) does not mean a numerically exact bound or an arbitrarily chosen unique upper bound. It is the smallest upper bound under the order relation. Similarly, the infimum is the largest lower bound.

## 7. Relationship among supremum, infimum, maximum, and minimum

The **maximum** of `S` is an element `m ∈ S` such that `s ≤ m` for all `s ∈ S`. The **minimum** is an element `n ∈ S` such that `n ≤ s` for all `s ∈ S`.

If the maximum exists, it is also the supremum:

\[
\max S\text{ exists}\quad\Rightarrow\quad\sup S=\max S.
\]

If the minimum exists, it is also the infimum:

\[
\min S\text{ exists}\quad\Rightarrow\quad\inf S=\min S.
\]

The converse does not necessarily hold because the supremum or infimum may not belong to `S`.

Example with `S=(0,1)`:

- `sup S=1`, but there is no maximum because `1∉S`.
- `inf S=0`, but there is no minimum because `0∉S`.

With `T=[0,1]`:

- `sup T=max T=1`.
- `inf T=min T=0`.

Therefore, one must not equate “supremum” with “greatest element”, or “infimum” with “least element”.

## 8. Examples on the real numbers

Consider some subsets of `ℝ` under the usual order:

| Set `S` | `UB(S)` | `LB(S)` | `sup S` | `inf S` | Has max/min? |
|---|---|---|---:|---:|---|
| `{1,2,3}` | `[3,+∞)` | `(-∞,1]` | 3 | 1 | Has max 3, min 1 |
| `(0,1)` | `[1,+∞)` | `(-∞,0]` | 1 | 0 | No max/min |
| `[0,1)` | `[1,+∞)` | `(-∞,0]` | 1 | 0 | Has min 0, no max |
| `(0,1]` | `[1,+∞)` | `(-∞,0]` | 1 | 0 | Has max 1, no min |
| `{x∈ℝ | x<5}` | `[5,+∞)` | No lower bound in `ℝ` | 5 | Does not exist in `ℝ` | No max/min |

The example `S=(0,1)` illustrates the case where the supremum and infimum exist but are not attained. The example `{x∈ℝ | x<5}` has supremum 5, but is not bounded below in `ℝ`, so it has no finite infimum in `ℝ`.

For a non-empty set bounded above in `ℝ`, the completeness of the real number system guarantees that the supremum exists in `ℝ`. Similarly, a non-empty set bounded below has an infimum in `ℝ`. This property does not hold for every ordered set.

## 9. A bounded set in `ℚ` with no supremum in `ℚ`

Consider the set of rational numbers:

\[
S=\{q\in\mathbb{Q}\mid q>0,\ q^2<2\}.
\]

The set `S` is non-empty and bounded above in `ℚ`, for example 2 is an upper bound. In `ℝ`, the supremum of `S` is `√2`.

However, `√2` does not belong to `ℚ`. There is no rational number that is the least upper bound of `S`: if a rational number `r` is greater than `√2`, we can find a rational number smaller than `r` yet still greater than `√2`; if `r` is less than `√2`, it is not an upper bound. Thus `S` has no supremum in the underlying set `ℚ`.

This example shows that the existence of the supremum depends on the underlying set. The same set of rational numbers has a supremum when viewed as a subset of `ℝ`, yet has no supremum when bounds are only allowed to lie in `ℚ`.

## 10. Upper and lower bounds in the inclusion order

Given a base set `U` and consider the set of all subsets `P(U)`, with the order relation being inclusion `⊆`. Take a non-empty family `F ⊆ P(U)`.

A set `C ⊆ U` is an upper bound of `F` if:

\[
\forall X\in F,\quad X\subseteq C.
\]

That means `C` contains all sets in the family `F`. The least upper bound is precisely the union:

\[
\boxed{\sup F=\bigcup_{X\in F}X.}
\]

Similarly, `D ⊆ U` is a lower bound if:

\[
\forall X\in F,\quad D\subseteq X.
\]

It must lie inside every set of the family. The greatest lower bound is precisely the intersection:

\[
\boxed{\inf F=\bigcap_{X\in F}X.}
\]

For example, given `U={1,2,3,4}` and:

\[
F=\{\{1,2\},\{2,3\}\}.
\]

Then:

\[
\sup F=\{1,2,3\},\qquad \inf F=\{2\}.
\]

Every upper bound must contain `{1,2,3}`; the union is the smallest set that can do that. Every lower bound must be a subset of `{2}`; the intersection is the largest set that can lie inside both sets.

## 11. Bounds in the divisibility relation

On the set of positive integers, define the partial order `a ⪯ b` when `a` divides `b`, i.e., `a | b`.

For `S={2,3}`:

- Upper bounds are the positive common multiples of 2 and 3: `6,12,18,...`.
- The supremum is the least common multiple: `lcm(2,3)=6`.
- Lower bounds are the positive common divisors: only `1`.
- The infimum is the greatest common divisor: `gcd(2,3)=1`.

Therefore, in the divisibility order:

\[
\sup\{2,3\}=\operatorname{lcm}(2,3)=6,
\]

\[
\inf\{2,3\}=\operatorname{gcd}(2,3)=1.
\]

This example shows that the supremum is not necessarily the smallest number under numerical order in every comparison. Here the order is the divisibility relation; the supremum is the least common multiple by numerical value, while the infimum is the greatest common divisor.

## 12. Uniqueness of supremum and infimum

If a supremum exists in a partially ordered set, it is unique. Suppose `u` and `v` are both suprema of `S`.

- Because `u` is a supremum and `v` is also an upper bound, `u ≤ v`.
- Because `v` is a supremum and `u` is also an upper bound, `v ≤ u`.
- Because the order relation is antisymmetric, `u = v`.

A similar argument proves that the infimum, if it exists, is also unique.

Note that the set of upper bounds or the set of lower bounds can contain many elements, yet the least element of the set of upper bounds or the greatest element of the set of lower bounds can have at most one.

## 13. Bounds in partially ordered sets

In a total order, every pair of elements is comparable. In a partial order, there can be two incomparable elements. Therefore, one cannot simply arrange elements into an increasing sequence and pick the first/last element.

For example, consider `P({a,b})` with the inclusion relation. The two sets `{a}` and `{b}` are incomparable:

\[
\{a\}\nsubseteq\{b\},\qquad
\{b\}\nsubseteq\{a\}.
\]

Even so, they still have a supremum of `{a,b}` and an infimum of `∅`:

\[
\sup\{\{a\},\{b\}\}=\{a,b\},
\]

\[
\inf\{\{a\},\{b\}\}=\emptyset.
\]

This illustrates why the definition of supremum/infimum must use the order relation, rather than relying only on the intuition of “largest number” or “smallest number”.

## 14. Connection to lattices

A **lattice** is a partially ordered set in which every pair of elements has a supremum and an infimum. For two elements `a,b`, it is common to denote:

\[
a\vee b=\sup\{a,b\},\qquad
a\wedge b=\inf\{a,b\}.
\]

`a ∨ b` is called the join, while `a ∧ b` is called the meet.

Examples:

- In the lattice of subsets `P(U)`, join is union `A ∪ B`, and meet is intersection `A ∩ B`.
- In the divisibility order on positive integers, join is `lcm(a,b)`, and meet is `gcd(a,b)`.
- In the usual numerical order on `ℝ`, for every pair `a,b`, join is `max(a,b)` and meet is `min(a,b)`.

A lattice does not necessarily have a supremum and infimum for every arbitrary subset; rather, the basic definition only requires them to exist for every pair of elements. A **complete lattice** is a lattice in which every subset has a supremum and an infimum, including the empty set and infinite subsets. For the empty set, the supremum is the least element `⊥` (if any) and the infimum is the greatest element `⊤` (if any). In `P(U)`, these two elements are `∅` and `U`, respectively.

This distinction is important: from the fact that every pair has a join/meet, one cannot automatically conclude that every infinite subset also has a supremum and an infimum.

## 15. Applications in computer science

### Type systems and common types

In a type system with an order relation representing the subtype relation, a type can be an upper bound of multiple types if it is a parent type or a general type capable of holding values of those types. The supremum can be used to find the least general common type. Depending on the type system, a join may not exist or may have multiple equivalent representations; in that case the language must specify how to choose or represent the union type.

### Dataflow analysis

In static analysis, the data state at a program point can be modeled by an element of a lattice. When multiple control branches merge, the join operation combines information from the branches into an encompassing state. For instance, if the abstract domain is the set of known properties, the join can be union or intersection depending on how the order and meaning of information are defined.

Using a lattice ensures that the combining operation has necessary properties such as commutativity, associativity, and idempotence, thereby supporting iterative analysis algorithms converging to a fixed point.

### Permissions and feature sets

If permission states are ordered by the inclusion relation, the supremum of two permission sets is their union, i.e., the permission set containing every permission present in either state. The infimum is the intersection, i.e., the permissions common to both states. This is the mathematical way of modeling; the system policy must decide whether to use union or intersection in each situation to avoid granting unintended permissions.

## 16. Finding bounds in a finite poset

For a finite underlying set `P`, the order relation can be stored via a matrix or a checking function `leq(a,b)`. To find the supremum of a subset `S`:

1. List all `u ∈ P` and keep the elements satisfying `s ≤ u` for all `s ∈ S`. This is the list of upper bounds.
2. Among the upper bounds, find an element `u*` satisfying `u* ≤ v` for all upper bounds `v`.
3. If no such element exists, the supremum does not exist in `P`.

To find the infimum, proceed symmetrically:

1. Keep `l ∈ P` satisfying `l ≤ s` for all `s ∈ S`.
2. Among the lower bounds, find `l*` satisfying `v ≤ l*` for all lower bounds `v`.
3. If no such element exists, the infimum does not exist in `P`.

Pseudocode to find the supremum:

```text
upperBounds = []
for u in P:
    if every s in S satisfies leq(s, u):
        upperBounds.add(u)

for u in upperBounds:
    if every v in upperBounds satisfies leq(u, v):
        return u

return NO_SUPREMUM
```

If there are `|P|=N` elements, `|S|=m`, and each order check takes `O(1)`, the step of finding upper bounds takes `O(Nm)`. The step of finding the least element in the set of upper bounds takes at most `O(N²)`. This is a simple brute-force method; specialized representations such as lattices, trees, or divisibility orders can allow computing join/meet more efficiently.

## 17. Common mistakes

**Confusing upper bound with supremum.** A set can have multiple upper bounds; the supremum is the smallest upper bound among them.

**Confusing supremum with maximum.** The supremum does not need to belong to the set. For `(0,1)`, the supremum is 1, yet the set has no greatest element.

**Confusing infimum with minimum.** The infimum can lie outside the set. For `(0,1)`, the infimum is 0, yet the set has no least element.

**Failing to state the underlying set.** A subset of `ℚ` can have a supremum in `ℝ` yet have none in `ℚ`. Bounds are only allowed to belong to the chosen underlying set.

**Using numerical intuition in a partial order.** In an inclusion or divisibility order, “larger” means according to the relation under consideration, not necessarily by usual numerical value or size.

**Assuming every subset has a supremum and an infimum.** That holds in a complete lattice and for suitable non-empty, bounded subsets in `ℝ`, but does not hold in every poset.

**Confusing a lattice with a complete lattice.** A lattice requires join and meet for every pair; a complete lattice requires supremum and infimum for every subset.

## 18. Procedure for solving bound problems

When needing to find upper bounds, lower bounds, supremum, or infimum, follow this sequence:

1. **State the underlying set and order:** identify which elements are allowed to serve as bounds and which relation `≤` is being used.
2. **Write the bound condition:** an upper bound must satisfy `s ≤ u` for all `s`; a lower bound must satisfy `l ≤ s` for all `s`.
3. **List the bounds:** find all or describe the set of upper/lower bounds.
4. **Select the tightest bound:** find the smallest upper bound or the largest lower bound under the order relation itself.
5. **Check set membership:** if the supremum belongs to `S`, it is the maximum; if the infimum belongs to `S`, it is the minimum.
6. **Check existence:** if no candidate satisfies the definition in the underlying set, conclude that it does not exist in that underlying set.
7. **Cross-check structure:** if the order is inclusion, try union/intersection; if it is divisibility, try lcm/gcd; if it is numerical order, examine limits and domain completeness.

## 19. Self-check

1. For `S={2,4,6}` in `ℤ` under the usual order, name some upper bounds, some lower bounds, the supremum, and the infimum.
2. For `S=(2,5)` in `ℝ`, what are the supremum and infimum? Does the set have a maximum or minimum?
3. If `sup S` exists, must it belong to `S`? Give an example.
4. In `P(U)` with the inclusion order, what are the join and meet of two sets `A,B`?
5. In the divisibility order on positive integers, what are the supremum and infimum of `{4,6}`?
6. Why can a subset of `ℚ` be bounded above yet have no supremum in `ℚ`?
7. In what existence requirement does a lattice differ from a complete lattice?
8. For a finite poset, describe how to check whether an element is the supremum of `S`.

**Suggested answers:**

1. Upper bounds: 6, 7, 8, ...; lower bounds: ..., 0, 1, 2; `sup S=6`, `inf S=2`.
2. `sup S=5`, `inf S=2`; there is no maximum or minimum because the two endpoints do not belong to the open interval.
3. No. For `S=(0,1)`, `sup S=1`, yet `1∉S`.
4. Join is `A∪B`; meet is `A∩B`.
5. Upper bounds are common multiples; supremum is `lcm(4,6)=12`. Lower bounds are common divisors; infimum is `gcd(4,6)=2`.
6. For example, `S={q∈ℚ | q>0, q²<2}` has supremum `√2` in `ℝ`, yet `√2∉ℚ`; no rational number is the supremum of this set.
7. A lattice requires join and meet for every pair of elements; a complete lattice requires supremum and infimum for every subset.
8. Check that the element is an upper bound of every element of `S`, then check that it is less than or equal to every other upper bound in the poset.

## Conclusion

Upper bounds and lower bounds describe elements lying above or below an entire subset under an order relation. The supremum is the smallest upper bound; the infimum is the largest lower bound. They do not necessarily belong to the set under consideration, so supremum/infimum must be distinguished from maximum/minimum. In the inclusion order, the two corresponding operations are union and intersection; in the divisibility order, they correspond to least common multiple and greatest common divisor. These concepts form the foundation of lattices and support modeling, dataflow analysis, type systems, and many structures in computer science.
