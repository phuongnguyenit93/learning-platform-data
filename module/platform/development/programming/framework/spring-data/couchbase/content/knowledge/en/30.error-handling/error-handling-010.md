# Transaction Error Handling and Checking Commit Probability in Spring Data Couchbase

> **Goal:** Understand Couchbase Distributed ACID Transactions, transaction attempts, ATR (Active Transaction Record), staged mutations, commit point, and unstaging; distinguish `TransactionFailedException`, `TransactionExpiredException`, and `TransactionCommitAmbiguousException`; correctly interpret `TransactionResult.unstagingComplete()`; handle Java SDK and Spring Data Couchbase (`@Transactional`, Repository, `CouchbaseTemplate`, reactive) errors; and verify commit probability using business evidence, idempotency keys, outbox, and reconciliation instead of blind retries.

In the **SPRING_DATA_COUCHBASE** module, we build the Couchbase data access layer using document mapping, Repositories, `CouchbaseTemplate`, and SQL++, working with buckets/scopes/collections and indexes while controlling TTL, CAS, durability, transactions, and reactive APIs to achieve correctness and operability. The **Error Handling** chapter focuses on how a Java application reacts when an operation does not reach a deterministic outcome. For transactions, the hardest problem is usually **whether the changes have passed the atomic commit point**, rather than simply “whether an exception was observed.”

**Real-world scenario:** A user orders 2 items. The service wants to perform three changes together: create an Order, decrement inventory, and write an outbox event. When the connection drops right at commit time, the SDK returns an error. If the service assumes “exception means rollback” and retries placing the order with a new ID, inventory or payment may be applied twice. If the service assumes “it definitely committed,” it may return success for an Order that was never created. We need a way to **preserve the unknown state and reconcile safely**.

## 1. Outcome Map of a Transaction

| Outcome at the Java boundary | Meaning regarding the commit point | Can the Order be declared committed? | Appropriate action |
| --- | --- | --- | --- |
| `TransactionResult` returned successfully | **Commit point reached** | Yes, per DB transaction | Check `unstagingComplete()` if non-transactional visibility is needed |
| `TransactionFailedException` | **Definitely did not reach the commit point** | No | Inspect `cause`, classify business/infrastructure error; SDK has attempted rollback |
| `TransactionExpiredException` | **Definitely did not reach the commit point** | No | Inspect deadline, contention, and retries; avoid blind business retries |
| `TransactionCommitAmbiguousException` | **Unknown whether the commit point was reached** | Cannot conclude yet | Preserve `UNKNOWN` state; reconcile via operation identity and protocol |
| Transaction did not run | No transaction commit | No | Fix bootstrap/auth/config, then execute when safe |

**Key point:** `TransactionFailedException`/`TransactionExpiredException` establish that the transaction **did not reach the commit point**. The SDK might not have finished cleaning up every trace of staged mutations at the exact moment it throws the exception, but the protocol guarantees that the attempt’s changes **are not considered committed** to actors. Commit ambiguity is the opposite: **a successful commit cannot be ruled out**.

### A Transaction Is Not the Entire Distributed Workflow

A Couchbase transaction protects **database changes executed through the transaction context**, and does not automatically cover:

- payment gateway calls or sending emails;
- HTTP requests to other services;
- publishing messages directly to a broker outside Couchbase;
- regular KV commands called via `collection.insert(...)` instead of `ctx.insert(...)` inside the transaction lambda;
- logic running before or after the transaction.

Therefore, “a transaction definitely failed” **does not mean every side effect across the entire business workflow rolled back**. Avoid non-idempotent side effects inside a lambda that the SDK may re-execute.

## 2. Example Data Architecture

The storefront application uses three collections in the `commerce` bucket:

```text
Couchbase Cluster
└── Bucket: commerce
    └── Scope: sales
        ├── Collection: orders
        │   └── order::shop-a::ORD-101
        ├── Collection: inventory
        │   └── stock::shop-a::SKU-101
        └── Collection: outbox
            └── evt::shop-a::REQ-101
```

The `PlaceOrder` transaction must create an Order, decrement stock, and write an outbox record in **one transaction**. Document keys are deterministic per tenant and operation ID to support reconciliation.

**Order** — key `order::shop-a::ORD-101`:

```json
{
  "_class": "sales-order",
  "schemaVersion": 1,
  "orderId": "ORD-101",
  "tenantId": "shop-a",
  "requestId": "REQ-101",
  "sku": "SKU-101",
  "quantity": 2,
  "state": "CREATED",
  "createdAt": "2026-11-25T03:00:00Z"
}
```

**Inventory** — key `stock::shop-a::SKU-101`:

```json
{
  "tenantId": "shop-a",
  "sku": "SKU-101",
  "available": 12,
  "reserved": 0,
  "lastReservationId": null
}
```

**Outbox** — key `evt::shop-a::REQ-101`:

```json
{
  "eventId": "REQ-101",
  "eventType": "OrderCreated",
  "tenantId": "shop-a",
  "orderId": "ORD-101",
  "publishState": "PENDING",
  "schemaVersion": 1
}
```

These JSON documents are lab data only. `_class` is an illustrative Spring Data type discriminator (name/alias can vary by converter). Document ID, CAS, and TTL belong to Couchbase metadata, not necessarily JSON fields. **A request ID belonging to another tenant must never grant lookup or overwrite access merely because the document key can be guessed.**

## 3. Transaction Attempt, ATR, and Staged Mutations

Each execution of the transaction lambda creates an **attempt**. The SDK may re-run the lambda when it detects a conflict or transient error it can retry. A **transaction** can therefore consist of multiple attempts before returning a final outcome.

Three core components:

| Component | Role | Should the application modify it directly? |
| --- | --- | --- |
| **ATR (Active Transaction Record)** | Stores attempt metadata and commit state | **No**; managed by SDK/cleanup |
| **Staged mutation** | Pending write version temporarily stored in XATTR, not yet applied to the regular JSON body | **No**; do not modify or delete `txn` XATTR |
| **Commit point** | Atomic operation updating the attempt state in the ATR | Performed solely by the transaction protocol/SDK |
| **Unstaging** | Applies staged changes into the committed document body for non-transactional readers | Managed by SDK cleanup; may happen after commit |

ATR documents usually carry the prefix `_txn:atr-`, created automatically in the metadata collection; they are **not** an audit log or transaction journal for business logic to edit directly. Server/SDK documentation treats the ATR as the **single point of truth** of the transaction protocol.

### Overall Model

```mermaid
flowchart TD
    A["Begin transaction"] --> B["Attempt: ctx.get / ctx.insert / ctx.replace"]
    B --> C["Staged mutations + ATR entry"]
    C --> D{"Attempt succeeded?"}
    D -->|No, retryable| E["Rollback attempt, retry lambda"]
    E --> B
    D -->|Non-retryable| F["TransactionFailed/Expired<br/>commit point not reached"]
    D -->|Yes| G["Commit point: atomic ATR update"]
    G --> H["Unstaging each document"]
    H --> I["TransactionResult"]
    G -. "Response/connection lost" .-> J["TransactionCommitAmbiguous<br/>commit point uncertain"]
    J --> K["Cleanup: finish commit or rollback"]
```

The nodes in the diagram describe the **logical lifecycle**; they do not guarantee the SDK throws an exception at an exact node or that cleanup completes synchronously. The critical milestone remains the **ATR commit point** and whether the client knows for certain if it occurred.

### Metadata Collection Location

By default, the ATR typically resides in `_default._default` of the bucket containing the first mutated document in the transaction. Projects can also configure a dedicated metadata collection. **Do not delete the default collection or metadata collection while transactions still use ATRs there**; doing so can disrupt cleanup, commit capability, and recovery.

## 4. Commit Point and Data Visibility

Before the commit point, staged changes are held in metadata/XATTR. After the commit point, **transaction-aware readers** use the ATR to observe the committed state; **non-transactional readers** may still see the old body until the documents are unstaged.

```mermaid
sequenceDiagram
    participant Tx as Transaction SDK
    participant CB as Couchbase
    participant TR as Transaction-aware reader
    participant KV as Non-transactional KV reader
    Tx->>CB: ctx.replace(stock), ctx.insert(order)
    Note over CB: Staged mutations in XATTR
    KV->>CB: get(stock)
    CB-->>KV: Old body
    Tx->>CB: Commit attempt (ATR update)
    Note over CB: Commit point reached
    TR->>CB: Transactional read
    CB-->>TR: New committed state
    KV->>CB: get(stock), not yet unstaged
    CB-->>KV: May still return old body
    CB->>CB: Async unstaging completes
    KV->>CB: get(stock)
    CB-->>KV: New state
```

**Do not use a single `collection.get(id)` returning the old body to conclude that a timed-out transaction definitely did not commit.** It may have committed in the ATR but not yet finished unstaging. Conversely, do not treat the presence of a new Order key in JSON as sufficient proof that all downstream side effects (payment, notification) have also completed.

### Which Perspective Reads Accurately?

- **Within the same attempt:** `ctx.get` observes the transaction’s own staged writes (*read your own writes*).
- **Another transaction-aware reader:** after the commit point, can read the committed state per the transaction protocol.
- **Regular KV/SQL++ outside a transaction:** must account for unstaging time and index consistency; may not observe all updates at the exact same instant.
- **System management/ATR inspection:** reserved for the SDK and controlled operational runbooks, not for business apps to read/edit `_txn:atr-*` instead of transaction APIs.

Atomicity and immediate visibility across **all** non-transactional APIs are not synonymous. Projects must design APIs, status endpoints, and read models suited to business requirements.

## 5. Three Transaction Outcome Exceptions in the Java SDK

These exceptions belong to package `com.couchbase.client.java.transactions.error`:

```java
import com.couchbase.client.java.transactions.error.TransactionFailedException;
import com.couchbase.client.java.transactions.error.TransactionExpiredException;
import com.couchbase.client.java.transactions.error.TransactionCommitAmbiguousException;
```

| Type | What does the SDK know for sure? | Rollback/cleanup | API/side-effect rule |
| --- | --- | --- | --- |
| `TransactionFailedException` | Did not pass the commit point; usually fast failure | SDK attempts rollback; cleanup may continue | Do not report Order committed; preserve cause |
| `TransactionExpiredException` | Did not pass the commit point; retries/timeout exhausted | Attempt rolled back, staged metadata cleaned up | Do not report commit; inspect timeout and contention |
| `TransactionCommitAmbiguousException` | Unknown whether the commit point was reached | Cleanup eventually finishes commit or rollback | **Do not re-run** Order creation/stock hold/payment |

Couchbase documentation clearly distinguishes `TransactionFailedException` (fast failure), `TransactionExpiredException` (transaction timeout exhausted), and `TransactionCommitAmbiguousException`. The SDK may automatically retry transient errors **before** one of these three exceptions reaches the application. Do not infer from an inner SQL++/KV exception that the entire transaction has the same state.

### `TransactionFailedException`

For example, inside an attempt, business logic detects insufficient stock:

```java
public class InsufficientStockException extends RuntimeException {
    public InsufficientStockException(String message) {
        super(message);
    }
}
```

```java
try {
    cluster.transactions().run(ctx -> {
        var stock = ctx.get(inventory, "stock::shop-a::SKU-101");
        int available =
            stock.contentAsObject().getInt("available");
        if (available < 2) {
            throw new InsufficientStockException("Not enough stock");
        }
        // Other transaction operations...
    });
} catch (TransactionCommitAmbiguousException ambiguous) {
    // Outcome undetermined; do not treat as out of stock.
    throw new OrderCommitUnknownException(ambiguous);
} catch (TransactionFailedException failed) {
    if (failed.getCause() instanceof InsufficientStockException) {
        throw (InsufficientStockException) failed.getCause();
    }
    throw new OrderTransactionFailureException(failed);
}
```

`OrderCommitUnknownException` and `OrderTransactionFailureException` are application-defined exceptions. The SDK can wrap a business exception in `getCause()`, but **not every cause is business validation**: it could be `DocumentExistsException`, `DocumentNotFoundException`, contention, mapping/serialization, or network failure.

### `TransactionExpiredException`

This occurs when the transaction’s time budget expires after retries/waiting, **without reaching the commit point**. It differs from a generic HTTP client timeout. If a gateway returns HTTP 504 while a transaction is committing, the gateway timeout does not determine the transaction outcome; only when the SDK actually throws `TransactionExpiredException` per its contract do you have evidence that the transaction attempt **did not commit**.

A timeout can exceed the exact configured duration if a blocking operation inside the lambda or a KV operation started right near the deadline. Do not design business logic assuming a timer halts every instruction at the exact configured millisecond.

### `TransactionCommitAmbiguousException`

This error occurs near the **atomic commit** operation when the client cannot determine whether updating the ATR succeeded. If the commit was reached, cleanup will complete unstaging; if not, cleanup handles rollback. Those are two valid protocol branches, and the application **cannot guess one branch arbitrarily**.

Do not do this:

```java
// Anti-pattern: creating a new logical Order after an ambiguous commit.
catch (TransactionCommitAmbiguousException ex) {
    return placeOrderWithNewRandomId(request);
}
```

