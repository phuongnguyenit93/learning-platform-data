# ACID and the Properties That Must Be Protected in a Business Operation

When building applications on a NoSQL database, the question is not only **where to store data** or **which key to query by**. A system must also ensure that operations such as placing an order, deducting a balance, reserving inventory, applying a promo code, or transitioning an order status **do not produce incorrect business outcomes**, even under concurrent access, network interruptions, or database server failures.

**ACID** is the set of four properties commonly used to express the guarantees of a *transaction*:

- **A — Atomicity:** changes within the scope of a transaction are committed as a single unit, or not committed at all.
- **C — Consistency (consistency with constraints):** if the initial state is valid and all operations satisfy the defined conditions, the transaction must transition the system to the next valid state.
- **I — Isolation:** concurrent transactions must observe and coordinate according to a committed isolation model, preventing prohibited interactions.
- **D — Durability:** once a transaction has been acknowledged as committed, its changes must survive the classes of failures within the system's guaranteed scope.

In NoSQL, **you cannot conclude whether a system "has ACID" or "does not have ACID" from the NoSQL label alone**. Many systems support atomic operations on a single record/document, and some support multi-record transactions; the scope, isolation level, durability, limits, and cost of each mechanism vary. To design properly, you must identify **business invariants, the set of data that must change together, the transaction boundary, and the actual configured guarantees**.

This lesson uses an order inventory reservation scenario to analyze each ACID property, present concurrent access schedules and a MongoDB example, and then compare them with DynamoDB, Redis, Cassandra, and multi-service workflows.

## 1. Start from the Business Operation, Not from the Statement

Suppose a store has **5 units** remaining of product `SKU-100`. A user sends a request:

> “Reserve 3 units of `SKU-100` for order `O-501`.”

In a simple model, the system holds:

~~~text
inventory / SKU-100
  capacity      = 5
  available     = 5
  reservedTotal = 0

reservations
  No reservation yet for O-501
~~~

If the reservation succeeds, the desired state is:

~~~text
inventory / SKU-100
  capacity      = 5
  available     = 2
  reservedTotal = 3

reservations / O-501
  sku           = SKU-100
  quantity      = 3
  status        = RESERVED
~~~

There are at least three requirements here:

1. **Do not allocate more than the available stock:** `available >= 0`.
2. **Reserving stock and recording the reservation must either both succeed or both fail:** if either is missing, the data becomes inconsistent.
3. **Two concurrent requests must not consume the same remaining stock:** checking stock must be coordinated with updating it.

If the system has already responded “reservation succeeded,” there is a fourth requirement: **the committed state must be sufficiently durable according to the stated policy**. This is where ACID becomes useful.

### Write Testable Invariants

In this initial model without restocking, completed shipments, or reservation cancellations:

\[
\begin{aligned}
I_1 &: available \ge 0\\
I_2 &: reservedTotal \ge 0\\
I_3 &: available + reservedTotal = capacity
\end{aligned}
\]

If `reservations` serves as the source of truth for reserved quantities, there is an additional condition:

\[
I_4:\quad
reservedTotal
=\sum_{\text{reservations currently RESERVED}} quantity
\]

`I_1`–`I_3` involve only **a single inventory document**; `I_4` also spans **multiple reservations**. This distinction determines the required transaction scope.

**Note:** the conditions above hold for the minimal model described. When adding actual sales, reservation cancellations, refunds, restocking, or cycle counts, you must define appropriate states and transitions; you cannot apply the same formula verbatim to the entire inventory lifecycle.

## 2. What Is a Transaction and Where Does Its Boundary Lie?

A **transaction** is a unit of work that a DBMS processes with defined guarantees. It may consist of a single update to one record, or multiple statements modifying multiple records.

For example:

~~~text
Transaction T1:
  - Check available >= 3
  - Subtract 3 from available
  - Add 3 to reservedTotal
  - Write reservation for O-501
  - Commit
~~~

The transaction boundary determines:

- Which changes are **committed together**?
- Which check conditions remain valid at write time?
- How do concurrent transactions observe each other's state?
- On a crash, which changes are recovered?

If inventory and reservation live in **two separate documents**, a single-document atomic update on inventory alone is **not sufficient** to make the entire reservation operation atomic.

### Do Not Confuse a DB Transaction with the Entire User Journey

A “place and pay for an order” request might go through:

~~~text
Order API
   │
   ├── Database: create order
   ├── Inventory: reserve stock
   ├── Payment provider: capture payment
   └── Email provider: send confirmation
~~~

A MongoDB transaction only applies to operations executed **within the scope of the corresponding database and transaction session**. It does not automatically roll back a payment gateway charge or an already-sent email.

Therefore, you must distinguish **which business operations require immediate atomicity inside a single data store**, versus **cross-system workflows** that require a different coordination protocol.

## 3. Atomicity — All Commit Together, or None Commit

**Atomicity** protects the system from **partially updated states** within the declared transaction boundary.

Consider two changes:

~~~text
A. inventory.available: 5 → 2
B. Create reservation O-501 quantity=3
~~~

If executed as two independent operations:

~~~text
T0: inventory available = 5
T1: decrement stock to 2 → succeeds
T2: write reservation → connection error

Final state:
  Stock has been deducted
  No corresponding reservation exists
~~~

If the order is reversed:

~~~text
T1: write reservation RESERVED → succeeds
T2: deduct inventory → insufficient stock or error

Final state:
  Order claims stock is reserved
  Inventory has not been deducted accordingly
~~~

You cannot solve this simply by saying “the API code path runs two statements back-to-back.” **Two separate statements succeeding independently do not create combined atomicity**.

### With a Multi-Document Transaction

~~~text
BEGIN TRANSACTION
  Conditional update inventory
  Insert reservation
COMMIT

If an error occurs before commit:
  ABORT / ROLLBACK entire transaction
~~~

After commit, there must be no database state in which only one of the two changes is confirmed as the persisted outcome of the transaction. The DBMS is responsible for implementing atomicity via its own mechanism.

### Atomicity Is Not Synonymous with “One HTTP Request”

A single HTTP request can call multiple services. Conversely, a single DB transaction can consist of multiple statements within the same session. **Atomic boundaries must not be inferred from network request boundaries**.

### Atomicity Does Not Guarantee Valid Input

An atomic transaction can write **both fields incorrectly at the same time**, such as deducting a negative quantity due to a caller bug. Therefore, you still need:

- Validation: `quantity` is a positive integer within the supported range.
- Data condition: `available >= quantity`.
- Authorization and product/order identity checks.
- Uniqueness constraints or idempotency rules where needed.

Atomicity guarantees **no partial execution**, not that **the entire operation is business-valid**.

## 4. Consistency — Which Conditions Are Preserved?

In ACID, **Consistency** refers to transitioning from a **valid state** to another **valid state** according to defined constraints.

For inventory:

~~~text
Before:
  capacity=5, available=5, reservedTotal=0

After reserve(3):
  capacity=5, available=2, reservedTotal=3

Checks:
  available >= 0
  reservedTotal >= 0
  available + reservedTotal == capacity
~~~

However, if two requests attempt to reserve 4 and 3 units simultaneously, the system must **reject at least one request** when the total exceeds 5. Every statement “succeeding” is not the measure of correctness.

### Sources of Constraints

