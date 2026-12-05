# Finite fields and field arithmetic

In the **Algebraic Structures** chapter, this lesson introduces finite fields, how to construct fields whose number of elements is a power of a prime number, and how to perform addition, subtraction, multiplication, and division in those fields. Unlike arithmetic modulo a composite number, field arithmetic ensures that every nonzero element has a multiplicative inverse. This property makes finite fields a suitable setting for solving systems of linear equations, coding, and executing many algebraic algorithms.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time it trains reasoning about correctness, algorithm growth analysis, and problem modeling using mathematical notation and structures. Finite fields provide a finite set of values together with strictly governed operations, used in linear algebra, error-correcting codes, data representation, cryptography, and exact computation on computers.

After this lesson, learners can:

- State the basic axioms of a field and explain the role of inverses.
- Construct the prime field `Fₚ` from congruence classes modulo a prime `p`.
- Explain why `ℤ/nℤ` is a field if and only if `n` is prime.
- Recognize the characteristic of a finite field and the cardinality form `pⁿ`.
- Construct extension fields by taking the quotient of a polynomial ring by an irreducible polynomial.
- Perform addition, multiplication, and inverse computation in a finite field.
- Use the extended Euclidean algorithm for polynomials to find multiplicative inverses.
- Relate finite fields to error-correcting codes, cryptography, and computations on binary data.

## 1. What is a field?

A **field** is a set `F` with two operations, addition `+` and multiplication `·`, satisfying the familiar properties of arithmetic. Specifically:

- `(F,+)` is an Abelian group: addition is associative and commutative, has a zero element `0`, and each `a∈F` has an additive inverse `−a` such that `a+(−a)=0`.
- The nonzero elements form an Abelian group under multiplication: multiplication is associative and commutative, has an identity element `1≠0`, and each `a≠0` has an inverse `a⁻¹` such that `a·a⁻¹=1`.
- Multiplication distributes over addition:

\[
a(b+c)=ab+ac.
\]

Subtraction is defined via the additive inverse; division `a/b` is defined only when `b≠0`, as `a·b⁻¹`.

An important distinction between a field and many other algebraic structures is that **every nonzero element has a multiplicative inverse**. In a ring, this does not necessarily hold.

Familiar examples are `ℚ`, `ℝ`, and `ℂ`. These sets are all fields. However, they have infinitely many elements. This lesson focuses on finite fields, meaning fields with only finitely many elements.

## 2. The prime field `Fₚ`

Let `p` be a prime number. The set of congruence classes modulo `p` is denoted:

\[
\mathbb F_p=\mathbb Z/p\mathbb Z
=\{[0],[1],\ldots,[p-1]\}.
\]

We often write the class `[a]` compactly as `a` when no confusion arises. The operations are performed by adding or multiplying integers and then taking the remainder modulo `p`:

\[
a+b\pmod p,\qquad ab\pmod p.
\]

Because `p` is prime, every integer `a` with `1≤a≤p−1` is coprime to `p`. By Bézout's theorem, there exist `u,v∈ℤ` such that:

\[
au+pv=1.
\]

Taking modulo `p`, we obtain `au≡1 (mod p)`. Thus every nonzero class has a multiplicative inverse, and `Fₚ` is a field.

### Example: arithmetic in `F₅`

The elements are `{0,1,2,3,4}`. Every result is reduced modulo 5:

| Calculation | Result in `F₅` |
|---|---:|
| `3+4` | `2` because `7 mod 5 = 2` |
| `2−4` | `3` because `−2 ≡ 3 (mod 5)` |
| `3·4` | `2` because `12 mod 5 = 2` |
| `2⁻¹` | `3` because `2·3 ≡ 1 (mod 5)` |
| `4⁻¹` | `4` because `4·4 ≡ 1 (mod 5)` |

In `F₅`, dividing by 2 is equivalent to multiplying by 3. For instance:

\[
\frac{4}{2}=4\cdot2^{-1}=4\cdot3=12\equiv2\pmod5.
\]

Division is not performed by taking the integer part of the quotient as in the integers. Division in a field always uses the multiplicative inverse of the denominator.

## 3. Why must the modulus be prime?

For every positive integer `n`, we can perform addition and multiplication modulo `n`, forming the ring `ℤ/nℤ`. However, this structure is a field if and only if `n` is prime.

