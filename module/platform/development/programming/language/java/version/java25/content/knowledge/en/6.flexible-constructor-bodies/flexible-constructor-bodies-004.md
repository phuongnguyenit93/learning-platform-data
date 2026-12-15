# Computing Intermediate Values to Pass to super or this

## 1. Lesson Objectives and the Problem to Solve

In Java, a subclass constructor often passes data to a superclass constructor via **super(...)**; a constructor can also forward initialization to another constructor of the same class via **this(...)**. Real-world inputs are not always in ready-to-use form. For example, you might need to normalize a name, convert a decimal currency amount into cents, parse a URI, validate dimensions, or prevent integer overflow before passing arguments to the target constructor.

**Java 25** finalizes **Flexible Constructor Bodies (JEP 513)**: appropriate statements can be placed **before** an explicit **super(...)** or **this(...)** constructor invocation. As a result, intermediate calculations, validation checks, and argument selection can live directly inside the constructor instead of being crammed into a long expression or a static method created solely to work around syntax rules. The feature is **final** in Java 25 and does not require **--enable-preview**.

The lesson **Computing Intermediate Values to Pass to super or this**, in the **Flexible Constructor Bodies** chapter of the **JAVA_VERSION_JAVA25** track, focuses on modern Java techniques that remain supported. It is part of leveraging Java 25 alongside compact source files, module imports, ScopedValue, the KDF API, AOT cache, and JFR in the track, though those topics are **not required** to understand constructors.

After this lesson, you will be able to:

1. Distinguish the **prologue**, **explicit constructor invocation**, and **epilogue**.
2. Compute one or more local variables, validate data, and pass the result into **super(...)**.
3. Prepare data and then delegate via **this(...)**, avoiding duplicate calculations and preserving object invariants.
4. Understand **early construction context** restrictions: no reading state of the instance under construction and no calling instance methods, with a narrow exception for early assignment of certain fields.
5. Verify execution order, exceptions, arithmetic overflow, and constructor chaining flows.
6. Configure Java 25 for compilation/CI and recognize errors caused by using an older compiler release.

## 2. New Constructor Structure in Java 25

A constructor with an explicit invocation is structured as follows:

~~~java
class Parent {
    Parent(String value) {
        System.out.println("Parent: " + value);
    }
}

class Child extends Parent {
    Child(String raw) {
        // (1) Prologue: validate and compute using parameters and local variables.
        String normalized = java.util.Objects.requireNonNull(raw).strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Name must not be empty");
        }

        // (2) Pass data to the superclass constructor.
        super(normalized);

        // (3) Epilogue: permitted to interact with the instance after super().
        System.out.println("Child created");
    }
}
~~~

| Phase | Contents | Key Notes |
| --- | --- | --- |
| **Prologue** | Statements before **super(...)** or **this(...)**. | May use parameters, local variables, and static members; restricted from using the instance under construction. |
| **Constructor invocation** | A single **super(...)** or **this(...)** statement at constructor body level. | At most one explicit constructor call in the body; must have a valid initialization path. |
| **Epilogue** | Statements after the constructor invocation. | Once the corresponding constructor chain completes, **this** and instance members can be used under standard rules. |

~~~mermaid
flowchart TD
    A["new Child(raw)"] --> B["Prologue: validate + normalize raw"]
    B --> C{"Valid data?"}
    C -->|No| E["Throw exception; do not call super"]
    C -->|Yes| D["super(normalized)"]
    D --> F["Superclass constructor"]
    F --> G["Initialize Child instance per Java order"]
    G --> H["Child's epilogue"]
    H --> I["Object ready to return"]
~~~

**Important:** being allowed to write statements in the prologue **does not** mean the object is already fully initialized. Java preserves safety constraints against using **this/super** prematurely. Declaring local variables before `super` **does not** make superclass fields ready to read.

If a constructor **does not** contain an explicit invocation and the class is not **Object**, the compiler still treats it as having an implicit **super()** at the beginning; the written statements belong to the epilogue. To have a true prologue, you must write **super(...)** or **this(...)** explicitly.