The right approach is to preserve **a stable operation identity**, record `COMMIT_UNKNOWN` state (in a durably designed tracking system), and reconcile. The SDK documentation’s mention of retrying **later** does not authorize immediately retrying a non-idempotent workflow.

## 6. `TransactionResult`: Committed but Unstaging Incomplete

The Java SDK returns `TransactionResult` when `transactions().run(...)` succeeds:

```java
import com.couchbase.client.java.transactions.TransactionResult;

TransactionResult result = cluster.transactions().run(ctx -> {
    ctx.insert(orders, "order::shop-a::ORD-102",
        JsonObject.create()
            .put("orderId", "ORD-102")
            .put("requestId", "REQ-102")
            .put("tenantId", "shop-a"));
});

if (result.unstagingComplete()) {
    // All documents have been unstaged.
} else {
    // Commit point reached, but unstaging is still continuing.
}
```

Both branches **have committed** according to the transaction protocol. `unstagingComplete() == false` is not a rollback and should not cause the service to re-send `ctx.insert`. If an API uses transactional reads, it can observe the new state before unstaging finishes; if an API relies immediately on non-transactional KV/SQL++ reads, it must have an appropriate waiting/checking policy.

### Three States That Must Not Be Conflated

| Signal | Commit point | Unstaging | Accurate message |
| --- | --- | --- | --- |
| `run()` success + `unstagingComplete()==true` | Reached | Complete | “Transaction committed, unstaged” |
| `run()` success + `unstagingComplete()==false` | Reached | May still be pending | “Transaction committed; cleanup continuing” |
| `TransactionCommitAmbiguousException` | **Unknown** | Depends on outcome/cleanup | “Transaction outcome unknown” |

### If Regular Readers Must See the Full Result

For instance, a fulfillment system uses a regular KV reader to read Order and Stock. If those readers need to observe the new state immediately after commit, you can:

1. Use transaction-aware reads via the appropriate API;
2. Use events/outbox that only publish once the state is sufficiently ready;
3. Perform bounded polling of the relevant documents after `unstagingComplete()==false` (never conclude rollback from a single read);
4. If the deadline expires, report “committed but not yet fully visible” to internal services rather than retrying the transaction.

Do not modify `txn` XATTR or the ATR directly to “make unstaging faster.”

## 7. Writing a Proper KV Transaction via `ctx`

Full example of an Order creation and inventory reservation flow, prior to calling a payment provider:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionResult;
import com.couchbase.client.java.transactions.TransactionGetResult;

public TransactionResult reserveAndCreateOrder(
        Cluster cluster,
        Collection orders,
        Collection inventory,
        Collection outbox,
        String orderKey,
        String stockKey,
        String eventKey,
        String tenantId,
        String requestId,
        int quantity) {

    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }

    return cluster.transactions().run(ctx -> {
        TransactionGetResult current = ctx.get(inventory, stockKey);
        JsonObject stock = current.contentAsObject();
        int available = stock.getInt("available");
        if (available < quantity) {
            throw new InsufficientStockException("Not enough stock");
        }

        stock.put("available", available - quantity);
        stock.put("reserved",
            stock.getInt("reserved") + quantity);
        ctx.replace(current, stock);

        JsonObject order = JsonObject.create()
            .put("tenantId", tenantId)
            .put("requestId", requestId)
            .put("quantity", quantity)
            .put("state", "CREATED");
        ctx.insert(orders, orderKey, order);

        JsonObject event = JsonObject.create()
            .put("tenantId", tenantId)
            .put("eventId", requestId)
            .put("orderKey", orderKey)
            .put("publishState", "PENDING");
        ctx.insert(outbox, eventKey, event);
    });
}
```

**Assumptions:** `stock.available`/`reserved` are valid numbers; `stockKey`, `orderKey`, and `eventKey` are **constructed/validated from a trusted tenant context**, never trusting raw query parameters directly. This sample omits the service layer, domain exception imports, and cluster configuration; it accurately demonstrates **how to use the transaction context**, not a complete production-ready project.

**Important:** if the lambda is retried, `ctx.get` re-reads inventory and recomputes quantities based on the latest state. This helps resolve conflicts across attempts. The three `ctx` mutations belong to the same transaction. If a `ctx.insert` encounters an already existing ID, the attempt fails and requires classifying `getCause()` or checking an external idempotency record.

### Anti-Pattern: Calling Regular SDK KV Inside the Lambda

```java
cluster.transactions().run(ctx -> {
    // WRONG: not part of the running transaction!
    orders.insert("order::shop-a::ORD-103",
        JsonObject.create().put("state", "CREATED"));

    // Only the transaction API is valid for atomic business operations.
    var stock = ctx.get(inventory, "stock::shop-a::SKU-101");
    // ...
});
```

Here `orders.insert(...)` is a regular KV mutation; it **does not roll back with the transaction** and can execute multiple times when the lambda is retried. You must use `ctx.insert(orders, key, body)`, and apply the same rule to `get`/`replace`/`remove` if they should participate in the transaction.

## 8. Errors Inside the Lambda: Catch Exception or Halt the Attempt?

Java SDK documentation warns that once a **transactional KV mutation** inside an attempt fails, the attempt typically **cannot continue**; any subsequent operations and commit will fail. The SDK may decide to roll back and retry a new attempt. **Notable exception:** `ctx.get` reporting a missing document can be caught to handle optional business logic; per JavaDoc, certain `ctx.query` errors can also be caught/ignored by the application while allowing the attempt to continue. Do not extend this exception to all transactional KV mutations.

### Example: `ctx.get` Missing Document

```java
import com.couchbase.client.core.error.DocumentNotFoundException;

cluster.transactions().run(ctx -> {
    try {
        var maybeVoucher =
            ctx.get(vouchers, "voucher::shop-a::NEWUSER");
        // If present, apply voucher within the same attempt.
    } catch (DocumentNotFoundException notFound) {
        // An acceptable business branch:
        // do not apply voucher, continue the transaction.
    }

    // Subsequent transactional steps only when contract permits.
});
```

`vouchers` is an assumed declared `Collection`. Do not extrapolate this pattern into:

```java
// Anti-pattern: catch all errors and keep going even though the attempt already failed.
try {
    ctx.insert(orders, orderKey, orderBody);
} catch (Exception ex) {
    logger.warn("ignored transaction insert failure");
}
ctx.insert(outbox, eventKey, eventBody);
```

If `ctx.insert` failed, the attempt state has usually already been marked for rollback by the SDK; subsequent calls cannot simply “proceed as normal.” Swallowing the exception hides the root cause and risks creating an orphan event without an Order. If the failure is unacceptable, let the SDK handle rollback/retry or throw a clearly named business exception.

### The `ctx.query` Exception Is Not a License to Swallow Errors

`TransactionAttemptContext.query(...)` JavaDoc allows callers to **choose to catch and ignore certain query errors**, unlike KV mutation errors which fail the attempt. However, only continue when the error truly represents optional business semantics and the transaction state remains valid. For example, an optional `SELECT` query failing to find a keyspace is a **configuration error**, not “no record found”; handle the root cause rather than masking it with `catch (Exception) { }`.

### Programming Bugs Also Fail Transactions

A `NullPointerException`, conversion error, or validation exception thrown inside the lambda is also an **attempt failure** and will not magically fix itself via retries. Record the class/cause while ensuring raw documents containing sensitive data are not logged; fix the schema source or code.

### Domain Rejections Differ from Database Outages

For example, `InsufficientStockException` occurs after validly reading inventory and checking an invariant; it is not a transient infrastructure fault. It can map to HTTP `409 Conflict` or `422 Unprocessable Entity` depending on the API contract. By contrast, `TransactionFailedException` caused by `AuthenticationFailureException` or a missing index requires operational investigation and must not all be mapped to “out of stock.”

## 9. Transaction SDK Retries and the Difference Between Attempt and Workflow

The SDK can retry **an operation**, and then retry **the entire lambda** when it detects a conflict it believes is resolvable (such as two transactions updating the same document concurrently). The lambda may run more than once even though the application calls `transactions().run(...)` only once.

```text
One application call:
  transactions().run(lambda)

  Attempt A
    read stock=12
    stage reserved=2
    conflict -> rollback/retry

  Attempt B
    read stock=10
    stage reserved=2
    insert order + outbox
    commit point -> success
```

### Implications for Side Effects

Do not place external non-DB operations directly inside the lambda:

```java
cluster.transactions().run(ctx -> {
    var stock = ctx.get(inventory, stockKey);
    ctx.replace(stock, updatedStock);

    paymentProvider.charge(card, amount);  // WRONG if non-idempotent.
    emailSender.send(receipt);              // WRONG.
    messageBroker.publish(orderEvent);      // WRONG.
});
```

If the lambda retries, payment/email/event can execute multiple times; if the transaction fails, side effects outside Couchbase **do not roll back**. Instead, write an outbox record via `ctx.insert` alongside Order/Stock and use a separate publisher with deduplication, plus an idempotency key supported by the payment provider.

### Do Not Blindly Retry the Entire Service Method on Commit Ambiguity

```java
// Anti-pattern: @Retryable or RetryTemplate applied to all RuntimeExceptions
// can re-run the transaction after TransactionCommitAmbiguousException.
public OrderResponse placeOrder(CreateOrderRequest request) {
    cluster.transactions().run(ctx -> {
        // ...
    });
    return new OrderResponse(...);
}
```

If a service wraps all errors in a retry framework without isolating commit ambiguity, a transaction that **already committed with a lost response** can be re-executed as a second business command. Exclude commit ambiguity from “blind” retries, preserve an idempotency key/fingerprint, and reconcile first.

## 10. When Commit Occurred but the Client Does Not Know Yet

```mermaid
sequenceDiagram
    participant Service
    participant SDK
    participant CB as Couchbase
    participant Reconciler
    Service->>SDK: transactions().run(...)
    SDK->>CB: Stage Order/Inventory/Outbox
    SDK->>CB: Commit ATR entry
    CB->>CB: ATR marked COMMITTED
    CB--xSDK: Response lost after commit point
    SDK-->>Service: TransactionCommitAmbiguousException
    Service->>Reconciler: Mark logical operation UNKNOWN
    CB->>CB: Cleanup/unstaging
    Reconciler->>CB: Read via supported APIs
    CB-->>Reconciler: Evidence Order + stock + outbox committed
    Reconciler-->>Service: Confirm operationId completed
```

The **symmetric case** can also happen: the ATR commit did not occur before timeout, so cleanup rolls back staged changes. Because the SDK cannot tell which path took place in that window, the application must allow **both conclusions** rather than guessing based on a lost response.

### Do Not Read `txn` XATTR Directly and Mutate State

ATR/XATTR are **protocol metadata**, not a supported end-user API for checking orders. Only SDK/cleanup and authorized operational tools should interact with this metadata per documentation. Business code must not:

- run SQL++ `UPDATE` against an ATR to mark it `COMMITTED`;
- delete `_txn:atr-*` to “release locks”;
- edit or strip the `txn` field on documents;
- recreate the metadata collection during a conflict without verifying backup/recovery;
- infer transaction status from an internal attribute whose format is not guaranteed stable across SDK versions.

To check **commit probability**, prefer **business evidence written inside the same transaction** (Order + outbox + request ID), use transactional reads, and verify after cleanup when needed. If evidence is insufficient, the proper state is **UNKNOWN**, not SUCCESS/FAILED.

## 11. Timeouts and Transaction Configuration

Java SDK documentation specifies a **default transaction timeout of 15 seconds** in standard configurations. You can configure it globally or per transaction, though increasing the timeout **does not eliminate ambiguity**.

### Global SDK Configuration

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;
import java.time.Duration;

Cluster cluster = Cluster.connect(
    connectionString,
    ClusterOptions.clusterOptions(username, password)
        .environment(env -> env.transactionsConfig(
            tx -> tx.timeout(Duration.ofSeconds(30))
        ))
);
```

`connectionString`, `username`, and `password` are secure configuration/secret variables; never hardcode literal credentials in code. Older SDK releases also had `TransactionsConfig.timeout(...)` factories, whereas Java SDK 3.13 recommends the callback builder shown here to avoid deprecated static factories. Verify the version and runtime configuration of your project.

### Per-Transaction Configuration

```java
import static com.couchbase.client.java.transactions.TransactionOptions.transactionOptions;

TransactionResult result = cluster.transactions().run(ctx -> {
    // Transactional KV/query operations
}, transactionOptions().timeout(Duration.ofSeconds(25)));
```

### Trade-Offs of Increasing the Timeout

- **Benefit:** gives the SDK more time to handle conflicts, rebalances, or transient failures.
- **Cost:** staged documents may be held in a transaction longer, increasing contention for other writers.
- **Not sufficient:** if the connection drops right at ATR commit, ambiguity can still happen.
- **Not exact:** a blocking call or KV timeout inside the lambda can push total elapsed time past the configured budget.
- **Does not replace business deadlines:** the HTTP gateway may already time out before the transaction, causing the client to retry with a new request.

Choose timeouts based on P95/P99 transaction duration, document count and cross-node operations, network/replica health, contention levels, and business SLA. Do not raise it to several minutes simply because “transactions occasionally fail” without classifying the root cause.

