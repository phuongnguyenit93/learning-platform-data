# Evaluating the Impact of Splitting an Invariant Across Multiple Records or Partitions

In NoSQL database design, splitting data across multiple **records (documents/items)** or **partitions** often keeps each unit smaller, distributes traffic better, and scales more flexibly. Yet when a business rule must inspect and mutate **multiple pieces of data together**, splitting data can fundamentally alter your ability to enforce that rule.

Rules like “never sell beyond available stock,” “cannot transfer funds with insufficient balance,” “each coupon code may be used only once,” or “every on-call shift always has at least one staff member” are called **business invariants**. An invariant must remain true after every accepted operation, even when multiple clients run concurrently, requests are retried, a node fails, or events arrive out of order.

The key question is: **Does the invariant still reside entirely within a data unit the database can update atomically?** If not, the application must select a suitable coordination mechanism, or redesign the data organization and business flow.

This lesson guides you through analyzing the impact when an invariant spans multiple records, partitions, nodes, or services, and compares approaches: **grouping data into aggregates**, **conditional updates**, **multi-record transactions**, **coordination keys/versions**, **reservations and sagas**, **ledgers/outboxes**, as well as concurrency and failure testing methods.

> Core point: **Placing two values next to each other logically does not mean the database can protect them in the same transaction.** Conversely, placing two values in the same partition is not enough to conclude operations on them are atomic or isolated: check the exact primitives and guarantees of your chosen product.

## 1. What Is a Business Invariant?

An invariant is a condition that must never be violated by any state accepted by the system. It can be expressed in prose or mathematical conditions.

| Context | Invariant | Data involved |
| --- | --- | --- |
| Warehouse | Sellable quantity is non-negative | `available` per SKU |
| Ticket booking | One seat never has two valid reservations | `seatId`, `reservationId`, status and expiration |
| Shopping cart | Total equals sum of line items and finalized pricing rules | `cart`, `items`, `discount`, `tax` |
| Digital wallet | No value created or lost during transfer between two wallets | `debit`, `credit`, `ledger`, `transactionId` |
| Promo codes | A coupon is used at most once under the same terms | `coupon`, `redemption`, `user` |
| Authorization | Always at least one valid administrator remains | member list, `role` |
| Username signup | Username is unique within tenant scope | `tenantId`, `username`, `owner` |

Concrete expressions:

~~~text
Inventory invariant:
    available(sku) >= 0

Seat reservation invariant:
    count(activeReservations(eventId, seatId)) <= 1

Uniqueness invariant:
    count(users where tenantId = T and username = U) <= 1

Funds transfer invariant:
    sum(balances after) + externalSettlements
      = sum(balances before)
      + externalDeposits - externalWithdrawals
~~~

These formulas must be refined for real-world details: money involves fees, taxes, holds, refunds, and external settlement sources; inventory involves held goods, shipped goods, and damaged goods. An ambiguous invariant can lead to a “technically sound design” with broken business semantics.

### Distinguish Immediate Invariants from Eventually Convergent Conditions

Not every difference between records is a critical failure.

- **Must hold immediately upon success confirmation:** zero overselling; one seat never held for two orders; never recording a debit without a mechanism ensuring value is credited or refunded.
- **Can converge after a delay:** view counts on a dashboard; recent-order lists in a search index; category product counts in a cache.
- **Must hold at workflow completion:** an order in `CONFIRMED` status must have valid payment and stock hold, though it may pass through `PENDING` or `RESERVED` during processing.

If the business permits an intermediate phase, define **valid intermediate states** and **recovery time bounds**, rather than loosely calling every temporary state “consistent.”

## 2. Record Boundaries and Invariant Boundaries

Contrast two layouts:

~~~text
Case A — Invariant lies within one document/item:

inventory:SKU-7
+--------------------------------+
| available: 2                   |
| reserved: 3                    |
| version: 14                    |
+--------------------------------+
   Atomic conditional update on a single unit.

Case B — Invariant spans multiple units:

inventory:SKU-7       reservation:order-937
+---------------+      +------------------+
| available: 2  |      | status: PENDING  |
| version: 14   |      | sku: SKU-7       |
+---------------+      +------------------+
     Step 1                    Step 2
   both changes must be coordinated if required by business.
~~~

In Case A, a conditional update can check **available >= requested** and decrement the quantity in the same atomic operation, provided the database truly supports that condition.

In Case B, **decrementing stock** and **creating the reservation** sit in two separate units. Even if each step is individually atomic, the system can still stop between them. You must then explain what happens to stock that was decremented without a reservation, or a reservation created before stock was decremented.

### Boundary Layers to Inspect

| Boundary | Example | Must verify |
| --- | --- | --- |
| Single field | Increment view count | Is the increment primitive atomic? |
| Single item/document | Decrement stock and increment version in one object | Does conditional write guard both condition and mutation? |
| Multiple items/documents | Create order and reserve stock | Are multi-record transactions available; what isolation? |
| Multiple partitions | Transfer stock across warehouses or funds across wallets | Does transaction scope cover multiple partitions? |
| Multiple shards/nodes | Records on different physical locations | What distributed coordination, timeouts, and failovers apply? |
| Multiple regions | Writes from different data centers | What are replication, conflict resolution, and commit scope? |
| Multiple databases/services | Inventory, orders, payments | Is there a true shared transaction or are sagas/outbox/ledgers needed? |

