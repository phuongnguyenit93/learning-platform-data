# Bit-Length Input and the Limits of Value-Based Counting

When analyzing **problem hardness**, one must distinguish two easily confused quantities: **the numeric value written in the input** and **the number of bits needed to represent that value**. A very large positive integer can be written with relatively few bits; conversely, an algorithm that “counts from 1 to that integer” can take a number of steps **exponential in the input length**.

For example, the number \(N=2^{40}=1\,099\,511\,627\,776\) has a binary representation **41 bits** long (one 1 bit and 40 zero bits). Yet a loop performing N steps needs over **one trillion iterations**, which cannot be called polynomial in only **41 bits of input**. Similarly, the Subset Sum problem has a **dynamic programming solution by target sum S** running in \(O(nS)\); that is a **pseudo-polynomial** algorithm rather than polynomial in binary encoding size if S can be very large.

This lesson progresses from integer encoding length, bit and word models of computation, the difference between polynomial and pseudo-polynomial, value-range counting examples, to Subset Sum, DP state correctness proofs, the element-count-based **meet-in-the-middle** algorithm, memory/overflow limits, and distinguishing **weakly NP-complete** from **strongly NP-hard**. A standalone **Java 17+** program is included with two solvers, a brute-force oracle, automated tests, and reproducible output.

## 1. What is “input size” actually?

In many introductory lessons, we write time as \(O(n)\), \(O(n\log n)\), or \(O(n^2)\). Yet the letter n must have a **clear meaning**:

- If the input is an array of n elements, n relates directly to the **number of elements to read**.
- If the input is only **a single integer N**, n is not necessarily N; the binary representation size of N is only about \(\log_2 N\) bits.
- If the input includes both n numbers \(a_i\) and a threshold S, encoding size depends on the **count** of numbers and the **bit-length** of each number, not on n or S alone.

An algorithm is called **polynomial in input size** when its time is bounded by \(O(L^c)\) for some constant c, where L is the **encoding length** (in bits, or characters over a fixed alphabet) of the entire input.

If a problem's input is just a number N written in binary, for N≥1:

\[
\boxed{b(N)=\lfloor\log_2 N\rfloor+1.}
\]

For N=0, by convention it can be represented with **1 bit** as the digit 0.

Examples:

| Decimal N | Binary representation | Bit count |
|---:|---|---:|
| 0 | 0 | 1 |
| 1 | 1 | 1 |
| 2 | 10 | 2 |
| 3 | 11 | 2 |
| 7 | 111 | 3 |
| 8 | 1000 | 4 |
| 15 | 1111 | 4 |
| 16 | 10000 | 5 |
| 1,000 | 1111101000 | 10 |
| 1,000,000 | 11110100001001000000 | 20 |
| \(2^{40}\) | 1 and 40 zero bits | 41 |

Each time N is multiplied by 2, we usually only need to **add one bit**. Thus the growth rate of the **numeric value** and the growth rate of the **representation length** are vastly different.

### How is a sequence of numbers encoded?

Suppose the input consists of n nonnegative integers \(a_1,\ldots,a_n\) plus one number S. Using binary, the total number of bits of the values is of order:

\[
L=\Theta\!\left(n+\sum_{i=1}^{n}\log_2(a_i+1)+\log_2(S+1)\right)
\]

when including delimiters or length encoding under a reasonable convention. This expression captures the key idea: **writing a large number does not require a character count proportional to its own value**.

Exact bit counting depends on formatting, negative signs, how n is described, and separators. However, those standard differences do not turn a \(\Theta(S)\) loop into polynomial in \(\Theta(\log S)\).

## 2. Binary encoding and unary encoding

An integer N can be represented in multiple ways.

**Binary encoding:**

~~~text
N = 13
binary = 1101
4 bits
~~~

**Unary encoding:** uses N symbols to represent N:

~~~text
N = 13
unary = 1111111111111
13 symbols
~~~

For large N:

\[
\boxed{L_{\text{binary}}=\Theta(\log(N+1))}
\]

whereas:

\[
\boxed{L_{\text{unary}}=\Theta(N)}.
\]

If an algorithm counts from 1 to N in \(\Theta(N)\) steps:

- When N is given in **unary**, \(\Theta(N)\) is linear in the representation length.
- When N is given in **binary**, \(\Theta(N)=2^{\Theta(L)}\), which is **exponential** in the bit count on representative inputs.

This explains why when studying whether a numeric algorithm is polynomial, one must always specify **how the input is encoded**. In ordinary integer problems, binary or fixed-base decimal is the natural assumption; decimal also only needs \(\Theta(\log N)\) digits, differing from binary mainly by a constant factor.

## 3. Example of a short input with a very long loop

Consider the program:

~~~java
static long countToN(long n) {
    long result = 0;
    for (long i = 0; i < n; i++) {
        result++;
    }
    return result;
}
~~~

Ignoring the machine `long` range limit and treating this as an algorithmic example, the time is:

\[
T(N)=\Theta(N).
\]

Yet the bit count b of N is only \(\Theta(\log N)\), so when N is near \(2^b\):

\[
\boxed{T(N)=\Theta(2^b)}.
\]

**A loop linear in the value N is not necessarily polynomial in the input length.**

Conversely, if the goal is to compute \(2^N\) as a **compact** expression, simply reading N is small; but if the goal is to **print the entire number \(2^N\) in binary**, the output has N+1 bits. Then **producing the output** alone already requires \(\Omega(N)\) steps. Therefore algorithm evaluation must specify both **input format and output format**; output size cannot be ignored.

### How does fast exponentiation differ?

For computing \(a^N\bmod m\), the **square-and-multiply** algorithm processes the bits of N:

~~~text
result = 1
base = a mod m

while N > 0:
    if lowBit(N) == 1:
        result = result * base mod m
    base = base * base mod m
    N = floor(N/2)
~~~

The loop performs **O(log N)** modular multiplications, i.e., O(b) multiplications in the exponent's bit count. This is far better than multiplying a by itself N times.

