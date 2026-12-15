# Refactoring Long Constructors and Testing Object Immutability

## 1. Context, Problem, and Objectives

This lesson belongs to the **Flexible Constructor Bodies** chapter of the **JAVA_VERSION_JAVA25** module. Java 25 offers many capabilities useful for modern Java development—compact source files, module imports, flexible constructor bodies, `ScopedValue`, the Key Derivation Function API, AOT cache, and JFR. Here we focus on **JEP 513 — Flexible Constructor Bodies**, standardized in **Java 25**, to improve constructor design, state management, and ensuring objects are valid from the moment they are created.

A long constructor often tries to do too many things at once:

- Validate parameters (nulls, blank strings, numeric bounds, time intervals).
- Normalize data (stripping whitespace, converting formats).
- Copy external mutable structures into private snapshots.
- Pass data to the superclass constructor.
- Assign numerous fields, sometimes triggering side effects.
- Fail after the superclass has already done work that should have been avoided on invalid input.

A careless fix that merely "moves every line before `super(...)`" may **fail to compile**, or still produce an object whose state can be mutated indirectly. Therefore, you must design **construction order**, **invariants**, and **immutability** together.

### Expected Outcomes

After this lesson, you will be able to:

1. Describe the `prologue`, `super(...)`/`this(...)`, and `epilogue` in a Java 25 constructor.
2. Distinguish operations **permitted** before a constructor invocation from operations **prohibited** in an *early construction context*.
3. Refactor a long constructor step by step: identify invariants → validate/normalize inputs → take defensive snapshots → delegate responsibilities to value objects → call parent → safely publish state.
4. Distinguish `final`, immutable objects, defensive copies, and *deep immutability*.
5. Test rejecting invalid inputs **before side effects** in the parent constructor; verify the object cannot be mutated after construction.
6. Build JUnit 5 regression tests covering all construction paths and mutable aliasing cases.
7. Explain why **Java 25 does not require `--enable-preview` for JEP 513** and avoid carrying old preview rules into current environments.

The exercises include illustrative Java 25 code and JUnit 5 snippets. This is instructional material; **builds and tests have not been executed here**, so run them on JDK 25 in your project to verify actual behavior.

## 2. JEP 513 Is an Official Feature in Java 25

Java 22, 23, and 24 had preview rounds of the "statements before `super(...)`" feature. **As of Java 25, JEP 513 — Flexible Constructor Bodies is a permanent feature.** Do not configure `--enable-preview` just to use the material in this lesson.

The old style remains valid:

~~~java
class Base {
    Base(String code) { }
}

class OldStyle extends Base {
    OldStyle(String input) {
        super(input);
        // Validation and processing after super(...) has already run.
    }
}
~~~

Java 25 permits:

~~~java
class Base {
    Base(String code) {
        System.out.println("Base constructed for " + code);
    }
}

class NewStyle extends Base {

    NewStyle(String input) {
        // PROLOGUE: runs before super(...).
        String normalized = java.util.Objects.requireNonNull(input).strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("code must not be blank");
        }

        super(normalized);

        // EPILOGUE: runs after super(...) completes.
        System.out.println("Subclass constructed");
    }
}
~~~

This example works with JDK 25's `javac`/`java`; it does not depend on preview or incubator APIs.

What is new is **being able to perform necessary work at the top of a constructor** before delegating initialization to the superclass or another constructor of the same class. What has not changed: object creation still obeys Java semantics and restrictions against reading or using an incompletely initialized object.

Primary references: [Oracle Java 25 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html), [JLS 25 §8.8.7](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7).

## 3. Initialization Lifecycle: Prologue, Invocation, Epilogue

A constructor with an explicit `super(...)` or `this(...)` call is divided into:

~~~text
Constructor Child(...)
├── Prologue: statements before the constructor invocation
├── super(...) OR this(...)  (at most one explicit invocation)
└── Epilogue: statements after the constructor invocation
~~~

According to JLS rules, a constructor invocation cannot be placed arbitrarily inside an `if` branch or a loop; it belongs to a special syntactic structure of constructor bodies. Do not assume Java 25 allows two different `super(...)` calls on two conditional branches.

### 3.1. What Runs When Calling super?

Conceptually, for `Child extends Parent` and a constructor with `super(...)`:

~~~mermaid
sequenceDiagram
    participant App as Caller new Child(...)
    participant Child as Child Constructor
    participant Parent as Parent Constructor
    participant Fields as Child Field Initializers

    App->>Child: new Child(input)
    Child->>Child: Prologue: validate, normalize, permitted field assignments
    Child->>Parent: super(prepared arguments)
    Parent-->>Child: Parent constructor completes
    Child->>Fields: Run Child's instance field/instance initializers
    Fields-->>Child: Complete
    Child->>Child: Epilogue
    Child-->>App: Return initialized instance
