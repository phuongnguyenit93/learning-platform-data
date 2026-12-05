# Deterministic-Outcome and Ambiguous Timeouts in Spring Data Couchbase

> **Goal:** Distinguish `UnambiguousTimeoutException` from `AmbiguousTimeoutException` in the Couchbase Java SDK; understand the boundaries between "request sent", "server may have executed", "ACK received", and "durability achieved"; handle timeouts properly across Spring Data Repositories, `CouchbaseTemplate`, the KV SDK, SQL++ queries, transactions, and reactive APIs; and design retries, idempotency, CAS, outcome reconciliation, and metrics **without duplicating side effects**.

In the **SPRING_DATA_COUCHBASE** module, the data access layer relies on document mapping, Repositories, `CouchbaseTemplate`, and SQL++ to operate on buckets/scopes/collections; CAS, TTL, indexes, durability, transactions, and reactive APIs enable consistent, operable systems. In such systems, **a timeout is a client-observed symptom and does not by itself prove the operation failed on Couchbase Server**.

For example: an Order creation API sends `insert("order::O-101", body)`. Couchbase may persist the document, yet the response packet is lost before Java receives it. If the service reports "order not created" and calls back with a different document ID, the system can create **two orders for a single button click**. Conversely, if the request never left for the server because DNS/endpoints were unavailable, the SDK knows for sure it did not succeed—yet retrying the whole business workflow still requires checking for external side effects outside Couchbase.

**This is the heart of this guide:** distinguish **confirmed unsuccessful outcome**, **unknown outcome**, and **confirmed successful outcome**. Never lump every timeout into one generic error sharing the same retry policy.

## 1. Three Outcome States the Application Must Understand

| State | Meaning within the scope of one request | Example | Default action |
| --- | --- | --- | --- |
| **Confirmed success** | SDK received a success response per API/durability contract | `insert` returns `MutationResult` | Record result; never repeat |
| **Confirmed not successful** | SDK has sufficient evidence the request **could not succeed** | `UnambiguousTimeoutException` | Conditional request retry may be considered within overall deadline |
| **Outcome unknown** | Insufficient evidence to know whether the mutation applied | `AmbiguousTimeoutException` or durability/transaction ambiguity | **Reconcile and check idempotency**; do not retry blindly |

The last two states may look identical to end users as "the server did not respond". Yet they are **not equivalent** for correctness.

### Distinguishing "unsuccessful" from "unknown"

`UnambiguousTimeoutException` signals that the SDK is **confident the operation did not succeed** within that request's scope—for instance, it could not dispatch the request or knew it failed before causing side effects. This **does not guarantee** that a larger multi-step business flow caused no side effects in external systems.

`AmbiguousTimeoutException` states that the request **may have reached the server and may have caused side effects**, yet the SDK lacks a definitive conclusion—such as a connection closing after the mutation was sent and before a response arrived.

Never interpret "ambiguous" as "half succeeded" or "definitely failed". It is a **client knowledge boundary** in a distributed system.

## 2. Diagram of Request, Response, and Connection Loss Points

```mermaid
sequenceDiagram
    participant App as Spring Service
    participant SDK as Java SDK
    participant CB as Couchbase Data Service
    App->>SDK: insert("order::O-101", body)
    Note over SDK: Encode, route, retry per policy
    SDK->>CB: KV INSERT request
    CB->>CB: May have persisted document
    CB--xSDK: Response lost / socket closed
    SDK-->>App: AmbiguousTimeoutException
    Note over App: Unknown whether INSERT succeeded
```

Here, the server **may** have stored the document. A subsequent read finding the document present is still not enough to conclude the initial `order::O-101` request created it if IDs or owners/payloads can be reused.

### Same timeout, different timing

```mermaid
flowchart TD
    A["Service sends request to Java SDK"] --> B{"Was the request dispatched?"}
    B -->|No, SDK has safe proof| C["Can conclude unsuccessful"]
    B -->|Yes or uncertain| D{"Server processed / ACKed?"}
    D -->|Success response received| E["Confirmed success"]
    D -->|Definite failure received| F["Known failure by error type"]
    D -->|No definite response| G["Possible ambiguous outcome"]
    C --> H["Conditional retry + deadline"]
    G --> I["Idempotency / reconciliation / pending"]
```

Simplified flow. The SDK may automatically retry errors deemed safe, and some non-timeout errors still carry uncertainty (such as `RequestCanceledException` when a connection closes mid-flight). **Never infer state solely from elapsed request duration**; examine exception type, request type, dispatch/retry context, and business contracts.

## 3. Java SDK Exception Classes to Know

Java SDK 3 places these under `com.couchbase.client.core.error`:

```java
import com.couchbase.client.core.error.TimeoutException;
import com.couchbase.client.core.error.UnambiguousTimeoutException;
import com.couchbase.client.core.error.AmbiguousTimeoutException;
import com.couchbase.client.core.error.CouchbaseException;
```

`TimeoutException` is the timeout base class; its two subclasses express **outcome certainty**. Applications can catch `TimeoutException` for metrics, yet **mutation paths must separate the two subclasses** before deciding on retries.

| Error | Outcome certainty | What must NOT be inferred |
| --- | --- | --- |
| `UnambiguousTimeoutException` | SDK knows the operation did not succeed | No side effects happened **anywhere in the workflow** |
| `AmbiguousTimeoutException` | SDK does not know whether the mutation succeeded | "Definitely not written" or "definitely written" |
| `RequestCanceledException` | Request canceled; cause/side-effect risk requires checking context | Every cancellation is safe to retry |
| `DurabilityAmbiguousException` | SyncWrite durability/commit outcome uncertain | Simply retry insert with another ID |
| `TransactionCommitAmbiguousException` | Transaction may have passed the commit point | The whole transaction definitely rolled back |
| `CasMismatchException` | Expected CAS no longer matches | Timeout or unknown-outcome failure |

Some exceptions do not inherit from `TimeoutException` (for example durability/transaction errors). Catching `TimeoutException` alone **does not cover all unknown outcomes**.

### SDK exceptions differ from Spring Data exceptions

Direct SDK path:

```java
Collection orders = cluster.bucket("commerce")
    .scope("sales")
    .collection("orders");
orders.insert("order::O-101", orderBody);
```

Spring Data path:

```java
Order persisted = orderRepository.save(order);
```

Spring Data may wrap/translate some exceptions into `org.springframework.dao.DataAccessException`. Outer exception types and `cause` vary by API/version; **do not assume Repositories always throw raw `AmbiguousTimeoutException` or translate all timeouts into one class**. Catching code must preserve the cause chain and classify at the adapter boundary.

## 4. Sample Dataset and APIs in an Ordering System

Suppose bucket `commerce`, scope `sales`, with collections `orders`, `inventory`, `idempotency`, and `outbox`. Illustrative access paths:

| Keyspace | Document ID | Purpose |
| --- | --- | --- |
| `commerce.sales.orders` | `order::O-101` | Sales order |
| `commerce.sales.inventory` | `stock::SKU-101` | Inventory stock |
| `commerce.sales.idempotency` | `idem::shop-a::REQ-101` | Tracks one order-creation intent |
| `commerce.sales.outbox` | `event::ORDER-101` | Event to publish without duplicates |

Order JSON:

```json
{
  "_class": "sales-order",
  "schemaVersion": 1,
  "orderId": "O-101",
  "tenantId": "shop-a",
  "requestId": "REQ-101",
  "sku": "SKU-101",
  "quantity": 2,
  "status": "CREATED",
  "createdAt": "2026-11-25T03:00:00Z"
}
```

Stock JSON:

```json
{
  "sku": "SKU-101",
  "available": 12,
  "reserved": 0
}
```

Values are synthetic examples, not executed production operations. Subsequent SDK snippets assume:

```java
import com.couchbase.client.java.Collection;

Collection orders = cluster.bucket("commerce")
    .scope("sales").collection("orders");
Collection inventory = cluster.bucket("commerce")
    .scope("sales").collection("inventory");
Collection idempotency = cluster.bucket("commerce")
    .scope("sales").collection("idempotency");
```

**Key scope matters:** document IDs are unique only **within a collection**. Two tenants can use the same request ID when keys include proper tenant namespacing and the server verifies tenant/owner/payload. Never accept client-supplied IDs without authorization checks.

## 5. SDK Request Idempotency Differs from Business Idempotency

An operation is **idempotent** when repeating the same request applies the effect no more than once per the operation's semantics. However, **two layers** must be kept distinct:

1. **SDK request idempotency:** whether the SDK knows a request type can be auto-retried after a transport fault.
2. **Business idempotency:** preventing the same business intent (place order / deduct stock / charge payment) from executing twice even when clients, proxies, or services retry.

The SDK is deliberately **conservative** on mutations: `get` and `exists` are treated as idempotent; mutating requests like `insert`, `replace`, and `upsert` may not be auto-retried after *dispatch* when a response is lost due to the risk of overwriting concurrent edits. Never assume from the name "upsert" that the SDK always retries safely.

### Operation table and default policies

| API | Effect | Does SDK normally treat as idempotent? | App behavior on timeout |
| --- | --- | --- | --- |
| KV `get(id)` | Read document | Yes | Bounded read retry on transient errors |
| KV `exists(id)` | Check key | Yes | Bounded read retry; never replaces authorization |
| KV `lookupIn(...)` | Read sub-fields | Yes | Bounded read retry; reveals nothing about other mutations |
| KV `insert(id, body)` | Create new key | Not by default after dispatch | Ambiguous → reconcile key/operation ID |
| KV `upsert(id, body)` | Create or replace body | Not by default after dispatch | Replays easily overwrite other writers |
| KV `replace(id, body, cas)` | CAS-guarded write | Not for blind retry | CAS conflict differs from ambiguous timeout |
| KV `remove(id)` | Delete key | Not by default | Replays may return not found; verify contract |
| KV `mutateIn(...)` | Edit sub-document | Depends on mutations | Lost response means op may have applied |
| Counter increment/decrement | Mutate value by delta | Unsafe for blind replay | Risks double increment/decrement |
| SQL++ `SELECT` | Read rows | Can declare `readonly(true)` | Budgeted retries with right consistency |
| SQL++ `UPDATE/INSERT/DELETE` | Query mutation | Not treated as read-only | Never repeat DML after timeout without reconciling |
| Multi-write transaction | Multiple ops with commit point | Per transaction protocol | Handle ambiguous commits specifically |

Do not treat this table as an immutable API contract across all SDK versions/options. In the Java SDK, `ErrorContext.idempotent` shows how the SDK **actually classified a request**; consult Javadocs and verify at runtime.

### "Identical values" can still cause lost updates

Two requests concurrently update a Product:

```text
T0: A reads price=100, stock=10
T1: A sends upsert Product(price=120, stock=10); response lost
T2: B updates stock=9 and saves
T3: A retries upsert with stale body (price=120, stock=10)
T4: Stock reverts to 10, wiping out B's update
```

Even when A resends the exact same payload, **business state has changed since the first attempt**. Hence "same-body" upserts are not genuinely idempotent when concurrent writers exist.

### A read-only Query must be declared explicitly

With the Java SDK:

```java
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.json.JsonObject;
import java.time.Duration;

String statement =
    "SELECT META(o).id AS documentId, o.status " +
    "FROM `commerce`.`sales`.`orders` AS o " +
    "WHERE o.tenantId = $tenant AND o.requestId = $requestId";

QueryResult result = cluster.query(
    statement,
    QueryOptions.queryOptions()
        .readonly(true)
        .parameters(JsonObject.create()
            .put("tenant", "shop-a")
            .put("requestId", "REQ-101"))
        .timeout(Duration.ofSeconds(5))
);
```

`readonly(true)` informs the SDK the query can be retried more flexibly and instructs the Query Service **to forbid mutations**. Never slap `readonly(true)` onto an `UPDATE` to "make it retryable"; the query engine rejects mutations in read-only mode.

When using Spring Data `@Query`, never assume a SQL++ `SELECT` automatically sets `readonly(true)` in the SDK; verify how your framework version configures `QueryOptions`. Where custom timeouts or scan consistency are needed, use supported Spring Data APIs or a dedicated SDK gateway with an explicit contract.

