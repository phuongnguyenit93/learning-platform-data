# Overload Resolution, Casting, and Ambiguous Lambda Cases

In Java, lambda expressions let you pass behavior as a value: a filter for `Stream`, a comparator for sorting, an event-handling callback, or a deferred computation. However, unlike an expression with an obvious standalone type such as `42` or `"hello"`, **a lambda in Java usually needs context to determine its type**. When a method has multiple overloaded versions (*overloads*) that accept functional interfaces, the compiler may not know which version should receive the lambda.

For example, two functional interfaces both describe a zero-parameter function returning `String`:

```java
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class Example {
    static void choose(Supplier<String> supplier) {
        System.out.println("Supplier");
    }

    static void choose(Callable<String> callable) {
        System.out.println("Callable");
    }

    static void demo() {
        // DOES NOT COMPILE: lambda matches both overloads.
        // choose(() -> "hello");

        // Has an explicit target type so it is no longer ambiguous.
        choose((Supplier<String>) () -> "hello");
    }
}
```

This lesson belongs to the **Lambdas in Java** chapter of the **FUNCTIONAL_PROGRAMMING** module. It situates lambdas within functional programming thinking: higher-order functions, composition, data types, purity, and side effects. The academic focus is **how Java selects a functional interface as a target type**, **cases where overloads become ambiguous**, **the role of casts**, and **designing APIs to avoid relying on hard-to-read compiler guesses**.

**Scope:** examples use lambda syntax and functional interfaces available since **Java 8** unless a higher version is explicitly noted. To stay focused on the rules, several snippets are standalone illustrations; statements that **do not compile** are always annotated or commented out. This is a lesson on type-system and compiler behavior, not advice to slap casts indiscriminately to make code bypass errors.

## Learning Objectives

After this lesson, learners will be able to:

1. Identify functional interfaces and explain why a lambda is a **target-typed expression**.
2. State the general steps of overload resolution: finding candidates, checking applicability, and selecting the most specific method.
3. Distinguish **void-compatible** and **value-compatible** lambdas; understand why a method invocation expression can fit both.
4. Analyze ambiguity between two SAMs with the same signature, between `Consumer` and `Function`, and with method references.
5. Resolve ambiguity using typed variables, casts to functional interfaces, block-body lambdas, or distinctly named APIs.
6. Understand the limits of explicit parameter types, `var`, generic inference, and type erasure when designing overloads.
7. Evaluate risks involving purity, closures, checked exceptions, and API maintainability.

## 1. Functional Interfaces Are Target Types for Lambdas

Java does not define a "universal lambda type" allowing every lambda expression to stand on its own. A lambda is interpreted as an **object of a compatible functional interface type** from its context.

A *functional interface* has exactly **one functional abstract method** (*single abstract method*, SAM) after applying rules regarding inheritance and `Object` methods. It may have additional `default` or `static` methods.

```java
@FunctionalInterface
interface Formatter {
    String format(int value);

    default String describe() {
        return "Convert number to string";
    }

    static Formatter decimal() {
        return value -> Integer.toString(value);
    }
}
```

A lambda receives type `Formatter` when given a target context:

```java
Formatter formatter = value -> "ID-" + value;

System.out.println(formatter.format(7)); // "ID-7"
```

This is commonly called **SAM conversion**: the lambda body is compiled against the functional interface's abstract method contract.

Some common target types:

| Functional interface | Functional method | Function shape |
| --- | --- | --- |
| `Runnable` | `void run()` | `() → void` |
| `Supplier<T>` | `T get()` | `() → T` |
| `Consumer<T>` | `void accept(T value)` | `T → void` |
| `Function<T,R>` | `R apply(T value)` | `T → R` |
| `Predicate<T>` | `boolean test(T value)` | `T → boolean` |
| `BiFunction<T,U,R>` | `R apply(T a, U b)` | `(T,U) → R` |
| `Callable<V>` | `V call() throws Exception` | `() → V`, declares checked exception |
| `IntUnaryOperator` | `int applyAsInt(int value)` | `int → int`, primitive type |

`@FunctionalInterface` is not required for an interface to be a functional interface, yet the annotation asks the compiler to verify design intent. Not every interface with multiple methods is unusable as a target: `default` and `static` methods do not count as additional abstract SAMs.

**Key point:** to know whether `x -> x + 1` is valid, Java needs to know **what type `x` must have** and what type the SAM method **must return**.

## 2. Lambdas Are Poly Expressions: Types Come from Context

A *poly expression* is an expression whose type or type meaning depends on the context in which it is used. Java lambdas are the central example.

```java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

class TargetTyping {
    static void demo() {
        Function<Integer, Integer> boxed = x -> x + 1;
        IntUnaryOperator primitive = x -> x + 1;

        System.out.println(boxed.apply(4));          // 5
        System.out.println(primitive.applyAsInt(4)); // 5
    }
}
```

With the same body `x -> x + 1`:

- In `Function<Integer,Integer>`, `x` is `Integer` and the operation can involve *unboxing/boxing*.
- In `IntUnaryOperator`, `x` is `int`, so the function type works directly on primitive values.

The functional interface's signature determines **parameter count, parameter types, return type, and exception constraints** that the lambda must satisfy.

### 2.1. Lambdas Cannot Stand Alone as Completely Self-Inferred Types

