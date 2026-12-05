# Specifying data transformations mathematically as functions

In the **Computer Science Mathematical Foundations** module, functions provide a mathematical model to describe how an input value is mapped to an output value. When building a data-processing program, we need to state clearly what kind of data the function accepts, which values are allowed, what result it returns, and which properties it must preserve. **Specifying data transformations mathematically as functions** helps turn business requirements into a mapping with a verifiable domain, codomain, conditions, and results.

## 1. Modeling transformations as functions

A function `f` from set `D` to set `C` is denoted:

```text
f: D → C
```

Where:

- `D` is the **domain**: the set of inputs on which the function is defined.
- `C` is the **codomain**: the set of values to which the result is specified to belong.
- For each `x ∈ D`, the function assigns exactly one value `f(x) ∈ C`.

The "exactly one value" condition is crucial: the same input cannot yield two different outputs within the same mathematical function. Multiple different inputs can yield the same output.

For example, converting temperature from Celsius to Fahrenheit can be described as:

```text
f: ℝ → ℝ
f(c) = 9c/5 + 32
```

For each Celsius value `c`, the function returns exactly one Fahrenheit value. Here both the domain and codomain are the set of real numbers.

In software, a data transformation usually takes a record, an object, or a data structure and returns a transformed value. It can be modeled as a function from the set of input records to the set of output records.

## 2. Identifying domain and codomain

A good specification must state the domain and codomain clearly, rather than only saying generally that the function "processes data".

For example, consider calculating price after discount. We use integers to represent money in cents to avoid floating-point errors in financial calculations:

```text
D = {(p, d) ∈ ℤ × ℤ | p ≥ 0 và 0 ≤ d ≤ 100}
C = ℤ≥0

discount: D → C
discount(p, d) = floor(p × (100 - d) / 100)
```

`p` is the original price in cents, and `d` is the integer discount percentage from `0` to `100`. The codomain is the non-negative integers.

For example, with `p = 10_001` cents and `d = 15`, the result is:

```text
floor(10_001 × 85 / 100) = 8_500 xu
```

The specification also clearly defines rounding down. If business rules require rounding to the nearest integer or another currency rule, the formula must be changed and that rule explicitly recorded.

### 2.1. The domain is not necessarily every value of the data type

A function in a program may accept a parameter of type `int`, yet not every integer is a valid input. For instance, a discount percentage has type `int` yet only accepts `0` to `100`.

Therefore one must distinguish:

- **Parameter data type:** representation bounds defined by the programming language.
- **Valid domain per specification:** the subset of values satisfying business constraints.

Writing out the valid domain explicitly avoids the misconception that the function must handle every value the data type can represent.

## 3. Specifying with preconditions and postconditions

A transformation can be described by a pair of conditions:

- **Precondition** `P(x)`: the condition the input must satisfy before calling the function.
- **Postcondition** `Q(x, y)`: the condition the result `y` must satisfy after the function processes valid input `x` successfully.

We can write the function's contract in the form:

```text
{P(x)}  y = f(x)  {Q(x, y)}
```

For the discount function above:

```text
P(p, d): p ≥ 0 và 0 ≤ d ≤ 100
Q(p, d, y):
    y = floor(p × (100 - d) / 100)
    và 0 ≤ y ≤ p
```

The precondition defines which inputs are allowed. The postcondition both describes the exact formula and states a verifiable property of the result.

### 3.1. Postconditions should be specific enough

Stating "the function returns the discounted price" is not enough to verify correctness. We need to know:

- In what unit the discount percentage is interpreted.
- What units the input and output prices use.
- According to what rule the result is rounded.
- Whether negative prices or discounts outside `0` to `100` are allowed.

The more clearly points subject to multiple interpretations are stated, the more useful the specification is to implementers and testers.

## 4. Total functions, partial functions, and handling invalid inputs

A **total function** on domain `D` is a function whose result is defined for every element in `D`.

```text
∀x ∈ D, tồn tại duy nhất y ∈ C sao cho f(x) = y
```

A **partial function** is defined only on part of the intended input set. For example, division `f(a, b) = a / b` over real numbers is undefined when `b = 0`.

In software design, there are two common ways to handle out-of-domain inputs:

1. Specify clearly that the function may only be called when the precondition is true; violating the precondition is a caller error.
2. Expand the output type to represent the failure case, such as `Option`, `Maybe`, `Result`, or `Either`.

For example, instead of describing division as a function undefined when the denominator is `0`, we can specify a total function:

```text
safeDivide: ℝ × ℝ → Result(ℝ, DivisionError)

safeDivide(a, b) =
    Ok(a / b),       nếu b ≠ 0
    Error(DivisionError), nếu b = 0
```

