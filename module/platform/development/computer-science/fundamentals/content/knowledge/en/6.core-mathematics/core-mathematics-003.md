# Relations, Equivalence, and Order Relations

In a learning system, we might ask "Are two students in the same class?", "Must course A be taken before course B?", or "Are the permissions of role X contained within the permissions of role Y?". These are all questions about **relationships between objects**. Some relationships group objects into equivalent clusters; others establish a before–after ordering while possibly leaving some pairs **incomparable**.

The theory of **relations** is a branch of discrete mathematics that provides a precise language for describing these situations. It connects **logic** directly to **sets**, **graphs**, **algorithms**, **data structures**, and real systems such as databases, schedulers, and computer networks.

After this lesson, the reader will be able to identify properties of relations; prove whether a relation is an equivalence or an order; compute equivalence classes and partitions; distinguish partial orders from total orders; interpret Hasse diagrams; and choose appropriate data structures and algorithms for implementation.

## 1. What Is a Relation?

### 1.1. Cartesian Products and Binary Relations

Given two sets \(A\) and \(B\), the **Cartesian product** is the set of ordered pairs:

\[
A\times B=\{(a,b)\mid a\in A,\ b\in B\}.
\]

A **binary relation** from \(A\) to \(B\) is a subset \(R\subseteq A\times B\). The notation \(aRb\) means \((a,b)\in R\). When \(A=B\), we call it a relation **on** \(A\).

Example:

\[
A=\{1,2,3\},\quad B=\{x,y\},
\quad R=\{(1,x),(2,x),(3,y)\}.
\]

Here \(1Rx\) is true, while \(1Ry\) is false. **The order of elements in a pair matters**: from \((1,x)\in R\) we cannot deduce \((x,1)\in R\). For a relation on a single set, whether \((a,b)\) and \((b,a)\) both belong to the relation determines symmetry.

Relations can model many things:

- **Same group:** two accounts belong to the same organizational unit.
- **Greater than or equal:** \(a\geq b\) between two numbers.
- **Divisibility:** \(a\mid b\) when there exists an integer \(k\) such that \(b=ak\).
- **Dependency:** task A must finish before task B.
- **Linkage:** web page A has a link to page B.

A relation **need not be a function**. A function \(f:A\to B\) must assign to each \(a\in A\) exactly one \(b\in B\). In a general relation, an element \(a\) may be related to zero, one, or many elements \(b\). For example, "student enrolled in course" is typically a many-to-many relation.

### 1.2. Three Ways to Represent a Finite Relation

Suppose \(A=\{1,2,3\}\) and

\[
R=\{(1,1),(1,2),(2,2),(3,3)\}.
\]

**Method 1 – Listing pairs:** represent directly as the set \(R\) above. This makes individual pairs easy to check, though it becomes hard to read for large datasets.

**Method 2 – Relation matrix:** using row/column order \(1,2,3\), entry \((i,j)\) is 1 if \(iRj\), and 0 otherwise:

\[
M_R=
\begin{pmatrix}
1&1&0\\
0&1&0\\
0&0&1
\end{pmatrix}.
\]

**Method 3 – Directed graph:** each element is a vertex; each pair \((a,b)\) is a directed edge \(a\to b\). The relation above has three self-loops at \(1,2,3\) and one edge \(1\to2\). Graphs help visualize paths, cycles, and dependencies.

~~~text
Vertices:     1         2         3
Edges:        1 -> 1    2 -> 2    3 -> 3
              1 ------> 2
~~~

With \(n\) elements, a matrix uses \(n^2\) cells even when there are very few pairs. A list of pairs or an adjacency list typically requires \(O(n+m)\) space to describe the graph, where \(m\) is the number of pairs/edges, depending on implementation. Thus representation directly affects memory cost and operations on the relation.

## 2. Basic Properties of Relations

Let \(R\subseteq A\times A\). The following properties are defined using **logical quantifiers**, so they must be checked for *all* relevant elements in \(A\), not just a few convenient examples.

| Property | Definition | How to recognize on a graph |
| --- | --- | --- |
| **Reflexive** | \(\forall a\in A,\ aRa\) | Every vertex has a self-loop |
| **Irreflexive** | \(\forall a\in A,\ \neg(aRa)\) | No vertex has a self-loop |
| **Symmetric** | \(aRb\Rightarrow bRa\) | Every edge \(a\to b\) has a reverse edge |
| **Antisymmetric** | \(aRb\land bRa\Rightarrow a=b\) | No pair of bidirectional edges between *distinct* vertices |
| **Asymmetric** | \(aRb\Rightarrow\neg(bRa)\) | No self-loops and no reverse edge pairs |
| **Transitive** | \(aRb\land bRc\Rightarrow aRc\) | Any two-edge path must have a direct shortcut edge |

### 2.1. Reflexive vs. Irreflexive