```java
// DOES NOT COMPILE: no target type for the lambda.
// var addOne = x -> x + 1;
```

`var` only infers a local variable's type from an **initializer expression whose type is already clear**. It does not itself supply a target functional interface for a lambda.

Valid approaches:

```java
Function<Integer, Integer> addOne = x -> x + 1;
```

Or, when using local variable type inference `var` in Java 10 and later:

```java
var addOne = (Function<Integer, Integer>) (x -> x + 1);
```

In the second approach, **the cast supplies the target type** first; `var` merely takes the resulting type of the cast expression. This is not Java "guessing" a functional interface for the lambda.

### 2.2. Places That Supply a Target Type

A target type can come from:

- Variable type on the left of an assignment: `Function<String,Integer> f = s -> s.length();`.
- Parameter type of a method accepting a lambda: `list.forEach(x -> System.out.println(x));`.
- Declared return type of a method: `return () -> 42;` if the method returns `Supplier<Integer>`.
- An explicit cast: `(Runnable) () -> System.out.println("done")`.
- Certain conditional expressions in a target-typed context.

Example with return:

```java
import java.util.function.Supplier;

class Factory {
    static Supplier<Integer> create() {
        return () -> 42;
    }
}
```

Conversely:

```java
// DOES NOT COMPILE: Object is not a functional interface.
// Object unknown = () -> 42;

Object known = (Supplier<Integer>) () -> 42;
```

A lambda does not inherently have type `Object`; once converted to a functional interface via a cast, the resulting value can be assigned to `Object` per Java's subtyping rules.

## 3. Overload Resolution: Java Decides at Compile Time

**Overloading** means having multiple methods with the same name but different parameter lists. Java chooses an overload **at compile time**, based on static types and applicability rules, not by "trial-running" each lambda.

In outline:

1. **Locate candidate methods** with matching name/accessibility, considering argument count, applicable types, and related metadata.
2. **Determine applicable methods**. For lambdas, Java checks compatibility with **lambda shape**, target types, and type constraints.
3. **Select the most specific method** among the applicable candidates according to language rules.
4. If no single valid choice exists, the call **fails to compile**: either because no method matches or because of an **ambiguous method call**.

This is a pedagogical summary; the formal rules have many details such as overload phases for fixed-arity/varargs calls, type conversions, generic inference, and special rules for functional expressions. A lambda's body is not always type-checked the exact same way as an ordinary argument **before target candidates are narrowed**.

### Example of Overloads Distinguished by SAM Parameter Count

```java
import java.util.function.Consumer;

class ArityDemo {
    static void route(Runnable callback) {
        System.out.println("Runnable");
    }

    static void route(Consumer<String> callback) {
        System.out.println("Consumer<String>");
    }

    static void demo() {
        route(() -> System.out.println("Run"));
        route(text -> System.out.println(text));
    }
}
```

The lambda `() -> ...` takes no parameters, so it fits `Runnable.run()` and not `Consumer.accept(String)`. The lambda `text -> ...` has one parameter, matching `Consumer`'s shape and not `Runnable`.

**SAM parameter count** is a clear signal during overload resolution. However, if two overloads take SAMs with the same parameter count and compatible return shapes, ambiguity can arise.

## 4. Basic Ambiguity: Two SAMs with the Same Functional Signature

Here is an easily recognized example:

```java
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class SameShape {
    static void select(Supplier<String> source) {
        System.out.println("Supplier");
    }

    static void select(Callable<String> source) {
        System.out.println("Callable");
    }

    static void demo() {
        // DOES NOT COMPILE: both SAMs are () -> String.
        // select(() -> "data");
    }
}
```

Two potential parameter targets:

```text
Supplier<String>.get() : () → String
Callable<String>.call(): () → String
```

The lambda `() -> "data"` fits **both** in parameter count and result. The two functional interfaces are distinct types with no subtype relationship to uniquely choose one. Therefore, the compiler cannot decide whether to call `select(Supplier<String>)` or `select(Callable<String>)`.

**Do not expect the compiler to guess from interface names or domain meaning.** `Supplier` and `Callable` differ in checked-exception contracts and library intent, yet the lambda expression above carries no unique selection signal.

### Resolution 1: Assign to a Typed Variable

```java
Supplier<String> supplier = () -> "data";
select(supplier);
```

Here the argument already has static type `Supplier<String>`, so the corresponding overload is selected.

### Resolution 2: Cast at the Call Site

```java
select((Callable<String>) () -> "data");
```

The cast creates a **target type context** for the lambda. This is a minimal fix when the API cannot be changed, though complex calls should not require casts everywhere just to make intent clear.

### Resolution 3: Name APIs Separately

Instead of overloading:

```java
registerSupplier(() -> "data");
registerCallable(() -> "data");
```

Two explicit names clarify contracts and are usually better for public APIs that frequently take lambdas.

## 5. One Lambda Can Be Both `void`-Compatible and Value-Compatible

This is a subtler source of ambiguity in Java. Consider two overloads:

```java
import java.util.function.Consumer;
import java.util.function.Function;

class DualCompatibility {
    static void process(Consumer<String> action) {
        System.out.println("Consumer");
    }

    static void process(Function<String, Integer> transform) {
        System.out.println("Function");
    }
}
```

Someone might assume: "`Consumer` returns `void`, `Function` returns `Integer`; seeing the lambda return a value should distinguish them." Yet the **syntax of the body** is the deciding detail.

