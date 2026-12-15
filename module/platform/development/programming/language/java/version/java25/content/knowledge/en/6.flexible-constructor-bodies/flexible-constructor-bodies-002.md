# Structure Before and After Calling super or this in a Constructor

## 1. Objectives and Java 25 Context

In the **JAVA_VERSION_JAVA25** module, learners explore Java 25 features that remain useful in modern development, such as compact source files, module import declarations, flexible constructor bodies, `ScopedValue`, the Key Derivation Function API, AOT cache, and JFR. This lesson dives into **Flexible Constructor Bodies**: how to organize statements **before** and **after** a `super(...)` or `this(...)` constructor invocation for clearer, safer object initialization.

**Version scope:** JEP 513 — *Flexible Constructor Bodies* is an **official (final)** feature in Java 25 and does not require `--enable-preview`. The content uses Java 25 syntax, terminology, and rules; earlier preview releases are of historical interest only and should not be used as the basis for new code.

After this lesson, you should be able to:

- Distinguish the **prologue**, **constructor invocation**, and **epilogue** in a constructor.
- Understand the different meanings of `super(...)` and `this(...)`, including when no explicit invocation is written.
- Identify precisely which statements are permitted in an **early construction context**.
- Understand the execution order of superclass constructors, field initializers, instance initializers, and subclass post-processing.
- Apply parameter validation before calling the superclass, data normalization, and handling cases where a superclass calls an overridable method.
- Avoid the misconception that all uses of `this` are prohibited: Java 25 **allows certain direct assignments to fields of the class currently being constructed**, while disallowing reads of the object under construction.

## 2. Three-Part Structure According to the Specification

According to the **Java Language Specification (JLS) Java SE 25, Section 8.8.7**, a constructor body can take the form:

```text
{
    [BlockStatements]          // Prologue: may be empty
    super(...) or this(...);   // Constructor invocation: at most one
    [BlockStatements]          // Epilogue: may be empty
}
```

Or without an explicit constructor invocation:

```text
{
    [BlockStatements]          // Entire body is the epilogue
}
```

**Terminology:**

| Part | Position | Purpose | Key Constraints |
|---|---|---|---|
| **Prologue** | Before an explicit `super(...)` or `this(...)` call | Validate inputs, normalize arguments, compute local data, perform eligible field assignments before delegation | Belongs to the **early construction context**; cannot read or use the incompletely initialized object |
| **Constructor invocation** | The `super(...)` or `this(...)` call itself | Invoke a superclass constructor or another constructor in the same class | Only **one** direct call at body level; cannot be placed in `if`/`try`/loops |
| **Epilogue** | After the explicit call, or the entire body if none is written | Finalize state, check postconditions, perform work requiring instance access | Instance access is permitted under normal Java constraints |

The **argument expressions** of `super(...)`/`this(...)` are also part of the early construction context, not just the lines preceding them.

Within a given constructor, you cannot call both `super(...)` and `this(...)` on two separate lines. A `this(...)` statement delegates to another constructor of the same class; the final constructor in the chain calls `super(...)`, either explicitly or implicitly.

### Basic Example

```java
class BaseTask {
    BaseTask(String id) {
        System.out.println("BaseTask: " + id);
    }
}

class ScheduledTask extends BaseTask {
    private final String id;

    ScheduledTask(String rawId) {
        // 1. Prologue: superclass constructor has not been called yet.
        String normalized = java.util.Objects.requireNonNull(rawId).strip();
        if (normalized.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }
        this.id = normalized;  // Direct field assignment permitted in Java 25.

        // 2. Superclass constructor invocation.
        super(normalized);

        // 3. Epilogue: now reading fields and calling instance methods are allowed.
        System.out.println("ScheduledTask: " + id);
    }

    String id() {
        return id;
    }
}
```

When running `new ScheduledTask("  A-17  ")`, the output order is:

```text
BaseTask: A-17
ScheduledTask: A-17
```

