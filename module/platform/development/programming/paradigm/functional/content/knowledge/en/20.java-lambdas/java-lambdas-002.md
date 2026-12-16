# Target Typing: How the Target Type Determines the Meaning of a Lambda

In Java, the expression `(x) -> x + 1` looks like a function that could be assigned to any variable. Yet the compiler cannot determine what type `x` has, what addition means, or which method this expression implements without knowing the **target type**.

For example, the exact same syntax `s -> s.trim()` can be used to create a **value-returning** string transformation or a **non-value-returning** action. The difference does not come from the parameter name `s`; it comes from the **functional interface** Java expects at the site where the lambda is used.

This lesson belongs to the **Lambdas in Java** chapter of the **FUNCTIONAL_PROGRAMMING** module. It helps you understand lambdas at the language-model level, connecting them to higher-order functions, composition, immutable data, and reasoning about side effects. The core idea is: **a lambda in Java is a context-dependent expression, not an independent function type**. Mastering this principle helps you read compiler errors, design APIs, and use `Stream`, `Optional`, and `CompletableFuture` properly.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Explain **target typing** and why a Java lambda requires a **functional interface** as its target type.
2. Recognize a **SAM** (*single abstract method*) and determine the parameter types and return type the compiler uses to check a lambda.
3. Analyze lambdas in various contexts: variable assignment, method arguments, `return`, casts, conditional expressions, and array initializers.
4. Explain why `var f = x -> x + 1` and `Object f = () -> 1` fail to compile.
5. Distinguish a **value-returning** lambda from a lambda used in a **`void`-returning** position, especially when the body is a *statement expression*.
6. Identify **ambiguous overload** errors and resolve them with clearer method names, typed variables, or explicit casts.
7. Understand the interaction between target types, generic type inference, method references, checked exceptions, and captured variables.
8. Apply this knowledge to `Predicate`, `Function`, `Consumer`, `Supplier`, `Comparator`, and real-world Java pipelines.

## 2. How Do Java Lambdas Differ from "Functions with Their Own Type"?

Consider three assignments:

```java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

class Example {
    static void demo() {
        IntUnaryOperator increment = x -> x + 1;
        Function<Integer, Integer> incrementBoxed = x -> x + 1;

        System.out.println(increment.applyAsInt(4)); // 5
        System.out.println(incrementBoxed.apply(4)); // 5
    }
}
```

The two lambdas have identical syntax, yet **different target types**:

- `IntUnaryOperator` has the abstract method `int applyAsInt(int operand)`.
- `Function<Integer,Integer>` has the abstract method `Integer apply(Integer value)`.

For `IntUnaryOperator`, `x` is treated as `int` and the result is `int`. For `Function<Integer,Integer>`, `x` is treated as `Integer`; the `+` operator may unbox it, and the result is boxed back to `Integer`. In this small example, the numeric outputs are identical, but the API-level types and boxing characteristics differ.

This leads to the rule:

> **A lambda does not carry an independent `(A) -> B` type as in many other functional languages.** Java type-checks a lambda against a compatible target type, which is a functional interface.

### A Lambda Is a *Poly Expression*

In Java's language model, a lambda is a **poly expression**: an expression whose type and validity are determined by its **target type context**, rather than a single standalone type fixed prior to all contexts.

```java
// Valid: target type is Runnable.
Runnable job = () -> System.out.println("Running");

// Valid: target type is Supplier<String>.
java.util.function.Supplier<String> name = () -> "Java";

// Invalid: missing functional-interface target.
// var missing = () -> "Java";

// Invalid: Object is not a functional interface.
// Object anything = () -> "Java";
```

`Object` can hold a **reference to an already-created lambda object**; however, it cannot serve as the direct target type of a lambda:

```java
Runnable task = () -> System.out.println("OK");
Object object = task; // Valid: converts an existing reference.

// Valid: cast the lambda to a functional interface first.
Object alsoObject = (Runnable) () -> System.out.println("OK");
```

Why does this distinction matter? Java needs to know **which functional method** the lambda must implement, what parameter types it takes, and what result type it returns. Plain `Object` does not provide that information.

## 3. Functional Interfaces and SAM: Where a Lambda Gets Its Contract

A **functional interface** is an interface with **one functional abstract method** (*single abstract method*, SAM), after applying language rules for equivalent methods, inheritance, and `Object` methods. The interface can still contain `default` or `static` methods.

```java
@FunctionalInterface
interface TextTransformer {
    String transform(String text);

    default String transformTrimmed(String text) {
        return transform(text.trim());
    }

    static TextTransformer identity() {
        return text -> text;
    }
}
```

`TextTransformer` has exactly one **functional abstract contract**:

```java
String transform(String text);
```

Therefore, you can create an instance of the interface using a lambda:

```java
TextTransformer emphasize = text -> text.toUpperCase();

System.out.println(emphasize.transform("java"));          // JAVA
System.out.println(emphasize.transformTrimmed(" java ")); // JAVA
```

### Role of `@FunctionalInterface`

The `@FunctionalInterface` annotation asks the compiler to verify that the interface satisfies functional interface rules. It is **not required** for an interface to work with lambdas, but you should add it when the interface is designed to accept lambdas.