## 6. What Is a "Confirmed Unsuccessful Outcome"?

The SDK throws `UnambiguousTimeoutException` when it knows **the request could not succeed**—for instance, no node/endpoint was available to dispatch the request before the deadline expired.

```mermaid
sequenceDiagram
    participant App
    participant SDK
    participant CB as Couchbase
    App->>SDK: get("order::O-101")
    Note over SDK: Routing / waiting for endpoint
    Note over SDK: Deadline expired before dispatch succeeded
    SDK-->>App: UnambiguousTimeoutException
    Note over CB: App cannot infer another read's state
```

For read-only operations, timeouts are usually unambiguous because **the request causes no mutation side effects**, even if the read reached the server before the response was lost.

### Unambiguous does not mean "retry anytime"

Service example:

```text
1. Call payment provider and receive charge confirmation.
2. Call Couchbase insert Order; request throws UnambiguousTimeoutException.
3. Service retries the entire workflow from step 1.
```

The SDK confirmed Couchbase insert did not succeed, **yet payment in step 1 already succeeded**. Retrying the entire workflow can charge **twice** if the payment provider lacks idempotency. Design command-level idempotency end-to-end rather than basing retries solely on the final DB exception.

### Never confuse with `DocumentNotFoundException`

`UnambiguousTimeoutException` remains a **timeout/availability problem**, not proof that a document ID is absent. `DocumentNotFoundException` (SDK KV) or `Optional.empty()` (Repository) is a **completed lookup confirming absence**. Mapping both to HTTP `404` is wrong.

## 7. What Is an "Ambiguous Outcome"?

Consider a request:

```java
import com.couchbase.client.java.json.JsonObject;

JsonObject body = JsonObject.create()
    .put("orderId", "O-101")
    .put("requestId", "REQ-101")
    .put("tenantId", "shop-a")
    .put("status", "CREATED");

orders.insert("order::O-101", body);
```

If the client sends the mutation and loses the response, the SDK throws `AmbiguousTimeoutException`. Two server states match this signal:

- **Possibility A — mutation applied:** document `order::O-101` exists. Retrying with the **same ID** hits `DocumentExistsException`; retrying with a new ID creates a business duplicate.
- **Possibility B — mutation did not apply:** the document does not exist. A retry may be considered **after reconciliation**, within defined limits.

### Is a single `get` right after timeout conclusive?

Not always. If the server is finalizing a **durable write** or topology is shifting, a single read can observe **the pre-mutation value** while commit/rollback is still settling. TTLs, concurrent writers, failovers, replica lag, and permissions/keyspaces further complicate observation.

To reach a business conclusion, rely on **operation IDs**, durable operation records, commit/transaction states, and reconciliation windows. Without conclusive evidence, keep state as `UNKNOWN/PENDING_RECONCILIATION` instead of creating a second Order.

### Same ID, different payload or owner

Suppose `order::O-101` exists after a timeout. That alone does not prove `REQ-101` created it:

- The ID might be client-chosen and collide with another request.
- Another tenant may collide if keys lack tenant namespacing.
- The body might match a different request fingerprint or ID reuse.
- Another writer may have replaced the document after the mutation.

Always compare **`tenantId`, `requestId`, payload hash/operation identity**, and permissions—never rely solely on `exists(id) == true`.

## 8. Classifying SDK Timeouts in Java Code

```java
import com.couchbase.client.core.error.AmbiguousTimeoutException;
import com.couchbase.client.core.error.UnambiguousTimeoutException;
import com.couchbase.client.core.error.CouchbaseException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public final class OrderKvGateway {
    private final Collection orders;

    public OrderKvGateway(Collection orders) {
        this.orders = orders;
    }

    public void insertOnce(String key, JsonObject body) {
        try {
            orders.insert(key, body);
        } catch (AmbiguousTimeoutException ex) {
            throw new OutcomeUnknownException(
                "Order write outcome requires reconciliation", ex
            );
        } catch (UnambiguousTimeoutException ex) {
            throw new KnownWriteTimeoutException(
                "Order write did not complete", ex
            );
        } catch (CouchbaseException ex) {
            throw new OrderStorageException(
                "Order write failed", ex
            );
        }
    }
}
```

`OutcomeUnknownException`, `KnownWriteTimeoutException`, and `OrderStorageException` are **application-defined domain exceptions**, not SDK classes. This snippet illustrates **branching**; a complete implementation must also handle `DurabilityAmbiguousException`, `RequestCanceledException`, and business errors like `DocumentExistsException` ahead of generic catches.

**Catch order matters:** catch specific subclasses before `CouchbaseException`. Never write `catch (TimeoutException ex) { insertAgain(); }`, which conflates ambiguous and unambiguous timeouts.

## 9. Durability: Receiving a Mutation Does Not Mean Durability Was Met

Couchbase KV mutations can specify a **durability level** requiring the server to wait for replication/persistence before acknowledging success. Common levels:

| Durability level | Primary requirement | Trade-off |
| --- | --- | --- |
| `NONE` / no extra durability | ACK once active node records mutation per regular write contract | Faster, lower durability on node failure |
| `MAJORITY` | Mutation reaches majority of replicas in memory | Latency/availability depends on majority |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Reaches majority in memory plus persisted on active | Extra disk I/O wait |
| `PERSIST_TO_MAJORITY` | Persisted on majority | Highest durability, highest latency cost |

The Java SDK enum uses `DurabilityLevel.MAJORITY`, `DurabilityLevel.MAJORITY_AND_PERSIST_TO_ACTIVE`, and `DurabilityLevel.PERSIST_TO_MAJORITY`; `NONE` applies when no durability is requested. Support depends on bucket/replica configuration and Server version; some topologies cannot satisfy requested durability.

### Durable insert example

```java
import com.couchbase.client.java.durability.DurabilityLevel;
import com.couchbase.client.java.kv.InsertOptions;
import com.couchbase.client.java.kv.MutationResult;
import com.couchbase.client.java.json.JsonObject;
import java.time.Duration;

JsonObject body = JsonObject.create()
    .put("orderId", "O-102")
    .put("requestId", "REQ-102")
    .put("tenantId", "shop-a")
    .put("status", "CREATED");

MutationResult result = orders.insert(
    "order::O-102",
    body,
    InsertOptions.insertOptions()
        .durability(DurabilityLevel.MAJORITY)
        .timeout(Duration.ofSeconds(8))
);
```

When the SDK receives a success ACK, the application has proof the server satisfied the **requested durability level** per active configuration. If no ACK arrives due to a client timeout or ambiguous durability response, **never infer the write did not commit**.

### `DurabilityAmbiguousException`

The Java SDK defines:

```java
import com.couchbase.client.core.error.DurabilityAmbiguousException;
```

When a SyncWrite cannot conclude success/failure within the deadline or hits a topology shift, the SDK throws `DurabilityAmbiguousException`. This is a durability-specific **unknown outcome** signal—never treat it like `UnambiguousTimeoutException` just because timeouts are involved.

### Reading while a durable write is pending

On Couchbase Server, a durable write enters a **pending** phase before committing. While pending, another client reading the key may observe the **previously committed value**, while competing mutations hit a SyncWrite-in-progress error.

```mermaid
sequenceDiagram
    participant A as Writer A
    participant CB as Couchbase
    participant B as Reconciliation B
    A->>CB: REPLACE doc=NEW, durability=MAJORITY
    Note over CB: SyncWrite pending
    CB--xA: Response/timeout ambiguity
    B->>CB: GET doc
    CB-->>B: OLD committed body (possible)
    Note over B: Do not conclude A rolled back yet
    CB->>CB: Commit or abort per protocol
    B->>CB: GET / check operation record after settling
```

**Never treat a single `get` returning the old body as "proof" a prior durable write did not happen.** While pending or during failover/rebalance, run a time-bounded reconciliation workflow using proper evidence. If the reconciliation deadline expires without certainty, keep `UNKNOWN` and alert instead of firing a second mutation.

### Durable write timeout budgets differ from regular KV

The Java SDK uses `kvTimeout` by default for normal KV operations and `kvDurableTimeout` for KV mutations with enhanced durability. The server enforces its own **SyncWrite timeout**. Raising `kvTimeout` typically does not affect durable writes governed by `kvDurableTimeout`.

Remember that "sent to the server" and "reached majority/persistence" are two distinct milestones. Never use timeout settings to override business decisions about required durability levels.

## 10. CAS Conflicts Differ from Ambiguous Timeouts

CAS (Compare And Swap) is an opaque document version token. Spring Data `@Version` leverages CAS to prevent lost updates; Java SDK `replace` accepts an expected CAS.

```java
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.ReplaceOptions;
import com.couchbase.client.core.error.CasMismatchException;

GetResult old = inventory.get("stock::SKU-101");
var body = old.contentAsObject();
body.put("available", 10);

try {
    inventory.replace(
        "stock::SKU-101",
        body,
        ReplaceOptions.replaceOptions().cas(old.cas())
    );
} catch (CasMismatchException ex) {
    // Another writer modified the document before this replace.
}
```

`CasMismatchException` is a **confirmed version conflict**. Reload, re-check stock, permissions, and invariants, then decide whether to retry read-modify-write or return conflict; never mix it into the same catch logic as ambiguous timeouts.

### CAS is not a deduplication key

CAS answers: "is this document still at **the exact version I read**?" It **does not answer**:

- "Has request `REQ-101` already been executed?"
- "Were emails/events already sent for this order?"
- "Was payment already charged?"
- "Did a pending mutation commit after my `get`?"

Answering those requires **request IDs / idempotency records / transaction state / outboxes / reconciliation**. CAS alone never turns a non-idempotent mutation into a business-idempotent one.

### Writing stock deltas after a timeout

If the server processed `available = available - 2` and the response was lost, a retry applying **delta -2** reduces stock by 4 instead of 2. Even with CAS, if the retry reloads the updated stock and re-applies the delta without checking whether `requestId` completed, **it validly passes CAS while deducting stock twice**.

### Multi-document transactions

Deducting inventory and creating an Order across **two collections** is not atomic with two separate KV calls:

```text
1. inventory.replace() succeeds
2. orders.insert() hits ambiguous timeout
3. Service cannot tell if the whole workflow finished
```

Evaluate Couchbase distributed transactions or state-machine/outbox/compensation designs, keeping in mind **even transactions can encounter ambiguous commits**. Transactions provide atomicity across database mutations in the protocol; they do not make external calls (emails, payment APIs) part of the ACID transaction.

## 11. Transaction Timeouts and Commit Ambiguity

Couchbase Java SDK Transactions may retry the **transaction lambda** on certain conflicts or transient faults. Because the lambda can execute multiple times, never place non-idempotent side effects inside it without external protection.

```java
import com.couchbase.client.java.transactions.error.TransactionFailedException;
import com.couchbase.client.java.transactions.error.TransactionCommitAmbiguousException;
import com.couchbase.client.java.transactions.TransactionResult;

try {
    TransactionResult result = cluster.transactions().run(ctx -> {
        ctx.insert(orders, "order::O-103",
            JsonObject.create()
                .put("orderId", "O-103")
                .put("requestId", "REQ-103")
                .put("status", "CREATED"));
    });

    if (!result.unstagingComplete()) {
        // Commit point reached; cleanup/unstaging continues.
    }
} catch (TransactionCommitAmbiguousException ex) {
    // Transaction may have passed the commit point.
    // Reconcile via requestId/transaction state; NEVER blind-retry.
} catch (TransactionFailedException ex) {
    // Transaction did not reach commit point per SDK contract.
    // Inspect cause and decide whether business retry is safe.
}
```

`TransactionCommitAmbiguousException` means the SDK **could not determine whether the transaction passed its commit point** before expiring; cleanup may later finish committing or roll back. `TransactionFailedException`/`TransactionExpiredException` carry different semantics when the commit point was not reached (inspect root causes). **Never catch all transaction errors as "rolled back".**

### `unstagingComplete() == false` is not a failed transaction

If `transactions().run(...)` returns a successful `TransactionResult` with `unstagingComplete() == false`, the transaction reached its **commit point**, while unstaging of documents continues asynchronously. Transaction-aware readers observe protocol consistency; non-transactional readers might not immediately see all updated documents.

