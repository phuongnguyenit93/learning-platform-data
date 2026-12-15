# Constraints When Applying to Inheritance, Nested Classes, and Record Constructors

**Flexible Constructor Bodies** is a language change finalized in **Java 25** via **JEP 513**. It allows writing statements **before** another constructor invocation using `super(...)` or `this(...)`; however, the current object is still in its initial construction stage. Therefore, the biggest benefit lies not in "doing everything before `super()`," but in the ability to **validate data, prepare arguments, and initialize selected fields in a controlled way** while preserving Java's safety guarantees.

This lesson belongs to the **Flexible Constructor Bodies** chapter of the **Java 25** program (`JAVA_VERSION_JAVA25`), focusing on three easily confused areas: **inheritance**, **nested classes**, and **record constructors**. The concepts and examples are based on Java Language Specification **SE 25** rules, without using old preview syntax from JEP 447/482/492 or legacy techniques. They are useful when modernizing Java code, designing object invariants, and evaluating a codebase during a JDK upgrade.

## 1. Distinguishing Prologue, Constructor Invocation, and Epilogue

In a constructor with an explicit invocation, Java 25 permits this structure:

```java
Child(Input input) {
    // Prologue: can validate/transform data.
    var prepared = prepare(input);

    // At most one constructor invocation at this body level.
    super(prepared);

    // Epilogue: finishes the remainder of Child.
    finishSetup();
}
```

The snippet above is a **structural template**, not a standalone compilable class: `prepare` should be a static method or logic not needing the current instance; `finishSetup()` is an instance call after `super(...)`. According to JLS §8.8.7, the part before `super(...)` or `this(...)` is the **prologue**; the part after is the **epilogue**. Both the prologue and expressions inside the constructor invocation belong to the **early construction context** of the class being created.

```mermaid
flowchart TD
    A["Receive constructor parameters"] --> B["Prologue: validate / prepare"]
    B --> C["this(...) or super(...)"]
    C --> D["Epilogue: operate on instance past constructor invocation"]
    B --> X{"Throw exception?"}
    X -->|Yes| Y["Halt construction, do not invoke target constructor"]
    X -->|No| C
```

If a constructor has **no** explicit invocation and is not `Object`, Java treats it as having `super();` at the beginning, making the statements in the body the epilogue. Never assume the compiler moves `super()` below all statements if the programmer omitted it.

| Rule | Practical Meaning |
| --- | --- |
| Statements allowed before `super(...)` or `this(...)` | Can validate and compute before transferring control |
| At most **one** constructor invocation per constructor body | Cannot have two `if/else` branches each calling `super(...)` |
| Cannot treat the current object as fully initialized in the prologue | Prohibits most field reads and `this` instance method calls |
| Cannot `return;` in the prologue | To reject input, use `throw`; the epilogue has its own rules |
| Can throw exceptions in the prologue | Fail fast before side effects that might arise from the parent constructor |
| `this(...)` and `super(...)` rules still apply | Cannot create constructor cycles or bypass access control |

**Key takeaway:** Java 25 changes where statements may be placed; it **does not** break object initialization order or parent constructor access rules.

## 2. Inheritance: Validating Before Calling the Parent Constructor

Before Java 25, code typically had to use a `static` method inside the arguments of `super(...)` to validate. Java 25 lets you express intent more clearly.

```java
// AccountDemo.java — Java 25
import java.util.Objects;

class NamedResource {
    private final String name;

    NamedResource(String name) {
        this.name = name;
        System.out.println("Parent created: " + name);
    }

    String name() {
        return name;
    }
}

final class CustomerAccount extends NamedResource {
    private final String region;

    CustomerAccount(String rawName, String rawRegion) {
        String normalizedName =
                Objects.requireNonNull(rawName, "name").trim();
        String normalizedRegion =
                Objects.requireNonNull(rawRegion, "region").trim();
        if (normalizedName.isBlank() || normalizedRegion.isBlank()) {
            throw new IllegalArgumentException("name/region must not be empty");
        }

        super(normalizedName);
        this.region = normalizedRegion;
    }

    String region() {
        return region;
    }
}

public class AccountDemo {
    public static void main(String[] args) {
        var account = new CustomerAccount("  An  ", " VN ");
        System.out.println(account.name() + " / " + account.region());
    }
}
```

