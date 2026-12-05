# Systems of recurrences and matrix representations

In **Computer Science Mathematical Foundations**, a system of recurrences describes how the state of a process changes from one step to the next. An algorithm may update multiple quantities simultaneously; each value at the new step depends on one or more values at the previous step. When the dependency rules are linear with constant coefficients, we can group the quantities into a vector and represent all the rules using matrix multiplication.

This representation turns multiple recurrence equations into a single compact vector equation. Afterward, the state at step \(n\) is computed using matrix powers. This technique is especially useful when finding the state at a very large index, analyzing the Fibonacci sequence, modeling state transitions, and computing modulo an integer.

This lesson constructs matrix representations from linear systems of recurrences, explains state vectors and transition matrices, handles systems with additive constants, converts higher-order scalar recurrences into first-order systems, and then presents how to compute matrix powers and how to use eigenvalues to understand solutions.

## 1. From a recurrence to a system of recurrences

A **recurrence relation** determines a value based on one or more previous values. For instance:

\[
a_{n+1}=3a_n+2
\]

describes how to produce the next term from the current term. For the sequence to be uniquely determined, we also need an initial value, such as \(a_0=1\).

A **system of recurrences** consists of multiple equations updated simultaneously. Example:

\[
\begin{cases}
x_{n+1}=2x_n+y_n,\\
y_{n+1}=x_n+2y_n.
\end{cases}
\]

At each step, both \(x\) and \(y\) change. To determine a specific solution, we need an initial state:

\[
x_0=1,\qquad y_0=0.
\]

We can compute the first few steps:

| \(n\) | \(x_n\) | \(y_n\) |
|---:|---:|---:|
| 0 | 1 | 0 |
| 1 | 2 | 1 |
| 2 | 5 | 4 |
| 3 | 14 | 13 |

Instead of keeping multiple separate equations, we group the state at step \(n\) into a vector:

\[
\mathbf{x}_n=
\begin{bmatrix}
x_n\\
y_n
\end{bmatrix}.
\]

Then the entire system can be written as a single matrix multiplication.

## 2. Matrix representation of a linear system

Consider a homogeneous linear system of recurrences:

\[
\begin{cases}
x_{1,n+1}=a_{11}x_{1,n}+\cdots+a_{1d}x_{d,n},\\
x_{2,n+1}=a_{21}x_{1,n}+\cdots+a_{2d}x_{d,n},\\
\qquad\vdots\\
x_{d,n+1}=a_{d1}x_{1,n}+\cdots+a_{dd}x_{d,n}.
\end{cases}
\]

Define the state vector:

\[
\mathbf{x}_n=
\begin{bmatrix}
x_{1,n}\\
x_{2,n}\\
\vdots\\
x_{d,n}
\end{bmatrix}
\]

and the coefficient matrix:

\[
A=
\begin{bmatrix}
a_{11}&a_{12}&\cdots&a_{1d}\\
a_{21}&a_{22}&\cdots&a_{2d}\\
\vdots&\vdots&\ddots&\vdots\\
a_{d1}&a_{d2}&\cdots&a_{dd}
\end{bmatrix}.
\]

We obtain the matrix form:

\[
\boxed{\mathbf{x}_{n+1}=A\mathbf{x}_n}.
\]

Here, the vector is chosen as a column vector. Thus, the transition matrix \(A\) multiplies from the left. If a row vector is chosen, the multiplication order must change accordingly; one should not mix the two conventions in the same derivation.

The matrix \(A\) contains the state transition rule. The vector \(\mathbf{x}_0\) contains the initial conditions. Together, these two components determine the entire sequence of states.

### Example: two-variable system

For the system:

\[
\begin{cases}
x_{n+1}=2x_n+y_n,\\
y_{n+1}=x_n+2y_n,
\end{cases}
\]

we set:

\[
\mathbf{x}_n=
\begin{bmatrix}
x_n\\y_n
\end{bmatrix},
\qquad
A=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}.
\]

Then:

\[
\boxed{
\mathbf{x}_{n+1}=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}
\mathbf{x}_n
}.
\]

With \(\mathbf{x}_0=[1,0]^T\), the first step is:

\[
\mathbf{x}_1=A\mathbf{x}_0
=
\begin{bmatrix}
2\\1
\end{bmatrix}.
\]

