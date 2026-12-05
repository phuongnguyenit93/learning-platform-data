# Orbit counting and the role of symmetry

In **Computer Science Mathematical Foundations**, many counting problems have outcomes that differ only because of how positions are named or how a configuration is rotated or flipped. If those changes do not alter the essence of the object, we must regard them as the same outcome. For example, two necklaces with the same sequence of beads but starting to be read from two different positions are usually considered one necklace; a bracelet can even be flipped over and still be the same arrangement.

To count such configurations, we model the structure-preserving transformations using a **symmetry group**. Configurations related to one another through these transformations form an **orbit**. Instead of counting individual labeled configurations, we count the number of orbits. **Burnside's lemma** states that the number of orbits equals the average number of configurations left fixed by each symmetry in the group.

This lesson develops the concepts of group actions, orbits, and stabilizers; proves the orbit–stabilizer theorem and Burnside's lemma; and then applies them to necklaces, bracelets, and coloring problems. These concepts help eliminate overcounting systematically in combinatorics, graphs, schedules, and state models.

## 1. Why must symmetry be taken into account?

Suppose there are four positions arranged around a circle and each position is colored with one of three colors. If we number the positions from 0 to 3, a configuration can be written as a tuple:

\[
x=(A,B,C,A).
\]

There are in total:

\[
3^4=81
\]

color tuples if the positions are numbered and distinguished.

However, if the object is a necklace, rotating the necklace does not create a new design. For instance:

\[
(A,B,C,A),\quad (B,C,A,A),\quad
(C,A,A,B),\quad (A,A,B,C)
\]

are merely four choices of starting point to read the same necklace.

If we count all 81 tuples without merging configurations that are equivalent under rotation, we are counting labeled position assignments rather than genuinely distinct necklaces.

Symmetry appears when certain transformations do not change the object according to the problem's criteria. The transformations may be:

- Rotating a polygon or a necklace.
- Flipping a shape or a bracelet.
- Renaming vertices of a graph while preserving adjacency.
- Permuting positions that have equivalent roles.
- Relabeling states in a model where labels carry no physical meaning.

To count accurately, we must determine precisely which transformations are considered to preserve the object.

## 2. Symmetry groups

A **group** \(G\) is a set of transformations together with composition, satisfying four properties:

1. There is an identity transformation \(e\), which leaves objects unchanged.
2. The composition of two transformations in the group remains in the group.
3. Every transformation has an inverse in the group.
4. Composition is associative.

In finite counting problems, we usually consider finite groups. The number of elements in the group is denoted \(|G|\).

### Rotation group of a circle

For a circle with \(n\) positions, the rotation group \(C_n\) consists of \(n\) transformations:

\[
e,r,r^2,\ldots,r^{n-1},
\]

where \(r\) is a one-step rotation. We have:

\[
r^n=e.
\]

For example, \(C_4\) consists of no rotation, rotating 90°, 180°, and 270° around the center of a square.

### Dihedral group

If both rotations and flips are allowed, we use the **dihedral group**. The notation \(D_n\) in this lesson denotes the symmetry group of a regular \(n\)-sided polygon, having:

\[
|D_n|=2n.
\]

The group consists of \(n\) rotations and \(n\) reflections across symmetry axes.

For necklaces, usually only rotations are considered equivalent. For bracelets, flips may also be considered equivalent. Thus the two problems have different symmetry groups.

## 3. Group actions on a set of configurations

A group \(G\) **acts** on a set \(X\) if each transformation \(g\in G\) and each configuration \(x\in X\) determine a new configuration \(g\cdot x\in X\), while satisfying:

\[
e\cdot x=x
\]

and:

\[
(g h)\cdot x=g\cdot(h\cdot x).
\]

Here \(gh\) is the composition \(g\) after \(h\), following the same convention as the action.

An important condition is that a transformation must take a valid configuration to a still-valid configuration. If a flip violates a constraint of the problem, that flip must not be included in the group action being considered.

### Example: action on color sequences

Consider a color sequence with four positions:

\[
x=(A,B,C,A).
\]

A rotation by one position produces:

\[
r\cdot x=(A,A,B,C)
\]

if we cyclically shift the positions according to the chosen convention. Subsequent rotations produce other ways of reading the same necklace.

