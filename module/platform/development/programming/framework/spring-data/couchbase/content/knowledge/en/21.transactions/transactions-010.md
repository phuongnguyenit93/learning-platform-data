# Retrying the Transaction Body and Controlling Side Effects

In the **SPRING_DATA_COUCHBASE** module, when a business operation updates multiple documents, a transaction keeps Couchbase changes within a single commit unit. However, **a transaction body is not guaranteed to run only once**. The Couchbase Java SDK Transactions API may **re-execute the transaction lambda** under certain conflict or recoverable-error scenarios. Additionally, Spring, Reactor, the HTTP layer, message brokers, or users themselves can generate **higher-level retries**.

This raises two critical design questions:

1. **If the same transaction code runs again, which calculations and data writes remain valid?**
2. **If a side effect outside Couchbase already happened before the transaction retried or aborted, can we guarantee we do not send emails, charge payments, publish events, or transfer points twice?**

This lesson belongs to the **Transactions** chapter and focuses on **retrying the transaction body and controlling side effects**. The context is Spring Data Couchbase with document mapping, Repositories, `CouchbaseTemplate`, SQL++, bucket/scope/collection, CAS/`@Version`, TTL, and the reactive API. We will distinguish **SDK transaction attempt** retries from **service/Publisher** retries and **client/broker** retries, then build a design using **idempotency keys**, **insert-only guards**, a **transactional outbox**, **ambiguous commit** handling, and failure testing.

**Core principle:** A transaction lambda must be written as a **re-executable function**. Only changes coordinated by the **transaction context** have corresponding commit/abort mechanics. Things like emails, HTTP payments, Kafka publishes, business counter increments, or writes to another database **do not automatically roll back with Couchbase**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the concept of a **transaction attempt** and why the SDK may re-invoke the lambda before a transaction completes.
- Distinguish **attempt retries**, **application retries**, **reactive resubscriptions**, and **client/message redeliveries**.
- Write `cluster.transactions().run(ctx -> ...)` so that it **re-reads data, recomputes, and re-checks invariants** on every attempt.
- Identify what is safe inside a callback and what must be moved **after commit**.
- Design stable `transferId`/`requestId` values, distinguishing same-payload duplicates from **key reuse with a mismatched payload**.
- Use `ctx.insert` for an **insert-only marker**, coordinating the marker with business mutations in the same transaction.
- Build a **transactional outbox** and explain why dispatchers/consumers still require idempotency.
- Classify **commit confirmed, rejected, aborted, and unknown**; never treat timeouts as confirmed rollbacks.
- Properly handle exceptions, rollbacks, conflicts, CAS/`@Version`, and side effects in Spring `@Transactional`.
- Use reactive `CouchbaseTransactionalOperator` without manual `subscribe()` calls or reckless `retryWhen` usage.
- Write integration tests proving **no partial commits**, **no double point transfers**, and **no erroneous side-effect emissions**.

## 2. The Points Transfer Problem Exposes Retry Risks

A loyalty app has two documents in `appdata.loyalty.accounts`:

```text
Key: account::tenant-a::A101
  tenantId: tenant-a
  rewardPoints: 150
  status: OPEN

Key: account::tenant-a::A102
  tenantId: tenant-a
  rewardPoints: 50
  status: OPEN
```

A user submits a command to transfer 40 points with unique ID `T9001`. When confirmed successful:

```text
A101 = 110
A102 = 90
Total = 200
```

Invariant:

\[
P_{\mathrm{source}}\ge 0,\qquad
P_{\mathrm{source}}+P_{\mathrm{target}}=200.
\]

The requirement is **not only** that both mutations commit together. If the client hits an HTTP timeout and resends **the same request `T9001`**, A101 must not be deducted another 40 and A102 must not be credited another 40.

### 2.1. Two Independent Failures

**Failure A — Partial commit:** A101 had points deducted while A102 was not credited. A properly scoped multi-document transaction solves this atomicity goal.

**Failure B — Business re-execution:** The first transaction committed both A101 and A102, yet the response was lost; the fresh request runs a second valid transaction. Both individual transactions are atomic, yet **the same business intent was applied twice**.

Transactions solve Failure A. **Idempotency and reconciliation** are needed to prevent Failure B.

### 2.2. Why Emails Are Even Harder

If after modifying A101 and A102 inside the callback there is a call:

```java
emailService.sendTransferSuccess(
        "T9001", "Points transfer succeeded");
```

then the email may be sent before commit. If the transaction aborts or the callback retries, the email can become a **false notification** or be **sent multiple times**.

You must separate **transactional Couchbase mutations** from **out-of-transaction side effects**.

## 3. What Does "The Transaction Body Can Re-Run" Mean?

With Couchbase Java SDK 3.x, the common synchronous syntax is:

```java
cluster.transactions().run(ctx -> {
    // Transaction body / transaction attempt callback.
});
```

`ctx` is the **transaction attempt context**. The SDK may invoke the lambda with a fresh attempt context if an attempt encounters a retry-eligible condition. These re-invocations occur inside **a single application call to `run`**, meaning the lambda is not guaranteed to run only once.

```mermaid
sequenceDiagram
    participant A as Application
    participant S as SDK Transactions
    participant D as Couchbase
    A->>S: transactions().run(callback)
    S->>A: Callback attempt #1
    A->>D: ctx.get / ctx.replace
    D-->>S: Conflict / retryable outcome
    S->>A: Callback attempt #2
    A->>D: ctx.get again / re-check / ctx.replace
    D-->>S: Commit confirmed
    S-->>A: run finishes successfully
```

This diagram illustrates a **retry case**. Not every error is retried, and the actual attempt count depends on error type, SDK version, deadlines, and transaction policy.

### 3.1. The Callback Body Is Not a Post-Commit Hook

This code:

```java
cluster.transactions().run(ctx -> {
    ctx.replace(...);
    log.info("Transaction committed");
});
```

is wrong in its **log message semantics**: at the moment `log.info` runs, the callback **may not have committed yet**. The transaction still has coordination steps after the body returns. If the attempt retries, this log appears multiple times.

Distinguish `attempt completed` from `business operation committed` in logs and metrics.

### 3.2. Retries Can Return Fresh Read Values

Each attempt must **re-read documents** and **re-evaluate conditions**. If A101 had 150 points in the first attempt, another transaction may have updated it to 120 before the second attempt. Never reuse the 150 balance from a variable outside the callback to make decisions in a new attempt.

## 4. Three Retry Layers That Must Be Tracked Separately

| Layer | Who Decides to Re-Run? | Code That May Repeat | Typical Risk |
| --- | --- | --- | --- |
| **SDK transaction attempt** | Couchbase Java SDK | Callback `ctx -> {...}` | Side effects inside callback get re-invoked |
| **Application/Publisher retry** | Service, Resilience4j, Reactor `retryWhen`, or custom code | Entire `run(...)` or entire `Mono` | A fresh transaction after an uncertain outcome |
| **Client / broker redelivery** | HTTP client, gateway, cron, Kafka/RabbitMQ consumer | Entire business command | An already-committed command applied again |

An **attempt retry** is not equivalent to a **new business request**. However, once execution leaves a `run(...)` call and the caller resends, the system may start a new transaction.

### 4.1. Example of Misleading Counting

```java
AtomicInteger executions = new AtomicInteger();

cluster.transactions().run(ctx -> {
    executions.incrementAndGet();
    // Transaction-aware operations.
});

System.out.println(executions.get());
```

`executions.get()` can exceed 1 because the callback is re-invoked. This value **is not the number of committed transactions**.

### 4.2. Only Retry Classified Errors

Avoid:

```java
while (true) {
    try {
        transferService.transfer(command);
        return;
    } catch (Exception ignored) {
        // Retrying every exception infinitely: very dangerous.
    }
}
```

"Insufficient points," "wrong tenant," duplicate with mismatched payload, missing metadata permissions, commit timeout, and transient conflict **do not share the same retry policy**.

## 5. Matrix: What May and May Not Go Inside a Transaction Body

| Action | Place Inside Callback? | Why |
| --- | --- | --- |
| `ctx.get` reading accounts | **Yes** | Reads inside attempt context |
| Checking balance, tenant, status | **Yes** | Re-evaluated on retry |
| Computing new balances deterministically | **Yes** | No external side effects |
| `ctx.replace` on two accounts | **Yes** | Coordinated staged mutations |
| `ctx.insert` transfer marker | **Yes** | Insert-only in same commit |
| `ctx.insert` outbox event | **Yes** | Event record committed with business change |
| Creating a temporary list scoped inside callback | **Yes if no effects leak** | Data is discarded on retry |
| Generating a fresh `transferId` per attempt | **No** | Fails to preserve stable business identity |
| `collection.upsert` outside `ctx` | **No** when atomicity is needed | Independent SDK KV mutation |
| Standalone `cluster.query` | **Do not assume transactional** | Query runs in a different context |
| Sending email/SMS | **No** | Cannot roll back; may repeat |
| Charging via external payment API | **No** | May charge multiple times |
| Publishing directly to Kafka/RabbitMQ | **No** | Broker does not roll back with Couchbase |
| Writing to PostgreSQL/JPA | **Does not automatically join** | Two transaction managers do not form a distributed commit |
| Incrementing a "committed" counter metric | **No** | Attempt may abort/retry |
| Logging attempt with proper label | **Yes** | Must clearly indicate commit is not yet confirmed |
| Calling HTTP with side effects | **No** | Prolongs transaction and cannot abort externally |

**Rule:** Callbacks should contain **supported Couchbase reads and mutations + pure computation/validation**. External side effects belong in a controlled post-commit workflow.

## 6. Distinguishing Transaction-Aware SDK Mutations from Regular SDK KV Calls

In Java SDK 3.x, core transaction context APIs include:

```java
ctx.get(collection, key);
ctx.insert(collection, key, jsonBody);
ctx.replace(transactionGetResult, updatedBody);
ctx.remove(transactionGetResult);
```

Whereas the following are standalone SDK KV calls:

```java
collection.get(key);
collection.insert(key, jsonBody);
collection.upsert(key, jsonBody);
collection.replace(key, jsonBody);
collection.remove(key);
```

Do not write:

```java
cluster.transactions().run(ctx -> {
    TransactionGetResult first =
            ctx.get(accounts, sourceKey);

    JsonObject from = first.contentAsObject();
    ctx.replace(first, from.put("rewardPoints", 110L));

    // NOT in the same transaction just by sitting in the lambda:
    accounts.upsert(targetKey, someBody);
});
```

If the transaction aborts, `accounts.upsert(...)` may **have committed independently**, breaking the invariant.

### 6.1. SQL++ Also Has Context Boundaries

`cluster.query(...)` does not automatically become transactional SQL++ because it is called inside a callback. When SQL++ is needed inside a transaction, use the **corresponding transaction query API on `ctx`**, if supported by your SDK/Server version, and verify Query/Index Services, statements, and consistency.

## 7. Preparing Documents and Keyspaces for the Example

Example loyalty system layout:

```text
Bucket: appdata
Scope: loyalty
Collections:
  accounts
  transfers
  outbox
```

Document keys:

```text
account::tenant-a::A101
account::tenant-a::A102

transfer::tenant-a::T9001
outbox::tenant-a::transfer::T9001
```

Document key uniqueness **is scoped to each collection**, not cluster-wide. Identical keys in two collections are two independent documents.

Spring Data entities map using `@Document`, `@Scope`, and `@Collection`, yet the Java SDK operating on `JsonObject` **does not automatically read those annotations**.

### 7.1. Opening the Right Collections via the SDK

```java
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.Scope;

Bucket bucket = cluster.bucket("appdata");
Scope loyalty = bucket.scope("loyalty");

Collection accounts = loyalty.collection("accounts");
Collection transfers = loyalty.collection("transfers");
Collection outbox = loyalty.collection("outbox");
```

The same document key placed in `bucket.defaultCollection()` is **a different document**. Verify RBAC across business collections and transaction/ATR metadata.

### 7.2. Permissions and Version Compatibility

You need a compatible **Couchbase Server / Java SDK / Spring Data Couchbase / Spring Boot / Java** version stack. Data Service serves KV; SQL++ requires Query/Index Services and matching indexes. Transactions also use metadata such as the **Active Transaction Record (ATR)** and require appropriate permissions.

Illustrative code APIs use **Java SDK 3.x** style; exact overload names, exceptions, and transaction configurations must be checked against your deployed version. Never assume every capability behaves identically across all Server/SDK releases.

## 8. Designing Commands with Stable Identifiers

A points transfer request should carry an **idempotency key** generated by the client or edge service **once per business intent**, e.g., `T9001`.

```java
public record TransferCommand(
        String transferId,
        String authorizedTenantId,
        String sourceKey,
        String targetKey,
        long amount) {
}
```

With this request:

```json
{
  "transferId": "T9001",
  "authorizedTenantId": "tenant-a",
  "sourceKey": "account::tenant-a::A101",
  "targetKey": "account::tenant-a::A102",
  "amount": 40
}
```

`authorizedTenantId` in the example must come from a **trusted authentication/authorization context**, never trusting a client-declared field blindly. In public APIs, derive tenant identity from the authenticated principal; never allow callers to impersonate another tenant.

### 8.1. Identifying One Business Intent

- **Same `transferId`, same payload:** must return the outcome of the same intent without re-applying.
- **Same `transferId`, different payload:** reject as a conflict/possible key misuse.
- **Different `transferId`:** represents a distinct intent, even if source/target/amount values match.
- **`transferId` stable across attempts:** SDK callback retries never change the key.
- **`transferId` stable across HTTP retries:** client resends the same ID after a timeout.

### 8.2. Where Should `transferId` Be Created?

Never generate a random ID **inside the lambda**:

```java
cluster.transactions().run(ctx -> {
    String transferId = UUID.randomUUID().toString();
    // Wrong: attempt retries can generate different IDs.
});
```

Instead, generate the ID at the business boundary **before `run(...)`**, or accept a pre-issued ID and validate its format/authorization. On retry requests, preserve the original ID.

## 9. Pure Functions: Separating Computation from Side Effects

One way to keep callbacks safe under retries is isolating **pure calculation** from I/O:

```java
public record NewBalances(
        long source,
        long target) {
}

public static NewBalances calculate(
        long oldSource,
        long oldTarget,
        long amount) {

    if (amount <= 0 || oldSource < amount
            || oldSource < 0 || oldTarget < 0) {
        throw new IllegalStateException(
                "Invalid balance conditions");
    }

    long nextSource = oldSource - amount;
    long nextTarget = Math.addExact(
            oldTarget, amount);

    return new NewBalances(nextSource, nextTarget);
}
```

This function:

- Does not call email, HTTP, databases, brokers, or clocks.
- Does not mutate singleton/shared state.
- Returns the same output for identical inputs.
- Can be re-invoked when the SDK retries attempts with zero side effects.

**However**, outputs must be computed **from the current attempt's `ctx.get` data**, never caching calculations from a prior attempt.

## 10. Safe SDK Lambda: Read–Check–Write Freshly in Every Attempt