Invalid example:

```java
// @FunctionalInterface  // Enabling this annotation causes a compile error.
interface NotFunctional {
    String read();
    void write(String value);
}
```

Two distinct abstract methods mean `NotFunctional` lacks a single SAM. A lambda cannot decide on its own which method to implement.

### "One Abstract Method" Does Not Mean Only One Method

An interface can have `default` and `static` methods; they do not add another SAM. Methods matching public methods of `Object` also have special rules when determining functional interfaces. In practice, the quickest check for a typical interface is to **identify its single functional abstract method and its signature**.

## 4. What Information Does the Target Type Provide?

Suppose you have:

```java
@FunctionalInterface
interface ScoreRule {
    int compute(String text);
}
```

When assigning:

```java
ScoreRule rule = text -> text.length() * 10;
```

Java determines:

1. **Parameter count:** `ScoreRule.compute` has one parameter.
2. **Parameter type:** `text` is inferred as `String`.
3. **Expected result type:** the lambda body must produce a result compatible with `int`.
4. **Allowed exceptions:** checked exceptions from the lambda body must be compatible with the SAM's `throws` declaration.
5. **Target object type:** the resulting value implements the `ScoreRule` interface.

If you change the target type:

```java
java.util.function.Function<String, Integer> f =
    text -> text.length() * 10;
```

the domain idea is similar, but the functional method has parameter type `String` and return type `Integer`. Boxing differences may arise.

### What Happens When Parameters Are Explicitly Typed?

```java
java.util.function.Function<String, Integer> length =
    (String text) -> text.length();
```

Declaring `String` in the lambda lets the reader see the parameter type, yet Java still needs the **target type** to identify the functional method and verify the rest of the contract.

If the declared type does not match:

```java
// Error: lambda parameter type is incompatible with Function<String, Integer>.
// java.util.function.Function<String, Integer> broken =
//     (Integer text) -> text + 1;
```

Explicit types do not allow arbitrarily altering the SAM. They only make the parameter declaration more explicit and must be compatible with the type required by the interface.

## 5. Contexts That Provide a Target Type

Variable assignments are not the only places with target typing. Java can obtain a target type from several syntactic positions.

### 5.1. Assigning to a Variable or Field

```java
import java.util.function.Predicate;
import java.util.function.Supplier;

class AssignmentExamples {
    private final Runnable refresh = () -> System.out.println("Refresh");

    void demo() {
        Predicate<String> nonEmpty = s -> !s.isEmpty();
        Supplier<Integer> answer = () -> 42;

        System.out.println(nonEmpty.test("hi")); // true
        System.out.println(answer.get());        // 42
    }
}
```

The left-hand types respectively determine: no parameters / returns `void`, one `String` / returns `boolean`, and no parameters / returns `Integer`.

### 5.2. Passing a Lambda as a Method Argument

```java
import java.util.function.Predicate;

class MethodArgumentExample {
    static boolean passes(String value, Predicate<String> condition) {
        return condition.test(value);
    }

    public static void main(String[] args) {
        boolean accepted = passes("Java", text -> text.length() >= 4);
        System.out.println(accepted); // true
    }
}
```

The second parameter of `passes` requires `Predicate<String>`. Thus `text` in the lambda is inferred as `String`, and the expression must return a boolean compatible with `Predicate.test`.

This is the foundation of **higher-order functions** in Java: methods accepting behavior via a functional interface.

### 5.3. Lambda in a `return` Statement

```java
import java.util.function.IntUnaryOperator;

class ReturnExample {
    static IntUnaryOperator plus(int amount) {
        return value -> value + amount;
    }

    public static void main(String[] args) {
        IntUnaryOperator addFive = plus(5);
        System.out.println(addFive.applyAsInt(10)); // 15
    }
}
```

The signature of `plus` states that the return type is `IntUnaryOperator`. Hence the lambda in `return` has target type `IntUnaryOperator`, `value` is `int`, and the result must be `int`.

### 5.4. Casts

```java
Runnable task = (Runnable) () -> System.out.println("Running");
java.util.function.Supplier<String> text =
    (java.util.function.Supplier<String>) () -> "hello";
```

An explicit cast supplies a target type when disambiguation is needed. However, you should not scatter casts everywhere just to mask an unclear API design.

### 5.5. Targeted Conditional Expressions

```java
boolean detailed = true;

Runnable printer = detailed
    ? () -> System.out.println("Full version")
    : () -> System.out.println("Short version");

printer.run(); // "Full version"
```

Here `Runnable` is the target type for the reference conditional expression used in the assignment; both lambda branches are checked against that context.

### 5.6. Array Elements and Nested Contexts

```java
Runnable[] actions = {
    () -> System.out.println("Step 1"),
    () -> System.out.println("Step 2")
};

actions[0].run(); // "Step 1"
```

The element type `Runnable` gives each lambda its corresponding target type. Similarly, a lambda can appear inside another lambda:

```java
import java.util.function.Function;
import java.util.function.Supplier;

Function<String, Supplier<Integer>> countLater =
    text -> () -> text.length();

Supplier<Integer> counting = countLater.apply("lambda");
System.out.println(counting.get()); // 6
```

