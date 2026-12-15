# Covering a sealed hierarchy without masking unhandled variants

With Java 21, the compiler can check whether a pattern `switch` handles all types that can appear in a sealed hierarchy. If the permitted variants are explicitly listed, when the hierarchy adds a new variant, the related `switch` will need to be updated upon recompilation. This mechanism helps catch data model changes early.

A **default** branch can defeat that benefit because it accepts every remaining type. When the goal is to force code to handle each variant of a closed hierarchy, let the compiler check type coverage and list the required branches. If a branch is designed to be freely extensible, express that explicitly with a **non-sealed** type and a corresponding pattern.

## 1. Sealed hierarchies create a predictable set of types

A sealed class or sealed interface restricts which types may directly extend or implement it via a **permits** list. Each direct subtype must declare one of three modifiers:

- **final**: does not allow other types to inherit from it further.
- **sealed**: continues restricting its own direct subtypes.
- **non-sealed**: opens that branch so other types can extend or implement it.

A record is implicitly final, so it can be a permitted subtype without writing the `final` keyword.

~~~java
sealed interface Payment permits CashPayment, CardPayment {
}

record CashPayment(long amount) implements Payment {
}

record CardPayment(String lastFourDigits) implements Payment {
}
~~~

In the example, `Payment` has only two direct implementing types: `CashPayment` and `CardPayment`. Both records are implicitly final, so they cannot have further subclasses. When the `switch` selector has type `Payment`, the compiler has enough information to determine that these two type branches cover the current hierarchy.

## 2. Listing each variant to make the switch exhaustive

A switch expression must be exhaustive: every possible non-null value must belong to at least one `case` label. Each branch of a switch expression must also produce a value or terminate by throwing an exception. A pattern switch statement in Java 21 must likewise be exhaustive when using pattern labels or a `null` label.

~~~java
sealed interface Payment permits CashPayment, CardPayment {
}

record CashPayment(long amount) implements Payment {
}

record CardPayment(String lastFourDigits) implements Payment {
}

class PaymentDescription {
    static String describe(Payment payment) {
        return switch (payment) {
            case CashPayment cash ->
                    "Cash: " + cash.amount();
            case CardPayment card ->
                    "Card: **** " + card.lastFourDigits();
            case null -> "No payment information";
        };
    }
}
~~~

The compiler determines that `CashPayment` and `CardPayment` are all the valid implementing types of `Payment`, so no `default` branch is needed. Each pattern can access the components or methods of the specific type without casting.

The **case null** label handles the case where the selector is `null`. Null is a separate case: a type pattern such as **case CashPayment cash** does not match `null`. If `case null` is not declared, a `switch` receiving `null` throws `NullPointerException`. The `null` branch does not substitute for any permitted subtype and does not make an omitted subtype exhaustive.

A pattern switch statement can also list all variants completely:

~~~java
class PaymentAudit {
    static void audit(Payment payment) {
        switch (payment) {
            case CashPayment cash ->
                    System.out.println("Received cash " + cash.amount());
            case CardPayment card ->
                    System.out.println("Received card " + card.lastFourDigits());
            case null ->
                    System.out.println("No payment data");
        }
    }
}
~~~

## 3. Nested sealed hierarchies are checked recursively

A permitted subtype can itself be a sealed interface or sealed class. In that case, the compiler can traverse the nested sealed branches to determine the leaf types that must be covered.

~~~java
sealed interface Payment
        permits CashPayment, CardPayment, DigitalPayment {
}

record CashPayment(long amount) implements Payment {
}

record CardPayment(String lastFourDigits) implements Payment {
}

sealed interface DigitalPayment extends Payment
        permits WalletPayment, BankTransferPayment {
}

record WalletPayment(String accountId) implements DigitalPayment {
}

record BankTransferPayment(String reference) implements DigitalPayment {
}

class PaymentRouter {
    static String route(Payment payment) {
        return switch (payment) {
            case CashPayment cash -> "Cashier counter";
            case CardPayment card -> "Card payment gateway";
            case WalletPayment wallet -> "Digital wallet";
            case BankTransferPayment transfer -> "Bank transfer";
            case null -> "No transaction";
        };
    }
}
~~~

`Payment` has three direct branches. The `DigitalPayment` branch in turn permits only `WalletPayment` and `BankTransferPayment`. The `switch` lists the two leaf types of that branch along with the remaining two types, so the entire hierarchy is covered.

It is not mandatory to split every sealed subtype into its child cases. You can use **case DigitalPayment digital** to handle that entire branch under a single policy. However, that pattern also covers all current and future permitted subtypes of `DigitalPayment`. Combine branches only when the variants truly share the same handling and you do not need to force the `switch` to update when the sub-branch changes.

