# Function.compose, andThen, and identity in Java

In Java, `java.util.function.Function<T, R>` represents a transformation from an input of type `T` to a result of type `R`. Beyond its abstract method `apply`, this interface has three important methods for **combining or reusing transformations**: `compose`, `andThen`, and `identity`. They date back to Java 8 and continue to be standard APIs, still fitting modern Java applications.

For example, a system might need to accept text, strip leading/trailing whitespace, parse an integer, and double it. Writing each step separately is valid; meanwhile `andThen`/`compose` let you describe those steps as **a single new `Function`**, which can be passed around as a lambda, method reference, or callback. `identity` represents a transformation that leaves its input unchanged.

**Lesson objectives:** understand exact execution order, type-compatibility rules, how to use `identity`, execution timing, behavior with `null`/exceptions, and common logical errors.

## 1. Foundation: `Function<T, R>` and `apply`

`Function<T, R>` is a *functional interface* with one abstract method:

```java
R apply(T value);
```

`T` and `R` stand for the input and output types. Example:

```java
Function<String, Integer> length = text -> text.length();
int size = length.apply("Java"); // 4
```

Illustrative snippet requiring `import java.util.function.Function;`. The expression `text -> text.length()` is equivalent to the method reference `String::length` in that context:

```java
Function<String, Integer> length = String::length;
```

The lambda is **created at assignment**, while the body computing the length executes when `apply` is called. `compose` and `andThen` return a new composed function; they **do not apply transformations to data when the chain is constructed**.

Three key methods of `Function`:

| Method | Kind | Meaning |
| --- | --- | --- |
| `R apply(T t)` | Abstract | Executes the transformation on an input |
| `<V> Function<V,R> compose(Function<? super V,? extends T> before)` | Default | Runs `before` first, then runs the current function |
| `<V> Function<T,V> andThen(Function<? super R,? extends V> after)` | Default | Runs the current function first, then runs `after` |
| `static <T> Function<T,T> identity()` | Static | Returns a function taking `T` and returning that `T` |

Signatures in the table are simplified for readability while preserving the Java API's generic semantics. `compose`/`andThen` are default methods on a `Function` instance; `identity` is a static method invoked via `Function.identity()`.

## 2. `andThen`: run the current function, then the next one

Syntax:

```java
Function<T, V> chain = first.andThen(after);
```

Conceptually:

```text
Input T
    |
    v
first.apply(...)
    |
    v
Intermediate result R
    |
    v
after.apply(...)
    |
    v
Final result V
```

Formula:

```text
first.andThen(after).apply(x) = after.apply(first.apply(x))
```

**Left-to-right reading order:** writing `first.andThen(after)` means "run `first`, then run `after`".

Example:

```java
Function<String, String> trim = String::trim;
Function<String, Integer> length = String::length;

Function<String, Integer> trimmedLength = trim.andThen(length);
int result = trimmedLength.apply("  Java  "); // 4
```

First `trim` takes `String` and returns `String`. `length` receives that `String` result and returns `Integer`. `trimmedLength` has type `Function<String,Integer>`. Reversing the order to `length.andThen(trim)` **does not compile** because `trim` expects `String` while `length` returns `Integer`.

### 2.1. Chaining multiple steps

`andThen` allows chaining transformations with compatible signatures:

```java
Function<String, String> trim = String::trim;
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> doubleNumber = n -> n * 2;

Function<String, Integer> process =
        trim.andThen(parse).andThen(doubleNumber);

int value = process.apply(" 21 "); // 42
```

Steps when calling `process.apply(" 21 ")`:

1. `trim` changes `" 21 "` to `"21"`.
2. `parse` converts `"21"` to an `Integer` of value 21.
3. `doubleNumber` turns 21 into 42.

If `Integer.parseInt` cannot parse the string, it throws `NumberFormatException`; the doubling step does not run. `andThen` does not automatically catch, convert, or recover from errors.

## 3. `compose`: run the passed function first

