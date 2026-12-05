# Floor, ceiling, and integer division in discrete problems

In discrete problems, we often need to turn a real value into an integer to count groups, determine indices, split data into batches, or count how many times an event occurs. Two fundamental operations are the **floor** function and the **ceiling** function. The floor function takes the greatest integer not exceeding the input value; the ceiling function takes the least integer not less than the input value.

These operations look similar to "dropping the fractional part", yet they differ on negative numbers. Distinguishing them from truncation toward zero in programming languages helps avoid bugs when computing indices, page counts, group counts, multiples, and integer bounds. This is part of the foundations of functions and discrete mathematics in the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module, where we model problems using mathematical notation and structures and reason about algorithm correctness.

## 1. Floor function

For a real number `x`, the floor of `x`, denoted `⌊x⌋`, is the greatest integer not exceeding `x`:

\[
\boxed{\lfloor x\rfloor=\max\{n\in\mathbb{Z}\mid n\le x\}}.
\]

This definition is equivalent to the condition:

\[
\boxed{\lfloor x\rfloor\le x<\lfloor x\rfloor+1}.
\]

Examples:

| `x` | `⌊x⌋` | Explanation |
|---:|---:|---|
| `4.8` | `4` | The greatest integer not exceeding 4.8 is 4 |
| `4` | `4` | 4 itself is an integer |
| `0.2` | `0` | `0 ≤ 0.2 < 1` |
| `-0.2` | `-1` | `-1 ≤ -0.2 < 0` |
| `-3.7` | `-4` | `-4 ≤ -3.7 < -3` |

For non-integer positive numbers, the floor function coincides with dropping the fractional part. For negative numbers, the result moves toward negative infinity: `⌊-3.7⌋ = -4`, not `-3`.

## 2. Ceiling function

The ceiling of `x`, denoted `⌈x⌉`, is the least integer not less than `x`:

\[
\boxed{\lceil x\rceil=\min\{n\in\mathbb{Z}\mid n\ge x\}}.
\]

Equivalently:

\[
\boxed{\lceil x\rceil-1<x\le\lceil x\rceil}.
\]

Examples:

| `x` | `⌈x⌉` | Explanation |
|---:|---:|---|
| `4.2` | `5` | The least integer not less than 4.2 is 5 |
| `4` | `4` | 4 itself is an integer |
| `0.2` | `1` | `0 < 0.2 ≤ 1` |
| `-0.2` | `0` | `-1 < -0.2 ≤ 0` |
| `-3.7` | `-3` | `-4 < -3.7 ≤ -3` |

For non-integers, the ceiling function moves toward positive infinity. Hence `⌈-3.7⌉ = -3`.

## 3. Relationship between floor, ceiling, and integer part

For every real number `x`, we have:

\[
\lfloor x\rfloor\le x\le\lceil x\rceil.
\]

If `x` is an integer, then:

\[
\lfloor x\rfloor=\lceil x\rceil=x.
\]

If `x` is not an integer, then:

\[
\lfloor x\rfloor < x < \lceil x\rceil
\quad\text{and}\quad
\lceil x\rceil=\lfloor x\rfloor+1.
\]

A useful identity is:

\[
\boxed{\lceil x\rceil=-\lfloor -x\rfloor}.
\]

This identity allows computing the ceiling through the floor. For example:

\[
\lceil 2.3\rceil=-\lfloor-2.3\rfloor=-(-3)=3.
\]

For non-integer `x`, the fractional part in the floor decomposition is:

\[
\{x\}=x-\lfloor x\rfloor,
\qquad 0\le\{x\}<1.
\]

For example, `x=-2.3` gives `⌊x⌋=-3` and `{x}=0.7`. The fractional part under this definition always lies in `[0,1)`, even when `x` is negative.

### "Integer part" can carry two meanings

In discrete mathematics, when referring to the integer part of a real number, many references use `⌊x⌋`. However, in some programming contexts, "taking the integer part" means **truncation toward zero** (*truncation toward zero*). The two interpretations differ for non-integer negative numbers.

