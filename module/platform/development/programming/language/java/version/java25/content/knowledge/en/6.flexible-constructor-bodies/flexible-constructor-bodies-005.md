# Early Construction Context and Restrictions on Using the Object Under Construction

> **Chapter:** Flexible Constructor Bodies  
> **Module:** `JAVA_VERSION_JAVA25` — exploring Java 25 capabilities relevant to modern Java development, including compact source files, module imports, flexible constructor bodies, `ScopedValue`, and tools such as JFR/AOT cache.  
> **Scope of this lesson:** Rules for the **early construction context** in **Flexible Constructor Bodies (JEP 513)**: what code may appear before `super(...)`/`this(...)`, what code may access the object under construction, execution order, and common errors.  
> **Version principle:** JEP 513 is **final in Java 25**. The examples below target the official JDK 25 release and **do not** rely on syntax or assumptions from older preview builds.

## 1. Why Understand the Early Construction Context?

When creating a Java object, a subclass constructor typically needs to invoke a superclass constructor. Before Java 25, an explicit `super(...)` or `this(...)` call had to appear at the very beginning of the constructor body, making it awkward to validate and prepare arguments before passing them to the superclass.

For example, consider a `PositiveAmount` class extending a base class that expects a positive integer. In Java 25, we can **validate data before the superclass is initialized**:

```java
class AmountBase {
    private final long value;

    AmountBase(long value) {
        this.value = value;
    }

    long value() {
        return value;
    }
}

class PositiveAmount extends AmountBase {
    PositiveAmount(long value) {
        if (value <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        super(value);
    }
}
```

In this example:

1. `new PositiveAmount(50)` is called.
2. The condition `value <= 0` is checked **before** `AmountBase(long)` is invoked.
3. If the data is valid, `super(value)` initializes the superclass portion.
4. If invalid, the constructor terminates with an exception without having called the superclass constructor.

This makes validation clearer and avoids writing complicated static helpers solely to pack logic inside the argument expression of `super(...)`.

**However**, at the moment `value` is checked, the `PositiveAmount` object **has not finished initializing**. Java must still prevent code from reading instance fields, calling instance methods, or leaking `this` before the constructor chain is established. That set of rules is called the *early construction context*.

Goal: when looking at code placed before `super(...)`, you should be able to explain **why it compiles or fails to compile**, especially when using `this`, `super`, fields, instance methods, local variables, lambdas, and nested classes.

## 2. Java 25 Constructor Structure: Prologue and Epilogue

A constructor with an explicit `super(...)` or `this(...)` call has the following logical structure:

```java
class Parent {
    Parent() {}
    Parent(int value) {}
}

class Child extends Parent {
    Child(int input) {
        // PROLOGUE: statements before the constructor invocation.
        int prepared = Math.max(input, 0);

        super(prepared); // Explicit constructor invocation.

        // EPILOGUE: statements after the constructor invocation.
        System.out.println("Child initialized");
    }
}
```

- **Prologue:** the *block statements* preceding the explicit constructor invocation.
- **Explicit constructor invocation:** a `super(...)`, `this(...)`, or valid qualified `super(...)` call.
- **Epilogue:** the statements following that invocation.
- **Early construction context:** **includes both the entire prologue and the expressions/constructs nested inside the constructor invocation**, not merely the lines preceding `super(...)`.

A constructor body may contain **at most one** explicit constructor invocation. Java's structure does not allow placing two `super(...)`/`this(...)` calls or choosing one inside `if` branches in the usual way.

If there is **no** explicit constructor invocation and the class is not `Object`, Java treats it as having an **implicit `super()` at the beginning**, and the statements in the constructor body form the epilogue. Thus, code is not pushed "before implicit `super`" merely by omitting the `super` keyword.

Example without a prologue:

```java
class DefaultChild extends Parent {
    DefaultChild() {
        // The compiler treats this as having super(); before this statement.
        System.out.println("After implicit super()");
    }
}
```

### Conceptual Diagram

```mermaid
flowchart TD
    A["new Child(arguments)"] --> B["Allocate memory, fields receive default values"]
    B --> C["Child prologue if present"]
    C --> D["Evaluate arguments of super(...) or this(...)"]
    D --> E{"Invocation kind?"}
    E -->|super| F["Superclass constructor"]
    E -->|this| G["Another constructor in the same class"]
    G --> F
    F --> H["Field initializers and instance initializers per JLS rules"]
    H --> I["Constructor epilogue"]
    I --> J["Object fully initialized"]
```

The diagram above illustrates the **conceptual flow**, not a strictly linear execution trace for every `this(...)` case: with constructor chaining, each constructor's prologue and epilogue nest in call order, whereas a class's field initializers execute only at the appropriate initialization step. Section 7 describes this in detail.

## 3. Exact Definition of Early Construction Context

According to the **Java Language Specification Java SE 25, §8.8.7**:

> A construct is in an early construction context of a class `C` if it occurs in the **prologue of a constructor of `C`**, or is **nested inside an explicit constructor invocation** of a constructor of `C`.

Example:

```java
class Parent {
    Parent(String text) {}
}

class Child extends Parent {
    Child(String raw) {
        String value = raw.strip();       // (1) early context
        if (value.isEmpty()) {            // (2) early context
            throw new IllegalArgumentException("empty");
        }
        super(value.toUpperCase());       // (3) argument expression is also early context

        System.out.println(value);        // (4) epilogue
    }
}
```

At `(1)`, `(2)`, and `(3)`, you may use the parameter `raw`, the local variable `value`, static methods, and objects **other than the `Child` currently being created**. However, you cannot arbitrarily call methods or read fields of `Child` via `this`, even without writing the keyword `this`. After `super(...)`, normal instance access rules apply (while still respecting definite assignment and other constructor rules).

### Why Are Restrictions Necessary?

While creating `Child`, memory for the instance has been allocated, yet the invariants that the superclass constructor, field initializers, and `Child`'s constructor are responsible for establishing **have not necessarily been completed**. If Java allowed statements like `this.publish()` or `register(this)` in the prologue, code could observe or expose an instance in an incomplete state.

Accordingly, Java 25 draws a clear distinction:

- **Using inputs, local variables, static members, and other objects:** allowed under standard Java rules.
- **Reading the current instance's state or calling its instance methods:** restricted in an early context.
- **Simple assignment to certain fields without initializers of the class being created:** a **very specific** exception, covered in Section 6.

This is not a full "static context": the constructor is still tied to an object under creation, and the JLS provides an exception permitting specific early assignments; however, **it is not yet the stage where the instance can be used freely**.

## 4. Permitted Operations: Inputs, Locals, Statics, and Other Objects

### 4.1. Argument Validation and Normalization

```java
import java.util.Objects;

class NamedBase {
    NamedBase(String name) {
        System.out.println("Base name: " + name);
    }
}

class NamedChild extends NamedBase {
    NamedChild(String requestedName) {
        String normalized = Objects.requireNonNull(
            requestedName, "requestedName").trim();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Blank name");
        }

        super(normalized);
        System.out.println("Child ready");
    }
}
```

`requestedName` is a parameter, `normalized` is a local variable, and `Objects.requireNonNull` is a static method; none of these operations need to read `this`.

`if` statements, variable declarations, arithmetic, static method calls, collection checks, loops, or `throw` statements in the prologue are all valid **provided their constituent expressions obey early context rules**. JEP 513 does not turn the prologue into a place where general statements are banned.

### 4.2. Calling Methods on Other Objects

```java
import java.util.Locale;

class Prefix {
    Prefix(String text) {}
}

class PrefixWithLocale extends Prefix {
    PrefixWithLocale(String input, Locale locale) {
        String cleaned = input.toUpperCase(locale);
        super(cleaned);
    }
}
```

`input` and `locale` are not the `this` receiver of `PrefixWithLocale`; calling `input.toUpperCase(locale)` is valid. Even so, validating `locale != null` is still worthwhile for clearer error reporting.

### 4.3. Static Methods and Static Fields

```java
class ThresholdBase {
    ThresholdBase(int minimum) {}
}

class Threshold extends ThresholdBase {
    private static final int LOWEST = 1;

    Threshold(int given) {
        int minimum = Math.max(given, LOWEST);
        super(minimum);
    }
}
```

`Math.max` and `LOWEST` do not depend on a `Threshold` instance. **Do not confuse** static fields with instance fields merely because they are declared in the same class.

## 5. Prohibited Operations: Reading or Using the Object Under Construction

In the snippets below, erroneous lines are intentionally marked `// ERROR`; each snippet is a **standalone counterexample**, not code to keep in a production build.

### 5.1. `this`, Field Reads, and Instance Methods

```java
class Base {
    Base() {}
    Base(int value) {}
    int baseCount = 2;
    void baseMethod() {}
}

class WrongChild extends Base {
    int count;
    int initial = 3;

    void greet() {}

    WrongChild(int value) {
        System.out.println(this);    // ERROR: using this
        // System.out.println(count); // ERROR: reading instance field
        // System.out.println(initial); // ERROR: reading field with initializer
        // greet();                   // ERROR: implicit instance method call
        // this.greet();              // ERROR: instance method call via this
        // getClass();                // ERROR: inherited instance method
        super(value);
    }
}
```

An unqualified reference such as `count` or `greet()` still means `this.count`/`this.greet()` in this context; omitting the word `this` **does not** make the operation valid. `System.out.println(this)` is also prohibited because it could expose an uninitialized receiver.

**Note:** `WrongChild` is written to demonstrate an error on the single active line. To test the remaining lines, uncomment them one at a time to compare compiler diagnostics. Do not combine multiple errors in one test run and guess the cause.

