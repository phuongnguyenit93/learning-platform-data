# Equivalence relations and equivalence classes

In mathematics and computer science, many different objects can be regarded as the same according to a given criterion. Two integers can be regarded as equivalent if they have the same remainder when divided by 5. Two strings can be regarded as equivalent if they have the same length. Two vertices of an undirected graph can be regarded as equivalent if there exists a path connecting them.

These criteria of being “the same in a well-defined way” are often modeled by an **equivalence relation**. This relation groups objects into sets in which every element in the same group is equivalent to every other. Each such group is called an **equivalence class**.

Equivalence relations allow us to replace a set of many objects with a set of groups of objects when differences within each group do not affect the problem. This idea appears in modular arithmetic, data classification, connected components of a graph, representation normalization, and the construction of quotient structures.

This lesson belongs to the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, aiming to use mathematical structures to model data, relations, and problems in computer science.

## Learning Objectives

After this lesson, learners can:

- State the definition of an equivalence relation on a set.
- Check the three properties: reflexive, symmetric, and transitive.
- Distinguish equivalence relations from relations that satisfy only one or two of the three properties.
- Determine the equivalence class of an element and explain its meaning.
- Prove that two elements are equivalent if and only if they have the same equivalence class.
- Explain why equivalence classes form a partition of the original set.
- Construct the quotient set and understand how it groups elements according to a criterion.
- Apply equivalence relations to modular congruence, strings, and graphs.

## 1. Relations on a set

Let A be a set. A **binary relation** R on A is a subset of the Cartesian product \(A\times A\). If the ordered pair \((a,b)\) belongs to R, we write \(aRb\), meaning that a is related to b by R.

For example, on the set of integers:

- The “less than” relation consists of pairs \((a,b)\) such that \(a<b\).
- The “divides” relation can be written \(a\mid b\), meaning there exists an integer k such that \(b=ak\).
- The “has the same remainder when divided by 3” relation can be written \(a\sim b\) if \(3\mid(a-b)\).

A relation must be considered on a specific defined set. The same rule can have different properties depending on the domain. For instance, the divisibility relation on positive integers has a different interpretation than when extended to all integers.

To recognize an equivalence relation, we check three properties: reflexive, symmetric, and transitive.

## 2. Three properties of an equivalence relation

A relation R on a set A is an equivalence relation if it simultaneously satisfies the following three conditions.

### 2.1. Reflexivity

R is **reflexive** if every element is related to itself:

\[
\forall a\in A,\quad aRa
\]

For example, the “has the same length” relation on the set of strings is reflexive because every string has the same length as itself.

Reflexivity expresses that each object must belong to the same group as itself. If there is an element that is not related to itself, that relation cannot be an equivalence relation under the definition under consideration.

### 2.2. Symmetry

R is **symmetric** if the relation in one direction implies the relation in the reverse direction:

\[
\forall a,b\in A,\quad aRb\rightarrow bRa
\]

For example, if a has the same remainder as b when divided by 5, then b also has the same remainder as a.

Symmetry does not mean the two objects are equal. It only says that the equivalence criterion does not favor the direction from the first object to the second.

### 2.3. Transitivity

R is **transitive** if the relation between a and b, together with the relation between b and c, implies the relation between a and c:

\[
\forall a,b,c\in A,\quad
(aRb\land bRc)\rightarrow aRc
\]

For example, if a has the same length as b and b has the same length as c, then a has the same length as c.

Transitivity allows combining pairwise relations to deduce the relation between the two endpoints. This is an important property when grouping multiple objects into a consistent group.

### 2.4. Complete definition

A relation R on A is an equivalence relation if and only if:

\[
\begin{aligned}
&\text{Reflexive: } &&\forall a\in A,\ aRa\\
&\text{Symmetric: } &&\forall a,b\in A,\ aRb\rightarrow bRa\\
&\text{Transitive: } &&\forall a,b,c\in A,\\
&&&(aRb\land bRc)\rightarrow aRc
\end{aligned}
\]

We often use the symbol \(\sim\) instead of R to emphasize that it is an equivalence relation. Then, \(a\sim b\) is read as “a is equivalent to b”.

