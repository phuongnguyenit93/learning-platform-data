# Early Construction Context and Restrictions on Using the Object Being Created

Flexible Constructor Bodies allow placing certain statements before a `super(...)` or `this(...)` invocation in a constructor. As a result, a constructor can validate parameters, compute arguments for the superclass, or prepare certain fields before the superclass constructor runs. Java still strictly controls access to the object being created: during the phase before the constructor invocation, code cannot read or invoke behavior on an incomplete `this`.

This is a change to the Java language, not a library API. The feature has been stable since Java 25; the examples in this article use Java 25 and later syntax and do not require enabling preview.

## Feature Status

Flexible Constructor Bodies evolved through preview releases before becoming an official feature:

| Java Version | JEP | Status |
|---|---|---|
| Java 22 | JEP 447 — Statements before `super(...)` | First preview |
| Java 23 | JEP 482 — Flexible Constructor Bodies | Second preview |
| Java 24 | JEP 492 — Flexible Constructor Bodies | Third preview |
| Java 25 | JEP 513 — Flexible Constructor Bodies | Official, no longer preview |
| Java 26 and Java 27 | — | Stable syntax inherited from Java 25 |

Because this module surveys improvements appearing around Java 23, Java 23 should be understood as a preview milestone of the feature. When writing code for a modern JDK, use the final specification from Java 25 onward; there is no need to copy preview flags from older JDK releases.

## What Phases Does a Constructor Have?

Before Java 22, a statement calling another constructor in the same class (`this(...)`) or a superclass constructor (`super(...)`) had to appear at the start of the constructor body. Flexible Constructor Bodies allow a section of code before that call.

A constructor body can be understood through two parts:

- **Prologue:** the statements preceding an explicit `this(...)` or `super(...)` constructor invocation.
- **Epilogue:** the statements following that constructor invocation. If a constructor does not write an explicit invocation, the statements in the body are considered the epilogue because Java inserts an implicit `super()` call before them.

Example:

```java
class BaseAccount {
    BaseAccount(String owner, long balance) { }
}

class Account extends BaseAccount {
    Account(String owner, long balance) {
        // Prologue: validate and prepare data
        String normalizedOwner = owner.strip();
        if (normalizedOwner.isEmpty()) {
            throw new IllegalArgumentException("owner is required");
        }
        if (balance < 0) {
            throw new IllegalArgumentException("negative balance");
        }

        super(normalizedOwner, balance); // Constructor invocation

        // Epilogue: runs after the superclass constructor completes
        System.out.println("Account initialized");
    }
}
```

`normalizedOwner` is a local variable, computed from the constructor parameter. `super(...)` only runs after the checks in the prologue finish. If a check fails, an exception is thrown and the superclass constructor is not called.

The constructor invocation still appears only once in the constructor body. It must be a `this(...)` or `super(...)` call matching the class structure; you cannot place that call inside separate `if` branches to choose a constructor at runtime.

## What Is an Early Construction Context?

The *early construction context* includes:

1. The statements in the prologue, i.e., the part before `this(...)` or `super(...)`.
2. The argument expressions of that constructor invocation itself.

The second point is very important. Restrictions apply not only to the lines written before `super(...)`; they also apply inside expressions passed to `super(...)` or `this(...)`.

```java
class Parent {
    Parent(int value) { }
}

class Child extends Parent {
    int value;

    Child() {
        super(this.value); // Error: super(...) arguments also belong to the early context
    }
}
```

Java cannot yet allow code to freely use the current object at this stage. The superclass constructor may not have run; the current class's fields may still be at default values (`0`, `false`, `null`), and the current class's initializers have not yet been executed.

## What Is Allowed in an Early Construction Context

The purpose of the prologue is to work with available data without relying on the state of the object being created. Commonly suitable operations include:

- Reading constructor parameters and local variables.
- Declaring local variables and computing intermediate values.
- Calling `static` methods, reading `static` constants, and using utility methods that do not need the current object.
- Validating input data and throwing an exception if invalid.
- Computing arguments to pass to `super(...)` or `this(...)`.
- Directly assigning a field without an initializer declared in the current class itself, under the specific language exception.

Example of validating and normalizing data before calling the superclass constructor:

```java
import java.util.Objects;

class Person {
    Person(String name, int age) {
        // Initialize Person part
    }
}

class Employee extends Person {
    Employee(String name, int age) {
        String checkedName = Objects.requireNonNull(name, "name").strip();
        if (checkedName.isEmpty()) {
            throw new IllegalArgumentException("name is blank");
        }
        if (age < 18) {
            throw new IllegalArgumentException("employee must be an adult");
        }

        super(checkedName, age);
    }
}
```

`Objects.requireNonNull` is a static call and `checkedName` is a local variable, so the prologue does not need to access `this`. This is the proper usage: validate early and pass only valid data to the superclass constructor.

## What Is Restricted

In an early construction context, Java does not allow accessing the object of the class being constructed in the ordinary way. Some easily confused cases:

| Syntax | Allowed? | Reason |
|---|---|---|
| `this.value` to read a field | No | Reads state of an incomplete object |
| `value` to read an instance field of the current class | No | Omitting `this.` does not remove the implicit access to the current object |
| `this.calculate()` or `calculate()` | No | Calls an instance method on the object being created |
| `this::calculate` | No | Creates a method reference bound to the object being created |
| `super.value` or `super.calculate()` | No | Accesses members of the superclass part on the current object |
| `this.value = input` for a blank field declared in the current class itself | Yes, under the conditions below | This is a clearly defined field assignment exception |
| `STATIC_LIMIT` or `validate(input)` as static members | Yes | Does not access the instance being created |
| `input.strip()` where `input` is a `String` parameter | Yes | Calls a method on an already existing object, not `this` |
| `return;` in the prologue | No | A prologue cannot terminate with `return`; use `throw` to stop initialization early |

The following example is invalid:

```java
class BaseDevice {
    BaseDevice() { }
}

class Device extends BaseDevice {
    private int serial;

    Device(int serial) {
        this.serial = serial + 1; // Field assignment exception may be valid if field is blank
        System.out.println(this.serial); // Error: reading field of the object being created
        initialize();                    // Error: calling an instance method
        super();
    }

    private void initialize() { }
}
```

The first assignment line is a special case that can be accepted if `serial` has no initializer and is declared in `Device`. The field read and the instance method call remain prohibited. You cannot generalize the field assignment exception into arbitrary permission to use `this`.

### Conditional Field Assignment Exception

Java allows assigning a field of the object being created before `super(...)`, but the scope of the exception is narrow:

1. The field must be declared in the very class whose constructor is running; you cannot read fields of the current instance, including fields inherited from the superclass, in the early context.
2. The field must have no initializer at its declaration. For example, `private final int id;` is a blank field; `private int id = 1;` does not fall under this exception.
3. A simple assignment `=` must be used on the left-hand side. Operations like `id++` or `id += 1` require reading the current value and are therefore disallowed.
4. The assignment must not be placed inside a lambda or nested class declaration inside the early construction context; these constructs cannot be used to circumvent `this` access restrictions.
5. For `final` fields, definite assignment rules still apply: the field may be assigned only once and every execution path must satisfy Java's initialization requirements.

Valid example:

```java
class Message {
    private final String text;

    Message(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("text is required");
        }

        this.text = text.strip();
        super();
    }
}
```

This example illustrates the exception for assigning a blank field of the class itself. It does not permit reading `this.text` before `super()`; to validate the value, check the `text` parameter before assigning.

## Why Initialize a Field Before the Superclass Constructor?

A superclass constructor may call an overridable instance method. When that call dispatches to the subclass version, the overridden method may observe a subclass field before the subclass's initializers and constructor body run.

Example:

```java
class Base {
    Base() {
        showState();
    }

    void showState() {
        System.out.println("Base");
    }
}

class Child extends Base {
    private final int code;

    Child(int code) {
        this.code = code;
    }

    @Override
    void showState() {
        System.out.println(code);
    }
}
```

When creating `new Child(42)`, the implicit `super()` call runs before the constructor body statements. `Base()` calls `showState()`, which dispatches to `Child.showState()`. At this point `code` has not been assigned, so the program prints `0`; only afterward does `Child`'s constructor assign `42`.

With Flexible Constructor Bodies, a blank field can be assigned before the superclass constructor call:

```java
class SaferChild extends Base {
    private final int code;

    SaferChild(int code) {
        if (code <= 0) {
            throw new IllegalArgumentException("code must be positive");
        }

        this.code = code;
        super();
    }

    @Override
    void showState() {
        System.out.println(code);
    }
}
```

This time `Base()` calls `showState()` after `code` has been assigned in the prologue, so the method prints `42`. This is a specific case that prevents a superclass constructor from observing a subclass field's default value.

However, this technique does not make calling overridable methods in a superclass constructor generally safe. Other fields, especially fields with initializers or state requiring multiple setup steps, may still not be ready. Good design should still avoid letting constructors call overridable methods; if the superclass cannot be changed, restrict early assignment to only the truly necessary fields and check all related invariants.

## Distinguishing `super(...)` and `this(...)`

Both calls are constructor invocations and both create an early construction context, but their purposes differ:

| Call | Meaning | Common prologue usage |
|---|---|---|
| `super(args)` | Calls a constructor of the direct superclass | Validate parameters, compute arguments for the superclass, or assign blank fields of the current class if needed |
| `this(args)` | Delegates to another constructor in the same class | Validate data and compute arguments for the delegated constructor |

When using `this(...)`, the invoked constructor is responsible for completing the class's initialization chain. Do not assign a blank `final` field of the class before a `this(...)` invocation: definite assignment rules require that field to remain unassigned after the argument list of an alternate constructor invocation. Let the target constructor initialize the field and avoid splitting initialization logic across multiple constructors.

Expressions passed to `this(...)` also cannot read instance fields of the object being created:

```java
class Range {
    private final int min;
    private final int max;

    Range(int min, int max) {
        if (min > max) {
            throw new IllegalArgumentException("min > max");
        }
        this.min = min;
        this.max = max;
    }

    Range(int[] bounds) {
        if (bounds == null || bounds.length != 2) {
            throw new IllegalArgumentException("two bounds are required");
        }
        int lower = bounds[0];
        int upper = bounds[1];
        this(lower, upper);
    }
}
```

The second constructor checks and extracts data from the `bounds` parameter, then delegates to the first constructor via `this(lower, upper)`. It does not access the `min` or `max` fields of the instance being created.

## Rules for Records

Records have their own constructor rules:

- The canonical constructor is responsible for initializing record components and does not call `super(...)`.
- A non-canonical constructor must delegate to the canonical constructor using `this(...)`.
- The prologue of a non-canonical constructor can read parameters, create local variables, validate data, and then call `this(...)`.

Example:

```java
record Rectangle(float width, float height) {
    Rectangle(float[] dimensions) {
        if (dimensions == null || dimensions.length != 2) {
            throw new IllegalArgumentException("width and height are required");
        }

        float w = dimensions[0];
        float h = dimensions[1];
        if (w < 0 || h < 0) {
            throw new IllegalArgumentException("dimensions must be non-negative");
        }

        this(w, h);
    }
}
```

All reads in the prologue access parameters or local variables. Component initialization is performed by the canonical constructor called via `this(...)`.

## Does a Constructor Without `super(...)` Automatically Have a Prologue?

No. If a constructor body contains no explicit constructor invocation, Java inserts an implicit `super()` call at the beginning. The prologue is then empty and the statements written in the constructor belong to the epilogue.

```java
class Child extends Parent {
    Child(int value) {
        validate(value); // Runs after implicit super()
    }
}
```

To have `validate(value)` run before the superclass constructor, write an explicit invocation after the validation section:

```java
class Child extends Parent {
    Child(int value) {
        validateInput(value);
        super();
    }

    private static void validateInput(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("value must be non-negative");
        }
    }
}
```

Here `validateInput` is a `static` method, so it does not need to access the `Child` object being created.

## Notes on Nested Classes

The rules focus on the instance of the class whose constructor is running. An inner class can access an enclosing class instance via `Outer.this` if it is an already-existing enclosing instance; that instance is not the `Inner` object being created. Conversely, creating a member inner class of the very class being initialized may require an implicit reference to `this` and is therefore invalid in an early construction context.

```java
class Outer {
    int count;

    class Inner {
        Inner() {
            Outer.this.count++; // Accessing an already-existing enclosing instance
            super();
        }
    }
}
```

This is an advanced case; in ordinary code, keep the prologue simple and avoid creating nested objects if doing so requires using the instance of the class being created.

## Practices to Follow

1. **Validate as early as possible.** Check null, value ranges, and parameter invariants before calling the superclass constructor.
2. **Compute arguments in local variables.** When arguments are complex, place computations in local variables for readability, testing, and exception handling.
3. **Keep the prologue independent of `this`.** Use only parameters, local variables, static members, and already existing objects.
4. **Assign fields early only for a specific reason.** The field assignment exception serves cases where minimal state must be provided to the superclass constructor; do not turn the prologue into a place for initializing the entire object.
5. **Do not read fields before the constructor invocation.** If you need to validate data, validate parameters before assigning fields.
6. **Keep one place responsible for initialization.** With `this(...)`, let the delegated constructor handle the class's fields and invariants.
7. **Avoid calling overridden methods from a superclass constructor.** Early field assignment only mitigates specific risks; it does not guarantee all subclass state is ready.
8. **Do not confuse a prologue with a static initializer.** A prologue runs for each object creation; a static initializer runs once when the class is initialized.
9. **Use constructor parameters when clear enough.** Flexible Constructor Bodies expand statement ordering, but do not replace simple constructor design with clear responsibilities.

## Compiling with a Modern JDK

Flexible Constructor Bodies is a stable language feature since Java 25. Examples using only this feature can compile without enabling preview:

```bash
javac --release 25 FlexibleConstructorDemo.java
java FlexibleConstructorDemo
```

If using a newer JDK, `25` can be replaced with the `--release` level supported by the project. `--enable-preview` is not needed for Flexible Constructor Bodies in Java 25 or later.

## References

- [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513) — specification of goals and official status of the feature in Java 25.
- [Java SE 27 Language Guide: Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html) — prologue, epilogue, early construction context, instance access restrictions, early field assignment, and records.
- [Java Language Specification, Java SE 27, §8.8.7–§8.8.7.1](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html) — constructor body and constructor invocation structure.
- [JEP 447: Statements before `super(...)`](https://openjdk.org/jeps/447) — first preview in Java 22.
- [JEP 482: Flexible Constructor Bodies](https://openjdk.org/jeps/482) — second preview in Java 23.
- [JEP 492: Flexible Constructor Bodies](https://openjdk.org/jeps/492) — third preview in Java 24.
