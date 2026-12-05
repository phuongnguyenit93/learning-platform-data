# Burnside's lemma for counting equivalence classes

In the **Advanced Combinatorics** chapter, this lesson presents Burnside's lemma, a tool for counting the number of distinct configurations when multiple configurations are regarded as equivalent under symmetries. Instead of trying to pick a representative for each equivalence class, we compute the number of configurations left fixed by each transformation and then take the average. This approach is especially useful when counting necklaces, polygon colorings, arrangements with symmetry, and configurations on graphs.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time it trains reasoning about correctness, analyzing algorithm growth, and modeling problems with mathematical notation and structures. Burnside's lemma connects group theory with counting principles, helping determine the number of genuinely distinct states when a system has transformations that do not alter the essence of a configuration.

After this lesson, learners can:

- Model symmetries using a group action on a set of configurations.
- Identify orbits and understand when two configurations are considered equivalent.
- Compute the fixed-point set of a transformation.
- State and prove Burnside's lemma using double counting.
- Apply the formula for the average number of fixed points to count configurations indistinguishable under symmetry.
- Compute the number of vertex colorings of a polygon under the action of a rotation group or dihedral group.
- Use permutation cycles to count the number of fixed configurations.
- Distinguish the number of labeled configurations from the number of equivalence classes of configurations.

## 1. Why do we need to count equivalence classes of configurations?

In many problems, two different descriptions can represent essentially the same configuration. For example, a necklace can be rotated without creating a new necklace. If flipping the necklace over is also allowed, two views symmetric under flipping are also considered equivalent.

If we directly count all color strings or all position-assigned arrangements, we will count the same symmetric configuration multiple times. There are two approaches:

- List the configurations and manually choose one representative for each equivalence class.
- Use the symmetries and the number of configurations fixed by each transformation to directly compute the number of classes.

Burnside's lemma provides the second approach. It does not require equivalence classes to have the same size; this very property makes Burnside's averaging formula stronger than dividing the total number of configurations by a fixed class size.

## 2. Group action on a set of configurations

Let `G` be a finite group and `X` be a finite set of configurations. A **group action** of `G` on `X` is a mapping:

\[
G\times X\to X,\qquad (g,x)\mapsto g\cdot x,
\]

satisfying two conditions:

1. The identity element `e` does not change a configuration:

\[
e\cdot x=x.
\]

2. Composition agrees with group multiplication:

\[
(gh)\cdot x=g\cdot(h\cdot x).
\]

Meaning: each element `g∈G` is an allowed transformation, and applying two transformations successively corresponds to multiplying two elements in the group.

### Example: rotation group of an equilateral triangle

An equilateral triangle has three shape-preserving rotations: rotations by 0°, 120°, and 240°. The three rotations form the cyclic group `C₃`. If `X` is the set of colorings of the three vertices with two colors, each rotation permutes the color positions and produces a new configuration (possibly identical to the original configuration).

In the problem of counting configurations up to rotational symmetry, two colorings are considered equivalent if a rotation transforms one coloring into the other.

## 3. Orbits and equivalence relations

For a configuration `x∈X`, the **orbit** of `x` under the action of `G` is the set:

\[
Orb(x)=\{g\cdot x\mid g\in G\}.
\]

The orbit contains all configurations obtainable from `x` via transformations in the group.

Define the relation:

\[
x\sim y\quad\Longleftrightarrow\quad
\exists g\in G:\ y=g\cdot x.
\]

This is an equivalence relation:

- **Reflexive:** using the identity element `e`, we have `x=e·x`, so `x∼x`.
- **Symmetric:** if `y=g·x`, then `x=g⁻¹·y`, so `y∼x`.
- **Transitive:** if `y=g·x` and `z=h·y`, then `z=(hg)·x`, so `x∼z`.

Therefore the orbits partition `X` into disjoint classes. The number of distinct configurations when ignoring symmetries is precisely the number of orbits, denoted `|X/G|`.

<text color="secondary" size="sm">Illustrative diagram: each group of connected points represents an orbit; symmetries only move configurations within the same group.</text>

```mermaid
flowchart LR
    subgraph O1[Quỹ đạo 1]
      A[x₁] --- B[x₂]
      B --- C[x₃]
    end
    subgraph O2[Quỹ đạo 2]
      D[y₁] --- E[y₂]
    end
    subgraph O3[Quỹ đạo 3]
      F[z₁]
    end
```

## 4. Fixed points of a transformation

For `g∈G`, a configuration `x∈X` is called a **fixed point** of `g` if:

\[
g\cdot x=x.
\]

The set of all configurations left unchanged by `g` is:

\[
Fix(g)=\{x\in X\mid g\cdot x=x\}.
\]

The number of fixed points of `g` is `|Fix(g)|`.

A transformation can leave some configurations unchanged while changing others. For example, a 120° rotation of a triangle fixes a coloring where all three vertices have the same color, but does not fix a coloring with only one red vertex and the other two blue.

The identity element `e` always leaves every configuration unchanged:

\[
Fix(e)=X,\qquad |Fix(e)|=|X|.
\]

## 5. Statement of Burnside's lemma

**Burnside's lemma** (also called the orbit-counting theorem) states that if a finite group `G` acts on a finite set `X`, then the number of orbits equals the average number of fixed points of the elements in the group:

\[
\boxed{
|X/G|=\frac{1}{|G|}\sum_{g\in G}|Fix(g)|
}.
\]

Where:

- `|G|` is the number of transformations in the group.
- `Fix(g)` is the set of configurations unchanged when applying transformation `g`.
- `|X/G|` is the number of equivalence classes of configurations, i.e., the number of distinct configurations when ignoring symmetries in `G`.

We need to compute the number of configurations left fixed by each transformation, sum all those counts, and divide by the number of transformations. The result is always a non-negative integer because it equals the number of orbits.

## 6. Proof of Burnside's lemma by double counting

We count the set of pairs:

\[
S=\{(g,x)\in G\times X\mid g\cdot x=x\}.
\]

A pair `(g,x)` belongs to `S` when transformation `g` leaves configuration `x` unchanged.

### Counting by transformation

For each `g∈G`, there are exactly `|Fix(g)|` configurations `x` such that `(g,x)∈S`. Therefore:

\[
|S|=\sum_{g\in G}|Fix(g)|.
\]

### Counting by configuration

For each `x∈X`, the subgroup fixing `x` is called the **stabilizer**:

\[
Stab(x)=\{g\in G\mid g\cdot x=x\}.
\]

The number of pairs with second component equal to `x` is `|Stab(x)|`. Therefore:

\[
|S|=\sum_{x\in X}|Stab(x)|.
\]

The orbit–stabilizer theorem states:

\[
|Orb(x)|\cdot|Stab(x)|=|G|.
\]

Consider a single orbit `O`. All elements in the same orbit have stabilizers of the same size, so:

\[
\begin{aligned}
\sum_{x\in O}|Stab(x)|
&=|O|\cdot|Stab(x_0)|\\
&=|G|.
\end{aligned}
\]

Each orbit contributes exactly `|G|` pairs to the sum. If there are `r` orbits, then:

\[
|S|=r|G|.
\]

Combining the two counts:

\[
\sum_{g\in G}|Fix(g)|=r|G|.
\]

Dividing both sides by `|G|`, we obtain:

\[
r=\frac{1}{|G|}\sum_{g\in G}|Fix(g)|.
\]

Since `r=|X/G|`, this is precisely Burnside's formula.

## 7. Example 1: coloring three vertices of a triangle up to rotational symmetry

Color the three vertices of an equilateral triangle using two colors, say red and blue. The vertex-labeled colorings are:

\[
|X|=2^3=8.
\]

We consider two colorings equivalent if one is obtained from the other by a rotation of the triangle. The rotation group `C₃` has three elements:

- `e`: rotate 0° (identity).
- `r`: rotate 120°.
- `r²`: rotate 240°.

### Counting fixed points

| Transformation | Condition for a coloring to be fixed | Number of fixed colorings |
|---|---|---:|
| `e` | All colorings are fixed | 8 |
| `r` | All three vertices must have the same color | 2 |
| `r²` | All three vertices must have the same color | 2 |

Applying Burnside's lemma:

\[
|X/C_3|=\frac{8+2+2}{3}=4.
\]

Thus there are 4 distinct colorings when ignoring rotational symmetry. We can describe them by the number of red vertices: 0, 1, 2, or 3. With the same number of red vertices, any choice of positions can be transformed into another by a rotation.

This example shows that the number of labeled colorings is 8, while the number of genuinely distinct colorings under rotational symmetry is only 4.

## 8. Example 2: coloring vertices of a square up to all symmetries

Consider the four vertices of a square, each colored with one of two colors. Two colorings are considered equivalent if they can be transformed into each other via a rotation or reflection of the square.

The symmetry group of a square is the dihedral group `D₄`, which has 8 elements:

- 1 identity.
- 3 non-identity rotations: 90°, 180°, 270°.
- 4 reflections: two axes passing through the two pairs of opposite vertices and two axes passing through the midpoints of opposite pairs of edges.