Syntax:

```java
Function<V, R> chain = current.compose(before);
```

Formula:

```text
current.compose(before).apply(x) = current.apply(before.apply(x))
```

**The call order in code can be confusing:** `current` sits on the left of `.compose`, yet `before` **executes first**.

Example equivalent to `andThen` above:

```java
Function<String, String> trim = String::trim;
Function<String, Integer> length = String::length;

Function<String, Integer> trimmedLength = length.compose(trim);
int result = trimmedLength.apply("  Java  "); // 4
```

The order is `trim` then `length`. The two expressions below **mean the same thing** when the functions have compatible signatures:

```java
trim.andThen(length)
length.compose(trim)
```

Both produce a function accepting `String` and returning `Integer`.

### 3.1. Distinguishing with non-commutative arithmetic

An easy-to-misread case is addition vs. multiplication:

```java
Function<Integer, Integer> addThree = n -> n + 3;
Function<Integer, Integer> timesTwo = n -> n * 2;

int a = addThree.andThen(timesTwo).apply(4); // (4 + 3) * 2 = 14
int b = addThree.compose(timesTwo).apply(4); // (4 * 2) + 3 = 11
```

Comparison table:

| Expression | Function run first | Function run next | Result for input 4 |
| --- | --- | --- | --- |
| `addThree.andThen(timesTwo)` | `addThree` | `timesTwo` | 14 |
| `addThree.compose(timesTwo)` | `timesTwo` | `addThree` | 11 |
| `timesTwo.andThen(addThree)` | `timesTwo` | `addThree` | 11 |
| `timesTwo.compose(addThree)` | `addThree` | `timesTwo` | 14 |

This is an important check: **write out the real execution order** before focusing on variable names.

### 3.2. When to use `compose` instead of `andThen`?

- Use `andThen` when describing a pipeline **along the direction data flows**: `parse.andThen(validate).andThen(format)` when outputs/inputs match.
- Use `compose` when you already have a final function and want to **prepend an input-preparation step**: `existingTransform.compose(normalizeInput)`.
- Both can represent equivalent compositions: `f.andThen(g)` is equivalent to `g.compose(f)` in invocation order and result when types align.

Choosing one consistent style usually helps readers track order better. Avoid mixing `compose` and `andThen` in a single long chain if it makes determining which step runs first difficult.

## 4. `Function.identity()`: a function returning its input untouched

`Function.identity()` is a static method:

```java
static <T> Function<T, T> identity()
```

It represents the identity mapping `id(x) = x`:

```java
Function<String, String> sameText = Function.identity();

String input = "Java";
String output = sameText.apply(input);
System.out.println(output); // Java
```

For reference types, `identity` returns the **exact input reference**, without making a copy or transforming it:

```java
StringBuilder builder = new StringBuilder("abc");
Function<StringBuilder, StringBuilder> sameBuilder = Function.identity();

StringBuilder returned = sameBuilder.apply(builder);
boolean sameReference = (returned == builder); // true
```

`identity.apply(null)` returns `null`; the identity function itself does not check whether input is null. **Identity does not mean copy, clone, map to a new object, or normalize data.** If the input object can be mutated elsewhere, both references still point to the same object.

### 4.1. Role in composition

Mathematically:

```text
identity.andThen(f) ≡ f
f.andThen(identity) ≡ f
f.compose(identity) ≡ f
identity.compose(f) ≡ f
```

The `≡` symbol here means **behavioral equivalence when applied to the same input**, not a guarantee that two `Function` variables are the same instance or equal via `equals`.

Example:

```java
Function<String, String> upper = String::toUpperCase;

Function<String, String> a = Function.<String>identity().andThen(upper);
Function<String, String> b = upper.andThen(Function.identity());

System.out.println(a.apply("java")); // JAVA
System.out.println(b.apply("java")); // JAVA
```

Specifying `Function.<String>identity()` clarifies the type argument when inference context is complex. Explicit qualification is unnecessary when an assignment already provides a sufficient target type.

