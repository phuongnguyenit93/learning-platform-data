# Preconditions, Postconditions, and Data Invariants

A function may return the correct result for normal input data yet still break the system when it receives boundary values, invalid state, or concurrently changing data. To avoid that situation, we need to state clearly what must be true before an operation runs, what must be true after the operation completes, and what must always remain true throughout the lifecycle of the data.

These three concepts form the foundation of **Design by Contract**:

- **Precondition**: a requirement that the caller must guarantee before invoking the operation.
- **Postcondition**: a commitment that the operation must guarantee if it completes according to the contract.
- **Invariant**: a property that must always hold in states considered valid for an object or a data domain.

In declarative programming, contracts turn business requirements into verifiable conditions. A program can check them at the API boundary, in constructors, via validators, through data types, via database constraints, or with specialized test suites. Choosing the right place to check helps maintain valid data throughout the system.

## 1. Contracts Describe What Is Allowed and What Is Guaranteed

Suppose there is an operation to withdraw money from an account. A contract might state:

- Preconditions: the account exists, the withdrawal amount is greater than 0, the account is active, and the balance is sufficient for the withdrawal.
- Postconditions: the new balance equals the old balance minus the withdrawal amount; the transaction is recorded; the balance is non-negative.
- Invariant: the account balance is always non-negative and the account identifier does not change after creation.

Contracts help separate responsibilities. The caller must provide inputs that satisfy the preconditions. The implementation is responsible for guaranteeing the postconditions and preserving the invariants. If the preconditions are not satisfied, the operation is not considered to have been called validly according to the contract.

Example description in natural language:

```text
Operation: withdraw(account, amount)

Preconditions:
  account exists
  account is active
  amount > 0
  account.balance >= amount

Postconditions on success:
  newBalance = oldBalance - amount
  transaction is recorded exactly once
  newBalance >= 0

Invariant:
  account.balance >= 0
```

This is a declarative specification: it states which states are allowed and which outcomes must be achieved. The implementation may use SQL transactions, concurrency locks, value-domain checks, or a ledger service; the contract remains the standard for evaluating correctness.

## 2. Preconditions

A precondition is a condition that must be true before an operation begins. It constrains the input domain and the states that the operation supports.

Example of a function computing the square root over real numbers:

```java
double squareRoot(double value) {
    if (value < 0) {
        throw new IllegalArgumentException("value must be >= 0");
    }
    return Math.sqrt(value);
}
```

The precondition of the function is `value >= 0`. If the data domain also allows `NaN` or infinity, it is necessary to decide explicitly whether the contract accepts those values; the condition `value < 0` does not exclude `NaN` because that comparison returns false.

### 2.1. Preconditions at the System Boundary

When data arrives from users, files, message queues, or external systems, you cannot assume the sender has followed the contract. The application needs to validate at the trust boundary:

- Do required fields exist?
- Do values have the right type and format?
- Are quantities, sizes, or lengths within limits?
- Does the caller have permission to perform the operation?
- Does the referenced resource exist and belong to the right scope?
- Does the current state allow the transition?

For example, an order-creation API needs to validate that the item list is non-empty, each item quantity is a positive integer, and the shipping address belongs to the customer performing the operation. These conditions must be checked on the server; checks in the UI only provide early feedback to the user and are not a data protection boundary.

### 2.2. Preconditions and Access Control

A piece of data may exist, yet the caller may not have permission to use it. Therefore, "the account exists" and "the caller is allowed to withdraw money from the account" are two different conditions.

Access rights often depend on identity, role, ownership relationships, tenant, and operation context. The contract needs to state clearly which subject may perform which action on which resource. Checking only that an ID exists is not enough.

### 2.3. Preconditions Are Not Arbitrary Assumptions

A precondition must have a basis in the specification and be enforced at the appropriate boundary. If a function requires `amount > 0`, the caller must have a way to know that. If the condition depends on concurrently changing state, checking before writing may not be enough; a transaction or synchronization mechanism is needed so that the condition still holds when the operation actually occurs.

## 3. Postconditions