Minimal two-document transfer pattern:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public void transferWithinTransaction(
        Cluster cluster,
        Collection accounts,
        String tenantId,
        String sourceKey,
        String targetKey,
        long amount) {

    if (amount <= 0 || sourceKey.equals(targetKey)) {
        throw new IllegalArgumentException(
                "Invalid points transfer command");
    }

    cluster.transactions().run(ctx -> {
        TransactionGetResult source =
                ctx.get(accounts, sourceKey);
        TransactionGetResult target =
                ctx.get(accounts, targetKey);

        JsonObject fromBody = source.contentAsObject();
        JsonObject toBody = target.contentAsObject();

        if (!tenantId.equals(fromBody.getString("tenantId"))
                || !tenantId.equals(
                        toBody.getString("tenantId"))
                || !"OPEN".equals(
                        fromBody.getString("status"))
                || !"OPEN".equals(
                        toBody.getString("status"))) {
            throw new IllegalStateException(
                    "Account is not permitted to transfer points");
        }

        Long fromPoints = fromBody.getLong("rewardPoints");
        Long toPoints = toBody.getLong("rewardPoints");

        if (fromPoints == null || toPoints == null) {
            throw new IllegalStateException(
                    "Missing balance information");
        }

        NewBalances next = calculate(
                fromPoints, toPoints, amount);

        ctx.replace(
                source,
                fromBody.put("rewardPoints", next.source()));
        ctx.replace(
                target,
                toBody.put("rewardPoints", next.target()));
    });
}
```

**What is right regarding retries:** each attempt re-fetches source/target via `ctx.get`, checks conditions, and recalculates balances. Both `ctx.replace` calls belong to the same transaction context.

**What is still missing for production:** this command **is not yet idempotent at the HTTP request level**. If `run(...)` commits yet the response drops, a fresh call to `transferWithinTransaction(...)` can execute it again. Section 11 adds the transfer record.

## 11. Using an Insert-Only Marker to Enforce Command Uniqueness

A common design uses document `transfer::tenant-a::T9001` in `loyalty.transfers`.

The record needs enough detail to verify valid duplicates:

```json
{
  "transferId": "T9001",
  "tenantId": "tenant-a",
  "sourceKey": "account::tenant-a::A101",
  "targetKey": "account::tenant-a::A102",
  "amount": 40,
  "sourceBalanceAfter": 110,
  "targetBalanceAfter": 90,
  "status": "APPLIED"
}
```

### 11.1. Writing the Marker Inside the Same Transaction

Code added inside the callback after computing `next`:

```java
String markerKey =
        "transfer::" + tenantId + "::" + transferId;

cluster.transactions().run(ctx -> {
    TransactionGetResult source =
            ctx.get(accounts, sourceKey);
    TransactionGetResult target =
            ctx.get(accounts, targetKey);

    JsonObject from = source.contentAsObject();
    JsonObject to = target.contentAsObject();

    // Validate tenant, status, and balance inside the attempt.
    NewBalances next = calculate(
            from.getLong("rewardPoints"),
            to.getLong("rewardPoints"),
            amount);

    JsonObject marker = JsonObject.create()
            .put("transferId", transferId)
            .put("tenantId", tenantId)
            .put("sourceKey", sourceKey)
            .put("targetKey", targetKey)
            .put("amount", amount)
            .put("sourceBalanceAfter", next.source())
            .put("targetBalanceAfter", next.target())
            .put("status", "APPLIED");

    ctx.insert(transfers, markerKey, marker);
    ctx.replace(source,
            from.put("rewardPoints", next.source()));
    ctx.replace(target,
            to.put("rewardPoints", next.target()));
});
```

This snippet illustrates **every critical mutation going through `ctx`**. It assumes `cluster`, `accounts`, `transfers`, and normalized command variables exist.

If the marker key already exists, **insert-only** must never overwrite it. The transaction containing the duplicate-write attempt must be classified/aborted per SDK outcome, and the service then inspects the marker to distinguish **same command already completed** from **ID reused with wrong payload**.

### 11.2. Why Not Use `exists` Followed by `upsert`?

```java
if (!transfers.exists(markerKey).exists()) {
    transfers.upsert(markerKey, marker);
}
```

There is a **time-of-check-to-time-of-use (TOCTOU)** window: two requests can both see the key absent. `upsert` can also overwrite an old marker.

**Uniqueness must be enforced at mutation time**: use `ctx.insert`/a transaction-supported guard mechanism.

### 11.3. Markers Do Not Automatically Create Global Exactly-Once

A marker prevents **one command from applying twice within the application's keyspace/rules** when all writers obey it. It does not guarantee:

- Another service bypassing the marker will not mutate balances.
- Emails or brokers deliver strictly once.
- The marker stays forever if the app attaches a TTL.
- A key reused by a client with a different payload will be accepted.
- Every ambiguous outcome can be classified instantaneously.

To guarantee protection, **all writers must adhere to the same idempotency contract**.

## 12. Reconciling Duplicates or Ambiguous Commits

After a failed attempt, **never assume** all mutations rolled back. Especially when errors happen near commit, outcome verification may be required.

Design an API checking `transferId`:

```text
GET /transfers/T9001

COMMITTED / APPLIED:
    marker confirmed and payload matches
    -> return stored receipt, do not re-transfer

CONFLICT:
    same ID yet different payload
    -> reject; do not overwrite

UNKNOWN / IN_PROGRESS:
    outcome not yet conclusive
    -> report verification pending or bounded status-check retry

REJECTED:
    business condition invalid
    -> do not blindly retry old operation
```

### 12.1. Marker Absence Is Not Always Proof of Non-Execution

If the previous transaction **is still committing or cleanup has not finished**, reading the marker once and finding it missing **is not sufficient** to assert the transfer never ran. Classify status using **the SDK outcome and corresponding read/reconciliation logic**, waiting/re-reading with bounds if needed.

On the other hand, if a transaction is confirmed aborted, an absent marker is the expected result; the app may permit a fresh attempt **with the same `transferId`** per business policy.

### 12.2. Match Payloads Before Returning Duplicate Success

Never return "already transferred" solely because the marker key exists:

```text
T9001, A101 -> A102, 40 points  (original request)
T9001, A101 -> A103, 80 points  (resent request with different content)
```

Both payloads share a `transferId` yet carry different intents. Compare tenant, source, target, amount, and policy version; you can store a **canonical payload hash** for comparison, though it does not replace authorization checks.

## 13. Ambiguous Commits: Why Timeouts Do Not Equal Rollback

A dangerous scenario:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as App
    participant D as Couchbase
    C->>A: POST /transfers (T9001)
    A->>D: run(ctx -> ...)
    D-->>D: Transaction may commit
    Note over A,D: Connection lost / acknowledgment dropped
    A-->>C: Timeout or UNKNOWN result
    C->>A: Retry same T9001
    A->>D: Look up / reconcile marker T9001
    D-->>A: Outcome determined
    A-->>C: Prior receipt or safe continuation
```

When the SDK reports an error indicating an uncertain commit outcome, **never fix it by calling `transfer(...)` again with a new ID**. The earlier transaction may have committed both mutations; blind retries can deduct/credit a second time.

### 13.1. Error Categories to Distinguish

- **Business rejection:** insufficient points, wrong tenant, locked account → never retry as transient.
- **Retryable conflict:** SDK may retry the attempt with a safe callback.
- **Transaction failed/expired:** check exact exception type and outcome per SDK version.
- **Ambiguous commit:** unknown whether commit succeeded → move to reconciliation.
- **Infrastructure misconfiguration:** RBAC/ATR, timeouts, SDK incompatibility, missing indexes → fix config, never retry infinitely.
- **Duplicate marker:** look up record and compare payloads before concluding.

