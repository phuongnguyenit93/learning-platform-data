# Field Initialization Order, Instance Initializers, and Constructor Chains

When creating a Java object, the JVM does not immediately execute the body of the most specific constructor. First, memory for the object is allocated and instance fields receive default values. Next, constructors are invoked along the inheritance chain; once a superclass constructor finishes, field initializers and instance initializers of each class run in turn, and then the rest of that class's constructor executes.

Since Java 25, Flexible Constructor Bodies (JEP 513) allow placing certain statements before an explicit `super(...)` or `this(...)` constructor invocation. This is useful when validating parameters, preparing arguments for a superclass, or assigning certain fields before the superclass constructor runs. Field initialization and instance initializer rules must still be understood accurately to avoid overwriting values or letting a superclass inadvertently observe subclass default state.

## 1. Current Version of Flexible Constructor Bodies

Flexible Constructor Bodies went through a preview history before becoming an official part of Java:

| Version | JEP | Status |
| --- | --- | --- |
| Java 22 | JEP 447 — Statements before `super(...)` | First preview |
| Java 23 | JEP 482 — Flexible Constructor Bodies | Second preview |
| Java 24 | JEP 492 — Flexible Constructor Bodies | Third preview |
| Java 25 | JEP 513 — Flexible Constructor Bodies | Final, no longer in preview |

As of 25-11-2026, JDK 27 reached GA on 15-09-2026 and is the latest feature release; JDK 25 is the latest LTS release. Flexible Constructor Bodies are a final language feature as of JDK 25 and continue to be used directly on JDK 27. No `--enable-preview` or special `--release` flag is needed to use this syntax.

Because this module covers Java 22 features that remain useful in modern Java, it is important to distinguish their origin from current usage: Java 22 only had the first preview; the examples in this article use the final syntax from JDK 25 onward.

## 2. Object Initialization Order in Java

### 2.1. Default Values Are Assigned First

When an object is created, memory for all instance fields of the class and its superclasses is allocated. Before any constructor or instance initializer runs, each field receives a default value according to its type:

| Field Type | Default Value |
| --- | --- |
| `byte`, `short`, `int`, `long` | `0` |
| `float`, `double` | `0.0` |
| `char` | `\u0000` |
| `boolean` | `false` |
| Reference type | `null` |

This is the memory initialization step for the object. It occurs before values assigned by field initializers, instance initializer blocks, or constructors.

### 2.2. Superclass Constructors Run Before Subclass Initializers

For an ordinary class that does not declare an explicit constructor invocation, Java automatically inserts a no-argument `super()` call. Once the superclass constructor completes normally, Java executes the instance field initializers and instance initializer blocks of the current class in the order they appear in source code. Only after that do the remaining statements in the current class's constructor run.

With an inheritance chain `Child extends Parent extends Grandparent`, the general order is:

1. The prologue of `Child`'s constructor runs before invoking `Parent`.
2. The prologue of `Parent`'s constructor runs before invoking `Grandparent`.
3. The constructor chain continues up to `Object`.
4. As the superclass chain returns, `Grandparent`'s initializers run in textual order, followed by `Grandparent`'s epilogue.
5. `Parent`'s initializers run in textual order, followed by `Parent`'s epilogue.
6. `Child`'s initializers run in textual order, followed by `Child`'s epilogue.

In other words, invocations proceed from subclass up to superclass; as superclass constructors return, instance initialization proceeds back down from superclass to subclass.

```mermaid
flowchart TD
    A[Object memory initialization: fields receive default values] --> B[Child constructor prologue]
    B --> C[Parent constructor prologue]
    C --> D[Grandparent constructor prologue]
    D --> E[Object constructor]
    E --> F[Grandparent initializers]
    F --> G[Grandparent epilogue]
    G --> H[Parent initializers]
    H --> I[Parent epilogue]
    I --> J[Child initializers]
    J --> K[Child epilogue]
```

The diagram illustrates the case where constructors follow a `super(...)` chain. If a constructor invokes another constructor in the same class using `this(...)`, the delegation rules are presented separately later.

### 2.3. Field Initializers and Instance Initializer Blocks Run in Textual Order

A field initializer is an assignment expression directly at an instance field declaration. An instance initializer block is a block without the `static` keyword placed directly inside a class body.