In Java, an expression-body lambda can be **void-compatible** if its body is a *statement expression*; simultaneously, it can be **value-compatible** if that expression has a compatible result type.

Example:

```java
// Method invocation s.length() returns int and is also a statement expression.
// DOES NOT COMPILE in the context of the two overloads above:
// process(s -> s.length());
```

Why:

- `s.length()` is a **method invocation**, belonging to the category of expressions permitted as standalone statements; its result can be discarded in a `void` context.
- Yet `s.length()` also returns an `int`, which can box into `Integer`, matching `Function<String,Integer>`.

Therefore, the short lambda `s -> s.length()` fits **both `Consumer<String>` and `Function<String,Integer>`**, making the call ambiguous.

**This is not because Java test-runs `length()` before choosing.** Resolution is based on compile-time types and expression shapes.

## 6. Using Block-Body Lambdas to Clarify Intent

Java distinguishes **lambda expression bodies** and **lambda block bodies**:

```java
s -> s.length()
```

versus:

```java
s -> { s.length(); }
```

or:

```java
s -> { return s.length(); }
```

These three closely related forms do not share the same `void`/value compatibility.

### 6.1. Block Completing Normally Without Returning a Value: Targets `Consumer`

```java
process(s -> {
    System.out.println(s);
});
```

This block is compatible with a `void`-returning SAM, yet **incompatible with a SAM expecting `Integer`**.

You can also write:

```java
process(s -> {
    s.length();
});
```

`length()` still executes and returns a value in the subexpression, yet the block as a whole **returns no value**. Hence the `Consumer<String>` overload matches, and `Function<String,Integer>` does not.

### 6.2. Block Returning a Value: Targets `Function`

```java
process(s -> {
    return s.length();
});
```

This block fits `Function<String,Integer>` and is incompatible with `Consumer<String>` because it contains a value-returning `return` statement.

### 6.3. Why Can Not Every Block Disambiguate?

Consider:

```java
// DOES NOT COMPILE if both overloads still exist:
// process(s -> {
//     throw new IllegalStateException("Cannot process");
// });
```

A block that only throws an exception **cannot complete normally** and contains no rule-violating `return` statement. It satisfies the block conditions of both a `void` SAM and a value-returning SAM, so it is **not a reliable way to disambiguate**.

Intuitive rule table:

| Lambda body | `void`-compatible | Value-compatible | Notes |
| --- | --- | --- | --- |
| `x -> x + 1` | No | Yes | Addition is not a statement expression |
| `s -> s.length()` | Yes | Yes | Value-returning method invocation |
| `s -> { s.length(); }` | Yes | No | Block can complete normally without returning a value |
| `s -> { return s.length(); }` | No | Yes | Block returns a value |
| `s -> System.out.println(s)` | Yes | No | Call returns `void` |
| `s -> { throw new RuntimeException(); }` | Yes | Yes | Block cannot complete normally |

**Note:** the compatibility columns describe **`void`/value shape**, and do not guarantee that a lambda satisfies **parameter types, result types, and checked exceptions** of every concrete target type.

## 7. Resolving Ambiguity by Casting to a Functional Interface

When an API cannot be changed, a cast directly tells the compiler which SAM you intend.

```java
import java.util.function.Consumer;
import java.util.function.Function;

class ResolveWithCast {
    static void process(Consumer<String> action) {
        action.accept("abc");
    }

    static void process(Function<String, Integer> mapper) {
        System.out.println(mapper.apply("abc"));
    }

    static void demo() {
        process((Consumer<String>) s -> s.length());
        process((Function<String, Integer>) s -> s.length());
    }
}
```

In the first call, `s.length()` is allowed to run and **discard the result**; in the second call, the result **is used** as an `Integer`. The cast also helps human readers see the behavioral difference.

Another cleaner option for complex callbacks:

```java
Consumer<String> action = s -> {
    System.out.println("Processing: " + s);
};

Function<String, Integer> mapper = String::length;

process(action);
process(mapper);
```

### Does Casting "Convert" an Arbitrary Object into an Interface?

With a lambda, `(Function<String,Integer>) (s -> s.length())` supplies a **target type while compiling the lambda**. It is **not equivalent** to taking an arbitrary `Runnable` object and casting it at runtime to `Function`.

Compare:

```java
Runnable task = () -> System.out.println("run");

// A runtime cast like this does not create an apply(String) method:
// Function<String, Integer> f = (Function<String, Integer>) (Object) task;
```

Code might pass compile-time checks by routing through `Object`, yet casting an object that does not actually implement `Function` results in a **`ClassCastException`** at runtime. Each lambda is target-typed to a specific functional interface in its creation context; do not treat interfaces with identical SAM shapes as interchangeable object types you can cast arbitrarily.

**Preference:** pick the right type when **declaring the lambda**, instead of creating the wrong type and attempting to cast an object afterward.

## 8. Can Explicitly Typed Lambda Parameters Resolve Ambiguity?

Java allows lambda parameters to be **inferred**:

```java
Function<String, Integer> length = s -> s.length();
```

or **explicitly typed**:

```java
Function<String, Integer> length2 =
    (String s) -> s.length();
```

When overloads have **different SAM parameter types**, explicit parameter types can distinguish them:

```java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

class ExplicitParameterTypes {
    static void choose(IntUnaryOperator op) {
        System.out.println("int");
    }

    static void choose(Function<String, Integer> fn) {
        System.out.println("String");
    }

    static void demo() {
        choose((int x) -> x + 1);
        choose((String x) -> x.length());
    }
}
```

In this example, `(int x)` fits `IntUnaryOperator` and not `Function<String,Integer>` taking `String`. Conversely, `(String x)` targets the interface expecting `String`.

**However:** writing parameter types **does not guarantee resolving every ambiguity**. If two overloads both accept a SAM taking `String` and the return expression is both `void`- and value-compatible, merely adding `(String s)` can still leave both overloads applicable.

Example with `Consumer<String>` and `Function<String,Integer>` from earlier:

```java
// Do not treat this as a general fix:
// process((String s) -> s.length());
```

A more reliable solution is **explicitly specifying the target functional interface**, or adjusting the **block form** to clarify whether a result is returned.

### Lambda Parameters and `var`

Since **Java 11**, you can write `var` in a lambda parameter list **when a target type is already present**:

```java
Function<String, Integer> length =
    (var s) -> s.length();
```

`var` here does not create a standalone lambda type; it receives its parameter type from `Function<String,Integer>`. Do not arbitrarily mix `var` with other parameter declaration styles in the same list.

```java
// DOES NOT COMPILE: no target type.
// var f = (var x) -> x + 1;
```

**Section summary:** explicit parameter types help when target interfaces differ in **input parameter types**, whereas casts, intermediate variables, or overload redesign are needed when the difference lies in **the functional interface itself**.

## 9. Overloads Differing in Argument Count, Not Just Callback Type

Lambdas can appear in calls with multiple **method call arguments** as well as multiple **SAM parameters**. Distinguish these two levels.

```java
import java.util.function.Function;

class CallingShapes {
    static void convert(Function<String, Integer> f) {
        System.out.println("default");
    }

    static void convert(String label, Function<String, Integer> f) {
        System.out.println(label);
    }

    static void demo() {
        convert(s -> s.length());
        convert("length", s -> s.length());
    }
}
```

The first call has one argument (a lambda), and the second has two arguments (`String`, lambda). The compiler uses the **method argument list** to filter overloads, then checks the lambda's SAM shape and types.

With a functional interface `BiFunction<A,B,R>`, the lambda `((a,b) -> ...)` has **two lambda parameters**, yet remains **a single argument** passed to a method expecting `BiFunction`.

```java
import java.util.function.BiFunction;

class TwoInputs {
    static void register(BiFunction<Integer, Integer, Integer> operation) {
        System.out.println(operation.apply(2, 3));
    }

    static void demo() {
        register((a, b) -> a + b); // One method argument.
    }
}
```

Understanding both levels of arity helps diagnose "no suitable method found" or "ambiguous method call" messages accurately.

## 10. Method References Also Depend on Target Types

A **method reference** is a concise notation for many callbacks that already exist as methods:

```java
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Supplier;

class References {
    static void demo() {
        Function<String, Integer> size = String::length;
        Consumer<String> printer = System.out::println;
        Supplier<String> greeting = () -> "Hello";

        System.out.println(size.apply("Java")); // 4
        printer.accept(greeting.get());
    }
}
```

`String::length` does not carry a fixed `Function<String,Integer>` type in every position. The target type determines **how SAM parameters map to the receiver and method parameters**.

For example, `String.valueOf` has several overloads:

```java
Function<Integer, String> formatInt = String::valueOf;
Function<Boolean, String> formatBool = String::valueOf;

formatInt.apply(12);    // "12"
formatBool.apply(true); // "true"
```

The target-type context lets the compiler select the matching `valueOf` signature. In complex overloads, a method reference can be **exact** or **inexact** per language rules, affecting whether enough type information is available to resolve candidates at a given phase.

### Resolving Method Reference Ambiguity

With two overloads taking different functional interfaces, specify an explicit target:

```java
import java.util.function.Consumer;
import java.util.function.Function;

class ReferenceTarget {
    static void register(Consumer<String> action) {}
    static void register(Function<String, Integer> mapper) {}

    static void demo() {
        register((Consumer<String>) System.out::println);
        register((Function<String, Integer>) String::length);
    }
}
```

For overloaded method references or complex generic interactions, an effective approach is **assigning to a SAM-typed variable first**, or writing a full lambda showing parameters and return clearly.

**Do not replace an ambiguous lambda with a method reference merely because the syntax is shorter.** Both expressions can require a target type; method references also have their own target-method selection rules.

## 11. When Return Values Help Select Overloads — and When They Do Not

A lambda whose body **can only return a value** will not fit a `void`-returning SAM, and vice versa for a strictly `void` lambda body.

```java
import java.util.concurrent.Callable;

class ReturnCompatibility {
    static void execute(Runnable action) {
        System.out.println("Runnable");
    }

    static void execute(Callable<Integer> action) {
        System.out.println("Callable<Integer>");
    }

    static void demo() {
        execute(() -> {
            System.out.println("Perform effect only");
        });

        execute(() -> {
            return 42;
        });
    }
}
```

The first snippet is a **void-compatible block**, selecting `Runnable`. The second is a **value-compatible block**, selecting `Callable<Integer>`.

You can write:

```java
execute(() -> 42);
```

