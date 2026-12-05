# Avoid Using the Session as the Sole Source of Truth for Balances, Inventory, or Business Invariants

Spring Session helps applications share session state across multiple instances using Redis, JDBC, or another repository. That solves restoring `HttpSession`/`WebSession` when a subsequent request hits a different node. However, a session remains state for user interaction; it is not the place to guarantee correctness of business transactions.

Never store account balances, inventory quantities, limits, payment statuses, or critical invariants solely in the session and treat them as authoritative data. Sessions can expire, be invalidated, be deleted, be overwritten by concurrent requests, or fail to save. Two requests can read the same stale snapshot and write back different values. A shared session store does not automatically provide business transactions, update locks, or change-merging mechanisms.

The authoritative source (source of truth) for balances, inventory, and business state must reside in a datastore with an appropriate consistency model—typically a relational database with transactions, constraints, and atomic update operations. The session may hold reference IDs, temporary choices, or UI data to improve the experience; before executing a transaction, the server must read and validate against the authoritative source.

## 1. Distinguishing Session State and Business State

A session is designed to maintain context across multiple requests from the same client. For example, an application may store:

- the active shopping cart ID;
- the wizard flow ID and current UI step;
- language or display preferences;
- a reference ID to a quote or order already created in the database;
- ephemeral data that can be recomputed or reloaded.

The following values require a reliable business data source:

- balances and spendable funds;
- sellable inventory quantities;
- reserved or allocated quantities;
- prices, taxes, discounts, and payable totals;
- credit limits, quotas, or usage limits;
- order, payment, refund, and transfer statuses;
- resource ownership relationships and approval permissions.

| Data | Can It Be Placed in the Session? | Authoritative Source Should Be |
|---|---|---|
| `cartId` | Yes, as a reference ID | Cart and cart-item tables |
| `selectedLocale` | Yes | User preference or session |
| `displayedCartTotal` | Only for temporary display; must be recalculated | Current prices, taxes, and discounts in database/pricing service |
| `availableQuantity` | Do not use as the sales-deciding value | Inventory and reservation records |
| `accountBalance` | Do not use as spendable balance | Ledger/balance updated in a transaction |
| `lastOrderId` | Yes, as a navigation link | Orders table |
| `isAdmin` | Do not use as authorization | `Authentication` and server-side authorization policies |

An attribute may be cached in the session to reduce data fetches, but a cache must be treated as a potentially stale copy. When performing critical operations, the server must re-validate against the authoritative source.

## 2. Why Doesn't a Session Guarantee Business Invariants?

A business invariant is a condition that must always hold after every valid transaction. Examples:

- inventory quantity must never be negative;
- available balance must not drop below allowed limits;
- a payment request must not be recorded as successful twice;
- a voucher code may be used at most the allowed number of times;
- an order must not transition from `CANCELLED` to `SHIPPED` without a valid workflow.

Sessions are unsuitable for enforcing these invariants because:

1. **Concurrent requests:** two requests can restore the same session before either saves changes.
2. **Multiple instances:** Redis/JDBC lets nodes share data, but it does not automatically lock the whole session or merge objects read at different times.
3. **Save timing:** session changes are usually persisted at a flush/save point managed by the filter or `WebSession` lifecycle. That moment may differ from the business service transaction.
4. **Expiration and logout:** the session can be deleted while business data must continue to exist.
5. **Session store failures:** Redis or the session database may become unavailable; that must never corrupt balances or inventory.
6. **Request retries:** clients may resend a request on timeout without knowing whether the previous transaction committed.
7. **Version changes:** session attributes may become incompatible during rolling deployments, whereas business data must be preserved long term.

Spring Session solves session storage and restoration. It does not turn a session into a transactional aggregate, provide optimistic locking per business rule, or guarantee an operation executes only once.

## 3. Lost Update Example When Holding Inventory in the Session

Suppose stock has 1 item and two users open the checkout page simultaneously. Both sessions store `availableQuantity = 1`.

