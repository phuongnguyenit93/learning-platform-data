# Domain Modeling and Valid States

A program can pass Java's type checks and still hold objects that make no sense in the business domain: an order marked shipped yet unpaid, a date range whose end date precedes its start date, a negative product quantity, or a confirmed booking lacking a confirmation code. Such objects are often the source of bugs that surface late, in a component far removed from where the data was created.

In the **Correctness** chapter of **CODE_QUALITY_FUNDAMENTALS**, domain modeling helps turn business requirements into verifiable and maintainable constraints. This is part of the broader goal: understanding the properties that determine how **reliable, understandable, and easy to change** source code is. When data types and state transitions accurately reflect the domain, code becomes easier to read, bugs are caught earlier, and changes have clear points of control.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a value that is **valid in Java's type system** from one that is **valid in the business domain**.
2. State an object's **invariants** and **state-transition** rules.
3. Use value objects, validating constructors, and state-representing types to restrict invalid states.
4. Distinguish constraints enforceable inside a single object from constraints requiring a database or transaction.
5. Design tests capable of proving domain behavior, especially at boundaries.

## 1. What Is a Domain?

A **domain** is the set of concepts, rules, and relationships that software must handle in a specific area: room booking, retail, warehousing, accounting, or classroom management.

For example, in a booking system, the business domain includes concepts such as:

- **Stay:** check-in date and check-out date.
- **Guest count:** number of guests occupying the room, subject to policy limits.
- **Booking:** a request associated with a stay and a guest count.
- **Booking state:** draft, confirmed, cancelled.
- **State transitions:** confirming a draft or cancelling a confirmed booking, per the example's policy.

A domain model is how the program represents those concepts and rules through data, types, operations, and constraints. The model may live in Java classes, value objects, domain services, and persistence constraints; it does not necessarily require a complex framework or architecture.

### Type-Safe Does Not Mean Domain-Valid

Consider a simple data class:

```java
record Booking(
        String id,
        LocalDate checkIn,
        LocalDate checkOut,
        int guests,
        boolean confirmed,
        String confirmationCode
) {}
```

Assume `java.time.LocalDate` is imported. Both objects below can be constructed with the record's default constructor, even though they violate common business rules:

```java
new Booking("B-01", LocalDate.of(2026, 12, 10),
        LocalDate.of(2026, 12, 9), -2, true, null);

new Booking("B-02", LocalDate.of(2026, 12, 10),
        LocalDate.of(2026, 12, 12), 2, false, "CONF-999");
```

In the first object, the check-out date precedes the check-in date, the guest count is negative, and the booking is marked confirmed without a confirmation code. In the second object, `confirmed` is `false` yet a confirmation code is present. Java accepts both because `int`, `boolean`, `String`, and `LocalDate` only describe **technical types**, not full **domain semantics**.

A good model must also answer: **What valid states exist, what conditions produce them, and which operations are allowed to transition between them?**

## 2. Defining Valid States with Invariants

An **invariant** is a condition that must hold whenever an object or system is considered to be in a valid state. For an immutable object, conditions are typically enforced at initialization and preserved thereafter because fields cannot be mutated.

In the booking example, we agree on several **illustrative** rules:

| Rule ID | Invariant or Condition | Verification Scope |
| --- | --- | --- |
| I1 | Check-out date must be **after** check-in date. | A single stay. |
| I2 | Guest count must be between **1 and 8**, inclusive. | A single guest-count value. |
| I3 | Booking identifier must be non-blank. | A single booking. |
| I4 | A **confirmed** booking must have a non-blank confirmation code. | A confirmed state. |
| I5 | A **cancelled** booking must have a non-blank cancellation reason. | A cancelled state. |
| I6 | Two confirmed bookings must not hold the same room for overlapping date ranges. | Collection of bookings, rooms, and persisted data. |

I1–I5 can be protected when creating the relevant objects. I6 requires observing **multiple objects and system state**, so it cannot be guaranteed solely by a single record's constructor.

> The `1..8` limit, confirmation code requirement, and cancellation rule here are **assumed contracts for learning**. Real systems must confirm these with business stakeholders rather than treating them as universal hotel rules.

### Common Categories of Constraints

