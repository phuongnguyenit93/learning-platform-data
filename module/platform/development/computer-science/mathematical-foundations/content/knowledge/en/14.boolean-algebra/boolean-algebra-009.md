# Unifying sets, propositional logic, and Boolean algebra

In the **Boolean Algebra** chapter, this lesson shows that operations on sets, connectives in propositional logic, and Boolean operations all obey the same algebraic law system. Union, intersection, and complement of sets correspond to OR, AND, and NOT of propositions; empty/universal values correspond to false/true. Viewing the three domains through the same structure helps prove identities using a unified set of rules and recognize the mathematical foundation of logic circuits, data queries, and conditionals in programs.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time it trains the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. Boolean algebra directly connects these topics: it provides the language for describing conditions, simplifying logical expressions, designing digital circuits, and reasoning about datasets.

After this lesson, learners can:

- Identify corresponding operations among set algebra, propositional logic, and Boolean algebra.
- State the axioms and basic laws of Boolean algebra.
- Represent a set by its characteristic function and explain why set operations become elementwise Boolean operations.
- Represent a propositional formula as a Boolean function on truth assignments.
- Explain the relationship between logical equivalence and equality in Boolean algebra.
- Convert and prove identities across the three representations.
- Understand how Boolean ordering corresponds to set inclusion and logical entailment.
- Apply Boolean laws to logic circuits, program conditionals, and data queries.

## 1. Three representation domains, one structural type

We commonly encounter three kinds of objects:

1. **Sets:** a subset `A` of a universe `U`, manipulated by union, intersection, and complement.
2. **Propositions:** a statement having value true or false, combined by OR, AND, and NOT.
3. **Boolean values:** elements of the set `{0,1}`, manipulated by OR, AND, and negation.

These objects have different interpretations, yet the structure of their operations is identical:

| Set algebra on `U` | Propositional logic | Boolean algebra |
|---|---|---|
| Union `A ∪ B` | `P ∨ Q` (or) | `a ∨ b` |
| Intersection `A ∩ B` | `P ∧ Q` (and) | `a ∧ b` |
| Complement `U \ A` | `¬P` (not) | `¬a` or `a'` |
| Empty set `∅` | False proposition `⊥` | `0` |
| Universe `U` | True proposition `⊤` | `1` |
| Inclusion `A ⊆ B` | Semantic entailment `P ⇒ Q` | Ordering `a ≤ b` |

The correspondence is not merely naming. The operations satisfy the same laws such as commutativity, associativity, distributivity, identity elements, complements, and De Morgan's laws. Therefore, a valid proof in Boolean algebra can be interpreted as a set proof or a proof of logical equivalence.

## 2. What is a Boolean algebra?

A **Boolean algebra** is a structure:

\[
(B,\vee,\wedge,\neg,0,1),
\]

where `B` is a set of elements, `∨` and `∧` are two binary operations, `¬` is a unary operation, and `0` and `1` are two special elements. The operations satisfy the following basic laws for all `a,b,c∈B`.

**Commutativity:**

\[
a\vee b=b\vee a,\qquad a\wedge b=b\wedge a.
\]

**Associativity:**

\[
(a\vee b)\vee c=a\vee(b\vee c),
\]

\[
(a\wedge b)\wedge c=a\wedge(b\wedge c).
\]

**Distributivity:**

\[
a\wedge(b\vee c)=(a\wedge b)\vee(a\wedge c),
\]

\[
a\vee(b\wedge c)=(a\vee b)\wedge(a\vee c).
\]

**Identity elements:**

\[
a\vee0=a,\qquad a\wedge1=a.
\]

The dual boundary identities also hold:

\[
a\vee1=1,\qquad a\wedge0=0.
\]

**Complement:**

\[
a\vee\neg a=1,\qquad a\wedge\neg a=0.
\]

The above laws lead to other familiar identities:

**Idempotence:**

\[
a\vee a=a,\qquad a\wedge a=a.
\]

**Absorption:**

\[
a\vee(a\wedge b)=a,
\qquad a\wedge(a\vee b)=a.
\]

**Complements of 0 and 1:**

\[
\neg0=1,\qquad\neg1=0.
\]

**Double negation:**

\[
\neg(\neg a)=a.
\]

A Boolean algebra can equivalently be defined as a distributive lattice with a least element, a greatest element, and a complement for every element. In this approach, `∨` is the least upper bound operation and `∧` is the greatest lower bound operation under the lattice order.

## 3. Set algebra is a Boolean algebra

Given a universe `U`. Consider the power set:

\[
\mathcal P(U)=\{A\mid A\subseteq U\},
\]