If `rawId` is `null` or consists only of whitespace, an exception is thrown **before `BaseTask`'s constructor runs**. There is no need to cram all the logic into a static helper just to pass it as an argument to `super(...)`, as required by workarounds for the old restriction.

## 3. Why Is It Called an Early Construction Context?

The **early construction context** consists of the **prologue** and the **expressions inside the constructor invocation** of the current class. While this region executes, the object has been allocated and its fields have received default values, but the constructor and instance initializer chain has not yet finished.

Before Java 25, ordinary statements had to appear after `super(...)`/`this(...)`. In Java 25, you can execute statements that are *safe for a partially built object* before that call. However, the compiler still blocks operations that read state or invoke methods on the specific instance being initialized.

```mermaid
flowchart TD
    A["Constructor invoked"] --> B["PROLOGUE (early context)<br/>validate, local compute, allowed field assignment"]
    B --> C["Evaluate arguments of super(...) / this(...)<br/>(still early context)"]
    C --> D["Delegate to target constructor"]
    D --> E["Target constructor completes"]
    E --> F["EPILOGUE<br/>read fields, call instance methods, finalize"]
```

The key point is not that "before `super` the object does not exist," but that **the object has not completed initialization**. Therefore:

- You can use **constructor parameters**, local variables, constants, or appropriate static methods.
- You can call methods on **another already-existing object**, such as `rawId.strip()`, provided it does not indirectly rely on `this` of the class being initialized.
- You cannot read an instance field of the current object, even if that field was assigned earlier in the prologue.
- You cannot call an instance method of the current object or pass `this` out.
- Important exception: a **simple assignment `=` to an eligible instance field of the current class**, which writes rather than reads the field.

## 4. What Can the Prologue Do?

The following table categorizes typical operations in Java 25:

| Statement before `super(...)` or `this(...)` | Valid? | Reason |
|---|---|---|
| `String clean = input.strip();` | **Yes** | Operates on parameter `input`, does not use the current instance |
| `if (clean.isEmpty()) throw new IllegalArgumentException();` | **Yes** | Validation and fail-fast |
| `int n = Math.addExact(a, b);` | **Yes** | Calls static method, manipulates local variables |
| `System.out.println("creating");` | **Syntactically yes** | Does not need current instance; however, avoid unnecessary side effects |
| `this.code = clean;` on a field of the current class without an initializer | **Yes** | Simple assignment allowed by the specification |
| `code = clean;` on a similar field | **Yes** | Also a simple assignment to a field of the current class |
| `String old = this.code;` | **No** | Reads the current instance |
| `this.code++;` | **No** | Increment both reads and writes |
| `this.code = this.code + clean;` | **No** | Right-hand side reads the current instance |
| `this.validate();` or `validate();` if it is an instance method | **No** | Calls a method on the current instance |
| `super.someMethod();` | **No** | References superclass instance member before invocation |
| `this.code = clean;` if the field already has an initializer at declaration | **No** | Java 25 prohibits early assignment to a field with an initializer |
| `new NonStaticInner()` of the current class | **No** | Needs the enclosing instance under construction |
| `return;` in the prologue | **No** | Cannot skip the constructor invocation |
| `throw new IllegalArgumentException();` | **Yes** | Allowed to terminate abnormally before the constructor invocation |

One exception to remember: the keyword "`this`" appearing in `this.code = clean` **does not mean you are allowed to read or pass the `this` object elsewhere**. The special rule applies solely to valid field initialization; it does not apply to arbitrary `this` expressions.

### Example: Complex Yet Explicit Preprocessing

```java
class HttpEndpoint {
    HttpEndpoint(java.net.URI uri) {
        System.out.println("Ready for " + uri);
    }
}

class SecureEndpoint extends HttpEndpoint {
    private final String host;

    SecureEndpoint(String rawUrl) {
        var uri = java.net.URI.create(
                java.util.Objects.requireNonNull(rawUrl).strip());

        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("HTTPS is required");
        }

        String hostValue = uri.getHost();
        if (hostValue == null || hostValue.isBlank()) {
            throw new IllegalArgumentException("Host is required");
        }

        this.host = hostValue.toLowerCase(java.util.Locale.ROOT);
        super(uri);
        System.out.println("Host: " + host);
    }
}
```