### 4.2. When `identity` is genuinely useful

**Keeping the input as the key when collecting a Stream:**

```java
Map<String, Integer> lengths = Stream.of("Java", "Lambda")
        .collect(Collectors.toMap(
                Function.identity(),
                String::length));
```

Here `Function.identity()` is the *key mapper*: the key is the original string; `String::length` computes the length value. The result holds two entries corresponding to `Java -> 4` and `Lambda -> 6`. Do not rely on `HashMap` print order unless using a map with explicit ordering.

**Using as a default no-op transformation strategy:**

```java
static <T> Function<T, T> chooseTransform(
        Function<T, T> candidate) {
    return candidate != null
            ? candidate
            : Function.identity();
}
```

This is an illustrative method requiring `Function` imported. It expresses an API policy: if no transformation is supplied, leave input unchanged. In production APIs, you might instead require `candidate` to be non-null to catch misconfiguration early; an identity fallback is not always appropriate.

**Providing a unit element in generic utilities:** When writing code that combines multiple `Function<T,T>` instances, identity can serve as the neutral element when no processing step is present.

### 4.3. Caution when using `identity` with `Collectors.toMap`

If the Stream contains **duplicate keys**, the two-argument overload of `Collectors.toMap` can throw `IllegalStateException`; `identity` does not resolve key collisions. For example:

```java
// Two elements with the same key "Java" will collide.
// Stream.of("Java", "Java")
//     .collect(Collectors.toMap(Function.identity(), String::length));
```

To allow duplicate keys, pick the overload with a *merge function* suited to business rules:

```java
Map<String, Integer> lengths = Stream.of("Java", "Java")
        .collect(Collectors.toMap(
                Function.identity(),
                String::length,
                Integer::max));
```

`Integer::max` resolves two values sharing the same key; the result contains one entry `"Java" -> 4`. This example is independent of map ordering; it strictly addresses duplicate keys.

## 5. Understanding generic types when composing functions

Suppose we have:

```java
Function<A, B> f = ...;
Function<B, C> g = ...;
```

This is **type-algebraic illustration notation**, not independently compilable Java code, since `A`, `B`, `C` represent hypothetical types and `...` is a placeholder.

When composed:

```text
f.andThen(g) : Function<A, C>
g.compose(f) : Function<A, C>

A --f--> B --g--> C
```

The requirement is that **the output of the earlier function fits the input of the later function**. The compiler verifies this via the API's generics and wildcards.

Example changing types across steps:

```java
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Long> toLong = Integer::longValue;
Function<Long, String> present = number -> "Value=" + number;

Function<String, String> pipeline =
        parse.andThen(toLong).andThen(present);

System.out.println(pipeline.apply("42")); // Value=42
```

Steps: `String` → `Integer` → `Long` → `String`. The final type is `Function<String,String>`, **not** `Function<String,Long>`.

### 5.1. Why are `? super` and `? extends` present?

Official signatures:

```java
default <V> Function<T, V> andThen(
        Function<? super R, ? extends V> after)

default <V> Function<V, R> compose(
        Function<? super V, ? extends T> before)
```

These are signatures extracted to illustrate API structure for learning, **not** to be placed into a Java file as top-level methods.

- `? super R` on `after`'s input allows it to accept `R` or a supertype of `R`.
- `? extends V` on `after`'s output allows it to produce `V` or a subtype of `V`.
- `compose` follows similar logic for `before`'s input type and the result type accepted by the current function.

Example with the standard type hierarchy:

```java
Function<String, Integer> length = String::length;
Function<Number, String> describe = n -> "n=" + n;

Function<String, String> combined = length.andThen(describe);
System.out.println(combined.apply("Java")); // n=4
```

`length` returns `Integer`, while `describe` accepts `Number`. Because `Integer` is a subclass of `Number`, composition is valid. This is a concrete application of wildcards for type compatibility.

