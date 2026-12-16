# Function Composition and Input–Output Type Compatibility

In functional programming, a large problem is often solved by **small transformations with clear inputs and outputs**, then chaining them into a processing flow. We call this chaining **function composition**. This is not merely a shorthand way to write an expression; it is a tool for designing APIs that are easy to type-check, easy to test, and that reduce the need to store intermediate mutable state.

Imagine a system that receives the product code string `"  java  "`, normalizes it to `"JAVA"`, looks up its price, and formats a quote:

~~~text
"  java  "
    |
    v
strip()                  String -> String
    |
    v
"java"
    |
    v
upperCase()              String -> String
    |
    v
"JAVA"
    |
    v
lookupPrice()            String -> Optional<Money>
    |
    v
Some(Money) / None
    |
    v
formatOrExplain()        Optional<Money> -> String
~~~

An important point: having two functions does not mean they can be connected directly. **The return value of the preceding function must be compatible with the parameter type required by the following function.** For example, `String -> Integer` cannot be connected directly to `Boolean -> String` without a meaningful conversion.

This lesson belongs to the **Function Composition** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects the foundations of *pure functions, immutable data, and higher-order functions*, and lays the groundwork for understanding *Functor/Monad, lazy evaluation, side-effect handling*, as well as the trade-offs of using functional style in Java.

**Learning Outcomes**

- Read and write the notation \(g\circ f\) correctly, understanding the execution order \(f\) first, \(g\) second.
- Check composition eligibility using `A -> B`, `B -> C` types and subtyping relationships in Java.
- Use `java.util.function.Function<T,R>`, `.andThen()`, `.compose()`, and `Function.identity()` with accurate semantics.
- Distinguish between **type compatibility**, **domain validity**, and **business semantics**.
- State and verify the **identity** and **associativity** laws of composition, while understanding that they do not allow arbitrary reordering.
- Explain common errors caused by generics, boxing/unboxing, `null`, exceptions, and callbacks with side effects.
- Compose fallible steps using `Optional.map`/`flatMap` or a `Result` type with explicit errors.
- Build a self-contained Java 17 program, verify it with JUnit Jupiter tests, and practice exercises across multiple levels.

Code snippets use **Java 17**. Snippets marked *illustrating a compilation error* are examples **that must not be placed verbatim into a runnable Java file**.

## 1. The “Output of This Step Is the Input of the Next Step” Mindset

In imperative style, we might write:

~~~java
String input = "  java  ";
String stripped = input.strip();
String upper = stripped.toUpperCase(java.util.Locale.ROOT);
int length = upper.length();

System.out.println(length); // 4
~~~

This is valid and readable code. However, the three transformations can be expressed as **three separate functions**, without depending on shared variables:

~~~java
java.util.function.Function<String, String> strip = String::strip;
java.util.function.Function<String, String> upper =
    value -> value.toUpperCase(java.util.Locale.ROOT);
java.util.function.Function<String, Integer> length = String::length;

java.util.function.Function<String, Integer> pipeline =
    strip.andThen(upper).andThen(length);

System.out.println(pipeline.apply("  java  ")); // 4
~~~

Here:

~~~text
strip  : String -> String
upper  : String -> String
length : String -> Integer

pipeline : String -> Integer
~~~

The variables `stripped` and `upper` can be useful when debugging; writing as a pipeline highlights the **relationship between steps**. The two approaches are not strictly opposed: intermediate variables can be used for clarity, then encapsulated into reusable functions.

### 1.1. Why Compose Small Functions?

Small functions have:

- **A narrow contract:** one input and one output that are easy to describe.
- **Reusability:** string normalization can be used across multiple processing paths.
- **Independent testability:** test `strip`, `upper`, and `length` before testing the pipeline.
- **Controlled replaceability:** replace the formatting step without modifying parsing logic.
- **Local reasoning:** when functions are pure, results do not depend on call history.

However, splitting into dozens of poorly named functions just to “have more functions” can **make code harder to read**. Good composition requires proper types, names, semantics, and side-effect boundaries.

## 2. Mathematical Notation: What Is \(g\circ f\)?

Suppose:

\[
f:A\to B,\qquad g:B\to C.
\]

The composition \(g\circ f\) is a new function:

\[
g\circ f:A\to C,
\]

defined by:

\[
(g\circ f)(x)=g(f(x)).
\]

**The execution order is inside-out:** evaluate `f(x)` first, then pass the result to `g`. The symbol \(\circ\) is read as **“g composed with f”**, which does not mean calling `g` first.

~~~text
      f                 g
A ----------> B ----------------> C
|                                ^
|           g ∘ f                |
+--------------------------------+
~~~

### 2.1. Integer Example

Given:

\[
f(x)=x+3,\qquad g(y)=2y.
\]

Then:

\[
(g\circ f)(5)=g(f(5))=g(8)=16.
\]

Whereas:

\[
(f\circ g)(5)=f(g(5))=f(10)=13.
\]

Both operations are valid for type `Integer -> Integer`, yet **they are not equal**. Function composition is in general **not commutative**.

~~~java
java.util.function.Function<Integer, Integer> addThree = x -> x + 3;
java.util.function.Function<Integer, Integer> timesTwo = x -> 2 * x;

System.out.println(addThree.andThen(timesTwo).apply(5)); // 16
System.out.println(timesTwo.andThen(addThree).apply(5)); // 13
~~~

### 2.2. “Output Result” Differs from “Output Type”

The notation `f: A -> B` states that **the result type of f is B**. It does not assert that every value of `B` can occur, or that `g` will handle every value of `B` correctly if `g` has **preconditions not captured in the type**.

For example:

~~~text
f : String -> Integer     // f may return 0
g : Integer -> Integer    // g performs 100 / x
~~~

Even though `Integer` matches `Integer`, the pipeline can still encounter division by 0. We need to distinguish:

1. **Type compatibility:** can the compiler connect them?
2. **Domain validity:** does the result lie within the domain validly handled by the next function?
3. **Business semantics:** do the order and meaning of transformations match requirements?

## 3. Basic Type-Matching Condition

Given:

\[
f:A\to B,\quad g:C\to D,
\]

we can form \(g\circ f\) if a value of type `B` **can be validly passed** into the parameter of type `C` of `g`.

In a simple type system, we often write `B = C`. In Java, **subtyping relationships and valid conversions** exist, so the condition can be broader: the result of `f` must be **assignable/acceptable to the input** of `g` according to generic API constraints and static types.

### 3.1. Exact Type Equality

~~~java
import java.util.function.Function;

Function<String, Integer> parse = Integer::parseInt;
Function<Integer, String> label = number -> "N=" + number;

Function<String, String> describe =
    parse.andThen(label);

System.out.println(describe.apply("42")); // N=42
~~~

The output of `parse` is `Integer`; the input of `label` is also `Integer`.

### 3.2. Type Mismatch: Cannot Compose Directly

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Boolean, String> labelBoolean = b -> b ? "YES" : "NO";

// DOES NOT COMPILE:
// Function<String, String> invalid = parse.andThen(labelBoolean);
~~~

Reason: `labelBoolean` takes `Boolean`, whereas `parse` returns `Integer`.

The proper approach is to **define a meaningful transformation**:

~~~java
Function<Integer, Boolean> isPositive = x -> x > 0;
Function<String, String> valid =
    parse.andThen(isPositive).andThen(labelBoolean);

System.out.println(valid.apply("7")); // YES
~~~

Do not cast `Integer` to `Boolean` or turn every type into `Object` to “dodge the compiler”: doing so throws away the pipeline interface verification benefit.

### 3.3. Subtypes May Be Accepted

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Number, String> showNumber =
    n -> "Number=" + n;

Function<String, String> pipeline =
    parse.andThen(showNumber);
~~~

`Integer` is a subtype of `Number`; `showNumber` can accept an `Integer` value. Note that how Java **checks generic compatibility** does not mean all parameterized types are covariant; composing here works thanks to the variance signature of `Function.andThen`.

### 3.4. Type Analysis Table

| First function `f` | Second function `g` | Direct `g ∘ f`? | Reason |
| --- | --- | --- | --- |
| `String -> Integer` | `Integer -> Boolean` | Yes | `Integer` matches |
| `String -> Integer` | `Number -> String` | Yes | `Integer` can be used as `Number` |
| `String -> Number` | `Integer -> String` | Unsafe | `Number` could be `Double` |
| `String -> Optional<Integer>` | `Integer -> String` | No | Needs to handle `Optional` context |
| `String -> Integer` | `Boolean -> String` | No | Missing `Integer -> Boolean` transformation |
| `Order -> Money` | `Money -> Receipt` | Yes by type | Still must verify business logic and invariants |

**Quick check rule:** read from left to right and ask “is the value returned by the current step guaranteed to be a type accepted by the next step?”. Do not look only at **function names**.

## 4. `Function<T,R>` in Java: Functions as Values

`java.util.function.Function<T,R>` is a **functional interface** whose primary method is:

~~~java
R apply(T input);
~~~

The generic parameter `T` is the **input type**, and `R` is the **result type**.

~~~java
Function<String, Integer> count = String::length;
int n = count.apply("FP"); // 2
~~~

We can assign a lambda/method reference to a variable, pass it to another method, or return it as a value. That is the foundation of **higher-order functions**.

### 4.1. `andThen`: Execute the Current Step First

~~~java
Function<String, String> trim = String::strip;
Function<String, Integer> count = String::length;

Function<String, Integer> pipeline = trim.andThen(count);
System.out.println(pipeline.apply("  FP  ")); // 2
~~~

In the call `trim.andThen(count)`:

~~~text
input -> trim -> count -> output
~~~

`andThen(after)` can be read as: **“do myself, then do after”**.

### 4.2. `compose`: Execute the Passed-In Step First

~~~java
Function<String, String> trim = String::strip;
Function<String, Integer> count = String::length;

Function<String, Integer> pipeline = count.compose(trim);
System.out.println(pipeline.apply("  FP  ")); // 2
~~~

In `count.compose(trim)`:

~~~text
input -> trim -> count -> output
~~~

`compose(before)` can be read as: **“do before, then do myself”**.

### 4.3. Two Ways to Express the Same Operation

~~~java
Function<String, String> strip = String::strip;
Function<String, Integer> count = String::length;

Function<String, Integer> a = strip.andThen(count);
Function<String, Integer> b = count.compose(strip);

System.out.println(a.apply(" abc ")); // 3
System.out.println(b.apply(" abc ")); // 3
~~~

Mathematically, both represent \(count\circ strip\). In Java, they are **`Function` objects** created from API calls, with no requirement that `a == b` or `a.equals(b)` by object identity.

### 4.4. `andThen` and `compose` Do Not Execute Immediately

~~~java
Function<String, String> strip = String::strip;
Function<String, Integer> length = String::length;
Function<String, Integer> pipeline = strip.andThen(length);
// No input string yet, so strip/length have not run.

int result = pipeline.apply(" hi "); // Executed here.
~~~

**Constructing a function pipeline** is different from **applying the pipeline to data**. This matters when a callback performs I/O or when the pipeline is executed multiple times.

## 5. Inside-Out vs. Left-to-Right Ordering

Both notations express the same order:

~~~text
Mathematics: h(g(f(x)))
Composition: h ∘ g ∘ f
Data flow:   x -> f -> g -> h
~~~

In Java:

~~~java
Function<String, String> f = String::strip;
Function<String, String> g =
    s -> s.toUpperCase(java.util.Locale.ROOT);
Function<String, Integer> h = String::length;

Function<String, Integer> forward =
    f.andThen(g).andThen(h);

Function<String, Integer> backward =
    h.compose(g).compose(f);

System.out.println(forward.apply("  hello "));  // 5
System.out.println(backward.apply("  hello ")); // 5
~~~

### 5.1. Why Is `h.compose(g).compose(f)` Correct?

`h.compose(g)` is \(h\circ g\). Then `(h∘g).compose(f)` is \((h\circ g)\circ f\), which has the same order as \(h\circ(g\circ f)\). Do not interpret `.compose()` like `.andThen()` and reverse it by mistake.

