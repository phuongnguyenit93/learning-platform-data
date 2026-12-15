# Constructor Delegation with `this(...)` and Definite Assignment Rules

> **Chapter:** Flexible Constructor Bodies  
> **Module:** `JAVA_VERSION_JAVA24` — explore Java 24 capabilities that remain valuable when developing on newer JDKs, select standard features, evaluate compatibility, and upgrade with testing.  
> **Updated:** 29/11/2026. `Flexible Constructor Bodies` was **Third Preview** in Java 24 ([JEP 492](https://openjdk.org/jeps/492)) but **became an official language feature in Java 25** ([JEP 513](https://openjdk.org/jeps/513)). This lesson uses the rules standardized in Java 25–27; steps specific to Java 24 are solely for testing or migrating code that still depends on preview, not guidance for starting new projects on an older JDK.

## 1. The Problem: Validating Data Before Delegating to Another Constructor

A class often has multiple constructors, yet state setup should be centralized in one consistent initialization path. A constructor accepting convenient input forms can **delegate** to a constructor taking normalized data using `this(...)` syntax.

In Java 21 or earlier versions before flexible constructor bodies were standardized, an explicit `this(...)` or `super(...)` call had to appear first in the constructor body. Therefore, processing arguments before calling `this(...)` typically had to be placed inside argument expressions or a `static` helper method:

```java
// Style that remains valid, including when supporting older JDKs:
final class LegacyStyle {
    private final String code;
    private final int retries;

    LegacyStyle(String raw) {
        this(normalize(raw), 3);
    }

    LegacyStyle(String normalized, int retries) {
        this.code = normalized;
        this.retries = retries;
    }

    private static String normalize(String value) {
        String cleaned = java.util.Objects.requireNonNull(value).strip();
        if (cleaned.isEmpty()) {
            throw new IllegalArgumentException("code is empty");
        }
        return cleaned;
    }
}
```

From **Java 25**, the *prologue* section of a constructor may contain statements to compute, validate data, or prepare local variables **before** the `this(...)` invocation:

```java
// Java 25+ — standard, no --enable-preview required
final class ModernStyle {
    private final String code;
    private final int retries;

    ModernStyle(String raw) {
        String cleaned = java.util.Objects.requireNonNull(raw).strip();
        if (cleaned.isEmpty()) {
            throw new IllegalArgumentException("code is empty");
        }
        this(cleaned, 3);
    }

    ModernStyle(String code, int retries) {
        if (retries < 0) {
            throw new IllegalArgumentException("retries is negative");
        }
        this.code = code;
        this.retries = retries;
    }
}
```

This capability reduces the need to create helper functions solely to compute arguments, lets you place validation conditions right near where they are used, and keeps the target constructor responsible for assigning the object's fields.

**Core restriction:** Statements before `this(...)` are not yet permitted to use **the object under initialization** as a completed object. You can use parameters, local variables, constants, and `static` methods; you must not invoke instance methods, read instance state, or pass `this` elsewhere.

## 2. Structure: Prologue → `this(...)` → Epilogue

According to the Java Language Specification (JLS) section **8.8.7**, a constructor body with an explicit invocation is divided into:

```text
Constructor {
    // PROLOGUE: 0 or more statements before the constructor invocation

    this(args...);  // or super(args...), at most one explicit invocation

    // EPILOGUE: 0 or more statements after the invocation
}
```

| Component | Role | Key conditions |
|---|---|---|
| **Prologue** | Validate input, compute intermediate values, assign local variables, may throw exceptions. | Belongs to the *early construction context*; access to the instance being created is restricted. |
| **`this(args...)`** (*alternate constructor invocation*) | Calls another constructor of **the same class** on the exact same object under initialization. | Arguments must be computed from valid data; must not form a circular delegation chain. |
| **`super(args...)`** (*superclass constructor invocation*) | Calls a constructor of the direct superclass. | Cannot invoke both `this(...)` and `super(...)` in the same constructor body. |
| **Epilogue** | Runs after the invoked constructor completes; can use `this` and initialized fields. | Still obeys definite assignment rules and especially restrictions against reassigning `final` fields. |

If a constructor body **has no explicit `this(...)` or `super(...)` invocation**, Java still inserts an implicit `super()` call at the start of the initialization flow (except in the special case of `Object`). In that case, statements written in the constructor body belong to the **epilogue**; they do not execute before the superclass constructor. To perform work before the superclass call, write an **explicit** `super(...)` after the prologue.

### 2.1. Order with Multi-Level Delegation

Consider:

```java
class Trace {
    final int value;

    Trace(String raw) {
        System.out.println("A: prologue");
        int parsed = Integer.parseInt(raw.strip());
        this(parsed);
        System.out.println("A: epilogue, value=" + value);
    }

    Trace(int value) {
        System.out.println("B: prologue");
        if (value < 0) {
            throw new IllegalArgumentException("negative");
        }
        super();
        this.value = value;
        System.out.println("B: epilogue");
    }
}
```

When calling `new Trace("7")`, the output in order is:

```text
A: prologue
B: prologue
B: epilogue
A: epilogue, value=7
```

The initialization flow proceeds through **outer constructor's prologue → delegated constructor's prologue → `super(...)`/superclass initialization and field initializers → target constructor's epilogue → outer constructor's epilogue**. Only the final constructor in the `this(...)` chain transitions to the superclass; instance initializers of the same class are not executed repeatedly for each delegation level.

When a prologue throws an exception before `this(...)`, delegation does not occur; no successfully initialized object is returned. This makes validating input before constructing state much more natural.

## 3. Definite Assignment: When Does the Compiler Know a Variable Has a Value?

**Definite assignment (DA)** is a compile-time control-flow analysis: before reading an uninitialized local variable or a `blank final` field, the compiler must prove that the variable **has been assigned on every path that can reach that read**.

**Definite unassignment (DU)** is the converse analysis: before assigning an uninitialized `final` variable, the compiler must prove that it **has not yet been assigned on any path reaching that assignment**. DA protects against reading uninitialized values; DU protects against assigning a `final` variable more than once.

JLS sections **16** and **16.9** specify how DA/DU flows across the prologue, the `this(...)` argument list, the delegated invocation, and the epilogue. The rules apply to both normal programs on Java 25+ and Java 24 preview (diagnostic details may vary by compiler).

### 3.1. Local Variables in the Prologue Must Be DA Before Being Used as Arguments

Example that compiles on Java 25+:

```java
final class Size {
    final int width;
    final int height;

    Size(String text) {
        int parsed;
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("width is required");
        }
        parsed = Integer.parseInt(text.strip());
        this(parsed, 1);
    }

    Size(int width, int height) {
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("dimensions must be positive");
        }
        this.width = width;
        this.height = height;
    }
}
```

Before `this(parsed, 1)`, if no exception was thrown, execution must have passed through `parsed = ...`. Hence `parsed` is **definitely assigned**. The compiler does not need to know the concrete value of `text`; it only needs every control-flow path reaching the read of `parsed` to have assigned it.

Example that **does not compile**:

```java
// Illustrating a DA error; do not copy into a compiling Size.java file:
Size(String text) {
    int parsed;
    if (text != null) {
        parsed = Integer.parseInt(text);
    }
    this(parsed, 1); // ERROR: parsed might not have been initialized
}
```

When `text == null`, there is still a path reaching `this(parsed, 1)` without assigning `parsed`. It can be fixed by **throwing an exception in the missing-data branch**, or assigning a valid value in an `else` branch, depending on business rules.

### 3.2. Analysis by Branch, Not by Guessing Values

The compiler accepts:

```java
int retries;
if (strict) {
    retries = 1;
} else {
    retries = 3;
}
this(name, retries); // DA: both branches assign retries
```

The compiler rejects the code if `else` is replaced by a separate `if (!strict)` branch where it cannot prove the two conditions are exhaustive, or if one branch fails to assign and still proceeds to the invocation.

A local variable can be declared in the prologue and read again in the epilogue after `this(...)`, because its scope spans the constructor body, provided it satisfies scope and DA rules. However, avoid holding onto local values longer than needed if the normalized data can be read from fields assigned by the target constructor.

## 4. `blank final` Fields and the Special Boundary of `this(...)`

A `blank final field` is a `final` field **without an inline initializer**, for example:

```java
final class Identity {
    final String code; // blank final
}
```

For a class with multiple constructors, the basic rules are:

1. Every `blank final` instance field must be assigned **exactly once** on every object-creation path that completes normally.
2. In a constructor invoking `this(...)`, the `blank final` fields **declared in that same class** must remain **definitely unassigned after the argument list** of `this(...)`. They are treated as **definitely assigned after** the delegated constructor completes.
3. The constructor that actually establishes the base state (at the end of the `this(...)` chain, calling `super(...)`) must ensure all required `blank final` fields are validly assigned before initialization finishes. Once `this(...)` returns, the outer constructor **must not assign** those fields again.
4. These rules apply **statically at compile time**. A program where the author "thinks this branch never runs" is still rejected if the compiler cannot prove DA/DU according to the JLS.

### 4.1. Valid Pattern: One Constructor Owns State Setup

File `ConstructorDelegationDemo.java`, runs on **JDK 25+ without preview**:

```java
import java.util.Objects;

public final class ConstructorDelegationDemo {
    private final String name;
    private final int priority;

    public ConstructorDelegationDemo(String raw) {
        // Prologue: operate on parameters and locals, do not read instance yet.
        String normalized = Objects.requireNonNull(raw, "name").strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("name is empty");
        }
        int defaultPriority = 5;

        // Delegate setting the two blank finals to the target constructor.
        this(normalized, defaultPriority);

        // Epilogue: after this(...) completes, both fields have values.
        System.out.println("Created: " + this.name);
    }

    public ConstructorDelegationDemo(String name, int priority) {
        String cleaned = Objects.requireNonNull(name, "name").strip();
        if (cleaned.isEmpty() || priority < 0 || priority > 10) {
            throw new IllegalArgumentException("Invalid data");
        }
        // This constructor initializes blank finals on every normal path.
        this.name = cleaned;
        this.priority = priority;
    }

    public String summary() {
        return name + " (priority=" + priority + ")";
    }

    public static void main(String[] args) {
        var demo = new ConstructorDelegationDemo("  ingestion  ");
        System.out.println(demo.summary());
    }
}
```

Output:

```text
Created: ingestion
ingestion (priority=5)
```

In the one-argument constructor, `name` and `priority` remain **DU** before `this(normalized, defaultPriority)`. The two-argument constructor assigns both. After `this(...)` returns, both fields are **DA** and can be read in the epilogue. This is the preferred pattern when keeping a *single source of truth* for initialization logic.

### 4.2. Invalid Pattern: Assigning a `blank final` Before `this(...)`

```java
// Intentionally invalid example:
class InvalidAssignment {
    final String id;

    InvalidAssignment(String input) {
        id = input.strip(); // Might be a valid simple assignment in an early context...
        this(input, true);  // ...but INVALID: id is no longer DU before the alternate invocation.
    }

    InvalidAssignment(String input, boolean unused) {
        this.id = input.strip();
    }
}
```

The reason **is not merely "forbidding every field assignment before a constructor call"**. Java 25 permits certain simple assignments to fields of the object in the prologue, notably before `super(...)`. With **`this(...)`**, however, the target constructor performs initialization for **the same class**; JLS §16 requires the class's `blank final` fields to remain **definitely unassigned** at delegation. This pattern fails that requirement.

**Correct fix** by assigning a **local variable** and passing the cleaned value:

```java
InvalidAssignment(String input) {
    String normalized = java.util.Objects.requireNonNull(input).strip();
    this(normalized, true); // id stays DU; the target constructor will assign it.
}
```

### 4.3. Invalid Pattern: Assigning a `blank final` Again After `this(...)`

```java
// Intentionally invalid example:
class AssignedTwice {
    final String id;

    AssignedTwice() {
        this("default");
        this.id = "override"; // ERROR: id is already DA after this(...)
    }

    AssignedTwice(String id) {
        this.id = id;
    }
}
```

This is a **definite unassignment** error: the field was already assigned by the target constructor, so it cannot be assigned again. If a different value is needed, pass it in the **arguments** to `this(...)` or handle it in the target constructor's rules; do not overwrite a `final` field in the epilogue.

### 4.4. DA/DU Table Across Constructor Invocations

| Point in time | Local variables in prologue | `blank final` declared in the class |
|---|---|---|
| Start of constructor | Unassigned if no initializer; can be assigned before reading. | DU. |
| Immediately before `this(...)` arguments | Must be DA if read in the argument list. | Must be **DU after evaluating the argument list** of `this(...)`. |
| After `this(...)` completes normally | Assigned local values remain usable if still in scope. | **DA** because the target constructor took responsibility for initialization. |
| In the epilogue after `this(...)` | Can use DA locals. | Can be **read**; cannot assign the `blank final` again. |
| When using `super(...)` instead of `this(...)` | Local DA rules still apply. | Difference: a `blank final` of the current class **can be assigned in the prologue before `super(...)`**, provided all DA/DU and initializer rules remain valid. |

These rules also interact with instance initializers and field initializers. A `final` field that already has an initializer, or that will be assigned in an instance initializer, cannot be arbitrarily assigned again in the prologue or epilogue. If multiple constructors call `super(...)`, every initialization path must agree with those initializers.

## 5. Key Differences Between `this(...)` and `super(...)` in an Early Construction Context

Do not equate the rule "you can assign a field before `super(...)`" with "you can assign a `blank final` before `this(...)`". The table below clarifies:

| Statement placed before explicit invocation | Before `this(...)` | Before `super(...)` |
|---|---|---|
| Declare and assign locals, compute from parameters | **Allowed**, if scope/DA are valid. | **Allowed**, same conditions. |
| Validate parameters and `throw` | **Allowed**. | **Allowed**. |
| Call `static` methods, use `static` constants | **Allowed**. | **Allowed**. |
| Read instance fields, including `field` without `this.` | **Disallowed** in early construction context. | **Disallowed**. |
| Call instance methods, `this.method()`, `super.method()` | **Disallowed**. | **Disallowed**. |
| Pass `this` to a function, use `this` as an expression | **Disallowed**. | **Disallowed**. |
| Simple assignment to an instance field, e.g., `this.x = value;` | Can be valid for **non-`blank final` fields**; for a `blank final` it violates `this(...)`'s DU condition. | **Can be valid** even for `blank final` in the current class; must not read the field before the call, and must still satisfy DA/DU. |
| `this.x++` or `this.x += 1` | **Disallowed** because it must read the old value first. | **Disallowed** because it must read the old value first. |
| Invoke both `this(...)` and `super(...)` in the same constructor | **Disallowed**; each constructor has at most one explicit invocation. | **Disallowed** similarly. |

### 5.1. Why Does Java Allow Assignment Before `super(...)`?

Some superclasses call overridable methods in their constructors while subclasses need to supply data for those methods. Flexible constructor bodies allow *certain* subclass fields to be assigned before `super(...)`, reducing the risk of an overridden method reading default field values:

```java
class Base {
    Base() {
        onCreated(); // Demo for the mechanism; this design is not recommended.
    }
    void onCreated() {}
}

class Sub extends Base {
    private final String name;

    Sub(String input) {
        String cleaned = java.util.Objects.requireNonNull(input).strip();
        this.name = cleaned; // Simple assignment to a blank final before super().
        super();
    }

    @Override
    void onCreated() {
        System.out.println("name=" + name);
    }
}
```

**In practice**, avoid calling overridable methods from a superclass constructor if you can redesign it: dynamic dispatch during initialization remains risky if the override depends on other fields not yet initialized. This example only illustrates a valid exception to the access restriction before `super(...)` and how it differs from DA/DU when calling `this(...)`.

### 5.2. Easily Confused Forbidden Statements

```java
// Intentionally non-compiling example:
class ForbiddenAccess {
    private int count;

    ForbiddenAccess(String input) {
        count++;                         // INVALID: must read count before incrementing.
        System.out.println(this);        // INVALID: exposes uninitialized instance.
        System.out.println(this.count);  // INVALID: reads instance field.
        String text = toString();        // INVALID: calls instance method.
        this(input.length());
    }

    ForbiddenAccess(int n) {
        this.count = n;
    }
}
```

If you need `count`, compute the value from **parameters/locals** and pass it through `this(n)`; only read fields after the invocation.

## 6. Other Constraints on Constructor Delegation

### 6.1. Do Not Place `this(...)` Inside `if`, `try`, or Loops

`this(...)` is a **special constructor invocation**, not an ordinary method call that can be placed anywhere:

```java
// INVALID, illegal syntax:
Choice(boolean active) {
    if (active) {
        this(1);
    } else {
        this(0);
    }
}
```

Instead, compute a local variable and delegate **exactly once at the top level of the constructor**:

```java
Choice(boolean active) {
    int code = active ? 1 : 0;
    this(code);
}
```

Similarly, constructors must not call themselves recursively, directly or indirectly:

```java
// INVALID: recursive constructor invocation.
class Cycle {
    Cycle() { this(1); }
    Cycle(int n) { this(); }
}
```

Java detects the invocation cycle and rejects it at compile time. A valid delegation chain must reach a constructor that actually invokes the superclass (explicitly or implicitly).

### 6.2. Do Not Rely on Side Effects in the Prologue to Hold Object State

The prologue can create local values, update external data, or throw exceptions. To keep programs testable and safe:

- Prefer **pure functions** to normalize input, then pass the values to the target constructor.
- Avoid executing code that exposes a reference to the incomplete object or mutates global state that cannot be rolled back if construction fails.
- Have the target constructor re-verify invariants that **every overload** must obey, especially when an overload is public and can be called directly.
- Do not interpret Java DA/DU as proof that an object is "ready" to interact with threads or external systems; it is solely a **compile-time variable-assignment check**, whereas state integrity and thread-safety require separate design.

## 7. Records with Non-Canonical Constructors: A Valid `this(...)` Application

For `record` types, Java 25+ also allows statements before `this(...)` in a **non-canonical constructor**. A non-canonical record constructor must still delegate to the canonical constructor (directly or through a valid chain) and must not manually assign component fields again.

```java
// File PortRange.java, Java 25+
public record PortRange(int start, int end) {
    // Compact canonical constructor: validate shared invariants.
    public PortRange {
        if (start < 0 || end > 65535 || start > end) {
            throw new IllegalArgumentException("Invalid port range");
        }
    }

    // Non-canonical constructor accepting string "start:end".
    public PortRange(String text) {
        String[] parts = java.util.Objects.requireNonNull(text).split(":", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException("Expected start:end");
        }

        int parsedStart = Integer.parseInt(parts[0].strip());
        int parsedEnd = Integer.parseInt(parts[1].strip());
        this(parsedStart, parsedEnd);
    }

    public static void main(String[] args) {
        System.out.println(new PortRange("8080:8090"));
    }
}
```

Output:

```text
PortRange[start=8080, end=8090]
```

Valid flow: compute arguments in the `String` constructor's prologue → call `this(parsedStart, parsedEnd)` → canonical constructor validates and initializes component fields. Writing `this.start = parsedStart;` or `this.end = parsedEnd;` in a non-canonical constructor violates record initialization rules. On Java 21, or on Java 24 if avoiding preview dependencies, you can still write `this(parseStart(text), parseEnd(text));` at the start of the constructor using `static` helpers.

## 8. Testing, Compiling, and Upgrading by Version

### 8.1. Java 25 and Later: Use the Standardized Syntax

For the `ConstructorDelegationDemo.java` file from section 4.1:

```bash
java --version
javac --version
javac --release 25 ConstructorDelegationDemo.java
java ConstructorDelegationDemo
```

If a project uses JDK 27 with a Java 27 baseline, `--release 25` can be replaced with `--release 27`. When publishing a library supporting multiple versions, set `--release` to the **lowest supported Java level**; this feature does not compile with `--release 21`.

Because JEP 513 is standard in JDK 25, **do not add `--enable-preview` merely to allow statements before `this(...)`**. If the project uses a **different** preview feature on JDK 25/26/27, enable the appropriate flag for that preview feature on that exact JDK version.

### 8.2. Java 24: Test Path Only for Code Still Using Third Preview

When comparing systems that still depend on Java 24, use **JDK 24 itself**:

```bash
javac --enable-preview --release 24 -Xlint:preview ConstructorDelegationDemo.java
java --enable-preview ConstructorDelegationDemo
```

`-Xlint:preview` helps locate preview dependencies; it **does not replace** `--enable-preview`. Java 24 is a non-LTS release past its regular update cycle; this section is for migration, not a recommendation to deploy new systems depending on Java 24 preview.

Do not use JDK 25+ `javac` with `--enable-preview --release 24` to "re-enable" JDK 24 preview. A class file compiled with preview has version constraints; **recompile the source on the new JDK**, drop the preview flag if only Flexible Constructor Bodies is used, and run tests on the target runtime.

### 8.3. Recommended Test Checklist

| Test | What to verify |
|---|---|
| **Valid input** | Every overload reaches the proper target constructor; normalized fields have identical values. |
| **`null`, empty, malformed input** | Validation runs before setting state; expected exception type and message are thrown. |
| **DA paths** | Locals are assigned on every branch reaching `this(...)` arguments; code never reads uninitialized values. |
| **DU paths** | `blank final` is not assigned before `this(...)` and not reassigned after the call; every complete creation path leaves valid fields. |
| **Long overload chains** | No `this(...)` cycles, no duplicated side effects, initializers do not run multiple times. |
| **Inheritance and `super(...)`** | Superclass and subclass initialization sequence is guaranteed; avoid relying on overridable methods in constructors when avoidable. |
| **Non-canonical record constructors** | Every path calls the canonical constructor; component invariants are consistently enforced. |
| **Build against baseline** | `javac --release N` and actual runtime N are compatible; Java 24 preview migrated to standard Java 25+ syntax/APIs. |

There is no need to run dedicated benchmarks simply because `this(...)` moved down by a few statements: the primary goal is **clarity, correctness, and object invariants**, with no promised JVM speedup. Other Java 24 areas such as Stream Gatherers, the Class-File API, virtual threads, AOT, and post-quantum cryptography require separate testing by API/runtime and security policy.

## 9. Common Error Diagnosis Table

| Symptom | Typical cause | Resolution |
|---|---|---|
| Compiler reports `constructor call must be the first statement` or similar | Using an older language level or Java 24 preview is not enabled. | Use JDK 25+ and matching `--release`; if testing Java 24, enable `--enable-preview --release 24` on the matching compiler. |
| `variable ... might not have been initialized` | Local in prologue is not DA before being used as an argument to `this(...)`. | Assign on all branches or throw an exception on branches that cannot continue. |
| `variable ... might already have been assigned` / DU error | `blank final` was assigned before `this(...)`, or reassigned in the epilogue after `this(...)`. | Put data in a local and pass it to the target constructor; assign a `final` field in only one place. |
| `cannot reference this before supertype constructor has been called` | Reading a field, calling an instance method, passing `this`, or reading before initialization completes. | Use only parameters/locals/`static` in the early construction context; read the instance after the call. |
| `recursive constructor invocation` | `this(...)` chain loops back to itself. | Design a target constructor ending in `super(...)`/implicit `super()`. |
| `call to this must be ...` inside an `if` branch | `this(...)` was placed inside a disallowed control-flow structure. | Compute the decision in the prologue, then invoke `this(...)` once at constructor body level. |
| No matching superclass constructor | Final constructor in the delegation chain needs `super()`, but the superclass has no no-arg constructor. | In the target constructor, call a matching `super(args...)`. |
| Record fails when manually assigning components | Non-canonical constructor must delegate to the canonical constructor via `this(...)`. | Move checks and parsing into the prologue and call `this(parsed...)` so the record initializes components. |
| Compiles on JDK 25+ but fails on older runtime | Bytecode/target release or syntax is incompatible with the lower JDK. | Choose a clear baseline, and build and test on the exact supported runtime. |

## 10. Practice with Small Problems

**Exercise 1 — Code reading:** For `ConstructorDelegationDemo`, list the execution order of the prologue, the two-parameter constructor, and the epilogue; explain why `this.name` can be read after `this(...)` but not before it.

**Exercise 2 — Finding a DA error:** In `Size(String text)`, remove the `throw` statement and only assign `parsed` when `text != null`. Explain why the compiler cannot prove `parsed` is assigned before `this(parsed, 1)`, even if you "know" the runtime input is non-null.

**Exercise 3 — Finding a DU error:** Given a `blank final int port`, write two constructors `Port()` and `Port(int)`, where `Port()` calls `this(8080)`. Try assigning `port = 443` before and after the invocation in `Port()`, and explain why both are invalid under delegation rules.

**Exercise 4 — Converting to older style:** Replace the prologue statements before `this(...)` with a `static` helper call placed directly inside the arguments of `this(validate(raw), defaultValue)`. Verify the code compiles on an earlier Java baseline, then compare pros and cons for readability and validation reuse.

**Exercise 5 — Records:** Use `PortRange("100:200")`, `PortRange("70000:80000")`, and `PortRange("5")` to trace paths through the prologue and canonical constructor. Distinguish exceptions caused by formatting errors from exceptions caused by component invariants.

## 11. Practical Application Through JDK 27

**Prefer one single place owning `final` field assignment.** With multiple overloads, the constructor receiving normalized data should check shared invariants and set the fields; the remaining constructors only prepare arguments and call `this(...)`. If you need to validate data *before the superclass begins initializing*, a prologue before `super(...)` supports that, though field assignment carries its own restrictions and you should avoid designing superclass constructors that invoke overridable code.

For code still running Java 24, note that it is the **Third Preview** and migrate to standard JEP 513 in Java 25+. Avoid keeping preview flags once all features in use are standardized; at the same time, do not blindly remove flags if the project still uses **other** preview features. Ensure `java`, `javac`, and `--release` reflect the exact JDK version on which the application is supported.

## 12. Official Documentation

1. [OpenJDK — JEP 492: Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492) — status in JDK 24.
2. [OpenJDK — JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513) — standard feature from JDK 25.
3. [Oracle Java SE 25 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html) — prologue/epilogue, early construction context, `super(...)` and record examples.
4. [Java Language Specification, Java SE 25 — §8.8.7 Constructor Body and §8.8.7.1 Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7) — syntax, `this(...)`, `super(...)`, and early context restrictions.
5. [Java Language Specification, Java SE 25 — §16.9 Definite Assignment, Constructors, and Instance Initializers](https://docs.oracle.com/javase/specs/jls/se25/html/jls-16.html#jls-16.9) — DA/DU rules for blank finals and alternate constructor invocations.
6. [Java Language Specification, Java SE 27 — §8.8.7 Constructor Body](https://download.java.net/java/early_access/jdk27/docs/specs/jls/se27/html/jls-8.html#jls-8.8.7) — current semantics reference.
7. [Oracle Java SE 27 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html) — current Java release documentation.
8. [Oracle Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — confirms JEP 513 became permanent after previews JEP 447/482/492.
9. [Oracle JDK 25 — `javac` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release` and `--enable-preview` usage when building.

> **Scope note:** This lesson describes the current official Java rules. *Intentionally invalid* examples are for error analysis and must not be combined with valid examples to compile. In actual deployment, verify with the compiler and runtime matching your project's baseline; overall technical review is handled in a separate QA step.