| Form | Example | Who Is Responsible? |
| --- | --- | --- |
| Type/schema | `quantity` is an integer, `status` belongs to an allowed set | Schema validation, application, or DBMS depending on the system |
| Unique key/constraint | Each `requestId` has at most one reservation | DBMS if a suitable constraint exists; application defines the scope |
| Update condition | Deduct stock only when `available >= q` | Properly written query/transaction |
| Multi-record invariant | Sum of active reservations matches inventory counter | Transaction design or coordination protocol |
| Lifecycle rules | `CANCELLED` cannot directly transition to `PAID` | State machine / conditional update |
| Tenant isolation | Do not access another tenant's data | Authorization and key naming |

A DBMS does not automatically understand every business rule. **The application must state its invariants and enforce them using appropriate mechanisms**.

### Three “Consistency” Concepts Often Confused

1. **ACID Consistency:** preserving transaction constraints/invariants.
2. **Distributed systems consistency model:** how fresh a value a client observes when reading from replicas — strong, eventual, causal, etc.
3. **The C in CAP:** in common usage of the CAP theorem, this relates to linearizability-style consistency under network partitions, **not** the list of ACID business constraints.

A DBMS can protect local transaction constraints while still allowing a query on a read replica to see stale data. Never use the term “consistent” loosely when making safety decisions.

## 5. Isolation — Concurrent Transactions Must Not Break Commitments

**Isolation** describes how concurrent transactions can observe and affect one another. It is especially critical for **read–check–write** patterns.

Suppose:

~~~text
available = 5
T1 wants reserve(4)
T2 wants reserve(3)
~~~

### The Wrong Approach: Read First, Then Overwrite

~~~text
Time      | T1                   | T2
--------- | -------------------- | --------------------
1         | Read available = 5   |
2         |                      | Read available = 5
3         | Check 5 >= 4         |
4         |                      | Check 5 >= 3
5         | Write available = 1  |
6         |                      | Write available = 2
7         | Report success       | Report success
~~~

Both requests accepted a total of **7 units**, even though the warehouse only had 5. This is an example of a **lost update** from overwriting based on a stale read, violating the business commitment.

### A Better Approach: Put the Condition Inside the Write Operation

~~~javascript
await db.collection("inventory").updateOne(
  {
    _id: "SKU-100",
    available: { $gte: quantity }
  },
  {
    $inc: {
      available: -quantity,
      reservedTotal: quantity
    }
  }
);
~~~

With `quantity > 0` validated and a valid document, MongoDB checks the condition and updates both fields **in a single-document atomic operation**. Only a valid update ordering can succeed; the two updates for 4 and 3 cannot both consume the initial 5 units.

**Subtle point:** here we do not need a multi-document transaction **if the invariant only involves two counters in a single document**. However, if we also need to create a reservation in another document atomically, the protection scope becomes larger.

## 6. Common Concurrency Anomalies

Choosing an isolation level should not start by memorizing level names, but by identifying **the incorrect behaviors the business cannot tolerate**.

| Anomaly | General Description | Business Risk |
| --- | --- | --- |
| **Dirty read** | Reading changes from an uncommitted transaction | Making decisions based on state that later rolls back |
| **Non-repeatable read** | Reading the same record twice returns different values due to another committed transaction | Unstable decisions within the same operation |
| **Phantom read** | Re-running the same query predicate sees added/removed records | Counts, record limits, or predicates change |
| **Lost update** | Two flows write based on the same stale state; one overwrites the other's result | Accepted changes are silently lost |
| **Write skew** | Two transactions read an overlapping constraint set, then modify different records and break a shared invariant | Exceeding quotas, leaving zero on-call staff, duplicate grants |
| **Serialization anomaly** | Outcome is not equivalent to any valid serial execution order under the required model | Invariant violation even when each transaction appears locally valid |

These anomalies depend on the formal isolation definition, the DBMS, and how transactions are written. An isolation level may prevent some anomalies without preventing all of them.

### 6.1. Dirty Read

~~~text
T1: sets order.status = PAID (uncommitted)
T2: reads order.status = PAID
T1: rolls back
~~~

If T2 shipped goods because it trusted the uncommitted state, the system has a bug. An isolation model that prevents dirty reads prevents T2 from observing that uncommitted value on committed transaction read paths.

### 6.2. Non-Repeatable Read

~~~text
T1: reads available = 5
T2: decrements available to 3 and commits
T1: reads available again = 3
~~~

Under some isolation levels, two reads within T1 can differ. This is not always a bug: some APIs tolerate fresh data between reads. However, if T1 assumes it is reading a stable snapshot to make decisions, you must choose an appropriate isolation model.

### 6.3. Phantom Read

~~~text
T1: SELECT reservations WHERE status=ACTIVE → 9 rows
T2: INSERT reservation ACTIVE → commits
T1: SELECT same predicate again → 10 rows
~~~

If a business rule such as “no more than 10 active reservations” relies on a row count and T1 is about to insert another row, controlling predicates and transaction concurrency becomes critical.

### 6.4. Write Skew

A hospital on-call schedule requires **at least one doctor on call at all times**:

~~~text
Initially:
  Doctor A = ON_CALL
  Doctor B = ON_CALL

T1:
  Reads both A and B are on call
  Decides to set A to OFF_CALL

T2:
  Reads both A and B are on call
  Decides to set B to OFF_CALL

The two transactions modify different records.
Final result:
  A = OFF_CALL
  B = OFF_CALL
  → Nobody is on call!
~~~

In some systems using **snapshot isolation**, two transactions may not directly conflict on writes because they modify different documents. A consistent snapshot **does not necessarily equal serializability** for invariants spanning multiple records.

You need genuine protection: serializable transactions if supported, sharing a single record/aggregate as a contention point, appropriate locking, or redesigning the invariant so a conditional update occurs at a single atomic boundary.

## 7. Isolation Levels Do Not Map One-to-One Across ACID Names

Several commonly referenced models include:

| Model / Level | General Meaning | What to Watch Out For |
| --- | --- | --- |
| **Read uncommitted** | May allow observing uncommitted changes depending on system definition | Dirty reads if the DBMS actually permits them |
| **Read committed** | Avoids dirty reads under this level's semantics | Values/predicates can change between reads |
| **Repeatable read** | Maintains repeatable-read guarantees per implementation | Phantom/write skew rules differ across DBMSs |
| **Snapshot isolation** | Transaction reads a consistent point-in-time snapshot | Can still suffer write skew if invariants span different records |
| **Serializable** | Outcome equivalent to a valid serial transaction order | Conflict, abort/retry costs; does not handle external side effects |
| **Linearizability** | Strong real-time ordering guarantee for operations on an object/access path | Distinct from serializability of multi-operation transactions |

This is a conceptual guide. **Never assign a generic isolation level to all NoSQL DBMSs**. A given system may provide:

- Atomic updates scoped to a single document.
- Snapshot transactions across multiple documents.
- Conditional writes or compare-and-set on a single key.
- Serializable transactions within a specific scope.
- Read replicas / eventual queries with weaker freshness than the primary path.

### What Does Serializable Mean?

Suppose two transactions T1 and T2 compete. If the outcome is **serializable**, it must be equivalent to **some serial order**, for example:

~~~text
T1 finishes completely before T2
or
T2 finishes completely before T1
~~~

It **does not require** the application to literally execute transactions on a single thread. The DBMS may run them concurrently while using locking, validation, MVCC, or other mechanisms to produce a valid outcome.

### Serializable vs. Strict Serializability

