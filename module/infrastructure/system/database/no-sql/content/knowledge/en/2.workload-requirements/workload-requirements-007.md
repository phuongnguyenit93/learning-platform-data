# Identifying Business Invariants and Consequences of Inconsistent Data

In NoSQL database design, the first question is not “how many nodes should we use?” or “which consistency level should we pick?”, but rather: **what must absolutely never happen to business data, even under concurrent requests, lagging replicas, or a node failure?**

A system can tolerate a few seconds of delay in displaying like counts on screen, yet it can hardly accept selling the same seat to two customers. Both situations involve inconsistent data, yet their consequences and design mitigations are completely different.

This lesson focuses on turning business requirements into **verifiable invariants**, defining **consistency boundaries**, and quantifying **consequences of violations** before choosing data models, keys, partitioning, read/write modes, and error handling in NoSQL.

## 1. What Is a Business Invariant?

A **business invariant** is a condition that must hold true for valid business state at the points or boundaries to which the system commits. For example:

- A seat in a given screening **cannot have more than one confirmed, active booking**.
- A payment request carrying the same business identifier **must never create two independent charges**.
- When overdrafts are disallowed by policy, **a wallet’s available balance must not drop below 0 after a committed transaction**.
- A completed order **must not automatically revert to in-progress merely because an old event arrived late**.
- A customer identifier **must reference a valid customer** according to agreed creation and deletion policies.

Invariants answer **“which states count as business-correct?”**; consistency mechanisms answer **“how does the system maintain or restore that state?”**.

This can be modeled simply:

~~~text
I(S) = true  if business state S satisfies all defined rules
I(S) = false if S violates at least one rule

A valid operation:
S_before  --[operation + guard condition]-->  S_after
I(S_before) = true                            I(S_after) = true
~~~

A “must always hold” rule must specify **scope**. For instance, per seat and screening, at most one booking is confirmed—**not** that each customer can buy only one ticket system-wide. An invariant must also specify **timing**: before and after a committed operation, after an asynchronous processing step, or after an entire workflow completes?

### Distinguishing Four Commonly Conflated Requirement Types

| Requirement Type | Question to Answer | Example |
| --- | --- | --- |
| **Safety invariant** | What must never happen in committed state? | One seat having two valid ticket owners |
| **State / transition rule** | Which state may transition to which state? | A canceled order must not change to delivered due to a late event |
| **Freshness / staleness requirement** | How stale may displayed information be for readers? | Displayed stock count updates within 5 seconds |
| **Liveness / recovery requirement** | Within how long must an accepted event finish processing? | A succeeded payment must be reconciled with its order within 2 minutes |

Not every screen displaying stale data means the system broke an invariant. A replica might return seat status “available,” yet when the user clicks confirm, the authoritative datastore rejects the transaction because the seat was already sold. Conversely, if the application allows selling tickets based on a stale read without rechecking on write, the invariant is at risk of breaking.

**Decisive point:** distinguish **observed data that may be stale** from **an erroneously committed business decision**.

## 2. Why Does NoSQL Make This Question Crucial?

NoSQL spans multiple models including key–value, document, wide-column, and graph. These systems differ in atomicity, transactions, replication, partitioning, and consistency levels; you cannot apply one blanket policy to all NoSQL systems.

In distributed systems, a single change may pass through several steps:

~~~text
Customer confirms purchase
          |
          v
  Write-receiving node
          |
          +--> Authoritative data is updated
          |
          +--> Other replicas receive the change later
          |
          +--> Indexes / projections / caches update later
          |
          +--> Events sent to inventory, payments, notifications
~~~

These steps can finish at different times. Thus, two components may observe two different versions—both valid under the storage mechanism—even though the business expects one ultimate outcome.

Common sources of inconsistent data:

1. **Stale reads:** A replica, cache, or projection has not yet received the latest update.
2. **Concurrent writes:** Two requests both check a valid precondition and then both write; one or both results may be wrong without atomic protection.
3. **Lost updates:** Two operations compute from the same version, and the later write overwrites the earlier one.
4. **Partial multi-object writes:** One object changed while a related object did not due to a mid-flight failure.
5. **Duplicate or out-of-order events:** Retries or queue redeliveries cause an operation to run twice, or an old event overwrites newer state.
6. **Network partitions or node role changes:** Components lose contact, and read/write/sync behavior diverges depending on the DBMS mechanism.

**Data replication does not automatically guarantee business correctness.** Having multiple replicas helps fault tolerance, yet it raises questions about which replica may acknowledge operations, how many replicas must confirm, and how fresh a read is guaranteed to be.