### 5.2. Rule of Thumb

| Java | Function executed first | Function executed later |
| --- | --- | --- |
| `f.andThen(g)` | `f` | `g` |
| `g.compose(f)` | `f` | `g` |
| `f.andThen(g).andThen(h)` | `f` | `g`, then `h` |
| `h.compose(g).compose(f)` | `f` | `g`, then `h` |

When reading code in a long pipeline, draw a diagram of the **value path** instead of trying to memorize parenthesis positions.

## 6. Variance in `Function`: Why Does `Integer -> Number` Compose?

Simplified signatures from Java `Function`:

~~~java
// Default methods on Function<T,R>:
// <V> Function<T,V> andThen(
//     Function<? super R, ? extends V> after);
//
// <V> Function<V,R> compose(
//     Function<? super V, ? extends T> before);
~~~

Two intentional wildcards:

- `? super R`: the next function can accept **R or a supertype of R**.
- `? extends V`: the next function can return **V or a subtype of V**.

This is an application of the practical principle **“input is consumed, output is produced”** (*consumer super, producer extends*), commonly known as **PECS**.

### 6.1. The Next Step May Accept a Broader Type

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Number, String> label = n -> "[" + n + "]";

Function<String, String> output = parse.andThen(label);
System.out.println(output.apply("17")); // [17]
~~~

`label` accepts `Number`, so it can accept an `Integer`. This is **type-safe** without casting.

### 6.2. The Next Step Cannot Assume a Narrower Type

~~~java
Function<String, Number> choose = s ->
    s.contains(".")
        ? (Number) Double.valueOf(s)
        : Integer.valueOf(s);
Function<Integer, String> intOnly = i -> "int=" + i;

// DOES NOT COMPILE:
// Function<String, String> wrong = choose.andThen(intOnly);
~~~

The result of `choose` may be a `Double`, which cannot be passed to a function that only accepts `Integer`.

Fix according to requirements:

~~~java
Function<Number, String> anyNumber = n -> "number=" + n;
Function<String, String> safe = choose.andThen(anyNumber);
~~~

Or make **type checking** an explicit step returning `Optional<Integer>`/`Result<Integer>` if the business logic truly only accepts integers.

### 6.3. Java Generics Are Invariant in Type Arguments

Do not infer:

~~~java
// DOES NOT COMPILE:
// List<Number> numbers = new ArrayList<Integer>();
~~~

`List<Integer>` is not a subtype of `List<Number>` because it would allow adding a `Double` into a list intended only for `Integer`. The wildcards in `Function.andThen/compose` are designed to **allow safe composition when input/output match**, without changing the general invariance rule of Java generics.

## 7. Type Compatibility Does Not Replace Domain Contracts

Suppose:

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> reciprocal = n -> 100 / n;

Function<String, Integer> pipeline =
    parse.andThen(reciprocal);
~~~

The pipeline **compiles** because `Integer` matches `Integer`. However:

~~~text
pipeline.apply("5")   -> 20
pipeline.apply("0")   -> ArithmeticException
pipeline.apply("abc") -> NumberFormatException
~~~

The type condition is **necessary**, yet **not sufficient** for the composed function to be defined on every `String`.

### 7.1. Three Contracts to Evaluate

| Contract | Question | Example |
| --- | --- | --- |
| Type | Can the output of `f` be passed into `g`? | `Integer` can go into `Number` |
| Domain | Does every output lie in the domain `g` accepts? | `100 / n` requires `n != 0` |
| Semantics | Does the transformation order match policy? | Tax after discount or before? |

In systems with untrusted external data, we should encode failure boundaries into types such as `Optional`, `Result`, or validated domain objects instead of forcing every caller to remember implicit preconditions.

## 8. Identity Function (`identity`) and the Identity Law

The **identity function** on type `A` is:

\[
id_A:A\to A,\qquad id_A(x)=x.
\]

It neither modifies, adds, nor removes the meaning of a value.

For \(f:A\to B\):

\[
f\circ id_A=f
\quad\text{and}\quad
id_B\circ f=f.
\]

In other words, composing `identity` **before** or **after** a transformation does not change the result.

Java provides:

~~~java
import java.util.function.Function;

Function<String, String> id = Function.identity();
Function<String, Integer> length = String::length;

Function<String, Integer> left = id.andThen(length);
Function<String, Integer> right =
    length.andThen(Function.identity());

System.out.println(left.apply("FP"));  // 2
System.out.println(right.apply("FP")); // 2
~~~

### 8.1. The Law Holds on **Values**, Not on `Function` Objects

~~~java
Function<String, Integer> first = String::length;
Function<String, Integer> second =
    first.andThen(Function.identity());

System.out.println(first.apply("abc").equals(second.apply("abc")));
// true
~~~

There is no requirement that `first == second` or `first.equals(second)` be true. Java does not define `Function.equals` as a mathematical equivalence proof between two lambdas.

### 8.2. When Is Identity Used?

- Creating a default **no-op** pipeline when no optional step is present.
- Acting as the neutral element when **folding** a list of functions with composition.
- Testing the laws of a `map`/`compose` implementation.
- Providing an explicit `Function<T,T>` in an API that accepts an optional transformation.

~~~java
static <T> Function<T, T> combine(
        java.util.List<Function<T, T>> steps) {
    Function<T, T> result = Function.identity();
    for (Function<T, T> step : steps) {
        result = result.andThen(step);
    }
    return result;
}
~~~

This function applies to **same-type steps `T -> T`**; it cannot directly represent a pipeline with steps changing types `String -> Integer -> Boolean` using a `List<Function<T,T>>`.

## 9. Associativity of Composition

Given:

\[
f:A\to B,\quad g:B\to C,\quad h:C\to D,
\]

we have:

\[
h\circ(g\circ f)=(h\circ g)\circ f.
\]

For every \(x\in A\) validly handled by the steps, both sides evaluate to:

\[
h(g(f(x))).
\]

### 9.1. Writing It in Java

~~~java
Function<String, String> f = String::strip;
Function<String, Integer> g = String::length;
Function<Integer, String> h = n -> "Length=" + n;

Function<String, String> left =
    f.andThen(g).andThen(h);

Function<String, String> right =
    f.andThen(g.andThen(h));

System.out.println(left.apply("  abc  "));  // Length=3
System.out.println(right.apply("  abc  ")); // Length=3
~~~

We **change how parentheses are grouped**, not the order of `f`, `g`, `h`.

### 9.2. Associativity Is Not Commutativity

~~~text
Associativity:
  (f then g) then h == f then (g then h)
  The order remains f -> g -> h.

Commutativity:
  f then g == g then f
  Does not hold in general.
~~~

For example, `add(3)` and `multiply(2)` yield different results if their order is reversed, as shown in section 2.

### 9.3. Why Does the Associativity Law Matter?

- Long pipelines can be split into **sub-pipelines**.
- One team can own `normalize`, while another owns `classify`.
- Code can be organized into modules without altering the **order of transformations**.
- With pure functions defined on suitable domains, we can **reason by expression substitution**.

However, the mathematical law **does not guarantee** that all runtime optimizations, parallelization, or exception handling strategies are equivalent. Grouping steps while preserving function order is **different** from running independent functions across multiple threads or skipping callbacks.

## 10. Why Composition Does Not Permit Reordering

In business logic:

~~~text
subtotal: 100 units
discount: 10%
tax:      8%
~~~

**Rule A**: apply discount then calculate tax on net:

~~~text
100 - 10 = 90
VAT on 90 = 7.2
Total before rounding = 97.2
~~~

**Rule B**: calculate tax on subtotal then subtract 10 units:

~~~text
VAT on 100 = 8
100 + 8 - 10 = 98
~~~

Steps may accept/return the same `Money` type, yet **policy order** produces different values. If computing in minor currency units, the rounding point must be clearly defined before concluding the final number.

### 10.1. Code Example Clarifying Direction

~~~java
Function<Integer, Integer> subtractTen = x -> x - 10;
Function<Integer, Integer> addEight = x -> x + 8;

System.out.println(
    subtractTen.andThen(addEight).apply(100)
); // 98
~~~

This arithmetic example only illustrates the **order of two constant addition/subtraction operations**; real VAT must be calculated on the tax base using an explicit rounding policy.

### 10.2. Type Matching Does Not Prove Substitutability

Two functions can share the signature `Money -> Money` while one interprets the input as a **pre-tax subtotal** and the other interprets it as a **VAT-inclusive total**. Compiling cleanly does not guarantee correct logic. If the domain is complex, use **distinct domain types** such as `Subtotal`, `DiscountedAmount`, `TaxedTotal`, or an explicit policy value.

## 11. Purity Makes Composition Easy to Reason About

Two steps:

~~~java
Function<String, String> strip = String::strip;
Function<String, String> upper =
    s -> s.toUpperCase(java.util.Locale.ROOT);
~~~

With non-null input and stable `String`, they **do not mutate the input** and do not read external state. The composition:

~~~java
Function<String, String> normalized =
    strip.andThen(upper);
~~~

produces the same value for the same input. This supports:

- **Input–output table testing**.
- **Composing sub-functions** and reusing them in multiple places.
- **Conditional memoization** if keys/values are immutable.
- **Local reasoning** without observing a database or clock.

### 11.1. Callbacks With Side Effects Can Still Be Composed

~~~java
Function<Integer, Integer> logged = x -> {
    System.out.println("Processing " + x);
    return x + 1;
};

Function<Integer, Integer> doubled = x -> x * 2;
Function<Integer, Integer> pipeline =
    logged.andThen(doubled);
~~~

Java **does not forbid** functions with side effects. However, calling `pipeline.apply(3)` writes logs. Replacing the pipeline with a numeric result, caching it, or re-executing it can change how many times logging occurs; **type correctness does not mean purity**.

### 11.2. Do Not Put Mandatory I/O Inside Computation Pipelines

If `map`/`Stream` is meant only to compute values, writing to a database or sending emails inside callbacks creates coupling around **order, execution count, and retries**. A practical architecture pattern:

~~~text
Imperative shell:
  read request, DB, clock -> immutable values
                       |
                       v
Functional core:
  normalize -> validate -> calculate -> decision
                       |
                       v
Imperative shell:
  write transaction, audit, send notification
~~~

Pure functions do not make a database operation side-effect-free. They help **isolate effects at controllable boundaries**.

### 11.3. Local Mutation Does Not Automatically Make a Function Impure

~~~java
static java.util.List<String> normalized(
        java.util.List<String> input) {
    java.util.List<String> scratch = new java.util.ArrayList<>();
    for (String value : input) {
        scratch.add(value.strip());
    }
    return java.util.List.copyOf(scratch);
}
~~~

With stable input, non-null elements, and no mutable alias escaping, `scratch` is merely an **implementation detail**. Its behavior can be a pure value transformation. The lesson of FP does not demand deleting every loop; it demands **controlling dependencies and observable side effects**.

## 12. Primitive Specialization, Boxing, and Limits of `Function`

`Function<Integer,Integer>` uses the wrapper `Integer`. In integer-heavy processing paths, boxing/unboxing can introduce overhead; Java provides specialized functional interfaces such as:

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator addTwo = x -> x + 2;
IntUnaryOperator square = x -> x * x;

IntUnaryOperator pipeline =
    addTwo.andThen(square);

System.out.println(pipeline.applyAsInt(3)); // 25
~~~

`IntUnaryOperator` similarly provides `.compose()`, `.andThen()`, and `.identity()` when both input and output are `int`.

### 12.1. Related Functional Interfaces

| Interface | Meaning | Has specialized compose/andThen? |
| --- | --- | --- |
| `Function<T,R>` | `T -> R` | Has both |
| `UnaryOperator<T>` | `T -> T` | Inherited from `Function<T,T>` |
| `IntUnaryOperator` | `int -> int` | Has both, returning `IntUnaryOperator` |
| `LongUnaryOperator` | `long -> long` | Has both |
| `DoubleUnaryOperator` | `double -> double` | Has both |
| `IntFunction<R>` | `int -> R` | No `.andThen()` like `Function` |
| `ToIntFunction<T>` | `T -> int` | No `.andThen()` like `Function` |
| `Predicate<T>` | `T -> boolean` | Has logical `and`, `or`, `negate` |
| `Consumer<T>` | `T -> void` | Has `andThen` to sequence effects |
| `BiFunction<T,U,R>` | Two inputs `T,U -> R` | Has `andThen` on output |

