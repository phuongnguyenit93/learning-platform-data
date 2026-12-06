# Rings, integral domains, and fields

In the **Computer Science Mathematical Foundations** module, algebraic structures describe the operations that can be performed on data and the rules that are always preserved. After examining binary operations, closure, associativity, and identity elements, we can build richer structures: **rings**, **integral domains**, and **fields**. They form the foundation for modular arithmetic, polynomials, linear algebra, error-correcting codes, and many cryptographic algorithms.

## 1. What is a ring?

A **ring** is a set `R` equipped with two operations, usually denoted addition `+` and multiplication `·`, satisfying the following axioms:

1. `(R, +)` is an Abelian group: addition is closed, associative, has a zero element `0`, every element has an additive inverse, and addition is commutative.
2. Multiplication is closed and associative: for all `a,b,c ∈ R`, `(ab)c = a(bc)`.
3. Multiplication distributes over addition on both sides:

```text
a(b + c) = ab + ac
(a + b)c = ac + bc
```

In this lesson, when referring to a ring with unity (identity), we explicitly specify the element `1` satisfying `1a = a1 = a` for all `a ∈ R`. Some texts include having a multiplicative identity directly in the definition of a ring; others allow rings without unity. We will distinguish the two cases to avoid confusion.

A ring is called **commutative** if multiplication is also commutative:

```text
ab = ba, với mọi a, b ∈ R
```

Not every ring has commutative multiplication. For example, a ring of square matrices has associative multiplication, yet in general `AB ≠ BA`.

## 2. Derived properties in a ring

From the ring axioms, we deduce several familiar rules:

- The zero element is unique.
- The additive inverse of each element is unique.
- `0a = a0 = 0` for all `a ∈ R`.
- `a(-b) = (-a)b = -(ab)`.
- `(-a)(-b) = ab`.

Example proof of `0a = 0`: since `0 + 0 = 0`, distributivity gives:

```text
0a = (0 + 0)a = 0a + 0a
```

Adding the additive inverse of `0a` to both sides gives `0 = 0a`.

If the ring has unity `1`, then `(-1)a = -a`. However, one must not deduce that every nonzero element has a multiplicative inverse; that only holds in the case of a field.

## 3. Examples of rings

| Set and operations | Type of structure | Explanation |
|---|---|---|
| `(ℤ, +, ×)` | Commutative ring with unity | Integers are closed under addition, subtraction, multiplication; multiplicative identity is `1` |
| `(ℚ, +, ×)` | Commutative ring with unity | Rational numbers are closed under both operations and have unity `1` |
| `(ℤₙ, +, ×)` with `n ≥ 2` | Commutative ring with unity | Residue classes modulo `n` form a ring under the two modular operations |
| `R[x]` | Polynomial ring | Polynomials with coefficients in a ring `R`, polynomial addition and multiplication |
| `M₂(ℚ)` | Ring with unity, non-commutative | `2 × 2` square matrices over `ℚ`, matrix addition and multiplication |

The ring of integers `(ℤ, +, ×)` is an important example: multiplication has identity `1`, yet the element `2` has no multiplicative inverse in `ℤ`, because there is no integer `b` satisfying `2b = 1`.

## 4. Units and zero divisors

Two concepts that help distinguish types of rings are **units** (invertible elements) and **zero divisors**.

### 4.1. Units (invertible elements)

In a ring with unity, an element `a` is called a **unit** (invertible) if there exists `b ∈ R` such that:

```text
ab = ba = 1
```

`b` is the multiplicative inverse of `a`, usually denoted `a⁻¹`. The set of units is called the group of units of the ring.

Examples:

- In `ℤ`, only `1` and `−1` are invertible with respect to multiplication.
- In `ℚ`, every nonzero element is invertible.
- In `ℤ₈`, the residue class `[3]` is invertible because `[3][3] = [9] = [1]`.
- In `ℤ₈`, `[2]` is not invertible because there is no residue class `[b]` making `[2b] = [1]`.

### 4.2. Zero divisors

In a ring, an element `a ≠ 0` is a **zero divisor** if there exists `b ≠ 0` such that:

```text
ab = 0
```

For non-commutative rings, left and right zero divisors must be distinguished; here we focus on commutative rings.

Example in `ℤ₆`:

```text
[2] · [3] = [6] = [0] (mod 6)
```

`[2]` and `[3]` are both different from `[0]`, yet their product equals `[0]`. Therefore they are zero divisors.

Conversely, in `ℤ`, the product of two nonzero integers cannot equal `0`. Thus `ℤ` has no nonzero zero divisors.

### 4.3. Why do zero divisors matter?

If a ring has zero divisors, cancellation can fail. From `ab = ac`, one cannot always conclude `b = c`.

In `ℤ₆`, we have:

```text
[2] · [1] = [2]
[2] · [4] = [8] = [2]
```

yet `[1] ≠ [4]`. Therefore the factor `[2]` cannot be cancelled in multiplication modulo `6`.

## 5. Integral domains

Under the convention of this lesson, an **integral domain** is a commutative ring with unity `1 ≠ 0` and no nonzero zero divisors.

