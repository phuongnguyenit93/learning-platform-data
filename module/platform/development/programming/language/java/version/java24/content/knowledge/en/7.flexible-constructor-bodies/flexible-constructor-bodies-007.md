# Diagnosing Forbidden Code Before an Explicit Constructor Invocation

## 1. Objective and Version Scope

**Flexible Constructor Bodies** allow preparatory work before a constructor invokes `super(...)` or `this(...)`. This change is especially useful for validating input data, computing arguments to pass to the superclass, or initializing certain subclass fields early. However, the object being constructed **has not finished initializing**, so the compiler still forbids many accesses to `this`, `super`, and instance members.

This lesson belongs to the **Flexible Constructor Bodies** chapter of the Java 24 module; the specific topic is **diagnosing code forbidden before an explicit constructor invocation**. The focus is distinguishing valid snippets from error-inducing ones, tracing causes according to the specification, and providing safe fixes.

**Status by version:**

| Java Version | Status | Implications for Source Code |
| --- | --- | --- |
| Java 22 | JEP 447 — *Statements before `super(...)`* (Preview) | First experimental release; did not yet allow certain field initializations available later |
| Java 23 | JEP 482 — *Flexible Constructor Bodies* (Second Preview) | Expanded to allow assigning fields before another constructor call under strict conditions |
| **Java 24** | **JEP 492 — Third Preview** | Must enable `--enable-preview` when testing constructors with a prologue before `super(...)`/`this(...)` |
| **Java 25 and later** | **JEP 513 — Final** | Now a standard feature; preview flags are no longer needed **solely** for flexible constructor bodies |

The core rules in this lesson **still apply in modern Java programming**, as the feature was standardized in Java 25. The preview commands below target **Java 24** specifically; for production deployment, choose a supported JDK and verify the exact compiler and runtime in use.

After this lesson, you will be able to:

1. Identify the **prologue**, **explicit constructor invocation**, **epilogue**, and **early construction context**.
2. Recognize errors involving direct/indirect `this` access, reading instance fields, invoking instance methods, using `super.*`, instantiating inner classes, and premature `return`.
3. Distinguish valid **direct assignments to eligible fields** from reading, incrementing, compound assignment, or assigning fields with initializers, which are forbidden.
4. Diagnose syntax errors when placing `super(...)`/`this(...)` in the wrong place, inside `if`/`try` branches, or forming constructor invocation cycles.
5. Run valid examples on JDK 24 and migrate them to JDK 25+ without carrying over unnecessary preview mechanisms.

