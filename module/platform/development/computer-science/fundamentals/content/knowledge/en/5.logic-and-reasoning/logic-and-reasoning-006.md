# Negating Quantified Expressions and Avoiding Quantifier Order Mistakes

Negating a quantified statement is not as simple as inserting "not" at the start of the sentence. For instance, the negation of "**Every student takes at least one course**" must be "**At least one student takes no courses**". It is **not** "No student takes any course". This difference can cause us to misunderstand a system requirement, wrongly verify algorithm correctness, or write faulty database queries.

In the **Logic and Reasoning** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** course, this lesson builds the method for accurately negating statements containing "every", "there exists", "at least one", and "none", especially sentences with **nested quantifiers**. We will connect these logical rules to computational thinking, program specifications, algorithms, data structures, operating systems, networks, and databases.

## 1. Learning Outcomes

After this lesson, you can:

1. Identify the universal quantifier \(\forall\), existential quantifier \(\exists\), predicates, and domains of discourse.
2. Negate one or multiple quantifiers using the rule: **flip the quantifier type, negate the inner proposition**.
3. Preserve **quantifier order and scope** when negating; distinguish negation from arbitrarily swapping quantifier positions.
4. Convert back and forth between natural-language sentences, logical notation, and program conditions.
5. Identify a **counterexample** to refute a universal statement, or a **witness** to prove an existential statement.
6. Handle common edge cases: "if... then...", domain constraints, empty sets, free variables, and dependent quantifiers.
7. Apply negation reasoning to testing, algorithm verification, and SQL queries using `EXISTS`/`NOT EXISTS`.

## 2. Predicates, Domains, and Quantifiers

### 2.1. What Is a Predicate?

A **predicate** is a statement containing variables that becomes a true or false proposition only when the variables take specific values in a defined domain.

For example, with domain \(D=\mathbb{Z}\) (the integers), let:

\[
P(x):\quad x^2\ge 0.
\]

When \(x=3\), \(P(3)\) is true. When \(x=-2\), \(P(-2)\) is also true. We can state the property for the entire domain:

\[
\forall x\in\mathbb{Z},\quad x^2\ge 0.
\]

The symbol \(\forall\) reads "**for all**"; the symbol \(\exists\) reads "**there exists at least one**".

| Symbol | Reading | Truth Condition |
|---|---|---|
| \(\forall x\in D,\ P(x)\) | Every \(x\) in \(D\) satisfies \(P\) | No element in \(D\) makes \(P\) false |
| \(\exists x\in D,\ P(x)\) | At least one \(x\) in \(D\) satisfies \(P\) | At least one element in \(D\) makes \(P\) true |
| \(\neg P\) | Not \(P\) | \(P\) is false |
| \(P\land Q\) | \(P\) and \(Q\) | Both are true |
| \(P\lor Q\) | \(P\) or \(Q\) | At least one is true; inclusive "or" |
| \(P\Rightarrow Q\) | If \(P\) then \(Q\) | False only when \(P\) is true yet \(Q\) is false |

**The domain of discourse is part of the meaning.** The statement \(\exists x,\ x^2=2\) is false if \(x\) can only be chosen from the integers, yet true if the domain is the real numbers. One cannot negate or prove a statement properly without clarifying where the variables are drawn from.

### 2.2. Single and Multiple Quantifiers

With one variable:

\[
A:\quad \forall x\in\mathbb{Z},\quad x+0=x.
\]

With two variables:

\[
B:\quad \forall x\in\mathbb{Z}\ \exists y\in\mathbb{Z},\quad x+y=0.
\]

In \(B\), the meaning is: "For **each** integer \(x\), we can choose **an** integer \(y\) such that \(x+y=0\)." The value \(y\) may **depend on \(x\)**; specifically, choose \(y=-x\).

Meanwhile:

\[
C:\quad \exists y\in\mathbb{Z}\ \forall x\in\mathbb{Z},\quad x+y=0
\]

demands **a single value \(y\)** that works for all \(x\). This is false because the same \(y\) cannot simultaneously be \(0\) when \(x=0\) and \(-1\) when \(x=1\).

Same predicate \(x+y=0\) and same two quantifier types, yet **different order** makes \(B\) true and \(C\) false.

### 2.3. Scope of a Quantifier

In the expression:

\[
\forall x\in D,\quad \bigl(P(x)\Rightarrow\exists y\in E,\ R(x,y)\bigr),
\]

the quantifier \(\forall x\) governs everything inside the parentheses; the quantifier \(\exists y\) governs only \(R(x,y)\). When translating into prose, we must preserve this scope.

Variables governed by a quantifier are called **bound variables**. Variables appearing outside the scope of any corresponding quantifier are **free variables**. A formula with free variables usually lacks a standalone truth value until those variables' values are specified.

## 3. Rules for Negating a Single Quantifier

The two core rules are:

\[
\boxed{\neg\bigl(\forall x\in D,\ P(x)\bigr)
\ \equiv\ \exists x\in D,\ \neg P(x)}
\]

\[
\boxed{\neg\bigl(\exists x\in D,\ P(x)\bigr)
\ \equiv\ \forall x\in D,\ \neg P(x)}
\]

The symbol \(\equiv\) means **logical equivalence**: the two formulas have the same true/false value under every valid interpretation.

### 3.1. Why Does Negating "All" Yield "There Exists"?

Consider the sentence:

> Every file in the directory has read permission.

Let \(P(f)\) be "file \(f\) has read permission", with domain \(F\) being files in the directory:

\[
\forall f\in F,\ P(f).
\]

To prove that sentence **false**, it suffices to find **one file** lacking read permission. Therefore:

\[
\neg(\forall f\in F,\ P(f))
\equiv \exists f\in F,\ \neg P(f).
\]

The negation is "**There exists at least one file without read permission**", not "**No file has read permission**".

### 3.2. Why Does Negating "There Exists" Yield "For All"?

Consider the sentence:

> At least one server is currently failing.

Let \(E(s)\) be "server \(s\) is failing":

\[
\exists s\in S,\ E(s).
\]

To refute it, we must assert that **not a single server** is failing:

\[
\neg(\exists s\in S,\ E(s))
\equiv \forall s\in S,\ \neg E(s).
\]

This is "**Every server is not failing**", equivalent to "**No server is failing**".

### 3.3. Quick Translation Table

| Statement | Exact Negation |
|---|---|
| Every record is valid. | At least one record is invalid. |
| There is an account currently locked. | Every account is unlocked. |
| No query failed. | At least one query failed. |
| At least one test case passed. | No test case passed. |
| Every connection is encrypted. | There exists an unencrypted connection. |
| Someone achieved the maximum score. | Nobody achieved the maximum score. |

**Verification tip:** To refute "all", just find **one counterexample**. To refute "at least one", you must rule out **every possibility**.

## 4. Negating Multiple Quantifiers: Flip Type, Keep Order

For an expression with multiple quantifiers, negation proceeds **from outside in**, flipping \(\forall\leftrightarrow\exists\), and finally negating the innermost predicate. **Do not swap the positions of variables or the order of quantifiers.**

\[
\neg\Bigl(\forall x\in X\ \exists y\in Y,\ P(x,y)\Bigr)
\equiv
\exists x\in X\ \forall y\in Y,\ \neg P(x,y).
\]

And:

\[
\neg\Bigl(\exists x\in X\ \forall y\in Y,\ P(x,y)\Bigr)
\equiv
\forall x\in X\ \exists y\in Y,\ \neg P(x,y).
\]

Notice the right-hand side still lists **\(x\) before \(y\)**. Only the **quantifier types** changed.

### 4.1. Four Two-Quantifier Structures

| Original Statement | Equivalent Negation |
|---|---|
| \(\forall x\,\forall y\,P(x,y)\) | \(\exists x\,\exists y\,\neg P(x,y)\) |
| \(\forall x\,\exists y\,P(x,y)\) | \(\exists x\,\forall y\,\neg P(x,y)\) |
| \(\exists x\,\forall y\,P(x,y)\) | \(\forall x\,\exists y\,\neg P(x,y)\) |
| \(\exists x\,\exists y\,P(x,y)\) | \(\forall x\,\forall y\,\neg P(x,y)\) |

The table assumes domains stay unchanged upon negation. If the two variables belong to different domains, keep each variable's domain intact.

### 4.2. Classroom Example: "Every Student Takes a Course"

Let:

- \(S\): set of students.
- \(C\): set of courses.
- \(H(s,c)\): "student \(s\) takes course \(c\)".

Statement:

\[
A:\quad \forall s\in S\ \exists c\in C,\ H(s,c).
\]

This means **every student takes at least one course**, though not necessarily the same course.

Negation:

\[
\neg A:\quad \exists s\in S\ \forall c\in C,\ \neg H(s,c).
\]

This means **there is a student who does not take any course**.

A common mistake is writing:

\[
\forall s\in S\ \forall c\in C,\ \neg H(s,c).
\]

This wrong formula says "no student takes any course", which is far stronger than what is needed to negate \(A\).

### 4.3. System Example: "One Monitor Observes All Servers"

Let \(M\) be the set of monitors, \(S\) be the set of servers, and \(G(m,s)\) be "\(m\) monitors \(s\)".

\[
B:\quad \exists m\in M\ \forall s\in S,\ G(m,s).
\]

This means "there is a monitor that observes **all** servers".

Negation:

\[
\neg B:\quad \forall m\in M\ \exists s\in S,\ \neg G(m,s).
\]

This means "**for each** monitor, there is **at least one** server it fails to observe". The missed server **can differ** across monitors.

Do not replace this with "there is a server that no monitor observes", i.e. \(\exists s\forall m\,\neg G(m,s)\). That statement is stronger and can be false even when \(B\) is false.

### 4.4. Three Quantifiers and Dependency Order

Consider:

\[
A:\quad \forall x\in X\ \exists y\in Y\ \forall z\in Z,\ P(x,y,z).
\]

Step-by-step negation:

\[
\begin{aligned}
\neg A
&\equiv \exists x\in X\ \neg\bigl(\exists y\in Y\ \forall z\in Z,\ P(x,y,z)\bigr)\\
&\equiv \exists x\in X\ \forall y\in Y\ \neg\bigl(\forall z\in Z,\ P(x,y,z)\bigr)\\
&\equiv \exists x\in X\ \forall y\in Y\ \exists z\in Z,\ \neg P(x,y,z).
\end{aligned}
\]

Reading: "**There exists an \(x\)** such that **for every \(y\)** there is **a \(z\)** making \(P(x,y,z)\) false." Here \(z\) may be chosen depending on the \(x,y\) appearing before it.

Testing example: "For every configuration \(x\), there exists a patch \(y\) that works correctly on every dataset \(z\)". The negation is "There exists a configuration \(x\) for which, given any patch \(y\), one can find at least one dataset \(z\) where that patch fails."

## 5. Why Cannot Quantifier Order Be Swapped Arbitrarily?

Compare two statements:

\[
A:\quad \forall x\in X\ \exists y\in Y,\ P(x,y)
\]

\[
B:\quad \exists y\in Y\ \forall x\in X,\ P(x,y).
\]

