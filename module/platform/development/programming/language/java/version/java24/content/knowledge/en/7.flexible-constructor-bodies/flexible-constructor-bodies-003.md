# Validating and Transforming Arguments Before `super(...)`

## 1. The Problem to Solve

A subclass constructor often has to validate and normalize arguments before passing them to the superclass constructor. For instance, an identifier sent to an API might have extra whitespace and lowercase letters; the superclass constructor should only receive an identifier verified to match the expected format.

Before **Flexible Constructor Bodies** were introduced to Java, language rules required `super(...)` or `this(...)` to be the very first statement in a constructor. Consequently, developers could not place `if` statements, local variable declarations, or multi-step processing directly before `super(...)`. Expressions or `static` method calls could be used inside the arguments to `super(...)`, but multi-step processing code was often hard to read and maintain.

From **Java 25**, a constructor may contain *prologue* statements before `super(...)` or `this(...)`, provided they respect the restrictions on an object still under construction. This makes it possible to **reject invalid data before the superclass constructor executes** and **pass already-normalized values to the superclass**.

### Status by JDK Version

| Version | JEP | Practical Usage Status |
| --- | --- | --- |
| Java 22 | [JEP 447](https://openjdk.org/jeps/447) | First preview under the name *Statements before `super(...)`*. |
| Java 23 | [JEP 482](https://openjdk.org/jeps/482) | Second preview under the name *Flexible Constructor Bodies*. |
| **Java 24** | **[JEP 492](https://openjdk.org/jeps/492)** | **Third preview**. Must enable `--enable-preview` when reproducing on JDK 24. |
| **Java 25 LTS** | **[JEP 513](https://openjdk.org/jeps/513)** | **Finalized (final)**, official Java syntax; no preview flag needed. |
| Java 26–27 | JEP 513 integrated | Continues supporting the finalized syntax from Java 25. |

**Last updated: 29/11/2026.** The `JAVA_VERSION_JAVA24` module introduces the feature in the context of Java 24, but examples should be applied to new code on **JDK 25 LTS or newer**. Java 24 preview instructions are only for cases where maintaining, studying, or testing an application running on JDK 24 is actually necessary. Flexible Constructor Bodies should not be described as "in preview" if the project already targets JDK 25–27.

### Learning Objectives

After this lesson, you will be able to:

1. Identify the prologue, the `super(...)` invocation, and the epilogue in a constructor.
2. Write null, range, and format checks, and then normalize arguments **before** calling the superclass constructor.
3. Distinguish allowed operations from disallowed operations in an *early construction context*.
4. Understand initialization order, the effect of `throw`, restrictions on field assignment, and the relationship with `this(...)`.
5. Run properly on JDK 24 preview or JDK 25+ final, and know the alternatives when a project still needs an older Java baseline.

## 2. Prologue, Constructor Invocation, and Epilogue

A constructor that invokes another constructor is divided into the following parts:

```java
class Child extends Parent {
    Child(String raw) {
        // PROLOGUE: prepare data, validate arguments
        String cleaned = raw.strip();
        if (cleaned.isEmpty()) {
            throw new IllegalArgumentException("empty value");
        }

        super(cleaned); // CONSTRUCTOR INVOCATION

        // EPILOGUE: instance can be used after the super call
        System.out.println("Created: " + cleaned);
    }
}
```

*This code snippet assumes a `Parent` class exists with a constructor accepting a `String`.*

- **Prologue** is the block of statements preceding `super(...)` or `this(...)`. This is the *early construction context*: the current object cannot yet be used as a fully initialized instance.
- **Constructor invocation** is the `super(...)` or `this(...)` call. Each constructor can contain at most one such invocation, and it must appear **directly in the constructor body**, not inside an `if` branch, loop, or `try` block.
- **Epilogue** is the section after the constructor invocation. After `super(...)`, accessing `this` and instance members follows normal Java rules again.
- If you **do not write a constructor invocation**, Java still inserts an implicit `super()` call at the start of a regular constructor. For logic to run before it, you must write an **explicit `super();`** after the prologue statements.

Diagram:

```mermaid
flowchart TD
    A["new Child(raw)"] --> B["Prologue of Child"]
    B --> C{"Arguments valid?"}
    C -->|No| D["throw exception<br/>Do not enter superclass constructor"]
    C -->|Yes| E["Normalize / compute"]
    E --> F["super(preparedValue)"]
    F --> G["Parent constructor"]
    G --> H["Field initializers and instance initializers of Child"]
    H --> I["Epilogue of Child"]
    I --> J["Return initialized Child"]
```

In the standard case, the subclass's instance initializers run **after** the superclass constructor finishes and **before** the subclass constructor's epilogue. Additional details apply when using `this(...)` to delegate between constructors; see section 6.

## 3. Validate Then Normalize Before `super(...)`: Complete Example

Suppose a base class `Identity` stores a member ID, while a subclass `Member` receives untrusted input data. We need to:

1. Require that both the member ID and language tag are non-`null`.
2. Strip leading/trailing whitespace and normalize the ID to uppercase independently of the host machine's locale.
3. Reject IDs that do not match the pattern of two letters, a hyphen, and three digits (for example `AB-104`).
4. Invoke the superclass constructor only with a **validated** ID.
5. Store the language tag in the subclass after calling `super(...)`.

Put the complete example in **`ConstructorPreSuperDemo.java`**:

```java
import java.util.Locale;
import java.util.Objects;

public class ConstructorPreSuperDemo {
    public static void main(String[] args) {
        Member member = new Member("  ab-104  ", "  vi-VN  ");
        System.out.println(member.description());

        try {
            new Member("  invalid  ", "vi-VN");
        } catch (IllegalArgumentException ex) {
            System.out.println("Rejected: " + ex.getMessage());
        }
    }
}

class Identity {
    private final String id;

    Identity(String id) {
        this.id = id;
        System.out.println("Base accepted: " + id);
    }

    protected final String id() {
        return id;
    }
}

final class Member extends Identity {
    private final String languageTag;

    Member(String rawId, String rawLanguageTag) {
        // PROLOGUE: work only with parameters and local variables.
        String normalizedId = Objects.requireNonNull(rawId, "rawId")
                .strip()
                .toUpperCase(Locale.ROOT);

        if (!normalizedId.matches("[A-Z]{2}-[0-9]{3}")) {
            throw new IllegalArgumentException("invalid id: " + normalizedId);
        }

        String normalizedLanguage =
                Objects.requireNonNull(rawLanguageTag, "rawLanguageTag").strip();

        if (normalizedLanguage.isEmpty()) {
            throw new IllegalArgumentException("language tag is blank");
        }

        // Only validated data is passed to the superclass.
        super(normalizedId);

        // EPILOGUE: instance members can be initialized normally.
        this.languageTag = normalizedLanguage;
    }

    String description() {
        return id() + " | " + languageTag;
    }
}
```

Compile and run with **JDK 25+**:

```bash
javac --release 25 ConstructorPreSuperDemo.java
java ConstructorPreSuperDemo
```

Output:

```text
Base accepted: AB-104
AB-104 | vi-VN
Rejected: invalid id: INVALID
```

Because `invalid` is rejected in the prologue, **there is no `Base accepted` line for the failed instantiation**. This matters if the superclass constructor performs actions that should be avoided on invalid parameters, such as registering resources, logging, or expensive computations. However, `new` may still allocate the object and expression evaluations outside the constructor may still occur; "rejecting before the superclass" **does not mean the entire `new` process has had zero effect**.

### Why Must `Locale.ROOT` Be Used?

`String.toUpperCase()` without a locale depends on the default locale of the host machine. When an identifier only allows ASCII characters, `toUpperCase(Locale.ROOT)` avoids unexpected locale-specific transformations. The `matches("[A-Z]{2}-[0-9]{3}")` check is an **illustrative business rule**; a real system might need Unicode or a different format, so clearly define the policy before normalizing.

### Why Is Validating in the Prologue More Useful Than Only Checking After `super(...)`?

If `Member` validated the ID **after** `super(rawId)`, the superclass would already have run with unaccepted data. Checking in the right place enforces **fail-fast validation before delegating state creation to the superclass**. For multi-level inheritance hierarchies, this only protects constructors that **have not yet been invoked**; it does not undo effects that occurred prior to the check.

## 4. Suitable Argument Transformations

The prologue is not restricted to a single `if` statement. You can use local variables, loops, string operations, null checks, and `static` method calls, as long as those operations do not reference the instance under initialization.

| Task | Example in prologue | Notes |
| --- | --- | --- |
| `null` check | `Objects.requireNonNull(raw, "raw")` | Throws `NullPointerException` before calling the superclass. |
| String normalization | `raw.strip().toUpperCase(Locale.ROOT)` | Clearly define the language/format standard to support. |
| Format validation | `if (!id.matches(regex)) throw ...;` | Rejects data before passing it to the superclass. |
| Numeric range check | `if (size <= 0) throw ...;` | Avoids semantically meaningless numeric values. |
| Unit conversion | `long bytes = Math.multiplyExact(kib, 1024L);` | `Math.multiplyExact` detects arithmetic overflow. |
| Multi-step transformation | Local variables, loops, `static` helper calls | Keep code readable and avoid unnecessary side effects. |
| Direct field initialization | `this.code = computed;` for a field of the current class without an initializer | This is a controlled exception; see section 5. |

Example of checking for overflow before calling the superclass constructor:

```java
class ByteBudget {
    private final long bytes;

    ByteBudget(long bytes) {
        this.bytes = bytes;
    }

    long bytes() {
        return bytes;
    }
}

final class KibBudget extends ByteBudget {
    KibBudget(long kib) {
        if (kib < 0) {
            throw new IllegalArgumentException("kib must be >= 0");
        }
        long bytes = Math.multiplyExact(kib, 1024L);
        super(bytes);
    }
}
```

Here `Math.multiplyExact` throws `ArithmeticException` if the product overflows `long`. Because the multiplication happens **before** `super(bytes)`, the `ByteBudget` constructor does not run when the check fails.

Not every transformation belongs in a constructor. I/O calls, network access, or high-latency operations are usually better suited to a factory or service before object creation. **The ability to write code before `super(...)` is a structural option**, not a mandate to cram all business logic into constructors.

## 5. Restrictions of the Early Construction Context

Although the prologue allows many statements, Java **does not allow using the object being created as an already-ready instance**.

### 5.1. Valid Operations

```java
class Parent {
    Parent(String name) { }
}

final class Child extends Parent {
    private final String displayName;

    Child(String input) {
        String clean = input.strip(); // local variable
        if (clean.isBlank()) {
            throw new IllegalArgumentException("blank name");
        }

        this.displayName = clean; // direct assignment to a field without an initializer
        super(clean);              // constructor delegation
    }

    String displayName() {
        return displayName;       // read only after initialization finishes
    }
}
```

**Direct assignment** to an instance field **declared in the class currently being created, without an initializer** is a valid exception to the rule against using `this` before `super(...)`. For example, the `final` field `displayName` can be assigned **once**. This capability has existed since the Java 23/24 previews and was standardized in Java 25.

When you only need to transform an argument to pass to the superclass, **prefer storing the result in a local variable** and then calling `super(...)`: the code is simpler and avoids misleading readers into thinking the entire object is already ready.

### 5.2. Invalid Operations

The following example **intentionally does not compile**:

```java
class Parent {
    Parent() { }
    void doWork() { }
}

class BadChild extends Parent {
    int count;

    BadChild(int value) {
        count++;              // INVALID: reads current value of the field
        this.doWork();        // INVALID: calls instance method of the object under construction
        super.doWork();       // INVALID: uses super to access an instance method
        System.out.println(this); // INVALID: exposes this in early context
        super();
    }
}
```

Rule table:

| Operation before `super(...)` | Allowed? | Why |
| --- | --- | --- |
| Reading parameters, computing on local variables | Yes | Does not depend on the instance being initialized. |
| Calling `static` helpers, methods on other objects | Yes, if current `this` is not used | Can validate/transform input values. |
| `throw new IllegalArgumentException(...)` | Yes | Halts initialization when data is invalid. |
| `this.field = value` on a field of this class with no initializer | Conditionally | It is a **direct assignment**, not reading/invoking methods on the instance. |
| `this.field++`, `System.out.println(this.field)` | No | Must read a field of an incompletely initialized instance. |
| `this.method()`, `method()` if it is an instance method of the current class | No | Uses the instance before constructor delegation. |
| `super.field`, `super.method()` | No | Uses the superclass instance before its constructor has run. |
| `System.out.println(this)` | No | Exposes the `this` reference before initialization. |
| `return;` | No | Constructors do not allow `return` statements here. |
| Placing `super(...)` inside `if` / `try` / loops | No | Constructor invocation must be a statement directly at the constructor body level. |

Additional note: a field that already has an initializer like `private int count = 0;` **cannot be assigned in the prologue**. Such an assignment could be overwritten by the initializer running after the superclass constructor, so the compiler forbids it. Assign that field in the epilogue or redesign initialization.

Lambdas and inner classes also cannot be used to **bypass instance access/assignment restrictions** in an early construction context. If a callback needs access to `this`, create and use it at an appropriate point after `super(...)`.

### 5.3. The Prologue Is Not a Second Constructor

You cannot call `super(...)` twice, cannot call both `this(...)` and `super(...)` in the same constructor, and cannot select an invocation using two separate `if` branches:

```java
// INVALID — not a valid way to select a constructor
Child(boolean flag) {
    if (flag) {
        super("A");
    } else {
        super("B");
    }
}
```

Instead, **compute the selection result first**, then invoke **a single** constructor:

```java
Child(boolean flag) {
    String chosen = flag ? "A" : "B";
    super(chosen);
}
```

*Both snippets assume a superclass with matching constructors already exists.*

## 6. Same Rules When Delegating with `this(...)`

Flexible Constructor Bodies also allow validating and transforming arguments before a `this(...)` call to another constructor of **the same class**.

```java
import java.util.Objects;

public final class PriceTag {
    private final String label;
    private final long cents;

    public PriceTag(String label, long cents) {
        String cleanLabel = Objects.requireNonNull(label, "label").strip();
        if (cleanLabel.isBlank() || cents < 0) {
            throw new IllegalArgumentException("invalid price tag");
        }

        // No this(...) written here: this is the primary constructor,
        // Java automatically calls Object's super() before the statements above.
        this.label = cleanLabel;
        this.cents = cents;
    }

    public PriceTag(String label, String centsText) {
        String normalized = Objects.requireNonNull(centsText, "centsText").strip();
        long value = Long.parseLong(normalized);
        if (value < 0) {
            throw new IllegalArgumentException("negative cents");
        }

        this(label, value); // call primary constructor after prologue
    }

    public String description() {
        return label + ": " + cents + " cents";
    }
}
```

When calling `new PriceTag("Book", " 1250 ")`, the string constructor processes the string, converts it to `long`, checks that it is non-negative, and then delegates to the `long` constructor. Early context rules still apply: **do not read the current state of `PriceTag` before calling `this(...)`**.

**Important distinction:** The primary constructor above **has no explicit constructor invocation**. Java inserts an implicit `super()` **before the body written by the developer**. Thus, checks in the primary constructor run after the implicit `Object()` call, whereas checks in the string constructor run before `this(label, value)`. If the goal is to validate **before any superclass constructor runs**, place the validation in the prologue of a constructor that has an explicit `super(...)` or `this(...)` invocation.

### With Records

Records do not allow constructors to invoke `super(...)` explicitly. However, a **non-canonical constructor** of a record can process data before delegating to the **canonical constructor** using `this(...)`.

```java
record Amount(long cents) {
    Amount(String text) {
        String normalized = text.strip();
        long parsed = Long.parseLong(normalized);
        if (parsed < 0) {
            throw new IllegalArgumentException("negative amount");
        }
        this(parsed);
    }
}
```

In a record, the canonical constructor must satisfy the record's own rules. Do not confuse a non-canonical constructor's ability to place statements before `this(...)` with freedom to call `super(...)` in a record.

## 7. Early Field Assignment and Initialization Order: Benefits and Risks

In addition to preparing arguments, JEP 513 allows **direct assignment to subclass fields before `super(...)`** to reduce cases where the superclass constructor observes default values of subclass fields via an overridden method.

Illustrative example:

```java
class Base {
    Base() {
        printValue();
    }

    void printValue() {
        System.out.println("base");
    }
}

final class Derived extends Base {
    private final int code;

    Derived(int code) {
        this.code = code; // field without initializer; assigned before super
        super();
    }

    @Override
    void printValue() {
        System.out.println(code);
    }
}
```

When calling `new Derived(42)`, the example prints `42`: `code` was assigned before `Base`'s constructor called `printValue()`. If `code` were assigned **after `super()`**, the superclass constructor could observe the default value `0`.

However, **calling an overridable method from a constructor remains an error-prone design**. Early assignment of one field does not guarantee that *all* subclass state is complete; initializers and other fields may not have been set up yet. Prefer designing superclass constructors not to call overridden methods and not to leak `this` while the object is not yet fully initialized. Early field assignment serves deliberate cases; it does not replace this safe design principle.

## 8. How Could This Be Solved Before Java 25?

On **Java 21 LTS or earlier versions that do not support this syntax**, you can **use a `static` helper** inside the argument expression of `super(...)`:

```java
import java.util.Locale;
import java.util.Objects;

class Identity {
    Identity(String id) { }
}

final class LegacyCompatibleMember extends Identity {
    LegacyCompatibleMember(String raw) {
        super(validateAndNormalize(raw));
    }

    private static String validateAndNormalize(String raw) {
        String id = Objects.requireNonNull(raw, "raw")
                .strip().toUpperCase(Locale.ROOT);

        if (!id.matches("[A-Z]{2}-[0-9]{3}")) {
            throw new IllegalArgumentException("invalid id: " + id);
        }
        return id;
    }
}
```

This snippet remains valid on Java 21; the name `LegacyCompatibleMember` only illustrates the **JDK baseline** difference and **does not mean `static` helpers are an obsolete API**. Many projects should still use factories or `static` validation helpers when they want to reuse logic, share tests, or maintain long-term compatibility.

| Requirement | Approach |
| --- | --- |
| Java 21 baseline, no preview | `super(staticHelper(raw))` or a factory returning validated values. |
| Running specifically on Java 24 and wanting to test flexible bodies | Enable `--enable-preview` at compile and run time. |
| Running Java 25 LTS or Java 26–27 | Write the prologue directly; the feature is final. |
| Validation logic reused in multiple places | Keep a shared `static` helper or validator; the prologue can call that helper. |
| Object creation requiring multi-step I/O/external interaction | Consider a factory/service to handle processing outside the constructor. |

**Do not modify stable code just to remove a `static` helper** without a clear benefit. The new feature gives you the option to organize logic more naturally; it does not make older idioms invalid.

## 9. Compiling, Running, and Upgrading to the Right Version

### 9.1. JDK 24: Historical Preview Environment

For the `ConstructorPreSuperDemo.java` example, when using **JDK 24 itself**:

```bash
java -version
javac -version
javac --enable-preview --release 24 ConstructorPreSuperDemo.java
java --enable-preview ConstructorPreSuperDemo
```

Preview must be enabled in both phases because the feature was not yet final in Java 24. `--enable-preview --release 24` is only valid when the compiler supports preview for **its current version**, i.e., `javac` from JDK 24. Do not use JDK 27 `javac` to compile JDK 24 preview with that pair of flags.

### 9.2. JDK 25 and Later: Feature Is Final

Use JDK 25, 26, or 27 with an appropriate target:

```bash
javac --release 25 ConstructorPreSuperDemo.java
java ConstructorPreSuperDemo
```

**There is no `--enable-preview`** because Flexible Constructor Bodies is a standard feature from JDK 25 onward. If the application runs on JDK 25, use a matching toolchain and test on the actual deployment runtime. When `javac` is JDK 27, `--release 25` sets the Java 25 API/bytecode baseline and still supports this feature.

### 9.3. Two Compatibility Notes

1. **Do not carry raw `.class` files compiled with JDK 24 preview onto JVM 25/27.** Bytecode using preview features is tied to the source JDK version; recompile on the target JDK and run your tests.
2. **You cannot use `--release 21` for statement syntax before `super(...)`.** Even if the compiler is JDK 25/27, `--release` restricts the language and libraries to the target version; if you need to support Java 21, use a helper/factory as shown in section 8.

For Maven/Gradle/IDE/CI projects, configure the toolchain and target explicitly. When upgrading from Java 24 preview to JDK 25 LTS, remove the preview flags **only when the application no longer uses any other preview feature** (for example, Primitive Types in Patterns remained in preview in subsequent JDK releases). Separately check the test runner JVM and the container JVM, as they may differ from the JVM used to compile.

## 10. Common Errors

| Symptom or misconception | Cause / resolution |
| --- | --- |
| `call to super must be first statement in constructor` on Java 21 | Target JDK does not support flexible bodies. Switch to a helper/factory or raise the baseline to Java 25+. |
| Preview error on JDK 24 | Missing `--enable-preview` during compile/run or compiler/runtime mismatch. |
| `cannot reference this before supertype constructor has been called` | Prologue reads an instance field, calls an instance method, or exposes `this`. Use local variables/`static` helpers; only assign fields directly where permitted. |
| Error assigning a field that has an initializer before `super()` | Field already has an initializer and is excluded from early assignment; move the assignment to the epilogue or redesign. |
| Placing `super(...)` inside `if` | Constructor invocation must be directly in the constructor body; compute arguments first, then invoke once. |
| Calling both `this(...)` and `super(...)` | Each constructor has at most one constructor invocation; the constructor called by `this(...)` continues the initialization chain. |
| Validating after `super(...)` and calling it "fail fast" | The superclass has already run. Move mandatory checks to the prologue if rejection is needed before delegating. |
| Assuming all subclass fields are ready as soon as one field is assigned early | Other initializers/fields may not have run yet. Avoid calling overridden methods from the superclass constructor if possible. |
| `UnsupportedClassVersionError` when upgrading runtime | Bytecode built with an incompatible JDK/preview for the runtime. Recompile on the target JDK and align flags and `--release`. |
| Assuming `throw` in the prologue is a transaction rollback | It stops subsequent constructor execution; it does not automatically undo effects from code executed before `throw` or before `new` was called. |

## 11. Real-World Scenarios, Testing, and Exercises

### 11.1. Testing Checklist

For constructors that validate/normalize input before `super(...)`, include these cases:

| Test | Input | Expected outcome |
| --- | --- | --- |
| Valid data | `" ab-104 "`, `" vi-VN "` | Superclass receives `"AB-104"`; subclass stores `"vi-VN"`. |
| Blank ID | `"   "` | Throws `IllegalArgumentException` in prologue; `Base accepted` line is not printed. |
| Malformed ID | `"ABC-1234"` | Rejected before running the superclass constructor. |
| `null` | `rawId == null` | `NullPointerException` from `Objects.requireNonNull`, superclass not called. |
| Blank language tag | `"   "` | Rejected before `super(...)`. |
| Locale normalization | Run under different default locales | ASCII ID output unchanged thanks to `Locale.ROOT`. |
| Numeric range values | `kib = -1`, `kib = Long.MAX_VALUE` | Negative or overflow rejected before `super(...)`. |
| JDK compatibility | JDK 24 preview; JDK 25+ final | Compiles and runs properly per version without relying on old preview bytecode. |

When you need to assert that the superclass constructor **was not called** upon validation failure, create a fake superclass with an observable counter/log in the test, while avoiding treating logging itself as an atomicity guarantee.

### 11.2. Practice Exercises

1. Replace the `[A-Z]{2}-[0-9]{3}` ID pattern with another ID policy; write tests for null, empty, lowercase, valid, and malformed strings.
2. Modify `KibBudget` to accept kilobytes and bytes, throwing an error if the result is negative or overflows `long`; verify no `ByteBudget` is initialized on error.
3. Add an overload to `Member` using `this(...)`. In the new overload, compute a default language tag and delegate to the primary constructor.
4. Create a subclass with a `final` field without an initializer; assign the field in the prologue before `super()`, then try reading that field in the prologue to observe the compile error.
5. Write a Java 21 version using a `static` helper for the same validate/normalize policy, and compare its behavior with the Java 25 version.
6. If using JDK 24 for study purposes, compile and run with preview; then rebuild on JDK 25/27 without preview enabled and rerun the test suite.

## 12. Primary Sources and Key Takeaways

- [OpenJDK JEP 492 — Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492): feature status when Java 24 was released.
- [Oracle — JDK 24 Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/24/language/flexible-constructor-bodies.html): description of preview, prologue, and examples.
- [OpenJDK JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): finalized language feature in JDK 25.
- [Oracle — JDK 25 Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): official guide and early construction context restrictions.
- [Oracle — JDK 27 Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html): documentation still applicable on current JDKs.
- [Java Language Specification, Java SE 25 — `8.8.7 Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7): rules for prologue, epilogue, and constructor invocation.
- [Oracle — Java 25 Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): final status of JEP 513.

**Key takeaway:** From **JDK 25**, you can **validate, transform, and prepare arguments directly before `super(...)` or `this(...)`** without preview flags. The prologue is allowed to work with parameters, local variables, and conditional direct field assignments; it **must not access the instance under initialization as a completed object**. On JDK 24, the same syntax is **preview JEP 492**; on Java 21 and lower, it can still be solved using `static` helpers or factories.