However, if m does not fit in a machine word, each modular multiplication is no longer O(1) in the bit model; multi-bit integer multiplication/division cost must be included. The lesson to learn is **reducing the step count from depending on N's value to depending on N's bit count**, while explicitly stating the cost model for arithmetic operations.

## 4. Word-RAM model and bit complexity

In competitive programming, one typically assumes:

- An integer fits within a **word** (e.g., int or long).
- Addition, comparison, array indexing, and basic word operations cost O(1).
- An array of n elements takes O(n) words.

This is the **word-RAM model**, appropriate when data is bounded by machine numeric types.

In the **bit complexity** model, if an integer requires b bits:

- Reading/writing the whole number takes \(\Omega(b)\) bits.
- Adding two b-bit numbers can take O(b) bit operations.
- Classical multiplication takes O(b²) bit operations; faster multiplication algorithms exist.
- Comparison and storage also depend on bit length.

In theoretical hardness analysis, one should not pretend that a **one-million-bit** integer still adds/multiplies in O(1) merely because Java has `BigInteger`.

### Distinguishing two sources of cost

There are two questions:

1. **How many arithmetic operations does the algorithm perform?**
2. **How many bits long are the numbers each operation manipulates?**

An algorithm executing O(n) integer multiplications can have **bit complexity** larger than O(n) if intermediate numbers grow many bits long.

Even so, in this lesson, the biggest danger of **value-based counting** is not merely expensive individual operations, but that the **step count itself directly depends on S or U**, which can grow as \(2^{\text{bit count}}\).

## 5. What is a pseudo-polynomial algorithm?

An algorithm is called **pseudo-polynomial time** when its step count is bounded by a polynomial in the **number of elements** and the **numeric values of the input parameters**, but not necessarily polynomial in the **binary representation length** of those parameters.

For example:

\[
\boxed{T(n,S)=O(nS)}.
\]

This is polynomial in the two quantities **n and S**. Yet if S has b bits, S can be close to \(2^b\), so:

\[
O(nS)=O(n2^b).
\]

In the worst case in b, time can be **exponential in the bit count of S**.

### Pseudo-polynomial is not exponential in n

Two directions of input growth must be clearly distinguished:

- Fix small S, increase n: O(nS) can be very fast.
- Fix small n, increase the bit count b of S: O(nS) can become impractical.
- Fix both n and bit-size, with no paradox: those are finite parameters.

An algorithm can be **pseudo-polynomial**, run very fast on most practical tests, and still **not prove that the problem lies in P** under binary encoding.

### Do not use the label “polynomial” without variables

Writing “the O(nS) DP algorithm is polynomial” omits a condition. The accurate phrasing is:

> The algorithm is polynomial in n and the value S, but **pseudo-polynomial** in the binary encoding size when S is part of the input and not polynomially bounded by input length.

Similarly, `O(C)` in **capacity value C** does not mean `O(b)` in the **b bits** storing C.

## 6. A classic example: Counting Sort over a value range

Suppose we need to sort n integers in \([0,U]\).

**Counting Sort** creates a count array of length U+1 and then:

1. Counts occurrences of each value.
2. Scans the count array to build the result.
3. Can be made stable when relative element order must be preserved by using prefix sums and placing from right to left.

Cost:

\[
\boxed{O(n+U)\text{ time},\quad O(n+U)\text{ space in the standard stable version}.}
\]

If U is only 1000, Counting Sort can be very efficient even for large n.

However, if the input contains a number as large as \(U=10^{12}\), U is written in roughly **40 bits**, whereas a count array nearly **one trillion elements** long is infeasible.

### Common thinking error

“Counting Sort is O(n+U) so it is linear-time sorting” is true only when **U is not too large relative to n or resource limits**. If U is an unbounded integer parameter, time/memory in U can be exponential in the bits describing U.

### Alternatives

- To sort arbitrary integers in `long` range: use **comparison sort** O(n log n), independent of the absolute magnitude of the numbers in word-RAM analysis.
- If the number of **distinct values d** is small: use a `Map`/sparse counter and sort the d keys instead of allocating a length-U array.
- If only checking whether a number appeared: `HashSet` avoids scanning every value from 0 to U.

This is an example of **choosing data structures according to sparsity and value range**.

## 7. Other forms of “value-based counting”

| Method | Value parameter | Typical complexity | What to remember |
|---|---|---|---|
| Counting Sort | value range U | O(n+U) | O(U) memory/counts can be huge |
| Sieve of Eratosthenes up to N | limit N | O(N log log N) | N only needs O(log N) bits as input |
| Subset Sum DP by sum | target sum S | O(nS) | pseudo-polynomial if S is binary-encoded |
| 0/1 Knapsack DP by capacity | capacity W | O(nW) | W may exceed allocation limits |
| Coin Change DP by amount | amount A | O(mA) with m coin types in standard model | value A determines number of states |
| BFS on state space [0..U] | U | O(U + E) for corresponding finite state graph | check whether visiting all states is truly necessary |
| Exponentiation by repeating N times | exponent N | O(N) multiplications | fast squaring drops iterations to O(log N) |

**Not every problem with O(N) time in a value is “unimprovable.”** Some problems have algorithms depending on bit-length, some have block-splitting / meet-in-the-middle techniques, and some enumeration problems inherently have large outputs. One must analyze the **output goal** and **problem structure**, not merely read an O-bound on paper.

## 8. Subset Sum: the illustrative problem for pseudo-polynomiality

**Subset Sum decision problem**:

Given n **nonnegative** integers \(w_0,w_1,\ldots,w_{n-1}\) and a nonnegative target sum S. Does there exist a **subset of indices** I such that:

\[
\boxed{\sum_{i\in I}w_i=S?}
\]

Each position can be chosen **at most once**. This is the **0/1** version, not the version allowing a weight to be used infinitely many times.

Example:

~~~text
weights = [3,34,4,12,5,2]
target  = 9
~~~

A solution exists because:

\[
4+5=9.
\]

