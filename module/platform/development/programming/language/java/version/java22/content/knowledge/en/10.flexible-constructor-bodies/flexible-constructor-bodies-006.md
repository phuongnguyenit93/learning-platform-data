# Field Assignments Permitted Before a Constructor Invocation Under Current Rules

## 1. What Problem Do Flexible Constructor Bodies Solve?

In Java, a subclass constructor must invoke a superclass constructor or another constructor in the same class. Before Java 25, a `super(...)` or `this(...)` call had to be the first statement in the constructor body. This was inconvenient when needing to validate parameters, normalize data, or prepare values before passing them to the superclass constructor.

For example, previously to validate a positive number before calling `super(...)`, developers often had to place the validation logic inside a static method and call that method right inside the argument list of `super(...)`. That approach could make constructor invocation expressions long and hard to read.

Flexible Constructor Bodies allow writing statements before an explicit constructor invocation. These statements form the *prologue* of the constructor. After the `super(...)` or `this(...)` call comes the *epilogue*.

The key point to understand accurately is that the prologue still runs while the object has not completed initialization. Java permits an important exception: certain fields of the class currently being created can be assigned before `super(...)`, while reading instance state or calling instance methods remains prohibited during this phase.

## 2. Feature Status on Current JDKs

Flexible Constructor Bodies were introduced in Java 22 as a preview with JEP 447 (Statements before `super(...)`), continued in preview in Java 23 with JEP 482 and Java 24 with JEP 492. The feature became an official part of the language in Java 25 via JEP 513, no longer requiring preview to be enabled.

At the time of writing, JDK 27 reached GA on 15-09-2026 and is the latest feature release; JDK 25 is the latest LTS. Both JEP 513 and JEP 512 (Compact Source Files and Instance Main Methods) are final features as of JDK 25. JEP 512 is an independent feature and not a prerequisite for using Flexible Constructor Bodies.

The examples in this article use the stable syntax of Java 25 and later. `--enable-preview` is not needed. Do not use old preview releases as the current implementation approach.

## 3. Constructor Structure with Flexible Constructor Bodies

When a constructor has an explicit constructor invocation, the constructor body can be divided into three parts:

~~~java
class Child extends Parent {
    Child(int value) {
        // Prologue: statements before the constructor invocation
        int prepared = value * 2;

        super(prepared); // or this(...)

        // Epilogue: statements after the constructor invocation
        System.out.println("Child initialized");
    }
}
~~~

| Part | Location | Role |
|---|---|---|
| Prologue | Before `super(...)` or `this(...)` | Validate parameters, compute data, prepare arguments, or assign permitted fields. |
| Constructor invocation | `super(...)` or `this(...)` | Invoke a constructor of the superclass or another constructor in the same class. |
| Epilogue | After the constructor invocation | Perform the remaining initialization once the invoked constructor has completed delegation. |

Each constructor body has at most one explicit constructor invocation. A constructor chooses either `this(...)` or `super(...)`, never both in the same constructor body.

For an ordinary class constructor, if no explicit invocation is written, Java automatically inserts a `super()` call before the statements in the constructor body. Consequently, statements in that constructor are treated as the epilogue and run after the superclass constructor. To have a prologue before the superclass constructor, write an explicit `super(...)` in the appropriate place. Records have their own constructor rules, so this implicit `super()` rule should not be generalized to every kind of constructor.

## 4. What Is an Early Construction Context?

Expressions and statements in the prologue, along with the argument expressions of `super(...)` or `this(...)`, are in an *early construction context*.

At this point:

- Memory for the current object has been allocated, but the superclass constructor has not completed.
- Instance fields may still hold default values such as `0`, `false`, or `null`.
- Java does not yet allow code to arbitrarily use the object being created.
- Certain field assignments on the current class itself are permitted under specific rules.

Only after the `super(...)` invocation completes does Java run the field initializers and instance initializers of the current class in declaration order. After that, the constructor's epilogue continues executing. With a `this(...)` invocation, the delegated constructor takes responsibility for continuing the initialization chain.

## 5. Operations Permitted in the Prologue

The prologue may contain ordinary statements as long as they do not access the instance being created in violation of early construction context rules.

Commonly used operations:

- Reading constructor parameters and already-declared local variables.
- Declaring local variables and computing new values.
- Checking conditions with `if`, loops, or expressions.
- Throwing exceptions if parameters are invalid.
- Calling static methods or accessing static fields.
- Creating independent objects that do not require the instance being created as an enclosing instance.
- Assigning an instance field of the class being created if that field is declared without an initializer, according to the rules in the next section.