```mermaid
sequenceDiagram
    participant A as Buyer A's Session
    participant B as Buyer B's Session
    participant R as Session repository
    participant DB as Business database
    A->>R: Read availableQuantity = 1
    B->>R: Read availableQuantity = 1
    A->>A: Subtract 1, leaves 0
    B->>B: Subtract 1, leaves 0
    A->>R: Save availableQuantity = 0
    B->>R: Save availableQuantity = 0
    Note over A,B: Both requests believe they reserved the item
    Note over DB: No atomic inventory update was executed
```

The final session value may be `0`, yet both buyers were told they succeeded. A plausible-looking final number does not prove the invariant held. The session lacks the context to decide which request had the right to buy the last item.

If inventory is stored in the database, both requests must contend on the same record or a reservation resource. The database can serialize updates on that row, and the update condition ensures only one request succeeds.

## 4. Updating Inventory with an Atomic Statement

A straightforward approach is a conditional update statement. Example with an `inventory` table:

```sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available_quantity >= :quantity;
```

The application checks the updated row count:

- `1`: the database deducted the requested quantity; proceed to create the reservation or order in the same transaction.
- `0`: SKU does not exist or available stock is insufficient; return an appropriate rejection.

The condition `available_quantity >= :quantity` is evaluated together with the update operation. Two transactions contending on the same row cannot both deduct the final unit if the database executes the statement atomically per its transaction semantics.

Example Spring service using `JdbcTemplate`:

```java
@Service
public class InventoryService {

    private final JdbcTemplate jdbc;
    private final ReservationRepository reservations;

    public InventoryService(JdbcTemplate jdbc,
                            ReservationRepository reservations) {
        this.jdbc = jdbc;
        this.reservations = reservations;
    }

    @Transactional
    public Reservation reserve(String sku, int quantity, UUID requestId) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        int updated = jdbc.update("""
                UPDATE inventory
                SET available_quantity = available_quantity - ?,
                    version = version + 1
                WHERE sku = ? AND available_quantity >= ?
                """, quantity, sku, quantity);

        if (updated != 1) {
            throw new InsufficientInventoryException(sku);
        }

        return reservations.create(sku, quantity, requestId);
    }
}
```

The example assumes `ReservationRepository` uses the same database and transaction manager. If creating the reservation fails, the exception rolls back the transaction, including the inventory deduction. In production, `requestId` must also be protected by a unique constraint/idempotency check so retries do not create duplicate reservations.

Add a database constraint as a final line of defense:

```sql
ALTER TABLE inventory
ADD CONSTRAINT inventory_available_nonnegative
CHECK (available_quantity >= 0);
```

Constraints protect data even if another code path forgets to check. Never rely solely on controller validation or a session's `availableQuantity` value.

## 5. Inventory Reservations Are Time-Bounded Business Data

The cart can reside in the session, but reserving stock requires a separate reservation record. A reservation typically includes:

- a unique ID;
- SKU and quantity;
- associated user or order;
- status `ACTIVE`, `CONFIRMED`, `RELEASED`, or `EXPIRED`;
- creation timestamp and expiration timestamp;
- an idempotency key or business key.

Session TTL is not reservation TTL. A user may close the browser or log out while a reservation still must be released according to policy. Conversely, a session may remain valid after a reservation has already expired.

Typical workflow:

1. A transaction decrements `available_quantity` and creates an `ACTIVE` reservation with `expires_at`.
2. When payment succeeds, a transaction transitions the reservation to `CONFIRMED` and creates order/fulfillment records per rules.
3. If time runs out without confirmation, a business job transitions the reservation to `EXPIRED` and returns the quantity to inventory inside a transaction.
4. If the user cancels, transition status to `RELEASED` and restore quantity exactly once.

The reservation-release job must apply a status condition so stock is never restored twice. For instance, update only rows moving from `ACTIVE` to `EXPIRED`; only the transaction that actually updates one row increments available quantity back.

## 6. Account Balances Must Have Their Own Authoritative Source

Do not store `balance = 1000000` in the session and deduct money there. Two concurrent withdrawal requests could read the stale balance and both allow withdrawal, or one request could overwrite the other's result.

For financial systems, the authoritative source is typically a ledger recording immutable entries. Each transfer creates balanced entries between source and destination accounts. The displayed balance can be summed from the ledger or stored in a projection updated inside the same transaction.

Key principles:

- Use `BigDecimal` or smallest integer currency units (minor units) instead of `float`/`double`.
- Bind amounts to currency; never add different currencies without explicit conversion rules.
- Record debit and credit entries within the same transaction.
- Use foreign keys and constraints to protect ledger integrity.
- Use unique transaction/reference IDs to prevent recording the same transaction twice.
- Disallow negative balances when account policy forbids them; enforce checks directly inside the transaction.
- Maintain an audit trail and never arbitrarily edit/delete historical entries; issue reversing entries when adjustments are needed.

Example updating available balance via an atomic conditional update:

```sql
UPDATE account_balance
SET available_amount = available_amount - :amount,
    version = version + 1
WHERE account_id = :accountId
  AND currency = :currency
  AND available_amount >= :amount;
```

Only when exactly one row is updated does the service proceed to write debit/credit ledger entries in the same transaction. A `CHECK (available_amount >= 0)` constraint provides extra protection if negative balances are prohibited. In real systems, explicitly model fees, limits, pending amounts, holds, and in-flight transactions; a single balance column may not capture the full domain.

## 7. What Do Database Transactions Protect?

`@Transactional` establishes commit/rollback boundaries for operations participating in the same transaction manager. For example, updating inventory, creating a reservation, and writing an outbox record can commit or roll back together if they share the same database resource.

```java
@Transactional
public Order placeOrder(PlaceOrderCommand command) {
    inventoryService.reserve(command.sku(), command.quantity(), command.requestId());
    Order order = orderRepository.create(command);
    outboxRepository.add(OrderPlaced.from(order));
    return order;
}
```

For atomicity to hold:

- repositories must share the same transaction manager or use an explicitly designed distributed transaction mechanism;
- the method must be invoked through the Spring proxy so `@Transactional` takes effect;
- do not manually commit partial work before required steps finish;
- exception and rollback rules must match the failure modes;
- avoid long network calls while holding database locks whenever possible.

Database transactions do not automatically span a Redis session store. Even when Spring Session JDBC uses the same database, session saving typically follows the filter/response lifecycle and may run after the service transaction finishes. Do not assume `HttpSession` updates and order inserts commit together merely because both can use JDBC.

## 8. Do Not Use Session TTL to Determine Transaction Validity

Session TTL only states that a session may no longer be restored after a period of inactivity. It is not the deadline for an order, reservation, invoice, or payment transaction.

Examples:

- A user places an order and closes the browser. The order must still exist and be processed.
- A user logs out while a payment is awaiting confirmation. The backend must still accept valid callbacks and update order status.
- Session expiration does not automatically return reserved stock unless a business job performs the state transition.
- An active session does not mean prices in the cart are still valid or inventory remains sufficient.

Store business deadlines in the database using `expires_at`, status columns, and corresponding processing jobs. Jobs must be idempotent and use transactions/status conditions so no transition executes twice.

## 9. Using the Session Safely as a Cache or Cart Context

The session can store the cart ID:

```java
HttpSession session = request.getSession(true);
session.setAttribute("cartId", cart.getId());
```

At checkout, the server loads the cart from the database by `cartId`, verifies ownership, current prices, product availability, taxes, vouchers, and inventory. Never take the total or unit prices from the session as the final authoritative figures.

A checkout payload might contain `cartId`, shipping address, and shipping method. The server must verify the address belongs to the principal, compute fees and totals from trusted data, and reserve stock inside a transaction. If the cart changed or prices expired, return a business error asking the user to reconfirm.

If caching a value in the session for fast display, store a version or timestamp alongside it to know how stale it is. A cache must never authorize a transaction without re-validating against the authoritative source.

## 10. Idempotency When Clients Retry

Clients may resend requests due to timeouts, network drops, or missed responses even though the transaction already committed. If an order-creation or transfer endpoint is not idempotent, retries can create two transactions.

A common pattern is an idempotency key:

1. The client generates a unique key for a transaction intent and sends it with the request.
2. The server stores the key along with operation, principal, payload hash, and result in the database.
3. A unique constraint prevents the same key from being processed as a new transaction a second time.
4. If the key already exists with the same payload, return the recorded result.
5. If the same key arrives with a different payload, reject it because the client is misusing the key.

Example schema:

```sql
CREATE TABLE idempotency_record (
    idempotency_key VARCHAR(100) PRIMARY KEY,
    principal_id VARCHAR(100) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    operation_status VARCHAR(30) NOT NULL,
    result_reference VARCHAR(100),
    created_at TIMESTAMP NOT NULL
);
```

Insert the idempotency record and update business data within the same transaction. Storing keys only in the session fails if the session expires, is deleted, or another request misses the update; a database unique constraint is the system-level deduplication barrier.

## 11. Outbox for Post-Commit Events

After creating an order or reserving inventory, the application may need to emit messages to shipping, payment, or notification services. Publishing a message directly before transaction commit risks another system receiving an event for a transaction that later rolls back. Publishing after commit risks losing the event if the process crashes right before sending.

The transactional outbox solves this by writing business data and an outbox record in the same transaction. A worker reads the outbox, publishes the message, and marks it processed. The worker must tolerate duplicate sends; consumers must also be idempotent.

The session may store `lastOrderId` so the UI shows a link to the order. It does not replace an outbox, prove a message was sent, or act as a transaction log.

## 12. Optimistic Locking and Pessimistic Locking

When updating contended data, two techniques are commonly used:

| Technique | How It Works | Appropriate When |
|---|---|---|
| Optimistic locking | Each row has a version; update succeeds only if the version hasn't changed | Conflicts are relatively infrequent and safe retries are possible |
| Pessimistic locking | Database locks the row, e.g. `SELECT ... FOR UPDATE`, for the active transaction | Operations on hot resources must be serialized and transactions are short |

With JPA, you can use `@Version`:

```java
@Entity
public class InventoryItem {
    @Id
    private String sku;

    private int availableQuantity;

    @Version
    private long version;
}
```

If two transactions both read version 4, the first to commit updates the version to 5. The other cannot update against the stale version and receives an optimistic locking failure. The application can reload and retry if business rules permit; retries must start in a new transaction without repeating external side effects.

Pessimistic locking can use `SELECT ... FOR UPDATE` inside short transactions. Never hold locks while waiting for users, calling payment APIs, or sending emails. If transactions run long, lock contention and deadlocks degrade throughput.

## 13. Why Is a Distributed Session Store Not a Distributed Lock?

Spring Session shares sessions so multiple instances can read the same data. That does not mean the repository locks the session throughout controller execution. Two nodes can still restore the same snapshot, process independently, and save changes.

Never treat "having the same session ID" as a mutex lock. If a business flow genuinely needs a distributed lock, pick a locking mechanism with leases/timeouts, fencing tokens, and explicit crash handling; however, prefer database transactions and constraints whenever the invariant lives in that database. Distributed locks do not replace final database constraints because a lease can expire while a stale worker keeps running.

For inventory, conditional updates and `CHECK` constraints are usually simpler than locking the whole session. For balances, ledgers and transactions provide far better history and auditability than locking around a session attribute.

## 14. Do Not Mix Session Data with Resource Access Permissions

The session may hold `cartId`, `draftId`, or `lastOrderId`, yet the server must still verify the resource belongs to the current principal. Never trust `ownerId`, `accountId`, or `role` sent by the client. Use `Authentication` to identify the principal, then query the resource with appropriate ownership or authorization predicates.

Example:

```java
@PreAuthorize("hasAuthority('ORDER_READ')")
public OrderView findMyOrder(UUID orderId, AppPrincipal principal) {
    return orderRepository.findViewByIdAndOwnerId(
                    orderId, principal.userId())
            .orElseThrow(OrderNotFoundException::new);
}
```

In this example, `principal` comes from the `Authentication` verified by Spring Security. The query binds both order ID and owner ID so it never exposes another user's data merely because the client knows an order ID.

## 15. Failures When Session Store and Business Database Go Out of Sync

Common scenarios:

| Situation | What Can Happen | Proper Design |
|---|---|---|
| Business transaction commits, session save fails | Order was created, but `lastOrderId` was not saved | Query orders by principal on the next request; use idempotency on retries |
| Session saves checkout step, database rolls back | Session claims next step even though order wasn't created | Read order status from database and rebuild UI state |
| Redis loses session data | User must re-authenticate or restore context | Business records still exist and reload after authentication |
| Session expires while reservation is active | Reservation still holds stock | Dedicated reservation job releases stock based on `expires_at` |
| Two requests update session concurrently | One attribute overwrites another change | Move invariants into business-store transactions/atomic updates |
| Client retries after timeout | Same operation may be submitted twice | Idempotency key with unique constraint |
| Stale role in session | User retains a revoked authority | Revoke/refresh `SecurityContext` and verify current permissions |