## 12. Durability, Replicas, and Single-Node Environments

Couchbase Distributed Transactions rely on durable writes in the protocol. On a self-managed **single-node** cluster with a bucket configured with `replica=1`, durability requiring majority/replicas cannot be satisfied, resulting in `DurabilityImpossibleException` and transaction failure; SDK docs explain how to adjust replica counts appropriately for development environments.

| Symptom | Investigation path | What not to do |
| --- | --- | --- |
| Single-node lab transactions always fail | Bucket replica count, Server version | Skip transaction validation and conclude the code is buggy |
| Durable writes time out | Replica availability, node health, SyncWrite | Arbitrarily lower durability in production |
| `TransactionExpiredException` | Timeout, contention, rebalance, network | Retry unboundedly over HTTP |
| `TransactionCommitAmbiguousException` | Failure right at commit point / lost response | Assume rollback and re-run |
| Slow unstaging | Cleanup threads, cluster load, active transaction count | Manually delete ATR or `txn` XATTR |

On Couchbase Capella single-node setups, replica defaults may differ from self-managed clusters; inspect actual cluster configuration instead of applying a blanket single-node rule. Keeping node clocks synchronized via NTP also keeps metadata cleanup/expiry predictable; clock skew alone does not automatically mean ACID is broken.

## 13. How Spring Data Couchbase `@Transactional` Participates in Transactions

Spring Data Couchbase supports integrating Couchbase Transactions across compatible Repository/Template operations. You can use `@Transactional` on a Spring-managed service, `CouchbaseTransactionalOperator`, or SDK transaction lambdas. **Transaction manager configuration and per-API participation depend on the Spring Data Couchbase version**; you cannot simply annotate an arbitrary class with `@Transactional` and assume every call is atomic.

### Entity with CAS Version

Spring Data Couchbase Transactions documentation requires the entity to have `@Version Long` to hold the CAS (wrapper `Long`; do not assume primitive `long` works across all versions):

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.Scope;

@Document
@Scope("sales")
@Collection("orders")
@TypeAlias("sales-order")
public class SalesOrder {
    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String requestId;
    private String state;

    public SalesOrder() {}
    // Constructors/getters/setters required by mapping.
}
```

The `commerce` bucket comes from Spring Data configuration. Entities/Repositories must point to the **correct scope/collection** per design; if raw SDK or outbox writes target another collection, declare it explicitly.

### Spring-Managed Service

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {
    private final SalesOrderRepository orderRepository;
    private final OutboxRepository outboxRepository;

    public OrderApplicationService(
            SalesOrderRepository orders,
            OutboxRepository outbox) {
        this.orderRepository = orders;
        this.outboxRepository = outbox;
    }

    @Transactional
    public void recordOrderAndEvent(
            SalesOrder order,
            OutboxEvent event) {
        orderRepository.save(order);
        outboxRepository.save(event);
    }
}
```

`SalesOrderRepository`, `OutboxRepository`, and `OutboxEvent` are project-defined types (entities with valid mapping/CAS); the example illustrates **where to place the transaction boundary**. You need the Couchbase transaction manager and Spring transaction infrastructure matching your version/configuration; do not treat this snippet as proof that integration is active in an arbitrary project.

### Critical Requirements

| Requirement | Why? |
| --- | --- |
| `@Service` bean created by Spring and invoked via proxy | Ensures the transaction interceptor runs |
| Appropriate `@EnableTransactionManagement`/transaction integration | Enables transaction advice per setup |
| Couchbase transaction manager configured | Prevents running under a different SQL database manager |
| Valid entity `@Id` and `@Version` mapping | Allows CAS and entity lifecycle to participate in the transaction |
| Supported Repository/Template operations | Not every custom SDK/Query method participates automatically |
| No non-idempotent external DB side effects in lambda/body | SDK/framework may re-execute the body |

In particular, **self-invocation** such as `this.recordOrderAndEvent(...)` from another method in the same bean can **bypass the Spring proxy**, causing `@Transactional` not to run as expected. Integration tests should verify real transactions rather than merely checking for annotations in source code.

### `@Transactional` Does Not Necessarily Follow RDBMS Semantics

Spring Data Couchbase documentation notes specific limitations; in some versions, **rollback attributes** such as `rollbackFor/noRollbackFor` are ignored, and effective isolation is **read committed**. Do not copy `SERIALIZABLE` isolation or nested transaction savepoint assumptions from JDBC/JPA. Check the exact deployed Spring Data Couchbase release and test its behavior.

If using multiple transaction managers simultaneously in Spring Boot (Couchbase + JPA), specify the correct manager and boundary. A `@Transactional` backed by a non-Couchbase transaction manager **does not guarantee** that two Couchbase Repository calls combine into a single Couchbase transaction.

## 14. Spring Data Repository and `CouchbaseTemplate` Inside an SDK Transaction Lambda

Spring Data Couchbase documentation allows supported Spring Data operations to run inside a `cluster.transactions().run(ctx -> ...)` callback when properly integrated, letting them participate automatically in the SDK transaction context:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.transactions.TransactionResult;
import org.springframework.data.couchbase.core.CouchbaseTemplate;

// Inside a properly configured Spring-managed service:
TransactionResult result = cluster.transactions().run(ctx -> {
    SalesOrder current = couchbaseTemplate.findById(SalesOrder.class)
        .one("order::shop-a::ORD-101");

    // Create a copy/updated entity with valid @Id and @Version.
    SalesOrder updated = changeOrderState(current, "CONFIRMED");
    couchbaseTemplate.replaceById(SalesOrder.class).one(updated);
});
```

`changeOrderState` is a project-defined domain function; this snippet only illustrates **transaction-aware Spring operations** and signatures must be verified against your actual Spring Data version. Never run a separate `CouchbaseTemplate` backed by a different client factory/cluster and assume it joined the transaction.

### Paths That Do Not Automatically Join the Transaction

Inside an SDK lambda, the following is **not a transactional call**:

```java
cluster.transactions().run(ctx -> {
    // Regular SDK call: NOT part of the transaction context.
    orders.upsert("order::shop-a::ORD-101", JsonObject.create());
});
```

With the direct SDK you must use `ctx.insert`/`ctx.get`/`ctx.replace`/`ctx.remove` or `ctx.query`. With Spring Data, verify that the framework API participates under the configured transaction integration and same client factory. When in doubt, prefer explicit SDK `ctx` calls for business-critical multi-document transactions.

### Repository `save` Side-Effect Callbacks

Spring Data entity callbacks and custom converters can run during a transactional save; since the lambda/method may be retried, callbacks must never send emails or make non-idempotent payment/HTTP calls. Callbacks may validate or normalize domain objects, provided they remain deterministic and independent of external mutable state.

## 15. Reactive Transactions: Must Return the Complete Publisher Chain

The Java SDK supports `cluster.reactive().transactions().run(...)` and `ReactiveCollection`. The reactive lambda must return a Publisher containing **all transactional operations** so the SDK can await them and decide on commit.

### Simple Reactive Transaction Example

```java
import com.couchbase.client.java.ReactiveCollection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionResult;
import reactor.core.publisher.Mono;

ReactiveCollection rxOrders = orders.reactive();
ReactiveCollection rxInventory = inventory.reactive();

Mono<TransactionResult> saved =
    cluster.reactive().transactions().run(ctx ->
        ctx.get(rxInventory, "stock::shop-a::SKU-101")
            .flatMap(stock -> {
                JsonObject body = stock.contentAsObject();
                int count = body.getInt("available");
                if (count < 2) {
                    return Mono.error(
                        new InsufficientStockException("Not enough stock")
                    );
                }
                body.put("available", count - 2);
                return ctx.replace(stock, body);
            })
            .then(ctx.insert(rxOrders,
                "order::shop-a::ORD-201",
                JsonObject.create()
                    .put("requestId", "REQ-201")
                    .put("tenantId", "shop-a")
            ))
            .then()
    );
```

This illustrates SDK reactive syntax: `saved` executes only when subscribed. When the SDK emits `TransactionCommitAmbiguousException`, it travels down the **error signal** and must be handled at the adapter/application boundary. Never call `block()` inside the WebFlux event loop.

### `Mono<Void>` and the `then` Operator

Several transaction operations (notably `ctx.remove`) return `Mono<Void>`, signaling completion without emitting `onNext`. Use:

```java
return ctx.remove(doc).then(ctx.insert(other, key, body));
```

instead of:

```java
// Insert never runs because Mono<Void> emits no onNext.
return ctx.remove(doc)
    .flatMap(ignored -> ctx.insert(other, key, body));
```

Using the wrong operator can silently skip a transaction step without any timeout exception. That is a reactive composition bug, not a missing role or durability issue.

### Do Not Blindly `retry()` the Entire Reactive Transaction

```java
// Anti-pattern: resubscribing after commit ambiguity can start a new transaction.
return cluster.reactive().transactions()
    .run(ctx -> createOrderPublisher(ctx))
    .retry();
```

The transaction SDK already manages retry attempts for many transient failures. Calling Reactor `retry()` on the outer publisher can **invoke fresh transaction logic after an unknown outcome**. Especially if the method also charges payment or publishes external events, duplication risk rises sharply. Filter exception types, use idempotency records/reconciliation, and enforce budgets; **commit ambiguity is not an error for unconditional auto-retry**.

### Spring Data Reactive `@Transactional`

Spring Data Couchbase supports reactive transaction integration with `@Transactional` and `CouchbaseTransactionalOperator` in supported versions. With reactive Spring Data, ensure the **Reactor context** stays intact across the pipeline rather than calling `subscribe()` manually inside a service; an unmanaged subscription can run outside the transaction scope.

`CouchbaseTransactionalOperator` API docs also suggest considering the **SDK reactive transaction lambda** directly with compatible Spring Data operations, making lifecycle and commit error handling explicit. Do not use generic `TransactionalOperator.create(manager)` when your version’s docs require `CouchbaseTransactionalOperator.create(manager)`.

## 16. SQL++ Inside Transactions: Use `ctx.query`, Not `cluster.query`

SDK transactions allow mixing KV with SQL++ `SELECT`, `INSERT`, `UPSERT`, `UPDATE`, `DELETE`, and `MERGE`, but **DDL statements like `CREATE INDEX` are prohibited inside transactions**.

```java
import com.couchbase.client.java.Scope;
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.transactions.TransactionQueryOptions;

Scope sales = cluster.bucket("commerce").scope("sales");

TransactionResult result = cluster.transactions().run(ctx -> {
    var rows = ctx.query(
        sales,
        "SELECT META(o).id AS id, o.state " +
            "FROM `orders` AS o " +
            "WHERE o.tenantId = $1 AND o.requestId = $2",
        TransactionQueryOptions.queryOptions()
            .parameters(JsonArray.from("shop-a", "REQ-101"))
    );

    // rows.rowsAs(JsonObject.class) holds transactional data.
});
```

`ctx.query(sales, ...)` uses the query context of scope `sales` in bucket `commerce`. `$1`/`$2` are bound parameters; **never concatenate tenant IDs or SQL++ identifiers from HTTP input into the statement**. Ensure appropriate index and query privileges exist for the scope/collection.

### Why Is `cluster.query` Inside the Lambda Dangerous?

```java
cluster.transactions().run(ctx -> {
    // WRONG if you expect this SQL++ statement to join the transaction.
    cluster.query(
        "UPDATE `commerce`.`sales`.`inventory` " +
        "SET available = available - 2 " +
        "WHERE sku = 'SKU-101'"
    );
});
```

`cluster.query(...)` executes an **independent** Query Service request outside transaction `ctx`, so it does not commit or roll back alongside other `ctx.insert`/`ctx.replace` calls. To participate in the transaction, use `ctx.query(...)` with appropriate options.

### Query Mode and Permission Surprises

Per SDK docs, after **the first query** in a transaction, subsequent KV operations may execute via the Query Service (*query mode*). Consequently:

- `ctx.get/replace` before a query typically take the transactional KV path and require KV privileges.
- After entering query mode, KV operations are translated into internal SQL++, which may require **Query Select/Update/Insert/Delete permissions** distinct from KV Data Reader/Writer.
- Latency profiles may differ; for performance, order KV operations **before the first query** when semantics permit.
- Transactional queries use indexes, the Query Service, and dedicated scan consistency; do not assume a SQL++ hint can bypass the transaction protocol.

A transaction that “succeeds KV-only” but “throws permission denied after adding SELECT” can be an RBAC/Query Service issue rather than broken ATR or CAS. Verify exact roles on `commerce.sales.orders`/`inventory`.

### Spring Data `@Query` Inside Transactions

Under supported `@Transactional`/SDK lambda setups, a Repository `@Query` can participate in a transaction via the integration; you should **verify each operation type** and query context/parameter mapping in your exact version. Queries executed outside the transaction or via raw SDK calls do not automatically join a transaction just by sitting in the same method.

### Never Create DDL/Indexes When a Transaction Fails

If a transaction query fails due to a missing index, do not catch and run `CREATE INDEX` inside the lambda; DDL is unsupported in transactions. Provision indexes via migrations/IaC, wait for them to come online, and verify query plans and RBAC before opening traffic.

## 17. ATR Metadata Collection: Missing Permissions or Accidental Deletion Is Critical

Transactions require metadata/ATR to record attempt states. By default, metadata may reside in `bucket._default._default` of the bucket holding the first mutated document, though projects can designate a dedicated collection.

### Configuring a Dedicated Metadata Collection

SDK docs support `TransactionKeyspace` to specify the metadata collection:

```java
import com.couchbase.client.java.transactions.TransactionKeyspace;

