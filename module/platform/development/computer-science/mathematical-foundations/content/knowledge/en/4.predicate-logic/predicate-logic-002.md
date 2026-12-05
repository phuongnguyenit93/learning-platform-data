# Free variables, bound variables, and quantifier scope

Predicate logic extends propositional logic by talking about objects in a specified domain, properties of objects, and relations among them. To read a predicate formula accurately, one needs to know which object each variable represents, whether that variable is bound by a quantifier, and which part of the formula the quantifier affects. Three concepts—**free variables**, **bound variables**, and **quantifier scope**—determine the meaning of a formula.

This is the foundation for modeling conditions such as "every active user has an identifier", "there exists a path between two vertices", or "each task depends on a completed task". In the module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, reading variable scope accurately helps learners write clear specifications and reason precisely about data, relations, and algorithms.

## 1. Variables, predicates, and quantifiers

In predicate logic, variables such as \(x,y,z\) represent elements of a **domain of discourse**. The domain of discourse specifies which objects are being considered: integers, users, graph nodes, tasks, or another set of objects.

A **predicate** represents a property or relation that can be true or false depending on the objects supplied. For example:

- \(Even(x)\): \(x\) is even.
- \(Active(u)\): user \(u\) is active.
- \(Connected(u,v)\): two vertices \(u\) and \(v\) are connected.
- \(Owns(u,r)\): user \(u\) owns resource \(r\).

The expression \(Even(x)\) is not yet determined to be true or false if \(x\) is unknown or there is no quantifier binding \(x\). It is a formula with a free variable.

The two basic quantifiers are:

- **Universal quantifier** \(\forall x\): "for all \(x\)" in the domain of discourse.
- **Existential quantifier** \(\exists x\): "there exists at least one \(x\)" in the domain of discourse.

For example:

\[
\forall x\; Even(x)
\]

states that every element in the domain is even; whereas:

\[
\exists x\; Even(x)
\]

states that at least one element in the domain is even.

A quantifier always comes with a variable and a formula that it acts upon. Therefore, when reading an expression with multiple quantifiers or multiple pairs of parentheses, we must determine the scope of each quantifier before interpreting the content.

## 2. Quantifier scope

The **scope** of a quantifier is the formula to which that quantifier applies. In the notation \(\forall x\,\varphi\) or \(\exists x\,\varphi\), the quantifier binds free occurrences of the variable \(x\) inside the formula \(\varphi\), except for occurrences already bound by an inner nested quantifier with the same variable.

Usually, parentheses are used to clarify the scope:

\[
\forall x\;(P(x)\rightarrow Q(x))
\]

Here, the scope of \(\forall x\) is the entire formula inside the parentheses:

\[
P(x)\rightarrow Q(x)
\]

Therefore, both occurrences of \(x\) in \(P(x)\) and \(Q(x)\) are bound by \(\forall x\).

If we write:

\[
(\forall x\;P(x))\rightarrow Q(x)
\]

then the scope of \(\forall x\) is only \(P(x)\). The occurrence of \(x\) in \(Q(x)\) lies outside the quantifier scope, so it remains a free variable. Two expressions may look very similar, yet have different structures and meanings.

### 2.1. Scope in formulas with multiple connectives

Consider the formula:

\[
\forall x\;(P(x)\land R(x,y))
\]

The scope of \(\forall x\) is the entire part \(P(x)\land R(x,y)\). The quantifier binds the occurrences of \(x\), but does not bind \(y\). Thus:

- \(x\) is a bound variable.
- \(y\) is a free variable.

If we move the quantifier to only one side:

\[
(\forall x\;P(x))\land R(x,y)
\]

then \(x\) only appears within the quantifier scope in \(P(x)\); while \(y\) remains free in \(R(x,y)\). Since the right-hand side contains \(x\), that occurrence is also free because it lies outside the scope of \(\forall x\).

To avoid misunderstandings, parentheses should be placed explicitly rather than relying on line breaks or whitespace.

