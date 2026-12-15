# Exceptions During Record Construction and Preserving Object Immutability (Java 16+)

## 1. Problem statement: records are concise, but who guarantees valid data?

`record` is well suited for describing a dataset with a clear structure. For example:

```java
public record DateRange(java.time.LocalDate from,
                        java.time.LocalDate to) {}
```

This record already has a canonical constructor, `from()`/`to()` accessors, `equals()`, `hashCode()`, and `toString()`. However, **records do not automatically enforce business rules**: the snippet above still allows `from` or `to` to be `null`, or `to` to precede `from`. Furthermore, component fields are only **`final` at the reference level**: if a component points to a mutable list or object, the data can still change.

To use records safely, you must identify and protect the object's **invariants**: conditions that must hold true for every object *successfully created* and remain true throughout its lifetime.

For example, a record representing a lodging stay might have the following invariants:

1. Booking code `bookingId` must be non-`null` and non-empty after normalization.
2. `checkIn` and `checkOut` must be non-`null`; the check-out date must be after the check-in date.
3. `guestNames` must contain at least one guest name, with no `null` or blank names.
4. The guest list stored in the record must not change when the caller mutates the input list or attempts to mutate the list returned by the accessor.

**Responsibility for protecting invariants belongs in the canonical constructor.** If input is invalid, the constructor **throws an exception** so `new` does not return an object violating invariants. If input is valid, the constructor validates, optionally normalizes, and takes defensive copies before storing.