Do not re-run the transaction just because this flag is `false`. If workflows require non-transactional readers to see all changes immediately, follow the Transactions documentation for consistency checks.

### Side effects outside transaction lambdas

```java
// Keep out of lambdas that the SDK can retry:
paymentProvider.charge(card, amount);
emailSender.sendOrderConfirmation(order);
messageBroker.publish(orderCreated);
```

Use provider-supported operation IDs/idempotency keys and an **outbox** written inside the database transaction where appropriate, followed by a separate publisher with deduplication. An outbox works cleanly when the event record and business data commit atomically in the same transaction; writing an outbox outside the transaction leaves an inconsistency window.

## 12. Designing Idempotency Keys for Order Creation

A stable request ID should represent **one logical client intent**, not individual HTTP retries:

```text
POST /orders
Idempotency-Key: REQ-101
Authenticated tenant: shop-a

Payload:
  sku      = SKU-101
  quantity = 2
  address  = ADDRESS-7
```

When a response is lost, the client retries with the **same key**. The server looks up `shop-a` + `REQ-101` and returns the recorded outcome, reports pending, or rejects mismatched payloads.

### Illustrative idempotency record

Document key `idem::shop-a::REQ-101` in collection `idempotency`:

```json
{
  "tenantId": "shop-a",
  "requestId": "REQ-101",
  "operation": "CREATE_ORDER",
  "payloadFingerprint": "sha256:example-hash-of-canonical-request",
  "orderId": "O-101",
  "state": "PENDING",
  "startedAt": "2026-11-25T03:00:00Z",
  "updatedAt": "2026-11-25T03:00:00Z"
}
```

Suggested states:

| State | Meaning | Usually appropriate API response |
| --- | --- | --- |
| `PENDING` | Request recorded, business mutation not yet confirmed complete | `202 Accepted` + operation ID/status link |
| `COMPLETED` | Business outcome confirmed | Return same order ID/result per contract |
| `REJECTED` | Confirmed input/domain failure, not executed | Return stable recorded error |
| `NEEDS_RECONCILIATION` | Mutation outcome unknown | `202`/uncertain status, never duplicate |
| `EXPIRED` | Record exceeded retention or was archived | Handle per retention and retry window; do not silently treat as new |

`202 Accepted` **is not a claim that the database committed**. It states the system accepted the work and callers can query status; status endpoints/records must enforce authorization so customers cannot inspect another tenant's requests.

### Step 1 — Reserve intent under a stable key

```java
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.core.error.AmbiguousTimeoutException;
import com.couchbase.client.java.json.JsonObject;

public void reserveRequest(
        Collection idemCollection,
        String key,
        JsonObject operationRecord) {
    try {
        idemCollection.insert(key, operationRecord);
    } catch (DocumentExistsException duplicate) {
        // Read existing record, check owner + operation + fingerprint.
        // If COMPLETED -> return cached result; if PENDING -> wait/reconcile.
        throw new ExistingOperationException(key, duplicate);
    } catch (AmbiguousTimeoutException ambiguous) {
        // Unknown whether reservation insert happened!
        throw new OutcomeUnknownException(
            "Reservation outcome unknown", ambiguous
        );
    }
}
```

`ExistingOperationException` and `OutcomeUnknownException` are **application-defined** domain exceptions. This snippet illustrates branching, **not the complete idempotency workflow**. Never delete an existing record and retry `insert` before checking owner, payload, and state.

### Step 2 — Compare request fingerprints

```java
import com.couchbase.client.java.json.JsonObject;

public boolean sameLogicalRequest(
        JsonObject stored,
        String tenant,
        String requestId,
        String expectedFingerprint) {
    return tenant.equals(stored.getString("tenantId"))
        && requestId.equals(stored.getString("requestId"))
        && "CREATE_ORDER".equals(stored.getString("operation"))
        && expectedFingerprint.equals(
            stored.getString("payloadFingerprint")
        );
}
```

`expectedFingerprint` should be computed from a defined **canonical request schema**: normalize types, field ordering, monetary/quantity formats, whitespace, encoding, and strip irrelevant fields. Never hash raw JSON strings arbitrarily if clients can reorder fields for the same logical intent. In high-security contexts, consider HMACs and strict access control; fingerprints never replace authorization.

### Step 3 — Complete business mutations and records consistently

Broken if you merely do:

```text
1. INSERT idempotency PENDING
2. INSERT order
3. UPDATE idempotency COMPLETED
```

without recognizing **step 2 can commit while step 3 times out**. A retry seeing `PENDING` and assuming "order not created" creates a duplicate.

When atomicity across `orders` and `idempotency` (and `outbox`) is needed, consider a **Couchbase transaction** bundling those mutations with the stable operation ID. Without transactions, build a **state machine/saga**, step-by-step recovery, and Order lookups by `requestId` before re-running. Never assume two separate KV calls are atomic.

### Step 4 — Reconcile when outcomes are unclear

A reconciliation workflow can:

1. Verify tenant, permissions, and operation ID.
2. Read the `idempotency` record by **exact KV key**, classifying `COMPLETED/PENDING/UNKNOWN`.
3. Read the Order at its deterministic ID; verify `requestId` and fingerprint/owner in the body.
4. If using transactions, allow SDK cleanup/commit reconciliation to settle within deadlines.
5. With proof the Order committed, transition the record to `COMPLETED` via CAS/transaction.
6. Only with proof it **definitely did not execute** and within business deadlines, permit an idempotent retry.
7. If proof is still lacking, retain `NEEDS_RECONCILIATION`, alert, and never create a new resource.

**A single read finding no record does not always prove no commit occurred**, especially during pending durable writes, transaction cleanup, TTL races, or migrations. Match checks to the mutation type and real consistency model.

### How long to retain idempotency records?

Size TTL/retention to cover **real client retry windows** and reconciliation obligations. If records expire too early, a day-old retry loses its deduplication guard and creates a duplicate order. Align expiry/archival with client retry policies; avoid infinite retention of sensitive payloads without a retention policy.

## 13. Why `exists` Followed by `insert` Is Still Broken

Two concurrent requests can both observe the key missing:

```mermaid
sequenceDiagram
    participant A as API A
    participant B as API B
    participant DB as Couchbase
    A->>DB: exists("order::O-200")
    DB-->>A: false
    B->>DB: exists("order::O-200")
    DB-->>B: false
    A->>DB: insert("order::O-200")
    DB-->>A: success
    B->>DB: insert("order::O-200")
    DB-->>B: DocumentExistsException
```

`insert` itself is the atomic create-only operation on the document key. `exists` only reflects point-in-time state and **does not lock** the key. If request A hits an ambiguous timeout and B hits duplicate, neither knows **who** wrote first without inspecting operation metadata.

### `DocumentExistsException` after a timeout carries two meanings

- Key already existed from another request → **true conflict**, handle 409/ownership.
- Key was created by **the timed-out request itself** → potentially a valid replay; verify fingerprint/owner before returning the cached result.

Never unconditionally map `DocumentExistsException` to `409` or unconditionally treat it as success in idempotency logic; inspect operation context and stored evidence.

### `upsert` is not "a way to avoid duplicates"

`upsert` creates if absent and **replaces the body** if present. For Orders, swapping `insert` for `upsert` to "avoid `DocumentExistsException` on retries" can wipe out `paymentStatus`, `fulfillmentStatus`, or updates from other workers.

If the business rule is **create exactly once**, use deterministic IDs, `insert`/transactions/idempotency records. If the rule is **deliberate snapshot replacement**, use CAS and handle concurrent writers; those are two different use cases.

## 14. Separate Three Retry Layers Clearly

| Retry tier | Who runs it? | Examples | Risk |
| --- | --- | --- | --- |
| **SDK retry** | Java SDK via `RetryStrategy`/`RetryReason` | Unready endpoint pre-dispatch, idempotent KV reads | Deadlines may already be spent; never force SDK to retry post-dispatch mutations |
| **Repository/service retry** | Java service, Spring Retry/Reactor | Reload after CAS mismatch, transient read timeout retry | Stacked SDK timeouts exceed HTTP deadlines |
| **HTTP/client retry** | Browser/app/API gateway/job | Client misses response and resends POST | Duplicate Orders/Payments without idempotency keys |

**Stacking three retry layers multiplies request counts rapidly.** Three gateway retries × three service retries × multiple SDK attempts per call amplifies load right when the cluster is slow, triggering a "retry storm".

### Backoff and jitter

Read-only/transient retries should enforce:

- **Max attempts** (e.g., 2–3 application retries if genuinely needed);
- **Overall deadline**, not just per-attempt timeouts;
- **Exponential backoff + jitter** to prevent synchronized traffic spikes;
- **Error filters** restricted to verified transient types;
- **Circuit breakers/bulkheads** when backends overload;
- **Metrics** tracking retry counts, reasons, latencies, and final outcomes.

Never retry authentication failures, misconfigured missing collections, deterministic conversion errors, or permission denials as transient errors.

## 15. Java SDK Timeout Settings: KV, Durable KV, and SQL++ Differ

The Java SDK exposes multiple timeouts. Raising one setting does not raise deadlines for **every** operation.

| `timeout.*` setting | Primary scope | Default noted in current Java SDK docs* |
| --- | --- | --- |
| `kvTimeout` | Regular KV get/insert/upsert/replace/remove | `2.5s` |
| `kvDurableTimeout` | KV mutations with enhanced durability | `10s` |
| `queryTimeout` | SQL++ Query Service | `75s` |
| `searchTimeout` | Full-Text Search | `75s` |
| `analyticsTimeout` | Analytics Service | `75s` |
| `managementTimeout` | Bucket/collection/index management APIs | `75s` |
| `connectTimeout` | Bucket/connection startup per SDK | `10s` |

\*Defaults can vary by **SDK version, connection string, system properties, configuration profiles, or builder configs**. Verify runtime values rather than assuming these apply everywhere. `kvDurableTimeout` is marked volatile in docs and should not exceed the server's SyncWrite limit (SDK docs note `65s`).

### SDK-wide configuration

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;
import java.time.Duration;

Cluster cluster = Cluster.connect(
    connectionString,
    ClusterOptions.clusterOptions(username, password)
        .environment(env -> env.timeoutConfig(timeout -> timeout
            .kvTimeout(Duration.ofSeconds(3))
            .kvDurableTimeout(Duration.ofSeconds(12))
            .queryTimeout(Duration.ofSeconds(8))
        ))
);
```

`connectionString`/`username`/`password` are loaded securely from config/Secret Manager without hardcoding credentials. These are **illustrative values**; size production settings from P95/P99 measurements, network traits, durability/SLAs, and HTTP deadlines.

### Per-request configuration

```java
import com.couchbase.client.java.kv.GetOptions;
import java.time.Duration;

var found = orders.get(
    "order::O-101",
    GetOptions.getOptions().timeout(Duration.ofSeconds(2))
);
```

```java
import com.couchbase.client.java.query.QueryOptions;
import java.time.Duration;

