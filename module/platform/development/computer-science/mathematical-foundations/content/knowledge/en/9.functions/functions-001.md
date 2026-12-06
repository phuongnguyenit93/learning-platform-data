# Functions, domain, codomain, and image

A function is a rule that assigns to each input in a defined set exactly one output belonging to a target set. To describe a function completely, we need to state its **domain**, **codomain**, and mapping rule. The set of output values actually obtained is called the **image**. The codomain and the image are related, but they are not necessarily equal.

These concepts are foundational for modeling computation, data, and relations in computer science. They help determine valid inputs, bound possible results, analyze injectivity/surjectivity, and understand why an output data type may permit more values than those a program actually produces.

## 1. A function as a single-valued mapping

Let `A` and `B` be two sets. A function `f` from `A` to `B` is a relation satisfying the condition: for each element `x ∈ A`, there exists **exactly one** element `y ∈ B` such that `y = f(x)`.

We write:

\[
f:A\rightarrow B.
\]

In this notation:

- `A` is the *domain*.
- `B` is the *codomain*.
- `f` is the mapping rule.
- `f(x)` is the value of the function at input `x`.

The "exactly one" condition consists of two requirements:

1. **Existence:** every `x ∈ A` must have an output in `B`.
2. **Uniqueness:** an input cannot be assigned two different outputs at the same time.

Multiple different inputs can produce the same output. For example, `f(x)=x²` has `f(2)=4` and `f(-2)=4`. This does not violate the definition of a function, because each individual input still has exactly one result.

A relation such as `R = {(1,a),(1,b),(2,c)}` is not a function from `{1,2}` to `{a,b,c}` because the input `1` is paired with two different outputs. The relation `{(1,a),(2,a)}` is a function on the domain `{1,2}`: having two inputs map to `a` is completely valid.

## 2. Domain

The domain of a function is the set of all inputs for which the function is defined. In the notation `f:A→B`, the domain is `A`.

Example:

\[
f:\mathbb{R}\rightarrow\mathbb{R},\qquad f(x)=x^2.
\]

Here the domain is the entire set of real numbers `ℝ`, because squaring is defined for every real number.

For the expression:

\[
g(x)=\frac{1}{x-2},
\]

when considered over the real numbers, the denominator cannot be equal to 0. The natural domain of the expression is:

\[
D_g=\mathbb{R}\setminus\{2\}.
\]

We can define:

\[
g:\mathbb{R}\setminus\{2\}\rightarrow\mathbb{R},
\qquad g(x)=\frac{1}{x-2}.
\]

If a problem specifies a domain smaller than the natural domain, we must use the specified domain. For instance, with the same formula `x²`, a function with domain `[0,+∞)` is a different function from one with domain `ℝ`, even though the computation formula is the same.

The domain is not merely the values we happen to test in a program. It is the set of inputs that the specification requires the function to handle. When designing an algorithm, one must distinguish valid inputs from out-of-domain data.

## 3. Codomain

The codomain is the target set declared in the definition of a function. If:

\[
f:A\rightarrow B,
\]

then `B` is the codomain. By definition, every value `f(x)` must belong to `B`, but it is not required that every element of `B` be produced by the function.

Example:

\[
f:\mathbb{R}\rightarrow\mathbb{R},\qquad f(x)=x^2.
\]

The codomain is `ℝ`. However, `f(x)` is never negative, so negative numbers belong to the codomain but are not output values of the function.

The codomain is part of the function's specification and cannot be inferred from the formula alone. If we change the codomain from `ℝ` to `[0,+∞)`, we have a differently described mapping:

\[
f_1:\mathbb{R}\rightarrow\mathbb{R},\quad f_1(x)=x^2,
\]

\[
f_2:\mathbb{R}\rightarrow[0,+\infty),\quad f_2(x)=x^2.
\]

The two functions have the same domain and the same computation rule, but different codomains. This difference affects surjectivity, as will be seen in a later section.