var keyspace = TransactionKeyspace.create(
    "commerce", "sales", "transaction_metadata"
);

var cluster = Cluster.connect(
    connectionString,
    ClusterOptions.clusterOptions(username, password)
        .environment(env -> env.transactionsConfig(
            tx -> tx.metadataCollection(keyspace)
        ))
);
```

This assumes `commerce.sales.transaction_metadata` **already exists** and the app has required KV permissions on it. Never create/drop the metadata collection during request handling or relocate metadata while older uncleaned transactions remain active. Older SDKs used `TransactionsConfig.metadataCollection(keyspace)`, whose static factory is deprecated in newer SDKs; the callback builder shown here matches JavaDoc guidance. Check your exact SDK version when implementing.

### Operational Impact

| Action/incident | Risk |
| --- | --- |
| Dropping an active metadata collection | Loss of transaction attempt state; cleanup/commit can be impaired |
| Missing KV Data Reader/Writer RBAC on metadata collection | Transactions cannot access the ATR |
| Deleting all `_txn:atr-*` via script | Breaks the transaction protocol and recovery capability |
| Uncontrolled access to metadata collection containing sensitive refs | ATR may reference keyspaces/document IDs |
| Different apps using inconsistent metadata collections | Complicates recovery, monitoring, and investigation |
| Disabling cleanup when apps shut down | Staged changes may persist longer than expected |

ATRs can contain IDs, scopes, and buckets of involved documents, so apply proper **authorization, retention, and audit controls**. Never dump raw XATTR/ATR metadata into HTTP responses or public logs.

### How Does Cleanup Work?

The SDK runs an asynchronous cleanup process that monitors abandoned/expired attempts. If the commit point was reached, cleanup finishes unstaging; if not, cleanup rolls back. Cleanup depends on clients/clusters operating properly. **Do not assume cleanup always finishes in exactly 60 seconds during every outage**; docs mention roughly that window under default settings, but underlying incidents can prolong it.

## 18. Distinguishing Data, Environment, and Transaction Errors

A transaction can fail to commit due to **many root causes**:

| Error class | Example | Observed outcome | Action |
| --- | --- | --- | --- |
| Domain validation | Insufficient stock, negative amount | `TransactionFailedException` wrapping domain cause | Return domain error; do not retry |
| Document key conflict | `ctx.insert` on an existing key | Attempt fails or SDK retries depending on error | Verify operation ID/fingerprint |
| Missing document | `ctx.get` on missing stock key | Transaction fails if unhandled | Fix provisioning/data; do not treat as commit ambiguous |
| Write-write contention | Two transactions edit the same inventory | SDK may roll back and retry lambda | Monitor retries/latency; avoid external side effects |
| Durability impossible | Self-managed single-node + unreachable replica | Failed/expired with durability cause | Fix bucket/replica topology |
| KV timeout/endpoint failure | Rebalance, node loss, network drop | SDK retries, may expire | Bound budgets; inspect SDK context |
| Query Service/index/RBAC | `ctx.query` cannot execute | Transaction failure | Fix index/role/query context |
| ATR metadata inaccessible | Missing collection or permission denied | Failed/expired | Restore metadata/provisioning/permissions |
| TLS/auth/credential | Cluster authentication fails | Failed/startup error | Fix secret/cert/role |
| Lost response at commit point | ATR may already be updated | `TransactionCommitAmbiguousException` | **Reconcile; do not assume rollback** |
| Committed, unstaging unfinished | Cleanup still in progress | `TransactionResult` success, flag false | Do not retry transaction |

At the service layer, Spring Data may wrap exceptions as `DataAccessException`. **Do not map every `RuntimeException` inside a transaction to 503 and auto-retry.** Inspect the operation context, outer transaction exception class, `getCause()`, and sanitized logs.

### Do Not Swallow Operation Errors and Try to Commit

```java
cluster.transactions().run(ctx -> {
    try {
        ctx.insert(orders, "order::shop-a::ORD-101", body);
    } catch (Exception ignored) {
        // WRONG: the attempt may already be marked failed.
    }
    // A subsequent commit cannot “repair” a failed attempt.
});
```

If you need to tolerate an existing key (due to a retry with the same idempotency key), **inspect the logical operation state via an appropriate API at the right stage**, rather than “catching and pressing on” once the SDK has marked the attempt failed.

## 19. Catching Exceptions at the Transaction Boundary

A well-designed adapter determines state only after `transactions().run` returns or throws:

```java
import com.couchbase.client.java.transactions.TransactionResult;
import com.couchbase.client.java.transactions.error.TransactionCommitAmbiguousException;
import com.couchbase.client.java.transactions.error.TransactionFailedException;

public enum CommitKnowledge {
    COMMITTED,
    FAILED_BEFORE_COMMIT,
    COMMIT_UNKNOWN
}

public CommitKnowledge runAndClassify(
        Cluster cluster,
        java.util.function.Consumer<
            com.couchbase.client.java.transactions.TransactionAttemptContext
        > transactionalWork) {

    try {
        TransactionResult result =
            cluster.transactions().run(ctx -> transactionalWork.accept(ctx));
        // result.unstagingComplete() is tracked separately.
        return CommitKnowledge.COMMITTED;
    } catch (TransactionCommitAmbiguousException unknown) {
        // Log cause/trace and schedule reconciliation at the application layer.
        return CommitKnowledge.COMMIT_UNKNOWN;
    } catch (TransactionFailedException failed) {
        // Did not pass the commit point per SDK contract.
        return CommitKnowledge.FAILED_BEFORE_COMMIT;
    }
}
```

This is a **boundary classification skeleton**, not complete production logic: returning an enum drops the exception cause unless preserved/logged separately, so only use it where callers correlate logs and handle domain causes. SDK versions may expose different types/factories; check JavaDoc. **Do not blindly record `COMMIT_UNKNOWN` using a mutation without an idempotency/retry policy**, ignoring that writing the status tracker itself can also time out; the operation tracker must itself be fail-safe.

### Decision Table After Catch

| Outer result | State decision | Immediate retry allowed? | Reconciliation needed? |
| --- | --- | --- | --- |
| `TransactionResult` | `COMMITTED` | No | Only if verifying visibility or external side effects |
| `TransactionFailedException` | `FAILED_BEFORE_COMMIT` | Only when root cause is transient and business-safe | Check external DB side effects if any occurred |
| `TransactionExpiredException` | `FAILED_BEFORE_COMMIT` | Consider retrying the *command* per idempotency + budget | Investigate why timeout occurred |
| `TransactionCommitAmbiguousException` | `COMMIT_UNKNOWN` | **No blind retry** | **Mandatory** for business-critical writes |

If outer retry frameworks wrap the service (Spring Retry, Reactor `retryWhen`, HTTP gateways, clients), ensure **commit ambiguity is excluded from unconditional retries**. Even with the same request ID, an idempotency/transaction marker is needed for safe recovery if the caller retries.

## 20. Designing Operation IDs and Idempotency to Know Which Transaction Committed

A transaction might not tell the caller whether it passed the commit point, so the application can create **verifiable business evidence** before starting:

- `tenantId` taken from the authentication context, never blindly trusted from client input;
- `requestId` or `idempotencyKey` stable across HTTP retries;
- `operationType`, e.g., `PLACE_ORDER`;
- `payloadFingerprint` computed from the canonical request;
- an Order ID derived from the operation ID or bound via a durable mapping;
- a deterministic outbox event ID to avoid publishing two distinct event IDs for the same Order.

A key like:

```text
idem::shop-a::PLACE_ORDER::REQ-101
```

identifies one intent for tenant `shop-a`. A client must not reuse `REQ-101` for a different payload; the server must detect the mismatch and report a conflict.

### The Transaction Marker Must Commit Together with Business Writes

A practical pattern inserts an **idempotency record with state `COMPLETED`** in the same transaction as Order, Inventory, and Outbox:

```java
import com.couchbase.client.java.json.JsonObject;

String idemKey = "idem::shop-a::PLACE_ORDER::REQ-101";

cluster.transactions().run(ctx -> {
    // ctx.get/ctx.replace inventory and ctx.insert Order/Outbox...
    JsonObject marker = JsonObject.create()
        .put("tenantId", "shop-a")
        .put("operationType", "PLACE_ORDER")
        .put("requestId", "REQ-101")
        .put("payloadFingerprint", expectedFingerprint)
        .put("orderKey", "order::shop-a::ORD-101")
        .put("state", "COMPLETED");

    ctx.insert(idempotencyCollection, idemKey, marker);
});
```

`idempotencyCollection`, `expectedFingerprint`, and the business mutations are application-provided variables/operations; this snippet is not standalone runnable code. **If the transaction actually commits, the marker and business changes share the same commit point.** If the transaction rolls back, the marker is never committed. On commit ambiguity, the marker serves as checkable evidence **once protocol cleanup/visibility is confirmed**.

### Difference Between a “Reservation” and a “Committed Marker”

If you need a `PENDING` record created **before the transaction**, that is a separate mutation outside the transaction:

```text
1. Insert PENDING reservation outside transaction.
2. Transaction: Order + Stock + Outbox + commit marker.
3. Update reservation -> COMPLETED.
```

If step 2 commits but step 3 times out, the reservation remains `PENDING`. **Never** treat `PENDING` as proof the transaction did not commit. A reconciler must check the marker/Order/outbox and cleanup status, then transition the reservation using controlled CAS updates.

Another option keeps the operation marker **solely inside the transaction** without a pre-reservation; you then need to guard against concurrent requests sharing the same idempotency key, avoid two transactions colliding on that key, and still support status lookup/recovery. No single recipe fits every SLA; the design must guarantee that one operation ID **never creates two logical Orders**.

### Request Fingerprint

If a client sends the same `REQ-101` with `quantity=2` initially, and `quantity=3` later:

| Request | Idempotency key | Fingerprint | Response |
| --- | --- | --- | --- |
| Attempt 1 | `REQ-101` | `hash(qty=2,sku=SKU-101,...)` | Process |
| Attempt 2 (network retry) | `REQ-101` | Same fingerprint | Return previous state/result or UNKNOWN |
| Attempt 3 (modified quantity) | `REQ-101` | Different fingerprint | Conflict; do not overwrite |

Fingerprints require canonical encoding/schema, excluding irrelevant fields and normalizing monetary precision/timezones. Never hash arbitrary raw JSON if different key ordering represents the same logical request. Fingerprints do not replace security authorization.

## 21. Workflow for Checking Commit Probability After an Ambiguous Error

There is no simple, public, cross-version `didCommit(transactionId)` call across all SDK releases. `TransactionResult.transactionId()` is useful for logs/traces of transactions that **produced a result**, whereas after `TransactionCommitAmbiguousException` the application must rely on protocol-managed state/visibility and deliberately designed business records.

### Decision Flow

```mermaid
flowchart TD
    A["Catch TransactionCommitAmbiguousException"] --> B["Preserve operation ID and fingerprint"]
    B --> C["Do not re-run mutation or payment"]
    C --> D["Inspect marker/Order/Outbox via supported APIs"]
    D --> E{"Committed evidence matches owner/payload?"}
    E -->|Yes| F["COMPLETED + return confirmed result"]
    E -->|No| G{"Evidence of final rollback/failure?"}
    G -->|Yes| H["FAILED_BEFORE_COMMIT; retry only if business-safe"]
    G -->|Not yet| I["COMMIT_UNKNOWN / needs reconciliation"]
    I --> J["Wait for cleanup + bounded poll / alert"]
    J --> D