Conversely, with the same sequence and target 30, there is no solution:

- If 34 is picked, the sum already exceeds 30.
- If 34 is not picked, the maximum sum from the remaining elements is only \(3+4+12+5+2=26\).

Therefore:

~~~text
target 9  -> true
target 30 -> false
~~~

### Brute-force approach

Each element has two choices—**pick/skip**—forming \(2^n\) subsets. Testing all subsets requires exponential time in n in the general case.

If n=6, there are 64 subsets; for n=60 there are \(2^{60}\) subsets, so direct brute force is unsuitable.

Yet if the numbers and S are small, there is another approach exploiting the **value range of sums**.

## 9. Subset Sum DP by sum S

Build a boolean array:

\[
dp[s]=\text{“can exact sum s be reached from the processed elements”}.
\]

Initially with no elements chosen:

\[
dp[0]=true,\qquad dp[s>0]=false.
\]

When processing a weight \(w\), sum s is reachable if:

- The current element is not taken and s was already reachable; or
- The current element is taken once, so \(s-w\) must have been reachable previously.

Recurrence:

\[
\boxed{
dp_{\text{new}}[s]
=dp_{\text{old}}[s]\lor
(s\ge w\ \land\ dp_{\text{old}}[s-w]).
}
\]

We only need to track s from 0 to S because all weights are **nonnegative**: an intermediate sum exceeding S cannot decrease back to S by adding nonnegative weights.

### Optimizing to one dimension

We do not need to keep both `old` and `new` arrays; we can update in place, provided we iterate **s from high to low**:

~~~text
dp[0] = true

for each weight w:
    for s = S down to w:
        dp[s] = dp[s] OR dp[s-w]

return dp[S]
~~~

Since \(s-w\le s\), iterating **descending** ensures `dp[s-w]` has not been updated by the current weight w in the same pass. Each input position is therefore used at most once.

### Why is ascending iteration wrong for 0/1?

Suppose there is only one weight w=3, target S=6.

If s iterates ascending:

- At s=3, `dp[3]=true` via `dp[0]`.
- At s=6, if we read `dp[3]` which **was just updated from the same weight**, we set `dp[6]=true`.

That amounts to using the number 3 **twice**, violating the 0/1 Subset Sum rule.

**Rule of thumb:**

- **0/1** uses each element at most once: typically iterate s **descending**.
- **Unbounded** allows using a weight type multiple times: can use **ascending** iteration with an appropriate state definition.

Do not memorize rules vaguely; verify whether `dp[s-w]` belongs to the **previous pass** or was already updated in the **current pass**.

## 10. Hand-tracing DP on an example

With:

~~~text
weights = [3,34,4,12,5,2]
target = 9
~~~

List reachable sums ≤9 after each pass:

| Processed elements | Reachable sums ≤9 |
|---|---|
| None yet | {0} |
| Add 3 | {0,3} |
| Add 34 | {0,3} |
| Add 4 | {0,3,4,7} |
| Add 12 | {0,3,4,7} |
| Add 5 | {0,3,4,5,7,8,9} |
| Add 2 | {0,2,3,4,5,6,7,8,9} |

When processing 5, sum 9 appears via **4+5**, because previously `dp[4]=true`.

For target 30, the sum of weights not exceeding 30 is 26, so every state reaching 30 remains false.

### Invariant proving correctness

After processing the first i elements:

> For every s from 0 to S, `dp[s]` is true **if and only if** there exists a subset of the first i positions with sum exactly s.

**Base case:** i=0, only the empty subset gives sum 0.

**Inductive step:** consider element \(w_i\). Every subset of the first i+1 positions either **excludes** i, in which case sum s was reachable from the previous i positions; or **includes** i, in which case the remainder must sum to s−w_i from the previous i positions. The OR formula checks precisely those possibilities.

When updating backward in place, all source states still reflect the previous i positions; thus the update is equivalent to the two-array formula. After n passes, `dp[S]` returns the correct answer.

## 11. Complexity of Subset Sum DP

With n weights and target S:

- The boolean array has **S+1 slots**.
- Each weight examines at most S+1 states.
- Time in the word-RAM model is:

\[
\boxed{O(nS)}.
\]

- Auxiliary space:

\[
\boxed{O(S)}.
\]

This is a huge improvement over \(O(2^n)\) when S is small. Yet if S has b bits, S can be near \(2^b\); then both time and memory can become excessive **even for a relatively small parameter b**.

For example:

~~~text
S = 1_000
bit length ≈ 10
dp boolean length = 1_001  -> small

S = 1_000_000
bit length ≈ 20
dp boolean length = 1_000_001  -> manageable

S = 1_000_000_000_000
bit length ≈ 40
dp boolean length ≈ 1 trillion -> impractical
~~~

Note: in Java, `boolean[]` has allocation overhead, array size limits, and JVM-dependent memory layout; do not multiply slot count by one byte as an exact guarantee on every machine.

### Arithmetic size can break allocation

Do not immediately write:

~~~java
boolean[] dp = new boolean[target + 1];
~~~

when `target` is unchecked. If target=`Integer.MAX_VALUE`, `target+1` **overflows int**. Even if target is a few hundred million, the array can trigger `OutOfMemoryError`.

The code in this lesson sets **explicit resource limits** before allocation. This is not a mathematical limitation of Subset Sum DP; it is an illustrative guard to prevent accidentally running on inputs where the sum-indexed approach is unsuitable.

## 12. Alternative: meet-in-the-middle

When **n is small or moderate** but values are huge, we can use **meet-in-the-middle (MITM)** for Subset Sum:

1. Split the n weights into two halves.
2. Enumerate sums of all subsets of the left half, giving roughly \(2^{\lfloor n/2\rfloor}\) sums.
3. Enumerate sums of all subsets of the right half, giving roughly \(2^{\lceil n/2\rceil}\) sums.
4. Sort the right-half sums.
5. For each left sum x not exceeding S, binary search for a right sum equal to **S−x**.

If x+y=S is found, a subset reaching the target exists; otherwise, none exists.

