# Open and closed intervals, absolute value, and distance

In mathematics for computer science, we often need to describe what range a value lies in, measure the deviation between two values, or determine whether a result is sufficiently close to a target. Open and closed intervals represent value ranges; absolute value represents the magnitude of a signed number; distance measures the separation between two points. These are fundamental tools when modeling numerical data, checking conditions, analyzing errors, and designing algorithms.

This lesson belongs to the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, where learners build mathematical language to model problems, reason about correctness, and analyze algorithms. We focus on real numbers on the number line, then connect them to data domains and programs.

## 1. The number line and value ranges

The set of real numbers is denoted \(\mathbb{R}\). Each real number corresponds to a point on the number line. For two real numbers \(a\) and \(b\), if \(a < b\), the point representing \(a\) lies to the left of the point representing \(b\).

A value range (or interval) is a set of numbers satisfying one or more conditions. For example:

- \(x \ge 0\) describes all non-negative real numbers.
- \(2 < x < 5\) describes the real numbers strictly between 2 and 5, excluding both endpoints.
- \(2 \le x \le 5\) describes the real numbers from 2 to 5, including both endpoints.

Open and closed intervals are concise, intuitive notation for such ranges. They are especially useful when describing input bounds, search ranges, acceptance thresholds, and result ranges.

## 2. Open intervals, closed intervals, and endpoint notation

In this lesson, we use **open interval** for a range that excludes both endpoints and **closed interval** for a range that includes both endpoints. Parentheses indicate an excluded endpoint; square brackets indicate an included endpoint.

| Notation | Equivalent condition | Meaning |
|---|---|---|
| \((a,b)\) | \(a < x < b\) | Open interval, excluding \(a\) and \(b\) |
| \([a,b]\) | \(a \le x \le b\) | Closed interval, including both \(a\) and \(b\) |
| \([a,b)\) | \(a \le x < b\) | Half-open interval, including \(a\), excluding \(b\) |
| \((a,b]\) | \(a < x \le b\) | Half-open interval, excluding \(a\), including \(b\) |

For example, with \(a=2\), \(b=5\):

- \(x \in (2,5)\) means \(2 < x < 5\). The two values 2 and 5 do not belong to the range.
- \(x \in [2,5]\) means \(2 \le x \le 5\). Both 2 and 5 belong to the range.
- \(x \in [2,5)\) means 2 is accepted, while 5 is excluded.

We can visualize the two types of endpoints as follows:

~~~text
Khoảng mở (a, b):
       o----------------o
       a                b

Đoạn đóng [a, b]:
       ●----------------●
       a                b

Nửa khoảng [a, b):
       ●----------------o
       a                b
~~~

In the figure, an open circle represents an endpoint not belonging to the interval; a solid dot represents an endpoint belonging to the interval.

### 2.1. Unbounded intervals

An interval can extend infinitely in one direction or both directions:

| Notation | Condition | Description |
|---|---|---|
| \((-\infty,a)\) | \(x < a\) | All numbers less than \(a\) |
| \((-\infty,a]\) | \(x \le a\) | All numbers no greater than \(a\) |
| \((a,+\infty)\) | \(x > a\) | All numbers greater than \(a\) |
| \([a,+\infty)\) | \(x \ge a\) | All numbers no less than \(a\) |
| \((-\infty,+\infty)\) | \(x \in \mathbb{R}\) | The entire real number line |

Infinity is not a real number and therefore cannot be an included endpoint. Thus, notation with \(-\infty\) or \(+\infty\) always uses a parenthesis on the infinity side, such as \([a,+\infty)\).

### 2.2. Special cases

If the two endpoints are equal:

- \([a,a]\) contains only one element, \(a\), namely \(\{a\}\).
- \((a,a)\), \([a,a)\), and \((a,a]\) are all the empty set.
- If the lower bound is greater than the upper bound, such as \([5,2]\), the interval is also the empty set under standard convention.

These cases are important when handling boundary data. An algorithm may narrow a search range down to a single point or make the range empty; those two states carry different meanings.

## 3. Representing ranges using inequalities and sets

Interval notation can be converted back and forth with inequalities. For example:

\[
x \in [3,8) \iff 3 \le x < 8
\]

One can also write the range in set-builder notation:

\[
[3,8) = \{x \in \mathbb{R} \mid 3 \le x < 8\}
\]

This notation makes two components clear: the underlying domain is \(\mathbb{R}\), and the filtering condition is \(3 \le x < 8\).

When combining multiple conditions, we often use intersection and union:

- **Intersection** \(A \cap B\): elements belonging simultaneously to both \(A\) and \(B\).
- **Union** \(A \cup B\): elements belonging to \(A\), to \(B\), or to both.

For example, let \(A=[1,6]\) and \(B=(4,9)\):

\[
A \cap B = (4,6]
\]

because the shared values must be greater than 4 and not exceed 6. Meanwhile:

\[
A \cup B = [1,9)
\]

because the two ranges overlap and their union extends from 1 up to before 9.

If a condition allows two disjoint ranges, the result can be the union of two intervals. For instance:

\[
x \le -2 \quad \text{or} \quad x \ge 3
\]

is represented by:

\[
(-\infty,-2] \cup [3,+\infty)
\]

Set notation helps prevent confusion between “and” and “or”, especially when a condition has multiple branches.

## 4. Absolute value: sign-independent magnitude

For a real number \(x\), the absolute value of \(x\), denoted \(|x|\), is the distance from \(x\) to 0 on the number line:

\[
|x| =
\begin{cases}
x, & x \ge 0,\\
-x, & x < 0.
\end{cases}
\]

Therefore:

- \(|7|=7\).
- \(|-7|=7\).
- \(|0|=0\).

Absolute value is always non-negative. It retains the magnitude and discards the sign of the number. For example, balances \(-4\) and \(4\) have the same absolute value because they are the same distance from 0.

### 4.1. Basic properties

For \(x,y \in \mathbb{R}\), we have:

1. **Non-negativity:** \(|x| \ge 0\).
2. **Zero if and only if:** \(|x|=0 \iff x=0\).
3. **Symmetry:** \(|-x|=|x|\).
4. **Product:** \(|xy|=|x||y|\).
5. **Quotient:** if \(y \ne 0\), \(\left|\frac{x}{y}\right|=\frac{|x|}{|y|}\).
6. **Triangle inequality:** \(|x+y| \le |x|+|y|\).

The triangle inequality states that the magnitude of a sum does not exceed the sum of the magnitudes of the individual numbers. For example, \(|5+(-8)|=3\), while \(|5|+|-8|=13\), so \(3 \le 13\).

A note on notation: \(|x|\) usually denotes absolute value when \(x\) is a number; \(|A|\) sometimes denotes the number of elements of a finite set \(A\). One must rely on object type and context to read the symbol correctly.

### 4.2. Solving inequalities with absolute value

Suppose \(r \ge 0\). From the geometric definition of absolute value, we have:

\[
|x| < r \iff -r < x < r
\]

\[
|x| \le r \iff -r \le x \le r
\]

\[
|x| > r \iff x < -r \text{ or } x > r
\]

\[
|x| \ge r \iff x \le -r \text{ or } x \ge r
\]

Example:

\[
|x-4| \le 2
\]

is equivalent to:

\[
-2 \le x-4 \le 2
\]

Add 4 to all three parts:

\[
2 \le x \le 6
\]

Thus the solution is \(x \in [2,6]\).

If the sign is changed to \(|x-4|<2\), the two endpoints are excluded and the solution is \(x \in (2,6)\).

The condition \(r \ge 0\) requires attention. If \(r<0\), the inequalities \(|x|<r\) and \(|x|\le r\) have no solution because absolute value is non-negative. For \(|x|>r\) with \(r<0\), every real number satisfies it.

## 5. Distance on the number line

The distance between two points \(a\) and \(b\) on the number line is:

\[
d(a,b)=|a-b|=|b-a|
\]

Distance is always non-negative and does not depend on the order of subtraction. For example, the distance between \(-3\) and \(5\) is:

\[
d(-3,5)=|-3-5|=|-8|=8
\]

