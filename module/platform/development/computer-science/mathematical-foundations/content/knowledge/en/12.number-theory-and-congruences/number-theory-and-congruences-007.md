# Linear Diophantine equations

A Diophantine equation is an equation for which we seek integer solutions, meaning the unknowns must take values in the set of integers. The basic two-variable linear form is:

\[
ax+by=c
\]

where \(a,b,c\in\mathbb{Z}\), and \(x,y\) are the unknowns to find in \(\mathbb{Z}\). Unlike solving equations over the real numbers, an equation with infinitely many real solutions can still have no integer solutions at all.

The condition determining the existence of integer solutions is described by the greatest common divisor of the two coefficients. If \(a,b\) are not both equal to 0 and \(d=\gcd(|a|,|b|)\), the equation has an integer solution if and only if \(d\mid c\). When solutions exist, the extended Euclidean algorithm finds a particular solution; from that solution we describe all solutions using a single integer parameter.

Linear Diophantine equations appear in problems involving integer quantity partitioning, resource coordination, periodic schedules, and congruences. This lesson presents the existence condition for solutions, how to find solutions using extended Euclid, the general solution formula, conditions for non-negative solutions, and the connection to congruences.

## 1. Problem statement and integer solutions

Consider the equation:

\[
ax+by=c,\qquad a,b,c\in\mathbb{Z}
\]

A pair \((x,y)\in\mathbb{Z}^2\) is an **integer solution** if substituting it into the equation produces a true equality.

For example, with:

\[
6x+9y=30
\]

the pair \((2,2)\) is a solution because:

\[
6\cdot2+9\cdot2=12+18=30
\]

The pair \((1,2)\) is not a solution because \(6+18=24\ne30\).

We distinguish three common solution domains:

- **Integer solutions:** \(x,y\in\mathbb{Z}\), allowing negative numbers, 0, and positive numbers.
- **Non-negative integer solutions:** \(x,y\in\mathbb{Z}_{\ge0}\).
- **Positive integer solutions:** \(x,y\in\mathbb{Z}_{>0}\).

The condition for having integer solutions does not automatically guarantee non-negative or positive solutions. After finding the general integer solution, we need to apply the corresponding inequalities to filter the solutions.

### 1.1. Why is it called linear?

The equation \(ax+by=c\) is linear because each unknown appears only to the first power, with no product \(xy\), squares, or nonlinear functions of the unknowns.

Linear example:

\[
7x-5y=12
\]

The expressions \(7x\) and \(-5y\) are both of degree one in the unknowns.

Nonlinear examples:

\[
x^2+3y=10,\qquad xy=12
\]

These equations can be Diophantine if integer solutions are required, but they do not belong to the two-variable linear form considered here.

## 2. Greatest common divisor and existence condition

For two integers \(a,b\) not both equal to 0, set:

\[
d=\gcd(|a|,|b|)>0
\]

By definition, \(d\) divides both \(a\) and \(b\). Therefore, for all \(x,y\in\mathbb{Z}\), we have:

\[
d\mid ax,\qquad d\mid by
\]

which implies:

\[
d\mid(ax+by)
\]

If \(ax+by=c\), then necessarily:

\[
d\mid c
\]

This is the necessary condition for the equation to have an integer solution.

Remarkably, this condition is also sufficient: if \(d\mid c\), Bézout's theorem guarantees the existence of \(u,v\in\mathbb{Z}\) such that:

\[
au+bv=d
\]

Multiplying both sides by \(c/d\), we obtain:

\[
a\left(u\frac{c}{d}\right)+
b\left(v\frac{c}{d}\right)=c
\]

Since \(d\mid c\), the numbers \(u(c/d)\) and \(v(c/d)\) are both integers. They form an integer solution.

Thus we have the important theorem:

**Existence Theorem.** If \(a,b\) are not both equal to 0 and \(d=\gcd(|a|,|b|)\), then:

\[
ax+by=c
\]

has an integer solution if and only if:

\[
\boxed{d\mid c}
\]

### 2.1. Example with no integer solution

Consider:

\[
14x+21y=10
\]

We have:

\[
d=\gcd(14,21)=7
\]

However \(7\nmid10\). Therefore the equation has no integer solution.

There is no need to test values of \(x,y\). The divisibility condition is sufficient to conclude.

### 2.2. Example with integer solutions

Consider:

\[
15x+21y=12
\]

We have:

\[
d=\gcd(15,21)=3
\]

Since \(3\mid12\), the equation has integer solutions. To find a specific solution, we use the extended Euclidean algorithm in the next section.

## 3. Euclidean algorithm and Bézout's theorem

