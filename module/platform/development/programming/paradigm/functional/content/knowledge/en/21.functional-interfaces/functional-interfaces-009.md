# compose, andThen, and Composition Order

In functional programming, **function composition** is a way to build a larger transformation out of smaller transformations. Instead of letting a single function normalize a string, parse a number, compute a score, and format the output all at once, we can separate them into functions with clear responsibilities and connect them in the right order.

In Java, the **java.util.function.Function<T, R>** interface provides two easily confused methods: **compose** and **andThen**. Both create a new `Function`, yet **they differ in which side is applied first**. Understanding this order precisely prevents business bugs, clarifies type signatures when chaining functions, controls side effects, and lets you reason about transformations using algebraic laws.

This lesson belongs to the **Java Functional Interfaces** chapter of the **FUNCTIONAL_PROGRAMMING** module. We study composition at the language-model level: higher-order functions, pure functions, immutable data, how steps are composed, and limits when callbacks throw exceptions or have side effects. Examples target Java 8+ unless noted otherwise.

## Learning Objectives

After this lesson, you will be able to:

1. State the two formulas accurately: **f.compose(g) = f(g(x))** and **f.andThen(g) = g(f(x))**.
2. Trace **input/output types** at each step and spot combinations that fail to compile.
3. Build pipelines from small `Function`s, using method references and `Function.identity` where appropriate.
4. Explain the **identity element** and **associativity** of pure function composition.
5. Distinguish **Function.andThen** from **BiFunction.andThen**, **Consumer.andThen**, **Predicate.and/or**, and **Comparator.thenComparing**.
6. Understand when a composed function **is created**, when the inner functions **actually run**, and how exceptions or side effects interact.
7. Choose transformation order in practical problems, test ordering, and recognize when composition is inappropriate.

## 1. Why Does Composition Order Matter?

Suppose a system receives a product code from a form. The code must have **leading/trailing whitespace stripped**, then be **uppercased**:

~~~java
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, String> upper = String::toUpperCase;

String raw = "  ab-17  ";

System.out.println(trim.apply(raw));             // "ab-17"
System.out.println(upper.apply(trim.apply(raw))); // "AB-17"
~~~

We want to express **upper after trim** as a reusable `Function`:

~~~java
Function<String, String> normalize =
    trim.andThen(upper);

System.out.println(normalize.apply("  ab-17  ")); // "AB-17"
~~~

Changing the order can alter the program's outcome, even if there exist inputs where results happen to match. For example, consider two functions:

~~~java
Function<String, String> prefix = s -> "ID:" + s;
Function<String, String> upperCase = String::toUpperCase;

String a = prefix.andThen(upperCase).apply("abc"); // "ID:ABC"
String b = upperCase.andThen(prefix).apply("abc"); // "ID:ABC"
~~~

In this example, the results happen to match because **prefix** is already uppercase. Now change the prefix to lowercase:

~~~java
Function<String, String> lowerPrefix = s -> "id:" + s;

System.out.println(
    lowerPrefix.andThen(upperCase).apply("abc")
); // "ID:ABC"

System.out.println(
    upperCase.andThen(lowerPrefix).apply("abc")
); // "id:ABC"
~~~

The two compositions are not equivalent in general. That means **composition is associative, not commutative**: you may change grouping under certain conditions, but you may not arbitrarily swap the positions of steps.

## 2. Signature and Notation of `Function`

`Function<T,R>` has the abstract method:

~~~java
R apply(T value);
~~~

It describes a transformation from **T** to **R**. `compose` and `andThen` are **default methods** of this interface; they **return a new Function**, rather than immediately running on a value.

### 2.1. `andThen`: Going Left to Right

~~~text
f : A -> B
g : B -> C

f.andThen(g) : A -> C

f.andThen(g).apply(x) = g(f(x))

Read: "run f first, then run g".
~~~

~~~java
import java.util.function.Function;

Function<Integer, Integer> addThree = n -> n + 3;
Function<Integer, Integer> doubleValue = n -> n * 2;

Function<Integer, Integer> pipeline =
    addThree.andThen(doubleValue);

System.out.println(pipeline.apply(5)); // (5 + 3) * 2 = 16
~~~

**addThree** runs first because it sits on the left of `andThen`; the intermediate result `8` is passed into `doubleValue`.

### 2.2. `compose`: Executing the Argument First

~~~text
f : B -> C
g : A -> B

f.compose(g) : A -> C

f.compose(g).apply(x) = f(g(x))

Read: "run g first, then run f".
~~~

~~~java
Function<Integer, Integer> addThree = n -> n + 3;
Function<Integer, Integer> doubleValue = n -> n * 2;

Function<Integer, Integer> pipeline =
    addThree.compose(doubleValue);

System.out.println(pipeline.apply(5)); // (5 * 2) + 3 = 13
~~~

**doubleValue** is the argument to `compose`, so it runs before `addThree`. Confusing this meaning easily causes arithmetic bugs or alters data-processing rules.

### 2.3. Two Ways to Express the Same Order

~~~text
f.compose(g) = g.andThen(f)

f.andThen(g) = g.compose(f)
~~~

Example:

~~~java
Function<Integer, Integer> addThree = n -> n + 3;
Function<Integer, Integer> doubleValue = n -> n * 2;

Function<Integer, Integer> first =
    addThree.compose(doubleValue);

