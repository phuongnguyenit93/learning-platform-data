# Spectral methods and matrix powers in iterative processes

## 1. Why are eigenvalues important in iterative processes?

Many algorithms and systems update their state by repeatedly applying the same transformation. For example:

- A numerical algorithm repeatedly updates an approximate solution of a system of equations.
- A simulation model updates the state of a system across time steps.
- A Markov chain updates the state distribution after each transition.
- Iterative graph algorithms propagate information or count walks of increasing length.

A basic linear process has the form

\[
\boxed{x_{k+1}=Ax_k,}
\]

where \(x_k\) is the state at step \(k\), and \(A\) is a fixed transition matrix. After \(k\) steps,

\[
\boxed{x_k=A^kx_0.}
\]

Therefore, to understand how the state changes as the number of steps grows, we need to understand the matrix powers \(A^k\). Eigenvalues and eigenvectors provide directions on which the transformation acts by multiplying by a simple scalar. They allow analyzing amplification, decay, and stability of the iterative process.

## 2. Matrix powers acting on eigenvectors

If \(v\ne0\) is an eigenvector of \(A\) corresponding to eigenvalue \(\lambda\), then

\[
Av=\lambda v.
\]

Applying \(A\) one more time:

\[
A^2v=A(Av)=A(\lambda v)=\lambda Av=\lambda^2v.
\]

Repeating the argument, for every integer \(k\ge0\),

\[
\boxed{A^kv=\lambda^kv.}
\]

Thus, along the eigendirection \(v\), the matrix power simply multiplies that component by \(\lambda^k\).

Meaning of \(\lambda^k\):

- If \(|\lambda|<1\), the component along the eigendirection gradually decays toward 0.
- If \(|\lambda|>1\), the component along the eigendirection grows exponentially if the initial coefficient is nonzero.
- If \(\lambda=1\), the component is kept unchanged.
- If \(\lambda=-1\), the component reverses sign at each step while keeping its magnitude.
- If \(|\lambda|=1\) and \(\lambda\) is complex, the component can rotate in phase without decreasing in magnitude.

For a state composed of multiple eigendirections, each component evolves according to its corresponding eigenvalue. Therefore, the eigenvalue with the largest modulus usually dominates the long-term behavior of the process.

## 3. Analyzing powers when a matrix is diagonalizable

An \(n\times n\) square matrix \(A\) is called **diagonalizable** if there exist an invertible matrix \(P\) and a diagonal matrix \(D\) such that

\[
\boxed{A=PDP^{-1}.}
\]

The columns of \(P\) are linearly independent eigenvectors of \(A\); the entries on the diagonal of \(D\) are the corresponding eigenvalues:

\[
D=\operatorname{diag}(\lambda_1,\ldots,\lambda_n).
\]

By associativity of matrix multiplication,

\[
\begin{aligned}
A^2&=(PDP^{-1})(PDP^{-1})
=PD^2P^{-1},\\
A^3&=PD^3P^{-1}.
\end{aligned}
\]

In general:

\[
\boxed{A^k=PD^kP^{-1}.}
\]

Because \(D\) is a diagonal matrix,

\[
D^k=\operatorname{diag}
(\lambda_1^k,\ldots,\lambda_n^k).
\]

We can compute powers of \(A\) by raising each eigenvalue to the \(k\)-th power, and then converting back to the original coordinate system using \(P\) and \(P^{-1}\).

### 3.1. Decomposing the state along eigendirections

If \(A\) is diagonalizable and \(v_1,\ldots,v_n\) is an eigenbasis, any initial state can be written as

\[
x_0=c_1v_1+\cdots+c_nv_n.
\]

After \(k\) steps:

\[
\boxed{
x_k=A^kx_0
=\sum_{i=1}^{n}c_i\lambda_i^kv_i.
}
\]

The coefficient \(c_i\) indicates how much component the initial state has along the \(i\)-th eigendirection. The eigenvalue \(\lambda_i\) determines whether that component is amplified, preserved, or attenuated over steps.

If \(c_i=0\), the corresponding eigendirection does not appear in the initial state and does not contribute to the iterative process, even if its eigenvalue has large modulus.

## 4. Example: an iterative process converging to the zero state

Consider

