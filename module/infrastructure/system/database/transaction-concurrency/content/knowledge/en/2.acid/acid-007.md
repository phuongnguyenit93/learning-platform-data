# What ACID Does Not Automatically Guarantee for Business Rules

ACID is a foundational set of properties that helps a database management system (DBMS) execute transactions reliably. However, **a transaction that satisfies ACID can still produce a business-invalid outcome**. The reason is that a DBMS only protects the operations, constraints, and isolation level that the system actually declares or enforces; it does not inherently understand the full semantics of "valid booking," "never oversell inventory," or "never charge twice."

Distinguish three types of questions:

1. **What does the database do with a transaction?** For example: all statements in the transaction commit or roll back together; changes are recorded according to the DBMS's durability mechanisms.
2. **How are concurrent transactions allowed to observe and modify data?** This depends on the isolation level, locks, MVCC, and conflict-detection mechanisms.
3. **Is the outcome correct according to business rules and across all systems?** This also depends on how statements are written, transaction boundaries, data constraints, application logic, integration design, and error handling.

This lesson focuses on the **limits of ACID with respect to business rules** and how to add appropriate safeguards.

## 1. What Does ACID Actually Guarantee?

| Property | Core Guarantee | What Cannot Be Automatically Inferred |
|---|---|---|
| **Atomicity** | Changes belonging to the **same transaction** are confirmed or aborted as a single unit. | That every step of a business workflow—including API calls, sending emails, or two independent databases—rolls back together. |
| **Consistency** | A transaction moves data between valid states according to **constraints the DBMS enforces**; the rest depends on transaction logic. | That the DBMS understands and checks every business invariant not yet modeled. |
| **Isolation** | The DBMS controls interactions among transactions per the **selected isolation level**. | That every transaction is always equivalent to serial execution, or that every decision based on a prior read is safe. |
| **Durability** | After a successful `COMMIT`, changes are protected by the DBMS per the system's durability contract and configuration. | That every external service succeeded, no data loss occurs from misconfiguration, or a restorable backup exists. |

For example, an `orders` table with `CHECK(total_amount >= 0)` is protected by the DBMS against negative totals in operations subject to that constraint. Yet if business rules also require "the price applied the exact promotion valid at the time the customer confirmed," the DBMS cannot verify this through ACID alone without corresponding structures and logic.

**Consistency in ACID does not mean every business requirement is automatically upheld.** A transaction can commit successfully and store an invalid state without violating any existing constraint.

## 2. Atomicity Covers Only the Transaction Boundary

Suppose an ordering workflow needs to:

1. Deduct item quantity from inventory.
2. Create an order record.
3. Send a payment request to an external provider.
4. Send a confirmation email.

If steps 1 and 2 reside in the **same database transaction**, the DBMS can commit or roll back those two steps together. However, if step 3 makes an HTTP call and step 4 sends an email, a database rollback **does not automatically undo** a payment provider's charge or an already-sent email.

```text
Application
  |
  +-- BEGIN DB transaction
  |      UPDATE inventory ...
  |      INSERT orders ...
  |      |
  |      +-- Call payment API ------> Independent payment system
  |      |
  |      +-- COMMIT / ROLLBACK
  |
  +-- Send email ---------------> Independent email system
```

Even if the source code wraps the entire method in a transaction annotation, calls to external services do not automatically join the database's commit mechanism.

### 2.1. A "Business Operation" Is Not Necessarily One Transaction

Transaction boundaries can end earlier than expected due to:

- Each SQL statement running in **autocommit** mode without a transaction wrapping the sequence of operations.
- Operations executing across **multiple connections or multiple independent transactions**.
- A framework opening a transaction on one method while part of the code runs outside that scope; asynchronous calls or transaction context propagation can also alter scope.
- Steps spanning multiple databases or different systems without an appropriate transaction coordination protocol.

For example, these two statements are atomic together only when they genuinely execute within the same transaction:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE id = 1;

UPDATE accounts
SET balance = balance + 100
WHERE id = 2;

