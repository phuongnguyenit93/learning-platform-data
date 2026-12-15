# Generic Functional Interfaces and Wildcards in Java 8

## 1. Objectives

Functional interfaces let you express a behavior using a lambda or method reference. In real applications, a single callback often has to work across multiple data types related by inheritance. **Generics** express the relationship between input and output types, while **wildcards** let you reuse callbacks with compatible types while the compiler continues to enforce type safety.

This lesson focuses on Java 8 knowledge that **is still used in modern Java**: `@FunctionalInterface`, `Function<T,R>`, `Predicate<T>`, `Consumer<T>`, `Supplier<T>`, target typing, `? extends`, `? super`, PECS, and wildcards in the Stream API. No obsolete or removed APIs are used.

After completing it, you will know how to declare generic interfaces with a single abstract method, infer lambda types, design callbacks that accept supertypes or return subtypes, avoid confusing generic invariance with polymorphism, and write compile/run checks to verify contracts.

## 2. What is a generic functional interface?

A **functional interface** has exactly one abstract method under Java's method-counting rules. Such an interface can have **type parameters** and still be a functional interface:

```java
@FunctionalInterface
interface Mapper<T, R> {
    R map(T input);
}
```

Here, `T` is the type received and `R` is the type returned. The `map` method is the *single abstract method* (SAM). `@FunctionalInterface` makes the compiler report an error if the interface structure stops meeting the SAM rule; the annotation is helpful, though not mandatory for an interface to be used with lambdas.

Example inside a class/method where `Mapper` is declared:

```java
Mapper<String, Integer> length = text -> text.length();
Mapper<Integer, String> label = number -> "item-" + number;
```

For `Mapper<String,Integer>`, the compiler knows `text` is `String`, `text.length()` returns `int`, and the result is boxed into `Integer`. For `Mapper<Integer,String>`, the input is inferred as `Integer`.

In Java, a **generic interface** (`interface Mapper<T,R> { R map(T x); }`) and a **generic abstract method** (`<T> T map(T x)`) are two different designs. For ordinary lambda callbacks, placing type parameters on the interface is usually the right fit: each lambda target type fixes a specific input/output pair. An abstract method that declares its own type parameter per call imposes a stronger polymorphism requirement; do not substitute one form for the other casually.

### Lambdas need a target type

A lambda is checked against a **functional interface target type**, such as the receiving variable, a method parameter, a return type, or an intentional cast:

```java
java.util.function.Function<String, Integer> size = s -> s.length();
java.util.function.Predicate<String> present = s -> !s.isEmpty();
```

If you write a standalone lambda expression without a target type, the compiler does not know which SAM signature to satisfy. When overloading between multiple functional interfaces makes a call ambiguous, introduce an intermediate variable with an explicit type or specify lambda parameter types to aid inference. Never work around the issue with raw types or unchecked casts.

## 3. Why wildcards are needed: generics are invariant

Even though `Integer extends Number`, Java **does not** automatically treat `Function<Integer,String>` as a subtype of `Function<Number,String>`, or vice versa. That is **generic invariance**.

The following example **intentionally fails to compile** if the last line is uncommented:

```java
java.util.function.Function<Number, String> formatter =
        n -> "N" + n.intValue();
// java.util.function.Function<Integer, String> invalid = formatter;
```

Do not treat this as a flaw to bypass with a cast. A callback accepting `Integer` cannot guarantee it can accept every `Number` (including `Double`). Conversely, a callback accepting `Number` can safely handle `Integer` if invoked through an API with the proper bounds.

Java addresses this need using **use-site wildcards**:

```java
java.util.function.Function<Number, String> formatter =
        n -> "N" + n.intValue();

java.util.function.Function<? super Integer, ? extends CharSequence>
        flexible = formatter;

CharSequence label = flexible.apply(5); // Valid: accepts an Integer.
```

In the type `Function<? super Integer, ? extends CharSequence>`:

- `? super Integer`: the type consumed by the function can be `Integer` or a superclass such as `Number` or `Object`; passing an `Integer` is safe.
- `? extends CharSequence`: the type returned by the function can be `CharSequence` or a subtype such as `String`; reading the result as `CharSequence` is safe.
- `flexible.apply(3.5)` is not guaranteed valid: the actual input type could be `Integer` only. The bound `? super Integer` does not guarantee it accepts `Number`.

**Key point:** wildcards permit **compatible references and calls**; they do not change the fact that ordinary generic classes/interfaces remain invariant.

## 4. Applying PECS to functional interfaces

PECS is a mnemonic for data-flow direction in generics: **Producer Extends, Consumer Super**.

- If a component **produces** objects that we read as type `T`, usually use `? extends T`.
- If a component **consumes** objects of type `T` that we pass in, usually use `? super T`.
- If a functional interface has both inputs and outputs, evaluate **each type parameter** individually.

| Callback | Signature for flexible acceptance | Role |
| --- | --- | --- |
| `Consumer<T>` | `Consumer<? super T>` | Accepts values of `T` or chosen subtypes. |
| `Predicate<T>` | `Predicate<? super T>` | Tests a value of `T`. |
| `Function<T,R>` | `Function<? super T, ? extends R>` | Accepts `T`, supplies `R`. |
| `Supplier<T>` | `Supplier<? extends T>` | Supplies a value of `T`. |
| `Comparator<T>` | `Comparator<? super T>` | Compares two values of `T`. |
| `List<T>` used only as source | `List<? extends T>` | Supplies elements readable as `T`. |

### `Consumer` and `Predicate`: `super` on input

A consumer that handles `Number` can certainly handle `Integer`:

```java
java.util.function.Consumer<Number> printNumber =
        n -> System.out.println(n);
java.util.function.Consumer<? super Integer> printInteger = printNumber;
printInteger.accept(42);
```

Similarly, a `Predicate<Number>` works where an API needs to test `Integer` if the API parameter is declared `Predicate<? super Integer>`.

### `Supplier`: `extends` on output

A `Supplier<Integer>` can serve as a source for an API that only requires `Number`:

```java
java.util.function.Supplier<Integer> integerSource = () -> 7;
java.util.function.Supplier<? extends Number> numberSource = integerSource;
Number answer = numberSource.get();
```

Here we **read a `Number` out**, rather than passing a `Number` into the supplier. Choosing `? super Number` would not guarantee the returned value is a `Number`, since the underlying type could be `Object`.

### `Function`: applying both directions

`Function<T,R>` both **consumes `T`** and **produces `R`**. Therefore:

```java
java.util.function.Function<Number, Integer> doubleValue =
        n -> n.intValue() * 2;

java.util.function.Function<? super Integer, ? extends Number>
        callback = doubleValue;

Number result = callback.apply(5);
```

Use `super` on the input; use `extends` on the output. You cannot automatically assume `Function<Integer,Number>` works wherever `Function<Number,Integer>` is needed, because the directions of receiving and returning are reversed.

## 5. Complete Java example: generic mapper, wildcards, and standard callbacks

The example uses a custom `Mapper<T,R>` along with standard interfaces from Java 8. The entire program lives in **`GenericFunctionalDemo.java`**.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Supplier;

public class GenericFunctionalDemo {
    @FunctionalInterface
    interface Mapper<T, R> {
        R map(T value);
    }

    static <T, R> List<R> transform(
            List<? extends T> source,
            Mapper<? super T, ? extends R> mapper) {
        List<R> output = new ArrayList<>();
        for (T value : source) {
            output.add(mapper.map(value));
        }
        return output;
    }

    static <T> long countMatching(
            Iterable<? extends T> source,
            Predicate<? super T> test) {
        long count = 0;
        for (T value : source) {
            if (test.test(value)) {
                count++;
            }
        }
        return count;
    }

    static <T> void consume(T value, Consumer<? super T> sink) {
        sink.accept(value);
    }

