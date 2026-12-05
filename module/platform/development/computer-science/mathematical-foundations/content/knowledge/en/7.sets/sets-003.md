# Union, intersection, set difference, and complement

In computer science, we often need to combine or filter multiple groups of objects: finding users who belong to at least one permission group, finding records that simultaneously satisfy two conditions, removing already processed elements, or identifying objects that have not appeared in a given set. Set theory provides four basic operations to describe these manipulations: **union**, **intersection**, **set difference**, and **complement**.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building the mathematical foundation for computer science through logic, sets, relations, functions, proofs, and discrete mathematics. Mastering set operations helps model data, translate logical conditions into operations on sets, prove properties, and understand filtering and querying operations in algorithms.

## 1. Reviewing the concept of a set

A **set** is a collection of objects treated as a whole. Each object in the set is called an **element**. If \(x\) is an element of set \(A\), we write \(x\in A\); if it is not an element, we write \(x\notin A\).

Example:

\[
A=\{1,2,3,4,5\},\qquad B=\{2,4,6\}.
\]

We have \(2\in A\), \(6\in B\), but \(6\notin A\). The order of listing elements does not change the set, and an element is counted only once:

\[
\{1,2,2,3\}=\{1,2,3\}.
\]

Two sets are equal when they have the same elements. One way to check is to prove that each set contains the other:

\[
A=B\iff (A\subseteq B)\land(B\subseteq A).
\]

In this lesson, \(U\) denotes the **universal set**, that is, the domain of objects under consideration. When referring to the complement, the universal set must be stated clearly because an element can only be considered "outside \(A\)" within the chosen scope \(U\).

## 2. Union

The **union** of two sets \(A\) and \(B\), denoted \(A\cup B\), is the set consisting of elements belonging to \(A\), belonging to \(B\), or belonging to both:

\[
A\cup B=\{x\mid x\in A\lor x\in B\}.
\]

Corresponding membership condition:

\[
x\in A\cup B\iff (x\in A)\lor(x\in B).
\]

For example, with:

\[
A=\{1,2,3,4,5\},\quad B=\{2,4,6\},
\]

we have:

\[
A\cup B=\{1,2,3,4,5,6\}.
\]

The elements \(2\) and \(4\) appear in both sets but are listed only once in the union. Union is not list concatenation that can retain duplicate elements; the result is still a set.

In a data system, if \(A\) is the set of users with read permission and \(B\) is the set of users with write permission, then \(A\cup B\) is the group of users with at least one of the two permissions.

## 3. Intersection

The **intersection** of two sets \(A\) and \(B\), denoted \(A\cap B\), is the set consisting of elements belonging to both sets simultaneously:

\[
A\cap B=\{x\mid x\in A\land x\in B\}.
\]

Membership condition:

\[
x\in A\cap B\iff (x\in A)\land(x\in B).
\]

With the two sets above:

\[
A\cap B=\{2,4\}.
\]

In the access-permission example, \(A\cap B\) is the group of users who have both read permission and write permission. Intersection usually corresponds to combining multiple required conditions using logical conjunction.

If two sets have no elements in common, their intersection is the **empty set**:

\[
A\cap B=\varnothing.
\]

Two sets are called disjoint when their intersection equals the empty set.

## 4. Set difference

The **set difference** of \(A\) and \(B\), denoted \(A\setminus B\), is the set consisting of elements belonging to \(A\) that do not belong to \(B\):

\[
A\setminus B=\{x\mid x\in A\land x\notin B\}.
\]

Membership condition:

\[
x\in A\setminus B\iff (x\in A)\land(x\notin B).
\]

With the example:

\[
A\setminus B=\{1,3,5\},
\qquad
B\setminus A=\{6\}.
\]

Set difference is **not commutative**: in general, \(A\setminus B\neq B\setminus A\). The order of the two sets matters: the first set provides the initial elements, and the second set specifies the elements to be removed.

In data processing, if \(A\) is the set of paid orders and \(B\) is the set of refunded orders, then \(A\setminus B\) is the orders that have been paid but not refunded.

## 5. Complement

Given a universal set \(U\) and a subset \(A\subseteq U\). The **complement of \(A\) in \(U\)**, denoted \(A^c\) or \(U\setminus A\), is the set consisting of elements belonging to \(U\) that do not belong to \(A\):

\[
A^c=U\setminus A=\{x\in U\mid x\notin A\}.
\]

Membership condition:

\[
x\in A^c\iff (x\in U)\land(x\notin A).
\]

For example, choose:

\[
U=\{1,2,3,4,5,6,7,8\},\quad A=\{1,2,3,4,5\}.
\]

Then:

\[
A^c=\{6,7,8\}.
\]