COMMIT;
```

If each `UPDATE` is committed separately, a failure after the first statement can leave a partially executed money transfer.

### 2.2. Atomicity Does Not Validate the Correctness of a Transfer

The example above can commit successfully even if account 1 only had 50, unless the schema and statements disallow negative balances. To guard the rule "must not spend beyond balance" at the row-update level:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE id = 1 AND balance >= 100;
-- The application must verify that the updated row count is 1.
-- If 0: ROLLBACK and report insufficient balance.

UPDATE accounts
SET balance = balance + 100
WHERE id = 2;
-- The application must also verify that the recipient account exists.

COMMIT;
```

The example above assumes both accounts share the same currency, the amount is valid, and both updates are in the same transaction. It **does not automatically check** account freezes, transaction limits, account ownership permissions, fees, exchange rates, available vs. pending balances, or other rules. Those conditions must be explicitly modeled and checked.

## 3. Isolation Does Not Mean Every Concurrent Schedule Is Safe

Isolation is a transaction property, yet **guarantee levels are not identical**. Familiar levels include `READ UNCOMMITTED`, `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE`. A DBMS may implement them using locks, multi-version concurrency control (MVCC), conflict checking, or a combination of techniques; exact behavior varies by product and configuration.

The following table describes phenomena in the standard SQL model commonly used to introduce isolation:

| Isolation Level | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| `READ UNCOMMITTED` | Possible | Possible | Possible |
| `READ COMMITTED` | Prevented | Possible | Possible |
| `REPEATABLE READ` | Prevented | Prevented | Possible in standard model |
| `SERIALIZABLE` | Prevented | Prevented | Prevented |

This table is **not an exhaustive checklist of all concurrency bugs**. Some DBMSs behave more strictly than the minimum requirement; concepts like `lost update`, `write skew`, and `snapshot isolation` must be evaluated specifically for the DBMS in use.

### 3.1. Lost Update: Two Transactions Read Then Write Over Stale Results

Initially `inventory(quantity = 10)`. Two sales requests both follow the pattern: read stock, subtract one in the application, then write the new value.

| Step | Transaction T1 | Transaction T2 |
|---|---|---|
| 1 | Reads `quantity = 10` | |
| 2 | | Reads `quantity = 10` |
| 3 | Writes `quantity = 9` | |
| 4 | | Writes `quantity = 9` |
| 5 | Commit | Commit |

If the concurrency mechanism and isolation level permit this schedule, two items were sold while inventory decreased by only one. Each write may complete cleanly and data remains non-negative; **per-transaction ACID alone is not enough to prove the inventory count is right**.

A good way to handle decrementing by a single unit is letting the DBMS evaluate the condition and apply the change **in the same statement**:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42
  AND quantity >= 1;
```

The application confirms the sale succeeded only when the updated row count is exactly `1`. If `0` rows are affected, handle "product not found" or "insufficient stock" according to actual data. If an order must also be created, the stock deduction and order insertion must be in the same transaction.

You can use `SELECT ... FOR UPDATE` or optimistic locking with a `version` column if logic requires reading before deciding, while still handling conflicts and failure states. A specific DBMS may detect and abort certain lost-update schedules automatically; **never rely on a general assumption that ACID always does so**.

### 3.2. Write Skew: Different Rows Can Still Break a Shared Rule

Rule: **each shift must always have at least one doctor on call**. There are two doctors A and B, both with `on_call = true`.

Two transactions both read the state "two doctors on call." T1 turns off A's status; T2 turns off B's status.

```text
Initial snapshot:  A = true, B = true

T1: reads A and B -> sees 2 on call
T2: reads A and B -> sees 2 on call

T1: UPDATE doctor SET on_call = false WHERE id = 'A'
T2: UPDATE doctor SET on_call = false WHERE id = 'B'

If both commit:
    A = false, B = false
    -> Violates "must have at least one doctor on call"
