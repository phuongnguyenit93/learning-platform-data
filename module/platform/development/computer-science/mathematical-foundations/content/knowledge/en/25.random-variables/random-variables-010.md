# Linear transformations and rescaling

A random variable can have its units converted, its measurement origin shifted, or its magnitude changed by applying a transformation of the form `Y=aX+b`. The coefficient `a` scales or reverses the direction of the values; the constant `b` shifts all values up or down. This is an affine transformation of a random variable, often simply called a linear transformation in statistics.

This transformation appears when converting temperature from Celsius to Fahrenheit, converting scores to another scale, standardizing data, or changing measurement units. We need to know not only the new values but also how the probability distribution, expectation, variance, and standard deviation change. The lesson belongs to the **Random Variables** chapter of the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module, where probability models are used to describe data and systems.

## 1. Random variables and affine transformations

A real random variable `X` is a function mapping each outcome of a random experiment to a real number. Given a random variable `X`, we can create a new random variable by transforming the values of `X`.

Given two real constants `a` and `b`. Define:

\[
\boxed{Y=aX+b.}
\]

Where:

- `a` is the *scale factor*. If `|a|>1`, distances between values are magnified; if `0<|a|<1`, distances are shrunk.
- The sign of `a` determines the direction: `a>0` preserves order; `a<0` reverses order.
- `b` is the *shift* (or offset), adding the same amount to every value.

In linear algebra, the map `x↦ax` is linear; the map `x↦ax+b` with non-zero `b` is affine. In statistics, the phrase “linear transformation” is often used for the form `aX+b` as well; this lesson uses the full formula to avoid confusion.

For example, if `X` is temperature in Celsius, then temperature in Fahrenheit is computed by:

\[
F=\frac95X+32.
\]

The factor `9/5` changes the unit size, while `32` shifts the measurement origin. Each Celsius value corresponds to exactly one Fahrenheit value.

## 2. Three cases for the coefficient a

### Case `a>0`: scaling and preserving order

If `a>0`, the function `x↦ax+b` is increasing. For two values `x₁<x₂`:

\[
ax_1+b<ax_2+b.
\]

The order of values does not change. A larger value of `X` still gives a larger value of `Y`.

For example `Y=2X+3`: the values `1,2,3` are transformed into `5,7,9`.

### Case `a<0`: reversing direction

If `a<0`, the function `x↦ax+b` is decreasing. For `x₁<x₂`:

\[
ax_1+b>ax_2+b.
\]

The order is reversed. Small values of `X` become large values of `Y` and vice versa.

For example `Y=10-2X`: the values `1,2,3` are transformed into `8,6,4`.

### Case `a=0`: constant random variable

If `a=0`, then:

\[
Y=b
\]

with probability 1. The new random variable no longer varies; it always takes the value `b`.

This case cannot be handled with the inverse formula `(y-b)/a` because division by 0 is impossible. It also does not have an ordinary probability density with respect to length on the number line; its distribution is a probability mass concentrated at `b`.

## 3. Transforming values and the range

If `X` takes values in the set `S`, then `Y=aX+b` takes values in the image of that set under the map `x↦ax+b`:

\[
S_Y=\{ax+b:x\in S\}.
\]

For `a≠0`, each value `x` gives a different value `y`, so the map is one-to-one and has an inverse function:

\[
\boxed{x=\frac{y-b}{a}.}
\]

For `a=0`, all values of `X` are mapped to a single point `b`.

For example, if `X` only takes values `{0,1,2,3}` and `Y=3X-1`, then:

\[
S_Y=\{-1,2,5,8\}.
\]

If `Y=5-2X`, the range becomes `{5,3,1,-1}`; it can be written in ascending order as `{-1,1,3,5}`.

For a continuous interval `X∈[u,v]`:

- If `a>0`, `Y∈[au+b,av+b]`.
- If `a<0`, `Y∈[av+b,au+b]`.

The two endpoints can be written compactly as `min(au+b,av+b)` and `max(au+b,av+b)`.

## 4. Discrete distribution after transformation

Suppose `X` is a discrete random variable with probability mass function:

\[
p_X(x)=P(X=x).
\]

Set `Y=aX+b`.

### When `a≠0`

Because the map is one-to-one, for `Y=y` it is necessary that:

\[
X=\frac{y-b}{a}.
\]

Therefore:

\[
\boxed{
p_Y(y)=P(Y=y)
=p_X\left(\frac{y-b}{a}\right),
}
\]

where the probability equals 0 if `(y-b)/a` does not belong to the range of `X`.

The probability masses keep their magnitudes; only their positions on the number line change. If `a<0`, the order of the masses is reversed.

### When `a=0`

`Y=b` surely, so:

\[
P(Y=b)=1,
\qquad P(Y=y)=0\quad(y\ne b).
\]

### Example: transforming die outcomes

Roll a fair die and let `X` be the number of pips shown. Then:

\[
P(X=x)=\frac16,\qquad x\in\{1,2,3,4,5,6\}.
\]

Set `Y=2X+3`. The new distribution table is:

| `x` | `P(X=x)` | `y=2x+3` | `P(Y=y)` |
|---:|---:|---:|---:|
| 1 | `1/6` | 5 | `1/6` |
| 2 | `1/6` | 7 | `1/6` |
| 3 | `1/6` | 9 | `1/6` |
| 4 | `1/6` | 11 | `1/6` |
| 5 | `1/6` | 13 | `1/6` |
| 6 | `1/6` | 15 | `1/6` |

The probabilities do not change because each old outcome maps to exactly one new outcome.

## 5. Cumulative distribution function when a is positive

The cumulative distribution function (CDF) of `X` is defined as:

\[
F_X(x)=P(X\le x).
\]

For `Y=aX+b` and `a>0`:

\[
\begin{aligned}
F_Y(y)
&=P(Y\le y)\\
&=P(aX+b\le y)\\
&=P\left(X\le\frac{y-b}{a}\right).
\end{aligned}
\]

Therefore:

\[
\boxed{F_Y(y)=F_X\left(\frac{y-b}{a}\right),\quad a>0.}
\]

Because `a` is positive, when dividing the inequality, the direction does not change. The CDF is shifted and scaled by the same transformation.

## 6. Cumulative distribution function when a is negative

When `a<0`, dividing the inequality by `a` **reverses the direction**:

\[
\begin{aligned}
F_Y(y)
&=P(aX+b\le y)\\
&=P\left(X\ge\frac{y-b}{a}\right).
\end{aligned}
\]

Set `t=(y-b)/a`. For any random variable:

\[
P(X\ge t)=1-P(X<t)=1-F_X(t^-),
\]

where:

\[
F_X(t^-)=\lim_{u\uparrow t}F_X(u)=P(X<t)
\]

is the left-hand limit of the CDF at `t`. Therefore:

\[
\boxed{
F_Y(y)=1-F_X\left(\left(\frac{y-b}{a}\right)^-\right),
\quad a<0.
}
\]

The left-hand limit must be used so that the formula is also correct for discrete distributions with a probability mass at `t`. If `X` is continuous and has no point mass at `t`, we can write simply:

\[
F_Y(y)=1-F_X\left(\frac{y-b}{a}\right).
\]

### Example: reversing the direction of a die

With `X` being the outcome of a die, set `Y=10-2X`. Then `Y` takes values `8,6,4,2,0,-2`, each with probability `1/6`.

Compute `P(Y≤5)`:

\[
\begin{aligned}
P(Y\le5)
&=P(10-2X\le5)\\
&=P(X\ge2.5)\\
&=P(X\in\{3,4,5,6\})\\
&=\frac46=\frac23.
\end{aligned}
\]

The result shows that one cannot preserve the direction of an inequality when the multiplier is negative.

## 7. Probability density when X is continuous

Suppose `X` is a continuous random variable with density `f_X(x)`. For `Y=aX+b` and `a≠0`, the new density is:

\[
\boxed{
f_Y(y)=\frac1{|a|}
f_X\left(\frac{y-b}{a}\right).
}
\]

The factor `1/|a|` is the length correction factor. When `|a|` is large, the distribution spreads out on the number line so the density decreases; when `|a|` is small, the distribution is compressed so the density increases.

### Explanation via the CDF and derivative

If `a>0`, from the CDF formula:

\[
F_Y(y)=F_X\left(\frac{y-b}{a}\right).
\]

Differentiating with respect to `y`:

\[
f_Y(y)=f_X\left(\frac{y-b}{a}\right)\frac1a.
\]

If `a<0`, the CDF is `1-F_X((y-b)/a)` in the continuous case. Differentiating gives:

\[
f_Y(y)=-f_X\left(\frac{y-b}{a}\right)\frac1a
=\frac1{|a|}f_X\left(\frac{y-b}{a}\right).
\]

Both cases are unified using the absolute value `|a|`.

### Example: transforming a uniform distribution

Suppose `X~Uniform(0,1)`, so:

\[
f_X(x)=\begin{cases}
1,&0\le x\le1,\\
0,&\text{otherwise}.
\end{cases}
\]

Set `Y=3X+2`. The range transforms to `[2,5]`. For `2≤y≤5`:

\[
f_Y(y)=\frac13f_X\left(\frac{y-2}{3}\right)=\frac13.
\]

Therefore `Y~Uniform(2,5)`. The area under the density still equals 1:

\[
\int_2^5\frac13\,dy=1.
\]

The factor `1/3` preserves the total probability after the support interval is stretched from width 1 to width 3.

## 8. The case a equals 0 and degenerate distributions

If `Y=b` surely, the CDF is a step function:

\[
F_Y(y)=\begin{cases}
0,&y<b,\\
1,&y\ge b.
\end{cases}
\]

This is a degenerate distribution at `b`. It has a probability mass of 1 at a single point. This distribution cannot be represented by an ordinary density `f_Y(y)` with respect to length such that integrating over every interval gives the correct probability; it can be described by a Dirac delta mass if generalized distribution theory is used.

Therefore, the density formula with factor `1/|a|` applies only when `a≠0`.

## 9. Expectation of a linear transformation

If `E[X]` exists finitely and `Y=aX+b`, linearity of expectation gives:

\[
\boxed{E[Y]=E[aX+b]=aE[X]+b.}
\]

The coefficient `a` multiplies the expectation, while `b` is added directly.

### Proof for discrete variables

For a discrete distribution:

\[
\begin{aligned}
E[Y]
&=\sum_x(ax+b)p_X(x)\\
&=a\sum_xxp_X(x)+b\sum_xp_X(x)\\
&=aE[X]+b,
\end{aligned}
\]

because the sum of probabilities equals 1.

### Die example

With `X` being the number of pips of a fair die:

\[
E[X]=\frac{1+2+3+4+5+6}{6}=3.5.
\]

Set `Y=2X+3`, we have:

\[
E[Y]=2(3.5)+3=10.
\]

This also equals the average of the values `5,7,9,11,13,15`.

## 10. Variance and standard deviation

Variance measures the degree of dispersion around the expectation:

\[
\operatorname{Var}(X)=E[(X-E[X])^2].
\]

For `Y=aX+b` and finite `Var(X)`:

\[
\begin{aligned}
\operatorname{Var}(Y)
&=E[(Y-E[Y])^2]\\
&=E[(aX+b-(aE[X]+b))^2]\\
&=E[a^2(X-E[X])^2]\\
&=a^2\operatorname{Var}(X).
\end{aligned}
\]

Therefore:

\[
\boxed{\operatorname{Var}(aX+b)=a^2\operatorname{Var}(X).}
\]

The constant `b` does not affect the variance because shifting the entire distribution does not change the distances between values and the expectation. The coefficient `a` multiplies every deviation by `a`, so squared deviations are multiplied by `a²`.

The standard deviation is the non-negative square root of the variance:

\[
\sigma_X=\sqrt{\operatorname{Var}(X)}.
\]

Therefore:

\[
\boxed{\sigma_{aX+b}=|a|\sigma_X.}
\]

One must use `|a|`, not `a`, because standard deviation is always non-negative.

### Die example

The variance of a fair die is:

\[
\operatorname{Var}(X)=\frac{35}{12}.
\]

For `Y=2X+3`:

\[
\operatorname{Var}(Y)=4\cdot\frac{35}{12}=\frac{35}{3},
\]

and:

\[
\sigma_Y=2\sqrt{\frac{35}{12}}=\sqrt{\frac{35}{3}}.
\]

If `Y` is replaced by `10-2X`, the variance still equals `35/3` and the standard deviation still equals `√(35/3)`, even though the order of outcomes has been reversed.

## 11. Second moment and the formula E[X²]

A commonly used way to compute variance is:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2.}
\]

For `Y=aX+b`:

\[
E[Y^2]=E[(aX+b)^2]
=a^2E[X^2]+2abE[X]+b^2.
\]

Combining with `E[Y]=aE[X]+b`, we recover:

\[
\operatorname{Var}(Y)=a^2(E[X^2]-(E[X])^2).
\]

This formula is useful when the distribution is given as a probability table and we have already computed `E[X]` and `E[X²]`.

## 12. Standardization and z-scores

If `X` has expectation `μ` and standard deviation `σ>0`, the standardized variable is defined as:

\[
\boxed{Z=\frac{X-\mu}{\sigma}.}
\]

This is an affine transformation with `a=1/σ` and `b=-μ/σ`. The expectation and variance of `Z` are:

\[
E[Z]=\frac{E[X]-\mu}{\sigma}=0,
\]

\[
\operatorname{Var}(Z)=\frac1{\sigma^2}\operatorname{Var}(X)=1.
\]

Therefore:

\[
\boxed{E[Z]=0,\qquad \operatorname{Var}(Z)=1.}
\]

The value `z` tells how many standard deviations an observation is from the expectation:

- `z=0`: the observation equals the expectation.
- `z=1`: one standard deviation above the expectation.
- `z=-2`: two standard deviations below the expectation.

Standardization helps compare data with different units or scales. However, standardization does not turn an arbitrary distribution into a normal distribution; it only resets the expectation to 0 and the variance to 1.

If `σ=0`, the random variable is already almost surely constant and cannot be standardized by dividing by `σ`.

## 13. Transforming a normal distribution

If:

\[
X\sim N(\mu,\sigma^2),\qquad \sigma>0,
\]

then for `Y=aX+b`:

\[
\boxed{Y\sim N(a\mu+b,a^2\sigma^2).}
\]

For `a≠0`, an affine transformation of a normal random variable still has a normal distribution. If `a<0`, the distribution is reflected yet still normal; the mean shifts to `aμ+b`, and the variance is multiplied by `a²`.

If `a=0`, `Y=b` is a degenerate distribution, not a non-degenerate normal distribution.

### Example

Suppose the processing time of a request has distribution:

\[
X\sim N(120,15^2)\text{ milliseconds}.
\]

A new system makes the measured time equal to `Y=0.8X+10`. Then:

\[
E[Y]=0.8(120)+10=106,
\]

\[
\operatorname{Var}(Y)=0.8^2(15^2)=144,
\]

so the standard deviation is 12 milliseconds. Therefore:

\[
Y\sim N(106,12^2).
\]

## 14. Covariance and correlation when transforming only one variable

When `X` and `W` have finite variance, covariance is defined as:

\[
\operatorname{Cov}(X,W)
=E[(X-E[X])(W-E[W])].
\]

If we transform `Y=aX+b`, then:

\[
\boxed{\operatorname{Cov}(Y,W)=a\operatorname{Cov}(X,W).}
\]

The constant `b` does not affect covariance; the coefficient `a` multiplies covariance.

If both standard deviations are positive, the Pearson correlation coefficient is:

\[
\rho_{X,W}=\frac{\operatorname{Cov}(X,W)}{\sigma_X\sigma_W}.
\]

For `a≠0`:

\[
\boxed{\rho_{Y,W}=\operatorname{sgn}(a)\rho_{X,W}.}
\]

Because the standard deviation of `Y` is `|a|σ_X`, we have:

- If `a>0`, the correlation does not change.
- If `a<0`, the sign of the correlation is reversed.
- If `a=0`, `Y` has variance 0 so the correlation coefficient with `W` is undefined.

If both variables are transformed `Y=aX+b`, `Z=cW+d` with `a,c≠0`, then:

\[
\rho_{Y,Z}=\operatorname{sgn}(ac)\rho_{X,W}.
\]

This explains why positive unit conversions do not change correlation, while reversing the direction of one scale reverses the sign of correlation.

## 15. Changing measurement units and interpretation

The transformation `Y=aX+b` frequently appears when converting units.

### Celsius to Fahrenheit

\[
F=\frac95C+32.
\]

If Celsius temperature has expectation `μ_C` and standard deviation `σ_C`, then:

\[
\mu_F=\frac95\mu_C+32,
\qquad
\sigma_F=\frac95\sigma_C.
\]

The standard deviation does not add 32 because shifting the origin does not change dispersion.

### Converting meters to centimeters

\[
L_{cm}=100L_m.
\]

Expectation and standard deviation are both multiplied by 100; variance is multiplied by `100²=10000`.

### Shifting the reference time

