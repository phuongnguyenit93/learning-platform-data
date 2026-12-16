# Parameter Type Inference, Return Types, and Using var in Lambdas

In Java, a **lambda** expression lets you describe a concise behavior to pass into a higher-order function, such as **map**, **filter**, **sort**, or a callback-accepting API. However, concise syntax does not mean the lambda is untyped. **Java uses the target type** to infer parameter types and check the lambda's result type. Starting in **Java 11**, you can use **var** when declaring lambda parameters while preserving static type inference.

This lesson belongs to the **Lambdas in Java** chapter of the **FUNCTIONAL_PROGRAMMING** module. The focus is on understanding the lambda type model rather than memorizing syntax. Understanding type inference helps you build higher-order pipelines, transform immutable data, distinguish pure functions from side effects, and weigh the trade-offs of bringing functional style into Java.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **target typing** and the relationship between a lambda and the single abstract method of a **functional interface**.
2. Write lambdas in all three parameter forms: **inferred**, **explicitly typed**, and **var**.
3. Determine the expected return type from the SAM method, distinguishing **value-returning** and **`void`** lambdas.
4. Understand why declaring **var f = x -> ...** fails without providing a target type.
5. Know the differences across Java 8, Java 10, and Java 11+, and the rule **against mixing var with other parameter declaration styles**.
6. Recognize tricky inference scenarios: overloading, generics, boxing/unboxing, method references, and checked exceptions.
7. Use lambdas in Stream/Optional without confusing them with laziness or purity.

## 1. Target Type and Functional Interfaces

A Java lambda has the basic form:

~~~java
(param) -> expression

(param) -> {
    // Statements
    return value;
}
~~~

Example:

~~~java
import java.util.function.Function;

Function<String, Integer> length = text -> text.length();

System.out.println(length.apply("Java")); // 4
~~~

In the lambda, we do not write the type name for **text**, yet Java knows it is a **String**. That comes from the abstract method of the target type **Function<String, Integer>**:

~~~text
Function<String, Integer>
          |       |
          |       +---- Result type: Integer
          +------------ Parameter type: String

SAM method: Integer apply(String input)

Lambda: text -> text.length()
        ^                ^
        String           int, boxed into Integer
~~~

Java does **not** simply inspect the body **text.length()** and guess any arbitrary type that has a `length` method. The target type specifies the signature the lambda must satisfy; the body is then checked against that signature.

### 1.1. What Is a Functional Interface?

A **functional interface** has one abstract method to implement (*single abstract method*, SAM) under the language rules; methods corresponding to public methods of Object do not count as functional abstract methods. The interface may still have **default methods** and **static methods**.

~~~java
@FunctionalInterface
interface Formatter {
    String format(int number);

    default String description() {
        return "Format an integer";
    }
}

Formatter formatter = number -> number + " items";
System.out.println(formatter.format(3)); // "3 items"
~~~

The **@FunctionalInterface** annotation asks the compiler to enforce this contract; an interface satisfying SAM can be used with lambdas even without the annotation. Conversely, an ordinary class or an interface with multiple non-equivalent abstract methods cannot automatically act as a lambda target.

Familiar functional types:

| Interface | SAM method | Meaning |
| --- | --- | --- |
| **Function<T,R>** | R apply(T value) | Transforms T to R |
| **Predicate<T>** | boolean test(T value) | Tests a condition |
| **Consumer<T>** | void accept(T value) | Accepts T, returns no value |
| **Supplier<T>** | T get() | Supplies T, takes no parameters |
| **UnaryOperator<T>** | T apply(T value) | Transforms T to T |
| **BiFunction<T,U,R>** | R apply(T t, U u) | Transforms two values to R |
| **Comparator<T>** | int compare(T a, T b) | Compares two values |
| **Runnable** | void run() | No parameters and no return value |

### 1.2. One Lambda Can Fit Multiple Target Types

~~~java
import java.util.function.Function;
import java.util.function.ToIntFunction;

Function<String, Integer> boxedLength =
    s -> s.length();

ToIntFunction<String> primitiveLength =
    s -> s.length();

System.out.println(boxedLength.apply("FP"));         // 2
System.out.println(primitiveLength.applyAsInt("FP")); // 2
~~~

With **Function<String,Integer>**, the `int` returned by `length()` is **boxed** into `Integer`. With **ToIntFunction<String>**, the SAM result is `int`. The same lambda body adapts because the target type determines the signature and required type conversions.

## 2. Where Does a Lambda Get Its Target Type?

Java can supply a target type from **assignment**, **method arguments**, **return values**, **casts**, or other compatible contexts.

### 2.1. From Assignment

~~~java
import java.util.function.Predicate;

Predicate<String> nonEmpty = value -> !value.isEmpty();
// value has type String.
~~~

### 2.2. From a Method Argument

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.function.Predicate;

