# Default, Static, and Private Methods in Interfaces

In **Java 27**, an `interface` does more than describe the methods an implementing class must provide. An interface can also define shared behavior using **default methods**, provide operations tied to the interface itself using **static methods**, and hide helper logic using **private methods**. Understanding the boundaries among these three groups helps design ergonomic APIs, keep shared rules consistent, and properly resolve conflicts when inheriting multiple interfaces.

This lesson belongs to the **Inheritance and Object Design** chapter of module **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge**. Default and static interface methods have been stable since Java 8; private interface methods since Java 9. All three remain official features in Java 27 without requiring any preview flags. The examples below focus on idioms that remain relevant today.

## 1. Four Categories of Methods in an Interface

An ordinary interface can declare the following types of methods:

| Method kind | Has a body? | Tied to an instance? | Inherited / overridable? | How it is called |
|---|---|---|---|---|
| `abstract` | No | Yes | Requires implementing class to provide it; can be overridden | Through an object |
| `default` | Yes | Yes | Can be inherited and overridden | Through an object |
| `static` | Yes | No | **Not** inherited and not overridden like instance methods | `InterfaceName.method()` |
| `private` | Yes | Yes, unless declared `private static` | **Not** inherited, not overridable | Callable only inside the declaring interface |

Quick structural overview:

```java
interface DocumentView {
    String title(); // implicitly public abstract.

    default String heading() {
        return normalize(title());
    }

    static boolean validTitle(String value) {
        return hasText(value);
    }

    private String normalize(String value) {
        return value == null ? "(untitled)" : value.strip();
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }
}
```

For a method without `private`, `default`, or `static` that ends with `;`, Java implicitly treats it as `public abstract`. Conversely, `default`, `static`, and `private` methods **must have a body**.

Interfaces do not have instance fields; fields declared directly in an interface are `public static final`. Therefore, a default method can use state exposed by the implementing object via methods, but cannot own an instance field belonging to the interface itself.

## 2. Default Methods: Default Behavior for Implementing Objects

A **default method** is an instance method with a body declared using the `default` keyword. If an implementing class does not provide another version and no special inheritance precedence rule applies, objects use the interface's default implementation.

```java
interface Greeter {
    String name();

    default String greeting() {
        return "Hello, " + name() + "!";
    }
}

class Customer implements Greeter {
    private final String name;

    Customer(String name) {
        this.name = name;
    }

    @Override
    public String name() {
        return name;
    }
}
```

Usage:

```java
Greeter greeter = new Customer("Lan");
System.out.println(greeter.greeting());
// Hello, Lan!
```

The `Customer` class only needs to implement `name()`. The default method `greeting()` invokes `name()` on the actual runtime object and builds the greeting. This keeps the **shared policy** inside the interface while letting each implementation supply its own data.

### 2.1. Implementing Classes Can Override

An implementing class can replace the default behavior:

```java
class FormalCustomer implements Greeter {
    @Override
    public String name() {
        return "Minh";
    }

    @Override
    public String greeting() {
        return "Greetings, " + name();
    }
}
```

The overriding method must have an appropriate access level: interface default methods are `public`, so the method in the implementing class must be `public`. The `@Override` annotation lets the compiler verify the override and should always be used.

### 2.2. When Should You Write a Default Method?

Default methods fit well when behavior can be expressed entirely in terms of the interface's **existing contract**, such as a helper for calculation or formatting:

```java
interface Rectangle {
    double width();
    double height();

    default double area() {
        return width() * height();
    }
}
```

An implementing class only needs to provide `width()` and `height()` to gain `area()`. However, verify that the formula truly holds for **every** valid implementation, not just a single current case.

A default method is not automatically the right choice merely to avoid writing code. If classes need shared mutable state, synchronization, resource lifecycles, or substantial internal data, a dedicated class or **composition** can be much clearer.

## 3. Static Methods: Functionality Tied to the Interface Name

A `static` method belongs to the declaring interface and **does not depend on a specific object instance**. Proper invocation syntax:

```java
interface CurrencyRules {
    static boolean isSupported(String code) {
        return "VND".equals(code) || "USD".equals(code);
    }
}

class Checkout implements CurrencyRules {}

class Example {
    public static void main(String[] args) {
        System.out.println(CurrencyRules.isSupported("VND")); // true
        System.out.println(CurrencyRules.isSupported("EUR")); // false

        // Checkout.isSupported("VND");     // Does not compile.
        // new Checkout().isSupported("VND"); // Does not compile.
    }
}
```

Points to remember:

- Call via the **declaring interface name**: `CurrencyRules.isSupported(...)`.
- Interface `static` methods are **not inherited** by `implements` classes or `extends` subinterfaces, so they cannot be called through an implementing class name or an object reference.
- `static` methods have no `this`; they cannot directly invoke an instance method without an object reference.
- An interface `static` method is not overridden via polymorphism. Another class or interface may define a method with the same name under its own rules, but that does not override the declared `static` method.

Appropriate use cases include **factory methods**, input validation, parsing/conversion, and utility operations tightly tied to the interface's contract.

Small factory example:

```java
interface Formatter {
    String format(String input);

    static Formatter trimmed() {
        return String::strip;
    }
}

Formatter formatter = Formatter.trimmed();
System.out.println(formatter.format("  hello  ")); // hello
```

The factory returns an object implementing the interface. `trimmed()` itself is static, whereas `format(...)` is an instance call on `formatter`.

## 4. Private Methods: Reusing Implementation Details Inside an Interface

`private` methods in an interface allow default or static methods to share logic without **expanding the public API**. There are two forms:

| Form | Scope and characteristics |
|---|---|
| `private ReturnType helper(...)` | Interface-private instance method; usable from default or private instance methods |
| `private static ReturnType helper(...)` | Interface-private static method; usable in both static and suitable instance contexts |

Example of two default methods sharing a formatting step:

```java
interface AuditLabel {
    String source();

    default String createdLabel() {
        return decorate("CREATED");
    }

    default String removedLabel() {
        return decorate("REMOVED");
    }

    private String decorate(String operation) {
        return "[" + source() + "] " + operation;
    }
}
```

The `decorate(...)` method can call `source()` on the implementing object. Outside the interface, implementing classes cannot invoke `decorate(...)` or override it to change how default methods behave. Refactoring private logic introduces no new public methods for API consumers.

A helper that does not depend on an instance can use `private static`:

```java
interface NameRules {
    static boolean isValid(String name) {
        return hasText(name) && name.length() <= 50;
    }

    private static boolean hasText(String text) {
        return text != null && !text.isBlank();
    }
}
```

You cannot declare `private abstract` or `private default`. Private interface methods **must have a body** and are not inherited, so they cannot serve as extension hooks for implementers. If you want to require subclasses/implementations to provide behavior, declare a public abstract method.

## 5. Complete Example Using All Three Method Kinds

Save the following snippet as `InterfaceMethodDemo.java` and run with `java InterfaceMethodDemo.java` on JDK 27:

```java
public class InterfaceMethodDemo {
    interface Report {
        String title();

        default String header() {
            return decorate("Report: " + title());
        }

        default String status() {
            return decorate("Ready");
        }

        private String decorate(String text) {
            return "[" + text.strip() + "]";
        }

        static boolean validTitle(String title) {
            return hasText(title);
        }

        private static boolean hasText(String text) {
            return text != null && !text.isBlank();
        }
    }

    record DailyReport(String title) implements Report {}

    public static void main(String[] args) {
        Report report = new DailyReport("Sales");

        System.out.println(Report.validTitle(report.title()));
        System.out.println(report.header());
        System.out.println(report.status());
    }
}
```

Output:

```text
true
[Report: Sales]
[Ready]
```

In this example:

1. `title()` is the interface's abstract method; the `DailyReport` record provides the corresponding `public title()` accessor to satisfy the contract.
2. `header()` and `status()` are default methods inherited from `Report`.
3. `decorate(...)` is a private instance method sharing logic between the two default methods.
4. `validTitle(...)` is a static method called via `Report`.
5. `hasText(...)` is a private static helper; external classes cannot call it.

The example combines finalized record syntax with interface methods officially supported in Java 27.

## 6. Resolving Conflicts When Inheriting Default Methods

Java allows a class to `implements` multiple interfaces and an interface to `extends` multiple interfaces. Consequently, methods with identical signatures can collide. There are three design rules to keep in mind, though each case must still adhere to the JLS overriding and inheritance rules.

### 6.1. Concrete Class Methods Take Precedence

When the superclass hierarchy provides a valid concrete instance method with the same signature as a default method, the **class** behavior wins.

```java
interface Welcome {
    default String message() {
        return "from interface";
    }
}

class Parent {
    public String message() {
        return "from superclass";
    }
}

class Child extends Parent implements Welcome {}

System.out.println(new Child().message()); // from superclass
```

This rule is commonly known as **class wins**. Do not assume a default method ever overrides an existing concrete method in the class hierarchy. If the superclass declares an equivalent **abstract** method, the concrete subclass may still need to implement it explicitly; do not rely on "class wins" to bypass those constraints.

### 6.2. A More Specific Interface Can Override a Parent Interface's Default Method

