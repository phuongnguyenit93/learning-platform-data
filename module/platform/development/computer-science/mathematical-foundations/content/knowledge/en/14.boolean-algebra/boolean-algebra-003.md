# Boolean identities and expression simplification

Boolean algebra is an algebraic system using two values \(0\) and \(1\) to describe false and true states. In computer science, it appears in program conditionals, digital circuit design, data queries, filters, and state checks. Many Boolean expressions differ in form yet produce the same result for every variable assignment. Recognizing and applying **Boolean identities** helps prove two expressions equivalent, simplify conditions, and design clearer circuits.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, which builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. The laws of Boolean algebra provide concrete examples of transforming expressions based on definitions and proving equivalence.

## 1. Boolean values and operations

A Boolean variable takes only one of two values:

\[
\{0,1\}
\]

By convention, \(0\) is False and \(1\) is True. The three basic operations are:

- **Negation** (NOT): \(\neg x\), inverts the value of \(x\).
- **Conjunction** (AND): \(x\land y\), equals \(1\) when both \(x\) and \(y\) equal \(1\).
- **Disjunction** (OR): \(x\lor y\), equals \(1\) when at least one of the two values equals \(1\).

Truth table:

| \(x\) | \(y\) | \(\neg x\) | \(x\land y\) | \(x\lor y\) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 1 | 0 | 0 |
| 0 | 1 | 1 | 0 | 1 |
| 1 | 0 | 0 | 0 | 1 |
| 1 | 1 | 0 | 1 | 1 |

In some texts, AND is written as multiplication \(xy\), and OR is written with a plus sign \(x+y\). When using this notation, addition and multiplication are Boolean operations, not ordinary arithmetic addition and multiplication:

\[
x+y\equiv x\lor y,\qquad xy\equiv x\land y.
\]