```bash
javac --release 25 AccountDemo.java
java AccountDemo
```

Expected output:

```text
Parent created: An
An / VN
```

The calls `Objects.requireNonNull`, `trim()`, and `isBlank()` operate on **parameters or already-existing objects**, without touching the `this` under creation. `super(normalizedName)` invokes the parent constructor only **after** the data is valid. The `this.region` assignment follows it, so it belongs to the epilogue.

### When Validation Fails

```java
new CustomerAccount("   ", "VN");
```

This call throws `IllegalArgumentException` before `NamedResource(String)` runs. That is a practical advantage when the parent constructor performs expensive work, registers a resource, writes logs, or has other side effects. Still, **do not turn constructors into places for network calls or database writes**; object construction should have minimal, predictable side effects.

### Do Not Call `super()` Inside Conditional Branches

The following example is **invalid**:

```java
class Base {
    Base(int value) {}
}

class Broken extends Base {
    Broken(int value) {
        if (value > 0) {
            super(value); // INVALID: invocation inside if.
        } else {
            super(1);     // INVALID: invocation inside else.
        }
    }
}
```

The fix is to compute the argument first, then invoke **one** `super(...)` in the body:

```java
class Fixed extends Base {
    Fixed(int value) {
        int normalized = Math.max(1, value);
        super(normalized);
    }
}
```

A prologue may use `if` for validation, yet the **constructor invocation** does not become a branchable statement like an ordinary method call.

## 3. Inheritance: Early Construction Context Cannot Read `this`

Before crossing the constructor invocation, the emerging object has not reached a safe observable state. **Both the prologue and the argument expressions of `super(...)`/`this(...)` share these restrictions**.

| Syntax in the prologue | Valid? | Explanation |
| --- | --- | --- |
| `int n = argument + 1;` | Yes | Reads parameter/local |
| `if (argument < 0) throw ...;` | Yes | Fails fast without using instance |
| `String x = Objects.requireNonNull(arg);` | Yes | Calls static helper, operates on input object |
| `int x = STATIC_CONSTANT;` | Yes | Reads appropriate static member |
| `this.value = argument;` | **Conditionally** | Simple assignment to current class's field with no initializer, satisfying definite assignment |
| `this.value++` | No | Must read current field before incrementing |
| `int x = this.value;` | No | Reads object before `super` |
| `int x = value;` when `value` is an instance field | No | Omitting `this` does not make it valid |
| `validate();` if it is an instance method of the current class | No | Implicitly uses `this` |
| `this::validate` or `this.toString()` | No | References current instance |
| `super.check()` or `super.value` | No | Accesses superclass instance before initialization |
| `new StaticNested()` | Allowed | Does not need enclosing instance of current object |
| `new Inner()` if `Inner` is an inner class of the current class | No | Needs current object as enclosing instance |

**Intentionally invalid** example:

```java
class Parent {
    Parent(int x) {}
}

class IllegalUse extends Parent {
    int value;

    int transform(int n) {
        return n * 2;
    }

    IllegalUse(int input) {
        int old = value;             // INVALID: reading instance field.
        int next = transform(input); // INVALID: calling instance method.
        super(input);
    }
}
```

Fix using pure operations on inputs or a static helper:

```java
class LegalUse extends Parent {
    private final int value;

    private static int transform(int n) {
        return Math.multiplyExact(n, 2);
    }

    LegalUse(int input) {
        int prepared = transform(input);
        super(prepared);
        this.value = prepared;
    }

    int value() {
        return value;
    }
}
```

**Be careful:** not every method call in a prologue is safe. Calling an instance method on **a separately supplied object** differs from calling a method on **current `this`**; yet that method can still cause side effects. Beyond compiler validity, consider determinism, execution order, and exceptions in data-preparation code.

## 4. Field Assignment Before `super()` and the Risk of Virtual Dispatch