### Why is MITM correct?

Every subset of all n positions splits **uniquely** into:

- A subset of positions from the left half.
- A subset of positions from the right half.

The total subset sum is **left sum + right sum**. MITM enumerates all possible sums of each half and checks for a pair summing to S. No subset is missed.

### Complexity

Let \(m=\lceil n/2\rceil\).

- Number of sums per half: \(O(2^m)\).
- Using lowest-bit recurrence to generate sums: O(\(2^m\)) additions, besides storage cost.
- Sorting the right half: O(\(2^m m\)).
- Binary search per left sum: O(m), total O(\(2^m m\)).

Therefore:

\[
\boxed{\text{Time }O(n2^{n/2}),\quad
\text{space }O(2^{n/2}).}
\]

Here \(2^{n/2}\) omits rounding differences when n is odd.

MITM **is not polynomial in n**; it remains exponential in n, yet reduces \(2^n\) down to about \(2^{n/2}\), and notably **does not allocate an array of length S**.

### When is MITM appropriate?

- n≈30–40, while weights or target sum can be huge.
- Sufficient memory to store one half's sums.
- Possible to enumerate all subsets of **each half**, even though \(2^n\) subsets of the whole sequence cannot be traversed.

The Java code caps n≤36 to avoid accidentally creating giant arrays; that is an **example resource policy**. For n=36, each half has at most \(2^{18}=262\,144\) sums, far more manageable than \(2^{36}\) subsets of the entire array.

## 13. Same input, two different complexity directions

Given:

~~~text
weights = [1_000_000_000_039,
           1_000_000_000_061,
           11, 13, 29]

target = 1_000_000_000_050
~~~

The target sum has about **40 bits**, whereas n is only 5.

With value-based Subset Sum, creating `dp[0..target]` would require over **one trillion states** — completely unsuitable.

With MITM:

- Left half has 2 elements: at most \(2^2=4\) sums.
- Right half has 3 elements: at most \(2^3=8\) sums.
- Finds a pair: \(1\,000\,000\,000\,039+11=1\,000\,000\,000\,050\).

Hence the result is **true**, despite the huge target.

If target is changed to \(1\,000\,000\,000\,051\), no combination of the five weights reaches that exact target, so the result is **false**.

### Choosing by parameter regime

| Condition | Typically suitable algorithm |
|---|---|
| Large n, small target sum S | DP by sum O(nS) |
| Small n, huge S | MITM O(n2^(n/2)) |
| Very small n | Direct subset brute force O(2^n) easy to write |
| Large n, and S is also huge | Look for special structure, approximation methods, branch-and-bound, or accept high hardness |
| Approximate solution acceptable instead of exact decision | Consider suitable approximation schemes |
| Negative weights | Nonnegative DP here does not apply directly; need shifted/different state representation |

**Do not claim MITM is better than DP in every case.** If n=200 and S=1000, O(nS) DP is very lightweight, whereas \(2^{100}\) sums per half is infeasible.

## 14. Why is Subset Sum a prominent example in complexity?

The **Subset Sum** decision problem with binary-encoded positive integers is **NP-complete**. Yet it has a **pseudo-polynomial** DP algorithm by sum value.

There is no contradiction here:

- “NP-complete” in standard classification evaluates inputs under a **succinct** encoding, such as binary.
- “O(nS) DP” allows runtime to depend directly on the **value S**, whereas S can grow exponentially in the number of input bits.
- Therefore DP is not evidence of a polynomial-time algorithm in **input bit length**.

Subset Sum is commonly called **weakly NP-complete** because an appropriate pseudo-polynomial algorithm exists. The term “weakly” does **not** mean “easy in all cases”; it distinguishes such problems from those where even if the numbers appearing are bounded small enough relative to input size, NP-hardness persists in the **strong** sense.

### Comparison with strongly NP-hard

A classic example of **strongly NP-complete** is **3-Partition** under its specific arithmetic constraints. Briefly, its hardness remains even when numeric values are polynomially bounded in the size of the corresponding description.

If a strongly NP-complete decision problem had a pseudo-polynomial algorithm in the standard sense, one would obtain a polynomial-time algorithm on those polynomially bounded numeric instances; that would imply **P=NP**. Hence, assuming **P≠NP**, one does not expect a pseudo-polynomial algorithm solving every instance of a strongly NP-hard problem exactly.

**Note:** This is a distinction about **hardness in computational theory**, not a rule to classify a real-world problem solely by seeing large or small numbers. To apply it, one must examine the exact problem definition, encoding, and relevant polynomial-time reductions.

## 15. Bitset DP and optimizations that do not change pseudo-polynomiality

In Subset Sum, a common optimization uses a **bitset**. Bit s is 1 when sum s is reachable:

~~~text
reachable bitset starts with bit 0 = 1

for each weight w:
    reachable |= (reachable << w)
~~~

Left-shifting by w bits shifts every old sum s to s+w. The OR keeps both the “skip” and “take” cases for the current weight.

If the bitset is represented by **machine words** of W bits, each pass processes multiple states per word operation. A rough bound in the word-RAM model is:

\[
O(n\lceil S/W\rceil)
\]

word operations, plus shift/OR and boundary management costs depending on implementation.

This is often a major optimization over a boolean array for moderate S. Still, remember:

\[
\boxed{\text{Bitset still requires }\Theta(S)\text{ bits of memory}.}
\]

If S≈\(10^{12}\), bitset still cannot resolve the **huge value range** issue. It improves the **constant / word-level throughput**, without turning the algorithm into polynomial in \(\log S\).

### Other improvement directions

- **Sparse set of reachable sums:** store only sums that actually appear instead of all s from 0..S; helpful when reachable sums are sparse, though in the worst case the count of distinct sums can still grow very large.
- **Meet-in-the-middle:** trades dependence on S for exponential dependence on n/2.
- **Branch-and-bound:** prunes branches unable to reach the target using upper/lower bounds; can work very well on specific data, yet does not guarantee polynomial time on all instances.
- **Approximation:** if an optimization variant tolerates error, values can be scaled or an approximation scheme used in problems like Knapsack. Do not call an approximation an exact solver when the problem requires deciding exact equality to S.

