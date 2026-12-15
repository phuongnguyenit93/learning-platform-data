# Sealed classes, sealed interfaces, and permitted subclass sets

In Java 21, `sealed class` and `sealed interface` help model a type hierarchy with a controlled set of subtypes. They are well suited when the business domain has a known set of variants and the application needs to explicitly express those valid variants. Rather than allowing arbitrary code to implement an interface or extend a class, a sealed type declares which types are permitted to extend or implement it directly.

Within the scope of `JAVA_VERSION_JAVA21` (Java 21), this is a tool for designing data models and API contracts. Use it when the set of variants is genuinely bounded and should be checked at compile time. For an extension point intended for plugins or third parties, a regular interface may still be the better choice.

## What problem do sealed types solve?

A regular interface can be implemented by classes that the API author does not know in advance. That is useful for open APIs, yet sometimes forces calling code to guard against unexpected types. For example, an order processing result can only be accepted, rejected, or require further review. If the model uses only an open interface, the compiler cannot know for sure that those three cases cover all valid variants.

A sealed type turns the model's boundary into part of the type declaration. The compiler knows the permitted direct subtypes, can verify the hierarchy structure, and supports exhaustiveness checking for `switch` expressions when using pattern matching.

```java
sealed interface OrderResult
        permits Accepted, Rejected, NeedsReview {}

record Accepted(String orderId) implements OrderResult {}
record Rejected(String reason) implements OrderResult {}
record NeedsReview(String orderId, String note) implements OrderResult {}
```

In this example, `OrderResult` permits only the three listed direct implementations. Records are implicitly `final`, so they cannot be subclassed further.

## Three ways to specify subclassability

Each permitted direct subtype of a sealed class or sealed interface must explicitly specify whether the hierarchy remains controlled or becomes open for extension:

| Modifier | Meaning | Common usage |
| --- | --- | --- |
| `final` | Disallows any further subclasses | A concrete variant that is complete |
| `sealed` | Continues restricting direct subtypes with its own `permits` list | A branch with known subvariants |
| `non-sealed` | Opens that branch to further inheritance or implementation under normal access rules | A branch that needs to allow extension |

Records are inherently `final`, so a record can be a permitted subtype without adding the `final` keyword. For regular classes, explicitly declare one of the three modifiers above.

Example of a sealed class with one closed branch and one open branch:

```java
sealed abstract class Document permits Invoice, DraftDocument {}

final class Invoice extends Document {}

non-sealed class DraftDocument extends Document {}

// Permitted because DraftDocument opened the inheritance branch.
final class InternalDraft extends DraftDocument {}
```

`Invoice` is a leaf type in the hierarchy. `DraftDocument` is a permitted direct subclass of `Document`, but because it is declared `non-sealed`, other types can extend it under normal access rules. That does not make `Document` completely open: the set of direct subclasses of `Document` remains controlled.

A branch can also continue to be sealed:

```java
sealed abstract class Message permits UserMessage, SystemMessage {}

sealed abstract class UserMessage extends Message
        permits TextMessage, ImageMessage {}

final class SystemMessage extends Message {}
final class TextMessage extends UserMessage {}
final class ImageMessage extends UserMessage {}
```

Here, `Message` permits two direct subclasses. `UserMessage` further restricts its branch to `TextMessage` and `ImageMessage`. Such a hierarchy expresses a multi-level structure where each level still clearly defines its valid variants.

## The permits clause and subtype location rules

The list after `permits` must contain the direct subtypes of the sealed type. A listed type cannot merely be a deeper descendant in the hierarchy; it must directly `extends` the sealed class or directly `implements` the sealed interface.

Permitted types must follow location rules:

- If the sealed type resides in a named module, the permitted subtypes must reside in the same module. They may belong to different packages within that module.
- If the sealed type resides in an unnamed module, the permitted subtypes must reside in the same package.
- Each direct subtype must specify `final`, `sealed`, or `non-sealed`; records are implicitly `final`.

Normally, write the `permits` list explicitly so readers see the hierarchy's contract directly at the sealed type declaration. Java allows omitting `permits` when all direct subtypes are declared in the same compilation unit; in that case, the compiler infers the list from the declarations in that compilation unit. If the types reside in separate source files, declare `permits` explicitly.

For example, an interface and the records implementing it can be placed in the same source file:

```java
sealed interface Payment
        permits CardPayment, CashPayment, BankTransfer {}

record CardPayment(String lastFour, long amountInCents)
        implements Payment {}

record CashPayment(long amountInCents) implements Payment {}

final class BankTransfer implements Payment {
    private final String reference;

    BankTransfer(String reference) {
        this.reference = reference;
    }

    String reference() {
        return reference;
    }
}
```

If these types are placed in separate files in a project running on the classpath (unnamed module), they must still be in the same package. With a named module, they must belong to the same module, even if in different packages.

## Combining with pattern matching in Java 21 switch

Pattern Matching for `switch` and Record Patterns are stable features in Java 21. When combined with sealed types, a `switch` expression can handle each variant and let the compiler verify exhaustiveness across branches.

