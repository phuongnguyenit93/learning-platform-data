# Avoiding Uninitialized State When a Superclass Calls an Overridden Method

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** Flexible Constructor Bodies.
>
> **Objective:** explain why a superclass constructor can accidentally invoke an overridden method while the subclass is not yet initialized; use *flexible constructor bodies* to safely assign certain fields before `super(...)`; understand the limits of the solution and how to design classes to prevent the bug from the start.

**Feature status as of November 2026:** Java 24 placed *Flexible Constructor Bodies* in **Third Preview** under **JEP 492**. Java 25 standardized the feature as **JEP 513**, and this syntax remains applicable in newer JDKs. Therefore, examples using `this.field = ...;` before `super();` are **applicable today**. The `--enable-preview` flag is only needed when practicing the corresponding code on JDK 24; it is **not needed** solely for Flexible Constructor Bodies on JDK 25 or later.

The central issue of this lesson is a long-standing Java behavior: **dynamic dispatch is still active inside constructors**. If a superclass constructor invokes an overridable instance method, the call can enter the subclass's method **before the subclass's field initializers and statements after `super(...)` execute**.

## 1. The Problem: Memory Is Allocated, Yet Initialization Is Incomplete

Consider these two classes. The code compiles on Java 8 and later; it **illustrates a design flaw**, not a new feature:

```java
public class BeforeFix {
    static class BaseView {
        BaseView() {
            render(); // Calls an overridable method directly inside the constructor
        }

        void render() {
            System.out.println("BaseView.render");
        }
    }

    static class DetailView extends BaseView {
        private final String title;
        private final int count;

        DetailView(String title, int count) {
            // super() is implicitly inserted here
            this.title = title;
            this.count = count;
        }

        @Override
        void render() {
            System.out.println("title=" + title + ", count=" + count);
        }
    }

    public static void main(String[] args) {
        new DetailView("Report", 5);
    }
}
```

Output when the `BaseView` constructor calls `render()`:

```text
title=null, count=0
```

**Why?** When a `DetailView` object is allocated, fields start with Java's default values: references are `null`, integers are `0`, `boolean` is `false`. The `DetailView` constructor must run `super()` before reaching the assignments `this.title = ...` and `this.count = ...`. Inside the superclass constructor, `render()` is a virtual call, so the JVM selects **`DetailView.render()`** based on the object's actual runtime class. At that moment, the fields still hold their default values.

Consequences can be far worse than printing wrong data. If the override calls `title.length()`, it can throw a `NullPointerException`. If the data is used to register events, populate a cache, compute permissions, or build configuration, the system can receive an invalid state.

## 2. Object Initialization Order and Dynamic Dispatch

A simplified diagram for `new DetailView(...)`:

```text
new DetailView(...)
      │
      ├─ Object allocated; all instance fields receive default values
      │
      ├─ Enter DetailView constructor
      │       └─ call super() (implicit in the initial example)
      │            │
      │            ├─ BaseView constructor running
      │            │       └─ call render()
      │            │            └─ dispatches to DetailView.render()
      │            │                 └─ sees title=null, count=0
      │            │
      │            └─ BaseView constructor completes
      │
      ├─ Run DetailView instance field initializers / instance initializer blocks
      │  (if any)
      │
      ├─ Run remainder of DetailView constructor body
      │       └─ assign title, count
      │
      └─ Object creation finishes
```

This is a **Java initialization rule**, not a bug in the JVM or Java 24. In Java, calling an overridden method from a superclass constructor **still dispatches to the subclass** according to the runtime type; the JVM does not fall back to the superclass's implementation merely because the object is under construction.

| Moment | Subclass field `title` | Subclass field `count` | Observable via override? |
| --- | --- | --- | --- |
| After allocation | `null` | `0` | Not yet called, though default values already exist |
| Inside `BaseView()` when calling `render()` | `null` | `0` | **Yes**, leading to observing uninitialized state |
| After subclass constructor assigns fields | `"Report"` | `5` | Yes, with the intended values |