### 5.2. `super` Fields and `super` Methods

```java
class ParentWithState {
    int state = 10;

    ParentWithState() {}

    void inspect() {}
}

class WrongSuper extends ParentWithState {
    WrongSuper() {
        // System.out.println(super.state); // ERROR: reading super field
        // super.inspect();                  // ERROR: calling super method
        // inspect();                        // ERROR: inherited instance method
        super();                             // valid constructor invocation
    }
}
```

Here `super()` is a permitted **constructor invocation**; `super.state`, `super.inspect()`, or `super::inspect` access superclass instance members before the superclass is initialized, so they are invalid in an early context.

### 5.3. Method References, Lambdas, and Receiver Escape

```java
class WithCallback {
    WithCallback(Runnable callback) {}
}

class BadCallback extends WithCallback {
    void handle() {}

    BadCallback() {
        // Runnable r = this::handle;     // ERROR: captures this
        // Runnable r = () -> handle();   // ERROR: calls instance method
        // Runnable r = () -> System.out.println(this); // ERROR
        super(() -> System.out.println("callback on other data")); // OK
    }
}
```

A lambda that **does not reference the current object** can be created in the prologue or passed to `super(...)`. However, you **cannot** use a lambda or inner class to "bypass" `this`-access restrictions: the compiler still enforces early context rules on constructs nested inside them.

### 5.4. Constructor Invocation Is Not an Arbitrary Statement in Control Flow

```java
class WrongBranch extends Base {
    WrongBranch(boolean condition) {
        // if (condition) {
        //     super();  // ERROR: cannot place constructor invocation in if
        // } else {
        //     super(1);
        // }
        super(condition ? 1 : 2); // OK: exactly one constructor invocation
    }
}
```

The JLS stipulates that a constructor body has **at most one** explicit constructor invocation. Compute arguments in the prologue or within the `super(...)` expression rather than writing two constructor invocations across two branches.

**Bottom line:** the early construction context does not forbid Java statements in general; it restricts **how those statements reference the uninitialized receiver**.

## 6. Important Exception: Early Assignment to Fields of the Current Class

The claim that "before `super(...)` you can never use `this` at all" is **inaccurate** for Java 25 final. The JLS permits a deliberate exception: a **simple assignment** (`=`) to an **instance field declared by the class currently under construction**, which **has no initializer in its declaration**, and is **not inside a lambda or inner class** within the early construction context.

### 6.1. Valid Example with a Blank `final` Field

```java
class IdentityBase {
    IdentityBase() {}
}

class UserIdentity extends IdentityBase {
    private final String name;

    UserIdentity(String requestedName) {
        String validated = java.util.Objects.requireNonNull(requestedName);
        if (validated.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }

        this.name = validated; // OK: simple assignment to blank final field
        super();               // OK: parent constructor called after early assignment
    }

    String name() {
        return name;
    }
}
```

`name` is a field **without an initializer**, so `this.name = validated` uses the permitted JLS exception. You can also write the simple name `name = validated` if it is not shadowed by a local variable and remains a valid assignment.

This is especially useful when a superclass constructor calls a method overridden by the subclass: the critical field can be set before the superclass code calls that method. Still, you **cannot** call instance methods of `UserIdentity` from the prologue.

### 6.2. Exact Boundaries of the Exception

| Syntax in the prologue | Valid? | Why? |
|---|---|---|
| `this.id = input;` when `int id;` | **Yes** | Simple assignment to a field of the current class with no initializer |
| `id = input;` when `int id;` | **Yes** | Same meaning, if `id` resolves to the current class's field |
| `this.name = input;` when `final String name;` | **Yes** | Blank final field can be assigned if definite assignment holds |
| `this.count = 5;` when `int count = 1;` | **No** | Field already has an initializer in its declaration |
| `count++;` when `int count;` | **No** | `++` reads the old value; not a simple assignment |
| `count += 1;` | **No** | Compound assignment both reads and writes |
| `int old = count;` | **No** | Reads an instance field |
| `System.out.println(this.id);` | **No** | Reads field/receiver in early context |
| `this.id = this.compute();` | **No** | RHS calls an instance method on the uninitialized receiver |
| `super.id = 5;` or assigning an inherited field | **No** | Field belongs to superclass, or qualified `super` is prohibited |
| `Runnable r = () -> this.id = 5;` | **No** | Early assignment inside a lambda is outside the exception |
| `this.id = other.id;` | **Yes**, if `other` is another valid object | LHS is an allowed assignment; RHS does not read current instance |

**The rule is not simply "all writes are allowed":** an `=` assignment can still be invalid if the field has an initializer, belongs to a superclass, the RHS references `this`, or `final`/definite assignment rules are violated.

### 6.3. Why Are Fields with Initializers Excluded?