If a subinterface overrides a superinterface's default method, the implementing class receives the **more specific** version:

```java
interface BaseLabel {
    default String label() {
        return "base";
    }
}

interface DetailedLabel extends BaseLabel {
    @Override
    default String label() {
        return "detailed";
    }
}

class LabelView implements DetailedLabel {}

System.out.println(new LabelView().label()); // detailed
```

Here the inheritance relationship clearly identifies the overridden version. Do not mechanically apply a "shortest path" heuristic to arbitrary independent pairs of interfaces.

### 6.3. Two Independent Default Methods with the Same Signature: Must Resolve Explicitly

Suppose a class implements two unrelated interfaces that both define `default label()`:

```java
interface ShortLabel {
    default String label() {
        return "short";
    }
}

interface LongLabel {
    default String label() {
        return "detailed";
    }
}

// Invalid due to conflicting default methods:
// class BadLabel implements ShortLabel, LongLabel {}

class CombinedLabel implements ShortLabel, LongLabel {
    @Override
    public String label() {
        return ShortLabel.super.label()
                + " / " + LongLabel.super.label();
    }
}
```

`CombinedLabel` explicitly overrides `label()`; the syntax `ShortLabel.super.label()` and `LongLabel.super.label()` invokes the default implementation of each **direct superinterface**. Output:

```text
short / detailed
```

Calls of the form `InterfaceName.super.method()` are valid only in an appropriate context and direct superinterface relationship; you cannot arbitrarily call one on an interface that is not directly inherited or has been shadowed by a more specific superinterface.

Similarly, if a **subinterface** inherits conflicting default methods, it must declare an equivalent method to resolve the conflict (either choosing a specific default implementation or redeclaring it abstract per language rules):

```java
interface UnifiedLabel extends ShortLabel, LongLabel {
    @Override
    default String label() {
        return ShortLabel.super.label();
    }
}
```

**Note:** a subinterface can also hit a conflict if it inherits a default method and an abstract method with the same signature from two different interfaces. The existence of a default implementation does not mean Java automatically picks it to satisfy the other abstract contract.

### 6.4. Do Not Use Default Methods to Override `Object` Methods

An interface cannot define a default method with a signature override-equivalent to a non-private method of `Object` such as `toString()`, `equals(Object)`, or `hashCode()`:

```java
interface InvalidDescription {
    // Does not compile:
    // default String toString() { return "interface"; }
}
```

If shared formatting is needed, define a differently named method such as `description()`, and let the implementing class decide whether to override `toString()` to call it.

## 7. Static and Private Methods Do Not Participate in Default Method Selection

When a class implements an interface, only eligible instance methods participate in inheritance and overriding. Two common points of confusion:

**Static methods are invoked statically via the declaring interface.**

```java
interface First {
    static String name() {
        return "First";
    }
}

interface Second extends First {}

System.out.println(First.name()); // First
// Second.name();                 // Invalid: static methods are not inherited.
```

**Private methods belong to the interface's internal implementation.**

```java
interface Greeting {
    default String greet() {
        return internalGreeting();
    }

    private String internalGreeting() {
        return "Hello";
    }
}

class GreetingImpl implements Greeting {
    // Declaring the same name in the class does not override the interface's private method:
    public String internalGreeting() {
        return "Class greeting";
    }
}
```

`new GreetingImpl().greet()` still returns `"Hello"`, because the call to `internalGreeting()` inside `Greeting.greet()` refers to the interface's private method and is not overridden. If behavior needs to vary per implementing class, declare an appropriate `public abstract` or `default` hook.

## 8. Interfaces with Lambdas and Functional Interfaces

An interface with **a single functional abstract method** can still be a `@FunctionalInterface` even if it contains multiple default, static, or private methods. Those implemented methods do not increase the count of abstract methods defining the lambda contract.

```java
@FunctionalInterface
interface TextConverter {
    String convert(String text);

    default String convertTrimmed(String text) {
        return convert(normalize(text));
    }

    private String normalize(String text) {
        return text == null ? "" : text.strip();
    }

    static TextConverter uppercase() {
        return text -> text.toUpperCase(java.util.Locale.ROOT);
    }
}

TextConverter converter = TextConverter.uppercase();
System.out.println(converter.convertTrimmed("  java  ")); // JAVA
```

This snippet illustrates how a static factory creates a lambda, a default method adds shared behavior, and a private method holds internal normalization. For a potentially `null` reference, `convertTrimmed` sanitizes the input before passing it to the lambda.

## 9. Choosing the Method Kind by Responsibility