**If `n=p` is prime:** every nonzero class has an inverse by Bézout's argument from the previous section, so `ℤ/pℤ` is a field.

**If `n` is composite:** there exist two integers `a,b` such that:

\[
1<a<n,\qquad 1<b<n,\qquad ab=n.
\]

In `ℤ/nℤ`, both `[a]` and `[b]` are different from `[0]`, yet:

\[
[a][b]=[n]=[0].
\]

A ring having two nonzero elements whose product is zero contains zero divisors and cannot be a field. Specifically, if `[a]` had an inverse `[c]`, multiplying both sides of `[a][b]=[0]` by `[c]` would imply `[b]=[0]`, a contradiction.

### Example: `ℤ/8ℤ` is not a field

Modulo 8:

\[
2\cdot4=8\equiv0\pmod8.
\]

Both classes 2 and 4 are nonzero, yet their product is 0. Therefore 2 has no inverse modulo 8. One cannot divide by 2 in `ℤ/8ℤ` under the rules of a field.

Note: some nonzero elements modulo a composite number still have inverses. For instance, 3 has inverse 3 modulo 8 because `3·3=9≡1 (mod 8)`. The exact condition is that a class `[a]` has an inverse modulo `n` if and only if `gcd(a,n)=1`.

## 4. Characteristic of a finite field

In a field `F`, the characteristic is the smallest positive integer `m` such that:

\[
\underbrace{1+1+\cdots+1}_{m\text{ times}}=0,
\]

if such an integer exists. If none exists, the field has characteristic 0. For a finite field, the sequence of multiples `0,1,1+1,...` cannot keep producing distinct elements forever; hence two multiples coincide and their difference gives a positive integer `m` such that `m·1=0`. Therefore the characteristic of a finite field is positive.

For a finite field, the characteristic is always a prime number `p`. Reason: if the characteristic were composite `m=rs` with `1<r,s<m`, we would have:

\[
(r\cdot1)(s\cdot1)=m\cdot1=0.
\]

However, both `r·1` and `s·1` are nonzero by the minimality of the characteristic, creating zero divisors in the field. That cannot happen.

A field of characteristic `p` contains a copy of the prime field `Fₚ`, formed by the elements:

\[
0,\;1,\;1+1,\;\ldots,\;(p-1)\cdot1.
\]

Consequently, every finite field has a number of elements that is a power of a prime number.

## 5. Theorem on the cardinality of a finite field

**Theorem:** if `F` is a finite field, then there exist a prime number `p` and a positive integer `n` such that:

\[
\boxed{|F|=p^n.}
\]

Conversely, for every prime number `p` and positive integer `n`, there exists a field with exactly `pⁿ` elements. This field is usually denoted `F_{p^n}` or `GF(p^n)`.

### Why must the number of elements be a prime power?

A finite field `F` has characteristic equal to a prime `p`, so it contains the prime subfield `Fₚ`. View `F` as a vector space over `Fₚ`.

Because `F` is finite, this vector space has a finite basis of `n` vectors. Each element of `F` has a unique representation:

\[
a_1v_1+a_2v_2+\cdots+a_nv_n,
\qquad a_i\in\mathbb F_p.
\]

Each coefficient has `p` choices and there are `n` independent coefficients, so the total number of vectors is:

\[
|F|=\underbrace{p\cdot p\cdots p}_{n\text{ times}}=p^n.
\]

### Uniqueness up to isomorphism

For each prime power `pⁿ`, the finite field with `pⁿ` elements is unique up to isomorphism. This means two constructions may use different symbols or representations, yet there exists a bijection preserving addition and multiplication between them.

There does not exist a finite field with 6, 10, 12, or 15 elements because these numbers are not powers of a prime. There exist fields with 4, 8, 9, 16, and 25 elements because they are `2²`, `2³`, `3²`, `2⁴`, and `5²`, respectively.

## 6. Constructing extension fields with polynomials

To construct a field with `pⁿ` elements for `n>1`, a standard method is to use polynomials over `Fₚ`.

Consider the polynomial ring `Fₚ[x]`. Choose a polynomial `f(x)` of degree `n` that is **irreducible** over `Fₚ`, meaning it cannot be factored into a product of two polynomials of smaller positive degree in `Fₚ[x]`.

Then the quotient ring:

\[
\mathbb F_p[x]/(f(x))
\]

