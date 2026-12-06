# Sets, elements, and set specification notations

In **Computer Science Mathematical Foundations**, sets are one of the fundamental structures for describing data, value domains, and groups of objects processed by algorithms. Sets allow us to state clearly whether an object belongs to a group, which elements make up a group, and whether one group lies completely inside another. These concepts form the foundation for logic, relations, functions, graphs, databases, and many discrete mathematical structures.

This lesson introduces sets, elements, membership and non-membership notation, the empty set, subsets, set equality, and ways of describing sets using roster notation, verbal descriptions, or set-builder conditions. We also practice converting between different notations and recognizing common errors when using set notation.

## 1. Sets and elements

A **set** is a well-defined collection of objects called **elements** (or members) of that set. Objects can be numbers, characters, strings, users, files, graph vertices, or other mathematical objects.

For example, the set of positive integers less than 5 can be written as:

\[
A=\{1,2,3,4\}.
\]

The numbers 1, 2, 3, and 4 are elements of \(A\). The number 5 is not an element of \(A\).

Notation:

- \(x\in A\): \(x\) belongs to the set \(A\).
- \(x\notin A\): \(x\) does not belong to the set \(A\).

With the example above:

\[
3\in A,\qquad 5\notin A.
\]

The symbol \(\in\) describes the relationship between an object and a set. It is not a greater-than/less-than comparison and does not mean that two objects are equal.

### Sets do not record order or duplicate elements

In the standard mathematical definition, the order in which elements are listed does not change the set, and an element is counted only once. Therefore:

\[
\{1,2,3\}=\{3,2,1\}=\{1,1,2,3\}.
\]

All three ways of writing represent the same set. This differs from a list or sequence in programming, where order and number of occurrences usually have meaning.

For example, the list `[1, 1, 2, 3]` has four positions and contains the number 1 twice, whereas the set `{1, 1, 2, 3}` has only three distinct elements: 1, 2, and 3.

### An element can be a set

An element of a set can also be another set. We must distinguish:

\[
2\in\{1,2,3\}
\]

from:

\[
\{2\}\in\{\{1\},\{2\},\{3\}\}.
\]

In the second expression, `{2}` is an element of the outer set. Meanwhile, `2` is not a direct element of that outer set. Nested curly braces represent different levels of structure.

## 2. How is a set defined?

A set must be described clearly enough to determine whether an object belongs to the set or not. If the criterion is vague, such as "fairly large numbers", we do not yet have a precise mathematical definition because the boundary of the set is unknown.

We usually begin by specifying the **domain of discourse** (universe or domain of discourse). The domain \(U\) is the scope of objects that the problem allows us to consider. Then, a condition can select the elements forming a subset of \(U\).

For example, if \(U=\mathbb{Z}\) is the set of integers, we can define the set of even integers:

\[
E=\{x\in\mathbb{Z}\mid x\text{ is divisible by }2\}.
\]

If we change the domain to natural numbers, the set described also changes. Therefore, when using a condition such as "even number", "positive number", or "valid user", it is necessary to state clearly which domain the objects are drawn from.

## 3. Ways to describe a set

There are multiple ways to represent the same set. The choice of notation depends on the number of elements, their pattern, and the intended purpose.

### Listing elements (roster form)

For a finite set with few elements, we can list all elements inside curly braces, separated by commas:

\[
B=\{2,4,6,8,10\}.
\]

This method is intuitive and convenient when we need to see each element exactly. For a set with many elements that follow an easily recognizable pattern, an ellipsis can be used to abbreviate:

\[
C=\{1,2,3,\ldots,100\}.
\]

The ellipsis \(\ldots\) is meaningful only when the continuation pattern is already clear. For example, `{2, 4, 6, ...}` is usually understood as the positive even integers, but if the domain or rule is not stated in an unclear context, the reader may have to guess. For infinite sets, one should combine the ellipsis with a conditional description when needed to avoid ambiguity.

### Verbal description

We can define a set using a sentence stating the criterion for selecting elements:

- \(D\) is the set of all days of the week.
- \(P\) is the set of prime numbers less than 20.
- \(V\) is the set of vertices of a graph.

