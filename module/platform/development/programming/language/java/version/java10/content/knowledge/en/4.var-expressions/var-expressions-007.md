# Providing an Explicit Target Type for Functional Expressions in Java

## 1. Problem: A Functional Expression Needs to Know What Type It Will Become

In modern Java, **lambda expressions** (e.g., `text -> text.isBlank()`) and **method references** (e.g., `String::length`) let you pass behavior just like passing a value. However, the lambda/method reference syntax itself **does not establish a standalone type**: the compiler needs to know the **target type** from context.

A typical suitable target type is a **functional interface**, i.e., an interface with a single abstract method according to Java's rules. For instance, `Predicate<String>` has the functional method `boolean test(String value)`, and `Function<String, Integer>` has `Integer apply(String value)`.

This lesson belongs in the **`var` and expressions** section of Java 10 because of a critical limitation: `var` infers a local variable's type from an **initializer expression that can determine a type**, whereas a standalone lambda or method reference needs a target type before the compiler can finish checking it. Therefore:

~~~java
// INVALID: these snippets only demonstrate compile errors.
var isLong = text -> text.length() >= 4;
var length = String::length;
~~~

Even when explicitly writing the parameter type inside the lambda, `var` still cannot invent a functional interface to assign to:

~~~java
// INVALID: knowing the type of text does not mean knowing the target interface type.
var isLong = (String text) -> text.length() >= 4;
~~~

The recommended approach is to **declare the functional interface in the exact position that supplies a target type**:

~~~java
// VALID: local variable declarations, placed inside a method body.
java.util.function.Predicate<String> isLong =
        text -> text.length() >= 4;

java.util.function.Function<String, Integer> length =
        String::length;
~~~

Now `text` has type `String` per `Predicate<String>`; `String::length` matches a function taking `String` and returning `Integer` (the `int` result is boxed into `Integer`). Once you have the functional interface object, you can call `isLong.test("Java")` or `length.apply("Java")`.

**Distinguish carefully:** `var` is for **local-variable type inference** (Java 10+), while lambdas and method references have existed since Java 8 and remain supported. Since Java 11, `var` is also allowed in **lambda parameter lists**, yet that feature does not remove the target-type requirement.

## 2. What Is a Target Type and How Is It Formed?

A lambda is a **poly expression**: its type depends on context. For example, the same form `value -> value.isEmpty()` can appear in many APIs accepting different functional interfaces; the context determines the type of `value` and the contract the lambda must satisfy.

~~~java
// Two illustrative local variable declarations, placed inside a method body.
java.util.function.Predicate<String> check =
        value -> value.isEmpty();

java.util.function.Function<String, Boolean> checkAsFunction =
        value -> value.isEmpty();
~~~

Both expressions have the same body yet **different target types**. `check.test("x")` returns `false`, while `checkAsFunction.apply("x")` returns `Boolean.FALSE`. They do not automatically convert into the same type: the declaration context decides which interface the compiler builds.

The compiler verifies compatibility based on:

1. **Parameter count and types** in the functional interface's abstract method.
2. **Whether the expression or `return` statement type** in the lambda body matches the abstract method's return type; for `void`-returning interfaces, *void-compatible lambda body* rules apply.
3. **Method reference resolution**: which overload, whether it is a `static` or instance method, and which input/output types match the functional interface.
4. **Checked exceptions** if the lambda or method reference calls a method with `throws`. Not every behavior with matching parameter/return types is valid for every interface.

A functional interface does not have to belong to `java.util.function`. You can define your own:

~~~java
@FunctionalInterface
interface NameRule {
    boolean accepts(String name);
}
~~~

This is an **illustrative interface declaration**, which can be placed at file level or inside a class; it has exactly one abstract method. `@FunctionalInterface` helps the compiler check design intent, though the annotation itself creates no new inference rules.

~~~java
// Placed inside a method that can see the NameRule interface.
NameRule isJava = name -> name.startsWith("Java");
boolean matched = isJava.accepts("Java 10");
~~~

Here the target type `NameRule` provides the functional method name and parameter/return types. For `matched`, the value is `true`.

**You cannot replace the target type with `Object`:** `Object lambda = s -> s.length();` is invalid because `Object` is not a functional interface. "Every interface is an Object" does not mean the compiler knows which abstract method to implement.

## 3. Approach 1 — Declare the Functional Interface Explicitly on the Receiving Variable

This is the clearest approach when you want to store a lambda or method reference for repeated use:

~~~java
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Supplier;
import java.util.function.UnaryOperator;