Serializability focuses on equivalence to some valid serial schedule. **Strict serializability** must also respect certain real-time ordering relationships between transactions. Therefore, when a system claims to be “serializable,” you still need to read the **scope** and **exact semantics** of that guarantee carefully.

For payment or quota operations, do not rely on generic isolation labels without understanding read paths, transaction conflicts, and how uncertain commit outcomes are handled.

## 8. Durability — Is a Successful ACK Still True After a Crash?

**Durability** concerns whether a transaction acknowledged as committed is preserved by the system across the failure classes covered by its guarantee.

For example:

~~~text
T0: Order O-501 is committed with status=RESERVED
T1: Database returns success ACK to API
T2: Database process crashes
T3: Database restarts

Expected under durability policy:
  Order O-501 is still in status RESERVED
  Inventory still reflects the reserved stock
~~~

To achieve this, a system may use a WAL/journal/commit log, checkpoints, device flushes, and replication. However, **the combination and timing of the ACK vary by DBMS and configuration**.

### Writing to RAM Alone Is Not Enough

~~~text
Request arrives
    │
    ▼
Modify data in RAM
    │
    ▼
Early ACK
    │
    X power loss before changes are durably persisted
~~~

Under configurations with such early ACKs, data can be lost after a crash or power outage. That trade-off may be acceptable for reconstructible cache data, but it is usually unsuitable for confirmed money or inventory commitments if the business requires high durability.

### Replication and Durability Are Related but Distinct Dimensions

| Mechanism | Contribution | Does Not Automatically Guarantee |
| --- | --- | --- |
| Durable WAL/journal | Crash recovery on a single device/node per engine mechanics | Survival if the entire physical device/node is lost |
| Replica | Additional copies and failover capability | Protection against accidental deletes propagating to all replicas |
| Majority/quorum acknowledgment | Can strengthen write guarantees across multiple replicas per protocol | Does not replace backups, nor is it identical across all systems |
| Backup/snapshot | Recovery after disasters or bad operations at snapshot points | Usually does not provide the latest immediate commits |
| Transaction log/audit | Tracks history and supports certain forms of recovery | Not every audit log is a transactional recovery source |

**Design takeaway:** what does “commit succeeded” mean — **where is it durable, on how many replicas, and which failure types does it survive**?

## 9. Connecting ACID to a Specific Invariant

Returning to reserving 3 units of `SKU-100` for order `O-501`:

| Property | What Must Be Protected? | What Can Happen If Missing? |
| --- | --- | --- |
| **Atomicity** | Stock deduction and reservation creation commit together | Stock is deducted without a reservation record |
| **Consistency** | Non-negative stock, accurate counter totals, valid reservation | Over-allocation or invalid reservation quantity |
| **Isolation** | Competing requests cannot consume the same remaining units | Oversell / lost update / write skew |
| **Durability** | After reporting reservation success, committed data survives covered failures | Confirmed reservation disappears after restart |

Notice, however, that **ACID is a guarantee framework for transactions**, not a complete business specification. The system must also handle:

- A retried request after a timeout.
- A client unsure whether a transaction committed.
- Expiring reservations.
- External payment gateways outside the database.
- Already-sent emails or notifications.
- Late-arriving or duplicate events.
- Freshness differences in read models / secondary indexes.

These concerns involve **idempotency, state machines, workflow protocols, and observability**, which must be designed alongside ACID.

## 10. Optimizing the Transaction Boundary: Single Document or Multiple Documents?

If the invariant is solely:

\[
available \ge 0,\quad available+reservedTotal=capacity
\]

and all fields live in **a single inventory document**, an atomic conditional update can suffice:

~~~javascript
db.inventory.updateOne(
  {
    _id: "SKU-100",
    available: { $gte: 3 }
  },
  {
    $inc: {
      available: -3,
      reservedTotal: 3
    }
  }
);
~~~

If a **reservation** must also exist in a separate document, the invariant expands:

~~~text
inventory.available + inventory.reservedTotal = capacity
reservation[requestId] exists when stock has been successfully reserved
One requestId yields at most one allocation outcome
~~~

In that case, the atomicity boundary may need to span **two collections**, or use an alternative design such as embedding reservations inside the same aggregate if small and bounded.

### Do Not Embed Unbounded Data into One Document

A popular SKU may accumulate millions of reservations. Embedding all of them in a single document solely for single-document atomicity can cause:

- Documents exceeding size limits.
- Hot-document write contention.
- Difficulty querying, purging, and bounding individual reservation lifecycles.
- Bloated single-record read/write costs.

Therefore, choose **the smallest atomic boundary sufficient to uphold the invariant while remaining operationally viable**, and use multi-record transactions or coordination patterns when crossing that boundary.

## 11. MongoDB Example: Reservation and Inventory in One Transaction

MongoDB supports **single-document atomicity** and **multi-document transactions** in supported deployments. The following example illustrates a business operation:

~~~text
Input:
  requestId = "REQ-501"
  sku       = "SKU-100"
  quantity  = 3

Transaction:
  1. Conditional update inventory
  2. Insert reservation with _id=requestId
  3. Commit
~~~

### 11.1. Minimal Schema

~~~javascript
// inventory
{
  _id: "SKU-100",
  capacity: 5,
  available: 5,
  reservedTotal: 0
}

// reservations (after acceptance)
{
  _id: "REQ-501",
  sku: "SKU-100",
  quantity: 3,
  status: "RESERVED"
}
~~~

For simplicity, the reservation's `_id` is set to `requestId`. MongoDB enforces uniqueness on `_id` within a collection, which helps prevent **writing two reservations with the same ID**. In a production system, you must also add tenant scoping and rules to verify that a retried request carries the same payload.

### 11.2. MongoDB Node.js Driver Pseudocode

This snippet **illustrates transaction structure**, assuming a connection to a MongoDB deployment that supports transactions with valid collections and seed documents. Do not use this code as a complete production ordering service.

~~~javascript
async function reserveInventory(client, input) {
  const { requestId, sku, quantity } = input;

  if (typeof requestId !== "string" || requestId.length === 0) {
    throw new Error("Invalid requestId");
  }
  if (typeof sku !== "string" || sku.length === 0) {
    throw new Error("Invalid sku");
  }
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    throw new Error("quantity must be a positive safe integer");
  }

  const database = client.db("inventory_training");
  const inventory = database.collection("inventory");
  const reservations = database.collection("reservations");
  const session = client.startSession();

  try {
    const outcome = await session.withTransaction(
      async () => {
        const stockUpdate = await inventory.updateOne(
          {
            _id: sku,
            available: { $gte: quantity }
          },
          {
            $inc: {
              available: -quantity,
              reservedTotal: quantity
            }
          },
          { session }
        );

        if (stockUpdate.matchedCount !== 1) {
          throw new Error("INSUFFICIENT_STOCK");
        }

        // _id=requestId blocks creating two reservations with duplicate IDs.
        await reservations.insertOne(
          {
            _id: requestId,
            sku,
            quantity,
            status: "RESERVED"
          },
          { session }
        );

        // This is only a computed return value, not a response sent
        // over the network before the transaction commits successfully.
        return {
          requestId,
          sku,
          quantity,
          status: "RESERVED"
        };
      },
      {
        readConcern: { level: "snapshot" },
        writeConcern: { w: "majority" }
      }
    );

    return outcome;
  } finally {
    await session.endSession();
  }
}
~~~

Key points to note:

1. **Validate `quantity` before the transaction** to avoid deducting negative or non-integer amounts.
2. The `available >= quantity` condition is **inside the update filter itself**, not only in a client-side `findOne`.
3. Both `updateOne` and `insertOne` receive **the same `session`**.
4. If inserting the reservation fails and the transaction does not commit, the inventory change within the transaction is also rolled back by transaction atomicity.
5. `withTransaction` manages commit/abort and may retry under driver-defined conditions; the callback must not contain non-idempotent external side effects.
6. Only treat the operation as accepted after the transaction **commits successfully according to the driver result**, never send “success” beforehand.
7. `readConcern: snapshot` and `writeConcern: majority` are specific MongoDB choices; they **do not turn every transaction into serializable execution** and do not replace evaluating conflicts, retries, and deployment durability.

### 11.3. Two Concurrent Reservation Requests

Suppose:

~~~text
Initial available: 5

REQ-A wants 4
REQ-B wants 3
~~~

Both may start transactions at nearly the same time. Because both must **modify the same inventory document** under the stock-sufficiency condition, the DBMS handles the contention; one transaction may abort/retry, or the update condition may no longer match after retry.

Never design logic assuming “I read `available=5` on my snapshot, so commit is guaranteed to succeed.” **Commit and conflict handling** determine which request is confirmed. One valid outcome is:

~~~text
REQ-A commits 4:
  available=1, reservedTotal=4

REQ-B retries or checks condition:
  available=1 < 3
  → rejected
~~~

Or vice versa: REQ-B commits 3 and REQ-A is rejected.

### 11.4. Limitations of the Example

This snippet does not yet fully handle:

- An already-committed `requestId` retried by the client.
- Distinguishing “insufficient stock” from “SKU does not exist.”
- A duplicate `requestId` with a different payload.
- Cancelled or expired reservations.
- Conflict/retry/backoff handling across all deployment error classes.
- Telemetry, auditing, schema validation, and per-tenant authorization.
- Orders, payments, outbox, and external warehouse systems.

These limitations must be documented explicitly rather than claiming a few lines of transaction code solve end-to-end order placement.

## 12. Proving the Invariant for Stock Allocation

A strong design document does more than show code; it explains **why transitions preserve constraints**.

Assume the state before a reservation satisfies:

\[
available \ge 0,\qquad
reservedTotal \ge 0,\qquad
available+reservedTotal=capacity
\]

For a request `q > 0`:

**Case A — insufficient stock:**

\[
available < q
\]

The update filter does not match, and the transaction does not commit a reservation. The prior valid state remains unchanged.

**Case B — sufficient stock and transaction commits:**

\[
\begin{aligned}
available' &= available-q\\
reservedTotal' &= reservedTotal+q
\end{aligned}
\]

Since `available >= q`, we have:

\[
available' \ge 0
\]

And:

\[
\begin{aligned}
available'+reservedTotal'
&=(available-q)+(reservedTotal+q)\\
&=available+reservedTotal\\
&=capacity
\end{aligned}
\]

Thus `I_1`–`I_3` are preserved provided every write path follows the same rules.

If the transaction also inserts exactly one reservation with `quantity=q` and no other operation distorts the counters, the sum condition `I_4` is likewise maintained across the commit step.

**Assumptions to state explicitly:** valid initial state; no ad-hoc admin scripts directly mutating `available` or `reservedTotal`; no numeric overflow; duplicate requests are not applied unchecked; cancellation and restock operations are proven separately.

Atomicity, isolation, and proper constraints are what make this inductive argument hold under concurrent transactions.

## 13. Idempotency: ACID Does Not Guarantee “Each Request Processed Once”

Consider this network scenario:

~~~text
Client sends REQ-501 reserve(3)
        │
        ▼
Database transaction commits successfully
        │
        X  Response is lost
        │
        ▼
Client times out, unsure if committed
        │
        ▼
Client retries REQ-501
~~~

If the server treats the retry as a new request, it could reserve another 3 units even though each individual transaction is **ACID**.

**Idempotency** is an additional requirement: the same business intent with the same `requestId` must not produce duplicate side effects.

### Approach

- The client generates a **stable idempotency key / request ID** for an intent.
- The DB records the request identifier alongside the business update within an appropriate atomic boundary.
- If the same ID arrives again, the server reads the **committed result** and returns it instead of allocating again.
- If the same ID arrives with a different payload, return a **conflict** rather than assuming it is a valid retry.
- Retain IDs and states long enough to cover the window in which clients may retry.

In the MongoDB example, `_id=requestId` prevents **two reservations with the same ID** from committing in the collection. If a second transaction attempts to insert the duplicate ID, it fails and rolls back; its inventory deduction cannot commit alone.

However, the sample code does not yet **return the committed result of the original request**. To complete it, the API layer must catch duplicate-key errors, look up the authoritative reservation, compare `sku/quantity`, and return the stored status. On unknown commit outcomes, the client must reuse the same ID when querying or retrying.

### Should Failed Outcomes Be Stored?

If a request is valid but **stock is insufficient**, a system can either:

- Return failure **without storing an outcome**; a later retry after restocking can succeed.
- Or store `REJECTED_INSUFFICIENT_STOCK` under the request ID so retries receive the same outcome.

Both semantics can be valid depending on the product, but they behave differently. Define the idempotency contract before implementation.

### Phrase “Exactly Once” Carefully

Networks, client retries, and crashes cause calls to be delivered multiple times. Instead of broadly claiming “every message is processed exactly once,” design an **effectively-once business effect** within a clear boundary using unique IDs, conditional updates, transactions, and duplicate handling.

**ACID protects a transaction; idempotency protects the effect of an intent across repeated sends/deliveries.**

## 14. Ambiguous Outcome States Around Commit

An API calling a database can encounter:

| Status from Client's Perspective | What May Have Actually Happened | Handling Direction |
| --- | --- | --- |
| Received success | Commit confirmed per policy | Return finalized business result |
| Received validation error | Request invalid | Fix input; do not retry verbatim |
| Condition not matched | Insufficient stock or constraint unmet | Return rejection per contract |
| Transaction conflict | Competing operation | Retry whole transaction per policy with bounds |
| Timeout during commit | May or may not have committed | Look up by request ID, retry idempotently |
| Connection lost before response | Outcome uncertain | Do not assume total failure |

The crucial point is that **timeout does not equal rollback**. A write that already committed may simply fail to deliver its response to the client.

If an application sees a timeout and retries using a **new request ID**, the atomicity of each individual call cannot prevent duplicate effects. If an application sends a “success” email before commit, a subsequent transaction abort cannot recall that email.

## 15. Business States and Conditional Transitions

ACID is valuable for protecting a **state machine**. For example:

~~~text
PENDING → RESERVED → PAID → SHIPPED
   │          │
   ▼          ▼
CANCELLED  CANCELLED
~~~

Not every arrow is valid. For instance, a `CANCELLED` order must not jump directly to `SHIPPED` just because a client replays an old request.

A conditional update can enforce this:

~~~javascript
const result = await db.collection("orders").updateOne(
  {
    _id: "O-501",
    status: "RESERVED"
  },
  {
    $set: {
      status: "PAID"
    },
    $inc: {
      revision: 1
    }
  }
);

if (result.matchedCount !== 1) {
  // Status already changed, order does not exist, or condition failed.
}
~~~

This single-document operation prevents two requests from arbitrarily applying a state transition from a stale version, provided all writers respect the state machine.

### Optimistic Concurrency via Revision

If the application reads an order at `revision=7` and wants to edit it:

~~~javascript
db.orders.updateOne(
  {
    _id: "O-501",
    revision: 7
  },
  {
    $set: { deliveryNote: "Deliver during business hours" },
    $inc: { revision: 1 }
  }
);
~~~

Only one writer that read revision 7 can advance it to 8 using the same match condition; another writer must re-read and decide how to merge or retry.

**Compare-and-set / conditional updates** are often a simple, sufficient mechanism for single-record invariants. You do not need multi-record transactions for every single-field update.

## 16. DynamoDB: Conditional Writes and Multi-Item Transactions

**Amazon DynamoDB** provides write operations with **ConditionExpression** and supports **multi-item transactions** via APIs such as `TransactWriteItems`/`TransactGetItems` within the service's current limits.

### Single Item: Conditional Update

Suppose an item is:

~~~json
{
  "pk": "SKU#100",
  "available": 5,
  "reservedTotal": 0
}
~~~

Deducting 3 can be expressed with a conditional update (low-level structure example):

~~~javascript
const updateInventory = {
  TableName: "Inventory",
  Key: {
    pk: { S: "SKU#100" }
  },
  UpdateExpression:
    "SET available = available - :q, " +
    "reservedTotal = reservedTotal + :q",
  ConditionExpression:
    "attribute_exists(pk) AND available >= :q",
  ExpressionAttributeValues: {
    ":q": { N: "3" }
  }
};
~~~

If the condition fails, the update is rejected rather than driving stock negative. This protects the local invariant on **a single item**, assuming valid numeric types and initial state.

### Multiple Items: TransactWriteItems

If a separate reservation item must also be created, a logical transaction may look like:

~~~javascript
const request = {
  TransactItems: [
    {
      Update: {
        TableName: "Inventory",
        Key: {
          pk: { S: "SKU#100" }
        },
        UpdateExpression:
          "SET available = available - :q, " +
          "reservedTotal = reservedTotal + :q",
        ConditionExpression:
          "attribute_exists(pk) AND available >= :q",
        ExpressionAttributeValues: {
          ":q": { N: "3" }
        }
      }
    },
    {
      Put: {
        TableName: "Reservations",
        Item: {
          pk: { S: "REQ#501" },
          sku: { S: "SKU#100" },
          quantity: { N: "3" },
          status: { S: "RESERVED" }
        },
        ConditionExpression: "attribute_not_exists(pk)"
      }
    }
  ]
};
~~~

This is an **illustrative payload to demonstrate the API**, not a complete SDK call. You must handle proper request types, permissions, quotas, validation, and cancellation/error handling for the respective SDK.

Within a supported DynamoDB transaction, the system will not commit only the inventory update while omitting the reservation put.

**Limits to remember:**

- DynamoDB transactions have **specific scopes and quotas**, not arbitrary transactions over all global resources.
- Transactions providing strong guarantees on supported write paths **do not make GSIs strongly consistent**; GSIs remain asynchronously updated.
- Global tables and cross-Region replication have their own semantics; you cannot infer that a transaction in one Region is globally atomic/serializable across all Regions.
- Operations can contend, be cancelled, and require retries/idempotency.
- Do not replace a transaction with “Query GSI, if reservation not found then Put” when strong uniqueness is required.

## 17. Redis: Atomic Commands, MULTI/EXEC, and What Not to Assume

Redis generally processes individual commands with the atomic semantics of that command within the executing instance. It also provides **`MULTI`/`EXEC`**, **`WATCH`**, and scripting to coordinate multiple operations.

### An Atomic Command Is Not an Entire Workflow

~~~redis
DECRBY inventory:SKU-100:available 3
INCRBY inventory:SKU-100:reserved 3
~~~

Two separate commands do not automatically provide an atomic “sufficient stock” check across both changes. Without proper conditions and coordination, stock can go negative or state can be mutated between the two commands.

### MULTI/EXEC

~~~redis
MULTI
DECRBY inventory:SKU-100:available 3
INCRBY inventory:SKU-100:reserved 3
EXEC
~~~

Commands inside are executed as a group **without other clients' commands interleaving** on the Redis instance under `MULTI/EXEC` semantics. However:

- That group alone **does not check** whether at least 3 units are available.
- `MULTI/EXEC` **is not a SQL transaction with full rollback on a command's runtime error**. Certain runtime errors inside the block do not revert commands that already ran.
- Result durability still depends on persistence/AOF/fsync/replication and configuration.

Therefore, do not treat `MULTI/EXEC` as full ACID equivalent to all transactional DBMSs.

### WATCH for Contention Control

A flow might do:

~~~text
WATCH inventory key(s)
GET available
If available < q:
    UNWATCH
    return insufficient stock
Else:
    MULTI
    DECRBY available q
    INCRBY reserved q
    EXEC
If EXEC aborts because watched key changed:
    retry from read step, with bounded attempts
~~~

This is **pseudocode**; using `WATCH` correctly requires considering which keys can change, data types, retries, and failure modes. A carefully written Lua script can also check and update in a single atomic execution on Redis, but **a script that errors mid-way after writing does not automatically roll back prior writes**.

Do not store financial balances or critical reservations in a Redis cache configured with an eviction policy that can drop keys and treat it as a durable source of truth, unless the architecture explicitly accepts and mitigates that risk.

## 18. Cassandra: LWT Differs from SQL-Style Multi-Record Transactions

**Apache Cassandra** uses a distributed model based on partitions and replicas. Concepts to distinguish:

- **Normal writes** governed by Cassandra's consistency levels.
- **Batches** for grouping mutations with specific semantics/guarantees.
- **Lightweight transactions (LWT)** based on compare-and-set/Paxos within supported scopes, typically using `IF`.

### Conditional Update with LWT

Suppose a table:

~~~sql
CREATE TABLE stock_by_sku (
    sku text PRIMARY KEY,
    available int,
    reserved_total int,
    revision int
);
~~~

The application reads:

~~~text
sku = SKU-100
available = 5
reserved_total = 0
revision = 7
~~~

And wants to deduct 3 using compare-and-set:

~~~sql
UPDATE stock_by_sku
SET available = 2,
    reserved_total = 3,
    revision = 8
WHERE sku = 'SKU-100'
IF revision = 7;
~~~

**Meaning:** apply the update only if `revision` still matches. If another writer already updated `revision`, the `IF` condition fails; the application must re-read and compute the new transition rather than blindly writing values based on the stale snapshot.

This is an example of **LWT on a single row/partition** to protect a local invariant, not arbitrary transaction syntax across rows in multiple partitions.

### Batch Does Not Create Multi-Partition Isolation

A Cassandra `BATCH` can group multiple mutations, but **do not assume a logged batch equals a SQL ACID transaction with multi-record isolation and rollback**. A logged batch aims to ensure mutation delivery under Cassandra's batchlog mechanism, incurring batchlog overhead and specific atomicity properties; it does not let applications automatically rely on a consistent snapshot or cross-partition constraint checks like a serializable transaction.

If you need a “never exceed tenant-wide quota” invariant spanning multiple partitions, you must design an appropriate coordination mechanism, data grouping, or authoritative source; **do not just wrap multiple UPDATEs in a BATCH** and claim ACID.

### When Is LWT Reasonable?

- Unique claim / compare-and-set on a single key.
- Conditional state transitions.
- Protecting a version counter within Cassandra's supported scope.

**Trade-off:** LWT incurs extra coordination/round trips and can increase latency compared to normal writes. Do not use LWT for high-volume event writes unless there is a specific invariant that requires it.

