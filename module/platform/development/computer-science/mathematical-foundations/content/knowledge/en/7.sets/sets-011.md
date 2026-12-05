# Venn diagrams and limits of visual intuition

Sets are usually described with symbols, but when comparing multiple groups of objects, a drawing can help us quickly see the shared part, the distinct parts, and the part outside the groups. A **Venn diagram** represents sets by closed regions lying inside a universal region. Overlapping regions represent elements belonging to multiple sets simultaneously; a region belonging to only one set represents elements exclusive to that set.

In computer science, Venn diagrams assist in modeling data groups, filter conditions, access permissions, object classification, and checking set operations. However, a drawing only depicts membership and intersection relations in an intuitive way. It does not prove an identity by itself, does not accurately encode quantities by area, and cannot replace definitions or mathematical reasoning.

## 1. Universal set and how sets are represented

### 1.1. Universal set

The **universal set**, usually denoted \(U\), is the set of all objects under consideration in a specific problem. Subsets are drawn inside this region.

For example, when surveying students in a class, we can set:

\[
U=\{x\mid x\text{ is a student in the class}\}.
\]

Let:

- \(A\): students who know Python.
- \(B\): students who know Java.

Then \(A\subseteq U\) and \(B\subseteq U\). A student belonging to \(A\cap B\) knows both Python and Java; a student lying outside both sets knows neither of the two languages under consideration.

The universal set depends on the question. If we change from "students in the class" to "all students in the university", the set \(U\) changes, which also changes how the complement is interpreted.

### 1.2. Sets drawn as regions

In a Venn diagram:

- A rectangle usually represents the universal set \(U\).
- Each closed curve represents a subset such as \(A\), \(B\), or \(C\).
- A point lying inside the region of a set represents an element belonging to that set.
- Overlapping regions represent elements belonging simultaneously to multiple sets.
- The region inside \(U\) but outside all drawn sets represents the complement of the union of those sets.

Drawings do not require the regions to be circles. Circles are simply a common convention because they are easy to recognize.

### 1.3. A diagram must be tied to a specific question

Before drawing, one must determine:

1. Which objects are being considered?
2. Which set represents each attribute or group?
3. Can an element belong to multiple sets at the same time?
4. Do we need to represent elements belonging to none of the sets under consideration?

If the universal set or the meaning of the sets is unclear, the drawing may look neat yet fail to answer the question accurately.

## 2. Venn diagrams with two sets

### 2.1. Four membership regions

With two sets \(A\) and \(B\) in \(U\), every element of \(U\) belongs to exactly one of four regions:

| Region | Membership condition | Meaning |
|---|---|---|
| Only \(A\) | \(A\cap B^c\), or \(A\setminus B\) | Belongs to \(A\), does not belong to \(B\) |
| Both | \(A\cap B\) | Belongs simultaneously to \(A\) and \(B\) |
| Only \(B\) | \(A^c\cap B\), or \(B\setminus A\) | Belongs to \(B\), does not belong to \(A\) |
| Outside both | \(A^c\cap B^c\) | Does not belong to \(A\) and does not belong to \(B\) |

Here \(A^c=U\setminus A\) is the complement of \(A\) relative to the universal set \(U\).

### 2.2. Union of two sets

The union \(A\cup B\) consists of elements belonging to \(A\), belonging to \(B\), or belonging to both:

\[
A\cup B=\{x\in U\mid x\in A\lor x\in B\}.
\]

On a Venn diagram, shade the entire two regions \(A\) and \(B\), including the overlapping part.

For example, if \(A\) is the group of people who know Python and \(B\) is the group of people who know Java, \(A\cup B\) is the group of people who know at least one of the two languages.

### 2.3. Intersection of two sets

The intersection \(A\cap B\) consists of elements belonging to both \(A\) and \(B\):

\[
A\cap B=\{x\in U\mid x\in A\land x\in B\}.
\]

On the diagram, shade only the overlapping part between the two regions.

In the programming language example, \(A\cap B\) is the group of people who simultaneously know Python and Java.

### 2.4. Set difference

The difference \(A\setminus B\) consists of elements belonging to \(A\) that do not belong to \(B\):

\[
A\setminus B=\{x\in U\mid x\in A\land x\notin B\}.
\]

On the figure, shade the part of \(A\) lying outside \(B\). In general:

\[
A\setminus B\ne B\setminus A.
\]

