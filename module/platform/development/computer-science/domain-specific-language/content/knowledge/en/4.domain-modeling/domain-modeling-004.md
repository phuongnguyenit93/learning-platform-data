# Domain Invariants

## 1. What is a Domain Invariant?

In a domain model, a **domain invariant** is a business rule that must always hold true for every valid state of an object or a group of objects in the domain. An invariant defines what is allowed to exist in the system. Every operation that changes state must protect that rule.

Examples in a banking system:

- A checking account balance must not become negative if the product does not support overdraft.
- A withdrawal transaction must have a positive amount.
- Money deposited or withdrawn must use the same currency as the account.

In a sales system:

- A cancelled order must not transition to shipping status.
- The quantity of an order line must be greater than 0.
- The total amount of an order must match its order lines and valid adjustments.

These rules are not merely input checks on a single screen. They must remain true regardless of whether state is changed via an API, background job, admin command, or another processing flow.

A concise way to put it is: **an invariant describes what must always hold true; the domain model's behaviors ensure it continues to hold true after every valid change.**

## 2. Examples of Invariants Across Business Domains

| Business Domain | Typical Invariant | Why Protect It? |
|---|---|---|
| Bank account | Non-negative balance; transaction amount must be positive | Prevents the account from entering a state disallowed by the product |
| Order | A cancelled order cannot be shipped; each line quantity must be positive | Protects the order lifecycle and data correctness |
| Inventory | Available stock quantity is non-negative | Avoids selling or allocating beyond what can be supplied |
| Seat booking | One seat cannot have two active bookings for the same show | Avoids assigning the same resource to multiple customers |
| Contract | End date is not earlier than start date | Ensures the contract period makes sense |

Not every business rule is an invariant. For example, a discount policy may depend on a campaign, timing, customer segment, and remaining budget. That policy decides whether an operation is permitted in a given context. An invariant typically describes a structural condition that must hold for a valid state, such as a non-negative total or an end date not preceding a start date.

## 3. Distinguishing Invariants from Validation, Preconditions, and Postconditions

These concepts are related but serve different roles:

| Concept | Question to Answer | Example |
|---|---|---|
| Input validation | Does the incoming payload have the required format and type? | Is the postal code formatted properly; can the date field be parsed? |
| Precondition | What must hold before invoking an operation? | The account is active before withdrawing funds |
| Postcondition | What must hold after the operation completes? | The new balance equals the old balance minus the withdrawn amount |
| Invariant | What must always hold in every valid state? | The account balance is non-negative |

A rule can appear from multiple perspectives. For a withdrawal operation, "withdrawal amount must be greater than 0" is a precondition of the operation. "Balance after withdrawal is non-negative" is a condition for the account state to remain valid and is therefore part of the account's invariant. UI validation can check for a positive amount for early feedback, yet the domain model must still protect the rule itself.

Validation typically checks the syntactic form of external data. Invariants express the business meaning of state. A string can be properly formatted yet still violate the domain: for example, a contract end date sent in valid ISO format that is earlier than the start date.

## 4. Placing Invariants in the Right Place in the Domain Model

### 4.1. Value Objects Protect Values Upon Creation

A Value Object is an object defined by its value and typically has no separate identity. It is the right place to protect rules tied to a single value, such as a date range, email address, currency code, or quantity range.

For example, a contract period must have an end date no earlier than its start date:

~~~java
import java.time.LocalDate;
import java.util.Objects;

public record ContractPeriod(LocalDate start, LocalDate end) {
    public ContractPeriod {
        Objects.requireNonNull(start, "start is required");
        Objects.requireNonNull(end, "end is required");

        if (end.isBefore(start)) {
            throw new IllegalArgumentException(
                    "Contract end date cannot be before start date");
        }
    }
}
~~~

Once a `ContractPeriod` object is successfully created, the rest of the program can rely on this date condition. There is no need to repeat the same comparison everywhere the period is used.

### 4.2. Entities Protect Lifecycle Rules of an Object

An Entity has an identity and state that changes over time. Rules depending on current state are typically enforced through behaviors named in domain terms.

For example, an order can only be confirmed when it is pending confirmation:

~~~java
public enum OrderStatus {
    DRAFT,
    PENDING_CONFIRMATION,
    CONFIRMED,
    CANCELLED
}

public final class Order {
    private final String id;
    private OrderStatus status;