class FilterExample {
    static long countMatching(
            List<String> data,
            Predicate<String> condition) {
        return data.stream().filter(condition).count();
    }

    public static void main(String[] args) {
        long count = countMatching(
            Arrays.asList("A", "", "BC"),
            text -> !text.isEmpty()
        );

        System.out.println(count); // 2
    }
}
~~~

In the `countMatching` call, the second parameter type is **Predicate<String>**, so **text** is `String`. You do not need an intermediate `Predicate` variable just to provide a target type.

### 2.3. From the Enclosing Method's Return Type

~~~java
import java.util.function.Function;

class FunctionFactory {
    static Function<String, Integer> createLength() {
        return text -> text.length();
    }
}
~~~

The return type declaration **Function<String,Integer>** on `createLength` determines the target type for the lambda expression after `return`.

### 2.4. From a Cast

~~~java
import java.util.function.IntUnaryOperator;

class CastExample {
    public static void main(String[] args) {
        IntUnaryOperator plusOne =
            (IntUnaryOperator) (n -> n + 1);

        System.out.println(plusOne.applyAsInt(4)); // 5
    }
}
~~~

The cast supplies the target functional interface. When there is no overload ambiguity, declaring the variable type explicitly is usually preferable to adding a cast.

### 2.5. Why Does Declaring `var` for the Lambda Variable Itself Fail?

~~~java
// DOES NOT COMPILE:
// var addOne = x -> x + 1;
~~~

A local variable declared with **var** (Java 10+) must infer its type from the initializer expression. Yet a lambda expression **needs a target type first**; it cannot decide on its own whether it should be `Function<Integer,Integer>`, `IntUnaryOperator`, or another interface.

Fix by specifying the target type:

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator addOne = x -> x + 1;
~~~

Or supply the target type with a cast:

~~~java
var addTwo = (IntUnaryOperator) (x -> x + 2);
System.out.println(addTwo.applyAsInt(3)); // 5
~~~

**Distinction:** `var` in a **local variable declaration** and `var` in a **lambda parameter list** are two different syntactic positions. Neither removes the lambda's need for a target functional interface.

## 3. Three Ways to Declare Lambda Parameter Types

Since **Java 11**, for a lambda with two parameters, all three styles below are valid:

~~~java
import java.util.function.BiFunction;

// 1. Implicitly inferred from the SAM.
BiFunction<Integer, Integer, Integer> sum1 =
    (a, b) -> a + b;

// 2. Explicit parameter types.
BiFunction<Integer, Integer, Integer> sum2 =
    (Integer a, Integer b) -> a + b;

// 3. Using var on every parameter (Java 11+).
BiFunction<Integer, Integer, Integer> sum3 =
    (var a, var b) -> a + b;

System.out.println(sum1.apply(2, 3)); // 5
System.out.println(sum2.apply(2, 3)); // 5
System.out.println(sum3.apply(2, 3)); // 5
~~~

All three lambdas share the **same target type**. The keyword `var` does **not** make parameters dynamically typed or turn them into `Object`: the parameters are still `Integer` per the `BiFunction<Integer,Integer,Integer>` signature.

### 3.1. Single-Parameter Lambdas

~~~java
import java.util.function.Function;

Function<String, Integer> a = s -> s.length();
Function<String, Integer> b = (s) -> s.length();
Function<String, Integer> c = (String s) -> s.length();
Function<String, Integer> d = (var s) -> s.length(); // Java 11+
~~~

Only a **single implicitly inferred parameter** may omit parentheses. When writing explicit types or `var`, parentheses are mandatory.

~~~java
// DOES NOT COMPILE:
// Function<String, Integer> bad1 = var s -> s.length();
// Function<String, Integer> bad2 = String s -> s.length();
~~~

### 3.2. Zero-Parameter Lambdas

~~~java
import java.util.function.Supplier;

Supplier<String> name = () -> "Java";
System.out.println(name.get()); // Java
~~~

Empty parentheses **()** are required when a lambda takes no parameters; there are no variables to type or annotate with `var`.

### 3.3. Do Not Mix Declaration Styles

~~~java
import java.util.function.BiFunction;

// Valid: both implicitly inferred.
BiFunction<String, String, String> a =
    (left, right) -> left + right;

// Valid: both specify String.
BiFunction<String, String, String> b =
    (String left, String right) -> left + right;

// Valid: both use var.
BiFunction<String, String, String> c =
    (var left, var right) -> left + right;

// DOES NOT COMPILE:
// BiFunction<String, String, String> d =
//     (var left, right) -> left + right;

// DOES NOT COMPILE:
// BiFunction<String, String, String> e =
//     (String left, var right) -> left + right;

// DOES NOT COMPILE:
// BiFunction<String, String, String> f =
//     (String left, right) -> left + right;
~~~

Within the same lambda parameter list, choose **all implicitly inferred**, or **all explicitly typed**, or **all `var`**. Mixing these styles is disallowed.