If `X` is the number of minutes since 8 a.m. and `Y=X+120` is the number of minutes since 10 a.m., the expectation increases by 120 while the variance does not change. Shifting the time origin does not change the dispersion of durations.

## 16. Probability of an interval after transformation

To compute the probability `c<Y≤d`, substitute `Y=aX+b` and solve the inequality for `X`.

If `a>0`:

\[
c< aX+b\le d
\quad\Longleftrightarrow\quad
\frac{c-b}{a}<X\le\frac{d-b}{a}.
\]

If `a<0`, the directions of both inequalities reverse:

\[
c< aX+b\le d
\quad\Longleftrightarrow\quad
\frac{d-b}{a}\le X<\frac{c-b}{a}.
\]

For continuous distributions, the probability at a point equals 0 so open/closed differences at the two endpoints do not change the probability. For discrete distributions, one must keep the signs `<` and `≤` exact.

For example, if `Y=10-2X`, the probability `2<Y≤8` is equivalent to:

\[
1\le X<4.
\]

If `X` is the outcome of a fair die, the matching values are `1,2,3`, so the probability equals `3/6=1/2`.

## 17. Combined example from a distribution table

Given a discrete random variable `X` with distribution:

| `x` | -1 | 0 | 2 |
|---:|---:|---:|---:|
| `P(X=x)` | 0.2 | 0.5 | 0.3 |

We compute the expectation:

\[
E[X]=(-1)(0.2)+0(0.5)+2(0.3)=0.4.
\]

Second moment:

\[
E[X^2]=1(0.2)+0+4(0.3)=1.4.
\]

Variance:

\[
\operatorname{Var}(X)=1.4-0.4^2=1.24.
\]

Set `Y=-3X+2`. The new values and probabilities are:

| `x` | `P(X=x)` | `y=-3x+2` | `P(Y=y)` |
|---:|---:|---:|---:|
| -1 | 0.2 | 5 | 0.2 |
| 0 | 0.5 | 2 | 0.5 |
| 2 | 0.3 | -4 | 0.3 |

New expectation:

\[
E[Y]=-3(0.4)+2=0.8.
\]

New variance:

\[
\operatorname{Var}(Y)=(-3)^2(1.24)=11.16.
\]

New standard deviation:

\[
\sigma_Y=3\sqrt{1.24}.
\]

The probability of each value does not change, but the order of the values is reversed because `a=-3`.

## 18. Python code illustrating the transformation

For a discrete distribution table, we can create a new table by applying `a*x+b` to each value and keeping the probability unchanged if `a≠0`:

```python
def affine_transform(distribution, a, b):
    """distribution: dict {value: probability}; supports any real a and b."""
    if a == 0:
        return {b: 1.0}

    transformed = {}
    for x, probability in distribution.items():
        y = a * x + b
        transformed[y] = transformed.get(y, 0.0) + probability
    return transformed

dist_x = {-1: 0.2, 0: 0.5, 2: 0.3}
dist_y = affine_transform(dist_x, a=-3, b=2)

print(dist_y)  # {5: 0.2, 2: 0.5, -4: 0.3}
```

Accumulating probabilities at the same `y` reflects the general rule: if multiple input values have the same image, their probabilities must be summed. In this affine transformation, that only occurs when `a=0`, when all probabilities are gathered at `b`; when `a≠0`, the mapping is one-to-one.

We can verify the expectation and variance using the table:

```python
def moments(distribution):
    mean = sum(x * p for x, p in distribution.items())
    second_moment = sum(x * x * p for x, p in distribution.items())
    variance = second_moment - mean * mean
    return mean, variance

mu_x, var_x = moments(dist_x)
mu_y, var_y = moments(dist_y)

assert abs(mu_y - (-3 * mu_x + 2)) < 1e-12
assert abs(var_y - 9 * var_x) < 1e-12
```

The code uses floating-point numbers, so result comparisons use a tolerance error. For calculations requiring exact precision, one can use fractions or an appropriate decimal type.

## 19. Common mistakes

**Adding `b` to the variance.** Shifting all values does not change dispersion. The correct formula is `Var(aX+b)=a²Var(X)`.

**Multiplying variance by `a` instead of `a²`.** Variance is based on squared deviations, so the coefficient must be squared.

**Using `a` for standard deviation when `a<0`.** Standard deviation is always non-negative; the formula is `|a|σ_X`.