```

### Step 1 — Preserve Immutable Identity

Persist `requestId`, `tenantId`, `orderId`, `operationType`, `payloadFingerprint`, and correlation ID before starting the transaction, using a durable state tracker when needed. Every retried request must carry the **same** operation ID; never generate a new Order ID for the same intent.

### Step 2 — Do Not Modify ATR/XATTR

Do not write `SELECT ... FROM _txn:atr-*` logic to manually classify or mutate commit state. ATR is internal metadata whose format/lifecycle can evolve; SDK cleanup is responsible for resolving staged changes.

### Step 3 — Use Transaction-Aware Reads When Appropriate

A new transaction can read the relevant business records under the transaction protocol. If the Order/marker is committed and matches owner/request/payload, you can confirm the logical operation succeeded. However, if it is not yet visible, **do not immediately conclude rollback**: the earlier transaction may still be pending/cleaning up, or a regular KV read may be observing pre-unstaging state.

### Step 4 — Reconcile Relevant Invariants

If a `COMPLETED` marker was written inside the same transaction alongside Order/Inventory/Outbox, it is stronger evidence than seeing an Order body alone. Verify:

- matching `tenantId` and request fingerprint;
- matching Order ID/mapping;
- stock reservation/availability tied to the operation, not merely total stock count;
- outbox event ID and publish state;
- absence of any conflicting `COMPLETED` record for the same key.

**Seeing stock equal to 10 does not by itself prove REQ-101 decremented 2**, because other concurrent orders also modify stock. You need operation metadata/deduplication designed upfront.

### Step 5 — Check Stability After Cleanup

Transaction cleanup may run after the commit point or rollback; reflection in non-transactional KV/Query readers can lag. Configure bounded polling deadlines, backoff, and **evidence-based** stop conditions. If the deadline expires without conclusive evidence, keep `COMMIT_UNKNOWN` and escalate to manual reconciliation.

### Step 6 — Retry Only Once the Outcome Is Sufficiently Clear

If evidence confirms the Order committed → return the existing Order instead of creating a new one. If evidence confirms the transaction definitely did not commit and no pending state remains → consider retrying **with the same idempotency key** subject to business SLA, current stock, and authorization/validation. If still unknown → **never retry a new side effect**.

### Reconciliation Time Is Not HTTP Wait Time

An HTTP request may time out in 5–10 seconds while cleanup/reconciliation takes longer. Decouple an **already-deployed, authorized** background worker/queue from the HTTP response lifecycle. Never block a web thread indefinitely or call `Thread.sleep` on an event loop.

## 22. Reconciliation State Machine

A typical operation state lifecycle:

```text
RECEIVED
   |
   v
IN_PROGRESS
   |                  \\
   |                   \\ commit response lost
   |                    v
   |                COMMIT_UNKNOWN
   |                 /        \\
   v                v          v
COMPLETED     CONFIRMED_COMMIT  CONFIRMED_ABORT
   ^                |                 |
   |                v                 v
   +------------ COMPLETED          REJECTED or RETRY_ELIGIBLE
```

Detailed state breakdown:

| State | Meaning | Who can transition? |
| --- | --- | --- |
| `RECEIVED` | Intent authenticated and recorded | Ingress service |
| `IN_PROGRESS` | Transaction attempted | Command worker |
| `COMMIT_UNKNOWN` | Transaction commit outcome uncertain | Adapter after ambiguous error |
| `COMPLETED` | Confirmed commit + resultRef | Reconciler/transaction completion |
| `REJECTED` | Unauthorized or definite validation failure | Service validation |
| `RETRY_ELIGIBLE` | Confirmed non-commit and policy permits retry | Reconciler after verification |
| `NEEDS_MANUAL_REVIEW` | Exceeded SLA; lacks safe evidence | Reconciliation controller |

Never transition to `REJECTED` solely due to `TransactionCommitAmbiguousException`. `COMMIT_UNKNOWN` may persist until cleanup or an incident recovers. Updating the state tracker is itself a mutation that can time out; use **CAS/idempotent transitions** and observability so the tracker state never contradicts itself.

### CAS Transition Example

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.ReplaceOptions;

public void markComplete(
        Collection operationStore, String key, String orderKey) {
    GetResult old = operationStore.get(key);
    var marker = old.contentAsObject();
    String state = marker.getString("state");

    if ("COMPLETED".equals(state)) {
        if (!orderKey.equals(marker.getString("orderKey"))) {
            throw new IllegalStateException("Conflicting result identity");
        }
        return;
    }
    if (!"COMMIT_UNKNOWN".equals(state)
            && !"IN_PROGRESS".equals(state)) {
        throw new IllegalStateException("Invalid state transition");
    }

    marker.put("state", "COMPLETED");
    marker.put("orderKey", orderKey);
    operationStore.replace(
        key, marker,
        ReplaceOptions.replaceOptions().cas(old.cas())
    );
}
```

**This example only illustrates the CAS update after commit evidence has been gathered**; do not call `markComplete` immediately upon catching an ambiguous error. On `CasMismatchException`, re-read the state and verify result identity rather than blindly retrying with the stale body. Updating the marker via `replace` can itself time out ambiguously, so production trackers require idempotent reconciliation logic as well.

## 23. Outbox and External Side Effects

Never send emails, call payment providers, or publish to Kafka directly inside a transaction lambda. Instead, write an **outbox document** inside the same transaction as Order/Inventory:

```text
Transaction:
  - decrement stock
  - create Order
  - create outbox event(PENDING)
  - create idempotency completion marker

After confirmed transaction commit:
  Outbox publisher -> Kafka/email/payment integration
  Consumer de-duplicates eventId = operationId
```

An outbox publisher can crash **after publishing but before marking `SENT`**, making delivery effectively at-least-once. Consumers or payment providers need deduplication/idempotency keys to avoid duplicate side effects. An outbox alone **does not guarantee** exactly-once broker delivery without downstream mechanisms.

### Note on Payments

If payment must precede commit (e.g., pre-authorization), use a provider transaction/idempotency key so the same logical order is never charged twice, and implement **compensation** if the Order is never confirmed. If payment is captured only after commit, store the intent/outbox inside the transaction and process it asynchronously with deduplication.

Couchbase transactions guarantee ACID only for **mutations executed within that transaction**, and do not automatically roll back card charges or sent emails.

## 24. HTTP Contracts When Transaction Commit Is Undetermined

When a `POST /orders` caller encounters a network or gateway timeout, the HTTP status code returned **does not decide** whether the transaction committed. The client must retry using the **same `Idempotency-Key`** or query the operation status endpoint instead of generating a fresh ID.

### API Responses to Distinguish

| Case | Suggested response | Contract |
| --- | --- | --- |
| Transaction committed and result ready | `201 Created` + Order ID | Confirmed success |
| Committed, unstaging pending, API needs no instant KV visibility | `201` or appropriate processed status | Passed commit point; do not retry |
| Commit ambiguous, durable tracker/worker exists | `202 Accepted` + `Location` to operation status | **Verifying**, outcome undetermined |
| Commit ambiguous, **no real tracker exists** | `503`/`500` with operation ID per API policy | Never claim rollback; client must not send a new request |
| Domain validation definitely failed before commit | `400`/`409`/`422` per business contract | Order not created |
| Conflict: same idempotency key, different payload | `409 Conflict` | Do not overwrite prior operation |
| Backend auth/RBAC/missing ATR collection | `5xx`/readiness failure | Infrastructure/configuration error |
| `GET` non-existent Order ID on normal request | `404` once authorized and keyspace verified | Do not apply to unreconciled ambiguous commits |

Return `202` only if the system **genuinely tracks and continues resolving the operation** after the HTTP response ends. If the service merely catches `TransactionCommitAmbiguousException` and returns `202` with no outbox, tracker, or reconciler behind it, the API promises follow-up handling that does not exist.

### Illustrative API

Request:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: REQ-101

{"sku":"SKU-101","quantity":2}
```

Ambiguous result with a tracker:

```http
HTTP/1.1 202 Accepted
Location: /operations/REQ-101
Retry-After: 3
Content-Type: application/json

{
  "operationId": "REQ-101",
  "state": "COMMIT_UNKNOWN",
  "message": "The order outcome is being verified."
}
```

The `GET /operations/REQ-101` endpoint must authenticate callers and enforce tenant isolation; never return raw transaction logs, ATR IDs, bucket names, or payment card details. Operation IDs may be guessable, so **never** treat “knowing the ID” as proof of read authorization.

### Java `ProblemDetail` When No Tracker Exists

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderTransactionErrorAdvice {

    @ExceptionHandler(OrderCommitUnknownException.class)
    public ProblemDetail commitUnknown(
            OrderCommitUnknownException ex) {
        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.SERVICE_UNAVAILABLE);
        problem.setTitle("Order result not confirmed");
        problem.setDetail(
            "Use the same idempotency key to check or retry safely."
        );
        return problem;
    }
}
```

This handler serves as a fallback **when no operation tracker exists**. When durable tracking is in place, the controller can return `202` + `Location` and the status payload. Never expose `ex.getMessage()`, `getCause()`, or verbatim transaction debug logs to clients; provide only controlled error codes and trace IDs.

## 25. Observability: Logs, Metrics, and Transaction Traces

A dashboard measuring only “transaction error rate” is insufficient: you must separate **failed before commit**, **commit ambiguous**, and **success with unstaging pending**.

### Recommended Metrics

| Metric | Meaning |
| --- | --- |
| `couchbase_transaction_committed_total` | Transactions that passed the commit point |
| `couchbase_transaction_failed_before_commit_total` | Failed/expired transactions known by the SDK not to have committed |
| `couchbase_transaction_commit_ambiguous_total` | Transactions with undetermined commit points |
| `couchbase_transaction_expired_total` | Transactions that exceeded timeout |
| `couchbase_transaction_unstaging_pending_total` | Successful results with `unstagingComplete()==false` |
| `couchbase_transaction_attempts_per_run` | Attempt count per run (if verifiably instrumented) |
| `couchbase_transaction_duration_seconds` | Latency distribution (p50/p95/p99) |
| `couchbase_transaction_conflict_total` | Write-write conflicts |
| `couchbase_transaction_durability_failure_total` | DurabilityImpossible/ambiguous per context |
| `couchbase_transaction_atr_access_failure_total` | Metadata collection/RBAC errors |
| `business_commit_unknown_backlog` | Operations awaiting reconciliation |
| `business_commit_unknown_age_seconds` | Age of operations with unknown outcomes |
| `business_reconciliation_confirmed_total` | Outcomes verified as succeeded/failed |
| `idempotency_duplicate_request_total` | HTTP retries carrying the same key |
| `outbox_publish_duplicate_total` | Repeated event publishes requiring consumer deduplication |

These are **suggested application metric names**, not built-in SDK defaults. Never use raw Order IDs, tenant IDs, document keys, transaction logs, or request bodies as **metric labels** due to cardinality explosion and data exposure risks.

### Useful Operational Fields on `TransactionResult`

When a transaction succeeds:

```java
TransactionResult result = cluster.transactions().run(ctx -> {
    // ...
});

boolean unstagingFinished = result.unstagingComplete();
var duration = result.timeTaken();
String transactionId = result.transactionId();
```

`transactionId`/`timeTaken` serve tracing and diagnostics, not business idempotency. Do not expose internal `transactionId` values to end users unnecessarily, and never use it as a shortcut replacing `requestId`.

### Transaction Exception Logs

SDK documentation supports retrieving logs from transaction results/exceptions; verify the API of your SDK version and **mask** sensitive data. A safe structured log includes:

```text
traceId          = <correlation-id>
operationRef     = <hashed-idempotency-key>
workload         = placeOrder
backend          = COUCHBASE_TRANSACTION
resultCategory   = COMMIT_UNKNOWN
exceptionType    = TransactionCommitAmbiguousException
sdkVersion       = 3.x
cleanupStatus    = PENDING
reconcileQueue   = ACCEPTED
deployment       = release-2026-11-25
```

Never log full `ErrorContext` payloads, queries containing literals, raw ATR/XATTR content, or `TransactionLogEvent` entries unconditionally. They can contain document keys, endpoints, payload data, and sensitive metadata; extract only fields approved by your security logging policy.

### Do Not Conflate Retry Attempts with Logical Orders

A transaction may execute its lambda multiple times due to conflicts, yet the application must record only **one logical Order**. Metrics should track both transaction attempts and business operation counts (where SDK/tracing safely exposes attempt counts), avoiding misleading alerts like “created 3 orders” simply because the lambda ran 3 times.

## 26. Symptom-Based Troubleshooting

| Symptom | Possible cause | First verification step |
| --- | --- | --- |
| `TransactionFailedException` wrapping `InsufficientStockException` | Domain invariant unmet | Current stock, quantity, cause chain |
| `TransactionExpiredException` spikes on concurrent orders | Hot stock key contention, low timeout | Attempts, p99 duration, locking/staging |
| `TransactionCommitAmbiguousException` | Lost response right at commit point, network | SDK logs, operation ID, cleanup/reconciliation |
| Frequent `unstagingComplete()==false` | Committed, but slow cleanup | Cluster health, timeouts, cleanup load |
| Transaction `ctx.get` finds missing key | Wrong ID, TTL expiry, unprovisioned document | Keyspace, domain status; is missing key optional? |
| `ctx.insert` reports existing document | Duplicate key, idempotency replay | Owner, request fingerprint, committed state |
| Adding query to transaction causes RBAC failure | Missing Query Select/Update role | Query-mode permissions |
| Query cannot find an index | Index not created or not online | `system:indexes`/`EXPLAIN`, migrations |
| Single-node lab transaction fails | Incompatible replica/durability settings | Replica count, SyncWrite requirements |
| Spring `@Transactional` fails to roll back | Proxy bypassed, wrong manager | Self-invocation, configuration, integration test |
| Spring Data entity CAS mapping error | Missing or wrong-typed `@Version` | Mapping config, entity contract |
| Raw `collection.upsert` in lambda persists despite failure | Non-transactional SDK call | Replace with `ctx.insert/replace` |
| Payment charged twice | External side effect inside lambda or HTTP retry | Provider idempotency, outbox |
| Order visible, stock stale via regular KV | Commit reached, unstaging still pending | `unstagingComplete`, cleanup, transactional reads |
| Reconciler misses Order right after commit ambiguous | Commit pending or rollback not final yet | Bounded poll/backoff/evidence; do not jump to conclusions |
| ATR metadata collection deleted | Metadata/cleanup protocol broken | Incident recovery, backup; do not edit XATTRs manually |
| Reactive `flatMap` after `Mono<Void>` never runs | Composition bug | Use `then(...)` |
| Caught SQL++ error in `ctx.query` lets attempt continue | Valid for optional semantics, but can mask real bugs | Verify optional intent and cause |
| Liveness probe keeps restarting pods when cluster is slow | Misconfigured health policy, retry storm | Separate readiness/liveness and align deadlines |