When an application needs to validate a URI or arguments before building the parent, the prologue is the right place. The example above checks only scheme and host to illustrate constructors; it is **not** a complete SSRF, URL allowlist, DNS, or TLS validator.

## 5. Execution Order When Calling `super(...)`

Initialization order is defined by **JLS Java SE 25, Section 12.5 — Creation of New Class Instances**. For a subclass whose constructor explicitly calls `super(...)`:

1. The JVM allocates the object; **all instance fields** across the inheritance hierarchy receive their default values (`0`, `false`, `null`, etc.).
2. The subclass constructor parameters are assigned their argument values.
3. **The subclass constructor's prologue** runs.
4. The `super(...)` arguments are evaluated, and then the superclass constructor runs; if the superclass also has a prologue or constructor delegation, it proceeds according to the same rules.
5. When `super(...)` completes normally, **the subclass's field initializers and instance initializer blocks** run in source appearance order.
6. **The subclass constructor's epilogue** runs.

```mermaid
sequenceDiagram
    participant Caller
    participant Child as Subclass constructor
    participant Parent as Superclass constructor
    Caller->>Child: new Child(args)
    Note over Child: 1. prologue, validate, local calculations
    Child->>Parent: 2. super(args)
    Note over Parent: 3. parent constructor / parent initialization
    Parent-->>Child: normal return
    Note over Child: 4. Child's field / instance initializers
    Note over Child: 5. Child's epilogue
    Child-->>Caller: completed object
```

### Program to Clearly Observe the Order

File `ConstructorOrder.java`:

```java
class Parent {
    Parent(String name) {
        System.out.println("2 - parent constructor: " + name);
    }
}

class Child extends Parent {
    private final String name;
    private int count = initCount();

    private static int initCount() {
        System.out.println("3 - child field initializer");
        return 5;
    }

    Child(String input) {
        String normalized = input.strip();
        System.out.println("1 - child prologue");
        this.name = normalized;
        super(normalized);
        System.out.println("4 - child epilogue: " + name + ", " + count);
    }
}

public class ConstructorOrder {
    public static void main(String[] args) {
        new Child(" alpha ");
    }
}
```

Expected output:

```text
1 - child prologue
2 - parent constructor: alpha
3 - child field initializer
4 - child epilogue: alpha, 5
```

For the `name` field, there is no initializer at declaration; the prologue assigns it once, and the epilogue is allowed to read it. The `count` field has an initializer, so it **cannot** be early-assigned in the prologue.

### If the Constructor Writes Neither `super()` Nor `this()`

```java
class Plain {
    int number = 10;

    Plain() {
        System.out.println(number);
    }
}
```

According to the JLS, Java **implicitly inserts `super()` before all constructor statements** (except for the special case of `Object`). Thus, the entire explicit body in this example is treated as the **epilogue**, **not a prologue**. If you want to validate before the superclass constructor runs, you must write an explicit invocation at the appropriate place.

## 6. Effect of Assigning Fields Before `super()`

A prominent use case for JEP 513 is when a superclass constructor calls an **overridable method**. Java uses **dynamic dispatch** even inside constructors; a subclass's overridden method can be invoked while the subclass's fields still hold default values.

### Old Behavior: Superclass Sees Unready State

```java
class BaseView {
    BaseView() {
        render(); // Risky design: calling an overridable method from a constructor.
    }

    void render() { }
}

class OldView extends BaseView {
    private final String label;

    OldView(String label) {
        super();
        this.label = label;
    }

    @Override
    void render() {
        System.out.println("Old: " + label);
    }
}
```

`new OldView("Ready")` can print `Old: null`: the superclass calls `render()` before the subclass's epilogue assigns `label`.

### Java 25: Valid Field Assignment in the Prologue

