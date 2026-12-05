# Applications of algebraic structures in coding and computation

Algebraic structures help describe operations with consistent rules on a set. Instead of viewing each addition, multiplication, or composition as an isolated operation, we study the axioms they satisfy. As a result, the same theory can be applied to modular integers, matrices, polynomials, transformations, and computational states.

In cryptography, groups, rings, and fields provide the foundation for modular arithmetic, exponentiation in groups, inverses, and finite-field operations. In computation, groups and monoids describe composable transformations; finite fields support linear algebra and error-correcting codes; semirings help build shortest-path and reachability algorithms in graphs.

This lesson belongs to the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, where learners build mathematical foundations to reason about correctness, data structures, and algorithms. We will review the necessary structures, explain how they are used in cryptography and computation, and clarify the conditions required to apply the operations properly.

## 1. Why are algebraic structures useful?

An algebraic structure consists of a set together with operations defined on that set and the rules they must satisfy. The structure tells us how expressions can be transformed, which elements have inverses, which operations are associative, and whether results always stay within the set.

For example, integer addition is associative and has identity element 0. Therefore we can regroup additions without changing the result:

\[
(a+b)+c=a+(b+c)
\]

Associativity allows splitting a large computation into small parts, executing them across multiple machines or threads, and then combining the results. If inverse elements are also present, equations of the corresponding form can be solved. If an operation is distributive, expressions can be transformed and algebraic algorithms implemented.

Several common structures:

| Structure | Main components | Typical applications |
|---|---|---|
| Group | One operation, identity, inverses | Diffie–Hellman, transformations, symmetries |
| Ring | Addition and multiplication, with distributivity | Modular arithmetic, polynomials, RSA |
| Field | Commutative ring, every nonzero element has a multiplicative inverse | Linear algebra, error-correcting codes, cryptography |
| Monoid | Associative operation and identity element | Composition, string processing, parallel reduction |
| Semiring | Two associative operations, distributivity, and appropriate identities | Shortest paths, graph queries |

These structures have different inclusion relationships and requirements. For example, every field is a commutative ring with unity, yet not every ring is a field; every group is a monoid if the inverse requirement is dropped, yet an arbitrary monoid is not necessarily a group.

## 2. Groups and invertible operations

A **group** is a pair \((G,\circ)\), where \(G\) is nonempty and \(\circ\) is a binary operation satisfying:

1. **Closure:** \(a\circ b\in G\) for all \(a,b\in G\).
2. **Associativity:** \((a\circ b)\circ c=a\circ(b\circ c)\).
3. **Identity:** there exists \(e\in G\) such that \(e\circ a=a\circ e=a\).
4. **Inverses:** for each \(a\in G\), there exists \(a^{-1}\in G\) such that \(a\circ a^{-1}=a^{-1}\circ a=e\).

If the operation is also commutative, the group is called an Abelian group.

Groups are suitable for modeling reversible transformations. For example, rotations of a square can be composed; a rotation in the opposite direction is the inverse of the original rotation; the rotation that leaves the figure unchanged is the identity.

### 2.1. Modular additive group

For a positive integer \(m\), the residue classes modulo \(m\) form an Abelian group under modular addition:

\[
(\mathbb{Z}_m,+)
\]

Example in \(\mathbb{Z}_7\):

\[
[5]+[4]=[9]=[2]
\]

because \(9\equiv2\pmod7\).

The identity is \([0]\), and the additive inverse of \([a]\) is \([-a]\). For instance:

\[
[3]+[4]=[0]\pmod7
\]

so \([4]\) is the additive inverse of \([3]\).

This structure is used in ring counters, cyclic indices, modular arithmetic, and many algorithms working with fixed-size data.

### 2.2. Multiplicative group of invertible elements modulo \(m\)

Not every residue class has a multiplicative inverse. Consider:

\[
\mathbb{Z}_m^\times
=\{[a]\in\mathbb{Z}_m\mid\gcd(a,m)=1\}
\]