// The following declarations belong inside a method body.
Predicate<String> nonBlank = text -> !text.isBlank();
Function<String, Integer> length = String::length;
Supplier<String> greeting = () -> "Xin chào";
UnaryOperator<String> trim = String::trim;
~~~

**Target type explanation:**

| Target type | Functional method | Meaning |
| --- | --- | --- |
| `Predicate<T>` | `boolean test(T value)` | Tests a condition, returns `boolean` |
| `Function<T, R>` | `R apply(T value)` | Transforms `T` into `R` |
| `Supplier<T>` | `T get()` | Creates/provides a value, no parameters |
| `Consumer<T>` | `void accept(T value)` | Consumes data, no return value required |
| `UnaryOperator<T>` | `T apply(T value)` | Special case of `Function<T, T>` |
| `BiFunction<T, U, R>` | `R apply(T first, U second)` | Takes two values, returns a result |
| `ToIntFunction<T>` | `int applyAsInt(T value)` | Takes `T`, returns primitive `int` |
| `Runnable` | `void run()` | Zero-argument action with no return value |

When choosing an interface, prefer the **semantically right contract**: if you only need a true/false check, `Predicate<String>` usually expresses intent more clearly than `Function<String, Boolean>`. If you need to take a string and return a primitive length, `ToIntFunction<String>` avoids the boxing that `Function<String, Integer>` may have to perform.

All of the following calls are valid:

~~~java
// Illustrative snippet continuing from the declared variables above.
boolean ok = nonBlank.test("Java");        // true
int count = length.apply("Java");          // 4 (Integer unboxing)
String message = greeting.get();           // "Xin chào"
String cleaned = trim.apply(" Java ");    // "Java"
~~~

**Important to understand:** a target type describes the **signature**, not every property of the computation. A `Function<String, Integer>` could count characters or find an index; variable names and API documentation are still needed to tell readers the actual behavior.

## 4. Approach 2 — Let a Method Parameter or API Supply the Target Type

You do not always need an intermediate variable. A method accepting a functional interface supplies the target type to the lambda right at the call site.

~~~java
import java.util.function.Predicate;

// The following two methods are parts of the same class.
static boolean matches(String input, Predicate<String> condition) {
    return condition.test(input);
}

static void demo() {
    boolean result = matches("Java", text -> text.startsWith("J"));
    System.out.println(result); // true
}
~~~

**Mechanism:**
- The compiler knows the second parameter of `matches` has type `Predicate<String>`.
- Therefore `text` in the lambda has type `String`, and the body `text.startsWith("J")` returns `boolean` as required.
- `matches(...)` returns `boolean` as declared by the method; there is no need to write `var` for the lambda.

Modern APIs such as `Stream.filter`, `Stream.map`, `List.removeIf`, and `Optional.map` also supply target types to lambdas/method references through their parameter signatures:

~~~java
import java.util.List;

// Snippet placed inside a method, Java 17+.
var names = List.of("Java", "Kotlin", "JS");
var filtered = names.stream()
        .filter(name -> name.startsWith("J"))
        .toList();
System.out.println(filtered); // [Java, JS]
~~~

Here `var names` and `var filtered` **are both valid**: the corresponding initializers `List.of(...)` and the `toList()` call already have result types. `filter`'s lambda receives target type `Predicate<? super String>` via the `Stream<String>` API.

**Distinguish clearly:** compiler type inference inside an API call and compiler type inference for a `var` variable are two steps with different contexts. The fact that `var filtered = ...` is valid does not make `var filter = name -> ...` valid.

## 5. Approach 3 — Use an Explicit Method Return Type

When your API returns behavior, declare a functional interface as the return type. That gives a lambda or method reference inside a `return` statement a clear target type:

~~~java
import java.util.function.UnaryOperator;

// Illustrative method, placed inside a class.
public static UnaryOperator<String> createNormalizer() {
    return String::trim;
}
~~~

The call `createNormalizer()` already has return type `UnaryOperator<String>`. Therefore:

~~~java
// Snippet placed inside a method.
var normalizer = createNormalizer();         // VALID
var output = normalizer.apply("  Java  ");   // "Java"
~~~

`var normalizer` is valid **because the initializer expression is a method call with a declared return type**, not a standalone method reference.

Similarly, with a method returning `Predicate<String>`:

~~~java
// Illustrative method, placed inside a class.
public static java.util.function.Predicate<String> nonEmptyRule() {
    return text -> !text.isEmpty();
}
~~~

This approach is especially useful when multiple places need the same rule and you want callers to rely on the interface contract rather than needing to know the lambda's internal body.