**Sharing a partition key does not automatically turn two commands into one transaction.** Conversely, a database with multi-item transactions can protect data across multiple partitions *within vendor-supported limits*. Thus, no single rule fits all NoSQL stores.

## 3. First Consequence: Loss of Global Atomicity

Consider transferring 30 units from wallet A to wallet B:

~~~text
Initial:
    wallet:A.balance = 100
    wallet:B.balance = 0

Flow split into two commands:
    UPDATE wallet:A.balance -= 30
    UPDATE wallet:B.balance += 30

Expected:
    wallet:A = 70
    wallet:B = 30
    total = 100
~~~

If the application crashes after debiting A:

~~~text
T0  A = 100, B = 0
T1  Debit A succeeds: A = 70
T2  Process crashes or network drops
T3  B not yet credited: B = 0
    Current total = 70
~~~

Two individually atomic writes do not protect the **total value** invariant. Retrying the whole sequence without checking prior outcomes can even debit A a second time.

Solutions depend on scope and domain:

1. **Multi-record transaction:** commit both debit and credit—or roll back both—under sufficiently strong isolation.
2. **Ledger with transfer states:** record a unique `transferId`, persist both linked journal entries, and derive balances via designed consistency rules.
3. **Recoverable multi-step workflow:** use `RESERVED`/`IN_TRANSIT`/`COMPLETED`, compensate on failure, and reconcile.
4. **Reshape data boundaries:** if both balances always belong to the same small aggregate without creating hotspots, co-locate them into one atomic unit—rarely applicable to arbitrary wallets system-wide.

A multi-step protocol with intermediate states **does not mean every read of both balances sees the same snapshot as an atomic transaction**. Explicitly define available balance, held balance, withdrawal rights, and what is exposed to users mid-flight.

## 4. Second Consequence: Race Conditions and Lost Updates

Suppose inventory has 1 unit left. Two clients place orders concurrently:

~~~text
Client A                  Client B
READ stock = 1            READ stock = 1
Sees enough               Sees enough
WRITE stock = 0           WRITE stock = 0
CREATE order A            CREATE order B

Result:
    Two orders accepted, yet only one item exists.
~~~

The flaw is **non-atomic check-then-write**. Even if order creation lives in a separate table, the stock-hold check must be guarded at an arbiter capable of serializing contention.

### Atomic Solution on a Single Record

MongoDB example (single inventory document):

~~~javascript
const result = await db.collection("inventory").updateOne(
  {
    _id: sku,
    available: { $gte: quantity }
  },
  {
    $inc: { available: -quantity }
  }
);

if (result.modifiedCount !== 1) {
  throw new Error("Insufficient stock or SKU does not exist");
}
~~~

The predicate `available >= quantity` and the decrement are evaluated inside **a single atomic document update**. On the same document and predicate, two requests competing for the last item cannot both decrement successfully.

Yet this **only** protects that document's inventory invariant. It does not create the order in another document, guard against request retries, or wrap external payment gateway calls into a transaction.

In DynamoDB, the same idea uses `UpdateItem` with a `ConditionExpression` checking `available >= quantity` and an `UpdateExpression` subtracting `quantity` on one item. You must specify full primary keys, attribute types, transaction scope, and handle `ConditionalCheckFailedException`.

## 5. Third Consequence: Write Skew Even with Transactions

A subtle bug arises when multiple transactions read an aggregate condition and then write to **different records**.

Example: at least one staff member must always remain on call.

~~~text
Initial:
    Doctor A: onCall = true
    Doctor B: onCall = true

Transaction T1:
    Reads both A and B -> sees two people on call.
    Sets A.onCall = false.

Transaction T2:
    Reads both A and B -> also sees two people on call.
    Sets B.onCall = false.

If isolation allows both to commit:
    A.onCall = false
    B.onCall = false
    -> Invariant violated.
~~~

Because the two transactions write to **two different records**, some **snapshot isolation** mechanisms may not detect a direct write conflict. This is **write skew**.

Never assume “the database supports multi-document transactions” means “every cross-document invariant is protected.” Verify the **actual isolation level**:

- **Atomic commit:** transaction writes commit or abort together.
- **Snapshot isolation:** transactions observe a snapshot and avoid several anomalies, yet write skew can still occur.
- **Serializability:** execution schedule is equivalent to a serial order of transactions, better protecting such invariants when conditions/reads are properly covered.
- **Strict serializability:** besides serial equivalence, preserves real-time ordering of non-overlapping completed operations.

Technical options include **serializable transactions**, **a lock/predicate on a shared record** (e.g., `remainingOnCallCount > 1`), or **grouping shift status into an appropriate aggregate**. Watch out for a shared record becoming a hotspot at large scale.

## 6. Fourth Consequence: Coordination Overhead Across Partitions

When all data deciding an invariant lives in one atomic unit, the database can usually resolve it within a narrow lock scope. Splitting across multiple partitions or nodes means committing changes may require:

- Identifying participating partitions/shards.
- Reading or locking involved records under required isolation.
- Detecting concurrent modifications, conflicts, and retries.
- Coordinating commit, writing recovery logs, and handling timeouts.
- Holding intermediate state while a node is slow or unreachable.

Actual costs depend on product, engine, topology, and transaction API. Not every system uses the same coordination protocol, and not every two-key transaction has identical latency.

### Qualitative Comparison

| Approach | Pros | Costs or limitations |
| --- | --- | --- |
| Single atomic document/item | Clear boundary, minimal coordination | Can cause large documents, hot keys, high contention |
| Two items in same partition | Data colocated, convenient for queries | Not automatically atomic; verify engine transactions |
| Multiple partitions in one DB | Distributes traffic and size | Transactions/locking/coordination can add latency |
| Multiple regions | Serves geographically distributed users | Replication, cross-region latency, conflicts, consistency limits |
| Multiple services/databases | Independent scaling and deployment | No shared transaction; requires workflows/compensation |
| Asynchronous projections | Fast query-tailored reads, reduces source contention | Convergence lag, replay, idempotency, reconciliation |

Measure **p95/p99 latency, throughput, contention, retries, participating node count, and transaction hold duration**, especially with a hot partition—not just average latency in a low-contention test.

## 7. Splitting Data Also Changes What Readers Observe

Suppose an operation moves 1 unit from available to reserved (out of 10):

~~~text
inventory.available = 10
inventory.reserved  = 0

Invariant:
    available + reserved = 10
~~~

If both fields sit in one document/item and the database performs a single atomic update on both, an appropriately scoped read observes a consistent total per engine guarantees.

If split:

~~~text
Key A: inventory:SKU-7:available
Key B: inventory:SKU-7:reserved
~~~

and updated separately:

~~~text
T0: available = 10, reserved = 0
T1: available = 9,  reserved = 0
T2: available = 9,  reserved = 1
~~~

A client reading between T1 and T2 sees a total of 9. That is an **inconsistent observation** relative to the total-10 invariant if the app treats both keys as an instantaneous snapshot. A client might also read fresh `available` and stale replica `reserved`, piecing together a snapshot that never existed in reality.

Distinguish:

1. **Write atomicity:** do both changes commit together?
2. **Read transaction isolation:** can clients observe intermediate states?
3. **Replica read consistency:** do read paths see sufficiently fresh, mutually consistent versions?
4. **Projection consistency:** how late are search/cache/read models updated?
5. **Durability:** after ACK and failover, which changes survive?

Even with atomic multi-item commits, reading from a lagging replica can still expose stale data depending on read policy. Specify **where reads go and what consistency contract applies**, not just write transaction settings.

## 8. Impact Analysis When an Invariant Is Split

You can apply this template to each invariant:

~~~text
Invariant:
    [Expressed as a verifiable predicate]

Before splitting:
    Involved fields/items:
    Atomic unit:
    Read/write load:
    Protection mechanism:

After splitting:
    Keys, items, documents, and partitions:
    Transactions/workflows touching multiple parts:
    Read paths using source vs. projection:
    Potential conflict types:
    Intermediate states that may surface:
    Timeouts/retries that could duplicate effects:
    Failovers that could lose confirmed outcomes:
    Repair/recovery/reconciliation mechanisms:

Acceptance criteria:
    Correctness:
    Isolation/consistency:
    Latency p95/p99:
    Throughput:
    Recovery:
~~~

### Impact Check Matrix

| Question | If the answer is “Yes” | Action to analyze |
| --- | --- | --- |
| Must multiple items change to satisfy one request? | Risk of partial update | Transaction or state machine |
| Do two clients check then write to separate parts? | Risk of race / write skew | Serializability / conditional write / coordination key |
| Is data duplicated for query shapes? | Risk of stale read models | Freshness, versioning, idempotency, rebuilds |
| Are multiple partitions/shards involved? | Coordination overhead | Benchmark contention and timeouts |
| Can clients retry when outcomes are unknown? | Risk of duplicate side effects | `operationId` and processing states |
| Do multiple regions accept writes simultaneously? | Risk of replica conflicts | Define replication mode and conflict resolution |
| Do intermediate states affect user experience? | Users see mismatched state | Define `PENDING`/`RESERVED`/`CONFIRMED` |
| Are there temporary holds or TTLs? | Expirations/failures can leak reservations | Cleanup, leases/fencing, reconciliation |
| Is one shared key getting too hot? | Grouping data may cap scale | Controlled load splitting, escrow, or redesign |

## 9. Option A: Keep the Invariant Within One Aggregate

An **aggregate** is a group of data with a business-chosen consistency boundary. If fields must routinely change together and size is bounded, pack them into one document/item.

Cart example:

~~~json
{
  "cartId": "cart-42",
  "customerId": "customer-42",
  "version": 7,
  "items": [
    {"sku": "P-100", "qty": 2, "unitPrice": 100000},
    {"sku": "P-200", "qty": 1, "unitPrice": 50000}
  ],
  "totalAmount": 250000
}
~~~

If a cart is usually read and updated as a unit, keeping `items` and `totalAmount` in one document lets supporting databases update them atomically. Still, recalculate `totalAmount` accurately from items and handle two browser tabs editing concurrently using version/conditional updates.

