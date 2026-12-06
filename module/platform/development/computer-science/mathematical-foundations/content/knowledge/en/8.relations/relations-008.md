# Quotient sets and partitions induced by equivalence relations

In many problems, different objects are still treated as the same according to a given criterion. Two integers can be treated as the same if they have the same remainder when divided by 5; two strings can be treated as the same if after normalization they yield the same result; two vertices of a graph can belong to the same connected component. We can group equivalent objects into the same group, and then treat each group as a new object. The set structure created by such grouping is called a **quotient set**.

In the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, relations and sets help model how objects are linked or classified. This lesson belongs to the **Relations** chapter, focusing on how an equivalence relation induces equivalence classes, how those classes form a partition, and how to construct the quotient set from those classes.

After this lesson, you can:

- Check whether a relation is reflexive, symmetric, and transitive.
- Determine the equivalence class of an element and prove that two classes are either equal or disjoint.
- Construct the partition induced by an equivalence relation.
- Define the quotient set `X/~` and explain what the elements of the quotient set are.
- Use the projection map to relate the original set to the quotient set.
- Identify when a function or operation is well-defined on equivalence classes.
- Apply quotient sets to modular arithmetic, data grouping, and connected components of a graph.

## 1. Equivalence relations

Let X be a set. A **binary relation** R on X is a subset of the Cartesian product `X×X`. We write `x R y` if the pair `(x,y)` belongs to R.

A relation R on X is an **equivalence relation** if it satisfies all three properties:

1. **Reflexive:** every element is related to itself.

\[
\forall x\in X,\quad x\sim x.
\]

2. **Symmetric:** if x is equivalent to y, then y is equivalent to x.

\[
\forall x,y\in X,\quad x\sim y\Rightarrow y\sim x.
\]

3. **Transitive:** if x is equivalent to y and y is equivalent to z, then x is equivalent to z.

\[
\forall x,y,z\in X,\quad
(x\sim y\land y\sim z)\Rightarrow x\sim z.
\]

The symbol `~` is often used to denote an equivalence relation. These three properties ensure that grouping elements “treated as the same” produces consistent groups: an element is always in the same group as itself; the order of comparison does not change the result; and equivalence is carried across intermediate members.

### Example: same remainder modulo 4

On the set of integers `ℤ`, define:

\[
a\sim b\quad\Longleftrightarrow\quad 4\mid(a-b).
\]

Two integers are equivalent if their difference is divisible by 4, or in other words, they have the same remainder when divided by 4.

- **Reflexive:** `a-a=0`, and 4 divides 0, so `a~a`.
- **Symmetric:** if `a-b=4k`, then `b-a=4(-k)`, so `b~a`.
- **Transitive:** if `a-b=4k` and `b-c=4m`, then `a-c=4(k+m)`, so `a~c`.

Thus `~` is an equivalence relation on `ℤ`.

### Relations that are not equivalence relations

Not every relation can be used to form a quotient set in this way.

- The relation `≤` on integers is reflexive and transitive, but not symmetric: if `2≤3`, we do not have `3≤2`.
- The relation “is a parent of” is neither reflexive nor symmetric.
- The relation “has distance at most 1” on real numbers can be symmetric and reflexive, but not transitive: 0 is at distance at most 1 from 0.8, 0.8 is at distance at most 1 from 1.6, but the distance from 0 to 1.6 is greater than 1.

If one of the three properties is missing, groups defined by directly collecting elements related to a given element may overlap or fail to cover the set in the required way. Therefore, before constructing a quotient set, prove that the relation is an equivalence relation on the exact domain X.

## 2. Equivalence classes

Given an equivalence relation `~` on X and an element `x∈X`, the **equivalence class** of x is the set of all elements in X equivalent to x:

\[
\boxed{[x]=[x]_{\sim}=\{y\in X\mid y\sim x\}}.
\]

The notation `[x]` represents the group containing x. Because the relation is reflexive, `x~x`, so `x∈[x]`. Hence every equivalence class is non-empty.

### Equivalence classes modulo 4

For the relation `a~b` when `4|(a-b)`, the class of 0 is:

\[
[0]=\{..., -8,-4,0,4,8,12,...\}.
\]

The class of 1 is:

\[
[1]=\{..., -7,-3,1,5,9,13,...\}.
\]

