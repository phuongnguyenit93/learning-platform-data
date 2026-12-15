# Combining sealed hierarchies with records to model data variants

In an application, a business concept sometimes has multiple distinct data shapes. For instance, a payment result can be approved, rejected, or pending. Each shape carries different information, yet all are types of payment results. Modeling this with a single class containing many nullable fields and status flags makes it easy for data to fall into invalid combinations.

Java provides two complementary features to represent this kind of data: a **sealed hierarchy** restricts the set of permitted subtypes, and **records** describe the data of each variant. In Java 21, Record Patterns and pattern matching for `switch` are standard features, making it clear to inspect variants and handle each case.

Version milestones to distinguish:

- Records became a standard feature in Java 16.
- Sealed classes and sealed interfaces became a standard feature in Java 17.
- Record Patterns and pattern matching for `switch` were finalized in Java 21.

## 1. Why model data variants?

Suppose a payment operation has three outcomes:

- Approved: has a transaction ID and an amount.
- Rejected: has an error code and a reason.
- Pending: has a reference code for subsequent lookup.

A less clear design is creating a single class with all attributes:

```java
public class PaymentResult {
    String status;
    String transactionId;
    Long amountInCents;
    String errorCode;
    String reason;
    String reference;
}
```

With this structure, an object can simultaneously hold success data and rejection data, or lack the fields required for its status. Calling code must continually check `status`, check for `null`, and deduce which fields are meaningful.

Variant-based modeling ensures each shape holds only its appropriate data. A sealed hierarchy defines the set of accepted variants; each record expresses the structure of one variant. For example, `Approved` has a transaction ID and amount, whereas `Rejected` has an error code and message.

## 2. What is a sealed hierarchy?

A class or interface declared with the `sealed` keyword controls which types are permitted to extend or implement it directly. The list of permitted types is declared using the `permits` clause.

Example:

```java
public sealed interface PaymentResult
        permits Approved, Rejected, Pending {
}
```

`PaymentResult` is a sealed interface. Only the types listed in `permits` are allowed to implement this interface directly. Other types cannot arbitrarily write `implements PaymentResult`.

A sealed hierarchy does not mean there is only one object or a single instance. It restricts **the set of direct subtypes**, enabling the designer to control the valid variants of the model.

### Rules for permitted subtypes

Each direct subtype listed in `permits` must explicitly declare how the hierarchy continues to be controlled using one of three options:

- `final`: disallows any further subclassing.
- `sealed`: continues restricting its own direct subtypes.
- `non-sealed`: opens that branch so other types can extend or implement it.

A record is a `final` class by language rules, so it can serve as a direct subtype of a sealed interface without writing `final`. A record cannot be a subtype of a sealed class because it already extends `java.lang.Record` directly.

Permitted subtypes must reside in the same named module as the sealed type if that type belongs to a named module. If the sealed type resides in an unnamed module, the permitted subtypes must be in the same package. This rule enables the compiler and module system to determine the controlled set of types.

## 3. Using records as individual variants of a sealed interface

You can declare nested records inside a sealed interface to group a data model within the same scope:

```java
public sealed interface PaymentResult
        permits PaymentResult.Approved,
                PaymentResult.Rejected,
                PaymentResult.Pending {

    record Approved(String transactionId, long amountInCents)
            implements PaymentResult {
    }

    record Rejected(String errorCode, String reason)
            implements PaymentResult {
    }

    record Pending(String reference)
            implements PaymentResult {
    }
}
```

Each record is a variant of `PaymentResult`:

| Variant | Specific data | Meaning |
|---|---|---|
| `Approved` | `transactionId`, `amountInCents` | Payment approved |
| `Rejected` | `errorCode`, `reason` | Payment rejected |
| `Pending` | `reference` | Result pending processing |

Nested records inside an interface are member types that are implicitly `public static`. They remain independent record types with their own constructors and accessors. Nesting simply organizes the code and expresses the relationship between the general type and its variants.

Corresponding results can be constructed as follows:

```java
PaymentResult approved =
        new PaymentResult.Approved("TX-1001", 250_000);

PaymentResult rejected =
        new PaymentResult.Rejected("LIMIT_EXCEEDED", "Amount exceeds limit");

PaymentResult pending =
        new PaymentResult.Pending("REF-9001");
```

A variable with declared type `PaymentResult` can reference any permitted variant. Calling code does not need to know in advance which record a specific result is; processing logic branches based on the actual type.

## 4. Protecting validity invariants of each variant

A sealed hierarchy controls which types may participate in the model. It does not automatically validate the data inside each record. Each variant still needs to enforce its own validity conditions.

You can use a record's compact constructor to validate data:

```java
import java.util.Objects;

public sealed interface PaymentResult
        permits PaymentResult.Approved, PaymentResult.Rejected, PaymentResult.Pending {

    record Approved(String transactionId, long amountInCents)
            implements PaymentResult {
        public Approved {
            Objects.requireNonNull(transactionId, "transactionId");
            transactionId = transactionId.strip();

            if (transactionId.isEmpty()) {
                throw new IllegalArgumentException("transactionId must not be empty");
            }
            if (amountInCents <= 0) {
                throw new IllegalArgumentException("amount must be positive");
            }
        }
    }

    record Rejected(String errorCode, String reason) implements PaymentResult {
    }

    record Pending(String reference) implements PaymentResult {
    }
}
```