The outer lambda is checked against `Function<String, Supplier<Integer>>`, and the inner lambda against `Supplier<Integer>`, which is the result type the outer lambda body must produce.

**Reasoning rule:** Whenever you see a lambda, ask: "**Which enclosing construct supplies the target type?**", rather than looking solely at the body after `->`.

## 6. Same Syntax, Different Meaning: `Function` vs. `Consumer`

Consider two lines:

```java
import java.util.function.Consumer;
import java.util.function.Function;

class SameSyntaxExample {
    static void demo() {
        Function<String, String> transform = s -> s.trim();
        Consumer<String> action = s -> s.trim();

        System.out.println(transform.apply("  hi  ")); // "hi"
        action.accept("  hi  "); // Returns no result.
    }
}
```

Why does **the same `s -> s.trim()`** work for both?

- `Function<String,String>` has SAM `String apply(String s)`. The return value of `s.trim()` becomes the result of `apply`.
- `Consumer<String>` has SAM `void accept(String s)`. The `s.trim()` expression is a **method invocation**, a kind of expression permitted as a statement; its return value is discarded.

This is easy to misunderstand: `String.trim()` returns a `String`; calling it and **discarding the result** does not modify the input string, because `String` is immutable. Thus `action.accept` in the example yields no useful domain effect.

### An Example with a Side Effect to Clarify `Consumer`

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> log = new ArrayList<>();
Consumer<String> record = item -> log.add(item);

record.accept("alpha");
System.out.println(log); // [alpha]
```

Calling `log.add(item)` returns `boolean`, yet it is also a *method invocation* so it can be used in a `void`-returning lambda. This is an example **with a side effect** on a mutable list, shown solely to illustrate target typing. In functional-style software, consider isolating side effects at boundaries and using `Function` for pure transformations.

### Not Every Value-Returning Expression Works in a `void` Position

```java
import java.util.function.Supplier;

// Valid: arithmetic expression has value 3.
Supplier<Integer> three = () -> 1 + 2;

// Invalid: "1 + 2" is not a statement expression.
// Runnable notRunnable = () -> 1 + 2;
```

For lambdas with an **expression body**, Java distinguishes compatibility with a `void` result from a value-returning result:

- If the SAM returns a value, the expression must be compatible with that result type.
- If the SAM returns `void`, the expression body must be a valid **statement expression** in Java, such as a method invocation or an assignment; not every expression qualifies.

Therefore, target typing determines not only variable types, but also **whether a return value may be ignored**.

## 7. Expression-Body vs. Block-Body Lambdas

Lambdas have two common ways to write the body:

```java
import java.util.function.Function;
import java.util.function.Supplier;

Function<String, Integer> lengthA = s -> s.length();

Function<String, Integer> lengthB = s -> {
    return s.length();
};

Supplier<String> hello = () -> {
    String result = "Hello";
    return result;
};
```

An **expression body** like `s -> s.length()` is concise; a **block body** requires `return` when the SAM requires a return value and execution paths must produce a result.

### Mistake: Omitting `return` in a Value-Returning Lambda

```java
// Invalid: Supplier<Integer>.get() requires an Integer result.
// Supplier<Integer> bad = () -> {
//     System.out.println("Compute");
// };

// Valid:
java.util.function.Supplier<Integer> good = () -> {
    System.out.println("Compute");
    return 42;
};
```

### Mistake: Returning a Value in a `void`-Returning Lambda

```java
// Invalid: Runnable.run() returns void.
// Runnable bad = () -> {
//     return 42;
// };

// Valid:
Runnable good = () -> {
    System.out.println("Executed");
    return;
};
```

### A Block Body Can Be Both Void-Compatible and Value-Compatible

A block that cannot complete normally, such as one containing only `throw`, can match both `void`-returning SAMs and value-returning SAMs under lambda compatibility rules:

```java
import java.util.concurrent.Callable;

Runnable failAsAction = () -> {
    throw new IllegalStateException("Cannot run");
};

Callable<Integer> failAsComputation = () -> {
    throw new IllegalStateException("No result");
};
```

Both lambdas are valid because these blocks have no execution path that completes normally without providing a required value. However, **checked exceptions** and the SAM's `throws` clause still need to be checked separately.

## 8. `var` Cannot Supply a Target Type for a Standalone Lambda

Java 10 introduced type inference for **local variables** via `var`. However, `var` does not create a functional interface for a lambda on its own:

```java
// Error: lambda needs a target type, which var does not provide.
// var add = (x, y) -> x + y;
```

Correct form:

```java
import java.util.function.IntBinaryOperator;

IntBinaryOperator add = (x, y) -> x + y;
System.out.println(add.applyAsInt(3, 4)); // 7
```

Or supply the type with a cast:

```java
import java.util.function.IntBinaryOperator;

var add = (IntBinaryOperator) (x, y) -> x + y;
System.out.println(add.applyAsInt(3, 4)); // 7
```

In the second snippet, the **cast** provides the functional-interface target; `var` merely infers the local variable's type from the already-typed expression.

### Two Uses of `var` with Lambdas Are Not the Same

Since **Java 11**, Java allows `var` in a **lambda parameter list**:

```java
import java.util.function.BiFunction;