with multiplication modulo \(m\). A residue class \([a]\) has a multiplicative inverse if and only if:

\[
\gcd(a,m)=1
\]

By Bézout's theorem, this condition is equivalent to the existence of \(u,v\in\mathbb{Z}\) such that:

\[
au+mv=1
\]

Taking modulo \(m\), we obtain:

\[
au\equiv1\pmod m
\]

so \([u]\) is the inverse of \([a]\).

Example:

\[
\mathbb{Z}_8^\times=\{[1],[3],[5],[7]\}
\]

and:

\[
[3]\cdot[3]=[9]=[1]\pmod8
\]

Hence \([3]^{-1}=[3]\).

The set of invertible elements forms a group under modular multiplication. This group is the foundation for defining modular inverses and several operations in cryptography.

## 3. Rings and fields

### 3.1. Rings

A **ring** \(R\) has two operations usually denoted \(+\) and \(\cdot\). Under the convention used in this lesson, a ring has:

- \((R,+)\) as an Abelian group with zero element \(0\).
- Multiplication closed and associative.
- Multiplication distributive over addition:

\[
a(b+c)=ab+ac,\qquad
(a+b)c=ac+bc
\]

A ring has unity if there exists \(1_R\) such that \(1_Ra=a1_R=a\). A ring is commutative if \(ab=ba\) for all \(a,b\).

Examples:

- \((\mathbb{Z},+,\cdot)\) is a commutative ring with unity.
- \((\mathbb{Z}_m,+,\cdot)\) is a commutative ring with unity under operations modulo \(m\).
- The set of polynomials \(F[x]\) over a field \(F\) is a commutative ring with unity.

In a ring, not every nonzero element has a multiplicative inverse. For instance, 2 has no inverse in \(\mathbb{Z}\), because there is no integer \(b\) such that \(2b=1\).

### 3.2. Fields

A **field** \(F\) is a commutative ring with unity \(1\ne0\) in which every nonzero element has a multiplicative inverse.

Examples:

\[
\mathbb{Q},\quad\mathbb{R},\quad\mathbb{C}
\]

are all fields. Rational, real, and complex numbers can be added, subtracted, multiplied, and divided by nonzero elements while remaining inside the field.

Fields allow performing linear algebra conveniently: solving systems of linear equations, computing inverse matrices, constructing vector spaces, and polynomial interpolation.

### 3.3. Why is \(\mathbb{Z}_m\) not always a field?

If \(m\) is a prime number \(p\), then every nonzero residue class modulo \(p\) is coprime to \(p\). Therefore they all have multiplicative inverses. Hence:

\[
\mathbb{Z}_p
\]

is a finite field when \(p\) is prime.

If \(m\) is composite, zero divisors can appear. For example, in \(\mathbb{Z}_8\):

\[
[2]\ne[0],\qquad[4]\ne[0]
\]

yet:

\[
[2]\cdot[4]=[8]=[0]
\]

Two nonzero elements multiply to 0, so they cannot both have inverses. Thus \(\mathbb{Z}_8\) is a ring but not a field.

This is why when division is needed in modular arithmetic, one must check invertibility instead of assuming every nonzero element can be divided by.

## 4. Where are groups, rings, and fields used?

We can see the difference through the operations each structure supports:

- Groups provide one operation with an identity and inverses. They are suitable for reversible transformations and element exponentiation.
- Rings provide addition and multiplication with distributivity. They are suitable for polynomials, matrices, and modular arithmetic.
- Fields allow division by every nonzero element. They are suitable for linear computations, interpolation, and coding over finite fields.

An algorithm needing only addition and multiplication can operate over a ring. An algorithm needing arbitrary division by nonzero elements usually requires a field. An algorithm needing to invert transformations may require a group structure.

Choosing the right structure helps determine which operations are valid and which theorems can be applied.

## 5. Applications in Diffie–Hellman

Diffie–Hellman is a key-agreement method based on exponentiation in a finite cyclic group.

