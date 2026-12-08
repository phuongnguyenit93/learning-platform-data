# Preserving Cross-Field Invariants

A Java class can validate every field individually and still allow creating a business-invalid object: `discount` is non-negative yet greater than `subtotal`; an invoice has status `PAID` yet lacks a payment timestamp; a check-out date is valid yet precedes the check-in date. These bugs occur because **validity lies not in each field independently, but in the relationship across fields**.

In the **Data and State** chapter of **CODE_QUALITY_FUNDAMENTALS**, this lesson focuses on identifying, expressing, and protecting **cross-field invariants**. This is a core part of understanding the properties that make source code **reliable, understandable, and easy to change**: readers can look at the types and operations to know what constitutes a valid object, while maintainers can change state without accidentally breaking business rules.

## Learning Objectives

After this lesson, you can:

1. Distinguish **single-field** validation from **cross-field relationship** validation.
2. Express invariants using concrete rules, state tables, and testable conditions.
3. Recognize the risks of multiple setters, duplicated derived data, and partial updates.
4. Use constructors, factories, state-transition methods, and immutable objects in Java to preserve invariants.
5. Distinguish in-memory invariant protection from database constraints and concurrent transactions.
6. Design tests for boundary values, state combinations, and invalid state transitions.

## 1. What Is an Object's Invariant?

An **invariant** is a condition that must hold true in every state published as valid for an object or system. For instance, if business rules forbid a negative balance, the condition `balance >= 0` must hold after every completed operation.

For a single field, checking is usually fairly direct:

```java
if (subtotalCents < 0) {
    throw new IllegalArgumentException("Subtotal must be non-negative");
}
```

However, some rules make sense only when examining **multiple fields together**:

```text
0 <= discountCents <= subtotalCents

payableCents = subtotalCents - discountCents

status == PAID
    => issuedAt != null
       AND paidAt != null
       AND paidAt >= issuedAt
```

If `discountCents >= 0` and `subtotalCents >= 0` are checked separately, an object with `subtotalCents = 100_000` and `discountCents = 150_000` still slips through. Both fields are valid individually, yet their **combination** is invalid.

Another example is a lodging stay:

```java
record Stay(java.time.LocalDate checkIn,
            java.time.LocalDate checkOut) {
    public Stay {
        java.util.Objects.requireNonNull(checkIn);
        java.util.Objects.requireNonNull(checkOut);
        if (!checkOut.isAfter(checkIn)) {
            throw new IllegalArgumentException(
                    "Check-out must be after check-in");
        }
    }
}
```

Both dates may be valid `LocalDate` values, yet the rule `checkOut.isAfter(checkIn)` can only be checked by evaluating both values together.

### Three Common Invariant Scopes

| Scope | Example | Where typically enforced |
| --- | --- | --- |
| **Single field** | `quantity > 0`, non-blank `email`. | Value object, constructor, input validation. |
| **Multiple fields of one object** | Discount does not exceed subtotal; `PAID` status requires payment timestamp. | Constructor/factory, state-changing operations, DB `CHECK`. |
| **Multiple objects or records** | Total tickets sold does not exceed capacity; each voucher code is used at most once. | Transactions, locks/unique constraints, concurrency control. |

This lesson focuses on the second scope while marking the boundary with the third, so you do not assume a single constructor can protect the entire system.

## 2. Turning Requirements into Testable Rules

Consider an invoice with the following information:

- `subtotalCents`: total amount before discount, in the smallest currency unit of the chosen currency in this example.
- `discountCents`: discount amount.
- `status`: `DRAFT`, `ISSUED`, or `PAID`.
- `issuedAt`: issuance timestamp.
- `paidAt`: payment timestamp.

To focus on invariants, we **assume the example's business contract** as follows: amounts are non-negative; discount does not exceed subtotal; only draft invoices can have their discount modified; an invoice must be issued before being marked paid; timestamps use `Instant`, and payment must not occur before issuance. These are illustrative rules, **not default rules** for all accounting systems.

### Invariant Table

