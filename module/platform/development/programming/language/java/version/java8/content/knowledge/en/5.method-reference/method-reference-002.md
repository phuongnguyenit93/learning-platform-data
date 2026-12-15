# Static Method References in Java

## Learning Objectives

A **static method reference** has the syntax `TypeName::staticMethodName`, supported since **Java 8** and still a core part of modern Java. It lets you use **an existing `static` method** as the implementation of the single abstract method (SAM) of a functional interface, instead of writing a lambda merely to forward arguments.

After completing this lesson, you will be able to:

- Recognize and correctly write `TypeName::staticMethodName`.
- Explain **target typing**: the functional interface determines the expected signature; the compiler selects the matching static method.
- Convert back and forth between forwarding lambdas and static method references when they are **truly equivalent**.
- Use references to `Integer.parseInt`, `Integer.sum`, `Math.max`, `Objects.nonNull`, and custom static methods in `map`, `filter`, `reduce`, and other APIs.
- Handle overloads, generics, boxing/unboxing, checked exceptions, `null`, and method resolution errors.
- Distinguish static method references from bound instance, unbound instance, and constructor references; avoid mistaking `::` for an immediate invocation.

## 1. Syntax and Basic Meaning

Syntax:

~~~java
TypeName::staticMethodName
~~~

Example:

~~~java
java.util.function.Function<String, Integer> parser =
        Integer::parseInt;

int number = parser.apply("42"); // 42
~~~

`Integer.parseInt(String)` is a static method taking `String` and returning `int`. The reference expression `Integer::parseInt` is used where `Function<String,Integer>` is expected, which has SAM `Integer apply(String)`. The compiler selects the matching overload and applies boxing from `int` to `Integer` as needed.

The equivalent forwarding lambda:

~~~java
java.util.function.Function<String, Integer> parser =
        text -> Integer.parseInt(text);
~~~

**Both ways express the same behavior of calling the static method `parseInt`** in this context. A method reference is usually more concise when a lambda only calls a single method with forwarded parameters.

Distinguish clearly:

- `Integer.parseInt("42")` is an **immediate method invocation at the expression site** and yields an `int`.
- `Integer::parseInt` is a **method reference expression**, converted into an instance of the target functional interface; the call to `parseInt` happens when the SAM is executed (e.g., `parser.apply("42")`).
- You cannot use `Integer::parseInt` as a standalone value without an appropriate **target type**; a method reference is a **poly expression** whose type is determined by context.

### Example Comparing Immediate Call and Reference

~~~java
int direct = Integer.parseInt("7");

java.util.function.Function<String, Integer> deferred =
        Integer::parseInt;

int viaFunction = deferred.apply("7");
~~~

`direct` and `viaFunction` both equal `7`. The difference is that `deferred` **holds behavior that can be invoked later**; it does not carry the result `7` at the moment it is initialized.

## 2. The Functional Interface Supplies the Target Type

Java cannot deduce the exact method from the character sequence `Integer::parseInt` alone, because `parseInt` has multiple overloads and a method reference can be used in many contexts.

The compiler looks at the **functional interface at the target site**:

| Target type | SAM signature | Matching static reference |
| --- | --- | --- |
| `Function<String,Integer>` | `Integer apply(String)` | `Integer::parseInt` |
| `ToIntFunction<String>` | `int applyAsInt(String)` | `Integer::parseInt` |
| `BiFunction<String,Integer,Integer>` | `Integer apply(String,Integer)` | `Integer::parseInt`, using the overload with `radix` |
| `IntBinaryOperator` | `int applyAsInt(int,int)` | `Math::max` |
| `BinaryOperator<Integer>` | `Integer apply(Integer,Integer)` | `Integer::sum` |
| `Predicate<Object>` | `boolean test(Object)` | `Objects::nonNull` |
| `Comparator<Integer>` | `int compare(Integer,Integer)` | `Integer::compare` (unboxing) |

The examples in the table are based on stable Java SE APIs still usable in modern Java. They illustrate an important point: **the same static method name can be compatible with different functional interfaces**, depending on the signature, valid type conversions, and selected overload.

Example:

~~~java
java.util.function.ToIntFunction<String> count =
        Integer::parseInt;

java.util.function.BiFunction<String, Integer, Integer> parseRadix =
        Integer::parseInt;

// count.applyAsInt("123") == 123
// parseRadix.apply("ff", 16) == 255
~~~

