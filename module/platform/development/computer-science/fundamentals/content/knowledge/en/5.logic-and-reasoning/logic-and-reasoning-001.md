# Propositions, Truth Values, and Logical Operators

A program can process millions of records, yet an "allow or deny" decision sometimes comes down to a single expression returning **true** or **false**. For example, a system only allows downloading a document if the user is logged in, has access permissions, and the document is not locked. Expressing these conditions precisely belongs to **propositional logic** — a foundation of computer science.

In the **Logic and Reasoning** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, we will learn how to model statements using propositions, determine truth values, combine them with logical operators, and verify inferences. This knowledge supports computational thinking, algorithm design, conditionals in programs, data structures, digital circuits, and how operating systems, networks, and databases handle state-based decisions.

## 1. Learning Objectives

After completing this lesson, you can:

1. Recognize a **proposition** and distinguish it from questions, commands, sentences with undetermined variables, and statements lacking context.
2. Explain the two truth values **True** and **False** in classical propositional logic.
3. Construct truth tables for **negation (NOT), conjunction (AND), disjunction (OR), exclusive disjunction (XOR), implication (IMPLIES)**, and **biconditional (IFF)**.
4. Evaluate compound logical expressions, using parentheses and equivalence transformations to avoid misinterpretation.
5. Distinguish between a **tautology**, **contradiction**, **satisfiable** formula, and **logical equivalence**.
6. Verify valid inference using rules and counterexamples.
7. Translate business rules into program conditionals, and identify common pitfalls when using Booleans, SQL, and unknown data.

## 2. What Is a Proposition?

### 2.1. Definition

A **proposition** is a declarative statement that can be determined to be **true or false** under a specified interpretation. In **classical propositional logic**, each proposition takes exactly one of two truth values and never both simultaneously.

Examples:

- "2 + 3 = 5" is a **true** proposition.
- "7 is an even number" is a **false** proposition.
- "There exists a prime number greater than 10" is a **true** proposition.
- "Server A is running at 09:00 UTC on January 1, 2026" is a proposition: its status at the stated time can be checked.

A proposition **does not necessarily have its truth value already known** to the observer. For instance, without reading server logs, we might not yet know whether a statement about the server's status is true or false. **Lacking information** about its value does not strip a statement of its propositional nature when the context and the method of determination are clear.

### 2.2. Sentences That Are Not Yet Definite Propositions

| Sentence | Is it a definite proposition yet? | Why? |
| --- | --- | --- |
| "4 > 2" | **Yes** | Has a clear true value |
| "11 is an even number" | **Yes** | Has a clear false value |
| "Have you logged in yet?" | **No** | It is a question |
| "Restart the server!" | **No** | It is a command |
| "x > 10" | **Not yet** | It is a predicate/open sentence; x is unknown |
| "It will rain tomorrow" | **Needs context** | Needs location and date of utterance to determine content |
| "This software is good" | **Underspecified** | "Good" requires specific criteria or interpretation |

If we substitute **x = 12**, the open sentence **x > 10** becomes a true proposition; if we substitute **x = 7**, it becomes a false proposition. Another way is to use quantifiers such as "for all x" or "there exists x", but that belongs to **predicate logic**, which will be distinguished in a later section.

A statement involving time is not automatically "not a proposition": once the subject, point in time, and verification method are specified, it can have a truth value.

### 2.3. Propositional Symbols

We often use the letters **p, q, r** to represent statements:

- **p:** "The user is logged in."
- **q:** "The user has edit permission."
- **r:** "The document is locked."

Then, instead of repeating long sentences, we write expressions such as:

\[
p\land q\land\neg r
\]

This expression reads: **logged in AND has edit permission AND the document is NOT locked**.

It is important to maintain **a consistent meaning for each symbol** throughout the problem. If p initially means "logged in" but midway through the problem p is used for "has permission", all subsequent reasoning can fail even if symbolic manipulation is correct.

## 3. Truth Values and Truth Tables

### 3.1. Two Basic Values

Common notation:

| Value | English | Common Symbols | Typical Representation in Programs |
| --- | --- | --- | --- |
| True | True | **T**, **1** | **True** or **true** |
| False | False | **F**, **0** | **False** or **false** |

In propositional logic, **1 and 0 are symbols for truth values**. In programming languages, conversions between numbers and Boolean types depend on the language; one should not assume they are the same data type.

### 3.2. What Is a Truth Table?

A **truth table** lists every possible assignment of values to input propositions and the resulting value of the expression under each assignment.

With one variable p, there are **2** cases. With two variables p, q, there are **4** cases. In general, with **n** independent propositional variables, there are:

\[
2^n
\]

truth value assignments.

For example: 3 variables p, q, r produce **8** rows; 10 variables produce **1,024** rows; 20 variables produce **1,048,576** rows. Precisely because the number of rows grows exponentially, constructing a full table quickly becomes expensive when the number of variables is large.

Truth tables are well suited for learning how to reason and checking small expressions; for large formulas, algebraic transformations or logic satisfiability solvers may be needed.

## 4. Negation NOT — \(\neg p\)

**Negation** flips true to false and false to true:

| p | \(\neg p\) |
| --- | --- |
| T | F |
| F | T |

If p is "The account has been verified", then \(\neg p\) is "The account has not been verified".

In Python, Boolean negation is written with **not**:

~~~python
da_xac_thuc = False
print(not da_xac_thuc)  # True
~~~

