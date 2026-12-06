# Expressing unique existence and cardinality constraints

In predicate logic, the sentence "there is an object satisfying the condition" differs from "there is exactly one object satisfying the condition". The first sentence only requires at least one object; the second also requires that every object satisfying the condition must be the same object. When describing software data and rules, we also often need to express bounds such as at least two records, at most three reviewers, or exactly one administrator account.

In the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, predicate logic helps model objects, properties, and relations within a domain of discourse. This lesson belongs to the chapter **Predicate Logic**, focusing on the unique existence quantifier and how to represent cardinality constraints using quantifiers, distinctness conditions, and set cardinality.

After this lesson, you can:

- Distinguish existence, unique existence, at least k, and at most k.
- Write formulas for "exactly one", "at most one", and "at least one".
- Express the condition that there are exactly k objects satisfying a predicate.
- Correctly determine the quantifier domain and the scope of each quantifier when modeling Vietnamese sentences.
- Apply cardinality formulas to data constraints, access control, and consistency checks.

## 1. Domain of discourse, predicates, and the existential quantifier

A **domain of discourse** is the set of objects that variables in a formula are allowed to take. A **predicate** `P(x)` is a proposition depending on object x; after substituting x with an element belonging to the domain of discourse, we obtain a proposition with a true or false value.

For example, if the domain of discourse is the set of users U, we can define:

- `Active(x)`: user x is active.
- `Admin(x)`: user x has an administrator role.
- `Owns(x,d)`: user x owns document d.

The existential quantifier `∃x P(x)` asserts that at least one element in the domain of discourse makes P(x) true. The universal quantifier `∀x P(x)` asserts that every element in the domain of discourse makes P(x) true.

To state the domain explicitly, we write:

\[
\exists x\in U\;P(x)
\qquad\text{or}\qquad
\forall x\in U\;P(x).
\]

The notation `∃x∈U` is shorthand for `∃x (x∈U ∧ ...)`; the notation `∀x∈U` is shorthand for `∀x (x∈U ⇒ ...)`.

For example, `∃x∈U Admin(x)` means there is at least one user who is an administrator. This formula does not limit the number of administrators: there could be one, two, or more users satisfying it.

### Why must the domain of discourse be stated?

Consider the predicate `P(x): x^2=1`. If the domain is the integers `ℤ`, both `x=1` and `x=-1` satisfy it. If the domain is the natural numbers including 0, denoted `ℕ₀`, only `x=1` satisfies it. The same expression has a number of solutions that depends on the domain of discourse.

When expressing cardinality constraints, always clearly identify the objects being counted: users, orders, students, documents, or another kind of element. If the domain is not stated, conclusions about counts can be misunderstood.

## 2. At least one and unique existence

### At least one

The proposition `∃x P(x)` says that there are one or more objects satisfying P. It does not say that the object is unique.

For example:

\[
\exists x\in U\;Admin(x)
\]

means the system has at least one admin user. If there are three admin users, the proposition is still true.

### Unique existence

The notation `∃!x P(x)` (read as "there exists a unique x such that P(x)") asserts two things simultaneously:

1. There is at least one object x satisfying P(x).
2. No two distinct objects both satisfy P; in other words, every object satisfying P is equal to the chosen object.

The commonly used formal definition is:

\[
\boxed{\exists!x\;P(x)\;\equiv\;\exists x\big(P(x)\land\forall y(P(y)\Rightarrow y=x)\big)}
\]

We can also split it into two parts:

\[
\underbrace{\exists x\;P(x)}_{\text{there is at least one}}
\quad\land\quad
\underbrace{\forall x\forall y\big((P(x)\land P(y))\Rightarrow x=y\big)}_{\text{no two distinct objects both satisfy P}}.
\]

The two notations are equivalent in predicate logic with equality. The condition `x=y` in the second formula ensures that two objects satisfying P must be the same object.

### Example: one primary account

Suppose U is the set of users and `Primary(x)` means x is marked as the primary account. The requirement "there is exactly one primary account" is written:

\[
\exists!x\in U\;Primary(x).
\]

It is equivalent to two conditions:

\[
\exists x\in U\;Primary(x)
\]

and

\[
\forall x,y\in U\;\big((Primary(x)\land Primary(y))\Rightarrow x=y\big).
\]