The relation \(\leq\) on integers is reflexive because \(a\leq a\) always holds. The relation \(<\) is irreflexive because no number is strictly less than itself.

A relation can be **neither reflexive nor irreflexive**. For example, on \(A=\{1,2\}\), the relation \(R=\{(1,1)\}\) has a self-loop at 1 but lacks one at 2: it satisfies neither "all have self-loops" nor "none have self-loops".

### 2.2. Symmetric Is Not the Negation of Antisymmetric

The relation "has the same birthday as" is symmetric: if A has the same birthday as B, B has the same birthday as A.

The relation \(\leq\) is antisymmetric: if \(a\leq b\) and \(b\leq a\), then \(a=b\). **Antisymmetry does not say that when \(aRb\) holds, \(bRa\) cannot hold**; it only forbids both from holding for two *distinct* elements.

The equality relation \(=\) is both **symmetric** and **antisymmetric**, because if \(a=b\) then both directions hold and we always have \(a=b\). This counterexample refutes the mistaken inference that the two properties are opposites.

The relation \(<\) is **asymmetric**: if \(a<b\) then \(b<a\) cannot hold. Every asymmetric relation is both irreflexive and antisymmetric; the converse does not always hold.

### 2.3. Transitivity: Inferring a New Link

The relation \(\leq\) is transitive because \(a\leq b\) and \(b\leq c\) imply \(a\leq c\).

Consider \(A=\{1,2,3\}\) and \(R=\{(1,2),(2,3)\}\). From \(1R2\) and \(2R3\), transitivity would require \(1R3\). However, \((1,3)\notin R\), so **\(R\) is not transitive**. A single counterexample suffices to disprove a universally quantified ("for all") property.

Note: if **no** pairs \(aRb, bRc\) satisfy the premise, the transitivity implication still holds (*vacuously true* because the premise is false). Never conclude "no two-step path means not transitive".

### 2.4. Quick Comparison Table

Examples are considered on sets with at least two elements under their usual meanings.

| Relation | Reflexive | Symmetric | Antisymmetric | Transitive |
| --- | :---: | :---: | :---: | :---: |
| Equality \(a=b\) | Yes | Yes | Yes | Yes |
| Less than or equal \(a\leq b\) on \(\mathbb Z\) | Yes | No | Yes | Yes |
| Less than \(a<b\) on \(\mathbb Z\) | No | No | Yes | Yes |
| Same remainder modulo 3 | Yes | Yes | No | Yes |
| Inequality \(a\ne b\) | No | Yes | No | No (in general) |
| Divisibility \(a\mid b\) on positive integers | Yes | No | Yes | Yes |

Properties can change if the **underlying set changes**: for instance, on a singleton set, many checks behave differently than on \(\mathbb Z\). When writing a proof, always state which set the relation is defined on.

## 3. Equivalence Relations

An **equivalence relation** on \(A\) is a relation that simultaneously satisfies three properties:

\[
\boxed{\text{Reflexive}+\text{Symmetric}+\text{Transitive}}.
\]

It captures the idea that "two objects are regarded as the same according to a chosen criterion", even though they need not be the exact same object. For example, two different students may belong to the same class; two different numbers may leave the same remainder when divided by 4.

### 3.1. Important Example: Congruence Modulo \(m\)

On \(\mathbb Z\), for an integer \(m\geq2\), define:

\[
a\sim b\iff m\mid(a-b).
\]

The familiar notation is \(a\equiv b\pmod m\). Proof:

1. **Reflexive:** \(a-a=0\), and \(m\mid0\), so \(a\sim a\).
2. **Symmetric:** If \(m\mid(a-b)\), then \(m\mid-(a-b)=b-a\), so \(b\sim a\).
3. **Transitive:** If \(m\mid(a-b)\) and \(m\mid(b-c)\), then \(m\mid[(a-b)+(b-c)]=a-c\), so \(a\sim c\).

Having all three properties, congruence modulo \(m\) is an equivalence relation.

Taking \(m=4\): \(2\sim6\), \(6\sim10\), and \(2\sim10\). However, \(2\not\sim7\) because \(2-7=-5\) is not divisible by 4. The non-negative remainder modulo 4 is an invariant that partitions the integers.

### 3.2. Equivalence Classes

The **equivalence class** of \(a\in A\) is:

\[
[a]=\{x\in A\mid x\sim a\}.
\]

For congruence modulo 4:

\[
\begin{aligned}
[0]&=\{\ldots,-8,-4,0,4,8,\ldots\},\\
[1]&=\{\ldots,-7,-3,1,5,9,\ldots\},\\
[2]&=\{\ldots,-6,-2,2,6,10,\ldots\},\\
[3]&=\{\ldots,-5,-1,3,7,11,\ldots\}.
\end{aligned}
\]

Two equivalent elements always have the **same class**. If not equivalent, their classes are **disjoint**. Specifically:

\[
[a]=[b]\iff a\sim b,\qquad
[a]\cap[b]\ne\varnothing\Rightarrow[a]=[b].
\]

Because every element is equivalent to itself, every element belongs to at least one class. Therefore, the equivalence classes form a **partition** of \(A\).

### 3.3. Equivalence Relations and Partitions Are Two Views of the Same Structure

A **partition** \(P=\{A_1,A_2,\dots\}\) of a set \(A\) consists of nonempty subsets that are pairwise disjoint and whose union equals \(A\).

Given an equivalence relation, taking all **distinct equivalence classes** yields a partition. Conversely, given a partition, defining \(a\sim b\) when \(a,b\) lie in the same block \(A_i\) yields a relation that is automatically reflexive, symmetric, and transitive.

~~~text
Set of students A:
  {An, Binh, Chi, Dung, Ha, Lan}

Partition by classroom:
  Class X = {An, Chi, Ha}
  Class Y = {Binh, Dung, Lan}

An ~ Chi: true
Binh ~ Lan: true
An ~ Binh: false

Blocks do not overlap and cover all of A.
~~~

The **quotient set** \(A/{\sim}\) is the set of distinct *equivalence classes*, not a set of arbitrarily chosen representative elements. For example, \(\mathbb Z/{\equiv_4}\) has four classes: \([0],[1],[2],[3]\).

### 3.4. A "Similar" Relation Is Not Necessarily an Equivalence

Define \(a\approx b\) when \(|a-b|\leq1\) on real numbers. This relation is reflexive and symmetric, but **not transitive**:

\[
0\approx0{.}8,\qquad 0{.}8\approx1{.}6,\qquad
0\not\approx1{.}6.
\]

Therefore, one cannot simply use "close enough distance" as an equivalence relation for grouping without defining an additional clustering rule. Transitivity is what makes partitioning stable and well-defined.

Similarly, "knowing each other" may be symmetric without being transitive; "following an account" is generally not symmetric. A relation sounding like "sameness" is not enough to conclude it is an equivalence.

## 4. Grouping Equivalent Elements with Data Structures

In a finite problem, we usually do not want to list all \(n^2\) equivalent pairs. If inputs state "A is equivalent to B" and "B is equivalent to C", transitivity lets us deduce A is equivalent to C. The **Disjoint Set Union (DSU, Union–Find)** data structure efficiently manages equivalence groups formed by merge operations.

### 4.1. Two Main Operations

- **find(x):** Find the representative of the group currently containing `x`.
- **union(x,y):** Merge the two groups containing `x` and `y` if they are distinct.

A representative is merely a group identifier inside the program; **it does not mean the representative is the only meaningful element** or must be the smallest by some criterion. Two elements belong to the same group when **find(x) = find(y)**.

~~~python
class DSU:
    def __init__(self, n: int):
        self.parent = list(range(n))
        self.size = [1] * n

    def find(self, x: int) -> int:
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])
        return self.parent[x]

    def union(self, a: int, b: int) -> bool:
        root_a, root_b = self.find(a), self.find(b)
        if root_a == root_b:
            return False

        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]
        return True


dsu = DSU(5)          # Elements 0, 1, 2, 3, 4
dsu.union(0, 1)
dsu.union(1, 2)
dsu.union(3, 4)

assert dsu.find(0) == dsu.find(2)
assert dsu.find(0) != dsu.find(3)
assert dsu.union(0, 2) is False  # Already merged.
~~~

The two techniques shown are **path compression** and **union by size**. Over a sequence of operations, they yield nearly constant amortized time per operation: \(O((n+q)\alpha(n))\) total for \(n\) elements and \(q\) operations, where \(\alpha\) is the extremely slow-growing inverse Ackermann function.

DSU is well suited for connected groups in **undirected graphs**, incremental edge additions, and algorithms like Kruskal's for minimum spanning trees. However, standard DSU **does not efficiently support splitting groups when edges are deleted**. Nor does it directly represent directed relations like "A can reach B": the reverse direction may not exist, so that relation is not necessarily symmetric.

### 4.2. Undirected Graph Connectivity Is an Equivalence Relation

Consider an undirected graph \(G=(V,E)\). Define \(u\sim v\) if there exists a **path** from \(u\) to \(v\), allowing a length-0 path from a vertex to itself.

- Reflexive: there is always a length-0 path from \(u\) to \(u\).
- Symmetric: reversing an undirected path from \(u\) to \(v\) gives a path from \(v\) to \(u\).
- Transitive: concatenating paths \(u\to v\) and \(v\to w\) gives a path \(u\to w\).

The equivalence classes are precisely the **connected components**. For directed graphs, "mutually reachable in both directions" is the equivalence relation producing **strongly connected components**; "reachable in one direction only" is not symmetric.

## 5. Partial Order and Total Order Relations

A **partial order** \(\preceq\) on a set \(P\) has three properties:

\[
\boxed{\text{Reflexive}+\text{Antisymmetric}+\text{Transitive}}.
\]

The pair \((P,\preceq)\) is called a **partially ordered set (poset)**. The word *partial* does not mean lacking rules; it means **distinct pairs may exist that are incomparable**.

Two elements \(a,b\) are **comparable** if \(a\preceq b\) or \(b\preceq a\). If every pair is comparable, the relation is a **total order** (or **linear order**).

### 5.1. Example of a Total Order

The relation \(\leq\) on integers is a total order:

- \(a\leq a\) (reflexive).
- \(a\leq b\) and \(b\leq a\) imply \(a=b\) (antisymmetric).
- \(a\leq b\) and \(b\leq c\) imply \(a\leq c\) (transitive).
- For any \(a,b\), at least one of \(a\leq b\) or \(b\leq a\) holds (total).

This lets us arrange numbers on a line in ascending order. However, the "prerequisite" relation among courses does not necessarily compare every pair of courses.

### 5.2. Subset Inclusion Is a Partial Order

On a family of sets, define \(X\preceq Y\) when \(X\subseteq Y\). This relation is reflexive, antisymmetric, and transitive.

Let \(U=\{a,b\}\). The power set \(\mathcal P(U)\) consists of:

\[
\varnothing,\ \{a\},\ \{b\},\ \{a,b\}.
\]

We have \(\varnothing\subseteq\{a\}\subseteq\{a,b\}\) and \(\varnothing\subseteq\{b\}\subseteq\{a,b\}\), yet **\(\{a\}\) and \(\{b\}\) are incomparable** under subset inclusion. Therefore this is not a total order.

Application: if role A's permission set is \(\{read\}\) and role B's is \(\{write\}\), neither role "subsumes" the other; they are incomparable under subset inclusion. If role C has \(\{read,write\}\), both A and B are subsets of C.

### 5.3. Divisibility on Positive Integers

For \(a,b\in\mathbb Z_{>0}\), define \(a\preceq b\) when \(a\mid b\), i.e., there exists a positive integer \(k\) such that \(b=ak\).

- Reflexive: \(a\mid a\), since \(a=1\cdot a\).
- Transitive: \(a\mid b\) and \(b\mid c\) imply \(b=ak\) and \(c=b\ell=a(k\ell)\), so \(a\mid c\).
- Antisymmetric: if \(a\mid b\) and \(b\mid a\) with \(a,b>0\), then \(b=ak\) and \(a=b\ell\) give \(k\ell=1\). Thus \(k=\ell=1\), so \(a=b\).

On \(P=\{1,2,3,6\}\), we have \(1\mid2\), \(1\mid3\), \(2\mid6\), \(3\mid6\). However, **2 does not divide 3 and 3 does not divide 2**, so this is a partial order, not a total order.

### 5.4. Hasse Diagrams: Drawing an Order Without Cluttering the Graph

A **Hasse diagram** depicts a finite poset with vertices and edges corresponding to the **covering** relation. We place "larger" elements higher and omit:

- Self-loops from reflexivity.
- Edges deducible by transitivity.
- Arrowheads, since the upward direction is understood by convention.

For divisibility on \(P=\{1,2,3,6\}\):

~~~text
          6
         / \
        2   3
         \ /
          1

1 < 2 < 6, 1 < 3 < 6  (here < denotes the strict divisibility order)
2 and 3 are incomparable.
~~~

The edge \(1\to6\) is not drawn because one can go through \(2\) or \(3\), yet \(1\mid6\) **still holds**. A Hasse diagram is not the full relation graph: one must follow upward paths to recover all ordered pairs.

**Covering element:** \(y\) covers \(x\) when \(x\prec y\) and there is no \(z\) such that \(x\prec z\prec y\), where \(\prec\) is the corresponding strict order.

### 5.5. Least, Minimal, Greatest, and Maximal Elements

In a poset \(P\):

- **Least:** \(m\preceq x\) for all \(x\in P\).
- **Minimal:** No \(x\ne m\) satisfies \(x\preceq m\).
- **Greatest:** \(x\preceq M\) for all \(x\in P\).
- **Maximal:** No \(x\ne M\) satisfies \(M\preceq x\).

If a **least** element exists, it is unique and also minimal. However, there can be **multiple minimal elements** and no least element. The same holds for greatest and maximal elements.

For example, on \(P=\{\{a\},\{b\},\{a,b\}\}\) ordered by subset inclusion, both \(\{a\}\) and \(\{b\}\) are minimal; **there is no least element** because no set in \(P\) is a subset of both. The element \(\{a,b\}\) is both greatest and maximal.

Conversely, on \(\{1,2,3,6\}\) under divisibility, 1 is the least element and 6 is the greatest element.

### 5.6. Bounds and Operations on Ordered Sets