is a field with exactly `pⁿ` elements.

Each element of the extension field can be uniquely represented by a polynomial of degree less than `n`:

\[
a_0+a_1x+\cdots+a_{n-1}x^{n-1},
\qquad a_i\in\mathbb F_p.
\]

There are `p` choices for each coefficient and `n` coefficients, so there are `pⁿ` representative polynomials. Two polynomials are considered the same element if their difference is divisible by `f(x)`.

In multiplication, we multiply polynomials as usual and then take the remainder upon division by `f(x)`. Choosing `f` to be irreducible guarantees that every nonzero polynomial class has an inverse, so the quotient ring is a field.

## 7. Example: constructing the field `F₄`

We build a field with 4 elements from `F₂={0,1}`. Choose the polynomial:

\[
f(x)=x^2+x+1.
\]

This polynomial is irreducible over `F₂`: a reducible quadratic polynomial over a field must have a root in the field; however:

\[
f(0)=1,\qquad f(1)=1+1+1=1
\]

in `F₂`, so it has no roots.

Let `α` be the class of `x` in the quotient ring. Because:

\[
\alpha^2+\alpha+1=0,
\]

and in characteristic 2 the negative of an element equals itself, we have:

\[
\alpha^2=\alpha+1.
\]

The elements of the field are:

\[
\mathbb F_4=\{0,1,\alpha,\alpha+1\}.
\]

### Addition in `F₄`

Coefficients are added modulo 2. Because `1+1=0`:

\[
\alpha+\alpha=0,
\]

\[
(\alpha+1)+(\alpha+1)=0,
\]

\[
\alpha+(\alpha+1)=1.
\]

### Multiplication in `F₄`

We use the relation `α²=α+1` and reduce every product to degree less than 2:

\[
\alpha(\alpha+1)=\alpha^2+\alpha
=(\alpha+1)+\alpha=1.
\]

In addition:

\[
(\alpha+1)^2
=\alpha^2+2\alpha+1
=\alpha^2+1
=(\alpha+1)+1=\alpha.
\]

Here `2α=0` because the field has characteristic 2.

### Inverses in `F₄`

The three nonzero elements have inverses:

| Element | Inverse |
|---|---|
| `1` | `1` |
| `α` | `α+1` |
| `α+1` | `α` |

Indeed, `α(α+1)=1`, so these two elements are inverses of each other. The example shows that an extension field can use polynomial expressions as elements, not just integers modulo a prime.

## 8. Polynomial arithmetic in extension fields

For the field `F_{p^n}=Fₚ[x]/(f(x))`, each element is represented by a polynomial of degree less than `n`. The operations are performed according to the rules:

### Addition and subtraction

Add or subtract coefficients modulo `p`. In characteristic 2, addition and subtraction coincide because `−a=a`.

Example in `F₄`:

\[
(\alpha+1)+\alpha=1.
\]

### Multiplication

Multiply the two polynomials, then take the remainder modulo the irreducible polynomial `f(x)`.

Example in `F₄`:

\[
\alpha\cdot\alpha=\alpha^2=\alpha+1.
\]

### Division

To compute `a/b`, we need `b≠0`. Find the element `b⁻¹` such that `bb⁻¹=1`, then compute:

\[
\frac ab=a\cdot b^{-1}.
\]

Do not divide individual coefficients in the manner of ordinary fraction division; the inverse must be computed in the quotient field.

## 9. Finding inverses using the extended Euclidean algorithm for polynomials

In a prime field, modular inverses can be found using the extended Euclidean algorithm on integers. In an extension field, we use the polynomial version.

Given a nonzero element represented by a polynomial `g(x)` of degree less than `n`, and an irreducible polynomial `f(x)`. Because `f` is irreducible and `g` is not the zero polynomial modulo `f`, we have:

\[
\gcd(g(x),f(x))=1.
\]

The extended Euclidean algorithm finds polynomials `u(x),v(x)` such that:

\[
u(x)g(x)+v(x)f(x)=1.
\]

Taking modulo `f(x)`:

\[
u(x)g(x)\equiv1\pmod{f(x)}.
\]

Therefore the class of `u(x)` is the inverse of the class of `g(x)`.

Procedure:

1. Represent the element to invert by a polynomial `g(x)`.
2. Run extended Euclid with `g(x)` and `f(x)` over `Fₚ[x]`.
3. Take the Bézout coefficient corresponding to `g(x)`.
4. Reduce that coefficient modulo `f(x)` to obtain the inverse.
5. Multiply back by `g(x)` and check that the remainder equals 1.

If the input element equals 0, the inverse does not exist. This is why division by 0 is always excluded from the definition of a field.

## 10. The multiplicative group of a finite field

If `F` has `q` elements, the set of nonzero elements:

\[
F^\times=F\setminus\{0\}
\]

together with multiplication forms a group of `q−1` elements.

An important theorem states that the multiplicative group of every finite field is a **cyclic group**: there exists an element `g` such that every nonzero element has the form:

\[
g^0,g^1,\ldots,g^{q-2}.
\]

Such an element `g` is called a generator or primitive element. Its order is `q−1`.

By Lagrange's theorem, for every `a≠0` in the finite field `F_q`:

\[
a^{q-1}=1.
\]

Hence:

\[
a^{-1}=a^{q-2}\qquad(a\ne0).
\]

This is another way to find inverses, often implemented using fast exponentiation. The extended Euclidean algorithm is often efficient when elements are represented as polynomials; which approach to choose depends on field size and implementation.

## 11. Solving linear equations over finite fields

Because every nonzero element has an inverse, elementary row operations on a matrix remain valid in a finite field. Therefore Gaussian elimination can be used to solve systems of linear equations over `F_q`.

Example in `F₅`, consider:

\[
\begin{cases}
2x+y=1,\\
x+3y=4.
\end{cases}
\]

From the first equation:

\[
y=1-2x.
\]

Substitute into the second equation:

\[
x+3(1-2x)=4\pmod5,
\]

\[
x+3-6x=4\pmod5,
\]

\[
-5x=1\pmod5.
\]

Since `−5x≡0 (mod 5)`, we obtain `0≡1 (mod 5)`, a contradiction. Thus the system has no solution.

This example reminds us that a field guarantees division by nonzero coefficients, but does not guarantee that every system of equations has a unique solution. Existence and number of solutions still depend on matrix rank and consistency of the system.

## 12. Applications in error-correcting codes

Error-correcting codes often represent information as elements of a finite field, then append check symbols computed using operations in the field.

An important example is Reed–Solomon codes. Data is viewed as coefficients or values of a polynomial over a finite field. Code symbols can be generated by evaluating the polynomial at distinct elements of the field.

If two distinct polynomials have degree less than `k`, their difference is a nonzero polynomial of degree less than `k`; that polynomial has at most `k−1` roots in a field. Therefore the two original polynomials cannot agree at more than `k−1` evaluation points. This property helps prove the ability to detect and correct a certain number of errors when data is encoded as evaluation values.

Finite fields are suitable for coding because:

- The number of elements is finite, making them easy to represent by fixed-length bit strings.
- Operations are closed in the field: results are always elements of the field.
- Every nonzero element has an inverse, supporting solving linear systems and recovering data.
- A field size `pⁿ` can be chosen to match the symbol alphabet being encoded.

## 13. Applications in cryptography and data processing

### 13.1. Cryptography over finite fields

Several cryptosystems use operations in finite fields to create transformations with a clear algebraic structure. In AES, each byte is viewed as a polynomial of degree less than 8 with coefficients in `F₂`; multiplication is performed modulo an irreducible polynomial of degree 8.

Therefore, the byte operation in certain steps of AES is not ordinary integer multiplication modulo 256. It is an operation in the field `GF(2⁸)`. This distinction is important when reading specifications or implementing the algorithm yourself.

### 13.2. Binary computation

In a field of characteristic 2:

\[
1+1=0.
\]

Hence addition and subtraction are the same. When representing elements by bits, adding corresponding coefficients is precisely XOR. Multiplication requires polynomial multiplication rules and reduction modulo an irreducible polynomial.

This is why the field `GF(2ⁿ)` is useful in hardware and software that processes binary data.

## 14. Implementing finite-field arithmetic

When implementing `Fₚ`, each element can be represented by an integer in the range `0,...,p−1`:

```text
add(a, b, p):
    return (a + b) mod p

subtract(a, b, p):
    return (a - b) mod p

multiply(a, b, p):
    return (a * b) mod p

inverse(a, p):
    require a != 0
    require gcd(a, p) == 1
    return extended_gcd_inverse(a, p)

divide(a, b, p):
    require b != 0
    return multiply(a, inverse(b, p), p)
```