Java SDK error/exception types vary across versions. Never match by searching for vague strings in `ex.getMessage()`; rely on **typed exceptions, metadata, and version-accurate contracts**.

## 14. Transactional Outbox: Controlling External Side Effects

After commit, a transfer command needs to send an email or publish an event. Never do that inside the callback. Instead, add an **outbox record** in the same transaction as the business mutations.

```mermaid
flowchart LR
    A["Transfer command T9001"] --> B["Couchbase transaction"]
    B --> C["Replace A101/A102"]
    B --> D["Insert transfer marker"]
    B --> E["Insert outbox event"]
    C --> F["Commit as one unit"]
    D --> F
    E --> F
    F --> G["Outbox dispatcher"]
    G --> H["Email / Kafka / HTTP consumer"]
    H --> I["Consumer deduplication"]
```

**Two distinct guarantees:**

1. **Transaction atomicity inside Couchbase:** balances, transfer marker, and outbox record commit together.
2. **Delivery semantics outside Couchbase:** the dispatcher reads records, sends externally, and marks them processed; external systems can receive duplicates, requiring **deduplication/idempotency**.

An outbox prevents business data from committing while the app crashes before writing the message **in the database**. It **does not automatically provide exactly-once delivery** to a broker or email provider.

## 15. Writing the Outbox Record Inside the Transaction Callback

Add document `outbox::tenant-a::transfer::T9001` into `loyalty.outbox`:

```json
{
  "eventId": "transfer-event::tenant-a::T9001",
  "aggregateType": "Transfer",
  "aggregateId": "T9001",
  "eventType": "TransferApplied",
  "tenantId": "tenant-a",
  "sourceKey": "account::tenant-a::A101",
  "targetKey": "account::tenant-a::A102",
  "amount": 40,
  "deliveryStatus": "PENDING"
}
```

Callback snippet covering the full **business commit unit**:

```java
cluster.transactions().run(ctx -> {
    TransactionGetResult from =
            ctx.get(accounts, command.sourceKey());
    TransactionGetResult to =
            ctx.get(accounts, command.targetKey());

    JsonObject fromBody = from.contentAsObject();
    JsonObject toBody = to.contentAsObject();

    validateTenantAndStatus(
            command, fromBody, toBody);

    NewBalances next = calculate(
            fromBody.getLong("rewardPoints"),
            toBody.getLong("rewardPoints"),
            command.amount());

    JsonObject transferMarker = buildTransferMarker(
            command, next);
    JsonObject event = buildTransferEvent(
            command, next);

    ctx.insert(transfers,
            transferKey(command), transferMarker);
    ctx.replace(from,
            fromBody.put("rewardPoints", next.source()));
    ctx.replace(to,
            toBody.put("rewardPoints", next.target()));
    ctx.insert(outbox,
            outboxKey(command), event);
});
```

This is a **structural example**: helpers `validateTenantAndStatus`, `buildTransferMarker`, `buildTransferEvent`, `transferKey`, and `outboxKey` must be implemented as pure/deterministic functions of `command`. The essential point is that **all mutations use `ctx`**.

### 15.1. Event IDs Must Be Stable

If `outboxKey` or `eventId` is randomly generated on each callback run, an attempt retry can produce inconsistent data/IDs. Derive them deterministically from the **stable `transferId`**.

### 15.2. Event Timing

Do not write "email sent" inside the event before the callback commits. The record saved inside the transaction represents **an intent or an applied business event**, while `deliveryStatus` is managed by the dispatcher along the delivery workflow.

### 15.3. Do Not Nest HTTP Requests Inside Transactions to Emit Events

Calling an external API inside the callback stretches the transaction across the network, increasing timeouts and conflicts. An outbox separates the **fast commit unit** from **independently retryable external communication**.

## 16. Outbox Dispatchers Still Require Idempotency

A typical dispatcher:

1. Finds `PENDING` records via SQL++/index or an appropriate polling/streaming mechanism.
2. Claims/leases the record with a **CAS/transaction condition** to avoid multiple workers emitting uncontrollably.
3. Sends the event to the broker/email provider with a stable **`eventId`/idempotency key**.
4. Upon acknowledgment, updates status to `DELIVERED`, timestamp, and attempt count.
5. If a crash happens between steps 3 and 4, the event may have reached its destination without the record being marked; the dispatcher will **re-send**.

### 16.1. No Cross-Network Exactly-Once from Outbox Alone

```text
Dispatcher:
    publish(event T9001) -> broker receives
    process crashes
    did not yet mark DELIVERED

Restart:
    sees PENDING
    publish(event T9001) again
```

Consumers should implement **`eventId`-based deduplication** and handle duplicates idempotently. Some brokers or providers offer built-in idempotency features; verify each service's contract.

### 16.2. Claims/Leases Must Guard Against Contention

Avoid:

```java
if (outboxRecord.isPending()) {
    send(outboxRecord);
}
```

Two dispatchers can both read `PENDING`. You can use `@Version` CAS/SDK CAS or a transactional claim workflow to limit concurrent processing, yet **claims do not replace consumer deduplication** because crashes can still happen after publishing.

### 16.3. SQL++ Index for the Outbox

Example:

```sql
CREATE INDEX ix_outbox_status_created
ON `appdata`.`loyalty`.`outbox` (
    deliveryStatus,
    createdAt
);
```

Dispatchers can query pending events, yet **index queries differ from KV key lookups**. Choose appropriate scan consistency, indexes, and pagination/ordering; never treat an index as a guarantee against duplicate events.

## 17. Email Side Effects: Post-Commit Alone Is Still Not Strictly Once

A simpler alternative to an outbox is **sending email after `run(...)` returns successfully**:

```java
cluster.transactions().run(ctx -> {
    // ctx.get/ctx.replace...
});

emailService.sendTransferReceipt(transferId);
```

This avoids sending emails **before confirmed commit** on the normal execution path. Yet gaps remain:

- App crashes after commit before sending email → **notification lost**.
- Email sent, HTTP client retries the same command → **may send again**.
- Email provider times out after accepting the request → delivery outcome unknown.

If critical notifications must support **controlled retries**, use an outbox + `eventId`/idempotency. If emails are best-effort convenience and loss is tolerable, simple post-commit sending may be an acceptable trade-off, provided its guarantees are clearly documented.

## 18. Payment Gateways: Never Charge Inside a Callback

Dangerous example:

```java
cluster.transactions().run(ctx -> {
    // Read accounts and stage mutations...
    paymentGateway.charge(cardToken, amount);
    // On retry, charge may execute multiple times.
});
```

Even if the SDK aborts all Couchbase mutations, the payment gateway does not automatically issue refunds.

For payment systems:

- Use a provider-supported **payment request ID/idempotency key**.
- Build workflows with explicit states: `PENDING`, `AUTHORIZED`, `CAPTURED`, `FAILED`, `NEEDS_RECONCILIATION`.
- Orchestrate via sagas/outbox or asynchronous states with compensation.
- Never claim a Couchbase transaction provides ACID across a payment gateway and the database.

**Key distinction:** a Couchbase transaction protects its Couchbase documents; compensation/payment reversal is a **distributed workflow rule** outside the transaction.

## 19. Spring Data `@Transactional` and Transaction Body Retries

Spring Data Couchbase integrates with Spring transactions in supporting API lines, typically using `CouchbaseCallbackTransactionManager` and bean name `couchbaseTransactionManager`. Service example:

```java
@Service
public class PointsService {

    private final AccountRepository repository;

    public PointsService(AccountRepository repository) {
        this.repository = repository;
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void transfer(TransferCommand command) {
        Account source = repository.findById(
                command.sourceKey()).orElseThrow();
        Account target = repository.findById(
                command.targetKey()).orElseThrow();

        // Validate tenant, status, amount inside transaction.
        // Recompute balances each time the body executes.
        // Save using operations with transaction support.
    }
}
```

Key points:

- The method must be invoked **through the Spring proxy**. `this.transfer(...)` or `new PointsService(...)` can bypass transaction advice.
- The manager must be the Couchbase manager matching the Repository/Template infrastructure.
- Used operations must **join the context and be version-supported**.
- Because callback integration may re-execute the business body, the method must be **side-effect-safe**.
- Do not assume `@Transactional` options like `noRollbackFor`, `REQUIRES_NEW`, or `SERIALIZABLE` are enforced identically to JPA.
- Forced-abort tests on real data matter far more than seeing the annotation in source code.

### 19.1. Do Not Send Emails Inside Transactional Services

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void transferAndEmail(TransferCommand command) {
    updateAccounts(command);
    emailService.sendReceipt(command.transferId());
}
```

If the method body retries or the transaction aborts, emails can be sent erroneously or repeatedly. Separate notifications from the boundary, ideally via an outbox when reliable delivery is required.

### 19.2. Choosing the Right Manager Alongside JPA

If the app uses both `JpaRepository` and `CouchbaseRepository`, `transactionManager = "couchbaseTransactionManager"` avoids picking the wrong manager. Even when selected properly, a JPA mutation inside the same method **does not automatically join the commit**. Never rely on one annotation for a joint transaction across Couchbase and PostgreSQL.

## 20. Repository/Template and SDK Callbacks: Which Parts Actually Retry?

Some Spring Data Couchbase integration lines allow supported Repository/Template operations to join an SDK transaction context. However, **never assume from sharing a cluster or lambda that every method is transactional**.

| Operation | Place Inside Transaction Callback? | Notes |
| --- | --- | --- |
| SDK `ctx.get/insert/replace/remove` | **Yes per SDK contract** | Use attempt context and results properly |
| Spring Repository `findById`/`save` | **Depends on integration/version** | Needs matching manager/context, abort test |
| Template `findById`/`replaceById` | **Depends on integration/version** | Check shared client factory/context |
| Derived queries, `@Query` | **Must verify SQL++ support** | Query path/indexes differ from KV |
| `saveAll`/bulk | **Do not infer atomicity** | Verify implementation and context |
| SDK `collection.upsert` | **Not by default** | Independent KV mutation |
| SDK `cluster.query` | **Not by default** | Query outside transaction context |
| Kafka publish, email, HTTP | **No** | External side effects outside Couchbase |

### 20.1. KV and SQL++ Paths Differ

`repository.findById(key)` typically uses KV by document key. Derived queries such as `findByTenantIdAndStatus` typically use SQL++/indexes and may have different transaction support. Retrying inside a service cannot fix missing indexes or unsuitable scan-consistency query results.

## 21. CAS/`@Version` and Conflicts: Retries Must Recompute from Fresh Data

Spring Data entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("loyalty")
@Collection("accounts")
public class Account {

    @Id
    private String id;

    private String tenantId;
    private long rewardPoints;
    private String status;

    @Version
    private Long version;

    public Account() {}

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public long getRewardPoints() { return rewardPoints; }
    public void setRewardPoints(long rewardPoints) {
        this.rewardPoints = rewardPoints;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
```

`@Version` carries **CAS metadata** per Spring Data Couchbase mapping. CAS is a token detecting whether a document changed; it **is not a `+1` business counter**, nor does it create multi-document transactions.

### 21.1. Retrying with a Stale Entity Is Wrong

```java
Account cached = repository.findById(sourceKey)
        .orElseThrow();

// Another request already modified source.
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        repository.save(cached);
        break;
    } catch (OptimisticLockingFailureException ex) {
        // Wrong: retrying the exact same object carrying stale CAS.
    }
}
```

Retries must **re-read the document**, re-verify business conditions, and recompute mutations. Never reuse a stale object or assume writing with an old CAS will eventually succeed.

### 21.2. CAS Does Not Automatically Prevent Duplicate Commands

Once transaction `T9001` commits, a fresh request with the same payload can read the **new CAS** and execute a valid second transfer. CAS only indicates the document changed, **not that command `T9001` was already processed**. Markers/idempotency solve that separate problem.

## 22. Why Time-Based Retries Can Alter Business Meaning

A callback might contain:

```java
Instant now = Instant.now();
UUID auditId = UUID.randomUUID();
double exchangeRate = remoteRates.getRate();
```

If values change across attempts:

- Different `now` → reservation deadlines or expiration timestamps can shift.
- Different `auditId` → events/records lose stable identifiers.
- Different external HTTP exchange rate → business calculation changes, adding external side effects/latency.
- External mutable state can shift outside transaction SDK control.

### 22.1. Selection Rules

- Values representing **command intent** (`transferId`, `amount`, `tenant`, request time) should be fixed before the callback.
- Values representing **Couchbase state that must remain valid** must be re-read/re-checked on each attempt.
- Values genuinely tied to **commit time** require dedicated rules; do not assume `Instant.now()` inside a callback is the commit timestamp.
- External side effects outside Couchbase belong in separate idempotent workflows.

### 22.2. Do Not Use Shared Mutable Holders for Attempt Results

```java
AtomicReference<TransferReceipt> receipt = new AtomicReference<>();

cluster.transactions().run(ctx -> {
    // ... compute and stage writes ...
    receipt.set(new TransferReceipt(...));
});

// Risk that this variable was populated in an aborted prior attempt.
```

Even if overwritten on retry, designs relying on mutable holders outside the callback risk confusing **attempt results** with **committed results**. Prefer saving receipts/markers inside the transaction and reading back once outcome is confirmed.

## 23. Reactive Transactions and Resubscription

In reactive Spring Data Couchbase, a service can return `Mono`/`Flux` and use `CouchbaseTransactionalOperator` for a transaction scope:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import org.springframework.data.couchbase.transaction.CouchbaseTransactionalOperator;
import reactor.core.publisher.Mono;

public Mono<Account> suspend(
        CouchbaseTransactionalOperator operator,
        ReactiveCouchbaseTemplate template,
        String key) {

    return operator.execute(status ->
            template.findById(Account.class)
                    .one(key)
                    .switchIfEmpty(Mono.error(
                            new IllegalArgumentException(
                                    "Account not found")))
                    .flatMap(account -> {
                        account.setStatus("SUSPENDED");
                        return template.replaceById(Account.class)
                                .one(account);
                    }))
            .single();
}
```

This example shows **operator scope on a Publisher**, assuming `execute`, `replaceById`, and transaction support match your Spring Data Couchbase version.

### 23.1. Reactive Retries Can Re-Run the Entire Transaction

```java
return transferReactive(command)
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(100)));
```

This **illustrates syntax, not a safe default policy**. `retryWhen` typically resubscribes to **the entire source publisher** on `onError`. If the prior transaction committed yet the final signal dropped or an error was misclassified, resubscribing can transfer points **a second time**.

Require `transferId`/idempotency and **error-type filtering** before retrying.

### 23.2. Do Not Manually `subscribe()` Mutations Inside the Callback

```java
return operator.execute(status -> {
    template.replaceById(Account.class)
            .one(source)
            .subscribe(); // Not inside main pipeline.

    return template.replaceById(Account.class)
            .one(target);
});
```

`subscribe()` creates an independent execution branch. The operator may fail to track that branch's completion/context. Never treat both mutations as sharing one commit.

Chain sequentially instead:

```java
return operator.execute(status ->
        template.replaceById(Account.class)
                .one(source)
                .then(Mono.defer(() ->
                        template.replaceById(Account.class)
                                .one(target))));
