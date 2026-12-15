# Modeling Domain Data with Records and Sealed Interfaces

In Java 21, `record` and `sealed interface` work well together to model business domain data with a clear structure and a controlled set of variants. Records fit data values such as order IDs, money, order lines, and payment outcomes; sealed interfaces describe a finite set of states or outcomes such as payment approved, declined, or requiring manual review.

This lab builds a small order model. Data is protected through constructor validation and defensive copies; states are represented as separate records; and `switch` pattern matching handles every variant exhaustively. All features used are finalized in Java 21 and do not require enabling preview features.

## 1. Goals and Problem Statement

Suppose a store needs to model an order payment workflow. Each order has an ID, order lines, a total amount, and a status. The outcome from the payment gateway can be:

- Payment approved.
- Payment declined.
- Transaction requiring manual review.

The model must ensure:

1. Invalid data is rejected immediately when creating objects.
2. The list of order lines cannot be modified indirectly after creating an order.
3. Different currencies cannot be added together.
4. Payment status only transitions from awaiting payment to an appropriate final outcome or processing branch.
5. When a new outcome type is added, the compiler can help detect `switch` expressions that do not yet handle that variant.

## 2. Dividing Responsibilities Between Record and Sealed Interface

A `record` is a data type carrying the components declared in its header. The compiler generates the canonical constructor, accessors, `equals`, `hashCode`, and `toString`. Components are stored in `private final` fields; the record itself is `final` and cannot be subclassed.

A `sealed interface` restricts which types may directly implement it via a `permits` clause. Permitted subtypes must in turn be declared `final`, `sealed`, or `non-sealed`. Records are implicitly `final`, so they can implement a sealed interface without writing the `final` keyword.

| Domain Component | Appropriate Type | Reason |
|---|---|---|
| Order ID, payment ID | `record` | Small values with data-based equality |
| Money and order lines | `record` | Structured data requiring constructor invariants |
| Order draft | `record` | Groups order ID and an immutable list of order lines |
| Payment outcome | `sealed interface` + records | Finite set of outcomes, each variant carrying its own data |
| Order status | `sealed interface` + records | Explicit state modeling with exhaustiveness checking |
| Order | `record` | Groups current data and provides state transitions returning new objects |

Do not use a sealed interface for an extension point designed to be freely implemented by external plugins. Sealed hierarchies fit when the business domain actively controls the valid variants.

## 3. Designing Value Objects for IDs and Money

First, create the value objects. The example below places all nested types inside a single class so it can be compiled as one lab file. In a multi-module application, you can split each type into its own file according to your package structure.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.List;
import java.util.Objects;
import java.util.UUID;
import java.time.Instant;

public class OrderDomainLab {
    public record OrderId(UUID value) {
        public OrderId {
            Objects.requireNonNull(value, "value");
        }
    }

    public record PaymentId(String value) {
        public PaymentId {
            value = requireText(value, "value");
        }
    }

    public record Money(BigDecimal amount, Currency currency) {
        public Money {
            Objects.requireNonNull(amount, "amount");
            Objects.requireNonNull(currency, "currency");

            if (amount.signum() < 0) {
                throw new IllegalArgumentException("amount must not be negative");
            }

            int fractionDigits = currency.getDefaultFractionDigits();
            if (fractionDigits < 0) {
                throw new IllegalArgumentException("Unsupported currency precision");
            }

            try {
                amount = amount.setScale(fractionDigits, RoundingMode.UNNECESSARY);
            } catch (ArithmeticException e) {
                throw new IllegalArgumentException(
                        "amount has too many fractional digits for " + currency, e);
            }
        }

        public Money add(Money other) {
            Objects.requireNonNull(other, "other");
            if (!currency.equals(other.currency)) {
                throw new IllegalArgumentException("Currencies must match");
            }
            return new Money(amount.add(other.amount), currency);
        }

        public Money multiply(int quantity) {
            if (quantity < 0) {
                throw new IllegalArgumentException("quantity must not be negative");
            }
            return new Money(amount.multiply(BigDecimal.valueOf(quantity)), currency);
        }

        @Override
        public String toString() {
            return currency.getCurrencyCode() + " " + amount.toPlainString();
        }
    }

