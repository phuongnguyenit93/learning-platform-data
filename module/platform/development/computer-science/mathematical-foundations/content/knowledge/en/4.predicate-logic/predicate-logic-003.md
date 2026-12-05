# Universal and existential quantifiers

In mathematics and computer science, we often need to express statements about many objects: "every element in the list is valid", "at least one user is an administrator", or "every node in the network has a path to the destination node". Propositional logic only treats each statement as a true or false block. **Predicate logic** goes deeper by describing properties of individual objects and using quantifiers to state how many objects those properties hold for.

The two basic quantifiers are the **universal quantifier** and the **existential quantifier**. They help turn natural sentences into precise logical expressions, clarifying variable scope, object conditions, and how to prove a statement. This is the foundation for modeling data, specifying algorithms, and reasoning about correctness in computer science.

## 1. From propositions to predicates

### 1.1. Propositions and predicates

A proposition is a statement with a definite truth value: true or false. For example, "7 is a prime number" is a true proposition.

A predicate is an expression describing a property or relation that contains variables. A predicate itself may not yet be a proposition until we assign values to the variables or quantify those variables.

For example, consider the predicate:

\[
P(x): x \text{ is even}.
\]

- \(P(4)\) is a true proposition.
- \(P(7)\) is a false proposition.
- \(P(x)\) does not yet have a fixed true or false value if \(x\) is unknown or not yet quantified.

A predicate can have multiple variables. For instance:

\[
R(x,y): x \text{ is less than } y.
\]

When substituting \(x=2\), \(y=5\), we get a true proposition. When substituting \(x=8\), \(y=3\), we get a false proposition.

### 1.2. Domain of discourse

The **domain of discourse** is the set of objects that a variable is allowed to take. This domain directly affects the truth value of a quantified expression.

With the predicate \(P(x): x>0\):

- If the domain is the positive integers, \(P(x)\) is true for every element.
- If the domain is the integers, \(P(x)\) is false for \(x=0\) and negative integers.
- If the domain is the real numbers, there are positive numbers, negative numbers, and 0.

Therefore, the statement "every \(x\) is positive" is incomplete without knowing which domain \(x\) belongs to. When modeling, state the domain immediately in the text or expression.

We often write the restricted domain right after the quantifier:

\[
\forall x\in D,\; P(x)
\]

to say that \(P(x)\) is true for every element \(x\) belonging to set \(D\).

## 2. Universal quantifier

### 2.1. Notation and meaning

The universal quantifier is denoted \(\forall\), read as "for all", "for every", or "every element is".

\[
\forall x\in D,\; P(x)
\]

states that for each element \(x\) in domain \(D\), the predicate \(P(x)\) is true.

For example:

\[
\forall n\in\mathbb{Z},\; n^2\geq 0.
\]

This statement is true because the square of every integer is non-negative.

If the domain is the positive integers, the statement:

\[
\forall n\in\{1,2,3,\ldots\},\; n\geq 1
\]

is also true by the definition of the positive integer domain.

### 2.2. How to verify a universal statement

To prove \(\forall x\in D,\;P(x)\), we need to prove that \(P(x)\) is true for an arbitrary element of \(D\). That element must be chosen arbitrarily, without relying on any special property that makes the conclusion hold only for it.

Usual procedure:

1. Take an arbitrary element \(a\in D\).
2. Based on the assumption \(a\in D\) and the definitions, reason to deduce \(P(a)\).
3. Because \(a\) was chosen arbitrarily, conclude \(P(x)\) holds for all \(x\in D\).

For example, prove that the sum of two even numbers is even:

\[
\forall a,b\in\mathbb{Z},\;
(\operatorname{Even}(a)\land\operatorname{Even}(b))
\rightarrow \operatorname{Even}(a+b).
\]

Let \(a,b\) be two arbitrary even integers. Then there exist \(m,n\in\mathbb{Z}\) such that \(a=2m\) and \(b=2n\). It follows that:

\[
a+b=2m+2n=2(m+n).
\]

Because \(m+n\) is an integer, \(a+b\) is even. The argument holds for every pair \(a,b\) satisfying the hypothesis, so the statement is proved.

### 2.3. Counterexamples to disprove a universal statement

