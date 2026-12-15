# Splitting a Constructor into Prologue, `super` or `this` Invocation, and Epilogue

> **Scope — Flexible Constructor Bodies, Java 24.** JEP 492 (*Flexible Constructor Bodies, Third Preview*) allows running statements inside a constructor before `super(...)` or `this(...)`. This capability was **standardized in Java 25 (JEP 513)** and remains applicable on current JDKs. The Java 24 examples below are for testing compatibility with the preview release; for new projects, use a JDK that still receives security updates, such as the **Java 25 LTS** line, rather than staying on non-LTS Java 24 past its regular support cycle.

## 1. Why Split the Constructor Body?

Before Flexible Constructor Bodies appeared, an explicit call to a superclass constructor `super(...)` or a same-class constructor `this(...)` had to appear first in the constructor body. **Validating data** or **normalizing parameters** before calling the superclass often had to be pushed into a `static` helper or written inside argument expressions, making the processing flow harder to read.

Previous approach:

```java
class Parent {
    Parent(String code) {
        System.out.println("Parent received " + code);
    }
}

class Child extends Parent {
    Child(String code) {
        super(normalize(code)); // Had to squeeze processing into a call inside the argument.
    }

    private static String normalize(String code) {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("Code must not be empty");
        }
        return code.trim().toUpperCase(java.util.Locale.ROOT);
    }
}
```

From **Java 25**, processing can be placed directly in the constructor; on **JDK 24**, preview must be enabled:

```java
class Parent {
    Parent(String code) {
        System.out.println("Parent received " + code);
    }
}

class Child extends Parent {
    Child(String code) {
        // PROLOGUE: use parameters and local variables before calling the superclass.
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("Code must not be empty");
        }
        String normalized = code.trim().toUpperCase(java.util.Locale.ROOT);

        // CONSTRUCTOR INVOCATION: call superclass with validated data.
        super(normalized);

        // EPILOGUE: processing after the superclass constructor completes.
        System.out.println("Child created for " + normalized);
    }
}
```

What is new is **where statements are permitted to appear**, not a change in the meaning of `super` or `this`. Both still initialize **the exact same object under construction** according to Java rules.

## 2. Three Parts of a Constructor: Prologue → Invocation → Epilogue

According to the Java Language Specification from Java 25, when a constructor contains an explicit constructor invocation, its body has the conceptual structure:

```java
Constructor(Parameters parameters) {
    // 1. PROLOGUE: optional
    // validate data, prepare arguments, valid direct field assignments

    super(arguments); // or this(arguments), one of the two

    // 3. EPILOGUE: optional
    // can access instance state under standard rules
}
```

In practice, the components can be understood as follows:

| Part | When does it run? | What is it used for? | Main limitations |
| --- | --- | --- | --- |
| **Prologue** | Before the explicit `super(...)` or `this(...)` call | Validate parameters, compute values, declare local variables, **directly** assign certain instance fields without initializers | Belongs to the *early construction context*: cannot read/use the object under construction as a complete instance |
| **`super(...)`** | After prologue, before epilogue | Invoke a constructor of the **direct superclass** | Must be a valid constructor invocation; cannot be placed arbitrarily inside `if`, `try`, or loops |
| **`this(...)`** | Replaces `super(...)` in a delegating constructor | Invoke another constructor of the **same class** | Avoid delegation cycles; instance initializer execution is not repeated |
| **Epilogue** | Once the target constructor call and related initialization steps complete | Finalize state, check postconditions, perform instance-dependent logic | Still subject to standard Java rules such as definite assignment, exceptions, and `final` |

Note on the case where **no explicit invocation is written**:

```java
class RecordCounter {
    RecordCounter() {
        System.out.println("Constructor body");
    }
}
```

