# Functional Interfaces and the `@FunctionalInterface` Annotation

In Java 27, a **functional interface** is an interface that represents a behavioral contract that can be implemented with a **lambda expression** or a **method reference**. Instead of forcing callers to create a class just to define a small operation such as filtering, transforming, checking, or handling an event, an API can accept a value carrying that behavior.

For example, a method that filters a list only needs to know how to test each element:

```java
import java.util.List;
import java.util.function.Predicate;

List<String> languages = List.of("Java", "Go", "Kotlin");
Predicate<String> longerThanThree = s -> s.length() > 3;

List<String> selected = languages.stream()
        .filter(longerThanThree)
        .toList();

System.out.println(selected); // [Java, Kotlin]
```

`Predicate<String>` is a functional interface with a single core operation, `boolean test(String value)`. The lambda `s -> s.length() > 3` provides the implementation for that behavior.

This lesson belongs to the **Lambdas and Functional Interfaces** chapter of the **JAVA_VERSION_JAVA27 – Java 27 and Related Knowledge** module. The content is based on the rules that still apply in Java SE 27, focusing on the definition of functional interfaces, the role of the `@FunctionalInterface` annotation, using lambdas/method references, and safe API design. No preview features need to be enabled to use these features.

## 1. What is a functional interface?

According to the Java Language Specification (JLS) 9.8, a functional interface is an interface that is **not declared `sealed`** and has **one abstract method in terms of its functional contract**, after applying the rules for `public` methods of `Object` and inherited methods with equivalent signatures.

A minimal example:

```java
@FunctionalInterface
interface TextRule {
    boolean test(String value);
}
```

This is a **Single Abstract Method interface (SAM)**. In Java, a method without a body in a regular interface is implicitly `public abstract` unless declared otherwise. Therefore, `TextRule` describes a single operation:

```text
Input: String
         |
         v
    test(String)
         |
         v
Output: boolean
```

That contract can be implemented with a lambda:

```java
TextRule nonBlank = text -> text != null && !text.isBlank();

System.out.println(nonBlank.test("Java")); // true
System.out.println(nonBlank.test("   "));  // false
```

The key point is that **a functional interface is still an ordinary Java interface**. It can be implemented by a class, a lambda, or a compatible method reference. A lambda does not declare a new method; it provides an implementation for the functional method required by the interface.

## 2. Rules for counting abstract methods: do not just count lines of code

Saying "a functional interface has exactly one abstract method" is a helpful rule of thumb, but you must understand which methods count and how inheritance is handled.

| Member kind | Counts as a functional abstract method? | Notes |
| --- | --- | --- |
| An `abstract` method not matching a public method of `Object` | **Yes** | For example `boolean test(T value)` |
| A `default` method with a body | No | Provides shared behavior for implementations |
| A `static` method in the interface | No | Invoked via the interface name, not the instance contract |
| A `private` method in the interface | No | Has a body, serves as an internal helper for the interface |
| `boolean equals(Object)` matching a public method of `Object` | No | Does not increase the SAM count |
| Two inherited abstract methods with equivalent signatures and compatible return types | Can count as a single contract | Must satisfy subsignature and return-type-substitutability rules |
| A new abstract method with a different, non-equivalent signature | Yes | Usually makes the interface no longer functional |

### 2.1. `default`, `static`, and `private` methods do not break SAM

```java
import java.util.Objects;

@FunctionalInterface
interface MessageRule {
    boolean test(String text); // One SAM

    default boolean testTrimmed(String text) {
        return test(normalize(text));
    }

    static MessageRule minLength(int length) {
        if (length < 0) {
            throw new IllegalArgumentException("Negative length");
        }
        return text -> text != null && text.length() >= length;
    }

    private static String normalize(String text) {
        return Objects.requireNonNull(text, "text").strip();
    }
}
```