## 3. Basic Pattern: Computing a Value Before super(...)

Suppose a superclass accepts a validated size, while the subclass receives a raw side length. Before calling the superclass, we want to verify validity and compute the area with overflow checking:

~~~java
class Area {
    private final long squareUnits;

    Area(long squareUnits) {
        if (squareUnits <= 0) {
            throw new IllegalArgumentException("Area must be positive");
        }
        this.squareUnits = squareUnits;
    }

    long squareUnits() {
        return squareUnits;
    }
}

final class SquareArea extends Area {
    SquareArea(long side) {
        if (side <= 0) {
            throw new IllegalArgumentException("Side must be positive");
        }

        // Math.multiplyExact throws if long multiplication overflows.
        long computedArea = Math.multiplyExact(side, side);
        super(computedArea);
    }
}
~~~

**Usage:** **new SquareArea(12).squareUnits()** returns **144**. A value of **side = 0** is rejected **before** `Area`'s constructor runs. An extremely large **side** value causes **Math.multiplyExact** to throw **ArithmeticException** rather than silently overflowing and passing a wrong value to `super`.

If the calculation were placed directly inside **super(Math.multiplyExact(side, side))**, the code could still be valid. What is new in Java 25 is that you can split the work into **clear steps**: validate, compute a local variable, validate further, and then call `super` with the prepared variable.

### When Should You Use a Prologue?

A prologue is especially useful when you need **multiple statements**, **multiple intermediate values**, or **fail-fast behavior before superclass constructor side effects**. For a single simple expression, there is no need to pull logic before `super` just to use the new feature.

## 4. Complete Example: Normalizing Strings and Converting Money to Cents

In an invoicing system, the superclass constructor stores a **normalized customer name** and a **total amount as integer cents**. The subclass accepts a raw string together with a **BigDecimal**. We want to avoid handling money with **double** and report invalid inputs clearly before calling the superclass.

Save all the code below into **InvoiceDemo.java** and run it with JDK 25:

~~~java
import java.math.BigDecimal;
import java.util.Objects;

public class InvoiceDemo {

    static class InvoiceBase {
        private final String customer;
        private final long totalCents;

        InvoiceBase(String customer, long totalCents) {
            this.customer = customer;
            this.totalCents = totalCents;
        }

        String customer() {
            return customer;
        }

        long totalCents() {
            return totalCents;
        }
    }

    static final class Invoice extends InvoiceBase {
        private final BigDecimal sourceAmount;

        Invoice(String rawCustomer, BigDecimal amount) {
            // Prologue: does not read or call members of the Invoice instance.
            String customer = Objects.requireNonNull(rawCustomer, "customer")
                    .strip();
            if (customer.isEmpty()) {
                throw new IllegalArgumentException("customer must not be empty");
            }

            Objects.requireNonNull(amount, "amount");
            if (amount.signum() < 0) {
                throw new IllegalArgumentException("amount must not be negative");
            }

            BigDecimal scaled = amount.movePointRight(2);
            long cents = scaled.longValueExact();

            // Values computed once and fully validated.
            super(customer, cents);

            // Epilogue: now safe to manipulate the instance.
            this.sourceAmount = amount;
        }

        BigDecimal sourceAmount() {
            return sourceAmount;
        }
    }

    public static void main(String[] args) {
        Invoice invoice = new Invoice("  Lan  ", new BigDecimal("125.30"));
        System.out.println(invoice.customer());     // Lan
        System.out.println(invoice.totalCents());   // 12530
        System.out.println(invoice.sourceAmount()); // 125.30
    }
}
~~~

There are three intermediate values here:

- **customer** is obtained via **strip()**, independent of the instance.
- **scaled** is the `BigDecimal` after shifting from currency units to cents assuming **two decimal places**.
- **cents** uses **longValueExact()** so there is no silent rounding and values outside the `long` range are rejected.

