# @FunctionalInterface and Its Contract-Checking Role

Java supports functional programming style through **lambda expressions**, **method references**, and objects representing behavior. For a lambda to know what operation it must provide, Java uses the concept of a **functional interface**: an interface that has exactly **one abstract method that must be implemented** according to the rules of the language. The `@FunctionalInterface` annotation helps the compiler check that design intent.

A key point to remember from the start: **`@FunctionalInterface` checks the contract shape at the declaration level; it does not prove purity, thread safety, exception freedom, or adherence to algebraic laws**. A lambda can be assigned to a functional interface even if the interface is not annotated; conversely, the annotation cannot turn an interface with two independent abstract methods into a functional interface.

This lesson belongs to the **Java Functional Interfaces** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will examine the topic at the language-model level to properly apply higher-order functions, composition, immutable data, and side-effect control, while understanding the connection to concepts such as Functor and Monad.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **SAM** (*single abstract method*) and how Java identifies a functional interface.
2. Distinguish the meaning of the **`@FunctionalInterface` annotation** from whether an interface can actually serve as a **target type** for a lambda.
3. Identify **abstract**, **default**, **static**, **private** methods, and declarations matching public `Object` methods in SAM counting.
4. Evaluate **interface inheritance** scenarios, override-equivalent signatures, covariant return types, and conflicts when evolving an API.
5. Use lambdas, method references, generic types, and standard interfaces in `java.util.function`.
6. Distinguish **type contracts** from behavioral contracts such as purity, immutability, ordering consistency, exceptions, and thread safety.
7. Design, evolve, and test an API based on functional interfaces so that intent stays clear as the codebase grows.

## 2. Why Does Java Need Functional Interfaces?

In Java, a lambda is not treated as a standalone free function with its own independent type expressed simply as `A -> B`. It is **checked against a target type**: a suitable interface or intersection type containing a single **function descriptor** that specifies the lambda's parameter and return types.

Example:

~~~java
@FunctionalInterface
interface IntTransformer {
    int apply(int value);
}

class Example {
    public static void main(String[] args) {
        IntTransformer twice = value -> value * 2;
        IntTransformer plusOne = value -> value + 1;

        System.out.println(twice.apply(5));   // 10
        System.out.println(plusOne.apply(5)); // 6
    }
}
~~~

Here:

- `IntTransformer` is the **type of the behavior value**.
- `apply(int)` is the single abstract method that must be implemented.
- `value -> value * 2` is a lambda expression compatible with that method.
- `twice.apply(5)` invokes the behavior supplied by the lambda.

Java does not force developers to write an anonymous class for every transformation:

~~~java
IntTransformer twice = new IntTransformer() {
    @Override
    public int apply(int value) {
        return value * 2;
    }
};
~~~

Both approaches implement the same interface contract. Lambdas are shorter and convenient for small transformations, while still obeying the type and exception rules of the SAM.

## 3. Functional Interface Status Is a Structural Property

In practical terms, a functional interface has only **one independent abstract operation** that a lambda needs to implement. The interface may contain other members that do not increase the count of such abstract operations.

~~~java
interface StringRule {
    boolean test(String value);
}

class RuleExample {
    public static void main(String[] args) {
        StringRule nonEmpty = s -> !s.isEmpty();
        System.out.println(nonEmpty.test("abc")); // true
    }
}
~~~

`StringRule` **is still a functional interface even without `@FunctionalInterface`**. Java recognizes this from its structural declaration. The annotation serves as an **intent commitment and compile-time check**.

### What Does the Annotation Add?

~~~java
@FunctionalInterface
interface StringRule {
    boolean test(String value);
}
~~~

When the compiler sees the annotation, it must report an error if the interface fails the functional interface criteria. This is useful when someone modifies an API and accidentally adds a new abstract method.

| Situation | Is it a functional interface? | Is `@FunctionalInterface` required? |
|---|---|---|
| Has exactly one valid abstract operation | Yes | Not required |
| One abstract + default/static methods | Yes | Allowed and recommended to state intent |
| No abstract operation needing implementation | No | Adding annotation causes a compile error |
| Two independent, non-equivalent abstract methods | No | Adding annotation causes a compile error |
| Inherited interface still having one valid function descriptor | Yes | Allowed |

**Do not think the annotation "enables" lambdas.** Lambda support is governed by Java's type rules; the annotation simply forces part of those rules to be **explicitly checked at the declaration site**.

## 4. How Is the SAM Counted?

To understand this accurately, distinguish **abstract methods counted toward the contract** from methods that already have implementations or belong to excluded categories.

| Declaration in interface | Counted as a SAM abstract operation? | Reason |
|---|---|---|
| `int apply(int x);` | Yes | Abstract, needs implementation |
| `default int twice(int x) { ... }` | No | Has a default implementation body |
| `static void help() { ... }` | No | Belongs to the interface, not an abstract instance method |
| `private void audit() { ... }` | No | Has a body, only supports code inside the interface |
| `boolean equals(Object o);` | No, by the `Object` exception | Override-equivalent to a public instance method of `Object` |
| Inherited abstract method | May be counted | Must evaluate signatures and override relationships together |