## 4. Image (image/range)

The image of a function `f:A→B` is the set consisting of all values that the function actually takes as the input ranges over the domain `A`:

\[
\boxed{f(A)=\operatorname{Im}(f)=\{f(x)\mid x\in A\}}.
\]

By definition:

\[
f(A)\subseteq B.
\]

The image is always a subset of the codomain. It equals the codomain if and only if the function is surjective.

For the squaring function:

\[
f:\mathbb{R}\rightarrow\mathbb{R},\qquad f(x)=x^2,
\]

we have:

\[
\operatorname{Im}(f)=[0,+\infty).
\]

Every non-negative real number is the square of its square root, whereas no negative real number is the square of a real number. Therefore, the image is `[0,+∞)`, which is smaller than the codomain `ℝ`.

### Example with finite sets

Let:

\[
A=\{1,2,3,4\},\qquad B=\{a,b,c,d\}
\]

and let the function `f:A→B` be defined by:

\[
f(1)=a,\quad f(2)=a,\quad f(3)=c,\quad f(4)=c.
\]

Then:

- Domain: `A = {1,2,3,4}`.
- Codomain: `B = {a,b,c,d}`.
- Image: `f(A) = {a,c}`.

The two elements `b` and `d` belong to the codomain but do not belong to the image. Both inputs `1` and `2` map to `a`; both inputs `3` and `4` map to `c`.

| Input `x` | `f(x)` |
|---:|---|
| 1 | a |
| 2 | a |
| 3 | c |
| 4 | c |

## 5. Distinguishing domain, codomain, and image

The three concepts answer three different questions:

| Concept | Question | Notation in `f:A→B` |
|---|---|---|
| Domain | Which inputs are allowed? | `A` |
| Codomain | Which set are outputs specified to belong to? | `B` |
| Image | Which outputs actually occur? | `f(A) ⊆ B` |

This can be remembered using the example of the squaring function on real numbers:

\[
\underbrace{\mathbb{R}}_{\text{domain}}
\xrightarrow{\quad x\mapsto x^2\quad}
\underbrace{\mathbb{R}}_{\text{codomain}},
\qquad
\underbrace{[0,+\infty)}_{\text{image}}.
\]

A common misconception is calling the entire codomain the image. This is only true when the function is surjective. Nor should the domain be called the "set of results"; it is the set of inputs.

## 6. Image of a subset and preimage

Besides the image of the entire domain, we can also consider the image of a subset `S ⊆ A`:

\[
f(S)=\{f(x)\mid x\in S\}.
\]

For example, with `f(x)=x²` and `S=[-2,1]`, we have:

\[
f(S)=[0,4].
\]

The preimage of a subset `T ⊆ B` is the set of inputs mapped into `T`:

\[
f^{-1}(T)=\{x\in A\mid f(x)\in T\}.
\]

For example, with `f(x)=x²`, domain `ℝ`, and `T=[1,4]`:

\[
f^{-1}([1,4])=[-2,-1]\cup[1,2].
\]

The notation `f⁻¹(T)` here is the **preimage of the set `T`**. The preimage is always defined for any subset `T` of the codomain, even when `f` has no inverse function. One must not confuse the preimage with the inverse function `f⁻¹:B→A`, which exists as a function only when `f` is bijective.

## 7. Image and injectivity, surjectivity

Two properties commonly used to describe the relationship between inputs, outputs, and the image are injectivity and surjectivity.

### Injective

A function `f:A→B` is injective if two different inputs cannot have the same output. The equivalent logical form is:

\[
\forall x_1,x_2\in A,\quad
f(x_1)=f(x_2)\Rightarrow x_1=x_2.
\]

For example, `f(x)=2x` from `ℝ` to `ℝ` is injective. The function `f(x)=x²` from `ℝ` to `ℝ` is not injective because `f(2)=f(-2)` while `2≠-2`.

### Surjective

