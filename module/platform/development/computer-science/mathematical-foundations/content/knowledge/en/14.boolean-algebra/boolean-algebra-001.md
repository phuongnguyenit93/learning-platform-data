# Boolean values and algebraic axioms

Boolean algebra is an algebraic structure used to describe conjunction, disjunction, and negation operations on values that have only two logical states. In the basic model, the two values are \(0\) and \(1\), corresponding to false and true. However, Boolean algebra is not merely a truth table of two values; it is a general axiomatic system that can be constructed on sets, subsets, logical conditions, and digital circuits.

A Boolean algebra consists of a set \(B\), two binary operations usually denoted \(\vee\) and \(\wedge\), a unary complement operation denoted \(\neg\), along with two special elements \(0\) and \(1\). The axioms specify how these operations interact. From them, we derive laws such as absorption, De Morgan's laws, idempotence, and duality.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, Boolean algebra helps represent conditions in programs, simplify logical expressions, and model digital circuits. This lesson defines the set of Boolean values, states the algebraic axioms, constructs examples on two values and on sets, and then explains the properties derived from the axiom system.

## 1. Set of Boolean values

In the basic Boolean model, the set of values is:

\[
\mathbb{B}=\{0,1\}
\]

By convention:

- \(0\): false.
- \(1\): true.

This is algebraic notation. In programs, these two values can be represented by false and true, or by bit 0 and bit 1.

Three basic operations:

**OR operation**, denoted \(\vee\):

\[
x\vee y
\]

yields 1 if at least one of the two inputs equals 1.

**AND operation**, denoted \(\wedge\):

\[
x\wedge y
\]

yields 1 only when both inputs equal 1.

**NOT operation**, denoted \(\neg x\):

inverts the Boolean value: \(\neg0=1\) and \(\neg1=0\).

### 1.1. Truth tables of the operations