The phrase "one abstract method" is a quick mnemonic; with inheritance, Java applies **override-equivalent signatures** and **return-type-substitutability** rules rather than merely counting semicolon-terminated declarations.

### Where Are `public abstract` Implied in Java Interfaces?

~~~java
@FunctionalInterface
interface Parser {
    int parse(String text);
}
~~~

The `parse` method above is implicitly `public abstract`. You can write it explicitly:

~~~java
@FunctionalInterface
interface ExplicitParser {
    public abstract int parse(String text);
}
~~~

Both declarations specify the same implementation requirement. **Having one method to be implemented** does not mean the method must be written with the `abstract` keyword in source code.

## 5. Default Methods Do Not Break Functional Status

Java allows an interface to provide additional behavior **with an existing implementation** via `default`:

~~~java
@FunctionalInterface
interface TextMapper {
    String map(String input);

    default String mapTrimmed(String input) {
        return map(input.trim());
    }

    default String mapOrEmpty(String input) {
        if (input == null) {
            return "";
        }
        return map(input);
    }
}

class TextMapperExample {
    public static void main(String[] args) {
        TextMapper uppercase = String::toUpperCase;

        System.out.println(uppercase.map("hello"));      // HELLO
        System.out.println(uppercase.mapTrimmed("  a ")); // A
        System.out.println(uppercase.mapOrEmpty(null));    // ""
    }
}
~~~

Only `map(String)` is an abstract operation. `mapTrimmed` and `mapOrEmpty` have bodies, so lambdas do not need to implement them.

Default methods are well suited for **building composed behaviors** on top of the core method while keeping the SAM intact. However, adding a default method to a widely used interface can still cause inheritance conflicts or change overload resolution in other code; do not assume every default method change carries zero compatibility risk.

### Adding an Abstract Method Is a Different Matter

~~~java
// DOES NOT COMPILE IF @FunctionalInterface IS KEPT:
@FunctionalInterface
interface BrokenMapper {
    String map(String input);
    boolean isValid(String input);
}
~~~

`map` and `isValid` are two distinct abstract operations. A lambda has only one body, so it cannot implement both under this contract. The annotation helps catch design-breaking edits at compile time.

If you truly need two operations, consider a **regular interface**, **two separate functional interfaces**, or providing a default implementation with sound semantics for the secondary operation.

## 6. Static and Private Methods Do Not Participate in the SAM

An interface can provide **factories** and **utilities** using static methods:

~~~java
@FunctionalInterface
interface IntRule {
    boolean test(int value);

    static IntRule greaterThan(int minimum) {
        return value -> value > minimum;
    }

    default IntRule negate() {
        return value -> !this.test(value);
    }
}

class RuleDemo {
    public static void main(String[] args) {
        IntRule positive = IntRule.greaterThan(0);
        System.out.println(positive.test(5)); // true
        System.out.println(positive.negate().test(-2)); // true
    }
}
~~~

`greaterThan` belongs to **the interface itself** and returns an instance of the `IntRule` contract; it does not become a second abstract method. `negate` is a default method building a new rule on top of the existing one.

Since **Java 9**, interfaces can declare private methods to reuse internal logic across default or static methods:

~~~java
@FunctionalInterface
interface Printable {
    void print(String text);

    default void printNormalized(String text) {
        print(normalize(text));
    }

    private String normalize(String text) {
        return text.trim();
    }
}
~~~

`normalize` is a private instance method with a body and **is not counted** toward the SAM. If a project targets a Java version older than Java 9, private interface method syntax is not supported; consider the language level when designing APIs.

## 7. Special Case: Public Methods of `Object`

Java interfaces can redeclare signatures of public instance methods from `java.lang.Object`, such as `equals(Object)`, `hashCode()`, or `toString()`. These override-equivalent declarations **are not counted as independent abstract operations when determining the SAM**.

~~~java
@FunctionalInterface
interface NamedPredicate {
    boolean test(String text);

    // Not counted as a second abstract operation of the SAM.
    boolean equals(Object other);
}

class NamedPredicateDemo {
    public static void main(String[] args) {
        NamedPredicate containsA = text -> text.contains("a");
        System.out.println(containsA.test("java")); // true
    }
}
~~~

Why? Every Java object already has `Object`'s public methods; redeclaring them does not require the lambda to supply corresponding business logic. However, **not every method with an Object-like name is ignored**: the exception applies specifically to signatures override-equivalent to **public instance methods** of `Object`, not any method that happens to share a name.

### Is an Interface with Only `equals(Object)` Functional?

~~~java
// DOES NOT COMPILE WITH ANNOTATION:
@FunctionalInterface
interface OnlyEquals {
    boolean equals(Object other);
}
~~~

