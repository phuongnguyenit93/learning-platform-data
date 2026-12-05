# Truth in a model vs. universal validity

A statement in predicate logic can be true in one specific model yet false in another model. That is not a contradiction: each model specifies a domain of objects and an interpretation of the symbols, so the same formula can receive different truth values when the domain or interpretation changes.

**Truth in a model** answers the question: "Is this formula true under the interpretation being considered?". **Universal validity** (validity) answers a stronger question: "Is this formula true in every model compatible with the logical language?". Distinguishing these two concepts is essential for reading proofs, evaluating specifications, and reasoning about program correctness.

This lesson belongs to the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. After this lesson, learners can:

- Explain that a model in predicate logic consists of a domain of objects and an interpretation of symbols.
- Determine when a sentence is true in a specific model.
- Distinguish truth in a model, satisfiability, and universal validity.
- Use a countermodel to refute universal validity.
- Relate model semantics to data, specifications, and software testing.

## 1. Models in predicate logic

Predicate logic expresses properties and relations among objects. To know whether a formula is true or false, we must specify which objects and relations the symbols in the formula refer to. Such a complete interpretation is called a **model**.

A model \(M\) usually consists of:

1. **Domain of objects** \(D_M\): the set of objects that variables can take.
2. **Constant interpretation**: each constant symbol represents an object in the domain.
3. **Function interpretation**: each function symbol represents a function on the domain, with a specified number of arguments.
4. **Predicate interpretation**: each predicate symbol represents a property or relation on the domain.

In classical first-order predicate logic, the domain is usually assumed to be non-empty. A unary predicate is interpreted as a subset of the domain; a binary predicate is interpreted as a set of pairs of objects; more generally, an \(n\)-ary predicate is interpreted as a subset relation of \(D_M^n\).

### 1.1. Examples of domains and interpretations

Consider a language with two predicates:

- \(Student(x)\): "\(x\) is a student".
- \(HasID(x)\): "\(x\) has a student ID".

We construct model \(M_1\):

\[
\begin{aligned}
D_{M_1}&=\{An,Binh\},\\
Student^{M_1}&=\{An,Binh\},\\
HasID^{M_1}&=\{An,Binh\}.
\end{aligned}
\]

In this model, both An and Binh are students and both have IDs.

We can also construct model \(M_2\) with the same domain and the same interpretation for \(Student\), but a different interpretation for \(HasID\):

\[
\begin{aligned}
D_{M_2}&=\{An,Binh\},\\
Student^{M_2}&=\{An,Binh\},\\
HasID^{M_2}&=\{An\}.
\end{aligned}
\]

In \(M_2\), An has an ID but Binh does not. The two models differ in the interpretation of predicate \(HasID\), even though the domain of objects is identical.

A formula can only be evaluated unambiguously after the domain and the required symbols have been interpreted. The same symbol \(Student\) can carry different meanings in two different models; one cannot infer a truth value just by looking at the symbol name.

### 1.2. Variable interpretation and formulas with free variables

A model provides a domain of objects, but for a formula that still has free variables, we also need a **variable assignment** \(s\). This assignment specifies which element in the domain each variable receives.

The notation:

\[
M,s\models \varphi
\]

is read as "formula \(\varphi\) is true in model \(M\) under variable assignment \(s\)".

For example, in model \(M_2\), the formula \(HasID(x)\) yields results depending on the value of \(x\):

- If \(s(x)=An\), then \(M_2,s\models HasID(x)\).
- If \(s(x)=Binh\), then \(M_2,s\not\models HasID(x)\).

Thus, a formula with free variables does not yet have a truth value independent of the assignment. To evaluate it, one must know both the model and the values of the free variables.

A **sentence** is a formula with no free variables. For a sentence \(\varphi\), its truth value in a model does not depend on the variable assignment. In that case, we can write concisely:

\[
M\models\varphi.
\]

This notation means model \(M\) satisfies sentence \(\varphi\), or sentence \(\varphi\) is true in \(M\).

## 2. Quantifiers interpreted in a model

Quantifiers tell us how many objects in the domain a property applies to.

- \(\forall x\,P(x)\): \(P\) is true for every object in the domain.
- \(\exists x\,P(x)\): there is at least one object in the domain that makes \(P\) true.

