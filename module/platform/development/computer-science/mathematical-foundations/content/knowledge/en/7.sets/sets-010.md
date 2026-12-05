# Partitions and pairwise disjoint blocks

When dividing a dataset into groups, we usually want each element to belong to exactly one group: neither omitted nor appearing in two different groups. Such a division is called a **partition**. The groups forming a partition are pairwise disjoint and their union equals the entire original set.

In the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, partitions help model data classification, divide state spaces, organize cases, and construct equivalence classes. This lesson belongs to the **Set Theory** chapter and focuses on the conditions for a partition, the meaning of disjoint blocks, how to verify whether a division is valid, and the relationship between partitions and equivalence relations.

After this lesson, you will be able to:

- Determine whether a family of sets is a partition of a given set.
- Distinguish two disjoint sets from two sets that may intersect.
- Thoroughly verify both requirements: the blocks cover the base set and are pairwise disjoint.
- Construct a partition from a classification criterion or an equivalence relation.
- Explain equivalence classes and use them to group data in computer science.
- Compare finer and coarser partitions and detect missing elements or elements assigned to multiple groups.

## 1. Two disjoint sets

Two sets A and B are called **disjoint** if they have no elements in common. Notation:

\[
A\cap B=\varnothing.
\]

In logical notation:

\[
\forall x\;\neg(x\in A\land x\in B).
\]

This means there exists no element belonging to both A and B.

For example, `A={1,3,5}` and `B={2,4,6}` are disjoint because one set contains odd numbers and the other contains even numbers. Conversely, if `C={1,2,3}`, then `A∩C={1,3}`, so A and C are not disjoint.

### Ways to check whether two sets are disjoint

- Compute the intersection `A∩B` and check whether the result equals `∅`.
- Assume there is an `x∈A∩B`, then prove that this cannot happen.
- Use classification conditions: if A contains elements with property P while B contains elements with a property excluding P, the two sets cannot have common elements.

A single common element is enough to disprove disjointness. For example, `4∈{2,4,6}` and `4∈{1,4,7}`, so the intersection of these two sets is non-empty.

## 2. Pairwise disjoint families of sets

For a family of sets `A₁,A₂,...,Aₙ`, we say they are **pairwise disjoint** if every pair of distinct sets is disjoint:

\[
\forall i,j\in\{1,\ldots,n\},\quad i\ne j
\Rightarrow A_i\cap A_j=\varnothing.
\]

For example, the three sets:

\[
A_1=\{1,4\},\qquad A_2=\{2,5\},\qquad A_3=\{3,6\}
\]

are pairwise disjoint. Each of the three pairs `(A₁,A₂)`, `(A₁,A₃)`, `(A₂,A₃)` has an empty intersection.

The pairwise condition is stronger than checking only a few pairs or checking only intersections of adjacent sets. If even a single pair `Aᵢ,Aⱼ` with `i≠j` has a common element, the family is no longer pairwise disjoint.

### Pairwise disjointness vs. common intersection

For three or more sets, we must distinguish:

- **Pairwise disjoint:** every pair of distinct sets has an empty intersection.
- **Empty common intersection:** the intersection of all the sets is empty.

The second condition is weaker. For instance:

\[
A=\{1,2\},\quad B=\{2,3\},\quad C=\{1,3\}.
\]

We have `A∩B∩C=∅`, yet every pair has a common element:

\[
A\cap B=\{2\},\quad A\cap C=\{1\},\quad B\cap C=\{3\}.
\]

Therefore, these three sets are not pairwise disjoint. When checking a partition, every pair of distinct blocks must be checked.

## 3. Partition of a set

Given a set X. A **partition** of X is a family of non-empty subsets of X that simultaneously satisfies:

1. **Covering:** the union of all blocks equals X.
2. **Pairwise disjoint:** any two distinct blocks have no elements in common.

If `Π={B₁,B₂,...,Bₙ}` is a partition of X, we write:

\[
\bigcup_{i=1}^{n}B_i=X,
\]

and

\[
\forall i\ne j,\quad B_i\cap B_j=\varnothing.
\]

Each `Bᵢ` is called a **block** of the partition. Under the standard definition, all blocks are non-empty. Every element of X lies in exactly one block.

### Why are both conditions needed?

- If the blocks are only pairwise disjoint, there may still be elements of X not belonging to any block.
- If the union of the blocks merely equals X, an element may appear in multiple blocks.
- Only when the blocks both cover X and are pairwise disjoint does every element belong to exactly one block.

For example, consider `X={1,2,3,4,5,6}`.

The family of sets:

\[
\Pi_1=\big\{\{1,2\},\{3,4\},\{5,6\}\big\}
\]

