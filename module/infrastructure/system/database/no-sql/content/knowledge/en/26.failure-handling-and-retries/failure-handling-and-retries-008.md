# Retrying on Transaction Conflicts and Determining the Re-Read Scope

In distributed **NoSQL databases**, two valid requests can concurrently modify related data. The database may detect a conflict, abort a transaction, report a version mismatch, or reject a conditional write. At that point, applications are often advised to **retry**. However, retrying does not mean simply repeating the write statement: if the result was computed from stale data, the next write might succeed technically while being **wrong for the business**.

Imagine a checkout flow: the application reads inventory, product price, customer status, and coupon limits, then computes the total amount. Another transaction purchases stock or changes the price before checkout commits. If the first transaction aborts, re-reading only inventory while keeping the price, coupon, and purchase eligibility from the old snapshot can create an invalid order.

This lesson belongs to the **Distributed Failures and Retries** chapter. We will clarify:

- Types of conflicts and how they differ from timeouts, network failures, or unknown commit outcomes.
- Three retry scopes: conditional operations, whole transactions, and commits.
- **Read sets**, **write sets**, and **decision dependency sets**.
- How to determine which documents, queries/predicates, and invariants must be re-read.
- Cases of write skew, phantoms, unique constraints, and access permissions.
- MongoDB, DynamoDB, Cassandra, and Redis examples alongside a Java backend workflow.
- Idempotency, outboxes, backoff/jitter, retry budgets, telemetry, and concurrency testing.

**Principle:** When a transaction aborts and must run again, **re-read and recompute every mutable fact that could change the write decision in the new attempt**. You do not have to re-read the entire database; you must re-read **the exact business dependency set** within a sufficiently strong consistency scope.

## 1. What is a transaction conflict?

Product quantity example:

~~~text
Initially: available = 1, version = 7
T1: reads available=1, version=7
T2: reads available=1, version=7
T2: writes version=8, available=0, commits
T1: tries to write based on version=7
T1: conflict / conditional check failed
~~~

A proper optimistic concurrency mechanism prevents `T1` from overwriting the new state. That is desirable behavior, not a bug.

However, if `T1` merely bumps `expectedVersion` from 7 to 8 while keeping its previously computed result, it could **bypass the `available >= 1` condition**. Retrying must preserve invariants even when data changes between attempts.

## 2. Distinguishing common errors

| Phenomenon | Example | What can be done? |
|---|---|---|
| Optimistic locking conflict | Version no longer matches | Re-read state and decide |
| Write conflict / transaction abort | Two transactions write contending data | Retry whole transaction if retryable |
| Serialization failure | Engine cannot preserve selected isolation history | Re-run transaction from a fresh snapshot |
| Deadlock victim | One transaction aborted to break deadlock | Retry transaction within budget |
| Conditional check failed | Out of stock, status no longer permits | Often a business rejection |
| Duplicate key | Key was already created | Check idempotency or return business error |
| Throttling | Temporary quota/capacity limit | Backoff, jitter, shed load |
| Network timeout before outcome | Response lost | Look up outcome or use idempotency |
| Unknown commit result | Commit may already have occurred | Retry commit/reconcile per driver; never replay blindly |
| Validation / authorization error | Bad schema or missing permission | Do not retry verbatim |
| Read too stale | Replica has not reached required watermark | Wait/route/error per consistency contract |

**Never use one `catch (Exception e) { retry(); }` branch for everything.** Some errors signal recomputation, some require returning a business rejection, and some demand verifying commit status first.

## 3. Retries have distinct scopes

| Retry level | What repeats? | Required contract |
|---|---|---|
| Operation retry | A single request/command | Idempotent or conditional semantics |
| CAS retry | Read new version and retry compare-and-swap | Verify invariant on current state |
| Transaction retry | New begin, read–validate–write–commit | Confirmed abort error; read dependencies inside new attempt |
| Commit retry | Retry committing the same attempt | Driver-supported behavior for unknown outcomes |
| Workflow retry | One step in a multi-service flow | Durable state, idempotency, and reconciliation |
| Message retry | Consumer receives event again | Deduplication, ordering, and side-effect safety |

**Retrying commit is not the same as retrying the transaction body.** If commit succeeded and the ACK was lost, re-running the body can create duplicate orders, payments, or events.

## 4. Diagramming a conflict

~~~mermaid
sequenceDiagram
    participant T1 as Transaction A
    participant DB as NoSQL
    participant T2 as Transaction B
    T1->>DB: Read item v10
    T2->>DB: Read item v10
    T2->>DB: Conditional write v10→v11
    DB-->>T2: Commit
    T1->>DB: Write based on v10
    DB-->>T1: Conflict / abort
    Note over T1,DB: T1 needs a new attempt and fresh state
~~~

A conflict notice may name only **the technical collision point**. It does not necessarily list every fact that influenced the business decision inside `T1`.

## 5. Read set, write set, and decision dependencies

Three key concepts:

- **Read set `R`:** data, versions, or result sets observed by the transaction.
- **Write set `W`:** state the transaction will mutate.
- **Decision dependencies `D`:** all facts used to decide *whether to act*, *how much*, *under what conditions*, and *for whom*.

Checkout example:

~~~text
R:
  Inventory(sku-A)
  Price(sku-A)
  Coupon(X)
  Customer(C9)
  CouponUsages where coupon=X and customer=C9

W:
  Inventory(sku-A)
  CouponUsage(X,C9)
  Order(O101)
  OutboxEvent(E101)

D:
  available >= quantity
  current effective price
  coupon eligible, not expired, quota available
  customer active and tenant authorized
  operationId not processed
~~~

**`D` does not equal `W`.** Price or Customer may not be written at all, yet can determine whether the entire transaction is allowed to commit.

## 6. Rules for choosing what data to re-read

When starting a new attempt:

1. Identify the **authoritative source** for each dependency.
2. Re-read all relevant mutable states.
3. Re-read existence/non-existence **predicates** if decisions rely on them.
4. Recompute derived values.
5. Re-verify current business rules and authorization if required.
6. Use conditional writes, transactions, or appropriate isolation to protect invariants **at commit time**.
7. Stop if conditions no longer hold; never force an invalid old transaction through.

You do not need to load every record in a tenant, nor may you re-read only the single document named in the exception.

## 7. Snapshots are consistent yet can become stale

A transaction may read from a snapshot:

~~~text
Attempt 1 snapshot S10:
  Inventory v10
  Price v5
  Coupon v2

Another transaction:
  updates Price to v6
  updates Inventory to v11
  commits

Attempt 1:
  write conflict -> abort
~~~

The retry must use a **new attempt/snapshot** for relevant data, rather than unconditionally keeping prices or coupons from `S10`.

Note: "reading fresh" is insufficient if facts come from **different replicas or caches with different consistency**. You need a consistency scope proving both writes and conditions hold together.

