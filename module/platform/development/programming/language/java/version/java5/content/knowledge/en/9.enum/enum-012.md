# Inheritance and Instantiation Restrictions on Enums

## 1. Why Does Enum Strictly Control Object Creation?

With ordinary classes, developers can call constructors, create additional objects, or subclass to develop new types. For certain business domains, however, the set of values must be clearly fixed right in the source code: processing states, priority levels, event types, or fixed choices of a protocol.

`enum` (available since Java 5 and still a vital part of modern Java) guarantees that **the valid instances of an enum type are the constants declared inside that type itself**. Example:

```java
public enum JobStatus {
    NEW, RUNNING, SUCCEEDED, FAILED
}
```

Callers only use the existing values:

```java
JobStatus current = JobStatus.RUNNING;
JobStatus parsed = JobStatus.valueOf("RUNNING");

System.out.println(current == JobStatus.RUNNING); // true
System.out.println(current == parsed);            // true
```

Every time we reference `JobStatus.RUNNING`, we receive the same initialized enum object rather than creating another `JobStatus`. This value set is **closed**: callers cannot generate extra states such as `PAUSED` if the enum declaration does not include it.

This lesson focuses on three questions: **Who creates enum objects? Why can enums not be inherited like ordinary classes? How can behavior be extended?** These are Java 5 fundamentals that remain practical when writing modern Java applications, including asynchronous processing systems, task states, and APIs with explicit type contracts.

## 2. An Enum Is Still a Class, but with Special Rules

An `enum` declaration is not shorthand for `int` or `String`. Java creates a **special class type** with fixed rules governing its superclass, instances, and extensibility:

- `JobStatus`'s direct superclass is `java.lang.Enum<JobStatus>`.
- `java.lang.Enum<E>` provides methods such as `name()`, `ordinal()`, `compareTo()`, and `getDeclaringClass()`.
- Each constant name such as `RUNNING` corresponds to an implicitly generated `public static final` field holding that enum object.
- An enum automatically has `values()` to obtain the constant set and `valueOf(String)` to look up by name; both are generated for **each enum type**.
- An enum type has no `extends` clause because its superclass is already fixed by Java. However, an enum can `implements` one or more interfaces.

The type relationship can be visualized as follows:

```mermaid
classDiagram
    Object <|-- Enum
    Enum <|-- JobStatus
    class Enum {
        +name() String
        +ordinal() int
        +getDeclaringClass() Class
    }
    class JobStatus {
        <<enumeration>>
        NEW
        RUNNING
        SUCCEEDED
        FAILED
    }
```

This is only a conceptual diagram: `JobStatus` inheriting from `Enum<JobStatus>` is mandated by the compiler and Java, **not** by the developer writing `extends Enum<JobStatus>`.

Two important consequences:

1. Enum types provide **type safety**. Even if two enums both have a constant named `RUNNING`, their values belong to different types.
2. Enum types support **identity comparison** via `==`. For two references of the same enum type, `==` accurately checks whether they refer to the same constant. This operator is also safe if one operand is `null`.

```java
JobStatus first = JobStatus.NEW;
JobStatus second = JobStatus.valueOf("NEW");
JobStatus missing = null;

System.out.println(first == second);          // true
System.out.println(missing == JobStatus.NEW); // false
```

**Note:** `valueOf` only looks up existing objects. If no matching name exists, it throws `IllegalArgumentException`; it does not create a new constant.

## 3. When Is an Enum Constructor Called?

An enum can declare constructors and accept parameters for each constant. Constructors are used to set attributes on **the objects created during enum initialization**.

```java
public enum TaskPriority {
    LOW(1, "low"),
    NORMAL(5, "normal"),
    HIGH(10, "high");

    private final int weight;
    private final String wireCode;

    private TaskPriority(int weight, String wireCode) {
        this.weight = weight;
        this.wireCode = wireCode;
    }

    public int weight() {
        return weight;
    }

    public String wireCode() {
        return wireCode;
    }
}
```

When `TaskPriority` is initialized, Java creates the constants `LOW`, `NORMAL`, `HIGH` sequentially in declaration order; for each constant, the corresponding arguments are passed to the constructor. For example, `HIGH(10, "high")` only describes how to construct the constant object `HIGH`; it is **not** syntax allowing constructor invocation from elsewhere.

