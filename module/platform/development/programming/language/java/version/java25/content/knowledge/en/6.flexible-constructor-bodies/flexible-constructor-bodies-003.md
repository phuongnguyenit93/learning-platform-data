# Validating Parameters and Failing Fast Before Calling the Superclass Constructor in Java 25

When a subclass inherits from a superclass, the subclass constructor often needs to pass arguments to `super(...)`. Previously, multi-step input validation inside the constructor body before that invocation was restricted, forcing code to push validation into argument expressions, static helpers, or perform checks after the superclass had already been initialized. **Java 25 addresses that problem directly with Flexible Constructor Bodies (JEP 513): allowing a controlled block of statements before a `super(...)` or `this(...)` call.**

This lesson belongs to the **Flexible Constructor Bodies** chapter in the `JAVA_VERSION_JAVA25` module. The focus is on **parameter validation, throwing meaningful exceptions, and avoiding superclass constructor side effects when input is invalid**. All rules presented are based on the stable Java SE 25 release; `--enable-preview` is not required. You will implement a subclass with multi-step validation, distinguish the prologue from the epilogue, understand the boundaries of the *early construction context*, and write tests proving execution order.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why validating parameters **before `super(...)`** differs in behavior from validating **after `super(...)`**.
2. Write a Java 25 constructor with a **prologue** to normalize, range-check, and throw `IllegalArgumentException`/`NullPointerException` before the superclass receives the input.
3. Know precisely when parameters, local variables, and `static` members may be read and when the object under construction **must not** be read or exposed.
4. Distinguish explicit `super(...)`, delegating `this(...)`, and compiler-inserted implicit `super()`.
5. Recognize the special case permitting **assignment to certain instance fields** of the current class before `super(...)`, while prohibiting arbitrary field reads or instance method calls.
6. Write JUnit tests proving that invalid input leaves the superclass constructor **uninvoked**.
7. Identify remaining risks: side effects inside the prologue itself, overridden method calls from the superclass constructor, and build configurations that do not yet support Java 25.

### Running Problem

An `ImportTask` class extends `BaseTask`. `BaseTask` records an initialization event and expects a normalized task name. `ImportTask` only wants to invoke `BaseTask(...)` when the name is valid and `batchSize` is within the allowed range. If the input is invalid, the application must throw an exception **before running the superclass constructor**, avoiding unnecessary side effects or misleading error messages.

## 2. Java 25 Officially Supports Flexible Constructor Bodies

**JEP 513 — Flexible Constructor Bodies** became a **final (permanent)** language feature in **Java SE 25**. What is new is that a constructor may contain statements before an explicit constructor invocation:

```java
class Parent {
    Parent(String name) {
        System.out.println("Parent received: " + name);
    }
}

class Child extends Parent {
    Child(String input) {
        // Prologue: runs before Parent's constructor.
        String normalized = input.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Name must not be empty");
        }

        super(normalized);

        // Epilogue: runs after the superclass constructor returns.
        System.out.println("Child initialized");
    }
}
```

The example only requires Java 25 GA, without enabling preview. When `input` is a whitespace-only string, `IllegalArgumentException` is thrown **before** the `super(normalized)` call.

**Note:** this abbreviated example will throw a `NullPointerException` from `input.strip()` if `null` is passed. In real applications, use `Objects.requireNonNull` to proactively provide a meaningful error message; see Section 4.

### 2.1. Prologue, Constructor Invocation, and Epilogue

According to JLS Java SE 25, a constructor with an explicit invocation has the conceptual structure:

```text
Constructor {
    [prologue statements]

    super(...) or this(...);

    [epilogue statements]
}
```

- **Prologue:** the statements located before `super(...)` or `this(...)`.
- **Constructor invocation:** a single explicit constructor call of the form `super(...)` or `this(...)`; it is not an ordinary method call.
- **Epilogue:** the statements located after the constructor invocation.
- **Early construction context:** includes the prologue and the evaluation of arguments in the constructor invocation. Restrictions apply at this stage to prevent using an object that is still being initialized.

```mermaid
flowchart TD
    A["new Child(input)"] --> B["Allocate object; fields have default values"]
    B --> C["Run Child's prologue"]
    C --> D{"Validation passed?"}
    D -->|"No"| E["Throw exception, do not invoke Parent constructor"]
    D -->|"Yes"| F["Execute super(...) / constructor chain"]
    F --> G["Initialize Child's fields and initializers per Java rules"]
    G --> H["Run Child's epilogue"]
    H --> I["Return initialized instance"]
```

