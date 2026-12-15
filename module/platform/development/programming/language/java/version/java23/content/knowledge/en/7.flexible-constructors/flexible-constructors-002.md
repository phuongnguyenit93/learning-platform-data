# Practicing Flexible Constructor Bodies with Java 25 and Later

This lab helps you apply Flexible Constructor Bodies in a complete Java program. We will validate input data before calling the superclass constructor, prepare arguments for `super(...)`, assign a `final` field before the superclass constructor runs, and then use `this(...)` to delegate between constructors.

Starting with Java 25, Flexible Constructor Bodies is an official feature under JEP 513. The examples below use standard Java 25 syntax without needing `--enable-preview`.

## 1. Environment Setup

JDK 25 or later is required. Check the compiler and runtime versions:

```bash
javac -version
java -version
```

Create the file `FlexibleConstructorPractice.java`. When compiling with JDK 25 or newer, use:

```bash
javac --release 25 FlexibleConstructorPractice.java
java FlexibleConstructorPractice
```

`--release 25` instructs the compiler to compile according to the syntax and APIs of Java 25. Do not enable preview for JEP 513 when using the Java 25 language level.

## 2. Main Exercise: Preparing a Field Before `super(...)`

Suppose the system has a base class `EntityBase`. Its constructor receives an identifier and calls `displayName()` to log. The `Customer` class extends `EntityBase`, overrides `displayName()`, and needs to ensure the name is ready as soon as the superclass constructor calls that method.

```java
import java.util.Locale;

class EntityBase {
    EntityBase(String key) {
        System.out.println("Base key: " + key);
        System.out.println("Base sees displayName: " + displayName());
    }

    String displayName() {
        return "(not provided)";
    }
}

final class Customer extends EntityBase {
    // Blank field: declared without assigning a value here.
    private final String displayName;

    Customer(String rawName) {
        // Prologue: validate and normalize parameters.
        if (rawName == null || rawName.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }

        String normalizedName = rawName.strip();

        // Java 25 allows directly assigning a blank field of the current class.
        this.displayName = normalizedName;

        // The superclass constructor runs after the statements above.
        super(normalizedName.toUpperCase(Locale.ROOT));

        // Epilogue: the object has passed the superclass constructor.
        System.out.println("Customer ready: " + displayName);
    }

    Customer(String firstName, String lastName) {
        // Prologue of the delegating constructor: processes only input data.
        if (firstName == null || firstName.isBlank()) {
            throw new IllegalArgumentException("first name must not be blank");
        }
        if (lastName == null || lastName.isBlank()) {
            throw new IllegalArgumentException("last name must not be blank");
        }

        String fullName = firstName.strip() + " " + lastName.strip();
        this(fullName);
    }

    @Override
    String displayName() {
        return displayName;
    }
}

public class FlexibleConstructorPractice {
    public static void main(String[] args) {
        new Customer("  Ada Lovelace  ");

        System.out.println("---");

        new Customer("Grace", "Hopper");

        System.out.println("---");

        try {
            new Customer("   ");
        } catch (IllegalArgumentException exception) {
            System.out.println("Rejected: " + exception.getMessage());
        }
    }
}
```

Expected output:

```text
Base key: ADA LOVELACE
Base sees displayName: Ada Lovelace
Customer ready: Ada Lovelace
---
Base key: GRACE HOPPER
Base sees displayName: Grace Hopper
Customer ready: Grace Hopper
---
Rejected: name must not be blank
```

### Reading the Initialization Flow

For `new Customer("  Ada Lovelace  ")`, Java executes in this order:

1. Allocates the object and assigns default values to the fields.
2. Runs the prologue of `Customer(String)`: checks `rawName`, creates `normalizedName`, and assigns `this.displayName`.
3. Evaluates the argument and invokes `EntityBase(String)` via `super(...)`.
4. The `EntityBase` constructor calls `displayName()`. Dynamic dispatch selects `Customer`'s overridden method; `displayName` has already been assigned, so the result is `Ada Lovelace`.
5. After the superclass constructor finishes, Java runs the instance initializers and field initializers of `Customer`.
6. Runs the epilogue of `Customer(String)`, printing `Customer ready: Ada Lovelace`.

