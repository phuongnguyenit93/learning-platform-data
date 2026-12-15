# Combining Sealed Types with Patterns to Handle Data Domains

In Java 27, a data domain often contains **a well-defined set of meaningful variants**. For example, a payment outcome may be *paid*, *rejected*, or *pending*. If everything is represented by a single class with multiple nullable fields and a `status` string, developers must remember which combinations of fields are valid for each state. Combining **sealed types**, **records**, and **pattern matching** expresses the model directly through Java's type system.

The three components serve three distinct roles:

- **Sealed class/interface**: restricts which types may directly extend or implement a domain type.
- **Record**: represents a data variant using named components, along with a constructor and appropriate value methods.
- **Pattern matching**: identifies the actual variant and extracts its data for processing; when using `switch` over a closed sealed hierarchy, the compiler can verify **exhaustiveness**.

This is a way to implement **Data-Oriented Programming (DOP)** using stable Java features: sealed classes since Java 17, and record patterns and pattern matching for `switch` since Java 21. The examples in this lesson work with Java 27 and **do not require** enabling `--enable-preview`.

## 1. The Problem: Domain Models with Multiple States

Suppose a payment system must handle three outcomes:

| Variant | Specific Data | Action |
|---|---|---|
| Paid | Transaction ID and amount | Confirm and record the transaction |
| Rejected | Reason code and description | Display an appropriate error |
| Pending | Order ID | Continue tracking |

A less safe representation uses one class with fields `status`, `transactionId`, `reason`, `orderId` and leaves most fields nullable. That allows nonsensical combinations, such as `status = PAID` while `transactionId = null`. Processing code then has to inspect status strings, cast, or infer which fields are present.

With modern Java, we can encode these rules into the **data types**: an outcome is constructed as exactly one of the valid variants, each carrying only the data it needs.

## 2. Modeling Variants with a Sealed Interface and Records

Define a sealed interface and three records:

```java
sealed interface PaymentResult permits Paid, Rejected, Pending { }

record Paid(String transactionId, Money amount)
        implements PaymentResult { }

record Rejected(String code, String reason)
        implements PaymentResult { }

record Pending(String orderId)
        implements PaymentResult { }

record Money(String currency, long minorUnits) { }
```

The type relationships can be visualized as follows:

```mermaid
flowchart TD
    R["PaymentResult (sealed interface)"] --> P["Paid (record)"]
    R --> D["Rejected (record)"]
    R --> W["Pending (record)"]
    P -. "contains amount" .-> M["Money (record)"]
```

`PaymentResult` is the **contract supertype**. Because it is declared `sealed`, only the types listed in `permits` can directly `implements` it. `Paid`, `Rejected`, and `Pending` are records, so they are implicitly `final`: no subclass can extend these three records further.

Unlike a string-based `status` design, there is no way to create a `PaymentResult` representing an arbitrary fourth state unless that type is permitted in the hierarchy.

**Scope note:** Types permitted by a sealed type must satisfy Java's rules on sharing the same named module or, in the unnamed module, the same package. Types listed in `permits` must be **direct** subtypes, not arbitrary grandchildren. Placing the examples in one file and the same package satisfies these rules.

### Why Use an Interface Instead of a Sealed Class?

A sealed interface fits well when variants only need **a shared domain identity**, without inheriting shared fields or constructors. Each record can declare its own components and get generated `equals`, `hashCode`, `toString`, and accessors.

If variants genuinely need to share state or partial implementation, a `sealed abstract class` may fit better. However, a record **cannot `extends` an arbitrary class**: every record directly extends `java.lang.Record`, though it can implement interfaces. Therefore, the `sealed interface` + `record` pattern is particularly convenient for domain data.

## 3. Complete Example: Compile and Run with Java 27

The example below includes constructors that validate data to prevent invalid states, and uses a pattern `switch` to process variants. Save the entire code in `PaymentResultDemo.java`:

```java
import java.util.List;
import java.util.Objects;

public class PaymentResultDemo {
    public static void main(String[] args) {
        List<PaymentResult> results = List.of(
                new Paid("TX-100", new Money("VND", 150_000)),
                new Paid("TX-101", new Money("VND", 50_000)),
                new Rejected("LIMIT", "Limit exceeded"),
                new Pending("ORD-11")
        );

        for (PaymentResult result : results) {
            System.out.println(describe(result));
        }
    }

    static String describe(PaymentResult result) {
        Objects.requireNonNull(result, "result");

        return switch (result) {
            case Paid paid when paid.amount().minorUnits() >= 100_000 ->
                    "Large transaction: " + paid.transactionId();
            case Paid paid ->
                    "Paid: " + paid.transactionId();
            case Rejected rejected ->
                    "Rejected [" + rejected.code() + "]: "
                            + rejected.reason();
            case Pending pending ->
                    "Pending: " + pending.orderId();
        };
    }
}

sealed interface PaymentResult permits Paid, Rejected, Pending { }

record Money(String currency, long minorUnits) {
    Money {
        Objects.requireNonNull(currency, "currency");
        if (currency.isBlank()) {
            throw new IllegalArgumentException("Currency must not be blank");
        }
        if (minorUnits < 0) {
            throw new IllegalArgumentException("Amount must not be negative");
        }
    }
}

record Paid(String transactionId, Money amount)
        implements PaymentResult {
    Paid {
        Objects.requireNonNull(transactionId, "transactionId");
        Objects.requireNonNull(amount, "amount");
        if (transactionId.isBlank()) {
            throw new IllegalArgumentException("Transaction ID must not be blank");
        }
    }
}

record Rejected(String code, String reason)
        implements PaymentResult {
    Rejected {
        Objects.requireNonNull(code, "code");
        Objects.requireNonNull(reason, "reason");
        if (code.isBlank()) {
            throw new IllegalArgumentException("Error code must not be blank");
        }
    }
}

record Pending(String orderId)
        implements PaymentResult {
    Pending {
        Objects.requireNonNull(orderId, "orderId");
        if (orderId.isBlank()) {
            throw new IllegalArgumentException("Order ID must not be blank");
        }
    }
}
```

Execute in a JDK 27 environment:

```bash
javac --release 27 PaymentResultDemo.java
java PaymentResultDemo
```

Expected output:

```text
Large transaction: TX-100
Paid: TX-101
Rejected [LIMIT]: Limit exceeded
Pending: ORD-11
```

This is a simplified example to illustrate **data domain handling**, not a complete payment workflow. `minorUnits` is the count of minor currency units per system convention, avoiding `double` for monetary amounts. In real applications, currencies and minor units must be modeled consistently with currency rules.

## 4. Understanding How Pattern switch Works

In the `describe` method, variable `result` has static type `PaymentResult`, while at runtime it holds an instance of `Paid`, `Rejected`, or `Pending`.

```java
return switch (result) {
    case Paid paid when paid.amount().minorUnits() >= 100_000 ->
            "Large transaction: " + paid.transactionId();
    case Paid paid -> "Paid: " + paid.transactionId();
    case Rejected rejected -> "Rejected: " + rejected.reason();
    case Pending pending -> "Pending: " + pending.orderId();
};
```

Each branch has a clear role:

1. `case Paid paid when ...`: checks that the object is `Paid`, binds `paid`, and checks the additional amount condition.
2. `case Paid paid`: catches the remaining `Paid` cases regardless of the amount condition.
3. `case Rejected rejected`: extracts information from the `Rejected` variant.
4. `case Pending pending`: extracts the order ID from the `Pending` variant.

The `case Paid paid` pattern performs **type checking and variable binding** in a single expression. There is no need for `(Paid) result` or reading a `status` field and manually downcasting. Inside that branch, the compiler knows `paid` is a `Paid`, so `paid.transactionId()` and `paid.amount()` can be called in a type-safe manner.

Because `switch` is an **expression**, every branch must provide a value (or complete abruptly with an exception). The result type of the `switch` expression is determined from its branches; here all branches return `String`.

