# Permitted Field Assignments Before super and Object State Access Restrictions

> **Chapter:** Flexible Constructor Bodies
>
> **Version:** Java 25, **JEP 513 — Flexible Constructor Bodies**, is official (does not require `--enable-preview`). This lesson uses semantics that remain applicable in modern Java, clearly distinguishing permitted **field writes** from **reading or exposing the object**, which remains prohibited during early initialization.

## 1. The Problem: Preparing State Before Calling the Superclass

A subclass may need to validate data, prepare parameters for the parent constructor, and establish partial state before the superclass is initialized. This is especially relevant to a non-ideal scenario: the parent constructor calls a method that can be overridden, causing the subclass method to observe fields still holding default values.

In older Java, a `super(...)` or `this(...)` invocation had to come first in a constructor, so code often had to move validation into static helpers, argument expressions, or wait until after `super(...)` to assign fields. **Java 25 finalizes Flexible Constructor Bodies (JEP 513)**: permitting a **prologue** containing selected statements before the explicit constructor invocation.

The most common misconception: "you cannot use `this` before `super`" **is no longer true if taken literally**. Java 25 permits **`this.field = value`** under specific conditions, yet still forbids reading fields, calling instance methods, or passing the `this` reference out.

In this lesson, the focus is not making every constructor longer. The goal is understanding the exact language boundary so you can handle invariants, `final` fields, constructor chaining, and compile errors **without exposing an incompletely initialized object**.

### After This Lesson, You Will Be Able To

1. Distinguish the prologue, explicit `super(...)`/`this(...)`, epilogue, and early construction context.
2. Write simple assignments `this.field = ...` before `super(...)` for **fields declared by the current class without an initializer**.
3. Explain why `this.field++`, `field += 1`, `System.out.println(field)`, and `this.helper()` are invalid before `super(...)`.
4. Handle `blank final` fields, the execution order of field initializers, instance initializers, and constructor chaining.
5. Write tests or trace tables predicting constructor call order and plan controlled JDK upgrades.

## 2. The Java 25 Constructor Model

A constructor with an explicit invocation of another constructor is viewed in three regions:

~~~java
class Parent {
    Parent(int capacity) {
        System.out.println("Parent: " + capacity);
    }
}

class Child extends Parent {
    final String name;

    Child(String rawName, int capacity) {
        // 1) PROLOGUE: validate, compute, eligible field assignments.
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        String cleaned = java.util.Objects.requireNonNull(rawName).strip();
        if (cleaned.isEmpty()) {
            throw new IllegalArgumentException("name is empty");
        }
        this.name = cleaned;       // Valid: blank final belonging to Child.

        // 2) EXPLICIT CONSTRUCTOR INVOCATION.
        super(capacity);

        // 3) EPILOGUE: allowed to access the object after parent constructor.
        System.out.println("Child: " + name);
    }
}
~~~

In this constructor:

- **Prologue**: all statements preceding `super(capacity)`.
- **Early construction context**: the prologue **and** the expressions inside `super(...)`/`this(...)`. Here access to the current instance is restricted.
- **Epilogue**: the statements following the explicit invocation. At this point standard instance access rules take effect, even though the constructor has not yet finished.

Object state at each point:

~~~mermaid
flowchart TD
    A["Allocate object, fields receive default values"] --> B["Child constructor: prologue"]
    B --> C{"Validation exception?"}
    C -->|"Yes"| X["Abort construction, do not call parent constructor"]
    C -->|"No"| D["super(...)"]
    D --> E["Initialize superclass along inheritance chain"]
    E --> F["Child's field initializers / instance initializers"]
    F --> G["Child constructor: epilogue"]
    G --> H["Constructor completes"]
~~~

**Crucial point:** before the parent constructor runs, the JVM has already allocated the object and set fields to default values. Therefore, early assignment can write into the memory of a subclass field. Yet Java still blocks operations that **read or expose the incompletely built instance**.

If a constructor **does not explicitly write** `super(...)` or `this(...)`, the compiler treats an implicit `super()` as sitting at the **start** of the constructor, and all statements you write belong to the **epilogue**. Thus, to change field assignment timing from "after parent" to "before parent," you must write explicit `super()` in the proper position.

