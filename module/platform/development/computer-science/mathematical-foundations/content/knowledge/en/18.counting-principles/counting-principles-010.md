# Stars and bars for non-negative integer solutions

## 1. Problem to solve

In many computer science problems, we need to count the number of ways to distribute an integer amount of resources into groups. For example, how many ways are there to divide $n$ identical candies among $k$ people, if each person can receive 0 or more candies? One way to model this is to find the number of tuples of non-negative integers

\[
x_1+x_2+\cdots+x_k=n,\qquad x_i\ge 0.
\]

Here, $x_i$ denotes the number of items assigned to the $i$-th group. The groups are distinguishable (the first person is different from the second person), while the distributed items are identical. The **stars and bars** method turns this solution-counting problem into the problem of choosing the positions of separators.

For $n\ge 0$ and $k\ge 1$, the number of non-negative integer solutions to the equation above is

\[
\boxed{\binom{n+k-1}{k-1}}.
\]

## 2. Representing solutions with stars and bars

We use:

- $n$ stars `*`, each representing one unit being distributed.
- $k-1$ bars `|`, used to divide the sequence of stars into $k$ ordered segments.

The number of stars before the first bar is $x_1$; the number of stars between the first and second bars is $x_2$; continuing in this way, the number of stars after the last bar is $x_k$.

For example, with $k=4$, the sequence

```text
**||*****|***
```

represents the solution

\[
(x_1,x_2,x_3,x_4)=(2,0,5,3),
\]

because there are 2 stars in the first segment, 0 stars in the second segment, 5 stars in the third segment, and 3 stars in the last segment. Two adjacent bars represent a group receiving 0 items. A bar at the beginning or end of the sequence is also valid, corresponding to the first or last group receiving 0 items.

Each solution $(x_1,\ldots,x_k)$ uniquely determines a sequence of stars and bars according to the rule above. Conversely, each sequence with exactly $n$ stars and $k-1$ bars uniquely determines a solution: simply count the number of stars in each segment. Since the two transformations are inverses of each other, this is a one-to-one correspondence between the solutions and the arrangements of stars and bars.

## 3. Deriving the formula

A sequence representing a solution has a total of

\[
n+(k-1)=n+k-1
\]

positions. To form a sequence, we only need to choose $k-1$ positions for the bars; the remaining positions are automatically stars. Therefore, the number of sequences is

\[
\binom{n+k-1}{k-1}.
\]

We can also choose positions for the $n$ stars, so an equivalent formula is

\[
\binom{n+k-1}{n}.
\]

The two expressions are equal because $\binom{m}{r}=\binom{m}{m-r}$. Choosing bar positions is often convenient when the number of groups $k$ is small; choosing star positions can be convenient when $n$ is small.

## 4. Basic examples

### Example 1: Dividing identical candies

There are 7 identical candies and 3 people. Each person can receive any non-negative integer number of candies. Let $x_i$ be the number of candies the $i$-th person receives. We need to count the solutions of

\[
x_1+x_2+x_3=7,\qquad x_1,x_2,x_3\ge 0.
\]

There are 7 stars and 2 bars, which is 9 positions. Choose 2 positions for the bars:

\[
\binom{7+3-1}{3-1}=\binom{9}{2}=36.
\]

Thus there are 36 ways to distribute them.

### Example 2: Distributing resources with minimum levels

A system needs to distribute 12 identical units of a resource to 5 machines. Each machine must receive at least 2 units. Let $x_i\ge 2$ be the amount of resource the $i$-th machine receives. Set

\[
y_i=x_i-2\ge 0.
\]

Then

\[
y_1+y_2+y_3+y_4+y_5=12-5\cdot2=2.
\]

The number of ways to distribute is

\[
\binom{2+5-1}{5-1}=\binom{6}{4}=15.
\]

The change of variables eliminated the minimum levels; the remaining part is distributed freely using the stars and bars formula.

## 5. Common variants

### 5.1. Positive integer solutions

If every variable is required to be positive,

\[
x_1+x_2+\cdots+x_k=n,\qquad x_i\ge 1,
\]

we set $y_i=x_i-1\ge 0$. Then

\[
y_1+y_2+\cdots+y_k=n-k.
\]

If $n\ge k$, the number of positive integer solutions is

\[
\boxed{\binom{n-1}{k-1}}.
\]

If $n<k$, it is impossible to allocate at least one unit to each variable, so the number of solutions is 0.

For example, the number of positive integer solutions of $x_1+x_2+x_3+x_4=10$ is

\[
\binom{10-1}{4-1}=\binom{9}{3}=84.
\]

### 5.2. Variables with different lower bounds

Consider

\[
x_1+x_2+\cdots+x_k=n,\qquad x_i\ge a_i,
\]

where $a_i$ are non-negative integers. Setting $y_i=x_i-a_i\ge 0$, we obtain

\[
y_1+y_2+\cdots+y_k=n-\sum_{i=1}^{k}a_i.
\]

Set $N=n-\sum_i a_i$. If $N\ge 0$, the number of solutions is

\[
\boxed{\binom{N+k-1}{k-1}}.
\]

If $N<0$, the number of solutions is 0 because the sum of the minimum levels already exceeds $n$.

For example, with $x_1+x_2+x_3=8$, $x_1\ge2$, $x_2\ge1$, $x_3\ge0$, we have $8-2-1=5$ free units left. The number of solutions is