### Effective Investigation Sequence

1. Identify the **logical operation ID/tenant** and which operation started.
2. Inspect the **outer transaction result/exception** before drilling into inner KV/SQL++ causes.
3. Classify **COMMITTED / FAILED_BEFORE_COMMIT / COMMIT_UNKNOWN**.
4. Check SDK transaction logs, SDK version, timeout, and cleanup status safely.
5. Check data and ATR bucket/scope/collection, KV/Query permissions, network, and replicas.
6. Check contention, indexes, and Query mode if `ctx.query` is involved.
7. Reconcile using business markers, transactional reads, and operation fingerprints.
8. Inspect external side effects and outbox; verify no double charges or double stock deductions.
9. Adjust retry/timeout policies only after identifying the root cause.
10. Verify recovery through invariants, monitoring, and tests.

Never invert this sequence by raising transaction timeouts to several minutes, deleting the ATR, granting Full Administrator, or retrying the Order with a new ID immediately upon seeing an exception.

## 27. Business Testing: Before Commit, After Commit, and Unknown Outcomes

The most critical transaction test is not “does it throw the expected exception?”, but **whether after retries and cleanup the exact right counts of Orders, stock reservations, and outbox events exist**.

### Test Matrix

| Scenario | Simulated fault/condition | Required assertion |
| --- | --- | --- |
| Normal success | `transactions().run` returns `TransactionResult` | Order/Stock/Outbox commit for the same logical operation |
| Failed before commit | Domain validation throws exception | No new Order/Stock/Outbox persisted |
| Transaction expired | Contention/retries outlast timeout | Order must not be reported committed |
| Commit ambiguous when actually **committed** | Fake port persists marker then throws UNKNOWN | No second Order created; reconciler returns original Order |
| Commit ambiguous when actually **uncommitted** | Fake port does not write marker then throws UNKNOWN | Wait/reconcile; retry only when conditions permit |
| `unstagingComplete()==false` | SDK result committed, cleanup pending | Transaction is not re-sent |
| Lambda runs 2 attempts | Simulate conflict on first attempt | Payment/email never executed twice |
| Same key, same fingerprint | Two clients retry concurrently | One logical Order; identical result/status returned |
| Same key, different fingerprint | Client modifies quantity | Conflict returned; existing operation not overwritten |
| Two reconcilers race | Both read `COMMIT_UNKNOWN` | Only one CAS/transactional transition succeeds |
| Metadata collection missing RBAC | Restricted test account | Transaction fails with clear auth cause |
| SQL++ query-mode permissions | Sufficient KV roles, missing Query roles | Failure is not masked as “no data found” |
| Reactive transaction error signal | Publisher emits commit unknown | `onError` preserved, not turned into `Mono.empty()` |
| Spring proxy self-invocation | Internal call within same class | Test catches that method lacks transaction wrapper |
| Cross-pod restart | Reconciler pod restarts | Operation state persists and resumes processing |
| Outbox publish then crash | Worker fails before marking SENT | Consumer deduplicates; no duplicate side effect |
| Slow cleanup | New body not yet KV-visible | Does not conclude abort from a single `get` |

### Unit Test: Fake That Commits Then Throws Ambiguous

To test deterministically, use a **test double** controlling both state and outcome:

```java
import java.util.HashMap;
import java.util.Map;

public interface TransactionCommandPort {
    void placeOrder(String requestId, String orderKey);
    String storedOrderFor(String requestId);
}

public final class CommittedThenUnknownPort
        implements TransactionCommandPort {

    private final Map<String, String> committed = new HashMap<>();
    private int calls;

    @Override
    public void placeOrder(String requestId, String orderKey) {
        calls++;
        committed.put(requestId, orderKey);
        throw new SimulatedCommitUnknown();
    }

    @Override
    public String storedOrderFor(String requestId) {
        return committed.get(requestId);
    }

    public int calls() {
        return calls;
    }
}

public class SimulatedCommitUnknown extends RuntimeException {}
```

In an actual project, `public` types must live in **separate Java files**. This fake uses a `HashMap` purely for unit tests and is not a production operation tracker. `SimulatedCommitUnknown` is a test exception; do not fabricate internal SDK instances of `TransactionCommitAmbiguousException` (constructors may change across versions).

### JUnit 5: Exception Does Not Mean Rollback

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class TransactionOutcomeTest {
    @Test
    void commitCanHappenBeforeUnknownResponse() {
        CommittedThenUnknownPort fake = new CommittedThenUnknownPort();

        assertThrows(
            SimulatedCommitUnknown.class,
            () -> fake.placeOrder("REQ-101", "order::ORD-101")
        );

        assertEquals(
            "order::ORD-101", fake.storedOrderFor("REQ-101")
        );
        assertEquals(1, fake.calls());

        // A complete service unit test must also assert:
        // - fake is not automatically invoked a second time
        // - COMMIT_UNKNOWN is returned
        // - reconciler later confirms the same order ID
    }
}
```

This test verifies the principle that an exception **can arrive after state has been written**, rather than proving the Couchbase transaction protocol itself. Combine it with integration tests against an isolated cluster for real protocol coverage.

### Symmetric Test: Failed Before Commit

Another fake **writes nothing** and signals `FAILED_BEFORE_COMMIT`, asserting that the workflow neither claims the Order was created nor retries a **previously charged payment**. If the business command triggers external side effects, assert the state of provider mocks/fakes alongside the DB fake.

### Testing Reactive Error Signals

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveCommitUnknownTest {
    @Test
    void mustNotConvertCommitUnknownIntoEmpty() {
        Mono<String> operation = Mono.error(
            new OrderCommitUnknownException(
                new IllegalStateException("simulated")
            )
        );

        StepVerifier.create(operation)
            .expectError(OrderCommitUnknownException.class)
            .verify();
    }
}
```

This assumes domain class `OrderCommitUnknownException` has a constructor taking `Throwable` and requires the `reactor-test` dependency. By itself it does not prove the pipeline lacks an outer `retry()`—also spy/count calls to the transaction port.

### Transaction Integration Tests on Real Couchbase

1. Provision isolated `commerce_test.sales.orders`, `inventory`, `outbox`, and a metadata collection if used, with matching RBAC.
2. Seed stock with valid quantities.
3. Run a successful transaction; read Order/Stock/Outbox once cleanup/visibility settles and verify invariants.
4. Attempt `ctx.insert` on a duplicate key and verify failure classification/cause; ensure the app does not continue committing a failed attempt.
5. Exercise `ctx.get` for a missing document along an explicitly optional branch without masking provisioning errors.
6. Induce contention between two transactions on the same stock key; observe that the SDK may re-run the lambda and ultimately commits only valid attempts.
7. Configure a short transaction timeout in **lab** to observe expiry; do not assert it occurs at an exact 15,000ms mark.
8. Test query mode under a KV-only test role vs. Query Select role to isolate layer-specific failures.
9. Test a Spring Data `@Transactional` service via its Spring proxy, verifying multiple business operations do not partially commit.
10. Test reactive transactions to confirm error signals are preserved and the event loop is never blocked.
11. Never drop production or shared ATR metadata collections. Use controlled fault injection or fakes to exercise the unknown branch.
12. Clean up suite-owned test resources without touching other keyspaces.

### Fault Injection Does Not Produce the Same Exception Every Time

Cutting the network near the commit point can produce `TransactionCommitAmbiguousException`, `TransactionFailedException`, a pre-commit KV timeout, or success depending on exact timing. **No manual socket cut guarantees the same exception class on every run.** Unit tests must explicitly construct both worlds (“committed with lost response” and “uncommitted”), while integration tests validate real protocol behavior when lab resources permit.

## 28. Testing Spring `@Transactional` and Callback Retries

A test that merely asserts an annotation exists on a method does not prove transactions work. Test through the **Spring-managed bean**, because internal self-invocation can bypass the transaction interceptor.

### Failure Between Two Repository Writes

Suppose a service saves an Order and then throws a business exception **before** saving the Outbox record. Under a working transaction, the Order must not commit. If the test finds the Order still present after failure, check for:

- missing `@EnableTransactionManagement` or proper transaction manager;
- service method not invoked through the Spring proxy;
- code using raw SDK `collection.insert` outside the transaction;
- repository operations not participating in the transaction context;
- transaction annotation placed on the wrong method, a private method, or wrong class;
- multiple transaction managers registered and the wrong one selected.

**Do not jump to concluding Couchbase “doesn’t support rollback.”** Investigate the boundary first.

### Callbacks Must Not Emit Side Effects

Spring Data `BeforeConvertCallback`/`AfterSaveCallback` or event listeners may run inside a retried save path. A callback that directly dispatches webhooks or emails can fire multiple times or fire even when an attempt rolls back. Keep callbacks deterministic and use an outbox for side effects when business semantics require it.

## 29. Experiments You Must **Never** Run in Production

- Dropping/recreating the ATR or transaction metadata collection to “see if the SDK self-heals.”
- Setting an extremely low transaction timeout on live order/payment traffic.
- Blocking network traffic or killing production nodes to force commit ambiguity.
- Running `DELETE FROM` against live outbox/marker documents to test idempotency.
- Submitting two real payment charges for the same request to observe provider behavior.
- Granting Full Administrator to bypass an RBAC error and forgetting to revoke it.
- Exporting raw transaction logs containing document keys into tickets or public chats.
- Disabling durability or setting `DurabilityLevel.NONE` on production transactions.

Hard-to-reproduce error branches must use **fake ports, lab integration clusters, and approved chaos testing procedures** with bounded blast radius and clear rollback plans.

## 30. Practice Exercises with Answers

Exercises use `commerce.sales.orders`, `inventory`, `outbox`, operation `REQ-101`, and Order `ORD-101`. Never run destructive operations in production. Answers are derived from the Couchbase transaction protocol and illustrative API contracts, **not from executed test runs performed while authoring this guide**.

### Exercise 1 — Distinguishing Three Outcomes

**Prompt:** Classify three outcomes relative to the commit point: `TransactionResult` success, `TransactionFailedException`, and `TransactionCommitAmbiguousException`.

**Answer:** `TransactionResult` success → definitely passed the commit point. `TransactionFailedException` → definitely **did not** pass the commit point. `TransactionCommitAmbiguousException` → **unknown** whether the commit point was reached. Never apply the same retry policy to all three groups.

### Exercise 2 — Is Expired the Same as Commit Ambiguous?

**Prompt:** `TransactionExpiredException` occurs after several SDK conflict retries.

**Answer:** SDK documentation states an expired transaction **did not reach the commit point**. It is not commit ambiguous. However, the service must still not blindly retry the whole workflow if external payment/email calls already ran **outside the transaction**.

### Exercise 3 — `unstagingComplete()==false`

**Prompt:** `cluster.transactions().run(...)` returns `TransactionResult`, but `unstagingComplete()` is `false`. Should the transaction be retried?

**Answer:** No. The transaction **reached the commit point**, and cleanup continues unstaging. You may wait/poll if non-transactional readers strictly need to see the new state, but do not re-create Order/Stock/Outbox.

### Exercise 4 — Regular KV Sees Old Order Immediately After Commit

**Prompt:** A transaction returns success, yet a subsequent `collection.get(id)` outside the transaction still sees the old body.

**Answer:** Unstaging may not have completed yet. Transaction-aware readers can see committed staged changes via the ATR. Check `unstagingComplete()`, cleanup, and consistency; never conclude rollback solely from that read.

### Exercise 5 — How Many Times Can a Transaction Lambda Run?

**Prompt:** A service calls `transactions().run(ctx -> {...})` once. Inside the lambda there is an `"attempt"` log. Can that log appear multiple times?

**Answer:** Yes. The SDK retries transient conflicts by re-executing the lambda/attempt. Everything inside must therefore be safe across re-executions; never charge payments or publish non-idempotent events inside the lambda.

### Exercise 6 — Raw SDK Insert Inside the Lambda

**Prompt:**

```java
cluster.transactions().run(ctx -> {
    orders.insert(key, body);
    ctx.replace(stock, updatedStock);
});
```

**Answer:** `orders.insert` is a regular KV call **outside the transaction**. If the transaction rolls back, the Order may still persist, leaving partial success. You must use `ctx.insert(orders,key,body)` and verify both mutations use the same `ctx`.

### Exercise 7 — `ctx.get` Missing Document

**Prompt:** A transaction reads an optional voucher and `ctx.get` throws `DocumentNotFoundException`. Can it be caught so the transaction continues?