BiFunction<String, String, String> join =
    (var left, var right) -> left + right;

System.out.println(join.apply("Java", " FP")); // "Java FP"
```

Here, `var` in `(var left, var right)` **does not eliminate the need for a target type**. Parameter types are still inferred from `BiFunction<String,String,String>`.

You cannot arbitrarily mix parameter declaration styles in the same list:

```java
// Wrong (Java 11+): cannot mix var with untyped inferred parameters.
// BiFunction<String, String, String> broken =
//     (var left, right) -> left + right;

// Wrong: cannot mix var with explicitly typed parameters.
// BiFunction<String, String, String> alsoBroken =
//     (var left, String right) -> left + right;
```

**Version distinction:** Lambdas were introduced in **Java 8**; `var` for local variables arrived in **Java 10**; `var` in lambda parameters arrived in **Java 11**. When working on a Java 8 project, do not use `(var x) -> ...` syntax.

## 9. Target Typing and Generic Type Inference

In generic APIs, the target type can depend on **type argument inference** of the invoked method.

```java
import java.util.function.Function;

class GenericExample {
    static <T, R> R transform(
        T value,
        Function<? super T, ? extends R> mapper
    ) {
        return mapper.apply(value);
    }

    public static void main(String[] args) {
        Integer length = transform("lambda", text -> text.length());
        System.out.println(length); // 6
    }
}
```

The compiler analyzes the whole invocation:

- The argument `"lambda"` contributes the constraint that `T` can be `String`.
- The expected left-hand type `Integer` and the lambda body contribute constraints on `R`.
- The lambda `text -> text.length()` is checked in a parameter context compatible with `Function<? super T, ? extends R>`.

Do not imagine inference always happens purely sequentially ("finish resolving all generics first, then look at the lambda"). In Java, **generic inference and target typing can exchange constraints mutually**.

### With Stream, Element Types Provide Context

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class StreamExample {
    static void demo() {
        List<String> words = Arrays.asList("a", "java", "functional");

        List<Integer> lengths = words.stream()
            .map(word -> word.length())
            .collect(Collectors.toList());

        System.out.println(lengths); // [1, 4, 10]
    }
}
```

`words.stream()` has type `Stream<String>`; `Stream.map` accepts `Function<? super T, ? extends R>`. Consequently, `word` is inferred as `String`, and `length()` produces `int`, matching `Integer` in the resulting Stream.

Thus, an error in a lambda deep inside a pipeline sometimes originates from the **output type of an earlier step**, not from the lambda's own syntax.

### Avoid Breaking Inference with Overly General Types

```java
// Input type information was lost:
java.util.List<Object> values = java.util.Arrays.<Object>asList(
    "java", "lambda"
);

// Error: Object has no length() method.
// values.stream().map(x -> x.length());
```

If elements are `Object`, the lambda parameter's target type is also based on `Object`. The compiler cannot assume every `Object` in the list is a `String`. Keep accurate data types from the start or perform an intentional type-checking/conversion step.

## 10. Overloading: When Multiple Target Types Are Possible

Overloading makes target typing interesting: a single call site may have **multiple candidate methods**, each offering a different target type to the lambda.

Consider two unrelated functional interfaces with the same functional method shape:

```java
@FunctionalInterface
interface TextCheck {
    boolean test(String text);
}

@FunctionalInterface
interface NameCheck {
    boolean matches(String text);
}

class OverloadExample {
    static void evaluate(TextCheck rule) {
        System.out.println("TextCheck");
    }

    static void evaluate(NameCheck rule) {
        System.out.println("NameCheck");
    }

    static void demo() {
        // Invalid: both overloads are equally applicable.
        // evaluate(text -> text.isEmpty());
    }
}
```

The lambda `text -> text.isEmpty()` does not inherently have type `TextCheck` or `NameCheck`. Both match in parameter count, `String` type, and `boolean` result. Neither candidate is clearly more specific; the call is **ambiguous**.

### Approach 1: Declare an Intermediate Typed Variable

```java
TextCheck emptyText = text -> text.isEmpty();
evaluate(emptyText); // Selects evaluate(TextCheck).
```

Declaring the variable fixes the target type before the overloaded call.

### Approach 2: Cast the Lambda

```java
evaluate((NameCheck) text -> text.isEmpty());
// Selects evaluate(NameCheck).
```

A cast is suitable for resolving an isolated call site, though if casts appear everywhere, it may signal an awkward API.

### Approach 3: Name Methods by Their Intent

Instead of two overloads indistinguishable by name, an API can provide:

```java
static void evaluateText(TextCheck rule) {
    // ...
}

static void evaluateName(NameCheck rule) {
    // ...
}
```

Meaningful names spare callers from memorizing complex overload resolution rules or writing unnecessary casts.

### Two Common Standard Interfaces Can Also Cause Ambiguity