For a subset \(S\subseteq P\), an **upper bound** \(u\) satisfies \(s\preceq u\) for all \(s\in S\), and a **lower bound** \(l\) satisfies \(l\preceq s\) for all \(s\in S\). If a **least** upper bound exists, it is the **supremum** or **join** of \(S\); if a **greatest** lower bound exists, it is the **infimum** or **meet**.

On \(\mathcal P(U)\) ordered by \(\subseteq\):

\[
\operatorname{join}(X,Y)=X\cup Y,\qquad
\operatorname{meet}(X,Y)=X\cap Y.
\]

On positive integers ordered by divisibility (considering all positive integers), the join of two numbers is **LCM** and the meet is **GCD**. In an arbitrary finite poset, join and meet **do not necessarily exist** for every pair. A poset in which every pair has both is called a **lattice**.

## 6. Strict Orders, Non-Strict Orders, and Preorders

### 6.1. From \(\preceq\) to \(\prec\)

From a non-strict partial order \(\preceq\), define the **strict order**:

\[
a\prec b\iff (a\preceq b)\land(a\ne b).
\]

The relation \(\prec\) is **irreflexive** and **transitive**, and therefore also **asymmetric**. For example, \(<\) is the strict order associated with \(\leq\). Conversely, from an irreflexive, transitive strict order, defining \(a\preceq b\) as \(a\prec b\) or \(a=b\) recovers a non-strict partial order.

**Do not call \(<\) a partial order under the reflexive definition of Section 5.** It is a **strict partial order**. The strict and non-strict conventions correspond to each other, yet they use different axioms.

### 6.2. Preorders and Ties

A **preorder** requires only **reflexivity and transitivity**, without requiring antisymmetry. For example, on a set of learners, define:

\[
a\precsim b\iff \operatorname{score}(a)\leq\operatorname{score}(b).
\]

This relation is reflexive and transitive. If two distinct learners have the same score, both \(a\precsim b\) and \(b\precsim a\) hold, so it is not antisymmetric on the set of **learners**.

From a preorder, define:

\[
a\sim b\iff a\precsim b\ \land\ b\precsim a.
\]

This is an equivalence relation (all three axioms can be proved). On the **set of equivalence classes** after grouping tied scores, the preorder induces a partial order. If the initial preorder also compares every pair, the induced order on classes is total.

This distinction matters in ranking: **ordering by score** does not give every person a unique position. To create a completely deterministic order over records, a unique secondary key such as learner ID can be added.

### 6.3. Lexicographic Order

Given two sets with total orders, pairs can be ordered by **lexicographic order**:

\[
(a_1,a_2)<_{\mathrm{lex}}(b_1,b_2)
\]

when \(a_1<b_1\), or \(a_1=b_1\) and \(a_2<b_2\). This is the "sort by last name, then first name" or "by score, then ID" rule when all keys have defined comparison rules. If multiple records match on all keys, they still tie; a unique order requires distinguishing keys or an appropriate tie-breaking rule.

## 7. Operations on Relations and Closures

### 7.1. Union, Intersection, Inverse, and Composition

For \(R,S\subseteq A\times A\), we have:

- **Union \(R\cup S\):** pairs belonging to at least one of the two relations.
- **Intersection \(R\cap S\):** pairs belonging to both relations.
- **Inverse \(R^{-1}\):** \((b,a)\in R^{-1}\) when \((a,b)\in R\).
- **Composition \(S\circ R\):** \((a,c)\in S\circ R\) when there exists \(b\) such that \(aRb\) and \(bSc\).

On a graph, composing two relations corresponds to taking **two steps in the prescribed order**. To find all pairs connected by paths, one must consider arbitrary numbers of steps, not just two.

### 7.2. Reflexive, Symmetric, and Transitive Closures

The **closure** with respect to a property is the smallest relation (under set inclusion) containing the original relation and satisfying that property.

- **Reflexive closure:** add any missing \((a,a)\) for all \(a\in A\).
- **Symmetric closure:** add \((b,a)\) whenever \((a,b)\) is present.
- **Transitive closure:** add every \((a,c)\) required because there is a path from \(a\) to \(c\) of one or more edges.

For example, for \(R=\{(1,2),(2,3)\}\), the transitive closure adds \((1,3)\). If the graph has cycles, the transitive closure can contain pairs \((a,a)\) via cyclic paths returning to the start. By convention, reachability in **zero or more steps** is the **reflexive–transitive closure** \(R^*\); reachability in one or more steps is the transitive closure \(R^+\).

Taking the **equivalence closure** of initial contact pairs adds reflexivity, symmetry, and transitivity. The result is the connected components of the **undirected version** of the initial pairs. This explains why DSU produces equivalence classes from merge events.

### 7.3. Computational Cost Analysis

For a set of \(n\) elements and \(m\) initial pairs:

| Task | Implementation approach | Reference cost |
| --- | --- | --- |
| Check if pair is in relation? | Boolean matrix | \(O(1)\) lookup, \(O(n^2)\) memory |
| Check if pair is in relation? | Hash set storing pairs | \(O(1)\) average, \(O(m)\) memory |
| Find undirected connected components | DFS/BFS or DSU | DFS/BFS \(O(n+m)\) |
| Find all reachable pairs | BFS/DFS from each vertex | \(O(n(n+m))\) on adjacency list |
| Compute transitive closure on matrix | Warshall's algorithm | \(O(n^3)\) time, \(O(n^2)\) memory |

Warshall's algorithm updates the matrix with the rule: if \(i\to k\) and \(k\to j\) are reachable, then \(i\to j\) is reachable. This directly applies transitivity.

~~~python
def transitive_closure(relation: list[list[bool]]) -> list[list[bool]]:
    n = len(relation)
    if any(len(row) != n for row in relation):
        raise ValueError("Relation matrix must be square")
    reach = [row.copy() for row in relation]

    for k in range(n):
        for i in range(n):
            if reach[i][k]:
                for j in range(n):
                    reach[i][j] = reach[i][j] or reach[k][j]
    return reach


matrix = [
    [False, True, False],
    [False, False, True],
    [False, False, False],
]
closure = transitive_closure(matrix)
assert closure[0][2] is True  # 1 -> 2 -> 3
~~~

The function above computes the **transitive closure for paths of length at least one**, without automatically adding length-0 paths when there are no cycles. If \(R^*\) is needed, set the diagonal entries to **True** before or after running the algorithm. This also illustrates why mathematical specifications must be clear: "reachable" may or may not include length-0 paths.

## 8. Order and Dependency Graphs: Topological Sorting

In a curriculum, Logic must be taken before Algorithms; Data Structures must be taken before Advanced Databases. In a build system, a library must be built before compiling a component that depends on it. These constraints are typically modeled as a **directed acyclic graph (DAG)**.

### 8.1. Direct Edges vs. Full "Before" Relation

Place a directed edge \(A\to B\) when A is a **direct prerequisite** that must complete before B. The set of direct edges itself **need not be transitive**. If \(A\to B\) and \(B\to C\), there need not be a direct edge \(A\to C\), though A clearly must finish before C.

To obtain the full **before–after dependency relation**, take the **transitive closure** (paths of length one or more). If the graph is a DAG, that reachability relation is irreflexive and transitive—a **strict partial order**. If the graph has a cycle \(A\to B\to A\), it creates a contradiction requiring A before B and B before A under the assumption that tasks complete once in order.

~~~text
   Logic ------> Algorithms --------+
      |                             |
      +-------> Data Structures ----+---> Project
      |
      +-------> Computer Networks

Some courses have no dependency between them:
  Computer Networks and Algorithms can be taken in either order.
~~~

**Topological sorting** finds a total order of the vertices such that every directed edge \(u\to v\) places \(u\) before \(v\). It selects **one linear order compatible** with the partial order. A DAG may have multiple valid topological orders because some pairs are incomparable.

### 8.2. Kahn's Algorithm

Kahn's algorithm tracks the **in-degree** of each vertex, enqueues vertices with in-degree 0, and removes them from the graph one by one:

~~~python
from collections import deque


def topological_sort(tasks: list[str],
                     dependencies: list[tuple[str, str]]) -> list[str]:
    """Each pair (a, b) means a must be completed before b."""
    if len(set(tasks)) != len(tasks):
        raise ValueError("Task names must be unique")

    incoming = {task: 0 for task in tasks}
    outgoing = {task: [] for task in tasks}

    for before, after in dependencies:
        if before not in incoming or after not in incoming:
            raise ValueError("Edge references a nonexistent task")
        outgoing[before].append(after)
        incoming[after] += 1

    ready = deque(task for task in tasks if incoming[task] == 0)
    order = []

    while ready:
        task = ready.popleft()
        order.append(task)

        for next_task in outgoing[task]:
            incoming[next_task] -= 1
            if incoming[next_task] == 0:
                ready.append(next_task)

    if len(order) != len(tasks):
        raise ValueError("Dependency cycle detected; topological sort impossible")
    return order


tasks = ["Logic", "Algorithms", "Data", "Project"]
edges = [
    ("Logic", "Algorithms"),
    ("Logic", "Data"),
    ("Algorithms", "Project"),
    ("Data", "Project"),
]

order = topological_sort(tasks, edges)
assert order.index("Logic") < order.index("Algorithms")
assert order.index("Logic") < order.index("Data")
assert order.index("Algorithms") < order.index("Project")
assert order.index("Data") < order.index("Project")
~~~

Using adjacency lists, the algorithm runs in \(O(|V|+|E|)\) time and \(O(|V|+|E|)\) space including graph storage and output. On a graph with a cycle, vertices cannot all be removed via in-degree 0; checking output length detects the cycle. Adding a duplicate edge increases and then decreases in-degree twice; the algorithm still works if the list contains duplicate records, though in a set-based relation model edges should be normalized to avoid duplicate representations.

