# Validating Input Data When Constructing a Record

## Objectives

A `record` describes data through **record components**; the corresponding fields are `private final`, yet **Java does not automatically validate business rules** just because you declare a `record`. For example, `record Quantity(int value) {}` still allows `new Quantity(-3)` unless you write validation rules yourself.

After this lesson, you will be able to:

- Identify the **invariants** that every valid `record` instance must maintain.
- Perform checks for `null`, empty strings, numeric bounds, relationships between components, and collection elements **directly inside the canonical constructor**.
- Use a **compact canonical constructor** to validate and normalize parameters without manually assigning component fields.
- Know when to use a **normal canonical constructor**, how to keep additional constructors from bypassing validation, and how to handle errors meaningfully.
- Guard against data that is valid at construction time but later mutated via a mutable reference, using **defensive copying**.
- Compile and run a Java 17+ program testing both valid and invalid inputs.

**Version scope:** Records were introduced as a **preview feature in Java 14**, but became a **standard feature in Java 16** ([JEP 395](https://openjdk.org/jeps/395)). The content below uses syntax and behavior **currently supported in modern Java**, with examples compiled using `--release 17`. Do not use old preview syntax or `--enable-preview`.

## 1. Why validate at construction time?

Suppose we model a line item:

~~~java
// Illustrative code (not a standalone program).
record Item(String code, int quantity) {}
~~~

All of the following statements are valid with the declaration above:

~~~java
Item a = new Item(null, 3);
Item b = new Item("   ", 2);
Item c = new Item("ABC", -5);
~~~

Java generates a canonical constructor accepting `String code` and `int quantity`, then stores them in the component fields. The compiler knows the **type** of each parameter, but does not know business domain rules such as "the code must not be blank" or "quantity must be positive."

**Record invariants** are the conditions that must hold true for **every successfully constructed object**. For example:

- `code != null` and `!code.isBlank()` after the normalization step.
- `quantity > 0`.
- `unitPrice != null` and `unitPrice.signum() >= 0` if a zero price is permitted.
- `startDate.isBefore(endDate)` for a date range of positive length.
- A component list has no `null`/blank elements and cannot be mutated from outside if the API intends immutable data.

Putting validation in the canonical constructor protects the primary construction path `new RecordName(...)`, while ensuring any additional constructors must pass through the same logic if they delegate properly. On violation, throw an exception: no object is successfully created in an invalid state.

## 2. Using a compact canonical constructor for validation

### 2.1. Basic syntax

~~~java
record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
    }
}
~~~

This **illustrative snippet** can be placed at file level (without `public` before `record`) or inside a valid type declaration scope. With `new Quantity(3)`, the check passes and the object holds `3`. With `new Quantity(0)`, the constructor throws `IllegalArgumentException`.

A **compact canonical constructor** takes the form `public Quantity { ... }`; the parameter names and parameter list are **inferred from the record header**. After the body completes normally, the compiler **automatically assigns** these parameters to the component fields in their declared order.

Do not write:

~~~java
// INVALID in a compact constructor:
record WrongQuantity(int value) {
    WrongQuantity {
        // this.value = value; // Compile-time error if uncommented.
    }
}
~~~

In a compact constructor, **you must not manually assign `this.value`**, nor use `return` to exit the constructor. You can read, check, and **reassign the `value` parameter** before the final implicit assignment step.

> **Distinction:** `value` inside a compact constructor body is the **parameter**; `this.value` is the **record field**. While the body is executing, the component fields have not yet been assigned by the implicit initialization step. Validate the parameters and use only them to determine the values to store.

### 2.2. Normalizing and validating together

~~~java
import java.util.Locale;
import java.util.Objects;

// Illustrative snippet; imports must be at the top of the file if used verbatim.
record ProductCode(String value) {
    public ProductCode {
        value = Objects.requireNonNull(value, "value")
                .strip().toUpperCase(Locale.ROOT);
        if (value.isBlank()) {
            throw new IllegalArgumentException("Product code is empty");
        }
    }
}
~~~

