# Modeling selections with repetition via product generating functions

Many combinatorial problems require selecting objects from different types, where each type can be selected multiple times. We need to count the number of ways to select so that the total weight, cost, or another quantity reaches an exact target. If all possibilities are listed directly, the number of cases can grow very fast.

Generating functions turn a counting problem into the problem of finding a coefficient of a polynomial or power series product. Each factor describes the possible choices for one object type; multiplying the factors combines independent choices across the types. This technique is an important tool in combinatorics, and also supports modeling and algorithm analysis in computer science.

## 1. Basic idea

Suppose there are \(m\) types of objects. Each object of type \(i\) contributes weight \(w_i\), and that type is selected \(k_i\) times. The total weight of the selection is:

\[
N=w_1k_1+w_2k_2+\cdots+w_mk_m.
\]

If each type can be selected an unlimited number of times, the variables \(k_i\) are non-negative integers. The problem of counting ways to select so that total weight equals \(N\) is equivalent to counting non-negative integer solutions of:

\[
w_1k_1+w_2k_2+\cdots+w_mk_m=N.
\]

For a type with weight \(w_i\), the choices contribute respectively:

\[
1,\ x^{w_i},\ x^{2w_i},\ x^{3w_i},\ldots
\]

The exponent indicates the total weight contributed, while the coefficient indicates the number of ways to produce that weight. The sum of possibilities for this type is:

\[
1+x^{w_i}+x^{2w_i}+\cdots
=\frac{1}{1-x^{w_i}}.
\]

Since the types are chosen independently, we multiply their generating functions:

\[
\boxed{
G(x)=\prod_{i=1}^{m}\frac{1}{1-x^{w_i}}
}.
\]

The coefficient of \(x^N\) in \(G(x)\), denoted \([x^N]G(x)\), is the number of ways to select with total weight equal to \(N\):

\[
\boxed{\text{Number of ways}=[x^N]G(x)}.
\]

Here, each way is determined by the quantity chosen from each type. The order in which objects are picked is not counted as a new selection.

## 2. Why does multiplying generating functions combine choices?

Consider two types of objects with generating functions:

\[
A(x)=\sum_{a\geq0}a_ax^a,\qquad
B(x)=\sum_{b\geq0}b_bx^b.
\]

When choosing one option from the first type and one option from the second type, the total weight is \(a+b\). The generating function for pairs of choices is:

\[
\begin{aligned}
A(x)B(x)
&=\left(\sum_{a\geq0}a_ax^a\right)
  \left(\sum_{b\geq0}b_bx^b\right)\\
&=\sum_{n\geq0}
  \left(\sum_{a=0}^{n}a_a b_{n-a}\right)x^n.
\end{aligned}
\]

Therefore the coefficient of \(x^n\) is the total number of ways to split weight \(n\) into contributions from the two types. This is precisely the convolution of the two coefficient sequences.

With multiple types, multiplication is applied repeatedly. Each product chooses one term from each factor, and the exponent of the product equals the sum of weights of the choices. Therefore, the coefficient of \(x^N\) counts all selection combinations whose sum equals \(N\).

## 3. Unlimited, bounded, and at-most-once selection

The generating function factor depends on the selection rule of each type.

### Unlimited number of selections

If a type has weight \(w\) and can be chosen \(0,1,2,\ldots\) times, the factor is:

\[
1+x^w+x^{2w}+\cdots=\frac{1}{1-x^w}.
\]

This is the unlimited repetition selection model.

### At most \(c\) selections

If the chosen quantity of that type does not exceed \(c\), the factor becomes a finite polynomial:

\[
1+x^w+x^{2w}+\cdots+x^{cw}
=\frac{1-x^{(c+1)w}}{1-x^w}.
\]

### Only chosen or not chosen

This is the \(c=1\) case, with factor:

\[
1+x^w.
\]

If there are \(q\) distinct objects, all of weight \(w\), and each object can be chosen at most once, the factor is:

\[
(1+x^w)^q.
\]

The coefficient \(\binom{q}{j}\) of \(x^{jw}\) records that there are \(\binom{q}{j}\) ways to choose \(j\) distinct objects among those \(q\) objects.

### General formula with individual limits

If type \(i\) can be chosen from 0 to \(c_i\) times, the generating function is:

\[
\boxed{
G(x)=\prod_{i=1}^{m}
  \left(1+x^{w_i}+x^{2w_i}+\cdots+x^{c_iw_i}\right)
}.
\]

If type \(i\) has no limit, replace the corresponding factor with \(1/(1-x^{w_i})\). One can combine bounded and unbounded types in the same product.

## 4. Example 1: Making change with unlimited coins

Suppose there are denominations of 1, 2, and 5 units. Coins of the same denomination are considered identical, and we need to count the number of ways to select coins so that the total value equals 10.

The three component generating functions are:

\[
\frac{1}{1-x},\qquad
\frac{1}{1-x^2},\qquad
\frac{1}{1-x^5}.
\]

Overall generating function:

\[
G(x)=\frac{1}{(1-x)(1-x^2)(1-x^5)}.
\]

The number of ways to find is:

\[
[x^{10}]G(x)
=\#\{(a,b,c)\in\mathbb{Z}_{\geq0}:a+2b+5c=10\}.
\]

We can examine the number of 5-unit coins:

- \(c=0\): \(a+2b=10\), having 6 solutions with \(b=0,1,\ldots,5\).
- \(c=1\): \(a+2b=5\), having 3 solutions with \(b=0,1,2\).
- \(c=2\): \(a+2b=0\), having 1 solution.

In total:

\[
[x^{10}]G(x)=6+3+1=\boxed{10}.
\]

The ten ways correspond to the coin count tuples:

| Number of 1-unit coins | Number of 2-unit coins | Number of 5-unit coins |
|---:|---:|---:|
| 10 | 0 | 0 |
| 8 | 1 | 0 |
| 6 | 2 | 0 |
| 4 | 3 | 0 |
| 2 | 4 | 0 |
| 0 | 5 | 0 |
| 5 | 0 | 1 |
| 3 | 1 | 1 |
| 1 | 2 | 1 |
| 0 | 0 | 2 |

We do not multiply by the number of ways to order the coins, because two ways of picking the same quantity of each denomination are considered the same way to make change.

## 5. Example 2: Selection with quantity limits

A warehouse has three types of items. Each red item has weight 2 and at most 2 items are available; blue has weight 3 and at most 1 item; green has weight 1 and at most 3 items. We need to select items with total weight equal to 5.

The generating function of each type is:

\[
\begin{aligned}
R(x)&=1+x^2+x^4,\\
B(x)&=1+x^3,\\
L(x)&=1+x+x^2+x^3.
\end{aligned}
\]

Overall generating function:

\[
G(x)=(1+x^2+x^4)(1+x^3)(1+x+x^2+x^3).
\]

We need to compute \([x^5]G(x)\). There are four ways:

| Red items | Blue items | Green items | Total weight |
|---:|---:|---:|---:|
| 0 | 1 | 2 | 5 |
| 1 | 0 | 3 | 5 |
| 1 | 1 | 0 | 5 |
| 2 | 0 | 1 | 5 |

Therefore:

\[
[x^5]G(x)=\boxed{4}.
\]

This example shows that quantity limits are directly encoded by the last term of each factor.

## 6. Tracking the number of selected items using an auxiliary variable

Sometimes total weight alone is not enough to describe the condition. We also need to know the total number of items selected. Use the variable \(y\) to mark each item selected one more time.

If type \(i\) can be chosen without limit, each selection contributes \(x^{w_i}y\). The generating function of that type is:

\[
1+yx^{w_i}+y^2x^{2w_i}+\cdots
=\frac{1}{1-yx^{w_i}}.
\]

With \(m\) types, we have:

\[
G(x,y)=\prod_{i=1}^{m}\frac{1}{1-yx^{w_i}}.
\]

The coefficient:

\[
[x^N y^K]G(x,y)
\]

counts the number of ways with total weight \(N\) and using exactly \(K\) items.

For example, using weights 1, 2, and 3, we need to select exactly 3 items with total weight 6. The generating function is:

\[
G(x,y)=\frac{1}{(1-yx)(1-yx^2)(1-yx^3)}.
\]

We seek \([x^6y^3]G(x,y)\), equivalent to solving:

\[
\begin{cases}
a+2b+3c=6,\\
a+b+c=3,\\
a,b,c\geq0.
\end{cases}
\]

The two solutions are \((a,b,c)=(0,3,0)\) and \((1,1,1)\). Therefore there are 2 ways.

If the quantity of type \(i\) is bounded by \(c_i\), the corresponding two-variable factor is:

\[
1+yx^{w_i}+y^2x^{2w_i}+\cdots+y^{c_i}x^{c_iw_i}.
\]

Multiple auxiliary variables can be added to track multiple quantities, such as the number of items in each group, total cost, or usage count of a specific resource.

## 7. Modeling multiple constraints with multiple variables

Suppose each selection of type \(i\) consumes \(w_i\) units of the first resource and \(v_i\) units of the second resource. One selection contributes \(x^{w_i}z^{v_i}\). If selected without limit, the factor is:

\[
\frac{1}{1-x^{w_i}z^{v_i}}.
\]

With multiple independent types:

\[
G(x,z)=\prod_{i=1}^{m}
\frac{1}{1-x^{w_i}z^{v_i}}.
\]

The coefficient \([x^N z^M]G(x,z)\) counts the number of ways using exactly \(N\) units of the first resource and \(M\) units of the second resource.

For example, a system can choose tasks with different CPU and memory costs. We use one variable marking CPU and one variable marking memory; the coefficient of the monomial corresponding to the target budget indicates the number of suitable selection configurations. If a task has a limit on run count, replace the geometric series with a finite sum.

## 8. Computing coefficients with dynamic programming

When \(N\) is moderate, we usually do not expand the entire polynomial product. Instead, dynamic programming computes the coefficients directly.

Let *dp[s]* be the number of ways to reach sum \(s\) after considering some types of objects. Initialize *dp[0] = 1*, because there is exactly one way to reach sum 0: choosing nothing.

For a type with weight \(w\), selectable an unlimited number of times, update sums in increasing order:

~~~python
def count_unbounded_choices(weights, target):
    if target < 0 or any(weight <= 0 for weight in weights):
        raise ValueError("Weights must be positive and target non-negative")

    dp = [0] * (target + 1)
    dp[0] = 1

    for weight in weights:
        for total in range(weight, target + 1):
            dp[total] += dp[total - weight]

    return dp[target]


print(count_unbounded_choices([1, 2, 5], 10))  # 10
~~~

The outer loop over *weight* fixes the order in which types are considered. The increasing *total* loop allows using the current type multiple times. This update counts quantity tuples by type, so it does not count different orders of picking coins as new results.

If each type can only be selected at most once, one must iterate sums in decreasing order:

~~~python
def count_single_use_choices(weights, target):
    dp = [0] * (target + 1)
    dp[0] = 1

    for weight in weights:
        for total in range(target, weight - 1, -1):
            dp[total] += dp[total - weight]

    return dp[target]


print(count_single_use_choices([2, 3, 4], 5))  # 1
~~~

When iterating downward, *dp[total - weight]* is still the result before considering the current object, so that object is not reused in the same pass.

With \(m\) types and target \(N\), the unbounded update takes \(O(mN)\) time and \(O(N)\) memory. If there are individual quantity limits, one can loop over the selected quantity within the allowed range, or use dynamic programming optimization techniques suitable for large limits.

## 9. Conditions for the model to be correct