Verbal descriptions are easy to read, but one should avoid wording without testable criteria. "Nice numbers" or "good users" are not precise enough without a concrete definition for "nice" or "good".

### Set-builder notation

When a set has many elements or is defined by a rule, we use set-builder notation:

\[
S=\{x\in U\mid P(x)\}.
\]

Reading: \(S\) is the set consisting of all elements \(x\) in the domain \(U\) such that the proposition \(P(x)\) is true. The bar \(\mid\) can be read as "such that"; some texts use a colon \(:\) instead.

For example, the set of positive integers less than 6 is:

\[
S=\{x\in\mathbb{Z}\mid 0<x<6\}.
\]

This set is equivalent to the roster form:

\[
S=\{1,2,3,4,5\}.
\]

Another example is the set of squares of natural numbers:

\[
Q=\{n^2\mid n\in\mathbb{N}\}.
\]

Here, each element of \(Q\) is produced by squaring a natural number. One must state the convention for \(\mathbb{N}\) because some texts start from 0 while others start from 1.

### Interval notation

For subsets of real numbers defined by inequalities, interval notation is often concise:

| Notation | Corresponding condition | Meaning |
|---|---|---|
| \((a,b)\) | \(a<x<b\) | Excludes both endpoints |
| \([a,b]\) | \(a\leq x\leq b\) | Includes both endpoints |
| \([a,b)\) | \(a\leq x<b\) | Includes \(a\), excludes \(b\) |
| \((a,b]\) | \(a<x\leq b\) | Excludes \(a\), includes \(b\) |
| \((a,\infty)\) | \(x>a\) | Greater than \(a\), no upper bound |
| \((-\infty,b]\) | \(x\leq b\) | Less than or equal to \(b\), no lower bound |

Square brackets indicate that the finite endpoint is included in the set; parentheses indicate that the endpoint is not included. Infinity is not a real number, so it always goes with a parenthesis.

For example:

\[
\{x\in\mathbb{R}\mid 2\leq x<5\}=[2,5).
\]

Interval notation applies to sets of real numbers. If the domain consists only of integers, the condition \(2\leq x<5\) gives the set `{2, 3, 4}`, not the entire continuous interval `[2, 5)`.

## 4. Empty set and singleton set

The **empty set** is the set with no elements, denoted \(\varnothing\) or `{}`:

\[
\varnothing=\{x\in\mathbb{Z}\mid x^2+1=0\}.
\]

No integer squared plus 1 equals 0, so the described set is the empty set. The empty set is unique: every description with no elements represents the same set \(\varnothing\).

A **singleton** set is a set with exactly one element. For example:

\[
A=\{0\}.
\]

The set `{0}` has one element, which is the number 0; it differs from the empty set because:

\[
0\in\{0\},\qquad 0\notin\varnothing.
\]

One must also distinguish `{∅}` from `∅`: the set `{∅}` has one element, and that element is the empty set; whereas `∅` has no elements at all.

## 5. Subsets and inclusion relation

A set \(A\) is a **subset** of a set \(B\) if every element of \(A\) also belongs to \(B\). Notation:

\[
A\subseteq B.
\]

Formal definition:

\[
A\subseteq B\iff \forall x\,(x\in A\rightarrow x\in B).
\]

For example, with \(A=\{1,2\}\) and \(B=\{1,2,3\}\), we have \(A\subseteq B\) because both 1 and 2 belong to \(B\).

If \(A\subseteq B\) and \(A\neq B\), we say \(A\) is a **proper subset** of \(B\), commonly denoted \(A\subsetneq B\).

Every set is a subset of itself:

\[
A\subseteq A.
\]

The empty set is a subset of every set:

\[
\varnothing\subseteq A.
\]

This is true because there is no element of the empty set that violates the condition "every element of \(\varnothing\) belongs to \(A\)". In logic, a universal statement with an antecedent having no true instances is considered vacuously true.

### Distinguishing membership and subset

The two symbols \(\in\) and \(\subseteq\) express two different relations:

- \(x\in A\) states that \(x\) is a direct element of \(A\).
- \(A\subseteq B\) states that every element of \(A\) is also an element of \(B\).

For example, with \(A=\{1,2\}\) and \(B=\{1,2,3\}\):