**Do not assume every Java functional interface has `compose()`**. Always check the API provided by that specific type.

### 12.2. Specialization Does Not Change Arithmetic Semantics

~~~java
IntUnaryOperator doubleIt = x -> x * 2;
System.out.println(doubleIt.applyAsInt(Integer.MAX_VALUE));
// -2 due to Java int wraparound.
~~~

If **no overflow** is required, use `Math.multiplyExact(x,2)` and encode the error into the contract, or use `BigInteger` for large numeric domains. Using `IntUnaryOperator` avoids boxing in some cases, **without guaranteeing arbitrary-precision arithmetic**.

### 12.3. Autoboxing Does Not Fix Null

~~~java
Function<String, Integer> maybe = s -> null;
Function<Integer, Integer> plusOne = n -> n + 1;
Function<String, Integer> joined = maybe.andThen(plusOne);

// joined.apply("x") throws NullPointerException
// when unboxing null to int in plusOne.
~~~

Both functions **match type** `Integer`, but the value `null` is invalid for the next step. If “not found” is a valid state, use a context type like `Optional<Integer>` instead of `null`.

## 13. `Predicate`, `Consumer`, and `BiFunction`: Composing With Different Meanings

### 13.1. `Predicate`: Combining Conditions

~~~java
import java.util.function.Predicate;

Predicate<String> notBlank = s -> !s.isBlank();
Predicate<String> shortEnough = s -> s.length() <= 12;

Predicate<String> valid = notBlank.and(shortEnough);
System.out.println(valid.test("ABC")); // true
~~~

`Predicate.and` uses **short-circuit AND**: if `notBlank` returns `false`, the next step does not need to run. This is **logical combination on the same input**, unlike \(g\circ f\) which feeds the output of one function into the input of another.

### 13.2. `Consumer`: Sequencing Side Effects

~~~java
import java.util.function.Consumer;

Consumer<String> print = System.out::println;
Consumer<String> printLength =
    s -> System.out.println(s.length());

Consumer<String> both = print.andThen(printLength);
both.accept("FP");
// Prints "FP", then prints "2".
~~~

`Consumer` returns no value to pass to the next consumer; `andThen` here **executes two actions on the same input in order**. If the first action throws an exception, the second action does not run.

Do not treat `Consumer.andThen` as if it were pure function composition that can be unconditionally memoized.

### 13.3. `BiFunction`: Forwarding the Result of Two Parameters

~~~java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Integer> sum =
    (a, b) -> a + b;
Function<Integer, String> format = n -> "sum=" + n;

BiFunction<Integer, Integer, String> labeled =
    sum.andThen(format);

System.out.println(labeled.apply(2, 3)); // sum=5
~~~

`BiFunction.andThen` forwards the **output `R`** to the next function; it does not turn `BiFunction<T,U,R>` into a `Function<T,R>` until we **fix** or supply the second parameter.

### 13.4. Fixing One Parameter (*Partial Application*)

~~~java
static <A, B, R> Function<A, R> bindSecond(
        BiFunction<A, B, R> f, B fixed) {
    java.util.Objects.requireNonNull(f, "f");
    return a -> f.apply(a, fixed);
}

BiFunction<Integer, Integer, Integer> add = Integer::sum;
Function<Integer, Integer> addTax = bindSecond(add, 8);

System.out.println(addTax.apply(10)); // 18
~~~

We create a single-parameter function from a two-parameter function, and can then call `.andThen` with another step. This turns **fixed configuration** into a closure, though if `fixed` is a mutable object or a dynamic service, hidden dependencies must still be evaluated when discussing purity.

## 14. Method References and Type Inference

Java lets us write a step as a lambda or a method reference:

~~~java
Function<String, String> strip1 = s -> s.strip();
Function<String, String> strip2 = String::strip;

Function<String, Integer> length = String::length;
~~~

Both `strip1` and `strip2` express the same transformation on a non-null `String`. Method references are often more concise when the logic only forwards a call.

### 14.1. `String::valueOf` Has Multiple Overloads

~~~java
Function<Integer, String> printInt = String::valueOf;
Function<Boolean, String> printBool = String::valueOf;
~~~

The compiler uses the **target type** of `Function` to pick the matching overload. When a long pipeline uses complex generic wildcards, declaring **intermediate typed variables** can make intent clearer.

~~~java
Function<Integer, String> toText = String::valueOf;
Function<String, Integer> charCount = String::length;

Function<Integer, Integer> countDigits =
    toText.andThen(charCount);
~~~

Here `countDigits.apply(-12)` returns `3` because the string `"-12"` has three UTF-16 characters, **not two digits**. Matching types does not guarantee the function name conveys accurate semantics.

### 14.2. Generic Method to Build a Pipeline

~~~java
static <A, B, C> Function<A, C> chain(
        Function<? super A, ? extends B> first,
        Function<? super B, ? extends C> second) {
    java.util.Objects.requireNonNull(first, "first");
    java.util.Objects.requireNonNull(second, "second");
    return a -> second.apply(first.apply(a));
}
~~~

With:

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Number, String> label = n -> "N=" + n;
Function<String, String> pipeline = chain(parse, label);
~~~

The `chain` helper describes **the first step producing B and the next step consuming B**; thanks to wildcards, it accepts safe subtype relationships. However, for ordinary cases, `first.andThen(second)` is sufficient and shorter; do not build a custom framework when no extra rules are needed.

### 14.3. Sometimes a Lambda Is Needed Instead of a Method Reference

When logic involves conditional checks, context conversion, or multiple small steps:

~~~java
Function<String, Integer> parsePositive = text -> {
    int value = Integer.parseInt(text);
    if (value <= 0) {
        throw new IllegalArgumentException("Quantity must be positive");
    }
    return value;
};
~~~

A lambda is clearer than a method reference in this example. Yet if invalid user input is expected, consider returning `Result<PositiveQuantity>` instead of forcing callers to catch exceptions during composition.

## 15. When Results Have Context: Why Can't `Optional<T>` Be Connected Directly?

Sometimes a step cannot return `T` directly because the result **may not exist**:

~~~java
import java.util.Optional;

static Optional<Integer> parseIntSafely(String text) {
    if (text == null || !text.matches("[0-9]{1,8}")) {
        return Optional.empty();
    }
    return Optional.of(Integer.parseInt(text));
}
~~~

Signatures:

~~~text
parseIntSafely : String -> Optional<Integer>
plusOne        : Integer -> Integer
~~~

They cannot be connected directly:

~~~java
Function<String, Optional<Integer>> parse =
    text -> parseIntSafely(text);
Function<Integer, Integer> plusOne = x -> x + 1;

// DOES NOT COMPILE:
// Function<String, Integer> wrong = parse.andThen(plusOne);
~~~

Reason: `parse` returns **`Optional<Integer>`**, whereas `plusOne` expects **`Integer`**. `Optional<Integer>` is **a different context** and cannot automatically unbox to `Integer`.

### 15.1. `Optional.map`: Transforming a Value When Present

~~~java
Optional<Integer> maybe = parseIntSafely("12");
Optional<Integer> next = maybe.map(n -> n + 1);

System.out.println(next); // Optional[13]
~~~

`map` runs the callback if a value is present; for `Optional.empty()`, the result remains empty.

~~~text
Some(12) --map(+1)--> Some(13)
None     --map(+1)--> None
~~~

We have **lifted** the `Integer -> Integer` operation into an `Optional<Integer> -> Optional<Integer>` operation.

### 15.2. `Optional.flatMap`: When the Next Step Also Returns `Optional`

~~~java
static Optional<Integer> positive(int number) {
    return number > 0
        ? Optional.of(number)
        : Optional.empty();
}

Optional<Integer> result =
    parseIntSafely("12").flatMap(n -> positive(n));
~~~

Using `.map(n -> positive(n))` would produce the return type:

~~~text
Optional<Optional<Integer>>
~~~

`flatMap` avoids adding another `Optional` layer:

~~~text
Optional<Integer>
  .flatMap(Integer -> Optional<Integer>)
      -> Optional<Integer>
~~~

### 15.3. Known Limitations

- `Optional` distinguishes **presence vs. absence**, without recording a **failure reason**.
- `Optional.map` uses semantics equivalent to `ofNullable` on the callback's return value: a callback returning `null` yields `Optional.empty()`. This can hide mapper bugs if `null` is forbidden by contract.
- `Optional.flatMap` requires the callback to return a **non-null `Optional`**; if the mapper returns `null`, Java throws `NullPointerException`.
- If parsing needs to explain `quantity.invalid`, `sku.required`, or `catalog.missing`, use an **explicit error type** instead of turning every error into empty.
- `Optional` does not make the callback inside `map` pure; the callback can still perform I/O.

### 15.4. New Type Connection

~~~text
String
  -- parse --> Optional<Integer>
  -- map(+1) --> Optional<Integer>
  -- map(format) --> Optional<String>
  -- orElse(...) --> String
~~~

Each step has clearly defined **context input/output types**, without implicitly coercing `Optional` into a raw value.

## 16. `Result<T>`: Composition When Errors Must Be Explained

Suppose `"abc"` is entered as a quantity. `Optional.empty()` only tells us **there is no quantity**, not whether it was a **missing field**, **non-numeric**, or **out of bounds**.

We can use a two-branch result type:

~~~text
Result<T>
  = Ok(T)
  | Fail(Issue)

Issue(path, code)
  e.g. Issue("quantity", "invalid")
~~~

Operations:

~~~text
map    : Result<A> × (A -> B)         -> Result<B>
flatMap: Result<A> × (A -> Result<B>) -> Result<B>
~~~

On `Ok`, the callback is invoked. On `Fail`, **the callback is not invoked** and the error is preserved for the caller.

### 16.1. Fail-Fast Pipeline

~~~text
raw input
    |
    v
normalize : Raw -> Result<Normalized>
    |
    | Fail ---------------------------> Fail
    |
    v
parse : Normalized -> Result<Valid>
    |
    | Fail ---------------------------> Fail
    |
    v
price : Valid -> Result<Quote>
    |
    | Fail ---------------------------> Fail
    |
    v
   Ok<Quote>
~~~

`flatMap` connects steps that **depend on the valid result of the preceding step**, so it stops upon encountering `Fail`.

### 16.2. Difference From Accumulating Validation

A form with three invalid independent fields may want to return **three errors** in the same response; a typical fail-fast `Result.flatMap` only returns the error of the earliest failing dependent step.

To accumulate errors, one can use a `Validation<Errors,T>` model with **Applicative** combination or collect `Issue` items from multiple independent validators before constructing the valid domain object. This is **a different composition rule**, not `flatMap` magically turning into accumulation when renamed.

### 16.3. Conditions for Composition Laws to Be Meaningful

Callbacks should be **functions defined on the valid domain without interfering side effects**. Having a `Result` with `map/flatMap` while callbacks write to a database or throw unexpected errors **does not automatically make the pipeline total or pure**.

## 17. Case Study: From Input Strings to a Quote

Let us build a complete Java 17 program where the user inputs a **product code** and a **quantity string**. The system uses an **immutable snapshot price table**, along with discount and tax policies.

### 17.1. Contract of the Example

- After `strip` and `toUpperCase(Locale.ROOT)`, `sku` must match `[A-Z0-9_-]{1,20}`.
- `quantityText` is a 1–10 digit decimal number with value from `1` to `Integer.MAX_VALUE`.
- If a field is missing or invalid, return `Fail(Issue(path,code))`; do not coerce to quantity 0.
- If the SKU is valid but absent from the catalog, return `Fail(Issue("sku","not_found"))`.
- Prices in **minor currency units** are stored as non-negative `BigInteger`, without mixing currencies in this example.
- Discount bps and tax bps are within 0–10000; tax is computed on net after discount.
- The two rounding points are **HALF_UP on total discount** and **HALF_UP on tax**, in integer minor units.
- `evaluate(raw,catalog,policy)` does not read the clock, I/O, or global mutable state and does not mutate inputs.
- `catalog` and `policy` are **snapshot values** captured at the outer boundary; do not read live prices inside callbacks.