The set \(X\) may consist of all color sequences of length four. The group \(C_4\) acts on \(X\) by permuting the positions.

## 4. Orbits: configurations considered equivalent

For a configuration \(x\in X\), the **orbit** of \(x\) under the action of \(G\) is:

\[
\boxed{\operatorname{Orb}(x)=
\{g\cdot x\mid g\in G\}}.
\]

The orbit consists of all configurations obtainable from \(x\) by an allowed symmetry.

Two configurations \(x,y\) are considered equivalent if there exists \(g\in G\) such that:

\[
y=g\cdot x.
\]

This relation is an equivalence relation:

- Reflexive: \(e\cdot x=x\).
- Symmetric: if \(y=g\cdot x\), then \(x=g^{-1}\cdot y\).
- Transitive: if \(y=g\cdot x\) and \(z=h\cdot y\), then \(z=(hg)\cdot x\).

Therefore, the orbits partition the set \(X\): every configuration lies in exactly one orbit. The number of distinct objects when ignoring symmetries is precisely the number of orbits.

The number of orbits is denoted:

\[
|X/G|.
\]

This notation means the number of equivalence classes of \(X\) under the action of \(G\), not ordinary division between two numbers.

## 5. Stabilizers and configurations with self-symmetry

Not every configuration produces an orbit with the same number of elements. A configuration may be left unchanged by some symmetries other than the identity.

The **stabilizer** of \(x\) is:

\[
\boxed{\operatorname{Stab}(x)=
\{g\in G\mid g\cdot x=x\}}.
\]

The transformations in the stabilizer are the self-symmetries of the configuration \(x\).

For example, the color sequence `ABAB` has four positions and consider the rotation group \(C_4\):

- Rotate 0 positions: leaves the sequence unchanged.
- Rotate 1 position: becomes `BABA`.
- Rotate 2 positions: returns to `ABAB`.
- Rotate 3 positions: becomes `BABA`.

Thus the stabilizer consists of rotating 0 and rotating 2 positions, having two elements. The orbit consists only of the two sequences `ABAB` and `BABA`.

In contrast, the sequence `AABC` has four distinct rotations, so its stabilizer contains only the identity.

The more self-symmetries a configuration has, the smaller its orbit generally is.

## 6. Orbit–stabilizer theorem

For a finite group \(G\) acting on \(X\), we have:

\[
\boxed{
|\operatorname{Orb}(x)|
=\frac{|G|}{|\operatorname{Stab}(x)|}
}.
\]

This is the **orbit–stabilizer theorem**.

### Meaning

If no symmetry other than the identity fixes \(x\), then:

\[
|\operatorname{Stab}(x)|=1
\]

and the orbit has the full \(|G|\) configurations.

If there are many self-symmetries, the stabilizer is larger and the orbit is smaller.

### Proof idea

Consider two transformations \(g,h\in G\). They produce the same configuration when acting on \(x\) if:

\[
g\cdot x=h\cdot x.
\]

This is equivalent to:

\[
h^{-1}g\cdot x=x,
\]

i.e., \(h^{-1}g\in\operatorname{Stab}(x)\).

Therefore, the transformations taking \(x\) to the same element of the orbit form a coset of the stabilizer. Each coset has exactly \(|\operatorname{Stab}(x)|\) elements. The cosets partition \(G\), so:

\[
|G|=|\operatorname{Orb}(x)|\,
|\operatorname{Stab}(x)|.
\]

Dividing both sides by the size of the stabilizer yields the formula.

### Example

For the sequence `ABAB` under the group \(C_4\):

\[
|G|=4,\qquad
|\operatorname{Stab}(x)|=2.
\]

Therefore:

\[
|\operatorname{Orb}(x)|=\frac42=2.
\]

## 7. Why can't we always divide the total number of configurations by the number of symmetries?

A common pitfall is taking the total number of configurations and dividing by \(|G|\). This works only when every orbit has the full \(|G|\) elements, i.e., the action is a **free action**: no element is left fixed by any transformation other than the identity.

In the four-position color sequence example, the sequence `ABAB` has an orbit of only two elements under \(C_4\), because rotating 180° fixes it. Sequences without self-symmetries can have four-element orbits.

Because orbit sizes can differ, the quotient:

\[
\frac{|X|}{|G|}
\]