The first condition prevents the system from having no primary account; the second condition prevents the system from having two different primary accounts. Checking only the second condition would allow the case with no primary account, because then no pair of accounts exists to violate uniqueness.

## 3. Distinguishing "at least one", "at most one", and "exactly one"

These three expressions are often confused:

| Expression | Formula | Number of satisfying objects |
|---|---|---:|
| At least one | `∃x P(x)` | 1 or more |
| At most one | `∀x∀y((P(x) ∧ P(y)) ⇒ x=y)` | 0 or 1 |
| Exactly one | `∃!x P(x)` | Exactly 1 |

**At most one** only bounds the maximum count. The formula is still true if no object satisfies P. Therefore, to express exactly one, existence must be combined with uniqueness.

Example with `Admin(x)`:

- "There is at least one administrator" does not forbid having multiple administrators.
- "There is at most one administrator" allows having no administrator or having one administrator.
- "There is exactly one administrator" requires having one administrator and no second administrator distinct from that person.

In Vietnamese sentences, the phrase "only one" is sometimes used with the meaning "exactly one", and sometimes emphasizes "at most one". When converting into a formula, one must rely on the intent of the rule: does the system require an object to exist or not?

## 4. Expressing at least k objects

For a fixed integer `k ≥ 1`, the sentence "there are at least k objects satisfying P" means there exist k objects satisfying P and every pair among them must be distinct.

\[
\exists x_1\ldots\exists x_k\;\Big(
\bigwedge_{i=1}^{k}P(x_i)
\;\land\;
\bigwedge_{1\le i<j\le k}x_i\ne x_j
\Big).
\]

The two parts in the formula have distinct roles:

- `P(x_i)` requires each chosen object to satisfy the condition.
- `x_i ≠ x_j` requires the chosen objects to be distinct, avoiding counting the same object multiple times.

For example, "there are at least three active users" is written:

\[
\exists x\exists y\exists z\;\big(
Active(x)\land Active(y)\land Active(z)
\land x\ne y\land x\ne z\land y\ne z
\big).
\]

If the distinctness conditions are omitted, a single user could be assigned to x, y, and z alike, causing the formula to no longer express the requirement of three distinct users.

For `k=0`, the proposition "there are at least 0 objects" is always true. The formula above is usually presented for `k≥1` to avoid having to write an empty quantifier chain.

## 5. Expressing at most k objects

For `k ≥ 0`, "there are at most k objects satisfying P" means it is impossible to choose `k+1` objects satisfying P that are all distinct.

For `k ≥ 0`, the general formula is:

\[
\forall x_0\ldots\forall x_k\;\Big(
\bigwedge_{i=0}^{k}P(x_i)
\;\Rightarrow\;
\bigvee_{0\le i<j\le k}x_i=x_j
\Big).
\]

If there are `k+1` objects that all satisfy P, at least two of them must be equal. Thus there cannot be `k+1` distinct objects all satisfying P.

With `k=1`, we obtain the "at most one" formula:

\[
\forall x\forall y\;\big((P(x)\land P(y))\Rightarrow x=y\big).
\]

With `k=0`, the formula becomes `∀x ¬P(x)`, meaning no object satisfies P.

For example, "there are at most two reviewers for a request" can be expressed by requiring that: for any three people `x,y,z` who are all reviewers of that request, at least two of the three must be the same person. The formula rules out the case of three distinct reviewers.

## 6. Expressing exactly k objects

"There are exactly k objects satisfying P" combines two requirements:

- There are at least k objects satisfying P.
- There are at most k objects satisfying P.

Therefore, for `k ≥ 1`, we can write:

\[
\boxed{\exists x_1\ldots\exists x_k\;\Big(
\bigwedge_{i=1}^{k}P(x_i)
\land\bigwedge_{1\le i<j\le k}x_i\ne x_j
\land\forall y\big(P(y)\Rightarrow\bigvee_{i=1}^{k}y=x_i\big)
\Big)}
\]

The variables `x_1,...,x_k` are the k distinct objects found. The final clause asserts that every object satisfying P must equal one of those k objects; hence there cannot be a distinct `(k+1)`-th object.

A concise notation when the set of objects satisfying P has finite cardinality is:

\[
\left|\{x\in D\mid P(x)\}\right|=k,
\]

where D is the domain of discourse. The notation `|S|` denotes the number of elements of set S. The quantified formula above expresses this exact condition without needing to use cardinality notation directly.