    public static void main(String[] args) {
        List<Integer> values = Arrays.asList(2, 4, 6);

        Mapper<Number, String> format =
                value -> "N" + value.intValue();
        List<CharSequence> labels = transform(values, format);
        System.out.println("labels: " + labels);

        Predicate<Number> isEven =
                value -> value.intValue() % 2 == 0;
        System.out.println("matches: " + countMatching(values, isEven));

        Consumer<Object> log = value ->
                System.out.println("consumed: " + value);
        consume(42, log);

        Function<Number, Integer> twice =
                value -> value.intValue() * 2;
        Function<? super Integer, ? extends Number> adaptable = twice;
        Number answer = adaptable.apply(5);
        System.out.println("mapped: " + answer);

        Supplier<Integer> source = () -> 7;
        Supplier<? extends Number> numberSource = source;
        System.out.println("supplied: " + numberSource.get());

        Function<Integer, String> annotate = value -> "v=" + value;
        Function<String, Integer> length = String::length;
        System.out.println("chained: " + annotate.andThen(length).apply(8));
    }
}
```

Compile and run with JDK 17+ (the code is also compatible with Java 8 syntax and APIs):

```bash
javac GenericFunctionalDemo.java
java GenericFunctionalDemo
```

**Stdout:**

```text
labels: [N2, N4, N6]
matches: 3
consumed: 42
mapped: 10
supplied: 7
chained: 3
```

The program uses generics and wildcards safely, without unchecked casts or raw types. Breakdown of each part:

1. `transform` reads data from `List<? extends T>`. With `values`, each element can be read as `T`, and the method does not insert any element into the source list.
2. `Mapper<? super T, ? extends R>` accepts `Mapper<Number,String>` when the source contains `Integer` and the destination needs `CharSequence`. A callback accepting `Number` can process `Integer`, and the returned `String` can be used as `CharSequence`.
3. `countMatching` takes `Predicate<? super T>`. A predicate written for `Number` is reused with an `Integer` list.
4. `consume` takes `Consumer<? super T>`; `Consumer<Object>` can readily accept the `Integer` value `42`.
5. `adaptable` illustrates input contravariance and output covariance simultaneously: pass `Integer` 5, receive the result as `Number`.
6. `numberSource` shows that `Supplier<Integer>` suffices to supply a `Number`.
7. `annotate.andThen(length)` forms the chain `Integer -> String -> Integer`. The string `v=8` has length 3, so the last line prints `chained: 3`.

**Scope limitation of the example:** callbacks do not themselves define policies for `null` handling, exceptions, concurrency, or execution timing. Those constraints must be specified in the contract of a real API; wildcards only verify **type relationships**.

## 6. Why do standard Java APIs also use wildcards?

Methods in `java.util.function` and `java.util.stream` use wildcards so callers do not have to create a new callback merely because a data type is a subtype.

### `Function.andThen` and `compose`

Core signature of `andThen`:

```java
default <V> Function<T, V> andThen(
        Function<? super R, ? extends V> after)
```

If the current function returns `R`, the subsequent callback can accept `R` or a supertype, and that callback's result can be a subtype of `V`. That matches the exact order **first function's output → next function's input**.

`compose` goes in the opposite direction, where `before` produces the input value for the current function. Representative signature:

```java
default <V> Function<V, R> compose(
        Function<? super V, ? extends T> before)