Similarly:

\[
[2]=\{..., -6,-2,2,6,10,14,...\},
\]

\[
[3]=\{..., -5,-1,3,7,11,15,...\}.
\]

We have `[5]=[1]`, because 5 and 1 have the same remainder modulo 4. We also have `[-2]=[2]`. Different elements can serve as representatives for the same class; the equivalence class is the group, while a specific element is only a representative of that group.

## 3. Two equivalence classes are either equal or disjoint

The most important property of equivalence classes is: any two equivalence classes are either completely equal, or have no element in common.

### If two elements are equivalent, then their two classes are equal

Suppose `x~y`. We prove `[x]=[y]`.

Take an arbitrary element `z∈[x]`. By the definition of an equivalence class, `z~x`. Since `x~y` and the relation is transitive, it follows that `z~y`, so `z∈[y]`. Thus `[x]⊆[y]`.

Swapping the roles of x and y, or using symmetry `y~x`, we get `[y]⊆[x]`. By mutual inclusion:

\[
x\sim y\quad\Longrightarrow\quad[x]=[y].
\]

### If two classes have a common element, then the two classes are equal

Suppose:

\[
[x]\cap[y]\ne\varnothing.
\]

Then there exists z such that `z∈[x]` and `z∈[y]`. By definition:

\[
z\sim x\qquad\text{and}\qquad z\sim y.
\]

By symmetry, `x~z`; combining with `z~y` and transitivity, we have `x~y`. By the result just proved, `[x]=[y]`.

Therefore:

\[
\boxed{[x]=[y]\quad\text{or}\quad[x]\cap[y]=\varnothing.}
\]

An equivalent way to write this is:

\[
[x]=[y]\quad\Longleftrightarrow\quad x\sim y.
\]

This property explains why equivalence classes can be used as disjoint blocks. There is no case where two classes only partially overlap.

## 4. Partition induced by an equivalence relation

Let `~` be an equivalence relation on X. The family of all equivalence classes is:

\[
\Pi_{\sim}=\{[x]\mid x\in X\}.
\]

This family is called the **partition induced by the equivalence relation**.

To prove that `Π~` is a partition of X, we verify the conditions:

1. **Each class is non-empty:** because `x∈[x]` by reflexivity.
2. **Covers X:** for every `x∈X`, the element x belongs to class `[x]`; therefore the union of the classes equals X.
3. **Pairwise disjoint or equal:** if two classes have a common element, they are equal by the property in the previous section. When keeping only distinct classes in the family, every pair of distinct blocks is disjoint.

Therefore, the equivalence classes form a partition of X.

### Modulo 4 example

The same remainder modulo 4 relation on `ℤ` induces four classes:

\[
\Pi_{\sim}=\{[0],[1],[2],[3]\}.
\]

Every integer belongs to exactly one of the four classes. For instance:

- `12∈[0]` because `12-0=12` is divisible by 4.
- `-7∈[1]` because `-7-1=-8` is divisible by 4.
- `10∈[2]` because `10-2=8` is divisible by 4.
- `7∈[3]` because `7-3=4` is divisible by 4.

No integer can belong to two different classes, because if it belonged to both `[i]` and `[j]`, the two classes would have to be equal, implying i and j have the same remainder modulo 4.

### Case of an empty base set

If `X=∅`, there is no element x to form a class `[x]`. Then the family of equivalence classes is the empty family:

\[
\Pi_{\sim}=\varnothing.
\]

By the standard convention for partitions, the empty family is a partition of the empty set. If X is non-empty, every equivalence class is non-empty and there is at least one class.

## 5. Quotient set

The **quotient set** of X under the equivalence relation `~` is the set of all equivalence classes:

\[
\boxed{X/\sim=\{[x]\mid x\in X\}.}
\]

This notation is read as “X quotient by the equivalence relation ~”. The elements of `X/~` are the equivalence classes, meaning they are themselves subsets of X.

Points to distinguish:

- X contains the original objects.
- Each `[x]` is a subset of X consisting of all objects equivalent to x.
- `X/~` is the set of those classes.

The quotient set collapses all objects treated as equivalent into a single abstract representative for each group. Different but equivalent representatives x and y yield the same element `[x]=[y]` in the quotient set.

