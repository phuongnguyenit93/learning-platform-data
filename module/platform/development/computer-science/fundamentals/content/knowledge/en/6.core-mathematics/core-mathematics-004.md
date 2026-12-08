# Functions, Domain, Range, and Composition

In programming, we frequently encounter transformations like **read string → validate data → convert to number → compute → return result**. In mathematics, the foundational way to describe a transformation with inputs and outputs is a **function**. Understanding functions helps answer essential questions: which inputs are valid, which outputs can occur, when two transformations can be chained, and why the same formula can be valid on one domain yet unusable on another.

This lesson belongs to the **Core Mathematics** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, a curriculum building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity. The examples connect mathematical knowledge to functions in programs, data processing, APIs, databases, operating systems, and networks.

## 1. Learning Objectives

After this lesson, the learner will be able to:

1. Explain the definition of a function and distinguish **domain**, **codomain**, and **actual range (image)**.
2. Determine the domain of expressions involving rational functions, square roots, logarithms, and composed transformations.
3. Find or describe the range of a function over a given input domain; explain the role of **restricting the domain**.
4. Check whether a relation is a function using the rule "each input yields exactly one output".
5. Compute **function composition**, determine the order of application, and find the domain of a composite function.
6. Recognize injective (one-to-one), surjective (onto), and bijective functions, as well as the conditions for constructing an inverse function.
7. Apply functional thinking to data specifications, data types, validation, transformations, and program testing.

## 2. What Is a Function?

### 2.1. Exact Definition

A **function** \(f:A\rightarrow B\) is a rule assigning to **each element** \(x\in A\) **exactly one** element \(f(x)\in B\).

In this notation:

- \(A\): **domain**, consisting of all inputs for which the function is declared.
- \(B\): **codomain**, the declared set containing possible outputs.
- \(f(x)\): **value of the function at x**, i.e., the output corresponding to input x.
- \(f(A)=\{f(x)\mid x\in A\}\): **range / image**, the output values the function actually attains.

Two key requirements:

1. For **every x in A**, a result \(f(x)\) must be determined.
2. For **a fixed x**, there cannot be two different results if it is still called the same function by definition.

**Multiple inputs are allowed to produce the same output.** A function is not required to be one-to-one.

Example: \(f(x)=x^2\) on real numbers. We have \(f(2)=4\) and \(f(-2)=4\). This is completely valid because each **individual input** still receives only one result.

### 2.2. A Function Need Not Be an Algebraic Formula

A function can also be described by a table, branching rule, mapping diagram, or algorithm.

For example, an application routing learning requests based on priority level:

| Input: priority level | Output: queue |
| --- | --- |
| Urgent | Queue A |
| High | Queue A |
| Normal | Queue B |
| Low | Queue C |

If those four priority levels are the entire domain and the rule is fixed, this is a function from the set of priority levels to the set of queues. Two different inputs mapping to Queue A is still valid.

Conversely, a table recording the same request ID **R17** assigned two different output statuses at once, without specifying a timestamp or version, **does not describe a single-valued function** from request ID to status. To model it properly, add the timestamp: \(f(\text{ID},\text{timestamp})=\text{status}\).

### 2.3. Mapping Diagram

~~~mermaid
flowchart LR
    subgraph A["Domain A"]
      x1["-2"]
      x2["0"]
      x3["2"]
    end
    subgraph B["Codomain B"]
      y0["0"]
      y1["1"]
      y4["4"]
      y9["9"]
    end
    x1 --> y4
    x2 --> y0
    x3 --> y4
~~~

The diagram illustrates \(f(x)=x^2\) on \(A=\{-2,0,2\}\), with chosen codomain \(B=\{0,1,4,9\}\). The **actual range** is only \(\{0,4\}\), because the function does not output 1 or 9 on those three inputs.

The difference between **codomain** and **range** is crucial when examining surjectivity and inverse functions.

## 3. Domain, Codomain, and Range

### 3.1. Distinguishing the Three Sets

Consider:

\[
f:\mathbb{R}\rightarrow\mathbb{R},\qquad f(x)=x^2.
\]

- **Domain:** \(D_f=\mathbb{R}\).
- **Codomain:** \(B=\mathbb{R}\) because we declared it so.
- **Range:** \(f(D_f)=[0,+\infty)\) because the square of a real number is non-negative and every non-negative value is attained.

We have the inclusion relation:

\[
f(D_f)\subseteq B.
\]

In this example, the inclusion is **strict**: negative real numbers belong to the codomain \(\mathbb R\) yet not to the range.

If we redefine:

\[
g:\mathbb{R}\rightarrow[0,+\infty),\qquad g(x)=x^2,
\]

then **the rule and domain remain the same as f**, while **the codomain differs**. Under this definition, \(g(\mathbb{R})=[0,+\infty)\) equals the codomain, so `g` is **surjective**. This is why both the input domain and the codomain must be stated when discussing properties of a mapping.

> **Convention used in this lesson:** "Range" refers to the **set of values actually attained** (*range/image*). Some texts use "range" to mean codomain; to avoid confusion, this lesson explicitly says **codomain** when referring to the declared set `B`.

### 3.2. Do Not Equate a Formula with a Data Context

The formula \(f(x)=x^2\) by itself **does not fully specify** the domain and codomain without stating what set `x` belongs to.

| Definition | Domain | Codomain | Range |
| --- | --- | --- | --- |
| \(f:\mathbb R\to\mathbb R,\ f(x)=x^2\) | \(\mathbb R\) | \(\mathbb R\) | \([0,+\infty)\) |
| \(f:[-2,3]\to\mathbb R,\ f(x)=x^2\) | \([-2,3]\) | \(\mathbb R\) | \([0,9]\) |
| \(f:\{-2,0,2\}\to\mathbb N_0,\ f(x)=x^2\) | \(\{-2,0,2\}\) | \(\mathbb N_0\) | \(\{0,4\}\) |