\[
A=
\begin{bmatrix}
0.7&0.2\\
0.2&0.7
\end{bmatrix},
\qquad
x_0=
\begin{bmatrix}
2\\0
\end{bmatrix}.
\]

The matrix \(A\) is symmetric. Two orthonormal eigenvectors are

\[
v_1=\frac1{\sqrt2}
\begin{bmatrix}1\\1\end{bmatrix},
\qquad
v_2=\frac1{\sqrt2}
\begin{bmatrix}1\\-1\end{bmatrix}.
\]

We can verify that

\[
Av_1=0.9v_1,\qquad
Av_2=0.5v_2.
\]

Therefore, the eigenvalues are

\[
\lambda_1=0.9,\qquad\lambda_2=0.5.
\]

The initial state can be written as

\[
x_0=
\begin{bmatrix}1\\1\end{bmatrix}
+
\begin{bmatrix}1\\-1\end{bmatrix}.
\]

After \(k\) steps:

\[
\boxed{
x_k=
0.9^k
\begin{bmatrix}1\\1\end{bmatrix}
+
0.5^k
\begin{bmatrix}1\\-1\end{bmatrix}.
}
\]

Both coefficients approach 0, so

\[
\lim_{k\to\infty}x_k=0.
\]

The component along \(v_1\) decays more slowly because \(0.9\) is closer to 1 than \(0.5\) is. When \(k\) is sufficiently large, the direction \(v_1\) dominates the direction of \(x_k\), even though the length of the entire state still approaches 0.

This example shows that the spectrum of the matrix simultaneously describes the decay rate and the dominant direction of the iterative process.

## 5. Spectral radius and convergence condition for matrix powers

The **spectral radius** of a square matrix \(A\) is the largest modulus among its eigenvalues:

\[
\boxed{
\rho(A)=\max_i|\lambda_i|.
}
\]

A fundamental result in linear algebra is

\[
\boxed{
A^k\longrightarrow0
\quad\Longleftrightarrow\quad
\rho(A)<1.
}
\]

Here, \(A^k\to0\) means every entry of the matrix power approaches 0; in a finite-dimensional space, this is equivalent to convergence in any matrix norm.

### 5.1. Case of a diagonalizable matrix

If \(A=PDP^{-1}\), then

\[
A^k=PD^kP^{-1}.
\]

When \(\rho(A)<1\), every \(|\lambda_i|<1\), so each diagonal entry \(\lambda_i^k\) approaches 0. Therefore \(D^k\to0\), implying \(A^k\to0\).

Conversely, if there is an eigenvalue \(\lambda\) with \(|\lambda|\ge1\) and eigenvector \(v\ne0\), then

\[
A^kv=\lambda^kv
\]

does not approach 0. Hence \(A^k\) cannot converge to the zero matrix.

### 5.2. Non-diagonalizable matrices

The condition \(\rho(A)<1\) remains sufficient and necessary even when \(A\) is not diagonalizable. This can be understood through Jordan form: powers of a Jordan block contain terms of the form

\[
k^r\lambda^{k-r}
\]

with finite \(r\). If \(|\lambda|<1\), the polynomial terms in \(k\) are still dominated by the exponential decay, so they approach 0.

Therefore, one does not need to assume the matrix is diagonalizable to use the spectral radius criterion. Diagonalization only makes the calculation and explanation more intuitive.

### 5.3. Reading results via spectral radius

| Spectral radius | Behavior of \(A^k\) | Common meaning |
|---|---|---|
| \(\rho(A)<1\) | \(A^k\to0\) | All free components decay |
| \(\rho(A)>1\) | \(A^k\) cannot approach 0 | Some direction can be amplified |
| \(\rho(A)=1\) | Must check structure of eigenvalues on the unit circle | May oscillate, stay constant, or grow polynomially |

When \(\rho(A)>1\), not every initial state necessarily diverges. A state lying entirely in the stable subspace can still converge. However, there exists at least one eigendirection or invariant subspace with a growing component.

## 6. Matrices with Jordan blocks and the role of geometric multiplicity

Not every matrix has enough independent eigenvectors to diagonalize. When an eigenvalue has algebraic multiplicity greater than geometric multiplicity, Jordan form helps describe its powers.

Consider the Jordan block