~~~text
RawOrder(String sku, String quantityText)
                   |
                   v
normalize : RawOrder -> Result<NormalizedOrder>
                   |
                   v
parse     : NormalizedOrder -> Result<Order>
                   |
                   v
quote     : Order -> Result<Quote>
                   |
                   v
          Result<Quote>
                   |
                   v
       map(format) -> Result<String>
~~~

### 17.2. Data Flow and Type Boundaries

~~~text
RawOrder
  - sku = " java "
  - quantityText = "2"

normalize:
  Ok(NormalizedOrder("JAVA","2"))

parse:
  Ok(Order(Sku("JAVA"), 2))

lookup:
  price = 1000 minor units

quote policy:
  subtotal = 2000
  discount 10% = 200
  net = 1800
  tax 8% = 144
  total = 1944

format:
  "JAVA x2 total=1944"
~~~

### 17.3. Why `Result` Instead of a Giant `Function<String,String>`?

A single `String -> String` API can hide too many states: whether input was invalid or valid, SKU not found, which policy was applied, or whether rounding occurred. With **intermediate types**, the compiler helps verify that:

- Without `normalize`, there is no `NormalizedOrder`.
- Without `parse`, there is no `Order` with validated quantity.
- Without a successful lookup, there is no `Quote`.
- `Fail` is propagated instead of a later step receiving `null` and failing randomly.

This is **type-checked composition**, not just a short lambda chain.

## 18. Complete Java 17 Program: `CompositionOrderDemo`

Save the contents below into `CompositionOrderDemo.java` if you want to practice in a Java 17 project. In this lesson, the code is presented as learning material; the documentation authoring/review process does not execute the program directly.

~~~java
import java.math.BigInteger;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;

public final class CompositionOrderDemo {

    private static final BigInteger BPS =
        BigInteger.valueOf(10_000);

    // Two pure functions with the same String -> String type.
    private static final Function<String, String> STRIP =
        String::strip;
    private static final Function<String, String> UPPER =
        text -> text.toUpperCase(Locale.ROOT);
    private static final Function<String, String> NORMALIZE_SKU =
        STRIP.andThen(UPPER);

    record Issue(String path, String code) {
        Issue {
            Objects.requireNonNull(path, "path");
            Objects.requireNonNull(code, "code");
            if (path.isBlank() || code.isBlank()) {
                throw new IllegalArgumentException("Invalid Issue");
            }
        }
    }

    // Declares a success/failure context.
    sealed interface Result<T> permits Ok, Fail {
        <U> Result<U> map(
            Function<? super T, ? extends U> mapper
        );
        <U> Result<U> flatMap(
            Function<? super T, ? extends Result<U>> mapper
        );
    }

    record Ok<T>(T value) implements Result<T> {
        Ok {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public <U> Result<U> map(
                Function<? super T, ? extends U> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Ok<>(
                Objects.requireNonNull(
                    mapper.apply(value), "mapped value"
                )
            );
        }

        @Override
        public <U> Result<U> flatMap(
                Function<? super T, ? extends Result<U>> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return Objects.requireNonNull(
                mapper.apply(value), "mapped Result"
            );
        }
    }

    record Fail<T>(Issue issue) implements Result<T> {
        Fail {
            Objects.requireNonNull(issue, "issue");
        }

        @Override
        public <U> Result<U> map(
                Function<? super T, ? extends U> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Fail<>(issue);
        }

        @Override
        public <U> Result<U> flatMap(
                Function<? super T, ? extends Result<U>> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Fail<>(issue);
        }
    }

    // Raw data may have missing (null) fields.
    record RawOrder(String sku, String quantityText) {}

    // After normalize, SKU has valid format and quantityText is present.
    record NormalizedOrder(String sku, String quantityText) {
        NormalizedOrder {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(quantityText, "quantityText");
            if (!sku.matches("[A-Z0-9_-]{1,20}")
                    || quantityText.isBlank()) {
                throw new IllegalArgumentException(
                    "Invalid NormalizedOrder"
                );
            }
        }
    }

    record Sku(String value) {
        Sku {
            Objects.requireNonNull(value, "value");
            if (!value.matches("[A-Z0-9_-]{1,20}")) {
                throw new IllegalArgumentException("Invalid SKU");
            }
        }
    }

    record Order(Sku sku, int quantity) {
        Order {
            Objects.requireNonNull(sku, "sku");
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "Quantity must be positive"
                );
            }
        }
    }

    record Catalog(Map<Sku, BigInteger> unitCents) {
        Catalog {
            Objects.requireNonNull(unitCents, "unitCents");
            for (Map.Entry<Sku, BigInteger> entry :
                    unitCents.entrySet()) {
                Objects.requireNonNull(entry.getKey(), "SKU key");
                BigInteger amount =
                    Objects.requireNonNull(entry.getValue(), "price");
                if (amount.signum() < 0) {
                    throw new IllegalArgumentException(
                        "Negative unit price"
                    );
                }
            }
            unitCents = Map.copyOf(unitCents);
        }
    }

    record PricingPolicy(int discountBps, int taxBps) {
        PricingPolicy {
            if (discountBps < 0 || discountBps > 10_000
                    || taxBps < 0 || taxBps > 10_000) {
                throw new IllegalArgumentException(
                    "Rate outside 0..10000"
                );
            }
        }
    }

    record Quote(
        Sku sku,
        int quantity,
        BigInteger subtotalCents,
        BigInteger discountCents,
        BigInteger netCents,
        BigInteger taxCents,
        BigInteger totalCents
    ) {
        Quote {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(subtotalCents, "subtotalCents");
            Objects.requireNonNull(discountCents, "discountCents");
            Objects.requireNonNull(netCents, "netCents");
            Objects.requireNonNull(taxCents, "taxCents");
            Objects.requireNonNull(totalCents, "totalCents");

            if (quantity <= 0
                    || subtotalCents.signum() < 0
                    || discountCents.signum() < 0
                    || netCents.signum() < 0
                    || taxCents.signum() < 0
                    || totalCents.signum() < 0
                    || !subtotalCents.equals(
                        discountCents.add(netCents))
                    || !totalCents.equals(
                        netCents.add(taxCents))) {
                throw new IllegalArgumentException(
                    "Quote does not reconcile"
                );
            }
        }
    }

    private static <T> Result<T> fail(String path, String code) {
        return new Fail<>(new Issue(path, code));
    }

    // Step 1: RawOrder -> Result<NormalizedOrder>.
    static Result<NormalizedOrder> normalize(RawOrder raw) {
        if (raw == null) {
            return fail("order", "required");
        }
        if (raw.sku() == null || raw.sku().isBlank()) {
            return fail("sku", "required");
        }

        String sku = NORMALIZE_SKU.apply(raw.sku());
        if (!sku.matches("[A-Z0-9_-]{1,20}")) {
            return fail("sku", "invalid");
        }

        if (raw.quantityText() == null
                || raw.quantityText().isBlank()) {
            return fail("quantity", "required");
        }

        return new Ok<>(new NormalizedOrder(
            sku, raw.quantityText().strip()
        ));
    }

    // Step 2: NormalizedOrder -> Result<Order>.
    static Result<Order> parse(NormalizedOrder normalized) {
        Objects.requireNonNull(normalized, "normalized");
        String text = normalized.quantityText();

        if (!text.matches("[0-9]{1,10}")) {
            return fail("quantity", "invalid");
        }

        BigInteger amount = new BigInteger(text);
        if (amount.signum() <= 0
                || amount.compareTo(
                    BigInteger.valueOf(Integer.MAX_VALUE)) > 0) {
            return fail("quantity", "out_of_range");
        }

        return new Ok<>(new Order(
            new Sku(normalized.sku()),
            amount.intValueExact()
        ));
    }

    // HALF_UP on non-negative integer and positive denominator.
    private static BigInteger roundedRate(
            BigInteger cents, int bps) {
        BigInteger numerator = cents.multiply(
            BigInteger.valueOf(bps)
        );
        BigInteger[] qr =
            numerator.divideAndRemainder(BPS);
        return qr[1].shiftLeft(1).compareTo(BPS) >= 0
            ? qr[0].add(BigInteger.ONE)
            : qr[0];
    }

    // Step 3: Order -> Result<Quote>, using snapshots.
    static Result<Quote> quote(
            Order order,
            Catalog catalog,
            PricingPolicy policy) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(catalog, "catalog");
        Objects.requireNonNull(policy, "policy");

        BigInteger unit = catalog.unitCents().get(order.sku());
        if (unit == null) {
            return fail("sku", "not_found");
        }

        BigInteger subtotal = unit.multiply(
            BigInteger.valueOf(order.quantity())
        );
        BigInteger discount = roundedRate(
            subtotal, policy.discountBps()
        );
        BigInteger net = subtotal.subtract(discount);
        BigInteger tax = roundedRate(net, policy.taxBps());
        BigInteger total = net.add(tax);

        return new Ok<>(new Quote(
            order.sku(), order.quantity(),
            subtotal, discount, net, tax, total
        ));
    }

    // Compose three dependent steps via flatMap.
    static Result<Quote> evaluate(
            RawOrder raw,
            Catalog catalog,
            PricingPolicy policy) {
        if (catalog == null) {
            return fail("catalog", "required");
        }
        if (policy == null) {
            return fail("policy", "required");
        }

        return normalize(raw)
            .flatMap(CompositionOrderDemo::parse)
            .flatMap(order -> quote(order, catalog, policy));
    }

    // Pure Function Quote -> String to map over Result.
    static final Function<Quote, String> FORMAT =
        quote -> quote.sku().value()
            + " x" + quote.quantity()
            + " total=" + quote.totalCents();

    static Result<String> evaluateText(
            RawOrder raw,
            Catalog catalog,
            PricingPolicy policy) {
        return evaluate(raw, catalog, policy).map(FORMAT);
    }

    public static void main(String[] args) {
        Catalog catalog = new Catalog(Map.of(
            new Sku("JAVA"), BigInteger.valueOf(1_000),
            new Sku("FP"), BigInteger.valueOf(500)
        ));
        PricingPolicy policy = new PricingPolicy(1_000, 800);

        RawOrder good = new RawOrder(" java ", "2");
        System.out.println(evaluate(good, catalog, policy));
        // Ok containing Quote:
        // subtotal=2000, discount=200, net=1800,
        // tax=144, total=1944.

        System.out.println(
            evaluateText(good, catalog, policy)
        ); // Ok[value=JAVA x2 total=1944]

        System.out.println(
            evaluate(new RawOrder("JAVA", "0"), catalog, policy)
        ); // Fail[issue=Issue[path=quantity, code=out_of_range]]

        System.out.println(
            evaluate(new RawOrder("UNKNOWN", "2"), catalog, policy)
        ); // Fail[issue=Issue[path=sku, code=not_found]]
    }
}
~~~

### 18.1. Key Takeaways: Includes `andThen`, `map`, and `flatMap`

Within the same program:

~~~text
STRIP.andThen(UPPER)
  String -> String -> String

normalize(raw).flatMap(parse)
  Result<NormalizedOrder> -> Result<Order>

...flatMap(order -> quote(order,catalog,policy))
  Result<Order> -> Result<Quote>

...map(FORMAT)
  Result<Quote> -> Result<String>
~~~

No step needs to force `Result<Order>` into `Order` via unchecked casting.

### 18.2. Cases and Outcomes

