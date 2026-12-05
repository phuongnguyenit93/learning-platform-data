# Fibonacci recurrence solution and return value versus call count

The Fibonacci sequence is a classic example showing two very different quantities that can appear together in a recursive algorithm: **the value the function returns** and **the number of times the function is called**. Both can be described by recurrences, yet they are not the same quantity and one cannot use the solution of one recurrence in place of the solution of the other.

With the convention \(F_0=0\), \(F_1=1\), the Fibonacci sequence is defined by:

\[
F_n=F_{n-1}+F_{n-2}\qquad(n\geq2)
\]

A direct recursive function computing \(F_n\) typically calls itself at the two indices \(n-1\) and \(n-2\). Therefore, the recurrence describing the return value looks similar to the recurrence for the call count, except the call-count recurrence must also add one unit for the current call. A small difference in the formula leads to different meanings and results.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, recurrence relations, loops, probability, and cost models. This lesson belongs to the **Solving Recurrences** chapter and focuses on the Fibonacci solution, the call count of naive recursion, the number of additions, the representation length of the result, and the difference among algorithms that compute the same value.

After this lesson, you will be able to:

- Write and solve the recurrence defining Fibonacci values.
- Use the characteristic equation to find the closed-form formula for \(F_n\).
- Set up separate recurrences for the number of function calls and the number of additions in naive recursion.
- Explain why return value, call count, and operation count are different quantities.
- Prove that the call count of naive recursion grows exponentially.
- Analyze stack depth and distinguish it from the total number of calls.
- Compare naive recursion, memoized recursion, and iterative algorithms.
- Distinguish the unit-cost model from the bit-cost model for large integers.

## 1. The Fibonacci sequence and the recurrence defining its value

The Fibonacci sequence begins as follows:

\[
0,\ 1,\ 1,\ 2,\ 3,\ 5,\ 8,\ 13,\ 21,\ 34,\ldots
\]

The first two values are the base cases:

\[
F_0=0,\qquad F_1=1
\]

From index 2 onward, each value equals the sum of the two immediately preceding values:

\[
F_n=F_{n-1}+F_{n-2}
\]

Examples:

\[
\begin{aligned}
F_2&=F_1+F_0=1\\
F_3&=F_2+F_1=2\\
F_4&=F_3+F_2=3\\
F_5&=F_4+F_3=5\\
F_6&=F_5+F_4=8
\end{aligned}
\]

Here, \(F_n\) is the **mathematical value to be computed**. The recurrence above does not directly say how many times an algorithm must call a function, perform additions, or use memory.

### 1.1. Direct recursive implementation

A direct implementation from the definition is:

    function fib(n):
        if n <= 1:
            return n
        return fib(n - 1) + fib(n - 2)

For non-negative inputs, the function returns \(F_n\) accurately. The two recursive branches compute the two preceding terms, then add the results.

For example, the call `fib(5)` returns:

\[
fib(5)=fib(4)+fib(3)=3+2=5
\]

The return value is 5. Yet to obtain that result, the function called itself many times. The call count is not 5 and does not equal the return value.

### 1.2. One problem can have multiple recurrences

When analyzing the `fib` function, we can define distinct symbols:

- \(F_n\): the Fibonacci value returned.
- \(C(n)\): the total number of times `fib` is called, including the current call and base-case calls.
- \(A(n)\): the number of additions performed across the entire call tree.
- \(D(n)\): the maximum call depth.
- \(T(n)\): the running time under a specific cost model.

Each quantity must be defined before setting up a recurrence. If we use the same symbol T for all of them, we easily confuse the result value with the cost of computing that result.

## 2. Solving the Fibonacci recurrence via characteristic equation

We need to find a closed-form formula for:

\[
F_0=0,\qquad F_1=1,\qquad
F_n=F_{n-1}+F_{n-2}
\]

This is a second-order homogeneous linear recurrence with constant coefficients. We try a solution of the form:

\[
F_n=r^n
\]