    private static String requireText(String value, String fieldName) {
        Objects.requireNonNull(value, fieldName);
        String normalized = value.trim();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(fieldName + " must not be blank");
        }
        return normalized;
    }
```

This is the opening part of `OrderDomainLab.java`. Keep the `OrderDomainLab` class open when combining the subsequent declarations: the records and sealed interfaces in sections 4–7 are nested types inside this class. Close the class with `}` after the `main` method in section 8.

`Money` normalizes scale according to the default fraction digits of `Currency`. For example, USD typically has two fractional digits, while JPY typically has zero fractional digits. `RoundingMode.UNNECESSARY` makes the constructor reject values that would require rounding rather than silently altering the amount.

This is a simple rule for the lab; real financial systems must define rounding policies, supported currencies, taxes, exchange rates, and precision according to business requirements. Do not use `double` to store monetary amounts that require exact arithmetic.

## 4. Modeling Order Lines and Order Drafts

An order line has a SKU, a quantity, and a unit price. An order draft holds the list of order lines and computes the total amount:

```java
public record OrderLine(String sku, int quantity, Money unitPrice) {
    public OrderLine {
        sku = requireText(sku, "sku");
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        Objects.requireNonNull(unitPrice, "unitPrice");
    }
}

public record OrderDraft(OrderId orderId, List<OrderLine> lines) {
    public OrderDraft {
        Objects.requireNonNull(orderId, "orderId");
        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));

        if (lines.isEmpty()) {
            throw new IllegalArgumentException("An order must contain at least one line");
        }

        Currency expectedCurrency = lines.get(0).unitPrice().currency();
        boolean mixedCurrencies = lines.stream()
                .anyMatch(line -> !expectedCurrency.equals(line.unitPrice().currency()));
        if (mixedCurrencies) {
            throw new IllegalArgumentException("All order lines must use the same currency");
        }
    }

    public Money total() {
        Currency currency = lines.get(0).unitPrice().currency();
        Money zero = new Money(BigDecimal.ZERO, currency);

        return lines.stream()
                .map(line -> line.unitPrice().multiply(line.quantity()))
                .reduce(zero, Money::add);
    }

    public Order create(Instant createdAt) {
        return new Order(orderId, total(), new AwaitingPayment(createdAt));
    }
}
```

Inside a compact constructor of a record, you can reassign component names such as `lines = List.copyOf(...)`. The reassigned value is stored in the corresponding field when the constructor finishes.

`List.copyOf` creates an unmodifiable snapshot of the input list and rejects `null` elements. This is a necessary defensive copy because a record only guarantees that the field reference is `final`; if the field points to an external mutable collection, the data inside could still change.

The `OrderLine` and `Money` elements in this example are also records containing immutable data. If a record component is another mutable object such as a `Date`, an array, or a nested collection, appropriate copying or wrapping is needed in both the constructor and accessors when deep immutability must be guaranteed.

## 5. Using a Sealed Interface for Payment Outcomes

Payment outcome has three variants. Each variant carries exactly the data needed for that case:

```java
public sealed interface PaymentOutcome
        permits PaymentApproved, PaymentDeclined, PaymentNeedsReview {
}

public record PaymentApproved(
        PaymentId paymentId,
        Money amount,
        Instant approvedAt) implements PaymentOutcome {
    public PaymentApproved {
        Objects.requireNonNull(paymentId, "paymentId");
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(approvedAt, "approvedAt");
    }
}

public record PaymentDeclined(
        String code,
        String reason,
        Instant declinedAt) implements PaymentOutcome {
    public PaymentDeclined {
        code = requireText(code, "code");
        reason = requireText(reason, "reason");
        Objects.requireNonNull(declinedAt, "declinedAt");
    }
}

public record PaymentNeedsReview(
        String caseId,
        Instant requestedAt) implements PaymentOutcome {
    public PaymentNeedsReview {
        caseId = requireText(caseId, "caseId");
        Objects.requireNonNull(requestedAt, "requestedAt");
    }
}
```

There is no need for a single record containing many nullable fields such as `paymentId`, `declineReason`, and `reviewCaseId`. That approach permits invalid combinations, such as having both a payment ID and a decline reason at the same time. A sealed hierarchy expresses each outcome as its own type, and each record's constructor checks the invariants of that variant.

## 6. Using a Sealed Interface to Model Order Status

Order status can also be represented as separate records:

```java
public sealed interface OrderStatus
        permits AwaitingPayment, Paid, PaymentRejected, ManualReview {
}