Java still **implicitly inserts `super();` at the beginning** (except in `Object`'s constructor). Therefore, everything written by the developer here is considered the **epilogue**, with no prologue. To actually run statements **before superclass initialization**, you must write an explicit `super(...)` call after those statements.

### Diagram of the Two Execution Paths

```mermaid
flowchart TD
    A["Begin creating object, fields hold default values"] --> B["Prologue of current constructor"]
    B --> C{"Constructor invocation?"}
    C -->|"super(...)"| D["Execute superclass constructor"]
    D --> E["Run instance field initializers / initializer blocks of current class"]
    E --> F["Epilogue of current constructor"]
    C -->|"this(...)"| G["Execute another constructor of the same class"]
    G --> H["Epilogue of the delegating constructor"]
    F --> I["Finish initialization or report error"]
    H --> I
```

If a constructor **has** a `this(...)` call, superclass initialization and instance initializers are performed through the target constructor chain; **instance initializers do not run again for each delegating constructor**.

## 3. Complete Example: Initialization Order and When `super` Calls an Override

Save the file `ConstructorPhases.java`:

```java
class Base {
    Base() {
        System.out.println("2. Base constructor");
        describe(); // May invoke a subclass override.
    }

    void describe() {
        System.out.println("Base.describe()");
    }
}

final class Child extends Base {
    private final int id; // Blank final: no initializer.
    private String phase = initPhase();

    Child(int raw) {
        // PROLOGUE
        int validated = requirePositive(raw);
        id = validated; // Direct field assignment allowed in prologue.

        // INVOCATION
        super();

        // EPILOGUE
        System.out.println("4. Child epilogue: id=" + id + ", phase=" + phase);
    }

    private static int requirePositive(int value) {
        System.out.println("1. Validate id");
        if (value <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        return value;
    }

    private static String initPhase() {
        System.out.println("3. Initialize instance field");
        return "ready";
    }

    @Override
    void describe() {
        System.out.println("   Base calls override: id=" + id + ", phase=" + phase);
    }
}

public class ConstructorPhases {
    public static void main(String[] args) {
        new Child(7);
    }
}
```

**On JDK 24 — JEP 492 is preview:**

```sh
javac --enable-preview --release 24 ConstructorPhases.java
java --enable-preview ConstructorPhases
```

**On JDK 25 and later — JEP 513 is final:**

```sh
# If both javac and java are JDK 25
javac --release 25 ConstructorPhases.java
java ConstructorPhases
```

Expected output:

```text
1. Validate id
2. Base constructor
   Base calls override: id=7, phase=null
3. Initialize instance field
4. Child epilogue: id=7, phase=ready
```

Reading the output in exact order:

1. `Child`'s prologue computes and assigns `id = 7`.
2. `super()` runs the `Base` constructor, which may call the overridden `describe()` method.
3. Because `id` was assigned in the prologue, the override observes the value **7**; `phase` is still **`null`** because `Child`'s field initializer **has not run yet**.
4. Only after the `Base` constructor finishes does `Child` run the initializer `phase = initPhase()`, followed by the epilogue.

**Design implication:** assigning necessary fields before `super(...)` can prevent the superclass from accidentally seeing default values for those fields. However, **this does not mean the object is fully initialized** when `super` runs. In principle, a superclass constructor should still **avoid calling overridable methods**; this is a real OOP design risk even when using Flexible Constructor Bodies.

## 4. Early Construction Context: What Is Allowed and What Is Not

The **early construction context** consists of **the prologue statements and the argument expressions** of `super(...)`/`this(...)`. Java does not allow code here to **read or use an incompletely initialized instance**, but there is a controlled exception for **direct field assignment**.

| In prologue | Example | Valid? |
| --- | --- | --- |
| Read parameters, local variables | `String clean = raw.trim();` | Yes, if `raw` is valid |
| Validate and `throw` | `if (n < 0) throw new IllegalArgumentException();` | Yes |
| Use `static` functions | `int safe = Math.toIntExact(value);` | Yes |
| Compute/initialize independent values | `List<String> copy = List.copyOf(input);` | Yes |
| Directly assign an instance field **without an initializer** | `field = safe;`, or `this.field = safe;` | Yes, as an exception for *simple assignment* |
| Read an instance field | `int x = field;` | **No** |
| Compound read/write | `field++;`, `field += 2;` | **No**: requires reading the old value |
| Call an instance method of this object | `checkState();` or `this.checkState();` | **No** |
| Use `this` as a value | `System.out.println(this);` | **No** |
| Read superclass instance members | `super.value`, `super.method()` | **No** |
| Instantiate an inner class tied to the incomplete `this` | `new InnerClass();` | **No**, when the current enclosing instance is required |

Common point of confusion: **`this.field = value;` can be valid** even though `this` is generally forbidden in the prologue, because the specification grants a very narrow exception for **the left-hand side of a simple `=` assignment to an eligible field**. That **does not permit** calling `this.method()`, reading `this.field`, passing `this` outside, or assigning a field from a lambda/inner class in an early context.

**Invalid** example (does not compile; for learning the rules only):

```java
class Invalid extends Base {
    private int count;

    Invalid(int input) {
        count = input;          // Valid: direct assignment.
        System.out.println(count); // INVALID: reading instance field before super().
        count++;                // INVALID: read then write, not a simple assignment.
        describe();             // INVALID: calling instance method of this object.
        super();
    }
}
```

Fix it by **reading/writing local variables first**, and only assigning fields within the allowed scope:

```java
class Valid extends Base {
    private int count;

    Valid(int input) {
        int checked = Math.max(0, input);
        count = checked; // Only write the field; do not read the old value.
        super();
        System.out.println(count); // After super(), the instance can be read.
    }
}
```

### Important Note on Field Initializers

Do not treat the prologue as a place to overwrite a field that **already has an initializer** in its declaration:

```java
class InvalidField extends Base {
    private int count = 10;

    InvalidField(int input) {
        count = input; // INVALID in prologue: field already has an initializer.
        super();
    }
}
```

Under early construction context checks, a field allowed to be assigned in the prologue must **have no initializer at its declaration site**. Do not move complex initialization logic by assigning a field with an initializer before `super` and expecting an arbitrary override order.

For **blank `final` fields**, assignment in the prologue is valid if it obeys *definite assignment* and every initialization path assigns it the proper number of times. A blank `final` field must not be read before it is assigned.

## 5. `super(...)`: Normalizing Data Before Creating the Superclass

An application may use a superclass constructor to receive validated information. Thanks to the prologue, validation code runs **before the superclass constructor executes**:

```java
import java.math.BigInteger;

public final class PositiveInteger extends BigInteger {
    public PositiveInteger(long value) {
        // PROLOGUE
        if (value <= 0) {
            throw new IllegalArgumentException("value must be > 0");
        }
        String decimal = Long.toString(value);

        // CALL
        super(decimal);

        // EPILOGUE
        System.out.println("PositiveInteger created: " + this);
    }
}
```

The snippet above illustrates the difference between **input data validation** and **post-initialization state validation**. If the parameter is invalid, the prologue throws an exception and `super(decimal)` **does not run**. If `super(decimal)` throws an exception, the epilogue **does not run** either.

A few pitfalls to avoid:

- You cannot place `super(...)` in two `if` branches to pick between two superclass constructors as statements. **Compute the arguments or data type in the prologue, then make a single `super(...)` call at a valid location.**
- You cannot call `super(...)` twice in a single constructor.
- You cannot use `return` in the **prologue** to skip the constructor invocation. In a constructor, a valueless `return;` is only valid in the **epilogue**; `return expression;` is always forbidden.
- If neither `super` nor `this` is explicitly invoked, Java inserts an implicit `super()` call at the beginning. Therefore, validation in an ordinary constructor **does not happen before the superclass** if you do not write an explicit invocation.

**Invalid** example:

```java
class Bad extends Base {
    Bad(boolean flag) {
        if (flag) {
            super(); // Invalid: constructor invocation is not at constructor body level.
        } else {
            super(); // Similarly invalid.
        }
    }
}
```

The valid way is to check `flag` first, then call `super()` **once outside the branches**.

## 6. `this(...)`: Prologue Before Same-Class Constructor Delegation

Sometimes a class has multiple constructors to accommodate different input forms. Flexible Constructor Bodies allow **validating and computing before delegating** to a primary constructor.

```java
public final class PortNumber {
    private final int value;

    public PortNumber(String raw) {
        // PROLOGUE: validate right at the String overload.
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Missing port");
        }
        String normalized = raw.trim();
        int parsed = Integer.parseInt(normalized);

        // INVOCATION: delegate to the int constructor.
        this(parsed);

        // EPILOGUE: value has been initialized by the target constructor.
        System.out.println("Read port from string: " + normalized);
    }

    public PortNumber(int value) {
        // No explicit invocation: implicit super() occurs first.
        if (value < 1 || value > 65535) {
            throw new IllegalArgumentException("Port out of range 1..65535");
        }
        this.value = value;
    }

    public int value() {
        return value;
    }

    public static void main(String[] args) {
        System.out.println(new PortNumber(" 8080 ").value());
    }
}
```

Output:

```text
Read port from string: 8080
8080
```

**Execution path of `new PortNumber(" 8080 ")`:**

1. The `String` constructor's prologue validates and creates `normalized` and `parsed`.
2. `this(parsed)` delegates initialization to the `int` constructor, still on the **same object**.
3. The `int` constructor implicitly calls `super()`, performs required initialization, and assigns `value`.
4. The `int` constructor finishes, and then the `String` constructor's epilogue prints the message.

This pattern avoids many `static` helper methods that only existed due to the old restriction. Even so, there must be **a delegation path ending at a constructor that calls `super(...)`** (explicitly or implicitly); do not create `this()` cycles between constructors.

### Why Shouldn't You Assign a Blank `final` Before `this(...)`?

Suppose the delegated constructor also assigns a `final` field of the class. If the constructor calling `this(...)` also assigns that field in its prologue, it will violate the **definite assignment** rule: a `final` field cannot be assigned twice along the same object creation path. Therefore, when using `this(...)`, **prefer computing into local variables first and passing arguments**, letting the target constructor manage state.

## 7. Distinguishing Execution Order When Using `super` and `this`

The table below reflects the execution rules under JLS §12.5:

| Step | With `super(...)` | With `this(...)` |
| --- | --- | --- |
| 1 | Assign parameters of the current constructor | Assign parameters of the current constructor |
| 2 | Run the **prologue** (if present) | Run the **prologue** (if present) |
| 3 | Evaluate arguments and execute the superclass constructor | Evaluate arguments and execute the delegated same-class constructor |
| 4 | Once the superclass completes: run **instance field initializers** and **instance initializer blocks** of the current class | The target constructor executes the initialization chain; class initializers are **not re-run** merely upon returning to the delegating constructor |
| 5 | Run the **epilogue** of the current constructor | Run the **epilogue** after `this(...)` returns |

If a step throws an exception, subsequent steps **do not proceed by default**. There is no mechanism to automatically fall back to another constructor overload when the prologue or target constructor fails.

**Distinction from static initialization:** classes with static initializers/static fields are initialized under separate class-initialization rules before object creation occurs; *prologue/epilogue* here apply only to **instance constructors**.

## 8. Java 24 Preview Flags and Final Syntax from Java 25

| Version | JEP | Feature Status | Build/Run Conditions |
| --- | --- | --- | --- |
| Java 22 | JEP 447, *Statements before super(...)* | First Preview | Only use with JDK 22's corresponding preview |
| Java 23 | JEP 482, *Flexible Constructor Bodies* | Second Preview | Only use with JDK 23's corresponding preview |
| **Java 24** | **JEP 492**, *Third Preview* | **Third Preview** | `javac --enable-preview --release 24` and `java --enable-preview` when running classes using preview |
| **Java 25** | **JEP 513** | **Final**, becomes an official part of Java SE | No `--enable-preview` needed solely for Flexible Constructor Bodies |
| Java 26 and later | Stabilized syntax per JEP 513 | Continues to be usable on supported JDKs | Compile and test according to the target JDK version |

### Running on JDK 24 to Reproduce Preview

```sh
java --version
javac --version

javac --enable-preview --release 24 ConstructorPhases.java
java --enable-preview ConstructorPhases
```

If `--enable-preview` is omitted when **compiling** with `javac` 24, the compiler disallows statements before `super(...)`/`this(...)`. When producing class files dependent on preview, running on **JDK 24** also requires `--enable-preview`.

### Running on JDK 25 or a Current JDK

```sh
# Illustrated when both javac and java are JDK 25
java --version
javac --version

javac --release 25 ConstructorPhases.java
java ConstructorPhases
```

**No `--enable-preview` is needed just to use prologue/epilogue.** If the same source code uses **another feature still in preview** (such as primitive patterns in Java 25), preview must still be configured for **that feature** according to the target JDK.

Classes compiled with **JDK 24** preview may carry class-file version **68.65535**; do not carry that raw preview binary onto JDK 25 expecting a preview flag to make it run. The proper approach is to **recompile the source code** on the target JDK, run tests, and remove preview flags once no longer needed.

## 9. Recommended Design Patterns and Risks to Remember

### When to Use a Prologue

- Validate parameters before the superclass receives them, helping errors surface right where they occur.
- Normalize data, compute intermediate parameters with clear names, and avoid `super(veryLongExpression(...))` expressions.
- Assign certain **blank instance fields** that must hold values before the superclass constructor runs, in situations where the initialization lifecycle is well understood.
- With `this(...)`, prepare local variables and then delegate to the primary constructor to reduce duplicated logic.

### What a Prologue Does Not Solve for You

- **Superclass calling an overridden method in its constructor:** Java still dispatches dynamically. Uninitialized fields may hold default values; the prologue only helps fields explicitly assigned early.
- **Leaking `this`:** never publish an incomplete object, register callbacks, invoke instance methods, or pass `this` to a thread in an early construction context.
- **Exception management:** throwing validation errors before the superclass constructor is helpful, but error messages must be clear; avoid external side effects that cannot later be rolled back.
- **`final` rules:** `final` enforces definite assignment; it cannot be reassigned across multiple constructors on the same execution path.
- **Do not abuse side effects in a prologue:** prefer pure checks and computations so code stays readable, reusable, and testable.
- **Older Java compatibility:** prologue syntax before an explicit invocation is not supported by `javac --release 21`, even when using a newer compiler.

From the perspective of developing on modern JDKs, Flexible Constructor Bodies is a **standardized language feature**, unlike version-dependent mechanisms such as AOT, virtual thread configurations, or cryptography/providers. Choosing a JDK still requires considering patches, vendors, and real-world testing; **there is no need to stay on JDK 24 just to use flexible constructor syntax**.

## 10. Testing When Adding a Prologue to a Constructor

Cases to check when refactoring:

| Test case | Input/action | Expected result to verify |
| --- | --- | --- |
| Validate before superclass | `new Child(-1)` | Throws `IllegalArgumentException`, superclass constructor is not invoked |
| Successful initialization path | `new Child(7)` | Exact order: prologue → `super` → field initializer → epilogue |
| Override called early | Base constructor calls `describe()` | Blank field assigned in prologue has expected value; other uninitialized fields may still hold defaults |
| Constructor delegation | `new PortNumber(" 8080 ")` | Only target constructor assigns `final value`; `this`-calling constructor's epilogue runs afterward |
| Out-of-range data | `new PortNumber("99999")` | Validation error from `int` constructor; `String` epilogue does not run |
| Exception in prologue | `new PortNumber("abc")` | Parse error occurs before `this(parsed)` |
| Invalid code | Reading a field / placing `super` in `if` | Rejected by compiler |
| Migration from Java 24 | Clean build with JDK 25+ | No preview required for Flexible Constructor Bodies, logic results preserved |

**Testing tip better than just reading logs:** build a test superclass with a counter in its constructor, or use a dependency passed via the constructor to verify call order and confirm the superclass is not called when the prologue fails. If testing with classes that write global logs/state, reset between test cases to avoid test-order dependencies.

## 11. Self-Assessment Questions

**Question 1.** Can the constructor below run on Java 25?

```java
class Example extends Base {
    Example(String code) {
        String checked = java.util.Objects.requireNonNull(code);
        super();
        System.out.println(checked);
    }
}
```

Yes, assuming `Base` has an accessible no-arg constructor. `checked` is a local variable declared in the prologue and validly reused in the epilogue.

**Question 2.** Why is the following snippet rejected?

```java
class Example extends Base {
    int status;

    Example() {
        System.out.println(status);
        super();
    }
}
```

Because the code reads **an instance field of an object that has not completed initialization** inside an early construction context. You can move the print statement to the epilogue or print a local variable computed before `super()`.

**Question 3.** If constructor A calls `this(...)` to constructor B, and B calls `super(...)`, do the instance field initializers of A/B run twice?

No. Both A and B are constructors of **the same class**; instance initializers execute **once** during initialization, after the appropriate superclass invocation chain completes.

## Official References

- [JEP 492 — Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492) — goal and scope of the Java 24 release.
- [Oracle Java 24 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/24/language/flexible-constructor-bodies.html) — early construction context, initializers, and `super(...)` examples.
- [Java SE 24 — JLS preview for Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/24/docs/specs/flexible-constructor-bodies-jls.html) — specification of restrictions and execution order.
- [Oracle Java 24 — Language Changes by Release](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-release.html) — confirms JEP 492 as Third Preview.
- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513) — final feature in Java 25.
- [Oracle Java 25 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html) — guide to the finalized syntax.
- [Java SE 25 JLS §8.8.7 — Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7) — prologue, explicit constructor invocation, epilogue, and access rules.
- [Java SE 25 JLS §12.5 — Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5) — object initialization rules and execution order.
- [Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — verifies the feature became final.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — selecting supported JDKs for production use.