| Input | Result | Deciding step |
| --- | --- | --- |
| `sku=" java "`, `qty="2"` | `Ok(Quote total=1944)` | All three steps valid |
| `sku="JAVA"`, `qty="0"` | `Fail(quantity.out_of_range)` | `parse` |
| `sku="UNKNOWN"`, `qty="2"` | `Fail(sku.not_found)` | `quote` |
| `sku=null`, `qty="2"` | `Fail(sku.required)` | `normalize` |
| `sku="JAVA"`, `qty="abc"` | `Fail(quantity.invalid)` | `parse` |

### 18.3. Why Does `Catalog` Need a Snapshot?

`Catalog(Map<Sku,BigInteger>)` uses `Map.copyOf` so it does not retain a mutable map owned by the caller. `Sku` and `BigInteger` are immutable, so elements cannot have their prices altered externally after the snapshot is created.

**Limitation:** if the source map is modified by another thread **while** the constructor is iterating and copying, `Map.copyOf` alone cannot guarantee a consistent snapshot. The I/O layer must capture prices under a lock/transaction or receive an already properly published immutable catalog.

### 18.4. Why Does `quote` Return `Result`?

A SKU code may be syntactically valid yet **not exist in the price table**. This is an expected domain failure of the lookup step. If `quote` returned `Quote` directly, it would have to choose between:

- Throwing an exception for a non-existent SKU.
- Returning `null` and forcing callers to check it manually.
- Returning a fake `Quote` with a price of 0.

`Result<Quote>` with `Fail(sku.not_found)` is a clearer model in this pipeline. In other applications, `Optional<Quote>` may be used if **only** presence/absence is needed without a reason.

### 18.5. Same Types With Different Meanings Still Require Review

`NORMALIZE_SKU` uses `toUpperCase(Locale.ROOT)` for technical codes. If a field is a **person's name, address, or multilingual data**, uppercasing/normalization may require different rules. The compiler only checks `String -> String`; **the normalization policy** must be explicitly documented by domain.

### 18.6. What Lies Outside the Case Study Scope?

- Does not yet manage multiple currencies or jurisdiction-based tax rates.
- `PricingPolicy` only holds two rates, without version/effective dates.
- A single error is returned **fail-fast**, without accumulating multiple independent errors at once.
- No HTTP decoder, DB transaction, audit, idempotency, or retries.
- No payload size limit at the decoder layer; SKU/quantity regex limits run **after strings are already in memory**.
- No allocation/performance measurements under real load.

These are boundaries to add when bringing the lesson into production, not evidence that function composition is purely academic.

## 19. Testing Composition With JUnit Jupiter 5

A test suite should distinguish **three subjects**:

1. **Correct value outputs** for a chain of functions.
2. **Composition laws** holding for selected pure functions.
3. **Failure paths and side effects** behaving according to contract (`Fail` does not invoke callbacks).

Place `CompositionOrderDemoTest.java` in the same package as `CompositionOrderDemo`; **JUnit Jupiter 5** must be declared in the project. The code below illustrates test cases, not the output of an actual test run.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import java.util.function.IntUnaryOperator;
import org.junit.jupiter.api.Test;

class CompositionOrderDemoTest {

    private static CompositionOrderDemo.Catalog catalog() {
        return new CompositionOrderDemo.Catalog(Map.of(
            new CompositionOrderDemo.Sku("JAVA"),
            BigInteger.valueOf(1_000),
            new CompositionOrderDemo.Sku("FP"),
            BigInteger.valueOf(500)
        ));
    }

    private static CompositionOrderDemo.PricingPolicy policy() {
        return new CompositionOrderDemo.PricingPolicy(1_000, 800);
    }

    private static CompositionOrderDemo.Quote mustQuote(
            CompositionOrderDemo.Result<
                CompositionOrderDemo.Quote> result) {
        if (result instanceof CompositionOrderDemo.Ok<?> ok) {
            return (CompositionOrderDemo.Quote) ok.value();
        }
        fail("Expected Ok, got " + result);
        throw new AssertionError("unreachable");
    }

    private static CompositionOrderDemo.Issue mustIssue(
            CompositionOrderDemo.Result<?> result) {
        if (result instanceof CompositionOrderDemo.Fail<?> bad) {
            return bad.issue();
        }
        fail("Expected Fail, got " + result);
        throw new AssertionError("unreachable");
    }

    @Test
    void andThenAndComposeUseSameOrder() {
        Function<String, String> strip = String::strip;
        Function<String, Integer> length = String::length;

        var first = strip.andThen(length);
        var second = length.compose(strip);

        assertEquals(3, first.apply("  abc  "));
        assertEquals(first.apply("  abc  "),
            second.apply("  abc  "));
    }

    @Test
    void mathematicalOrderIsNotCommutative() {
        Function<Integer, Integer> addThree = x -> x + 3;
        Function<Integer, Integer> timesTwo = x -> x * 2;

        assertEquals(16,
            addThree.andThen(timesTwo).apply(5));
        assertEquals(13,
            timesTwo.andThen(addThree).apply(5));
    }

    @Test
    void identityDoesNotChangeFunctionValues() {
        Function<String, String> strip = String::strip;
        Function<String, String> identity = Function.identity();

        assertEquals(strip.apply("  fp "),
            identity.andThen(strip).apply("  fp "));
        assertEquals(strip.apply("  fp "),
            strip.andThen(identity).apply("  fp "));
    }

    @Test
    void associativityKeepsSameOrderOfSteps() {
        Function<String, String> strip = String::strip;
        Function<String, Integer> length = String::length;
        Function<Integer, String> label = n -> "L=" + n;

        var a = strip.andThen(length).andThen(label);
        var b = strip.andThen(length.andThen(label));

        assertEquals("L=3", a.apply("  abc "));
        assertEquals(a.apply("  abc "), b.apply("  abc "));
    }

    @Test
    void broaderNumberConsumerAcceptsIntegerResult() {
        Function<String, Integer> parse = Integer::parseInt;
        Function<Number, String> show = n -> "N=" + n;

        var combined = parse.andThen(show);
        assertEquals("N=42", combined.apply("42"));
    }

    @Test
    void primitiveCompositionAvoidsBoxingInApi() {
        IntUnaryOperator addTwo = x -> x + 2;
        IntUnaryOperator square = x -> x * x;

        assertEquals(25,
            addTwo.andThen(square).applyAsInt(3));
        assertEquals(11,
            addTwo.compose(square).applyAsInt(3));
        // compose: square(3)=9, then addTwo(9)=11.
    }

    @Test
    void successfulPipelineComputesExactQuote() {
        var result = CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder(" java ", "2"),
            catalog(),
            policy()
        );
        var quote = mustQuote(result);

        assertEquals(new CompositionOrderDemo.Sku("JAVA"),
            quote.sku());
        assertEquals(2, quote.quantity());
        assertEquals(BigInteger.valueOf(2_000),
            quote.subtotalCents());
        assertEquals(BigInteger.valueOf(200),
            quote.discountCents());
        assertEquals(BigInteger.valueOf(1_800),
            quote.netCents());
        assertEquals(BigInteger.valueOf(144),
            quote.taxCents());
        assertEquals(BigInteger.valueOf(1_944),
            quote.totalCents());
    }

    @Test
    void outputFormattingUsesResultMap() {
        var actual = CompositionOrderDemo.evaluateText(
            new CompositionOrderDemo.RawOrder("  jAvA ", "2"),
            catalog(),
            policy()
        );

        assertEquals(
            new CompositionOrderDemo.Ok<>(
                "JAVA x2 total=1944"
            ),
            actual
        );
    }

    @Test
    void missingAndMalformedFieldsHaveTypedErrors() {
        var noSku = CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder(null, "2"),
            catalog(), policy()
        );
        assertEquals(
            new CompositionOrderDemo.Issue("sku", "required"),
            mustIssue(noSku)
        );

        var badQuantity = CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder("JAVA", "abc"),
            catalog(), policy()
        );
        assertEquals(
            new CompositionOrderDemo.Issue("quantity", "invalid"),
            mustIssue(badQuantity)
        );
    }

    @Test
    void quantityZeroAndIntegerOverflowAreNotSuccess() {
        var zero = CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder("JAVA", "0"),
            catalog(), policy()
        );
        assertEquals(
            new CompositionOrderDemo.Issue(
                "quantity", "out_of_range"
            ),
            mustIssue(zero)
        );

        var tooLarge = CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder(
                "JAVA", "2147483648"
            ),
            catalog(), policy()
        );
        assertEquals(
            new CompositionOrderDemo.Issue(
                "quantity", "out_of_range"
            ),
            mustIssue(tooLarge)
        );
    }

    @Test
    void unknownSkuIsNotMisrepresentedAsZeroPrice() {
        var result = CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder("UNKNOWN", "1"),
            catalog(), policy()
        );
        assertEquals(
            new CompositionOrderDemo.Issue("sku", "not_found"),
            mustIssue(result)
        );
    }

    @Test
    void missingContextIsExplicit() {
        var order =
            new CompositionOrderDemo.RawOrder("JAVA", "2");

        assertEquals(
            new CompositionOrderDemo.Issue(
                "catalog", "required"
            ),
            mustIssue(CompositionOrderDemo.evaluate(
                order, null, policy()
            ))
        );
        assertEquals(
            new CompositionOrderDemo.Issue(
                "policy", "required"
            ),
            mustIssue(CompositionOrderDemo.evaluate(
                order, catalog(), null
            ))
        );
    }

    @Test
    void successAndFailureAreStableByValue() {
        var raw =
            new CompositionOrderDemo.RawOrder("JAVA", "2");

        assertEquals(
            CompositionOrderDemo.evaluate(raw, catalog(), policy()),
            CompositionOrderDemo.evaluate(raw, catalog(), policy())
        );

        var invalid =
            new CompositionOrderDemo.RawOrder("JAVA", "oops");
        assertEquals(
            CompositionOrderDemo.evaluate(invalid, catalog(), policy()),
            CompositionOrderDemo.evaluate(invalid, catalog(), policy())
        );
    }

    @Test
    void failureDoesNotExecuteLaterMappers() {
        var counter = new AtomicInteger();
        CompositionOrderDemo.Result<Integer> bad =
            new CompositionOrderDemo.Fail<>(
                new CompositionOrderDemo.Issue(
                    "quantity", "invalid"
                )
            );

        var mapped = bad.map(number -> {
            counter.incrementAndGet();
            return number + 1;
        });
        var bound = bad.flatMap(number -> {
            counter.incrementAndGet();
            return new CompositionOrderDemo.Ok<>(number + 1);
        });

        assertEquals(0, counter.get());
        assertEquals(bad, mapped);
        assertEquals(bad, bound);
    }

    @Test
    void catalogCopiesMutableSourceMap() {
        var sku = new CompositionOrderDemo.Sku("JAVA");
        Map<CompositionOrderDemo.Sku, BigInteger> source =
            new HashMap<>();
        source.put(sku, BigInteger.valueOf(1_000));

        var snapshot = new CompositionOrderDemo.Catalog(source);
        source.put(sku, BigInteger.valueOf(9_999));

        var actual = mustQuote(CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder("JAVA", "1"),
            snapshot,
            new CompositionOrderDemo.PricingPolicy(0, 0)
        ));

        assertEquals(BigInteger.valueOf(1_000),
            actual.totalCents());
    }

    @Test
    void halfUpPolicyIsAppliedAtExactBoundary() {
        var one = new CompositionOrderDemo.Catalog(Map.of(
            new CompositionOrderDemo.Sku("X"),
            BigInteger.ONE
        ));
        var rate = new CompositionOrderDemo.PricingPolicy(
            5_000, 800
        );
        var quote = mustQuote(CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder("X", "1"),
            one, rate
        ));

        assertEquals(BigInteger.ONE,
            quote.discountCents());
        assertEquals(BigInteger.ZERO,
            quote.netCents());
        assertEquals(BigInteger.ZERO,
            quote.totalCents());
    }

    @Test
    void invalidQuoteCannotBeConstructedByAccident() {
        var valid = mustQuote(CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder("JAVA", "2"),
            catalog(), policy()
        ));

        assertThrows(IllegalArgumentException.class,
            () -> new CompositionOrderDemo.Quote(
                valid.sku(), valid.quantity(),
                valid.subtotalCents(),
                valid.discountCents(),
                valid.netCents(),
                valid.taxCents(),
                BigInteger.ONE
            ));
    }

    @Test
    void mapIdentityAndCompositionLawsHold() {
        CompositionOrderDemo.Result<Integer> good =
            new CompositionOrderDemo.Ok<>(3);
        CompositionOrderDemo.Result<Integer> bad =
            new CompositionOrderDemo.Fail<>(
                new CompositionOrderDemo.Issue("x", "bad")
            );

        Function<Integer, Integer> plusTwo = x -> x + 2;
        Function<Integer, String> label = x -> "N=" + x;

        for (var item : java.util.List.of(good, bad)) {
            assertEquals(item, item.map(Function.identity()));
            assertEquals(
                item.map(plusTwo).map(label),
                item.map(plusTwo.andThen(label))
            );
        }
    }

    @Test
    void flatMapIdentityAndAssociativityLawsHold() {
        Function<Integer, CompositionOrderDemo.Result<Integer>> f =
            x -> new CompositionOrderDemo.Ok<>(x + 2);
        Function<Integer, CompositionOrderDemo.Result<String>> g =
            x -> new CompositionOrderDemo.Ok<>("N=" + x);

        CompositionOrderDemo.Result<Integer> good =
            new CompositionOrderDemo.Ok<>(3);
        CompositionOrderDemo.Result<Integer> bad =
            new CompositionOrderDemo.Fail<>(
                new CompositionOrderDemo.Issue("x", "invalid")
            );

        assertEquals(f.apply(3),
            new CompositionOrderDemo.Ok<>(3).flatMap(f));

        for (var item : java.util.List.of(good, bad)) {
            assertEquals(item,
                item.flatMap(x -> new CompositionOrderDemo.Ok<>(x)));
            assertEquals(
                item.flatMap(f).flatMap(g),
                item.flatMap(x -> f.apply(x).flatMap(g))
            );
        }
    }
}
~~~