Set difference is not commutative. For example, people who know Python but not Java differ from people who know Java but not Python.

### 2.5. Complement

The complement of \(A\) is the set of elements in \(U\) that do not belong to \(A\):

\[
A^c=U\setminus A
=\{x\in U\mid x\notin A\}.
\]

On the figure, shade the entire region of \(U\) lying outside \(A\). The complement is always understood relative to a defined universal set. If \(U\) changes, the complement can change even if \(A\) stays the same.

### 2.6. Symmetric difference

The symmetric difference \(A\triangle B\) consists of elements belonging to exactly one of the two sets:

\[
A\triangle B=(A\setminus B)\cup(B\setminus A).
\]

Equivalently:

\[
A\triangle B=(A\cup B)\setminus(A\cap B).
\]

On the diagram, shade the two regions belonging only to \(A\) and only to \(B\), omitting the intersection region.

## 3. Reading and constructing diagrams with three sets

### 3.1. Eight basic regions

With three sets \(A,B,C\), each element of \(U\) is determined by three questions:

- Does it belong to \(A\)?
- Does it belong to \(B\)?
- Does it belong to \(C\)?

Each question has two possibilities: yes or no. Therefore there are \(2^3=8\) membership combinations and eight basic regions:

| Region | Condition |
|---|---|
| Only \(A\) | \(A\cap B^c\cap C^c\) |
| Only \(B\) | \(A^c\cap B\cap C^c\) |
| Only \(C\) | \(A^c\cap B^c\cap C\) |
| \(A,B\), not \(C\) | \(A\cap B\cap C^c\) |
| \(A,C\), not \(B\) | \(A\cap B^c\cap C\) |
| \(B,C\), not \(A\) | \(A^c\cap B\cap C\) |
| All three | \(A\cap B\cap C\) |
| Outside all three | \(A^c\cap B^c\cap C^c\) |

A complete three-set Venn diagram must represent all eight combinations, even those regions that may be empty in a specific problem.

### 3.2. Three-set intersection and three-set union

Three-set intersection:

\[
A\cap B\cap C
\]

consists only of elements belonging to all three sets simultaneously.

Three-set union:

\[
A\cup B\cup C
\]

consists of every element belonging to at least one of the three sets. On the figure, that is all three regions combined, including the pairwise intersections and the triple intersection.

If elements belonging to exactly two sets are needed, one must take the union of the three pairwise intersection regions with the triple intersection removed:

\[
(A\cap B\cap C^c)
\cup(A\cap C\cap B^c)
\cup(B\cap C\cap A^c).
\]

One cannot simply shade \(A\cap B\), \(A\cap C\), \(B\cap C\) and call it "exactly two sets", because the triple intersection region also lies inside each pairwise intersection.

### 3.3. Order of shading regions

When shading an expression with multiple operations, one should convert the expression into membership conditions first:

1. Identify each intersection as an "and" condition.
2. Identify each union as an "or" condition.
3. Identify each complement as a "does not belong to" condition.
4. Check each basic region and verify whether the condition holds.

For example, the expression \(A\cap(B\cup C)\) means the element belongs to \(A\), and at the same time belongs to \(B\) or \(C\). By the distributive law:

\[
A\cap(B\cup C)
=(A\cap B)\cup(A\cap C).
\]

The diagram helps us see that the two ways of shading correspond to the same region, though the identity is still explained by the membership definition or set laws.

## 4. Quantitative example with two sets

Suppose a class has 100 students. Among them:

- 58 students know Python.
- 47 students know Java.
- 25 students know both Python and Java.

Let \(A\) be the set of students who know Python, and \(B\) be the set of students who know Java.

Number of students who know at least one language:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Substituting the numbers:

\[
|A\cup B|=58+47-25=80.
\]

We subtract the intersection once because when adding \(|A|\) and \(|B|\), students who know both were counted twice.

Number of students who know neither of the two languages:

\[
|U\setminus(A\cup B)|=100-80=20.
\]

Number of students who know only Python:

\[
|A\setminus B|=58-25=33.
\]

Number of students who know only Java:

\[
|B\setminus A|=47-25=22.
\]

Checking the sum of the disjoint regions:

\[
33+25+22+20=100.
\]

The Venn diagram helps visualize the four non-overlapping groups once partitioned, while the arithmetic confirms the counts match the data.

## 5. Inclusion-exclusion formula

### 5.1. Two sets