Function<Integer, Integer> second =
    doubleValue.andThen(addThree);

System.out.println(first.apply(5));  // 13
System.out.println(second.apply(5)); // 13
~~~

Here we consider **behavior when calling `apply`**; we are not claiming `first` and `second` are the same Java object.

### 2.4. Quick-Reference Table to Avoid Confusion

| Syntax | First step | Second step | Formula on `x` |
| --- | --- | --- | --- |
| `f.andThen(g)` | `f` | `g` | `g(f(x))` |
| `f.compose(g)` | `g` | `f` | `f(g(x))` |
| `g.andThen(f)` | `g` | `f` | `f(g(x))` |
| `g.compose(f)` | `f` | `g` | `g(f(x))` |

**Memory tip:** `andThen` reads forward like a workflow; `compose` reads inside-out like mathematical nested parentheses. Even so, whenever in doubt, rewrite into **f(g(x))** or **g(f(x))**.

## 3. Reading Types Accurately When Composing

Transformation order is not only about output values. With Java generics, **the output of the earlier step must be compatible with the input of the next step**.

### 3.1. Type-Changing Pipeline Example

~~~java
import java.util.function.Function;

Function<String, Integer> length = String::length;
Function<Integer, Double> half =
    number -> number / 2.0;
Function<Double, String> describe =
    value -> "Half length: " + value;

Function<String, String> report =
    length.andThen(half).andThen(describe);

System.out.println(report.apply("abcdef"));
// "Half length: 3.0"
~~~

Tracing the types:

~~~text
String
  | length
  v
Integer
  | half
  v
Double
  | describe
  v
String
~~~

`report` accepts `String` and returns `String`. Each `Function` handles one responsibility. There is no need to create a custom `Pipeline` class just to compose these steps.

### 3.2. Same Pipeline Using `compose`

~~~java
Function<String, String> report =
    describe.compose(half).compose(length);
~~~

Reading strictly left-to-right makes it easy to misread `describe` as running first. Yet the formula is:

~~~text
describe.compose(half).compose(length)
  = x -> describe(half(length(x)))

Execution order: length -> half -> describe
~~~

When steps form a natural business sequence, **`andThen` is usually easier to read** because function names appear in execution order. `compose` is useful when saying "first preprocess input for function `f`" or when thinking in mathematical composition notation.

### 3.3. A Type-Incompatible Combination

~~~java
Function<String, Integer> length = String::length;
Function<Double, String> describe =
    d -> "Value: " + d;

// DOES NOT COMPILE: describe expects Double,
// but length returns Integer.
// Function<String, String> bad = length.andThen(describe);
~~~

`Integer` does not automatically convert to `Double` merely because both are numeric wrappers; `Function` generics do not behave like primitive numeric promotions. An explicit conversion step can be inserted:

~~~java
Function<Integer, Double> toDouble =
    Integer::doubleValue;

Function<String, String> good =
    length.andThen(toDouble).andThen(describe);

System.out.println(good.apply("Java")); // "Value: 4.0"
~~~

### 3.4. Generic Signatures of Both Methods

On `Function<T,R>`:

~~~java
<V> Function<V, R> compose(
    Function<? super V, ? extends T> before);

<V> Function<T, V> andThen(
    Function<? super R, ? extends V> after);
~~~

These are the conceptual signatures corresponding to the default methods in `java.util.function.Function`. **`compose`** requires a function producing something compatible with `T` to **feed into the current Function**. **`andThen`** requires a function accepting result `R` to **process next**.

The **`? super`** and **`? extends`** wildcards allow combining types along inheritance hierarchies safely. Still, to read and debug, first write out the step table **A -> B -> C** rather than trying to deduce mechanically from wildcards.

### 3.5. An Example with Supertype/Subtype Relationships

~~~java
import java.util.function.Function;

Function<Number, String> numberLabel =
    n -> "Number " + n;

Function<Integer, Integer> square =
    n -> n * n;

Function<Integer, String> labelSquare =
    square.andThen(numberLabel);

System.out.println(labelSquare.apply(5)); // "Number 25"
~~~

`Function<Number,String>` accepts `Number`, so it can handle the `Integer` output of `square`. **`Function<Number,String>` itself is not a `Function<Integer,String>`** under ordinary generic assignment rules; it is the flexible wildcard signature of `andThen` that allows this combination.

## 4. What Happens When Invoking a Composed Function?

### 4.1. Building a `Function` Does Not Execute Its Steps Yet

~~~java
import java.util.function.Function;

Function<Integer, Integer> stepA = n -> {
    System.out.println("A");
    return n + 1;
};

Function<Integer, Integer> stepB = n -> {
    System.out.println("B");
    return n * 2;
};

Function<Integer, Integer> process =
    stepA.andThen(stepB);

// Up to here, neither A nor B has been printed.

int result = process.apply(3);
// Prints:
// A
// B
// result = 8
~~~

For ordinary `Function`s, `andThen` and `compose` **build a new Function**. The data-processing steps only execute when **`apply`** is invoked on the composed `Function`. This is deferral of **callback invocation** via function creation, not async execution, thread creation, or automatic result caching (*memoization*).

### 4.2. `andThen` Invokes Steps Sequentially Using the Prior Result

~~~text
process = stepA.andThen(stepB)

process.apply(3)
     |
     v
stepA.apply(3) -> 4
     |
     v
