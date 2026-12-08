# Predicates, Domains of Discourse, and Universal/Existential Quantifiers

## 1. From Concrete Propositions to Statements About a Whole Set of Objects

Consider two sentences in a learning platform:

- "Student An has completed lesson 5."
- "Every student has completed at least one lesson."

The first sentence talks about **one specific student and one specific lesson**. The second sentence talks about **all students** and requires finding **at least one lesson** for each person. Using only propositional logic with independent true/false symbols makes it difficult to express this relationship concisely, especially when the number of students changes.

**Predicate logic** extends propositional logic by describing properties, relations, variables, and the range of objects variables can take. The two fundamental quantifiers are:

- **For all** (universal quantifier): symbol \(\forall\).
- **There exists** (existential quantifier): symbol \(\exists\).

Together with the **domain of discourse**, they help write unambiguous statements, check truth/falsity, and reason about programs, data structures, databases, and algorithms.

Lesson objectives:

1. Understand how predicates differ from propositions and why the domain of discourse must be specified.
2. Translate sentences containing "every", "at least one", "no one", and "exactly one" accurately into formulas.
3. Determine the scope of quantifiers and distinguish free variables from bound variables.
4. Understand why quantifier order can completely change meaning.
5. Negate, prove, and refute quantified statements.
6. Apply them to algorithm specifications, data validation, and SQL queries.

## 2. Predicates: Statements with Variables and Conditions

A **proposition** is a statement that can be evaluated as true or false under a specified interpretation. For example, "2 is even" is true; "7 is divisible by 4" is false.

A **predicate** is an expression containing variables that describes a property or relationship. When appropriate values are assigned to the variables or the variables are placed inside the scope of a quantifier, the new expression becomes a statement that can be evaluated as true or false.

Let:

\[
P(x):\quad x\text{ is an even number}.
\]

- `P(4)` is true.
- `P(7)` is false.
- `P(x)` when `x` is unknown remains an **open formula**; a single truth value cannot yet be assigned.

Predicates can take multiple arguments:

\[
Completed(s,l):\quad \text{student }s\text{ has completed lesson }l.
\]

\[
Greater(a,b):\quad a>b.
\]

These examples have **two arguments**; the predicate `P(x)` has one argument. The number of arguments is called the **arity** of the predicate.

| Expression | Meaning | True/false determined yet? |
| --- | --- | --- |
| `Even(x)` | x is even | Not yet, if x is still free |
| `Even(12)` | 12 is even | Yes: true |
| `Completed(An, Lesson5)` | An completed lesson 5 | Yes, once data and interpretation are specified |
| `Completed(s,l)` | s completed l | Not yet, if s and l are still free |
| `2 + 3 = 5` | Concrete equality | Yes: true |

**Distinguishing assignment from relation:** in program code, `x = 5` can be an assignment operation; in mathematical formulas, \(x=5\) is a **proposition about equality**. Never reason about the correctness of a logical formula merely by reading it according to the syntax of some programming language.

### 2.1. Not Every Expression with Variables Is a Predicate

The expression \(x+1\) returns **a value**; it does not assert anything true or false by itself. In contrast, \(x+1>5\) is a **predicate**, because for any valid value of `x` we can check whether it is true or false.

A function and a predicate are sometimes linked via Boolean return values in programming:

~~~python
def la_so_chan(x: int) -> bool:
    return x % 2 == 0

print(la_so_chan(4))  # True
print(la_so_chan(7))  # False
~~~

This is an **implementation** of a predicate; a mathematical predicate is not automatically synonymous with a Python function. A function can raise exceptions, fail to terminate, or have side effects, whereas mathematical notation is typically examined within a well-defined model.

## 3. The Domain of Discourse Determines Who or What the Statement Is About

The **domain of discourse** is the set of objects a variable is permitted to take. Common notations:

- \(\mathbb N\): natural numbers (clarify whether 0 is included when it matters).
- \(\mathbb Z\): integers.
- \(\mathbb R\): real numbers.
- `Students`: the set of students in a course or across the entire system.
- `Lessons(c)`: the set of lessons belonging to course `c`.

Consider the statement:

\[
\exists x,\quad x^2=4.
\]

If `x` belongs to the integers, the statement is true: `x = 2` or `x = −2`. If the domain is natural numbers, it is still true because `x = 2`. Yet if the domain is positive integers greater than 5, the statement is false. **The same formula can change truth value across different domains.**

Another example:

\[
\forall x,\quad x^2\ge 0.
\]

The statement holds when `x` is a real number; however, if the domain is changed to complex numbers, the symbol \(\ge\) has no standard order interpretation as on real numbers. In such cases, do not simply say the formula is "false"; first **clarify or adjust the interpretation**.

### 3.1. Restricting the Domain Using Notation

We often write:

\[
\forall x\in D:\ P(x)
\]

meaning "for every element `x` of set `D`, property `P(x)` holds".

Similarly:

\[
\exists x\in D:\ P(x)
\]

meaning "there exists at least one element `x` of `D` making `P(x)` true".

In standard first-order logic, quantifiers may range over a non-empty background domain and `x ∈ D` is written as a set-membership relation. Then the bounded notations are shorthand for:

\[
\forall x\in D:\ P(x)
\quad\equiv\quad
\forall x\,(x\in D\Rightarrow P(x)).
\]

\[
\exists x\in D:\ P(x)
\quad\equiv\quad
\exists x\,(x\in D\land P(x)).
\]