is not always an integer and does not necessarily equal the number of orbits.

The orbit–stabilizer theorem explains the difference among orbits; Burnside's lemma gives a general counting formula without having to list each orbit individually.

## 8. Fixed points of a symmetry

For \(g\in G\), the set of configurations left unchanged by \(g\) is called the **fixed-point set**:

\[
\operatorname{Fix}(g)=
\{x\in X\mid g\cdot x=x\}.
\]

The number of configurations left unchanged is:

\[
|\operatorname{Fix}(g)|.
\]

For example, when rotating a necklace, a configuration is only left unchanged if the colors repeat periodically according to the angle of rotation.

The identity transformation fixes every configuration, so:

\[
|\operatorname{Fix}(e)|=|X|.
\]

A non-identity symmetry usually fixes only a subset of configurations. However, the number of fixed configurations depends on the type of symmetry and the conditions of the problem.

## 9. Burnside's lemma

**Burnside's lemma** states that the number of orbits of a finite group \(G\) acting on a finite set \(X\) is the average number of fixed points of the transformations in the group:

\[
\boxed{
|X/G|=
\frac{1}{|G|}
\sum_{g\in G}|\operatorname{Fix}(g)|
}.
\]

This is the core formula for counting configurations up to symmetry.

### How to understand it

1. List all symmetries \(g\in G\).
2. For each transformation, count the number of configurations unchanged under that transformation.
3. Sum the fixed-point counts.
4. Divide the sum by the number of symmetries in the group.

We do not need to find each orbit individually. We only need to compute the number of configurations fixed by each transformation.

### Why does taking the average give the number of orbits?

It can be proved by counting pairs:

\[
(g,x)\quad\text{satisfying }g\cdot x=x.
\]

Counting by transformation \(g\), the number of pairs is:

\[
\sum_{g\in G}|\operatorname{Fix}(g)|.
\]

Counting by configuration \(x\), the number of transformations fixing \(x\) is \(|\operatorname{Stab}(x)|\), so the total number of pairs is:

\[
\sum_{x\in X}|\operatorname{Stab}(x)|.
\]

Consider a single orbit \(O\). Every element in the orbit has a stabilizer of the same size, and by the orbit–stabilizer theorem:

\[
|O|\cdot|\operatorname{Stab}(x)|=|G|.
\]

Hence, each orbit contributes exactly \(|G|\) pairs. If there are \(r\) orbits, the total number of pairs is \(r|G|\). It follows that:

\[
\sum_{g\in G}|\operatorname{Fix}(g)|=r|G|.
\]

Dividing by \(|G|\) is precisely Burnside's formula.

## 10. Example: counting four-bead necklaces with three colors

There are four positions around a necklace. Each position is colored with one of three distinct colors. Two configurations are considered the same if they differ only by a rotation.

We need to count the number of distinct necklaces, i.e., the number of orbits of the rotation group \(C_4\).

The total number of position-numbered configurations is:

\[
|X|=3^4=81.
\]

The group \(C_4\) has four rotations.

### Identity

No rotation fixes every configuration:

\[
|\operatorname{Fix}(e)|=3^4=81.
\]

### Rotations by 90° and 270°

For a configuration to remain unchanged after a quarter turn, all four positions must have the same color. There are three choices:

\[
|\operatorname{Fix}(r)|=3,
\qquad
|\operatorname{Fix}(r^3)|=3.
\]

### Rotation by 180°

After half a turn, position 0 swaps with 2 and position 1 swaps with 3. A configuration is fixed when:

\[
x_0=x_2,\qquad x_1=x_3.
\]

There are three choices for the pair of positions 0 and 2, and three choices for the pair 1 and 3:

\[
|\operatorname{Fix}(r^2)|=3^2=9.
\]

### Applying Burnside's lemma

Number of distinct necklaces:

\[
\begin{aligned}
|X/C_4|
&=\frac{81+3+9+3}{4}\\
&=\frac{96}{4}\\
&=\boxed{24}.
\end{aligned}
\]

Thus there are 24 four-bead necklaces with three colors if only rotations are considered equivalent.

## 11. Necklaces and bracelets: when are flips also counted?

Necklaces and bracelets may look similar, yet their equivalence criteria differ:

- **Necklaces:** two colorings are considered the same if one is obtained from the other by a rotation.
- **Bracelets:** in addition to rotations, flips are also considered equivalent.

Therefore:

- Necklaces use the rotation group \(C_n\), with \(n\) elements.
- Bracelets use the dihedral group \(D_n\), with \(2n\) elements.

One must not automatically include reflections in the group if the object has orientation or if front/back faces are meaningful. The symmetry group must accurately reflect the equivalence condition of the problem.

## 12. Example: counting four-bead bracelets with three colors

Again there are four positions and three colors. This time, two configurations are considered the same if they differ by a rotation or a flip. We use the dihedral group \(D_4\), consisting of eight symmetries.

The four rotations were computed in the previous section, with total fixed points:

\[
81+3+9+3=96.
\]

There remain four reflections, divided into two types.

### Two reflections across the two pairs of opposite vertices

Each axis passes through two opposite positions. The two positions lying on the axis are fixed individually; the remaining two positions swap with each other.

A fixed configuration has:

- Three choices for the first fixed position.
- Three choices for the second fixed position.
- Three shared choices for the swapped pair of positions.

Therefore, each reflection of this type fixes:

\[
3^3=27
\]

configurations. There are two such transformations.

### Two reflections across the two pairs of opposite edges

Each axis passes through the midpoints of two opposite edges, passing through no bead positions. The four positions form two swapped pairs. Each pair must have the same color, so the number of fixed configurations is:

\[
3^2=9.
\]

There are two reflections of this type.

### Applying Burnside's lemma

Total number of fixed points across all eight symmetries:

\[
96+27+9+27+9=168.
\]

Number of distinct bracelets:

\[
\boxed{|X/D_4|=\frac{168}{8}=21}.
\]

Thus:

- There are 24 necklaces if only rotations are ignored.
- There are 21 bracelets if both rotations and flips are ignored.

The count decreases because some necklaces become equivalent when flips are allowed.

## 13. Counting colorings using permutation cycles

In position-coloring examples, a symmetry permutes the positions. Each permutation can be decomposed into **disjoint cycles**.

A configuration is fixed by a permutation when all positions in the same cycle have the same color. If the permutation has \(c(g)\) disjoint cycles and there are \(q\) colors, then:

\[
\boxed{|\operatorname{Fix}(g)|=q^{c(g)}}.
\]

### Example

Consider the permutation:

\[
(0\ 2)(1\ 3).
\]

This permutation has two cycles: position 0 swaps with 2, and position 1 swaps with 3. With three colors, each pair can choose a color independently:

\[
|\operatorname{Fix}(g)|=3^2=9.
\]

That is precisely the number of configurations fixed by the 180° rotation of a square.

The cycle formula allows computing fixed points quickly without testing every coloring.

## 14. General formula for necklaces

With \(n\) positions around a circle and \(q\) colors, the number of distinct necklaces under rotation is:

\[
\boxed{
N(n,q)=\frac1n
\sum_{d\mid n}\varphi(d)\,q^{n/d}
}.
\]

Where:

- \(d\mid n\) means \(d\) is a positive divisor of \(n\).
- \(\varphi(d)\) is Euler's totient function, counting the integers from 1 to \(d\) coprime to \(d\).
- \(q\) is the number of allowed colors.

This formula is the result of grouping rotations by cycle structure. Rotations with the same number of cycles have the same number of fixed configurations.

With \(n=4,q=3\), the divisors of 4 are 1, 2, 4:

\[
\begin{aligned}
N(4,3)
&=\frac14\left(
\varphi(1)3^4+
\varphi(2)3^2+
\varphi(4)3^1
\right)\\
&=\frac14(81+9+6)\\
&=24.
\end{aligned}
\]

The result matches direct application of Burnside's lemma.

## 15. General formula for bracelets

With \(n\) positions and \(q\) colors, the number of distinct bracelets under rotation and reflection is:

\[
B(n,q)=\frac{1}{2n}
\left(
\sum_{d\mid n}\varphi(d)q^{n/d}+R(n,q)
\right),
\]

where the contribution from reflections is:

\[
R(n,q)=
\begin{cases}
nq^{(n+1)/2},&n\text{ odd},\\[4pt]
\frac n2q^{n/2+1}+\frac n2q^{n/2},
&n\text{ even}.
\end{cases}
\]