~~~

**Subtle point:** instance field initializers and instance initializer blocks of the subclass normally run after the superclass constructor invocation. Therefore, if you assign a field before `super(...)`, that field must be eligible for early assignment under the JLS. Do not declare an initializer and then attempt to reassign the same blank `final` in the prologue.

If a constructor **writes neither `super(...)` nor `this(...)`**, Java still inserts an **implicit** no-arg superclass constructor call before the body, which is treated as the epilogue. To run validation *before* a no-arg parent, you must write `super();` explicitly right after the validation.

### 3.2. Early Construction Context

The *early construction context* comprises the prologue statements **and argument expressions** inside `super(...)`/`this(...)`. This is the period during which the object under creation cannot be used freely.

| Operation before `super(...)` | Valid? | Reason |
| --- | --- | --- |
| Validate a parameter and `throw IllegalArgumentException` | Yes | Does not read instance state |
| Declare/assign local variables and normalize `String` | Yes | Strictly from parameters/locals |
| Call static helpers or use `Objects.requireNonNull` | Yes | Does not depend on incomplete instance |
| Create `List.copyOf(input)` | Yes | Builds a snapshot from input data |
| Assign a blank field declared **in the current class** and **without an initializer** using simple `=` | Yes, if obeying definite assignment | JLS-permitted exception for early field setup |
| Read `this.field` or `field` of the current instance | No | Reading instance state before initialization |
| `this.field++` or `this.field += 1` | No | Operation needs to read current field value |
| Call instance method `validate()` on the object being created | No | Could access `this` and incomplete state |
| Call `super.someMethod()` / read `super.field` | No | Accessing superclass instance in early context |
| `System.out.println(this)` or pass `this` into a callback | No | Object is incomplete; risk of escape |
| Assign a field with an initializer or a superclass field from prologue | No | Not covered by the permitted exception |
| Put `super(...)` inside an `if` branch | No | Invalid constructor invocation structure |
| Write `return;` in the constructor | No | Constructor prologue forbids `return` statements |

**Be careful with `this`:** `this.value = prepared;` can be valid if `value` is a blank field of **the class currently being initialized**, yet using `this` in other ways in the prologue is restricted. Thus, saying "everything containing `this` before `super` is banned" is an overstatement; saying "you can freely call methods on `this`" is also wrong.

## 4. Case Study: A Long Constructor with Multiple Invariants

Let us build a simple business domain: **Subscription**.

A subscription has:

- `UUID id` managed by the superclass `EntityBase`.
- `accountCode`: non-null, non-empty after normalization.
- `Plan`: policy containing allowed seat count and normalized feature list.
- `startsAt` and `endsAt`: start time must be earlier than end time.

**Invariants to protect:**

| Field | Invariant |
| --- | --- |
| `id` | Non-null |
| `accountCode` | Non-null, non-blank, no leading/trailing whitespace |
| `plan.seats` | Greater than 0 |
| `plan.features` | Unmodifiable snapshot; items non-null/non-blank and normalized |
| `startsAt` | Non-null |
| `endsAt` | Non-null and **after** `startsAt` |
| Overall object | No public setters; does not expose mutable collections |

On invalid input, no object **must be returned** and ideally unnecessary side effects in the parent constructor should be prevented.

### 4.1. Initial Design: Many Parameters, Scattered Logic

Before refactoring (technical illustration, not recommended design):

~~~java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

class EntityBase {
    private final UUID id;

    EntityBase(UUID id) {
        this.id = id;
    }

    public UUID id() { return id; }
}

final class SubscriptionLegacy extends EntityBase {
    private final String accountCode;
    private final int seats;
    private final List<String> features;
    private final Instant startsAt;
    private final Instant endsAt;

    SubscriptionLegacy(UUID id, String code, int seats,
                       List<String> features,
                       Instant startsAt, Instant endsAt) {
        super(id);
        this.accountCode = code;
        this.seats = seats;
        this.features = features;
        this.startsAt = startsAt;
        this.endsAt = endsAt;
    }
}
~~~

This constructor has several flaws:

- `id`/`code` can be null, `seats` can be negative, and the time range can be inverted.
- `features` retains a **reference to a `List` owned by the caller**, without taking a defensive snapshot.
- `final List<String> features` only prevents reassigning the reference; **the list contents can still be mutated externally**.
- Too many parameters of the same type make parameter transposition easy to miss during code review.
- No control over validation order relative to superclass constructor work.

