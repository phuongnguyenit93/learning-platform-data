# Functional Interfaces: default, static, and Object Methods

A functional interface is an interface that describes **a single abstract behavioral contract** so that Java can use a lambda or method reference as its implementation. A common source of confusion is that a functional interface **can still declare multiple methods**: it may contain `default` methods, `static` methods, and declarations matching `public` methods of `Object` and still remain a functional interface.

What matters is not the total number of method declaration lines, but whether there is **exactly one abstract method contract after applying the rules of the Java Language Specification (JLS)**. The sections below focus on how Java determines that contract and how to design interfaces properly on modern JDKs.

## 1. Rules for identifying a functional interface

An interface is a valid target for a lambda if it has **one functional abstract method** (*single abstract method*, commonly called SAM). According to the JLS, methods whose signatures correspond to **`public` instance methods** of `java.lang.Object` are excluded from the set of abstract methods used to determine the SAM. In addition, `default` and `static` methods already have implementations, so they do not become new abstract contracts.

In practice, classify each declaration:

| Method form | Counts as a new abstract SAM method? | Notes |
| --- | --- | --- |
| `void execute();` | **Yes** | Unless it is equivalent to another abstract declaration under overriding rules |
| `default void log() { ... }` | No | Instance method with an implementation |
| `static Handler noop() { ... }` | No | Method belonging to the interface itself |
| `boolean equals(Object other);` | No | Matches the signature of a `public` instance method of `Object` |
| `int hashCode();`, `String toString();` | No | Also corresponding `Object` signatures |
| `void extra();`, alongside `void execute();` | **Yes (additional)** | Two independent abstract methods usually make the interface non-functional |

The exact rules have exceptions regarding inheriting *override-equivalent* abstract methods and return-type substitutability. However, the simplest model for new designs is **one clearly named abstract method**, supporting capabilities in `default` or `static` methods, and avoiding redeclaring `Object` methods unless there is a specific reason to express a contract.

```java
@FunctionalInterface
interface TextRule {
    boolean test(String text);                  // Single SAM
    default boolean reject(String text) {       // Does not count toward SAM
        return !test(text);
    }
    static TextRule nonEmpty() {                // Does not count toward SAM
        return text -> text != null && !text.isEmpty();
    }
    boolean equals(Object other);              // Does not count toward SAM
}
```

This is an **illustrative interface definition**, which can be placed in an appropriate Java file; it does not yet have a `main` method to run standalone. The lambda `TextRule rule = s -> s.length() >= 3;` can serve as the implementation of `test`. `@FunctionalInterface` asks the compiler to check that the interface still satisfies the condition; the annotation is not a mandatory prerequisite for an interface to be used with a lambda.

**Distinction:** an interface that has only `default` methods, `static` methods, or declarations of `Object` methods without **an actual SAM** is not a functional interface. You cannot place `@FunctionalInterface` on such an interface.

## 2. `default` methods: supplementary behavior on each instance

The `default` keyword lets an interface define an **instance method with a body**. Implementing classes or lambda objects can use that behavior without providing an implementation themselves; a class can override it when needed.

```java
@FunctionalInterface
interface Normalizer {
    String normalize(String text);

    default String normalizeOrEmpty(String text) {
        return text == null ? "" : normalize(text);
    }
}
```

This is an **illustrative definition**. `normalize` is the SAM. `normalizeOrEmpty` is a `default` method that calls back into the SAM and defines handling for the `null` case. Usage example:

```java
Normalizer trim = String::trim;
System.out.println(trim.normalizeOrEmpty("  Java  ")); // "Java"
System.out.println(trim.normalizeOrEmpty(null));       // ""
```

This calling snippet requires the `Normalizer` definition above; the comments represent the returned strings, while the console prints `Java` followed by a blank line. The `default` method **does not** increase the number of abstract methods.

### `default` methods are well suited for behavior composition

A familiar example in the standard library is `Predicate.and`, `Predicate.or`, and `Predicate.negate`: they construct composed behavior from the SAM `test`. A custom interface can also provide composition operations:

```java
@FunctionalInterface
interface Rule<T> {
    boolean matches(T value);

    default Rule<T> and(Rule<T> other) {
        java.util.Objects.requireNonNull(other, "other");
        return value -> matches(value) && other.matches(value);
    }
}
```

This is an **illustrative definition**. `and` returns a new `Rule<T>` built from two checks; the `&&` operator short-circuits, so `other.matches` does not run when the first condition is `false`. Thanks to `default`, callers can write `adult.and(active)` while only needing to supply the implementation of `matches`. Only add a default method when it fits the semantics of the contract and does not create ambiguity for users.

### Points to remember about inheritance and overriding