For `k=0`, exactly 0 objects means no object satisfies P:

\[
\forall x\;\neg P(x).
\]

### Summary table of cardinality constraints

| Requirement | Corresponding condition |
|---|---|
| At least k | There are k objects satisfying P and pairwise distinct |
| At most k | There do not exist k+1 pairwise distinct objects satisfying P |
| Exactly k | At least k and at most k |
| No objects | `∀x ¬P(x)` |
| Exactly one object | `∃x P(x)` and every object satisfying P equals x |

## 7. Quantifier scope and quantifier order

When there are multiple types of objects, the order and scope of quantifiers determine the meaning of the sentence. Read from left to right and identify which variable is chosen first and which variable can depend on an already chosen variable.

Suppose S is the set of students, A is the set of advisors, and `Advises(a,s)` means advisor a advises student s.

The requirement "each student has exactly one advisor" is:

\[
\forall s\in S\;\exists!a\in A\;Advises(a,s).
\]

For each student s, there is an advisor a and that advisor is unique for that student. Two different students can have the same advisor.

The requirement "there is a unique advisor who advises all students" is instead:

\[
\exists!a\in A\;\forall s\in S\;Advises(a,s).
\]

This is a stronger condition with a different meaning: the same advisor must advise every student, and no other advisor also advises all students.

One must not arbitrarily swap `∀` and `∃!`. For example:

- `∀s∈S ∃!a∈A Advises(a,s)`: each student has exactly one advisor.
- `∃!a∈A ∀s∈S Advises(a,s)`: there is exactly one common advisor for all students.

### Per-object cardinality constraints

If each order must have exactly two different products, with `Order(o)` and `Product(p)`, the relation `Contains(o,p)` can be used to write:

\[
\forall o\;\Big(Order(o)\Rightarrow
\exists p_1\exists p_2\big(
Product(p_1)\land Product(p_2)
\land Contains(o,p_1)\land Contains(o,p_2)
\land p_1\ne p_2
\land\forall p((Product(p)\land Contains(o,p))\Rightarrow(p=p_1\lor p=p_2))
\big)\Big).
\]

For each order, the formula picks two distinct products and asserts that every product belonging to the order is among those two products. Thus each order has exactly two distinct products under the `Contains` relation.

## 8. Applications in data and software modeling

Cardinality constraints frequently appear in system specifications, database design, configuration validation, and access control. Translating requirements into logic helps uncover overlooked cases.

### Example 1: unique identifier

Suppose `User(u)` represents that u is a user and `HasEmail(u,e)` represents that user u has email e. The rule "each email belongs to at most one user" can be written:

\[
\forall u_1\forall u_2\forall e\;\Big(
\big(User(u_1)\land User(u_2)\land HasEmail(u_1,e)\land HasEmail(u_2,e)\big)
\Rightarrow u_1=u_2\Big).
\]

This rule does not by itself guarantee that every user has an email. If the requirement is that each user has exactly one email, an existence and uniqueness condition per user must be added:

\[
\forall u\;\Big(User(u)\Rightarrow\exists!e\;HasEmail(u,e)\Big).
\]

The two constraints speak about two different directions: an email must not be shared between two users, and each user must have exactly one email. When designing data, it is necessary to determine clearly which requirement actually belongs to the specification.

### Example 2: number of approvers

A payment request needs exactly two different approvers. Let `Approves(u,r)` mean user u approves request r. We express:

\[
\forall r\;\Big(Payment(r)\Rightarrow
\exists u_1\exists u_2\big(
Approves(u_1,r)\land Approves(u_2,r)\land u_1\ne u_2
\land\forall u(Approves(u,r)\Rightarrow(u=u_1\lor u=u_2))
\big)\Big).
\]

For each payment request, the formula finds two distinct approvers and excludes any third approver.

### Example 3: checking group membership count

Suppose `Member(u,g)` means user u is a member of group g. The condition "each group has at least three members" is:

\[
\forall g\;\Big(Group(g)\Rightarrow
\exists u_1\exists u_2\exists u_3\big(
Member(u_1,g)\land Member(u_2,g)\land Member(u_3,g)
\land u_1\ne u_2\land u_1\ne u_3\land u_2\ne u_3
\big)\Big).
\]

If the requirement changes to "each group has between three and five members", we combine the at-least-three condition with the at-most-five condition for each group.