```

When composing functions, trace the data types flowing through each stage rather than memorizing wildcard syntax by rote.

### `Consumer.andThen` and `Predicate.and`

`Consumer<T>.andThen(Consumer<? super T> after)` lets you chain a consumer accepting a supertype of `T`. `Predicate<T>.and(Predicate<? super T> other)` lets you test the same data with a predicate written for a broader type.

Wildcards do not mean callbacks share the same runtime behavior; for example, consumers with side effects still need to be evaluated for execution order and exceptions.

### `Stream.map`, `filter`, `forEach`

Key signatures:

```java
<R> Stream<R> map(Function<? super T, ? extends R> mapper)
Stream<T> filter(Predicate<? super T> predicate)
void forEach(Consumer<? super T> action)
```

For example, on a `Stream<Integer>`, you can pass `Function<Number,String>` to `map`, `Predicate<Number>` to `filter`, and `Consumer<Object>` to `forEach`. This is a direct application of PECS.

**Note independent of generics:** `forEach` on a parallel stream does not guarantee encounter order for the action; if order matters on a stream with an encounter order, consider `forEachOrdered`. Do not mistake wildcards for guarantees about thread safety or execution order.

### `Comparator`

When a method needs to compare `Integer` values, `Comparator<Number>` suffices to compare two `Integer`s, because a comparator **consumes** its arguments. Hence many APIs accept `Comparator<? super T>`. A comparator must still satisfy consistent, transitive ordering rules; the compiler cannot verify business logic automatically.

## 7. When to use `<T, R>` vs. `?`?

**Named type parameters** such as `<T, R>` link types across multiple positions. **Wildcards** represent an unknown type lying within permitted bounds.

Compare:

```java
static <T, R> List<R> transform(
        List<? extends T> source,
        Mapper<? super T, ? extends R> mapper)
```

Here, `T` represents the kind of data being processed and `R` represents the result type. Wildcards simply widen the range of acceptable sources and callbacks. Replacing every position with `?` would lose the type relationship needed to return a useful `List<R>`.

For example, with `List<? extends Number>`:

- Reading elements as `Number` is safe.
- You cannot call `add(1)` through that reference, because the actual list could be `List<Double>`. The special case of adding `null` does not solve adding a `Number`.
- With `List<? super Integer>`, you can add `Integer`, but retrieved elements are only guaranteed to have type `Object`.

In `Function<?, String>`, the input type is unknown; you cannot safely call `apply(5)` through that reference even though the result can be read as `String`. Choose `Function<? super Integer,String>` if you want permission to pass an `Integer`.

**API design tip:** place wildcards on **method parameters** to maximize reusability, keep **return types easy to consume** such as `List<R>` when possible, and use named type parameters when positions must be tied together. Do not add wildcards to a simple API just to make it look more generic.

## 8. Common mistakes with generic lambdas and wildcards

### Using `extends` for a data-consuming callback

The following illustrative snippet has a problem at the call site:

```java
java.util.function.Predicate<? extends Number> p =
        (Number n) -> n.intValue() > 0;
// p.test(1); // Error: the actual type of ? extends Number is unknown.
```

The compiler cannot guarantee that the underlying callback accepts `Integer`; it could be a callback accepting only `Double`. To test `Integer`, choose `Predicate<? super Integer>`. If the callback genuinely handles every `Number`, declare `Predicate<Number>` directly.

### Assigning generic subtypes using inheritance intuition

```java
java.util.function.Function<Number, String> f = n -> n.toString();
// java.util.function.Function<Integer, String> invalid = f;
java.util.function.Function<? super Integer, ? extends CharSequence> ok = f;
```

Uncommenting `invalid` fails to compile due to invariance. The `ok` line is valid according to input/output roles. Do not use unchecked casts to force incompatible types.

### Confusing wildcard capture with lambda capture

These are two different concepts:

- **Lambda capture** is when a lambda accesses a local variable or parameter from an enclosing scope; that local variable must be `final` or `effectively final`.
- **Wildcard capture** is how the compiler represents the hidden type corresponding to `?`; error messages may display `CAP#1`. Read the wildcard's bound and data flow direction when troubleshooting errors.

Valid local variable capture example:

```java
String prefix = "id-";
java.util.function.Function<Integer, String> render =
        number -> prefix + number;
```

`prefix` is never reassigned after being captured. If an effectively final reference points to a mutable object, the object's contents can still change; being effectively final does not make the object immutable or thread-safe.

### Omitting the target type or using raw types

```java
java.util.function.Function<String, Integer> length =
        s -> s.length();
// Cannot infer a bare lambda without a target functional interface.
```