## 3. From Business Prose to a Verifiable Invariant

A requirement like “don’t oversell stock” is still vague. Before selecting technical solutions, clarify the object, scope, calculation method, and exceptions.

### Step 1: Identify the Object and Authoritative State

Ticketing store example:
- **Object:** A seat.
- **Distinguishing key:** The pair **(showId, seatId)**—not just **seatId**, because seat A12 exists across many screenings.
- **Statuses:** AVAILABLE, HELD, CONFIRMED, CANCELLED, or EXPIRED (illustrative model).
- **Authoritative source:** The booking record or seat-state record chosen as the decision point.
- **Rule:** Each pair **(showId, seatId)** has at most one active, valid CONFIRMED ownership.

Testably written:

~~~text
For all (showId, seatId):
count(activeConfirmedBookings(showId, seatId)) <= 1
~~~

If **HELD** also grants exclusive temporary seat ownership, add another rule: at any point, the system accepts at most one unexpired hold for the same seat, and confirmation can only be executed by the holder of that valid hold.

### Step 2: Define Time Boundaries

“Never issue two confirmed tickets” is a commitment at **ticket confirmation time**. “The seat-selection screen must be immediately accurate” is a commitment at **read time**.

Two distinct policies can apply:
- The display screen may lag by a few seconds, provided it clearly notes that seat availability is rechecked on booking.
- The confirmation write must reject if someone else already confirmed the seat, regardless of what the screen previously showed.

Accepting display lag **does not mean** accepting double-booked tickets.

### Step 3: Specify Exceptions and State Transitions

If a buyer holds a seat for 5 minutes and abandons checkout, does the hold expire? If payment succeeds right as the hold expires, which outcome wins? If a user refunds a ticket, when does the seat go back on sale?

These questions precisely define the invariant. A sufficiently clear condition must cover **cancellations, refunds, expirations, retries, and failures**, not just the happy path of “successful purchase.”

### Step 4: Write a Minimal Counterexample

~~~text
T0: Seat A12 is unsold.
T1: Customer X reads a replica and sees A12 available.
T2: Customer Y reads a replica and also sees A12 available.
T3: Customer X submits confirmation.
T4: Customer Y submits confirmation.
T5: Both transactions receive "success" from the system.
~~~

At **T5**, the invariant is violated if both transactions create valid ownership. The counterexample proves **checking at read time** is insufficient; race conditions must be checked at the authoritative write step.

### Step 5: Attach Consequences and Tolerance Levels

A useful invariant needs a business owner who can answer: if violated, who is affected, how severe is the damage, can it be recovered, and within what time?

| Invariant | Consequence of Violation | Typical Tolerance Level |
| --- | --- | --- |
| One seat has only one valid ticket | Two guests show up, requiring refunds/compensation and harming trust | Zero tolerance for committed double-sales |
| Never charge twice for the same request | Financial loss, disputes, and reconciliation burden | Zero tolerance for unsubstantiated duplicate charges |
| Allocated stock never exceeds allowed budget | Stockouts, order cancellations, refunds | Depends on whether controlled overselling is permitted |
| Order status follows valid transitions | Wrong deliveries, wrong notifications, overwritten actions | Zero tolerance for illegal transitions at the source |
| Near-real-time total view count | Lagging reports and displays | Bounded staleness is usually acceptable |

“Tolerance level” must be decided by the business. Some stores **deliberately allow limited overselling** to account for expected incoming stock. In that case, the true invariant is not “stock never goes negative,” but “never exceed the approved oversell allocation budget.” Never turn a flexible business policy into a rigid technical rule on your own.

## 4. Identifying Consequences by Inconsistency Type

Similar technical anomalies can carry vastly different risks depending on the operation.