```java
class ExplicitInitializer extends IdentityBase {
    int score = 10;

    ExplicitInitializer(int supplied) {
        // this.score = supplied; // ERROR in early context: field has an initializer
        super();
        this.score = supplied;     // OK: after super and instance field initializer
    }
}
```

Instance field initializers of a subclass run **after** the superclass constructor completes. Allowing early assignment to a field that already has an initializer could overwrite the assigned value and cause invariant confusion. Java 25 restricts the exception to fields **without** an initializer.

### 6.4. Can a Blank Field Be Assigned Multiple Times?

Early assignment capability does not erase `final` and definite assignment rules. For a `final` field, the compiler still demands a valid initialization path and blocks repeated assignments that violate the rules. For a non-`final` field, Java allows writing multiple times across stages, yet **forbids** reading it in the early context merely because you assigned a value to it on the preceding line.

```java
class AssignButDoNotRead extends IdentityBase {
    int count;

    AssignButDoNotRead(int value) {
        this.count = value;       // OK
        // int next = this.count + 1; // ERROR: still reading an instance field
        super();
        System.out.println(count); // OK: after super
    }
}
```

**Safe approach for most applications:** use local variables for computation and validation, then assign fields in the epilogue. Assign before `super()` only when there is a clear design reason, such as ensuring data is ready for a callback from the parent constructor (while recognizing the risks of virtual dispatch in constructors).

## 7. Actual Execution Order and Virtual Dispatch from the Parent Constructor

The early context concept is easiest to remember through object initialization order:

1. The JVM allocates the object; instance fields initially receive **default values** (`0`, `false`, `null`, ...).
2. The invoked constructor's prologue runs (if any) **before** the explicit `super(...)`/`this(...)`.
3. The arguments to the constructor invocation are evaluated, and then the target constructor runs.
4. Once a constructor directly calling `super(...)` finishes the superclass call, Java runs **instance field initializers and instance initializer blocks** of the current class in declaration order.
5. The current constructor's epilogue runs; if there is a `this(...)` chain, control returns to the epilogues of the corresponding delegating constructors.

JLS §12.5 specifies seven steps for object creation in full detail, including multiple superclasses and `this(...)`. Do not interpret "memory for the field has been allocated" as "the subclass's field initializer has already run."

### 7.1. Example: Superclass Calls an Overridden Method

```java
class ParentCallbacks {
    ParentCallbacks() {
        describe(); // Virtual dispatch may invoke a subclass override.
    }

    void describe() {}
}

class ChildCallbacks extends ParentCallbacks {
    private final int id;
    private int level = 99;

    ChildCallbacks(int suppliedId) {
        if (suppliedId <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }

        this.id = suppliedId; // Blank final field assigned before super().
        super();

        System.out.println("After super: level=" + level);
    }

    @Override
    void describe() {
        System.out.println("From parent: id=" + id
                + ", level=" + level);
    }

    public static void main(String[] args) {
        new ChildCallbacks(42);
    }
}
```

Predict the output:

```text
From parent: id=42, level=0
After super: level=99
```

Explanation:

- `id=42` because `ChildCallbacks`'s prologue assigned `this.id` before entering `ParentCallbacks`'s constructor.
- `level=0` when `ParentCallbacks()` calls `describe()` because the subclass's field initializer `level = 99` **has not yet executed**.
- After `super()` returns, the `level = 99` initializer runs; the epilogue prints `99`.

**Design warning:** calling an overridable method from a superclass constructor is usually a design smell because the subclass is not fully initialized. Java 25 lets you prepare specific fields early, yet **does not make every field, invariant, or dependency of the subclass safe**. If you control the superclass design, avoid calling overridable methods from constructors. Use factories, post-initialization callbacks, or proper lifecycle hooks when logic is complex.

### 7.2. `super()` Cannot Be Skipped

Flexible constructor bodies **do not remove the requirement to initialize the superclass**. A normal constructor must still lead to a valid superclass constructor call path via `super(...)` or a `this(...)` chain; you cannot pick an `if` branch to "skip calling super," nor omit `super(...)` to make preceding statements automatically become a prologue.

For a constructor without an explicit invocation, Java treats an **implicit `super()` as preceding the epilogue**, rather than `super()` running after the opening statements. This difference frequently causes confusion when reading pre-Java 25 code.

## 8. `this(...)` Also Has an Early Construction Context

JEP 513 does not expand only `super(...)`; a prologue before `this(...)` is also allowed to process local data.

Example of a `Price(int)` constructor taking an integer and delegating to the primary `Price(String, int)` constructor:

```java
import java.util.Objects;

final class Price {
    private final String currency;
    private final int cents;

    Price(int cents) {
        if (cents < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        this("USD", cents);
    }

    Price(String currency, int cents) {
        super();  // Can be omitted: implicit super() is also valid.
        this.currency = Objects.requireNonNull(currency);
        this.cents = cents;
    }

    String currency() {
        return currency;
    }

    int cents() {
        return cents;
    }
}
```