```java
TaskPriority priority = TaskPriority.HIGH;
System.out.println(priority.weight());   // 10
System.out.println(priority.wireCode()); // high
```

Characteristics of enum constructors:

- Can be explicitly declared `private`, or **omit the access modifier**; in that case the constructor still has `private` access.
- **Cannot** be declared `public` or `protected`.
- Cannot contain an explicit superclass constructor call such as `super(...)` inside an enum constructor.
- Can have multiple constructors with different parameter lists, following Java's overloading rules.
- If no constructor is declared, Java provides a default constructor with `private` access.
- An enum constructor cannot be invoked directly from methods, even a method inside the enum itself.

The `private final` fields in the example are sound design because enum constants are shared long-term across many parts of the program. A `final` reference field can still point to a mutable object; when using `List`, `Map`, or a mutable object as metadata, make defensive copies and design internal data to be immutable.

### 3.1. Initialization Order and Static Field Access Restrictions

In an enum declaration, enum constant fields are initialized before programmer-declared `static` fields. Consequently, an enum's constructor or instance initializer **cannot directly reference** a `static` field of the same enum, unless that field is a compile-time constant (`constant variable`).

Incorrect pattern:

```java
// KHÔNG BIÊN DỊCH: truy cập static field không phải constant variable
enum Channel {
    EMAIL, SMS;

    static final java.util.Map<String, Channel> LOOKUP =
            new java.util.HashMap<>();

    Channel() {
        LOOKUP.put(name(), this);
    }
}
```

Build the lookup table after the enum values have already been created:

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

enum Channel {
    EMAIL, SMS;

    private static final Map<String, Channel> LOOKUP;

    static {
        Map<String, Channel> lookup = new HashMap<>();
        for (Channel channel : values()) {
            lookup.put(channel.name(), channel);
        }
        LOOKUP = Collections.unmodifiableMap(lookup);
    }

    public static Channel fromName(String name) {
        Channel channel = LOOKUP.get(name);
        if (channel == null) {
            throw new IllegalArgumentException("Unknown channel: " + name);
        }
        return channel;
    }
}
```

The key point is **timing** of initialization: only after constants are created can a static initializer iterate over `values()` to set up data depending on those constants.

## 4. Disallowed Instantiation Operations

The following are **intentionally invalid** examples used to recognize language boundaries. Do not include these snippets in a running program.

| Attempted Operation | Result and Cause |
|---|---|
| `new JobStatus()` | Compile error: users cannot instantiate enum types directly. |
| `new JobStatus("RUNNING")` | Compile error: arguments do not bypass the `new` restriction. |
| `class ExtendedStatus extends JobStatus {}` | Compile error: cannot define an ordinary subclass of an enum. |
| `enum ExtendedStatus extends JobStatus { ... }` | Syntax error: enum declarations cannot have `extends`. |
| `class OwnStatus extends Enum<OwnStatus> {}` | Compile error: cannot directly extend `java.lang.Enum` yourself. |
| `public JobStatus() {}` inside an enum | Compile error: enum constructors cannot be `public` or `protected`. |
| `final enum JobStatus { ... }` | Compile error: enums cannot be explicitly marked `final`. |
| `enum GenericStatus<T> { ... }` | Syntax error: enum declarations cannot have type parameters like generic classes. |

Valid syntax example:

```java
enum HttpMethod {
    GET, POST, PUT, DELETE
}