### A `when` Guard Does Not Replace a General Branch

A `when` guard allows selecting a branch only when both the pattern and the extra condition match. Since `case Paid paid when ...` does not cover every `Paid` value, we still need `case Paid paid` to handle the remaining cases.

Branch order matters. If you write:

```java
case Paid paid -> "Paid";
case Paid paid when paid.amount().minorUnits() >= 100_000 ->
        "Large transaction";
```

then the general `case Paid paid` branch covers all `Paid` values ahead of the guarded branch. The compiler detects that the later branch is **dominated** (shadowed by the preceding branch) and reports an error. Place specific guarded cases first, followed by broader cases.

## 5. Exhaustiveness: The Compiler Checks That Every Variant Is Handled

This is the standout benefit of combining sealed types and pattern matching.

In the payment example, `PaymentResult` permits only three direct subtypes, and all three are `record`s (`final`). The compiler knows which variants can exist and can verify that the `switch` expression is **exhaustive** with these branches:

```java
static String summarize(PaymentResult result) {
    return switch (result) {
        case Paid paid -> "Succeeded";
        case Rejected rejected -> "Failed";
        case Pending pending -> "Pending";
    };
}
```

There is no `default`, yet the expression is valid: the three types cover every non-null variant currently permitted by the sealed hierarchy. If the `Pending` branch is removed, the compiler reports that the `switch` expression does not cover all possible input values.

### Adding a New Variant: Compilation Errors Become Update Prompts

Suppose the system adds a refund state:

```java
sealed interface PaymentResult
        permits Paid, Rejected, Pending, Refunded { }

record Refunded(String originalTransactionId)
        implements PaymentResult { }
```

This is a **replacement** for the previous sealed type declaration, not an independent snippet added to the same file. When recompiling the application code, `switch` expressions that previously handled only `Paid`, `Rejected`, and `Pending` are no longer exhaustive. The compiler requires handling `Refunded` as well, such as:

```java
case Refunded refunded ->
        "Refunded for " + refunded.originalTransactionId();
```

This helps locate places that need updating when the data domain changes. The benefit is not eliminating all business bugs completely, but **moving missing-branch errors from runtime to compile time**.

### Why Should You Not Add `default` Mechanically?

The following example compiles:

```java
return switch (result) {
    case Paid paid -> "Succeeded";
    case Rejected rejected -> "Failed";
    default -> "Other status";
};
```

However, `default` catches both `Pending` and any variant added later. If the business requirement is to **handle each state individually**, a `default` branch can hide forgetting a new type. With a closed sealed hierarchy whose variants are explicit, it is usually better to declare every `case` explicitly instead of a generic `default`.

`default` still has its place, such as when several minor types genuinely share a fallback behavior. Choose based on the API contract rather than applying a rigid rule.

### Distinguish Compile Time from Runtime

Java checks exhaustiveness based on the types the compiler sees at compile time. In multi-module deployments or separately released libraries, changing sealed types without recompiling dependent code can cause binary compatibility issues; for example, a `switch` that was exhaustive at compile time may fail to match a new subtype at runtime and throw `MatchException`. Therefore, when changing a sealed hierarchy, **recompile and test all dependent modules**, rather than treating exhaustiveness checking as a substitute for version management.

## 6. Handling `null` Intentionally

With a pattern `switch`, **null does not automatically match `default`**. If the selector is `null` and there is no `case null` branch, the `switch` throws `NullPointerException`. Being exhaustive over sealed types does **not** mean the `switch` handles null automatically.

There are two common contracts.

### Approach A: `null` Is an Error at the Method Boundary

This is the approach chosen by the `PaymentResultDemo` example:

```java
static String describe(PaymentResult result) {
    Objects.requireNonNull(result, "result");
    return switch (result) {
        case Paid paid -> "Paid";
        case Rejected rejected -> "Rejected";
        case Pending pending -> "Pending";
    };
}
```