## 3. Checking whether a relation is an equivalence relation

When you need to check a relation, separate the three conditions into three independent questions:

1. Is every element related to itself?
2. If a is related to b, is b related to a?
3. If a is related to b and b is related to c, is a related to c?

If even one condition fails, the relation is not an equivalence relation.

### 3.1. Example: equality relation

On the set of real numbers, consider the relation \(a\sim b\) if and only if \(a=b\).

- Reflexive: \(a=a\) for all a.
- Symmetric: if \(a=b\), then \(b=a\).
- Transitive: if \(a=b\) and \(b=c\), then \(a=c\).

Because it satisfies all three conditions, the equality relation is an equivalence relation. This is the simplest example: each equivalence class contains exactly one element.

### 3.2. Example: less-than-or-equal relation

On the set of integers, consider \(aRb\) when \(a\leq b\).

- Reflexive: \(a\leq a\), so the relation is reflexive.
- Transitive: if \(a\leq b\) and \(b\leq c\), then \(a\leq c\), so the relation is transitive.
- Symmetric: does not hold. For instance, \(2\leq5\), but \(5\leq2\) is false.

This relation is not an equivalence relation because it lacks symmetry. This example shows that having only reflexivity and transitivity is still not enough.

### 3.3. Example: having at least one element in common

On the set of subsets of \(\{1,2,3\}\), consider A R B if \(A\cap B\ne\varnothing\).

This relation is symmetric because \(A\cap B=B\cap A\), but it is not reflexive for the empty set. It is also not transitive in general. For instance:

\[
A=\{1\},\quad B=\{1,2\},\quad C=\{2\}
\]

We have A R B and B R C, but A is not related to C because \(A\cap C=\varnothing\).

This is a useful example to avoid assuming that a relation that looks “related” or “similar” automatically forms equivalence groups.

## 4. Equivalence classes

Let \(\sim\) be an equivalence relation on a set A. For each element \(a\in A\), the **equivalence class of a** is the set of all elements in A that are equivalent to a:

\[
[a]=\{x\in A\mid x\sim a\}
\]

The notation can be written more explicitly as \([a]_{\sim}\) when there are multiple different relations in the same problem.

Because the relation is reflexive, \(a\sim a\), so:

\[
a\in[a]
\]

Therefore, the equivalence class of an element is always non-empty.

### 4.1. Example of equivalence classes by remainder modulo 3

On the set of integers \(\mathbb Z\), define:

\[
a\sim b\quad\Longleftrightarrow\quad 3\mid(a-b)
\]

That means a and b are equivalent if their difference is divisible by 3, or in other words, they have the same remainder when divided by 3.

Class of 0:

\[
[0]=\{\ldots,-6,-3,0,3,6,9,\ldots\}
\]

Class of 1:

\[
[1]=\{\ldots,-5,-2,1,4,7,10,\ldots\}
\]

Class of 2:

\[
[2]=\{\ldots,-4,-1,2,5,8,11,\ldots\}
\]

Every integer belongs to exactly one of these three classes. For instance:

\[
[7]=[1],\qquad [-4]=[2],\qquad [12]=[0]
\]

Because 7 and 1 have the same remainder when divided by 3, they represent the same equivalence class. In this case, equivalence classes group infinitely many integers into three groups by remainder.

### 4.2. Example of equivalence classes by string length

Let \(\Sigma^*\) be the set of all finite strings over the alphabet \(\Sigma\). Define:

\[
x\sim y\quad\Longleftrightarrow\quad |x|=|y|
\]

Where \(|x|\) is the length of string x.

The class of the empty string \(\varepsilon\) consists solely of the empty string. The class of any string of length 2 consists of all strings of length 2 over the chosen alphabet. For example, if \(\Sigma=\{a,b\}\), the length-2 class is:

\[
\{aa,ab,ba,bb\}
\]

This criterion ignores character content and retains only length information. It is suitable if the problem only cares about the number of characters, but not suitable if string content needs to be distinguished.

## 5. What properties do equivalence classes have?