### 8.3. Why Not Just Use a Standard Sort Function?

A standard **sort** function expects a suitable comparator to decide element ordering. In a partial order, A and B may be incomparable; arbitrarily returning "A < B" or "B < A" can violate consistency. When the problem is **precedence constraints on a DAG**, use topological sorting to find a valid order; only apply a tie-breaking criterion when choosing among valid topological orders.

Schedulers may add optimization goals such as makespan, priority, or resource limits. A topological order guarantees **dependency correctness**, not **optimal execution time**.

## 9. Applications in Programs and Real Systems

### 9.1. Relational Databases

A join table between students and classes can be viewed as a relation:

\[
R\subseteq \text{Students}\times\text{Classes},
\]

where \((s,c)\in R\) means student \(s\) is enrolled in class \(c\).

~~~sql
CREATE TABLE enrollment (
    student_id VARCHAR(32) NOT NULL,
    class_id VARCHAR(32) NOT NULL,
    PRIMARY KEY (student_id, class_id)
);
~~~

The composite primary key prevents **duplicate enrollment pairs**. This is an example of a relation between two distinct sets, not an equivalence or order relation: one cannot ask "is it reflexive?" unless a relation is defined on **the same set**.

Although "relational databases" are rooted in set-theoretic and logical models, real DBMSs also feature **bag semantics** (query outputs may contain duplicate rows), `NULL` values, and three-valued logic. Hence SQL comparisons involving `NULL` cannot be reasoned about as simple two-valued mathematical set relations. Proving business invariants requires specifying the schema, `NOT NULL` constraints, keys, and comparison rules.

### 9.2. Access Control by Permission Sets

Let \(P(r)\) be the permission set of role \(r\). The relation

\[
r_1\preceq r_2\iff P(r_1)\subseteq P(r_2)
\]

is always **reflexive** and **transitive**. However, on a set of **distinct roles**, it may fail antisymmetry if two roles share the **exact same permission set**. In that case it is a **preorder**. Grouping roles with identical permissions into equivalence classes yields a partial order on **distinct permission sets**.

This shows that to use an order for comparing objects, one must specify whether **the objects are roles, permission sets, or equivalence classes of roles with equal permissions**. Changing the underlying set changes the relation's properties.

### 9.3. Compilation, Builds, and Job Scheduling

Build systems manage components via dependency relations. If library A is an input to B, then A must be ready before B. A valid dependency graph determines build order and identifies independent parts that can run concurrently. Parts with no dependency path between them can execute concurrently **provided they do not contend for shared resources or have other constraints**.

In job scheduling, transitivity derives indirect dependencies, while cycle detection catches configuration errors before execution.

### 9.4. Distributed Systems: Causal Order Is Not Absolute Wall-Clock Order

In distributed systems, the **happens-before** relation between events is typically defined from per-process order, message send/receive actions, and transitivity. Under the common strict formulation, this relation is irreflexive, transitive, and can leave **two events incomparable** (causally concurrent).

Two machines having clocks showing different timestamps is not enough to prove which event causally influenced the other. Techniques such as **Lamport clocks** or **vector clocks** help infer event ordering at varying levels of fidelity. This is a key example of a system needing to determine a **partial order of cause and effect**, rather than a single global timeline.

### 9.5. Grouping and Entity Resolution

Objects sharing a normalization key can be treated as equivalent if the normalization rule is a deterministic function:

\[
a\sim b\iff f(a)=f(b).
\]

This relation is automatically reflexive, symmetric, and transitive, provided \(f\) is defined for every object under consideration. However, **mathematically valid does not mean business-valid**. Two profiles with the same name or an unverified email address might belong to different people; merging them could corrupt data. Technical grouping equivalence must be kept separate from identity verification rules.

## 10. Pitfalls to Avoid

**"Antisymmetric means not symmetric."** False. Equality is both symmetric and antisymmetric. Antisymmetry only restricts two-way relations between *distinct* elements.

**"Not reflexive means irreflexive."** False. A relation may have self-loops at some elements and lack them at others; then it satisfies neither.

**"Equivalence means equality."** False. Equivalence allows distinct objects to belong to the same class under a chosen criterion. Congruence modulo is an example.

**"Nearness is an equivalence."** Not necessarily. Distance below a threshold is usually not transitive. All three axioms must be checked.

**"In a partial order, every pair can be placed before–after."** False. That is the requirement of a **total order**. Two incomparable elements are neither equal nor erroneous.

**"Minimal means least."** Not always. A poset can have multiple minimal elements and no least element; likewise for maximal and greatest.

**"Direct dependency edges are automatically transitive."** False. Obtaining all indirect dependencies requires the transitive closure. In a DAG, the direct-edge graph is just a compact representation.

**"Using sort solves every ordering problem."** False. For partial orders, an appropriate algorithm like topological sorting is required; multiple valid orders may exist.

