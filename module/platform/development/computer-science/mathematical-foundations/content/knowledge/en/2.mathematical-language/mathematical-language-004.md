# Expressions, equations, inequalities, and domain constraints

In mathematics used for computer science, we often describe data and computation rules using expressions, ask questions about unknown values using equations, or describe ranges of values satisfying a constraint using inequalities. To turn those descriptions into valid arguments, we must first determine what values the variables can take and which operations are permitted.

This lesson presents how to read and transform the structures above, how to preserve domain constraints when simplifying, and how to connect them to conditions in programs.

## 1. Expressions and the value of an expression

A **mathematical expression** is a way of combining constants, variables, operations, and parentheses according to well-defined syntactic rules. For example:

- \(2n+3\) represents twice the value of \(n\), then plus 3.
- \(a(b+c)\) represents the product of \(a\) and the sum \(b+c\).
- \(\frac{p+q}{r}\) represents the quotient of \(p+q\) divided by \(r\), under the condition \(r\ne 0\).

When variables are replaced with specific values, the expression is evaluated to produce a value if every operation is valid. For instance, with \(n=4\), the expression \(2n+3\) has value \(11\).

An expression does not yet assert that two quantities are equal or that a condition is true. It only describes a computation. One must distinguish:

| Structure | Example | Meaning |
|---|---|---|
| Expression | \(3x+2\) | A quantity computed from \(x\) |
| Equation | \(3x+2=11\) | Find the values of \(x\) that make both sides equal |
| Inequality | \(3x+2<11\) | Find the values of \(x\) that make the left side less than the right side |

### Order of operations

When there are no parentheses, operations are performed according to the conventional precedence: exponentiation, multiplication and division, then addition and subtraction; operations of the same precedence level are usually evaluated from left to right. Parentheses allow explicitly specifying groups of operations to be evaluated first.

For example, \(2+3\cdot 4=14\), whereas \((2+3)\cdot 4=20\). The two expressions contain the same numbers and operations but have different structures, so they produce different results.

In complex expressions, parentheses should be used to make the intent clear. This also helps avoid confusion when translating formulas into source code.

## 2. Equations and solution sets

An **equation** is a statement about the equality between two expressions. With variable \(x\), an equation usually has the form:

\[
A(x)=B(x)
\]

where \(A(x)\) and \(B(x)\) are the two sides of the equation. A **solution** is a value of \(x\) for which both sides are defined and have the same value. The **solution set** is the set of all solutions within the domain under consideration.

Example:

\[
3(2x-1)=9
\]

Expanding and transforming both sides:

\[
6x-3=9
\quad\Longleftrightarrow\quad
6x=12
\quad\Longleftrightarrow\quad
x=2
\]

Substituting \(x=2\) into the original equation, both sides equal 9. Thus the solution is \(x=2\).

### Equivalent transformations

Two equations are **equivalent** when they have the same solution set on the same domain. When solving an equation, the goal is to apply transformations that preserve the solution set.

Commonly used operations include:

- Adding or subtracting the same defined expression on both sides.
- Multiplying both sides by the same nonzero constant.
- Dividing both sides by the same expression proved nonzero on the domain under consideration.
- Simplifying or expanding according to algebraic rules.

Care must be taken when multiplying or dividing by expressions containing variables. If dividing by \(x-1\), one must know \(x\ne 1\). If multiplying by an expression that can equal 0, the transformation can introduce new solutions. Squaring both sides can also create extraneous solutions, so obtained solutions must be checked in the original equation.

For example, deducing \(x=2\) from \(x^2=4\) is incomplete; the equation has two solutions \(x=2\) and \(x=-2\). Transformations must preserve all possibilities.

## 3. Inequalities and solution sets

An **inequality** compares two expressions using one of the relations:

\[
<,\quad >,\quad \le,\quad \ge
\]

For example, \(2x+1\le 7\) asks for all values of \(x\) such that the left side is no greater than the right side:

\[
2x+1\le 7
\quad\Longleftrightarrow\quad
2x\le 6
\quad\Longleftrightarrow\quad
x\le 3
\]

On the set of real numbers, the solution set is the interval \((-\infty,3]\). If the problem specifies that \(x\) is a non-negative integer, the solution set consists only of \(0,1,2,3\). Therefore, the solution set always depends on the domain chosen for the variable.

### Direction-reversal rule

When adding or subtracting the same number on both sides, the direction of the inequality is preserved. When multiplying or dividing both sides by a negative number, the direction of the inequality must be reversed.

Example:

\[
-2x+3\le 7
\quad\Longleftrightarrow\quad
-2x\le 4
\quad\Longleftrightarrow\quad
x\ge -2
\]

In the last step, dividing both sides by \(-2\) reverses \(\le\) to \(\ge\). When multiplying or dividing by an expression of unknown sign, one must examine separately the cases where the expression is positive, negative, or 0; one must not arbitrarily keep the direction unchanged.

### Compound conditions

Many problems require multiple constraints simultaneously. For instance:

\[
x\ge 0 \quad\text{and}\quad x<5
\]

on the set of real numbers corresponds to \(x\in[0,5)\). The word “and” expresses the intersection of conditions: a value must satisfy all of them. The word “or” expresses the union of conditions: a value need only satisfy at least one condition.

In programming, these two forms usually correspond to AND and OR in Boolean expressions. One must read the exact meaning of each connective so as not to unintentionally widen or narrow the solution range.

## 4. Domain constraints and valid value ranges

**Domain constraints** are the restrictions needed for an expression or equation to be meaningful in the number set under consideration. The set of variable values satisfying those restrictions is called the domain.

The domain should be determined before simplifying or solving. An algebraic transformation is meaningful only on values where the original expression is defined.

Some common rules in the real numbers:

| Operation or structure | Condition |
|---|---|
| Division \(\frac{A}{B}\) | \(B\ne 0\) |
| Even-order root \(\sqrt[2k]{A}\) | \(A\ge 0\) |
| Logarithm \(\log_a A\) in the reals | \(A>0,\ a>0,\ a\ne 1\) |
| Variable specified as a non-negative integer | \(x\in\mathbb{Z},\ x\ge 0\) |

The constraints of a compound expression are formed by combining the constraints of its components. Example:

\[
f(x)=\frac{\sqrt{x-1}}{x-3}
\]

For the square root to be defined in the real numbers, we need \(x-1\ge 0\), i.e., \(x\ge 1\). For the denominator to be nonzero, we need \(x\ne 3\). Hence the domain is:

\[
D_f=[1,3)\cup(3,+\infty)
\]

If the problem considers only integers, we take the integers belonging to this domain. If the problem adds a constraint such as \(x\le 10\), that constraint must be intersected with the domain just found.

### Do not lose constraints when simplifying

Consider the expression:

\[
\frac{x^2-1}{x-1}
=\frac{(x-1)(x+1)}{x-1}
\]

The original expression requires \(x\ne 1\). After simplifying, we obtain \(x+1\), but this result is equivalent to the original expression only when \(x\ne 1\). Simplifying does not make the value \(x=1\) valid.

This is especially important when solving equations:

\[
\frac{x^2-1}{x-1}=2
\]

Under the condition \(x\ne 1\), simplifying gives \(x+1=2\), yielding the candidate \(x=1\). However, this candidate violates the domain constraint of the original equation. Therefore the equation has **no solution**.

Practical rule of thumb: write down the domain constraints first, keep those constraints throughout the transformation process, and then check solutions in the original expression.

## 5. Procedure for handling a problem

When encountering an expression, equation, or inequality, one can follow this sequence:

1. **Identify the variable's domain.** Does the variable belong to real numbers, integers, natural numbers, or a specific value set specified by the problem?
2. **Read the expression structure.** Identify the operations, precedence order, and components that may introduce domain constraints.
3. **Establish the constraints.** Find denominators, even roots, logarithms, and other restrictions; combine them into the domain.
4. **Transform in a controlled manner.** Use equivalent transformations; check conditions before multiplying, dividing, or squaring both sides.
5. **Verify the results.** Substitute solutions into the original equation or inequality and discard values violating the domain constraints.
6. **Interpret according to the problem's domain.** If the variable is an integer, keep only integer solutions; if the variable is an array index, also consider indexing conventions and size bounds.

## 6. Connection to computer science

Mathematical expressions are the foundation for describing formulas, quantities, and algorithm complexity. For example, if the number of operations is modeled by:

\[
T(n)=3n^2+2n+1
\]

then \(T(n)\) is an expression in input size \(n\). In algorithm problems, usually \(n\in\mathbb{N}\) or \(n\in\mathbb{N}^+\), depending on convention. The domain of \(n\) must be stated clearly before analyzing values or growth rates.

Conditions in programs are also often ways of writing mathematical relations. For example, a loop may continue while \(i<n\); a division operation is valid only when the divisor is nonzero; accessing an array element requires the index to lie within the allowed bounds. These conditions help define valid inputs and prevent invalid operations.

However, mathematical semantics and programming-language semantics are not completely identical. Mathematical integers do not overflow, whereas integer types have representation limits; integer division may discard the fractional part; some languages use the equals sign for assignment and another symbol for equality comparison. When translating formulas into programs, one must obey the data types and rules of the language being used.

## 7. Common mistakes

- **Confusing an expression with an equation.** \(x+2\) is an expression; \(x+2=5\) is an equation whose solutions are sought.
- **Ignoring the variable's domain.** Results over the real numbers can differ from results when the variable is restricted to integers or natural numbers.
- **Dividing by an expression that may equal 0.** Always check the nonzero condition before dividing.
- **Forgetting to reverse the inequality direction.** Multiplying or dividing both sides by a negative number always reverses the direction.
- **Simplifying and then forgetting the original constraint.** The simplified expression may be defined at a value where the original expression is undefined.
- **Checking only the transformed result.** Final solutions must be verified against the original problem and variable constraints.

## 8. Self-check

**Exercise 1.** Find the domain constraints of \(g(x)=\frac{x+2}{x^2-9}\) over the set of real numbers.

We need \(x^2-9\ne 0\), or \((x-3)(x+3)\ne 0\). Therefore \(x\ne -3\) and \(x\ne 3\).

**Exercise 2.** Solve the inequality \(-3x+6>0\) over the set of real numbers.

\[
-3x>-6
\quad\Longleftrightarrow\quad
x<2
\]

The inequality direction reverses when dividing both sides by \(-3\). The solution set is \((-\infty,2)\).

**Exercise 3.** Solve the equation \(\frac{x+1}{x-2}=0\).

The domain constraint is \(x\ne 2\). A rational expression equals 0 when the numerator equals 0 and the denominator is nonzero, so \(x+1=0\), yielding \(x=-1\). This value satisfies the constraint, so the solution set is \(\{-1\}\).

**Exercise 4.** Why can we not conclude that \(\frac{x^2-4}{x-2}=x+2\) holds for all real numbers?

Because the left side is undefined at \(x=2\). Simplifying to \(x+2\) holds only on the domain \(x\ne 2\), so the constraint of the original expression must be retained.

In mathematical foundations for computer science, these structures provide the language to describe domains, relations, and functions. Domain constraints connect to the domain of a function; equivalent transformations support reasoning about correctness; and solution sets tell us precisely which inputs satisfy a constraint. Those notions continue to be used when studying logic, sets, proofs, induction, and discrete mathematics.

Mastering the difference between expressions, equations, inequalities, and domain constraints helps us read formulas accurately, perform algebraic transformations safely, identify valid inputs, and reason rigorously when designing or analyzing algorithms.
