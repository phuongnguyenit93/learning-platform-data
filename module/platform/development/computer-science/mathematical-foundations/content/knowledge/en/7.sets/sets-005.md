# Set identities and duality with propositional logic

A set describes a group of objects, while set operations describe how to combine or exclude those groups. Many rules of sets have the exact same structure as the rules of propositional logic: union corresponds to OR, intersection corresponds to AND, and complement corresponds to NOT. This connection allows using logical reasoning to prove set identities, while also using the algebraic laws of sets to transform conditions in programs.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, set identities are a tool for modeling data, access permissions, and filter conditions. Understanding the duality principle helps recognize rules that can be derived from one another, write concise expressions, and avoid mistakes when transforming complex conditions.

## 1. Universal set, sets, and basic operations

To talk about complements, we first need to specify the **universal set** \(U\): the set containing all objects under consideration. All sets \(A,B,C\) in this lesson are understood to be subsets of \(U\).

For an element \(x\):

- \(x\in A\): \(x\) belongs to the set \(A\).
- \(x\notin A\): \(x\) does not belong to the set \(A\).
- \(A\subseteq B\): every element of \(A\) also belongs to \(B\).
- \(A=B\): the two sets have the exact same elements.

Three basic operations:

**Union** \(A\cup B\) consists of elements belonging to \(A\), belonging to \(B\), or belonging to both:

\[
x\in A\cup B \iff (x\in A)\lor(x\in B)
\]

**Intersection** \(A\cap B\) consists of elements belonging simultaneously to both \(A\) and \(B\):

\[
x\in A\cap B \iff (x\in A)\land(x\in B)
\]

**Complement** \(A^c\), or \(\overline A\), consists of elements belonging to the universal set \(U\) that do not belong to \(A\):

\[
A^c=U\setminus A
\]

Hence:

\[
x\in A^c \iff x\in U\land x\notin A
\]

Complement notation is meaningful only when the universal set is known. The same set \(A\) can have different complements if placed in different universal sets.

In addition, we use:

- \(\varnothing\): the empty set, containing no elements.
- \(U\): the entire set in the domain under consideration.
- \(A\setminus B\): the difference of two sets, consisting of elements belonging to \(A\) that do not belong to \(B\).

## 2. Set identities and proof methods

Two sets are equal if and only if they have the same elements. Therefore, the direct proof method commonly used is the **arbitrary-element method**:

1. Choose an arbitrary element \(x\) in the universal set \(U\).
2. Transform the condition that \(x\) belongs to the left-hand side into an equivalent condition.
3. Continue until obtaining the condition that \(x\) belongs to the right-hand side.
4. Conclude that the two sets have the same elements.

An equivalent presentation is to prove two inclusions:

\[
A=B \iff (A\subseteq B)\land(B\subseteq A)
\]

It is not sufficient to prove only \(A\subseteq B\), because there may still be elements belonging to \(B\) that do not belong to \(A\).

### 2.1. Example of an element-wise proof

Prove the distributive law:

\[
A\cup(B\cap C)=(A\cup B)\cap(A\cup C)
\]

Take an arbitrary \(x\in U\). Then:

\[
\begin{aligned}
x\in A\cup(B\cap C)
&\iff x\in A\lor(x\in B\land x\in C)\\
&\iff (x\in A\lor x\in B)\land
      (x\in A\lor x\in C)\\
&\iff x\in(A\cup B)\cap(A\cup C)
\end{aligned}
\]

The middle step uses the distributive law of propositional logic:

\[
p\lor(q\land r)\equiv(p\lor q)\land(p\lor r)
\]

Since the membership conditions on both sides are equivalent for every \(x\in U\), the two sets are equal.

### 2.2. Using truth tables to check

A set identity can be checked by replacing each proposition \(x\in A\), \(x\in B\), \(x\in C\) with a Boolean variable. For example, to check De Morgan's first law, let:

- \(p\): \(x\in A\).
- \(q\): \(x\in B\).

We need to compare \(\neg(p\lor q)\) with \(\neg p\land\neg q\):

| \(p\) | \(q\) | \(\neg(p\lor q)\) | \(\neg p\land\neg q\) |
|---|---|---|---|
| T | T | F | F |
| T | F | F | F |
| F | T | F | F |
| F | F | T | T |

The last two columns are identical in every case, so the two logical expressions are equivalent. From the relationship between set operations and logic, we deduce the corresponding set identity.

Truth tables are useful for quickly checking identities with few sets. For a general proof, the arbitrary-element method clearly shows why the identity holds for every element in the universal set.

## 3. Basic algebraic laws of sets

The following laws hold for all \(A,B,C\subseteq U\). They form the standard set of rules used to simplify and transform set expressions.

### 3.1. Commutative laws

The order of two sets does not change the union or intersection:

\[
A\cup B=B\cup A
\]

