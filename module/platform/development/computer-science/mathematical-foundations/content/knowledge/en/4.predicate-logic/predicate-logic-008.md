# Quantifier inference rules and usage conditions

In **Computer Science Mathematical Foundations**, predicate logic allows expressing properties of objects and relationships among multiple objects. Universal and existential quantifiers help state rules applying to every element or at least one element in a domain. To reason validly from these statements, one must master the corresponding inference rules and their conditions of application.

This lesson focuses on four fundamental rules: universal generalization, universal instantiation, existential generalization, and existential instantiation/elimination. We also examine combining quantifiers with implication, using existential witnesses, common reasoning errors, and a procedure for verifying an argument.

## 1. Reviewing domains, predicates, and quantifiers

A **domain of discourse** (domain) is the set of objects under consideration. Predicates represent properties or relations of objects. For example, with the domain being all people in an organization:

- \(Employee(x)\): \(x\) is an employee.
- \(HasAccount(x)\): \(x\) has an account.
- \(CanAccess(x, r)\): \(x\) has permission to access resource \(r\).

The expression \(Employee(x)\) is not yet a proposition with a fixed truth value if \(x\) is unspecified. By attaching a quantifier, we can state a proposition about the entire domain:

- **Universal quantifier** \(\forall x\,P(x)\): every object \(x\) in the domain satisfies \(P\).
- **Existential quantifier** \(\exists x\,P(x)\): at least one object \(x\) in the domain satisfies \(P\).

For example:

\[
\forall x\,(Employee(x)\rightarrow HasAccount(x))
\]

means every employee has an account. Meanwhile:

\[
\exists x\,(Employee(x)\land HasAccount(x))
\]

means at least one employee has an account.

A variable lying within the scope of the corresponding quantifier is called a **bound variable**. A variable not yet bound by any quantifier is called a **free variable**. In \(\forall x(P(x)\land Q(y))\), \(x\) is a bound variable, while \(y\) is a free variable. A formula with no remaining free variables is a closed sentence and can be evaluated in a given interpretation.

The rules in this lesson assume that the domain and the meanings of predicates have been specified. In classical predicate logic, the domain is conventionally assumed to be non-empty; if a formal system allows an empty domain, that convention must be stated explicitly, because any step requiring a witness demands that the domain contain an element. When using a constant or a witness, we also assume that symbol denotes a valid element of the domain.

## 2. Four fundamental inference rules

The following table summarizes the inference direction of the four rules. \(c\) is a constant denoting an object in the domain; when a rule requires an arbitrary object or a fresh constant, that condition must be checked separately.

| Rule | Inference form | Meaning |
|---|---|---|
| Universal instantiation (UI) | \(\forall x\,P(x)\Rightarrow P(c)\) | From what holds for every object, infer what holds for a specific object in the domain. |
| Universal generalization (UG) | \(P(c)\Rightarrow\forall x\,P(x)\) when \(c\) is arbitrary | From an arbitrary representative object, infer what holds for every object. |
| Existential generalization (EG) | \(P(c)\Rightarrow\exists x\,P(x)\) | From a specific case, infer there is at least one satisfying case. |
| Existential instantiation (EI/EE) | \(\exists x\,P(x)\) permits considering \(P(c)\) with a fresh \(c\) in a subproof | Temporarily name an unknown witness in order to reason; the final conclusion must not depend on the witness name. |

The symbol \(\Rightarrow\) in the table expresses the permitted inference direction according to the rule and accompanying conditions. It does not mean that every way of omitting the conditions is valid.

## 3. Universal instantiation: from every object to one object

**Universal instantiation** (UI), also called universal quantifier elimination, allows replacing the bound variable with a specific object in the domain:

\[
\frac{\forall x\,P(x)}{P(c)}\quad (c\in D).
\]

If we know every employee has an account, we can conclude that a specific employee, say An, has an account:

\[
\forall x\,(Employee(x)\rightarrow HasAccount(x))
\]

\[
Employee(An)
\]

\[
\therefore HasAccount(An).
\]

The argument consists of two steps:

1. Apply UI to the universal proposition to obtain \(Employee(An)\rightarrow HasAccount(An)\).
2. Combine with \(Employee(An)\) via modus ponens to deduce \(HasAccount(An)\).

Conditions for using UI:

- The substituted object must belong to the domain under consideration and the substituting expression must have the right object type/sort for the variable.
- Only replace free occurrences of the variable within the scope of the corresponding quantifier; do not alter variables bound by an inner nested quantifier.
- The substitution must avoid **variable capture**. If the substituting expression contains a free variable with the same name as a variable bound by an inner quantifier, the bound variable must be renamed first.

For example, from \(\forall x\,Likes(x,Tea)\) one can deduce \(Likes(Mai,Tea)\) if \(Mai\) is an object in the domain of people. One cannot use UI to substitute \(x\) with a value outside the defined domain.

## 4. Universal generalization: from an arbitrary object to every object

**Universal generalization** (UG), also called universal quantifier introduction, allows concluding \(\forall x\,P(x)\) after proving \(P(c)\) for an object \(c\) chosen **arbitrarily**:

\[
\frac{P(c)}{\forall x\,P(x)}\quad
\text{if }c\text{ is an arbitrary object.}
\]

The word "arbitrary" is the core condition. We do not pick \(c\) because we know beforehand it has the property to be proved; we pick a representative element without assuming anything special about it, and then prove the result based solely on valid general assumptions.

### Example of proving a universal proposition

Given the domain of integers, we need to prove:

\[
\forall n\in\mathbb{Z},\quad n+0=n.
\]

Let \(n\) be an arbitrary integer. By the identity property of integer addition, \(n+0=n\). Since \(n\) was not chosen for any special property, the conclusion holds for all integers:

\[
\therefore \forall n\in\mathbb{Z},\quad n+0=n.
\]

### When is universal generalization not allowed?

Suppose the domain is all people in a class and we know \(Student(Lan)\). We cannot deduce \(\forall x\,Student(x)\), because Lan is a specific object named in the premise, not an arbitrary representative for everyone in the domain.

In natural deduction systems, one condition is often stated as follows: the representative variable/constant \(c\) must not occur free in any undischarged assumption on which the universal conclusion will depend. If proving \(P(c)\) relies on a specific assumption \(R(c)\), we cannot yet conclude \(\forall x\,P(x)\).

For example, from the assumption \(Prime(c)\) and a deduction yielding \(c>1\), one cannot conclude that every integer is greater than 1. The result was only proved for an object constrained by a specific assumption.

## 5. Existential generalization: from one case to existence

**Existential generalization** (EG), also called existential quantifier introduction, allows deducing from a specific object satisfying a predicate that there exists at least one object satisfying that predicate:

\[
\frac{P(c)}{\exists x\,P(x)}\quad (c\in D).
\]

For example, if \(Admin(An)\) is known, we can conclude:

\[
\exists x\,Admin(x).
\]

We do not need to know who else is an administrator; just one case is enough to prove existence. This rule does not require \(c\) to be arbitrary. \(c\) can be a concrete object as long as it belongs to the domain and the premise \(P(c)\) has been proved.

Existential generalization also applies to compound propositions. If \(Employee(An)\land Certified(An)\) is known, we can deduce:

\[
\exists x\,(Employee(x)\land Certified(x)).
\]

Note that the predicate in the conclusion must preserve the exact property that was proved. From \(Employee(An)\) one only deduces \(\exists x\,Employee(x)\); one cannot add the condition \(HasAccount(x)\) without evidence.

## 6. Existential instantiation and how to use witnesses

**Existential instantiation** (EI) is often used in a proof as a step introducing a fresh **witness**. From \(\exists x\,P(x)\), we know at least one object satisfies \(P\), though we do not yet know which object it is. We introduce a new symbol, say \(c\), to represent that witness and temporarily consider \(P(c)\).

This does not permit picking an already known constant such as \(An\) and asserting \(P(An)\). The witness \(c\) must be a fresh symbol, carrying no prior specific information, and must not appear in the final conclusion in a way that makes the conclusion depend on its identity.

In natural deduction systems, the rule is usually stated more precisely in the form of **existential quantifier elimination** (Existential Elimination, EE):