- A class can override a `default` method with a matching instance method.
- If a superclass method has a matching signature, **the class method takes precedence over the interface's default method**.
- If multiple interfaces provide conflicting default methods with no higher-priority resolution, the implementing class must override and choose the behavior.
- Inside an implementing class, you can invoke a specific default method via `InterfaceName.super.method()` when the context permits.
- A subinterface can override a parent interface's default method or make it abstract again according to valid declaration rules.

Do not use default methods simply to push complex business logic into an interface. They fit common, small, stable behaviors that can be explained in terms of the SAM's contract. Adding a default method to a public API reduces the number of classes forced to implement a new method, yet you must still evaluate inheritance conflicts in existing interface hierarchies.

## 3. `static` methods: factories and utilities belonging to the interface

A `static` method in an interface is a member of the **interface type**, not bound to a specific lambda instance. Call it with `InterfaceName.method()`.

```java
@FunctionalInterface
interface Filter {
    boolean test(String value);

    static Filter startsWith(String prefix) {
        java.util.Objects.requireNonNull(prefix, "prefix");
        return value -> value != null && value.startsWith(prefix);
    }

    default Filter negate() {
        return value -> !test(value);
    }
}
```

This is an **illustrative definition**. In usage:

```java
Filter javaNames = Filter.startsWith("Java");
System.out.println(javaNames.test("Java 17"));       // true
System.out.println(javaNames.negate().test("Kotlin")); // true
```

The `startsWith` method is a factory creating a `Filter` instance via a lambda; `negate` is a default method using the SAM of the resulting instance. The `static`/`default` pair makes the API easy to discover while **keeping `test` as the only SAM**.

**Important calling rule:** `Filter.startsWith("J")` is valid; `javaNames.startsWith("J")` is invalid because `startsWith` is a static method of the interface. Static methods in an interface **are not inherited** like instance default methods; do not call them through an implementing class or subinterface as an inherited method. Static references should be qualified explicitly with the declaring interface name to avoid confusion with instance methods.

A static method cannot access `this` or directly use instance state that is not passed in; it can accept parameters, return objects or lambdas, and perform computations and data processing just like a regular static method. Factories that return prebuilt lambdas are a clear use case; standard examples `Comparator.comparing` and `Comparator.naturalOrder` are static methods on `Comparator`.

## 4. What is special about `public` methods of `Object`?

Methods such as:

- `boolean equals(Object obj)`
- `int hashCode()`
- `String toString()`

are **`public` instance** methods of `Object`. When an interface redeclares these exact signatures according to valid rules, they **do not become additional SAMs**. Every Java class inherits a base implementation of these methods from `Object`, so redeclaring them does not introduce an entirely new abstract behavior that a lambda must implement.

Example:

```java
@FunctionalInterface
interface KeySelector<T> {
    String key(T value);

    boolean equals(Object other);
    int hashCode();
    String toString();
}
```

This is an **illustrative definition**. The functional method remains `key(T)`. A lambda such as `KeySelector<String> selector = s -> s.trim();` is valid: the `equals`/`hashCode`/`toString` methods do not force the lambda to write three extra bodies.

**Do not overgeneralize from "methods of Object":** the JLS excludes from the SAM count signatures corresponding to **`public` instance methods** of `Object`, not every method whose name sounds like one on `Object`. For example, `clone()` in `Object` is `protected`, so declaring `public Object clone();` in an interface is not excluded under the same rule; it also brings other implementation requirements. Do not use `clone` as a trick when designing functional interfaces.

### You cannot write `default` `equals`/`hashCode`/`toString`

The following declarations are **INVALID** and must not be placed in a runnable program:

```java
interface Invalid {
    default String toString() { return "Invalid"; }  // INVALID
    default int hashCode() { return 1; }              // INVALID
    default boolean equals(Object o) { return true; } // INVALID
}
```

The JLS forbids an interface from declaring a default method whose signature is *override-equivalent* to a non-private method of `Object`. If you want a policy for comparison, hashing, or display, define a method **with its own name** (such as `displayText()`) or implement `equals`/`hashCode`/`toString` directly on an appropriate **class**.

Do not assume two distinct lambdas are equal because they have the same body. Identity comparison or the `Object` implementation of a lambda object is not part of the "computational behavior" described by the SAM. If you need keys with well-defined equality, create a data type/domain object with an explicit `equals`/`hashCode` contract.

## 5. `Comparator` is a real-world example that has `equals` yet remains functional

`java.util.Comparator<T>` is an important JDK example:

- `int compare(T a, T b)` is the functional abstract method.
- `boolean equals(Object other)` is a declaration corresponding to `Object.equals`, so it does not increase the SAM count.
- `reversed()` and `thenComparing(...)` are examples of default methods that compose behavior.
- `comparing(...)`, `comparingInt(...)`, and `naturalOrder()` are static factory/helper methods.