In this model, every pair of real numbers has a result of type `Result`. The function does not hide error cases and does not need to assume the denominator is always nonzero.

## 5. Determinism and purity

A specification can also govern how a function depends on inputs and external state.

**Determinism:** the same input under the same execution conditions always produces the same output. Mathematical functions naturally have this property; programs that use current time, random numbers, or external data need to explicitly record those values as inputs or environment state.

**Pure function:** the result depends only on input parameters and the function causes no observable side effects. A pure function does not modify external data, write files, make network calls, or mutate shared state.

For example, calculating the discounted price from `p` and `d` is a pure function if it only computes and returns the result. A function that both computes the price and writes the transaction to a database has an added side effect; the computation part and the data persistence part should be specified separately so each responsibility is easy to test.

## 6. Preserving data properties

A transformation often must preserve certain properties of the input or produce a valid output structure. These properties can be written as conditions in the postcondition.

For example, a function normalizing identifiers according to a specific convention:

```text
normalize: Identifier → Identifier
```

Let `CanonicalIdentifier` be the subset of `Identifier` consisting of identifiers already in canonical form. If the convention is to strip leading and trailing whitespace and convert ASCII letters to lowercase, we can specify that the output always belongs to `CanonicalIdentifier`:

- The result contains no leading or trailing ASCII whitespace.
- ASCII letters in the result are all lowercase.
- Characters in the middle are preserved according to the stated rule.
- Normalizing twice does not change the result: `normalize(normalize(x)) = normalize(x)`.

The last property is called **idempotence**. Since `CanonicalIdentifier ⊆ Identifier`, the result of the first call is still a valid input for the next call. This property is often useful for normalization operations: applying it once or multiple times yields the same result. The specification must define `Identifier` precisely and how Unicode is handled if the program supports multiple alphabets; one should not guess rules from the function name.

### 6.1. Some properties that can be specified

| Property | Illustrative expression | Meaning |
|---|---|---|
| Output domain | `f(x) ∈ C` | Result always belongs to the codomain |
| Order preservation | `x₁ ≤ x₂ ⇒ f(x₁) ≤ f(x₂)` | Increasing input does not decrease output |
| Idempotence | `f(f(x)) = f(x)` | Reapplying does not change the result |
| Key preservation | `key(f(x)) = key(x)` | Transformation does not change the key |
| Cardinality preservation | `|f(X)| = |X|` | Element count is preserved, when conditions hold |

Not every transformation needs all of these properties. Only include in the specification requirements that genuinely belong to the business rules or mathematical goal of the problem.

## 7. Transforming a set or a list of data

When applying a function `f` to each element of a set `X`, we obtain the image of the set under the function:

```text
f[X] = {f(x) | x ∈ X}
```

This is the set of distinct results. If two inputs give the same output, the result set contains that value only once.

For lists, the `map` operation preserves element order and count by position:

```text
map(f, [x₁, x₂, ..., xₙ])
= [f(x₁), f(x₂), ..., f(xₙ)]
```

Example:

```java
List<Integer> doubled = values.stream()
    .map(x -> 2 * x)
    .toList();
```

The specification of this transformation can state: the output list has the same length as the input; the element at index `i` equals twice the input element at index `i`; the order of elements is preserved.

### 7.1. Distinguishing `map`, `filter`, and `reduce`

Three list-processing operations are often combined, yet have different meanings:

- `map(f)`: transforms each element using a function `f`.
- `filter(P)`: keeps elements satisfying a predicate `P`.
- `reduce` or `fold`: combines elements into a single result using an aggregation operation.

For example, from a list of scores, one can use `filter` to retain valid scores, `map` to rescale them, and `reduce` to compute the sum. Each step has its own specification; combining them clarifies the data transformation flow.

## 8. Composing transformations

Given two functions:

```text
f: A → B
g: B → C
```

We can compose them into the function:

```text
g ∘ f: A → C
(g ∘ f)(x) = g(f(x))
```

The execution order is `f` first, then `g`. The output domain of `f` must match the input domain of `g`.

For example, a data ingestion pipeline may consist of:

1. `parse`: converts a string into a typed data structure.
2. `validate`: checks required fields and domain constraints.
3. `transform`: converts valid data into the internal model.

If each function has a clear domain and codomain, we can verify whether outputs of the previous step can be passed into the next step. For functions returning `Result`, the next step needs to handle both success and error cases.

Composition is associative:

```text
h ∘ (g ∘ f) = (h ∘ g) ∘ f
```

provided the domains and codomains are compatible. This property allows grouping transformation steps without changing the overall function.