| Category | Example | Typical Representation |
| --- | --- | --- |
| Single value | Positive quantity, non-empty email. | Value object, validated in constructor. |
| Relationship between fields | End date after start date. | Constructor/factory validating multiple fields together. |
| State-dependent field combinations | Confirmed requires a confirmation code. | Distinct state types, or conditional constraints. |
| Lifecycle | Only confirm drafts; do not re-confirm cancelled bookings. | Explicit state-transition methods. |
| System-wide | No overselling stock, no double-booking rooms. | Transactions, concurrency control, storage constraints. |

Categorizing constraints helps place each rule in the right spot. Validating dates in a `Stay` type benefits every place that reuses a stay. Checking room availability requires data-store state and can change over time.

## 3. Making Invalid Data Hard to Represent

Whenever a method accepts an independent pair of `LocalDate` values, developers can forget to check date order. Instead of repeating the check in every function, create a type representing a **valid stay**.

```java
import java.time.LocalDate;
import java.util.Objects;

record Stay(LocalDate checkIn, LocalDate checkOut) {
    public Stay {
        Objects.requireNonNull(checkIn, "checkIn");
        Objects.requireNonNull(checkOut, "checkOut");
        if (!checkOut.isAfter(checkIn)) {
            throw new IllegalArgumentException(
                    "Check-out must be after check-in");
        }
    }
}
```

When external code receives a `Stay` constructed via this constructor, it can rely on `checkOut.isAfter(checkIn)` without re-checking it in every method.

Similarly, represent guest count with a meaningful type:

```java
record GuestCount(int value) {
    public GuestCount {
        if (value < 1 || value > 8) {
            throw new IllegalArgumentException(
                    "Guest count must be between 1 and 8");
        }
    }
}
```

This is stronger than an `int` parameter named `guests`: the compiler distinguishes `GuestCount` from money, nights, or room counts, and the constructor enforces the **valid range**. However, the data type does not validate whether the 8-guest policy is still current; that remains the responsibility of the business requirements.

### Value Objects vs. Entities

Do not confuse two common roles in a model:

- **Value object:** defined by its value, such as `Stay(10/12, 12/12)` or `GuestCount(2)`. Java `record` works well for many immutable value types.
- **Entity:** has continuous identity over time—for example, booking `B-123` remains the same booking when transitioning from draft to confirmed. Two data snapshots of the same identifier are not two different entities.

When choosing a `record` to represent an entity's state, remember that **a record's `equals` compares all components**, rather than automatically expressing entity identity by ID. The model must distinguish business identity from data-record equality.

## 4. Representing States with Distinct Types

The initial model used `boolean confirmed` and `String confirmationCode`. That allows several representable yet meaningless combinations. For example:

| `confirmed` | `confirmationCode` | Meaning |
| --- | --- | --- |
| `false` | `null` | Valid draft per example. |
| `true` | `"CONF-123"` | Valid confirmed booking. |
| `true` | `null` | Invalid: missing confirmation code. |
| `false` | `"CONF-123"` | Invalid: contradictory state and data. |

Adding `cancelled` and `cancelReason` multiplies the flag/field combinations further. Two common approaches exist:

1. Keep a single object with an `enum Status` and validate **all field combinations** against status in the constructor and every update operation.
2. Use **distinct data types per state** so each variant holds only fields meaningful for that state.

The first approach remains reasonable for small domains with few conditional fields. When states carry different datasets, the second approach makes rules immediately visible to readers and restricts many nonsensical states directly in program structure.

### A Java 17 Data-Guarded Model

The example below uses Java 17 `record` and `sealed interface`. The illustrative policy is: only a **draft** can be confirmed, and only a **confirmed booking** can be cancelled. Each variant stores only data truly meaningful to it.