\[
1\in A,\qquad A\subseteq B.
\]

The expression \(A\in B\) is false in this example because \(B\) contains the numbers 1, 2, 3, rather than containing the set `{1,2}` as a direct element.

However, if \(C=\{\{1,2\},3\}\), then \(A\in C\) is true, because the entire set `{1,2}` is an element of \(C\). One cannot replace \(\in\) with \(\subseteq\) simply because an object has the form of a set.

## 6. Equality between two sets

Two sets are equal when they have the exact same elements. Notation:

\[
A=B\iff \forall x\,(x\in A\leftrightarrow x\in B).
\]

In other words, every element of \(A\) belongs to \(B\) and every element of \(B\) also belongs to \(A\). A common way to prove set equality is to prove two directions of inclusion:

\[
A\subseteq B\quad\text{and}\quad B\subseteq A.
\]

From that, conclude \(A=B\).

### Example of proving two descriptions give the same set

Let:

\[
A=\{x\in\mathbb{Z}\mid 0<x<4\},\qquad B=\{1,2,3\}.
\]

We prove \(A=B\):

- If \(x\in A\), then \(x\) is an integer satisfying \(0<x<4\). The integers satisfying this condition can only be 1, 2, or 3, so \(x\in B\). Hence \(A\subseteq B\).
- If \(x\in B\), then \(x\) equals 1, 2, or 3. Each value is an integer greater than 0 and less than 4, so \(x\in A\). Hence \(B\subseteq A\).

Both directions of inclusion are true, so \(A=B\).

This proof technique is especially useful when one set is described by a condition and the other by listing elements, or when proving two set expressions equivalent.

## 7. Size of a set

