# Transitivity and how to verify it

Relations help describe how objects are connected to one another: one number divides another, one person is an ancestor of another, one vertex has a path to another vertex, or one set is a subset of another set. In many problems, we need to know whether a relation preserves its connection when two consecutive links are chained together. That property is called **transitivity**.

Transitivity is one of the fundamental properties of relations. It appears in order relations, equivalence relations, subset relations, divisibility relations, and reachability relations in graphs. Knowing how to check transitivity helps us verify a relational model, detect missing links, and understand the structure of data.

## 1. Relations on a set

Given a set \(A\). A **binary relation on \(A\)** is a subset of the Cartesian product \(A\times A\):

\[
R\subseteq A\times A.
\]

If \((a,b)\in R\), we can write \(aRb\), meaning \(a\) is related to \(b\) by \(R\).

For example, with \(A=\{1,2,3\}\), the less-than relation can be written as:

\[
R=\{(1,2),(1,3),(2,3)\}.
\]

We have \(1R2\), \(1R3\), \(2R3\), but not \(3R1\). Each ordered pair indicates a directed connection from the first object to the second object.

Transitivity is considered for relations on the same set, because the output of the first link must serve as the input of the second link. For a relation from \(A\) to \(B\), i.e., \(R\subseteq A\times B\), two pairs cannot automatically be chained together without first specifying additional structure that allows composition.

## 2. Definition of transitivity

A relation \(R\) on \(A\) is called **transitive** if for all \(a,b,c\in A\):

\[
(aRb\land bRc)\rightarrow aRc.
\]

Written in set notation:

\[
\forall a,b,c\in A,\quad
((a,b)\in R\land(b,c)\in R)\Rightarrow(a,c)\in R.
\]

Meaning: if \(a\) is related to \(b\), and \(b\) is related to \(c\), then \(a\) must be related to \(c\).

The definition can be read in three steps:

1. Choose any three elements \(a,b,c\) in \(A\).
2. If both pairs \((a,b)\) and \((b,c)\) belong to \(R\),
3. then the pair \((a,c)\) must also belong to \(R\).

The “if ... then ...” condition is crucial. If there are no two consecutive pairs \((a,b)\) and \((b,c)\), that case does not violate transitivity.

## 3. Examples of transitive relations

### 3.1. The less-than-or-equal-to relation

On the set of integers, consider the relation \(aRb\) when \(a\le b\). If:

\[
a\le b\quad\text{and}\quad b\le c,
\]

then by the transitivity of numerical order:

\[
a\le c.
\]

Because this holds for all integers \(a,b,c\), the relation \(\le\) is transitive.

### 3.2. The divisibility relation

On the set of positive integers, define \(aRb\) when \(a\mid b\), meaning there exists an integer \(k\) such that \(b=ak\).

Suppose \(a\mid b\) and \(b\mid c\). Then there exist \(k,l\) such that:

\[
b=ak,\qquad c=bl.
\]

Substituting the first expression into the second expression:

\[
c=(ak)l=a(kl).
\]

Since \(kl\) is an integer, it follows that \(a\mid c\). Therefore, the divisibility relation on the positive integers is transitive.

### 3.3. The subset relation

On a family of sets, consider the relation \(XRY\) when \(X\subseteq Y\). If:

\[
X\subseteq Y\quad\text{and}\quad Y\subseteq Z,
\]

then every element of \(X\) belongs to \(Y\), and every element of \(Y\) belongs to \(Z\). Therefore \(X\subseteq Z\), so the subset relation is transitive.

### 3.4. The “is an ancestor of” relation

If \(a\) is an ancestor of \(b\), and \(b\) is an ancestor of \(c\), then \(a\) is also an ancestor of \(c\). Therefore, the ancestor relation (not counting a person as an ancestor of themselves) is transitive.

This example is often useful when modeling hierarchical trees, directory trees, or organizational hierarchies.

## 4. Counterexamples: non-transitive relations

To prove that a relation is not transitive, it suffices to find a triple \(a,b,c\) such that:

\[
aRb,\qquad bRc,\qquad \neg(aRc).
\]

Such a triple is a **counterexample** to transitivity.

Consider:

\[
A=\{1,2,3\},\qquad
R=\{(1,2),(2,3)\}.
\]

We have \(1R2\) and \(2R3\), but \((1,3)\notin R\), i.e., \(1R3\) does not hold. Therefore \(R\) is not transitive.

A real-world example is the relation “stands immediately in front of” in a line of people. If A stands immediately in front of B and B stands immediately in front of C, then A does not stand immediately in front of C. This relation is not transitive.

It is not necessary to check every triple to disprove transitivity: a single counterexample is enough. Conversely, to prove a relation is transitive, one must prove the condition holds for every triple in the domain.

## 5. How transitivity differs from other relation properties

Transitivity should not be confused with reflexivity or symmetry.

| Property | Condition | Interpretation |
|---|---|---|
| Reflexive | \(\forall a\in A,\ aRa\) | Each element is related to itself |
| Symmetric | \(aRb\Rightarrow bRa\) | Swapping two elements preserves the relation |
| Antisymmetric | \((aRb\land bRa)\Rightarrow a=b\) | Both directions hold only when the two elements are equal |
| Transitive | \((aRb\land bRc)\Rightarrow aRc\) | Chaining two consecutive links still yields a direct link |

A relation can be transitive without being reflexive. For instance, the strict less-than relation \(<\) on the integers is transitive, but \(a<a\) never holds, so it is not reflexive.

A relation can be reflexive and symmetric yet not transitive. For example, on \(A=\{1,2,3\}\), take:

\[
R=\{(1,1),(2,2),(3,3),(1,2),(2,1),(2,3),(3,2)\}.
\]

This relation is reflexive and symmetric, but \(1R2\) and \(2R3\) hold without \(1R3\), so it is not transitive.

Conversely, a transitive relation is not necessarily symmetric. The relation \(\le\) is transitive, but \(2\le3\) does not imply \(3\le2\).

## 6. How to verify a finite relation

Suppose \(A\) is finite and the relation \(R\subseteq A\times A\) is given as a list of pairs. Transitivity can be checked by examining all triples of elements.

### 6.1. Triple-scanning algorithm

For each pair \((a,b)\in R\), find every pair \((b,c)\in R\). Whenever a consecutive pair is found, check whether \((a,c)\) belongs to \(R\). If it is missing, the relation is not transitive.

~~~text
isTransitive(A, R):
    for each a in A:
        for each b in A:
            if (a, b) is in R:
                for each c in A:
                    if (b, c) is in R and (a, c) is not in R:
                        return false
    return true
~~~

The algorithm returns false immediately when a counterexample is found. If the entire scan finishes without finding a violation, the relation is transitive.

If \(n=|A|\), the algorithm checks at most \(n^3\) triples. When membership testing in \(R\) takes \(O(1)\) average time using a hash set, the running time is \(O(n^3)\). If a linear list is used to check whether a pair belongs to \(R\), the membership cost will be higher and must be factored into the complexity.

### 6.2. Checking using pairs in the relation

The algorithm can be written more directly:

~~~text
isTransitive(R):
    for each (a, b) in R:
        for each (u, c) in R:
            if u == b and (a, c) is not in R:
                return false
    return true
~~~

The algorithm only examines pairs that actually belong to \(R\). If \(R\) is represented as a hash set to test \((a,c)\in R\), the number of consecutive pair checks is at most \(|R|^2\). This approach can be useful when the relation is sparse, i.e., has few pairs compared to \(|A|^2\).

The condition \(u=b\) ensures that the second pair starts at the ending element of the first pair. Then the two pairs have the form \((a,b)\) and \((b,c)\).

## 7. Verification using the relation matrix

With \(A=\{a_1,\ldots,a_n\}\), represent the relation \(R\) by a Boolean matrix \(M\):

\[
M_{ij}=
\begin{cases}
1,&(a_i,a_j)\in R,\\
0,&(a_i,a_j)\notin R.
\end{cases}
\]