Here \(\mathbb N_0=\{0,1,2,\ldots\}\). The same formula can produce different value sets because the allowed inputs differ.

## 4. Finding the Domain from a Formula

When a problem does not state a domain explicitly, we usually find the **largest natural domain over real numbers**: the set of all real numbers for which the operations in the formula are real-defined.

Do not find a domain by merely testing a few values. Identify **all constraints**, then take the intersection of the sets satisfying them.

### 4.1. Common Conditions

| Expression component | Condition over real numbers | Example |
| --- | --- | --- |
| Polynomial | No additional restriction | \(x^2-3x+1\): all \(x\in\mathbb R\) |
| Denominator | Non-zero | \(1/(x-4)\): \(x\ne4\) |
| Square root | Radicand \(\ge0\) | \(\sqrt{x+2}\): \(x\ge-2\) |
| Even root | Radicand \(\ge0\) | \(\sqrt[4]{3-x}\): \(x\le3\) |
| Odd root | Defined for any real number inside | \(\sqrt[3]{x-8}\): all real `x` |
| Logarithm \(\log_a u\) | \(u>0\), base \(a>0,\ a\ne1\) | \(\ln(x-5)\): \(x>5\) |
| Fraction inside a root or logarithm | Must satisfy both fraction and outer operation conditions | \(\sqrt{(x-1)/(x+2)}\): non-zero denominator and non-negative fraction |

These conditions apply to **real-valued functions**. For instance, \(\sqrt{-1}\) has no real value, though it has a value in complex numbers. A domain is always tied to the **chosen value space**.

### 4.2. Example 1: Rational Function

\[
f(x)=\frac{2x+1}{x-3}.
\]

The denominator is non-zero when \(x\ne3\). Therefore:

\[
D_f=\mathbb R\setminus\{3\}.
\]

There is no reason to exclude \(x=-1/2\): there the numerator is 0, and **dividing 0 by a non-zero denominator is still valid**.

### 4.3. Example 2: Square Root and Logarithm

\[
g(x)=\sqrt{5-2x}.
\]

Condition:

\[
5-2x\ge0\quad\Longleftrightarrow\quad x\le\frac52.
\]

Thus \(D_g=(-\infty,5/2]\).

Consider:

\[
h(x)=\ln(x-1)+\sqrt{6-x}.
\]

We need simultaneously:

\[
x-1>0,\qquad 6-x\ge0.
\]

Taking the intersection of the two conditions gives:

\[
D_h=(1,6].
\]

**Parenthesis at 1** because logarithm does not accept 0; **square bracket at 6** because the square root of 0 is permitted.

### 4.4. Example 3: Rational Expression Under a Root

\[
k(x)=\sqrt{\frac{x-1}{x+2}}.
\]

Step 1: \(x\ne-2\).

Step 2: require:

\[
\frac{x-1}{x+2}\ge0.
\]

The critical points for sign analysis are \(x=-2\) and \(x=1\):

| Interval | Sign of numerator \(x-1\) | Sign of denominator \(x+2\) | Sign of fraction | Valid? |
| --- | --- | --- | --- | --- |
| \(x<-2\) | Negative | Negative | Positive | Yes |
| \(-2<x<1\) | Negative | Positive | Negative | No |
| \(x=1\) | 0 | Positive | 0 | Yes |
| \(x>1\) | Positive | Positive | Positive | Yes |

Thus:

\[
D_k=(-\infty,-2)\cup[1,+\infty).
\]

**Do not** mechanically simplify the condition to \(x-1\ge0\), because a quotient can be non-negative when both numerator and denominator are negative.

### 4.5. Practical Procedure

1. State clearly whether you are working over real numbers, integers, complex numbers, or a specific dataset.
2. Locate every constrained operation: denominators, even roots, logarithms, composed functions.
3. Write down the inequalities or exclusion conditions.
4. Solve each condition and take their **intersection**.
5. Check whether **boundary points** are included.
6. If the problem provides an initial domain `A`, intersect with `A` rather than expanding the domain on your own.

## 5. Finding the Range of a Function

The range answers: **Which values can the function output as x varies across the domain?**

Several ways to find it:

- Use operation properties: squares are non-negative, square roots are non-negative.
- Solve \(y=f(x)\) for `x` in terms of `y`, then determine when a valid `x` exists.
- Use monotonicity, extrema, or continuity on a suitable interval.
- For finite domains, list the image of every element.
- In practical numerical problems, testing with sample numbers can **suggest** a range, yet cannot replace a proof over an infinite domain.

### 5.1. Example: Square and Absolute Value

\[
f(x)=(x-2)^2,\qquad D_f=\mathbb R.
\]

Because squares are non-negative and \(f(2)=0\), and for every \(y\ge0\) we can choose \(x=2+\sqrt y\) to get \(f(x)=y\):

\[
f(D_f)=[0,+\infty).
\]

Similarly, \(g(x)=|x-2|\) on \(\mathbb R\) also has range \([0,+\infty)\). Two functions have the **same range** yet **different rules**: having the same range does not make them the same function.

### 5.2. Example: Image Shrinks When Domain Is Restricted

Given \(f(x)=x^2\) but with domain restricted to \(D_f=[-2,1]\).

- Minimum value is 0, attained at \(x=0\).
- Maximum value is 4, attained at \(x=-2\).
- Because the function is continuous on the closed interval and attains every intermediate value, the range is:

\[
f([-2,1])=[0,4].
\]

If the domain is the discrete set \(A=\{-2,0,1\}\), then the range is only \(\{0,1,4\}\), **not the entire interval** \([0,4]\).

### 5.3. Example: Reciprocal Function

\[
g(x)=\frac{1}{x-3},\qquad D_g=\mathbb R\setminus\{3\}.
\]

No output equals 0 because numerator 1 is non-zero. Conversely, for any \(y\ne0\), solve:

\[
y=\frac1{x-3}
\quad\Longleftrightarrow\quad
x=3+\frac1y.
\]

The resulting `x` differs from 3 and is therefore valid. Hence:

\[
g(D_g)=\mathbb R\setminus\{0\}.
\]

The argument has **two directions**: prove 0 cannot be attained, and prove every non-zero value has an input producing it.

### 5.4. Range Need Not Be an Interval

Consider the piecewise function:

\[
h(x)=
\begin{cases}
0,&x<0,\\
1,&x\ge0.
\end{cases}
\]

With \(D_h=\mathbb R\), the range is \(\{0,1\}\). There is no output 0.5 even though 0.5 lies between 0 and 1.

This kind of function frequently appears in classification programs: inputs may be continuous, yet outputs belong to a finite set of labels.

## 6. Checking Whether a Relation Is a Function

A **relation** from `A` to `B` is a set of pairs \((x,y)\). It is a function **over all of A** when every `x` in `A` appears with **exactly one** corresponding value `y`.

Consider:

\[
R_1=\{(1,2),(2,4),(3,6)\}.
\]

If the chosen domain is \(A=\{1,2,3\}\), `R_1` is a function.

Consider:

\[
R_2=\{(1,2),(1,5),(2,4)\}.
\]

This is **not a function** on any domain containing 1, because input 1 has two different outputs.

Consider:

\[
R_3=\{(1,2),(2,4)\}.
\]

It is a function on \(\{1,2\}\). However, if the declared domain is \(\{1,2,3\}\), it is **not a total function** because there is no value for 3.

### 6.1. Vertical Line Test

For a graph in the coordinate plane, each `x` value is assigned at most one `y` value when **every vertical line** intersects the graph in at most one point.

- The graph \(y=x^2\) satisfies this condition.
- The circle \(x^2+y^2=1\) does **not** represent `y` as a single-valued function of `x` on \((-1,1)\): at \(x=0\), both \(y=1\) and \(y=-1\) lie on the circle.

The circle can be split into two branches \(y=\sqrt{1-x^2}\) and \(y=-\sqrt{1-x^2}\), each a function on \([-1,1]\). However, the vertical line test only checks **single-valuedness**; to be a function on `A`, a value must also exist for **every x in A**.

## 7. What Is Function Composition?

### 7.1. Definition and Order of Evaluation

Suppose:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C.
\]

The **composition** \(g\circ f:A\rightarrow C\) is defined by:

\[
(g\circ f)(x)=g(f(x)).
\]

We **apply f first, then g**. Reading "g composed with f" sometimes tempts beginners to apply `g` first; always read the expression from the inside out: \(g(\underline{f(x)})\).

~~~mermaid
flowchart LR
    A["Input x in A"] --> F["Apply f"]
    F --> B["Value f(x) in B"]
    B --> G["Apply g"]
    G --> C["Output g(f(x)) in C"]
~~~

Example:

\[
f(x)=x+1,\qquad g(x)=x^2.
\]

Then:

\[
(g\circ f)(x)=g(x+1)=(x+1)^2,
\]

whereas:

\[
(f\circ g)(x)=f(x^2)=x^2+1.
\]

At \(x=2\):

\[
(g\circ f)(2)=9,\qquad (f\circ g)(2)=5.
\]

**Composition is generally not commutative**: \(g\circ f\ne f\circ g\). The order of steps in a data-processing pipeline usually matters too: "round then multiply" can produce a different result from "multiply then round".

### 7.2. Not Any Two Functions Can Be Composed the Same Way

If `f` returns a string while `g` only accepts integers, \(g(f(x))\) is not meaningful for all outputs of `f`. In mathematics, an obvious sufficient condition is that **the range of f lies inside the domain of g**.

When both functions are declared as total maps \(f:A\to B\) and \(g:B\to C\), composition is defined on all of `A`.

If using formulas with **natural domains** where invalid values can arise, the domain of the composition must be recomputed.

## 8. Domain of a Composite Function

For functions with domains \(D_f,D_g\), we have:

\[
D_{g\circ f}=\{x\in D_f\mid f(x)\in D_g\}.
\]

In other words:

1. `x` must be a valid input to `f`.
2. The output `f(x)` must be a valid input to `g`.

Never just take the intersection \(D_f\cap D_g\), because **g receives f(x)** rather than `x` directly.

### 8.1. Key Example: Square Root and Rational Function

Given:

\[
f(x)=\sqrt{x-1},\qquad D_f=[1,+\infty),
\]

and:

\[
g(t)=\frac{1}{t-2},\qquad D_g=\mathbb R\setminus\{2\}.
\]

Compute \(g\circ f\):

\[
(g\circ f)(x)=\frac{1}{\sqrt{x-1}-2}.
\]

Conditions:

- \(x-1\ge0\), i.e. \(x\ge1\).
- \(\sqrt{x-1}\ne2\), i.e. \(x-1\ne4\), or \(x\ne5\).

Thus:

\[
\boxed{D_{g\circ f}=[1,+\infty)\setminus\{5\}.}
\]

At \(x=1\), the output is \(1/(0-2)=-1/2\), completely valid. At \(x=5\), the denominator is 0, so 5 must be excluded.