Let `trunc(x)` denote truncation toward zero. Then:

| `x` | Floor `⌊x⌋` | Ceiling `⌈x⌉` | Truncation toward 0 `trunc(x)` |
|---:|---:|---:|---:|
| `3.7` | `3` | `4` | `3` |
| `3` | `3` | `3` | `3` |
| `-3.7` | `-4` | `-3` | `-3` |
| `-3` | `-3` | `-3` | `-3` |
| `-0.4` | `-1` | `0` | `0` |

For `x ≥ 0`, the floor function and truncation toward 0 give the same result. For non-integer `x < 0`, they differ. Therefore, when reading a problem or writing code, clarify whether floor or truncation is needed.

## 4. Key properties of floor and ceiling

### Monotonicity

If `x ≤ y`, then:

\[
\lfloor x\rfloor\le\lfloor y\rfloor,
\qquad
\lceil x\rceil\le\lceil y\rceil.
\]

Increasing the input cannot decrease the floor or ceiling value. However, the functions are not strictly increasing: many different input values yield the same integer result.

### Shifting by an integer

For every integer `k`:

\[
\lfloor x+k\rfloor=\lfloor x\rfloor+k,
\]

\[
\lceil x+k\rceil=\lceil x\rceil+k.
\]

For example, `⌊2.4+5⌋ = 7 = ⌊2.4⌋+5`.

### Sum of two floors

For all real numbers `x,y`:

\[
\lfloor x\rfloor+\lfloor y\rfloor
\le\lfloor x+y\rfloor
\le\lfloor x\rfloor+\lfloor y\rfloor+1.
\]

To see why, write `x = m + a`, `y = n + b`, where `m=⌊x⌋`, `n=⌊y⌋`, and `0≤a,b<1`. Then:

\[
\lfloor x+y\rfloor=m+n+\lfloor a+b\rfloor,
\]

and since `a+b` lies in `[0,2)`, `⌊a+b⌋` can only be 0 or 1.

### Classification by integer intervals

For `n ∈ ℤ`:

\[
\lfloor x\rfloor=n
\quad\Longleftrightarrow\quad
n\le x<n+1,
\]

\[
\lceil x\rceil=n
\quad\Longleftrightarrow\quad
n-1<x\le n.
\]

These equivalences are often used to convert a condition containing floor or ceiling into inequalities without those functions.

## 5. Floor and ceiling of a quotient of two integers

For an integer `a` and a positive integer `b`, we have:

\[
\left\lfloor\frac{a}{b}\right\rfloor
\]

as the integer quotient rounded downward, while:

\[
\left\lceil\frac{a}{b}\right\rceil
\]

is the least integer not less than the exact quotient.

For example, with `a=17`, `b=5`:

\[
\left\lfloor\frac{17}{5}\right\rfloor=3,
\qquad
\left\lceil\frac{17}{5}\right\rceil=4.
\]

With `a=-17`, `b=5`:

\[
\left\lfloor\frac{-17}{5}\right\rfloor=-4,
\qquad
\left\lceil\frac{-17}{5}\right\rceil=-3.
\]

In problems dividing non-negative data, we often encounter `a≥0`, `b>0`, so the familiar formula:

\[
\left\lceil\frac{a}{b}\right\rceil
=\left\lfloor\frac{a+b-1}{b}\right\rfloor
\]

holds when `a,b` are integers and `b>0`. However, `a+b-1` can overflow in fixed-width integer types. When writing general-purpose programs, it is better to use quotient and remainder or overflow-safe operations.

## 6. Integer division in programming languages and negative numbers

Not every language uses the same rule when dividing two negative integers. In Java, the integer division `/` truncates the quotient toward 0, rather than always taking the floor.

```java
System.out.println(17 / 5);    // 3
System.out.println(-17 / 5);   // -3: cắt về 0
System.out.println(Math.floorDiv(-17, 5)); // -4: làm tròn xuống
```