```java
class NewView extends BaseView {
    private final String label;

    NewView(String input) {
        String normalized = java.util.Objects.requireNonNull(input).strip();
        if (normalized.isBlank()) {
            throw new IllegalArgumentException("label is blank");
        }

        this.label = normalized; // Field of the current class, no initializer.
        super();
    }

    @Override
    void render() {
        System.out.println("New: " + label);
    }
}
```

`new NewView("Ready")` prints `New: Ready` when `BaseView()` invokes the overridden method.

**Architectural warning:** calling an overridable method in a superclass constructor **remains a risky design pattern** because the method might access **other subclass fields** that have not yet been assigned or had their initializers run. JEP 513 improves compatibility with certain existing libraries/frameworks; it **does not** turn calling overridable methods from constructors into a best practice. When you control the superclass design, prefer avoiding overridable method calls before the object is complete.

### Field with an Initializer at Declaration: An Easily Forgotten Limit

```java
class Invalid extends BaseView {
    private String label = "fallback";

    Invalid(String input) {
        // DOES NOT compile on Java 25:
        this.label = input;
        super();
    }
}
```

`label` already has the initializer `= "fallback"`; the JLS blocks early assignment to prevent the field initializer after `super()` from overwriting the state. To assign before `super()` in this situation, consider **removing the declaration initializer and initializing in a single place**, while auditing all constructors and initialization paths.

## 7. `this(...)`: Prologue, Delegating Constructor, and Epilogue

`this(...)` **does not directly invoke the superclass at the call site**; instead, it delegates to another constructor **in the same class**. Java 25 also allows writing a prologue before that invocation.

```java
final class UserAccount {
    private final String name;
    private final int quota;

    UserAccount(String name) {
        // Prologue of the single-parameter constructor.
        String normalized = java.util.Objects.requireNonNull(name).strip();
        if (normalized.isBlank()) {
            throw new IllegalArgumentException("name is blank");
        }

        // Constructor invocation to another constructor in the same class.
        this(normalized, 100);

        // Epilogue after the target constructor completes.
        System.out.println("Created account: " + this.name);
    }

    UserAccount(String name, int quota) {
        // Target constructor without explicit invocation: implicit super().
        if (quota <= 0) {
            throw new IllegalArgumentException("quota must be positive");
        }
        this.name = name;
        this.quota = quota;
    }

    String name() { return name; }
    int quota() { return quota; }
}
```

**Order analysis:**

1. The prologue of `UserAccount(String)` normalizes and validates the input.
2. `this(normalized, 100)` evaluates the arguments and then runs the entire `UserAccount(String, int)` constructor.
3. The target constructor runs its implicit `super()` before the statements in its body, initializing `name` and `quota`.
4. When the target constructor returns, the epilogue of the original constructor runs and can read `this.name`.

`super()` is not executed a second time just because the outer constructor has an epilogue. A constructor chain initializes the class's fields and initializers once according to standard semantics, rather than repeating them whenever returning from `this(...)`.

### Conditions for Constructor Chaining

- A constructor must not **invoke itself**, directly or indirectly through `this(...)` calls (compile-time error).
- Place the constructor invocation at body level, **not** inside `if`, `try`, or a lambda.
- The prologue of `this(...)` is also in an early construction context: stick primarily to local variables and argument checks. Do not write code that depends on an incompletely formed `this` state.
- For blank `final` fields, assignment paths must satisfy **definite assignment** and must not cause duplicate assignments across the constructor chain. It is best to centralize mandatory field assignments in the target constructor rather than reassigning in delegating constructors.

## 8. What Is Allowed in the Epilogue?

After `super(...)` or `this(...)` completes, the epilogue can:

- Read `this.field` and valid inherited fields.
- Call instance methods (weighing side effects and constructor safety).
- Assign unassigned fields within `final`/definite assignment rules.
- Check postconditions or prepare final state.
- Log, create helper objects, or set up resources with clear lifecycles.
- Use `return;` to exit the constructor early **in the epilogue**, provided it does not violate initialization rules; never use `return <expression>;`.

Example:

```java
class ResourceSettings {
    private final int timeoutMillis;

    ResourceSettings(int timeoutMillis) {
        super();
        this.timeoutMillis = timeoutMillis;

        if (timeoutMillis == 0) {
            return; // Valid in epilogue (the object is still initialized).
        }
        System.out.println("Timeout: " + this.timeoutMillis);
    }
}
```

Do not use `return;` in the prologue to skip `super(...)`. If input is invalid, choose **`throw`**; construction fails, and the caller does not receive a completed instance.

## 9. Compile-Error Examples in the Prologue

The following examples are **intentionally wrong** to help learners pinpoint JLS boundaries. They must not be placed together into production code.

### 9.1. Reading a Field or Calling an Instance Method Before `super()`

```java
class InvalidRead {
    private int total;

    InvalidRead(int value) {
        this.total = value;       // Simple assignment to field without initializer: valid.
        int x = this.total;       // Error: reading field of current instance.
        this.printTotal();        // Error: calling instance method.
        super();
    }

    void printTotal() {
        System.out.println(total);
    }
}
```

Note: **even after assigning `total` on the preceding line**, reading it back before `super()` is still prohibited.

### 9.2. Operators That Both Read and Write

```java
class InvalidCompound {
    int attempts;

    InvalidCompound() {
        attempts++;         // Error: needs to read the old value.
        // attempts += 1;    // Also an error because it needs to read the old value.
        super();
    }
}
```

Only simple assignment `attempts = 1;` is permitted if the field has no initializer.

### 9.3. Accessing Superclass Members

```java
class Root {
    protected int id;
}

class InvalidSuper extends Root {
    InvalidSuper() {
        // int old = super.id;  // Error: reading superclass instance field.
        // int old2 = id;       // Error: reading inherited field.
        // super.toString();    // Error: calling instance method.
        super();                // Valid invocation.
    }
}
```

### 9.4. Placing `super()` Inside `if`

```java
class InvalidBranch {
    InvalidBranch(boolean enabled) {
        if (enabled) {
            // super(); // Syntactically invalid placement of constructor invocation.
        }
        super(); // Must be placed directly at constructor body level.
    }
}
```

You cannot select between two superclass constructors by putting `super(...)` in two `if` branches. Instead, compute the argument in the prologue and call `super(value)` **once**.

### 9.5. Using `return` in the Prologue

```java
class InvalidReturn {
    InvalidReturn(boolean skip) {
        if (skip) {
            return; // Error: cannot bypass the constructor invocation.
        }
        super();
    }
}
```

In Java 25, `return;` is **not unconditionally banned in every constructor**: it is prohibited only if it appears in the prologue; in the epilogue it still follows the rule for valueless `return`.

## 10. Validation and Side Effects

A practical benefit is **validating input before running the superclass constructor**. Consider a superclass with a side effect:

```java
class RegisteredCommand {
    private static int registrations;

    RegisteredCommand(String code) {
        registrations++;
        System.out.println("Registered " + code);
    }

    static int registrations() {
        return registrations;
    }
}

class ValidatedCommand extends RegisteredCommand {
    ValidatedCommand(String rawCode) {
        String code = java.util.Objects.requireNonNull(rawCode).strip();

        if (code.length() < 3) {
            throw new IllegalArgumentException("code too short");
        }

        super(code);
    }
}
```

With `new ValidatedCommand(" x ")`, an exception is thrown **before `RegisteredCommand(String)` is called**, so `registrations` is not incremented by that failed creation.

However, **the prologue must not accidentally produce side effects either**: such as writing to a database, emitting messages, acquiring locks, or registering resources before constructor delegation succeeds. If `super(...)` subsequently throws an exception, side effects that already occurred do not automatically roll back. Keep the prologue focused on validation, input normalization, and safe state assignment; handle transaction/resource lifecycles at a more appropriate layer.

## 11. Record Constructors and Prologues Before `this(...)`

Java records have their own constructor rules:

- A record's **canonical constructor** cannot call `super(...)`/`this(...)` the way regular classes do.
- A **non-canonical constructor** must delegate to another constructor of the same record via `this(...)`; Java 25 allows a **prologue** before that call.
- Do not confuse a **compact canonical record constructor** (`record R(...) { R { ... } }`) with a **compact source file** or with the prologue mechanism inside a constructor that calls `this(...)`.