### 2.2. Scope of nested quantifiers

A formula can contain multiple quantifiers:

\[
\forall x\;\exists y\;R(x,y)
\]

Under the standard structure, \(\forall x\) has the entire formula \(\exists y\,R(x,y)\) as its scope, while \(\exists y\) has \(R(x,y)\) as its scope. Both \(x\) and \(y\) are bound.

For example, if \(R(x,y)\) means "user \(x\) has access to resource \(y\)", the formula:

\[
\forall x\;\exists y\;R(x,y)
\]

states that every user has at least one resource to which they have access. The chosen resource can differ from user to user.

To read a nested formula, go from the outer quantifier to the inner one:

1. Choose an arbitrary element for \(x\).
2. For that element \(x\), find at least one element \(y\).
3. Check the relation \(R(x,y)\) with the chosen pair of elements.

This ordering is an important part of the logical meaning.

## 3. Free variables and bound variables

An **occurrence of a variable** is free if it does not lie within the scope of a quantifier binding that variable. An occurrence is bound if it is bound by a corresponding quantifier.

It is necessary to distinguish two ways of speaking:

- A **variable name** can appear in both free positions and bound positions within the same formula.
- An **occurrence of a variable** is the exact object classified as free or bound.

For example:

\[
P(x)\land\exists x\;Q(x)
\]

In this formula:

- The occurrence of \(x\) in \(P(x)\) is free.
- The occurrence of \(x\) in \(Q(x)\) is bound by \(\exists x\).
- The name \(x\) appears both free and bound.

Therefore, saying "the variable \(x\) is a bound variable" is sometimes not precise enough when the same variable name has multiple occurrences. A clearer phrasing is to specify which occurrence is bound by which quantifier.

### 3.1. Example of variable analysis

Consider:

\[
\varphi(x)=P(x)\land\exists y\;R(x,y)
\]

We analyze each occurrence:

| Position | Variable | Status | Reason |
|---|---|---|---|
| \(P(x)\) | \(x\) | Free | No surrounding \(\forall x\) or \(\exists x\) quantifier |
| \(R(x,y)\) | \(x\) | Free | The quantifier in the formula is \(\exists y\), which does not bind \(x\) |
| \(R(x,y)\) | \(y\) | Bound | Lies within the scope of \(\exists y\) |

Hence, the set of free variables of the formula is:

\[
FV(\varphi)=\{x\}
\]

The notation \(FV(\varphi)\) (free variables) is the set of variables that have at least one free occurrence in the formula \(\varphi\).

### 3.2. Example with both kinds of occurrences of the same variable name

Consider the explicitly parenthesized formula:

\[
\psi=(\forall x\;P(x))\land Q(x)
\]

Here, \(x\) in \(P(x)\) is bound, whereas \(x\) in \(Q(x)\) is free. Parenthesization makes clear that the scope of the quantifier is only \(P(x)\).

If we want both occurrences to be bound, we must write:

\[
\forall x\;(P(x)\land Q(x))
\]

The two formulas are not equivalent in general. In the first formula, \(Q(x)\) depends on a value of \(x\) supplied from outside; in the second formula, both \(P\) and \(Q\) must hold for every element of the domain.

## 4. Determining the set of free variables recursively

The set of free variables of a formula can be determined according to its syntactic structure. With \(FV(\varphi)\) being the set of free variables of \(\varphi\), the basic rules are:

### 4.1. Atomic formulas

For an atomic predicate \(P(t_1,\ldots,t_n)\), the free variables are all variables appearing in the terms \(t_1,\ldots,t_n\).

For example:

\[
P(x,f(y),a)
\]

has the set of free variables \(\{x,y\}\), assuming \(a\) is a constant and \(f\) is a function symbol. Constants are not variables.

### 4.2. Negation

Negation neither creates nor removes variable bindings:

\[
FV(\neg\varphi)=FV(\varphi)
\]