A notable addition in Java 25 is permitting **early assignment** to selected instance fields of **the class under initialization**. Typical motivation: a parent constructor invokes an overridable method, and that method observes the subclass field **before** the subclass epilogue runs.

```java
// EarlyFieldDemo.java
class BaseView {
    BaseView() {
        show(); // Virtual dispatch: may invoke subclass override.
    }

    void show() {
        System.out.println("Base");
    }
}

final class ConfiguredView extends BaseView {
    private final String label;

    ConfiguredView(String requestedLabel) {
        if (requestedLabel == null || requestedLabel.isBlank()) {
            throw new IllegalArgumentException("label must not be empty");
        }
        this.label = requestedLabel; // Assign blank final field before super.
        super();
    }

    @Override
    void show() {
        System.out.println(label);
    }
}

public class EarlyFieldDemo {
    public static void main(String[] args) {
        new ConfiguredView("READY");
    }
}
```

Expected output:

```text
READY
```

`label` is a **blank final instance field** of `ConfiguredView`: it has no initializer at its declaration and is assigned exactly once via a valid assignment before `super()`. This is **not** permission to read the field and process it or call `this.show()` in the prologue.

Important constraints:

1. Must be a JLS-permitted assignment to a field of **the current class**; cannot assign inherited fields via `super`.
2. Cannot early-assign a field that **already has an initializer** or violates definite assignment/`final` rules.
3. Cannot read that field to compute new values before the constructor invocation, even if just assigned.
4. Cannot let `this` escape by passing the instance to callbacks or registries in the prologue.
5. If a parent constructor calls an overridable method, the design remains risky whenever the method depends on **multiple unready fields** or the object can leak externally.

**Design recommendation:** even though early assignment helps handle certain existing class hierarchies, the better solution in many cases is for **parent constructors not to call overridable methods**. Avoid virtual dispatch while the object is incomplete and design simple, immutable class invariants whenever possible.

## 5. Multi-Level Inheritance and `this(...)` Chains

A class can have multiple constructors; a prologue before `this(...)` helps prepare arguments for the target constructor instead of forcing code into a tangled expression:

```java
// JobDemo.java
import java.util.Objects;

class Job {
    private final String name;
    private final int retries;

    Job(String userInput) {
        String name = Objects.requireNonNull(userInput).trim();
        if (name.isBlank()) {
            throw new IllegalArgumentException("Invalid job name");
        }
        this(name, 3);
    }

    Job(String name, int retries) {
        if (retries < 0) {
            throw new IllegalArgumentException("retries must be non-negative");
        }
        super();
        this.name = name;
        this.retries = retries;
    }

    String describe() {
        return name + ":" + retries;
    }
}

public class JobDemo {
    public static void main(String[] args) {
        System.out.println(new Job(" import-report ").describe());
    }
}
```

Output:

```text
import-report:3
```

`this(name, 3)` hands actual initialization over to the target constructor. The object is not "initialized twice," and the target constructor must still enforce its own invariants. **Do not create direct or indirect `this(...)` cycles**; the compiler will reject them. When multiple overloads perform validation, clearly decide which checks belong centrally in the target constructor to avoid duplication.

Note: if a constructor is going to **delegate via `this(...)`**, do not arbitrarily early-assign blank final fields that the target constructor also intends to initialize; doing so can violate definite assignment or the initialization contract. Prefer preparing **local variables** and passing them as arguments to the target constructor.

### Order of Side Effects in a Hierarchy

```text
new Child(args)
  1. Prepare Child arguments, if any
  2. Execute Child's prologue
  3. Execute Child's constructor invocation
       - parent constructor may have its own prologue
       - constructors execute in inheritance order
  4. Execute remaining parts of Child per JLS rules
```

In practice, field initializers and instance initializer blocks also run in the language-defined order. If a class combines `this(...)` chaining and field initializers, do not infer from this simplified outline that initializers run once per **overload**. Write tests measuring order when constructors have side effects, and read JLS §12.5 for exact details.

## 6. Nested Classes: Distinguishing Current Object from Enclosing Object