| Code | Condition that must hold | What happens if violated |
| --- | --- | --- |
| I1 | `id` is non-null and not blank. | Cannot identify which invoice to process. |
| I2 | `subtotalCents >= 0`. | Subtotal is invalid under the example contract. |
| I3 | `0 <= discountCents <= subtotalCents`. | Discount is negative or exceeds the subtotal. |
| I4 | `DRAFT`: `issuedAt == null` and `paidAt == null`. | A draft carries data belonging to another state. |
| I5 | `ISSUED`: `issuedAt != null` and `paidAt == null`. | Issued invoice lacks an issue timestamp or has an invalid payment timestamp. |
| I6 | `PAID`: both timestamps non-null and `paidAt >= issuedAt`. | Payment lacks a valid timeline. |
| I7 | Payable amount equals `subtotalCents - discountCents`. | Payable amount contradicts the invoice components. |

I3, I4, I5, I6, and I7 all involve **two or more fields**. Therefore, they cannot be fully protected if each setter looks only at its own field.

### Valid State Table

| `status` | `issuedAt` | `paidAt` | Valid per example? |
| --- | --- | --- | --- |
| `DRAFT` | `null` | `null` | Yes. |
| `DRAFT` | Present | `null` | No. |
| `ISSUED` | Present | `null` | Yes. |
| `ISSUED` | Present | Present | No. |
| `PAID` | Present | Present, not before `issuedAt` | Yes. |
| `PAID` | `null` | Present | No. |
| `PAID` | Present | Present before `issuedAt` | No. |

This table serves as both developer documentation and a source for building a test suite. It also helps spot **underspecified states**: if the business supports cancelling an invoice or issuing refunds, corresponding timestamps and state transitions must be defined as well.

## 3. Why Do Independent Setters Easily Break Invariants?

A data class might be written like this:

```java
class MutableInvoice {
    long subtotalCents;
    long discountCents;
    long payableCents;
    String status;
    java.time.Instant issuedAt;
    java.time.Instant paidAt;

    void setSubtotalCents(long value) {
        if (value < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        this.subtotalCents = value;
    }

    void setDiscountCents(long value) {
        if (value < 0) {
            throw new IllegalArgumentException("Negative discount");
        }
        this.discountCents = value;
    }
}
```

The code above permits:

```java
MutableInvoice invoice = new MutableInvoice();
invoice.setSubtotalCents(100_000);
invoice.setDiscountCents(150_000); // Each setter accepts its argument.
```

Now `discountCents > subtotalCents`. The `payableCents` field also risks going stale because the setters do not update it. If `setStatus("PAID")` is added later, the object can also end up in the paid state without `issuedAt` and `paidAt`.

A common patch is adding cross-field checks inside each setter:

```java
void setDiscountCents(long value) {
    if (value < 0 || value > subtotalCents) {
        throw new IllegalArgumentException("Invalid discount");
    }
    discountCents = value;
}
```

This check blocks discounts above the current subtotal, yet introduces an **update-ordering** problem. For instance, to change `(subtotal=100, discount=80)` to `(subtotal=50, discount=40)`: if you lower subtotal first, the invariant temporarily breaks; when multiple fields are coupled, callers have to manually order setter calls. If another thread reads concurrently, the object can also be observed in a half-updated state.

**Practical rule:** if multiple fields form **one consistent unit**, provide **a single business-meaningful update operation** that validates the whole combination before publishing the new state. Do not force callers to coordinate a chain of setters without atomic guarantees.

## 4. Reducing the Number of Representable States

An important measure is avoiding storing values that can be reliably derived from other fields. For the payable amount:

```text
payableCents = subtotalCents - discountCents
```

If we simultaneously store `subtotalCents`, `discountCents`, **and** `payableCents` as three independently mutable values, we must maintain an extra invariant I7. Every time either of the first two changes, we risk forgetting to update the third.

Instead, we can store only the two components and **compute the derived value when needed**:

```java
long payableCents() {
    return subtotalCents - discountCents;
}
```

Within the value domain `0 <= discountCents <= subtotalCents <= Long.MAX_VALUE`, that subtraction cannot overflow `long`. If the business must support multiple currencies, complex taxes, or rounding rules, model the currency unit and corresponding calculations explicitly; never assume simple subtraction is always the final formula.

**Not storing derived data** is not always feasible. Sometimes a system must store the finalized total at transaction lock-in time even if catalog prices change later. In that case, the locked-in value is a **distinct business fact** with its own invariant contract, rather than an arbitrary cached calculation.

## 5. A Java 17 Model Preserving Cross-Field Invariants