The matrix indicates whether there is a direct link from \(a_i\) to \(a_j\).

The Boolean product of \(M\) with itself is defined by:

\[
(M^2)_{ij}
=\bigvee_{k=1}^{n}(M_{ik}\land M_{kj}).
\]

The entry \((M^2)_{ij}=1\) when there exists at least one \(a_k\) such that \(a_iRa_k\) and \(a_kRa_j\). In other words, \(M^2\) represents the ability to go from \(a_i\) to \(a_j\) through exactly two links.

Therefore, the relation \(R\) is transitive if and only if:

\[
M^2\le M
\]

entrywise, meaning every position equal to 1 in \(M^2\) must also equal 1 in \(M\). This can be written equivalently as \(R\circ R\subseteq R\).

### 7.1. Matrix example

With \(A=\{1,2,3\}\) and \(R=\{(1,2),(2,3),(1,3)\}\), the relation matrix is:

\[
M=
\begin{bmatrix}
0&1&1\\
0&0&1\\
0&0&0
\end{bmatrix}.
\]

The two-step links \(1R2\) and \(2R3\) create a two-step path from 1 to 3. The Boolean matrix \(M^2\) has value 1 at position \((1,3)\), and that position is already 1 in \(M\). No other two-step links need to be added, so \(M^2\le M\) and the relation is transitive.

If the pair \((1,3)\) is removed, the entry \((M^2)_{13}\) is still 1 while \(M_{13}=0\). The condition \(M^2\le M\) no longer holds, matching the counterexample noted earlier.

## 8. Transitivity and paths in graphs

View the relation \(R\) as the directed edge set of a graph. A pair \((a,b)\in R\) is an edge from \(a\) to \(b\). When there are two consecutive edges:

\[
a\rightarrow b\rightarrow c,
\]

transitivity requires that there must be a direct edge:

\[
a\rightarrow c.
\]

This is different from reachability via a path. A graph can have a path from \(a\) to \(c\) through \(b\) without having the direct edge \((a,c)\). The relation “there is a path from \(a\) to \(c\)” is generally transitive, because two paths can be concatenated into a longer path.

For example, if \(Reachable(a,b)\) means there exists a path from \(a\) to \(b\), and \(Reachable(b,c)\), we join the two paths at \(b\) to obtain a path from \(a\) to \(c\). If paths of length 0 are included by convention, the reachability relation is also reflexive.

Meanwhile, the relation “there is a direct edge” is not necessarily transitive. Edges \(a\to b\) and \(b\to c\) do not force the edge \(a\to c\) to exist.

## 9. Transitive closure

If a relation is not yet transitive, we can add the missing pairs to obtain the smallest transitive relation containing the original relation. That relation is called the **transitive closure**.

For the edge relation of a graph, the transitive closure represents the relation of having a path between vertices. If \(R\) is the direct edge relation, the transitive closure contains \((a,c)\) when there is a path of length at least 1 from \(a\) to \(c\).

A common algorithm for computing the transitive closure is Warshall's algorithm. The idea is to successively allow intermediate vertices \(k\) to be used on paths:

~~~text
reach = adjacencyMatrix
for k = 1 to n:
    for i = 1 to n:
        for j = 1 to n:
            reach[i][j] =
                reach[i][j] OR (reach[i][k] AND reach[k][j])
~~~

After processing all intermediate vertices, reach[i][j] indicates whether there is a path from \(i\) to \(j\) according to the initialization convention. If the reachability relation is desired to be reflexive, additionally initialize reach[i][i] = true for all \(i\). If only paths with at least one edge are desired, initialize from the original edges and preserve the proper handling of cycles.

Warshall's algorithm has time complexity \(O(n^3)\) and uses an \(O(n^2)\) matrix. The transitive closure is useful when reachability between many pairs of vertices needs to be queried repeatedly.

## 10. Transitivity in mathematical structures

### 10.1. Equivalence relations