Next step:

\[
\mathbf{x}_2=A\mathbf{x}_1
=
\begin{bmatrix}
5\\4
\end{bmatrix}.
\]

The results match the table computed directly in section 1.

## 3. From one step to n steps: matrix powers

Starting from:

\[
\mathbf{x}_{n+1}=A\mathbf{x}_n.
\]

Applying successively:

\[
\begin{aligned}
\mathbf{x}_1&=A\mathbf{x}_0,\\
\mathbf{x}_2&=A\mathbf{x}_1=A^2\mathbf{x}_0,\\
\mathbf{x}_3&=A\mathbf{x}_2=A^3\mathbf{x}_0.
\end{aligned}
\]

By induction, we have:

\[
\boxed{\mathbf{x}_n=A^n\mathbf{x}_0}.
\]

This is the central formula of the matrix method. Instead of simulating step by step from 0 to \(n\), we can directly compute \(A^n\) and multiply by the initial state.

If only one component of the vector at step \(n\) is needed, it is not necessary to generate the entire sequence of intermediate states.

### Inductive verification

- Base case \(n=0\): \(A^0\mathbf{x}_0=I\mathbf{x}_0=\mathbf{x}_0\).
- Inductive step: assume \(\mathbf{x}_n=A^n\mathbf{x}_0\). Then:
  \[
  \mathbf{x}_{n+1}=A\mathbf{x}_n
  =A(A^n\mathbf{x}_0)=A^{n+1}\mathbf{x}_0.
  \]

Thus the formula holds for all \(n\geq0\).

## 4. Full example: solving a system using eigenvalues

Revisit:

\[
A=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix},
\qquad
\mathbf{x}_0=
\begin{bmatrix}
1\\0
\end{bmatrix}.
\]

We want a direct formula for \(\mathbf{x}_n=A^n\mathbf{x}_0\).

The matrix \(A\) has two eigenvalues:

\[
\lambda_1=3,\qquad \lambda_2=1.
\]

Corresponding eigenvectors can be chosen as:

\[
\mathbf{v}_1=
\begin{bmatrix}
1\\1
\end{bmatrix},
\qquad
\mathbf{v}_2=
\begin{bmatrix}
1\\-1
\end{bmatrix}.
\]

The initial state is decomposed into:

\[
\mathbf{x}_0
=\frac12\mathbf{v}_1+\frac12\mathbf{v}_2.
\]

Since \(A\mathbf{v}_1=3\mathbf{v}_1\) and \(A\mathbf{v}_2=\mathbf{v}_2\), after \(n\) steps:

\[
\begin{aligned}
\mathbf{x}_n
&=A^n\mathbf{x}_0\\
&=\frac12 3^n\mathbf{v}_1+\frac12\mathbf{v}_2\\
&=\frac12
\begin{bmatrix}
3^n+1\\
3^n-1
\end{bmatrix}.
\end{aligned}
\]

Therefore:

\[
\boxed{x_n=\frac{3^n+1}{2}},
\qquad
\boxed{y_n=\frac{3^n-1}{2}}.
\]

For \(n=2\), we get \(x_2=5,y_2=4\), matching the step-by-step calculation.

## 5. The Fibonacci recurrence in matrix form

The Fibonacci sequence is defined by:

\[
F_0=0,\qquad F_1=1,
\]

and:

\[
F_{n+1}=F_n+F_{n-1},\qquad n\geq1.
\]

Define the state vector:

\[
\mathbf{v}_n=
\begin{bmatrix}
F_{n+1}\\
F_n
\end{bmatrix}.
\]

From the recurrence formula:

\[
\begin{bmatrix}
F_{n+2}\\
F_{n+1}
\end{bmatrix}
=
\begin{bmatrix}
1&1\\
1&0
\end{bmatrix}
\begin{bmatrix}
F_{n+1}\\
F_n
\end{bmatrix}.
\]

Define the Fibonacci matrix:

\[
Q=
\begin{bmatrix}
1&1\\
1&0
\end{bmatrix}.
\]

Then:

\[
\mathbf{v}_{n+1}=Q\mathbf{v}_n,
\qquad
\mathbf{v}_0=
\begin{bmatrix}
1\\0
\end{bmatrix}.
\]

It follows that:

\[
\boxed{
\begin{bmatrix}
F_{n+1}\\F_n
\end{bmatrix}
=Q^n
\begin{bmatrix}
1\\0
\end{bmatrix}
}.
\]

For \(n\geq1\), the matrix power has the familiar form:

\[
Q^n=
\begin{bmatrix}
F_{n+1}&F_n\\
F_n&F_{n-1}
\end{bmatrix}.
\]

Thus, the entry in row 1, column 2 of \(Q^n\) is precisely \(F_n\).

### Why is this representation useful?

If Fibonacci is computed by a loop, \(O(n)\) updates are needed to reach \(F_n\). Matrix exponentiation by squaring requires only \(O(\log n)\) matrix multiplications. For a fixed-size \(2\times2\) matrix, the number of arithmetic operations is \(O(\log n)\) in a model where each integer operation has unit cost. Fibonacci numbers have bit lengths growing with \(n\), so actual running time also depends on the cost of multiplying large integers.

This is especially useful when \(n\) is very large or when computing \(F_n\) modulo an integer.

## 6. Converting a k-th order scalar recurrence into a first-order system

Not only multi-variable systems can use matrices. A scalar recurrence depending on multiple previous terms can also be written as a first-order system by placing the most recent terms into a state vector.

Consider a `k`-th order linear recurrence:

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k}.
\]

Set:

\[
\mathbf{v}_n=
\begin{bmatrix}
a_n\\
a_{n-1}\\
\vdots\\
a_{n-k+1}
\end{bmatrix}.
\]

Then:

\[
\mathbf{v}_{n+1}=C\mathbf{v}_n,
\]

with the companion matrix:

\[
\boxed{
C=
\begin{bmatrix}
c_1&c_2&c_3&\cdots&c_k\\
1&0&0&\cdots&0\\
0&1&0&\cdots&0\\
\vdots&\ddots&\ddots&\ddots&\vdots\\
0&\cdots&0&1&0
\end{bmatrix}
}.
\]

The first row computes the new term from the recurrence. The remaining rows shift the older terms down to the next positions in the state vector.

If \(a_0,a_1,\ldots,a_{k-1}\) are known, we have:

\[
\mathbf{v}_{k-1}=
\begin{bmatrix}
a_{k-1}\\a_{k-2}\\\vdots\\a_0
\end{bmatrix}.
\]

For \(n\geq k-1\):

\[
\boxed{\mathbf{v}_n=C^{\,n-k+1}\mathbf{v}_{k-1}}.
\]

### Third-order recurrence example

Consider:

\[
a_n=2a_{n-1}-a_{n-2}+3a_{n-3},
\]

with:

\[
a_0=1,\quad a_1=2,\quad a_2=4.
\]

State vector:

\[
\mathbf{v}_n=
\begin{bmatrix}
a_n\\a_{n-1}\\a_{n-2}
\end{bmatrix}.
\]

Transition matrix is:

\[
C=
\begin{bmatrix}
2&-1&3\\
1&0&0\\
0&1&0
\end{bmatrix}.
\]

Initial state:

\[
\mathbf{v}_2=
\begin{bmatrix}
4\\2\\1
\end{bmatrix}.
\]

Next term:

\[
\mathbf{v}_3=C\mathbf{v}_2
=
\begin{bmatrix}
8-2+3\\4\\2
\end{bmatrix}
=
\begin{bmatrix}
9\\4\\2
\end{bmatrix}.
\]

Hence \(a_3=9\). To compute \(a_n\) for large \(n\), we use \(C^{n-2}\mathbf{v}_2\).

## 7. Non-homogeneous systems of recurrences

A linear system of recurrences may contain a constant vector:

\[
\boxed{\mathbf{x}_{n+1}=A\mathbf{x}_n+\mathbf{b}}.
\]

Here \(\mathbf{b}\) is a vector independent of \(n\). Example:

\[
\begin{cases}
x_{n+1}=2x_n+y_n+1,\\
y_{n+1}=x_n+2y_n+3.
\end{cases}
\]

We can reduce this system to homogeneous form by adding a coordinate that is always equal to 1.

Set:

\[
\mathbf{z}_n=
\begin{bmatrix}
\mathbf{x}_n\\1
\end{bmatrix},
\qquad
M=
\begin{bmatrix}
A&\mathbf{b}\\
\mathbf{0}^T&1
\end{bmatrix}.
\]

