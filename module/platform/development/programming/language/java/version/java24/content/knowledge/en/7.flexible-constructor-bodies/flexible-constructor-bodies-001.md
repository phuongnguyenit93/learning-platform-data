# JEP 492: Flexible Constructor Bodies — Third Preview in Java 24

## 1. Objective and Relevance of the Knowledge

**Flexible Constructor Bodies** allow placing processing statements before an explicit constructor invocation `super(...)` or `this(...)`. The primary goal is to **validate and normalize parameters before invoking the superclass constructor or another constructor**, while also allowing certain fields of the object to be initialized earlier to reduce the risk of observing default values when the superclass constructor calls an overridden method.

This is part of the **Flexible Constructor Bodies** chapter in the `JAVA_VERSION_JAVA24` module, where learners explore useful capabilities of Java 24 and evaluate how to apply, test, and upgrade the JDK. Unlike some experimental APIs that have changed shape or been removed, **the core rules of Flexible Constructor Bodies still apply today**:

- **Java 22:** JEP 447 — *Statements before super(...)*, First Preview.
- **Java 23:** JEP 482 — *Flexible Constructor Bodies*, Second Preview.
- **Java 24:** **JEP 492 — Flexible Constructor Bodies (Third Preview)**; continued incubation with only minor specification adjustments.
- **Java 25 and later:** **JEP 513 — Flexible Constructor Bodies** is finalized, no longer requiring preview flags specifically for this feature. JDK 26/27 documentation continues to describe that standard syntax.

> **Current usage guidance:** Learn `--enable-preview` to reproduce Java 24 accurately; for new projects, use a properly maintained JDK (such as JDK 25 LTS or newer) to use the **standardized** syntax. Do not mechanically carry Java 24 preview flags into current build pipelines.

After this lesson, you will understand the *prologue/epilogue* model, use flexible constructors to validate data before delegating initialization, know what is allowed before `super(...)`, handle `final` fields properly, and avoid common initialization-safety pitfalls.

## 2. The Problem JEP 492 Solves

### 2.1. The Old Constructor Constraint

In Java prior to this feature, if a constructor explicitly invoked `super(...)` or `this(...)`, that call **had to be the first statement** of the constructor body. Therefore, the following code was invalid when compiled under older language levels:

```java
import java.math.BigInteger;

class PositiveBigInteger extends BigInteger {
    PositiveBigInteger(long value) {
        if (value <= 0) {
            throw new IllegalArgumentException("Value must be positive");
        }
        super(Long.toString(value)); // Invalid in older Java
    }
}
```

If `super(...)` had to stay first, developers typically moved validation into a **`static` method** called inside the arguments of `super(...)`. That approach still works, but it is less intuitive when multiple validation steps, local variables, or branching logic are needed.

### 2.2. New Syntax: Statements Can Be Written Before `super(...)`

In **JDK 24 with preview**, as well as **JDK 25+ in standard mode**, the following style is valid:

```java
import java.math.BigInteger;

public class PositiveBigInteger extends BigInteger {
    public PositiveBigInteger(long value) {
        if (value <= 0) {
            throw new IllegalArgumentException("Value must be positive");
        }
        String text = Long.toString(value);
        super(text);
    }

    public static void main(String[] args) {
        System.out.println(new PositiveBigInteger(42));
    }
}
```

Output:

```text
42
```

**Practical value:** if `value` is invalid, the constructor throws an error **before the `BigInteger` constructor is invoked**. If valid, the local variable `text` is used in `super(text)` without needing a `static` conversion helper solely for the constructor.

> `super(...)` and `this(...)` are still special constructor invocations, not regular method calls. This feature allows a block of code **before** them; it does not allow calling the superclass constructor arbitrarily multiple times or calling it from arbitrary conditional branches.

## 3. Understanding Prologue, Explicit Invocation, and Epilogue

A constructor body with an explicit constructor invocation is divided into three parts:

```java
class Child extends Parent {
    Child(String input) {
        // 1. Prologue: processing before the constructor invocation
        String normalized = input.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Empty name");
        }

        // 2. Explicit constructor invocation
        super(normalized);

        // 3. Epilogue: processing after the constructor invocation
        System.out.println("Created: " + normalized);
    }
}
```

`Parent` above is assumed to have a `Parent(String)` constructor. In an actual program, simply place the lines above into a subclass with a compatible superclass.

| Part | Location | Capabilities |
| --- | --- | --- |
| **Prologue** | Statements before `super(...)` or `this(...)` | Declare local variables, compute, branch, validate parameters, throw exceptions, assign directly to certain uninitialized instance fields |
| **Explicit constructor invocation** | A single `super(...)` or `this(...)`, directly in the constructor body | Invoke a superclass constructor or another constructor of the same class |
| **Epilogue** | Statements after the constructor invocation | Can access the object that has completed the superclass constructor invocation stage under normal rules |

```mermaid
flowchart TD
    A["Start constructor"] --> B["Prologue: validate and prepare data"]
    B --> C{"Data valid?"}
    C -- "No" --> D["Throw exception"]
    C -- "Yes" --> E["super(...) or this(...)"]
    E --> F["Initialize along the constructor chain"]
    F --> G["Epilogue"]
    G --> H["Complete object creation"]
```

The code before the constructor invocation and the **argument expressions** of that invocation are collectively called the **early construction context**. This is the phase in which operations involving the object under construction are strictly controlled.

### What If Neither `super(...)` Nor `this(...)` Is Written?

If a constructor body has no explicit invocation, Java still automatically inserts an **implicit `super()` at the beginning** if the corresponding superclass has a no-arg constructor. For example:

```java
class Child extends Parent {
    Child(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("Invalid");
        }
    }
}
```

The validation check in this example runs **after the implicit `super()` call**, because there is no explicit prologue. If validation must run before the superclass constructor, an explicit **`super();` must be placed after the validation section**:

```java
class Child extends Parent {
    Child(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("Invalid");
        }
        super();
    }
}
```

Both examples assume `Parent` has a no-arg `Parent()` constructor. This point is important when you want to prevent the superclass constructor from executing operations before data is validated.

## 4. Rules: What Is Allowed and Forbidden Before `super(...)`

### 4.1. You Can Work with Parameters, Local Variables, and `static` Members

The prologue may contain regular Java statements **as long as they do not read or use the `this` object under construction against the rules**:

```java
class OrderBase {
    OrderBase(String id, long amount) {
        System.out.printf("Received %s: %d%n", id, amount);
    }
}

public class Order extends OrderBase {
    private static final long MAX_AMOUNT = 1_000_000;

    public Order(String rawId, long amount) {
        String id = java.util.Objects.requireNonNull(rawId, "id").strip();
        if (id.isBlank()) {
            throw new IllegalArgumentException("Empty ID");
        }
        if (amount < 0 || amount > MAX_AMOUNT) {
            throw new IllegalArgumentException("Amount out of range");
        }
        super(id, amount);
    }

    public static void main(String[] args) {
        new Order("  OD-7  ", 250_000);
    }
}
```

Output:

```text
Received OD-7: 250000
```

Calling `Objects.requireNonNull`, `String.strip`, validating parameters, and accessing a `static` constant do not require a reference to the `Order` object being initialized.

### 4.2. Do Not Read, Call Methods on, or Expose `this` Prematurely

The snippet below is an **intentionally invalid example**, meant to illustrate illegal accesses in an early construction context:

```java
class Base {
    Base() {}
}

class Invalid extends Base {
    int count;

    Invalid(int value) {
        System.out.println(count); // INVALID: reading an instance field
        count++;                    // INVALID: reading then incrementing an instance field
        this.toString();            // INVALID: invoking a method on this
        System.out.println(this);   // INVALID: exposing this externally
        super();
    }
}
```

Similarly, `super.toString()`, `super.someField`, unqualified instance method calls, and method references such as `this::doWork` are all forbidden during this phase.