| Parameter count | Implicitly inferred | Explicitly typed | var (Java 11+) |
| --- | --- | --- | --- |
| 0 | () -> 1 | No parameters to type | Not applicable |
| 1 | x -> x or (x) -> x | (String x) -> x | (var x) -> x |
| 2 | (x, y) -> x + y | (int x, int y) -> x + y | (var x, var y) -> x + y |

The expressions in the table only illustrate **syntax**; in real code they still must be placed in a compatible target functional interface.

## 4. Inferring Parameters from the SAM, Not from Variable Names

~~~java
import java.util.Comparator;

Comparator<String> byLength =
    (first, second) ->
        Integer.compare(first.length(), second.length());
~~~

With `Comparator<String>`, the SAM is **int compare(String first, String second)**. Therefore, `first` and `second` have type `String`, and the lambda result must be compatible with `int`. Renaming the variables to `x`/`y` does not change their types.

### 4.1. Explicit Types Must Match the Target

~~~java
Comparator<String> explicit =
    (String first, String second) ->
        Integer.compare(first.length(), second.length());

// DOES NOT COMPILE:
// Comparator<String> invalid =
//     (Integer a, Integer b) -> a.compareTo(b);
~~~

Declaring `(Integer,Integer)` fails to satisfy `Comparator<String>`'s signature. Even if the lambda body would compile in isolation, the target type remains binding.

### 4.2. Boxing and Primitive-Specialized Interfaces

~~~java
import java.util.function.IntPredicate;
import java.util.function.Predicate;

IntPredicate positiveInt = n -> n > 0;
Predicate<Integer> positiveBoxed = n -> n > 0;

System.out.println(positiveInt.test(3));     // true
System.out.println(positiveBoxed.test(3));   // true
~~~

In `IntPredicate`, `n` is **int**. In `Predicate<Integer>`, `n` is **Integer**, which may be unboxed in the comparison expression. Specialized interfaces like `IntPredicate`, `IntUnaryOperator`, or `ToIntFunction<T>` can avoid some boxing/unboxing, though actual performance impact should be measured in real contexts.

### 4.3. Generic Methods Help Determine Types

~~~java
import java.util.List;
import java.util.function.Predicate;

class GenericExample {
    static <T> long countIf(
            List<T> data,
            Predicate<? super T> test) {
        return data.stream().filter(test).count();
    }

    public static void main(String[] args) {
        long result = countIf(
            List.of("FP", "", "Java"),
            s -> !s.isEmpty()
        );
        System.out.println(result); // 2
    }
}
~~~

The `List<String>` argument supplies information inferring `T` as `String`, allowing the `Predicate` callback to fit string elements. With complex generics, errors can stem from **multiple type constraints interacting simultaneously**, not just lambda syntax.

## 5. Return Type of a Lambda

A Java lambda **has no separate place to declare a return type** like a regular method. The expected return type comes from the **SAM of the target functional interface**. The lambda body must be compatible with that type.

~~~java
import java.util.function.Function;
import java.util.function.Supplier;

Function<Integer, String> label =
    n -> "Number " + n;

Supplier<Integer> answer =
    () -> 42;
~~~

The first lambda returns `String`. The second has an expression `42` of type `int`, which is boxed into `Integer` per the target.

### 5.1. Expression Body Returning a Value

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

Function<Integer, Integer> square = n -> n * n;
Predicate<String> longText = s -> s.length() > 4;
~~~

The expression body is checked against the SAM's return type. Not every value-producing expression can be used in a `void` target position; **void compatibility** must be considered.

### 5.2. Block Body and Return Branches

~~~java
Function<Integer, String> signLabel = n -> {
    if (n > 0) {
        return "Positive";
    }
    if (n < 0) {
        return "Negative";
    }
    return "Zero";
};
~~~

With a target requiring a `String` result, all paths that can complete normally must return a compatible type or terminate abnormally (such as throwing an exception). Missing a `return` on a path causes a compiler error.

~~~java
// DOES NOT COMPILE: missing return when n <= 0.
// Function<Integer, String> bad = n -> {
//     if (n > 0) return "Positive";
// };

// DOES NOT COMPILE: returns int for String target.
// Function<Integer, String> bad2 = n -> {
//     if (n > 0) return "OK";
//     return 1;
// };
~~~

### 5.3. Void Lambdas and Statement Expressions

~~~java
import java.util.function.Consumer;

Consumer<String> printer =
    message -> System.out.println(message);

printer.accept("Hello");
~~~

`Consumer.accept` returns `void`. Calling `System.out.println` is a **statement expression**, fitting the expression body of a `void` lambda.

~~~java
Runnable printHello = () -> {
    System.out.println("Hello");
    return; // Valid: return without a value.
};

// DOES NOT COMPILE:
// Runnable broken = () -> { return 42; };
~~~

A boolean comparison expression is not a statement expression:

~~~java
// DOES NOT COMPILE:
// Consumer<String> invalid = s -> s.length() > 0;

// Valid for a SAM requiring boolean:
Predicate<String> hasText = s -> s.length() > 0;
~~~

In Java, a value-returning method call can still be a **statement expression** suitable for a void-compatible lambda if the value is discarded. However, pure arithmetic or boolean expressions like `n + 1` or `s.length() > 0` do not become statement expressions merely because their results are unused.

### 5.4. Distinguishing `void` from `Void`

~~~java
import java.util.function.Function;

Function<String, Void> trace = text -> {
    System.out.println(text);
    return null;
};
~~~

`Void` is a **reference type**, whereas `void` means **no return value**. When you only need an action, `Consumer` or `Runnable` usually expresses intent more clearly than `Function<T,Void>`.

## 6. Using `var` in Lambda Parameters: Java 11+

**Java 8** introduced lambdas into the language. **Java 10** added `var` for local variable declarations. **Java 11** extended `var` syntax to **type-inferred lambda parameters**.

~~~java
import java.util.function.BinaryOperator;

BinaryOperator<String> join =
    (var left, var right) -> left + right;
~~~

Both parameters still have type `String` because the SAM of `BinaryOperator<String>` is `String apply(String,String)`. `var` does not change the target type, does not introduce dynamic typing, and has no direct connection to asynchronous execution.

### 6.1. Key Reason: Adding Annotations While Keeping Type Inference

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.function.BinaryOperator;

@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.SOURCE)
@interface ReviewedParameter {}

class AnnotationExample {
    static BinaryOperator<String> combine =
        (@ReviewedParameter var left,
         @ReviewedParameter var right) -> left + right;
}
~~~

`var` lets you attach annotations to parameters without writing explicit type names. The annotation in this example **does not automatically perform null checks or any runtime behavior**; its effect depends on how it is defined and processed by tooling.

### 6.2. Every Parameter Must Choose `var` Together

~~~java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Integer> sum =
    (var x, var y) -> x + y;

// DOES NOT COMPILE: mixing var with implicit inference.
// BiFunction<Integer, Integer, Integer> wrong =
//     (var x, y) -> x + y;

// DOES NOT COMPILE: mixing var with explicit types.
// BiFunction<Integer, Integer, Integer> wrong2 =
//     (var x, Integer y) -> x + y;
~~~

Even if you only need an annotation on one parameter, the remaining parameters must also use `var` if you opt into the `var` form:

~~~java
// Assuming ReviewedParameter annotation is already defined.
BinaryOperator<String> merge =
    (@ReviewedParameter var first, var second) -> first + second;
~~~

### 6.3. `var` Cannot Replace the Target Type

~~~java
import java.util.function.Function;

Function<String, Integer> length =
    (var text) -> text.length(); // text is String.

// DOES NOT COMPILE:
// var broken = (var text) -> text.length();
~~~

On the broken line, both the variable declaration and the lambda parameter ask for inference without any target functional interface. Using `var` more times **does not add target type information**.

### 6.4. Version Table and Compiler Configuration

| Syntax | Supported version | Role |
| --- | --- | --- |
| s -> s.length() in matching SAM | Java 8 | Lambda with implicitly inferred parameter type |
| (String s) -> s.length() | Java 8 | Lambda with explicitly typed parameter |
| var number = 3; | Java 10 | Local variable type inference |
| (var s) -> s.length() in matching SAM | Java 11 | Lambda parameter type inference using `var` |

If a project sets a **source level lower than Java 11**, `var` syntax in lambdas is unavailable even when a newer JDK is installed. Check the actual compiler configuration, especially flags like **--release** or equivalent build-system settings.

## 7. Overloading and Generics: When the Inferencer Needs More Context

### 7.1. Overloads with Similar SAM Signatures

~~~java
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class OverloadExample {
    static void execute(Supplier<String> supplier) {
        System.out.println(supplier.get());
    }

    static void execute(Callable<String> callable) {
        try {
            System.out.println(callable.call());
        } catch (Exception ex) {
            throw new RuntimeException(ex);
        }
    }

    public static void main(String[] args) {
        // DOES NOT COMPILE: ambiguous overload.
        // execute(() -> "hello");

        // Use a cast to select the target.
        execute((Supplier<String>) () -> "hello");

        // Or declare a variable with an explicit type.
        Callable<String> job = () -> "world";
        execute(job);
    }
}
~~~

**Supplier<String>** and **Callable<String>** both describe a zero-parameter SAM returning `String`. The lambda **() -> "hello"** by itself is insufficient to disambiguate which overload to pick. A cast or intermediate variable makes the target type explicit.

Note: this is not a reason to pick a cast arbitrarily. `Supplier` declares no checked exceptions, whereas `Callable.call()` declares that it can throw `Exception`. Choose the interface with **the right contract**.

