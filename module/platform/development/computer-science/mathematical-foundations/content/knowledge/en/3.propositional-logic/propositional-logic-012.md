# Applying logic to program conditions and specifications

A software requirement is often expressed in natural language: “allow only logged-in users with access permission”, “deny if the account is locked or the balance is insufficient”, or “the result must be non-negative”. If these sentences are translated directly into code without logical analysis, it is easy to invert a condition, miss edge cases, or create contradictory requirements.

Propositional logic provides a way to represent true or false conditions and combine them using operations with clear rules. This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building the mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Applying logic to program conditions and specifications helps express requirements accurately, check consistency, reason about program behavior, and support correctness proofs.

## 1. From program requirements to logical propositions

In propositional logic, a **proposition** is an assertive sentence that has a value of true or false. We commonly name simple propositions using the letters \(P,Q,R\).

In a program, a comparison such as \(age\geq 18\) or \(balance\geq amount\) can be viewed as an atomic proposition once the state and relevant values have been determined. If one wants to state a property for all values of a variable, such as “every element in the array is non-negative”, predicates and quantifiers from predicate logic are needed; one should not confuse that statement with a variable-free simple proposition.

Example in an account management system:

- \(A\): the user is authenticated.
- \(R\): the user has permission to perform the operation.
- \(E\): the resource is enabled.

For a specific state of the system, each proposition above has a value of true or false. The requirement “perform the operation only when the user is authenticated, has permission, and the resource is enabled” is represented as:

\[
Allow = A \land R \land E.
\]

This expression is true if and only if all three conditions are true. If any one condition is false, the operation is not allowed.

Decomposing a requirement into atomic propositions has two benefits. First, each condition can be named and tested independently. Second, truth tables and equivalence laws can be used to verify whether the expression accurately captures the requirement.

## 2. Logical operations commonly used in conditions

Logical operations combine or transform true/false values. In source code, they usually correspond to Boolean operators.

| Operation | Logical notation | Meaning | Common syntax |
|---|---|---|---|
| Negation | \(\neg P\) | Not \(P\) | **!p**, **not p** |
| Conjunction | \(P \land Q\) | Both \(P\) and \(Q\) are true | **p && q**, **p and q** |
| Disjunction | \(P \lor Q\) | At least one of \(P,Q\) is true | **p || q**, **p or q** |
| Implication | \(P \rightarrow Q\) | If \(P\) is true then \(Q\) is true | Often expressed by conditions or contract checks |
| Biconditional | \(P \leftrightarrow Q\) | \(P,Q\) have the same truth value | Boolean comparison, or two implications |

### Truth table

The following table lists the results of conjunction, disjunction, implication, and biconditional for every combination of values of \(P\) and \(Q\).

| \(P\) | \(Q\) | \(P\land Q\) | \(P\lor Q\) | \(P\rightarrow Q\) | \(P\leftrightarrow Q\) |
|---|---|---|---|---|---|
| True | True | True | True | True | True |
| True | False | False | True | False | False |
| False | True | False | True | True | False |
| False | False | False | False | True | True |

Negation flips the truth value: if \(P\) is true then \(\neg P\) is false, and vice versa.

An easily confused point is that disjunction \(\lor\) in ordinary logic has an **inclusive** meaning: \(P\lor Q\) is true when one or both propositions are true. If the requirement is “exactly one of the two”, exclusive disjunction must be used:

\[
P \oplus Q = (P\lor Q)\land\neg(P\land Q).
\]

For example, “the user chooses to pay by card or e-wallet” may allow choosing both if the system supports combining them; if the interface requires selecting exactly one method, the condition must be expressed with exclusive disjunction \(P\oplus Q\).

### Implication and biconditional

The proposition \(P\rightarrow Q\) is false only in the case where \(P\) is true while \(Q\) is false. When \(P\) is false, the implication proposition is still true by logical definition. This is an important point when using implication to express contracts.

Example: “If a transaction is accepted then the amount must be positive”:

\[
Accepted \rightarrow AmountPositive.
\]

This statement does not assert that every transaction with a positive amount is accepted. The converse is a different proposition:

\[
AmountPositive \rightarrow Accepted.
\]

The two directions combine into a biconditional:

\[
Accepted \leftrightarrow AmountPositive.
\]

Use a biconditional only when the two conditions genuinely need to guarantee each other.

## 3. Translating natural-language sentences into logical expressions

When reading a requirement, first identify precisely the atomic conditions and the relationships between them. Some commonly encountered phrasing patterns:

| Phrasing | Expression | Reading |
|---|---|---|
| \(P\) and \(Q\) | \(P\land Q\) | Both must be true together |
| \(P\) or \(Q\) | \(P\lor Q\) | At least one condition is true |
| Not \(P\) | \(\neg P\) | \(P\) is false |
| If \(P\) then \(Q\) | \(P\rightarrow Q\) | \(P\) is a sufficient condition to require \(Q\) |
| \(P\) only if \(Q\) | \(P\rightarrow Q\) | \(Q\) is a necessary condition for \(P\) |
| \(P\) if \(Q\) | \(Q\rightarrow P\) | When \(Q\) occurs, \(P\) must be true |
| \(P\) if and only if \(Q\) | \(P\leftrightarrow Q\) | The two conditions are equivalent |
| Neither \(P\) nor \(Q\) | \(\neg P\land\neg Q\) | Both are false |

The two phrases “\(P\) only if \(Q\)” and “\(P\) if \(Q\)” are very easy to swap by mistake. Try checking with the question: if \(P\) occurs, is \(Q\) required to occur? If yes, the expression is \(P\rightarrow Q\).

Examples:

- “Only authenticated users may download reports”: let \(D\) be “the user downloads reports” and \(A\) be “the user is authenticated”. The necessary condition is \(D\rightarrow A\).
- “The user can download reports if authenticated and authorized” can be described by the permission condition \(A\land R\), if the requirement defines that those two conditions suffice to grant download permission.
- “If the account is locked or the password is wrong then deny login”: with \(L\) being account locked and \(W\) being wrong password, the denial condition is \(L\lor W\).

If a requirement sentence contains ambiguous words such as “or”, “allowed”, “may”, or “only if”, the business meaning must be clarified before writing the expression. Mathematical notation clarifies a chosen interpretation; it does not make decisions on behalf of the requirement author.

## 4. Logical expressions in conditional code

In many programming languages, conditions in **if**, **while**, conditional operators, and validation checks are all evaluated to Boolean values.

| Logic | Code example | Meaning |
|---|---|---|
| \(P\land Q\) | **p && q** | True only when both **p** and **q** are true |
| \(P\lor Q\) | **p || q** | True when at least one condition is true |
| \(\neg P\) | **!p** | Invert the Boolean value |
| \(P\rightarrow Q\) | **if (p) { assert(q); }** | When **p** is true, check or guarantee **q** |
| \(P\leftrightarrow Q\) | **p == q** with two Boolean operands | Two Boolean values are equal |

Example checking a withdrawal condition:

~~~java
boolean canWithdraw =
    accountIsActive
    && userIsAuthenticated
    && amount > 0
    && balance >= amount;

if (canWithdraw) {
    withdraw(amount);
}
~~~

Let:

- \(A\): the account is active.
- \(U\): the user is authenticated.
- \(M\): the withdrawal amount is positive.
- \(B\): the balance is sufficient to withdraw.

The permission condition is:

\[
CanWithdraw = A\land U\land M\land B.
\]

If any proposition is false, the conjunction expression is false and the withdrawal branch is not executed. This specification still requires other rules such as atomic balance updates and transaction error handling; the Boolean expression only describes the permission condition at the stated level.

### Operator precedence and parentheses

Programming languages have their own operator precedence rules. In many languages, negation is evaluated before conjunction, and conjunction before disjunction. Even so, when an expression has multiple operators, parentheses should be used to show the grouping of conditions according to the business meaning.

The following two expressions are not equivalent:

\[
P\land(Q\lor R)
\]

and

\[
(P\land Q)\lor R.
\]

For instance, “access is granted if the user is an administrator, or is the owner and the resource is open” can carry two different interpretations depending on where “or” binds. Writing parentheses and naming conditions helps readers verify the intended grouping.

### Short-circuit evaluation

Some languages use short-circuit evaluation for **&&** and **||**: the second operand is evaluated only when necessary to determine the result. Example:

~~~java
if (items != null && index >= 0 && index < items.length) {
    use(items[index]);
}
~~~

The condition **items != null** comes first to guarantee the array length can be checked in a later step. With conjunction, if one side is false then the entire expression is already false; the remaining sides do not need to be evaluated under short-circuiting.

Logical equivalence considers only true/false values. If an expression contains function calls that cause side effects, throw exceptions, or depend on state, changing evaluation order can change program behavior even if the Boolean expressions appear equivalent. Therefore, pure checks should be kept in conditions and side effects should be separated into distinct statements.

