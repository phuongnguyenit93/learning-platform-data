# Representing Data to Reduce Invalid States

A software bug sometimes begins very early, right in how the data is designed. If a payment record has three flags—**paid**, **refunded**, and **cancelled**—the program can represent a case where all three flags are true, even though the business process forbids it. From there, every method has to check a multitude of combinations, and a single missed branch can lead to an incorrect refund, a wrong notification, or inconsistent persisted data.

In the **Data and State** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, choosing how to represent data is a key part of keeping source code **reliable, understandable, and easy to change**. A good design helps readers know what can happen, prevents meaningless values from being created where possible, and concentrates checks for the remaining constraints at the right boundaries.

Guiding principle:

> Design data types so that invalid states are hard to create, easy to detect, or, where possible, impossible to represent with that type.

This is a design goal, not a promise that the system will never contain bad data. Correctness also depends on input validation, transactions, concurrency handling, storage, and rules that change over time.

## 1. What Is an Invalid State?

**State** is the set of facts describing the current situation of an object or process. An **invalid state** is a combination of facts that violates the rules the system has committed to uphold.

Examples:

| Object | Valid state | Invalid state |
| --- | --- | --- |
| Order line | Valid item code, positive quantity, non-negative unit price | Quantity of -3 or empty item code |
| Payment | Pending; paid with a transaction ID; refunded with refund details | Refunded without original transaction information |
| Delivery | Home delivery with an address; store pickup with a store ID | Store pickup selected, but only a home delivery address is present |
| Inventory | Reserved quantity does not exceed available stock, per warehouse rules | Two concurrent requests both reserve beyond available stock |
| Session | Authenticated with a verified identity | Authenticated flag is true, but there is no identity |

Some constraints depend only on **a single value**, such as quantity must be greater than 0. Some constraints involve **multiple fields**, such as a paid order must have a transaction ID. Others depend on **history or external data**, such as a seat not already having been booked by someone else.

These three kinds of constraints require different protections; you should not expect changing Java types alone to solve every business problem.

### 1.1. Data Invariants

An **invariant** is a condition that must hold true at times defined by the contract. For a value object, an invariant typically must hold **immediately after construction** and throughout the object's lifetime.

For example, if **OrderLine** represents an order line with a sold quantity, it might require:

- Product code is non-null and does not contain only whitespace.
- Quantity is greater than 0.
- Unit price in VND is non-negative.
- Multiplying the unit price by the quantity does not overflow the numeric type.

An invariant differs from a **temporary requirement**. For instance, "orders are completed before 5 PM" may be a processing target, whereas "order line quantity is non-negative" is a data constraint. You must distinguish what needs to always hold from what only needs to hold at a specific step.

## 2. Independent Boolean Flags Easily Create Meaningless Combinations

Suppose a payment workflow allows only four states:

1. **PENDING:** not yet paid.
2. **PAID:** paid successfully.
3. **REFUNDED:** fully refunded after payment.
4. **CANCELLED:** cancelled while still awaiting payment.

Rules in this example: a cancelled payment must not transition to paid; only a successful payment can be refunded. Partial refund workflows are outside the scope of this example.

A commonly seen representation is:

~~~java
public final class PaymentFlags {
    public boolean paid;
    public boolean refunded;
    public boolean cancelled;
}
~~~

Three independent flags can produce **2 × 2 × 2 = 8 combinations**. Yet under the contract above, only four combinations have meaning:

| paid | refunded | cancelled | Interpretation |
| --- | --- | --- | --- |
| false | false | false | PENDING |
| true | false | false | PAID |
| true | true | false | REFUNDED |
| false | false | true | CANCELLED |
| false | true | false | Cannot refund when not yet paid |
| false | true | true | Both cancelled and refunded when not yet paid |
| true | false | true | Both paid and cancelled |
| true | true | true | Paid, refunded, and cancelled all at once |