HttpMethod method = HttpMethod.GET;
```

Invalid syntax examples:

```java
// KHÔNG BIÊN DỊCH
// HttpMethod another = new HttpMethod();
// enum CustomMethod extends HttpMethod { PATCH }
// class MyMethod extends HttpMethod {}
```

### 4.1. Can Reflection, clone, or Deserialization Create Extra Enum Instances?

Java protects the invariant of the constant count at multiple layers:

- **Standard reflection:** `Constructor.newInstance(...)` refuses to instantiate an enum type, even if a program attempts to obtain the constructor via reflection.
- **Clone:** `Enum` defines `clone()` as `final` and prohibits cloning enum constants.
- **Java Object Serialization:** specialized serialization for enums preserves the identity of a constant identified by name, rather than constructing an independent copy like ordinary objects.

Hence, `JobStatus.valueOf("RUNNING")` or reading back a constant via Java serialization refers to the existing constant of that type. However, **you should not choose Java native serialization as a long-term interchange format or accept untrusted data** just because of this property; for APIs or databases, design explicit status codes and manage version compatibility.

Do not attempt memory-manipulation techniques or internal APIs to bypass enum rules. Those approaches are outside the language contract and are not a foundation for safe application design.

## 5. Inheritance Rules: When final, When sealed?

A common claim is that "every enum is final." That phrasing is **inaccurate** when an enum has constant-specific class bodies.

According to the modern Java Language Specification:

- If **no** constant has its own class body, the enum is **implicitly `final`**.
- If **at least one** constant has its own class body, the enum is **implicitly `sealed`**. The only permitted direct subclasses are the anonymous classes generated by Java from those constant bodies.
- Programmers cannot place explicit `abstract`, `final`, `sealed`, or `non-sealed` modifiers on an enum declaration.

For example:

```java
enum PlainState {
    READY, BUSY
}
```

`PlainState` is implicitly `final`. Meanwhile:

```java
enum TextTransform {
    TRIM {
        @Override
        String apply(String input) {
            return input.trim();
        }
    },
    REVERSE {
        @Override
        String apply(String input) {
            return new StringBuilder(input).reverse().toString();
        }
    };

    abstract String apply(String input);
}
```

Both `TextTransform.TRIM` and `TextTransform.REVERSE` have their own class bodies. Those bodies generate anonymous classes that are controlled subclasses of `TextTransform`. You cannot declare a third subclass yourself such as `class OtherTransform extends TextTransform`.

**Version context:** Constant-specific class body syntax has existed since Java 5; describing it with the **implicitly sealed** concept appeared in modern Java specifications once Java gained sealed classes. This is current language mechanics, not advice to manually add the `sealed` keyword to enums.

The difference between declared type and runtime class can be observed:

```java
System.out.println(
        TextTransform.TRIM.getDeclaringClass() == TextTransform.class); // true

System.out.println(
        TextTransform.TRIM.getClass() == TextTransform.class);          // false
```

`getClass()` returns the object's concrete runtime class (which may be an anonymous class for a constant with a body); `getDeclaringClass()` always returns **the enum type declaring the constant**. When you need the enum type in a business sense, use `getDeclaringClass()`.

## 6. Extending Behavior with Interfaces

Although an enum cannot inherit from arbitrary classes, it can still **implement interfaces**. This is a very useful way to integrate enums into polymorphic systems.

Suppose a text-processing application has a common contract:

```java
public interface TextOperation {
    String apply(String input);
}
```

A standard group of choices:

```java
import java.util.Locale;

public enum BasicTextOperation implements TextOperation {
    TRIM {
        @Override
        public String apply(String input) {
            return input.trim();
        }
    },
    UPPERCASE {
        @Override
        public String apply(String input) {
            return input.toUpperCase(Locale.ROOT);
        }
    };
}
```

Another group of choices implementing the same interface:

```java
import java.util.Locale;

public enum ExtraTextOperation implements TextOperation {
    LOWERCASE {
        @Override
        public String apply(String input) {
            return input.toLowerCase(Locale.ROOT);
        }
    };
}
```

Calling code depends on the interface:

```java
public static String process(TextOperation operation, String text) {
    return operation.apply(text);
}

// Có thể gọi với hằng số của hai enum khác nhau:
String a = process(BasicTextOperation.TRIM, "  java  "); // "java"
String b = process(ExtraTextOperation.LOWERCASE, "JAVA"); // "java"
```

This **does not add constants to `BasicTextOperation`**. Both enum types maintain their own constant sets, while client code can handle both through `TextOperation`. If the business domain allows independent groups of operations to be added per module, interfaces usually make more sense than trying to build an enum inheritance hierarchy.

An enum can also implement multiple interfaces, inherit default methods from interfaces, and override them when needed, following standard Java rules. Avoid turning every choice into one giant enum holding logic coupled to many external services.

## 7. Are Constant-Specific Bodies Subclasses?

Yes, in terms of the class model generated by Java, though they are subclasses **generated solely inside the enum declaration**.

A common usage pattern is for each option to supply an implementation for the same method:

```java
enum RetryDelay {
    IMMEDIATE {
        @Override
        long delayMillis(int attempt) {
            return 0L;
        }
    },
    LINEAR {
        @Override
        long delayMillis(int attempt) {
            return Math.multiplyExact(1000L, attempt);
        }
    };