Checking at the boundary provides a clear error message. In the domain model, `null` is not a valid payment state, so there is no need to represent it as a normal outcome.

### Approach B: `null` Is an Agreed-Upon Input

If the API genuinely permits `null`, write an explicit branch:

```java
static String safeLabel(PaymentResult result) {
    return switch (result) {
        case null -> "No result yet";
        case Paid paid -> "Paid";
        case Rejected rejected -> "Rejected";
        case Pending pending -> "Pending";
    };
}
```

This differs from automatically treating `null` as `Pending`: the two cases have different business meanings. If "no result yet" is an independent domain state, consider creating a specific `NoResult` variant instead of using null as a signal.

## 7. Record Patterns: Extracting Data Without Multiple Accessor Calls

A **record pattern** lets you describe both the record structure and the components to extract. Given a `Paid`, you can extract `transactionId` and `amount`:

```java
static String transactionDetails(PaymentResult result) {
    if (result instanceof Paid(var transactionId, var amount)) {
        return transactionId + ": "
                + amount.minorUnits() + " " + amount.currency();
    }
    return "Not a paid transaction";
}
```

Here `Paid(var transactionId, var amount)` is a **record pattern**:

- `Paid(...)` requires the value to match the `Paid` record.
- `var transactionId` extracts the first component, inferred as `String`.
- `var amount` extracts the second component, inferred as `Money`.
- Pattern variables are only usable in scope where the compiler knows the match succeeded.

The `var` keyword in patterns does not turn Java into a dynamically typed language. Types are still inferred and statically checked by the compiler.

### Nested Record Patterns

Record patterns can also be nested to extract individual fields of `Money`:

```java
static String paidDetails(PaymentResult result) {
    if (result instanceof Paid(
            var transactionId,
            Money(var currency, var minorUnits))) {
        return transactionId + " = " + minorUnits + " " + currency;
    }
    return "Not a Paid transaction with matching Money data";
}
```

The `Money(var currency, var minorUnits)` pattern further extracts the two components of the `Money` record. There is no need to check types with `instanceof`, cast, and call accessors manually across multiple levels.

A record pattern is **not the same as** a constructor call; it is syntax for *testing and deconstructing* a value. Record patterns apply only to records (including nested records), not to arbitrary ordinary classes.

In this example, `Paid`'s constructor already rejects `amount == null`, maintaining domain invariants. Still, when writing nested patterns where unvalidated data might arrive, remember that a nested pattern can **fail to match** if the inner structure does not match; do not assume every nested pattern covers an entire type.

### When to Use a Record Pattern vs. a Type Pattern?

| Situation | Readable Choice |
|---|---|
| Only need to identify the variant and call one or two accessors | `case Paid paid -> ...` |
| Want to extract multiple components in record declaration order | `case Paid(var id, var amount) -> ...` |
| Want to handle nested structures while keeping data shape visible | Nested record pattern |
| Only care whether a value has one specific type, not classifying the whole domain | `if (value instanceof Paid paid)` |

Deconstructing every record is not mandatory. If a record has many components or deconstruction exposes structural details, a typed variable like `case Paid paid` can be clearer and easier to maintain.

## 8. Partially Open Sealed Hierarchies: `sealed`, `final`, and `non-sealed`

A sealed type only restricts the **direct subtypes** declared in `permits`; it does not automatically guarantee that every sub-branch is completely closed.

Each class directly extending a sealed class must choose how to constrain further inheritance using `final`, `sealed`, or `non-sealed` according to language rules. Permitted interfaces must follow corresponding rules; records are implicitly `final`.

Example of a job result hierarchy:

```java
sealed interface JobResult permits Completed, Failed, ExternalResult { }

record Completed(String id) implements JobResult { }
record Failed(String message) implements JobResult { }

non-sealed interface ExternalResult extends JobResult { }

record VendorResult(String provider)
        implements ExternalResult { }
```

Here:

- `Completed` and `Failed` are two closed records with no subclasses.
- `ExternalResult` is an interface permitted to directly implement `JobResult`.
- Because `ExternalResult` is declared `non-sealed`, other classes can implement it under normal access rules; `VendorResult` is just one example.

An exhaustive `switch` expression can still cover the entire hierarchy using a **broad pattern on the open branch**:

```java
static String describe(JobResult result) {
    return switch (result) {
        case Completed completed ->
                "Completed: " + completed.id();
        case Failed failed ->
                "Failed: " + failed.message();
        case ExternalResult external ->
                "Result from external system: "
                        + external.getClass().getSimpleName();
    };
}
```

`case ExternalResult external` covers every implementation of this branch, including new types introduced later. If specific rules are needed for particular implementations, organize specialized patterns ahead of the general `ExternalResult` pattern, or reconsider using `non-sealed` if the domain actually needs to be closed.

**Design implication:** If you want the compiler to enforce explicit handling of every leaf variant, use `final` branches or keep sub-hierarchies `sealed` so all variants to distinguish remain controlled. A `non-sealed` branch is intentionally an API extension point, not a closed set of leaf variants.

## 9. `when` Guards, Domain Rules, and Pattern Limits

The pattern determines the **data shape**, while a `when` guard can add a business condition:

```java
static String riskLabel(PaymentResult result) {
    return switch (result) {
        case Paid paid when paid.amount().minorUnits() >= 1_000_000 ->
                "Transaction requires risk policy review";
        case Paid paid -> "Standard transaction";
        case Rejected rejected -> "Not accepted";
        case Pending pending -> "No final decision yet";
    };
}
```

In the example, the threshold `1_000_000` only illustrates a hypothetical policy, not a universal payment threshold.

### Principles for Writing Maintainable Guards

1. Place a specific `case` with `when` **before** the general `case` of the same type.
2. After guards that cover only part of a variant, keep a general branch to handle all remaining values.
3. Prefer pure checks in guards, without mutating state or calling services with side effects.
4. Extract long business conditions into a method whose name expresses intent.
5. Do not use pattern matching as a substitute for validation at object creation time.

Example with a helper method:

```java
static boolean needsManualReview(Paid paid) {
    return paid.amount().minorUnits() >= 1_000_000;
}

static String reviewLabel(PaymentResult result) {
    return switch (result) {
        case Paid paid when needsManualReview(paid) ->
                "Route to manual review";
        case Paid paid -> "Process automatically";
        case Rejected rejected -> "Rejected";
        case Pending pending -> "Pending";
    };
}
```

Pattern variables exist only in the appropriate scope of their branch. For instance, you cannot use the `paid` variable from a `case Paid paid` branch inside `case Rejected rejected` or after the `switch` finishes.

**Point to remember:** Even if you write two `when` conditions that appear to cover an entire numeric domain (e.g., `x > 0` and `x <= 0`), do not assume the compiler deduces all business logic inside guards to prove exhaustiveness. The reliable approach is having an unguarded pattern for the remaining values of that type.

## 10. Enforcing Invariants Before Data Enters the Hierarchy

Sealed types guarantee **which types are permitted to participate**, but do not automatically guarantee that **the data inside each type is valid**.

For example:

```java
new Paid("TX-200", null);
```

If `Paid` does not validate its data, an instance could be created with `amount == null`; then `paid.amount().minorUnits()` in a guard would throw `NullPointerException`.

In the full example in Section 3, the record's **compact constructor** validates parameters before assigning them to components:

```java
record Paid(String transactionId, Money amount)
        implements PaymentResult {
    Paid {
        Objects.requireNonNull(transactionId, "transactionId");
        Objects.requireNonNull(amount, "amount");
        if (transactionId.isBlank()) {
            throw new IllegalArgumentException("Transaction ID must not be blank");
        }
    }
}
```

This definition ensures every `Paid` created through the standard constructor has a non-null/non-blank `transactionId` and non-null `amount`. From there, pattern branches can focus on business processing rather than constantly defending against invalid data.