A postcondition describes what must be true after an operation completes successfully. It can constrain the return value, data state, side effects, or the relationship between the before and after states.

Example of a function adding an element to a set:

```text
add(set, value)

Precondition:
  set is valid

Postconditions:
  value belongs to set
  all elements that were already in set remain in set
  no duplicate element is introduced
```

Postconditions often describe the relationship between the old and new state. For a counter:

\[
count_{new} = count_{old} + 1
\]

For a money transfer operation:

\[
balance_{source,new} = balance_{source,old} - amount
\]

\[
balance_{target,new} = balance_{target,old} + amount
\]

and the sum of the balances of both accounts must be conserved if no fee is charged:

\[
balance_{source,new} + balance_{target,new}
= balance_{source,old} + balance_{target,old}
\]

### 3.1. Postconditions of Return Results

If a search function returns an object, the postcondition can assert that the object satisfies the search condition. If a function returns a sorted list, the postcondition needs to state which order the list follows and whether duplicate elements are preserved.

Example:

```text
findActiveUsers(criteria)

Postconditions:
  every returned user is active
  every returned user matches criteria
  result is ordered by createdAt ascending
  no user appears more than once
```

This contract helps verify the correctness of each individual element, completeness against the criteria, and properties of the entire result set.

### 3.2. Postconditions When an Operation Fails

Not every operation succeeds. The contract should specify the state after an error:

- No changes are saved.
- Partial changes may have been applied and must be clearly reported.
- The transaction is rolled back.
- Is the error retryable, or must the caller fix the input?

For multi-step operations, the "all succeed or nothing changes" guarantee is usually implemented using transactions or compensation mechanisms. Do not promise atomicity if the system cannot execute or roll back the corresponding side effects.

## 4. Data Invariants

An invariant is a property that must hold in every valid state defined by the model. An invariant may belong to an object, a record, a set of records, or the entire system.

Example invariants for a `BankAccount` object:

```text
account.id is not null
account.currency is supported
account.balance >= 0
```

Example invariants for an order dataset:

```text
order.id is unique
every order.customer_id references an existing customer
order.total equals the sum of its valid line items
```

Example invariant for a booking system:

```text
the same seat cannot be confirmed for two active bookings
```

An important distinction: an invariant does not only need to hold when one specific function is called. Every data-write path that can change state must protect the invariant, including APIs, background jobs, imports, administrative operations, and direct updates from other services.

### 4.1. Object Invariants and Data-Domain Invariants

**Object invariants** protect the internal state of a single object. For example, `startDate <= endDate` for a date range.

**Data-domain invariants** protect relationships across multiple objects or multiple records. For example, each invoice code is unique within a tenant, total confirmed seats do not exceed room capacity, or every order line belongs to the right order.

The broader the invariant, the more carefully you must choose where to enforce it. A constructor can protect a single object; a unique index can protect uniqueness across transactions; a transaction can protect multiple related changes; a reconciliation process can detect discrepancies across multiple systems.

### 4.2. Can Invariants Be Temporarily Broken During Updates?

An object may pass through an intermediate state while being constructed, but invalid state should not escape outside the published boundary. For example, a constructor may assign internal fields before checking all of them and only then publish the object; during initialization, the object is not yet considered valid for callers to use.

With transactions, update steps may create intermediate states inside the transaction, but the transaction only commits when all relevant invariants are restored. If the system allows other readers to observe intermediate states, isolation levels and update design must be reviewed.

## 5. Expressing Contracts with Hoare Logic

In Hoare logic, a command or program is described by a triple:

\[
\{P\}\ C\ \{Q\}
\]

Where:

- (P) is the *precondition*.
- (C) is the *command* or program.
- (Q) is the *postcondition*.

This can be read as: if (P) is true before running (C), and (C) terminates, then (Q) is true after running.

Example of incrementing a variable:

\[
\{x = n\}\ x := x + 1\ \{x = n + 1\}
\]

Example of integer division:

\[
\{b \ne 0\}\ q := a / b\ \{q = \operatorname{trunc}(a/b)\}
\]