## 4. Why default can mask new variants

The **default** label has type coverage for all remaining non-null types. Therefore, when using `default` in a `switch` on a sealed type, the compiler no longer requires listing every permitted subtype that lacks a `case`. Null remains a separate case and requires a `null` label if you want to handle it instead of receiving `NullPointerException`.

The following example still compiles if the hierarchy gains a new payment type:

~~~java
sealed interface Payment permits CashPayment, CardPayment {
}

record CashPayment(long amount) implements Payment {
}

record CardPayment(String lastFourDigits) implements Payment {
}

class PaymentFallback {
    static String describeWithFallback(Payment payment) {
        return switch (payment) {
            case CashPayment cash -> "Cash";
            case null -> "No transaction";
            default -> "Other method";
        };
    }
}
~~~

Suppose `Payment` is extended:

~~~java
sealed interface Payment
        permits CashPayment, CardPayment, VoucherPayment {
}

record CashPayment(long amount) implements Payment {
}

record CardPayment(String lastFourDigits) implements Payment {
}

record VoucherPayment(String code) implements Payment {
}
~~~

The `switch` with `default` still compiles, and `VoucherPayment` enters the `"Other method"` branch. If a voucher requires code verification, accounting entries, or a dedicated policy, this omission is not flagged by the compiler. `default` remains appropriate when the selector belongs to an open type and falling back on unrecognized values is an intentionally chosen policy.

To let the compiler detect changes, remove `default` and list the variants to handle:

~~~java
class PaymentDescription {
    static String describe(Payment payment) {
        return switch (payment) {
            case CashPayment cash -> "Cash";
            case CardPayment card -> "Card";
            case VoucherPayment voucher -> "Payment voucher";
            case null -> "No transaction";
        };
    }
}
~~~

When the hierarchy adds another subtype, recompiling the class containing the `switch` reports that the `switch` is not exhaustive until a matching `case` is added. This is a useful signal in business logic code, where a new variant typically demands dedicated logic.

## 5. Distinguishing a sealed branch from a non-sealed branch

A sealed hierarchy can contain a `non-sealed` branch. That branch is an intentional extension point: the compiler cannot enumerate all future subclasses, but it can require a pattern covering the declared `non-sealed` type.

~~~java
sealed interface Payment
        permits CashPayment, CardPayment, ExternalPayment {
}

record CashPayment(long amount) implements Payment {
}

record CardPayment(String lastFourDigits) implements Payment {
}

non-sealed interface ExternalPayment extends Payment {
}

record PartnerWallet(String partnerId) implements ExternalPayment {
}

class PaymentRouter {
    static String route(Payment payment) {
        return switch (payment) {
            case CashPayment cash -> "Cashier counter";
            case CardPayment card -> "Card payment gateway";
            case ExternalPayment external -> "Partner processor";
            case null -> "No transaction";
        };
    }
}
~~~

**case ExternalPayment external** covers `PartnerWallet` and any other implementation of `ExternalPayment`. This is an explicitly named open branch in the model. If another direct permitted subtype is added to `Payment`, the compiler still requires a new `case` in the `switch`; if an implementation of `ExternalPayment` is added, the existing `case` already covers it.

This is useful when an application has several internal variants needing separate handling, alongside an extension point for external plugins or adapters. If you need to handle each partner implementation separately, keep that branch `sealed` and list the specific subtypes.

## 6. Guarded patterns do not cover an entire type on their own

A pattern with **when** matches only when both the type pattern and the guard condition are true. Because the condition can evaluate to false, a guarded pattern does not prove that the entire subtype has been handled.

For example, having only a high-value cash branch will not cover every `CashPayment`:

The examples below reuse `Payment`, `CashPayment`, and `CardPayment` declared in section 2.

~~~java
class GuardedPaymentDescription {
    static String describe(Payment payment) {
        return switch (payment) {
            case CashPayment cash when cash.amount() >= 100_000 ->
                    "High-value cash transaction";
            case CardPayment card ->
                    "Card payment";
            case null -> "No transaction";
        };
    }
}
~~~

The `switch` above is not exhaustive because a `CashPayment` with `amount` less than `100_000` does not match the guarded `case`. Add an unguarded pattern for the remainder:

~~~java
class GuardedPaymentDescription {
    static String describe(Payment payment) {
        return switch (payment) {
            case CashPayment cash when cash.amount() >= 100_000 ->
                    "High-value cash transaction";
            case CashPayment cash ->
                    "Standard cash transaction";
            case CardPayment card ->
                    "Card payment";
            case null -> "No transaction";
        };
    }
}
~~~