Beyond invalid combinations, state is also prone to **partial updates**:

~~~java
payment.paid = true;
payment.refunded = true;
// If the code stops here or another thread also writes cancelled,
// every reader has to infer the combination of flags on its own.
~~~

Mutating an individual flag does not express *a complete business state transition*. Different methods may interpret inconsistent combinations in different ways.

### 2.1. When an Enum Is Enough

If only a status label is needed, an **enum** eliminates invalid Boolean combinations:

~~~java
public enum PaymentStatus {
    PENDING,
    PAID,
    REFUNDED,
    CANCELLED
}
~~~

Then a payment has only **one** of the four states, instead of three flags that can contradict each other. An enum also supports clear **switch** statements.

However, an enum **does not guarantee the accompanying data for each state**. An object with:

~~~java
PaymentStatus status;
String paymentId;
String refundId;
~~~

can still have **status = REFUNDED** with **refundId = null** if there are no additional constraints. An enum is a simple first step, not a universal answer for every case.

## 3. Representing Choices with Variants That Carry Their Own Data

When each state requires different data, you can use a **sum type**: an object belongs to **one of the variants**, and each variant carries only the appropriate data.

Java 17 provides **sealed interfaces** and **records** to express this case fairly directly:

~~~java
import java.time.Instant;
import java.util.Objects;

public sealed interface PaymentState
        permits PaymentState.Pending,
                PaymentState.Paid,
                PaymentState.Refunded,
                PaymentState.Cancelled {

    record Pending() implements PaymentState {}

    record Paid(String paymentId, Instant paidAt)
            implements PaymentState {
        public Paid {
            requireText(paymentId, "paymentId");
            Objects.requireNonNull(paidAt, "paidAt");
        }
    }

    record Refunded(String paymentId, String refundId,
                    Instant refundedAt) implements PaymentState {
        public Refunded {
            requireText(paymentId, "paymentId");
            requireText(refundId, "refundId");
            Objects.requireNonNull(refundedAt, "refundedAt");
        }
    }

    record Cancelled(String reason) implements PaymentState {
        public Cancelled {
            requireText(reason, "reason");
        }
    }

    private static void requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is blank");
        }
    }
}
~~~

In this example:

- **Pending** has no payment ID because payment has not occurred.
- **Paid** always carries a valid payment ID and payment timestamp enforced by constructor validation.
- **Refunded** carries the original transaction ID, refund ID, and refund timestamp.
- **Cancelled** has a cancellation reason; it does not contain fields belonging to the paid state.
- **sealed** restricts the variants implementing **PaymentState** at the type definition site.

This makes handling each case clearer:

~~~java
public String describePayment(PaymentState state) {
    return switch (state) {
        case PaymentState.Pending ignored -> "Unpaid";
        case PaymentState.Paid paid ->
                "Paid: " + paid.paymentId();
        case PaymentState.Refunded refunded ->
                "Refunded: " + refunded.refundId();
        case PaymentState.Cancelled cancelled ->
                "Cancelled: " + cancelled.reason();
    };
}
~~~

The **switch pattern matching** example above uses official syntax from **Java 21**. If a project runs on Java 17, you can handle the variants using **instanceof** or another appropriate mechanism; the sealed interface and record definitions above are still Java 17 constructs.

**Important limitation:** callers can still directly create **new PaymentState.Refunded(...)** without ever creating **Paid**, if the constructors are public as shown above. The data types eliminate many invalid field combinations, but **state transition history** needs to be controlled where business rules are managed. In addition, storage formats or serialization libraries must map each variant accurately and validate data at the input boundary.

## 4. State Transitions Are a Separate Rule

Representing a single valid state is not enough: you also need to ensure **transitions from the old state to the new state** are valid.

For the payment contract under consideration:

| Current state | Event | Next state | Valid? |
| --- | --- | --- | --- |
| PENDING | Payment succeeded | PAID | Yes |
| PENDING | Cancel | CANCELLED | Yes |
| PAID | Full refund | REFUNDED | Yes |
| PAID | Cancel as unpaid order | CANCELLED | No |
| CANCELLED | Payment succeeded | PAID | No |
| REFUNDED | Refund again | REFUNDED | No, under this example's contract |

We can place the state transitions in a dedicated component:

~~~java
import java.time.Instant;
import java.util.Objects;

public final class PaymentTransitions {
    private PaymentTransitions() {}

    public static PaymentState markPaid(
            PaymentState current, String paymentId, Instant paidAt) {
        Objects.requireNonNull(current, "current");
        if (!(current instanceof PaymentState.Pending)) {
            throw new IllegalStateException(
                    "Only pending payments may be paid");
        }
        return new PaymentState.Paid(paymentId, paidAt);
    }

    public static PaymentState refund(
            PaymentState current, String refundId, Instant refundedAt) {
        Objects.requireNonNull(current, "current");
        if (!(current instanceof PaymentState.Paid paid)) {
            throw new IllegalStateException(
                    "Only paid payments may be refunded");
        }
        return new PaymentState.Refunded(
                paid.paymentId(), refundId, refundedAt);
    }

    public static PaymentState cancel(
            PaymentState current, String reason) {
        Objects.requireNonNull(current, "current");
        if (!(current instanceof PaymentState.Pending)) {
            throw new IllegalStateException(
                    "Only pending payments may be cancelled");
        }
        return new PaymentState.Cancelled(reason);
    }
}
~~~

These methods create a **new state** instead of mutating multiple flags on the same object. Within the scope of a pure computation, if a precondition is invalid, an exception is thrown and no new state is returned.

When placed in a real system, at least two more issues must still be addressed:

1. **Competing state transitions:** two requests both reading PENDING can concurrently produce PAID and CANCELLED. Transactions, locks, versioning, or conditional updates on write are needed so only one valid outcome is committed.
2. **External side effects:** calling a payment gateway or issuing a refund is an action that may occur before or after the DB state is updated. You need retry mechanisms, reconciliation, idempotency, and intermediate state management according to business rules.

A good type model makes rules **visible and easy to test**, but it does not by itself provide atomicity for the whole system.

## 5. Value Objects Prevent Meaningless Values at Construction Time

Not every problem needs a sealed interface. For constraints belonging to **a single value or a tightly coupled group of values**, a **value object** whose constructor checks invariants is often simple and effective.

### 5.1. Order Line Example

~~~java
public record OrderLine(
        String sku,
        long unitPriceVnd,
        int quantity) {

    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is blank");
        }
        if (unitPriceVnd < 0) {
            throw new IllegalArgumentException("Negative price");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }

        // Verify that the line total can be represented as a long.
        Math.multiplyExact(unitPriceVnd, quantity);
    }

    public long totalVnd() {
        return Math.multiplyExact(unitPriceVnd, quantity);
    }
}
~~~

With this approach:

- It is impossible to create an **OrderLine** with quantity 0 or negative through the defined constructor.
- Blank SKU codes are rejected as soon as data enters the domain.
- A price and quantity combination that overflows **long** is detected early.
- Record fields are **final**, and `String` and primitive types provide no methods for in-place mutation.

Conversely, using three public mutable fields forces every call site to re-check them, and a method could change quantity from 1 to -1 after the object is constructed.

In this example, a unit price of 0 is accepted because there may be promotional or free items. If actual policy requires a positive unit price, the constructor constraint must change accordingly. **Valid data must come from the business contract, not the programmer's personal preference.**

### 5.2. Collection Invariants and Defensive Copying

A record containing a **List** is not necessarily immutable:

~~~java
public record UnsafeDraft(java.util.List<OrderLine> lines) {}
~~~

External code can modify the list passed in after creating the record, causing the contents of **UnsafeDraft** to change without going through any checks.

