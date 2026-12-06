# Negation, conjunction, disjunction, and exclusive or

In **Computer Science Mathematical Foundations**, propositional logic provides a language for expressing conditions, checking assumptions, and reasoning about the correctness of algorithms. One proposition can be combined with another using negation, conjunction, disjunction, and exclusive disjunction. Understanding the exact meaning of each operation helps us read logical formulas, design conditional expressions in programs, and avoid confusing “at least one” with “exactly one”.

This lesson uses classical two-valued propositional logic: every proposition has exactly one of two truth values, **true** (True, denoted \(T\)) or **false** (False, denoted \(F\)). Connectives are defined by truth tables, so the value of a compound proposition depends only on the values of its component propositions.

## 1. Propositions and truth values

A **proposition** is an assertive sentence that can be determined to be true or false. For example:

- “The number 8 is even” is a true proposition.
- “The number 9 is even” is a false proposition.
- “The system has authenticated the user” can be regarded as a proposition when the authentication state has been determined.

Questions, commands, or expressions with undetermined variables are usually not yet propositions. For instance, “Enter your password” is a command; whereas “\(x>5\)” depends on the value of \(x\). Once the domain and the value of \(x\) are fixed, this expression becomes a proposition with a definite truth value.

We use letters \(p\), \(q\), \(r\) to represent simple propositions. A **compound proposition** is formed by applying logical connectives to one or more propositions. For example, if:

- \(p\): The user is logged in.
- \(q\): The user has administrator privileges.

then \(p\land q\) expresses that the user is both logged in and has administrator privileges.

## 2. Negation

**Negation** flips the truth value of a proposition. The negation of \(p\) is denoted \(\neg p\) and read as “not \(p\)” or “\(p\) is not true”.

| \(p\) | \(\neg p\) |
|---|---|
| \(T\) | \(F\) |
| \(F\) | \(T\) |

For example, if \(p\) is “the file exists”, then \(\neg p\) is “the file does not exist”. If \(p\) is true, its negation is false; if \(p\) is false, its negation is true.

Double negation brings us back to the original proposition:

\[
\neg(\neg p)\equiv p.
\]

The symbol \(\equiv\) denotes logical equivalence: two expressions have the same truth value under every assignment of values to the propositional variables. Therefore, \(\neg\neg p\) can be replaced by \(p\) in a valid logical transformation.

In programming, negation is commonly written with `not` (Python) or `!` (Java, JavaScript, C, and many other languages). For example:

```python
file_exists = True
file_missing = not file_exists
print(file_missing)  # False
```

Negating a compound condition requires paying attention to the scope of the negation sign. The two expressions \(\neg(p\land q)\) and \((\neg p)\land q\) are not equivalent: the first expression says that \(p\) and \(q\) do not both hold simultaneously, whereas the second expression requires \(p\) to be false and \(q\) to be true.

## 3. Conjunction

The **conjunction** of two propositions \(p\) and \(q\) is denoted \(p\land q\), read as “\(p\) and \(q\)”. Conjunction is true only when both component propositions are true.

| \(p\) | \(q\) | \(p\land q\) |
|---|---|---|
| \(T\) | \(T\) | \(T\) |
| \(T\) | \(F\) | \(F\) |
| \(F\) | \(T\) | \(F\) |
| \(F\) | \(F\) | \(F\) |

For example, the system only allows access to the admin page when the user is logged in and has admin privileges. With \(p\) being “logged in” and \(q\) being “has admin privileges”, the condition is \(p\land q\). Only the case where both conditions are true yields a true result.

In Python, conjunction is written as `and`:

```python
logged_in = True
is_admin = False

can_open_admin_page = logged_in and is_admin
print(can_open_admin_page)  # False
```

Conjunction has important properties:

- **Commutativity:** \(p\land q\equiv q\land p\). Swapping the order of two propositions does not change the truth value.
- **Associativity:** \((p\land q)\land r\equiv p\land(q\land r)\). Parenthesization does not change the result when only conjunction is involved.
- **Idempotence:** \(p\land p\equiv p\).
- **Identity element:** \(p\land T\equiv p\).
- **Domination (annihilator) element:** \(p\land F\equiv F\).

These properties are useful when simplifying conditions. For example, \(loggedIn\land True\) can be simplified to \(loggedIn\).

## 4. Inclusive disjunction

**Disjunction** is denoted \(p\lor q\) and read as “\(p\) or \(q\)”. In propositional logic, ordinary disjunction is **inclusive disjunction**: the expression is true if at least one of the two propositions is true, including when both are true.

| \(p\) | \(q\) | \(p\lor q\) |
|---|---|---|
| \(T\) | \(T\) | \(T\) |
| \(T\) | \(F\) | \(T\) |
| \(F\) | \(T\) | \(T\) |
| \(F\) | \(F\) | \(F\) |