The unguarded `case` for `CashPayment` covers the values that did not satisfy the preceding guard. Similarly, if you use multiple guards for the same permitted subtype, include a final unguarded branch or another way to cover all remaining cases.

## 7. Avoiding broad patterns shadowing specific patterns

A pattern `switch` checks label order and reports an error if a label cannot be matched because an earlier label already covers it. For example, a pattern for the parent type `Payment` placed before `CashPayment` causes the subsequent `CashPayment` case to be dominated:

~~~java
sealed interface Payment permits CashPayment, CardPayment {
}

record CashPayment(long amount) implements Payment {
}

record CardPayment(String lastFourDigits) implements Payment {
}

class InvalidPaymentOrder {
    // Invalid: Payment covers every CashPayment.
    static String invalidOrder(Payment payment) {
        return switch (payment) {
            case Payment any -> "Some payment";
            case CashPayment cash -> "Cash";
        };
    }
}
~~~

In a closed hierarchy, place specific cases per permitted subtype and use a parent-type pattern only when the intent is to combine the entire branch. Do not use a broad pattern in a way that accidentally eliminates the opportunity to detect variants needing separate handling.

## 8. Generic sealed hierarchies and type coverage

The compiler also considers the type arguments of the selector type. Therefore, a permitted subtype may be incompatible with the specific parameterized type handled by the `switch` and not require a `case` for that subtype.

~~~java
sealed interface Message<T> permits TextMessage, ValueMessage {
}

final class TextMessage implements Message<String> {
}

final class ValueMessage<T> implements Message<T> {
}

class MessageHandler {
    static int handle(Message<Integer> message) {
        return switch (message) {
            case ValueMessage<Integer> value -> 1;
        };
    }
}
~~~

`TextMessage` implements only `Message<String>`, so it cannot be a value of a selector of type `Message<Integer>`. `ValueMessage<Integer>` is the branch that can occur and is sufficient to cover this selector type. This example shows that the compiler does not merely count names in `permits`; it also checks generic compatibility.

Do not omit a `case` solely based on domain assumptions. Let the compiler confirm type coverage from the actual sealed and generic declarations. When type parameters or `implements` relationships change, the set of types that can appear in the `switch` also changes.

## 9. Changes to sealed hierarchies and MatchException

Exhaustiveness is determined at compile time. If a sealed hierarchy is changed and recompiled while the class containing an exhaustive `switch` is not recompiled, the program can receive a new subtype for which the old `switch` bytecode has no handling branch.

In Java 21, if a new permitted subtype appears at runtime and is not in the set of types the `switch` covered at compile time, the pattern `switch` can throw **java.lang.MatchException**. This situation can arise when parts of the hierarchy are compiled separately at different times. A `null` selector not handled by `case null` still throws `NullPointerException`; that is a separate case.

Safe workflow when changing the list of permitted subtypes:

1. Update the sealed root and declare the new subtype.
2. Locate the switches handling the sealed root or related sealed subtypes.
3. Add logic for the new variant in switches that need dedicated handling.
4. Recompile the modules containing the hierarchy and dependent switches in one consistent build.
5. Run tests for both the new subtype and existing branches.

Do not add `default` merely to make the build green when the hierarchy changes. Determine whether the new variant shares a policy with an existing branch or requires separate logic, then express that decision with a specific `case` or a pattern for an intentional `non-sealed` branch.

## 10. Checklist for designing a switch over a sealed hierarchy

- [ ] Sealed root explicitly declares its permitted subtypes.
- [ ] Each direct subtype is declared **final**, **sealed**, or **non-sealed**.
- [ ] Nested sealed branches are covered to the level required by business logic.
- [ ] Do not use **default** if you want the compiler to detect unhandled new permitted subtypes.
- [ ] Collapse a sealed branch into a parent-type pattern only when every variant in that branch genuinely shares the same handling.
- [ ] For a `non-sealed` branch, use a pattern for that `non-sealed` type to represent an intentional extension point.
- [ ] Guarded patterns have an unguarded branch covering the remaining values.
- [ ] Handle `null` separately if the selector can be `null`.
- [ ] Avoid placing a parent-type pattern before a subtype pattern, which causes dominance.
- [ ] Recompile dependent switches whenever the list of permitted subtypes changes.

## References

- [Java SE 21: Pattern Matching for switch Expressions and Statements](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html)
- [Java SE 21: Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/21/language/switch-expressions-and-statements.html)
- [Java SE 21: Sealed Classes](https://docs.oracle.com/en/java/javase/21/language/sealed-classes-and-interfaces.html)
- [Java SE 21 API: MatchException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/MatchException.html)
- [JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441)
- [JEP 409: Sealed Classes](https://openjdk.org/jeps/409)
