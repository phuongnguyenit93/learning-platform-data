# Natural, integer, rational, real, and complex number sets

In mathematics and computer science, we use number sets to describe different kinds of values. The iteration count of a loop is usually a natural number; a balance or offset can be an integer; a ratio can be a rational number; a continuous quantity is usually modeled with real numbers; and signals and the Fourier transform often use complex numbers.

The number sets are constructed by progressive extensions. Each extension allows us to perform additional operations or describe additional phenomena that the previous set could not accommodate:

\[
\mathbb{N}\subset\mathbb{Z}\subset\mathbb{Q}\subset\mathbb{R}\subset\mathbb{C}.
\]

Understanding each set, membership conditions, and inclusion relations helps us read formulas accurately, choose appropriate data types, and recognize the limits of a computation.

## 1. Set notation and conventions

A set is a well-defined collection of objects. If a number \(x\) belongs to a set \(A\), we write \(x\in A\); if it does not belong, we write \(x\notin A\). The notation \(A\subseteq B\) means every element of \(A\) is an element of \(B\). If \(A\subseteq B\) but \(A\ne B\), we may write \(A\subset B\) to denote strict inclusion.

In this lesson, we adopt the conventions:

- \(\mathbb{N}=\{0,1,2,3,\ldots\}\) is the set of natural numbers including 0.
- \(\mathbb{N}^{+}=\{1,2,3,\ldots\}\) is the set of positive natural numbers.
- \(\mathbb{Z}\) is the set of integers.
- \(\mathbb{Q}\) is the set of rational numbers.
- \(\mathbb{R}\) is the set of real numbers.
- \(\mathbb{C}\) is the set of complex numbers.

Some texts use \(\mathbb{N}\) for numbers starting at 1. Therefore, when reading a document or specification, check the author's convention instead of assuming it is the same everywhere.

## 2. The set of natural numbers \(\mathbb{N}\)

The set of natural numbers is used for counting and indexing:

\[
\mathbb{N}=\{0,1,2,3,4,\ldots\}.
\]

For example: \(0, 1, 25\) belong to \(\mathbb{N}\), while \(-2\) and \(1/2\) do not belong to \(\mathbb{N}\).

For natural numbers, addition and multiplication always yield a natural number. We say \(\mathbb{N}\) is closed under addition and multiplication. This set is not closed under subtraction because \(3-5=-2\notin\mathbb{N}\), nor is it closed under division because \(1/2\notin\mathbb{N}\).

Natural numbers appear in many computational models:

- Counting the number of elements in a finite set.
- Representing iteration counts, step counts, or numbers of records.
- Indexing positions in a data structure, depending on whether indexing starts at 0 or 1.
- Serving as the index domain for recursive definitions and inductive proofs.

**Mathematical induction on the natural numbers.** A proposition \(P(n)\) holds for all \(n\ge n_0\) if we prove two things: \(P(n_0)\) is true (base case), and for all \(k\ge n_0\), \(P(k)\) being true implies \(P(k+1)\) is true (inductive step). This principle relies on the successor structure of the natural numbers and is often used to prove the correctness of iterative algorithms or recurrence formulas.

## 3. The set of integers \(\mathbb{Z}\)

The set of integers extends the natural numbers by adding negative numbers:

\[
\mathbb{Z}=\{\ldots,-3,-2,-1,0,1,2,3,\ldots\}.
\]

Integers consist of negative integers, 0, and positive integers. Therefore:

\[
\mathbb{N}\subset\mathbb{Z}.
\]

Integers are suitable for representing quantities that can lie on either side of 0, such as an account balance, a change/delta, coordinates on an axis, or temperature on a scale with a zero mark.

The sum, difference, and product of two integers are always integers. Division is not: \(7/2=3.5\notin\mathbb{Z}\). In programming, integer division may return an integer quotient according to the rules of the language, but that result is an operation on an integer representation rather than making mathematical division always yield a result in \(\mathbb{Z}\).

An important concept on integers is **divisibility**. For \(a,b\in\mathbb{Z}\), \(a\) is divisible by \(b\) if there exists \(k\in\mathbb{Z}\) such that \(a=bk\). When \(b\ne0\), we write \(b\mid a\). For example \(3\mid12\), because \(12=3\cdot4\), whereas \(5\nmid12\). Greatest common divisor, division with remainder, and the Euclidean algorithm are all built on properties of the integers.