\[
J=
\begin{bmatrix}
r&1\\
0&r
\end{bmatrix},
\qquad r\ne0.
\]

We have

\[
\boxed{
J^k=
\begin{bmatrix}
r^k&kr^{k-1}\\
0&r^k
\end{bmatrix}.
}
\]

Besides the \(r^k\) terms, the term \(kr^{k-1}\) appears. Therefore, iterative behavior depends not only on the eigenvalues but also on the structure of Jordan blocks.

- If \(|r|<1\), both \(r^k\) and \(kr^{k-1}\) approach 0.
- If \(|r|=1\), the off-diagonal entry has magnitude \(k\), so the powers are unbounded.
- If \(r=0\), this Jordan block is a nilpotent matrix and \(J^2=0\).

Therefore, when there are eigenvalues on the unit circle \(|\lambda|=1\), one must check geometric multiplicity and Jordan blocks. A unit-circle eigenvalue with enough independent eigenvectors can create oscillation or a constant component; a Jordan block larger than 1 can create polynomial growth.

## 7. Stability of discrete linear systems

Consider the linear dynamical system

\[
\boxed{x_{k+1}=Ax_k.}
\]

The equilibrium state \(x=0\) is always a fixed point. We want to know whether, if the initial state deviates from 0, the deviation will shrink, stay the same, or grow.

- If \(\rho(A)<1\), every initial state approaches 0. The equilibrium 0 is asymptotically stable.
- If \(\rho(A)>1\), the system is unstable in the sense that some initial states are amplified.
- If \(\rho(A)=1\), one must inspect eigenvalues on the unit circle and the Jordan structure; one cannot conclude from the spectral radius alone.

In the case \(\rho(A)=1\), if all Jordan blocks corresponding to eigenvalues of modulus 1 have size 1, the corresponding components can preserve magnitude or oscillate without polynomial growth. If a Jordan block larger than 1 appears on the unit circle, powers can grow unboundedly.

### 7.1. Systems with constant input and fixed points

A more general iterative process is

\[
\boxed{x_{k+1}=Ax_k+b,}
\]

where \(b\) is a fixed vector.

A fixed point \(x^*\) satisfies

\[
x^*=Ax^*+b.
\]

If \(I-A\) is invertible, the unique fixed point is

\[
\boxed{x^*=(I-A)^{-1}b.}
\]

Set the error \(e_k=x_k-x^*\). Then:

\[
\begin{aligned}
e_{k+1}
&=x_{k+1}-x^*\\
&=Ax_k+b-(Ax^*+b)\\
&=A(x_k-x^*)\\
&=Ae_k.
\end{aligned}
\]

Hence

\[
\boxed{e_k=A^ke_0.}
\]

If \(\rho(A)<1\), we have \(A^k\to0\), so \(e_k\to0\) and \(x_k\to x^*\) for every initial state. This condition also guarantees \(I-A\) is invertible because 1 is not an eigenvalue of \(A\).

If \(\rho(A)\ge1\), some processes may still converge for special initial states, yet convergence is no longer guaranteed for all initial states.

### 7.2. Example: iterating to find a fixed point

Given

\[
A=
\begin{bmatrix}
0.7&0.2\\
0.2&0.7
\end{bmatrix},
\qquad
b=
\begin{bmatrix}
1\\0
\end{bmatrix}.
\]

From the previous example, the eigenvalues of \(A\) are \(0.9\) and \(0.5\), so \(\rho(A)=0.9<1\).

The fixed point satisfies

\[
(I-A)x^*=b,
\]

or

\[
\begin{bmatrix}
0.3&-0.2\\
-0.2&0.3
\end{bmatrix}
\begin{bmatrix}
x_1^*\\x_2^*
\end{bmatrix}
=
\begin{bmatrix}1\\0\end{bmatrix}.
\]

Solving the system gives

\[
x^*=
\begin{bmatrix}
6\\4
\end{bmatrix}.
\]

Because the error satisfies \(e_k=A^ke_0\) and \(A^k\to0\), every initial state converges to \((6,4)^T\).

## 8. Matrix geometric series

When \(\rho(A)<1\), the matrix sum

\[
I+A+A^2+\cdots
\]

converges. From the finite identity

\[
(I-A)(I+A+\cdots+A^m)=I-A^{m+1},
\]