Java `record`s suit representing an immutable value across declared components. The **compact constructor** lets you validate all fields together before the valid object finishes constructing. The example below can be placed in `Invoice.java` and uses Java 17.

```java
import java.time.Instant;
import java.util.Objects;

enum InvoiceStatus {
    DRAFT, ISSUED, PAID
}

public record Invoice(
        String id,
        long subtotalCents,
        long discountCents,
        InvoiceStatus status,
        Instant issuedAt,
        Instant paidAt) {

    public Invoice {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invoice ID is required");
        }
        if (subtotalCents < 0
                || discountCents < 0
                || discountCents > subtotalCents) {
            throw new IllegalArgumentException(
                    "Discount must be between 0 and subtotal");
        }
        Objects.requireNonNull(status, "status");

        switch (status) {
            case DRAFT -> {
                if (issuedAt != null || paidAt != null) {
                    throw new IllegalArgumentException(
                            "Draft cannot have issue or payment time");
                }
            }
            case ISSUED -> {
                if (issuedAt == null || paidAt != null) {
                    throw new IllegalArgumentException(
                            "Issued invoice requires issue time only");
                }
            }
            case PAID -> {
                if (issuedAt == null || paidAt == null
                        || paidAt.isBefore(issuedAt)) {
                    throw new IllegalArgumentException(
                            "Paid invoice has inconsistent times");
                }
            }
        }
    }

    public static Invoice draft(
            String id, long subtotalCents, long discountCents) {
        return new Invoice(id, subtotalCents, discountCents,
                InvoiceStatus.DRAFT, null, null);
    }

    public long payableCents() {
        return subtotalCents - discountCents;
    }

    public Invoice changeDiscount(long newDiscountCents) {
        if (status != InvoiceStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only draft invoices can change discount");
        }
        return draft(id, subtotalCents, newDiscountCents);
    }

    public Invoice issue(Instant at) {
        if (status != InvoiceStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only draft invoices can be issued");
        }
        return new Invoice(id, subtotalCents, discountCents,
                InvoiceStatus.ISSUED,
                Objects.requireNonNull(at, "at"), null);
    }

    public Invoice markPaid(Instant at) {
        if (status != InvoiceStatus.ISSUED) {
            throw new IllegalStateException(
                    "Only issued invoices can be paid");
        }
        return new Invoice(id, subtotalCents, discountCents,
                InvoiceStatus.PAID, issuedAt,
                Objects.requireNonNull(at, "at"));
    }
}
```

### What This Structure Protects

1. **Every constructor call must satisfy I1–I6.** For instance, you cannot construct `InvoiceStatus.PAID` with `paidAt == null` via this constructor.
2. **I7 needs no manual synchronization.** `payableCents()` is computed from two values already validated together.
3. **The old object is never left half-mutated.** `changeDiscount`, `issue`, and `markPaid` return a new record; if validation fails, the call throws an exception and the old object remains untouched.
4. **Actions have clear meaning.** `issue` and `markPaid` express state transitions; readers do not have to trace separate calls to `setStatus`, `setIssuedAt`, and `setPaidAt`.
5. **Timestamps are supplied by the caller.** This enables deterministic time testing instead of hiding `Instant.now()` inside domain rules.

### Usage Example

```java
import java.time.Instant;

Invoice draft = Invoice.draft("INV-42", 500_000, 75_000);
System.out.println(draft.payableCents()); // 425000

Instant issueTime = Instant.parse("2026-11-16T03:00:00Z");
Invoice issued = draft.issue(issueTime);

Instant paymentTime = Instant.parse("2026-11-16T03:05:00Z");
Invoice paid = issued.markPaid(paymentTime);

System.out.println(draft.status());  // DRAFT
System.out.println(issued.status()); // ISSUED
System.out.println(paid.status());   // PAID
```

Here three variables point to **three different state values**; `draft` does not mutate into `paid`. When persisting data, the application must update the current version in the repository under concurrency rules—do not assume that creating `paid` in memory means the database has saved the result.

### Limitations of the Model

Because `Invoice` is a `public record`, external code can still invoke the constructor directly and construct a `PAID` value with valid timestamps **without going through** `draft.issue(...).markPaid(...)`. The constructor protects **state validity** of a snapshot, whereas transition methods protect the **recommended operational workflow**. To enforce transition history application-wide, encapsulate state construction or enforce transitions inside an aggregate/application service and on database writes.