```java
import java.time.LocalDate;
import java.util.Objects;

record Stay(LocalDate checkIn, LocalDate checkOut) {
    public Stay {
        Objects.requireNonNull(checkIn, "checkIn");
        Objects.requireNonNull(checkOut, "checkOut");
        if (!checkOut.isAfter(checkIn)) {
            throw new IllegalArgumentException(
                    "Check-out must be after check-in");
        }
    }
}

record GuestCount(int value) {
    public GuestCount {
        if (value < 1 || value > 8) {
            throw new IllegalArgumentException(
                    "Guest count must be between 1 and 8");
        }
    }
}

record BookingDetails(String id, Stay stay, GuestCount guests) {
    public BookingDetails {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Booking ID is required");
        }
        Objects.requireNonNull(stay, "stay");
        Objects.requireNonNull(guests, "guests");
    }
}

sealed interface BookingState permits Draft, Confirmed, Cancelled {}

record Draft(BookingDetails details) implements BookingState {
    public Draft {
        Objects.requireNonNull(details, "details");
    }

    public Confirmed confirm(String confirmationCode) {
        return new Confirmed(details, confirmationCode);
    }
}

record Confirmed(
        BookingDetails details,
        String confirmationCode) implements BookingState {
    public Confirmed {
        Objects.requireNonNull(details, "details");
        if (confirmationCode == null || confirmationCode.isBlank()) {
            throw new IllegalArgumentException(
                    "Confirmation code is required");
        }
    }

    public Cancelled cancel(String reason) {
        return new Cancelled(details, reason);
    }
}

record Cancelled(
        BookingDetails details,
        String reason) implements BookingState {
    public Cancelled {
        Objects.requireNonNull(details, "details");
        if (reason == null || reason.isBlank()) {
            throw new IllegalArgumentException(
                    "Cancellation reason is required");
        }
    }
}
```

Usage example:

```java
BookingDetails details = new BookingDetails(
        "B-123",
        new Stay(LocalDate.of(2026, 12, 10),
                 LocalDate.of(2026, 12, 12)),
        new GuestCount(2));

Draft draft = new Draft(details);
Confirmed confirmed = draft.confirm("CONF-123");
Cancelled cancelled = confirmed.cancel("Guest changed plans");
```

The records in this example are **immutable with respect to their declared components**; `Stay`, `GuestCount`, and `BookingDetails` are also immutable types, so constituent data cannot be altered via setters. If a component is a collection or mutable object, defensive copying such as `List.copyOf(...)` and element validation are needed to protect true immutability.

With this modeling approach:

- `Draft` cannot carry a conflicting `confirmationCode`.
- `Confirmed` always has a non-blank confirmation code when constructed normally.
- `Cancelled` always carries a non-blank cancellation reason.
- `confirm` is exposed on `Draft`, while `cancel` is exposed on `Confirmed`. API callers see the intended state transitions.
- `sealed interface` restricts the permitted implementing types, helping readers and the compiler know which state variants can appear.

**Limitation to understand accurately:** the constructors of `Confirmed` and `Cancelled` in the example can still be called directly from code with access. Therefore, this model **protects the data structure of each state**, but **does not yet guarantee that every object passed through the proper transition history**. If transition history and authorization are mandatory rules, encapsulate state creation within an **aggregate** or domain service, restrict constructor/factory visibility, and verify permissions, data version, and history inside a persistence transaction.

### Illustrative State-Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Confirmed: confirm(code)
    Confirmed --> Cancelled: cancel(reason)
```

The diagram is a **lifecycle contract**, not an exhaustive list of transitions a real system must necessarily have. If the business allows cancelling a draft, re-confirming, or refunding after cancellation, the diagram, related types/behaviors, and tests must all be updated together.

## 5. Object Creation Boundaries: Where to Validate?

Input from JSON, forms, message queues, or databases is **raw data**. A processing pipeline may include these steps:

```text
JSON / Request DTO / Message
            |
            v
Format validation and type conversion
            |
            v
Create Stay, GuestCount, BookingDetails
   (establish local invariants)
            |
            v
Execute domain operations: confirm, cancel
   (check lifecycle rules)
            |
            v
Transaction with data store and external systems
   (check cross-object constraints)