However, **records are only shallowly immutable**. If a component is a `List`, an array, or a mutable object, defensive copying may be needed both at record creation and when exposing data. For example, a record holding a list can normalize it with `List.copyOf(items)`; this creates a list unmodifiable through the `List` API, though it does not deep-copy mutable elements.

Each variant should also reflect meaningful states. For instance, `Pending` may not need a `transactionId` since the transaction is incomplete, whereas `Rejected` should carry a reason code. Separating them into distinct records expresses that rule at the type level.

## 11. Separating Domain Data from Processing Operations

One advantage of data-oriented design is **centralizing variant models in types while placing data-consuming behavior where appropriate**. For instance, the same `PaymentResult` can be interpreted for different purposes:

```java
static boolean isFinal(PaymentResult result) {
    Objects.requireNonNull(result, "result");
    return switch (result) {
        case Paid paid -> true;
        case Rejected rejected -> true;
        case Pending pending -> false;
    };
}

static String auditCode(PaymentResult result) {
    Objects.requireNonNull(result, "result");
    return switch (result) {
        case Paid paid -> "PAYMENT_OK";
        case Rejected rejected -> "PAYMENT_REJECTED";
        case Pending pending -> "PAYMENT_PENDING";
    };
}
```

These are two ways of **interpreting the same set of variants**: one for finality decisions, one for audit logging codes. When a new variant is added to the hierarchy, both `switch` expressions are rechecked at compile time.

Not every behavior should be placed in external `switch` functions; stable common methods can live on the interface or in individual records if that expresses the domain better. The right organization depends on the project's nature:

| Model | Strengths | Watch Out For |
|---|---|---|
| Sealed types + `switch` patterns | Easy to add operations over a closed set of variants; compiler checks branch coverage | Adding a new variant may require updating multiple `switch` blocks |
| Interface + polymorphism (methods in each implementation) | Easy to add new implementation types sharing a behavioral contract | Adding a new operation may require modifying multiple classes |
| Visitor or custom dispatch mechanism | Can be useful for systems with specialized API constraints | Increases type count and boilerplate; often unnecessary when pattern `switch` suffices |

Avoid designing every object as a sealed type simply because Java supports pattern matching. If a domain is an open set of types—for example, third-party providers that can be added without bound—an open interface and polymorphism may be more suitable.

## 12. Converting External Data into a Sealed Domain Model at the Boundary

External APIs or legacy systems sometimes return statuses as strings. We do not have to keep that unsafe representation in domain processing. **Convert and validate once at the boundary**, then pass a meaningful `PaymentResult` type into the application.

Example:

```java
static PaymentResult parseProviderResult(
        String status,
        String id,
        Money amount,
        String reason) {
    Objects.requireNonNull(status, "status");

    return switch (status) {
        case "PAID" -> new Paid(id, amount);
        case "REJECTED" -> new Rejected("PROVIDER", reason);
        case "PENDING" -> new Pending(id);
        default -> throw new IllegalArgumentException(
                "Unsupported payment status: " + status
        );
    };
}
```

This function assumes `id` is the transaction ID in the `PAID` state and the order ID in the `PENDING` state; real integration contracts should name and map each field more explicitly. Record constructors are responsible for rejecting null or invalid data per variant. If an integration requires different error handling, define error reporting and logging according to system standards.

**Why is `default` used here?** The `String` type can hold infinitely many values outside the three known statuses. The compiler cannot prove a `switch` over three string literals covers all strings. `default` helps **reject unknown statuses at the boundary**. Once converted into the sealed `PaymentResult`, domain processing can use exhaustive `switch` expressions without `default`.

The data flow can be illustrated as follows:

```mermaid
flowchart LR
    A["Raw data from provider"] --> B["Validate + parse"]
    B --> C["PaymentResult (sealed)"]
    C --> D["Pattern switch for business logic"]
    C --> E["Pattern switch for display/audit"]
```

This design does not eliminate the need for validation; it **centralizes validation at the boundary** and uses the type system to avoid rechecking the same state combinations in multiple places.