If the input is **new BigDecimal("1.234")**, converting to **123.4 cents** is not an integer, so **longValueExact()** throws **ArithmeticException**. If an application wants rounding, it must explicitly define a **RoundingMode** per business rules rather than letting a library pick arbitrarily. If a currency has a decimal scale other than 2, the scaling rule must be redesigned rather than copied verbatim.

**Benefit:** the superclass only receives normalized data, while invalid cases are rejected before the superclass object is initialized. This is an example of intermediate calculation, not a complete guide to accounting or monetary modeling.

## 5. Preparing Multiple Arguments and Avoiding Duplicate Computation

A prologue can contain multiple independent statements operating on **parameters**, **local variables**, and **static** methods. Example building a report from a task list:

~~~java
import java.util.List;
import java.util.Objects;

class ReportBase {
    final String title;
    final int rowCount;

    ReportBase(String title, int rowCount) {
        this.title = title;
        this.rowCount = rowCount;
    }
}

final class TaskReport extends ReportBase {
    private final List<String> tasks;

    TaskReport(String rawTitle, List<String> inputTasks) {
        String title = Objects.requireNonNull(rawTitle, "title").strip();
        if (title.isEmpty()) {
            throw new IllegalArgumentException("title is empty");
        }

        List<String> safeTasks =
                List.copyOf(Objects.requireNonNull(inputTasks, "tasks"));
        if (safeTasks.isEmpty()) {
            throw new IllegalArgumentException("At least one task is required");
        }
        int count = safeTasks.size();

        super(title, count);
        this.tasks = safeTasks;
    }

    List<String> tasks() {
        return tasks;
    }
}
~~~

**List.copyOf(...)** creates a list that cannot be modified through the `List` API and rejects null elements; this is an appropriate choice when isolating internal data from a mutable list supplied by the caller. Both **count** and the list are constructed **once**, avoiding repeating transformations across two or three `super` arguments.

Do not put all complex business processing inside constructors. If preparation requires **network I/O, transactions, closeable resources**, or asynchronous branches, a **factory/service** is usually clearer and easier to test. The prologue is a good place for **pure validation and value computation**, not a substitute for business orchestration.

## 6. Computing Values Before this(...): Delegating to a Same-Class Constructor

**this(...)** lets overloaded constructors share a single central constructor to assign fields and enforce invariants. In Java 25, an overload can **parse, normalize, and validate data** before invoking another overload.

Example of a **ConnectionOptions** class accepting two input forms: a **host/port** pair or a **URI**:

~~~java
import java.net.URI;
import java.util.Locale;
import java.util.Objects;

public final class ConnectionOptions {
    private final String host;
    private final int port;

    public ConnectionOptions(String host, int port) {
        String validatedHost = Objects.requireNonNull(host, "host").strip();
        if (validatedHost.isEmpty()) {
            throw new IllegalArgumentException("host is empty");
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("port out of valid range");
        }
        this.host = validatedHost.toLowerCase(Locale.ROOT);
        this.port = port;
    }

    public ConnectionOptions(URI uri) {
        // Overload prologue: uses only parameters/locals/static calls.
        Objects.requireNonNull(uri, "uri");
        String scheme = uri.getScheme();
        boolean https = "https".equalsIgnoreCase(scheme);
        boolean http = "http".equalsIgnoreCase(scheme);
        if (!https && !http) {
            throw new IllegalArgumentException("Only HTTP or HTTPS supported");
        }

        String parsedHost = uri.getHost();
        if (parsedHost == null || parsedHost.isBlank()) {
            throw new IllegalArgumentException("URI missing host");
        }
        int parsedPort = uri.getPort();
        int effectivePort = parsedPort == -1 ? (https ? 443 : 80) : parsedPort;

        // Computed local variables are passed to the central constructor.
        this(parsedHost, effectivePort);
    }

    public String host() {
        return host;
    }

    public int port() {
        return port;
    }
}
~~~