```

Responsibility layers can coordinate as follows:

| Layer / Boundary | Should Be Responsible For |
| --- | --- |
| Input Adapter / DTO | Parsing input, checking formats, converting dates/times, providing API-appropriate error messages. |
| Domain Constructor / Factory | Preventing nonsensical values: inverted date ranges, out-of-bounds guest counts, states missing required data. |
| Domain Method / Application Service | Deciding which operation is permitted given current state and caller permissions. |
| Repository / Transaction / DB | Enforcing rules requiring current state across multiple objects and atomic updates. |

These defensive layers may intentionally repeat certain checks, yet the **source of rule definition** should be clear. For instance, an adapter checks date errors to return user-friendly messages, while the `Stay` constructor still protects the invariant everywhere a `Stay` is created, even when data does not arrive over HTTP.

With `Objects.requireNonNull`, Java throws `NullPointerException`; for the domain conditions in the example, the program throws `IllegalArgumentException`. An API contract can map both into an input error with a stable code and message. Internal exception types should not accidentally leak as a public communication format.

## 6. System-Wide Valid State: The Double-Booking Problem

Suppose two requests simultaneously try to book room **P-101** for the interval `[10/12, 12/12)`. The brackets `[` and `)` represent an interval **inclusive of check-in and exclusive of check-out**. This representation allows one guest to check out on 12/12 and another guest to check in on the same day, if business rules permit.

Both requests may read “P-101 is available,” and then both confirm. Each `Confirmed` object satisfies I1–I5, yet together they violate I6: **one room is held by two overlapping stays**.

Two intervals `[aStart, aEnd)` and `[bStart, bEnd)` overlap when:

```text
aStart < bEnd  AND  bStart < aEnd
```

This condition must be evaluated against the relevant intervals and room within **a single consistency-preserving mechanism**. Implementation options include transactional locking, appropriate isolation levels, optimistic versioning/concurrency with safe retry, or database-enforced non-overlapping exclusion constraints. Choose the solution based on database engine, storage model, and required guarantees.

Key point: a **check availability then insert booking** flow without concurrency control creates a *race condition*, even when all date comparison functions are correct. Additionally, if confirming calls a payment service or sends notifications, separate contracts are needed for retries and deduplication.

## 7. Testing Against Invariants and State Transitions

Tests should derive expectations from the conditions confirmed in the model. The JUnit 5 example below focuses on **boundary**, **constraint-violation**, and **state-transition** scenarios.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class BookingModelTest {
    private static Stay stay(int startDay, int endDay) {
        return new Stay(
                LocalDate.of(2026, 12, startDay),
                LocalDate.of(2026, 12, endDay));
    }

    @Test
    void stayRequiresCheckoutAfterCheckin() {
        assertThrows(IllegalArgumentException.class,
                () -> stay(10, 10));
        assertThrows(IllegalArgumentException.class,
                () -> stay(12, 10));
        assertEquals(stay(10, 11),
                new Stay(LocalDate.of(2026, 12, 10),
                         LocalDate.of(2026, 12, 11)));
    }

    @Test
    void guestCountAcceptsBothBoundaries() {
        assertEquals(1, new GuestCount(1).value());
        assertEquals(8, new GuestCount(8).value());
        assertThrows(IllegalArgumentException.class,
                () -> new GuestCount(0));
        assertThrows(IllegalArgumentException.class,
                () -> new GuestCount(9));
    }

    @Test
    void confirmationRequiresCodeAndPreservesDetails() {
        BookingDetails details = new BookingDetails(
                "B-123", stay(10, 12), new GuestCount(2));
        Draft draft = new Draft(details);

        assertThrows(IllegalArgumentException.class,
                () -> draft.confirm(" "));

        Confirmed confirmed = draft.confirm("CONF-123");
        assertEquals(details, confirmed.details());
        assertEquals("CONF-123", confirmed.confirmationCode());
    }

    @Test
    void cancellationRequiresReason() {
        BookingDetails details = new BookingDetails(
                "B-123", stay(10, 12), new GuestCount(2));
        Confirmed confirmed = new Draft(details).confirm("CONF-123");

        assertThrows(IllegalArgumentException.class,
                () -> confirmed.cancel(""));

        Cancelled cancelled = confirmed.cancel("Guest changed plans");
        assertEquals(details, cancelled.details());
    }
}
```

These tests verify I1–I5 and normal state transitions. I6 alone **cannot be proven solely with unit tests on records**; it requires integration tests with persistence, including two concurrent booking requests for the same room.

### Boundary Value Matrix

| Rule | Valid | Invalid |
| --- | --- | --- |
| Stay | 10/12 → 11/12 | 10/12 → 10/12; 12/12 → 10/12 |
| Guest count `1..8` | 1 and 8 | 0 and 9 |
| Booking ID | `"B-123"` | `null`, `""`, `"  "` |
| Confirmation | `Draft.confirm("C-123")` | `Draft.confirm("  ")` |
| Cancellation | `Confirmed.cancel("Changed plans")` | `Confirmed.cancel("")` |
| Room hold | Two adjacent, non-overlapping stays | Two overlapping stays on the same room |

For invariants spanning many values, **property-based testing** can be added. For instance, for every date pair `start`, `end` where `end.isAfter(start)`, creating `Stay(start, end)` must succeed; for all other pairs, the constructor must reject. Property-based testing broadens test data coverage, though it still depends on specifying the invariant accurately.

## 8. Common Design Pitfalls