- In \(A\), we may choose \(y\) **after knowing** \(x\): each \(x\) can have its own \(y\).
- In \(B\), we must choose **one fixed \(y\) upfront** to work for every \(x\).

### 5.1. Integer Counterexample

Choose \(X=Y=\mathbb{Z}\) and let \(P(x,y)\) be \(x+y=0\).

\[
\forall x\in\mathbb{Z}\ \exists y\in\mathbb{Z},\ x+y=0
\]

is **true** because for each \(x\), we choose \(y=-x\).

Yet:

\[
\exists y\in\mathbb{Z}\ \forall x\in\mathbb{Z},\ x+y=0
\]

is **false**: if \(x=0\) we must pick \(y=0\); if \(x=1\) we must pick \(y=-1\). No single value \(y\) satisfies both.

Therefore:

\[
\forall x\exists y\,P(x,y)
\quad\not\equiv\quad
\exists y\forall x\,P(x,y).
\]

### 5.2. Two Different Kinds of Commitments

| Form | Meaning | Example |
|---|---|---|
| \(\forall x\exists y\,P(x,y)\) | Each request can have its own handling | Every network error has at least one mitigation |
| \(\exists y\forall x\,P(x,y)\) | One common handling for all requests | There is one mitigation that fixes every network error |
| \(\forall s\exists c\,H(s,c)\) | Each student takes some course | Students can choose different courses |
| \(\exists c\forall s\,H(s,c)\) | There is one course every student takes | The same course for the whole class |

When the relevant domains are non-empty, a universal-shared solution of form \(\exists y\forall x\) implies an individual solution for each \(x\), yet the converse **does not hold in general**.

### 5.3. Visualizing as a Selection Game

With \(\forall x\exists y\,P(x,y)\), the opponent gives \(x\) first; then we get to choose \(y\) in response. With \(\exists y\forall x\,P(x,y)\), we must announce \(y\) before the opponent chooses \(x\).

~~~text
Each x has a y                  One y for all x
────────────────────           ─────────────────────
Opponent picks x               We pick y
        ↓                              ↓
We pick y given x              Opponent picks any x
        ↓                              ↓
Check P(x, y)                  Check P(x, y)
~~~

This order expresses **witness dependency**. When negating, we switch who must supply the counterexample, yet **do not change when variables are chosen** in the transformed formula.

### 5.4. Which Quantifiers Can Be Reordered Safely?

With the same domain scopes and no variable-scope conflicts:

\[
\forall x\,\forall y\,P(x,y)
\equiv \forall y\,\forall x\,P(x,y),
\]

\[
\exists x\,\exists y\,P(x,y)
\equiv \exists y\,\exists x\,P(x,y).
\]

Two quantifiers **of the same kind** commute under standard conditions. Two quantifiers **of different kinds** must not be swapped unless equivalence has been proven in the specific problem.

When renaming variables, avoid **variable capture**. For example, replacing \(x\) with \(y\) inside the scope of \(\exists y\) can alter meaning because a free variable accidentally becomes bound. Negating via the rules above does not require renaming variables and must not alter their scopes.

## 6. Negating the Inner Predicate: Pushing "Not" to the Right Place

Flipping \(\forall\) to \(\exists\) is only **half** the job. You must continue negating **the entire proposition in scope** until reaching atomic predicates.

### 6.1. De Morgan's Laws

\[
\neg(P\land Q)\equiv \neg P\lor\neg Q,
\]

\[
\neg(P\lor Q)\equiv \neg P\land\neg Q.
\]

Example:

> Every transaction has a code and a creation timestamp.

\[
\forall t\in T,\ \bigl(Code(t)\land Time(t)\bigr).
\]

Negation:

\[
\exists t\in T,\ \bigl(\neg Code(t)\lor\neg Time(t)\bigr).
\]

Read as "There is a transaction **missing a code or missing a creation timestamp, or missing both**". Negation does **not** require the transaction to lack both code **and** timestamp simultaneously.

### 6.2. Negating Implication

For "if \(P\) then \(Q\)":

\[
P\Rightarrow Q\equiv \neg P\lor Q.
\]

Hence:

\[
\boxed{\neg(P\Rightarrow Q)\equiv P\land\neg Q.}
\]

**An implication is refuted by a case where the antecedent is true yet the conclusion is false.**

Specification example:

> For every request, if input data is valid then the system returns a correct result.

Let \(V(r)\) be "request \(r\) is valid" and \(C(r)\) be "system returns a correct result for \(r\)":

\[
\forall r\in R,\ \bigl(V(r)\Rightarrow C(r)\bigr).
\]

Negation:

\[
\exists r\in R,\ \bigl(V(r)\land\neg C(r)\bigr).
\]

We must find **a valid request** that the system **fails to process correctly**. Finding an invalid request does not refute the commitment, because the "valid" premise is not satisfied in that case.

This is a key point when writing correctness test suites: **a counterexample must lie within the domain where the specification guarantees the result**.

### 6.3. Negating Comparison Conditions

For values in a standard totally ordered domain, such as mathematical integers or real numbers, we have:

| Condition | Negation |
|---|---|
| \(x<y\) | \(x\ge y\) |
| \(x\le y\) | \(x>y\) |
| \(x=y\) | \(x\ne y\) |
| \(x\ne y\) | \(x=y\) |
| \(a\le x\le b\) | \(x<a\lor x>b\) |
| \(x<a\lor x>b\) | \(a\le x\le b\) |

**Important caveat:** With floating-point numbers containing `NaN`, arithmetic comparisons do not form a total order like mathematical real numbers. For example, `not (nan < 2)` is `True` in Python while `nan >= 2` is `False`. Thus only replace `not(x<y)` with `x>=y` when guaranteed the domain contains no special values breaking comparison properties. In SQL, `NULL` produces three-valued logic, so negations under two-valued logic must be checked separately.