A tighter design example:

~~~java
import java.util.List;
import java.util.Objects;

public record OrderDraft(List<OrderLine> lines) {
    public OrderDraft {
        Objects.requireNonNull(lines, "lines");
        lines = List.copyOf(lines);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Empty order");
        }

        long total = 0L;
        for (OrderLine line : lines) {
            total = Math.addExact(total, line.totalVnd());
        }
    }

    public long totalVnd() {
        long total = 0L;
        for (OrderLine line : lines) {
            total = Math.addExact(total, line.totalVnd());
        }
        return total;
    }
}
~~~

**List.copyOf** creates or reuses a list that **cannot be modified by add/remove/replace operations**, while also rejecting null elements. With **OrderLine** being an immutable value as in this example, this copy prevents indirect mutation through the original list. The constructor also prevents empty orders and totals exceeding the representable range of `long`.

What matters is **deep immutability**: if elements inside the List are mutable objects, **List.copyOf** does not automatically copy those elements. In that case, you may need immutable element values, defensive copies of each element, or a clear ownership contract.

## 6. Optional Data: Do Not Let Meaningless Fields Coexist

Suppose an application supports two fulfillment methods:

- **Home delivery:** must have a delivery address.
- **Store pickup:** must have a store ID.

A structure like the following creates many invalid combinations:

~~~java
public record DeliveryRequest(
        boolean pickup,
        String storeId,
        String address) {}
~~~

With **pickup = true**, both address and store ID can be null; with **pickup = false**, both can be present at once. Readers have to remember which field is meaningful depending on the flag.

This can be represented as two variants:

~~~java
public sealed interface DeliveryMethod
        permits DeliveryMethod.HomeDelivery,
                DeliveryMethod.StorePickup {

    record HomeDelivery(ShippingAddress address)
            implements DeliveryMethod {
        public HomeDelivery {
            java.util.Objects.requireNonNull(address, "address");
        }
    }

    record StorePickup(String storeId)
            implements DeliveryMethod {
        public StorePickup {
            if (storeId == null || storeId.isBlank()) {
                throw new IllegalArgumentException("Store ID is blank");
            }
        }
    }
}

record ShippingAddress(String street, String city) {
    public ShippingAddress {
        if (street == null || street.isBlank()
                || city == null || city.isBlank()) {
            throw new IllegalArgumentException("Invalid shipping address");
        }
    }
}
~~~

From this, readers know:

- **HomeDelivery** always carries a validated **ShippingAddress**.
- **StorePickup** always carries a non-blank store ID.
- There is no longer a meaningless **address** field on the store pickup variant.

If **StorePickup** must use an actual active store, checking that requires information from the data store. A **non-blank String** type only guarantees syntactic validity; it does not prove that the store ID exists.

### 6.1. When to Use Optional, Nullable, or Variant Types?

| Case | Usually appropriate representation | Notes |
| --- | --- | --- |
| A query may not find an object | **Optional&lt;T&gt;** in the API return type, if consistent with conventions | Callers must handle the absent case |
| A field can be independently absent and is genuinely valid | Nullable/Optional type with a clear contract, or a meaningful representative value | Avoid assigning ambiguous meanings to null |
| Two options require different fields | **sealed interface** and variant records | Reduces unrelated field combinations |
| A small set of values with no distinct per-value data | **enum** | Simpler than building a large type hierarchy |
| Unvalidated data from JSON or forms | Input DTO with validation/mapping | Do not treat an unvalidated DTO as a valid domain object |

Do not turn every nullable field into a complex hierarchy. The goal is to **eliminate business-meaningful invalid states**, while keeping the design easy enough to use and maintain.

## 7. From External Data to Valid Objects

Data from HTTP, JSON, databases, CSV files, or message brokers may have missing fields, wrong types, stale values, or contradictions. Therefore, a **validation boundary** is usually needed before passing data into business processing.