which is the set consisting of all subsets of `U`. On `P(U)`, define:

- `A ∨ B := A ∪ B`.
- `A ∧ B := A ∩ B`.
- `¬A := U \ A`.
- `0 := ∅` and `1 := U`.

With these definitions, `(P(U),∪,∩, A ↦ U \ A,∅,U)` is a Boolean algebra.

For instance, the distributive law of intersection over union is:

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C).
\]

The complement laws are expressed via:

\[
A\cup(U\setminus A)=U,
\]

\[
A\cap(U\setminus A)=\varnothing.
\]

De Morgan's laws for sets:

\[
U\setminus(A\cup B)
=(U\setminus A)\cap(U\setminus B),
\]

\[
U\setminus(A\cap B)
=(U\setminus A)\cup(U\setminus B).
\]

These laws hold because an element is not in the union if and only if it belongs to neither set; an element is not in the intersection if and only if it is missing from at least one of the two sets.

### Example

Let `U={1,2,3,4,5}`, `A={1,2,4}`, and `B={2,3,4}`. Then:

\[
A\cup B=\{1,2,3,4\},
\]

\[
A\cap B=\{2,4\},
\]

\[
U\setminus A=\{3,5\}.
\]

The empty set acts as `0`, the universe acts as `1`; union behaves like OR, intersection behaves like AND, and complement behaves like NOT.

## 4. Characteristic functions: the bridge from sets to Booleans

Let `A⊆U`. The **characteristic function** of `A` is the function:

\[
\chi_A:U\to\{0,1\}
\]

defined by:

\[
\chi_A(x)=
\begin{cases}
1,&x\in A,\\
0,&x\notin A.
\end{cases}
\]

Each subset of `U` corresponds to exactly one characteristic function; conversely, each function from `U` into `{0,1}` defines a set consisting of the elements assigned value 1. Thus there is a bijection between `P(U)` and the set of functions `U→{0,1}`.

Set operations become pointwise Boolean operations:

\[
\chi_{A\cup B}(x)
=\chi_A(x)\vee\chi_B(x),
\]

\[
\chi_{A\cap B}(x)
=\chi_A(x)\wedge\chi_B(x),
\]

\[
\chi_{U\setminus A}(x)
=\neg\chi_A(x).
\]

Therefore, the correspondence `A ↦ χ_A` preserves the operations. This is a **Boolean algebra isomorphism** between the set algebra `P(U)` and the algebra of Boolean functions on `U`, in which operations on functions are applied pointwise for each input.

### Example check at an element

For `x∈U`, the proposition `x∈A∪B` is true when at least one of the two propositions `x∈A`, `x∈B` is true. Therefore:

\[
\chi_{A\cup B}(x)
=\chi_A(x)\vee\chi_B(x).
\]

If `x` belongs to both `A` and `B`, the two values on the right are `1∨1=1`. If `x` belongs to neither set, the result is `0∨0=0`. The remaining cases also match the definition of union.

## 5. Propositional logic and Boolean operations

In classical propositional logic, each proposition has one of two truth values:

\[
\mathbb B=\{0,1\},
\]

where `0` denotes false and `1` denotes true. The basic connectives are interpreted as follows:

- `P ∧ Q` is true when both `P` and `Q` are true.
- `P ∨ Q` is true when at least one of `P`, `Q` is true (inclusive OR).
- `¬P` is true when `P` is false.

Truth table:

| `P` | `Q` | `P ∧ Q` | `P ∨ Q` | `¬P` |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 1 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 0 |
| 1 | 1 | 1 | 1 | 0 |

These operations are precisely AND, OR, and NOT on `{0,1}`. If we write `a∧b` as the smaller of two bits and `a∨b` as the larger, we have:

\[
a\wedge b=\min(a,b),\qquad
a\vee b=\max(a,b).
\]

The two-element Boolean algebra is the truth-value model of classical propositional logic.

## 6. Propositional formulas as Boolean functions

A **truth assignment** for a set of propositional variables `V={p₁,...,pₙ}` is a function:

\[
v:V\to\{0,1\}.
\]

Each formula `φ` evaluates under an assignment to a value `v(φ)∈{0,1}`. Thus a formula determines a Boolean function:

\[
\widehat\varphi:\{0,1\}^n\to\{0,1\}.
\]

For example, with `φ=(p∧q)∨¬p`, the output value is computed by applying AND, OR, NOT to each assignment of `p,q`.

| `p` | `q` | `p ∧ q` | `¬p` | `(p ∧ q) ∨ ¬p` |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 1 | 1 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 0 | 0 |
| 1 | 1 | 1 | 0 | 1 |