### Quotient set modulo 4

With X being `ℤ` and the same remainder modulo 4 relation:

\[
\mathbb{Z}/\sim=\{[0],[1],[2],[3]\}.
\]

We also commonly denote this quotient set as `ℤ/4ℤ` or `ℤ₄` when studying arithmetic modulo 4. The four elements of the quotient set are four residue classes, not four single integers.

For example, `[9]=[1]` and `[-3]=[1]`, because all these numbers have remainder 1 when divided by 4. Therefore `[9]` and `[−3]` do not create new elements in the quotient set.

### A quotient set is a set, not a list of representatives

If one writes:

\[
\{[0],[1],[2],[3],[4]\},
\]

then `[4]=[0]`. Because a set does not retain duplicate elements, this expression equals `{[0],[1],[2],[3]}`. When listing a quotient set, list each class only once. We often choose the most convenient representative, but the choice of representative does not change the equivalence class.

## 6. Projection map from X onto the quotient set

From the set X, we define the **canonical projection** (projection map):

\[
\pi:X\to X/\sim,\qquad \pi(x)=[x].
\]

This map sends each original element into the equivalence class containing it.

The projection map has two important properties:

- **Surjective:** every element of `X/~` is a class `[x]` for some `x∈X`, so there is always an element in X mapped to it.
- **Identifies equivalent elements:** `π(x)=π(y)` if and only if `[x]=[y]`, which is equivalent to `x~y`.

Therefore:

\[
\boxed{\pi(x)=\pi(y)\quad\Longleftrightarrow\quad x\sim y.}
\]

Elements in the same class have the same image under π; non-equivalent elements have two different classes as their images.

### Modulo 4 example

With `π:ℤ→ℤ/4ℤ`, we have:

\[
\pi(6)=[6]=[2],\qquad
\pi(10)=[10]=[2].
\]

Because `6~10`, both numbers are projected to the same class. Meanwhile, `π(7)=[3]`, which differs from `[2]`.

The projection map can be understood as a normalization operation: multiple different inputs are collapsed into the same value representing the class. However, the class `[x]` is still a set of equivalent elements, not necessarily a simple numerical value.

## 7. Well-defined functions on a quotient set

An operation on a quotient set needs to yield a result independent of which representative we choose in a class. If the same class can be represented by x or y, the result computed from x must be consistent with the result computed from y.

Suppose `f:X→Y` is a function. We want to define a function on the quotient set by:

\[
\bar f:X/\sim\to Y,\qquad \bar f([x])=f(x).
\]

For this definition to be valid, we need the condition:

\[
\boxed{x\sim y\Rightarrow f(x)=f(y).}
\]

In other words, f must take the same value on every element in the same equivalence class. When this condition holds, `f̄` is said to be **well-defined**.

If there exist `x~y` such that `f(x)≠f(y)`, the same class `[x]=[y]` would be assigned two different results. Then the formula `f̄([x])=f(x)` fails to determine a unique value.

### Example: squaring function modulo 4

On `ℤ`, consider the same remainder modulo 4 relation. We want to define:

\[
\bar f([x])=[x^2].
\]

If `x~y`, then `x≡y (mod 4)`. Then:

\[
x^2-y^2=(x-y)(x+y).
\]

Since `4|(x-y)`, it follows that `4|(x²-y²)`, so `x²~y²`. Therefore `[x²]=[y²]`, and the function above is well-defined.

For example, `[1]=[5]`, yet:

\[
[1^2]=[1],\qquad [5^2]=[25]=[1].
\]

The result does not depend on choosing 1 or 5 as the representative.

### Example of picking a representative that is not well-defined

Still on modulo 4 classes, try setting:

\[
g([x])=x.
\]

We have `[1]=[5]`, yet the formula above would require the same class to have a value of both 1 and 5. Therefore g is not a well-defined function from `ℤ/4ℤ` to `ℤ`.

Before defining an operation on a quotient set, prove that the result does not change when replacing a representative with an equivalent element.

## 8. Quotient sets and mathematical structures

In many fields, quotient sets are used to discard differences that do not matter for the question at hand.

### Modular arithmetic

Integers with the same remainder modulo n are treated as equivalent:

\[
a\equiv b\pmod n\quad\Longleftrightarrow\quad n\mid(a-b).
\]