public record AwaitingPayment(Instant since) implements OrderStatus {
    public AwaitingPayment {
        Objects.requireNonNull(since, "since");
    }
}

public record Paid(PaymentId paymentId, Instant paidAt) implements OrderStatus {
    public Paid {
        Objects.requireNonNull(paymentId, "paymentId");
        Objects.requireNonNull(paidAt, "paidAt");
    }
}

public record PaymentRejected(String code, String reason, Instant rejectedAt)
        implements OrderStatus {
    public PaymentRejected {
        code = requireText(code, "code");
        reason = requireText(reason, "reason");
        Objects.requireNonNull(rejectedAt, "rejectedAt");
    }
}

public record ManualReview(String caseId, Instant requestedAt) implements OrderStatus {
    public ManualReview {
        caseId = requireText(caseId, "caseId");
        Objects.requireNonNull(requestedAt, "requestedAt");
    }
}
```

An `enum` is also appropriate if statuses are just fixed labels without per-state data. Here, `Paid` needs a payment ID and timestamp, `PaymentRejected` needs a rejection code and reason, and `ManualReview` needs a case ID. A sealed interface lets each status hold exactly its own data.

## 7. Building Order and Transitioning State with Pattern Switch

`Order` is a record combining the identifier, total amount, and status. The `apply` method takes a payment outcome and returns a new `Order`:

```java
public record Order(OrderId id, Money total, OrderStatus status) {
    public Order {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(total, "total");
        Objects.requireNonNull(status, "status");
    }

    public Order apply(PaymentOutcome outcome) {
        Objects.requireNonNull(outcome, "outcome");

        if (!(status instanceof AwaitingPayment)) {
            throw new IllegalStateException("Payment result can only be applied once");
        }

        return switch (outcome) {
            case PaymentApproved approved -> {
                if (!total.equals(approved.amount())) {
                    throw new IllegalArgumentException("Approved amount does not match order total");
                }
                yield new Order(id, total,
                        new Paid(approved.paymentId(), approved.approvedAt()));
            }
            case PaymentDeclined declined -> new Order(id, total,
                    new PaymentRejected(
                            declined.code(), declined.reason(), declined.declinedAt()));
            case PaymentNeedsReview review -> new Order(id, total,
                    new ManualReview(review.caseId(), review.requestedAt()));
        };
    }

