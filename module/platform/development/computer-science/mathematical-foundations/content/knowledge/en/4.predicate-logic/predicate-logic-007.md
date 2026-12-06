# Translating natural language statements into logical formulas

In communication, we often express requirements in Vietnamese sentences such as "every user has a password", "there is at least one element equal to 0", or "every vertex has a path to another vertex". To verify such statements accurately, mathematics uses predicate logic: a formal language that enables describing objects, properties, relations, and the number of objects satisfying a condition.

Translating Vietnamese sentences into logical formulas is an important skill in mathematical foundations for computer science. This skill helps specify software requirements, state loop invariants, describe data structures, and prove algorithm correctness. To translate accurately, one needs to identify the domain of objects, choose suitable predicates, recognize quantifiers, and preserve the exact scope of connectives.

## 1. From Vietnamese sentences to formulas

A Vietnamese sentence can contain multiple logical components. For instance:

> Every student who has enrolled in a course has a student ID.

We need to recognize:

- The objects being talked about: students.
- The condition restricting the objects: has enrolled in a course.
- The property to be asserted: has a student ID.
- The quantifier word: "every".

If \(S(x)\) means "\(x\) is a student", \(R(x)\) means "\(x\) has enrolled in a course", and \(M(x)\) means "\(x\) has a student ID", the formula is:

\[
\forall x\,((S(x)\land R(x))\rightarrow M(x)).
\]

We can also choose a domain consisting only of students, in which case the formula shortens to:

\[
\forall x\,(R(x)\rightarrow M(x)).
\]

The two notations are equivalent if the domain of variable \(x\) in the second approach is indeed the set of students. This shows that a formula only has a complete meaning when the domain of objects and the definitions of the symbols are known.

## 2. Identifying the domain of objects

The **domain of objects** (domain of discourse) is the set of objects that variables in the formula can take. Before translating a sentence, ask "which objects is this sentence talking about?".

For example:

- If the domain is all integers, the sentence "every number has an additive inverse" is written \(\forall x\,\exists y\,(y=-x)\).
- If the domain is the positive integers, the formula \(\forall x\,\exists y\,(y=-x)\) is not true when both \(x\) and \(y\) must belong to that domain: the additive inverse of a positive integer is negative. To state that the additive inverse is still an integer, choose the domain \(\mathbb{Z}\) or explicitly state a separate domain for variable \(y\).
- If the domain is the users of a system, the predicate \(A(u)\) can be understood as "user \(u\) is active".

There are two ways to express the domain:

1. **State the domain outside the formula:** "Let the domain \(D\) be the set of users. Every user has verified their email" is written \(\forall u\,V(u)\), where \(V(u)\) is "\(u\) has verified their email".
2. **Use a predicate to restrict the domain:** If the domain contains multiple types of objects, "every user has verified their email" is written \(\forall x\,(User(x)\rightarrow Verified(x))\).

One must not overlook the difference between these two approaches. For a universal quantifier, objects outside the group under consideration must make the implication condition true; for an existential quantifier, the chosen object must actually belong to that group.

## 3. Constructing predicates and relations

A **predicate** is an expression describing a property of one or more objects. When variables are replaced by concrete objects, the predicate becomes a proposition with a true or false value.

For example:

- \(Even(x)\): \(x\) is even.
- \(Prime(x)\): \(x\) is prime.
- \(Student(x)\): \(x\) is a student.
- \(Enrolled(x,c)\): person \(x\) has enrolled in course \(c\).
- \(Less(x,y)\): \(x\) is less than \(y\).

A unary predicate describes a property of one object, such as \(Prime(x)\). A binary predicate describes a relation between two objects, such as \(Enrolled(x,c)\) or \(Less(x,y)\). Relations can have more arguments if the problem requires it.

Commonly used symbols:

| Component | Example | Meaning |
|---|---|---|
| Variable | \(x,y,z\) | An unspecified object in the domain |
| Constant | \(0,1,a\) | A concrete specified object |
| Unary predicate | \(Valid(x)\) | \(x\) is valid |
| Binary relation | \(Connected(x,y)\) | \(x\) is connected to \(y\) |
| Equality | \(x=y\) | Two objects are equal |
| Inequality | \(x\ne y\) | Two objects are different |

When designing predicates, write out the meaning clearly in words before using symbols. Avoid using the same letter for two different meanings in the same formula.

## 4. Recognizing quantifiers

The two basic quantifiers of predicate logic are the universal quantifier and the existential quantifier.

### 4.1. Universal quantifier: "all", "every", "each"

The symbol \(\forall\) is read as "for all" or "for every". The sentence "every \(A\) is \(B\)" has the form:

\[
\forall x\,(A(x)\rightarrow B(x)).
\]

For example, "every even number is divisible by 2", with the domain being integers:

\[
\forall x\,(Even(x)\rightarrow 2\mid x).
\]

If the domain is already the set of even numbers, we can write concisely \(\forall x\,(2\mid x)\).

The condition \(A(x)\) is placed on the left side of the implication because we only want to assert \(B(x)\) for objects belonging to group \(A\). The formula \(\forall x(A(x)\land B(x))\) has a stronger meaning: every object in the entire domain is both \(A\) and \(B\).

A universal proposition can be true even when no object belongs to group \(A\); this case is called vacuously true. Thus, the sentence "every \(A\) is \(B\)" by itself does not assert that any \(A\) exists. To assert both, \(\exists x\,A(x)\) must be added.

### 4.2. Existential quantifier: "some", "there exists", "at least one"

The symbol \(\exists\) is read as "there exists" or "there is at least one". The sentence "some \(A\) is \(B\)" has the form:

\[
\exists x\,(A(x)\land B(x)).
\]

For example, "there exists at least one even integer that is prime":

\[
\exists x\,(Even(x)\land Prime(x)).
\]

Here the connective is \(\land\), because we need to find a single object that satisfies both properties simultaneously. If \(Even(x)\rightarrow Prime(x)\) were used, an odd number could also make the implication true without proving the existence of an even prime number.

### 4.3. "No" and "nobody"

The sentence "no \(A\) is \(B\)" can be written:

\[
\neg\exists x\,(A(x)\land B(x)).
\]

Equivalently:

\[
\forall x\,(A(x)\rightarrow\neg B(x)).
\]

For example, "no integer is both greater than 5 and less than 3":

\[
\neg\exists x\,((x>5)\land(x<3)).
\]

Or:

\[
\forall x\,((x>5)\rightarrow\neg(x<3)).
\]

Both formulas express that there does not exist an object satisfying both conditions simultaneously.

## 5. Translating connectives and conditional structures

Besides quantifiers, one needs to accurately translate words like "and", "or", "if", "only if", "if and only if", and "unless".

| Vietnamese phrasing | Symbol | Interpretation |
|---|---|---|
| \(A\) and \(B\) | \(A\land B\) | Both are true together |
| \(A\) or \(B\) | \(A\lor B\) | At least one is true; inclusive or by default |
| Not \(A\) | \(\neg A\) | \(A\) is false |
| If \(A\) then \(B\) | \(A\rightarrow B\) | \(A\) is a sufficient condition for \(B\) |
| \(A\) only if \(B\) | \(A\rightarrow B\) | \(B\) is a necessary condition for \(A\) |
| \(A\) if and only if \(B\) | \(A\leftrightarrow B\) | Both directions of implication hold |

### 5.1. "If", "only if", and implication direction

This is a group of structures prone to direction reversal.

- "If \(A\) then \(B\)" means \(A\rightarrow B\).
- "\(A\) only if \(B\)" also means \(A\rightarrow B\). \(B\) is a necessary condition for \(A\) to occur.
- "\(A\) if \(B\)" means \(B\rightarrow A\).
- "\(A\) is a sufficient condition for \(B\)" means \(A\rightarrow B\).
- "\(A\) is a necessary condition for \(B\)" means \(B\rightarrow A\).

Example:

"An integer divisible by 4 is divisible by 2":

\[
\forall x\,((4\mid x)\rightarrow(2\mid x)).
\]

"An integer is divisible by 4 only if it is divisible by 2" has the same formula. The sentence "an integer is divisible by 2 if it is divisible by 4" also has the same implication direction.

One must not automatically replace \(A\rightarrow B\) with \(B\rightarrow A\). The converse proposition can be false even if the original proposition is true. For instance, the number 6 is divisible by 2 yet not divisible by 4.

### 5.2. "If and only if"

The phrase "if and only if" denotes two-way equivalence:

\[
A\leftrightarrow B
\quad\equiv\quad
(A\rightarrow B)\land(B\rightarrow A).
\]

For example, with \(x\) an integer:

\[
Even(x)\leftrightarrow\exists k\,(x=2k).
\]

An integer is even if and only if it equals twice an integer.

### 5.3. "Or" and "unless"

In classical logic, \(A\lor B\) is inclusive disjunction: the expression is true when \(A\), \(B\), or both are true. If the sentence requires exactly one of the two, an exclusion condition must be added:

\[
(A\lor B)\land\neg(A\land B).
\]

The sentence "\(A\) unless \(B\)" is usually understood as "if not \(B\) then \(A\)":

\[
\neg B\rightarrow A.
\]

In classical propositional logic, this formula is equivalent to \(A\lor B\). However, when translating natural sentences, check whether the context implies the two possibilities are mutually exclusive; do not add exclusivity unless the sentence states it clearly.

## 6. Negating quantifiers

Negating a quantified sentence requires flipping the quantifier and negating the inner condition:

\[
\neg\forall x\,P(x)\equiv\exists x\,\neg P(x),
\]

\[
\neg\exists x\,P(x)\equiv\forall x\,\neg P(x).
\]

One can remember:

- The negation of "every object has property \(P\)" is "there is at least one object that does not have property \(P\)".
- The negation of "there exists an object with property \(P\)" is "every object does not have property \(P\)".

For example, "not all students have submitted their assignment":

\[
\neg\forall x\,(Student(x)\rightarrow Submitted(x)).
\]

Equivalently:

\[
\exists x\,(Student(x)\land\neg Submitted(x)).
\]

This is a clearer notation: there is at least one student who has not submitted their assignment.

Another example, "no user is an administrator":

\[
\neg\exists x\,(User(x)\land Admin(x))
\]

Equivalently:

\[
\forall x\,(User(x)\rightarrow\neg Admin(x)).
\]

Note that "not all are true" is not synonymous with "all are false". The first sentence only needs one counterexample; the second asserts that every object fails to satisfy the property.

## 7. Quantifier scope and quantifier order

The scope of a quantifier is the part of the formula that the quantifier governs. Parentheses help clarify scope, especially when a formula has multiple quantifiers.

Consider two sentences:

- "Each student has a favorite course."
- "There is a course that every student likes."

Let \(Likes(x,c)\) be "student \(x\) likes course \(c\)". The two formulas are respectively:

\[
\forall x\,(Student(x)\rightarrow
\exists c\,(Course(c)\land Likes(x,c)))
\]

and:

\[
\exists c\,(Course(c)\land
\forall x\,(Student(x)\rightarrow Likes(x,c))).
\]

In the first sentence, each student can choose a different course. In the second sentence, there must be a common course liked by every student. If there is at least one student, the second formula implies the first; the converse is not true in general.

Another example:

\[
\forall x\,\exists y\,R(x,y)
\]

means that for each \(x\), one can choose a \(y\) depending on \(x\). Meanwhile:

\[
\exists y\,\forall x\,R(x,y)
\]

means there is a fixed \(y\) such that the relation holds for all \(x\). One must not swap the order of different-kind quantifiers without proving equivalence.

If two quantifiers are of the same kind and over the same domain, they can swap order in classical predicate logic:

\[
\forall x\forall y\,R(x,y)\equiv\forall y\forall x\,R(x,y),
\]

\[
\exists x\exists y\,R(x,y)\equiv\exists y\exists x\,R(x,y).
\]

## 8. "At least one", "at least two", and "exactly one"

The existential quantifier \(\exists x\,P(x)\) already means "at least one", not "exactly one".

**There are at least two objects** satisfying \(P\):

\[
\exists x\exists y\,(P(x)\land P(y)\land x\ne y).
\]

The condition \(x\ne y\) ensures the two chosen objects are distinct.

**There is exactly one object** satisfying \(P\):

\[
\exists x\,(P(x)\land
\forall y\,(P(y)\rightarrow y=x)).
\]

The formula consists of two parts: there exists an object \(x\) with property \(P\), and every object with property \(P\) must equal \(x\).

For example, "there is exactly one element in the list carrying the root key" can be described by:

\[
\exists i\,(Valid(i)\land Key(i)=root
\land\forall j\,((Valid(j)\land Key(j)=root)\rightarrow j=i)).
\]

Here \(Valid(i)\) means \(i\) is a valid index of the list. Restricting the index domain prevents the formula from accidentally inspecting positions outside the list.

## 9. Process for translating a Vietnamese sentence

A practical process can consist of six steps:

1. **Read to identify the main idea.** Find objects, properties, relations, conditions, and quantifier words.
2. **Choose the domain.** State clearly whether variables range over integers, students, users, graph vertices, or array elements.
3. **Name predicates and relations.** Record the meaning of each symbol before constructing the formula.
4. **Choose quantifiers.** "All", "each", "every" usually suggest \(\forall\); "some", "there exists", "at least one" suggest \(\exists\).
5. **Translate the structure and add parentheses.** Identify group membership conditions, connectives, implication direction, and quantifier scope.
6. **Read the formula back.** Substitute symbols with their Vietnamese meanings and check whether the sentence preserves the original meaning.

One should not choose a quantifier based on a single isolated word. Read the entire sentence structure, because "each" may be paired with an existential quantifier in an inner clause, while "only if" determines the direction of implication.

## 10. Examples in computer science

### 10.1. Every element of an array is non-negative

Suppose array \(A\) has \(n\) elements, indexed from 0 to \(n-1\). With the domain of \(i\) being integers:

\[
\forall i\,((0\le i<n)\rightarrow A[i]\ge0).
\]

The condition \(0\le i<n\) restricts the formula to valid indices.

### 10.2. At least one element equals 0