The first reference uses `parseInt(String)`; the second uses `parseInt(String,int)`. The Java specification checks the parameter/return types of the functional interface, parameter count, overload resolution, and permitted conversions. There is **no** rule saying "as long as the method name matches, the compiler picks an arbitrary overload."

## 3. Using Custom Static Methods

Static method references are not limited to library classes. You can reference a static method of a class you write, provided visibility and signatures are compatible:

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

class Helpers {
    static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    static String wrap(String value) {
        return "[" + value + "]";
    }
}

class Usage {
    Predicate<String> valid = Helpers::hasText;
    Function<String, String> display = Helpers::wrap;
}
~~~

This snippet **illustrates classes and fields**, not a standalone program with `main`. Both method references refer to `static` methods:

- `Helpers::hasText` matches `Predicate<String>` with SAM `boolean test(String)`.
- `Helpers::wrap` matches `Function<String,String>` with SAM `String apply(String)`.

`String.isBlank()` has existed since **Java 11** and is used in modern Java. If you need to compile with `--release 8`, you must adjust the whitespace check to match your program's requirements; the static method reference syntax itself still works.

A reference to a `private static` method is also valid when written in a scope with access permission, such as inside the class defining the method. **`private`/`public`/package-private access rules remain in force**; `::` does not bypass access control.

## 4. Why Are Static Method References Useful?

For string processing, numeric conversion, or collection handling, a lambda of the form "take a parameter and forward it unchanged into a static method" can lengthen code without adding information.

Compare:

~~~java
java.util.List<String> raw =
        java.util.Arrays.asList("10", "20", "30");

java.util.List<Integer> byLambda =
        raw.stream()
           .map(text -> Integer.parseInt(text))
           .collect(java.util.stream.Collectors.toList());

java.util.List<Integer> byReference =
        raw.stream()
           .map(Integer::parseInt)
           .collect(java.util.stream.Collectors.toList());
~~~

Both pipelines produce the list `[10, 20, 30]` for the same input. In `Stream<String>.map(...)`, the target type corresponds to `Function<? super String,? extends Integer>`, so the compiler selects the `parseInt(String)` overload and boxes the result.

Key benefits:

1. **Concise and directly expresses intent**: "turn strings into numbers using `Integer.parseInt`."
2. **Reuses named behavior** instead of re-describing the call.
3. **Readable in pipelines** when the method name is clear.
4. **Type-checked at compile time**, just like lambdas.

Do not assume a method reference is **faster** than a lambda or guaranteed to allocate fewer objects. The JVM has multiple optimization strategies, and actual performance must be measured in the specific context. When a lambda adds checks, parameter transformations, logging, or exception handling, writing a lambda can be **clearer and more accurate** than forcing a reduction to `::`.

## 5. Standalone Java 17+ Example: Static References in Practice