No. After excluding declarations covered by the `Object` exception, this interface **has no qualifying abstract method** to serve as a function descriptor. `equals` cannot be treated as the sole functionality a lambda must implement.

**Distinction:** Excluding `equals(Object)` when identifying a SAM does not mean Java automatically compares two lambdas by their computed outputs. For references to functional objects, `==` still checks reference identity; `equals` depends on the implementation, with no rule requiring it to compare function semantics.

## 8. Inheritance: Multiple Abstract Lines Can Still Be One SAM

The following case has **two declarations in two parent interfaces**, but with the same signature:

~~~java
interface LeftTask {
    void run();
}

interface RightTask {
    void run();
}

@FunctionalInterface
interface CombinedTask extends LeftTask, RightTask {
}

class InheritanceExample {
    public static void main(String[] args) {
        CombinedTask task = () -> System.out.println("done");
        task.run();
    }
}
~~~

The inherited methods have **override-equivalent signatures**; a single `run()` implementation satisfies the same contract, so `CombinedTask` remains a functional interface.

### Covariant Return Types

~~~java
interface NumberSource {
    Number value();
}

interface IntegerSource {
    Integer value();
}

@FunctionalInterface
interface NumericSource extends NumberSource, IntegerSource {
}

class CovarianceDemo {
    public static void main(String[] args) {
        NumericSource source = () -> 42;
        Integer result = source.value();
        System.out.println(result); // 42
    }
}
~~~

`Integer` is a subtype of `Number`, so `Integer value()` can substitute for a contract returning `Number`. Two declarations do not necessarily become two independent operations.

**Note:** Inheriting multiple methods with the same name but **incompatible return types**, or conflicting default methods, can make an interface invalid even before considering the annotation. Do not attribute every inheritance error to a "SAM violation"; some errors belong to general **inheritance/overriding rules**.

## 9. When Does Inheritance Break Functional Status?

~~~java
interface Reader {
    String read();
}

interface Writer {
    void write(String value);
}

// DOES NOT COMPILE WITH ANNOTATION:
@FunctionalInterface
interface ReadWrite extends Reader, Writer {
}
~~~

`ReadWrite` inherits two independent abstract operations: `read()` and `write(String)`. Java cannot choose a single function descriptor for a lambda.

### One Fix: Keep a Core Abstract Operation

~~~java
@FunctionalInterface
interface ReadOnly {
    String read();

    default boolean hasContent() {
        String value = read();
        return value != null && !value.isEmpty();
    }
}
~~~

`hasContent` builds on `read` without adding a method that the lambda must implement. However, if `read()` performs I/O or has side effects, `hasContent()` will invoke it again; you cannot assume it is pure or free.

### Do Not "Fix" by Simply Removing the Annotation

~~~java
interface ReadWriteWithoutAnnotation extends Reader, Writer {
}
~~~

The interface above is a valid **regular interface**, but it is **not a functional interface**. Removing the annotation only removes the explicit compile-time check at the declaration; it does not allow a single-body lambda to satisfy two abstract methods.

## 10. Lambdas Require a Target Type (*Target Typing*)

A lambda is not a "free function" type automatically inferred by the compiler in every context. Java needs to determine a **target functional interface**:

~~~java
import java.util.function.Function;

class TargetTypingDemo {
    public static void main(String[] args) {
        Function<String, Integer> length = text -> text.length();
        System.out.println(length.apply("java")); // 4

        Integer size = use("hello", text -> text.length());
        System.out.println(size); // 5
    }

    static <A, B> B use(A value, Function<A, B> fn) {
        return fn.apply(value);
    }
}
~~~

In the assignment, `Function<String, Integer>` establishes the input as `String` and output as `Integer`. In the `use` call, the generic method and argument allow the compiler to infer the lambda's target type.

Counterexample:

~~~java
// DOES NOT COMPILE:
// var transform = x -> x + 1;
~~~

`var` needs to infer its type from the initializer expression, but a standalone lambda here **has no target type** to determine its signature. Write the target type:

~~~java
java.util.function.IntUnaryOperator transform = x -> x + 1;
~~~

This is an important distinction between a **lambda expression** and a **functional interface**: the interface supplies the type contract against which the lambda is checked.

## 11. Method References Also Rely on the SAM Contract

Besides lambdas, Java allows referencing an existing method:

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

class MethodReferenceDemo {
    public static void main(String[] args) {
        Function<String, Integer> length = String::length;
        Predicate<String> empty = String::isEmpty;

        System.out.println(length.apply("abc")); // 3
        System.out.println(empty.test(""));       // true
    }
}
~~~

`String::length` is checked against the function descriptor of `Function<String, Integer>`: takes a `String` and returns an `Integer` length via boxing. `String::isEmpty` is compatible with `Predicate<String>`.

### Common Forms

| Syntax | Conceptual meaning | Example |
|---|---|---|
| `Type::staticMethod` | Static method reference | `Integer::parseInt` |
| `receiver::method` | Bound to a specific receiver | `out::println` |
| `Type::instanceMethod` | Receiver comes from a parameter | `String::trim` |
| `Type::new` | Constructor reference | `ArrayList::new` |