Example of validating a parameter before calling the superclass constructor:

~~~java
import java.math.BigInteger;

public class PositiveBigInteger extends BigInteger {
    public PositiveBigInteger(long value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be greater than 0");
        }

        String decimalText = Long.toString(value);
        super(decimalText);
    }
}
~~~

`if` validates the parameter before invoking `BigInteger(String)`. The `decimalText` variable is created in the prologue and then used as the argument to `super(...)`. Preview does not need to be enabled on JDK 25 or JDK 27.

## 6. Rules for Assigning Fields Before super(...)

This is the most important part of Flexible Constructor Bodies. In an early construction context, Java allows assigning an instance field belonging to the class being created if the following conditions are met:

1. The field is declared in the current class, not inherited from a superclass.
2. The field has no field initializer in its declaration.
3. The expression using the field appears only on the left-hand side of a simple assignment `=`.
4. The assignment is not inside a lambda or an inner class declaration nested within the early construction context.
5. If the field is `final`, definite assignment rules must still be satisfied: the field must not have been assigned previously and must be assigned exactly once along every valid execution path.

Valid example:

~~~java
class Parent {
    Parent() {
        printState();
    }

    void printState() {
        System.out.println("Parent constructor");
    }
}

class Child extends Parent {
    private final int id; // Blank final field: no initializer

    Child(int id) {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be greater than 0");
        }

        this.id = id; // Allowed: assigns Child's field before super()
        super();
    }

    @Override
    void printState() {
        System.out.println("Child id = " + id);
    }
}
~~~

When creating `new Child(42)`, the prologue assigns `id = 42` before `Parent()` runs. The `Parent` constructor invokes `printState()` overridden in `Child`, and that method sees the value `42` instead of the default value `0`.

This example also shows why the feature is useful: a superclass constructor sometimes calls an instance method that can be overridden. Before Java 25, the overridden method could read a subclass field while that field was still unassigned.

### 6.1. Can the Field Name Be Used Without `this`?

You can use the field name on the left-hand side of a simple assignment if that name resolves to an instance field of the current class and is not shadowed by a parameter or local variable:

~~~java
class Child extends Parent {
    private int code;

    Child(int code) {
        this.code = code; // Clearly refers to the field
        super();
    }
}
~~~

If `this` is omitted in the example above, `code = code` would only assign the parameter to itself because the constructor parameter shadows the field. Therefore, `this.field = parameter` should be used to express intent clearly. In this case, `this` is only permitted as the qualifier of an allowed field assignment.

### 6.2. Fields with Initializers Cannot Be Assigned in the Prologue

Fields with initializers are not among the fields allowed to be assigned before a constructor invocation:

~~~java
class Child extends Parent {
    private int status = 1;

    Child(int status) {
        // this.status = status; // Compile-time error in the prologue
        super();
    }
}
~~~

Beyond the language rule, the initialization order also explains this restriction: field initializers and instance initializers of `Child` execute after the superclass constructor finishes. If a field with an initializer were assigned early, the initializer could subsequently overwrite the value.

If you need to pass a computed value to the superclass constructor, store it in a local variable and use it as a `super(...)` argument. If you need to initialize a field that has an initializer, do so after `super(...)` in the epilogue or redesign the initializer.

### 6.3. Fields Cannot Be Read Before super(...)

Permission to assign a field does not imply permission to read the field. The following expressions are invalid in a prologue:

~~~java
class Child extends Parent {
    private int count;

    Child(int initial) {
        // System.out.println(count); // Error: reading an instance field
        // int next = this.count + 1;  // Error: reading an instance field
        // count++;                   // Error: reading then writing a field
        // count += initial;          // Error: compound assignment requires reading the old value

        count = initial;              // Valid if count has no initializer
        super();
    }
}
~~~

Only simple assignments to eligible fields are permitted. Increment/decrement operators, compound assignments (`+=`, `-=`, `*=`, ...), or expressions reading the field on the right-hand side require the current value and are therefore invalid.

## 7. Operations Prohibited in an Early Construction Context

Java continues to protect the object being created by restricting instance access:

| Operation | Valid? | Reason |
|---|---|---|
| Reading constructor parameters | Yes | Parameters already have values before the constructor runs. |
| Calling static methods | Yes | Does not need the current instance. |
| Reading static fields | Yes | Fields belong to the class, not the instance being created. |
| Calling instance methods of the current class | No | Methods could read incomplete instance state. |
| Using `this` as a value | No | Cannot reference the instance being created before the constructor invocation. |
| Reading `this.field` | No | The field may not yet be initialized. |
| Reading inherited fields via simple name or `super.field` | No | Cannot read instance fields of the current object in an early context. |
| Calling `super.method()` or using method references via `super` | No | Accesses superclass instance behavior. |
| Simple assignment `this.field = value` to an eligible field | Yes | This is the specified exception for early initialization of fields of the current class. |
| Instantiating an inner class needing the instance being created as its enclosing instance | No | Inner class creation needs a reference to the incomplete instance. |

Invalid example:

~~~java
class Child extends Parent {
    private int value;

    Child(int initialValue) {
        // System.out.println(this.value); // Error: reading instance field
        // this.toString();                // Error: calling instance method
        // printValue();                   // Error: calling instance method
        // System.out.println(this);       // Error: using this as a value
        this.value = initialValue;         // Field assignment is allowed
        super();
    }

    private void printValue() {
        System.out.println(value);
    }
}
~~~

To avoid confusion from name shadowing, you can rename the parameter to `initialValue`. Then reading the parameter and assigning the field is expressed clearly:

~~~java
Child(int initialValue) {
    this.value = initialValue;
    super();
}
~~~

## 8. Why Is Assigning Fields Before the Superclass Constructor Useful?

A superclass constructor may call an instance method that is overridden in a subclass. This is behavior to avoid in constructor design generally, because the subclass has not finished initializing when the superclass constructor runs.

Before Java 25, subclass fields could only be assigned after `super()` completed:

~~~java
class Parent {
    Parent() {
        display();
    }

    void display() {
        System.out.println("Parent");
    }
}

class Child extends Parent {
    private final int number;

    Child(int number) {
        super();          // Parent calls display() while number is still 0
        this.number = number;
    }

    @Override
    void display() {
        System.out.println(number);
    }
}
~~~

When creating `new Child(42)`, `Parent()` calls `Child.display()` before `this.number = number` executes. The printed output is `0`, the default value of `int`.

Since Java 25, you can assign the field before `super()`:

~~~java
class Child extends Parent {
    private final int number;

    Child(int number) {
        this.number = number;
        super();
    }

    @Override
    void display() {
        System.out.println(number);
    }
}
~~~

The output is `42`, because the field was assigned before the superclass constructor invoked the overridden method.

However, Flexible Constructor Bodies do not turn calling overridable methods in constructors into a good practice. Whenever possible, avoid calling overridable methods in a superclass constructor. Early assignment only resolves fields explicitly prepared; an overridden method can still access other uninitialized fields or call other methods that depend on incomplete state.

## 9. Using a Prologue Before `this(...)` to Delegate Constructors

Flexible Constructor Bodies also allow placing statements before a `this(...)` call, i.e., calling another constructor in the same class. A common case is normalizing and validating parameters before delegating:

~~~java
class Account {
    private final String owner;
    private final long creditLimit;

    Account(String rawOwner) {
        String normalizedOwner =
                rawOwner == null ? "" : rawOwner.strip();

        if (normalizedOwner.isEmpty()) {
            throw new IllegalArgumentException("owner must not be empty");
        }

        this(normalizedOwner, 0L);
    }

    private Account(String owner, long creditLimit) {
        this.owner = owner;
        this.creditLimit = creditLimit;
    }
}
~~~

The first constructor performs validation in the prologue and then calls the second constructor with `this(...)`. The target constructor is responsible for assigning the fields. This approach lets all constructors share a single canonical initialization path.

If a constructor delegates with `this(...)`, you must not assign blank `final` fields before that call. Under definite assignment rules, blank `final` fields of the class must still be unassigned when the alternate constructor invocation is executed; the target constructor is responsible for completing the `final` assignments.

## 10. Notes on Initialization Order and `final` Fields

For a constructor calling `super(...)`, the general order is:

1. Allocate memory for the object; instance fields start with default values.
2. Run the prologue statements.
3. Evaluate arguments and invoke the superclass constructor.
4. Once the superclass constructor completes, run field initializers and instance initializers of the current class in declaration order.
5. Run the epilogue of the current constructor.

