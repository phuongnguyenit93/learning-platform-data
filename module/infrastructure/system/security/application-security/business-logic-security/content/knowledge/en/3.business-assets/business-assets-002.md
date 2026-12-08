# Inventory and Scarce Resources in Business Logic Security

## 1. Why Are These Assets That Must Be Protected?

**Inventory and scarce resources** are resources with finite quantity, capacity, or usage time that a system distributes to users. Beyond physical goods in a warehouse, they include seats, accommodation rooms, appointment slots, participation quotas, promotional redemptions, or the processing capacity of a service.

A business logic flaw can cause the system to:

- Commit to selling more than the available supply.
- Assign the same seat or time slot to multiple people.
- Allow one party to hold most of the resource without completing transactions.
- Restore resources multiple times from a single cancellation.
- Let a user claim or release another user's portion of a resource.
- Continue accepting payment after the allocated resource has already been given to someone else.

The harm does not necessarily appear as data loss or a server crash. The API may still respond quickly while legitimate customers cannot purchase anything because the entire stock is held in reservations. This is damage to **resource availability at the business level**.

OWASP cites buying out high-demand inventory and hoarding booking slots as examples of abusing sensitive business flows. See [OWASP API6:2023 — Unrestricted Access to Sensitive Business Flows](https://api-security.owasp.org/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/).

This lesson belongs to the **Business Assets** chapter, module **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY**. The objective is to identify finite assets, write protective invariants, and connect them with object-level authorization, state machines, transactions, idempotency, and abuse testing.

## 2. Identifying the Exact Resource Being Distributed

### 2.1. Not Every Resource Needs Only a Counter

| Resource Type | Scarcity Unit | What Must Be Protected |
| --- | --- | --- |
| Homogeneous goods | Quantity per SKU and warehouse | Total holds and allocations do not exceed usable supply |
| Named seats | One seat in an event | No two active commitments on the same seat |
| Rooms or appointments | Resource within a time interval | No overlapping bookings beyond capacity |
| Promotional redemptions | One entitlement per campaign and subject | Do not grant beyond total redemptions or per-subject limit |
| Service quota | Units per customer and period | Do not consume beyond granted entitlement |
| Processing capacity | Number of executing tasks | Do not let one party monopolize capacity outside policy |

For a SKU with many interchangeable units, a counter is a natural model. For a specific seat, knowing “one seat remains” does not prove seat A12 does not already belong to someone else. For appointments, two bookings with different start times can still overlap.

### 2.2. Questions to Answer Before Designing

- Which organization, warehouse, event, or period does the resource belong to?
- Is the resource fungible or individually identifiable?
- When is a user merely expressing intent, when is a hold placed, and when is supply committed?
- How long is the reservation TTL, can it be extended, and under what conditions?
- What releases the resource: cancellation, expiration, payment failure, or another workflow?
- Does the system permit backorders, waitlists, or policy-based overbooking?
- Are there limits per buyer, organization, campaign, or the whole system?

This lesson uses a **no-overselling and no-overbooking** model. If the business intentionally allows those practices, it must separately specify limits, obligations, and shortage handling; a non-negative invariant from an example cannot replace real policy.

## 3. Inventory Model: On-Hand, Held, and Allocated

### 3.1. Distinguishing Three Quantities

Consider one SKU at one warehouse belonging to one organization:

- **`on_hand`**: stock currently present and accepted as usable to fulfill commitments, including free stock, reserved stock, and allocated-but-unshipped stock.
- **`held`**: portion temporarily held for open reservations.
- **`allocated`**: portion already allocated to accepted orders but not yet shipped out of the warehouse.

The quantity available for new reservations is:

```text
available = on_hand - held - allocated
```

Damaged, quarantined, or uninspected stock must not be implicitly included in `on_hand` in this model. Real warehouse systems may have more status groups; what matters is clearly defining which group is eligible for sale.

Do not subtract “paid quantity” a second time in the formula if those orders are already counted in `allocated`. Groups must have non-overlapping boundaries.

### 3.2. Basic Invariants

```text
on_hand >= 0
held >= 0
allocated >= 0
held + allocated <= on_hand

held = sum of quantities of reservations actively occupying holds
allocated = sum of allocated quantities not yet shipped and not yet released
```

Aggregate equalities must be evaluated at a consistent data snapshot. Reading the counter and then reading the reservation list at a different moment can create apparent discrepancies while the system is active.

Invariants are not merely “inventory is non-negative”. If `held` increases without a corresponding reservation record to look up and release later, stock can become permanently stuck even though all counters remain non-negative.

### 3.3. Quantity Transition Example

| Step | `on_hand` | `held` | `allocated` | `available` |
| --- | ---: | ---: | ---: | ---: |
| Initial | 10 | 0 | 0 | 10 |
| Reserve 3 items | 10 | 3 | 0 | 7 |
| Accept order, convert 3 to allocated | 10 | 0 | 3 | 7 |
| Another customer reserves 2 | 10 | 2 | 3 | 5 |
| 2-item reservation expires and releases | 10 | 0 | 3 | 7 |
| Ship 3 allocated items | 7 | 0 | 0 | 7 |
| Receive 1 returned item, passes inspection, restocked | 8 | 0 | 0 | 8 |

Converting from held to allocated does not reduce available quantity a second time. Shipping reduces both `on_hand` and `allocated`, so it does not change what is available to other customers.

Canceling an allocated-but-unshipped order can decrease `allocated` per policy; it does not increase `on_hand` because the goods never left the warehouse. After shipment, refunding and receiving returned goods are two separate operations.

## 4. Abuse Patterns to Account For

| Behavior | Rule at Risk of Violation |
| --- | --- |
| Sending concurrent requests to buy the last item | Allocations do not exceed supply |
| Using negative or out-of-range quantities | Do not manufacture stock by manipulating quantity |
| Repeating cancellation requests or expiration messages | Each reservation is released only once |
| Modifying `reservationId`, `warehouseId`, or `tenantId` | Operate only within granted scope |
| Creating many reservations without paying | Do not hoard resources outside policy |
| Continuously extending reservations | Hold duration has limits and justification |
| Submitting payment after reservation was reassigned | Only accept commitments backed by valid resources |
| Calling allocation API directly, skipping confirmation | Only transition states per valid workflow |
| Canceling to free stock then replaying old confirmation | Terminated reservations must not be arbitrarily revived |
| Ordering per SKU separately to bypass campaign limits | Limits must be enforced at the right scope |

Callers may use real accounts, well-formed requests, and moderate traffic volume. Even a single duplicate release can create phantom inventory.

Unintentional scenarios produce the same symptoms: double-clicking by users, client retries after timeout, queue message redelivery, or late webhooks. Protective mechanisms must preserve the rules in both cases.

## 5. Reservation Lifecycle

### 5.1. Every Reservation Is a Scoped Resource Hold

A reservation should contain at minimum:

- Stable ID, organization, and reserving subject.
- Resource and held quantity.
- Creating business operation, status, and expiration time.
- Order or allocation reference once committed.
- Data supporting idempotency and traceability.

Do not merely store a cache key with a TTL and forget the relationship between that key and the inventory counters.

### 5.2. Simple State Model

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Resource held successfully
    ACTIVE --> COMMITTED: Convert hold to allocation
    ACTIVE --> RELEASED: Valid cancellation
    ACTIVE --> EXPIRED: Expired and released
    COMMITTED --> [*]
    RELEASED --> [*]
    EXPIRED --> [*]
```

`COMMITTED` here means the hold has been converted into an allocation, not that the goods have shipped. Orders or allocations have their own lifecycle for shipping, cancellation, and exception handling.

A reservation may leave `ACTIVE` only once. Repeated requests can return the current state or previous result per the API contract, but must not decrement or increment resources again.

### 5.3. TTL Does Not Automatically Execute Business Release

Reaching `expires_at` only determines that a reservation is no longer eligible to be confirmed under the time-limit policy. The database does not automatically synchronize counters merely because time has passed.

If the expiration worker runs behind, the held portion may remain in `held` until the release transaction completes. This temporarily reduces availability but prevents double allocation.

If you want expired portions to count as immediately available upon a new request, that request must participate in an atomic reclaim-and-update mechanism. Do not subtract expired reservations in display calculations and treat that number as distributable entitlement without updating the source state.

### 5.4. Confirmation and Expiration Can Contend

```text
Flow A: confirm the reservation.
Flow B: mark reservation expired and return the resource.
```

Both must contend for the same transition out of `ACTIVE` via locking or conditional state updates. Only the winning flow updates the corresponding counters within the same transaction; the losing flow re-reads the outcome and handles it per contract.

The expiration evaluation point must be clearly defined: evaluated when the server receives the request, when acquiring the state transition, or under another rule. Use a trusted time source and check at the corresponding decision point; never accept `clientNow` to prolong a hold.

In this lesson's model, the system evaluates the deadline at the point of winning the state transition. A request arriving early but waiting too long on a lock may no longer qualify when processed.

## 6. Atomic Reservations at the Authoritative Data Source

### 6.1. Why Read-Then-Write Can Fail

The following pseudocode has a race window:

```java
StockSnapshot stock = inventory.load(stockKey);

if (stock.available() >= quantity) {
    reservations.insertNew(stockKey, quantity);
    inventory.saveHeld(stockKey, stock.held() + quantity);
}
```

If one item remains, two transactions can both read `available == 1` and both create reservations. Overwriting writes can even leave `held` equal to 1 despite two reservations existing, preventing counter checks from immediately spotting the mismatch.

Wrapping the above in a transaction is insufficient if the read mode and isolation level do not prevent that interleaving. Resource contention decisions must be placed inside an appropriate atomic mechanism.

### 6.2. Counter Table Example

The following example uses PostgreSQL and assumes each row uniquely represents one SKU at one warehouse of one organization:

```sql
CREATE TABLE inventory (
    tenant_id UUID NOT NULL,
    warehouse_id UUID NOT NULL,
    sku_id UUID NOT NULL,
    on_hand BIGINT NOT NULL,
    held BIGINT NOT NULL DEFAULT 0,
    allocated BIGINT NOT NULL DEFAULT 0,

    PRIMARY KEY (tenant_id, warehouse_id, sku_id),

    CHECK (on_hand >= 0),
    CHECK (held >= 0),
    CHECK (allocated >= 0),
    CHECK (held <= on_hand - allocated)
);
```

The last condition expresses `held + allocated <= on_hand` without adding two large counters. Numeric fields are all `NOT NULL`.

These constraints only protect values within the same row. They do not prove that counters equal the sum of reservation and allocation records. PostgreSQL also notes the limitations of `CHECK` when constraining data across other rows. See [PostgreSQL 18: Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html).

The reservation table needs a unique ID, link to the exact inventory row, owning subject, positive quantity, status, expiration, and business identifier. Foreign key and unique constraints must accurately reflect the model's scope.

### 6.3. Conditional Update

Inventory can be claimed using the statement:

```sql
UPDATE inventory
SET held = held + :quantity
WHERE tenant_id = :tenantId
  AND warehouse_id = :warehouseId
  AND sku_id = :skuId
  AND :quantity > 0
  AND :quantity <= :perReservationLimit
  AND on_hand - held - allocated >= :quantity
RETURNING on_hand, held, allocated;
```

The `:name` tokens are illustrative placeholders for the data access layer; bind them using your library's parameterization mechanism rather than concatenating SQL strings.

The backend must:

1. Authenticate the subject and verify permissions within the resource scope.
2. Claim idempotency processing rights for the request before mutating stock.
3. Check or update the subject's total limit if applicable.
4. Execute the update above and require exactly one row returned.
5. Create the reservation with server-accepted quantity, scope, and expiration.
6. Save the idempotency result and required events.
7. Commit local changes in the same transaction.

If the statement returns no rows, a successful reservation must not be created. That may be due to insufficient availability or unmet conditions; the response must align with authorization policy and the API contract.

If creating the reservation or saving the limit fails, the entire transaction must roll back. Never catch a conflict error, commit the `held` increment anyway, and return an old reservation as if everything were consistent.

In PostgreSQL under Read Committed, an `UPDATE` encountering a row being updated by another transaction waits and re-evaluates the condition against the new version after the other commits. This supports the single-row conditional update pattern. See [PostgreSQL 18: Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html).

This mechanism does not automatically protect multi-row rules. For example, two SKUs may each reserve stock properly, yet the total quantity held by one customer could still exceed a limit if the customer counter is not coordinated.

### 6.4. Increments, Transfers, and Releases Must Share One Model

| Operation | Counter Mutation |
| --- | --- |
| Create reservation of quantity `q` | `held += q` |
| Reservation canceled or expired | `held -= q` |
| Convert reservation to allocation | `held -= q; allocated += q` |
| Cancel unshipped allocation | `allocated -= q` |
| Ship allocation | `allocated -= q; on_hand -= q` |
| Restock sellable inventory | `on_hand += q` |

Every mutation must accompany the corresponding state transition or business record in the same local transaction. Do not let clients arbitrarily choose adjustment types and quantities to apply directly to counters.

For example, an expiration worker must:

- Claim the transition of a reservation that is `ACTIVE` and genuinely expired.
- Take the quantity from the protected reservation, not from a client-supplied message.
- Decrement `held` on the exact resource and mark `EXPIRED` in the same transaction.
- If the reservation is already terminated, do not decrement `held` again.

If a physical inventory adjustment would drop `on_hand` below held and allocated quantities, the model must not silently ignore the constraint. It must route to a shortage, cycle-count, and authorized commitment-handling workflow.

### 6.5. Multiple Resources in One Transaction

Orders with multiple SKUs or bundles must specify clearly: all-or-nothing reservation or partial reservation. Under an all-or-nothing policy, failure on one SKU must roll back holds on the other SKUs within the appropriate transaction.

When locking multiple rows, use a consistent lock ordering to reduce deadlocks. Confirmation, release, limit update, and adjustment paths must follow a shared coordination design.

If using Serializable or encountering deadlocks, the retry strategy must encompass the entire transaction and idempotency; do not arbitrarily replay only the last statement. Documentation on locks and deadlocks is at [PostgreSQL 18: Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

In multi-database or multi-provider systems, local transactions do not cover all side effects. You then need stateful reservations, orchestration, and compensation; do not assume a system-wide atomic commit.

## 7. Input Validation and Authorization in Java Applications

A DTO should express the caller's intent rather than letting the caller control internal counters:

```java
import java.util.Objects;
import java.util.UUID;

public record ReserveStockRequest(
        UUID warehouseId,
        UUID skuId,
        int quantity) {

    public ReserveStockRequest {
        Objects.requireNonNull(warehouseId, "warehouseId");
        Objects.requireNonNull(skuId, "skuId");

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "quantity must be positive");
        }
    }
}
```

This is only minimal structural validation, not a complete secure reservation function. The use-case layer must still verify per-reservation limits, total quotas, permissions on warehouse/SKU, sellable status, and availability at the atomic write point.

Fields that must not be decided by the client include:

- Reservation owner and granted organization scope.
- `held`, `allocated`, `available`, or post-operation stock counts.
- `COMMITTED` status or proof of payment.
- Maximum duration and extension eligibility.
- Authoritative pricing or promotional conditions if required before allocation.

Type-valid `warehouseId` and `skuId` do not prove the caller is authorized to use them. On reservation read, cancel, extend, and confirm APIs, the backend must also check ownership or delegated authority on the exact object.

Administrative users should not implicitly be allowed to adjust any organization. Inventory edits, warehouse transfers, or damaged-goods write-offs require appropriate permissions, reasons, and change audit trails.

## 8. Idempotency: Do Not Duplicate Holds or Releases

### 8.1. Distinguish Three Identifiers

| Identifier | Role |
| --- | --- |
| `reservationId` | The created reservation object |
| `operationId` or scoped idempotency key | Identifies the same logical operation across retries |
| `requestId` | Identifies each technical invocation |

A reservation creation request may succeed while the response is lost. Retries must retrieve or continue the same business operation rather than holding additional inventory.

Idempotency records must bind the key to scope such as organization, subject, action, and normalized payload. Concurrent requests must contend atomically for processing rights; same key with a different SKU or quantity must be detected as a conflict.

Returning stored responses must not bypass authorization: another user must not be able to read a reservation by reusing a guessable key.

### 8.2. Deduplication Must Cover Both Inputs and State Transitions

Idempotency on the reservation creation API does not automatically prevent two jobs from releasing the same reservation. Cancellation, expiration, confirmation, and shipment handlers also need appropriate event identifiers or state conditions.

Conversely, a new idempotency key must not turn the same allocation into a new shipment entitlement. Business-object constraints must still block shipments or refunds outside policy.

After temporary request-key retention expires, long-lived constraints—such as a reservation converting to an allocation only once—must remain enforced.

## 9. Payment, Expiration, and Late Events

### 9.1. Do Not Hold Database Locks Across Network Calls

A transaction waiting on a payment gateway can hold inventory locks for a long time and block other transactions. Designs usually require a durable reservation alongside order status, then interact externally via a separate workflow.

Before calling payment, persist the execution intent and a stable identifier. Upon receiving the outcome, match the exact order, reservation, quantity, amount, currency, and accepted result type.

The charged quantity must match the approved order contents. Never let a caller pay for one item and confirm allocation for more items.

### 9.2. Define the Payment-Pending Phase Clearly

If payment begins when a reservation is close to expiring, a clear policy is needed:

- Is a new transaction allowed to start within that window?
- Is the hold extended for the payment phase, and for how long at most?
- Which statuses still count as occupying the resource?
- When the outcome is unknown, who reconciles and when can the resource be reassigned?
- If payment was collected but the resource cannot be provided, what is the compensation workflow?

If you add a status like `PAYMENT_PENDING` to a reservation, it must still be included in the held quantity while it holds a claim on the resource. Do not rename the status and accidentally exclude it from the `held` sum.

Do not let the client extend indefinitely by repeatedly reporting “payment in progress”. The backend needs justification, limits, and outcome resolution mechanisms.

### 9.3. Late Payment Event Example

```text
1. Reservation for A expires and is validly released.
2. That stock is allocated to B.
3. The system receives a successful payment notification for A.
```

You cannot revive the old reservation and take away stock already committed to B. An exception branch is required: attempt a new allocation decision if stock and policy allow, or cancel/refund the transaction per workflow.

A webhook with a valid signature does not override inventory invariants. The signature verifies the notification origin; resource allocation rights remain governed by the state machine and current data.

## 10. Protecting Other Scarce Resources

### 10.1. Seats or Individually Identifiable Resources

For seat A12 of event E, a current-state row can be used for the pair `(eventId, seatId)`. Transitioning `FREE` to `HELD` must check the condition directly at the write operation.

History may contain many reservations for the same seat over time, so placing a unique constraint across all historical records per seat would block valid future bookings. You must constrain **current** occupancy via a state-row model or constraints scoped to active states.

A release worker must also check the reservation ID currently holding the seat:

```text
Release only if:
- seat is HELD;
- currentReservationId matches the reservation the worker is processing;
- that reservation is genuinely eligible to terminate.
```

If you only check “seat is HELD”, a stale expiration message can release a seat that was just reserved by someone else. This is why the hold instance ID matters alongside the resource ID itself.

### 10.2. Appointments or Time-Interval Resources

For a meeting room, slots 09:00–10:00 and 09:30–10:30 overlap despite different start times. `UNIQUE(room_id, start_time)` does not sufficiently enforce the rule.

You must define:

- Whether intervals are inclusive or exclusive of endpoints.
- Pre/post buffer times between consecutive slots.
- Business time zone and handling of input timestamps.
- Whether capacity is one or multiple concurrent slots.
- Which statuses still occupy the schedule.

Only then should you select appropriate anti-overlap constraints, locks, or capacity-slot models. Checking conflicts with a query followed by an independent insert still carries race risks.

### 10.3. Promotional Redemptions and Quotas

A campaign with 1,000 redemptions must protect both the campaign-wide limit and per-subject limits. Updating the campaign-wide counter correctly does not stop the same user from claiming multiple redemptions via parallel requests.

If limits are daily or periodic, the data key must bind to the policy-defined period. Never let the client declare the period or clock to shift consumption into a more favorable period.

When canceling a transaction, define whether the promotion is returned. A refund does not automatically render a used benefit unused.

### 10.4. Resources Shared Across Multiple Scopes

If two organizations genuinely share one inventory pool, do not create two independent counters each claiming full ownership of that total quantity. A shared distribution mechanism or quota split whose sum does not exceed the global pool is required.

Conversely, if each organization's inventory is separate, data keys must include the organization scope so stock is not drawn from another party. The authorization model and resource model must reflect the same reality.

## 11. Preventing Hoarding and Off-Policy Distribution

### 11.1. Correct Quantity Does Not Guarantee Abuse Prevention

A system might never oversell stock yet still let one account reserve all items and abandon them. In that case the quantity invariant still holds, while the resource access policy fails.

Business limits must be defined, such as:

- Maximum quantity per reservation.
- Total quantity currently held by a subject in a campaign.
- Number of active reservations.
- Total hold duration, number of extensions, and extension conditions.
- Completed purchases within a period.
- Eligibility criteria to join a distribution drop.

Aggregate limits must be checked atomically at the proper scope. Two requests reserving two different SKUs can still jointly exceed a buyer's limit if each request reads only a stale snapshot of the total.

### 11.2. Rate Limiting Is Only Part of the Defense

Rate limiting slows down request creation, but does not directly cap the amount of resources occupied. One request holding 1,000 items can cause more harm than hundreds of browse requests.

Distinguish between:

| Control | Constrained Quantity |
| --- | --- |
| Rate limit | Number of requests over a time window |
| Hold quota | Quantity or number of reservations occupying resources |
| TTL and extension limit | Duration a hold can remain alive |
| Purchase limit | Committed or purchased quantity per definition |
| Distribution queue | Sequence permitted to enter resource allocation decisions |

A queue works only if the backend enforces entry into the allocation flow, rather than merely displaying a waiting page. Queue tokens must bind to scope, subject, expiration, and usage rules, and do not replace stock checks at allocation time.

IP addresses or devices can serve as supporting signals, not equivalents for a unique person: many legitimate customers share networks, and one person can use multiple networks. If policy limits per real person, define appropriate identity evidence and multi-account handling.

### 11.3. Extensions and Cancellations Are Also Abuse Surfaces

Allowing unlimited extensions renders TTLs ineffective. Bound total hold time from creation, check status, and validate extension grounds instead of resetting the deadline whenever the client sends a heartbeat.

Mass cancellations right before distribution or repeated hold-and-release cycling can also impact purchase availability and operations. Detection policies must observe behavior sequences, completion rates, and resource impact—not just individual requests.

Limits must be clearly specified and consistently enforced across primary APIs, legacy APIs, admin functions, and background jobs. Never let an internal path become a bypass around limits.

## 12. Caches, Messaging, and Reconciliation

### 12.1. Distinguish Displayed Counts from Allocation Decisions

If the database is the authoritative allocation source, caches or read replicas may serve “in stock” information for display. That value may lag and is not a reservation commitment.

The authoritative write point must still check availability atomically. The UI should reflect the possibility that quantities change before a successful order.

A system may choose an authoritative allocation source other than a relational database, but then atomicity, durability, crash recovery, and synchronization must be explicitly designed. You cannot use counters in two places as two independent authorities.

### 12.2. Do Not Rely Solely on Application-Level Locks

`synchronized` inside one JVM does not coordinate other instances. An old worker may also continue running after its distributed lease or lock has expired.

If a distributed lease mechanism is chosen, the write target must have a way to reject stale operations, such as checking ownership version or fencing tokens by design. A lock's TTL expiring does not automatically halt the old process.

In the reservation model, state conditions and hold instance IDs at the data source act as critical barriers against late operations.

### 12.3. Messages Can Be Duplicated or Out of Order

A `ReservationExpired` event can be redelivered after the reservation has already ended. A payment event can arrive after a cancellation message.

Consumers must verify event identifiers, versions or current states, and transition conditions. Do not increment or decrement inventory based solely on a message name.

An outbox links local data changes to event-publishing intent. It does not guarantee at-most-once consumer delivery; the receiving side must still handle duplicates safely.

### 12.4. Reconciliation Detects Discrepancies, Not Replace Atomic Barriers

You should monitor and reconcile:

- `held` against the sum of active reservations occupying stock.
- `allocated` against the sum of unshipped, uncanceled allocations.
- Physical sellable stock against inventory ledgers and inbound/outbound operations.
- Overdue unprocessed reservations and release lag.
- Confirmed payments lacking allocations.
- Active allocations lacking required approval evidence.
- Duplicate events, state conflicts, and manual adjustments.

Reconciliation must use a consistent point-in-time view or lag-aware mechanism. When discrepancies are found, identify the cause and follow a repair procedure; do not blindly reset counters from a query that may be reading skewed data across time.

Audit trails should include business ID, reservation, resource, subject, quantity, and state transitions, keeping sensitive data minimized. Aggregate metrics help spot abnormal hoarding without logging full request payloads.

## 13. Testing Resource Invariants

### 13.1. Starter Test Matrix

| Scenario | Expected Business Outcome |
| --- | --- |
| Reserve within available stock, permissions, and limits | Reservation exists and counters reflect it post-commit |
| Quantity zero, negative, or above limit | No reservation created and counters unchanged |
| Two requests contend for the last item | Only one request succeeds in holding |
| Two requests with same key and payload | Same business operation, no extra hold created |
| Same key but changed quantity or SKU | Detected as conflict |
| Two new keys exceeding customer total limit | Total limit still enforced |
| Reservation creation fails after incrementing `held` | Transaction rolls back the increment |
| Send cancellation twice | Resource returned only once |
| Expiration worker processes same reservation twice | Only one state transition and release |
| Confirmation contends with expiration | Only one branch wins; never both allocate and return stock |
| Expiration worker runs behind | No double allocation; availability lag monitored |
| Swap ID to another user's reservation | No unauthorized view or mutation outside permission scope |
| Convert hold to allocation | Does not reduce `available` a second time |
| Ship same allocation via duplicate event | Does not decrement `on_hand` again |
| Seat re-reserved, then stale expiration message arrives | New reservation is not released |
| Two bookings with different start times overlap | Blocked per capacity and time rules |
| Multi-SKU order missing one SKU | Honors all-or-nothing or partial hold contract |
| Cache shows in-stock while write source is empty | No commitment exceeding available supply |
| Payment webhook arrives after stock reassigned | Routes to exception handling; does not revive old entitlement |
| Refund after goods shipped | Does not increment inventory prior to valid return receipt |

### 13.2. Observe Both State and Quantities

Do not check only HTTP status codes. After each scenario, inspect:

- Number of active reservations and allocations.
- Values of `on_hand`, `held`, and `allocated`.
- Totals per resource, subject, and limit scope.
- Order status along with related payment evidence.
- Emitted events and consumer effects.
- Ability to locate and release holds after a restart.

Concurrency tests must create real overlap. Sending two sequential requests does not prove resource-contention logic works.

Unit tests fit quantity and permission rules. Integration tests against the actual database must verify transactions, constraints, locks, and rollbacks. Flow tests with controllable clocks and mocked providers help verify expirations, timeouts, and late outcomes.

A core goal is: after any sequence of valid holds, confirmations, cancellations, expirations, and retries, no resource is created or lost outside accepted inbound, outbound, and adjustment operations.

## 14. Short Specification for a New Resource

Before writing a Java service, document:

1. **Unit and scope:** are we distributing SKUs at a warehouse, a seat, a time interval, or a periodic entitlement?
2. **Authoritative source:** which component decides resource grants?
3. **Invariants:** which quantities must not be exceeded, and which objects must not be concurrently occupied?
4. **Lifecycle:** when do holds start, commit, release, and expire?
5. **Authorization:** who may create, view, extend, confirm, or adjust?
6. **Concurrency and retries:** which operations must be atomic, and which IDs stay stable?
7. **Anti-hoarding policy:** per-operation limits, total quantities, durations, and subjects.
8. **Exceptions:** handling physical shortages, late payments, and cross-system failures.
9. **Verification evidence:** which counters, states, events, and metrics prove the rules hold?

For example, “hold stock for 10 minutes” omits total limits, time source, confirmation conditions, and return mechanisms. A specification can add: “hold only when atomic update succeeds; reservation has an owner; expiration must release once; confirmation and expiration contend on the same state transition; retries do not create additional holds”.

## 15. References

- [OWASP API6:2023 — Unrestricted Access to Sensitive Business Flows](https://api-security.owasp.org/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/) — abuse of purchase and booking flows.
- [PostgreSQL 18: Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html) — isolation levels and update behavior under contention.
- [PostgreSQL 18: Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html) — data constraints and limitations of single-row checks.
- [PostgreSQL 18: Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html) — locks and deadlocks.

The quantity models, reservation states, and SQL in this lesson are illustrative. When applying them, adapt to your system's sales policies, physical inventory definitions, and integration contracts.