For example, if \(FV(\varphi)=\{x,y\}\), then \(FV(\neg\varphi)\) also equals \(\{x,y\}\).

### 4.3. Logical connectives

For two formulas \(\varphi\) and \(\theta\):

\[
FV(\varphi\land\theta)=FV(\varphi)\cup FV(\theta)
\]

Similarly:

\[
FV(\varphi\lor\theta)=FV(\varphi)\cup FV(\theta)
\]

\[
FV(\varphi\rightarrow\theta)=FV(\varphi)\cup FV(\theta)
\]

\[
FV(\varphi\leftrightarrow\theta)=FV(\varphi)\cup FV(\theta)
\]

Connectives only combine formulas; they do not bind variables on their own.

### 4.4. Quantifiers

When adding a quantifier for variable \(x\), we remove \(x\) from the set of free variables of the formula in its scope:

\[
FV(\forall x\;\varphi)=FV(\varphi)\setminus\{x\}
\]

\[
FV(\exists x\;\varphi)=FV(\varphi)\setminus\{x\}
\]

For example, if:

\[
FV(P(x,y)\land Q(z))=\{x,y,z\}
\]

then:

\[
FV(\forall x\;(P(x,y)\land Q(z)))=\{y,z\}
\]

and:

\[
FV(\exists z\;(P(x,y)\land Q(z)))=\{x,y\}
\]

The recursive rules help analyze long formulas without guessing from sentence meaning. One only needs to identify the structure and apply each rule in turn.

## 5. Open formulas and closed formulas

A formula is called **closed** (closed formula, or sentence in predicate logic) if it has no free variables:

\[
FV(\varphi)=\varnothing
\]

A formula that has at least one free variable is called **open** (open formula).

For example:

- \(P(x)\) is an open formula, because \(FV(P(x))=\{x\}\).
- \(\forall x\;P(x)\) is a closed formula, because \(FV(\forall x\,P(x))=\varnothing\).
- \(\exists y\;R(x,y)\) is an open formula, because \(FV(\exists y\,R(x,y))=\{x\}\).
- \(\forall x\;\exists y\;R(x,y)\) is a closed formula, because both \(x\) and \(y\) are bound.

An open formula can be understood as a condition that depends on values assigned to its free variables. A closed formula has a truth value determined by the domain and the interpretation of symbols, independent of how values are assigned to free variables because it has no free variables.

In formal semantics, a variable assignment maps each variable to an element of the domain of discourse. For the open formula \(P(x)\), whether the result is true or false can change when changing the value assigned to \(x\). For a closed formula, changing the variable assignment does not change the truth value of the formula.

### 5.1. From an open formula to a closed formula

Free variables can be bound by quantifiers to form closed sentences. For example:

\[
P(x,y)
\]

has two free variables. We can form different closed formulas:

\[
\forall x\;\forall y\;P(x,y)
\]

or:

\[
\exists x\;\exists y\;P(x,y)
\]

or:

\[
\forall x\;\exists y\;P(x,y)
\]

These formulas all have no remaining free variables, but their meanings differ because the ways of quantifying differ. Adding quantifiers is not just a formal manipulation; it changes the condition being asserted.

## 6. Nested quantifiers and differences in scope

Quantifier order can significantly change meaning. Consider the two formulas:

\[
\forall x\;\exists y\;R(x,y)
\]

and:

\[
\exists y\;\forall x\;R(x,y)
\]

Both have an empty set of free variables, but they are not equivalent in general.

Suppose variable \(x\) ranges over the domain of learners, variable \(y\) ranges over the domain of courses, and \(R(x,y)\) means "learner \(x\) completed course \(y\)":

- \(\forall x\exists y\,R(x,y)\): each learner completed at least one course; the course can differ for each learner.
- \(\exists y\forall x\,R(x,y)\): there is a course that all learners completed.

The second formula is stronger than the first. If there exists a course that everyone completed, then each person certainly completed at least one course. The converse is not necessarily true.