```java
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class AnotherOverload {
    static void execute(Callable<Integer> action) {
        // ...
    }

    static void execute(Supplier<Integer> action) {
        // ...
    }

    static void demo() {
        // Ambiguous: both Callable<Integer> and Supplier<Integer>
        // take 0 parameters and return Integer.
        // execute(() -> 42);

        execute((Supplier<Integer>) () -> 42); // Target is explicit.
    }
}
```

Aside from differences in the method called (`call` vs. `get`) and checked exception rules, both interfaces are valid targets for `() -> 42`. Their `throws` difference does not automatically pick a unique overload.

**API design tip:** Avoid overloading methods with functional interfaces that have no clear specificity relation and share the same SAM shape, especially with similar return types. A `reference to ... is ambiguous` error can be an overload design issue rather than a malformed lambda.

## 11. Do Explicit Types in a Lambda Always Resolve Ambiguity?

Sometimes, yes, but **not always**. If two candidates have **different SAM parameter types**, explicit types can rule out the incompatible candidate:

```java
import java.util.function.IntPredicate;
import java.util.function.Predicate;

class ExplicitParameterExample {
    static void check(IntPredicate predicate) {
        System.out.println("Integer");
    }

    static void check(Predicate<String> predicate) {
        System.out.println("String");
    }

    static void demo() {
        check((int n) -> n > 0);
        check((String s) -> !s.isEmpty());
    }
}
```

The explicit declarations clarify which parameter type the lambda accepts. However, in the `TextCheck` and `NameCheck` example earlier, both require `String -> boolean`. Writing:

```java
// Still ambiguous when both interfaces have SAM (String) -> boolean.
// evaluate((String text) -> text.isEmpty());
```

does not establish a specificity ordering between the two overloads. You still need to **cast to the interface**, use a typed intermediate variable, or provide differently named APIs.

### Do Not Overload Only on Erased Generic Types

The following example is also invalid, but for a different reason:

```java
import java.util.function.Function;

class ErasureExample {
    // These two signatures cause a name clash due to type erasure:
    // static void use(Function<String, String> f) {}
    // static void use(Function<Integer, Integer> f) {}
}
```

Once generic parameters are erased, both have the same signature `use(Function)`. Java does not allow overloading two methods that differ only in generic type arguments erased by type erasure.

Do not confuse a **name clash due to erasure** with an **ambiguous overload when invoking a lambda**: they are two distinct compiler errors.

## 12. Method References Also Depend on Target Typing

Method references use `::` syntax:

```java
import java.util.function.Function;
import java.util.function.ToIntFunction;

class MethodReferenceExample {
    static void demo() {
        ToIntFunction<String> lengthPrimitive = String::length;
        Function<String, Integer> lengthBoxed = String::length;

        System.out.println(lengthPrimitive.applyAsInt("Java")); // 4
        System.out.println(lengthBoxed.apply("Java"));          // 4
    }
}
```

`String::length` does not decide on its own whether to implement `ToIntFunction<String>` or `Function<String,Integer>`. The target type determines how the method call is **adapted** to the SAM signature, including parameter types and boxing when needed.

### A Method Reference Is Not a New API

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> words = Arrays.asList("java", "lambda");

List<Integer> lengthsA = words.stream()
    .map(word -> word.length())
    .collect(Collectors.toList());

List<Integer> lengthsB = words.stream()
    .map(String::length)
    .collect(Collectors.toList());
```

Both pipelines produce `[4, 6]`. A method reference is often concise when a lambda **simply forwards its arguments to an existing method**.

However, method references can be harder to read when:

- The referenced method is **overloaded**.
- There is confusion between a bound receiver instance method and an unbound instance method.
- Generic types at the call site are not sufficiently clear.
- A method reference becomes ambiguous across multiple overloads of the method accepting the callback.

In those cases, writing an explicit lambda with clear variable names and types is often easier to understand.

## 13. Checked Exceptions Are Also Checked Against the Target Type

Java has a **checked exception** system. The same lambda body can be valid for a SAM that allows throwing an exception, yet invalid for a SAM that does not declare it.

```java
import java.io.IOException;
import java.util.concurrent.Callable;

class ExceptionExample {
    static void demo() {
        Callable<String> task = () -> {
            throw new IOException("Could not read data");
        };

        // Invalid: Runnable.run() does not declare IOException.
        // Runnable invalid = () -> {
        //     throw new IOException("Could not read data");
        // };
    }
}
```

Because `Callable.call()` declares `throws Exception`, the lambda body is allowed to throw `IOException`. But `Runnable.run()` declares no checked exceptions, so the lambda cannot let `IOException` escape directly under that type.

### API Design Should Not Hide Checked Exceptions with Arbitrary Casts

If a callback reads files, calls the network, or can fail, choose an explicit contract:

- Catch and translate errors at the appropriate boundary.
- Use a functional interface with a compatible `throws` clause.
- Return a result type such as `Result<T,E>` if you want to model errors as data.
- Use a library API that already defines an error-handling and checked-exception strategy.

Casting a lambda to `Runnable` or `Supplier` cannot legitimize a checked exception disallowed by the SAM. Nor should you wrap everything into `RuntimeException` without a sound policy, as that can lose error context and make failure paths unpredictable.

## 14. Variable Capture: Target Typing Does Not Make a Lambda Pure

A lambda can read local variables outside its parameter scope, called **capture**:

```java
import java.util.function.IntUnaryOperator;