Two formulas are called **logically equivalent** if they have the same truth value under every assignment:

\[
\varphi\equiv\psi
\quad\Longleftrightarrow\quad
\forall v,\;v(\varphi)=v(\psi).
\]

Therefore, when logically equivalent formulas are treated as the same element, the operations AND, OR, and NOT form a Boolean algebra. Operations on equivalence classes are well-defined because replacing a formula by an equivalent formula does not change the truth table of the result.

With a finite set of `n` variables, every Boolean function can be represented by a propositional formula, such as in disjunctive normal form (DNF). Therefore the algebra of formulas modulo logical equivalence corresponds to the algebra of Boolean functions on `n` variables.

## 7. Satisfying assignment sets: the bridge between logic and sets

Let `Ω` be the set of all truth assignments for a fixed set of propositional variables. For a formula `φ`, define the set of assignments that make the formula true:

\[
Sat(\varphi)=\{v\in\Omega\mid v(\varphi)=1\}.
\]

We call this the **satisfying set** of `φ`. Logical connectives turn into set operations:

\[
Sat(\varphi\vee\psi)
=Sat(\varphi)\cup Sat(\psi),
\]

\[
Sat(\varphi\wedge\psi)
=Sat(\varphi)\cap Sat(\psi),
\]

\[
Sat(\neg\varphi)
=\Omega\setminus Sat(\varphi).
\]

The false proposition has the empty satisfying set; the true proposition has all of `Ω` as its satisfying set:

\[
Sat(\bot)=\varnothing,\qquad Sat(\top)=\Omega.
\]

Hence propositional logic can be interpreted as a set algebra over the space of assignments. Two formulas are logically equivalent if and only if their satisfying sets are equal.

**Note:** with a finite set of variables, every subset of `Ω` can be described by a propositional formula (for example, taking the OR of the corresponding assignments). With an infinite set of variables while formulas remain finite, not every subset of the assignment space is necessarily the satisfying set of a finite formula. Nevertheless, the satisfying sets are still closed under union, intersection, and complement.

## 8. Correspondence between algebraic laws

The laws in the three domains have the same form. The following table places them side by side:

| Law | Sets | Logic | Boolean |
|---|---|---|---|
| Commutativity | `A∪B=B∪A` | `P∨Q≡Q∨P` | `a∨b=b∨a` |
| Commutativity | `A∩B=B∩A` | `P∧Q≡Q∧P` | `a∧b=b∧a` |
| Associativity | `(A∪B)∪C=A∪(B∪C)` | `(P∨Q)∨R≡P∨(Q∨R)` | `(a∨b)∨c=a∨(b∨c)` |
| Distributivity | `A∩(B∪C)=(A∩B)∪(A∩C)` | `P∧(Q∨R)≡(P∧Q)∨(P∧R)` | `a∧(b∨c)=(a∧b)∨(a∧c)` |
| Complement | `A∪Aᶜ=U` | `P∨¬P≡⊤` | `a∨¬a=1` |
| Complement | `A∩Aᶜ=∅` | `P∧¬P≡⊥` | `a∧¬a=0` |
| De Morgan | `(A∪B)ᶜ=Aᶜ∩Bᶜ` | `¬(P∨Q)≡¬P∧¬Q` | `¬(a∨b)=¬a∧¬b` |

To transfer a proof from one domain to another, replace the operations according to the correspondence table and preserve the reasoning structure. For example, a proof of De Morgan's law for sets can also be read as a proof of De Morgan's law for propositional logic.

## 9. Set inclusion, logical entailment, and Boolean order

In set algebra:

\[
A\subseteq B
\quad\Longleftrightarrow\quad
A\cap B=A.
\]

In general Boolean algebra, define the order:

\[
a\le b\quad\Longleftrightarrow\quad a\wedge b=a.
\]

Equivalently, `a≤b` when `a∨b=b`. This is a partial order on the Boolean algebra.

In propositional logic, semantic entailment is defined as:

\[
\varphi\models\psi
\]

if every assignment making `φ` true also makes `ψ` true. In terms of satisfying sets:

\[
\varphi\models\psi
\quad\Longleftrightarrow\quad
Sat(\varphi)\subseteq Sat(\psi).
\]

In the Boolean algebra of formula classes:

\[
[\varphi]\le[\psi]
\quad\Longleftrightarrow\quad
[\varphi]\wedge[\psi]=[\varphi].
\]

This is equivalent to `φ∧ψ` being equivalent to `φ`, or `φ⇒ψ` being a tautology. Thus, set inclusion and logical entailment are both manifestations of the same algebraic order.