stepB.apply(4) -> 8
     |
     v
Returns 8
~~~

There is no automatic parallel execution: **stepB takes the result of stepA**, so it must wait for `stepA` to return. If `apply` is invoked a second time, the steps normally run a second time.

### 4.3. `compose` Reverses Callback Order

~~~java
Function<Integer, Integer> reverse =
    stepA.compose(stepB);

int result = reverse.apply(3);
// Prints:
// B
// A
// result = 7
~~~

This time `stepB` runs first: `3 * 2 = 6`, then `stepA` adds `1` to yield `7`. Tests with logging callbacks help **observe ordering**, though in production you should generally avoid making side effects an unnecessary part of a data-transformation pipeline.

## 5. Identity and Composition Laws

### 5.1. The Identity Function

**`Function.identity()`** returns a `Function<T,T>` that leaves its value unchanged:

~~~java
import java.util.function.Function;

Function<String, String> identity =
    Function.identity();

System.out.println(identity.apply("FP")); // "FP"
~~~

For a function `f: A -> B`, composing with identity on the matching type side preserves value behavior:

~~~text
id : A -> A
f  : A -> B

id.andThen(f) = f
f.compose(id) = f
~~~

Identity can also be placed on the output side:

~~~text
f.andThen(idB) = f
idB.compose(f) = f
~~~

In the notation above, **idB** is the identity function `B -> B`. Equalities are understood in terms of **application results**, not requiring identical `Function` object references.

~~~java
Function<Integer, Integer> addOne = n -> n + 1;

Function<Integer, Integer> left =
    Function.<Integer>identity().andThen(addOne);

Function<Integer, Integer> right =
    addOne.andThen(Function.identity());

System.out.println(left.apply(5));  // 6
System.out.println(right.apply(5)); // 6
~~~

### 5.2. Associativity

Given `f: A -> B`, `g: B -> C`, and `h: C -> D`:

~~~text
(f.andThen(g)).andThen(h)
    =
f.andThen(g.andThen(h))

Both execute: f -> g -> h
Both have shape: A -> D
~~~

Example:

~~~java
Function<Integer, Integer> plusTwo = n -> n + 2;
Function<Integer, Integer> timesThree = n -> n * 3;
Function<Integer, String> label = n -> "Result: " + n;

Function<Integer, String> firstGrouping =
    plusTwo.andThen(timesThree).andThen(label);

Function<Integer, String> secondGrouping =
    plusTwo.andThen(timesThree.andThen(label));

System.out.println(firstGrouping.apply(4));  // "Result: 18"
System.out.println(secondGrouping.apply(4)); // "Result: 18"
~~~

This law permits **changing parenthesization** when functions compose consistently, not swapping step order:

~~~text
f -> g -> h  (valid under associativity)
f -> h -> g  (does not follow from associativity)
~~~

In the mathematical model of **total, pure functions**, identity is the unit element and composition is associative. These properties support reasoning about and refactoring pipelines that do not depend on external state.

### 5.3. Composition Is Usually Not Commutative

~~~java
Function<Integer, Integer> plusOne = n -> n + 1;
Function<Integer, Integer> doubleIt = n -> n * 2;

System.out.println(
    plusOne.andThen(doubleIt).apply(3)
); // 8

System.out.println(
    doubleIt.andThen(plusOne).apply(3)
); // 7
~~~

**Associativity** changes grouping *while preserving order*. **Commutativity** swaps order; most compositions lack this property. In tests, pick operations that are **order-sensitive**, such as adding 1 and multiplying by 2, rather than two operations that happen to yield identical outputs.

## 6. Building Business Pipelines with `Function`

### 6.1. Normalization and Label-Building Workflow

Suppose we want to convert a raw product name into a display label:

~~~java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> trim =
    String::trim;

Function<String, String> upper =
    text -> text.toUpperCase(Locale.ROOT);

Function<String, Integer> countChars =
    String::length;

Function<Integer, String> describe =
    length -> "Code length: " + length;

Function<String, String> summary =
    trim.andThen(upper)
        .andThen(countChars)
        .andThen(describe);

System.out.println(summary.apply("  ab-123  "));
// "Code length: 6"
~~~

Every function depends only on its input and mutates no external variables. By **placing normalization semantics into small transformations**, we can test individual steps or swap out a specific policy.

Because these are identifiers, using **Locale.ROOT** avoids locale-dependent case-conversion differences from the host machine's default locale. Still, exact normalization rules depend on business needs: not every system should uppercase, strip all spaces, or treat Java `String.length` as display-character count.

### 6.2. Normalizing Before Checking a Condition

Example of a function checking length after stripping whitespace:

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

Function<String, String> trim = String::trim;
Predicate<String> atLeastThree =
    text -> text.length() >= 3;

Function<String, Boolean> isValidNormalized =
    trim.andThen(atLeastThree::test);

System.out.println(isValidNormalized.apply("  AB  ")); // false
System.out.println(isValidNormalized.apply("  ABC ")); // true
~~~

The resulting function has shape **String -> Boolean**. `Predicate` is specialized for booleans, whereas `Function.andThen` expects a compatible `Function` argument. The method reference **atLeastThree::test** adapts cleanly to `Function<String,Boolean>` (the boolean result gets boxed).

An alternative is keeping `Predicate` at the API level:

~~~java
Predicate<String> validCode =
    text -> atLeastThree.test(trim.apply(text));
~~~

Composition does not require using `compose`/`andThen` specifically to qualify as function composition: writing **g(f(x))** expresses it just as well.

### 6.3. Choosing the Right Error Boundary

Suppose we parse a numeric string to an integer:

~~~java
Function<String, String> trim = String::trim;
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> addTax =
    amount -> amount + 10;

Function<String, Integer> calculate =
    trim.andThen(parse).andThen(addTax);

System.out.println(calculate.apply(" 20 ")); // 30
~~~

This pipeline **can throw `NumberFormatException`** when the string is not a valid integer, and may overflow when adding large numbers. `Function.andThen` does not automatically convert exceptions into `Result` or `Optional` values.

If the problem needs controlled error reporting, design the parse step to return a **contextual result type** and use an appropriate combinator such as `flatMap` to avoid nested types. In that situation, chaining solely with plain `Function.andThen` is insufficient to model the full error policy.

## 7. Relationship Between `compose`/`andThen` and `Stream.map`

`Stream.map` takes a `Function` to transform each element. The following two styles produce **the same values** for pure functions:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

Function<String, String> trim = String::trim;
Function<String, Integer> length = String::length;

List<String> input = Arrays.asList(" A ", "Java", " FP  ");

List<Integer> twoMaps = input.stream()
    .map(trim)
    .map(length)
    .collect(Collectors.toList());

List<Integer> oneMap = input.stream()
    .map(trim.andThen(length))
    .collect(Collectors.toList());

System.out.println(twoMaps); // [1, 4, 2]
System.out.println(oneMap);  // [1, 4, 2]
~~~

One separates stages **at the Stream level**; the other composes the functions first and passes them to a single `map`. For pure transformations, both express **length(trim(x))** for each element.

However, do not claim the two programs always share **the exact same side-effect order, invocation schedule, or performance profile**. Streams can optimize pipelines, run in parallel if requested, and apply their own execution rules. When callbacks have side effects, reasoning by return values alone is insufficient.

### 7.1. Lambdas Can Be Reused Outside Streams

~~~java
Function<String, Integer> normalizedLength =
    trim.andThen(length);

int a = normalizedLength.apply("  XYZ  "); // 3
List<Integer> b = input.stream()
    .map(normalizedLength)
    .collect(Collectors.toList());
~~~

The composed function is independent of any container; it can be applied to a single value, passed to `Stream.map`, or supplied to any API accepting a compatible `Function`.

### 7.2. Intermediate Stream Operations Are Lazy; `Function` Does Not Manage Scheduling

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

Function<String, String> debugTrim = text -> {
    System.out.println("Trim: " + text);
    return text.trim();
};

Function<String, Integer> pipeline =
    debugTrim.andThen(String::length);

// No logs printed yet: only created the Function.
Stream<Integer> stream = Arrays.asList(" A ", " B ").stream()
    .map(pipeline);

// With a terminal operation like collect, callbacks must execute
// to produce output elements.
List<Integer> lengths = stream.collect(Collectors.toList());
~~~

In Java Streams, intermediate operations like `map` are typically lazy; merely building the pipeline does not traverse data. Yet that belongs to **Stream semantics**, not a general property guaranteed by `Function.compose` or `Function.andThen` for every API.

## 8. Not Every Functional Interface Has `compose`

Similar method names do not mean every interface composes by the same rules. Examine the signature and actual semantics of each type.

### 8.1. `BiFunction` Has `andThen`, Not `compose`

`BiFunction<T,U,R>` takes **two arguments** and returns `R`. Its **`andThen`** method uses `Function<? super R,? extends V>` to transform the result:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Integer> sum =
    (a, b) -> a + b;

Function<Integer, String> label =
    total -> "Total: " + total;

BiFunction<Integer, Integer, String> labeledSum =
    sum.andThen(label);

System.out.println(labeledSum.apply(3, 4)); // "Total: 7"
~~~

There is no **`BiFunction.compose`** in the standard API. To preprocess each input of a `BiFunction` separately, use a lambda or an explicitly typed helper:

~~~java
Function<String, Integer> parse = Integer::parseInt;
BiFunction<Integer, Integer, Integer> sum =
    (a, b) -> a + b;

BiFunction<String, String, Integer> parseAndSum =
    (left, right) -> sum.apply(
        parse.apply(left),
        parse.apply(right)
    );

System.out.println(parseAndSum.apply("4", "5")); // 9
~~~

**Note on Java evaluation order:** in the `sum.apply` call here, argument **`parse.apply(left)`** is evaluated before **`parse.apply(right)`** under left-to-right rules. If `parse(left)` throws an exception, `parse(right)` is never called. For pure functions this rarely matters, yet with side effects it requires careful analysis.

### 8.2. `Consumer.andThen`: Composing Two `void` Actions

`Consumer<T>` takes `T` and returns nothing. It has `andThen`, yet its meaning is **executing two actions in sequence on the same input**, rather than passing the first Consumer's output to the second Consumer.

~~~java
import java.util.function.Consumer;

Consumer<String> first =
    text -> System.out.println("A: " + text);
Consumer<String> second =
    text -> System.out.println("B: " + text);

Consumer<String> both = first.andThen(second);
both.accept("hi");

// A: hi
// B: hi
~~~