`MessageRule` is still a functional interface even though four methods are declared. Only `test` is an abstract instance method requiring an implementation; `default` has a body, `static` has a body, and `private static` also has a body.

Usage:

```java
MessageRule rule = MessageRule.minLength(3);
System.out.println(rule.testTrimmed("  Java  ")); // true
System.out.println(rule.testTrimmed(" Go "));     // false
```

A condition worth remembering: `private` interface methods must have an implementation; they cannot be public abstract methods meant for callers to implement. Both private interface methods and default methods are stable in modern Java; they do not turn an interface into a class.

### 2.2. Public `Object` methods are not counted

This example is still valid:

```java
@FunctionalInterface
interface Matcher {
    boolean matches(String text);

    boolean equals(Object other);
}

Matcher containsJava = text -> text.contains("Java");
```

`equals(Object)` has a signature matching a public instance method of `Object`, so it is not counted as a second functional behavior. Similarly, declarations corresponding to `hashCode()` or `toString()` do not increase the SAM count.

By contrast, non-public methods of `Object`, such as `clone()`, are **not** included in this exception. If a public interface adds `Object clone()` as an abstract method alongside `test()`, that interface is no longer a functional interface.

### 2.3. Inheriting two declarations that represent a single behavior

Two superinterfaces can both describe the same method:

```java
interface TaskA {
    void execute();
}

interface TaskB {
    void execute();
}

@FunctionalInterface
interface CombinedTask extends TaskA, TaskB {
}

CombinedTask task = () -> System.out.println("done");
task.execute(); // done
```

Even though `CombinedTask` inherits two `execute()` declarations, they share the same signature and express a single method to implement. When signatures are not completely identical, the JLS also considers **subsignature** and *return-type-substitutability*.

Example with covariant return types:

```java
interface GeneralSource {
    CharSequence read();
}

interface StringSource {
    String read();
}

@FunctionalInterface
interface UnifiedSource extends GeneralSource, StringSource {
}

UnifiedSource source = () -> "Java 27";
String text = source.read();
```

`String` is a subtype of `CharSequence`, so the declaration returning `String` satisfies both contracts. However, if two inherited methods have incompatible return types, the interface may fail to compile or fail to satisfy the functional interface rules. Do not simply count lines containing the `abstract` keyword.

## 3. Which interfaces are **not** functional interfaces?

### 3.1. No SAM

```java
interface Marker {
    // No functional abstract method
}
```

`Marker` can be an ordinary marker interface, but it is not a functional interface. Applying `@FunctionalInterface` to it causes a compile-time error.

An interface declaring only `boolean equals(Object value);` also has no SAM because that method belongs to the public methods of `Object` and is not counted.

### 3.2. Having two independent abstract methods

```java
interface Operation {
    void start();
    void stop();
}
```

`start()` and `stop()` have different signatures, so the entire `Operation` interface cannot be implemented by a single lambda. The `@FunctionalInterface` annotation is invalid on such an interface.

### 3.3. Declared `sealed`

In the Java SE 27 JLS, an interface **declared `sealed` is not a functional interface**, even if it has only one abstract method:

```java
sealed interface RestrictedAction permits SaveAction {
    void execute();
}

final class SaveAction implements RestrictedAction {
    @Override
    public void execute() {
        System.out.println("saved");
    }
}
```

`RestrictedAction` restricts its direct implementation types. You cannot place `@FunctionalInterface` on this `sealed` interface, nor can you use a lambda as an instance of it. If you need to accept a lambda, use a non-`sealed` functional interface to describe the callback, and pass that callback into the hierarchy if needed.

## 4. What is the role of the `@FunctionalInterface` annotation?

`java.lang.FunctionalInterface` is a built-in annotation in `java.lang`. It declares **design intent**: this interface must maintain a valid functional contract.

```java
@FunctionalInterface
public interface PriceRule {
    boolean allowed(long priceCents);
}
```

The compiler checks whether the interface meets the definition of a functional interface. If someone later adds an independent abstract method:

```java
@FunctionalInterface
interface PriceRule {
    boolean allowed(long priceCents);
    // String description(); // If uncommented, compile-time error
}
```

The check happens **at compile time**, helping detect changes early that would break the SAM contract callers rely on.

### 4.1. The annotation is not required for lambdas to work

```java
interface Adder {
    int add(int left, int right);
}

Adder adder = (left, right) -> Math.addExact(left, right);
System.out.println(adder.add(2, 3)); // 5
```

`Adder` is still a functional interface even without `@FunctionalInterface`. Conversely, the annotation **cannot force** an interface with two independent abstract methods to become a functional interface.

**Recommendation:** use `@FunctionalInterface` for application- or library-designed interfaces genuinely intended to serve as a public SAM. It both communicates intent to readers and forces the compiler to guard the contract structure.

### 4.2. Scope and retention of the annotation

In Java SE 27, `@FunctionalInterface` is declared with the meta-annotations `@Target(TYPE)`, `@Retention(RUNTIME)`, and `@Documented`.

- It can be placed on a **valid interface declaration**, not on a method, regular class, or lambda itself.
- The annotation metadata is visible via reflection at runtime because its retention is `RUNTIME`.
- Its **primary purpose** remains compile-time validation. It does not make the JVM pick a different method, does not alter access permissions, and does not enable any special runtime execution mechanism when calling a lambda.

You do not need to inspect this annotation with reflection to decide whether an interface can be used with a lambda. That is the responsibility of the type system and compiler under JLS rules.

## 5. SAM and lambda target typing

A lambda does not carry a fixed class or functional interface solely from its syntax. Java determines the **target type** from context and checks the lambda body against the SAM's corresponding **function type**.

For example:

```java
import java.util.function.*;

Predicate<String> nonEmpty = text -> !text.isEmpty();
Function<String, Integer> length = text -> text.length();
Consumer<String> printer = text -> System.out.println(text);
Supplier<String> greeting = () -> "Hello";
Runnable job = () -> System.out.println("Running");
```

The same general lambda syntax takes its meaning from the target type:

| Target type | SAM | Matching lambda form |
| --- | --- | --- |
| `Predicate<String>` | `boolean test(String)` | `text -> !text.isBlank()` |
| `Function<String, Integer>` | `Integer apply(String)` | `text -> text.length()` |
| `Consumer<String>` | `void accept(String)` | `text -> System.out.println(text)` |
| `Supplier<String>` | `String get()` | `() -> "hello"` |
| `Runnable` | `void run()` | `() -> doWork()` |

The lambda's parameter types and result type must conform to the SAM (including type compatibility, boxing/unboxing, and checked exception rules).

### 5.1. Lambdas require a suitable target type

Common contexts that provide a target type:

```java
// Assignment context
Predicate<String> present = s -> s != null;

// Method invocation argument context
List<String> values = List.of("Java", "Go", "Kotlin");
List<String> result = values.stream()
        .filter(s -> s.length() > 2)
        .toList();

// Cast context
Object action = (Runnable) () -> System.out.println("Run");
```

You cannot write:

```java
// var action = () -> System.out.println("Run"); // Compile-time error
```

`var` does not on its own supply enough target-type information for a standalone lambda. The valid approach is to declare the target interface first:

```java
Runnable action = () -> System.out.println("Run");
var copy = action; // Valid: the type of the expression action is already known
```

### 5.2. Matching parameter count, return type, and body

```java
@FunctionalInterface
interface Difference {
    long between(long left, long right);
}

Difference difference = (left, right) -> left - right;
System.out.println(difference.between(9, 4)); // 5
```

A lambda for `Difference` must take **two parameters** and return a value compatible with `long`. A lambda with zero or one parameter does not match.

With a block body, a `return` statement is needed on execution paths that produce a result:

```java
Difference checked = (left, right) -> {
    long result = Math.subtractExact(left, right);
    return result;
};
```

