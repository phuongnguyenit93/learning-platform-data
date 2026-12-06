# Homomorphisms, isomorphisms, and structure preservation

Two systems can use very different elements and representations yet still perform the same operation according to the same rules. For instance, positive real numbers with multiplication can be related to real numbers with addition via the logarithm function; integers can be mapped to residue classes modulo n by taking remainders. To precisely describe mappings that preserve algebraic rules, we use the concept of a **homomorphism**. If such a mapping also pairs each element of the first system with a unique element of the second system and covers the entire second system, we have an **isomorphism**.

In the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, algebraic structures help model operations and rules on sets; homomorphisms and isomorphisms tell us when a transformation preserves those rules. This lesson belongs to the **Algebraic Structures** chapter and focuses on the definition of a homomorphism, conditions for preserving operations and distinguished elements, isomorphisms and inverse mappings, along with applications when changing data representations or proving that two models share the same structure.

After this lesson, you can:

- Identify the set, operation, and algebraic structure under consideration.
- Check whether a function is a homomorphism by verifying the operation-preservation condition.
- Deduce properties concerning the identity element, inverses, powers, kernel, and image of a group homomorphism.
- Distinguish homomorphism, monomorphism, epimorphism, isomorphism, endomorphism, and automorphism.
- Prove that a bijective homomorphism has an inverse mapping that is also a homomorphism.
- Explain why structural properties are preserved under isomorphism.
- Apply these concepts to modular arithmetic, data representation, and modeling operations in computer science.

## 1. What does an algebraic structure consist of?

A basic algebraic structure consists of:

1. A set of elements.
2. One or more operations defined on that set.
3. Possibly distinguished elements such as an identity element or a zero element.
4. Axioms specifying which rules the operations must obey.

Examples:

| Structure | Underlying set | Typical operations and rules |
|---|---|---|
| Semigroup | Set S | Associative binary operation |
| Monoid | Set M | Associative operation with an identity element |
| Group | Set G | Monoid in which every element has an inverse |
| Abelian group | Set G | Group whose operation is commutative |
| Ring | Set R | Addition and multiplication, satisfying axioms and distributivity |

When comparing two structures, we must know which operations are regarded as components of the structure. A mapping can preserve addition without preserving multiplication; in that case it can be an additive group homomorphism yet not a ring homomorphism.

### Notation for two structures

Suppose the first structure has underlying set A and operation `⋆`; the second structure has underlying set B and operation `◇`. We write:

\[
(A,\star),\qquad(B,\diamond).
\]

If the two structures have multiple operations, we must explicitly state which corresponding operations must be preserved. For groups, we usually write:

\[
(G,\cdot,e_G),\qquad(H,\circ,e_H),
\]

where `e_G` and `e_H` are the identity elements of the two groups.

## 2. What is a homomorphism?

Given two structures with the same type of binary operation:

\[
(A,\star),\qquad(B,\diamond).
\]

A function `h:A→B` is a **homomorphism** if for all `x,y∈A`:

\[
\boxed{h(x\star y)=h(x)\diamond h(y).}
\]

This condition states that performing the operation first and then mapping yields the same result as mapping each input first and then performing the corresponding operation in the target structure.

We can visualize the commutative diagram:

```mermaid
flowchart TD
    A[x, y thuộc A] --> B[Thực hiện ⋆]
    A --> C[Ánh xạ h từng phần tử]
    B --> D[h(x ⋆ y)]
    C --> E[h(x), h(y) thuộc B]
    E --> F[Thực hiện ◇]
    F --> G[h(x) ◇ h(y)]
    D --> H[Hai kết quả bằng nhau]
    G --> H
```

If a structure has constant elements, a homomorphism must also preserve those constant elements according to the definition of the structure type under consideration. For example, for monoids, we require:

\[
h(e_A)=e_B.
\]

For rings with unity, this lesson uses the convention that a ring homomorphism must preserve both 0 and 1:

\[
h(0_A)=0_B,\qquad h(1_A)=1_B.
\]

Some texts use a different convention for ring homomorphisms that does not necessarily require preserving 1; when reading or formulating definitions, the convention must be stated explicitly.

### Example 1: doubling is an additive group homomorphism

Consider the function:

\[
h:(\mathbb Z,+)\to(2\mathbb Z,+),\qquad h(n)=2n.
\]

For all integers a,b:

\[
h(a+b)=2(a+b)=2a+2b=h(a)+h(b).
\]

Thus h preserves addition and is a group homomorphism. The target set `2ℤ` is the set of even integers.

### Example 2: taking the remainder is an additive homomorphism

For a positive integer n, consider:

\[
\pi:\mathbb Z\to\mathbb Z_n,\qquad \pi(a)=[a]_n,
\]

where `[a]ₙ` is the residue class of a modulo n. We have:

\[
\pi(a+b)=[a+b]_n=[a]_n+[b]_n.
\]

Hence taking the remainder preserves addition. This is a homomorphism from the additive group of integers to the additive group of residue classes modulo n.

## 3. What does a group homomorphism preserve?

For two groups `(G,·,e_G)` and `(H,∘,e_H)`, a function `h:G→H` is a group homomorphism if:

\[
\forall x,y\in G,\quad h(x\cdot y)=h(x)\circ h(y).
\]

From this condition, we can deduce that h preserves the identity element, inverses, and powers.

### Preserving the identity element

Because:

\[
h(e_G)=h(e_G\cdot e_G)=h(e_G)\circ h(e_G),
\]

multiplying both sides in the group H by the inverse of `h(e_G)` shows that:

\[
\boxed{h(e_G)=e_H.}
\]

### Preserving inverses

We have `x·x⁻¹=e_G`. Applying h:

\[
h(x)\circ h(x^{-1})=h(e_G)=e_H.
\]

Because inverses in a group are unique:

\[
\boxed{h(x^{-1})=h(x)^{-1}.}
\]

### Preserving powers

For an integer k:

\[
\boxed{h(x^k)=h(x)^k.}
\]

For `k≥0`, the result is proved by induction on k; for negative k, use the inverse-preservation property.

The results above are consequences of the definition of a group homomorphism. When checking a mapping, it suffices to prove the operation-preservation condition; there is no need to recheck each consequence once the group hypotheses have been confirmed.

## 4. Example of a homomorphism that is not an isomorphism

A homomorphism is not required to be injective or surjective. Consider taking the remainder:

\[
\pi:\mathbb Z\to\mathbb Z_n,\qquad \pi(a)=[a]_n,
\]

with `n≥2`.

- **Preserves addition:** `[a+b]ₙ=[a]ₙ+[b]ₙ`.
- **Surjective:** every residue class `[r]ₙ` is the image of the integer r.
- **Not injective:** `π(0)=[0]ₙ=π(n)` even though `0≠n`.

Therefore π is a surjective homomorphism that is not injective, so it is not an isomorphism.

This example shows that a homomorphism can collapse multiple elements of the initial structure into the same element of the target structure. Differences that are collapsed represent information that can no longer be distinguished after the mapping.

## 5. Kernel and image of a group homomorphism

For a group homomorphism `h:G→H`, the **kernel** and **image** are two important sets.

Kernel:

\[
\boxed{\ker h=\{g\in G\mid h(g)=e_H\}.}
\]

Image:

\[
\boxed{\operatorname{im}h=\{h(g)\mid g\in G\}\subseteq H.}
\]

The kernel consists of elements mapped to the identity of the target group. The image consists of all elements actually mapped to.

### Kernel and injectivity

A group homomorphism h is injective if and only if:

\[
\boxed{\ker h=\{e_G\}.}
\]

If h is injective and `h(g)=e_H=h(e_G)`, injectivity forces `g=e_G`. Conversely, if the kernel contains only the identity and `h(x)=h(y)`, we have:

\[
h(x\cdot y^{-1})=h(x)\circ h(y)^{-1}=e_H.
\]

Thus `x·y⁻¹∈ker h`, which implies `x·y⁻¹=e_G`, so `x=y`. Hence h is injective.

### Kernel and image in taking the remainder

For `π:ℤ→ℤₙ`:

\[
\ker\pi=\{k\in\mathbb Z\mid[k]_n=[0]_n\}=n\mathbb Z.
\]

The image of π is all of `ℤₙ`, because every residue class has an integer representative. The kernel `nℤ` contains multiple elements when `n≥2`, so π is not injective.

### First isomorphism theorem for groups

An important result connecting kernel, image, and quotient set is:

\[
\boxed{G/\ker h\cong\operatorname{im}h.}
\]

This means that when we group elements of G having the same image under h into classes, the resulting quotient group is isomorphic to the image of h. For taking the remainder:

\[
\mathbb Z/n\mathbb Z\cong\mathbb Z_n.
\]

This result explains precisely why integer classes modulo n can be viewed as an additive group of n elements.

## 6. What is an isomorphism?

A homomorphism `h:A→B` is an **isomorphism** if h is bijective, i.e., both injective and surjective.

\[
\boxed{h\text{ is an isomorphism}\iff h\text{ is a homomorphism and bijective}.}
\]

When an isomorphism exists between two structures, we say the two structures are **isomorphic** and write:

\[
A\cong B.
\]

Isomorphism means the two structures have the same algebraic form: each element in one structure corresponds to a unique element in the other structure and the operation is preserved. The two underlying sets need not have the same representation or the same element names.

### Example: integers and even integers are isomorphic as additive groups

Consider:

\[
h:(\mathbb Z,+)\to(2\mathbb Z,+),\qquad h(n)=2n.
\]

We already proved that h preserves addition.

- **Injective:** if `h(a)=h(b)`, then `2a=2b`, implying `a=b`.
- **Surjective onto 2ℤ:** take an arbitrary even number `m∈2ℤ`. There exists an integer k such that `m=2k`; then `h(k)=m`.

Thus h is a bijective homomorphism, so:

\[
(\mathbb Z,+)\cong(2\mathbb Z,+).
\]

The inverse mapping is `h⁻¹(m)=m/2` for `m∈2ℤ`. It also preserves addition.

### Example: real numbers with addition and positive real numbers with multiplication

Consider the exponential function:

\[
\exp:(\mathbb R,+)\to(\mathbb R_{>0},\times),\qquad
\exp(x)=e^x.
\]

We have:

\[
\exp(x+y)=e^{x+y}=e^xe^y=\exp(x)\times\exp(y).
\]

The exponential function is a bijection from ℝ onto the set of positive real numbers; its inverse function is the natural logarithm `ln`. Hence:

\[
(\mathbb R,+)\cong(\mathbb R_{>0},\times).
\]

Addition on real numbers and multiplication on positive real numbers are two different operations, yet they share the same group structure via the exponential mapping.

## 7. Why does the inverse mapping of an isomorphism also preserve structure?

Suppose h is a bijective homomorphism from `(A,⋆)` to `(B,◇)`. We want to prove that `h⁻¹` is also a homomorphism.

Take two arbitrary elements `u,v∈B`. Because h is surjective, there exist `x,y∈A` such that:

\[
u=h(x),\qquad v=h(y).
\]

Because h preserves the operation:

\[
u\diamond v=h(x)\diamond h(y)=h(x\star y).
\]

Applying `h⁻¹` to both sides:

\[
h^{-1}(u\diamond v)=x\star y
=h^{-1}(u)\star h^{-1}(v).
\]

Thus:

\[
\boxed{h^{-1}(u\diamond v)=h^{-1}(u)\star h^{-1}(v).}
\]

Therefore the inverse mapping also preserves the operation. This is why the isomorphism relation is symmetric: if `A≅B` then `B≅A`.

## 8. Monomorphism, epimorphism, isomorphism, and automorphism

The following terms describe different properties of a homomorphism:

| Term | Meaning |
|---|---|
| Homomorphism | Preserves operations and constants according to the structure |
| Monomorphism | Within familiar groups and algebraic structures, usually refers to an injective homomorphism |
| Epimorphism | Commonly used for a surjective homomorphism in basic algebra problems; in category theory, this concept is broader |
| Isomorphism | Bijective homomorphism |
| Endomorphism | Homomorphism from a structure into itself |
| Automorphism | Isomorphism from a structure onto itself |

In this introductory lesson, when referring to a monomorphism or epimorphism, we use the meanings injective or surjective, respectively. Note that the categorical terms monomorphism/epimorphism have more abstract definitions and do not always coincide with injective/surjective in every category.

### An injective homomorphism is not necessarily an isomorphism

Consider:

\[
f:(\mathbb Z,+)\to(\mathbb Z,+),\qquad f(n)=2n.
\]

This function preserves addition and is injective. However, it is not surjective onto ℤ because no integer n satisfies `2n=1`. Therefore f is not an isomorphism from ℤ onto ℤ.

If the target set is changed to `2ℤ`, the exact same rule `f(n)=2n` becomes an isomorphism. The conclusion depends on both the function and the declared codomain.

### Automorphism

An automorphism is a renaming or permutation of elements that preserves the entire structure. For example, on the additive group of integers, the function:

\[
\alpha:\mathbb Z\to\mathbb Z,\qquad \alpha(n)=-n
\]

is an automorphism because:

\[
\alpha(a+b)=-(a+b)=(-a)+(-b)=\alpha(a)+\alpha(b),
\]

and α is bijective. The identity mapping is also always an automorphism.

## 9. Properties preserved under isomorphism

If two groups G and H are isomorphic, properties expressed solely in terms of the group operation and the relevant elements are preserved across the isomorphism mapping.

Examples:

- The identity element is mapped to the identity element.
- The inverse of an element is mapped to the corresponding inverse.
- Commutativity of the operation is preserved: if G is Abelian then H is also Abelian.
- An element of finite order k is mapped to an element of the same order k.
- Cyclicity is preserved: the image of a cyclic group under an isomorphism is a cyclic group.
- Cardinality is preserved: if a finite group has n elements then a group isomorphic to it also has n elements.
- Algebraic equations of the same form correspond to each other under the isomorphism mapping.

### Example regarding element order

Suppose h is a group isomorphism and x has order k, meaning k is the smallest positive integer such that `x^k=e_G`. Because h preserves powers and identity:

\[
h(x)^k=h(x^k)=h(e_G)=e_H.
\]

If `h(x)^j=e_H` for some positive j smaller than k, then:

\[
h(x^j)=e_H=h(e_G).
\]

Because h is injective, `x^j=e_G`, contradicting the minimality of k. Thus h(x) has order exactly k.

### Homomorphisms do not preserve all properties in a bijective manner

With a non-injective homomorphism, distinct elements can be collapsed together. Therefore the order of an element can decrease when mapped to the image. For instance, taking the remainder modulo n maps the integer n to the identity class `[0]ₙ`; the element n is nonzero in the additive group ℤ, yet its image is the identity element in `ℤₙ`.

Hence, when we want to conclude that a property is preserved bidirectionally, an isomorphism is usually needed. A homomorphism only guarantees relationships that follow directly from operation preservation, and does not automatically retain all information of the original structure.

## 10. Composition of homomorphisms

Suppose:

\[
h:A\to B,\qquad g:B\to C
\]

are two homomorphisms between structures of the same type with compatible domains/codomains. Then the composition `g∘h` is also a homomorphism:

\[
\begin{aligned}
(g\circ h)(x\star y)
&=g(h(x\star y))\\
&=g(h(x)\diamond h(y))\\
&=g(h(x))\circ g(h(y))\\
&=(g\circ h)(x)\circ(g\circ h)(y).
\end{aligned}
\]

If both h and g are isomorphisms, their composition is also an isomorphism. The identity mapping is the neutral element of composition; the inverse mapping of an isomorphism is the inverse with respect to composition.

These properties allow chaining multiple transformation steps while still preserving algebraic structure. They also explain why the isomorphism relation is reflexive, symmetric, and transitive.

## 11. Distinguishing algebraic homomorphisms from other mappings

Not every function between two sets is a homomorphism. A function becomes a homomorphism only when it faithfully preserves the specified operations and constants.

### Adding one is not an additive group homomorphism

Consider `f:ℤ→ℤ`, `f(n)=n+1`. We have:

\[
f(a+b)=a+b+1,
\]

yet:

\[
f(a)+f(b)=(a+1)+(b+1)=a+b+2.
\]

The two sides are not equal, so f does not preserve addition. One can also see immediately that `f(0)=1` differs from the identity element 0 of the additive group.

### The squaring function is not an additive homomorphism

Consider `q:ℤ→ℤ`, `q(n)=n²`. We have:

\[
q(a+b)=(a+b)^2=a^2+2ab+b^2,
\]

whereas:

\[
q(a)+q(b)=a^2+b^2.
\]

The two expressions are not equal for all a,b; for example, a=b=1 gives 4 and 2. Therefore q is not a homomorphism of the additive group.

### Preserving an operation is not synonymous with preserving order

A group homomorphism is only required to preserve the group operation. If one wishes to additionally preserve an order relation, the corresponding condition must be stated explicitly. For example, for two ordered sets, a monotone map satisfying `x≤y ⇒ h(x)≤h(y)` is an order-preserving map; to be an order isomorphism, it generally needs to be bijective and preserve/reflect the order relation. Monotonicity must not be inferred automatically from the definition of a group homomorphism.

## 12. Applications in computer science

### Changing representation while preserving operations

A system can store the same structure in multiple ways. For example, even integers can be represented by integers k via the function `k↦2k`. This mapping is an isomorphism between `(ℤ,+)` and `(2ℤ,+)`. We can compute on the index k and then convert the result back to an even integer by multiplying by 2 without changing the addition rule.

What matters is that the transformation must preserve the operations the application cares about. If the system also needs multiplication, preservation of multiplication must be checked separately; an additive group isomorphism is not necessarily a ring isomorphism.

### Modular arithmetic and state representation

Taking the remainder:

\[
\pi:\mathbb Z\to\mathbb Z_n
\]

preserves both addition and multiplication:

\[
\pi(a+b)=\pi(a)+\pi(b),
\]

\[
\pi(ab)=\pi(a)\pi(b).
\]

Therefore, this is a ring homomorphism under the unity-preserving convention. It allows replacing an integer with its residue class when the computations under consideration depend only on the value modulo n. However, this mapping is not injective: numbers with the same remainder are collapsed into one class.

