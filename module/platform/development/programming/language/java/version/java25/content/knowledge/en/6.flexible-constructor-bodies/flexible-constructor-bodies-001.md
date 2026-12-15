# Purpose and Official Status of Flexible Constructor Bodies in Java 25

## 1. The Problem Solved: Why Perform Work Before `super(...)`?

In Java, a subclass object consists of the state of its superclasses and the subclass itself. When creating an object, **the superclass constructor must be executed during initialization**, yet the rules on statement ordering previously made parameter validation, data computation, or initial state preparation awkward to read.

Before **flexible constructor bodies** were finalized, an explicit `super(...)` or `this(...)` invocation had to be the first statement in the constructor body. For example, the following intent is reasonable, yet **invalid at older Java source levels**:

```java
// Illustrates a historical limitation, not how to write code for older JDKs.
class DocumentBase {
    DocumentBase(String name) {
        System.out.println("Received name: " + name);
    }
}

class NamedDocument extends DocumentBase {
    NamedDocument(String rawName) {
        if (rawName == null || rawName.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        String normalized = rawName.strip();
        super(normalized); // Valid only with flexible constructor bodies
    }
}
```

Older workarounds typically stuffed conditions and calculations into the arguments of `super(...)`, added `static` helper methods, or pushed part of the validation down into the superclass constructor. That easily caused code duplication, produced confusing error messages, and hindered a clean separation between **input validation** and **initialization delegation**.

In **Java 25**, JEP 513 allows a group of statements to appear **before** an explicit constructor invocation while preserving the safety rules of object initialization. Thus, the example above becomes valid as long as it obeys the restrictions on an incompletely initialized object.

This lesson belongs to the **Flexible Constructor Bodies** chapter of the **JAVA_VERSION_JAVA25** module. The content focuses on the meaning, official status, initialization semantics, and practical scope of the feature. Other capabilities in Java 25 such as compact source files, module imports, `ScopedValue`, the Key Derivation Function API, AOT cache, and JFR are related topics across the module, **not prerequisites for using flexible constructors**.

**Learning objectives:**

1. Distinguish the **prologue**, the `super(...)`/`this(...)` invocation, and the **epilogue**.
2. Know what Java 25 standardized, without confusing it with historical previews.
3. Identify valid operations in an **early construction context** and prohibited cases.
4. Explain why Java 25 allows assigning certain fields before the superclass constructor, but forbids arbitrarily reading or calling instance members.
5. Design tests to verify initialization order and input errors; choose when to use or avoid this style.

## 2. Official Language Status in Java 25

**JEP 513 — Flexible Constructor Bodies** became a **permanent (official)** feature in **Java SE 25**. It is no longer a preview feature when compiling with the Java 25 toolchain at Java 25 source level. The feature went through preview rounds in Java 22, 23, and 24, so when learning Java 25 you should consult **JEP 513 and the Java Language Specification (JLS) SE 25**, rather than treating the limits or syntax of the earliest preview releases as the current rules.

| Question | Answer for Java 25 |
| --- | --- |
| Can statements be written before `super(...)`? | **Yes**, subject to early construction context limits. |
| Can statements be written before `this(...)`? | **Yes**, subject to the corresponding limits. |
| Is `--enable-preview` required for JEP 513? | **No** on Java 25. |
| Can a constructor still have at most one explicit constructor invocation? | **Yes**. |
| Can an explicit `super()` be omitted when appropriate? | **Yes**; the implicit `super()` mechanism still exists if no explicit constructor invocation is written. |
| Can any instance field be read before `super`? | **No**. |
| Can certain fields of the current class be initialized early? | **Yes**, following allowed assignment rules, especially blank fields without an initializer. |
| Can an instance method of the current object be called before `super`? | **No**. |
| Can a constructor use `return;` directly? | **Yes in the epilogue**, but **not in the prologue**; `return` with a value is always prohibited in constructors. |
| Can an older JDK compile this syntax by adding an import? | **No**; a supporting source level must be used. |

Note that **"official in Java 25" does not mean every module running on Java 17/21 can compile it**. A library that must maintain compatibility with `--release 17` or `--release 21` must keep the corresponding source syntax, even if the CI machine has JDK 25 installed.

### 2.1. Authoritative Sources