The literal `42` is a value, yet **not a statement expression** usable for a `void`-returning lambda, so this also resolves to `Callable<Integer>`.

Conversely, if the body is a **value-returning method invocation**, the lambda can be both `void`-compatible and value-compatible:

```java
static int compute() {
    return 42;
}

// In a class having both execute(Runnable) and execute(Callable<Integer>):
// DOES NOT COMPILE because the result could be discarded or returned:
// execute(() -> compute());
```

To clarify intent:

```java
execute(() -> {
    compute(); // Run only, discard value; Runnable.
});

execute(() -> {
    return compute(); // Capture result; Callable<Integer>.
});
```

**Do not just ask "does the lambda return a value?"** Also ask **whether the expression form** is permitted by Java as a statement expression when the target is `void`.

## 12. `Object` Is Not a Way to "Rescue" a Lambda Lacking a Target Type

A common mistake is reaching for a very broad type:

```java
Object value = () -> 42; // DOES NOT COMPILE.
```

Although every Java object can be referenced via `Object`, a lambda **needs a compatible functional interface as its target type at creation time**.

Correct approach:

```java
import java.util.function.Supplier;

class ObjectAndLambda {
    static void accept(Object value) {
        System.out.println("Object");
    }

    static void accept(Runnable task) {
        System.out.println("Runnable");
    }

    static void demo() {
        // Selects Runnable because a lambda cannot directly target Object.
        accept(() -> System.out.println("run"));

        Object object = (Supplier<Integer>) () -> 42;
        System.out.println(object instanceof Supplier); // true
    }
}
```

In `accept(() -> ...)`, the `Object` overload **does not provide a valid target type for the lambda**, whereas the `Runnable` overload does. This differs from two functional interfaces competing directly.

### Intersection Casts

Sometimes a lambda must satisfy both a SAM and a marker interface. Java supports intersection target types within appropriate constraints:

```java
Runnable task =
    (Runnable & java.io.Serializable) () -> System.out.println("done");
```

Here the intersection type still has a single functional contract. Yet **marking `Serializable` is not a promise that all captured state can be serialized safely or remain stable long-term**. Do not use intersection casts to dodge awkward API design without a concrete requirement.

## 13. Type Erasure: Overloads Java Forbids Declaring

In Java, two overloads cannot differ solely in **generic type parameters** after type erasure. Example:

```java
import java.util.function.Function;

class IllegalOverloads {
    // DOES NOT COMPILE if both methods are declared:
    // static void handle(Function<String, Integer> f) {}
    // static void handle(Function<Integer, String> f) {}
}
```

Both have the same parameter *erasure* `Function`, causing a **name clash** at declaration time. You cannot "fix" this by adding casts at call sites: the API itself is **invalid when compiling the declarations**.

Similarly, you cannot overload two methods differing only in **return type**:

```java
// INVALID:
// int answer(String key) { return 1; }
// String answer(String key) { return "one"; }
```

Functions taking callbacks of type `Function<A,B>` with different generic parameters should generally:

- Use different names reflecting **domain intent**.
- Use a unified generic API if it is genuinely the same operation.
- Use functional interfaces with **distinct erasures** when justified, while still accounting for lambda ambiguity.

**Do not try to multiply overloads just to make type inference look nicer at one call site.** Erasure limits and target typing rules can make the API harder to use.

## 14. Overloading with Generics: Do Not Rely on "Java Will Surely Infer It"

Generic methods and lambdas interact through **type constraints**. Consider a simple higher-order API:

```java
import java.util.function.Function;

class ApplyGeneric {
    static <A, B> B apply(A value, Function<A, B> mapper) {
        return mapper.apply(value);
    }

    static void demo() {
        Integer length = apply("Java", text -> text.length());
        String label = apply(7, number -> "N-" + number);
    }
}
```

Here:

- The `"Java"` argument supplies type information for `A`.
- The type `Function<A,B>` supplies the target type for the lambda.
- The result and assignment context contribute to inferring `B`.

When **multiple generic overloads** exist, constraints can overlap. Do not assume Java will inspect **all domain semantics inside the lambda body** to pick the right business API, nor rely on cases where the compiler happens to "guess right" in hard-to-explain ways.

A sturdier approach is using **distinct names**, limiting overloads with identical SAM shapes, and placing target types close to where lambdas are declared.

### Expression Result Types and Generics

```java
import java.util.function.Function;

class GenericReturn {
    static void demo() {
        Function<String, Integer> length = s -> s.length();
        Function<String, String> trim = s -> s.trim();
    }
}
```

The two lambdas themselves may look syntactically similar, yet the target type specifies the **expected result type**. If given the wrong type:

```java
// DOES NOT COMPILE: s.length() yields int, incompatible with String.
// Function<String, String> wrong = s -> s.length();
```

The type checker does not ignore incompatibilities merely because the developer wrote a target functional interface.

## 15. Checked Exceptions Are Not a Safe Overload-Selection Trick

`Callable<V>` has the functional method `call() throws Exception`. `Supplier<T>` has `get()`, which **declares no checked exceptions**. This is an important difference in **error-handling contracts**:

```java
import java.io.IOException;
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class ExceptionContract {
    static Callable<String> allowed = () -> {
        throw new IOException("I/O failed");
    };

    // DOES NOT COMPILE: Supplier.get() does not allow
    // throwing a checked IOException directly.
    // static Supplier<String> invalid = () -> {
    //     throw new IOException("I/O failed");
    // };
}
```