## 6. Approach 4 — Cast to a Functional Interface at the Expression

When you must keep `var` on the left-hand side, you can supply a target type via an **explicit cast**:

~~~java
// Valid local variable declarations on Java 17+.
var isLong = (java.util.function.Predicate<String>)
        (text -> text.length() >= 4);

var length = (java.util.function.ToIntFunction<String>)
        String::length;
~~~

The inferred type of `isLong` is `Predicate<String>`; the type of `length` is `ToIntFunction<String>`. The cast creates a **type-checking context** for the lambda/method reference, so the compiler knows which signature to match before inferring the type of `var`.

**Design note:** in new code, writing `Predicate<String> isLong = ...` directly is usually easier to read. Casting is useful when dealing with complex expressions, disambiguating overloads, or keeping `var` syntax for a specific reason; do not overuse it to obscure types.

A cast **does not** turn an arbitrary lambda into any kind of object or fix a lambda with an incompatible signature. For instance, `(Runnable) () -> 42` is invalid because `Runnable.run()` returns `void`, whereas the body `() -> 42` is a value-returning expression and not a *statement expression* suitable for a `void`-returning lambda. The compiler still checks the full functional interface contract.

## 7. Method References Also Require a Target Type

A method reference can be more concise than a lambda when behavior merely forwards to an existing method/constructor. Yet the target type is precisely what lets the compiler determine the **invocation context**.

| Reference kind | Example with target type | Meaning |
| --- | --- | --- |
| `static` method | `Function<String, Integer> parse = Integer::parseInt;` | `s -> Integer.parseInt(s)`; `int` result is boxed |
| Unbound instance method (no receiver attached) | `Function<String, String> trim = String::trim;` | `s -> s.trim()` |
| Bound instance method (receiver attached) | `Supplier<String> text = " Java "::trim;` | `() -> " Java ".trim()` |
| Constructor | `Supplier<StringBuilder> newBuilder = StringBuilder::new;` | `() -> new StringBuilder()` |

In particular, `String::length` contains no specific `String` object. With `ToIntFunction<String>`, the receiver object becomes the **first parameter**; whereas `"Java"::length` pre-binds a receiver and matches a zero-parameter target type such as `IntSupplier`.

Example:

~~~java
// Illustrative snippet inside a method.
java.util.function.ToIntFunction<String> unbound = String::length;
java.util.function.IntSupplier bound = "Java"::length;
System.out.println(unbound.applyAsInt("Hello")); // 5
System.out.println(bound.getAsInt());             // 4
~~~

Conversely, `var reference = String::length;` remains **invalid**, because there is no functional interface to specify which signature the method reference is used with. The mere fact that a method exists and has a return type is insufficient to determine the type of the **behavior object**.

## 8. Java 11+ Allows `var` on Lambda Parameters, Yet Still Requires a Target Type

One common source of misunderstanding is this syntax:

~~~java
// VALID since Java 11, because Predicate<String> provides the target type.
java.util.function.Predicate<String> blank =
        (var text) -> text.isBlank();
~~~

Here `var text` is a **parameter declaration inside the lambda**. The type of `text` still comes from the `Predicate<String>` functional interface. This syntax is **unrelated** to using `var` as a regular method parameter type (which remains disallowed), and it does not let you assign a standalone lambda directly to a `var` variable.

~~~java
// INVALID — var on both sides still lacks a target type.
var blank = (var text) -> text.isBlank();
~~~

When there are multiple parameters, declaration syntax must be consistent within a single lambda:

~~~java
// VALID since Java 11:
java.util.function.BiFunction<String, String, String> join =
        (var a, var b) -> a + b;

// INVALID — mixing var parameters with implicitly inferred non-var parameters:
java.util.function.BiFunction<String, String, String> bad =
        (var a, b) -> a + b;
~~~

In this example snippet, the `bad` line **demonstrates a compile error**. Do not include that line in a runnable program. Writing `(a, b) -> a + b`, `(String a, String b) -> a + b`, or `(var a, var b) -> a + b` can all be valid in a suitable target-type context on Java 17+.

## 9. Complete Program Running on Java 17+

The following program compares four ways to provide a target type: functional interface variable declaration, method parameter, method return type, and cast. It uses only APIs/syntax still applicable on modern JDKs.

Save the file with the exact name **`FunctionalTargetDemo.java`**:

~~~java
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Supplier;
import java.util.function.ToIntFunction;
import java.util.function.UnaryOperator;

public class FunctionalTargetDemo {

    public static boolean matches(String input, Predicate<String> rule) {
        return rule.test(input);
    }