This is **`T -> void`** sequential composition of side effects. It differs from `Function.andThen`, where the second function receives **the transformed output** of the first function.

If `first` throws an exception, the second Consumer **does not execute**. `andThen` does not catch errors or create an atomic transaction.

### 8.3. `Predicate.and/or/negate`: Combining Conditions and Short-Circuiting

`Predicate<T>` is `T -> boolean`. It has **`and`**, **`or`**, and **`negate`**, not general `Function.compose`.

~~~java
import java.util.function.Predicate;

Predicate<String> nonBlank = s -> !s.trim().isEmpty();
Predicate<String> shortCode = s -> s.length() <= 8;

Predicate<String> valid =
    nonBlank.and(shortCode);

System.out.println(valid.test("SKU-01")); // true
System.out.println(valid.test("   "));    // false
~~~

`Predicate.and` tests the first predicate first, checking the second only when the first is true. `Predicate.or` skips the second when the first is true. This is **short-circuiting**, which matters when the second step is expensive or only safe after the first step.

~~~java
Predicate<String> notNull = s -> s != null;
Predicate<String> nonEmpty = s -> !s.isEmpty();

Predicate<String> safe = notNull.and(nonEmpty);
System.out.println(safe.test(null)); // false, does not call nonEmpty
~~~

`Predicate` is specialized for boolean logic; using `and`/`or` fits intent better than forcing every condition into `Function<T,Boolean>` and chaining with `andThen`.

### 8.4. `Comparator.thenComparing`: Checks Next Criterion Only on Ties

`Comparator<T>` has **`thenComparing`**, which is composition of comparison ordering, not `A -> B -> C` transformation composition.

~~~java
import java.util.Comparator;

record Product(String category, int price) {}

Comparator<Product> byCategory =
    Comparator.comparing(Product::category);

Comparator<Product> byCategoryThenPrice =
    byCategory.thenComparingInt(Product::price);
~~~

The example uses **`record`**, which became a standard feature in **Java 16**. If a project uses Java 8 through Java 15, replace `record` with an immutable class having two fields and corresponding getters; `Comparator` composition stays the same.

When two products have different categories, the comparator only checks `category`. When categories tie, it compares `price`. This differs from `Function.andThen` and `Consumer.andThen`; sharing the **`then`** word in the name does not mean the APIs work the same way.

**Remember:** always inspect the **SAM signature**, **return type**, and **conditions under which the next step runs** for the functional interface in use.

## 9. Exceptions, `null`, and Pipeline Short-Stopping

### 9.1. An Exception in an Earlier Step Prevents the Next Step from Running

~~~java
import java.util.function.Function;

Function<String, Integer> parse = Integer::parseInt;
Function<Integer, String> label =
    n -> "Value: " + n;

Function<String, String> pipeline =
    parse.andThen(label);

System.out.println(pipeline.apply("12")); // "Value: 12"

// When called with "not-a-number", parse throws
// NumberFormatException; label is never invoked.
// pipeline.apply("not-a-number");
~~~

`Function.andThen` does not **catch** exceptions. If the first step throws, the second step cannot receive an output and will not run. Likewise, in `f.compose(g)`, if `g` throws, `f` is skipped.

### 9.2. Return Types Do Not Enforce Non-Null Automatically

~~~java
Function<String, String> maybeNull =
    text -> text.isBlank() ? null : text;

Function<String, Integer> countChars =
    String::length;

Function<String, Integer> unsafe =
    maybeNull.andThen(countChars);

// unsafe.apply(" ") throws NullPointerException
// because countChars receives null.
~~~

**Version note:** `String.isBlank()` was added in Java 11; in Java 8 you can use `text.trim().isEmpty()` for a simple equivalent example, though Unicode whitespace rules differ slightly.

`Function` composition adds no automatic **non-null** guarantee. If a step can return null, state it explicitly in the contract or use **`Optional`**, **`Result`**, or a suitable domain type to handle absence/errors intentionally.

### 9.3. Null Function Arguments Are Typically Rejected When Composing

~~~java
import java.util.function.Function;

Function<String, Integer> length = String::length;

// INVALID AT RUNTIME:
// Function<String, Integer> invalid =
//     length.andThen(null);

// Likewise:
// length.compose(null);
~~~

By the standard `Function` contract, if **`before`** or **`after`** is null, **`NullPointerException`** is thrown when calling `compose`/`andThen` to build the `Function`, rather than waiting until `apply`. Passing a non-null `Function` **does not mean** that `Function` will always return non-null values.

### 9.4. Handling Errors as Data When Business Logic Requires It

For instance, instead of letting parsing throw exceptions outward, we can return an `Optional` and chain via `Optional` rules:

~~~java
import java.util.Optional;
import java.util.function.Function;

static Optional<Integer> parseIntOptional(String raw) {
    try {
        return Optional.of(Integer.parseInt(raw));
    } catch (NumberFormatException ex) {
        return Optional.empty();
    }
}

Function<String, String> trim = String::trim;
Function<Integer, String> label =
    n -> "Number " + n;

Function<String, Optional<String>> safeLabel =
    trim.andThen(CompositionExample::parseIntOptional)
        .andThen(option -> option.map(label));
~~~

This snippet assumes **`parseIntOptional`** is a static method in class **`CompositionExample`**. It illustrates using one `Function` step to produce an `Optional` and a subsequent step to map inside `Optional`. If the problem needs **to preserve failure reasons**, `Optional.empty` lacks enough information; use a result type with an error branch, such as an application-defined `Result`.