### Using Primitives for Every Meaning

Parameters `int count`, `int guests`, `int days` can be accidentally swapped while still compiling cleanly. A type like `GuestCount` clarifies meaning and centralizes validation rules. You do not need a custom type for every variable; create one when a domain concept has clear semantics and invariants worth protecting.

### Using Multiple Interdependent Boolean Flags

Flags like `paid`, `shipped`, `cancelled` easily permit combinations such as “shipped and cancelled yet unpaid” that the business forbids. Consider `enum`, distinct state types, and explicit transition methods appropriate to domain complexity.

### Validating Only at the UI or Controller

Data can arrive from jobs, batch imports, queues, tests, or other components. If an invariant is checked only on one HTTP route, other paths can still construct invalid objects. Enforce local invariants at object construction and use boundary layers to provide suitable error experiences.

### Making Objects Mutable Without Preserving Invariants

A class exposing `setCheckOut(...)` independently can leave a stay invalid when the end date is moved before the start date. Prefer **domain-atomic** mutation operations such as `reschedule(newStay)` and expose the result only once all conditions pass.

### Treating Every Constraint as a Constructor Check

A constructor does not know whether someone else is holding the same room simultaneously, or whether data changed since the last read. Cross-object, cross-transaction rules require appropriate system-level consistency mechanisms.

### Assuming Type Structure Guarantees the Entire Business Process

A `sealed interface` restricts the set of variants; constructors block missing or conflicting data within a variant. Transition authorization, history, authentication, room limits, and external events must still be protected in the appropriate layers.

## 9. Workflow for Modeling a New Requirement

1. **Read the requirement in business language.** List entities, values, states, operations, and ambiguous terms. For example: does “confirmed” mean room held, paid, or both?
2. **Write testable invariants.** Specify scope, units, inclusive or exclusive bounds, and behavior for invalid inputs.
3. **Separate local conditions from system-wide conditions.** Independent immutable values should be guarded in data types; conditions needing shared state must have transactional mechanisms.
4. **Choose the representation.** Use `record`, class, `enum`, `sealed interface`, and factories as appropriate; the goal is to make rules obvious and hard to bypass.
5. **Design state-specific operations.** Each operation must state input state, target state, possible errors, and side effects.
6. **Write tests from the contract.** Include happy paths, invalid cases, exact boundaries, and concurrency cases for cross-object constraints.
7. **When business rules change, update the model and tests together.** A new rule like “maximum 6 guests” affects the `GuestCount` constructor, boundary tests, and API docs. A new state like “refunded” affects the state-transition diagram and multiple handling branches.

## 10. Self-Check Questions

**Question 1.** Why can `record Booking(int guests)` still hold an invalid state even though `guests` has type `int`?

*Hint:* `int` only constrains values to 32-bit integers; it cannot itself express the business rule “1 to 8 guests.” Range validation is needed in a constructor or factory.

**Question 2.** Does `sealed interface BookingState` prevent creating `Confirmed` directly without going through `Draft.confirm`?

*Hint:* No. `sealed` only restricts which types may implement the interface. To enforce a transition flow, you must control state creation points and history/versioning in the domain or transaction.

**Question 3.** Two bookings for the same room have individually valid objects, yet their stay dates overlap. Which invariant was violated and where should it be protected?

*Hint:* Cross-object condition I6 was violated. It must be protected at the persistence/transaction layer with concurrency control, alongside validating stay values.

**Question 4.** When changing the guest limit from 8 to 6, why is updating only the error message in the controller insufficient?

*Hint:* The rule is an invariant of `GuestCount`, applying to every entry path and every instantiation. You must update the domain validation source, boundary tests, API contract, and related rules.

## Key Takeaways

- **Valid in Java's type system** does not mean **valid in the business domain**. A proper model must reflect the domain's constraints and relationships.
- **Local invariants** should be checked on value creation or mutation; **system-wide invariants** require transactions and appropriate concurrency protection.
- **Value objects**, validating constructors, `record`, `enum`, and `sealed interface` are tools for expressing meaning and restricting states. They support correctness but do not replace confirming requirements.
- A good model exposes only operations meaningful to the current state, has clear error rules, and includes tests verified against requirements.

**Key design question:** “Is it possible to construct an object that the program accepts, yet the business considers meaningless?” If the answer is yes, consider whether the missing constraint belongs in a data type, constructor, state transition, or transaction.