Note the difference between **negating a proposition** and **stating a different proposition**. For example, "The user is not an administrator" is the negation of "The user is an administrator"; whereas "The user is a guest" is not necessarily equivalent to that negation, because there may be staff, editor, or owner roles.

Sometimes the statement "not tall" is not equivalent to "short" because there is also "medium". Therefore, the value domain must be specified before replacing a negation by naming another state.

## 5. Conjunction AND — \(p\land q\)

**AND** is true when **both** input propositions are true.

| p | q | \(p\land q\) |
| --- | --- | --- |
| T | T | T |
| T | F | F |
| F | T | F |
| F | F | F |

Example:

- **p:** The user is logged in.
- **q:** The user has agreed to the terms.
- **p ∧ q:** Proceed only when both conditions are met.

In Python:

~~~python
da_dang_nhap = True
da_dong_y = False

co_the_tiep_tuc = da_dang_nhap and da_dong_y
print(co_the_tiep_tuc)  # False
~~~

If a requirement specifies three mandatory conditions, we connect all three with AND. If even **one** condition is false, the entire AND expression is false.

At the digital electronics level, an **AND gate** takes input bit signals and produces output 1 only when all required bits are 1. This is a direct bridge between logical operations and hardware.

## 6. Disjunction OR — \(p\lor q\)

**OR** in classical propositional logic is **inclusive OR**: the result is true when **at least one** proposition is true, including when **both** are true.

| p | q | \(p\lor q\) |
| --- | --- | --- |
| T | T | T |
| T | F | T |
| F | T | T |
| F | F | F |

For example, a user is allowed to view a report if they are the **owner or administrator**. Someone holding both roles still has permission.

~~~python
la_chu_so_huu = True
la_quan_tri_vien = True

co_quyen_xem = la_chu_so_huu or la_quan_tri_vien
print(co_quyen_xem)  # True
~~~

### 6.1. Why Ask Whether "Or" Is Inclusive or Exclusive?

In everyday language, "You can choose A or B" sometimes means **choose only one**. However, the symbol \(\lor\) allows **both**. When a specification states "choose one of the two", it is necessary to determine whether selecting both options at the same time is accepted.

Clear phrasings:

- "**At least one** of A and B" corresponds to inclusive OR.
- "**Exactly one** of A and B" corresponds to XOR.
- "**At most one** of A and B" corresponds to the negation of AND: \(\neg(p\land q)\).

These three rules lead to three different sets of results.

## 7. Exclusive Disjunction XOR — \(p\oplus q\)

**XOR** (*exclusive OR*) is true when **exactly one** of the two propositions is true, and false when they have the same value.

| p | q | \(p\oplus q\) |
| --- | --- | --- |
| T | T | F |
| T | F | T |
| F | T | T |
| F | F | F |

Example: a configuration requires selecting **exactly one** of two modes: "manual" or "automatic".

XOR can be written using basic operations:

\[
p\oplus q\equiv (p\lor q)\land\neg(p\land q).
\]

Another equivalent form:

\[
p\oplus q\equiv(p\land\neg q)\lor(\neg p\land q).
\]

In Python, for **two Boolean values**, the **!=** operator checks whether they differ; the **^** operator also performs XOR on Booleans:

~~~python
che_do_thu_cong = True
che_do_tu_dong = False

dung_mot_che_do = che_do_thu_cong != che_do_tu_dong
print(dung_mot_che_do)  # True

print(che_do_thu_cong ^ che_do_tu_dong)  # True
~~~

The **^** symbol is also used for **bitwise** XOR on integers. Therefore, one should distinguish operators by data type and programming language semantics. When three or more options are involved and the requirement is "exactly one", you cannot simply chain XOR indiscriminately: chained XOR indicates that **an odd number of conditions are true**, not **exactly one**.

## 8. Implication — \(p\rightarrow q\)

Implication is read as **"if p then q"**.

Truth table:

| p | q | \(p\rightarrow q\) |
| --- | --- | --- |
| T | T | T |
| T | F | **F** |
| F | T | T |
| F | F | T |

Implication is **false** only when p is true and q is false.

### 8.1. Example: Permission Condition

Let:

- p: "The user is allowed to edit."
- q: "The user is authenticated."

The rule **p → q** means: **if allowed to edit, then must be authenticated**.

- Has permission and authenticated: does not violate the rule.
- Has permission but not authenticated: **violates the rule**.
- Does not have permission and authenticated: does not violate.
- Does not have permission and not authenticated: does not violate.

The rule **does not say** that every authenticated person must have edit permission. That would be the converse direction, \(q\rightarrow p\), which is usually false in an authorization system.

### 8.2. Why Is Implication True When the Antecedent Is False?

For example, "If a number is a multiple of 4, then it is even." The statement is true even when we consider the number **3**: 3 is not a multiple of 4, so it cannot be a counterexample to this rule.

This is called **vacuous truth** of implication in classical logic. It differs from the conversational intuition that "if... then..." must describe a causal relationship or a fulfilled promise.

This also helps distinguish:

- **p → q**: a formal rule between two truth values.
- **"p causes q"**: a causal statement, requiring evidence of intervention and mechanism; it cannot be inferred from a truth table alone.

### 8.3. Sufficient Condition and Necessary Condition

In \(p\rightarrow q\):

- **p is a sufficient condition for q** within the scope of the stated rule: whenever p is true, q must be true.
- **q is a necessary condition for p**: if q is false, p cannot be true while still satisfying the rule.