The condition of having no zero divisors can be written as:

```text
∀a, b ∈ R, ab = 0 ⇒ (a = 0 hoặc b = 0)
```

This feature is equivalent to the cancellation law in an integral domain:

```text
a ≠ 0 và ab = ac ⇒ b = c
```

**Proof:** from `ab = ac`, transposing and using distributivity gives `a(b − c) = 0`. Since `a ≠ 0` and an integral domain has no zero divisors, we must have `b − c = 0`, i.e., `b = c`.

The ring of integers `ℤ` is an integral domain. The ring `ℤ₆` is not an integral domain because `[2][3] = [0]` even though both factors are nonzero.

Some texts define an integral domain without requiring a multiplicative identity; this lesson uses the standard convention in modern algebra: an integral domain is a commutative ring with unity distinct from `0` and no zero divisors.

## 6. Fields

A **field** is a commutative ring with unity `1 ≠ 0` in which every nonzero element has a multiplicative inverse.

In other words, if `F` is a field, then:

- `(F, +)` is an Abelian group.
- `(F \ {0}, ×)` is an Abelian group.
- Multiplication distributes over addition.

In a field, division by a nonzero element can always be performed:

```text
a / b = a · b⁻¹, với b ≠ 0
```

There is no division by `0`, because `0` has no multiplicative inverse.

Examples of fields:

- `ℚ`: the field of rational numbers.
- `ℝ`: the field of real numbers.
- `ℂ`: the field of complex numbers.
- `ℤₚ` when `p` is prime: the finite field consisting of `p` residue classes.

`ℤ` is an integral domain but not a field because `2` has no multiplicative inverse in `ℤ`.

## 7. Inclusion relationships among rings, integral domains, and fields

According to the chosen conventions:

```text
Trường ⊂ Miền nguyên ⊂ Vành giao hoán có đơn vị
```

Every field is an integral domain because if `ab = 0` and `a ≠ 0`, multiplying both sides by `a⁻¹` yields `b = 0`. Every integral domain is a commutative ring with unity by definition.

The converse does not always hold:

- Not every commutative ring with unity is an integral domain: `ℤ₆` has zero divisors.
- Not every integral domain is a field: `ℤ` lacks inverses for all nonzero elements.

We can summarize:

| Property | Commutative ring with unity | Integral domain | Field |
|---|---:|---:|---:|
| Addition forms an Abelian group | Yes | Yes | Yes |
| Multiplication is associative and commutative | Yes | Yes | Yes |
| Has unity `1 ≠ 0` | Yes | Yes | Yes |
| No nonzero zero divisors | Not necessarily | Yes | Yes |
| Every nonzero element is invertible | Not necessarily | Not necessarily | Yes |

## 8. Modular arithmetic and when `ℤₙ` is a field

`ℤₙ` is the set of residue classes modulo `n`, with addition and multiplication performed modulo `n`.

```text
[a] + [b] = [a + b]
[a] · [b] = [ab]
```

For `n ≥ 2`, `ℤₙ` is a commutative ring with unity. A residue class `[a]` has a multiplicative inverse if and only if:

```text
gcd(a, n) = 1
```

Therefore:

- If `p` is prime, every nonzero residue class is coprime to `p`, so all of them have inverses. Thus `ℤₚ` is a field.
- If `n` is composite, there exist numbers `a,b` between `1` and `n−1` such that `n = ab`; then `[a]` and `[b]` are nonzero yet `[a][b] = [0]`. Thus `ℤₙ` has zero divisors and is neither an integral domain nor a field.

Hence for `n ≥ 2`, `ℤₙ` is an integral domain if and only if `n` is prime; equivalently, it is a field if and only if `n` is prime.

### 8.1. Example in `ℤ₇`

Because `7` is prime, every nonzero residue class has an inverse. For instance:

```text
[3] · [5] = [15] = [1] (mod 7)
```

Thus the inverse of `[3]` modulo `7` is `[5]`.

### 8.2. Example in `ℤ₈`

`8` is composite and:

```text
[2] · [4] = [8] = [0] (mod 8)
```

`[2]` and `[4]` are both nonzero, so `ℤ₈` has zero divisors. At the same time `[2]` has no multiplicative inverse.

## 9. Polynomials over rings and fields

Given a ring `R`, the set of polynomials `R[x]` consists of finite expressions of the form:

```text
a₀ + a₁x + a₂x² + ... + aₙxⁿ
```

where the coefficients `aᵢ` belong to `R`. Polynomial addition is performed on coefficients of the same degree; multiplication uses the distributive rule and sums products of equal powers.

If `R` is a commutative ring with unity, then `R[x]` is also a commutative ring with unity. If `R` is an integral domain, then `R[x]` is an integral domain. If `F` is a field, then `F[x]` is an integral domain, yet in general not a field: the polynomial `x` does not have an inverse that is a polynomial in `F[x]`, because no polynomial `g(x)` exists such that `xg(x) = 1`.