These two kinds of initializers execute in their textual order within the class, as if they were sequential initialization steps. They run after the superclass constructor completes and before the epilogue of the current class's constructor.

```java
class Parent {
    int parentValue = trace("Parent field initializer");

    {
        trace("Parent instance initializer");
    }

    Parent() {
        trace("Parent constructor body");
    }

    static int trace(String message) {
        System.out.println(message);
        return 1;
    }
}

class Child extends Parent {
    int first = trace("Child first field initializer");

    {
        trace("Child instance initializer");
    }

    int second = trace("Child second field initializer");

    Child() {
        trace("Child constructor body");
    }
}

public class InitializationOrder {
    public static void main(String[] args) {
        new Child();
    }
}
```

Output:

```text
Parent field initializer
Parent instance initializer
Parent constructor body
Child first field initializer
Child instance initializer
Child second field initializer
Child constructor body
```

The `Child()` constructor does not write `super()`, so Java inserts that call automatically. `Parent`'s constructor and `Parent`'s initializers finish before `Child`'s initializers run. Inside `Child`, `first`, the instance initializer block, and `second` execute in exact declaration order.

### 2.4. Static Initializers Are a Separate Process

Static field initializers and static initializer blocks run when the class is initialized, not repeatedly for each object. In an inheritance chain, superclasses are initialized before subclasses; within each class, static field initializers and static initializer blocks run in textual order.

Therefore, static initialization should not be conflated with the instance constructor chain. Static initialization sets up class state; instance initialization sets up the individual state of each object.

## 3. Constructor Chaining with `this(...)` and `super(...)`

Java has two kinds of explicit constructor invocations:

| Syntax | Meaning |
| --- | --- |
| `this(...)` | Invokes another overloaded constructor in the same class. |
| `super(...)` | Invokes a constructor of the direct superclass. |

Each constructor has at most one explicit constructor invocation. A constructor cannot call both `this(...)` and `super(...)`. A `this(...)` chain must also not form a direct or indirect cycle.

Before Java 25, a `this(...)` or `super(...)` call had to be the first statement in a constructor. If no explicit call was written, Java inserted `super()` before the constructor body. Since Java 25, a prologue can be written before the explicit call.

### 3.1. `this(...)` Is Used to Consolidate Initialization Logic

A constructor calling `this(...)` delegates primary initialization to the selected constructor. Instance initializers run only once in the constructor chain, on the constructor that invokes the superclass; they do not re-run for each intermediate constructor called via `this(...)`.

```java
import java.util.Objects;

class User {
    private final String name;
    private final int age;

    User(String rawName) {
        String normalizedName = Objects.requireNonNull(rawName).strip();
        if (normalizedName.isEmpty()) {
            throw new IllegalArgumentException("name must not be blank");
        }

        // Prologue: normalize and validate before delegating.
        this(normalizedName, 0);
    }

    User(String name, int age) {
        if (age < 0) {
            throw new IllegalArgumentException("age must not be negative");
        }

        this.name = name;
        this.age = age;
    }
}
```

The single-parameter constructor validates and normalizes data in the prologue, then invokes the two-parameter constructor via `this(...)`. The two-parameter constructor is where object initialization completes. This structure avoids duplicating field-assignment logic.

### 3.2. Constructors Without an Explicit Invocation

For an ordinary class, if a constructor contains neither `this(...)` nor `super(...)`, Java automatically inserts `super()` and treats all written statements as the epilogue. Therefore, to run statements before the superclass constructor, write an explicit `super(...)` call after the prologue statements.

```java
class Base {
    Base(int value) {
        System.out.println("Base value = " + value);
    }
}

class Derived extends Base {
    Derived(String rawValue) {
        int value = Integer.parseInt(rawValue.strip());
        if (value < 0) {
            throw new IllegalArgumentException("value must not be negative");
        }

        super(value);
        System.out.println("Derived constructor body");
    }
}
```

Output for `new Derived("42")`:

```text
Base value = 42
Derived constructor body
```

Parameter parsing and validation occur before `super(value)`. If the data is invalid, the constructor throws an exception before running the superclass constructor.

## 4. Flexible Constructor Bodies from Java 25

### 4.1. Prologue and Epilogue

When a constructor contains a `this(...)` or `super(...)` call, the statements before that call are called the **prologue**. The statements after the call are the **epilogue**.