The difference between **implication** \(\Rightarrow\) and **conjunction** \(\land\) is essential. For "every element in D", elements outside `D` must not falsify the statement; for "there exists an element in D", the witness must actually belong to `D`.

### 3.2. Domains in Software Are Often Filtered Sets

"**Every student enrolled in course C** scored 5 or higher" differs from "every account in the system scored 5 or higher".

If `Enrolled(C)` is the set of students enrolled in course `C`, we write:

\[
\forall s\in Enrolled(C):\ Score(s,C)\ge 5.
\]

This notation prevents confusing **system-wide**, **course-level**, and **status-specific** scopes. In data queries or API specifications, identifying the exact set is often just as important as the inner comparison.

## 4. Universal Quantifier "For All": \(\forall\)

A universal statement has the form:

\[
\forall x\in D:\ P(x).
\]

It is true if **every** object in `D` satisfies `P`. Even **a single counterexample** in `D` that fails `P` makes the entire statement false.

Example over the integers:

\[
\forall x\in\mathbb Z:\ x^2\ge0.
\]

This statement is true. In contrast:

\[
\forall x\in\mathbb Z:\ x>0
\]

is false because `x = 0` (or `x = −1`) is a counterexample.

### 4.1. Reading "Every A Is B" Correctly

The sentence "Every registered student has a student ID" corresponds to:

\[
\forall x:\ Registered(x)\Rightarrow HasStudentId(x).
\]

Do not write:

\[
\forall x:\ Registered(x)\land HasStudentId(x),
\]

because this formula demands that **every object in the entire universe is both registered and has an ID**, which is much stronger than the original statement.

If the domain is already restricted precisely to `RegisteredStudents`, we can write compactly:

\[
\forall s\in RegisteredStudents:\ HasStudentId(s).
\]

**Translation tip:** "Every A is B" usually uses the conditional "**if it is A, then it is B**" when the quantifier ranges over a domain broader than group A.

### 4.2. On Finite Sets: A Large Conjunction

For `D = {a, b, c}`:

\[
\forall x\in D:\ P(x)
\quad\equiv\quad
P(a)\land P(b)\land P(c).
\]

The statement is true only when all three components are true. This expansion helps understand the `all` operator in programming.

### 4.3. Empty Set and Vacuous Truth

If `D = ∅`, then:

\[
\forall x\in\varnothing:\ P(x)
\quad\text{is true}.
\]

This is called **vacuous truth** (true because there is no counterexample). For instance, "every student in an empty class completed the assignment" is true by logical definition, even though no student actually completed anything.

This does **not** assert that any student exists; it says only "no element in the considered set violates the condition". In applications, if business logic demands "there is at least one student and all pass", we must add:

\[
\bigl(\exists s\in Students:\ \mathrm{True}\bigr)
\land
\bigl(\forall s\in Students:\ Passed(s)\bigr).
\]

Here \(\mathrm{True}\) is an always-true predicate, so the first clause simply checks that `Students` is non-empty. Do not use \(\forall\) alone to express an existence requirement.

## 5. Existential Quantifier "There Exists": \(\exists\)

An existential statement has the form:

\[
\exists x\in D:\ P(x).
\]

It is true when we find **at least one witness** in `D` that makes `P(x)` true.

Example:

\[
\exists x\in\mathbb Z:\ x^2=25.
\]

True because `x = 5` is a witness; `x = −5` is also a witness.

The statement:

\[
\exists x\in\mathbb N:\ x<0
\]

is false in the natural numbers because no valid witness exists.

### 5.1. "There Is One" Usually Means "At Least One"

In natural language, "There is a student with a perfect score" is normally understood as **at least one**. It does not exclude multiple students achieving it:

\[
\exists s\in Students:\ Score(s)=10.
\]

If you want to say **exact uniqueness (one person)**, you must add a uniqueness condition (see Section 6).

### 5.2. On Finite Sets: A Large Disjunction

For `D = {a, b, c}`:

\[
\exists x\in D:\ P(x)
\quad\equiv\quad
P(a)\lor P(b)\lor P(c).
\]

Only at least one component needs to be true. For the empty set, there is no component to serve as a witness, so:

\[
\exists x\in\varnothing:\ P(x)
\quad\text{is false}.
\]

### 5.3. Using "And" to Ensure the Witness Belongs to the Desired Set

The sentence "There is a student who is registered and scored 10" can be written:

\[
\exists s:\ Registered(s)\land Score(s)=10.
\]

If \(\land\) is replaced by \(\Rightarrow\):

\[
\exists s:\ Registered(s)\Rightarrow Score(s)=10,
\]

then an **unregistered** object would make the implication true. Thus this formula fails to express the requirement. This is a very common translation mistake.

## 6. "Exactly One", "At Least k", and "At Most k"

The two quantifiers \(\forall\) and \(\exists\) suffice to build more complex cardinality requirements when equality is available.

### 6.1. Unique Existence: \(\exists!\)

\[
\exists!x\in D:\ P(x)
\]

is read "there exists **exactly one** `x` in `D` satisfying `P(x)`".

It simultaneously requires:

1. **Existence** of at least one `x` satisfying `P`.
2. **No two** distinct objects both satisfy `P`.

Written explicitly:

\[
\exists x\in D:\left(
P(x)\land
\forall y\in D:\bigl(P(y)\Rightarrow y=x\bigr)
\right).
\]

Example: in a data model with a unique identifier key, the requirement "exactly one record has `id = 42`" is an \(\exists!\) proposition **provided we also know id 42 exists**. A unique-key constraint normally guarantees only **at most one** row with that id, not **at least one** row.