Then:

\[
\boxed{\mathbf{z}_{n+1}=M\mathbf{z}_n}.
\]

Specifically, if:

\[
A=
\begin{bmatrix}
2&1\\1&2
\end{bmatrix},
\qquad
\mathbf{b}=
\begin{bmatrix}
1\\3
\end{bmatrix},
\]

then:

\[
M=
\begin{bmatrix}
2&1&1\\
1&2&3\\
0&0&1
\end{bmatrix}.
\]

The last coordinate remains equal to 1, while the first two coordinates execute the original system accurately. Since it has become a homogeneous system, we can use:

\[
\mathbf{z}_n=M^n\mathbf{z}_0.
\]

The technique of adding a constant coordinate is also called **homogenization** of an affine system.

## 8. Computing matrix powers by exponentiation by squaring

Computing \(A^n\) by multiplying \(A\) by itself \(n\) times takes \(O(n)\) matrix multiplications. The number of multiplications can be reduced using **binary exponentiation** (exponentiation by squaring).

The idea relies on two cases:

\[
A^n=
\begin{cases}
(A^{n/2})^2,& n\text{ even},\\
A(A^{(n-1)/2})^2,& n\text{ odd}.
\end{cases}
\]

Each step cuts the exponent roughly in half, so the number of steps is \(O(\log n)\).

### Pseudocode

```text
matrix_power(A, n):
    result = I
    base = A

    while n > 0:
        if n is odd:
            result = result * base
        base = base * base
        n = floor(n / 2)

    return result
```

Where \(I\) is the identity matrix of the same size. Initializing with \(I\) ensures that when \(n=0\), the result is \(A^0=I\).

### Python implementation

```python
def multiply(A, B):
    rows = len(A)
    inner = len(B)
    cols = len(B[0])

    return [
        [
            sum(A[i][k] * B[k][j] for k in range(inner))
            for j in range(cols)
        ]
        for i in range(rows)
    ]


def matrix_power(A, exponent):
    if exponent < 0:
        raise ValueError("Exponent must be non-negative")

    size = len(A)
    result = [
        [1 if i == j else 0 for j in range(size)]
        for i in range(size)
    ]
    base = A

    while exponent > 0:
        if exponent % 2 == 1:
            result = multiply(result, base)

        base = multiply(base, base)
        exponent //= 2

    return result


Q = [[1, 1], [1, 0]]
n = 10
Qn = matrix_power(Q, n)
F_n = Qn[0][1]

print(F_n)  # 55
```

The function above assumes \(A\) is a square matrix and the exponent is non-negative. For a \(d\times d\) matrix, standard matrix multiplication takes \(O(d^3)\) arithmetic operations. Therefore, exponentiation takes \(O(d^3\log n)\) under the basic matrix multiplication model. If matrix size is fixed, the cost grows with the exponent as \(O(\log n)\) matrix multiplications. When matrix entries are large integers, the cost in terms of their bit length must also be accounted for.

## 9. Analyzing systems via eigenvalues and diagonalization

Matrix powers give a direct formula, yet sometimes we want to understand the growth trend or find a closed form. A useful tool is **matrix diagonalization**.

If matrix \(A\) has \(d\) linearly independent eigenvectors, we can write:

\[
A=PDP^{-1},
\]

where \(D\) is a diagonal matrix containing the eigenvalues. Then:

\[
A^n=PD^nP^{-1}.
\]

Because \(D\) is diagonal, computing \(D^n\) is very simple: just raise each diagonal entry to the `n`-th power.

### What do eigenvalues say about growth?

For a homogeneous system:

\[
\mathbf{x}_{n+1}=A\mathbf{x}_n,
\]

the state components are typically linear combinations of expressions involving powers of the eigenvalues. The eigenvalue with the largest magnitude usually governs the growth rate when the system has an initial component in the corresponding eigenvector direction.

- If all eigenvalues have absolute value less than 1, the state components approach 0.
- If there is an eigenvalue with absolute value greater than 1, the state may grow exponentially.
- If eigenvalues have absolute value equal to 1, behavior also depends on the eigenvalues, eigenvectors, and Jordan block structure.