**Forgetting to reverse the inequality direction when `a<0`.** When dividing an inequality by a negative number, the direction must flip. This directly affects the CDF and interval probabilities.

**Omitting the factor `1/|a|` in the density.** The density must change so that total probability remains equal to 1 when the number line is scaled.

**Using the density formula when `a=0`.** In that case the new variable is constant and the distribution has a probability mass at one point, with no ordinary density.

**Using the inverse formula when `a=0`.** The expression `(y-b)/a` is undefined. One must handle separately the case where the new variable equals the constant `b`.

**Thinking standardization produces a normal distribution.** Standardization only makes the expectation equal to 0 and variance equal to 1; the distribution shape does not automatically become Gaussian.

**Forgetting to convert units for standard deviation.** Standard deviation has the same units as the original variable and is multiplied by `|a|`; variance has squared units and is multiplied by `a²`.

## 20. Procedure for solving linear transformation problems

1. **Identify the transformation:** write `Y=aX+b` clearly, stating the units of `X`, `Y`, `a`, and `b` if any.
2. **Check the coefficient:** classify `a>0`, `a<0`, or `a=0`.
3. **Find the range:** transform each value or the two endpoints of the support; reverse the order if `a<0`.
4. **Transform the distribution:** for discrete variables, map each probability mass; for continuous variables, use the CDF formula or density factor `1/|a|`.
5. **Compute the expectation:** use `E[Y]=aE[X]+b` when the expectation exists.
6. **Compute variance and standard deviation:** use `Var(Y)=a²Var(X)` and `σ_Y=|a|σ_X`.
7. **Handle inequalities:** if `a<0`, reverse the direction when solving for `X`.
8. **Check the results:** total probability must equal 1; variance is non-negative; standard deviation is non-negative; units must be consistent.

## 21. Self-check

1. Given `Y=3X+2`. If `X=4`, what is the value of `Y`?
2. If `X` has expectation 5 and `Y=2X-3`, compute `E[Y]`.
3. If `Var(X)=4` and `Y=3X+7`, compute the variance and standard deviation of `Y`.
4. If `Y=8-2X`, is the order of values preserved?
5. Given `X` takes values `{1,2,3}` with equal probability. Find the distribution of `Y=2X+1`.
6. If `X` is continuous with density `f_X`, write the density of `Y=-4X+5`.
7. If `X~Uniform(0,1)`, determine the distribution of `Y=3X+2`.
8. If `X~N(10,4)`, determine the distribution of `Y=-2X+1`.
9. Why does `Var(X+100)=Var(X)`?
10. If `Z=(X-μ)/σ` with `σ>0`, compute the expectation and variance of `Z`.
11. For `a<0`, what inequality in terms of `X` does `P(aX+b≤y)` turn into?
12. If `a=0`, what characteristic does the distribution of `Y=aX+b` have?

**Suggested answers:**

1. `Y=3·4+2=14`.
2. `E[Y]=2·5-3=7`.
3. `Var(Y)=3²·4=36`; standard deviation `σ_Y=6`.
4. No. Because the coefficient `-2` is negative, the order is reversed.
5. `Y` takes `3,5,7`, each value with probability `1/3`.
6. `f_Y(y)=1/4·f_X((5-y)/4)`.
7. `Y~Uniform(2,5)` with density `1/3` on `[2,5]`.
8. `Y~N(-19,16)` because the expectation is `-2·10+1=-19` and the variance is `(-2)²·4=16`.
9. Adding a constant only shifts all values and the expectation by the same amount, without changing deviations from the expectation.
10. `E[Z]=0`, `Var(Z)=1`.
11. `X≥(y-b)/a`; the inequality direction flips due to dividing by a negative number.
12. `Y=b` with probability 1, which is a degenerate distribution at `b`.

## Conclusion

The transformation `Y=aX+b` changes the location and scale of a random variable. When `a>0`, order is preserved; when `a<0`, order is reversed; when `a=0`, the new variable becomes a constant. For `a≠0`, discrete distributions keep the probability masses at the mapped values, the CDF must account for the sign of `a`, and continuous densities receive the factor `1/|a|`. Expectation transforms into `aE[X]+b`, variance into `a²Var(X)`, and standard deviation into `|a|σ_X`. Standardization is a special case that brings the expectation to 0 and variance to 1. When solving problems, check the sign of the coefficient, the condition `a=0`, the range, inequality directions, and units of measurement.