For two finite sets \(A,B\):

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

This is the inclusion-exclusion principle. We add the number of elements of each set and subtract the intersection that was counted twice.

If \(A\cap B=\varnothing\), the two sets are disjoint and:

\[
|A\cup B|=|A|+|B|.
\]

### 5.2. Three sets

For three finite sets:

\[
\begin{aligned}
|A\cup B\cup C|
={}&|A|+|B|+|C|\\
&-|A\cap B|-|A\cap C|-|B\cap C|\\
&+|A\cap B\cap C|.
\end{aligned}
\]

Reason:

- In the first step adding the three sizes, elements belonging to two sets are counted twice and elements belonging to all three are counted three times.
- Subtract the three pairwise intersections to remove overcounting.
- Elements belonging to all three have now been subtracted too many times, so add back the triple intersection once.

### 5.3. Example with three sets

A group has 100 users. Let:

- \(A\): users using operating system X.
- \(B\): users using operating system Y.
- \(C\): users using operating system Z.

Suppose the data gives:

\[
\begin{aligned}
|A|&=50,& |B|&=45,& |C|&=40,\\
|A\cap B|&=20,& |A\cap C|&=18,& |B\cap C|&=15,\\
|A\cap B\cap C|&=8.
\end{aligned}
\]

Number of users using at least one operating system among the three groups:

\[
\begin{aligned}
|A\cup B\cup C|
&=50+45+40-20-18-15+8\\
&=90.
\end{aligned}
\]

Thus there are \(100-90=10\) people belonging to none of the sets.

We can also compute the disjoint regions:

| Region | Calculation | Number of people |
|---|---:|---:|
| Only \(A\) | \(50-20-18+8\) | 20 |
| Only \(B\) | \(45-20-15+8\) | 18 |
| Only \(C\) | \(40-18-15+8\) | 15 |
| \(A,B\), not \(C\) | \(20-8\) | 12 |
| \(A,C\), not \(B\) | \(18-8\) | 10 |
| \(B,C\), not \(A\) | \(15-8\) | 7 |
| All three | Given data | 8 |
| Outside all three | \(100-90\) | 10 |

Check:

\[
20+18+15+12+10+7+8+10=100.
\]

Checking the sum of disjoint regions helps detect addition/subtraction mistakes or misunderstandings of overlapping data.

## 6. Venn diagrams and Euler diagrams

Two types of diagrams are commonly used to illustrate sets:

- **Venn diagram:** represents every possible membership combination among the sets under consideration. For \(n\) sets, conceptually there are \(2^n\) membership regions.
- **Euler diagram:** represents only the intersection relations actually needed in the structure under consideration; regions with no elements may be omitted.

For example, if \(A\subseteq B\), an Euler diagram can draw region \(A\) completely inside region \(B\). That shows the region \(A\setminus B\) is empty.

In a complete Venn diagram for two sets, the combination "belongs to \(A\), does not belong to \(B\)" still has its own structural region, even though that region is empty given \(A\subseteq B\). If nested regions are drawn and impossible regions are omitted, the figure is usually understood as an Euler diagram.

In everyday communication, people sometimes call every set illustration a Venn diagram. When precise reasoning is needed, one should distinguish the two diagram types to avoid confusing "a combination represented as empty" with "a region not drawn".

## 7. Limits of visual intuition

### 7.1. Shape and area do not automatically represent quantity

In a standard Venn diagram, region area is not necessarily proportional to the number of elements. A small overlapping region on paper does not mean the intersection has few elements; a large region does not prove that the set has more elements.

If size is to be represented by area, a dedicated quantitative diagram type must be used with a defined scaling rule. One must not infer counts solely from the visual impression of a Venn drawing.

### 7.2. Drawings do not prove set identities

Two shadings looking identical in a specific drawing can suggest an identity, but a general proof must rely on definitions.

For example, to prove De Morgan's law:

\[
(A\cup B)^c=A^c\cap B^c,
\]

we take an arbitrary \(x\in U\):

\[
\begin{aligned}
x\in(A\cup B)^c
&\leftrightarrow x\notin A\cup B\\
&\leftrightarrow (x\notin A\land x\notin B)\\
&\leftrightarrow (x\in A^c\land x\in B^c)\\
&\leftrightarrow x\in A^c\cap B^c.
\end{aligned}
\]