The order is very important:

1. `Objects.requireNonNull(value, "value")` rejects a `null` reference before calling methods on the string.
2. `strip()` removes leading/trailing whitespace according to Java's Unicode whitespace rules.
3. `toUpperCase(Locale.ROOT)` produces an uppercase code independent of the machine's default locale (use only if the business domain defines codes as case-insensitive).
4. `isBlank()` validates **the value after normalization**.
5. When the constructor completes, the compiler stores the **reassigned `value` parameter**, not the original string.

**Automatic normalization is not always appropriate.** For passwords, case-sensitive identifiers, or strings where whitespace is meaningful, arbitrarily calling `strip()` or changing case can corrupt data. Document the policy for each component before deciding on a normalization step.

### 2.3. Normal canonical constructor when explicit assignment is needed

Java also allows writing the full constructor with the exact component list:

~~~java
record Range(int start, int end) {
    public Range(int start, int end) {
        if (start > end) {
            throw new IllegalArgumentException("start must be <= end");
        }
        this.start = start;
        this.end = end;
    }
}
~~~

This is a **normal canonical constructor**: you must initialize **all component fields** yourself; assigning only some and forgetting others causes a compile-time error.

Both options are valid in modern Java:

| Form | Characteristics | Typically chosen when |
|---|---|---|
| `public Range { ... }` | Receives implicit parameters; only validation/normalization logic needed; compiler auto-assigns fields | Most records that need data validation |
| `public Range(int start, int end) { ... }` | Writes full parameters; must manually assign `this.start`, `this.end` | Explicit initialization logic needs to be shown |

**Do not declare both a compact and a normal canonical constructor in the same record.** They both represent the canonical constructor for those components.

## 3. Categories of conditions to validate

| Condition category | Example | Appropriate check |
|---|---|---|
| Required reference must not be `null` | `code`, `unitPrice`, `tags` | `Objects.requireNonNull(x, "name")` |
| String must not be empty after normalization | Customer code | `x = x.strip(); if (x.isBlank()) throw ...` |
| Valid numeric domain | `quantity > 0`, `amount >= 0` | Explicit comparison against bounds; message names the parameter |
| Cross-component condition | `start < end`, `min <= max` | Check after each required component has been checked for `null` |
| List has no invalid elements | Each tag is non-`null` and non-blank | Iterate through elements and report errors; then create a defensive copy |
| Discrete set of values | `status` among valid states | Consider an `enum` instead of free-form strings; if receiving external strings, parse/validate explicitly |
| Floating-point finite condition | Coordinates or measurements must not be `NaN`/infinite | `Double.isFinite(x)` before threshold comparisons |

**Choosing the appropriate exception type:**

- `NullPointerException` via `Objects.requireNonNull` is the standard Java choice when a required reference is `null`.
- `IllegalArgumentException` is usually appropriate when a parameter is non-`null` but **outside the valid value domain** (negative number, blank string, invalid date order, etc.).
- You may adopt your API's own convention; be **consistent** and keep messages clear enough for callers to fix the data. Avoid placing sensitive data such as passwords or tokens into error messages.

**Watch boundaries:** A business rule stating "price cannot be negative" does not mean "price is always greater than 0"; the system might have free items. Choose `< 0` or `<= 0` according to the actual contract rather than copying examples verbatim.

## 4. Validating multiple related components

A record may have individually valid fields whose **combination is invalid**. For example, a booking period requires the end date to be after the start date:

~~~java
import java.time.LocalDate;
import java.util.Objects;

// Illustrative snippet; not yet a standalone program.
record BookingPeriod(LocalDate start, LocalDate end) {
    public BookingPeriod {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");
        if (!end.isAfter(start)) {
            throw new IllegalArgumentException(
                    "end must be after start");
        }
    }
}
~~~

This is a **cross-component** invariant. It cannot be guaranteed merely by adding separate `start != null` and `end != null` checks.

When adding multiple conditions, pick a sensible check order:

1. Check `null`/type/format on each component to avoid accidental errors.
2. Normalize if allowed by the specification, before checking conditions on the normalized form.
3. Validate local value domains: e.g., positive quantity.
4. Validate relationships between components: start/end dates, min/max values.
5. Take defensive copies of mutable data retained inside the record.

In systems that require *always throwing error A before error B*, this order becomes part of the API contract and should have corresponding tests. For simple validation, prioritize clear error messages and consistency.

## 5. Validating mutable reference data: defensive copying

### 5.1. `final` does not mean "deeply immutable"

Record fields are `final`, yet the object referenced by a field can still change:

~~~java
// Snippet illustrating an unsafe pattern when the caller retains a mutable List.
record Tags(List<String> values) {}
~~~

If you pass an `ArrayList` to `new Tags(list)` and later call `list.add(...)`, the contents of `Tags.values()` change too because **both references point to the same list**. If callers are allowed to invoke `tags.values().add(...)`, the object can also be mutated through its accessor.

How to protect a list containing **immutable** elements like `String`:

~~~java
import java.util.List;
import java.util.Objects;

// Illustrative code.
record Tags(List<String> values) {
    public Tags {
        Objects.requireNonNull(values, "values");
        for (String value : values) {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException(
                        "values must not contain null or blank strings");
            }
        }
        values = List.copyOf(values);
    }
}
~~~

`List.copyOf(values)` stores an **unmodifiable snapshot via the List API** and detaches the data from the caller-owned `ArrayList`. If the input list contains `null`, `List.copyOf` also throws `NullPointerException`; the example checks earlier so the business error message is clearer.

**Note the limitation:** `List.copyOf` copies only the **list structure**, not cloning individual elements. If elements are `String` or another immutable type, this is a good choice. If elements are mutable objects, the caller can still mutate internal state of those elements; for deep immutability, design immutable child types or copy each element appropriately.

`Collections.unmodifiableList(original)` only creates an **unmodifiable view through that reference**; if the caller keeps `original` and edits it, the view can reflect the changes. Thus, a view cannot replace a defensive copy.

### 5.2. For arrays or other mutable objects

If a component is `int[]`, `Date`, or a mutable object:

- Consider **copying on input** to protect against changes made by callers holding the reference.
- You may need to **copy on return from the accessor** so internal mutable references are not exposed.
- With an array component, the record's default generated `equals`/`hashCode` uses the array's `equals`/`hashCode` rules (identity-based), **not comparing element contents automatically**. Do not assume a record holding an array behaves like a "deeply immutable value."

If a piece of data is modeled as a record for **value semantics**, prefer immutable types (`String`, `BigDecimal`, `LocalDate`, another invariant-protected record) or copied collections with immutable elements.

## 6. Additional constructors must not bypass validation

A record may have constructors with fewer parameters to supply **valid default values**, but they must delegate to the canonical constructor:

~~~java
import java.math.BigDecimal;
import java.util.List;

// Illustrative code.
record OrderLine(String sku, int quantity, BigDecimal price, List<String> labels) {
    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("invalid sku");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (price == null || price.signum() < 0) {
            throw new IllegalArgumentException("invalid price");
        }
        labels = List.copyOf(labels);
    }

    public OrderLine(String sku, int quantity, BigDecimal price) {
        this(sku, quantity, price, List.of());
    }
}
~~~

In the example, `new OrderLine("SKU", 0, BigDecimal.ONE)` still throws an exception because the three-parameter constructor calls the four-parameter constructor containing the validation. An additional constructor **must not create a side path to construct a record violating invariants**.

**In Java 17**, additional record constructors use `this(...)` to forward to the canonical constructor per constructor chaining rules. Do not attempt to write logic that assigns component fields directly to avoid calling the primary constructor.

Static factories like `OrderLine.of(...)` can also help parse/normalize data coming from an API; however, a factory **does not replace canonical constructor validation** if external code can still call `new OrderLine(...)` directly. A consistent design has the factory produce values while the canonical constructor still enforces the object's minimum invariants.