A function `f:A→B` is surjective if every element of the codomain is mapped to by at least one input:

\[
\forall y\in B,\quad\exists x\in A,\quad f(x)=y.
\]

This is equivalent to:

\[
f(A)=B.
\]

The squaring function `f:ℝ→ℝ` is not surjective because no real input produces a negative number. However, the function:

\[
g:\mathbb{R}\rightarrow[0,+\infty),\qquad g(x)=x^2
\]

is surjective because every non-negative real number has a real square root.

### Bijective

A function that is both injective and surjective is bijective. In that case, each element of the codomain has exactly one preimage. A bijective function has an inverse function from the codomain to the domain.

Example:

\[
h:[0,+\infty)\rightarrow[0,+\infty),\qquad h(x)=x^2
\]

is bijective. Its inverse function is `h⁻¹(y)=√y`.

## 8. Why is the codomain part of a function's definition?

The codomain is not just an extra set written to complete the notation. It affects whether a function is surjective and what target set an inverse function can have.

Consider the same formula `x²`:

| Function | Domain | Codomain | Image | Surjective? |
|---|---|---|---|---|
| `f(x)=x²` | `ℝ` | `ℝ` | `[0,+∞)` | No |
| `g(x)=x²` | `ℝ` | `[0,+∞)` | `[0,+∞)` | Yes |
| `h(x)=x²` | `[0,+∞)` | `[0,+∞)` | `[0,+∞)` | Yes |

Both `g` and `h` are surjective, but only `h` is injective. Therefore `h` is bijective and has an inverse function; `g` does not have an inverse as a function from `[0,+∞)` to `ℝ` because a positive output has two opposite preimages.

When specifying an API or a data transformation, stating an output type wider than the actual set of values can be intentional. For example, a function may return type `Number` while under current conditions it only produces non-negative numbers. The codomain represents the values permitted by the contract; the image describes the values that can actually arise from the rule and the input domain.

## 9. Representing functions in computer science

A mathematical function is an abstract mapping. In a program, we can represent it using a method, lambda, lookup map, or data structure, but we must check whether the representation preserves the conditions of a function.

### Lookup map on a finite domain

With a finite domain, a function can be stored as a map of input–output pairs. For example:

```java
Map<Integer, String> names = Map.of(
    1, "An",
    2, "An",
    3, "Bình",
    4, "Bình"
);
```

If the declared domain is `{1,2,3,4}`, the map above represents a function with image `{"An", "Bình"}`. The codomain can be a broader set of names, such as `String`, so not every string belongs to the image.

A `Map<K,V>` generally ensures each key has at most one value at a given time. To represent a total function from a set `A`, one must also ensure every key in `A` has a mapping. If keys are missing, the structure is representing a partial function on the existing keys, or a convention for handling missing values is needed.

### Pure functions and data types

A pure function in programming is usually understood as a function that returns a result determined by its inputs and causes no observable side effects. This idea is close to describing a mathematical mapping, but a type signature alone is not enough to prove that a function is truly total or free of side effects.

Example in Java:

```java
import java.util.function.Function;

Function<Integer, Integer> square = x -> x * x;
```

The signature `Function<Integer, Integer>` indicates that both input and output have type `Integer`. It does not say that the mathematical domain is all integers, nor does it guarantee that every input value is handled normally: the operation may overflow according to `int` semantics when using primitive types, or the function may throw an exception depending on the implementation. To model accurately, one must state the valid domain and the behavior for out-of-domain values.

### Partial functions and total functions

A mathematical function `f:A→B` is by definition total on `A`: every element in the domain has an output. A rule defined on only part of a domain is a partial function when considered on a wider domain.

For example, `1/x` is undefined at `x=0`. We have two clear ways to describe it:

- Define a total function on `ℝ\{0}` with codomain `ℝ\{0}`.
- Keep a wider application domain, but model the result with a type capable of representing failure, such as `Optional<Double>` in Java.