```java
Comparator<String> byLength = (a, b) ->
        Integer.compare(a.length(), b.length());

Comparator<String> byLengthThenName =
        byLength.thenComparing(Comparator.naturalOrder());
```

This is an **illustrative snippet**, requiring `import java.util.Comparator;`. `byLength` is created with a lambda even though `Comparator` has many public methods; `thenComparing` uses default behavior to produce a new comparator when elements have equal length. When comparing by an attribute, `Comparator.comparingInt(String::length)` usually expresses intent more concisely than subtracting two lengths manually.

Do not use `a.length() - b.length()` for general integer comparisons because subtraction can overflow for large numbers; utilities like `Integer.compare` or `Comparator.comparingInt` express the intent safely. Likewise, a comparator must establish a consistent ordering relation per its contract so collections sort properly.

## 6. When `default` methods conflict: resolution rules

A common purpose of default methods is extending a contract without forcing every existing class to write a new method. However, Java does not arbitrarily "pick one at random" between two default methods with identical signatures.

Suppose:

```java
interface EnglishLabel {
    default String label() { return "EN"; }
}
interface VietnameseLabel {
    default String label() { return "VI"; }
}

// VALID: the class actively resolves the conflict.
class LabelService implements EnglishLabel, VietnameseLabel {
    @Override
    public String label() {
        return EnglishLabel.super.label() + "/" +
               VietnameseLabel.super.label();
    }
}
```

This is an **illustrative snippet** that compiles when placed in a valid Java file; it has no `main`. If you omit the override in `LabelService`, the class fails to compile because it inherits two conflicting default methods. A matching concrete instance method inherited from a superclass, if present, can resolve the situation under the "class wins" rule; a more specific interface can also take precedence in an interface hierarchy. When conflicts are subtle, an explicit override is usually the most maintainable approach.

Do not add a default method to a public API while ignoring that it could conflict with other interfaces in implementing classes. Evaluate source and contract compatibility when extending a library.

## 7. Combined example runnable on Java 17+

The following example simultaneously demonstrates: one SAM, a default method that composes behavior, a static factory creating a lambda, declaring three `Object` methods without breaking functional status, and resolving a conflict between two default methods from two interfaces.

Save the entire code as **`FunctionalInterfaceMethodsDemo.java`**:

```java
import java.util.Locale;
import java.util.Objects;

public class FunctionalInterfaceMethodsDemo {

    @FunctionalInterface
    interface TextTransform {
        String apply(String text); // SAM

        default TextTransform andThen(TextTransform next) {
            Objects.requireNonNull(next, "next");
            return input -> next.apply(apply(input));
        }

        static TextTransform trim() {
            return String::trim;
        }

        // Matches public instance methods of Object.
        boolean equals(Object other);
        int hashCode();
        String toString();
    }

    interface EnglishLabel {
        default String label() {
            return "EN";
        }
    }

    interface VietnameseLabel {
        default String label() {
            return "VI";
        }
    }

    static class LabelService
            implements EnglishLabel, VietnameseLabel {
        @Override
        public String label() {
            return EnglishLabel.super.label()
                    + "/" + VietnameseLabel.super.label();
        }
    }

    public static void main(String[] args) {
        TextTransform uppercase =
                text -> text.toUpperCase(Locale.ROOT);

        TextTransform pipeline =
                TextTransform.trim().andThen(uppercase);

        System.out.println(pipeline.apply("  java  "));
        System.out.println(pipeline.equals(pipeline));
        System.out.println(new LabelService().label());
    }
}
```

Run on JDK 17 or newer:

```bash
javac FunctionalInterfaceMethodsDemo.java
java FunctionalInterfaceMethodsDemo
```

**Exact stdout:**

```text
JAVA
true
EN/VI
```

Explanation:

1. `@FunctionalInterface` on `TextTransform` is valid because only `apply` is a SAM. `andThen` is an instance default method, `trim` is a static factory; the three `Object` signatures are excluded from the count.
2. `TextTransform.trim()` returns a lambda using the method reference `String::trim`. `andThen(uppercase)` returns a new lambda that trims whitespace and then converts to uppercase using `Locale.ROOT`. Hence `"  java  "` becomes `"JAVA"`.
3. `pipeline.equals(pipeline)` is `true` because an object equals itself under the reflexive contract of `equals`; this **does not** imply equality between two separately created lambdas.
4. `LabelService` must override `label()` due to two conflicting default methods. `EnglishLabel.super.label()` and `VietnameseLabel.super.label()` call each specified implementation, producing `"EN/VI"`.

