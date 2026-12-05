# Comparing constant, logarithmic, polynomial, and exponential growth

As the input size `n` increases, the running time or memory usage of an algorithm often grows according to a function of `n`. Some algorithms grow very slowly, such as `log n`; some grow linearly or polynomially, such as `n`, `n²`; and some grow exponentially, such as `2ⁿ`. Comparing these growth types helps predict which algorithms remain feasible as data grows larger.

In the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module, comparing growth connects functions, limits, inequalities, and mathematical reasoning with the analysis of algorithm correctness and efficiency. We need to look at behavior when `n` is sufficiently large, while understanding that constants and practical input sizes still affect performance at small scales.

## 1. Meaning of function growth

Consider a function `T(n)` representing the number of operations or amount of resources required when the input has size `n`. We care about how `T(n)` changes as `n` increases.

Examples:

- `T(n)=7`: cost does not depend on input size.
- `T(n)=3 log₂ n + 5`: cost grows slowly as `n` increases.
- `T(n)=4n+10`: cost grows linearly.
- `T(n)=2n²+3n+1`: cost grows quadratically.
- `T(n)=3ⁿ`: cost grows exponentially.

In asymptotic analysis, we typically assume `n` is a positive integer and examine behavior as `n→∞`. Cost functions are usually non-negative from some point onward. Values at the small beginning of the domain may need special handling, but they do not determine the asymptotic growth class.

## 2. Big-O, Big-Ω, and Θ notation

To compare two functions `f(n)` and `g(n)`, we use asymptotic notations.

In the definitions below, assume `f` and `g` are non-negative from some point onward; one can choose `n₀` sufficiently large so that the inequalities are considered on that domain.

### Big-O — asymptotic upper bound

We write:

\[
f(n)=O(g(n))
\]

if there exist constants `c>0` and `n₀` such that:

\[
0\le f(n)\le c\,g(n)
\quad\text{for all }n\ge n_0.
\]

This means that from a sufficiently large size onward, `f` does not exceed a constant multiple of `g`.

### Big-Ω — asymptotic lower bound

We write:

\[
f(n)=\Omega(g(n))
\]

if there exist `c>0`, `n₀` such that:

\[
0\le c\,g(n)\le f(n)
\quad\text{for all }n\ge n_0.
\]

This means `f` is no smaller than a constant multiple of `g` when `n` is sufficiently large.

### Θ — same growth order

We write:

\[
f(n)=\Theta(g(n))
\]

if there exist `c₁,c₂>0` and `n₀` such that:

\[
0\le c_1g(n)\le f(n)\le c_2g(n)
\quad\text{for all }n\ge n_0.
\]

This means the two functions bound each other by constant multiples, so they have the same growth order.

Example:

\[
5n^2+3n+7=\Theta(n^2).
\]

### Little-o and little-ω

These two notations describe strict growth relationships:

\[
f(n)=o(g(n))
\]

if `f` grows slower than `g` in the sense that the ratio approaches 0; similarly:

\[
f(n)=\omega(g(n))
\]

if `f` grows faster than `g` in the sense that `f/g` approaches infinity.

For functions that are positive from some point onward, limits can be used:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0
\quad\Rightarrow\quad f(n)=o(g(n)),
\]

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=c,
\quad 0<c<\infty
\quad\Rightarrow\quad f(n)=\Theta(g(n)),
\]

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=\infty
\quad\Rightarrow\quad f(n)=\omega(g(n)).
\]

If the ratio does not have a limit, one must use the definition directly or other bounds; one cannot conclude using the limit rules above alone.

## 3. Constant growth — `Θ(1)`

A function has constant growth if its value is bounded above and below by positive constants when `n` is sufficiently large:

\[
f(n)=\Theta(1).
\]

For example, `f(n)=7` and `f(n)=12+0.01n⁰` are both `Θ(1)`. In algorithms, several operations are typically treated as constant:

- Accessing an array element by index in the random-access model.
- Comparing two fixed-word-length integers in the unit-cost model.
- Reading or writing a fixed-size variable.

Example:

```java
int first = values[0];
boolean found = first == target;
```

If array access and comparison are considered constant operations, the code snippet above has cost `Θ(1)` with respect to the number of elements in the array.