### 7.2. Generic Methods Constrain Both Input and Output Types

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

class GenericMapExample {
    static <A, B> List<B> transform(
            List<A> items,
            Function<? super A, ? extends B> convert) {
        List<B> result = new ArrayList<>();
        for (A item : items) {
            result.add(convert.apply(item));
        }
        return result;
    }

    public static void main(String[] args) {
        List<Integer> lengths = transform(
            List.of("Java", "FP", "Lambda"),
            value -> value.length()
        );

        System.out.println(lengths); // [4, 2, 6]
    }
}
~~~

The input list's type tells the compiler `A` is `String`. The expected result type `List<Integer>` and the expression `value.length()` constrain `B`. Inference in a generic method is **finding a consistent solution across type constraints**, not simply guessing from lambda variable names.

If inference fails in complex APIs, you can assist the compiler by:

- Introducing a **typed intermediate variable** like `Function<String,Integer>` before the call.
- Explicitly typing lambda parameters if that genuinely clarifies meaning.
- Providing explicit type arguments on the generic method call when necessary.
- Avoiding raw types that erase type information.

Do not rush to add unsafe casts just to silence error messages. First inspect the API's generic signature and the source data types.

### 7.3. The Lambda Body Cannot Choose a Return Type Regardless of the Target

~~~java
import java.util.function.Function;

Function<Integer, Number> half =
    n -> n / 2.0;

Number result = half.apply(3); // Double with value 1.5
~~~

The expression `n / 2.0` has type `double`, which can be boxed to `Double` and used as `Number` per the target. That does not mean the lambda "defines" its return type as `Double` in every context; the target interface already requested `Number`.

~~~java
// DOES NOT COMPILE: numbers do not automatically become Strings.
// Function<Integer, String> wrong = n -> n + 1;

// Valid when converting explicitly.
Function<Integer, String> correct =
    n -> Integer.toString(n + 1);
~~~

### 7.4. Checking Types of Conditional Branches

~~~java
import java.util.function.Function;

Function<Integer, String> category =
    n -> n > 0 ? "Positive" : "Non-positive";
~~~

Both branches yield `String`, matching the target. If branches return different types, Java applies conditional-expression and target-typing rules accordingly; do not assume it is always valid merely because every value can convert to `Object`. Define domain results with **consistent types**.

## 8. Method References Also Need a Target Type

When a lambda simply calls an existing method, a **method reference** is often shorter and clearer:

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

Function<String, Integer> lengthLambda =
    s -> s.length();
Function<String, Integer> lengthReference =
    String::length;

Predicate<String> emptyLambda =
    s -> s.isEmpty();
Predicate<String> emptyReference =
    String::isEmpty;
~~~

In these examples, the two forms behave equivalently when applied to appropriate inputs. **A method reference is also an expression requiring a target type**.

~~~java
// DOES NOT COMPILE: missing target type.
// var length = String::length;

Function<String, Integer> length = String::length;
~~~

You do not need to replace every lambda with a method reference. If you need conditionals, two-step transformations, value checks, or domain branching, a lambda expression can be easier to read:

~~~java
import java.util.function.Function;

Function<String, String> normalized =
    s -> s.trim().toUpperCase();
~~~

Choose the form that clarifies **intent**, not merely the one with fewer characters.

## 9. Type Inference in Stream and Optional

### 9.1. Types Across Stream Steps

~~~java
import java.util.List;
import java.util.stream.Collectors;

class PipelineExample {
    public static void main(String[] args) {
        List<String> normalized = List.of("  Java ", "", " FP ")
            .stream()
            .map(text -> text.trim())
            .filter(text -> !text.isEmpty())
            .map(text -> text.toUpperCase())
            .collect(Collectors.toList());

        System.out.println(normalized); // [JAVA, FP]
    }
}
~~~

Breakdown:

1. **stream()** creates `Stream<String>`.
2. **map** takes `Function<? super String,? extends R>`; `text` is `String` and `trim`'s result is `String`.
3. **filter** expects `Predicate<? super String>`; the lambda returns `boolean`.
4. The second **map** continues transforming `String` to `String`.
5. **collect** gathers the results into `List<String>`.

Java Stream intermediate operations are generally **lazy**; callbacks are invoked when executing a *terminal operation* such as `collect` or `count`, depending on the pipeline. That does **not** mean the lambda itself is lazy. The lambda merely describes behavior; Stream decides when to invoke it.

### 9.2. `map` Can Change Element Types

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> lengths = List.of("A", "Java", "Functional")
    .stream()
    .map(s -> s.length())
    .collect(Collectors.toList());

System.out.println(lengths); // [1, 4, 10]
~~~

`Stream<String>` turns into `Stream<Integer>`. `String.length` returns `int`, and the result is boxed into `Integer` matching the generic `Stream<Integer>`. There is no need to annotate `Integer` on the lambda parameter.