### 6.2. "At Least Two"

\[
\exists x,y\in D:\ x\ne y\land P(x)\land P(y).
\]

The condition \(x\ne y\) cannot be omitted if **two distinct objects** are required; without it, the same object could witness both variables.

### 6.3. "At Most One"

\[
\forall x,y\in D:
\bigl(P(x)\land P(y)\bigr)\Rightarrow x=y.
\]

If no element satisfies `P`, the "at most one" statement is still true. This distinguishes it from "exactly one".

### 6.4. "Exactly Two"

Combine the existence of at least two distinct witnesses with the condition that any object satisfying `P` must be one of those two:

\[
\exists x,y\in D:\ 
x\ne y\land P(x)\land P(y)
\land\forall z\in D:\bigl(P(z)\Rightarrow(z=x\lor z=y)\bigr).
\]

The same construction can express "at least k", "at most k", and "exactly k", although formulas grow long when `k` is large.

## 7. Quantifier Scope, Free Variables, and Bound Variables

A quantifier **binds** a variable in the portion of the formula within its scope.

Consider:

\[
\forall x\in\mathbb Z:\ \exists y\in\mathbb Z:\ y>x.
\]

Both `x` and `y` are bound; the formula has no free variables and can be evaluated as true/false in the stated model.

In the formula:

\[
P(x)\land \exists y:\ R(x,y),
\]

`y` is bound in `R(x,y)`, whereas `x` remains **free** if no outer quantifier binds it. The formula depends on the value of `x`.

### 7.1. Parentheses Determine Scope

Compare:

\[
(\forall x\in D:\ P(x))\land Q(y)
\]

and

\[
\forall x\in D:\ \bigl(P(x)\land Q(x)\bigr).
\]

In the first formula, `Q(y)` lies outside the quantifier's scope and `y` remains free. The second requires every element `x` to satisfy both `P` and `Q`.

When translating requirements, use parentheses to avoid letting a quantifier accidentally apply to too many or too few components.

### 7.2. Renaming Bound Variables

Without affecting other free variables, the following formulas are equivalent:

\[
\forall x\in D:\ P(x)
\quad\equiv\quad
\forall t\in D:\ P(t).
\]

This is **renaming a bound variable** (alpha-renaming). The name `x` carries no special meaning; the structural relationship between variables is what matters.

Avoid **variable capture** when renaming. For example, do not arbitrarily rename a bound variable to a name already appearing as a free variable inside the formula, which would alter scope and meaning.

## 8. Multiple Quantifiers: Order Can Completely Change Meaning

This is the most critical aspect when translating natural-language requirements into logic.

### 8.1. "Everyone Has Someone Helping Them" vs. "Someone Helps Everyone"

Let `Helps(y,x)` mean "person `y` helps person `x`". Compare:

\[
\forall x\in People:\ \exists y\in People:\ Helps(y,x).
\]

> For **each person x**, there is **at least one person y** who helps x. The helper **may differ** depending on x.

With:

\[
\exists y\in People:\ \forall x\in People:\ Helps(y,x).
\]

> There is **one fixed person y** who helps **every person x**.

The second statement is usually stronger: if one person helps everyone, then each person certainly has someone helping them, assuming the domain of people is non-empty. However, the converse does not hold: each person may be helped by a different person.

Example with three people An, Binh, Chi:

| Person needing help | Helper |
| --- | --- |
| An | Binh |
| Binh | Chi |
| Chi | An |

Everyone has someone helping them, so \(\forall x\exists y\,Helps(y,x)\) is true. No single person helps all three in the table, so \(\exists y\forall x\,Helps(y,x)\) is false.

### 8.2. Easy-to-Verify Mathematical Example

Over the integers:

\[
\forall x\in\mathbb Z:\ \exists y\in\mathbb Z:\ y>x
\]

is true. For each `x`, we can choose `y = x + 1`.

However:

\[
\exists y\in\mathbb Z:\ \forall x\in\mathbb Z:\ y>x
\]

is false: there is no fixed integer greater than every integer. Whenever someone proposes `y`, simply take `x = y + 1` to refute it.

### 8.3. Illustration Using a Student–Lesson Relation Table

Let `Completed(s,l)` mean student `s` completed lesson `l`.

\[
\forall s\in Students:\ \exists l\in Lessons:\ Completed(s,l)
\]

means **every student has completed at least one lesson**, though different students may complete different lessons.

\[
\exists l\in Lessons:\ \forall s\in Students:\ Completed(s,l)
\]

means **there is at least one lesson that all students have completed**.

These two statements are not equivalent. They also differ from:

\[
\forall s\in Students:\ \forall l\in Lessons:\ Completed(s,l),
\]

which means **every student has completed every lesson**.

### 8.4. Two Quantifiers of the Same Kind

With fixed domains and a consistent interpretation:

\[
\forall x\in D:\ \forall y\in E:\ R(x,y)
\quad\equiv\quad
\forall y\in E:\ \forall x\in D:\ R(x,y).
\]

Similarly:

\[
\exists x\in D:\ \exists y\in E:\ R(x,y)
\quad\equiv\quad
\exists y\in E:\ \exists x\in D:\ R(x,y).
\]

However, **do not swap** \(\forall\) and \(\exists\) arbitrarily. If an inner domain depends on an outer variable, such as `y ∈ Lessons(x)`, that dependency must also be accounted for before transforming.