Save the entire program below as **`StaticMethodReferenceDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.function.BiFunction;
import java.util.function.BinaryOperator;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.IntBinaryOperator;
import java.util.function.IntUnaryOperator;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class StaticMethodReferenceDemo {

    static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    static String label(int number) {
        return "N=" + number;
    }

    static void printMessage(String message) {
        System.out.println("message=" + message);
    }

    public static void main(String[] args) {
        Function<String, Integer> parse = Integer::parseInt;
        BiFunction<String, Integer, Integer> parseRadix =
                Integer::parseInt;
        Predicate<String> nonBlank =
                StaticMethodReferenceDemo::hasText;
        Function<Integer, String> labeler =
                StaticMethodReferenceDemo::label;
        Consumer<String> printer =
                StaticMethodReferenceDemo::printMessage;

        IntUnaryOperator absolute = Math::abs;
        IntBinaryOperator maximum = Math::max;
        BinaryOperator<Integer> add = Integer::sum;
        Comparator<Integer> ascending = Integer::compare;

        System.out.println("parse=" + parse.apply("42"));
        System.out.println("radix=" + parseRadix.apply("ff", 16));
        System.out.println("nonBlank=" + nonBlank.test(" Java "));
        System.out.println("blank=" + nonBlank.test("   "));
        System.out.println("null=" + nonBlank.test(null));
        System.out.println("label=" + labeler.apply(9));
        System.out.println("abs=" + absolute.applyAsInt(-7));
        System.out.println("max=" + maximum.applyAsInt(8, 11));

        List<String> source = Arrays.asList("10", "20", "-3");
        List<Integer> values = source.stream()
                .map(Integer::parseInt)
                .collect(Collectors.toList());

        System.out.println("values=" + values);
        System.out.println("sum=" +
                values.stream().reduce(0, add));

        List<Integer> sorted = new ArrayList<>(values);
        sorted.sort(ascending);
        System.out.println("sorted=" + sorted);

        printer.accept("OK");

        try {
            parse.apply("not-a-number");
        } catch (NumberFormatException expected) {
            System.out.println("invalid=NumberFormatException");
        }
    }
}
~~~

Using JDK 17+:

~~~bash
javac --release 17 StaticMethodReferenceDemo.java
java StaticMethodReferenceDemo
~~~

**Exact stdout**:

~~~text
parse=42
radix=255
nonBlank=true
blank=false
null=false
label=N=9
abs=7
max=11
values=[10, 20, -3]
sum=27
sorted=[-3, 10, 20]
message=OK
invalid=NumberFormatException
~~~

Explanation:

- `Integer::parseInt` is selected according to two different target types: one `String` input and two `(String, Integer)` inputs.
- `StaticMethodReferenceDemo::hasText` references a custom static method; by checking `value != null` first, `null` does not cause a `NullPointerException` in the predicate.
- `Math::abs` and `Math::max` have multiple primitive overloads; `IntUnaryOperator` and `IntBinaryOperator` disambiguate the `int` versions.
- `values.stream().map(Integer::parseInt)` demonstrates a static method reference as a `String -> Integer` conversion step in a stream.
- `Integer::sum` is used in `reduce(0, add)`; identity `0` fits integer addition in the example.
- `Integer::compare` expresses a `Comparator<Integer>` for ascending numeric sorting, avoiding subtraction `(a, b) -> a - b` which is prone to overflow.
- `printMessage` has a `void` return type, so it fits `Consumer<String>`.
- `Integer.parseInt` throws `NumberFormatException` when the string is not a valid numeric representation; the test catches the **exception type**, rather than matching a version-dependent error message.

**Version boundaries:** the `::` syntax, `java.util.function`, `Stream.map`/`reduce`, and `List.sort` have been supported since Java 8; in this program `String.isBlank()` was added in Java 11, so it runs with `--release 17`. Use a currently supported Java runtime in projects—there is no need to use an outdated Java 8 runtime just to learn a feature introduced in Java 8.

## 6. What the Compiler Checks When Selecting a Static Method

For `ClassName::methodName`, the compiler must find an **applicable static method** for the target interface's function type.

Key factors:

- **SAM parameter count** and target method argument count.
- **Parameter types**, widening/boxing/unboxing conversions, and generic type inference according to Java rules.
- **Return type** compatibility with the SAM in context.
- **Visibility**: the method must be accessible from the call site.
- **Overloads**: a single method name can denote multiple methods; the compiler selects based on target type and overload resolution rules.
- **Checked exceptions** declared by the target method must be compatible with the SAM's `throws` clause.
- **Varargs**: a static method may take variable-arity arguments, though applicability and overload selection still obey Java rules.

An example checked by signature:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

Function<String, Integer> decimal = Integer::parseInt;
BiFunction<String, Integer, Integer> radix = Integer::parseInt;
~~~

Because Java knows the target function type, `Integer::parseInt` is not ambiguous in the two assignments above.

### A Method Reference Differs from "Default" Casting

You cannot expect the compiler to automatically turn any static method into an arbitrary functional interface just because the name fits.

~~~java
// Invalid: parseInt(String) does not return String.
// java.util.function.UnaryOperator<String> wrong = Integer::parseInt;

// Valid: the Integer result is represented by Function<String,Integer>.
java.util.function.Function<String, Integer> right =
        Integer::parseInt;
~~~

Nor does a method reference automatically provide a "way to convert String to int" if the target method signature lacks a compatible conversion. Explain the business logic clearly or write a lambda adapter when parameters must be modified.

## 7. Overloaded Static Methods and Generic Methods

### Overloads: `Math::max` Selected by SAM

`Math.max` has overloads for `int`, `long`, `float`, and `double`. Depending on the target type:

~~~java
java.util.function.IntBinaryOperator intMax = Math::max;
java.util.function.LongBinaryOperator longMax = Math::max;
java.util.function.DoubleBinaryOperator doubleMax = Math::max;

// intMax.applyAsInt(3, 8) == 8
// longMax.applyAsLong(3L, 8L) == 8L
// doubleMax.applyAsDouble(3.0, 8.0) == 8.0
~~~

Do not guess the selected types from the method name; look at the **target functional interface** and the SAM signature.

### Generic Static Methods Also Work

For instance, `java.util.Collections.emptyList()` is a static generic factory:

~~~java
java.util.function.Supplier<java.util.List<String>> empty =
        java.util.Collections::emptyList;

java.util.List<String> result = empty.get();
~~~

The compiler infers the generic argument from the `Supplier<List<String>>` context. The returned list is **empty and unmodifiable** per the factory contract, so do not call `result.add(...)` expecting to add elements.

Another common example:

~~~java
java.util.function.Predicate<String> notNull =
        java.util.Objects::nonNull;

// notNull.test(null) == false
// notNull.test("ok") == true
~~~

`Objects.nonNull(Object)` is a static method taking an object and returning `boolean`; `Predicate<String>` is compatible because `String` is an `Object`.

### Avoiding "Lost" Generic Inference

Using concrete generic targets like `Function<String,Integer>`, `Predicate<String>`, and `Supplier<List<String>>` helps the compiler identify compatible methods and helps readers see the constraints clearly. Avoid using **raw types** like `Function parser` because static type information is lost, warnings may appear, and APIs become less safe.

## 8. Accurately Distinguishing the Four Method Reference Forms

Java has four common syntax groups:

| Form | Example | Mechanism |
| --- | --- | --- |
| **Static reference** | `Integer::parseInt` | Calls a static method of type `Integer` |
| **Bound instance reference** | `System.out::println` | Receiver `System.out` is determined when creating the reference; SAM supplies remaining arguments |
| **Unbound instance reference** | `String::length` | First SAM argument acts as receiver; `length()` is invoked on that receiver |
| **Constructor reference** | `ArrayList<String>::new` | Creates a new object via a compatible constructor |

Comparison example:

~~~java
java.util.function.Function<String, Integer> parse =
        Integer::parseInt; // static: String -> Integer

java.util.function.Consumer<String> print =
        System.out::println; // bound instance: String -> void

java.util.function.ToIntFunction<String> length =
        String::length; // unbound instance: String -> int

java.util.function.Supplier<java.util.ArrayList<String>> factory =
        java.util.ArrayList<String>::new; // constructor: () -> ArrayList
~~~

**Common confusion:** `Integer::parseInt` and `String::length` both use `ClassName::MethodName`, yet **they are not the same kind**. `Integer.parseInt(String)` is `static`, whereas `String.length()` is an **instance method**. With `String::length`, the first parameter of the SAM supplies the `String` receiver on which `length()` is invoked.

Similarly, `System.out::println` is a bound instance reference to a `PrintStream` object, **not** a static reference just because the name `System` appears.

When analyzing `TypeName::methodName`, first **check whether the selected method is `static` or not**; then look at the target type. In cases where a method reference has an overloaded name or both static and instance methods could apply, JLS resolution rules determine the selection; do not classify purely by surface syntax.

## 9. Is It Always Identical to a Lambda? When Should You Keep a Lambda?

The method reference `Integer::parseInt` is clear when the primary purpose is "direct forwarding."

~~~java
java.util.function.Function<String, Integer> convertA =
        Integer::parseInt;

java.util.function.Function<String, Integer> convertB =
        text -> Integer.parseInt(text);
~~~

In this context, both forms provide the same conversion from a valid string to an integer. However, if you need **additional processing** before or after the call, a lambda is usually better:

~~~java
java.util.function.Function<String, Integer> trimAndParse =
        text -> Integer.parseInt(text.strip());
~~~

`Integer::parseInt` is **not** equivalent to `trimAndParse`: for `" 42 "`, `parseInt` directly throws `NumberFormatException`, whereas `strip` then `parseInt` yields `42`. `String.strip()` has existed since Java 11.

Or if errors must be handled per the application's contract:

~~~java
java.util.function.Function<String, java.util.OptionalInt> safeParse =
        text -> {
            if (text == null) {
                return java.util.OptionalInt.empty();
            }
            try {
                return java.util.OptionalInt.of(
                        Integer.parseInt(text));
            } catch (NumberFormatException ex) {
                return java.util.OptionalInt.empty();
            }
        };
~~~

**The `safeParse` snippet above is only an illustration in a scope with appropriate imports**, not a standalone `main` program. It clearly states the business choice: when unparseable, return `OptionalInt.empty()`. `OptionalInt` is Java's primitive-specialized optional; it does not imply that method references handle errors automatically.

Use a method reference when it is **readable, well-typed, performs the right processing, and does not hide an important step**. Do not try to replace a lambda containing conditions, logging, exception catching, or parameter modification with a reference that cannot express that logic.

### Do Not Expect a Method Reference to Be a Singleton Object

Do not rely on two evaluations of the same method reference returning the exact **same object identity** (`==`) or having the same internal class name. The JVM has the right to optimize object creation. Correctness should depend on **SAM behavior**, not on the JVM's internal lambda realization mechanism.

## 10. Checked Exceptions: A Static Method May Not Fit `Function`

A static method reference can only be used when the target method's `throws` clause is compatible with the target functional interface.

For example, `java.nio.file.Files.readString(Path)` is a static method introduced in **Java 11**, returning `String` while potentially throwing checked `IOException`.

~~~java
// Invalid: Function.apply does not declare checked IOException.
// java.util.function.Function<java.nio.file.Path, String> reader =
//         java.nio.file.Files::readString;
~~~

If the contract must allow `IOException`, define an appropriate functional interface:

~~~java
@FunctionalInterface
interface PathTextReader {
    String read(java.nio.file.Path path)
            throws java.io.IOException;
}

PathTextReader reader = java.nio.file.Files::readString;
~~~

The snippet above is **illustrative code to be placed in an appropriate class/method**; do not call `read` directly as the example has no input file yet. On JDK 17+, the signature `readString(Path)` matches `PathTextReader`; on the caller side, `IOException` must be caught or declared when invoking `reader.read(path)`.

Do not wrap every checked exception into a `RuntimeException` merely to make a method reference fit `Function`. Design the exception contract according to API responsibility, considering error-handling paths and debuggability.

## 11. Null, Purity, Thread Safety, and Side Effects

**A method reference does not change the contract of the referenced method.** Calling `Integer.parseInt(null)` or an invalid string still fails according to `parseInt`'s specification. If a static method mutates global state, the reference carries that side-effectful behavior when invoked.

Example:

~~~java
java.util.function.Predicate<Object> notNull =
        java.util.Objects::nonNull;

java.util.function.Function<String, Integer> parser =
        Integer::parseInt;

boolean a = notNull.test(null); // false
int b = parser.apply("10");      // 10
~~~

`Objects::nonNull` often fits `stream().filter(Objects::nonNull)` because the intent to filter out nulls is immediately recognizable. However, you should only filter nulls when it **matches business requirements**: silently dropping records with missing data can be a bug in systems that need to report invalid data.

Likewise, a method reference to a static method using a cache or mutable static field is **not automatically thread-safe**. If executed in a `parallelStream` or executor, the called function itself must satisfy non-interfering/stateless requirements or proper synchronization. The `::` syntax provides no automatic synchronization mechanism.

## 12. Common Mistakes and How to Fix Them

1. **Forgetting the target type:** `var parser = Integer::parseInt;` is invalid, because the compiler cannot infer a functional interface from a method reference. Write `Function<String,Integer> parser = Integer::parseInt;`.
2. **Calling instead of referencing:** `Integer.parseInt("3")` produces an `int`, not a `Function`; use `Integer::parseInt`.
3. **Miscounting parameters:** `Integer::sum` has two parameters and cannot be assigned to a single-parameter `UnaryOperator<Integer>`; use `BinaryOperator<Integer>` or `IntBinaryOperator`.
4. **Confusing static with instance:** `String::length` is an unbound instance method reference, not static.
5. **Incompatible return type:** `UnaryOperator<String> wrong = Integer::parseInt;` has the wrong return type; choose `Function<String,Integer>`.
6. **Misunderstanding overloads:** `Math::max` has multiple overloads; the target type `IntBinaryOperator` selects the `int` version.
7. **Using a method reference when extra processing is needed:** `Integer::parseInt` does not strip whitespace, validate values, or catch errors on its own.
8. **Ignoring checked exceptions:** `Files::readString` is incompatible with `Function<Path,String>` because of `IOException`; use an interface with `throws IOException` or handle it explicitly.
9. **Assuming performance beats lambdas:** there is no general guarantee regarding speed/allocation; benchmark when it genuinely matters.
10. **Assuming `null` safety:** behavior depends on the target method; `Objects.nonNull` has a different contract from `Integer.parseInt`.
11. **Using primitive wrappers heavily on hot paths:** consider `ToIntFunction<String>` or `IntBinaryOperator` to avoid boxing in high-volume processing.
12. **Forgetting the JDK baseline:** `String.isBlank()`, `String.strip()`, and `Files.readString(Path)` exist since Java 11; static method reference syntax itself has existed since Java 8.
13. **Inventing non-existent API assumptions:** do not infer from `::` syntax that every called method is static; read the Javadoc or method definition.
14. **Wrong access scope:** referencing a `private static` method from a class outside the permitted scope causes a compile-time error.
15. **Assuming the reference executes immediately:** the call occurs when the SAM is executed; this matters for side effects and runtime errors.

## 13. Practice Exercises

**Exercise 1 — Identification.** Identify which of the following four expressions is a static method reference, bound/unbound instance reference, or constructor reference: `Integer::parseInt`, `System.out::println`, `String::length`, `ArrayList<String>::new`.

**Exercise 2 — Target typing.** Declare two variables accepting `Integer::parseInt`:
- `Function<String,Integer>`, parsing decimal numbers.
- `BiFunction<String,Integer,Integer>`, parsing by radix.

Verify that `"100"` with radix `2` yields `4`.

**Exercise 3 — Stream.** Convert the list `["5","7","-2"]` into `List<Integer>` using `map(Integer::parseInt)`, then sum them with `reduce(0,Integer::sum)`. The expected result is `10`.

**Exercise 4 — Overloads.** Write `IntBinaryOperator max = Math::max` and `DoubleBinaryOperator maxDouble = Math::max`. Explain the role of the SAM and why the two variables have different types.

**Exercise 5 — Refactoring lambdas.** Replace `x -> Objects.nonNull(x)` with an equivalent reference. Then explain why the lambda `s -> Integer.parseInt(s.strip())` **cannot** be replaced directly with `Integer::parseInt` without changing behavior.

**Exercise 6 — Checked exceptions.** Why is `Function<Path,String> f = Files::readString` invalid on JDK 17? Define a functional interface with `throws IOException` to use this reference.

**Exercise 7 — Error checking.** Given `Function<String,Integer> parse = Integer::parseInt`, predict `parse.apply("xyz")` and `parse.apply(" 7 ")`. Write a test catching `NumberFormatException` if the application contract disallows invalid values.

**Exercise 8 — Custom static method.** Write `static boolean positive(int x)`; assign `IntPredicate positive = YourClass::positive`, test with `-1`, `0`, `1`, and explain how the compiler binds the SAM to the target method.

## Summary

- **A static method reference has the form `TypeName::staticMethodName`**. It references existing behavior for execution via a functional interface rather than invoking the method at declaration time.
- **Target typing** determines the expected signature; the compiler resolves overloads and checks return types, conversions, visibility, and exceptions.
- **`Integer::parseInt`, `Integer::sum`, `Math::max`, and `Objects::nonNull`** are practical examples still applicable in modern Java.
- **A method reference does not imply extra processing**. When validation, normalization, logging, argument transformation, or error catching is needed, a lambda is usually more suitable.
- **The same `Type::method` syntax does not imply the same kind**: `String::length` is an unbound instance reference, whereas `Integer::parseInt` is a static reference.
- **The compiler checks signatures, not full business semantics or thread safety** of the referenced method.
- **Pay attention to JDK levels**: method references are from Java 8, while specific APIs like `String.strip` or `Files.readString` require Java 11+.

## Official Documentation

1. Java Language Specification, §15.13 Method Reference Expressions: https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.13
2. Java Language Specification, §15.27 Lambda Expressions: https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.27
3. Java SE 17 API `Integer.parseInt`, `sum`, `compare`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Integer.html
4. Java SE 17 API `Math`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html
5. Java SE 17 API `Objects.nonNull`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Objects.html
6. Java SE 17 API `Function`, `BiFunction`, `ToIntFunction`, and standard functional interfaces: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/package-summary.html
7. Java SE 17 API `Files.readString`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html

The core APIs and rules above remain valid in modern Java. When building applications, consult the Javadoc and Java Language Specification of your target JDK to verify `@since`, exception specifications, and new changes; do not rely on outdated sources in place of current API contracts.