var query = cluster.query(
    "SELECT META(o).id AS id FROM `commerce`.`sales`.`orders` AS o "
        + "WHERE o.status = $status LIMIT 10",
    QueryOptions.queryOptions()
        .readonly(true)
        .parameters(
            JsonObject.create().put("status", "CREATED")
        )
        .timeout(Duration.ofSeconds(5))
);
```

Per-operation timeouts let different features maintain separate SLAs, yet **do not turn timeouts into failure/no-side-effect guarantees**. A 2-second write timeout is still ambiguous once dispatched.

### Configuration precedence

Per Java SDK docs, settings can come from builders, connection string parameters, and JVM system properties. **JVM system properties** generally take precedence over connection string parameters, which take precedence over builders. For instance, `com.couchbase.env.timeout.kvTimeout` at runtime overrides values visible in Java builder code.

**Never rely on one line in source code to deduce active timeouts.** When debugging, inspect runtime profiles, JVM flags, and **secret-masked** connection strings.

## 16. Overall Deadlines: Three Retries Can Exceed HTTP SLAs

Suppose `POST /orders` has a `5s` total budget. If each SDK mutation timeout is `3s` and the service retries 3 times:

```text
Attempt 1: 3s
Backoff  : 0.2s
Attempt 2: 3s
Backoff  : 0.4s
Attempt 3: 3s
----------------
Total    : 9.6s > API budget 5s
```

These numbers illustrate simple addition; in practice, SDK encoding/routing, connection scheduling, CAS re-reads, and application overhead add further time.

### Budget allocation rules

1. Establish an **overall deadline** on the request/command (e.g., 5 seconds).
2. Reserve time for auth/validation, DB, serialization, and response.
3. Each attempt computes `remaining = deadline - now` instead of blindly passing a fixed max timeout.
4. When remaining time cannot cover a safe attempt, **stop and return status**.
5. On ambiguous mutations, **never treat leftover budget as justification to retry blindly**.

### Bounded loop example for a KV read

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.GetOptions;
import com.couchbase.client.core.error.UnambiguousTimeoutException;
import java.time.Duration;

public GetResult readWithBudget(Collection collection, String id) {
    long deadline = System.nanoTime()
        + Duration.ofSeconds(4).toNanos();

    for (int attempt = 1; attempt <= 3; attempt++) {
        long remainingNanos = deadline - System.nanoTime();
        if (remainingNanos <= Duration.ofMillis(100).toNanos()) {
            throw new ReadBudgetExceededException(id);
        }

        Duration thisTimeout = Duration.ofNanos(
            Math.min(remainingNanos,
                Duration.ofSeconds(2).toNanos())
        );
        try {
            return collection.get(
                id,
                GetOptions.getOptions().timeout(thisTimeout)
            );
        } catch (UnambiguousTimeoutException ex) {
            if (attempt == 3) {
                throw ex;
            }
            // Each iteration is a fresh read within the same deadline.
            // Production should add backoff/jitter and other transient checks.
        }
    }
    throw new IllegalStateException("Unreachable");
}
```

`ReadBudgetExceededException` is application-defined. This snippet demonstrates deadline tracking via `System.nanoTime()` (appropriate for elapsed intervals), not a complete production algorithm—production still needs backoff/jitter, cancellation, accounting for SDK retries, and metrics. Use this loop only for **KV reads**; never copy it verbatim to mutations.

### HTTP cancellation does not roll back dispatched mutations

When a client drops the connection or a gateway times out, Reactor cancellation/thread interrupts at the service layer **do not guarantee** the server aborted an in-flight mutation. A client retrying from scratch can duplicate execution if the server committed. Thus idempotency keys must flow end-to-end (HTTP → service → DB/outbox), and operation statuses must outlive the initial HTTP connection.

## 17. SDK `ErrorContext`: Knowing Why the SDK Waited or Retried

Every SDK exception may attach an `ErrorContext`. For `TimeoutException`, the context commonly reports request type, timeout duration, retry count, retry reasons, and timings. **Illustrative** structure:

```json
{
  "requestType": "GetRequest",
  "idempotent": true,
  "retried": 14,
  "retryReasons": ["ENDPOINT_NOT_AVAILABLE"],
  "timeoutMs": 2500,
  "service": {
    "bucket": "commerce",
    "scope": "sales",
    "collection": "orders",
    "type": "kv"
  },
  "timings": {
    "totalMicros": 2509049
  }
}
```

**Never treat these JSON keys as a stable schema for automated parsing.** SDK docs mark `ErrorContext` as subject to change. Across request types, context may be `null` or carry different fields; `service` may include query text or sensitive IDs.

### Reading `ErrorContext` without leaking data

```java
import com.couchbase.client.core.error.CouchbaseException;
import com.couchbase.client.core.error.context.ErrorContext;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class CouchbaseTimeoutDiagnostics {
    private static final Logger log =
        LoggerFactory.getLogger(CouchbaseTimeoutDiagnostics.class);

    public static void record(String operation, CouchbaseException ex) {
        ErrorContext context = ex.context();
        String ctxType = context == null
            ? "none"
            : context.getClass().getSimpleName();

        log.warn(
            "db_request_failed operation={} exception={} contextType={}",
            operation, ex.getClass().getSimpleName(), ctxType
        );
    }
}
```

In secured logging/tracing pipelines, you can extract approved fields such as retry count, request type, elapsed time, and **masked** last-dispatched node alias. Never put raw `context.toString()`, document IDs, SQL++ literals, passwords, tokens, or Order contents into HTTP responses or high-cardinality metric labels.

### What does `RetryReason` reveal?

The Java SDK uses `RetryStrategy` (normally `BestEffortRetryStrategy`) and `RetryReason` to describe retry causes:

| Example `RetryReason` | Signal |
| --- | --- |
| `ENDPOINT_NOT_AVAILABLE` | No endpoint available at dispatch time |
| `NODE_NOT_AVAILABLE` | No node available to send request |
| `CHANNEL_CLOSED_WHILE_IN_FLIGHT` | Socket closed while request was in flight |
| `KV_TEMPORARY_FAILURE` | Server returned temporary KV failure |
| `COLLECTION_MAP_REFRESH_IN_PROGRESS` | SDK refreshing collection manifest |
| `QUERY_INDEX_NOT_FOUND` | Query Service/index plan triggered SDK-eligible retry state |

**Never code against reason names as an immutable contract**: SDK docs classify `RetryReason`/`ErrorContext` as volatile. A reason may permit retries pre-dispatch while disallowing retries after a non-idempotent mutation was sent; the SDK inspects both **request idempotency and lifecycle position**.

### Do not customize `RetryStrategy` blindly

The SDK comes with well-tested retry defaults. Writing a custom strategy that forces non-idempotent mutations to retry after `CHANNEL_CLOSED_WHILE_IN_FLIGHT` can cause lost updates or duplicate orders. Stick to SDK defaults unless a verified requirement demands customization backed by fault-injection tests.

## 18. Distinguishing Timeouts from Other Deterministic Errors

| Error/result | Meaning | Retry like a timeout? |
| --- | --- | --- |
| `DocumentNotFoundException` | KV key absent at read time | Do not auto-retry unless polling for eventual appearance |
| `DocumentExistsException` | Insert saw existing key | Check idempotency/owner; no auto-overwrites |
| `CasMismatchException` | CAS is stale | Reload + re-check invariants; never resend stale body |
| `CollectionNotFoundException` | Target scope/collection absent | Fix keyspace/provisioning; no infinite retries |
| `AuthenticationFailureException` | Backend credentials rejected | Fix secret/identity |
| `UnambiguousTimeoutException` | SDK concluded request failed | Conditional budgeted retry |
| `AmbiguousTimeoutException` | Uncertain whether mutation applied | Reconcile/idempotency |
| `DurabilityAmbiguousException` | SyncWrite outcome unclear | Reconcile durability/commit |
| `TransactionCommitAmbiguousException` | Commit point uncertain | Transaction reconciliation/cleanup |

**Never catch `CouchbaseException` and turn all failures into HTTP `504`.** Timeouts, auth, schemas, missing resources, and domain conflicts require separate classification by cause and recoverability; an HTTP gateway timeout likewise never replaces database outcome classification.

## 19. Spring Data Repositories: `findById` and `save` Differ

Spring Data Couchbase Repositories integrate document mapping and exception translation. Sample entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@TypeAlias("sales-order")
@Scope("sales")
@Collection("orders")
public class Order {
    @Id
    private String id;

    @Version
    private long version;

    private String tenantId;
    private String requestId;
    private String status;

    public Order() {}
    public String getId() { return id; }
    public long getVersion() { return version; }
    public String getRequestId() { return requestId; }
    public void setStatus(String status) { this.status = status; }
    // Additional getters/setters and constructors per project model.
}
```

`@Id` maps the document key and `@Version` maps CAS for optimistic locking. Bucket `commerce` comes from Spring Data configuration; scope/collection come from entity annotations here.

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<Order, String> {
}
```

### `findById`: absence is not a timeout

```java
import java.util.Optional;

Optional<Order> result =
    orderRepository.findById("order::UNKNOWN");
```

When a key is missing, `Optional.empty()` is a **normal absent result**—never turn it into `UnambiguousTimeoutException`. If the Query Service or KV cluster times out, the Repository throws an access error (often translated to `DataAccessException`); never catch and return empty.

```java
// Anti-pattern: erases the line between absence and infrastructure failures.
try {
    return orderRepository.findById(id);
} catch (RuntimeException ex) {
    return Optional.empty();
}
```

This snippet causes HTTP `404` responses during a Couchbase outage. **Never use this in production.**

### `save`: a timeout does not prove the write failed

```java
try {
    Order stored = orderRepository.save(order);
} catch (RuntimeException ex) {
    // Cannot decide retries solely from RuntimeException.
}
```

In Spring Data, `save` uses mapping and new-entity detection, interacting with `@Version` and CAS. **Do not assume `save` equals KV create-only `insert`** or assume a single unchanging SDK exception type. When `save` fails:

1. Determine which operation the mapper/Repository actually executed.
2. Log outer class and `cause`/SDK context internally.
3. If root cause is an ambiguous mutation, do not call `save` again automatically.
4. If `OptimisticLockingFailureException`, handle conflict separately by reloading state.
5. If mapping/validation failed pre-dispatch, fix data/schema rather than retrying network calls.

### `@Version` does not replace idempotency keys

An existing Order with `@Version` prevents lost updates on updates, yet cannot stop two Orders with **different document IDs** from being created for one logical request. Idempotency and optimistic locking solve two distinct problems.

## 20. `CouchbaseTemplate`: Convenience Does Not Eliminate Ambiguity

`CouchbaseTemplate` provides entity/document operations with converters and mapping context; Template `insert`/`update`/`findById` calls may differ from Repository `save` on new/existing checks, yet underneath they still dispatch KV/Query requests.

**Two separate concerns:**

- **Mapping:** entity `@Id`, `@Version`, `@Scope`, `@Collection`, custom conversions, and callbacks must be configured right.
- **Request outcome:** a post-mutation timeout remains an **ambiguous outcome** regardless of whether the caller used Template or the direct SDK.

Anti-pattern:

```java
// Pseudocode illustrating flawed logic; API-agnostic:
try {
    templateInsert(order);
} catch (Exception ex) {
    templateInsert(order);   // Unsafe when first attempt's outcome is unclear.
}
```

Never use "Template maps entities automatically" as an excuse to retry. Idempotency, transactions, and reconciliation belong to the **application contract**, not only the document mapping layer.

### Mixing a custom SDK gateway alongside Template

If one service uses `CouchbaseTemplate` to save Orders while raw SDK code checks state, both must use the **exact same bucket/scope/collection/ID convention/type metadata**. Reading `_default._default` by mistake returns not found and tricks the service into retrying even though the Order already exists in `sales.orders`.

## 21. SQL++: `SELECT` Retries Differ from DML Retries

A SQL++ `SELECT` via the SDK can declare `readonly(true)` so the SDK/server knows it performs no mutations. Conversely, `UPDATE`, `DELETE`, `INSERT`, or `MERGE` may modify multiple documents before timing out.

### Read-only Queries and scan consistency

```java
var rows = cluster.query(
    "SELECT META(o).id AS id, o.status " +
    "FROM `commerce`.`sales`.`orders` AS o " +
    "WHERE o.tenantId = $tenant AND o.requestId = $req",
    QueryOptions.queryOptions()
        .readonly(true)
        .parameters(
            JsonObject.create()
                .put("tenant", "shop-a")
                .put("req", "REQ-101")
        )
        .timeout(Duration.ofSeconds(5))
);
```

Even though this is **read-only**, it can still return an empty list due to filters, index freshness, or query context. For "read your own writes" via SQL++, consider `QueryScanConsistency.REQUEST_PLUS` or `consistentWith(MutationState)` per version/contract, trading off latency. **Even `REQUEST_PLUS` does not replace idempotency records or guarantee a pending durable write won't commit later.**

### DML timeouts: uncertain partial effects

```sql
UPDATE `commerce`.`sales`.`inventory` AS s
SET s.available = s.available - 2
WHERE s.sku = "SKU-101";
```

A timeout after this statement must **never let the service re-run the same statement automatically**. A second run subtracts 2 again if the first applied. `WHERE` filters only SKU with no request-ID deduplication, offering no exactly-once protection.