Example running on Java 25:

```java
record Range(int start, int end) {
    Range(int end) {
        if (end < 0) {
            throw new IllegalArgumentException("end must be nonnegative");
        }
        this(0, end);
    }

    Range {
        if (start > end) {
            throw new IllegalArgumentException("start exceeds end");
        }
    }
}
```

Here:

- `Range(int end)` has a prologue validating `end`, followed by `this(0, end)`.
- `Range { ... }` is a **compact canonical constructor** of the record, checking record integrity under its own rules. In this example, record components are assigned by the canonical constructor according to record semantics.
- Do not attempt to write `super()` inside a record canonical constructor.

## 12. Diagnostics by Compiler and Java Version

All valid code in this lesson uses Java 25 and can be placed standalone into a `.java` file matching the `public` class name if one exists. With build tools:

```bash
java -version
javac -version

# Verify Java 25 source/target.
javac --release 25 ConstructorOrder.java
java ConstructorOrder
```

`--release 25` pins the language/API target. JEP 513 is **final in Java 25**, so `--enable-preview` is not needed.

With Gradle:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 25
}
```

With Maven:

```xml
<properties>
  <maven.compiler.release>25</maven.compiler.release>
</properties>
```

These settings **do not guarantee the production environment is running JDK 25**; check the runtime/container image separately upon deployment.

**Compatibility note:** source code with a prologue before `super(...)`/`this(...)` will not compile as a **final** feature when targeting a Java version below 25. Do not lower `--release` in CI and expect this syntax to keep working. In multi-module projects, verify the actual Java toolchain used by the IDE, compiler, annotation processors, and test runner to avoid build mismatches.

## 13. Designing Maintainable Superclasses and Subclasses

Flexible constructor bodies solve certain technical problems, yet the design still needs to be clear:

1. **Prioritize invariants:** validate data constraints before calling `super(...)` when the parent must receive valid data.
2. **Avoid calling overridable methods from superclass constructors:** pre-initializing a blank field only mitigates one group of risks and does not guarantee all subclass state is ready.
3. **Minimize side effects in constructors:** a failure in `super(...)` or a field initializer can leave external resources uncleaned.
4. **Do not duplicate initialization:** if a blank `final` is assigned in the prologue, do not reassign it in the epilogue, an initializer, or the constructor delegation chain.
5. **Purposeful constructor chaining:** group checks and field initialization into an appropriate constructor; use `this(...)` to reuse logic when it is a clean fit, without creating hard-to-follow delegation chains.
6. **Use static factories when needed:** if validation, resource creation, or subtype selection is too complex, a static factory method can be easier to test and express errors more clearly than a long constructor.
7. **Do not change code just for the new feature:** if an existing constructor is simple, there is no need for a prologue just to adopt Java 25; readability comes first.

### Review Red Flags When Refactoring

| Sign | Risk | Review Action |
|---|---|---|
| Prologue calls network APIs, DB, or emits events | Side effects even if the constructor ultimately fails | Move to an appropriate service/factory/transaction |
| Prologue reads the current instance | Compile error and/or misunderstood lifecycle | Move to the epilogue, use locals |
| Field has an initializer yet is assigned before `super` | Java 25 compile error | Remove the initializer or move the assignment |
| Superclass calls an overridable method | Subclass state observed insufficiently initialized | Avoid virtual calls or audit every field used |
| Multiple overloads call `this(...)` across each other | Constructor cycle and difficult `final` management | Simplify the chain, test all initialization paths |
| Only testing the success path | Missing validation/fail-fast coverage | Test null, blank, boundary values, and parent failures |

## 14. Comprehensive Practice and Check Questions

### Exercise 1 — Identifying the Three Parts

In `ScheduledTask` from Section 2, mark which statements are the **prologue**, which is the **constructor invocation**, and which are the **epilogue**. If you add `System.out.println(id)` right before `super(normalized)`, will it compile? Explain why.

**Expected answer:** no, because that is **reading an instance field** in an early construction context.

### Exercise 2 — Verifying Order via Output

Run `ConstructorOrder` from Section 5; compare against the four expected output lines. Then add an instance initializer block in `Child` and note its position relative to the field initializer of the same class in source order.

### Exercise 3 — Creating Intentional Errors

Create separate copies of the code to test:

- Reading `this.total` in the prologue.
- Calling `this.printTotal()` in the prologue.
- Using `total++` in the prologue.
- Assigning to a field `count = 0` that already has a declaration initializer.
- Using `return;` before `super()`.
- Placing `super()` inside an `if`.

Explain the corresponding JLS rule rather than merely copying the compiler's error message.

### Exercise 4 — Fail-Fast Before the Superclass

Replace `ValidatedCommand` with a version that does not validate before `super()`, and observe the effect on the `registrations` counter when given invalid input. Then restore the validation prologue. Comment on why the placement of input validation changes the superclass's side effects.

### Exercise 5 — Moving Logic Across `this(...)`

Design a `RetryPolicy` class with two constructors:

- `RetryPolicy(int maxAttempts)`: in the prologue check `maxAttempts > 0` and then call `this(maxAttempts, 100L)`.
- `RetryPolicy(int maxAttempts, long backoffMillis)`: validate both conditions and assign to blank `final` fields.

Explain why statements after `this(...)` belong to the epilogue and when fields can be read.

### Completion Criteria

| Requirement | Expected Outcome |
|---|---|
| Use Java 25 JDK | Compiles valid code without preview |
| Constructor structure | Can identify prologue/invocation/epilogue |
| Early context | Distinguishes valid field assignment from invalid reads/instance method calls |
| Initialization order | Predicts order of parent constructor, child initializers, and epilogue |
| `this(...)` chaining | No recursion; no duplicate `final` assignments |
| Error handling | Validates and throws exception before superclass runs when needed |
| Design review | Distinguishes language feature from best practice of avoiding overridable method calls from constructors |

## 15. Retention Checklist

- [ ] Compiling with **Java 25 or higher**, where JEP 513 is final; `--enable-preview` is not required.
- [ ] The prologue sits before an **explicit** invocation; if there is no invocation, Java inserts an implicit `super()` before the body, making the body the epilogue.
- [ ] The arguments of `super(...)` and `this(...)` are also inside the early construction context.
- [ ] Each constructor has at most one explicit constructor invocation at body level; do not hide invocations inside conditional branches.
- [ ] The prologue performs only safe work: validating parameters, local calculations, static helpers, and allowed simple field assignments.
- [ ] Do not read fields, increment/decrement fields, call instance methods, or pass current `this` out before the constructor invocation.
- [ ] Early assignment applies only to fields of the current class under construction that have no initializer; do not early-assign inherited fields or fields with initializers.
- [ ] Do not use `return;` in the prologue; `throw` can be used to fail fast.
- [ ] When calling `super(...)`: child prologue → parent constructor → child field/instance initializers → child epilogue.
- [ ] When calling `this(...)`: outer prologue → target constructor → outer epilogue; field initialization does not rerun.
- [ ] Do not assign blank `final` fields multiple times across a constructor chain.
- [ ] Do not treat calling an overridable method from a superclass constructor as completely safe just because some fields were early-assigned.
- [ ] Test both the success path and invalid inputs; review side effects, runtime JDK, and build configuration.

### Official References

1. [JEP 513 — Flexible Constructor Bodies (Final in JDK 25)](https://openjdk.org/jeps/513)
2. [Oracle Java 25 Language Guide — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html)
3. [Java Language Specification SE 25 — Sections 8.8.7 Constructor Body and 8.8.7.1 Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7)
4. [Java Language Specification SE 25 — Section 12.5 Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5)
5. [Java Language Specification SE 25 — Section 14.17 The return Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.17)
6. [Oracle Java 25 Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html)
7. [Oracle Java 25 Migration Guide — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html)
