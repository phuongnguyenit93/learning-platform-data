# Statements Before and After Explicit Constructor Invocations

Flexible Constructor Bodies allow a constructor to have statements both before and after an explicit `super(...)` or `this(...)` constructor invocation. The preceding section is used to validate parameters, compute arguments, and where appropriate initialize fields of the class being constructed. The following section runs once the delegated constructor invocation has completed, so it can interact with the current object just like a normal constructor body.

**On JDK 27, this is a stable language feature since Java 25 via JEP 513.** When compiling with JDK 25 or later, preview does not need to be enabled for Flexible Constructor Bodies. The content below describes the current stable behavior; preview flags previously required in older Java releases are not the current usage.

## 1. Current Constructor Structure

In modern Java, a constructor body can consist of three parts in order:

```java
class Parent {
    Parent(String value) {
        // Initialize superclass state.
    }
}

class Child extends Parent {
    private final String value;

    Child(String input) {
        // Prologue: statements before the constructor invocation
        String normalized = normalize(input);
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("input must not be empty");
        }

        super(normalized); // Constructor invocation

        // Epilogue: statements after the constructor invocation
        this.value = normalized;
        logCreation();
    }

    private static String normalize(String input) {
        return input == null ? "" : input.trim();
    }

    private void logCreation() {
        System.out.println("Created: " + value);
    }
}
```

The two sections have official names:

| Section | Position | Role |
|---|---|---|
| Prologue | `BlockStatements` before the explicit constructor invocation | Validate data, normalize input, compute arguments, and perform permitted preparation steps |
| Constructor invocation | A single `this(...)` or `super(...)` call | Delegate initialization to another constructor of the same class or the direct superclass |
| Epilogue | `BlockStatements` after the constructor invocation | Finalize object state after the delegated constructor finishes |

`this(...)` calls another constructor in the same class. `super(...)` calls a constructor of the direct superclass. A constructor can have at most one explicit constructor invocation; it cannot invoke both `this(...)` and `super(...)` in the same constructor. The invocation must appear directly in the constructor body, not inside an `if`, loop, or nested block.

If a constructor does not write an explicit invocation, Java automatically inserts a no-arg `super()` invocation at the beginning of initialization. In that case, the prologue is empty and the statements written in the constructor body belong to the epilogue. This implicit call is valid only if the superclass has a no-arg constructor accessible to the current constructor.

## 2. Prologue: Preparing Before Calling the Constructor

The prologue runs before `super(...)` or `this(...)`. This is a useful place to validate inputs early, transform data, and construct complex arguments for the invoked constructor.

The example below normalizes a customer code and rejects invalid data before calling the superclass constructor:

```java
import java.util.Locale;

class Entity {
    private final String code;

    Entity(String code) {
        this.code = code;
        System.out.println("Entity created: " + code);
    }
}

final class Customer extends Entity {
    private final String displayCode;

    Customer(String rawCode) {
        String normalized = normalize(rawCode);
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Customer code is required");
        }

        super(normalized);
        this.displayCode = normalized;
    }

    private static String normalize(String value) {
        return value == null ? "" : value.trim().toUpperCase(Locale.ROOT);
    }

    String displayCode() {
        return displayCode;
    }
}
```

In this example, `normalized` is a local variable. `normalize` is a `static` method, so the prologue can call it without accessing the `Customer` object being constructed. If the data is invalid, the constructor throws an exception and the `Entity(...)` invocation does not take place.

The prologue can also compute values for `super(...)` arguments:

```java
class Message {
    Message(String payload) {
        System.out.println("Payload: " + payload);
    }
}

final class JsonMessage extends Message {
    JsonMessage(String source) {
        String payload = source == null ? "{}" : source.trim();
        if (payload.isEmpty()) {
            throw new IllegalArgumentException("Empty payload");
        }
        super(payload);
    }
}
```