- [OpenJDK JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): motivation, scope, and finalized status.
- [Oracle Java SE 25 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): examples, early construction context, and field assignment cases.
- [Oracle Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms the feature is permanent in Java 25.
- [JLS SE 25 §8.8.7 — Constructor Body and §8.8.7.1 — Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7): prologue/epilogue structure and restrictions.
- [JLS SE 25 §12.5 — Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5): execution order when creating objects.
- [JLS SE 25 §14.17 — The return Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.17): distinguishes `return;` prohibited in the prologue from `return;` allowed in the epilogue; `return` with a value is prohibited in constructors.

In the examples below, `java` and `javac` are assumed to be **JDK 25**. We avoid obsolete techniques used solely to work around old rules, and avoid APIs removed from Java 25.

## 3. Constructor Structure: Prologue and Epilogue

For a constructor with an explicit invocation of another constructor, Java 25 allows expressing the constructor body as follows:

```java
class Child extends Parent {
    Child(int raw) {
        // 1. Prologue: compute, validate, and assign early within allowed bounds
        int normalized = Math.max(raw, 0);

        // 2. Explicit constructor invocation
        super(normalized);

        // 3. Epilogue: after the superclass constructor and appropriate initializers
        //    have run, the instance can be used as normal
        System.out.println("Child initialized");
    }
}
```

`Parent` is a class with a constructor taking an `int`, assumed in this skeleton. This is an **illustrative syntax outline**, not a complete standalone file. To compile, define `Parent` and the necessary classes as shown in the complete examples that follow.

- **Prologue:** the `BlockStatements` preceding the explicit constructor invocation; it may be empty.
- **Explicit constructor invocation:** `super(...)` invokes a constructor of the direct superclass, whereas `this(...)` delegates to another constructor of the same class.
- **Epilogue:** the statements following that invocation; for a constructor without an explicit invocation, the code in the body is treated as the epilogue, with an implicit `super()` beforehand (except for the special case of `Object`).

```mermaid
flowchart TD
    A["Allocate object; fields receive default values"] --> B["Assign constructor arguments"]
    B --> C{"Has explicit super(...) / this(...)?"}
    C -->|"Yes"| D["Run prologue (early construction context)"]
    D --> E["Invoke target constructor and evaluate arguments"]
    C -->|"No"| F["Invoke implicit super() when appropriate"]
    E --> G{"Invocation kind"}
    G -->|"super(...)"| H["Initialize superclass, then run instance initializers of current class"]
    G -->|"this(...)"| I["Run another constructor in same class; do not repeat initializers"]
    F --> H
    H --> J["Run epilogue of current constructor"]
    I --> J
```

The diagram above summarizes the execution flow of **a single invoked constructor**; a `this(...)` chain may involve multiple recursive steps, and only the constructor that reaches `super(...)` triggers superclass initialization together with the current class's initializers. To reason about complex cases, rely on the algorithm in JLS §12.5.

### 3.1. The Most Important Difference from the Old Rules

Previously, code written before `super(...)` could primarily appear only **inside the argument expressions** of the constructor invocation, such as `super(validate(raw))`. Now, that code can consist of **multiple statements** including local variable declarations, branching, computations, and throwing exceptions, as long as they are valid in an early construction context.

Complete example:

```java
// ValidatedAccount.java
class Account {
    final String owner;

    Account(String owner) {
        this.owner = owner;
    }
}

public class ValidatedAccount extends Account {
    public ValidatedAccount(String rawOwner) {
        if (rawOwner == null) {
            throw new IllegalArgumentException("owner cannot be null");
        }

        String owner = rawOwner.strip();

        if (owner.isEmpty()) {
            throw new IllegalArgumentException("owner cannot be empty");
        }

        super(owner);
    }

    public static void main(String[] args) {
        ValidatedAccount account = new ValidatedAccount("  Lan  ");
        System.out.println(account.owner);
    }
}
```

Compile and run:

```bash
javac ValidatedAccount.java
java ValidatedAccount
```

Output:

```text
Lan
```

In the prologue, the code operates only on the **constructor parameter** `rawOwner`, the local variable `owner`, and methods whose receiver is *another* already-existing object (`rawOwner.strip()`). It does not read from or call methods on the **incompletely initialized `ValidatedAccount` object**.

### 3.2. What Are the Benefits of Fail-Fast Validation?

If `rawOwner` is an empty string, the constructor terminates right in the prologue **without calling `Account(String)`**. This prevents the superclass constructor from performing side effects or throwing confusing errors before the subclass can check its own preconditions.

However, **the prologue does not automatically make initialization transactional or side-effect-free**. If the prologue writes to a file, updates a database, or registers a callback and then throws an exception, those side effects can still occur. In production, prefer pure code for validation and normalization, avoiding network calls or external resources during construction.

## 4. Early Construction Context: What Can and Cannot Be Done?

An **early construction context** is the region consisting of the prologue and the expressions inside an explicit constructor invocation. This region runs before the current object can be used as an instance whose superclass initialization has completed. Java 25 permits useful computation here, yet **forbids arbitrary access to the object under construction**.

| Operation in the prologue | Valid? | Reason |
| --- | --- | --- |
| Parameter checks, `if`, `throw` | **Yes** | Does not require instance state |
| Local variable declarations, `String` conversions, data normalization | **Yes** | Works with input data or other objects |
| Calling `static` methods or using valid static constants | **Yes** | Does not depend on an incomplete `this` receiver |
| Reading an instance field of the current object | **No** | Observing the state of the object being built is not yet allowed |
| Calling an instance method of the current object, including inherited methods | **No** | Could touch uninitialized state |
| Passing `this` as a value or registering a listener with `this` | **No** | Leaks a reference to the object under construction |
| Reading/calling members through `super` | **No** | The superclass portion has not yet been initialized in the required order |
| Simple assignment (`=`) to an eligible instance field of the current class | **Yes**, especially blank fields without an initializer | Intentional exception for early field assignment |
| Reading a field via `field++` / `field += 1` | **No** | The operation needs to read the current value |
| Creating an inner class instance requiring `this` of the object under construction | **No** | The inner instance would hold an incomplete enclosing instance |
| Using `return;` in the prologue | **No** | `return;` cannot appear before an explicit constructor invocation; `return;` without a value remains valid in the epilogue |

Notice the emphasis on "**current instance**": calling `rawInput.strip()` on a `String` parameter is valid; calling `this.normalize()` or `normalize()` if it is an instance method of the object being initialized is invalid. Calling a `static` method of the current class works, provided the executed code does not indirectly access the uninitialized object.

### 4.1. Reading Local Variables Is Allowed; Reading Current Instance Fields Is Not

The example below intentionally fails to compile:

```java
// ExampleInvalid.java — DOES NOT compile in Java 25
class Parent {
    Parent(int value) { }
}

class Child extends Parent {
    int amount;

    Child(int raw) {
        int local = raw * 2;      // Valid
        System.out.println(local); // Static println call, valid

        int unsafe = amount;     // Error: reading current instance field
        super(local);
    }
}
```

The error occurs because `amount` is part of `Child`'s state. The error is **not caused by `System.out.println` appearing before `super(...)`**: printing local variables is allowed, though in production design logging/side effects should not drive constructors.

Fix:

```java
class Parent {
    Parent(int value) { }
}

class Child extends Parent {
    int amount;

    Child(int raw) {
        int local = raw * 2;
        super(local);
        amount = local; // In the epilogue, working with the instance is allowed
    }
}
```

This fix shows that if early field initialization is unnecessary, **assigning after `super(...)` remains the simplest and clearest approach**.

### 4.2. Instance Methods Cannot Be Called and `this` Cannot Be Used Freely

```java
// InvalidMethodCall.java — erroneous example, does not compile
class Base {
    Base(String label) { }
}

class Derived extends Base {
    String normalize(String text) {
        return text.strip();
    }

    Derived(String raw) {
        String value = normalize(raw); // Error: calling instance method
        super(value);
    }
}
```

Appropriate alternatives:

- Turn methods that do not use instance state into `static`, e.g., `static String normalize(String text)`.
- Keep normalization logic directly in the prologue when it is simple.
- When the computation requires an initialized instance, perform it **in the epilogue**, or redesign the constructor so the result is not required before `super(...)`.

Example with a static helper:

```java
class Base {
    Base(String value) {
        System.out.println(value);
    }
}

class Derived extends Base {
    private static String normalize(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("raw must not be blank");
        }
        return raw.strip();
    }

    Derived(String raw) {
        String value = normalize(raw);
        super(value);
    }
}
```

If the only goal is brevity, `super(normalize(raw))` was already valid in older JDKs; Java 25 enables **clear multi-step processing**, without forcing you to use a prologue in every situation.

### 4.3. Rules for `super` and Constructor Invocations

`super(...)` and `this(...)` are placed in the constructor body as **special constructor invocation statements**. They are not ordinary method calls and cannot be arbitrarily placed inside an `if`, a loop, or a lambda.

```java
// InvalidConditional.java — invalid
class Parent {
    Parent(int value) { }
    Parent(String value) { }
}

class Child extends Parent {
    Child(boolean flag) {
        if (flag) {
            super(1);            // Error: cannot place inside an if branch
        } else {
            super("alternative"); // Error: cannot place inside an else branch
        }
    }
}
```

The right approach: compute the argument in the prologue and then make **one** call to the target constructor, or use overloaded constructors with appropriate signatures.

```java
class Parent {
    Parent(String description) {
        System.out.println(description);
    }
}

class Child extends Parent {
    Child(boolean flag) {
        String value = flag ? "enabled" : "disabled";
        super(value);
    }
}
```

Here both cases go through **a single** `super(value)` invocation. Java's inherent restrictions still apply: you cannot put both `this(...)` and `super(...)` in the same constructor, nor create a recursive `this(...)` cycle.

## 5. Deeper Novelty: Assigning Fields Before `super(...)`

Beyond validation and computation, Java 25 also allows **early initialization of eligible fields of the object currently under construction** via direct assignment. This is particularly useful when a superclass constructor **calls an overridable method**, which could otherwise cause the subclass implementation to observe an unassigned field.

### 5.1. The Risk of Dynamic Dispatch in a Constructor

Suppose a superclass calls an overridable hook:

```java
// UnsafeOrder.java
class Parent {
    Parent() {
        report();
    }

    void report() {
        System.out.println("Parent initialized");
    }
}

class UnsafeOrder extends Parent {
    final int number;

    UnsafeOrder(int value) {
        // super() is implicitly inserted BEFORE the constructor body.
        number = value;
    }

    @Override
    void report() {
        System.out.println(number);
    }

    public static void main(String[] args) {
        new UnsafeOrder(42);
    }
}
```

The value printed during the `report()` call from the superclass constructor is:

```text
0
```

Reason:

1. Memory for the entire object is allocated; `int` fields get the default value `0`.
2. The `UnsafeOrder` constructor calls `super()` **implicitly**.
3. `Parent()` calls `report()`. Due to **dynamic dispatch**, `UnsafeOrder`'s override is invoked.
4. `number` has not yet been assigned `value`, so `0` is printed.
5. After `super()` returns, the constructor body assigns `number = 42`, but the first read has already happened.

This is long-standing Java behavior; **Java 25 does not change dynamic dispatch**. Flexible constructors provide an additional way to mitigate the risk in classes designed this way.

### 5.2. Assigning a Blank Field in the Prologue

The example fixed with Java 25 syntax:

```java
// SafeOrder.java
class Parent {
    Parent() {
        report();
    }

    void report() {
        System.out.println("Parent initialized");
    }
}

public class SafeOrder extends Parent {
    final int number; // Blank final field: has no initializer

    public SafeOrder(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }

        number = value; // Early assignment to SafeOrder's own field
        super();        // Java 25: allowed after the assignment
    }

    @Override
    void report() {
        System.out.println(number);
    }

    public static void main(String[] args) {
        SafeOrder order = new SafeOrder(42);
        order.report();
    }
}
```

Output:

```text
42
42
```

**To be understood precisely:** assigning `number = value` before `super()` is an **exception for writing to an instance field**, not a license to read every member of `this`. The field is declared **without an initializer**, so the early-assigned value is not overwritten by a field initializer when the superclass constructor finishes.

Instead of `number = value`, you may also see `this.number = value` on the left-hand side of a simple assignment in official examples; however, `this` cannot be used as a **free-standing value** in an early construction context. If you want an easy-to-verify rule, use **a single simple assignment to a field without an initializer** and do not reference the object in any other way before `super(...)`.

### 5.3. What Assignments Must Not Be Mistaken for "Early Initialization"?

**Reading a field before the superclass is initialized is invalid**, even if you just assigned that field in the prologue:

```java
class Parent { Parent() { } }

class InvalidRead extends Parent {
    int number;

    InvalidRead(int value) {
        number = value;               // Valid assignment if the field is eligible
        System.out.println(number);   // Error: reading field in early context
        super();
    }
}
```

An increment or compound assignment also requires reading:

```java
class Parent { Parent() { } }

class InvalidIncrement extends Parent {
    int number;

    InvalidIncrement(int value) {
        number += value; // Error: reads number before writing
        super();
    }
}
```

Do not early-assign a field that has a **field initializer** at its declaration:

```java
class Parent { Parent() { } }

class InvalidInitializedField extends Parent {
    int number = 10;

    InvalidInitializedField(int value) {
        number = value; // Error: field has an initializer, cannot early-assign
        super();
    }
}
```

This restriction exists because **field initializers and instance initializer blocks of the subclass execute after the superclass constructor invocation**. If a field both had an initializer at declaration and were assigned in the prologue, the order would easily overwrite the early-assigned value and create confusing semantics; Java 25 enforces compile-time rules to prevent such unsafe cases.

### 5.4. When Should Early Assignment Be Used?

- The class has a **blank final field** (or an uninitialized field) that a subclass override might need to read inside a callback invoked by the superclass.
- The value can be safely determined **solely from constructor arguments and static helpers**, without needing instance state.
- You control the superclass contract or must interoperate with a framework/legacy hierarchy that calls an overridable method during object construction.
- The value has passed validation and will not be overwritten by another initializer.

**Do not treat early assignment as a universal fix for unsafe inheritance designs.** A better design is usually for the superclass constructor **not to call overridable methods**, or to use a factory, builder, or post-construction callback. Early assignment only addresses fields that can be initialized before the parent constructor; it does not guarantee all subclass invariants are ready.

## 6. Flexible Bodies Also Work with `this(...)`

`this(...)` is an **alternate constructor invocation**: the constructor delegates to another constructor in the **same class**. Java 25 permits computing or validating data in the prologue **before the `this(...)` call**.

### 6.1. Normalize and Then Delegate

```java
// PortRange.java
public final class PortRange {
    private final int start;
    private final int end;

    public PortRange(String text) {
        if (text == null || !text.matches("\\d+-\\d+")) {
            throw new IllegalArgumentException(
                    "Expected format: start-end");
        }

        String[] parts = text.split("-", 2);
        int parsedStart = Integer.parseInt(parts[0]);
        int parsedEnd = Integer.parseInt(parts[1]);

        if (parsedStart > parsedEnd) {
            throw new IllegalArgumentException(
                    "start must not exceed end");
        }

        this(parsedStart, parsedEnd); // Delegate after validation
    }

    public PortRange(int start, int end) {
        if (start < 0 || end > 65535 || start > end) {
            throw new IllegalArgumentException("invalid port range");
        }

        this.start = start;
        this.end = end;
    }

    @Override
    public String toString() {
        return start + "-" + end;
    }

    public static void main(String[] args) {
        System.out.println(new PortRange("8000-8080"));
    }
}
```

Output:

```text
8000-8080
```

The prologue of `PortRange(String)` works only with `text` and local variables, so it is valid. `this(parsedStart, parsedEnd)` calls the other constructor to check port bounds and assign the `final` fields. Do not call `super()` in the forwarding constructor: the target constructor executes the initialization chain up to the superclass according to normal rules.

**A note on robust validation:** the `\\d+-\\d+` regex illustrates execution order; excessively large numbers can still cause `Integer.parseInt` to throw `NumberFormatException`. For a public library, clearly document the API's exception types, error messages, and test suite. The example also assumes no spaces; add `strip()` if the contract allows whitespace.

### 6.2. Invocation Order with Multiple Constructors

For the `PortRange` class:

1. The caller invokes `new PortRange("8000-8080")`.
2. The prologue of the `String` constructor validates and parses the input.
3. `this(parsedStart, parsedEnd)` delegates to the two-int constructor.
4. The two-int constructor checks bounds and runs the implicit `super()` before its body.
5. The body of the two-int constructor assigns the fields.
6. Control returns to the `String` constructor; if it has an epilogue, it runs after the `this(...)` call.

**You must not** create a direct or indirect `this(...)` cycle. For example, `A() { this(1); }` and `A(int) { this(); }` is a compile-time error; the new prologue does not lift that restriction.

### 6.3. Should Fields Be Assigned Before `this(...)`?

In a delegating constructor, **prefer validating and normalizing into local variables in the prologue**, letting the target constructor consistently own field assignments. Assigning fields in the prologue of a forwarding constructor can conflict with `final` assignment chains and definite assignment in the target constructor. The compiler still enforces **blank final definite assignment/unassignment** rules; early assignment in Java 25 does not let you assign a `final` field twice.

This also ensures all overloads establish the same invariant rather than each overload initializing a piece of the object at different points.

## 7. Record Constructors: What Applies and What Does Not

A **record class** also has constructors, but it is not identical to a regular class: **record component fields** are initialized by the canonical constructor according to record rules. You cannot arbitrarily reassign component fields inside a compact canonical constructor.

Java 25 allows a **non-canonical record constructor** to have a prologue followed by `this(...)` to a canonical constructor or a valid constructor in a chain leading to the canonical constructor.

Example:

```java
// GridSize.java
public record GridSize(int width, int height) {
    public GridSize {
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException(
                    "Dimensions must be positive");
        }
    }

    public GridSize(String text) {
        if (text == null || !text.matches("\\d+x\\d+")) {
            throw new IllegalArgumentException(
                    "Expected <width>x<height>");
        }

        String[] parts = text.split("x", 2);
        int width = Integer.parseInt(parts[0]);
        int height = Integer.parseInt(parts[1]);

        this(width, height); // Java 25: after multiple statements
    }

    public static void main(String[] args) {
        System.out.println(new GridSize("1920x1080"));
    }
}
```

Output:

```text
GridSize[width=1920, height=1080]
```

- `GridSize(String)` is a **non-canonical constructor**, so it must delegate via `this(...)`, while being allowed to compute beforehand.
- `public GridSize { ... }` is a **compact canonical record constructor**; its body has no explicit `this(...)` or `super(...)` call and cannot manually assign record component fields the way a regular class does.
- A record has its own mechanism for initializing components after the canonical constructor finishes validation according to record semantics.
- Zero or negative values are caught by the canonical constructor; malformed formats are rejected in the prologue of the non-canonical constructor.

Distinguish between a **"compact source file"**, a **"compact canonical record constructor"**, and a **"flexible constructor body"**: these are three different concepts. This lesson only covers placing statements before a `this(...)`/`super(...)` call, and does not imply records should call `super()`.

## 8. Actual Initialization Order: What Runs When?

Based on JLS §12.5, an object creation flow can be understood in stages:

1. The JVM allocates memory for the object and its instance fields (including fields in superclasses), setting **default values** such as `0`, `false`, and `null`.
2. Argument values are assigned to the current constructor's parameters.
3. If the constructor has an **explicit constructor invocation**, its prologue executes. If the prologue throws an exception, object creation stops; the target constructor invocation does not take place.
4. The arguments to `super(...)` or `this(...)` are evaluated, and then the target constructor runs. With `super(...)`, the superclass portion is initialized. With `this(...)`, another constructor of the same class executes recursively.
5. For the branch going through a **superclass invocation**, after the superclass constructor completes, the **instance initializers** and **instance variable initializers** of the current class run in source order. Initializers of the same class do not run a second time when returning to the epilogue of a `this(...)`-delegating constructor.
6. The epilogue of the current constructor runs; once the constructor chain completes, `new` returns the object reference.

It is specifically at step **3** that Java 25 permits the new statements and valid early assignments. However, that does not mean subclass initializers run before `super`: **initializers declared on fields or instance blocks still run at step 5**.

### 8.1. Demonstrating the Order with `System.out.println`

```java
// InitOrder.java
class Base {
    Base() {
        System.out.println("B. base constructor");
    }
}

public class InitOrder extends Base {
    int count = traceInitializer();

    static int traceInitializer() {
        System.out.println("C. child field initializer");
        return 7;
    }

    InitOrder(String input) {
        System.out.println("A. child prologue");
        if (input == null) {
            throw new IllegalArgumentException("input is null");
        }

        super();
        System.out.println("D. child epilogue: count=" + count);
    }

    public static void main(String[] args) {
        new InitOrder("ok");
    }
}
```

Output when run:

```text
A. child prologue
B. base constructor
C. child field initializer
D. child epilogue: count=7
```

In this example, `traceInitializer()` is a `static` method of the subclass called inside an initializer; JVM class initialization events might produce additional output if a static initializer were added. With the code shown, no extra static initializer prints, so the order clearly demonstrates prologue → superclass → subclass initializer → epilogue.

### 8.2. Avoid Confusing the Structure with an Implicit `super()` Call

If a constructor does not write `super(...)`/`this(...)`:

```java
class Example {
    Example(int value) {
        System.out.println(value);
    }
}
```

Java still has an implicit `super()` executed before the constructor body (provided the appropriate superclass has a no-arg constructor). Therefore, **there is no "automatic prologue" just because `System.out.println` is the first statement**. For code to actually run before the superclass constructor, you must place it before an **explicit** `super(...)`/`this(...)` and obey early construction context rules.

## 9. When Are Flexible Constructor Bodies Appropriate?

| Problem | Reasonable usage | Do not misinterpret |
| --- | --- | --- |
| Validate parameters before calling superclass | `if`/`throw` in prologue, then `super(validated)` | Cannot use instance methods to validate before `super` |
| Normalize multiple parameters | Create local variables, normalize, then `super(...)` | Does not automatically protect against side effects during validation |
| Convert one input form to another overload | Parse/validate, then `this(...)` | Cannot create a `this` cycle or assign a final field twice |
| Superclass constructor calls an overridden method | Early-assign **blank fields** needed for callback, then `super()` | Does not make every overridable callback safe |
| Record with a non-canonical constructor | Validate/parse, then `this(...)` | Does not mean records are allowed to call `super(...)` |
| Simple class without inheritance | Can be used, though benefit is small | Do not add explicit `super()` just to use the new syntax |
| Build targeting Java 17/21 | Continue using old compatible style | Cannot use the new prologue with an older `--release` |

### 9.1. API Design Benefits

In a library with many subclasses, an explicit input validation step before superclass initialization can:

- Report errors close to where invariants are defined and before superclass operations run.
- Avoid `static` helpers broken into multiple layers just to write `super(validate(x))`.
- Improve readability for constructors with multiple parameters and branching validation.
- Prepare simple state before a superclass invokes a virtual callback into the subclass.

However, **do not overload constructors with heavy work**. Slow I/O, network calls, cache updates, and external resource interactions usually belong in explicit factories or services. Constructors should be simple, have verifiable invariants, and minimize side effects.

### 9.2. Does Not Replace Other Java Rules

JEP 513 **does not**:

- Allow a subclass to bypass `final`, `sealed`, or constructor visibility.
- Turn `super(...)` into an arbitrary method call.
- Allow bypassing `final` definite assignment constraints.
- Change the contracts of `record`, `enum`, or class loaders.
- Eliminate the hazards of `this` escape, superclass constructors calling overridable methods, or starting threads before an object is finished.
- Guarantee thread safety or immutability merely through early assignment.
- Force Maven/Gradle projects to automatically change `--release`/language level when the runtime JDK is upgraded.

These boundaries prevent turning a useful language feature into false promises about the architecture or safety of every Java application.

## 10. Common Compile and JDK Upgrade Errors

| Symptom or code snippet | Actual cause | How to resolve |
| --- | --- | --- |
| `javac` complains about statements before `super(...)` | Toolchain/source level is still on an older Java version | Select JDK 25 and `--release 25` for exercises |
| JDK 25 is installed, yet the IDE reports an error | IDE language level or compiler uses an older JDK | Synchronize Project SDK, Gradle/Maven toolchain, and compiler settings |
| `this.hashCode()` before `super` is prohibited | Using the current instance in an early construction context | Move the logic to the epilogue |
| `hashCode()` before `super` still fails | Implicit receiver is the current instance | Use a static helper not needing the object, or move to the epilogue |
| `System.out.println(this)` before `super` fails | Passing the uninitialized object as a value | Do not let `this` escape; log only parameters/local values |
| `int x = field;` before `super` fails | Reading an instance field | Read input data or wait for the epilogue |
| `field++` or `field += n` fails | Operations that read before writing | If early initialization is needed, use a simple assignment to an eligible blank field |
| `field = n` before `super` fails when declared `int field = 1;` | Field already has an initializer | Remove the initializer if design needs early assignment and verify invariants, or assign in the epilogue |
| Calling `super.method()` before `super(...)` fails | Accessing superclass instance too early | Move the logic down to the epilogue |
| `super(...)` in both `if/else` branches is invalid | Grammar allows at most one explicit invocation in a constructor body | Compute arguments with `if` first, then a single `super(...)` |
| `this(...)` indirectly calls the same constructor | Constructor recursion is prohibited | Design a non-delegating target constructor without cycles |
| Compiler reports a `final` field assigned twice | Violates definite assignment/unassignment | Consolidate initialization into one constructor or a single location |
| Parent callback still sees default state | Field was unassigned or had an initializer running after parent | Avoid early callbacks or assign the blank field in the prologue |
| Record constructor rejects `super(...)` | Records do not allow explicit superclass invocations | Use a non-canonical constructor delegating via `this(...)` |
| Java 25 syntax fails when building for target 17/21 | Runtime JDK and source compatibility are not the same | Keep compatible target or raise the baseline after evaluation |

**Minimal troubleshooting workflow:**

```bash
java --version
javac --version

# If the commands point to JDK 25, try compiling the standalone example:
javac --release 25 ValidatedAccount.java
java ValidatedAccount
```

These commands verify the compiler and a standalone program. `--enable-preview` is not needed for JEP 513, as it is finalized in Java 25. If your build environment has multiple JDKs, also check IDE, CI, and runtime container configurations; a correct `java --version` alone does not prove Gradle/Maven is using the right compiler.

### 10.1. Distinguishing Language Causes from Design Causes

Code that **is accepted by the compiler** is not necessarily well-designed code. For instance, a prologue can perform expensive computations, call a static method that triggers I/O, or throw an exception after already causing side effects. Java only checks part of the semantics and restrictions on accessing the current instance; it does not verify business requirements, timeouts, or data consistency.

Similarly, early-assigning one field so a superclass callback reads the right value does not prove the subclass has established all invariants. If a superclass callback might touch multiple fields, review the parent/child design and defer callbacks rather than trying to initialize every field before `super()`.

## 11. Testing Constructor Behavior on Java 25

### 11.1. Unit Tests for Validation and Normalization

For the `ValidatedAccount` class in Section 3 and `PortRange` in Section 6, a JUnit 5 test can verify:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class FlexibleConstructorTest {

    @Test
    void rejectsInvalidInputBeforeDelegation() {
        assertThrows(IllegalArgumentException.class,
                () -> new ValidatedAccount(null));
        assertThrows(IllegalArgumentException.class,
                () -> new ValidatedAccount("   "));
    }

    @Test
    void normalizesArgumentsPassedToSuperclass() {
        var account = new ValidatedAccount("  Lan  ");
        assertEquals("Lan", account.owner);
    }

    @Test
    void computesArgumentsBeforeThisDelegation() {
        var range = new PortRange("8000-8080");
        assertEquals("8000-8080", range.toString());

        assertThrows(IllegalArgumentException.class,
                () -> new PortRange("9000-8000"));
        assertThrows(IllegalArgumentException.class,
                () -> new PortRange("abc"));
    }
}
```

This test assumes the example classes are placed in the **same appropriate package/source set** and JUnit 5 is properly configured. The code requires no new Java 25 dependencies; only the constructor syntax in the classes under test requires Java 25 source level.

### 11.2. Testing Values Observed in a Superclass Callback

Use a small class to assert state while the superclass is running:

```java
// PreparedChild.java
class HookParent {
    HookParent() {
        onConstructing();
    }

    void onConstructing() { }
}

public class PreparedChild extends HookParent {
    final int number;
    int observedByParent;

    public PreparedChild(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("negative value");
        }

        number = value; // State available before super()
        super();
    }

    @Override
    void onConstructing() {
        observedByParent = number;
    }
}
```

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PreparedChildTest {
    @Test
    void parentCallbackObservesEarlyValue() {
        var child = new PreparedChild(42);
        assertEquals(42, child.observedByParent);
        assertEquals(42, child.number);
    }

    @Test
    void rejectsInputWithoutConstructingParent() {
        assertThrows(IllegalArgumentException.class,
                () -> new PreparedChild(-1));
    }
}
```