**Design principle:** the prologue can validate and prepare inputs using independent objects, local variables, and `static` operations; it must not treat the object under construction as if its superclass constructor had already completed.

### 4.3. Important Exception: **Direct Assignment** to an Uninitialized Instance Field

Java 24 allows **simple assignment** to a field of the class currently being constructed **if the field is declared without an initializer**; for example:

```java
class Base {
    Base() {}
}

class Valid extends Base {
    private final int capacity;

    Valid(int input) {
        if (input <= 0) {
            throw new IllegalArgumentException("capacity must be > 0");
        }
        this.capacity = input; // VALID: single write to a blank final field
        super();
    }
}
```

This is a controlled exception for using `this`: `this.capacity` appears **on the left-hand side of a simple `=` assignment**. It must not be generalized into permission to read or invoke methods on `this`.

The following situations are **invalid in a prologue**:

```java
class Invalid extends Base {
    int count = 10;   // Field already has an initializer
    int total;

    Invalid(int input) {
        count = input;             // INVALID: field was declared with an initializer
        total += input;            // INVALID: compound assignment must read the old value
        total++;                   // INVALID: increment requires reading the old value
        Runnable r = () -> {
            total = 5;            // INVALID: assignment inside a lambda in early context
        };
        super();
    }
}
```

This intentionally invalid example contains multiple independent errors. For `final` fields, *definite assignment* rules still apply: every path that completes the constructor normally must properly assign the field without duplicate assignments.

### 4.4. `super(...)`/`this(...)` Must Appear at the Top Level of the Constructor Body

Each constructor contains **at most one** explicit constructor invocation. You cannot place two invocations in two `if` branches:

```java
class Invalid extends Base {
    Invalid(boolean flag) {
        if (flag) {
            super(); // INVALID: cannot be inside an if branch
        } else {
            super(); // INVALID
        }
    }
}
```

To choose an initialization path conditionally, **compute the arguments first** and then invoke **a single** constructor, or organize appropriate constructor overloads. You also cannot use `return;` to exit a constructor early in the prologue; `throw` can be used when data is invalid. Accessibility constraints, reachability of the constructor invocation, and exception rules are still checked as usual.

## 5. Initializing Fields Before the Superclass Constructor Calls an Overridden Method

This is a major design motivation for JEP 492. In Java, if a superclass constructor calls an overridable method, **dynamic dispatch** can enter the subclass method while the subclass's fields still hold their default values.

### 5.1. Previously: Fields Could Be Observed with Default Values

```java
class Parent {
    Parent() {
        report();
    }

    void report() {
        System.out.println("Parent");
    }
}

class LegacyChild extends Parent {
    private final int priority;

    LegacyChild(int priority) {
        super();
        this.priority = priority;
    }

    @Override
    void report() {
        System.out.println("priority=" + priority);
    }
}
```

When running `new LegacyChild(7)`, the `Parent` constructor calls `LegacyChild`'s `report()` method **before** the assignment to `priority`, resulting in:

```text
priority=0
```

This is still existing Java behavior: Java does not automatically disable dynamic dispatch during object construction.

### 5.2. With Flexible Constructor Bodies: Early Field Assignment

```java
class Parent {
    Parent() {
        report();
    }

    void report() {
        System.out.println("Parent");
    }
}

public class ReadyChild extends Parent {
    private final int priority;

    ReadyChild(int priority) {
        if (priority < 1) {
            throw new IllegalArgumentException("priority must be >= 1");
        }
        this.priority = priority; // Assigned before the superclass constructor
        super();
    }

    @Override
    void report() {
        System.out.println("priority=" + priority);
    }

    public static void main(String[] args) {
        new ReadyChild(7);
    }
}
```

Output:

```text
priority=7
```

This feature allows placing the assignment in the prologue so that the field already has a value before `Parent()` calls `report()`. In real programs, you **should still avoid calling overridable methods from a superclass constructor** whenever possible, because other fields of the subclass may not have finished initializing. Assigning one field early does not guarantee safety for the entire object, especially with deeper inheritance hierarchies or instance initializers.