Never add casts to force two incompatible functions together: if the compiler reports an error, check the input and output signatures of each step.

## 6. Execution timing: build the function first, call `apply` later

`andThen` and `compose` construct a composed `Function`. They **do not execute the bodies of `before`/`after` when building the pipeline**:

```java
Function<Integer, Integer> stepA = n -> {
    System.out.print("A ");
    return n + 1;
};

Function<Integer, Integer> stepB = n -> {
    System.out.print("B ");
    return n * 2;
};

Function<Integer, Integer> pipeline = stepA.andThen(stepB);
// Neither "A " nor "B " is printed yet.

int result = pipeline.apply(3);
// Now "A B " is printed and result equals 8.
```

The snippet above illustrates observing side effects during execution; it is not part of the main program in section 10.

If `pipeline.apply(...)` is called multiple times, the steps re-execute each time. `Function` does not promise memoization, caching, or automatic immutability. Composing `Function` also does not imply parallel execution, spawning new threads, or asynchronous execution.

### 6.1. Exceptions propagating through a pipeline

Per the API contract, if one step throws an exception during `apply`, the exception propagates to the caller of the composed function and subsequent steps **do not execute**:

```java
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> doubleIt = n -> n * 2;

Function<String, Integer> pipeline = parse.andThen(doubleIt);
// pipeline.apply("abc") throws NumberFormatException,
// so doubleIt is never called.
```

`NumberFormatException` is an unchecked exception, so `Function.apply` does not need a `throws` declaration. Standard functional interface `Function` and `compose`/`andThen` **do not make a checked exception valid** if the lambda body is not allowed to throw it by the SAM signature. When I/O throwing checked `IOException` is needed, handle it in the lambda or design an appropriate custom interface/contract; adding `compose` does not bypass compiler rules.

### 6.2. Null at two different points in time

If the `before` or `after` function object itself is passed as `null`, the composition method throws `NullPointerException`:

```java
Function<String, Integer> length = String::length;

// DO NOT EXECUTE unless testing the error:
// length.compose(null); // NullPointerException
// length.andThen(null); // NullPointerException
```

By contrast, a null input in `apply(null)` is passed to the first step; whether an exception occurs depends on the specific function. For example, `String::length` cannot accept null and will throw `NullPointerException`, whereas `Function.identity().apply(null)` returns null. **`compose` and `andThen` do not automatically check intermediate results for null**.

If the system may encounter null inputs, define the policy clearly in each function's contract; never assume a pipeline is null-safe.

## 7. Distinguishing `Function` from other composable APIs

### 7.1. `UnaryOperator<T>`

`UnaryOperator<T>` is a sub-interface of `Function<T,T>`, convenient when input and output share the same type. Even so, `andThen`/`compose` inherited from `Function` have a declared return type of `Function`. Example:

```java
UnaryOperator<String> trim = String::trim;
UnaryOperator<String> upper = String::toUpperCase;

Function<String, String> together = trim.andThen(upper);
```

This snippet requires importing `java.util.function.UnaryOperator` and `Function`. Do not assume `UnaryOperator.andThen` has static return type `UnaryOperator`; declaring `Function<String,String>` matches the API signature accurately.

### 7.2. `IntUnaryOperator` and primitive specializations

`IntUnaryOperator` has its own `compose`, `andThen`, and `identity`, operating on `int` to avoid boxing to `Integer` on primitive paths:

```java
IntUnaryOperator plusOne = n -> n + 1;
IntUnaryOperator square = n -> n * n;

int a = plusOne.andThen(square).applyAsInt(3); // 16
int b = plusOne.compose(square).applyAsInt(3); // 10
int c = IntUnaryOperator.identity().applyAsInt(3); // 3
```

This snippet requires `import java.util.function.IntUnaryOperator`. Signatures and execution order mirror `Function`, yet inputs and outputs are primitive `int`. Consider it in code processing large amounts of primitive data if measurements show boxing is significant.