A method reference does not automatically make the called method pure. `out::println` still performs I/O; `List::add` can still mutate a mutable list. **The syntax used to pass behavior does not determine the nature of its effects.**

## 12. When Two Overloads Accept Different Functional Interfaces

Target typing can also produce **ambiguous calls**:

~~~java
@FunctionalInterface
interface CleanAction {
    String run(String input);
}

@FunctionalInterface
interface FormatAction {
    String run(String input);
}

class Overloads {
    static void execute(CleanAction action) {
        System.out.println(action.run(" hello "));
    }

    static void execute(FormatAction action) {
        System.out.println(action.run(" hello "));
    }

    static void demo() {
        // DOES NOT COMPILE: lambda matches both overloads.
        // execute(text -> text.trim());

        CleanAction trim = text -> text.trim();
        execute(trim);

        execute((FormatAction) text -> text.toUpperCase());
    }
}
~~~

The two functional interfaces have the same function descriptor, yet they are **not the same type**. When passing a lambda without distinguishing information, the compiler cannot choose an overload. An explicitly typed variable or deliberate cast identifies the target API.

**Recommendation:** If overloading makes an API unpredictable, prefer distinct method names or clear target types instead of forcing callers to cast repeatedly.

## 13. Generic Types Preserve the A → B Contract

A functional interface can model a transformation between two types:

~~~java
@FunctionalInterface
interface Mapper<A, B> {
    B map(A value);
}

class GenericDemo {
    static <A, B> B apply(A value, Mapper<A, B> mapper) {
        return mapper.map(value);
    }

    public static void main(String[] args) {
        Mapper<String, Integer> length = String::length;
        Mapper<Integer, String> label = n -> "#" + n;

        System.out.println(apply("functional", length)); // 10
        System.out.println(apply(5, label));             // #5
    }
}
~~~

`Mapper<A, B>` has only one abstract method `map(A)`, making it suitable for lambdas. The generic interface is **specialized by the target type** at the usage site: `Mapper<String, Integer>` and `Mapper<Integer, String>` describe two concrete contracts.

### Functional Interface Does Not Imply Purity

~~~java
import java.util.concurrent.atomic.AtomicInteger;

@FunctionalInterface
interface Action {
    void run();
}

class StatefulActionExample {
    public static void main(String[] args) {
        AtomicInteger counter = new AtomicInteger();

        Action action = () -> counter.incrementAndGet();
        action.run();
        action.run();

        System.out.println(counter.get()); // 2
    }
}
~~~

The lambda above mutates state via `AtomicInteger`. It is a valid implementation of `Action`, yet **not a pure function**. `AtomicInteger` makes the increment atomic in appropriate contexts; it does not make the behavior immutable or eliminate side effects.

## 14. Standard Interfaces in java.util.function

Java provides many functional interfaces to avoid creating unnecessary new ones:

| Interface | Function descriptor | Use when |
|---|---|---|
| `Function<T,R>` | `R apply(T)` | Transforming a value from \(T\) to \(R\) |
| `UnaryOperator<T>` | `T apply(T)` | Transforming within the same type |
| `BiFunction<T,U,R>` | `R apply(T,U)` | Two-input function |
| `Predicate<T>` | `boolean test(T)` | Checking a condition |
| `Consumer<T>` | `void accept(T)` | Receiving a value, typically to perform an effect |
| `Supplier<T>` | `T get()` | Creating or supplying a value |
| `Runnable` | `void run()` | Task with no arguments or return value |
| `Comparator<T>` | `int compare(T,T)` | Defining sort order |
| `Callable<V>` | `V call() throws Exception` | Task with a result and ability to throw checked exceptions |
| `IntUnaryOperator` | `int applyAsInt(int)` | Transformation on primitive `int`, avoiding unnecessary boxing |

Most value transformations, filters, and consumers can use these standard types directly. Create a custom interface when you need:

- Domain-specific naming that makes the API easier to read (`DiscountPolicy`, `RetryDecision`).
- Exception rules, parameter types, or return types that differ from standard interfaces.
- Default methods with clear domain meaning.
- API documentation and versioning requiring stronger constraints than a generic callback.

### Pipeline Example Using Standard Interfaces

~~~java
import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;

class PipelineDemo {
    public static void main(String[] args) {
        Function<String, String> trim = String::trim;
        Function<String, Integer> length = String::length;
        Function<String, Integer> normalizedLength =
            trim.andThen(length);

        Predicate<String> longEnough =
            text -> normalizedLength.apply(text) >= 3;

        List<String> selected = List.of(" a ", " Java ", "FP")
            .stream()
            .filter(longEnough)
            .map(trim)
            .toList();

        System.out.println(selected); // [Java]
    }
}
~~~