For multi-row DML updates, how much the server/SDK applied and at what atomicity level depends on transaction/statement semantics. Never assume "all or nothing" simply because a query timed out; verify whether the statement ran inside an explicit transaction.

### `RETURNING` and `clientContextId` do not guarantee idempotency

```sql
UPDATE `commerce`.`sales`.`orders` AS o
USE KEYS "order::O-101"
SET o.status = "CONFIRMED"
WHERE o.tenantId = "shop-a"
RETURNING META(o).id AS id, o.status AS status;
```

`RETURNING` returns updated state **when the response reaches the client**, yet if the response is lost, ambiguity remains. `clientContextId` aids tracing across SDK/Server, yet **does not create a deduplication record**. Passing a client context ID never turns `UPDATE` into an idempotent operation.

### Prefer KV for ID lookups

When the document key is known, `collection.get(id)` is a direct KV path that usually observes state faster than querying JSON fields via SQL++. When reconciling after a timeout, prefer the **exact KV key** and request-ID metadata where possible; never treat a `NOT_BOUNDED` query missing a record as sole proof no mutation occurred.

## 22. Reactive APIs: `onError` Differs from `Mono.empty()`

In reactive Spring Data Couchbase, errors surface as **Publisher error signals** upon subscription instead of being thrown synchronously when constructing the Publisher. All ambiguity principles still apply.

### Reactive Repository for reading Orders

```java
import reactor.core.publisher.Mono;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<Order, String> {
}
```

```java
public Mono<Order> requireOrder(String id) {
    return reactiveOrderRepository.findById(id)
        .switchIfEmpty(Mono.error(
            new OrderNotFoundException(id)
        ));
}
```

`Mono.empty()` represents an absent document per Repository contract; `Mono.error(...)` represents access/mapping/timeout failures. `OrderNotFoundException` is an application-defined domain class.

### Anti-pattern: swallowing timeouts into 404

```java
// DO NOT: network timeouts turn into document absent.
return reactiveOrderRepository.findById(id)
    .onErrorResume(ex -> Mono.empty());
```

### SDK `ReactiveCollection` classifying timeouts

```java
import com.couchbase.client.java.ReactiveCollection;
import com.couchbase.client.core.error.AmbiguousTimeoutException;
import com.couchbase.client.core.error.UnambiguousTimeoutException;
import reactor.core.publisher.Mono;

public Mono<Void> insertOrderReactive(
        ReactiveCollection orders, String key, JsonObject body) {

    return orders.insert(key, body)
        .then()
        .onErrorMap(
            AmbiguousTimeoutException.class,
            ex -> new OutcomeUnknownException(
                "Order write needs reconciliation", ex)
        )
        .onErrorMap(
            UnambiguousTimeoutException.class,
            ex -> new KnownWriteTimeoutException(
                "Order write not completed", ex)
        );
}
```

When using durability, add `DurabilityAmbiguousException` mapping before generic fallbacks. `.then()` converts `MutationResult` to `Mono<Void>` when CAS is not needed; retain `MutationResult` if subsequent state updates need its CAS.

### Never use unbounded `retry()` on mutations

```java
// Anti-pattern: prior attempt may already have committed.
return orders.insert(key, body).retry();
```

Reactor's `retry()` re-subscribes to the source on error, **issuing fresh requests**. Mutations with unknown outcomes are unsafe to repeat this way. Rely on idempotency, reconciliation, and dedicated retries strictly for read-only/transient or proven-safe paths.

### Filtered retries for KV reads

```java
import reactor.util.retry.Retry;
import java.time.Duration;

return orders.get("order::O-101")
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(ex -> ex instanceof UnambiguousTimeoutException)
    );
```

This assumes `orders` in scope is a **`ReactiveCollection`**. It is a technical read-only snippet, not a full production strategy: the SDK already retries internally and outer HTTP deadlines apply. Factor in cancellation, time budgets, circuit breakers, and log sampling.

### Schedulers and `block()`

Never call `block()` on a WebFlux event loop to run reconciliation or sleep-backoff. Reconciliation should be an asynchronous workflow backed by operation IDs/queues and durable state; an HTTP timeout must never pin threads indefinitely waiting for cluster recovery.

## 23. Designing HTTP APIs When Mutation Outcomes Are Unknown

An Order creation API can return **three outcome classes**:

| Scenario | Suggested HTTP response | Meaning to client |
| --- | --- | --- |
| Order creation confirmed | `201 Created` + `Location` | Safe to use Order ID |
| Server accepted request, outcome still under verification | `202 Accepted` + operation ID/status endpoint | **Not yet final**; do not mint a new request ID |
| Request key reused with different payload | `409 Conflict` | Never reuse an idempotency key for a different intent |
| Validation failed before mutation | `400 Bad Request` | Client must fix input |
| Budget exhausted and DB write confirmed unsuccessful | `503`/`504` per contract and timeout layer | Retry only with the same operation identity |
| DB auth/config failure | `500`/`503` per policy | Never report as Order not found |
| Lookup for non-existent Order ID | `404 Not Found` within permitted scope | Do not assume a pending write definitely did not commit |

No single HTTP status captures every "unknown outcome" nuance by itself. `202` makes sense when the application **genuinely tracks operations asynchronously after responding**. Without durable operation state or a reconciliation workflow, never return `202` pretending background completion exists; return a public error with the operation ID and polling/retry guidance per policy.

### An implementable contract

Request:

```http
POST /orders
Idempotency-Key: REQ-101
Content-Type: application/json

{"sku":"SKU-101","quantity":2}
```

When unconfirmed:

```http
HTTP/1.1 202 Accepted
Location: /operations/REQ-101
Content-Type: application/json

{
  "operationId": "REQ-101",
  "state": "NEEDS_RECONCILIATION",
  "retryAfterSeconds": 3
}
```

Once completed, the status endpoint can return:

```json
{
  "operationId": "REQ-101",
  "state": "COMPLETED",
  "orderId": "O-101"
}
```

In production APIs, ensure **operation IDs never allow cross-tenant reads** and responses never leak another customer's request hashes/payloads; when using `Retry-After`, send standard HTTP headers as appropriate rather than only a JSON field.

### `503` vs. `504`

`503 Service Unavailable` normally indicates an unready or temporarily unavailable backend. `504 Gateway Timeout` typically indicates an upstream proxy/gateway timed out waiting for a response. Architectures may vary; **an HTTP code never substitutes for evidence of the database mutation outcome**. Regardless of 503 or 504, any client retrying `POST` must reuse the exact same idempotency key.

### `@RestControllerAdvice`

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderErrorHandler {

    @ExceptionHandler(KnownWriteTimeoutException.class)
    public ProblemDetail known(KnownWriteTimeoutException ex) {
        ProblemDetail pd =
            ProblemDetail.forStatus(HttpStatus.SERVICE_UNAVAILABLE);
        pd.setTitle("Order storage temporarily unavailable");
        pd.setDetail("Retry using the same idempotency key.");
        return pd;
    }

    @ExceptionHandler(OutcomeUnknownException.class)
    public ProblemDetail unknown(OutcomeUnknownException ex) {
        ProblemDetail pd =
            ProblemDetail.forStatus(HttpStatus.SERVICE_UNAVAILABLE);
        pd.setTitle("Order result is not yet confirmed");
        pd.setDetail(
            "Do not submit a new order identifier. Check operation status."
        );
        return pd;
    }
}
```

This is a **minimal** handler when no durable operation tracker exists to support `202`. Both exceptions are application-defined. Never return verbatim `ex.getMessage()`/`ErrorContext` via the API; document keys, node addresses, query texts, or internal correlation details may leak. When a durable operation tracker exists, return an appropriate `202`/Location with an access-controlled operation ID.

### Never trigger external side effects before confirming outcome

An API must never send an "Order created successfully" email right after `orders.insert` if it received `AmbiguousTimeoutException`. Publish events or emails only from **confirmed business state** or a committed outbox with consumer deduplication; while unknown, communicate "verifying" instead.

## 24. A "Status Endpoint" Is Useless If Tracking State Can Vanish

Suppose the application stores operation status only inside an in-memory `ConcurrentHashMap` on one pod:

```java
// Insufficient for multi-pod production:
Map<String, String> inMemoryOperationState =
    new ConcurrentHashMap<>();