The semantics of quantifiers is determined by varying the value of the variable across the domain:

\[
M,s\models\forall x\,\varphi
\]

if and only if for every \(d\in D_M\), the formula \(\varphi\) is true in model \(M\) under assignment \(s[x\mapsto d]\).

Similarly:

\[
M,s\models\exists x\,\varphi
\]

if and only if there exists at least one \(d\in D_M\) such that \(\varphi\) is true under assignment \(s[x\mapsto d]\).

Where \(s[x\mapsto d]\) is the assignment identical to \(s\), except that variable \(x\) is assigned \(d\).

### 2.1. Evaluating quantifiers in a concrete model

In model \(M_1\) above, consider the sentence:

\[
\forall x\,(Student(x)\to HasID(x)).
\]

This sentence says that every student has an ID. In \(M_1\):

- An is a student and has an ID.
- Binh is a student and has an ID.

Because every object that is a student has an ID, we have:

\[
M_1\models\forall x\,(Student(x)\to HasID(x)).
\]

In model \(M_2\), Binh is a student yet does not have an ID. When choosing \(x=Binh\), the implication becomes:

\[
Student(Binh)\to HasID(Binh)=T\to F=F.
\]

Because there exists an object making the inner formula false, the universally quantified sentence is false in this model:

\[
M_2\not\models\forall x\,(Student(x)\to HasID(x)).
\]

The same sentence is true in \(M_1\) yet false in \(M_2\). Truth value changes according to the interpretation of the model.

### 2.2. Example with a numerical domain

Consider the predicate \(Even(x)\): "\(x\) is even", and the sentence:

\[
\forall x\,Even(x).
\]

Consider two models:

| Component | Model \(M_3\) | Model \(M_4\) |
|---|---|---|
| Domain \(D\) | \(\{2,4,6\}\) | \(\{1,2,3\}\) |
| Interpretation of \(Even\) | \(\{2,4,6\}\) | \(\{2\}\) |
| Value of \(\forall x\,Even(x)\) | True | False |

In \(M_3\), every element of the domain belongs to set \(Even\), so the sentence is true. In \(M_4\), 1 and 3 do not belong to set \(Even\), so the sentence is false.

One cannot conclude that \(\forall x\,Even(x)\) is universally valid simply because it is true in \(M_3\). To conclude universal validity, every valid model must be considered, including \(M_4\).

## 3. Truth in a model and universal validity

These two concepts have different verification scopes.

### 3.1. Truth in a model

A sentence \(\varphi\) is true in model \(M\) when that model satisfies the sentence:

\[
M\models\varphi.
\]

This result depends on:

- The chosen domain of objects.
- The interpretation of constant, function, and predicate symbols.
- The assumptions used to construct the model.

When any of the above components changes, the sentence can take a different truth value.

For example, in model \(M_1\), every student has an ID; in \(M_2\), there is a student without an ID. The sentence \(\forall x(Student(x)\to HasID(x))\) is true in the first model and false in the second model.

### 3.2. Universal validity

A sentence \(\varphi\) is **universally valid** or **logically valid** if it is true in every model compatible with the language:

\[
\models\varphi
\quad\Longleftrightarrow\quad
\text{for every model }M,\ M\models\varphi.
\]

The notation \(\models\varphi\) does not specify a concrete model. It asserts that the sentence holds in all models under the chosen semantics.

For formulas with free variables, validity requires the formula to be true in every model and under every variable assignment. For sentences without free variables, one simply states that the sentence is true in every model.

For example, consider the formula:

\[
\forall x\,P(x)\to P(c),
\]

where \(c\) is a constant symbol. This formula is true in every model:

- If \(\forall x\,P(x)\) is false, the implication has a false antecedent, so the formula is true.
- If \(\forall x\,P(x)\) is true, \(P\) is true for every element of the domain. Because \(c\) is interpreted as an element in the domain, \(P(c)\) is true.

Therefore:

\[
\models \forall x\,P(x)\to P(c).
\]

This is universal validity because the argument does not depend on a concrete domain or on the interpretations of \(P\) and \(c\).

### 3.3. A countermodel disproves universal validity

If a model \(M\) is found such that:

\[
M\not\models\varphi,
\]

then one can immediately conclude:

\[
\not\models\varphi.
\]

