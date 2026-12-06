# Binary relations as sets of ordered pairs

In computer science, many problems need to describe relationships between objects: which user owns which resource, which city connects to which city, which course is a prerequisite for which course, or which programming languages an employee knows. A unified way to model these is to use a **binary relation** and represent that relation as a set of ordered pairs.

A binary relation connects one object with another object. When each pair is written in the order \((a,b)\), the first and second positions have distinct roles. This helps describe directed relations, query data, and build structures such as graphs. This lesson lays the foundation for studying properties of relations and how to use them to model problems in the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module.

## 1. Ordered pairs

An **ordered pair** consists of two components written as \((a,b)\). The first component is \(a\), and the second component is \(b\). The order is significant:

\[
(a,b)=(c,d)\iff a=c\land b=d
\]

Therefore, in general:

\[
(a,b)\ne(b,a)\quad\text{when }a\ne b
\]

For example, the pair \((\text{Lan},\text{Python})\) may represent that Lan knows Python. The pair \((\text{Python},\text{Lan})\) has the two components in reversed positions and does not carry the same meaning.

An ordered pair differs from a two-element set:

- The set \(\{a,b\}\) does not distinguish order and does not record the multiplicity of elements.
- The pair \((a,b)\) distinguishes the first and second positions.
- If \(a=b\), the pair \((a,a)\) is still a valid ordered pair.

Therefore, when describing a relation, one must not arbitrarily swap the positions of the two components of a pair.

## 2. Cartesian product

Given two sets \(A\) and \(B\). The **Cartesian product** of \(A\) and \(B\), denoted \(A\times B\), is the set of all ordered pairs whose first component belongs to \(A\) and whose second component belongs to \(B\):

\[
A\times B=\{(a,b)\mid a\in A,\ b\in B\}
\]

For example, let:

\[
A=\{\text{An},\text{Binh}\},\qquad
B=\{\text{Java},\text{Python}\}
\]

Then:

\[
\begin{aligned}
A\times B=\{&
(\text{An},\text{Java}),
(\text{An},\text{Python}),\\
&(\text{Binh},\text{Java}),
(\text{Binh},\text{Python})\}
\end{aligned}
\]

There are four pairs because each element of \(A\) is paired with each element of \(B\).

If \(A\) and \(B\) are finite sets, then:

\[
|A\times B|=|A|\cdot|B|
\]

In the example above, \(|A|=2\) and \(|B|=2\), so \(|A\times B|=4\).

Some properties to remember:

- \(A\times B\) is in general different from \(B\times A\), because the positions of the two components differ.
- If \(A=\varnothing\) or \(B=\varnothing\), then \(A\times B=\varnothing\).
- \(A\times A\) consists of pairs in which both components belong to the same set \(A\).

The Cartesian product determines all possible pairs. A relation selects some pairs from that set to represent the relationships actually of interest.

## 3. Definition of a binary relation

Given two sets \(A\) and \(B\). A **binary relation from \(A\) to \(B\)** is a subset of the Cartesian product:

\[
R\subseteq A\times B
\]

Each element of \(R\) is an ordered pair \((a,b)\). Having \((a,b)\in R\) means that object \(a\) has the defined relation with object \(b\).

We can write:

\[
aRb\iff(a,b)\in R
\]

The notation \(aRb\) is a shorthand for the pair \((a,b)\) belonging to the relation \(R\). The specific notation may vary depending on the problem, such as \(a\le b\), \(u\to v\), or \(Owns(u,r)\).

### 3.1. Example: employees and skills

Suppose:

\[
A=\{\text{An},\text{Binh},\text{Chi}\}
\]

is the set of employees, and:

\[
B=\{\text{Java},\text{Python},\text{SQL}\}
\]

is the set of skills. Define the relation \(R\) by the statement “employee knows skill”:

\[
R=\{
(\text{An},\text{Java}),
(\text{An},\text{SQL}),
(\text{Binh},\text{Python}),
(\text{Chi},\text{Java})
\}
\]

Then:

- \((\text{An},\text{Java})\in R\): An knows Java.
- \((\text{Binh},\text{SQL})\notin R\): according to the model’s data, Binh is not recorded as knowing SQL.
- \((\text{Python},\text{Binh})\) does not belong to \(A\times B\), because the first component must be an employee and the second component must be a skill.

The set \(A\times B\) contains all possible pairings of employees with skills; \(R\) contains only the pairs confirmed in the model.

### 3.2. Relation on a set

When the source and target sets are the same, the relation is called a **binary relation on \(A\)**:

\[
R\subseteq A\times A
\]

For example, on a set of tasks \(A\), define \(aRb\) to mean “task \(a\) must be completed before task \(b\)”. Some pairs might be:

\[
R=\{(T_1,T_2),(T_1,T_3),(T_2,T_4)\}
\]

This is a directed relation: \((T_1,T_2)\) expresses an order from \(T_1\) to \(T_2\). One cannot automatically infer that \((T_2,T_1)\) also belongs to the relation.

A relation on \(A\) may contain a pair \((a,a)\), called a self-relating pair. Whether this pair is allowed to appear depends on the meaning of the relation. For example, the relation “has the same ID as” may contain \((a,a)\), whereas the relation “must be completed before itself” usually should not contain such a pair.

## 4. Relations defined by a condition

It is not always necessary to list every pair. We can define a relation using a condition:

\[
R=\{(a,b)\in A\times B\mid P(a,b)\}
\]

where \(P(a,b)\) is a proposition describing when the pair \((a,b)\) is included in the relation.

For example, on the set of integers \(\mathbb{Z}\), define:

\[
R=\{(a,b)\in\mathbb{Z}\times\mathbb{Z}\mid a\le b\}
\]

Then \(aRb\) means \(a\le b\). Some pairs in the relation are \((-2,0)\), \((3,3)\), \((1,5)\). The pair \((5,1)\) does not belong to the relation because \(5\le1\) is false.

Another example on the set of positive integers:

\[
R=\{(a,b)\in\mathbb{Z}_{>0}\times\mathbb{Z}_{>0}\mid a\text{ is a divisor of }b\}
\]

By the definition of divisibility, \((a,b)\in R\) when there exists an integer \(k\) such that \(b=ak\), meaning \(b\) is divisible by \(a\). The condition-based notation is suitable when the relation has infinitely many pairs or when we want to make the rule for forming pairs explicit.

### 4.1. Relation as a two-variable predicate

A relation \(R\) can be viewed as a two-variable predicate \(R(a,b)\). Given two objects, the predicate answers whether that pair belongs to the relation:

\[
R(a,b)=
\begin{cases}
\text{true}, & (a,b)\in R\\
\text{false}, & (a,b)\notin R
\end{cases}
\]

This perspective connects relations to predicate logic. For example, the statement “every task has a non-empty identifier” is a single-variable property; whereas “task \(a\) depends on task \(b\)” is a two-variable relation.

When defining a relation, one should clearly state the domain of each variable and the meaning of the order in the pair. The same set of pairs with a different interpretation can lead to a different model.

## 5. Domain and range of a relation

Let \(R\subseteq A\times B\).

The **domain** of the relation is the set of elements of \(A\) that appear in the first position in at least one pair of \(R\):

\[
\operatorname{dom}(R)=
\{a\in A\mid \exists b\in B,\ (a,b)\in R\}
\]

The **range** (or image of the relation) is the set of elements of \(B\) that appear in the second position in at least one pair:

\[
\operatorname{ran}(R)=
\{b\in B\mid \exists a\in A,\ (a,b)\in R\}
\]

With the employee and skill example:

\[
R=\{
(\text{An},\text{Java}),
(\text{An},\text{SQL}),
(\text{Binh},\text{Python}),
(\text{Chi},\text{Java})
\}
\]

we have:

\[
\operatorname{dom}(R)=\{\text{An},\text{Binh},\text{Chi}\}
\]

and:

\[
\operatorname{ran}(R)=\{\text{Java},\text{Python},\text{SQL}\}
\]