The quotient set `ℤ/nℤ` has n equivalence classes, with representatives commonly chosen as:

\[
[0],[1],\ldots,[n-1].
\]

Addition and multiplication modulo n are defined on the classes:

\[
[a]+[b]=[a+b],\qquad [a]\cdot[b]=[ab].
\]

These two operations are well-defined because if a and b are replaced by numbers equivalent modulo n, the sum and product remain equivalent modulo n. This is the basis for building algebraic structures on the quotient set.

### Data normalization

Suppose strings are treated as equivalent if they yield the same result after normalization according to application rules, such as trimming whitespace at both ends and converting to lowercase. Set:

\[
s\sim t\quad\Longleftrightarrow\quad normalize(s)=normalize(t).
\]

If the `normalize` function is deterministic, the “has the same normalization result” relation is reflexive, symmetric, and transitive. The equivalence class of a string consists of all spellings that normalize to the same value.

For example, under the illustrative rule above, `" Chat "`, `"chat"`, and `"CHAT"` are in the same class. The quotient set represents the distinct normalized forms rather than every input spelling. In real systems, normalization rules need to be clearly specified regarding Unicode, accents, locale, and special characters; if the rule changes across environments, the classification may change.

### Connected components of a graph

In an undirected graph G, define two vertices u and v to be equivalent if there is a path connecting u to v. This relation is an equivalence relation:

- Each vertex has a path of length 0 to itself.
- If there is a path from u to v, one can go back from v to u.
- If there is a path from u to v and from v to w, concatenating the two paths yields a path from u to w.

The equivalence classes are precisely the **connected components** of the graph. The quotient set of the vertex set under this relation is the set of connected components. When analyzing structure at the group level, one can replace each component with a representative vertex in a quotient graph; edges between components must be defined according to the specific problem.

In a directed graph, the relation “there is a path from u to v” is not necessarily symmetric. To form an equivalence relation, one can use the relation “two vertices can reach each other” (there is a path from u to v and a path from v to u); the classes are then the strongly connected components.

### Grouping with Disjoint-set Union

The Disjoint-set Union (Union-Find) data structure maintains a dynamic partition of a set of elements. The `find` operation determines the current class of an element; `union` merges two classes when the problem relation indicates that the elements must belong to the same group.

In the connected components problem, each time an undirected edge `(u,v)` is processed, we perform `union(u,v)`. After processing the edges, two vertices have the same representative if and only if they belong to the same connected component. DSU maintains disjoint groups, meaning it maintains the partition induced by the relation “connected to each other through a sequence of processed edges”.

## 9. Creating an equivalence relation from a partition

The relationship between partitions and equivalence relations goes in both directions.

Let `Π` be a partition of X. Define:

\[
x\sim_{\Pi}y
\quad\Longleftrightarrow\quad
\text{x and y belong to the same block of }\Pi.
\]

This relation is an equivalence relation:

- **Reflexive:** each x belongs to exactly one block, so it is in the same block as itself.
- **Symmetric:** if x and y belong to the same block, then y and x also belong to that block.
- **Transitive:** if x, y are in the same block and y, z are in the same block, since the blocks of a partition are disjoint, the block containing y is unique; hence x, y, z belong to the same block.

The equivalence classes of `~Π` are precisely the blocks of Π. Therefore:

\[
\boxed{\text{Partition of X}\;\longleftrightarrow\;\text{Equivalence relation on X}.}
\]

This is a one-to-one correspondence: from an equivalence relation we obtain a partition via its classes; from a partition we obtain the “same block” relation. The two descriptions contain the exact same information about how elements are grouped together.

### Finite example

Let `X={a,b,c,d,e}` and the partition:

\[
\Pi=\{\{a,b\},\{c,d,e\}\}.
\]

The induced equivalence relation has the pairs:

\[
\begin{aligned}
R=\{&(a,a),(a,b),(b,a),(b,b),\\
&(c,c),(c,d),(c,e),(d,c),(d,d),(d,e),\\
&(e,c),(e,d),(e,e)\}.
\end{aligned}
\]

Two elements are equivalent when they belong to the same block. There is no pair like `(a,c)` in R because a and c belong to two different blocks.