Now **reverse the order**:

\[
(f\circ g)(x)=\sqrt{\frac{1}{x-2}-1}.
\]

We need:

\[
x\ne2,\qquad\frac{1}{x-2}-1\ge0.
\]

Combine over a common denominator:

\[
\frac{3-x}{x-2}\ge0.
\]

Checking signs around 2 and 3 yields:

\[
\boxed{D_{f\circ g}=(2,3].}
\]

This is an important example: **reversing the order not only changes the formula, it can also change the domain**.

### 8.2. Common Mistakes

| Wrong assumption | Why is it wrong? | Correct approach |
| --- | --- | --- |
| "Both f and g are real functions, so they compose for all reals." | Intermediate steps can hit negative roots or zero denominators. | Check the input domain of each step. |
| "Take \(D_f\cap D_g\)." | `g` receives \(f(x)\), not `x`. | Require \(x\in D_f\) and \(f(x)\in D_g\). |
| "Computing \(g\circ f\) means doing g first." | Misreads composition notation. | Apply the inner function first. |
| "If the algebraic formula simplifies, the domain expands too." | Simplification can erase original restrictions. | Preserve the constraints of every operation in the original expression. |

### 8.3. Simplifying Does Not Automatically Remove Domain Restrictions

Consider:

\[
h(x)=\frac{x^2-1}{x-1}.
\]

From the original formula, \(x\ne1\). On that domain:

\[
h(x)=x+1.
\]

Yet \(h(1)\) **remains undefined** under the original definition. The function \(k(x)=x+1\) over all of \(\mathbb R\) is **a different function**, even though \(h(x)=k(x)\) for all \(x\ne1\).

In programming, an optimization that skips a validation step can turn an input that was previously rejected into an unintended valid input. **Expression equivalence on a domain** must travel with the domain rules.

## 9. Properties of Function Composition

### 9.1. Associativity

When domains and codomains match:

\[
h\circ(g\circ f)=(h\circ g)\circ f.
\]

Because both sides pass `x` through the same three steps:

\[
h(g(f(x))).
\]

This lets us group steps in convenient ways when designing programs. **The execution order f → g → h stays the same**; associativity does not allow reordering steps.

### 9.2. Identity Function

The identity function on set `A` is:

\[
\operatorname{id}_A:A\to A,\qquad \operatorname{id}_A(x)=x.
\]

If \(f:A\to B\), we have:

\[
f\circ\operatorname{id}_A=f,\qquad
\operatorname{id}_B\circ f=f.
\]

In a data pipeline, an identity step resembles a transformation that leaves values unchanged. However, in a real program, "returning the same object untouched" and "creating a copy by value" may differ in **object identity and mutability**.

### 9.3. Non-Commutativity

In general:

\[
g\circ f\ne f\circ g.
\]

Transformations may commute in **special cases**, which must be proved rather than assumed.

For example, \(f(x)=x+2,\ g(x)=x+5\) on \(\mathbb R\): both orders yield \(x+7\). Yet with \(f(x)=2x,\ g(x)=x+5\), the two orders yield \(2x+5\) and \(2x+10\) respectively.

## 10. Injective, Surjective, Bijective Functions, and Inverse Functions

These four concepts clarify when a transformation can **recover the original input** and when outputs cover the entire codomain.

### 10.1. Injective (One-to-One)

A function \(f:A\to B\) is **injective** when distinct inputs always yield distinct outputs. Equivalent statement:

\[
f(x_1)=f(x_2)\Longrightarrow x_1=x_2.
\]

For example, \(f(x)=2x+1\) on \(\mathbb R\) is injective: if \(2x_1+1=2x_2+1\), then \(x_1=x_2\).

The function \(f(x)=x^2\) on \(\mathbb R\) is **not injective**, because \(-2\) and 2 both yield 4.

### 10.2. Surjective (Onto)

A function \(f:A\to B\) is **surjective** when **every** \(y\in B\) has at least one \(x\in A\) such that \(f(x)=y\):

\[
f(A)=B.
\]

For example, \(f:\mathbb R\to\mathbb R,\ f(x)=x^2\) is **not surjective**, because negative numbers in `B` have no preimage.

However, \(g:\mathbb R\to[0,+\infty),\ g(x)=x^2\) **is surjective**. This property depends on the **declared codomain**, not just the formula.

### 10.3. Bijective

A function is **bijective** when it is both **injective** and **surjective**: every element of the codomain has **exactly one** preimage.

Example:

\[
f:\mathbb R\to\mathbb R,\qquad f(x)=3x-2
\]

is bijective. For any real `y`, choosing \(x=(y+2)/3\) yields \(f(x)=y\), and this input is unique.

### 10.4. Inverse Function

A function \(f:A\to B\) has a **total inverse function** \(f^{-1}:B\to A\) when `f` is bijective. Two identities:

\[
f^{-1}(f(x))=x,\quad x\in A,
\]

\[
f(f^{-1}(y))=y,\quad y\in B.
\]

For \(f(x)=3x-2\), the inverse function is:

\[
f^{-1}(y)=\frac{y+2}{3}.
\]

For \(f(x)=x^2\) over all of \(\mathbb R\), **there is no single-valued inverse** on the range because \(y=4\) has two preimages \(-2\) and 2. If we **restrict the domain** of `f` to \([0,+\infty)\) and choose codomain \([0,+\infty)\), the function becomes bijective with inverse:

\[
f^{-1}(y)=\sqrt{y}.
\]

**Note:** \(f^{-1}\) denotes the **inverse function**, not \(1/f(x)\). For \(f(x)=3x-2\), the expressions \((f^{-1})(x)\) and \(1/f(x)\) are completely different.