Raw types like `Function` discard input/output type information, can trigger unchecked warnings, and defer errors to runtime. When the compiler cannot infer a complex chain of generic methods, break the expression into explicitly typed variables or supply a valid type witness instead of dropping generics.

### Confusing wildcards with null/exception guarantees

`? extends R` does not guarantee a non-`null` result; `? super T` does not guarantee the callback accepts `null`; wildcards have no effect on checked exceptions, side effects, or thread safety. Each of these aspects must be documented and tested separately.

## 9. Type erasure and choosing standard interfaces

Java's generic checks happen primarily at **compile time**. Due to **type erasure**, `Function<String,Integer>` and `Function<Integer,String>` do not yield two distinct runtime generic classes that you could use to overload two methods differing only in type arguments.

You cannot write `instanceof List<String>` to check exact element types at runtime, nor can you instantiate `new T()` from a regular type variable. If runtime logic needs type information, pass metadata such as `Class<T>` or a well-designed type token. Do not try to extract generic types from the dynamic class name of a lambda.

Standard functional interfaces that work well in modern Java:

| Purpose | Interface |
| --- | --- |
| Accept `T`, return `R` | `Function<T,R>` |
| Accept `T`, return `boolean` | `Predicate<T>` |
| Accept `T`, perform side effect | `Consumer<T>` |
| Accept no input, produce `T` | `Supplier<T>` |
| Accept `T`, return same `T` | `UnaryOperator<T>` |
| Accept `T` and `U`, return `R` | `BiFunction<T,U,R>` |
| Process primitive `int` | `IntUnaryOperator`, `IntPredicate`, `IntConsumer`, `IntSupplier` by role |

Primitive specializations avoid boxing/unboxing when processing large volumes of data; choose based on the contract and measure rather than optimizing on guesswork.

### Testing a generic API

Include **compile-time** tests for callbacks accepting supertypes, callbacks returning subtypes, and usage with lambdas/method references. Then test runtime behavior, empty values, `null`, exceptions, mutation, and concurrency if part of the contract. Code that compiles proves the type relationship is valid, not that the callback implements the business logic properly.

## 10. Self-check exercises

**1.** A `Predicate<Number>` needs to be passed to a method filtering `Integer` values. Use `Predicate<? super Integer>` or `Predicate<? extends Integer>`? **Answer:** `? super Integer` because the predicate consumes `Integer`.

**2.** A `Supplier<Integer>` needs to be passed to a method expecting `Number`. Use `Supplier<? extends Number>` or `Supplier<? super Number>`? **Answer:** `? extends Number` because the supplier produces the result.

**3.** Given `Function<Number,String>`, the client only supplies `Integer` and expects a `CharSequence` result. **Answer:** declare the receiving parameter as `Function<? super Integer, ? extends CharSequence>`.

**4.** Given `Function<Integer,String>`, is it safe to assign it directly to `Function<Number,String>`? **No**; the target type promises to accept any `Number`, whereas the original function only promises to accept `Integer`.

**5.** Can you add an `Integer` to a `List<? extends Number>`? **No**, because the underlying list might be `List<Double>`. You can read elements as `Number`.

## 11. Conclusion

Generic functional interfaces let you define **concrete type relationships** between callbacks and data. Wildcards allow accepting callbacks that are **broader on input and narrower on output**: `? super T` for consumer positions and `? extends R` for producer positions. PECS is a useful starting point; to get complex APIs right, always trace the data flow of each type parameter.

This knowledge continues to apply in modern Java, especially when designing methods accepting `Function`, `Predicate`, `Consumer`, `Supplier`, or Streams. Prefer signatures that state the contract clearly with verifiable type inference, avoid raw types and unchecked casts, and do not confuse wildcards with runtime guarantees.

Reference specs/APIs: [JLS §15.27 — Lambda Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27), [JLS §4.5.1 — Type Arguments](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5.1), [java.util.function.Function](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html), [java.util.stream.Stream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html).
