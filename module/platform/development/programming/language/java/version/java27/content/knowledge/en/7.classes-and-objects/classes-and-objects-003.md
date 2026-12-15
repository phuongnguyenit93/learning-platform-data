# Constructors, `this`, and Object Initialization Order

In Java 27, the `new` statement does not only allocate memory; it also initiates an initialization sequence: default field values, constructor calls, superclass and subclass initializers, and then the constructor body. Mastering this order helps you build objects with valid state, avoid `null` errors, and understand why some methods might observe uninitialized data.

This lesson belongs to the **Classes and Objects** chapter in **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge**. The examples use rules officially standardized in Java 27, including **Flexible Constructor Bodies** (finalized in Java 25), without relying on legacy APIs/syntax or preview features.

Objectives: write and overload constructors; use `this` and `super` appropriately; analyze the execution order of `static`, field initializers, instance initializers, and constructors; and organize safe input validation.

## 1. What is a constructor?

A **constructor** is a member of a class executed during the creation of an instance, typically used to establish initial state and enforce object validity constraints.

```java
public class Product {
    private final String code;
    private final int quantity;

    public Product(String code, int quantity) {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("Invalid product code");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException("Quantity cannot be negative");
        }
        this.code = code.strip();
        this.quantity = quantity;
    }

    public String code() {
        return code;
    }

    public int quantity() {
        return quantity;
    }

    public static void main(String[] args) {
        Product p = new Product(" P-001 ", 5);
        System.out.println(p.code() + ": " + p.quantity());
    }
}
```

Save as `Product.java` and run `java Product.java` with JDK 27. Output: `P-001: 5`.

| Characteristic | Constructor | Regular method |
|---|---|---|
| Name | Must match the class name exactly | Chosen by the author |
| Return type | None declared, **not even `void`** | Has a return type or `void` |
| Purpose | Initialize an instance | Perform behavior |
| Overloading | Yes, by parameter list | Yes |
| Inheritance / overriding | Not inherited, not overridden | Possible according to Java rules |
| Access modifier | `public`, `protected`, package-private, `private` | As declared |

`public void Product() { }` is a **method** named `Product`, not a constructor. A constructor cannot be declared `static`.

## 2. Default constructor, no-arg constructor, and overloading

### 2.1. When does Java auto-generate a constructor?

If an ordinary class **declares no constructors at all**, the compiler provides a parameterless *default constructor*. The access level of the default constructor matches the access level of the class in typical cases.

```java
class Settings {
    boolean enabled;
}

// Can use:
Settings s = new Settings();
System.out.println(s.enabled); // false
```

Once any constructor is declared, Java **does not generate** a default constructor:

```java
class Settings {
    final boolean enabled;

    Settings(boolean enabled) {
        this.enabled = enabled;
    }
}

// new Settings(); // Compile error.
```

The **default constructor** is the parameterless constructor provided by the compiler; a **no-arg constructor** refers to any constructor with no parameters, including one you write yourself. In inheritance, an implicit `super()` call is only valid if the superclass has an accessible no-arg constructor. If the superclass only has parameterized constructors, the subclass must choose an appropriate `super(args)`.

### 2.2. Constructor overloading and constructor chaining

Multiple constructors in the same class are distinguished by the number, order, or types of their parameters. You can use `this(...)` for one constructor to delegate to another constructor.

```java
public class ConnectionOptions {
    private final String host;
    private final int port;

    public ConnectionOptions(String host) {
        this(host, 443);
    }

    public ConnectionOptions(String host, int port) {
        if (host == null || host.isBlank()) {
            throw new IllegalArgumentException("Host must not be blank");
        }
        if (port < 1 || port > 65_535) {
            throw new IllegalArgumentException("Port out of range");
        }
        this.host = host.strip();
        this.port = port;
    }

    public String endpoint() {
        return host + ":" + port;
    }

    public static void main(String[] args) {
        System.out.println(new ConnectionOptions("example.com").endpoint());
        System.out.println(new ConnectionOptions("localhost", 8080).endpoint());
    }
}
```

Output:

```text
example.com:443
localhost:8080
```

Centralizing data validation in the primary constructor avoids repeating logic across constructor variants. You cannot overload solely by parameter names or access modifiers.

## 3. Distinguishing `this`, `this(...)`, and `super(...)`