When calling **new ConnectionOptions(URI.create("https://Example.COM/path"))**, the `URI` constructor computes **parsedHost** and **effectivePort = 443**, and then **this(parsedHost, effectivePort)** runs the central constructor. The result has **host()** equal to **example.com** and **port()** equal to **443**.

**Design note:** this example verifies scheme, host, and port to illustrate constructor chaining, but does not implement full URL/IDN, user-info, security, or networking policies. Do not treat it as a complete production URL parser.

### Constructor Chaining Sequence

~~~mermaid
sequenceDiagram
    participant U as Caller
    participant A as ConnectionOptions(URI)
    participant B as ConnectionOptions(String,int)
    participant O as Object()
    U->>A: new ConnectionOptions(uri)
    A->>A: validate scheme/host; compute port
    A->>B: this(parsedHost, effectivePort)
    B->>O: implicit super()
    O-->>B: complete
    B->>B: validate and assign host, port
    B-->>A: complete
    A-->>U: instance
~~~

The prologue before **this(...)** runs **before** the delegated constructor. The epilogue of the `URI` constructor, if any, runs only **after** the central constructor completes. **this(...)** calls must not form a direct or indirect cycle.

## 7. Special Case: Record Constructors Using this(...)

**Records** retain their own initialization rules. A **non-canonical** constructor of a record must delegate to the canonical constructor via **this(...)**; Java 25 permits processing data before that call.

~~~java
import java.math.BigDecimal;
import java.util.Locale;
import java.util.Objects;

record Price(String currency, long cents) {
    Price {
        Objects.requireNonNull(currency, "currency");
        if (currency.length() != 3) {
            throw new IllegalArgumentException("Three-letter currency code required");
        }
        if (cents < 0) {
            throw new IllegalArgumentException("negative cents");
        }
    }

    Price(String input) {
        Objects.requireNonNull(input, "input");
        String[] parts = input.strip().split(":", 2);
        if (parts.length != 2) {
            throw new IllegalArgumentException("Format: CUR:amount");
        }

        String code = parts[0].strip().toUpperCase(Locale.ROOT);
        BigDecimal amount = new BigDecimal(parts[1].strip());
        long normalizedCents = amount.movePointRight(2).longValueExact();

        this(code, normalizedCents);
    }
}
~~~

**new Price("usd:12.50")** invokes the **Price(String)** overload and delegates to the record's canonical constructor, producing **Price("USD", 1250)**. Canonical validation continues to guard every record construction path; overloads cannot bypass invariants.

**Do not confuse the two cases:** **Price { ... }** is a record's **compact canonical constructor**, **not** a compact source file. A record's canonical constructor cannot explicitly invoke **super(...)** or **this(...)** like a non-canonical constructor; computing values before **this(...)** here resides in the **non-canonical overload**.

## 8. Rules Table: What Is the Prologue Permitted to Do?

In an **early construction context** (the prologue and expressions inside the constructor invocation), code is prohibited from directly or indirectly using **the instance under initialization**, apart from specifically defined early field assignment exceptions.

| Operation in the prologue | Valid? | Reason |
| --- | --- | --- |
| Reading constructor parameters, declaring local variables, computing expressions. | **Yes** | Does not touch current instance state. |
| Using **Objects.requireNonNull**, **Math.multiplyExact**, static methods. | **Yes** | Does not need current instance. |
| **if** followed by `throw` on invalid input. | **Yes** | Can fail fast before `super`/`this`. |
| Loops summing values from parameter data. | **Yes**, if not using the current instance. | Uses local variables to produce arguments. |
| Calling **this.instanceMethod()**, **instanceMethod()**, or using **this** as an object. | **No** | Access to the instance under construction is not yet allowed. |
| Reading **this.field**, **field**, or **super.field** of the current instance. | **No** | Cannot read instance state before the corresponding constructor completes. |
| Calling **super.method()** or taking an instance method reference. | **No** | Depends on current instance / superclass state. |
| Early-assigning a field declared by the current class without an initializer, via simple assignment. | **Conditionally yes** | Java 25 exception; see Section 9. |
| **return;** in a constructor. | **No** | Constructor body prohibits `return` statements in the prologue. |
| Placing **super(...)** inside **if**, a loop, or **try**. | **No** | Constructor invocation is a dedicated construct at constructor body level. |
| Having both **super(...)** and **this(...)** in the same constructor. | **No** | Each constructor has at most one explicit invocation. |