An equivalence class is not an arbitrary subset. The three properties of an equivalence relation guarantee that the classes have a very tight structure.

### 5.1. Every element belongs to its own class

For all \(a\in A\), reflexivity gives \(a\sim a\). By the definition of an equivalence class:

\[
a\in[a]
\]

Therefore, the union of all equivalence classes covers the entire set A.

### 5.2. Two equivalent elements have the same class

If \(a\sim b\), then:

\[
[a]=[b]
\]

**Proof.** Take an arbitrary element \(x\in[a]\). By definition, \(x\sim a\). Since \(a\sim b\) and the relation is transitive, it follows that \(x\sim b\). Hence \(x\in[b]\), so \([a]\subseteq[b]\).

By symmetry, from \(a\sim b\) it follows that \(b\sim a\). A similar argument gives \([b]\subseteq[a]\). Since the two subsets include each other, \([a]=[b]\). \(\square\)

The converse is also true. If \([a]=[b]\), reflexivity tells us that \(a\in[a]\). Since the two classes are equal, \(a\in[b]\). By the definition of class [b], it follows that \(a\sim b\). Therefore:

\[
a\sim b\quad\Longleftrightarrow\quad[a]=[b]
\]

### 5.3. Two equivalence classes are either equal or disjoint

For all \(a,b\in A\), we have:

\[
[a]=[b]\quad\text{or}\quad[a]\cap[b]=\varnothing
\]

**Proof.** Suppose the two classes have a common element x. Then:

\[
x\in[a]\quad\text{and}\quad x\in[b]
\]

By definition:

\[
x\sim a\quad\text{and}\quad x\sim b
\]

From symmetry, \(a\sim x\). Combining with \(x\sim b\) and transitivity, we obtain \(a\sim b\). By the property in the previous section, \([a]=[b]\).

Thus, if two classes are not equal, they cannot have a common element; they must be disjoint. \(\square\)

This property explains why an object cannot belong to two different equivalence classes. If an element appears in two classes, those two classes are actually the same set.

## 6. Partitions and quotient sets

### 6.1. Partition of a set

A **partition** of a set A is a family of non-empty subsets satisfying two conditions:

1. The subsets are pairwise disjoint.
2. The union of all the subsets equals A.

The subsets in a partition are called the blocks of the partition.

For an equivalence relation on A, the family of all equivalence classes:

\[
A/{\sim}=\{[a]\mid a\in A\}
\]

forms a partition of A. Here, the notation \(A/{\sim}\) is the **quotient set**.

We already have sufficient reasons:

- Each class is non-empty because \(a\in[a]\).
- Every element belongs to its own class, so the union of the classes equals A.
- Two classes are either equal or disjoint, so distinct classes are pairwise disjoint.

Therefore, the equivalence classes divide A into non-overlapping groups without leaving out any element.

### 6.2. What is a quotient set?

The quotient set \(A/{\sim}\) does not directly contain individual objects like A does. Its elements are the equivalence classes. Each class is viewed as a single object representing the entire group.

For example, the congruence modulo 3 relation on \(\mathbb Z\) produces the quotient set:

\[
\mathbb Z/{\sim}=\{[0],[1],[2]\}
\]

The set of integers is infinite, yet the quotient set has only three elements. When working modulo 3, we care about the remainder rather than needing to distinguish all integers with the same remainder.

### 6.3. Representative element of a class

An element a is called a representative of the class [a]. Every element in the same class can serve as a representative for that class.

In the modulo 3 example:

\[
[1]=[4]=[7]=[-2]
\]

The numbers 1, 4, 7, and -2 are different, yet all represent the same class. Choosing a convenient representative can make computation or storage simpler.

However, one must distinguish the equivalence class from the representative element. The class [1] is an infinite set of integers, whereas 1 is just one element belonging to that set.

### 6.4. Correspondence between equivalence relations and partitions

Not only does an equivalence relation produce a partition. The converse is also true: from a partition of A, we can define the relation “lies in the same block”.

Suppose \(\mathcal P\) is a partition of A. Define:

\[
a\sim b
\quad\Longleftrightarrow\quad
\text{a and b lie in the same block of }\mathcal P
\]