is a partition because the three blocks are non-empty, pairwise disjoint, and their union is X.

The family:

\[
\Pi_2=\big\{\{1,2\},\{3,4\}\big\}
\]

is not a partition of X because 5 and 6 are missing. The family:

\[
\Pi_3=\big\{\{1,2,3\},\{3,4,5,6\}\big\}
\]

is also not a partition because the element 3 lies in both blocks.

### Equivalent phrasing via "exactly one block"

A family of non-empty subsets is a partition of X if and only if:

\[
\forall x\in X,\quad
\text{there is exactly one block }B\in\Pi\text{ such that }x\in B.
\]

This statement combines both the covering and disjointness conditions:

- "At least one block" ensures no element is omitted.
- "At most one block" ensures no element is placed into multiple blocks.

## 4. Examples of constructing partitions

### Classifying integers by parity

Consider the set of integers `ℤ`. Define:

\[
E=\{n\in\mathbb{Z}\mid n\text{ is even}\},
\]

\[
O=\{n\in\mathbb{Z}\mid n\text{ is odd}\}.
\]

We have `E∪O=ℤ` because every integer is either even or odd. At the same time, `E∩O=∅` because no integer is both even and odd. Both E and O are non-empty. Therefore:

\[
\Pi=\{E,O\}
\]

is a partition of `ℤ`.

### Classifying by remainder upon division by 3

Consider the integers and three sets:

\[
R_0=\{n\in\mathbb{Z}\mid n\equiv0\pmod3\},
\]

\[
R_1=\{n\in\mathbb{Z}\mid n\equiv1\pmod3\},
\]

\[
R_2=\{n\in\mathbb{Z}\mid n\equiv2\pmod3\}.
\]

By division with remainder, each integer n has a unique representation `n=3q+r` with `r∈{0,1,2}`. Therefore, every integer belongs to exactly one of the three sets R₀, R₁, R₂. These three sets are pairwise disjoint and their union equals `ℤ`, so they form a partition.

For example, `-4=3(-2)+2`, so `-4∈R₂`; `0∈R₀`; `7∈R₁`.

### Partitioning a finite set by attribute

Let `X={a,b,c,d,e}` be a set of records. Suppose each record has a `status` field taking exactly one of three values `new`, `active`, `archived`. We can divide X into:

\[
B_{new}=\{x\in X\mid status(x)=new\},
\]

\[
B_{active}=\{x\in X\mid status(x)=active\},
\]

\[
B_{archived}=\{x\in X\mid status(x)=archived\}.
\]

If each record has exactly one status among these three, the blocks cover X and are pairwise disjoint. They form a partition of X, except in the case where one status has no records: then the corresponding block is empty and must be excluded from the partition family under the standard definition.

The condition "each record has exactly one status" is very important. If a record can simultaneously carry statuses `active` and `archived`, the groups can overlap. If there is another status not yet listed, the union of the groups does not cover X.

## 5. Partitions and equivalence relations

An **equivalence relation** on X is a relation `~` satisfying three properties:

- **Reflexive:** `x~x` for every `x∈X`.
- **Symmetric:** if `x~y`, then `y~x`.
- **Transitive:** if `x~y` and `y~z`, then `x~z`.

For an element `x∈X`, the **equivalence class** of x is the set of all elements equivalent to x:

\[
[x]=\{y\in X\mid y\sim x\}.
\]

The equivalence classes form a partition of X. Every element lies in its own class by reflexivity. If two classes share a common element, symmetry and transitivity show that they are actually equal. Every element of X belongs to a class, so the classes cover X and are pairwise equal or disjoint. Treating the distinct classes as blocks yields a partition.

### Example: same remainder modulo 3

On `ℤ`, define:

\[
a\sim b\quad\Longleftrightarrow\quad 3\mid(a-b).
\]

This means a and b have the same remainder when divided by 3. This relation is an equivalence relation:

- `a-a=0` is divisible by 3, so the relation is reflexive.
- If `3|(a-b)`, then `3|(b-a)`, so the relation is symmetric.
- If `3|(a-b)` and `3|(b-c)`, then `3|(a-c)`, so the relation is transitive.

The three equivalence classes are:

\[
[0]=\{..., -6,-3,0,3,6,9,...\},
\]

\[
[1]=\{..., -5,-2,1,4,7,10,...\},
\]

\[
[2]=\{..., -4,-1,2,5,8,11,...\}.
\]

These are precisely the sets R₀, R₁, R₂ used to partition the integers by remainder modulo 3.

### Converse: creating an equivalence relation from a partition

Given a partition `Π` of X. Define:

\[
x\sim y\quad\Longleftrightarrow\quad
\text{x and y lie in the same block of }\Pi.
\]

This relation is an equivalence relation:

- Every x lies in exactly one block, so x is in the same block as itself.
- If x is in the same block as y, then y is in the same block as x.
- If x is in the same block as y and y is in the same block as z, all three belong to one block, so x is in the same block as z.

Thus, there is a natural correspondence between partitions of X and equivalence relations on X: a partition determines the "same block" relation, while an equivalence relation determines the equivalence classes.

## 6. How can two divisions differ?

A set can have many partitions. Different partitions reflect different grouping criteria.

For example, with `X={1,2,3,4}`:

\[
\Pi_1=\{\{1,2\},\{3,4\}\},
\]

\[
\Pi_2=\{\{1,3\},\{2,4\}\},
\]

are both partitions of X but divide the elements in different ways.

### Finer partitions

A partition `Π₁` is called **finer** than `Π₂` if every block of `Π₁` lies entirely inside some block of `Π₂`. Then `Π₂` is a coarser partition.

Example:

\[
\Pi_{fine}=\{\{1\},\{2\},\{3,4\}\},
\]

\[
\Pi_{coarse}=\{\{1,2\},\{3,4\}\}.
\]

A finer partition has blocks smaller than or equal to the corresponding blocks of the coarser partition. Every fine block must be contained in a coarse block. Two partitions are equal if they have the same blocks.

### Discrete partition and single-block partition

For non-empty X, there are two special partitions:

- **Discrete partition:** each block has only one element, `{{x} | x∈X}`.
- **Single-block partition:** there is only the block X, i.e., `{X}`.

The discrete partition is the finest division: a singleton block cannot be split into smaller non-empty blocks. The single-block partition is the coarsest division: all elements lie in the same group.

If X is empty, by standard convention the partition of X is the empty family `∅` (with no blocks). One must not use `{∅}` as the partition of X, because the single element of that family is an empty block, violating the condition that blocks must be non-empty.

## 7. Counting elements with a partition

If X is a finite set and `Π={B₁,...,Bₖ}` is a partition of X, because the blocks are pairwise disjoint, the number of elements of X equals the sum of the numbers of elements of the blocks:

\[
|X|=\sum_{i=1}^{k}|B_i|.
\]

This identity is useful when checking data that has been grouped. If the sum of elements in the blocks is less than |X|, some elements may have been omitted. If the sum is greater than |X|, an element may have been counted multiple times due to overlapping blocks or duplicate data during counting.

For example, X has 20 elements and is divided into three blocks of sizes 5, 8, and 7. The sum `5+8+7=20` is consistent with the covering and disjointness conditions, but the count equality alone is not enough to prove a partition: one still needs to verify that the blocks are subsets of X and pairwise disjoint.

For a finite set with n elements, the number of ways to partition it into exactly k non-empty blocks is called the Stirling number of the second kind, denoted `S(n,k)`. The total number of partitions of an n-element set is the Bell number `B_n`. These numbers are useful in combinatorics and analyzing ways of grouping objects; in this lesson, what matters more is understanding that a valid division must satisfy the two structural conditions.

## 8. Applications in computer science

### Dividing datasets into mutually exclusive groups

In a system, records can be grouped by a field with a unique categorical value. For example, if each order has exactly one status in the set `{pending, paid, shipped, cancelled}`, the four corresponding record sets form a partition of the entire set of orders.

Partitions help aggregations avoid double counting. Order counts by each status can be summed to obtain the total number of orders, provided every record has one valid status and only one status at a time.

### Partitioning key spaces or data

A distributed system can divide a key domain into disjoint intervals, for instance:

\[
B_1=[0,99],\quad B_2=[100,199],\quad B_3=[200,299].
\]

If the key domain is the integers from 0 to 299, these three intervals cover the entire domain and are pairwise disjoint. Each key is routed to exactly one partition. If half-open intervals are used, consecutive regions can be expressed as `[0,100)`, `[100,200)`, and `[200,300)` so that boundaries are handled consistently.

When defining intervals, closed and open bounds must be consistent. If both partitions accept key 100, there will be overlap; if both exclude key 100, there will be a gap.

### Equivalence classes in data structures

In grouping problems, two objects can be considered equivalent if they have the same normalized key or the same characteristic. For example, strings grouped case-insensitively can use the relation:

\[
s\sim t\quad\Longleftrightarrow\quad
lower(s)=lower(t).
\]

The equivalence classes group strings like `"Chat"`, `"CHAT"`, and `"chat"` into the same group. When the relation is properly defined as an equivalence relation, the classes form a partition of the set of strings under consideration.