### Intentionally Invalid Examples to Read Compiler Diagnostics

The following snippet **does not compile**; keep it separate from valid examples:

~~~java
class Base {
    Base(int code) {}
}

class BadChild extends Base {
    private int cached;

    BadChild(int code) {
        // Invalid: reading an instance field too early.
        int x = cached;

        // Invalid: cannot call an instance method before super.
        logInput();

        super(code);
    }

    void logInput() {
        System.out.println("Starting");
    }
}
~~~

**Fix:** use **code**, a local variable, or a static helper instead of **cached/logInput()** in the prologue. Operations that truly need to read the instance must move to the epilogue. **Do not try to fix it by calling `this.logInput()`**, because adding **this.** does not make the instance ready earlier.

Another syntax error:

~~~java
class InvalidShape extends Base {
    InvalidShape(int code) {
        if (code > 0) {
            // Invalid: super(...) cannot be nested inside an if.
            super(code);
        }
    }
}
~~~

Replace with an **if** solely to validate/throw, then place **super(code)** at constructor body level:

~~~java
class ValidShape extends Base {
    ValidShape(int code) {
        if (code <= 0) {
            throw new IllegalArgumentException("code must be positive");
        }
        super(code);
    }
}
~~~

## 9. Early Field Assignment Exception: Understand Properly, Do Not Abuse

Java 25 also permits **certain simple assignments** to fields of the class currently being constructed **before super(...)**. This mechanism protects against cases where a parent constructor calls an overridable method, causing the subclass implementation to run before subclass fields are initialized.

The following example illustrates what Java 25 supports:

~~~java
class ParentService {
    ParentService() {
        report();
    }

    void report() {
        System.out.println("ParentService");
    }
}

final class NamedService extends ParentService {
    private final String safeName; // No initializer declared on the field.

    NamedService(String rawName) {
        String normalized =
                java.util.Objects.requireNonNull(rawName, "name").strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Empty name");
        }

        // Valid exception: simple assignment to field declared by NamedService.
        this.safeName = normalized;
        super();
    }

    @Override
    void report() {
        System.out.println(safeName);
    }
}
~~~

When creating **new NamedService(" Lan ")**, the parent constructor calls **report()**; the **safeName** value has already been assigned, so it prints **Lan** rather than the default **null**.

**Do not mistakenly think every field can be used normally before `super`:**

- Only certain **assignments to fields of the current class** are allowed; reading the previous value is prohibited.
- An early-assigned field **must not have an initializer in its field declaration** or conflicting initialization according to language rules.
- **this.field = value** here is a specific exception for using **this**; it does not permit **this.method()**, passing **this** as an argument, **this.field++**, **this.field += ...**, or accessing `super` fields.
- With **final fields** and constructor chaining, all definite assignment rules must hold; do not reassign the same field after invoking another constructor.

The focus of this lesson remains **computing intermediate values to pass to `super`/`this`**; early field assignment is only a related capability. **A parent constructor calling an overridable method remains a risky design**; if you control the parent source, prefer not calling overridable methods in constructors rather than relying solely on workarounds.

## 10. Evaluation Order and Side Effects

A prologue runs in normal Java statement order. For **super(a, b)** or **this(a, b)**, arguments are evaluated **from left to right** before the target constructor begins. If the prologue or evaluating an argument throws an exception, the target constructor invocation **does not** take place.

Example:

~~~java
class ParentCall {
    ParentCall(String name, int size) {
        System.out.println("PARENT: " + name + "/" + size);
    }
}