    abstract long delayMillis(int attempt);
}
```

```java
long first = RetryDelay.IMMEDIATE.delayMillis(2); // 0
long second = RetryDelay.LINEAR.delayMillis(3);   // 3000
```

For an `abstract` method declared in an enum, **every constant must have an implementing body**. If you omit a constant's body, the compiler detects the missing implementation. An enum can define non-abstract shared methods; individual constants with bodies can override those methods when needed.

Anonymous classes tied to constants:

- Cannot declare their own constructors.
- Do not allow external callers to create extra objects.
- Do not open up `extends RetryDelay` from an ordinary class.
- Should not store per-request mutable state because each constant is a shared object.

**Choosing where to implement:** Simple, fixed behavior tightly tied to each constant can live inside the enum. Behavior depending on databases, HTTP clients, transactions, user permissions, or dynamic configuration should live in corresponding services/strategies, using the enum as a selection key if needed.

## 8. Why Enums Fit Singletons and Practical Limitations

Because extra instances of an enum constant cannot be created via standard Java mechanisms, the following type can represent a shared object:

```java
import java.util.concurrent.atomic.AtomicLong;

public enum SequenceGenerator {
    INSTANCE;

    private final AtomicLong sequence = new AtomicLong();

    public long next() {
        return sequence.incrementAndGet();
    }
}
```

```java
long id = SequenceGenerator.INSTANCE.next();
```

Here `INSTANCE` is a unique enum constant within the scope of the type definition in its corresponding class loader. Class initialization has thread-safe synchronization guaranteed by the JVM. However, **safe constant creation does not mean all mutable internal data is automatically thread-safe**; for instance, `AtomicLong` is used here for atomic counter updates.

Practical limitations to remember:

- "One constant" does not mean "one unique instance across an entire distributed system." Each JVM or class loader can load the class separately.
- An unmodifiable `private final long` variable cannot serve as a counter; yet an unsynchronized mutable field easily suffers from race conditions.
- Do not use an enum singleton to store per-request, per-user, or per-transaction context.
- In applications with dependency injection and multiple test environments, a DI-managed service may make swapping dependencies and controlling lifecycle easier.

The enum singleton pattern remains a valid tool in modern Java, but should be chosen based on dependency models and object lifecycles.

## 9. Distinguishing "Cannot Create New Instances" from "Obtaining New References"

Certain operations are easily confused:

```java
JobStatus a = JobStatus.RUNNING;
JobStatus b = JobStatus.valueOf("RUNNING");

JobStatus[] first = JobStatus.values();
JobStatus[] second = JobStatus.values();

System.out.println(a == b);             // true
System.out.println(first == second);    // false: hai mảng khác nhau
System.out.println(first[1] == a);      // true: cùng hằng số RUNNING
```

Each call to `values()` returns a **new array**, yet the elements inside are still references to the already-created enum objects. Replacing an element inside the array returned by `values()` does not add, remove, or replace the enum's actual constants.

Comparison:

| Expression | Creates a New Enum Object? | Meaning |
|---|---|---|
| `JobStatus.NEW` | No | Obtains a reference to an existing constant |
| `JobStatus.valueOf("NEW")` | No | Looks up the constant by name |
| `JobStatus.values()` | No | Creates a new array referencing the constants |
| `EnumSet.of(JobStatus.NEW)` | No | Creates a collection holding enum references |
| `new JobStatus()` | Does not compile | Not a permitted syntax |
| `new TaskPriority(1, "low")` | Does not compile | Cannot call an enum constructor directly |

The key distinction is that **creating a new collection or array** does not mean **creating a new enum instance**.

## 10. What Do Inheritance Restrictions Protect?

Preventing arbitrary instantiation and subclassing lets code rely on a known set of values:

```java
static String describe(JobStatus status) {
    return switch (status) {
        case NEW -> "Chưa chạy";
        case RUNNING -> "Đang chạy";
        case SUCCEEDED -> "Hoàn thành";
        case FAILED -> "Thất bại";
    };
}
```

The snippet above uses a **switch expression**, standardized in Java 14 and available in modern Java versions. At compile time, the compiler can verify that all enum cases are exhaustively handled. If a new constant is added to `JobStatus`, source code containing a switch expression without `default` like the one above will have to be reviewed and updated.

An enum with constant-specific class bodies is still a **closed value set**. This makes enums suitable for:

1. Expressing states defined in an application contract.
2. Exhaustively checking business branches during development.
3. Serving as `EnumSet` elements or `EnumMap` keys with a fixed type.
4. Clearly communicating meaning across modules in the same program.

On the other hand, when **registering new options at runtime** is needed, enums are not the right tool. You can use interfaces, registries, or configuration-managed data objects. For domains with multiple data shapes and a closed structure, `sealed interface` or `sealed class` (available since Java 17) is another option for representing typed variants, though they do not completely replace an enum's concept of a set of singleton constants.

## 11. Notes When Changing an Enum Definition

Because adding, removing, and renaming constants are **type structure** changes, these edits must be reviewed in many places:

- **Java source:** `switch` statements, state tables, and transition rules may need new branches.
- **Database/API:** `name()` returns the declared name, so renaming can prevent old data from decoding. Never use `ordinal()` as a storage key because declaration order can change.
- **Serialization:** Java serialization identifies enums by name; renaming or removing constants can render old serialized data incompatible.
- **Integration:** When a sender emits a new constant while the receiver still runs an older version, the receiver may not recognize that value. Explicitly define a policy for unknown codes.

Therefore, if an enum must be represented outside the application, define a **stable interchange code** rather than relying on `name()` or constant position:

```java
public enum DeliveryStatus {
    PREPARING("preparing"),
    IN_TRANSIT("in_transit"),
    DELIVERED("delivered");