Because both sides have the same elements, the two sets are equal. A Venn diagram can illustrate both sides as the same region, but the chain of membership equivalences is the general argument.

### 7.3. Hard to read when there are many sets

With \(n\) sets, the number of membership combinations is \(2^n\). As the number of sets increases, the number of regions to distinguish grows exponentially. Drawings with four or five sets often become overlapping, hard to label, and hard to identify regions accurately.

Therefore:

- Two or three sets are usually suitable for visual illustration.
- With many sets, use notation, membership truth tables, or partition tables.
- For counting problems, combine the inclusion-exclusion formula or algebraic methods.

### 7.4. Does not represent internal structure of sets well

A Venn diagram only shows whether elements belong to a set and how sets intersect. It does not inherently show:

- Ordering among elements.
- Dependency relations or directed relations.
- Tree, graph, or string structures.
- Mappings from elements of one set to another.
- Frequency, weights, distances, or numerical attributes of individual elements.

For example, two sets may have the same intersection relation, yet one set has integers as elements while the other has users as elements. The Venn drawings may have the same shape yet fail to convey the nature of the elements.

### 7.5. Unsuitable for reasoning about all infinite sets

A drawing on a finite plane is only a visual model. It cannot fully encode the structure of infinite sets, infinite cardinalities, or one-to-one correspondences between two sets.

For instance, the set of natural numbers and the set of even numbers are both infinite. A Venn diagram can illustrate that even numbers are a subset of natural numbers, but one cannot rely solely on region area to conclude the two sets have the same cardinality. To prove that, one must construct a bijection, for example:

\[
f:\mathbb{N}\rightarrow 2\mathbb{N},\qquad f(n)=2n.
\]

### 7.6. Dependence on the universal set

The complement is always relative to \(U\). Without stating the universal set, a region outside set \(A\) can be misinterpreted.

Example:

- If \(U\) is the students in a class, \(A^c\) is the students in the class not belonging to \(A\).
- If \(U\) is all students in the university, \(A^c\) has a broader scope.

The drawing does not define the universal set by itself; the modeler must state it explicitly.

### 7.7. Empty regions and incomplete data

A drawn region does not mean that region necessarily contains elements. In a Venn diagram, a membership combination can be represented yet be empty under specific facts.

Conversely, when data does not specify whether a region has elements or not, one cannot conclude that the region is empty just because the illustration shows no count.

In particular, in problems with an inclusion relation such as \(A\subseteq B\), the region \(A\setminus B\) must be empty. If data only tells us that two sets intersect without telling us an inclusion relation, we must not assume one region lies completely inside the other.

## 8. Applications in computer science

### 8.1. Data filtering conditions and queries

Suppose a system stores a set of users \(U\). Let:

- \(A\): authenticated users.
- \(B\): users with administrator privileges.
- \(C\): active users.

Then:

- \(A\cap B\): authenticated users with administrator privileges.
- \(B\cap C\): active administrator users.
- \(A\cup B\): users who are authenticated or have administrator privileges.
- \(A\setminus C\): authenticated users who are not active.

These operations correspond to combinations of AND, OR, and NOT conditions in data filters. Note that "or" in standard logic is inclusive or: elements belonging to both sets remain in the union.

### 8.2. Authorization

An account can belong to multiple role groups simultaneously. Venn diagrams help illustrate:

- Users with only read permission.
- Users with only write permission.
- Users with both read and write permissions.
- Users with none of the permissions under consideration.

When designing an authorization system, diagrams help communicate overlapping scopes. Actual authorization decisions must still rely on clearly defined policies and logical conditions.

### 8.3. Testing and input partitioning

Suppose a function processes input with two Boolean conditions \(P(x)\) and \(Q(x)\). The input domain can be divided into four classes:

| Class | \(P(x)\) | \(Q(x)\) |
|---|---|---|
| 1 | True | True |
| 2 | True | False |
| 3 | False | True |
| 4 | False | False |

These classes correspond to the four regions of a Venn diagram. Testers can select representative data from each class to test processing branches.

Having at least one test case in each region does not prove the program is correct for all inputs, but it helps detect missed cases when combining conditions.

### 8.4. Feature-set analysis

In data analysis, sets can represent groups of records having an attribute:

- Records with a valid email field.
- Records updated this month.
- Records belonging to a geographic region.

Intersection and union help describe groups of records satisfying multiple conditions. When counts are needed, the inclusion-exclusion formula helps avoid double-counting records appearing in multiple groups.