A statement of the form \(\forall x\in D,\;P(x)\) needs only **one counterexample** to prove the statement false. A counterexample is an element \(a\in D\) such that \(P(a)\) is false.

For example, the statement:

\[
\forall n\in\mathbb{Z},\; n^2>n
\]

is false. Choosing \(n=0\), we have \(0^2>0\) which is false. Therefore \(n=0\) is a counterexample.

There is no need to check all integers to disprove this statement. One valid counterexample is enough.

### 2.4. Conditional universal statements

A sentence like "every even integer is divisible by 2" can be written:

\[
\forall n\in\mathbb{Z},\;
\operatorname{Even}(n)\rightarrow 2\mid n.
\]

The condition lies inside the implication. It does not say that every integer is even; it says that any integer, if even, will be divisible by 2.

For a subset \(A\subseteq D\), we can also write:

\[
\forall x\in A,\;P(x).
\]

The two notations correspond:

\[
\forall x\in D,\;(x\in A\rightarrow P(x))
\]

and

\[
\forall x\in A,\;P(x).
\]

They express the same meaning when the domain and membership condition are understood consistently.

## 3. Existential quantifier

### 3.1. Notation and meaning

The existential quantifier is denoted \(\exists\), read as "there exists", "there is at least one", or "there is an element".

\[
\exists x\in D,\;P(x)
\]

states that there is at least one element \(x\) in domain \(D\) that makes \(P(x)\) true.

For example:

\[
\exists n\in\mathbb{Z},\; n^2=9.
\]

The statement is true because there are integers \(n=3\) and \(n=-3\) that satisfy it. Just one witness is enough to prove existence.

Conversely:

\[
\exists n\in\mathbb{Z},\; n^2=-1
\]

is false because no integer has a square equal to \(-1\).

### 3.2. How to prove an existential statement

To prove \(\exists x\in D,\;P(x)\), provide a **witness** \(a\) belonging to \(D\), and then confirm that \(P(a)\) is true.

Procedure:

1. Choose or construct a value \(a\).
2. Verify \(a\in D\).
3. Substitute \(a\) into the predicate and prove \(P(a)\).
4. Conclude that there exists at least one satisfying element.

For example, prove that there exists an even integer greater than 10:

\[
\exists n\in\mathbb{Z},\;
(\operatorname{Even}(n)\land n>10).
\]

Choose \(n=12\). We have \(12\in\mathbb{Z}\), 12 is even, and \(12>10\). Thus 12 is a witness and the statement is true.

### 3.3. Disproving an existential statement

To prove \(\exists x\in D,\;P(x)\) false, we must prove that no element in \(D\) satisfies \(P\). This can be expressed as:

\[
\forall x\in D,\;\neg P(x).
\]

For example, to prove that no integer has a negative square, we use the property \(n^2\geq0\) for all integers \(n\):

\[
\neg\exists n\in\mathbb{Z},\;n^2<0
\]

because:

\[
\forall n\in\mathbb{Z},\;n^2\geq0.
\]

One cannot disprove an existential statement simply by trying a few values and failing to find a witness. An argument covering the entire domain is required.

### 3.4. At least one vs. unique existence

The quantifier \(\exists\) means **at least one**, without implying there is only one. To say that there exists a unique element satisfying the condition, the notation \(\exists!\) can be used.

\[
\exists!x\in D,\;P(x)
\]

is understood as there is an element \(a\in D\) satisfying \(P(a)\), and every element \(b\in D\) satisfying \(P(b)\) must equal \(a\).

It can be expanded as:

\[
\exists x\in D\left(
P(x)\land
\forall y\in D\;(P(y)\rightarrow y=x)
\right).
\]

For example, the equation \(x+2=5\) has exactly one solution in the integers: \(x=3\). Meanwhile, the equation \(x^2=9\) has two integer solutions, so the existence statement is true while the unique existence statement is false.

## 4. Quantifier scope and free variables

### 4.1. Quantified variables and free variables

A variable that lies within the scope of a corresponding quantifier is called a **bound variable**. A variable that has not been quantified and has not been assigned a value is a **free variable**.

Consider the expression:

\[
\forall x\in D,\;(x<y).
\]