## 16. Integer bit length and numeric overflow in Java

Java provides primitive and arbitrary-precision integer types:

- `int`: 32-bit signed.
- `long`: 64-bit signed.
- `BigInteger`: arbitrary-length integers, bounded practically by memory and time.

A maximum nonnegative `long` has value:

\[
2^{63}-1.
\]

It occupies **64 bits in signed two's complement representation**, yet the number of bits **needed to write the nonnegative magnitude** \(2^{63}-1\) is 63. The two concepts “data type width” and “bit-length of a value” **are not the same**.

### Counting bits with BigInteger

For a nonnegative integer N:

~~~java
int bitLength = BigInteger.valueOf(N).bitLength();
~~~

For example, `1_000_000_000_000L` requires **40 bits** in unsigned binary. For value 0, `BigInteger.ZERO.bitLength()` returns 0 per the BigInteger API; if “digit count of representing 0” is needed by academic convention, use **1**, and do not mix the two conventions.

### Never add first and check overflow later

Given two positive `long` values x, y, the expression `x+y` can overflow to negative before comparing with S. One can use:

~~~java
long sum = Math.addExact(x, y);
~~~

to receive `ArithmeticException` instead of a silent wrap-around error. For ranges beyond `long`, use `BigInteger` and analyze operation costs by bit length.

In the MITM example, the program uses `Math.addExact` when generating subset sums. If a combination exceeds `long`, the program **refuses to continue** rather than silently returning a potentially wrong answer. This is a documented limitation of the `long`-based version; supporting arbitrary sums requires a **`BigInteger` version**.

## 17. Java 17+: Value-based DP, MITM, and brute-force oracle

The following program **BitLengthAndPseudoPolynomialDemo.java** demonstrates two solvers for **nonnegative Subset Sum** under the same contract:

- Nonnegative `long[]` weights; each **position chosen at most once**.
- Nonnegative target sum. The empty subset sums to 0, so target=0 is always true.
- `subsetSumByValue`: `int target` to allocate the sum-indexed array; rejects target>2,000,000 per the **demo RAM budget**. Weights larger than target can be skipped because all weights are nonnegative.
- `subsetSumMeetInMiddle`: `long target`; supports n≤36 in the demo; allocates no array indexed by target; uses `Math.addExact` when generating sums of each half.
- `bruteOracle`: tests small element counts via an include/exclude recursion tree, without DP or MITM.
- Includes small targets, a 40-bit target, an impossible case, allocation guard, negative weight rejection, and **400 fixed-seed test cases**.

**Standalone program on Java 17 or later:**

~~~java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.Objects;
import java.util.Random;

public class BitLengthAndPseudoPolynomialDemo {
    static final int DP_TARGET_LIMIT = 2_000_000;
    static final int MITM_ITEM_LIMIT = 36;

    static void validateWeights(long[] weights) {
        Objects.requireNonNull(weights, "weights");
        for (long w : weights) {
            if (w < 0) {
                throw new IllegalArgumentException(
                    "weights must be nonnegative"
                );
            }
        }
    }

    // 0/1 Subset Sum by numeric target S.
    // O(n*S) time, O(S) memory. Not polynomial in bit-length of S.
    static boolean subsetSumByValue(long[] weights, int target) {
        validateWeights(weights);
        if (target < 0) {
            throw new IllegalArgumentException(
                "target must be nonnegative"
            );
        }
        if (target > DP_TARGET_LIMIT) {
            throw new IllegalArgumentException(
                "target exceeds demo memory budget (2000000)"
            );
        }

        boolean[] reachable = new boolean[target + 1];
        reachable[0] = true;

        for (long weight : weights) {
            if (weight > target) {
                continue;
            }

            int w = (int) weight;
            // Descending order: each input position used at most once.
            for (int sum = target; sum >= w; sum--) {
                if (reachable[sum - w]) {
                    reachable[sum] = true;
                }
            }
        }
        return reachable[target];
    }

    // Subset sums of a range [from,to) of at most 18 positions.
    // DP over masks reuses sums of smaller masks.
    static long[] enumerateSums(
        long[] weights, int from, int to
    ) {
        int len = to - from;
        int count = 1 << len;
        long[] sums = new long[count];

        for (int mask = 1; mask < count; mask++) {
            int bit = Integer.numberOfTrailingZeros(mask);
            int priorMask = mask & (mask - 1);
            sums[mask] = Math.addExact(
                sums[priorMask], weights[from + bit]
            );
        }
        return sums;
    }

    // No array indexed by target value.
    // O(n*2^(n/2)) time, O(2^(n/2)) memory for n<=36.
    static boolean subsetSumMeetInMiddle(
        long[] weights, long target
    ) {
        validateWeights(weights);
        if (target < 0) {
            throw new IllegalArgumentException(
                "target must be nonnegative"
            );
        }
        if (weights.length > MITM_ITEM_LIMIT) {
            throw new IllegalArgumentException(
                "too many elements for meet-in-middle demo (max 36)"
            );
        }

        int mid = weights.length / 2;
        long[] left = enumerateSums(weights, 0, mid);
        long[] right = enumerateSums(
            weights, mid, weights.length
        );
        Arrays.sort(right);

        for (long leftSum : left) {
            if (leftSum > target) {
                continue; // Remaining sums are nonnegative.
            }
            long requiredRight = target - leftSum;
            if (Arrays.binarySearch(right, requiredRight) >= 0) {
                return true;
            }
        }
        return false;
    }

    // Independent exponential oracle, only for tiny instances.
    // "remaining" never becomes negative because weights >= 0.
    static boolean bruteOracle(
        long[] weights, int index, long remaining
    ) {
        if (remaining == 0) {
            return true;
        }
        if (index == weights.length) {
            return false;
        }

        // Choose current position, if it cannot exceed remaining.
        if (weights[index] <= remaining
                && bruteOracle(
                    weights, index + 1,
                    remaining - weights[index]
                )) {
            return true;
        }
        // Or skip current position.
        return bruteOracle(weights, index + 1, remaining);
    }