1. Have a premise \(\exists x\,P(x)\).
2. Open a subproof, assuming \(P(c)\) where \(c\) is a fresh constant.
3. From this assumption and the remaining premises, deduce a conclusion \(Q\).
4. The conclusion \(Q\) must not contain \(c\) free. Aside from the temporary assumption \(P(c)\) inside the subproof, \(c\) must also not occur free in any assumption still active outside the subproof.
5. Close the subproof and conclude \(Q\) from the existential premise together with the active outer assumptions.

One can picture the witness as a temporarily named object for analysis. Once the proof finishes, that temporary name must be dropped from the conclusion. This rule prevents turning information that "someone" has a property into the false claim that "a specific known person" has that property.

### Example using a witness

Suppose we know:

\[
\exists x\,(Employee(x)\land HasAccount(x))
\]

and:

\[
\forall x\,(HasAccount(x)\rightarrow CanUsePortal(x)).
\]

We want to conclude \(\exists x\,CanUsePortal(x)\). Proof:

1. From the existential premise, take a fresh constant \(c\) in a subproof and assume \(Employee(c)\land HasAccount(c)\).
2. Conjunction elimination gives \(HasAccount(c)\).
3. Universally instantiate the second premise to obtain \(HasAccount(c)\rightarrow CanUsePortal(c)\).
4. Use modus ponens to deduce \(CanUsePortal(c)\).
5. Use existential generalization to deduce \(\exists x\,CanUsePortal(x)\).
6. The final conclusion does not contain \(c\), so the subproof can be closed and the existential conclusion retained.

What we proved is that at least one person can use the portal. We neither identified who that person is nor concluded that every employee can use the portal.

## 7. Combining quantifiers with implication

Many statements in computer science have the form of a rule: if an object satisfies an input condition, then it also satisfies another property. The common form is:

\[
\forall x\,(P(x)\rightarrow Q(x)).
\]

It states that for every object in the domain, if \(P\) is true then \(Q\) is also true. From this rule and a specific case \(P(c)\), we deduce \(Q(c)\) via UI and modus ponens.

### Inference from a specific object

Given the premises:

\[
\forall x\,(ValidInput(x)\rightarrow Accepted(x)),
\]

\[
ValidInput(request_17).
\]

Deduce:

\[
Accepted(request_17).
\]

This is a common inference pattern when proving that a specific input satisfies a condition guaranteed by the system.

### Inference from an existential case

If we know there is at least one object satisfying \(P\), and every object satisfying \(P\) satisfies \(Q\), we can deduce there is at least one object satisfying \(Q\):

\[
\forall x(P(x)\rightarrow Q(x)),\quad \exists x\,P(x)
\]

\[
\therefore \exists x\,Q(x).
\]

We take a fresh witness from the existential premise, apply the universal rule to that witness, deduce \(Q\), and reintroduce the existential quantifier. This pattern is useful in proving the existence of a result after knowing a suitable input object exists.

### Deducing a universal proposition from two rules

Given:

\[
\forall x(P(x)\rightarrow Q(x)),\qquad
\forall x(Q(x)\rightarrow R(x)).
\]

We can prove:

\[
\forall x(P(x)\rightarrow R(x)).
\]

Take an arbitrary \(c\) in the domain. From the two premises via UI, we have \(P(c)\rightarrow Q(c)\) and \(Q(c)\rightarrow R(c)\). Assume \(P(c)\), apply modus ponens twice to deduce \(R(c)\). Discharge the conditional assumption to get \(P(c)\rightarrow R(c)\). Since \(c\) is arbitrary and does not depend on any specific assumption, use UG to conclude the universal formula.

## 8. Negating quantifiers

Negating a quantified statement requires flipping the quantifier and negating the inner predicate:

\[
\neg\forall x\,P(x)\equiv\exists x\,\neg P(x),
\]

\[
\neg\exists x\,P(x)\equiv\forall x\,\neg P(x).
\]

These two equivalences are extensions of De Morgan's laws for quantifiers.