### From logic to database constraints

In a database management system, constraints such as `UNIQUE`, `PRIMARY KEY`, `NOT NULL`, foreign keys, or count checks via queries can enforce part of a specification. However, the exact semantics depend on the DBMS, how `NULL` values are handled, transaction scope, and how records are counted. When mapping logical formulas to a data schema, one must check the concrete enforcement rules to ensure they match the mathematical requirement.

For example, a primary key usually guarantees a unique and non-null identifier value for each row. A unique constraint on the email column can represent non-duplication of emails, yet the handling of multiple `NULL` values can vary across DBMSs. One should not assume that an implementation constraint already covers the entire requirement "each user has exactly one email".

## 9. Common mistakes when expressing cardinality

- **Forgetting the existence condition when writing "exactly one":** a formula that only states no two distinct objects satisfy P is still true when no object exists. `∃x P(x)` must be added.
- **Forgetting the distinctness condition when writing "at least k":** without `x_i ≠ x_j`, the same object can be chosen repeatedly.
- **Confusing at most k with exactly k:** at most k allows counts smaller than k, including 0.
- **Counting over the wrong domain:** a formula may be true over the set of users yet false over the set of all objects if the domain is not restricted.
- **Misplacing quantifier scope:** "each student has an advisor" differs from "there is a common advisor for all students".
- **Overlooking empty values or empty domains:** one must check whether the formula remains true when no element satisfies the condition or when the domain of discourse has no elements.
- **Using the word "unique" with an unclear target:** it must be specified whether uniqueness is by identifier, by relation, by user, or across the whole system.

A useful check is to test three scenarios: no object satisfies P, exactly one object satisfies P, and two distinct objects satisfy P. These three scenarios help clearly distinguish existence, uniqueness, and unique existence.

## 10. Process for converting Vietnamese sentences into formulas

When encountering a requirement with cardinality words, proceed in order:

1. **Identify the domain:** which objects are being counted? Specify `x∈D`.
2. **Define the predicate:** what condition makes an object count? Write it as `P(x)`.
3. **Identify the threshold:** is the requirement at least k, at most k, or exactly k?
4. **Choose quantifiers:** use existential, universal, or a combination of them.
5. **Ensure distinctness:** when choosing multiple objects, add pairwise distinctness conditions.
6. **Check scope:** does the quantifier apply to each outer object or to the entire domain?
7. **Test boundary cases:** 0, 1, k-1, k, and k+1 objects satisfying P.

## 11. Self-check exercises

**Exercise 1 – Distinguishing existence and uniqueness.** Let `Admin(x)` mean "x is an administrator". Write formulas for the requirements: there is at least one administrator; there is at most one administrator; there is exactly one administrator. Explain why the at-most-one condition is still true when there are no administrators.

**Exercise 2 – Unique existence over different domains.** Consider `P(x): x^2=1`. Classify the proposition `∃!x P(x)` when the domain is `ℤ` and when the domain is `ℕ₀`. Explain the role of the domain of discourse.

**Exercise 3 – At least k.** Write the formula "there are at least three published documents", using the predicate `Published(d)`. Why must three pairwise inequality conditions be added?

**Exercise 4 – At most k.** Write the formula "a project has at most two managers", using `Manages(u,p)`. Explain how the formula rules out the case of three distinct managers.

**Exercise 5 – Exactly k.** Write the formula "each class has exactly 30 students", using `Class(c)`, `Student(s)`, and `Enrolled(s,c)`. Indicate the part ensuring at least 30 and the part ensuring there is no 31st student.

**Exercise 6 – Quantifier order.** Distinguish `∀s∈S ∃!a∈A Advises(a,s)` from `∃!a∈A ∀s∈S Advises(a,s)`. Give a situation where the first formula is true yet the second formula is false.

**Comprehensive exercise:** A system has a set of requests R and a set of employees E. Each urgent request must have at least two distinct employees in charge, at most three employees in charge, and exactly one primary owner. Define the necessary predicates and write logical formulas for all three constraints. Test the cases of one, two, three, and four employees in charge to explain which cases are accepted.

When finished, you should be able to read the word "one" according to the exact meaning of the requirement: at least one, at most one, or exactly one. For larger bounds, always explicitly express the number of distinct objects and the quantifier scope. This is how to turn a natural specification sentence into a logical constraint that can be analyzed and verified.