### Initialization Order to Remember

For a subclass constructor calling `super(...)`, initialization can be understood conceptually as follows:

1. Memory is allocated for the object; all instance fields receive their type's default values.
2. **The subclass constructor's prologue** runs first.
3. The `super(...)` invocation executes the superclass constructor.
4. Instance field initializers and instance initialization blocks of the subclass run in declaration order.
5. **The subclass constructor's epilogue** runs.

This explains why early assignment is only permitted for fields **without an initializer**, and why you cannot assume all parts of the object are ready before `super(...)` has run. With a `this(...)` chain, there may be additional constructor delegation steps before reaching the superclass constructor.

## 6. `this(...)`: Validating Before Delegating to Another Constructor

Flexible Constructor Bodies also apply when calling `this(...)`. A common practice is for an auxiliary constructor to validate data and then delegate to the primary constructor (*constructor chaining*).

Example of a **record** with an auxiliary constructor:

```java
public record Rectangle(int width, int height) {
    public Rectangle(int side) {
        if (side <= 0) {
            throw new IllegalArgumentException("Side must be > 0");
        }
        this(side, side); // Canonical constructor of the record
    }

    public static void main(String[] args) {
        Rectangle square = new Rectangle(4);
        System.out.println(square.width() * square.height());
    }
}
```

Output:

```text
16
```

A record **cannot use `super(...)` in its constructors**; non-canonical constructors must delegate to the canonical constructor via `this(...)` according to record rules. JEP 492 allows placing valid processing steps before this `this(...)` call.

An auxiliary constructor in a regular class can do the same:

```java
class Range {
    private final int start;
    private final int end;

    Range(int start, int end) {
        if (end < start) {
            throw new IllegalArgumentException("end < start");
        }
        this.start = start;
        this.end = end;
    }

    Range(int end) {
        if (end < 0) {
            throw new IllegalArgumentException("negative end");
        }
        int start = 0;
        this(start, end);
    }
}
```

Note: a `this(...)` chain must not recursively call itself into a cycle among constructors. When using constructor chaining, keep validation and initialization logic consistent in the target constructor.

## 7. Running and Testing with the Right JDK Version

### 7.1. JDK 24: Preview Must Be Enabled

Check the tools:

```bash
java --version
javac --version
```

Both commands should show version **24** when you want to reproduce JEP 492 accurately. For the `PositiveBigInteger.java` file in section 2, there are two ways to run it:

**Run directly from source:**

```bash
java --enable-preview --source 24 PositiveBigInteger.java
```

**Compile explicitly and then run:**

```bash
javac --enable-preview --release 24 PositiveBigInteger.java
java --enable-preview PositiveBigInteger
```

`--enable-preview` enables preview syntax. When compiling explicitly, `--release 24` binds Java 24 language/API levels; when running from a source file, `--source 24` specifies the source level. The **JDK 24** compiler and JVM are the right choices for these steps; do not assume classfiles compiled with Java 24 preview will run as-is on a different JVM version.

### 7.2. Java 25+: Syntax Is Official

With **JDK 25 or later**, the same source code using Flexible Constructor Bodies can run **without** `--enable-preview`:

```bash
java PositiveBigInteger.java
```

Or:

```bash
javac PositiveBigInteger.java
java PositiveBigInteger
```

This only applies to the standardized Flexible Constructor Bodies syntax. If the program also uses **another preview feature** of the running JDK, you still need to configure preview separately for that feature.

### 7.3. Tests You Should Run

| Case | Input/condition | Expected result |
| --- | --- | --- |
| Valid | `new PositiveBigInteger(42)` | Creates object holding 42 |
| Invalid data | `new PositiveBigInteger(0)` | Throws `IllegalArgumentException` in the prologue |
| Field assigned before `super()` | `new ReadyChild(7)` | Prints `priority=7` |
| Valid record | `new Rectangle(4)` | Dimensions 4×4 |
| Invalid record | `new Rectangle(-1)` | Throws `IllegalArgumentException` before `this(...)` |
| Missing preview on JDK 24 | Compile source with prologue using plain `javac` | Compile error indicating syntax requires preview |
| JDK 25+ | Compile same code without preview enabled | Valid with standardized syntax |