    static void crossCheckRandomCases() {
        Random rng = new Random(2026L);
        int cases = 400;

        for (int t = 0; t < cases; t++) {
            int n = rng.nextInt(15); // n in [0,14].
            long[] weights = new long[n];
            for (int i = 0; i < n; i++) {
                weights[i] = rng.nextInt(31);
            }
            int target = rng.nextInt(151);

            boolean dp = subsetSumByValue(weights, target);
            boolean mitm = subsetSumMeetInMiddle(
                weights, target
            );
            boolean brute = bruteOracle(
                weights, 0, target
            );

            if (dp != mitm || dp != brute) {
                throw new AssertionError(
                    "Mismatch on test " + t
                    + ": weights=" + Arrays.toString(weights)
                    + ", target=" + target
                );
            }
        }

        System.out.println(
            "Cross-check DP/MITM/brute: PASS (400 cases)"
        );
    }

    public static void main(String[] args) {
        long[] small = {3, 34, 4, 12, 5, 2};
        long[] large = {
            1_000_000_000_039L,
            1_000_000_000_061L,
            11L, 13L, 29L
        };
        long hugeTarget = 1_000_000_000_050L;

        System.out.println(
            "Binary bits for 1000000000000: "
            + BigInteger.valueOf(
                1_000_000_000_000L
            ).bitLength()
        );
        System.out.println(
            "Small weights: " + Arrays.toString(small)
        );
        System.out.println(
            "DP target 9: " + subsetSumByValue(small, 9)
        );
        System.out.println(
            "DP target 30: " + subsetSumByValue(small, 30)
        );
        System.out.println(
            "DP target 0: " + subsetSumByValue(small, 0)
        );
        System.out.println(
            "MITM target 9: " + subsetSumMeetInMiddle(small, 9)
        );
        System.out.println(
            "MITM target 30: " + subsetSumMeetInMiddle(small, 30)
        );
        System.out.println(
            "Large target bit length: "
            + BigInteger.valueOf(hugeTarget).bitLength()
        );
        System.out.println(
            "MITM large target: "
            + subsetSumMeetInMiddle(large, hugeTarget)
        );
        System.out.println(
            "MITM nearby target: "
            + subsetSumMeetInMiddle(
                large, 1_000_000_000_051L
            )
        );

        try {
            subsetSumByValue(small, 5_000_000);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                "DP memory guard: " + ex.getMessage()
            );
        }

        try {
            subsetSumMeetInMiddle(new long[] {5, -1}, 4);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                "Negative weight rejected: " + ex.getMessage()
            );
        }

        crossCheckRandomCases();
    }
}
~~~

Save the code as **BitLengthAndPseudoPolynomialDemo.java**, then compile and run:

~~~bash
javac -encoding UTF-8 BitLengthAndPseudoPolynomialDemo.java
java BitLengthAndPseudoPolynomialDemo
~~~

**Stdout with the fixed inputs and seed:**

~~~text
Binary bits for 1000000000000: 40
Small weights: [3, 34, 4, 12, 5, 2]
DP target 9: true
DP target 30: false
DP target 0: true
MITM target 9: true
MITM target 30: false
Large target bit length: 40
MITM large target: true
MITM nearby target: false
DP memory guard: target exceeds demo memory budget (2000000)
Negative weight rejected: weights must be nonnegative
Cross-check DP/MITM/brute: PASS (400 cases)
~~~

### Meaning of the two large-target lines

The number 1,000,000,000,000 is written in **40 bits** in binary. Meanwhile, the MITM example solves Subset Sum with target 1,000,000,000,050 by enumerating at most 4+8 sums of the two halves, rather than allocating an array of 1,000,000,000,051 slots.

The `true` result comes from \(1\,000\,000\,000\,039+11\). The nearby target 1,000,000,000,051 cannot be formed by any subset of the five sample weights.

### Demo boundaries are intentional

- DP **does not** claim target>2,000,000 is always unsolvable. It reports a memory budget error because the **value-indexed implementation** is unsuitable for that input.
- MITM **does not** claim n>36 has no solution. It rejects because the number of subsets to store grows quickly with n.
- If a subset sum exceeds `long`, `Math.addExact` throws an arithmetic error. That is not a false answer for Subset Sum.
- The code does not support negative weights in either method; nonnegativity is an assumption in the pruning proofs for sums >target.

## 18. Why does the Java code use two target types?

`subsetSumByValue` uses `int target` because it needs the array `reachable[target+1]`. In Java, array length is an `int` and is also limited by RAM, so even a target of 1 billion is quite impractical here.

`subsetSumMeetInMiddle` uses `long target` because it **does not index an array by target**. MITM's arrays are indexed by **subset mask of one half**, of length \(2^{n/2}\) under the demo limit. A large target only affects `long` addition/subtraction and comparison values, not directly determining how many slots are allocated.

However, this does not mean MITM has arithmetic complexity independent of every input's bit length. In word-RAM, `long` addition/comparison counts as O(1); if `BigInteger` were used for values thousands of bits long, each operation would still carry bit-level cost. The key point is that MITM **avoids linear dependence on the numeric value of target**.

## 19. Testing and independent verification

The code includes `bruteOracle`:

- At each position i, try **taking** if the weight does not exceed remaining sum.
- If not found, try **skipping** that position.
- When remaining sum reaches 0, return true.
- When positions are exhausted with remaining sum non-zero, return false.

With nonnegative weights, keeping **remaining** nonnegative is exact: if a weight already exceeds what is left, taking it cannot help reach the target.

This oracle uses no `dp[s]` array, no half generation, and no binary search, so it is an **independent** check against the two main solvers. It has \(O(2^n)\) worst-case time, so **use it only on small n**.

### Essential test cases