## 5. Using logical laws to transform and simplify conditions

Equivalence laws allow rewriting conditions to be more readable or to express denial reasons directly. Two expressions are equivalent when they have the same truth value under every assignment of values to the component propositions.

Some important laws:

| Law | Equivalence |
|---|---|
| Double negation | \(\neg(\neg P)\equiv P\) |
| Commutativity | \(P\land Q\equiv Q\land P\); \(P\lor Q\equiv Q\lor P\) |
| Associativity | \((P\land Q)\land R\equiv P\land(Q\land R)\) |
| Distributivity | \(P\land(Q\lor R)\equiv(P\land Q)\lor(P\land R)\) |
| De Morgan | \(\neg(P\land Q)\equiv\neg P\lor\neg Q\) |
| De Morgan | \(\neg(P\lor Q)\equiv\neg P\land\neg Q\) |
| Implication | \(P\rightarrow Q\equiv\neg P\lor Q\) |

In the access permission example, the permission condition is:

\[
Allow=A\land R\land E.
\]

The negation of this condition is:

\[
\neg Allow=\neg A\lor\neg R\lor\neg E.
\]

Therefore, the denial condition is “not authenticated or lacking permission or resource not enabled”. This phrasing can be used to craft specific error messages, though to know which cause occurred, the program needs to check each condition individually.

Example of transforming a condition:

~~~java
if (!(authenticated && authorized)) {
    deny();
}
~~~

has the same Boolean value as:

~~~java
if (!authenticated || !authorized) {
    deny();
}
~~~

The transformation is based on De Morgan's law. If the operands have side effects, the order and number of evaluations must be examined before treating the two code snippets as safe replacements.

## 6. Specifying programs with conditions

A **program specification** describes what a program must satisfy. A good specification clearly states input conditions, desired results, and properties that must always be maintained.

### Preconditions and postconditions

- A **precondition** is what must be true before executing an operation.
- A **postcondition** is what must be true after the operation completes, assuming the precondition was satisfied.

Hoare triple notation:

\[
\{P\}\ C\ \{Q\}
\]

is read as: if precondition \(P\) is true before running statement \(C\), and \(C\) terminates, then postcondition \(Q\) is true after running. This expresses partial correctness; to conclude total correctness, termination of the program must also be proved.

Example of division on real numbers:

\[
\{d\neq 0\}\ q:=a/d\ \{q=a/d\}.
\]

The precondition rules out the case of a zero denominator. The postcondition describes the result according to real-number division. If implementing integer division, rounding rules and data types must be specified separately.

### Example: accessing an array element

Suppose **items** is an array that is non-empty or possibly empty, and **index** is an integer. To access **items[index]** safely, the required precondition is:

\[
items\neq null
\land 0\leq index
\land index<length(items).
\]

Corresponding code:

~~~java
if (items != null && index >= 0 && index < items.length) {
    Object value = items[index];
    process(value);
}
~~~

Each clause has a distinct role: checking the reference is not **null**, checking the index is non-negative, and checking the index is less than the length. If any one of these conditions is missing, an access error can occur.

### Example: proving the result of conditional branches

Consider the pseudocode over mathematical integers:

~~~text
if x >= 0:
    y := x
else:
    y := -x
~~~

We want the postcondition \(y=|x|\). Consider two cases:

1. If \(x\geq 0\), the first branch assigns \(y=x\), so \(y=|x|\).
2. If \(x<0\), the second branch assigns \(y=-x\), so \(y=|x|\).

The two cases cover every integer \(x\), because \(x\geq 0\lor x<0\) is always true. Therefore, the code satisfies:

\[
\{true\}\ C\ \{y=|x|\}.
\]

In a language with fixed-width integers, negation can overflow at the minimum value of the numeric type. When specifying for executable code, data type bounds or overflow handling must be added.

## 7. Loop invariants and conditions

A **loop invariant** is a proposition that must be true before the first iteration and continue to be true after every iteration. It helps describe intermediate states and prove that the loop preserves the necessary property.

Consider the pseudocode computing the sum of numbers from \(1\) to \(n\), with \(n\geq 0\):

~~~text
sum := 0
i := 0
while i < n:
    i := i + 1
    sum := sum + i
~~~

A suitable invariant is:

\[
0\leq i\leq n
\quad\land\quad
sum=\sum_{k=1}^{i}k.
\]

We check three parts:

- **Initialization:** initially \(i=0\), \(sum=0\); the empty sum equals \(0\), so the invariant holds.
- **Maintenance:** if the invariant holds and the loop condition \(i<n\) holds, after incrementing \(i\) by \(1\) and adding the new value to **sum**, the sum still equals the sum from \(1\) to the new \(i\).
- **Termination:** when the loop stops, the condition \(i<n\) is false, meaning \(i\geq n\). Combined with the invariant \(i\leq n\), it follows that \(i=n\), so **sum** is the sum from \(1\) to \(n\).

An invariant is a proposition about program state. The comparison expressions and conjunctions in the invariant specify which conditions must hold simultaneously at every designated point.

## 8. Checking specification consistency

A conditional expression can be:

- **True in all cases** (tautology), for example \(P\lor\neg P\).
- **False in all cases** (contradiction), for example \(P\land\neg P\).
- **True under at least one assignment** (satisfiable).

When checking requirements, one must also detect unsatisfiable specifications. For example:

\[
(age\geq 18)\land(age<18)
\]

cannot be true for the same value of **age**. If this is a mandatory condition to complete an operation, no state can ever be accepted.

Conversely, the condition:

\[
(age\geq 18)\lor(age<18)
\]

is true for every real age; it imposes no restriction on age. The two expressions look very similar yet have completely different meanings.

With a small number of atomic propositions, a truth table can be constructed to check every combination. With larger expressions, one can analyze by groups, use equivalence laws, or use logic-checking tools. Whichever method is used, one must ensure the atomic propositions and their value domains are clearly defined.

## 9. From specification to testing

Logic also helps design test cases. Each atomic proposition represents a condition that can be true or false; a truth table shows which combinations make the overall expression true.

For the withdrawal condition \(A\land U\land M\land B\), test cases should cover:

- All conditions true: the operation is allowed.
- Each condition false one at a time while the remaining conditions are true: the operation is denied.
- Boundary cases of each condition, for example **amount = 0**, **balance = amount**, account just locked, or permission just revoked.

With \(k\) independent Boolean propositions, a full truth table has \(2^k\) rows. When \(k\) is large, testing all combinations can be costly; one can prioritize boundary cases, each independent condition, and high-risk combinations. Remember that testing does not replace proof, but it helps uncover many implementation bugs and specification misunderstandings.

A useful practical workflow:

1. Write the requirement in short sentences, identifying subjects and actions.
2. Name each atomic condition and define when that condition is true.
3. Translate words like “and”, “or”, “not”, “if”, “only if” into appropriate logical operations.
4. Add parentheses to show condition groupings.
5. Check the truth table, boundary cases, and potential contradictions.
6. Translate the expression into code conditions and precondition/postcondition specifications.
7. Create test cases for accepted cases, denied cases, and boundary values.

## 10. Self-check exercises

**Exercise 1.** A document is downloaded when the user is logged in (\(A\)), has read permission (\(R\)), and the document is public (\(P\)). Write the condition allowing download.

**Exercise 2.** Let \(L\) be “account is locked” and \(W\) be “password is wrong”. Write the condition denying login and transform it using De Morgan's law from the condition allowing login.

**Exercise 3.** Express “a transaction is accepted only if the amount is positive” using implication. Explain why the proposition cannot be reversed automatically.

**Exercise 4.** Determine whether the condition \((x>10)\land(x\leq 10)\) is satisfiable.

**Exercise 5.** For the statement **if x >= 0 then y := x else y := -x**, state a sufficient precondition and postcondition to specify computing the absolute value over mathematical integers.

### Suggested answers

1. \(Allow=A\land R\land P\).
2. The allowing condition is \(\neg L\land\neg W\). Its negation is \(L\lor W\), so login is denied when the account is locked or the password is wrong.
3. Let \(T\) be the transaction is accepted and \(M\) be the amount is positive. The proposition is \(T\rightarrow M\). It does not assert \(M\rightarrow T\); a positive amount may not suffice because other conditions remain.
4. Unsatisfiable: no value of \(x\) is simultaneously greater than \(10\) and less than or equal to \(10\).
5. One can use \(\{true\}\ C\ \{y=|x|\}\), assuming mathematical integers and that negation does not overflow.

## Conclusion

Propositional logic turns conditional requirements into expressions that can be analyzed and verified. Conjunction, disjunction, negation, implication, and biconditional help express business rules accurately; truth tables and equivalence laws assist in detecting bugs, simplifying conditions, and checking consistency. When combined with preconditions, postconditions, and invariants, we gain a mathematical basis for describing program behavior and reasoning about its correctness.