Conversely, starting from this relation R, the class of a is `{a,b}` and the class of c is `{c,d,e}`. The quotient set is:

\[
X/R=\big\{\{a,b\},\{c,d,e\}\big\}.
\]

## 10. Common mistakes

- **Confusing an equivalence class with a single element:** `[x]` is the set of all elements equivalent to x, not just x.
- **Assuming different classes can partially overlap:** with an equivalence relation, two classes are either equal or completely disjoint.
- **Listing duplicate classes in the quotient set:** if `[x]=[y]`, they are only one element of `X/~`.
- **Forgetting to check all three properties:** a relation missing reflexivity, symmetry, or transitivity is not an equivalence relation.
- **Using an arbitrary representative without checking:** a function on a quotient set must produce a result independent of the representative.
- **Confusing the quotient set with a set of representatives:** the quotient set contains equivalence classes, not an arbitrarily chosen subset of X.
- **Failing to state the domain:** the same relation can be an equivalence on one domain yet not have the same meaning on another; all quantifiers and classes are understood within X.
- **Assuming every relation induces a partition:** only equivalence relations have classes that form a partition under the definition being studied.

A way to self-check is to take two elements x, y believed to be equivalent and verify `[x]=[y]`; then take two non-equivalent elements and check that their two classes are disjoint. If you find two classes that intersect without being equal, either the relation is missing an equivalence property or the class computation has an error.

## 11. Process for constructing a quotient set

When given a relation on a set X and asked to find the quotient set, follow these steps:

1. **Identify the domain:** write X clearly and the condition for a pair `(x,y)` to belong to the relation.
2. **Check equivalence:** prove reflexivity, symmetry, and transitivity.
3. **Find representative classes:** pick an x and write `[x]={y∈X | y~x}`.
4. **Merge duplicate classes:** if `[x]=[y]`, keep only one class in the quotient set.
5. **Check coverage and disjointness:** every element must belong to a class and distinct classes must be disjoint.
6. **Write the quotient set:** `X/~={[x] | x∈X}`.
7. **If defining an operation on the quotient set:** prove that the result does not depend on the chosen representative.

For infinite sets, there is no need to list every single element. Classes can be described by a condition or in general form, such as residue classes modulo n.

## 12. Self-check exercises

**Exercise 1 – Checking a relation.** On `ℤ`, define `a~b` when `3` divides `a-b`. Prove this is an equivalence relation by checking reflexivity, symmetry, and transitivity.

**Exercise 2 – Finding equivalence classes.** For the modulo 5 relation on `ℤ`, write `[0]`, `[1]`, `[2]`, `[3]`, `[4]`. Identify the classes containing `-8`, `12`, and `25`.

**Exercise 3 – Two classes are equal or disjoint.** Prove that if `[x]∩[y]` is non-empty, then `[x]=[y]`. Indicate clearly where symmetry and transitivity are used.

**Exercise 4 – Finite quotient set.** Given `X={1,2,3,4,5,6}` and the relation `x~y` when x and y have the same parity. Find all equivalence classes and write the quotient set `X/~`.

**Exercise 5 – From partition to relation.** Given `X={a,b,c,d}` and `Π={{a,c},{b},{d}}`. Write the “same block” relation as a set of ordered pairs and determine the equivalence classes.

**Exercise 6 – Well-defined function.** On `ℤ/3ℤ`, consider the rule `f̄([x])=[2x]`. Prove this rule is well-defined. Then consider the rule `ḡ([x])=x` with values in `ℤ` and explain why it is not well-defined.

**Exercise 7 – Path relation.** In an undirected graph, define two vertices to be equivalent when there is a path connecting them. Prove the three equivalence properties and explain why the classes are the connected components.

**Synthesis exercise:** A system stores string identifiers and wants to treat two identifiers as equivalent if they are the same after trimming whitespace at both ends and converting to lowercase. Define the normalization function and the corresponding equivalence relation; prove the three properties; describe the class of the string `" User-01 "`; write the quotient set in a general descriptive form; and check whether the function returning the original string length is well-defined on the quotient set.

Quotient sets allow replacing a group of equivalent objects with a single abstract element. Start from the equivalence relation, determine the classes, prove they form a partition, and then treat the set of classes as a new set. Whenever computing on a quotient set, always check whether the result is independent of the chosen representative.