The integer division contract must clarify which rounding rule the language uses. If division can overflow or has special cases such as the minimum integer divided by -1 in some numeric types, the contract needs to consider the input domain further.

### 5.1. Partial Correctness and Total Correctness

A Hoare triple typically describes **partial correctness**: if the program terminates with the precondition true, then the postcondition is true. It does not by itself guarantee that the program actually terminates.

**Total correctness** adds the requirement that the program terminates. For loops or recursion, a progress argument is needed, such as a non-negative integer quantity that decreases on every iteration and cannot decrease infinitely.

For recursive queries, processing jobs, or desired-state synchronization loops, the termination condition is an important part of the contract. Proving that the result is correct if it finishes is not enough if the program can run forever.

## 6. Contracts and Design by Contract

Design by Contract treats an operation as an agreement between the caller and the callee:

- The caller is responsible for satisfying preconditions.
- The callee is responsible for guaranteeing postconditions.
- Object invariants must hold at points where the object is considered valid, typically before and after public methods.

Example describing a seat-reservation operation:

```text
reserve(seat, customer)

Preconditions:
  customer is authenticated
  customer is allowed to book this event
  seat belongs to the event
  seat is available at commit time

Postconditions on success:
  exactly one active reservation exists for seat
  reservation belongs to customer
  seat is no longer available to another booking

Invariants:
  one seat has at most one active confirmed reservation
  reservation.event_id matches seat.event_id
```

The condition "seat is available at commit time" cannot merely be checked in the UI or before a transaction and assumed to remain true. Two callers could simultaneously read that the seat is available and both try to book it. A storage-layer constraint or synchronization mechanism is needed to guarantee the postcondition under concurrency.

### 6.1. Subclass Preconditions and the Substitution Principle

When a subclass overrides a method, it should not require stronger preconditions than the parent class, because a caller valid under the parent contract might not satisfy the new condition. Nor should a subclass weaken the postconditions that the parent class promised.

This is a common way to state the *Liskov Substitution Principle*: subclass objects must be substitutable for parent class objects without breaking caller expectations.

For example, if the parent class's `Shape.resize(factor)` allows any `factor > 0`, a subclass should not suddenly require `factor >= 2`. If the parent class guarantees that area scales according to a defined rule, a subclass must not return a shape that violates that rule.

## 7. Checking Contracts in Java

Java does not have built-in full language syntax for Design by Contract, but contracts can be expressed using constructors, parameter checks, data types, exceptions, annotations, and validation libraries.

### 7.1. Constructors Protecting Invariants

```java
public record DateRange(LocalDate start, LocalDate end) {
    public DateRange {
        Objects.requireNonNull(start, "start is required");
        Objects.requireNonNull(end, "end is required");

        if (end.isBefore(start)) {
            throw new IllegalArgumentException("end must not be before start");
        }
    }
}
```

Once created successfully, `DateRange` always has two non-null endpoints and `start <= end`. An immutable record helps keep these conditions stable after initialization, because callers cannot mutate fields to other values.

### 7.2. Preconditions and Postconditions in Methods

```java
public final class Wallet {
    private BigDecimal balance;

    public Wallet(BigDecimal openingBalance) {
        Objects.requireNonNull(openingBalance);
        if (openingBalance.signum() < 0) {
            throw new IllegalArgumentException("opening balance must be >= 0");
        }
        this.balance = openingBalance;
    }

    public void withdraw(BigDecimal amount) {
        Objects.requireNonNull(amount, "amount is required");
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be > 0");
        }
        if (balance.compareTo(amount) < 0) {
            throw new IllegalStateException("insufficient balance");
        }

        BigDecimal oldBalance = balance;
        BigDecimal newBalance = oldBalance.subtract(amount);
        if (newBalance.signum() < 0) {
            throw new IllegalStateException("balance invariant violated");
        }

        balance = newBalance;
        // Postcondition: new balance = old balance - amount
    }

    public BigDecimal balance() {
        return balance;
    }
}
```

This example illustrates checking inputs and invariants. In a multithreaded application, `withdraw` needs synchronization or an appropriate atomic update mechanism; if two threads read the same balance and both subtract, the invariant can be broken even though each individual call checked properly.