## 19. Comparison Table of Invariant-Protection Mechanisms

| System or Mechanism | Primary Boundary | What Can It Help Protect? | Caveats |
| --- | --- | --- | --- |
| **MongoDB single-document update** | Single document | Conditional stock deduction, state transitions | Does not automatically update other records |
| **MongoDB multi-document transaction** | Operations in the same transaction session within supported scope | Inventory + reservation commit together | Snapshot is not automatically serializable; conflict/retry & cost |
| **DynamoDB conditional write** | Single item/operation | Reject write if condition fails | Does not commit multiple items atomically |
| **DynamoDB TransactWriteItems** | Multi-item transaction within service limits | Multi-item atomicity/conditions | Quotas, contention, eventual GSIs, Regional scope |
| **Redis single command/script/MULTI** | Instance/keys and command semantics | Properly designed atomic read-modify-write | MULTI does not roll back runtime errors; separate durability config |
| **Cassandra LWT** | Conditional mutation within supported scope | Compare-and-set and update contention | Coordination cost; not arbitrary multi-partition transactions |
| **Read model / event-driven projection** | Separate sync path from source | Fast queries tailored to access patterns | Lag/retries/duplicates; no immediate source invariant |
| **Multi-service Saga / workflow** | Multiple local transactions | Business progression and compensation | Intermediate states visible; not a single global ACID transaction |

The goal of this table is not to rank DBMSs. The same invariant can be protected via a **single conditional record**, a **transaction**, or a **different data design** depending on scope and workload.

## 20. When Operations Span Multiple Services: Why Single-DB ACID Is Not Enough

Ordering systems often combine:

~~~text
Order service DB
Inventory service DB
Payment provider
Notification service
~~~

Suppose:

~~~text
1. Order DB creates O-501
2. Inventory DB reserves 3 units
3. Payment provider captures funds
4. Email service sends confirmation
~~~

An Order DB transaction cannot automatically roll back funds captured at an external Payment provider. That is a **distributed workflow** problem, not simply a single-DBMS transaction.

### Saga / Business State Pattern

~~~text
PENDING
   │
   ▼
RESERVING_STOCK
   │ succeeds
   ▼
AWAITING_PAYMENT
   │ succeeds
   ▼
CONFIRMED

If a step fails:
  → CANCELED or COMPENSATING
  → release reservation when appropriate
~~~

A Saga consists of **local transactions** along with compensating actions, retries, or waiting states. It does not guarantee that the overall process **never exposes intermediate states**. Instead, the business must define:

- Which states are visible to users?
- How long can a reservation be held at maximum?
- When payment succeeds but the order is not yet updated, how do retries/reconciliation work?
- If a refund fails, who is responsible for handling it?
- How do we avoid releasing stock twice?

### Compensation Is Not Physical Rollback

Once an email is sent, you cannot reliably “unsend” it from a recipient's inbox. Once a payment is captured, you can issue a **refund** as a new transaction, rather than erasing the old payment record.

Thus, **compensation is a new business operation**, which can itself fail and requires its own idempotency. Do not call a saga globally ACID merely because some steps can eventually be compensated.

## 21. Transactional Outbox: Committing Data and Events Together

A common failure mode:

~~~text
1. Commit order=PAID to DB → succeeds
2. Publish OrderPaid event → process crashes

Result:
  Order is PAID
  Other systems never learn about the event
~~~

Reversing the order is equally dangerous:

~~~text
1. Publish OrderPaid event → succeeds
2. Commit order=PAID → fails

Result:
  Consumers act on an event that has no corresponding source state
~~~

The **Transactional Outbox** pattern addresses this when the DB supports transactions across the relevant records:

~~~text
BEGIN TRANSACTION
  Update order=PAID
  Insert outbox event OrderPaid(orderId, eventId, version)
COMMIT
           │
           ▼
Outbox publisher reads committed events
           │
           ▼
Sends to broker, retrying as needed
           │
           ▼
Consumer processes idempotently
~~~

Advantage: updating the source state and recording an event **to be emitted** commit together in the DB. However, an outbox **does not guarantee the broker receives each event only once**; the publisher may resend after a timeout. Consumers must use `eventId`, version, or deduplication to avoid duplicate effects.

If the DBMS lacks suitable transaction support, you need another mechanism such as change data capture / streaming tied to the commit log or a recoverable state protocol. Do not simply add an `outbox` collection with two independent writes and call it a transactional outbox.

## 22. When Should You Avoid Long-Running Transactions?

Multi-record transactions carry overhead:

- Holding snapshots, metadata, locks, or concurrency resources.
- Increasing conflict risk when multiple requests touch the same data.
- Increasing wait times and p95/p99 latency.
- Putting pressure on the storage engine, replication, or transaction coordinator.
- Hitting DBMS-imposed limits on duration, item count, or size.

Therefore, avoid patterns like:

~~~text
BEGIN TRANSACTION
  Read inventory
  Wait 8 seconds for HTTP call to payment provider
  Wait 3 seconds to send email
  Update order
COMMIT
~~~

Waiting on external network I/O stretches transaction lifetimes, increases contention, and complicates failure handling. Instead, try to:

1. **Prepare input data and run validation** before the transaction if doing so preserves correctness.
2. Inside the transaction, perform only **the reads/writes that genuinely require atomicity/isolation**.
3. Commit quickly.
4. Execute external tasks via appropriate state transitions, outbox, or workflows.
5. On conflicts, retry with bounded attempts, backoff, and the same idempotency ID.

Do not pull a step that **must commit together** out of the transaction merely to shorten duration; establish invariants first, optimize second.

## 23. Common Misconceptions About ACID in NoSQL

| Claim | Problem | More Accurate Understanding |
| --- | --- | --- |
| “NoSQL has no transactions.” | Many systems have atomic updates and several have multi-record transactions | Check the exact scope and guarantees |
| “With ACID, we don't need validation.” | A transaction can still commit business-invalid data | State and enforce invariants explicitly |
| “One update command is atomic, so the whole request is atomic.” | A request may touch multiple records or systems | Define the true transaction boundary |
| “ACID Consistency is the same as eventual consistency.” | Two concepts at completely different layers | Distinguish invariants from replica freshness |
| “Snapshot isolation always prevents write skew.” | Two transactions can modify different records | Check serializability or introduce a shared conflict point |
| “Durable means data can never be lost.” | Durability depends on failure model, sync, replication, and backups | Document the failure model and ACK semantics |
| “Timeout means rollback.” | Commit may have succeeded while the response was lost | Query/retry idempotently |
| “Any transaction retry is safe.” | Callbacks might re-send emails or re-charge payments | Keep non-idempotent side effects out of transaction callbacks |
| “A secondary unique index makes check-then-insert safe in every DBMS.” | Secondary indexes/read paths may be eventual or non-unique | Use genuine uniqueness constraints / conditional writes |
| “Redis MULTI rolls back like SQL.” | Some runtime errors do not roll back already-executed commands | Read Redis's actual semantics |
| “Cassandra BATCH equals multi-row serializable ACID.” | Batch and LWT have different scopes and guarantees | Identify partitions, conditions, and consistency levels |
| “DynamoDB GSIs reflect writes immediately.” | GSIs are eventually consistent | Use read paths with appropriate guarantees |
| “A Saga is a cross-service ACID transaction.” | Exposes intermediate states and uses compensating actions | Design state machines, retries, and reconciliation |
| “Outbox guarantees consumers receive events once.” | Publishing can retry and duplicate | Implement consumer idempotency |
| “ACID alone prevents overselling.” | Also requires stock conditions, numeric checks, retries, and controlling all write paths | Protect invariants end-to-end |