## 9. Procedure for solving problems with Venn diagrams

When using a Venn diagram to solve a problem, one can proceed in order:

1. **Identify \(U\):** clearly record all objects surveyed.
2. **Define sets:** bind each symbol \(A,B,C\) to a specific attribute.
3. **List regions:** with two sets there are four regions; with three sets there are eight regions.
4. **Fill intersections first:** if the problem gives counts of elements belonging to multiple sets, place values into the deepest intersection region first, especially the intersection of all three sets.
5. **Compute exclusive regions:** subtract intersections already counted in the given data.
6. **Compute the outside region:** subtract the number of elements in the union from the total universal set, if all figures lie in the same domain.
7. **Check:** the sum of disjoint regions must equal \(|U|\) when \(U\) is finite and the data covers the entire domain.
8. **Write the conclusion in notation:** express the target set precisely, rather than only describing a color or position on the diagram.

With three sets, fill in the triple intersection first. Only then compute the pairwise intersection regions excluding the remaining set; finally compute the regions belonging to only one set. This order helps avoid subtracting or adding the triple intersection multiple times.

## 10. Common mistakes

- **Failing to identify the universal set:** complements and counts outside the sets lose clear meaning.
- **Confusing union with intersection:** union means belonging to at least one set; intersection means belonging to all sets under consideration.
- **Treating set difference as commutative:** in general, \(A\setminus B\ne B\setminus A\).
- **Counting the intersection twice:** when computing a union, the intersection added redundantly must be subtracted.
- **Forgetting to add back the triple intersection:** in the inclusion-exclusion formula for three sets, the triple intersection must be added back.
- **Confusing pairwise intersection regions with "exactly two sets" regions:** pairwise intersection regions also contain the triple intersection.
- **Inferring quantity from area:** drawing sizes are not implicitly proportional to the number of elements.
- **Treating a drawing as a proof:** diagrams suggest and illustrate, whereas proofs require membership definitions or equivalence reasoning.
- **Confusing Venn diagrams with Euler diagrams:** an undrawn region and a represented-but-empty region are two different situations.
- **Using overly complex diagrams:** with many sets, membership tables or algebraic notation are usually clearer.

## 11. Self-check

1. Why must the universal set be identified before talking about the complement of a set?
2. For two sets \(A,B\), which region represents elements belonging only to \(A\)?
3. Distinguish \(A\cup B\) and \(A\cap B\) using membership conditions.
4. Why does the formula \(|A\cup B|=|A|+|B|\) hold only when the two sets are disjoint?
5. With three sets, why must the inclusion-exclusion formula add back \(|A\cap B\cap C|\)?
6. How does "belonging to exactly two of three sets" differ from "belonging to at least two of three sets"?
7. Why does the area of an intersection region in a Venn drawing not by itself tell us the number of elements in the intersection?
8. State one difference between a Venn diagram and an Euler diagram.
9. Why is a Venn drawing insufficient to prove two infinite sets have the same cardinality?

**Suggested answers:**

1. Because the complement consists of elements belonging to \(U\) that do not belong to the set under consideration; changing \(U\) can change the complement.
2. \(A\setminus B=A\cap B^c\).
3. Union uses the condition "belongs to \(A\) or \(B\)"; intersection uses the condition "belongs to both \(A\) and \(B\)".
4. Because elements belonging to both sets would be counted twice when adding the individual sizes.
5. Because elements belonging to all three are subtracted too many times after subtracting the three pairwise intersections, so they must be added back once.
6. "Exactly two" excludes the triple intersection region; "at least two" includes the triple intersection region.
7. Areas usually serve only for illustration and are not scaled proportionally to set cardinality.
8. Venn represents every membership combination; Euler draws only necessary relations or regions, possibly omitting empty regions.
9. To prove equal cardinality, a bijection or cardinality argument must be constructed; it cannot be inferred from drawing areas.

## 12. Connection to upcoming topics

Venn diagrams help translate set operations into visual regions, thereby supporting understanding of intersection, union, difference, complement, and the inclusion-exclusion formula. When working with many sets, membership tables and logical conditions provide a more accurate representation for each region.

In computer science, these ideas are used when filtering data, combining conditions, modeling permissions, partitioning test cases, and counting overlapping objects across groups. Use diagrams to explore and explain structures, then confirm conclusions with definitions and appropriate reasoning.