### When Should You Not Group Together?

- The aggregate grows unboundedly, risking document/item size limits.
- Many requests update a hot object concurrently, causing write contention.
- Data has independent lifecycles or is shared across many aggregates.
- A tiny edit forces rewriting a huge structure, causing write amplification.
- The domain needs to partition millions of records to distribute load.
- Read paths routinely need only a small slice, while large aggregates cause wasteful I/O.

For example, **total SKU inventory** must not be copied into every cart as authoritative state: thousands of carts share that single stock count. You can cache stock for display, while reservation decisions must hit an authoritative source with appropriate atomic conditions.

**Good aggregate design puts fields governing the same invariant inside a protectable boundary while avoiding turning the aggregate into a bottleneck at scale.**

## 10. Option B: Conditional Writes on the Authoritative Source

Not every multi-record operation needs a transaction if you can **narrow contention decisions** down to one atomic update point.

Ticket reservation example:

~~~text
Authoritative source:
    seat(eventId, seatId)
       state = AVAILABLE
       reservationId = null

Atomic conditional operation:
    IF state == AVAILABLE
       SET state = RESERVED,
           reservationId = requestId
    ELSE
       RETURN ALREADY_RESERVED
~~~

Once the seat is claimed, the app can emit an event to update an order-history read model. This preserves **at most one active claim per seat** when the condition and update sit inside one item/transaction and reservation states are well defined.

Two separate challenges remain:

1. **Claim integrity:** `requestId` must support idempotent retries; TTL/expiration must never allow double-assigning a seat if an old holder resumes processing.
2. **Relationship to order/payment:** claiming a seat does not mean the order and payment are confirmed. You need a stateful workflow with compensation/recovery if subsequent steps fail.

Conditional writes are an effective **contention arbiter**, not a substitute for transactions across unrelated mutations.

## 11. Option C: Multi-Record Transactions with Appropriate Isolation

When changes must commit together within one database whose transaction API covers the required scope, transactions are often the direct choice.

Pseudocode:

~~~text
TRANSACTION:
    IF orderId already exists:
        RETURN prior result

    UPDATE inventory
      WHERE sku = :sku AND available >= :qty
      SET available = available - :qty

    ASSERT updated record count = 1

    INSERT reservation(
      orderId, sku, qty, status = RESERVED
    )

COMMIT
~~~

Conditions for correct interpretation:

- The transaction covers **inventory and reservation** per the product's API.
- The stock-deduction predicate is checked atomically on write.
- A matching unique key/condition prevents **duplicate `orderId`**.
- Isolation blocks conflicts that would break the invariant.
- Clients handle write conflicts, timeouts, and retries safely.
- Never invoke payment gateways or send emails directly inside a retryable transaction callback without idempotency.

### Typical Differences Across Products

| Product | What to verify when guarding multiple records |
| --- | --- |
| **MongoDB** | Multi-document transactions in supported topologies; shard scope, readConcern/writeConcern, sessions, isolation, and retries. Snapshot transactions do not make arbitrary aggregate rules serializable by themselves. |
| **Amazon DynamoDB** | `TransactWriteItems`/`TransactGetItems` within API limits and supported scope; item conditions, conflicts, timeouts, and regional setup need separate analysis. |
| **Cassandra** | Conditional updates/LWT and batches have distinct scopes/semantics; multi-partition batches must not be assumed to provide RDBMS-style isolation and rollback. |
| **Redis** | Commands/scripts execute atomically per server; `MULTI/EXEC` has specific semantics and does not roll back all runtime errors; Redis Cluster restricts multi-key commands by hash slot; evaluate replication/failover and persistence. |
| **Elasticsearch/OpenSearch** | Bulk requests can partially succeed; never use them as atomic multi-document transactions for payment or inventory invariants. |

Products may add capabilities across releases or deployment modes. Never infer transaction scope merely from the “NoSQL” label or “ACID support” claims without verifying **exact API, deployment, region, and isolation details**.

## 12. Option D: Coordinating via a Shared Record or Version

When an invariant spans multiple objects yet hinges on a **shared summary decision**, you can anchor arbitration on one shared record.

Example “always keep at least one administrator”:

~~~text
organization:
    adminCount = 2
    version = 15

RemoveAdmin(user):
    atomic conditional update:
        IF adminCount > 1
           decrement adminCount
           increment version
    write corresponding membership change
~~~

If **decrementing the count** and **removing the membership** live in two separate units with no shared transaction, guarding only the count is **not enough** to keep them synchronized. You need a transaction, or a workflow with reservations/compensation and consistent interpretation of actual state.

A variant stores **membership decisions** in a small aggregate, though for an organization with hundreds of thousands of members that aggregate becomes huge. Additionally, the coordination record can become a **hot key** because every admin change contends on one version/counter.

### Versioning and Optimistic Concurrency

When an application reads multiple fields before deciding on a mutation, **expectedVersion** detects concurrent modifications:

~~~text
READ aggregate:
    currentVersion = 15
    ...

CAS:
    write only when version = 15
    if succeeded -> version = 16
    if conflicted -> re-read and recompute
~~~