However, do not design two overloads with the same SAM shape expecting `throws` alone to let the compiler **disambiguate purely from the lambda body**. Exception checking and overload selection do not work as a simple "try checking exceptions and pick the broader `throws` API" mechanism.

Clear approach:

```java
Callable<String> checked = () -> {
    throw new IOException("I/O failed");
};
```

If `Supplier` is required, the caller must choose an appropriate **way to handle `IOException`**, such as returning a typed error result or wrapping into an intentional unchecked exception at the boundary. Do not use casts to "make checked exceptions disappear."

### Connection to FP: Errors as Values

A functional interface can return `Result<T,E>` or a similar type to represent **expected failures**, instead of forcing callbacks to throw exceptions. However, Java has no standard `Result` matching every FP ecosystem; custom APIs should document type conventions and how both expected failures and programming bugs are handled.

## 16. Compiler Error Diagnostic Map

For a single lambda line, the root cause might be a **missing target**, **incompatible SAM shape**, **return-type mismatch**, or **multiple applicable candidates**.

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `lambda expression needs an explicit target-type` or similar | Lambda sits where no target functional interface exists | Declare a SAM-typed variable, cast, or pass to a clearly typed parameter |
| `reference to ... is ambiguous` | Multiple overloads apply with no unique winner | Create typed variable, cast to exact SAM, or split method names |
| `bad return type in lambda expression` | Lambda body returns a type incompatible with SAM | Fix return value or target type |
| `incompatible parameter types in lambda expression` | Explicit parameter type mismatches SAM | Use the right type; check which overload is targeted |
| `missing return value` / non-value-compatible block | SAM expects a result, yet not all paths return properly | `return` a value or use a `void` target if intended |
| `unreported exception` | Lambda throws a checked exception undeclared by SAM | Catch/translate error, or use a functional interface permitting the exception |
| `name clash` | Overloads share the same signature after type erasure | Redesign method signatures, not just call sites |

Exact wording varies across `javac`, IDEs, and JDK versions. **Reading the list of candidate overloads** is usually more informative than staring only at the underlined line.

Short diagnostic procedure:

1. List **all overloads with the same name** and matching method argument count.
2. For each lambda argument, note its **SAM arity**, parameter types, and return type.
3. Determine whether the lambda body is **void-compatible**, **value-compatible**, or both.
4. Check whether two interfaces have a clear subtype / most-specific relationship.
5. Identify the intended target type per the **domain contract**, and declare it explicitly.
6. If casts are needed at too many call sites, revisit the overload design.

## 17. Practical Case: Action Callbacks vs. Data-Transforming Callbacks

Suppose a library wants users to register two kinds of string behaviors:

- A `Consumer<String>` action that merely **observes/processes** input, discarding any return value.
- A `Function<String,String>` transformer that accepts input and **returns a new string**.

Ambiguity-prone design:

```java
import java.util.function.Consumer;
import java.util.function.Function;

class TextPipeline {
    static void configure(Consumer<String> action) {
        action.accept("  Java  ");
    }

    static void configure(Function<String, String> mapper) {
        System.out.println(mapper.apply("  Java  "));
    }

    static void demo() {
        // DOES NOT COMPILE: String.trim() returns a value
        // and the method call is also a statement expression.
        // configure(s -> s.trim());

        configure((Consumer<String>) s -> s.trim());
        configure((Function<String, String>) s -> s.trim());
    }
}
```

The two calls have **different meanings**:

- Casting to `Consumer`: executes `trim()` yet **discards** the resulting string; if the task truly only calls `trim`, that may be a pointless no-op.
- Casting to `Function`: uses the result of `trim()` as the output string.

If callers miss how the cast changes result handling, the API easily leads to domain bugs.

### Redesigning with Intent-Revealing Names

```java
import java.util.function.Consumer;
import java.util.function.Function;

class BetterTextPipeline {
    static void onText(Consumer<String> action) {
        action.accept("  Java  ");
    }

    static void mapText(Function<String, String> mapper) {
        System.out.println(mapper.apply("  Java  "));
    }

    static void demo() {
        onText(System.out::println);
        mapText(String::trim);
    }
}
```

Method names make the **expected behavior kind** obvious:

- `onText` fits side effects like logging or UI updates.
- `mapText` fits pure **value transformations** like `String::trim`.

The goal is not banning every overload involving functional interfaces, but avoiding identically shaped calls with **two conflicting domain interpretations**.

## 18. Lambdas Do Not Mean Pure Functions, and Overloads Do Not Determine Effects

A lambda is syntax for implementing a functional interface; it **does not turn a callback into a pure function**.

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

class Effects {
    static void demo() {
        AtomicInteger counter = new AtomicInteger();

        Supplier<Integer> next = counter::incrementAndGet;

        System.out.println(next.get()); // 1
        System.out.println(next.get()); // 2
    }
}
```

This is a `Supplier<Integer>`, yet the output depends on mutable state. The same SAM shape `() → Integer` can represent a constant-returning function, clock read, state update, or external service call.

### Variable Capture and Effectively Final

Java lambdas can access local variables from an outer scope when those variables are **final or effectively final**:

```java
import java.util.function.Function;