| Phenomenon | NoSQL Example | Business Consequence | Analysis Question |
| --- | --- | --- | --- |
| **Stale read** | Product page still shows “in stock” right after selling out | Buyer disappointment or cart changes; if checkout fails to recheck, overselling can occur | Does stale data only affect display, or is it trusted to authorize writes? |
| **Lost update** | Two threads both read `stock = 1` and both write `stock = 0` | Two orders may confirm even though only one item remained | Are the check and update atomic together? |
| **Write skew** | Two admins both see the other on duty and each turns off their own shift | Zero admins remain on duty despite each single action looking valid | Does the invariant span multiple records? |
| **Partial write** | Order payment collected, but order status not updated | Customer is charged without receiving confirmation | Are there transactions, intermediate states, and reconciliation? |
| **Duplicate processing** | Queue redelivers a refund request event | Refunding or posting ledger entries twice | Does the operation have an idempotency key and prior-result check? |
| **Out-of-order** | A “canceled” event arrives before an earlier “confirmed” event | Order gets pushed backward into the wrong status | Are versions, sequences, or transition guards enforced? |
| **Slow projection** | Search index lacks a newly created product | Product missing from search despite successful save | Are there latency targets and index-refresh mechanisms? |
| **Unconverged replica** | User reads in another region and misses a just-saved edit | Triggers repeat requests, misclicks, and loss of trust | Is read-your-writes or reading from the authoritative source needed? |

### Distinguishing Stale Reads from Lost Updates

A stale read is an **observation** issue: a client sees an outdated state. A lost update is a **write-outcome** issue: a committed change gets overwritten or dropped. A stale read can lead to a bad decision, yet it need not cause a lost update if writes use conditional checks.

### Distinguishing Single-Record vs. Multi-Record Invariants

Some rules can be enforced on **one atomic object**; for example, ensuring `availableUnits` never drops below 0 inside a single inventory record.

Other rules span **multiple objects**; for example, total active holds across a collection must not exceed venue capacity, or every debit entry must have a matching credit entry. Checking single records individually may fail to protect an aggregate rule.

**Points to verify for each NoSQL product:** what scope supports atomic updates, whether conditional writes, unique constraints, or multi-record/cross-partition transactions exist, or whether data reorganization or multi-step workflows are needed.

## 5. Severity Levels: Ask More Than “Is It Consistent?”

Describe every risk along five dimensions:

1. **Impact:** Causes UI discrepancies, monetary loss, breached commitments, data loss, or safety risks?
2. **Likelihood:** Requires a rare race between two operations, or happens routinely on a hot key?
3. **Blast radius:** One user, one enterprise tenant, one ticketing event, or the entire system?
4. **Detectability:** Can the system self-detect discrepancies, or only learn when customers complain?
5. **Recoverability:** Can it be auto-fixed, reversed, reconciled, or does it cause irreversible damage?

Discussion guidance matrix:

| Level | Indicators | Examples | Design Direction |
| --- | --- | --- | --- |
| **Critical** | Money, ownership, safety, legal commitments; hard to compensate | Double-charging, double-selling a confirmed seat | Enforce guards at commit point; audit logs, idempotency, reconciliation, and incident playbooks |
| **High** | Compensable, but high cost and poor experience | Confirming an order when real inventory is gone | Allocation caps, conditional writes, rapid detection, and business rollback |
| **Medium** | Temporary state skew causing retries or manual support | Order paid yet order page hasn’t updated | Clear intermediate states, safe retries, read-your-writes where needed |
| **Low** | Mostly affects display and converges on its own | Lagging like counts or recommendations | Eventual consistency with measured latency targets and monitoring |

This table is not a universal risk-scoring formula for every product. Product teams must define recovery windows and loss thresholds based on real business impact.

Example of a strong requirement specification:

~~~text
Rule INV-BOOKING-01
- Target: (showId, seatId).
- Invariant: at most 1 active CONFIRMED booking per pair.
- Commitment point: before ticket confirmation API returns success.
- Decision point: authoritative seat-state store.
- Related operations: hold, confirm, expire, cancel, refund.
- Concurrency: many simultaneous requests may compete for the same seat.
- Violation consequence: double-sold tickets, refunds, loss of trust.
- Tolerance: 0 duplicate confirmed bookings.
- Failure behavior: return success only after valid confirmation succeeds;
  ambiguous states stay PENDING for inspection/reconciliation.
- Monitoring signal: count(active confirmed booking per seat) > 1.
~~~

This format leads directly to technical choices and verification test cases, instead of vague statements like “data must always be consistent.”

## 6. Designing Invariant Protection in NoSQL

Only after locking down the conditions to uphold should you choose mechanisms. A helpful order of reasoning:

~~~text
Business invariant
       |
       v
Records / objects participating in the condition
       |
       v
Available atomic update boundaries
       |
       +--> Single atomic object?
       |       -> conditional update / CAS / version precondition
       |
       +--> Multiple objects, and engine supports suitable transactions?
       |       -> transaction + condition check at commit
       |
       +--> Across independent services / datastores?
               -> stateful workflow, idempotency,
                  compensation, reconciliation, and explicit bounded commitments