The `this("USD", cents)` invocation must appear directly in the constructor body at the grammatically valid position, not inside a conditional branch. Checking `cents` before `this(...)` does not access current object state, so it is valid.

**Key takeaway:** with `this(...)`, the class's field initializers and superclass construction belong to the final constructor path reaching `super(...)`, **not** rerun for each delegating constructor. If you early-assign a blank `final` field in a delegating constructor and the target constructor also assigns the same field, proving definite assignment becomes complex or violates `final` rules; therefore, prefer validating via local variables before `this(...)` and placing field initialization in a single clearly responsible constructor.

### 8.1. Constructor Chaining Still Forbids Recursion

```java
class BadDelegation {
    BadDelegation() {
        this(1);
    }

    BadDelegation(int value) {
        // this(); // ERROR if uncommented: constructor call chain loops back to itself
        super();
    }
}
```

The JLS forbids a constructor from directly or indirectly calling itself via a `this(...)` chain. Having a prologue does not alter this rule.

## 9. Local Classes, Inner Classes, Lambdas, and Enclosing Instances

Early context rules target **the object `C` under construction**, not every instance in the outside world.

### 9.1. Cannot Create an Inner Member Class Requiring the Uninitialized `this`

```java
class Container {
    class InnerTask {}

    Container() {
        // InnerTask task = new InnerTask(); // ERROR: needs unready Container.this
        super();
    }
}
```

`new InnerTask()` implicitly requires the current `Container.this` as its enclosing instance; in the prologue of `Container`'s constructor, that operation is forbidden. The appropriate fix is to use a **static nested class** that does not depend on an enclosing instance, or wait until the epilogue.

```java
class SafeContainer {
    static class Task {}

    SafeContainer() {
        Task task = new Task(); // OK: does not need current outer instance
        super();
        System.out.println(task != null);
    }
}
```

### 9.2. The Enclosing Object Differs from the Current Object

The example below involves **two distinct objects**: an already-existing `Outer` and the new `Inner` object currently initializing.

```java
class Outer {
    int value = 7;

    class Inner {
        Inner() {
            System.out.println(Outer.this.value); // OK: separate Outer object
            super();
        }
    }
}
```

The early context here belongs to **`Inner`**. `Outer.this` refers to the existing enclosing `Outer`, **not the `Inner.this` under construction**; reading the outer object's state can be valid, as described in the Oracle documentation. Do not overgeneralize to "every `this` is always banned": determine which class's `this` it is and which receiver is actually being constructed.

### 9.3. Lambdas Are Allowed Only When Not Capturing the Current Receiver

```java
class CallbackBase {
    CallbackBase(Runnable job) {}
}

class LambdaChild extends CallbackBase {
    LambdaChild(String input) {
        String text = input.strip();

        Runnable job = () -> System.out.println(text); // OK: captures local
        // Runnable bad = () -> System.out.println(this); // ERROR

        super(job);
    }
}
```

A lambda is valid when it captures effectively final locals and does not reference the current `this`. Defining a lambda **does not** legitimize instance accesses inside it, even if the lambda would only execute after construction finishes.

## 10. Applying to Records and Other Design Boundaries

**Records** have their own constructor rules. Java 25 allows placing statements before `this(...)` in a **non-canonical** record constructor; however, a record constructor cannot explicitly call `super(...)`. Canonical and compact canonical constructors continue to obey record-specific rules and should not be treated as copies of regular class constructors.

```java
record Rectangle(int width, int height) {
    Rectangle(int size) {
        if (size < 0) {
            throw new IllegalArgumentException("size must be nonnegative");
        }
        this(size, size); // Record canonical constructor
    }
}
```

Here the single-parameter constructor is **non-canonical** and delegates to the canonical `Rectangle(int, int)`. Validating before `this(size, size)` uses a valid early construction context and needs no preview flag.

**Do not apply this blindly to enums or framework-managed classes.** Enums have special initialization mechanisms and superclass invocations; records have canonical constructor constraints; classes managed by dependency injection or proxies must be tested with the actual framework. Flexible constructor bodies are a language change enabling safer validation and initialization, **not a removal of the distinct contracts of each class kind**.

## 11. Decision Rules When Reading Code Before `super(...)`

When encountering a statement in a constructor, instead of merely asking "is it before or after `super()`?", determine step by step:

1. **Is there an explicit `super(...)` or `this(...)`?** If yes, what precedes it is the prologue; expressions inside the invocation are also in the early construction context.
2. **Does the statement reference the current receiver?** Directly via `this`/`super`, or indirectly via an instance field name, instance method, method reference, or inner class needing an enclosing instance.
3. **If yes, is it strictly a *simple assignment* to a field of the current class, without an initializer, and outside any lambda/inner class?** That is the primary exception.
4. **If it does not access the current receiver, the statement must still be valid standard Java:** types, definite assignment, exceptions, scope, accessibility, `final`/effectively final conditions, and constructor grammar.
5. **At runtime, do any side effects or callbacks occur before the object completes?** Syntactically valid code is not automatically well-designed code.