For a `void` SAM, the lambda can consist of statements that do not return a value:

```java
Consumer<String> log = text -> {
    String cleaned = text.strip();
    System.out.println(cleaned);
};
```

A lambda does not execute its body immediately when created; the body runs only when the functional interface method is invoked (directly or indirectly by an API).

## 6. Method references and constructor references also use SAMs

In addition to lambdas, Java supports the `::` syntax to refer to a matching method or constructor:

```java
import java.util.ArrayList;
import java.util.function.*;

Function<String, Integer> length = String::length;
Consumer<String> log = System.out::println;
Supplier<ArrayList<String>> create = ArrayList::new;

System.out.println(length.apply("Java")); // 4
log.accept("hello");                     // hello
ArrayList<String> list = create.get();   // A new ArrayList
```

Three forms in the example:

1. `String::length`: reference to an instance method of an object that will be passed in when `Function.apply` is called.
2. `System.out::println`: reference to a method on a specific receiver object.
3. `ArrayList::new`: constructor reference, used as a factory for creating objects.

A method reference is checked for compatibility against the **target functional interface**, not merely by method name. When a method is overloaded, the compiler must select the appropriate overload using the target type and type inference rules.

When the implementation simply forwards directly to an existing method, `::` is often more concise than a lambda; when conditions, multiple steps, or error handling/logging are needed, a lambda is usually clearer.

## 7. Standard functional interfaces to know in Java 27

Before creating a new interface, check the standard types available in `java.util.function` and related packages.

| Interface | Primary SAM | Use case |
| --- | --- | --- |
| `Runnable` | `void run()` | Action taking no parameters and returning no result |
| `Callable<V>` | `V call() throws Exception` | Task returning a result, allowing checked exceptions |
| `Supplier<T>` | `T get()` | Supplying/lazily creating a value |
| `Consumer<T>` | `void accept(T)` | Accepting and processing a value |
| `BiConsumer<T,U>` | `void accept(T,U)` | Processing two values |
| `Predicate<T>` | `boolean test(T)` | Testing a condition |
| `BiPredicate<T,U>` | `boolean test(T,U)` | Testing two values |
| `Function<T,R>` | `R apply(T)` | Transforming `T` into `R` |
| `BiFunction<T,U,R>` | `R apply(T,U)` | Transforming two arguments into a result |
| `UnaryOperator<T>` | `T apply(T)` | Transforming a `T` into a `T` |
| `BinaryOperator<T>` | `T apply(T,T)` | Combining two values of the same type |
| `Comparator<T>` | `int compare(T,T)` | Defining sort order |

`Runnable` is in `java.lang`; `Callable` is in `java.util.concurrent`; `Comparator` is in `java.util`; the `Supplier`/`Consumer`/`Predicate`/`Function` interfaces belong to `java.util.function`.

Example using standard APIs:

```java
import java.util.List;
import java.util.function.*;

Predicate<String> nonBlank = text -> !text.isBlank();
Function<String, String> normalize = String::strip;
UnaryOperator<String> uppercase = String::toUpperCase;
BinaryOperator<Integer> max = Integer::max;

List<String> result = List.of(" Java ", " ", " Go ")
        .stream()
        .map(normalize)
        .filter(nonBlank)
        .map(uppercase)
        .toList();

System.out.println(result);    // [JAVA, GO]
System.out.println(max.apply(3, 8)); // 8
```

### 7.1. Primitive specializations

For primitive data and computation-heavy tasks, consider specialized functional interfaces such as `IntPredicate`, `IntConsumer`, `IntSupplier`, `IntUnaryOperator`, `ToIntFunction<T>`, `LongUnaryOperator`, or `DoubleUnaryOperator`.

```java
import java.util.function.IntPredicate;
import java.util.function.IntUnaryOperator;

IntPredicate even = n -> n % 2 == 0;
IntUnaryOperator twice = n -> Math.multiplyExact(n, 2);

System.out.println(even.test(8));        // true
System.out.println(twice.applyAsInt(7)); // 14
```