~~~text
JSON / Form / DB row
       |
       v
Read and decode data
       |
       v
Validate and map
       |
       v
Domain object preserving local invariants
       |
       v
Compute / transition state / orchestrate
       |
       v
Persist state with constraints and concurrency controls
~~~

For example, a DTO may hold unvalidated values:

~~~java
public record OrderLineRequest(
        String sku,
        Long unitPriceVnd,
        Integer quantity) {}

public final class OrderLineMapper {
    public OrderLine toDomain(OrderLineRequest request) {
        if (request == null
                || request.unitPriceVnd() == null
                || request.quantity() == null) {
            throw new IllegalArgumentException("Missing order line data");
        }

        return new OrderLine(
                request.sku(),
                request.unitPriceVnd(),
                request.quantity());
    }
}
~~~

The DTO uses boxed types **Long/Integer** to express fields that may be missing in the input data. After conversion, **OrderLine** validates the domain invariants. Mapping should also translate errors into appropriate API responses at the transport layer instead of exposing unnecessary internal details.

**APIs are not the only boundary:** when reading DB records written by older software versions, fetching data from a cache, or consuming events, you still need to account for invariants and data compatibility.

### 7.1. Do Not Rely on Only One Layer of Validation

A well-validated constructor does not replace all other mechanisms:

- **Data types and constructors** protect an object in memory.
- **Boundary validation** provides clear input error messages and rejects unsuitable data.
- **Database constraints** help prevent certain invalid records even when multiple applications write concurrently, such as NOT NULL, CHECK, UNIQUE, and foreign keys where supported by the DBMS.
- **Transactions and concurrency control** protect constraints spanning multiple records or competing state transitions.
- **Cross-system business checks** confirm things local data types cannot know, such as payment capture ability or actual inventory availability.

For example, the constraint **quantity > 0** can appear both in the **OrderLine** constructor and as a CHECK constraint on the storage column. These are two layers of protection for different boundaries, not pointless duplication of the same check.

## 8. A Good State Model Does Not Replace Update Consistency

Suppose two tasks read the same record in the **PENDING** state:

~~~text
Task A: read PENDING ----> create Paid ------> write Paid
Task B: read PENDING ----> create Cancelled -> write Cancelled
~~~

Both **Paid** and **Cancelled** are individually valid values. However, if both tasks concurrently execute side effects and one overwrites the other's state, the result can violate business history.

One strategy is a **conditional update** based on status and version:

~~~sql
UPDATE payments
SET status = 'PAID',
    version = version + 1
WHERE id = :payment_id
  AND status = 'PENDING'
  AND version = :expected_version;
~~~

If the **number of updated rows is 0**, you must handle the conflict or changed state; you must not assume success. This statement only illustrates the update condition: a real system also needs to update accompanying payment fields, choose transaction boundaries, define indexes, order side effects, and decide how to recover when outcomes outside the DB are uncertain.

For data that multiple processes can modify, having an immutable record object in Java **does not automatically prevent overwrites** in the database. You must combine the data model with a consistent update contract.

## 9. Testing Invariants and State Transitions

When data types are designed to reduce invalid states, tests should demonstrate two groups of behaviors:

1. **Valid values can be created and used properly.**
2. **Invalid values or state transitions are rejected at the defined boundary.**