```

If that pod restarts or the status check hits another pod, the client cannot look up state. Reconciliation requires **durable records** in Couchbase, a queue, or a dedicated tracking service with retention, access control, monitoring, and recovery.

### Fields worth preserving

| Field | Purpose |
| --- | --- |
| `operationId` | Stable key of one business intent |
| `tenantId`/owner | Prevents cross-tenant reads or mutations |
| `requestFingerprint` | Detects key reuse with differing payloads |
| `state` | `PENDING`/`COMPLETED`/`REJECTED`/`UNKNOWN` |
| `resultRef` | Order ID or verified outcome |
| `attemptCount` | Caps retries/reconciliation |
| `lastErrorCategory` | Ambiguous/unambiguous/validation/conflict |
| `createdAt`/`updatedAt` | Tracks SLAs and aging |
| `expireAt` | Governs TTL/retention |
| `revision`/CAS | Prevents two reconcilers from overwriting each other |

Never store raw passwords, payment cards, tokens, or unencrypted PII payloads without explicit encryption, access control, and retention policies. Fingerprints verify intent consistency—they never replace authorization.

### Two reconcilers processing the same operation

Suppose worker A and worker B both spot `NEEDS_RECONCILIATION`. If both re-run `insert Order` or emit events, side effects duplicate. Enforce:

- optimistic locking via CAS on the operation record;
- conditional state transitions;
- idempotent outbound calls keyed by operation ID;
- transactions/outboxes when multiple records must update consistently;
- bounded retries and fencing/expiry leases where needed (accounting for clock skew and races).

**A JSON field `"state": "PENDING"` alone does not ensure exactly-once** unless workers coordinate via atomic state transitions.

## 25. Production Observability: Split Metrics by Outcome, Not Just Timeout Rate

A dashboard showing only "Couchbase timeout 1.5%" **cannot tell whether to retry or reconcile**. Track operations by **outcome certainty**:

| Suggested metric | Meaning |
| --- | --- |
| `couchbase_unambiguous_timeout_total` | Timeouts SDK confirmed unsuccessful |
| `couchbase_ambiguous_timeout_total` | Timeouts with uncertain outcome |
| `couchbase_durability_ambiguous_total` | SyncWrites with uncertain durability |
| `couchbase_transaction_commit_ambiguous_total` | Transactions with uncertain commit point |
| `couchbase_retry_total` | Retry counts by tier and reason |
| `couchbase_kv_latency` | KV p50/p95/p99 |
| `couchbase_query_latency` | SQL++ p50/p95/p99 |
| `couchbase_durable_kv_latency` | Durable mutation p50/p95/p99 |
| `operation_reconciliation_pending` | Operations awaiting reconciliation |
| `operation_reconciliation_age_seconds` | Age of unresolved ambiguous operations |
| `operation_reconciliation_success_total` | Resolved with verified evidence |
| `operation_reconciliation_failed_total` | Unresolved within deadline |
| `idempotency_duplicate_request_total` | Replayed requests sharing an operation ID |
| `idempotency_payload_conflict_total` | Same key reused with different payload |
| `cas_conflict_total` | Stale CAS / optimistic locking conflicts |

These are **suggested metric names**, not defaults provided by the SDK/Spring Boot. Never put raw order IDs, tenant IDs, payloads, `ErrorContext`, or query literals into metric labels (leak risk and cardinality explosion).

### Minimal log anchored to trace and operation identity

```text
traceId       = <correlation-id>
operationId   = <masked-stable-identifier>
operation     = orders.insert
backend       = COUCHBASE_KV
outcome       = UNKNOWN
exceptionType = AmbiguousTimeoutException
retryCount    = 2
retryReason   = CHANNEL_CLOSED_WHILE_IN_FLIGHT
durationMs    = 2504
reconcile     = QUEUED
```

`CHANNEL_CLOSED_WHILE_IN_FLIGHT` is a real SDK retry reason, while these fields represent an **illustrative application log schema**. Production class/field names may vary; mask raw hostnames/IPs or request IDs where they constitute PII or sensitive identifiers.

### Tracing business questions

For every ambiguous write, observability must answer:

1. Which command ID was affected, and which owner/tenant **via authorized tooling**?
2. Which operation: insert, replace, remove, durable write, or transaction?
3. Was it dispatched to the server, or stuck awaiting an endpoint?
4. Was an idempotency record written?
5. Is reconciliation `PENDING/COMPLETED/REJECTED/UNKNOWN`?
6. Did any downstream payment, event, or email trigger?
7. Which alert/manual runbook applies if SLA is breached?

If you cannot answer those questions, the system only "caught a timeout exception" without protecting business correctness.

## 26. Common Root Causes Behind Timeout Spikes

| Cause | Evidence to inspect | Non-solution |
| --- | --- | --- |
| Endpoint/node unavailable | SDK `retryReasons`, DNS/network, cluster health | Infinite retries |
| Rebalance/failover | Cluster events, vBucket movement, SDK configs | Assuming all mutations rolled back |
| Slow query/index | `EXPLAIN`, scanned docs, index state, Query latency | Raising KV timeout |
| Durable write awaiting majority | Replica health, durability latency, SyncWrite state | Arbitrarily dropping durability |
| SDK connection pool/socket queue | Queue depth, endpoint errors, CPU, threads | Raising all timeouts unmeasured |
| GC pauses / CPU saturation | JVM GC metrics, thread dumps, host CPU | Firing more retry traffic |
| Network latency/loss | RTT, packet loss, firewalls, LB idle timeouts | Disabling TLS |
| Bad DNS-SRV/alternate addresses | Pod resolver, topology, TLS | Rotating service accounts |
| Insufficient permissions or bad cert | Auth/RBAC/TLS cause | Treating as data not found |
| Overusing `REQUEST_PLUS` | Index catch-up latency, Query metrics | Dropping random indexes |
| Hot-document CAS contention | CAS conflict rate, key distribution | Overwriting without CAS |

**Timeouts are symptoms, not root causes.** Retry policies smooth brief glitches; sustained timeout increases require fixing networking, indexing, concurrency, durability, or deployments.

## 27. Testing Timeouts: Unit, Integration, and Fault Injection

A test proving a controller returns 503 when a mock throws `AmbiguousTimeoutException` **does not prove** the system avoids creating two Orders. Verify **final database state**, idempotency records, outboxes, payment/external calls, and restart recovery.

### Minimum test matrix

| Scenario | Setup | Behavior to prove |
| --- | --- | --- |
| KV read unambiguous timeout | Test gateway throws read timeout | Never converted to document missing |
| KV insert ambiguous where server **wrote** | Fake adapter persists doc then throws ambiguity | Reconciliation finds same operation; no second Order |
| KV insert ambiguous where server **did not write** | Fake adapter throws before write | Workflow never fakes success; retries only when eligible |
| Replay same idempotency key/payload | Send `REQ-101` twice | One logical outcome, never two orders |
| Same key, different payload | Change quantity on second call | `409`/conflict; existing Order untouched |
| Concurrent callers sharing one key | Synchronize via barrier | Only one reservation/transition accepted |
| Unknown state past deadline | Reconciliation lacks proof | Remains pending/alerted; no blind retries |
| Pending durable write on server | Phase-controlled mock/protocol test | Never concludes abort from one `OLD` read |
| CAS mismatch vs. ambiguous | Two stale readers | Conflict handled/retried separately from unknown |
| Transaction commit ambiguous | Stub commit-stage error | Never re-runs non-idempotent payment/outbox |
| `unstagingComplete()==false` | Transaction returns success result | Never treated as rollback |
| Reactive ambiguous mutation | Publisher emits error | Never uses unbounded `retry()` |
| Client cancels HTTP request | Side effect may have dispatched | Operation ID remains queryable |
| App restart after ambiguous | Durable reconciliation state | New worker picks up cleanly |
| SQL++ SELECT timeout | Readonly query with budget | Bounded read retries, never DML |
| SQL++ UPDATE response lost | Simulate apply then timeout | Stock never deducted twice |

### Representative test with a mock gateway

To test ambiguity deterministically, a test double can **persist state before throwing**:

```java
public interface OrderInsertPort {
    void insert(String orderId, String requestId);
}

public final class AppliedThenTimedOutPort implements OrderInsertPort {
    private final Map<String, String> stored = new HashMap<>();

    @Override
    public void insert(String orderId, String requestId) {
        stored.put(orderId, requestId); // Simulate server already wrote.
        throw new SimulatedAmbiguousOutcomeException();
    }

    public String storedRequestId(String orderId) {
        return stored.get(orderId);
    }
}

public class SimulatedAmbiguousOutcomeException
        extends RuntimeException {}
```

Required imports: `java.util.Map` and `java.util.HashMap`; `SimulatedAmbiguousOutcomeException` belongs in its own file if `public`. **This is a test double**, avoiding fabricating SDK `AmbiguousTimeoutException` instances whose constructors/internals may shift. The service adapter maps the simulated error into domain `UNKNOWN` to exercise the real policy.

Key assertion:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class AppliedThenTimedOutTest {
    @Test
    void writeMayHaveSucceededBeforeException() {
        AppliedThenTimedOutPort fake = new AppliedThenTimedOutPort();

        assertThrows(
            SimulatedAmbiguousOutcomeException.class,
            () -> fake.insert("O-101", "REQ-101")
        );

        assertEquals(
            "REQ-101",
            fake.storedRequestId("O-101")
        );
        // A real adapter/service must detect unknown and reconcile.
    }
}
```

**Purpose:** proves throwing an exception does not imply rollback. Full tests also assert the service **never calls insert a second time**, operation state persists durably, and replaying the same request ID yields the confirmed outcome.

### Pre-dispatch failure test

A second test double **skips writing** and throws `SimulatedUnambiguousOutcomeException`. The service may allow retrying **only the DB operation**, never re-charging payment or re-sending prior events. Count external calls to prove end-to-end idempotency.

### Integration tests against real Couchbase

In an **isolated lab** cluster/bucket/scope/collection:

1. Create test `orders`, `idempotency`, and `inventory` collections with appropriate TTL/cleanup.
2. Call `insert` with the same document key twice; assert the second throws `DocumentExistsException`.
3. Read a document twice, replace first with valid CAS, then replace second with stale CAS; assert `CasMismatchException`.
4. Run a `MAJORITY` durable mutation on a replica-sufficient topology; verify success and metadata under normal conditions.
5. Store `requestId` in the body and use KV `get` to verify operation owner/fingerprint.
6. Run SQL++ SELECT with `readonly(true)`; verify Query/Index Service, parameters, and timeouts.
7. When simulating network faults, accept **non-deterministic** outcomes; assert final state consistency rather than expecting a single disconnect to throw one exact exception every time.
8. Ensure tests clean up only their own fixtures without touching shared/production resources.

### Fault injection never guarantees one exact exception per run

Cutting a socket post-dispatch may yield `AmbiguousTimeoutException`, `RequestCanceledException`, or even success if the server responded early—depending on timing, OS, and SDK state. **Never cut production links expecting deterministic `AmbiguousTimeout` behavior.** Use test doubles for exhaustive logic coverage and isolated labs to verify real transport behavior.

### End-to-end HTTP API tests

A complete suite verifies:

- Successful `POST /orders` returns `201` with a stable Order ID.
- When the adapter reports UNKNOWN, the API returns the expected status (e.g., `202` with durable status tracking), never claiming confirmed failure.
- Two `POST`s with identical `Idempotency-Key` and payload resolve to one logical Order.
- Same key with a different payload returns `409` without leaking existing Order details.
- `GET /operations/{id}` enforces tenant/owner isolation.
- Exceeding the reconciliation deadline never spawns a second Order.
- Pod restarts preserve operation state and never charge payments twice.
- Public messages omit internal SDK `ErrorContext` and document IDs.

## 28. Reactive Testing with `StepVerifier`

Reactor's `reactor-test` verifies error signals, and stub Publishers simulate classified faults without cutting networks.

### Preserving unknown errors through pipelines

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class OutcomeUnknownReactiveTest {
    @Test
    void unknownWriteMustRemainAnErrorSignal() {
        Mono<Void> result = Mono.error(
            new OutcomeUnknownException(
                "write may have committed",
                new RuntimeException("simulated transport loss")
            )
        );

        StepVerifier.create(result)
            .expectError(OutcomeUnknownException.class)
            .verify();
    }
}
```

This assumes `OutcomeUnknownException` accepts `(String, Throwable)` and uses `reactor-test`. It does not by itself prove the service never blind-retries mutations; verify subscription counts and service side effects explicitly.

### Never turn unknown into empty

```java
// Anti-pattern: drops the signal required for reconciliation.
Mono<Void> wrong = source
    .onErrorResume(ex -> Mono.empty());
```

If `source` is a mutation Publisher emitting unknown, turning it into empty tricks callers into assuming completion with no Order ID or tracker. Propagate the error to domain adapters or map to a durably persisted **operation status result**—never emit fake empty.

### Testing bounded read-only retries

```java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.util.retry.Retry;

AtomicInteger attempts = new AtomicInteger();

Mono<String> read = Mono.defer(() -> {
    if (attempts.incrementAndGet() < 3) {
        return Mono.error(new TemporaryReadFailure());
    }
    return Mono.just("OK");
});

StepVerifier.create(
    read.retryWhen(Retry.max(2)
        .filter(ex -> ex instanceof TemporaryReadFailure))
)
    .expectNext("OK")
    .verifyComplete();