### 19.1. Testing Order With an Intentional Observation

In business code, callbacks with side effects hurt purity. **In tests**, we can use a local list recording order to verify `.andThen()`:

~~~java
java.util.List<String> trace = new java.util.ArrayList<>();

Function<Integer, Integer> f = n -> {
    trace.add("f");
    return n + 1;
};
Function<Integer, Integer> g = n -> {
    trace.add("g");
    return n * 2;
};

System.out.println(f.andThen(g).apply(3)); // 8
System.out.println(trace);                // [f, g]
~~~

This is a **test of API call order**, not an example to put logging as a mandatory effect inside a pure core.

### 19.2. Testing “Type Compatibility” Is the Compiler's Job

A type-incompatible example such as:

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Boolean, String> show = String::valueOf;
// parse.andThen(show); // Type checking error.
~~~

should be used as a **type analysis exercise** or checked in separate documentation; it cannot be placed directly in a JUnit class that must compile. **Runtime unit tests do not replace static compiler type checking**.

### 19.3. Tests Missing in Production

The illustrative test code does not prove:

- Every Unicode/locale string matches the SKU normalization policy.
- Extremely long inputs do not cause memory exhaustion at the HTTP decoder.
- Tax/discount rates and rounding comply with legal regulations.
- Price snapshots are captured consistently during DB updates.
- Retries, transactions, audit, and exactly-once payments.
- That using `.andThen()` or multiple lambdas is definitely faster than imperative code.

Those aspects require **separate specifications and testing** at the data, system, and operational layers.

## 20. Law-Based Testing and Metamorphic Testing

Writing one test for `"  java  "` only checks **a single** input point. For pure functions, we can verify **general laws** across many validly generated inputs.

### 20.1. Identity Law

Given a pure `f: A -> B`, for every valid `x`:

\[
f(x)=(f\circ id_A)(x)=(id_B\circ f)(x).
\]

Tests should compare **output values**:

~~~java
Function<String, String> normalize =
    ((Function<String, String>) String::strip)
        .andThen(s -> s.toUpperCase(java.util.Locale.ROOT));

for (String input : java.util.List.of(
        "", " A ", "abc", "  123 ", "JAVA")) {
    assert normalize.apply(input).equals(
        normalize.andThen(Function.identity()).apply(input)
    );
}
~~~

This snippet illustrates the property idea; in a project use JUnit assertions and generate additional inputs. **Do not compare `Function` objects with `==`** to verify the law.

### 20.2. Associativity Law

Given three type-compatible functions:

~~~text
f : A -> B
g : B -> C
h : C -> D
~~~

check:

~~~text
f.andThen(g).andThen(h)
  == f.andThen(g.andThen(h))
~~~

on valid inputs. Remember to **preserve the order f -> g -> h**.

### 20.3. Property When Composing a Normalization Step

For an ASCII SKU normalization whose rule is `strip` then uppercase:

~~~text
normalize("  java  ") == "JAVA"
normalize("JAVA") == "JAVA"
normalize(normalize("  java  ")) == normalize("  java  ")
~~~

The third property is **idempotence**: applying normalization again does not change the result. This law must be proved/tested within the **specific string domain and policy**, not generalized to every `String -> String` function or every Unicode/locale rule.

### 20.4. Properties of `Result.map`

With the case study's `Result` and pure callbacks:

~~~text
m.map(id)                         == m
m.map(f).map(g)                   == m.map(g ∘ f)
Fail(issue).map(anyPureFunction)  == Fail(issue)
~~~

With `Result.flatMap`:

~~~text
Ok(x).flatMap(f) == f(x)
m.flatMap(Ok)    == m
m.flatMap(f).flatMap(g)
    == m.flatMap(x -> f(x).flatMap(g))
~~~

Equality here is by **value** (record `equals`), not necessarily the same reference. These laws are tested over the domain of **functions returning valid, non-null results without unwanted effects**.

### 20.5. Properties Must Include the Failure Branch

If `Fail` accidentally invokes callbacks, tests that only run `Ok` will miss it.

~~~text
Given Fail(quantity.invalid)
When map/flatMap with a test counter callback
Then callbackCount = 0
And Issue remains quantity.invalid
~~~

This checks the **short-circuit contract of the Result context**, unlike plain `Function.andThen`, where the second function is called when the first finishes normally and produces a value for it.

### 20.6. Metamorphic Relation: Formatting Only Changes Representation

In the case study:

~~~text
evaluate(raw,catalog,policy) -> Ok(quote)
evaluateText(raw,catalog,policy) -> Ok(format(quote))
~~~

When the input is valid, `evaluateText` must not alter discount, tax, or total; it **lifts** `FORMAT` into the result context via `.map`.

If the input is invalid:

~~~text
evaluate(...)    -> Fail(issue)
evaluateText(...) -> Fail(issue)
~~~

Because `Fail.map` does not invoke the formatter, **the error is preserved**. This is a useful property when refactoring how data is displayed.

## 21. Composability in Designing a Real Module

Consider a data ingestion flow:

~~~text
Network/CLI/file
      |
      v
Raw text/DTO
      |
      v
normalize -> validate -> parse -> domain transform
      |
      v
calculate -> summarize -> format
      |
      v
Output DTO / command
      |
      v
Network/DB/audit
~~~

Not every step here can be connected directly with `Function.andThen`:

| Step | Conceptual signature | How to connect? |
| --- | --- | --- |
| Normalization | `String -> String` | `andThen` |
| Reading valid fields | `Raw -> Result<Valid>` | `flatMap` for fallible steps |
| Transforming validated values | `Valid -> Domain` | `Result.map` |
| Looking up catalog snapshot | `(Domain,Catalog) -> Result<Quote>` | `flatMap` and closure capturing immutable catalog |
| Formatting | `Quote -> String` | `Result.map` |
| Database write | `Command -> I/O outcome` | Shell/adapter with effect protocol |

### 21.1. Choosing the “Pure Function” Boundary

Steps operating on **captured values** can be tested without spinning up an HTTP server:

~~~java
Function<String, String> normalize = String::strip;
Function<String, Integer> count = String::length;
Function<String, Integer> reusable = normalize.andThen(count);
~~~

Persisting results to the DB, generating random IDs, or reading the clock should live in functions with **named side effects**. During testing, the shell layer can be replaced with fakes or an integration environment.

### 21.2. Do Not Build an All-`Object` Pipeline

~~~java
Function<Object, Object> step1 = x -> x;
Function<Object, Object> step2 = x -> ((String) x).length();

Function<Object, Object> pipeline =
    step1.andThen(step2);
~~~

The code compiles, yet a caller can pass an `Integer` and hit `ClassCastException`. Widening types to `Object` to suppress compile errors effectively turns **static checks into runtime failures**.

If the actual output is `String` and the next step expects `String`, keep `Function<T,String>` with exact generic types so the compiler catches mismatches before execution.

### 21.3. Closures Can Help Configure Pipelines

~~~java
record Prefix(String text) {}

static Function<String, String> withPrefix(Prefix prefix) {
    java.util.Objects.requireNonNull(prefix, "prefix");
    return s -> prefix.text() + s;
}

Function<String, String> formatter =
    withPrefix(new Prefix("SKU: "))
        .andThen(String::strip);
~~~

`Prefix` holds an immutable `String`, so the closure is a transformation based on a **captured configuration value**. If capturing a mutable `Map` or a live repository, purity and output stability must be re-evaluated.

### 21.4. “Same-Type” vs. “Type-Changing” Pipelines

A sequence of `UnaryOperator<String>` can be placed in a `List` and folded using identity:

~~~java
java.util.List<java.util.function.UnaryOperator<String>> steps =
    java.util.List.of(
        String::strip,
        s -> s.toUpperCase(java.util.Locale.ROOT),
        s -> "[" + s + "]"
    );

Function<String, String> combined = Function.identity();
for (var step : steps) {
    combined = combined.andThen(step);
}

System.out.println(combined.apply("  fp ")); // [FP]
~~~

However, if the third step changes `String -> Integer`, it cannot be placed into a `List<UnaryOperator<String>>`. **Type information at each boundary** is why expressing a pipeline as a direct chain of typed calls is sometimes simpler and safer than a heterogeneous dynamic list.

### 21.5. Composability Is Not the Only Goal

Good design must also consider:

- Clarity of names and business boundaries.
- Cost of validation and ability to report useful errors.
- Arithmetic accuracy, rounding, and invariants.
- Data versioning, concurrency, and caching.
- Ease of debugging, profiling, and recovering from I/O failures.

An overly generic API that forces readers to decipher layers of generic bounds is sometimes **worse** than a few clearly named methods. Composition is a **tool**, not a competition to minimize line count.

## 22. Lazy Evaluation, Exceptions, and Execution Cost

### 22.1. `Function.andThen` Only Builds the Composition Before Receiving Input

~~~java
Function<String, String> first = s -> s.strip();
Function<String, Integer> second = String::length;

Function<String, Integer> composed =
    first.andThen(second);

// Neither first nor second has run yet.
Integer answer = composed.apply(" fp "); // Both run here.
~~~

Do not confuse this with a **lazy Stream pipeline**: calling `.map` only describes a transformation, and the terminal operation decides traversal, short-circuiting, or eliding unnecessary steps.

### 22.2. An Exception in the First Function Prevents the Next From Running

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> square = x -> x * x;

Function<String, Integer> p = parse.andThen(square);

// p.apply("bad") throws NumberFormatException in parse;
// square is not called.
~~~

This is **exception propagation**, unlike `Result.flatMap` which **returns `Fail` as a value**. A pipeline must define errors for each step so callers know how to handle them.

### 22.3. `compose(null)` or `andThen(null)` Is Invalid

The `Function.compose`/`andThen` API requires the passed function to be non-null; Java throws `NullPointerException` if `before/after` is null. Do not use null to represent “no transformation step”. Use:

~~~java
Function<String, String> optionalStep =
    Function.identity();
~~~

or an `Optional<Function<T,T>>` with an explicit policy if the step is truly optional.

### 22.4. Very Long Chains Can Introduce Deeply Nested Calls