### 8.5. Tip: Read from Left to Right

For \(\forall x\exists y\,R(x,y)\):

1. Pick **any** valid `x`.
2. After knowing `x`, you are allowed to find a suitable `y`.
3. Check `R(x,y)`.

For \(\exists y\forall x\,R(x,y)\):

1. Must pick **one `y` first**, before knowing which `x` will be examined.
2. Keep **that same `y`** for every `x`.
3. Check `R(x,y)` in all cases.

Thinking in terms of "who is chosen first, and who can depend on whom" is a very effective way to avoid mistranslating quantifier order.

## 9. Negating Quantifiers: "Not All" and "No One"

In classical two-valued logic, the foundational rules are:

\[
\neg(\forall x\in D:\ P(x))
\quad\equiv\quad
\exists x\in D:\ \neg P(x).
\]

\[
\neg(\exists x\in D:\ P(x))
\quad\equiv\quad
\forall x\in D:\ \neg P(x).
\]

Expressed in words:

- **Not every element passes** \(\Leftrightarrow\) **there exists at least one element that does not pass**.
- **No element passes** \(\Leftrightarrow\) **every element does not pass**.

These are De Morgan's laws for quantifiers.

### 9.1. Example with Scores

Original statement:

\[
\forall s\in Students:\ Score(s)\ge5.
\]

Negation:

\[
\exists s\in Students:\ Score(s)<5.
\]

It is **not equivalent** to "every student scored below 5":

\[
\forall s\in Students:\ Score(s)<5.
\]

One failing student suffices to refute "all pass"; the entire class does not have to fail.

Another example:

\[
\neg\bigl(\exists s\in Students:\ Score(s)=10\bigr)
\]

is equivalent to:

\[
\forall s\in Students:\ Score(s)\ne10.
\]

### 9.2. Negating Formulas with Multiple Quantifiers

Negate:

\[
\forall s\in Students:\ \exists l\in Lessons:\ Completed(s,l).
\]

Apply the rules sequentially from outside in:

\[
\neg\forall s\exists l\,Completed(s,l)
\equiv
\exists s\neg\exists l\,Completed(s,l)
\equiv
\exists s\forall l\,\neg Completed(s,l).
\]

The result reads:

> There is at least one student **who has not completed any lesson**.

This is the negation of "each student has completed at least one lesson". It does not mean "no student has completed any lesson".

With three quantifiers:

\[
\neg\left(\forall x\ \exists y\ \forall z:\ R(x,y,z)\right)
\equiv
\exists x\ \forall y\ \exists z:\ \neg R(x,y,z).
\]

**Every time negation passes a quantifier, flip \(\forall\leftrightarrow\exists\)** and push negation into the inner proposition.

### 9.3. Negating Combined Conditions

De Morgan's rules for logical connectives:

\[
\neg(P\land Q)\equiv\neg P\lor\neg Q
\]

\[
\neg(P\lor Q)\equiv\neg P\land\neg Q.
\]

For implication:

\[
\neg(P\Rightarrow Q)\equiv P\land\neg Q.
\]

For example, negating "every registered account has an email":

\[
\neg\forall u:\ Registered(u)\Rightarrow HasEmail(u)
\]

is:

\[
\exists u:\ Registered(u)\land\neg HasEmail(u).
\]

A counterexample must be **both registered and lacking an email**. An unregistered person without an email is **not** a counterexample to the original requirement.

## 10. From Logical Formulas to Proofs and Counterexamples

Writing the right formula is just the first step. To establish whether a statement holds, we need reasoning or evidence matching its quantifiers.

| Statement to Prove | Primary Approach |
| --- | --- |
| \(\forall x\in D:\ P(x)\) | Pick an **arbitrary** `x` in `D`; prove `P(x)` from assumptions |
| \(\exists x\in D:\ P(x)\) | Provide a **concrete witness** and verify it belongs to `D` and satisfies `P` |
| \(\neg\forall x\in D:\ P(x)\) | Find **one counterexample** `x ∈ D` making `P(x)` false |
| \(\neg\exists x\in D:\ P(x)\) | Prove **every** `x ∈ D` fails `P` |
| \(\forall x\exists y\,R(x,y)\) | Pick arbitrary `x`, **construct `y` depending on x** |
| \(\exists y\forall x\,R(x,y)\) | Provide **one fixed `y`**, prove it holds for all `x` |

### 10.1. Proving Existence with a Witness

Statement:

\[
\exists n\in\mathbb Z:\ n^2=49.
\]

Choose `n = 7`. We have \(7^2=49\) and `7 ∈ ℤ`, so the statement is true. It is not necessary to list every witness.

### 10.2. Proving Universality with an Arbitrary Element

Statement:

\[
\forall n\in\mathbb Z:\ n(n+1)\text{ is even}.
\]

Take an arbitrary integer `n`. Two consecutive integers `n` and `n+1` always include one even integer; their product is therefore even. Because the argument uses no special value of `n`, the conclusion holds for all integers.

Checking 5 or 5,000 values with a program is only **testing**, not a universal proof over an infinite set.

### 10.3. Refuting a Universal Statement with a Counterexample

Statement:

\[
\forall n\in\mathbb N:\ n\text{ is prime}.
\]

False. `n = 4` belongs to `ℕ` yet is not prime. One valid counterexample suffices to refute the statement.

### 10.4. Refuting Existence by Impossibility Proof

Statement:

\[
\exists n\in\mathbb Z:\ 2n=1.
\]