```java
class Parent {
    Parent(String value) {
        System.out.println(value);
    }
}

class Child extends Parent {
    Child(String input) {
        // Prologue: runs before the constructor invocation.
        String normalized = input.strip();

        super(normalized);

        // Epilogue: runs after Parent constructor completes
        // and Child's initializers have run.
        System.out.println("Child is ready");
    }
}
```

The prologue can contain ordinary Java statements such as local variable declarations, conditional checks, static method calls, value computations, logging, or throwing exceptions. Results from the prologue can be used as arguments to `super(...)` or `this(...)`.

### 4.2. Early Construction Context Restricts Object Access

The prologue and the argument expressions of the constructor invocation belong to an **early construction context**. At this point, the object under construction is incomplete. Java therefore restricts how the current instance may be accessed.

In an early construction context, you cannot:

- Read instance fields of the object under construction, whether written as `this.field` or simply `field`.
- Call instance methods of the object under construction, whether written as `this.method()` or simply `method()`.
- Use the `this` expression to pass or read the object under construction.
- Access fields, call methods, or create method references of the superclass via `super`.
- Instantiate an inner class that needs the object under construction as its enclosing instance.

You can use:

- Constructor parameters, local variables, and values computed from them.
- Static fields, static methods, and APIs independent of the object under construction.
- Validation checks and `throw` to reject invalid data.
- Direct assignments to blank instance fields declared in the same class, subject to the restrictions in the next section.

Invalid example:

```java
class Parent {
    Parent() {}
}

class Example extends Parent {
    int count;

    Example() {
        count++;          // Error: reading instance field before super(...).
        printStatus();    // Error: calling instance method before super(...).
        super();
    }

    void printStatus() {
        System.out.println(count);
    }
}
```

Valid example:

```java
class Example extends Parent {
    Example(String input) {
        String value = input.strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("input must not be blank");
        }

        super();
    }
}
```

In the valid example, the prologue uses only parameters and local variables, without accessing the object under construction.

### 4.3. Assigning Blank Instance Fields Before `super(...)`

A key feature of JEP 513 is that the prologue is allowed to assign an instance field of the class under construction before calling the superclass constructor. The assigned field must have no initializer at its declaration. This is a special permitted case for early initialization of part of the object's state; it does not allow reading fields or calling instance methods before `super(...)`.

```java
class Parent {
    Parent() {
        describe();
    }

    void describe() {
        System.out.println("Parent");
    }
}

class Child extends Parent {
    private final String label;

    Child(String rawLabel) {
        String normalized = rawLabel.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("label must not be blank");
        }

        // Assign blank final field before Parent constructor runs.
        this.label = normalized;
        super();
    }

    @Override
    void describe() {
        System.out.println("Child label = " + label);
    }
}

public class EarlyFieldInitialization {
    public static void main(String[] args) {
        new Child("  Java  ");
    }
}
```

Output:

```text
Child label = Java
```

When `Parent()` calls `describe()`, dynamic dispatch selects the overridden version in `Child`. The `label` field was already assigned in the prologue, so the method does not observe the default value `null`.

This is helpful when a superclass constructor calls an overridable method. However, calling overridable instance methods from constructors remains a design choice requiring careful consideration: the subclass object has not yet completed all its field initializers and instance initializers. Whenever possible, avoid calling overridable methods from a superclass constructor. Flexible Constructor Bodies help initialize necessary fields early, but do not turn an object under construction into a complete object.

### 4.4. Why Cannot Fields with Initializers Be Assigned Early?

A class's field initializers and instance initializer blocks still run after the superclass constructor finishes. Thus, if early assignment to fields with initializers were allowed, the newly assigned value could be overwritten by the initializer. Java does not allow assignments in the prologue to fields that have an initializer at their declaration.

```java
class Parent {
    Parent() {}
}

class Counter extends Parent {
    private int count = 0;

    Counter(int initialCount) {
        this.count = initialCount; // Error: field already has an initializer.
        super();
    }
}
```

If `count` needs to be assigned before the superclass constructor runs, remove the initializer from the declaration and assign the field in the prologue:

```java
class Counter extends Parent {
    private final int count;

    Counter(int initialCount) {
        if (initialCount < 0) {
            throw new IllegalArgumentException("count must not be negative");
        }
        this.count = initialCount;
        super();
    }
}
```