### Example

Let `A` be the set of users with admin privileges and `B` be the set of users with system access. If every administrator has access, then `A⊆B`. In logic, this corresponds to:

\[
Admin(x)\Rightarrow CanAccess(x)
\]

holding for all users `x`. In Boolean algebra, the corresponding condition is:

\[
admin\wedge access=admin.
\]

## 10. Proving identities using Boolean laws

When two expressions belong to the same Boolean algebra, they can be proved equal by transforming one side into the other using known laws.

For example, prove:

\[
a\vee(a\wedge b)=a.
\]

This is the absorption law. It can be derived using distributivity and the identity element:

\[
\begin{aligned}
a\vee(a\wedge b)
&=(a\wedge1)\vee(a\wedge b)\\
&=a\wedge(1\vee b)\\
&=a\wedge1\\
&=a.
\end{aligned}
\]

In sets, the corresponding identity is:

\[
A\cup(A\cap B)=A.
\]

In logic:

\[
P\vee(P\wedge Q)\equiv P.
\]

A single proof has established three results thanks to the same algebraic laws.

### Using truth tables

For the two-element Boolean algebra, an identity can be verified by constructing a truth table for all input combinations. For example, with the absorption law:

| `a` | `b` | `a ∧ b` | `a ∨ (a ∧ b)` | `a` |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 0 | 0 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 1 |

The last two columns match in all cases, so the identity holds in the two-element Boolean algebra. For an arbitrary Boolean algebra, a two-element truth table does not replace a general algebraic proof; in that case, the axioms or a suitable model must be used.

## 11. Other logical operations constructed from AND, OR, and NOT

Many common connectives can be expressed in terms of the three basic operations:

**Implication:**

\[
P\Rightarrow Q\equiv\neg P\vee Q.
\]

**Biconditional equivalence:**

\[
P\Leftrightarrow Q
\equiv(P\wedge Q)\vee(\neg P\wedge\neg Q).
\]

**XOR (exclusive OR):**

\[
P\oplus Q
\equiv(P\wedge\neg Q)\vee(\neg P\wedge Q).
\]

In set algebra, the corresponding operations can be defined using union, intersection, and complement. For example, set difference:

\[
A\setminus B=A\cap B^c.
\]

The set XOR (symmetric difference) is:

\[
A\triangle B=(A\setminus B)\cup(B\setminus A).
\]

In Boolean algebra, the corresponding expressions are built from `∨`, `∧`, and `¬`. This shows that the three basic operations suffice to express many other operations.

## 12. Applications in digital logic circuits

A combinational logic circuit takes input bits and produces an output bit according to a Boolean function. Basic gates correspond to the operations:

```mermaid
flowchart LR
    A[Đầu vào a] --> AND[AND]
    B[Đầu vào b] --> AND
    AND --> O1[1 khi a và b đều bằng 1]
    C[Đầu vào a] --> OR[OR]
    D[Đầu vào b] --> OR
    OR --> O2[1 khi ít nhất một đầu vào bằng 1]
    E[Đầu vào a] --> NOT[NOT]
    NOT --> O3[Đảo 0 thành 1 và 1 thành 0]
```

Example Boolean function:

\[
F(a,b,c)=(a\wedge b)\vee(\neg a\wedge c).
\]

This expression selects `b` when `a=1`, and selects `c` when `a=0`. It is precisely the function of a 2-way selector (multiplexer) with select signal `a`.

| `a` | `b` | `c` | `a∧b` | `¬a∧c` | `F` |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 0 | 1 | 1 |
| 0 | 1 | 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 0 | 0 | 0 |
| 1 | 0 | 1 | 0 | 0 | 0 |
| 1 | 1 | 0 | 1 | 0 | 1 |
| 1 | 1 | 1 | 1 | 0 | 1 |

Boolean algebra enables simplifying expressions to reduce gate count, circuit depth, or implementation cost while preserving the input-output function.

## 13. Applications in program conditionals and data queries

Conditional expressions in programs are typically Boolean expressions. Example:

```text
can_access = is_admin OR (is_owner AND is_active)
```

The expression has the same structure as:

\[
Admin\vee(Owner\wedge Active).
\]

If a business rule is represented by multiple conditions, Boolean laws help simplify or prove two versions of the condition equivalent. Simplification must preserve the domain of values and the semantics of each variable.

In set queries, `WHERE` conditions are commonly combined using `AND`, `OR`, `NOT`. In the two-valued logic model, these operations correspond directly to intersection, union, and complement of the sets of matching records.