For a **non-static inner class**, Java maintains a reference to its **enclosing instance**. Inside the inner class's constructor, `this` refers to the **inner** object being created; `Outer.this` refers to the already-existing **outer object**.

Consequently, operations on `Outer.this` can be valid inside the early construction context of an **inner class**, provided they do not violate other constraints:

```java
// OuterDemo.java
class Workspace {
    private int openedSessions = 0;

    void recordOpen() {
        openedSessions++;
    }

    class Session {
        private final int sessionId;

        Session(int sessionId) {
            if (sessionId <= 0) {
                throw new IllegalArgumentException("ID must be positive");
            }
            Workspace.this.recordOpen(); // Calls on existing Outer.
            super();
            this.sessionId = sessionId;
        }

        int id() {
            return sessionId;
        }
    }

    Session open(int id) {
        return new Session(id);
    }

    int opened() {
        return openedSessions;
    }
}

public class OuterDemo {
    public static void main(String[] args) {
        var workspace = new Workspace();
        var session = workspace.open(42);
        System.out.println(session.id() + " / " + workspace.opened());
    }
}
```

Output:

```text
42 / 1
```

Because `Workspace.this` already exists, `Workspace.this.recordOpen()` does not use the **current `Session` instance**. This is a subtle yet crucial distinction in *early construction context* rules: not every expression containing `this` is prohibited; what matters is **which object is being referenced**.

**Downside:** in the prologue, if you increment `openedSessions` and then `super()` or a later step in the constructor fails, the outer counter has already incremented even though `Session` was never created. In real applications, it is usually better to record completion **after the constructor succeeds** (for example, in the `open()` factory method) rather than mutating outer state in the prologue.

### Attempting to Instantiate an Inner Class of the Current Object Before `super()`

The following example **does not compile**:

```java
class BadContainer {
    class Item {}

    BadContainer() {
        new Item(); // INVALID: requires incompletely initialized BadContainer.this.
        super();
    }
}
```

In `BadContainer()`, the expression `new Item()` requires `BadContainer.this` itself as its enclosing instance. However, that is the current object in an early construction context, so it is prohibited.

**Valid alternative:** use a local object unattached to the current instance, or a static nested class when preparation logic does not need outer state:

```java
class GoodContainer {
    static class Validator {
        static String normalize(String raw) {
            return java.util.Objects.requireNonNull(raw).trim();
        }
    }

    private final String key;

    GoodContainer(String raw) {
        String normalized = Validator.normalize(raw);
        if (normalized.isBlank()) {
            throw new IllegalArgumentException("key is empty");
        }
        super();
        this.key = normalized;
    }

    String key() {
        return key;
    }
}
```

Here `Validator` is a **static nested class**, requiring no enclosing object. Safety comes from **not referencing the current instance**, not merely from the type being called "nested."

## 7. Qualified Superclass Constructor Invocation When Extending an Inner Class

When **the superclass is an inner class** of another object, the parent constructor invocation may need to specify the enclosing instance explicitly via `enclosing.super(...)`.

```java
// QualifiedSuperDemo.java
import java.util.Objects;

class Outer {
    class Base {
        private final int value;

        Base(int value) {
            this.value = value;
        }

        int value() {
            return value;
        }
    }
}

class Derived extends Outer.Base {
    Derived(Outer enclosing, int rawValue) {
        Outer checked = Objects.requireNonNull(enclosing, "enclosing");
        if (rawValue < 0) {
            throw new IllegalArgumentException("rawValue is negative");
        }
        checked.super(rawValue); // Explicitly specifies Base's enclosing instance.
    }
}

public class QualifiedSuperDemo {
    public static void main(String[] args) {
        var instance = new Derived(new Outer(), 5);
        System.out.println(instance.value());
    }
}
```

Expected output:

```text
5
```

Validating `enclosing` and `rawValue` before `checked.super(rawValue)` is allowed because it uses existing objects and parameters. The **qualified `super`** syntax still obeys JLS requirements: the superclass must actually be an inner class with the matching enclosing type, and the expression before `.super` must be of a compatible type and accessible.