## 4. The set of rational numbers \(\mathbb{Q}\)

A rational number is a number that can be written as a quotient of two integers, where the denominator is nonzero:

\[
\mathbb{Q}=\left\{\frac{a}{b}\;\middle|\;a,b\in\mathbb{Z},\ b\ne0\right\}.
\]

For example:

\[
\frac{3}{4},\quad -\frac{7}{2},\quad 5=\frac{5}{1},\quad 0=\frac{0}{1}
\]

are all rational numbers. Since every integer can be written in the form \(a/1\), we have:

\[
\mathbb{Z}\subset\mathbb{Q}.
\]

### 4.1. Equivalent fractions and simplest form

A rational number can have multiple representations. Two fractions \(a/b\) and \(c/d\), with \(b,d\ne0\), represent the same number if and only if:

\[
\frac{a}{b}=\frac{c}{d}\iff ad=bc.
\]

For example \(1/2=2/4=50/100\). To obtain a canonical representation, we usually reduce a fraction so that the numerator and denominator are coprime, while choosing a positive denominator. Simplest form makes comparing, storing, and checking two fractions easier.

### 4.2. Operations and decimal representation

The sum, difference, and product of two rational numbers are always rational numbers. The quotient of \(x\) by \(y\) is also rational when \(y\ne0\). Therefore \(\mathbb{Q}\) is closed under the four operations of addition, subtraction, multiplication, and division by a nonzero number.

When written in decimal form, a rational number has a terminating or repeating infinite decimal expansion. For instance:

\[
\frac{3}{8}=0.375,\qquad \frac{1}{3}=0.333\ldots
\]

Conversely, a repeating infinite decimal expansion represents a rational number. Note that decimal notation is not always unique: \(1.000\ldots=0.999\ldots\).

### 4.3. There exist real numbers that are not rational

Not every point on the number line can be represented by a fraction. For instance \(\sqrt{2}\) is irrational. This can be proved by contradiction.

Suppose \(\sqrt{2}=p/q\), where \(p,q\) are integers, \(q\ne0\), and the fraction is in simplest form. Squaring both sides:

\[
p^2=2q^2.
\]

Since \(p^2\) is even, \(p\) is even. Setting \(p=2k\), we get \(4k^2=2q^2\), or \(q^2=2k^2\). Hence \(q\) is also even. Thus \(p\) and \(q\) are both divisible by 2, contradicting the assumption that the fraction is in simplest form. Consequently \(\sqrt{2}\notin\mathbb{Q}\).

## 5. The set of real numbers \(\mathbb{R}\)

The set of real numbers consists of all rational numbers and irrational numbers:

\[
\mathbb{R}=\mathbb{Q}\cup(\mathbb{R}\setminus\mathbb{Q}).
\]

Numbers such as \(-4\), \(2/3\), \(\sqrt{2}\), \(\pi\), and \(e\) are all real numbers. Rational and irrational numbers are disjoint, so every real number belongs to exactly one of these two groups.

We can visualize \(\mathbb{R}\) as all points on the number line. Each real number determines a position; a smaller number lies to the left of a larger number. The set of real numbers is ordered and closed under addition, subtraction, multiplication, and division by a nonzero number.

### 5.1. Rational and irrational numbers

- **Rational numbers** can be written as a fraction of two integers with a nonzero denominator. Their decimal form is terminating or repeating.
- **Irrational numbers** cannot be written as such a fraction. Their decimal form is infinite and non-repeating.

For example, \(\sqrt{2}\), \(\pi\), and \(e\) are irrational. A long decimal number is not enough to conclude it is irrational: we need to know the mathematical property of that number, rather than merely looking at the displayed digits.

### 5.2. Completeness of the real numbers

The deep difference between \(\mathbb{Q}\) and \(\mathbb{R}\) is **completeness**. An important statement of this property is: every nonempty subset of \(\mathbb{R}\) that has an upper bound has a least upper bound (supremum) in \(\mathbb{R}\).

For example, the set of non-negative rational numbers whose square is less than 2 has a least upper bound in \(\mathbb{R}\), which is \(\sqrt{2}\). However, this least upper bound does not belong to \(\mathbb{Q}\). This shows that if we work only in \(\mathbb{Q}\), we can encounter “gaps” that the real number line fills in.