assertEquals(3, attempts.get());
```

`TemporaryReadFailure` is a custom test exception. This exercises **Reactor mechanics**, not proof that the SDK throws that exact class. For real Couchbase reads, filter on SDK/translated root causes while accounting for internal SDK retries.

## 29. Hands-On Exercises with Answers

Exercises assume an Order for tenant `shop-a` with `requestId = REQ-101` and document key `order::O-101`. Perform write exercises only in an **isolated lab collection**, never production. Answers intentionally include "may"—because **an unknown outcome lacks evidence to assert definite success or failure**.

### Exercise 1 — What does unambiguous mean?

**Prompt:** The SDK throws `UnambiguousTimeoutException` for KV `get(id)` when no endpoint was available throughout the deadline. Can we return 404?

**Answer:** No. The SDK determined the request failed to complete within the wait window; **it does not know whether the document exists**. For read-only GETs, bounded retries are possible once backends recover; once budget exhausts, return an infrastructure error—never Product/Order 404.

### Exercise 2 — Does ambiguous mean the server definitely wrote?

**Prompt:** `orders.insert(id, body)` throws `AmbiguousTimeoutException`. Someone demands "return 201 because the server probably created the order".

**Answer:** No. The server may have committed—or may not have. Return confirmed success only with evidence; while unclear, return a verifying/pending status with the operation ID/idempotency key. Never call `insert` with a new ID.

### Exercise 3 — How to prevent two Orders?

**Prompt:** Two `POST /orders` requests with `Idempotency-Key: REQ-101` land on two different pods.

**Answer:** Map the key to a **shared durable record** holding owner/tenant, fingerprint, and state transitions guarded by CAS/transactions. Only one logical operation completes; duplicate requests read state and return either the recorded result or pending. A pod-local `ConcurrentHashMap` is insufficient.

### Exercise 4 — Is same-body `upsert` always idempotent?

**Prompt:** A sends an `upsert` with stale Order body and times out; B updates status to `PAID`; A replays `upsert` with stale `CREATED` body.

**Answer:** The second upsert can **overwrite `PAID` back to `CREATED`**. The SDK is conservative on mutations for good reason. Enforce CAS, valid state transitions, and idempotency/transactions—never assume upsert replays are unconditionally safe.

### Exercise 5 — `DocumentExistsException` after a timeout

**Prompt:** Initial insert hits an ambiguous timeout; a retry with the same key throws `DocumentExistsException`. Can we return success?

**Answer:** Only after verifying the existing document belongs to **the exact same tenant, `requestId`, operation, and fingerprint**—and for pending durable writes/transactions, confirming stable commit. If owner/payload differs → conflict; if uncertain → keep reconciling rather than assuming success.

### Exercise 6 — Does `exists(id)==false` prove a prior insert failed?

**Prompt:** Immediately after `DurabilityAmbiguousException`, `exists(id)` returns false.

**Answer:** Not necessarily. A durable write may still be pending, or transaction cleanup unfinished; one read seeing no committed value does not prove the write will abort. Follow the reconciliation protocol designed for durability/transactions within an appropriate deadline.

### Exercise 7 — Stale CAS vs. ambiguous timeout

**Prompt:** A and B read the same CAS. A updates first; B calls `replace` with stale CAS and hits `CasMismatchException`.

**Answer:** This is a **confirmed conflict**, unlike an ambiguous timeout. B must reload, re-check permissions/invariants, and either recompute or return 409—never drop CAS to "succeed".

### Exercise 8 — Bug in retrying stock deltas

**Prompt:** `available = 12`. The app runs `available = available - 2`, hits a timeout, and re-runs the same DML.

**Answer:** If the first run applied, stock drops to 8 instead of 10. Use domain request IDs, transaction/idempotency guards, and reconciliation; never auto-replay side-effecting SQL++ `UPDATE` statements.

### Exercise 9 — Why is `QueryOptions.readonly(true)` helpful?

**Prompt:** A read-only `SELECT` occasionally times out when a socket drops. By default the SDK does not parse full SQL++ strings to detect mutations.

**Answer:** Marking **genuinely read-only SELECTs** with `readonly(true)` signals to the SDK it can retry safely and makes the Query Service reject mutations. Never mark `UPDATE` as read-only expecting it to execute.

### Exercise 10 — Does `REQUEST_PLUS` reconcile every ambiguous write?

**Prompt:** A developer runs a `REQUEST_PLUS` `SELECT` right after a timeout and sees no Order.

**Answer:** `REQUEST_PLUS` aligns indexes with committed writes per Query rules; it does not resolve pending durable writes, transaction cleanup, or operation metadata. If evidence remains insufficient, keep `UNKNOWN`. Reconcile via the exact KV key and protocol in use.

### Exercise 11 — Default KV timeout vs. durable KV timeout

**Prompt:** The app raises `kvTimeout` from 2.5s to 5s, yet `DurabilityLevel.MAJORITY` mutations still time out.

**Answer:** Enhanced-durability KV uses `kvDurableTimeout` separately. Check replication/majority metrics, effective timeouts, cluster topology, SyncWrite limits, and budgets—not just `kvTimeout`.

### Exercise 12 — Why are per-attempt timeouts insufficient?

**Prompt:** HTTP budget is 5s, and the service retries `insert` three times with a 3s per-attempt timeout.

**Answer:** Total elapsed time can exceed 9s before even counting backoff. Worse, a mutation may become ambiguous on attempt 1, causing later attempts to duplicate or overwrite. Enforce overall deadlines and classify outcomes before retrying.

### Exercise 13 — Is `RequestCanceledException` unambiguous?

**Prompt:** A socket closes while a mutation is in flight, and the SDK throws `RequestCanceledException`.

**Answer:** Never assume zero side effects. Check `RetryReason`/`ErrorContext`, request lifecycle, and context; when uncertain, reconcile. Even a client closing an HTTP socket does not guarantee the DB mutation rolled back.

### Exercise 14 — Transaction commit errors

**Prompt:** The Java SDK throws `TransactionCommitAmbiguousException` after a transaction creating an Order and deducting stock.

**Answer:** The transaction **may** have passed its commit point. Never replay the full workflow, especially never re-charge payments. Use operation IDs, let transaction cleanup finish, reconcile order/stock/outbox, and act only once outcomes are safely confirmed.

### Exercise 15 — What does `unstagingComplete()==false` mean?

**Prompt:** `cluster.transactions().run(...)` returns a successful `TransactionResult` with `unstagingComplete() == false`.

**Answer:** The transaction reached its commit point while document unstaging cleanup is still proceeding. Never treat this as a rollback or retry. If non-transactional readers must observe all changes, wait or query per the transaction contract.

### Exercise 16 — Side effects inside transaction lambdas

**Prompt:** Code runs `cluster.transactions().run(ctx -> { ctx.insert(...); paymentProvider.charge(...); });`.

**Answer:** Unsafe if the transaction SDK retries the lambda. Payments could charge multiple times. Use provider idempotency keys, outboxes inside transactions, and deduplicating workers—never place non-idempotent side effects inside retryable SDK blocks.

### Exercise 17 — What should the API return when uncertain?

**Prompt:** `POST /orders` hits an ambiguous timeout; the system has durable operation tracking and a status endpoint.

**Answer:** Return `202 Accepted` with an operation ID/`Location` and state `NEEDS_RECONCILIATION`, declaring neither success nor failure. Without real durable tracking/continuation, never fake `202`; return a public error guiding retries with the **same idempotency key** per policy.

### Exercise 18 — Does HTTP 504 prove the mutation rolled back?

**Prompt:** The API gateway times out after 10s, yet the backend had already sent the request to Couchbase.

**Answer:** No. `504` only means the gateway missed an upstream response in time. The backend may have created the Order before the response was lost. Clients must reuse the same idempotency key/status lookup instead of minting a new Order ID.

### Exercise 19 — Why is reactive `retry()` dangerous?

**Prompt:**

```java
return orders.insert(key, body).retry();
```

**Answer:** If `orders` is a `ReactiveCollection`, Reactor re-issues the mutation on error signals; when the first attempt committed before losing the response, retrying creates conflicts or duplicate effects. Never apply to unknown writes; classify errors and reconcile.

### Exercise 20 — Reactive empty vs. timeout

**Prompt:** `ReactiveOrderRepository.findById` emits `Mono.empty()` on missing keys and `Mono.error(...)` on network timeouts.

**Answer:** Use `switchIfEmpty(Mono.error(new OrderNotFoundException(id)))` for absence, and `doOnError`/`onErrorMap` for specific exceptions. Never catch all errors with `onErrorResume(ex -> Mono.empty())`.

### Exercise 21 — How to read `ErrorContext`?

**Prompt:** Context reports `idempotent:true`, `retried:14`, `retryReasons:[ENDPOINT_NOT_AVAILABLE]` for a `GetRequest`.

**Answer:** The SDK treated the read as idempotent and retried repeatedly without finding an available endpoint. Investigate topology/networking/cluster health—never assume "document does not exist". Mask sensitive fields when logging context and remember its schema can change.

### Exercise 22 — TTL expiring idempotency markers

**Prompt:** Idempotency records expire after 10 minutes, while HTTP clients may retry for up to 24 hours.

**Answer:** Marker retention is too short. Late retries appear as brand-new requests and create duplicates. Align retention with retry windows and compliance, archiving completed states appropriately rather than setting zero or overly short TTLs.

### Exercise 23 — Two workers reconciling concurrently

**Prompt:** Two reconciler pods both see `UNKNOWN` and both prepare to publish `OrderCreated`.

**Answer:** Enforce atomic state transitions via CAS/transactions, outboxes, and consumer deduplication. A plain `status = UNKNOWN` field is not a mutex. If using leases with expiry/fencing, handle clock races and failovers rather than relying solely on cron schedules.

### Exercise 24 — Should Query timeout rise from 5s to 2m?

**Prompt:** SQL++ SELECT slows down after an index is dropped.

**Answer:** Not a root fix. Inspect `EXPLAIN`, index states, Query Service capacity, scan consistency, and query plans; size timeouts to SLAs and measured latencies. Raising timeouts expands request queues without restoring correctness.

### Exercise 25 — Same `requestId` with modified payload

**Prompt:** Client sends `REQ-101` with quantity 2, hits a timeout, then retries `REQ-101` with quantity 3.

**Answer:** Not the same logical operation. Fingerprint checks must detect the mismatch and return conflict; to order quantity 3, submit a new operation per API contract. Never let `requestId` trigger silent overwrites.

### Exercise 26 — Testing "wrote first, then timed out"

**Prompt:** Write a test where the fake DB stores the Order and then throws simulated ambiguity.

**Answer:** The fake port records the ID/`requestId` before throwing; assert the service preserves unknown outcome, reconciliation sees the same operation, **no second Order is created**, and payments never run twice. Never rely on live network cut timing to force the SDK into one exact exception.

## 30. Self-Check Questions

1. **What does `UnambiguousTimeoutException` guarantee?** The SDK is sure the request did not complete successfully within that operation's scope.
2. **What does `AmbiguousTimeoutException` guarantee?** Neither success nor failure; mutation outcome is unknown.
3. **Are timeouts always caused by the server failing to process requests?** No; responses can be lost after server processing.
4. **Is SDK `get` idempotent?** Treated as idempotent by the SDK.
5. **Does the SDK parse SQL++ text automatically to tell SELECT from UPDATE?** Not by default; use `QueryOptions.readonly(true)` for read-only queries.
6. **Can `readonly(true)` be used to execute UPDATE safely?** No; the server rejects mutations in read-only mode.
7. **Is same-body `upsert` always idempotent when other writers modify the document?** No; replays can overwrite newer state.
8. **After an ambiguous insert, why not mint a new document ID?** It risks duplicating the logical operation.
9. **Does one `exists(id)==false` prove a durable write cannot commit?** Not during pending sync writes or transaction ambiguity.
10. **Does `DocumentExistsException` on retry always come from another request?** No; the timed-out request itself may have created the document.
11. **How do you tell two requests sharing a key apart?** Compare tenant, operation, `requestId`, and canonical payload fingerprint.
12. **What question does CAS answer?** Is this document still at the exact version I read?
13. **Does CAS replace idempotency records?** No.
14. **Is `CasMismatchException` an ambiguous timeout?** No; it is a confirmed version conflict.
15. **Are delta stock-deduction mutations safe for blind retries?** No; they risk deducting twice.
16. **Does `kvTimeout` govern durable writes?** No; `kvDurableTimeout` is configured separately.
17. **What `kvTimeout` default do current Java SDK docs list?** `2.5s` in docs; verify at runtime.
18. **What `kvDurableTimeout` default do current Java SDK docs list?** `10s` in docs; verify at runtime.
19. **What `queryTimeout` default do current Java SDK docs list?** `75s` in docs; verify at runtime.
20. **Should budgets rely on per-attempt timeouts or overall deadlines?** Both, prioritizing overall deadlines so stacked attempts never breach SLAs.
21. **What does `ErrorContext` reveal?** Available request/retry/timing/service context, subject to change across SDK versions.
22. **Can `ErrorContext` be parsed as a stable schema?** No; docs mark it volatile.
23. **What does `RetryReason.CHANNEL_CLOSED_WHILE_IN_FLIGHT` hint?** Socket closed mid-flight; check mutation/idempotency semantics.
24. **Does `RequestCanceledException` guarantee zero side effects?** No.
25. **Can the Transactions SDK retry lambdas?** Yes, on eligible errors/transient conflicts.
26. **What does `TransactionCommitAmbiguousException` mean?** The transaction may have passed its commit point; outcome uncertain.
27. **Are `TransactionFailedException` and commit ambiguous identical?** No; failed indicates the commit point was not reached per contract.
28. **Is `unstagingComplete()==false` a rollback?** No; the transaction committed while cleanup continues.
29. **Should payment APIs be called inside transaction lambdas?** No, unless guarded by retry-safe idempotency/outbox patterns.
30. **Does HTTP `504` prove a DB write did not happen?** No.
31. **When is `202 Accepted` appropriate?** When real operation IDs/tracking and async continuation exist.
32. **Is pod-local memory sufficient for operation state?** No, across multi-pod deployments or restarts.
33. **Does `Mono.empty()` mean the same as `Mono.error(AmbiguousTimeoutException)`?** No.
34. **Is Reactor `retry()` on mutations dangerous?** Yes, because re-subscribing can dispatch the mutation again.
35. **Does `REQUEST_PLUS` replace idempotency or transaction reconciliation?** No.
36. **Which metrics are needed beyond timeout rate?** Ambiguous vs. unambiguous counts, reconciliation backlog/age, duplicate keys, and retry counts.
37. **How can ambiguous branches be tested deterministically?** Use a fake adapter that persists state before throwing simulated ambiguity, asserting final state and idempotency.
38. **Should timeouts be raised before checking root causes?** No; timeouts are symptoms—inspect metrics, plans, and networking first.

## 31. Comprehensive Case Study: Two Orders and Double Stock Deduction After One Timeout

### Business background

A user buys 2 units of `SKU-101`. The client sends:

```text
POST /orders
Idempotency-Key: REQ-101
tenant=shop-a, sku=SKU-101, quantity=2
```

Version 1 of the application does:

```text
1. inventory.available -= 2
2. orders.insert(randomOrderId, body)
3. payment.charge(amount)
4. return HTTP 201
```

When `insert` times out, the service catches every `RuntimeException` and returns HTTP `500`; the client generates `REQ-102` and retries. Lacking idempotency records, both requests run, deducting 4 stock and risking double charging.

### Failure timeline

```mermaid
sequenceDiagram
    participant Client
    participant API as Order API
    participant INV as Inventory KV
    participant ORD as Orders KV
    participant PAY as Payment API
    Client->>API: POST key=REQ-101
    API->>INV: Deduct 2 stock
    INV-->>API: Success
    API->>ORD: INSERT order::RANDOM-1
    ORD->>ORD: Order may have been created
    ORD--xAPI: Response lost
    API-->>Client: 500 (no operation status)
    Client->>API: POST key=REQ-102 (clicks retry)
    API->>INV: Deduct 2 more
    INV-->>API: Success
    API->>ORD: INSERT order::RANDOM-2
    ORD-->>API: Success
    API->>PAY: Charge
    PAY-->>API: Charge succeeded
    API-->>Client: 201