**Do not** conclude "every constructor with six parameters is wrong." The issue is that they represent distinct concepts without clear invariants.

## 5. Refactoring Step 1: Group Values into an Immutable Value Object

Use `record Plan` to group two related parameters; a record has final fields yet must still **copy mutable collections**.

Create `src/Plan.java`:

~~~java
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public record Plan(int seats, List<String> features) {

    public Plan {
        if (seats <= 0) {
            throw new IllegalArgumentException("seats must be positive");
        }

        Objects.requireNonNull(features, "features");

        List<String> cleaned = features.stream()
            .map(value -> Objects.requireNonNull(value, "feature"))
            .map(String::strip)
            .map(value -> value.toUpperCase(Locale.ROOT))
            .toList();

        if (cleaned.isEmpty() || cleaned.stream().anyMatch(String::isBlank)) {
            throw new IllegalArgumentException("features must be non-empty");
        }

        if (cleaned.stream().distinct().count() != cleaned.size()) {
            throw new IllegalArgumentException("duplicate features");
        }

        // Reassign parameter of the record compact constructor.
        // Java assigns this snapshot to the record's field.
        features = List.copyOf(cleaned);
    }
}
~~~

**What did we protect?**

1. `seats` is always positive in any successfully constructed `Plan`.
2. Every element string is normalized into a canonical feature code.
3. `List.copyOf(...)` creates an unmodifiable list; no mutable alias from the caller is retained.
4. `String` is immutable, so this list can be considered deep immutable at the element level.
5. `Plan` is a record without setters and designed as a value object.

**Limitation:** a record by itself is **not automatically deep immutable** if a component contains an array, a mutable `List`, a `Date`, or any mutable object. Here we must explicitly create a defensive snapshot. Additionally, the input collection should not be concurrently mutated by another thread during copying/normalization; in multi-threaded workflows, enforce appropriate synchronization or ownership protocols on inputs.

### 5.1. Tests to Write Immediately for Plan

Verify four groups:

- `seats <= 0` is rejected.
- `features` being null, empty, containing null/blank, or having duplicates after normalization is rejected.
- Mutating the input `ArrayList` after construction does not affect `plan.features()`.
- Calling `plan.features().add(...)` is rejected.

These are **value** tests, independent of Spring Boot or any DI framework.

## 6. Refactoring Step 2: Validate and Normalize Before `super(...)`

Create `src/EntityBase.java`:

~~~java
import java.util.Objects;
import java.util.UUID;

public abstract class EntityBase {
    private final UUID id;

    protected EntityBase(UUID id) {
        this.id = Objects.requireNonNull(id, "id");
    }

    public final UUID id() {
        return id;
    }
}
~~~

The parent class manages only the ID and **does not call overridable methods in its constructor**. This avoids leaking an incompletely initialized `this`.

Create `src/Subscription.java`:

~~~java
import java.time.Instant;
import java.util.Locale;
import java.util.Objects;
import java.util.UUID;

public final class Subscription extends EntityBase {
    private final String accountCode;
    private final Plan plan;
    private final Instant startsAt;
    private final Instant endsAt;

    public Subscription(UUID id, String rawCode, Plan plan,
                        Instant start, Instant end) {

        // 1. PROLOGUE: use only inputs and locals.
        String normalized = Objects.requireNonNull(rawCode, "accountCode")
            .strip()
            .toUpperCase(Locale.ROOT);

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("accountCode must not be blank");
        }

        Plan validPlan = Objects.requireNonNull(plan, "plan");
        Instant validStart = Objects.requireNonNull(start, "start");
        Instant validEnd = Objects.requireNonNull(end, "end");

        if (!validStart.isBefore(validEnd)) {
            throw new IllegalArgumentException("end must be after start");
        }

        UUID validId = Objects.requireNonNull(id, "id");

        // 2. Assign only blank final fields declared by Subscription itself.
        this.accountCode = normalized;
        this.plan = validPlan;
        this.startsAt = validStart;
        this.endsAt = validEnd;

        // 3. Call parent constructor AFTER full validation.
        super(validId);

        // 4. EPILOGUE: if needed, perform only work that preserves invariants.
    }

    public String accountCode() { return accountCode; }
    public Plan plan() { return plan; }
    public Instant startsAt() { return startsAt; }
    public Instant endsAt() { return endsAt; }
}
~~~

**Important properties of the new constructor:**