Example: "To enter the server room, one must have a valid badge":

- "Entering the server room" **suffices to imply** "having a valid badge".
- "Having a valid badge" **is necessary** but not necessarily **sufficient** to enter; the user might still lack authorization.

Two easily confused phrasings:

- "**If A then B**" is \(A\rightarrow B\).
- "**A only if B**" is also \(A\rightarrow B\).
- "**A if B**" is \(B\rightarrow A\), when "if" is used strictly in the conditional sense.
- "**A if and only if B**" is \(A\leftrightarrow B\).

In business descriptions, it is good practice to convert statements into explicit conditions and verify the stakeholder's intent, because natural language can be ambiguous.

### 8.4. Equivalent Expression

An implication can be written using only NOT and OR:

\[
p\rightarrow q\equiv\neg p\lor q.
\]

Verification table:

| p | q | \(p\rightarrow q\) | \(\neg p\lor q\) |
| --- | --- | --- | --- |
| T | T | T | T |
| T | F | F | F |
| F | T | T | T |
| F | F | T | T |

The table has completely identical result columns, so the two expressions are **logically equivalent**.

This is **material implication** in classical logic. It does not capture every nuance of conditional sentences in everyday communication.

## 9. Biconditional — \(p\leftrightarrow q\)

**Biconditional**, or **IFF** (*if and only if*), is true when both propositions have **the same truth value**.

| p | q | \(p\leftrightarrow q\) |
| --- | --- | --- |
| T | T | T |
| T | F | F |
| F | T | F |
| F | F | T |

Definition:

\[
p\leftrightarrow q\equiv(p\rightarrow q)\land(q\rightarrow p).
\]

Also:

\[
p\leftrightarrow q\equiv(p\land q)\lor(\neg p\land\neg q).
\]

Example: "An integer n is considered **even if and only if** n is divisible by 2." Here both directions are true by the definition of an even number.

In system specifications, the statement "Status is **ACTIVE** if and only if the contract is still valid" is a strong commitment: not only does a valid contract imply ACTIVE, but whenever status is ACTIVE, the contract must be valid. If the data has states such as "suspended", "pending sync", or "verifying", this commitment may be too strong.

## 10. Combined Truth Table

Here is a reference table of the two-input operators covered:

| p | q | \(\neg p\) | \(p\land q\) | \(p\lor q\) | \(p\oplus q\) | \(p\rightarrow q\) | \(p\leftrightarrow q\) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T | T | F | T | T | F | T | T |
| T | F | F | F | T | T | F | F |
| F | T | T | F | T | T | T | F |
| F | F | T | F | F | F | T | T |

To remember:

- **NOT**: flips true/false.
- **AND**: all conditions are true.
- **OR**: at least one condition is true.
- **XOR**: exactly one condition is true (for two inputs).
- **IMPLIES**: false only when antecedent is true and consequent is false.
- **IFF**: both sides are true or both are false.

### 10.1. How to Evaluate a Compound Expression

Consider the expression:

\[
F=(p\land q)\lor\neg r.
\]

With \(p=T,\ q=F,\ r=F\):

1. \(p\land q=T\land F=F\).
2. \(\neg r=\neg F=T\).
3. \(F=F\lor T=T\).

Another example:

\[
G=(p\lor q)\land(\neg p\lor r).
\]

With \(p=T,\ q=F,\ r=F\):

1. \(p\lor q=T\).
2. \(\neg p=F\), so \(\neg p\lor r=F\).
3. \(G=T\land F=F\).

Evaluating subexpressions step by step helps avoid mistakes when formulas are long.

### 10.2. Operator Precedence

In introductory logic texts, a common convention is NOT before AND, then OR, implication, and finally biconditional. However, **conventions and operator precedence can differ across texts and programming languages**; XOR also has no universal precedence across notation systems.

**Use parentheses to express your exact intent**, for example:

\[
p\lor(q\land r)\quad\text{differs from}\quad(p\lor q)\land r.
\]

At \(p=T,\ q=F,\ r=F\), the first expression is true while the second is false.

In Python, among commonly used Boolean logical operators, the precedence order is **not → and → or**. Comparison operators, bitwise operators, and other syntax have their own rules, so parentheses still make code easier to read and reduce bugs.

## 11. Logical Equivalence and Transformation Laws

Two formulas are **logically equivalent** when they **yield the same truth value for every assignment** of the variables involved.

Notation:

\[
A\equiv B.
\]

This is **stronger** than them both being true in one specific situation. If we find **a single assignment** where A and B differ, we have proven they are **not equivalent**.

### 11.1. Important Laws

| Law Name | Formula |
| --- | --- |
| Double negation | \(\neg(\neg p)\equiv p\) |
| Commutativity of AND | \(p\land q\equiv q\land p\) |
| Commutativity of OR | \(p\lor q\equiv q\lor p\) |
| Associativity of AND | \((p\land q)\land r\equiv p\land(q\land r)\) |
| Associativity of OR | \((p\lor q)\lor r\equiv p\lor(q\lor r)\) |
| Distributivity of AND | \(p\land(q\lor r)\equiv(p\land q)\lor(p\land r)\) |
| Distributivity of OR | \(p\lor(q\land r)\equiv(p\lor q)\land(p\lor r)\) |
| Idempotence of AND | \(p\land p\equiv p\) |
| Idempotence of OR | \(p\lor p\equiv p\) |
| Absorption of AND | \(p\land(p\lor q)\equiv p\) |
| Absorption of OR | \(p\lor(p\land q)\equiv p\) |
| Identity of AND | \(p\land T\equiv p\) |
| Identity of OR | \(p\lor F\equiv p\) |
| Domination (annihilation) of AND | \(p\land F\equiv F\) |
| Domination (annihilation) of OR | \(p\lor T\equiv T\) |
| Negation (contradiction) | \(p\land\neg p\equiv F\) |
| Excluded middle | \(p\lor\neg p\equiv T\) |