For a permutation of vertices, a coloring is left unchanged when every vertex in the same cycle of the permutation has the same color. If the transformation has `c` cycles on the four vertices, the number of fixed colorings is `2ᶜ`.

| Transformation type | Count | Number of vertex cycles | Fixed colorings per transformation |
|---|---:|---:|---:|
| Identity | 1 | 4 | `2⁴=16` |
| Rotate 90° or 270° | 2 | 1 | `2¹=2` |
| Rotate 180° | 1 | 2 | `2²=4` |
| Reflect across axis through two opposite vertices | 2 | 3 | `2³=8` |
| Reflect across axis through midpoints of two opposite edges | 2 | 2 | `2²=4` |

The total number of fixed points across all transformations is:

\[
16+2\cdot2+4+2\cdot8+2\cdot4=48.
\]

By Burnside's lemma:

\[
|X/D_4|=\frac{48}{8}=6.
\]

Thus there are 6 distinct colorings of a square when both rotations and reflections are allowed.

Point to note: if only rotations are allowed, the acting group has only 4 elements and the counting result can differ. One must determine precisely which transformations are allowed before applying the formula.

## 9. Counting fixed points using permutation cycles

Many group actions on a set of positions can be represented by permutations. If a transformation `g` partitions `n` positions into `c(g)` disjoint cycles, then a coloring with `q` colors is fixed by `g` if and only if all positions in each cycle have the same color.

Each cycle has `q` independent color choices. Therefore:

\[
\boxed{|Fix(g)|=q^{c(g)}.}
\]

This result applies when configurations are assignments of one of `q` colors to each position and the group acts by permuting positions, without acting further on the color names.

With `n` positions, we can:

1. Write the permutation corresponding to the symmetry.
2. Decompose the permutation into disjoint cycles.
3. Count the number of cycles `c(g)`.
4. Compute `q^{c(g)}`.

Then sum the values for all group elements and divide by `|G|`.

## 10. Formula for counting necklaces by rotations

Consider a necklace with `n` positions, each colored with one of `q` colors. We treat two colorings as equivalent if one is obtained from the other by a rotation; flips are not yet counted as symmetries.

The rotation group is the cyclic group `Cₙ`. A rotation by `k` positions partitions the positions into:

\[
\gcd(n,k)
\]

cycles. Therefore the number of colorings fixed by that rotation is:

\[
q^{\gcd(n,k)}.
\]

Applying Burnside's lemma, the number of distinct necklaces is:

\[
\boxed{
N(n,q)=\frac1n\sum_{k=0}^{n-1}q^{\gcd(n,k)}
},
\]

with the convention `gcd(n,0)=n`.

### Example: 4-position necklace, 2 colors

With `n=4`, `q=2`, the cycle counts of the four rotations are respectively:

| Rotation | `gcd(4,k)` | Fixed colorings |
|---|---:|---:|
| `k=0` | 4 | 16 |
| `k=1` | 1 | 2 |
| `k=2` | 2 | 4 |
| `k=3` | 1 | 2 |

Therefore:

\[
N(4,2)=\frac{16+2+4+2}{4}=6.
\]

There are 6 distinct necklaces if colorings are identified only through rotations.

## 11. Stabilizers and orbit size

For a configuration `x`, the stabilizer:

\[
Stab(x)=\{g\in G\mid g\cdot x=x\}
\]

contains all transformations leaving `x` unchanged. The orbit–stabilizer theorem states:

\[
\boxed{|Orb(x)|=\frac{|G|}{|Stab(x)|}.}
\]

If a configuration has many internal symmetries, its stabilizer is large and its orbit is small. If a configuration has no symmetries other than the identity, its stabilizer has only one element and its orbit has size `|G|`.

This explains why equivalence classes can have different sizes. For example, a coloring with all vertices the same color is fixed by every rotation, whereas an asymmetric coloring may be fixed only by the identity. Therefore we cannot always divide the total number of configurations by `|G|` to count the number of orbits.

Burnside's lemma handles differences in orbit size by averaging the fixed-point counts.

## 12. When can we divide directly by the group size?

If every configuration has a stabilizer consisting only of the identity element, the action is called a **free action**. Then every orbit has exactly `|G|` elements, so:

\[
|X/G|=\frac{|X|}{|G|}.
\]

This is a special case of Burnside's lemma. If there is a configuration fixed by a non-identity transformation, the action is not free and orbits can have size smaller than `|G|`.

For example, the rotation group `C₃` acting on colorings of three vertices with two colors is not free: the two monochromatic colorings are fixed by every rotation. Thus we cannot take `8/3` to count the number of classes; Burnside's lemma gives the exact result 4.

## 13. Burnside's lemma and counting via canonical representatives