### 9.3. `Optional.map` and Exceptions

~~~java
import java.util.Optional;

Optional<String> raw = Optional.of("42");
Optional<Integer> parsed = raw.map(Integer::parseInt);

System.out.println(parsed); // Optional[42]
~~~

If the input is an invalid string, `Integer.parseInt` throws `NumberFormatException`. **`Optional.map` does not automatically catch errors** and turn them into `Optional.empty()`. The result type `Optional<Integer>` expresses presence/absence per `Optional` rules; it does not make every parse safe.

### 9.4. `map` Differs from `flatMap` Even When the Lambda Is Inferred Correctly

~~~java
import java.util.Optional;

Optional<String> maybeCode = Optional.of("12");

Optional<Optional<Integer>> nested =
    maybeCode.map(code -> Optional.of(Integer.parseInt(code)));

Optional<Integer> flat =
    maybeCode.flatMap(code -> Optional.of(Integer.parseInt(code)));
~~~

`map` preserves the `Optional` layer returned by the callback, whereas `flatMap` flattens one layer of `Optional`. **Knowing the lambda parameter type does not automatically solve callbacks returning contextual types**; choose the operation matching the computation's semantics.

## 10. Variable Capture: Effectively Final Is Not Object Immutability

### 10.1. Captured Local Variables Must Be `final` or `effectively final`

~~~java
import java.util.function.IntUnaryOperator;

int increment = 3;
IntUnaryOperator addIncrement = n -> n + increment;

System.out.println(addIncrement.applyAsInt(4)); // 7
~~~

Here `increment` is *effectively final*: it is not reassigned after initialization. Adding **increment++** in the same scope causes a compile error because the captured local variable is no longer effectively final.

~~~java
// DOES NOT COMPILE if increment is captured:
// increment++;
~~~

This rule applies to the **local variable**, and does not automatically freeze any object the variable points to.

### 10.2. Capturing a Reference to a Mutable Object Still Has Side Effects

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> messages = new ArrayList<>();
Consumer<String> remember = text -> messages.add(text);

remember.accept("A");
remember.accept("B");
System.out.println(messages); // [A, B]
~~~

The `messages` variable is not reassigned, yet the list **is mutated** via `add`. Therefore, the lambda has side effects. Using functional syntax or satisfying effectively final rules is **not enough** to guarantee a transformation is pure.

### 10.3. Use Non-Mutating Transformations When Possible

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> source = List.of("a", "b");
List<String> upper = source.stream()
    .map(String::toUpperCase)
    .collect(Collectors.toList());

System.out.println(source); // [a, b]
System.out.println(upper);  // [A, B]
~~~

With immutable data and pure callbacks, pipelines are easier to test and reason about. However, **using Stream does not force callbacks to be pure**; inspect actual callback behavior.

### 10.4. Zero Parameters Can Still Depend on External State

~~~java
import java.util.function.Supplier;

Supplier<Long> now = () -> System.currentTimeMillis();
~~~

This lambda still reads the system clock. Two calls to `Supplier.get()` can return different numbers. A lambda is **not synonymous** with a pure function, asynchrony, or lazy evaluation: those properties depend on the function's implementation and the API invoking it.

## 11. Checked Exceptions Are Constrained by the SAM

Java checks **checked exceptions** thrown from callbacks against the SAM signature.

~~~java
import java.io.IOException;
import java.util.concurrent.Callable;
import java.util.function.Supplier;

Callable<String> mayFail = () -> {
    throw new IOException("Could not read data");
};

// DOES NOT COMPILE unless IOException is handled:
// Supplier<String> invalid = () -> {
//     throw new IOException("Could not read data");
// };
~~~

**Callable.call()** is declared to throw `Exception`, whereas **Supplier.get()** declares no checked exceptions. Thus, two SAMs with the same parameter count and result type do not necessarily share the same error contract.

If an API fetches data using a method that can throw `IOException`, a `Supplier` callback must handle it explicitly:

~~~java
// Assuming loadText() is defined with throws IOException.
Supplier<String> withFallback = () -> {
    try {
        return loadText();
    } catch (IOException ex) {
        return "fallback";
    }
};
~~~

This is merely an example of **translating an error policy**. Not every application should return a fallback: in some cases you should preserve error information in a result type, log in a controlled manner, or propagate errors through a suitable higher-level API.

Unchecked exceptions can still occur when the callback runs. The compiler verifies return types and checked exceptions, but cannot guarantee internal logic will not fail at runtime.

## 12. Common Mistakes and How to Fix Them