The Euclidean algorithm finds the greatest common divisor by replacing a pair of numbers with the smaller number and the remainder of division. For positive \(a,b\) with \(a\ge b\), we repeatedly perform:

\[
a=bq+r,\qquad 0\le r<b
\]

After each step:

\[
\gcd(a,b)=\gcd(b,r)
\]

The process ends when the remainder equals 0. The last non-zero remainder is the GCD.

Example:

\[
\begin{aligned}
21&=1\cdot15+6\\
15&=2\cdot6+3\\
6&=2\cdot3+0
\end{aligned}
\]

Therefore:

\[
\gcd(21,15)=3
\]

**Bézout's Theorem** states that for two integers \(a,b\) not both equal to 0, there exist integers \(u,v\) such that:

\[
au+bv=\gcd(|a|,|b|)
\]

The coefficients \(u,v\) are called Bézout coefficients. The extended Euclidean algorithm simultaneously finds the GCD and these two coefficients.

### 3.1. Back-substitution to find Bézout coefficients

From the Euclidean divisions:

\[
\begin{aligned}
21&=1\cdot15+6\\
15&=2\cdot6+3
\end{aligned}
\]

We express the last non-zero remainder in terms of the preceding numbers:

\[
3=15-2\cdot6
\]

Substitute \(6=21-15\):

\[
\begin{aligned}
3&=15-2(21-15)\\
 &=3\cdot15-2\cdot21
\end{aligned}
\]

Thus:

\[
3\cdot15+(-2)\cdot21=3
\]

We have found Bézout coefficients \(u=3\), \(v=-2\).

The back-substitution method is suitable when there are few Euclidean steps. For large numbers, coefficients can be updated directly in each loop iteration instead of rewriting the entire back-substitution chain.

### 3.2. Iterative extended Euclidean algorithm

A version for non-negative inputs \(A,B\), not both equal to 0:

~~~text
extendedGcd(A, B):
    oldR = A
    r = B
    oldS = 1
    s = 0
    oldT = 0
    t = 1

    while r != 0:
        q = oldR // r

        (oldR, r) = (r, oldR - q * r)
        (oldS, s) = (s, oldS - q * s)
        (oldT, t) = (t, oldT - q * t)

    return (oldR, oldS, oldT)
~~~

The returned result \((d,u,v)\) satisfies:

\[
Au+Bv=d=\gcd(A,B)
\]

If the original coefficients can be negative, run the algorithm with \(A=|a|\), \(B=|b|\), then flip the signs of the corresponding Bézout coefficients:

\[
u_a=
\begin{cases}
u,&a\ge0\\
-u,&a<0
\end{cases}
\qquad
v_b=
\begin{cases}
v,&b\ge0\\
-v,&b<0
\end{cases}
\]

Then \(a u_a+b v_b=d\). If a coefficient is 0, flipping the sign does not affect the identity.

The extended Euclidean algorithm has a running time that grows with the number of digits of the inputs; the number of Euclidean division steps is \(O(\log \min(A,B))\) when both numbers are positive. This is an efficient algorithm for computing the GCD and finding modular inverses.

## 4. Finding a particular solution

Suppose:

\[
d=\gcd(|a|,|b|),\qquad d\mid c
\]

Using extended Euclid, find \(u,v\in\mathbb{Z}\) such that:

\[
au+bv=d
\]

Multiplying by \(c/d\), we have:

\[
a\left(u\frac{c}{d}\right)+
b\left(v\frac{c}{d}\right)=c
\]

Therefore a particular solution is:

\[
\boxed{x_0=u\frac{c}{d},\qquad
y_0=v\frac{c}{d}}
\]

A particular solution is not necessarily positive or non-negative. It is simply a starting point to generate all integer solutions.

### 4.1. Complete example: solving \(15x+21y=12\)

We already had:

\[
3=3\cdot15-2\cdot21
\]

Here \(d=3\), \(c/d=12/3=4\). Multiply Bézout's identity by 4:

\[
12=12\cdot15-8\cdot21
\]

Therefore a particular solution is:

\[
(x_0,y_0)=(12,-8)
\]

Check:

\[
15\cdot12+21\cdot(-8)=180-168=12
\]

This solution is correct, even though \(y_0\) is negative. We will see there are many other integer solutions by varying a parameter.

## 5. General integer solution formula

Suppose \(d=\gcd(|a|,|b|)>0\) and the equation has a particular solution \((x_0,y_0)\). Then **all integer solutions** are given by:

\[
\boxed{
\begin{aligned}
x&=x_0+\frac{b}{d}t\\
y&=y_0-\frac{a}{d}t
\end{aligned}
\qquad t\in\mathbb{Z}
}
\]