letting \(m\to\infty\), we have \(A^{m+1}\to0\). Therefore,

\[
(I-A)\sum_{k=0}^{\infty}A^k=I.
\]

Similarly on the other side, so

\[
\boxed{
(I-A)^{-1}=\sum_{k=0}^{\infty}A^k
\qquad\text{when }\rho(A)<1.
}
\]

This is the matrix geometric series, analogous to the scalar formula \(1/(1-r)=1+r+r^2+\cdots\) when \(|r|<1\).

One application is representing the fixed point:

\[
x^*=(I-A)^{-1}b
=\sum_{k=0}^{\infty}A^kb.
\]

Each term \(A^kb\) can be interpreted as the contribution of input \(b\) after \(k\) actions of the system. More distant contributions diminish when the spectral radius is less than 1.

This series also appears in feedback models, linear propagation models, and computations on weighted graphs.

## 9. Application in iterative algorithms for solving linear systems

Some numerical methods solve the system

\[
Mx=c
\]

by generating a sequence of approximations \(x_0,x_1,\ldots\). Many methods can be written in the form

\[
\boxed{x_{k+1}=Bx_k+d.}
\]

For example, the Jacobi and Gauss–Seidel methods produce an iteration matrix \(B\) and a vector \(d\) from a splitting of the coefficient matrix.

If \(x^*\) is the fixed solution of the iteration, the error \(e_k=x_k-x^*\) satisfies

\[
e_{k+1}=Be_k,\qquad e_k=B^ke_0.
\]

Therefore, the condition

\[
\boxed{\rho(B)<1}
\]

guarantees the method converges to the solution from every initial guess.

A simpler sufficient condition to check is finding a matrix norm satisfying

\[
\|B\|<1.
\]

Since \(\rho(B)\le\|B\|\), this condition implies \(\rho(B)<1\). However, this is only a sufficient condition; it is possible that \(\|B\|\ge1\) in a particular norm yet \(\rho(B)<1\), in which case the method still converges.

Therefore, when evaluating an iterative algorithm, the spectral radius usually gives a sharper criterion than a single norm check.

## 10. Application: power iteration for finding the dominant eigenvalue

**Power iteration** uses repeated matrix multiplication to estimate the eigenvalue with largest modulus and its corresponding eigenvector.

Starting from a nonzero vector \(x_0\), perform:

\[
y_{k+1}=Ax_k,
\qquad
x_{k+1}=\frac{y_{k+1}}{\|y_{k+1}\|}.
\]

Normalization prevents the vector magnitude from growing or shrinking too quickly. The direction of the vector is kept to track the dominant eigendirection.

Suppose \(A\) is diagonalizable, has a real dominant eigenvalue \(\lambda_1\) satisfying

\[
|\lambda_1|>|\lambda_2|\ge\cdots\ge|\lambda_n|,
\]

and the initial vector has a nonzero component along the eigenvector \(v_1\). Then, under standard conditions, the direction of \(A^kx_0\) approaches the direction of \(v_1\). The convergence rate is typically governed by the ratio

\[
\boxed{\left|\frac{\lambda_2}{\lambda_1}\right|^k.}
\]

The smaller this ratio, the faster the dominant direction is usually identified. If the two largest eigenvalues have the same modulus, or the initial component along the dominant direction is 0, the method may fail to converge to a unique eigendirection.

If \(\lambda_1<0\), unnormalized vectors may flip sign across steps; the undirected line still approaches the eigenline. For complex dominant eigenvalues, real directions may rotate and standard normalization does not necessarily converge.

### 10.1. Example: finding the dominant eigendirection

Consider

\[
A=
\begin{bmatrix}
5&0\\
0&2
\end{bmatrix},
\qquad
x_0=
\begin{bmatrix}1\\1\end{bmatrix}.
\]

We have

\[
A^kx_0=
\begin{bmatrix}
5^k\\2^k
\end{bmatrix}
=5^k
\begin{bmatrix}
1\\(2/5)^k
\end{bmatrix}.
\]

As \(k\to\infty\), \((2/5)^k\to0\). After normalization,

\[
x_k\longrightarrow
\begin{bmatrix}1\\0\end{bmatrix}.
\]