class Capture {
    static void demo() {
        String prefix = "ID-";
        Function<Integer, String> label =
            number -> prefix + number;

        System.out.println(label.apply(5)); // "ID-5"

        // DOES NOT COMPILE if uncommented:
        // prefix = "USER-";
    }
}
```

This capture rule **does not** turn the whole program immutable. A lambda can still access fields, call methods with side effects, or mutate state of a captured object.

**Connection to overloading:** the target type defines the lambda's **invocation contract** (`Supplier`, `Consumer`, `Function`, etc.), whereas **purity** and **side effects** must be determined from the function body and its dependencies. Two callbacks sharing the same functional type do not necessarily share the same effect semantics.

## 19. Currying, Function Composition, and Target Typing Boundaries

In FP, we often transform functions and compose them:

```java
import java.util.function.Function;

class Composition {
    static void demo() {
        Function<String, String> trim = String::trim;
        Function<String, Integer> length = String::length;

        Function<String, Integer> trimmedLength =
            trim.andThen(length);

        System.out.println(trimmedLength.apply("  Java  ")); // 4
    }
}
```

This style assigns **explicit target types to function values**, avoiding a whole class of ambiguities that arise when passing anonymous lambdas straight into overloaded methods.

A function returning a function (currying) also requires target types at each layer:

```java
import java.util.function.Function;

class Curried {
    static void demo() {
        Function<Integer, Function<Integer, Integer>> add =
            a -> b -> a + b;

        Function<Integer, Integer> addFive = add.apply(5);

        System.out.println(addFive.apply(7)); // 12
    }
}
```

Reading outside-in:

```text
add : Integer → (Integer → Integer)
```

`a` and `b` are inferred from the target type `Function<Integer, Function<Integer,Integer>>`. This shows that **target typing is not purely a hurdle**: it also lets Java express higher-order functions without explicitly typing every lambda parameter.

**Limitation:** the `Function` type does not prove a callback is pure, total, or always terminating. Java can throw exceptions, mutate mutable data, and perform I/O. Pure composition laws must be applied under appropriate semantic assumptions.

## 20. Design Trade-offs: Convenient Overloads vs. Clear APIs

Overloading is useful when variants share closely related meaning and have **clearly distinct parameter types**. Yet when overloads accept multiple functional interfaces with similar SAMs, short call syntax can carry high comprehension and maintenance costs.

| Option | Pros | Risks |
| --- | --- | --- |
| Overloads differing in SAM arity | Usually easy to select via lambda parameter count | Requires tracking both method-call arity and lambda arity |
| Overloading `Supplier`/`Callable` | Shared name for value-returning actions | Zero-parameter lambdas returning the same type are often ambiguous |
| Overloading `Consumer`/`Function` | Shared name for action and transformation | Method invocations can be both void- and value-compatible |
| Casting to SAM at call site | Quick fix, explicit target | Many casts add noise and may hide discarded results |
| Explicitly typed intermediate variable | Readable, easy to test callback | Extra declaration line |
| Distinct API names (`onX`, `mapX`) | Clear behavior, lambda/method-reference friendly | More method names |
| Unified generic API | Fewer overloads, reusable | Requires well-designed type constraints |

**Practical guidelines:**

- Prefer **intent-revealing names** when overloads perform distinct behaviors such as consuming (`Consumer`) vs. transforming (`Function`).
- When using a complex lambda repeatedly, **declare a typed variable** first and pass it to the API.
- Use **block-body lambdas** to clarify `return`/`void`, without confusing that with solving every ambiguity.
- Only cast to a functional interface when you have chosen the right contract, never to silence genuine type errors.
- Consider API compatibility when adding new overloads: a lambda call that **previously compiled** can become **ambiguous** after introducing a new overload.

### Warning on Adding New Overloads

Suppose version 1 of a library has:

```java
static void submit(Supplier<String> source) { ... }
```

A client calls:

```java
submit(() -> "text");
```

If a later version adds:

```java
static void submit(Callable<String> source) { ... }
```

existing client source code **may stop compiling** upon recompilation because both target types apply with no unique winner. This is an important **source compatibility** hazard when maintaining Java libraries. Already-compiled binaries have different linkage rules from whether source code will recompile cleanly.

## 21. Self-Check Exercises and Solutions

### Exercise 1 — Is There a Target Type Yet?

Given:

```java
// A
Function<Integer, Integer> inc = x -> x + 1;

// B
var inc2 = x -> x + 1;
```

**Question:** Which line is valid in Java supporting `var`?

**Answer:** A is valid because `Function<Integer,Integer>` supplies the target type. B fails to compile because `var` does not create a target functional interface for the lambda.

### Exercise 2 — Distinguishing `Runnable` and `Consumer`

```java
static void register(Runnable task) {}
static void register(Consumer<String> action) {}

register(() -> System.out.println("start"));
register(text -> System.out.println(text));
```

**Answer:** The first call selects `Runnable` because the lambda takes zero parameters. The second selects `Consumer<String>` because the lambda takes one parameter; SAM parameter count distinguishes them.

### Exercise 3 — `Supplier` or `Callable`?

```java
static void select(Supplier<String> supplier) {}
static void select(Callable<String> callable) {}

// select(() -> "abc");
```

**Answer:** The commented call is ambiguous: both SAMs are zero-parameter functions returning `String`. Fix by declaring `Supplier<String> supplier = () -> "abc"; select(supplier);` or explicitly casting `(Callable<String>) () -> "abc"` depending on the contract you want.

### Exercise 4 — Why Does an Expression-Body Lambda Cause Ambiguity?

```java
static void process(Consumer<String> action) {}
static void process(Function<String, Integer> mapper) {}