| Input | Target | Result |
|---|---:|---|
| [] | 0 | true, empty subset |
| [] | 1 | false |
| [0] | 0 | true |
| [0] | 1 | false |
| [0,1,0] | 1 | true |
| [2,4,8] | 6 | true |
| [2,4,8] | 7 | false |
| [2,2,2] | 4 | true, pick two positions |
| [2,2,2] | 8 | false |
| [3,34,4,12,5,2] | 9 | true |
| [3,34,4,12,5,2] | 30 | false |
| [1,000,000,000,039, 11] | 1,000,000,000,050 | true via MITM |

In particular, test **zeros**. When weight w=0, descending DP updates produce no new sums because `reachable[s] |= reachable[s]`. A zero element does not create reachability for a positive sum if it was not already reachable.

### Why not test only a few nice examples?

An ascending-loop bug for 0/1 may stay hidden on inputs that already have many duplicate elements, yet will show up immediately on `weights=[3]`, target=6: the correct answer must be false.

An unchecked `target+1` allocation bug may only appear when target is very large. A bug casting `long` down to `int` can turn weights exceeding 2³¹ into negative numbers even if small examples pass.

In the program:

- 400 cases with n∈[0,14], weights in [0,30], and target in [0,150] are generated from `Random(2026L)`.
- Each case verifies `DP == MITM == bruteOracle`.
- Failure messages include the test number, weights array, and target for reproducibility.

**Note:** agreement across the three algorithms on small tests is empirical evidence; general correctness relies on DP invariants and MITM's subset-splitting argument.

## 20. Edge cases and practicality

### A. Target S=0

With nonnegative weights, the empty subset sums to 0, so the answer is **true** regardless of whether the array is empty. If the problem requires a **nonempty subset**, that is a problem with a different contract; do not keep the rule returning true for an empty array.

### B. Multiple equal elements

Subset Sum selects **indices**, not distinct values. With [2,2,2], target=4 is reached by choosing **two positions** holding 2. A single position cannot be used twice.

### C. Zero weights

A 0 element can be picked or skipped without changing the sum. For the **existence decision** problem, it does not change reachable sums; for the **subset-counting** problem, it can double the number of ways, so counting logic cannot be reused unchanged.

### D. Negative weights

If negative weights exist, pruning intermediate sums >S **is no longer valid**, because a later negative number can pull the sum back down to S. A different model and bounds are needed: offset sum range, hash set of reachable sums, signed MITM, etc.

Both Java solvers **actively reject negatives**, keeping the contract clear and preventing wrong results from applying an invalid proof.

### E. Total weight may overflow long

Even when each weight is a valid positive `long`, the sum of several numbers can exceed Long.MAX_VALUE. In MITM, generating a subset sum uses `Math.addExact` to signal an error on overflow.

If arbitrary inputs with values beyond `long` must be supported, design with `BigInteger` and re-evaluate arithmetic costs. Do not truncate to `int`, take modulo, or allow wrap-around “to save memory”; those changes turn the problem into a different one.

### F. Sum of all weights less than S

With nonnegative weights, if \(\sum_i w_i<S\), the answer is certainly false. One can pre-check this to optimize, yet **must sum safely**, e.g., using overflow-checked addition or capping the running sum at S.

### G. Output size

If a problem requires **enumerating all subsets** summing to S, there may be exponentially many results. Even when **existence decision** solves quickly on some input classes, enumerating all solutions has at least a minimum cost proportional to total output size.

Do not compare the runtime of a **decision** problem against an **enumeration** problem as if they had the same amount of output to produce.

## 21. Common mistakes when evaluating hardness

1. **Equating the integer N with input size**, when N may only need O(log N) bits.
2. **Concluding O(N) is linear in the input** when the input only contains binary-encoded N.
3. **Omitting whether binary or unary encoding is used**, making “polynomial” claims unverifiable.
4. **Ignoring the bit-length of weights and target** in arithmetic problems.
5. **Calling O(nS) polynomial-time in binary input** without an assumption bounding S.
6. **Assuming pseudo-polynomial means an approximation algorithm**, whereas Subset Sum DP gives exact answers within its supported range.
7. **Assuming pseudo-polynomial is always slow**, even though for small S DP can outperform any exponential-in-n approach.
8. **Assuming pseudo-polynomial is always fast**, overlooking cases where S≈2^b.
9. **Using the bit width of a fixed `long` type to claim all arithmetic on arbitrary numbers is O(1)**, forgetting BigInteger/bit complexity.
10. **Iterating DP upward in a 0/1 problem**, accidentally reusing the same element multiple times.
11. **Using a sum-indexed DP 0..S with negative weights**, breaking both the proof and array indexing.
12. **Allocating an array of size `target+1` without checking `int` overflow**, potentially producing a negative size.
13. **Looking only at O(nS) time while ignoring O(S) memory**, running out of RAM before finishing.
14. **Thinking a bitset removes dependence on S**, when it still needs Θ(S) bits.
15. **Using Counting Sort over a range up to 10¹²** when n is only a few elements.
16. **Treating N loop iterations as the digit count of N**, confusing value with encoding.
17. **Choosing meet-in-the-middle when n is huge**, creating an unallocatable 2^(n/2) array.
18. **Thinking MITM is polynomial-time in n**, when its cost is still exponential in n/2.
19. **Not checking overflow when generating subset sums**, giving wrong true/false answers due to wrap-around.
20. **Casting `long` down to `int` just to index an array**, corrupting large values.
21. **Confusing exact algorithms with approximation algorithms**, especially when rounding/scaling weights.
22. **Thinking that Subset Sum having DP means it cannot be NP-complete**, overlooking pseudo-polynomiality.
23. **Calling weakly NP-complete “easy”**, even though hard instances exist when values have many bits.
24. **Thinking strongly NP-hard problems can have no good algorithms on special instances**, whereas restricted input classes can have specialized solutions.
25. **Ignoring output size**, then claiming an algorithm enumerating billions of results can run in polynomial time in a short input.
26. **Using the same symbol n for both element count and numeric value**, making complexity arguments ambiguous.
27. **Not specifying word-RAM vs bit model** when multiplying large integers.
28. **Setting a hard memory threshold and calling exceeding inputs unsolvable**, rather than reporting that the method does not support them.
29. **Using a brute-force oracle for large n**, causing the test suite never to finish.
30. **Testing only solvable inputs**, skipping impossible targets, zeros, and weights larger than S.
31. **Ignoring the empty subset case**, wrongly returning false when S=0 under the current contract.
32. **Confusing number of ways with existence**, using boolean DP to return solution counts.
33. **Failing to distinguish value range U from distinct value count d**, missing sparse solutions.
34. **Using a fixed-word model to discuss asymptotic complexity of arbitrary-size numbers**, omitting multi-bit reading and processing costs.