The code above illustrates a compact constructor inside the `Approved` record declared nested within the sealed interface. If records are declared at top level, their exact names must be listed in `permits` and comply with the sealed type's package/module rules.

With a compact constructor, component parameters are implicitly declared. You can validate or normalize parameters; Java automatically assigns the final values to the component fields when the constructor finishes normally. Do not write `this.transactionId = transactionId` inside a compact constructor.

Records have `final` component fields, but this only protects against field reassignment. If a component references a collection or mutable object, the internal state of that object can still change. When the model requires data protection, consider copying inputs or using immutable component types.

## 5. Processing sealed hierarchies with pattern matching for switch

Java 21 allows using pattern matching in `switch` as a standard feature. Combined with a sealed hierarchy, a `switch` expression can handle each variant without writing chains of manual `instanceof` checks and casts.

```java
static String describe(PaymentResult result) {
    return switch (result) {
        case PaymentResult.Approved(var transactionId, var amount) ->
                "Approved: " + transactionId + ", amount=" + amount;

        case PaymentResult.Rejected(var errorCode, var reason) ->
                "Rejected: " + errorCode + " - " + reason;

        case PaymentResult.Pending(var reference) ->
                "Pending: " + reference;
    };
}
```

Each `case` label uses a Record Pattern. When the value matches the variant, Java retrieves the components via the record's accessors and binds them to pattern variables. Variable types are inferred from the corresponding component types.

For example, `PaymentResult.Approved(var transactionId, var amount)` means:

1. Check whether the value being evaluated is a `PaymentResult.Approved`.
2. If it matches, retrieve `transactionId` and `amountInCents` through the accessors.
3. Assign those values to the two pattern variables `transactionId` and `amount` in the corresponding branch.

Variable names in the pattern are chosen by the author and do not have to match the record component names. Explicit types can be used instead of `var` when you want to show data types clearly.

## 6. Exhaustive switch and benefits of sealed hierarchies

The `switch` expression in the example above has no `default` branch, yet still handles every variant declared in the sealed hierarchy. The compiler knows `PaymentResult` has only three permitted direct subtypes and all three are covered.

This is the **exhaustiveness** property of `switch`. It helps catch omitted cases at compile time rather than letting a new variant fall into an unexpected branch.

Suppose the model later adds a `Cancelled` variant:

```java
record Cancelled(String reason) implements PaymentResult {
}
```

Once the new type is added to `PaymentResult`'s `permits` list, `switch` expressions covering all of `PaymentResult` must be reviewed and updated to cover this variant. When recompiling with the new hierarchy definition, the compiler points out `switch` statements/expressions that are no longer exhaustive.

This benefit is especially valuable for business models with controlled state sets, such as validation results, command processing statuses, parsing outcomes, or internal message types.

### Handling null

`null` is not a record variant and is not automatically handled by patterns listing subtypes. If a `switch` can receive `null`, express that branch explicitly:

```java
static String describeSafely(PaymentResult result) {
    return switch (result) {
        case null -> "No payment result";
        case PaymentResult.Approved(var id, var amount) ->
                "Approved " + id;
        case PaymentResult.Rejected(var code, var reason) ->
                "Rejected " + code;
        case PaymentResult.Pending(var reference) ->
                "Pending " + reference;
    };
}
```

If the selector is `null` and the `switch` has no `case null`, execution throws `NullPointerException`. Adding `case null` is a decision about the method's input contract, not an additional variant of the sealed hierarchy.

## 7. Using when guards for finer handling within a variant

Sometimes a variant can be split into subcases based on its internal data. A `when` guard allows adding a condition to a pattern:

```java
static String classify(PaymentResult result) {
    return switch (result) {
        case PaymentResult.Approved(var id, var amount)
                when amount >= 1_000_000 -> "High-value payment: " + id;

        case PaymentResult.Approved(var id, var amount) ->
                "Standard payment: " + id;

        case PaymentResult.Rejected(var code, var reason) ->
                "Rejected: " + code;

        case PaymentResult.Pending(var reference) ->
                "Awaiting: " + reference;
    };
}
```

The guarded `Approved` case is placed before the general `Approved` pattern. If the general pattern were placed first, the guarded pattern following it would be dominated by the earlier pattern and the compiler would report an unreachable `case` label. With pattern switches, label order and pattern dominance must be considered carefully.

Guards should express additional business conditions. If a condition changes the fundamental nature of the data type, consider creating a separate variant instead of packing too many states into a single record.

## 8. Sealed class, sealed interface, and record: which structure to choose?

A sealed hierarchy can be built using a sealed class or a sealed interface. Records can implement a sealed interface. Records cannot extend a sealed class because every record directly extends `java.lang.Record`; if a sealed class is needed as the parent type, variants must be classes compatible with inheritance rules. Choosing the structure depends on relationships between types and the need to share behavior.