In this example, every employee appears in at least one pair. If an employee with no recorded skills is added to \(A\), that person still belongs to the source set \(A\), but does not belong to \(\operatorname{dom}(R)\).

It is necessary to distinguish:

- \(A\): the declared source set.
- \(B\): the declared target set.
- \(\operatorname{dom}(R)\): the source elements that actually participate in at least one pair.
- \(\operatorname{ran}(R)\): the target elements that actually appear in at least one pair.

We always have:

\[
\operatorname{dom}(R)\subseteq A,\qquad
\operatorname{ran}(R)\subseteq B
\]

If \(R=\varnothing\), both the domain and the range are the empty set.

## 6. Representing a relation as a set of pairs

The most direct representation is to list the pairs belonging to the relation:

\[
R=\{(a_1,b_1),(a_2,b_2),\ldots,(a_m,b_m)\}
\]

This approach is suitable for finite relations and makes each individual relationship clear. For example:

\[
R=\{(1,2),(1,3),(2,3)\}
\]

If the underlying set is \(A=\{1,2,3\}\), we can read the pairs as arrows \(1\to2\), \(1\to3\), and \(2\to3\).

Because \(R\) is a set:

- A pair is not counted multiple times.
- The order of the two components within a pair is preserved.
- Two pairs \((a,b)\) and \((b,a)\) are two distinct elements if \(a\ne b\).
- A relation may be the empty set or equal to the entire Cartesian product.

If a data source allows recording multiple identical rows, one must distinguish a bag-based data table from a set-based mathematical relation. In the set model, duplicate pairs are treated as a single element.

## 7. Representation using a relation table

For a relation from \(A\) to \(B\), one can construct a table with two columns corresponding to the two sets. Each row is a pair belonging to the relation.

For example:

| Employee | Skill |
|---|---|
| An | Java |
| An | SQL |
| Binh | Python |
| Chi | Java |

This table represents the exact set of pairs \(R\) stated earlier. An employee may appear in multiple rows because they may be related to multiple skills. A skill may also appear in multiple rows because multiple employees may know that same skill.

A relation table is a familiar representation in relational databases. A junction table can store pairs of foreign keys to express a many-to-many relationship between two entities. For example, the table EmployeeSkill may contain employee_id and skill_id; each row corresponds to an employee-skill pair.

In the mathematical model, the two columns must be interpreted according to the exact domains and order. If the two columns are swapped, we are representing the inverse relation rather than keeping the original interpretation.

## 8. Representation using a matrix

When \(A\) and \(B\) are finite, a relation \(R\subseteq A\times B\) can be represented by a Boolean matrix. Choose an ordering of the elements:

\[
A=\{a_1,\ldots,a_m\},\qquad
B=\{b_1,\ldots,b_n\}
\]

Define the \(m\times n\) matrix \(M_R\):

\[
(M_R)_{ij}=
\begin{cases}
1,&(a_i,b_j)\in R\\
0,&(a_i,b_j)\notin R
\end{cases}
\]

For the employee-skill relation, choose the row order An, Binh, Chi and the column order Java, Python, SQL:

\[
M_R=
\begin{bmatrix}
1&0&1\\
0&1&0\\
1&0&0
\end{bmatrix}
\]

How to read the matrix:

- The row for An is \([1,0,1]\): An knows Java and SQL.
- The row for Binh is \([0,1,0]\): Binh knows Python.
- The Java column has two 1s: two employees are recorded as knowing Java.
- The entry at row Chi, column SQL is 0: the pair \((\text{Chi},\text{SQL})\) does not belong to the relation.

A matrix saves representation space when many pairs within a finite domain need to be checked. However, the row and column orderings must be stated explicitly; otherwise, it is impossible to determine which pair each entry corresponds to.

For a relation on the same set \(A\), the matrix is square of size \(|A|\times|A|\). The entries on the main diagonal correspond to the self-relating pairs \((a,a)\).

## 9. Representation using a directed graph

When \(R\subseteq A\times A\), we can view each element of \(A\) as a vertex and each pair \((a,b)\in R\) as a directed edge from \(a\) to \(b\). This structure is a directed graph:

\[
G=(A,R)
\]

For example:

\[
A=\{1,2,3\},\qquad
R=\{(1,2),(1,3),(2,3)\}
\]

can be represented as follows:

~~~text
1 ----> 2
 \       |
  \      v
   ----> 3
~~~

The arrow indicates the direction of the ordered pair. Having the edge \(1\to2\) does not mean there is an edge \(2\to1\). If \((a,a)\in R\), the graph has a self-loop at vertex \(a\).

If the relation is between two different sets \(A\) and \(B\), it can be represented by a bipartite graph: the vertices of \(A\) lie on one side, the vertices of \(B\) lie on the other side, and each pair creates an edge connecting from the \(A\) side to the \(B\) side. One should not treat a relation between two different domains as a directed graph on a single vertex set unless the two domains have been meaningfully unified.

A graph is suitable when one wants to observe connection structures, paths, dependencies, and connectivity. A matrix is suitable when one wants to check the existence of an edge by index lookup. A set of pairs is suitable when one needs to represent the exact list of relationships.

## 10. Inverse relation

Let \(R\subseteq A\times B\). The **inverse relation** of \(R\), denoted \(R^{-1}\), is formed by swapping the two components in each pair:

\[
R^{-1}=\{(b,a)\mid(a,b)\in R\}
\]

Then:

\[
R^{-1}\subseteq B\times A
\]

For the employee-skill relation, \(R\) answers the question “which skills does an employee know?”. The inverse relation answers “which employees know a skill?”.

If:

\[
R=\{
(\text{An},\text{Java}),
(\text{An},\text{SQL}),
(\text{Binh},\text{Python})
\}
\]

then:

\[
R^{-1}=\{
(\text{Java},\text{An}),
(\text{SQL},\text{An}),
(\text{Python},\text{Binh})
\}
\]

Some properties:

\[
(R^{-1})^{-1}=R
\]

If the matrix of \(R\) is \(M_R\), then the matrix of the inverse relation is the transpose matrix:

\[
M_{R^{-1}}=M_R^{T}
\]

with the row and column orderings swapped accordingly.

The inverse relation does not assert that the original relation is symmetric. It is simply a new relation obtained by reversing each pair.

## 11. Distinguishing relations from functions

A function \(f:A\to B\) can also be viewed as a special relation:

\[
R_f=\{(a,f(a))\mid a\in A\}
\]

The difference is that a function must assign to **each** input element in \(A\) **exactly one** output element in \(B\).

For a general relation \(R\subseteq A\times B\):

- An element \(a\in A\) may be related to no element in \(B\).
- An element \(a\in A\) may be related to multiple different elements in \(B\).
- Multiple elements of \(A\) may be related to the same element of \(B\).

For example, the relation “employee knows skill” is usually not a function because one employee can know multiple skills. An employee might also have no recorded skills yet.

Conversely, the relation “each employee has exactly one employee ID” can be represented by a function from the set of employees to the set of IDs, provided each employee is assigned exactly one ID. If IDs are also required not to be duplicated across employees, injectivity is additionally needed; that condition is not automatically included in the definition of a function.

Therefore, every function is a binary relation under the set-of-pairs representation, but not every binary relation is a function.

## 12. Example of modeling a task dependency relation

Suppose a software build system has the tasks:

\[
T=\{\text{Analysis},\text{Design},\text{Programming},\text{Testing}\}
\]

Define \(aRb\) to mean “task \(a\) must be completed before task \(b\)”. The relation could be:

\[
\begin{aligned}
R=\{&
(\text{Analysis},\text{Design}),\\
&(\text{Design},\text{Programming}),\\
&(\text{Programming},\text{Testing})
\}
\end{aligned}
\]

From this set of pairs, we can:

- Identify which tasks have dependent work following them.
- Find which tasks need to be completed before a specific task.
- Represent the relation as a directed graph to observe the dependency chain.
- Use a matrix to directly check whether a dependency pair exists.