Substitute into the recurrence:

\[
r^n=r^{n-1}+r^{n-2}
\]

For \(r\neq0\), divide both sides by \(r^{n-2}\):

\[
r^2-r-1=0
\]

This is the **characteristic equation**.

### 2.1. Finding the two roots

Solving the quadratic equation:

\[
r=\frac{1\pm\sqrt5}{2}
\]

Set:

\[
\varphi=\frac{1+\sqrt5}{2}
\]

and:

\[
\psi=\frac{1-\sqrt5}{2}
\]

We have:

\[
\varphi\approx1.618,\qquad
\psi\approx-0.618
\]

Since the two roots are distinct, the general solution has the form:

\[
F_n=\alpha\varphi^n+\beta\psi^n
\]

where \(\alpha,\beta\) are determined using the base conditions.

### 2.2. Using the base conditions

For \(n=0\):

\[
F_0=\alpha+\beta=0
\]

Therefore:

\[
\beta=-\alpha
\]

For \(n=1\):

\[
F_1=\alpha\varphi+\beta\psi=1
\]

Substitute \(\beta=-\alpha\):

\[
\alpha(\varphi-\psi)=1
\]

Since:

\[
\varphi-\psi=\sqrt5
\]

we have:

\[
\alpha=\frac1{\sqrt5},\qquad
\beta=-\frac1{\sqrt5}
\]

We obtain Binet's formula:

\[
\boxed{
F_n=\frac{\varphi^n-\psi^n}{\sqrt5}
}
\]

This formula gives the Fibonacci value directly in terms of n, without needing to compute every preceding term sequentially.

### 2.3. Growth rate of Fibonacci values

We have:

\[
|\psi|<1<\varphi
\]

As n grows, \(\psi^n\) tends to 0, while \(\varphi^n\) grows exponentially. Hence:

\[
F_n\sim\frac{\varphi^n}{\sqrt5}
\]

and:

\[
\boxed{F_n=\Theta(\varphi^n)}
\]

The notation \(\sim\) here means the ratio of the two sides tends to 1 as n goes to infinity. The conclusion \(\Theta(\varphi^n)\) states that Fibonacci numbers grow exponentially with base \(\varphi\).

This is a conclusion about the **magnitude of the return value**, not yet a conclusion about the running time of a specific program.

## 3. Representation length of Fibonacci values

The value \(F_n\) grows exponentially, yet the number of bits needed to represent it grows only linearly in n.

The number of bits of a positive integer x is:

\[
L(x)=\lfloor\log_2x\rfloor+1
\]

Since \(F_n=\Theta(\varphi^n)\), for sufficiently large n:

\[
\begin{aligned}
L(F_n)
&=\log_2 F_n+O(1)\\
&=n\log_2\varphi+O(1)\\
&=\Theta(n)
\end{aligned}
\]

Thus:

- The numerical value \(F_n\) has magnitude \(\Theta(\varphi^n)\).
- The binary representation length of \(F_n\) is \(\Theta(n)\) bits.

The two statements do not contradict each other. A linearly growing number of bits can represent an exponentially growing value.

### 3.1. Small example

| n | \(F_n\) | Number of binary bits |
|---:|---:|---:|
| 0 | 0 | 1 under standard representation of 0 |
| 1 | 1 | 1 |
| 2 | 1 | 1 |
| 3 | 2 | 2 |
| 4 | 3 | 2 |
| 5 | 5 | 3 |
| 6 | 8 | 4 |
| 7 | 13 | 4 |
| 8 | 21 | 5 |
| 9 | 34 | 6 |

The table shows the value grows faster than the representation length. When n is large, the number of bits needed is proportional to n.

### 3.2. Consequences for algorithm analysis

If the model treats each integer as a unit that can be stored and added in constant time, we can count additions as unit operations.

In the bit model, an integer with \(\Theta(n)\) bits cannot be treated as a fixed-size object. Adding two large integers usually takes time linear in their bit count. Therefore, one must distinguish:

- Number of arithmetic additions.
- Bit cost of the additions.
- Number of bits of the result.
- Memory used to store intermediate numbers.

The following sections will use both models to compare ways of computing Fibonacci.

## 4. Recurrence for the call count in naive recursion

Reconsider the function:

    function fib(n):
        if n <= 1:
            return n
        return fib(n - 1) + fib(n - 2)

Let \(C(n)\) be the total number of times `fib` is called when executing a call `fib(n)`. We count both the initial call and the base-case calls.

### 4.1. Base cases for call count

If n equals 0 or 1, the function is called only once and returns:

\[
C(0)=1,\qquad C(1)=1
\]

For \(n\geq2\), a call `fib(n)`:

1. Creates one current call itself.
2. Calls `fib(n-1)`.
3. Calls `fib(n-2)`.

Therefore:

\[
\boxed{
C(n)=1+C(n-1)+C(n-2)
}
\]

The standalone 1 is the current `fib(n)` call. The remaining two terms count all calls in the two subtrees.

This is the recurrence for the **number of function calls**, not the recurrence defining Fibonacci values.

### 4.2. Solving the call-count recurrence

We have:

\[
C(n)=C(n-1)+C(n-2)+1
\]

Set:

\[
G(n)=C(n)+1
\]

Then:

\[
\begin{aligned}
G(n)
&=C(n)+1\\
&=C(n-1)+C(n-2)+2\\
&=(C(n-1)+1)+(C(n-2)+1)\\
&=G(n-1)+G(n-2)
\end{aligned}
\]

Base conditions:

\[
G(0)=2,\qquad G(1)=2
\]

The sequence G has the same Fibonacci recurrence, except the initial values equal 2. Hence:

\[
G(n)=2F_{n+1}
\]

It follows that:

\[
\boxed{
C(n)=2F_{n+1}-1
}
\]

This is the exact formula for the number of calls in the implementation above.

### 4.3. Asymptotic order of call count

From Binet's formula:

\[
F_{n+1}=\Theta(\varphi^n)
\]

so:

\[
C(n)=2F_{n+1}-1=\Theta(\varphi^n)
\]

Since each call has a constant amount of control work in the unit-cost model, the running time of naive recursion is:

\[
\boxed{
T_{\text{naive}}(n)=\Theta(\varphi^n)
}
\]

The number of calls grows exponentially. This is the main reason the direct implementation becomes very slow for large n.

## 5. Recurrence for the number of additions

Call count and addition count are also two distinct quantities.

Let \(A(n)\) be the number of additions performed during the entire computation of `fib(n)`.

- For n = 0 or n = 1, there are no additions.
- For n ≥ 2, the current call performs exactly one addition after the two child calls return.

Therefore:

\[
A(0)=0,\qquad A(1)=0
\]

and:

\[
\boxed{
A(n)=A(n-1)+A(n-2)+1
}
\]

This recurrence resembles the recurrence for C(n), except the base cases differ.

Set \(H(n)=A(n)+1\). We have:

\[
H(n)=H(n-1)+H(n-2)
\]

with:

\[
H(0)=1,\qquad H(1)=1
\]

Therefore:

\[
H(n)=F_{n+1}
\]

and:

\[
\boxed{
A(n)=F_{n+1}-1
}
\]

Hence:

\[
A(n)=\Theta(\varphi^n)
\]

The relationship between call count and addition count is:

\[
\boxed{C(n)=2A(n)+1}
\]

This can also be explained using the call tree: every non-base-case node has exactly two child nodes. In a full binary tree, if there are I internal nodes then the total number of nodes is \(2I+1\). Here I is precisely the number of additions.

## 6. Example: return value is not call count

Consider `fib(5)`.

Return value:

\[
F_5=5
\]

Number of additions:

\[
A(5)=F_6-1=8-1=7
\]

Number of calls:

\[
C(5)=2F_6-1=16-1=15
\]

All three numbers are correct yet measure different quantities:

| Quantity | Value when n = 5 | Meaning |
|---|---:|---|
| \(F_5\) | 5 | Returned Fibonacci value |
| \(A(5)\) | 7 | Number of additions in the call tree |
| \(C(5)\) | 15 | Total number of times the function is called |

We can list the values by n:

| n | \(F_n\) | \(A(n)\) | \(C(n)\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 1 |
| 1 | 1 | 0 | 1 |
| 2 | 1 | 1 | 3 |
| 3 | 2 | 2 | 5 |
| 4 | 3 | 4 | 9 |
| 5 | 5 | 7 | 15 |
| 6 | 8 | 12 | 25 |
| 7 | 13 | 20 | 41 |

The table helps catch a common reasoning error: one cannot take the value \(F_n\) as the number of operations or the number of calls. One must set up a separate recurrence for each quantity.

### 6.1. Why do the two quantities have the same order?

We have:

\[
F_n=\Theta(\varphi^n)
\]

and:

\[
C(n)=2F_{n+1}-1=\Theta(\varphi^n)
\]

Both the Fibonacci value and the call count have the same exponential growth order with base \(\varphi\). Yet that does not mean they are equal.

One quantity measures an arithmetic result; the other measures the scale of the execution tree. They have the same order because after the change of variables \(G(n)=C(n)+1\), the recurrence of G has the same Fibonacci characteristic equation, not because the return value counts the calls.

## 7. Call tree of Fibonacci

The call tree visually illustrates how subproblems are recomputed repeatedly.

For example, `fib(5)` creates the structure:

    fib(5)
    ├── fib(4)
    │   ├── fib(3)
    │   │   ├── fib(2)
    │   │   │   ├── fib(1)
    │   │   │   └── fib(0)
    │   │   └── fib(1)
    │   └── fib(2)
    │       ├── fib(1)
    │       └── fib(0)
    └── fib(3)
        ├── fib(2)
        │   ├── fib(1)
        │   └── fib(0)
        └── fib(1)

Some states such as `fib(3)`, `fib(2)`, `fib(1)` appear multiple times. Calls with the same parameter still recompute the exact same value.

The tree has 15 call nodes and 7 internal nodes performing additions. The leaves are the `fib(0)` or `fib(1)` calls.

### 7.1. Total nodes and internal nodes

Each internal node has two children. If I is the number of internal nodes and L is the number of leaves, then:

\[
L=I+1
\]

Total number of nodes:

\[
N=I+L=2I+1
\]

In the naive Fibonacci tree:

\[
I=A(n),\qquad N=C(n)
\]

so:

\[
C(n)=2A(n)+1
\]

Counting by tree structure is independent of solving the recurrence and provides a useful cross-check.

### 7.2. Number of distinct states is smaller than call count

In `fib(n)`, the index values requested are:

\[
0,1,2,\ldots,n
\]

There are at most \(n+1\) distinct states. However, the naive recursion tree has \(\Theta(\varphi^n)\) calls.

The cause is that many nodes in the tree request the same state. The number of distinct states is linear, while the number of repeated computations is exponential.

This is precisely the opportunity to use *memoization* or bottom-up tabulation (*dynamic programming*).

## 8. Stack depth does not equal total call count

A call tree can have very many nodes, yet not all nodes sit on the stack simultaneously.

For `fib(n)`, the first branch keeps calling:

\[
fib(n)\to fib(n-1)\to fib(n-2)\to\cdots
\]

down to the base case. Therefore, the maximum call depth is:

\[
D(n)=\Theta(n)
\]

At any one time, the stack only holds one active path along with frames waiting to be processed. After a child call finishes, its frame is popped before the program continues with the remaining branch.

Therefore:

- Total number of calls: \(\Theta(\varphi^n)\).
- Maximum stack depth: \(\Theta(n)\).
- Stack memory in the constant-frame-size model: \(\Theta(n)\).

One must not conclude stack memory is exponential merely because the total number of calls is exponential. Total nodes of the tree and height of the tree are two different quantities.

## 9. Fibonacci with memoization

We can store computed results so that each state only needs to be expanded once. Assume `memo` has slots from 0 to n and initially no values are stored.

    function fib_memo(n, memo):
        if memo[n] is known:
            return memo[n]
        if n <= 1:
            memo[n] = n
            return n
        memo[n] = fib_memo(n - 1, memo)
                 + fib_memo(n - 2, memo)
        return memo[n]

When a state is already in `memo`, the function returns the stored result without expanding the recursion tree further from that state.

### 9.1. Number of computed states

For \(n\geq2\), the states to compute are:

\[
F_0,F_1,\ldots,F_n
\]

There are \(n+1\) states. Each non-base state only needs to perform one addition to produce its result.

Therefore, the number of additions is:

\[
A_{\text{memo}}(n)=n-1\qquad(n\geq2)
\]

Both the number of states and the number of arithmetic operations have linear order:

\[
T_{\text{memo}}(n)=\Theta(n)
\]

in the unit-cost model for addition.

### 9.2. Number of function entries with caching

If counting function entries to check the cache as well, a standard top-down implementation still has more function entries than distinct states.

For \(n\geq1\), each non-base state from 2 to n is expanded once and creates two child calls. There are \(n-1\) such states. Counting the root call as well, the total number of function entries is:

\[
1+2(n-1)=2n-1
\]

Some of those calls hit the cache and return immediately. Therefore, the total number of function entries is still \(O(n)\), while the number of distinct states computed and stored is only \(n+1\) when \(n\geq2\).

Exact details may vary with how the cache and base cases are handled, yet the key point stays the same: memoization eliminates repeated expansion of the same state, bringing the amount of work from exponential down to linear in the unit-operation model.

### 9.3. Memory of memoization

The `memo` table stores values from \(F_0\) to \(F_n\), so it has \(O(n)\) entries.

Top-down recursion can still go to depth n, because the `fib(n-1)` branch is processed first. Therefore:

- Table memory: \(O(n)\) entries.
- Stack depth: \(O(n)\) frames.
- Total additions: \(O(n)\) in the unit-cost model.

If considering the bit count of large integers, table memory must be analyzed separately in the bit-model section.

## 10. Fibonacci by an iterative algorithm

We can also compute Fibonacci bottom-up by keeping two consecutive values:

    function fib_iterative(n):
        if n <= 1:
            return n
        a = 0
        b = 1
        for i = 2 to n:
            next = a + b
            a = b
            b = next
        return b

At each iteration, the invariant is:

\[
a=F_{i-2},\qquad b=F_{i-1}
\]

Right after computing:

\[
next=a+b=F_{i-2}+F_{i-1}=F_i
\]

then update a and b for the next iteration.

### 10.1. Number of additions and time

The loop runs from 2 to n, so it performs exactly \(n-1\) additions when \(n\geq2\).

Therefore:

\[
A_{\text{iter}}(n)=n-1
\]

and in the constant-cost addition model:

\[
T_{\text{iter}}(n)=\Theta(n)
\]

### 10.2. Auxiliary memory

The algorithm only keeps a fixed number of arithmetic variables: a, b, and next. In the fixed-size integer model, this is \(O(1)\) auxiliary memory words.

If integers have arbitrary precision, the values a and b at the end of the process have \(\Theta(n)\) bits. Therefore, the memory for these two values is \(O(n)\) bits, even though the number of arithmetic variables remains constant.

This is an example showing one must state the memory unit clearly: number of memory words or number of bits.

## 11. Comparing three ways to compute Fibonacci

| Algorithm | Additions in unit model | Time in unit model | Control/auxiliary memory |
|---|---:|---:|---:|
| Naive recursion | \(F_{n+1}-1\) | \(\Theta(\varphi^n)\) | Stack \(\Theta(n)\) |
| Recursion with memoization | \(n-1\) new additions | \(\Theta(n)\) | Table \(O(n)\), stack \(O(n)\) |
| Bottom-up iterative | \(n-1\) | \(\Theta(n)\) | \(O(1)\) integers/words |

All three algorithms return the same value \(F_n\), yet have very different operation counts and memory usage.

### 11.1. Same result does not mean same cost

A functional specification only requires returning the n-th Fibonacci number. That specification does not dictate how to compute it.

- Naive recursion closely follows the mathematical definition yet recomputes many states.
- Memoization keeps the recursive structure and caches computed results.
- The iterative algorithm directly exploits the relation between two consecutive terms.

When analyzing, identify the exact pseudocode under consideration. One cannot take the complexity of the iterative algorithm and assign it to the naive recursive implementation merely because both return \(F_n\).

## 12. Unit-cost model and bit model

The \(\Theta(n)\) results for the iterative and memoized algorithms usually rely on the assumption that each integer addition has constant cost. This is a convenient model for counting operations, yet actual Fibonacci numbers grow in size with n.

### 12.1. Cost of adding large integers

At the step computing \(F_i\), the operands have length at most \(O(i)\) bits. Adding two non-negative integers of at most k bits usually takes \(O(k)\) bit operations under the standard addition algorithm.

Therefore, the total bit cost of the iterative algorithm is bounded by:

\[
\sum_{i=2}^{n}O(i)=O(n^2)
\]

On the other hand, during the final steps, the terms have \(\Theta(n)\) bits and addition takes time linear in the bit count. The total bit cost has order:

\[
\boxed{T_{\text{iter,bit}}(n)=\Theta(n^2)}
\]

This result assumes binary integer representation and standard addition linear in the number of bits.

### 12.2. Bit cost of memoization

Memoization computes each term once. Yet it stores all values \(F_0,\ldots,F_n\).

The bit length of \(F_k\) is \(\Theta(k)\) for sufficiently large k. The total number of bits stored in the table has order:

\[
\sum_{k=1}^{n}\Theta(k)=\Theta(n^2)
\]

The bit cost of the additions also sums to:

\[
\sum_{k=2}^{n}\Theta(k)=\Theta(n^2)
\]

Therefore, in the bit model with standard addition:

- Memoization time: \(\Theta(n^2)\) bit operations.
- Table memory: \(\Theta(n^2)\) bits, excluding table structure and stack overhead.

### 12.3. Bit cost of naive recursion

In the unit-cost model, the call count is already \(\Theta(\varphi^n)\).

If we also count large-integer addition cost, a call `fib(k)` has an addition of two values of length \(O(k)\) bits. An upper bound can be described by the recurrence:

\[
B(n)\leq B(n-1)+B(n-2)+O(n)
\]

with bounded base costs.

The solution still has exponential order:

\[
B(n)=O(\varphi^n)
\]

and the call count along with control overhead already gives the lower bound \(\Omega(\varphi^n)\). Hence, with standard addition and per-call control cost, the total bit time still has order:

\[
T_{\text{naive,bit}}(n)=\Theta(\varphi^n)
\]

The cost of large integers does not change the conclusion that naive recursion takes exponential time.

### 12.4. Summary under the bit model

| Algorithm | Unit-operation time | Bit time with standard addition | Primary data memory |
|---|---:|---:|---:|
| Naive recursion | \(\Theta(\varphi^n)\) | \(\Theta(\varphi^n)\) | Stack \(O(n)\) frames |
| Memoization | \(\Theta(n)\) | \(\Theta(n^2)\) | Table \(\Theta(n^2)\) bits |
| Iterative | \(\Theta(n)\) | \(\Theta(n^2)\) | \(O(n)\) bits for arithmetic state |

This table distinguishes operation count from the cost of processing integer representations. When n is sufficiently large, the choice of model significantly affects how results are interpreted.

## 13. Caution when using Binet's formula in programs

Binet's formula:

\[
F_n=\frac{\varphi^n-\psi^n}{\sqrt5}
\]

is very useful in mathematical proofs and growth-rate analysis. However, computing this formula directly with floating-point numbers is not always a reliable way to return exact integer Fibonacci numbers.

When n is large:

- \(\varphi^n\) has very large magnitude.
- Floating-point arithmetic retains only a finite number of significant digits.
- Rounding errors can cause the result after rounding to an integer to be off.
- The two powers and subtraction can allow arithmetic errors to affect the last digits.

Therefore, Binet's formula is usually used to deduce the order of growth, while exact integer algorithms usually use integer recurrences, memoization, iteration, or matrix exponentiation / fast doubling methods.

### 13.1. Using characteristic solutions for the right purpose

Characteristic solutions help us:

1. Find the closed-form formula of a sequence.
2. Compare growth rates with other functions.
3. Deduce the representation length of the result.
4. Find the solution of the call-count recurrence after transforming base conditions.

It does not automatically tell the running time of every program computing the sequence. To know the time, one still needs an operation model and an analysis of how the program executes.

## 14. A cross-check by induction

The call-count formula:

\[
C(n)=2F_{n+1}-1
\]

can be verified by induction.

**Base case:** For n = 0:

\[
C(0)=1=2F_1-1
\]

For n = 1:

\[
C(1)=1=2F_2-1
\]

**Inductive step:** Assume the formula holds at n-1 and n-2. Then:

\[
\begin{aligned}
C(n)
&=1+C(n-1)+C(n-2)\\
&=1+(2F_n-1)+(2F_{n-1}-1)\\
&=2(F_n+F_{n-1})-1\\
&=2F_{n+1}-1
\end{aligned}
\]

Thus the formula holds for all non-negative n.

Similarly, for the number of additions:

\[
A(n)=F_{n+1}-1
\]

Base cases n=0,1 hold since both sides equal 0. Inductive step:

\[
\begin{aligned}
A(n)
&=1+A(n-1)+A(n-2)\\
&=1+(F_n-1)+(F_{n-1}-1)\\
&=F_{n+1}-1
\end{aligned}
\]

This check confirms that the solution formula not only matches a few initial values, but also satisfies the recurrence and base conditions.

## 15. Procedure for analyzing a recursive algorithm that produces a sequence

When a recursive function both produces a mathematical value and calls itself, analyze in this sequence:

1. **Define the return value.** Write the recurrence of the sequence or problem, together with base cases.
2. **Identify the call structure.** Record the number of child calls and the parameter of each call.
3. **Define the call count.** Count the current call as well or only child calls; state the convention clearly.
4. **Set up the cost recurrence.** Add the cost at the current node to the costs of the child calls.
5. **Count specific operations.** The number of additions, comparisons, multiplications, or memory accesses may have a different recurrence from the call count.
6. **Solve each recurrence separately.** Use characteristic equations, repeated substitution, recursion trees, or induction as appropriate.
7. **Compute stack depth.** Follow the longest call path, rather than taking total nodes as depth.
8. **Choose the arithmetic model.** Specify whether integers have fixed size or arbitrary precision.
9. **Compute result size.** If the result grows as n bits, include representation and operation costs in the bit model.
10. **Compare implementations.** Naive recursion, memoization, and loops may return the same result yet have different costs.

A good analysis write-up should state clearly whether each formula describes value, call count, operation count, time, or memory.

## 16. Self-check exercises

### Exercise 1: Fibonacci value recurrence

Given:

\[
F_0=0,\quad F_1=1,\quad F_n=F_{n-1}+F_{n-2}
\]

Compute \(F_2,F_3,F_4,F_5\).

**Reference answer:**

\[
F_2=1,\quad F_3=2,\quad F_4=3,\quad F_5=5
\]

### Exercise 2: Characteristic equation

Form the characteristic equation for the Fibonacci recurrence and find the two roots.

**Reference answer:**

Try \(F_n=r^n\), giving:

\[
r^2-r-1=0
\]

The two roots are:

\[
\varphi=\frac{1+\sqrt5}{2},\qquad
\psi=\frac{1-\sqrt5}{2}
\]

### Exercise 3: Binet's formula

Use the conditions \(F_0=0,F_1=1\) to determine the two constants in the general solution.

**Reference answer:**

\[
F_n=\alpha\varphi^n+\beta\psi^n
\]

From the two base conditions, it follows that \(\alpha=1/\sqrt5\), \(\beta=-1/\sqrt5\). Therefore:

\[
F_n=\frac{\varphi^n-\psi^n}{\sqrt5}
\]

### Exercise 4: Call-count recurrence

For the naive recursive `fib` function, set up the base conditions and recurrence for the total number of function calls.

**Reference answer:**

\[
C(0)=C(1)=1
\]

and:

\[
C(n)=1+C(n-1)+C(n-2)
\]

The 1 counts the current call.

### Exercise 5: Call-count solution

Prove:

\[
C(n)=2F_{n+1}-1
\]

**Reference answer:** Set \(G(n)=C(n)+1\). Then G satisfies the Fibonacci recurrence with \(G(0)=G(1)=2\), so \(G(n)=2F_{n+1}\). The formula to be proved follows.

### Exercise 6: Number of additions

For the same `fib` function, set up the recurrence for the number of additions and compute the number of additions when n=5.

**Reference answer:**

\[
A(0)=A(1)=0,\qquad
A(n)=1+A(n-1)+A(n-2)
\]

The solution is \(A(n)=F_{n+1}-1\). Since \(F_6=8\), we have \(A(5)=7\).

### Exercise 7: Distinguishing three quantities

When calling `fib(5)`, the return value is 5. Determine the number of additions and the number of calls.

**Reference answer:**

\[
A(5)=7,\qquad C(5)=15
\]

The value 5, addition count 7, and call count 15 are three different quantities.

### Exercise 8: Stack depth

The call count of naive `fib` is exponential. Can we conclude stack depth is also exponential?

**Reference answer:** No. Maximum depth follows the `fib(n-1)` branch, then `fib(n-2)`, continuously decreasing by one unit until the base case. Depth is \(\Theta(n)\), even though the total number of call nodes is \(\Theta(\varphi^n)\).

### Exercise 9: Memoization

Why does memoization reduce the number of additions from exponential to linear?

**Reference answer:** There are only \(n+1\) index states from 0 to n. Each non-base state is computed and stored only once, so there are \(n-1\) new additions. Subsequent requests for an existing state only perform a lookup.

### Exercise 10: Bit model

Given that the representation length of \(F_n\) is \(\Theta(n)\) bits. If the iterative algorithm performs n additions and adding two k-bit numbers takes \(\Theta(k)\) bit operations, what order is the total bit time?

**Reference answer:**

\[
\sum_{k=1}^{n}\Theta(k)=\Theta(n^2)
\]

Therefore the bit time is \(\Theta(n^2)\) with standard binary addition.

## 17. Key takeaways

The Fibonacci recurrence describes the return value:

\[
F_0=0,\quad F_1=1,\quad F_n=F_{n-1}+F_{n-2}
\]

The characteristic solution gives Binet's formula and shows \(F_n=\Theta(\varphi^n)\), while the binary representation length of the result is only \(\Theta(n)\) bits.

For the naive recursive function, the call count has its own recurrence:

\[
C(0)=C(1)=1,\qquad
C(n)=1+C(n-1)+C(n-2)
\]

and the exact solution is \(C(n)=2F_{n+1}-1=\Theta(\varphi^n)\). The number of additions is \(A(n)=F_{n+1}-1\), while stack depth is only \(\Theta(n)\).

Memoization and iterative algorithms reduce the number of additions to linear in the unit-cost model. When considering large integers, one must also account for the number of bits of the values and the cost of addition. Always set up separate recurrences for value, call count, operation count, time, and memory; the same mathematical result does not mean the same computational cost.