The diagram depicts the standard direct **`super(...)`** path. When `this(...)` is used, delegation goes through another constructor of the same class; Java arranges instance initialization steps so they execute only once across the constructor chain. An exception thrown from the prologue halts that constructor before its explicit invocation occurs.

### 2.2. Why Is an **Explicit** `super(...)` Needed?

This is a very common point of confusion:

```java
class ParentWithoutArgs {
    ParentWithoutArgs() {
        System.out.println("Parent constructor ran");
    }
}

class WrongAssumption extends ParentWithoutArgs {
    WrongAssumption(String value) {
        // This section DOES NOT run before implicit super().
        if (value == null) {
            throw new NullPointerException("value");
        }
    }
}
```

Because there is no explicit constructor invocation, the compiler **inserts `super();` implicitly before all statements in the constructor body**. Consequently, when calling `new WrongAssumption(null)`, the message from `ParentWithoutArgs()` still appears before the exception.

To truly fail fast before the superclass constructor, write:

```java
class FailFastChild extends ParentWithoutArgs {
    FailFastChild(String value) {
        if (value == null) {
            throw new NullPointerException("value");
        }

        super(); // Explicit; reached only if value is valid.
    }
}
```

**Rule of thumb:** placing an `if` at the top of a constructor **does not automatically** mean it runs before the superclass. Only when an explicit `super(...)` or `this(...)` invocation appears **after** the prologue do those statements run before the corresponding constructor call.

## 3. What Is Allowed in the Prologue?

JEP 513 permits many useful operations before `super(...)`:

| Operation | Allowed? | Reason |
|---|---|---|
| Reading constructor parameters | Yes | Parameters already exist before calling the parent constructor. |
| Declaring and computing local variables | Yes | Does not require accessing the instance under initialization. |
| `if`, `switch`, loops for validation | Yes, per Java statement rules | Allows multi-step input checks before delegation. |
| Throwing `IllegalArgumentException` or `NullPointerException` | Yes | Fail fast; does not proceed to the parent constructor. |
| Calling `static` functions / pure APIs like `Objects.requireNonNull` | Yes | Does not depend on `this`. |
| Normalizing strings with `String.strip()` on a parameter | Yes | This invokes a method on the **parameter object**, not `this` of the class being created. |
| Reading `this.field` or an implicit instance field | **No** | The current object has not yet crossed the constructor invocation boundary. |
| Calling an instance method on `this` or passing `this` as an argument | **No** | Could expose an uninitialized object. |
| Calling `super.someMethod()` / reading `super.field` | **No** | The superclass has not yet been initialized. |
| Assigning an **eligible** instance field of the current class | Conditionally yes | Java 25 permits early initialization of fields of the current class; see Section 8. |
| Placing `super(...)` inside each `if` branch | No | Constructor structure permits only one explicit constructor invocation in the proper syntactic position. |

**Do not misunderstand:** the restrictions apply to **the instance currently being created**, not to all objects. For example, calling `raw.strip()`, `pattern.matcher(input)`, or `validator.validate(input)` on an object **passed in from outside** can be valid as long as it does not access `this` of the current class.

Arguments passed to `super(...)` can be local variables computed in the prologue. This makes validation far more readable than deeply nested expressions.

## 4. Minimal Example: Validating Before Extending `BigInteger`

This follows a direct example similar to the Java 25 language documentation. Suppose you want to build a `BigInteger` that is always positive:

```java
import java.math.BigInteger;

public final class PositiveBigInteger extends BigInteger {

    public PositiveBigInteger(long value) {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "value must be greater than 0");
        }

        super(Long.toString(value));
    }
}
```

Test it in another file:

```java
public class PositiveBigIntegerDemo {
    public static void main(String[] args) {
        System.out.println(new PositiveBigInteger(42)); // 42

        try {
            new PositiveBigInteger(0);
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage()); // value must be greater than 0
        }
    }
}
```

**Execution steps when `value=42`:** checks the condition, sees it is valid, converts `long` to `String`, and calls `BigInteger(String)`.

**When `value=0`:** throws an exception in the prologue; the `BigInteger(String)` invocation **is not executed**.

Do not switch to `super(Long.toString(value))` and only then check `value <= 0`: at that point the superclass has already executed, and the subclass invariant is discovered afterward. The feature's goal is to avoid this flawed sequence naturally.