Furthermore, `record` does not automatically make all components immutable if it holds mutable collections or objects. For instance, a `List<LineItem>` must be defensively copied with `List.copyOf` upon creation, and `LineItem` itself must carry appropriate immutability rules.

## 6. Changing All Coupled State in One Operation

For mutable objects, invariants can still be upheld without converting the entire system to `record`. The key is **never publishing intermediate states** and validating all new data before applying it.

For example, a class capable of changing subtotal and discount should avoid two independent setters:

```java
final class InvoiceAmounts {
    private long subtotalCents;
    private long discountCents;

    InvoiceAmounts(long subtotalCents, long discountCents) {
        replaceAmounts(subtotalCents, discountCents);
    }

    synchronized void replaceAmounts(long newSubtotal, long newDiscount) {
        if (newSubtotal < 0 || newDiscount < 0
                || newDiscount > newSubtotal) {
            throw new IllegalArgumentException("Invalid amounts");
        }
        subtotalCents = newSubtotal;
        discountCents = newDiscount;
    }

    synchronized long payableCents() {
        return subtotalCents - discountCents;
    }
}
```

Both fields are validated as **one combination**, then updated inside a synchronized region. In this local example, both reads and writes use the same lock, so `payableCents()` never observes a half-finished update. If code adds an unsynchronized getter, leaks mutable references, or updates via another path, those guarantees break.

Another option is creating an **immutable value object** for the pair of amounts and swapping only **a single reference** to the new object inside the aggregate. The right approach depends on state sharing, performance needs, and concurrency policy. `synchronized` in one JVM also **does not protect** data stored in a database or across separate processes.

## 7. State and State Transitions Are Two Kinds of Rules

A `PAID` object with valid timestamps still does not prove the invoice actually passed through `ISSUED`. Distinguish:

| Rule type | Question | Example |
| --- | --- | --- |
| **State invariant** | Is the current data consistent? | `PAID` has `issuedAt`, `paidAt`, and proper chronological order. |
| **Operation precondition** | Which state is allowed to perform the action? | Only `DRAFT` can call `issue()`. |
| **Postcondition** | If the operation succeeds, what must the new state look like? | After `issue(at)`, `status == ISSUED` and `issuedAt == at`. |
| **History rule** | What event or sequence must have happened? | Before `PAID`, a valid payment transaction must exist. |

Illustrative lifecycle diagram:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> DRAFT: changeDiscount()
    DRAFT --> ISSUED: issue(at)
    ISSUED --> PAID: markPaid(at)