CAS prevents lost updates on **an atomically checked aggregate/version token**. If two transactions read both A and B yet each checks only the version of the record it writes, write skew can still occur. Ensure **every mutation affecting the invariant conflicts at the same coordination point**, or use sufficiently strong isolation.

## 13. Option E: State Workflows and Sagas Across Services

Suppose order creation spans three services: **Order**, **Inventory**, and **Payment**. Each has its own database; an Order DB transaction does not cover inventory or payments.

A sensible workflow:

~~~mermaid
flowchart TD
    A[Receive create-order request] --> B[Order PENDING + write outbox]
    B --> C[Send ReserveRequested]
    C --> D{Inventory reserved?}
    D -->|No| E[Order REJECTED]
    D -->|Yes| F[Order RESERVED]
    F --> G[Send PaymentRequested]
    G --> H{Payment succeeded?}
    H -->|Yes| I[Order CONFIRMED]
    H -->|No| J[Release reservation]
    J --> K[Order CANCELLED]
~~~

Invariants are interpreted **by state**:

- **PENDING:** neither goods nor funds are confirmed yet.
- **RESERVED:** Inventory held goods under `reservationId`; payment is not yet promised.
- **CONFIRMED:** mandatory preconditions are recorded per contract.
- **CANCELLED:** cancellation flow; compensating actions may still need retries, so expose intermediate states like `CANCELLING` when appropriate.

This is a **saga**: a sequence of local transactions with forward steps and compensating actions on failure. Sagas **do not provide immediate atomic commits across all three databases**. While running, services sit in differing states; design must restrict what is exposed to clients and how recovery runs after process crashes.

### Compensation Differs from Rollback

A local transaction **rollback** prevents uncommitted writes from ever appearing as accepted changes. Saga **compensation** is a **new business operation** that reverses a recorded effect—such as releasing held stock, refunding money, or cancelling an order.

Compensation can fail, arrive late, or be retried; it needs idempotency, retries, monitoring, and sometimes manual intervention. A captured payment cannot always be undone simply by “deleting a row”; refunds carry their own obligations and processes.

## 14. Outbox, Event Replay, and Syncing Projections

When splitting invariants or building read models in other services, apps often need to emit events. This code has a failure gap:

~~~text
UPDATE order status = RESERVED
PUBLISH OrderReserved to broker
~~~

If the database commits and the process crashes before publishing, the event is lost. If it publishes first and the database write fails, consumers observe an event without committed backing state.

**Transactional outbox** writes the source state change and a pending event record in **the same local transaction** when supported by the database:

~~~text
TRANSACTION in Order DB:
    UPDATE order
    INSERT outbox(eventId, orderId, version, payload)
COMMIT

Worker:
    read outbox
    publish to broker
    mark dispatched (or use suitable CDC)
~~~

The worker may redeliver events if a broker ACK is lost. Consumers therefore need:

- **`eventId`** to detect duplicates.
- **`aggregateId + version`** to handle late or out-of-order events.
- **Idempotent application** so updates never apply twice.
- **Retries and dead-letter/reconciliation** for persistent failures.
- **Backfill/replay** to rebuild read models after loss or corruption.

An outbox closes the gap between source writes and event emission; **it does not automatically provide infrastructure-wide exactly-once delivery**. The practical goal is **a recoverable, deduplicated business effect**, typically anchored on idempotency and receiver-side constraints.

## 15. Timeouts and Idempotency Under Indeterminate Outcomes

One of the hardest distributed failures is **the client loses the response after the database commits**:

~~~text
Client                   Database
  | Reserve(order-937)      |
  |------------------------>|
  |                  COMMIT |
  |        response lost  X |
  |<------------------------X
  | timeout                 |
  | retry order-937         |
~~~

If the retry deducts stock again, the system double-reserves for one order.

You need a durable **`operationId`/`orderId`** bound to the same business intent:

~~~text
Reserve(orderId, sku, quantity):
    If an outcome already exists for orderId:
        return the existing outcome.

    If not:
        execute conditional mutation
        record outcome bound to orderId
        commit atomically within supported scope.
~~~

The “already exists?” check and “record outcome” must not be two unguarded separate steps if they govern an invariant. When all data cannot change atomically together, use ledgers/processing states, unique conditions, recoverable workflows, and reconciliation.

**Retry policies** must also differ by case:

| Outcome | Meaning | Handling direction |
| --- | --- | --- |
| Condition failed | Server verified condition no longer holds | Return valid rejection or re-read per policy |
| Transaction conflict | Concurrent contention | Bounded retry with backoff if operation is idempotent |
| Timeout after send | Unknown outcome | Query by `operationId`; never deduct/credit again blindly |
| Error before send | Operation never executed | Safe for bounded retry |
| Compensation failed | Compensation not yet completed | Keep pending state, retry, alert, and reconcile |
| Duplicate event | Same `eventId` already processed | Ignore or return completed state per contract |

## 16. Avoiding Bottlenecks When Grouping Data to Preserve Invariants

Routing every operation to one shared item or record simplifies concurrency control, but can create a **hot aggregate**.

For example, a platform receives millions of requests decrementing a system-wide quota. If every request updates a single **`global:quota:remaining`** key, throughput hits the ceiling of one key/node. Splitting the quota across partitions raises throughput, yet makes the **total quota non-negative** invariant harder to guard.