This test focuses on **early assignment semantics**. If in production you add `int observedByParent = -1;`, that field initializer runs **after** the superclass constructor and could overwrite the callback's result; re-check ordering assumptions and avoid conflicting initializers. The test also does not prove the inheritance hierarchy is generally safe: in a project where a superclass calls an overridable method, review the design to avoid reading an incomplete object.

### 11.3. Compile-Negative Tests

A Java 25 course repository or test harness should keep a few **intentionally invalid** examples to verify the compiler still rejects unsafe cases:

- Reading `this.number` before `super()`.
- Calling `someInstanceMethod()` before `super()`.
- Using `super.method()` before the superclass constructor invocation.
- Assigning to a field with an initializer in the prologue.
- Placing `super(...)` in an `if` branch or calling both `this(...)` and `super(...)`.
- Creating a cycle of alternate constructors.

Run each failing example **separately**, checking that `javac` returns a non-zero exit code; do not include them in a passing project build. Compiler messages vary by JDK vendor or patch release, so assert the **error kind/cause** rather than matching a verbatim diagnostic string.

## 12. Hands-On Exercises and Evaluation Criteria

### Exercise 1 — Validation Before Superclass

Build `PositiveValue extends NumericBase` where `NumericBase` takes a `long` in its constructor. Write a prologue that rejects values ≤ 0, computes `long normalized`, and then calls `super(normalized)`. Write a test proving invalid input is rejected before the superclass constructor runs.