The vector \((1,0)^T\) is an eigenvector corresponding to the dominant eigenvalue 5. The ratio between the remaining eigenvalue and the dominant eigenvalue is \(2/5\), so the directional deviation decreases exponentially at this rate in this simple example.

### 10.2. Estimating eigenvalues with the Rayleigh quotient

For a real symmetric matrix and a vector \(x\ne0\), the **Rayleigh quotient** is

\[
\boxed{
R_A(x)=\frac{x^TAx}{x^Tx}.
}
\]

If \(x\) is an eigenvector then \(R_A(x)\) is precisely the corresponding eigenvalue. When power iteration produces a vector close to the dominant eigendirection, the Rayleigh quotient of that vector gives an estimate of the dominant eigenvalue.

For symmetric matrices, eigenvectors can be chosen orthonormal and all eigenvalues are real. Therefore, power iteration together with the Rayleigh quotient is a foundational tool in spectral algorithms, including some methods for computing principal components in data analysis.

## 11. Application: Markov chains and stationary distributions

A finite Markov chain can be described by a state transition matrix. Using the row-stochastic matrix convention \(P\), each entry

\[
P_{ij}=P(X_{k+1}=j\mid X_k=i)
\]

is the probability of transitioning from state \(i\) to state \(j\). Each row of \(P\) sums to 1.

If \(\pi_k\) is a row vector representing the state distribution at step \(k\), we have

\[
\boxed{\pi_{k+1}=\pi_kP,\qquad
\pi_k=\pi_0P^k.}
\]

A distribution \(\pi\) is called a **stationary distribution** if

\[
\boxed{\pi P=\pi.}
\]

Therefore, the stationary distribution is a left eigenvector corresponding to eigenvalue 1. Equivalently, \(\pi^T\) is an eigenvector of \(P^T\) corresponding to eigenvalue 1.

For a finite, irreducible, and aperiodic Markov chain, there is a unique stationary distribution and the distribution from any initial state converges to that distribution. From the spectral viewpoint, eigenvalue 1 is the unique dominant simple eigenvalue, while all other eigenvalues have modulus strictly less than 1.

### 11.1. Two-state Markov chain example

Consider the transition matrix

\[
P=
\begin{bmatrix}
0.8&0.2\\
0.3&0.7
\end{bmatrix}.
\]

Each row sums to 1. Let \(\pi=(a,1-a)\) be the stationary distribution. The condition \(\pi P=\pi\) gives

\[
0.8a+0.3(1-a)=a.
\]

Solving yields \(a=0.6\), so

\[
\boxed{\pi=(0.6,\ 0.4).}
\]

The eigenvalues of \(P\) are 1 and 0.5. Eigenvalue 1 corresponds to the stationary distribution; eigenvalue 0.5 describes how the deviation component away from the stationary distribution decays across steps.

Because every entry of \(P\) is positive, the chain is irreducible and aperiodic. Therefore, for every initial distribution \(\pi_0\),

\[
\pi_0P^k\longrightarrow(0.6,\ 0.4).
\]

### 11.2. Why can periodicity hinder convergence?

Consider a two-state Markov chain that always alternates:

\[
P=
\begin{bmatrix}
0&1\\
1&0
\end{bmatrix}.
\]

The stationary distribution is \((1/2,1/2)\), yet starting at the first state makes the distribution alternate between \((1,0)\) and \((0,1)\). It does not converge step-by-step to the stationary distribution.

The matrix has eigenvalues \(1\) and \(-1\). The eigenvalue \(-1\) has modulus 1 so its corresponding component does not decay; it flips sign at each step. This is a direct example showing that the presence of an eigenvalue other than 1 with modulus 1 can cause oscillation instead of convergence.

## 12. Spectral applications of the adjacency matrix in graphs

For a finite graph, the adjacency matrix \(A\) describes the edges between vertices. The entry \((A^k)_{ij}\) counts the number of walks consisting of exactly \(k\) edges from vertex \(i\) to vertex \(j\), in an unweighted graph when each edge is counted with multiplicity.

Therefore,

\[
\mathbf 1^TA^k\mathbf 1
\]

counts the total number of walks of length \(k\) between all pairs of vertices, where \(\mathbf 1\) is the all-ones vector of appropriate size.