### 7.3. `assert` Does Not Replace Input Validation

Java `assert` is suitable for checking internal assumptions during development or debugging. Assertions can be disabled at runtime if the corresponding JVM option is not enabled. Therefore, do not use `assert` to protect untrusted input, access control, or data invariants that must be guaranteed in production.

Use explicit checks and appropriate exceptions for public contracts. Assertions can supplement them to catch internal programming bugs, but should not be the sole protection mechanism.

## 8. Declarative Validation with Schemas and Annotations

Instead of writing scattered `if` statements, part of a contract can be described using schemas or annotations. A validator reads these declarations and checks objects against the defined rules.

Example with Bean Validation:

```java
public record CreateUserRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @NotNull
    @Email
    String email,

    @NotNull
    @Min(18)
    Integer age
) {}
```

The annotations express conditions on each field. The validation framework can check the object before business processing. Annotation names and checking capabilities depend on the Bean Validation version and provider used.

### 8.1. Cross-Field Checks

Some contracts cannot be expressed with single-field annotations. For example:

```text
startDate <= endDate
minItems <= maxItems
if paymentMethod = CARD then cardToken is required
```

You can use a class-level constraint, a custom validator, or a domain validation function. Rules should be placed close to the model that owns the invariant so that every flow creating or updating the object uses the same check.

### 8.2. Schemas Do Not Replace Context-Dependent Business Rules

JSON Schema can check types, required fields, enums, bounds, and structure. However, conditions like "the user has permission to update this order" or "the seat is available at commit time" depend on current data and caller permissions. Those conditions must be checked in an application/domain service and further protected at the data-write boundary if there is concurrent contention.

## 9. Invariants in the Database

The application can validate data before writing, but if multiple applications or transactions write to the same database, critical invariants should be protected at the storage layer whenever possible.

Commonly used SQL tools:

| Constraint | Protected Invariant | Example |
|---|---|---|
| `NOT NULL` | Column must have a value | `customer_id NOT NULL` |
| `CHECK` | Row expression must hold | `quantity > 0` |
| `UNIQUE` | Value or combination of values does not duplicate | `UNIQUE(tenant_id, email)` |
| `PRIMARY KEY` | Unique and non-null identifier | `PRIMARY KEY(order_id)` |
| `FOREIGN KEY` | Valid referential relationship | `order.customer_id REFERENCES customer(id)` |

Example:

```sql
CREATE TABLE order_line (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);
```

Constraints protect invariants where data is stored. The application should still validate early to return friendly messages, but the database is the last line of defense against other write paths or race conditions.

### 9.1. Cross-Row Invariants

Some invariants cannot be expressed with a simple single-row `CHECK`, such as total booked seats not exceeding capacity or no two active bookings sharing the same seat. Depending on the DBMS, you can use unique constraints, exclusion constraints, transactions with appropriate locks, triggers, or a different data design.

Do not assume a `SELECT` check before an `INSERT` is sufficient. Two transactions can both read "no record yet" and then both write. Only a uniqueness constraint or appropriate isolation level/locking guarantees the condition under contention.

### 9.2. `NULL` and Constraint Semantics

In SQL, `CHECK` typically rejects a row only when the expression evaluates to `FALSE`; an `UNKNOWN` expression caused by `NULL` may not be rejected. If a column is required to have a value, combine `NOT NULL` with `CHECK` instead of relying solely on an arithmetic condition.

Example:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

Here `NOT NULL` protects against missing values, while `CHECK` protects the positive-number domain.

## 10. Invariants Across Multiple Operations and Transactions

A business operation often consists of multiple updates. Money transfer is a classic example: debit the source account, credit the destination account, and record the transaction history. If only one step succeeds, the invariant conserving total funds can be broken.

A transaction contract might state:

```text
Preconditions:
  source account exists and is active
  target account exists and is active
  source != target
  amount > 0
  source balance >= amount

Postconditions on commit:
  source balance decreases by amount
  target balance increases by amount
  one transfer record exists
  total value is conserved

Failure behavior:
  if any required update fails, no partial transfer is committed
```