### 7.3. `BiFunction<T,U,R>`

`BiFunction` takes two inputs and returns a result, and has `andThen` to transform the result after `apply`:

```java
BiFunction<Integer, Integer, Integer> sum = Integer::sum;
BiFunction<Integer, Integer, String> formatSum =
        sum.andThen(n -> "Sum=" + n);
```

`BiFunction` **does not have a `compose` method corresponding to `Function.compose`**. That makes sense because preparing two inputs requires a different contract, not a single input transformation. Do not assume every functional interface has the exact same trio of methods.

### 7.4. `Predicate` and `Consumer`

`Predicate` has `and`, `or`, `negate` for combining conditions; `Consumer` has `andThen` for chaining `void` actions. These APIs have distinct semantics and are not identical to `Function.andThen`.

`Function` fits when both input and a **result** flow across steps. When only a filter condition is needed, `Predicate` expresses it better. When only a resultless action is needed, `Consumer` is clearer than `Function<T,Void>`.

## 8. Relationship with the Stream API

`Stream.map` accepts `Function`, so a composed function can be passed directly:

```java
Function<String, String> normalize =
        ((Function<String, String>) String::trim)
                .andThen(String::toLowerCase);

List<String> normalized = source.stream()
        .map(normalize)
        .collect(Collectors.toList());
```

The snippet above assumes `source` is `List<String>` and imports `Function`, `List`, `Collectors`. The cast on the method reference only helps establish the target type in the example; a more readable way is declaring two `Function` variables with explicit types and composing them.

A cleaner version avoiding casts:

```java
Function<String, String> trim = String::trim;
Function<String, String> lower = s -> s.toLowerCase(Locale.ROOT);
Function<String, String> normalize = trim.andThen(lower);

List<String> normalized = source.stream()
        .map(normalize)
        .collect(Collectors.toList());
```

`Locale.ROOT` makes case conversion predictable for technical normalization. For natural-language text, locale choice must match business needs.

Note: Stream is an API with its own execution semantics, especially for lazy intermediate operations like `map`. `compose`/`andThen` merely creates one callback for `map`, **without altering Stream's lazy or parallel rules**.

### 8.1. When to split into multiple `map` calls?

These two forms generally give equivalent results for pure functions and simple pipelines:

```java
stream.map(trim).map(lower)
stream.map(trim.andThen(lower))
```

This snippet assumes `stream` is `Stream<String>` and `trim`, `lower` are already declared. **Equivalence here concerns the transformation result**, without claiming all side effects or Stream optimization traits are identical in every case.

Split into multiple `map` calls when each step needs individual inspection or helps readability. Combine into one `Function` when reusing the composition across multiple places or passing it to an API that accepts only one mapper. Avoid side effects when transforming data in a Stream so there are no dependencies on execution order or strategy.

## 9. Designing maintainable pipelines

### 9.1. Name functions by result and responsibility

Example in order-code processing (illustrative behavior):

```java
Function<String, String> trim = String::trim;
Function<String, String> uppercase = s -> s.toUpperCase(Locale.ROOT);
Function<String, String> normalizeCode = trim.andThen(uppercase);
```

The name `normalizeCode` helps callers understand the full transformation. However, **normalizing an order code** may require specific business rules—such as allowed characters, Unicode handling, or null handling—which must be defined in the real contract. Do not equate `trim + uppercase` with every possible normalization rule.

### 9.2. Validate inputs at the appropriate step

```java
Function<String, String> requireNonNull =
        text -> Objects.requireNonNull(text, "text");
Function<String, String> trim = String::trim;
Function<String, String> safeNormalize =
        requireNonNull.andThen(trim);
```

Requires `java.util.Objects`. `safeNormalize.apply(null)` throws `NullPointerException` with message `"text"` before executing `trim`. The name `safeNormalize` here only illustrates **fail-fast on null**, not that the value has passed all other business validations.