## 5. Complete Example: `ImportTask` with Multi-Parameter Validation

The following example is a standalone file `ConstructorValidationDemo.java`. The superclass has a constructor call counter to prove the execution boundary. The subclass normalizes the name, detects null/blank values, and enforces the batch size range before handing the parameter to the parent.

```java
import java.util.Objects;

public class ConstructorValidationDemo {

    static class BaseTask {
        static int constructorCalls;
        final String name;

        BaseTask(String name) {
            constructorCalls++;
            this.name = name;
            System.out.println("BaseTask initialized: " + name);
        }
    }

    static final class ImportTask extends BaseTask {
        final int batchSize;

        ImportTask(String rawName, int batchSize) {
            // PROLOGUE: no access to the ImportTask instance.
            String normalized = Objects
                .requireNonNull(rawName, "rawName")
                .strip();

            if (normalized.isEmpty()) {
                throw new IllegalArgumentException(
                    "Task name must not be empty");
            }

            if (normalized.length() > 80) {
                throw new IllegalArgumentException(
                    "Task name must not exceed 80 characters");
            }

            if (batchSize < 1 || batchSize > 1_000) {
                throw new IllegalArgumentException(
                    "batchSize must be in range 1..1000");
            }

            super(normalized); // Runs only after all validation passes.

            // EPILOGUE: now safe to initialize instance state.
            this.batchSize = batchSize;
        }
    }

    public static void main(String[] args) {
        try {
            new ImportTask("   ", 100);
        } catch (IllegalArgumentException ex) {
            System.out.println("Rejected: " + ex.getMessage());
        }

        System.out.println(
            "Parent calls after invalid input: "
                + BaseTask.constructorCalls);

        var task = new ImportTask("  daily import  ", 100);
        System.out.println("Normalized name: " + task.name);
        System.out.println("Batch size: " + task.batchSize);
        System.out.println(
            "Parent calls after valid input: "
                + BaseTask.constructorCalls);
    }
}
```

Run with JDK 25:

```bash
java --version
java ConstructorValidationDemo.java

# Or compile and run:
javac --release 25 ConstructorValidationDemo.java
java ConstructorValidationDemo
```

Expected output in order:

```text
Rejected: Task name must not be empty
Parent calls after invalid input: 0
BaseTask initialized: daily import
Normalized name: daily import
Batch size: 100
Parent calls after valid input: 1
```

**Key takeaway:** `constructorCalls=0` after the failure shows that the superclass constructor was never called. This provides concrete proof rather than merely observing whether the application threw an exception.

`BaseTask.constructorCalls` is a demonstration variable, not a production mechanism for counting objects in a concurrent system. A mutable `static int` counter is not thread-safe when multiple threads construct objects; use it only in sequential tests. In real business code, avoid unnecessary side effects in superclass constructors whenever possible.

### 5.1. Why Validate Before Normalizing?

`Objects.requireNonNull(rawName, "rawName")` guarantees a clear message for null input before `rawName.strip()`. Next, `strip()` removes leading and trailing whitespace, `isEmpty()` catches empty names, and `length()` enforces the bound.

Each step serves a distinct purpose: we do not merely want the code to **compile**, we want a stable input contract so callers can fix invalid data.

Note that `String.length()` counts **UTF-16 code units**, not user-perceived Unicode characters. If a product must limit name length by grapheme clusters, a different validation rule must be designed; the 80-code-unit limit here is a convention for the lesson.

## 6. Designing Meaningful Exceptions

Validating before `super(...)` is very helpful, and which exception is thrown is also part of the API.

| Case | Appropriate exception in the example | How to craft the message |
|---|---|---|
| Required parameter is `null` | `NullPointerException` from `Objects.requireNonNull` | Name the parameter; do not leak sensitive data. |
| Empty string after `strip()` | `IllegalArgumentException` | Identify the missing or invalid property. |
| Value outside business bounds | `IllegalArgumentException` | State the valid range. |
| String needing numeric parsing | `NumberFormatException` or wrap as `IllegalArgumentException` | State format/bounds; preserve the cause if wrapping. |
| Superclass rejects input per its contract | Exception thrown by superclass | Do not assume the prologue replaces superclass validation. |

### 6.1. Choosing How to Report Errors

Example converting a string-formatted duration parameter:

```java
class BaseRetryPolicy {
    final int delaySeconds;

    BaseRetryPolicy(int delaySeconds) {
        if (delaySeconds < 1) {
            throw new IllegalArgumentException(
                "Delay must be positive");
        }
        this.delaySeconds = delaySeconds;
    }
}

final class ConfigurableRetryPolicy extends BaseRetryPolicy {

    ConfigurableRetryPolicy(String rawDelay) {
        String value = java.util.Objects
            .requireNonNull(rawDelay, "rawDelay")
            .strip();

        int delay;
        try {
            delay = Integer.parseInt(value);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                "delay must be an integer", ex);
        }

        if (delay > 300 || delay < 1) {
            throw new IllegalArgumentException(
                "delay must be between 1..300 seconds");
        }

        super(delay);
    }
}
```

This is a valid Java 25 constructor: `try/catch`, local variables, and `if` all precede `super(delay)`. When input is `"abc"` or `"500"`, the `BaseRetryPolicy` constructor does not run.

**Never** echo sensitive input contents into exception messages. For passwords, access tokens, session cookies, secret paths, or credentials, state only the option name and error kind—never repeat raw values into logs.

### 6.2. Fail-Fast Does Not Automatically Replace All Validation

Subclass validation prevents errors **known prior to the parent call**. It cannot prevent failures from the superclass such as unavailable resources, dependent state, or runtime conditions. The superclass must still protect its own invariants.

Do not catch every `RuntimeException` from the superclass and replace it with an "invalid parameter" message: doing so can mask real system errors. Only translate exception types when the API contract requires it and you have enough information to explain the root cause accurately.

## 7. Preparing Data Before `super(...)` Instead of Stuffing Logic into Arguments

A major benefit of JEP 513 is creating intermediate variables that are both readable and easy to inspect.

```java
class AccountBase {
    final String accountCode;

    AccountBase(String accountCode) {
        this.accountCode = accountCode;
    }
}

final class ManagedAccount extends AccountBase {
    final int limit;

    ManagedAccount(String rawCode, int requestedLimit) {
        String code = java.util.Objects
            .requireNonNull(rawCode, "rawCode")
            .strip()
            .toUpperCase(java.util.Locale.ROOT);

        if (!code.matches("[A-Z][A-Z0-9_-]{2,19}")) {
            throw new IllegalArgumentException(
                "accountCode must be 3..20 chars using A-Z, 0-9, _, or -");
        }

        if (requestedLimit < 1 || requestedLimit > 10_000) {
            throw new IllegalArgumentException(
                "limit must be in 1..10000");
        }

        super(code);
        this.limit = requestedLimit;
    }
}
```

Compared to placing validation inside a static function nested within `super(validateAndNormalize(...))`, a prologue separates steps cleanly and produces per-parameter error messages.

**Rule for choosing validation:** business limits must be specified by contracts and tests. The regex here illustrates an ASCII technical code; it is not the right choice for every user name or internationalized input.

### 7.1. Do Not Abuse Constructors for Heavy Work

Even though a prologue allows computation, avoid HTTP calls, database queries, reading large files, publishing events, or spawning threads just to compute arguments for `super(...)`. Such side effects could occur **before** another superclass constructor throws an error, making rollback difficult.

A sensible pattern is: validate input → normalize/prepare local values → `super(...)` → initialize subclass fields. For I/O or transactional work, consider a factory or application service with clearer error and resource boundaries.

## 8. Early Construction Context: Limits to Remember

A prologue is an **early construction context**. Not all normal Java syntax can access an object that has not yet been initialized.

### 8.1. Accessing `this` and Calling Instance Methods — Invalid

The example below is **intentionally wrong** and is not part of a runnable project:

```java
class Parent {
    Parent() {}
}

class InvalidChild extends Parent {
    int value;

    InvalidChild(int input) {
        int oldValue = this.value; // INVALID: reading a field of this.
        audit(input);              // INVALID: calling an instance method of this.
        System.out.println(this);  // INVALID: exposing this externally.
        super();
    }

    void audit(int input) {}
}
```

Likewise, do not call `super.hashCode()` or read `super.someField` before `super()`. Avoid creating a non-static inner class that captures a reference to `this` at this stage.

How to fix if you only need parameter validation:

```java
class ValidChild extends Parent {
    int value;

    ValidChild(int input) {
        if (input < 0) {
            throw new IllegalArgumentException(
                "input must be non-negative");
        }

        super();

        this.value = input; // After super(): normal use of this is allowed.
    }
}
```

### 8.2. Intentional Exception: Early Assignment to Fields of the Current Class