```

Under this example's contract, there is **no** transition `DRAFT → PAID` or `PAID → ISSUED`. If a real system allows voiding, refunding, or editing an invoice after issuance, modify the model and rules deliberately. Do not add a `setStatus(...)` method allowing arbitrary transitions just because it is faster to write.

In real payment systems, the `PAID` timestamp usually needs confirmation from a provider transaction and deduplication; calling `markPaid(at)` on a Java object only represents the **domain state transition**, not executing or verifying a payment.

## 8. Invariants at Data Boundaries: DTOs, JSON, and Persistence

Values can arrive from forms, JSON, message queues, CSVs, or databases. Example invoice update request:

```json
{
  "subtotalCents": 100000,
  "discountCents": 125000
}
```

Validating `subtotalCents >= 0` and `discountCents >= 0` separately at the API layer still lets this request slip through. A clear handling flow:

1. **Decode and check format:** is JSON the right numeric type, free of missing required fields, and within Java type bounds?
2. **Construct domain values:** use constructors/factories to validate the cross-field relationship.
3. **Check permissions and current state:** allow discount edits only on `DRAFT` invoices per contract.
4. **Persist atomically:** update state alongside data version, checking for concurrent conflicts.
5. **Map errors intentionally:** distinguish bad input, business violations, and update conflicts; do not let internal exception details accidentally become the API contract.

Validation annotations like `@NotNull` and `@PositiveOrZero` help with single-field checks, yet are **insufficient** for `discount <= subtotal` or `status/issuedAt/paidAt` combinations. You can use class-level validation, constructors, or domain services to express relationships depending on your architecture. Even when adapters validate, the domain should still enforce its invariants because data may arrive via paths other than HTTP.

### Risks in Partial Updates

A `PATCH` API might send only `discountCents`. Then the server must validate the new value **together with the currently stored fields** to know whether the post-update combination is valid. If each request is validated against a stale read while the DB update omits a version check, two concurrent edits can produce a final state neither user intended.

Never assume a `PATCH` editing one field is valid just because that field passes an individual validator. **Validity must be evaluated on the overall snapshot about to be saved**, with proper concurrency control.

## 9. Protecting Rules in the Database

Suppose multiple write paths exist: APIs, background jobs, imports, or multiple application instances running concurrently. Checking only in Java cannot prevent another path from writing bad state. For single-row invariants, a relational database can enforce `NOT NULL` and `CHECK`.

SQL example in PostgreSQL syntax:

```sql
CREATE TABLE invoices (
    id VARCHAR(80) PRIMARY KEY,
    subtotal_cents BIGINT NOT NULL
        CHECK (subtotal_cents >= 0),
    discount_cents BIGINT NOT NULL
        CHECK (discount_cents >= 0
               AND discount_cents <= subtotal_cents),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('DRAFT', 'ISSUED', 'PAID')),
    issued_at TIMESTAMPTZ,
    paid_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 0,
    CHECK (
        (status = 'DRAFT'
            AND issued_at IS NULL
            AND paid_at IS NULL)
        OR
        (status = 'ISSUED'
            AND issued_at IS NOT NULL
            AND paid_at IS NULL)
        OR
        (status = 'PAID'
            AND issued_at IS NOT NULL
            AND paid_at IS NOT NULL
            AND paid_at >= issued_at)
    )
);
```

These constraints check relationships between columns **within the same row**. They serve as a valuable last line of defense when some write path skips application validation.

If the final payable amount must be stored, consider a **computed/generated column** (if the DBMS supports it), or store a finalized value for a specific business reason. Avoid storing a manually updated `payable_cents` without a mechanism guaranteeing `payable_cents = subtotal_cents - discount_cents`.

### Conditional Updates to Protect State Transitions

A transaction marking an invoice paid can use a statement that **checks current state right inside the update**:

```sql
UPDATE invoices
SET status = 'PAID',
    paid_at = :payment_time,
    version = version + 1
WHERE id = :invoice_id
  AND status = 'ISSUED'
  AND issued_at <= :payment_time;
```

The application must inspect the affected row count. If 0, the invoice may not exist, may be in another state, or `payment_time` may be invalid; re-read to determine the business error and retry policy. Conditional updates ensure the transition check happens at write time, avoiding the gap where another transaction modifies state between check and write.

When you need to prevent **lost updates** between two operations editing invoice contents, use a `version` column for optimistic locking:

```sql
UPDATE invoices
SET subtotal_cents = :new_subtotal,
    discount_cents = :new_discount,
    version = version + 1
WHERE id = :invoice_id
  AND status = 'DRAFT'
  AND version = :expected_version;