class DerivedCall extends ParentCall {
    DerivedCall(String name, int size) {
        System.out.println("VALIDATING");
        String clean = java.util.Objects.requireNonNull(name).strip();
        if (clean.isEmpty() || size < 0) {
            throw new IllegalArgumentException("Invalid parameters");
        }
        int adjusted = Math.addExact(size, 1);
        super(clean, adjusted);
        System.out.println("CHILD");
    }
}
~~~

With **new DerivedCall("Lan", 2)**, the log order is **VALIDATING → PARENT: Lan/3 → CHILD**. With **new DerivedCall(" ", 2)**, only **VALIDATING** prints, followed by an exception; the parent constructor is never called. With **size = Integer.MAX_VALUE**, **Math.addExact** throws **ArithmeticException** before `super`.

However, **the prologue itself can cause side effects** (logging, mutating a static counter, opening resources). If an exception occurs, those side effects do not roll back automatically. Good practice is to keep the prologue **short and predictable**, preferring pure transformations; do not open files, spawn threads, or establish network connections just to compute constructor arguments.

**There is no automatic guarantee of atomicity or rollback.** Checking inputs before `super` avoids side effects **inside the parent constructor**, yet does not restore external data already modified by the prologue itself.

## 11. Compiling with Java 25 and Checking Compatibility

**Flexible Constructor Bodies** has been **final since JDK 25** and does not require **--enable-preview**. If a file with statements before `super`/`this` triggers an older language-level error, check the compiler version and target release first.

Terminal example:

~~~bash
java --version
javac --version

# If in the directory containing InvoiceDemo.java:
javac --release 25 InvoiceDemo.java
java InvoiceDemo
~~~

**--release 25** requires a Java 25-capable compiler and targets Java 25 APIs and bytecode. With **--release 21**, code with a prologue before `super` will not be accepted under the Java 21 language. The **application runtime JDK** must be compatible with the compiled bytecode; Java 25 class files have **major version 69**.

If Gradle is the build tool, use **Java Toolchains** and release 25, with a Gradle wrapper version supporting Java 25 (Gradle **9.1+** for Java 25 per the compatibility matrix):

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
}
~~~

If using Maven, set the compiler release in **pom.xml** and ensure a JDK 25 compiler is selected via the Maven launcher or Maven Toolchains:

~~~xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>
~~~

**maven.compiler.release** does not install JDK 25 by itself. In CI or an IDE, verify the actual compiler invoked, SDK/language level, Maven/Gradle JVM, toolchain, Run JDK, and plugins supporting Java 25 syntax. **Building with JDK 25** and **building with compiler release 25** are two separate checks to verify.

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| Compiler says `super`/`this` must be first | Compiler or **--release** is below Java 25. | **javac --version**, toolchain, language level. |
| Cannot reference **this/super** before constructor | Code reads or calls members of the current instance. | Move operation to epilogue, or use locals/static helpers. |
| **cannot assign initialized field** | Early-assigning a field that already has an initializer. | Review field assignment rules; move after `super`. |
| **recursive constructor invocation** | **this(...)** forms a cycle. | Inspect the entire overload chain. |
| No suitable parent constructor found | `super` call has wrong signature or inaccessible constructor. | Check overloads/accessibility. |
| **UnsupportedClassVersionError** | Runtime is older than Java 25 class files. | Use a Java 25-capable JVM or target a lower release if code is compatible. |
| Compiles in terminal, IDE highlights errors | IDE/parser/plugin does not yet support Java 25. | Update IDE, SDK, compiler, and reimport build. |

### Do Not Use Preview Flags from Older JEPs

Historical articles referred to this feature as **Statements before super(...)** or **Flexible Constructor Bodies (Preview)**. Those were proposal stages prior to JEP 513's finalization. In Java 25 documentation, use the official syntax and **do not** enable **--enable-preview** just to put validation before `super`/`this`.

## 12. Testing Invariants Instead of Merely Checking Compilation

A syntactically valid constructor can still contain logic bugs. With Java 25, test:

1. **Happy path:** parameter normalization and arguments passed to `super`/`this` are accurate.
2. **Null/blank/negative:** the right exception type and helpful message before target constructor side effects occur.
3. **Overflow/precision:** use **Math.addExact**, **Math.multiplyExact**, **BigDecimal.longValueExact** when exact arithmetic is needed.
4. **Constructor chaining:** every overload preserves invariants and forms no cycles.
5. **Initialization order:** if early field assignment is used, values are not overwritten by other initializers.
6. **Tool compatibility:** `javac`, test runner, IDE, and CI all use Java 25.

JUnit 5 example verifying **SquareArea** (from Section 3):

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SquareAreaTest {
    @Test
    void computesAreaBeforeCallingParent() {
        assertEquals(144L, new SquareArea(12).squareUnits());
    }

    @Test
    void rejectsInvalidSide() {
        assertThrows(IllegalArgumentException.class,
                () -> new SquareArea(0));
    }

    @Test
    void rejectsLongOverflow() {
        assertThrows(ArithmeticException.class,
                () -> new SquareArea(Long.MAX_VALUE));
    }
}
~~~

This example does not rely on JUnit reflection on private constructors: constructors and classes in the same package have package-level access in tests. When moving code to production, adjust visibility to match the actual API.

### Measuring Order with Controlled Probes

If you need to prove **the superclass constructor does not run when the prologue fails**, design a parent constructor that records to a test-controlled event list or counter. Avoid relying solely on stdout or inspecting an object graph after a constructor throws an exception. Also inspect actual side effects of the prologue itself if it performs non-memory operations.

### Manual Checks Are Not Automated QA

The snippets in this lesson are instructional examples intended to run on JDK 25; when integrating into a real project, run your environment's build/test suite and check actual results. The lesson focuses on how to write and reason about the code; it does not imply that every specific IDE, plugin, or build configuration was executed in the authoring environment.

## 13. Alternative Design Choices: When Not to Use a Prologue?

**Flexible Constructor Bodies** does not make all static helpers or factories obsolete. Choose the tool to fit the requirement:

| Scenario | Suggestion | Reason |
| --- | --- | --- |
| Validate a few parameters and compute 1–3 local values before `super`. | **Constructor prologue** | Concise, readable, fail-fast. |
| Multiple overloads sharing one set of invariant rules. | **this(...)** to a central constructor | Avoids duplicated logic. |
| Normalization rules reused in many places. | **static** function or separate utility | Separates responsibilities and allows independent testing. |
| Processing involving I/O, HTTP, database, transactions. | **Factory/service** outside constructor | Manages errors, timeouts, resources, and side effects cleanly. |
| Must support Java 21 in the same source tree. | Keep Java 21 syntax or separate build/sources | Java 25 prologues do not compile with release 21. |
| Data is an immutable value without needing inheritance. | **Record** or immutable class | Do not create a hierarchy just to use `super`. |

### Avoid New Anti-Patterns

- **Hiding heavy work** in a prologue: e.g., making network calls to fetch data before `super`, making constructors unpredictable and hard to retry.
- **Using mutable static variables** to pass state between overloaded constructors instead of local variables, causing race conditions.
- **Reading the instance before initialization completes** through instance methods, lambdas capturing `this`, or nested inner objects.
- **Recomputing values** across multiple `super`/`this` arguments, especially if a function has side effects or produces random numbers.
- **Catching broad `Exception` and continuing initialization** with unsafe defaults, masking input errors.
- **Mixing validation and side effects:** calling a parent constructor may trigger I/O or other logic; ensure input is valid beforehand when possible.

## 14. Hands-On Exercises with Grading Criteria

### Exercise A — Normalizing Parameters Before `super`

Create **NormalizedAccount extends BaseAccount**, where the superclass constructor accepts **String accountId** and **long limit**. The subclass receives **rawId**, **baseLimit**, and **bonusLimit**. In the prologue:

1. **strip()** `accountId` and reject empty strings;
2. use **Math.addExact** to compute `totalLimit`;
3. verify `totalLimit` is non-negative;
4. call **super(normalizedId, totalLimit)**.