A group \(G\) is **cyclic** if there exists an element \(g\) such that every element of the group has the form \(g^k\) for some integer \(k\). The element \(g\) is called a generator.

Suppose the group has order \(q\), meaning \(q\) elements, and \(g\) is a generator. Two parties secretly choose:

- Alice chooses an integer \(a\).
- Bob chooses an integer \(b\).

They publish:

\[
A=g^a,\qquad B=g^b
\]

The exponentiations are performed in the group. Alice computes:

\[
K_A=B^a=(g^b)^a=g^{ab}
\]

Bob computes:

\[
K_B=A^b=(g^a)^b=g^{ab}
\]

By the exponentiation properties in the group, both parties obtain the same element:

\[
\boxed{K_A=K_B=g^{ab}}
\]

An observer knows \(G,g,A,B\), but does not know \(a,b\). Security relies on the assumption that deducing the secret exponent or computing \(g^{ab}\) from \(g,g^a,g^b\) is hard in the chosen group.

### 5.1. Small numerical example for illustration

Consider the subgroup generated by 2 in the multiplicative group modulo 23:

\[
G=\langle2\rangle\subseteq\mathbb{Z}_{23}^{\times}
\]

We have:

\[
2^{11}\equiv1\pmod{23}
\]

and 2 differs from 1, so the order of 2 is 11 because 11 is prime. This is a cyclic group with 11 elements.

Suppose:

\[
a=3,\qquad b=7
\]

Alice publishes:

\[
A=2^3\equiv8\pmod{23}
\]

Bob publishes:

\[
B=2^7\equiv13\pmod{23}
\]

Alice computes:

\[
K_A=13^3\equiv12\pmod{23}
\]

Bob computes:

\[
K_B=8^7\equiv12\pmod{23}
\]

Both results are equal.

This example only illustrates group algebra with very small numbers; it has no cryptographic security. In real systems, groups, parameters, and key authentication methods must be chosen according to appropriate cryptographic standards.

### 5.2. The discrete logarithm problem

Given a cyclic group \(G=\langle g\rangle\) and an element \(h\in G\), the discrete logarithm problem is to find \(x\) such that:

\[
g^x=h
\]

When \(x\) is known, computing \(g^x\) by fast exponentiation is usually efficient. However, recovering \(x\) from \(g\) and \(g^x\) can be very hard in an appropriate group with suitable parameters.

Diffie–Hellman is commonly analyzed through related hardness assumptions:

- **Discrete Logarithm Problem (DLP):** find the exponent from \(g\) and \(g^x\).
- **Computational Diffie–Hellman Problem (CDH):** from \(g,g^a,g^b\), compute \(g^{ab}\).
- **Decisional Diffie–Hellman Problem (DDH):** distinguish \(g^{ab}\) from a random element in suitable tuples.

These are related assumptions but are not considered the same problem in every group. Group selection must be based on the appropriate assumption and corresponding security analysis results.

### 5.3. Point groups on elliptic curves

Another important application is elliptic curve cryptography. For a non-singular elliptic curve over a finite field, the points on the curve together with the point at infinity form an Abelian group.

The group operation is commonly called point addition. Multiplying a point \(P\) by an integer \(k\), denoted \(kP\), means adding \(P\) to itself \(k\) times.

The elliptic curve discrete logarithm problem is: given \(P\) and \(Q=kP\), find \(k\). Key-exchange and signature systems based on elliptic curves exploit the hardness of this problem in the chosen group.

The group structure explains point addition and scalar multiplication; the finite field provides the domain for computing coordinates. Thus this application combines both groups and fields.

## 6. Applications in RSA and modular arithmetic

RSA uses modular exponentiation on the ring \(\mathbb{Z}_N\), while relying on the group of invertible residue classes \(\mathbb{Z}_N^\times\).

In the basic RSA model:

1. Choose two distinct prime numbers \(p,q\).
2. Set \(N=pq\).
3. Compute:

\[
\varphi(N)=(p-1)(q-1)
\]

4. Choose an integer \(e\) such that:

\[
\gcd(e,\varphi(N))=1
\]

5. Find \(d\), the modular inverse of \(e\):

\[
ed\equiv1\pmod{\varphi(N)}
\]

The public key contains \(N,e\); the number \(d\) is the secret component in the basic model.

For a message represented as an integer \(m\) in the range \(0\le m<N\), mathematical encryption is:

\[
c\equiv m^e\pmod N
\]

Decryption is:

\[
m'\equiv c^d\equiv m^{ed}\pmod N
\]

### 6.1. Why does decryption recover the message?

Since \(ed\equiv1\pmod{\varphi(N)}\), there exists an integer \(k\) such that:

\[
ed=1+k(p-1)(q-1)
\]

We prove that the two numbers \(m^{ed}\) and \(m\) are congruent modulo \(p\) and modulo \(q\).

- If \(p\mid m\), then \(m^{ed}\equiv0\equiv m\pmod p\).
- If \(p\nmid m\), by Fermat's little theorem:

\[
m^{p-1}\equiv1\pmod p
\]

Since \(ed=1+k(p-1)(q-1)\), it follows that \(m^{ed}\equiv m\pmod p\).

The same reasoning applies modulo \(q\). Because \(p,q\) are distinct primes, the Chinese Remainder Theorem gives:

\[
m^{ed}\equiv m\pmod{pq}
\]