class CaptureExample {
    static IntUnaryOperator addOffset(int offset) {
        return number -> number + offset;
    }

    static void demo() {
        IntUnaryOperator plusTen = addOffset(10);
        System.out.println(plusTen.applyAsInt(5)); // 15
    }
}
```

In Java, local variables captured by a lambda must be **final or effectively final**. `offset` is never reassigned, so it is valid. The compiler rejects capturing a local variable that is reassigned:

```java
// Invalid:
int shift = 10;
shift = 20;
// IntUnaryOperator f = x -> x + shift;
```

On the other hand, a lambda can still **read or mutate the state of a mutable object** it references:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> messages = new ArrayList<>();
Consumer<String> append = message -> messages.add(message);

append.accept("A");
append.accept("B");

System.out.println(messages); // [A, B]
```

The `messages` reference is not reassigned so capture is valid, yet **the list contents are mutated**. Therefore:

- **Target typing** determines the SAM contract.
- **Effectively final** restricts reassigning captured local variables.
- A **pure function** is a stronger requirement: no observable side effects, and the same inputs with immutable dependencies produce the same output.

These three concepts are related, but **not synonymous**.

### Scope of `this` in a Lambda

In a Java lambda, `this` refers to the **enclosing object** according to lexical scope; a lambda does not create its own `this` as an anonymous inner class does. This differs from anonymous classes:

```java
class ScopeExample {
    private final String label = "outer";

    Runnable lambda() {
        return () -> System.out.println(this.label);
    }
}
```

This matters when converting code from an anonymous class to a lambda. Inspect variable scope, `this`, and side effects, rather than mechanically changing `new Interface() { ... }` into `() -> ...`.

## 15. Lambdas and Anonymous Classes: Same Contract, Different Language Mechanism

Before Java 8, callbacks were commonly passed via anonymous classes:

```java
import java.util.Comparator;

Comparator<String> oldStyle = new Comparator<String>() {
    @Override
    public int compare(String left, String right) {
        return Integer.compare(left.length(), right.length());
    }
};
```

With a lambda:

```java
Comparator<String> shorterFirst =
    (left, right) -> Integer.compare(left.length(), right.length());
```

Both implement `Comparator<String>.compare(String,String)`; however, the lambda:

- Does not need to repeat the `compare` method name.
- Infers the types of `left` and `right` from `Comparator<String>`.
- Emphasizes the **comparison behavior** rather than class instantiation syntax.
- Has different scoping semantics from an anonymous class, such as how `this` is resolved.

### Do Not Treat a Lambda Object as Having Stable Identity

At runtime, a lambda is implemented as an object compatible with the functional interface. However, Java **does not guarantee a specific implementation class type, allocation count, or stable reference identity** across lambda evaluations. Avoid designs relying on the runtime class name of a lambda, `==` between separate lambda creations, or assuming each lambda always allocates a fresh instance.

Target typing is a **compile-time** concern; actual object creation/allocation behavior is a runtime implementation detail and optimization. Do not infer performance characteristics purely from how a lambda is written.

## 16. Target Typing in Stream, Optional, and CompletableFuture APIs

Java's functional APIs become much clearer when you read the **signature of the method accepting the lambda**.

### 16.1. Stream: `map` and `filter` Require Two Different Callback Shapes

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> words = Arrays.asList("a", "java", "fp", "lambda");

List<Integer> lengths = words.stream()
    .filter(s -> s.length() >= 3)
    .map(s -> s.length())
    .collect(Collectors.toList());

System.out.println(lengths); // [4, 6]
```

- `filter` expects `Predicate<? super String>`: the lambda must return `boolean`, without changing the element type.
- `map` expects `Function<? super String, ? extends R>`: the lambda converts `String` to type `R`, here `Integer`.

Remove `filter`, and `map` is still a type conversion. Remove `map`, and `filter` still only selects elements. **The target type reflects the API's intent**, not just the `->` syntax.

### 16.2. Optional: Mapping in a Potentially Absent Context

```java
import java.util.Optional;

Optional<String> nickname = Optional.of("  Ha  ");

Optional<Integer> length = nickname
    .map(String::trim)
    .map(String::length);

System.out.println(length); // Optional[2]
```

`Optional.map` expects `Function<? super T, ? extends U>`. The lambda or method reference is checked against the current `Optional`'s type `T`; after each `map`, type `T` can change.

If the callback already returns `Optional<U>` and you want to avoid nested `Optional` layers, use `flatMap`. Not because every lambda is a Monad, but because **the callback's output type** differs:

- `T -> U`: use `map`.
- `T -> Optional<U>`: typically use `flatMap`.

### 16.3. CompletableFuture: Transforming Asynchronous Values

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> future =
    CompletableFuture.completedFuture("lambda");

CompletableFuture<Integer> size =
    future.thenApply(text -> text.length());

System.out.println(size.join()); // 6
```

`thenApply` expects `Function<? super T, ? extends U>`, so the lambda parameter `text` receives `String` and produces `Integer`. If the callback returns **another `CompletionStage`**, `thenCompose` usually expresses asynchronous composition better.

