# Function composition and well-definedness

A problem often transforms data across multiple steps: the input is normalized, the normalized result is passed into a calculation, and then the result is converted into an output format. In mathematics, such a chain of transformations is described by **function composition**. For the composition to be well-defined, the output of the preceding step must belong to the domain accepted by the following step. Therefore, determining the conditions of well-definedness is an integral part of constructing a function composition.

In the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, functions describe the assignment of inputs to outputs and serve as tools for modeling transformations in algorithms. This lesson belongs to the **Functions** chapter, focusing on composition notation, the domain of a composition, compatibility conditions between functions, and how to find the domain when an expression involves roots, denominators, or restricted operations.

After this lesson, you will be able to:

- Read and write the composition `g∘f` in the correct order of execution.
- Determine the conditions under which two functions can be composed.
- Find the domain of a composition by examining the domain of the inner function and the condition for the output to be accepted by the outer function.
- Distinguish the domain, codomain, and image/range of a function.
- Handle conditions involving radicals, denominators, logarithms, and partial functions during composition.
- Explain associativity, non-commutativity, and the role of the identity function.
- Apply function composition to model a processing pipeline in computer science.

## 1. Review of domain and codomain

A function `f:A→B` assigns to each element `x∈A` exactly one element `f(x)∈B`.

- **Domain** A is the set of allowed inputs that can be passed into the function.
- **Codomain** B is the set declared as containing the outputs.
- **Image/range** `f(A)={f(x) | x∈A}` consists of the outputs actually achieved; this set is a subset of B.

One must not confuse the codomain with the image/range. For example, the function:

\[
f:\mathbb{R}\to\mathbb{R},\qquad f(x)=x^2
\]

has domain `ℝ`, codomain `ℝ`, yet its image/range is `[0,∞)`. The output of f is never negative even though the codomain contains negative numbers.

### Total functions and partial functions

In the definition of a function `f:A→B`, every element of A must have exactly one output in B. This is a total function on A.

When working with expressions, we also frequently encounter rules defined only on part of an input set. For example:

\[
g(x)=\frac{1}{x-2}
\]

is undefined at `x=2`. We can view g as the function:

\[
g:\mathbb{R}\setminus\{2\}\to\mathbb{R}.
\]

Such a function is total on the restricted domain `ℝ\{2}`. When speaking of a partial function, we usually emphasize that the original rule does not accept every value in a larger set, such as all of ℝ.

The domain must be explicitly stated or derived from the conditions of the expression. This is the first step before composing functions.

## 2. What is function composition?

Given two functions:

\[
f:A\to B,\qquad g:B\to C.
\]

The **composition** of g with f, denoted `g∘f`, is the function from A to C defined by:

\[
\boxed{(g\circ f)(x)=g(f(x)).}
\]

We perform f first, and then use the result `f(x)` as the input to g. Therefore, in the notation `g∘f`, the function on the right is executed first.

Diagram:

```mermaid
flowchart LR
    A[Đầu vào x thuộc A] --> B[f: A → B]
    B --> C[Giá trị f(x) thuộc B]
    C --> D[g: B → C]
    D --> E[Đầu ra g(f(x)) thuộc C]
```

For example, let:

\[
f(x)=2x+1,\qquad g(u)=u^2.
\]

Then:

\[
(g\circ f)(x)=g(2x+1)=(2x+1)^2.
\]

We take x, compute `2x+1` first, and then square the result.

### Distinguishing `g∘f` and `f∘g`

If both compositions are defined, we have:

\[
(g\circ f)(x)=g(f(x)),\qquad
(f\circ g)(x)=f(g(x)).
\]

The two expressions are usually different. With `f(x)=2x+1` and `g(x)=x²`:

\[
(g\circ f)(x)=(2x+1)^2,
\]

whereas:

\[
(f\circ g)(x)=2x^2+1.
\]

At `x=1`, the values are 9 and 3, respectively. Thus function composition in general **is not commutative**:

\[
g\circ f\ne f\circ g.
\]

## 3. Conditions for a composition to be well-defined

For two total functions:

\[
f:A\to B,\qquad g:C\to D,
\]

we can define `g∘f` on all of A if every output of f is a valid input of g:

\[
\boxed{f(A)\subseteq C.}
\]

If the codomain of f coincides with the domain of g (`B=C`), this condition is automatically satisfied. This is the familiar presentation:

\[
A\xrightarrow{f}B\xrightarrow{g}D,
\qquad g\circ f:A\to D.
\]