    public static UnaryOperator<String> normalizer() {
        return String::trim;
    }

    public static void main(String[] args) {
        Predicate<String> startsWithJ =
                text -> text.startsWith("J");

        Function<String, Integer> length =
                String::length;

        Supplier<String> title =
                () -> "Java 10";

        UnaryOperator<String> trim = normalizer();

        var hasFourChars = (Predicate<String>)
                (text -> text.length() >= 4);

        var countChars = (ToIntFunction<String>)
                String::length;

        var value = trim.apply(" Java ");

        System.out.println(value);
        System.out.println(startsWithJ.test(value));
        System.out.println(length.apply(value));
        System.out.println(matches(value, s -> s.contains("av")));
        System.out.println(hasFourChars.test(value));
        System.out.println(countChars.applyAsInt(value));
        System.out.println(title.get());
    }
}
~~~

Compile and run using a JDK supporting Java 17:

~~~bash
javac --release 17 FunctionalTargetDemo.java
java FunctionalTargetDemo
~~~

**Exact stdout:**

~~~text
Java
true
4
true
true
4
Java 10
~~~

Output explanation:

1. `normalizer()` declares type `UnaryOperator<String>` for `String::trim`. The variable `var trim = normalizer()` is valid, and `trim.apply(" Java ")` returns `"Java"`.
2. `startsWithJ` has target type `Predicate<String>`, so `text` in the lambda is `String`; testing with `"Java"` gives `true`.
3. `length` has type `Function<String, Integer>`, so `String::length` returns `4` boxed to `Integer`, and `println` prints `4`.
4. `matches(value, s -> s.contains("av"))` gives the lambda target type `Predicate<String>` from the second parameter; `"Java".contains("av")` returns `true`.
5. The `(Predicate<String>)` cast lets `var hasFourChars` infer the proper type; `"Java"` has four characters, returning `true`.
6. The `(ToIntFunction<String>)` cast lets `var countChars` accept the method reference, and `applyAsInt("Java")` returns primitive `4`.
7. `title` has target type `Supplier<String>`, so the zero-arg lambda `() -> "Java 10"` is valid; `title.get()` prints `Java 10`.

**Self-test:** try removing `Predicate<String>` on the `startsWithJ` line and replacing it with `var`; the compiler will report that it cannot infer the lambda's type. To fix it, restore `Predicate<String>` or switch to an explicit functional interface cast like `hasFourChars`. Do not alter the main program permanently when testing this compile-error example.

## 10. When Multiple Overloads Accept Functional Expressions

A call with multiple overloads accepting different functional interfaces can become **ambiguous** if the same lambda matches both. In that case, introducing a **variable with an explicit target type** or casting the lambda helps select the intended overload.

Structural illustration—the methods belong inside the same class:

~~~java
@FunctionalInterface
interface RuleA {
    boolean check(String value);
}

@FunctionalInterface
interface RuleB {
    boolean check(String value);
}

static void inspect(RuleA rule) {
    // Handle A
}

static void inspect(RuleB rule) {
    // Handle B
}

static void example() {
    // INVALID: this lambda matches both RuleA and RuleB.
    // inspect(text -> text.isEmpty());

    // VALID: explicit target type selects the RuleA overload.
    RuleA rule = text -> text.isEmpty();
    inspect(rule);

    // VALID: cast selects the RuleB overload.
    inspect((RuleB) (text -> text.isEmpty()));
}
~~~

This is a **code snippet illustrating class members**, not a standalone `main` program; the ambiguous call is commented out so it does not break compilation of the rest.

**Important:** sometimes the compiler has rules to pick a specific overload by "more specific method" or lambda return expression; not every call involving lambdas and overloads is ambiguous. When seeing `reference to ... is ambiguous`, examine the actual overload signatures and clarify the target type instead of casting blindly.

## 11. Common Mistakes