After the prologue completes normally, Java evaluates the enclosing class qualifier expression (if the `super` invocation has a qualifier) and the constructor arguments from left to right, and only then invokes the selected constructor. Argument expressions still belong to the early construction context, so they also cannot read fields or call instance methods of the object being created.

The benefit is that the preparation logic can be written as statements with clear variable names, making it easy to read and test. Before this feature was finalized, developers often had to cram entire expressions into `super(...)` arguments or move the logic into a helper method.

## 3. Limits of the Early Construction Context

The prologue and the argument expressions of `this(...)` or `super(...)` belong to the *early construction context*. At this point, the superclass constructor has not finished and the current class's object is not yet ready to be used like a normal object.

In the early construction context, the instance being created cannot be read or used in the usual way. Prohibited cases include:

- Using `this` as a standalone expression or passing the current object to another method.
- Reading a field of the current class or an instance field inherited from the superclass.
- Calling an instance method of the current class, including methods written without a `this` prefix.
- Accessing a superclass field or calling a superclass method via `super`.

The following snippets are invalid:

```java
class InvalidChild extends Parent {
    private String name;

    InvalidChild(String name) {
        System.out.println(this.name); // Error: reading an instance field
        validateName();                // Error: calling an instance method
        super(name);
    }

    private void validateName() {
        // ...
    }
}
```

Constructor invocation arguments also belong to the early construction context. Thus, `super(getName())` is invalid if `getName()` is an instance method of the object being created; `super(this.name)` is likewise invalid because it reads a field via `this`.

Commonly permitted operations in the prologue include:

- Reading constructor parameters and previously declared local variables.
- Declaring local variables, using conditionals, loops, `switch`, blocks, and `throw`.
- Reading constants or `static` fields and calling `static` methods.
- Creating or using independent objects that do not need the instance being created.
- Assigning fields of the class currently being initialized according to the special rule in the next section.

This rule prevents a superclass constructor from observing a subclass object in an uninitialized state through arbitrary instance accesses in the prologue.

## 4. Assigning Fields of the Current Class Before `super(...)`

Flexible Constructor Bodies allow an intentional exception: a constructor can assign fields of the class currently being constructed before calling `super(...)`. This is an initializing assignment, not general instance access. You still cannot read field values, call instance methods, or use operations that need to read the old value like `this.count++` in the prologue.

A useful scenario is when a superclass calls an overridable method in its constructor. Previously, the overridden method could read a subclass field while it still held the default value `0`, `false`, or `null`. With JEP 513, the subclass can assign the field before calling the superclass constructor:

```java
class Base {
    Base() {
        printState();
    }

    void printState() {
        System.out.println("Base state");
    }
}

final class Child extends Base {
    private final int limit;

    Child(int limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("limit must be non-negative");
        }

        this.limit = limit;
        super();
    }

    @Override
    void printState() {
        System.out.println("Child limit: " + limit);
    }

    public static void main(String[] args) {
        new Child(42);
    }
}
```

Output:

```text
Child limit: 42
```

`limit` is a blank `final` field, meaning a `final` field without an initializing expression at its declaration. The prologue assigns the value once before calling `Base()`. When the `Base` constructor calls `printState()`, `Child`'s overridden method reads the value `42`.

There is an initialization-order detail to remember: after the superclass constructor finishes running, Java executes the field initialization expressions and instance initializers of the current class, in textual order. Then the epilogue runs. Therefore, if a field already has an initializer at its declaration, that initializer can overwrite the value assigned in the prologue:

```java
class Base {
    Base() {
        printState();
    }

    void printState() {
        System.out.println("Base state");
    }
}

class ChildWithInitializer extends Base {
    private int level = 1;

    ChildWithInitializer(int level) {
        this.level = level;
        super();
        // After super() and instance initializers, level has the value 1.
    }
}
```

When you need to preserve a value prepared before `super(...)`, use a field without an initializer at its declaration and follow definite assignment rules for `final`. If a field has an initializer, it is usually better to assign the desired value in the epilogue after `super(...)` completes.