| Structure | When appropriate | Characteristics |
|---|---|---|
| `sealed interface` + record | Variants are primarily data, with no need to share base-class state | Each record can carry its own components and implement a shared contract |
| `sealed abstract class` + subclasses | Variants need to share state or behavior implementation from a base class | Can declare shared instance fields, constructors, and methods |
| Regular interface | Want to allow other modules or libraries to add implementation types | Open set of implementations, not exhaustive solely from a subtype list |
| `enum` | Fixed set of values, where each value does not need a complex separate data structure | Represents named constants, with optional per-constant behavior |

A sealed interface is usually suitable for results or messages with multiple distinct data shapes. A sealed abstract class fits when variants share state or inherited logic. An enum is simpler and more readable if each option is merely a fixed value, such as `LOW`, `MEDIUM`, `HIGH`.

## 9. When should a branch be sealed or non-sealed?

A sealed hierarchy does not require every branch to end in a record or final class. You can continue the hierarchy or open a branch when there is a clear design reason.

Example:

```java
public sealed interface Message
        permits Message.SystemMessage, Message.UserMessage, Message.ExtensionMessage {

    record SystemMessage(String text) implements Message {
    }

    record UserMessage(String userId, String text) implements Message {
    }

    non-sealed interface ExtensionMessage extends Message {
    }
}
```

`SystemMessage` and `UserMessage` are closed record variants. `ExtensionMessage` is an open branch; other types can implement this interface. Because a `non-sealed` branch can introduce additional subtypes, a `switch` handling the entire hierarchy typically needs a pattern covering the open branch, such as `case Message.ExtensionMessage message -> ...`.

Do not use `non-sealed` merely to avoid updating `switch` statements. It changes the model's contract: part of the hierarchy becomes an extension point for new types. If the goal is to control all variants, keep branches closed using `final`, records, or sealed subtypes.

## 10. Suitable use cases

Combining sealed hierarchies with records is particularly useful when the set of variants is bounded and each variant has its own data structure.

**Business outcomes:**

```java
public sealed interface ValidationResult
        permits ValidationResult.Valid, ValidationResult.Invalid {
    record Valid(String normalizedValue) implements ValidationResult {
    }

    record Invalid(String field, String message) implements ValidationResult {
    }
}
```

Calling code can handle valid and invalid results via `switch` without checking a series of nullable fields.

**Internal messages or events:** a hierarchy can include `UserCreated`, `UserDisabled`, and `EmailChanged`, with each record holding exactly the data needed to process its corresponding event. A sealed hierarchy fits when the event set is managed by the same module or codebase.

**Syntax or expression trees:** a sealed interface `Expression` can have variants `Literal`, `Addition`, and `Variable`. Record Patterns make it easy to deconstruct nodes and evaluate trees with `switch` expressions. This is a useful modeling technique for parsers, expression evaluators, or syntax transformers.

For extension points defined by third parties, a regular interface or a `non-sealed` branch may be more suitable. A sealed hierarchy should accurately reflect ownership and extensibility of the model within the application.

## 11. Design principles to remember

When designing variant models with sealed hierarchies and records, keep these principles in mind:

1. **Each record represents a meaningful state:** the type name and data components should clearly express that variant.
2. **Do not use nullable fields to substitute for variants:** if two states have different data, consider two separate records.
3. **Keep the hierarchy closed when full control is needed:** add `non-sealed` only if an extension point is genuinely required.
4. **Validate data in constructors:** ensure no record can be constructed in a state that violates business invariants.
5. **Use exhaustive switches:** list known variants so the compiler can help detect omitted cases.
6. **Handle null according to an explicit contract:** `null` does not automatically become a subtype or record variant.
7. **Be careful when modifying the hierarchy:** adding, removing, or renaming variants can impact switches, APIs, and exchanged data.
8. **Do not confuse `final` with deep immutability:** records protect component fields from reassignment, but do not automatically make referenced mutable objects immutable.

## 12. Summary

A sealed hierarchy restricts which types can directly extend or implement a parent type. Records describe the data of each variant with auto-generated constructors, accessors, and value methods. Combining the two features lets the model clearly express the set of valid states along with the specific data of each state.

Java 21 adds the ability to analyze this structure using finalized Record Patterns and pattern matching for `switch`. A `switch` expression can process all variants of a sealed hierarchy while the compiler checks exhaustiveness. This design approach fits business outcomes, events, messages, and data trees with a controlled set of shapes.

## References

- [JEP 409: Sealed Classes](https://openjdk.org/jeps/409) — sealed classes and sealed interfaces, finalized in Java 17.
- [JEP 395: Records](https://openjdk.org/jeps/395) — record classes, finalized in Java 16.
- [JEP 440: Record Patterns](https://openjdk.org/jeps/440) — Record Patterns, finalized in Java 21.
- [JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441) — pattern matching for switch, finalized in Java 21.
- [Java Language Specification, Java SE 21 — Sealed Classes](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.1.1.2) — rules for sealed classes and permitted direct subclasses.
- [Java Language Specification, Java SE 21 — Record Classes](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10) — rules for record classes.
- [Java Language Specification, Java SE 21 — Pattern Matching for switch](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11) — rules for switch and pattern matching.