**Do not confuse:** `checked.super(rawValue)` is a **special constructor invocation**, not an arbitrary call to a method `super.foo()`. Calling superclass instance methods via `super` in the prologue remains invalid.

## 8. Static Nested Classes, Local Classes, and Lambdas: They Do Not Legitimize `this`

| Case | Relationship to Current Object in Prologue | Usage Guidance |
| --- | --- | --- |
| `static class Helper` nested in current class | Does not need enclosing instance | Use static helper to validate/normalize |
| Non-static `class Inner` belonging to current class | Needs current class instance | Do not instantiate it in the outer's prologue |
| `Outer.this` inside inner class constructor | Is the enclosing instance, **distinct from current inner instance** | Accessible, though avoid premature side effects |
| Local variable `String validated` | Unconnected to uninitialized instance | Safe for preparing arguments |
| Lambda or method reference capturing current `this` | Leaks object out of early context | Do not use to bypass constraints |
| Local class depending on outer/current instance | Depends on creation context and captures | Be careful: declaring inside prologue does not make instance captures valid |

**Intentionally invalid** example because the lambda references the current instance:

```java
class BadCallback {
    private String name;

    BadCallback(String name) {
        Runnable callback = () -> System.out.println(this.name);
        // INVALID: callback uses current this in early context.
        super();
        this.name = name;
    }
}
```

If an independent callback is needed, capture **local data**:

```java
class SafeCallback {
    private final String name;

    SafeCallback(String rawName) {
        String normalized = java.util.Objects.requireNonNull(rawName).trim();
        Runnable reportInput = () -> System.out.println(normalized);
        // reportInput does not capture current this.
        super();
        this.name = normalized;
        reportInput.run();
    }
}
```

This example illustrates the boundary, not a recommendation to build callbacks solely to print logs. The general rule is **never pass an incompletely constructed current object into lambdas, threads, event buses, or registries**.

## 9. Records: Distinguishing Canonical, Compact, and Non-Canonical Constructors

A record is an immutable class modeled around **record components** and is **implicitly `final`**, so it cannot have subclasses like `class X extends SomeRecord`. Records directly extend `java.lang.Record`; developers **cannot** arbitrarily call `super(...)` to initialize a record.

Three important constructor forms:

| Record Constructor Kind | How to Recognize | Constructor Invocation Rules |
| --- | --- | --- |
| **Normal canonical constructor** | Parameter list matching components, e.g., `Point(int x, int y)` | **Must not** contain explicit `super(...)` or `this(...)`; must initialize component fields |
| **Compact canonical constructor** | `Point { ... }`, no parameter list written | **Must not** contain explicit constructor invocation; must not directly assign component fields |
| **Non-canonical (auxiliary) constructor** | Parameter list differing from canonical, e.g., `Point(String csv)` | **Must** contain `this(...)` to another constructor of the same record; Java 25 permits a prologue before this call |

Much confusion comes from seeing **flexible constructors** and assuming every record constructor kind can call `super(...)`. **That is false**: records have their own rules, and JEP 513's most direct benefit for records is **preparing data before `this(...)` in non-canonical constructors**.

## 10. Compact Canonical Constructor: Validating and Normalizing Components

This is typically the best-suited constructor form for record data:

```java
// EmailDemo.java
import java.util.Locale;
import java.util.Objects;

record EmailAddress(String value) {
    EmailAddress {
        value = Objects.requireNonNull(value, "email")
                .trim()
                .toLowerCase(Locale.ROOT);
        if (!value.contains("@") || value.startsWith("@")
                || value.endsWith("@")) {
            throw new IllegalArgumentException("invalid email");
        }
    }
}

public class EmailDemo {
    public static void main(String[] args) {
        System.out.println(new EmailAddress("  HELLO@EXAMPLE.ORG "));
    }
}
```

Expected output:

```text
EmailAddress[value=hello@example.org]
```

In `EmailAddress { ... }`, the name `value` is the **implicit parameter**, **not** the component field. The compiler automatically assigns the component field from the parameter's value once the compact constructor body completes normally.