| Syntax | Meaning | When to use |
|---|---|---|
| `this.field` | Accesses a field of the current object | Disambiguating a field from a local variable/parameter of the same name |
| `this.method()` | Calls a method on the current object | When you want to explicitly show the receiver |
| `this(...)` | Calls another constructor of the **same class** | Sharing a single initialization workflow |
| `super(...)` | Calls a constructor of the **direct superclass** | Passing arguments and initializing the superclass's portion of state |
| `super.method()` | Calls the superclass version of a method per Java rules | Inside a valid instance context |

Example of `this.field`:

```java
class Member {
    private final String name;

    Member(String name) {
        this.name = name; // Left-hand side: field; right-hand side: parameter.
    }
}
```

`this` denotes the current object within a valid instance context. `this` cannot be used in a `static` method. When invoking `this(...)` or `super(...)` inside a constructor, it is a **special constructor invocation**, not an ordinary method call.

Each constructor may contain **at most one** explicit constructor invocation. You cannot place both `this(...)` and `super(...)` in the same constructor body; nor can you create a cyclic `this(...)` invocation chain (directly or indirectly).

```java
class InvalidChain {
    // Invalid examples:
    // InvalidChain() { this(1); }
    // InvalidChain(int number) { this(); }
}
```

## 4. Calling the superclass constructor with `super(...)`

A subclass needs to initialize the state managed by its superclass as well. Choose the right superclass constructor:

```java
class Account {
    private final String id;

    Account(String id) {
        this.id = id;
    }

    String id() {
        return id;
    }
}

class PremiumAccount extends Account {
    private final int points;

    PremiumAccount(String id, int points) {
        super(id);
        if (points < 0) {
            throw new IllegalArgumentException("Points must be non-negative");
        }
        this.points = points;
    }
}
```

If you omit `super(id)` and do not call `this(...)`, Java attempts to call `super()`. Because `Account` has no no-arg constructor, the subclass will fail to compile. Constructors are not inherited like methods; a subclass must invoke its superclass constructor through the initialization mechanism.

## 5. Default value layers and initialization order

To understand execution order, you must distinguish **class initialization** from **instance initialization**.

**Class initialization** runs `static` field initializers and `static { }` blocks in their order of appearance in the class when the class is initialized by the JVM. This happens once per class lifecycle (and class loader), not repeated on every `new`; when a subclass needs initialization, its superclass is initialized first according to language rules.

**Instance initialization** happens whenever an individual object is created. Before initializers or constructors perform assignments, all instance fields—including fields declared in superclasses—already receive **default values**.

| Field category | Default value |
|---|---|
| `byte`, `short`, `int`, `long` | `0` (of the corresponding type) |
| `float`, `double` | `0.0` (of the corresponding type) |
| `char` | NUL character (Unicode U+0000) |
| `boolean` | `false` |
| References, e.g. `String` or `List` | `null` |

**Local** variables do not automatically receive these default values; Java requires local variables to be definitely assigned before they are read.

### 5.1. Typical workflow for `new Child()`

For constructors without statements prior to the `super(...)`/`this(...)` call, the order can be visualized as follows:

```mermaid
flowchart TD
    A["Class initialization when needed: superclass static before subclass"] --> B["Allocate object and assign default values to all fields"]
    B --> C["Follow constructor chain, invoke superclass constructor"]
    C --> D["Superclass field initializers and instance initializers in source order"]
    D --> E["Superclass constructor body"]
    E --> F["Subclass field initializers and instance initializers in source order"]
    F --> G["Subclass constructor body"]
    G --> H["Initialization complete"]
```

Within each class, field initializers and instance blocks **interleave in exact order of appearance**—not all fields are assigned first before running initializer blocks. If there are multiple inheritance levels, instance initialization proceeds from the ancestor class down to the concrete subclass. The case where a constructor has a **prologue** before `super(...)`/`this(...)` is covered in section 7; some statements may execute earlier than shown in the basic diagram.

## 6. Example observing execution order

Save the entire example in `InitializationTimeline.java`:

```java
public class InitializationTimeline {
    static int log(String event) {
        System.out.println(event);
        return 1;
    }

    static class Parent {
        static int parentStatic = log("P-static");
        int parentField = log("P-field");

        {
            log("P-instance-block");
        }

        Parent() {
            log("P-constructor");
        }
    }

    static class Child extends Parent {
        static int childStatic = log("C-static");
        int firstField = log("C-field-1");

        {
            log("C-instance-block");
        }

        int secondField = log("C-field-2");

        Child() {
            log("C-constructor");
        }
    }

    public static void main(String[] args) {
        System.out.println("First time:");
        new Child();
        System.out.println("Second time:");
        new Child();
    }
}
```