| \(x\) | \(y\) | \(x\vee y\) | \(x\wedge y\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 1 | 1 |

| \(x\) | \(\neg x\) |
|---:|---:|
| 0 | 1 |
| 1 | 0 |

The truth tables completely define the operations on the set \(\mathbb{B}\). For expressions with multiple variables, we can apply the operations step by step or construct a truth table containing all combinations of input values.

### 1.2. Boolean constants

The two constants \(0\) and \(1\) have distinct roles in Boolean algebra:

- \(0\) is the identity element of the OR operation: \(x\vee0=x\).
- \(1\) is the identity element of the AND operation: \(x\wedge1=x\).
- \(1\) dominates the OR operation: \(x\vee1=1\).
- \(0\) dominates the AND operation: \(x\wedge0=0\).

Do not confuse the constants \(0,1\) with Boolean variables. A variable \(x\) can take one of two values; whereas \(0\) and \(1\) are two fixed elements of the structure.

## 2. Definition of a Boolean algebra

A **Boolean algebra** is a structure:

\[
(B,\vee,\wedge,\neg,0,1)
\]

where:

- \(B\) is a nonempty set.
- \(\vee:B\times B\to B\) is the join operation.
- \(\wedge:B\times B\to B\) is the meet operation.
- \(\neg:B\to B\) is the complement operation.
- \(0,1\in B\) are two special elements.

The operations must satisfy the axioms below for all \(x,y,z\in B\). An equivalent definition is that a Boolean algebra is a bounded distributive lattice in which every element has a complement. Some textbooks additionally require \(0\ne1\) to exclude the one-element algebra; when this condition is not added, the degenerate one-element structure is still accepted.

### 2.1. Closure

For all \(x,y\in B\):

\[
x\vee y\in B,\qquad x\wedge y\in B
\]

For all \(x\in B\):

\[
\neg x\in B
\]

The result of each operation remains in the set \(B\). This is the condition allowing operations to be applied repeatedly within the same structure.

### 2.2. Commutativity

\[
x\vee y=y\vee x
\]

\[
x\wedge y=y\wedge x
\]

Swapping the order of two operands does not change the result of OR or AND.

### 2.3. Associativity

\[
(x\vee y)\vee z=x\vee(y\vee z)
\]

\[
(x\wedge y)\wedge z=x\wedge(y\wedge z)
\]

Parentheses in a chain of ORs or a chain of ANDs can be regrouped without changing the result.

### 2.4. Distributivity

The two operations distribute over each other:

\[
x\wedge(y\vee z)
=(x\wedge y)\vee(x\wedge z)
\]

\[
x\vee(y\wedge z)
=(x\vee y)\wedge(x\vee z)
\]

Boolean algebra has both distributive laws. This is an important point when transforming logical expressions and simplifying digital circuits.

### 2.5. Identity elements

For all \(x\in B\):

\[
x\vee0=x
\]

\[
x\wedge1=x
\]

The element \(0\) is the identity for OR, and \(1\) is the identity for AND.

### 2.6. Complement

For all \(x\in B\):

\[
x\vee\neg x=1
\]

\[
x\wedge\neg x=0
\]

The element \(\neg x\) is called the complement of \(x\). Combining \(x\) with its complement using OR gives the greatest element \(1\); combining with AND gives the least element \(0\).

These axioms together define the Boolean structure. From them, familiar algebraic laws can be derived instead of reconstructing a truth table for every transformation.

## 3. Absorption and derived basic laws

In addition to the axioms, several important identities can be proved from them.

### 3.1. Absorption laws

\[
x\vee(x\wedge y)=x
\]

\[
x\wedge(x\vee y)=x
\]

In logical terms, \(x\) OR the condition \(x\) AND \(y\) is still equivalent to \(x\). Similarly, \(x\) AND the condition \(x\) OR \(y\) is also equivalent to \(x\).

### 3.2. Idempotent laws

\[
x\vee x=x
\]

\[
x\wedge x=x
\]

Repeating the same condition does not change the result. For example, \(x\land x\) is equivalent to \(x\).

### 3.3. Domination laws

\[
x\vee1=1
\]

\[
x\wedge0=0
\]

As long as one operand of OR is true, the whole expression is true. As long as one operand of AND is false, the whole expression is false.

### 3.4. Complements of the constants

\[
\neg0=1,\qquad\neg1=0
\]

This also agrees with the truth table of NOT.

### 3.5. Double negation law

\[
\neg(\neg x)=x
\]

Negating twice returns the value to its original state.

### 3.6. Uniqueness of the complement

In a Boolean algebra, each element has only one complement. Suppose \(y\) and \(z\) are both complements of \(x\), meaning:

\[
x\vee y=1,\quad x\wedge y=0
\]

\[
x\vee z=1,\quad x\wedge z=0
\]

Then:

\[
\begin{aligned}
y
&=y\wedge1\\
&=y\wedge(x\vee z)\\
&=(y\wedge x)\vee(y\wedge z)\\
&=0\vee(y\wedge z)\\
&=y\wedge z
\end{aligned}
\]

Similarly, \(z=y\wedge z\). Therefore \(y=z\). Thus the notation \(\neg x\) uniquely determines the complement of \(x\).

## 4. De Morgan's laws

The two De Morgan's laws in Boolean algebra are:

\[
\boxed{\neg(x\vee y)=\neg x\wedge\neg y}
\]

\[
\boxed{\neg(x\wedge y)=\neg x\vee\neg y}
\]

The negation of an OR becomes the AND of the negations; the negation of an AND becomes the OR of the negations.

The first law can be proved using uniqueness of the complement. Set \(z=\neg x\wedge\neg y\). By distributivity and the complement axioms:

\[
\begin{aligned}
(x\vee y)\wedge z
&=(x\vee y)\wedge(\neg x\wedge\neg y)\\
&=(x\wedge\neg x\wedge\neg y)\vee
  (y\wedge\neg x\wedge\neg y)\\
&=0
\end{aligned}
\]

On the other hand, using distributivity:

\[
\begin{aligned}
(x\vee y)\vee z
&=(x\vee y)\vee(\neg x\wedge\neg y)\\
&=(x\vee y\vee\neg x)\wedge
  (x\vee y\vee\neg y)\\
&=1\wedge1=1
\end{aligned}
\]

Thus \(z\) is a complement of \(x\vee y\). Since the complement is unique, \(\neg(x\vee y)=\neg x\wedge\neg y\). The second law is the dual identity of the first.

For example, if \(x\) is the condition "the user is active" and \(y\) is the condition "the user is authenticated", then:

\[
\neg(x\vee y)=\neg x\wedge\neg y
\]

means the user is both not active and not authenticated.

And:

\[
\neg(x\wedge y)=\neg x\vee\neg y
\]

means at least one of the two conditions is not true.

De Morgan's laws are particularly useful when pushing negation inward in an expression, normalizing conditions, and converting between logic gates.

## 5. Principle of duality

Boolean algebra has the **principle of duality**. If an identity holds in every Boolean algebra, we can obtain its dual identity by:

- Replacing \(\vee\) with \(\wedge\).
- Replacing \(\wedge\) with \(\vee\).
- Replacing \(0\) with \(1\).
- Replacing \(1\) with \(0\).
- Keeping variables and complements unchanged.

The dual identity also holds.

For example, from the identity law:

\[
x\vee0=x
\]

we swap \(\vee\leftrightarrow\wedge\) and \(0\leftrightarrow1\), obtaining:

\[
x\wedge1=x
\]

From the domination law:

\[
x\vee1=1
\]

we obtain the dual law:

\[
x\wedge0=0
\]

The principle of duality helps remember laws in pairs and check certain transformations. When applying it, substitutions must be performed uniformly across the entire expression. Duality is not negation: it swaps the two operations and the two constants, while the complement remains unchanged.

## 6. The two-element Boolean algebra

The most basic example is:

\[
B=\{0,1\}
\]

with \(\vee,\wedge,\neg\) defined by the truth tables at the beginning.

We check the axioms:

- OR and AND always return 0 or 1, so closure holds.
- Both operations are commutative and associative.
- The two operations distribute over each other according to the truth tables.
- \(x\vee0=x\) and \(x\wedge1=x\).
- \(x\vee\neg x=1\) and \(x\wedge\neg x=0\).

Therefore \(\{0,1\}\) with the three operations above is a Boolean algebra.

This is the model used directly in propositional logic and digital circuits. However, a general Boolean algebra can have more than two elements; the axioms do not require the set \(B\) to consist only of 0 and 1.

## 7. Boolean algebra of subsets

Given a universe \(U\). The set of all subsets of \(U\), denoted \(\mathcal{P}(U)\), forms a Boolean algebra with the operations:

\[
A\vee B=A\cup B
\]

\[
A\wedge B=A\cap B
\]

\[
\neg A=U\setminus A
\]

\[
0=\varnothing,\qquad1=U
\]

Here \(0\) and \(1\) are abstract names for the least and greatest elements of the algebra; they correspond to the empty set and the universe.

### 7.1. Checking the axioms via sets

For all \(A,B,C\subseteq U\):

- Union and intersection remain subsets of \(U\), so closure holds.
- Union and intersection are commutative and associative.
- Union distributes over intersection, and intersection distributes over union.
- \(A\cup\varnothing=A\), \(A\cap U=A\).
- \(A\cup(U\setminus A)=U\), \(A\cap(U\setminus A)=\varnothing\).

Hence \((\mathcal{P}(U),\cup,\cap,\text{complement},\varnothing,U)\) is a Boolean algebra.

For example, let:

\[
U=\{a,b,c\}
\]

and:

\[
A=\{a,b\},\qquad B=\{b,c\}
\]

We have:

\[
A\vee B=A\cup B=\{a,b,c\}=U
\]

\[
A\wedge B=A\cap B=\{b\}
\]

\[
\neg A=U\setminus A=\{c\}
\]

Then:

\[
A\vee\neg A=U,\qquad A\wedge\neg A=\varnothing
\]

These are precisely the two complement axioms expressed with sets.

### 7.2. Number of elements of a finite subset algebra

If \(U\) has \(n\) elements, then \(\mathcal{P}(U)\) has \(2^n\) subsets. Therefore this Boolean algebra has \(2^n\) elements.

For example, if \(U=\{a,b,c\}\), the power set has \(2^3=8\) elements. Each subset corresponds to an assignment of \(n\) bits: the bit is 1 if the corresponding element is selected, and 0 if not selected.

This establishes a direct link between Boolean algebra, bit vectors, and set representation in computers.

## 8. Order in a Boolean algebra

The Boolean operations define a natural ordering relation. We define:

\[
x\le y\iff x\wedge y=x
\]

This is equivalent to:

\[
x\le y\iff x\vee y=y
\]

In the two-element Boolean algebra, the order is \(0\le1\).

In the subset algebra:

\[
A\le B\iff A\subseteq B
\]

Because:

\[
A\cap B=A\iff A\subseteq B
\]

and:

\[
A\cup B=B\iff A\subseteq B
\]

Under this relation:

- \(0\) is the least element: \(0\le x\).
- \(1\) is the greatest element: \(x\le1\).
- \(x\wedge y\) is the greatest lower bound of \(x,y\).
- \(x\vee y\) is the least upper bound of \(x,y\).

Therefore, a Boolean algebra is also a bounded distributive lattice in which every element has a complement.

### 8.1. Meaning in terms of information and permission sets

If \(A\le B\) represents \(A\subseteq B\), we can interpret \(B\) as containing at least the elements that \(A\) has. Join combines two sets by union; meet retains the common part. In an access permission model, join can represent merging permissions, while meet represents common permissions.

The concrete meaning of the order depends on the model. What matters is defining the order consistently with the meet or join operation in use.

## 9. Simplifying Boolean expressions

The axioms and derived laws allow simplifying expressions without constructing a truth table for every case.

### 9.1. Example using the absorption law

Simplify:

\[
x\vee(x\wedge y)
\]

By the absorption law:

\[
x\vee(x\wedge y)=x
\]

Therefore the original condition is equivalent simply to \(x\).

### 9.2. Example using distributivity and complement

Simplify:

\[
(x\wedge y)\vee(x\wedge\neg y)
\]

Using distributivity in reverse:

\[
=x\wedge(y\vee\neg y)
\]

Using the complement law:

\[
=x\wedge1
\]

Using the identity law:

\[
=x
\]

Thus:

\[
(x\wedge y)\vee(x\wedge\neg y)=x
\]

Interpretation: if \(x\) is true, then \(y\) or the negation of \(y\) is always true; hence the expression depends only on \(x\).

### 9.3. Example of negating a condition

Consider:

\[
\neg((x\wedge y)\vee z)
\]

Using De Morgan's law:

\[
=\neg(x\wedge y)\wedge\neg z
\]

Applying De Morgan's law again:

\[
=(\neg x\vee\neg y)\wedge\neg z
\]

The final expression is equivalent to the condition: \(z\) is false, and at the same time \(x\) is false or \(y\) is false.

When simplifying, it is good practice to note the law at each step so the reader can verify the transformation.

## 10. Boolean expressions and logic circuits

In digital circuits, Boolean values are represented by low and high logic levels, typically corresponding to bit 0 and bit 1. Boolean algebra operations are implemented using logic gates:

- An OR gate implements \(x\vee y\).
- An AND gate implements \(x\wedge y\).
- A NOT gate implements \(\neg x\).

A Boolean expression describes the output function of a circuit. For example:

\[
F=(A\wedge B)\vee C
\]

can be implemented by feeding \(A,B\) into an AND gate, then feeding the result together with \(C\) into an OR gate.

~~~text
A ----\
       AND ----\
B ----/         OR ---- F
C --------------/
~~~

If we simplify the expression into an equivalent form, we can replace the circuit with a different structure while still preserving the same output for all input combinations.

For instance:

\[
F=(A\wedge B)\vee(A\wedge\neg B)
\]

simplifies to:

\[
F=A
\]

A complex circuit consisting of AND, NOT, and OR can be replaced by a direct connection from \(A\) to the output, because the two expressions have the same value in all cases.

In practical design, gate count, logic depth, propagation delay, power, and implementability in a specific technology also affect circuit choice. Algebraic equivalence is the condition for replacing an expression while preserving logical functionality.

## 11. Boolean algebra in program conditions

A condition in a program is often constructed from true/false expressions. For example:

~~~text
canAccess = isActive AND (isOwner OR isAdmin)
~~~

Let:

- \(A\): the account is active.
- \(O\): the user is the owner.
- \(D\): the user is an administrator.

The condition is represented as:

\[
Access=A\wedge(O\vee D)
\]

Using the distributive law:

\[
Access=(A\wedge O)\vee(A\wedge D)
\]

The two expressions are equivalent. The first form expresses the common "active" condition and one of the two roles; the second splits into two branches.

Negating the access condition:

\[
\neg Access=\neg(A\wedge(O\vee D))
\]

Using De Morgan's law:

\[
\neg Access=\neg A\vee\neg(O\vee D)
\]

Continuing:

\[
\neg Access=\neg A\vee(\neg O\wedge\neg D)
\]

This means either the account is not active, or the user is neither the owner nor an administrator.

When translating expressions into code, parentheses should be kept according to the algebraic structure. One should not rely entirely on operator precedence if the expression could be misunderstood.

## 12. Standard representations of Boolean expressions

A multi-variable Boolean function can be represented using standard forms to support analysis and circuit design.

### 12.1. Sum of Products

Sum of products form is an OR of AND terms. For example:

\[
F=(x\wedge y)\vee(\neg x\wedge z)
\]

Each AND term is called a product. This form corresponds to a circuit with AND gates in the first level and OR in the second level, if implemented directly.

### 12.2. Product of Sums

Product of sums form is an AND of OR terms. For example:

\[
F=(x\vee y)\wedge(\neg x\vee z)
\]

This form corresponds to OR gates in the first level and AND in the second level.

### 12.3. Canonical forms from truth tables

For a Boolean function \(F(x_1,\ldots,x_n)\), we can build a truth table with \(2^n\) rows. Each row has a **minterm**, which is the AND of all variables: a variable appears unnegated if the row value is 1 and negated if the row value is 0. A minterm evaluates to 1 only at its corresponding row. The sum-of-minterms form is constructed by ORing the rows where \(F=1\).

Similarly, each row has a **maxterm**, which is the OR of all variables: a variable appears unnegated if the row value is 0 and negated if the row value is 1. A maxterm evaluates to 0 only at its corresponding row. The product-of-maxterms form is constructed by ANDing the rows where \(F=0\).

Example:

| \(x\) | \(y\) | \(F=x\wedge y\) |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

Only the row \(x=1,y=1\) makes the output equal 1, so the sum-of-minterms form here has only one term:

\[
F=x\wedge y
\]

A truth table uniquely determines a Boolean function over the two-value domain. Two expressions having the same output column across all rows are logically and algebraically equivalent.

## 13. Finite Boolean algebras and subset structure

Every nontrivial finite Boolean algebra can be represented, up to isomorphism, as the subset algebra of a finite set. If the algebra has \(n\) atoms, it has \(2^n\) elements.

Here, an **atom** is a minimal nonzero element under the Boolean order: there is no element \(y\) satisfying \(0<y<x\). Atoms can be thought of as basic components that cannot be subdivided further in the structure.

For example, with the universe \(U=\{a,b\}\), the atoms of \(\mathcal{P}(U)\) are \(\{a\}\) and \(\{b\}\). Every subset is a union of some atoms:

\[
\varnothing,\quad
\{a\},\quad
\{b\},\quad
\{a,b\}
\]

There are two atoms, so the algebra has \(2^2=4\) elements.

This result explains why finite Boolean algebras have a number of elements that is a power of 2. This is a useful property when analyzing finite Boolean structures and bit representations.

## 14. Distinguishing Boolean algebra from similar structures

Not every structure with two AND/OR-like operations is a Boolean algebra. Distributivity, boundedness, and complements must all be checked completely.

For example, consider the interval \([0,1]\) with:

\[
x\vee y=\max(x,y),\qquad
x\wedge y=\min(x,y)
\]

This is a bounded distributive lattice with least element 0 and greatest element 1. However, an element \(x\) strictly between 0 and 1 does not have a complement \(y\) satisfying simultaneously:

\[
\max(x,y)=1,\qquad\min(x,y)=0
\]

Therefore this lattice is not a Boolean algebra.

Similarly, a structure with complements that lacks distributivity is not a Boolean algebra either. The axioms must be satisfied simultaneously.

Boolean algebra must also be distinguished from a many-valued logic system. If the value set includes an additional "undefined" or "unknown" state, the operations must be redefined and may no longer obey classical Boolean axioms.

## 15. Procedure to check if a structure is a Boolean algebra

Given a set \(B\), operations \(\vee,\wedge,\neg\), and two constants \(0,1\), check:

1. **Set and operation types:** \(B\) is nonempty; the two binary operations and the complement have domain and codomain equal to \(B\).
2. **Closure:** results of the operations always belong to \(B\).
3. **Commutativity:** verify \(x\vee y=y\vee x\) and \(x\wedge y=y\wedge x\).
4. **Associativity:** verify both associative laws for all triples of elements.
5. **Distributivity:** verify both distributive laws.
6. **Identity:** confirm \(x\vee0=x\) and \(x\wedge1=x\).
7. **Complement:** for each \(x\), confirm \(x\vee\neg x=1\) and \(x\wedge\neg x=0\).
8. **Do not generalize from a few examples:** finite truth tables can check all cases when \(B\) is small and finite; for infinite structures, a general proof is required.

A short checklist:

| Condition group | Identities to verify |
|---|---|
| Commutativity | \(x\vee y=y\vee x\), \(x\wedge y=y\wedge x\) |
| Associativity | \((x\vee y)\vee z=x\vee(y\vee z)\), similarly for \(\wedge\) |
| Distributivity | \(x\wedge(y\vee z)\), \(x\vee(y\wedge z)\) distribute |
| Identity | \(x\vee0=x\), \(x\wedge1=x\) |
| Complement | \(x\vee\neg x=1\), \(x\wedge\neg x=0\) |

## 16. Common mistakes

1. **Thinking Boolean algebra has only two elements:** \(\{0,1\}\) is the basic example; other Boolean algebras can have more elements.
2. **Confusing \(0,1\) with ordinary arithmetic values:** they are the least/greatest elements and the respective identity elements of the Boolean operations.
3. **Assuming OR and AND are arithmetic addition and multiplication:** they are Boolean operations with their own truth tables.
4. **Checking only one distributive law:** the definition requires both distributive laws.
5. **Confusing duality with negation:** duality swaps \(\vee,\wedge\) and \(0,1\); negation is the operation \(\neg\).
6. **Forgetting that the complement depends on the structure:** in a subset algebra, the complement is defined relative to the universe \(U\).
7. **Assuming every bounded distributive lattice is Boolean:** each element must also have a complement.
8. **Applying Boolean laws to many-valued logic:** classical laws may no longer hold when a third or unknown state is added.
9. **Omitting parentheses when translating to code:** operator precedence may cause the expression to execute differently than intended.

## Conclusion

Boolean algebra is a structure \((B,\vee,\wedge,\neg,0,1)\) consisting of two binary operations, a complement operation, and two special elements. The axioms of commutativity, associativity, distributivity, identity, and complement determine how these operations interact. From them, absorption, idempotence, domination, double negation, De Morgan's laws, and the principle of duality follow.

The two-element model \(\{0,1\}\) directly represents true/false logic, while the power set \(\mathcal{P}(U)\) shows that Boolean algebra can be built using union, intersection, and complement. These structures provide the mathematical foundation for conditional expressions, permission-set representations, truth tables, and digital circuits. When verifying a Boolean structure, all axioms must be confirmed rather than relying on just a few illustrative calculations.