If `B` is not equal to `C`, the composition can still be defined on all of A when the actual image `f(A)` lies inside C. What is essential is that the actual outputs of f are accepted by g.

### When the outer function is defined on only part of a domain

Suppose f has domain A, while g is defined only on set C. Then the composition is defined only for those x satisfying both conditions:

1. x belongs to the domain of f.
2. `f(x)` belongs to the domain of g.

The exact domain of the composition is:

\[
\boxed{D_{g\circ f}=\{x\in D_f\mid f(x)\in D_g\}.}
\]

Where `D_f` and `D_g` are the domains of f and g, respectively. This set can be written using the preimage:

\[
D_{g\circ f}=D_f\cap f^{-1}(D_g),
\]

where `f⁻¹(D_g)` here is the preimage of the set D_g under f, not necessarily the inverse function of f.

If f and g are both total functions on their declared domains and `f(D_f)⊆D_g`, the composition is a total function on `D_f`. Otherwise, the domain of the composition is the subset determined by the formula above.

## 4. How to find the domain of a composition

To find the domain of `g(f(x))`, follow this order:

1. Find the condition for the expression `f(x)` to be defined.
2. Find the valid input domain of g.
3. Substitute `f(x)` into the input condition of g.
4. Combine the condition from step 1 and step 3.
5. Solve the system of conditions and write the domain in set or interval notation.

Do not inspect only the outer expression g. If f is undefined at a value x, the composition is also undefined at x even if a subsequent algebraic simplification makes the expression look valid.

### Example 1: squaring then taking the square root

Let:

\[
f:\mathbb{R}\to\mathbb{R},\quad f(x)=x^2-1,
\]

and:

\[
g:[0,\infty)\to\mathbb{R},\quad g(u)=\sqrt{u}.
\]

The composition is:

\[
(g\circ f)(x)=\sqrt{x^2-1}.
\]

Function f is defined for all real numbers. Function g only accepts non-negative inputs, so we need:

\[
x^2-1\ge0
\quad\Longleftrightarrow\quad
x^2\ge1
\quad\Longleftrightarrow\quad
x\le-1\;\text{ or }\;x\ge1.
\]

Thus the domain of the composition is:

\[
D_{g\circ f}=(-\infty,-1]\cup[1,\infty).
\]

The output of the composition is a non-negative real number.

### Example 2: radical then dividing by an expression

Let:

\[
f(x)=\sqrt{x-1},\qquad
g(u)=\frac{1}{u-2}.
\]

We have:

\[
(g\circ f)(x)=\frac{1}{\sqrt{x-1}-2}.
\]

First condition from the radical:

\[
x-1\ge0\quad\Longleftrightarrow\quad x\ge1.
\]

Second condition from the denominator:

\[
\sqrt{x-1}-2\ne0
\quad\Longleftrightarrow\quad
\sqrt{x-1}\ne2
\quad\Longleftrightarrow\quad x\ne5.
\]

Combining the two conditions, the domain is:

\[
\boxed{D_{g\circ f}=[1,\infty)\setminus\{5\}.}
\]

The point `x=5` must be excluded even though the radical is still defined there, because the output of f equals 2 and g does not accept input 2.

### Example 3: squaring then taking the logarithm

Let:

\[
f(x)=x^2-4,\qquad g(u)=\ln u.
\]

The natural logarithm is defined only for `u>0`, so:

\[
x^2-4>0
\quad\Longleftrightarrow\quad
x<-2\;\text{ or }\;x>2.
\]

Therefore:

\[
D_{g\circ f}=(-\infty,-2)\cup(2,\infty).
\]

The two endpoints are not included because at `x=−2` or `x=2`, the argument of the logarithm is 0.

## 5. Well-definedness conditions of common operations

When composing functions, the inner expression may be passed into an operation with a restricted domain. The basic rules over real numbers:

| Expression | Well-definedness condition |
|---|---|
| `1/h(x)` | `h(x) ≠ 0` |
| `√h(x)` | `h(x) ≥ 0` |
| `ⁿ√h(x)` with n even | `h(x) ≥ 0` |
| `ⁿ√h(x)` with n odd | All real values of `h(x)` |
| `ln(h(x))` or `log(h(x))` | `h(x) > 0` |
| `arcsin(h(x))`, `arccos(h(x))` | `−1 ≤ h(x) ≤ 1` |
| `tan(h(x))` | `cos(h(x)) ≠ 0` |

The conditions must be applied to the argument after substituting the expression of the inner function. If there are multiple restricted operations, all conditions must be combined.

### Example with multiple simultaneous conditions

Consider:

\[
h(x)=\frac{\sqrt{2x+1}}{x-3}.
\]

We need:

\[
2x+1\ge0\quad\Longrightarrow\quad x\ge-\frac12,
\]

and:

\[
x-3\ne0\quad\Longrightarrow\quad x\ne3.
\]

Thus:

\[
D_h=\left[-\frac12,\infty\right)\setminus\{3\}.
\]

If h is the inner function of an outer function, we must also check whether the output h(x) belongs to the domain of the outer function.

## 6. Composition of multiple functions

Given the functions:

\[
f:A\to B,\qquad g:B\to C,\qquad h:C\to D.
\]

We can compose the three functions:

\[
(h\circ g\circ f)(x)=h(g(f(x))).
\]

The order of execution is f first, g next, and then h. For the composition to be defined on all of A, each output must belong to the domain of the next step.

For example, let:

\[
f(x)=x+1,\quad g(u)=u^2,\quad h(v)=\sqrt v.
\]

Then:

\[
(h\circ g\circ f)(x)=\sqrt{(x+1)^2}.
\]

Because `(x+1)²≥0` for every real x, the composition is defined on all of `ℝ`. The value can be written as `|x+1|`, but remember that this is the result of the entire chain of transformations.

### Composition is associative

When the domains and codomains are compatible, composition is associative:

\[
\boxed{h\circ(g\circ f)=(h\circ g)\circ f.}
\]

Indeed, for every x in the common domain:

\[
\begin{aligned}
\big(h\circ(g\circ f)\big)(x)
&=h\big((g\circ f)(x)\big)\\
&=h(g(f(x)))\\
&=\big((h\circ g)\circ f\big)(x).
\end{aligned}
\]

Both parenthesizations yield the same chain of function applications. Associativity allows grouping transformation steps in a convenient way without changing the result.

However, when functions are partial expressions, one must ensure both sides are evaluated on the same valid domain. A choice of parenthesization must not arbitrarily introduce an input where one step is undefined.

### Identity function

For a set A, the **identity function** `id_A:A→A` is defined by:

\[
id_A(x)=x.
\]

The identity function does not change its input. For a function `f:A→B`:

\[
f\circ id_A=f,\qquad id_B\circ f=f.
\]

The identity function plays the role of the identity element for function composition when domains and codomains match.

## 7. Composition is not necessarily invertible

A composition can lose information. For example, the squaring function `f(x)=x²` sends both x and −x to the same value:

\[
f(2)=4=f(-2).
\]

Hence f is not injective on ℝ and does not have a two-sided inverse on all of ℝ. A chain of functions can lose information at one step, making it impossible to recover the input from the final output alone.

If every function in the chain has an inverse on appropriate domains, we can reverse the order of steps to construct the inverse of the composition. For bijective functions `f:A→B` and `g:B→C`:

\[
(g\circ f)^{-1}=f^{-1}\circ g^{-1}.
\]

Reversing the order is necessary: to go back from C to A, we invert g first and only then invert f.

## 8. Simplifying expressions and the original domain

An algebraic transformation may make an expression shorter, but it does not automatically restore points that were excluded from the original domain.

Consider:

\[
f(x)=\frac{x^2-1}{x-1}.
\]

Factor the numerator:

\[
f(x)=\frac{(x-1)(x+1)}{x-1}=x+1,
\]

but the simplification is valid only when `x≠1`. Therefore the original function has domain:

\[
D_f=\mathbb{R}\setminus\{1\},
\]

not all of ℝ. The simplified expression `x+1` is meaningful at 1, yet the original function has no value there.

This is also important when simplifying a composition. For example, if an inner function is undefined at x=1, the expression after substitution and simplification must still retain the condition `x≠1`.

A safe rule is to write down the domain before transforming, and then carry all of those conditions through to the final result.

## 9. Applications of composition in computer science

### Data processing pipelines

A data processing pipeline can be modeled using functions:

\[
raw\xrightarrow{clean}cleaned
\xrightarrow{validate}valid
\xrightarrow{transform}output.
\]

If `clean` takes raw data and returns cleaned data, `validate` accepts only valid cleaned data, and `transform` accepts validated data, the entire workflow is:

\[
transform\circ validate\circ clean.
\]

The composition condition requires the output of `clean` to belong to the input domain of `validate`, and the output of `validate` to belong to the input domain of `transform`. If a step can reject data, one must explicitly model the error result or restrict the input domain of the next step.

### Data types and composition

The output type of a function can be viewed as the domain that the next step needs to receive. For example:

```text
parse   : Text -> ParsedRecord
validate: ParsedRecord -> ValidRecord
score   : ValidRecord -> Number
```

The processing chain `score ∘ validate ∘ parse` is type-valid because the output of each step matches the input of the next step. If `parse` returns a type different from what `validate` accepts, we need an adapter step or a suitable function definition before composing.

### Functions that can fail

In software, a processing step may fail due to invalid data, network errors, or lack of permissions. Then the function can be modeled as:

\[
f:A\to B\cup\{Error\},
\]

or return a result type such as `Result<B, Error>`. The next step must be defined for both the success case and the error case, or be applied only when the result is a success. This corresponds to the domain condition of composition: an error value must not be passed into a function that only accepts values of type B.

### Unit conversion functions

Suppose `c(x)=x-32` converts a Fahrenheit temperature to its offset from 32, and `k(u)=5u/9` converts that offset to Celsius. Then:

\[
(k\circ c)(x)=\frac{5(x-32)}{9}.
\]

The composition represents the complete formula for converting Fahrenheit to Celsius. Both functions here are defined on real numbers, so the composition is also defined on ℝ.

## 10. Procedure for solving composition and domain problems

When encountering a `g∘f` problem, solve it in this sequence:

1. **Write each function:** state the formula, domain, and codomain if known.
2. **Determine the order:** in `g∘f`, compute f first and then compute g.
3. **Check compatibility:** does the output of f belong to the domain of g?
4. **Substitute expressions:** write `g(f(x))` with clear parentheses.
5. **Formulate conditions:** combine the domain of f with the condition for `f(x)` to be a valid input of g.
6. **Solve conditions:** handle inequalities, nonzero denominators, radicals, logarithms, or other conditions.
7. **Check boundaries:** test endpoints, points that make denominators zero, and excluded points.
8. **Preserve the original domain:** after simplifying, do not re-add points that were excluded from the original expression.
9. **Conclude:** clearly state the composite formula along with its domain.

| Question | What to check |
|---|---|
| Which function is executed first? | The function on the right of the composition symbol |
| Which set does the output of the inner function belong to? | The actual image/range or declared codomain |
| Which inputs does the outer function accept? | The domain of the outer function |
| Is there a denominator? | The denominator must be nonzero |
| Is there an even-index radical? | The expression under the radical must be non-negative on ℝ |
| Is there a logarithm? | The argument must be positive on ℝ |
| Is there simplification? | Preserve the original domain conditions |

## 11. Self-check exercises

**Exercise 1 – Computing composition.** Given `f(x)=3x-2` and `g(u)=u²+1`, find `(g∘f)(x)` and `(f∘g)(x)`. Show that the two expressions are not equal using a specific value of x.

**Exercise 2 – Compatibility condition.** Given `f:ℝ→ℝ`, `f(x)=x²+1` and `g:[1,∞)→ℝ`, `g(u)=√(u-1)`, is the composition `g∘f` defined on all of ℝ? Write the formula and the domain.

**Exercise 3 – Radicals.** Given `f(x)=2x-3` and `g(u)=√u`, find the formula and domain of `g∘f`.

**Exercise 4 – Denominators.** Given `f(x)=x²` and `g(u)=1/(u-4)`, find the domain of `g∘f`; explain why two values of x must be excluded.

**Exercise 5 – Logarithms.** Given `f(x)=5-x²` and `g(u)=ln u`, find the domain of `g∘f` and explain why the boundary points are not included.

**Exercise 6 – Associativity.** For functions with compatible domains and codomains, prove `h∘(g∘f)=(h∘g)∘f` by evaluating both sides at an arbitrary input.

**Exercise 7 – Domain after simplification.** Consider `f(x)=(x²-9)/(x-3)`. Simplify the expression and write down the domain of the original function. Why cannot `x=3` be added to the domain after simplification?

**Synthesis exercise:** A pipeline consists of three functions: `clean` removes leading and trailing whitespace from a string; `parse` converts a string into a real number if the string has valid numeric syntax; `reciprocal` returns the multiplicative inverse of the input number. Model the input and output types of each step, write the composition in the correct order, describe the condition for the entire pipeline to return a valid real number, and identify two kinds of inputs that prevent the pipeline from completing. Explain how to represent error cases so that the next step does not mistakenly accept an invalid value.

Function composition describes a chain of transformations as a single expression. When determining the domain of that chain, check each step in the right order: the input must be valid for the inner function, and then the result of the inner function must be accepted by the outer function. Keeping these conditions clear prevents formulas, data models, and algorithms from using inputs outside their domains.