These types avoid representing every primitive calculation with `Integer`/`Long`/`Double` wrapper objects and can reduce unnecessary boxing/unboxing. Do not define a custom `@FunctionalInterface` identical to a standard type when no domain-specific contract is needed.

## 8. When should you create a custom functional interface?

Create a custom type when **domain name and contract** matter more than merely describing input/output shape. An interface named `EligibilityRule` can communicate requirements better than `Predicate<Customer>` if the codebase needs an abstraction with its own documentation, combinator methods, and error conventions.

Example of a composable string validation rule:

```java
import java.util.Objects;

@FunctionalInterface
interface TextRule {
    boolean test(String value);

    default TextRule and(TextRule other) {
        Objects.requireNonNull(other, "other");
        return value -> test(value) && other.test(value);
    }

    static TextRule minimumLength(int minLength) {
        if (minLength < 0) {
            throw new IllegalArgumentException("Negative minimum length");
        }
        return value -> value != null && value.length() >= minLength;
    }
}
```

Usage:

```java
TextRule nonBlank = s -> s != null && !s.isBlank();
TextRule longEnough = TextRule.minimumLength(3);
TextRule valid = nonBlank.and(longEnough);

System.out.println(valid.test("Java")); // true
System.out.println(valid.test("Go"));   // false
System.out.println(valid.test(null));   // false
```

Because `and` uses the `&&` operator, the second rule is evaluated only when the first rule returns `true`. This can be useful for expensive checks, though the API should clearly document evaluation order and **short-circuiting** if that affects results or side effects.

When defining a custom functional interface, clearly specify:

- Meaning of the method name and return value: does `true` mean "valid", "allowed", or "matched"?
- `null` policy: reject with `false` or throw an exception?
- Are checked exceptions permitted?
- Must repeated invocations be idempotent/thread-safe?
- Do default methods preserve the semantics of the underlying SAM?

## 9. Generic functional interfaces and functional method types

A functional interface can be parameterized with generics:

```java
@FunctionalInterface
interface Converter<T, R> {
    R convert(T input);
}

Converter<String, Integer> length = String::length;
Converter<Integer, String> render = Object::toString;

System.out.println(length.convert("Java")); // 4
System.out.println(render.convert(27));      // 27
```

The type `Converter<String, Integer>` has the corresponding function type `(String) -> Integer`. The type `Converter<Integer, String>` has the function type `(Integer) -> String`. Generic type parameters at the **interface level** are replaced by type arguments at the use site.

### 9.1. Generic SAM vs. generic abstract method

For instance, the following declaration satisfies the criterion of **a single abstract method**:

```java
@FunctionalInterface
interface GenericIdentity {
    <T> T identity(T value);
}
```

However, a regular lambda **cannot** be used to implement a function type whose **SAM itself declares type parameters**; JLS 15.27.3 requires a lambda's function type to have no type parameters. A normal implementing class can implement such a generic abstract method.

If the goal is simply to transform a type `T` already known at the call site, designing with an interface-level type parameter is usually much easier to use with lambdas:

```java
@FunctionalInterface
interface Identity<T> {
    T identity(T value);
}

Identity<String> identity = value -> value;
```

This is the difference between a **functional interface declaration** and whether a **specific functional interface type** can serve as the target of a lambda.

### 9.2. Wildcards make callbacks more flexible

For example, a list-filtering API can accept a predicate operating on a supertype of `T`:

```java
import java.util.List;
import java.util.function.Predicate;

static <T> List<T> select(
        List<T> values, Predicate<? super T> rule) {
    return values.stream().filter(rule).toList();
}

Predicate<CharSequence> hasText = s -> !s.isEmpty();
List<String> result = select(List.of("A", "BC"), hasText);
```