The ability to assign fields early does not turn calling overridable methods from a superclass constructor into a good design. The subclass object has still not completed the entire initialization process; the overridden method may depend on other unassigned fields or cause unwanted side effects. Avoid calling overridable methods in a superclass constructor when you control that design.

## 5. Epilogue: Completing After the Constructor Invocation

The epilogue consists of the statements after the constructor invocation. With a `super(...)` call, the epilogue runs after the superclass constructor completes normally and after the current class's field initializers and instance initializers have run. In this section, you can read fields, call instance methods, and use `this` according to normal Java rules.

Example:

```java
class AccountBase {
    AccountBase(String id) {
        System.out.println("Base initialized: " + id);
    }
}

final class Account extends AccountBase {
    private final String id;
    private boolean ready;

    Account(String rawId) {
        String normalized = rawId == null ? "" : rawId.trim();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("id is required");
        }

        super(normalized);

        this.id = normalized;
        this.ready = true;
        logReady();
    }

    private void logReady() {
        System.out.println("Account ready: " + id + ", ready=" + ready);
    }
}
```

In the example, `normalized` is created and checked in the prologue. After `AccountBase(...)` finishes, the epilogue assigns `id`, updates `ready`, and calls `logReady()`. Instance methods are only called at the stage where the object has passed the superclass constructor call.

## 6. Execution Order and Constructor Delegation

To understand the effects of prologue and epilogue, we need to look at the entire initialization chain:

1. Memory for the object is allocated and instance fields receive the default values of their types (`0`, `false`, `null`, ...).
2. Constructor parameters are assigned from the passed-in arguments.
3. The prologue of the current constructor runs, if there is an explicit invocation.
4. The `super(...)` or `this(...)` invocation executes.
5. In the constructor of the chain that executes `super(...)`, after the superclass constructor finishes normally, field initializers and instance initializers of that class run in declaration order.
6. The epilogue of the constructor under consideration runs after the `this(...)` or `super(...)` call returns normally.

When a constructor calls `this(...)`, the called constructor continues the initialization chain. That chain must eventually reach a constructor that calls `super(...)` or uses an implicit `super()`. The class's field initializers and instance initializers are executed in the constructor branch that performs the `super` call, after which that constructor's epilogue runs. When it returns, the epilogue of the constructor that called `this(...)` resumes. Java does not re-run field initializers for each same-class delegation via `this(...)`.

Example of normalizing before `this(...)` and finishing after the delegated constructor returns:

```java
final class User {
    private final String name;
    private final int age;

    User(String rawName) {
        String normalized = rawName == null ? "" : rawName.trim();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("name is required");
        }

        this(normalized, 0);
        System.out.println("Created user: " + this.name);
    }

    User(String name, int age) {
        if (age < 0) {
            throw new IllegalArgumentException("age must be non-negative");
        }

        super();
        this.name = name;
        this.age = age;
    }
}
```

The `User(String rawName)` constructor performs validation before `this(...)`. The two-parameter constructor calls `super()` and initializes the fields. When the two-parameter constructor finishes, the epilogue of the one-parameter constructor continues and can read `this.name`.

A constructor cannot create a direct or indirect cyclic `this(...)` call chain. The compiler detects an error when a constructor eventually calls itself through other constructors.

## 7. Record Constructors

Records do not allow constructors to call `super(...)` directly. A non-canonical constructor (a constructor whose parameter list differs from the component list) must delegate to the canonical constructor using `this(...)`. The prologue can still parse and validate data before this call.

```java
record Size(int width, int height) {
    Size(String text) {
        if (text == null) {
            throw new IllegalArgumentException("size is required");
        }

        String[] parts = text.split("x", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException("Expected WIDTHxHEIGHT");
        }

        int width = Integer.parseInt(parts[0].trim());
        int height = Integer.parseInt(parts[1].trim());
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("Dimensions must be positive");
        }

        this(width, height);
    }
}
```