**"Merging with DSU and then deleting links still works."** Not always. Standard DSU only supports merging and does not automatically split components upon edge removal.

## 11. How to Prove or Disprove a Property

Given a relation \(R\) on set \(A\), follow this procedure:

1. **State the underlying set and condition \(aRb\) clearly.** For example, positive integers with "\(a\mid b\)".
2. **Check reflexivity:** Prove \(aRa\) for all \(a\), or find a single \(a\) where it fails.
3. **Check symmetry/antisymmetry:** Write out both directions \(aRb\), \(bRa\). For antisymmetry, check whether both can hold when \(a\ne b\).
4. **Check transitivity:** Assume \(aRb\) and \(bRc\), and transform to deduce \(aRc\); if false, exhibit a counterexample triple.
5. **Conclude strictly from the definitions:** Equivalence needs reflexive, symmetric, transitive; non-strict partial order needs reflexive, antisymmetric, transitive.
6. **If finite:** Use a matrix or graph to search for counterexamples, then write out a complete argument when a general proof is required.

### Exercise 1 — Same-Remainder Relation

On \(\mathbb Z\), let \(aRb\iff a-b\) is divisible by 5. Prove that \(R\) is an equivalence relation, list the five distinct classes, and determine which class \(12\) belongs to.

**Hint:** Use divisibility of 0, negation, and addition. The five classes are \([0],[1],[2],[3],[4]\), and \(12\in[2]\) because \(12\equiv2\pmod 5\).

### Exercise 2 — Transitivity Counterexample

On \(\mathbb R\), let \(aRb\iff |a-b|<2\). Is \(R\) reflexive and symmetric? Is it transitive?

**Hint:** Reflexive because \(|a-a|=0<2\); symmetric because \(|a-b|=|b-a|\). Not transitive: \(0R1{.}5\) and \(1{.}5R3\), yet \(0\not R3\).

### Exercise 3 — Subsets and Minimal Elements

Consider \(P=\{\{a\},\{b\},\{a,b\}\}\) with relation \(\subseteq\). Find the minimal, maximal, least, and greatest elements.

**Answer:** The two minimal elements are \(\{a\},\{b\}\); the unique maximal element is \(\{a,b\}\), which is also the greatest element. There is no least element.

### Exercise 4 — Dependency Graph

Given tasks \(A,B,C,D\) with edges \(A\to C\), \(B\to C\), \(C\to D\). How many topological orders exist? If edge \(D\to A\) is added, what happens?

**Answer:** Initially there are two orders: \(A,B,C,D\) and \(B,A,C,D\). After adding \(D\to A\), there is a cycle \(A\to C\to D\to A\), so no topological order exists.

### Exercise 5 — Distinguishing Orders on Roles vs. Permissions

There are three roles \(r_1,r_2,r_3\) with permission sets \(P(r_1)=\{read\}\), \(P(r_2)=\{read\}\), \(P(r_3)=\{read,write\}\). Define \(r_iRr_j\iff P(r_i)\subseteq P(r_j)\). Is the relation on the three roles antisymmetric? How can the model be fixed into a poset?

**Answer:** Not antisymmetric because \(r_1Rr_2\) and \(r_2Rr_1\) while \(r_1\ne r_2\). Take **equivalence classes of roles with identical permissions** as the elements of the underlying set, and apply subset inclusion between the distinct permission sets.

### Exercise 6 — Modeling a Real-World Scenario

Choose one of the two problems:

- **Course topic management:** Topics have prerequisites; build the dependency graph, detect cycles, identify topics that can be studied in parallel, and produce a topological order.
- **Network device groups:** Devices are linked by bidirectional connections; model reachability, find connected components, and explain how adding a link between two devices in different components changes the partition.

For your chosen problem, write out the underlying set, relation definition, three properties to check, input data, output result, and expected algorithm complexity.

## 12. Summary

A **relation** is a set of ordered pairs. Six common properties—reflexive, irreflexive, symmetric, antisymmetric, asymmetric, and transitive—determine the logical structure of a relationship.

- **Equivalence:** reflexive + symmetric + transitive; yields **equivalence classes** and a **partition**. Algorithmically, Union–Find efficiently manages groups created by merge operations.
- **Non-strict partial order:** reflexive + antisymmetric + transitive; allows **incomparable** elements. Hasse diagrams and DAGs help visualize, store, and process dependencies.
- **Total order:** a partial order in which every pair is comparable. Topological sorting chooses a total order **compatible with** DAG constraints.
- **Closure:** adds required pairs to achieve a desired property, such as the transitive closure representing all indirect dependencies.

From core mathematics to applications, explicitly stating **the underlying set, relation direction, order type, transitivity, and invariants** prevents subtle design bugs. These concepts form the foundation for studying logic, graphs, data structures, OS scheduling, relational database modeling, and event ordering in distributed systems.