When building a generating function product, the assumptions must be clearly specified:

1. **Weights must match the variable:** the exponent of \(x\) records the exact quantity to be summed, such as currency value or mass.
2. **Choices are combined independently:** each factor describes the selected quantity of one type and the product combines one choice from each type.
3. **Whether order is distinguished:** the product of factors by type usually counts quantity tuples, not the order in which choices are made.
4. **Quantity limits must be reflected:** use geometric series for unlimited counts and finite polynomials for bounded counts.
5. **Positive weights so coefficients are finite:** in the basic model, \(w_i\) are positive integers. Then, for a target sum \(N\), only finitely many quantity tuples can achieve that sum. If a choice of weight 0 is allowed and can repeat infinitely, coefficients can become infinite; the number of repetitions must be bounded or modeled separately.

If two different types have the same weight, they still need two separate factors when the nature of the types is distinguished. For example, two different item types both having weight 2 will produce:

\[
\frac{1}{1-x^2}\cdot\frac{1}{1-x^2}
=\frac{1}{(1-x^2)^2},
\]

rather than just one factor \(1/(1-x^2)\). Conversely, if they are truly the same indistinguishable type, use only one factor.

## 10. Common mistakes

- **Using \(1/(1-x^w)\) for an item that can only be chosen once:** this case must use \(1+x^w\).
- **Ignoring quantity limits:** a maximum limit of \(c\) times requires a factor with \(c+1\) terms.
- **Confusing selection order with quantity:** the product of generating functions by type counts the quantity of each type. If the order of the sequence is counted as part of the result, a different structure must be used to model it.
- **Merging types just because they have the same weight:** two different types can still be two independent choices.
- **Misreading coefficients:** \([x^N]G(x)\) is the coefficient of \(x^N\), not the value \(G(N)\).
- **Wrong dynamic programming initialization:** *dp[0] = 1* is required; positive sums initially have 0 ways.
- **Choosing the wrong update direction:** iterate upward for unlimited choices; iterate downward for each item usable only once.

## 11. Self-check exercises

**Exercise 1.** There are denominations 1 and 3, with unlimited coins. How many ways are there to form sum 7?

**Answer:** The generating function is:

\[
G(x)=\frac{1}{(1-x)(1-x^3)}.
\]

We need to solve \(a+3b=7\), with \(a,b\geq0\). Values \(b=0,1,2\) give 3 solutions, so \([x^7]G(x)=3\).

**Exercise 2.** There are 2 items of type A, each of weight 2, and 1 item of type B of weight 3. Each item can only be chosen once. How many ways are there to select a total weight of 4?

**Answer:** The generating function is:

\[
G(x)=(1+x^2)^2(1+x^3).
\]

The coefficient of \(x^4\) is 1, corresponding to choosing both A items.

**Exercise 3.** There are two unlimited choice types, with weights 2 and 4 respectively. How many ways are there to reach sum 8?

**Answer:**

\[
G(x)=\frac{1}{(1-x^2)(1-x^4)}.
\]

We need to solve \(2a+4b=8\), equivalent to \(a+2b=4\). There are 3 non-negative solutions, so the number of ways is 3.

**Exercise 4.** Using weights 1, 2, and 3, how many ways are there to select exactly 2 items so that the total weight equals 4?

**Answer:** Using variable \(y\):

\[
G(x,y)=\frac{1}{(1-yx)(1-yx^2)(1-yx^3)}.
\]

We need \([x^4y^2]G(x,y)\). The weight pairs are \(1+3\) and \(2+2\), so there are 2 ways.

**Exercise 5.** An item type has weight 3 and can be selected at most 2 times. Write the generating function describing the selection of that type.

**Answer:**

\[
1+x^3+x^6.
\]

When solving selection-with-repetition problems, convert each type into a factor fully describing the selectable quantities, multiply independent factors, and take the coefficient corresponding to the target. This approach turns combinatorial counting requirements into calculations on generating functions.
