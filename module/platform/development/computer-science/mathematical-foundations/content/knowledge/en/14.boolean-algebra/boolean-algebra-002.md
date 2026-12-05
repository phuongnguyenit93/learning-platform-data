# AND, OR, NOT, and the duality principle

Boolean algebra is the algebraic system that describes true/false values and the operations that combine them. The three basic operations are **conjunction** (AND), **disjunction** (OR), and **negation** (NOT). They appear in propositional logic, program conditionals, data queries, digital circuits, and bit-level operations.

Beyond evaluating expressions, Boolean algebra provides laws for transforming and simplifying expressions while preserving their meaning. A useful principle is the **principle of duality**: from a true Boolean identity, another true identity can be produced by swapping conjunction with disjunction, and simultaneously swapping 0 with 1.

This lesson belongs to the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module. Boolean operations and laws help represent conditions accurately, prove two expressions equivalent, and simplify logical structures in both software and hardware.

## Learning objectives

After this lesson, learners can:

- Interpret the Boolean value domain and the three operations AND, OR, and NOT.
- Evaluate expressions using truth tables.
- Distinguish inclusive disjunction (OR) from XOR.
- Apply the identity, domination, idempotent, complement, commutative, associative, distributive, and absorption laws.
- State and use De Morgan's laws.
- Form dual expressions by swapping AND/OR and 0/1.
- Explain why the principle of duality preserves the validity of identities.
- Transform logical expressions and relate them to sets, digital circuits, and program conditionals.

## 1. The Boolean domain and three basic operations

Boolean algebra works with a two-value set:

\[
\mathbb B=\{0,1\}
\]

We can read 1 as true and 0 as false. In digital circuits, 1 and 0 typically represent two logic levels; in programs, they can correspond to Boolean values.

A Boolean expression is built from variables taking values in \(\mathbb B\), the constants 0 and 1, and Boolean operations.

Here, we begin with the two-element Boolean algebra used in propositional logic. In the abstract sense, a Boolean algebra can have more than two elements; for instance, \(\mathcal P(U)\) with intersection, union, and complement also forms a Boolean algebra. These structures all obey the algebraic laws presented below.

### 1.1. Conjunction (AND)

The conjunction of x and y, denoted \(x\land y\), has value 1 when both x and y equal 1. In algebraic expressions, conjunction is also commonly written as \(xy\).

\[
x\land y=1
\quad\Longleftrightarrow\quad
x=1\text{ and }y=1
\]

Example: the condition "the user is logged in **and** has admin privileges" is true only when both component conditions are true.

### 1.2. Disjunction (OR)

The disjunction of x and y, denoted \(x\lor y\), has value 1 when at least one of the two values equals 1. In Boolean algebra, this operation is often written as \(x+y\).

\[
x\lor y=1
\quad\Longleftrightarrow\quad
x=1\text{ or }y=1
\]

Here OR is inclusive disjunction: if both x and y equal 1, the result is still 1. It differs from XOR, the exclusive disjunction that is true only when the two inputs differ.

Example: the condition "the user is an administrator **or** is the resource owner" is true if at least one role is satisfied; a user holding both roles still satisfies the condition.

### 1.3. Negation (NOT)

The negation of x, denoted \(\neg x\), inverts the Boolean value:

\[
\neg0=1,\qquad\neg1=0
\]