For example, `ℚ[x]` is an integral domain but not a field. In the field of rational functions `ℚ(x)`, we extend so that fractions like `1/x` are also invertible elements.

## 10. Every finite integral domain is a field

A useful result is: **every finite integral domain is a field**.

Suppose `R` is a finite integral domain and take an element `a ≠ 0`. Consider multiplication by `a`:

```text
f: R → R
f(x) = ax
```

This function is injective. Indeed, if `f(x) = f(y)`, then `ax = ay`, i.e., `a(x − y) = 0`. Since `a ≠ 0` and `R` has no zero divisors, we have `x − y = 0`, so `x = y`.

An injective function from a finite set into itself is also surjective. Therefore there exists `x ∈ R` such that `f(x) = 1`, meaning `ax = 1`. Because the ring is commutative, `xa = 1` as well. Thus every nonzero element has an inverse and `R` is a field.

This result explains why every finite integral domain, such as `ℤₚ` for prime `p`, is a field. It also shows how finiteness can turn an injectivity condition into surjectivity.

## 11. Applications in computer science

**Cryptographic arithmetic.** Cryptosystems use operations over finite fields to perform addition, multiplication, and finding inverses. The condition that every nonzero element has an inverse makes transformations invertible and supports algorithm construction.

**Error-correcting codes.** Many block codes and Reed–Solomon codes use polynomials over finite fields. Polynomial division and solving systems of linear equations require a field so that every nonzero element has an inverse.

**Linear algebra.** Vector spaces are usually built over a field such as `ℚ`, `ℝ`, `ℂ`, or a finite field. The ability to divide by a nonzero scalar allows solving linear systems and defining basis, rank, and matrix inverses.

**Modular computation.** Distinguishing whether `ℤₙ` is a field or only a ring helps predict whether one can cancel factors, divide by nonzero residue classes, or solve congruence equations. With a composite modulus, not every nonzero residue class is invertible.

## 12. Common mistakes

1. **Assuming every ring has unity:** some texts allow rings without unity; one must check the convention or explicitly state that a ring with unity is being considered.
2. **Assuming multiplication in every ring is commutative:** matrix rings are a non-commutative example.
3. **Confusing a nonzero element with an invertible element:** in `ℤ`, the number `2` is nonzero yet has no multiplicative inverse belonging to `ℤ`.
4. **Confusing an integral domain with a field:** an integral domain has no zero divisors, yet may lack inverses for nonzero elements.
5. **Treating `ℤₙ` as always being a field:** this holds only when `n` is prime.
6. **Cancelling factors in a ring with zero divisors:** from `ab = ac` one cannot conclude `b = c` without an appropriate condition.
7. **Assuming `F[x]` is a field when `F` is a field:** `F[x]` is an integral domain, yet the polynomial `x` has no polynomial inverse.
8. **Forgetting the condition `1 ≠ 0`:** fields and integral domains under this lesson's convention are not the one-element ring with `0 = 1`.

## 13. Procedure for identifying a structure

When given a set with addition and multiplication, check in order:

1. Is `(R,+)` an Abelian group?
2. Is multiplication closed and associative?
3. Do both distributive laws hold? If classifying a commutative ring, also check `ab = ba`.
4. Is there a unity element `1`? If so, check `1 ≠ 0`.
5. Are there two nonzero elements whose product equals `0`? If so, the ring has zero divisors.
6. If the ring is commutative with unity distinct from `0` and has no zero divisors, it is an integral domain.
7. If every nonzero element has a multiplicative inverse, it is a field.

To prove there are no zero divisors, take two arbitrary elements and prove that a product of `0` forces at least one factor to be `0`. To disprove it, it suffices to present one pair of nonzero zero divisors.

## 14. Self-check

1. What operations and properties does a ring require? Answer: addition forms an Abelian group, multiplication is associative, and the two distributive laws hold.
2. Must a commutative ring have unity under all conventions? No; some texts do not require unity, so the convention should be stated explicitly.
3. What is a nonzero zero divisor? It is an element `a ≠ 0` such that there exists `b ≠ 0` with `ab = 0`.
4. Why is `ℤ₆` not an integral domain? Because `[2][3] = [0]` while `[2]` and `[3]` are nonzero.
5. Why is `ℤ` an integral domain but not a field? It has no zero divisors, yet `2` has no multiplicative inverse in `ℤ`.
6. When is `ℤₙ` a field for `n ≥ 2`? If and only if `n` is prime.
7. Why does an integral domain allow cancelling a nonzero factor? Because `a(b−c)=0` and `a≠0` force `b−c=0`.
8. Why is `F[x]` usually not a field? Because the polynomial `x` has no inverse belonging to `F[x]`.
9. Is every finite integral domain a field? Yes; multiplication by a nonzero element is injective on a finite set, hence surjective and produces an inverse.

Rings, integral domains, and fields are distinguished primarily by the structure of multiplication. A ring allows addition and multiplication according to basic axioms; an integral domain adds the absence of zero divisors; a field requires every nonzero element to have an inverse. Identifying the structure correctly tells us which transformations are valid and enables using the right algebraic tools in algorithms.