\[
\exists i\,((0\le i<n)\land A[i]=0).
\]

Here \(\land\) is used, because the chosen index must both be valid and point to an element equal to 0.

### 10.3. Keys in the array are unique

Let \(Key(A[i])\) be the key of the element at position \(i\). Every pair of distinct valid positions must have different keys:

\[
\forall i\forall j\,
(((0\le i<n)\land(0\le j<n)\land i\ne j)
\rightarrow Key(A[i])\ne Key(A[j])).
\]

### 10.4. Each user has at least one role

Let \(User(u)\) be "\(u\) is a user", \(Role(r)\) be "\(r\) is a role", and \(HasRole(u,r)\) be "user \(u\) has role \(r\)":

\[
\forall u\,(User(u)\rightarrow
\exists r\,(Role(r)\land HasRole(u,r))).
\]

The quantifier order expresses that each user can have a different role.

### 10.5. Every vertex has a path to the destination

For a graph with vertex set \(V\), let \(Reachable(u,v)\) be "there is a path from \(u\) to \(v\)". The sentence "every vertex can reach the destination vertex \(t\)":

\[
\forall v\,(Vertex(v)\rightarrow Reachable(v,t)).
\]

If we want to say "each vertex can reach some vertex", the formula will be:

\[
\forall v\,(Vertex(v)\rightarrow
\exists t\,(Vertex(t)\land Reachable(v,t))).
\]

The two sentences differ because in the first formula, the destination \(t\) is fixed; in the second formula, the destination can vary with each vertex \(v\).

## 11. Common translation mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Writing \(\forall x(A(x)\land B(x))\) for "every \(A\) is \(B\)" | Forces every object in the domain to be \(A\) | Use \(\forall x(A(x)\rightarrow B(x))\) |
| Writing \(\exists x(A(x)\rightarrow B(x))\) for "some \(A\) is \(B\)" | An object that is not \(A\) can make the implication true | Use \(\exists x(A(x)\land B(x))\) |
| Reversing \(A\rightarrow B\) | Alters necessary and sufficient conditions | Clearly identify "if", "only if", "necessary/sufficient condition" |
| Negating \(\forall\) while keeping \(\forall\) | Fails to express a counterexample | Use \(\neg\forall xP(x)\equiv\exists x\neg P(x)\) |
| Interpreting "at least one" as "exactly one" | Misses the case of multiple objects | Add a uniqueness condition if required by the sentence |
| Swapping \(\forall\) and \(\exists\) | Changes whether the chosen object can depend on another | Keep the order of the original sentence and check scope |
| Omitting the domain | The formula can be interpreted in multiple ways | State the domain clearly or add a restricting predicate |
| Omitting parentheses | Makes the scope of connectives or quantifiers unclear | Place explicit parentheses around conditions and conclusions |

## 12. Self-check exercises

For each sentence, identify the domain and define predicates before writing the formula.

**Question 1.** With the domain being the integers, write "every number divisible by 6 is divisible by 3".

**Question 2.** With the domain being students, write "at least one student has not submitted the assignment".

**Question 3.** Write the negation of "every user has verified their email" as a sentence with an existential quantifier.

**Question 4.** Let \(Likes(x,c)\) be "\(x\) likes course \(c\)". Distinguish "each student likes at least one course" from "there is a course liked by every student".

**Question 5.** Write "at least two distinct elements in the array have value 0", where the array has \(n\) elements and 0-based indexing.

**Question 6.** Convert the sentence "an account is accessed only if it has been authenticated" into a formula, with \(Access(x)\) being "account \(x\) is accessed" and \(Authenticated(x)\) being "account \(x\) is authenticated".

### Suggested answers

1. \(\forall x\,((6\mid x)\rightarrow(3\mid x))\).
2. \(\exists x\,(Student(x)\land\neg Submitted(x))\).
3. \(\exists x\,(User(x)\land\neg VerifiedEmail(x))\).
4. \(\forall x\,(Student(x)\rightarrow\exists c\,(Course(c)\land Likes(x,c)))\); and \(\exists c\,(Course(c)\land\forall x\,(Student(x)\rightarrow Likes(x,c)))\).
5. \(\exists i\exists j\,((0\le i<n)\land(0\le j<n)\land i\ne j\land A[i]=0\land A[j]=0)\).
6. \(\forall x\,(Access(x)\rightarrow Authenticated(x))\), if the domain is accounts.

## Conclusion

To translate Vietnamese sentences into predicate logic formulas accurately, one must identify the domain of objects, define predicates and relations, recognize quantifiers, and then translate connectives and conditional structures in the right direction. Quantifier scope, the order of \(\forall\) and \(\exists\), and negation are what determine the meaning of a formula. Reading the formula back as a Vietnamese sentence and testing with examples or counterexamples helps catch many mistakes before using logic to specify or prove programs.