Quick lookup table:

| Code in prologue / invocation argument | Java 25 Verdict | Brief Explanation |
|---|---|---|
| `if (x < 0) throw ...;` | Valid | `x` is a parameter |
| `String clean = x.strip();` | Valid | Calls method on an object other than current `this` |
| `int n = Math.max(0, x);` | Valid | Static method + local input |
| `super(clean);` | Valid | Explicit constructor invocation |
| `this(clean);` | Valid | Explicit constructor delegation |
| `this.id = x;` with `int id;` | Valid under restricted conditions | Simple assignment to a field without an initializer |
| `this.id = x;` with `int id = 1;` | **Compile error** | Field has a declaration initializer |
| `int a = this.id;` | **Compile error** | Reads current instance |
| `id += 1;` | **Compile error** | Compound assignment reads field |
| `toString();` or `this.toString();` | **Compile error** | Instance method of receiver |
| `super.toString();` | **Compile error** | Member access via `super` |
| `this::toString` | **Compile error** | Method reference captures receiver |
| `new Inner()` when `Inner` is a non-static member of current class | **Compile error** | Needs unready enclosing instance |
| `new StaticNested()` | Valid if type/access are valid | Does not need current instance |
| `System.out.println(other.id);` | Valid if `other` is accessible | Reads a different object |
| `Outer.this.value` in inner `Inner`'s prologue | Can be valid | Accesses a **different** enclosing object |
| Placing `super()` in both `if` branches | **Compile error** | Invalid constructor grammar |
| Omitting explicit `super()` and writing statements first | May be valid, **but is not a prologue** | Java inserts implicit `super()` at the start |

*Note:* the table assumes all other variables and types are validly declared. For erroneous lines, the compiler may emit multiple diagnostics; focus on the **context before vs. after the constructor invocation** rather than merely matching keywords.

## 12. Production-Ready Java 25 Design Patterns

### 12.1. Prefer Local Variables for Validation and Passing Immutable Data to the Superclass

Example of an `HttpEndpoint` whose URL field requires normalization:

```java
import java.net.URI;
import java.util.Objects;

class EndpointBase {
    private final URI endpoint;

    EndpointBase(URI endpoint) {
        this.endpoint = Objects.requireNonNull(endpoint);
    }

    URI endpoint() {
        return endpoint;
    }
}

final class HttpsEndpoint extends EndpointBase {
    HttpsEndpoint(String rawUrl) {
        URI prepared = URI.create(Objects.requireNonNull(rawUrl).trim());

        if (!"https".equalsIgnoreCase(prepared.getScheme())) {
            throw new IllegalArgumentException("HTTPS required");
        }
        if (prepared.getHost() == null) {
            throw new IllegalArgumentException("Host required");
        }

        super(prepared);
    }
}
```

`URI.create`, scheme validation, and host checks happen before `EndpointBase` state is created. This is a direct use case for JEP 513 because invalid input is caught early, easily tested, and requires no receiver access.

**Remaining risk:** this snippet does not replace a full secure URL validation policy (SSRF, DNS, ports, redirects, credentials). In production, validate according to specific security requirements. The goal here is illustrating early construction context, not building a complete URL filter.

### 12.2. Do Not Call External Services Before `super()` Without Strong Justification

```java
class OrderGateway extends EndpointBase {
    OrderGateway(String rawUrl) {
        URI uri = URI.create(rawUrl);
        // externalClient.register(uri); // Avoid: side effect before object completion
        super(uri);
    }
}
```

Even when calling another static/client object is valid at the language level, **calling network/database APIs, logging sensitive data, registering callbacks, or creating resources with side effects** in the prologue is risky: the parent constructor can still fail, and failed object creation does not automatically undo prior effects. Prefer pure validation, transformation, and preparing immutable data.

### 12.3. Do Not Use Early Field Assignment as a Way to "Let `this` Escape"

Valid case:

```java
final class PreparedChild extends IdentityBase {
    private final int id;

    PreparedChild(int id) {
        if (id < 1) {
            throw new IllegalArgumentException("id must be positive");
        }
        this.id = id; // Only sets the current field.
        super();
    }
}
```

Invalid case:

```java
class LeakyChild extends IdentityBase {
    LeakyChild() {
        // Registry.global().register(this); // ERROR: accessing this
        super();
    }
}
```

Early construction context limits are a **language guardrail** protecting object state; broader issues such as callbacks from superclass constructors, concurrent publication after construction, or `this` escaping from instance initializers still require careful design.

### 12.4. Java 25 Final Differs from Earlier Preview Stages