- `Subscription` is `final`, so no subclass can override its behavior.
- `Subscription`'s fields are **blank final fields** (no initializers), so early assignment is allowed under JEP 513.
- `Plan` already enforces its own valid state and returns an unmodifiable list.
- `UUID`, `String`, and `Instant` are immutable types; getters returning references to these types do not leak mutable state.
- No setters, and `Subscription`'s constructor does not accept a raw mutable `List`.
- Domain checks run before the parent constructor is called. If input is invalid, `EntityBase` is not entered.
- The parent constructor remains a mandatory part of object creation; reordering validation **does not** skip JVM initialization steps.

**Model limitation:** `end > start` is only an intrinsic invariant between two timestamps. This lesson does not validate `end` against `Instant.now()` because doing so makes tests clock-dependent and non-deterministic across runs. If business rules truly require "end in the future," pass a `Clock` or reference timestamp instead of implicitly reading the system clock.

### 6.1. Data Flow After Refactoring

~~~mermaid
flowchart TD
    A["Input: id, rawCode, plan, start, end"] --> B["Prologue: null checks, normalize, validate range"]
    B --> C{"Valid?"}
    C -->|No| D["Throw exception; do not call parent constructor"]
    C -->|Yes| E["Assign Subscription's blank final fields"]
    E --> F["super(validId)"]
    F --> G["EntityBase initializes id"]
    G --> H["Epilogue if any"]
    H --> I["Subscription complete and returned"]
~~~

An object allocated at the JVM level is not the same as a successfully published instance. If the constructor throws an exception, the caller does not normally receive an object; however, if the constructor or parent **already leaked `this`**, those effects do not roll back automatically. Therefore, avoid registering callbacks, emitting events, spawning threads, or publishing references from constructors.

## 7. Early Field Assignment: Valid Yet Not Mandatory by Default

JEP 513 addresses a special scenario: a superclass constructor makes a virtual call (virtual dispatch) to a method overridden in the subclass. If the subclass's field has not yet been initialized, that method can observe default values such as `0` or `null`.

Example illustrating the semantics:

~~~java
class Parent {
    Parent() {
        printValue();     // Poor design: calling an overridable method in constructor.
    }

    void printValue() {
        System.out.println("Parent");
    }
}

class Child extends Parent {
    final int value;

    Child(int value) {
        this.value = value;  // Child's blank final, assignment permitted.
        super();
    }

    @Override
    void printValue() {
        System.out.println(value);
    }
}
~~~

When running `new Child(42)` on Java 25, the callback from `Parent` sees `42` instead of `0` from the unassigned-field scenario. Yet **this is not a recommendation to have parent constructors call overridable methods**. An object may have many other unready fields and invariants; initializing one field early does not make the entire object valid.

**Preferred design:** parent constructors do not call overridable methods; do not publish `this`; validate data before calling the parent; use final classes or composition where appropriate. Early field assignment is a supporting tool, not a replacement for proper object lifecycle design.

### 7.1. Invalid Assignments in the Prologue

~~~java
class BadChild extends Parent {
    private int value = 1;  // Field with initializer.

    BadChild(int n) {
        // this.value = n;   // Cannot use early assignment on a field with an initializer.
        // value++;          // Invalid: needs to read current instance before super.
        // System.out.println(this); // Invalid: using this before initialization completes.
        // printValue();     // Invalid: calling instance method.
        super();
        this.value = n;      // Valid after super.
    }
}
~~~

The commented lines are **intentionally invalid examples**. While studying, try uncommenting them one by one and compiling to inspect the corresponding errors; then restore the valid code.

### 7.2. `this(...)` and Constructor Chaining

With multiple constructors, data can be prepared before the `this(...)` invocation:

~~~java
public final class Range {
    private final int min;
    private final int max;

    public Range(int min, int max) {
        if (min > max) {
            throw new IllegalArgumentException("min must not exceed max");
        }
        this.min = min;
        this.max = max;
    }

    public Range(String encoded) {
        String[] parts = java.util.Objects.requireNonNull(encoded).split(":");
        if (parts.length != 2) {
            throw new IllegalArgumentException("expected min:max");
        }

        int parsedMin = Integer.parseInt(parts[0].strip());
        int parsedMax = Integer.parseInt(parts[1].strip());

        this(parsedMin, parsedMax);
    }

    public int min() { return min; }
    public int max() { return max; }
}
~~~

The `String` constructor prepares two integers **before `this(...)`**; the two-int constructor is the single place assigning the final fields. Do not create two assignment sites for the same blank `final` when using constructor chaining: Java enforces definite assignment and forbids reassignment.

**Pattern to avoid:** having one overload normalize and assign some fields itself, then delegate via `this(...)` to another overload that also assigns those fields; definite-assignment/constructor-chaining checks may reject it, and it hurts readability. Put field assignments in a single primary responsible constructor.

### 7.3. Records and Shorter Constructors

