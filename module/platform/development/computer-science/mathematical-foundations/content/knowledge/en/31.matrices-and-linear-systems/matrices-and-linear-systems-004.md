# Composition of linear maps and matrix multiplication

In the **Computer Science Mathematical Foundations** module, matrices represent linear transformations on vectors, while map composition describes performing multiple transformations in order. Matrix multiplication is constructed to represent that exact composition operation. Once this connection is grasped, we can turn a sequence of geometric manipulations, data transformations, or computational steps into a single matrix multiplication, while checking the exact order, dimensions, and properties of the transformation.

## 1. Maps and map composition

A map (function) `f: A → B` assigns to each element `a∈A` exactly one element `f(a)∈B`. The set `A` is the domain, and `B` is the codomain. The image of `f` is the set of values actually mapped to in `B`.

Given two maps:

```text
f: A → B
g: B → C
```

We can perform `f` first to bring an element from `A` to `B`, and then perform `g` to bring the result from `B` to `C`. The combined map is called the **composition**:

```text
g ∘ f: A → C
(g ∘ f)(a) = g(f(a))
```

The notation `g∘f` is read as “g composed with f”. The left-to-right writing order can be confusing: when evaluating, we apply the map on the right first, i.e., `f` first and then `g`.

### 1.1. Example with functions

Given:

```text
f(x) = 2x + 1
g(y) = y²
```

Then:

```text
(g ∘ f)(x) = g(2x+1) = (2x+1)²
```

Conversely:

```text
(f ∘ g)(x) = f(x²) = 2x²+1
```

The two results are different. Therefore map composition is in general **not commutative**:

```text
g ∘ f ≠ f ∘ g
```

The condition for composition to be meaningful is that the codomain of the map applied first must be compatible with the domain of the next map. The order cannot be arbitrarily reversed if the input and output types do not match.

## 2. Composition is associative

Given three maps with compatible domains and codomains:

```text
f: A → B
g: B → C
h: C → D
```

For all `a∈A`:

```text
((h ∘ g) ∘ f)(a)
= (h ∘ g)(f(a))
= h(g(f(a)))
```

and:

```text
(h ∘ (g ∘ f))(a)
= h((g ∘ f)(a))
= h(g(f(a)))
```

Because both expressions yield the same result for all `a`, we have:

```text
(h ∘ g) ∘ f = h ∘ (g ∘ f)
```

Map composition has the **associative** property. We can omit parentheses when composing a chain of maps, but must still preserve the exact order of the maps.

## 3. Identity map

For a set `A`, the identity map `id_A: A→A` is defined as:

```text
id_A(a) = a
```

The identity map leaves every element unchanged. For `f:A→B`, we have:

```text
f ∘ id_A = f
id_B ∘ f = f
```

The identity acts as the identity element of composition. It corresponds to the identity matrix when representing linear transformations by matrices.

## 4. Linear maps

Matrix multiplication represents composition directly when the maps are **linear**.

Given two vector spaces `V,W` over the same scalar field `F`. A map `T:V→W` is linear if for all `u,v∈V` and `a,b∈F`:

```text
T(au+bv) = aT(u)+bT(v)
```

This is equivalent to two conditions:

```text
T(u+v) = T(u)+T(v)
T(av) = aT(v)
```

A linear map preserves vector addition and scalar multiplication. In particular, it always sends the zero vector to the zero vector:

```text
T(0_V) = 0_W
```

For example, in `ℝ²`, the transformation:

```text
T(x,y) = (2x+y, 3y)
```

is linear because each output coordinate is a linear combination of the input coordinates.

Conversely, `F(x,y)=(x+1,y)` is not linear because `F(0,0)=(1,0)≠(0,0)`.

## 5. Representing linear maps with matrices

In the space `ℝⁿ`, a vector is written in column form. Every linear map `T:ℝⁿ→ℝᵐ` can be represented by a matrix `A∈ℝ^{m×n}` such that:

```text
T(x) = Ax
```

If:

```text
A = [a₁₁ ... a₁ₙ]
    [...      ...]
    [aₘ₁ ... aₘₙ]
```

and `x=(x₁,...,xₙ)ᵀ`, then the `i`-th coordinate of `T(x)` is:

```text
(Ax)ᵢ = Σⱼ₌₁ⁿ aᵢⱼ xⱼ
```

Each column of `A` is the image of a standard basis vector. If `eⱼ` is the vector with coordinate `1` at position `j` and `0` elsewhere, then:

```text
A = [T(e₁) T(e₂) ... T(eₙ)]
```

Since a linear map is completely determined by the images of the basis vectors, the columns of the matrix contain enough information to compute the image of every vector.

### 5.1. Example

Given:

```text
T(x,y) = (2x+y, x-3y)
```

We have:

```text
T(1,0) = (2,1)
T(0,1) = (1,-3)
```

Therefore the matrix representing `T` in the standard basis is:

```text
A = [ 2   1 ]
    [ 1  -3 ]
```

With `x=(4,2)ᵀ`:

```text
Ax = [ 2   1 ] [4] = [10]
     [ 1  -3 ] [2]   [-2]
```

and this matches the direct formula:

```text
T(4,2) = (2·4+2, 4-3·2) = (10,-2)
```

## 6. Matrix multiplication

Given an `m×n` matrix `A` and an `n×p` matrix `B`. The product `AB` is defined and has dimensions `m×p`.

The inner dimensions must match:

```text
(m×n)(n×p) = (m×p)
```

The element in row `i`, column `j` of the product `C=AB` is computed by the dot product between row `i` of `A` and column `j` of `B`:

```text
cᵢⱼ = Σₖ₌₁ⁿ aᵢₖ bₖⱼ
```

We multiply each pair of elements at matching positions in the row and column, then sum the products.

### 6.1. Example of matrix multiplication

Given:

```text
A = [1  2]
    [3  4]

B = [2  0]
    [1  5]
```

Then:

```text
AB = [1·2+2·1   1·0+2·5]
     [3·2+4·1   3·0+4·5]

   = [4  10]
     [10 20]
```

For example, the element in row `2`, column `1` is `3·2+4·1=10`.

### 6.2. Multiplying rectangular matrices

Given `A` of dimensions `2×3` and `B` of dimensions `3×2`:

```text
A = [1  0  2]
    [−1 3  1]

B = [3  1]
    [2  1]
    [1  0]
```

We have:

```text
AB = [1·3+0·2+2·1   1·1+0·1+2·0]
     [−1·3+3·2+1·1  −1·1+3·1+1·0]

   = [5  1]
     [4  2]
```

The result has dimensions `2×2`. The matrix `BA` is also defined and has dimensions `3×3`; in general `AB` and `BA` do not even have the same dimensions.

## 7. Why does matrix multiplication represent composition?

This is the most important connection of the lesson.

Suppose there are three finite-dimensional vector spaces:

```text
U = ℝⁿ
V = ℝᵐ
W = ℝᵖ
```

Given two linear maps:

```text
T: U → V
S: V → W
```

Choose the column-vector convention and fixed bases. Let:

- `A∈ℝ^{m×n}` be the matrix representing `T`.
- `B∈ℝ^{p×m}` be the matrix representing `S`.

When applying `T` first, we have:

```text
[T(x)] = Ax
```

Then applying `S`:

```text
[S(T(x))] = B(Ax)
               = (BA)x
```

Therefore the matrix representing the composite map `S∘T` is:

```text
[S ∘ T] = BA
```

**Order to remember:** `T` is executed first, `S` is executed second, so the matrix of `S` lies to the left of the matrix of `T`.

### 7.1. Order diagram

```text
x ∈ U  --T / A-->  T(x) ∈ V  --S / B-->  S(T(x)) ∈ W

Toàn bộ phép biến đổi: x ↦ BAx
```

The matrix on the right acts on the vector first. This is why the order of the matrix product appears reversed relative to the reading order of the map names in `S∘T`.