\[
A\cap B=B\cap A
\]

This corresponds to the commutativity of OR and AND.

### 3.2. Associative laws

The placement of parentheses in a chain of unions or a chain of intersections does not change the result:

\[
(A\cup B)\cup C=A\cup(B\cup C)
\]

\[
(A\cap B)\cap C=A\cap(B\cap C)
\]

Thanks to this law, we can write \(A\cup B\cup C\) or \(A\cap B\cap C\) without parenthesizing each pair, provided the operations are not mixed.

### 3.3. Distributive laws

Intersection distributes over union:

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C)
\]

Union distributes over intersection:

\[
A\cup(B\cap C)=(A\cup B)\cap(A\cup C)
\]

Unlike ordinary arithmetic, in set algebra both operations distribute over the other.

### 3.4. Idempotent laws

Repeating the same set does not change the result:

\[
A\cup A=A
\]

\[
A\cap A=A
\]

For example, merging a user list with itself still produces the same user set; taking the intersection of a set with itself does not remove any elements either.

### 3.5. Identity and domination laws

With the empty set \(\varnothing\) and the universal set \(U\):

\[
A\cup\varnothing=A
\]

\[
A\cap U=A
\]

These are the identity laws.

The two domination laws are:

\[
A\cup U=U
\]

\[
A\cap\varnothing=\varnothing
\]

Union with the entire universal set always gives the entire universal set; intersection with a set having no elements always gives the empty set.

### 3.6. Complement laws

With complements relative to the same universal set \(U\):

\[
A\cup A^c=U
\]

\[
A\cap A^c=\varnothing
\]

\[
(A^c)^c=A
\]

Furthermore:

\[
U^c=\varnothing,\qquad \varnothing^c=U
\]

The first two laws state that every element in the universal set either belongs to \(A\) or does not belong to \(A\), and cannot simultaneously belong to both. The third law states that taking the complement twice returns to the original set.

### 3.7. Absorption laws

\[
A\cup(A\cap B)=A
\]

\[
A\cap(A\cup B)=A
\]

For example, with the first law: every element of \(A\cap B\) already belongs to \(A\), so taking the union with the intersection creates no new elements. The second law follows similar reasoning: intersecting \(A\) with a set that already contains all of \(A\) still returns \(A\).

### 3.8. De Morgan's laws

The complement of a union equals the intersection of the complements:

\[
(A\cup B)^c=A^c\cap B^c
\]

The complement of an intersection equals the union of the complements:

\[
(A\cap B)^c=A^c\cup B^c
\]

These are two particularly important laws when converting negated conditions. "Not belonging to \(A\) or \(B\)" in the sense of negating the entire OR operation must be understood as "not belonging to \(A\) and also not belonging to \(B\)". Similarly, "not belonging to both \(A\) and \(B\) simultaneously" is equivalent to "not belonging to \(A\) or not belonging to \(B\)".

## 4. Summary table of identities

| Law group | With union | With intersection |
|---|---|---|
| Commutative | \(A\cup B=B\cup A\) | \(A\cap B=B\cap A\) |
| Associative | \((A\cup B)\cup C=A\cup(B\cup C)\) | \((A\cap B)\cap C=A\cap(B\cap C)\) |
| Distributive | \(A\cup(B\cap C)=(A\cup B)\cap(A\cup C)\) | \(A\cap(B\cup C)=(A\cap B)\cup(A\cap C)\) |
| Idempotent | \(A\cup A=A\) | \(A\cap A=A\) |
| Identity | \(A\cup\varnothing=A\) | \(A\cap U=A\) |
| Domination | \(A\cup U=U\) | \(A\cap\varnothing=\varnothing\) |
| Absorption | \(A\cup(A\cap B)=A\) | \(A\cap(A\cup B)=A\) |

The complement and De Morgan laws are written separately because they combine both operations with complementation.

## 5. Duality principle

A notable feature of set algebra is the **duality principle**. If a set identity holds for all subsets of the same universal set, we can produce the dual identity by:

- Replacing every union \(\cup\) with intersection \(\cap\).
- Replacing every intersection \(\cap\) with union \(\cup\).
- Replacing the empty set \(\varnothing\) with the universal set \(U\).
- Replacing the universal set \(U\) with the empty set \(\varnothing\).
- Keeping the set variables and complementation unchanged.

The new identity also holds.

For example, the identity law:

\[
A\cup\varnothing=A
\]

has the dual identity:

\[
A\cap U=A
\]

From the domination law:

\[
A\cup U=U
\]

we obtain the dual law:

\[
A\cap\varnothing=\varnothing
\]

The first absorption law:

\[
A\cup(A\cap B)=A
\]

has the dual:

\[
A\cap(A\cup B)=A
\]

Duality helps memorize and derive laws in pairs. However, replacements must be made consistently across the entire expression. If only one operation is swapped without swapping the corresponding identity elements, the result is no longer a valid dual transformation.

