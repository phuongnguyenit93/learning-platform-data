# Distributing distinguishable objects into distinguishable bins

## 1. Problem model

In many counting problems, we need to distribute a set of objects into a set of bins. Two factors that determine how to count are:

- **Distinguishable objects:** we can tell each object apart. For example, five books with different codes are five distinguishable objects.
- **Distinguishable bins:** we can tell each bin apart. For example, numbered locker compartments or named groups are distinguishable bins.

Suppose there are \(n\) distinguishable objects and \(k\) distinguishable bins. Each object is placed into exactly one bin. If there are no other conditions, a bin may receive multiple objects or no objects at all.

We can model a distribution as a function

\[
f:A\to B,
\]

where \(A\) is the set of \(n\) objects, and \(B\) is the set of \(k\) bins. For each object \(a\in A\), the value \(f(a)\) indicates the bin containing that object.

The function representation turns the distribution problem into the problem of counting the number of functions satisfying the given conditions.

## 2. No restriction on the number of objects in each bin

Each object has \(k\) independent choices: it can be placed into any of the \(k\) bins. By the product rule, the number of ways to distribute is

\[
\boxed{k^n}.
\]

The “independent” condition here means that choosing a bin for one object does not change the choices for other objects. The formula already counts arrangements that have empty bins.

**Example.** There are 4 distinguishable students and 3 distinguishable project groups. Each student joins exactly one group, and a group may have no students or multiple students. Each student has 3 choices, so the number of ways to divide them is

\[
3^4=81.
\]

There is no need to divide further by \(3!\), because the three groups are already distinguished by name. Swapping students between two differently named groups produces a different distribution.

## 3. Each bin must receive at least one object

If every bin must contain an object, we need to count **surjective** functions from the set of objects to the set of bins. This condition requires \(n\ge k\); if \(n<k\), it is impossible to fill all the bins.

Counting directly with \(k^n\) includes distributions with empty bins. We exclude those cases using the inclusion-exclusion principle.

Initially there are \(k^n\) distributions. With one designated empty bin, each object only has \(k-1\) choices left, so there are \((k-1)^n\) ways. There are \(k\) ways to choose the empty bin, so we subtract \(\binom{k}{1}(k-1)^n\). However, distributions with two or more empty bins have been subtracted multiple times; we add back the intersections of each pair of empty bins, and continue alternating subtraction and addition.

The result is the number of ways for all \(k\) bins to be non-empty:

\[
\boxed{\sum_{j=0}^{k}(-1)^j\binom{k}{j}(k-j)^n}.
\]

This expression is also equal to \(k!S(n,k)\), where \(S(n,k)\) is the Stirling number of the second kind, that is, the number of ways to partition \(n\) distinguishable objects into \(k\) non-empty groups without distinguishing the order of the groups. Multiplying by \(k!\) assigns those \(k\) groups to the \(k\) distinguishable bins.

**Example.** There are 5 distinguishable books to be placed on 3 distinguishable shelves. Each shelf must have at least one book. The number of ways is

\[
\begin{aligned}
3^5-\binom31 2^5+\binom32 1^5
&=243-96+3\\
&=150.
\end{aligned}
\]

Therefore, there are 150 ways to distribute them. We can also calculate it as \(3!S(5,3)=6\cdot25=150\).

## 4. An exact number of bins are used

Sometimes a problem requires that exactly \(r\) out of \(k\) bins receive objects; the remaining bins must be empty. We perform two steps:

1. Choose the \(r\) bins to be used: there are \(\binom{k}{r}\) ways.
2. Distribute the \(n\) objects into the \(r\) chosen bins so that no bin is empty.

Applying the inclusion-exclusion principle to the \(r\) chosen bins, the number of ways in the second step is

\[
\sum_{j=0}^{r}(-1)^j\binom{r}{j}(r-j)^n.
\]

Therefore, for \(n\ge1\) and \(1\le r\le\min(n,k)\), the number of ways to have exactly \(r\) non-empty bins is

\[
\boxed{\binom{k}{r}\sum_{j=0}^{r}(-1)^j\binom{r}{j}(r-j)^n}
\]

or equivalently

\[
\boxed{\binom{k}{r}\,r!S(n,r)}.
\]

If \(r>n\), there are not enough objects to fill \(r\) bins; if \(r>k\), there are not enough bins. In both cases, the number of ways is 0. If \(n>0\) and \(r=0\), the number of ways is also 0.

**Follow-up example.** Still with 5 distinguishable books and 3 distinguishable shelves. If it is required that exactly 2 shelves have books, we choose 2 shelves out of the 3 shelves, then distribute the books so that both chosen shelves have books:

\[
\begin{aligned}
\binom32(2^5-\binom21 1^5)
&=3(32-2)\\
&=90.
\end{aligned}
\]

Thus there are 90 ways. The two chosen shelves are distinguishable by their labels, so swapping the roles between the two shelves produces a different distribution.

## 5. Some common distribution conditions

Additional conditions can change the formula. Translate each condition into a precise description before applying counting rules.

| Condition | Number of ways |
|---|---:|
| Each object goes into any bin; bins may be empty | \(k^n\) |
| Each bin has at least one object | \(k!S(n,k)\), when \(n\ge k\) |
| Exactly \(r\) non-empty bins | \(\binom{k}{r}r!S(n,r)\) |
| Each bin receives exactly one object, with \(n=k\) | \(k!\) |
| Each bin receives at most one object, with \(n\le k\) | \(\dfrac{k!}{(k-n)!}\) |

**Example: each bin receives at most one object.** There are 3 distinguishable gifts and 5 distinguishable recipients. Each person receives at most one gift. We sequentially choose a recipient for each gift: the first gift has 5 choices, the second gift has 4 choices left, and the third gift has 3 choices left. The number of ways is

\[
5\cdot4\cdot3=\frac{5!}{(5-3)!}=60.
\]

If there are 6 gifts and only 5 recipients, the condition that each person receives at most one gift leaves the problem with no valid distribution.

**Example: each bin receives exactly \(q\) objects.** If there are \(n=kq\) distinguishable objects and \(k\) distinguishable bins, each bin must receive exactly \(q\) objects. We choose \(q\) objects for the first bin, \(q\) objects from the remaining ones for the second bin, and continue. The simplified formula is

\[
\boxed{\frac{n!}{(q!)^k}}.
\]

If \(n\) is not divisible by \(k\) when every bin must receive the same quantity, no distribution satisfying that condition exists.

## 6. Procedure for choosing a formula

When encountering a problem of distributing distinguishable objects into distinguishable bins, you can follow these steps in order:

1. Determine whether the objects are distinguishable and whether the bins are distinguishable.
2. Determine whether each object is placed into exactly one bin or may remain undistributed.
3. Check whether bins are allowed to be empty. If not, consider counting surjective functions using the inclusion-exclusion principle.
4. If the problem requires that only exactly \(r\) bins be used, choose the \(r\) bins first and then distribute into those bins so that every bin has at least one object.
5. Check constraints such as at most one object, exactly \(q\) objects, or the capacity of each bin. These constraints may require sequential application of the product rule, multinomial coefficients, or other counting methods.
6. Check boundary conditions: whether there are enough objects to fill the required number of bins.

A useful sanity check is to ask: if we swap the labels of two bins, is the result considered a new distribution? For distinguishable bins, the answer is yes. Therefore, do not arbitrarily divide the result by \(k!\).

## 7. Distinguishing between distinguishable and indistinguishable bins

Suppose there are 3 distinguishable objects and 2 bins. If the two bins are labeled A and B, each object has 2 choices, so there are \(2^3=8\) distributions when bins are allowed to be empty.

If the two bins are indistinguishable, swapping all objects between the two bins does not produce a new distribution. In that case, the counting changes and \(2^3\) cannot be used directly. For \(n\) distinguishable objects partitioned into exactly \(k\) non-empty unordered groups, the number of ways is \(S(n,k)\).

This distinction is very important: the formulas \(k^n\), \(k!S(n,k)\), and \(S(n,k)\) respectively describe models with different conditions.

## 8. Self-check exercises

**Problem 1.** There are 6 distinguishable students assigned to 4 distinguishable teams. Each student belongs to exactly one team, and a team may be empty. How many ways are there to assign the teams?

*Hint:* Each student has 4 independent choices.

**Problem 2.** There are 4 distinguishable gifts to be distributed to 3 distinguishable people, and each person must receive at least one gift. How many ways are there?

*Hint:* Count the number of surjective functions from the set of 4 gifts to the set of 3 people using the inclusion-exclusion principle.

**Problem 3.** There are 5 distinguishable objects and 4 distinguishable bins. How many ways are there for exactly 2 bins to be non-empty?

*Hint:* Choose 2 bins out of 4 bins, then count the surjective distributions into the two chosen bins.

**Check answers:**

- Problem 1: \(4^6=4096\).
- Problem 2: \(3^4-\binom31 2^4+\binom32 1^4=36\).
- Problem 3: \(\binom42(2^5-2)=180\).

The core point of this problem type is identifying the right model: each object chooses a bin, whether the bins are labeled or not, and whether bins may be empty or must satisfy capacity constraints. Once the model is clear, the product rule for the unrestricted case and the inclusion-exclusion principle for the case requiring non-empty bins will lead to the appropriate formula.