```

`CHECK` continues protecting the amount combination; `version` detects whether someone else modified the row between read and write. The application must handle conflicts rather than silently overwriting or retrying indefinitely with stale data.

### Limits of Single-Row Constraints

A standard DB `CHECK` cannot verify rules like "sum of line items equals the invoice header amount" when line items reside in multiple rows or separate tables. Cross-record constraints require transaction design, locks, atomic queries/updates, DB-specific mechanisms, or reconciliation. **Do not infer from a Java record always being valid that the entire system is guaranteed consistent.**

## 10. Testing Invariants by Combinations and Boundaries

A strong test suite asks not only "can a valid invoice be created?", but also verifies **invalid combinations are rejected** and **failed operations do not corrupt prior state**.

JUnit 5 example for `Invoice` from section 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class InvoiceTest {
    private static final Instant ISSUED_AT =
            Instant.parse("2026-11-16T03:00:00Z");

    @Test
    void computesPayableFromValidComponents() {
        Invoice invoice = Invoice.draft("INV-42", 500_000, 75_000);
        assertEquals(425_000L, invoice.payableCents());
        assertEquals(InvoiceStatus.DRAFT, invoice.status());
    }

    @Test
    void acceptsBoundaryDiscountValues() {
        assertEquals(100L, Invoice.draft("A", 100, 0).payableCents());
        assertEquals(0L, Invoice.draft("B", 100, 100).payableCents());
        assertEquals(0L, Invoice.draft("C", 0, 0).payableCents());
    }

    @Test
    void rejectsCrossFieldAmountViolations() {
        assertThrows(IllegalArgumentException.class,
                () -> Invoice.draft("A", 100, 101));
        assertThrows(IllegalArgumentException.class,
                () -> Invoice.draft("B", 100, -1));
        assertThrows(IllegalArgumentException.class,
                () -> Invoice.draft("C", -1, 0));
    }

    @Test
    void rejectsInconsistentStateAndTimestamps() {
        assertThrows(IllegalArgumentException.class,
                () -> new Invoice("A", 100, 10,
                        InvoiceStatus.PAID, null, ISSUED_AT));
        assertThrows(IllegalArgumentException.class,
                () -> new Invoice("B", 100, 10,
                        InvoiceStatus.DRAFT, ISSUED_AT, null));
        assertThrows(IllegalArgumentException.class,
                () -> new Invoice("C", 100, 10,
                        InvoiceStatus.ISSUED, ISSUED_AT, ISSUED_AT));
    }

    @Test
    void transitionsPreserveInvariantAndOriginalSnapshot() {
        Invoice draft = Invoice.draft("INV-42", 100, 25);
        Invoice issued = draft.issue(ISSUED_AT);
        Invoice paid = issued.markPaid(ISSUED_AT.plusSeconds(60));

        assertEquals(InvoiceStatus.DRAFT, draft.status());
        assertNull(draft.issuedAt());
        assertEquals(InvoiceStatus.ISSUED, issued.status());
        assertNull(issued.paidAt());
        assertEquals(InvoiceStatus.PAID, paid.status());
        assertTrue(!paid.paidAt().isBefore(paid.issuedAt()));
        assertEquals(75L, paid.payableCents());
    }

    @Test
    void invalidUpdateDoesNotPartiallyChangeObject() {
        Invoice draft = Invoice.draft("INV-42", 100, 25);
        assertThrows(IllegalArgumentException.class,
                () -> draft.changeDiscount(101));
        assertEquals(25L, draft.discountCents());
        assertEquals(75L, draft.payableCents());
    }

    @Test
    void rejectsInvalidTransitionAndTimeOrder() {
        Invoice draft = Invoice.draft("INV-42", 100, 25);
        assertThrows(IllegalStateException.class,
                () -> draft.markPaid(ISSUED_AT));

        Invoice issued = draft.issue(ISSUED_AT);
        assertThrows(IllegalArgumentException.class,
                () -> issued.markPaid(ISSUED_AT.minusSeconds(1)));
        assertThrows(IllegalStateException.class,
                () -> issued.changeDiscount(20));
    }
}
```

**Independence of new objects is key to observe:** after an invalid call, `draft` keeps its original discount, and `issued` and `paid` records do not alter `draft`. If a method mutates multiple mutable fields directly, tests must also check that **no partial changes remain** after an error.

### Boundary Value Matrix

| `subtotalCents` | `discountCents` | Status / timestamps | Expected |
| ---: | ---: | --- | --- |
| 100 | 0 | `DRAFT, null, null` | Valid; payable is 100. |
| 100 | 100 | `DRAFT, null, null` | Valid; payable is 0. |
| 100 | 101 | `DRAFT, null, null` | Rejected because discount exceeds subtotal. |
| 100 | -1 | `DRAFT, null, null` | Rejected because discount is negative. |
| -1 | 0 | `DRAFT, null, null` | Rejected because subtotal is negative. |
| 100 | 10 | `ISSUED, null, null` | Rejected due to missing issue timestamp. |
| 100 | 10 | `PAID, issuedAt, paidAt before issuedAt` | Rejected due to invalid chronological order. |
| 100 | 10 | `PAID, issuedAt, paidAt equals issuedAt` | Valid under example rules. |
| `Long.MAX_VALUE` | `Long.MAX_VALUE` | `DRAFT, null, null` | Valid; payable is 0, no subtraction overflow. |

For algebraic invariants, you can add **property-based testing**: generate many `(subtotal, discount)` pairs where `0 <= discount <= subtotal` and verify the result is always non-negative and no greater than `subtotal`. For out-of-domain pairs, object creation must be rejected. However, automated data generation **cannot fix an invariant specified against the wrong business rule**.

## 11. Common Fallacies

**"Every field has valid annotations, so the whole object is valid."** Independent annotations do not prove relationships like `discount <= subtotal` or `paidAt >= issuedAt`. You need a place evaluating **the whole combination**.