Flexible constructor bodies went through preview rounds prior to Java 25; you may encounter older articles describing "statements before super" as a feature needing `--enable-preview`. For **official JDK 25**:

- `super(...)` and `this(...)` are allowed after a valid prologue.
- Early construction context rules and the assignment exception are specified in **JLS SE 25**.
- Compile Java 25 code with `javac --release 25`; `--enable-preview` is not required for JEP 513.
- If an IDE or static analyzer flags `super(...)` after an `if`, check the project's Java language level, parser, and JDK rather than reverting code to old preview workarounds.
- If you must build for a Java runtime below 25, **do not** assume this syntax can be used merely because the build machine has JDK 25 installed; keep the source release aligned with the chosen runtime.

**Feature limits:** JEP 513 changes only part of constructor syntax and semantics. It does not establish thread-safety invariants, replace DI, solve every issue of overridden method calls from superclass constructors, or alter `final` and exception handling rules.

## 13. Self-Verification with `javac` — Expected Pass/Fail

Practice using **JDK 25**. Verify:

```bash
java --version
javac --version
```

Both the JVM and compiler must be compatible JDK 25 builds. Place each case in its own file or adjust as instructed to avoid duplicate class name collisions.

### 13.1. Passing Case: Validation and Simple Assignment Before `super()`

Create `EarlySuccess.java`:

```java
class BaseWithId {
    BaseWithId(int id) {
        System.out.println("Base id=" + id);
    }
}

public class EarlySuccess extends BaseWithId {
    private final int id;

    EarlySuccess(int id) {
        if (id <= 0) {
            throw new IllegalArgumentException("Invalid id");
        }
        this.id = id;  // JEP 513: early assignment allowed
        super(id);
        System.out.println("Child id=" + this.id);
    }

    public static void main(String[] args) {
        new EarlySuccess(42);
    }
}
```

Compile and run:

```bash
javac --release 25 EarlySuccess.java
java EarlySuccess
```

Expected:

```text
Base id=42
Child id=42
```

Try changing `new EarlySuccess(42)` to `new EarlySuccess(-1)`: compilation still succeeds, yet at runtime it throws `IllegalArgumentException` **before** `BaseWithId` prints anything. This proves the prologue executes before the superclass constructor call.

### 13.2. Failing Case: Reading a Field in the Early Context

Create `EarlyReadError.java`:

```java
class ParentForRead {
    ParentForRead() {}
}

class EarlyReadError extends ParentForRead {
    int count;

    EarlyReadError() {
        int snapshot = this.count; // ERROR: reading current instance field
        super();
    }
}
```

Test:

```bash
javac --release 25 EarlyReadError.java
```

**Expected:** the compiler returns a non-zero exit code, because an early context cannot read a receiver's field. Removing the read lets the constructor compile. Moving the read **after** `super()` makes it valid under normal instance access rules.

### 13.3. Failing Case: Field Already Has an Initializer

Create `EarlyInitializerError.java`:

```java
class EarlyInitializerError {
    int count = 10;

    EarlyInitializerError() {
        this.count = 20; // ERROR: field count has a declaration initializer
        super();
    }
}
```

Expect **compile failure**, even though `count` is not `final`. Because `count` has an initializer at declaration, the simple assignment exception **does not** apply.

### 13.4. Failing Case: Calling an Instance Method

Create `EarlyMethodError.java`:

```java
class EarlyMethodError {
    void inspect() {}

    EarlyMethodError() {
        inspect(); // ERROR: instance method on current receiver
        super();
    }
}
```

Expect **compile failure**. Replacing `inspect()` with a static helper that does not use current `this` can be valid.

### 13.5. Verification Matrix

| Case | `javac --release 25` | Program Run | Conclusion |
|---|---|---|---|
| Validate parameter before `super(...)` | PASS | PASS if input valid | Prologue runs before parent constructor |
| Assign `this.id = id` for blank `final` field | PASS | PASS if parent constructor completes | Simple assignment exception |
| Read `this.count` before `super()` | FAIL | Does not run | Reading current field is prohibited |
| Early-assign field `int count = 10;` | FAIL | Does not run | Fields with declaration initializers cannot be early-assigned |
| Call instance `inspect()` before `super()` | FAIL | Does not run | Cannot call instance method on current receiver |
| `this::inspect` before `super()` | FAIL | Does not run | Cannot capture current receiver |
| `count++` before `super()` | FAIL | Does not run | Compound read/write is not a simple assignment |
| `this(...)` after local validation | PASS | PASS if constructor chain valid | Early context applies to delegation |
| `super()` in both `if/else` branches | FAIL | Does not run | Invalid constructor grammar |
| Non-canonical `record` validating before `this(...)` | PASS | PASS | Records still obey record constructor rules |
| Superclass calls overridden method | PASS | May observe fields lacking initializers | Do not treat compilation as proof of safe invariants |