We can also compute \(d(-3,5)=|5-(-3)|=8\). The signed difference indicates direction of movement; the absolute value indicates path length.

### 5.1. Distance to a fixed point

The condition “\(x\) is within \(r\) of \(a\)” is written:

\[
|x-a| \le r
\]

with \(r \ge 0\). Converting to an interval:

\[
a-r \le x \le a+r
\]

or:

\[
x \in [a-r,a+r]
\]

If the requirement is “less than \(r\) away from \(a\)”, then:

\[
|x-a|<r \iff x \in (a-r,a+r)
\]

For example, a sensor has a target value of 100 and an allowed deviation of at most 3 units. A measured value \(x\) is accepted when:

\[
|x-100|\le 3
\]

which means:

\[
x \in [97,103]
\]

Interval notation shows the entire valid range directly.

### 5.2. Properties of distance

Distance on the number line satisfies the properties:

- **Non-negativity:** \(d(a,b)\ge 0\).
- **Identity of indiscernibles:** \(d(a,b)=0\) if and only if \(a=b\).
- **Symmetry:** \(d(a,b)=d(b,a)\).
- **Triangle inequality:** \(d(a,c)\le d(a,b)+d(b,c)\).

The triangle inequality can be understood as going directly from \(a\) to \(c\) being no longer than going from \(a\) to \(b\) and then from \(b\) to \(c\). On the number line, it corresponds to:

\[
|a-c| \le |a-b|+|b-c|
\]

This property is useful when proving error bounds, bounding deviations, and analyzing distance-based algorithms.

## 6. Distance in higher-dimensional spaces

In computer science, data can be a single number, a coordinate pair, or a multi-dimensional vector. Absolute value measures distance in one dimension; for vectors, different distance measures can be used.

Given two points \(p=(x_1,y_1)\) and \(q=(x_2,y_2)\) on the plane:

- **Euclidean distance** is the length of the line segment connecting the two points:

\[
d_2(p,q)=\sqrt{(x_1-x_2)^2+(y_1-y_2)^2}
\]

- **Manhattan distance** is the sum of the magnitudes of differences along each axis:

\[
d_1(p,q)=|x_1-x_2|+|y_1-y_2|
\]

For example, from \(p=(1,2)\) to \(q=(4,6)\):

\[
d_2(p,q)=\sqrt{3^2+4^2}=5
\]

\[
d_1(p,q)=|3|+|4|=7
\]

The two results differ because they measure in two different ways. Euclidean distance corresponds to the straight line connecting two points; Manhattan distance corresponds to the total travel distance parallel to the axes. Choosing a distance metric must be based on the meaning of the data and the problem.

## 7. Applications in computer science

### 7.1. Checking thresholds and input domains

A system may specify valid temperatures in \([18,30]\), scores in \([0,10]\), or timeout durations in \([0,500]\) milliseconds. Interval conditions help validate data before processing:

~~~text
if lower <= value and value <= upper:
    accept(value)
else:
    reject(value)
~~~

It must be specified clearly whether the two endpoints are accepted. Confusing a closed interval with an open interval can make a program behave incorrectly right at boundary values.

### 7.2. Search ranges and indices

In some algorithms, the candidate range is represented by two bounds. For example, binary search can maintain the index interval currently under consideration. After each step, the algorithm discards part of the range and keeps the part that may contain the answer.

In implementations, many APIs use a half-open interval \([l,r)\): index \(l\) is included, while \(r\) is an exclusive bound. Then the number of elements in the range is \(r-l\), and the range is empty when \(l=r\). This representation makes length calculation and range splitting convenient, though the exact convention depends on the algorithm or API. One must not assume every language or function uses the same convention.

### 7.3. Tolerance and numerical error

In numerical computation, a result may deviate from its theoretical value due to rounding or finite number representation. Instead of always checking whether two real numbers are strictly equal, a program can check the deviation:

\[
|x-y|\le \varepsilon
\]

where \(\varepsilon \ge 0\) is an absolute tolerance chosen according to the problem's requirements. For example, if \(\varepsilon=0.001\), two results are considered close enough when their difference does not exceed one thousandth.