A model that makes the sentence false is called a **countermodel**.

For instance, the sentence:

\[
\forall x\,(Student(x)\to HasID(x))
\]

is false in \(M_2\), so \(M_2\) is a countermodel to the claim that this sentence is universally valid.

To refute a claim of being "true in every model", only one non-satisfying model is needed. Conversely, checking that a sentence is true in a few models is not enough to prove it universally valid.

## 4. Satisfiability, unsatisfiability, and universal validity

Besides truth in a model and universal validity, predicate logic uses two other key concepts: **satisfiability** and **unsatisfiability**.

### 4.1. Satisfiability

A sentence \(\varphi\) is **satisfiable** if there exists at least one model that makes the sentence true:

\[
\exists M:\ M\models\varphi.
\]

For example:

\[
\exists x\,Student(x)
\]

is satisfiable because there is a model containing at least one student. If the domain is \(\{An,Binh\}\) and the interpretation is \(Student=\{An\}\), the sentence is true.

Satisfiability does not mean true in every model. It only requires at least one satisfying model.

### 4.2. Unsatisfiability

A sentence is **unsatisfiable** if no model makes the sentence true:

\[
\text{there does not exist }M\text{ such that }M\models\varphi.
\]

For example:

\[
\exists x\,(P(x)\land\neg P(x))
\]

is unsatisfiable in classical logic. No object can both satisfy \(P\) and not satisfy \(P\) in the same model.

### 4.3. Relationships among the concepts

| Concept | Semantic condition | Interpretation |
|---|---|---|
| True in model \(M\) | \(M\models\varphi\) | True in the model under consideration |
| Satisfiable | There exists at least one \(M\) such that \(M\models\varphi\) | True in one or more models |
| Universally valid | Every \(M\) satisfies \(\varphi\) | True in all models |
| Unsatisfiable | No \(M\) satisfies \(\varphi\) | False in every model |

A universally valid sentence is always satisfiable (under first-order semantics with non-empty domains), yet a satisfiable sentence is not necessarily universally valid. An unsatisfiable sentence cannot be true in any model.

For example, \(\exists x\,P(x)\) is satisfiable but not universally valid: there are models interpreting \(P\) as a non-empty set, and there are also models interpreting \(P\) as the empty set.

A sentence that is satisfiable but not universally valid is often called a **contingent sentence**: it is true in at least one model and false in at least one model.

## 5. Distinguishing the scope of statements

When reading a formula, pay attention to whether the statement speaks about a given model or all possible models.

| Phrasing | Scope | Evidence needed |
|---|---|---|
| "Sentence \(\varphi\) is true in \(M\)" | A specific model | Evaluate \(\varphi\) under the interpretation of \(M\) |
| "There is a model where \(\varphi\) is true" | At least one model | Exhibit a satisfying model |
| "Sentence \(\varphi\) is true in every model" | All models | Give a general semantic proof |
| "Sentence \(\varphi\) is false in every model" | All models | Prove no satisfying model exists |
| "\(\varphi\) is not universally valid" | At least one countermodel exists | Exhibit a model making \(\varphi\) false |

In particular, avoid jumping from "observed to be true" to "always true". The two sentences have different quantifier scopes:

- "The property holds for every record in the current database" speaks about one concrete data state.
- "The property holds for every valid database" speaks about the entire class of models satisfying validity conditions.

The second sentence is considerably stronger and requires a general proof.

## 6. Truth relative to a set of assumptions

In many problems, we do not require a formula to be true in every possible model. We only care about models satisfying a set of assumptions or axioms \(T\).

A model \(M\) is a **model of \(T\)** if every sentence in \(T\) is true in \(M\). Notation:

\[
M\models T.
\]

A formula \(\varphi\) is a **semantic consequence** (entailment) of \(T\) if every model satisfying \(T\) also satisfies \(\varphi\):

\[
T\models\varphi
\quad\Longleftrightarrow\quad
\forall M,\ (M\models T\Rightarrow M\models\varphi).
\]

This is truth relative to a set of assumptions. It differs from absolute universal validity:

- \(\models\varphi\): \(\varphi\) is true in every model.
- \(T\models\varphi\): \(\varphi\) is true in every model satisfying the assumptions \(T\).

For example, set:

\[
T=\{\forall x\,(Student(x)\to HasID(x))\}.
\]

If model \(M\) satisfies \(T\), we can deduce:

\[
M\models\forall x\,(Student(x)\to HasID(x)).
\]

However, this sentence is not universally valid across all unconstrained models. Model \(M_2\) in the earlier section is a countermodel when assumption \(T\) is not imposed.

In practice, the set of assumptions can represent business rules, data constraints, or preconditions of an algorithm. When a conclusion depends on those assumptions, state them explicitly instead of presenting the conclusion as an unconditional truth.

## 7. Applications in computer science

Distinguishing truth in a model from universal validity helps pinpoint the exact scope over which a software property is guaranteed.

### 7.1. Databases and integrity constraints

Suppose an order management system has predicates:

- \(Order(x)\): \(x\) is an order.
- \(HasCustomer(x)\): order \(x\) has a valid customer.

Business rule:

\[
\forall x\,(Order(x)\to HasCustomer(x)).
\]

In a concrete database state, the sentence is true if every order record references a valid customer.

If the current database has 100 orders and all 100 are valid, we have only confirmed the sentence is true in the model representing the current data state. A subsequent data entry could create an order missing a customer, making the sentence false in the new model.

If the system has constraints enforcing this rule in every valid state, we can treat it as an assumption of the allowed class of models. Then the property holds in every model satisfying the constraint.

### 7.2. Testing and property verification

A test suite running on concrete inputs produces a set of observed states or models. If the property holds in all executed cases, we have empirical evidence for those cases.

However, this differs from proving that the property holds for every valid input:

- **Testing:** checking a finite set of concrete cases.
- **Counterexample:** a concrete case making the property false.
- **General proof:** reasoning over the entire input domain under specified assumptions.

For example, testing a sorting function on sample arrays can confirm the results for those arrays. To prove the sorting function is correct for every array in the input domain, one must argue that the output is always a permutation of the input and always in non-decreasing order.

### 7.3. Algorithm specification

Suppose the specification of a search algorithm is:

\[
\forall A,x,\ (Sorted(A)\land x\in A)\to Found(Search(A,x)).
\]

This sentence asserts that for every sorted array \(A\) and every value \(x\) in the array, the search algorithm returns found.

If we only inspect one concrete array, we are checking the sentence in a concrete model or state. To confirm the specification holds universally, we need a proof for all arrays and values satisfying the input condition. If a sorted array and an element in the array are found where the algorithm returns "not found", that is a counterexample to the specification.

### 7.4. System modeling and assumptions

In system design, models often simplify reality. A network model may contain only certain nodes and edges; a user model may describe only roles and permissions; an algorithm model may ignore execution time or hardware faults.

A conclusion true in the model is not automatically true in the real system if the model omitted factors affecting the conclusion. One should explicitly state:

- What the domain of objects consists of.
- How predicates and relations are interpreted.
- Which assumptions are applied.
- Whether the conclusion holds in one model, in every model satisfying assumptions, or in every model in general.

This way of presenting lets readers evaluate the scope and limitations of the conclusion.

## 8. Process for checking a logical claim

When faced with the question "is this formula true?", determine the scope before evaluating:

1. **Identify the formula:** does the formula have free variables or is it a complete sentence?
2. **Identify the model:** what are the domain of objects and the interpretation of the symbols?
3. **Evaluate in the model:** if asking only about one model, compute the truth value under that interpretation.
4. **Determine the general scope:** does the question ask for the existence of a model, all models, or all models satisfying a set of assumptions?
5. **Search for a countermodel:** if disproving universal validity is needed, construct a model that makes the sentence false.
6. **State assumptions clearly:** if the conclusion holds only within a constrained class of models, record the corresponding set of assumptions.
7. **State the conclusion with the right scope:** do not overgeneralize a result from one model into a conclusion for all models.

For example, when checking the sentence \(\forall x\,P(x)\), ask:

- What is the domain under consideration?
- Which subset of the domain is \(P\) interpreted as?
- Does every element in the domain belong to that subset?
- If claiming universal validity, is there any other model that makes the sentence false?

## 9. Common misconceptions

**Equating truth in a model with universal validity.** A sentence true in one model is not necessarily true in other models. Distinguish \(M\models\varphi\) from \(\models\varphi\).