## 8. Re-reading only the conflicting document can be wrong

Suppose attempt 1 reads:

~~~text
stock=5
price=100000
coupon.discount=10%
total=90000
~~~

Then another transaction reduces stock and raises price to 120000. Attempt 1 aborts on a stock conflict.

Wrong retry:

~~~text
Read new stock=4
Keep old price=100000
Keep old total=90000
Write Order
~~~

A proper retry must re-read price if checkout uses the current effective price, or hold a **valid price quote** protected by contract. If coupon quota, tax, or customer eligibility can change, those dependencies must be re-checked too.

**The re-read scope is dictated by business invariants, not by the error message.**

## 9. When a single document is enough

If both precondition and mutation live inside one document:

~~~text
Goal: decrement stock by one unit
Condition: available >= 1
No side conditions on other documents
~~~

A MongoDB single-document conditional update:

~~~javascript
const result = db.inventory.updateOne(
  {
    _id: "tenant-1#sku-A",
    available: { $gte: 1 }
  },
  {
    $inc: { available: -1 }
  }
);
~~~

The condition is evaluated **at write time**, eliminating the race between `GET` and `UPDATE`. If nothing matches, treat it as out-of-stock or missing resource—do not retry endlessly.

## 10. CAS with versions

Document:

~~~javascript
{
  _id: "wallet-A",
  balance: 10,
  version: NumberLong("7")
}
~~~

After reading version 7, the app wants to deduct 2:

~~~javascript
db.wallets.updateOne(
  {
    _id: "wallet-A",
    version: NumberLong("7"),
    balance: { $gte: 2 }
  },
  {
    $inc: { balance: -2, version: 1 }
  }
);
~~~

If zero documents match, either the version changed, balance was insufficient, or the ID does not exist. A proper retry **reads the fresh state**, then distinguishes a business rejection from a CAS conflict.

Wrong:

~~~text
CAS v7 fails
Blindly change expectedVersion=8
Keep balance computed from v7
Retry write
~~~

Right:

~~~text
CAS v7 fails
Read current balance/version
Re-evaluate amount and conditions
Retry CAS with new version or return insufficient funds
~~~

## 11. Transaction retry or CAS?

| Business pattern | Approach |
|---|---|
| Decrement stock in one document | Single-document conditional update |
| Change field if version matches | Optimistic CAS |
| Create Order + reserve multiple items | Transaction or workflow depending on engine |
| Unique username | Unique constraint / conditional insert |
| Transfer between two wallets | Atomic multi-item transaction or ledger workflow |
| Limit depending on a query result set | Serializable constraint or coordinated owner/counter |
| Side effects outside the database | Outbox, idempotency, reconciliation |

**Do not wrap a single-document conditional update in a multi-step transaction.** Wide transactions raise contention, yet trying to "simplify" multi-entity invariants into independent writes can break correctness.

## 12. Transaction retry flowchart

~~~mermaid
flowchart TD
    In["Request and stable operationId"] --> Begin["Open new transaction"]
    Begin --> Read["Re-read decision dependencies"]
    Read --> Valid{"Business conditions valid?"}
    Valid -->|"No"| Reject["Return business rejection"]
    Valid -->|"Yes"| Write["Execute write-set"]
    Write --> Commit["Commit"]
    Commit --> Outcome{"Outcome"}
    Outcome -->|"Committed"| Success["Success"]
    Outcome -->|"Retryable abort"| Budget{"Retry budget left?"}
    Budget -->|"Yes"| Delay["Backoff with jitter"]
    Delay --> Begin
    Budget -->|"No"| Busy["Report contention / unavailable"]
    Outcome -->|"Unknown commit"| Resolve["Retry commit or reconcile"]
    Resolve --> Outcome
~~~

The **unknown commit** branch must never jump straight back to `Begin` before resolving the outcome.

## 13. What data should be preserved across attempts?

| Data | Preserve? | Why |
|---|---|---|
| Client request ID | Yes | Same intent |
| Idempotency key | Yes | Blocks duplicate side effects |
| Customer-requested quantity | Yes | Customer's input |
| Intended stable Order ID | Possibly | Helps deduplicate if pre-assigned |
| Price read on attempt 1 | Usually no | May have changed |
| Stock read on attempt 1 | No | May have been bought |
| Coupon quota read on attempt 1 | No | May be exhausted |
| Old expected version | No | CAS must use current version |
| Pure business rules | Yes | Reusable logic |
| Mutable policy values | Re-check | May change |
| External payment outcome | Never replay blindly | May already have executed |
| Query shape | Yes | Query logic unchanged |
| Result-set IDs from last run | Not by default | Phantoms may appear |

Separate **immutable intent inputs** from **mutable source state**.

## 14. Read sets by ID vs. by predicate

You can read:

~~~text
By ID:
  Product(P1)
  Inventory(P1)
  Customer(C9)

By predicate:
  Bookings where room=R and overlaps interval I
  CouponUsages where customer=C9 and coupon=X
  Doctors where onCall=true in region=R
~~~

On retry, a predicate must re-run if the decision depends on the matching set. Re-reading only the IDs returned on attempt 1 is insufficient because **new documents** may now match the predicate, or old ones may have vanished.

## 15. Phantoms: "no matching record" is also data

Rule:

> No two overlapping bookings may exist for the same room.

Attempt 1:

~~~text
Query overlapping bookings -> empty
Attempt aborts
Another request creates a new booking
~~~

Wrong retry: keep the "empty" conclusion from attempt 1 and insert.

Right retry: re-check the predicate or use a data structure with an **atomic owner/constraint** controlling booking rights. Crucially, merely re-querying a predicate under snapshot isolation **does not automatically prevent phantoms** unless the isolation level or engine guards predicates or generates write conflicts.

## 16. Write skew when write sets touch different documents

Rule: a hospital must always keep at least one doctor on call.

~~~text
A.onCall=true
B.onCall=true

T1: reads A,B -> decides A.offCall
T2: reads A,B -> decides B.offCall
T1: writes A=false
T2: writes B=false
~~~

Because `T1` and `T2` modify two different documents, under certain snapshot isolation models both can commit, leaving `count=0`.

Key points:

- Retrying on conflicts only helps if conflicts are actually detected.
- Absence of write-write conflicts does not mean the invariant is safe.
- You need serializable isolation or a **shared owner/counter/constraint** so transactions contend on a single protective point.

Re-reading is a necessary condition for retries, **not a substitute for isolation guarantees**.

## 17. Using an owner document to create meaningful conflicts

A policy document example:

~~~javascript
{
  _id: "hospital-1#2026-11-14#on-call",
  onCallCount: 2,
  version: 17
}
~~~

To take a doctor off call, verify `onCallCount >= 2` before decrementing. If doctor status lives in another document, decrementing the counter and updating doctor status must share a proper transaction/workflow or aggregate document, depending on the engine.