The parameter \(t\) runs over all integers.

### 5.1. Checking the formula

Substitute the general solution into the left-hand side:

\[
\begin{aligned}
ax+by
&=a\left(x_0+\frac{b}{d}t\right)
+b\left(y_0-\frac{a}{d}t\right)\\
&=ax_0+by_0
+\frac{ab}{d}t-\frac{ab}{d}t\\
&=ax_0+by_0\\
&=c
\end{aligned}
\]

The two parts containing \(t\) cancel each other, so every \(t\in\mathbb{Z}\) produces a solution.

### 5.2. Why does the formula contain all solutions?

Suppose \((x,y)\) is an arbitrary solution. Subtract the equation for the particular solution:

\[
a(x-x_0)+b(y-y_0)=0
\]

Set:

\[
\Delta x=x-x_0,\qquad
\Delta y=y-y_0
\]

We have:

\[
a\Delta x+b\Delta y=0
\]

Divide by \(d\), setting \(a'=a/d\), \(b'=b/d\):

\[
a'\Delta x=-b'\Delta y
\]

Since \(\gcd(|a'|,|b'|)=1\), it follows that \(b'\mid\Delta x\) and \(a'\mid\Delta y\). Hence there exists \(t\in\mathbb{Z}\) such that:

\[
\Delta x=b't,\qquad \Delta y=-a't
\]

Substituting back:

\[
x=x_0+\frac{b}{d}t,\qquad
y=y_0-\frac{a}{d}t
\]

Thus every solution is contained in the stated formula.

### 5.3. Writing all solutions for the example

For the equation:

\[
15x+21y=12
\]

we have \(d=3\) and particular solution \((12,-8)\). Therefore:

\[
\boxed{
x=12+7t,\qquad y=-8-5t,\quad t\in\mathbb{Z}
}
\]

Some values:

| \(t\) | \(x\) | \(y\) | Check |
|---:|---:|---:|---|
| \(-2\) | \(-2\) | \(2\) | \(-30+42=12\) |
| \(-1\) | \(5\) | \(-3\) | \(75-63=12\) |
| \(0\) | \(12\) | \(-8\) | \(180-168=12\) |
| \(1\) | \(19\) | \(-13\) | \(285-273=12\) |

The table only illustrates a few solutions. The formula with \(t\in\mathbb{Z}\) is the complete description.

## 6. Cases with zero coefficients

The general solution formula can still be used if exactly one of the two coefficients is 0, provided \(a,b\) are not both equal to 0.

### 6.1. Case \(a=0\), \(b\ne0\)

The equation becomes:

\[
by=c
\]

There is an integer solution if and only if \(b\mid c\). Then \(y=c/b\), while \(x\) is arbitrary:

\[
x=t,\qquad y=\frac cb,\quad t\in\mathbb{Z}
\]

With the general formula, \(d=|b|\), so \(b/d\) equals 1 or -1 and \(a/d=0\). The formula also correctly describes all solutions.

### 6.2. Case \(b=0\), \(a\ne0\)

Similarly:

\[
ax=c
\]

has an integer solution if and only if \(a\mid c\). Then:

\[
x=\frac ca,\qquad y=t,\quad t\in\mathbb{Z}
\]

### 6.3. Case \(a=b=0\)

The equation is:

\[
0=c
\]

- If \(c=0\), every pair \((x,y)\in\mathbb{Z}^2\) is a solution.
- If \(c\ne0\), the equation has no solution.

This case must be separated because \(\gcd(0,0)\) cannot be used as \(d>0\) in the theorem and formulas above.

## 7. Non-negative and positive solutions

In applications, \(x,y\) often represent quantities of products, numbers of trips, or units of resources. Negative solutions then have no meaning, so the additional condition \(x,y\ge0\) or \(x,y>0\) is required.

We start from the general solution:

\[
x=x_0+\frac bd t,\qquad
y=y_0-\frac ad t
\]

Then solve the system of inequalities in terms of the integer parameter \(t\).

### 7.1. Example of finding non-negative solutions

Consider:

\[
6x+9y=30,\qquad x,y\in\mathbb{Z}_{\ge0}
\]

We have \(d=3\), and divide the whole equation by 3:

\[
2x+3y=10
\]

A particular solution is \((-10,10)\), because:

\[
2(-10)+3(10)=10
\]

Solution formula:

\[
x=-10+3t,\qquad y=10-2t,\quad t\in\mathbb{Z}
\]

Non-negativity conditions:

\[
-10+3t\ge0
\Rightarrow t\ge\frac{10}{3}
\]

\[
10-2t\ge0
\Rightarrow t\le5
\]