```

If payment had also executed on the first attempt before a response drop, double charging would occur too; this timeline shows just one possible failure mode. Generating fresh random order IDs is a major flaw: the database has no way to tell two Orders share one intent.

### Root-cause analysis

| Design flaw | Consequence |
| --- | --- |
| Deducting stock before confirming full workflow | Partial success when Order fails |
| No stable idempotency key across retries | Client spawns two intents for one action |
| Catching all `RuntimeException` as definite failure | Masks ambiguous outcomes |
| Fresh random Order ID per attempt | `insert` cannot prevent logical duplicates |
| Skipping request fingerprint/tenant checks | Key collisions become security bugs |
| No operation status/reconciliation | Unable to tell customer "was my order placed?" |
| No payment/email deduplication | External side effects fire twice |
| No ambiguity metrics | Incidents surface only via wrong stock/revenue |

### Safer redesign

1. Client mints **one idempotency key per checkout** and reuses it across network retries.
2. Service validates tenant/identity and canonical fingerprint, using a deterministic operation record/key.
3. When atomicity across Order, inventory, and outbox is needed, use a **Couchbase transaction** per SDK API; never invoke standalone KV SDK calls inside a transaction lambda assuming they join the transaction.
4. Keep non-idempotent payment/email calls out of transaction lambdas; use provider idempotency or outboxes + deduplicating workers.
5. On write timeout/commit ambiguity, return `NEEDS_RECONCILIATION` instead of claiming rollback or spawning a new Order.
6. Reconcilers verify key/tenant/fingerprint, wait for transaction cleanup/durability to settle, inspect state, and update via CAS/transactions.
7. Once committed, dispatch side effects keyed by stable operation ID; consumers must handle at-least-once delivery.
8. Monitor pending age, ambiguous error rates, retry counts, stock/order invariants, and payment charges per operation.

### Invariants to test

- Each `(tenantId, idempotencyKey, operationType)` maps to at most **one** logical Order within the retention window.
- A single `REQ-101` never deducts stock twice, regardless of HTTP client retries.
- An unconfirmed Order never returns a fabricated success response.
- Payment idempotency keys cannot be reused for conflicting payloads.
- Other tenants cannot inspect operation status.
- If services or reconcilers crash mid-flight, recovery resumes without creating duplicates.

**Core takeaway:** "Retry until timeouts stop" is an **availability** heuristic, not a **data-correctness** strategy. In distributed systems, recognize when side effects are uncertain and design contracts to resume safely.

## 32. Incident Runbook for Timeout Spikes

### First minute: classify before raising timeouts

1. **Identify operation and backend:** KV `get/insert/replace/remove`, SQL++ `SELECT/UPDATE`, durable write, or transaction.
2. **Identify result category:** success, unambiguous timeout, ambiguous timeout, durability ambiguity, transaction commit ambiguity, CAS conflict, or other error.
3. **Preserve operation identity:** masked request ID, tenant, fingerprint, order ID, and trace ID.
4. **Halt blind retries:** ensure API gateways, clients, and services stop firing extra non-idempotent mutations.
5. **Check idempotency/reconciliation state:** are `PENDING/UNKNOWN` operations durably persisted?
6. **Inspect `ErrorContext`/SDK metrics:** request type, retry reasons, elapsed time, endpoint health—without printing raw sensitive fields.
7. **Inspect cluster:** network, vBucket topology, rebalance/failover, replicas, Query/Index Services, durable-write contention.
8. **Reconcile on evidence:** exact keyspace/key, owner/fingerprint, transaction/durability state; avoid premature conclusions.
9. **Shed/limit load:** when reconciliation backlogs grow, engage backpressure/rate limits/circuit breakers and alert.
10. **Verify recovery:** logical Order counts, stock invariants, outbox/payments, retry rates, and SLAs before declaring resolution.

### Action selection table

| Observed evidence | Classification | Action |
| --- | --- | --- |
| SDK read unambiguous timeout, endpoint recovering | Transient read failure | Bounded read retry within overall deadline |
| SDK insert ambiguous timeout, key with same request ID committed | Reconciled success | Return saved result; never re-insert |
| SDK insert ambiguous timeout, key absent during pending durable write | Outcome still unknown | Wait for settle and re-check |
| SDK insert ambiguous timeout, proven not applied, business budget left | Eligible for mutation retry | Guarded retry under same operation identity; do not replay external side effects |
| KV `CasMismatchException` | Version conflict | Reload and re-evaluate business rules; never write stale CAS |
| Query `SELECT` timeout while index building | Availability/index | Wait for readiness/optimizer plan; no infinite retries |
| Transaction commit ambiguous | Uncertain commit point | Reconcile via transaction state/cleanup and operation ID |
| Backend TLS/RBAC failure | Config/security | Fix certs/roles; never treat as load timeout |
| Reconciliation past SLA lacking proof | Unresolved | Keep `UNKNOWN`, alert, escalate to manual workflow |

### When does reconciliation stop?

Define explicit exit criteria:

- Proven **success** with matching result identity.
- Proven **confirmed failure** where policy permits safe retry.
- Automatic reconciliation window expires still **UNKNOWN** → escalate to manual workflow; **never assume failure**.
- Operation canceled at business level while DB may have committed → run compensation/recovery rather than simply deleting the status record.

A reconciliation task is never "done" simply because it called `get` or hit an attempt counter; conclusions require **outcome evidence**.

## 33. Project Adoption Checklist

- [ ] Separate `UnambiguousTimeoutException` from `AmbiguousTimeoutException` at the right API boundaries.
- [ ] Never treat `TimeoutException` as "definitely not written".
- [ ] Handle `DurabilityAmbiguousException` and `TransactionCommitAmbiguousException` explicitly.
- [ ] Never equate `RequestCanceledException` with automatic rollback.
- [ ] Understand SDK idempotency for `get/exists/lookupIn` and Query `readonly(true)`.
- [ ] Never blindly retry `insert/upsert/replace/remove` after unknown outcomes.
- [ ] Never replay side-effecting SQL++ `UPDATE/DELETE/INSERT` after timeouts without reconciling.
- [ ] Propagate stable operation IDs/idempotency keys end-to-end across HTTP → service → DB/external calls.
- [ ] Validate canonical request fingerprints to catch key reuse with altered payloads.
- [ ] Enforce tenant/owner authorization across writes, status lookups, and reconciliation.
- [ ] Persist operation state durably—never solely in pod-local `ConcurrentHashMap`.
- [ ] Use atomic CAS/transaction transitions when multiple reconcilers operate concurrently.
- [ ] Never conclude abort from a single `exists=false` read during durability/transaction ambiguity.
- [ ] Set TTL/retention long enough for retry windows and investigations.
- [ ] Use transactions or explicit state machines when business mutations span collections.
- [ ] Never put non-idempotent payment/email/event calls inside retryable transaction lambdas.
- [ ] Use outboxes + consumer deduplication to emit events after confirmed state.
- [ ] Handle stale CAS separately from timeout ambiguity.
- [ ] Verify active `kvTimeout`, `kvDurableTimeout`, and `queryTimeout` at runtime.
- [ ] Align **overall** deadlines and retry budgets across gateway, service, and SDK.
- [ ] Apply backoff/jitter, transient filters, and load guards on read retries to prevent retry storms.
- [ ] Never use blanket `onErrorResume(ex -> Mono.empty())` in reactive code.
- [ ] Never attach unbounded `retry()` to reactive mutations.
- [ ] Distinguish confirmed success, confirmed failure, and unknown outcome in HTTP responses.
- [ ] Return `202 Accepted` only when real status tracking/continuation exists.
- [ ] Separate ambiguous, unambiguous, durability/transaction, and reconciliation backlog/age in metrics/logs.
- [ ] Mask `ErrorContext` so raw requests, documents, queries, and tokens never leak.
- [ ] Write unit tests for "server wrote then timed out" and "pre-dispatch timeout".
- [ ] Write lab integration tests for CAS, duplicate keys, durability, and SQL++.
- [ ] Maintain manual reconciliation and escalation runbooks when `UNKNOWN` exceeds SLAs.

## Official References

- [Couchbase Java SDK — Handling Errors](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): `AmbiguousTimeoutException`, `UnambiguousTimeoutException`, `RetryStrategy`, idempotency, `ErrorContext`, and reactive retries.
- [Couchbase Java SDK — Error Messages](https://docs.couchbase.com/java-sdk/current/ref/error-codes.html): ambiguous/unambiguous timeout classification, `DurabilityAmbiguous`, and other KV/Query exceptions.
- [Couchbase Java SDK — Client Settings](https://docs.couchbase.com/java-sdk/current/ref/client-settings.html): `kvTimeout`, `kvDurableTimeout`, `queryTimeout`, default timeouts, and configuration precedence.
- [Couchbase Java SDK — Data Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, `insert`, `upsert`, `replace`, `remove`, durability, and CAS.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): `QueryOptions.readonly(true)`, per-query timeouts, parameter binding, and scan consistency.
- [Couchbase Java SDK — Transactions Error Handling](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions-error-handling.html): `TransactionCommitAmbiguousException`, `TransactionFailedException`, and `unstagingComplete()`.
- [Couchbase Java SDK — Transactions API](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transaction lambdas, in-transaction KV operations, durability, and commits.
- [Couchbase Server — Durability](https://docs.couchbase.com/server/current/learn/data/durability.html): SyncWrite lifecycle, majority/persistence, and handling ambiguous outcomes.
- [Couchbase Java SDK — Data Durability and Consistency](https://docs.couchbase.com/java-sdk/current/concept-docs/data-durability-acid-transactions.html): opaque CAS tokens, durability, and concurrency.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): Repositories, mapping, and queries.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Id`, `@Version`, CAS, scope, and collection mapping.
- [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `CouchbaseTemplate` and entity operations.
- [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `onErrorMap`, `onErrorResume`, `doOnError`, and `retryWhen`.
- [Spring Framework — REST Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): `ProblemDetail` and HTTP error handling.

**Key takeaway:** `UnambiguousTimeoutException` indicates the SDK has evidence the request **did not succeed**, whereas `AmbiguousTimeoutException` indicates it is **unknown whether the mutation applied**. `DurabilityAmbiguousException` and `TransactionCommitAmbiguousException` require protocol-specific reconciliation. A client timeout or HTTP `504` does not automatically roll back dispatched writes; CAS does not replace idempotency keys; and repeated `upsert`s can clobber other writers. Combine **deterministic IDs + fingerprints + durable state records + CAS/transactions/outboxes + reconciliation**, enforce overall deadlines, inspect `ErrorContext`/retry reasons safely, and retry only with proven safety. The goal is not merely eliminating timeouts, but **preventing duplicate orders, preventing double stock deductions, and handling unknown outcomes cleanly**.