```java
sealed interface Payment
        permits CardPayment, CashPayment, BankTransfer {}

record CardPayment(String lastFour, long amountInCents)
        implements Payment {}

record CashPayment(long amountInCents) implements Payment {}

final class BankTransfer implements Payment {
    private final String reference;

    BankTransfer(String reference) {
        this.reference = reference;
    }

    String reference() {
        return reference;
    }
}

final class PaymentDescription {
    static String describe(Payment payment) {
        return switch (payment) {
            case null -> "No payment method selected";
            case CardPayment(var lastFour, var amount) ->
                    "Card ending in " + lastFour + ", amount " + amount;
            case CashPayment(var amount) -> "Cash, amount " + amount;
            case BankTransfer transfer -> "Bank transfer: " + transfer.reference();
        };
    }
}
```

The branches cover all three permitted subtypes, so the `switch` expression does not need a `default` branch. `case null` is written explicitly because `null` does not automatically match a type pattern; this branch also clarifies how missing data is handled. If the method contract does not accept `null`, you can validate and reject the input at an appropriate boundary instead of returning a message.

When a new subtype is added to `permits`, `switch` expressions that exhaustively handled the old variants may need to be updated. The compiler will point out `switch` expressions that are no longer exhaustive when recompiling against the new type definition. This is a major advantage when the model genuinely has a closed set of variants: changing the model exposes places where handling is missing.

If a direct subtype is declared `non-sealed`, that branch may have unknown subclasses. A type pattern for that `non-sealed` type itself can cover all classes extending it; if business logic needs finer distinction, design corresponding branches or use a different type model.

## Choosing sealed class or sealed interface?

Both forms serve the same goal of constraining a hierarchy, yet have different design roles:

| Criterion | Sealed interface | Sealed class |
| --- | --- | --- |
| Type relationship | Direct subtypes `implements` the interface | Direct subclasses `extends` the class |
| Inheriting state and implementation | Does not provide instance state or shared constructors | Can contain shared state, constructors, and methods |
| Composability | A class can implement multiple interfaces | A class can have only one direct superclass |
| When to choose | Variants may differ in underlying structure while sharing a contract | Variants share foundational state or behavior suited for inheritance |

For example, `Payment` usually fits a sealed interface because card, cash, and bank transfer are payment forms that can have different data and processing logic. A document system whose document types share an identifier, status, and lifecycle rules may consider a sealed abstract class as the base class.

## How do sealed types differ from enums and regular interfaces?

- **Choose an enum** when the model is a fixed set of constants, each value is typically a unique instance, and distinct data structures are not needed. Example: `OrderStatus.NEW`, `OrderStatus.PAID`, `OrderStatus.CANCELLED`.
- **Choose a sealed interface or class** when each variant needs its own type, may carry different data structures, or has distinct behavior. Example: `Accepted(orderId)`, `Rejected(reason)`, and `NeedsReview(orderId, note)`.
- **Choose an open interface or class** when a library intentionally allows external modules, plugins, or integrators to provide new implementations without the API author updating a permitted list.

Sealed does not mean immutable. It controls who can extend the type hierarchy; the internal state of each object still depends on how the classes, records, and data fields are designed.

## When to use them and points to consider

Use sealed types when the variants are part of an enumerable business rule, the development team wants to control valid representations, and exhaustive case handling provides clear benefits. Suitable examples include operation results, internal message types, expressions in a small language, or states with differing data structures.

Do not use `sealed` just to make every interface in a project look strict. If an API is a public extension point, if independent modules need to supply implementations on their own, or if the list of variants changes frequently due to external integrations, sealed restrictions can increase coordination and upgrade costs. Keep the model open in such cases.

When publishing a sealed type in a shared library, treat the `permits` list as part of the API contract. Adding, removing, or changing a permitted subtype may require consumers to review `switch` expressions, tests, and version compatibility. When modifying the model, recompile dependent modules to detect places that do not yet handle the new variant.

Java also provides the reflection API `Class.getPermittedSubclasses()` to inspect the permitted subclasses of a sealed class or interface at runtime:

```java
for (Class<?> permitted : Payment.class.getPermittedSubclasses()) {
    System.out.println(permitted.getName());
}
```

Use reflection only when a framework or tool truly needs to discover the model at runtime. For normal business logic, type declarations and pattern matching are usually easier to verify.

## Workflow for designing a sealed hierarchy

1. **Enumerate the valid variants of the business domain.** Does each variant have its own structure or is it just a value in a constant set?
2. **Choose the root type.** Use an interface if a shared contract needs to compose with other hierarchies; use an abstract class if variants genuinely need to share state or implementation.
3. **Declare the direct subtypes.** List them in `permits` and ensure each directly `extends` or `implements` the sealed type.
4. **Choose the extensibility level for each branch.** Use `final` for a complete variant, `sealed` for a branch with a controlled subset, and `non-sealed` when that branch needs to be extensible.
5. **Check location and modules.** Ensure subtypes reside in the same named module or the same package in an unnamed module.
6. **Use switch expressions for exhaustiveness checking.** Handle `null` explicitly if inputs can be null and update branches when the variant set changes.
7. **Evaluate the extension contract.** If integrators need to define new types themselves, consider a regular interface or class instead of a sealed type.

Sealed classes and sealed interfaces work best when the model's boundaries accurately reflect the business boundaries. A clear hierarchy lets the compiler assist with exhaustiveness checks and helps readers understand which variants the system accepts. Choose `sealed` when that control outweighs the need for unrestricted extension.