`Predicate<? super T>` fits because the predicate **consumes** `T` values. In transformation APIs, the pattern `Function<? super T, ? extends R>` expresses both the input-consuming side and the output-producing side.

However, do not turn every API into hard-to-read wildcards. If a callback takes and returns the same type, or multiple parameters must be tied together, use a named type parameter to express that constraint clearly.

## 10. Checked exceptions and the SAM contract

A functional method can declare a `throws` clause. This directly affects which checked exceptions a lambda body or method reference is permitted to throw.

For example:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

@FunctionalInterface
interface PathReader {
    String read(Path path) throws IOException;
}

PathReader reader = Files::readString;
```

`Files.readString(Path)` can throw `IOException`; because `PathReader.read` declares `throws IOException`, this method reference is compatible.

By contrast, `Function<Path, String>` has SAM `apply`, which **does not** declare any checked exceptions:

```java
// Function<Path, String> reader = Files::readString;
// Compile error: checked IOException is not declared by Function.apply
```

You can handle the checked exception inside the lambda, or use a functional interface with an appropriate `throws` clause. Avoid arbitrarily catching an exception and returning `null` or ignoring the error, as that hides I/O failures and can break the contract.

For tasks using `Callable<V>`, the SAM `V call() throws Exception` allows checked exceptions. However, `Callable` has a broader contract and is typically tied to result-producing tasks; it is not always a good substitute for an interface carrying specific domain semantics.

## 11. Lambda capture: local variables must be final or effectively final

A lambda can reference local variables from the enclosing scope. Those variables must be `final` or **effectively final** (assigned in such a way that they are never reassigned after their value is established).

```java
int minimum = 3;
Predicate<String> enough = s -> s.length() >= minimum;

System.out.println(enough.test("Java")); // true

// minimum = 5; // If uncommented: error because minimum is no longer effectively final
```

This rule does not mean every object referenced by a lambda is immutable:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> messages = new ArrayList<>();
Consumer<String> save = value -> messages.add(value);

save.accept("first");
save.accept("second");
System.out.println(messages); // [first, second]
```

The variable `messages` is not reassigned, yet the **contents of the list** still change. This introduces side effects and requires careful consideration when callbacks run concurrently or are invoked multiple times.

### 11.1. Lambdas do not guarantee thread safety or single execution

An API accepting `Runnable`, `Consumer`, or `Predicate` may invoke the callback once, multiple times, zero times, or on another thread depending on the API's contract. A lambda is only a way to provide an implementation of a functional method; it does **not** itself define concurrency or retry policies.

If a callback updates shared state, synchronize appropriately or use immutable data / thread-safe approaches. In Stream pipelines, prefer transformations with minimal side effects, especially when considering parallel streams.

### 11.2. `this` and lambda object identity

Inside a lambda, `this` refers to the **enclosing instance** according to Java's lexical scoping rules, not a separate `this` representing a new anonymous class. This is a notable difference when migrating code from anonymous classes to lambdas.

Furthermore, do not rely on a lambda's generated class name, `==`, `System.identityHashCode`, or object monitor for business logic. Java does not promise that each evaluation of a lambda produces a brand-new object; instance details may be reused by the runtime.

## 12. Functional interfaces and method overloading

If multiple overloads accept different functional interfaces, a lambda may lack a sufficiently clear target type or require the compiler to inspect body shape and return type further:

```java
import java.util.function.Consumer;
import java.util.function.Function;

static void applyText(Consumer<String> action) {
    action.accept(" Java ");
}

static void applyText(Function<String, String> transform) {
    System.out.println(transform.apply(" Java "));
}
```

Passing values with an explicit target type:

```java
Function<String, String> trim = String::strip;
applyText(trim);

Consumer<String> print = System.out::println;
applyText(print);
```

When passing a lambda directly as an argument, do not guess overload selection solely from method names or assume every lambda matching the input type can be used. When the compiler reports an ambiguous overload, assign the lambda to a variable of a specific functional interface type, use an appropriate cast, or design the API with more distinct method names.