For example, an application sends a notification if the user enables email notifications or enables SMS notifications. If the user enables both channels, the condition is still true and the application can send via both channels. This is inclusive disjunction.

In Python, disjunction is written as `or`:

```python
email_enabled = True
sms_enabled = True

should_send_notification = email_enabled or sms_enabled
print(should_send_notification)  # True
```

Some properties of disjunction:

- **Commutativity:** \(p\lor q\equiv q\lor p\).
- **Associativity:** \((p\lor q)\lor r\equiv p\lor(q\lor r)\).
- **Idempotence:** \(p\lor p\equiv p\).
- **Identity element:** \(p\lor F\equiv p\).
- **Domination element:** \(p\lor T\equiv T\).

Disjunction often appears when describing a condition that accepts multiple cases. For example, a request is processed if it belongs to the priority group or its deadline has arrived. Both conditions being true simultaneously still satisfies the disjunction expression.

## 5. Exclusive disjunction

**Exclusive disjunction**, also called XOR (exclusive OR), is denoted \(p\oplus q\). It is true when **exactly one** of the two propositions is true. If both are true or both are false, the result is false.

| \(p\) | \(q\) | \(p\oplus q\) |
|---|---|---|
| \(T\) | \(T\) | \(F\) |
| \(T\) | \(F\) | \(T\) |
| \(F\) | \(T\) | \(T\) |
| \(F\) | \(F\) | \(F\) |

For example, a form requires the user to choose exactly one of two methods to receive results: send via email or send via SMS. If both are chosen or neither method is chosen, the “choose exactly one” condition is not satisfied. With \(p\) being “choose email” and \(q\) being “choose SMS”, this condition is represented by \(p\oplus q\).

We can define XOR using the operations already learned:

\[
p\oplus q\equiv (p\lor q)\land\neg(p\land q).
\]

The side \(p\lor q\) requires at least one proposition to be true; the side \(\neg(p\land q)\) eliminates the case where both are true. Combining the two conditions gives us exactly the case where one proposition is true and the remaining proposition is false.

Another equivalent form is:

\[
p\oplus q\equiv (p\land\neg q)\lor(\neg p\land q).
\]

This expression directly lists the two accepted cases: \(p\) true and \(q\) false, or \(p\) false and \(q\) true.

In Python, one can check whether two Boolean values are different using `!=`:

```python
choose_email = True
choose_sms = False

choose_exactly_one = choose_email != choose_sms
print(choose_exactly_one)  # True
```

Python also allows using the `^` operator with two Boolean values to represent XOR, but the meaning of `^` differs across languages and is often related to bitwise XOR. When writing code, one should check the rules of the language being used and prefer clear expressions.

XOR is commutative and associative:

\[
p\oplus q\equiv q\oplus p,
\]

\[
(p\oplus q)\oplus r\equiv p\oplus(q\oplus r).
\]

In addition, \(p\oplus F\equiv p\), \(p\oplus T\equiv\neg p\), and \(p\oplus p\equiv F\). With multiple propositions, repeated XOR yields true when the number of true propositions is odd; this differs from the “exactly one” interpretation when there are three or more propositions.

## 6. Comparing the four connectives with a single truth table

The table below places negation, conjunction, inclusive disjunction, and exclusive disjunction side by side for easy comparison:

| \(p\) | \(q\) | \(\neg p\) | \(p\land q\) | \(p\lor q\) | \(p\oplus q\) |
|---|---|---|---|---|---|
| \(T\) | \(T\) | \(F\) | \(T\) | \(T\) | \(F\) |
| \(T\) | \(F\) | \(F\) | \(F\) | \(T\) | \(T\) |
| \(F\) | \(T\) | \(T\) | \(F\) | \(T\) | \(T\) |
| \(F\) | \(F\) | \(T\) | \(F\) | \(F\) | \(F\) |

The most important distinguishing points lie in the first row and the last row:

- When both \(p\) and \(q\) are true, both conjunction and inclusive disjunction are true, but XOR is false.
- When both are false, conjunction, inclusive disjunction, and XOR are all false; the negation of \(p\) is true.

## 7. Operator precedence and how to read expressions

When an expression has multiple connectives, it is necessary to know the scope of each operation. The common convention in propositional logic is that negation has higher precedence than conjunction, and conjunction has higher precedence than disjunction:

\[
\neg p\land q\lor r
\]

is understood as:

\[
((\neg p)\land q)\lor r.
\]

However, when an expression is long or mixes multiple operations, parentheses should be used to express intent explicitly. In particular, one should not guess the precedence of \(\oplus\) in a document or programming language if the convention has not been stated. Write parentheses, such as \((p\oplus q)\land r\).

For example, consider:

\[
\neg(p\lor q)\quad\text{and}\quad (\neg p)\lor q.
\]

The two expressions have different scopes of negation. The first expression negates the entire disjunction; the second expression only negates \(p\) and then takes the disjunction with \(q\). Parentheses cannot be omitted or moved arbitrarily.

## 8. Important logical equivalence laws

Equivalence laws allow transforming expressions without changing their truth values. They are used to simplify conditions, prove that two formulas are equivalent, and transform an expression into a form suitable for an algorithm.

| Law | Equivalence |
|---|---|
| Double negation | \(\neg\neg p\equiv p\) |
| Commutativity of conjunction | \(p\land q\equiv q\land p\) |
| Commutativity of disjunction | \(p\lor q\equiv q\lor p\) |
| Associativity of conjunction | \((p\land q)\land r\equiv p\land(q\land r)\) |
| Associativity of disjunction | \((p\lor q)\lor r\equiv p\lor(q\lor r)\) |
| Distributivity of conjunction over disjunction | \(p\land(q\lor r)\equiv(p\land q)\lor(p\land r)\) |
| Distributivity of disjunction over conjunction | \(p\lor(q\land r)\equiv(p\lor q)\land(p\lor r)\) |
| First De Morgan's law | \(\neg(p\land q)\equiv\neg p\lor\neg q\) |
| Second De Morgan's law | \(\neg(p\lor q)\equiv\neg p\land\neg q\) |
| Complement law of conjunction | \(p\land\neg p\equiv F\) |
| Complement law of disjunction | \(p\lor\neg p\equiv T\) |
| Idempotence of conjunction | \(p\land p\equiv p\) |
| Idempotence of disjunction | \(p\lor p\equiv p\) |

### De Morgan's laws

The two De Morgan's laws are particularly useful when negating a condition with multiple components:

\[
\neg(p\land q)\equiv (\neg p)\lor(\neg q),
\]

\[
\neg(p\lor q)\equiv (\neg p)\land(\neg q).
\]

In other words:

- “Not both \(p\) and \(q\) are true” is equivalent to “\(p\) is false or \(q\) is false”.
- “Neither \(p\) nor \(q\) is true” is equivalent to “\(p\) is false and \(q\) is false”.

For example, the condition “not both conditions of being logged in and having permission are true” is \(\neg(p\land q)\). By De Morgan's law, it can be written as \((\neg p)\lor(\neg q)\): the user is not logged in or does not have permission, or both.

### Checking a law using a truth table

To verify \(\neg(p\land q)\equiv\neg p\lor\neg q\), compute both sides for all combinations of values of \(p\) and \(q\):

| \(p\) | \(q\) | \(p\land q\) | \(\neg(p\land q)\) | \(\neg p\) | \(\neg q\) | \(\neg p\lor\neg q\) |
|---|---|---|---|---|---|---|
| \(T\) | \(T\) | \(T\) | \(F\) | \(F\) | \(F\) | \(F\) |
| \(T\) | \(F\) | \(F\) | \(T\) | \(F\) | \(T\) | \(T\) |
| \(F\) | \(T\) | \(F\) | \(T\) | \(T\) | \(F\) | \(T\) |
| \(F\) | \(F\) | \(F\) | \(T\) | \(T\) | \(T\) | \(T\) |

The last two result columns are identical in every row, so the two expressions are logically equivalent. This method can be applied to any finite formula: list all truth-value assignments for the variables, then compare the result columns.

## 9. Applications in program conditions

Logical connectives are the foundation of conditional expressions in programs. Consider a feature that allows downloading a document when the user is logged in and the document is public or the user is the owner.

Let:

- \(p\): The user is logged in.
- \(q\): The document is public.
- \(r\): The user is the owner of the document.

The condition allowing download is:

\[
p\land(q\lor r).
\]

We require being logged in, and at the same time the document must be public or the user must be the owner. The truth table below shows that the condition is true only when \(p\) is true and at least one of \(q\), \(r\) is true:

| \(p\) | \(q\) | \(r\) | \(q\lor r\) | \(p\land(q\lor r)\) |
|---|---|---|---|---|
| \(T\) | \(T\) | \(T\) | \(T\) | \(T\) |
| \(T\) | \(T\) | \(F\) | \(T\) | \(T\) |
| \(T\) | \(F\) | \(T\) | \(T\) | \(T\) |
| \(T\) | \(F\) | \(F\) | \(F\) | \(F\) |
| \(F\) | \(T\) | \(T\) | \(T\) | \(F\) |
| \(F\) | \(T\) | \(F\) | \(T\) | \(F\) |
| \(F\) | \(F\) | \(T\) | \(T\) | \(F\) |
| \(F\) | \(F\) | \(F\) | \(F\) | \(F\) |

In Python, the corresponding condition can be written:

```python
def can_download(is_logged_in, is_public, is_owner):
    return is_logged_in and (is_public or is_owner)
```

If one wants to express “the user is not logged in or does not have permission”, one can use:

```python
def access_denied(is_logged_in, has_permission):
    return (not is_logged_in) or (not has_permission)
```

The second expression is the negation of \(is\_logged\_in\land has\_permission\) by De Morgan's law. When writing nested conditions, parentheses help the reader recognize the exact grouping of conditions being combined.

### Formal logic and how programs evaluate expressions

Truth tables describe the logical meaning of expressions, whereas programming languages specify how expressions are executed. Many languages use short-circuit evaluation: for `and`, if the left side is false, the right side may not be evaluated; for `or`, if the left side is true, the right side may not be evaluated. The Boolean result still follows the truth table, but evaluation can affect side effects such as logging, mutating state, or accessing data.

Therefore, conditional expressions should be kept readable and one should avoid placing operations with side effects in a branch that is only evaluated conditionally. XOR in propositional logic also only specifies a truth-value relation; how a language executes the corresponding operator must be looked up according to the rules of that language.

## 10. Process for constructing a truth table

When it is necessary to determine the value of a compound expression or check whether two expressions are equivalent, one can follow these steps:

1. **List propositional variables.** Write down all simple propositions appearing in the expression, without omitting any variable.
2. **Generate value combinations.** With \(n\) propositional variables, there are \(2^n\) truth-value assignments. Each row of the table corresponds to one assignment.
3. **Compute subexpressions.** Start from the operations with the smallest scope, such as negating a single variable or conjunctions/disjunctions inside parentheses.
4. **Compute the final result column.** Apply the exact truth table of each connective.
5. **Compare if equivalence needs checking.** Two expressions are equivalent when their result columns are identical in every row.

For example, with two variables \(p\) and \(q\), there are \(2^2=4\) rows. With three variables \(p\), \(q\), \(r\), there are \(2^3=8\) rows. The number of rows grows exponentially with the number of variables; therefore truth tables are very useful for small formulas, but are not always the most efficient way to check expressions with many variables.

## 11. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Viewing \(p\lor q\) as requiring exactly one true proposition | Ordinary logical disjunction is inclusive disjunction; the case where both are true still yields true. |
| Using disjunction when “exactly one” is required | Use \(p\oplus q\) or \((p\lor q)\land\neg(p\land q)\). |
| Thinking \(\neg(p\land q)\) is like \((\neg p)\land q\) | De Morgan's law states that \(\neg(p\land q)\equiv(\neg p)\lor(\neg q)\). |
| Omitting parentheses in long expressions | Parentheses clarify the scope of negation and the order of combination, reducing the risk of misunderstanding. |
| Assuming a few truth table rows suffice to prove equivalence | All value assignments of the involved variables must be checked. |
| Equating operators in code with logical symbols in every language | Syntax and evaluation rules differ across languages; consult the documentation of the language being used. |

## 12. Self-check

**Question 1.** If \(p\) is false, what is the value of \(\neg p\)?

**Hint:** True. Negation flips the truth value, so the negation of a false proposition is true.

**Question 2.** With \(p=T\) and \(q=F\), compute \(p\land q\), \(p\lor q\), and \(p\oplus q\).

**Hint:** Conjunction is false because not both are true; inclusive disjunction is true because at least one proposition is true; exclusive disjunction is true because exactly one proposition is true.

**Question 3.** A form requires the user to select email or SMS, and accepts the case where both are selected. Should conjunction, disjunction, or exclusive disjunction be used?

**Hint:** Use inclusive disjunction \(p\lor q\), because only at least one channel needs to be selected and the case where both are selected is still valid.

**Question 4.** Rewrite \(\neg(p\lor q)\) using negation and conjunction.

**Hint:** By De Morgan's law, \(\neg(p\lor q)\equiv(\neg p)\land(\neg q)\). Both component propositions must be false.

**Question 5.** Which operation is the expression \((p\lor q)\land\neg(p\land q)\) equivalent to?

**Hint:** This is exclusive disjunction \(p\oplus q\): at least one proposition is true and not both are true at the same time.

## 13. Connections to subsequent topics

Negation, conjunction, disjunction, and exclusive disjunction are the basic operations for building compound logical formulas. Truth tables provide a direct method for checking the meaning of formulas; equivalence laws, especially De Morgan's laws, allow transforming and simplifying conditions. These skills are used when analyzing branching conditions, identifying edge cases, expressing preconditions/postconditions, and proving that an algorithm only executes an operation when the necessary constraints are satisfied.

When encountering a conditional expression, identify each simple proposition, write the connectives clearly, place parentheses according to intent, and then check the important true/false cases. This approach helps turn a natural-language description into a formula with precise and verifiable semantics.