When both transactions contend on the same policy document via conditional updates, the system detects the conflict instead of silently allowing write skew.

However, a single owner document can become a **hot document** under high concurrency. Balance correctness, contention, and aggregate boundaries.

## 18. Unique usernames: retries do not replace constraints

Two requests both check whether username `NOVA` exists:

~~~text
T1: query user where username=NOVA -> none
T2: query user where username=NOVA -> none
T1: insert NOVA
T2: insert NOVA
~~~

True uniqueness requires a unique index or conditional insert on an appropriate source.

MongoDB example:

~~~javascript
db.usernames.createIndex(
  { tenantId: 1, normalizedUsername: 1 },
  { unique: true }
);
~~~

On sharded collections, check unique-index restrictions regarding shard keys and MongoDB versions. Never assume any arbitrary index enforces cluster-wide uniqueness.

On insert conflict:

- If sharing the same idempotency key, return the stored outcome.
- If the username belongs to someone else, return a business error.
- Never infinitely retry inserting the same username as if it were a transient glitch.

## 19. Access-control facts are also dependencies

An order-approval transaction may depend on:

~~~text
Order.status=PENDING
Order.version=7
Actor.role=APPROVER
Policy.maxAmount=1000000
Order.tenantId=T
~~~

When retrying after a conflict, meanwhile:

- The order may have been cancelled.
- The role may have been revoked.
- Approval limits may have changed.
- The tenant may have been suspended.
- The user may have logged out or the token expired.

When business rules require current permissions, re-verify at an authoritative/consistent source. **Never use a stale role cache to grant recently revoked authority** merely because a read before the transaction succeeded.

Some contracts freeze policy snapshots at a specific milestone; design effective times and audit evidence explicitly rather than assuming permissions are immutable.

## 20. Read-only dependencies can be critical

A money transfer has a write set:

~~~text
Debit Wallet A
Credit Wallet B
Record Transfer
~~~

Yet its decision dependencies may include:

~~~text
Wallet A balance
Wallet B status
Account A blocked flag
Daily transfer limit
Fee policy
Currency quote
Anti-fraud decision
~~~

If a transaction conflicts on Wallet A, re-reading only Wallet A is unsafe if fees, policies, or recipient status govern transfer validity.

For data owned by external services, define the **atomicity boundary**: a NoSQL transaction does not span an anti-fraud API or external FX quote. You may need quote versions/TTLs, authorization tokens, reservations, or sagas.

## 21. Derived values must be recomputed

Example:

~~~text
subtotal = sum(currentUnitPrice * requestedQuantity)
discount = applyEligibleCoupon(currentCoupon)
tax = applyTaxPolicy(currentPolicy)
total = subtotal - discount + tax
~~~

On retry, if any dependency can change, discard or re-verify the old `total`.

A clean design separates a **pure decision function** from I/O:

~~~java
Decision calculate(
    CheckoutRequest request,
    PriceState prices,
    InventoryState inventory,
    CouponState coupon,
    CustomerState customer
) {
    // Never call email, payment, or queues.
    // Evaluate business rules and return a decision.
    return decision;
}
~~~

Each new attempt fetches fresh state and calls the exact same decision function. This simplifies concurrency testing and prevents repeated side effects.

## 22. When can data from a prior attempt be kept?

If a fact is genuinely **domain-immutable** or backed by a valid protected quote, it can carry across retries.

Example:

~~~text
PriceQuote:
  quoteId=Q100
  productId=P9
  amount=100000
  expiresAt=2026-11-14T10:05:00Z
  version=3
~~~

You can reuse the quote if the business contract honors quoted prices within the window, the quote was not invalidated, and the transaction verifies it has not expired.

This differs from "the price cache hasn't refreshed yet." **Contractually immutable data and accidentally unrefreshed data are two different concepts.**

## 23. Time-expiring data

Conditions that can flip across retries:

- Coupon expiry.
- Reservation TTL.
- Checkout deadlines.
- Exchange quote expiration.
- Daily quota resets.
- Token revocation.
- Shipping cutoff times.

An attempt valid at 09:59:59 may have to be rejected on retry at 10:00:02.

Distinguish:

- **Request time:** when the user submitted.
- **Transaction/commit time:** when the system accepted the change.
- **Effective time:** the business timestamp governing policy.

If the business applies "prices/coupons valid at commit time," retries must evaluate fresh conditions. If it honors a five-minute quote, verify **the quote is still alive** rather than endlessly extending it.

## 24. Consistent snapshots vs. reading from caches

A retry might read Stock from the source while reading Price from Redis:

~~~text
Stock source version=11
Price cache version=5
Price source version=6
~~~

Even though the app "re-read both," the facts are inconsistent.

Questions to answer:

1. Which store is the source of truth?
2. What freshness guarantee does the cache offer?
3. Does the transaction span both sources?
4. Does any snapshot or causal token apply?
5. Does the conditional write at commit verify Price/Quote versions?
6. If the source is unavailable, is stale data permitted by the API?

**Reading again on retry is not automatically a strong read**, let alone a consistent snapshot across multiple datastores.

## 25. When conflicts involve partition ownership

A sharded system can change partition owner/leader between attempts.

~~~text
Attempt 1:
  Owner epoch 15, read item v10
  Conflict/step-down

Attempt 2:
  Owner epoch 16
  Needs refreshed routing and authoritative state
~~~

Do not reuse an old session, transaction ID, or connection when the driver requires starting a fresh attempt. Fencing epochs, tokens, leases, and consistency scopes may differ.

On `NotLeader`/`PrimarySteppedDown`, **driver discovery** should refresh topology. Still, picking the new leader does not validate derived values computed from the old leader.

## 26. Predicate queries can change result sets

Example: a customer may use at most one coupon per campaign:

~~~text
Attempt 1:
  SELECT usages WHERE campaign=C and customer=U
  result empty

Attempt 1 aborts

Another attempt:
  INSERT usage(C,U)

Attempt 2:
  Must re-check whether usage now exists
~~~

The stronger solution is usually a **unique compound key** `campaign#customer` with conditional insert, rather than querying for absence and hoping nobody inserts in between.

General principle: **push invariants into the write primitive whenever possible**, rather than relying on transaction retries to fix every race.

## 27. Read sets and dependency closures

A design template:

~~~text
Decision: ApproveOrder(O)

Dependencies:
  O.status
  O.version
  Customer(O.customerId).active
  Approver.role
  ApprovalPolicy.maxAmount
  O.total
  CurrencyQuote.version (if relevant)
  IdempotencyRecord(requestId)
~~~

This set is the **decision closure**: every mutable fact on which the operation's outcome depends.

On retry:

- Re-read or re-validate every dependency that can change.
- Do not drag in unrelated records.
- If a dependency is expressed as a predicate, re-run the predicate.
- If a dependency lives outside the transaction, define an explicit contract.
- If data is immutable, you may keep the same content/version per contract.