When \(n\) is odd, each reflection axis passes through one position and the gap between two opposite positions; there are \((n+1)/2\) position cycles. When \(n\) is even, there are two types of axes:

- \(n/2\) axes passing through two opposite positions, creating \(n/2+1\) cycles.
- \(n/2\) axes passing through two opposite gaps, creating \(n/2\) cycles.

With \(n=4,q=3\):

\[
R(4,3)=2\cdot3^3+2\cdot3^2=72.
\]

Therefore:

\[
B(4,3)=\frac{96+72}{8}=21.
\]

This formula helps count bracelets with large numbers of positions without having to list each reflection individually.

## 16. Extension: cycle index polynomial and Pólya's theorem

Burnside's lemma only needs the total number of cycles of each permutation if every color is allowed to appear freely. When we want to track how many times each color appears or impose weights on colors, we must retain information about the length of each cycle.

For \(g\in G\), let \(c_j(g)\) be the number of cycles of length \(j\) in the position permutation induced by \(g\). The **cycle index polynomial** of the group is:

\[
\boxed{
Z_G(x_1,\ldots,x_n)
=\frac1{|G|}
\sum_{g\in G}
x_1^{c_1(g)}x_2^{c_2(g)}
\cdots x_n^{c_n(g)}
}.
\]

If there are \(q\) colors without weight distinctions and each cycle can choose one of the \(q\) colors, substituting:

\[
x_j=q
\]

for all \(j\) yields the number of coloring orbits:

\[
Z_G(q,q,\ldots,q).
\]

Pólya's theorem extends this approach by substituting variables according to the generating function of the color set, allowing us to count configurations by the quantity of each color. This is a powerful tool when counting graph colorings, necklaces with constrained bead counts per color, or weighted labelings.

## 17. Implementing Burnside's lemma in Python

Given a group acting on positions, we can represent each symmetry by a permutation. The function below counts the number of cycles in a permutation, then uses the formula \(q^{c(g)}\) to compute the number of fixed configurations.

```python
def cycle_count(permutation):
    """Count disjoint cycles in a permutation of 0..n-1."""
    n = len(permutation)
    visited = [False] * n
    cycles = 0

    for start in range(n):
        if not visited[start]:
            cycles += 1
            current = start

            while not visited[current]:
                visited[current] = True
                current = permutation[current]

    return cycles


def count_orbits(n, colors, include_reflections=False):
    """Count colorings up to rotations, optionally including reflections."""
    transformations = []

    # Rotations: i -> i + shift (mod n)
    for shift in range(n):
        transformations.append(
            tuple((i + shift) % n for i in range(n))
        )

    # Reflections: i -> axis - i (mod n)
    if include_reflections:
        for axis in range(n):
            transformations.append(
                tuple((axis - i) % n for i in range(n))
            )

    fixed_total = sum(
        colors ** cycle_count(permutation)
        for permutation in transformations
    )

    return fixed_total // len(transformations)


print(count_orbits(4, 3))        # 24 necklaces
print(count_orbits(4, 3, True))  # 21 bracelets
```

The function assumes there is at least one position and the number of colors is a positive integer. The constructed transformations form the entire rotation group or dihedral group on \(n\) positions. The final division is exact by Burnside's lemma.

## 18. Applications beyond necklaces and colorings

### Counting unlabeled graphs

Two graphs with the same structure but different vertex names are considered isomorphic. When counting unlabeled graphs, we need to merge graphs that differ only by a permutation of vertex names.

The vertex permutation group acts on the set of labeled graphs. An orbit corresponds to an isomorphism class of graphs. Burnside's lemma can be used to count these classes, although the number of permutations and counting fixed graphs can be complex.

### Schedules and assignments with equivalent roles

If certain days or slots in a schedule have completely identical roles, permuting those slots may not create a new schedule. Symmetry groups help describe precisely which swaps are allowed.

However, if the day of the week matters or two roles have different permissions, they must not be merged just because their notation looks similar.

### System states

In state models, many configurations can be equivalent after renaming identical components. Merging by orbits can reduce the number of states to explore in search, verification, or simulation.

State reduction is valid only if the symmetry preserves every constraint and behavior that the problem cares about.

## 19. Procedure for solving orbit counting problems