Do not catch every `RuntimeException` and turn it into `Optional.empty`, as that can mask programming bugs. Catching `NumberFormatException` specifically here is a **data-parsing error conversion policy**, not an inherent property of `compose`/`andThen`.

## 10. Composition and Side Effects: What Is Preserved?

Composition laws work best when `f`, `g`, and `h` are **pure functions**: same input yields same output, no external state mutation, and no dependence on timing or I/O. When callbacks log, send HTTP requests, or mutate data, execution order becomes part of the contract.

### 10.1. Observing Side Effects in Order

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

List<String> trace = new ArrayList<>();

Function<Integer, Integer> addOne = n -> {
    trace.add("addOne(" + n + ")");
    return n + 1;
};

Function<Integer, Integer> doubleIt = n -> {
    trace.add("doubleIt(" + n + ")");
    return n * 2;
};

int result = addOne.andThen(doubleIt).apply(3);
// result = 8
// trace = ["addOne(3)", "doubleIt(4)"]

trace.clear();

int reverse = addOne.compose(doubleIt).apply(3);
// reverse = 7
// trace = ["doubleIt(3)", "addOne(6)"]
~~~

Switching between **`andThen`** and **`compose`** without also swapping the functions' positions reverses **the invocation order** and can reverse observable behavior. This order is especially critical when the later step relies on a mutation performed by the earlier step.

### 10.2. Regrouping Differs from Reordering

~~~text
Valid by associativity:
(f.andThen(g)).andThen(h)
    ~
f.andThen(g.andThen(h))

No general law:
f.andThen(g)
    ~
g.andThen(f)
~~~

For ordinary `Function`s, the first two groupings still invoke **`f`, `g`, `h`** in the exact same order on `apply`. However, when reasoning more broadly about pipeline optimizations, consider **exceptions, Function preparation, stateful callbacks, concurrency, mutable data, and equivalence relations**. Value equality alone is not enough to conclude two effectful programs are equivalent in every environment.

### 10.3. Captured Variables Can Make a Function State-Dependent

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger counter = new AtomicInteger(0);

Function<Integer, Integer> withCounter =
    n -> n + counter.incrementAndGet();

System.out.println(withCounter.apply(10)); // 11
System.out.println(withCounter.apply(10)); // 12
~~~

Two calls with the same argument `10` produce different outputs. Even though `Function` is properly typed and the lambda is concise, this function is **not pure**. `AtomicInteger` makes counting itself atomic, not pure.

### 10.4. Composition Does Not Turn Actions into a Transaction

~~~java
Function<Order, Order> save = order -> {
    repository.save(order); // Side effect.
    return order;
};

Function<Order, Order> notify = order -> {
    mailer.send(order); // Side effect.
    return order;
};

Function<Order, Order> process =
    save.andThen(notify);
~~~

This snippet is only a **sketch** with application-defined `Order`, `repository`, and `mailer`. If `save` succeeds and `notify` fails, what was saved may remain persisted. `Function.andThen` **does not provide rollback, retry, idempotency, or transactions**. Separate pure decisions from side-effect orchestration when workflows involve multiple critical I/O operations.

## 11. Testing Ordering and Laws

### 11.1. Pick Inputs Sensitive to Order

~~~java
import java.util.function.Function;

Function<Integer, Integer> addTwo = n -> n + 2;
Function<Integer, Integer> triple = n -> n * 3;

int a = addTwo.andThen(triple).apply(4); // 18
int b = addTwo.compose(triple).apply(4); // 14

if (a != 18 || b != 14) {
    throw new AssertionError("Wrong composition order");
}
~~~

When both `Function`s only uppercase, or one returns a constant causing outputs to match across inputs, tests easily miss reversed-order bugs. **Add then multiply** is a good test case because it is non-commutative and easy to compute by hand.

### 11.2. Verifying Two Ways of Expressing the Same Order

~~~java
import java.util.function.Function;

Function<Integer, Integer> f = n -> n + 2;
Function<Integer, String> g = n -> "Number " + n;

for (int input : new int[] {-2, 0, 5, 10}) {
    String first = f.andThen(g).apply(input);
    String second = g.compose(f).apply(input);

    if (!first.equals(second)) {
        throw new AssertionError("Mismatch at " + input);
    }
}
~~~

This illustrates testing a **composition identity** across several sample values. It is not a universal proof over all possible `Function`s; reasoning from the definitions of both methods remains essential.

### 11.3. Checking Identity

~~~java
Function<Integer, Integer> square = n -> n * n;
Function<Integer, Integer> identity =
    Function.identity();

for (int x : new int[] {-3, -1, 0, 2, 5}) {
    int expected = square.apply(x);
    int beforeIdentity = identity.andThen(square).apply(x);
    int afterIdentity = square.andThen(identity).apply(x);

    if (expected != beforeIdentity ||
        expected != afterIdentity) {
        throw new AssertionError("Identity law violated");
    }
}
~~~

### 11.4. Checking Associativity

~~~java
Function<Integer, Integer> addOne = n -> n + 1;
Function<Integer, Integer> timesTwo = n -> n * 2;
Function<Integer, String> label = n -> "Value " + n;

Function<Integer, String> left =
    addOne.andThen(timesTwo).andThen(label);