**Note:** constant cost depends on the computation model. If integers can be arbitrarily long, addition or multiplication of large numbers does not necessarily have constant cost in the number of bits of the operands.

## 4. Logarithmic growth — `Θ(log n)`

The logarithmic function grows very slowly compared to positive powers of `n`. For a base `b>1`:

\[
\log_b n=\frac{\ln n}{\ln b}.
\]

Changing the base only multiplies the logarithmic function by a constant, so all fixed bases greater than 1 yield the same asymptotic class:

\[
\log_2 n=\Theta(\log_{10}n)=\Theta(\ln n).
\]

### Binary search algorithm example

Binary search on a sorted array eliminates half of the search region after each comparison. After `k` steps, the remaining region size is at most approximately:

\[
\frac{n}{2^k}.
\]

For the remaining region to have size at most 1, we need:

\[
\frac{n}{2^k}\le1
\quad\Longleftrightarrow\quad
k\ge\log_2 n.
\]

Hence the number of steps is `Θ(log n)`.

```java
static int binarySearch(int[] a, int target) {
    int low = 0;
    int high = a.length - 1;

    while (low <= high) {
        int mid = low + (high - low) / 2;
        if (a[mid] == target) {
            return mid;
        }
        if (a[mid] < target) {
            low = mid + 1;
        } else {
            high = mid - 1;
        }
    }
    return -1;
}
```

Each loop iteration reduces the search interval by at least nearly half, so the running time is `O(log n)`; in cases where all search levels must be traversed, the depth is `Θ(log n)`.

Other examples with logarithmic growth include finding a position in a balanced search tree and the number of times a value must be doubled to exceed a threshold `n`.

## 5. Polynomial growth — `Θ(n^d)`

A polynomial function in `n` has the form:

\[
p(n)=a_dn^d+a_{d-1}n^{d-1}+\cdots+a_1n+a_0.
\]

If `a_d>0` and `d` is the highest degree with a nonzero coefficient, then:

\[
\boxed{p(n)=\Theta(n^d).}
\]

When `n` is large, the highest-degree term dominates the growth; lower-degree terms and fixed coefficients do not change the Θ class.

Example:

\[
4n^3+2n^2+100n+9=\Theta(n^3).
\]

Some common polynomial classes:

| Function | Growth class | Typical example |
|---|---|---|
| `n` | `Θ(n)` | Traversing an array |
| `n²` | `Θ(n²)` | Examining all pairs of elements |
| `n³` | `Θ(n³)` | Examining all triples of elements |
| `n^d`, fixed `d>0` | `Θ(n^d)` | Nested loops of fixed depth |

### Two-loop example

```java
for (int i = 0; i < n; i++) {
    for (int j = 0; j < n; j++) {
        process(i, j);
    }
}
```

The inner body runs `n` times for each `i`, and there are `n` values of `i`, so the total number of runs is:

\[
T(n)=\sum_{i=1}^{n}n=n^2=\Theta(n^2).
\]

If the number of nested loops is a constant `d`, and each loop runs proportionally to `n`, the number of index combinations is usually `n^d`, which is polynomial growth.

## 6. Exponential growth — `Θ(a^n)`

For a fixed base `a>1`, an exponential function has the form:

\[
f(n)=a^n.
\]

Whenever `n` increases by 1, the value is multiplied by `a`:

\[
\frac{a^{n+1}}{a^n}=a.
\]

This is a multiplicative rate of growth, unlike polynomials whose absolute increase depends on the degree and `n`.

Examples:

- `2^n`: number of binary strings of length `n`.
- `3^n`: number of configurations of `n` positions, each with 3 independent choices.
- `2^n`: number of subsets of an `n`-element set.

### Example of iterating over all subsets

```java
// Illustrative only: int masks require a small n (0 <= n < 31).
int subsetCount = 1 << n;
for (int mask = 0; mask < subsetCount; mask++) {
    processSubset(mask);
}
```

There are `2^n` bitmasks, each representing a subset. If each mask is processed at constant cost, the time is `Θ(2^n)`. If each time we need to iterate over `n` bits to construct the subset, the total time can be `Θ(n·2^n)`.