    public String statusLabel() {
        return switch (status) {
            case AwaitingPayment pending -> "Awaiting payment";
            case Paid paid -> "Paid: " + paid.paymentId().value();
            case PaymentRejected rejected -> "Rejected: " + rejected.code();
            case ManualReview review -> "Review: " + review.caseId();
        };
    }
}
```

Notable points:

- `switch` pattern matching recognizes the concrete type and binds the corresponding pattern variable.
- Because `PaymentOutcome` and `OrderStatus` are sealed hierarchies, the compiler knows the set of valid variants and can check that the switch expression is exhaustive.
- `yield` returns a value from a block inside a switch expression branch.
- `apply` creates a new record instead of mutating the status on the current object.
- Checking `AwaitingPayment` prevents a second payment outcome from overwriting an already processed status.

Pattern matching for switch is a finalized feature in Java 21 and does not require `--enable-preview`. If a new subtype is added to the `permits` list, exhaustive switches can fail compilation until the new subtype is handled.

## 8. Complete Runnable Program

Add `main` to the end of the `OrderDomainLab` class declared in section 3. The records and interfaces from the previous sections are nested types of that class, so they can be used directly:

```java
public static void main(String[] args) {
    Currency usd = Currency.getInstance("USD");

    OrderDraft draft = new OrderDraft(
            new OrderId(UUID.fromString("11111111-1111-1111-1111-111111111111")),
            List.of(
                    new OrderLine("BOOK-001", 2,
                            new Money(new BigDecimal("12.50"), usd)),
                    new OrderLine("PEN-002", 1,
                            new Money(new BigDecimal("5.00"), usd))));

    Order order = draft.create(Instant.parse("2026-01-10T10:00:00Z"));
    System.out.println("Order total: " + order.total());
    System.out.println("Initial status: " + order.statusLabel());

    PaymentOutcome payment = new PaymentApproved(
            new PaymentId("pay-001"),
            draft.total(),
            Instant.parse("2026-01-10T10:00:05Z"));

    Order paidOrder = order.apply(payment);
    System.out.println("Updated status: " + paidOrder.statusLabel());
    System.out.println("Original status: " + order.statusLabel());
}
}
```

Expected output:

```text
Order total: USD 30.00
Initial status: Awaiting payment
Updated status: Paid: pay-001
Original status: Awaiting payment
```

The original `order` still has status `AwaitingPayment`; `paidOrder` is a new value. This approach models state transitions using immutable data, reducing unintended mutations and making testing easier.

## 9. Compiling and Running on JDK 21

Save the entire example in `OrderDomainLab.java`, placing all nested records/interfaces and the `main` method inside the `OrderDomainLab` class, then run:

```shell
javac --release 21 OrderDomainLab.java
java OrderDomainLab
```

No preview flags are needed. `--release 21` verifies that the source uses syntax and APIs within the scope of Java 21. If your IDE or build tool uses a different JDK, check the actual toolchain and runtime before drawing conclusions about compatibility.

## 10. Writing Tests for Invariants and State Transitions

In addition to testing happy-path outcomes, you should test constructor invariants and invalid state transitions. The example below uses JUnit Jupiter; add the JUnit 5 dependency to test scope according to your project's build tool.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertNotSame;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Currency;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;

class OrderDomainLabTest {
    private final Currency usd = Currency.getInstance("USD");

    @Test
    void draftMakesDefensiveCopyOfLines() {
        var source = new ArrayList<>(List.of(
                new OrderDomainLab.OrderLine("BOOK-001", 1,
                        new OrderDomainLab.Money(new BigDecimal("10.00"), usd))));

        var draft = new OrderDomainLab.OrderDraft(
                new OrderDomainLab.OrderId(UUID.randomUUID()), source);

        source.clear();

        assertEquals(1, draft.lines().size());
        assertThrows(UnsupportedOperationException.class,
                () -> draft.lines().clear());
    }

    @Test
    void draftRejectsMixedCurrencies() {
        var usdLine = new OrderDomainLab.OrderLine("BOOK", 1,
                new OrderDomainLab.Money(new BigDecimal("10.00"), usd));
        var jpyLine = new OrderDomainLab.OrderLine("PEN", 1,
                new OrderDomainLab.Money(new BigDecimal("100"), Currency.getInstance("JPY")));

        assertThrows(IllegalArgumentException.class,
                () -> new OrderDomainLab.OrderDraft(
                        new OrderDomainLab.OrderId(UUID.randomUUID()),
                        List.of(usdLine, jpyLine)));
    }

    @Test
    void approvedPaymentCreatesNewPaidOrder() {
        var draft = new OrderDomainLab.OrderDraft(
                new OrderDomainLab.OrderId(UUID.randomUUID()),
                List.of(new OrderDomainLab.OrderLine("BOOK", 1,
                        new OrderDomainLab.Money(new BigDecimal("12.00"), usd))));
        var original = draft.create(Instant.parse("2026-01-10T10:00:00Z"));
        var outcome = new OrderDomainLab.PaymentApproved(
                new OrderDomainLab.PaymentId("pay-001"), draft.total(),
                Instant.parse("2026-01-10T10:00:05Z"));

        var updated = original.apply(outcome);

        assertNotSame(original, updated);
        assertEquals("Awaiting payment", original.statusLabel());
        assertEquals("Paid: pay-001", updated.statusLabel());
    }

    @Test
    void orderRejectsSecondPaymentResult() {
        var draft = new OrderDomainLab.OrderDraft(
                new OrderDomainLab.OrderId(UUID.randomUUID()),
                List.of(new OrderDomainLab.OrderLine("BOOK", 1,
                        new OrderDomainLab.Money(new BigDecimal("12.00"), usd))));
        var order = draft.create(Instant.parse("2026-01-10T10:00:00Z"));
        var approved = new OrderDomainLab.PaymentApproved(
                new OrderDomainLab.PaymentId("pay-001"), draft.total(),
                Instant.parse("2026-01-10T10:00:05Z"));
        var paid = order.apply(approved);

        assertThrows(IllegalStateException.class,
                () -> paid.apply(approved));
    }
}
```