For positive numbers, the two results usually match. For `-17/5`, the exact quotient is `-3.4`; truncation toward 0 yields `-3`, whereas floor gives `-4`.

Java provides `Math.floorDiv(a,b)` and `Math.floorMod(a,b)` to perform division according to the floor rule. For nonzero `b`, they satisfy:

\[
a=b\cdot\operatorname{floorDiv}(a,b)+\operatorname{floorMod}(a,b).
\]

The remainder from `floorMod` has the same sign as `b` or equals 0. This differs from Java's `%` operator, which yields a remainder with the sign of the dividend.

```java
System.out.println(-17 % 5);                 // -2
System.out.println(Math.floorMod(-17, 5));   // 3
System.out.println(Math.floorDiv(-17, 5));   // -4
```

When handling only non-negative integers and positive divisors, `/` in Java gives the same result as floor division. When the domain includes negative numbers, explicitly choose the rule needed.

## 7. Computing ceiling division safely

In many problems, we need the minimum number of groups to hold `n` elements, each group having capacity `k`. With `n≥0`, `k>0`, the number of groups is:

\[
groups=\left\lceil\frac{n}{k}\right\rceil.
\]

For example, `n=17`, `k=5` requires 4 groups: three full groups of 5 elements and one group with the remaining 2 elements.

The formula `(n + k - 1) / k` is commonly used in source code for non-negative numbers, yet the addition `n+k-1` can overflow. One way to avoid that addition is using the quotient and remainder:

```java
static long ceilDivNonNegative(long n, long k) {
    if (n < 0 || k <= 0) {
        throw new IllegalArgumentException("Require n >= 0 and k > 0");
    }
    long q = n / k;
    long r = n % k;
    return q + (r == 0 ? 0 : 1);
}
```

This function enforces `n≥0` and `k>0`, so Java's `/` division is floor division. If there is a remainder, one more group is needed.

For integers that can be negative, we can define general floor division and ceiling division using `BigInteger`, avoiding both truncation-toward-zero discrepancies and overflow limits of the `long` type:

```java
import java.math.BigInteger;

static BigInteger floorDiv(BigInteger a, BigInteger b) {
    if (b.signum() == 0) {
        throw new ArithmeticException("division by zero");
    }

    BigInteger[] qr = a.divideAndRemainder(b);
    boolean signsDiffer = a.signum() != b.signum();
    if (qr[1].signum() != 0 && signsDiffer) {
        return qr[0].subtract(BigInteger.ONE);
    }
    return qr[0];
}

static BigInteger ceilDiv(BigInteger a, BigInteger b) {
    if (b.signum() == 0) {
        throw new ArithmeticException("division by zero");
    }

    BigInteger q = floorDiv(a, b);
    BigInteger r = a.subtract(q.multiply(b));
    return r.signum() == 0 ? q : q.add(BigInteger.ONE);
}
```

`BigInteger.divideAndRemainder` divides with truncation toward 0. If the remainder is nonzero and the two operands have opposite signs, the truncated quotient is 1 unit larger than the floor quotient, so `floorDiv` subtracts 1. Then the remainder under floor division is `a-q*b`; if nonzero, the ceiling quotient equals the floor quotient plus 1. These functions accept positive or negative divisors, as long as the divisor is nonzero.

## 8. Application: grouping data and pagination

Suppose there are `n` records and each page displays at most `k` records, with `n≥0`, `k>0`. The number of pages needed is:

\[
pages=\left\lceil\frac{n}{k}\right\rceil.
\]

If `n=0`, the number of pages is 0. If `n=20`, `k=10`, the number of pages is 2. If `n=21`, `k=10`, the number of pages is 3.

Page indices usually start at 0. Page index `p` contains elements at positions from `p·k` to `min((p+1)·k,n)-1`, provided this range is nonempty. Floor and integer multiplication/division map an element position to its page:

\[
pageIndex(i)=\left\lfloor\frac{i}{k}\right\rfloor,
\qquad 0\le i<n.
\]

For example, with `k=10`, indices 0 through 9 belong to page 0, 10 through 19 belong to page 1, and index 20 belongs to page 2.

Similar applications appear when splitting jobs into batches, splitting files into chunks, distributing requests across workers, or determining the minimum number of bins to hold items.

## 9. Application: counting multiples in an integer range

For a positive integer `k`, the number of multiples of `k` in the range `[1,N]` is:

\[
\left\lfloor\frac{N}{k}\right\rfloor,
\qquad N\ge0.
\]

For example, from 1 to 20 there are `⌊20/3⌋ = 6` multiples of 3: `3,6,9,12,15,18`.

In an arbitrary integer range `[L,R]`, with `L≤R` and `k>0`, the number of multiples of `k` is:

\[
\boxed{
\left\lfloor\frac{R}{k}\right\rfloor
-
\left\lfloor\frac{L-1}{k}\right\rfloor
}.
\]

Here one must use floor division for both quotients if `L` can be negative. For example, in the range `[-5,5]`, the multiples of 3 are `-3,0,3`, and the formula gives:

\[
\lfloor5/3\rfloor-\lfloor-6/3\rfloor=1-(-2)=3.
\]

In programs, note that `L-1` can overflow if `L` is the minimum value of an integer type. One can use `BigInteger` or an equivalent bound representation to handle extreme domain values.

## 10. Application: mapping coordinates to grid cells

Suppose the plane is partitioned into square cells of side length `s>0`, with intervals along an axis defined by convention as:

\[
[ks,(k+1)s),\qquad k\in\mathbb{Z}.
\]

A coordinate `x` belongs to the cell with index:

\[
cell(x)=\left\lfloor\frac{x}{s}\right\rfloor.
\]

For example, if `s=10`:

- `x=23` belongs to cell 2 because `20≤23<30`.
- `x=20` belongs to cell 2 because the left endpoint is included in the cell.
- `x=-1` belongs to cell -1 because `-10≤-1<0`.
- `x=-10` belongs to cell -1 because `-10≤-10<0`.

If truncation-toward-0 integer division is used for `-1/10`, the program gets 0, whereas the correct cell has index -1. This is a common bug in grid systems, tile maps, spatial partitioning, and handling negative coordinates.

## 11. Bounds and algorithm analysis using floor and ceiling

Floor and ceiling frequently appear in counting formulas and complexity analysis. They convert a real quantity or ratio into an integer number of steps.

For example, if each iteration processes `k` elements and there are `n` elements, the number of iterations needed is `⌈n/k⌉`. With fixed `k` and growing `n`, the iteration count grows linearly in `n`, i.e., `Θ(n)`.

If an algorithm halves the search interval at each step, after `t` steps the interval size does not exceed approximately `n/2^t`. The number of steps until the size is at most 1 is determined by a logarithmic expression combined with floor/ceiling, typically of order `Θ(log n)`.

In many asymptotic analyses, floor and ceiling do not change the complexity class because:

\[
x-1<\lfloor x\rfloor\le x
\]

and

\[
x\le\lceil x\rceil<x+1.
\]

A difference smaller than 1 usually does not alter the growth rate when `x` is large. However, in index formulas, group counts, loop bounds, or boundary conditions, an off-by-one discrepancy can cause an algorithm to skip or double-process elements. Therefore one must not arbitrarily drop floor/ceiling in implementations merely because they do not affect Big-O.

## 12. Common mistakes

**Confusing floor with truncation toward 0.** For `x=-2.6`, floor is `-3`, while truncation toward 0 is `-2`. They coincide only when `x≥0` or `x` is an integer.

**Using the ceiling division shortcut with negative numbers.** The formula `(a+b-1)/b` applies directly only in the case `a≥0`, `b>0` with appropriate integer division. Do not use it as a general formula for all signs.