Variable \(x\) is bound by \(\forall x\), while \(y\) is a free variable. The expression still depends on the value of \(y\), so it is not yet a proposition with a fixed truth value if \(y\) has not been specified.

When we write:

\[
\forall x\in D,\;\exists y\in D,\;(x<y),
\]

both \(x\) and \(y\) are bound. If domain \(D\) is specified, the expression is a complete proposition.

### 4.2. Scope of action

The scope of a quantifier is the part of the formula controlled by that quantifier. Parentheses help avoid ambiguous readings.

For example:

\[
\forall x\;(P(x)\rightarrow Q(x))
\]

differs from:

\[
(\forall x\;P(x))\rightarrow Q(x).
\]

In the first expression, both \(P(x)\) and \(Q(x)\) lie within the scope of \(\forall x\). In the second expression, \(x\) is only bound in \(P(x)\); if \(Q(x)\) still contains \(x\), that variable is free. The second notation therefore requires specifying the value of \(x\) or fixing the quantifier scope.

When a formula has multiple quantifiers, add parentheses and check which variable is bound by which quantifier.

### 4.3. Renaming bound variables

The name of a bound variable can be changed if the renaming does not alter the scope or accidentally capture another free variable. For instance:

\[
\forall x\in D,\;P(x)
\]

and

\[
\forall z\in D,\;P(z)
\]

express the same meaning. This is bound-variable renaming (alpha-renaming). Variable names are just symbols; the domain and predicate determine the content.

## 5. Negating quantifiers

The negation of a quantified statement is converted into the opposite quantifier, while negating the inner predicate.

### 5.1. Negating a universal quantifier

The negation of "every element satisfies \(P\)" is "there is at least one element that does not satisfy \(P\)":

\[
\neg(\forall x\in D,\;P(x))
\equiv
\exists x\in D,\;\neg P(x).
\]

For example, the negation of:

\[
\forall x\in A,\;x\geq0
\]

is:

\[
\exists x\in A,\;x<0.
\]

Saying "not every element is non-negative" means there is at least one negative element. One must not write the negation as "every element is negative", because that is much stronger.

### 5.2. Negating an existential quantifier

The negation of "there is at least one element satisfying \(P\)" is "every element does not satisfy \(P\)":

\[
\neg(\exists x\in D,\;P(x))
\equiv
\forall x\in D,\;\neg P(x).
\]

For example, the negation of:

\[
\exists n\in\mathbb{Z},\;n^2=2
\]

is:

\[
\forall n\in\mathbb{Z},\;n^2\ne2.
\]

### 5.3. Reference table

| Statement | Equivalent negation |
|---|---|
| \(\forall x\in D,\;P(x)\) | \(\exists x\in D,\;\neg P(x)\) |
| \(\exists x\in D,\;P(x)\) | \(\forall x\in D,\;\neg P(x)\) |
| \(\forall x\in D,\;P(x)\rightarrow Q(x)\) | \(\exists x\in D,\;P(x)\land\neg Q(x)\) |
| \(\exists x\in D,\;P(x)\land Q(x)\) | \(\forall x\in D,\;\neg P(x)\lor\neg Q(x)\) |

When negating a natural sentence, convert the sentence into a quantified expression first, then apply the rules. This reduces the risk of confusing "not all" with "all not".

## 6. Combining and ordering quantifiers

When there are multiple variables, the order of quantifiers can completely change the meaning.

### 6.1. Example with natural numbers

Consider the domain \(D=\mathbb{N}\) and relation \(x<y\).

\[
\forall x\in\mathbb{N},\;\exists y\in\mathbb{N},\;x<y
\]

is true: for each natural number \(x\), we can choose \(y=x+1\).

However:

\[
\exists y\in\mathbb{N},\;\forall x\in\mathbb{N},\;x<y
\]

is false: there is no fixed natural number \(y\) greater than all natural numbers \(x\).

The difference lies in how \(y\) is chosen:

- In \(\forall x\,\exists y\), the value of \(y\) can depend on \(x\).
- In \(\exists y\,\forall x\), a single value \(y\) must be found to share across all \(x\).

Thus, saying "for each user there is a resource they can access" differs from "there is a resource that every user can access".

### 6.2. Order of quantifiers of the same kind

With two variables, two universal quantifiers can swap order:

\[
\forall x\in A,\;\forall y\in B,\;R(x,y)
\equiv
\forall y\in B,\;\forall x\in A,\;R(x,y).
\]

Two existential quantifiers can also swap order:

\[
\exists x\in A,\;\exists y\in B,\;R(x,y)
\equiv
\exists y\in B,\;\exists x\in A,\;R(x,y).
\]

However, \(\forall\) and \(\exists\) cannot be swapped arbitrarily. The example in the previous section shows that \(\forall x\exists y\) is not equivalent to \(\exists y\forall x\).

### 6.3. Example with users and permissions

Let \(U\) be the set of users, \(R\) be the set of resources, and \(CanAccess(u,r)\) be the predicate "user \(u\) can access resource \(r\)".

The statement:

\[
\forall u\in U,\;\exists r\in R,\;CanAccess(u,r)
\]

says that each user can access at least one resource, and that resource may vary from person to person.

Meanwhile:

\[
\exists r\in R,\;\forall u\in U,\;CanAccess(u,r)
\]

says that there is a common resource that all users can access.

These two business rules are very different. When designing access control, if quantifier order is confused, one can specify permissions broader or narrower than required.

## 7. Applications in computer science

### 7.1. Checking all elements in a dataset

Suppose \(A\) is a list of integers. The statement "every element is non-negative" is:

\[
\forall x\in A,\;x\geq0.
\]

In Python, the corresponding check can be written:

    values = [0, 4, 7, 2]
    all_non_negative = all(x >= 0 for x in values)

The statement "there is at least one negative element" is:

\[
\exists x\in A,\;x<0.
\]

It can be checked with:

    has_negative = any(x < 0 for x in values)

The two checks have a negation relationship:

\[
\neg(\forall x\in A,\;x\geq0)
\equiv
\exists x\in A,\;x<0.
\]

In Python, for a finite iterable and a two-valued Boolean condition, the negation of all corresponds to any of the negated condition.

### 7.2. The empty set case

By logical definition, the proposition:

\[
\forall x\in\varnothing,\;P(x)
\]

is true because no element in the empty set violates \(P\). This is called **vacuous truth**.

Conversely:

\[
\exists x\in\varnothing,\;P(x)
\]

is false because there is no element to serve as a witness.

This is also reflected in Python:

    all([])  # True
    any([])  # False

If a business rule requires the list to have at least one element, checking all alone is not enough. It must be combined with a non-emptiness condition:

    is_valid = len(values) > 0 and all(x >= 0 for x in values)

This example shows the need to translate the entire business requirement into logic, including the element-count condition.

### 7.3. Modeling graphs

For a directed graph \(G=(V,E)\), let \(Out(v)\) denote the set of vertices to which \(v\) has an outgoing edge. The statement:

\[
\forall v\in V,\;\exists u\in V,\;(v,u)\in E
\]

says that every vertex has at least one outgoing edge.

The statement:

\[
\exists v\in V,\;\forall u\in V,\;(u\ne v\rightarrow (v,u)\in E)
\]

says instead that there is a vertex with an edge going to every other vertex in \(V\). This is a strong and quite different condition.

Quantifiers are also useful when specifying path properties, connectivity, source nodes, sink nodes, or dependency relations. Be sure to specify whether edges are directed or undirected, whether paths of length 0 are allowed, and the vertex domain under consideration.

### 7.4. Algorithm specification and verification

An algorithm that sorts a list in ascending order can be specified by:

\[
\forall i,j\in\mathbb{Z},\;(0\leq i<j<n)\rightarrow A[i]\leq A[j].
\]

This expression says that every valid ordered pair of positions has non-decreasing values. However, the ordering property alone is not enough to prove the sorting algorithm correct: the result must also preserve the elements of the input, usually expressed via a permutation or multiset property.

A precondition and postcondition can contain quantifiers to talk about all elements, an existing element, or relations between positions. When proving an algorithm, we also need to check the index domain and edge cases such as an empty list or a single-element list.

### 7.5. Data queries

Queries often express ideas similar to quantifiers:

- "There is at least one record satisfying the condition" corresponds to \(\exists\).
- "Every record satisfies the condition" corresponds to \(\forall\).
- "No record satisfies the condition" corresponds to \(\neg\exists\), or \(\forall\neg\).