Then:

- Reflexive: each element lies in the same block as itself.
- Symmetric: if a and b lie in the same block, then b and a also lie in the same block.
- Transitive: if a, b are in the same block and b, c are in the same block, since the blocks in the partition are disjoint, those two blocks must be the same; therefore a, c are in the same block.

The defined relation is an equivalence relation. Its equivalence classes are precisely the blocks of the original partition.

Therefore, there is a two-way correspondence:

\[
\boxed{\text{Equivalence relation}\ \longleftrightarrow\ \text{Partition}}
\]

Each equivalence relation uniquely determines a partition; each partition uniquely determines an equivalence relation by the same-block criterion. This is an important perspective in discrete mathematics: describing groups via a relation or describing groups directly via blocks can both represent the same structure.

## 7. Proving that modular congruence is an equivalence relation

Let m be a positive integer. On the set of integers, define:

\[
a\sim_m b
\quad\Longleftrightarrow\quad
m\mid(a-b)
\]

We will prove that \(\sim_m\) is an equivalence relation.

**Reflexive.** For every integer a:

\[
a-a=0=m\cdot0
\]

Hence \(m\mid(a-a)\), which implies \(a\sim_m a\).

**Symmetric.** Suppose \(a\sim_m b\). Then there exists \(k\in\mathbb Z\) such that:

\[
a-b=mk
\]

It follows that:

\[
b-a=m(-k)
\]

Since \(-k\) is still an integer, \(m\mid(b-a)\), so \(b\sim_m a\).

**Transitive.** Suppose \(a\sim_m b\) and \(b\sim_m c\). Then there exist \(k,l\in\mathbb Z\) such that:

\[
a-b=mk,\qquad b-c=ml
\]

Adding the two equalities:

\[
a-c=m(k+l)
\]

Since \(k+l\) is an integer, \(m\mid(a-c)\), so \(a\sim_m c\).

The relation satisfies all three properties, and therefore is an equivalence relation.

By the Euclidean division theorem, each integer has a unique remainder in \(\{0,1,\ldots,m-1\}\) when divided by m. Thus, the equivalence classes are precisely the groups of integers with the same remainder, and the quotient set has exactly m classes:

\[
\mathbb Z/{\sim_m}
=\{[0],[1],\ldots,[m-1]\}
\]

This result is the foundation of modular arithmetic, used in computer arithmetic, circular data structures, clocks, cryptography, and many algorithms.

## 8. Applications in computer science

Equivalence relations are useful when a system needs to treat multiple different representations as the same object according to a well-defined criterion.

### 8.1. Connected components in an undirected graph

Given an undirected graph \(G=(V,E)\). Define \(u\sim v\) if there exists a path connecting u to v. This is an equivalence relation on the vertex set V:

- Reflexive: each vertex has a path of length 0 to itself.
- Symmetric: if there is a path from u to v, reversing the path gives a path from v to u because the graph is undirected.
- Transitive: if there is a path from u to v and from v to w, concatenating the two paths creates a path from u to w.

The equivalence classes are precisely the **connected components** of the graph. Every vertex belongs to exactly one component. Algorithms such as DFS, BFS, or the Disjoint Set Union (Union-Find) data structure can be used to identify or manage these groups.

In a directed graph, the relation “there is a path from u to v” is not symmetric in general, so it is not an equivalence relation. To group vertices in a directed graph, one must choose a suitable criterion, such as the relation of belonging to the same strongly connected component.

### 8.2. Grouping strings by length

If an application only needs to classify strings by length, we can use the relation:

\[
x\sim y\Longleftrightarrow |x|=|y|
\]

Each class is the set of all strings with the same length. When storing groups or gathering statistics, the length can be used as the representative key for the class.

This is only valid when all subsequent operations genuinely do not need the character content. If two strings of the same length carry different meanings in the business domain, grouping them into one class may lose necessary information.

### 8.3. Data normalization and comparison

Some systems want to treat different representations as equivalent after normalization. For example, if a business rule ignores whitespace at both ends of a string, we can compare the results after stripping leading and trailing whitespace.