**Answer:** Yes, SDK documentation permits catching this when business logic treats the voucher as optional. Do not generalize this to `ctx.insert`/`ctx.replace` errors, as KV mutation failures normally render the attempt unable to continue.

### Exercise 8 — `ctx.query` Failure

**Prompt:** An optional `ctx.query` SELECT fails and the code wants to catch it and proceed.

**Answer:** JavaDoc notes that certain query errors can be caught/ignored while keeping the attempt active, **unlike KV mutation failures**. Still, verify the error is genuinely optional rather than permission denied, a missing keyspace/index, or required data. Never use `catch (Exception ignored)` to hide infrastructure failures.

### Exercise 9 — Where to Catch `InsufficientStockException`?

**Prompt:** The lambda reads `stock=1` for `quantity=2` and throws a business exception; the outer code receives `TransactionFailedException`.

**Answer:** Inspect `failed.getCause()`. If it is `InsufficientStockException`, map it to the contracted domain error (e.g., `409`/`422`). If it is an SDK infrastructure error, do not report “out of stock” without basis.

### Exercise 10 — Can You Read the ATR Directly to Mark It Committed?

**Prompt:** The SDK reports commit ambiguous; a developer proposes running SQL++ `UPDATE` on `_txn:atr-*` setting `state` to `COMMITTED`.

**Answer:** No. ATR/XATTR are internal protocol metadata and the protocol’s single point of truth; manual edits can break atomicity and cleanup. Rely on SDK cleanup, transactional reads, business markers, and authorized recovery runbooks.

### Exercise 11 — Commit Ambiguous When Order Already Exists

**Prompt:** The reconciler finds `order::shop-a::ORD-101` after a timeout.

**Answer:** Checking only the ID is insufficient; compare `tenantId`, `requestId`, fingerprint/order payload, committed marker, and outbox/stock evidence. If it matches the same committed operation, mark `COMPLETED` and return the existing Order; if owner/payload differ, handle as conflict/security issue.

### Exercise 12 — Commit Ambiguous and Order Not Yet Visible

**Prompt:** A regular KV `get` immediately after the exception returns `DocumentNotFoundException`.

**Answer:** That does not prove final abort. The transaction may still be committing/unstaging, or the reader may not observe staged changes. Wait for cleanup and perform bounded polling using transaction-aware views and markers before concluding.

### Exercise 13 — `PENDING` Marker Remains

**Prompt:** The service wrote a `PENDING` reservation before the transaction; the transaction committed, but updating the reservation to `COMPLETED` timed out.

**Answer:** `PENDING` does not prove the Order failed to commit. The reconciler must inspect the committed marker/Order/Outbox from **the same transaction**, verify the fingerprint, and CAS-update the reservation to `COMPLETED`.

### Exercise 14 — Retry Creates Order with a New ID

**Prompt:** After commit ambiguity, the HTTP client retries the same payload while generating a new `ORD-102`.

**Answer:** This risks creating two logical Orders. The client must reuse the same `Idempotency-Key` and the server must look up/deduplicate using a stable operation ID. Returning `202`/a status endpoint may be needed until the commit outcome is clear.

### Exercise 15 — Same Key, Different Payload

**Prompt:** Request `REQ-101` arrives first with `quantity=2`, then later with `quantity=3`.

**Answer:** This is a **different intent** and cannot be treated as a safe retry. Compare canonical fingerprints, return conflict, and require a new operation ID if the user intends to place a modified order. Never overwrite a committed marker.

### Exercise 16 — Duplicate Outbox Delivery

**Prompt:** A worker successfully publishes `OrderCreated` but crashes before marking the outbox record `SENT`; after restart it publishes again.

**Answer:** Outbox delivery is typically at-least-once. Consumers must deduplicate by `eventId` or provider idempotency key. Do not rely on transaction ACID alone to guarantee exactly-once broker/email execution.

### Exercise 17 — Payment Inside the Transaction Lambda

**Prompt:** Calling `ctx.replace(stock,...)` followed by `paymentProvider.charge(...)` inside the lambda.

**Answer:** Wrong if charging is non-idempotent; the SDK may retry the lambda, or the transaction may roll back after the charge succeeded. Use outbox plus proper payment idempotency/compensation; never call external services blindly inside the lambda.

### Exercise 18 — Spring Self-Invocation

**Prompt:** Inside a service class, `public process() { this.saveOrderWithTransaction(); }`, where `saveOrderWithTransaction` has `@Transactional`.

**Answer:** The internal call can bypass the Spring transaction proxy, so the annotation never applies. Establish proper Spring-managed bean boundaries, configure the manager, and verify real rollbacks via integration tests.

### Exercise 19 — `@Version Long` in Spring Data

**Prompt:** A Couchbase entity uses Spring Data transactions without `@Version`.

**Answer:** Spring Data Couchbase docs require a `@Version Long` property to carry CAS under supported integration. Add appropriate mapping, constructors/getters/setters, and tests; never confuse a JSON `version` field with opaque CAS metadata.

### Exercise 20 — SQL++ UPDATE Inside Transaction

**Prompt:** Code calls `cluster.query("UPDATE inventory ...")` inside `transactions().run(ctx -> ...)`.

**Answer:** `cluster.query` is not `ctx.query` and does not join the transaction. Use `ctx.query(scope, statement, options)` with bound parameters and query permissions. Never run DDL inside transactions.

### Exercise 21 — Query Mode Missing Permissions

**Prompt:** A KV-only transaction works; after adding `ctx.query("SELECT ...")`, a subsequent `ctx.replace` fails with RBAC errors.

**Answer:** The SDK enters query mode: KV operations after a query may execute as internal SQL++ and require Query privileges. Verify `Query Select/Update` on the named collections; never grant Full Administrator to runtime apps.

### Exercise 22 — Self-Managed Single Node

**Prompt:** Every transaction fails with durability impossible on a self-managed single-node cluster with bucket `replica=1`.

**Answer:** The topology cannot satisfy replica/durability requirements. Configure bucket replicas appropriately for the lab or add nodes per architecture; never weaken production durability just to make tests pass.

### Exercise 23 — 15-Second Transaction Timeout

**Prompt:** A team expects the SDK to strictly abort every operation at `15.000ms`.

**Answer:** False. The documented default is roughly 15 seconds; blocking calls or KV operations near the deadline can push elapsed time further. Moreover, an HTTP gateway timeout does not imply SDK transaction expiration/rollback; inspect the outer result.

### Exercise 24 — When Can `202 Accepted` Be Returned?

**Prompt:** A service catches commit ambiguity without persisting any operation status.

**Answer:** Do not return 202 as if asynchronous continuation exists. You need a durable tracker and real reconciler; otherwise, return a public error response carrying the operation ID/guidance per contract, and never claim rollback occurred.

### Exercise 25 — Two Reconcilers Both Marking `COMPLETE`

**Prompt:** Two pods simultaneously read `COMMIT_UNKNOWN` and update state to `COMPLETED`.

**Answer:** Use CAS/transactions and verify `resultRef`/payload/owner; on CAS mismatch, re-read state. Never blindly upsert and overwrite status or emit duplicate events.

### Exercise 26 — Log Classification

**Prompt:** A dashboard shows 100 transaction errors without showing how many were commit ambiguous.

**Answer:** Split metrics into **FAILED_BEFORE_COMMIT / COMMIT_UNKNOWN / COMMITTED_UNSTAGING_PENDING**, alongside root cause, duration, attempts/retries, and reconciliation backlog. Never use raw request IDs or tenants as metric labels.

### Exercise 27 — Reactive `Mono<Void>`

**Prompt:** `ctx.remove(doc).flatMap(ignore -> ctx.insert(...))` never executes the insert.

**Answer:** `ctx.remove` returns `Mono<Void>`, which emits no `onNext`, so `flatMap` never runs. Chain completion steps using `ctx.remove(doc).then(ctx.insert(...))`.

### Exercise 28 — Outer Reactive `retry()` on Transaction

**Prompt:** `cluster.reactive().transactions().run(...).retry()`.

**Answer:** Reactor resubscription can launch a brand-new transaction after commit ambiguity. Never apply unconditional `retry()` to the outer Publisher; the SDK already retries attempts internally, and the app needs idempotency/reconciliation before retrying business commands.

## 31. Self-Check Questions

1. **What metadata does a Couchbase Transaction rely on for atomic commit?** The attempt’s ATR entry.
2. **What is an ATR?** Active Transaction Record, storing attempt status metadata.
3. **Where are staged mutations stored?** Intended changes are written as XATTRs prior to unstaging.
4. **Before the commit point, do readers outside the transaction see the new staged body?** No, per the transaction protocol.
5. **Is the commit point a per-document event?** No; an atomic ATR update determines the attempt’s state.
6. **Does a successful `TransactionResult` prove the commit point was reached?** Yes.
7. **Does `unstagingComplete()==false` mean rollback?** No.
8. **Can a non-transactional KV reader still see the old body after commit?** Yes, until unstaging finishes.
9. **Can `TransactionFailedException` have passed the commit point?** No, per the SDK contract.
10. **How does `TransactionExpiredException` differ from failed?** It ran out of transaction timeout/retries before commit; it likewise did not reach the commit point.
11. **What does `TransactionCommitAmbiguousException` mean?** It may or may not have committed; the client lacks a definitive outcome.
12. **Why does losing the response after ATR commit cause ambiguity?** The server may already have committed, yet the client received no ACK.
13. **Should you edit `_txn:atr-*` via SQL++ to fix errors?** No.
14. **What does cleanup do when an attempt actually committed?** Completes unstaging.
15. **What does cleanup do when an attempt did not commit?** Completes rollback and removes staged changes.
16. **Does cleanup always finish in exactly 60 seconds?** No, it depends on the failure and configuration.
17. **Can the SDK re-run the transaction lambda?** Yes, for eligible transient errors or conflicts.
18. **Are external payment/email calls inside the lambda safe?** No, not without idempotency.
19. **Does a regular `collection.insert` inside the lambda join the transaction?** No.
20. **Which APIs must KV mutations inside the lambda use?** `ctx.insert/get/replace/remove`.
21. **What does `ctx.replace` require beforehand?** A `ctx.get` to obtain transactional document state.
22. **Can a missing document from `ctx.get` be caught so the transaction continues?** Yes, when business logic permits it.
23. **Can a failed `ctx.insert` be caught so the attempt continues normally?** Normally no.
24. **Can `ctx.query` errors be caught and ignored so the attempt continues?** JavaDoc allows an exception for certain query errors, only when semantics are safe.
25. **Does `ctx.query` support DDL like `CREATE INDEX`?** No.
26. **Can SQL++ inside a transaction switch subsequent KV calls to Query mode?** Yes.
27. **Does Query mode change RBAC requirements?** Yes, it can require Query roles instead of KV permissions.
28. **Is `@Transactional` in Spring Data sufficient when invoked on the same class via `this.method()`?** No, it can bypass the proxy.
29. **Which CAS annotation does Spring Data Couchbase documentation require?** `@Version Long` on supported entities.
30. **Does a Spring Data transaction automatically cover other JDBC/JPA transactions?** No, not without an appropriate coordinator/design.
31. **Should an operation ID survive across HTTP retries?** Yes, staying stable per logical operation.
32. **What problem do fingerprints solve?** Detecting conflicting payloads reused under the same key.
33. **Does a `PENDING` marker created outside the transaction prove the Order didn’t commit?** No.
34. **What value does a `COMPLETED` marker written in the same transaction provide?** Business evidence sharing the exact commit point once committed state is read.
35. **Can you conclude non-commit from a single KV `get` missing the Order after ambiguity?** No.
36. **What does CAS help two reconcilers do?** Perform conditional state transitions and avoid overwrites/races.
37. **Does `202 Accepted` mean the transaction committed?** No; it only acknowledges ongoing handling/tracking per contract.
38. **Does an outbox guarantee exactly-once broker publishing?** Not automatically; consumers still need deduplication.
39. **How should subsequent steps be chained after reactive `ctx.remove`?** Using `then(...)`.
40. **What can an outer Reactor `retry()` cause?** Resubscribing and launching a brand-new transaction even after commit ambiguity.

## 32. Composite Case Study: Retrying After Commit Ambiguity Creates Two Orders and Two Outbox Events

### Initial State

Service `checkout-api` uses `commerce.sales.orders`, `inventory`, and `outbox`. A request arrives:

```text
POST /orders
Tenant: shop-a
Idempotency-Key: REQ-101
SKU: SKU-101
Quantity: 2
```

The first version uses a transaction to decrement stock and create an Order, but generates the Order ID randomly **inside the lambda**:

```java
// ANTI-PATTERN — illustrates flawed design.
cluster.transactions().run(ctx -> {
    String orderId = UUID.randomUUID().toString();
    var stock = ctx.get(inventory, stockKey);
    // stage stock decrement ...
    ctx.insert(orders, "order::" + orderId, orderBody);
    ctx.insert(outbox, "event::" + orderId, eventBody);
});
```