These tests verify defensive copying, currency rules, state transitions returning new objects, and preventing a second payment result from being applied. You can expand tests for invalid amounts, invalid quantities, blank strings, and each declined or review variant.

## 11. Extending the Model and Preserving Invariants

As you continue developing, define invariants at the right boundaries:

- `Money` validates amount and currency; never allow cross-currency addition to slip through.
- `OrderLine` validates SKU and quantity.
- `OrderDraft` validates a non-empty list, copies the list, and ensures a single consistent currency.
- `PaymentOutcome` validates required data for each variant.
- `Order.apply` validates the current status and the approved amount.
- State transition methods return new objects so callers can persist the new version explicitly.

If the domain adds statuses such as `Cancelled`, `Refunded`, or `PartiallyPaid`, decide whether each belongs in `OrderStatus` or should be a separate domain event. Do not add a subtype merely to represent a nullable value or a boolean flag; each subtype should represent a business-meaningful state with clear invariants.

For data stored in a database or sent over an API, records do not automatically become a persistence schema or wire format. Use explicit mappers/serializers and versioning. Sealed hierarchies also need care when deserializing data: allow only valid subtypes and do not trust class names supplied by external input.

## 12. Limitations to Remember

| Characteristic | Design Consequence |
|---|---|
| Records are final | Do not use a record as a base class for inheritance |
| Records are only shallowly immutable | Mutable components require defensive copies or immutable types |
| Record equality is component-based | With `BigDecimal`, different scales can affect `equals`; normalize beforehand if required by business rules |
| Sealed hierarchies restrict subtypes | Suitable for closed domains; unsuitable as open extension points for arbitrary plugins |
| Exhaustive pattern switch depends on the subtype set | Adding a subtype may require updating switches |
| Constructor validation only protects at object creation | Does not replace authorization, transaction, or API-boundary validation |
| Records do not define validation/serialization policies automatically | Must explicitly define invariants and storage/wire formats |

In the example, `Money` normalizes scale by currency so record equality aligns better with accepted data. For complex domains, you may need a dedicated monetary abstraction or a proven domain library.

## 13. Extension Exercises

1. Add `PaymentRefunded` to `OrderStatus`, containing `PaymentId`, refund amount, and refund timestamp. Update `statusLabel()` and observe how the compiler requires handling the new subtype.
2. Add a `Cancelled` status and clearly define which states are allowed to transition to cancelled.
3. Enhance `OrderLine` with a discount while ensuring the total amount is never negative.
4. Write tests for `PaymentDeclined` and `PaymentNeedsReview`.
5. Add a mapper converting `Order` to a response DTO without exposing internal domain details.
6. Try passing a mutable list to `OrderDraft`, mutate the original list, and verify the draft object remains unchanged.
7. Create a record containing an array, observe that a `final` reference does not make the array immutable, and add defensive copies in both the constructor and accessor.

## 14. Lab Completion Checklist

- Use records for value objects and data structures with clear invariants.
- Use compact constructors to validate and normalize components.
- Copy mutable collections using `List.copyOf` or an appropriate mechanism.
- Do not use `double` for monetary values requiring decimal precision.
- Use sealed interfaces for controlled sets of business variants.
- Each subtype carries the required data instead of bundling many nullable fields into one shared record.
- Use pattern switch to handle all variants and take advantage of exhaustiveness checking.
- Perform state transitions by returning new objects rather than mutating old data unintentionally.
- Test invariants, defensive copies, happy paths, and invalid transitions.
- Compile with `--release 21`; no preview flags are required for the features in this lab.
- Define persistence, serialization, authorization, and transaction rules separately when integrating the model into an application.

This lab combined records to represent validated immutable data with sealed interfaces to model a finite set of outcomes and states. Pattern matching for switch enables handling each variant clearly while letting the compiler verify exhaustiveness. This provides a solid foundation for building Java 21 domain models that are easy to test, reduce invalid states, and evolve in a controlled way.