To form a clear equivalence relation, define a normalization function \(N\) and define:

\[
x\sim y\quad\Longleftrightarrow\quad N(x)=N(y)
\]

This relation is always reflexive, symmetric, and transitive if N is a well-defined function on the domain under consideration:

- \(N(x)=N(x)\).
- If \(N(x)=N(y)\), then \(N(y)=N(x)\).
- If \(N(x)=N(y)\) and \(N(y)=N(z)\), then \(N(x)=N(z)\).

The equivalence classes consist of inputs that have the same normalized form. The system can store or compare the normalized value instead of every input variant.

The normalization rule must be chosen according to actual requirements. For example, stripping Vietnamese diacritics, converting to lowercase, or removing characters can put two strings with different meanings into the same class if the business logic does not allow that.

### 8.4. Union-Find and dynamic equivalence classes

Disjoint Set Union (DSU), also known as Union-Find, maintains a partition of a set of elements:

- MakeSet(x): creates an initial set containing only x.
- Find(x): finds the representative of the class containing x.
- Union(x,y): merges the two classes containing x and y.

DSU is often used in Kruskal's algorithm to check whether two vertices already belong to the same connected component. If the two vertices are already in the same class, adding an edge between them will create a cycle in the forest being constructed; if they are in different classes, we can merge the two components.

Union operations change the partition over time. At any point in time, the relation “belongs to the same DSU set” is an equivalence relation on the managed elements.

In implementation, the representative returned by Find is merely a way to identify the class. Two different representatives can change after a Union operation; what matters is the same-class relation, not the specific value of the representative.

### 8.5. Equivalence between states

In system modeling, two states can be regarded as equivalent if they are indistinguishable with respect to a set of observations or behaviors of interest. For instance, two states may have different internal data but produce the same result for every allowed query.

If the “indistinguishable” criterion is defined so that it is reflexive, symmetric, and transitive, we can form equivalence classes of states. The reduced model only needs to keep one representative for each class, helping reduce the number of states that need to be considered.

In automata theory, states that are equivalent in behavior over all input strings can be merged when constructing a minimal automaton. Merging is only valid when the equivalence relation is properly defined and proved according to the acceptance semantics of the automaton.

## 9. Distinguishing equivalence relations from similar relations

Names and intuition can lead us to confuse a grouping relation with an equivalence relation. Check each property individually rather than relying on the name.

| Relation | Reflexive | Symmetric | Transitive | Equivalence? |
|---|---|---|---|---|
| Equality | Yes | Yes | Yes | Yes |
| Same remainder modulo m | Yes | Yes | Yes | Yes |
| Less than or equal | Yes | No | Yes | No |
| Less than | No | No | Yes | No |
| Same string length | Yes | Yes | Yes | Yes |
| At least one common element | Not always | Yes | Not always | No |

Some other concepts have two of the three properties or have conditions similar to equivalence relations:

- **Partial order relations** typically have reflexivity, antisymmetry, and transitivity.
- **Strict order relations** typically have irreflexivity and transitivity.
- **Equivalence relations** have reflexivity, symmetry, and transitivity.

Do not confuse symmetry with antisymmetry. Symmetry states that \(aRb\) implies \(bRa\). Antisymmetry states that if both \(aRb\) and \(bRa\) hold, then a must equal b. These are two different conditions.

## 10. Process for constructing and using equivalence classes

When you need to group objects according to a criterion, follow these steps:

1. **Identify the base set A.** Explicitly state which objects are being considered.
2. **Define the equivalence criterion.** Write the condition \(a\sim b\) clearly, avoiding vague descriptions like “similar”.
3. **Check reflexivity, symmetry, and transitivity.** If one property is missing, the criterion does not yet form an equivalence relation.
4. **Find the class of an element.** Use the definition \([a]=\{x\in A\mid x\sim a\}\).
5. **Identify the distinct classes.** Prove that two classes are either equal or disjoint.
6. **Form the quotient set.** Collect all distinct equivalence classes.
7. **Check what information is collapsed.** Determine which differences are ignored and whether they affect the application goal.