Specialized patterns include:

- **Escrow allocation:** pre-allocate quota/stock to partitions; each partition allocates only from its assigned share. Transferring quota between partitions requires a safe protocol and reconciliation.
- **Reservation tokens:** pre-issue finite tokens representing resource rights; each token is claimed once. Handle expired tokens, lost responses, and reissuance.
- **Ledger + batch settlement:** record uniquely identified mutations and reconcile/aggregate via a verified workflow.
- **Shard by natural business scope:** if warehouse stock is independent, guard each warehouse separately and define inter-warehouse allocation rules.
- **Revise business contract:** offer waitlists or `PENDING` states rather than promising instant confirmation when contention exceeds arbitration speed.

Escrow and tokens are not arbitrary counter additions. If total rights granted across shards exceed physical capacity, the system still oversells. Maintain the invariant that **allocated plus unallocated quota never exceeds real supply**, especially across retries, partition failures, and recovery.

## 17. Multi-Region Scenarios and Write Conflicts

Suppose an ordering system serves Region A and Region B concurrently. Each region holds a replica with stock = 1 and both accept an order while partitioned. Upon reconnection, “last writer wins” replication converges on one final stock value, yet **does not automatically cancel the confirmed order in the other region**. The no-oversell invariant is violated at the business layer even though storage converges.

~~~text
Region A: stock = 1 -> reserve A -> stock = 0
Region B: stock = 1 -> reserve B -> stock = 0

Both A and B respond with success.

Replication converges on stock = 0,
yet two reservations were actually confirmed.
~~~

Options:

- Accept authoritative inventory writes in **one primary region** or coordination service capable of meeting consistency requirements.
- Use **global transactions/consensus** actually supported by the product and topology, accepting the latency/availability tradeoff.
- **Partition quota/stock by region** so each region allocates only from its disjoint pre-assigned share.
- Keep requests in **PENDING** during partitions rather than confirming immediately, then reconcile per policy.

Never conclude “the database has global replication so transactions are global too” or “strong reads in Region A mean concurrent reads in Region B are equally strong.” Read the product's exact replication mode and guarantee scope.

## 18. Do Not Confuse ACID Consistency, CAP Consistency, and Convergent Data

There are at least three meanings of the word “consistency”:

1. **ACID consistency:** constraints/invariants preserved by transactions according to system rules.
2. **CAP consistency:** linearizability in distributed systems under network partitions.
3. **Replica/read consistency:** guarantees like strong reads, read-your-writes, causal consistency, or eventual consistency depending on API.

You cannot invoke the “C” in ACID to claim cross-region linearizable reads. Nor can you rely on eventual replica convergence to protect “no two users get the last ticket.”

For example:

- A multi-item transaction can commit atomically while an asynchronous read model/search index still lags.
- A single-key conditional update can be linearizable for that key while a multi-key workflow lacks atomic commit.
- Eventual consistency can suit dashboards, while payment decisions require stronger guarantees at the source.

In architecture docs, name the exact **atomic boundary**, **isolation level**, **read guarantee**, **write acknowledgement**, and **replication scope** instead of using a vague umbrella term like “consistent.”

## 19. Synthesis Example: Splitting Inventory and Orders Across Two Partitions

### 19.1. Initial Requirements

~~~text
Customer orders SKU-X, quantity = 1.

Invariants:
    available(SKU-X) >= 0
    One orderId reserves stock at most once.
    When returning CONFIRMED, a valid reservation must exist.
~~~

### 19.2. Unsafe Design

~~~text
1. READ inventory(SKU-X)
2. If available > 0: WRITE inventory.available -= 1
3. INSERT order(orderId, status=CONFIRMED)
~~~

Possible failures:

- Two requests read stale stock and oversell.
- Inventory write succeeds, order insert fails.
- Order insert succeeds, client times out, retry deducts stock a second time.
- Some replicas expose `CONFIRMED` before new inventory converges.
- Event updating customer order-history view is lost after commit.

### 19.3. Transaction-Based Option (If Supported)

~~~text
TRANSACTION:
    Verify orderId does not exist yet.
    Conditionally decrement inventory if sufficient.
    Create reservation tied to orderId.
COMMIT

Only after commit:
    return RESERVED.
~~~

If payment also sits outside this database, never return **CONFIRMED** merely because stock is reserved; continue the workflow.

### 19.4. Reservation-Workflow Option

~~~mermaid
flowchart LR
    A[Request orderId] --> B[Order PENDING]
    B --> C[Conditionally reserve stock]
    C --> D{Valid reservation?}
    D -->|No| E[Order REJECTED]
    D -->|Yes| F[Order RESERVED]
    F --> G[Payment]
    G --> H{Succeeded?}
    H -->|Yes| I[Order CONFIRMED]
    H -->|No| J[Release reservation]
    J --> K[Order CANCELLED]
~~~

When splitting services, include `operationId`, intermediate states, outbox/event retries, idempotent consumers, and stuck-reservation resolution. On release, ensure **reserved quantity is returned only once**, never adding stock repeatedly if release messages arrive duplicated.