These laws belong to **two-valued** Boolean logic. They should not be applied mechanically to **NULL** data in SQL or to a language with different evaluation rules without checking the semantics.

### 11.2. De Morgan's Two Laws

A pair of laws especially useful when negating compound conditions:

\[
\neg(p\land q)\equiv\neg p\lor\neg q.
\]

\[
\neg(p\lor q)\equiv\neg p\land\neg q.
\]

Interpretation:

- "**Not both A and B are true**" is equivalent to "**A is false or B is false**".
- "**Neither A nor B is true**" is equivalent to "**A is false and B is false**".

Example: a requirement to **deny access** when the user is *not logged in* or *lacks permission*:

\[
\neg(\text{logged in}\land\text{has permission})
\equiv
\neg\text{logged in}\lor\neg\text{has permission}.
\]

If written mistakenly as "not logged in **and** lacks permission", we would miss the case where the user is logged in but lacks permission.

### 11.3. Proving a Law Using a Truth Table

Check \(\neg(p\land q)\equiv\neg p\lor\neg q\):

| p | q | \(p\land q\) | \(\neg(p\land q)\) | \(\neg p\lor\neg q\) |
| --- | --- | --- | --- | --- |
| T | T | T | F | F |
| T | F | F | T | T |
| F | T | F | T | T |
| F | F | F | T | T |

Because the last two columns are identical across **all rows**, the law is proven for two Boolean variables.

### 11.4. Step-by-Step Transformation

Given:

\[
H=\neg(p\land(q\lor r)).
\]

Apply De Morgan's law to the outer negation:

\[
H\equiv\neg p\lor\neg(q\lor r).
\]

Apply De Morgan's law inside:

\[
H\equiv\neg p\lor(\neg q\land\neg r).
\]

The final expression can be useful when writing a denial condition: either condition p is not met, or both options q and r are not met.

When transforming expressions in **real programs**, one must also consider function side effects, exceptions, and evaluation order; equivalence in **pure Boolean value** does not necessarily mean two code snippets have the same behavior if operands call functions with side effects.

## 12. Tautology, Contradiction, and Satisfiability

Not every formula is true or false under every assignment. We classify them as follows:

| Type | Definition | Example |
| --- | --- | --- |
| **Tautology** | True under every assignment | \(p\lor\neg p\) |
| **Contradiction** | False under every assignment | \(p\land\neg p\) |
| **Satisfiable** | True under **at least one** assignment | \(p\land q\) |
| **Contingency** | Has assignments making it true and assignments making it false | \(p\rightarrow q\) |

Distinctions to keep in mind:

- Every tautology is **satisfiable**, because it is true under at least one assignment.
- A contradictory formula is **unsatisfiable**.
- "Satisfiable" **does not mean** "always true".
- A contingent formula is one that **has both true cases and false cases**.

Example rule:

\[
\text{allow} = p\land\neg p
\]

is a contradiction: no user can satisfy it if p always carries the same meaning and same state in a single evaluation. In software specifications, this is a sign of conflicting requirements in the design.

### 12.1. The SAT Problem

**SAT (Boolean satisfiability)** asks: *Is there any True/False assignment that makes a logical formula true?*

Example:

\[
(p\lor q)\land(\neg p\lor r).
\]

Choosing \(p=T,\ q=F,\ r=T\) makes both sides of AND true; the formula is **satisfiable**.

A SAT solver can check the existence of solutions for large sets of constraints. Applications include hardware verification, configuration checking, scheduling, bug analysis, and checking whether rules contain contradictions. With few variables, we can scan all **\(2^n\)** assignments; with many variables, specialized algorithms and representations are often more efficient than brute-force enumeration, even though the general SAT problem has high theoretical complexity.

### 12.2. Normal Forms: CNF and DNF

Two common formula forms:

- **CNF — Conjunctive Normal Form:** AND of disjunctions (OR groups), e.g., \((p\lor q)\land(\neg p\lor r)\).
- **DNF — Disjunctive Normal Form:** OR of conjunctions (AND groups), e.g., \((p\land q)\lor(\neg p\land r)\).

The two examples above **are not claimed to be equivalent**; they merely illustrate structure. When converting a formula to CNF or DNF, valid transformations must be used to preserve semantics.

## 13. From Propositions to Inference

Knowing how to evaluate the truth/falsity of a formula is one step. **Inference (reasoning)** further asks: from given propositions, are we permitted to conclude another proposition?

### 13.1. Validity of an Inference

An inference is **valid** when **there exists no** value assignment that makes **all premises true** while the **conclusion is false**.

Validity concerns the **structure of the inference**, not whether the premises are actually true in real life.

A **sound** argument requires both:

1. A valid inference form.
2. Premises that are actually true in the interpretation under consideration.

### 13.2. Modus Ponens — Affirming the Antecedent