### 6.4. Restricting Domains with Conditions: \(\forall\) Pairs with Implication, \(\exists\) Pairs with Conjunction

If a quantifier ranges over a general domain \(U\), yet we only want to refer to elements satisfying condition \(D(x)\), we usually write:

\[
\forall x\in U,\quad D(x)\Rightarrow P(x).
\]

Meaning: "All **\(x\) satisfying \(D\)** have \(P\)."

Negation:

\[
\exists x\in U,\quad D(x)\land\neg P(x).
\]

Equivalently:

\[
\neg(\forall x\in D,\ P(x))
\equiv \exists x\in D,\ \neg P(x).
\]

Similarly:

\[
\exists x\in U,\quad D(x)\land P(x)
\]

means there exists an element **both belonging to group \(D\) and having \(P\)**. Negation:

\[
\forall x\in U,\quad D(x)\Rightarrow\neg P(x).
\]

**Very common mistake:** Expressing "Every student has an email" as \(\forall x,\ Student(x)\land Email(x)\). This formula demands that **every object in the universe** is both a student and has an email. The correct formula is typically:

\[
\forall x,\ Student(x)\Rightarrow Email(x).
\]

Its negation must be:

\[
\exists x,\ Student(x)\land\neg Email(x).
\]

## 7. Which Natural-Language Sentences Are Easily Misread?

Natural language is sometimes ambiguous about who chooses first, the domain of discourse, and the meaning of "a/one". Translate sentences into quantifiers **before negating**.

| Original Sentence | Formula | Verbal Negation |
|---|---|---|
| Everyone has at least one friend. | \(\forall x\exists y\,Friend(x,y)\) | Someone has no friends at all. |
| Someone is a friend of everyone. | \(\exists y\forall x\,Friend(x,y)\) | For each person \(y\), at least one person \(x\) is not \(y\)'s friend. |
| Every machine runs at least one service. | \(\forall m\exists d\,Run(m,d)\) | There is a machine running no service. |
| A service runs on every machine. | \(\exists d\forall m\,Run(m,d)\) | Every service has a machine not running it. |
| No one can access every document. | \(\neg\exists u\forall d\,Access(u,d)\) | Someone can access all documents. |
| Every valid request is accepted. | \(\forall r(V(r)\Rightarrow A(r))\) | Some valid request is rejected. |

When writing "Everyone has an authentication code", at least two meanings are possible:

- \(\forall u\exists k\,Code(u,k)\): each person has **some code**; codes may differ.
- \(\exists k\forall u\,Code(u,k)\): there exists **one shared code** for everyone.

In system specifications, explicitly ask whether it is an "individual code per user" or a "shared code" rather than guessing from an imprecise sentence.

### 7.1. "Not Everyone" Differs from "Everyone Not"

If a class has 10 students, 9 submitted and 1 did not:

- "**Not every student submitted**" is true: \(\neg\forall s\,Submitted(s)\).
- "**Every student did not submit**" is false: \(\forall s\,\neg Submitted(s)\).

These two sentences are often conflated when "not" is misplaced in phrasing. One can safely express the negation using **"There is at least one..."**.

### 7.2. "No One Is Good at Every Subject" Differs from "Someone Is Bad at Every Subject"

Let \(Good(s,c)\) be "student \(s\) is good at subject \(c\)":

\[
\neg\exists s\ \forall c,\ Good(s,c)
\equiv \forall s\ \exists c,\ \neg Good(s,c).
\]

This means: "**Every student has at least one subject they are not good at.**" We cannot conclude \(\exists s\forall c\,\neg Good(s,c)\), i.e., "there is a student good at no subject".

The condition requires only that each person has **their own weak spot**, not that one person is weak at every subject.

## 8. Empty Sets and the Meaning of "Vacuously True"

Over an empty domain \(D=\varnothing\):

\[
\forall x\in\varnothing,\ P(x)\quad\text{is true},
\]

\[
\exists x\in\varnothing,\ P(x)\quad\text{is false}.
\]

The universal statement is true because **there is no counterexample**. This is called *vacuous truth* (true in the sense of having no violating case). The existential statement is false because no witness can be chosen from an empty domain.

**Example:** The system currently has zero users. The sentence "Every user has two-factor authentication enabled" can be true under the logical interpretation even though nobody has logged in yet. The sentence "At least one user has two-factor authentication enabled" is false.

### 8.1. Multiple Quantifiers with Empty Domains

Suppose \(X=\varnothing\), while \(Y=\varnothing\) or \(Y\) is non-empty:

| Formula | When \(X=\varnothing\) | When \(X\ne\varnothing,\ Y=\varnothing\) |
|---|---|---|
| \(\forall x\in X\exists y\in Y\,P(x,y)\) | True | False |
| \(\exists x\in X\forall y\in Y\,P(x,y)\) | False | True |
| \(\exists y\in Y\forall x\in X\,P(x,y)\) | True **if \(Y\) is non-empty** | False |
| \(\forall y\in Y\exists x\in X\,P(x,y)\) | True **if \(Y\) is empty**, otherwise false | True |

The table shows that swapping \(\forall\) and \(\exists\) even affects cases with no elements. Requirements like "every student has a quiz" should clarify: if there are no students, is the condition accepted as true, or must we add a requirement that **at least one student exists**?

If you want to enforce both, explicitly add an existence condition, for example:

\[
(\exists s\in S,\ \top)\ \land\
\bigl(\forall s\in S\ \exists c\in C,\ H(s,c)\bigr).
\]