In projects, important conditions such as parameter validation and initialization order should be asserted with **unit tests**. Do not rely solely on a demo program printing expected output.

## 8. Common Misconceptions

### “Any member of `this` can be used before `super(...)`”

**No.** Only direct assignment to eligible fields under the special rule is permitted; reading fields, incrementing variables, calling instance methods, and passing `this` elsewhere remain forbidden in an early construction context.

### “Just writing statements in a constructor automatically runs them before the superclass constructor”

**No.** If you do not write an explicit invocation, an implicit `super()` is still placed at the beginning. To have a prologue, write the processing statements followed by an **explicit `super();` or `this(...);`** in a valid structure.

### “`super(...)` can be called inside `if/else` or multiple times”

**No.** The grammar allows at most one explicit constructor invocation, directly at the constructor body level. Conditionals should be resolved when computing arguments or by using constructor overloads.

### “From Java 25 onward, `--enable-preview` is still required for JEP 492”

**No.** JEP 492 describes the **Third Preview in Java 24**; the feature was standardized as **JEP 513 in Java 25**. Follow the instructions for the exact JDK version being used to build and run.

### “Assigning fields before `super()` completely cures the risk of calling overridable methods in constructors”

**No.** This technique only makes **the assigned fields** ready in time. Other fields and initialization steps of the subclass may still not have run. A design that avoids calling overridable methods from a superclass constructor is still generally easier to reason about.

## 9. Practice Exercises

1. **Early validation:** write a `PositiveDistance` class extending `BigInteger` that takes a `long` and rejects negative numbers before `super(Long.toString(value))`. Run one valid case and one invalid case.
2. **Distinguishing prologue/epilogue:** write a subclass of a `Parent` class whose constructor prints a message. Have the subclass print `"A"` before `super()` and `"C"` after `super()`, while the parent prints `"B"`. Predict the output order.
3. **Reading vs. assigning a field:** try compiling an example with `this.capacity = value;` before `super()`, and replace it with `this.capacity++;`. Explain why only one is valid.
4. **Constructor chaining:** write `record Point(int x, int y)` with an auxiliary constructor `Point(int value)`; validate `value >= 0` and then call `this(value, value)`.
5. **Upgrading:** on JDK 24, run the examples with the preview flag; on JDK 25+, recompile the source without preview enabled. Compare compiler messages and output.

**Suggested results:** Exercise 2 prints `A`, `B`, `C` in order; Exercise 3 `++` must read the old value in an early construction context and is therefore forbidden; Exercise 4 the record's auxiliary constructor can place validation before `this(...)` under JDK 24 preview or standard JDK 25+.

## 10. Official References

- [OpenJDK — JEP 492: Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492): purpose and scope of the Java 24 preview release.
- [Oracle JDK 24 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/24/language/flexible-constructor-bodies.html): prologue/epilogue examples, early construction context, initializing fields before `super(...)`, records.
- [Oracle JDK 24 — JLS Specification for Flexible Constructor Bodies (Third Preview)](https://docs.oracle.com/en/java/javase/24/docs/specs/flexible-constructor-bodies-jls.html): syntax rules, name resolution, `this` access, definite assignment, compile-time error checks.
- [OpenJDK — JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513): finalization in Java 25.
- [Oracle JDK 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms JEP 513 became a standard feature.
- [Oracle JDK 26 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html): interpretation of rules still applicable in newer JDKs.

**Key takeaway:** JEP 492 is the name of the *Third Preview in Java 24*; what holds lasting value is the **prologue mechanism before `super(...)`/`this(...)`, early construction context restrictions, and the ability to assign eligible fields early**, which is now standard Java language behavior from JDK 25 onward.