**Criteria:** use only parameters/locals/static helpers before `super`; `new PositiveValue(8)` succeeds, while `new PositiveValue(0)` throws `IllegalArgumentException`.

### Exercise 2 — Parsing Data Before `this(...)`

Write `Coordinate(String input)` accepting strings like `"10,20"` and delegating to `Coordinate(int x, int y)`. Check for null, missing comma, extra parts, and number formatting. Do not assign final fields twice and do not create a constructor cycle.

**Criteria:** validation sits before `this(...)`, the two-int constructor enforces invariants, and tests cover both valid and invalid inputs.

### Exercise 3 — Dynamic Dispatch Warning

Create a superclass that calls an overridable method in its constructor and a subclass with a blank `final` field read by that method. Compare the output of two versions: assigning the field **after** `super()` and assigning the field **before** `super()`.

**Criteria:** explain why the first version reads the default value and the second reads the new value, while also noting why it is better to avoid calling overridable methods from a superclass constructor.

### Exercise 4 — Non-Canonical Record Constructor

Create record `Dimension(int width, int height)` with a canonical constructor checking positive dimensions and a non-canonical constructor taking string `"12x8"`, parsing/validating in the prologue, and calling `this(width, height)`. Do not assign component fields directly in the compact canonical constructor.

**Criteria:** runs on Java 25 without `--enable-preview`, and format errors are distinguished from value errors.