Java 25 **permits assigning** certain instance fields of the class under initialization **before** `super(...)`. This is a controlled exception, not a license to read or pass `this` freely. Example:

```java
class RendererBase {
    RendererBase() {
        render(); // Not recommended in typical library design.
    }

    void render() {}
}

final class EarlyInitializedRenderer extends RendererBase {
    private final String caption;

    EarlyInitializedRenderer(String rawCaption) {
        String normalized = java.util.Objects
            .requireNonNull(rawCaption, "rawCaption")
            .strip();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(
                "caption must not be empty");
        }

        this.caption = normalized; // Assign blank final field of current class.
        super();
    }

    @Override
    void render() {
        System.out.println(caption);
    }
}
```

`RendererBase()` invokes `render()` via polymorphic dispatch, so `EarlyInitializedRenderer.render()` can execute while the superclass constructor is running. Assigning `caption` before `super()` lets the invoked method see the normalized value. However, **calling an overridable method from a superclass constructor remains a risky design**; avoid it if you can change the parent API.

Do not misread this example as "reading `this.caption` before `super()` is allowed." Early field assignment is a narrow exception, whereas reading instance state remains restricted. An early-assigned field must not have a conflicting field initializer and must obey `final` definite assignment rules. Typical validation code **does not need** this exception; prefer local variables and assign fields in the epilogue as in `ImportTask`.

## 9. Validating Before `this(...)` Is Also Valid

JEP 513 does not apply solely to `super(...)`. A constructor can validate and normalize **before delegating** to another constructor in the same class via `this(...)`.

```java
import java.util.Locale;
import java.util.Objects;

class RequestBase {
    final String requestCode;

    RequestBase(String requestCode) {
        this.requestCode = requestCode;
    }
}

final class SearchRequest extends RequestBase {
    final int pageSize;

    SearchRequest(String rawCode) {
        String normalized = Objects
            .requireNonNull(rawCode, "rawCode")
            .strip()
            .toUpperCase(Locale.ROOT);

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(
                "requestCode must not be empty");
        }

        this(normalized, 50);
    }

    SearchRequest(String code, int pageSize) {
        String normalized = Objects
            .requireNonNull(code, "code")
            .strip();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(
                "requestCode must not be empty");
        }

        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException(
                "pageSize must be in 1..100");
        }

        super(normalized);
        this.pageSize = pageSize;
    }
}
```

With `new SearchRequest(" abc ")`, the single-parameter constructor normalizes to `"ABC"` and then calls `this("ABC", 50)`. The two-parameter constructor validates again and finally calls `super("ABC")`.

**Why validate again?** Because the two-parameter constructor can also be called directly by callers. Every public/package API constructor must preserve its input invariants rather than assuming it is only invoked through a single delegation path.

**You must not** call both `this(...)` and `super(...)` in the same constructor body, nor form a circular `this(...)` chain across constructors. The delegation chain must ultimately reach a constructor that performs superclass initialization.

### 9.1. Records and Alternate Constructors

In Java 25, a record cannot explicitly call `super(...)`, yet a record's secondary (non-canonical) constructor can validate inputs **before** `this(...)` to the canonical constructor:

```java
record Size(int width, int height) {
    Size {
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException(
                "Dimensions must be positive");
        }
    }

    Size(String raw) {
        String text = java.util.Objects
            .requireNonNull(raw, "raw")
            .strip();

        String[] parts = text.split("x", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException(
                "Format must be widthxheight");
        }

        int width;
        int height;
        try {
            width = Integer.parseInt(parts[0].strip());
            height = Integer.parseInt(parts[1].strip());
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                "width and height must be integers", ex);
        }

        this(width, height);
    }
}
```

`new Size("640x480")` succeeds; `new Size("abc")` is rejected before `this(...)`. The record's canonical constructor still enforces the "positive width/height" invariant regardless of which constructor a caller uses. This applies the new feature without pushing all validation into a complicated static helper.

## 10. Constructor Structure Still Has Mandatory Rules

Flexible Constructor Bodies **do not** turn `super(...)` and `this(...)` into statements that can be placed anywhere.