~~~text
p → q
p
──────
q
~~~

Example:

- If an account is locked, then the account cannot log in.
- Account A is locked.
- Therefore, Account A cannot log in.

This is a valid structure. Applying it to a real account still requires verifying the premise "is locked".

### 13.3. Modus Tollens — Denying the Consequent

~~~text
p → q
¬q
──────
¬p
~~~

Example:

- If a connection is accepted, then it has passed authentication verification.
- This connection **has not** passed authentication verification.
- Therefore, this connection is **not** accepted (if the system enforces the stated rule).

This is also a valid inference.

### 13.4. Counterexamples for Invalid Inference

Common mistake: **affirming the consequent**.

~~~text
p → q
q
──────
p      (INVALID)
~~~

Example:

- If a number is divisible by 4, then it is even.
- The number 6 is even.
- Therefore, 6 is divisible by 4.

The conclusion is false. The counterexample has \(p=F\), \(q=T\), making **both premises true** while the conclusion p is false.

Another mistake: **denying the antecedent**.

~~~text
p → q
¬p
──────
¬q     (INVALID)
~~~

The example "Not divisible by 4, therefore the number is not even" is refuted by the number 6.

### 13.5. Contrapositive, Converse, and Inverse

For \(p\rightarrow q\):

| Name | Formula | Equivalent to \(p\rightarrow q\)? |
| --- | --- | --- |
| **Original proposition** | \(p\rightarrow q\) | Yes, itself |
| **Converse** | \(q\rightarrow p\) | **Not necessarily** |
| **Contrapositive** | \(\neg q\rightarrow\neg p\) | **Yes** |
| **Inverse** | \(\neg p\rightarrow\neg q\) | **Not necessarily** |

The converse and the inverse are **equivalent to each other**, but not necessarily equivalent to the original proposition.

For example, "If divisible by 4 then even" is equivalent to "If not even then not divisible by 4". It is **not** equivalent to "If even then divisible by 4".

This is why writing the correct direction of conditionals in business requirements is so important.

## 14. Generating and Checking Truth Tables with Python

We can use a program to enumerate all assignments for a small expression. Python provides **itertools.product** to generate Boolean combinations.

~~~python
from itertools import product

print("p     q     NOT p   AND    OR     XOR    IMPLIES  IFF")
for p, q in product((True, False), repeat=2):
    not_p = not p
    and_pq = p and q
    or_pq = p or q
    xor_pq = p != q
    implies = (not p) or q
    iff = p == q
    print(
        f"{str(p):5} {str(q):5} {str(not_p):7} "
        f"{str(and_pq):6} {str(or_pq):6} "
        f"{str(xor_pq):6} {str(implies):8} {iff}"
    )
~~~

Explanation:

1. **product((True, False), repeat=2)** generates exactly **4** pairs.
2. The variable **implies** expresses \(p\rightarrow q\) via \(\neg p\lor q\).
3. The variable **iff** uses equality comparison between two Booleans.
4. Results are printed row by row for comparison with the truth table.

Let's test De Morgan's two laws:

~~~python
from itertools import product

for p, q in product((False, True), repeat=2):
    assert (not (p and q)) == ((not p) or (not q))
    assert (not (p or q)) == ((not p) and (not q))

print("Hai luat De Morgan dung voi moi phep gan Boolean.")
~~~

Exhaustive enumeration requires about **O(2^n)** assignments for n variables. If evaluating a formula with **m** logical operations at each assignment, the direct cost can be around **O(m × 2^n)**. This is a concrete example of how **algorithmic complexity** arises from a logic verification tool.

The code above is suitable for pure Boolean expressions. It is not sufficient to prove that a program involving networking, mutable data, side effects, and concurrency is correct in every scenario.

## 15. Application 1: Conditionals and Authorization in Programs

Suppose a service allows editing a document when the user:

1. Is authenticated.
2. Is the **document owner or administrator**.
3. Is not suspended.

Let:

- p: authenticated;
- q: document owner;
- r: administrator;
- s: suspended.

Allow rule:

\[
A=p\land(q\lor r)\land\neg s.
\]

### 15.1. Direct Implementation

~~~python
def co_quyen_sua(da_xac_thuc, la_chu, la_admin, bi_dinh_chi):
    return (
        da_xac_thuc
        and (la_chu or la_admin)
        and not bi_dinh_chi
    )

print(co_quyen_sua(True, True, False, False))   # True
print(co_quyen_sua(True, False, True, True))    # False
print(co_quyen_sua(False, True, False, False))  # False
~~~

The code above **assumes all four parameters are trustworthy Booleans**. In a real service, permissions must be verified from an authoritative server-side source; an **is_admin=True** flag sent from a browser is not sufficient to grant permission.

### 15.2. Negating to Write the Denial Condition

From the formula above:

\[
\neg A=\neg[p\land(q\lor r)\land\neg s].
\]

Applying De Morgan's law:

\[
\neg A\equiv\neg p\lor\neg(q\lor r)\lor s.
\]

Continuing:

\[
\neg A\equiv\neg p\lor(\neg q\land\neg r)\lor s.
\]

This means **deny** if:

- Not authenticated; **or**
- Neither owner nor administrator; **or**
- Suspended.

The allow and deny conditions are two equivalent representations **provided they read the same consistent state and all values are Booleans**.

### 15.3. Syntax Errors with Logical Consequences

In Python:

~~~python
vai_tro = "viewer"