```

This is **write skew**: T1 and T2 modify **two different rows**, so there is not necessarily a write-write conflict on the same row. Under some snapshot isolation implementations, both can commit even though each transaction read a consistent snapshot. This phenomenon cannot be prevented merely by ensuring "each transaction reads only committed data."

Possible solutions include:

- Run the entire check and update under `SERIALIZABLE`, and be ready to handle serialization failures and retry the transaction.
- Design a shared resource (such as a shift coordination row) that transactions contend on/lock when making decisions. Ensure **all write paths** adhere to this protocol.
- Model the rule as a DB constraint if possible, such as redesigning the schema or using an appropriate DBMS-specific constraint feature.

Locking row A for T1 and row B for T2 separately is insufficient to protect an invariant spanning both A and B.

### 3.3. SERIALIZABLE Still Cannot Fix Flawed Business Logic

`SERIALIZABLE` guarantees that the effect of **committed** transactions is equivalent to some valid serial execution order. This is a very strong protection for interactions among transactions, yet it applies only to **operations actually executed inside the transactions**.

Consider the rule "do not allow creating an order with a negative total." If the application intentionally or accidentally writes a negative total, with no `CHECK` constraint and no logic check, a `SERIALIZABLE` transaction will still commit the negative value. A schedule with just **one transaction** is already serial, yet the business outcome is still wrong.

Similarly, if a program checks a condition before starting a transaction and then only writes inside the transaction, `SERIALIZABLE` on the write portion cannot retroactively bring reads performed **outside the transaction** under its protection.

Principle to remember:

> Serializable protects the serial equivalence of a transaction schedule. The validity of a serial schedule itself still depends on properly checked and executed business logic.

## 4. What Do CHECK, UNIQUE, and FOREIGN KEY Protect?

ACID does not automatically imply that every table has the necessary constraints. A strong design keeps invariants **that can be expressed in the database** as close to the data as possible.

Example of a simple schema:

```sql
CREATE TABLE accounts (
    id           BIGINT PRIMARY KEY,
    balance      DECIMAL(18, 2) NOT NULL,
    CONSTRAINT ck_balance_nonnegative CHECK (balance >= 0)
);

CREATE TABLE bookings (
    id           BIGINT PRIMARY KEY,
    room_id      BIGINT NOT NULL,
    booking_date DATE NOT NULL,
    status       VARCHAR(20) NOT NULL,
    CONSTRAINT uq_room_booking UNIQUE (room_id, booking_date)
);
```

These constraints protect:

- `CHECK (balance >= 0)`: rejects negative `balance` states in the table, even if a piece of code forgets to check sufficient balance.
- `UNIQUE (room_id, booking_date)`: prevents duplicate room/date pairs across the entire table per the DBMS's `UNIQUE` semantics.
- `PRIMARY KEY` and `FOREIGN KEY` (when declared, enabled, and properly used): protect entity identity and referential integrity according to their respective rules.

However, pay attention to the **business model**:

- For example, `UNIQUE (room_id, booking_date)` fits an assumption of at most **one** booking per room per entire day. It is too strict if the system rents by time slots. Conversely, if only **overlapping** time intervals are forbidden, a per-day UNIQUE cannot express that rule; you may need range constraints or an appropriate locking/conflict-detection mechanism.
- If only `CONFIRMED` bookings occupy a room, the constraint must reflect that exact condition. A UNIQUE covering cancelled records too can block legitimate rebookings.
- `CHECK` generally suits **single-row** conditions. Rules like "total tickets sold must not exceed capacity," "one doctor must remain on call," or "total debt across all accounts of a customer must not exceed a credit limit" require a multi-row strategy or a different data model.

### 4.1. Check-Then-INSERT Does Not Replace UNIQUE

Two concurrent registration requests both check a username:

```sql
SELECT COUNT(*)
FROM users
WHERE username = 'alice';
-- Both T1 and T2 see 0.
```

Then both run `INSERT`. Without `UNIQUE (username)` or an appropriate concurrency mechanism, duplicate data can appear. With UNIQUE, the DBMS resolves the conflict at write/commit time per its mechanism; the application must catch the duplicate error and return an appropriate message.

Therefore, **pre-reading to display "available" is merely a UX convenience check**. A constraint or properly concurrent write protocol is the real final line of defense.

## 5. MVCC and Snapshots Do Not Guarantee the Latest Data

Databases using **Multi-Version Concurrency Control (MVCC)** can retain multiple logical versions of a row. A transaction reads a snapshot to see a consistent state, rather than always reading the absolute latest value at every instant.

For instance, T1 starts its snapshot while an order is `PENDING`. Then T2 confirms the order as `CONFIRMED` and commits. T1 may still read `PENDING` because it uses its older transaction snapshot. This may be **correct behavior** for the chosen isolation level, yet if the application consequently decides "the order is not confirmed yet so it can be cancelled immediately" without guarding the update condition, concurrency bugs easily follow.

A conditional update explicitly encodes the valid state transition:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE id = 1001 AND status = 'PENDING';
-- Consider cancellation successful only when affected rows = 1.
```