## 3. Conditions Permitting Field Assignment Before super

Field assignment in the prologue is a **narrow exception** to early construction context limits. A valid case must satisfy:

1. Use a **simple assignment `=`** to an instance field of **the exact class declaring the constructor**.
2. That field **has no initializer at its declaration** (`int count;` or `final String id;`, not `int count = 0;`).
3. The right-hand side is an expression that can be evaluated **without reading current instance state**. You may use constructor parameters, local variables, constants, static helpers, or another already-supplied object.
4. If `final`, it must still obey **definite assignment / definite unassignment** checks: never assigned twice and assigned on all required paths.
5. Do not use that field in a read operation before the explicit constructor invocation, **even right after assigning it**.

### Valid Example: Assigning Both a Regular Field and a Blank Final

~~~java
// File: EarlyWrite.java
class Base {
    Base() {}
}

public class EarlyWrite extends Base {

    private final String code;    // Blank final: no initializer.
    private int quantity;         // No initializer.

    EarlyWrite(String rawCode, int count) {
        String normalized = java.util.Objects.requireNonNull(rawCode).strip();
        if (normalized.isEmpty() || count <= 0) {
            throw new IllegalArgumentException("Invalid input");
        }

        this.code = normalized;  // Field WRITE permitted.
        quantity = count;        // Simple-name WRITE also permitted.
        super();                 // Explicit superclass constructor.

        // After super(), fields can be read normally.
        System.out.println(code + ":" + quantity);
    }

    public static void main(String[] args) {
        new EarlyWrite(" A-10 ", 3);
    }
}
~~~

~~~bash
javac --release 25 EarlyWrite.java
java EarlyWrite
~~~

Output:

~~~text
A-10:3
~~~

`this.code` is a **write-only exception**; the keyword `this` here does not permit other uses of the instance. Within the same prologue, `this.code` cannot be used as an argument value inside `super(...)`.

## 4. Reading Fields Is Forbidden, Even After Assignment

This is the easiest rule to get wrong. **Being allowed to assign does not mean being allowed to read** before `super(...)`.

~~~java
// Invalid template — ERROR lines are commented out; DO NOT compile as a single block.
class Parent {
    Parent() {}
}

class WrongAccess extends Parent {
    int value;

    WrongAccess(int input) {
        this.value = input;             // OK: simple assignment.
        // int current = this.value;    // ERROR: reading current instance field.
        // int also = value;            // ERROR: unqualified read is also prohibited.
        // System.out.println(value);   // ERROR: implicitly reads field.
        // this.value++;                // ERROR: ++ both reads and writes.
        // value += 1;                  // ERROR: compound assignment reads before writing.
        // System.out.println(this);    // ERROR: exposes this externally.
        // inspect();                    // ERROR: calls instance method.
        // this.inspect();               // ERROR: calls via this.
        // super.toString();             // ERROR: calls via super.
        super();

        int after = this.value;         // OK: past explicit super().
        System.out.println(after);
    }

    void inspect() {}
}
~~~

| Statement in the prologue | Valid? | Why |
| --- | --- | --- |
| `this.value = input;` | **Yes** | Direct assignment to a field declared by the current class, no initializer. |
| `value = input;` | **Yes** | Left-hand side is a field of the current class, not a read operation. |
| `int copy = value;` | **No** | Reads a field of the current instance. |
| `int copy = this.value;` | **No** | `this` cannot be used to fetch a field value early. |
| `value += 1;` | **No** | `+=` must read the old value. |
| `this.value++;` | **No** | `++` must read the old value. |
| `process(this);` | **No** | Leaks a reference to the uninitialized object. |
| `this.process();`, `process();` | **No** | Calls a method on the instance under construction. |
| `super.value = input;` | **No** | Cannot use `super` to access instance fields in an early context. |
| `int doubled = input * 2;` | **Yes** | Reads only constructor parameters/local variables. |
| `int checked = Math.max(input, 1);` | **Yes** | Calls static method; does not touch current instance. |

To compute derived values from a normalized value, keep it in a **local variable** and assign fields from that; do not "read back" the field in the prologue:

~~~java
class FormData {
    final String normalized;
    final int length;

    FormData(String raw) {
        String local = java.util.Objects.requireNonNull(raw).strip();
        this.normalized = local;
        this.length = local.length();  // OK: reads local, not a field.
        super();
    }
}
~~~

In this example, `local.length()` invokes a method on an **already-existing local reference**, not a method on the `FormData` object under construction. Java does not forbid all instance method calls in the prologue; what is prohibited is calling methods on the **current instance** (or depending on the incomplete instance).

## 5. Only Fields Without a Declaration Initializer May Be Early-Assigned

The difference between these two declarations determines whether assigning before `super()` is valid:

~~~java
class Parent {
    Parent() {}
}

class Allowed extends Parent {
    int count;            // No initializer.

    Allowed(int count) {
        this.count = count; // OK.
        super();
    }
}
~~~

~~~java
// INTENTIONALLY INVALID EXAMPLE: does not compile on Java 25.
class Disallowed extends Parent {
    int count = 0;        // Has a declaration initializer.

    Disallowed(int count) {
        this.count = count; // ERROR: cannot assign initialized field before super.
        super();
    }
}
~~~

**Reason:** with `super(...)`, **field initializers** and **instance initializer blocks** of the subclass execute **after the superclass constructor completes**. If a field already had an initializer at declaration, assigning early only to have the initializer overwrite it would cause confusion. Java 25 blocks early assignment on such fields.

Do not write `int count = 0;` just to "manually set the default": an `int` instance field already gets default value `0` from the JVM. Likewise, **do not remove a meaningful business initializer** merely to use the new feature. If a default value is intentionally declared, keep assigning after `super(...)` or revisit the design.

### Instance Initializer Blocks Must Also Be Considered

~~~java
class ResettingChild extends Parent {
    int retries;           // No declaration initializer.

    {
        retries = 99;      // Instance initializer runs after super().
    }

    ResettingChild(int requested) {
        this.retries = requested;  // Allowed early because field has no initializer.
        super();
        System.out.println(retries); // 99, not requested.
    }
}
~~~

An early assignment may be **syntactically valid** yet fail to produce the **final state** you expect, because an instance initializer block can overwrite it later. For **blank final** fields, definite assignment rules forbid assigning multiple times along the same path; do not extrapolate from the mutable-field example above to think overwriting `final` is valid.

## 6. Blank Final: A Highly Valuable Use Case

A blank final field is a `final` field **without a value assigned at its declaration**:

~~~java
final String requestId;
~~~

Java 25 allows assigning this field in the prologue via `this.requestId = ...`, provided there is no duplicate assignment afterward and all normal completion paths assign it before the constructor exits.

~~~java
// File: RequestEnvelope.java
class Envelope {
    Envelope(int payloadSize) {
        if (payloadSize < 0) {
            throw new IllegalArgumentException("Negative size");
        }
    }
}

public class RequestEnvelope extends Envelope {
    private final String requestId;

    RequestEnvelope(String rawId, int size) {
        String clean = java.util.Objects.requireNonNull(rawId).strip();
        if (clean.isBlank()) {
            throw new IllegalArgumentException("Request id required");
        }
        this.requestId = clean;      // Blank final assigned exactly once.
        super(size);                 // Do not use this.requestId in arguments.
    }

    String requestId() { return requestId; }

    public static void main(String[] args) {
        System.out.println(new RequestEnvelope(" R-7 ", 128).requestId());
    }
}
~~~

### Avoiding a Second Assignment

~~~java
// INTENTIONALLY INVALID: final field assigned twice.
class BadFinal extends Envelope {
    final String requestId;

    BadFinal(String raw) {
        this.requestId = raw;             // Early assignment.
        super(raw.length());
        // this.requestId = raw.strip();  // ERROR if uncommented: second assignment.
    }
}
~~~

If normalization is needed, compute into a **local variable** first and then assign once. With multiple `if/else` branches, the compiler uses definite assignment rules to check every path; `final` does not become a mutable field just because Java 25 has a prologue.

## 7. Initialization Order and Superclasses Calling Overridden Methods