~~~

### 6.1. Move the Check into an Atomic Write

An unsafe pattern:

~~~text
available = read("sku-01").availableUnits

if available >= 1:
    write("sku-01").availableUnits = available - 1
    confirmOrder()
~~~

Two requests can both read **available = 1**, both pass the check, and both confirm orders. Inventory may end up at **0** while two items were sold.

A better conditional pattern:

~~~text
result = atomicConditionalUpdate(
    key = "inventory:sku-01",
    condition = (availableUnits >= 1),
    change = (availableUnits = availableUnits - 1)
)

if result == APPLIED:
    proceedWithReservation()
else:
    rejectAsOutOfStock()
~~~

This is **pseudocode**, not a universal API across all NoSQL engines. Select an engine offering **combined condition check and update in one atomic operation** with suitable read/write/durability guarantees. If the confirmed order is still created elsewhere, also handle the boundary between **reserving stock** and **confirming the order**.

A variant is **optimistic concurrency control** using a version field:

~~~text
Read: { id: "item-01", availableUnits: 3, version: 7 }

Conditional write:
  succeed only if current version = 7
  set availableUnits = 2
  set version = 8

If someone else wrote first:
  condition fails -> re-read, recompute, bounded retry
~~~

Version checks prevent blind overwrites from stale versions, yet by themselves do not protect invariants spanning **multiple records** updated independently.

### 6.2. Align Data Boundaries to the Invariant

When the core condition lives within a small cluster of data, you can sometimes model it to decide inside one atomic object/aggregate.

For instance, rather than querying and counting bookings across multiple documents before confirming a seat, maintain a single authoritative state record keyed by **(showId, seatId)** to grant ownership to exactly one holder at a time. Ticket tables, payment history, and admin dashboards can be related data updated downstream.

However:
- Embedding too much data into one document can create hot spots or hit size limits.
- Concentrating logic onto one key protects the condition but can cap throughput on that key.
- Never assume every NoSQL database supports atomic operations at the exact same boundary.

Design must balance **invariant scope**, **query patterns**, and **concurrent access load**.

### 6.3. Use Transactions When Invariants Span Multiple Objects

An appropriate transaction helps ensure multiple mutations accept or reject together under defined rules. Yet the word “transaction” is not enough: verify **isolation level**, document/partition scope, contention, timeouts, and retry handling.

Example rule: “every shift always has at least one active staff member”:

~~~text
Initially: A.active = true, B.active = true

Request X: wants to deactivate A; reads B is still active.
Request Y: wants to deactivate B; reads A is still active.

X deactivates A and Y deactivates B in two separate records.
Result: nobody is on shift.
~~~

This is **write skew**: each operation modifies a different record, yet together they break the aggregate invariant. Transactions with weaker isolation levels can still suffer this anomaly. If the invariant requires protection under concurrency, you need **serializable**-equivalent guarantees for that operation, or a shared coordination point / authoritative aggregate with suitable atomic updates.

### 6.4. When Business Workflows Span Multiple Services

Payments, inventory, and shipping rarely share a single atomic database transaction. Treat **in-progress / outcome unknown** states as first-class parts of the business model:

~~~text
ORDER_CREATED
     |
     v
INVENTORY_RESERVED
     |
     v
PAYMENT_PENDING
     |
     +--> PAYMENT_SUCCEEDED -> ORDER_CONFIRMED
     |
     +--> PAYMENT_FAILED    -> RELEASE_RESERVATION
     |
     +--> PAYMENT_UNKNOWN   -> RECONCILE -> proceed or compensate
~~~

This is only an **example workflow**, not implying this sequence is always optimal. Clearly define when an order counts as “confirmed,” when refunds occur, when stock holds release, and which actions may retry.

Common building blocks:

- **Idempotency key:** Repeated requests with the same intent return the previously processed outcome rather than creating extra side effects. Keys need defined scope, TTL, and handling for same-key/different-payload requests.
- **Outbox:** Persist business changes and outbound messages within the same supported write boundary, then publish asynchronously to eliminate “saved DB state but forgot to emit event.”
- **Inbox / deduplication:** Track processed message IDs to handle duplicate deliveries safely.
- **Sagas and compensating actions:** Stateful steps where each step knows how to undo or repair earlier work when a later step fails; compensation is not always a perfect inverse.
- **Reconciliation:** Compare state across the authoritative store, payment gateway, and operations systems to catch ambiguous or dropped tasks.