    public Order(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Order id is required");
        }
        this.id = id;
        this.status = OrderStatus.DRAFT;
    }

    public void submitForConfirmation() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only a draft order can be submitted");
        }
        status = OrderStatus.PENDING_CONFIRMATION;
    }

    public void confirm() {
        if (status != OrderStatus.PENDING_CONFIRMATION) {
            throw new IllegalStateException(
                    "Only a pending order can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    public void cancel() {
        if (status == OrderStatus.CANCELLED
                || status == OrderStatus.CONFIRMED) {
            throw new IllegalStateException(
                    "This order cannot be cancelled");
        }
        status = OrderStatus.CANCELLED;
    }

    public String id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }
}
~~~

The methods above clarify which state transitions are permitted. If only a public setter for `status` were provided, any piece of code could set the order to an arbitrary status, including transitioning from `CANCELLED` to `CONFIRMED`. Lifecycle rules would no longer be protected at the owner of the state.

In real applications, all state transitions must be defined according to business requirements. For instance, there might be refund or order reopening operations under specific conditions. Do not assume that every unlisted transition is invalid or valid without checking.

## 5. Aggregates and Invariant Protection Boundaries

In Domain-Driven Design (DDD), an **Aggregate** is a cluster of domain objects treated as a consistency unit. The Aggregate Root is the external entry point for changing the cluster's state. A primary goal of this boundary is to protect invariants that must hold immediately after each business transaction.

For example, an order can contain multiple order lines. Internal rules may include:

- An order must have an identifier.
- Each order line must have a product and a positive quantity.
- Order lines cannot be added after the order has been confirmed.
- Total amount must be calculated from the order lines and valid adjustments.

If `Order` is the Aggregate Root, external objects request adding or removing lines through `Order`. They do not directly mutate the internal list or change a line's quantity behind `Order`'s back.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class PurchaseOrder {
    private final String id;
    private final List<OrderLine> lines = new ArrayList<>();
    private boolean confirmed;

    public PurchaseOrder(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Order id is required");
        }
        this.id = id;
    }

    public void addLine(String productId, int quantity,
                        BigDecimal unitPrice) {
        if (confirmed) {
            throw new IllegalStateException(
                    "A confirmed order cannot be changed");
        }

        OrderLine line = new OrderLine(productId, quantity, unitPrice);
        lines.add(line);
    }

    public void confirm() {
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                    "An order must contain at least one line");
        }
        confirmed = true;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    public BigDecimal total() {
        return lines.stream()
                .map(OrderLine::subtotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public String id() {
        return id;
    }

    public boolean isConfirmed() {
        return confirmed;
    }

    public record OrderLine(
            String productId,
            int quantity,
            BigDecimal unitPrice) {

        public OrderLine {
            if (productId == null || productId.isBlank()) {
                throw new IllegalArgumentException(
                        "Product id is required");
            }
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                        "Quantity must be positive");
            }
            Objects.requireNonNull(unitPrice, "unitPrice is required");
            if (unitPrice.signum() < 0) {
                throw new IllegalArgumentException(
                        "Unit price cannot be negative");
            }
        }

        public BigDecimal subtotal() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }
}
~~~

This example shows the Aggregate Root controlling line additions and order confirmation. The list is returned as an unmodifiable copy, so external code cannot add or remove elements directly in the internal list. Each order line also validates its required values upon creation.

This is a simplified example to illustrate consistency boundaries. A real system may need additional rules for currency, taxes, discounts, whether the product is still active for sale, and how price snapshots are captured at order time.

### 5.1. Intra-Aggregate vs. Cross-Aggregate Rules

A rule may be checkable entirely within one Aggregate, such as an order not being confirmable without order lines. Such rules can be protected within the same state change.

Some rules involve multiple Aggregates. For example, a seat in a performance can have only one active booking. The booking and the seating chart may be managed by different Aggregates. In that case, checking a single in-memory object is not enough to prevent concurrent requests from booking the same seat.

There are several ways to handle this depending on consistency requirements:

- Use a database transaction and a unique constraint if the data resides in the same database and the rule can be expressed via a unique key.
- Use locks or conditional updates so two concurrent requests cannot both claim the same resource.
- Design an Aggregate responsible for owning the allocatable resource, such as `SeatReservation`.
- If the workflow spans multiple services and cannot share an atomic transaction, use orchestration, temporary holds, confirmation, or compensation per business policy.