> **Version milestone:** Records were a preview feature in Java 14/15 and became standard in **Java 16** per [JEP 395](https://openjdk.org/jeps/395). Examples in this article use **standard Java 16+ record syntax**, still supported in modern Java; `--enable-preview` is not required.

## 2. Record constructors and exception-handling mechanics

A record has a **canonical constructor** matching all components. For `record DateRange(LocalDate from, LocalDate to)`, the canonical constructor parameters have corresponding types and order `from` and `to`.

When validating input, the most concise form is usually a **compact canonical constructor**:

```java
import java.time.LocalDate;
import java.util.Objects;

public record DateRange(LocalDate from, LocalDate to) {
    public DateRange {
        Objects.requireNonNull(from, "from");
        Objects.requireNonNull(to, "to");
        if (to.isBefore(from)) {
            throw new IllegalArgumentException(
                    "to must not be before from");
        }
    }
}
```

This is a **standalone file `DateRange.java`**. The constructor is named `DateRange` but **does not repeat the parameter list**. Java implicitly infers the `from` and `to` parameters from the record header. The compiler will assign the valid parameters to the corresponding `final` fields **after the compact constructor body finishes normally**.

Logical flow:

```text
Caller evaluates arguments for new DateRange(...)
      |
      v
Compact canonical constructor receives from/to parameters
      |
      +-- Validate null, date ordering, business rules
      |      |
      |      +-- If invalid: throw -> new does not return an object
      |      |
      |      +-- If valid: constructor body completes
      |
      v
Compiler auto-assigns parameters to component fields
      |
      v
The new expression finishes and returns a valid object
```

**You must not assign `this.from = from` or `this.to = to` inside a compact constructor.** Directly assigning a component field there causes a compile-time error. Instead, you can **reassign parameters** to normalize them before the compiler stores them.

### Using the appropriate exception types

| Case | Commonly used exception | Meaning |
| --- | --- | --- |
| Argument is required but receives `null` | `NullPointerException` via `Objects.requireNonNull(...)` | Signals a missing required reference |
| Value is present but violates constraints, e.g., end date before start date | `IllegalArgumentException` | Argument is invalid according to business rules |
| List contains a `null` element and `List.copyOf(...)` is used | `NullPointerException` | `List.copyOf` does not accept `null` elements |
| Calling `add`/`remove` on the unmodifiable list supplied by `List.copyOf` | `UnsupportedOperationException` | Error on the **consumer** side trying to mutate the list after creation, not a constructor error |
| I/O or service failure while computing data outside the record | Exception per that API | Does not imply the compiler has an automatic rollback mechanism |

**Invalid input does not require always using the exact same exception type.** Pick a consistent convention for your API with helpful messages, and distinguish caller input errors from system failures. If an API needs to report user errors structurally rather than throwing exceptions, use a **factory/service** returning a validation result; the canonical constructor should still block any construction path that violates invariants.

## 3. Complete example: catching errors, copying data, and preserving state

Create the file **`RecordInvariantDemo.java`**:

```java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class RecordInvariantDemo {
    public record Stay(
            String bookingId,
            LocalDate checkIn,
            LocalDate checkOut,
            List<String> guestNames) {

        // Compact canonical constructor:
        // validates/normalizes before components are assigned.
        public Stay {
            bookingId = Objects.requireNonNull(bookingId, "bookingId").strip();
            if (bookingId.isEmpty()) {
                throw new IllegalArgumentException("bookingId is empty");
            }

            Objects.requireNonNull(checkIn, "checkIn");
            Objects.requireNonNull(checkOut, "checkOut");
            if (!checkOut.isAfter(checkIn)) {
                throw new IllegalArgumentException("checkOut must be after checkIn");
            }

            // Take snapshot copy of input list; List.copyOf rejects null.
            guestNames = List.copyOf(
                    Objects.requireNonNull(guestNames, "guestNames"));
            if (guestNames.isEmpty()) {
                throw new IllegalArgumentException("must have guests");
            }
            for (String name : guestNames) {
                if (name.isBlank()) {
                    throw new IllegalArgumentException("guest name is blank");
                }
            }
        }

        // Update data via a new object, still going through validation.
        public Stay withGuestNames(List<String> replacement) {
            return new Stay(bookingId, checkIn, checkOut, replacement);
        }
    }

    public static void main(String[] args) {
        List<String> submitted = new ArrayList<>(List.of("An", "Binh"));
        Stay original = new Stay(
                "  BK-42  ",
                LocalDate.of(2026, 11, 10),
                LocalDate.of(2026, 11, 12),
                submitted);
        submitted.add("Chi");

        System.out.println(original.bookingId());
        System.out.println(original.guestNames());

        try {
            original.guestNames().add("Dung");
        } catch (UnsupportedOperationException e) {
            System.out.println("Cannot modify the record's list");
        }

        Stay updated = original.withGuestNames(List.of("An", "Chi"));
        System.out.println(original.guestNames());
        System.out.println(updated.guestNames());

        try {
            new Stay(
                    "BK-43",
                    LocalDate.of(2026, 11, 15),
                    LocalDate.of(2026, 11, 15),
                    List.of("An"));
        } catch (IllegalArgumentException e) {
            System.out.println("Rejected: " + e.getMessage());
        }

        try {
            new Stay(
                    null,
                    LocalDate.of(2026, 11, 15),
                    LocalDate.of(2026, 11, 16),
                    List.of("An"));
        } catch (NullPointerException e) {
            System.out.println("Missing data: " + e.getMessage());
        }

        try {
            new Stay(
                    "BK-44",
                    LocalDate.of(2026, 11, 15),
                    LocalDate.of(2026, 11, 16),
                    Arrays.asList("An", null));
        } catch (NullPointerException e) {
            System.out.println("List contains null element");
        }
    }
}
```

Compile and run with JDK 16 or higher:

```bash
javac --release 16 -encoding UTF-8 RecordInvariantDemo.java
java RecordInvariantDemo
```

This execution syntax **requires no preview flags**. `--release 16` ensures the code is checked against language and standard APIs compatible with Java 16 when using a sufficiently recent `javac`.

**Exact runtime output:**

```text
BK-42
[An, Binh]
Cannot modify the record's list
[An, Binh]
[An, Chi]
Rejected: checkOut must be after checkIn
Missing data: bookingId
List contains null element
```

### Output explanation

1. `"  BK-42  "` is stripped to `"BK-42"` **in the constructor parameter** before the compiler assigns it to the field. After successful creation, `bookingId()` returns `BK-42`.
2. `guestNames = List.copyOf(...)` protects the internal list. After calling the constructor, adding `"Chi"` to the caller's `submitted` list **does not affect** the record's list; it remains `[An, Binh]`.
3. `original.guestNames().add("Dung")` throws `UnsupportedOperationException` because the returned list does not support structural modification. The `original` object remains valid and unchanged.
4. `withGuestNames(...)` constructs a new `Stay` via the canonical constructor. `original` retains `[An, Binh]`, while `updated` has `[An, Chi]`. Invariants are **re-validated** for the new state.
5. Check-out date equal to check-in date makes `!checkOut.isAfter(checkIn)` evaluate to `true`, so `IllegalArgumentException` is thrown and that `new Stay(...)` call **does not return a new record**.
6. A `null` `bookingId` is rejected by `Objects.requireNonNull(..., "bookingId")` with a `NullPointerException`; the message part is `bookingId`.
7. A list containing a `null` element is rejected by `List.copyOf`. The example uses `Arrays.asList("An", null)` to construct that input, because `List.of` itself also forbids `null`.

## 4. When a constructor throws an exception, is a "half-built" object created?

With the call:

```java
Stay bad = new Stay(
        "BK-99",
        LocalDate.of(2026, 12, 5),
        LocalDate.of(2026, 12, 2),
        List.of("An"));
```

The constructor invocation throws `IllegalArgumentException`. When uncaught, the assignment to `bad` **does not complete**, and control stops or propagates to an exception handler. No *successfully constructed* `Stay` with an invalid date range is returned from the `new` expression.

If you want to handle it at the call site, use `try/catch` with meaningful action:

```java
// Illustrative: snippet placed inside a method.
try {
    Stay stay = new Stay(
            "BK-99",
            LocalDate.of(2026, 12, 5),
            LocalDate.of(2026, 12, 2),
            List.of("An"));
    System.out.println(stay.bookingId());
} catch (IllegalArgumentException ex) {
    System.out.println("Invalid booking data: " + ex.getMessage());
}
```

The branch printing `stay.bookingId()` will not execute when the constructor throws. **Do not catch exceptions inside the constructor and proceed as if the data were valid** unless the cause is genuinely fixed; doing so can let invalid state slip through.

**Distinction from transaction rollback:** a constructor exception **does not automatically undo** side effects that already occurred externally or while computing arguments, such as writing a file, sending a request, deducting funds, or mutating an external list. Therefore, keep record validation/normalization **low in side effects**, avoid network calls or database updates inside constructors, and manage transactions in services when multiple business steps exist.

Do not let a reference to the object under construction **escape externally** before the constructor completes, such as via callbacks or registering into a registry inside the constructor. Doing so defeats the guarantee that a record is observable only after its invariants are established.

## 5. Immutability: `final` does not mean deep immutability

Records automatically generate a `private final` field for each component. For example:

```java
record Team(List<String> members) {}
```

The `members` field **cannot point to a different list after construction**, yet if it points to a shared `ArrayList`, outsiders can still add or remove elements:

```java
// Illustrative design flaw: record keeps the raw input reference.
List<String> external = new ArrayList<>(List.of("An"));
Team team = new Team(external);
external.add("Binh");
System.out.println(team.members());  // [An, Binh]
```

There are **two kinds of immutability** to separate here:

- **Shallow immutability:** the reference in the component field is `final` and cannot be reassigned.
- **Deep immutability:** all state observable through the component, including elements inside data structures, cannot be mutated from outside.

Records **guarantee only the first via `final` component fields**. The second depends on the component types and defensive measures.

### 5.1. Defensive copying on input

Common pattern with `List<String>`:

```java
public record SafeTeam(List<String> members) {
    public SafeTeam {
        members = List.copyOf(
                java.util.Objects.requireNonNull(members, "members"));
    }
}
```

`List.copyOf` returns a list whose elements **cannot be added, removed, or replaced**. Even if the caller holds the original `ArrayList`, modifying it will not change the record's list. `List.copyOf` may reuse an existing list if it is already unmodifiable; the contract should rely on **unmodifiability**, not on the object identity of the returned list.

With `List<String>`, `String` itself is immutable, so this combination works well to keep list contents stable. With `List<MutablePerson>`, however, copying the list **does not deep-copy the `MutablePerson` instances**. If elements have setters, anyone holding a reference to an element can still mutate its properties; when deep immutability is needed, prefer immutable element types or appropriate copies for each element.

**Note on `null`:** `List.copyOf` forbids a `null` input list and forbids `null` elements. If the domain permits missing values, design a different model instead of assuming `null` is accepted.

### 5.2. Be extra careful with arrays and mutable `Date`

Copying only in the constructor is **not enough** if the accessor returns a reference to a mutable array. Correct example for protecting internal bytes:

```java
public record BytePayload(byte[] data) {
    public BytePayload {
        data = java.util.Objects.requireNonNull(data, "data").clone();
    }

    @Override
    public byte[] data() {
        return data.clone();
    }
}
```

This pattern creates a copy **when receiving** and **when returning** the array, protecting the record's internal byte state. **However**, compiler-generated `equals/hashCode` for an array-typed component do not compare array contents element by element; they follow array object identity semantics. If *content-based* comparison is required, define `equals`/`hashCode` consistently yourself (e.g., using `Arrays.equals` and `Arrays.hashCode`), or pick a component type with appropriate value semantics. Do not confuse "copied the array" with "already got the required value equality."

For time types like `LocalDate` in the main example, values are modeled as immutable so no defensive copy is needed. By contrast, `java.util.Date` has mutable state and requires copying or migrating to modern time types such as `LocalDate`/`Instant` per business rules.

### 5.3. No setters or mutating the record's own components

Records do not auto-generate setters for components. Component fields are `final`, so you cannot assign `stay.guestNames = ...` or `this.guestNames = ...` after construction.

When an "update" is needed, you normally **create a new object**:

```java
// Illustrative snippet placed in a method having variable original of type Stay.
Stay updated = original.withGuestNames(List.of("An", "Chi"));
```

Do not turn a record into a holder of hidden mutable state merely to simulate setters. If you genuinely need an entity with a continuously mutating lifecycle, an ordinary class with dedicated state management may be more appropriate.

## 6. Normal explicit canonical constructor and additional constructors

### 6.1. Normal form manually assigning component fields

You can write the canonical constructor with the full parameter list (this is a **standalone file `Range.java`**, replacing a compact constructor for the same record):

```java
public record Range(int min, int max) {
    public Range(int min, int max) {
        if (min > max) {
            throw new IllegalArgumentException("min must be <= max");
        }
        this.min = min;
        this.max = max;
    }
}
```

**Difference from a compact constructor:** the normal form allows and requires you to ensure component fields are properly assigned yourself; there is no automatic assignment step as in a compact constructor. You cannot write **both** a full canonical constructor and a compact canonical constructor for the same record.

### 6.2. Additional constructors must go through the canonical constructor

Suppose we want to allow constructing `Stay` with a default guest list. You can **add inside the `Stay` definition in the main example**:

```java
public Stay(String bookingId, LocalDate checkIn, LocalDate checkOut) {
    this(bookingId, checkIn, checkOut, List.of("Guest"));
}
```

This is merely an **illustrative constructor snippet to add to record `Stay`**, not a standalone program. It **delegates to the four-parameter canonical constructor**, so all data still passes through date, ID, and guest-list validation. In modern Java, a non-canonical record constructor must call another constructor of the same record via `this(...)` to ensure a valid construction path.

Do not create construction paths that "bypass validation." When factories are needed, factories should build records via invariant-enforcing constructors.

## 7. Exceptions, normalization, and the record contract

### 7.1. Normalize before storing, consistent with value equality

A compact constructor can normalize parameters:

```java
public record EmailAddress(String value) {
    public EmailAddress {
        value = java.util.Objects.requireNonNull(value, "value").strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("email is empty");
        }
    }
}
```

Here only leading/trailing whitespace is normalized, **without validating email syntax**; if the domain requires valid email addresses, define explicit rules rather than treating `strip()` as sufficient.

Two `EmailAddress` instances created from `" x@y.example "` and `"x@y.example"` have the same component value after normalization, so generated `equals` returns `true`. Decide on normalization at construction time so internal state does not mutate later and `hashCode` remains stable.

### 7.2. Custom accessors can break the design contract

You can write custom accessors for a record, but preserve the component's meaning and avoid returning raw mutable references. A well-behaved record typically allows "copying from its accessors and reconstructing" to produce an equivalent object:

```java
// Illustrative: accessor values preserve normalized components.
Stay copy = new Stay(
        original.bookingId(),
        original.checkIn(),
        original.checkOut(),
        original.guestNames());
System.out.println(original.equals(copy)); // true
```

In the main example, this holds because components are normalized deterministically, `LocalDate`/`String` are immutable, and `List<String>` has content-based equality semantics. Writing custom accessors that return values unrelated to the components or mutate internal state makes the record unpredictable to use.

### 7.3. Consequences when used as keys in `HashMap` or `HashSet`

Auto-generated `equals`/`hashCode` depend on the components. If a component holds a mutable object that is mutated after the record is inserted into a `HashMap` as a key, hash/equality values can shift and lookups can fail mysteriously. Hence, **defensive copying and immutable component types** are especially important when a record represents keys or cached values.

## 8. Common mistakes and how to handle them

| Mistake or misconception | Consequence | Resolution |
| --- | --- | --- |
| "`record` automatically validates business constraints" | Invalid date ranges, empty strings, invalid lists can be created | Validate in the canonical/compact constructor |
| "When throwing, a valid record is still assigned to the variable" | The `new` expression aborts; no constructed object is returned | Catch or propagate the exception appropriately; do not use a result when construction fails |
| "Catching all exceptions and continuing the constructor is safe" | Invariants are bypassed or invalid data is hidden | Fix data to be valid or let the exception propagate |
| "`final List` means every element is immutable" | Outsiders can still mutate the collection/element objects | Use `List.copyOf`, immutable elements, or deep defensive copying |
| "Compact constructors must assign `this.component`" | Compile-time error | Normalize **parameters** and let the compiler assign fields |
| "Copying an input list is enough for all component types" | Mutable arrays/objects can still leak through accessors | Control both input and output; choose appropriate types |
| "`List.copyOf` accepts null" | Throws `NullPointerException` | Define an explicit null policy before copying |
| "Other constructors can bypass canonical" | Violates record rules and invariant design | Delegate via `this(...)` to a valid construction path |
| "Records with `final` automatically undo all side effects if constructor fails" | Database, files, external services may already be altered | Avoid side effects in constructors; manage transactions in services |
| "Records always fit mutable entities" | No setters or arbitrary instance fields like ordinary classes | Use records for component-based data; use classes when mutable lifecycles are needed |

**Checklist when designing a new record:**

1. Write down every **invariant**: null conditions, value ranges, cross-component relationships, collection rules.
2. Put validation in the **canonical constructor** (compact if only validation/normalization is needed).
3. Choose meaningful exceptions with clear messages that do not leak sensitive data.
4. Normalize **parameters** before storing; never write `this.component` in a compact constructor.
5. Inspect mutable components: defensive copies on input, on accessors if needed, and element immutability.
6. Ensure additional constructors and factories do not bypass rules.
7. Test **both valid and invalid inputs** (null, empty, cross-field constraints, mutable lists, null elements), plus verifying that constructed objects do not change after external mutations.
8. To update, build a **new record** preserving validation; avoid hidden mutation that alters `equals/hashCode`.
9. Avoid side effects in constructors and handle transactions at the appropriate business layer.

## 9. Authoritative documentation still applicable

- [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395): records standardized in Java 16, compact/canonical constructors, and immutability.
- [Java Language Specification — Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10.4): language rules for constructors, component assignment, and valid scopes.
- [Dev.java — Using Records to Model Immutable Data](https://dev.java/learn/using-record-to-model-immutable-data/): validation, defensive copying, compact constructors.
- [Java SE API — List.copyOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): unmodifiable lists and `null` handling.

**Takeaway:** *Records only have `final` component fields; invariants and observable immutability must be designed and protected.* Constructors validate/normalize; invalid input throws exceptions; mutable data gets defensively copied; intentional updates construct a new record through the same validation mechanism.