Java has always allowed a superclass constructor to call an overridable method, though it is a **risky design** because the subclass has not finished initializing at that point. Sometimes JEP 513 helps mitigate the hazard of reading default field values.

### 7.1. Assigning After super: Overridden Method Sees Default Value

~~~java
// File: VirtualDispatchDemo.java
class Base {
    Base() {
        onCreated();
    }

    void onCreated() {}
}

class LateChild extends Base {
    final int id;

    LateChild(int id) {
        super();
        this.id = id;
    }

    @Override
    void onCreated() {
        System.out.println("LateChild: " + id);
    }
}

class EarlyChild extends Base {
    final int id;

    EarlyChild(int id) {
        this.id = id;     // Early write, no read.
        super();
    }

    @Override
    void onCreated() {
        System.out.println("EarlyChild: " + id);
    }
}

public class VirtualDispatchDemo {
    public static void main(String[] args) {
        new LateChild(42);
        new EarlyChild(42);
    }
}
~~~

Output:

~~~text
LateChild: 0
EarlyChild: 42
~~~

In `EarlyChild`, the `id` field has already been written before `Base()` invokes `onCreated()`. However, **this is no reason to encourage parent constructors to call overridable methods**:

- Other fields of the subclass may still be uninitialized.
- Subclass instance initializers have not yet executed.
- The object can leak through callbacks or listeners inside the parent constructor.
- A minor subclass change can break superclass assumptions in the future.

**Preferred design:** avoid calling overridable methods from constructors; complete construction first and then trigger callbacks, or use an explicit factory/lifecycle phase. Early assignment is a mechanism to understand for existing code or special invariants, not a substitute for good lifecycle design.

### 7.2. Detailed Timeline

| Stage | `LateChild(42)` | `EarlyChild(42)` |
| --- | --- | --- |
| Allocation | `id = 0` | `id = 0` |
| Prologue | Empty | `id = 42` |
| `Base()` constructor | Calls override, reads `0` | Calls override, reads `42` |
| Subclass instance initializers | Run after `Base()` | Run after `Base()` |
| Epilogue | Assigns `id = 42` | No need to assign again |
| After completion | `42` | `42` |

If `id` had an initializer at declaration (`final int id = 1;`), you could not perform the early assignment `this.id = 42` as shown above. Do not overlook the rules of Section 5.

## 8. Valid Prologue for Validation and Local Variables

Not every constructor needs to assign fields before `super`. **Practical value often comes from validation and local computation**:

~~~java
// File: CheckedCapacity.java
class Capacity {
    Capacity(int value) {
        System.out.println("Base capacity: " + value);
    }
}

public class CheckedCapacity extends Capacity {

    CheckedCapacity(int requested) {
        if (requested <= 0) {
            throw new IllegalArgumentException("Capacity must be positive");
        }
        int aligned = Math.multiplyExact(requested, 2);
        super(aligned);        // Uses local variable, does not read fields.
    }

    public static void main(String[] args) {
        new CheckedCapacity(4);
    }
}
~~~

Here `Math.multiplyExact` can be called because it is a **static method**. If `requested` is invalid, `throw` occurs **before starting the parent constructor call**; side effects in the parent constructor never occur. Similarly, `Objects.requireNonNull(param)` or methods on parameter objects can be used as long as they do not access the current instance.

### Do Not Hide super Inside if

~~~java
// INTENTIONALLY INVALID: explicit constructor invocation cannot be placed in a branch.
class ConditionalChild extends Capacity {
    ConditionalChild(int value) {
        // if (value > 0) {
        //     super(value);   // ERROR: invalid position.
        // } else {
        //     super(1);       // ERROR: invalid position.
        // }
        // This example is commented out so it does not become runnable code.
        super(value > 0 ? value : 1); // One clear constructor invocation.
    }
}
~~~

A constructor body may contain multiple statements, yet still has **at most one explicit constructor invocation** per JLS grammar. Never call `super(...)` twice or place it inside a lambda, loop, or conditional branch to "pick a constructor."

## 9. this(...) Also Has a Prologue, Yet Watch Out for final Fields

JEP 513 is not restricted to `super(...)`; a constructor can validate and compute before `this(...)` when delegating to another constructor **of the same class**.