Never promise **end-to-end exactly-once** merely because a broker or database advertises strong delivery semantics. Whenever external systems and timeout retries exist, design so a business operation **never creates duplicate side effects** and ambiguous outcomes can be reconciled.

## 7. End-to-End Scenario: Selling One Seat Across Two Concurrent Requests

Suppose a ticketing system stores each seat of a screening under a logical key:

~~~text
key = "show:show-42:seat:A12"

{
  "showId": "show-42",
  "seatId": "A12",
  "state": "AVAILABLE",
  "holderId": null,
  "holdToken": null,
  "holdExpiresAt": null,
  "version": 11
}
~~~

### Invariants

**INV-01:** A seat in a given screening never has two active confirmed bookings.

**INV-02:** At any moment, a valid hold belongs to at most one holder; confirmation must prove the hold is still valid.

**INV-03:** A confirmation request with the same idempotency key never creates multiple bookings or multiple independent charges.

### Illustrative Processing Flow

~~~text
Customer X                 Authoritative State                 Customer Y
  |                                 |                               |
  |--- HOLD A12 ------------------->|<---------------- HOLD A12 ----|
  |                                 |                               |
  |                 Conditional update: AVAILABLE -> HELD           |
  |                                 |                               |
  |<-- HOLD_SUCCESS(token-X) -------|--------- HOLD_REJECTED ------>|
  |                                 |                               |
  |--- CONFIRM(token-X) ----------->|                               |
  |                                 |                               |
  |           Verify holdToken, expiry, and current state;          |
  |           transition HELD -> CONFIRMED via atomic update        |
  |                                 |                               |
  |<-- CONFIRMED -------------------|                               |
~~~

In this model, only one **conditional update** call can transition the seat from AVAILABLE to HELD at a time. The losing buyer receives an explicit rejection and can pick another seat.

**Additional details that must be defined for the invariants to truly hold:**

1. **Hold expiration:** The system relies on a trusted time policy; an expired hold is replaced only via conditional update. A generation token (**fencing token**) may be needed so a stalled old process cannot confirm after ownership passed to someone else.
2. **Confirmation and payment capture:** Seat state and the payment gateway do not automatically share one transaction. Intermediate states, refund compensation, and reconciliation are needed if payment succeeds after the seat can no longer be confirmed.
3. **Timeout retries:** The user does not know whether the operation succeeded. Resending with the same idempotency key must read or recover the prior result—never create a new booking.
4. **Seat map on UI:** May come from a cache or lagging replica. The **HOLD/CONFIRM** APIs must still validate against the authoritative source.
5. **Node failures / leader transitions:** Read and write guarantees must be backed by the product and configuration; an atomic conditional diagram alone does not guarantee consistency across network partitions or failovers.

If the flow merely checks “is A12 available” on a replica and then writes confirmation blindly, the invariant breaks easily. If conditional writes target the same authoritative boundary, the system can reject one of the two requests even if both previously saw the seat open.

## 8. When Is Eventual Consistency Acceptable?

**Eventual consistency** generally describes that replicas will converge once new updates cease and required operational conditions hold. It **does not specify a fixed lag bound**, nor does it ensure multi-object updates preserve invariants. Freshness targets, access rules, and recovery workflows are still required.

A practical design split:

| Data or Operation | Appropriate Guarantee to Consider | Rationale |
| --- | --- | --- |
| Final monetary transaction outcome | Authoritative checks, idempotency, strict reconciliation | Errors cause direct financial damage |
| Selling a seat without double-booking | Exclusive confirmation via conditional updates / suitable transactions | Cannot be fixed merely by refreshing UI |
| Available-seat browsing screen | Near-real-time projection acceptable; recheck on hold | Users can tolerate a seat selling out right before selection |
| “My Orders” page | Asynchronous sync acceptable, though read-your-writes helps right after checkout | Prevents buyers from retrying payment thinking checkout failed |
| View counts, recommendations, engagement counts | Eventual convergence acceptable with measured lag | Errors are minor display discrepancies easily corrected |
| Financial admin dashboards | Delayed aggregates acceptable if timestamped and backed by reconciliation | Reports must not be mistaken for real-time settlement ledgers |

Distinguish among observation expectations:

- **Read-your-writes:** After writing, the user sees their own changes within the committed scope.
- **Monotonic reads:** After observing a newer version, a user never regresses to an older version within the same guarantee scope.
- **Causal ordering:** Causally related changes are observed in proper causal order.
- **Strong / linearizable operations:** Each operation behaves as if taking effect atomically at a single point in time per the system contract.