The code using `int` is only illustrative for small `n`; bit shifts and counter variables have limits based on type width. For larger ranges, an appropriate bit representation such as `long` (which still has limits) or a big integer structure is needed, and storing or enumerating `2^n` states can still exceed resource limits.

Exponential growth often makes an algorithm feasible only for small inputs, though concrete feasibility also depends on the base, constant factors, per-step cost, and hardware limits.

## 7. Fundamental growth order

For fixed parameters `d>0` and `a>1`, the growth order as `n→∞` is:

\[
\boxed{1\prec\log n\prec n^d\prec a^n.}
\]

Here `d` is a fixed positive integer and `a>1` is a fixed base.

The notation `f ≺ g` here means `f(n)=o(g(n))`: `f` grows strictly slower than `g`.

Comparison table:

| Class | Examples | Relative growth rate |
|---|---|---|
| Constant | `1`, `7` | Slowest in the group considered |
| Logarithmic | `log n`, `log² n` | Grows slower than every `n^ε` for fixed `ε>0` |
| Polynomial | `n`, `n²`, `n^d` | Faster than logarithmic, slower than fixed-base exponential |
| Exponential | `2^n`, `a^n` with `a>1` | Faster than every fixed polynomial |

For example, when `n` is sufficiently large:

\[
\log n < n < n^2 < n^3 < 2^n < 3^n.
\]

This is a comparison of asymptotic trends. For some small `n`, the ordering of values may differ due to coefficients and additive constants.

## 8. Why do logarithms grow slower than every positive polynomial?

For every fixed `ε>0`:

\[
\boxed{\log n=o(n^\varepsilon).}
\]

We can understand this by placing `n` between two powers of 2. Choose `k` such that:

\[
2^k\le n<2^{k+1}.
\]

Then `log₂ n < k+1`, while `n^ε ≥ 2^{εk}`. Therefore:

\[
0\le\frac{\log_2 n}{n^\varepsilon}
<\frac{k+1}{2^{\varepsilon k}}.
\]

The numerator on the right grows linearly in `k`, while the denominator grows exponentially with base `2^ε>1`; the ratio approaches 0. Changing the logarithm base only introduces a constant factor, so the conclusion holds for every fixed base greater than 1.

Consequence: `log n`, `(log n)^c` for fixed `c>0` all grow slower than `n^ε` for every fixed `ε>0`.

## 9. Why does every exponential `a^n` beat any polynomial `n^d`?

For fixed `a>1` and `d>0`:

\[
\boxed{n^d=o(a^n).}
\]

Consider the ratio:

\[
u_n=\frac{n^d}{a^n}.
\]

We have:

\[
\frac{u_{n+1}}{u_n}
=\frac{(n+1)^d/a^{n+1}}{n^d/a^n}
=\frac{(1+1/n)^d}{a}.
\]

As `n→∞`, `(1+1/n)^d→1`, so the ratio above approaches `1/a<1`. From a sufficiently large point onward, each term `u_n` is multiplied by a factor smaller than a constant `r<1`; thus `u_n→0`.

Hence, no matter how large the polynomial's degree is, as long as it is fixed, an exponential function with base greater than 1 still surpasses it when `n` is sufficiently large.

## 10. Comparing functions within the same family

### Two logarithmic functions

For bases `a,b>1`:

\[
\log_a n=\frac{\ln b}{\ln a}\log_b n.
\]

The two functions differ only by a fixed positive factor, so they belong to the same Θ class.

### Two polynomials

If `0<d₁<d₂` are two fixed positive integers, then:

\[
n^{d_1}=o(n^{d_2}).
\]

For example, `n²=o(n³)`. If two polynomials have the same degree and positive leading coefficients, they belong to the same Θ class.

### Two exponential functions

If `a>b>1`, then:

\[
\frac{b^n}{a^n}=\left(\frac ba\right)^n\to0,
\]

so:

\[
b^n=o(a^n).
\]

For example, `2^n=o(3^n)`. Changing the base by a fixed amount alone can create a huge difference in growth.

## 11. Exponential bases and boundary cases

Not every expression `a^n` grows exponentially:

| Base `a` | Behavior as `n` increases |
|---|---|
| `a>1` | Grows exponentially |
| `a=1` | Always equals 1, constant growth |
| `0<a<1` | Decays to 0 exponentially |
| `a=0` | Equals 0 for `n>0` |