| Java 25 Rule | Example or Consequence |
|---|---|
| A constructor body has **at most one** explicit constructor invocation | Cannot have both `this(...)` and `super(...)`. |
| The constructor invocation must appear in a valid syntactic position | Cannot put `super()` inside `if` branches, `try`, or loops. |
| When no explicit constructor invocation is present, the no-arg superclass constructor is called **implicitly before the constructor body** | An `if` at the top of the body does not run before implicit `super()`. |
| No unrestricted access to the instance under construction in the prologue/invocation arguments | Restrictions on `this`, `super.field`, instance method/field reads. |
| A prologue may throw an exception | When thrown, the subsequent constructor invocation is not executed. |
| Every constructor must still satisfy definite assignment, type checking, and access control | Having a prologue does not bypass Java's `final`/visibility rules. |
| Cannot use `return` to skip mandatory superclass initialization | Use `throw` for invalid input; do not try to return an uninitialized object. |
| The parent constructor may still throw errors | Subclass validation does not replace the parent's contract. |

### 10.1. Invalid Placement of `super(...)` Example

```java
class Base { Base(int value) {} }

class InvalidBranches extends Base {
    InvalidBranches(int value) {
        if (value >= 0) {
            super(value); // INVALID: constructor invocation inside an if branch.
        } else {
            super(0);     // INVALID: two super paths written inside an if.
        }
    }
}
```

Fix by checking, preparing the value, and calling `super(...)` **once**:

```java
class ValidBranches extends Base {
    ValidBranches(int value) {
        if (value < 0) {
            throw new IllegalArgumentException(
                "value must not be negative");
        }

        int normalized = value;
        super(normalized);
    }
}
```

The invalid code above is meant only to be read or to observe a **compile error** in an exercise; do not include it in a shared project build.

## 11. JUnit Testing: Proving Validation Occurs Before the Superclass

Testing that an `IllegalArgumentException` is thrown **is not enough**: if you validate after `super()`, the test will still see the exception while the superclass has already produced side effects. Verify **execution order and the parent constructor call count**.

For `ConstructorValidationDemo.java` from Section 5, use JUnit Jupiter in `ConstructorValidationDemoTest.java` (same package):

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ConstructorValidationDemoTest {

    @BeforeEach
    void resetCounter() {
        ConstructorValidationDemo.BaseTask.constructorCalls = 0;
    }

    @Test
    void blankNameFailsBeforeParentConstructor() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new ConstructorValidationDemo.ImportTask("  ", 100));

        assertEquals(
            0, ConstructorValidationDemo.BaseTask.constructorCalls);
    }

    @Test
    void nullNameFailsBeforeParentConstructor() {
        var error = assertThrows(
            NullPointerException.class,
            () -> new ConstructorValidationDemo.ImportTask(null, 100));

        assertEquals("rawName", error.getMessage());
        assertEquals(
            0, ConstructorValidationDemo.BaseTask.constructorCalls);
    }

    @Test
    void invalidBatchSizeFailsBeforeParentConstructor() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new ConstructorValidationDemo.ImportTask("import", 0));

        assertEquals(
            0, ConstructorValidationDemo.BaseTask.constructorCalls);
    }

    @Test
    void validInputInitializesParentExactlyOnce() {
        var task = new ConstructorValidationDemo.ImportTask(
            "  daily import  ", 250);

        assertEquals("daily import", task.name);
        assertEquals(250, task.batchSize);
        assertEquals(
            1, ConstructorValidationDemo.BaseTask.constructorCalls);
    }

    @Test
    void boundaryValuesAreAccepted() {
        var task1 = new ConstructorValidationDemo.ImportTask("a", 1);
        var task2 = new ConstructorValidationDemo.ImportTask("b", 1_000);

        assertEquals(1, task1.batchSize);
        assertEquals(1_000, task2.batchSize);
        assertEquals(
            2, ConstructorValidationDemo.BaseTask.constructorCalls);
    }
}
```

These tests illustrate **sequential** test logic; they use a static counter for observation. If JUnit runs tests in parallel, a shared counter can cause race conditions and flaky tests. In real projects, avoid mutating global state in tests or use an appropriate test fixture/synchronization design.

### 11.1. Verifying Both Output and Error Messages

A test suite should confirm:

- Invalid input is rejected **before the superclass constructor runs**.
- The exception type accurately reflects a `null` error or a domain error.
- The message is clear enough for callers to fix input without leaking secrets.
- No superclass side effects occur when a subclass validation fails.
- Input is normalized properly and the superclass receives the right value after validation.
- Boundary values `1` and `1000` are accepted; `0` and `1001` are rejected.

The tests are provided for readers to run with JDK 25 and JUnit 5. They are not outputs compiled or executed inside the documentation environment.

## 12. Checking Build Tools to Use Java 25 Properly

When using Flexible Constructor Bodies, the compiler must understand the Java 25 language. Checking `java --version` alone is insufficient if `javac`/IDE/Maven/Gradle uses a different JDK.

```bash
java --version
javac --version