Here \(\top\) is an always-true proposition; the first part states that \(S\) is **non-empty**. This ensures a cardinality business requirement is not masked by vacuous truth over an empty set.

## 9. Step-by-Step Procedure for Accurate Negation

When facing a multi-layered statement, follow this procedure:

1. **Identify the domain** of every variable, including restrictive conditions in the sentence.
2. **Mark the scope** of each \(\forall\) and \(\exists\) using parentheses.
3. **Write the original formula first**: with parentheses, without guessing the negation intuitively.
4. **Place \(\neg\)** outside the entire formula to be negated.
5. **Move \(\neg\) inward**, flipping \(\forall\leftrightarrow\exists\) each time it crosses a quantifier while keeping variable order intact.
6. **Negate the innermost predicate/condition** using De Morgan's laws and \(\neg(P\Rightarrow Q)\equiv P\land\neg Q\).
7. **Read back into plain English**, placing "each", "at least one", and "not" in the right positions.
8. **Find concrete scenarios** making the original formula false and the negated formula true; use small domains to self-check.

Example:

\[
A=\forall u\in U\,\exists r\in R\,\bigl(Authorized(u,r)\land Active(r)\bigr).
\]

Execution:

\[
\begin{aligned}
\neg A
&=\neg\forall u\ \exists r\,\bigl(Authorized(u,r)\land Active(r)\bigr)\\
&\equiv\exists u\ \neg\exists r\,\bigl(Authorized(u,r)\land Active(r)\bigr)\\
&\equiv\exists u\ \forall r\,\neg\bigl(Authorized(u,r)\land Active(r)\bigr)\\
&\equiv\exists u\ \forall r\,\bigl(\neg Authorized(u,r)\lor\neg Active(r)\bigr).
\end{aligned}
\]

Read: "There is **a user** such that **for every role**, that role is **either not granted to that user or no longer active**." This accurately describes a user who has no role that is **both granted and active**.

One cannot replace `or` with `and` on the last line: a role is invalid as soon as **either** condition is missing.

## 10. Mapping Quantifiers to Code: `all` and `any` in Python

When domains are **finite** and iterable, we can check quantifiers using:

- `all(P(x) for x in X)` corresponds to \(\forall x\in X,\ P(x)\).
- `any(P(x) for x in X)` corresponds to \(\exists x\in X,\ P(x)\).

`all` returns `True` if no element fails the condition; `any` returns `True` if an element satisfies the condition.

### 10.1. Preserving Nested Loop Order

~~~python
students = ["An", "Binh"]
courses = ["CS", "Math"]
enrolled = {
    ("An", "CS"),
    ("Binh", "Math"),
}

def learns(student: str, course: str) -> bool:
    return (student, course) in enrolled

# A: Every student has at least one course.
A = all(
    any(learns(s, c) for c in courses)
    for s in students
)

# ¬A: There is a student taking no courses at all.
not_A = any(
    all(not learns(s, c) for c in courses)
    for s in students
)

# B: There is one course taken by every student.
B = any(
    all(learns(s, c) for s in students)
    for c in courses
)

# ¬B: For every course, there is a student not taking that course.
not_B = all(
    any(not learns(s, c) for s in students)
    for c in courses
)

print(A, not_A)  # True False
print(B, not_B)  # False True

assert (not A) == not_A
assert (not B) == not_B
~~~

To translate \(\forall s\exists c\), put the **students** iteration on the outside (`all`) and the **courses** iteration on the inside (`any`). To negate, swap `all` ↔ `any` at **the same positions** while negating the inner condition.

Do not put `courses` in the outer loop, as that changes the meaning from "every student has a course" to "every course has a student", which is a different requirement.

### 10.2. Generic Negation Form

~~~python
from collections.abc import Callable, Iterable
from typing import TypeVar

X = TypeVar("X")
Y = TypeVar("Y")


def every_x_has_y(xs: Iterable[X], ys: list[Y],
                  predicate: Callable[[X, Y], bool]) -> bool:
    return all(any(predicate(x, y) for y in ys) for x in xs)


def exists_x_without_any_y(xs: Iterable[X], ys: list[Y],
                           predicate: Callable[[X, Y], bool]) -> bool:
    return any(all(not predicate(x, y) for y in ys) for x in xs)


xs = [0, 1, 2]
ys = [0, 1, 2]
relation = lambda x, y: x == y

a = every_x_has_y(xs, ys, relation)
not_a = exists_x_without_any_y(xs, ys, relation)
print(a, not_a)     # True False
assert a == (not not_a)
~~~

The code proves the correspondence only when iterating over the exact domains; a finite sample list cannot establish a statement over **all integers** or **all real numbers**. Also, every predicate evaluation must be deterministic, avoid unexpected exceptions, and not mutate state in ways that make checks non-equivalent.

### 10.3. Why Is `all([])` True While `any([])` Is False?

~~~python
print(all([]))   # True
print(any([]))   # False
~~~

Just like the empty-domain case in logic: a universal statement has no counterexample; an existential statement has no witness. This is why a test suite can pass the check "all results passed" when **no test cases ran at all**. To ensure real tests ran, add the condition "number of test cases > 0" to the specification.

## 11. Connection to Testing and Program Verification

### 11.1. Correctness in Quantified Form

A basic specification for a function `solve` can be written:

\[
\forall x\in I,\quad Valid(x)\Rightarrow Correct(x,solve(x)).
\]

If domain \(I\) is already defined to contain only valid inputs, it shortens to:

\[
\forall x\in I,\quad Correct(x,solve(x)).
\]

Its negation is:

\[
\exists x\in I,\quad \neg Correct(x,solve(x)).
\]