For a finite set \(A\), the **cardinality** is the number of distinct elements in the set, denoted \(|A|\) or \(\#A\):

\[
A=\{a,b,c\}\quad\Rightarrow\quad |A|=3.
\]

If an element appears multiple times in the notation, it is still counted only once. Therefore:

\[
|\{1,1,2,2,3\}|=3.
\]

The empty set has cardinality 0; a singleton set has cardinality 1:

\[
|\varnothing|=0,\qquad |\{x\}|=1.
\]

For infinite sets, it is not possible to count all elements using a finite non-negative integer. For instance, \(\mathbb{N}\) and \(\mathbb{Z}\) are both infinite sets. The theory of cardinality of infinite sets distinguishes different sizes of infinity; this topic requires deeper concepts such as one-to-one mappings and bijections.

In computer science, set cardinality often represents the number of states, number of distinct keys, number of vertices in a graph, or number of possible input values. When using the notation \(|A|\), one must know that \(A\) is a set, not a list with duplicate elements.

## 8. Converting between notations

An important skill is reading one representation and converting it to another without changing the set being described.

| Notation | Example | Equivalent representation |
|---|---|---|
| Verbal | Even integers from 0 to 8 | \(\{0,2,4,6,8\}\) |
| Roster | \(\{1,3,5,7\}\) | \(\{x\in\mathbb{Z}\mid 1\leq x\leq 7,\ x\text{ is odd}\}\) |
| Set-builder | \(\{x\in\mathbb{Z}\mid x^2=9\}\) | \(\{-3,3\}\) |
| Interval | \([0,1)\) | \(\{x\in\mathbb{R}\mid 0\leq x<1\}\) |

When converting, one must preserve the domain. For example:

\[
\{x\in\mathbb{Z}\mid 0<x<4\}=\{1,2,3\},
\]

but:

\[
\{x\in\mathbb{R}\mid 0<x<4\}
\]

contains infinitely many real numbers between 0 and 4. Omitting the domain notation \(\mathbb{Z}\) or \(\mathbb{R}\) can completely change the set.

### Example: set of valid status codes

Suppose a protocol uses integer codes from 100 to 599. We can describe the set of valid codes verbally:

"The set of integers from 100 to 599, inclusive of both endpoints."

Using set-builder notation:

\[
Status=\{s\in\mathbb{Z}\mid 100\leq s\leq 599\}.
\]

Using an integer range or abbreviated roster form:

\[
Status=\{100,101,102,\ldots,599\}.
\]

All three descriptions have the same meaning. If the domain were real numbers, then the interval `[100,599]` would contain decimal values, which does not fit the assumption that status codes are integers.

## 9. Applications of sets in computer science

Sets appear in many data models and algorithms:

- **Input domain:** the set of values accepted by a function or algorithm, such as the set of non-negative integers.
- **State set:** the set of all valid states of a system or state machine.
- **User set:** the set of authenticated accounts, active accounts, or accounts with a specific role.
- **Graphs:** a vertex set \(V\) and an edge set \(E\) are used to define a graph \(G=(V,E)\).
- **Result set:** the set of values a function can produce or a query can return.

For example, if \(U\) is the set of all accounts and \(Active(x)\) is the condition that an account is active, the set of active accounts is defined as:

\[
A=\{x\in U\mid Active(x)\}.
\]

If \(Admin(x)\) denotes an account with an administrator role, we have:

\[
Admins=\{x\in U\mid Admin(x)\}.
\]

These two sets may intersect, or one set may be a subset of the other, depending on the system's authorization rules. We need to define conditions clearly so that those relations can be checked.

In programming, the `set` type in some languages implements the idea of a set: it does not store duplicate elements and usually supports checking whether an element belongs to the set. The implementation structure may have specific rules regarding data types, hashability, or iteration order; those implementation rules do not change the mathematical meaning of a set.

## 10. Common mistakes when describing sets

| Mistake | Correct understanding |
|---|---|
| Thinking the listing order changes the set | \(\{1,2,3\}=\{3,2,1\}\). |
| Counting duplicate elements multiple times | A set keeps only distinct elements; `{1,1,2}` has cardinality 2. |
| Confusing \(x\in A\) with \(A\subseteq B\) | One is an element membership relation, the other is an inclusion relation between two sets. |
| Confusing \(\varnothing\) with \(\{\varnothing\}\) | The empty set has no elements; the set containing the empty set has exactly one element. |
| Ignoring the domain of definition | The same condition can produce different sets over integers and real numbers. |
| Using an ellipsis without a clear pattern | The reader does not know how subsequent elements are determined. |
| Using vague criteria | A set needs a testable condition to determine whether an object belongs to the set. |

## 11. Self-check

**Question 1.** Do the two notations \(\{1,2,2,3\}\) and \(\{3,2,1\}\) represent the same set? Why?

**Hint:** Yes. Order does not matter and duplicate elements are counted only once; both sets have the elements 1, 2, 3.

**Question 2.** For \(A=\{a,b\}\), which expression is true: \(a\in A\), \(\{a\}\in A\), or \(\{a\}\subseteq A\)?

**Hint:** \(a\in A\) is true; \(\{a\}\in A\) is false if `A` contains only the two elements `a` and `b`; \(\{a\}\subseteq A\) is true because the single element of `{a}` belongs to `A`.

**Question 3.** Write the set of integers from -2 to 2 using set-builder notation and roster notation.

**Hint:** \(\{x\in\mathbb{Z}\mid -2\leq x\leq 2\}=\{-2,-1,0,1,2\}\).

**Question 4.** How many elements does the set \(\{x\in\mathbb{Z}\mid x^2=2\}\) have?

**Hint:** No integer squared equals 2, so this is the empty set and has cardinality 0.

**Question 5.** If \(A\subseteq B\) and \(B\subseteq A\), what can we conclude?

**Hint:** The two sets have the same elements, so \(A=B\).

**Question 6.** Why is it necessary to specify the domain clearly when describing \(\{x\mid 0<x<1\}\)?

**Hint:** If the domain is integers, the set is empty; if the domain is real numbers, the set contains all real numbers between 0 and 1. The domain determines the values being considered.

## 12. Connection to upcoming topics

Sets provide the language for specifying variable domains, groups of objects, and membership conditions. Relations are built from pairs of elements in a Cartesian product; functions are a form of relation with a rule assigning a unique output; graphs are described by a set of vertices and a set of edges. In logic, statements about all elements or at least one element are expressed using quantifiers over a set domain.

When modeling a problem, determine the domain first, clearly state the condition for selecting elements, and check whether the membership, subset, and equality symbols are being used in their proper roles. An accurate set definition gives subsequent reasoning steps and algorithms a clear foundation.