When an object does not need to inherit from a base class, a record can be used. Record canonical and compact constructors follow their own rules and **do not use regular-class `super(...)`**.

Example:

~~~java
public record MoneyAmount(long minorUnits, String currency) {
    public MoneyAmount {
        if (minorUnits < 0) {
            throw new IllegalArgumentException("negative minorUnits");
        }
        currency = java.util.Objects.requireNonNull(currency).strip();
        if (currency.isEmpty()) {
            throw new IllegalArgumentException("currency must not be blank");
        }
    }
}
~~~

If a **non-canonical record constructor** is needed, it must delegate to the canonical constructor via `this(...)`; Java 25 permits validating/preparing before that call. Do not directly apply regular-class blank final assignment syntax to record components inside a compact canonical constructor.

## 8. Testing Immutability with JUnit 5

To verify that an object is immutable, tests must exercise **the paths through which state could change**, not merely check that the constructor throws no exceptions.

Assuming the project includes JUnit Jupiter 5 and compiles `EntityBase.java`, `Plan.java`, and `Subscription.java` with JDK 25, create `SubscriptionTest.java`:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class SubscriptionTest {

    private static final UUID ID =
        UUID.fromString("aa3f810c-86b0-4ca9-9a1d-3b2c0d8e2c33");

    private static final Instant START =
        Instant.parse("2026-01-01T00:00:00Z");
    private static final Instant END =
        Instant.parse("2027-01-01T00:00:00Z");

    @Test
    void normalizesInputsAndPreservesInvariants() {
        Plan plan = new Plan(3, List.of(" audit ", "report"));

        Subscription value = new Subscription(
            ID, "  member-42  ", plan, START, END
        );

        assertAll(
            () -> assertEquals(ID, value.id()),
            () -> assertEquals("MEMBER-42", value.accountCode()),
            () -> assertEquals(3, value.plan().seats()),
            () -> assertEquals(
                List.of("AUDIT", "REPORT"),
                value.plan().features()
            ),
            () -> assertEquals(START, value.startsAt()),
            () -> assertEquals(END, value.endsAt())
        );
    }

    @Test
    void takesSnapshotOfMutableInputCollection() {
        ArrayList<String> source = new ArrayList<>();
        source.add("audit");
        source.add("report");

        Plan plan = new Plan(2, source);
        Subscription value = new Subscription(
            ID, "member-42", plan, START, END
        );

        source.set(0, "REMOVED");
        source.add("ROOT");

        assertEquals(
            List.of("AUDIT", "REPORT"),
            value.plan().features()
        );

        assertThrows(
            UnsupportedOperationException.class,
            () -> value.plan().features().add("ADMIN")
        );
    }

    @Test
    void rejectsBlankAccountAndInvalidTimeRange() {
        Plan plan = new Plan(2, List.of("AUDIT"));

        assertThrows(
            IllegalArgumentException.class,
            () -> new Subscription(ID, "  ", plan, START, END)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new Subscription(ID, "member", plan, END, START)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new Subscription(ID, "member", plan, START, START)
        );
    }

    @Test
    void rejectsNullFields() {
        Plan plan = new Plan(1, List.of("READ"));

        assertThrows(
            NullPointerException.class,
            () -> new Subscription(null, "member", plan, START, END)
        );
        assertThrows(
            NullPointerException.class,
            () -> new Subscription(ID, null, plan, START, END)
        );
        assertThrows(
            NullPointerException.class,
            () -> new Subscription(ID, "member", null, START, END)
        );
        assertThrows(
            NullPointerException.class,
            () -> new Subscription(ID, "member", plan, null, END)
        );
        assertThrows(
            NullPointerException.class,
            () -> new Subscription(ID, "member", plan, START, null)
        );
    }

    @Test
    void rejectsInvalidPlanDefinitions() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new Plan(0, List.of("READ"))
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new Plan(1, List.of())
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new Plan(1, List.of("   "))
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new Plan(1, List.of("audit", "AUDIT"))
        );
        assertThrows(
            NullPointerException.class,
            () -> new Plan(1, null)
        );
    }
}
~~~

### 8.1. Interpreting Test Results Properly

| Test | Invariant Proven | Limitation |
| --- | --- | --- |
| `normalizesInputsAndPreservesInvariants` | Data structure is normalized, getters return expected state | Does not prove every possible input is valid |
| `takesSnapshotOfMutableInputCollection` | No simple alias to source `ArrayList`; exposed list is unmodifiable | Does not automatically prove thread safety if source is mutated during construction |
| `rejectsBlankAccountAndInvalidTimeRange` | Rejects blank code and invalid time ordering | Does not test every string representation |
| `rejectsNullFields` | Clear null policy | Exception type is an API contract choice to evaluate |
| `rejectsInvalidPlanDefinitions` | Bounds and uniqueness policy for `Plan` | Does not replace static analysis or large-scale data review |