Completeness is the foundation for limits, continuity, calculus, and many methods of algorithm analysis. In computer science, real numbers are often used to model continuous quantities or measured values, but a computer cannot store all of \(\mathbb{R}\) in a finite way.

## 6. The set of complex numbers \(\mathbb{C}\)

Complex numbers extend real numbers by introducing the imaginary unit \(i\), satisfying:

\[
i^2=-1.
\]

Every complex number has the form:

\[
z=a+bi,\qquad a,b\in\mathbb{R}.
\]

Here \(a\) is the **real part**, denoted \(\operatorname{Re}(z)\), and \(b\) is the **imaginary part**, denoted \(\operatorname{Im}(z)\). Note that the imaginary part is the coefficient \(b\), not the entire expression \(bi\). Two complex numbers are equal if and only if their corresponding real parts are equal and their corresponding imaginary parts are equal.

If \(b=0\), the complex number \(a+0i\) is simply the real number \(a\). Therefore:

\[
\mathbb{R}\subset\mathbb{C}.
\]

### 6.1. Basic operations

For \(z_1=a+bi\) and \(z_2=c+di\):

\[
\begin{aligned}
z_1+z_2&=(a+c)+(b+d)i,\\
z_1-z_2&=(a-c)+(b-d)i,\\
z_1z_2&=(ac-bd)+(ad+bc)i.
\end{aligned}
\]

Example:

\[
(1+2i)(3-i)=5+5i.
\]

The complex conjugate of \(z=a+bi\) is \(\overline{z}=a-bi\). The modulus of \(z\) is:

\[
|z|=\sqrt{a^2+b^2}.
\]

For \(z\ne0\), we have \(z\overline{z}=a^2+b^2>0\), so we can divide by \(z\) by multiplying both numerator and denominator by the complex conjugate of the denominator. Hence \(\mathbb{C}\) is closed under division by every nonzero complex number.

### 6.2. The complex plane and applications

We represent \(a+bi\) by the point with coordinates \((a,b)\) on the plane: the horizontal axis is the real part, and the vertical axis is the imaginary part. The modulus is the distance from that point to the origin. Complex multiplication can combine scaling of length and rotation by an angle, so complex numbers are useful for representing oscillations, signal processing, alternating current, and the Fourier transform.

It is not possible to totally order the complex numbers in a way compatible with the familiar order rules of real numbers and field operations. Therefore, statements such as “\(2+i\) is greater than \(1+3i\)” have no meaning under ordinary numerical order.

An important result is the **fundamental theorem of algebra**: every single-variable polynomial of positive degree with complex coefficients has at least one root in \(\mathbb{C}\). This is a major reason why \(\mathbb{C}\) is a natural number domain for studying polynomial roots.

## 7. Inclusion relations and closure of number sets

The extension diagram can be read from the inside out:

\[
\boxed{\mathbb{N}}\subset\boxed{\mathbb{Z}}\subset
\boxed{\mathbb{Q}}\subset\boxed{\mathbb{R}}\subset\boxed{\mathbb{C}}.
\]

Each inclusion relation is strict: for example \(-1\in\mathbb{Z}\setminus\mathbb{N}\), \(1/2\in\mathbb{Q}\setminus\mathbb{Z}\), \(\sqrt{2}\in\mathbb{R}\setminus\mathbb{Q}\), and \(i\in\mathbb{C}\setminus\mathbb{R}\).

The following table summarizes closure under the basic operations. In the division column, the denominator must be nonzero; for complex numbers, the divisor must also be nonzero.

| Number set | Addition | Subtraction | Multiplication | Division by nonzero |
|---|---:|---:|---:|---:|
| \(\mathbb{N}\) | Yes | No | Yes | No |
| \(\mathbb{Z}\) | Yes | Yes | Yes | No |
| \(\mathbb{Q}\) | Yes | Yes | Yes | Yes |
| \(\mathbb{R}\) | Yes | Yes | Yes | Yes |
| \(\mathbb{C}\) | Yes | Yes | Yes | Yes |

Closure answers a specific question: if the inputs belong to the set under consideration, does the result of the operation always belong to that set? For instance, \(8-3\) is still a natural number, but that does not prove \(\mathbb{N}\) is closed under subtraction; just one counterexample such as \(3-8=-5\) suffices to refute closure.