## 8. Example of composing two transformations in ℝ²

Consider the first transformation:

```text
T(x,y) = (x+2y, y)
A = [1  2]
    [0  1]
```

Followed by swapping the two coordinates:

```text
S(u,v) = (v,u)
B = [0  1]
    [1  0]
```

We apply `T` first and then `S`. The composite matrix is:

```text
BA = [0  1] [1  2] = [0  1]
     [1  0] [0  1]   [1  2]
```

Therefore:

```text
(S ∘ T)(x,y) = (y, x+2y)
```

Check with `(x,y)=(1,3)`:

```text
T(1,3) = (7,3)
S(7,3) = (3,7)
BA [1,3]ᵀ = [3,7]ᵀ
```

The result matches between sequential computation and using the matrix product.

## 9. Multiplication order changes the result

For two square matrices of the same dimensions, both `AB` and `BA` may be defined, yet usually are not equal.

In the example above:

```text
BA = [0  1]
     [1  2]

AB = [2  1]
     [1  0]
```

Because `AB≠BA`, the two transformation orders are different. Swapping coordinates before shearing is not equivalent to shearing first and then swapping.

Matrix multiplication is **not commutative** in general:

```text
AB ≠ BA
```

One of the two products may even be undefined if the dimensions are incompatible.

## 10. Identity matrix and identity map

The identity matrix `Iₙ` of dimensions `n×n` has `1` on the main diagonal and `0` in other positions:

```text
Iₙ = [1 0 ... 0]
     [0 1 ... 0]
     [...     ...]
     [0 0 ... 1]
```

For any matrix `A` with compatible dimensions:

```text
Iₘ A = A
A Iₙ = A
```

The identity matrix represents the identity map on coordinate space. Therefore it is the identity element of multiplying square matrices of the same dimensions.

## 11. Associativity of matrix multiplication

For compatible dimensions:

```text
(AB)C = A(BC)
```

This corresponds to the associativity of map composition. If `A`, `B`, `C` represent linear maps in order of application, both parenthesizations describe the same chain of transformations.

We can see this via the element-wise formula. If `A` has dimensions `m×n`, `B` has dimensions `n×p`, and `C` has dimensions `p×q`, then the `(i,j)` element of `(AB)C` is:

```text
Σₖ₌₁ᵖ (Σₗ₌₁ⁿ aᵢₗ bₗₖ)cₖⱼ
= Σₗ₌₁ⁿ Σₖ₌₁ᵖ aᵢₗ bₗₖ cₖⱼ
```

Reordering the finite sum groupings yields the `(i,j)` element of `A(BC)`. Hence the two products are equal.

Associativity allows computing a chain of transformations in convenient groupings, but does not allow changing the order of the matrices.

## 12. Other algebraic properties

For matrices with compatible dimensions:

**Distributivity:**

```text
A(B+C) = AB + AC
(A+B)C = AC + BC
```

**Compatibility with scalar multiplication:**

```text
c(AB) = (cA)B = A(cB)
```

**Associativity with vectors:**

```text
A(Bx) = (AB)x
```

The last identity shows that we can apply two matrices sequentially to a vector or multiply the two matrices first and then apply the product to the vector; the result is the same.

Matrix multiplication does not satisfy cancellation in all cases: from `AB=AC`, one cannot always deduce `B=C`, because `A` may not be invertible or may not have full rank.

## 13. Composition preserves linearity

If `T:U→V` and `S:V→W` are both linear, then `S∘T:U→W` is also linear.

For `u,v∈U` and `a,b∈F`:

```text
(S∘T)(au+bv)
= S(T(au+bv))
= S(aT(u)+bT(v))
= aS(T(u))+bS(T(v))
= a(S∘T)(u)+b(S∘T)(v)
```

Therefore the composition of linear maps can still be represented by a single matrix. This is the basis for stacking multiple linear transformation layers in graphics, signal processing, and machine learning models.

## 14. Bases and representation matrices