False. For every integer `n`, `2n` is even and cannot equal the odd number 1. Here one cannot merely test a few integers and conclude "none exists".

### 10.5. Caution When Generalizing from an Arbitrary Object

From "having proven `P(a)` for an arbitrary element `a`, with no special assumptions about it", we may generalize to \(\forall x\,P(x)\). However, one must not use **a specific witness** and conclude every object satisfies it.

For instance, "`P(2)` is true" does not imply "\(\forall n\in\mathbb Z:\ P(n)\) is true". Similarly, when proving \(\exists y\), choosing a witness must satisfy the specified scope and assumptions; a witness provided by an existential quantifier cannot be treated as arbitrary to derive a universal conclusion.

## 11. Three Common Logic Patterns in Program Specifications

When translating requirements into data checks, the following three structures appear continually.

### 11.1. All Elements Satisfy a Condition

\[
\forall x\in D:\ Valid(x).
\]

Used for valid input data, access permissions, sortedness, invariants, and general constraints.

Example: "All scores in the list lie in the range 0–10".

\[
\forall d\in Scores:\ 0\le d\le10.
\]

### 11.2. At Least One Element Satisfies a Condition

\[
\exists x\in D:\ Match(x).
\]

Used for searching, checking for results, error detection, or requiring at least one object.

Example: "At least one student has not completed a required lesson".

\[
\exists s\in Students:\ \exists l\in RequiredLessons:\ \neg Completed(s,l).
\]

### 11.3. No Element Satisfies a Condition

\[
\neg\exists x\in D:\ Forbidden(x)
\quad\equiv\quad
\forall x\in D:\ \neg Forbidden(x).
\]

Example: "No record has a negative quantity".

\[
\neg\exists r\in Records:\ Quantity(r)<0.
\]

In system design, this statement may correspond to a data constraint checked on every update.

## 12. Python: `all`, `any`, and Behavior on Empty Sets

Python has two functions closely matching quantifiers over a finite sequence:

- `all(iterable)`: returns `True` when **every** examined element of the iterable is truthy.
- `any(iterable)`: returns `True` when **at least one** examined element is truthy.

~~~python
diem = [8, 7, 9]

tat_ca_dat = all(d >= 5 for d in diem)
co_diem_tuyet_doi = any(d == 10 for d in diem)
co_diem_duoi_5 = any(d < 5 for d in diem)

print(tat_ca_dat)         # True
print(co_diem_tuyet_doi)  # False
print(co_diem_duoi_5)     # False
~~~

The expressions above respectively represent:

\[
\forall d\in diem:\ d\ge5
\]

\[
\exists d\in diem:\ d=10
\]

\[
\exists d\in diem:\ d<5.
\]

### 12.1. Empty Sequences Must Be Checked Intentionally

~~~python
print(all([]))  # True
print(any([]))  # False
~~~

This matches the logical semantics:

\[
\forall x\in\varnothing:\ P(x)\text{ is true}
\]

and

\[
\exists x\in\varnothing:\ P(x)\text{ is false}.
\]

If the business rule is "a valid test must have at least one score and all scores ≥ 5", write explicitly:

~~~python
def danh_sach_diem_hop_le(diem: list[int]) -> bool:
    return len(diem) > 0 and all(0 <= d <= 10 for d in diem)

def du_dieu_kien_qua_mon(diem: list[int]) -> bool:
    return len(diem) > 0 and all(d >= 5 for d in diem)
~~~

The two functions answer **two different questions**; in real systems one may need to combine checking the valid score range and the passing condition.

### 12.2. Negating `all` and `any`

~~~python
diem = [8, 4, 9]

khong_phai_tat_ca_dat = not all(d >= 5 for d in diem)
co_it_nhat_mot_diem_truot = any(d < 5 for d in diem)

assert khong_phai_tat_ca_dat == co_it_nhat_mot_diem_truot
~~~

Corresponding to:

\[
\neg\forall d\in diem:\ d\ge5
\quad\equiv\quad
\exists d\in diem:\ d<5.
\]

This rule can be used to turn a hard-to-read condition into a more direct error check.

### 12.3. Short-Circuiting and Algorithmic Cost

`all` can stop as soon as it hits a false condition; `any` can stop as soon as it hits a true condition. Thus for `n` elements and a constant-cost predicate, the worst-case number of checks is `O(n)`, though many inputs terminate early.

If the predicate is expensive, such as a network query, that cost must be included. Moreover, never rely on side effects inside generators passed to `all`/`any`: due to short-circuit evaluation, **not every element is necessarily processed**.

## 13. Array Sortedness Expressed with Quantifiers

An array is sorted in non-decreasing order if every pair of adjacent elements is in proper order.

For an array `a` of length `n`:

\[
\forall i\in\{0,\ldots,n-2\}:\ a[i]\le a[i+1].
\]

This condition is equivalent to:

\[
\forall i,j:\ 0\le i<j<n\Rightarrow a[i]\le a[j].
\]

Checking only adjacent pairs suffices thanks to transitivity of \(\le\). For arrays of 0 or 1 element, no adjacent pair violates the condition, so the array is considered sorted.

~~~python
def da_sap_xep_khong_giam(a: list[int]) -> bool:
    return all(a[i] <= a[i + 1] for i in range(len(a) - 1))

print(da_sap_xep_khong_giam([1, 2, 2, 5]))  # True
print(da_sap_xep_khong_giam([1, 4, 3]))     # False
print(da_sap_xep_khong_giam([]))            # True
~~~