~~~java
// File: UserSession.java
public class UserSession {
    private final String id;
    private final int timeoutSeconds;

    UserSession(String id, int timeoutSeconds) {
        this.id = id;
        this.timeoutSeconds = timeoutSeconds;
    }

    UserSession(CharSequence rawId) {
        String normalized = java.util.Objects.requireNonNull(rawId)
                .toString().strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("id is empty");
        }
        this(normalized, 30); // Statements preceding this(...).
    }

    public static void main(String[] args) {
        var session = new UserSession(new StringBuilder(" S-8 "));
        System.out.println(session.id + ":" + session.timeoutSeconds);
    }
}
~~~

Output:

~~~text
S-8:30
~~~

**Do not assign a blank final before `this(...)` and let the target constructor assign it again.** JLS §16 requires the class's blank final fields to be **definitely unassigned** after the argument list of an alternate constructor invocation. In most designs, let the **target** constructor take responsibility for assigning final fields; delegating constructors should only normalize and validate parameters via local variables.

~~~java
// INTENTIONALLY INVALID if uncommented: assigning final before delegating via this(...).
class BadDelegation {
    final int id;

    BadDelegation(int id) {
        this.id = id;
    }

    BadDelegation(String text) {
        int parsed = Integer.parseInt(text);
        // this.id = parsed; // ERROR: blank final cannot be assigned before this(...).
        this(parsed);
    }
}
~~~

**A constructor cannot directly or indirectly invoke itself** through a `this(...)` chain. This rule is unchanged in Java 25.

## 10. Access Rules: What Can and Cannot Be Used Before super

### 10.1. Summary

| Operation in the prologue of `Child` | Permitted? | Explanation |
| --- | --- | --- |
| Check constructor parameters, use local variables | Yes | Does not access current instance. |
| Call `Objects.requireNonNull(value)`, `Math.max(...)` | Yes | Static methods process inputs only. |
| Call `value.strip()` when `value` is a parameter | Yes | Method on a passed-in object, not `this`. |
| `this.own = value` | Conditionally | `own` must be declared by `Child`, with no initializer. |
| `own = value` | Conditionally | Same: `own` is a field of the same class with no initializer. |
| `this.own++`, `own += n` | No | Reads the current value. |
| `int copy = own`, `log(own)` | No | Reads a field of the current instance. |
| `inherited = value`, `super.inherited = value` | No | Cannot assign/read inherited fields via current instance in early context. |
| `this.doWork()`, `doWork()` | No | Instance method of current instance. |
| `System.out.println(this)` | No | Exposes reference to current instance. |
| `staticCounter++` (accessible static field) | Language-valid | Though global side effects in constructors are generally discouraged. |
| Using `Outer.this` from the early context of an *inner class* | Conditionally | Can access an already-existing outer instance; distinct from `this` of the inner instance under construction. |

### 10.2. Instance Inner Class of the Class Currently Under Construction

~~~java
// INTENTIONALLY INVALID if uncommented.
class Outer {
    class Inner {}

    Outer() {
        // Inner inner = new Inner(); // ERROR before super(): requires unready Outer.this.
        super();
        Inner inner = new Inner();    // OK after super().
    }
}
~~~

In the prologue of **an inner class**, `Outer.this` refers to an already-existing outer object and may follow different rules. However, do not infer that you can instantiate an inner class of **the object currently under construction** before `super()`.

## 11. Records and Enums: Do Not Apply Outside Their Scope

### Record

A record has a canonical constructor managing component fields; **a record constructor cannot call `super(...)`**. However, a **non-canonical constructor** can place validation and local computations before the required `this(...)` invocation:

~~~java
// File: Dimensions.java
public record Dimensions(int width, int height) {

    public Dimensions(int side) {
        if (side <= 0) {
            throw new IllegalArgumentException("side must be positive");
        }
        int value = Math.multiplyExact(side, 2);
        this(value, value);
    }
}
~~~

In a record, **do not attempt to assign component fields directly in a non-canonical constructor before `this(...)`**. The delegating constructor must invoke the canonical constructor; the cleanest pattern is passing normalized arguments into `this(...)` as shown above.

### Enum