In algorithm classification, the phrase "exponential time" usually refers to `a^n` with a fixed base `a>1`. If the base depends on `n`, one must analyze the specific expression rather than applying the basic order directly.

For example, `n^n` is not `a^n` with a constant base; it grows faster than `a^n` for every fixed `a` when `n` is sufficiently large.

## 12. Comparing using ratios and logarithms

A general way to compare two positive functions is to examine the ratio `f(n)/g(n)`:

- Ratio approaches 0: `f=o(g)`.
- Ratio approaches a finite positive constant: `f=Θ(g)`.
- Ratio approaches infinity: `g=o(f)`.

For expressions involving powers or factorials, taking logarithms often makes comparison easier because it turns multiplication into addition:

\[
\ln(a^n)=n\ln a,
\qquad
\ln(n^d)=d\ln n.
\]

Comparing `a^n` with `n^d` is equivalent to comparing `n ln a` with `d ln n`. Because `n` grows faster than `ln n`, the exponential beats the polynomial.

Example comparing `5^n` and `n^{10}`:

\[
\ln\frac{5^n}{n^{10}}
=n\ln5-10\ln n\to\infty.
\]

Hence `5^n/n^{10}→∞`, i.e., `n^{10}=o(5^n)`.

## 13. Constants and crossover thresholds in practice

Asymptotic ordering does not tell us which function has a smaller value at every input size. Consider:

\[
T_1(n)=1000n,\qquad T_2(n)=n^2.
\]

The first function is `Θ(n)`, while the second is `Θ(n²)`. However, when `n<1000`, `1000n` is larger than `n²`; when `n>1000`, `n²` is larger than `1000n`.

This shows that:

- Asymptotic notation describes trends when the input is sufficiently large.
- Hidden factors and fixed overhead affect the threshold where the trend becomes clear.
- For small inputs, an algorithm with a higher growth order may still run faster.
- To choose a practical implementation, one should combine asymptotic analysis with benchmarking, cost models, and data characteristics.

One should not use a small benchmark to draw conclusions about behavior when `n` is very large; nor should one use Big-O alone to predict absolute execution time.

## 14. Combined example: choosing an algorithm by input size

Suppose four algorithms have ideal costs proportional to the functions:

\[
T_1(n)=\log_2n,\quad
T_2(n)=n,\quad
T_3(n)=n^2,\quad
T_4(n)=2^n.
\]

Illustrative values:

| `n` | `log₂ n` | `n` | `n²` | `2ⁿ` |
|---:|---:|---:|---:|---:|
| 8 | 3 | 8 | 64 | 256 |
| 16 | 4 | 16 | 256 | 65.536 |
| 20 | ≈4.32 | 20 | 400 | 1.048.576 |
| 30 | ≈4.91 | 30 | 900 | 1.073.741.824 |
| 40 | ≈5.32 | 40 | 1.600 | 1.099.511.627.776 |

The numbers in the table only compare function values, without accounting for constant factors, per-operation cost, or auxiliary memory. Even so, the table shows that `2^n` grows very rapidly: increasing the input by 10 multiplies the exponential value by `2^10=1024`, whereas `n²` only changes according to the square of the size.

## 15. Connection to loop and algorithm analysis

| Structure or problem | Common growth | Reason |
|---|---|---|
| Array access by index | `Θ(1)` | One access operation |
| Binary search | `Θ(log n)` | Each step halves the search space |
| Traversing an entire array | `Θ(n)` | Each element is processed once |
| Comparing all pairs | `Θ(n²)` | There are about `n²/2` pairs |
| Algorithm trying all subsets | `Θ(2^n)` or `Θ(n2^n)` | There are `2^n` subsets |

These are common patterns, not automatic rules to apply solely based on an algorithm's name. One must inspect the exact iteration counts, cost inside the loop body, and input assumptions.

## 16. Common mistakes

**Assuming Big-O is always the exact growth rate.** `f=O(g)` only says `g` is an asymptotic upper bound. To state the same order, use `Θ`; to state strictly slower growth, use `o`.