**`final` does not automatically fix initialization timing.** A `final` field still holds its default value before being assigned in the constructor. Immutability after construction completes does not mean subclass fields are ready inside the superclass constructor.

## 3. Which Case Does Flexible Constructor Bodies Fix?

From Java 24 preview (and standard from Java 25), a constructor can contain a **prologue** section before an explicit `super(...)` or `this(...)` call. The section after that call is the **epilogue**.

```java
Child(String text) {
    // PROLOGUE: runs before the constructor invocation
    String checked = validate(text);
    this.label = checked; // Direct assignment to Child's field
    super();              // Superclass constructor runs only here
    // EPILOGUE: section after super()
}
```

This mechanism is useful when a superclass unavoidably calls an overridden method and that method needs subclass data. By **directly assigning subclass fields** in the prologue, we guarantee the assigned fields already have their intended values **before** the superclass constructor gets a chance to dispatch.

Important restriction: in the prologue, **you must not read or use the `this` object under construction** as a complete object. The controlled exception is **simple assignment to an instance field declared in the same class**. This behavior allows assigning data without allowing method calls or leaking an incompletely initialized object.

### 3.1. Fixing the Example: Initializing Required Fields Before `super()`

Below is an example **valid on JDK 24 with preview enabled**, and directly usable on JDK 25+:

```java
import java.util.Objects;

public class SafeDuringBaseConstruction {
    static class BaseView {
        BaseView() {
            render(); // Still calls a virtual method; design is not ideal
        }

        void render() {
            System.out.println("BaseView.render");
        }
    }

    static final class DetailView extends BaseView {
        private final String title;
        private final int count;

        DetailView(String title, int count) {
            String checkedTitle = Objects.requireNonNull(title, "title").strip();
            if (checkedTitle.isEmpty()) {
                throw new IllegalArgumentException("title must not be blank");
            }
            if (count < 0) {
                throw new IllegalArgumentException("count must be non-negative");
            }

            // Two simple assignments in the prologue.
            this.title = checkedTitle;
            this.count = count;
            super(); // BaseView() calls render() after title/count are assigned
        }

        @Override
        void render() {
            System.out.println("title=" + title + ", count=" + count);
        }
    }

    public static void main(String[] args) {
        new DetailView(" Report ", 5);
    }
}
```

Output:

```text
title=Report, count=5
```

Analysis:

1. `checkedTitle` only reads a parameter and calls the `static` method `Objects.requireNonNull` as well as an instance method on **the passed-in `String` object**; it does not access the `DetailView` object being built.
2. The statements `this.title = checkedTitle;` and `this.count = count;` are **simple assignments** to fields declared in the subclass itself; this is a valid exception in an early construction context.
3. The `super();` invocation starts superclass initialization. When `BaseView()` calls `render()`, `DetailView.render()` reads the already-assigned `title` and `count`.
4. `DetailView` is declared `final` so no further subclass can override `render()`; this further limits risk in the example. However, the superclass still contains a virtual call from its constructor.

**This solution handles fields assigned in the prologue; it does not guarantee every part of the object is complete.** If the override reads other fields initialized only after `super()`, works with unregistered resources, or invokes other virtual methods, the risk of incomplete state remains.

### 3.2. Why Not Just Use a Field Initializer?

The following looks as though it gives the subclass a default value upfront:

```java
class Base {
    Base() {
        inspect();
    }

    void inspect() {}
}

class Child extends Base {
    private String label = "ready";

    @Override
    void inspect() {
        System.out.println(label);
    }
}
```

Yet when `Base()` calls `inspect()`, the subclass's field initializer `label = "ready"` **has not run yet**. The output is still `null`. Subclass initializers run **after** the superclass constructor finishes, even though the assignment syntax appears at the field declaration.

When using a prologue to ensure a field has a value before `super()`, prefer **blank `final` fields** (`final` fields with no initializer at declaration) and assign them once before the superclass call:

```java
final String label;

Child(String label) {
    this.label = Objects.requireNonNull(label);
    super();
}
```