**Causing overflow when adding `k-1`.** The formula `(n+k-1)/k` can exceed the type limit even when the final result lies within the domain. Quotient and remainder can be used to avoid the intermediate addition.

**Using `%` when remainder under floor division is needed.** In Java, `%` takes the sign of the dividend; `Math.floorMod` has remainder rules tied to `floorDiv`. Choose the right operation matching the formula.

**Wrong interval endpoints.** The interval `[ks,(k+1)s)` contains the left endpoint but not the right endpoint. Changing the convention to closed or half-open intervals changes the index right on the boundary.

**Ignoring division by 0.** Quotient division is defined only when the divisor is nonzero. Specifications and source code must check this condition.

**Dropping floor/ceiling in counting formulas.** A final group may be only partially full yet still needs to be counted. Using floor instead of ceiling can miss one group.

## 13. Procedure for choosing floor or ceiling

When translating a problem into an integer formula, ask yourself:

1. **Do we need the greatest integer not exceeding the value or the least integer not less than the value?** Choose `⌊x⌋` or `⌈x⌉` according to the exact requirement.
2. **Can inputs be negative?** If so, do not assume the language's integer division is equivalent to floor division.
3. **Does the interval include the left endpoint and right endpoint?** Clarify `[a,b]`, `[a,b)`, `(a,b]`, or `(a,b)`.
4. **Is there a risk of overflow?** Check offset additions, multiplications, and intermediate values.
5. **What is the codomain of the function?** Floor and ceiling return integers, whereas inputs may be real numbers or ratios.
6. **Can we verify with boundary examples?** Test exact integers, numbers just above/below an integer, negative numbers, and 0.

A small test suite should include values such as `3`, `3.2`, `-3`, `-3.2`, `0`, and near-boundary cases. These examples often catch confusion between floor, ceiling, and truncation.

## 14. Self-check

1. Compute `⌊4.9⌋`, `⌈4.9⌉`, `⌊-4.9⌋`, and `⌈-4.9⌉`.
2. Why is `⌊-2.4⌋` not equal to truncating the fractional part toward 0?
3. Write a condition equivalent to `⌊x⌋ = 7`.
4. With `n=23` elements and capacity `k=5` per group, what is the minimum number of groups needed?
5. In the range `[-8,8]`, how many multiples of 4 are there? Use the floor formula.
6. If a grid cell has side length 10 and cell intervals are `[10k,10(k+1))`, which cell does coordinate `x=-1` belong to?
7. In Java, how do `-17 / 5` and `Math.floorDiv(-17,5)` differ?
8. Why can `(n+k-1)/k` be unsafe for fixed-width integer types?

**Suggested answers:**

1. `4`, `5`, `-5`, `-4`.
2. Because floor takes the greatest integer not exceeding the input, so `⌊-2.4⌋=-3`; truncation toward 0 gives `-2`.
3. `7 ≤ x < 8`.
4. `⌈23/5⌉ = 5` groups.
5. `⌊8/4⌋ - ⌊(-8-1)/4⌋ = 2 - ⌊-9/4⌋ = 2 - (-3) = 5` multiples: `-8,-4,0,4,8`.
6. Cell `k=-1`, because `-10 ≤ -1 < 0`.
7. `-17 / 5` gives `-3` due to truncation toward 0; `Math.floorDiv(-17,5)` gives `-4` due to rounding downward.
8. The addition `n+k-1` can exceed the type limit before the division is performed. Use quotient and remainder or a wider numeric type/BigInteger.

## Conclusion

The floor function `⌊x⌋` returns the greatest integer not exceeding `x`; the ceiling function `⌈x⌉` returns the least integer not less than `x`. They differ from truncation toward 0 when the input is a negative non-integer. In discrete problems, these functions help compute group counts, page counts, grid cell indices, multiple counts, and loop bounds. When implementing, examine the language's integer division semantics, operand signs, interval boundaries, and overflow risks to ensure the program implements the mathematical model accurately.