\[
\binom{5+3-1}{3-1}=\binom{7}{2}=21.
\]

### 5.3. Sum not exceeding a bound

Consider the number of non-negative integer solutions of the inequality

\[
x_1+x_2+\cdots+x_k\le n.
\]

We add a slack variable $x_{k+1}\ge0$ to turn the inequality into an equation:

\[
x_1+x_2+\cdots+x_k+x_{k+1}=n,
\]

where $x_{k+1}=n-(x_1+\cdots+x_k)$ is the remainder. Each solution of the inequality determines a unique value $x_{k+1}$, so the required number of solutions is

\[
\boxed{\binom{n+k}{k}}.
\]

### 5.4. Both lower and upper bounds

Lower bounds can be handled by a change of variables. Upper bounds usually require adding the inclusion-exclusion principle, because the basic stars and bars formula allows a variable to take arbitrarily large values.

For example, count the solutions of

\[
x_1+x_2+x_3=7,\qquad 0\le x_i\le3.
\]

If we ignore the upper bounds, there are

\[
\binom{7+3-1}{3-1}=\binom{9}{2}=36
\]

solutions. For each variable $x_i$, the number of solutions violating the condition $x_i\le3$ is the number of solutions with $x_i\ge4$. Set $z_i=x_i-4\ge0$; the equation has a remaining sum of 3, so there are

\[
\binom{3+3-1}{3-1}=\binom{5}{2}=10
\]

violating solutions for each variable. There are 3 variables, so we subtract $3\cdot10$. It is impossible for two variables to both be at least 4 because the sum would then be at least 8, which is greater than 7. Therefore, there is no intersection of two violating conditions to add back. The result is

\[
36-3\cdot10=6.
\]

These six solutions are the permutations of $(3,3,1)$ and $(3,2,2)$.

In general form, with upper bounds $x_i\le u_i$, we consider the violating conditions $x_i\ge u_i+1$. For each index set $S\subseteq\{1,\ldots,k\}$, set $x'_i=x_i-(u_i+1)$ for $i\in S$. The number of solutions simultaneously violating the bounds in $S$ is

\[
\binom{n-\sum_{i\in S}(u_i+1)+k-1}{k-1},
\]

if the top part remains non-negative; if it is less than 0, the number of solutions is 0. Summing these numbers with sign $(-1)^{|S|}$ over all sets $S$ removes exactly the solutions violating at least one upper bound. This is how inclusion-exclusion is applied in combination with stars and bars.

## 6. When can this method be used?

Before applying the formula, check the model of the problem:

1. **The distributed units are identical.** Two ways that differ only in the order of identical units are not considered two different results.
2. **The groups are distinguishable.** The first group and the second group have distinct roles; swapping quantities between two groups generally produces a different solution.
3. **The variables represent integer quantities.** Each $x_i$ is an integer and satisfies non-negativity, positivity, or the given bounds.
4. **Constraints can be reduced to a sum.** The formula applies directly to a sum equal to $n$; an inequality can use an added slack variable, while upper bounds may require inclusion-exclusion.

This method does not directly count ways to distribute distinguishable objects. For example, if each candy has its own label and the recipient is specified for each candy, the problem must also consider choosing a recipient for each object. In that case, a different counting model would be more suitable.

In algorithm analysis, stars and bars helps count resource allocation configurations, tuples of integer parameters, or ways to split a total budget into parts. Recognizing that a problem can be represented by non-negative integer solutions often reduces a long enumeration process into a combinatorial formula that can be computed directly.

## 7. Problem-solving procedure

When encountering a distribution problem, you can follow this sequence:

1. Let $x_i$ be the number of units allocated to the $i$-th group, then write the sum equation.
2. Clearly determine whether each variable can be 0 or must be at least 1; record all lower and upper bounds.
3. Subtract the lower bounds using the change of variables $y_i=x_i-a_i$.
4. If only non-negative variables remain and the sum equals a constant $N$, use $\binom{N+k-1}{k-1}$. If the sum does not exceed $N$, add a slack variable and use $\binom{N+k}{k}$.
5. If upper bounds remain, identify the violating cases and use inclusion-exclusion when needed.
6. Check the feasibility condition before computing: the remaining sum must be non-negative. Finally, cross-check against small cases to catch modeling errors.

## 8. Self-check

**Problem 1.** How many non-negative integer solutions does $a+b+c+d=9$ have?

Applying directly with $n=9$, $k=4$:

\[
\binom{9+4-1}{4-1}=\binom{12}{3}=220.
\]

**Problem 2.** How many positive integer solutions does $p+q+r=11$ have?

Change variables $p'=p-1$, $q'=q-1$, $r'=r-1$. The remaining sum is $11-3=8$, so the number of solutions is

\[
\binom{8+3-1}{3-1}=\binom{10}{2}=45.
\]

**Problem 3.** How many non-negative integer tuples $(x,y,z)$ satisfy $x+y+z\le5$?

Add a slack variable $w=5-x-y-z\ge0$. The number of solutions of $x+y+z+w=5$ is

\[
\binom{5+4-1}{4-1}=\binom{8}{3}=56.
\]

The three examples above respectively test applying the basic formula, changing variables for positive solutions, and adding a slack variable for an inequality. When solving a new problem, the most important step remains modeling the exact meaning of each variable and its accompanying conditions.