### 19.5. API Response Semantics

| Status | What the client may conclude |
| --- | --- |
| `PENDING` | Request accepted; stock reservation not yet confirmed |
| `RESERVED` | Stock hold accepted by authoritative inventory |
| `PAYMENT_PENDING` | Payment completion not yet determined |
| `CONFIRMED` | Business confirmation preconditions satisfied |
| `REJECTED` | Request cannot be fulfilled; no valid reservation exists |
| `CANCELLING` | Compensation steps in progress |
| `CANCELLED` | Cancellation conditions satisfied per contract |

Status names vary by project, yet meanings must be clear so clients **never mistake queuing a message for completing a transaction**.

## 20. Evaluating Performance and Scalability Impact

Splitting data can improve load distribution while making individual operations touch more nodes. Measure **realistic workloads** and the exact operation types:

| Metric | Invariant in one aggregate | Split across multiple partitions/records |
| --- | --- | --- |
| Units updated per op | Usually fewer | Usually more |
| Write distribution | Risk of hot aggregate | Improved via partitioning |
| Coordination for invariant | Conditional atomic update may suffice | May need transaction/saga/coordinator |
| Network cost | Fewer round trips possible | Higher across multiple nodes/services |
| Consistent reads | Easier read boundary | May need snapshots/sessions/source reads |
| Failure modes | Single-op failure | Partial updates, outbox lag, compensation |
| Retries/idempotency | Still needed if non-idempotent | Even more critical across steps |
| Operations | Less duplicated data | Needs reconciliation, workflow dashboards, backfills |
| Storage/read models | Fewer copies | More projections, indexes, and ledgers |

Not every multi-partition transaction is slower than every single-item update in all conditions. Comparisons are valid only when holding **request count, key distribution, data size, consistency, and correctness** constant.

### Workloads to Benchmark Separately

- Many requests competing for **the same SKU** with one unit left.
- Many requests reading/writing independent SKUs.
- One huge customer/store/tenant creating a hot partition.
- Retries when clients lose ACKs right after commit.
- Failovers while transactions or sagas sit in intermediate states.
- Read-model updates with late or duplicate events.
- Scaling partition/shard/region counts and varying network latency.
- Restore/backfill runs rebuilding secondary tables/ledgers.
- Sustained load with TTLs, tombstones, compaction, and backlogs.

A benchmark running only **by-ID reads** proves nothing about a design maintaining invariants across partitions under contention.

## 21. Mandatory Correctness Tests

### 21.1. Overselling

Start with `stock = 1`; send 200 concurrent hold requests with **distinct `orderId`s**.

Expected:
- At most one valid reservation.
- Never negative `available`.
- Never a `CONFIRMED` order without a reservation.
- Validly rejected requests classified properly, not logged as system errors when rejection is expected business behavior.

### 21.2. Timeout After Commit

Let the database finish processing, then deliberately drop the response to the client. Client retries with **the same `orderId`**.

Expected:
- One intent produces only one business effect.
- Client can look up the outcome.
- Stock is never deducted and funds are never charged twice.

### 21.3. Failure Between Two Records

Force the first write to succeed and the second write to fail.

Expected:
- With atomic transactions, no partial commit violates the contract.
- With sagas, the system exposes intermediate state, runs retries/compensation, and reaches a valid final state or raises a clear alert.

### 21.4. Write Skew

Start with two active admins and issue two concurrent requests demoting each one.

Expected:
- If the invariant requires **at least one admin remaining**, at least one operation must be rejected or wait.
- Never assume safety merely because each transaction writes a distinct record.

### 21.5. Out-of-Order and Duplicate Events

Deliver version v5 before v4, then redeliver v5.

Expected:
- Read models never regress to older versions.
- Money, stock, or reservations are never double-counted.
- Replay mechanisms recover from dropped connections.

### 21.6. Node and Region Outages

Inject node/leader crashes or network partitions in supported test scenarios.

Expected:
- Deterministic behavior when updates cannot be arbitrated.
- Never promise success before business conditions are met.
- Committed writes persist per chosen durability policy; indeterminate states remain queryable/reconcilable.

## 22. Measurement Suite and Acceptance Criteria

A design should state **correctness and operational targets**, avoiding declaring “bug-free” from a single load test.

Illustrative targets for a sample ordering system:

| Code | Criterion | Measurement |
| --- | --- | --- |
| AC-01 | Zero negative-stock cases | Reconcile all SKUs after contention tests |
| AC-02 | One `orderId` creates at most one valid reservation | Audit unique `operationId` under retries |
| AC-03 | No `CONFIRMED` order lacks business preconditions | Cross-check order, stock, and payment states |
| AC-04 | Transaction/conditional update p99 within approved threshold | Load test with realistic hot-key distribution |
| AC-05 | Stalled sagas past deadline detected and recovered | Fault injection, pending-age metrics, alerts |
| AC-06 | Read models converge within freshness SLO | Version/time lag measured across read paths |
| AC-07 | Recoverable after node failure within chosen RTO/RPO | Failure drills and data reconciliation |
| AC-08 | Resource headroom under higher load or added partitions | CPU, memory, I/O, network, conflicts/retries |