// process(s -> s.length());
```

**Answer:** `s.length()` is a method invocation returning `int` and is also a statement expression. It can be used in `Consumer` (discarding the result) or `Function` (returning `Integer` via boxing).

### Exercise 5 — Fixing with a Block Body

Write one lambda targeting the `Consumer<String>` overload and one targeting `Function<String,Integer>` without using casts, calling `length()`.

**Answer:**

```java
process(s -> { s.length(); });       // Consumer.
process(s -> { return s.length(); }); // Function.
```

The first discards the result and completes normally; the second returns a value.

### Exercise 6 — Does `return` (or Block Form) Always Help?

```java
// process(s -> {
//     throw new IllegalStateException("bad");
// });
```

**Answer:** No. A block that only `throw`s cannot complete normally and is compatible with both `void` SAMs and value-returning SAMs. Choose an explicit target type via a cast or intermediate variable.

### Exercise 7 — Selecting Explicit Input Types

```java
static void choose(IntUnaryOperator op) {}
static void choose(Function<String, Integer> fn) {}
```

**Question:** Which two lambdas clearly express intent to call the first and second overloads?

**Answer:**

```java
choose((int x) -> x + 1);
choose((String s) -> s.length());
```

Explicit parameter types supply information distinguishing two SAMs with different input types.

### Exercise 8 — Why Is Casting to `Object` Not Enough?

```java
Object value = () -> 1;
```

**Answer:** Fails to compile because `Object` is not a target functional interface. You must target the lambda to a SAM first, e.g., `Object value = (Supplier<Integer>) () -> 1;`.

### Exercise 9 — Distinguishing Source and Binary Compatibility

A library initially has `register(Supplier<String>)`, then adds overload `register(Callable<String>)`. What can happen to old source code `register(() -> "hello")`?

**Answer:** Upon recompilation, the call can become ambiguous. That is a **source compatibility** risk of the new overload, even though older compiled binaries already linked against the original signature may continue invoking that signature if other linkage conditions hold.

### Exercise 10 — Does a SAM Type Guarantee a Pure Function?

```java
AtomicInteger counter = new AtomicInteger();
Supplier<Integer> value = counter::incrementAndGet;
```

**Answer:** No. `Supplier<Integer>` only specifies the calling shape `() → Integer`. Each call mutates `counter`, so the output depends on external state, not a pure function.

### Exercise 11 — Why Does Erasure Forbid Two Overloads?

```java
static void use(Function<String, Integer> f) {}
static void use(Function<Integer, String> f) {}
```

**Answer:** Both signatures erase to parameter `Function`, causing a name clash. The issue lies in the **method declarations** and cannot be fixed by casting lambdas at call sites.

### Exercise 12 — Fixing the API at the Design Level

An API has `configure(Consumer<String>)` and `configure(Function<String,String>)`, frequently needing casts when passing `String::trim`. Propose a design reducing ambiguity.

**Suggested Answer:** Use two names such as `onText(Consumer<String>)` and `mapText(Function<String,String>)`. The API names distinguish effectful handling from value transformation. You can keep old overloads for transitional compatibility while recommending the new API for new code.

## 22. Checklist When Dealing with Overloads and Lambdas in Java

Before adding an overload or fixing a compile error, ask yourself:

1. **Does the lambda have a target type yet?** Is it in a variable, method parameter, `return`, or cast?
2. **Which overloads exist?** List all candidates matching name and argument count.
3. **What is each SAM's arity?** Zero-parameter, single-parameter, or multi-parameter lambda?
4. **What are each SAM's parameter types?** Are they distinct enough for explicit lambda parameter types to separate them?
5. **Is the lambda body void-compatible or value-compatible?** Is it a value-returning statement expression?
6. **Does the lambda block complete normally or `return` a value?** Is there a `throw`-only block making both shapes valid?
7. **Do the result type and exceptions match?** Are boxing/unboxing, generic inference, or checked exceptions involved?
8. **Does a method reference have multiple target methods?** Would assigning to a SAM-typed variable clarify it?
9. **Are the overloads valid after type erasure?** Do they differ only in generic type arguments or return types?
10. **Is casting used for the right purpose?** Is it providing a target type to a lambda, or forcing an object to an incompatible interface at runtime?
11. **Where do purity and side effects lie?** A SAM only describes call shape; it does not prove a callback avoids logging, reading state, or throwing errors.
12. **Is the API durable?** Could adding a new overload make old lambda call sites ambiguous when recompiled?
13. **Would method names be clearer than casts?** For `Consumer` and `Function` with distinct semantics, splitting `onX`/`mapX` is often worth considering.

**Key takeaway:** a lambda in Java is a **target-typed expression**, not a "generic function object" whose type infers itself in every context. Overload resolution depends on **compile-time applicability and method specificity**; SAMs with matching shapes or lambdas that are both `void`-compatible and value-compatible can make calls **ambiguous**. Assigning lambdas to typed variables, casting appropriately, clarifying `return` via block bodies, and designing APIs with intent-revealing names are reliable remedies. When learning FP thinking, also remember that **picking the right functional interface does not prove a function is pure or side-effect-free**.