This shortened snippet only illustrates lines inside a subclass with a compatible superclass. Avoid both assigning before `super()` and assigning the same field again with a field initializer or instance initializer: for non-`final` fields, the value can be **overwritten after the superclass call**; for `final` fields, the compiler also enforces definite assignment rules.

## 4. Statements Allowed and Disallowed in the Prologue

The **early construction context** consists of statements before the constructor invocation and the expressions inside the arguments to `super(...)` or `this(...)`. The rules restrict using the instance under construction.

| Syntax in prologue | Valid? | Explanation |
| --- | --- | --- |
| `int normalized = Math.max(0, raw);` | Yes | Computed from parameter and `static` method |
| `if (name == null) throw new IllegalArgumentException();` | Yes | Validates input before superclass initialization |
| `this.name = Objects.requireNonNull(name);` | Yes | Direct simple assignment to a field of the same class |
| `nameField = value;` (same-class field, not shadowed) | Yes | Direct assignment; prefer `this.nameField` for clarity |
| `this.name.length();` | **No** | Reads an instance field before calling the superclass |
| `this.name++;` or `this.name += "x";` | **No** | Reads the old value (not a simple assignment) |
| `init();` or `this.init();` | **No** | Calls an instance method on the object under construction |
| `System.out.println(this);` | **No** | Exposes `this` while the object is not fully initialized |
| `super.validate();` or `super.state = 1;` | **No** | Uses superclass instance members before the constructor invocation |
| `this.parentField = x;` where `parentField` is declared in superclass | **No** | Early assignment exception before `super()` applies only to fields declared in the current class |

Example to avoid, **intentionally does not compile**:

```java
class BrokenChild extends Parent {
    String name;

    BrokenChild(String raw) {
        this.name = raw;             // Valid
        System.out.println(this);    // Error: cannot use this here
        this.name = this.name.strip(); // Error: reading field before super()
        super();
    }
}
```

`Parent` in the example is assumed to be a superclass with a no-arg constructor. If string normalization is needed, perform it on **parameters or local variables** before assigning the field: `String checked = raw.strip(); this.name = checked; super();`.

## 5. If You Control the Superclass: Eliminate Virtual Calls in Constructors

Initializing fields in the prologue is an appropriate tool when compatibility with an existing superclass (such as a library or framework) is required. Still, **the most robust design is usually not to call overridable methods inside a superclass constructor**.

Options:

- Use `private`, `final`, or `static` methods as appropriate for internal constructor logic, avoiding dynamic dispatch into subclasses.
- Pass required parameters or invariants to the superclass constructor so the superclass handles them itself, rather than asking an override to supply data.
- When custom logic is needed, trigger it from a method or factory **after the object has finished constructing**; ensure a clear lifecycle and do not expose the object mid-construction.
- For dependencies requiring complex state, consider **composition** instead of inheritance to reduce lifecycle coupling.

Example redesigned to avoid override callbacks in the constructor:

```java
import java.util.Objects;

public class PreferNonVirtualConstruction {
    static class BaseView {
        private final String viewId;

        BaseView(String viewId) {
            this.viewId = Objects.requireNonNull(viewId);
            // Handle BaseView's own logic; do not call virtual render()
            validateInternalState();
        }

        private void validateInternalState() {
            if (viewId.isBlank()) {
                throw new IllegalArgumentException("viewId must not be blank");
            }
        }

        String viewId() {
            return viewId;
        }
    }

    static final class DetailView extends BaseView {
        private final String title;

        DetailView(String id, String title) {
            super(id);
            this.title = Objects.requireNonNull(title);
        }

        String render() {
            return viewId() + ": " + title;
        }
    }

    public static void main(String[] args) {
        DetailView view = new DetailView("report-1", "Report");
        System.out.println(view.render()); // Called after constructor completes
    }
}
```

This example runs on **Java 21/24/25+** without needing Flexible Constructor Bodies. It serves as an important point of comparison: you do not necessarily need a new language feature to fix a lifecycle design issue. When you can modify the superclass, not calling overridable methods in constructors reduces coupling to initialization details across every subclass.