That means there is **a valid input** on which the program fails. If correctness also requires **termination**, the predicate `Correct` must include termination; one cannot automatically assume `solve(x)` returns a result for every \(x\).

**Key connection:** a failing test case provides a **counterexample** sufficient to refute "correct on all valid inputs". Yet a million passing test cases still do not prove a universal statement over an infinite domain, unless backed by an argument covering the entire domain or a formal proof.

### 11.2. Distinguishing Existence of a Solution from a Single Shared Solution

An assignment problem might guarantee:

\[
\forall t\in Tasks\ \exists w\in Workers,\ CanDo(w,t).
\]

This means **every task has at least one worker who can do it**. It does **not** assert that one worker can do every task:

\[
\exists w\in Workers\ \forall t\in Tasks,\ CanDo(w,t).
\]

If you write an assignment algorithm assuming the second while the specification guarantees only the first, the algorithm may fail even when every task has a capable worker.

### 11.3. Proof Strategies by Quantifier Type

| Goal to Prove | Approach |
|---|---|
| \(\forall x\,P(x)\) | Pick arbitrary \(x\), then prove \(P(x)\) |
| \(\exists x\,P(x)\) | Provide one concrete \(x\) and verify \(P(x)\) |
| \(\forall x\exists y\,P(x,y)\) | For arbitrary \(x\), construct \(y\) possibly depending on \(x\) |
| \(\exists y\forall x\,P(x,y)\) | Provide **one fixed \(y\)**, then prove for all \(x\) |
| \(\neg\forall x\,P(x)\) | Find one counterexample \(x\) making \(P(x)\) false |
| \(\neg\exists x\,P(x)\) | Prove no \(x\) satisfies \(P(x)\) |

Example:

\[
\forall n\in\mathbb{Z}\ \exists m\in\mathbb{Z},\quad m>n.
\]

Proof: take arbitrary \(n\), choose \(m=n+1\). Negation is:

\[
\exists n\in\mathbb{Z}\ \forall m\in\mathbb{Z},\quad m\le n,
\]

meaning "there exists a greatest integer". It is false; for any \(n\), there is a larger integer \(n+1\).

**Caution:** Picking a few values \(n=1,2,3\) and finding \(m\) is not a proof for **all** integers. A general rule such as \(m=n+1\) must be given.

## 12. Quantifiers in SQL and Database Queries

SQL typically expresses existential conditions with `EXISTS` and non-existence with `NOT EXISTS`.

Suppose there are two tables:

- `students(student_id, name)`: set of students \(S\).
- `enrollments(student_id, course_id)`: course enrollment records.

Statement to check:

\[
\forall s\in S\ \exists c,\ Enrolled(s,c).
\]

Meaning "every student has at least one course enrollment record".

### 12.1. Finding Counterexamples Instead of Checking "All" Directly

The negation is:

\[
\exists s\in S\ \forall c,\ \neg Enrolled(s,c),
\]

meaning "there is a student not enrolled in any course". SQL finding **all** violating students:

~~~sql
SELECT s.student_id, s.name
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
);
~~~

If the query returns no rows, the statement "every student has at least one enrollment" is **true in the examined data**, assuming properly designed keys/relations. If it returns rows, each row is a **counterexample**.

This is precisely the transformation:

\[
\neg\forall s\exists c\,Enrolled(s,c)
\equiv \exists s\forall c\,\neg Enrolled(s,c).
\]

When `students` is empty, the query returns empty; the universal proposition is true in the empty-set sense. If business rules require at least one student, check separately.

### 12.2. Someone Enrolled in All Courses

Suppose we add a table `courses(course_id)`. To find students enrolled in **every course** in `courses`, we can use two nested `NOT EXISTS`:

~~~sql
SELECT s.student_id
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM courses AS c
    WHERE NOT EXISTS (
        SELECT 1
        FROM enrollments AS e
        WHERE e.student_id = s.student_id
          AND e.course_id = c.course_id
    )
);
~~~

Reading: "Select student \(s\) such that **there does not exist** a course \(c\) for which **there does not exist** an enrollment \(e\) showing \(s\) takes \(c\)." This expresses \(\exists s\forall c\,Enrolled(s,c)\) for each selected student.

If `courses` is empty, **every student** satisfies "enrolled in all courses in the table" under empty-set logic. Consider whether that aligns with business requirements.

### 12.3. Differences from Two-Valued Logic

SQL has `NULL` semantics and three truth values: `TRUE`, `FALSE`, `UNKNOWN`. Therefore, rewriting:

~~~sql
NOT (x < 5)
~~~

is not equivalent to "`x >= 5` or `x IS NULL`" in all expression contexts; when `x` is `NULL`, both `NOT (x < 5)` and `x >= 5` yield `UNKNOWN` rather than `TRUE`.

Also, `NOT IN (subquery)` can behave unexpectedly if the subset contains `NULL`. When expressing "no record satisfies the condition", `NOT EXISTS` usually communicates intent more clearly; join keys should have proper `NOT NULL`/primary key/foreign key constraints.

Similarly, across different database systems, distinguish **a query on current data** from a guarantee holding across all database states or while data changes concurrently. Transaction contracts and isolation levels determine the data snapshot used to evaluate statements.

## 13. Extension: Quantifiers in the Definition of a Limit

A famous example of quantifier order in mathematics is the definition of the limit of a function at \(a\):

\[
\forall\varepsilon>0\ \exists\delta>0\
\forall x\in D:\quad
\bigl(0<|x-a|<\delta\bigr)
\Rightarrow
\bigl(|f(x)-L|<\varepsilon\bigr).
\]