This avoids both extremes: **re-reading only the conflicting document** and **scanning the entire tenant**.

## 28. Java: transaction-callback retry pattern

At the Java layer, you can write a framework-independent pseudocode abstraction:

~~~java
CheckoutOutcome executeCheckout(CheckoutRequest request) {
    String operationId = request.operationId(); // stable across attempts

    for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
        if (deadlineExceeded()) {
            return CheckoutOutcome.temporarilyUnavailable();
        }

        try {
            return transactionManager.inNewTransaction(tx -> {
                // All reads belong to the same attempt/consistency scope.
                InventoryState stock = inventoryRepo.read(tx, request.sku());
                PriceState price = priceRepo.read(tx, request.sku());
                CouponState coupon = couponRepo.read(tx, request.coupon());
                CustomerState customer = customerRepo.read(tx, request.customerId());
                OperationState op = idempotencyRepo.read(tx, operationId);

                if (op.isCompleted()) {
                    return op.existingOutcome();
                }

                Decision decision = checkoutPolicy.evaluate(
                    request, stock, price, coupon, customer
                );

                if (decision.isRejected()) {
                    return CheckoutOutcome.rejected(decision.reason());
                }

                inventoryRepo.reserveConditionally(tx, stock, request.quantity());
                couponRepo.consumeConditionally(tx, coupon, request.customerId());
                orderRepo.insert(tx, operationId, decision);
                idempotencyRepo.complete(tx, operationId, decision);
                outboxRepo.append(tx, operationId, "OrderPlaced", decision);

                return CheckoutOutcome.accepted(decision);
            });
        } catch (RetryableTransactionAborted ex) {
            if (!hasRetryBudget(attempt)) {
                return CheckoutOutcome.temporarilyUnavailable();
            }
            sleepWithJitter(attempt);
        }
    }

    return CheckoutOutcome.temporarilyUnavailable();
}
~~~

**This is Java pseudocode**: `transactionManager`, repositories, exceptions, and result types are illustrative abstractions, not a directly compilable SDK.

Key points:

- `inNewTransaction` must start a fresh attempt with proper commit scope.
- All state dependencies are read inside the fresh callback.
- Business rejections are separated from retryable aborts.
- Idempotency records and outbox entries live inside the transaction when supported.
- Never make payment/email/network calls inside a callback that may execute multiple times.
- Unknown commit outcomes need a separate handling branch—never treat them as aborted.
- `Thread.sleep` is unsuitable when blocking an event loop or past request deadlines; use environment-appropriate scheduling and cancellation.

## 29. Never swallow errors to commit an already-aborted transaction

Anti-pattern:

~~~java
try {
    tx.updateInventory(...);
} catch (WriteConflictException ex) {
    // Try re-running one UPDATE inside the same old tx.
    tx.updateInventory(...);
}
tx.commit();
~~~

In many engines, the transaction is already marked aborted or its snapshot is invalid. Retrying one statement **inside the same transaction** cannot fix stale snapshots or abort rules.

When the driver indicates a full transaction retry is needed, **abort the old attempt and open a new one**. Already-committed or unknown-outcome transactions need different handling.

## 30. Retry scope and transaction scope must align

A common mistake:

~~~text
Outer:
  read Product Price
  read Coupon

Inner retry:
  begin transaction
  read Inventory
  write Order
  commit
~~~

Only the **inner** block retries. If outer reads govern amounts or permissions, the retry scope is too narrow.

Redesign:

~~~text
Outer:
  operationId, request payload, deadline

Each transaction attempt:
  read mutable Product Price
  read Coupon
  read Inventory
  read Customer status
  evaluate
  conditional write
  commit
~~~

When reviewing code, inspect where **mutable reads** sit relative to the retry loop, not just the `catch` block.

## 31. MongoDB: transaction conflicts and retries

MongoDB supports multi-document transactions on supported deployments. Under conditions such as write conflicts, transactions can abort and the driver/application must start a new attempt per contract.

Distinguish these concepts:

- `session`: context linking related operations.
- `startTransaction`: opens a transaction attempt.
- `readConcern`: semantics of read data visibility.
- `writeConcern`: acknowledgment durability of commit/writes.
- `TransientTransactionError`: an error label identifying cases eligible to retry **the whole transaction** per driver contract.
- `UnknownTransactionCommitResult`: a label indicating **unknown commit outcome**, generally requiring a supported commit retry rather than replaying the body.
- Driver helpers like `withTransaction` implement SDK/version-specific retry logic with their own limits.

**Do not blindly retry every MongoDB error as a full transaction.** Inspect error labels, stage, session state, and driver docs.

## 32. MongoDB: callbacks can run multiple times

Simplified Node.js transaction example (check exact API against your MongoDB Node driver version):

~~~javascript
const session = client.startSession();

try {
  const outcome = await session.withTransaction(async () => {
    const stock = await db.collection("inventory").findOne(
      { _id: "tenant-1#sku-A" },
      { session }
    );

    const price = await db.collection("prices").findOne(
      { _id: "tenant-1#sku-A" },
      { session }
    );

    if (!stock || stock.available < 1 || !price) {
      return { accepted: false, reason: "UNAVAILABLE" };
    }

    const result = await db.collection("inventory").updateOne(
      { _id: stock._id, available: { $gte: 1 } },
      { $inc: { available: -1 } },
      { session }
    );

    if (result.matchedCount !== 1) {
      throw new Error("Reservation failed");
    }

    await db.collection("orders").insertOne(
      {
        _id: "order-101",
        sku: stock._id,
        unitPriceMinor: price.unitPriceMinor,
        quantity: 1
      },
      { session }
    );

    return { accepted: true, orderId: "order-101" };
  }, {
    readConcern: { level: "snapshot" },
    writeConcern: { w: "majority" }
  });

  return outcome;
} finally {
  await session.endSession();
}
~~~

**Scoped example showing read placement inside a transaction**, not production checkout code: it omits idempotency lookups, full business validation, stable request IDs, deadlines, error classification, unique constraints, outboxes, and external payments.

Key point: the `findOne` calls for stock and price sit **inside the callback**, so whenever the helper retries the transaction per contract, they re-execute. Never place them outside the callback and close over stale objects.

Inside a MongoDB transaction, avoid running parallel operations on the same session unless permitted by your driver/session contract. Sequential reads as shown keep ordering explicit.

## 33. Never call external APIs inside transaction callbacks

Anti-pattern:

~~~javascript
await session.withTransaction(async () => {
  await db.collection("orders").insertOne(order, { session });
  await paymentGateway.charge(card, amount);
  await emailService.sendConfirmation(userEmail);
});
~~~

If the callback retries on conflict:

- The payment may be charged multiple times.
- Duplicate emails may be sent.
- HTTP calls may succeed even if the transaction later aborts.
- External services do not roll back with the MongoDB transaction.

Better direction:

~~~text
Within DB transaction:
  validate state
  update inventory
  insert Order
  write Outbox event
  commit

After commit:
  Outbox consumer dispatches event
  Payment worker uses stable idempotency key
  Reconcile unknown payment outcomes
~~~

If business rules require reserving/authorizing payment before commit, design a saga/state machine with compensation; never pretend a database transaction spans a payment gateway.

## 34. `UnknownTransactionCommitResult` vs. `TransientTransactionError`

Overview:

~~~text
Error during transaction body:
  Transaction definitely aborted/retryable
    -> retry whole body with new reads

Error while committing:
  Outcome unknown
    -> retry commit / resolve status per driver
    -> do not blindly rerun side effects
~~~

In MongoDB drivers, `withTransaction` manages these branches. If implementing manually, follow the exact retry algorithm documented by the driver rather than matching string messages.

An unknown commit does not mean the transaction failed. If the client sent commit and lost the response, the server may have committed. Replaying the whole body could insert a duplicate Order without idempotency.

## 35. Commit succeeded, response lost

Timeline:

~~~text
t0 Client sends checkout K
t1 DB commits Order O101
t2 Network drops response
t3 Client receives timeout
t4 Client retries checkout K
~~~

Must distinguish:

- The Order may already exist.
- The client does not yet know the outcome.
- Never deduct inventory again for the same intent `K`.
- The server must query the idempotency record or unique key to return the prior outcome.
- In some cases you must retry **the commit of the same attempt**, not open a brand-new business transaction.
- New requests reuse **the same `operationId`**, never generating a new operation ID each time.

**Idempotency protects business effects; transaction retries protect attempt consistency.** They complement each other.

## 36. DynamoDB: transactional writes and conditional checks

DynamoDB supports conditional writes and transactional APIs with published semantics. A multi-action transaction can cancel due to **conflicts**, **condition failures**, **capacity/throttling**, or other reasons.

`TransactWriteItems` idea:

~~~text
TransactWriteItems:
  Update Inventory if available >= requestedQuantity
  Update CouponQuota if remainingUses >= 1
  Put Order if orderId does not exist
  Put IdempotencyRecord if operationId does not exist
~~~

You must:

- Distinguish whether a condition failure is a business outcome or a race.
- Re-read necessary state to recompute price/coupons before retrying a fresh decision.
- Use transaction idempotency tokens within SDK/API bounds where suitable.
- Never assume every failure is cured by backoff.
- Maintain a stable `operationId` at the business layer.
- Never assume a local DynamoDB transaction automatically spans Global Tables regions or external services.

## 37. DynamoDB: distinguishing transaction conflicts from condition failures

Example:

~~~text
T1 and T2 both update Inventory
T1 commits successfully
T2 hits a transaction conflict
~~~

Retrying `T2` can re-read and proceed.

Whereas:

~~~text
Inventory.available = 0
T2 requires available >= 1
ConditionCheckFailed
~~~

This can mean **genuinely out of stock**, not a transient conflict. Repeating the exact request 100 times will not conjure stock; it only adds overload.

Typically, logic should:

1. Identify cancellation reasons / error codes per SDK.
2. For retryable conflicts, back off and re-evaluate decision dependencies.
3. If business conditions fail, return rejection.
4. For capacity overload, back off within a retry budget per service guidance.
5. For unknown commit outcomes, inspect idempotency/transaction semantics without firing blind side effects.

## 38. DynamoDB: transaction-oriented Java pseudocode

Conceptual Java example:

~~~java
CheckoutOutcome retryCheckout(CheckoutRequest request) {
    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        InventoryState stock = readInventoryFresh(request.sku());
        PriceState price = readPriceFresh(request.sku());
        CouponState coupon = readCouponFresh(request.coupon());

        Decision decision = evaluate(request, stock, price, coupon);
        if (!decision.allowed()) {
            return CheckoutOutcome.rejected(decision.reason());
        }

        try {
            // Transactional Update/Put with ConditionExpression.
            transactWriteItems(
                request.operationId(),
                stock.version(),
                price.version(),
                coupon.version(),
                decision
            );
            return CheckoutOutcome.accepted(decision);
        } catch (TransactionConflictDetected e) {
            backoffWithJitter(attempt);
        } catch (BusinessConditionFailed e) {
            // May read current state to explain why; never retry blindly.
            return CheckoutOutcome.rejected("CURRENT_CONDITION_FAILED");
        }
    }
    return CheckoutOutcome.temporarilyUnavailable();
}
~~~

**Pseudocode, not directly buildable AWS SDK Java.** Before implementing, wire actual exception classes, cancellation reasons, condition expressions, read consistency, transaction tokens, and commit outcome semantics from AWS SDK v2 and your table schema.

Crucially: if the transaction must guarantee price stayed unchanged from read to commit, **verify the price version or a valid price quote inside the transaction**. Calling `readPriceFresh` and then sending only `UpdateInventory` is insufficient.

## 39. Cassandra: LWT and `IF` conditions

Cassandra Lightweight Transactions support compare-and-set-style conditional operations within supported scope.

Example:

~~~sql
UPDATE inventory
SET available = 4, version = 8
WHERE tenant_id = 'tenant-1'
  AND sku = 'sku-A'
IF version = 7;
~~~

A conditional statement returns whether the `IF` condition applied; **`[applied] = false` is not necessarily a transient exception**.

If the condition did not match:

- Re-read the relevant partition/row.
- Verify invariants on current state.
- Compute the new mutation.
- Attempt a new LWT if valid and retry budget remains.

Never blindly rewrite `IF version=8` while keeping values computed from v7. If a business invariant spans multiple partitions, single-partition LWT **does not automatically become a cluster-wide serializable transaction**.

## 40. Redis `WATCH`/`MULTI`/`EXEC`: optimistic transactions

Redis provides an optimistic concurrency pattern with `WATCH`:

~~~text
WATCH key
GET key
Compute new value
MULTI
SET key newValue
EXEC
~~~

If the watched key changes before `EXEC`, the transaction aborts; the client must retry by **re-`WATCH`ing, re-`GET`ting, and recomputing** in a fresh attempt.

Pseudocode example:

~~~text
while attemptsRemain:
    WATCH inventoryKey
    value = GET inventoryKey
    if value <= 0:
        UNWATCH
        return SOLD_OUT
    MULTI
    SET inventoryKey (value - 1)
    success = EXEC
    if success:
        return RESERVED
    backoff
~~~

In practice, atomic scripts or suitable primitives often replace `WATCH` for single-key problems. Understand Redis replication/durability/failover semantics, since **atomic execution on a primary** does not guarantee every acknowledged write survives every crash.