**"Just have one setter validate the new value."** A setter may depend on other fields holding old values and make updating two fields require a special order. Provide an operation replacing the whole combination or constructing a new object.

**"As long as the update finishes right, intermediate state doesn't matter."** Other threads, callbacks, or exceptions can observe inconsistent intermediate states. Contracts must specify when changes are published and protect them under the real concurrency model.

**"Storing extra computed fields makes code clearer."** Independently mutable derived fields create extra invariants to maintain. If a finalized snapshot is needed, give it its own name and contract.

**"A `record` solves all consistency by itself."** Constructors control relationships across immutable components. They do not prove transition history, protect the DB, or turn inner mutable collections into deeply immutable structures.

**"Having a DB `CHECK` constraint is enough."** `CHECK` is strong for single-row data, but does not replace transactions and concurrency control when rules span multiple rows or involve external side effects.

**"The stricter the invariant, the better."** Invariants that contradict requirements reject valid data. For instance, whether a total of 0 is permitted is a business decision; the example allows it, whereas a real system may differ.

## 12. Practical Workflow When Adding or Editing Data Fields

1. **Identify coupled fields.** Do not read only the new field's description; find the rules linking it to existing fields.
2. **Write invariants in concrete statements and examples.** State whether equality is allowed, which clock source timestamps come from, and what `null` means.
3. **Build a valid/invalid combination table.** Especially when multiple flags, statuses, and optional fields exist.
4. **Eliminate unnecessary stored derived data.** If it must be persisted, define who updates it and what the source of truth is.
5. **Put validation at creation or state-change points.** Constructors, factories, value objects, or domain operations must see **the entire new state**.
6. **Ensure updates are sufficiently atomic.** Never force callers to call multiple setters manually; protect concurrency at appropriate memory and storage levels.
7. **Test boundary values, combinations, and state transitions.** Include failures occurring midway through an update.
8. **Audit all ingestion and write paths.** HTTP, batch jobs, queues, ORMs, migrations, and database constraints must agree on the contract.
9. **When business rules change, update everything in sync.** If a `VOIDED` status or refund policy appears, update specs, constructors, transition methods, DB, and tests accordingly.

## 13. Self-Check Questions

**Question 1.** `subtotal=100` and `discount=150` are both `long` and individually non-negative. Why is the invoice still invalid?

*Hint:* Invariant I3 compares two fields: `discount <= subtotal`. Type checking or single-field checks are insufficient.

**Question 2.** A mutable object has `setStart` and `setEnd`, and each setter checks date order against the other field. Why might callers struggle to shift the entire date range?

*Hint:* Intermediate values can temporarily violate the condition even when the final pair is valid. Provide a `reschedule(newStart, newEnd)` operation that validates together and updates in a controlled manner.

**Question 3.** The `Invoice` record can be instantiated directly in the `PAID` state with full timestamps. Does that prove a real payment transaction took place?

*Hint:* No. The constructor proves the data snapshot satisfies invariants; transition history and payment verification must be protected in business workflows/persistence.

**Question 4.** Why shouldn't you add a mutable `payableCents` field if it can always be calculated from `subtotalCents` and `discountCents`?

*Hint:* It introduces an extra synchronization invariant I7. Forgetting to update one field leaves data inconsistent.

**Question 5.** Two requests concurrently edit the discount of a draft invoice, and both pass validation when reading. What else is needed to prevent a lost update?

*Hint:* Concurrency control, such as an optimistic locking version in the `UPDATE` statement, checking affected row counts, and handling conflicts per contract.

## Key Takeaways

- A value can be **valid by type and by individual field** yet **invalid across a combination of fields**.
- Invariants must be stated as **concrete relationships**, including numeric bounds, field presence per status, and chronological order.
- **Constructors/factories validate the whole object**, domain operations update related fields together, and derived data should be computed from the source of truth whenever possible.
- Immutable objects prevent half-updated states in memory; **transactions, DB constraints, and concurrency control** protect data when multiple writers read and write concurrently.
- Testing must cover **invalid combinations, boundary values, state transitions, and mid-operation failures**, not only normal success cases.

**Design question:** "If field A changes, which conditions on B, C, or current state must also hold or change?" Those conditions are the invariants to put into the contract and enforce at the right boundaries.