These guarantees differ and depend on protocols, configuration, read/write regions, and transactions. **Stronger reads alone do not fix conditions requiring multi-record transactions**; conversely, a well-guarded authoritative write path can still allow downstream read projections to lag by a few seconds.

## 9. Connecting Invariants to Workload Characteristics

In the “Workload and Requirements” chapter, invariants do not stand in isolation: contention levels and access distribution directly shape the cost of enforcing invariants.

Suppose a store sells 20,000 tickets for one concert. Most requests target a tiny subset of seats. A conditional-write design may be business-correct yet face heavy contention on hot keys.

When profiling workload, capture:

| Workload Attribute | Question | Significance for Invariants |
| --- | --- | --- |
| **Read/write ratio** | How many views per booking? | Fast read projections can be separated from ownership-locking write paths |
| **Key concentration** | Do many requests compete for the same seat/SKU? | Reveals hot keys and cost of atomic conditional writes |
| **Peak concurrency** | How many contending writes happen when sales open? | Requires budgeting retries, load shedding, and graceful rejections |
| **Geographic distribution** | Are buyers or writers across multiple regions? | Latency and failover mechanics impact confirmation paths |
| **Latency targets** | How fast must the confirm API respond? | May need to return PENDING rather than “success” before certainty is reached |
| **Objects involved** | Does one transaction touch one record or multiple partitions? | Determines whether transactions or compensating workflows are needed |
| **Recovery tolerance** | Can reconciliation take 30 seconds or must certainty be immediate? | Distinguishes synchronous enforcement from asynchronous repair |

### Example: Picking the Wrong Check Point for Latency

~~~text
Design A:
  Read stock from cache -> see 1 -> immediately report "order succeeded"
  Only afterward attempt to deduct stock in the database.

Design B:
  Read stock from cache -> display indicative availability.
  When the user places an order:
    check and reserve stock via conditional write at the authoritative source
    -> report "reserved" only if the operation succeeds.
  Payment and final confirmation follow a stateful workflow.
~~~

Design A responds quickly, yet promises “purchase succeeded” before protecting the invariant. Design B draws clearer business boundaries: the UI can stay fast and slightly stale, while inventory reservation must pass an adequately strong authoritative operation.

If the authoritative datastore is temporarily unable to confirm, the system needs a policy: **reject**, **allow backorder/waitlist**, or **accept bounded risk**. Each option is a business decision—never silently pretend it “succeeded.”

## 10. Common Mechanisms and What They Do Not Solve Automatically

| Mechanism | What It Helps With | What You Must Not Assume |
| --- | --- | --- |
| **Conditional write / compare-and-set** | Protects conditions within one supported atomic update boundary | Does not automatically protect conditions on other records |
| **Unique constraint / unique key** | Prevents duplicate identifiers within the supported constraint scope | Does not automatically guarantee an entire cross-service flow finishes |
| **Transactions with proper isolation** | Coordinates multiple reads/writes per the DBMS contract | Does not inherently cover external payment gateways or message queues |
| **Replication** | Increases fault tolerance and sometimes read capacity | Does not replace backups or automatically guarantee latest reads |
| **Quorum / read-write concern** | Tunes durability and read consistency per product | Not a silver bullet for every invariant; still depends on conflicts, failovers, and semantics |
| **Idempotency** | Prevents duplicate side effects from retries | Does not resolve contention between two distinct business requests |
| **Saga / compensation** | Manages multi-step progress and failure cleanup | Does not turn multiple services into one atomic transaction |
| **Eventual consistency** | Enables async propagation/projections and optimizes certain read paths | Does not say how long skew lasts unless an SLO is defined |
| **Reconciliation** | Detects and repairs drifted state after the fact | Does not erase financial cost or harm incurred before repair |

One technique often must pair with another. For example, **an idempotency key** stops two retries of the same payment request, yet **two requests with different keys** can still race for the same seat; that still requires an ownership condition at commit time.

## 11. Documenting Consistency Requirements and Consequences

Before deploying NoSQL, use a concise requirement sheet for each critical invariant:

~~~text
ID:
Invariant name:
Business owner:
Target entity and key scope:
Allowed expression / states:
Operations that can mutate state:
When the invariant must hold:
Authoritative datastore:
How many objects / partitions involved:
Possible concurrent writes or retries:
Which parts may read stale? Max staleness:
When state cannot be confirmed: FAIL / PENDING / QUOTA?
Consequence of violation:
Detection mechanism:
Remediation / reconciliation method:
Alert thresholds and responder:
Verification signals at deployment:
~~~