## 8. Common mistakes

### Mistake 1: Thinking `default`/`static` removes the SAM

```java
// VALID: only one abstract method.
@FunctionalInterface
interface Operation {
    int apply(int n);
    default int twice(int n) { return apply(n) * 2; }
    static Operation identity() { return n -> n; }
}
```

This is an **illustrative definition**. `default` and `static` have their own implementations and add no abstract method. `Operation op = n -> n + 1;` still compiles.

### Mistake 2: Two independent abstract methods

```java
// INVALID: cannot use @FunctionalInterface, cannot be a lambda target.
@FunctionalInterface
interface InvalidOperation {
    int calculate(int n);
    int validate(int n);
}
```

Removing the annotation does not turn this interface into a functional interface; it only removes the annotation's static check. You must redesign it to have one SAM or use a class implementing both methods if both are needed.

### Mistake 3: Interface with only `Object` methods

```java
// INVALID: no functional abstract method beyond Object.
@FunctionalInterface
interface ObjectOnly {
    boolean equals(Object other);
    String toString();
}
```

`Object` signatures do not become SAMs; the interface lacks a new abstract method needed for a lambda.

### Mistake 4: Putting `default` on an `Object` method

```java
// INVALID: cannot default-override Object.toString().
interface InvalidToString {
    default String toString() {
        return "label";
    }
}
```

Override `toString` on a class if that is the class's responsibility, or give the default method its own name such as `displayLabel()`.

### Mistake 5: Calling a `static` method through an instance or implementing class

```java
// Assume TextTransform is the interface from the combined example.
// VALID:
TextTransform trim = TextTransform.trim();

// INVALID: an interface static method cannot be called via an object.
// trim.trim();
```

This illustrates call syntax; `TextTransform` in the combined example is a nested interface, so the statement must be placed in a context that can access the type properly.

### Mistake 6: Assuming a `default` method always takes priority

If a superclass has a matching concrete instance method, that method can be chosen instead of the interface's default method. If two conflicting default methods are inherited from peer interfaces, you must override in the class to resolve it. Do not rely on the order of `implements A, B` to decide which method is picked; declaration order is not a conflict-resolution rule.

### Mistake 7: Redeclaring `Object` methods without intent

Declaring `equals`, `hashCode`, or `toString` on a functional interface **can be valid**, but is usually unnecessary. It easily misleads readers into thinking the SAM must also handle comparison logic, or that different lambdas will be compared by their code body. If you need equality by business data, design an appropriate domain class/record rather than relying on lambda object identity.

## 9. API design and review checklist

- **Clear SAM:** Is there exactly one abstract behavior that users will supply with a lambda or method reference?
- **Annotation:** Add `@FunctionalInterface` so the compiler protects the intent if the interface is designed as a SAM.
- **Default methods:** Does each method add direct value derived from the SAM, have clear behavior, and avoid muddying the interface's responsibility?
- **Static methods:** Use the interface name to provide factories/helpers; do not expect static methods to be inherited or callable through an instance.
- **Object methods:** Only declarations corresponding to `public` instance methods of `Object` are excluded when counting SAMs. Never create default `equals`/`hashCode`/`toString`.
- **Inheritance conflicts:** When extending an API with a default method, have you checked whether implementing classes also implement other interfaces with same-signature methods?
- **Behavioral design:** Lambdas only need to implement the SAM; default helpers can reuse that behavior, and static factories can return prebuilt lambdas.
- **Verification:** Are there tests covering results from the SAM, default methods, factories, and override branches for conflicts?

### Practice exercises

1. Write `@FunctionalInterface interface PriceRule` with SAM `boolean accept(int amount)`, a `default` method `negate()`, and a `static` factory `atLeast(int minimum)`. Create a lambda checking amounts of 100 or more. Explain why the interface remains functional.
2. Add `boolean equals(Object other);` to `PriceRule`. Explain why it does not increase the SAM count and why it cannot be replaced with `default boolean equals(Object other) { ... }`.
3. Create two interfaces `Printable` and `Loggable` both having `default String label()`. Write a class implementing both and overriding `label()` to resolve the conflict. Verify whether the class can call each `InterfaceName.super.label()`.
4. Try adding `void audit();` to `PriceRule` with no implementation. Explain why the `@FunctionalInterface` annotation and existing lambda expressions become invalid, then design a better way to add the audit operation.

### Official documentation

- [JLS §9.8 — Functional Interfaces](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.8)
- [JLS §9.2 — Interface Members](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.2)
- [JLS §9.4 — Interface Method Declarations](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.4)
- [Java SE 26 — Comparator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html)
- [Java SE 26 — FunctionalInterface](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/FunctionalInterface.html)