The eigenvalues of \(A\) provide information about the growth rate of the number of walks as \(k\) increases. In particular, the spectral radius usually determines the exponential growth rate at leading order, while multiplicities and spectral structure determine the coefficients and oscillation phenomena.

For undirected graphs, the adjacency matrix is symmetric so it has real eigenvalues and an orthonormal eigenbasis. Spectral properties are used to analyze network structure, connectivity, and graph algorithms.

If a graph is periodic, there may appear multiple eigenvalues with modulus equal to the spectral radius. Then the number of walks by length can oscillate with parity or the graph's period. Therefore, one should not only look at the largest eigenvalue while ignoring other eigenvalues of the same modulus.

## 13. Matrix norms, convergence rate, and transient growth

The spectral radius describes long-term behavior, yet it does not always tell whether a specific iteration step immediately decreases the magnitude.

If \(A\) is diagonalizable, \(A=PDP^{-1}\), we have a bound in a compatible norm:

\[
\|A^k\|
\le \|P\|\,\|P^{-1}\|\,\|D^k\|.
\]

For the spectral norm of the diagonal matrix,

\[
\|D^k\|_2=\rho(A)^k.
\]

Therefore,

\[
\|A^k\|_2
\le \kappa_2(P)\rho(A)^k,
\]

where \(\kappa_2(P)=\|P\|_2\|P^{-1}\|_2\) is the condition number of the eigenvector matrix. If \(P\) has a large condition number, this bound can be loose and the process may need many steps before exhibiting its asymptotic decay rate.

### 13.1. Transient growth of non-normal matrices

A matrix can have all eigenvalues inside the unit disk yet still amplify certain vectors during the first few steps. Example:

\[
A=
\begin{bmatrix}
0.9&10\\
0&0.8
\end{bmatrix}.
\]

The eigenvalues are 0.9 and 0.8, so \(\rho(A)=0.9<1\) and \(A^k\to0\). However,

\[
A
\begin{bmatrix}0\\1\end{bmatrix}
=
\begin{bmatrix}10\\0.8\end{bmatrix},
\]

has much larger length than the initial vector. The process can grow transiently before eventually decaying toward 0.

This phenomenon often occurs in **non-normal** matrices, i.e. \(AA^T\ne A^TA\) in the real case. When evaluating numerical algorithms or control systems, one must consider both long-term convergence speed and temporary error amplification.

## 14. Procedure for analyzing an iterative process

When tasked with analyzing \(x_{k+1}=Ax_k\) or \(x_{k+1}=Ax_k+b\), one can proceed in sequence:

1. Identify the iteration matrix \(A\), initial state \(x_0\), and input \(b\) if present.
2. Find the eigenvalues and eigenvectors, or use suitable numerical methods if the matrix is large.
3. Compute the spectral radius \(\rho(A)=\max_i|\lambda_i|\).
4. If the matrix is diagonalizable, express the initial state in the eigenbasis and write \(A^k\).
5. If non-diagonalizable, examine Jordan form or use the spectral radius theorem.
6. For affine iteration, solve the fixed-point equation \((I-A)x^*=b\) if \(I-A\) is invertible.
7. Analyze the error \(e_k=A^ke_0\) to conclude convergence or stability.
8. If \(\rho(A)=1\), check geometric multiplicities and Jordan blocks of eigenvalues on the unit circle.
9. If actual speed needs assessment, also inspect matrix norms, eigenvector basis conditioning, and potential transient growth.

For numerical iterative methods, one should distinguish three questions: does the process converge, to which point does it converge, and how fast does it converge. The spectral radius mainly answers the first question; fixed-point analysis answers the second; dominant eigenvalue ratios and matrix norms assist with the third.

## 15. Common misconceptions

- **Thinking the algebraically largest eigenvalue always dominates:** the rate of powers depends on the modulus \(|\lambda|\), not just the value \(\lambda\).
- **Thinking \(\rho(A)<1\) requires the matrix to be diagonalizable:** the condition that the spectral radius is less than 1 still guarantees \(A^k\to0\) for any finite-dimensional matrix.
- **Concluding \(\rho(A)>1\) makes every state diverge:** there may exist an initial state with no component along unstable directions that still converges.
- **Ignoring the case \(\rho(A)=1\):** one must examine eigenvalues on the unit circle and the Jordan structure.
- **Thinking a matrix norm always decreases if the spectral radius is less than 1:** non-normal matrices can cause transient amplification.
- **Mistakenly thinking eigenvectors must have positive eigenvalues:** eigenvalues can be negative or complex; signs and phases affect orientation across steps.
- **Confusing stationary distribution with convergence of every Markov chain:** irreducibility and aperiodicity are important conditions to guarantee convergence from every initial state.
- **Using power iteration without considering initial components:** if the initial vector has no component along the dominant eigendirection, the algorithm cannot discover that direction from iteration.