**Assuming a countermodel must have a different domain.** Merely changing the interpretation of a predicate or constant can already change the truth value. Two models can use the same domain yet yield different results.

**Overlooking variable assignments for open formulas.** A formula with free variables must be evaluated under a variable assignment. Only a sentence with no free variables has a truth value independent of the assignment.

**Confusing satisfiability with universal validity.** Satisfiability only requires at least one model making the sentence true. Universal validity requires every model to make the sentence true.

**Treating a passing test suite as a general proof.** Test cases are concrete states. To conclude about all inputs or all valid states, a proof or a verification method covering the entire domain is required.

**Ignoring model assumptions.** A conclusion may be true in every model satisfying a set of assumptions \(T\), yet false in unconstrained models. State the scope of \(T\models\varphi\) clearly.

## 10. Self-check exercises

**Exercise 1 — Truth in a model.** Given domain \(D=\{1,2,3,4\}\), predicate \(Even(x)\) is interpreted as the set \(\{2,4\}\). Is the sentence \(\forall x\,Even(x)\) true or false in this model? Why?

**Exercise 2 — Changing the model.** Keeping domain \(D=\{1,2,3,4\}\), interpret \(Even(x)\) as the set \(\{1,2,3,4\}\). How does the value of \(\forall x\,Even(x)\) change?

**Exercise 3 — Countermodel.** Someone claims \(\forall x(Student(x)\to HasID(x))\) is true in every model. Construct a model with a two-element domain to refute this claim.

**Exercise 4 — Universal validity.** Explain why the formula \(\forall x\,P(x)\to P(c)\), where \(c\) is a constant symbol, is true in every model.

**Exercise 5 — Satisfiability and universal validity.** Consider the sentence \(\exists x\,P(x)\). Provide one model making it true and one model making it false. From this, determine whether the sentence is satisfiable and whether it is universally valid.

**Exercise 6 — Consequence under assumptions.** Given the set of assumptions \(T=\{\forall x\,(Student(x)\to HasID(x))\}\). Is the sentence \(\forall x\,(Student(x)\to HasID(x))\) a semantic consequence of \(T\)? Explain.

**Exercise 7 — Software application.** A test suite confirms a sorting function is correct on 50 selected arrays. Can we conclude the function is correct for every input array? What additional kind of evidence is needed to reach a general conclusion?

**Suggested answers:**

1. False. Elements 1 and 3 do not belong to the interpreted set of \(Even\), so not every element is even.
2. True. Under the new interpretation, every element of the domain belongs to \(Even\).
3. Choose domain \(D=\{An,Binh\}\), \(Student^M=\{An,Binh\}\), \(HasID^M=\{An\}\). For \(x=Binh\), the implication is false; hence the universal sentence is false in this model.
4. If the antecedent \(\forall x\,P(x)\) is false, then the implication is true. If the antecedent is true, then \(P\) holds for every element in the domain, including the element interpreted by \(c\). Therefore the consequent \(P(c)\) is true.
5. Choose domain \(\{a,b\}\). If \(P^M=\{a\}\), the sentence is true; if \(P^M=\varnothing\), the sentence is false. The sentence is satisfiable but not universally valid.
6. Yes. By definition of semantic consequence, every model satisfying \(T\) satisfies the very sentence included in \(T\).
7. No. 50 cases only provide evidence for the tested inputs. To reach a general conclusion, one needs to prove the algorithm is correct for every array in the input domain, or use a verification method guaranteed to cover that domain.

## 11. Learning takeaway

Truth in a model and universal validity differ in their scope of evaluation. \(M\models\varphi\) tells us sentence \(\varphi\) is true under a concrete domain and interpretation; \(\models\varphi\) asserts the sentence is true in every model compatible with the language. Finding just one model that makes the sentence false suffices to disprove universal validity.

Satisfiability only requires the existence of one model making the sentence true, whereas unsatisfiability means no model makes the sentence true. When a conclusion depends on assumptions, the notation \(T\models\varphi\) expresses that every model satisfying \(T\) satisfies \(\varphi\).

In computer science, distinguishing these scopes helps avoid overgeneralizing test results, state data constraints accurately, and prove algorithm properties. A reliable conclusion must clearly state the model, domain of objects, interpretation, and assumptions underlying that conclusion.