Run: `java InitializationTimeline.java`.

```text
First time:
P-static
C-static
P-field
P-instance-block
P-constructor
C-field-1
C-instance-block
C-field-2
C-constructor
Second time:
P-field
P-instance-block
P-constructor
C-field-1
C-instance-block
C-field-2
C-constructor
```

The lines `P-static` and `C-static` appear only once because the two classes are initialized before the first object creation. The second `new` still runs all **instance initializers** and constructor bodies, without repeating class initialization.

## 7. Flexible Constructor Bodies: key points in Java 27

**Flexible Constructor Bodies** (JEP 513) became a finalized feature in Java 25 and continues to be supported in Java 27. Therefore, the old rule that `super(...)` or `this(...)` **must always be the very first statement** no longer holds.

A constructor is allowed to contain statements before an explicit constructor invocation. The part before it is called the **prologue**, and the part after is the **epilogue**. This is useful for validating, transforming, or normalizing arguments **before** passing them to the superclass constructor.

```java
public class FlexibleConstructorDemo {
    static class Parent {
        Parent(String label) {
            System.out.println("Parent: " + label);
        }
    }

    static class Child extends Parent {
        Child(String rawLabel) {
            if (rawLabel == null || rawLabel.isBlank()) {
                throw new IllegalArgumentException("Invalid label");
            }
            String normalized = rawLabel.strip();
            super(normalized);
            System.out.println("Child is ready");
        }
    }

    public static void main(String[] args) {
        new Child("  hello  ");
    }
}
```

Output:

```text
Parent: hello
Child is ready
```

This example is valid in Java 27 and **does not require** `--enable-preview`. If the argument is invalid, the program throws an exception right in the prologue, before invoking `Parent(...)`.

### 7.1. Restrictions of the early construction context

In an *early construction context* (the prologue and the argument expressions of `super(...)`/`this(...)`), the current object cannot be used as a fully ready instance: specifically, you cannot **read instance fields**, call instance methods, or use `this` and `super` in restricted ways.

```java
class EarlyUse {
    private String label = "default";

    EarlyUse(String input) {
        // The following object reads are invalid if placed before super():
        // System.out.println(this.label);
        // System.out.println(label);
        // this.toString();
        super();
        this.label = input;
    }
}
```

You can use parameters, local variables, and instance-independent computations in the prologue. A subtle detail of Java 27: in certain cases, **direct assignment** to a field of the exact class being constructed is allowed before `super(...)`, even though reading that field remains restricted. Field initializers that run after the superclass constructor call can **overwrite** an early assignment. Therefore, use this pattern deliberately and test thoroughly; for typical code, validating parameters before `super(...)` is usually easier to understand.

A prologue can also precede `this(...)`. Even so, you must not create circular constructor call chains, and each constructor body may still contain at most **one** explicit constructor invocation.

## 8. `this(...)` does not re-initialize instance fields

To observe the order when constructors delegate to each other:

```java
public class DelegationOrder {
    private int number = show("Field initializer");

    {
        show("Instance block");
    }

    DelegationOrder() {
        this(10);
        show("No-arg constructor body");
    }

    DelegationOrder(int number) {
        this.number = number;
        show("Int constructor body");
    }

    private static int show(String message) {
        System.out.println(message);
        return 0;
    }

    public static void main(String[] args) {
        new DelegationOrder();
    }
}
```

Output when running `java DelegationOrder.java`:

```text
Field initializer
Instance block
Int constructor body
No-arg constructor body
```

The no-arg constructor delegates to the constructor taking an `int`. The field initializer and instance initializer of `DelegationOrder` run **once**; after the `int` constructor finishes, the remainder of the no-arg constructor body executes.

If the prologue, superclass constructor call, initializer, or constructor body throws an exception, the `new` expression does not return a completely initialized object to the caller.

## 9. Risk of calling overridable methods from constructors

**Dynamic dispatch** in Java is active even while an object is being constructed. A superclass constructor calling a method that can be overridden by a subclass will execute the subclass's version **before** the subclass finishes its initializers:

```java
public class OverrideDuringConstruction {
    static class Base {
        Base() {
            show();
        }

        void show() {
            System.out.println("Base");
        }
    }

    static class Derived extends Base {
        private String label = "Ready";

        @Override
        void show() {
            System.out.println(label);
        }
    }

    public static void main(String[] args) {
        new Derived();
    }
}
```

Output:

```text
null
```

`Base()` calls `show()`, and Java dispatches to `Derived.show()`. At that point `Derived.label` still holds its default value `null`; the `"Ready"` field initializer has not executed yet.

To avoid bugs, do not invoke overridable methods from constructors or instance initializers. Do not publish `this` prematurely to listeners, shared variables, or concurrent tasks that might access the partially constructed object. You can use `private` methods or `static` helpers for initialization steps independent of dynamic dispatch.

## 10. Constructors, `final`, and `record` in modern Java

For a `final` instance field that is not initialized at declaration (*blank final*), the compiler requires a value to be assigned according to **definite assignment** rules along all paths that complete the constructor normally. Constructors are a good place to enforce invariants:

```java
final class EmailAddress {
    private final String value;

    EmailAddress(String value) {
        if (value == null || value.isBlank() || !value.contains("@")) {
            throw new IllegalArgumentException("Invalid email");
        }
        this.value = value.strip();
    }
}
```

The `final` keyword prevents reassigning the **field's reference**, not making the referenced object itself immutable. If storing a mutable list or structure, consider defensive copying.

If you only need to represent a group of values, `record` is a stable construct and supports **compact canonical constructors**:

```java
record Money(String currency, long minorUnits) {
    Money {
        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Missing currency");
        }
        currency = currency.strip().toUpperCase(java.util.Locale.ROOT);
        if (minorUnits < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
    }
}
```

In a compact constructor, `currency` and `minorUnits` are **implicit parameters**. After the constructor body completes normally, the compiler automatically assigns them to the corresponding component fields. Do not assign `this.currency` directly inside a compact constructor body. A record cannot arbitrarily extend an ordinary class; a canonical constructor does not explicitly call `super(...)`, while secondary constructors must delegate to the canonical constructor via `this(...)` according to record rules.

## 11. Common errors

| Symptom | Cause | Solution |
|---|---|---|
| `new Type()` fails to compile | The class declared parameterized constructors, leaving no no-arg constructor | Declare a no-arg constructor or pass the proper arguments |
| Subclass constructor fails to compile | Implicit `super()` has no valid target | Use an appropriate `super(args)` |
| Cyclic constructor call | A `this(...)` chain loops back to itself | Choose a primary constructor and delegate in one direction |
| Field initializer value "gets lost" | Constructor overwrites it, or an early assignment is overwritten by an initializer | Trace assignment order and centralize field setup responsibility |
| Overridden method observes `null` / `0` | Method runs before the subclass finishes initialization | Avoid calling overridable methods from constructors |
| Error using `this` before `super(...)` | Invalid instance access in an early construction context | Process only permitted data, such as parameters and local variables |
| `static` runs once, contrary to expectation | Confusing class initialization with per-object creation | Distinguish class lifecycle from instance lifecycle |
| Object used with incomplete state | `this` escapes the constructor prematurely | Share the object only after initialization completes |

### Self-check on execution order

```java
class Sample {
    int value = 4;

    Sample() {
        this(3);
        value += 2;
    }

    Sample(int value) {
        this.value = value;
    }
}

// System.out.println(new Sample().value);
```

The result is **`5`**. The initial default value is `0`; the field initializer assigns `4` once; the `int` constructor assigns `3`; and the remaining body of the no-arg constructor adds `2`, yielding `5`.

## 12. Official references

- [Java SE 27 — JLS §8.8: Constructor Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.8): declarations, overloading, `this(...)`, `super(...)`, and default constructors.
- [Java SE 27 — JLS §12.5: Creation of New Class Instances](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-12.html#jls-12.5): allocation, default values, prologue, and initialization order.
- [Java SE 27 — JLS §12.4: Initialization of Classes and Interfaces](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-12.html#jls-12.4): class initialization, static fields, and `static` blocks.
- [Java SE 27 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html): valid syntax and restrictions of early construction contexts.
- [Java SE 27 — JLS §8.10.4: Record Constructor Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10.4): canonical and compact constructors of records.