## 7. Complete Java 17+ program: validation, normalization, and mutation protection

Create the file **`RecordInputValidationDemo.java`**:

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class RecordInputValidationDemo {
    record Item(String code, int quantity, BigDecimal unitPrice, List<String> tags) {
        public Item {
            code = Objects.requireNonNull(code, "code")
                    .strip().toUpperCase(Locale.ROOT);
            if (code.isBlank()) {
                throw new IllegalArgumentException("code is blank");
            }
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (unitPrice.signum() < 0) {
                throw new IllegalArgumentException("unitPrice must not be negative");
            }
            Objects.requireNonNull(tags, "tags");
            for (String tag : tags) {
                if (tag == null || tag.isBlank()) {
                    throw new IllegalArgumentException("tags contains a blank element");
                }
            }
            tags = List.copyOf(tags);
        }

        public Item(String code, int quantity, BigDecimal unitPrice) {
            this(code, quantity, unitPrice, List.of());
        }

        public BigDecimal amount() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    public static void main(String[] args) {
        List<String> editable = new ArrayList<>(List.of("fragile"));
        Item ok = new Item(" ab-01 ", 2, new BigDecimal("12.50"), editable);
        System.out.println("code=" + ok.code());
        System.out.println("amount=" + ok.amount().toPlainString());

        editable.add("late");
        System.out.println("tags=" + ok.tags());
        try {
            ok.tags().add("extra");
        } catch (UnsupportedOperationException e) {
            System.out.println("readonly=true");
        }
        try {
            new Item("  ", 1, BigDecimal.ONE);
        } catch (IllegalArgumentException e) {
            System.out.println("invalidCode=" + e.getMessage());
        }
        try {
            new Item("X", 0, BigDecimal.ONE);
        } catch (IllegalArgumentException e) {
            System.out.println("invalidQuantity=" + e.getMessage());
        }
        try {
            new Item("X", 1, BigDecimal.valueOf(-2));
        } catch (IllegalArgumentException e) {
            System.out.println("invalidPrice=" + e.getMessage());
        }
        try {
            new Item("X", 1, BigDecimal.ONE, Arrays.asList("ok", null));
        } catch (IllegalArgumentException e) {
            System.out.println("invalidTag=" + e.getMessage());
        }
        try {
            new Item(null, 1, BigDecimal.ONE);
        } catch (NullPointerException e) {
            System.out.println("nullCode=" + e.getMessage());
        }
        System.out.println("overload=" + new Item("X", 1, BigDecimal.ONE).tags());
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 RecordInputValidationDemo.java
java RecordInputValidationDemo
~~~

**Verified output when compiled and run:**

~~~text
code=AB-01
amount=25.00
tags=[fragile]
readonly=true
invalidCode=code is blank
invalidQuantity=quantity must be positive
invalidPrice=unitPrice must not be negative
invalidTag=tags contains a blank element
nullCode=code
overload=[]
~~~

**Explanation:**

1. `" ab-01 "` becomes `"AB-01"` because the compact constructor reassigns the `code` parameter before the compiler stores the field.
2. `quantity = 2` and `unitPrice = 12.50` are valid; `BigDecimal` multiplies to `25.00`, using `toPlainString()` to print the exact value.
3. `editable.add("late")` modifies the original list, **not** `ok.tags()`; the record stored a copy.
4. `ok.tags().add("extra")` throws `UnsupportedOperationException` because the list stored in the record is unmodifiable.
5. An empty code, zero quantity, negative price, and `null` tag are rejected by the explicit conditions in the compact constructor.
6. `code == null` is rejected by `Objects.requireNonNull`; the message `"code"` is printed inside `catch (NullPointerException e)`.
7. The three-parameter constructor goes through the canonical constructor, so it defaults to `List.of()` while retaining all validation.

**Post-construction invariant guarantee:** every successfully created `Item` has a non-null, non-blank `code`, `quantity > 0`, `unitPrice >= 0`, and a tag list with no nulls/blanks that cannot be altered via the original list or accessor. In this example the `String` elements are immutable, so no mutable-element issue arises.

## 8. Testing critical paths

Do not test only one valid input. Also test **boundary values**, invalid data, and cases that could break invariants after the constructor returns.

| Category | Test input | Expected result |
|---|---|---|
| Valid | `code="A"`, `quantity=1`, `unitPrice=BigDecimal.ZERO` | Constructed successfully if price 0 is valid per policy |
| Missing code | `code=null` | Explicitly rejected (e.g., NPE with component name) |
| Whitespace-only code | `code="   "` | Rejected after normalization |
| Quantity boundary | `quantity=0`, `quantity=-1` | `IllegalArgumentException` |
| Price boundary | `unitPrice=-0.01`, `unitPrice=0` | Negative rejected, 0 accepted per example |
| Invalid relationship | `start=end` when `start<end` is required | Rejected |
| List with `null` | `tags=["ok", null]` | Rejected with specific reason |
| Mutable list | Mutate original `ArrayList` after creating record | Component is not mutated |
| Mutate via accessor | Call `record.tags().add(...)` | Modification of copied list blocked |
| Additional constructor | Use overload with `quantity=0` | Canonical validation still runs |

**Good test design:** check both the **exception type** and the **normalized stored values**; if defensive copying is used, test both directions: mutating the **original input** and mutating the **object returned by the accessor**. With JUnit, you can use `assertThrows(...)`, though the program in section 7 requires no testing libraries outside the JDK.

If a record contains `double`/`float` numbers with a finiteness invariant, also test `Double.NaN`, `Double.POSITIVE_INFINITY`, and `Double.NEGATIVE_INFINITY`. For instance, the condition `x < 0` **does not catch NaN**, because comparing with NaN returns `false`; use `Double.isFinite(x)` when both NaN and infinity must be excluded.

## 9. Common mistakes

### Mistake 1: Believing `record` automatically validates business rules

~~~java
// Only defines the data type, does not check quantity.
record SimpleItem(int quantity) {}
~~~

`new SimpleItem(-2)` still succeeds. You need to declare a canonical/compact constructor with the domain rules.

### Mistake 2: Directly assigning component fields in a compact constructor

Writing `this.code = code;` inside the `public Item { ... }` body causes a **compile-time error**. Parameters can be reassigned like `code = code.strip();`; the compiler performs the field-storing step after the body.

### Mistake 3: Calling a method on `null` before checking

`code.strip()` when `code == null` throws an NPE that is harder to trace without a message. Use `Objects.requireNonNull(code, "code")` or validate the parameter before normalizing.

### Mistake 4: Wrong boundary check or wrong order

If `quantity > 0` is required, the rejection condition is `quantity <= 0`. If a date range requires **at least one day**, `end.isAfter(start)` differs from `!end.isBefore(start)` (which allows equal dates). Boundaries must reflect the domain specification.

### Mistake 5: Using only `Collections.unmodifiableList(original)`

The view can still change when the caller edits `original`. Use `List.copyOf(original)` to store a snapshot when the inner elements are immutable; if elements are mutable, a deep-copy strategy or different data type is needed.

### Mistake 6: Validating only in a factory, controller, or annotation

If invariants must always hold for every object created via a public canonical constructor, validation in a factory or controller is **not enough**, because other code can call `new` directly.

Annotations such as `@NotNull` or `@NotBlank` in Jakarta Bean Validation **do not trigger automatically just from calling `new SomeRecord(...)`**; a validator/framework mechanism must actually execute them. You can use Bean Validation at the HTTP/API boundary as an extra layer, while fundamental invariants should still be enforced in the constructor when guaranteed across all record construction paths.

### Mistake 7: Normalization that loses information or changes the contract

Do not `toUpperCase` passwords, do not strip whitespace from strings where whitespace is meaningful data, and do not remove invalid elements to "turn bad data into valid data" when the system ought to return an error. Normalization should be specified, consistent, and **idempotent** whenever possible: passing a normalized value through the constructor again yields an equivalent meaning.

### Mistake 8: Confusing reference immutability with object immutability

`private final List<T>` does not prevent mutable elements from changing; `private final int[]` does not prevent array elements from being modified either. Validation at creation time remains effective over time only if internal data cannot be mutated through another path.

## 10. Process for designing validation for a new record

1. **Name the invariants:** what condition must each component satisfy, and what relationships must pairs/sets of components satisfy?
2. **Choose appropriate data types:** `int` for counts, `BigDecimal` for prices, `LocalDate` for dates, `enum` for closed states; reduce free-form data that is hard to verify.
3. **Define the null and boundary policy:** is `0` accepted? is an empty string meaningful? is a null list an error or replaced with an empty list?
4. **Decide on normalization:** strip whitespace, normalize case, or reduce precision? Should errors be reported or auto-corrected? Choose a clear policy.
5. **Place validation in the canonical/compact constructor** if invariants must hold for every successfully constructed object.
6. **Take snapshots** of mutable data after checking, considering whether deep copying and accessor protection are needed.
7. **Have secondary constructors delegate to the canonical constructor**; do not create side paths that bypass checks.
8. **Test the happy path, boundary, negative path, and mutation path.** Re-run whenever business rules change.

## 11. Self-practice

**Exercise 1.** Write `record Age(int value)` that only accepts ages from 0 to 120, inclusive at both ends.

*Hint/Answer:* In `public Age { ... }`, throw `IllegalArgumentException` if `value < 0 || value > 120`. Also test `-1`, `0`, `120`, `121`.

**Exercise 2.** For `record Period(LocalDate start, LocalDate end)`, what condition must be checked if `end` must be at least one day after `start`?

*Answer:* Check that both values are non-null, then reject when `!end.isAfter(start)`. If business rules allow equal dates, adjust the condition accordingly.

**Exercise 3.** A record receives `List<String> labels`; after construction, the caller modifies the original list. Is merely declaring the component as `List<String>` enough?

*Answer:* No. The component field is `final`, but the list remains mutable. Validate each element and store `List.copyOf(labels)` (assuming immutable `String` elements). Calling `Collections.unmodifiableList(labels)` alone creates a view and does not prevent changes through the original list.

**Exercise 4.** In `public ProductCode { value = value.strip(); }`, can the `value` parameter be modified, and is `this.value = value` needed?

*Answer:* The `value` parameter can be reassigned. You must not directly assign the component field in a compact constructor; the compiler does that after the body.

**Exercise 5.** If you add an overload `Item(String code, int quantity, BigDecimal price)`, how do you ensure the same validation runs as the four-parameter overload?

*Answer:* Call `this(code, quantity, price, List.of());`; every construction path will go through the validated canonical constructor.

## References

- [JEP 395 — Records](https://openjdk.org/jeps/395): records standardized in Java 16, value-carrier data purpose, and compact constructors.
- [Oracle Java 17 — Record Classes](https://docs.oracle.com/en/java/javase/17/language/records.html): normal/compact canonical constructors, data validation, field limits, and initialization rules.
- [Java Language Specification SE 17 — `8.10 Record Classes](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.10): record components/fields/constructors.
- [Java Language Specification SE 17 — `8.10.4 Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.10.4): exact rules for canonical and compact constructors.
- [Dev.java — Using Records to Model Immutable Data](https://dev.java/learn/using-record-to-model-immutable-data/): defensive copying, getters, and additional constructors.
- [Java SE 17 API — `List.copyOf`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): unmodifiable copy and null rules.
- [Java SE 17 API — `Objects.requireNonNull`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Objects.html#requireNonNull(T,java.lang.String)): required reference checks.

**Takeaway:** Records reduce boilerplate when defining data, whereas **validation is a design responsibility**. Enforce invariants directly in the canonical constructor, normalize deliberately, take defensive copies of mutable data, and test invalid cases so every successfully constructed object carries meaningful data.