| Symptom | Illustrative code | Fix |
| --- | --- | --- |
| Missing target type | var f = x -> x + 1; | Declare `IntUnaryOperator f` or cast intentionally |
| Parameter type mismatches SAM | Function<String,Integer> f = (Integer x) -> x; | This `Function`'s parameter is `String` |
| Mixing var and implicit inference | (var a, b) -> ... | Use `(var a, var b)` or `(a, b)` |
| Mixing var and explicit type | (var a, Integer b) -> ... | Pick one style for all parameters |
| Missing parentheses around var | var x -> x | Use `(var x) -> x` |
| Java source level too low | (var x) -> ... on Java 8 | Use Java 11+ or omit `var` |
| Wrong result type | Function<Integer,String> f = n -> n + 1; | Explicitly convert `n + 1` to `String` |
| Missing return | n -> { if(n>0) return "yes"; } | Add appropriate return/throw paths |
| Returning value for void SAM | Runnable r = () -> { return 1; }; | Write a void-compatible body or change SAM |
| Ambiguous overload | execute(() -> "hi") | Supply target type via variable or cast |
| Capturing reassigned variable | Use local `x` in lambda then `x++` | Keep `x` effectively final or redesign input |
| Incompatible checked exception | `Supplier` throwing `IOException` | Catch/convert or choose another interface |
| Unintended context type nesting | `Optional.map` returning nested `Optional` | Consider `Optional.flatMap` |
| Callback mutating shared state | Calling `list.add` inside `map`/`filter` | Separate pure core and side-effect zone |

### Diagnostic Checklist

1. **What is the lambda's target type?** Find the exact SAM, including parameter count and return type.
2. **Do all parameters use the same declaration style?** If using `var`, every parameter must use `var`.
3. **Is the target `void` or value-returning?** Is the expression/block body compatible?
4. **Are there any paths missing `return` or unhandled checked exceptions?**
5. **Do overloads or generics make the target ambiguous?** Try a clearly typed intermediate variable.
6. **Does the Java source level support the syntax?** Specifically, `var` lambda parameters require Java 11+.
7. **Are captured variables reassigned?** Are there mutable objects or hard-to-observe side effects?

## 13. Putting It Together: Filtering and Formatting Orders

Suppose we want to filter orders meeting a total threshold, then map them into display labels:

~~~java
import java.util.List;
import java.util.stream.Collectors;

class OrderPipeline {
    static final class Order {
        private final String id;
        private final long totalCents;

        Order(String id, long totalCents) {
            this.id = id;
            this.totalCents = totalCents;
        }

        String getId() {
            return id;
        }

        long getTotalCents() {
            return totalCents;
        }
    }

    static List<String> expensiveOrders(
            List<Order> orders, long minCents) {
        return orders.stream()
            .filter(order -> order.getTotalCents() >= minCents)
            .map(order -> order.getId() + ": " + order.getTotalCents())
            .collect(Collectors.toList());
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("A", 100),
            new Order("B", 500),
            new Order("C", 700)
        );

        System.out.println(expensiveOrders(orders, 500));
        // [B: 500, C: 700]
    }
}
~~~

Analysis:

- `orders.stream()` produces **Stream<Order>**.
- `filter` needs **Predicate<? super Order>**; the parameter `order` has type `Order`, and the result is `boolean`.
- `map` needs **Function<? super Order,? extends R>**; the string concatenation yields `String`, resulting in `Stream<String>`.
- `collect` builds `List<String>`.
- `minCents` is a parameter of the enclosing method captured by the lambda; since it is not reassigned, it is effectively final.

In Java 11+, the two lambdas can be written:

~~~java
// Replacing the two lambda steps in the pipeline:
// .filter((var order) -> order.getTotalCents() >= minCents)
// .map((var order) -> order.getId() + ": " + order.getTotalCents())
~~~

Adding `var` does **not** change `order`'s type, does not affect the result type, and does not automatically make the pipeline faster or slower. When no annotations or style reasons require it, the concise **order -> ...** form is usually easier to read.

### Should You Always Use Stream Instead of `for`?

No. Loops are often clearer for algorithms with heavy local state, special early-exit branches, or workflows with strictly ordered side effects. Java supports functional style as **a design tool**, rather than forcing every loop and local variable to be replaced with lambdas.

## 14. Practice Exercises

### Exercise 1 — Identify Parameter and Return Types

For each line below, identify the static type of each parameter and the return type according to the SAM:

~~~java
Function<String, Integer> a = s -> s.length();
Predicate<Integer> b = n -> n > 0;
BiFunction<String, String, String> c = (x, y) -> x + y;
IntUnaryOperator d = n -> n * n;
~~~

Which imports from `java.util.function` are needed?

### Exercise 2 — Rewrite Parameter Syntax

Given:

~~~java
BiFunction<Integer, Integer, Integer> sum =
    (left, right) -> left + right;
~~~

Rewrite using **explicit parameter types** and **Java 11+ `var`**. Why is `(var left, right)` invalid?

### Exercise 3 — `var` for a Local Variable

Explain why the following fails to compile:

~~~java
// var formatter = value -> value.toString();
~~~

Fix it using `Function<Integer,String>` or an appropriate cast.

### Exercise 4 — `return` and `void`