# Wrong: the string "admin" is a truthy value.
if vai_tro == "owner" or "admin":
    print("Nhanh sai: nhanh nay luon duoc chay")

# Correct:
if vai_tro == "owner" or vai_tro == "admin":
    print("Co vai tro duoc phep")

# Also correct, clear when comparing multiple values:
if vai_tro in ("owner", "admin"):
    print("Co vai tro duoc phep")
~~~

The first mistake is an important example: the interpreter evaluates **the two operands of OR**, rather than understanding "owner or admin" in the human sense. A non-empty string is **truthy**, so the branch always executes.

A similar mistake:

~~~python
x = 3

if x == 1 or 2:  # Wrong if intending to check whether x equals 1 or 2.
    print("Nhanh nay van duoc chay khi x = 3")

if x == 1 or x == 2:  # Correct.
    print("x bang 1 hoac 2")
~~~

This is why rules should be expressed as formulas before translating into code, and then unit-tested for each case.

### 15.4. Short-Circuiting and Side Effects

In many programming languages, **AND** and **OR** are evaluated using **short-circuit evaluation**:

- For **A AND B**, if A is already false, B can be skipped.
- For **A OR B**, if A is already true, B can be skipped.

In Python:

~~~python
du_lieu = None

# The second condition is not evaluated when du_lieu is None.
if du_lieu is not None and len(du_lieu) > 0:
    print("Co du lieu")
~~~

When transforming a program's logical expression, watch out for **evaluation order, exceptions, and side effects**. For instance, swapping two conditions where one calls an API, writes logs, or updates state can alter program behavior even if the pure Boolean expressions are equivalent.

In addition, Python's **and** and **or** operators can return **the original operand** rather than necessarily a `bool`. When a specification requires an exact Boolean, validate types and semantics instead of relying on arbitrary truthy/falsy values.

## 16. Application 2: Representing Logic with Digital Circuits

Boolean logic is the foundation of **logic gates** in hardware:

| Operation | Corresponding Gate | Meaning |
| --- | --- | --- |
| \(\neg p\) | NOT | Inverts the signal |
| \(p\land q\) | AND | Output is 1 when both inputs are 1 |
| \(p\lor q\) | OR | Output is 1 when at least one input is 1 |
| \(p\oplus q\) | XOR | Output is 1 when the two inputs differ |
| \(\neg(p\land q)\) | NAND | Negated AND |
| \(\neg(p\lor q)\) | NOR | Negated OR |

A **half adder** circuit takes two bits \(a,b\) and computes:

\[
\text{sum}=a\oplus b,\qquad
\text{carry}=a\land b.
\]

Table:

| a | b | sum | carry |
| --- | --- | --- | --- |
| 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 1 |

When adding two bits equal to 1, the sum at the current position is 0 and the carry to the next column is 1. From small building blocks like this, hardware can construct larger arithmetic circuits.

~~~mermaid
flowchart LR
    A["Bit a"] --> X["XOR"]
    B["Bit b"] --> X
    A --> Y["AND"]
    B --> Y
    X --> S["sum"]
    Y --> C["carry"]
~~~

Logical equivalence helps **simplify circuits** to reduce gate counts or change structure, but actual cost is also affected by signal propagation delay, manufacturing technology, and hardware constraints. A formula with fewer symbols does not necessarily produce a faster physical circuit.

## 17. Application 3: Logic in Databases and Missing Data

### 17.1. Classical Boolean Differs from UNKNOWN in SQL

In SQL, comparisons involving **NULL** usually yield **UNKNOWN** — a third logical state in query conditions, not False.

Example:

~~~sql
SELECT *
FROM students
WHERE graduated = TRUE;
~~~

If the **graduated** field is NULL, the condition **graduated = TRUE** evaluates to UNKNOWN. The **WHERE** clause keeps only rows whose condition evaluates to **TRUE**, so NULL rows do not appear.

In standard SQL, comparing **NULL = NULL** also yields UNKNOWN; to check for NULL values, use **IS NULL** or **IS NOT NULL**.

~~~sql
SELECT *
FROM students
WHERE graduated IS NULL;
~~~

Point to remember: "**unknown whether graduated or not**" differs from "**not graduated**". If missing data is treated as False, reports and business rules may become wrong.

### 17.2. Three-Valued Logic: Typical Cases

| A | B | A AND B | A OR B |
| --- | --- | --- | --- |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Also, **NOT UNKNOWN** remains **UNKNOWN**.

Some familiar identities of two-valued Boolean logic no longer hold across all cases when UNKNOWN is present; for instance:

\[
p\lor\neg p
\]

yields **UNKNOWN** if p is UNKNOWN, rather than TRUE. Thus one cannot assume that every transformation learned in two-valued truth tables preserves the same semantics when applied directly to SQL queries with NULL.

### 17.3. Checking State Before Deciding

If a user is only allowed to view a document when **authenticated AND authorized**, an **undetermined** permission value should not automatically become "allowed". Safe design generally requires sufficiently reliable state before granting access; how errors are displayed, verification is requested, or retries are handled must be explicitly specified.

The distinction between **False**, **UNKNOWN**, **connection error**, and **no response received** also appears in networking, distributed systems, and authorization services. Collapsing all of them into a single Boolean variable often loses information needed for correct handling.

## 18. Application 4: Logic in Algorithms and Systems

### 18.1. Specifications and Invariants

A rule might state:

> "If a funds transfer operation has been confirmed, then the balances of the two accounts must satisfy the approved update rule."

One can use \(p\rightarrow q\) as part of a check condition: **p** is "transaction confirmed", and **q** is "related updates satisfy the invariant".

However, writing a formula **does not enforce** the requirement by itself. Database write operations also need appropriate transaction mechanisms and error handling when two processes access data concurrently.

### 18.2. Search Query Logic

Suppose a document filter requires:

- The document belongs to the computer science field (**p**).
- At the same time, the document is free (**q**) **or** the user has a paid plan (**r**).

Correct expression:

\[
p\land(q\lor r).
\]

If written as:

\[
(p\land q)\lor r,
\]

the system could also return documents **not in computer science** to paid users. A change in parenthesis placement alters the result set, even though the program still runs.

### 18.3. Operating System and Network State

Programs make decisions based on many states: whether a file is open, whether a process has access permission, whether a connection is still active, whether a request has been acknowledged. Boolean operations help express **decision rules**; however, one must clearly define:

- At what time is the state measured?
- Is the information still valid when the action is performed?
- Can two processes modify the state concurrently?
- When state is unknown due to a timeout, should the system return an error, retry, or continue?

For example, checking "file exists" before opening the file can encounter the case where the file is deleted in between. This is the **time-of-check to time-of-use** issue. A Boolean expression being true at check time does not guarantee the state remains true when the subsequent operation executes.

### 18.4. Logic and Complexity

An expression with a fixed number of conditions can typically be evaluated in constant time and memory relative to input data size, **provided** each subcondition has constant cost.

However, if a subcondition queries an entire database, calls a network API, or scans a list of n elements, the overall expression cannot be considered O(1). Program complexity depends on **the actual cost of subconditions**, the evaluation strategy, and the data structures used.

## 19. Distinguishing Propositional Logic from Predicate Logic

Propositional logic treats p and q as **atomic** propositions without analyzing their internal components. Yet many requirements in computer science speak about **all** objects or **the existence** of an object.

Examples:

- "Every authenticated student has an identifier."
- "There exists a server currently processing requests."

We typically use **predicate logic** to express this:

\[
\forall x,\ \text{Authenticated}(x)\rightarrow\text{HasId}(x)
\]

and:

\[
\exists s,\ \text{ProcessingRequest}(s).
\]

Where:

- \(\forall\) means **for all** objects in the domain of discourse.
- \(\exists\) means **there exists at least one** object.
- Expressions like **Authenticated(x)** are predicates with arguments.

These two examples illustrate the limits of propositional logic when describing relationships across multiple objects. The focus of the current lesson remains propositions that already have truth values and their combinations.

## 20. Common Reasoning and Programming Mistakes

| Mistake | Example | How to Avoid |
| --- | --- | --- |
| **Confusing OR with XOR** | "Choose A or B" yet the system allows both | Clarify "at least one" vs. "exactly one" |
| **Reversing implication** | "Has permission then authenticated" read as "authenticated then has permission" | Write p → q and test the converse with a counterexample |
| **Confusing correlation with causation** | "If CPU is high then latency is high" taken to mean CPU is always the cause | Separate logical rules from causal evidence |
| **Wrong parentheses** | \(p\land(q\lor r)\) changed to \((p\land q)\lor r\) | Use explicit parentheses and check the truth table |
| **Wrong negation** | \(\neg(p\lor q)\) written as \(\neg p\lor\neg q\) | Use De Morgan's law: \(\neg p\land\neg q\) |
| **Treating False as unknown** | Unanswered permission converted arbitrarily to False or True | Model UNKNOWN and errors independently |
| **Confusing truthy values with Boolean** | In Python, a non-empty string evaluates as true | Check types and write complete comparisons |
| **Forgetting short-circuiting** | Swapping the order of two condition functions with side effects | Separate pure logic from side-effecting operations |
| **Assuming truth tables solve all bugs** | Correct rule yet data writes have race conditions | Test transactions, concurrency, and timing |
| **Not specifying the domain** | "Every user has permission" without knowing which account types | Specify objects, permissions, and scope before quantifying |

## 21. Practice Exercises

### Exercise 1 — Classify Sentences

Given the following sentences, determine which are **definite propositions** and which are not yet propositions:

1. "9 > 5."
2. "Do you use Linux?"
3. "Delete this file."
4. "n is divisible by 3."
5. "17 is a prime number."
6. "Server S stopped working at 12:00 UTC on January 1, 2026."

For sentences that are not yet propositions but can be converted, state how to provide sufficient context.

### Exercise 2 — Evaluate Truth Values

Given \(p=T,\ q=F,\ r=T\). Compute:

1. \(\neg p\).
2. \(p\land q\).
3. \(q\lor r\).
4. \(p\oplus r\).
5. \(q\rightarrow p\).
6. \(p\leftrightarrow r\).
7. \((p\land\neg q)\lor r\).
8. \(\neg(p\lor q)\).

### Exercise 3 — OR and XOR

A system allows users to receive notifications via email or SMS:

1. If the requirement is "**at least one** channel", which expression is used?
2. If the requirement is "**exactly one** channel", which expression is used?
3. When both email and SMS are selected, what do the two expressions return?

### Exercise 4 — Implication and Contrapositive

Given the rule "If a user has permission to delete a document, then the user is authenticated".