You can automate the cases expected to **fail compilation** using a smoke-test script comparing exit codes; do not mix failing code into production sources or treat every build failure as "passing the exercise."

## 14. Scenario-Based Self-Assessment Exercises

### Exercise 1 — Assign Then Read

Predict which lines are valid:

```java
class Q1 {
    int value;

    Q1(int input) {
        this.value = input; // A
        // int copy = value; // B
        super();
    }
}
```

Explain why A can be valid while B is invalid even though A precedes B.

### Exercise 2 — No Explicit Invocation

```java
class Q2 {
    int number = 5;

    Q2() {
        System.out.println(number);
    }
}
```

Is printing `number` in the early construction context? Where does Java place the implicit `super()`?

### Exercise 3 — Lambda Capture

```java
class Q3 {
    int code;

    Q3(int value) {
        Runnable ok = () -> System.out.println(value);
        // Runnable bad = () -> System.out.println(this.code);
        super();
    }
}
```

Why is lambda `ok` valid while lambda `bad` is invalid? If `bad` is created after `super()`, what risks remain when passing it to another thread?

### Exercise 4 — Field with an Initializer

```java
class Q4 {
    int level = 7;

    Q4(int input) {
        // this.level = input;
        super();
        this.level = input;
    }
}
```

Which line triggers a compiler error if uncommented? If `level` is made `final`, what must be considered regarding the initializer and the epilogue assignment?

### Exercise 5 — Virtual Dispatch

Predict why a superclass might observe `id=42` yet `level=0` even though the subclass declares `int level = 99;`. Does Java 25 make calling overridable methods in a parent constructor completely safe?

### Suggested Answers

1. A is valid as a simple assignment to field `Q1.value` without an initializer. B reads the receiver in the early context, causing an error.
2. No. In a constructor without an explicit invocation, `super()` is implicitly invoked **before** any statement in the constructor body; `println(number)` is in the epilogue.
3. `ok` captures only a parameter/local, whereas `bad` references the current receiver. After `super()`, it is valid at the language level, yet passing a callback to another thread before construction finishes still raises publication and thread-safety hazards.
4. Early-assigning `level` before `super()` when it already has an initializer is prohibited. If `level` is `final` and already has an initializer, it cannot be reassigned in the epilogue like a mutable field.
5. `id` can be assigned in the prologue; `level` still holds its default value when the superclass calls the override, because the subclass's `= 99` initializer runs after the superclass constructor. The rule "do not call overridable methods in constructors" still holds.

## 15. Completion Checklist and Reliable Sources

You have met the lesson objectives when you can:

- Explain **prologue, explicit constructor invocation, epilogue, and early construction context** in a Java 25 constructor.
- Point out that the early context includes **arguments inside** `super(...)`/`this(...)`.
- Distinguish prohibited current-receiver accesses (`this`, `super`, instance field reads, instance methods, method references) from valid local, static, or external-object accesses.
- State accurately the exception for **simple assignment to a field declared by the current class without an initializer**, outside lambdas/inner classes, while still obeying `final`/definite assignment.
- Describe the execution order: prologue → constructor invocation → superclass initialization → instance field/initializer → epilogue, along with the special case for `this(...)`.
- Identify the risk of a superclass calling an overridable method and understand that early-assigning one field does not guarantee other fields are ready.
- Predict compile errors when assigning a field with an initializer, using `count++`, `this::method`, instantiating an inner class needing the current enclosing instance, or calling `super()` inside a branch.
- Write a non-canonical record example validating before `this(...)` without treating canonical record constructors like regular class constructors.
- Use `javac --release 25` to verify **final JEP 513**, without enabling preview merely because older guides mention JEP 482/492.

### References

1. [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): feature **final in Java 25**, design motivation, and scope.
2. [Oracle Java 25 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): valid/invalid examples, early construction context, field assignment, nested classes, and records.
3. [JLS Java SE 25 — §8.8.7 Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7): definition of prologue, epilogue, and early context.
4. [JLS Java SE 25 — §8.8.7.1 Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7.1): `super(...)`/`this(...)` syntax and invocation restrictions.
5. [JLS Java SE 25 — §6.5.6.1 Simple Expression Names](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.5.6.1): exception for early assignment to a field of the current class, without an initializer and outside lambdas/inner classes.
6. [JLS Java SE 25 — §12.5 Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5): execution order of prologue, constructor invocation, initializers, and epilogue.
7. [JLS Java SE 25 — §15.8.3 `this`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.8.3): restrictions on referencing the current object.
8. [Oracle JDK 25 — `javac` options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): configuring `--release 25` and preview policy.

**Currency note:** This lesson focuses on **official JDK 25** and rules that remain applicable in modern Java. For newer JDKs, verify against the corresponding JLS version and active compiler/toolchain; do not keep workarounds from preview stages as Java 25 rules, and do not bypass the standard constructor mechanism to circumvent initialization limits.