The assignment `this.displayName = normalizedName` is the key point. The field is declared in `Customer`, is a `final` field without an initializer, and is assigned via a simple assignment before `super(...)`.

This example uses an overridden method call in the superclass constructor to illustrate initialization order. In real-world application design, avoid calling overridable methods from constructors because other subclass state and subclass initializers have not yet run.

## 3. Practicing Delegation with `this(...)`

The constructor `Customer(String firstName, String lastName)` validates both parameters, combines them into `fullName`, and then calls `this(fullName)`. The single-string constructor is responsible for normalizing the name, assigning the field, and calling the superclass constructor.

Points to remember:

- A constructor has at most one explicit constructor invocation: `this(...)` or `super(...)`.
- When a constructor calls `this(...)`, the delegated constructor continues the initialization chain, including calling `super(...)`.
- Do not add `super(...)` to a constructor that already calls `this(...)`.
- The prologue of a delegating constructor cannot read fields of the object being created. Pass data through parameters and local variables.
- For a `final` field, let the delegated constructor be responsible for assigning the field; do not assign that field before `this(...)` and have the target constructor assign it again.

## 4. Practicing with Record Constructors

A record cannot directly invoke an arbitrary superclass constructor. A non-canonical record constructor must delegate to another constructor of the same record using `this(...)`. Java 25 allows placing parsing and data validation steps before this invocation.

```java
record RectangleSize(int width, int height) {
    RectangleSize(String widthText, String heightText) {
        int parsedWidth = Integer.parseInt(widthText);
        int parsedHeight = Integer.parseInt(heightText);

        if (parsedWidth <= 0 || parsedHeight <= 0) {
            throw new IllegalArgumentException("dimensions must be positive");
        }

        this(parsedWidth, parsedHeight);
    }
}
```

Usage example:

```java
RectangleSize size = new RectangleSize("800", "600");
System.out.println(size.width() + " x " + size.height());
```

Output:

```text
800 x 600
```

Both strings are converted to numbers and checked before the canonical constructor receives the two `int` values. If the strings are invalid, `Integer.parseInt` throws `NumberFormatException`; if the dimensions are non-positive, the prologue throws `IllegalArgumentException`. In both cases, the `this(...)` invocation does not occur.

## 5. Distinguishing Valid and Invalid Operations

The early construction context includes the prologue and the argument expressions of `super(...)` or `this(...)`. The goal is to avoid using the object being initialized before the superclass constructor finishes.

| Operation in prologue or constructor arguments | Result | How to handle |
| --- | --- | --- |
| Checking a parameter such as `rawName == null` | Valid | Use the parameter directly. |
| Calling `rawName.strip()` | Valid | This is a call on the parameter object, not the object being created. |
| Declaring local variables to normalize data | Valid | Use local variables as input to `super(...)` or `this(...)`. |
| Calling a `static` method to validate parameters | Valid | Ensure the method does not access the object being created. |
| Assigning `this.displayName = normalizedName` | Valid for a blank field of the current class | Use only direct assignment for a field declared in this class without an initializer. |
| Reading `this.displayName` or `displayName` | Invalid | Only read fields after the explicit constructor invocation. |
| Calling `displayName()` or `validate()` as an instance method of the object being created | Invalid | Move the logic to a `static` method taking parameters, or execute it after `super(...)`. |
| Using `this.displayName++` or `this.count += 1` | Invalid | These operations require reading the current value of the field. |
| Reading a field or calling a superclass method via `super` | Invalid | Perform after the explicit constructor invocation. |
| Accessing an inherited instance field by simple name | Invalid | Cannot read instance state before the superclass constructor completes. |

The following example has compilation errors in Java 25:

```java
class InvalidCustomer extends EntityBase {
    private final String displayName;

    InvalidCustomer(String rawName) {
        System.out.println(displayName); // Reading field too early
        validate();                      // Calling instance method too early
        this.displayName = rawName;
        super(rawName);
    }

    private void validate() {
        // ...
    }
}
```

Fix it by checking parameters directly in the prologue or calling a `static` method taking the input data. Only assign blank fields in the form `this.displayName = ...`; move operations that need to read instance state down to the epilogue.

## 6. Initializer Order and Why the Field Must Be Blank

When a constructor calls `super(...)`, the initialization sequence for the current class is:

1. Prologue.
2. Superclass constructor and the constructor chain of ancestor classes.
3. Field initializers and instance initializers of the current class, in declaration order.
4. Epilogue.

Therefore, a field to be assigned in the prologue must be declared without an initializer. Java does not allow using this mechanism to pre-assign a field that already has an initializer. This rule avoids the situation where an initializer running after `super(...)` overwrites the value just assigned.

For example, the following field is not a blank field:

```java
private final String displayName = "Unknown";
```

To assign it in the prologue, declare it without an inline initial value:

```java
private final String displayName;
```

Then assign it exactly once using a simple assignment:

```java
this.displayName = normalizedName;
```

If a constructor uses `this(...)`, the delegated constructor will complete the initialization process. Do not design a constructor chain that assigns the same blank `final` field multiple times.

## 7. Self-Check Exercises

**Exercise 1 – Validation before `super(...)`**

Add a constructor `Customer(String rawName, String countryCode)`. Validate both parameters before calling `super(...)`, then pass the normalized country code to the superclass constructor. Do not read instance fields in the prologue.

**Exercise 2 – Parsing an input code**

Create a constructor receiving a string of the form `CODE-123`. Split the code and number parts using local variables, validate the format, and pass the parsed data to `super(...)`. If the string is malformed, throw `IllegalArgumentException` before calling the superclass constructor.

**Exercise 3 – Fixing early access errors**

Given the following code snippet:

```java
class Product extends EntityBase {
    private final String name;

    Product(String name) {
        this.name = name;
        if (this.name.isBlank()) {
            throw new IllegalArgumentException("blank name");
        }
        super(name);
    }
}
```

Explain why reading `this.name` in the condition is invalid. Fix it by validating the `name` parameter first, then assigning the blank field and calling `super(...)`.

**Exercise 4 – Using a record**

Extend `RectangleSize` to accept a single string of the form `800x600`. Parse the two numbers, validate them in the prologue, and then call `this(width, height)`.

## 8. Checklist When Applying in a Project

- [ ] The project uses JDK 25 or later, or a compiler supporting the Java 25 release level.
- [ ] The constructor has an explicit `super(...)` or `this(...)` invocation after the prologue.
- [ ] The prologue only processes parameters, local variables, external data, and operations valid in an early construction context.
- [ ] Fields assigned before `super(...)` belong to the current class itself and have no initializer.
- [ ] A blank `final` field is assigned exactly once on every valid execution path.
- [ ] Constructors using `this(...)` hand initialization responsibility to the delegated constructor.
- [ ] Do not rely on calling overridden methods from a superclass constructor to design complex state.

## References

- [JEP 513 – Flexible Constructor Bodies](https://openjdk.org/jeps/513): official feature in Java 25.
- [Oracle Java 25 Language Guide – Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): examples, early construction context, assigning fields before `super(...)`, and record constructors.
- [Java Language Specification, Java SE 25 – §8.8.7 Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7): structure of prologue, invocation, epilogue, and early construction context.
- [Java Language Specification, Java SE 25 – §8.10.4 Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4): canonical and non-canonical record constructor rules.
- [Java Language Specification, Java SE 25 – Chapter 16 Definite Assignment](https://docs.oracle.com/javase/specs/jls/se25/html/jls-16.html): assignment rules for variables and `final` fields.