This is a directional description; the initial state may contain no component along certain eigendirections, so not every eigenvalue appears in a specific solution.

### If the matrix is not diagonalizable

Not every matrix has enough independent eigenvectors. In that case, Jordan normal form can be used when working over an appropriate field. Powers of a Jordan block can contain polynomial factors in \(n\) multiplied by eigenvalue powers, such as \(n\lambda^n\). Thus, one must not assume every system can be solved merely by raising the eigenvalues to powers.

## 10. Cayley–Hamilton theorem and connection to scalar recurrences

Every square matrix \(A\) satisfies its own characteristic polynomial. If the characteristic polynomial is:

\[
p(\lambda)=\lambda^d+c_{d-1}\lambda^{d-1}
+\cdots+c_1\lambda+c_0,
\]

then the Cayley–Hamilton theorem gives:

\[
A^d+c_{d-1}A^{d-1}
+\cdots+c_1A+c_0I=0.
\]

Multiplying both sides by an appropriate state vector and using \(\mathbf{x}_n=A^n\mathbf{x}_0\), we obtain a `d`-th order recurrence relation for the vector components:

\[
\mathbf{x}_{n+d}
+c_{d-1}\mathbf{x}_{n+d-1}
+\cdots+c_0\mathbf{x}_n=\mathbf{0}.
\]

Therefore, matrix representations and scalar recurrences have a two-way connection: a first-order system can generate scalar recurrences for each component; conversely, a higher-order linear recurrence can be converted into a first-order matrix system.

## 11. Time-dependent coefficients

The form:

\[
\mathbf{x}_{n+1}=A\mathbf{x}_n
\]

assumes the transition matrix is constant across \(n\). If the rule changes at each step:

\[
\mathbf{x}_{n+1}=A_n\mathbf{x}_n,
\]

then:

\[
\mathbf{x}_n=A_{n-1}A_{n-2}\cdots A_1A_0\mathbf{x}_0.
\]

Multiplication order is very important because matrix multiplication is not commutative in general. One cannot replace this product with \(A^n\) when the transition matrices differ, unless additional conditions allow it.

If the matrices repeat periodically or have special structure, we can group multiple steps into a block transition matrix and then use matrix exponentiation for full periods.

## 12. Applications in computer science

### State transition models

A finite system can have a vector representing counts or probabilities in each state. A transition matrix describes how the state changes after one step. Repeating multiple steps corresponds to multiplying by the transition matrix multiple times.

For example, modeling a process with states *Ready*, *Running*, *Waiting* can use a matrix to describe the number of processes transitioning between states in each cycle. If using state transition probabilities with a column probability vector, one can set entry \(A_{ij}\) as the probability of transitioning from state \(j\) to state \(i\); then each column of the matrix sums to 1.

### Counting walks in a graph

For the adjacency matrix \(A\) of a graph, the entry \((A^k)_{ij}\) equals the number of walks (sequences of consecutive edges that may repeat vertices or edges) of length \(k\) from vertex \(i\) to vertex \(j\), in the directed or undirected graph represented by the corresponding adjacency matrix.

Thus, matrix powers can answer fixed-length walk-counting questions. When the number of steps is large, exponentiation by squaring computes this faster than multiplying sequentially \(k\) times.

### Modulo arithmetic

In many problems, results must be taken modulo \(m\) to keep numbers small. Matrix multiplication modulo \(m\) can be performed as:

\[
(AB)_{ij}
=\left(\sum_k A_{ik}B_{kj}\right)\bmod m.
\]

Because addition and multiplication modulo \(m\) preserve congruence, we can take modulo after each multiplication without changing the final result modulo \(m\). This is a commonly used technique to compute Fibonacci or path counts following recurrence rules at very large indices.

### Recursive algorithm analysis

Some algorithms have multiple quantities changing simultaneously with input size or recursion depth. Vector representation helps describe them with a linear system. The transition matrix can clarify the number of steps, states, or calls generated at each level.

Not every recurrence is linear with constant coefficients. Recurrences involving min/max operations, products between states, `n`-dependent coefficients, or integer division require other analysis methods or additional transformations before directly using matrix exponentiation.

## 13. Procedure for constructing a matrix representation

When converting a recurrence problem to matrix form, one can follow these steps:

1. **List the state quantities.** Identify the values that must be retained to compute the next step.
2. **Choose the state vector.** Arrange the quantities in a consistent convention, usually a column vector.
3. **Express each equation as a linear combination.** Identify the coefficients of each state component.
4. **Form the transition matrix.** Each row represents the update equation of one new component.
5. **Record the initial state.** Ensure the order of entries matches the chosen vector.
6. **Check the first one or two steps.** Compare matrix multiplication with direct computation from the original system.
7. **Choose how to compute states at large steps.** Use binary exponentiation, diagonalization, or a method suited to the matrix structure.

For higher-order recurrences, pay special attention to matrix exponents and starting indices. If the initial vector is \([a_{k-1},\ldots,a_0]^T\), then the vector containing \(a_n\) at the top is computed using \(C^{n-k+1}\), not \(C^n\) by default.

## 14. Common mistakes

| Mistake | Correct understanding |
|---|---|
| Swapping rows and columns of the state vector | Choose one convention, then keep matrix multiplication order consistent. |
| Placing wrong coefficients in the transition matrix | The `i`-th row must match the update equation of the `i`-th component exactly. |
| Forgetting initial conditions | The transition matrix describes only the rule; the initial vector determines the specific solution. |
| Wrong exponent when converting a `k`-th order recurrence | Clearly record which vector corresponds to which index before determining the number of transitions. |
| Using \(A^n\) when the matrix changes per step | With \(A_n\), one must use the matrix product in the exact order. |
| Assuming every matrix is diagonalizable | Enough independent eigenvectors are required; otherwise, Jordan form or another method may be needed. |
| Thinking matrix multiplication is commutative | In general \(AB\ne BA\), so the order of transitions cannot be arbitrarily swapped. |
| Using linear exponentiation for very large exponents | Exponentiation by squaring reduces matrix multiplications to \(O(\log n)\). |
| Forgetting the identity matrix when the exponent is 0 | \(A^0=I\), so the exponentiation algorithm must initialize the result with \(I\). |

## 15. Self-check

**Question 1.** Write the following system in matrix form:

\[
\begin{cases}
x_{n+1}=3x_n+2y_n,\\
y_{n+1}=x_n-y_n.
\end{cases}
\]

**Hint:** Use column vector \([x_n,y_n]^T\) and a transition matrix whose two rows are \([3,2]\) and \([1,-1]\) respectively.

**Question 2.** If \(\mathbf{x}_{n+1}=A\mathbf{x}_n\), what is the state formula after \(n\) steps?

**Hint:** \(\mathbf{x}_n=A^n\mathbf{x}_0\).

**Question 3.** Why does a third-order recurrence need a state vector with three components?

**Hint:** To compute the new term, three consecutive previous terms must be kept; the state vector holds this sufficient information.

**Question 4.** What is the companion matrix of the recurrence \(a_n=4a_{n-1}-3a_{n-2}\)?

**Hint:** \(\begin{bmatrix}4&-3\\1&0\end{bmatrix}\).

**Question 5.** How can the system \(\mathbf{x}_{n+1}=A\mathbf{x}_n+\mathbf{b}\) be converted into a homogeneous system?

**Hint:** Add a coordinate always equal to 1 to the state vector and add column \(\mathbf{b}\), with the last row consisting of 0s and 1.

**Question 6.** Why does exponentiation by squaring compute \(A^n\) in a logarithmic number of steps in \(n\)?

**Hint:** Each loop iteration divides the exponent by 2 while squaring the base matrix.

**Question 7.** What does entry \((A^k)_{ij}\) mean if \(A\) is the adjacency matrix of a graph?

**Hint:** It is the number of walks of length \(k\) from vertex \(i\) to vertex \(j\), allowing repeated vertices or edges.

## 16. Connection to upcoming topics

Matrix representations turn a linear system of recurrences into a unified state transition rule. The state vector groups the required values, the transition matrix describes one step, and matrix powers describe multiple steps. Higher-order scalar recurrences can also be reduced to first-order systems via the companion matrix.

In computer science, this method supports fast computation of recurrence sequences, counting paths in graphs, state modeling, and modulo arithmetic. When applying it, clearly define the state, vector ordering, transition matrix, and initial conditions; then verify the first few steps before using matrix exponentiation for large indices.