## 13. Testing Variants, Guard Boundaries, and Hierarchy Changes

For the `PaymentResultDemo` example, a test suite should cover **type branches**, **guard branches**, **boundary values**, and **invalid data**:

| Input Data | Expected Branch | Meaning |
|---|---|---|
| `Paid("TX-1", Money("VND", 150_000))` | `Paid` and `when >= 100_000` | Guard-true case |
| `Paid("TX-2", Money("VND", 100_000))` | `Paid` and `when >= 100_000` | Exact boundary value |
| `Paid("TX-3", Money("VND", 99_999))` | Unguarded `Paid` | Value immediately below boundary |
| `Rejected("LIMIT", "Limit exceeded")` | `Rejected` | Rejected variant |
| `Pending("ORD-1")` | `Pending` | Pending variant |
| `result == null` | `NullPointerException` from `requireNonNull` | Input contract disallows null |
| `Paid("TX-4", null)` | Constructor throws `NullPointerException` | Record invariant |
| `Money("VND", -1)` | Constructor throws `IllegalArgumentException` | Negative amount rejected |
| Adding `Refunded` to `permits` | `switch` blocks missing `Refunded` fail on recompilation | Exhaustiveness when model expands |

In automated tests, verify the **actual return value or exception**, not merely branch traversal. Operations with side effects (audit logging, customer notifications, debiting funds) also need verification of invocation counts and ensuring the wrong branch does not execute.

Example of a simple Java check using the types in the example file:

```java
static void testBoundary() {
    String exact = PaymentResultDemo.describe(
            new Paid("TX-BORDER", new Money("VND", 100_000))
    );
    if (!exact.equals("Large transaction: TX-BORDER")) {
        throw new AssertionError("Wrong branch at boundary");
    }

    String below = PaymentResultDemo.describe(
            new Paid("TX-BELOW", new Money("VND", 99_999))
    );
    if (!below.equals("Paid: TX-BELOW")) {
        throw new AssertionError("Wrong branch below boundary");
    }
}
```

This only illustrates testing logic; in real projects, use the project's standardized testing framework for better reporting and test case management. Do not use Java `assert` to replace invariant checks in business code, because assertions may be disabled at runtime.

### Testing When Changing the Variant Set

When adding a permitted subtype:

1. Update the sealed hierarchy declaration and define the new variant's data.
2. Recompile dependent code so the compiler points out `switch` blocks missing branches.
3. Add meaningful business branches, avoiding `default` just to silence compile errors.
4. Add tests for the new variant and interaction flows with existing variants.
5. Check compatibility with separately released modules/libraries and persisted data.

## 14. Common Mistakes and How to Avoid Them

### 14.1. Thinking `sealed` Automatically Validates Component Values

`sealed` only constrains which subtypes are permitted. It does not automatically check for blank `String`s, negative amounts, null objects, or cross-field rules. Use constructors/compact constructors and appropriate domain types to preserve invariants.

### 14.2. Writing `when` and Forgetting the Remaining `case`

A `case Paid paid when ...` branch handles only **part** of `Paid` values. A general branch is needed to handle values that fail the guard, unless another exhaustive structure guarantees coverage.

### 14.3. Placing a Broad `case` Before a Narrow `case`

For instance, `case PaymentResult result` before `case Paid paid` shadows the `Paid` branch. Likewise, `case Paid paid` before a guarded `Paid` branch makes the guarded branch unselectable. Order branches from specific to general, and respect dominance errors reported by the compiler.

### 14.4. Using `default` to Ignore New Variants

If every variant carries distinct business meaning, a generic `default` defeats the benefit of exhaustiveness as the hierarchy grows. Use it only when a fallback behavior is genuinely intended by design.

### 14.5. Confusing Exhaustive with Null-Safe

A `switch` with `case` branches for every subtype can still throw `NullPointerException` if the selector is null. Decide explicitly whether null is an error or an accepted case; use `Objects.requireNonNull` or `case null` according to the contract.