### Additional Limitations When Still Relying on a Prologue

1. **Subclasses may be further subclassed:** one class's constructor cannot assume every field of deeper subclasses is ready when the superclass invokes a virtual method.
2. **Initializers have their own order:** subclass instance field initializers or instance initializer blocks still run after the superclass constructor. Using them for fields needed by an early callback will not solve the problem.
3. **Prevent `this` leakage:** registering `this` in a registry, starting threads, or publishing a reference in a constructor can let other code see an incomplete object. A prologue does not make publishing the object safe.
4. **Invariants and validation:** early-assigned fields still require input validation. `Objects.requireNonNull` is insufficient if blank strings, negative numbers, or mutable input collections violate invariants.
5. **Do not infer thread safety:** this mechanism changes assignment ordering relative to virtual calls within the same construction flow; it **does not guarantee concurrency safety or safe publication** to other threads.

## 6. Relationship to `this(...)` and Constructor Chaining

Flexible constructor bodies also allow preparing data or validating before a **`this(...)`** call to another constructor in the same class. The example below is valid from Java 25, or with preview on Java 24:

```java
import java.util.Objects;

public class ConnectionConfig {
    private final String host;
    private final int port;

    ConnectionConfig(String host) {
        String validated = Objects.requireNonNull(host, "host").strip();
        if (validated.isEmpty()) {
            throw new IllegalArgumentException("host is blank");
        }
        this(validated, 443); // Call another constructor after validation
    }

    ConnectionConfig(String host, int port) {
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("invalid port");
        }
        this.host = Objects.requireNonNull(host);
        this.port = port;
        // Implicit super() is allowed when no explicit invocation is written.
    }
}
```

A constructor **delegating via `this(...)`** should not itself assign blank `final` fields that the target constructor will also assign. The compiler enforces *definite assignment* and *definite unassignment* rules. Standardize on **one constructor actually responsible for assigning blank `final` fields**, and let other constructors normalize/validate arguments before forwarding.

For the problem of a superclass calling an override, the core step remains ensuring that fields used by the override are assigned **before execution reaches the superclass constructor**.

## 7. Running the Examples with the Right JDK Version

| Version | Flexible Constructor Bodies Status | How to compile/run |
| --- | --- | --- |
| Java 21 | Feature not present | Examples placing statements before `super()` do not compile; only legacy-style examples run |
| Java 22 | First Preview — JEP 447 | Must enable preview with JDK 22 |
| Java 23 | Second Preview — JEP 482 | Must enable preview with JDK 23 |
| **Java 24** | **Third Preview — JEP 492** | `--enable-preview --release 24` when compiling with JDK 24; `--enable-preview` when running |
| **Java 25+** | **Standard — JEP 513** | Compile/run directly when source level is 25 or newer |

If you are using **JDK 24 specifically**, save the example in section 3.1 to `SafeDuringBaseConstruction.java` and run:

```bash
java --version
javac --enable-preview --release 24 SafeDuringBaseConstruction.java
java --enable-preview SafeDuringBaseConstruction
```

With JDK 25, that exact file can run without preview:

```bash
javac --release 25 SafeDuringBaseConstruction.java
java SafeDuringBaseConstruction
```

With JDK 26/27 or newer, choose `--release` according to the target API/source version supported by the compiler; code using this feature must have a source level of **at least 25** unless genuinely enabling JDK 24 preview. Do not use JDK 26 to try to "enable Java 24 preview" via `--release 24 --enable-preview`: preview is only supported for the compiler's current release.

**In real builds:** Maven/Gradle toolchain settings, IDE JDK, test-runner JDK, CI, and deployment runtime must align. When upgrading from JDK 24 to 25+, remove the preview flag **only after** verifying the code does not depend on any other preview feature. Compatibility testing cannot rely on a single `javac` invocation alone.

## 8. Testing to Prevent Regression of Uninitialized State

A small test suite should answer these questions:

| Test | Input/scenario | Expected behavior |
| --- | --- | --- |
| Early callback observes fields | `new DetailView("Report", 5)` | `render()` running from `BaseView` constructor sees `title="Report"`, `count=5` |
| String validation | `null`, `"   "` | Throws exception before invoking superclass constructor |
| Numeric validation | `count = -1` | Throws `IllegalArgumentException` |
| Class initializer | Subclass with `field = ...` at declaration | Confirm initializer is not treated as already run when superclass calls override |
| Multi-step override method | Override calls other methods or uses extra fields | Evaluate the entire field dependency graph, not just the obvious field |
| JDK upgrade | Build with JDK 24 preview and standard JDK 25/26/27 | Same business outcome, appropriate build flags per version |

If a test checks execution order via logs, record two moments: inside the superclass's early callback and after `new` returns. **Do not rely solely on field values after construction** to conclude the bug is gone; by then the fields have already been assigned and the dangerous window has passed.

### Self-Practice Exercises

1. **Diagnose:** why can a `final String name;` still be seen as `null` by an overridden method inside a superclass constructor?
2. **Fix:** replace a subclass assigning `name` after `super()` with a version assigning `this.name` before `super()`, using `Objects.requireNonNull`.
3. **Spot compile errors:** try calling `this.getName()`, `super.toString()`, or `this.name += "!"` in the prologue. Explain which rule each case violates.
4. **Spot logic errors:** declare `int x = 10;` while also assigning `this.x = input;` in the prologue, then predict the value after the constructor completes. From that, explain why blank `final` fields are preferred.
5. **Redesign:** if you control the superclass, propose a design that avoids calling overridable methods in the constructor and describe when calling that method is appropriate.
6. **Upgrade:** a JDK 24 project compiled with `--enable-preview` uses Flexible Constructor Bodies. When moving to JDK 25, what must change in source level, build configuration, and tests?

## 9. Misconceptions to Eliminate

- **“`super()` is always required to be the first statement.”** No longer true in Java 24 preview and Java 25+; a valid prologue may precede an explicit invocation.
- **“You can use `this` as a complete object before `super()`.”** False. **Simple assignment** to a field of the same class is a tightly bounded exception; you cannot arbitrarily read fields or call methods.
- **“`final` fields automatically hold their expected values in a superclass constructor.”** False. A `final` field can still be unassigned and will be observed with its default value if the superclass calls an override prematurely.
- **“Initializing a field at its declaration lets the superclass see its value.”** False. Subclass instance field initializers run after the superclass constructor.
- **“Flexible Constructor Bodies make calling overrides from a superclass constructor universally safe.”** False. It only helps prepare **a specific set of fields**; calling overridable methods from a superclass constructor still warrants careful design review.
- **“Preview must be enabled on every new JDK.”** False. The feature became **standard in Java 25**.
- **“Tests can be skipped if the demo prints the right values.”** False. You still need tests for nulls, boundary conditions, inheritance chains, and actual callback behavior.

## 10. Official Documentation Categorized by Version

- [OpenJDK JEP 492 — Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492): scope of the changes in JDK 24, especially field assignment before `super()`.
- [Oracle JDK 24 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/24/language/flexible-constructor-bodies.html): examples of superclass calling override, early construction context, and preview syntax.
- [Oracle JDK 24 — JLS Preview Specification](https://docs.oracle.com/en/java/javase/24/docs/specs/flexible-constructor-bodies-jls.html): details of constructor prologue/epilogue, assignment, and definite assignment rules.
- [OpenJDK JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): standardization from JDK 25.
- [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): confirms the **permanent** status of the feature from JDK 25.
- [Oracle JDK 26 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html): current usage without preview.
- [Java Language Specification §12.5 — Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5): principles of initialization order and dynamic dispatch during object construction.

**Lesson conclusion:** when a superclass constructor must invoke an overridden method, **pre-assigning the fields actually used by that method** via a valid prologue before `super()` prevents it from seeing uninitialized `null` or `0` values. However, when you control the superclass design, the preferred solution is **not calling overridable methods in constructors**. This ensures object lifecycle safety across both JDK 24 and newer JDKs.