**Ignoring constant factors and input thresholds.** `n²` eventually surpasses `1000n`, but that only happens past a threshold. Asymptotics do not dictate every small case.

**Confusing logarithms of different bases as different classes.** For fixed bases greater than 1, all logarithms differ only by a constant factor.

**Assuming every polynomial is slower than every exponential for all `n`.** The conclusion holds asymptotically when the exponential base is greater than 1 and the polynomial degree is fixed; at small `n`, coefficients can reverse the order.

**Confusing `a^n` with `n^a`.** In `a^n`, the input is in the exponent so it is exponential when `a>1`; in `n^a`, the input is the base and if `a` is a fixed positive integer it is a polynomial of degree `a`.

**Failing to state the exponential base.** `1^n` is constant, `0<a<1` is decreasing; the term exponential growth usually requires `a>1`.

**Using the unit-cost model for all operations.** For large integers or long strings, the cost of a single operation may depend on representation size.

## 17. Process for comparing two growth functions

When you need to determine which function grows faster, follow these steps:

1. **Identify the domain and assumptions:** does `n` approach infinity, are the functions positive from some point onward, are the bases fixed?
2. **Simplify the expressions:** drop lower-order terms when dealing with polynomials; combine appropriate constant factors.
3. **Identify the function family:** constant, logarithmic, polynomial, or exponential.
4. **Compare within the same family:** compare logarithm bases, polynomial degrees, or exponential bases.
5. **Compare across families:** use the order `1 ≺ log n ≺ n^d ≺ a^n` with fixed `d>0`, `a>1`.
6. **If unclear, examine the ratio:** compute the limit `f(n)/g(n)` or take logarithms of both sides for positive functions.
7. **Conclude with the right notation:** distinguish `O`, `Ω`, `Θ`, `o`, `ω`.
8. **Interpret in practice:** explicitly note that the conclusion is asymptotic and there may be crossover thresholds due to constants.

## 18. Self-check

1. Order by growth as `n→∞`: `n²`, `1`, `2ⁿ`, `log₂n`, `n`.
2. Which Θ class does `7n³+4n+9` belong to?
3. Do the two functions `log₂ n` and `log₁₀ n` have the same Θ class? Why?
4. For fixed `a>1` and `d>0`, which function grows faster: `n^d` or `a^n`?
5. Why does binary search have `Θ(log n)` steps?
6. Distinguish between `n^5` and `5^n`.
7. If `f(n)/g(n)→0`, which asymptotic relationship holds?
8. Why might a `Θ(n²)` algorithm run faster than a `Θ(n)` algorithm on small data?
9. Is `0.5^n` an exponential growth function in the sense commonly used in algorithm analysis?
10. Two independent nested loops each running from 1 to `n` produce how many executions of the inner body?

**Answer hints:**

1. `1 ≺ log₂n ≺ n ≺ n² ≺ 2ⁿ`.
2. `Θ(n³)` because the highest-degree term is `7n³`.
3. Yes. `log₂n=(ln n)/(ln 2)` and `log₁₀n=(ln n)/(ln 10)`, so they differ by a positive constant factor.
4. `a^n` grows faster: `n^d=o(a^n)`.
5. Each step eliminates roughly half of the search space, so about `log₂n` steps are needed to shrink down to constant size.
6. `n^5` is a degree-5 polynomial; `5^n` is an exponential function with base 5 and eventually grows faster than every fixed polynomial.
7. `f(n)=o(g(n))`.
8. Hidden factors and fixed overhead can give the linear algorithm a larger constant; asymptotic order only dominates when `n` is sufficiently large.
9. Not in the sense of "exponential growth"; it decays to 0. It is exponential decay.
10. `n·n=n²` times.

## Conclusion

With appropriate fixed parameters, the fundamental growth order is `1 ≺ log n ≺ n^d ≺ a^n`, where `d>0` and `a>1`. Constant functions do not grow with input size; logarithms grow slowly; polynomials are dominated by their highest degree; exponentials grow multiplicatively and eventually surpass every fixed polynomial. The notations `O`, `Ω`, `Θ`, `o`, and `ω` express bounds and growth relations precisely. When applying them to algorithms, combine asymptotic analysis with constant factors, input thresholds, and the cost model to make practical evaluations.