The key takeaway is that each system can fail independently. Never design logic assuming the session store and business database always commit or roll back together.

## 16. Testing Concurrency and Invariants

Tests must verify final database state, not just HTTP responses or session attributes. For example, initial stock is 10 units; send 50 concurrent requests each reserving 1 unit. Expected result: exactly 10 reservations succeed, 40 requests are rejected, and stock is non-negative.

Scenarios to include:

| Test Case | How to Execute | Invariant to Verify |
|---|---|---|
| Inventory contention | Multiple requests reserve the same SKU | `available_quantity >= 0`; total reservations do not exceed sellable stock |
| Balance contention | Multiple debits on the same account | Does not violate balance/limit policy |
| Retried request | Resend the same idempotency key multiple times | Only one business transaction is recorded |
| Two sessions for one user | Two browsers/sessions check out simultaneously | Outcome is decided by the database, not session snapshots |
| Session save failure | Let business commit, then make session store unavailable | Business data remains consistent; session error handled separately |
| Business rollback | Induce failure after inventory deduction before reservation insert | Both changes in the same transaction roll back |
| Expired reservation | Run reservation cleanup multiple times | Stock is released only once |
| Two instances | Send requests across nodes A and B | Constraints and transactions still preserve invariants |
| Logout/session expiry | Delete session while order is processing | Order status does not depend on session staying alive |
| Optimistic conflict | Two transactions update version concurrently | One transaction hits conflict and retries per rules |

A load test can use a barrier so multiple workers start almost simultaneously. After completion, read business tables directly and sum totals to confirm invariants. Do not check only that 10 responses succeeded; verify actual reservation counts, ledger entries, and inventory.

## 17. Observability and Operations

Monitor metrics at both layers:

**Session layer:** active sessions, session lookup/save failure rates, Redis or JDBC latency, expired sessions, attribute sizes, serialization failures, and cross-instance errors.

**Business layer:** succeeded/rejected transactions, optimistic conflict counts, deadlocks, lock waits, constraint violations, idempotency replays, reservation backlogs, and transaction latencies.

Never log session IDs, cookies, tokens, or sensitive balances. Use correlation IDs/request IDs and business transaction IDs to tie logs together. If session saving fails after business commit, metrics must clearly distinguish the two outcomes instead of logging a generic request success/failure.

During incidents, identify the authoritative source before repairing data. Never copy balances or inventory from sessions back into the database to "recover," as sessions may contain stale snapshots. Recover from ledgers, transaction logs, backups, or authoritative business systems.

## 18. Design Principles

- Use Spring Session for interaction context, never as the sole source of truth for balances, inventory, limits, or transaction status.
- Store authoritative business data in the database or service that owns the invariant.
- Perform checks and updates inside an appropriate transaction.
- Use conditional updates, optimistic/pessimistic locking, and constraints to guard contended data.
- Use reservation records with dedicated statuses and deadlines; never equate reservation TTL with session TTL.
- Use ledgers/auditing for balances and financial transactions; avoid floating-point types for money.
- Use idempotency keys enforced by unique constraints for retryable requests.
- Write outbox records in the same transaction when durable post-commit events are needed.
- Store only reference IDs or temporary caches in the session; re-validate authoritative data before checkout/charge/approve.
- Never treat a shared session repository as a distributed lock or business transaction.
- Never assume Spring Session saves and `@Transactional` services commit together automatically.
- Test concurrency, failures, retries, and multiple instances by verifying final state in the business database.

Spring Session helps maintain user context across requests and instances, but invariants like non-negative balances, non-negative inventory, or exactly-once transaction recording must be protected where business data lives. Let the session hold references and UI state; let database transactions, constraints, ledgers, idempotency, and synchronization mechanisms decide transaction outcomes. Even when a session expires or fails to save, business data must remain accurate and recoverable from its authoritative source.