The `Size(String)` constructor parses the string and checks both dimensions in the prologue, then passes the values to the canonical constructor via `this(width, height)`. The canonical constructor is responsible for setting the record components. A compact canonical constructor is another form: it contains no explicit `this(...)` or `super(...)` call, and the compiler automatically assigns the component fields from the parameters after the compact constructor body finishes.

**Note on preview in JDK 27:** Oracle documentation notes that when preview features are enabled, early-construction restrictions also apply to the entire record constructor code in the context of developing value classes. This is an interaction with a separate preview feature of JDK 27. The examples in this article describe the stable language mode without preview enabled; if a project enables preview for another feature, re-check the corresponding record constructor rules.

## 8. Distinguishing Status by Java Version

The feature went through experimental phases before becoming a stable part of the language:

| Version | JEP | Status |
|---|---|---|
| Java 22 | [JEP 447](https://openjdk.org/jeps/447) | First preview, originally named Statements before `super(...)` |
| Java 23 | [JEP 482](https://openjdk.org/jeps/482) | Second preview, renamed Flexible Constructor Bodies and expanded field assignment rules |
| Java 24 | [JEP 492](https://openjdk.org/jeps/492) | Third preview |
| Java 25 | [JEP 513](https://openjdk.org/jeps/513) | Finalized, became a stable feature |
| Java 26 and Java 27 | — | Continues as a stable language feature |

Because Java 23 only had a preview version, you should not use preview documentation from Java 23 or Java 24 as a guide for enabling the feature in current environments. On JDK 25 and later, use the syntax directly and do not add `--enable-preview` for this feature. For instance, you can compile code with Java 25 compatibility using a newer JDK:

```bash
javac --release 25 Example.java
java Example
```

For new applications or upgrade branches using JDK 25+, keep the code aligned with the stable specification of JEP 513.

## 9. When to Use Prologue and Epilogue

The prologue is useful when a constructor needs to reject invalid data before calling the superclass constructor, compute multi-step arguments, or assign a blank field of the current class before the superclass constructor might invoke an overridden method. The epilogue is suited for finalizing state that depends on an initialized superclass, calling instance methods, and performing lightweight post-initialization steps.

Some practical guidelines:

- Keep the prologue short, deterministic, and easy to test. Prefer parameter validation, string normalization, arithmetic computation, and producing argument values.
- Use early field assignment only when there is an initialization-order reason. Be aware that field initializers can run after `super(...)` and overwrite the value just assigned.
- Do not access instance fields or instance methods in an early construction context. If you need to read object state, move that work to the epilogue.
- Avoid I/O, network access, database queries, lock waiting, or heavy resource initialization in constructors. Use a factory, builder, or explicit initialization step when work has side effects or can fail after long operations.
- Avoid letting superclass constructors call overridable methods. Early field assignment resolves some cases of reading default values, but does not make publishing an incomplete object safe.
- Use `this(...)` to consolidate shared initialization logic into one primary constructor, avoiding duplicated field assignments and validation rules.
- With records, use non-canonical constructors to convert or validate input data and then delegate to the canonical constructor.

## Conclusion

Prologue and epilogue allow organizing initialization cleanly around explicit constructor invocations. The prologue is for input data and preparation steps that do not access the instance being created; the epilogue runs after the delegated constructor and can finalize object state. On Java 25, Java 26, and Java 27, Flexible Constructor Bodies is a stable feature via JEP 513, so current application code does not need preview enabled.

## References

- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513)
- [JEP 492 — Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492)
- [JEP 482 — Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482)
- [JEP 447 — Statements before `super(...)` (Preview)](https://openjdk.org/jeps/447)
- [Oracle Java 27 Language Updates — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html)
- [Java Language Specification, Java SE 27 — §8.8.7 Constructor Body and §8.8.7.1 Constructor Invocations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.8.7)
- [Java Language Specification, Java SE 27 — §12.5 Creation of New Class Instances](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-12.html#jls-12.5)
- [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html)