In algebraic notation, negation is also written as \(\overline{x}\) or \(x'\).

Example: if x represents "the account is locked", then \(\neg x\) represents "the account is not locked", according to the exact defined scope of the variable.

### 1.4. Truth tables

A truth table lists the output of an operation for every input combination.

| x | y | \(x\land y\) | \(x\lor y\) | \(x\oplus y\) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 |

For negation:

| x | \(\neg x\) |
|---:|---:|
| 0 | 1 |
| 1 | 0 |

The table shows that OR and XOR differ only in the case where both inputs equal 1. Do not replace OR with XOR if the problem requires "at least one condition is true".

### 1.5. Precedence and parentheses

A common convention is that negation is evaluated before conjunction, followed by disjunction. However, when an expression is long or contains multiple operations, parentheses should be used to clarify grouping.

Example:

\[
\neg x\land y
\]

is normally interpreted as \((\neg x)\land y\), whereas:

\[
\neg(x\land y)
\]

is the negation of the entire conjunction. These two expressions are not equivalent in general.

## 2. Laws of Boolean algebra

Boolean laws allow transforming expressions without re-enumerating every input case. In the table below, x, y, and z are Boolean variables.

| Law | Conjunction (AND) | Disjunction (OR) |
|---|---|---|
| Identity | \(x\land1=x\) | \(x\lor0=x\) |
| Domination | \(x\land0=0\) | \(x\lor1=1\) |
| Idempotent | \(x\land x=x\) | \(x\lor x=x\) |
| Complement | \(x\land\neg x=0\) | \(x\lor\neg x=1\) |
| Commutative | \(x\land y=y\land x\) | \(x\lor y=y\lor x\) |
| Associative | \((x\land y)\land z=x\land(y\land z)\) | \((x\lor y)\lor z=x\lor(y\lor z)\) |

### 2.1. Identity and domination laws

Conjunction with 1 preserves the value of x:

\[
x\land1=x
\]

Because x AND 1 is true only when x is true.

Disjunction with 0 also preserves x:

\[
x\lor0=x
\]

Conversely, 0 is the dominating element of conjunction and 1 is the dominating element of disjunction:

\[
x\land0=0,\qquad x\lor1=1
\]

As long as one AND input equals 0, the result is false; as long as one OR input equals 1, the result is true.

### 2.2. Idempotent and complement laws

A proposition ANDed with itself does not change:

\[
x\land x=x
\]

The same holds for OR:

\[
x\lor x=x
\]

These two expressions are called the idempotent laws. They state that repeating the same condition does not change the result.

A value and its negation cannot both be true:

\[
x\land\neg x=0
\]

But at least one of the two must be true:

\[
x\lor\neg x=1
\]

These two identities are the complement laws.

### 2.3. Commutative and associative laws

The order of two operands does not change the result:

\[
x\land y=y\land x
\]

\[
x\lor y=y\lor x
\]

When there are multiple operands, parenthesization does not change the result:

\[
(x\land y)\land z=x\land(y\land z)
\]

\[
(x\lor y)\lor z=x\lor(y\lor z)
\]

Hence, AND conditions or OR conditions can be grouped in whatever way is convenient.

### 2.4. Distributive laws

Conjunction distributes over disjunction:

\[
x\land(y\lor z)
=(x\land y)\lor(x\land z)
\]

Disjunction also distributes over conjunction:

\[
x\lor(y\land z)
=(x\lor y)\land(x\lor z)
\]

This differs from ordinary arithmetic algebra, where multiplication distributes over addition but addition does not distribute over multiplication in the same way.

### 2.5. Absorption laws

The two absorption laws:

\[
x\land(x\lor y)=x
\]

\[
x\lor(x\land y)=x
\]

For example, \(x\land(x\lor y)\) requires x to be true, and x or y to be true. Once x is true, the second condition is automatically true; therefore the entire expression depends only on x.

### 2.6. Double negation law

Negating twice returns to the original value:

\[
\neg(\neg x)=x
\]

This law is commonly used to eliminate nested negations in expressions.

## 3. De Morgan's laws

De Morgan's laws describe how negation distributes over conjunction and disjunction:

\[
\boxed{\neg(x\land y)=\neg x\lor\neg y}
\]

\[
\boxed{\neg(x\lor y)=\neg x\land\neg y}
\]

In words:

- "Not both x and y are true" is equivalent to "x is false or y is false".
- "Neither x nor y is true" is equivalent to "x is false and y is false".

### 3.1. Verification by truth table

| x | y | \(\neg(x\land y)\) | \(\neg x\lor\neg y\) |
|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 |
| 0 | 1 | 1 | 1 |
| 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 0 |

The two result columns are identical in every case, so the two expressions are equivalent.

Similarly:

| x | y | \(\neg(x\lor y)\) | \(\neg x\land\neg y\) |
|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 |
| 0 | 1 | 0 | 0 |
| 1 | 0 | 0 | 0 |
| 1 | 1 | 0 | 0 |

### 3.2. Example with program conditions

Suppose:

- A: the user is logged in.
- B: the user has admin privileges.

The expression \(A\land B\) means the user is both logged in and has admin privileges.

The negation of this condition is:

\[
\neg(A\land B)=\neg A\lor\neg B
\]

Meaning the user is not logged in **or** does not have admin privileges (possibly both).

For the OR condition:

\[
\neg(A\lor B)=\neg A\land\neg B
\]

"Neither A nor B is true" means both A and B are false.

### 3.3. Extension to multiple conditions

For a finite list of conditions:

\[
\neg(x_1\land x_2\land\cdots\land x_n)
=\neg x_1\lor\neg x_2\lor\cdots\lor\neg x_n
\]

and:

\[
\neg(x_1\lor x_2\lor\cdots\lor x_n)
=\neg x_1\land\neg x_2\land\cdots\land\neg x_n
\]

This rule helps convert the negation of a compound condition into the negation of each component condition while changing AND to OR or vice versa.

## 4. Principle of duality

An important feature of Boolean algebra is the symmetry between conjunction and disjunction, as well as between the two constants 0 and 1.

The **dual** of a Boolean expression is formed by the following replacements:

- Replace every conjunction \(\land\) with disjunction \(\lor\).
- Replace every disjunction \(\lor\) with conjunction \(\land\).
- Replace constant 0 with constant 1 and constant 1 with constant 0.
- Keep variables, negation signs, and parenthetical structure unchanged.

**Principle of duality:** if a Boolean identity holds for all values of the variables, then its dual identity also holds for all values.

### 4.1. Examples of forming dual expressions

Consider the identity law of conjunction:

\[
x\land1=x
\]

Replacing \(\land\) with \(\lor\) and 1 with 0 yields:

\[
x\lor0=x
\]

That is precisely the identity law of disjunction.

From the complement law:

\[
x\lor\neg x=1
\]

we replace OR with AND and 1 with 0:

\[
x\land\neg x=0
\]

From the distributive law:

\[
x\land(y\lor z)
=(x\land y)\lor(x\land z)
\]

we obtain the dual identity:

\[
x\lor(y\land z)
=(x\lor y)\land(x\lor z)
\]

This is why both distributive forms hold in Boolean algebra.

### 4.2. Dual of De Morgan's laws

The two De Morgan's laws also form a dual pair:

\[
\neg(x\land y)=\neg x\lor\neg y
\]

Swapping conjunction and disjunction on both sides:

\[
\neg(x\lor y)=\neg x\land\neg y
\]

Negation signs are not changed when forming the dual. Only the two binary operations and the two constants 0, 1 are swapped.

### 4.3. Why does the principle of duality hold?

One algebraic view is that the axioms of Boolean algebra are symmetric under swapping:

\[
\land\longleftrightarrow\lor,\qquad
0\longleftrightarrow1
\]

For instance, the commutative law of AND has as its dual the commutative law of OR; the associative law of AND has as its dual the associative law of OR; the two distributive laws are duals of each other. The identity and complement laws also appear in pairs.

Because the axiom system is structurally unchanged after this swap, every identity derived from the axioms has a dual identity that is also derived from the axiom system. Therefore, the validity of an identity implies the validity of its dual identity.

Another direct way to verify is to build a truth table for the dual identity. This is suitable for expressions with few variables; the principle of duality lets us deduce results without rebuilding truth tables for every law.

### 4.4. What must not be changed when taking the dual

Do not replace variables x, y, z with other variables; do not remove or add negation signs; do not reverse the order of operands; do not replace the equality sign with another symbol. Perform strictly the three replacement groups stated.

For example, the dual of:

\[
\neg x\land(y\lor0)=\neg x\land y
\]

is:

\[
\neg x\lor(y\land1)=\neg x\lor y
\]

The dual expression preserves the negation sign on x.

## 5. Set model of Boolean algebra

Boolean operations can be illustrated using set operations. Given a universe U, consider the power set \(\mathcal P(U)\).

We assign:

| Boolean algebra | Sets |
|---|---|
| 0 | \(\varnothing\) |
| 1 | U |
| \(A\land B\) | \(A\cap B\) |
| \(A\lor B\) | \(A\cup B\) |
| \(\neg A\) | \(U\setminus A\) |

Here, A and B are subsets of U. Conjunction corresponds to intersection because an element belongs to \(A\cap B\) if and only if it belongs to both A and B. Disjunction corresponds to union because an element belongs to \(A\cup B\) when it belongs to at least one of the two sets.

Negation corresponds to the relative complement in U: \(U\setminus A\) consists of the elements of U not in A.

### 5.1. De Morgan's example on sets

The two De Morgan's laws become:

\[
U\setminus(A\cap B)
=(U\setminus A)\cup(U\setminus B)
\]

\[
U\setminus(A\cup B)
=(U\setminus A)\cap(U\setminus B)
\]

The first identity states that an element is not in both A and B when it is missing from at least one of the two sets. The second identity states that an element is not in the union of A and B when it belongs to neither A nor B.

### 5.2. Example with a finite universe

Let:

\[
U=\{1,2,3,4,5\},\quad
A=\{1,2,3\},\quad
B=\{3,4\}
\]

We have:

\[
A\cap B=\{3\},\qquad A\cup B=\{1,2,3,4\}
\]

Complements:

\[
U\setminus A=\{4,5\},\qquad
U\setminus B=\{1,2,5\}
\]

Checking the first De Morgan's law:

\[
U\setminus(A\cap B)=\{1,2,4,5\}
\]

and:

\[
(U\setminus A)\cup(U\setminus B)
=\{1,2,4,5\}
\]

Both sides are equal.

### 5.3. Order relation

In a Boolean algebra, an ordering can be defined as:

\[
x\leq y\quad\Longleftrightarrow\quad x\land y=x
\]

In the set model, this corresponds to:

\[
A\subseteq B
\quad\Longleftrightarrow\quad
A\cap B=A
\]

Under this ordering, conjunction is the greatest lower bound (meet), disjunction is the least upper bound (join), 0 is the least element, and 1 is the greatest element. This perspective connects Boolean algebra to posets and lattices.

## 6. Simplifying and transforming Boolean expressions

Boolean laws are used to simplify conditions, reduce the number of operations, or convert an expression into a form suitable for implementation.

### 6.1. Example using the absorption law

Simplify:

\[
x\lor(x\land y)
\]

By the absorption law:

\[
x\lor(x\land y)=x
\]

There is no need to know the value of y because when x is already true, the entire OR expression is guaranteed to be true; when x is false, the \(x\land y\) branch is also false.

### 6.2. Example using De Morgan's law and double negation

Simplify:

\[
\neg(\neg a\lor b)
\]

Applying De Morgan's law:

\[
\neg(\neg a\lor b)
=\neg(\neg a)\land\neg b
\]

Applying double negation:

\[
=a\land\neg b
\]

So the expression is equivalent to \(a\land\neg b\).

### 6.3. Example using distributivity

Transform:

\[
(a\land b)\lor(a\land c)
\]

Factoring out the common factor by the distributive law:

\[
=a\land(b\lor c)
\]

The latter expression can be read as: condition a is true, and at least one of b or c is true.

### 6.4. Proving two expressions equivalent

Two Boolean expressions are equivalent if they have the same value for every assignment of variables. There are two common methods:

- Use algebraic laws to transform the first expression into the second.
- Build a truth table and compare the two result columns.

For example, proving:

\[
\neg(a\land b)=\neg a\lor\neg b
\]

can use the truth table in the De Morgan section. For expressions with many variables, algebraic transformation is usually more compact because a truth table has \(2^n\) rows for n variables.

### 6.5. Sum of products and product of sums forms

Two commonly used representation forms:

- **Sum of products (SOP):** OR of AND terms, for example \((a\land b)\lor(\neg a\land c)\).
- **Product of sums (POS):** AND of OR terms, for example \((a\lor b)\land(\neg a\lor c)\).

The distributive laws and De Morgan's laws allow converting between forms. In circuit design, the expression form can affect the types of gates needed and the number of logic levels.

## 7. Connection to logic circuits

In digital circuits, Boolean values are typically represented by two logic levels. Logic gates directly implement the three operations:

| Logic gate | Operation | Behavior |
|---|---|---|
| AND | \(a\land b\) | Output 1 when all inputs are 1 |
| OR | \(a\lor b\) | Output 1 when at least one input is 1 |
| NOT | \(\neg a\) | Inverts the input value |

### 7.1. Expressions and gate diagrams

Consider the expression:

\[
F=(a\land b)\lor c
\]

We perform AND on a and b first, then OR the result with c:

~~~mermaid
flowchart LR
    A["a"] --> AND["AND"]
    B["b"] --> AND
    AND --> OR["OR"]
    C["c"] --> OR
    OR --> F["F"]
~~~

The output F equals 1 if c equals 1, or both a and b equal 1.

### 7.2. De Morgan's laws in circuits

A NAND gate gives the output:

\[
\operatorname{NAND}(a,b)=\neg(a\land b)
\]

By De Morgan's law:

\[
\operatorname{NAND}(a,b)=\neg a\lor\neg b
\]

Similarly, a NOR gate:

\[
\operatorname{NOR}(a,b)=\neg(a\lor b)
=\neg a\land\neg b
\]

Therefore, an expression can be implemented with different combinations of gates while yielding the same truth table. This is the basis for transforming circuits and reducing hardware cost.

### 7.3. Simplification is not just shortening notation

An expression with fewer symbols does not necessarily produce a faster or smaller circuit in every technology. Actual cost also depends on available gate types, delay, number of levels, fan-out/load, and layout. Boolean algebra provides equivalence transformations; implementation decisions must also consider the hardware model.

## 8. Applications in program conditionals and queries

### 8.1. Branching conditions

A program condition:

~~~text
if loggedIn and (isAdmin or isOwner):
    allow()
~~~

can be represented as:

\[
L\land(A\lor O)
\]

Where L is logged-in status, A is admin privilege, and O is ownership. The distributive law gives the equivalent expression:

\[
(L\land A)\lor(L\land O)
\]

Both ways of writing give the same Boolean result. The first form shows a common condition L; the second shows two separate privilege branches.

### 8.2. Negating compound conditions

Suppose the program allows access only when:

\[
L\land(A\lor O)
\]

The denial condition is:

\[
\neg(L\land(A\lor O))
\]

Applying De Morgan's law:

\[
\neg L\lor\neg(A\lor O)
\]

Continuing:

\[
\neg L\lor(\neg A\land\neg O)
\]

Meaning the user is not logged in, or has neither admin privilege nor ownership.

### 8.3. Data queries

Filtering condition:

~~~sql
WHERE active = TRUE
  AND (role = 'admin' OR owner_id = current_user)
~~~

corresponds to:

\[
Active\land(Admin\lor Owner)
\]

When negating this condition, De Morgan's laws must be applied while preserving proper parenthetical grouping. If parentheses are dropped or AND/OR are swapped in the wrong places, the query may return a different set of records.

The two-valued Boolean model assumes every condition is strictly TRUE or FALSE. In SQL, comparisons with NULL can yield UNKNOWN and the system uses three-valued logic; in that case, two-valued truth tables cannot be applied mechanically to queries involving NULL. One must carefully consider how NULL is handled in practical conditions.

Similarly, algebraic transformations preserve the logical value of pure expressions. If a condition in a program has side effects, raises exceptions, or depends on evaluation order, changing the order or grouping of conditions may alter execution behavior even when the Boolean expressions are equivalent.

### 8.4. Condition simplification

Consider:

\[
(A\land B)\lor(A\land\neg B)
\]

Factoring out A:

\[
=A\land(B\lor\neg B)
\]

By the complement law:

\[
=A\land1=A
\]

Thus the entire expression is simply equivalent to A. Condition B does not affect the final result.