1. Write it as \(p\rightarrow q\), explaining p and q.
2. Write the equivalent **contrapositive**.
3. Why can we not infer "If authenticated, then allowed to delete the document"?

### Exercise 5 — Check Equivalence

Verify using a truth table or transformation laws:

\[
\neg(p\lor(q\land r))\stackrel{?}{\equiv}\neg p\land(\neg q\lor\neg r).
\]

Are the two sides equivalent? State the laws used.

### Exercise 6 — Counterexample for Invalid Inference

Given two premises:

- "If an integer n is divisible by 6, then n is divisible by 3."
- "n is divisible by 3."

Can we conclude "n is divisible by 6"? Find a specific n that refutes this inference.

### Exercise 7 — Authorization Rule

Given \(A=p\land(q\lor r)\land\neg s\), where:

- p: authenticated;
- q: document owner;
- r: administrator;
- s: suspended.

1. Evaluate A when \(p=T,q=F,r=T,s=T\).
2. Evaluate A when \(p=T,q=F,r=T,s=F\).
3. Write the denial expression \(\neg A\) using NOT, AND, OR.

### Exercise 8 — SQL and NULL

A data row has the field **verified = NULL**. Does the SQL condition **verified = TRUE** evaluate to TRUE, FALSE, or UNKNOWN? Is that row selected by **WHERE verified = TRUE**? If you need to find rows where verification information has not been provided, what check should you use?

### Exercise 9 — Complexity

Suppose there are 15 independent Boolean variables.

1. How many rows does the full truth table have?
2. If each row requires evaluating 50 logical operations, what is the brute-force cost in terms of n and m?
3. Why is a full truth table not a good choice when the number of variables is very large?

### Exercise 10 — Design Problem

A service allows downloading a report when:

- The user is logged in.
- The user is the report owner **or** administrator.
- The report is not locked.
- The report delivery service is running.

Write the logical formula using the necessary Boolean variables and propose **three important test scenarios**. If the user's authentication status is **unknown** because a remote service timed out, is two-valued logic sufficient to fully explain the system's behavior?

## 22. Suggested Solutions

**Exercise 1:** Sentences (1), (5), and (6) are propositions (with subject and time specified in sentence 6); (2) is a question, (3) is a command, and (4) is an open sentence. For (4), specifying n = 9 produces a true proposition and n = 10 produces a false proposition; one can also add a quantifier and a domain of discourse.

**Exercise 2:** (1) F; (2) F; (3) T; (4) F; (5) T; (6) T; (7) T; (8) F. In (5), the antecedent q is false, so \(q\rightarrow p\) is true.

**Exercise 3:** (1) \(e\lor s\). (2) \(e\oplus s\). (3) When both are true, OR yields T while XOR yields F.

**Exercise 4:** Let p be "allowed to delete" and q be "authenticated", giving \(p\rightarrow q\). The contrapositive is \(\neg q\rightarrow\neg p\): "If not authenticated, then not allowed to delete". The direction \(q\rightarrow p\) cannot be inferred because authentication alone may not be sufficient to grant permission.

**Exercise 5:** The two expressions are **equivalent**. Using De Morgan's laws:

\[
\neg(p\lor(q\land r))
\equiv\neg p\land\neg(q\land r)
\equiv\neg p\land(\neg q\lor\neg r).
\]

**Exercise 6:** No. Choose **n = 9**: divisible by 3 but not divisible by 6. This is the fallacy of **affirming the consequent**.

**Exercise 7:** (1) F because s being true makes \(\neg s=F\). (2) T. (3) \(\neg A\equiv\neg p\lor(\neg q\land\neg r)\lor s\).

**Exercise 8:** The result is **UNKNOWN**, and the row is not kept by WHERE because WHERE selects only TRUE. Use **verified IS NULL** to find NULL values.

**Exercise 9:** (1) \(2^{15}=32,768\) rows. (2) Approximately **O(m × 2^n)** if using m evaluations per assignment. (3) The number of rows grows exponentially, consuming excessive time and memory if all rows are stored; algebraic transformations or SAT solvers can be used for appropriate problems.

**Exercise 10:** Let p = logged in, q = report owner, r = administrator, s = report locked, t = service running:

\[
A=p\land(q\lor r)\land\neg s\land t.
\]

One can test: (i) logged in, owner, unlocked, service running → allow; (ii) logged in, administrator, but report locked → deny; (iii) not logged in even though owner → deny. We use **five variables** because there are five distinct conditions. If authentication status is unknown due to a timeout, a True/False-only model cannot describe **the unknown cause**; an error-handling contract, pending state, or fail-safe denial rule according to the specification is needed.

## 23. Conclusion

A **proposition** is a statement unit with a definite truth value under an interpretation; **truth tables** help verify every true/false combination; **logical operators** allow complex rules to be expressed in concise, exact formulas. When using implication, distinguish **necessary** and **sufficient** conditions; when transforming formulas, apply equivalence laws and check counterexamples to avoid reversing direction or misplacing parentheses.

In computer science, logic appears everywhere from **digital circuits and bitwise operations** to **conditional statements, algorithms, authorization, database queries, requirement verification, and reasoning about systems**. Writing accurate formulas is foundational; ensuring a program operates reliably in practice also requires specifying data, timing, unknown states, side effects, concurrency, and check complexity.

A programmer with strong logical thinking does not merely ask "does the program run?", but also asks **"what exact rule does this formula express, under what conditions does it hold, and is there any counterexample that exposes a misunderstanding?"**