For data spanning very different scales, absolute tolerance may be unsuitable. Relative error is usually defined, when the reference value \(y\ne 0\), as:

\[
\frac{|x-y|}{|y|}
\]

A common combined rule is:

\[
|x-y|\le \varepsilon_{\text{abs}}+
\varepsilon_{\text{rel}}|y|
\]

where \(\varepsilon_{\text{abs}}\) controls deviation near 0, while \(\varepsilon_{\text{rel}}\) controls deviation relative to the scale of the reference value. The two thresholds must be chosen based on required precision and units of measurement; there is no single tolerance valid for all problems.

### 7.4. Describing error and bounding results

If a measurement is reported as \(m\) with maximum error \(e\), the true value is assumed to lie in:

\[
[m-e,m+e]
\]

For instance, measuring 12.4 seconds with a maximum error of 0.2 seconds means the value lies in \([12.2,12.6]\) seconds under the given error model. This interval represents what we know about the result; it does not assert that all values inside are equally likely.

Intervals can also help propagate bounds through calculations. If \(x \in [1.9,2.1]\) and \(y \in [3.9,4.1]\), then:

\[
x+y \in [1.9+3.9,2.1+4.1]=[5.8,6.2]
\]

This is a way to compute safe bounds for a sum when only the ranges of the two inputs are known. For multiplication or complex expressions, signs and appropriate endpoints must be considered; one cannot always multiply lower bound by lower bound and upper bound by upper bound if the intervals can contain negative numbers.

## 8. Common confusions

1. **Confusing open and closed endpoints:** \((a,b)\) excludes \(a,b\), whereas \([a,b]\) includes both. Convert notation into inequalities to verify.
2. **Using square brackets with infinity:** infinity is not a real number and cannot be included as an endpoint.
3. **Forgetting the non-negative radius condition:** the rules converting \(|x-a|\le r\) into an interval assume \(r\ge0\).
4. **Confusing signed difference with distance:** \(a-b\) can be negative; \(|a-b|\) is always non-negative.
5. **Assuming every interval contains infinitely many real numbers in programming:** a real range like \([1,2]\) has infinitely many real numbers, whereas an integer index range from 1 to 2 has only two elements. One must state whether the domain under consideration is real numbers or integers.
6. **Assuming every API uses the same bound convention:** some APIs include both ends, while others include the left end and exclude the right end. Read the contract of the operation being used.
7. **Choosing tolerances arbitrarily:** comparison thresholds must match the units, scale, and precision required by the application.

## 9. Procedure for solving problems with intervals and distance

When a requirement involves bounds or deviations, one can follow this sequence:

1. Identify the underlying domain: real numbers, integers, array indices, or coordinates.
2. Identify the lower bound, upper bound, and whether each endpoint is included.
3. Write the condition using inequalities before converting to interval notation.
4. If the requirement refers to deviation around a target value, express it using absolute value.
5. Convert absolute-value inequalities into an interval or union of intervals.
6. Check boundary cases, empty ranges, and single-element ranges.
7. When applying in a program, confirm indexing conventions, units, and tolerance.

Combined example: a service accepts only response times \(t\) from 80 to 200 milliseconds, inclusive of both bounds. The valid range is:

\[
t \in [80,200]
\]

If the service wants the response time to be within 30 milliseconds of a target of 140 milliseconds, the condition is:

\[
|t-140|\le30
\]

Solving gives:

\[
110\le t\le170
\]

If both conditions must hold simultaneously, the final range is the intersection:

\[
[80,200]\cap[110,170]=[110,170]
\]

Writing each condition separately and then taking their intersection makes requirements clear and easy to verify.

## Conclusion

Open and closed intervals describe value ranges along with endpoint inclusion rules. Absolute value measures the magnitude of a number independently of sign, while distance measures the separation between two points. These concepts connect directly to inequalities, sets, and geometry on the number line.

In computer science, they are used to specify input domains, manage algorithm bounds, measure deviations, check tolerances, and describe error. Reading notation accurately, specifying the underlying domain clearly, and handling endpoints precisely are essential for turning an arithmetic requirement into a reliable program.