With multiple states and actions, you must define a **state machine** and corresponding transition conditions. Reading state and then issuing an unconditional update can overwrite a state transition that just occurred.

In particular:

- **MVCC does not mean zero locks**: concurrent writes to the same row still contend; locking reads still acquire locks.
- **A consistent snapshot does not mean the snapshot reflects the latest state**.
- **Application-level optimistic locking**, such as `WHERE id = ? AND version = ?` while incrementing `version`, detects updates based on stale versions; it does not automatically guard multi-row constraints.
- When data is read from an **asynchronous replica, cache, or search index**, results can be stale even after the primary database transaction has committed. ACID on the primary does not provide an "immediately read latest value" guarantee across every replica and cache layer.

## 6. Beyond Choosing an Isolation Level: Handling Aborted Transactions

Concurrent transactions do not always commit successfully. When deadlocks, timeouts, serialization failures, or optimistic lock conflicts occur, the DBMS or application may abort a transaction to protect correctness.

For example, T1 locks record A and waits for B, while T2 locks B and waits for A. This is a **deadlock**. The DBMS typically picks one transaction as a victim to break the wait cycle. In that case, the right outcome is **one transaction failing**, not all requests succeeding.

The application must distinguish:

| Situation | Handling Approach |
|---|---|
| Retryable deadlock / serialization failure | Roll back, **re-run the entire transaction**, re-read conditions, and recompute from fresh state. |
| Insufficient stock, insufficient balance, invalid state transition | Return a meaningful business error; do not retry indefinitely. |
| UNIQUE violation due to duplicate operation | Determine whether it is a previously processed request or genuinely conflicting data; respond per API contract. |
| Timeout during commit or connection loss at a sensitive moment | Commit outcome may be **unknown** on the client side; verify using a business identifier / idempotency key instead of blindly resending a side-effecting request. |

Pseudocode illustrating a retry pattern:

```text
for attempt = 1..MAX_ATTEMPTS:
    begin transaction
    try:
        re-read required data
        check all business conditions
        write changes in the same transaction
        commit
        return SUCCESS
    catch retryable_concurrency_error:
        rollback if transaction is still active
        if out of attempts: report retryable failure
        wait a bounded short delay, then retry from the start
    catch business_rule_violation:
        rollback
        return BUSINESS_FAILURE
```

In practice, after certain errors, the DBMS has already marked the transaction aborted or rolled it back, so cleanup depends on the driver/framework. Only retry when the entire operation can safely re-run and the system enforces a retry cap. If the flow includes payment calls, notifications, or external writes, you must handle **idempotency** before enabling retries.

## 7. Durability Does Not Solve Cross-Service Consistency on Its Own

Suppose a ticketing API runs in this order:

1. Write `payment.status = PAID` to the database.
2. Commit succeeds.
3. Send a "ticket paid" message to the message broker.
4. Another service issues the ticket.

If the process crashes between step 2 and step 3, the database has saved `PAID` while the message was never sent. Durability only protects what was committed inside the database; it **does not ensure the broker receives the message**.

The reverse failure can also happen if the application sends the message first and the database transaction rolls back: another service may have acted on an unconfirmed state.

### 7.1. Transactional Outbox

A common technique is writing **both the business change and the outbox event record** in the same database transaction:

```sql
BEGIN;

UPDATE payments
SET status = 'PAID'
WHERE payment_id = 9001
  AND status = 'PENDING';

-- Only insert the event when the state transition condition succeeds.
INSERT INTO outbox_events(event_id, aggregate_id, event_type, payload)
VALUES (:event_id, 9001, 'PaymentConfirmed', :payload);

COMMIT;
```

This example assumes the application verified one payment row successfully transitioned before inserting the event; if the condition is not met, the transaction must take the corresponding business failure branch and not emit `PaymentConfirmed`.

A separate process reads `outbox_events` and publishes to the broker. If the process crashes before sending, the outbox record remains for retry. **However, the outbox itself does not automatically guarantee exactly-once processing**: if the broker receives the event yet the publisher crashes before marking it sent, the message may be re-published. Consumers should deduplicate using `event_id` or a stable business key.

```text
         Same database transaction
       +----------------------------------+
       | Business UPDATE                  |
       | INSERT outbox event              |
       +----------------------------------+
                      |
                    COMMIT
                      |
               Outbox publisher
                      |
                 Message broker
                      |
           Consumer with deduplication
                      |
               Downstream system
```

### 7.2. Sagas, Compensation, and the Limits of Rollback

A workflow spanning multiple services—such as booking a seat, charging payment, and issuing a ticket—can use a **Saga**: each service confirms its own local transaction; if a downstream step fails, the system executes **compensating** actions (such as issuing a refund or releasing the seat).

A compensating action is not a cross-system DB rollback. Refunds may take time, fail, or require reconciliation; an already-sent email cannot be reliably "recalled." Therefore, the design also needs explicit intermediate states (`PENDING_PAYMENT`, `PAYMENT_CONFIRMED`, `REFUND_PENDING`...), replay capability, and handling for prolonged failures.

### 7.3. Durability Does Not Mean Backups Are Unnecessary

Durability guarantees depend on how the DBMS is configured and operated, storage hardware, replication/synchronous commit, logging modes, and failure scenarios. It does not mean that:

- Accidentally deleting committed data can undo itself.
- Every replica has caught up immediately.
- Catastrophes destroying data across multiple locations have no effect.
- Backups, point-in-time recovery, restore drills, or redundancy strategies are unnecessary.

ACID is a **transaction** foundation, not a replacement for data recovery policies and system operations.

## 8. Idempotency: ACID Does Not Prevent the Same Business Request from Being Sent Twice

A client sends a purchase request, the server processes and commits it, yet the HTTP response is lost on the way back. The client times out and retries. The two requests can produce **two completely valid transactions**, each individually ACID, yet the customer ends up with two orders or two charges.

One way to guard against this is attaching a stable **idempotency key** to *a single business intent*, with a unique constraint storing that key in the database:

```sql
CREATE TABLE checkout_requests (
    request_key VARCHAR(100) PRIMARY KEY,
    order_id    BIGINT,
    status      VARCHAR(30) NOT NULL
);
```

When handling a new key, the application creates/guards the request record and performs the business work within an appropriate boundary. Upon receiving the **same key** again, it looks up the recorded outcome or in-progress status and returns the same valid response instead of creating another order. A parameter fingerprint may also be needed to reject reusing the same key with **different request contents**.

Example processing sequence:

```text
POST /checkout
Idempotency-Key: order-req-abc-001

Attempt 1:
  receive key -> process order -> commit -> response lost

Attempt 2:
  receive same key -> detect already processed
                   -> return prior order result
                   -> do not deduct stock/charge again
```

If the flow involves an external payment gateway, leverage the **payment gateway's idempotency key** (if supported) along with status reconciliation. Placing a unique key only in your internal database cannot by itself stop the payment gateway from re-executing a previous API call.

## 9. Synthesis Example: Selling the Last Item

Consider the requirements: **every product has non-negative stock, one checkout request creates at most one order, and after the order is created successfully the system sends a notification**.

A preliminary design can combine safeguards at different scopes:

| Rule / Risk | Safeguard | Why ACID Alone Is Insufficient |
|---|---|---|
| Do not sell when out of stock | `UPDATE inventory SET available = available - :qty WHERE available >= :qty`; verify affected row count | A transaction can still perform an invalid write if conditions are not checked. |
| Prevent negative stock | `CHECK (available >= 0)` | The DBMS only enforces constraints that actually exist. |
| Stock deduction and order creation succeed or fail together | One database transaction wrapping both changes | Two separate autocommit statements are not atomic as a single unit. |
| Client retries checkout after timeout | Idempotency key with unique constraint and prior-result lookup | Two valid transactions are not automatically recognized as the same intent. |
| Send notification after order commits | Outbox written in the same transaction as the order, separate publisher | Database commit does not commit a message broker or email. |
| Deadlock or serialization failure occurs | Retry the entire transaction under a bounded policy | Some transactions must abort to preserve isolation; not every request commits. |
| Timely UI state in cache/replica | Read-from-primary policy or proper cache sync/invalidation | Durability on the primary does not mean replicas and caches updated instantaneously. |

Simulated order-saving flow:

```text
BEGIN TRANSACTION

1. Register new request_key under unique constraint.
   If the key already exists, branch to looking up the prior result.

2. UPDATE inventory
      SET available = available - requested_quantity
      WHERE product_id = ... AND available >= requested_quantity
   Require exactly 1 row updated; otherwise ROLLBACK.

3. INSERT orders(..., request_key, status = 'CREATED')

4. INSERT outbox_events(..., event_type = 'OrderCreated')

COMMIT

Outside transaction:
5. Publisher sends OrderCreated; consumer handles duplicates safely.
```

In a real implementation, duplicate-key branches, ambiguous commit errors, in-progress request states, and external payment steps must all have explicit handling contracts. **These measures complement ACID to protect concrete business conditions; they are not a "higher level of ACID."**

## 10. How to Reason When Designing Business Transactions

Before claiming "it's wrapped in a transaction so it's safe," analyze step by step:

1. **Write invariants as testable statements.** For example, "`inventory.available >= 0`" differs from "confirmed orders must not exceed actual seats"; the two rules have different data scopes.
2. **Identify everything that can modify the data.** Two HTTP requests, background jobs, batch imports, webhooks, or another service can all create concurrency.
3. **Identify actual transaction boundaries.** Are reads, checks, and updates on the same connection and inside the same transaction? Are any operations external to the DB?
4. **Place invariants close to the data.** Use `NOT NULL`, `CHECK`, `UNIQUE`, and `FOREIGN KEY` whenever expressible; use atomic updates, locking, or versioning to guard conditional changes; use `SERIALIZABLE` when serial equivalence is required.
5. **Base isolation choices on actual DBMS behavior.** Isolation level names alone are insufficient to deduce every interaction among snapshots, read locks, write locks, and range locks.
6. **Define conflict outcomes.** Out-of-stock, duplicate requests, serialization failures, and ambiguous commits must have distinct branches. Retries must be bounded and side-effect safe.
7. **Distinguish intra-DB consistency from cross-system consistency.** Payments, messages, emails, caches, and replicas need additional protocols; you may have to embrace eventual consistency with intermediate states and reconciliation.
8. **Evaluate a concrete concurrent schedule.** Imagine T1 and T2 both reading a valid condition, then each writing part of the data. If both commit, does the invariant still hold?

A very useful question is: **if this transaction runs alone, is the outcome right?** If not, `SERIALIZABLE` will not fix it either. If it is right when run alone, ask next: **when two transactions run concurrently, can a commit schedule exist that breaks the rule?** The answer guides choosing appropriate isolation, locks, conditional updates, and constraints.

## 11. Conclusion

**ACID guarantees essential transactional properties, yet does not by itself define business correctness.** Atomicity applies only to changes within one transaction; consistency requires properly declared constraints and logic; isolation offers varying guarantee levels and can cause transactions to abort; durability does not cover services outside the DB or every operational scenario.

To build reliable workflows, combine **clear transaction boundaries**, **appropriate constraints**, **atomic updates or conflict control**, **an isolation level matched to the invariants**, plus **idempotency and cross-service communication mechanisms**. Only when each business rule is explicitly expressed and guarded by concrete mechanisms does a system have solid grounds to claim correctness under concurrency and failure.