For `F_{pⁿ}`, represent each element by an array of `n` coefficients in `Fₚ`. If:

\[
a(x)=a_0+a_1x+\cdots+a_{n-1}x^{n-1},
\]

then the coefficient array has `n` elements, each stored as a value in `[0,p−1]`.

Addition is performed coefficient-wise modulo `p`. Multiplication uses polynomial convolution followed by division with remainder by the irreducible polynomial `f(x)`. It can be optimized using bit representation when `p=2`.

Important implementation checks:

- The polynomial used to build the field must be irreducible over `Fₚ`.
- Elements are normalized to representatives of degree less than `n`.
- All coefficients are normalized modulo `p`.
- Do not compute the inverse of the zero element.
- After finding an inverse, multiply back to confirm the result is the identity element.
- When processing binary data, distinguish XOR from polynomial multiplication.

## 15. Common mistakes

| Mistake | Why is it wrong or insufficient? | How to fix |
|---|---|---|
| Assuming `ℤ/nℤ` is always a field | For composite `n`, zero divisors and nonzero elements without inverses can exist | Check that `n` is prime |
| Assuming no nonzero element modulo a composite number has an inverse | Some classes are still invertible if coprime to the modulus | Use the condition `gcd(a,n)=1` |
| Thinking a finite field can have any number of elements | The cardinality of a finite field must be a prime power | Check the form `pⁿ` |
| Using a reducible polynomial to build an extension field | The quotient ring may still have zero divisors | Choose an irreducible polynomial |
| Multiplying polynomials without reducing modulo `f(x)` | The result is no longer in canonical representative form of the extension field | Take the remainder modulo the irreducible polynomial |
| Dividing by 0 | The element 0 has no inverse | Check that the denominator is nonzero |
| Using integer multiplication modulo `2ⁿ` instead of `GF(2ⁿ)` field multiplication | The two operations have different structures | Multiply binary polynomials and reduce by the field-defining polynomial |
| Assuming every linear system over a field has a unique solution | A system may have no solution or infinitely/multiple solutions | Examine matrix rank and consistency |

## 16. Workflow for working with a finite field

When needing to determine or perform operations on a finite field, proceed as follows:

1. **Identify the size:** check that the number of elements has the form `q=pⁿ` with `p` prime.
2. **Identify the representation:** if `n=1`, use congruence classes modulo `p`; if `n>1`, determine the irreducible polynomial used to build the extension field.
3. **Normalize elements:** bring integers to standard remainders or polynomials to degree less than `n`.
4. **Perform operations:** add coefficients modulo `p`, multiply and reduce modulo the polynomial, or use inverses to divide.
5. **Check conditions:** never divide by 0 and only use an irreducible polynomial.
6. **Verify results:** substitute back into the operation, especially checking `a·a⁻¹=1` for `a≠0`.
7. **Identify the application goal:** solving linear systems, encryption, error correction, or performing data transformations.

Before concluding, ask yourself:

- Is the set under consideration truly a field or only a ring?
- Does every nonzero element have an inverse?
- What are the characteristic and the number of elements of the field?
- Has the polynomial used to construct the extension field been proven irreducible?
- Has multiplication been reduced modulo the modulus polynomial?
- Is the result normalized to a valid representation?

## 17. Key takeaways

- A field has addition and multiplication, along with additive inverses for all elements and multiplicative inverses for all nonzero elements.
- `Fₚ=ℤ/pℤ` is a field when `p` is prime; `ℤ/nℤ` is a field if and only if `n` is prime.
- Every finite field has `pⁿ` elements with `p` prime and `n≥1`; for each such prime power there exists a unique finite field up to isomorphism.
- `F_{pⁿ}` can be constructed via the polynomial quotient ring `Fₚ[x]/(f(x))` when `f` is irreducible of degree `n`.
- Nonzero elements have inverses; in extension fields, inverses can be found using the extended Euclidean algorithm on polynomials.
- The multiplicative group of a finite field has `q−1` elements and is cyclic; hence `a^{q−1}=1` for all `a≠0`.
- Finite fields are the foundation for Gaussian elimination, Reed–Solomon codes, AES, and many computations on binary data.