```

### 23.3. Cancellation Does Not Mean Confirmed Rollback

An HTTP client closing the connection or Reactor `timeout` can cancel upstream. Never infer from that that the transaction did not commit. For transfer endpoints, return **`transferId`** and offer a status-lookup path when callers miss the final response.

## 24. Do Not Turn `onErrorResume` into Error Swallowing After Mutation

Dangerous pattern:

```java
return operator.execute(status ->
        updateSource()
                .then(updateTarget())
                .onErrorResume(ex -> {
                    log.warn("Failed", ex);
                    return Mono.just(fakeSuccess);
                }));
```

If the second mutation fails yet the callback turns it into a success item, the transaction manager may miss the error signal. Depending on the SDK error, the attempt may already be marked failed, yet **never build invariants on ambiguous behavior**.

### 24.1. Log While Preserving the Error Signal

```java
return operator.execute(status ->
        updateSource()
                .then(updateTarget())
                .doOnError(ex ->
                        log.warn("Mutation failed", ex)));
```

`doOnError` lets you observe errors without converting them to success. Classify business vs. infrastructure errors **outside the transaction boundary** per contract.

### 24.2. `onErrorResume` Can Still Be Valid at the Outer Layer

Once the transaction outcome is determined, a controller can map business rejections to HTTP 409, or ambiguous commits to a pending-check status. That differs from **swallowing mutation errors inside the callback** to keep committing.

## 25. TTL and Retention Duration of Idempotency Markers

A properly designed marker deleted too early can still allow duplicates:

```text
T9001 committed at 10:00
Marker T9001 has 5-minute TTL
Client/broker retries at 10:07
Marker has expired
New transaction may process T9001 again
```

### 25.1. Retention Policy Must Exceed Retry Windows

Choose marker retention based on:

- How long clients are allowed to retry.
- Message broker redelivery duration.
- Ambiguous commit reconciliation windows.
- Business dispute/traceability periods.
- Audit/compliance and storage requirements.

Never pick a few minutes of TTL for an idempotency marker if clients may retry hours or days later.

### 25.2. TTL Does Not Automatically Emit Side Effects

A reservation expiring via TTL **does not automatically generate an outbox event** or decrement another quota document. If expiration must trigger business effects, build a dedicated expiration/reconciliation workflow with its own idempotency rules.

### 25.3. Do Not Confuse Transaction Timeout with Document TTL

- **Transaction expiration/timeout:** limit on transaction lifetime.
- **Document TTL:** when a document expires.
- **Outbox retry interval/lease TTL:** coordinates message delivery.
- **Idempotency retention:** duplicate-prevention window.

These four durations solve four distinct concerns.

## 26. SQL++ Queries for Markers/Outbox and Scan Consistency

Lookups for markers by `transferId` should prefer **key-based KV lookups** when the exact key is known. This requires no secondary index.

For a dispatcher polling `PENDING` outbox records:

```sql
SELECT META(e).id AS documentKey,
       e.eventId,
       e.eventType,
       e.deliveryStatus,
       e.createdAt