An enum constructor cannot explicitly call `super(...)`. Do not copy `this.field = ...; super();` examples from regular classes into enums. Enum-specific restrictions and constant creation semantics must be preserved; use ordinary enum constructors for immutable parameters rather than trying to use JEP 513 to turn enums into objects with arbitrary lifecycles.

## 12. Java 25 Compatibility and Upgrade Strategy

JEP 513 went through multiple preview rounds in earlier JDKs, yet **became final in Java 25**. Examples using `super(...)` after statements and early field assignments under these rules **do not need `--enable-preview` when compiling with JDK 25**.

~~~bash
java -version
javac --release 25 -d out EarlyWrite.java
java -cp out EarlyWrite
~~~

Run commands only for example files that actually exist. If you follow along and save multiple snippets into the same directory, name them after their `public class` so the separate examples' `Parent`/`Base` classes do not collide.

### Compatibility Matrix

| Project Type | Decision |
| --- | --- |
| Internal application running strictly on Java 25+ | Can use flexible constructor bodies if it reduces complexity and has clear tests. |
| Service upgrading from Java 21 to 25 | Separate **upgrading the runtime** from adopting **new syntax**; do not bulk-refactor before regression tests pass. |
| Library still advertising Java 17/21 support | Do not put prologues with field assignments before `super(...)` into sources compiled with `--release 17/21`. |
| Library raising minimum JDK to 25 | Publish the new requirement and test with the toolchain and all key consumers. |
| Code generated by generators/Lombok | Verify compiler/IDE/annotation processor versions support JDK 25 syntax; do not infer support solely from `java -version`. |
| Preview examples from Java 22–24 | Re-read JEP 513/JLS SE 25; do not equate preview docs with final rules. |

This is a **language** feature; it does not by itself improve throughput, GC, AOT cache, or JFR. For critical services, the value of the change lies primarily in correctness and initialization structure; performance still needs separate measurement if relevant.

## 13. Common Compile Error Diagnostic Table

| Symptom / code pattern | Cause | Resolution |
| --- | --- | --- |
| `cannot reference this before supertype constructor...` on `System.out.println(this)` | Exposing current instance. | Remove `this` reference from the prologue. |
| Error on `this.field++` | `++` reads the old field value. | Compute via local/param and assign with `=`, or move after `super`. |
| Error on `int x = this.field;` | Cannot read field before explicit invocation. | Use a local variable; read only after `super(...)`. |
| Error assigning initialized field | Field has a declaration initializer. | Assign after `super(...)` or keep the initializer; do not delete intentional defaults. |
| Error `final field already assigned` | Blank final assigned multiple times or across two constructors. | Give a single place responsibility for assignment and check all paths. |
| Error on `this.foo()` / `super.foo()` | Cannot call instance methods on current instance in prologue. | Use a static helper or parameter method; call instance methods after `super`. |
| Invalid assignment `super.field = value` | Accessing superclass portion before it is initialized. | Let superclass initialize its fields via constructor params/API. |
| `super(...)` placed inside `if` | Grammar allows invocation only at the top-level position, not in branches. | Validate in prologue; use expression/local variable to pick argument. |
| Prologue assigns field, yet value changes after constructor | Instance initializer block/field initializer runs after `super(...)`. | Check initialization order and avoid unnecessary early assignment. |
| Source runs on Java 25 yet fails on 21 | Syntax not final in earlier releases, class file target is higher. | Pin `--release` to the minimum JDK and test older versions. |

**Important:** exact diagnostic messages from `javac`/IDEs can vary between minor releases or compiler tools. Check the JDK version, source/release level, and actual code before diagnosing; the table describes **causes**, not a claim that every compiler prints the exact same string.

## 14. Hands-On Exercises

### Exercise A — Assigning a Blank Final Before super

Create `Ticket.java` containing `TicketBase(int seat)` and `Ticket(String code, int seat)`. In `Ticket`:

1. Declare `private final String normalizedCode;` **without an initializer**.
2. Validate `seat > 0`; compute `String normalized = code.strip().toUpperCase(java.util.Locale.ROOT)` from input.
3. Assign `this.normalizedCode = normalized` before `super(seat)`.
4. Print the field to console after `super(...)`; test empty code and invalid seat.