Read: "For **every** output tolerance \(\varepsilon>0\), we can pick **an** input proximity \(\delta>0\) such that **every** \(x\) sufficiently close to \(a\) (and distinct from \(a\)) produces \(f(x)\) within \(\varepsilon\) of \(L\)."

Here \(\delta\) can depend on \(\varepsilon\), and that choice must work for **all suitable \(x\)**.

The exact negation is:

\[
\boxed{
\exists\varepsilon>0\ \forall\delta>0\
\exists x\in D:\quad
\bigl(0<|x-a|<\delta\bigr)
\land
\bigl(|f(x)-L|\ge\varepsilon\bigr).
}
\]

Expressed: "There is a fixed output error \(\varepsilon\) such that for **every** input neighborhood \(\delta\), we can still find **a** point \(x\) close enough to \(a\) whose output remains at least \(\varepsilon\) away from \(L\)."

The derivation uses all three operations: flip \(\forall\varepsilon\) to \(\exists\varepsilon\); flip \(\exists\delta\) to \(\forall\delta\); flip \(\forall x\) to \(\exists x\); then change \(\neg(A\Rightarrow B)\) to \(A\land\neg B\).

If we mistakenly swap \(\forall\delta\exists x\) into \(\exists x\forall\delta\), we would demand **one fixed point \(x\)** lying in every interval \(0<|x-a|<\delta\), which is impossible for any \(x\ne a\). This illustrates how **quantifier order determines what can depend on what**.

## 14. Common Mistakes and How to Fix Them

| Mistake | Wrong Example | How to Fix |
|---|---|---|
| Negating "all" as "all not" | \(\neg\forall xP(x)\) written as \(\forall x\neg P(x)\) | Use \(\exists x\neg P(x)\) |
| Negating "exists" as "exists not" | \(\neg\exists xP(x)\) written as \(\exists x\neg P(x)\) | Use \(\forall x\neg P(x)\) |
| Reordering when flipping quantifiers | \(\neg\forall x\exists yP\) written as \(\forall y\exists x\neg P\) | Keep \(x,y\) order: \(\exists x\forall y\neg P\) |
| Ignoring connectives inside scope | \(\neg(P\land Q)\) written as \(\neg P\land\neg Q\) | Use \(\neg P\lor\neg Q\) |
| Negating implication wrongly | \(\neg(P\Rightarrow Q)\) written as \(P\Rightarrow\neg Q\) | Use \(P\land\neg Q\) |
| Misexpressing a subdomain | "Every student..." written \(\forall x(S(x)\land P(x))\) | Write \(\forall x(S(x)\Rightarrow P(x))\) |
| Ignoring empty sets | "All tests passed" treated as proof tests ran | Confirm the test set is non-empty if needed |
| Equating testing with proof | Running many passing cases then concluding \(\forall x\) | Use proof or exhaustive check on a finite domain |
| Assuming comparisons are two-valued everywhere | Negating inequalities with `NaN`/`NULL` like standard reals | Define finite domain, null, and data types clearly |

## 15. Self-Check Practice Exercises

**Write the negated formula yourself before reading the solution**, specifying the domain and plain-English phrasing.

### Exercise 1 — Basic Negation

With \(n,m\in\mathbb{Z}\), given:

\[
A:\quad \forall n\in\mathbb{Z}\ \exists m\in\mathbb{Z},\ m>n.
\]

**Task:** Write \(\neg A\), state whether \(A\) is true or false, and explain why.

**Guided solution:**

\[
\neg A:\quad \exists n\in\mathbb{Z}\ \forall m\in\mathbb{Z},\ m\le n.
\]

The negation says "there exists **a greatest integer**". This is false. The original statement \(A\) is true because for arbitrary \(n\) one can always choose \(m=n+1\). A proof needs the rule \(m=n+1\), not just testing a few numbers.

### Exercise 2 — Distinguishing Two Orders

Consider two formulas over the integers:

\[
A:\quad \forall x\exists y,\ x+y=0;
\qquad
B:\quad \exists y\forall x,\ x+y=0.
\]

**Task:** Evaluate \(A,B\) and write the negation of \(B\).

**Guided solution:** \(A\) is true because for each \(x\), choose \(y=-x\). \(B\) is false because the same \(y\) cannot work for both \(x=0\) and \(x=1\).

\[
\neg B:\quad \forall y\in\mathbb{Z}\ \exists x\in\mathbb{Z},\ x+y\ne0.
\]

For any \(y\), choose \(x=1-y\); then \(x+y=1\ne0\). Note that this negation **keeps \(y\) before \(x\)**, matching the order in \(B\).

### Exercise 3 — Negating a Conjunction Inside Multiple Quantifiers

Let \(E(s,c)\) be "student \(s\) enrolls in course \(c\)" and \(P(s,c)\) be "student \(s\) passes course \(c\)". Consider:

\[
A:\quad \forall s\in S\ \exists c\in C,\
\bigl(E(s,c)\land P(s,c)\bigr).
\]

**Task:** Write the negation in symbols and plain English.

**Guided solution:**

\[
\neg A:\quad \exists s\in S\ \forall c\in C,\
\bigl(\neg E(s,c)\lor\neg P(s,c)\bigr).
\]

This means "there is a student who **has no course that they both enrolled in and passed**". For each course, that student either did not enroll, or enrolled and did not pass. Do not write \(\neg E\land\neg P\).

### Exercise 4 — An API Commitment

Statement:

> For every request \(r\), if \(r\) is valid then there exists a response \(o\) satisfying the specification.

Let \(V(r)\) be valid, and \(C(r,o)\) be response \(o\) satisfies request \(r\). The domains of requests and responses are \(R,O\), respectively.