An equivalence relation must simultaneously be reflexive, symmetric, and transitive. Transitivity ensures that if \(a\) is equivalent to \(b\), and \(b\) is equivalent to \(c\), then \(a\) and \(c\) also belong to the same equivalence class.

For example, the relation “has the same remainder when divided by 3” on the integers is an equivalence relation. If \(a\) has the same remainder as \(b\), and \(b\) has the same remainder as \(c\), then \(a\) also has the same remainder as \(c\).

### 10.2. Order relations

A partial order relation must normally be reflexive, antisymmetric, and transitive. The relation \(\subseteq\) on sets is an example. If \(A\subseteq B\) and \(B\subseteq C\), then \(A\subseteq C\).

Transitivity allows inferring a relation between two elements even when only links through an intermediate element are known.

## 11. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Checking only a few triples and concluding the relation is transitive | Transitivity requires holding for all triples | Use a general proof or check all finite triples |
| Claiming a relation is transitive because a path exists | A two-step path does not mean a direct edge exists | Distinguish the direct-edge relation from the reachability relation |
| Confusing transitivity with reflexivity | One property inspects a chain of two links, the other inspects \(aRa\) | Write out each definition formula separately |
| Missing the pair \((a,c)\) when chaining \((a,b)\) and \((b,c)\) | Failing to check the conclusion of the definition | Match the corresponding start and end pairs |
| Checking membership with a list while analyzing complexity as a hash set | Linear lookup does not cost \(O(1)\) | State the data structure representing \(R\) explicitly |
| Using ordinary arithmetic matrices instead of Boolean product | Arithmetic multiplication/addition does not express existence of an intermediate | Use AND for multiplication and OR for addition |
| Adding pairs to a relation without checking the target | May add unnecessary pairs or fail to form the smallest closure | Only add pairs implied by the required paths |

## 12. Self-check exercises

**Question 1.** State the definition of transitivity using quantifiers and implication.

**Question 2.** Given \(A=\{1,2,3,4\}\) and \(R=\{(1,2),(2,3),(1,3),(3,4),(2,4)\}\). Is the relation transitive? Check all possible chains of links.

**Question 3.** Given \(R=\{(a,b),(b,c)\}\) on the set \(\{a,b,c\}\). Which pair needs to be added to make the relation transitive? After adding it, is the relation transitive?

**Question 4.** Why is the strict less-than relation \(<\) on the integers transitive but not reflexive?

**Question 5.** A graph has edges \(u\to v\) and \(v\to w\), but no edge \(u\to w\). Is the direct-edge relation transitive? Is the path relation transitive?

**Question 6.** For a Boolean matrix \(M\), what condition is equivalent to transitivity of the relation?

### Answer key

1. \(\forall a,b,c\in A,\ ((aRb\land bRc)\rightarrow aRc)\).
2. Checking transitivity: \(1R2\) and \(2R3\) require \(1R3\), which is present; \(2R3\) and \(3R4\) require \(2R4\), which is present; \(1R3\) and \(3R4\) require \(1R4\), which is missing. Therefore, the relation is not transitive.
3. \((a,c)\) needs to be added. Then no two-link chain lacks a direct connecting pair, so the relation is transitive.
4. If \(a<b\) and \(b<c\), then \(a<c\); however, no integer satisfies \(a<a\), so the relation is not reflexive.
5. The direct-edge relation is not transitive because \((u,w)\) is missing. The path relation is transitive because concatenating the two paths at \(v\) produces a path from \(u\) to \(w\).
6. \(M^2\le M\) entrywise, where matrix multiplication is Boolean multiplication.

## Conclusion

A relation \(R\) on \(A\) is transitive when every chain \(aRb\) and \(bRc\) implies \(aRc\). One can prove this property by general reasoning, disprove it with a counterexample, or check a finite relation by scanning triples or using the Boolean product of its relation matrix. Transitivity is the foundation of equivalence relations, order relations, and reachability in graphs; distinguishing direct edges from paths helps avoid many mistakes when modeling algorithms.