For potentially invalid data, define a policy: throw an exception, return a validation result structure, or apply a valid fallback. Never silently turn errors into fake data just to keep a pipeline running.

### 9.3. Side effects and testability

Just because `Function` permits side effects does not mean every processing chain should mutate state, write files, or make network calls. Small, pure functions (same input yields same output, no observable side effects) are generally easier to compose, test, and reason about.

If a step must log or update state, document the order and possible exceptions; `andThen` guarantees call order **within a single invocation**, yet provides no transactions, rollback, or multithreaded synchronization.

### 9.4. Notes on chain length and performance

A very long pipeline can hurt readability or make stack traces harder to follow. Composing `Function` objects does not mean the compiler optimizes them into a single flat computation. Prioritize clear design first, and tune performance only based on measurement.

## 10. Complete compilable and runnable program

Create the file **`FunctionCompositionDemo.java`**. The code uses Java 8-compatible syntax/APIs, runs on JDK 17+, and remains compatible when targeting Java 8.

```java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.function.Function;
import java.util.function.IntUnaryOperator;
import java.util.stream.Collectors;

public class FunctionCompositionDemo {

    public static void main(String[] args) {
        Function<String, String> trim = String::trim;
        Function<String, Integer> length = String::length;

        Function<String, Integer> viaAndThen =
                trim.andThen(length);
        Function<String, Integer> viaCompose =
                length.compose(trim);

        System.out.println("andThen: "
                + viaAndThen.apply("  Java  "));
        System.out.println("compose: "
                + viaCompose.apply("  Java  "));

        Function<Integer, Integer> addThree = n -> n + 3;
        Function<Integer, Integer> timesTwo = n -> n * 2;

        System.out.println("Cộng rồi nhân: "
                + addThree.andThen(timesTwo).apply(4));
        System.out.println("Nhân rồi cộng: "
                + addThree.compose(timesTwo).apply(4));

        Function<String, Integer> parse = Integer::parseInt;
        Function<String, Integer> parseAndDouble =
                trim.andThen(parse).andThen(timesTwo);

        System.out.println("Chuỗi nhiều bước: "
                + parseAndDouble.apply(" 21 "));

        Function<String, String> same = Function.identity();
        System.out.println("identity: " + same.apply("Lambda"));

        StringBuilder builder = new StringBuilder("same");
        Function<StringBuilder, StringBuilder> preserveReference =
                Function.identity();
        System.out.println("Cùng tham chiếu: "
                + (preserveReference.apply(builder) == builder));

        Function<String, String> uppercase =
                s -> s.toUpperCase(Locale.ROOT);
        Function<String, String> normalize =
                trim.andThen(uppercase);

        List<String> items =
                Arrays.asList("  java ", " lambda  ");
        List<String> normalized = items.stream()
                .map(normalize)
                .collect(Collectors.toList());

        System.out.println("Stream: " + normalized);

        Map<String, Integer> lengths =
                normalized.stream()
                        .collect(Collectors.toMap(
                                Function.identity(),
                                String::length));

        System.out.println("Độ dài JAVA: " + lengths.get("JAVA"));

        IntUnaryOperator plusOne = n -> n + 1;
        IntUnaryOperator square = n -> n * n;
        System.out.println("Primitive: "
                + plusOne.andThen(square).applyAsInt(3));

        try {
            parseAndDouble.apply("không-phải-số");
        } catch (NumberFormatException e) {
            System.out.println("Lỗi parse: NumberFormatException");
        }
    }
}
```

Run:

```bash
javac FunctionCompositionDemo.java
java FunctionCompositionDemo
```

**Exact stdout**:

```text
andThen: 4
compose: 4
Cộng rồi nhân: 14
Nhân rồi cộng: 11
Chuỗi nhiều bước: 42
identity: Lambda
Cùng tham chiếu: true
Stream: [JAVA, LAMBDA]
Độ dài JAVA: 4
Primitive: 16
Lỗi parse: NumberFormatException
```

Brief part-by-part explanation:

1. `trim.andThen(length)` and `length.compose(trim)` both run `trim` before `length`, so both yield 4.
2. `addThree.andThen(timesTwo)` adds then multiplies, giving 14; `addThree.compose(timesTwo)` multiplies then adds, giving 11.
3. The chain `trim → parse → timesTwo` turns `" 21 "` into 42.
4. `Function.identity()` returns `"Lambda"` and the original `StringBuilder` reference; the `==` check on that object is `true`.
5. The Stream transforms the strings into `JAVA` and `LAMBDA`; `Collectors.toMap` uses `identity` to keep the normalized string as key, so `lengths.get("JAVA")` returns 4.
6. `IntUnaryOperator` adds one then squares 3, giving `(3 + 1) * (3 + 1) = 16`.
7. A non-numeric string causes `Integer.parseInt` to throw `NumberFormatException`; the program catches that exact type to print a deterministic message.

## 11. Common mistakes when using `compose`, `andThen`, and `identity`

| Mistake | Why it is problematic | How to avoid |
| --- | --- | --- |
| Thinking `f.compose(g)` runs `f` first | Actually `g` runs first | Write out `f(g(x))` to verify |
| Thinking `f.andThen(g)` runs `g` first | Actually `f` runs first | Read left-to-right `f → g` |
| Chaining an `Integer` output into a function expecting `String` | Incompatible generic types | Write down each step's type and verify `T → R` |
| Thinking calling `andThen` already processed data | It creates a new `Function` | Must call `apply` or pass the callback to a consuming API |
| Thinking `identity` creates a safe copy | It returns the exact same input reference | Use an explicit copy mechanism when a copy is needed |
| Using `identity` in `toMap` and ignoring duplicate keys | Duplicate keys can cause `IllegalStateException` | Provide a merge function if needed |
| Passing `before=null` or `after=null` | Calling `compose(null)`/`andThen(null)` throws `NullPointerException` | Pass a valid `Function` |
| Thinking `Function` handles checked exceptions automatically | `apply` declares no checked exceptions | Catch inside the lambda or change the callback contract if possible |
| Putting multiple side effects in a pipeline assuming rollback | Composition APIs do not support transactions | Separate responsibilities and manage errors at the proper layer |
| Using `compose`/`andThen` as an async API | These are synchronous function calls during `apply` | Use an appropriate abstraction for async execution |
| Misunderstanding `UnaryOperator.andThen` as returning `UnaryOperator` | Inherited signature returns `Function<T,V>` | Declare the appropriate `Function` result type |

## 12. Practical checklist for everyday work

1. Identify `T` and `R` for each `Function<T,R>`.
2. Write out the desired order first: `A → B → C`.
3. When reading along the data flow, chain `A.andThen(B).andThen(C)`.
4. When prepending input preparation to a final function, you can use `C.compose(B).compose(A)`, provided types match.
5. When input should remain unchanged, use `Function.identity()` and remember it **does not copy**.
6. Define policies for null, parse errors, checked exceptions, and side effects.
7. Call `apply` only when data is ready; creating the function does not execute the steps.
8. When integrating with `Stream.map`, favor small functions, minimal side effects, and clear rules for invalid data.
9. Test non-commutative cases as well to confirm the order is right.
10. Choose primitive-specialized interfaces when signatures and operation counts make boxing worth avoiding.

**Remember:**

- `f.andThen(g)` = **call `f` then call `g`**, equivalent to `g(f(x))`.
- `f.compose(g)` = **call `g` then call `f`**, equivalent to `f(g(x))`.
- `Function.identity()` = **return the input**, without transformation or copying.

All three methods belong to standard Java APIs since Java 8 and remain useful in modern data-processing pipelines.

## Official references

- Java SE API: `java.util.function.Function` — https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html
- Java SE API: `java.util.function.IntUnaryOperator` — https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/IntUnaryOperator.html
- Java SE API: `java.util.stream.Stream` — https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