Since \(N=pq\), we have \(m'=m\) in \(\mathbb{Z}_N\).

This proof highlights the roles of Fermat's little theorem, the group of invertible elements, and the modular product structure. It also handles the case where \(m\) is not coprime to \(N\), by analyzing each prime factor separately and combining via the Chinese Remainder Theorem.

### 6.2. Toy RSA example

Choose:

\[
p=5,\qquad q=11
\]

Then:

\[
N=55,\qquad\varphi(N)=40
\]

Choose \(e=3\), since \(\gcd(3,40)=1\). The inverse of 3 modulo 40 is \(d=27\), because:

\[
3\cdot27=81\equiv1\pmod{40}
\]

With message \(m=7\):

\[
c=7^3\bmod55=13
\]

Decryption:

\[
m'=13^{27}\bmod55=7
\]

The message is recovered.

The numbers in this example are far too small to ensure security. Practical RSA requires sufficiently large keys, secure padding schemes, and implementations resistant to information leakage; bare modular exponentiation is not a complete secure cryptosystem.

## 7. Finite fields in computation

A finite field is a field with finitely many elements. A field with \(q\) elements is usually denoted \(GF(q)\), where \(q\) is a prime power.

The simplest field is:

\[
GF(2)=\{0,1\}
\]

The operations are modulo 2:

| \(a\) | \(b\) | \(a+b\pmod2\) | \(a\cdot b\pmod2\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 1 |

Addition in \(GF(2)\) is equivalent to XOR; multiplication is equivalent to AND on single bits. Because \(1+1=0\), adding two identical bits yields 0.

The field \(GF(2)\) is the foundation of digital circuits, bitwise operations, parity checks, and many error-detecting codes.

### 7.1. The field \(GF(2^m)\) from polynomials

To construct a field with \(2^m\) elements, we use an irreducible polynomial \(f(x)\) of degree \(m\) over \(GF(2)\), and form the quotient ring:

\[
GF(2^m)=GF(2)[x]/(f(x))
\]

Each element can be represented by a polynomial of degree less than \(m\), with coefficients 0 or 1. Addition is coefficient addition modulo 2; multiplication is polynomial multiplication followed by taking the remainder upon division by \(f(x)\).

For example, with:

\[
f(x)=x^3+x+1
\]

we work in a field with \(2^3=8\) elements. Let \(\alpha\) be the residue class of \(x\). Since \(f(\alpha)=0\):

\[
\alpha^3+\alpha+1=0
\]

In \(GF(2)\), addition and subtraction coincide, so:

\[
\alpha^3=\alpha+1
\]

Every element has the form:

\[
a_0+a_1\alpha+a_2\alpha^2,
\qquad a_i\in GF(2)
\]

There are exactly 8 choices for the three coefficients, corresponding to 8 elements.

The irreducibility of \(f(x)\) is a crucial condition: if the polynomial factors into lower-degree factors, the quotient ring can contain zero divisors and will not be a field.

## 8. Finite fields in error-correcting codes

Error-correcting codes add redundant information to data to detect or recover some errors occurring during storage and transmission.

An important family of codes is **Reed–Solomon codes**, constructed using polynomials over a finite field.

Suppose we work over \(GF(q)\), choosing \(n\) distinct points with \(1\le k\le n\le q\):

\[
x_1,x_2,\ldots,x_n
\]

and a polynomial \(P(x)\) of degree less than \(k\). From the coefficients of \(P\), we form the codeword:

\[
(P(x_1),P(x_2),\ldots,P(x_n))
\]

A Reed–Solomon code has parameters \([n,k,n-k+1]\) when sufficiently many \(n\) distinct points in the field are chosen. Because a polynomial of degree less than \(k\) is uniquely determined by its values at \(k\) distinct points, if at least \(k\) error-free symbols are known, the original polynomial can be interpolated back.

The minimum Hamming distance is \(d_{\min}=n-k+1\). Therefore the code can:

- Detect up to \(d_{\min}-1=n-k\) symbol errors.
- Correct up to:

\[
t=\left\lfloor\frac{d_{\min}-1}{2}\right\rfloor
=\left\lfloor\frac{n-k}{2}\right\rfloor
\]

symbol errors, when error locations are unknown.

The field structure ensures that addition, multiplication, and division by nonzero elements are all valid, enabling interpolation and decoding algorithms to use linear algebra.

Practical applications of Reed–Solomon codes include data storage, two-dimensional barcodes, telecommunications, and fault-tolerant systems. In these systems, the code is configured according to the number of data symbols, number of redundant symbols, and the error model to handle.

## 9. Polynomial rings and polynomial computations

Given a field \(F\), the set of polynomials \(F[x]\) forms a ring. A polynomial has the form:

\[
P(x)=a_0+a_1x+\cdots+a_dx^d
\]

with coefficients \(a_i\in F\).

We can add polynomials coefficient-by-coefficient and multiply polynomials by distributivity. Example over \(GF(2)\):

\[
P(x)=x^2+x+1,\qquad Q(x)=x+1
\]

When multiplying:

\[
\begin{aligned}
P(x)Q(x)
&=(x^2+x+1)(x+1)\\
&=x^3+2x^2+2x+1
\end{aligned}
\]

Since \(2=0\) in \(GF(2)\), the result is:

\[
P(x)Q(x)=x^3+1
\]

Polynomial rings are used in:

- Cyclic codes.
- CRC and binary polynomial division.
- Constructing extension finite fields.
- Polynomial multiplication algorithms and algebraic transforms.

### 9.1. The idea of CRC via binary polynomials

A bit string can be represented as a polynomial over \(GF(2)\). For example, the string 1101 corresponds to:

\[
x^3+x^2+1
\]

Because coefficient addition is XOR, polynomial subtraction is also polynomial addition in \(GF(2)\). CRC uses polynomial division to produce a check remainder. When data is altered, the recomputed remainder usually differs from the transmitted remainder, helping detect many types of errors.

CRC is an error-detection mechanism, not secret encryption, and does not provide tamper-resistant authentication. This difference stems from the mathematical goal of the operation: checking integrity against random errors differs from defending against an active adversary.

## 10. Linear algebra and matrix groups

A field \(F\) enables constructing vector spaces. Vectors can be added together and multiplied by scalars in \(F\). Matrices over that field represent linear transformations.

The set of invertible \(n\times n\) square matrices over \(F\):

\[
GL_n(F)=\{A\in F^{n\times n}\mid\det(A)\ne0\}
\]

forms a group under matrix multiplication:

- The identity matrix \(I\) is the identity element.
- The inverse matrix \(A^{-1}\) satisfies \(AA^{-1}=A^{-1}A=I\).
- The product of two invertible matrices remains invertible.
- Matrix multiplication is associative.

This group describes invertible linear transformations. It is used in computer graphics, geometry, signal processing, coordinate changes, and many numerical algorithms.

In cryptography, linear transformations on vectors or matrices can be components of a design. However, algebraic invertibility only guarantees that the transformation can be inverted; by itself it does not guarantee cryptographic security.

## 11. Monoids in string processing and composition

A **monoid** is a set \(M\) together with an operation \(\circ\) satisfying:

1. Closure.
2. Associativity.
3. Existence of an identity element.

A monoid does not require every element to have an inverse. Therefore it fits many computational operations that cannot be inverted.

### 11.1. Character strings with concatenation

The set of all strings over an alphabet \(\Sigma\), denoted \(\Sigma^*\), forms a monoid under string concatenation.

- Operation: concatenate \(u\) with \(v\), written \(uv\).
- Identity: empty string \(\varepsilon\).
- Associativity: \((uv)w=u(vw)\).

For example, let \(u=\text{ab}\), \(v=\text{c}\), \(w=\text{de}\). Then:

\[
(uv)w=u(vw)=\text{abcde}
\]

Concatenation is not commutative in general: \(\text{ab}\cdot\text{cd}\) differs from \(\text{cd}\cdot\text{ab}\).

Associativity allows splitting a string into segments, processing each segment, and then joining the results in the same order. This is the basis for certain reductions and parallel processing.

### 11.2. Functions with composition

The set of functions from a set \(X\) to itself forms a monoid under composition:

\[
(f\circ g)(x)=f(g(x))
\]

The identity element is the identity function \(id_X(x)=x\). Composition is associative:

\[
(f\circ g)\circ h=f\circ(g\circ h)
\]

Not every function has an inverse, so this structure is usually a monoid rather than a group. If we take only bijective functions from \(X\) to \(X\), we obtain the permutation group.

This model appears in data transformation chains, processing pipelines, and finite-state machines.

## 12. Semirings in graph algorithms

A **semiring** is a structure with two operations, usually denoted \(\oplus\) and \(\otimes\), with appropriate associativity, distributivity, and identity elements. Under the common convention:

- \((S,\oplus,0)\) is a commutative monoid.
- \((S,\otimes,1)\) is a monoid.
- \(\otimes\) distributes over \(\oplus\).
- \(0\) is absorbing with respect to \(\otimes\): \(0\otimes a=a\otimes0=0\).

A semiring does not require every element to have an inverse. This allows modeling computations where "addition" and "multiplication" carry meanings different from ordinary arithmetic.

### 12.1. Boolean semiring for reachability

Consider:

\[
S=\{false,true\}
\]

with:

\[
a\oplus b=a\vee b,\qquad
a\otimes b=a\wedge b
\]

The zero element of \(\oplus\) is false; the identity element of \(\otimes\) is true.

When multiplying matrices over the Boolean semiring, OR combines alternative paths, while AND represents that consecutive edges both exist. If \(A\) is the adjacency matrix of a graph, the \((i,j)\) entry of \(A^k\) equals true when there exists a walk of length exactly \(k\) from vertex \(i\) to vertex \(j\).

Consequently, Boolean matrix multiplication can be used to compute reachability relations by number of steps.

### 12.2. Min-plus semiring for shortest paths

Consider the set:

\[
S=\mathbb{R}\cup\{+\infty\}
\]

with two operations:

\[
a\oplus b=\min(a,b)
\]

\[
a\otimes b=a+b
\]

The zero element of \(\oplus\) is \(+\infty\), because \(\min(a,+\infty)=a\). The identity element of \(\otimes\) is 0, because \(a+0=a\).

In min-plus matrix multiplication, the corresponding formula is:

\[
(C)_{ij}=\min_k(A_{ik}+B_{kj})
\]

It finds the minimum cost of a two-segment path: from \(i\) to \(k\), and then from \(k\) to \(j\).

This is the algebraic foundation of shortest-path algorithms based on dynamic programming and matrix multiplication. When used for path problems, conditions on weights and negative cycles must be examined separately to ensure the optimal value is well-defined.

## 13. Homomorphisms: preserving structure when changing representations

A **homomorphism** is a mapping between two algebraic structures that preserves the corresponding operations.

For two groups \((G,\circ)\), \((H,\star)\), a mapping:

\[
\phi:G\to H
\]

is a group homomorphism if:

\[
\phi(a\circ b)=\phi(a)\star\phi(b)
\]

for all \(a,b\in G\).

This property allows translating a computation in the source structure to the target structure while preserving the corresponding result.

For example, the mapping:

\[
\phi:\mathbb{Z}\to\mathbb{Z}_m,\qquad
\phi(a)=[a]
\]

preserves addition:

\[
\phi(a+b)=[a+b]=[a]+[b]
\]

This is the mapping from integers to residue classes modulo \(m\). It allows performing computations in a finite set while preserving the corresponding additive relationship.

### 13.1. Homomorphisms and operation-preserving computation

An encryption scheme is homomorphic with respect to an operation if combining ciphertexts using the corresponding operation yields a decryption result equivalent to performing the operation on plaintexts.

In abstract form, omitting randomization and ciphertext representation, the operation-preservation property is written:

\[
E(a\circ b)=E(a)\star E(b)
\]

where \(E\) is encryption, \(\circ\) is the operation on plaintexts, and \(\star\) is the corresponding operation on ciphertexts. When the cryptosystem satisfies correctness, decrypting the right-hand side recovers \(a\circ b\).

Certain homomorphic encryption schemes allow performing addition or multiplication on encrypted data without decrypting first. This property is useful for computing on protected data, yet one must distinguish:

- Preserving an operation is an algebraic property.
- Confidentiality, tamper resistance, and threat models are separate security requirements.
- Not every homomorphism produces a secure cryptosystem.

## 14. Summary of structures and applications

| Problem | Algebraic structure | Core operations | Why it fits |
|---|---|---|---|
| Diffie–Hellman key agreement | Finite cyclic group | Group exponentiation | Both parties compute the same \(g^{ab}\) from public values |
| RSA | Modular ring and group of invertible elements | Modular exponentiation, modular inverse | Correctness relies on modular arithmetic and the Chinese Remainder Theorem |
| Reed–Solomon error-correcting codes | Finite field | Addition, multiplication, division | Polynomial interpolation and solving linear systems |
| CRC and cyclic codes | Polynomial ring over \(GF(2)\) | Polynomial addition, multiplication, division | Representing bit strings as polynomials |
| Graphics and linear transformations | Field, vector space, matrix group | Vector addition, matrix multiplication | Transformations can be composed and inverted |
| String processing | Monoid | String concatenation | Associativity and empty string as identity |
| Shortest paths | Min-plus semiring | min and addition | Combining segment costs and choosing the cheapest path |
| Reachability | Boolean semiring | OR and AND | Combining path choices and edge conditions |

The table shows that the same computational problem can be viewed as computation over an abstract structure. Once the structure is identified, general theorems and algorithms can be applied instead of redesigning every transformation from scratch.

## 15. Procedure for choosing an algebraic structure for a problem

When modeling a problem, follow this sequence:

1. **Identify the objects:** are elements numbers, residue classes, vectors, matrices, strings, polynomials, or states?
2. **Identify the operations:** does the problem need addition, multiplication, composition, min/max, or some transformation?
3. **Check closure:** does the result of an operation stay in the set?
4. **Check associativity:** can operations be regrouped to split work or process in parallel?
5. **Find the identity:** is there an element that leaves results unchanged when combined?
6. **Check inverses:** can the operation be inverted for all elements or only a subset?
7. **Check distributivity:** if there are two operations, how do they interact?
8. **Choose the minimal fitting structure:** group, ring, field, monoid, or semiring.
9. **Prove correctness:** explain why the operations in the model accurately reflect the problem's actions.
10. **Examine application limits:** what the axioms guarantee and what they do not guarantee, especially regarding cryptographic security or performance requirements.

For example, if adding and multiplying residue classes modulo \(m\) are needed, \(\mathbb{Z}_m\) is a ring. If dividing by every nonzero element is needed, \(m\) must be prime so that \(\mathbb{Z}_m\) is a field. If only multiplying and inverting invertible elements is needed, use the group \(\mathbb{Z}_m^\times\).

## 16. Common mistakes

1. **Confusing a ring with a field:** in a ring, a nonzero element may have no multiplicative inverse.
2. **Assuming \(\mathbb{Z}_m\) is always a field:** \(\mathbb{Z}_m\) is a field only when \(m\) is prime.
3. **Using a modular inverse when the GCD is not 1:** \([a]\) is invertible modulo \(m\) if and only if \(\gcd(a,m)=1\).
4. **Confusing an additive group with a multiplicative group:** the identity element and inverses depend on the operation under consideration.
5. **Assuming every transformation has an inverse:** arbitrary functions form a monoid under composition; only bijections have inverses.
6. **Confusing CRC with encryption:** CRC detects transmission errors, does not keep secrets, and does not authenticate the sender.
7. **Assuming homomorphic property automatically guarantees security:** operation preservation is an algebraic property, not a substitute for a security proof.
8. **Assuming a field when the structure is only a ring:** algorithms using division must check that inverses exist.
9. **Ignoring graph algorithm preconditions:** min-plus describes cost combination, yet negative cycles can prevent the shortest-path problem from having a finite value.
10. **Not specifying the operation clearly:** the same set can form a group, ring, or field depending on the chosen operations and satisfied axioms.

## 17. Self-check exercises

**Exercise 1.** In \(\mathbb{Z}_{10}\), does the residue class \([3]\) have a multiplicative inverse? If so, find the inverse.

**Answer:** Yes, because \(\gcd(3,10)=1\). We have \(3\cdot7=21\equiv1\pmod{10}\), so \([3]^{-1}=[7]\).

**Exercise 2.** Why is \(\mathbb{Z}_8\) not a field?

**Answer:** Because there are two nonzero elements \([2]\) and \([4]\) yet \([2][4]=[0]\). Hence \([2]\) has no multiplicative inverse.

**Exercise 3.** In Diffie–Hellman, why do both parties compute the same key?

**Answer:** Because group exponentiation gives \((g^b)^a=g^{ba}=g^{ab}=(g^a)^b\).

**Exercise 4.** The set of strings over a finite alphabet forms a monoid under concatenation. What is the identity element?

**Answer:** The empty string \(\varepsilon\), because concatenating the empty string to the beginning or end of a string leaves it unchanged.

**Exercise 5.** In the min-plus semiring, what are the two operations and their corresponding identity elements?

**Answer:** The semiring addition is \(\min\), with zero element \(+\infty\); the semiring multiplication is arithmetic addition, with identity element 0.

## Conclusion

Algebraic structures provide a common language to model operations in cryptography and computation. Groups describe invertible transformations and underpin Diffie–Hellman; modular rings and groups of invertible elements support RSA; finite fields provide operations for error-correcting codes and linear algebra; polynomial rings support CRC; monoids describe concatenation and composition; semirings help build shortest-path and reachability algorithms.

When applying them, one must accurately identify the element set, operations, and satisfied axioms. In particular, one must not assume every nonzero element has an inverse in a ring, or treat algebraic correctness as sufficient proof of cryptographic security. Choosing the right structure helps prove that computations are valid, reuse theorems, and design algorithms on a clear mathematical foundation.