Function<Integer, String> right =
    addOne.andThen(timesTwo.andThen(label));

for (int x : new int[] {-5, 0, 1, 9}) {
    if (!left.apply(x).equals(right.apply(x))) {
        throw new AssertionError("Associativity failed");
    }
}
~~~

For project testing, use JUnit and property-based testing across broad datasets rather than only small loops. Do not use **`==`** to compare two composed `Function`s: that compares **object references**, not behavioral equivalence.

### 11.5. Testing the Exception Path

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger secondCalls = new AtomicInteger(0);

Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> second = n -> {
    secondCalls.incrementAndGet();
    return n + 1;
};

try {
    parse.andThen(second).apply("abc");
    throw new AssertionError("Expected parse error");
} catch (NumberFormatException expected) {
    // parse failed, second was not called.
}

if (secondCalls.get() != 0) {
    throw new AssertionError("Second step ran unexpectedly");
}
~~~

This test verifies **execution order and conditions**. If invalid input should genuinely be treated as a valid validation outcome, move failures into an explicit data branch rather than using exceptions for control flow everywhere.

## 12. Common Design Mistakes

| Mistake | Problem | Remedy |
| --- | --- | --- |
| Reversing meaning of `compose` | Runs before/after backwards | Write `f(g(x))`, `g(f(x))` on paper |
| Thinking `compose` and `andThen` are identical | Flips behavior when refactoring | Use identity `f.compose(g) = g.andThen(f)` |
| Chaining `Function`s with mismatched types | Generic compile errors | Sketch `A -> B -> C` diagram |
| Thinking `andThen` runs immediately | Expecting side effects when building pipeline | Callbacks run on `apply` per API contract |
| Thinking `andThen` runs in parallel | Later step depends on earlier result | Use dedicated async/parallel tools if needed |
| Arbitrarily reordering steps | Different results even for pure functions | Associativity is not commutativity |
| Using `Function` to hide all I/O | Hard to manage errors and transactions | Separate pure core and effectful shell |
| Thinking `Function` handles null/exceptions | `NullPointerException` or parse failures | Specify contract, `Optional`/`Result`, or try-catch |
| Thinking `Consumer.andThen` passes output | `Consumer` returns `void` | Both Consumers receive the same input `T` |
| Thinking `Predicate.and` works like `Function.andThen` | `Predicate` short-circuits | Use boolean APIs as intended |
| Thinking `Comparator.thenComparing` always runs | `Comparator` checks next criterion only on ties | Understand comparison rules |
| Comparing two `Function`s with `==` | Compares references | Assert outputs over representative inputs |
| Using `compose` for hard-to-trace state-mutating chains | Hard to debug and maintain | Small clearly named functions; side effects at boundaries |

### Self-Check Workflow Before Composing

1. **Write input/output types of each function**: `String -> Integer`, `Integer -> Double`, etc.
2. **Sketch the business order**: normalize -> parse -> validate -> format.
3. **Pick the style**: use `f.andThen(g)` for `f` then `g`; use `g.compose(f)` for the equivalent inside-out expression.
4. **Check intermediate types**: does the next step truly accept what the previous step returns?
5. **Determine error paths**: where do null, exceptions, absent data, or typed error states go?
6. **Isolate side effects**: loggers, repositories, network, clock, and mutable state belong separately where appropriate.
7. **Test order-sensitive inputs**: e.g., add 2 then multiply by 3.
8. **Weigh readability and performance**: small `Function`s are often clear, yet avoid over-abstracting trivial computations.

## 13. Practice Exercises

### Exercise 1 — Predict the Output

Given:

~~~java
Function<Integer, Integer> f = n -> n + 4;
Function<Integer, Integer> g = n -> n * 3;
~~~

Compute **f.andThen(g).apply(2)** and **f.compose(g).apply(2)**. Write out intermediate calculations to prove the order.

### Exercise 2 — Converting Between `compose` and `andThen`

Rewrite **encode.compose(normalize)** using only **andThen** while preserving behavior. Similarly, rewrite **parse.andThen(validate)** using `compose`. State the type requirements for the compositions to compile.

### Exercise 3 — Type Diagrams

Given these `Function`s:

~~~java
Function<String, Integer> length = String::length;
Function<Integer, Double> average = n -> n / 2.0;
Function<Double, String> show = n -> "Average: " + n;
~~~

Build `Function<String,String>` using **andThen**, then using **compose**. Why is **show.andThen(average)** type-incompatible?

### Exercise 4 — Identity and Associativity

With `f(n) = n + 1`, `g(n) = n * 5`, `h(n) = "Result " + n`, check:

~~~text
f.andThen(Function.identity()) = f

(f.andThen(g)).andThen(h)
  =
f.andThen(g.andThen(h))
~~~

Compare `apply` results across multiple values rather than using `==` on `Function` objects.

### Exercise 5 — `Consumer.andThen`

Create a first `Consumer<String>` that appends a mock timestamp to a log list, and a second `Consumer` that prints the message to the terminal. Chain with `andThen`. Explain whether both Consumers receive **the same String** or the second receives the first Consumer's output.

### Exercise 6 — `Predicate` and Short-Circuiting

Define `Predicate<String> notNull` and `nonEmpty`. Combine them into a `null`-safe predicate. Predict why reversing the order to **nonEmpty.and(notNull)** can throw an exception.