The existential condition for an **unsorted** array is the corresponding negation:

\[
\exists i\in\{0,\ldots,n-2\}:\ a[i]>a[i+1].
\]

~~~python
def co_nghich_the_ke_nhau(a: list[int]) -> bool:
    return any(a[i] > a[i + 1] for i in range(len(a) - 1))
~~~

Both methods scan at most `n − 1` pairs and therefore run in `O(n)` time under an efficient array-access model. This is a direct example showing how **universal/existential logic** both specifies correctness and leads to a verification algorithm.

### 13.1. Connection to Algorithm Preconditions

Binary search requires data sorted under a comparison rule. The precondition can be expressed using quantifiers as above.

If a `binary_search` function is called on data violating this condition, its correctness proof no longer applies. In real systems, one can check the condition before searching for safety, yet an `O(n)` full-array scan forfeits the `O(log n)` benefit of a single query. Therefore, designs usually define clearly **who is responsible for maintaining sortedness**.

## 14. Databases: Quantifiers and Relational Queries

In SQL, we do not typically write \(\forall\) and \(\exists\) directly in logical notation, yet we continually answer the corresponding questions.

Suppose there are three tables:

~~~text
students(student_id, name)
lessons(lesson_id, required)
completions(student_id, lesson_id)
~~~

A row in `completions` means the student completed the corresponding lesson; assume the table is managed consistently so there are no bogus "completion" rows or invalid business duplicates.

### 14.1. "At Least One Lesson Completed"

\[
\exists l\in Lessons:\ Completed(s,l).
\]

We can use `EXISTS`:

~~~sql
SELECT s.student_id
FROM students AS s
WHERE EXISTS (
    SELECT 1
    FROM completions AS c
    WHERE c.student_id = s.student_id
);
~~~

The query returns students who have at least one `completions` row.

### 14.2. "No Lessons Completed"

\[
\neg\exists l\in Lessons:\ Completed(s,l).
\]

~~~sql
SELECT s.student_id
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM completions AS c
    WHERE c.student_id = s.student_id
);
~~~

`NOT EXISTS` directly expresses **the absence of a witness**.

### 14.3. "Completed Every Required Lesson"

This is a universal quantifier:

\[
\forall l\in RequiredLessons:\ Completed(s,l).
\]

Using quantifier negation:

\[
\neg\exists l\in RequiredLessons:\ \neg Completed(s,l).
\]

Read in words: **there is no required lesson that the student has not completed**.

This can be translated into nested `NOT EXISTS`:

~~~sql
SELECT s.student_id
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM lessons AS l
    WHERE l.required = TRUE
      AND NOT EXISTS (
          SELECT 1
          FROM completions AS c
          WHERE c.student_id = s.student_id
            AND c.lesson_id = l.lesson_id
      )
);
~~~

Note: if **there are no required lessons**, every student satisfies "completed every required lesson" by the empty-set rule. If business rules require at least one required lesson, check for the existence of required lessons as well.

### 14.4. SQL with `NULL`: Avoid Applying Two-Valued Logic Mechanically

Predicate logic in the mathematical examples above uses **true/false**. SQL also has the **UNKNOWN** state in many comparisons encountering `NULL`. For instance, `score >= 5` can be UNKNOWN if `score` is `NULL`.

Therefore, translating a mathematical condition to SQL must define clearly whether `NULL` means "no score yet", "not applicable", or missing data, and then use `IS NULL`, `IS NOT NULL`, or data constraints as appropriate. `NOT EXISTS` checks **row existence** and does not automatically solve all missing-data issues; key fields, filter conditions, and the data model still need to be accurate.

The queries above are illustrative models; real systems must consider keys, relations, indexes, access permissions, and concurrent data states.

## 15. Quantifiers in System Specifications and Invariants

Predicate logic helps express preconditions, postconditions, and invariants of programs.

### 15.1. Operation Conditions

For example, a function processing a list of scores is required to accept only integer scores from 0 to 10:

\[
Precondition:\quad
\forall d\in Scores:\ 0\le d\le10.
\]

If a non-empty list is also required:

\[
Scores\ne\varnothing
\land
\forall d\in Scores:\ 0\le d\le10.
\]

After computing the highest score, the postcondition can be written:

\[
result\in Scores
\land
\forall d\in Scores:\ d\le result.
\]

The condition "`result ∈ Scores`" is critical: if we only required "every `d` is no greater than `result`", a function returning an arbitrarily huge number or a value not present in the list could still satisfy it.

### 15.2. Data Invariants

Suppose every order in the `Orders` table must have a non-negative total amount:

\[
\forall o\in Orders:\ Total(o)\ge0.
\]

This is a desired system invariant. Enforcement may include application checks, database constraints, and managing concurrent updates.

Another constraint example:

\[
\forall u,v\in Users:
\bigl(UserId(u)=UserId(v)\bigr)\Rightarrow u=v.
\]

This statement requires that no two **distinct** user objects share the same identifier. If the `Users` set consists of records distinguishable by row identity, it describes the uniqueness of `UserId`.

### 15.3. Relationships Between Two Sets

In a course system, the requirement "each lesson belongs to at least one course" is:

\[
\forall l\in Lessons:\ \exists c\in Courses:\ BelongsTo(l,c).
\]

Whereas "each lesson belongs to exactly one course" is:

\[
\forall l\in Lessons:\ \exists!c\in Courses:\ BelongsTo(l,c).
\]