**Important:** failure tests should assert against concrete inputs, not exact exception messages unless messages are part of a public contract. If you want to test messages, define the API's error policy explicitly.

### 8.2. Dedicated Test Verifying Failure Before the Parent Constructor

Part of Java 25's benefit is moving validation before the parent call. To test ordering without timing measurements or opening network connections, build a *fixture*:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class FailFastOrderTest {

    static class TrackedBase {
        static int calls = 0;

        TrackedBase() {
            calls++;
        }
    }

    static final class ValidatedChild extends TrackedBase {
        final int quantity;

        ValidatedChild(int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity");
            }

            this.quantity = quantity;
            super();
        }
    }

    @Test
    void rejectsInvalidValueBeforeCallingParent() {
        TrackedBase.calls = 0;

        assertThrows(
            IllegalArgumentException.class,
            () -> new ValidatedChild(-1)
        );
        assertEquals(0, TrackedBase.calls);

        ValidatedChild good = new ValidatedChild(5);
        assertEquals(1, TrackedBase.calls);
        assertEquals(5, good.quantity);
    }
}
~~~

This is a **sequential** fixture, not designed for multiple threads running concurrently due to the illustrative static counter. In real tests, use a thread-safe test double or an injected dependency when observing side effects. **Do not treat a side-effecting parent constructor as a default design choice**; this test exists to prove semantic ordering.

## 9. Deeper Testing: Mutation, Property-Based, and Concurrency

### 9.1. Input Testing Matrix

| Input | Expectation | Why It Matters |
| --- | --- | --- |
| `accountCode = null` | Rejected | Keeps null out of state |
| `accountCode = "  "` | Rejected | Stripping yields empty string |
| `accountCode = " a-1 "` | Becomes `"A-1"` | Predictable normalization |
| `plan.seats = 0` or negative | Rejected | Invalid value |
| Empty `features` | Rejected | Plan must have at least one feature |
| `features` containing null | Rejected | Disallows null elements |
| `features = ["read", "READ"]` | Rejected | Duplicate after normalization |
| `endsAt == startsAt` | Rejected | Time interval must have positive duration |
| `endsAt < startsAt` | Rejected | Invalid ordering |
| Mutating source list after creation | `Subscription` unchanged | No mutable alias |
| Attempting to modify returned list | Rejected | Getter does not expose mutable collection |
| Input mutated mid-construction | Do not assume total safety | Caller must manage concurrency or synchronize snapshots |

You can write property-based tests with jqwik or a similar library **if the project intentionally adds the dependency**: generate account code strings, feature sets, and time intervals, and verify every successfully created instance satisfies invariants. You do not need to add a library just to understand this idea.

### 9.2. Why `final` Is Not Yet Deep Immutability

Compare:

~~~java
final class ShallowBox {
    private final java.util.List<String> items;

    ShallowBox(java.util.List<String> items) {
        this.items = items; // reference is final, data is STILL mutable.
    }

    java.util.List<String> items() { return items; }
}
~~~

with:

~~~java
final class SnapshotBox {
    private final java.util.List<String> items;

    SnapshotBox(java.util.List<String> items) {
        this.items = java.util.List.copyOf(items);
    }

    java.util.List<String> items() { return items; }
}
~~~

`SnapshotBox` is stronger because the list is unmodifiable, yet if elements are **mutable objects**, `List.copyOf` **does not deep-copy each element**. In that case, you must copy or freeze each element (or use immutable value objects).

**Array case:** if a constructor accepts `byte[]` as a secret or payload and wants to protect the snapshot, it must `clone()` or copy properly at both input and getter. A `final byte[]` still has mutable elements. For sensitive data, also consider data lifecycles and zeroing buffers; this lesson focuses on immutability modeling and does not replace dedicated security engineering.

### 9.3. Do Not Publish `this` Inside a Constructor

An anti-pattern:

~~~java
class Dangerous {
    Dangerous(java.util.function.Consumer<Dangerous> callback) {
        // callback.accept(this);   // Do not publish this before completion.
    }
}
~~~

In Java 25's early construction context, passing `this` like this is prohibited. **After `super(...)`**, the compiler may allow using `this`, yet exposing the object before all invariants and initializations finish remains hazardous. Better: design a factory or service that finishes constructing the object first and only then registers event listeners or puts the reference into a registry outside the constructor.

### 9.4. `final` and Thread Safety

`final` fields give Java important memory-model guarantees when an object is properly constructed. However, they **do not guarantee thread safety on their own** if:

- the object leaks `this` before the constructor completes;
- getters return mutable structures;
- a field references a mutable element that is modified concurrently;
- a parent or child constructor triggers background tasks or callbacks while the object is still unstable.

Therefore, aim for **safe construction + defensive copies + no escape**, not merely marking every field `final`.

## 10. Refactoring a Long Constructor in a Controlled Way

A practical workflow:

### Step A — List Responsibilities

Read the existing constructor and tag every line under one of these groups:

- Pure validation (nulls, ranges, formats).
- Pure normalization (trimming, casing, canonicalization).
- Derived values (computed from inputs).
- Defensive copies / immutable snapshots.
- Parent or alternate constructor invocation.
- Field assignments.
- Side effects (DB, network, publishing events, externally interacting logs).

Do not cram I/O and complex business orchestration into the prologue just because Java 25 permits statements there. Constructors should be as pure and deterministic as possible.

### Step B — Write Invariant Tests First

Write tests catching invalid inputs, verifying snapshots, and checking that no side effects happen before validation. Keep a baseline passing state. If a module still targets an older JDK, you can add tests first and switch the toolchain on a separate upgrade branch.

### Step C — Create Value Objects for Parameter Groups

In our example, we grouped `seats` and `features` into `Plan`, though you should avoid dumping unrelated parameters into a "data bag" of nullable fields. Each value object should own a cohesive set of invariants.

### Step D — Move Pure Validation and Precomputation into the Prologue

Normalize `accountCode`, check `start/end`, and snapshot inputs. Use only locals and static methods independent of the instance under creation. If validation throws, the parent constructor never runs.

### Step E — Assign Eligible Blank Fields, Call Parent Once

Assign fields of the current class if JEP 513 permits it and it clarifies the design. With `this(...)`, prefer one "primary" constructor owning assignments. Keep `super(...)`/`this(...)` at constructor body level, never inside `if`.

### Step F — Remove Side Effects from Object Construction

Saving to a DB, publishing events, attaching listeners, calling web services, or registering in a global registry belongs in an application service, a factory, or a post-construction step. Constructors should focus purely on building valid state.

### Step G — Re-run Tests and Review Escape Paths

Search all object creation sites (`new`, reflection, serialization frameworks, ORM, dependency injection). Different instantiation paths might bypass the constructor you inspected or require a no-arg constructor. Immutability of a domain model **cannot be inferred from one constructor alone** if other mechanisms mutate fields.

### Step H — Verify the Operational Environment

Check the actual JDK runtime: `java -version`, `javac -version`; ensure the toolchain, container, and CI use Java 25. Do not add preview flags for JEP 513.

## 11. Technical Boundaries When Applying Flexible Constructor Bodies

### 11.1. Not Every Class Needs a Long Constructor

If a class does not extend a base class with a special constructor, it might simply use a record or a static factory. `JEP 513` is most useful when you need to validate/prepare data **before calling `super(...)`/`this(...)`** or assign blank fields for a valid reason.

### 11.2. Do Not Use Superclass Callbacks as an Invariant Measurement Tool

That JEP 513 allows early field assignment so a parent callback sees the assigned value **is no reason for a parent to intentionally call overridable methods in its constructor**. A base class constructor should not assume subclasses are initialized, since other fields and invariants may still be missing.

### 11.3. Do Not Apply Blindly to ORMs and Serialization

Persistence frameworks may impose different requirements: no-arg constructors, subclass proxies, field access, or hydration from external data. `final class` and `final field` in domain models may conflict with how an ORM instantiates entities. Verify your specific framework's instantiation/proxy mechanism; when needed, separate **immutable domain value objects** from mutable persistence entities.

### 11.4. Do Not Overlook Superclass Behavior

Validation before `super(...)` fails fast **before the parent runs**, yet **cannot roll back the parent** if the parent throws after causing side effects itself. Keeping parent constructors minimal, pure, and free of `this` escape remains the durable solution.

### 11.5. Be Careful with Superclass Instance Fields

The early field assignment exception applies only to fields of **the class currently being initialized** that satisfy JLS rules; it does not let you arbitrarily write superclass fields before the superclass is built. Do not access `super.field` or `super.method()` in the prologue.

### 11.6. Preserve Semantic Compatibility When Refactoring

Refactoring a constructor can change exception order, exception types, messages, parent call timing, and normalization behavior. Those changes can matter to callers, tests, instrumentation, or audits. Document what constitutes the API contract and change deliberately rather than silently altering behavior just to shorten a constructor.

### 11.7. Java 25 Features That Still Apply