**Pass:** valid inputs yield correct values; empty strings and overflow are rejected **before** the parent constructor runs.

### Exercise B — Two Constructors and `this(...)`

Create **ServiceEndpoint** accepting **String host, int port** or **URI uri**. The `URI` constructor must check the scheme, extract the host, infer the default port, and call **this(host, port)**. The central constructor assigns both fields after checking its own invariants.

**Pass:** HTTP and HTTPS URLs resolve to the right ports; missing host or invalid port is rejected; field assignment logic is not duplicated across both overloads.

### Exercise C — Record with a Secondary Constructor

Create **record Quantity(String unit, long amount)** and add a constructor taking **String input** formatted as **UNIT:COUNT**. In the prologue, split the string, normalize the unit, parse the number, and call **this(unit, count)**. The canonical constructor must enforce invariants.

**Pass:** every record construction path goes through canonical validation; malformed inputs throw exceptions.

### Exercise D — Finding and Fixing Early Construction Context Errors

Write a constructor intentionally containing **this.print()** or reading **this.cached** before `super`. Record the `javac` 25 error message and then fix it by computing from parameters/local variables. Do not fix it by changing **this.method()** to **method()**, as that still calls an instance method.

**Pass:** understands why the compile error happens and knows what can safely move to the epilogue.

### Exercise E — Safe Early Field Assignment

Based on **NamedService** in Section 9, test assigning **final safeName** before `super` and observe the overridden method called by the superclass. Next, try adding an initializer right on the field declaration to see the compiler disallow the same early assignment. Finally, propose an architectural fix that **avoids calling overridable methods in the superclass constructor**.

**Pass:** distinguishes the field assignment exception from general instance reads/calls and understands why the exception should not be overused.

### Self-Check Questions

1. How does a prologue differ from an epilogue? When does a constructor have an implicit `super()`?
2. Why is **long area = Math.multiplyExact(side, side)** before `super` more helpful than **side * side**?
3. In a constructor with **this(...)**, when does the delegated constructor begin running?
4. Can **super(...)** be placed in an `if` branch when a condition holds? Why?
5. Why can **this.field = value** be valid before `super` under strict conditions, whereas **this.field++** is invalid?
6. If a prologue throws an exception, has the parent constructor run? What side effects might still have occurred?
7. Is **--enable-preview** needed when compiling Flexible Constructor Bodies with JDK 25?
8. Why might a Java 25 file compile on a local machine yet fail in Gradle/IDE/CI with an old syntax error?
9. In a record, what must a secondary constructor do to invoke the canonical constructor properly?
10. When should you choose a static helper or factory instead of pulling too much logic into a constructor prologue?

## 15. Official References and Staying Up to Date

Authoritative sources to verify against Java 25:

- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): proposal document finalized in Java 25.
- [Oracle Java 25 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): examples of prologue, early construction context, field assignment, and records.
- [Java Language Specification SE 25 §8.8.7 — Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7): constructor body grammar, prologue/epilogue, and restrictions.
- [JLS SE 25 §8.8.7.1 — Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7.1): `super`/`this` rules and constructor chaining.
- [JLS SE 25 §16 — Definite Assignment](https://docs.oracle.com/javase/specs/jls/se25/html/jls-16.html): constraints on assigning variables and fields.
- [Gradle Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Gradle versions supporting JDK 25.

**Do not treat Java 22–24 preview documentation as final rules**; view them solely as historical development context. When a tool or IDE reports an error, check **JLS SE 25** and **JEP 513** rather than adding preview flags or downgrading the language target. When developing a project that must support runtimes prior to Java 25, choose compatible source and API levels accordingly.

**Deliverables:** two runnable examples using **super(...)** and **this(...)** with multiple intermediate variables; at least one fail-fast check and one overflow test; an early construction context rules table; a constructor chaining test; and a Java 25 compiler/IDE/CI checklist. The goal is accurate computation, clean normalization, preserved invariants, and understanding initialization order—not merely pushing **super(...)** down a few lines without design value.