A SAM signature includes **parameter count, parameter types, return type, and compatible `throws` clauses**. The `@FunctionalInterface` annotation plays no part in "prioritizing" one overload over another.

## 13. Common mistakes

| Assumption / Practice | Why it is wrong | How to handle it |
| --- | --- | --- |
| "There is one method in source so it must be functional" | Inheritance and `Object` methods have special rules | Evaluate all effective abstract methods per JLS 9.8 |
| "`@FunctionalInterface` is required to use lambdas" | The annotation is optional | Use the annotation to protect design intent |
| "Adding the annotation turns a two-SAM interface into one SAM" | The compiler reports an error | Keep only one valid abstract contract |
| "Having a `default` method makes it non-functional" | `default` has a body and is not counted as a SAM | Use default methods for shared behavior |
| "`equals(Object)` is a second SAM" | Public `Object.equals` is excluded from the count | Consider only functional abstract methods |
| "A single-method `sealed interface` still accepts lambdas" | JLS 9.8 excludes `sealed` interfaces | Use a non-sealed callback interface |
| "Lambdas always infer their type with `var`" | Lambdas need a target functional interface | Declare `Predicate<T>`, `Runnable`, etc. |
| "Any method reference matches any SAM with the same parameter count" | Parameter/return types and checked exceptions also matter | Check the method signature and target type |
| "A lambda executes immediately when assigned" | The body runs only when the SAM is called | Distinguish creating a callback from invoking it |
| "A lambda always allocates a new object" | The runtime may reuse instances | Do not rely on lambda identity |
| "Swallow checked exceptions so a method fits `Function`" | Hides errors and breaks error-handling contracts | Use a `throws`-capable SAM or explicit error handling |
| "A lambda can freely mutate captured local variables" | Captured locals must be final/effectively final | Keep local values stable; manage mutable state separately |
| "`Predicate`/`Consumer` are inherently thread-safe" | Callbacks can contain side effects | Follow the invocation contract and synchronize when needed |
| "Create a new interface for every lambda" | Duplicates standard APIs and adds unnecessary types | Prefer `java.util.function` when expressive enough |

## 14. Runnable example: combining SAM, default, static, and method references

Create a file `Demo.java` with the following content. The example uses **a nested functional interface** to keep the code self-contained, safe inputs, and no external framework dependencies.

```java
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

public class Demo {
    @FunctionalInterface
    interface TextRule {
        boolean test(String value);

        default TextRule and(TextRule other) {
            Objects.requireNonNull(other, "other");
            return value -> test(value) && other.test(value);
        }

        static TextRule minimumLength(int length) {
            if (length < 0) {
                throw new IllegalArgumentException("Negative length");
            }
            return value -> value != null && value.length() >= length;
        }

        default boolean testTrimmed(String value) {
            return test(normalize(value));
        }

        private static String normalize(String value) {
            return Objects.requireNonNull(value, "value").strip();
        }
    }

    public static void main(String[] args) {
        TextRule nonBlank =
                value -> value != null && !value.isBlank();
        TextRule longEnough = TextRule.minimumLength(3);
        TextRule valid = nonBlank.and(longEnough);

        List<String> values =
                List.of("Java", " ", "Go", "Kotlin");

        List<String> accepted = values.stream()
                .filter(valid::test)
                .toList();

        System.out.println(accepted); // [Java, Kotlin]
        System.out.println(valid.testTrimmed("  Java  ")); // true
        System.out.println(valid.testTrimmed(" Go "));     // false

        Function<String, Integer> length = String::length;
        System.out.println(length.apply("Java")); // 4
    }
}
```

Compile and run with JDK 27:

```shell
javac Demo.java
java Demo
```

Points to observe:

1. `@FunctionalInterface` is placed on `TextRule`; `test` is the sole SAM.
2. `and` and `testTrimmed` are `default` methods; `minimumLength` is `static`; `normalize` is `private static` — none of them add abstract methods.
3. `nonBlank` is a lambda implementing `test`. `valid` is the result of a default method returning a new lambda.
4. `valid::test` is a method reference used as `Predicate<? super String>` for `Stream.filter`.
5. `String::length` is a method reference used as `Function<String,Integer>`.
6. `Stream.toList()` returns an unmodifiable list; the example only prints the result and does not attempt to add elements.

## 15. Checklist when designing functional interfaces in an application

1. **Is there genuinely a single abstract behavioral contract?** Account for inherited methods and exclude public `Object` methods per the JLS.
2. **Is the interface declared `sealed`?** If so, do not use it as a functional interface.
3. **Has `@FunctionalInterface` been added to custom SAMs?** The annotation catches accidental edits that break the contract.
4. **Does the standard API already offer a suitable type?** Check `Predicate`, `Function`, `Supplier`, `Consumer`, `Runnable`, `Callable`, and their primitive variants.
5. **Does the SAM name clearly state the business meaning?** For example, `isEligible` or `validate` can be clearer than a generic `apply` in a domain API.
6. **Do input/output/generics match the target type?** Especially when method references are overloaded or wildcards are used.
7. **Are checked exceptions clearly expressed in the SAM?** Do not force an I/O callback into `Function` by swallowing errors.
8. **How is `null` handled?** Choose whether to return a value, throw an exception, or require non-null under an explicit contract.
9. **Are there side effects?** If so, specify invocation count, call order, retry behavior, and concurrency expectations.
10. **Do default methods preserve semantics?** Especially for `and`, `or`, `negate`, chaining, and short-circuiting.
11. **Is anything relying on lambda identity or class names?** If so, redesign to depend on data and contracts rather than runtime details.
12. **Are basic behavior and failure cases tested?** Separate tests for the callback and tests for the API invoking the callback when appropriate.

## 16. Summary

A **functional interface** is Java's way of representing a behavioral contract that can serve as the target type for lambdas and method references. The exact definition goes beyond "counting one `abstract` line": you must account for inherited methods, exclude matching public `Object` methods, and ensure the interface is **not `sealed`**.

**`@FunctionalInterface`** is the recommended annotation for interfaces intentionally designed as SAMs. It is **not required** for lambdas to work and adds no runtime semantics to lambdas; its main value is letting the compiler verify the contract as code evolves.

In Java 27, prefer standard interfaces like `Predicate`, `Function`, `Consumer`, and `Supplier` for common callbacks. Create a custom interface when you need to convey domain meaning, error rules, or explicit composition behavior. A good API makes **target type, inputs/outputs, exceptions, and side effects** explicit rather than merely trying to write the shortest lambda.

## References

- [Java Language Specification, Java SE 27 — JLS 9.8 Functional Interfaces](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.8) — definition of functional interfaces, `Object` method exceptions, inheritance, and `sealed` restrictions.
- [Java Language Specification, Java SE 27 — JLS 9.9 Function Types](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.9) — function types and parameter, return type, and `throws` constraints.
- [Java Language Specification, Java SE 27 — JLS 9.6.4.9 @FunctionalInterface](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.6.4.9) — compile-time annotation checking.
- [Java Language Specification, Java SE 27 — JLS 15.27 Lambda Expressions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.27) — syntax, target typing, captured variables, and runtime evaluation.
- [Java Language Specification, Java SE 27 — JLS 15.13 Method Reference Expressions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.13) — method and constructor references.
- [FunctionalInterface (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/FunctionalInterface.html) — `@Target(TYPE)`, `@Retention(RUNTIME)`, `@Documented`, and annotation purpose.
- [Package java.util.function (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/function/package-summary.html) — `Predicate`, `Function`, `Consumer`, `Supplier`, and specialized types.
- [Stream (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — `filter`, `map`, and `toList`.