Because the SDK can **retry the lambda**, two attempts can produce two different Order IDs. Even if only the last attempt commits, tracing/business reconciliation against the idempotency key becomes messy. Worse, after `TransactionCommitAmbiguousException`, the HTTP handler retries the entire service method with yet another random Order ID.

### Timeline

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Checkout API
    participant DB as Couchbase Transaction
    participant W as Outbox Worker
    C->>A: POST key REQ-101
    A->>DB: Attempt 1, insert order RANDOM-A
    DB->>DB: ATR commit point reached
    DB--xA: ACK lost during commit
    A-->>C: 500 - assumed rollback
    C->>A: Retry POST, new Order ID
    A->>DB: Transaction 2, insert order RANDOM-B
    DB-->>A: Committed
    A-->>C: 201 Created
    DB->>W: Outbox RANDOM-A and RANDOM-B
    W->>W: Publish twice without dedup
```

If the first transaction actually committed, inventory is decremented **twice** (each transaction remaining individually ACID!), leaving two Orders and two outbox events. ACID **does not protect against** a client issuing two business commands with different IDs. That is an **idempotency bug at the application boundary**.

### Root Causes

| Flaw | Consequence |
| --- | --- |
| Order ID generated randomly per lambda attempt | Hard to identify the logical operation |
| No co-committed marker for the request ID | No business evidence for reconciliation |
| Mapping commit ambiguity to rollback | Retries even though writes may already have committed |
| HTTP client issuing a fresh key after timeout | Two independent transactions that cannot deduplicate |
| Outbox event ID tied to random Order ID | Two events for one logical order |
| Lack of idempotency in payment/email | Side effects can repeat |
| No monitoring on reconciliation backlog | Discrepancy noticed only after stock drifts |

### Remediation Design

1. Generate **one stable operation ID and Order ID before the transaction** or maintain a properly managed request→Order mapping, never generating new IDs inside each attempt.
2. Compute a canonical fingerprint of `(tenant,sku,quantity,...)` and validate it against the idempotency key.
3. Inside the transaction, stage Order, Inventory, Outbox, and a `COMPLETED` marker under the same commit point.
4. On `TransactionCommitAmbiguousException`, do not blindly retry; move the operation to `COMMIT_UNKNOWN` and trigger reconciliation.
5. Have the reconciler read state via supported APIs, wait for cleanup, and verify marker/order/outbox match tenant/request/fingerprint.
6. If already committed, return the **same Order ID** without creating a new one. If definitely uncommitted, consider retry per policy; if still uncertain, keep UNKNOWN.
7. Outbox publishers and downstream consumers use stable event IDs and idempotency.
8. Verify stock invariants: one request ordering 2 reserves exactly 2, never 4; measure duplicate requests and ambiguous commits.
9. Add integration tests and fake-port unit tests covering both “committed with lost ACK” and “uncommitted.”

### What Not to Do as a “Quick Fix”

- Never delete the ATR to clear data.
- Never set `DurabilityLevel.NONE` to make transactions faster.
- Never catch all `TransactionFailedException`/commit ambiguous errors and return 200.
- Never replace `ctx.insert` with non-transactional `collection.upsert`.
- Never unconditionally disable SDK retries to ignore conflicts; fix idempotency and side effects first.
- Never treat a single `orders.get(id)` returning not found as proof of final abort.

**Case takeaway:** every Couchbase transaction can be individually ACID-correct while the **workflow still breaks** if retries create **two logical operations**. Knowing whether commit occurred comes only from a decisive SDK result or safely reconciled business/protocol evidence.

## 33. Runbook for Handling `TransactionCommitAmbiguousException` in Production

When a critical Order/Payment transaction reports commit ambiguity, the top priority is **creating no further side effects while evidence is missing**, while preserving enough context to reconcile.

### Phase A — Triage in the First Few Minutes

1. **Record result category:** confirm the exception is genuinely `TransactionCommitAmbiguousException` rather than an unrelated timeout or `TransactionFailedException`.
2. **Preserve operation identity:** tenant, request ID, order ID, fingerprint, masked trace ID, and release version.
3. **Pause blind retries:** check clients, HTTP gateways, Spring Retry/Reactor retries, and reconcilers; prevent generating new Order IDs for the same intent.
4. **Leave protocol metadata untouched:** do not alter `txn` XATTR/ATR or drop the metadata collection.
5. **Assess blast radius:** count how many commands sit in UNKNOWN alongside outbox events, stock reservations, and payment attempts sharing those operation IDs.

### Phase B — Inspect Cluster and Transaction Protocol

6. **Cluster health:** node failures/rebalances, Data Service, Query Service, network, TLS/RBAC, replicas/durability, transaction timeout, and SDK version.
7. **Attempt failures:** inspect transaction logs/causes safely; distinguish conflicts, missing documents, query permissions, or errors right at the commit point.
8. **Metadata readiness:** confirm data and ATR buckets/scopes/collections exist and the app has required permissions; check cleanup status.
9. **Shed load:** apply backpressure, circuit breakers, and traffic reduction if reconciliation backlog/latency rises.
10. **Preserve state:** ensure `COMMIT_UNKNOWN` operation tracker records and audit trails are not expired by TTL before investigation completes.

### Phase C — Reconcile

11. **Read marker/Order/Outbox from the right keyspace and permissions**, verifying tenant, request ID, and payload fingerprint.
12. **Respect unstaging:** if committed state is not yet visible, wait for cleanup and run bounded read retries; never jump to abort from an early KV `get`.
13. **Conclude strictly from evidence:** `COMPLETED` if confirmed committed; `FAILED_BEFORE_COMMIT` if confirmed aborted; `COMMIT_UNKNOWN` if still uncertain.
14. **When external DB side effects exist:** reconcile payment/outbox/email using idempotency keys; perform compensation or manual procedures if needed.
15. **Re-enable business retries only once safe**, preserving operation identity/guards and honoring SLAs.

### Phase D — Prevention

16. Update tests to cover both committed-with-lost-ACK and uncommitted paths.
17. Enforce stable keys + fingerprints + co-committed markers inside transactions.
18. Instrument `transaction_commit_ambiguous_total`, backlog/age, and outbox duplicates.
19. Re-evaluate transaction timeouts, contention, Query mode, and durable replica health from metrics.
20. Standardize HTTP caller guidance: reuse `Idempotency-Key` and poll the operation status endpoint instead of creating new orders on 504.

### When Can the Incident Be Closed?

Not merely when timeout errors drop to zero. Verify that:

- Every critical business operation has been resolved to `COMPLETED` or `FAILED/REJECTED`, or remaining `UNKNOWN` items are tracked/ticketed with clear owners.
- No duplicate stock/order/payment records violate invariants.
- Outbox/event publishers are not stuck pending indefinitely and deduplicate properly.
- Cluster and metadata cleanup operate normally.
- Client/service retry policies have been fixed to prevent recurrence.

## 34. Pre-Release Code Review Checklist

- [ ] Clearly identified which collections must be updated **atomically** in one transaction.
- [ ] Uses `ctx.get/insert/replace/remove/query`, never mixing regular `collection.*` calls where atomicity is expected.
- [ ] Never invokes payment, email, or message brokers directly inside retryable transaction lambdas.
- [ ] Order ID, operation ID, and fingerprint are created **before** the lambda and remain stable across attempts/retries.
- [ ] Includes a co-committed idempotency record/marker in the transaction or an equivalent reconciliation workflow.
- [ ] Treats `TransactionResult` success as having reached the commit point.
- [ ] Handles `unstagingComplete()==false` as **committed + cleanup pending**, never as rollback.
- [ ] Distinguishes `TransactionFailedException`, `TransactionExpiredException`, and `TransactionCommitAmbiguousException`.
- [ ] Prevents `RetryTemplate`/`RetryWhen` wrappers from automatically re-running Orders on commit ambiguity.
- [ ] Classifies `getCause()` across business/SDK/Query/RBAC rather than catching broadly and returning “out of stock.”
- [ ] Verified `ctx.get` missing-document and `ctx.query` error exceptions against SDK semantics.
- [ ] Never swallows transactional KV mutation failures to force committing a failed attempt.
- [ ] Maintains business markers with tenant/request ID/fingerprint for reconciliation.
- [ ] Reconciler does not infer rollback from a single KV `get` while unstaging may be pending.
- [ ] Reconciliation state transitions use CAS or transactions to guard against concurrent workers.
- [ ] Operation tracker is durable with retention matching the retry window, not merely in-memory.
- [ ] Outbox records are co-committed and consumers/publishers implement deduplication.
- [ ] Uses `@Version Long` on Spring Data entities as required by the framework version.
- [ ] Configures `@Transactional` with the Couchbase transaction manager and invokes it through the Spring proxy.
- [ ] Does not assume nested transactions, isolation levels, or rollback attributes behave identically to JDBC/JPA.
- [ ] Confirmed Spring Data Repository/Template calls participate in the transaction context and stay distinct from raw SDK calls.
- [ ] Reactive transactions return **a single Publisher** containing all operations, never calling `subscribe()` internally.
- [ ] Chains steps after `Mono<Void>` with `then(...)`.
- [ ] Never wraps reactive transactions in unconditional `retry()`.
- [ ] Uses `ctx.query` for SQL++ inside transactions; never executes DDL/index creation in transactions.
- [ ] Verified Query mode and Query RBAC for KV operations occurring after the first query.
- [ ] Metadata/ATR collection exists with proper permissions and is protected from accidental drops/migrations.
- [ ] Single-node lab/replica/durability setup satisfies transaction requirements.
- [ ] Transaction timeout has a realistic budget, short enough to avoid excessive lock contention.
- [ ] HTTP responses reflect confirmed vs. unknown semantics accurately; `202` is used only with a real tracker/worker.
- [ ] Never leaks ATR data, transaction logs, raw Order documents, or credentials in HTTP responses or logs.
- [ ] Metrics separate `FAILED_BEFORE_COMMIT`, `COMMIT_UNKNOWN`, and `COMMITTED_UNSTAGING_PENDING`.
- [ ] Tests cover both “committed with lost response” and “uncommitted,” plus contention and lambda retries.
- [ ] Maintains an incident runbook for reconciling transactions and external side effects with SLA escalation.

## Official Reference Documentation

- [Couchbase Java SDK — Transaction Error Handling](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions-error-handling.html): `TransactionFailedException`/`TransactionExpiredException`, `TransactionCommitAmbiguousException`, and `unstagingComplete()`.
- [Couchbase Java SDK — Transaction Concepts](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html): ATR, staged XATTRs, atomic commit point, cleanup, and query mode.
- [Couchbase Java SDK — Using Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): `transactions().run`, `ctx.insert/get/replace/remove/query`, synchronous/reactive SDK, and transaction query options.
- [Couchbase Java SDK — TransactionAttemptContext JavaDoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/transactions/TransactionAttemptContext.html): method signatures and exceptions when `ctx.query`/`ctx.get` fail.
- [Couchbase Java SDK — TransactionResult JavaDoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/transactions/TransactionResult.html): `unstagingComplete()`, `transactionId()`, `timeTaken()`, and transaction logs.
- [Couchbase Java SDK — Transaction Exception Package](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/transactions/error/package-summary.html): catalog of transaction exceptions.
- [Couchbase Java SDK — TransactionsConfig JavaDoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/transactions/config/TransactionsConfig.html): timeout, durability, cleanup, and metadata collection configuration.
- [Couchbase Java SDK — TransactionOptions JavaDoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/transactions/config/TransactionOptions.html): per-transaction timeout, durability, and metadata options.
- [Couchbase Server — Transactions](https://docs.couchbase.com/server/current/learn/data/transactions.html): commit/cleanup protocol and visibility across transactional vs. non-transactional actors.
- [Couchbase Server — Transaction Settings](https://docs.couchbase.com/server/current/settings/query-settings.html): Query/transaction timeouts, scan consistency, and Server settings.
- [Spring Data Couchbase — Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html): `@Transactional`, Couchbase transaction manager/operator, and SDK integration.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Id`, `@Version`, scope/collection, and CAS mapping.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): Repository operations and `@Query`.
- [Spring Data Couchbase — CouchbaseTransactionalOperator API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/transaction/CouchbaseTransactionalOperator.html): reactive Spring transaction integration.
- [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `Mono.error`, `onErrorMap`, `retryWhen`, and Publisher lifecycle.
- [Spring Framework — REST Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): `ProblemDetail` and contract-driven HTTP responses.

**Key takeaway:** With Couchbase Distributed Transactions, a successful **`TransactionResult` means the commit point was reached**, even when `unstagingComplete()==false`. **`TransactionFailedException` and `TransactionExpiredException` definitely did not reach the commit point**, whereas **`TransactionCommitAmbiguousException` leaves commit status unknown**. Never edit ATR/XATTR manually, never run raw SDK writes outside `ctx` inside the lambda, never retry business operations without reconciliation, and never assume HTTP 504 means rollback. Use **stable operation IDs, co-committed transaction markers, fingerprints, outbox, CAS, and reconciliation** to protect data, backed by tests covering both committed-with-lost-response and uncommitted cases. The goal is not merely “making transaction errors go away,” but **never creating duplicate orders, never double-decrementing stock, and knowing when an outcome remains undetermined**.