### 5.1. Why does the duality principle hold?

It can be explained using propositional logic. For each \(x\in U\), let \(p\) be the proposition \(x\in A\), and \(q\) be the proposition \(x\in B\). Then:

- \(x\in A\cup B\) corresponds to \(p\lor q\).
- \(x\in A\cap B\) corresponds to \(p\land q\).
- \(x\in A^c\) corresponds to \(\neg p\).
- \(x\in\varnothing\) is always false, corresponding to F.
- \(x\in U\) is always true, corresponding to T.

Set identities are therefore identities in Boolean algebra. The duality principle of Boolean algebra states that if an identity holds, then the identity obtained by swapping \(\land\) with \(\lor\) while swapping T with F also holds. Translating back into set language gives the duality principle just stated.

Negation is not replaced by another operation in the duality rule. It remains unchanged; it is the intersection, union, and the two set constants that are swapped in pairs.

## 6. Duality between sets and logic

The correspondence between sets and logic can be summarized:

| Set algebra | Propositional logic |
|---|---|
| \(x\in A\) | \(p\) |
| \(A\cup B\) | \(p\lor q\) |
| \(A\cap B\) | \(p\land q\) |
| \(A^c\) | \(\neg p\) |
| \(\varnothing\) | F |
| \(U\) | T |
| \(A=B\) | The two membership propositions are equivalent for all \(x\) |
| \(A\subseteq B\) | \(p\rightarrow q\) holds for all elements |

From this table, we can translate a set identity into a logical law and vice versa.

Example:

\[
(A\cup B)^c=A^c\cap B^c
\]

corresponds to:

\[
\neg(p\lor q)\equiv\neg p\land\neg q
\]

This is precisely De Morgan's law in logic.

Another example:

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C)
\]

corresponds to:

\[
p\land(q\lor r)\equiv(p\land q)\lor(p\land r)
\]

Therefore, learners can use truth tables to verify set identities, or use the element method to prove a logical law involving set membership conditions.

### 6.1. Duality is not synonymous with negation

We must distinguish two transformations:

- **Negating** a logical expression: adding the \(\neg\) operator to the entire expression and using De Morgan's laws to push negation inward if needed.
- **Taking the dual:** swapping AND with OR and swapping True with False, keeping existing variables and negations unchanged.

For example, the dual of \(p\land q\) is \(p\lor q\). The negation of \(p\land q\) is \(\neg p\lor\neg q\). The two results are different.

In sets, the dual of \(A\cap B\) is \(A\cup B\), whereas the complement of \(A\cap B\) is \(A^c\cup B^c\). These two operations should not be confused.

## 7. Set difference and related identities

The difference \(A\setminus B\) consists of elements belonging to \(A\) that do not belong to \(B\). Therefore:

\[
A\setminus B=A\cap B^c
\]

This identity converts set difference to the two basic operations of intersection and complement.

Some commonly used consequences:

\[
A\setminus\varnothing=A
\]

\[
A\setminus A=\varnothing
\]

\[
U\setminus A=A^c
\]

\[
(A\setminus B)\cap B=\varnothing
\]

Set difference is not commutative in general:

\[
A\setminus B\ne B\setminus A
\]

For example, if \(A=\{1,2,3\}\) and \(B=\{3,4\}\), then \(A\setminus B=\{1,2\}\), whereas \(B\setminus A=\{4\}\).

We can also distribute intersection over difference:

\[
(A\cap C)\setminus B=(A\setminus B)\cap C
\]

and:

\[
(A\cup C)\setminus B=(A\setminus B)\cup(C\setminus B)
\]

Meanwhile, difference with a union on the right takes the form:

\[
A\setminus(B\cup C)=(A\setminus B)\cap(A\setminus C)
\]

These identities are useful when combining inclusion and exclusion conditions.

## 8. Symmetric difference

The **symmetric difference** of \(A\) and \(B\), denoted \(A\triangle B\), consists of elements belonging to exactly one of the two sets:

\[
A\triangle B=(A\setminus B)\cup(B\setminus A)
\]

It can be rewritten:

\[
A\triangle B=(A\cup B)\setminus(A\cap B)
\]

An element belongs to the symmetric difference when it belongs to \(A\) or \(B\), but not both. Therefore, this operation corresponds to XOR (exclusive OR) in logic.

Some properties:

\[
A\triangle B=B\triangle A
\]

\[
A\triangle\varnothing=A
\]

\[
A\triangle A=\varnothing
\]

\[
A\triangle U=A^c
\]

Symmetric difference arises when identifying elements that changed between two versions of a dataset, such as users newly added to or removed from a permission list.

## 9. Application example: transforming user filter conditions

Suppose the universal set \(U\) is all accounts in the system:

- \(A\): active accounts.
- \(B\): verified accounts.
- \(C\): accounts with administrator privileges.

A filter condition could be:

\[
R=A\cap(B\cup C)
\]

Meaning the account must be active and simultaneously either verified or having administrator privileges.

Using the distributive law:

\[
R=(A\cap B)\cup(A\cap C)
\]

The two expressions are set-theoretically equivalent. The first form expresses the general condition; the second form splits into two groups of accepted accounts.

If we want to find active accounts that are neither verified nor having administrator privileges, we write:

\[
A\cap(B\cup C)^c
\]

Using De Morgan:

\[
A\cap(B^c\cap C^c)
\]

or:

\[
A\cap B^c\cap C^c
\]

The final form clearly shows that all three conditions must hold together: active, unverified, and without administrator privileges.

A pseudocode snippet:

~~~text
eligible = active AND (verified OR admin)
ineligible_active = active AND NOT verified AND NOT admin
~~~

When translating into code, parentheses must be preserved properly. The expression:

~~~text
active AND verified OR admin
~~~

may be interpreted by a language as:

~~~text
(active AND verified) OR admin
~~~

if AND has higher precedence than OR. Then, an administrator account could be selected even when inactive. This condition differs from the original requirement. Using explicit parentheses preserves the meaning of the model.

## 10. Simplifying expressions using set identities

An expression can contain multiple nested operations. It can be simplified step by step by stating the law applied.

Example:

\[
(A\cap B)\cup(A\cap B^c)
\]

Using the reverse distributive law:

\[
=A\cap(B\cup B^c)
\]

Using the complement law:

\[
=A\cap U
\]

Using the identity law:

\[
=A
\]

Thus:

\[
(A\cap B)\cup(A\cap B^c)=A
\]

Interpretation: every element of \(A\) either belongs to \(B\) or does not belong to \(B\). These two cases cover all of \(A\), so the union of the two corresponding parts is \(A\) itself.

Another example:

\[
(A\cup B)\cap(A\cup B^c)
\]

Using the distributive law:

\[
=A\cup(B\cap B^c)
\]

Using the complement and identity laws:

\[
=A\cup\varnothing=A
\]

Thus the expression also simplifies to \(A\).

When simplifying, one should write the name of the law next to each step in exercises or proof documents. This helps detect invalid transformations and makes the reasoning easy to verify.

## 11. Common mistakes

1. **Failing to specify the universal set:** the complement \(A^c\) is ill-defined if it is unknown which domain elements are drawn from.
2. **Confusing union and intersection:** union requires at least one membership condition to be true; intersection requires all conditions to be true together.
3. **Confusing inclusive OR with XOR:** the union \(A\cup B\) still contains elements belonging to both sets; symmetric difference excludes the intersection.
4. **Proving only one direction:** to conclude two sets are equal, both inclusions must be proved or membership equivalence must be used.
5. **Misapplying De Morgan:** the negation of a union is the intersection of the complements; the negation of an intersection is the union of the complements.
6. **Confusing duality with negation:** duality swaps union/intersection and \(U/\varnothing\); taking the complement is a different transformation.
7. **Swapping operations inconsistently:** when taking the dual, every corresponding position across the entire identity must be replaced.
8. **Omitting parentheses when translating to code:** operator precedence can alter the filter condition.
9. **Using set laws when the data domain is not a classical set:** some query systems have NULL values or unknown states; three-valued logic may differ from two-valued logic.

## 12. Procedure for verifying a set identity

When proving or simplifying an expression, one can follow this sequence:

1. Identify the universal set \(U\) and ensure all sets are subsets of \(U\).
2. Rewrite complements according to the proper universal set; distinguish \(A^c\) from a complement relative to a different domain.
3. If proving an identity, choose the mutual inclusion method or the arbitrary-element method.
4. Translate membership conditions into corresponding logical propositions.
5. Apply appropriate logical laws or set laws, especially De Morgan and distribution.
6. If taking the dual, swap \(\cup\leftrightarrow\cap\) and \(U\leftrightarrow\varnothing\) consistently, keeping complements unchanged.
7. Double-check with a Boolean assignment or a finite set example to catch notation errors; examples only assist verification and do not replace a general proof.
8. When translating to a program, place parentheses clearly and specify how the system handles missing or unknown values.

## Conclusion

Set identities describe the algebraic rules of union, intersection, complement, and difference. They can be proved by examining an arbitrary element or translated into logical equivalences and checked with truth tables. The correspondence between union and OR, intersection and AND, and complement and NOT explains why set algebra follows many laws similar to propositional logic.

The duality principle allows deriving a new identity by swapping union with intersection, the universal set with the empty set, and keeping complementation unchanged. Distinguishing duality from negation, clearly identifying the universal set, and keeping proper parentheses when translating conditions into code help model and transform expressions accurately in computer science.