The complement is always understood relative to the universal set. If \(U\) changes, the complement can change even though \(A\) remains unchanged. For instance, with \(U'=\{1,2,3,4,5,6\}\), the complement of the same set \(A\) is only \(\{6\}\).

The complement can be viewed as a special case of set difference:

\[
A^c=U\setminus A.
\]

Therefore, every element in the complement must belong to the declared universal set.

## 6. Comprehensive example

Given:

\[
\begin{aligned}
U&=\{1,2,3,4,5,6,7,8\},\\
A&=\{1,2,3,4,5\},\\
B&=\{2,4,6\}.
\end{aligned}
\]

The operations yield the results:

| Operation | Result |
|---|---|
| \(A\cup B\) | \(\{1,2,3,4,5,6\}\) |
| \(A\cap B\) | \(\{2,4\}\) |
| \(A\setminus B\) | \(\{1,3,5\}\) |
| \(B\setminus A\) | \(\{6\}\) |
| \(A^c\) in \(U\) | \(\{6,7,8\}\) |
| \(B^c\) in \(U\) | \(\{1,3,5,7,8\}\) |

We can verify several relations:

\[
A\setminus B=A\cap B^c=\{1,3,5\}.
\]

And:

\[
(A\cup B)^c=\{7,8\}=A^c\cap B^c.
\]

These results are not only true for the specific example; they are general laws that can be proved by considering an arbitrary element.

## 7. Connection between set operations and propositional logic

Set operations correspond directly to logical operations on membership conditions:

| Set | Logic of element \(x\) | Meaning |
|---|---|---|
| \(A\cup B\) | \(x\in A\lor x\in B\) | Belongs to at least one set |
| \(A\cap B\) | \(x\in A\land x\in B\) | Belongs to both sets |
| \(A\setminus B\) | \(x\in A\land\neg(x\in B)\) | Belongs to \(A\), does not belong to \(B\) |
| \(A^c\) in \(U\) | \(x\in U\land\neg(x\in A)\) | Belongs to universe, does not belong to \(A\) |

Therefore, a set identity can be proved by translating to membership conditions and then using logical laws.

For example, prove:

\[
A\setminus B=A\cap B^c.
\]

Take an arbitrary element \(x\). Then:

\[
\begin{aligned}
x\in A\setminus B
&\iff x\in A\land x\notin B\\
&\iff x\in A\land x\in B^c\\
&\iff x\in A\cap B^c.
\end{aligned}
\]

The two sets have the same elements, so they are equal.

## 8. Algebraic laws of sets

Union, intersection, set difference, and complement obey useful laws when transforming expressions.

### Commutative and associative laws

\[
\begin{aligned}
A\cup B&=B\cup A,\\
A\cap B&=B\cap A,\\
(A\cup B)\cup C&=A\cup(B\cup C),\\
(A\cap B)\cap C&=A\cap(B\cap C).
\end{aligned}
\]

The order and grouping of sets do not change the result of union or intersection.

### Distributive laws

\[
\begin{aligned}
A\cap(B\cup C)&=(A\cap B)\cup(A\cap C),\\
A\cup(B\cap C)&=(A\cup B)\cap(A\cup C).
\end{aligned}
\]

These two laws correspond to the distributive laws of conjunction and disjunction in logic.

### Identity, idempotent, and absorption laws

With universal set \(U\):

| Law | Identity |
|---|---|
| Identity for union | \(A\cup\varnothing=A\) |
| Identity for intersection | \(A\cap U=A\) |
| Domination by \(U\) | \(A\cup U=U\) |
| Domination by empty set | \(A\cap\varnothing=\varnothing\) |
| Idempotent | \(A\cup A=A\), \(A\cap A=A\) |
| Absorption | \(A\cup(A\cap B)=A\) |
| Absorption | \(A\cap(A\cup B)=A\) |

### Complement laws

\[
\begin{aligned}
A\cup A^c&=U,\\
A\cap A^c&=\varnothing,\\
(A^c)^c&=A,\\
\varnothing^c&=U,\\
U^c&=\varnothing.
\end{aligned}
\]

The complement laws always assume complements are taken within the same universal set \(U\).

## 9. De Morgan's laws

De Morgan's two laws describe how complement distributes over union and intersection:

\[
\boxed{(A\cup B)^c=A^c\cap B^c}
\]

\[
\boxed{(A\cap B)^c=A^c\cup B^c}
\]

The first law can be understood as follows: an element does not belong to the union \(A\cup B\) if and only if it does not belong to \(A\) **and** also does not belong to \(B\). The second law states that an element does not belong to the intersection \(A\cap B\) if and only if it does not belong to \(A\) **or** does not belong to \(B\).

Proof of the second law using membership conditions:

\[
\begin{aligned}
x\in(A\cap B)^c
&\iff x\notin A\cap B\\
&\iff \neg(x\in A\land x\in B)\\
&\iff (x\notin A)\lor(x\notin B)\\
&\iff x\in A^c\cup B^c,
\end{aligned}
\]

with \(x\in U\) throughout the entire argument. Because both sides have the same elements, the two sets are equal.

De Morgan's laws are very useful when negating data filter conditions. For example, "not belonging to the group with read and write permissions" is equivalent to "not having read permission or not having write permission".

## 10. Set difference and complement in data filtering

Suppose a system has a set \(U\) consisting of all accounts. Let:

- \(A\): active accounts.
- \(B\): email-verified accounts.
- \(C\): accounts with administrator privileges.

We can describe the groups:

- Accounts that are both active and verified: \(A\cap B\).
- Accounts that are active or verified: \(A\cup B\).
- Accounts that are active but not verified: \(A\setminus B\).
- Accounts that are not active: \(A^c=U\setminus A\).
- Accounts that are active, verified, and do not yet have administrator privileges: \((A\cap B)\setminus C\).

These expressions can be translated into queries or filters:

~~~sql
-- Tài khoản đang hoạt động và đã xác minh email
SELECT *
FROM accounts
WHERE active = TRUE
  AND email_verified = TRUE;

-- Tài khoản đang hoạt động nhưng chưa xác minh email
SELECT *
FROM accounts
WHERE active = TRUE
  AND email_verified = FALSE;
~~~

In this example, the set \(U\) is the domain of accounts considered by the system. One must specify how **NULL** values are handled in the database because SQL's three-valued logic can make the condition **= FALSE** not equivalent to ordinary Boolean negation for every record. When modeling with classical sets, we assume each element has a clear membership status; when implementing queries, the semantics of the database management system must be taken into account.

## 11. Cardinality and the inclusion-exclusion principle

For a finite set \(A\), the notation \(|A|\) is the number of elements of the set. The number of elements of the union of two finite sets is calculated by:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

We subtract \(|A\cap B|\) because the common elements were counted twice when adding \(|A|\) and \(|B|\).

Example: a group has \(20\) people who know Java, \(15\) people who know Python, and \(8\) people who know both. The number of people who know at least one language is:

\[
20+15-8=27.
\]

If \(A\subseteq U\) and \(U\) is finite, the number of elements in the complement is:

\[
|A^c|=|U|-|A|.
\]

For three finite sets, the inclusion-exclusion formula is:

\[
\begin{aligned}
|A\cup B\cup C|
={}&|A|+|B|+|C|\\
&-|A\cap B|-|A\cap C|-|B\cap C|\\
&+|A\cap B\cap C|.
\end{aligned}
\]

This formula adds the individual sets, subtracts the pairwise intersections that were overcounted, and then adds back the triple intersection because it was subtracted too many times.

## 12. Distinguishing operations and common mistakes

| Operation | Question to ask | Common mistake |
|---|---|---|
| \(A\cup B\) | Does the element belong to \(A\) or \(B\)? | Taking only common elements |
| \(A\cap B\) | Is the element present in both? | Taking all elements of both sets |
| \(A\setminus B\) | Belongs to \(A\) but not \(B\)? | Reversing the order to \(B\setminus A\) |
| \(A^c\) | Belongs to \(U\) but not \(A\)? | Failing to specify the universal set |

Some notes:

- Union and intersection are commutative; set difference is not.
- \(A\setminus B\) does not mean deleting set \(B\) from a stored set in place; it is an operation that produces a result set containing the elements satisfying the condition.
- The complement always depends on the universal set. Writing \(A^c\) without context about \(U\) can cause ambiguity.
- In a set, duplicate elements appear only once. If occurrences need to be preserved, a multiset or list must be used instead of an ordinary set.
- De Morgan's laws turn union into intersection and vice versa when taking the complement; do not just add negation to each element of the expression.

## 13. Self-check exercises

Given the universal set:

\[
U=\{1,2,3,4,5,6,7,8,9,10\},
\]

and:

\[
A=\{1,2,3,4,5,6\},\qquad B=\{2,4,6,8\}.
\]

**Exercise 1.** Compute \(A\cup B\) and \(A\cap B\).

**Exercise 2.** Compute \(A\setminus B\) and \(B\setminus A\). Are the two results equal?

**Exercise 3.** Compute \(A^c\) and \(B^c\) in \(U\).

**Exercise 4.** Verify De Morgan's law \((A\cup B)^c=A^c\cap B^c\) by listing both sides.

**Exercise 5.** A class has \(30\) students; \(18\) study Java, \(16\) study Python, and \(10\) study both. How many students study at least one of the two languages? How many study neither of those two languages?

### Suggested answers

1. \(A\cup B=\{1,2,3,4,5,6,8\}\); \(A\cap B=\{2,4,6\}\).
2. \(A\setminus B=\{1,3,5\}\); \(B\setminus A=\{8\}\). The two sets are not equal.
3. \(A^c=\{7,8,9,10\}\); \(B^c=\{1,3,5,7,9,10\}\).
4. \((A\cup B)^c=\{7,9,10\}\) and \(A^c\cap B^c=\{7,9,10\}\), so the two sides are equal.
5. The number of students studying at least one language is \(18+16-10=24\). The number of students studying neither language is \(30-24=6\).

## Conclusion

Union takes elements belonging to at least one set, intersection takes common elements, set difference keeps elements of the first set after removing elements belonging to the second set, and complement takes elements in the universal set that do not belong to the set under consideration. These operations relate directly to disjunction, conjunction, and negation in logic. By properly identifying the domain, membership conditions, and algebraic laws, we can transform set expressions, verify properties, count elements, and model data-filtering operations in computer science.