An ACID transaction can protect a group of updates within the same database. If the operation spans multiple services or systems outside a transaction boundary, a saga, outbox, idempotency, or appropriate compensation mechanism is needed. Do not claim "system-wide atomicity" when services do not share a single transaction.

### 10.1. Pre-Checking Does Not Guarantee the Condition Still Holds at Write Time

Suppose two requests both read a balance of 100 and both want to withdraw 80. Both see sufficient funds if checked only in the application. If both write the result 20 via unsynchronized read-modify-write, lost updates or business-invalid numbers can occur.

Protection approaches may include:

- Conditional update in a single SQL statement, e.g., debiting only when `balance >= amount`.
- Using row locks or optimistic locking with a version column.
- Using transactions and an appropriate isolation level.
- Checking the affected row count to determine whether the operation succeeded per the contract.

Example conditional update:

```sql
UPDATE account
SET balance = balance - :amount
WHERE account_id = :account_id
  AND balance >= :amount;
```

The placeholders `:amount` and `:account_id` in the example use named parameter notation common in frameworks/query builders. Plain JDBC typically uses `?`, the PostgreSQL protocol uses `$1`, `$2`, and SQL Server typically uses parameter variables `@name`; when implementing, use the driver's proper binding syntax and never concatenate values into SQL.

If the updated row count equals 1, the balance condition was satisfied at update time. If it equals 0, either the account does not exist or the balance is insufficient; the application must distinguish the causes according to the design and handle them within the appropriate transaction.

## 11. State Invariants and State Machines

Not every invariant is an arithmetic condition. An order may have states `DRAFT`, `SUBMITTED`, `PAID`, `SHIPPED`, `CANCELLED`. Not every transition between two states is valid.

Example:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED
    DRAFT --> CANCELLED
    SUBMITTED --> PAID
    SUBMITTED --> CANCELLED
    PAID --> SHIPPED
    SHIPPED --> [*]
    CANCELLED --> [*]
```

A state-transition contract might state:

- Preconditions: the order is in the `SUBMITTED` state, and payment has been confirmed.
- Postconditions: the state transitions to `PAID`, and an associated payment record exists.
- Invariants: a `SHIPPED` order cannot revert to `DRAFT`; a `CANCELLED` order must not continue to be shipped.

A state machine makes valid states and allowed transition edges explicit. It avoids separate Booleans like `isPaid`, `isShipped`, `isCancelled` that could simultaneously be true in an invalid combination.

## 12. Invariants and Data Types Can Express Part of a Contract

A good data type narrows the representable states. For example, instead of using `int` for a quantity that could be negative, you can create a domain type:

```java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
```

Once a `Quantity` is constructed, consumers can rely on the invariant `value > 0`. Similarly, you can create `EmailAddress`, `Money`, `NonEmptyString`, or `Percentage` with constructors that check format and value domain.

This is the idea of *make illegal states unrepresentable*: designing types so that invalid states are hard or impossible to represent through the public API.

However, data types do not automatically protect stored data from external modifications, legacy data, or migration errors. Contracts must be protected at every appropriate boundary: parser, constructor, service, transaction, and database.

## 13. Testing Contracts

Contract testing verifies preconditions, postconditions, and invariants across normal, boundary, and error cases.

### 13.1. Testing Preconditions

For `withdraw(amount)`, test:

- `amount = null`.
- `amount = 0`.
- `amount < 0`.
- `amount > balance`.
- the account is locked or does not belong to the caller.
- the amount has precision exceeding currency rules.

Verify that the system rejects the proper cases and creates no unintended side effects.

### 13.2. Testing Postconditions

For a successful withdrawal:

- The new balance equals the old balance minus the amount.
- The transaction record is created exactly once.
- The return value reflects the committed state.
- Unrelated information is not modified.

For mid-operation errors, verify that transaction rollback or compensation state matches the contract.

### 13.3. Testing Invariants

After every create, update, delete, or state-transition operation, check:

- Required fields are non-null.
- Unique keys do not duplicate.
- Referential relationships remain valid.
- Totals and quantities remain within limits.
- Status belongs to the allowed set.
- Cross-record invariants still hold.

Property-based testing can be used to generate many inputs and check general properties rather than only a few fixed examples. For concurrent operations, concurrency tests are needed to detect race conditions and verify database constraints.

## 14. Contracts in Property-Based Testing

Property-based testing expresses properties that must hold for many inputs. For example, for a sorting function:

```text
Precondition:
  input is a finite list of comparable values