### Disjoint-set / Union-Find

The **Disjoint-set Union (DSU)** data structure, also called Union-Find, manages a set of elements divided into pairwise disjoint groups. The two main operations are:

- `find(x)`: find the representative of the group containing x.
- `union(x,y)`: merge the group containing x and the group containing y.

Each element belongs to exactly one group. When merging two distinct groups, the number of blocks in the partition decreases by one; if the two elements are already in the same group, the structure does not need to change the partition.

Pseudocode example:

```text
makeSet(x):
    parent[x] = x

find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]

union(x, y):
    rx = find(x)
    ry = find(y)
    if rx != ry:
        parent[ry] = rx
```

The code snippet only illustrates the idea. Efficient DSU implementations usually add union by rank/size and path compression. Those optimizations change how the representative tree is represented while still maintaining that each element belongs to exactly one component set.

### Checking the validity of a classification

When data is assigned to groups, two main errors can be checked:

- **Missing group:** an element of X does not belong to any group.
- **Duplicate group assignment:** an element belongs to two or more groups.

In databases, a unique classification condition can be supported by keys, constraints, and application checks. However, a field that holds multiple values or allows `NULL` must be handled according to the specific specification; if a record can have multiple labels, the label sets do not necessarily form a partition.

## 9. Procedure for checking a partition

Given a set X and a family of sets `Π={B₁,...,Bₖ}`, check in order:

1. **Domain:** clearly identify the base set X and ensure every block is a subset of X.
2. **Non-empty:** check each block `Bᵢ≠∅` according to the standard definition of a partition.
3. **Covering:** compute or prove `B₁∪...∪Bₖ=X`.
4. **Pairwise disjoint:** for all `i≠j`, check `Bᵢ∩Bⱼ=∅`.
5. **Conclusion:** only when all conditions hold is Π a partition of X.

Another practical way to check is to pick each element x in X and confirm that x belongs to exactly one block. This method is very useful when X is finite and can be listed.

| Question | Error to detect |
|---|---|
| Does every element of a block belong to X? | There is an element outside the base domain |
| Is there any element of X not yet assigned to a group? | Does not cover |
| Does any element appear in two different blocks? | Overlapping blocks |
| Is there an empty block? | Violates the non-empty block condition |
| Does each element have exactly one block? | Combines both covering and disjointness conditions |

## 10. Self-check exercises

**Exercise 1 – Disjointness.** Given `A={1,2,3}`, `B={4,5}`, and `C={3,6}`. Which pairs of sets are disjoint? Compute the necessary intersections to explain.

**Exercise 2 – Classifying partitions.** With `X={1,2,3,4,5,6}`, determine which family is a partition of X:

\[
\Pi_1=\{\{1,2\},\{3,4\},\{5,6\}\},
\]

\[
\Pi_2=\{\{1,2\},\{2,3\},\{4,5,6\}\},
\]

\[
\Pi_3=\{\{1,2\},\{3,4\}\}.
\]

For each family that is not a partition, point out the violated condition.

**Exercise 3 – Partition by remainder.** Prove that the remainder classes modulo 4 form a partition of `ℤ`. List the four classes and identify the class containing `-7`.

**Exercise 4 – Equivalence relation.** On the set of integers, define `a~b` when `5` divides `a-b`. Prove this is an equivalence relation and describe the equivalence classes.

**Exercise 5 – Finer partition.** Given:

\[
\Pi_1=\{\{1\},\{2\},\{3,4\}\},\qquad
\Pi_2=\{\{1,2\},\{3,4\}\}.
\]

Which partition is finer? Explain using the inclusion relation between blocks.

**Exercise 6 – Partition boundaries.** The key domain is the integers from 0 to 999. Divide the domain into 4 equal-sized partitions using half-open intervals. Explain why no key is omitted or accepted into two partitions.

**Exercise 7 – Union-Find.** Initially there are 5 elements `{1,2,3,4,5}`, each in its own group. Perform `union(1,2)`, `union(3,4)`, and `union(2,3)`. List the partition after each operation and state the number of remaining blocks.

**Comprehensive exercise:** A learning platform has a set U consisting of all learners. Learners are classified by account status `active`, `pending`, or `suspended`. Define the three corresponding sets, state the data conditions for them to form a partition of U, and give an example of a violation caused by a learner having no status or having two statuses simultaneously. Then explain how to represent the same grouping using an equivalence relation.

A valid partition ensures every element belongs to exactly one block. When constructing or checking a data division, clearly verify the base domain, covering, and pairwise disjointness; when blocks originate from an equivalence relation, verify all three properties: reflexivity, symmetry, and transitivity.