Since \(t\) is an integer, we have \(t\in\{4,5\}\).

- With \(t=4\): \((x,y)=(2,2)\).
- With \(t=5\): \((x,y)=(5,0)\).

Thus the equation has exactly two non-negative integer solutions:

\[
\boxed{(x,y)=(2,2)\quad\text{or}\quad(5,0)}
\]

If \(x,y>0\) is required, only the solution \((2,2)\) is kept.

### 7.2. Example of quantities of two package types

A warehouse needs to pack exactly 31 items into Type A packages holding 4 items and Type B packages holding 7 items. Let \(x,y\) be the numbers of Type A and Type B packages respectively. We have:

\[
4x+7y=31,\qquad x,y\in\mathbb{Z}_{\ge0}
\]

Since \(\gcd(4,7)=1\), the equation has integer solutions. We observe:

\[
31=4\cdot6+7\cdot1
\]

so \((6,1)\) is a non-negative solution.

The general solution formula has the form:

\[
x=6+7t,\qquad y=1-4t,\quad t\in\mathbb{Z}
\]

The condition \(x\ge0\) gives \(t\ge0\) (since \(t\le-1\) would make \(x<0\)). The condition \(y\ge0\) gives \(t\le0\). Therefore \(t=0\) is the only choice.

Thus there is only one way to pack: 6 Type A packages and 1 Type B package.

## 8. Connection to linear congruences

A linear congruence has the form:

\[
ax\equiv c\pmod m
\]

with \(m>0\). By the definition of congruence:

\[
ax\equiv c\pmod m
\iff m\mid(ax-c)
\]

This is equivalent to the existence of \(y\in\mathbb{Z}\) such that:

\[
ax-c=my
\]

or:

\[
ax-my=c
\]

This is a linear Diophantine equation in two unknowns \(x,y\).

Therefore, with \(m>0\), the congruence:

\[
ax\equiv c\pmod m
\]

has a solution if and only if:

\[
\boxed{\gcd(|a|,m)\mid c}
\]

If \(d=\gcd(|a|,m)\) and \(x_0\) is a solution of the corresponding Diophantine equation, the solutions \(x\) of the congruence form a unique residue class modulo \(m/d\):

\[
x\equiv x_0\pmod{m/d}
\]

### 8.1. Example of solving a congruence using GCD

Solve:

\[
15x\equiv12\pmod{21}
\]

We have:

\[
d=\gcd(15,21)=3
\]

Since \(3\mid12\), the congruence has solutions. Divide the coefficient, right-hand side, and modulus by 3:

\[
5x\equiv4\pmod7
\]

The inverse of 5 modulo 7 is 3 because:

\[
5\cdot3=15\equiv1\pmod7
\]

Multiply both sides by 3:

\[
x\equiv12\equiv5\pmod7
\]

Thus all solutions are:

\[
\boxed{x=5+7t,\quad t\in\mathbb{Z}}
\]

This result also matches the Diophantine equation:

\[
15x+21y=12
\]

which has general solution \(x=12+7t\), i.e., \(x\equiv5\pmod7\).

### 8.2. Case where the coefficient has a modular inverse

If:

\[
\gcd(a,m)=1
\]

then \(a\) has an inverse modulo \(m\). The congruence:

\[
ax\equiv c\pmod m
\]

has a unique solution modulo \(m\):

\[
x\equiv a^{-1}c\pmod m
\]

If the GCD is greater than 1, the congruence can still have solutions when the GCD divides \(c\), but one must divide the coefficient, right-hand side, and modulus by the GCD before finding the inverse of the reduced coefficient. One must not arbitrarily multiply by an inverse of \(a\) when \(a\) is not invertible modulo \(m\).

## 9. Equations with multiple unknowns

The GCD idea also extends to the equation:

\[
a_1x_1+a_2x_2+\cdots+a_nx_n=c
\]

with integer coefficients and unknowns. If the coefficients are not all equal to 0, the condition for having an integer solution is:

\[
\gcd(|a_1|,\ldots,|a_n|)\mid c
\]

This can be proved by applying Bézout's theorem for multiple numbers, or iterating extended Euclid to combine the coefficients.

Example:

\[
6x+10y+15z=1
\]

We have:

\[
\gcd(6,10,15)=1
\]

so the equation has integer solutions. Indeed:

\[
6(-4)+10(1)+15(1)=1
\]

hence \((x,y,z)=(-4,1,1)\) is a solution.

With multiple unknowns, describing all solutions requires more parameters and is no longer just a single-parameter formula as in the two-variable case. However, the GCD condition remains the first check.

## 10. Applications in modeling integer problems

