# Assigning Fields in an Early Construction Context and `this` Access Restrictions

> **Version context — updated 29/11/2026:** *Flexible Constructor Bodies* appeared in **Java 24** as **Third Preview** ([JEP 492](https://openjdk.org/jeps/492)). From **Java 25**, the feature became **official** under [JEP 513](https://openjdk.org/jeps/513) and remains present in newer JDKs. The main examples in this lesson use **JDK 25 LTS or newer**, without `--enable-preview`. Non-LTS Java 24 is mentioned only for syntax history, to avoid mistakenly applying preview instructions to current projects.

## 1. The Problem Flexible Constructor Bodies Solve

Before this feature was finalized, a constructor with an explicit `super(...)` or `this(...)` call had to place that call at the beginning of the constructor body. This made two things difficult:

- **Validating or normalizing parameters before calling the superclass constructor.** If data is invalid, we may want to fail early, before the superclass allocates resources or performs side effects.
- **Assigning certain subclass fields before the superclass constructor runs.** Cases where the superclass calls a method overridden by the subclass are especially prone to exposing fields that still hold default values. This is already a design pattern requiring caution, but early assignment can mitigate some risks in existing codebases.

From Java 25, a constructor can be written as:

```java
class Parent {
    Parent(int size) { }
}

class Child extends Parent {
    final int size;

    Child(int input) {
        if (input <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }
        int normalized = Math.min(input, 100);
        this.size = normalized;   // valid simple assignment to a field without an initializer
        super(normalized);        // invoke superclass constructor after preparation
    }
}
```

In this example, `this.size = normalized;` is a **conditional exception** to the rule restricting `this` during early construction. This **does not mean** the whole object is ready for reading fields or calling instance methods before `super(...)`.

### Learning Objectives

After this lesson, you will be able to:

1. Identify the **prologue**, **explicit constructor invocation**, **epilogue**, and **early construction context**.
2. Correctly write assignments to instance fields in an early construction context, including `final` fields without an initializer.
3. Distinguish **simple assignment `=`** from reading fields, compound assignments, the `++` operator, instance method calls, and `this`/`super` references.
4. Understand the execution order of the superclass constructor, field initializers, and subclass constructor body to verify actual behavior.
5. Choose the appropriate syntax, compiler configuration, and tests on current JDKs.

## 2. Where the Early Construction Context Lies

Example with an explicit `super(...)` call:

```java
Child(int input) {
    int checked = Math.max(1, input);  // prologue
    this.size = checked;              // prologue
    super(checked);                    // explicit constructor invocation
    System.out.println(this.size);    // epilogue
}
```

According to the **Java Language Specification (JLS) §8.8.7**, the *early construction context* includes:

- Statements **before** an explicit `super(...)` or `this(...)` constructor invocation, called the **prologue**.
- Expressions **inside the argument list** of that `super(...)` or `this(...)` invocation itself.

After the constructor invocation is the **epilogue**. In the epilogue, ordinary instance access rules apply, subject to visibility, definite assignment, and other Java rules.

| Part | Example | What is allowed |
|---|---|---|
| Prologue | `int x = input * 2;`, `if (...) throw ...;` | Validate, compute, declare local variables, call `static` methods or methods on **other** already-existing objects; certain **direct assignments** to fields of the class being constructed. |
| `super(...)` / `this(...)` arguments | `super(x);` | Use parameters, locals, and appropriate expressions; access to the current instance remains restricted. |
| Epilogue | `System.out.println(this.size);` | Can read fields, invoke instance methods, and use `this` according to ordinary Java rules. |

If a constructor **does not** explicitly write `super(...)`/`this(...)`, the compiler adds an implicit `super();` at the beginning (aside from special cases like `Object`); in that case, user-written statements belong to the epilogue. You cannot write a meaningful prologue, omit `super(...)`, and expect the compiler to insert the call at the end of the prologue.

A constructor body has **at most one** explicit constructor invocation, and by grammar it resides directly at the constructor body level, not inside `if`, `for`, or `try`. There is no `return` syntax to end a normally running constructor early in the prologue; to reject arguments in the prologue, you can `throw` an exception.

## 3. Valid Field Assignment Before `super(...)`: Exact Conditions

The key rule in **JLS 25 §6.5.6.1, §8.8.7, and §15.8.3**: you may assign using a **simple assignment** `=` to an **instance field declared in the same class whose constructor is running**, under these conditions:

1. The field declaration **has no initializer**, e.g., `int count;` or `final String code;`, rather than `int count = 0;`.
2. The assignment expression is not inside a **lambda** or the declaration of an **inner class** located within that class's early construction context.
3. It is an **assignment**, not an operation **reading the old value**: `count = newValue;` can be valid; `count++`, `count += 1`, and `int n = count;` are not.
4. All standard Java rules still apply, especially for `final` fields: they must be properly assigned on the required execution paths and not reassigned in violation of *definite assignment*.

Two styles that can be valid:

```java
class Valid extends Object {
    final int id;
    String name;

    Valid(int input, String rawName) {
        int checked = Math.max(1, input);
        this.id = checked;                // OK
        name = rawName.strip();           // OK: assigning a field of Valid itself
        super();
    }
}
```

Writing `this.id = ...` **does not imply permission to read or pass the `this` object**: here `this` merely serves as a field qualifier in a specification-permitted assignment. Both the form with `this.` and the form without `this.` must satisfy the conditions above.

### `final` Fields and Fields with Initializers

| Field declaration in current class | In prologue | Explanation |
|---|---|---|
| `final int id;` | `this.id = value;` **can be valid** | It is a *blank final* assigned with `=`; the compiler still checks every execution path. |
| `int id;` | `id = value;` **can be valid** | Has no field initializer, uses simple assignment. |
| `int id = 7;` | `id = value;` **invalid here** | The early assignment rule excludes fields **declared with an initializer**, even if not `final`. |
| `final int id = 7;` | `this.id = value;` **invalid** | The field already has an initializer and also cannot be reassigned as a blank final. |
| Field `inherited` from superclass | `parentCount = 3;` **invalid** | Cannot read/assign a superclass field under the exception reserved specifically for fields declared in the current class. |

If a field already has an initializer (e.g., `int retryCount = 1;`), adjust it **after** `super(...)`, or change the initialization design so early assignment is not needed. Do not remove initializers arbitrarily: initialization order and class invariants may change.

## 4. Forms of `this` Access Still Forbidden in the Prologue

**Core restriction:** before the `super(...)`/`this(...)` call finishes executing, the constructor body **must not observe or leak the current instance** through JLS-forbidden operations. An explicit `this` keyword is not the sole trigger: implicit instance access can also be forbidden.

Example illustrating compile-time errors (**do not combine these lines into a working example**):

```java
class Invalid extends Object {
    int value;

    Invalid(int input) {
        this.value = input;          // OK: simple assignment
        // int old = this.value;     // ERROR: reading field before super()
        // int old2 = value;         // ERROR: implicit field read
        // this.value++;            // ERROR: both reading and writing
        // value += 1;               // ERROR: compound assignment reads old value
        // System.out.println(this);// ERROR: leaking this
        // log();                    // ERROR: implicit instance method call
        // this.log();               // ERROR: explicit instance method call
        // Runnable r = this::log;   // ERROR: method reference bound to this
        super();
    }

    void log() { System.out.println(value); }
}
```

Specific restrictions:

- **Reading instance fields** of either the current class or superclass is forbidden, even immediately after `this.value = input;`.
- **Calling instance methods** like `validate()`, `this.validate()`, `hashCode()`, `toString()`, or method references like `this::validate` are forbidden. If a check does not need instance state, it can be written as a **`static` helper** or operate on parameters.
- **Using current `this` as a value** for `System.out.println(this)`, passing to callbacks, registering listeners, synchronizing `synchronized (this)`, etc., is invalid.
- **Using `super` to read fields/call methods** such as `super.value`, `super.hashCode()`, `super::toString` is invalid. The exception here is the **constructor invocation** syntax `super(...)`.
- **Instantiating an inner class that requires the current object as its enclosing instance**, such as `new Inner()` inside the constructor of the class enclosing `Inner`, is also restricted. Another object passed in as a parameter can be operated on under normal Java rules, since it is not the current instance.

### Lambdas and Inner Classes Are Not a Way Around the Checks

The rule forbidding early assignment inside expressions belonging to a lambda/inner class is part of the JLS; **do not defer `this.field` assignment into a callback to bypass the restriction**.

```java
class InvalidLambda {
    int value;

    InvalidLambda(int input) {
        // Runnable r = () -> { this.value = input; }; // ERROR in early context
        this.value = input;                            // OK when assigned directly
        super();
    }
}
```

A lambda that **does not capture the current instance**, computing only with parameters or local variables obeying capture rules, can be created in the prologue. For example, `java.util.function.IntUnaryOperator op = x -> x * 2;` is independent of `this`. Calling `static` methods or methods on **parameter objects** is also allowed as long as it does not inadvertently expose the current instance.

## 5. Initialization Order: Why Does Early Assignment Matter?

For an initialization path using an explicit `super(...)`, the conceptual order is:

```text
new Child(...)
    ↓
Instance fields start with default values (0, false, null...)
    ↓
Child's prologue executes, including valid field assignments
    ↓
Parent's constructor (and Parent's superclass chain) executes
    ↓
Child's field initializers / instance initializer blocks execute
    ↓
Child's epilogue executes
    ↓
Constructed Child object is returned
```

The full order with multiple inheritance levels and `this(...)` calls is more intricate, but **only after the parent constructor finishes** do the child's normal field/instance initializers run. Thus, a field with an initializer cannot substitute for early assignment before `super(...)`.

### Runnable Example: Assigning a Field Before the Parent Calls an Overridden Method

Create file **`EarlyFieldDemo.java`**:

```java
class Parent {
    Parent() {
        report(); // example illustrating calling an overridden method from a parent constructor
    }

    void report() { }
}

class Child extends Parent {
    final int id;                // blank final, no initializer

    Child(int rawId) {
        if (rawId <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        this.id = rawId;         // early assignment
        super();                // parent constructor now calls report()
    }

    @Override
    void report() {
        System.out.println("Parent observes child id = " + id);
    }
}

public class EarlyFieldDemo {
    public static void main(String[] args) {
        new Child(42);
    }
}
```

Compile and run from a terminal with **JDK 25 LTS or newer**:

```bash
java -version
javac --release 25 EarlyFieldDemo.java
java EarlyFieldDemo
```

Output:

```text
Parent observes child id = 42
```

If `Child`'s constructor let `super();` run first and only assigned `id = rawId;` afterward, `Parent.report()` would observe **`0`** — the default value of `int` — before `id` was assigned. That is why Java allows assigning a child field before `super(...)`.

> **Design limitation:** a superclass constructor **should not call overridable methods** unless there is a tightly controlled subclass contract. Even if `id` is assigned early, other fields with initializers or uninitialized portions of state may still not be ready. This feature helps when maintaining an existing hierarchy; it **does not eliminate** all risks of `this` escaping during construction.

## 6. Practical Pattern: Validating Input and Assigning `final` Before the Superclass

Suppose a superclass accepts a label to record an initialization event. The subclass wants to ensure data is valid before the superclass constructor begins.

Create file **`OrderDemo.java`**:

```java
import java.util.Objects;

class AuditBase {
    AuditBase(String category) {
        System.out.println("Create audit entry for " + category);
    }
}

class Order extends AuditBase {
    final String code;
    final int quantity;

    Order(String rawCode, int rawQuantity) {
        String normalized = Objects.requireNonNull(rawCode, "code").strip();
        if (normalized.isEmpty() || rawQuantity <= 0) {
            throw new IllegalArgumentException("Invalid order data");
        }

        this.code = normalized;     // write blank final in early context
        this.quantity = rawQuantity;
        super("order");             // runs only after valid checks and assignments
    }

    @Override
    public String toString() {
        return code + " x " + quantity;
    }
}

public class OrderDemo {
    public static void main(String[] args) {
        System.out.println(new Order("  A01  ", 3));
    }
}
```

Run:

```bash
javac --release 25 OrderDemo.java
java OrderDemo
```

Expected output:

```text
Create audit entry for order
A01 x 3
```

On invalid input, `Order` throws an exception **before calling the `AuditBase` constructor**. This is a useful difference from validating **after** `super(...)`: the superclass's work does not happen on data already known to be invalid.

Note: an exception terminates initialization, so constructor-calling code still needs application-level error handling. Do not place I/O, transactions, or unnecessary side effects in the prologue; prefer pure validation and simple computation to avoid partial state.

## 7. `this(...)`, Records, and Boundary Cases

### Calling Another Constructor in the Same Class

A prologue can also precede `this(...)`, but remember that `this(...)` **delegates** to a same-class constructor where fields are typically assigned. It is best to use the prologue to normalize arguments, **without pre-assigning a blank `final` that the target constructor will also assign**:

```java
class UserKey {
    final String value;

    UserKey(String raw) {
        String normalized = java.util.Objects.requireNonNull(raw).strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("empty key");
        }
        this(normalized, true);
    }

    UserKey(String normalized, boolean trusted) {
        this.value = normalized;
    }
}
```

Having a prologue **does not allow calling both `this(...)` and `super(...)` in the same constructor**, nor does it allow recursive `this(...)` cycles. Constructor invocations must still appear at their proper grammatical positions in Java.

### Records

For a record, the **canonical constructor** (including the compact form) follows its own rules and **does not explicitly call `super(...)`**. However, a **noncanonical constructor** can perform checks/computations and then use `this(...)` to call the canonical constructor:

```java
record Point(int x, int y) {
    Point(String csv) {
        String[] parts = csv.split(",");
        if (parts.length != 2) {
            throw new IllegalArgumentException("expected x,y");
        }
        int px = Integer.parseInt(parts[0].strip());
        int py = Integer.parseInt(parts[1].strip());
        this(px, py);
    }
}
```

This is an example of using a **prologue to normalize arguments**, not to directly assign record fields. Record component fields are initialized by the canonical constructor and cannot be arbitrarily assigned in a compact canonical constructor.

## 8. Valid vs. Invalid Comparison Table

Assume class `Child` has `int value;` declared without an initializer, currently **before `super();`**:

| Expression | Valid? | Explanation |
|---|---|---|
| `this.value = input;` | **Yes** | Simple assignment to a field of the current class without a field initializer. |
| `value = Math.max(0, input);` | **Yes** | Assignment via field name without `this.`; right-hand side uses only parameters and a `static` method. |
| `int tmp = input + 1;` | **Yes** | Local variable initialization, does not touch current instance state. |
| `if (input < 0) throw ...;` | **Yes** | Parameter validation, can prevent the superclass constructor from running. |
| `int old = value;` | **No** | Reads an instance field. |
| `this.value++;` / `value += 1;` | **No** | Reads the old value before writing. |
| `this.validate();` / `validate();` | **No** | Calls an instance method on the current instance. |
| `System.out.println(this);` | **No** | Passes the current instance before it is fully constructed. |
| `super.toString();` / `super.someField = 1;` | **No** | Accesses superclass instance members via `super` before the constructor invocation. |
| `this.initialized = true;` if declared `boolean initialized = false;` | **No** | Field has an initializer; excluded from the early assignment exception. |
| `Runnable r = () -> this.value = input;` | **No** | Assignment is nested inside a lambda in an early construction context. |
| `OtherValidator.check(input);` | **Yes if static** | Does not use the instance under construction. |

Remember: **compiling does not mean an initialization design is safe in every case**. If the right-hand side of an assignment invokes code with side effects or depends on external objects, you still must consider exceptions, concurrency, and invariants.

## 9. Upgrade and Testing Guide on Modern JDKs

| Environment | Status | How to compile | Notes |
|---|---|---|---|
| **JDK 24** | **JEP 492 — Third Preview** | When specifically testing JDK 24: `javac --enable-preview --release 24 ...`, run `java --enable-preview ...`. | Suitable only for historical compatibility testing or justified targets; do not treat preview syntax as a long-term production baseline. |
| **JDK 25 LTS** | **JEP 513 — Final** | `javac --release 25 ...`, run `java ...`. | Official syntax; suitable for learning and evaluating new applications when dependencies and patches support it. |
| **JDK 26, 27** | Feature remains **official** | Can use `--release 25` when targeting Java 25, or choose the target matching the committed runtime. | Always test on the actual runtime and read release notes when upgrading the JDK. |
| **Java 21 LTS** | **Lacks** Flexible Constructor Bodies | Cannot compile prologue syntax before `super(...)` with `--release 21`. | Move validation into a helper/`static` factory, or redesign the constructor in Java 21 syntax. |

For applications using inheritance, perform these checks:

1. **Compile with the exact target JDK**; verify `java -version`, `javac -version`, and `--release`. Do not unconditionally enable preview on JDK 25+.
2. **Test both valid and invalid inputs:** observe whether the superclass constructor runs when validation fails.
3. **Check every branch assigning a blank `final`:** the compiler enforces definite assignment, but business branches still need tests verifying the right values.
4. **Audit superclass constructors:** check whether they call overridden methods, register callbacks, or publish `this` too early; assigning one field early does not protect the whole object.
5. **Measure and test real upgrades:** changing JDKs can affect frameworks, reflection, serialization, or instrumentation; this language feature is independent of Java 24's virtual threads, AOT, or post-quantum cryptography improvements.

### Self-Check Questions

1. Why can `this.id = id;` be valid in a prologue, while `System.out.println(this.id);` is invalid?
2. Why does `int retries = 0;` at the field level cause `retries = input;` in the prologue to be forbidden, even though `retries` is not `final`?
3. When a superclass constructor calls an overridden method, what is the difference between assigning `id` **before** and **after** `super();`?
4. When delegating via `this(...)`, why can assigning the same `blank final` in both constructors cause an error?
5. Should a library that still supports Java 21 adopt prologue syntax before `super(...)` in code released for Java 21? State the alternative.

## 10. Official Sources for Verification

- [Oracle — Flexible Constructor Bodies, Java 25](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): describes prologue/epilogue, early construction context, examples assigning fields before `super(...)`, inner classes, and records.
- [Java Language Specification 25 — §8.8.7 Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7): constructor invocation position, early context scope, and syntax restrictions.
- [Java Language Specification 25 — §6.5.6.1 Simple Expression Names](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.5.6.1): simple assignment, fields without initializers, lambda/inner class restrictions, and inherited fields.
- [Java Language Specification 25 — §15.8.3 `this`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.8.3): restrictions on `this` in an early construction context and the exception for permitted field assignment.
- [OpenJDK — JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513): **official from Java 25**, the foundation for new code.
- [Oracle — Flexible Constructor Bodies, Java 26](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html): confirms the feature continues to apply on newer JDKs.
- [OpenJDK — JEP 492: Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492): historical context of **Java 24**, not to be used as a current preview contract.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): check JDK support lifecycles when choosing a runtime.

**Key takeaway:** An early construction context permits **validation, computation, and a limited simple-assignment exception** before `super(...)` or `this(...)`. For a field belonging to the current class **without a field initializer**, `this.field = ...` can be used; however, **you must not read fields, call instance methods, or expose `this`** while the object is not yet fully initialized. From **Java 25**, this is official syntax usable without preview flags on maintained JDKs.