### 10.5. Connection to Storage and Security

Operations such as **rounding, digit truncation, or hashing** are usually many-to-one, so the exact input cannot be recovered from the output alone. Yet one must not conclude that every non-injective function is "secure": the practical non-invertibility of a cryptographic hash requires **dedicated design and security assumptions**, unlike the purely mathematical observation that multiple inputs share an output.

## 11. Piecewise Functions and Branching Rules

Many real systems follow **conditional** rules. Piecewise functions are the mathematical representation of branching.

For example, computing a fee based on access count `n` (a non-negative integer):

\[
c(n)=
\begin{cases}
0, & 0\le n\le100,\\
2(n-100), & n>100.
\end{cases}
\]

Here:

- Domain: \(\mathbb N_0\).
- Output is the fee amount in the problem's currency unit.
- Actual range: \(\{0,2,4,6,\ldots\}\).

Corresponding Python code:

~~~python
def phi_truy_cap(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n <= 100:
        return 0
    return 2 * (n - 100)

print(phi_truy_cap(90))   # 0
print(phi_truy_cap(101))  # 2
print(phi_truy_cap(103))  # 6
~~~

Checking the type and `n ≥ 0` **implements the domain condition**. Without that check, Python could compute a value for negative inputs, yet that value would not belong to the **specification of the fee function**.

For piecewise functions, ensure:

1. **No gaps:** every input in the domain falls into at least one branch.
2. **No conflicting results:** if branches overlap, they must yield identical outputs or have a specified priority order.
3. **Clear boundary points:** which branch handles `n = 100`, and which handles `n = 101`.

## 12. Functions in Programs: Data Types and Validity

### 12.1. Type Signatures Resemble Function Notation

In programming, a function may be written with a signature like:

~~~text
parse_temperature : String -> Float
to_kelvin        : Float  -> Float
classify          : Float  -> Label
~~~

The notation resembles:

\[
f:A\rightarrow B.
\]

However, **a data type is not always the entire valid domain**.

For example:

- Any string has type `String`, yet not every string parses into a temperature.
- Some `Float` values can be `NaN` or infinity, whereas an algorithm only accepts finite numbers.
- A temperature in Celsius must be checked for units and a physically meaningful range matching the goal.
- Exceptions, error returns, or network failures may occur.

Therefore, in programs, we often need to distinguish:

- **Type domain:** all values representable by the type.
- **Valid business domain:** the subset satisfying specified rules.
- **Success output:** the type and value set returned when the task succeeds.
- **Failure path:** exceptions, error objects, timeouts, or undefined states.

A program can model a **total** function by giving every input a result of a sum type such as *Success(value) or Error(reason)*. This makes errors explicit instead of hiding them behind default values.

### 12.2. Python Example: Guarding Domains During Composition

~~~python
import math

def f(x: float) -> float:
    """f(x) = sqrt(x - 1), accepts only x >= 1."""
    if not math.isfinite(x) or x < 1:
        raise ValueError("x must be finite and x >= 1")
    return math.sqrt(x - 1)

def g(t: float) -> float:
    """g(t) = 1 / (t - 2), accepts only t != 2."""
    if not math.isfinite(t) or t == 2:
        raise ValueError("t must be finite and != 2")
    return 1 / (t - 2)

def hop_thanh(ham_ngoai, ham_trong):
    return lambda x: ham_ngoai(ham_trong(x))

g_sau_f = hop_thanh(g, f)
f_sau_g = hop_thanh(f, g)

print(g_sau_f(1.0))  # -0.5
print(f_sau_g(3.0))  # 0.0

try:
    print(g_sau_f(5.0))  # f(5) = 2, g(2) is undefined
except ValueError as exc:
    print("Outside composition domain:", exc)
~~~

Meaning:

1. Function **f** checks its own condition \(x\ge1\).
2. Function **g** checks its own condition that input differs from 2.
3. Function **hop_thanh** does not invent a new domain; it applies the inner function and passes the output to the outer function.
4. When \(x=5\), the failure occurs at **step g**, even though the initial input was valid for `f`.

The illustration uses **floating-point** numbers in computers. Exact equality comparison with 2 may be inappropriate for approximated data; when designing real applications, specify requirements for **error tolerance, precision, and numerically unstable regions** rather than copying mathematical conditions verbatim.

### 12.3. Mathematical Functions vs. Functions with Side Effects

A mathematical function has the property that for the same input, its output is uniquely determined and does not depend on when it is called.

In contrast, a program function may:

- Read the current clock time.
- Draw random numbers.
- Query changing database state.
- Send network requests.
- Write files or mutate objects.

For example, `lay_so_du(account_id)` may return different numbers at two points in time even when `account_id` is unchanged. To model this as a mathematical function, include **state or time** in the input:

\[
\operatorname{balance}(\text{account\_id},\text{state})=\text{amount}.
\]

This mindset helps separate **pure functions** from **stateful or side-effecting operations**, making systems easier to test and reason about.

## 13. Function Composition in Data-Processing Pipelines

Suppose a sensor sends temperature as a string. The system needs to:

1. Parse the string into a number.
2. Check that the number is finite and physically meaningful per policy.
3. Convert from Celsius to Kelvin.
4. Assign a label for reporting.

~~~mermaid
flowchart LR
    I["String '25.0'"] --> P["parse: string to Celsius"]
    P --> V["validate: check valid domain"]
    V --> K["to_kelvin: C + 273.15"]
    K --> L["label: classify"]
    L --> O["Report label"]
~~~

An illustrative implementation:

~~~python
import math

def parse_celsius(text: str) -> float:
    """Convert numeric string to degrees C."""
    value = float(text)  # May raise ValueError
    if not math.isfinite(value):
        raise ValueError("Temperature must be finite")
    return value

def validate_celsius(value: float) -> float:
    """Reject values below absolute zero."""
    if value < -273.15:
        raise ValueError("Below absolute zero")
    return value

def to_kelvin(value: float) -> float:
    return value + 273.15

def label_kelvin(value: float) -> str:
    if value < 290:
        return "lanh"
    if value <= 310:
        return "on_dinh"
    return "nong"

def process(text: str) -> str:
    celsius = parse_celsius(text)
    checked = validate_celsius(celsius)
    kelvin = to_kelvin(checked)
    return label_kelvin(kelvin)

print(process("25.0"))   # on_dinh
print(process("45.0"))   # nong
~~~

In this pipeline, each step has an **input/output contract**. If the string is `"unknown"`, the parsing step fails. If the value is below −273.15 °C, the validation step rejects it. When the data is valid, it flows through all steps.

The **label_kelvin** function loses information: many different temperatures receive the same label. Hence one cannot recover the exact initial value from the `"on_dinh"` label. This is an example of **composition containing a non-injective step**.

The thresholds 290 K and 310 K are illustrative classification examples, not safety thresholds or medical standards.

## 14. Connections to Data Structures and Databases

### 14.1. Lookup Maps and Unique Keys

A **dictionary/map** structure can store a mapping from keys to values. If each key has a single current value, key lookup behaves like a function:

\[
f(\text{user\_id})=\text{email}.
\]

In relational databases, a **primary key** uniquely identifies each record. An attribute is functionally dependent on a key if each key value determines exactly one attribute value in any constraint-satisfying database state.

Example:

~~~text
student_id -> student_name
student_id -> enrollment_date
~~~

This notation describes **functional dependencies** in schema design; it does not mean a student's name can never change over time. Dependencies hold within **each valid snapshot of the table**; when history must be preserved, the model can add timestamps or versions.

### 14.2. Not Every Relation Is Single-Valued

A learner can enroll in **many** classes. The relation:

~~~text
student_id -> class_id
~~~

is not a functional dependency in general, because one `student_id` may appear with multiple `class_id` values. We can model this as:

- A mapping from `student_id` to a **set** of `class_id` values—a collection-returning function.
- A many-to-many relation stored in a join table with appropriate keys.
- A function looking up an enrollment by composite key \((student\_id,class\_id)\).

Choosing the model affects data storage, queries, and algorithms. Do not confuse "an API call happens to return one row" with "the business relation is inherently one-to-one".

### 14.3. Composing Queries

Suppose we want the class name for a given registration:

\[
\text{registration\_id}
\xrightarrow{f}
\text{class\_id}
\xrightarrow{g}
\text{class\_name}.
\]

The composite lookup \(g\circ f\) yields a result only when:

1. The registration ID exists.
2. The registration record contains a valid class ID.
3. The class ID is found in the class table per the data contract.

If a foreign key is broken or a record was deleted, the composition **fails** unless the design defines an explicit error result. In real databases, this relates to **referential integrity constraints**, transactions, and missing-data handling.

## 15. Connections to Algorithms, Operating Systems, and Networks

### 15.1. Composition and Complexity

Consider \(h=g\circ f\). Suppose computing `f` takes \(T_f(n)\) steps on input size `n`, produces an output of size `m`, and computing `g` takes \(T_g(m)\) steps. The total cost has the form:

\[
T_h(n)=T_f(n)+T_g(m(n))+\text{data-transfer overhead}.
\]

One cannot naively assume every composition takes `O(1)` time. For instance:

- `f` sorts `n` records: typically \(O(n\log n)\).
- `g` scans the sorted records: \(O(n)\).
- The composition costs \(O(n\log n)\) if no other cost dominates.

Conversely, if `f` filters `n` elements down to `m` elements and `g` takes \(O(m^2)\), the total cost may be \(O(n+m^2)\). One must know how `m` depends on `n` to express the bound in terms of `n`.

For memory, if `f` materializes `m` elements for `g`, space may increase by \(O(m)\). A **lazy/streaming** pipeline can avoid holding all intermediate data, though not every algorithm supports streaming.

### 15.2. Total Functions and Error States

A function reading a resource from disk is not merely "input path, output contents". It can fail because:

- The file does not exist.
- The caller lacks permissions.
- The file is concurrently modified.
- Disk or filesystem errors occur.

Likewise, a network API call can time out, return malformed data, or leave uncertain whether it was processed. Thus a real pipeline must compose **both success values and error paths**, instead of assuming every transformation is defined on all inputs.

A simple contract might be:

~~~text
read_file : Path -> Result[Bytes, FileError]
decode    : Bytes -> Result[Text, DecodeError]
parse     : Text -> Result[Record, ParseError]
~~~

To compose these three steps, you cannot pass a `Result[Bytes, FileError]` directly into `decode(Bytes)`. You must unwrap the **success value** or **propagate the error**. Techniques like exception handling, `Option/Maybe`, `Result/Either`, and error-handling combinators model this cleanly.

### 15.3. Composition Does Not Guarantee Concurrency Safety

Suppose step `f` reads "remaining seats" and step `g` confirms a booking. Even when both individual steps are written correctly, **state can change in between** due to another process. Mathematical composition does not automatically acquire locks or transactions.

An invariant such as "booked seats never exceed capacity" must be enforced via atomic updates in the database or coordination layer, alongside race-condition tests. This illustrates the link between **function rules**, **operating system state**, **networks**, and **data consistency**.

## 16. Testing Functions and Composition

Good tests derive from **domains and ranges**, not merely a few inputs that "happen to work".

### 16.1. Four Test Categories

| Category | Question | Example |
| --- | --- | --- |
| **Typical inputs** | Does the function return the right result inside the normal domain? | \(f(4)=2\) for \(f(x)=\sqrt{x}\) |
| **Boundary points** | Does it accept allowed endpoints properly? | \(f(0)=0\) is valid |
| **Out-of-domain** | How does the function handle invalid inputs? | \(f(-1)\) is rejected over real numbers |
| **Composition** | Is the previous step's output valid for the next step? | \(g(f(5))\) undefined when \(g(t)=1/(t-2)\), \(f(x)=\sqrt{x-1}\) |

### 16.2. Property Testing

Beyond checking specific values, we can test **mathematical properties**:

- For all `x` in the domain of \(f(x)=x^2\) over reals, \(f(x)\ge0\).
- For all real `x`, \(f(x)=2x+1\) is injective.
- For `x` in the domain of \(g\circ f\), the composite output matches applying `f` then `g`.
- For a bijective function, \(f^{-1}(f(x))=x\) on the domain of `f`.
- For a fee function specified on non-negative integers, the output is non-negative.

These can be automated **property-based tests**, yet finite testing **does not replace general proof**. With real numbers represented as floats, algebraic identities exact in math may incur rounding error; use an appropriate tolerance policy rather than exact equality everywhere.

### 16.3. Testing Boundary Points of a Composite Function

For \(g(f(x))=1/(\sqrt{x-1}-2)\):

| x | Status | Reason |
| --- | --- | --- |
| 0 | Invalid | Square root of a negative number |
| 1 | Valid, result \(-1/2\) | Root is 0, denominator is −2 |
| 4 | Valid | Root is \(\sqrt3\), denominator non-zero |
| 5 | Invalid | Output of `f` is 2, making `g`'s denominator 0 |
| 6 | Valid | Root is \(\sqrt5\), denominator non-zero |

A system should test **right at excluded points** and adjacent points when numerical precision affects results.

## 17. Common Misconceptions

| Misconception | Correct distinction |
| --- | --- |
| "A function is just a formula." | A function can also be a lookup table, algorithm, or piecewise rule; domain and codomain must be known. |
| "Codomain and range are always the same." | Range is the set of actually attained outputs, which can be a proper subset of the codomain. |
| "Two inputs having the same output means it's not a function." | It can still be a function; it is merely not injective. |
| "One input having two outputs is still a function." | Not a single-valued function unless extra information distinguishes the results. |
| "Find the domain by plugging in a few numbers." | Solve all constraints arising from operations and the input domain. |
| "The range of x² is always \([0,\infty)\)." | Depends on the domain; on \(\{-2,0,1\}\) it is only \(\{0,1,4\}\). |
| "\(g\circ f\) means apply g then f." | Notation \(g(f(x))\): `f` first, `g` second. |
| "The domain of composition is \(D_f\cap D_g\)." | Must require \(x\in D_f\) and \(f(x)\in D_g\). |
| "Simplifying the formula restores excluded points." | The domain of the original expression must be preserved. |
| "A function has an inverse if you can solve y=f(x)." | Requires a **unique** solution covering the entire codomain for a total inverse. |
| "A program function returns the same value for the same arguments." | Stateful functions reading time/network can vary; state and side effects must be modeled. |
| "A data type is identical to the domain." | Types are usually broader than valid business domains; consider exceptions, missing data, NaN. |
| "Composing correct steps guarantees the whole pipeline is right." | Must also consider data contracts, side effects, error handling, concurrency, and runtime environment. |

## 18. Practice Exercises

### Exercise 1 — Distinguishing the Three Sets

Given:

\[
f:\{-2,-1,0,1,2\}\to\{0,1,2,3,4,5\},\qquad f(x)=x^2.
\]

State the **domain**, **codomain**, and **range**. Is the function injective? Is it surjective onto the declared codomain?

### Exercise 2 — Domain of a Rational Function

Find the domain of:

\[
f(x)=\frac{x+4}{x^2-9}.
\]

### Exercise 3 — Domain with Square Root and Logarithm

Find the domain of:

\[
g(x)=\sqrt{x+2}+\ln(5-x).
\]

### Exercise 4 — Domain of Root of a Fraction

Find the domain of:

\[
h(x)=\sqrt{\frac{x-2}{x+1}}.
\]

### Exercise 5 — Range on an Interval

Given \(f(x)=(x-1)^2\) with \(x\in[-1,3]\). Find the range. If `x` is restricted to \(\{-1,1,3\}\), how does the range change?

### Exercise 6 — Non-Commutative Composition

Given \(f(x)=3x+1\) and \(g(x)=x^2\), for real `x`. Compute:

1. \((g\circ f)(x)\).
2. \((f\circ g)(x)\).
3. Are the two composite functions identical? Find an `x` giving different outputs.

### Exercise 7 — Domain of Composition

Given:

\[
f(x)=\sqrt{x+1},\qquad g(t)=\frac1{t-3}.
\]

Find the formula and domain of \(g\circ f\).

### Exercise 8 — Validity of a Mapping

Given relation \(R=\{(a,1),(b,2),(b,3),(c,1)\}\). Is `R` a function from \(A=\{a,b,c\}\) to \(\{1,2,3\}\)? Modify the relation in one way to make it a function.

### Exercise 9 — Inverse Function

Consider \(f:\mathbb R\to\mathbb R,\ f(x)=5x-10\).

1. Prove `f` is bijective.
2. Find the inverse function.
3. Verify both compositions \(f^{-1}\circ f\) and \(f\circ f^{-1}\).

### Exercise 10 — Pipeline Problem

A service receives product quantity as a string, converts it to an integer, checks quantity \(\ge0\), and multiplies by unit price 15 currency units.

Describe:

1. Input and output of each step.
2. What happens if the string is `"abc"`, `"-2"`, or `"3.5"`?
3. Why should parsing errors not be replaced by 0 without a business rule?
4. If the unit price comes from a changing API, what extra input is needed to model the result as a mathematically well-defined function?

### Exercise 11 — Complexity Comparison

A workflow has `f` filtering `n` records to `m` records in \(O(n)\), and `g` sorting `m` records in \(O(m\log m)\). State the total cost in terms of `n` and `m`. Given \(m\le n\), derive an upper bound in terms of `n`.

### Exercise 12 — Real-World Modeling

An application maps **learner ID → list of courses**. Each learner can have multiple courses.

1. Can this be a function if **the output is the entire list**?
2. If the output is changed to "a single course ID", is the relation still a function?
3. If the same learner ID yields different lists at two times, what must be added to the model?

## 19. Solution Hints

**Exercise 1.** Domain \(\{-2,-1,0,1,2\}\). Codomain \(\{0,1,2,3,4,5\}\). Range \(\{0,1,4\}\). Not injective because \(f(-1)=f(1)=1\). Not surjective because 2, 3, and 5 in the codomain are never attained.

**Exercise 2.** Denominator \(x^2-9=(x-3)(x+3)\ne0\); hence \(D_f=\mathbb R\setminus\{-3,3\}\).

**Exercise 3.** Require \(x+2\ge0\) and \(5-x>0\), giving \(D_g=[-2,5)\).

**Exercise 4.** Require \(x\ne-1\) and \((x-2)/(x+1)\ge0\). Testing signs at \(-1,2\) gives \(D_h=(-\infty,-1)\cup[2,+\infty)\).

**Exercise 5.** On \([-1,3]\), minimum 0 at `x=1` and maximum 4 at `x=-1` or `x=3`; range \([0,4]\). On \(\{-1,1,3\}\), range is only \(\{0,4\}\).

**Exercise 6.** \(g(f(x))=(3x+1)^2\); \(f(g(x))=3x^2+1\). At `x=1`, they give 16 and 4, so they are not equal.

**Exercise 7.** \((g\circ f)(x)=1/(\sqrt{x+1}-3)\). Require \(x\ge-1\) and \(\sqrt{x+1}\ne3\), i.e., \(x\ne8\). Domain \(D_{g\circ f}=[-1,+\infty)\setminus\{8\}\).

**Exercise 8.** Not a function because `b` maps to both 2 and 3. Dropping \((b,3)\) leaves \(\{(a,1),(b,2),(c,1)\}\), giving each input in `A` a unique output.

**Exercise 9.** If \(5x_1-10=5x_2-10\) then \(x_1=x_2\): injective. For any real `y`, choosing \(x=(y+10)/5\) yields `y`: surjective. Thus \(f^{-1}(y)=(y+10)/5\). Both compositions return the respective identity.

**Exercise 10.** Step 1 parses valid strings to integers; step 2 checks non-negative integer; step 3 multiplies by 15. `"abc"` and `"3.5"` are invalid if decimal integer syntax is required; `"-2"` parses yet violates the business domain. Replacing errors with 0 conflates genuine zero quantity with malformed input. If unit price comes from an API, include the applied price or price-table version/state at a defined timestamp.

**Exercise 11.** Cost \(O(n+m\log m)\). Since \(m\le n\), an upper bound is \(O(n\log n)\) for large `n`. When `m` is much smaller than `n`, expressing in `n` and `m` reflects cost more accurately.

**Exercise 12.** (1) Yes: each learner ID is assigned **one result list/set** at a defined state. (2) Not in general, because one learner can correspond to multiple course IDs without a selection rule. (3) Include timestamp or data state in the input, e.g., \(f(\text{student\_id},\text{snapshot})\).

## 20. Self-Check List

Before using or composing functions, ask:

- [ ] Is the **domain** explicitly stated?
- [ ] Are **codomain** and **actual range** being confused?
- [ ] For **every valid input**, does the function have a unique result under the model?
- [ ] What domain restrictions arise from divisions, roots, logarithms, and conditional branches?
- [ ] If the domain is restricted, does the range change?
- [ ] Does composition apply the **inner function first, outer function second**?
- [ ] Does each step's output lie in the valid domain of the next step?
- [ ] Are excluded points preserved after algebraic simplification?
- [ ] Is an inverse truly needed, and has **bijectivity** been checked?
- [ ] Are data type and valid business domain validated separately?
- [ ] Do side effects, missing data, timeouts, or mutable state affect the function's meaning?
- [ ] Have the complexity and memory of the full chain been estimated in terms of input and intermediate sizes?

## 21. Summary

A **function** describes a rule mapping each input in its domain to exactly one output. The **domain** specifies valid inputs; the **codomain** is the declared output set; the **range** is the set of outputs actually attained. These three concepts prevent confusion in mathematical proofs, data modeling, and program specifications.

**Composition** \(g\circ f\) applies `f` then `g`; its core condition is that **f's output must be valid for g**. Composition is associative yet not commutative in general, can change domains when reversed, and does not automatically handle exceptions or system state.

In computer science, functional thinking appears at every level: from arithmetic expressions, typed functions, processing pipelines, and data-structure mappings to database queries and network interactions. Checking the **input → transformation → output contract** makes programs more correct, testable, and easier to reason about as systems scale.