`Function.andThen` expresses **function composition**: applying `trim` then `length`. `Predicate` expresses the condition. `Stream.filter` and `Stream.map` accept standard functional interfaces. The example uses `Stream.toList()` from Java 16+; if an environment requires Java 8, you can replace it with `collect(java.util.stream.Collectors.toList())`.

## 15. Checked Exceptions Are Part of the SAM Contract

In Java, checked exceptions are an important factor when implementing callbacks:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

@FunctionalInterface
interface IoReader {
    String read(Path path) throws IOException;
}

class FileDemo {
    public static void main(String[] args) {
        IoReader reader = Files::readString;
        try {
            String content = reader.read(Path.of("settings.txt"));
            System.out.println(content);
        } catch (IOException error) {
            System.err.println("Could not read: " + error.getMessage());
        }
    }
}
~~~

The function descriptor of `IoReader` permits `IOException`, so a method reference to `Files.readString` is valid (Java 11+).

Conversely, `java.util.function.Function<Path, String>` has `apply(Path)` which **does not declare checked exceptions**, so you cannot directly assign `Files::readString` if the method reference can throw `IOException`:

~~~java
// DOES NOT COMPILE due to checked exception IOException:
// Function<Path, String> reader = Files::readString;
~~~

Design options:

1. Create a custom functional interface with an appropriate `throws` clause.
2. Catch the exception inside the lambda and **convert it into an error-bearing result type** (a project-defined `Result`/`Either`).
3. Let the exception be handled at an I/O boundary with a clear contract.

Do not arbitrarily **swallow errors** and return `null`: doing so prevents callers from distinguishing "no data" from "read failure." Moreover, the `@FunctionalInterface` annotation **does not verify** that exception handling is sound; it only checks that the interface has a valid function descriptor.

## 16. Checking Type Contracts Is Not Verifying Behavioral Laws

A functional interface can have a valid signature yet carry an implementation with **incorrect business semantics**.

~~~java
import java.util.Comparator;

class ComparatorExample {
    public static void main(String[] args) {
        Comparator<Integer> wrong = (a, b) -> 1;
        System.out.println(wrong.compare(4, 4)); // 1
    }
}
~~~

`Comparator<T>` is a functional interface; the lambda above matches parameter count and return type. However, it violates the comparator's behavioral contract: when comparing the same value to itself, the result must be `0` in a consistent ordering relation.

Sorting libraries typically rely on properties such as sign antisymmetry and transitivity. An arbitrary comparator can make sorting results unreliable or cause errors when algorithms detect contract violations.

### Type Contracts and Algebraic Contracts Are Two Separate Layers

| Aspect | Checked by compiler via `@FunctionalInterface`? | Other mechanism needed? |
|---|---|---|
| Has one valid abstract operation | Yes | — |
| Lambda has compatible parameter count and return type | Checked by Java's type system | — |
| Checked exceptions match function descriptor | Checked at compile time | — |
| Pure function, no external state mutation | No | Design/testing/effect review |
| Comparator obeys ordering laws | No | Property-based tests/proofs/domain review |
| Two composed steps share observable behavior | No | Algebraic laws and behavioral tests |
| Thread-safe, no resource leaks | No | Concurrency design, ownership, and tests |

For concepts like **Functor** or **Monad**, an API merely providing `map` or `flatMap` using functional interfaces as parameters **does not prove** identity, composition, or associativity laws. The type system supports the signatures; **algebraic laws are a separate semantic contract**.

## 17. Lambdas Can Carry Side Effects and Captured State

Java only allows lambdas to capture **final or effectively final local variables**. However, this **does not make the object pointed to by that variable immutable**.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

class CaptureExample {
    public static void main(String[] args) {
        List<String> events = new ArrayList<>();

        Consumer<String> record = text -> events.add(text);
        record.accept("A");
        record.accept("B");

        System.out.println(events); // [A, B]
    }
}
~~~

The `events` binding is never reassigned, but **the list's contents are mutated**. Therefore `record` has a side effect; invoking it again alters external state.

The example below is invalid because it tries to reassign a captured local variable:

~~~java
// DOES NOT COMPILE:
// int count = 0;
// Runnable r = () -> count++;
~~~

However, replacing `count` with a mutable object such as `AtomicInteger` compiles and can mutate state. This is why **effectively final capture** cannot be equated with **pure functions**.

### Side Effects Change Refactorability

~~~java
import java.util.List;
import java.util.ArrayList;
import java.util.function.Function;

class EffectsDemo {
    public static void main(String[] args) {
        List<String> log = new ArrayList<>();

        Function<Integer, Integer> f = n -> {
            log.add("f" + n);
            return n + 1;
        };
        Function<Integer, Integer> g = n -> {
            log.add("g" + n);
            return n * 2;
        };

        List<Integer> values = List.of(1, 2);
        List<Integer> first = values.stream()
            .map(f)
            .toList();
        List<Integer> second = first.stream()
            .map(g)
            .toList();

        System.out.println(second); // [4, 6]
        System.out.println(log); // [f1, f2, g2, g3]
    }
}
~~~