### 14.6. Deconstructing Too Deeply with Nested Patterns

Nested record patterns are concise for simple structures, but can become hard to read when traversing many layers of records. Name an intermediate record variable or extract helper methods if deconstruction obscures business logic.

### 14.7. Assuming a Sealed Hierarchy Is Completely Closed Despite `non-sealed`

`non-sealed` permits unforeseen subtypes. If that branch must support future implementations, handle it with a pattern for the open type or change the design. Do not claim all leaf variants are enumerated when the hierarchy contains an open branch.

### 14.8. Treating Records as a Guarantee of Deep Immutability

Records store components as `private final` fields, yet a component may be a mutable object. When designing events, responses, or business outcomes, avoid mutating a record's data after creation through an external reference.

## 15. Practice Exercises

**Exercise 1 — Define a delivery domain.** Create a `sealed interface DeliveryState` with three records `Preparing(orderId)`, `Shipped(orderId, trackingCode)`, and `Delivered(orderId, deliveredAt)`. Add validation for required fields. Write a `switch` expression returning display labels without using `default`.

**Exercise 2 — Add conditional rules.** In the delivery domain, add a `case Shipped shipped when ...` to flag tracking codes belonging to a specific carrier group. Ensure `case Shipped shipped` remains for other codes and test the ordering.

**Exercise 3 — Nested patterns.** Create `record Address(String city, String district)` and variant `Delivered(String orderId, Address destination)`. Use a nested record pattern to extract `city` and `district`; compare it with `case Delivered delivered` followed by accessor calls.

**Exercise 4 — Verify exhaustiveness.** Add a `Returned` variant to the sealed interface. Recompile the `switch` methods, note the error messages, and update all missing branches. Avoid fixing the error by adding `default` if the domain requires explicit handling.

**Exercise 5 — Distinguish closed and open sets.** Create a `non-sealed interface ExternalDeliveryState` permitted to extend `DeliveryState`. Write an exhaustive `switch` with a branch covering `ExternalDeliveryState` and explain why the compiler cannot know every concrete implementation of the open branch ahead of time.

## 16. Design and Review Checklist

- Is the variant set truly a **closed domain**, or should an open interface be used?
- Are direct subtypes properly permitted in `permits` and declared `final`/`sealed`/`non-sealed`?
- Do the records enforce invariants for individual components and field combinations?
- Do `case` branches cover every subtype needing handling without hiding new branches behind `default`?
- Do `when` guards have corresponding general branches and go from narrow to broad?
- Does null have a clear contract and intentional handling?
- Do nested record patterns improve readability rather than making code harder to understand?
- When the hierarchy changed, were dependent modules recompiled and tests updated?
- Is state-handling logic with side effects thoroughly tested?

## 17. References

- [Java Language Specification, Java SE 27 — Chapter 8: Classes](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html): rules for sealed classes, records, and constructors.
- [Java Language Specification, Java SE 27 — Chapter 9: Interfaces](https://docs.oracle.com/javase/specs/jls/se27/html/jls-9.html): sealed interfaces, `permits`, and subtypes.
- [Java Language Specification, Java SE 27 — Chapter 14: Blocks, Statements, and Patterns](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html): `switch`, exhaustiveness, patterns, and guards.
- [JEP 409 — Sealed Classes](https://openjdk.org/jeps/409): purpose and model of sealed types, stable since Java 17.
- [JEP 440 — Record Patterns](https://openjdk.org/jeps/440): record patterns finalized in Java 21.
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): pattern switch, guarded labels, exhaustiveness, and null, finalized in Java 21.
- [Java SE 27 — `java.lang.Record`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Record.html): behavior and contract of records.

**Conclusion:** Combining sealed types with records and pattern matching helps represent data variants with meaningful types, reduces manual casts, and lets the compiler check for missing `switch` branches. The greatest benefit comes from **choosing a genuinely closed domain**, **enforcing each variant's invariants**, and **keeping processing operations consistent as the variant set evolves**—not from replacing every `if` with `switch`.