**Note on side effects and execution timing:** A `CompletableFuture` might already be completed or started before `thenApply` is called. The lambda is target-typed at compile time, while callback scheduling depends on how the future completes and which `Async` methods or executors are used.

### 16.4. Comparator: Parameter Count Is Determined Directly by the SAM

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

List<String> names = Arrays.asList("Binh", "An", "Hoa");

Comparator<String> byLength =
    (left, right) -> Integer.compare(left.length(), right.length());

names.sort(byLength);
System.out.println(names); // [An, Hoa, Binh]
```

`Comparator.compare` requires **two** `String` parameters and returns `int`. A single-parameter lambda or one returning boolean does not match. You can often use `Comparator.comparingInt(String::length)` to express the same idea more concisely; that callback takes `ToIntFunction<? super String>`.

## 17. Designing Lambda-Accepting APIs to Minimize Confusion

When building a Java API with callbacks, choose functional interfaces that accurately reflect the callback's **role**.

| Role | Common functional interface | Typical SAM |
|---|---|---|
| Check a condition | `Predicate<T>` | `boolean test(T value)` |
| Transform a value | `Function<T,R>` | `R apply(T value)` |
| Take one value, return nothing | `Consumer<T>` | `void accept(T value)` |
| Supply a value | `Supplier<T>` | `T get()` |
| Run an action with no args/return | `Runnable` | `void run()` |
| Compare two values | `Comparator<T>` | `int compare(T a, T b)` |
| Compute on primitive ints | `IntUnaryOperator` | `int applyAsInt(int x)` |
| Compute with declared checked exception | `Callable<V>` | `V call() throws Exception` |

### Example of a Clear API

```java
import java.util.function.Function;
import java.util.function.Predicate;

class TextPipeline {
    static String process(
        String input,
        Predicate<String> accepted,
        Function<String, String> transform
    ) {
        if (!accepted.test(input)) {
            throw new IllegalArgumentException("Condition not met");
        }

        return transform.apply(input);
    }

    public static void main(String[] args) {
        String result = process(
            "  java  ",
            text -> !text.trim().isEmpty(),
            text -> text.trim().toUpperCase()
        );

        System.out.println(result); // JAVA
    }
}
```

Callers can see from the signature that the first callback is a **boolean condition** and the second is a **transformation**. There is no need to invent a custom interface for every small function when standard functional interfaces already express the intent accurately.

### When Should You Create a Custom Functional Interface?

You should create an interface with a domain name when:

- The contract carries specific meaning beyond a generic `Function<T,R>`.
- You need to declare a specific checked exception.
- You need helpful `default` methods or a SAM name that reflects the domain language.
- You want to avoid mixing callbacks that have **the same shape but different domain roles**.

On the flip side, each custom interface increases the number of types to learn and can introduce overload ambiguity if multiple interfaces share similar signatures. Only create abstractions when they improve clarity and maintainability.

## 18. Common Errors and How to Read Compiler Messages

| Symptom | Root cause | How to fix |
|---|---|---|
| `var f = x -> x + 1` does not compile | Missing functional-interface target | Declare `IntUnaryOperator` or `Function<Integer,Integer>` |
| `Object x = () -> 1` does not compile | `Object` is not a functional interface | Pick a matching interface, then assign reference to `Object` if needed |
| `incompatible parameter types in lambda expression` | Explicit parameter type does not match SAM | Check SAM and generic types |
| `bad return type in lambda expression` | Body does not produce SAM's expected result type | Fix transformation or choose the right interface |
| `missing return value` with block body | SAM expects a value, but a path fails to return | Add `return` / handle all branches |
| `reference to ... is ambiguous` | Multiple overloads can accept the lambda | Typed variable, cast, or rename overloads |
| `unreported exception ...` | Checked exception is not in SAM's `throws` | Choose an interface with matching contract or handle the error |
| `local variables ... must be final or effectively final` | Captured local variable is reassigned | Keep variable effectively final or redesign data flow |
| `cannot find symbol: method ...` inside lambda | Parameter type inferred from source/target lacks method | Check generics and preceding element types |
| `name clash ... same erasure` | Overloads differ only in erased generic arguments | Rename or change signature design |

### Step-by-Step Guide to Reading a Lambda Error

1. **Locate the lambda:** is it in an assignment, method call, `return`, cast, or pipeline?
2. **Identify the target functional interface:** if overloaded, list the possible candidates.
3. **Find the SAM:** parameter count, parameter types, return type, `throws`.
4. **Match against the lambda body:** expression/block, return paths, expression types, checked exceptions.
5. **Check generic constraint sources:** input types from `Stream<T>`, `Optional<T>`, or generic calls.
6. **Check capture and scope:** are local variables effectively final?
7. **Only then consider adding a cast or annotation:** avoid blind casts merely to "get past the compiler."

Reading the target type first addresses the **root cause** rather than making random syntax tweaks.

## 19. Exercises and Answers

### Exercise 1 — Predict Parameter Types

Given:

```java
java.util.function.Predicate<String> p = s -> s.length() > 3;
java.util.function.IntPredicate q = n -> n > 3;
```

What types do `s` and `n` have, and what types do both lambdas return?

**Answer:** `s` is `String`, `n` is `int`. Both SAMs return `boolean`, though they belong to two different functional interfaces.

### Exercise 2 — Why Are `Object` and `var` Not Enough?

Explain why these two lines do not compile:

```java
// Object x = () -> 10;
// var y = () -> 10;
```

**Answer:** A lambda has no standalone type prior to a target context. `Object` has no SAM; `var` provides no functional interface from which to infer parameters/result. You can write `Supplier<Integer> y = () -> 10;` or cast to `Supplier<Integer>` before using `var`.

### Exercise 3 — Same Lambda, Two Contracts

Given:

```java
java.util.function.Function<String, String> f = s -> s.trim();
java.util.function.Consumer<String> c = s -> s.trim();
```

Are both lines valid? How do their meanings differ?

**Answer:** Both are valid. `f.apply` returns the result of `trim`, whereas `c.accept` discards the result because the SAM returns `void` and the body is a method invocation. Since `String` is immutable, discarding `trim`'s result usually produces no useful effect.

### Exercise 4 — Fix an Ambiguous Overload

Given:

```java
interface CheckA { boolean test(String text); }
interface CheckB { boolean test(String text); }