Classify these examples as valid or invalid:

~~~java
Supplier<Integer> a = () -> 42;
Runnable b = () -> System.out.println("OK");
Function<Integer, String> c = n -> {
    if (n > 0) return "positive";
    return "non-positive";
};
// Runnable d = () -> 42;
// Consumer<String> e = s -> s.length() > 0;
~~~

Explain based on SAM return types and statement expressions.

### Exercise 5 — Overload Ambiguity

A class has `execute(Supplier<String>)` and `execute(Callable<String>)`. Why is `execute(() -> "hello")` ambiguous? Suggest two ways to supply a target type without changing the computation.

### Exercise 6 — `var` with Annotations

Define an annotation with `@Target(ElementType.PARAMETER)`. Attach the annotation to the first parameter of `BinaryOperator<String>` and use `var` on both parameters. Why must the second parameter also use `var` even without an annotation?

### Exercise 7 — Generic Inference

Using the `transform` method from Section 7:

~~~java
List<String> labels = transform(
    List.of(1, 2, 3),
    value -> "Number " + value
);
~~~

Infer `A`, `B`, the type of `value`, and the type of the returned list.

### Exercise 8 — Captured Local Variable

~~~java
int bonus = 2;
IntUnaryOperator adjust = n -> n + bonus;
// bonus = 3;
~~~

Why does the commented line cause an error if uncommented? If `bonus` is replaced with a mutable object, is the lambda guaranteed to be a pure function?

### Exercise 9 — Specialized Interfaces

Compare `Function<String,Integer>` and `ToIntFunction<String>` for getting string length. Write both lambdas and state one potential advantage of the specialized interface.

### Exercise 10 — Method References

Compare `Function<String,Integer> f = s -> s.length()` with `Function<String,Integer> g = String::length`. Why does `var h = String::length` not compile? When is a longer lambda more readable than a method reference?

### Reference Answers

- **Exercise 1:** `a` takes `String`, returns `Integer`; `b` takes `Integer`, returns `boolean`; `c` takes two `String`s, returns `String`; `d` takes `int`, returns `int`. Import `Function`, `Predicate`, `BiFunction`, `IntUnaryOperator`.
- **Exercise 2:** `(Integer left, Integer right) -> left + right` and `(var left, var right) -> left + right`. A single lambda cannot mix parameter declaration styles.
- **Exercise 3:** A lambda needs a target type first, while local `var` must infer its type from the initializer. Fix with `Function<Integer,String> formatter = value -> value.toString();` or `var formatter = (Function<Integer,String>) (value -> value.toString());`.
- **Exercise 4:** `a`/`b`/`c` are valid. `d` is invalid because `42` is not a statement expression fitting a `void` SAM. `e` is invalid because a boolean comparison expression is not a statement expression.
- **Exercise 5:** `Supplier` and `Callable` both take 0 parameters and return `String`; use `execute((Supplier<String>) () -> "hello")` or declare `Callable<String> job = () -> "hello";` and call `execute(job)`.
- **Exercise 6:** `(@ReviewedParameter var first, var second) -> first + second` with the declared annotation. You cannot write `(@ReviewedParameter var first, second)` because it mixes `var` and implicit declaration.
- **Exercise 7:** `A` is `Integer`, `B` is `String`, `value` is `Integer`, returned list is `List<String>`.
- **Exercise 8:** Captured local variables must be final/effectively final; reassigning `bonus` is invalid. If capturing a reference to a mutable object, the callback can have side effects.
- **Exercise 9:** `Function<String,Integer> f = s -> s.length();` and `ToIntFunction<String> g = s -> s.length();`. `ToIntFunction` returns `int` directly and can reduce boxing.
- **Exercise 10:** Both lambdas and method references need a target functional interface. Use a lambda when you need to show conditions or multiple transformations.

## Key Takeaways

- **Lambdas are typed by their target functional interface**, relying on the SAM to infer parameters and verify return types.
- Since Java 11, you can declare lambda parameters with **var**, but **do not mix var** with implicitly inferred or explicitly typed parameters in the same list.
- **Var does not create dynamic typing** and does not replace target typing. Local-variable `var` is from Java 10; lambda-parameter `var` is from Java 11.
- **Lambdas do not declare a separate return type.** The result type comes from the SAM; expression/block bodies must match, especially with void-compatible lambdas and `return` branches.
- Overloading, generics, boxing/unboxing, method references, and checked exceptions all affect lambda compilability and typing behavior.
- A lambda is not synonymous with a **pure function**, **lazy evaluation**, or **asynchrony**. Examine the callback, mutable state, and the API invoking the lambda.

Understanding **target typing**, SAM return types, and the limits of `var` lets you write Java lambdas that are both concise and type-accurate. This is the foundation for intentionally using higher-order functions, composition, Streams, and immutable data operations, rather than relying on isolated syntax tricks.