The snippet uses sequential pipelines with a `toList()` terminal operation after each pass. When fusing the two functions into a single pass `map(f.andThen(g))`, log entries can **interleave per element** instead of completing all `f` calls before `g`. With streams, execution order can also be affected by laziness and optimization strategies; do not rely on callback side effects to reason about processing algorithms. In pure pipelines, composition is much simpler and safer.

## 18. `@FunctionalInterface` as a "Guardrail" for API Maintenance

Suppose a library publishes:

~~~java
@FunctionalInterface
public interface EligibilityRule {
    boolean test(Customer customer);
}

record Customer(int age, boolean verified) {}
~~~

External applications can write:

~~~java
EligibilityRule adult = customer -> customer.age() >= 18;
EligibilityRule verified = Customer::verified;
~~~

If the library author accidentally adds:

~~~java
// DOES NOT COMPILE WHILE ANNOTATION IS KEPT:
@FunctionalInterface
public interface EligibilityRule {
    boolean test(Customer customer);
    String description();
}
~~~

the compiler reports that the interface is no longer functional. This warns of a **breaking change for lambdas** and existing implementations that may not supply the new method.

### Extending Without Adding an Abstract Operation

~~~java
@FunctionalInterface
public interface EligibilityRule {
    boolean test(Customer customer);

    default EligibilityRule and(EligibilityRule other) {
        return customer ->
            this.test(customer) && other.test(customer);
    }

    default EligibilityRule negate() {
        return customer -> !this.test(customer);
    }
}
~~~

Callers can still supply a lambda for `test`; the `and` and `negate` methods simply **combine existing behavior**. For pure callbacks, this style supports building structured conditional expressions.

**Note:** `&&` short-circuits; if the first rule returns `false`, the second rule does not run. This is part of `and`'s contract; do not arbitrarily change it to force both to run when callbacks have side effects.

### Not Every API Edit Is Safe

Adding a default method generally preserves the SAM more easily than adding an abstract method, yet you must still check for **conflicts with other interfaces, method overloading impacts, and behavioral contracts**. The annotation is one part of API maintenance, not a replacement for source and runtime compatibility testing.

## 19. Designing a Callback API with a Clear Contract

A good functional-interface API clearly answers:

- **When**, **how many times**, and **in what order** is the function called?
- Is the function allowed to **throw checked exceptions**?
- Are there requirements for **no side effects**, **non-null returns**, or **thread safety**?
- Is the lambda stored for later use or invoked immediately? If stored, what is the **lifetime** of captured dependencies?
- Is cancellation or closing resources allowed upon completion?

Example of a clearly specified discount policy:

~~~java
@FunctionalInterface
interface DiscountPolicy {
    long discountCents(long subtotalCents);
}

record Quote(long subtotalCents, long discountCents, long totalCents) {}

class Pricing {
    static Quote quote(long subtotalCents, DiscountPolicy policy) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Subtotal must be >= 0");
        }

        long proposed = policy.discountCents(subtotalCents);
        long discount = Math.max(0, Math.min(proposed, subtotalCents));

        return new Quote(
            subtotalCents,
            discount,
            subtotalCents - discount
        );
    }

    public static void main(String[] args) {
        DiscountPolicy fixed = subtotal -> 2_000;
        Quote result = quote(10_000, fixed);

        System.out.println(result); // Quote[... totalCents=8000]
    }
}
~~~

In the example, `DiscountPolicy` has one SAM, and `quote` clamps the discount according to business rules. **The annotation does not prove `policy` always returns a valid number**; `quote` itself validates and enforces invariants.

The example uses `record` from Java 16. If a project needs Java 8, you can substitute a class with final fields and getters; the functional interface concept does not change.

### When Should You Choose a Custom Interface?

If the business contract will carry documentation, domain-specific default methods, or custom error policies, `DiscountPolicy` can be clearer than `LongUnaryOperator`. If you are only writing a simple numeric transformation in a small scope, standard `LongUnaryOperator` may be cleaner.

Do not create dozens of single-method interfaces just to decorate them with the annotation; the name, signature, and usage policy must provide **real design value**.

## 20. Testing: The Compiler Checks Structure, Tests Check Behavior

A short complete example can be saved in `FunctionalInterfaceDemo.java`:

~~~java
import java.util.function.IntUnaryOperator;

public class FunctionalInterfaceDemo {
    @FunctionalInterface
    interface Operation {
        int apply(int value);

        default Operation andThen(Operation next) {
            return value -> next.apply(this.apply(value));
        }
    }

    public static void main(String[] args) {
        Operation addOne = value -> value + 1;
        Operation doubleIt = value -> value * 2;

        Operation combined = addOne.andThen(doubleIt);
        assert combined.apply(3) == 8;

        IntUnaryOperator standard = value -> value * 2;
        assert standard.applyAsInt(4) == 8;
    }
}
~~~

You can verify with:

~~~sh
javac FunctionalInterfaceDemo.java
java -ea FunctionalInterfaceDemo
~~~

`javac` checks the interface structure and lambda compatibility. The `-ea` flag enables Java assertions so the `assert` lines execute. These assertions only check **two specific examples**; they do not prove every composition law or `int` overflow case.

### Systematic Law Testing

For callbacks designed as pure functions, we can check:

1. **Boundary inputs:** negative numbers, `0`, large numbers, `null` if permitted by the API.
2. **Data preservation:** important input structures are not mutated outside the contract.
3. **Composition:** `f.andThen(g)` yields the same result as `g(f(x))` over the tested domain.
4. **Exceptions:** errors propagate or transform according to policy; no unexpected error swallowing.
5. **Effects and concurrency:** verify invocation counts, shared state, cancellation behavior, and ordering if promised by the API.

For `Comparator`, property tests should verify sign consistency between `compare(a,b)` and `compare(b,a)`, transitivity, and `compare(a,a)==0`. For `Predicate`, also test short-circuiting cases if callback invocation behavior matters.

**Do not use `f.equals(g)` or compare references of two new lambdas to prove algebraic laws**: the functional-level contract concerns values and behavior, not requiring two function objects to share the same identity.

## 21. Distinguishing Java Lambdas from Function Expressions in Language Models

| Topic | Java | Takeaway for learners |
|---|---|---|
| Behavior value | Instance of a functional interface | Lambdas are tied to a target type contract |
| Higher-order function | Accepts `Function`, `Predicate`, or custom SAM | Passes behavior as data |
| Lambda | `x -> x + 1` | Implements a function descriptor |
| Method reference | `String::trim` | Reuses an existing method via a SAM |
| Composition | `Function.andThen`, `compose` | Combines transformations |
| Purity | Not guaranteed by the SAM | Requires design discipline and testing |
| Immutable data | `final`/`record`/appropriate copies | Reduces mutable state |
| Error types | Checked exceptions or custom `Result` types | Do not conflate errors with missing values |
| Functor/Monad | Libraries and abstractions built from callbacks | Algebraic laws are not proven by annotations |

In Java, evaluating a lambda twice **must not be assumed to create two distinct objects or definitely reuse a single object**. Instance creation/caching details may depend on runtime and context. When comparing **functionality**, check according to output contracts or data models; if callback identity is required, retain the received reference rather than relying on whether the runtime reuses lambdas.

## 22. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Without `@FunctionalInterface`, lambdas cannot be used" | An interface with a valid SAM structure is still a target type |
| "Adding the annotation makes an interface with two abstract methods into a SAM" | The compiler reports an error; the annotation does not alter structure |
| "An interface with default methods cannot be functional" | Default methods do not increase the number of abstract operations |
| "Every abstract declaration in an interface is counted" | Must consider inherited methods, override-equivalence, and the `Object` exception |
| "Adding an abstract method is fine if the interface name stays the same" | It can break lambda contracts and existing implementations |
| "Two interfaces with the same SAM signature are the same type" | They remain two distinct interfaces and can cause ambiguous overloads |
| "`@FunctionalInterface` guarantees callbacks are pure functions" | Lambdas can read/write state or perform I/O |
| "Lambdas cannot cause side effects because captured variables are effectively final" | They can mutate the contents of captured objects |
| "Adding a default method is always completely compatible" | Inheritance conflicts and behavioral contracts still apply |
| "Method references make the called function pure" | It is just syntax referencing a method |
| "The compiler checks all Comparator/Functor/Monad laws" | The type system checks signatures, not all behavioral laws |
| "Two identical lambdas always have the same or different references" | Do not rely on lambda caching/identity details |

## 23. Practice Exercises

**Exercise 1 — Is the annotation required?** Given `interface Mapper { int map(int x); }`. Can you write `Mapper m = x -> x * 2;`? What does adding `@FunctionalInterface` change?

**Exercise 2 — Counting the SAM.** Is the following interface valid with the annotation?

~~~java
@FunctionalInterface
interface Worker {
    void work();
    default void stop() {}
    static Worker noop() { return () -> {}; }
}
~~~

**Exercise 3 — Two abstract methods.** Given `interface Check { boolean valid(String x); int score(String x); }`. Why can't a single-body lambda instantiate `Check`? Propose alternative designs.

**Exercise 4 — Object exception.** Given `interface Named { boolean equals(Object x); String name(); }`. Is adding `@FunctionalInterface` valid? Why?

**Exercise 5 — Inheritance.** Two parent interfaces both declare `void run();`. Can a child interface that `extends` both be a functional interface? What if one method is changed to `void stop();`?

**Exercise 6 — Covariance.** One interface returns `Number get();`, another returns `Integer get();`. If a child interface inherits both, which return type can be chosen for the function descriptor? Explain.

**Exercise 7 — Target typing.** Why does `var f = x -> x + 1;` fail to compile? Write a valid declaration using `IntUnaryOperator`.