Thresholds such as p99 **≤ 250 ms** or projection lag **≤ 5 seconds** are **illustrative assumptions only**. Each project must set thresholds based on UX and budget, then test on representative datasets and topologies.

Distinguish:

- **Correctness violation:** broken invariant. Never “offset” by fast p95 latency.
- **Infrastructure error:** timeouts, disconnects, excessive retries, transaction aborts from infra faults.
- **Business rejection:** out-of-stock or unmet preconditions; can be a completely valid outcome.
- **Incomplete result:** unfinished saga, lagging projection, unknown-outcome timeout.

### Observability and Reconciliation

Useful metrics:

~~~text
reservation_conflicts_total
duplicate_operation_ids_total
stock_invariant_violations_total
transaction_aborts_total
transaction_retry_count
pending_sagas_by_age
compensation_failures_total
outbox_backlog
projection_freshness_seconds
replica_lag
hot_partition_latency_p99
reconciliation_mismatches
~~~

Metric names are illustrative. Dashboards surface broken invariants, stalled workflows, read lag, and contention bottlenecks. Periodic reconciliation against the **authoritative source** catches rare errors invisible in API status codes.

## 23. Design Exercise: Transferring Admin Rights Between Two People

An organization has two admins, **A and B**. Requirement: **at no moment may the organization be in a confirmed state with zero admins**, while still allowing admin rights to transfer from A to C.

### Design 1 — One Record per Person

~~~text
member:A { role: ADMIN }
member:B { role: ADMIN }
member:C { role: MEMBER }
~~~

Two concurrent requests:
- Request X demotes A from ADMIN because B remains.
- Request Y demotes B from ADMIN because A remains.

If both read old state and write to two distinct records, write skew can occur. Learners should propose:
- Serializable transactions if supported appropriately by the product.
- A coordination point with CAS/versioning where all invariant-affecting changes must pass through.
- A bounded membership aggregate, evaluating contention and size.

### Design 2 — One Admin-Group Document

~~~json
{
  "organizationId": "org-1",
  "adminIds": ["A", "B"],
  "version": 12
}
~~~

When removing A, a conditional update verifies `adminIds` retains at least one member within one atomic document. Yet for massive organizations, the document could hit size limits or become a hot aggregate. If memberships are also stored independently for per-user queries, sync logic must not grant/revoke permissions inaccurately during lag.

### Questions to Answer

1. Does the invariant apply to **committed states** or also incomplete workflow states?
2. How many people can edit permissions simultaneously?
3. Where is the source of truth for immediate access-control checks?
4. If the source updates while a read model lags, what must be re-checked before granting access?
5. When a transaction times out, how do you verify whether the request succeeded?
6. If versioning is used, are all membership-mutation paths forced through the same version token?
7. Can permission drift be detected and repaired after restores or event replays?

This exercise shows **preserving invariants** and **optimizing reads by user/organization** are two goals that must be bridged by concrete design.

## 24. Practical Decision Workflow

~~~mermaid
flowchart TD
    A[Write a verifiable invariant] --> B[Identify all involved records/partitions]
    B --> C{Can the decision live in one atomic unit?}
    C -->|Yes| D[Atomic conditional update / aggregate]
    C -->|No| E{Does DB have suitable transactions?}
    E -->|Yes| F[Transaction + isolation + retry]
    E -->|No| G[Workflow / saga / ledger / escrow]
    D --> H[Design idempotency, read guarantees, and durability]
    F --> H
    G --> H
    H --> I[Test contention, timeouts, partial failures, failovers]
    I --> J[Measure performance, reconciliation, and cost]
    J --> K[Document contract per product/API/topology]
~~~

Recommended sequence:

1. **Write exact invariants:** which conditions must never fail, which may converge, and within what maximum window?
2. **Draw data boundaries:** which records/partitions/services participate in a single decision?
3. **Choose the protection point:** one item/document, conditional update, transaction, token, ledger, or workflow?
4. **Specify isolation:** prevent lost updates, write skew, and dirty intermediate observations with concrete guarantees.
5. **Design failure paths first:** timeouts, retries, duplicates, out-of-order events, node loss, and failed compensation.
6. **Define client responses:** what `PENDING`, `RESERVED`, and `CONFIRMED` mean; when success may be declared?
7. **Benchmark realistic workloads:** hot keys, large partitions, p95/p99, transaction aborts, backlogs, and read models.
8. **Build reconciliation:** detect and recover divergent data after outages or replays.
9. **Document system-specific contracts:** APIs, versions, partition/transaction scopes, read/write concerns, replication, and durability.

## Conclusion

**Splitting an invariant across multiple records or partitions shifts the boundary that protects correctness.** Individually atomic operations may fail to prevent partial updates, lost updates, write skew, exposed intermediate states, or duplicated side effects on retry. Multiple partitions and services also raise coordination costs, timeout risks, convergence lag, and recovery complexity.

The right solution depends on **the specific invariant and the database's real guarantees**: keep decisions in a sound aggregate, use conditional writes, apply multi-record transactions with sufficient isolation, or design ledgers/reservations/sagas with idempotency and reconciliation when crossing transaction boundaries. A model is truly safe only with evidence that **under contention and failures, the system keeps every promise made to users**.