Another way to count equivalence classes is to choose one **canonical representative** in each orbit, such as the lexicographically smallest string. Then the number of equivalence classes equals the number of canonical representatives.

The representative method can be useful when actual configurations must be enumerated. However, defining and proving a representative selection rule can be complex, especially when the group is large or configurations have many symmetries.

Burnside's lemma only needs to compute the number of configurations fixed by each transformation. It is usually suitable when:

- Symmetries can be described clearly.
- Configurations invariant under each transformation are easy to count.
- Only the number of equivalence classes is needed, without enumerating individual representatives.

Both methods answer the same counting question, but suit different computational goals.

## 14. Assumptions to check

Before using Burnside's lemma, confirm:

1. `G` is a finite group, not merely an arbitrary set of transformations.
2. `X` is a finite set of configurations.
3. Each transformation in `G` maps a valid configuration to a valid configuration.
4. The identity transformation leaves every configuration unchanged.
5. Composition of transformations follows group multiplication.
6. The equivalence relation to be counted is indeed the relation generated by the action of the chosen group.

If a symmetry is omitted, we may count too many classes. If a transformation disallowed by the problem is included, we may merge configurations that ought to be treated as distinct.

For example, counting necklaces may only identify rotations, whereas counting bracelets usually identifies both rotations and flips. The two models use two different groups and can yield different results.

## 15. Common mistakes

| Mistake | Why is it wrong or insufficient? | How to fix |
|---|---|---|
| Dividing total configurations by `|G|` in every case | Orbits can have different sizes | Check whether the action is free or use Burnside's lemma |
| Forgetting the identity element | The identity element fixes the entire configuration set | Compute `|Fix(e)|=|X|` |
| Identifying the wrong symmetry group | The equivalence relation is altered | Explicitly state whether rotations, flips, reflections, or relabelings are allowed |
| Miscounting permutation cycles | The fixed coloring count `q^{c(g)}` depends precisely on the number of cycles | Write the cycle decomposition before computing |
| Assuming every transformation fixes the same number of configurations | Different transformations can have different cycle structures | Compute `|Fix(g)|` separately for each element type |
| Taking the average without verifying a group action | Burnside's formula requires a valid group action | Check the action axioms and finiteness |
| Confusing labeled configurations with equivalence classes | One class can contain multiple position assignments | Clearly determine whether the target object is configurations or orbits |
| Using a rotation group when the problem also allows flips | Omits allowed symmetries | Use the dihedral group when rotations and reflections must be identified |

## 16. Procedure for applying Burnside's lemma

When needing to count configurations up to symmetry, proceed as follows:

1. **Identify the configuration set `X`:** fully describe the labeled configurations and compute `|X|` if possible.
2. **Identify symmetries:** list allowed rotations, reflections, or permutations.
3. **Form the group `G`:** check identity, inverses, and closure under composition.
4. **Define the action:** describe how each transformation acts on positions or configuration components.
5. **Compute fixed points:** for each `g`, find `Fix(g)` or directly count `|Fix(g)|`.
6. **Use cycles if appropriate:** if `g` permutes positions and has `c(g)` cycles, the number of fixed colorings equals `q^{c(g)}`.
7. **Sum and average:** compute the sum of fixed-point counts and divide by `|G|`.
8. **Verify the result:** the number of orbits must be a non-negative integer; compare with direct enumeration on small cases if possible.
9. **Interpret:** clearly state which types of symmetry the result has identified.

Before concluding, ask yourself:

- Does the group being used match the problem's notion of "equivalence"?
- Is the configuration set finite and preserved by the group?
- Was the identity included with `|Fix(e)|=|X|`?
- On what condition are the fixed points of each transformation counted?
- Can permutation cycles be used to simplify counting?
- Is the average result an integer?

## 17. Key takeaways

- A group action describes allowed symmetries on a set of configurations.
- The orbit of a configuration consists of all configurations obtainable from it via transformations in the group.
- Orbits are the classes of an equivalence relation; the number of configurations indistinguishable under symmetry is the number of orbits.
- `Fix(g)` is the set of configurations left unchanged by transformation `g`.
- Burnside's lemma: `|X/G|=(1/|G|)Σ_{g∈G}|Fix(g)|`.
- The proof of Burnside's lemma relies on double counting pairs `(g,x)` satisfying `g·x=x` and the orbit–stabilizer theorem.
- For a permutation with `c` cycles acting on positions colored with `q` colors, the number of fixed configurations is `q^c`.
- Dividing `|X|` directly by `|G|` is valid only when the action is free; Burnside's lemma applies even when symmetric configurations exist.
- One must identify the correct symmetry group: rotations only, or both rotations and reflections.