## 41. Never use a one-size-fits-all transaction abstraction

One generic `retryTransaction` method cannot share identical semantics across:

- MongoDB multi-document transactions.
- DynamoDB `TransactWriteItems`.
- Cassandra LWT.
- Redis `WATCH`.
- Couchbase CAS.
- A database offering snapshot isolation without serializability.
- A multi-service workflow.

Map out explicitly:

- Operation scope.
- Conflict signals.
- Isolation level.
- Commit acknowledgments / unknown outcomes.
- Retryable error classification.
- Read consistency.
- Idempotency primitives.
- Transaction limits.
- Multi-region behavior.

Never label an abstraction "serializable" simply because it uses conditional writes if the engine does not actually provide that guarantee.

## 42. Retrying with exponential backoff and jitter

If 100 requests contend on one document, retrying immediately makes them collide again, fueling a **retry storm**.

A common strategy:

\[
d_a=\min(d_{\max},d_0\cdot 2^{a-1})
\]

where:

- `a` is attempt number.
- `d_0` is base delay.
- `d_max` is delay cap.

Then draw jitter, e.g., **full jitter** between 0 and `d_a`:

~~~text
Attempt 1: random(0, 20ms)
Attempt 2: random(0, 40ms)
Attempt 3: random(0, 80ms)
Attempt 4: random(0, 160ms)
...
Cap by deadline and maxDelay
~~~

Numbers are illustrative. Real systems also account for SDK-managed retries, `Retry-After`, capacity quotas, and SLOs. Never let **multi-layer retries multiply**: 3 in SDK × 3 in service × 3 in gateway can reach 27 downstream operations in the worst case.

## 43. Bounding retries with budgets and deadlines

A safe loop requires:

- Maximum attempt count.
- Request-wide deadline.
- Backoff with jitter.
- Cancellation when the client stops waiting if the contract permits.
- Retrying only classified errors.
- Never retrying business rejections.
- Stopping before quotes or reservations expire.
- Concurrency limits and backpressure.
- Telemetry for attempt counts and failure reasons.

Never hold a transaction open while sleeping for backoff. Always **abort/close the failed attempt first, wait outside the transaction, and then open a new attempt** to avoid holding locks, snapshots, or resources.

## 44. Retry storms are an operational architecture issue

One hot key can abort many transactions. If each transaction retries aggressively:

~~~text
Higher conflicts
   -> More retries
   -> Higher concurrency and load
   -> More conflicts
~~~

Mitigations beyond backoff:

- Serialize commands by key/aggregate owner where sensible.
- Queuing or admission control.
- Shrink transaction scope and hold duration.
- Replace read–modify–write with atomic increments/decrements.
- Split hot partitions/keys by domain.
- Batch or combine writes if semantics permit.
- Cap concurrent transactions per resource.
- Use reservation tokens/leases with fencing where needed.
- Scale capacity while still analyzing single-key contention.

**Adding hardware throughput rarely fixes a hot document that must serialize every write.**

## 45. Shrinking read/write scope to reduce conflicts

Transactions reading too many resources, making network calls inside callbacks, or staying open long face higher odds of state changing before commit.

Improvements:

- Move heavy pure computation outside the transaction while still reading/validating mutable state inside the attempt.
- Use indices to fetch exact documents and cut scans.
- Reduce the number of entities tied to one invariant if business allows.
- Replace transactions with atomic conditional updates when one document suffices.
- Keep idempotency checks close to authoritative writes.
- Standardize operation ordering to cut deadlocks where applicable.
- Shrink payloads and keep external I/O out of transactions.
- Use outboxes instead of calling external services pre-commit.

Never "optimize" by dropping dependencies required to uphold invariants.

## 46. Distinguishing business rejections from transient contention

A good API does not always return HTTP 500 on every CAS failure.

Example:

~~~text
Attempt 1: available=1
Transaction conflict
Attempt 2: available=0
Result: SOLD_OUT
~~~

The final outcome **is not a database error to retry further**. It is a business outcome: sold out.

Similarly:

- Order `CANCELLED` -> cannot `APPROVE`.
- Coupon expired -> cannot apply discount.
- User role revoked -> authorization denied.
- Version changed yet update remains valid -> retry allowed.
- Duplicate `requestId` already completed -> return prior result.
- Persistent conflicts past retry budget -> temporarily unavailable/busy.

## 47. Retry decisions must be tenant-scoped

Multi-tenant NoSQL stores often key by `tenantId + entityId`. A retry must never accidentally read an entity with a matching business ID from another tenant due to routing changes or dropped tenant filters.

Every attempt must:

1. Extract tenant identity from a trusted auth context.
2. Read documents strictly within tenant scope.
3. Enforce authorization.
4. Use full keys and proper conditional writes.
5. Never lose tenant context across event or retry queues.
6. Never reuse another tenant's idempotency keys without namespacing.

**Idempotency keys generally need `tenant + operationType` scoping**, not just raw client strings.

## 48. Reading from secondaries or search projections

An attempt hits a conflict, waits a few milliseconds, and reads from a lagging secondary:

~~~text
Source v12
Secondary v11
Retry reads v11
CAS based on v11 fails again
~~~

This creates futile retry loops. When business logic needs current state, use a read path with sufficient freshness—an authoritative source or engine-supported session/causal tokens.

Search indices, GSIs, caches, and materialized views can lag even after a source transaction aborted. Re-reading from stale projections **cannot guarantee fresh decisions**.

## 49. Not every conflict requires restarting the whole workflow

Suppose a saga runs:

~~~text
1. CreateOrder transaction committed
2. ReserveStock transaction committed
3. Payment authorization failed (transient)
~~~

When step 3 retries, you do not have to recreate the Order in step 1. The saga should persist **durable workflow state** and per-step idempotency.

Distinguish:

- Transaction retry: attempt did not commit; re-run its read/validate/write unit.
- Workflow retry: resume from committed checkpoints, compensating when needed.
- Unknown commit: reconcile outcome before choosing the next step.

A multi-service business process **does not live inside a single NoSQL transaction** just because a method is named `executeWorkflow`.

## 50. Outboxes and idempotent consumers

A transaction can write:

~~~text
Order.status=CONFIRMED
OutboxEvent(type=OrderConfirmed, operationId=K)
~~~

Post-commit, a worker reads the event and calls external systems. If the worker crashes after sending and before marking done, the event can resend.

Consumers need:

- Stable event IDs / operation IDs.
- Deduplication state or idempotent external APIs.
- Handling for out-of-order events.
- Retry/backoff plus dead-letter/reconciliation paths.
- Never mark processed before applying side effects if crashes could drop events.
- Never claim end-to-end exactly-once merely because the outbox committed atomically with the Order.

Transaction retries may run the callback multiple times, yet the outbox only **persists the committed attempt's intent** with a dedup key.

## 51. Measuring contention and retries