Sample sheet for an inventory system:

~~~text
ID: INV-STOCK-01
Name: Never allocate beyond SKU stock budget

Scope:
  (warehouseId, sku), over physical stock genuinely available for allocation.

Invariant:
  confirmedAllocatedQty <= allowedAllocationBudget
  at every allocation confirmation.
  If business permits overselling, budget must include the approved limit.

Actions:
  reserve, confirm, cancel, release, stock adjustment, stock reconciliation.

Workload:
  High concurrency on flash-sale SKUs;
  warehouse stock updates may arrive late or duplicated.

Decision point:
  An authoritative mechanism applying conditional updates
  or suitable transactions over the same allocation scope.

Permitted stale reads:
  Product listings may lag within product-defined bounds.
  Allocation decisions never rely solely on listings.

Consequences:
  Committed stockouts, forced cancellations/refunds,
  higher support tickets and operational cost.

Failures and recovery:
  When reservation fails, never report "allocated."
  Stock adjustment events are deduplicated and version/sequence-checked;
  reconcile allocated quantities against warehouse receipts.
~~~

Never assume a **stock** field has a single meaning. Distinguish physical warehouse stock, sellable stock, reserved stock, shipped stock, in-transit transfers, returns, and oversell limits; if these definitions stay vague, a technically “consistent” system can still make wrong business decisions.

### Four Questions to Ask the Product Team

- “If two customers act in the same millisecond, **who wins**, and what outcome is shown to the loser?”
- “When a write succeeded in one place while another hasn’t seen it yet, **what may the user do next**?”
- “If the API times out after the server finished processing, **should a retry count as the same request or a new one**?”
- “When the outcome is uncertain, should the system **wait to verify, reject, or temporarily accept bounded risk**?”

These are business questions before they are database API questions.

## 12. Practice Scenarios

### Scenario A: Post Like Counts

User A likes a post; a replica in another region still shows 99 instead of 100 for a few seconds.

- **Critical invariant:** One account must not be counted twice for liking the same post per product rules.
- **Data tolerable of lag:** Displayed total like count.
- **Consequences:** Slightly delayed display counts are usually milder than double-counting, though tolerance depends on the product.
- **Design direction:** Enforce uniqueness on **(userId, postId)** at the action-handling source; aggregate counts can be an asynchronous projection.

### Scenario B: Wallet-to-Wallet Transfer

Wallet A transfers 100,000 VND to Wallet B. The system debited A, then hit a network error before crediting B.

- **Invariant to clarify:** Total financial obligations must balance accurately; each transaction has one canonical outcome, never double-posted by retries.
- **Consequences:** Imbalance between sender, receiver, and ledger; monetary loss and painful reconciliation.
- **Design direction:** An authoritative ledger using double-entry accounting and atomic writes across the accounting boundary; stateful transitions and reconciliation when external services cannot share one transaction. Never fire two independent wallet updates and call it done.

### Scenario C: Flash Sale with 1 Unit Left

Two users both read stock = 1 and hit buy at the same time.

- **Invariant:** Confirmed allocated quantity must never exceed the policy-defined stock budget.
- **Consequences:** At least one buyer must wait or be canceled if no replenishment exists.
- **Design direction:** Lock allocation via conditional writes; cart status is purely provisional until stock is reserved. Timeouts, queues, and hold-release mechanics can also be defined.

### Scenario D: Canceled Order Receives Late “Packed” Event

A late-arriving event tries to move an order from CANCELLED back to PACKED.

- **Invariant:** Order status may advance only along valid state transitions, with explicit rules for late events.
- **Consequences:** Shipping an order that should stay canceled, triggering wrong charges or refunds.
- **Design direction:** Check version/sequence or state preconditions on source updates; handle duplicate or out-of-order events under explicit rules rather than blind overwrites.

### Scenario E: Admin Portal Demands “Real-Time” Reports

A dashboard computes revenue from an event stream, lagging tens of seconds behind the ledger.

- **Invariant:** Official accounting totals must match the ledger source and revenue-recognition rules.
- **Data tolerable of lag:** The dashboard, provided its freshness timestamp is shown and it is not used for instant financial settlement.
- **Consequences:** Operators may make wrong decisions assuming the chart reflects all transactions.
- **Design direction:** Distinguish estimated reporting from settlement figures; monitor event lag, dropped events, and source reconciliation.

## 13. Applied Exercise Before Choosing NoSQL