Official sources: [JEP 492](https://openjdk.org/jeps/492), [Oracle JDK 24 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/24/language/flexible-constructor-bodies.html), [Java 24 JLS supplement for JEP 492](https://docs.oracle.com/en/java/javase/24/docs/specs/flexible-constructor-bodies-jls.html), and [JEP 513](https://openjdk.org/jeps/513).

## 2. Three Regions of a Constructor: Where Is the Error?

Under the Java 24 preview JLS, a constructor can have the form:

```text
ConstructorBody:
    { [BlockStatements] }
    { [BlockStatements] ExplicitConstructorInvocation [BlockStatements] }
```

If there is an **explicit** `super(...)` or `this(...)` call, the statements before it form the **prologue**, the constructor call in the middle is the **explicit constructor invocation (ECI)**, and the statements after it form the **epilogue**:

```java
class Parent {
    Parent(int value) { }
}

class Child extends Parent {
    private final int size;

    Child(int raw) {
        int normalized = Math.max(raw, 0); // (1) prologue: valid
        size = normalized;                 // (2) prologue: valid direct assignment
        super(normalized);                 // (3) explicit constructor invocation
        System.out.println("ready");     // (4) epilogue
    }
}
```

The **early construction context** includes **the entire prologue and the expressions inside the ECI call**, such as the argument `super(normalized)` or `this(normalized)`. Restrictions on accessing the incomplete object apply to both regions. Once the ECI finishes and execution enters the epilogue, the constructor can use instance members under standard Java rules.

One common misdiagnosis: if a constructor **does not write an explicit `super(...)` or `this(...)`**, Java inserts an implicit `super()` at the beginning of the constructor (aside from the special case of `Object`). In that situation, the visible statements sit in the **epilogue**, not in a prologue where `super()` can arbitrarily shift later. If the superclass has no matching no-arg constructor, an explicit `super(args)` must be written.

## 3. Quick Diagnostic Table for Statements Before `super(...)` / `this(...)`

The examples below assume every statement is placed **before an explicit constructor invocation** in JDK 24 with preview enabled.

| Code snippet | Valid? | Rule and resolution |
| --- | --- | --- |
| `int n = Integer.parseInt(raw);` | **Yes** | Computed from parameters/locals; does not need the object under initialization |
| `if (n < 0) throw new IllegalArgumentException();` | **Yes** | Validates and throws early, before calling the superclass constructor |
| `int n = Config.DEFAULT_SIZE;` | **Yes** | Reads a `static` member via class name |
| `this` in `log(this)` | **No** | Exposes a reference to an uninitialized object |
| `System.out.println(this)` | **No** | Error even if only logging: still accesses `this` |
| `int n = value;` when `value` is an instance field | **No** | Reads a field of the current object prematurely |
| `value++` or `value += 2` | **No** | Compound operations must read the field's old value |
| `this.value = n;` on a same-class field **without an initializer** | **Yes** | Valid exception: direct **simple `=` assignment** in the prologue |
| `this.value = n;` when declared `int value = 1;` | **No** | Field has an initializer in its declaration, so early assignment is forbidden |
| `this.value = this.other;` | **No** | Left side may be valid, but right side **reads an instance field** |
| `validate(n);` when `validate` is an instance method of the current class | **No** | Implicitly invokes via `this` |
| `Checks.validate(n);` with a `static` method | **Yes** | Does not access the instance under construction |
| `super.value`, `super.validate()`, or `super::validate` | **No** | Accessing members via `super` before the ECI is illegal |
| `new Inner()` where `Inner` is a non-static inner class of the current class | **No** | Requires an enclosing instance not yet initialized |
| `Runnable r = () -> this.value = n;` | **No** | The field assignment exception cannot be used **inside a lambda/inner class** in an early context |
| `if (bad) return;` where the `return` target is the constructor | **No** | `return` may not appear in the **prologue** |
| `if (bad) throw new IllegalArgumentException();` | **Yes** | `throw` is allowed before the ECI; object creation fails when thrown |
| `if (flag) super(1); else super(2);` | **No** | ECI must be a direct statement of the constructor body, not inside branches |

**Rule of thumb:** Before the ECI, you can **prepare data** and **directly assign certain fields of this class**, but you must not **observe, invoke methods on, or pass the `this` reference of the object under construction**. This is a constraint of the **early construction context**, no longer the old rule that "`super(...)` must always be on the first line".

## 4. Errors Accessing `this` and Instance Members

### 4.1. Using `this` to Read, Call Methods, or Pass Elsewhere

**Invalid — trying to log the object before `super(...)`:**

```java
class Parent {
    Parent(int id) { }
}

class BadLog extends Parent {
    BadLog(int id) {
        System.out.println(this); // ERROR: references object under construction
        super(id);
    }
}
```

You cannot work around this by writing `System.out.println(toString());`, because `toString()` is still an **instance method** implicitly invoked on `this`. Inside `super(...)` arguments, `super(toString().length())` is equally forbidden.

**Valid — log parameters or move logging to the epilogue:**

```java
class GoodLog extends Parent {
    GoodLog(int id) {
        System.out.println("id=" + id); // log input data
        super(id);
        System.out.println(this);        // in epilogue, valid
    }
}
```

Logging `this` after the ECI is **syntactically valid**, though in API design you should still avoid publishing an object whose other initialization steps have not finished. In particular, do not pass `this` to threads, callbacks, or registries from a constructor if it can wait until the object is complete.

### 4.2. Reading Fields, Incrementing Fields, or Using Compound Assignment Operators

**Invalid — any line that reads state is forbidden in the prologue:**

```java
class BadRead extends Parent {
    int count;

    BadRead(int input) {
        int old = count;    // ERROR: reading instance field
        count++;            // ERROR: must read old count before incrementing
        count += input;     // ERROR: compound assignment needs old value
        super(input);
    }
}
```

**Valid — compute using local variables and do a simple assignment:**

```java
class GoodAssignment extends Parent {
    int count;

    GoodAssignment(int input) {
        int computed = Math.max(0, input);
        count = computed;  // VALID: direct assignment to a field without an initializer
        super(computed);
    }
}
```

`this.count = computed;` is also valid here: `this` is permitted **only** as the left-hand side of a simple assignment to an eligible field. Do not extrapolate this to mean `this` can be read, passed as an argument, or used to call methods.

### 4.3. Fields With an Initializer or Inherited Fields

**Invalid — field already initialized in declaration:**

```java
class BadInitializedField extends Parent {
    int count = 10;

    BadInitializedField(int input) {
        count = input; // ERROR: field has an initializer at declaration
        super(input);
    }
}
```

This is not merely a warning about "the value getting overwritten". In Java 24, assigning a field that has an initializer **is forbidden directly in the prologue**. If there is a valid reason to initialize before the superclass constructor, remove the initializer from the declaration and assign with simple `=` in the prologue; if early initialization is unnecessary, move the assignment to the epilogue.

**Invalid — superclass field:**

```java
class ParentWithField {
    protected int code;
    ParentWithField(int value) { code = value; }
}

class BadInherited extends ParentWithField {
    BadInherited(int input) {
        code = input; // ERROR: field belongs to superclass, cannot be assigned in early context
        super(input);
    }
}
```

Do not try to fix it with `super.code = input`: accessing `super.code` before the ECI is also forbidden. Let **the superclass initialize its own field** via `super(input)` arguments, or handle it after the ECI according to the superclass contract.

### 4.4. Calling Instance Methods, Even Without Writing `this`

**Invalid:**

```java
class BadValidation extends Parent {
    private int normalize(int value) { return Math.max(value, 0); }

    BadValidation(int raw) {
        int normalized = normalize(raw); // ERROR: implicit instance method call via this
        super(normalized);
    }
}
```

**Valid — use a pure `static` method or local variables:**

```java
class GoodValidation extends Parent {
    private static int normalize(int value) { return Math.max(value, 0); }

    GoodValidation(int raw) {
        int normalized = normalize(raw);  // VALID: static method
        super(normalized);
    }
}
```

`normalize(raw)` is valid here because `normalize` is declared **`static`**. When diagnosing an unqualified method call, inspect the method declaration or read the compiler error to determine whether it is **`static`** or **instance**, rather than guessing from the call syntax.

## 5. Errors Involving `super`, Inner Classes, Lambdas, and `return`

### 5.1. `super(...)` Is a Valid ECI; `super.field` / `super.method()` Are Not

```java
class Base {
    protected int value;
    Base(int value) { this.value = value; }
    void check() { }
}

class BadSuperAccess extends Base {
    BadSuperAccess(int value) {
        // super.check();   // ERROR before ECI
        // int old = super.value; // ERROR before ECI
        super(value);        // VALID: explicit constructor invocation
        super.check();       // VALID: after ECI
    }
}
```

Do not confuse `super(value);` (**constructor invocation**) with `super.check();` (**calling a superclass instance method**). In the snippet above, the two erroneous lines are commented out so the remaining code compiles.

### 5.2. Instantiating Non-Static Inner Classes Often Requires Implicit `this`

```java
class BadInner extends Parent {
    class Worker { }
    static class StaticWorker { }

    BadInner(int input) {
        // Worker worker = new Worker(); // ERROR: needs BadInner.this
        StaticWorker worker = new StaticWorker(); // VALID
        super(input);
    }
}
```

`new Worker()` requires an **enclosing instance** of `BadInner` and is therefore forbidden in an early construction context. A `static` nested class does not require `BadInner.this`, so it can be instantiated in the prologue. There are cases where an inner class is enclosed in **another enclosing object** that is already initialized and accessible; in such cases, accurately identify **which object** is the early construction target instead of assuming all nested classes are forbidden.

### 5.3. Field Assignment Inside a Lambda/Inner Class Does Not Qualify for the Exception

**Invalid even if the lambda is only meant to run later:**

```java
class BadCapture extends Parent {
    int count;

    BadCapture(int input) {
        Runnable assign = () -> this.count = input; // ERROR in early context
        super(input);
        assign.run();
    }
}
```

The Java 24 JLS prohibits field assignment inside a **lambda or inner class declaration** situated in the prologue, even when execution is intended after `super(...)`. Move creation of lambdas depending on `this` to the epilogue, or capture only local/argument data and use a `static` function that does not access the object.

### 5.4. `return` in the Prologue Is Forbidden; Use `throw` for Input Validation

**Invalid:**

```java
class BadEarlyReturn extends Parent {
    BadEarlyReturn(int input) {
        if (input < 0) return; // ERROR: return targeting the constructor in prologue
        super(input);
    }
}
```

**Valid — reject invalid arguments with an exception:**

```java
class CheckedChild extends Parent {
    CheckedChild(int input) {
        if (input < 0) {
            throw new IllegalArgumentException("input must be non-negative");
        }
        super(input);
    }
}
```

`throw` can **complete abruptly** without running the superclass constructor when input is invalid. Meanwhile, `return;` **in the epilogue** can be valid under Java 24 constructor rules. If throwing a checked exception, standard `throws`/`catch` rules still apply.

## 6. Placement of `super(...)` and `this(...)`: No Arbitrary Branching

Flexible Constructor Bodies do not turn an ECI into an ordinary method call. Java 24 permits **statements before the ECI**, but the ECI itself must still be **a single explicit constructor invocation appearing directly in the constructor body**. Placing it inside an `if`, loop, `try`, or nested block does not match the ECI grammar.

**Invalid — two constructor calls in two branches:**

```java
class BadBranch extends Parent {
    BadBranch(int input) {
        if (input < 0) {
            super(0);      // ERROR: ECI inside if
        } else {
            super(input);  // ERROR: ECI inside else
        }
    }
}
```

**Valid — determine the argument first, call the constructor once:**

```java
class GoodBranch extends Parent {
    GoodBranch(int input) {
        int normalized = input < 0 ? 0 : input;
        super(normalized);
    }
}
```

Similarly, **do not** write `try { super(input); } catch (...) { ... }`; handle errors during computation/validation in the prologue and invoke `super(...)` directly. A constructor cannot call both `this(...)` and `super(...)`, and constructor chaining must not form a cycle `A() -> A(int) -> A()`.

**Delegating with `this(...)` remains valid:**

```java
class Delegating {
    private final int amount;

    Delegating(String raw) {
        int parsed = Integer.parseInt(raw); // local computation
        if (parsed < 0) throw new IllegalArgumentException("negative");
        this(parsed);                       // single direct ECI
    }

    Delegating(int amount) {
        this.amount = amount;               // no explicit ECI needed
    }
}
```

Do not use field assignments in a prologue before `this(...)` as a substitute for constructor chaining: **definite assignment** rules for `final` fields and preventing overwrites are still checked. A clearer approach is validating/computing arguments before delegating and letting the target constructor initialize fields.

### Another Case: Omitting an Explicit ECI Is Not a Way to Skip `super()`

```java
class NeedsArg {
    NeedsArg(int count) { }
}

class BadImplicitSuper extends NeedsArg {
    BadImplicitSuper(int count) {
        System.out.println(count); // ordinary statement
        // No super(count) written: compiler attempts implicit super() and errors
    }
}
```

When the superclass only provides `NeedsArg(int)`, Java cannot synthesize a valid implicit `super()` call. Fix it with an **explicit** `super(count);`, placed after valid checks/computations in the prologue. This is a **missing matching constructor** error, not a `this`-reference error or a missing preview flag.

## 7. Early Field Initialization: A Useful Exception Requiring Accurate Diagnosis

An important application of this feature is preventing a superclass constructor from **calling an overridden method** while subclass fields still hold default values.

```java
class CallbackBase {
    CallbackBase() { describe(); }
    void describe() { }
}

class SafeCallbackChild extends CallbackBase {
    final int id;                 // NO initializer at declaration

    SafeCallbackChild(int input) {
        if (input <= 0) throw new IllegalArgumentException("id must be positive");
        id = input;               // early assignment to a field of this class
        super();                  // superclass can call describe() after id is assigned
    }

    @Override void describe() {
        System.out.println("id=" + id);
    }

    public static void main(String[] args) {
        new SafeCallbackChild(42);
    }
}
```

On JDK 24 with preview enabled, the example prints:

```text
id=42
```

**Why is this valid?** `id = input` is a simple assignment to a field declared by **`SafeCallbackChild` itself**, without an initializer and not inside a lambda/inner class. When `super()` invokes `describe()`, the `id` field already holds 42.

This **does not turn calling an overridable method from a superclass constructor into a recommended design**. The object may still have other uninitialized fields or state; prefer designing superclasses not to call overridable methods in constructors. Early assignment is simply a risk-reduction tool when maintaining an existing hierarchy.

## 8. Diagnostic Practice with JDK 24

### 8.1. Verify Tools and Preview Configuration

```bash
java --version
javac --version
```

Both compiler and runtime must show **JDK 24** when testing JEP 492 specifically. The `CtorLab24.java` example below **runs cleanly** and demonstrates both input validation and field assignment before `super(...)`:

```java
class ConstructorBase {
    ConstructorBase(int size) {
        System.out.println("base size=" + size);
    }
}

public class CtorLab24 extends ConstructorBase {
    private final int size;

    public CtorLab24(String raw) {
        int parsed = Integer.parseInt(raw);
        if (parsed <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }
        size = parsed;
        super(parsed);
        System.out.println("child size=" + size);
    }

    public static void main(String[] args) {
        new CtorLab24("7");
    }
}
```

Compile and run with JDK 24:

```bash
javac --enable-preview --release 24 CtorLab24.java
java --enable-preview CtorLab24
```

Expected output:

```text
base size=7
child size=7
```

Or use JDK 24's source-file launcher mode to test directly:

```bash
java --enable-preview --source 24 CtorLab24.java
```

The lines intentionally marked **ERROR** in earlier sections are **negative samples for reading and diagnosing**; do not paste all of them into this valid file. To verify each error, introduce **one** invalid snippet into a test constructor at a time and read the corresponding compiler message.

### 8.2. Read Compiler Errors by Root Cause Instead of Memorizing Messages

| Symptom in error/snippet | Questions to check | How to fix |
| --- | --- | --- |
| `cannot reference this before supertype constructor...` | Is `this`, an instance method, a field, or a non-static inner class used? | Move to epilogue; for input data use locals/`static` helpers; keep only field assignments meeting the exception |
| `cannot reference ... before supertype constructor...` | Is a field read or `super.*` used directly/indirectly? | Use constructor parameters or superclass initialization; avoid reading incomplete state |
| Message about an **initialized field** | Does the field already have `= ...` at declaration? | Do not assign that field before the ECI; move to epilogue or declare the field without an initializer |
| `constructor ... cannot be applied to given types` | Did the constructor omit an ECI, causing implicit `super()` when the superclass only has parameterized constructors? | Write an explicit `super(args)` at the constructor body level |
| Syntax error around `super(...)` inside `if`/`try` | Is the ECI inside a nested block? | Compute/validate variables first; invoke the ECI **once** at the outer level |
| Error involving `return` | Is there a `return` directly from the constructor inside the prologue? | On invalid input use `throw`; do not `return` before calling another constructor |
| Constructor recursion error | Do `this(...)` calls cycle among constructors? | Design a clear terminal initialization point; remove the delegation cycle |
| Preview feature rejected | Are both `javac` and `java` JDK 24, and is preview enabled for both compile and run? | Use `--enable-preview --release 24` when compiling; `--enable-preview` when running |

Exact diagnostic wording differs across `javac` versions, patch levels, IDEs, and JDK distributions. Do not rely on a single English error string; determine **whether the code lies before or after the ECI**, **which kind of symbol is accessed**, and **the actual compiler version**.

## 9. Checklist for Fixing Code When Upgrading to Current JDKs

When reviewing constructors that have a prologue, follow this sequence:

1. **Identify the target JDK.** Java 24: preview under JEP 492. Java 25 onward: standard feature under JEP 513; **remove preview flags if the project uses no other preview features**.
2. **Locate the direct ECI.** Each constructor may have one explicit `super(...)` or `this(...)` at body level; if absent, verify whether implicit `super()` is valid.
3. **Isolate the early construction context.** Includes the prologue and the ECI argument expressions. For each expression, check whether it touches the object under construction.
4. **Verify field assignments.** Only simple assignment to fields declared by this class, with no initializer, not inside a lambda/inner class; no reading, incrementing, or compound assignment before the ECI.
5. **Check side effects.** Validating to fail fast is reasonable; limit I/O, opening resources, registering callbacks, starting threads, or logging `this` during initialization.
6. **Move logic requiring instance state** to the epilogue; for logic depending only on inputs, keep it in the prologue or call a clearly named `static` helper.
7. **Test both success and failure paths.** For example, malformed strings `"abc"`, `0`, negative numbers, extreme values, and exceptions from the superclass constructor; verify `final` fields are properly assigned and the object does not leak.
8. **Compile and run CI on the target JDK**, update Maven/Gradle/IDE, and remove `--enable-preview` if no other feature needs preview. Class files built under JDK 24 preview should be **recompiled**, not expected to run unmodified on newer JDKs.

### Long-Term Design Guidelines to Keep

Flexible constructor bodies are a **standardized** feature, yet they do not make every operation before `super(...)` safe. For systems built on modern JDKs, you can use a prologue for **argument validation, data normalization, and early field assignment when genuinely needed**, while keeping constructors small, testable, never leaking `this` references externally, and not depending on callbacks from superclass constructors.

## 10. Official References

1. [JEP 492 — Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492): Java 24 scope, examples, and design motivation.
2. [Oracle Java 24 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/24/language/flexible-constructor-bodies.html): illustrates prologue/epilogue, forbidden `this`/`super`, field assignment, and inner classes.
3. [Java 24 JLS Preview — Flexible Constructor Bodies (Third Preview)](https://docs.oracle.com/en/java/javase/24/docs/specs/flexible-constructor-bodies-jls.html): detailed rules in §6.5.6.1 (fields), §8.8.7 (constructor body), §8.8.7.1 (ECI), §14.17 (`return`), §15.8.3 (`this`), §15.9.2 (inner classes), and §16 (definite assignment).
4. [Oracle Java 24 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): how to compile/run preview features with `javac` and `java`.
5. [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513) and [Oracle Java 25 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): cross-reference for **final** status from Java 25; use when guiding learners writing code on modern JDKs.