A single quantifier symbol difference represents a major difference in data design, affecting foreign keys, join tables, and editing rules.

### 15.4. Safety Statements and Liveness Requirements

An invariant like "no record has negative stock" is a **safety condition**:

\[
\neg\exists p\in Products:\ Stock(p)<0.
\]

Whereas "every valid request is eventually processed or receives an error" involves **time**. One cannot fully express the notion of "eventually" using only a quantifier over objects at a fixed instant; when proving liveness properties, one may need to add models of time, state, and scheduling assumptions. Recognizing expressive limits prevents confusing a static formula with a guarantee of behavior over time.

## 16. When to Be Careful with Domains and Real Data?

Reasoning on finite tables is convenient, yet real software has many conditions that can distort interpretation:

| Situation | Risk | Question to Clarify |
| --- | --- | --- |
| Empty student set | `all` is true even though nobody joined | Is at least one student required? |
| Students filtered wrongly | "Every student" holds only on an incomplete set | Does the domain cover all intended objects? |
| Lessons change between reads | Two checks may inspect different sets | Is a consistent snapshot or transaction needed? |
| `NULL` data | Comparisons are no longer simple true/false | How are missing values interpreted? |
| Duplicate data | Counting "two rows" as "two objects" | Do objects have unique identities? |
| Wrong quantifier order | "Everyone has a lesson" read as "one lesson for everyone" | Which object is chosen first? |
| No counterexample found in testing | Mistakenly assuming \(\forall\) is proven | Is the test set finite and complete? |
| Wrongly used implication | An object outside group A makes an existential formula true | For \(\exists\), is `A(x) ∧ B(x)` needed? |

### 16.1. Keeping the Domain Stable Across a Check

Suppose a program iterates over the student list to check "everyone has submitted", while someone else can add new students. A result valid for **the list snapshot at time t** is not enough to conclude "every current student has submitted" after data changes.

In system specifications, sometimes the timestamp must be written explicitly:

\[
\forall s\in Students(t):\ Submitted(s,t)
\]

with `Students(t)` being the set of students at time `t`. One must specify how the system produces a consistent data version when the outcome carries business significance.

### 16.2. Quantifiers Do Not Replace Access Control Rules

A query might prove "every returned record is owned by user `u`", yet that is useful only if **the set of eligible records** is properly defined and fields used in permission checks cannot be forged. The relationship between quantifiers, preconditions, and trusted data must be examined when turning logic into code.

## 17. Strategy for Translating English Sentences into Formulas

A simple procedure applicable to most requirements:

1. **Identify objects:** students, lessons, scores, accounts, orders, or array elements.
2. **Write the domains:** `Students`, `Lessons`, \(\mathbb Z\), indices from 0 to `n−1`.
3. **Define predicates:** `Passed(s)`, `Completed(s,l)`, `Valid(x)`, `Greater(x,y)`.
4. **Spot keywords:** "every", "any", "no one", "at least one", "exactly one", "there is one ... for all ...".
5. **Determine quantifier order:** "each ... has a ..." is usually \(\forall\exists\); "there is one ... that every ..." is usually \(\exists\forall\).
6. **Use the right connective:** "every A is B" becomes \(\forall x(A(x)\Rightarrow B(x))\), while "some A is B" becomes \(\exists x(A(x)\land B(x))\).
7. **Test empty domains, small datasets, and counterexamples:** does the formula express the requirement at edge cases?
8. **Negate to cross-check:** "what specifically makes the requirement false?" If you cannot state a counterexample, the formula may be unclear.

### Step-by-Step Translation Example

Requirement: "Each course has at least one required lesson that every student enrolled in that course must complete."

Let:

- `Courses`: set of courses.
- `Lessons(c)`: set of lessons in course `c`.
- `Enrolled(c)`: set of students enrolled in course `c`.
- `Required(l)`: lesson `l` is required.
- `Completed(s,l)`: student `s` has completed lesson `l`.

One representation is:

\[
\forall c\in Courses:\ 
\exists l\in Lessons(c):
\left(
Required(l)\land
\forall s\in Enrolled(c):\ Completed(s,l)
\right).
\]

Reading: for each `c`, find a lesson `l` in that course; that lesson must be required and all students enrolled in `c` must have completed it. The chosen lesson **may differ across courses**.

If `Enrolled(c)` is empty, the part "every enrolled student completed it" is vacuously true, yet there **still must be a required lesson** for \(\exists l\) to be true. If business logic demands at least one enrolled student, add an existence condition for students in each course.

## 18. Exercises with Hints and Answers

### Exercise 1. Choosing the Domain

**Problem:** Given \(P(x):x^2=9\). Determine the truth value of \(\exists x\,P(x)\) in three domains:
- \(D_1=\mathbb Z\).
- \(D_2=\{0,1,2\}\).
- \(D_3=\{-3,0,4\}\).

**Solution:** In \(D_1\), true via `x = 3` or `x = −3`. In \(D_2\), false because no value squares to 9. In \(D_3\), true via `x = −3`.

### Exercise 2. Universal Statement and Counterexample

**Problem:** Check:

\[
\forall n\in\mathbb Z:\ n^2>n.
\]

**Solution:** False. Choosing `n = 0` makes `0 > 0` false; choosing `n = 1` makes `1 > 1` false as well. Either counterexample suffices.

### Exercise 3. Translating Sentences with Two Quantifiers

**Problem:** Write formulas for two sentences:
- "Every student likes at least one programming language."
- "There is one programming language liked by every student."