**Do not write**:

```java
record BadEmail(String value) {
    BadEmail {
        this.value = value.trim(); // INVALID: compact constructor forbids assigning component fields.
    }
}
```

**And also do not write**:

```java
record BadPoint(int x, int y) {
    BadPoint {
        super(); // INVALID: compact canonical constructor has no explicit invocation.
    }
}
```

Even after Java 25, the purpose of a compact canonical constructor remains **validating and normalizing parameters**, letting the compiler handle field assignments. Use real email validation (per protocol/application requirements) in production: the `contains("@")` check above is merely simple syntax illustration.

## 11. Normal Canonical Constructor: Must Still Assign All Fields

When direct control over field assignment is needed, use a canonical constructor with the full parameter list:

```java
// Rectangle.java
record Rectangle(int width, int height) {
    Rectangle(int width, int height) {
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("Sides must be positive");
        }
        this.width = width;
        this.height = height;
    }
}
```

In a **normal canonical constructor**, core record rules remain unchanged:

- Parameters match the names and types of record components.
- Cannot declare arbitrary `throws` clauses or be a generic constructor incompatible with canonical rules.
- Cannot write explicit `this(...)` or `super(...)`.
- Must ensure valid initialization of component fields.

JEP 513 **does not** lift these obligations. Record constructors cannot be turned into arbitrary class inheritance mechanisms; if an object has a complex lifecycle, reconsider choosing a record vs. a regular class.

## 12. Non-Canonical Record Constructors: Direct Application of JEP 513

With an auxiliary constructor, we can validate input, parse, and use **local variables** before calling the canonical constructor:

```java
// DimensionsDemo.java — Java 25
import java.util.Objects;

record Dimensions(int width, int height) {
    Dimensions {
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("Dimensions must be positive");
        }
    }

    Dimensions(String text) {
        String normalized = Objects.requireNonNull(text).trim();
        String[] parts = normalized.split("x", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException("Use WIDTHxHEIGHT format");
        }

        int width = Integer.parseInt(parts[0].trim());
        int height = Integer.parseInt(parts[1].trim());
        this(width, height);
    }
}

public class DimensionsDemo {
    public static void main(String[] args) {
        System.out.println(new Dimensions(" 640 x 480 "));
    }
}
```

```bash
javac --release 25 DimensionsDemo.java
java DimensionsDemo
```

Output:

```text
Dimensions[width=640, height=480]
```

Execution flow:

```mermaid
flowchart LR
    A["Dimensions(String)"] --> B["parse + validate syntax"]
    B --> C["this(width,height)"]
    C --> D["Compact canonical constructor"]
    D --> E["Check width/height > 0"]
    E --> F["Compiler assigns fields"]
    F --> G["Dimensions complete"]
```

**You must not** let an auxiliary constructor assign `this.width` and `this.height` itself while omitting `this(...)`, because records require every non-canonical constructor to **delegate** to another constructor of the same record. Even though Java 25 allows multiple preparation statements beforehand, the `this(...)` call remains **mandatory** and cannot be placed inside `if` or `try` like an ordinary method call.

### Invalid Example: Auxiliary Constructor Not Delegating

```java
record BrokenDimensions(int width, int height) {
    BrokenDimensions(String input) {
        int parsed = Integer.parseInt(input);
        // INVALID: missing this(parsed, parsed).
    }
}
```

Fix:

```java
record Square(int width, int height) {
    Square(String input) {
        int side = Integer.parseInt(input);
        this(side, side);
    }
}
```

Key point: the compiler verifies that **every normal completion path** of an auxiliary constructor transfers control through a valid constructor invocation per constructor invocation syntax. There is no "automatic component field assignment like compact canonical" for non-canonical constructors.

## 13. When Not to Apply Flexible Constructor Bodies

JEP 513 improves readability and early validation, yet not every preparation task belongs before `super(...)`:

| Scenario | Risk | Better Alternative |
| --- | --- | --- |
| Making HTTP or database calls before `super(...)` | Side effects even when object creation fails | Factory/service or separate resource creation step |
| Publishing events to a queue in the prologue | Object or workflow is incomplete | Publish only after invariants hold, in business layer |
| Capturing `this` in a lambda/callback | Escapes object under construction; compiler may reject | Capture local input or defer until after construction |
| Reading a subclass field in the prologue | Prohibited by early construction context | Use constructor parameters/locals and pure transforms |
| Parent constructor calls an overridden method | Observes incomplete subclass | Design parent not to call overridable methods; early-assign fields only with good reason |
| Placing `super(...)` inside `if/while/try` | Invalid constructor invocation syntax | Prepare arguments, then make one direct invocation |
| Using `super(...)` in a canonical record constructor | Violates record rules | Compact/normal canonical and auxiliary `this(...)` |
| Using a private inner helper requiring unready `Outer.this` | Enclosing object is not finished | Static nested helper, top-level helper, or local values |

### Reusable Design Guidelines

1. **Validate parameters early** with code independent of the current object.
2. **Normalize into local variables** and pass those variables to the constructor invocation.
3. Maintain a **single source of invariants**: avoid having two constructors accept conflicting rules.
4. If early-assigning a blank final field before `super`, prove it is a proper **single assignment** and does not mask an unsafe parent design.
5. For nested classes, clearly distinguish the **current object** from the **enclosing object**.
6. For records, distinguish **compact canonical** from **non-canonical delegation** before modifying code.
7. Compile on **JDK 25 or higher** and align source/target levels; do not expect the new syntax to work under `--release 21`.

## 14. Classifying Common Compile Errors

| Error / symptom | Common Cause | Resolution |
| --- | --- | --- |
| Compiler expects `super()` first | Older toolchain/source level | Check `javac --version` and `--release 25` |
| `cannot reference this before supertype constructor has been called` | Reading/exposing current object in prologue | Use parameters/locals/static helpers, or move to epilogue |
| `cannot reference super before supertype constructor has been called` | Calling member on `super` too early | Call only after constructor invocation |
| `constructor invocation must be ...` | Placed `super(...)` in `if` or multiple calls in one body | One explicit invocation at the right body level |
| `variable ... might already have been assigned` | Assigning a blank final field twice or in invalid branch | Design single assignment; avoid mixing with initializers |
| `cannot assign a value to final variable` | Assigning to record field / already initialized field | Adjust parameter in compact record or proper canonical field assignment |
| `non-canonical constructor must delegate to another constructor` | Auxiliary record constructor missing `this(...)` | Validate and then delegate to canonical constructor |
| `constructor call is recursive` | Two `this(...)` overloads invoke each other in a loop | Choose a root constructor and an acyclic delegation chain |
| Compiler rejects `Outer.this` | Not inside an inner class or invalid enclosing object | Review nested class structure and reference scope |
| Unexpected value when parent constructor calls override | Dynamic dispatch while subclass is incomplete | Do not call overridden methods in parent constructor, or test allowed early assignment |

**Do not rely blindly on exact error messages:** diagnostic wording varies across compilers, JDKs, and IDEs. Use the JLS and a minimal test case to explain the **rule** rather than merely copying text from a single `javac` version.

## 15. Practice Exercises and Testing

### Exercise A — Inheritance and Validation Before Calling the Parent

Create `ValidatedOrder.java` with an `OrderBase` class accepting a normalized order code. The subclass `ValidatedOrder` takes a raw string, trims whitespace, rejects blanks, checks format, and only then calls `super(code)`.

Requirements:

- Do not call instance methods in the prologue.
- Test with `" ORD-001 "` and `"   "`.
- Prove via a counter in a **test harness** that the parent constructor is never called on invalid input.
- Explain why `return;` cannot replace `throw` in the prologue.

### Exercise B — Assigning a Blank Final Field Before `super()`

Build a superclass whose constructor calls an overridable `show()` method, and a subclass with a blank final field `label`. Compare two approaches:

1. `super(); this.label = label;`.
2. `this.label = label; super();` on JDK 25.