# Test the Java 25 file directly:
javac --release 25 ConstructorValidationDemo.java
java ConstructorValidationDemo
```

With Maven, configure the appropriate compiler target:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>
```

With Gradle Groovy DSL, declare the toolchain:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}
```

Beyond the toolchain, verify that the wrapper, compiler plugin, and IDE support Java 25. If a project must continue running on JDK 21, **do not** set `--release 25` and deploy artifacts to JDK 21. Choose a compatible runtime or hold off on using Java 25 syntax in code that requires backward compatibility.

**Do not use `--enable-preview` for JEP 513 in Java 25:** the feature is final. Do not copy preview configurations from Java 22–24 articles, as those were stages before JEP 513 became standard language syntax.

## 13. Troubleshooting and Fixes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Compiler reports `super(...) must be first` or rejects syntax | Compiler/IDE does not yet support Java 25 | Check `javac --version`, toolchain, and update tooling. |
| Parent constructor still runs despite `if` at top of body | Missing explicit `super(...)`, so compiler inserts `super()` before body | Place explicit `super()` after the prologue. |
| Error reading `this.field` before constructor invocation | Accessing instance inside early construction context | Use parameters/locals; read fields after `super()`. |
| Error calling instance method before `super()` | Method requires uninitialized `this` receiver | Use a pure `static` method or inline validation. |
| Error saying `super()` cannot be inside `if` | Constructor invocation is inside a control-flow branch | Validate beforehand, call `super(...)` once in a valid position. |
| Error that `final` field might not have been assigned | Does not satisfy definite assignment across all valid paths | Assign exactly once in prologue/epilogue per field rules. |
| Validation returns wrong message or leaks sensitive data | Interpolating raw parameter directly into exception/log | State parameter name and violated rule; do not print secrets. |
| Test sees exception, yet superclass already ran | Validation sits after `super()` or relies on implicit `super()` | Add a side-effect/counter assertion in the parent constructor. |
| Parent constructor calls overridden method and sees uninitialized field | Superclass design has premature virtual dispatch | Prefer fixing superclass design; consider eligible early field assignment before `super()`. |
| Normalized data is still rejected by superclass | Superclass contract is stricter | Align invariants; do not catch broad exceptions to mask errors. |

### 13.1. Code Review Checklist

Before merging Java 25 constructor code with a prologue, verify:

1. **Is there an explicit `super(...)` or `this(...)` after validation?**
2. **Do all valid paths reach the constructor invocation exactly once?**
3. **Does the prologue read only parameters, local variables, static members, or objects independent of `this`?**
4. **Are null, blank, malformed, and out-of-range inputs clearly defined?**
5. **Do exception messages avoid exposing sensitive data and avoid masking system errors?**
6. **Are there any hard-to-roll-back side effects before the parent constructor?**
7. **Is there a test proving the superclass does not run on invalid input?**
8. **Do the compiler, CI, and actual runtime all use a supported Java 25 environment?**

## 14. Hands-On Practice

### Exercise A — Fail-Fast Before the Superclass

Create `BaseConnection` with a static counter incremented in its constructor and `SecureConnection` taking `host` and `port`. Requirements: `host` must not be null/blank, `port` must be in `1..65535`; when invalid, throw `IllegalArgumentException` or `NullPointerException` **before the `BaseConnection` constructor increments the counter**. Call `super(normalizedHost)` after the prologue.

**Evidence to submit:** output for invalid and valid inputs, parent counter before/after, and tests at both port boundary values.

### Exercise B — Fixing an Implicit `super()` Bug

Start from `WrongAssumption` in Section 2. Run with null input and verify why the parent constructor message appears. Refactor into `FailFastChild` with an explicit `super()` placed after the `if`; explain the new order.

### Exercise C — Moving Validation Across a Constructor Chain

Write `SearchRequest` with two constructors: one accepting `String rawCode`, and one accepting `String code, int pageSize`. In the first constructor, normalize `code` and throw if empty before `this(...)`. The second constructor validates `pageSize` before `super(...)`. Ensure validation still runs when the second constructor is called directly.

### Exercise D — Reading Compile Errors

Create **separate** intentionally invalid classes: reading `this.field` before `super()`, calling an instance method, placing `super()` inside `if`, calling both `this(...)` and `super(...)`. Compile each file to read the errors; do not put all invalid examples in the main project build.

### Exercise E — Design Evaluation

Suppose a superclass calls an overridable method from its constructor and the subclass needs a `final` field. Compare:

- Updating the superclass not to call overridable methods before object initialization finishes (preferred if possible).
- Early-assigning the subclass's blank final field in the prologue, followed by `super()` (when conforming to Java 25 rules).

Explain why the second solution is valid within a narrow scope yet does not eliminate all risks of virtual dispatch in constructors.

## 15. Verification Matrix and Self-Assessment Questions

| ID | Scenario | Expected |
|---|---|---|
| FCB-01 | Compile `PositiveBigInteger` on JDK 25 | Passes without `--enable-preview`. |
| FCB-02 | `new PositiveBigInteger(0)` | Throws `IllegalArgumentException` before `super(String)`. |
| FCB-03 | `ImportTask("   ", 100)` | Empty name error; `BaseTask.constructorCalls == 0`. |
| FCB-04 | `ImportTask(null, 100)` | `NullPointerException`; parent constructor has not run. |
| FCB-05 | `ImportTask("import", 0)` | `IllegalArgumentException`; parent constructor has not run. |
| FCB-06 | `ImportTask("  daily import ", 100)` | Name normalized; superclass runs once. |
| FCB-07 | Constructor lacking explicit `super()` | Constructor body runs after implicit `super()`. |
| FCB-08 | Reading `this.field` before `super()` | Compiler reports early construction context error. |
| FCB-09 | Assigning subclass blank final field before `super()` | Valid if all JLS conditions are met; field is not re-read in prologue. |
| FCB-10 | Placing `super()` inside each `if` branch | Compiler rejects it. |
| FCB-11 | `SearchRequest` with prologue before `this(...)` | Validation and delegation work properly. |
| FCB-12 | `Size("640x480")` | Parsed in prologue and invokes record's canonical constructor. |
| FCB-13 | `Size("abc")` | Reports invalid format before `this(...)`. |
| FCB-14 | Run build with `--release 25` and runtime 25 | Runs Java 25 examples without enabling preview. |
| FCB-15 | Review message for sensitive inputs | Does not leak raw token/password/secret. |

**Self-check questions:**

1. Why does Java 25 allow writing `if` before `super(...)` while still forbidding unrestricted access to `this`?
2. What is the difference between a constructor prologue and epilogue?
3. Why is a constructor without an explicit `super()` **not** considered to have a prologue before the parent?
4. Does throwing an exception in the prologue allow the parent constructor to run?
5. In `ImportTask`, why is `Objects.requireNonNull` called before `strip()`?
6. Why should invalid data be caught before the superclass opens resources or writes logs?
7. How does calling a static helper in the prologue differ from calling an instance helper on `this`?
8. Can `super(...)` be placed inside `if/else` to choose between two parent constructors? Explain.
9. When is assigning `this.field` before `super()` allowed, and why cannot that field be read freely?
10. Why does calling an overridable method from a superclass constructor remain a risky design?
11. How does a prologue before `this(...)` help when there are multiple constructor overloads?
12. What kind of unit test proves **execution order** rather than merely proving an exception was thrown?
13. Why does Java 25 not require `--enable-preview` for JEP 513?
14. When code must support a Java 21 runtime, can this syntax be used directly in production artifacts?

**Completion criteria:** You can write constructors that validate parameters, normalize data, and throw exceptions **before the superclass constructor call**; explain the early construction context; provide tests proving the superclass does not run on invalid data; and use the stable Java 25 compiler without old preview flags.

## 16. Official References

- [OpenJDK — JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513)
- [Oracle Java SE 25 Language Updates — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html)
- [Java Language Specification SE 25 — §8.8.7 Constructor Body and §8.8.7.1 Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7)
- [Java Language Specification SE 25 — §12.5 Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5)
- [Java Language Specification SE 25 — §16 Definite Assignment](https://docs.oracle.com/javase/specs/jls/se25/html/jls-16.html)
- [Oracle — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html)

**Key takeaway:** In Java 25, a constructor can **fail fast before `super(...)`** using clear statements. This is a tool for protecting invariants and avoiding superclass side effects when parameters are invalid; it is not a license to access a half-initialized object. Keep the prologue short and focused on pure computation/validation, use local variables, place the parent constructor invocation in a valid position, and verify the exact order with tests.