| Incorrect code or misconception | Why it is a problem | Correct approach |
| --- | --- | --- |
| `var f = x -> x.isBlank();` | Lambda needs a target type; `var` does not infer a functional interface. | `Predicate<String> f = x -> x.isBlank();` |
| `var f = String::trim;` | Method reference has no standalone type. | `UnaryOperator<String> f = String::trim;` |
| `Object f = x -> x.isBlank();` | `Object` is not a functional interface. | Choose `Predicate<String>`, `Function<..., ...>`, or a custom interface. |
| `var f = (String x) -> x.isBlank();` | Declaring the lambda parameter type does not specify which interface to implement. | Declare the target type on the variable or use a cast. |
| `var f = (var x) -> x.isBlank();` | `var` in lambda parameters (Java 11+) also needs a target type. | `Predicate<String> f = (var x) -> x.isBlank();` |
| Seeing `var f = someFactory();` compile and concluding `var f = () -> ...` also works | `someFactory()` is a call that already has a result type; a standalone lambda does not. | Distinguish typed initializer expressions from direct lambdas/method references. |
| Picking `Function<String, Object>` just to make code "work" | Weakens return type information and can hide the real contract. | Pick an interface and generics expressing the actual expected result. |
| Trying to make an arbitrary functional interface with multiple abstract methods | Lambdas are only compatible with functional interfaces per Java rules. | Split responsibilities or declare exactly one abstract method. |

Another issue is checked exceptions: for example, a lambda calling an API that throws `IOException` cannot simply be assigned to `Function<T,R>` if the lambda body lets that checked exception escape while `apply` declares no `throws`. Handle the exception properly or use an interface with a matching `throws` contract.

Do not confuse a lambda with **executing the lambda**. Assigning `Predicate<String> rule = s -> s.isBlank();` creates a behavior object; only when `rule.test(...)` is called does the lambda body execute.

## 12. Development Checklist

1. **Inspect the expression:** is the right-hand side directly a `->` lambda or `::` method reference? If so, find a target type.
2. **Choose the right functional interface contract:** `Predicate` for conditions, `Function` for transformations, `Supplier` for value sources, `Consumer` for void actions, or a custom interface when business logic needs a clear name.
3. **Supply the target type where it reads best:** prefer explicit types on variables; method parameter types, method return types, or casts can be used in specific cases.
4. **Use `var` only when the initializer expression already has an appropriate type:** e.g., a method call returning `Predicate<String>`, the result of `Function.apply(...)`, or an expression cast to a functional interface.
5. **Check Java versions:** local-variable `var` inference since Java 10; `var` in **lambda parameters** since Java 11; the code above targets Java 17+ and relies on no deprecated APIs.
6. **Verify at compile time:** compile with the project's toolchain and `--release` matching the target runtime; check errors carefully when changing target types, overloads, or generics.
7. **Review API clarity:** use descriptive variable/method names to avoid overusing casts or `var` in ways that obscure functionality.

### Self-Assessment

**Question 1.** Is `var test = s -> s.length() > 2;` valid?

No. The compiler does not know the target functional interface. `Predicate<String> test = s -> s.length() > 2;` is valid.

**Question 2.** Is `var test = (Predicate<String>) (s -> s.length() > 2);` valid?

Yes, when `java.util.function.Predicate` is imported. The cast provides the target type; `test` is inferred as `Predicate<String>`. However, declaring the variable type directly is usually easier to read.

**Question 3.** Is `var test = ruleFactory();` valid if `ruleFactory()` returns `Predicate<String>`?

Yes. The initializer expression's type is established via the method's declared return type.

**Question 4.** Is `Predicate<String> test = (var s) -> s.isBlank();` valid on Java 17?

Yes. `var` syntax in lambda parameters has existed since Java 11, while the target type is still supplied by `Predicate<String>`.

**Question 5.** Why is `ToIntFunction<String> fn = String::length;` valid whereas `var fn = String::length;` is not?

The first case specifies a function taking `String` and returning `int`. The second case does not specify which functional interface the method reference should implement.

## 13. Official Documentation Still Applicable Today

- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): scope of type inference with `var` since Java 10 and inference from initializers.
- [OpenJDK — Local Variable Type Inference FAQ](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-faq.md): explains why lambdas/method references cannot directly initialize `var` without a target type.
- [Dev.java — Writing Your First Lambda Expression](https://dev.java/learn/lambdas/first-lambdas/): introduces functional interfaces and how target types are determined.
- [Dev.java — Type Inference](https://dev.java/learn/generics/type-inference/): target typing of lambdas in variable declarations, method calls, and other contexts.
- [Dev.java — Writing Lambda Expressions as Method References](https://dev.java/learn/language/fp/lambdas/method-references/): explains forms of method references with target types.
- [OpenJDK JEP 323 — Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323): distinguishes `var` syntax on lambda parameters since Java 11.
- [Java Language Specification, Java SE 17 — Chapter 15: Expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html): language rules for lambdas, method references, and poly expressions.

**Key takeaway:** if initializing a variable directly with a lambda or method reference, supply a **concrete target functional interface**. When the expression already has a type from a method call or a functional interface cast, `var` can infer the local variable's type normally. This rule remains true on modern JDKs.