~~~java
Function<Integer, Integer> pipeline = Function.identity();
for (int i = 0; i < 100_000; i++) {
    pipeline = pipeline.andThen(x -> x + 1);
}
~~~

This is an extremely deep composed function. Upon `apply`, the wrappers may create a **deeply nested call chain**, causing overhead or `StackOverflowError` depending on the implementation/JIT/stack. Do not assume creating a `Function` object automatically runs 100,000 steps without stack frames.

If the number of steps is generated dynamically and very large, a **sequential loop over a list of functions** controls the stack more explicitly:

~~~java
static int runSteps(
        int input,
        java.util.List<java.util.function.IntUnaryOperator> steps) {
    int value = input;
    for (var step : steps) {
        value = step.applyAsInt(value);
    }
    return value;
}
~~~

A private loop does not make the operation impure if the functions are pure and the input list is stable. Consider overflow/termination according to the domain.

### 22.5. JIT Can Inline, but Zero-Cost Is Not Guaranteed

Small lambdas can be JIT-optimized under favorable conditions; the compiler can inline many calls. However, never assert:

~~~text
Function composition is always as fast as a direct expression.
~~~

or:

~~~text
Every call to Function.andThen always allocates N objects on the heap.
~~~

Performance depends on lambda shape, megamorphic call sites, warmup, escape analysis, and workload. If the path is a hot path, use JMH/profiler to compare direct code, a `Function` pipeline, and primitive-specialized operators.

### 22.6. Consequences of Mutable State Captured by Closures

~~~java
int[] factor = {2};
Function<Integer, Integer> multiply = x -> x * factor[0];

System.out.println(multiply.apply(3)); // 6
factor[0] = 5;
System.out.println(multiply.apply(3)); // 15
~~~

`factor` is a captured reference variable (effectively final), yet **the referenced array remains mutable**. The same input `3` produces different results because the true inputs of the function include the hidden `factor[0]`. Do not deduce from “captured local variable” that a lambda is always pure or immutable.

### 22.7. Stream Composition Has Different Traversal Conditions

~~~java
long n = java.util.List.of(1, 2, 3).stream()
    .peek(System.out::println)
    .count();
~~~

For a sized source, `count()` can compute the element count **without invoking `peek`**. Similarly, `anyMatch` can short-circuit. Therefore, **mandatory side effects** must not be placed inside intermediate Stream callbacks relying on invocation count as a contract.

Unlike `Function.andThen` applied directly to a single value, Streams have their own optimizations and traversal mechanisms; do not conflate the two abstractions into a single execution model just because both use lambdas.

## 23. Common Misconceptions About Function Composition

| Misconception | Accurate Understanding |
| --- | --- |
| “`g ∘ f` means call g first.” | Compute `f(x)` first, then `g`. |
| “`f.andThen(g)` is equivalent to `f.compose(g)`.” | `andThen`: f then g; `compose`: g then f. |
| “Two functions with the same return type can always be composed.” | Must compare the **output of the first** with the **input of the next**. |
| “`Integer -> Number` and `Number -> Integer` are equally safe.” | `Integer` can enter a `Number` consumer; the reverse is not guaranteed. |
| “Casting can solve any mismatch.” | Casting can turn compile errors into runtime `ClassCastException`. |
| “If types connect, business logic is right.” | Domain conditions, invariants, and rule order must still hold. |
| “Composition is commutative.” | Usually not; swapping f and g can change the output. |
| “Composition is not associative.” | It satisfies associativity for grouping steps while preserving order. |
| “The identity law requires two Functions to be the same object.” | The law is about **results by value**, not Java reference identity. |
| “`Function.identity()` turns null into an empty string.” | Identity returns the input unchanged, including null. |
| “Calling `.andThen()` immediately runs the callbacks.” | It only builds the function; callbacks run upon `apply`. |
| “`andThen` guarantees total time equals the sum of independent steps.” | JIT, allocation, GC, and resources affect runtime. |
| “`Optional<Integer>` can pass directly into `Integer -> String`.” | Requires `Optional.map`/`flatMap`/`orElse` to handle context. |
| “`Optional.map` and `flatMap` are identical.” | `flatMap` avoids nested contexts when the mapper returns `Optional`. |
| “`Result.map` automatically accumulates all errors.” | Fail-fast Result and accumulating Validation have distinct rules. |
| “A lambda passed to `Result.map` is always pure.” | Callbacks can still mutate state or perform I/O. |
| “`Predicate.and` is like `Function.andThen`.” | Predicates check logic on the same input, with short-circuiting. |
| “`Consumer.andThen` passes the first consumer's return value.” | Consumer returns `void`; both receive the same input in order. |
| “All Java functional interfaces have `compose`.” | Check the specific API; `IntFunction` lacks `.compose` unlike Function. |
| “Java generics are automatically covariant.” | `List<Integer>` is not a subtype of `List<Number>`; wildcards serve specific roles. |
| “Type inference will always pick the right overload.” | Some cases need a target type or lambda to clarify intent. |
| “Boxing does not change null behavior.” | Unboxing `null` causes `NullPointerException`. |
| “`record`/`final` prevents closures from reading mutable state.” | Closures can hold references to mutable arrays/maps. |
| “A pipeline passing sample inputs is total.” | Must still consider null, overflow, parse errors, division by 0, missing SKUs. |
| “Pure functions allow swapping discount and tax.” | Purity does not prove operations commute. |
| “`Stream.peek` always runs once per element.” | Terminal operations/lazy optimizations may skip traversal. |
| “Very long composed functions never overflow the stack.” | Deeply nested wrappers can cause overhead or stack overflow. |
| “Chaining functions is always faster than intermediate variables.” | Requires benchmarking and code clarity; no universal guarantee. |
| “`Result` solves database timeouts and transactions.” | I/O effects need proper protocols in the shell. |

### 23.1. Diagnosing Type Mismatches With Three Questions

When the compiler reports that `.andThen()`/`.compose()` cannot be used, check:

1. **What input/output types does the current function have?** Write out `Function<A,B>` completely.
2. **What input/output types does the next function have?** Write out `Function<C,D>`.
3. **Can a value of type `B` be passed to parameter `C`?** If not, a **valid, meaningful conversion** is needed, not a blind cast.

If types match yet runtime errors occur, check **null, preconditions, parsing, overflow, effects, or context**.

## 24. Practice Exercises With Solutions

Exercises progress from composing two functions and Java type analysis to composing via `Optional`/`Result`. For generic code snippets, assume `java.util.function.*` and related types are imported.

### Exercise 1 — Compute \(g \circ f\)

Given \(f(x)=x+4\), \(g(x)=3x\). Compute \((g\circ f)(2)\).

**Solution:** `f(2)=6`, `g(6)=18`. Result is **18**. The order is `f` then `g`.

### Exercise 2 — Compute \(f \circ g\)

Using the same two functions as Exercise 1, compute \((f\circ g)(2)\).

**Solution:** `g(2)=6`, `f(6)=10`. Result is **10**, different from 18. This is a counterexample to commutativity.

### Exercise 3 — Write the Correct Signature of a Composition

Given `f: String -> Integer`, `g: Integer -> Boolean`. What is the type of `g ∘ f`?

**Solution:** `String -> Boolean`, which in Java can be `Function<String,Boolean>`.

### Exercise 4 — Why Types Do Not Match?

Given `f: String -> Integer`, `g: Boolean -> String`. Can we connect `f.andThen(g)`?

**Solution:** No. `Integer` is not `Boolean`. An intermediate function `Integer -> Boolean` is needed, e.g., `n -> n > 0`, if that matches business meaning.

### Exercise 5 — Subtype at Output

Given `parse: String -> Integer`, `show: Number -> String`. Is `parse.andThen(show)` valid?

**Solution:** Yes. `Integer` is a subtype of `Number`; `Function.andThen` allows `after` to consume a supertype of the output.

### Exercise 6 — Wrong Subtype Direction

Given `choose: String -> Number`, `onlyInt: Integer -> String`. Can they be composed directly?

**Solution:** Unsafe, because `choose` could return `Double`. Fix by using `Number -> String`, or check/narrow the result into `Integer` with `Result<Integer>` before calling the specialized function.

### Exercise 7 — Convert `andThen` to `compose`

~~~java
Function<String, String> strip = String::strip;
Function<String, Integer> length = String::length;
Function<String, Integer> p = strip.andThen(length);
~~~

**Question:** Write the same order using `compose`.

**Solution:**

~~~java
Function<String, Integer> p = length.compose(strip);
~~~

Both mean `length(strip(input))`.

### Exercise 8 — Two Non-Commutative Operations

~~~java
Function<Integer,Integer> add = n -> n + 2;
Function<Integer,Integer> square = n -> n * n;
~~~

Compute `add.andThen(square).apply(3)` and `square.andThen(add).apply(3)`.

**Solution:** `(3+2)^2=25`; `3^2+2=11`. Same types, different results.

### Exercise 9 — Identity Function

With `Function<String,String> strip`, does `strip.andThen(Function.identity())` change the result?

**Solution:** Does not change the value on valid inputs. Right identity law; does not require the new `Function` object to be the same object as `strip`.

### Exercise 10 — Associativity

~~~text
f: String -> String
g: String -> Integer
h: Integer -> Boolean
~~~

What common type do `f.andThen(g).andThen(h)` and `f.andThen(g.andThen(h))` share?

**Solution:** Both have type `String -> Boolean` and the same order `f -> g -> h`. They are equivalent in results over the domain of well-defined functions; they **do not** swap `f`, `g`, `h`.

### Exercise 11 — Creating a Pipeline Does Not Execute It

~~~java
Function<String,String> f = s -> {
    System.out.println("called");
    return s.strip();
};
Function<String,String> p = f.andThen(Function.identity());
~~~

**Question:** Does creating variable `p` print `"called"` yet?

**Solution:** Not yet. `f` runs when `p.apply(input)` is called, not when `.andThen` constructs the new function.

### Exercise 12 — Compiles but Fails at Runtime

~~~java
Function<String,Integer> parse = Integer::parseInt;
Function<Integer,Integer> div = n -> 100/n;
~~~

What error does `parse.andThen(div).apply("0")` produce?

**Solution:** `ArithmeticException` due to division by 0. The two functions match in types, but the domain precondition of `div` is not guaranteed. `"abc"` causes `NumberFormatException` in `parse`.

### Exercise 13 — Why Doesn't `Optional` Match?

~~~text
parse: String -> Optional<Integer>
show: Integer -> String
~~~

Why can't we write `parse.andThen(show)`?

**Solution:** The result of `parse` is `Optional<Integer>`, not `Integer`. We can write:

~~~java
String output = parse.apply("12")
    .map(show)
    .orElse("Invalid number");
~~~

Here `parse` and `show` are assumed to be declared with the stated signatures.

### Exercise 14 — `map` or `flatMap` With Optional?

~~~text
positive: Integer -> Optional<Integer>
~~~

When applying to `Optional<Integer>`, what should be used to avoid creating `Optional<Optional<Integer>>`?

**Solution:** Use `.flatMap(positive)` or `maybe.flatMap(n -> positive.apply(n))` depending on function form. `.map(positive)` nests the context by one level.

### Exercise 15 — `Optional.map` When Callback Returns Null

What does `Optional.of(1).map(n -> (String)null)` return?

**Solution:** `Optional.empty()`. In Java Optional, `map` uses `ofNullable` semantics; a callback returning null can mask a bug if the contract forbids null.

### Exercise 16 — `Optional.flatMap` When Callback Returns Null

Does `Optional.of(1).flatMap(n -> null)` return `Optional.empty()`?

**Solution:** No. `flatMap` requires the mapper to return a non-null Optional; Java throws `NullPointerException`. Return `Optional.empty()` explicitly.

### Exercise 17 — Errors With Reasons

An API must distinguish `"sku.required"`, `"sku.invalid"`, and `"sku.not_found"`. Should it use a single `Optional.empty()`?

**Solution:** Insufficient information. Use `Result<Sku/Quote>` with `Issue(path,code)` or a sealed outcome with explicit error branches.