**Solution:** If `Likes(s,l)` means "`s` likes `l`", `S` is students and `L` is languages:

\[
\forall s\in S:\ \exists l\in L:\ Likes(s,l)
\]

and

\[
\exists l\in L:\ \forall s\in S:\ Likes(s,l).
\]

The two formulas are not equivalent.

### Exercise 4. Accurate Negation

**Problem:** Negate the proposition "Every order contains at least one product".

\[
\forall o\in Orders:\ \exists p\in Products:\ Contains(o,p).
\]

**Solution:**

\[
\exists o\in Orders:\ \forall p\in Products:\ \neg Contains(o,p).
\]

Read as "there exists at least one order that contains no product at all".

### Exercise 5. Exactly One Person

**Problem:** Write the statement "Exactly one student scored 10".

**Solution:**

\[
\exists s\in Students:
\left(
Score(s)=10
\land
\forall t\in Students:
\bigl(Score(t)=10\Rightarrow t=s\bigr)
\right).
\]

Note that the second part excludes any student **other** than `s` from also scoring 10.

### Exercise 6. Empty Set

**Problem:** Given `D = ∅`. Determine the values:

\[
A=\forall x\in D:\ x>5,
\quad
B=\exists x\in D:\ x>5.
\]

**Solution:** `A` is true; `B` is false. This follows from the definition of quantifiers over an empty set, independent of the condition `x > 5`.

### Exercise 7. Translating Logic to Python

**Problem:** Write the condition "there is at least one negative number and every element is non-zero".

**Solution:**

~~~python
def thoa_dieu_kien(a: list[int]) -> bool:
    return any(x < 0 for x in a) and all(x != 0 for x in a)
~~~

For an empty list, the function returns `False` because there is no negative number; this matches the requirement.

### Exercise 8. Detecting a Flawed Formula

**Problem:** Someone wants to express "there is an enrolled student who has not submitted" as:

\[
\exists s:\ Enrolled(s)\Rightarrow\neg Submitted(s).
\]

Why can this formula be true even without such a student?

**Solution:** An unenrolled object `s` makes `Enrolled(s)` false, making the implication true regardless of submission status. The correct formula must use:

\[
\exists s:\ Enrolled(s)\land\neg Submitted(s).
\]

### Exercise 9. Evaluating Two Quantifier Orders

**Problem:** Over the natural numbers \(\mathbb N=\{0,1,2,\ldots\}\), consider:

\[
A:\forall x\in\mathbb N\ \exists y\in\mathbb N:\ y=x+1,
\]

\[
B:\exists y\in\mathbb N\ \forall x\in\mathbb N:\ y=x+1.
\]

**Solution:** `A` is true: choose `y = x+1` for each `x`. `B` is false: there cannot be one `y` equal to both 1 when `x=0` and 2 when `x=1`.

### Exercise 10. Analyzing an Algorithm's Postcondition

**Problem:** A function returns the largest number in a non-empty integer array. Which condition is sufficiently tighter?

\[
Q_1:\forall x\in a:\ result\ge x,
\]

or

\[
Q_2:(result\in a)\land(\forall x\in a:\ result\ge x)?
\]

**Solution:** `Q₂` is correct and tighter. `Q₁` states only that `result` is **an upper bound**, which could be greater than every element without appearing in the array; `Q₂` requires it to both be an array element and be no smaller than any element.

## 19. Summary Table of Symbols and Mistakes to Avoid

| Symbol | Reading | Truth Condition |
| --- | --- | --- |
| \(P(x)\) | x satisfies property P | Depends on x and domain of interpretation |
| \(\forall x\in D:P(x)\) | For all x in D, P(x) | No element in D makes P false |
| \(\exists x\in D:P(x)\) | There exists at least one x in D satisfying P | At least one valid witness exists |
| \(\exists!x\in D:P(x)\) | There exists exactly one x satisfying P | Existence and uniqueness |
| \(\neg\forall x\,P(x)\) | Not every x satisfies P | There is an x making P false |
| \(\neg\exists x\,P(x)\) | No x satisfies P | Every x makes P false |
| \(\forall x\exists y\,R(x,y)\) | For each x one can choose a y | y is allowed to depend on x |
| \(\exists y\forall x\,R(x,y)\) | There is one y used for all x | One fixed y satisfies all |

Points to self-check:

1. Is the **domain of discourse** stated clearly and completely?
2. Does an **existential** quantifier truly require a **witness belonging to the domain**?
3. Is a **universal** quantifier being confused with a tested list of examples?
4. For "every A is B", did you use **implication** if the domain is broader than A?
5. For "some A is B", did you use **conjunction** to enforce both being A and satisfying B?
6. With multiple quantifiers, do their order and variable scopes reflect who is chosen first?
7. What do **empty sets**, **missing data**, and **concurrently changing data** mean?
8. When negating, did you **flip \(\forall\leftrightarrow\exists\)** and negate the inner part properly?
9. When proving, did you use an **arbitrary** element for \(\forall\) and a **witness** for \(\exists\)?
10. When translating to code or SQL, does the execution model alter any logical assumptions?

Predicate logic provides a precise language for expressing what software must uphold. **Predicates** tell what properties objects must satisfy; **domains** tell which objects count; **quantifiers** tell whether those properties must hold for all objects or at least one. Using these three components properly enables developers to turn natural-language requirements into verifiable specifications, design less ambiguous algorithms and data queries, and know clearly whether to seek a witness, a counterexample, or a general argument to evaluate correctness.