**Exercise 8 — Method references.** Write a `Function<String, Integer>` using `String::length` and a `Predicate<String>` using `String::isBlank` (Java 11+). What are the results on `"abc"` and `"  "`?

**Exercise 9 — Checked exceptions.** Why is `Function<Path, String> f = Files::readString;` invalid? Define a new SAM to use this method reference.

**Exercise 10 — Purity.** A `Consumer<String>` writes to an external mutable `List<String>`. Does the annotation detect the side effect? How do you separate pure message formatting from logging?

**Exercise 11 — API maintenance.** A `@FunctionalInterface EligibilityRule` initially only has `boolean test(Customer c);`. Write a `default negate()` method that does not break the SAM and explain its advantage.

**Exercise 12 — Behavioral laws.** Does `Comparator<Integer> bad = (a,b) -> 1;` compile? Why is this implementation unreliable for sorting?

**Exercise 13 — Overloads.** Two methods share the same name; one takes `CleanAction` and one takes `FormatAction`, both having SAM `String run(String)`. Why can `execute(x -> x.trim())` be ambiguous? Give two ways to fix it.

**Exercise 14 — Choosing an interface.** One processing step takes an integer and returns an integer; another reads a file and may throw `IOException`. When do you use a standard interface, and when do you create one with its own `throws` clause?

### Suggested Answers

1. **Yes.** `Mapper` has one abstract method, so it is structurally a functional interface. The annotation simply helps the compiler guard intent if the declaration changes later.
2. **Valid.** Only `work()` is an abstract operation. `stop` has a default body; `noop` is a static method returning a lambda.
3. There are two independent abstract operations. You can split into `Predicate<String>` and `ToIntFunction<String>`, or use a regular interface with a two-method implementation; you could also provide a default method if meaningful semantics exist.
4. **Valid.** `equals(Object)` falls under the `Object` exception; `name()` is the abstract operation to implement.
5. Yes if both `run()` declarations are override-equivalent; no if one interface adds `stop()`, unless another implementation or design resolves it.
6. `Integer get()` can be used because `Integer` validly substitutes for `Number` under covariant return-type rules.
7. Lambdas need a target type. Use `IntUnaryOperator f = x -> x + 1;` or a custom SAM interface.
8. `Function<String,Integer> length = String::length;` yields `3` on `"abc"`. `Predicate<String> blank = String::isBlank;` returns `true` on a two-space string.
9. `Function.apply` does not declare `IOException`; use `@FunctionalInterface interface IoReader { String read(Path p) throws IOException; }`.
10. No. Write a pure `format(String data) -> String` function and separate a `Consumer<String> logger` port that only performs the effect at the boundary.
11. `default EligibilityRule negate() { return c -> !this.test(c); }`. Only `test` remains an abstract operation; caller lambdas still have a single core contract.
12. It compiles because it matches the `compare(T,T)` signature. However, `compare(a,a)` returns `1`, violating comparator laws and making the ordering inconsistent.
13. Two different target types match the lambda signature, so the overload is ambiguous. You can assign the lambda to a `CleanAction` variable first, cast explicitly, or use different method names.
14. For simple numeric transformations, `IntUnaryOperator` suffices and reduces boilerplate. For file reading with checked exceptions, create a SAM with `throws IOException` or model errors as a separate value.

## 24. Checklist When Writing or Modifying a Functional Interface

1. **Purpose:** Does the interface express a single behavior with a clear name and meaning?
2. **SAM:** After accounting for default/static/private, `Object`, and inheritance, is there exactly one valid abstract operation left?
3. **Annotation:** Have you added `@FunctionalInterface` so the compiler guards the design intent?
4. **Target typing:** Do lambdas and method references have matching parameter/return types?
5. **Overloads:** Does the API introduce ambiguity when multiple distinct SAMs match the same lambda?
6. **Exceptions:** Does the method declare the checked exceptions callers need to handle?
7. **Behavior:** Is there documentation for null handling, call counts, ordering, short-circuiting, purity, or thread safety?
8. **Inheritance:** Are abstract signatures from parent interfaces override-equivalent, with compatible return types and `throws` clauses?
9. **Extension:** Does adding default methods make sense, or is it masking growth into a multi-responsibility interface?
10. **Resources:** Do callbacks hold handles, listeners, or mutable state requiring explicit cleanup?
11. **Testing:** Have you tested business logic and semantic laws beyond what the compiler can verify?
12. **Java version:** Are features like private interface methods (Java 9), `Files.readString` (Java 11), or `record`/`Stream.toList` (Java 16) appropriate for the target version?

**Conclusion:** `@FunctionalInterface` is a **design commitment checked by Java at compile time**: the interface must have one valid functional abstract method so lambdas or method references can supply an implementation. The annotation helps API maintainers catch changes that break the SAM contract, yet **it does not replace verifying purity, composition laws, error handling, concurrency, or side effects**. Understanding that exact boundary lets you use Java functional interfaces as clear, typed, composable building blocks in functional-style software design.