The important thing is not to silently treat a rule that lacks a result for some input as a total function on a domain containing that input.

## 10. How to determine domain, codomain, and image

When encountering a function, you can follow this sequence:

1. **Identify the input:** what object does the variable represent, and which values are allowed?
2. **Check the rule:** for each valid input, does the rule produce exactly one result?
3. **Choose the codomain:** which set is the result specified to belong to according to the specification?
4. **Find the image:** determine all possible results obtainable as the input ranges over the entire domain.
5. **Compare image and codomain:** if they are equal, the function is surjective; if the image is a proper subset, the function is not surjective.
6. **Check injectivity:** see whether two different inputs can produce the same output.
7. **Check the inverse function:** only conclude there is an inverse function on the entire codomain when the function is bijective.

For real-valued functions, finding the image may require solving the equation `y=f(x)` or analyzing the range of values of the expression. For finite domains, one can list the inputs and collect the distinct results.

## 11. Common misconceptions

**Confusing codomain with image.** The codomain is the designated target set; the image consists only of values actually reached. The image is always a subset of the codomain, and equals the codomain only when the function is surjective.

**Assuming each output has only one input.** The definition of a function requires each input to have exactly one output. Multiple inputs can map to the same output; the converse holds only for injective functions.

**Stating only the formula without stating the domain.** The formula `1/(x-2)` requires excluding `x=2` from the real domain. The same formula on different domains can define different functions.

**Assuming the return type determines the exact image.** A data type usually only describes a set of allowed values wider than the values the function actually produces. The image must be determined from the domain and the rule.

**Confusing preimage with inverse function.** The preimage of a subset can always be defined; an inverse function requires a bijective mapping if it is to be a function from the entire codomain back to the domain.

**Ignoring invalid inputs or failures.** A total function must have an output for every input in the domain. If a program can throw an exception or return no result, that domain and behavior must be modeled explicitly.

## 12. Self-check

1. Given `f:A→B`, how do the three sets—domain, codomain, and image—differ?
2. For `f:ℝ→ℝ`, `f(x)=x²`, determine the image and state whether the function is surjective.
3. Given `A={1,2,3}`, `B={a,b,c,d}`, and `f(1)=a`, `f(2)=a`, `f(3)=c`, what is the image? Is the function surjective?
4. Can one input map to two different outputs? Why?
5. Can two different inputs have the same output? Which property is lost if that happens?
6. Does the preimage `f⁻¹(T)` require the function `f` to be bijective?
7. Why might a `Map<K,V>` not yet represent a total function on domain `A`?
8. With the same rule `x²`, how does changing the codomain from `ℝ` to `[0,+∞)` affect surjectivity?

**Suggested answers:**

1. The domain contains valid inputs; the codomain is the specified target set; the image consists of the output values actually attained and always lies within the codomain.
2. The image is `[0,+∞)`. The function is not surjective onto `ℝ` because it does not produce negative numbers.
3. The image is `{a,c}`; the function is not surjective because `b` and `d` have no preimage. With the domain `{1,2,3}` as given, each input has exactly one value.
4. No. If one input has two different outputs, that relation does not satisfy the definition of a function.
5. Yes. In that case the function is not injective.
6. No. The preimage of `T` is defined as the set of inputs whose images belong to `T`, without needing an inverse function.
7. `Map` may be missing keys in `A`; in that case there is no value for every input in the domain.
8. The image remains `[0,+∞)`. With codomain `ℝ`, the function is not surjective; with codomain `[0,+∞)`, the function is surjective.

## Conclusion

A function `f:A→B` assigns exactly one output in `B` to each input in `A`. The domain specifies valid inputs; the codomain is the declared target set; the image consists of the outputs that actually occur and is always a subset of the codomain. This distinction determines how we evaluate surjectivity, injectivity, inverse functions, and how we model APIs or data structures. When analyzing a function, clearly state the domain, codomain, mapping rule, and image instead of relying solely on a formula or return type.