Useful metrics:

| Metric | Meaning |
|---|---|
| `transactionAttemptsPerRequest` | How many attempts one request spawns |
| `retryableAbortRate` | Rate of aborts from conflicts/transient faults |
| `businessRejectionRate` | Outcomes failing business conditions |
| `unknownCommitRate` | Frequency of unknown commit outcomes |
| `idempotencyHitRate` | Duplicate requests served prior outcomes |
| `conflictByAggregateKey` | Which hot entities drive contention |
| `readSetSize` | Documents/predicates read |
| `writeSetSize` | Documents mutated |
| `transactionDuration` | How long transactions stay open |
| `retryBackoffMs` | Time spent sleeping on retries |
| `p95/p99EndToEndLatency` | UX and tail latency |
| `capacityThrottles` | Quota/throughput pressure |
| `sideEffectDuplicatePrevented` | Evidence of idempotency working |
| `invariantViolationCount` | Correctness bugs—most critical |

Break metrics down by tenant, operation type, key/partition, and error category. Never look only at successful-request averages: dropping timed-out requests hides retry storms.

## 52. Correlation IDs across attempts

A request should keep a stable `operationId`, while each attempt carries its own `attemptNo` and tracing span.

Safe log example:

~~~json
{
  "operationId": "checkout-K100",
  "tenantId": "tenant-17",
  "attemptNo": 3,
  "transactionId": "tx-attempt-3",
  "errorCategory": "RETRYABLE_CONFLICT",
  "readVersions": {
    "stock": 14,
    "price": 8,
    "coupon": 5
  },
  "retryDelayMs": 43
}
~~~

Avoid logging card numbers, secrets, or unnecessary personal data. Never reuse the same transaction ID across new attempts if the engine/driver expects unique transaction IDs.

## 53. Testing two requests contending on one document

Test:

~~~text
Initial stock=1
Start T1 and T2 concurrently
Both attempt to reserve one item
Assert:
  Exactly one reservation committed
  Stock never goes below zero
  Loser gets SOLD_OUT or bounded conflict
  No duplicate Order for same operationId
~~~

Checking only "some conflict exception was thrown" is insufficient; assert **final invariants**.

Run with high concurrency, randomized scheduling, and simulated delays to expose races.

## 54. Testing write skew

Initial state:

~~~text
Doctor A onCall=true
Doctor B onCall=true
Invariant count(onCall) >= 1
~~~

Run concurrently:

- `T1` tries to take A off call.
- `T2` tries to take B off call.

Assert at least 1 doctor remains on call once both finish, even across retries.

If the test fails while both transactions report committed, **redesign invariant protection** rather than bumping retry counts.

## 55. Testing phantoms

Have two requests book the same room and overlapping time slot. Both query "no overlapping bookings" and attempt to insert.

Assert:

- Zero pairs of confirmed overlapping bookings exist.
- Appropriate uniqueness/constraint/owner serialization is enforced.
- Retries always re-check the fresh set or authoritative condition.
- No bug occurs from reading only the IDs seen in an earlier attempt.

This tests a **predicate-level invariant**, not merely CAS on a single booking document.

## 56. Testing lost responses after commit

Deliberately drop the response after the DB commits, then let the client retry with the same idempotency key.

Assert:

- Only one Order is created.
- Inventory is reserved once.
- Only one business payment intent exists.
- Idempotency lookup returns the exact same Order ID.
- Outbox and consumers produce no duplicate side effects.
- Client receives the final outcome or a reconcilable status.

Without testing unknown commit outcomes, a retry framework can look flawless on conflicts while still duplicating orders in production.

## 57. Fault injection and read paths

| Scenario | What to verify |
|---|---|
| Primary step-down mid-transaction | Aborts and unknown commits classified properly |
| Replica lag | Retries read from an appropriate snapshot |
| Network timeout at commit | No blind replay of side effects |
| Stale price cache | Totals never rely on invalid prices |
| Concurrent coupon quota updates | Coupon never exceeds quota |
| Revoked user role | Authorization checked per contract |
| Hot inventory key | Retry storm prevented |
| Out-of-order events | Projections never regress `sourceVersion` |
| Leader failover | Sessions, routing, and retries behave properly |
| Concurrent inserts with same unique key | Returns prior outcome or business conflict |
| Transaction callback runs twice | Zero duplicate payments or emails |
| Deadline expires | Transaction closes; no infinite loop |

Run fault injection in authorized, isolated, recoverable environments. Never partition production casually just to test retries.

## 58. Anti-pattern: retrying writes without re-reading

~~~java
int oldValue = repo.readBalance();
int newValue = oldValue - amount;

for (...) {
    try {
        repo.updateBalance(newValue);
        break;
    } catch (Conflict e) {
        // Never updates oldValue or newValue.
    }
}
~~~

The bug is preserving a derived result from stale state.

Move **read + validation + calculation** inside each attempt and use conditional writes or transactions. If the logic is purely deducting a balance, an atomic conditional decrement can replace the manual read loop.

## 59. Anti-pattern: retrying a callback containing payment calls

~~~text
transactionCallback:
  read stock
  charge card
  update stock
  insert order
~~~

If the callback retries, payment can be charged multiple times.

Use transactions for DB mutations and an outbox to trigger payments; or build a reserve/authorize/capture workflow with durable state, external idempotency, and reconciliation.

## 60. Anti-pattern: raising retry limits to fix permanent conflicts

When an item is out of stock, version/condition checks will keep failing. Retrying 1,000 times only burns capacity.

Retry budgets cannot fix **business logic**. After each attempt, ask:

- Can this conflict still resolve on fresh state?
- Is the condition permanently unmet for this request?
- Are we hitting throttling or system overload?
- Do deadline and quote TTL still hold?
- Could the operation already have committed?

Return appropriate outcomes rather than disguising business rejections as database exceptions.

## 61. Exercise A — CAS v7 failure

Wallet has `balance=10, v7`. Client wants to deduct 2. Another request deducts 8, leaving `balance=2, v8`. The first client's CAS fails.

**Question:** can it simply change `expectedVersion` to 8 and keep the previously computed balance of 8?

**Guidance:** no. Read `balance=2, v8`, decide whether deducting 2 is still valid, and issue an appropriate conditional update. If a minimum balance > 0 is required, reject it.

## 62. Exercise B — Price and stock

Attempt 1 reads `stock=5, price=100,000`. The transaction aborts on a stock conflict; price rose to `120,000`.

**Question:** besides stock, what else must be re-read?

**Guidance:** price and every other dependency of total if checkout uses current effective prices. Only retain old prices under a valid, protected price-quote/version contract.

## 63. Exercise C — Retry the whole transaction

A MongoDB transaction callback read Product, Coupon, and Stock, then hit a retryable transaction abort.

**Question:** is retrying one Stock update inside the old transaction enough?