This can be illustrated with a domain of two learners \(A,B\) and two courses \(C_1,C_2\):

| Learner | Completed course |
|---|---|
| \(A\) | \(C_1\) |
| \(B\) | \(C_2\) |

In this example, each person has a completed course, so \(\forall x\exists y\,R(x,y)\) is true. However, no course was completed by both people, so \(\exists y\forall x\,R(x,y)\) is false.

### 6.1. Quantifiers of the same kind

With the same domain of discourse, two universal quantifiers can swap order:

\[
\forall x\forall y\;R(x,y)
\equiv
\forall y\forall x\;R(x,y)
\]

Similarly, two existential quantifiers can swap order:

\[
\exists x\exists y\;R(x,y)
\equiv
\exists y\exists x\;R(x,y)
\]

However, one must not conclude that \(\forall\) and \(\exists\) can be swapped arbitrarily. The example just examined shows:

\[
\forall x\exists y\;R(x,y)
\not\equiv
\exists y\forall x\;R(x,y)
\]

Swapping order is only safe when there is an appropriate logical basis, not just because variable names can be changed to look nice.

## 7. Renaming bound variables and avoiding variable capture

The name of a bound variable generally does not determine the meaning of a formula. We can rename a bound variable if we consistently change all occurrences bound by that quantifier and do not cause a free variable to be captured.

For example:

\[
\forall x\;P(x)
\]

can be changed to:

\[
\forall z\;P(z)
\]

The two formulas are equivalent because \(x\) and \(z\) are just variable names used to range over the same domain. This renaming is called bound-variable renaming (alpha-renaming).

However, careless renaming can alter the meaning. Consider:

\[
\forall x\;\exists y\;R(x,y)
\]

If we rename variable \(x\) to \(y\) without renaming the inner variable \(y\), we might produce:

\[
\forall y\;\exists y\;R(y,y)
\]

The new formula uses the same name \(y\) for two nested quantifiers; the inner quantifier shadows the outer quantifier within its scope. This is not a valid renaming to preserve the original structure. One can rename \(x\) to \(z\) to obtain:

\[
\forall z\;\exists y\;R(z,y)
\]

### 7.1. Free variable capture

**Variable capture** occurs when a renaming or substitution operation causes an originally free occurrence to become unintentionally bound.

Consider the formula:

\[
\varphi(x)=\exists y\;R(x,y)
\]

In this formula, \(x\) is free and \(y\) is bound. If we mechanically substitute \(x\) with variable \(y\), we obtain:

\[
\exists y\;R(y,y)
\]

The occurrence of \(y\) introduced by the substitution has been captured by the quantifier \(\exists y\). The result no longer retains the meaning "there is a \(y\) such that \(R(x,y)\)" with \(x\) supplied from outside.

The right way is to rename the bound variable first, and then substitute:

\[
\exists z\;R(x,z)
\]

Substitute \(x\) with \(y\):

\[
\exists z\;R(y,z)
\]

The occurrence of \(y\) remains free, while \(z\) is bound. This is capture-avoiding substitution.

When manipulating formal formulas, always check whether the substituted variable shares the same name as a bound variable in scope. If so, rename the bound variable first using a fresh name that does not appear in the formula.

## 8. Examples in computer science modeling

### 8.1. Every active user has at least one role

Let:

- \(User(u)\): \(u\) is a user.
- \(Active(u)\): \(u\) is active.
- \(Role(r)\): \(r\) is a role.
- \(HasRole(u,r)\): user \(u\) has role \(r\).

The requirement can be described as:

\[
\forall u\;((User(u)\land Active(u))
\rightarrow
\exists r\;(Role(r)\land HasRole(u,r)))
\]

The scope of \(\forall u\) is the entire formula that follows. The scope of \(\exists r\) is the part \(Role(r)\land HasRole(u,r)\). Thus, both \(u\) and \(r\) are bound, and the set of free variables of the formula is empty.

Reading in order:

1. Consider every object \(u\).
2. If \(u\) is an active user, there must exist an object \(r\).
3. The object \(r\) must be a role and must be assigned to \(u\).

If \(\exists r\) is placed outside \(\forall u\), the meaning changes to "there exists a role such that every active user has that role", a different requirement.

### 8.2. Every vertex can reach itself

In a directed graph, let \(Reachable(u,v)\) be the relation "there is a path from \(u\) to \(v\)". The property that every vertex reaches itself can be written:

\[
\forall v\;(Vertex(v)\rightarrow Reachable(v,v))
\]

The variable \(v\) is bound throughout the formula. This is a closed statement. Here, we assume the definition of a path allows a path of length 0 from a vertex to itself; if the problem convention does not allow paths of length 0, this reflexive property must be specified separately. If we want to express the property for a specific vertex \(s\), we can write:

\[
Vertex(s)\rightarrow Reachable(s,s)
\]

In the second expression, \(s\) is a free variable if not bound by an outer quantifier; whether the formula is true or false depends on the element assigned to \(s\).

### 8.3. A task starts only when all dependencies are complete

Let \(DependsOn(t,d)\) mean task \(t\) depends on task \(d\), and \(Done(d)\) mean \(d\) is complete. The condition for a task \(t\) is:

\[
\forall d\;(DependsOn(t,d)\rightarrow Done(d))
\]

In this expression, \(d\) is bound by \(\forall d\), while \(t\) is free. The open formula describes a condition applied to the task \(t\) under consideration. To state that this condition holds for all tasks, an outer quantifier can be added:

\[
\forall t\;\forall d\;(DependsOn(t,d)\rightarrow Done(d))
\]

Then both \(t\) and \(d\) are bound and the formula becomes closed.

## 9. Process for reading and checking variables in a formula

When encountering a predicate formula, follow these steps in order:

1. **Identify the domain of discourse:** is the variable ranging over a set of numbers, users, graph vertices, or which objects?
2. **Locate each quantifier:** note \(\forall x\) and \(\exists x\), along with where the scope begins and ends.
3. **Mark parentheses:** determine the exact subformula that each quantifier acts upon.
4. **Track each occurrence:** which occurrence is bound by the nearest quantifier with the same name, and which occurrence remains free?
5. **Compute the set of free variables:** apply the recursive rules for negation, connectives, and quantifiers.
6. **Classify the formula:** if the set of free variables is empty, the formula is closed; otherwise, the formula is open.
7. **Check quantifier order:** especially when \(\forall\) and \(\exists\) are nested, paraphrase in words to see whether the chosen object can depend on an outer variable.
8. **Check renaming or substitution:** ensure scope is not altered and free variables are not captured.

A useful method is to rewrite the formula with full parentheses and annotate next to each quantifier. For example:

\[
\forall x\;(\,P(x)\rightarrow
\exists y\;(\,Q(x,y)\land R(y,z)\,)\,)
\]

- \(\forall x\) covers the entire implication.
- \(\exists y\) covers \(Q(x,y)\land R(y,z)\).
- \(x\) is bound by \(\forall x\).
- \(y\) is bound by \(\exists y\).
- \(z\) is free because there is no surrounding \(\forall z\) or \(\exists z\) quantifier.

Therefore:

\[
FV(\varphi)=\{z\}
\]

## Conclusion

Quantifier scope determines the part of a formula that a quantifier acts upon. A variable occurrence is bound if it lies within the scope of a quantifier of the same name and is not shadowed by an inner nested quantifier; otherwise, that occurrence is free. The set of free variables indicates which values assigned from outside the formula still depends on.

A closed formula has no free variables, while an open formula has at least one free variable. The order and scope of quantifiers directly affect meaning, especially when \(\forall\) and \(\exists\) are nested. Bound-variable renaming and variable substitution must be performed carefully to avoid capturing free variables. Mastering these rules helps express data constraints, relations, and correctness conditions accurately in computer science.
