# Division algorithm and negative-number conventions

Division with remainder is the foundation of integer arithmetic, congruences, and many algorithms for processing periodic data. For positive numbers, taking the quotient and remainder is usually fairly intuitive. When the dividend is negative, conventions for the quotient and remainder can differ between mathematics and programming languages. Without clearly specifying the convention, the same expression can yield different results.

This lesson presents the division algorithm, how to determine the quotient and remainder when the dividend is negative, how to handle negative divisors, and the difference between floor division and truncation toward zero. The examples also connect directly to the modulo operation and congruence checking in programs.

## 1. The division algorithm

For any integer \(a\) and positive integer \(d\), there exist unique two integers \(q,r\) such that:

\[
a=dq+r,\qquad 0\le r<d
\]

Where:

- \(a\) is the **dividend**.
- \(d\) is the **divisor**, which must be positive in this standard statement.
- \(q\) is the **integer quotient**.
- \(r\) is the **Euclidean remainder**.

The condition \(0\le r<d\) is part of the theorem. It is not enough just to find two numbers \(q,r\) satisfying the equation; the remainder must also lie in the range from 0 to \(d-1\).

The quotient is determined by:

\[
q=\left\lfloor\frac{a}{d}\right\rfloor
\]

Then:

\[
r=a-dq
\]

The notation \(\lfloor x\rfloor\) is the **floor function**, i.e., the greatest integer not exceeding \(x\).

### Example with positive numbers

With \(a=17\), \(d=5\):

\[
17=5\cdot3+2
\]

Since \(0\le2<5\), the quotient is \(q=3\), and the remainder is \(r=2\).

## 2. When the dividend is negative

The rule \(0\le r<d\) still holds when the dividend is negative. We do not take a negative remainder just because the dividend is negative.

For example, divide \(-17\) by 5:

\[
-17=5\cdot(-4)+3
\]

We have:

\[
q=-4,\qquad r=3
\]

because \(0\le3<5\).

If we chose the quotient \(q=-3\), we would have:

\[
-17=5\cdot(-3)-2
\]

The equation is true, but the remainder \(-2\) does not satisfy the condition \(0\le r<5\). Therefore, this is not the quotient and remainder pair according to the standard division algorithm.

Several examples with a positive divisor:

| Dividend \(a\) | Divisor \(d\) | Quotient \(q\) | Remainder \(r\) | Representation |
|---:|---:|---:|---:|---|
| 17 | 5 | 3 | 2 | \(17=5\cdot3+2\) |
| -17 | 5 | -4 | 3 | \(-17=5\cdot(-4)+3\) |
| -15 | 5 | -3 | 0 | \(-15=5\cdot(-3)+0\) |
| -1 | 5 | -1 | 4 | \(-1=5\cdot(-1)+4\) |
| -20 | 5 | -4 | 0 | \(-20=5\cdot(-4)+0\) |

Point to remember: for \(d>0\), the Euclidean remainder is always non-negative, even when \(a\) is negative.

### Why must the quotient of a negative number be rounded down?

Consider:

\[
\frac{-17}{5}=-3.4
\]

The integer quotient according to the division algorithm is:

\[
q=\lfloor-3.4\rfloor=-4
\]

If we took \(-3\), i.e., truncating the fractional part toward 0, the remainder would be \(-2\), which does not lie in the range from 0 to 4. Taking the floor ensures a non-negative remainder.

## 3. Proof of uniqueness of the quotient and remainder

The division algorithm states that the pair \((q,r)\) is unique. We can see this from the bounding condition on the remainder.

Suppose the same \(a\) and \(d>0\) have two representations:

\[
a=dq_1+r_1=dq_2+r_2
\]

with:

\[
0\le r_1<d,\qquad0\le r_2<d
\]

Rearranging terms:

\[
d(q_1-q_2)=r_2-r_1
\]

Since both \(r_1,r_2\) lie in \([0,d)\), we have:

\[
-d<r_2-r_1<d
\]

The left-hand side of the equation is a multiple of \(d\), while the right-hand side is an integer lying between \(-d\) and \(d\). The only multiple of \(d\) in this interval is 0. Therefore:

\[
r_2-r_1=0
\]

which implies \(r_1=r_2\), and then \(q_1=q_2\). Thus, the quotient and remainder are unique.

## 4. When the divisor is negative

The standard statement usually requires the divisor \(d>0\). If a problem gives a divisor \(b<0\), it can be normalized by setting:

\[
d=|b|=-b>0
\]

First find \(k,r\) such that:

\[
a=d k+r,\qquad0\le r<d
\]

Since \(b=-d\), we rewrite:

\[
a=b(-k)+r
\]

Therefore, if we still want to keep the negative divisor in the expression \(a=bq+r\) and maintain the convention of a non-negative remainder less than \(|b|\), we take:

\[
q=-k,\qquad0\le r<|b|
\]

For example with \(a=17\), \(b=-5\):

\[
17=5\cdot3+2=(-5)\cdot(-3)+2
\]

Thus, according to the non-negative Euclidean remainder convention:

\[
q=-3,\qquad r=2
\]

With \(a=-17\), \(b=-5\):

\[
-17=5\cdot(-4)+3=(-5)\cdot4+3
\]

We have \(q=4\), \(r=3\). In practice, the safe approach is to normalize the divisor to \(|b|\), compute the remainder in \([0,|b|)\), and then adjust the sign of the quotient if necessary.

## 5. Two common conventions in computing

In discrete mathematics, the Euclidean remainder is usually chosen such that:

\[
0\le r<d\qquad(d>0)
\]

In programming, integer division usually follows one of two conventions:

### Floor division

The quotient is taken using the floor function:

\[
q=\left\lfloor\frac{a}{d}\right\rfloor
\]

The remainder is computed as:

\[
r=a-dq
\]

With a positive divisor, this convention produces a non-negative remainder. Python uses the // operator for floor division and the % operator for the corresponding remainder:

~~~python
-17 // 5   # -4
-17 % 5    # 3
~~~

### Truncation toward zero

The quotient is taken by discarding the fractional part and moving toward 0:

\[
q=\operatorname{trunc}\left(\frac{a}{d}\right)
\]

The remainder is still computed from the identity:

\[
r=a-dq
\]

With a negative dividend and a positive divisor, the remainder can be negative:

~~~java
-17 / 5   // -3
-17 % 5   // -2
~~~

Languages such as C, C++, and Java use integer division that truncates toward 0. In these languages, a non-zero remainder has the same sign as the dividend.

### Comparing the two conventions

With \(a=17,d=5\), both conventions give quotient 3 and remainder 2.

With \(a=-17,d=5\):

| Convention | Quotient \(q\) | Remainder \(r\) | Check \(a=dq+r\) |
|---|---:|---:|---|
| Floor | -4 | 3 | \(-17=5(-4)+3\) |
| Truncation toward 0 | -3 | -2 | \(-17=5(-3)-2\) |

Both preserve the identity \(a=dq+r\), but only the floor result satisfies the Euclidean remainder condition \(0\le r<d\).

Do not assume that the % operator has the same semantics in every language. Always check the documentation of the language being used and clearly determine which convention's remainder the program needs.

## 6. Normalizing the remainder in programs

When a non-negative Euclidean remainder is needed with a positive divisor \(d\), but the programming language returns a remainder that can be negative, we can normalize it:

~~~text
r = a % d
if r < 0:
    r = r + d
~~~

The condition assumes \(d>0\) and that the % operator returns a remainder in \((-d,d)\), as in the truncation-toward-zero convention. After the adjustment step:

\[
0\le r<d
\]

A commonly used expression is:

~~~text
r = ((a % d) + d) % d
~~~

With \(d>0\), this expression normalizes the remainder to \([0,d)\) in environments where % may return a negative number. If the language already uses modulo according to the non-negative convention with a positive divisor, the extra normalization step does not change the result.

For example, with \(a=-17,d=5\), a remainder operator that truncates toward 0 might give \(-2\). After normalization:

\[
(-2+5)\bmod5=3
\]

We obtain the Euclidean remainder \(3\).

**Note:** \(d=0\) must be excluded before performing division or taking a remainder. Division by 0 is undefined.

## 7. Connection to congruence

Two integers \(a,b\) are called **congruent modulo \(d\)**, denoted:

\[
a\equiv b\pmod d
\]

if \(d\) divides their difference:

\[
d\mid(a-b)
\]

For \(d>0\), this is equivalent to \(a\) and \(b\) having the same Euclidean remainder when divided by \(d\).

For example:

\[
-17=5(-4)+3
\]

so:

\[
-17\equiv3\pmod5
\]

We also have:

\[
18=5\cdot3+3
\]

Therefore \(-17\equiv18\pmod5\), because both have a Euclidean remainder of 3.

The canonical remainder \(r\in\{0,1,\ldots,d-1\}\) is the unique representative of each congruence class modulo \(d\). Therefore, when working with dates and times, cycles, circular indices, or hashing, normalizing the remainder ensures the result always stays within the desired index range.

## 8. Applications in computer science

### Circular indices

Suppose an array has \(d\) elements and needs to step backward \(k\) positions. The index may become negative. To obtain a valid index, modulo normalization is needed:

\[
index=((i-k)\bmod d+d)\bmod d
\]

where \(d>0\). The result always belongs to:

\[
\{0,1,\ldots,d-1\}
\]

This is especially important in languages where the % operator may return a negative number.

### Clocks and cycles

If the time of day is represented by the number of minutes since midnight, adding or subtracting durations can produce a negative value or one greater than 1439. Taking modulo 1440 with the canonical remainder brings the result back into the range of one day:

\[
minuteOfDay=(totalMinutes\bmod1440)
\]

For negative totalMinutes, it is necessary to ensure the modulo operation produces a result in \([0,1440)\).

### Hashing and bucketing

A simple hash function can use:

\[
bucket(k)=k\bmod m
\]

with \(m>0\). If the key \(k\) can be negative, normalize the remainder so the bucket index is always valid. Real-world hash functions require further analysis of distribution and collisions, but division with remainder is a fundamental component.

### Data chunking

When dividing \(n\) elements into chunks of size \(d>0\):

\[
n=dq+r,\qquad0\le r<d
\]

We have \(q\) full chunks and \(r\) remaining elements. If \(r=0\), the number of elements is divisible by the chunk size; if \(r>0\), an additional incomplete final chunk needs to be handled.

## 9. Procedure for solving division with remainder problems

When encountering division with remainder, carry out:

1. **Identify the divisor:** check that the divisor is non-zero; if the standard theorem is needed, convert to a positive divisor \(d=|b|\).
2. **Choose the convention:** non-negative Euclidean remainder, floor division, or truncation toward zero?
3. **Compute the quotient:** for Euclidean remainder and \(d>0\), use \(q=\lfloor a/d\rfloor\).
4. **Compute the remainder:** use \(r=a-dq\).
5. **Check the conditions:** verify \(a=dq+r\) and \(0\le r<d\).
6. **If used in source code:** check the language's semantics for / and %, and normalize the remainder if needed.

When the dividend is negative, do not guess the sign of the remainder. Compute the quotient according to the proper convention and then use the identity \(r=a-dq\) to determine the remainder.

## 10. Common mistakes

- **Assuming the remainder always has the same sign as the dividend:** this holds for some programming conventions, but not for the Euclidean remainder.
- **Using truncation toward 0 to prove the division algorithm:** with a negative dividend, the result can give a negative remainder.
- **Checking only the equation:** \(a=dq+r\) is not enough; \(0\le r<d\) must also be checked.
- **Forgetting the positive divisor condition:** the standard statement uses \(d>0\); if the divisor is negative, normalize it or state the convention clearly.
- **Not excluding a zero divisor:** division and remainder with divisor 0 are undefined.
- **Confusing remainder with modulo:** some languages use % under a convention where the remainder can be negative; mathematics usually chooses a non-negative modulo representative.
- **Assuming % is the same across all languages:** Python, C/C++, and Java have different rules when the dividend is negative.
- **Normalizing incorrectly when the divisor is negative:** the expression adding \(d\) assumes \(d>0\); if the divisor is negative, normalize using \(|d|\) first.

## 11. Self-check

**Exercise 1.** Find the quotient and Euclidean remainder when dividing \(-23\) by 6.

We have:

\[
-23=6(-4)+1
\]

Since \(0\le1<6\), the quotient is \(-4\), and the remainder is \(1\).

**Exercise 2.** Why is \(-23=6(-3)-5\) not the canonical representation according to the division algorithm?

The equation is true, but the remainder \(-5\) does not belong to \([0,6)\). The canonical representation is \(-23=6(-4)+1\).

**Exercise 3.** With a positive divisor of 7, what results might Python and Java give for \(-10\)?

Python: \(-10//7=-2\), \(-10\%7=4\). Java: \(-10/7=-1\), \(-10\%7=-3\). Both preserve the corresponding division identity, but only the Python pair satisfies the non-negative Euclidean remainder convention.

**Exercise 4.** Normalize the remainder \(-8\) modulo 5 into the range \([0,5)\).

We have:

\[
-8=5(-2)+2
\]

Therefore, the canonical remainder is 2.

**Exercise 5.** If \(a\equiv b\pmod7\), what is the relationship between the two Euclidean remainders of \(a\) and \(b\) when divided by 7?

They are equal. This is an equivalent characterization of the congruence relation modulo 7.

The division algorithm defines a unique representation for every integer when the divisor is positive and the remainder is bounded in \([0,d)\). Understanding conventions with negative numbers helps avoid bugs when implementing modulo, handling circular indices, time cycles, and arithmetic algorithms on computers.