### Exercise 7 — `BiFunction.andThen`

Create a `BiFunction<Integer,Integer,Integer>` that sums two numbers and a `Function<Integer,String>` that formats it. Chain them with `andThen` and determine the composed type (actually **`BiFunction<Integer,Integer,String>`**). Why does the standard API not provide `BiFunction.compose`?

### Exercise 8 — Composition with Side Effects

Two `Function`s both append their step names to an external list. Compare the log when running **f.andThen(g)** versus **f.compose(g)**. Why can you not arbitrarily swap operation order if `f` persists data and `g` sends a notification?

### Exercise 9 — Execution Timing

Given:

~~~java
Function<String, Integer> length = s -> {
    System.out.println("Length");
    return s.length();
};

Function<String, String> trim = String::trim;
Function<String, Integer> combined =
    trim.andThen(length);
~~~

Does `"Length"` print when `combined` is defined, when `combined.apply(" A ")` is called, or when the program exits? Does every `apply` call re-run the callback?

### Exercise 10 — Error Boundaries

Design a pipeline: trim -> parse integer -> double. If the string is `"xyz"`, describe the actual failure of **Function.andThen**. Propose an API that represents failure as explicit data when throwing exceptions to callers is undesirable.

### Exercise 11 — Properties of Composition

Find two `Function<Integer,Integer>`s such that **f.andThen(g)** and **g.andThen(f)** give different results on an input. Then find a pair where outputs match on a few values, and explain why that **does not prove general commutativity**.

### Exercise 12 — API Identification

Classify the following items according to the question they solve: **Function.compose**, **Function.andThen**, **Consumer.andThen**, **Predicate.or**, **Comparator.thenComparing**.

- Preprocess input before calling an existing Function.
- Format output after a Function.
- Run two operations on the same input.
- Test two conditions with short-circuiting.
- Apply a second comparison criterion only on ties.

### Suggested Answers

- **Exercise 1:** `f.andThen(g).apply(2) = (2 + 4) * 3 = 18`; `f.compose(g).apply(2) = (2 * 3) + 4 = 10`.
- **Exercise 2:** `normalize.andThen(encode)`; `validate.compose(parse)`. The output type of the earlier-running function must match the input type of the later-running function.
- **Exercise 3:** `length.andThen(average).andThen(show)` or `show.compose(average).compose(length)`. `show` takes `Double` and returns `String`; `average` expects `Integer`, so it cannot follow `show` directly.
- **Exercise 4:** Both are equivalent in `apply` outputs under identity and associativity laws, without needing identical `Function` object references.
- **Exercise 5:** The second Consumer receives **the same input String**, not a value from the first Consumer because `accept` returns `void`.
- **Exercise 6:** `notNull.and(nonEmpty)` returns false on null without calling `nonEmpty`. Reversing calls `nonEmpty` first and may throw `NullPointerException`.
- **Exercise 7:** Produces `BiFunction<Integer,Integer,String>`; `andThen` only transforms the **result** of the two-argument operation. Preprocessing individual inputs needs a helper/lambda; standard `BiFunction` has no `compose`.
- **Exercise 8:** `andThen` calls `f` then `g`; `compose` calls `g` then `f`. Sending a notification before saving may announce a record that does not yet exist.
- **Exercise 9:** Nothing prints when building `combined`. Each `combined.apply` runs `trim` then `length`, so the callback prints `"Length"` every time it is called.
- **Exercise 10:** `Integer.parseInt("xyz")` throws `NumberFormatException`; doubling never runs. You can use `Result` or `Optional` (if failure reasons are not needed) with a clear parsing policy.
- **Exercise 11:** For example `f(n) = n + 1` and `g(n) = 2n`; at `n = 3` gives `8` versus `7`. Matching on a few inputs does not prove a law for all inputs.
- **Exercise 12:** Preprocess: `Function.compose`; post-process: `Function.andThen`; two actions: `Consumer.andThen`; alternative condition: `Predicate.or`; tie-breaker comparison: `Comparator.thenComparing`.

## Key Takeaways

- For **`Function<T,R>`**, **`f.andThen(g)`** runs **`f` then `g`**; **`f.compose(g)`** runs **`g` then `f`**.
- **`f.compose(g)`** and **`g.andThen(f)`** are behaviorally equivalent when types align. Grouping parentheses in composition can change without altering order; **swapping order is not guaranteed safe**.
- Always verify the **output type** of the preceding step and **input type** of the next step; Java's compiler catches many invalid combinations.
- **`Function.identity()`** supplies the identity transformation. Two core properties of pure function composition are **identity** and **associativity**.
- **`Function`, `BiFunction`, `Consumer`, `Predicate`, and `Comparator`** have distinct combination mechanisms; do not infer semantics solely from `and`/`then` in method names.
- **`compose`/`andThen` create a new `Function`; steps normally run on `apply`**. They do not automatically run in parallel, handle nulls, catch exceptions, or guarantee transactions.
- When callbacks have **side effects, mutable state, or failures**, you must account for both execution order and contract semantics. Functional style encourages separating pure transformations from I/O for easier reasoning and testing.

Understanding **`compose`, `andThen`, and composition order** helps you design Java pipelines with clear intent: each small function handles one transformation, types guide how they connect, and error or side-effect boundaries are defined deliberately rather than hidden inside chained calls.