JEP 513 is **final** as of Java 25, no longer a preview from JDK 22–24. Other Java 25 capabilities such as compact source files (JEP 512), module import declarations (JEP 511), Scoped Values (JEP 506), and the KDF API (JEP 510) are also standardized, though they have no mandatory link to constructor design here. AOT cache and JFR are runtime tools; they do not replace testing object invariants.

**Do not use old preview documentation** to add `--enable-preview` when compiling the JEP 513 snippets in this lesson.

## 12. Comprehensive Hands-On Exercise

**Context:** you inherit a `LegacySubscription` class with six parameters and a mutable features list assigned directly. Your task is to refactor it into a design that is easier to review and less error-prone.

### Stage 1 — Audit

1. Identify the invariants for ID, account code, plan, and time range.
2. Locate every mutable escape and every place where `this` could be published.
3. Run the example with JDK 25 `javac`/`java` and record the legacy behavior.
4. Aim to avoid changing public APIs beyond approved changes.

### Stage 2 — Refactor

1. Create `Plan` as a record with validation and `List.copyOf`.
2. Write a `final` `Subscription` with blank final fields.
3. Move normalization and validation into the prologue.
4. Assign eligible fields and then call `super(validId)`.
5. Remove setters and never return mutable references.

### Stage 3 — Test

1. Test the happy path with an account code requiring normalization.
2. Test null, blank, and invalid ranges.
3. Test mutating the source list after creation and mutating the returned list.
4. Test fail-fast ordering with the `TrackedBase` fixture.
5. Try adding a mutable array field to prove `final` alone is insufficient, then fix it with a defensive copy.
6. Run the test suite on JDK 25 without `--enable-preview`.

### Stage 4 — Review

A submission meets expectations when it can explain:

- Where are the prologue, constructor invocation, and epilogue?
- Why is assigning a blank field allowed before `super(...)` while reading a field is not?
- Why does invalid input never reach the parent constructor?
- What evidence proves `Plan` cannot be mutated via the input source or getter?
- If the parent constructor calls an overridable method or publishes the object, what risks remain?
- Why does Java 25 not require enabling preview for this code?

## 13. Self-Assessment Questions

1. From which Java version did JEP 513 become a permanent feature? Is `--enable-preview` needed in Java 25?
2. How does `prologue` differ from `epilogue`? What occurs between the two?
3. Can `super(...)` be placed inside an `if` when each branch passes different arguments?
4. Why is `Objects.requireNonNull(param)` valid in the prologue?
5. Why is calling `this.validate()` or `hashCode()` in the prologue normally invalid?
6. How do `this.value = n;` and `this.value++;` differ before `super(...)`?
7. Why can you early-assign only **blank fields** of the current class rather than arbitrarily assigning superclass fields?
8. If a subclass has a field initializer, how does its execution timing relate to the superclass constructor?
9. Why does `assertEquals(3, plan.seats())` not prove `features` is immutable?
10. How does `List.copyOf` differ from `final List`?
11. Does `List.copyOf` deep-copy mutable objects stored inside the list?
12. In the `Subscription` example, why do we not implicitly check `end > Instant.now()`?
13. What does the `TrackedBase` test prove about execution order on invalid input?
14. Why does a parent constructor calling an overridable method remain an anti-pattern even with early field assignment?
15. How does `this(...)` reduce duplicate assignments? What issue must be avoided with blank final fields?
16. In which cases is a record a simpler design than a regular class?
17. When refactoring a JPA/ORM entity, why can you not apply `final class`/blank final fields without checking framework requirements?
18. When a constructor throws an exception, is it guaranteed that no prior side effects occurred? Why?
19. To guarantee thread safety, is declaring all fields `final` sufficient?
20. What behavioral changes (exceptions, normalization, parent calls) must be reviewed when refactoring a public constructor?

## 14. References

- [OpenJDK JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): motivation, standardized status in Java 25, and semantic changes.
- [Oracle Java SE 25 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): examples of validating before `super(...)`, early construction context, early field assignment, and record constructors.
- [Java Language Specification SE 25 — §8.8.7 Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7): prologue, epilogue, and constructor structure.
- [JLS SE 25 — §8.8.7.1 Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7.1): restrictions on accessing instances in early construction contexts.
- [JLS SE 25 — §12.5 Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5): order of prologue, parent constructor call, field initializers, and epilogue.
- [JLS SE 25 — §16 Definite Assignment](https://docs.oracle.com/javase/specs/jls/se25/html/jls-16.html): checking blank final fields.
- [Oracle Java SE 25 — Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): permanent status of JEP 513.
- [Oracle Java SE 25 — Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html): compact canonical constructors and record components.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): assertions, `assertThrows`, and test lifecycles.