## 8. Distinguishing mathematical number sets and computer number types

The sets \(\mathbb{N},\mathbb{Z},\mathbb{Q},\mathbb{R},\mathbb{C}\) are mathematical objects. Data types in a program are finite representations of those values, so they do not always match completely.

- **Computer integers** usually have a finite range. Signed integer types can represent negative and positive numbers, but addition exceeding the range can cause overflow. Some languages provide arbitrary-length integers to mitigate this limit.
- **Rational numbers** can be stored exactly as a pair of integer numerator and denominator, provided a nonzero denominator and the risk of overflow when computing numerators and denominators are controlled. Floating-point types do not represent every fraction exactly.
- **Real numbers** on a machine are usually approximated using floating-point with a finite number of bits. Many decimal values, such as \(0.1\), have no finite binary representation, so calculations may have rounding errors. One should not compare two floating-point results under the assumption that every computation is infinitely exact.
- **Complex numbers** are usually represented by a pair of real values for the real and imaginary parts. If the two components use floating-point, complex operations also incur approximation error.

When designing an algorithm, choose the number domain according to the meaning of the data and precision requirements. Use integers for counting, rationals when exact fractions must be preserved, floating-point when approximations are acceptable for continuous quantities, and complex numbers when the model requires both real and imaginary components. At the same time, consider value ranges, overflow, division by 0, and rounding error.

## 9. Classification examples

With the convention that \(\mathbb{N}\) contains 0, we have:

| Number | Smallest set in the chain \(\mathbb{N},\mathbb{Z},\mathbb{Q},\mathbb{R},\mathbb{C}\) containing it | Explanation |
|---|---|---|
| \(0\) | \(\mathbb{N}\) | 0 is counted as a natural number under this lesson's convention |
| \(-8\) | \(\mathbb{Z}\) | Is a negative integer |
| \(5/6\) | \(\mathbb{Q}\) | Is a quotient of two integers, nonzero denominator |
| \(\sqrt{5}\) | \(\mathbb{R}\) | Is an irrational real number |
| \(\pi\) | \(\mathbb{R}\) | Is an irrational real number |
| \(2-3i\) | \(\mathbb{C}\) | Has a nonzero imaginary part |

Some notes on classification:

1. A number belongs to every larger set in the inclusion chain. For example \(5\in\mathbb{N}\), so simultaneously \(5\in\mathbb{Z},\mathbb{Q},\mathbb{R},\mathbb{C}\).
2. The “smallest set” in the table is the first set containing that number, not meaning the number belongs exclusively to that set.
3. \(\sqrt{-9}=3i\) in \(\mathbb{C}\), but it is not a real number. The square root symbol must be interpreted within the number domain under consideration.
4. No number set allows division by 0. Extending from real numbers to complex numbers does not change this rule.

## 10. Self-check

**Question 1.** Under the convention of this lesson, which of the following numbers does not belong to \(\mathbb{N}\): \(0\), \(12\), \(-1\), \(2026\)?

**Question 2.** Why does \(7/3\) belong to \(\mathbb{Q}\) but not to \(\mathbb{Z}\)?

**Question 3.** What does an infinite and non-repeating decimal representation tell us about the number represented?

**Question 4.** Why can a computer not store every real number exactly using a finite number of bits?

**Question 5.** Given \(z=3-4i\). Determine the real part, imaginary part, complex conjugate, and modulus of \(z\).

**Suggested answers:** Question 1: \(-1\). Question 2: \(7/3\) is a quotient of two integers with a nonzero denominator, but is not an integer. Question 3: That number is irrational. Question 4: There are infinitely many real numbers, whereas the number of finite bit strings representable in a fixed format is finite. Question 5: The real part is \(3\), the imaginary part is \(-4\), the conjugate is \(3+4i\), and the modulus is \(\sqrt{3^2+(-4)^2}=5\).

## Conclusion

The five number sets form an extended system with clear inclusion relations. \(\mathbb{N}\) serves counting, \(\mathbb{Z}\) adds negative numbers, \(\mathbb{Q}\) represents ratios, \(\mathbb{R}\) fills out the number line, and \(\mathbb{C}\) extends arithmetic to handle polynomial roots and models with imaginary components. In computer science, distinguishing mathematical objects from their finite machine representations is essential for reasoning correctly about algorithms and controlling numerical error.