For a constructor calling `this(...)`, the delegated constructor continues the initialization process. Field initializers of the current class run only on the constructor path that ultimately calls `super(...)`, not repeatedly for each `this(...)` delegation.

For a blank `final` field:

- Can be assigned before `super(...)` if declared in the current class with no initializer.
- Cannot be read before the constructor invocation.
- Must be guaranteed to be assigned exactly once on every execution path that completes normally.
- Do not assign the field before `this(...)` because the delegated constructor must be responsible for assigning it.

For a field with an initializer:

- Cannot be assigned in the prologue.
- The field initializer runs after the superclass constructor.
- If the value must depend on a constructor parameter, design the field without an initializer and assign it in a valid location, or compute the value in the prologue and use it after `super(...)`.

## 11. Common Mistakes

1. **Placing statements before `super()` that read instance fields.** The prologue does not allow reading fields of the instance being created.
2. **Calling an instance method in the prologue.** The method could observe incomplete state; move the logic into a static helper or handle it after the constructor invocation.
3. **Assigning a field that has an initializer before `super()`.** Only fields declared without an initializer fall under the early assignment exception.
4. **Using `+=`, `++`, or `--` to update a field.** These operations read the current value and are therefore invalid in an early context.
5. **Assigning a superclass field.** The exception only permits assigning fields declared in the class currently being created.
6. **Forgetting to write an explicit `super()`.** Without an explicit `this(...)` or `super(...)`, Java inserts `super()` before the statements in the constructor body; they do not become a prologue.
7. **Assigning a blank `final` field before `this(...)`.** The delegated constructor must take responsibility for assigning that field.
8. **Assuming `this` can be passed into `super(...)`.** Constructor arguments are also in an early construction context; do not expose the instance being created.

## 12. Version Checking and Compilation

Flexible Constructor Bodies are a final language feature as of Java 25. You can compile examples at Java 25 compatibility level with:

~~~bash
javac --release 25 FlexibleConstructorDemo.java
~~~

Or run the source file with JDK 25 or later without enabling preview:

~~~bash
java --source 25 FlexibleConstructorDemo.java
~~~

If the project uses JDK 27 but wants to restrict source code to Java 25, you can use `--release 25` when compiling. The JVM remains JDK 27, while syntax and platform APIs are restricted to release 25.

JDK 27 has preview features independent of Flexible Constructor Bodies. On the language side, JEP 532 (Primitive Types in Patterns, `instanceof`, and `switch`) is in its fifth preview in JDK 27. On the library side, JEP 531 (Lazy Constants) is in its third preview, JEP 533 (Structured Concurrency) is in its seventh preview, and JEP 538 (PEM Encodings of Cryptographic Objects) is in its third preview. These previews are unnecessary for this lesson.

When actively testing a JDK 27 preview feature, preview must be enabled at both compile time and run time, and compiled targeting release 27:

~~~bash
javac --enable-preview --release 27 PreviewExample.java
java --enable-preview PreviewExample
~~~

You cannot use JDK 27's `--enable-preview` to re-enable preview features of JDK 22, 23, or 24. Older previews are only valid on the exact JDK release that introduced them.

JDK 27 also includes the Vector API (JEP 537, twelfth incubator). This is an incubator API, not a preview; programs using this module need `--add-modules jdk.incubator.vector` when compiling and running. This Flexible Constructor Bodies lesson does not use the Vector API.

## 13. References

- [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513) — specification of the final feature in Java 25.
- [JEP 447: Statements before `super(...)` (Preview)](https://openjdk.org/jeps/447) — first preview in Java 22.
- [JEP 482: Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482) — Java 23 preview round.
- [JEP 492: Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492) — Java 24 preview round.
- [Oracle Java SE 27: Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html) — current examples of prologue, early construction context, and assigning fields before `super(...)`.
- [Java SE 27 JLS, §8.8.7 Constructor Body](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.8.7) — definitions of prologue, epilogue, and early construction context.
- [Java SE 27 JLS, §6.5.6.1 Simple Expression Names](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-6.html#jls-6.5.6.1) — restrictions on accessing and assigning instance fields in an early construction context.
- [Oracle Java SE 27: Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — preview/final status by Java version.
- [Oracle: Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — list of preview APIs, language previews, and incubator features of JDK 27.
- [Oracle: Java 27 Release Announcement](https://www.oracle.com/news/announcement/oracle-releases-java-27-and-strengthens-post-quantum-cryptography-support-2026-09-15/) — GA release date of JDK 27.
