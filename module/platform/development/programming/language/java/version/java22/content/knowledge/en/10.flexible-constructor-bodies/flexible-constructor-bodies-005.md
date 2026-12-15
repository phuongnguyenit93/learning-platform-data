# Early Construction Context and Restrictions on this, super, and Instance Methods

## Feature Status and Goal

**Flexible Constructor Bodies** allow writing statements in a constructor before an explicit `super(...)` or `this(...)` constructor invocation. These statements are useful for validating parameters, normalizing data, computing arguments for the next constructor, and initializing certain fields of the class currently being created.

The feature was introduced in Java 22, though only as a preview. The progression is:

| JDK | JEP | Status |
|---|---|---|
| 22 | [JEP 447](https://openjdk.org/jeps/447) — Statements before `super(...)` | First preview |
| 23 | [JEP 482](https://openjdk.org/jeps/482) — Flexible Constructor Bodies | Second preview |
| 24 | [JEP 492](https://openjdk.org/jeps/492) — Flexible Constructor Bodies | Third preview |
| 25 | [JEP 513](https://openjdk.org/jeps/513) — Flexible Constructor Bodies | Final, official |
| 26–27 | JEP 513 | Stable, no preview required |

As of 25/11/2026, JDK 27 reached GA on 15/09/2026 and is the latest feature release, and JDK 25 is the latest LTS. Therefore, the examples in this article use the final syntax of JDK 25 and later; `--enable-preview` is not required.

## Why Does a Constructor Need a Prologue?

Before JDK 25, an ordinary constructor had to begin with a `this(...)` call, a `super(...)` call, or an implicit `super()` call. This made it difficult when a subclass needed to validate data before invoking the superclass constructor.

For example, an `Employee` class extends `Person` and needs to validate age before passing it to the superclass constructor. Previously, validation typically had to be placed after `super(...)`, or validation logic had to be placed inside a static method called directly within the argument list of `super(...)`.

Starting in JDK 25, you can write directly:

```java
class Person {
    private final int age;

    Person(int age) {
        if (age < 0) {
            throw new IllegalArgumentException("age must not be negative");
        }
        this.age = age;
    }
}

class Employee extends Person {
    private final String employeeId;

    Employee(int age, String employeeId) {
        if (age < 18 || age > 67) {
            throw new IllegalArgumentException("employee age must be 18..67");
        }
        String normalizedId = java.util.Objects.requireNonNull(employeeId).trim();
        if (normalizedId.isEmpty()) {
            throw new IllegalArgumentException("employeeId must not be blank");
        }

        super(age);
        this.employeeId = normalizedId;
    }
}
```

The validation and normalization statements appear before `super(age)`. If the parameters are invalid, the constructor throws an exception immediately without needing to begin initializing the superclass part.

## Prologue, Constructor Invocation, and Epilogue

A constructor body can have two regions:

- **Prologue:** the statements appearing before the explicit constructor invocation.
- **Epilogue:** the statements appearing after the explicit constructor invocation.

```java
class Child extends Parent {
    Child(Input input) {
        // Prologue: early construction context
        validate(input);
        Prepared prepared = prepare(input);

        super(prepared);

        // Epilogue: late construction context
        initializeAfterParent();
    }
}
```

An explicit constructor invocation can be:

- `super(arguments...)`: calls a constructor of the direct superclass.
- `this(arguments...)`: calls another constructor in the same class.

A constructor has at most one explicit constructor invocation. This invocation must appear at the top level of the constructor body; it cannot be placed inside an `if`, `switch`, loop, or `try` to select different constructors conditionally.

You cannot use `return` in the prologue to skip the constructor invocation. You can throw an exception in the prologue to terminate object creation when parameters are invalid; if no exception is thrown, the initialization flow must reach the constructor invocation.

If a constructor has no explicit invocation, Java still inserts an implicit `super()` at the beginning according to the usual rule. Statements in the constructor then belong to the epilogue; they do not automatically become a prologue. To run statements before the superclass constructor, explicitly write `super(...)` or `super()` after the prologue.

Example with a superclass lacking a default constructor:

```java
class Message {
    Message(String value) { }
}

class UserMessage extends Message {
    UserMessage(String raw) {
        String value = java.util.Objects.requireNonNull(raw).strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("message is blank");
        }

        super(value);
    }
}
```

`super(value)` cannot be omitted in this example because `Message` has no no-argument constructor for Java to insert an implicit `super()`.

## What Is an Early Construction Context?

An **early construction context** includes:

1. The argument expressions of a `super(...)` or `this(...)` invocation.
2. The statements in the prologue, meaning the statements before that invocation.

This is the phase where the object is being created, but the superclass constructor or delegated constructor has not yet finished. Therefore, code in this context cannot use the current object in a way that could observe incomplete state.

Once the constructor invocation finishes, the remaining statements are in the **late construction context**. In this phase, the constructor can use `this` and instance members according to normal Java rules.

```text
Subclass constructor
        |
        v
Prologue + super(...) / this(...) arguments
        |
        | Early construction context
        | - validate parameters
        | - compute values
        | - assign certain uninitialized fields of the current class
        | - no arbitrary instance reading/access
        v
super(...) or this(...)
        |
        v
Invoked constructor completes
        |
        v
Epilogue
        |
        | Late construction context
        | - use this
        | - read fields
        | - call instance methods
        v
Constructor finishes
```

## What Is Prohibited in an Early Construction Context

### Cannot Reference `this` to Read or Use the Object

The following are invalid in a prologue:

```java
class Account {
    private int balance;

    Account(int initialBalance) {
        System.out.println(this); // Error: references the object being created
        int current = this.balance; // Error: reads a field of the current instance
        this.printBalance(); // Error: calls an instance method
        printBalance(); // Error: calls an instance method without writing this
        super();
    }

    void printBalance() {
        System.out.println(balance);
    }
}
```

The rule does not merely forbid the `this` keyword. An instance method call without `this` still implicitly uses the current object and is therefore also forbidden. Similarly, reading an instance field by its simple name accesses the current object.

### Cannot Read Fields of the Current Class or Superclass

In an early construction context, you cannot read fields of the instance being created, including fields declared in a superclass:

```java
class Base {
    protected int baseValue = 10;
}

class Derived extends Base {
    private int value;

    Derived(int input) {
        int a = this.value; // Error: reads field of Derived
        int b = baseValue;  // Error: reads field inherited from Base
        int c = super.baseValue; // Error: accesses field via super
        super();
    }
}
```

Even if a field has an initializer or has been assigned elsewhere, the prologue cannot read fields of the object being created. Use constructor parameters or local variables as inputs to computations.

### Cannot Access Members via `super`

In an early construction context, you cannot use `super` to read fields, call methods, or create method references to superclass members:

```java
class Parent {
    int code;

    void refresh() { }
}

class Child extends Parent {
    Child() {
        int value = super.code; // Error
        super.refresh();        // Error
        Runnable task = super::refresh; // Error
        super();
    }
}
```

The `super(...)` constructor invocation remains valid and is the purpose of this syntax. What is forbidden is using `super` to access instance members before the superclass constructor runs.

### Cannot Instantiate an Inner Class Requiring the Current Instance as Its Enclosing Instance

In the prologue of class `Outer`, the expression `new Inner()` is implicitly equivalent to `this.new Inner()`. Thus, it requires the `Outer` object being created and is invalid:

```java
class Outer {
    class Inner { }

    Outer() {
        Inner inner = new Inner(); // Error: requires this of Outer
        super();
    }
}
```

## Important Exception: Assigning Uninitialized Fields of the Same Class

JEP 513 permits a narrow exception: in the prologue, a constructor may directly assign an instance field declared in that same class, provided the field has no initializer.

Example:

```java
class Base {
    Base() {
        printState();
    }

    void printState() {
        System.out.println("Base");
    }
}

class Child extends Base {
    private final String name; // No initializer

    Child(String name) {
        this.name = java.util.Objects.requireNonNull(name);
        super();
    }

    @Override
    void printState() {
        System.out.println(name);
    }
}

class Demo {
    public static void main(String[] args) {
        new Child("Java");
    }
}
```

Output:

```text
Java
```

`Child.name` is assigned before `Base()` runs. When the superclass constructor calls the overridden method, `Child.printState()` sees the valid value of `name` instead of the default value `null`.

This is a purposeful exception, not general access to `this`. It is important to distinguish carefully:

| Expression in Prologue | Valid? | Reason |
|---|---|---|
| `this.name = input;` | Yes, if `name` is a field of the current class without an initializer | Directly assigns an uninitialized field. |
| `name = input;` | Yes under the same conditions | Simple assignment to a field of the current class. |
| `String old = this.name;` | No | Reads a field of the object being created. |
| `this.name += suffix;` | No | Compound assignment must read the old value. |
| `this.name++;` | No | Increment operator both reads and writes the field. |
| `this.parentField = input;` | No | Field is declared in the superclass. |
| `this.name = normalize(input);` | Yes under the same conditions | Right-hand side uses independent data; left-hand side assigns an uninitialized field. |

Fields with initializers cannot be reassigned in the prologue under this exception:

```java
class Example extends Base {
    private String label = "default";

    Example(String label) {
        this.label = label; // Error: field already has an initializer
        super();
    }
}
```

If you need to normalize a value before `super(...)`, use a local variable and assign the field after the constructor invocation:

```java
class Example extends Base {
    private String label = "default";

    Example(String raw) {
        String normalized = java.util.Objects.requireNonNull(raw).strip();
        super();
        this.label = normalized;
    }
}
```

## What Is Allowed in the Prologue

Statements that do not reference the instance being created can still run before `super(...)` or `this(...)`:

- Checking parameters and throwing exceptions if data is invalid.
- Declaring local variables and computing intermediate values.
- Calling static methods and accessing static fields.
- Creating or using independent objects passed via parameters or local variables.
- Normalizing, converting, or parsing input data.
- Assigning uninitialized fields of the class being created according to the exception described above.

Example computing a shared value used across multiple superclass constructor arguments:

```java
class Shape {
    Shape(int width, int height, long area) { }
}

class Rectangle extends Shape {
    Rectangle(String rawWidth, String rawHeight) {
        int width = parsePositive(rawWidth);
        int height = parsePositive(rawHeight);
        long area = (long) width * height;

        if (area > 1_000_000L) {
            throw new IllegalArgumentException("rectangle is too large");
        }

        super(width, height, area);
    }

    private static int parsePositive(String raw) {
        int value = Integer.parseInt(raw);
        if (value <= 0) {
            throw new IllegalArgumentException("dimension must be positive");
        }
        return value;
    }
}
```

`parsePositive` is a static method, so it does not require a `Rectangle` instance. The variables `width`, `height`, and `area` are local variables that can be used to prepare arguments for `super(...)`.

## Using a Prologue Before `this(...)` to Delegate Constructors

Flexible Constructor Bodies also allow statements before calling another constructor in the same class. This is useful when data needs normalization or validation before delegating:

```java
class User {
    private final String name;
    private final String role;

    User(String rawName) {
        String normalized = java.util.Objects.requireNonNull(rawName).strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("name is blank");
        }

        this(normalized, "USER");
    }

    User(String name, String role) {
        this.name = name;
        this.role = role;
    }
}
```

The first constructor's prologue uses only parameters and local variables. `this(normalized, "USER")` delegates field initialization to the two-parameter constructor. You must not assign instance fields yourself before `this(...)` as a way to bypass the delegated constructor.

## Record and Enum Constructors

Records have their own constructor rules:

- Records do not allow constructors to explicitly call `super(...)`.
- A non-canonical constructor must invoke the canonical constructor using `this(...)`.
- Since JDK 25, a non-canonical constructor can have a prologue before `this(...)` to validate or convert parameters.

Example:

```java
record Point(int x, int y) {
    Point(String text) {
        String[] parts = text.split(",");
        if (parts.length != 2) {
            throw new IllegalArgumentException("Expected x,y");
        }

        int parsedX = Integer.parseInt(parts[0].strip());
        int parsedY = Integer.parseInt(parts[1].strip());
        this(parsedX, parsedY);
    }
}
```

The canonical constructor of a record is responsible for initializing the component fields. Do not carry over the regular-class rule of assigning fields before `super(...)` into a record's compact canonical constructor.

Enum constructors can also use a prologue before `this(...)` to normalize or validate parameters when delegating to another constructor in the same enum. Enum constructors do not directly invoke the `Enum` constructor via `super(...)` in source code.

## Nested Classes: When Can the Enclosing Instance Be Used?

A nested class can access an instance of its enclosing class because the enclosing instance already exists before the nested class instance is created. Therefore, in the early construction context of `Inner`, accessing `Outer.this` can be valid:

```java
class Outer {
    private int counter;

    void record() {
        counter++;
    }

    class Inner {
        Inner() {
            Outer.this.record();
            super();
        }
    }
}
```

`Outer.this` refers to the enclosing instance, not the `Inner` instance being created. However, in the prologue of `Outer`, `new Inner()` remains invalid because it requires `Outer`'s own `this` as the enclosing instance.

## Preview in JDK 27 and Boundaries with Other Features

Flexible Constructor Bodies are no longer a preview in JDK 27. JEP 513 has been final since JDK 25, so the examples in this article do not require enabling preview.

JDK 27 includes the preview language feature **Primitive Types in Patterns, `instanceof`, and `switch` (JEP 532, fifth preview)**. If trying out that feature, you must use the JDK 27 compiler and enable preview at both compile and run time:

```shell
javac --enable-preview --release 27 PreviewPatterns.java
java --enable-preview PreviewPatterns
```

JEP 532 does not change Flexible Constructor Bodies rules. Do not enable preview just to use a prologue or early construction context.

In addition, the Oracle Java 27 Language Guide notes a separate preview change: when preview is enabled in the corresponding build, record constructor code is also treated as an early construction context like value classes. This is not a stable rule of JEP 513 and must not be applied to the regular class examples in this article. If testing the preview behavior on the corresponding JDK 27 build, use `javac --enable-preview --release 27` and `java --enable-preview`; preview class files only work with the exact release they were compiled for.

**Value Classes and Objects (JEP 401)** belong to the Valhalla line of development. This JEP is targeted at JDK 28 as a preview; Valhalla early-access builds may be based on a different JDK than GA releases. Do not treat JEP 401 or Valhalla record changes as stable JDK 27 APIs. If testing a Valhalla preview build, you must use the designated build and enable `--enable-preview` at both compile and run time.

## Design Notes and Limitations

- **Do not call instance methods before `super(...)`.** Use static helpers or local variables instead. This avoids observing partial object state.
- **Only assign fields that meet the conditions.** The field must be declared in the current class without an initializer; do not use this exception to read fields or modify superclass fields.
- **Prefer failing fast.** Validating parameters before invoking the superclass constructor avoids unnecessary initialization work.
- **Be careful with side effects.** If the prologue writes files, updates external systems, or mutates shared state and then `super(...)` fails, those side effects have already occurred.
- **Do not place constructor invocations inside conditional branches.** A constructor has only one constructor invocation at the position permitted by the grammar.
- **A superclass constructor calling an overridable method remains a design risk.** Assigning fields before `super(...)` can protect fields assigned under the rules, but the safer approach is still to avoid calling overridable methods from a superclass constructor.
- **Do not confuse the prologue with a static method.** The prologue is not an ordinary static context; it has specific early construction rules, including the narrow field assignment exception.

## References

- [JEP 447 — Statements before `super(...)` (JDK 22 Preview)](https://openjdk.org/jeps/447)
- [JEP 482 — Flexible Constructor Bodies (JDK 23 Preview)](https://openjdk.org/jeps/482)
- [JEP 492 — Flexible Constructor Bodies (JDK 24 Preview)](https://openjdk.org/jeps/492)
- [JEP 513 — Flexible Constructor Bodies (JDK 25 Final)](https://openjdk.org/jeps/513)
- [Oracle Java SE 27 Language Guide — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html)
- [Java Language Specification, Java SE 27 — Constructor Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.8)
- [Java SE 27 Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html)
- [Java SE 27 Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
- [JEP 532 — Primitive Types in Patterns, `instanceof`, and `switch` (JDK 27 Fifth Preview)](https://openjdk.org/jeps/532)
- [JEP 401 — Value Classes and Objects (Valhalla Preview)](https://openjdk.org/jeps/401)
- [Inside.java — JDK 28: Value Classes (JEP 401 Preview)](https://inside.java/2026/10/27/quality-heads-up/)