The matrix of a linear map depends on the bases chosen in the domain and codomain. If the bases are changed, the coordinate matrix may change even though the geometric map remains the same map.

Given `T:U→V`, basis `𝓑=(u₁,...,uₙ)` of `U`, and basis `𝓒=(v₁,...,vₘ)` of `V`. The representation matrix `[T]_{𝓒←𝓑}` has as its `j`-th column the coordinates of `T(uⱼ)` in basis `𝓒`.

```text
[T(x)]_𝓒 = [T]_{𝓒←𝓑} [x]_𝓑
```

For `T:U→V` and `S:V→W`, if the same basis `𝓒` is used in the intermediate space `V`, we have:

```text
[S∘T]_{𝓓←𝓑}
= [S]_{𝓓←𝓒} [T]_{𝓒←𝓑}
```

The intermediate basis must be compatible: the matrix of `T` produces coordinates in `𝓒`, matching the input basis that the matrix of `S` uses.

## 15. Inverse matrices and inverse maps

A map `T:V→V` has an inverse map `T⁻¹` if `T` is bijective. Then:

```text
T⁻¹ ∘ T = id_V
T ∘ T⁻¹ = id_V
```

For a square matrix `A`, if there exists `A⁻¹` such that:

```text
A⁻¹A = AA⁻¹ = I
```

then `A` is invertible and represents an invertible linear map in the basis under consideration.

If `A` and `B` are invertible, the product `AB` is also invertible and:

```text
(AB)⁻¹ = B⁻¹A⁻¹
```

The order of inversion is reversed. This matches the fact that to undo a sequence of transformations, each step must be inverted in reverse order.

Not every square matrix is invertible. If the columns are linearly dependent, the matrix cannot have a two-sided inverse.

## 16. Chain of multiple transformations

Suppose a vector passes through three linear transformations:

```text
T₁: U₀ → U₁, ma trận A₁
T₂: U₁ → U₂, ma trận A₂
T₃: U₂ → U₃, ma trận A₃
```

When applying `T₁` first, then `T₂`, then `T₃`, the result is:

```text
x₁ = A₁x
x₂ = A₂x₁ = A₂A₁x
x₃ = A₃x₂ = A₃A₂A₁x
```

The matrix of the entire chain is:

```text
A₃A₂A₁
```

The rightmost matrix always acts first. If the order of steps is changed, the matrix product and the result generally change.

### 16.1. Representing affine maps using homogeneous coordinates

Consider an affine map `F:ℝⁿ→ℝⁿ` of the form `F(x)=Ax+b`, where `A∈ℝ^{n×n}` and `b∈ℝⁿ`. This is not a linear map if `b≠0`. An affine map can be represented using homogeneous coordinates by augmenting the vector:

```text
x̃ = [x]
     [1]
```

and the block matrix:

```text
M = [A  b]
    [0  1]
```

Then:

```text
M x̃ = [Ax+b]
       [  1  ]
```

In homogeneous coordinates, affine maps can be handled by matrix multiplication in a space with one extra coordinate. This is a technique commonly used in computer graphics.

## 17. Applications in computer science

**Computer graphics:** a point can be sequentially rotated, scaled, reflected, and coordinate-transformed. A matrix product consolidates the sequence of transformations into a single matrix; the multiplication order reflects the order of operations.

**Neural networks:** a linear layer transforms an input vector into `Wx+b`. Multiple consecutive linear layers can be composed into a single linear transformation if there is no nonlinear activation function in between. Activation functions keep the overall model from being a simple linear transformation.

**Image and signal processing:** linear filters, basis transforms, and projections can be represented by matrices. Composing multiple steps helps analyze the entire pipeline.

**Graphs and state-transition systems:** a matrix can represent a linear state update; multiplying the matrix repeatedly describes multiple consecutive update steps.

**Solving linear systems:** matrices represent the transformations of the system. Composition and inversion help understand how to change coordinates and solve structured systems.

**Automation and robotics:** coordinate transformations between reference frames of sensors, robot joints, and the environment are composed to compute the final position.