The `count` field is a blank `final` field: it has no initializer and is assigned exactly once. After the superclass constructor ends, `Counter`'s field initializers and instance initializer blocks still execute in textual order. Those initializers cannot be used to reassign a blank `final` field already assigned in the prologue.

## 5. Detailed Execution Order with Flexible Constructor Bodies

For a subclass constructor with a prologue calling `super(...)`, the notable order is:

1. Object memory is allocated; all instance fields receive default values.
2. The subclass constructor's prologue runs. It can validate parameters, compute arguments, and assign eligible blank instance fields of the subclass itself.
3. The arguments to `super(...)` are evaluated from left to right.
4. The superclass constructor runs according to the same rules. The chain continues up to `Object`.
5. When the direct superclass constructor returns, field initializers and instance initializer blocks of the subclass run in textual order.
6. The epilogue of the subclass constructor runs.

For a constructor calling `this(...)`, the current constructor's prologue runs first, and then the delegated constructor executes. Class initializers do not re-run in each constructor calling `this(...)`; they run once in the final constructor branch that calls up to the superclass. Once the delegated constructor completes, the epilogue of the constructor that called `this(...)` continues.

A concise example for a `this(...)` chain:

```java
class Order {
    private final String code;
    private final int quantity;

    Order(String rawCode) {
        String normalized = rawCode.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("code must not be blank");
        }
        this(normalized, 1);
    }

    Order(String code, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        this.code = code;
        this.quantity = quantity;
    }
}
```

The one-parameter constructor has a prologue to normalize data and then delegates to the two-parameter constructor. The two-parameter constructor executes the superclass initialization chain and assigns the fields. Instance initializers do not run twice for the same object.

## 6. Cases to Remember

| Case | What Happens |
| --- | --- |
| Constructor without `this(...)`/`super(...)` | Java inserts `super()`; statements in the constructor form the epilogue. |
| Constructor with prologue then `super(...)` | Prologue runs before the superclass; class initializers run after the superclass finishes. |
| Constructor with prologue then `this(...)` | Prologue runs before the delegated constructor; initializers run only once in the constructor chain. |
| Superclass constructor calls an overridden method | Subclass method may run before subclass initializers; a blank field assigned in the prologue can prevent observing a default value. |
| Assigning a field with an initializer in the prologue | Compile error because the initializer still runs after the superclass and could overwrite the value. |
| Reading a field or calling an instance method in the prologue | Compile error because the object under construction is not yet in a late construction context. |
| Non-canonical record constructor | Can validate/convert parameters before calling the canonical constructor with `this(...)`. |

## 7. Best Practices

- Use the prologue to validate data and compute arguments for `super(...)` or `this(...)`.
- If a field needs to be assigned before the superclass constructor, use only a blank instance field of the class under construction; do not declare an initializer on that field.
- Do not attempt to read `this`, instance fields, or call instance methods in an early construction context.
- Keep constructor logic simple. Move independent computations into static methods or helpers taking explicit parameters.
- Avoid calling overridable methods from superclass constructors. If that design cannot be changed, only early-assign the fields that the overridden method genuinely needs.
- Reserve field initializers and instance initializer blocks for state that needs to be established after the superclass constructor completes.
- Use `this(...)` to consolidate initialization logic into a primary constructor and avoid duplicating field assignments.
- Do not enable preview flags for Flexible Constructor Bodies on JDK 25 or JDK 27; the feature is final.

## 8. Key Takeaways

Instance initialization in Java begins with default values for every field. The constructor chain then calls from subclass up to superclass; once the superclass constructor finishes, each class's field initializers and instance initializer blocks execute in textual order, and then that class's constructor epilogue executes. Constructors calling `this(...)` delegate to another constructor in the same class and do not cause initializers to run repeatedly.

Flexible Constructor Bodies allow writing a prologue before `super(...)` or `this(...)`. The prologue can validate parameters, compute arguments, and assign eligible blank instance fields of the current class. It cannot read instance fields, call instance methods, or use the object under construction as a complete object. JEP 513 has been final since Java 25 and works stably on JDK 27.

## References

- [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513)
- [Flexible Constructor Bodies — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html)
- [Java Language Changes by Release — Java SE 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html)
- [Java Language Specification — Classes, Java SE 25](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Oracle Java Downloads: JDK 27 and JDK 25 LTS](https://www.oracle.com/java/technologies/downloads/)