## 16. Self-check exercises

**Exercise 1.** If \(Av=\lambda v\), prove \(A^kv=\lambda^kv\) for every integer \(k\ge0\).

**Exercise 2.** A matrix \(A\) has eigenvalues \(0.8\), \(-0.5\), and \(1.1\). Compute the spectral radius and state whether \(A^k\) can converge to the zero matrix.

**Exercise 3.** Given \(A=PDP^{-1}\), with \(D=\operatorname{diag}(0.5,0.2)\). Write \(A^k\) in terms of \(P,D\) and describe the limit as \(k\to\infty\).

**Exercise 4.** Consider the process \(x_{k+1}=Ax_k+b\). Prove that if \(x^*\) is a fixed point, then the error \(e_k=x_k-x^*\) satisfies \(e_k=A^ke_0\).

**Exercise 5.** A matrix has a unique dominant eigenvalue \(\lambda_1=5\), next eigenvalue \(\lambda_2=2\), and the initial vector has a nonzero component along the dominant eigenvector. Which number usually governs the convergence rate toward the dominant eigendirection?

**Exercise 6.** A Markov chain has a transition matrix with eigenvalues 1 and \(-1\). Why can the component corresponding to \(-1\) prevent the distribution from converging step-by-step?

**Exercise 7.** A non-normal matrix has spectral radius less than 1. Can one conclude that the norm \(\|Ax\|\) is smaller than \(\|x\|\) for all \(x\ne0\) right at the first step? Explain.

**Exercise 8.** State the spectral condition guaranteeing that a linear iterative method \(x_{k+1}=Bx_k+d\) converges to the fixed point from every initial state.

**Check answers:**

- Exercise 1: Use induction. For \(k=0\), \(A^0v=v=\lambda^0v\). If \(A^kv=\lambda^kv\), then
  \[
  A^{k+1}v=A(A^kv)=A(\lambda^kv)=\lambda^kAv=\lambda^{k+1}v.
  \]

- Exercise 2:
  \[
  \rho(A)=\max(0.8,0.5,1.1)=1.1.
  \]
  Because the spectral radius is greater than 1, \(A^k\) does not converge to the zero matrix.

- Exercise 3:
  \[
  A^k=PD^kP^{-1}
  =P
  \begin{bmatrix}
  0.5^k&0\\
  0&0.2^k
  \end{bmatrix}
  P^{-1}.
  \]
  Both eigenvalues have modulus less than 1 so \(D^k\to0\), hence \(A^k\to0\).

- Exercise 4:
  \[
  e_{k+1}=x_{k+1}-x^*
  =Ax_k+b-(Ax^*+b)
  =A(x_k-x^*)=Ae_k.
  \]
  Iterating gives \(e_k=A^ke_0\).

- Exercise 5: The ratio \(|\lambda_2/\lambda_1|^k=(2/5)^k\).

- Exercise 6: Because \((-1)^k\) alternates between 1 and -1, the component along that eigendirection reverses sign at each step without decaying. The distribution may oscillate between states rather than converge.

- Exercise 7: No. Spectral radius less than 1 only guarantees powers \(A^k\) approach 0 as \(k\) increases. A non-normal matrix can amplify certain vectors in the first step or first few steps.

- Exercise 8: The condition is \(\rho(B)<1\). Then \(B^k\to0\), and the deviation from the fixed point approaches 0 for every initial state.

The spectrum of a matrix governs how state components change across iterations. Matrix powers turn each eigendirection into a multiplicative process according to \(\lambda^k\); the spectral radius gives the long-term convergence criterion, while Jordan structure and non-normality explain boundary cases and transient growth. These principles are the foundation for analyzing numerical algorithms, dynamical systems, Markov chains, power iteration, and graph models.