It is important to distinguish declared relations from relations inferred across multiple steps. For example, the set of pairs above does not directly contain \((\text{Analysis},\text{Testing})\), but it can be inferred that Analysis precedes Testing through the dependency chain. Adding inferred pairs is a different relation construction operation, usually related to transitive closure; one should not arbitrarily add them while describing the initial set of pairs.

## 13. Basic operations on relations

Because a relation is a set of ordered pairs, we can use set operations to manipulate relations, provided the relations have the same source and target domain types.

If \(R,S\subseteq A\times B\), we have:

- **Union:** \(R\cup S\) contains pairs belonging to \(R\) or \(S\).
- **Intersection:** \(R\cap S\) contains pairs belonging to both \(R\) and \(S\).
- **Difference:** \(R\setminus S\) contains pairs belonging to \(R\) but not to \(S\).
- **Inclusion:** \(R\subseteq S\) when every pair of \(R\) also belongs to \(S\).

For example, let \(R=\{(u,\text{Java})\mid u\text{ knows Java}\}\) and \(S=\{(u,\text{Python})\mid u\text{ knows Python}\}\), both subsets of the product employees \(\times\) skills. Then \(R\cup S\) contains the employee-skill pairs belonging to at least one of the two relations. Because the skill components of the two relations are different, \(R\cap S\) is empty. To find employees who know both Java and Python, one needs to take the domain of each relation and intersect those two sets of employees.

This point shows that one must check the types of the pairs before applying operations. Relations with different source or target domains cannot be arbitrarily combined as if they belonged to the same Cartesian product.

## 14. Common mistakes

1. **Reversing the order in a pair:** \((a,b)\) and \((b,a)\) generally represent two different relationships.
2. **Confusing an ordered pair with a two-element set:** the set \(\{a,b\}\) cannot replace the pair \((a,b)\).
3. **Forgetting the source and target domains:** a relation \(R\subseteq A\times B\) only contains pairs with the first component in \(A\) and the second component in \(B\).
4. **Confusing the target set with the range:** \(B\) may contain elements that do not appear in any pair; \(\operatorname{ran}(R)\) consists only of elements that actually appear.
5. **Assuming every input has only one output:** that is a condition for a function, not for a general relation.
6. **Overlooking self-relating pairs:** \((a,a)\) may belong to the relation if the definition allows it.
7. **Reading a matrix without knowing the ordering:** changing the order of rows or columns alters the interpretation of each entry.
8. **Treating the inverse relation as symmetry:** reversing every pair produces \(R^{-1}\), but does not mean \(R=R^{-1}\).
9. **Adding inferred pairs unprompted:** a relation only contains the pairs defined or listed; pairs inferred through a chain require an additional construction step.

## 15. Procedure for building and checking a binary relation

When modeling a relationship, follow these steps:

1. **Identify the two domains:** the source set \(A\) and the target set \(B\).
2. **State the meaning of the order:** what types of objects the first and second components of a pair represent.
3. **Define the membership condition:** write \(aRb\) in words or as a predicate \(P(a,b)\).
4. **Check pair validity:** ensure every pair belongs to \(A\times B\).
5. **Construct the set of pairs:** list the relationships or describe them with a set condition.
6. **Compute the domain and range:** find the elements that actually appear in each position.
7. **Choose an appropriate representation:** set of pairs, table, matrix, or graph.
8. **Check edge cases:** empty relation, full relation, self-relating pairs, and reversed pairs.
9. **Distinguish from a function:** check whether each input has exactly one output if the problem requires a function.

## Conclusion

A binary relation from \(A\) to \(B\) is a subset of the Cartesian product \(A\times B\). Each ordered pair \((a,b)\) records a relationship from object \(a\) in the source domain to object \(b\) in the target domain. From the set of pairs, we determine the domain and range and can construct equivalent representations using tables, matrices, or graphs.

A general relation allows an object to be related to zero, one, or multiple other objects, whereas a function requires exactly one output for each input. Properly identifying the two domains, preserving pair order, and distinguishing declared relationships from inferred ones form the foundation for modeling data, dependencies, and graph structures in computer science.