## 18. Procedure for converting composition into matrix multiplication

1. Write down each map and its domain/codomain clearly.
2. Determine the order of execution; the map on the right in composition notation is applied first.
3. Check whether the maps are linear. If not, a standard linear matrix cannot be used by default.
4. Choose a basis for each space and state the bases in the domain and codomain.
5. Construct the matrix representing each map with respect to the corresponding bases.
6. Verify that intermediate matrix dimensions match the dimensions of the intermediate space.
7. Multiply the matrices in the reverse order of application: the last step goes on the left.
8. Verify the result by applying the steps sequentially to a test vector.
9. If there are affine maps, consider homogeneous coordinates or separating the translation part.
10. If the chain needs to be inverted, check invertibility and reverse the order of the inverse matrices.

## 19. Common mistakes

1. **Reversing composition order:** `(g∘f)(x)=g(f(x))`, so `f` is executed first.
2. **Multiplying matrices in the wrong order:** with coordinate columns, if `T` has matrix `A` and then `S` has matrix `B`, the composite product is `BA`.
3. **Ignoring dimensions:** `A(m×n)B(n×p)` is what is defined and gives an `m×p` result.
4. **Treating matrix multiplication as commutative:** in general `AB≠BA`.
5. **Confusing associativity with commutativity:** `(AB)C=A(BC)` does not mean the positions of the matrices may be swapped.
6. **Using a linear matrix for translation:** the map `x↦Ax+b` with `b≠0` is not linear in ordinary coordinates.
7. **Forgetting bases:** the representation matrix depends on the domain and codomain bases.
8. **Combining two matrices without the same intermediate basis:** the output coordinates of the right matrix must match the input coordinates used by the left matrix.
9. **Thinking every map has a linear matrix:** standard matrices represent linear maps; nonlinear functions require other models or extended representations.
10. **Assuming every square matrix has an inverse:** invertibility is required, which is equivalent to full rank in the square case.
11. **Reversing the order incorrectly when finding the inverse of a product:** `(AB)⁻¹=B⁻¹A⁻¹`.
12. **Not checking with a test vector:** a simple sequential computation can detect ordering or multiplication errors.

## 20. Self-check

1. In what order is the composition `g∘f` evaluated? Answer: apply `f` first and then apply `g`.
2. What is the basic condition for `g∘f` to be defined? The codomain of `f` must be compatible with the domain of `g`.
3. Is map composition associative? Yes.
4. Is map composition commutative? Not in general.
5. What does the identity map `id_A` do? Leaves every element of `A` unchanged.
6. A linear map `T:ℝⁿ→ℝᵐ` is represented by a matrix of what dimensions? `m×n`.
7. If `A` has dimensions `m×n` and `B` has dimensions `n×p`, what are the dimensions of `AB`? `m×p`.
8. How is the `(i,j)` element of `AB` computed? `Σₖ aᵢₖbₖⱼ`.
9. If `T` has matrix `A` and `S` has matrix `B`, what is the matrix of `S∘T`? `BA`.
10. Why does the matrix on the right act first? Because with column vectors, `BAx=B(Ax)`.
11. Which map does the identity matrix represent? The identity map.
12. Is matrix multiplication associative? Yes, `(AB)C=A(BC)` when dimensions are compatible.
13. Is matrix multiplication commutative? Not in general.
14. Is the composition of two linear maps linear? Yes.
15. What is the inverse of the product `AB` when both are invertible? `B⁻¹A⁻¹`.
16. Is the translation `x↦x+b` linear if `b≠0`? No; it can be represented affinely using homogeneous coordinates.

Map composition describes connecting the output of one step into the input of the next step. With column vectors and matrices representing linear maps with respect to compatible bases, the composition `S∘T` is represented by the product `BA`: the matrix on the right acts first. Check domains/codomains, dimensions, and bases before multiplying, preserve the order of transformations, and cross-check by applying sequentially to a vector to confirm the result.