Example with JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class DataModelTest {
    @Test
    void acceptsValidOrderLine() {
        OrderLine line = new OrderLine("BOOK-1", 50_000L, 2);
        assertEquals(100_000L, line.totalVnd());
    }

    @Test
    void rejectsInvalidQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> new OrderLine("BOOK-1", 50_000L, 0));
    }

    @Test
    void rejectsArithmeticOverflow() {
        assertThrows(ArithmeticException.class,
                () -> new OrderLine("BOOK-1", Long.MAX_VALUE, 2));
    }

    @Test
    void copiedLinesCannotBeChangedViaOriginalList() {
        List<OrderLine> mutable = new ArrayList<>();
        mutable.add(new OrderLine("BOOK-1", 50_000L, 2));
        OrderDraft draft = new OrderDraft(mutable);

        mutable.clear();

        assertEquals(1, draft.lines().size());
        assertThrows(UnsupportedOperationException.class,
                () -> draft.lines().clear());
    }

    @Test
    void onlyPendingPaymentCanBePaid() {
        Instant now = Instant.parse("2026-01-01T00:00:00Z");
        PaymentState paid = PaymentTransitions.markPaid(
                new PaymentState.Pending(), "PAY-1", now);

        assertInstanceOf(PaymentState.Paid.class, paid);
        assertThrows(IllegalStateException.class,
                () -> PaymentTransitions.markPaid(paid, "PAY-2", now));
    }

    @Test
    void refundCarriesOriginalPaymentId() {
        Instant now = Instant.parse("2026-01-01T00:00:00Z");
        PaymentState paid =
                new PaymentState.Paid("PAY-1", now);

        PaymentState refunded =
                PaymentTransitions.refund(paid, "REF-1", now);

        PaymentState.Refunded result =
                assertInstanceOf(PaymentState.Refunded.class, refunded);
        assertEquals("PAY-1", result.paymentId());
        assertEquals("REF-1", result.refundId());
    }
}
~~~

These tests verify values, list immutability, and state transition rules in memory. They **do not verify** that real payment capture happens only once, that DB writes are free of race conditions, or that events are delivered exactly once. Those behaviors require integration testing and consistent design at external boundaries.

### 9.1. Property-Based Testing

For large value domains, in addition to typical cases, you can think in terms of **properties that must always hold**:

- Every successfully created **OrderLine** has **quantity > 0** and **unitPriceVnd >= 0**.
- The total of **OrderDraft** equals the sum of **OrderLine.totalVnd()** if the constructor succeeds without numeric overflow.
- After transitioning from **Pending** to **Paid**, the resulting state always carries a valid payment ID.
- From the **Cancelled** state, every **markPaid** call under the current policy must be rejected.
- After creating **OrderDraft**, modifying the source list does not alter the lines in the draft.

You can use generative testing (*property-based testing*) to exercise many combinations and check these properties, though deliberate boundary cases and an accurate understanding of the contract are still needed.

## 10. Trade-offs to Weigh

| Approach | Benefits | Costs or limitations |
| --- | --- | --- |
| Replacing multiple flags with an enum | Easy to understand, fewer contradictory combinations | Cannot carry state-specific data |
| Using sealed types and records | Expresses variants and required fields clearly | Increases number of types; requires proper serialization/deserialization |
| Validating in constructors | Errors are detected as soon as objects are created | Must handle legacy data; mapping may require extra effort |
| Using immutable values | Prevents state mutation after validation | May require creating copies when making changes |
| Defensive copying | Prevents indirect mutation through collections | Memory and copying overhead; does not automatically provide deep immutability |
| DB constraints and versioning | Protects data against concurrent writes | Adds conflict handling, migrations, and transaction design |

Do not create a complex type hierarchy for a task with two simple values, nor cram multiple distinct business states into a single type full of optional fields just to reduce the class count.

The **right granularity threshold** is determined by how many invalid cases could arise, how severe they are if they happen, how often rules change, and the team's ability to read and test the code.

## 11. Common Misconceptions

**"Having an enum guarantees every state is valid."** An enum prevents status values outside the declared set, but it does not automatically validate accompanying data or transition validity.

**"Records are always immutable."** Record fields are final, but referenced elements can still be mutable objects. Lists or arrays inside a record require attention to reference sharing.

**"Because the constructor validates, DB constraints aren't needed."** Multiple write paths, multiple processes, or legacy data may bypass the same constructor. DB constraints protect the storage boundary.