    private final String code;

    DeliveryStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    public static DeliveryStatus fromCode(String code) {
        for (DeliveryStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Unsupported status: " + code);
    }
}
```

This approach still does not allow creating arbitrary states: `fromCode` only maps codes back to declared constants. It decouples **external data contracts** from **Java source constant names**.

## 12. Self-Check Practice Exercise

**Context:** A notification system allows three levels: `LOW`, `NORMAL`, `URGENT`. Each level has an interchange code and a maximum handling timeout. The system also supports several notification methods.

Complete the requirements:

1. Create `enum AlertLevel` with three constants; each constant receives `code` and `timeoutSeconds` via a `private` constructor; both fields are `private final`. Write accessor methods to read the data.
2. Try writing `new AlertLevel(...)` and a `public AlertLevel(...)` constructor. Record why the compiler rejects them.
3. Write an interface `NotificationChannel` with a `send(String message)` method. Have two independent enums implement this interface and pass constants into a handler method typed by the interface.
4. Create an enum `DeliveryPolicy` with two constants, each overriding a method that computes wait time; verify the difference between `getClass()` and `getDeclaringClass()` when a constant has a class body.
5. Call `values()` twice; verify the two arrays have different references while corresponding elements are still the same enum objects.
6. Write a switch expression returning a message for each alert level; temporarily add a `CRITICAL` constant and observe the compiler requiring the new branch to be handled.

**Pass criteria:** No `new` used to instantiate enums; no attempt to write `extends` between enums; constructors are not exposed publicly; per-constant data is immutable; functionality extension uses interfaces or constant bodies where appropriate; interchange codes do not rely on `ordinal()`.

## 13. Key Takeaways

- **Enums have a fixed superclass:** `Enum<E>`; do not declare `extends` and do not define ordinary subclasses yourself.
- **Valid objects are the declared constants:** `new`, `clone`, or standard reflection cannot be used to duplicate enums.
- **Constructors exist solely to create constants:** they have `private` access and are used by the compiler during initialization; they cannot be called directly from ordinary code.
- **Enums still support controlled polymorphism:** they can implement interfaces, and constant-specific class bodies can override or implement methods.
- **Do not say every enum is final:** an enum without constant bodies is implicitly `final`; an enum with constant bodies is implicitly `sealed` in the modern specification.
- **Initialization safety differs from mutable state safety:** when shared mutable data is needed, apply appropriate synchronization.
- **Stability of external data is a design decision:** distinguish `name()`, `ordinal()`, and business codes; never use constant ordering for persistence.

### Standard References

- [Java Language Specification, `8.9 — Enum Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9)
- [Java Language Specification, `8.9.1 — Enum Constants](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9.1)
- [Java Language Specification, `8.9.2 — Enum Body Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9.2)
- [Java API — java.lang.Enum](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Enum.html)