For example, when grouping integers by remainder modulo m, the base set is \(\mathbb Z\), the criterion is that m divides the difference of the two numbers, and the quotient set has m classes. When grouping strings by length, the base set is \(\Sigma^*\), the criterion is that the two lengths are equal, and each class corresponds to a possible length.

## 11. Common mistakes

**Checking only two properties.** A relation must satisfy all three: reflexivity, symmetry, and transitivity. Missing any property means it is not an equivalence relation.

**Forgetting the domain of definition.** A relation must be considered on a specific set A. One cannot draw a complete conclusion without knowing where the variables take their values from.

**Confusing the equivalence class with a representative element.** [a] is the set of all elements equivalent to a; a is only one element in the class.

**Assuming two classes can partially overlap.** For an equivalence relation, two classes are either completely equal or disjoint. If there is a common element, the two classes must coincide.

**Listing a few elements and assuming the whole class is specified.** For example, a modulo 3 class is infinite. It must be described by a general condition such as \(3\mid(x-a)\), not just by writing the first few numbers.

**Confusing the quotient set with the base set.** A contains the original objects; \(A/{\sim}\) contains the equivalence classes. The elements of the quotient set are subsets of A.

**Grouping data by an inappropriate criterion.** Two strings of the same length do not necessarily have the same content or meaning. A class only retains the information selected by the equivalence criterion.

**Confusing symmetry with antisymmetry.** These are two different properties and typically appear in two different types of relations.

## 12. Self-check exercises

### Exercise 1: Checking the three properties

On the set of integers, define \(a\sim b\) when \(a-b\) is even. Is this an equivalence relation?

**Answer:** Yes. \(a-a=0\) is even, so it is reflexive. If a-b is even, then b-a is the opposite of an even number, which is also even, so it is symmetric. If a-b and b-c are both even, then \(a-c=(a-b)+(b-c)\) is even, so it is transitive.

### Exercise 2: Finding an equivalence class

For the congruence modulo 4 relation on integers, describe the class [2].

**Answer:** \([2]=\{x\in\mathbb Z\mid 4\mid(x-2)\}\), that is, all integers of the form \(4k+2\), with \(k\in\mathbb Z\): ..., -6, -2, 2, 6, 10, ...

### Exercise 3: Comparing two classes

For the congruence modulo 5 relation, determine whether [1] and [6] are equal or disjoint.

**Answer:** They are equal because \(6-1=5\) is divisible by 5, so \(1\sim_5 6\). By the property that two equivalent elements have the same equivalence class, it follows that \([1]=[6]\).

### Exercise 4: Finding the flaw in a relation

On integers, consider the relation \(aRb\) when \(a\leq b\). Why does R not form equivalence classes?

**Answer:** R is reflexive and transitive, but not symmetric. For example, \(2R5\) is true, whereas \(5R2\) is false. Because it lacks symmetry, R is not an equivalence relation.

### Exercise 5: Graph application

In an undirected graph, what structure does the relation “two vertices have a path connecting them” create?

**Answer:** It is an equivalence relation on the vertex set. The equivalence classes are precisely the connected components.

### Exercise 6: Creating a relation from a partition

Given the partition of \(A=\{1,2,3,4,5,6\}\) with blocks \(\{1,2\}\), \(\{3,4,5\}\), and \(\{6\}\). Describe the corresponding equivalence relation.

**Answer:** \(a\sim b\) when a and b lie in the same block. The pairs belonging to the relation consist of all ordered pairs within each block: \(\{1,2\}\times\{1,2\}\), \(\{3,4,5\}\times\{3,4,5\}\), and \(\{6\}\times\{6\}\).

## Conclusion

An equivalence relation is a relation that is reflexive, symmetric, and transitive. It divides the base set into non-empty equivalence classes that cover the entire set and are pairwise disjoint when considering distinct classes. The set of classes forms the quotient set, in which each class represents a group of objects sharing the same characteristic under the chosen criterion. This way of thinking allows modeling modular arithmetic, connected components, string groups, and mergeable states in computer science. When using it, one must clearly specify the domain and the equivalence criterion to ensure that the grouping preserves the exact information the problem needs.