Negation is sometimes written as \(\bar{x}\) or \(x'\). This lesson uses \(\neg x\) and occasionally uses \(xy\), \(x+y\) for concise representation.

## 2. What is a Boolean identity?

Two Boolean expressions \(F\) and \(G\) are called **equivalent** if they produce the same value for every assignment of values to the variables:

\[
F\equiv G
\iff
\forall \text{ assignment }v,\quad F(v)=G(v).
\]

Example:

\[
x\land(y\lor z)
\equiv
(x\land y)\lor(x\land z).
\]

This is the distributive law. The identity holds for all values of \(x,y,z\), not just for one specific tuple of values.

Two concepts must be distinguished:

- \(F=1\) is a statement that expression \(F\) evaluates to true under a specific assignment.
- \(F\equiv G\) is a statement that two expressions always have the same value under every assignment.

To prove an identity, one can construct a truth table for all variable combinations or transform one side using known laws until the other side is obtained.

## 3. Basic laws of Boolean algebra

The laws below form the foundation for simplifying and transforming expressions.

### Identity laws

\[
x\land1=x,\qquad x\lor0=x.
\]

The value \(1\) is the identity element of AND; the value \(0\) is the identity element of OR.

### Domination laws

\[
x\land0=0,\qquad x\lor1=1.
\]

AND with \(0\) always yields \(0\); OR with \(1\) always yields \(1\).

### Idempotent laws

\[
x\land x=x,\qquad x\lor x=x.
\]

Repeating the same condition does not change the result.

### Complement laws

\[
x\land\neg x=0,\qquad x\lor\neg x=1.
\]

A variable and its negation cannot be simultaneously true; at least one of the two must be true.

### Double negation law

\[
\neg(\neg x)=x.
\]

Negating twice returns the original value.

### Commutative laws

\[
x\land y=y\land x,
\qquad
x\lor y=y\lor x.
\]

Swapping the order of two operands does not change the result.

### Associative laws

\[
(x\land y)\land z=x\land(y\land z),
\]

\[
(x\lor y)\lor z=x\lor(y\lor z).
\]

The grouping of parentheses in consecutive ANDs or consecutive ORs can be changed.

### Distributive laws

AND distributes over OR:

\[
x\land(y\lor z)
\equiv
(x\land y)\lor(x\land z).
\]

OR also distributes over AND:

\[
x\lor(y\land z)
\equiv
(x\lor y)\land(x\lor z).
\]

Both laws play an important role when expanding or factoring expressions.

### Absorption laws

\[
x\lor(x\land y)=x,
\]

\[
x\land(x\lor y)=x.
\]

If \(x\) is already true, then \(x\land y\) cannot change the result of ORing with \(x\). Similarly, \(x\land(x\lor y)\) always equals \(x\).

## 4. De Morgan's laws

De Morgan's laws describe how negation distributes over AND and OR:

\[
\boxed{\neg(x\land y)=\neg x\lor\neg y}
\]

\[
\boxed{\neg(x\lor y)=\neg x\land\neg y}
\]

With multiple variables:

\[
\neg(x_1\land x_2\land\cdots\land x_n)
=
\neg x_1\lor\neg x_2\lor\cdots\lor\neg x_n,
\]

\[
\neg(x_1\lor x_2\lor\cdots\lor x_n)
=
\neg x_1\land\neg x_2\land\cdots\land\neg x_n.
\]

For example, the negation of the condition "the user is logged in and has admin privileges" is "the user is not logged in or does not have admin privileges":

\[
\neg(LoggedIn\land Admin)
\equiv
\neg LoggedIn\lor\neg Admin.
\]

When negating an expression with multiple operations, change AND to OR, OR to AND, and negate each component. Placing a negation sign only in front of the entire expression without changing the inner operations will lead to an incorrect result.

## 5. Useful Boolean laws for simplification

Besides the basic laws, the following identities help simplify expressions faster.

### Absorption with negation

\[
x\lor(\neg x\land y)=x\lor y.
\]

This can be proved using distributivity:

\[
\begin{aligned}
x\lor(\neg x\land y)
&=(x\lor\neg x)\land(x\lor y)\\
&=1\land(x\lor y)\\
&=x\lor y.
\end{aligned}
\]

The dual identity is:

\[
x\land(\neg x\lor y)=x\land y.
\]

### Consensus theorem

\[
xy\lor\neg x\,z\lor yz
\equiv
xy\lor\neg x\,z.
\]

The term \(yz\) is redundant because when \(y=z=1\), either \(x=1\) and \(xy=1\), or \(x=0\) and \(\neg xz=1\). Thus the first two terms already cover every case that makes \(yz\) true.

Example:

\[
AB\lor\neg A\,C\lor BC
\equiv AB\lor\neg A\,C.
\]

This law is useful when eliminating a redundant term in a sum-of-products expression.

### Negation of constants

\[
\neg0=1,\qquad \neg1=0.
\]

This is a direct case of the definition of negation.

## 6. Principle of duality

Every Boolean identity has a **dual** identity obtained by simultaneously:

- Changing AND \((\land)\) to OR \((\lor)\), and OR to AND.
- Changing constant \(0\) to \(1\), and \(1\) to \(0\).
- Keeping variables and negation unchanged.

If an identity is true in Boolean algebra, its dual identity is also true.

For example, the identity law:

\[
x\land1=x
\]

has the dual:

\[
x\lor0=x.
\]

The domination law:

\[
x\land0=0
\]

has the dual:

\[
x\lor1=1.
\]

The dual of the first distributive law is the second distributive law. The principle of duality helps remember and derive laws in pairs, but both operations and constants must be swapped simultaneously. Changing only part of them does not produce a dual identity.

## 7. Proving identities using truth tables

Truth tables verify an identity by checking all combinations of variable values. With \(n\) Boolean variables, there are \(2^n\) assignments.

Example proof:

\[
x\lor(x\land y)\equiv x.
\]

| \(x\) | \(y\) | \(x\land y\) | \(x\lor(x\land y)\) | \(x\) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 0 | 0 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 1 |

The last two columns match in every row, so the two expressions are equivalent.

### When should truth tables be used?

- When the expression has few variables and a quick check of an identity is needed.
- When trying to detect an invalid transformation step.
- When needing to determine for which input combinations an expression evaluates to true.

With many variables, a truth table has \(2^n\) rows and quickly becomes large. In that case, algebraic transformation is usually more compact and shows why the two expressions are equivalent.

## 8. Proving identities by algebraic transformation

Another method of proof is to start from one side, apply explicitly named laws step by step, and arrive at the other side. Each line must be equivalent to the previous line.

Example proof:

\[
x\land(y\lor\neg y)=x.
\]

We have:

\[
\begin{aligned}
x\land(y\lor\neg y)
&=x\land1 &&\text{(complement law)}\\
&=x &&\text{(identity law).}
\end{aligned}
\]

Another proof for the absorption law:

\[
\begin{aligned}
x\lor(x\land y)
&=(x\land1)\lor(x\land y)\\
&=x\land(1\lor y) &&\text{(distributive)}\\
&=x\land1 &&\text{(domination)}\\
&=x. &&\text{(identity)}
\end{aligned}
\]

Writing the names of the laws helps the reader verify each step and pinpoint exactly where an error occurred if a transformation step is invalid.

## 9. Examples of expression simplification

### Example 1: eliminating a repeated condition

Simplify:

\[
F=x\land y\lor x\land\neg y.
\]

Factor out the common factor \(x\):

\[
\begin{aligned}
F
&=x\land(y\lor\neg y)\\
&=x\land1\\
&=x.
\end{aligned}
\]

Thus \(F\equiv x\). Variable \(y\) does not affect the result.

### Example 2: simplifying a product of two sums

Simplify:

\[
F=(x\lor y)\land(x\lor\neg y).
\]

Using the distributive law:

\[
\begin{aligned}
F
&=x\lor(y\land\neg y)\\
&=x\lor0\\
&=x.
\end{aligned}
\]

### Example 3: simplifying an expression with three terms

Given:

\[
F=\neg x\land y\lor x\land y\lor x\land\neg y.
\]

Group the first two terms:

\[
\begin{aligned}
F
&=y\land(\neg x\lor x)\lor x\land\neg y\\
&=y\land1\lor x\land\neg y\\
&=y\lor(x\land\neg y)\\
&=(y\lor x)\land(y\lor\neg y)\\
&=(x\lor y)\land1\\
&=x\lor y.
\end{aligned}
\]

Thus the original expression is equivalent to \(x\lor y\).

### Example 4: applying De Morgan's laws

Simplify the negation:

\[
F=\neg\big((x\land y)\lor z\big).
\]

Apply De Morgan's laws twice:

\[
\begin{aligned}
F
&=\neg(x\land y)\land\neg z\\
&=(\neg x\lor\neg y)\land\neg z.
\end{aligned}
\]

This form can be useful when converting a negated condition into component conditions.

## 10. Sum of products and product of sums forms

Two commonly used expression forms in Boolean algebra are:

- **Sum of Products (SOP):** OR of AND terms, for example \(xy\lor\neg xz\).
- **Product of Sums (POS):** AND of OR terms, for example \((x\lor y)\land(\neg x\lor z)\).

Using the distributive laws, an expression can be expanded into SOP or POS. These two forms commonly appear in logic circuit design and Boolean function representation.

For a Boolean function with a finite number of variables:

- Canonical SOP can be formed from the truth table rows where the output equals \(1\). Each row produces a minterm, which is an AND containing every variable either unnegated or negated according to the row's values.
- Canonical POS can be formed from the rows where the output equals \(0\). Each row produces a maxterm, which is an OR containing every variable or its negation so that the expression equals \(0\) precisely at that row.

Canonical forms help represent functions systematically. They are not necessarily the shortest expressions; after obtaining a canonical form, we can further simplify it using Boolean laws.

## 11. Transforming conditional expressions in programs

Consider the condition:

~~~java
if (isLoggedIn && (isAdmin || isOwner)) {
    allowAccess();
}
~~~

The condition has the form:

\[
LoggedIn\land(Admin\lor Owner).
\]

Using the distributive law, the expression is equivalent to:

\[
(LoggedIn\land Admin)\lor(LoggedIn\land Owner).
\]

Both ways of writing have the same logical meaning. The original form is usually easier to read because it clearly expresses the login requirement first, followed by needing only one of the two roles. The distributed form can be useful when needing to analyze each branch separately.

Another example, negating a condition:

~~~java
if (!(isLoggedIn && hasPermission)) {
    denyAccess();
}
~~~

By De Morgan's law, the equivalent condition is:

~~~java
if (!isLoggedIn || !hasPermission) {
    denyAccess();
}
~~~

When transforming program conditions, operator semantics must be preserved. In Java, && and || are logical AND/OR with short-circuit evaluation; & and | can also operate on Booleans but do not have the same short-circuit evaluation behavior. Algebraic identities describe logical values, whereas replacing operators in code can affect side effects or exceptions during expression evaluation.

## 12. Procedure for simplifying a Boolean expression

When needing to prove two expressions equivalent or find a simpler expression, follow this sequence:

1. Identify the variables and conventions for \(0/1\), AND, OR, NOT.
2. Add parentheses to clearly show the order of operations.
3. Look for complementary pairs such as \(x\land\neg x\) or \(x\lor\neg x\).
4. Look for common factors to apply distributivity, or use De Morgan's laws to push negations inward.
5. Check the absorption and consensus laws to eliminate redundant parts.
6. If needed, convert the expression to SOP or POS.
7. Verify the result with a truth table or by reversing the laws applied.

There is no single transformation order for every expression. Various laws can be tried, but each step must preserve logical equivalence. The goal must also be defined: the shortest expression by symbol count, the most readable expression, or the expression best suited to a circuit structure may be different requirements.

## 13. Common mistakes

- **Confusing Boolean operations with arithmetic:** \(1+1=1\) in Boolean OR, whereas \(1+1=2\) in ordinary arithmetic.
- **Changing only one operation when applying De Morgan's laws:** the negation of AND is the OR of the negations; the negation of OR is the AND of the negations.
- **Improperly omitting parentheses:** the expression \(x\lor y\land z\) is normally understood as \(x\lor(y\land z)\), but parentheses should be used when presenting transformations.
- **Applying the distributive law in the wrong direction:** both distributive forms are valid, but all terms must be kept intact.
- **Confusing equivalence with having the same value in one case:** a Boolean identity must hold for all assignments.
- **Losing a condition during simplification:** verify again using a truth table or an inverse transformation.
- **Failing to distinguish algebra from code evaluation:** transforming logical values does not automatically guarantee identical side effects and execution order.

## 14. Self-check exercises

**Exercise 1.** Use the identity, domination, and complement laws to simplify:

\[
F=x\land1\lor y\land0.
\]

**Exercise 2.** Prove:

\[
x\lor(x\land y)\equiv x.
\]

**Exercise 3.** Apply De Morgan's laws to rewrite:

\[
\neg(x\lor(y\land z)).
\]

**Exercise 4.** Simplify:

\[
F=x\land y\lor x\land\neg y.
\]

**Exercise 5.** Simplify:

\[
F=(x\lor y)\land(x\lor\neg y).
\]

**Exercise 6.** Use the consensus theorem to simplify:

\[
F=xy\lor\neg xz\lor yz.
\]

**Exercise 7.** Write the condition "the user is logged in and is an administrator or owner" as a Boolean expression. Then negate the condition using De Morgan's laws.

### Suggested answers

1. \(F=x\lor0=x\).
2. By the distributive law: \(x\lor(x\land y)=(x\lor x)\land(x\lor y)=x\land(x\lor y)=x\), using idempotence and absorption; or apply the absorption law directly.
3. \(\neg x\land\neg(y\land z)=\neg x\land(\neg y\lor\neg z)\).
4. \(F=x\land(y\lor\neg y)=x\land1=x\).
5. \(F=x\lor(y\land\neg y)=x\lor0=x\).
6. \(F=xy\lor\neg xz\); the term \(yz\) is a redundant consensus term.
7. Let \(L\) be logged in, \(A\) be administrator, \(O\) be owner. The condition is \(L\land(A\lor O)\). The negation is \(\neg L\lor(\neg A\land\neg O)\).

## Conclusion

Boolean identities assert that two expressions yield the same result for every variable assignment. The identity, domination, complement, idempotent, commutative, associative, distributive, absorption, De Morgan, and duality laws provide the basis for proving and simplifying expressions. They can be verified using truth tables or step-by-step algebraic transformations. In computer science, these techniques help simplify program conditionals, analyze filters, and design logic circuits, while also requiring a distinction between Boolean values and expression evaluation details in programming languages.