### Correctness of data transformations

Suppose a program converts objects from representation A to representation B via a function h. If an operation `⋆` on A corresponds to an operation `◇` on B, the condition:

\[
h(x\star y)=h(x)\diamond h(y)
\]

tells us that conversion can be performed before or after the operation while still yielding corresponding results. This is a way of formalizing consistency between two representations.

For example, if data is encoded as even integers via `h(n)=2n`, addition can be performed on the encoded data:

\[
h(a+b)=h(a)+h(b).
\]

If the conversion does not preserve the operation, changing representations can alter the computation result.

### Model equivalence and testing

If two algebraic models are isomorphic, we can translate inputs, operations, and results between the two models through the structure-preserving bijection. This is useful when:

- Testing an implementation against an easier-to-understand reference model.
- Choosing a more suitable data representation for computation.
- Proving that two representations of the same object exhibit the same algebraic behavior.
- Reducing a problem to a known structure without losing the properties being studied.

An isomorphism only guarantees properties described by the declared structure. If a program also depends on memory layout, runtime, peripheral state, or a relation not included in the structure, algebraic isomorphism does not automatically guarantee equivalence of those factors.

## 13. Procedure for checking homomorphisms and isomorphisms

When given two structures and a mapping h, proceed as follows:

1. **Identify the structures:** record the underlying sets, operations, identity elements, and constants to preserve.
2. **Check domain and codomain:** ensure h accepts every element of the source structure and returns a valid element in the target structure.
3. **Check the operation:** take arbitrary elements x,y and prove `h(x⋆y)=h(x)◇h(y)`.
4. **Check constants:** if the structures have identities or constant elements, check that h maps them properly as defined.
5. **Check injectivity:** assume `h(x)=h(y)` and deduce `x=y`, or use the kernel if it is a group homomorphism.
6. **Check surjectivity:** take an arbitrary element in the target set and find a preimage.
7. **Conclude:** homomorphism if structure-preserving; isomorphism if additionally bijective.
8. **Check the inverse mapping:** if h is an isomorphism, determine `h⁻¹` and optionally confirm that it also preserves the operation.

| Question | Meaning |
|---|---|
| Does it preserve the operation? | Determines a homomorphism |
| Does it preserve constants/identity? | Checks the right structure type |
| Is it injective? | Does not merge two distinct source elements |
| Is it surjective? | Does not miss any target element |
| Both homomorphism and bijective? | Isomorphism |

## 14. Self-check exercises

**Exercise 1 – Checking a homomorphism.** Given `h:ℤ→ℤ`, `h(n)=3n`. Prove h is an additive group homomorphism. Is the function injective and surjective if the codomain remains ℤ?

**Exercise 2 – Taking the remainder.** Given `π:ℤ→ℤ₅`, `π(n)=[n]₅`. Prove π preserves addition, determine its kernel and image, and conclude whether π is an isomorphism.

**Exercise 3 – Kernel.** Given a group homomorphism `h:G→H`. Prove h is injective if and only if `ker h={e_G}`.

**Exercise 4 – Isomorphism.** Prove that the function `h:ℤ→2ℤ`, `h(n)=2n` is an additive group isomorphism by checking preservation of addition, injectivity, and surjectivity.

**Exercise 5 – Exponential function.** Prove that `exp:(ℝ,+)→(ℝ_{>0},×)` is an isomorphism. Write its inverse mapping and confirm that the inverse mapping preserves the operation.

**Exercise 6 – Counterexample.** Given `f:ℤ→ℤ`, `f(n)=n+1`. Find a pair of inputs showing that f does not preserve addition. Can the identity element be used to refute it faster?

**Exercise 7 – Element order.** Prove that a group isomorphism preserves the order of every element of finite order.

**Exercise 8 – Homomorphism and order.** Given a group homomorphism between two groups that also carry an order relation. Explain why one cannot conclude from the definition of a group homomorphism alone that the mapping preserves order.

**Comprehensive exercise:** A system represents each integer n by the even number `2n`. The system wants to replace integer addition with direct addition on the encoded representation. Identify the two structures, define the encoding mapping, prove the homomorphism condition, check bijectivity onto the set of even integers, and write the decoding function. Then explain what changes if the codomain is all integers instead of only even integers.

A homomorphism expresses a mapping that preserves specified operations and constants; an isomorphism is a bijective homomorphism, so two structures can be converted back and forth without losing algebraic information. When checking a mapping, clearly identify the structure type first, prove operation preservation, and then check injectivity and surjectivity separately to conclude whether it is an isomorphism.