**Guidance:** no. Once aborted, open a fresh transaction attempt, re-read all decision dependencies, and rewrite the mutations. Driver helpers manage callbacks per contract.

## 64. Exercise D — Unknown commit

The client sent `COMMIT` and timed out; it is unknown whether the DB committed.

**Question:** can we immediately open a new transaction with the same payload?

**Guidance:** not blindly. Retry commit / reconcile per SDK and use idempotency; the earlier transaction may already have committed.

## 65. Exercise E — Coupon usage as a predicate

Attempt 1 queried and saw no `CouponUsage` for the user; another request inserted usage before the retry.

**Question:** is re-reading only the Coupon document enough?

**Guidance:** no. Re-check the usage predicate/eligibility—better yet, enforce it with a unique/conditional usage key.

## 66. Exercise F — Doctor write skew

Two doctors are on call; each transaction turns one off call. Zero write-write conflicts occur.

**Question:** will raising retry attempts fix it?

**Guidance:** no, if both commit without the engine detecting a conflict. Redesign invariant protection or isolation.

## 67. Exercise G — Revoked permissions

The user held `APPROVER` on attempt 1's read; after a conflict, the role was revoked.

**Question:** may the retry rely on a stale role cache?

**Guidance:** no, when the operation requires current authorization. Re-verify per appropriate policy and consistency.

## 68. Exercise H — DynamoDB conditional failure

Stock `available=0`; `TransactWriteItems` returns condition failed.

**Question:** should it back off and keep retrying?

**Guidance:** no. It may be out of stock—a business rejection, not a transient conflict.

## 69. Exercise I — Redis `WATCH`

`WATCH stock`, `GET=3`, `MULTI SET=2`, `EXEC` fails because the key changed.

**Question:** what does the next attempt do?

**Guidance:** `WATCH` again, `GET` the new value, verify conditions, and recompute the mutation before a new `EXEC`.

## 70. Exercise J — Outbox

A transaction callback sends email before commit. Attempt 1 hits a conflict and retries, sending two emails.

**Question:** how do you fix this?

**Guidance:** never send email inside the callback; write an outbox record inside the committed transaction and have a consumer process it idempotently.

## 71. Exercise K — Hot key

One key receives 500 concurrent writes/s; 40% of transactions conflict, and each retries 10 times immediately.

**Question:** what is the risk?

**Guidance:** a retry storm amplifying load and conflicts. Use capped jitter, admission control, smaller scope, atomic primitives, or partition ownership.

## 72. Exercise L — Stable request ID

A client retries `CreateOrder` with a brand-new idempotency key on every timeout.

**Question:** will the new key prevent duplicate orders?

**Guidance:** no. Keep a stable key for the same business intent within the tenant/operation namespace.

## 73. Exercise M — Snapshots vs. search indices

On a transaction conflict, the retry reads the fresh Order from source yet reads Product status from a lagging search index.

**Question:** does that guarantee up-to-date decisions?

**Guidance:** no. Use an authoritative source and appropriate consistency scope, or verify version/quote at commit.

## 74. Transaction retry design checklist

1. Is the error a **retryable abort, business rejection, throttling, or unknown outcome**?
2. Does the driver automatically retry the transaction body or commit?
3. Did the previous transaction definitely abort?
4. Which documents and predicates belong to the read set?
5. Which documents belong to the write set?
6. Which **read-only** facts affect the decision?
7. Were any dependencies read outside the transaction?
8. Does each retry open a **new snapshot/attempt**?
9. Are derived values (price, quota, tax, permissions) recomputed?
10. Are **non-existence/uniqueness** conditions enforced at write time?
11. Does isolation prevent write skew and phantoms for this invariant?
12. Can the transaction be replaced by an atomic conditional update?
13. Are versions/ETags re-read rather than blindly incremented?
14. Do post-conflict reads hit a sufficiently fresh authoritative source?
15. Are external payments, emails, or queues kept outside retryable callbacks?
16. Is there a stable operation ID / idempotency key?
17. Do unknown commits have a dedicated reconciliation path?
18. Are backoff+jitter, deadlines, and retry budgets enforced?
19. Are hot keys and concurrency controlled?
20. Are tenant scopes and authorization verified properly?
21. Have conflicts, phantoms, write skew, and timeout-after-commit been tested?
22. Do metrics track attempts, aborts, business rejections, unknown outcomes, and invariant violations?

## 75. Sample retry contract for a use case

~~~yaml
operation: Checkout
sourceOfTruth: OrderServiceNoSQL
requestIdentity:
  idempotencyKey: required
  scope: tenantAndOperation
transaction:
  scope:
    - inventory
    - couponUsage
    - order
    - outbox
  readDependencies:
    - inventory
    - currentPriceOrValidQuote
    - couponEligibilityAndQuota
    - customerStatus
    - idempotencyRecord
  predicates:
    - noPriorCouponUsageForCustomer
  consistency: verifyForEngineAndTopology
  onRetryableAbort: restartAndReread
  onBusinessConditionFailed: reject
  onUnknownCommit: retryCommitOrReconcile
retry:
  maxAttempts: bounded
  deadline: bounded
  backoff: exponentialWithJitter
externalEffects:
  payment: idempotentWorkflow
  email: outboxConsumer
observability:
  - retryAttempts
  - transactionConflicts
  - readDependencyVersions
  - unknownCommitResults
  - businessRejections
  - invariantViolations
tests:
  - concurrentCheckout
  - couponQuotaRace
  - writeSkewOrPredicateRace
  - lostCommitResponse
  - staleReplicaRead
~~~

This YAML describes a design contract, **not a config executed directly by a NoSQL engine**. Enforce transactions, conditions, error classification, and retries using the official APIs of your deployed engine and SDK.

## 76. Conclusion

A transaction conflict does not mean the business operation must fail, nor does it mean simply resending the write command is right.

A systematic approach:

- **Classify errors:** retry only when semantics permit.
- **Change attempts:** when a transaction aborts, open a fresh transaction/snapshot.
- **Re-read the dependency closure:** documents, predicates, permission states, and every mutable fact determining the outcome.
- **Recompute the decision:** never retain derived values from a prior attempt.
- **Guard invariants at commit:** conditional writes, unique constraints, transactions, or suitable isolation.
- **Separate unknown commits:** never blindly replay side effects with uncertain outcomes.
- **Preserve idempotency:** one business intent must never execute twice because of retries.
- **Control contention:** backoff, deadlines, metrics, and well-scoped aggregates.

> **Retrying properly is not "trying to write again"; retrying properly is "making the decision again on valid fresh state, then committing with conditions that protect correctness."**

When the re-read scope is derived from invariants rather than exceptions, NoSQL applications handle concurrent contention cleanly—without accidentally creating duplicate orders, exceeding coupon quotas, honoring revoked permissions, or repeating irreversible side effects.