## 22. Self-study questions

**Exercise 1.** How many bits does N=8 need in binary representation?

*Answer:* **4 bits**, because 8=1000₂.

**Exercise 2.** If a positive integer N has b bits, what range does N lie in?

*Answer:* \(2^{b-1}\le N\le2^b-1\).

**Exercise 3.** Is a loop running N times O(b) in the b bits representing N?

*Answer:* No; it is Θ(N), which can be \(\Theta(2^b)\).

**Exercise 4.** What is the length difference between unary and binary representations of N?

*Answer:* Unary Θ(N), binary Θ(log(N+1)).

**Exercise 5.** Why can Counting Sort on U=10¹² be infeasible?

*Answer:* It needs a counting range of size Θ(U) even though U only takes about 40 bits to describe.

**Exercise 6.** What does decision Subset Sum ask?

*Answer:* Whether there exists a subset of indices whose weights sum to exactly S.

**Exercise 7.** With [3,34,4,12,5,2], does target=9 have a solution?

*Answer:* **Yes**, pick 4 and 5.

**Exercise 8.** With the same sequence, does target=30 have a solution?

*Answer:* **No**, because without picking 34 the maximum sum is only 26.

**Exercise 9.** How much time/memory does DP by sum S take?

*Answer:* O(nS) time and O(S) memory, in the word-RAM model.

**Exercise 10.** Why is this DP called pseudo-polynomial?

*Answer:* Because S can have b bits while its value S is near 2^b, so O(nS) is not necessarily polynomial in b.

**Exercise 11.** Why must 0/1 DP iterate s descending?

*Answer:* To avoid using a state just created by the current weight, preventing the same element from being selected twice.

**Exercise 12.** With a single element of weight 3 and target=6, what is the 0/1 answer?

*Answer:* **False**; position 3 cannot be used twice.

**Exercise 13.** When is MITM more sensible than DP by sum?

*Answer:* When n is small/moderate while target and weights are very large.

**Exercise 14.** What is the asymptotic cost of meet-in-the-middle Subset Sum?

*Answer:* O(n2^(n/2)) time and O(2^(n/2)) memory.

**Exercise 15.** Why does MITM not depend linearly on target?

*Answer:* It enumerates subsets by **the number of elements in each half**, then searches for complementary sum pairs without allocating an array over s from 0 to S.

**Exercise 16.** With n=36, at most how many subsets does each half have?

*Answer:* \(2^{18}=262\,144\).

**Exercise 17.** Roughly how large can a 40-bit target be?

*Answer:* Between \(2^{39}\) and \(2^{40}-1\), i.e., hundreds of billions to over a trillion.

**Exercise 18.** Does using `long` guarantee summing any subset will not overflow?

*Answer:* No. The sum of several positive `long`s can exceed Long.MAX_VALUE; overflow checks or `BigInteger` are required.

**Exercise 19.** Subset Sum is NP-complete yet has a pseudo-polynomial DP; is there a contradiction?

*Answer:* No. NP-complete assumes binary encoding; O(nS) can be exponential in the bits of S.

**Exercise 20.** When is an algorithm called polynomial-time in the input?

*Answer:* When its runtime is bounded by a polynomial in the **encoding length of the entire input** under the stated model of computation.

**Exercise 21.** Does Bitset DP make the problem polynomial in log S?

*Answer:* No; it still requires Θ(S) state bits.

**Exercise 22.** If n=200, S=1000, should DP or MITM be preferred?

*Answer:* **DP** O(nS) is far more feasible, whereas 2^100 sums per half in MITM is too large.

**Exercise 23.** With negative weights, can all intermediate sums >S be discarded?

*Answer:* No; later negative weights can bring the sum back down to S.

**Exercise 24.** If the input asks to enumerate all solutions, is analyzing decision time enough?

*Answer:* Not enough; **output size** must also be accounted for, which can be exponential.

**Exercise 25.** If the code caps target≤2,000,000 and errors on larger targets, does that mean large targets have no solution?

*Answer:* No; it only means the **value-based DP method in the demo** exceeded its resource limit.

**Exercise 26.** Which parts of an analysis change depending on whether word-RAM or bit complexity is used?

*Answer:* The cost of addition, multiplication, comparison, and storage of multi-bit numbers; assumptions on word size and intermediate number bit-lengths must be stated.

**Summary:** The hardness of numeric algorithms must be evaluated by **input encoding length**, not merely parameter values. An integer N may need only \(\Theta(\log N)\) bits, so iterating \(\Theta(N)\) steps can be **exponential in bit count**. Algorithms like O(n+U) Counting Sort, O(nS) Subset Sum DP, and O(nW) Knapsack DP are very useful when value ranges are small, yet become **pseudo-polynomial** or hard to use when numeric parameters are large. In nonnegative Subset Sum, sum-based DP takes O(nS) time / O(S) memory; meet-in-the-middle replaces dependence on S with \(O(n2^{n/2})\) time / \(O(2^{n/2})\) memory, fitting when n is small and target is large. Java 17 demonstrates both solvers, a brute-force oracle, resource thresholds, overflow protection, and broad test coverage; choosing a method must rely on **n, value bit-lengths, memory budget, and required output format**, rather than reading Big-O notation without what the parameters mean.