- "Not every element has property \(P\)" means at least one element does not have property \(P\).
- "There does not exist an element with property \(P\)" means every element does not have property \(P\).

For example, the negation of "every request is valid" is "at least one request is invalid", not "every request is invalid".

If the domain is the set of integers, the statement "every integer is greater than 0" has the negation:

\[
\exists n\in\mathbb{Z},\quad n\leq 0.
\]

The statement "there is a negative integer" has the negation:

\[
\forall n\in\mathbb{Z},\quad n\geq 0.
\]

To negate a formula with multiple quantifiers, go from outside to inside, flipping each quantifier and negating the body:

\[
\neg\forall x\exists y\,R(x,y)
\equiv \exists x\forall y\,\neg R(x,y).
\]

Keep the quantifier order unchanged after flipping. Saying "for all \(x\), there exists \(y\)" differs from "there exists a \(y\) usable for all \(x\)".

## 9. Quantifier scope and quantifier order

The order of quantifiers can alter the meaning of a statement.

\[
\forall x\exists y\,R(x,y)
\]

means that for each \(x\), a suitable \(y\) can be found; the value of \(y\) can differ depending on \(x\).

Meanwhile:

\[
\exists y\forall x\,R(x,y)
\]

means there is a fixed object \(y\) such that the relation holds for all \(x\).

For example, over the integers, the statement \(\forall x\exists y(y>x)\) is true: for each integer \(x\), choose \(y=x+1\). However, \(\exists y\forall x(y>x)\) is false: there is no fixed integer greater than every integer.

When applying UI or UG in a formula with multiple quantifiers, one must track the scope of each variable. Only substitute the variable bound by the outermost quantifier according to its exact scope; do not accidentally replace a variable of the same name inside a nested quantifier.

## 10. Common invalid inferences

| Inference | Assessment | Reason |
|---|---|---|
| \(\forall x\,P(x)\Rightarrow P(c)\) with \(c\) in the domain | Valid | This is universal instantiation. |
| \(P(c)\Rightarrow\forall x\,P(x)\) with \(c\) a specific object | Invalid in general | One case does not prove all cases. Only use UG when \(c\) is arbitrary and meets the assumption conditions. |
| \(P(c)\Rightarrow\exists x\,P(x)\) with \(c\) in the domain | Valid | One concrete witness suffices to prove existence. |
| \(\exists x\,P(x)\Rightarrow P(c)\) with \(c\) already known | Invalid in general | The witness could be an object different from \(c\). Only a fresh symbol may be used in a subproof under existential instantiation. |
| \(\exists x(P(x)\land Q(x))\Rightarrow\exists x\,P(x)\land\exists x\,Q(x)\) | Valid | The same witness satisfies both properties so each existential proposition is true. |
| \(\exists x\,P(x)\land\exists x\,Q(x)\Rightarrow\exists x(P(x)\land Q(x))\) | Invalid in general | The two existential propositions may have two different witnesses. |
| \(\neg\forall x\,P(x)\equiv\forall x\neg P(x)\) | Not equivalent | Negating universal must switch to existential: \(\exists x\neg P(x)\). |

### Counterexample for the error of merging two quantifiers

Consider the domain \(D=\{1,2\}\) and predicate \(P(x)\) true when \(x=1\), while \(Q(x)\) is true when \(x=2\). Then:

\[
\exists x\,P(x)\land\exists x\,Q(x)
\]

is true: \(1\) is a witness for \(P\) and \(2\) is a witness for \(Q\). However:

\[
\exists x(P(x)\land Q(x))
\]

is false because no element equals both 1 and 2. This counterexample shows why one must track whether existential propositions share the same witness.

## 11. Procedure for checking an inference

When evaluating an argument with quantifiers, proceed step by step:

1. **Identify the domain.** Specify which objects are under consideration, whether the domain is non-empty by convention, and which objects constants refer to.
2. **Identify predicates and variable scope.** Mark free variables, bound variables, and the quantifier governing each variable.
3. **Identify the needed rule.** Distinguish UI, UG, EG, and EI/EE; choose the right inference direction.
4. **Check specific conditions.** For UI/EG, the substituted object must belong to the domain. For UG, the object must be arbitrary. For EI/EE, the witness must be fresh and must not leak into the final conclusion.
5. **Combine propositional rules.** Use modus ponens, conjunction elimination, disjunction introduction, or other rules after instantiating quantifiers appropriately.
6. **Try finding a counterexample.** If doubting an inference step, build a small domain and assign properties so the premises are true yet the conclusion is false. Such a counterexample suffices to refute the validity of that inference form.

### Comprehensive example

Given the domain of all accounts in a system and the premises:

\[
\forall x(Verified(x)\rightarrow Active(x)),
\]

\[
\exists x\,Verified(x).
\]

We need to prove \(\exists x\,Active(x)\).

- From the existential premise, open a subproof with a fresh witness \(c\) and assume \(Verified(c)\).
- From the universal premise, use UI to obtain \(Verified(c)\rightarrow Active(c)\).
- Use modus ponens to deduce \(Active(c)\).
- Use EG to deduce \(\exists x\,Active(x)\).
- The witness \(c\) does not appear in the final conclusion, so close the subproof.

This argument is valid because the universal rule applies to the witness, and the existential rule ensures there is at least one account satisfying property \(Active\).

## 12. Connections to proofs and computer science

Quantifier inference rules appear in many computer science tasks:

- **Requirements specification:** \(\forall x(Request(x)\rightarrow Authenticated(x))\) describes a condition applying to every request in the domain.
- **Data validation:** \(\exists x\,Invalid(x)\) expresses that there is at least one invalid data element.
- **Correctness proofs:** from a universal rule and facts about a specific input, we deduce properties of a specific output or state.
- **Existence proofs:** using a witness to show at least one solution, state, or element meets a condition.
- **Refuting specifications:** negating a universal claim by finding an existential counterexample.

In algorithm proofs, the proposition "for every valid input, the algorithm returns the correct result" has a universal form. To disprove it, only one valid input on which the algorithm fails is needed. Conversely, a few successful runs are not enough to prove a universal proposition; a general argument for an arbitrary input is required.

## 13. Self-check

**Question 1.** From \(\forall x(P(x)\rightarrow Q(x))\) and \(P(a)\), what can be deduced?

**Hint:** Use UI to get \(P(a)\rightarrow Q(a)\), then modus ponens to deduce \(Q(a)\).

**Question 2.** From \(P(a)\) can \(\exists x\,P(x)\) be deduced? What is the condition?

**Hint:** Yes, if \(a\) denotes an element in the domain and \(P(a)\) has been proved. This is existential generalization.

**Question 3.** From \(\exists x\,P(x)\) can \(P(a)\) be concluded for a previously known constant \(a\)?

**Hint:** No. The witness could be a different object. In a subproof, a fresh constant must be used to represent the unknown witness.

**Question 4.** Why can \(\forall x\,P(x)\) not always be deduced from \(P(a)\)?

**Hint:** \(a\) might be an object chosen for a specific property. Universal generalization is only allowed when proved for an arbitrary object without relying on specific assumptions about that object.

**Question 5.** What is the negation of \(\forall x\exists yR(x,y)\)?

**Hint:** Flip each quantifier and negate the predicate: \(\exists x\forall y\neg R(x,y)\).

**Question 6.** From \(\exists x\,P(x)\) and \(\forall x(P(x)\rightarrow Q(x))\), can \(\exists x\,Q(x)\) be deduced?

**Hint:** Yes. Use a fresh witness for the existential proposition, UI for the universal rule, modus ponens to get \(Q\) of the witness, then EG to reintroduce the existential quantifier.

## 14. Conclusion

Quantifier inference rules allow moving between statements about all objects and statements about a specific object, as well as between a known instance and an assertion that at least one instance exists. Universal instantiation and existential generalization are usually straightforward to apply; universal generalization and existential instantiation require strict control over the arbitrariness of the object and the freshness of the witness.

When reasoning, always specify the domain, track variable scope, handle witnesses properly, and check undischarged assumptions. These conditions ensure an inference truly preserves the truth of premises to the conclusion, thereby supporting specification, analysis, and algorithm proofs.