A booking platform has the following requirements:

~~~text
R1. A doctor cannot accept two confirmed appointments with overlapping times.
R2. Available time-slot listings on the search page may update with slight delay.
R3. If a patient taps Book twice due to packet loss, do not create two appointments.
R4. When an appointment is canceled, a cancellation email is sent within 2 minutes.
R5. Average 500 views per booking;
    during peak hours many patients compete for the same prime slots.
~~~

Try filling out an invariant sheet by asking: which data must be checked at confirmation, which keys detect conflicts, which parts can be served from cache, do any transactions span more than one object, and if the email is delayed does that mean the appointment was double-booked?

**Analysis Hints:**

| Requirement | Invariant or Commitment? | Key Points to Address |
| --- | --- | --- |
| **R1** | Safety invariant over a doctor’s confirmed time intervals | Guard against races and check **interval overlap**, not just exact start-timestamp collisions |
| **R2** | Read freshness requirement | Slot listings can be cached, yet confirmation must validate at the authoritative source |
| **R3** | Idempotency for a single booking intent | Use a stable request ID and return the prior outcome on retries |
| **R4** | Background task completion SLO | Outbox/queue, retries, lag monitoring; slow email does not alter appointment ownership |
| **R5** | Workload and contention profile | Optimize read paths separately; measure hot keys, contention failures, and confirm latency |

**Note on R1:** If appointments vary in duration, a “unique on doctor + start time” constraint is insufficient. Two 30-minute appointments starting at 09:00 and 09:15 still overlap. The invariant must be expressed over **time intervals** and enforced by a data model/transaction strong enough for overlap checks.

## 14. Operational Observability Signals

Invariants become practical when the system can detect violations or early warning signs. Metrics to consider:

- **Duplicate ownership confirmations:** E.g., two active bookings for the same seat and screening.
- **Conditional-write contention failure rate:** Abnormal spikes may indicate traffic piling onto one key; invalid-condition rejections can also be normal during flash sales.
- **Transactions in ambiguous states:** Orders awaiting payment verification, expired holds not yet released, incomplete saga steps.
- **Tasks requiring reconciliation or compensation:** Indicates disruption severity and business recovery cost.
- **Projection and replica lag:** Measures when source changed versus when it became visible elsewhere, where measurable.
- **Duplicate or out-of-order events:** Rates deduplicated, rejected due to stale versions, or reprocessed.
- **Drift against authoritative source:** E.g., aggregated metrics vs. ledger, allocated stock vs. confirmed warehouse records.

Operational metrics must tie back to policy. For example, high **rejected conditional writes** are not necessarily an outage—they may prove the invariant guard is doing its job. Conversely, rising contention can degrade latency or UX and require reshaping load distribution.

## 15. Self-Check

**Q1.** An e-commerce site shows “in stock” from a 3-second-stale cache, yet when the shopper clicks buy, the system checks and reserves stock successfully at the authoritative source before confirming. Was the inventory invariant definitely violated?

**A:** No. That can be acceptable **display staleness**. The allocation invariant depends on the authoritative reservation and confirmation steps. Evaluate against screen SLOs and buyer commitments.

**Q2.** If two different operations each carry an idempotency key, does that prevent selling the same seat twice?

**A:** Not enough. Idempotency protects against **repeating the same intent** per key scope; preventing two different buyers from claiming the same seat still requires a concurrency constraint at ownership grant time.

**Q3.** A cluster has three replicas. Can you automatically conclude that after a successful write, reading from any replica returns the newest data?

**A:** No. Examine the replication model, write acknowledgment level, replica read selection, failover mechanics, and actual consistency contract.

**Q4.** If every individual update operation is atomic, is the multi-record invariant “at least one staff member is always on shift” automatically protected?

**A:** Not necessarily. Two separate operations can cause **write skew** when each person clocks out based on a snapshot that does not reflect the other’s update. An appropriate synchronization/transaction boundary covering the full condition is required.

**Q5.** Like counts are allowed a 10-second update lag. Does that mean a user may tap Like once and be counted ten times?

**A:** No. **Freshness of the aggregated count** and **uniqueness of a user’s like** are two separate requirements that may require two different enforcement mechanisms.

---

When specifying a NoSQL requirement, always write it in three connected parts: **which state must never be wrong**, **what happens if it goes wrong**, and **at which boundary the system protects or recovers that state**. Only from those answers should you decide where atomic operations or transactions are mandatory, where asynchronous updates fit, and whether performance must be tuned on the read path or write path.