static void check(CheckA a) {}
static void check(CheckB b) {}

// check(text -> text.isEmpty());
```

What error does the call produce and how do you fix it?

**Answer:** Both overloads have SAMs of the same shape, making the lambda call ambiguous. Use `CheckA a = text -> text.isEmpty(); check(a);` or `check((CheckA) text -> text.isEmpty());`. Better yet, if the two behaviors differ in domain meaning, consider giving the methods distinct names.

### Exercise 5 — Checked Exceptions

Why is a lambda directly throwing `IOException` valid for `Callable<String>` yet invalid for `Runnable`?

**Answer:** `Callable.call` declares `throws Exception`, which covers `IOException`; `Runnable.run` declares no checked exceptions. The target type defines the checked exception contract of the lambda body.

### Exercise 6 — Stream Output Type

Given `Stream<String>` and:

```java
stream.map(s -> s.length())
```

What is the element type of the resulting Stream? What about `stream.filter(s -> s.length() > 3)`?

**Answer:** `map` produces `Stream<Integer>` via inference from `int` and boxing; `filter` keeps `Stream<String>` because it only selects elements via a boolean. Both lambdas receive `String`.

### Exercise 7 — Where Can `var` Be Used?

Which snippet is valid in Java 11 and later?

```java
// A. var f = x -> x + 1;

// B.
java.util.function.IntUnaryOperator a = (var x) -> x + 1;

// C.
java.util.function.IntBinaryOperator b =
    (var x, int y) -> x + y;
```

**Answer:** Only B is valid. A has no target type; C mixes `var` with an explicit parameter type in the same list. Use `(var x, var y)` or `(int x, int y)` for C.

### Exercise 8 — Does Capture Make a Lambda Pure?

```java
java.util.List<String> log = new java.util.ArrayList<>();
java.util.function.Consumer<String> c = s -> log.add(s);
```

`log` is not reassigned, yet its contents change when calling `c`. Is the lambda pure?

**Answer:** No. The effectively final rule only governs reassigning the captured local variable; `log.add` still mutates mutable state, creating a side effect.

### Exercise 9 — Choose the Right Interface for Each Role

Select a suitable functional interface for each requirement: (a) validate an email address, (b) format a monetary amount, (c) supply the current timestamp, (d) perform logging with no return value, (e) compare two products.

**Suggested Answer:** (a) `Predicate<String>`, (b) `Function<Amount,String>` or a custom interface if domain semantics warrant it, (c) `Supplier<Instant>`, (d) `Consumer<String>`, (e) `Comparator<Product>`. The interfaces only define callback contracts; reading the clock or writing logs remains a side effect to manage.

### Exercise 10 — Design to Avoid Ambiguity

An API has two overloads `execute(Supplier<Integer>)` and `execute(Callable<Integer>)`. Propose how to keep callers from needing casts in many places.

**Suggested Answer:** Use distinct names, such as `executeValueSupplier` and `executeCallable`, or keep a single API with an explicit error contract. If both are needed, you can offer explicit adapter methods, while avoiding overloads with similar SAMs that make `() -> 42` ambiguous.

## 20. Key Takeaways

**Target typing is the mechanism by which Java determines the type meaning of a lambda from the functional interface required by the context.** Java uses the SAM to verify **parameter count and types, result type, lambda body compatibility, and checked exceptions**. A lambda has no standalone function type that can be inferred directly into `Object` or an untyped `var`; overloaded methods with multiple compatible SAMs can cause ambiguity.

When writing Java in a functional style, design callback APIs using interfaces that clearly express roles: `Predicate` to test, `Function` to transform, `Consumer` to perform actions, `Supplier` to supply values, and primitive specializations when avoiding boxing. Inspect the target type and SAM before looking at the lambda body, keep transformation functions pure when possible, and control captured state. This mindset makes **function composition clearer, avoids confusing compile errors, and leads to more maintainable pipelines**.