FROM `appdata`.`loyalty`.`outbox` AS e
WHERE e.deliveryStatus = "PENDING"
ORDER BY e.createdAt
LIMIT 100;
```

Suitable index:

```sql
CREATE INDEX ix_outbox_pending_created
ON `appdata`.`loyalty`.`outbox` (
    deliveryStatus,
    createdAt
);
```

Things to remember:

- Query/Index Services and indexes on the exact collection remain required.
- SQL++ indexes can have update lag; choose appropriate scan consistency and polling intervals.
- `REQUEST_PLUS` waits for indexes per query semantics; **it does not create transactions or exactly-once event delivery**.
- Two dispatchers reading the same `PENDING` page may need **CAS/lease claims** to reduce duplicates.
- Claims and delivery statuses do not replace **consumer dedupe**.

### 26.1. In-Transaction Queries Use a Different API

If a use case makes decisions from SQL++ inside a transaction, use the **transaction query API** supported by your SDK/Spring Data version (e.g., `ctx.query(...)` in the SDK), never regular `cluster.query(...)` assuming it shares the context.

## 27. Isolation and Write Skew Are Not Solved by Callback Retries Alone

Suppose a tenant has a quota of 100 reservations and currently holds 99. Two requests run concurrently:

```text
A: COUNT ACTIVE = 99
B: COUNT ACTIVE = 99
A: INSERT reservation::A
B: INSERT reservation::B
```

Writing two separate keys after checking a predicate may allow transaction isolation under current contracts to **leave the full invariant unprotected** relative to developer expectations. Callback retries do not create predicate locks or serializable isolation.

### 27.1. Guard Document as a Shared Conflict Point

Inside the same transaction:

```text
ctx.get(quota::tenant-a)
check occupied < limit
ctx.replace(quota::tenant-a, occupied + 1)
ctx.insert(reservation::<id>, body)
```

Two requests for the same tenant must contend on `quota::tenant-a`. When the callback retries, re-read the guard and re-check the condition. If the quota is full on the fresh attempt, reject—**never reuse `COUNT=99` from an earlier attempt**.

This clearly shows how **modeling the business invariant** matters even more than SDK retry counts.

## 28. Observability: Counting Attempts vs. Counting Business Commits

A transaction dashboard should separate metrics:

| Metric | Where to Count | Meaning |
| --- | --- | --- |
| `transaction_attempts_total` | When an attempt begins per reliable signal | Total attempts; may exceed commits |
| `transaction_conflicts_total` | Classified conflict errors | Contention level on documents |
| `transaction_aborts_total` | When abort is confirmed | Transactions that did not commit |
| `transaction_unknown_total` | When outcome is inconclusive | Requires reconciliation |
| `transfers_committed_total` | When business outcome is confirmed | Never count by callback executions |
| `transfer_duplicates_total` | Same-payload duplicates | Indicates client/broker retries |
| `transfer_key_conflicts_total` | Same ID with different payload | Client bug or misuse |
| `outbox_pending` | Outbox state | Backlog awaiting dispatch |
| `outbox_delivery_attempts_total` | Every publish attempt | May exceed unique event count |
| `outbox_delivery_duplicates_total` | Observed at consumer/dispatcher | Deduplication health |
| `transfer_reconciliation_age` | Prolonged `UNKNOWN` outcomes | Operational risk |

### 28.1. Do Not Emit "Committed" Metrics from the Callback

```java
cluster.transactions().run(ctx -> {
    // ...
    metrics.incrementCommitted(); // Wrong placement.
});
```

Callbacks can run multiple times or abort. Place commit metrics after **confirmed outcome** and deduplicate by `transferId` if exact business metrics are needed.

### 28.2. Log Enough to Investigate Without Exposing Data

Log `transferId`, error codes, outcome categories, attempt counts, and durations per security policy. Never log passwords, card tokens, full account bodies, or unnecessary PII.

## 29. Most Important Test: Abort After the First Mutation

On test Couchbase, prepare:

```text
A101 = 150
A102 = 50
```

Test-only SDK helper:

```java
public void subtractThenFailForTest(
        Cluster cluster,
        Collection accounts,
        String sourceKey) {

    cluster.transactions().run(ctx -> {
        TransactionGetResult source =
                ctx.get(accounts, sourceKey);

        JsonObject body = source.contentAsObject();
        long before = body.getLong("rewardPoints");

        ctx.replace(source,
                body.put("rewardPoints", before - 40));

        throw new IllegalStateException(
                "FORCED_ABORT_TEST_ONLY");
    });
}
```

JUnit 5 test:

```java
@Test
void abortDoesNotLeavePartialBalance() {
    assertThrows(RuntimeException.class,
            () -> subtractThenFailForTest(
                    cluster,
                    accounts,
                    "account::tenant-a::A101"));

    long a = accounts.get(
            "account::tenant-a::A101")
            .contentAsObject()
            .getLong("rewardPoints");

    long b = accounts.get(
            "account::tenant-a::A102")
            .contentAsObject()
            .getLong("rewardPoints");

    assertEquals(150L, a);
    assertEquals(50L, b);
}
```

**Goal:** prove the first mutation was staged inside the transaction and was not committed when the callback aborted. This test **does not yet prove idempotency**; write separate tests as in Section 30.

Never use a network failure during commit as a rollback test, because it can produce an **ambiguous commit**.

## 30. Testing Duplicate Handling: Same `transferId` Must Apply Only Once

Fixture:

```text
A101 = 150
A102 = 50
Transfer marker T9001 does not yet exist
```

Test plan:

1. Call `transfer(T9001, A101, A102, 40)`.
2. Verify **A101 = 110**, **A102 = 90**, marker `T9001` exists, and payload matches.
3. Resend **the same `T9001` command**.
4. Service detects the already-applied record and **returns the prior outcome** (or classifies valid duplicate per API).
5. Re-read both balances: **still 110/90**.
6. Resend `T9001` with a different target or amount; service **rejects payload conflict**.
7. Verify no additional outbox event was created for the same `transferId`.

### 30.1. Do Not Test Only Sequentially

Two requests may arrive concurrently with the same `transferId`:

```text
Request A ----> T9001
Request B ----> T9001
```

Both must not apply independently. An insert-only marker inside the transaction creates a contention point; if one request hits a duplicate/in-flight error, it must **reconcile**, never re-run as a fresh request with a new `transferId`.

### 30.2. Testing Client-Layer Retries

Simulate the client missing the first response even though the database committed, then resending the same `transferId`. This test matters more than merely forcing a pre-commit exception, because it catches **double business execution** even when each individual transaction is atomic.

## 31. Testing the Outbox: No Lost Events and Tolerating Redelivery

### 31.1. Transaction Abort

If the points transfer transaction aborts:

- A101/A102 remain unchanged.
- The transfer marker is not committed.
- That transfer's outbox record is not committed.

### 31.2. Transaction Commit

If the commit is confirmed:

- Both accounts reflect the new balances.
- Marker `T9001` exists.
- Outbox event `T9001` is in `PENDING` status.
- The dispatcher can pick up the event to send.

### 31.3. Crash After Publish Before Marking Delivered

Simulate:

1. Dispatcher publishes event `T9001` to the consumer.
2. Consumer processes and records the event.
3. Dispatcher crashes before marking `DELIVERED`.
4. Dispatcher restarts and publishes the same `eventId`.
5. Consumer **detects the duplicate `eventId` and does not apply side effects twice**.

This proves outbox + dedupe yields retry-safe delivery. Never conclude a broker/email system provides exactly-once solely from a happy-path test.

## 32. Controlled Testing of Callback Retries

A good test should prove the callback body is **safe when executed across multiple attempts**, without depending on flaky timing luck.

Testing options:

- Run two transactions updating **the same hot key** on a test cluster to observe conflicts/retries within resource limits.
- Use an **injected transaction-runner adapter** to unit-test invoking the callback twice with controlled mock inputs; this only verifies purity of business logic, **not SDK integration**.
- In integration tests, record attempt counts **strictly as observational telemetry**, never as commit counts.
- Inject an error after `ctx.replace` in a separate test to verify abort.
- Verify all business IDs and outbox keys **remain identical across attempts**.

**Never assume an API exists to force "retry exactly once" across every SDK version.** Use version-supported mechanisms or controlled concurrency tests, without touching production transaction metadata.

## 33. Distinguishing Three Test Types

| Test Type | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| **Pure-function unit test** | Calculations are accurate, repeatable, side-effect-free | Does not prove Couchbase commit/abort |
| **Forced-abort integration test** | Operation path in context does not partially commit | Does not prove duplicate requests will not apply twice |
| **Idempotency integration test** | Same `transferId` creates no duplicate mutations/outbox | Does not prove external consumers avoid duplicate deliveries |
| **Dispatcher/consumer test** | `eventId` dedupe, crash/retry | Does not by itself prove all DB mutations commit together |
| **Concurrency/ambiguous-commit test** | Invariants under contention/lost responses | Cannot be inferred from single-threaded unit tests |

A trustworthy test suite needs **multiple forms of evidence**. Relying solely on `assertThrows(...)` or `verifyComplete()` without re-reading persisted data can miss partial commits.

## 34. Common Errors and Diagnostics

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Email sent twice while transfer committed once | Email inside retryable callback or client retry | Outbox + `eventId`, consumer dedupe |
| Balances transferred twice despite transaction | Retried command with new `transferId`/no marker | Stable idempotency marker |
| Callback logs "success" multiple times | Attempt retries | Separate attempt logs from confirmed commits |
| SDK KV `upsert` still writes on transaction abort | Out-of-`ctx` operation | Use transaction-aware APIs |
| Duplicate marker treated as success for different payload | Missing payload comparison | Validate canonical payload |
| Marker expires before client retry | TTL/retention too short | Align marker retention with retry windows |
| Marker not found right after timeout | Outcome still committing/unclear | Bounded reconciliation, avoid hasty conclusions |
| `retryWhen` transfers an extra time | Resubscribe after ambiguous commit | Classify errors and add idempotency |
| `onErrorResume` returns fake success | Swallowing errors inside callback | Preserve error signal, handle outside scope |
| Child `subscribe()` still writes after abort | Publisher detached from operator | Return a single composed Publisher |
| Callback uses stale balance | Cached object/state outside attempt | `ctx.get` and recompute in every attempt |
| Repeated CAS conflicts | Retrying with stale `@Version` entity | Reload and recompute |
| Notification lost after commit | Direct post-commit send, app crashes beforehand | Transactional outbox |
| Outbox event published twice | Crash after publish before marking delivered | Consumer dedupe |
| Two dispatchers send the same event | Missing claim/lease/CAS | Conditional claim + dedupe |
| Transaction fails on metadata/ATR | Wrong RBAC or cluster config | Check permissions and transaction settings |
| Outbox query slow/misses events | Indexes/scan consistency, pagination | Appropriate index/polling |
| Slow transactions, high conflicts | Callback contains HTTP calls, huge read/write set, hot key | Keep transactions short, remove external side effects |
| Client times out yet points changed | Commit succeeded, acknowledgment lost | Return `UNKNOWN` and look up `transferId` |
| Reservation TTL skews quota | Expiry does not update guard | Expiration workflow/reconciliation |

## 35. Safe Transaction Body Design Checklist

### 35.1. Before the Transaction

- [ ] Have a **stable `requestId`/`transferId`** per business intent.
- [ ] Authenticate/authorize tenant; select keyspaces from trusted config.
- [ ] Explicitly identify documents that must commit together.
- [ ] Define the **duplicate contract**: same ID/payload vs. same ID/different payload.
- [ ] Have an `UNKNOWN` reconciliation path when responses drop.
- [ ] Never plan to charge payments or send emails directly inside the callback.

### 35.2. Inside the Transaction Callback

- [ ] Every mutation requiring atomicity uses **supported `ctx`/transaction-aware operations**.
- [ ] Conditions on Couchbase data are re-read/re-checked **in each attempt**.
- [ ] Pure computations; never mutate shared state or generate new IDs per attempt.
- [ ] Insert-only transfer marker uses a stable key.
- [ ] Outbox event (if needed) commits alongside business mutations.
- [ ] Zero independent HTTP/broker/email/JPA calls.
- [ ] Never swallow errors to manufacture fake success.
- [ ] Reasonable time limits and read/write set sizes.

### 35.3. After the Transaction

- [ ] Emit **COMMITTED** only upon contract-confirmed outcome.
- [ ] Classify exceptions; route ambiguous commits to reconciliation.
- [ ] Compare duplicate marker payloads before returning old receipts.
- [ ] Outbox dispatcher uses retries/claims and consumer dedupe.
- [ ] Increment "committed" metrics strictly on **business outcomes**, never attempt counts.
- [ ] Marker retention covers retry and audit windows.
- [ ] Integration tests exist for aborts, duplicates, concurrency, and crash-after-publish.

## 36. Hands-On Exercises

Prepare a test Couchbase instance with `appdata.loyalty.accounts`, `loyalty.transfers`, and `loyalty.outbox`; fixture A101 = 150, A102 = 50.

**Exercise 1 — Identify Retry Layers.** Diagram the three layers: SDK attempt, application retry, and client redelivery. Point out which layer re-invokes the lambda and which sends a new command.

**Exercise 2 — Pure Calculation.** Write a `calculate` function from balances and amount, testing insufficient points, overflow, and negative inputs; verify zero side effects.

**Exercise 3 — SDK Transaction.** Write `ctx.get`/`ctx.replace` transferring 40 points; test happy path 110/90.

**Exercise 4 — Forced Abort.** Throw after the first `ctx.replace`, re-read accounts, and verify 150/50.

**Exercise 5 — Audit Inside Callback.** Intentionally add a "commit" counter/log inside the callback, simulate multiple callback invocations in a unit test, and explain why the count is wrong.

**Exercise 6 — Stable `transferId`.** Issue `T9001` outside the callback and implement the `ctx.insert` marker inside the same transaction.

**Exercise 7 — Sequential Duplicates.** Send `T9001` twice with the same payload; verify balances transfer only once.

**Exercise 8 — Duplicate Conflict.** Resend `T9001` with a different target or amount; service rejects instead of returning a mismatched receipt.

**Exercise 9 — Concurrent Duplicates.** Two concurrent requests with the same `transferId`; only one intent applies, while the other reconciles.

**Exercise 10 — Ambiguous Commit.** Design the API to return `UNKNOWN` when acknowledgment drops, then look up the marker; never retry with a new ID.

**Exercise 11 — Outbox.** Insert an outbox event in the same transaction; forced abort must prevent the uncommitted event from taking effect.

**Exercise 12 — Dispatcher Crash.** Publish an event and crash before marking delivered; demonstrate consumer deduplication by `eventId`.

**Exercise 13 — Reactive Retry.** Build a `CouchbaseTransactionalOperator` pipeline, add outer `retryWhen`, and analyze why it is safe only after adding idempotency.

**Exercise 14 — Self-Subscribe.** Write a broken pipeline that calls `subscribe()` inside the callback, then fix it with `flatMap`/`then`.

**Exercise 15 — CAS Conflict.** Two requests update one account with `@Version`; upon conflict, re-read before computing.

**Exercise 16 — TTL.** Pick marker retention based on HTTP and broker retry windows; demonstrate how too short a TTL re-introduces duplicates.

**Exercise 17 — SQL++.** Create an outbox status/createdAt index; compare polling queries with KV lookup by `transferId`.

**Exercise 18 — Metrics.** Design a dashboard separating attempts, committed transfers, duplicates, aborts, `UNKNOWN`, and outbox backlog.

**Exercise 19 — Quota Business Rule.** Use a guard document updated inside the transaction, re-checked on every retry; never rely on pre-callback `COUNT`.

**Exercise 20 — Architecture Review.** Explicitly state which guarantees come from Couchbase transactions, which come from idempotency/outbox/consumers, and when sagas are needed.

Practice only on a resettable test cluster; never inject faults, delete ATR/transaction metadata, or generate heavy contention in production.

## 37. Self-Check Questions

1. Why must an SDK transaction callback never be assumed to run only once?
2. How does an attempt retry differ from an HTTP request retry?
3. Why might an already-committed transaction be retried by a client?
4. If two transactions are each atomic yet apply the same command twice, is the business outcome still valid?
5. Why can `log.info("committed")` inside a callback be inaccurate?
6. Which computations are safe to re-run across attempts?
7. When must accounts be re-read in a fresh callback attempt?
8. Why should you not generate `UUID.randomUUID()` as `transferId` inside each attempt?
9. How do `ctx.replace` and `collection.upsert` inside the same lambda differ?
10. How does `ctx.insert` differ from `upsert` when creating a marker?
11. Why is `existsById` followed by `save` insufficient to protect uniqueness?
12. When a marker key matches, why must you still compare payloads?
13. If a marker is not visible immediately after a timeout, can you conclude the transaction did not commit?
14. Using what data can ambiguous commits be handled safely?
15. Why can sending emails inside a callback produce false notifications?
16. What failure gaps remain when sending emails directly after `run` succeeds?
17. What problem does a transactional outbox solve?
18. Why does a transactional outbox not automatically guarantee exactly-once delivery to a broker?
19. When a dispatcher crashes after publishing yet before marking delivered, what happens?
20. By what key should consumers deduplicate?
21. Does `@Version`/CAS replace `transferId`?
22. Why is retrying an entity with stale CAS unhelpful?
23. How much of a reactive pipeline can `retryWhen` re-execute?
24. Why should you not call `subscribe()` manually on a mutation branch inside a transaction operator?
25. Why is `onErrorResume` returning fake success inside a callback dangerous?
26. Why must a marker's document TTL align with real retry windows?
27. Does SQL++ `REQUEST_PLUS` create transactions or guarantee once-only event delivery?
28. Do outbox claims/leases completely eliminate duplicate publishes?
29. When do you need a saga instead of forcing every side effect into a Couchbase transaction?
30. Which two distinct properties do forced-abort tests and duplicate-request tests prove?
31. How do callback retries affect attempt vs. commit metrics?
32. Why must callbacks avoid calling HTTP payment gateways?
33. How do you prevent write skew in a quota using multiple reservation keys?
34. Which outcome states must be classified before deciding to retry?
35. What minimum evidence is required before claiming a workflow "never transfers points twice"?

## 38. Key Takeaways

**A Couchbase transaction body can be re-executed.** When writing `cluster.transactions().run(ctx -> ...)`, re-read required state, re-check invariants, and recompute mutations on each attempt; use `ctx.get`/`ctx.insert`/`ctx.replace`/`ctx.remove` in the proper context, keeping out regular SDK KV calls and external side effects.

**An atomic transaction does not equal an exactly-once business operation.** To prevent a command from applying twice after timeouts or client retries, use a **stable `transferId`**, an **insert-only marker in the same transaction**, **payload matching**, and **`UNKNOWN` outcome reconciliation** before retrying. Reactively, `retryWhen`/resubscribe is also a path that re-runs the whole workflow and needs the same idempotency policy.

**Emails, payments, and message deliveries do not roll back with Couchbase.** When reliable event emission is needed, write a **transactional outbox** in the same commit and dispatch afterward, tolerating redelivery and deduplicating by `eventId` at the consumer. Separate attempts, commits, deliveries, and business outcomes in logs and metrics.

Finally, rely only on guarantees **verified on your exact version stack and keyspaces** via integration tests: commits, forced aborts, sequential/concurrent duplicates, conflicts, ambiguous commits, and publish–ack crashes. That is the foundation for Spring Data Couchbase transactions that are both consistent and safe to operate.