**"If the current value is valid, its history must be valid."** A Refunded object with all required IDs can still be instantiated directly without a prior payment. Controlling transitions and persistence handles history.

**"Wrapping nulls in Optional solves everything."** Optional clarifies possible absence in some APIs, but if fields depend on each other's meaning, invalid combinations can still exist. In that case, model the variants.

**"Rejecting as many values as possible is best."** Overly strict constraints can cause the system to reject valid business cases. For instance, a promotional item with a price of 0 may still be valid; do not arbitrarily require unit price > 0.

**"In-memory immutability guarantees safe concurrent updates."** Two processes can compute two valid states from the same stale data; the database must coordinate updates and handle conflicts according to the contract.

## 12. Process for Designing Data to Reduce Invalid States

When designing a new object or improving an old structure, you can follow these steps:

1. **List valid cases:** Discuss with domain experts which states can actually occur, including intermediate states.
2. **Write down invariants:** Which fields are required, what numeric bounds are valid, and which conditions span two or more fields?
3. **Find representable invalid combinations:** Can independent flags, nullable fields, default values, or redundant data create meaningless states?
4. **Choose the smallest sufficiently clear structure:** Primitives with validation, value objects, enums, or sealed variants depending on the rules.
5. **Construct objects through validation boundaries:** Constructors, factories, mappers, and validation from DTOs or persisted data.
6. **Protect shared state:** Consider immutability, defensive copying, collection ownership, and mutable data.
7. **Define state transitions:** Who may change state, from what to what, and what happens when a request is invalid?
8. **Protect persisted state:** Use constraints, transactions, concurrency control, and error handling as needed.
9. **Test invalid and boundary values:** Do not just verify the happy path; prove the object rejects meaningless states.
10. **Evaluate usability cost:** Do the data types make the code faster for readers to understand and less risky to modify when rules change?

The ultimate goal is to **shift part of the checking work from every call site to where data is created**, while still keeping context-dependent checks at appropriate boundaries.

## 13. Practice Scenario

A course enrollment management system has the following object:

~~~java
public class Enrollment {
    public boolean approved;
    public boolean cancelled;
    public String approvalCode;
    public String cancellationReason;
}
~~~

Business rules:

- New enrollments start in the **pending** state.
- An **approved** enrollment requires a non-blank approval code.
- A **cancelled** enrollment requires a non-blank cancellation reason.
- An enrollment cannot be both approved and cancelled; only pending enrollments can be approved or cancelled.

Answer for yourself:

1. What invalid combinations can the current type represent?
2. Does simply replacing the two flags with an enum solve the problem of missing approval codes or cancellation reasons?
3. Propose data variants and the required fields for each variant.
4. Where should the rule "only pending enrollments can be approved or cancelled" be placed?
5. If two staff members approve and cancel the same enrollment at the same time, what mechanism is needed beyond Java data structures?

**Reference notes:** You can design **Pending**, **Approved(approvalCode)**, and **Cancelled(reason)**, checking for non-blank strings when creating each variant. A transition function accepts only **Pending** for approval or cancellation operations. If data is stored in a DB, conditional updates or versioning/transactions are needed to prevent two competing decisions from both being confirmed. When changing the structure, you must also check how legacy data is migrated and how API inputs with missing fields are handled.

## 14. Key Takeaways

- An **invalid state** is data or a combination of data that violates business rules; how data is represented can dramatically increase or decrease the number of invalid cases.
- **Enums** suit a simple set of states; **sealed interfaces and records** are useful when each state needs its own data.
- **Value objects with validation** and **immutable data** help uphold invariants from object creation, avoiding repeated checks at call sites.
- **Valid state** and **valid state transitions** are two different things; history, concurrency, and side effects still require appropriate control mechanisms.
- A good model combines **data types, validation boundaries, storage constraints, and tests** so that code is easy to understand and less prone to invalid states as it grows.