For example, let `A` be the set of records satisfying `status = 'ACTIVE'`, and `B` be the set of records with `score >= 80`. The set of records satisfying both conditions is `A∩B`; the set satisfying at least one condition is `A∪B`.

**Important distinction to note:** SQL has `NULL` values and three-valued logic (`TRUE`, `FALSE`, `UNKNOWN`) in many expressions. Therefore classical Boolean laws cannot be applied mechanically to every SQL expression involving `NULL`. For example, `NOT UNKNOWN` is still `UNKNOWN`, not `TRUE`. To use Boolean identities in real queries, one must carefully account for `NULL` handling and condition semantics.

## 14. Boolean algebra, lattices, and order structures

A Boolean algebra is also a distributive lattice with least element `0`, greatest element `1`, and complements. The order is defined by:

\[
a\le b\quad\Longleftrightarrow\quad a\wedge b=a.
\]

Under this order:

- `a∧b` is the greatest lower bound of `a,b`.
- `a∨b` is the least upper bound of `a,b`.
- `0` is the least element and `1` is the greatest element.
- The complement `¬a` satisfies `a∧¬a=0` and `a∨¬a=1`.

In `P(U)`, this order is precisely set inclusion `A⊆B`. In logic, it corresponds to semantic entailment. Thus Boolean algebra is simultaneously an algebraic structure and an order structure.

Not every lattice is a Boolean algebra. A Boolean lattice must be distributive and every element must have a complement. For example, the lattice of subsets of a universe is Boolean; a lattice of subsets closed under certain operations may lack complements within that lattice itself.

## 15. Things not to equate mechanically

The three domains share the same basic algebraic structure, yet their objects and interpretations still differ:

| Point of distinction | Sets | Propositional logic | Boolean values |
|---|---|---|---|
| Elements | Subsets of `U` | Formulas or logical equivalence classes | Bits `0` or `1` |
| Unit `0` | `∅` | False proposition | Bit 0 |
| Unit `1` | `U` | True proposition | Bit 1 |
| Complement | Elements in `U` not in the set | Truth-value negation | Bit inversion |
| Semantics | Set membership | Value under an assignment | Binary value |

A concrete set is not a proposition, and an unassigned formula is not automatically bit 0 or 1. The correspondence is constructed via characteristic functions or via satisfying assignment sets.

In addition, a Boolean algebra can have more than two elements. `{0,1}` is just the two-element Boolean algebra, whereas `P(U)` has `2^{|U|}` elements when `U` is finite. The same algebraic laws can describe structures of different sizes.

## 16. Conversion and proof procedure

When encountering a problem involving sets, logic, or Boolean expressions, follow these steps:

1. **Identify the domain:** the universe `U`, set of propositional variables, or set of Boolean values under consideration.
2. **Identify the operations:** match OR/AND/NOT with union/intersection/complement or the operations `∨/∧/¬`.
3. **Choose a representation:** use set membership, truth tables, characteristic functions, or elements of a Boolean algebra.
4. **Convert the expression:** substitute operations according to the correspondence table, preserving parentheses and structure.
5. **Prove:** use Boolean axioms, build a truth table (when appropriate), or consider an arbitrary element/assignment.
6. **Check semantics:** determine whether classical two-valued logic is used or whether factors such as `NULL`, missing values, or many-valued logic are present.
7. **Reinterpret:** translate the result back to the original domain to explain its meaning.

Before concluding, ask yourself:

- Have the universe or set of variables been clearly identified?
- What objects do `0` and `1` represent?
- Is the OR being used inclusive OR or a separate XOR?
- Are two formulas equivalent across all assignments or only in some cases?
- Are the operations applied in classical Boolean algebra or in a many-valued logic system?
- Does the conclusion preserve the intended meaning of the original set or program condition?

## 17. Takeaways

- Set algebra, classical propositional logic, and Boolean algebra share the same operational structure: union/OR/`∨`, intersection/AND/`∧`, complement/NOT/`¬`.
- The empty set, false proposition, and `0` are corresponding elements; the universe, true proposition, and `1` also correspond.
- The power set `P(U)` is a Boolean algebra; characteristic functions turn each set into a Boolean function on `U` and preserve operations.
- Propositional formulas define Boolean functions on assignments; logically equivalent formulas have the same truth-table function.
- Satisfying assignment sets turn OR into union, AND into intersection, and NOT into complement.
- Set inclusion, logical entailment, and Boolean ordering are expressions of the same order relation.
- Boolean laws can be used to prove set identities, logical equivalences, and simplify digital circuits.
- When applying to SQL, watch out for `NULL` and three-valued logic; not every two-valued law applies verbatim.