Linear Diophantine equations are suitable for problems with integer quantity choices.

### 10.1. Combining packaging units

If one box type holds \(a\) items, another type holds \(b\) items, and exactly \(c\) items need to be packed, we set up:

\[
ax+by=c
\]

where \(x,y\) are the numbers of boxes of each type and usually must satisfy \(x,y\ge0\). The GCD indicates whether the total \(c\) is compatible with the packaging sizes. The general solution allows listing all possible combinations.

### 10.2. Period synchronization

If two events repeat with integer periods \(a,b\), the condition for offset coincidence times can be modeled by:

\[
ax-by=c
\]

Having an integer solution indicates that two cycle counts can be found so that the difference reaches the required value. If the variables must also be non-negative, additional time bounds need to be checked.

### 10.3. Modular arithmetic and cryptography

Linear congruences appear when computing modular inverses, solving remainder conditions, and manipulating integers modulo \(m\). Extended Euclid both gives the GCD and provides Bézout coefficients; when the GCD equals 1, one coefficient is the required modular inverse.

This is a fundamental component in modular arithmetic. In cryptographic applications, these operations are often used together with other results about prime numbers, factorization, and modular structure.

## 11. Procedure for solving linear Diophantine equations

For the equation \(ax+by=c\), follow this sequence:

1. **Identify the solution domain:** are integer, non-negative, or positive solutions needed?
2. **Handle special cases:** if \(a=b=0\), examine \(c=0\) and \(c\ne0\) separately.
3. **Compute the GCD:** set \(d=\gcd(|a|,|b|)\).
4. **Check the existence condition:** if \(d\nmid c\), conclude there are no integer solutions.
5. **Use extended Euclid:** find \(u,v\) such that \(au+bv=d\).
6. **Generate a particular solution:** set \(x_0=u(c/d)\), \(y_0=v(c/d)\).
7. **Write the general solution:** use \(x=x_0+(b/d)t\), \(y=y_0-(a/d)t\), \(t\in\mathbb{Z}\).
8. **Apply constraints:** solve inequalities for \(t\) if non-negative or positive solutions are needed.
9. **Verify:** substitute the particular solution or selected solutions into the original equation.

A quick checklist:

| Question | What to confirm |
|---|---|
| Are both coefficients equal to 0? | If yes, handle equation \(0=c\) separately |
| What is the GCD? | \(d=\gcd(|a|,|b|)>0\) |
| Existence condition? | \(d\mid c\) |
| Found Bézout coefficients? | \(au+bv=d\) |
| Is the particular solution correct? | \(ax_0+by_0=c\) |
| Is the general solution complete? | Parameter \(t\) runs over all of \(\mathbb{Z}\) |
| Have sign constraints been checked? | Retain only the \(t\) values satisfying the conditions |
| Has the result been checked? | Substitute into the original equation |

## 12. Common mistakes

1. **Solving only over real numbers:** finding a real solution does not mean an integer solution has been found.
2. **Skipping the GCD condition:** if \(d\nmid c\), there is no integer solution; testing many pairs of numbers does not replace this proof.
3. **Using a signed GCD:** \(d\) is chosen positive, i.e., \(\gcd(|a|,|b|)>0\) when the two coefficients are not both 0.
4. **Forgetting to flip signs of Bézout coefficients:** if running Euclid with \(|a|,|b|\), adjust signs to obtain \(au+bv=d\) for the original coefficients.
5. **Stating only one solution:** a particular solution is not all solutions; write the parametric formula.
6. **Using wrong signs in the general solution:** the standard formula is \(x=x_0+(b/d)t\), \(y=y_0-(a/d)t\).
7. **Bounding the parameter incorrectly:** for non-negative solutions, solve both inequalities for \(t\) simultaneously, then keep only integer values.
8. **Misapplying the congruence condition:** only divide a congruence by the GCD when the GCD divides the right-hand side; after dividing, the modulus must also be divided accordingly.
9. **Ignoring the zero-coefficient case:** if both coefficients are 0, examine \(0=c\) directly.

## Conclusion

The linear Diophantine equation \(ax+by=c\) has integer solutions if and only if the GCD of \(|a|\) and \(|b|\) divides \(c\), provided the two coefficients are not both equal to 0. Bézout's theorem and the extended Euclidean algorithm provide a particular solution; from there all integer solutions are expressed by a single integer parameter.

When the problem requires non-negative or positive solutions, sign conditions must be applied to the general formula. When moving to linear congruences, the same GCD condition determines solvability and allows reducing the modulus. This is the foundation for solving integer-quantity problems, period synchronization, and modular arithmetic operations in computer science.