| Need | Usually appropriate choice | Reason |
|---|---|---|
| Every class must supply its own behavior | Abstract method | Expresses a mandatory contract |
| Behavior is valid for most/all implementations and relies only on existing API | Default method | Reuses behavior while still allowing overrides |
| Factory, parser, or validation not requiring an instance | Static method | Named functionality grouped with the interface |
| Shared logic among default methods needing an instance | Private instance method | Hides details and avoids duplication |
| Helper logic not needing an instance, used in static/default methods | Private static method | Internal reuse within the interface |
| Complex behavior with many dependencies or its own state | Service class or composition | Separates concerns and supports independent change and testing |

### 9.1. When Extending a Published API

A historical motivation for default methods was allowing **behavior additions** to interfaces in many scenarios without forcing every existing implementing class to be rewritten immediately. Example:

```java
interface DeviceStatus {
    boolean online();

    default String stateLabel() {
        return online() ? "ONLINE" : "OFFLINE";
    }
}
```

Classes that already implement `online()` gain `stateLabel()`. However, **not every default method addition guarantees absolute compatibility**: the new name and signature might collide with methods from other interfaces or existing class methods. When publishing library APIs, evaluate source and binary compatibility against actual usage.

### 9.2. Design Principles to Uphold

1. **Keep contracts small and clear:** a default method must have uniform semantics across all intended implementations.
2. **Respect inheritance rules:** when combining multiple interfaces, proactively check for signature collisions and resolve conflicts via explicit overrides.
3. **Avoid surprising side effects:** a default method should not silently mutate state or perform heavy I/O unless its name and contract clearly indicate it.
4. **Hide helpers with `private`:** avoid exposing implementation-only helpers in the public API.
5. **Call static methods via the interface name:** keeps global operations distinct from object instance behavior.
6. **Do not force state onto interfaces:** if instance data and complex lifecycles are needed, consider composition, dependency injection, or an appropriate class type.

## 10. Common Errors and Fixes

| Error | Symptom | Resolution |
|---|---|---|
| Missing `default` on an instance method with a body | Compiler rejects an abstract method having a body | Declare `default`, or remove the body to make it abstract |
| Writing `default static` or `private default` | Illegal modifier combination | Pick one valid kind; `private static` is allowed |
| Declaring a default method matching `Object.toString()`/`equals()` | Compile error | Rename to a distinct behavioral method |
| Calling `Interface.staticMethod()` on an object or implementing class | Method not found | Call through the declaring interface name |
| Assuming a private helper can be overridden | Defining a same-named method in a class leaves default method behavior unchanged | Design a public hook if customization is needed |
| Two independent interfaces provide defaults with the same signature | Inheritance conflict | Override publicly and define explicit behavior |
| Overriding a default method with weaker access than `public` | Access-reduction compile error | Declare the implementing method `public` |
| Placing overly complex business logic in default methods | Hard to test, hard to evolve, unclear dependencies | Move logic to a dedicated component and call via contract |

## 11. Check Your Understanding

### Exercise 1: Predict the Output

```java
interface A {
    default int value() {
        return 10;
    }
}

interface B extends A {
    @Override
    default int value() {
        return 20;
    }

    static int scale(int n) {
        return n * 2;
    }
}

class C implements B {}

System.out.println(new C().value());
System.out.println(B.scale(3));
```

The outputs are `20` and `6`, respectively. `B` overrides `A`'s default method, so `C` inherits the more specific version. The `scale` method is called via `B`; it cannot be called as `C.scale(3)`.

### Exercise 2: Redesign an Interface

Suppose three payment classes must perform a shared transaction-ID validation step, while each class implements `pay()` differently. Sketch an interface with:

- An abstract method `pay(String transactionId)`.
- A default method `payVerified(String transactionId)` that checks the input before calling `pay(...)`.
- A private static helper checking whether a string is null or contains only whitespace.
- A static factory or utility only if genuinely needed, avoiding adding methods just for completeness.

Hint: the condition `transactionId == null || transactionId.isBlank()` is suitable for rejecting invalid values before invoking `pay(...)`.

## 12. Official References

- [Java SE 27 — Java Language Specification §9.4: Method Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.4): method kinds, modifiers, private/default/static, and restrictions.
- [Java SE 27 — Java Language Specification §9.4.1: Inheritance and Overriding](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.4.1): inheritance rules, overriding, and resolving default method conflicts.
- [Java SE 27 — Java Language Specification §9.4.3: Interface Method Body](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.4.3): body requirements for default, static, private, and abstract methods.
- [Java SE 27 — Java Language Specification §9.8: Functional Interfaces](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.8): defining functional interface contracts and interaction with lambdas.
- [Java SE 27 — Java Language Specification §8.4.8](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.4.8): inheritance, overriding, and hiding of methods in class hierarchies.