Do not arbitrarily expand an Aggregate to contain all related data. Overly large Aggregates increase write contention, data loading, and transaction complexity. Boundaries should reflect where immediate consistency is needed.

## 6. Invariants in Transactions and Concurrency

An operation can check an invariant correctly at read time yet still produce an invalid state when multiple requests run concurrently.

Suppose an account has a balance of 100,000 VND. Two independent requests both read this balance and each tries to withdraw 80,000 VND. If both validate against the same stale value and then both write a new balance of 20,000 VND, the system can accept both withdrawals even though the total withdrawn exceeds the initial balance. This is a race condition.

Therefore, checking and updating must sit inside an appropriate consistency mechanism:

1. Read the current state inside a transaction.
2. Check business conditions against that state.
3. Perform the change.
4. Persist state with optimistic locking, pessimistic locking, or atomic updates depending on the system.
5. If a conflict occurs, reload the latest state and reprocess according to business rules.

With optimistic locking, a record typically carries a `version` field. On save, the update statement requires `version` to still match the value read; if another transaction updated first, affected rows equal 0 and the operation must be treated as a conflict. With pessimistic locking, the system locks the data for the duration of the transaction to block incompatible concurrent operations.

Choosing the mechanism depends on load, data sensitivity, the database, and required business consistency. A Java method checking conditions is necessary, but by itself it does not resolve contention across multiple processes.

## 7. Protecting Invariants at the Persistence Layer

The domain model is where business meaning and behavior are expressed. The database should also have appropriate constraints to protect data when multiple write paths or application-layer bugs exist.

Example:

~~~sql
CREATE TABLE account (
    id       BIGINT PRIMARY KEY,
    balance  DECIMAL(19, 2) NOT NULL,
    CONSTRAINT ck_account_balance_nonnegative
        CHECK (balance >= 0)
);

CREATE TABLE order_line (
    id          BIGINT PRIMARY KEY,
    order_id    BIGINT NOT NULL,
    quantity    INTEGER NOT NULL,
    unit_price  DECIMAL(19, 2) NOT NULL,
    CONSTRAINT ck_order_line_quantity_positive
        CHECK (quantity > 0),
    CONSTRAINT ck_order_line_price_nonnegative
        CHECK (unit_price >= 0),
    CONSTRAINT fk_order_line_order
        FOREIGN KEY (order_id) REFERENCES purchase_order(id)
);
~~~

`CHECK` constraints prevent certain invalid data states from being written into a table. `NOT NULL` requires a field to have a value; `FOREIGN KEY` ensures references to related records exist. `UNIQUE` can protect uniqueness—for example, ensuring each seat has only one active booking record if the table schema and indexing mechanism support expressing that condition.

Database constraints and domain-model checks complement each other:

- The domain model can produce error messages in business language and protect behavior across all flows that properly use the model.
- The database acts as the final line of defense against direct write paths, application bugs, or contention across transactions.
- Transactions and concurrency mechanisms ensure checks and mutations run together at the right consistency level.

Not every invariant can be expressed as a simple constraint. Rules spanning multiple records, time, or external services typically require transactions, conditional queries, or dedicated business workflows.

## 8. Handling Operations That Violate Invariants

When a command would put state into an invalid condition, the domain model must reject the operation before publishing the new state. How the error is expressed should help the application layer understand what happened.

Examples:

- Withdrawing more than the available balance: reject with a business error such as `InsufficientFunds`.
- Adding an order line with quantity 0: reject with a domain data error such as `InvalidQuantity`.
- Confirming a cancelled order: reject because of an invalid state transition.
- Two requests booking the same seat: one succeeds, and the other receives a result indicating the seat is already held or booked.

You can use specialized exceptions, a `Result` type, or the equivalent error mechanism of your language and architecture. What matters is not silently ignoring errors, not persisting partial changes that leave the object in an inconsistent half-done state, and not turning business errors into generic server errors if the interface layer needs to classify responses.

In a complex mutating method, compute and validate the new state first, then update internal fields. If multiple records must be written, wrap them in a transaction so that on error all related changes can be rolled back.

## 9. Testing Invariants

Invariant testing focuses on properties that must hold across all valid states, rather than testing only a single sample input.

For a bank account, you can test:

- An account cannot be created with a negative initial balance.
- Zero or negative amounts cannot be deposited or withdrawn if rules require positive transaction amounts.
- Withdrawals cannot exceed the balance.
- After every successful operation, the balance remains non-negative.
- Money of different currencies cannot be added or subtracted.
- If an operation fails, the balance is not partially modified.

Example test in JUnit:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class AccountTest {
    @Test
    void rejectsWithdrawalThatWouldMakeBalanceNegative() {
        Account account = new Account(
                "A-100",
                new BigDecimal("500.00"));

        assertThrows(
                InsufficientFundsException.class,
                () -> account.withdraw(new BigDecimal("600.00")));

        assertEquals(
                new BigDecimal("500.00"),
                account.balance());
    }
}
~~~

This test snippet assumes the `Account` class has the corresponding constructor, `withdraw` method, `balance` accessor, and `InsufficientFundsException`. It demonstrates two things to verify: invalid operations are rejected, and the previous state remains intact.

Beyond concrete example-based tests, property-based testing can generate many input values. For instance, for any non-negative initial balance and any accepted withdrawal, the resulting balance must be non-negative. Integration tests should verify that database constraints and concurrency handling work correctly when multiple requests update the same resource concurrently.

## 10. Common Design Mistakes

### Checking Only in the UI

The UI may hide buttons or report errors early, yet APIs, background jobs, and integration programs can still call directly. Invariants must be protected in the domain model or an authoritative transaction boundary.

### Exposing Public Setters for Every Field

Arbitrary setters allow external code to bypass business workflows. Provide clearly named behaviors such as `confirm`, `cancel`, `reserve`, or `withdraw` so the model validates conditions itself.

### Duplicating the Same Rule Across Many Places

When each controller or service checks part of a rule independently, flows can behave differently and gradually drift out of sync. Core rules should live with the owner of the state; the application layer orchestrates the operation and maps the outcome to an appropriate response.

### Allowing Invalid Intermediate States to Be Observed

A multi-step operation may accidentally update one field and fail before updating the remaining field. Validate upfront, update atomically in memory, or use transactions to roll back when needed.

### Assuming In-Memory Checks Suffice for All Cases

A domain object may be valid when loaded, yet database records can be modified by another transaction. Rules affected by contention must be protected with transactions, locks, versions, or storage constraints.

### Putting Every Rule into One Large Aggregate

An oversized Aggregate forces every operation to load and lock too much data. Keep rules within the same boundary only when they require immediate consistency in a single transaction. Multi-Aggregate workflows may require orchestration and eventual consistency.

## 11. Process for Identifying and Implementing Invariants

When analyzing a new business domain, follow these steps:

1. **Find invalid states.** Ask domain experts what must never happen, even when data arrives from another system.
2. **Write clear rules.** Use verifiable statements, such as "order line quantity is always greater than 0" rather than "order line must be valid."
3. **Identify the state owner.** Which Value Object, Entity, or Aggregate owns the rule? Which component has authority to change that state?
4. **Determine consistency boundaries.** Can the rule be enforced within a single Aggregate, or does it span multiple Aggregates, transactions, or services?
5. **Put behavior into the model.** Use constructors and business methods so invalid states cannot be created or saved via normal paths.
6. **Add protection where needed.** Use transactions, versioning, locks, and database constraints according to consistency needs.
7. **Test both success and failure.** Confirm valid operations preserve invariants, invalid operations are rejected, and failures leave no partial changes.

A good rule has a clear owner and can be expressed as a testable condition. When business requirements change, the development team can pinpoint exactly which model, transaction, and constraints need updating.

## 12. Conclusion

Domain invariants are the foundation enabling a domain model to represent states accepted by the business. They keep data meaningful, place clear bounds on object behavior, and ensure operations cannot arbitrarily break business rules.

To protect invariants, place rules close to the state they govern, allow changes through controlled business behaviors, define Aggregates as appropriate consistency boundaries, and use transactions and storage constraints when multiple flows update concurrently. Tests should prove both the rejection of invalid states and the preservation of state when operations fail.

When reading or designing a domain model, ask yourself: which conditions must a valid state always satisfy, which object is responsible for maintaining them, and which mechanisms protect them when multiple operations execute concurrently? Answering these questions ensures the model accurately reflects business rules and reduces consistency bugs in the system.
