# `super`, Constructor Chaining, and Flexible Constructor Bodies in Java 27

When creating an object in an inheritance hierarchy, Java must initialize the state belonging to the superclass and the state belonging to the subclass in a well-defined order. `super(...)` selects a constructor of the direct superclass, `this(...)` delegates to another constructor in the same class, and `super.member` accesses a member implementation in the superclass. These three forms look similar in name but serve distinct purposes.

Since Java 25, **flexible constructor bodies** have been a finalized language feature (JEP 513). In Java 27, a constructor can validate parameters, compute local variables, or assign certain fields **before** calling `super(...)` or `this(...)`. However, the object is still in an *under-construction* state at that point, so reading and using `this`/`super` is governed by the restrictions of an *early construction context*.

This article belongs to the object design topic in Java 27 and uses current Java SE syntax. Examples explicitly marked as valid compile under standard JDK 27 without preview flags.

## 1. Distinguishing Uses of `this` and `super`

| Syntax | Role | Location |
| --- | --- | --- |
| `super(args);` | Invokes an accessible constructor of the **direct superclass** matching the arguments | Constructor invocation inside a subclass constructor body |
| `this(args);` | Invokes another constructor of the **same current class** | Constructor invocation inside the current constructor body |
| `super.method(args)` | Calls the superclass's instance method implementation according to language rules | Instance method or appropriate context **after** the object permits `super` access |
| `super.field` | References an instance field declared in or inherited from the superclass, typically to disambiguate hidden fields | Appropriate instance context **after** early construction restrictions |
| `this.field` | References a field of the current object; in a prologue, only a narrow exception permits **direct assignment** to fields declared by this class | Instance context; restricted prior to invoking the superclass constructor |

**Constructors are not inherited like methods.** Each class has its own constructors, and a subclass constructor must lead to a valid superclass constructor invocation. `super(args)` always targets a constructor of the direct superclass; it cannot skip directly to a grandparent constructor.

### `super(...)` vs. `super.method(...)`

The following example illustrates both meanings:

```java
class Device {
    private final String serial;

    Device(String serial) {
        this.serial = serial;
    }

    String description() {
        return "Device " + serial;
    }
}

class Printer extends Device {
    Printer(String serial) {
        super(serial);               // Invokes superclass constructor
    }

    @Override
    String description() {
        return "Printer / " + super.description(); // Calls superclass method
    }
}
```

Here `super(serial)` participates in initialization, whereas `super.description()` calls an instance method. You can place `super.description()` inside an overriding method as shown, but you **cannot** read or call instance members via `super` in a constructor's prologue before the superclass has been initialized.

## 2. Constructor Chaining: `this(...)` Then `super(...)`

A class can declare multiple constructors (constructor overloading). `this(...)` lets constructors in the same class share initialization logic and avoid repeating validation and field assignments.

```java
class Account {
    final String owner;

    Account(String owner) {
        this.owner = owner;
        System.out.println("1. Account: " + owner);
    }
}

class SavingsAccount extends Account {
    final long balance;

    SavingsAccount(String owner) {
        System.out.println("A. One-arg constructor: prologue");
        this(owner, 0L);
        System.out.println("D. One-arg constructor: epilogue");
    }

    SavingsAccount(String owner, long balance) {
        String normalized = java.util.Objects.requireNonNull(owner, "owner").strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Owner must not be blank");
        }
        if (balance < 0) {
            throw new IllegalArgumentException("Balance must be non-negative");
        }
        System.out.println("B. Two-arg constructor: prologue");
        super(normalized);
        this.balance = balance;
        System.out.println("C. Two-arg constructor: epilogue");
    }
}

class ConstructorChainDemo {
    public static void main(String[] args) {
        SavingsAccount account = new SavingsAccount("  Linh  ");
        System.out.println(account.owner + ": " + account.balance);
    }
}
```

Output in exact execution order:

```text
A. One-arg constructor: prologue
B. Two-arg constructor: prologue
1. Account: Linh
C. Two-arg constructor: epilogue
D. One-arg constructor: epilogue
Linh: 0
```

Execution flow:

1. Calling `new SavingsAccount("  Linh  ")` runs the one-argument constructor's prologue and then calls `this(owner, 0L)`.
2. The two-argument constructor validates and normalizes data in its prologue, then calls `super(normalized)`.
3. The superclass constructor `Account(String)` executes.
4. Once the superclass constructor returns, the two-argument constructor assigns `balance` and finishes its epilogue.
5. Finally, the one-argument constructor resumes its epilogue; the object is returned once the entire chain completes.

**Note:** Each constructor may contain **at most one** explicit constructor invocation (`this(...)` or `super(...)`). That invocation must appear directly in the constructor body after an optional prologue—not inside an `if` branch, loop, or lambda. Every `this(...)` chain must terminate in a constructor that invokes a superclass constructor; a direct or indirect cycle of `this(...)` calls back to itself is a compile-time error.

### When Neither `super(...)` Nor `this(...)` Is Written

In an ordinary constructor without an explicit constructor invocation, Java implicitly executes `super();` **before the statements written in the body** (except in `java.lang.Object`'s constructor). This is valid only if the superclass has an accessible no-argument constructor.

```java
class Base {
    Base(String code) {
        System.out.println(code);
    }
}

class Derived extends Base {
    Derived() {
        super("D-01"); // Required because Base has no no-arg constructor
    }
}
```

Removing `super("D-01")` in this example causes the compiler to look for `Base()` via the implicit `super()` call and fail. If a class **declares no constructors at all**, Java generates a *default constructor* for it; however, once a class declares at least one constructor, the compiler does not synthesize a default constructor.

## 3. Object Initialization Order According to Java 27 JLS

Separating **memory allocation**, **constructor chaining**, and **running initializers** explains why field values can differ during initialization.

According to JLS §12.5, for an ordinary class:

1. The JVM allocates memory for the object and sets every instance field across the inheritance hierarchy to its default value (`0`, `false`, `null`, etc.).
2. In the invoked constructor, execute its **prologue** if an explicit `this(...)`/`super(...)` call is present.
3. Evaluate the constructor invocation's arguments and execute the target constructor. This repeats up the superclass chain.
4. When the superclass constructor returns, execute **instance field initializers** and **instance initializer blocks** of the current class in textual source order.
5. Execute the **epilogue** of the current constructor.
6. If the constructor invoked `this(...)`, after the delegated constructor finishes, execute the caller's epilogue; Java **does not re-run** field initializers or initializer blocks of the same class along that delegation step.

Diagram for a subclass constructor calling `super(...)` directly:

```text
new Sub(...)
    |
    +-- Allocate object; fields hold default values
    |
    +-- Sub constructor: prologue (if any)
    |
    +-- super(args) --> Super constructor and its superclass chain
    |                      |
    |                      +-- Super field/block initializers
    |                      +-- Super epilogue
    |
    +-- Sub field/block initializers
    |
    +-- Sub constructor: epilogue
    |
    +-- Object construction complete
```

Execution example:

```java
class Parent {
    Parent() {
        System.out.println("2. Parent constructor");
    }
}

class Child extends Parent {
    int value = initializeValue();

    private static int initializeValue() {
        System.out.println("3. Child field initializer");
        return 10;
    }

    Child(int input) {
        System.out.println("1. Child prologue: " + input);
        super();
        System.out.println("4. Child epilogue, value = " + value);
    }
}

class InitializationDemo {
    public static void main(String[] args) {
        new Child(42);
    }
}
```

Output:

```text
1. Child prologue: 42
2. Parent constructor
3. Child field initializer
4. Child epilogue, value = 10
```

If the prologue throws an exception, `super(...)` has not yet executed and construction terminates with that exception. If the superclass constructor throws an exception, the subclass's field initializers and epilogue do not run normally.

### Assigning Fields Before `super()` Can Be Overwritten by Initializers

Flexibility does not change when instance initializers run. For a **non-`final`** field, if you assign the field in the prologue and the class also has an initializer on that same field, the initializer running **after** the superclass constructor can overwrite the early assignment. For `final` fields, definite assignment rules apply and double assignment is forbidden. Therefore, when the goal is to preserve an early-initialized value, use a *blank final field* with no field initializer and assign it exactly once along every valid path.

## 4. Flexible Constructor Bodies: What Changed in Java 27

JEP 513 finalized this feature in Java 25. In Java 27, `super(...)`/`this(...)` **is no longer required to be the first statement** in a constructor. It can follow one or more statements forming a prologue.

### 4.1. Validating Inputs and Computing Values Before Calling the Superclass

This is the most direct and common use case:

```java
class NamedResource {
    final String name;

    NamedResource(String name) {
        this.name = name;
    }
}

class FileResource extends NamedResource {
    FileResource(String rawName) {
        String normalized = java.util.Objects
                .requireNonNull(rawName, "rawName")
                .strip();

        if (normalized.isBlank()) {
            throw new IllegalArgumentException("Resource name must not be blank");
        }

        super(normalized);
    }
}
```

`normalized` is a local variable computed from the parameter; `Objects.requireNonNull(...)` and `strip()` do not reference the `FileResource` object being constructed. If the input is invalid, the constructor throws an exception before calling the superclass.

Ordinary statements such as local variable declarations, `if`, loops, or `static` method calls are allowed provided they do not violate early construction context rules. The governing rule is not the statement kind, but **whether it accesses or exposes the object under construction**.

### 4.2. Direct Assignment to Instance Fields of the Current Class Before `super()`

Java 27 allows one deliberate exception: inside a prologue, you may **directly assign** fields declared by the **current class**, including blank `final` fields, so a superclass sees the value if it calls an overridden method.

```java
class EventSource {
    EventSource() {
        report(); // Dynamically dispatches to subclass override
    }

    void report() {
        System.out.println("EventSource");
    }
}

final class IdentifiedSource extends EventSource {
    private final int id;

    IdentifiedSource(int id) {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        this.id = id;   // ALLOWED: direct assignment to a field declared by IdentifiedSource
        super();
    }

    @Override
    void report() {
        System.out.println("id = " + id);
    }
}

class EarlyFieldDemo {
    public static void main(String[] args) {
        new IdentifiedSource(42);
    }
}
```

Output:

```text
id = 42
```

Moving the assignment to `id` down to the epilogue after `super()` would cause `report()` called from the superclass constructor to observe the default `0` value for `int`. Early assignment addresses **this specific case**; it does not make calling overridable methods from a superclass constructor safe in general.

**Design recommendation:** Avoid calling overridable methods from superclass constructors whenever possible. A subclass may still have other fields or invariants uninitialized when the method is called; initializing one field early does not guarantee the entire object's state is complete. Consider `private`/`final` methods for internal initialization logic, or move complex setup to factories or separate initialization steps when design permits.

### 4.3. Boundaries of the Early Construction Context

The *early construction context* comprises the constructor's prologue and expressions within the explicit constructor invocation. Within that scope, the current object is not yet ready to be used as a fully initialized instance.

| Allowed | Forbidden before `super(...)`/`this(...)` |
| --- | --- |
| Reading constructor parameters and initialized local variables | Reading instance fields of `this`, whether declared in superclass or subclass |
| Calling static methods or operating on independent objects passed as arguments | Calling instance methods on the current object, including calls without explicit `this.` |
| Validating inputs and throwing exceptions | Passing `this` to another method, printing `this`, or letting `this` escape |
| **Direct** assignment to fields declared in the current class | Read-modify-write such as `this.count++`, `count += 1`, or accessing `super.field`/`super.method()` |
| Creating and processing unrelated objects that do not need the current instance | Instantiating an inner class needing the current instance as its enclosing instance; implicit access to instance members of the current object |

The lines marked as errors below **will not compile if uncommented**:

```java
class InvalidChild extends Parent {
    int count;

    InvalidChild(int value) {
        this.count = value;            // Valid: direct assignment
        // System.out.println(count);  // Error: reading instance field in prologue
        // this.count++;               // Error: requires reading count before incrementing
        // System.out.println(this);   // Error: using uninitialized object
        // super.toString();           // Error: accessing instance method via super
        super();
    }
}
```

In the snippet above, the failing lines are commented out so the remaining code compiles alongside a suitable `Parent` class. Note how narrow the field assignment exception is: `this.count = value;` can be valid, yet that does not permit arbitrary expressions involving `this` before `super()`.

### 4.4. `this(...)` Also Has a Prologue

Flexible constructor bodies apply equally to constructors delegating via `this(...)`:

```java
class PageSize {
    final int width;
    final int height;

    PageSize(int width, int height) {
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("Dimensions must be positive");
        }
        this.width = width;
        this.height = height;
    }

    PageSize(int side) {
        if (side > 10_000) {
            throw new IllegalArgumentException("Side is too large");
        }
        int normalized = Math.max(1, side);
        this(normalized, normalized);
    }
}
```

The one-argument constructor runs its prologue, then delegates to the two-argument constructor. The two-argument constructor does not write `super()`, so `Object()` is implicitly invoked before its body. `this(...)` calls do not re-run the class's field initializers at each delegation hop.

## 5. `super` and Rules to Remember When Designing Inheritance

### 5.1. The Superclass Constructor Must Be Accessible

A subclass can call only superclass constructors permitted by access rules. A `private` superclass constructor cannot be invoked directly by a subclass. `protected` or `public` constructors follow their respective access rules. If the superclass has no suitable no-argument constructor, the subclass must choose a parameterized constructor via `super(args)`.

If `super(...)` can throw a checked exception, the subclass constructor must declare an appropriate `throws` clause. You cannot wrap a `super(...)` call inside a `try` block in the same constructor to catch its exceptions; the constructor invocation must appear directly in the constructor body. Prologue statements can validate inputs and throw their own exceptions.

### 5.2. Invoke Exactly One Constructor, Not Conditionally

The following is **invalid** because `super(...)` cannot appear inside an `if` branch:

```java
// INVALID
class ConditionalChild extends Account {
    ConditionalChild(boolean vip) {
        if (vip) {
            super("VIP");
        } else {
            super("NORMAL");
        }
    }
}
```

Instead, compute the argument first and make a single direct `super(...)` call:

```java
class ConditionalChild extends Account {
    ConditionalChild(boolean vip) {
        String owner = vip ? "VIP" : "NORMAL";
        super(owner);
    }
}
```

### 5.3. `super` Does Not Disable Dynamic Dispatch Inside Constructors

When a superclass constructor calls an overridable instance method, the JVM still invokes the subclass implementation even though subclass initialization is incomplete. This explains the `EventSource`/`IdentifiedSource` example above. Conversely, an explicit `super.method()` call inside a subclass method selects the implementation resolved from the superclass according to the specification; it is a behavior-extension mechanism, not a constructor call.

### 5.4. Notes on Records and Enums

A record is a special kind of class:

- Records extend `java.lang.Record`; record constructors cannot write an explicit `super(...)` call.
- A *noncanonical* record constructor must delegate to another constructor of the record using `this(...)`; this chain must eventually reach the canonical constructor. It may have a prologue to normalize and validate inputs.
- A compact canonical constructor validates/normalizes component parameters; it must not include `super(...)` or `this(...)`.

Valid record example:

```java
record Range(int start, int end) {
    Range {
        if (start > end) {
            throw new IllegalArgumentException("start > end");
        }
    }

    Range(int end) {
        if (end < 0) {
            throw new IllegalArgumentException("end must be non-negative");
        }
        this(0, end);
    }
}
```

Enums also have their own language instantiation rules and do not allow explicit `super(...)` calls. Do not mechanically apply ordinary subclass constructor examples to records or enums.

## 6. Common Errors When Upgrading to Java 27

| Symptom | Main cause | Resolution |
| --- | --- | --- |
| `constructor ... cannot be applied` or cannot find `super()` | Superclass only defines parameterized constructors; compiler tries to call `super()` implicitly | Select an appropriate superclass constructor with `super(args)` |
| Older compiler reports `call to super must be first statement` | Project actually uses a source level prior to Java 25, or IDE/build tool has wrong `--release` setting | Check `java`/`javac`, build toolchain, source/target/release; Java 27 supports prologues natively |
| `this.x = value` works before `super()` but reading `x` fails | Early construction context allows certain direct assignments only; reading instance state is forbidden | Use local variables or parameters for computation; read fields after the constructor invocation |
| Printing or passing `this` in a prologue fails | Cannot use an object that is not fully initialized | Operate only on independent data; move code needing `this` to the epilogue |
| `super(...)` inside `if`/`try` fails | Constructor invocation must be directly in the body, at most one explicit call | Prepare arguments in the prologue, then make one `super(...)` or `this(...)` call |
| Constructor reports `recursive constructor invocation` | A `this(...)` chain loops directly or indirectly back to itself | Design a terminal constructor that calls `super(...)` or relies on implicit `super()` |
| Field has unexpected value after early assignment | Subclass instance field initializers run after the superclass constructor and can overwrite it | Check order in JLS §12.5; use a blank final field when assigning once early |
| Overridden method observes uninitialized field | Superclass constructor called an overridden method before subclass initialization finished | Avoid calling overridable methods in constructors; consider early assignment for the needed field |
| `return;` in constructor fails | Java 27 JLS forbids returning a value or `return` inside a constructor body where disallowed | Let the constructor finish normally or throw an exception when initialization cannot proceed |

**Distinguishing syntax errors from design flaws:** Java 27 permits more inside constructors, yet that does not make every inheritance design sound. For logic involving rich state, immutable objects, or external resources, prefer keeping constructors simple, validating invariants clearly, and avoiding exposing `this` during construction.

## 7. Checklist for Writing Constructors in Java 27

1. Identify which direct superclass constructor must be invoked, which arguments need normalization, and which exceptions can arise.
2. If the same class has multiple overloads, form a clear `this(...)` chain without cycles; only one terminal path goes through a superclass constructor.
3. Use the prologue to validate parameters and compute local variables; do not read instance fields or invoke instance methods before the constructor invocation.
4. Assign fields belonging to **this** class early only for a specific reason; check definite assignment and whether field initializers could overwrite the value.
5. When an explicit constructor invocation is needed, place at most one `this(...)` or `super(...)` call directly in the body after the optional prologue. If none is written, ensure the implicit `super()` call is valid.
6. Understand execution order: prologue → invoked constructor → field/instance initializers → epilogue; do not assume the subclass is initialized when the superclass constructor runs.
7. Avoid invoking overridable methods from superclass constructors; do not let `this` escape before the object is ready.
8. For records and enums, follow their dedicated constructor rules instead of manually adding `super(...)`.
9. Compile with the exact Java release and toolchain your project uses, especially when using flexible constructor bodies.

## Official References

- [Oracle Java SE 27 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html) — prologue, epilogue, early construction context, `this` access restrictions, and field assignment before `super(...)`.
- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513) — specification goals and finalization in JDK 25.
- [JLS Java SE 27 §8.8 — Constructor Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.8) — constructor declarations, `this(...)`, `super(...)`, explicit invocations, and default constructors.
- [JLS Java SE 27 §12.5 — Creation of New Class Instances](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-12.html#jls-12.5) — execution order of prologues, constructor chaining, initializers, and epilogues.
- [JLS Java SE 27 §8.10.4 — Record Constructor Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10.4) — canonical, noncanonical, and compact record constructors.
- [Oracle Java SE 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — official status of language changes across releases.