Postconditions:
  output has the same length as input
  output is ordered
  output contains the same multiset of values as input
```

For monetary addition:

```text
For all valid a and b:
  add(a, b) = add(b, a)
  add(a, zero) = a
  result currency is compatible with inputs
```

These properties can be tested using generators that produce controlled random data. When a failing input is found, property-based testing frameworks can often shrink the case to produce a readable counterexample.

Property-based testing does not by itself prove every input is correct; it increases coverage and finds bugs within the generated domain. For critical systems, testing can be combined with static analysis, model checking, or formal proofs depending on the required assurance level.

## 15. Validation, Authorization, and Business Rules Should Not Be Mixed

Three groups of checks are related but serve different purposes:

| Group | Question | Example |
|---|---|---|
| Structural validation | Does the data have the right shape and value domain? | valid email format, positive quantity |
| Authorization | Does the subject have permission to perform the action? | caller can edit orders belonging to their tenant |
| Business invariant/rule | Are the business state and relationships valid? | a shipped order cannot be cancelled under current policy |

A request may be structurally valid yet not permitted to execute. A caller may be authenticated yet lack permission to access the resource. A caller may have permission yet the current state does not allow the transition.

Keep checking layers separated so errors can be handled appropriately: data errors, permission errors, or state conflicts. Do not rely on client-side validation to protect server-side authorization or invariants.

## 16. Observing and Handling Contract Violations

When a contract is violated, the system needs to respond predictably:

- Input errors: return an actionable error indicating the violated field and rule.
- Permission errors: reject according to policy without disclosing sensitive information.
- State conflicts: return a conflict code or ask to reload state.
- Internal invariant violations: log a severe error, halt the operation, or roll back.
- Database constraint violations: map technical errors to appropriate business responses without losing internal diagnostic details.

Logs should record the contract type, request identifier or correlation ID, and sufficient information for investigation. Avoid logging sensitive data or entire unnecessary payloads. Metrics can track rates of validation failure, conflict, constraint violation, and rollback errors to detect abnormal trends.

Do not silently modify input data if normalization changes business meaning. If normalization such as whitespace trimming or case normalization is performed, publish it as part of the contract and test it consistently across all entry paths.

## 17. Checklist for Designing Preconditions, Postconditions, and Invariants

1. What are the valid inputs of the operation and who is responsible for guaranteeing them?
2. Are preconditions checked at the trust boundary?
3. Does the caller have sufficient permissions and does the resource belong to the right scope?
4. On success, what conditions must the result and new state satisfy?
5. On failure, is there a rollback or a clear partial-state commitment?
6. Does the invariant belong to one object, one table, or the entire data domain?
7. Can the invariant be expressed using data types, constructors, or schemas?
8. Can the invariant be protected in the database with `NOT NULL`, `CHECK`, `UNIQUE`, locks, or transactions?
9. Does the condition depend on concurrently changing data; are locks or optimistic concurrency needed?
10. Are there any invalid states still representable by separate Booleans?
11. Does the contract define termination conditions and resource limits?
12. Have boundary inputs, postconditions, mid-flight failures, invariants, and concurrent contention been tested?
13. How are contract violations classified, observed, and reported?
14. Is the contract shared consistently across API, domain model, service, and database?

Preconditions define when an operation is allowed to start; postconditions define what must be true after the operation finishes; invariants define properties that must be maintained across all valid states. When these conditions are clearly described and enforced at the right boundaries, the system can validate data consistently, handle errors predictably, and preserve business rules even when multiple components change state concurrently.