### Exercise 5 — Checking the Upgrade Baseline

Keep a source file with a constructor using a prologue before `super`, and compile it with `--release 25`. Then (only in a test environment) try targeting a release prior to Java 25; explain why a project that still needs to run on Java 17/21 cannot ship the new syntax to production merely because the IDE's JDK was upgraded.

**Criteria:** distinguish runtime JDK, Java source level, and compatibility target; clearly document the project's baseline upgrade decision.

### Self-Assessment Questions

1. What are the name and JEP number that finalized flexible constructor bodies in Java 25?
2. Does JEP 513 still require `--enable-preview` when using `javac --release 25`?
3. Where are the prologue and epilogue located relative to `super(...)`/`this(...)`?
4. Why is `raw.strip()` valid in the prologue while `this.strip()` (an instance method on the object under construction) is not?
5. Why can `field = value` be valid before `super()`, whereas `field++` is not?
6. Why should and must a field with an initializer `int x = 7;` not be early-assigned in the prologue under Java 25 rules?
7. When a superclass constructor calls an overridable method, why might the subclass override observe default values?
8. Why can early-assigning a blank `final` field reduce risk, yet not replace designing the superclass to avoid early callbacks?
9. Can you place `this(...)` inside an `if`, or write both `this(...)` and `super(...)` in one constructor?
10. For a non-canonical record constructor accepting a string, should validation go before or after `this(...)`, and why?
11. When source code has no explicit constructor invocation, does the first statement automatically become a prologue?
12. Why is running code on JDK 25 not enough to guarantee a library configured with `--release 17` will compile?