**Pass criteria:** no field reads in prologue, blank final not assigned twice, and invalid inputs do not trigger parent constructor side effects.

### Exercise B — Predicting Compilation

With `int retries;` (no initializer) in the subclass, mark each line in the prologue as **valid/invalid** and explain why:

~~~java
this.retries = 3;
int local = 3 * 2;
// int copy = retries;
// retries += 1;
// this.toString();
super();
~~~

Try uncommenting each failing line **in a separate example class**. Do not uncomment all of them at once, as the first error will mask the rest. Compare your findings against JLS SE 25 and the table in Section 4.

### Exercise C — Analyzing the Difference with an Initializer

Compare two subclasses:

- Class X: `int quantity;` and `this.quantity = value; super();`.
- Class Y: `int quantity = 1;` and the same code.

**Questions:** which one compiles? If you change Class Y to assign after `super()`, what is the final value? How would adding an instance initializer block to Class X affect it?

### Exercise D — Parent Constructor Calling an Overridden Method

Run `VirtualDispatchDemo` from Section 7 and record the two printed values. Then **redesign** it: remove the callback from `Base()`, and provide a `start()` method called **after construction completes**. Explain why the new design is safer even though Java 25 allows early assignment.

### Exercise E — Constructor Chaining

Write two overloads of `Session`:

- `Session(String normalized, int timeout)` assigns the blank final fields.
- `Session(CharSequence raw)` computes a local, validates, and calls `this(normalized, 30)`.

**Constraint:** the second overload **must not assign final fields before `this(...)`**. Write tests verifying values and invalid inputs.

## 15. Checklist for Adopting in a Modern Codebase

Before using field assignment before `super(...)` in real code:

- [ ] **JDK 25+** and compatible source/release target; no preview flags enabled for finalized JEP 513.
- [ ] **Explicit `super(...)`** in the right place; do not mistake a body with only implicit `super()` for a prologue.
- [ ] The assigned field belongs to **the current class** and **has no declaration initializer**.
- [ ] Uses **`=`**; does not read current instance via `field`, `this.field`, `++`, `+=`, or method calls.
- [ ] For blank final fields, **definite assignment** is verified with no duplicate assignments across constructors/initializers.
- [ ] No calls to `this`/`super` methods and no leaking references to the object under construction.
- [ ] Reviewed field initializers and instance initializer blocks that could overwrite state after `super`.
- [ ] Fields are not assigned before `this(...)` when the target constructor owns final field assignment.
- [ ] Validation depends only on appropriate input/local/static state; exception cases are tested.
- [ ] Do not use JEP 513 as an excuse for a superclass to call overridable methods in constructors; revisit the lifecycle if possible.
- [ ] Compiled and tested with **real JDK 25**, not merely trusting IDE highlights, and not running "automated migrations" across stable constructors.

### Official Documentation

1. [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513) — final feature in JDK 25 and design motivation.
2. [Java SE 25 Language Guide — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html) — prologue, early construction context, field assignment before `super(...)`, records, and nested classes.
3. [Java SE 25 JLS §8.8.7 — Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7) — prologue/epilogue syntax and implicit invocation.
4. [Java SE 25 JLS §8.8.7.1 — Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7.1) — invocation restrictions and initialization order.
5. [Java SE 25 JLS §16 — Definite Assignment](https://docs.oracle.com/javase/specs/jls/se25/html/jls-16.html) — blank final assignment and checks during delegation via `this(...)`.
6. [Java SE 25 JLS §15.8.3 — `this`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.8.3) and [§15.11.2 — `super`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.11.2) — conditions for using references in early construction contexts.
7. [Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — JEP 513's place among Java 25 language changes.

**Conclusion:** Java 25 permits **controlled writes** to subclass fields before `super(...)`, which is especially helpful for **blank final** fields or enforcing invariants before superclass initialization. However, **reading the current instance, calling methods on it, accessing superclass state, or letting `this` escape** remain prohibited. Understanding the difference between **write** and **read**, the order **prologue → parent constructor → initializers → epilogue**, and final assignment rules is the safe, lasting way to apply JEP 513.
