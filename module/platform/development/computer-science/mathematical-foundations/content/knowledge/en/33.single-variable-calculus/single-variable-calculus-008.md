# Taylor expansions and approximation remainders

A complex function can be approximated near a point by a simple polynomial. This idea is very useful because polynomials are easier to evaluate, differentiate, and integrate than many original functions. **Taylor expansions** construct the approximating polynomial using the derivatives of the function at a point; the **Taylor remainder** describes and bounds the error between the true function and that polynomial.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building the mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Taylor expansions are a foundational tool in numerical computation, error analysis, modeling nonlinear functions, and designing approximation algorithms.

## 1. The idea of approximating a function by a polynomial

Let \(f(x)\) be a function and \(a\) be a point in its domain. We want to find a polynomial \(P_n(x)\) of degree at most \(n\) such that \(P_n(x)\) is close to \(f(x)\) when \(x\) is near \(a\).

A polynomial has the form:

\[
P_n(x)=c_0+c_1(x-a)+\cdots+c_n(x-a)^n.
\]

We choose the coefficients so that the polynomial matches the function at \(a\), as well as its derivatives up to order \(n\):

\[
P_n^{(k)}(a)=f^{(k)}(a),
\qquad k=0,1,\ldots,n.
\]

This condition uniquely determines the Taylor polynomial of degree \(n\):

\[
\boxed{
T_n(x)
=\sum_{k=0}^{n}
\frac{f^{(k)}(a)}{k!}(x-a)^k.
}
\]

Where:

- \(a\) is the expansion point.
- \(n\) is the degree of the Taylor polynomial.
- \(f^{(k)}(a)\) is the \(k\)-th derivative of \(f\) at \(a\).
- \(0!=1\) and \(f^{(0)}(a)=f(a)\).

The polynomial \(T_n\) is a local model of \(f\) around \(a\). A higher degree \(n\) generally gives a better approximation when appropriate smoothness conditions are satisfied, though one should not assume the error always decreases at every point or for every function.

## 2. Taylor formula and Maclaurin polynomials

Writing out the first terms:

\[
\begin{aligned}
T_0(x)&=f(a),\\
T_1(x)&=f(a)+f'(a)(x-a),\\
T_2(x)&=f(a)+f'(a)(x-a)
+\frac{f''(a)}{2!}(x-a)^2,\\
T_3(x)&=f(a)+f'(a)(x-a)
+\frac{f''(a)}{2!}(x-a)^2
+\frac{f'''(a)}{3!}(x-a)^3.
\end{aligned}
\]

When choosing \(a=0\), we obtain the **Maclaurin expansion**, which is a special case of Taylor:

\[
\boxed{
T_n(x)=\sum_{k=0}^{n}
\frac{f^{(k)}(0)}{k!}x^k.
}
\]

### Example: expanding \(e^x\) around \(a=0\)

For \(f(x)=e^x\), every derivative equals \(e^x\), so:

\[
f^{(k)}(0)=1.
\]

Maclaurin polynomial of degree 3:

\[
\boxed{
T_3(x)=1+x+\frac{x^2}{2}
+\frac{x^3}{6}.
}
\]

Near \(x=0\), we can use:

\[
e^x\approx1+x+\frac{x^2}{2}+\frac{x^3}{6}.
\]

## 3. Why derivatives determine the coefficients

Consider the general polynomial:

\[
P_n(x)=c_0+c_1(x-a)+\cdots+c_n(x-a)^n.
\]

Substitute \(x=a\):

\[
P_n(a)=c_0.
\]

Differentiate the first time:

\[
P_n'(x)=c_1+2c_2(x-a)+\cdots
+nc_n(x-a)^{n-1},
\]

so:

\[
P_n'(a)=c_1.
\]

Differentiating a second time gives:

\[
P_n''(a)=2!c_2.
\]

Continuing in this way:

\[
P_n^{(k)}(a)=k!c_k.
\]

To have \(P_n^{(k)}(a)=f^{(k)}(a)\), we must choose:

\[
c_k=\frac{f^{(k)}(a)}{k!}.
\]

That is precisely the coefficient in Taylor's formula.

## 4. Taylor's theorem and the remainder

A Taylor polynomial is an approximation. To know how accurate the approximation is, we write:

\[
\boxed{f(x)=T_n(x)+R_n(x),}
\]

where \(R_n(x)\) is the **Taylor remainder**, that is, the signed error:

\[
R_n(x)=f(x)-T_n(x).
\]

A standard statement of Taylor's theorem is:

If \(f\) has continuous derivatives up to order \(n+1\) on the closed interval connecting \(a\) and \(x\), then there exists a point \(\xi\) strictly between \(a\) and \(x\) such that:

\[
\boxed{
R_n(x)=
\frac{f^{(n+1)}(\xi)}{(n+1)!}(x-a)^{n+1}.
}
\]

This is the **Lagrange form of the remainder**.

The point \(\xi\) depends on \(f,a,x,n\), and is usually not known exactly. Nevertheless, we can bound the value of the derivative on the whole interval to deduce an error bound.

### Lagrange error bound

If on the interval connecting \(a\) and \(x\):

\[
|f^{(n+1)}(t)|\leq M,
\]

then:

\[
\boxed{
|R_n(x)|
\leq\frac{M|x-a|^{n+1}}{(n+1)!}.
}
\]

This bound tells us the maximum guaranteed discrepancy between the function and the polynomial at the point under consideration.

## 5. Other forms of the remainder

Besides the Lagrange form, the Taylor remainder has other useful representations.

### Cauchy form

Under appropriate differentiability conditions, there exists \(\xi\) between \(a\) and \(x\) such that:

\[
\boxed{
R_n(x)=
\frac{f^{(n+1)}(\xi)}{n!}
(x-\xi)^n(x-a).
}
\]

The Cauchy form changes how the distance factors are distributed compared to the Lagrange form. Both represent the same remainder, though the intermediate point \(\xi\) may differ.

### Integral form

If \(f^{(n+1)}\) is continuous on the interval under consideration, the remainder can be written as:

\[
\boxed{
R_n(x)=\frac1{n!}
\int_a^x f^{(n+1)}(t)(x-t)^n\,dt.
}
\]

The integral form shows that the remainder accumulates the effect of the \((n+1)\)-th derivative over the entire interval from \(a\) to \(x\). It is also the basis for deriving the Lagrange bound.

Indeed, if \(|f^{(n+1)}(t)|\leq M\), then:

\[
\begin{aligned}
|R_n(x)|
&\leq\frac{M}{n!}
\left|\int_a^x(x-t)^n\,dt\right|\\
&=\frac{M|x-a|^{n+1}}{(n+1)!}.
\end{aligned}
\]

### Peano form

In an asymptotic expansion around \(a\), if \(f\) is differentiable up to order \(n\) in a neighborhood of \(a\), we can write:

\[
\boxed{
f(x)=T_n(x)+o((x-a)^n),
\qquad x\to a.
}
\]

The notation \(o((x-a)^n)\) means that the remainder divided by \((x-a)^n\) tends to 0 as \(x\to a\). The Peano form describes the smaller order of the error when approaching the expansion point, but does not directly provide a concrete numerical bound like the Lagrange form.

## 6. Example: approximating \(\ln(1+x)\)

Consider:

\[
f(x)=\ln(1+x),\qquad a=0.
\]

The derivatives:

\[
\begin{aligned}
f(x)&=\ln(1+x),\\
f'(x)&=\frac1{1+x},\\
f''(x)&=-\frac1{(1+x)^2},\\
f'''(x)&=\frac2{(1+x)^3},\\
f^{(4)}(x)&=-\frac6{(1+x)^4}.
\end{aligned}
\]

At \(x=0\):

\[
f(0)=0,\quad f'(0)=1,\quad
f''(0)=-1,\quad f'''(0)=2.
\]

Therefore the degree-3 Taylor polynomial is:

\[
\boxed{
T_3(x)=x-\frac{x^2}{2}+\frac{x^3}{3}.
}
\]

At \(x=0.1\):

\[
\begin{aligned}
T_3(0.1)
&=0.1-\frac{0.1^2}{2}
+\frac{0.1^3}{3}\\
&=0.095333\ldots
\end{aligned}
\]

True value:

\[
\ln(1.1)\approx0.0953102.
\]

Actual approximation error:

\[
|R_3(0.1)|\approx0.0000231.
\]

### Bounding the error

On the interval \([0, 0.1]\):

\[
|f^{(4)}(t)|
=\frac6{(1+t)^4}\leq6.
\]

Hence \(M=6\). Lagrange bound:

\[
\begin{aligned}
|R_3(0.1)|
&\leq\frac{6(0.1)^4}{4!}\\
&=\frac{6\cdot0.0001}{24}\\
&=0.000025.
\end{aligned}
\]

The actual error is smaller than the bound \(0.000025\), as guaranteed by the theorem.

## 7. Common Maclaurin expansions

Several functions have familiar Taylor series around 0:

### Exponential function

\[
\boxed{
e^x=\sum_{k=0}^{\infty}\frac{x^k}{k!}
=1+x+\frac{x^2}{2!}+\frac{x^3}{3!}+\cdots
}
\]

The series converges for all \(x\in\mathbb R\).

### Sine

\[
\boxed{
\sin x=\sum_{k=0}^{\infty}
(-1)^k\frac{x^{2k+1}}{(2k+1)!}
=x-\frac{x^3}{3!}+\frac{x^5}{5!}-\cdots
}
\]

The series converges for all \(x\in\mathbb R\).

### Cosine

\[
\boxed{
\cos x=\sum_{k=0}^{\infty}
(-1)^k\frac{x^{2k}}{(2k)!}
=1-\frac{x^2}{2!}+\frac{x^4}{4!}-\cdots
}
\]

The series converges for all \(x\in\mathbb R\).

### Logarithm

\[
\boxed{
\ln(1+x)=
\sum_{k=1}^{\infty}
(-1)^{k+1}\frac{x^k}{k}
=x-\frac{x^2}{2}+\frac{x^3}{3}-\cdots
}
\]

This series converges when \(-1<x\leq1\); at \(x=1\) the series converges conditionally to \(\ln2\), whereas at \(x=-1\) the series diverges.

### Geometric function

\[
\boxed{
\frac1{1-x}=\sum_{k=0}^{\infty}x^k
=1+x+x^2+x^3+\cdots
}
\]

The series converges when \(|x|<1\).

The domains of convergence are an important part of the formulas. Writing an infinite series does not automatically guarantee that the series equals the function at every point.

## 8. Example: approximating the exponential function with Taylor

For \(f(x)=e^x\), the degree-2 Maclaurin polynomial:

\[
T_2(x)=1+x+\frac{x^2}{2}.
\]

At \(x=0.1\):

\[
T_2(0.1)=1+0.1+\frac{0.01}{2}=1.105.
\]

True value:

\[
e^{0.1}\approx1.105170185.
\]

Actual error:

\[
|R_2(0.1)|\approx0.000170185.
\]

The 3rd derivative of \(e^x\) is still \(e^x\). On the interval \([0, 0.1]\):

\[
|f'''(t)|=e^t\leq e^{0.1}.
\]

Choosing \(M=e^{0.1}\), we have:

\[
\begin{aligned}
|R_2(0.1)|
&\leq\frac{e^{0.1}(0.1)^3}{3!}\\
&\approx0.0001842.
\end{aligned}
\]

The upper bound is larger than the actual error and confirms that the approximation lies within the computed limit.

## 9. Order of the remainder and asymptotic meaning

When \(x\) is near \(a\), the factor \((x-a)^{n+1}\) in the Lagrange bound typically causes the error to decrease rapidly with the distance to the expansion point:

\[
|R_n(x)|\leq
\frac{M}{(n+1)!}|x-a|^{n+1}.
\]

If \(M\) is bounded on a fixed neighborhood, we often write:

\[
R_n(x)=O((x-a)^{n+1})
\]

as \(x\to a\). The notation \(O((x-a)^{n+1})\) states that the magnitude of the remainder does not exceed a constant times \(|x-a|^{n+1}\) sufficiently close to \(a\).

Notation:

- \(O((x-a)^k)\): the error has magnitude at most of order \(|x-a|^k\).
- \(o((x-a)^k)\): the error is smaller than that order in the sense that the ratio tends to 0.

Do not confuse the two notations: \(o((x-a)^k)\) is a stronger condition than \(O((x-a)^k)\).

### Higher approximation degree does not mean error always decreases with degree

Increasing \(n\) by one makes the polynomial match one more derivative at \(a\), but the error bound also depends on higher-order derivatives. If the derivative is large or the point \(x\) is far from \(a\), a higher-degree polynomial does not necessarily improve the approximation at that point.

## 10. Choosing the expansion point

The point \(a\) directly affects the quality of the approximation.

### Expanding around 0

Maclaurin is convenient when an approximation near 0 is needed, or when the derivatives at 0 are simple.

### Expanding around a point near the target value

If we need to compute \(f(x)\) at a value near \(a\), expanding around \(a\) can yield a smaller error for the same polynomial degree because \(|x-a|\) is small.

For example, to approximate \(\ln(2.05)\), one can write:

\[
\ln(2.05)=\ln2+\ln(1+0.025)
\]

and expand \(\ln(1+u)\) around \(u=0\), instead of directly expanding \(\ln x\) around 0.

### Choosing a point inside a smooth region

The expansion point should lie in a region where the function has all required derivatives. If the function has a singularity or derivatives that grow very rapidly near the boundary of the domain, the remainder bound may not be useful.

## 11. Using the remainder to choose polynomial degree

Suppose we want to approximate \(f(x)\) with an error not exceeding \(\varepsilon>0\). If we can find \(M\) such that:

\[
|f^{(n+1)}(t)|\leq M
\]

on the interval connecting \(a\) and \(x\), it suffices to choose \(n\) satisfying:

\[
\boxed{
\frac{M|x-a|^{n+1}}{(n+1)!}
\leq\varepsilon.
}
\]

This is a sufficient condition. It can be conservative because \(M\) is an upper bound and may be much larger than the actual derivative values.

### Example of choosing the degree

Consider \(e^x\) at \(x=0.1\), expanded around \(a=0\), requiring error smaller than \(10^{-4}\). For a polynomial of degree \(n\), on the interval \([0, 0.1]\):

\[
|f^{(n+1)}(t)|=e^t\leq e^{0.1}.
\]

We need:

\[
\frac{e^{0.1}(0.1)^{n+1}}{(n+1)!}
\leq10^{-4}.
\]

Try \(n=2\):

\[
\frac{e^{0.1}(0.1)^3}{3!}
\approx1.84\cdot10^{-4},
\]

not yet sufficient.

For \(n=3\):

\[
\frac{e^{0.1}(0.1)^4}{4!}
\approx4.61\cdot10^{-6},
\]

which is smaller than \(10^{-4}\). Therefore the degree-3 polynomial satisfies the required error bound.

## 12. Taylor and approximating the sine function

With:

\[
\sin x=x-\frac{x^3}{3!}+\frac{x^5}{5!}-\cdots,
\]

we can approximate at \(x=0.2\) using the polynomial:

\[
T_4(x)=x-\frac{x^3}{6},
\]

because the coefficient of \(x^4\) is 0.

When applying Taylor's theorem of degree 4, the Lagrange remainder has the form:

\[
R_4(x)=\frac{f^{(5)}(\xi)}{5!}x^5.
\]

For \(f(x)=\sin x\), the 5th derivative is \(\cos x\), whose absolute value does not exceed 1. Therefore:

\[
|R_4(0.2)|
\leq\frac{(0.2)^5}{120}
\approx2.67\cdot10^{-6}.
\]

Approximate value:

\[
\sin(0.2)\approx0.2-\frac{0.2^3}{6}
=0.1986667.
\]

The error bound is small because the target point is close to the expansion center and the derivatives of sine are bounded by 1.

## 13. When does a Taylor series equal the function itself?

From Taylor's theorem:

\[
f(x)=T_n(x)+R_n(x).
\]

If for a fixed point \(x\):

\[
\lim_{n\to\infty}R_n(x)=0,
\]

then:

\[
\boxed{
f(x)=\sum_{k=0}^{\infty}
\frac{f^{(k)}(a)}{k!}(x-a)^k.
}
\]

The condition that the remainder tends to 0 is what must be checked to conclude that the Taylor series actually represents the function at that point.

A function having derivatives of all orders does not necessarily equal its Taylor series on a neighborhood. Example:

\[
f(x)=
\begin{cases}
e^{-1/x^2},&x\neq0,\\
0,&x=0.
\end{cases}
\]

This function has all derivatives at 0 equal to 0, so its Taylor series at 0 is the zero series. However, \(f(x)>0\) when \(x\neq0\). Thus the Taylor series does not equal the function at points other than 0, even though the function has derivatives of all orders.

A function that equals its Taylor series in a neighborhood is called an analytic function at that point. Infinite differentiability and analyticity are two different conditions.

## 14. Applications in computation and computer science

### Evaluating functions on a computer

Computers can use polynomials to approximate functions such as \(e^x\), \(\sin x\), \(\cos x\), or \(\ln x\). Algorithms typically combine:

- Range reduction of the input to move it into a favorable expansion region.
- Evaluating polynomials using Horner's scheme to reduce the number of multiplications.
- Remainder estimation to control error.

### Newton's method

The first-order Taylor expansion:

\[
f(x+h)\approx f(x)+f'(x)h
\]

is the basis for Newton's method for solving \(f(x)=0\). Setting the linear approximation to 0:

\[
f(x)+f'(x)h=0,
\]

we obtain:

\[
\boxed{x_{\text{new}}=x-\frac{f(x)}{f'(x)}.}
\]

This is an update using the tangent line of the function to estimate the root location. The method requires \(f'(x)\neq0\) at the current step, and convergence depends on the starting point as well as properties of the function.

### Errors in simulation

In physical or system simulations, replacing a nonlinear function with a polynomial can reduce computational cost. The Taylor remainder provides a way to quantify the modeling error caused by the approximation.

### Approximations in machine learning

Models that linearize a loss function or objective function around current parameters can use first-order or second-order Taylor expansions. The gradient and Hessian matrix arise from the derivative coefficients in the expansion.

## 15. Taylor approximation workflow diagram

~~~text
Chọn hàm f và điểm cần xấp xỉ x
                |
                v
       Chọn tâm khai triển a
                |
                v
   Tính các đạo hàm tại điểm a
                |
                v
   Lập đa thức Taylor bậc n
                |
                v
  Tìm cận đạo hàm cấp n+1 trên đoạn
                |
                v
    Ước lượng cận phần dư Lagrange
                |
         +------+------+
         |             |
         v             v
   Sai số đạt yêu   Sai số chưa đạt
   cầu đã chọn      yêu cầu đã chọn
         |             |
         v             v
     Chấp nhận     Tăng bậc n hoặc
     xấp xỉ        chọn tâm a khác
~~~

## 16. Common mistakes

- **Forgetting the factorial:** the correct coefficient is \(f^{(k)}(a)/k!\).
- **Confusing Taylor with Maclaurin:** Maclaurin is simply Taylor at \(a=0\).
- **Using the wrong derivative order:** the remainder of a degree-\(n\) polynomial depends on the \((n+1)\)-th derivative.
- **Confusing the polynomial with the function:** \(T_n(x)\) is only an approximation; the remainder must be examined to know the accuracy.
- **Not checking theorem conditions:** the Lagrange form requires the \((n+1)\)-th derivative to exist and satisfy sufficient conditions on the interval connecting the two points.
- **Taking the derivative bound only at the center:** one must find an upper bound over the entire interval between \(a\) and \(x\).
- **Forgetting absolute values:** the error bound uses \(|R_n(x)|\) and \(|x-a|\).
- **Assuming higher degree is always better:** higher-order derivatives can be large; the approximation region and convergence must be examined.
- **Assuming every smooth function equals its Taylor series:** infinite differentiability is not enough to guarantee analyticity.
- **Ignoring the domain of convergence of an infinite series:** each expansion has its own domain of convergence.
- **Treating a conservative bound as the actual error:** a bound only guarantees the error does not exceed a certain level; the actual error can be smaller.

## 17. Self-check exercises

**Exercise 1.** Write the degree-2 Taylor polynomial of \(f(x)=x^3+2x\) around \(a=1\).

**Exercise 2.** Write the degree-3 Maclaurin polynomial of \(e^x\).

**Exercise 3.** Compute the degree-2 Taylor polynomial of \(f(x)=\ln x\) around \(a=1\).

**Exercise 4.** State the Lagrange form of the remainder for the degree-\(n\) Taylor polynomial.

**Exercise 5.** If \(|f^{(3)}(t)|\leq4\) on the interval from \(a=0\) to \(x=0.2\), find an error bound when using the degree-2 Taylor polynomial.

**Exercise 6.** Use the degree-3 Maclaurin polynomial to approximate \(\ln(1.1)\).

**Exercise 7.** Why must we check the remainder when concluding that an infinite Taylor series equals the original function?

**Exercise 8.** For \(f(x)=\sin x\), write the degree-5 Maclaurin polynomial.

**Exercise 9.** If \(f\) has all derivatives at \(a\), is that sufficient to conclude that \(f\) equals its Taylor series in a neighborhood?

**Exercise 10.** State the relationship between the first-order Taylor expansion and the update step of Newton's method.

### Suggested answers

1. \(f(1)=3\), \(f'(x)=3x^2+2\), \(f'(1)=5\), \(f''(x)=6x\), \(f''(1)=6\). Therefore \(T_2(x)=3+5(x-1)+3(x-1)^2\).
2. \(T_3(x)=1+x+x^2/2+x^3/6\).
3. \(f(1)=0\), \(f'(1)=1\), \(f''(1)=-1\), so \(T_2(x)=(x-1)-(x-1)^2/2\).
4. There exists \(\xi\) between \(a\) and \(x\) such that \(R_n(x)=f^{(n+1)}(\xi)(x-a)^{n+1}/(n+1)!\).
5. \(|R_2(0.2)|\leq4(0.2)^3/3!=0.005333\ldots\).
6. \(T_3(0.1)=0.1-0.01/2+0.001/3=0.095333\ldots\).
7. Because \(f(x)=T_n(x)+R_n(x)\); only when \(R_n(x)\to0\) can one conclude that the limit of the polynomials equals \(f(x)\).
8. \(T_5(x)=x-x^3/6+x^5/120\).
9. No. An infinitely differentiable function may not be analytic; one must check that the remainder tends to 0.
10. First-order Taylor \(f(x+h)\approx f(x)+f'(x)h\). Setting the right-hand side to 0 to estimate the root gives \(h=-f(x)/f'(x)\), leading to \(x_{\text{new}}=x-f(x)/f'(x)\).

## Conclusion

The degree-\(n\) Taylor polynomial at \(a\) is constructed from the derivatives of the function up to order \(n\), with coefficients \(f^{(k)}(a)/k!\). The remainder \(R_n=f-T_n\) describes the error of the approximation; the Lagrange form gives the bound \(|R_n(x)|\leq M|x-a|^{n+1}/(n+1)!\) when the \((n+1)\)-th derivative is bounded on the interval under consideration. The Cauchy, integral, and Peano forms provide representations of the remainder for different purposes. To use an infinite Taylor series to represent the function itself, one must prove that the remainder tends to 0. These tools help construct controlled approximations in numerical computation, simulation, Newton's method, and machine learning.