The following procedure can be applied:

1. **Identify labeled configurations:** describe the finite set \(X\) of all valid configurations before merging symmetries.
2. **Identify allowed symmetries:** decide whether rotations, reflections, label permutations, or other transformations are allowed.
3. **Form the group \(G\):** check identity, composition, inverses, and closure.
4. **Check the action:** each transformation must map a valid configuration to a valid configuration.
5. **Identify orbits:** two configurations belong to the same orbit when a transformation in \(G\) turns one into the other.
6. **Choose the counting tool:** use the orbit–stabilizer theorem when analyzing a single configuration; use Burnside's lemma when the total number of orbits is needed.
7. **Compute fixed points:** classify transformations by cycles or symmetry structure to count quickly.
8. **Take the average:** sum the fixed-point counts and divide by \(|G|\).
9. **Check small cases:** manually list orbits to confirm the formula and symmetry conventions.

## 20. Common mistakes

| Mistake | Correct understanding |
|---|---|
| Including flips even though the problem only allows rotations | Choose the symmetry group matching the object's definition. |
| Dividing total configurations by number of symmetries | Only valid when every orbit has size \(|G|\); in general use Burnside's lemma. |
| Assuming all orbits have the same size | Configurations with more self-symmetries have smaller orbits. |
| Confusing orbits with stabilizers | An orbit consists of reachable configurations; a stabilizer consists of transformations fixing the configuration. |
| Counting fixed points by considering only the identity configuration | Each transformation has its own fixed-point condition, which may involve multiple cycles. |
| Using a transformation that does not preserve the configuration set | The group must act validly on the exact set \(X\) being counted. |
| Forgetting the identity in Burnside's sum | The identity fixes all of \(X\), contributing \(|X|\). |
| Confusing necklaces with bracelets | Necklaces usually consider rotations; bracelets consider both rotations and reflections. |
| Using the cycle formula without determining the cycles of the position permutation | Decompose each symmetry into disjoint cycles first. |
| Concluding two configurations are different just because they are written differently | Check whether there is a symmetry in the group transforming one into the other. |

## 21. Self-check

**Question 1.** What is the orbit of a configuration \(x\) under a group \(G\)?

**Hint:** It is the set \(\{g\cdot x\mid g\in G\}\), consisting of all configurations reachable from \(x\) via transformations in the group.

**Question 2.** Which transformations belong to the stabilizer of \(x\)?

**Hint:** Those transformations \(g\in G\) satisfying \(g\cdot x=x\).

**Question 3.** If \(|G|=12\) and the stabilizer of \(x\) has 3 elements, what is the size of the orbit?

**Hint:** By the orbit–stabilizer theorem, the size is \(12/3=4\).

**Question 4.** State Burnside's lemma.

**Hint:** The number of orbits equals the average number of configurations left fixed by each transformation in the group.

**Question 5.** Why can't we always divide the total number of color strings by \(n\) to count \(n\)-bead necklaces?

**Hint:** Some strings have a small period and are thus fixed by a non-identity rotation; orbits have different sizes.

**Question 6.** With four positions and three colors, how many necklaces are there if only rotations are considered?

**Hint:** Burnside's lemma gives \((81+3+9+3)/4=24\).

**Question 7.** With the same four positions and three colors, how many bracelets are there if reflections are also considered?

**Hint:** There are four additional reflections with fixed-point counts 27, 9, 27, 9 respectively; the result is \(168/8=21\).

**Question 8.** If a symmetry does not map a valid configuration back to a valid configuration, can that transformation be included in the acting group?

**Hint:** No. The action must be defined on the same configuration set \(X\).

## 22. Connection to upcoming topics

Orbit counting replaces counting individual labeled configurations with counting equivalence classes under a symmetry group. The orbit–stabilizer theorem describes the orbit size of a configuration; Burnside's lemma computes the total number of orbits via fixed-point counts; cycle index polynomials and Pólya's theorem extend this technique to weighted coloring problems.

In computer science, symmetry thinking helps eliminate equivalent states in search, count unlabeled structures, and analyze configurations whose components can be swapped. Before applying a formula, accurately identify the set of configurations, the group of transformations, and the preservation conditions. When those three components are clear, orbit counting can be carried out with finite, verifiable calculations.