## 13. Current Java 25 Adoption Checklist

- [ ] Base rules on **JEP 513 and JLS SE 25**, not on limits from the first Java 22 preview.
- [ ] Confirm `javac`, the IDE, and the build toolchain all use Java 25 source level when practicing.
- [ ] Do not add `--enable-preview` just to use flexible constructor bodies.
- [ ] In the prologue, use only valid data/operations; do not read or invoke instance members of the object being created.
- [ ] If assigning a field before `super`, ensure it is a **simple assignment** to an eligible field, with no initializer to be overwritten and no definite assignment violation.
- [ ] Have at most one explicit `super(...)` or `this(...)` in the valid constructor invocation position.
- [ ] With `this(...)`, let the target constructor take unified responsibility for invariants and `final` fields.
- [ ] Do not confuse a non-canonical record constructor with a compact canonical record constructor.
- [ ] Test fail-fast validation, initialization order, subclass callbacks, and error cases.
- [ ] Avoid using constructors for I/O or network side effects when avoidable; consider a factory for complex business logic.
- [ ] Do not replace application class/package/module architecture with constructor tricks; this is a Java **syntax and initialization model** improvement.
- [ ] For projects still targeting JVMs before 25, retain compatible syntax or plan a formal baseline upgrade.

**Conclusion:** Flexible constructor bodies are an official feature of Java 25, allowing data validation, computation, and certain field assignments **before delegating to `super(...)` or `this(...)`**. That flexibility comes with strict early construction context constraints: you cannot freely read or use an uninitialized object, and you must still obey `final`, instance initializer, and constructor chaining rules. Used within its proper scope, JEP 513 makes initialization code clearer and can reduce risk when a superclass triggers early callbacks; misused, it can hide design issues that ought to be fixed in the class hierarchy itself.