When writing queries, pay attention to the difference between filtering matching records, checking existence, and checking all elements of a group. In particular, data joins can change the set of elements being considered; the quantifier domain must be the exact set of records required.

## 8. Proof and disproof strategies

Quantifiers directly suggest how to choose a reasoning strategy:

| Statement form | To prove true | To prove false |
|---|---|---|
| \(\forall x\in D,\;P(x)\) | Take arbitrary \(x\) and prove \(P(x)\) | Provide a counterexample \(a\in D\) with \(\neg P(a)\) |
| \(\exists x\in D,\;P(x)\) | Provide a witness \(a\in D\) and prove \(P(a)\) | Prove \(\forall x\in D,\;\neg P(x)\) |

Some notes:

- A witness must belong to the right domain of discourse.
- A counterexample must satisfy the domain condition and make the predicate false.
- A few verified examples do not prove a universal statement over an infinite domain.
- Failing to find a witness after testing finitely many values does not prove that a witness does not exist.
- When a predicate contains an implication, one must also consider the case where the hypothesis of the implication is false.

For small finite domains, all elements can be listed. For infinite domains, one needs definitions, mathematical properties, induction, or suitable proof techniques.

## 9. Common misconceptions

- **Not stating the domain of discourse:** the same predicate may be true for every element of one domain yet false in another domain.
- **Treating an unquantified predicate as a proposition:** \(P(x)\) still depends on \(x\) if the variable has not been assigned or bound.
- **Confusing \(\forall\) with \(\exists\):** "every element" requires all of them to satisfy it together; "there exists" only needs one witness.
- **Arbitrarily swapping quantifier order:** \(\forall x\exists y\) and \(\exists y\forall x\) generally have different meanings.
- **Incorrectly negating quantifiers:** the negation of "every element is true" is "there is a false element", not "every element is false".
- **Confusing existence with unique existence:** \(\exists\) allows multiple witnesses; to assert exactly one witness requires expressing uniqueness as well.
- **Overlooking the empty set:** a universal proposition over the empty set is vacuously true, whereas an existential proposition over the empty set is false.
- **Using finite testing to conclude for an infinite domain:** checking many values cannot replace a general proof.

## 10. Self-check

1. Is the predicate \(P(x):x^2\geq0\) a proposition when \(x\) is unspecified? Why?
2. Write the sentence "every even integer is divisible by 2" using quantifiers.
3. To prove there exists an integer whose square equals 16, what witness should be provided?
4. What is the negation of \(\forall x\in A,\;P(x)\)?
5. Distinguish the meanings of \(\forall x\in\mathbb{N}\exists y\in\mathbb{N},x<y\) and \(\exists y\in\mathbb{N}\forall x\in\mathbb{N},x<y\).
6. Why does all([]) return True, yet that does not necessarily meet the requirement "the list is non-empty and every element is valid"?
7. To disprove the statement that every element in a set satisfies \(P\), what kind of element must be found?

**Suggested answers:**

1. Not yet, because its true or false value still depends on \(x\); once \(x\) is assigned or quantified, we have a complete proposition.
2. \(\forall n\in\mathbb{Z},\;\operatorname{Even}(n)\rightarrow 2\mid n\).
3. Choose \(n=4\) or \(n=-4\), and confirm its square equals 16.
4. \(\exists x\in A,\;\neg P(x)\).
5. The first expression allows choosing \(y\) depending on each \(x\); the second expression requires a fixed \(y\) greater than all natural numbers, which does not exist.
6. Because the empty set has no violating element, the universal proposition is vacuously true; a separate check that the list has elements is needed.
7. A counterexample belonging to that set that makes \(P\) false.

## 11. Connections to subsequent topics

Universal and existential quantifiers extend propositional logic into a tool for describing properties of individual objects and relations among multiple objects. Identifying domains, variable scopes, quantifier order, and negation rules helps turn natural requirements into checkable specifications.

These skills are used throughout when studying sets, relations, functions, proofs, and induction. In computer science, they support describing invariants, preconditions/postconditions, graph properties, data queries, and algorithm correctness. Build the habit of stating the domain first, writing quantifiers clearly, and checking whether you are proving all cases or just providing a single witness.