**Task:** Write the original formula and its negation, avoiding misplacing the existential quantifier.

**Guided solution:**

\[
A:\quad
\forall r\in R,\
\bigl(V(r)\Rightarrow\exists o\in O,\ C(r,o)\bigr).
\]

\[
\neg A:\quad
\exists r\in R,\
\bigl(V(r)\land\forall o\in O,\neg C(r,o)\bigr).
\]

We need to find **a valid request** for which **no response** can satisfy the specification. Finding only an invalid request does not refute the commitment.

### Exercise 5 — Every Machine Has a Monitor

There are two servers \(s_1,s_2\) and two monitors \(m_1,m_2\). \(m_1\) monitors only \(s_1\); \(m_2\) monitors only \(s_2\).

**Task:** State which sentence is true:

1. For every server, there exists a monitor observing it.
2. There is one monitor observing every server.

Then negate the second sentence.

**Guided solution:** Sentence 1 is \(\forall s\exists m\,G(m,s)\), true: every server has at least one monitor. Sentence 2 is \(\exists m\forall s\,G(m,s)\), false: neither monitor observes both servers. Negation of sentence 2:

\[
\forall m\in M\ \exists s\in S,\ \neg G(m,s).
\]

Each monitor misses a server, though **it does not have to be the same missed server**.

### Exercise 6 — Empty Set and Testing

Given `tests=[]` and the snippet:

~~~python
tests = []
all_passed = all(test.passed for test in tests)
some_passed = any(test.passed for test in tests)

print(all_passed, some_passed)  # True False
~~~

**Task:** Explain why we cannot conclude "the test suite was executed successfully".

**Guided solution:** `all_passed=True` says only that no element in `tests` violated the condition, yet `tests` is empty. If the business requirement is "at least one case ran and all passed", write explicitly:

~~~python
has_tests_and_all_pass = bool(tests) and all(
    test.passed for test in tests
)
~~~

A universal quantifier by itself carries no commitment that the domain contains elements.

### Exercise 7 — Trying Three Quantifiers

Negate:

\[
\forall x\in X\ \exists y\in Y\ \forall z\in Z,\
\bigl(P(x,y,z)\Rightarrow Q(x,y,z)\bigr).
\]

**Guided solution:**

\[
\exists x\in X\ \forall y\in Y\ \exists z\in Z,\
\bigl(P(x,y,z)\land\neg Q(x,y,z)\bigr).
\]

We must preserve **the order \(x,y,z\)**, flip the quantifiers in corresponding order, and then negate the implication. The new statement says there is an \(x\) for which every choice of \(y\) is refuted by some case \(z\).

### Exercise 8 — Limit Definition

Suppose:

\[
A:\quad
\forall\varepsilon>0\ \exists\delta>0\
\forall x\in D,\ 
(0<|x-a|<\delta)\Rightarrow(|f(x)-L|<\varepsilon).
\]

**Task:** Negate \(A\) and explain why \(\forall\delta\,\exists x\) cannot be swapped to \(\exists x\,\forall\delta\).

**Guided solution:**

\[
\neg A:\quad
\exists\varepsilon>0\ \forall\delta>0\ \exists x\in D,\
(0<|x-a|<\delta)\land(|f(x)-L|\ge\varepsilon).
\]

The point \(x\) is allowed to vary with \(\delta\). Demanding one fixed point \(x\ne a\) lying inside every interval around \(a\) is a different requirement and does not reflect the exact negation.

### Exercise 9 — What Does "Unique One" Mean?

"**There exists a unique** element \(x\) satisfying \(P\)" is often written \(\exists!x\,P(x)\). It can be expanded as:

\[
\exists x\,\Bigl(P(x)\land
\forall y\,\bigl(P(y)\Rightarrow y=x\bigr)\Bigr).
\]

**Task:** Express the negation in words without necessarily expanding every quantifier.

**Guided solution:** The negation of "there is exactly one" is "**there is no element, or there are at least two distinct elements** satisfying \(P\)". One way to write it:

\[
\neg\exists x\,P(x)\
\lor\
\exists x\exists y\,
\bigl(x\ne y\land P(x)\land P(y)\bigr).
\]

Do not confuse "not exactly one" with "none". The negation must include the case of **two or more solutions**.

## 16. Summary and Checklist

The three most important principles:

1. **Negating \(\forall\) gives \(\exists\), negating \(\exists\) gives \(\forall\)**; continue pushing the negation all the way down to atomic predicates.
2. **Never swap the order of quantifiers of different kinds.** Choosing a witness before versus after knowing another variable changes what must be proven.
3. **State counterexamples accurately:** to refute \(\forall x\), find one \(x\) that fails; to refute \(\exists x\), prove no \(x\) succeeds.

When facing a complex formula, use this checklist:

- [ ] Have I specified the domains of all variables, including the empty-domain case?
- [ ] Have I marked the scope and order of quantifiers in the original statement?
- [ ] Did I flip \(\forall\leftrightarrow\exists\) accurately when pushing negation inward?
- [ ] Did I preserve the order and dependencies of variables?
- [ ] Did I handle De Morgan's laws, implications, and inequalities correctly?
- [ ] Did I translate the negated sentence back into plain language to avoid confusing "not all" with "all not"?
- [ ] Did I test with a small finite example or a witness/counterexample?
- [ ] If used in Python, SQL, or real data, did I account for `NULL`, `NaN`, and execution conditions?

Mastering quantifier negation helps write tight program requirements, reason accurately about generality, design test suites that find counterexamples, and translate business commitments into verifiable algorithms or queries. When modeling real systems, understanding **who gets chosen first** is often just as important as understanding **what value gets chosen**.