## 24. Failure Matrix: How Does Stock Reservation React?

Suppose the transaction includes **deducting inventory** and **creating a reservation**:

| Scenario | Expected Outcome Under Correct Design | Concern to Address |
| --- | --- | --- |
| Invalid `quantity=-3` | Rejected before writing | Validation |
| Only 2 in stock, 3 requested | Reservation does not commit | Conditional write |
| Two concurrent requests for 4 and 3 when 5 remain | Both cannot be accepted | Isolation / atomic condition |
| Crash before commit | Partial state is never treated as committed | Atomicity / recovery |
| Crash after commit and ACK | State recovers according to promised durability | WAL / sync / replication |
| Reservation insert fails after inventory update in transaction | Entire transaction aborts | Atomicity |
| Duplicate request ID with different payload | Return conflict, do not allocate again | Uniqueness / idempotency |
| Response lost after commit | Client looks up by ID or retries with same ID | Unknown outcome |
| Payment succeeds but order unconfirmed | Workflow / reconciliation / compensation | Cross-service consistency |
| Event publish fails after order commit | Outbox / CDC and retries | Reliable event delivery |
| Replica / secondary index lags behind | Do not use stale read path to enforce strong invariants | Read consistency |
| Admin edits `available` directly | Prevent via permissions/constraints and proper procedures | All write paths must uphold invariants |

### An Often-Overlooked Counterexample

Suppose the reservation transaction is completely sound, yet an admin script can run:

~~~javascript
db.inventory.updateOne(
  { _id: "SKU-100" },
  { $set: { available: 1000 } }
);
~~~

This breaks `available+reservedTotal=capacity` if `capacity` remains 5. No transaction can protect an invariant when **another authorized write path intentionally bypasses the rules**.

Therefore, a correctness proof must specify **which operations are permitted to mutate the data**, including migrations, batch jobs, admin tools, and recovery procedures.

## 25. Choosing Guarantee Levels by Business Risk

Not every operation requires the same transactional strength.

| Operation | Typical Requirement | Technical Direction |
| --- | --- | --- |
| Update user nickname | Avoid unexpected overwrites | Atomic single-record update, optional revision |
| Increment page views | Minor discrepancies acceptable if business allows | Counter/batch/event stream per SLO |
| Deduct stock to reserve an order | No overselling, no duplicate reservations | Conditional update, transaction with reservation |
| Transfer funds between two accounts | Preserve total funds and ledger trail | Transaction on ledger/accounts or appropriate financial protocol |
| Apply promo code limited to 100 uses | Never exceed quota; one order cannot reuse | Atomic quota + unique usage record |
| Send confirmation email | Asynchronous handling acceptable; prevent duplicates when needed | Outbox/event + idempotent worker |
| Build search index | Bounded sync lag acceptable | Eventual read model, replay/rebuild |
| Generate monthly summary report | Reconcile at a consistent cutoff | Batch/snapshot/cutoff version |

Some workloads **genuinely require strong consistency and transactions**, while others accept **eventual convergence** with reconciliation. There is no reason to pay for multi-record transactions on a best-effort counter if the cost exceeds requirements; equally, you cannot rely on an eventually consistent counter to enforce a strict monetary quota without additional design.

## 26. Money Transfer Example: What Does ACID Protect?

Suppose Wallet A transfers **300 minor currency units** to Wallet B, with initial balances:

~~~text
Wallet A: 1000
Wallet B: 500
Total:    1500
~~~

Afterward:

~~~text
Wallet A: 700
Wallet B: 800
Total:    1500
~~~

**Invariants:** balances are non-negative if overdrafts are forbidden; total sum is unchanged for internal transfers; an auditable transaction record exists.

A proper transaction might require:

~~~text
BEGIN
  Debit A if balance >= 300
  Credit B by 300
  Insert ledger transferId=TR-001
COMMIT
~~~

- **Atomicity:** cannot debit A without crediting B within the transaction scope.
- **Consistency:** preserves total balance and balance bounds.
- **Isolation:** two concurrent transfers cannot spend the same stale balance to overdraw.
- **Durability:** after commit ACK, ledger entries and balances survive according to guarantees.

If Wallet A and Wallet B live in **two different services/DBs** without a cross-DB transaction, the workflow needs its own coordination mechanism; you cannot claim the same ACID semantics merely because each local DB supports transactions.

### Ledger as the Authoritative Source

Many financial systems choose an append-only *ledger* with balanced debit/credit entries and sum invariants, rather than treating two freely mutable balance fields as the sole source of truth. That is a data-modeling and auditing decision, not something ACID solves automatically.

When using integer minor units, you still must guard against overflow and currency mismatches. Exact arithmetic and transaction isolation are **two distinct requirements, both necessary**.

## 27. Seat Booking Example: Why Checking Individual Seats Is Not Enough

An event has 100 seats. A `seats` table tracks each seat as `AVAILABLE/RESERVED`.

Requirement:

> “Book seat A12 exactly once.”

If each seat has its own record:

~~~text
Seat A12 = AVAILABLE
~~~

a conditional update:

~~~text
UPDATE seat A12
IF status == AVAILABLE
SET status = RESERVED, reservationId = R1
~~~

may suffice to prevent two requests from claiming the same seat, provided the DBMS supports an appropriate atomic condition.

However, the requirement:

> “Book contiguous seats A12, A13, A14; or book none at all.”

requires **group atomicity across all three seats** or an explicit hold/compensation protocol with clear states. Three independent updates could reserve A12 and A13 and then fail on A14.

**Transaction boundaries derive from business promises**, not by default from “one record” or “one request.”

## 28. Practice Exercises

### Exercise 1 — Classify A, C, I, D

Identify the primary ACID property involved in each scenario:

1. An order has a reservation, but inventory was not deducted.
2. Two clients both deduct from a balance based on a stale snapshot.
3. The system acknowledges commit success, restarts, and loses the data.
4. Writing a reservation quantity of `-5` corrupts counter totals.

**Hint:** focus respectively on Atomicity, Isolation, Durability, and Consistency/validation. Real-world incidents can involve multiple properties.

### Exercise 2 — Stock Allocation Invariant

A warehouse has `capacity=20`, `available=20`, `reservedTotal=0`. State the invariants and write the update formulas for `reserve(q)`. Prove why the condition `available >= q` and an atomic update preserve `available + reservedTotal = capacity`.

**Hint:** analyze both matching and non-matching cases and use algebraic addition.

### Exercise 3 — Do Two Documents Need a Transaction?

A system stores `inventory` in one document and `reservations` in another collection. If the requirement is “every accepted reservation must correspond to deducted stock,” is a single `updateOne` on inventory sufficient? Propose a boundary and commit steps.

**Hint:** single-document atomicity does not cover inserts into another collection; you need a multi-document transaction or an alternative data model/protocol.

### Exercise 4 — Write Skew

Two staff members A and B are both `ON_DUTY`. Either may go off duty only if at least one person remains on duty. Two transactions both observe two people on duty and update different records.

Why might snapshot isolation be insufficient? Propose a way to introduce a shared contention point or use appropriate isolation.

**Hint:** the two transactions modify different records, so they can avoid a write-write conflict while still breaking the “at least one on duty” invariant.