Record the outputs and explain **why** the observed values differ when the superclass invokes the overridden method. Finally, redesign the superclass **not** to call overridable methods from its constructor and analyze why that is more reliable long term.

### Exercise C — Inner Classes and Enclosing Instances

Create `Workspace` containing `Session` (an inner class). Inside `Session`'s constructor, try:

- `Workspace.this.recordOpen()` before `super()`.
- `this.toString()` before `super()`.
- `new Helper()` where `Helper` is a static nested class of `Workspace`.
- Creating `new Item()` in the prologue of **`Workspace`'s own constructor**, where `Item` is an inner class.

Predict which cases compile, which fail, and warn about **side effects when an inner constructor fails**.

### Exercise D — Three Kinds of Record Constructors

Use `Dimensions` from Section 12. Perform:

1. A compact canonical constructor checking both dimensions are positive.
2. A non-canonical constructor taking `"800x600"`, parsing in the prologue, and calling `this(width, height)`.
3. Test `"abc"`, `"0x600"`, and `null`.
4. Intentionally add `super()` to the compact canonical constructor to observe the compiler error; then remove it.
5. Switch to a normal canonical constructor and perform proper direct field assignments.

Explain **why an auxiliary constructor cannot initialize fields directly**, while a compact constructor **cannot assign component fields directly**.

### JUnit 5 Test Example

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class DimensionsTest {
    @Test
    void parsesThroughAuxiliaryConstructor() {
        var result = new Dimensions(" 800 x 600 ");
        assertEquals(800, result.width());
        assertEquals(600, result.height());
    }

    @Test
    void rejectsInvalidDimensions() {
        assertThrows(IllegalArgumentException.class,
                () -> new Dimensions("0x600"));
        assertThrows(IllegalArgumentException.class,
                () -> new Dimensions("abc"));
    }

    @Test
    void rejectsNullInput() {
        assertThrows(NullPointerException.class,
                () -> new Dimensions((String) null));
    }
}
```

This test example is written for **record `Dimensions` in Section 12** in a project with a JUnit 5 dependency. It is not a test executed during the authoring of this lesson.

### Evaluation Checklist

| Criterion | How to Prove |
| --- | --- |
| Uses only final Java 25 syntax | `javac --release 25`; no `--enable-preview` |
| Understands prologue/epilogue | Points out `super()/this()` boundary in every example |
| No early construction context violations | Triggers/fixes errors accessing `this`, `super`, and instance methods |
| Safe inheritance | Validates before parent constructor, recognizes virtual dispatch risks |
| Proper nested class usage | Distinguishes `Outer.this` from inner `this`, uses static nested helpers |
| Proper record usage | Compact/normal canonical and non-canonical `this(...)` |
| Tests invalid inputs | Null, blank, invalid numbers, exception timing |
| Avoids hard-to-recover side effects | Reviews callbacks, logs, database/I/O in prologues |

## 16. References

- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): official status in Java 25, motivation, examples, and inheritance cases.
- [Oracle Java 25 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): early construction context, field assignments, inner classes, and records.
- [JLS Java SE 25 §8.8.7 — Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7): prologue, epilogue, and implicit super.
- [JLS Java SE 25 §8.8.7.1 — Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7.1): `this(...)`, `super(...)`, qualified super, and invocation limits.
- [JLS Java SE 25 §8.1.3 — Inner Classes and Enclosing Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.3): nested/inner classes and enclosing objects.
- [JLS Java SE 25 §8.10.4 — Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4): canonical, compact, and non-canonical constructors.
- [JLS Java SE 25 §12.5 — Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5): initialization order, constructor delegation, and initializers.

**Conclusion:** Flexible Constructor Bodies in Java 25 allow **validating and preparing inputs before `super(...)` or `this(...)`**, while still protecting an incompletely constructed object via **early construction context** rules. For **inheritance**, do not read/call the current instance prematurely and assign fields only under strict conditions; for **nested classes**, distinguish the current inner object from its enclosing instance; for **records**, respect the differences among canonical, compact, and auxiliary constructors. This is a modern technique for making constructors clearer and safer, not a reason to increase side effects or bypass system invariants.