### Exercise 18 — `Result.map` Does Not Run on Fail

Given `Fail(quantity.invalid)` and callback `x -> x+1`. What is the result of `map` in the case study?

**Solution:** Still `Fail(quantity.invalid)`, callback does not run. This is the short-circuit contract of `Result`, not “the function is always invoked once”.

### Exercise 19 — `Result.flatMap` Avoids Nested Contexts

~~~text
normalize : Raw -> Result<Normalized>
parse     : Normalized -> Result<Order>
~~~

**Question:** Why is `normalize(raw).map(parse)` not the desired result flow?

**Solution:** It would produce `Result<Result<Order>>`. Use `normalize(raw).flatMap(parse)` to obtain `Result<Order>` and propagate `Fail` if normalize fails.

### Exercise 20 — Two Kinds of Validation

A form has errors in `name`, `quantity`, and `price`. Should we expect `Result.flatMap` to accumulate all three errors automatically?

**Solution:** No. `Result.flatMap` is typically **fail-fast**. If the three validators are independent and all errors must be returned, use **Applicative-style accumulating Validation** or collect a list of Issues before constructing the domain object.

### Exercise 21 — `Predicate` Differs From Composition

~~~java
Predicate<String> notBlank = s -> !s.isBlank();
Predicate<String> small = s -> s.length() <= 10;
Predicate<String> valid = notBlank.and(small);
~~~

Does `and` pass the boolean from `notBlank` into `small`?

**Solution:** No. Both predicates accept **the same `String`**; `and` performs logical short-circuiting. If `notBlank` is false, `small` does not need to run.

### Exercise 22 — `Consumer` Sequencing Effects

Can `Consumer<String> save` and `Consumer<String> log` use `.andThen()`? Are they pure?

**Solution:** They can be sequenced `save` then `log`, both taking the same input. However, they perform I/O or mutation by design; they must not be treated as pure transformations that can be unconditionally memoized.

### Exercise 23 — `BiFunction` and Output

~~~java
BiFunction<Integer,Integer,Integer> sum = Integer::sum;
Function<Integer,String> show = n -> "sum=" + n;
~~~

**Question:** How many parameters does the result of `sum.andThen(show)` take?

**Solution:** It still takes **two** parameters `(Integer,Integer)` and returns `String`; its type is `BiFunction<Integer,Integer,String>`. `andThen` only chains onto the **result**, without eliminating parameters.

### Exercise 24 — Binding One Parameter

How do you turn `BiFunction<Integer,Integer,Integer> add` into an `Integer -> Integer` function that always adds 8?

**Solution:** Use `Function<Integer,Integer> plusEight = x -> add.apply(x,8);`, or the `bindSecond(add,8)` helper from the lesson. If the fixed value is a mutable object, closure capture and ownership must be examined.

### Exercise 25 — Primitive Composition

~~~java
IntUnaryOperator plusTwo = n -> n + 2;
IntUnaryOperator square = n -> n*n;
~~~

Compute `plusTwo.compose(square).applyAsInt(3)`.

**Solution:** `square` runs first: `9`, then `plusTwo`: **11**. With `.andThen(square)` it would be **25**.

### Exercise 26 — Overflow and Type Compatibility

Does `IntUnaryOperator doubleIt = n -> n*2` on `Integer.MAX_VALUE` return the exact mathematical integer?

**Solution:** No. It gives `-2` due to `int` wraparound. For exactness on large numbers, use `BigInteger`; to report overflow errors, use `Math.multiplyExact` and a corresponding error contract.

### Exercise 27 — Closure Capturing Mutable Array

~~~java
int[] factor = {2};
Function<Integer,Integer> multiply = x -> x * factor[0];
factor[0] = 5;
~~~

Does `multiply.apply(3)` give the same result before and after modifying the array?

**Solution:** No. Before modifying it is `6`, after modifying it is `15`. The closure holds a reference to a **mutable array**, so the function depends on state outside parameter `x`.

### Exercise 28 — Quote Case Study

SKU `JAVA` price 1000 units, quantity 2, discount 10%, tax 8% **on net**. Total payable?

**Solution:**

~~~text
subtotal = 2 × 1000 = 2000
discount = 200
net = 1800
tax = 144
total = 1944
~~~

In `CompositionOrderDemo`, `evaluate(new RawOrder(" java ","2"), ...)` returns `Ok(Quote total=1944)`.

### Exercise 29 — Data Error Case Study

With `RawOrder("JAVA","2147483648")`, where does the pipeline stop?

**Solution:** `normalize` produces a valid `NormalizedOrder`; `parse` sees a value greater than `Integer.MAX_VALUE` and returns `Fail(quantity.out_of_range)`. `quote` **does not run**.

### Exercise 30 — Pipeline Permutation and Reordering Rights

A pipeline uses `normalize -> validate -> quote -> format`. Could `format` be moved before `quote` if both functions returned `String` in some API version?

**Solution:** Cannot be concluded from types alone. `format` might discard exact numeric data or turn a domain value into a display string unsuitable for computation. Check **semantics and invariants**; formatting normally belongs at the final step.

### Exercise 31 — Are Stream Callbacks Guaranteed to Run?

~~~java
long count = List.of(1,2,3).stream()
    .peek(System.out::println)
    .count();
~~~

**Solution:** Cannot rely on this to guarantee printing three lines: `count()` can use the source size without traversing through `peek`. Mandatory side effects must live at proper boundaries.

### Exercise 32 — Overly Deep Pipeline

Why is composing 100,000 `Function<Integer,Integer>` instances not automatically efficient?

**Solution:** It can create many wrappers, deeply nested calls, stack pressure, or runtime overhead. For very long dynamically built pipelines, looping over a list of `IntUnaryOperator` can be easier to control; benchmark and specify overflow behavior.

### Exercise 33 — Checking Laws by Value

Why should JUnit write `assertEquals(f.apply(x), f.andThen(Function.identity()).apply(x))` instead of `assertSame(f, f.andThen(Function.identity()))`?

**Solution:** The identity law states **two functions produce the same value for the same input**. Java does not require `Function` instances to be the same object reference or for `equals` to recognize mathematical equivalence.

### Exercise 34 — Redesigning a Hard-to-Compose Function

A method takes a raw String, reads the DB itself, parses a number, computes a sum, logs, and returns a `long`. Propose how to split it into an FP pipeline.

**Suggested solution:**

~~~text
Shell:
  decode request + snapshot catalog/policy

Core:
  normalize : Raw -> Result<Normalized>
  parse     : Normalized -> Result<ValidOrder>
  quote     : (ValidOrder,Catalog,Policy) -> Result<Quote>
  format    : Quote -> ResponseDto

Shell:
  persistence, audit, network response
~~~

Compose `Result` steps with `flatMap`, and use `map` when callbacks return pure values. Every step must have **clear types and errors**, regardless of whether the code is short or long.

## 25. Function Composition Pipeline Design Checklist

### 25.1. Types and Order

1. **Are `A -> B` signatures written down for every step?**
2. **Can the previous step's output be passed into the next step's input?**
3. **Have you distinguished `f.andThen(g)` from `g.compose(f)`?**
4. **Is \(g\circ f\) read properly as running f first?**
5. **Are you assuming `Function<T,R>` is covariant/contravariant everywhere?**
6. **Have `? super` and `? extends` wildcards been checked against consumption/production directions?**
7. **Are you casting to `Object` just to silence the compiler?**
8. **Is a meaningful business type conversion adapter needed?**
9. **Should an intermediate type be named so readers understand it?**
10. **Are you confusing generic type matching with preconditions being satisfied?**

### 25.2. Composition Laws and Purity

11. **Are identity tests `f ∘ id = id ∘ f = f` checking output values?**
12. **Do associativity tests preserve the order f -> g -> h?**
13. **Do you avoid inferring commutativity from associativity?**
14. **Are non-commuting steps like tax/discount or decode/validate explicitly documented?**
15. **Are there hidden dependencies on clock, random, config, database, or mutable state?**
16. **Do closures capture mutable arrays, maps, or objects?**
17. **Do callbacks have side effects that change behavior under retry/memoization?**
18. **Have you distinguished private local mutation from mutating caller-owned data?**
19. **Have you distinguished value equality from reference identity of Functions/DTOs?**
20. **Are there tests confirming the same immutable input gives the same value across repeated runs?**

### 25.3. Errors, Null, and Context

21. **Are preconditions for null, empty, overflow, or positive quantities checked?**
22. **Are invalid data branches represented as typed errors or contracted exceptions?**
23. **Are you passing `Optional<T>` into a function expecting `T`?**
24. **If a mapper returns Optional/Result, have you considered `flatMap` to avoid nested contexts?**
25. **Does `Fail` propagate the error without running downstream callbacks?**
26. **Is accumulating Validation needed instead of fail-fast Result?**
27. **Is `Optional.empty()` hiding distinct error causes that must be differentiated?**
28. **Is there a risk of unboxing `null` to a primitive or bad casting?**
29. **Are parse errors, out-of-range numbers, unknown SKUs, and missing policies tested?**
30. **Are domain errors separated from timeouts/database failures?**

### 25.4. Java, Performance, and Architecture

31. **Did you choose the right interface (`Function`, `Predicate`, `Consumer`, `BiFunction`, or primitive specialization)?**
32. **Are you assuming `.andThen` is always pure even when using `Consumer`?**
33. **Are pipeline construction and `apply` clearly distinguished?**
34. **Is a very long function chain better controlled with a loop to avoid stack overhead?**
35. **Is mandatory I/O placed inside intermediate Stream callbacks?**
36. **Are you predicting performance solely from lambda count without measuring JIT/GC/boxing?**
37. **Are input lengths bounded and external data checked before heavy allocation?**
38. **Is the functional core on snapshots separated from the imperative I/O shell?**
39. **Are snapshots/configs/policies captured consistently and versioned when needed?**
40. **Is there a pipeline diagram showing result types, errors, and effectful steps?**

When a pipeline is hard to follow, **write the signatures side by side** and place arrows between each type. Most composition errors become obvious before even running a debugger.

## 26. Summary: Composition Starts From Type Contracts

We begin from:

\[
f:A\to B,\quad g:B\to C
\quad\Longrightarrow\quad
g\circ f:A\to C,
\]

with:

\[
(g\circ f)(x)=g(f(x)).
\]

In Java:

~~~java
Function<String, String> strip = String::strip;
Function<String, Integer> length = String::length;

Function<String, Integer> a = strip.andThen(length);
Function<String, Integer> b = length.compose(strip);

// Same transformation order:
// input -> strip -> length -> Integer
~~~

Two core laws help us assemble steps in an easily reasoned way:

~~~text
Identity:
  id -> f == f -> id == f

Associativity:
  (f -> g) -> h == f -> (g -> h)
  The order is always f -> g -> h.
~~~

However, they **do not mean composition is commutative**. `g ∘ f` and `f ∘ g` are often different, or one direction may not even be **type-compatible**. Nor can we infer that code that compiles is always safe: value domains, null, exceptions, preconditions, rounding, and business semantics still require verification.

When a step returns `Optional<T>` or `Result<T>`, the type carries a **context**. To connect the next step, use `map` when transforming pure values, `flatMap` when the callback itself returns a matching context, and model failure branches appropriately. This is the natural bridge from **function composition** to **Functor/Monad** in functional programming thinking.

~~~text
       A --f--> B --g--> C
       |                  ^
       +------ g ∘ f -----+

       Raw
        |
        v
     Result<Validated>
        |
        | flatMap (fallible step)
        v
     Result<Domain>
        |
        | map (value-returning step)
        v
     Result<Output>
        |
        v
     Imperative shell: I/O, audit, response
~~~

**Practical rule:** whenever composing two functions, answer three questions — **“Does the output type match the input type?”, “Does that value satisfy the domain and invariants of the next step?”, “Does this order match business semantics and side-effect boundaries?”**. Only when all three questions have clear answers does composition truly become a foundation for building software that is **easy to test, easy to change, and easy to reason about in Functional Programming**.