### Exercise 5 — Retry After Timeout

The `reserve(2)` API committed, but the response was lost. The client retries with a new `requestId`. Why doesn't ACID on each transaction prevent double reservation? Propose an idempotency contract.

**Hint:** the ID must be stable for a given intent; you need a result record tied to the ID and an appropriate transaction/conditional write.

### Exercise 6 — Redis MULTI/EXEC

Read the snippet:

~~~redis
MULTI
DECRBY available 3
INCRBY reserved 3
EXEC
~~~

List at least three missing pieces before calling this a safe ordering operation.

**Hint:** no sufficient-stock check, no reservation ID/idempotency, no durability definition, and MULTI lacks SQL-style rollback when a command fails at runtime.

### Exercise 7 — DynamoDB GSI

An order was just written as `PAID` to the base table. A GSI query by status does not find the order yet. Can you conclude the base write transaction rolled back? Why or why not?

**Hint:** GSIs have eventual propagation delay; distinguish source transaction commit from secondary index freshness.

### Exercise 8 — Cassandra BATCH and LWT

An application needs to protect a per-key quota in Cassandra. When is compare-and-set with `IF` useful? Why doesn't grouping statements across different partitions in a logged `BATCH` create a serializable ACID transaction?

**Hint:** CAS checks a revision/value within a supported scope; batch does not add snapshot isolation or cross-partition predicate consistency.

### Exercise 9 — Outbox

The Order service commits `status=SHIPPED` and crashes before publishing `OrderShipped`. Describe how a transactional outbox resolves this gap. Why do consumers still need deduplication?

**Hint:** state and outbox event commit together, and the publisher retries; retries can produce duplicates.

### Exercise 10 — Choosing a Transaction Boundary

Analyze three requirements:

1. Change display name in a single user document.
2. Deduct a wallet balance and write exactly one ledger entry.
3. Capture funds via a payment gateway and send a confirmation email.

For each requirement, identify the atomic scope to consider and whether a single DBMS transaction suffices.

**Hint:** a single-document update can suffice for (1); (2) depends on where the ledger lives; (3) spans external systems outside the DB, requiring workflow/outbox/idempotency.

### Exercise 11 — Inspecting Durability Configurations

One system writes a WAL but returns ACK before the WAL is synced; another waits for a durable WAL and majority replicas per policy. Why can't you say both “have a WAL so they are equally durable”?

**Hint:** ACK timing and failure models differ; sync and replication provide different commitment levels.

### Exercise 12 — Writing a Failure Matrix

For a promo code capped at 100 uses, list:

- Invariants for total usage and at-most-once application per order.
- Steps that must commit together.
- Conditions needed for two concurrent requests.
- Handling retries after timeout.
- What happens if reporting reads from an eventual read model.

**Hint:** consider a quota record with conditional update, a unique usage record per order/request, and a transaction within an appropriate scope; the read model serves display only if staleness is acceptable.

## 29. Design Checklist for an ACID Business Operation

Before implementing, document clearly:

### 29.1. Business Scope

- What are valid inputs and value domains?
- Which states are allowed, and which state transitions are prohibited?
- Which invariants must hold **immediately after commit**?
- Which invariants may converge eventually per policy?

### 29.2. Data Scope

- Which records/documents/items are involved?
- Do they reside within a natural single atomic update boundary?
- Is a multi-record transaction needed?
- Is any data located in external services outside the DB transaction?

### 29.3. Concurrency and Retries

- How can requests on the same key contend?
- Are check conditions embedded inside the atomic update/transaction?
- Does the isolation level prevent dangerous anomalies?
- Can the transaction abort and be retried safely?
- Does every intent carry a stable requestId/idempotency key?

### 29.4. Commit and Failures

- When does the DB return an ACK?
- Is the WAL/journal durable?
- How many replicas acknowledge?
- How does the client resolve unknown commit outcomes?
- How are recovery, backups, failover, and reconciliation handled?

### 29.5. Systems Outside the DB

- Are there irreversible side effects?
- Is there an outbox/CDC to emit events after commit?
- Are consumers idempotent?
- If a workflow fails mid-way, does it compensate or wait for resolution?

### 29.6. Operations and Verification

- Are there metrics for transaction conflicts/aborts/retries/latency?
- Are invariant violations monitored and reconciliation jobs running?
- Are there tests for crashes, failovers, timeouts, and duplicate messages?
- Do all write paths—including admin scripts, migrations, and batch jobs—uphold the invariants?
- Are tenant/authorization boundaries enforced across transactions and queries?

## 30. Specification Template for a Reservation Transaction

An engineering team can write a design specification like:

~~~yaml
operation: ReserveInventory
input:
  - requestId
  - tenantId
  - sku
  - quantity
preconditions:
  - "quantity is a positive supported integer"
  - "tenant and sku are valid"
  - "available >= quantity"
businessInvariants:
  - "available >= 0"
  - "reservedTotal >= 0"
  - "available + reservedTotal = capacity"
  - "reservedTotal matches committed active reservations"
  - "one accepted effect per requestId"
transactionBoundary:
  - "conditional inventory update"
  - "reservation insert with unique requestId"
commitPolicy:
  isolation: "Explicitly selected for the DBMS and invariant"
  durability: "Explicit write concern / acknowledgment policy"
retryPolicy:
  transientConflicts: "Retry whole transaction with bounded backoff"
  unknownCommit: "Resolve using requestId"
  duplicateRequest: "Return existing result if payload matches"
excludedExternalEffects:
  - "Payment provider call"
  - "Email/SMS delivery"
events:
  publication: "Transactional outbox or approved equivalent"
  consumers: "Idempotent by eventId"
verification:
  - "Concurrent reservations exceeding available"
  - "Failure between writes before commit"
  - "Timeout after commit"
  - "Duplicate requestId"
  - "Crash/failover under configured durability"
  - "Invariant reconciliation"
~~~

This is a **specification template**, not a direct configuration for MongoDB, DynamoDB, or Cassandra. Fields like isolation and durability must be filled in with the guarantees of the chosen DBMS, never written generically as “ACID: true.”

## 31. Summary

**ACID is valuable when each letter maps to a concrete business promise:**

1. **Atomicity** keeps changes that belong together from committing halfway. You must know whether the boundary is a single document, a single item, or multiple records.
2. **Consistency** requires the post-transaction state to uphold defined **invariants**. A DBMS does not automatically know unexpressed business rules.
3. **Isolation** governs how concurrent transactions interact. Conditional atomic updates, compare-and-set, snapshot, or serializable transactions must be chosen according to the anomalies you must prevent; snapshots do not automatically eliminate all write skew.
4. **Durability** is the commitment that committed changes survive defined failure classes. WAL, sync, replication, and backups play distinct roles; storage engine names or NoSQL labels do not determine durability on their own.
5. **ACID does not automatically handle retries, duplicates, or systems outside the DB.** Idempotency keys, request state, transactional outbox, sagas, and reconciliation complete end-to-end correctness.
6. **Avoid transactions larger than necessary**, yet never split changes that must commit together just for speed. Balance invariants, contention, latency, and operational complexity.

**Practical rule:** before any critical operation, ask **“what must absolutely never go wrong?”**, write it down as an invariant, find **the minimal set of data that must change together**, and verify whether the DBMS provides the exact **atomicity, isolation, and durability within that scope**. That is how you use ACID to protect business correctness on NoSQL rather than treating ACID as a mere technical slogan.