## 9. Complete specification example in code

Consider the discounted price transformation, with inputs in cents and integer percentage. A Java version can express the contract explicitly via input validation:

```java
long discountedPrice(long priceCents, int percent) {
    if (priceCents < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("Invalid price or discount");
    }
    return priceCents * (100L - percent) / 100L;
}
```

Corresponding mathematical specification:

```text
Đầu vào:
    priceCents ∈ ℤ, priceCents ≥ 0
    percent ∈ ℤ, 0 ≤ percent ≤ 100

Đầu ra:
    result ∈ ℤ
    result = floor(priceCents × (100 - percent) / 100)
    0 ≤ result ≤ priceCents
```

In the code above, multiplication uses `long`; if values can be large enough that the product `priceCents × (100 - percent)` exceeds the `long` limit, one must add a precondition on the upper bound or use big-integer types / an overflow-avoidance computation strategy. A mathematical specification over integers does not automatically guarantee that every machine operation is overflow-free.

This example shows that a specification must consider both the mathematical model and the representation limits of the implementation environment.

## 10. Specifying a function with a table

For a data-processing function, the following table helps readers quickly identify the contract:

| Component | Question to answer | Example with the discount function |
|---|---|---|
| Name and purpose | What does the function do? | Compute price after discount |
| Inputs | What parameters are there? | `priceCents`, `percent` |
| Valid domain | Which values are accepted? | `priceCents ≥ 0`, `0 ≤ percent ≤ 100` |
| Codomain | What type/set does the result belong to? | Non-negative integers |
| Postcondition | What must the result satisfy? | Floor rounding formula and `result ≤ priceCents` |
| Errors | What happens when input is invalid? | Throw an error or return an error `Result` |
| Side effects | Does it modify external state? | None, if it is a pure function |

Not every function needs such a long table. For simple transformations, a mathematical definition and a sentence about the input domain may suffice; for complex business rules, a table helps avoid missing conditions.

## 11. Reviewing a specification

Before implementing or evaluating a function, check the following points:

1. **Clear domain:** are all input constraints stated?
2. **Clear codomain:** what type or value set does the result belong to?
3. **Uniqueness:** does each valid input have exactly one result according to the specification?
4. **Testable postcondition:** is the result described by a concrete formula or property?
5. **Boundary cases:** how are empty inputs, `0`, boundary values, or extremely large values handled?
6. **Errors modeled:** does the function reject invalid inputs or return a result type that can contain errors?
7. **Side effects:** does the function modify original data or external state?
8. **Compatibility under composition:** does the output of the preceding step belong to the input domain of the following step?

## 12. Common mistakes

1. **Stating only the data type without stating the valid domain:** type `int` does not say the discount percentage must lie in `0..100`.
2. **Failing to distinguish domain and codomain:** the domain describes inputs; the codomain describes where results are allowed to belong.
3. **Vague specifications regarding rounding and units:** money, time, and sizes require clear units and rounding rules.
4. **Ignoring error cases:** if an operation is undefined on some inputs, restrict the domain or expand the result type.
5. **Assuming functions in programs are always pure:** a function may read the clock, access the network, or mutate state; document if that affects the result.
6. **Overly weak postconditions:** saying "returns processed data" is insufficient to confirm correctness.
7. **Ignoring overflow and representation limits:** a formula valid on mathematical integers may not hold for machine integers.
8. **Composing incompatible functions:** the output type of the preceding function must fit the domain of the following function.

## 13. Self-check

1. In the notation `f: D → C`, what do `D` and `C` mean? Answer: `D` is the domain, `C` is the codomain.
2. Why must a function assign exactly one output to each input in the domain? Because that is the condition for a mapping relation to be a function.
3. How do preconditions and postconditions differ? Preconditions constrain inputs; postconditions describe the result when processing succeeds.
4. How can invalid inputs be represented without leaving a partial function? One can expand the codomain using `Option` or `Result` so every input has a described outcome.
5. What characteristics does a pure function have? Its result depends only on parameters and the function produces no observable side effects.
6. How does `map` differ from `filter`? `map` transforms each element; `filter` selects elements satisfying a condition.
7. In the composition `g ∘ f`, which function runs first? `f` runs first, followed by `g`.
8. Why must overflow be considered when turning a mathematical specification into code? Because machine numeric types have representation limits, so operations can exceed the domain even when the mathematical formula remains well-defined.

Specifying data transformations mathematically as functions begins by identifying inputs and outputs precisely, then adding preconditions, postconditions, and properties to preserve. When each transformation step has a clear contract, we can implement, test, prove, and compose them into a reliable data-processing pipeline.
