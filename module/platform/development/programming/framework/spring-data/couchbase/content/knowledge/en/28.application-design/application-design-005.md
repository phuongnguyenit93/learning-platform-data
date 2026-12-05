# Designing Idempotent Create, Update, and Delete Operations

## 1. The Problem: A Request Timeout Does Not Tell You Whether the Command Succeeded

A sales application calls an API:

```http
POST /api/orders
Content-Type: application/json

{
  "customerId": "customer-42",
  "items": [{"sku": "SKU-42", "quantity": 2}]
}
```

The server saves the order to Couchbase, but the connection drops before the client receives `201 Created`. The client retries the exact same request. If every attempt generates a new UUID and calls `repository.save`, the buyer may end up with **two orders**, stock reserved twice, or the payment gateway charged twice.

Similar issues occur with updates and deletes:

- Retrying `PATCH quantity += 1` increments the quantity **twice**.
- Retrying `DELETE` after deletion returns `404`; the final resource state may be correct, yet the client cannot tell whether its original delete ran.
- Two concurrent requests updating the same document overwrite each other without CAS/`@Version`.
- A SQL++ query immediately after a KV write misses the record because the secondary index has not caught up; the client misinterprets this as "not created" and creates it again.
- A `@Transactional` block commits successfully yet throws a **commit ambiguous** error; retrying outside the transaction creates duplicate side effects.

In the **Application Design** chapter of **SPRING_DATA_COUCHBASE**, this lesson shows how to design **idempotent create, update, and delete commands**. The module covers document mapping, repositories, `CouchbaseTemplate`, SQL++, buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs; each tool plays a specific role in preserving exact business effects when requests are resent.

**After this lesson, you will be able to:**

1. Distinguish idempotency of **effects** from HTTP status/responses, atomicity, and optimistic concurrency.
2. Choose properly among `insert`, `upsert`, `replace`, `remove`, and `@Version`/CAS for each command type.
3. Design `Idempotency-Key`, payload fingerprints, command receipts, and replayable results.
4. Handle create-only operations, **set** vs. **increment** updates, and repeated deletes with tombstones.
5. Resolve timeouts, duplicate requests, commit ambiguity errors, transactions/outbox, and side effects outside Couchbase.
6. Write concurrency and fault-injection tests proving **one business command produces only one effect**.

> **Technical context:** Java 17+, Spring Data Couchbase with compatible Spring Boot, and Couchbase Java SDK 3.x. Examples are split into fragments across Controller, Service, and persistence adapters; they are not a complete project to paste into a single file. In production, verify your real system's server/SDK versions, converter behavior, `@Version`, transactions, and expiry settings.

## 2. Proper Definition: Idempotent Does Not Mean "Runs Only Once"

An operation `f` is state-idempotent if:

\[
f(f(S)) = f(S)
\]

That means applying the same operation again on the already-updated state **causes no further change beyond the desired outcome**.

Example:

```text
SET status = "PAID"
  Attempt 1: NEW  -> PAID
  Attempt 2: PAID -> PAID  (no further change)

INCREMENT quantity BY 1
  Attempt 1: 2 -> 3
  Attempt 2: 3 -> 4  (not idempotent)
```

In real business workflows, however, you also have:

- **Side effects**: sending emails, charging cards, deducting stock, emitting events.
- **Concurrency**: two distinct commands modifying the same document.
- **Responses**: the first attempt may return `201`, while subsequent attempts may return `200`, `204`, or `404` depending on the contract.

Therefore, distinguish three guarantees:

| Guarantee level | What does it mean? | How to achieve it |
| --- | --- | --- |
| **Transformation idempotency** | Writing the same value again causes no further state change | `SET status=PAID`, replace with identical content |
| **Business-command idempotency** | The same `commandId`/request never creates extra orders, charges, or events | Stable keys, command receipts, fingerprint checks, transactions/outbox |
| **Safety under concurrent writes** | Two different commands never silently overwrite each other | CAS/`@Version`, state-machine checks, transactions when needed |

An `UPDATE status = "PAID"` statement may be idempotent on **the status field**, yet if every run also calls `sendPaymentEmail()`, the **use case is not idempotent**. Conversely, CAS detects write conflicts, but **cannot recognize** whether two HTTP requests are retries of the same command.

### 2.1. At-Least-Once Delivery and Exactly-Once Effect

Clients, message brokers, or load balancers can deliver a command **multiple times** via retries. Distributed systems cannot easily guarantee "the handler code runs strictly once" across network failures; the practical goal is **observable business effects are never duplicated** within a defined scope/key and retention window.

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant DB as Couchbase
    Client->>API: POST + Idempotency-Key K
    API->>DB: Create order + receipt K
    DB-->>API: Commit succeeded
    Note over API,Client: Network drops; client misses 201
    Client->>API: Retry POST with same K
    API->>DB: Look up receipt K
    DB-->>API: Command already succeeded, fixed orderId
    API-->>Client: Replay stored result
```

**The unit of idempotency is an identified command**, e.g., `(tenantId, actor, operation, idempotencyKey)`, not all requests whose JSON looks alike. Two customers ordering the same SKU and quantity can be **two genuinely separate orders** if they carry different keys.

### 2.2. HTTP Methods and Business Idempotency

Under HTTP semantics, `PUT` and `DELETE` are defined as idempotent methods, whereas `POST` is not idempotent by default. This describes **the intended effect of identical repeated requests**, without guaranteeing identical response codes, logs, metrics, or internal events.

| Method / use case | Achievable idempotency level | Additional requirements |
| --- | --- | --- |
| `PUT /orders/{id}` replacing full target state | Yes, if the same representation always yields the same state | Preconditions, authorization, prevent arbitrary server-field edits |
| `POST /orders` with server-generated ID | **Not by default** | `Idempotency-Key` + receipt or deterministic ID |
| `PATCH /orders/{id}` set `note` | Can be state-idempotent | CAS, validation, side-effect protection |
| `PATCH /orders/{id}` `quantity += 1` | Not idempotent | Command ID and per-increment deduplication |
| `DELETE /orders/{id}` | Repeated deletes do not "delete more" | Handle `404`/`204`/tombstones, ABA, and side effects |
| `POST /payments/capture` | Depends on external protocol | Provider idempotency key, receipt, reconciliation |

Never treat an HTTP verb as **proof** that a handler is safe against duplicate requests. A retried `DELETE` might not delete more data, yet a handler firing an "order cancelled" email every time still produces duplicate side effects.

## 3. Distinguishing Couchbase KV Operations

Couchbase provides operations on document keys; they do not replace business contracts.

| KV API | Document-level meaning | If same request repeats? | Risks |
| --- | --- | --- | --- |
| `collection.insert(id, body)` | **Create if absent**; fails if key already exists | Subsequent calls typically throw `DocumentExistsException` | Must distinguish same-payload retry from key reuse with a different payload |
| `collection.upsert(id, body)` | Create **or** overwrite unconditionally | Rewrites body and changes CAS/TTL | Does not prevent lost updates or duplicate side effects |
| `collection.replace(id, body, options)` | Overwrite an **existing** document | Without CAS, can overwrite someone else's change | Requires `cas(...)` and business invariants |
| `collection.remove(id, options)` | Delete an existing document | Subsequent calls may throw `DocumentNotFoundException` | Does not tell who deleted or detect recreate/ABA |
| `collection.mutateIn(...)` | Update one/several paths, atomic **within one document** | Depends on spec: replace value differs from increment | Needs CAS when coupled to previously read state |
| `@Version` + Spring Data `save` | Maps CAS/optimistic locking onto entity | Conflicts if version is stale | Not command deduplication |

**CAS (Compare-And-Swap)** is opaque document metadata. It enforces "write only if the record has not changed since it was read"—it is **not a business revision, UUID, idempotency key, or access permission**.

### 3.1. Choosing the API by Intent

- **Create-only:** prefer `insert` or `CouchbaseTemplate`'s insert-only operation; handle existing keys via receipts/fingerprints.
- **Controlled set/update:** read current state, verify tenant/state, write with CAS via SDK or Spring Data `@Version`.
- **Upsert for projections/caches:** suitable when data can always be rebuilt from a source of truth and stale events are prevented from overwriting newer ones.
- **Delete:** hard-delete only when history/deduplication is unneeded; otherwise use a `DELETED` status or tombstone with explicit retention.
- **Multi-document effects:** use Couchbase transactions when all mutations must commit together within DB boundaries; use saga/outbox for external systems.

**Never use `upsert` to "make POST idempotent"** if every POST generates a fresh ID. Even with the same ID, `upsert` can overwrite updates made by another flow or reset expiry depending on options and server version.

### 3.2. Bringing the Same Principles Into Spring Data Couchbase

An entity mapping document fields and CAS:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.*;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("command_id")
    private String commandId;

    @Field("request_fingerprint")
    private String requestFingerprint;

    private String status;

    @Version
    private Long version;

    public OrderDocument() {}
    // Business constructors and getters/setters for converter.
}

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {}
```

These two `public` types belong in **two separate Java files**. `@Version` maps the document's **CAS metadata**; `commandId` and `requestFingerprint` are **application-managed idempotency fields**, not CAS values. An entity with `version=null` is usually treated as new by state detection, yet **never rely solely on `save` heuristics** when the contract requires strict create-only semantics.

In Spring Data Couchbase versions supporting fluent insert:

```java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

OrderDocument inserted = template
        .insertById(OrderDocument.class)
        .one(newOrderDocument);
```

`insertById(...).one(...)` states **create-only intent**, distinct from generic `save`/upsert. When the document ID already exists, handle duplicate errors by checking **key scope and fingerprint**; never catch every exception and assume success. For updates, read the current entity, validate tenant and business rules, and call `repository.save(entity)` to leverage `@Version`/CAS. Write integration tests because new-entity detection, exception translation, and TTL handling can vary by dependency version.

**Type mapping note:** Spring Data may store `_class`/type discriminators to reconstruct `OrderDocument`. If creation uses the raw SDK while updates use a repository, ensure the body includes expected mapping metadata or use a dedicated conversion adapter; a document valid in the SDK will not necessarily be returned by repositories as expected.

## 4. A Minimal Order Model and API Contract

Suppose orders are stored in bucket `shop`, scope `sales`, collection `orders`. Each order has a key:

```text
order::<trustedTenantId>::<stableCommandId>
```

Stored body (built by the server, never bound directly from the client):

```json
{
  "tenant_id": "store-01",
  "actor_scope": "customer-42",
  "command_id": "cmd-8934",
  "request_fingerprint": "sha256:....",
  "customer_id": "C-42",
  "items": [{"sku": "SKU-42", "quantity": 2, "price": 125000}],
  "total": 250000,
  "status": "NEW",
  "created_at_ms": 1795595400000,
  "creation_result": {
    "id": "ord-8934",
    "status": "NEW",
    "total": {"amount": "250000", "currency": "VND"}
  }
}
```

The request DTO permits clients to send only proposed inputs:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.List;

public record CreateOrderRequest(
        @NotBlank String customerId,
        @NotEmpty List<@Valid ItemRequest> items
) {}

public record ItemRequest(
        @NotBlank String sku,
        @NotNull @Min(1) Integer quantity
) {}
```

Each `public` record belongs in **its own Java file**. The server reads `Idempotency-Key` from an HTTP header (or explicit command ID in messaging systems), extracts tenant/actor from a trusted principal, and looks up prices from a business source; it never accepts `tenant_id`, `status`, `price`, `created_at_ms`, or `@Version` from arbitrary JSON.

### 4.1. What Scope Does an Idempotency Key Belong To?

One scoping pattern:

```text
scope = (tenantId, principalOrCustomerScope, operation="PLACE_ORDER")
idempotencyKey = "K-7e9a..."
receiptKey = H(scope || idempotencyKey)
```

`H` is a deterministic, collision-resistant encoding producing a safe Couchbase key; avoid ambiguous string concatenation without delimiters or length prefixes. **Never treat a client-chosen key as an access permission**: receipt lookups must still validate principal/tenant and operation type, and keys must have enough entropy to resist guessing.

The endpoint contract should specify:

1. The client generates **a fresh key for each new intent** and keeps that key across all retries.
2. Same key + same normalized payload → return the original result, **never creating another order**.
3. Same key + different payload → **409 Conflict** or clear error, never overwriting the prior order.
4. Same key currently in progress → return an **in-progress** response with `Retry-After` or bounded wait policy; never run a second handler concurrently.
5. Keys are retained for a published **dedupe window**; afterward, retries may no longer be recognized unless resource IDs or unique constraints still protect them.
6. Never promise infinite idempotency if receipts/tombstones have a short TTL and keys can be reused.

### 4.2. Fingerprints Must Be Based on Normalized Intent

Two JSON payloads can have identical semantics despite differing property order or whitespace:

```json
{"customerId":"C-42","items":[{"sku":"SKU-42","quantity":2}]}
```

```json
{"items":[{"quantity":2,"sku":"SKU-42"}],"customerId":"C-42"}
```

Do not hash raw JSON bytes if the contract treats both payloads above as the same request. **Normalize** using a validated DTO/command, sort JSON keys, normalize number/Unicode/whitespace formatting per business rules, and compute a stable fingerprint.

However, **do not sort arrays** if item order carries meaning. For orders, explicitly decide whether line-item order matters before canonicalizing. When prices are fetched from a catalog after submission, the fingerprint typically represents **request intent**; the initial snapshot price/response is stored so retries never recompute a new price.

```text
normalized command:
  tenant: store-01
  operation: PLACE_ORDER
  customer: C-42
  lines: [(SKU-42, quantity=2)]
fingerprint = SHA-256(canonical payload)
```

If the canonical payload holds personal data or guessable values, a plain hash may not protect confidentiality; never expose fingerprints publicly, consider HMAC with an appropriate secret, and keep raw payloads out of logs.

## 5. Two Levels of Duplicate Prevention: Stable Resource IDs and Command Receipts

Not every problem requires a separate receipt collection. Start from the practical level of guarantee needed.

### 5.1. Approach A: The Same Command Always Uses the Same Document ID

Instead of generating a fresh ID whenever an HTTP attempt arrives:

```text
DO NOT:
  HTTP attempt #1 -> UUID-A -> order A
  HTTP attempt #2 -> UUID-B -> order B

DO:
  commandId K -> deterministic order key X
  attempt #1  -> insert X
  attempt #2  -> X exists, verify fingerprint and return result
```

Principles:

1. `commandId` remains constant across retries of the same intent.
2. Document keys are **deterministically derived** from tenant + operation + command ID. Never let callers pass raw Couchbase keys arbitrarily.
3. Use **insert-only**, never `upsert`, to avoid overwriting an existing record.
4. When the key exists, read the resource and **compare fingerprints**; matching fingerprints treat creation as already accepted, while mismatched fingerprints report a conflict.
5. If the client requires **replaying the exact original response**, store an immutable snapshot of the creation result or use a separate receipt. Simply reading the **current state** of the order will not always reproduce the original `201` body, since the order might already have been paid or cancelled.

This pattern works well when **one document is the only effect**, with no external payment charges, separate reservations, or companion events. It does not by itself guarantee idempotency for side effects outside that document.

### 5.2. SDK Example: Insert-Only, Key Verification, and Fingerprinting

Assume the application service has already:

- Authenticated `trustedTenantId` and verified order-creation permissions.
- Validated input, normalized the request, and computed a stable fingerprint.
- Locked unit prices and `createdAtMillis` **once** for the new command.
- Prepared `JsonObject orderBody` containing `tenant_id`, `request_fingerprint`, and an immutable `creation_result`.

Persistence adapter:

```java
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class InsertOnceOrderStore {
    private final Collection orders;

    public InsertOnceOrderStore(Collection orders) {
        this.orders = orders;
    }

    public record CreateResult(
            String documentId, JsonObject originalResponse) {}

    public CreateResult insertOrReplay(
            String trustedTenantId,
            String trustedActorScope,
            String idempotencyKey,
            String fingerprint,
            JsonObject orderBody) {

        if (trustedTenantId == null || trustedTenantId.isBlank()
                || trustedActorScope == null || trustedActorScope.isBlank()
                || idempotencyKey == null
                || !idempotencyKey.matches("[A-Za-z0-9_-]{16,128}")
                || fingerprint == null || fingerprint.isBlank()) {
            throw new IllegalArgumentException("Invalid command identifier");
        }
        if (!trustedTenantId.equals(
                orderBody.getString("tenant_id"))
                || !trustedActorScope.equals(
                        orderBody.getString("actor_scope"))
                || !fingerprint.equals(
                        orderBody.getString("request_fingerprint"))) {
            throw new IllegalArgumentException("Body scope mismatch");
        }

        String id = "order::" + digest(
                frame("PLACE_ORDER")
                        + frame(trustedTenantId)
                        + frame(trustedActorScope)
                        + frame(idempotencyKey));

        try {
            orders.insert(id, orderBody);
        } catch (DocumentExistsException duplicate) {
            // Do not treat every duplicate key as a valid retry.
            // Verify tenant permissions and stored fingerprint.
        }

        JsonObject persisted = orders.get(id).contentAsObject();
        if (!trustedTenantId.equals(
                    persisted.getString("tenant_id"))
                || !trustedActorScope.equals(
                    persisted.getString("actor_scope"))
                || !fingerprint.equals(
                    persisted.getString("request_fingerprint"))) {
            throw new IdempotencyConflictException();
        }

        // Return the original snapshot rather than rebuilding from current state.
        return new CreateResult(
                id, persisted.getObject("creation_result"));
    }

    private static String digest(String data) {
        try {
            byte[] bytes = MessageDigest.getInstance("SHA-256")
                    .digest(data.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(bytes);
        } catch (NoSuchAlgorithmException impossibleOnModernJdk) {
            throw new IllegalStateException(impossibleOnModernJdk);
        }
    }

    private static String frame(String value) {
        return value.length() + ":" + value;
    }
}
```

`IdempotencyConflictException` is an application exception you must define. The example uses SDK 3.x `DocumentExistsException` and `JsonObject.getObject`; in production, apply defensive copying if the body could be mutated elsewhere. `HexFormat` is built into Java 17.

**Important limitations of this illustrative code:**

- After `orders.insert`, an extra `get` reads back the saved snapshot to verify results; this is not fully optimized. To avoid redundant reads, return the snapshot directly when `insert` receives a definite ACK and read back **only on duplicate/retry**.
- **Never** use `catch (Exception)` and treat every failure as "key exists." Timeouts or network failures can leave the **mutation outcome unknown**. Reconcile using the **same key** rather than generating a new ID; poll with bounded backoff/timeout and return a pending state if unconfirmed.
- If client B guesses client A's key, fingerprint and tenant checks must block replay **before returning the response**. Even within the same `tenant_id`, systems with per-customer authorization must verify actor access to the order.
- Embedding a large immutable `creation_result` inside the order document consumes storage. When payloads/responses are large, use a **separate receipt** holding minimal metadata and a safe response snapshot.
- Hashing the key does not replace authorization or key length/entropy checks. Length-prefixing scope parts with `frame(...)` avoids delimiter ambiguity. In real systems, `trustedActorScope` must come from **authenticated identity**, never a request body field treated as authorization.

### 5.3. Why Is `upsert` Still Unsafe Even With the Same ID?

```java
// Never use for create-only if the record may already have been modified.
orders.upsert(documentId, requestBody);
```

Suppose the initial request creates a `NEW` order, and later a payment handler transitions it to `PAID`. If the client retries its stale POST, `upsert` reverts the document back to `NEW`. A shared document key **does not** protect invariants under unconditional replace/upsert.

When using Spring Data `repository.save`, understand your version's entity state detection and `@Version` behavior. When the contract is **create only if absent**, use Template/SDK **insert-only** operations and test duplicate keys rather than assuming `save` always acts as `insert`.

## 6. Approach B: Command Receipts Storing the Initial Creation Result

When a single request also creates reservations, outbox events, or needs exact response replay, maintain an **idempotency receipt**.

A receipt in collection `shop.sales.command_receipts`:

```json
{
  "tenant_id": "store-01",
  "actor_scope": "customer-42",
  "operation": "PLACE_ORDER",
  "idempotency_key_hash": "hash...",
  "request_fingerprint": "sha256:...",
  "state": "SUCCEEDED",
  "resource_key": "order::store-01::cmd-8934",
  "original_http_status": 201,
  "original_response": {
    "id": "ord-8934",
    "status": "NEW",
    "total": {"amount": "250000", "currency": "VND"}
  },
  "created_at_ms": 1795595400000,
  "dedupe_until_ms": 1795681800000
}
```

`dedupe_until_ms` here **illustrates the computed deadline value** rather than a complete timestamp recipe; in production JSON, store actual integer epoch milliseconds. The receipt collection needs its own security/retention policy minimizing sensitive data inside `original_response`.

### 6.1. Receipt States

| State | Meaning | What does a retry with the same key do? |
| --- | --- | --- |
| `PROCESSING` | An attempt is currently running with no confirmed final outcome | Bounded wait or return pending; never execute concurrently |
| `SUCCEEDED` | Effects committed and result recorded | Replay stored response or return defined outcome |
| `REJECTED` | Business rejection treated as final by policy | Replay stored error (without re-running side effects) |
| `UNKNOWN` | Timeout/commit ambiguity; success or failure unconfirmed | Reconcile before retrying; never create a new ID |
| `EXPIRED` / purged | Dedupe window elapsed | Behavior governed by retention contract and stable resource keys |

Not every service must persist `PROCESSING` and `UNKNOWN` as permanent documents. In a transaction that inserts a `SUCCEEDED` receipt alongside domain mutations, intermediate states may exist only in memory or logs/monitoring. For long-running workflows, persist state and valid leases so crashes do not leave `PROCESSING` stuck forever.

### 6.2. Two Same-Key Scenarios

**Same-payload retry:** `key = K`, `fingerprint = H1`. If receipt K is already `SUCCEEDED(H1)`, return `original_response`—do not recalculate prices or emit new events.

**Misused key reuse:** `key = K`, `fingerprint = H2` differing from H1. Return a conflict without altering the receipt or creating extra resources.

**Never detect duplicates by payload hash alone.** Two distinct commands with identical contents but **different keys** must be permitted to create two orders if business rules allow. Conversely, same key with different payload is an error to report explicitly, never "update the old order to match."

### 6.3. Choosing Receipt TTL

Suppose clients are allowed to retry for 24 hours. If the receipt expires after 10 minutes, a retry at minute 30 can create a second order even though the client believes the key is still valid. Therefore:

- `dedupe_until` must cover the **real retry window**, queue redelivery delays, and reconnect durations.
- If resources need idempotency longer than receipt TTL, back them up with **stable document IDs or unique command mappings** on the source of truth.
- TTL is only storage cleanup, **not a millisecond-exact lock** or an "expired command" callback.
- When updating receipts, verify whether writes **preserve expiry** or unintentionally reset TTL.
- When storing response snapshots, evaluate privacy, encryption, and retention compliance.

How long receipts live and how post-expiry retries behave are **part of the API contract**, not merely a storage tweak.

## 7. Transactions: Committing Receipt, Resource, and Outbox Together

If creating an order requires three documents:

```text
orders          → Order NEW
command_receipts→ SUCCEEDED + original_response
outbox          → OrderCreated event
```

then running `orders.insert` followed by `receipts.insert` and `outbox.insert` separately **is not atomic**. The process can crash between steps. When resources live within the same write boundary and the Couchbase cluster supports transactions, use a **distributed transaction**.

### 7.1. SDK Transaction Pattern

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.error.TransactionCommitAmbiguousException;
import com.couchbase.client.java.transactions.error.TransactionFailedException;

public final class AtomicOrderCreator {
    private final Cluster cluster;
    private final Collection orders;
    private final Collection receipts;
    private final Collection outbox;

    public AtomicOrderCreator(Cluster cluster) {
        this.cluster = cluster;
        var scope = cluster.bucket("shop").scope("sales");
        this.orders = scope.collection("orders");
        this.receipts = scope.collection("command_receipts");
        this.outbox = scope.collection("outbox");
    }

    public void commitCreate(
            String orderId,
            String receiptId,
            String eventId,
            JsonObject orderBody,
            JsonObject succeededReceipt,
            JsonObject outboxEvent) {

        // Caller already validated tenant/authorization/fingerprint and locked
        // IDs + payloads + timestamps before starting the transaction.
        try {
            cluster.transactions().run(ctx -> {
                // Keep all DB mutations inside the same callback.
                ctx.insert(receipts, receiptId, succeededReceipt);
                ctx.insert(orders, orderId, orderBody);
                ctx.insert(outbox, eventId, outboxEvent);
            });
        } catch (TransactionCommitAmbiguousException ambiguous) {
            // DO NOT assume rollback! The application layer must reconcile
            // receiptId/orderId and return PENDING/UNKNOWN until certain.
            throw new CreateOutcomeUnknownException(ambiguous);
        } catch (TransactionFailedException failed) {
            // Could be duplicate receipt key, CAS conflict, network error, etc.
            // Read the receipt by the same key and verify fingerprint/tenant
            // before choosing replay, conflict, or bounded retry.
            throw new CreateAttemptFailedException(failed);
        }
    }
}
```

`CreateOutcomeUnknownException` and `CreateAttemptFailedException` are application exceptions you must declare. This code demonstrates **three DB-atomic mutations**, not a complete implementation of duplicate/commit-ambiguity handling, transaction retries, or HTTP responses; those belong in the application layer and integration tests.

### 7.2. Things You Must Never Do Inside the Callback

The SDK may **re-execute the transaction callback** to retry after a conflict. Therefore:

```java
cluster.transactions().run(ctx -> {
    // DO NOT: generate a new ID per attempt.
    // String orderId = UUID.randomUUID().toString();

    // DO NOT: run side effects that do not roll back with Couchbase.
    // paymentGateway.charge(...);
    // emailSender.send(...);

    // DO: use only pre-prepared IDs/payloads
    // and supported ctx.get/insert/replace/remove/query operations.
    ctx.insert(orders, stableOrderId, preparedOrderJson);
});
```

This snippet **illustrates the rule**; `stableOrderId` and `preparedOrderJson` are prepared outside. In production callbacks, never share and mutate the same `JsonObject` across retries or subscriptions; clone/copy data when needed.

Never call `collection.upsert(...)` outside `ctx` from within the callback expecting it to roll back. Never call banks, Kafka, email services, or external systems inside the lambda. To publish events, write to the **outbox** inside the transaction and let a post-commit worker publish them; consumers must deduplicate via `eventId`.

### 7.3. Prerequisites for Transactions to Work

Multi-document Couchbase transactions require supported server/SDK versions, valid durability/replica settings, RBAC permissions, timeouts, and cleanup processes. This lesson does not assume every Spring `@Transactional` automatically wraps raw Java SDK calls, nor should transactions be used on every command "just to be safer."

With Spring Data Couchbase, only repository/template operations **supported and enlisted in the proper transaction manager/context** participate in `@Transactional`. Check docs for your version, run fault-injection tests, and assert that **all three documents** appear together or none appear after the transaction completes.

### 7.4. Never Re-Run the Entire Workflow After Commit Ambiguity

```mermaid
flowchart TD
    START["Attempt order creation with key K"]
    COMMIT{"Transaction outcome?"}
    DONE["SUCCEEDED: replay receipt K"]
    FAIL["Clear FAILED: apply error and policy"]
    UNKNOWN["UNKNOWN / commit ambiguous"]
    CHECK["Read receipt/order by stable key; reconcile"]
    RESOLVE{"Verified outcome?"}
    PENDING["Uncertain: return pending, bounded re-check"]
    START --> COMMIT
    COMMIT -->|Committed| DONE
    COMMIT -->|Rejected or failed| FAIL
    COMMIT -->|Ambiguous| UNKNOWN
    UNKNOWN --> CHECK --> RESOLVE
    RESOLVE -->|Receipt SUCCEEDED with matching fingerprint| DONE
    RESOLVE -->|Insufficient evidence| PENDING
```

**Not finding it immediately does not prove rollback.** The transaction may still be finalizing/cleaning up or experiencing instability; use bounded retries/reconciliation with stable keys. Avoid relying on default SQL++ indexes to conclude a command never committed; use KV or transaction-aware lookups and handle uncertain outcomes cleanly.

## 8. Designing Idempotent Updates: "Set" vs. "Increment"

Duplicate creation is only half the problem. Once an order exists, two classes of updates typically appear:

| Command | First-run effect | Repeated identically | Conclusion |
| --- | --- | --- | --- |
| `setShippingNote("Morning delivery")` | Note becomes fixed string | Value stays unchanged | Data-idempotent |
| `setStatus("PAID")` | State moves to `PAID` if valid | Unchanged if still `PAID` | Must evaluate state machine and side effects |
| `replaceAddress(address)` | Address set to snapshot | Unchanged if no concurrent edit | Must use CAS to avoid overwriting others |
| `increaseQuantity(1)` | Quantity +1 | Quantity +1 **again** | Not idempotent |
| `addTag("priority")` to set | Adds element if absent | No duplicate if stored as a set | Can be idempotent depending on representation |
| `appendAuditEvent(event)` to array | Appends an element | Appends duplicate unless deduped | Not idempotent |
| `chargeCard(amount)` | Charges external card | May double-charge | Needs dedicated idempotency protocol |

### 8.1. Using PUT/PATCH with Preconditions and CAS

Suppose the API allows setting a shipping note while in `NEW` or `PAID` state. For a resource subject to concurrent edits, the client receives an `ETag` version token and sends:

```http
PATCH /api/orders/ord-8934/shipping-note
If-Match: "opaque-etag-v7"
Content-Type: application/json

{"shippingNote": "Deliver before 5 PM"}
```

The HTTP layer translates `If-Match` into an internal precondition, the Service verifies authorization and the state machine, and persistence writes with CAS. If the ETag is stale:

- `412 Precondition Failed` is the proper response when `If-Match` fails under HTTP semantics.
- `428 Precondition Required` can be returned if the API requires the header and the client omitted it.
- `409 Conflict` fits non-precondition business conflicts, e.g., a `SHIPPED` order forbids address edits.

`If-Match`/CAS protects **concurrent updates**, yet if the first request succeeded and its response was lost, a client retrying with the **same old ETag** may receive `412`. That does not make the set operation non-state-idempotent; it simply shows that **replaying the exact HTTP result** requires a command receipt or explicit stale-ETag handling policy.

### 8.2. SDK Example: Setting a Note with CAS

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.json.JsonObject;
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public void setShippingNote(
        Collection orders, String documentId,
        String trustedTenantId, String note) {

    if (note == null || note.isBlank() || note.length() > 500) {
        throw new IllegalArgumentException("Invalid shipping note");
    }

    GetResult current = orders.get(documentId);
    JsonObject body = current.contentAsObject();

    if (!trustedTenantId.equals(body.getString("tenant_id"))) {
        throw new OrderNotFoundException();
    }
    if ("SHIPPED".equals(body.getString("status"))
            || "CANCELLED".equals(body.getString("status"))) {
        throw new InvalidOrderStateException();
    }

    if (note.equals(body.getString("shipping_note"))) {
        return; // Desired state already exists.
    }

    body.put("shipping_note", note);
    orders.replace(
            documentId,
            body,
            replaceOptions().cas(current.cas()));
}
```

`OrderNotFoundException` and `InvalidOrderStateException` are application-defined; the snippet assumes `trustedTenantId` was already authenticated/authorized in the Service. `replaceOptions().cas(...)` prevents overwriting changes made after the read. On CAS mismatch, **re-read**, evaluate the new state and command, and choose a bounded retry or conflict—never call `replace` without CAS "just to make it pass."

**Limitations of this example:** a set operation advances CAS, while a retry seeing the same note avoids an extra write. However, if a newer command changed the note in between, a stale command retry **must not overwrite the newer value** when command ordering matters. Use `If-Match`, command IDs, and receipts to tell stale retries apart from fresh requests. If the document has a TTL, apply `preserveExpiry` or version-compatible expiry options rather than resetting TTL accidentally.

### 8.3. Why Does `quantity += 1` Need Its Own Command ID?

```http
POST /api/orders/ord-8934/increment-quantity
Idempotency-Key: qty-change-9af...

{"sku": "SKU-42", "delta": 1}
```

If retried after a timeout:

```text
quantity = 2
attempt #1: +1 → 3
attempt #2: +1 → 4    <-- business error
```

Even with the SDK's **atomic counter** operations, two repeated requests execute as **two successful increments**. Atomic increments solve concurrent increment races, not duplicate delivery of **the same command**.

Ways to handle this:

1. Redesign the API to **set quantity = 3** with an ETag when the business intent is setting an absolute value.
2. When true "+1" events are required, assign a `commandId`; record application and update quantity inside one transaction or one CAS-guarded document.
3. Keep a **bounded set of recent `commandId`s** inside the aggregate for deduplication when volume is small, never letting the array grow unboundedly. At high volume, use a dedicated receipt/inbox collection with retention and unique keys.
4. When events arrive twice or out of order, consider domain revisions and replay/reconciliation rather than abusing CAS as a business sequence number.

### 8.4. Never Let Set-Status Trigger Duplicate Side Effects

Dangerous logic:

```java
void confirmPaid(String orderId) {
    orderRepository.setStatus(orderId, "PAID"); // State-idempotent?
    paymentGateway.capture(orderId);           // NOT idempotent by default.
}
```

Safer design:

- `ConfirmPayment` carries a deduplicatable **payment event ID** / provider transaction ID.
- The Payment owner verifies callback signatures, tenant, and provider transaction state.
- The Order owner transitions state with CAS/transaction and writes an outbox event atomically.
- External capture/notifications run via workers using **provider-specific idempotency keys**.
- Retries with the same `paymentEventId` replay the recorded outcome instead of double-charging or sending duplicate emails.

Never assume `if (status == PAID) return` is enough in all cases: the order might already have progressed to `SHIPPED`, and a stale retry must still be recognized via **command receipt** rather than reverting state to `PAID`.

## 9. Idempotent Deletes: Hard Delete, Soft Delete, and Tombstones

HTTP `DELETE` is idempotent in terms of **target state effect**: after repeated deletes on the same resource, the resource remains inaccessible as before. However, implementation determines whether clients can tell "already deleted" apart from "never existed."

### 9.1. Both Response Contracts Can Be Valid

| Call | Policy A: final state matters | Policy B: deletion proof |
| --- | --- | --- |
| First DELETE | `204 No Content` | `204 No Content` |
| Retry after deletion | `204 No Content` | `404 Not Found`, or `410 Gone` if tombstone exists |
| ID never existed | `204` under existence-hiding policy | `404` |

Returning `404` on the second call **does not make DELETE non-idempotent** in HTTP, because the intended effect—the resource being absent—still holds. Yet for workflows needing to replay the **business outcome of a delete command**, a receipt or tombstone identifies the same command and returns the appropriate response.

### 9.2. Hard Deletes and the ABA Risk

```text
T0: Order ID X exists, generation A.
T1: DELETE X succeeds.
T2: Another request recreates X with new data, generation B.
T3: Stale retry of old DELETE X -> accidentally deletes resource B.
```

This is a variant of the **ABA / recreate risk**. Plain `collection.remove(X)` cannot tell which generation of the resource the delete command targeted. Defenses include:

- **Never reuse resource IDs** within the protection window; use insert-only with stable keys.
- Use `If-Match`/CAS to delete **only the exact observed version**, never a newly created document at the same key.
- Keep a tombstone/receipt recording generation, `deleteCommandId`, status, and dedupe window.
- When deletion history is required, avoid immediate hard deletes; use `DELETED`/`CANCELLED` managed by the aggregate owner.

### 9.3. SDK Hard Delete with CAS

```java
import static com.couchbase.client.java.kv.RemoveOptions.removeOptions;

var current = orders.get(documentId);
if (!trustedTenantId.equals(
        current.contentAsObject().getString("tenant_id"))) {
    throw new OrderNotFoundException();
}

orders.remove(documentId, removeOptions().cas(current.cas()));
```

CAS prevents deleting a **version modified between `get` and `remove`**. If retried after deletion, the new `get` raises `DocumentNotFoundException`; the handler maps it according to your API's DELETE policy. To recognize whether a retry belonged to the same command, store a receipt **persisting beyond the hard delete** or use a tombstone.

### 9.4. Soft Delete with Identified Commands

A soft-deleted document:

```json
{
  "tenant_id": "store-01",
  "status": "DELETED",
  "deleted_at_ms": 1795595400000,
  "delete_command_id": "delete-K-17",
  "deletion_reason": "USER_REQUEST",
  "original_order_id": "ord-8934"
}
```

The write path must go through the Service/domain:

1. Verify the actor is authorized to delete **that specific order**, not merely knowing the tenant or key.
2. Read current status and CAS.
3. If `status=DELETED` and `deleteCommandId` matches, **replay the outcome** without emitting new events.
4. If the current state forbids deletion (e.g., already shipped), return a conflict.
5. Write the tombstone state and outbox intent in **one document mutation** or one transaction if the outbox is separate.
6. On CAS mismatch, re-read and reconcile with the command ID; never overwrite via `upsert`.

Tombstones prevent same-ID recreation and support auditing, at a storage cost. **Never retain personal data in tombstones indefinitely** if retention/privacy rules mandate erasure; keep minimal markers, hashes, and controlled lifetimes instead.

### 9.5. TTL and Delete Idempotency

Setting a TTL on tombstones or receipts is a **retention** decision:

- Too short a TTL → stale retries arriving after expiration may recreate or delete a new resource sharing the key.
- Long TTL → storage overhead plus personal-data and compliance obligations.
- TTL never automatically triggers `ReleaseInventory`, refunds, or external cleanups.
- Updating tombstones must preserve expiry per policy when using `replace`/SDK calls.

**Separate deadlines:** `deletedAt` is the business timestamp; `dedupeUntil` is the retry recognition window; `expiry` is when the server may purge the document. Never collapse all three into one value merely for convenience.

## 10. Outbox and Idempotent Consumers: One Command Never Triggers Two Effects

Suppose creating an order must emit `OrderCreated`:

```java
// Unsafe if process crashes between these two calls:
orderRepository.save(order);
eventPublisher.publish(new OrderCreated(order.getId()));
```

If the DB write succeeds but publishing fails, the event is lost. If you publish first and the transaction rolls back, downstream receives an event for a nonexistent order. The fix is the **transactional outbox**:

```text
Same Couchbase commit:
  Order NEW
  CommandReceipt SUCCEEDED
  Outbox(OrderCreated, eventId = stableCommandId + "/ORDER_CREATED")

After commit:
  Outbox publisher -> message broker
  Consumer inbox/dedupe -> downstream effect
```

The outbox publisher may resend the same event after timing out before receiving a broker ACK. Systems therefore typically accept **at-least-once delivery** and build **idempotent consumers**:

```text
inbox::<consumer>::<eventId>
  => processed already?
      yes: no-op / replay
      no: apply effect and mark processed atomically when possible
```

When a consumer updates a Couchbase projection and records its inbox entry together, wrap both mutations in a transaction. When the consumer calls external APIs (payments/notifications), use the provider's idempotency protocol and reconciliation—DB transactions do not cover those HTTP side effects.

**CAS differs from domain revision:** CAS is Couchbase concurrency metadata; `eventId` prevents duplicates, and `aggregateRevision` tracks order/replay. Never compare CAS values from two different documents as a global ordering.

## 11. Layered Design: Who Owns Idempotency?

An API should never cram deduplication, transactions, domain rules, and SQL++ into the Controller. Pragmatic architecture:

```mermaid
flowchart TB
    HTTP["HTTP: POST/PUT/PATCH/DELETE + Idempotency-Key"]
    API["Controller + DTO validation"]
    AUTH["Trusted identity / authorization"]
    APP["Command Service: normalize, scope, fingerprint"]
    DOMAIN["Order aggregate: state machine"]
    IDEM["Idempotency coordinator / receipts"]
    STORE["OrderStore: insert/replace/remove + CAS"]
    OUTBOX["Outbox writer"]
    DB["Couchbase KV / transactions"]
    WORKER["Outbox publisher -> external systems"]
    HTTP --> API
    API --> AUTH
    API --> APP
    AUTH --> APP
    APP --> DOMAIN
    APP --> IDEM
    APP --> STORE
    IDEM --> DB
    STORE --> DB
    APP --> OUTBOX --> DB
    DB -. "committed events" .-> WORKER
```

| Layer | Responsibilities | Should not do |
| --- | --- | --- |
| Controller | Read headers, validate JSON/key format, map HTTP status and responses | Call `Cluster.query` directly, recompute prices on retry |
| Application command service | Enforce authorization, canonicalize, compute fingerprint, apply replay/conflict/pending policy | Store `ResponseEntity` as a domain object |
| Domain aggregate | State invariants, transition rules, data validation | Call banks, send emails, or inspect request headers |
| Idempotency coordinator | Claim keys, read receipts, match payloads, reconcile unknown outcomes | Ignore tenant/actor or mark "succeeded" on timeout |
| Persistence adapter | `insert`/CAS/transactions/expiry, document mapping, key lookups | Decide whether a user can confirm payment |
| Outbox / consumer | Publish committed results, deduplicate events | Publish before commit or run side effects in retryable callbacks |

### 11.1. Controller Illustrating the Create Contract

```java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import java.net.URI;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderCommandService commands;
    private final CurrentIdentity identity;

    public OrderController(
            OrderCommandService commands, CurrentIdentity identity) {
        this.commands = commands;
        this.identity = identity;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest request) {

        CommandOutcome<OrderResponse> outcome = commands.place(
                identity.requireAuthorizedScope(),
                key,
                request);

        return ResponseEntity.status(outcome.httpStatus())
                .location(URI.create(
                        "/api/orders/" + outcome.body().id()))
                .body(outcome.body());
    }
}
```

`CurrentIdentity`, `OrderCommandService`, `OrderResponse`, and `CommandOutcome<T>` are **illustrative application types** that must be defined in your project. Here `CommandOutcome<T>` exposes at least `int httpStatus()` and `T body()`, backed by storing/reading confirmed responses in receipts. Never assume every `place` call returns a full body: `UNKNOWN`/in-progress cases may use a dedicated exception or a `202` outcome lacking an `OrderResponse`, so the Controller must handle that branch explicitly rather than calling `outcome.body().id()` unconditionally.

**Note:** When `Idempotency-Key` is missing, Spring MVC returns `400` because `@RequestHeader` is required. When the key has invalid format or insufficient entropy, the Service or validator returns a controlled error. Never log or use raw header values directly in document keys; normalize and hash per policy.

### 11.2. Operation States Over HTTP

| Case | Appropriate response | Notes |
| --- | --- | --- |
| First creation succeeds | `201 Created` + `Location` | Store original status/response in receipt |
| Retry with same key & payload after success | Replay original `201`/body or contract-defined response | Never create extra resources or events |
| Same key, different payload | `409 Conflict` | Ensure no data from another principal leaks |
| Key still `PROCESSING` | `202 Accepted` + `Retry-After` or documented in-progress error | Never run the same key concurrently |
| Server has not resolved commit ambiguity | `202` pending or `503` with retry/reconciliation guidance | Never declare definite failure when it may have committed |
| `If-Match` precondition fails | `412 Precondition Failed` | Do not apply mutation |
| Forbidden state transition | `409 Conflict` per API contract | Business error, not CAS |
| Repeated DELETE | `204`, `404`, or `410` per policy | Remains effect-idempotent if side effects do not repeat |

For asynchronous workflows, you can expose an operation-status endpoint:

```http
GET /api/operations/{commandId}
```

It must verify **tenant, actor, and resource permissions**, returning only minimal authorized operation status. Never accept `commandId` as proof of authorization merely because the client knows the string. Include correlation IDs for log/trace matching when returning `PENDING`.

### 11.3. Never Embed Response JSON Schemas Forever in Receipts Without Versioning

If the API changes schema six months later, replaying a `v1` response snapshot to a `v2` client can break the client. Receipt contracts should specify:

- `apiVersion` or the response format version of the original command.
- How retries hitting the same endpoint/version behave after deployments.
- Storing only essential data (resource ID, immutable creation summary), or storing versioned snapshots alongside compatible decoders.
- Aligning dedupe retention with the required version compatibility window.

The goal is **replaying the right effect**, not hoarding legacy JSON blobs forever without a migration or retention plan.

## 12. Dedupe Claim When Two Requests Arrive Concurrently

Harder than a retry after success is **two requests sharing the same key arriving nearly simultaneously**:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Couchbase
    A->>DB: INSERT receipt(K, PROCESSING)
    B->>DB: INSERT receipt(K, PROCESSING)
    DB-->>A: Succeeded - claimed K
    DB-->>B: DocumentExists
    A->>DB: Execute command + finalize
    B->>DB: GET receipt(K), compare fingerprint
    DB-->>B: PROCESSING or SUCCEEDED
    Note over B: Do not run business logic twice
```

**Never do this**:

```java
if (!repository.existsById(receiptKey)) {
    repository.save(new Receipt(receiptKey));
    // ... execute business side effects ...
}
```

Two requests can both observe `false` before either calls `save`. That is a classic **check-then-act** race condition. Claim using **atomic insert-if-absent**, or place the receipt and resource inside a single Couchbase transaction with insert-only semantics.

### 12.1. `PROCESSING` Can Get Stuck After a Crash

If claiming a receipt in `PROCESSING` state before executing a workflow:

- Record `leaseOwner`, `leaseUntil`, `attemptId`, and command fingerprint.
- Once the lease expires, a recovery worker can reclaim via CAS/version **only after reconciling** prior outcomes.
- Never see `PROCESSING` older than 30 seconds and blindly create a new order; the old owner might have committed the resource before crashing before updating the receipt.
- For external side effects, leases alone do not guarantee at-most-once effects; provider idempotency keys and inbox/outbox remain mandatory.

Never treat a `PROCESSING` receipt's TTL as a complete **distributed lock**. TTL only purges documents—it provides no fencing token to block a stalled old worker that wakes up. When ownership moves from worker A to B, use versions/fencing tokens and conditional writes so A cannot apply stale effects.

### 12.2. Key Collisions and Payload Mismatches Differ

When `insert` reports a duplicate:

1. Read the receipt/document via KV.
2. Verify the receipt's tenant/actor/operation matches the authorized scope.
3. Compare fingerprints per canonicalization rules.
4. If **different**, return conflict and audit potential key misuse.
5. If **identical**, inspect `PROCESSING`/`SUCCEEDED`/`UNKNOWN` and replay, wait, or reconcile.

Never just write `catch (DocumentExistsException) { return 200; }`. A key can already exist because a client reused it for **a different command** or tried guessing another user's key.

## 13. Secondary Indexes, Consistency, and TTL in Idempotent Design

### 13.1. Prefer KV for Key Deduplication

Determining "was command K already received?" requires a fast lookup verifying document state **by exact key**. `collection.get(receiptKey)` or its transactional equivalent is usually far better than a SQL++ query:

```sql
SELECT *
FROM `shop`.`sales`.`command_receipts` AS r
WHERE r.idempotency_key_hash = $hash;
```

This SQL++ query requires an index, incurs secondary index lag depending on scan consistency, and does not enforce key uniqueness under races. **When the goal is claiming a unique key, use KV insert-only on a deterministic document ID**, not `SELECT` followed by insert.

### 13.2. Distinguish Read-Your-Writes from Deduplication

`OrderRepository.findById(id)` typically uses KV, whereas a SQL++/secondary-index `findByTenantIdAndStatus` may lag behind newly created orders. Retrying order creation **must never inspect an empty search result and conclude the order does not exist**.

If the API must display data immediately after POST:

- Return `OrderResponse` from the just-committed receipt/resource.
- If a list query must immediately see the record, use suitable **scan consistency** (`REQUEST_PLUS` or mutation-state if supported) and measure latency.
- If listings come from asynchronous projections, document convergence SLAs or provide a source-of-truth read path.
- Never use `REQUEST_PLUS` as a deduplication mechanism: it does not replace atomic inserts and request fingerprints.

### 13.3. Order, Receipt, and Tombstone TTLs Differ

| Document | Can use TTL? | Considerations |
| --- | --- | --- |
| Main order | Per business retention/compliance | Expiring orders too early lets retries recreate them if receipts also expired |
| `SUCCEEDED` receipt | After the committed dedupe window | Late keys are no longer recognized; define post-window policy |
| `PROCESSING` receipt | Cleanup per lease/recovery policy | TTL is not a lock; reconcile outcomes |
| Delete tombstone | Per recreate prevention and audit needs | Too short a TTL causes ABA against stale retries |
| Outbox event | After publish **and** safe reconciliation | Never purge before downstream processing |

When updating documents that carry expiry, `replace`/`upsert` can alter TTL behavior. Java SDK's `preserveExpiry(true)` requires Couchbase Server 7.0+; older servers require explicitly reading and re-applying expiry. Test create, update, and delete/migration flows with TTLs to prevent unintended retention loss.

### 13.4. Indexes Serve Operational Dashboards, Not Key Claiming

To monitor pending receipts or drive recovery jobs by `leaseUntil`, a SQL++ index can help:

```sql
CREATE INDEX ix_receipts_state_lease
ON `shop`.`sales`.`command_receipts`(
    state, lease_until_ms
);
```

Yet indexes do not change the **insert-only receipt key** rule. `EXPLAIN` optimizes operational dashboards and recovery workers—never use it to prove key uniqueness. Avoid creating production primary indexes just to make a test pass.

## 14. Reactive: Publishers Can Be Re-Subscribed

In WebFlux, a command may re-run when clients retry or when a `retry(...)` operator re-subscribes to a publisher. That makes these rules even more critical:

1. IDs and idempotency keys must stay **stable** across subscriptions belonging to **the same command**.
2. Request payloads need immutable snapshots; never mutate a shared `JsonObject` across subscriptions.
3. Never write `Mono.just(blockingRepository.save(...))`: the blocking call executes before the publisher is even built.
4. With the reactive SDK, duplicate `insert` errors must check fingerprints/receipts rather than swallowing all errors.
5. Never place external side effects upstream of `retryWhen` without idempotency guards.

### 14.1. Reactive Insert-Only Skeleton

```java
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.ReactiveCollection;
import com.couchbase.client.java.json.JsonObject;
import reactor.core.publisher.Mono;

public Mono<String> createOnceReactive(
        ReactiveCollection orders,
        String stableOrderId,
        String trustedTenantId,
        String fingerprint,
        JsonObject preparedBody) {

    // Validate and lock stableOrderId/fingerprint in the application layer beforehand.
    // preparedBody must be a dedicated snapshot for this command.
    return Mono.defer(() ->
            orders.insert(stableOrderId, preparedBody)
                    .thenReturn(stableOrderId)
                    .onErrorResume(DocumentExistsException.class, ex ->
                            orders.get(stableOrderId)
                                    .flatMap(existing -> {
                                        JsonObject body =
                                                existing.contentAsObject();
                                        if (!trustedTenantId.equals(
                                                body.getString("tenant_id"))
                                                || !fingerprint.equals(
                                                body.getString(
                                                        "request_fingerprint"))) {
                                            return Mono.error(
                                                    new IdempotencyConflictException());
                                        }
                                        return Mono.just(stableOrderId);
                                    })));
}
```

This is an **illustrative skeleton**: place the method in a class, define application exceptions, and in production add actor/customer authorization, dedupe windows, snapshot replay, and timeout/unknown-outcome handling. `onErrorResume` catches **only duplicate keys**, never turning arbitrary errors into success. If `preparedBody` is a mutable `JsonObject`, avoid mutating it across subscriptions or rebuild it from an immutable command inside `defer`.

### 14.2. The `retry` Operator Is Not the Answer to Every Failure

```java
// Never blindly retry commands with side effects.
publisher.retry();
```

When retrying specific error types, use bounded retries/backoff, predicated on mutations having **fixed keys, deduplication, and reconciliation**. When catching `TransactionCommitAmbiguousException`, never assume the callback rolled back and re-run the workflow with fresh IDs.

For reactive transactions, verify transaction operator/context propagation against your actual Spring Data and SDK versions. Never mix a reactive transaction with arbitrary blocking `repository.save` calls expecting them to share a commit boundary.

## 15. Multi-Layer Idempotency Testing

A unit test checking "call method twice and get the same ID" does not prove production idempotency. You must verify **final Couchbase effects** and side effects under network faults and concurrent requests.

### 15.1. Outcome Matrix to Prove

| Scenario | Input command | Data outcome | HTTP / command outcome |
| --- | --- | --- | --- |
| Create succeeds | K, payload A attempt 1 | 1 Order + 1 receipt + 1 outbox event | 201 + stable Location |
| Create retry | K, payload A attempt 2 | **Still 1** Order/receipt/event | Replays A's result |
| Reuse key, different payload | K, payload B | Order A untouched | 409 |
| Two concurrent POSTs | K, payload A in parallel | Only one execution wins claim | One succeeds, other replays or gets pending |
| Two POSTs, different keys | K1 and K2, same payload A | 2 orders **if** business permits | 2 distinct outcomes |
| Timeout after commit | K, payload A | 1 committed Order | Reconciled/replayed; never creates K2 |
| Transaction rollback | Error before commit | Zero Order, succeeded receipt, or outbox | Clear failure, never reports success |
| Stuck `PROCESSING` | Worker loses connection | Never blindly re-executed | Lease recovery + reconciliation |
| Repeated PUT/set | Set same note | Note unchanged; no duplicate event | Success/no-op or precondition per policy |
| Repeated increment | Command `+1`, same ID | Incremented **only once** | Replays outcome |
| CAS conflict | Two **different** commands edit | Zero lost updates | One succeeds, other conflicts/retries safely |
| Repeated DELETE | Same delete command | Deleted/tombstoned, no duplicate side effects | 204/404/410 per contract |
| Delete then recreate same ID | Stale delete retry | Never deletes new generation | Protected by precondition/receipt/tombstone |
| Receipt TTL expired | K arrives past dedupe window | Per retention contract | Never promises infinite replay |
| Duplicate event delivery | Event E twice | Projection/payment applied once | Consumer deduplicates |

Assert on **stored data and side-effect counts**, not just HTTP status codes. A `204` response that still triggers a second notification is a business idempotency bug.

### 15.2. Unit Test: Create Command Preserves Fingerprint and Price Snapshot

In a JUnit class with `OrderCommandService service` wired with fake/spy adapters:

```java
import static org.assertj.core.api.Assertions.*;
import org.junit.jupiter.api.Test;

@Test
void sameKeyAndPayloadReplaysFirstResult() {
    String key = "K_valid_1234567890";
    var request = validCreateOrderRequest();

    var first = service.place(authorizedScope, key, request);
    var second = service.place(authorizedScope, key, request);

    assertThat(second.resourceId()).isEqualTo(first.resourceId());
    assertThat(second.originalTotal()).isEqualTo(first.originalTotal());
    assertThat(fakeStore.numberOfOrders()).isEqualTo(1);
    assertThat(fakeOutbox.numberOfOrderCreatedEvents()).isEqualTo(1);
}

@Test
void sameKeyAndDifferentPayloadMustConflict() {
    String key = "K_valid_1234567890";
    service.place(authorizedScope, key, requestWithQuantity(2));

    assertThatThrownBy(() -> service.place(
            authorizedScope, key, requestWithQuantity(3)))
            .isInstanceOf(IdempotencyConflictException.class);
    assertThat(fakeStore.numberOfOrders()).isEqualTo(1);
}
```

This is **contract pseudocode**, not a standalone runnable class: `validCreateOrderRequest`, `requestWithQuantity`, `authorizedScope`, `fakeStore`, `fakeOutbox`, and the outcome type must be defined in your test fixture. It proves intent at the **application layer**; fake adapters cannot prove Couchbase transaction atomicity.

**Price-change test:** after the first attempt succeeds, make `PriceCatalog` return a new price and retry the same key/payload. The replayed response must retain **the initial attempt's price and timestamp**, never recalculating current prices. This bug is frequently missed when implementations only stabilize order IDs.

### 15.3. Integration Test: CAS Prevents Lost Updates

With Spring Data `OrderDocument` carrying `@Version Long version`, create an isolated fixture and test:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import org.springframework.dao.OptimisticLockingFailureException;

OrderDocument first = repository.findById(documentId).orElseThrow();
OrderDocument second = repository.findById(documentId).orElseThrow();

first.setShippingNote("Morning");
repository.save(first);

second.setShippingNote("Afternoon");
assertThatThrownBy(() -> repository.save(second))
        .isInstanceOf(OptimisticLockingFailureException.class);
```

This snippet belongs **inside an integration test with a real repository/Couchbase instance**. It proves CAS/optimistic locking only, not command deduplication. Also test stale `If-Match` headers over HTTP to verify the expected status code.

### 15.4. Integration Test: Two Concurrent Creates Using One Key

To catch `exists → save` races, run two real concurrent tasks in the same test:

```text
Given:
  tenant = it-<UUID>
  commandKey = K
  requestFingerprint = H1

When:
  A and B are synchronized to start POST(K, H1) simultaneously

Then:
  Only 1 Order exists for command K
  Only 1 receipt exists for K
  Only 1 OrderCreated outbox entry exists with matching eventId
  Zero duplicate stock/payment side effects
  A/B receive success+replay or one success and one pending per policy
```

**Never rely on** Java `synchronized` in a singleton Service as your primary deduplication guard: multiple pods/instances run separate JVMs. Verify with **insert-only/transactions** against real Couchbase. Use controlled barriers/hooks to force true overlap rather than fast tests accidentally executing sequentially and passing falsely.

### 15.5. Fault Injection at Failure Points

Intentionally inject failures at each boundary:

```text
F0. After claiming PROCESSING receipt, before creating Order
F1. After creating Order, before finalizing receipt (if non-transactional)
F2. Right after transaction commit, before HTTP response
F3. After outbox publish, before writing ACK / marking SENT
F4. After DELETE succeeds, before client receives 204
F5. After CAS read, before replace/remove
```

Expectations:

- **F0:** lease/recovery resolves `PROCESSING`; no two valid executions run concurrently.
- **F1:** if using three separate mutations, the test catches half-completed state—proving why transactions or saga/reconciliation are needed.
- **F2:** client retry with K looks up the committed outcome without creating a new resource.
- **F3:** worker can republish; consumer deduplicates by `eventId`.
- **F4:** DELETE retry never deletes a newer resource generation.
- **F5:** CAS mismatch or command re-evaluated; zero lost updates.

For transactions, test rollback by forcing an invalid mutation **inside the same transaction**, then read **every document via KV** afterward rather than asserting only the exception. Under simulated commit ambiguity, never treat a network error as proof of rollback.

### 15.6. What to Verify When Using SQL++

Integration tests should seed two tenants plus an out-of-scope key, then:

1. Look up receipts via KV using scoped keys.
2. Query order listings after mutations at the chosen scan consistency.
3. If counts diverge right after writes, separate **index lag** from deduplication bugs.
4. Run `EXPLAIN` for receipt/outbox operational dashboards; never use `SELECT` queries to claim key uniqueness.
5. Inspect CAS/expiry metadata when testing updates or tombstones.
6. Delete exact fixture keys in `finally`/`@AfterEach` instead of wiping shared collections.

## 16. Common Mistakes and How to Fix Them

### 16.1. "On POST Retry, Just Search for an Order with the Same Customer/SKU"

False: two legitimately separate orders can share customer, SKU, and quantity. Business fields are not proof of **the same intent**. Use a client-maintained command ID, scope, and fingerprint instead of inferring deduplication from coincidental business values.

### 16.2. "With the Same Document ID, `upsert` Is Idempotent"

False: `upsert` can overwrite state updated by another flow and alter CAS/expiry. Use **insert-only** for creation, CAS for updates, and receipts for command retries.

### 16.3. "If GET Search Misses It, Create It Again"

False: secondary indexes can lag behind KV writes. Look up **stable keys**/receipts via KV and reconcile; `NOT_BOUNDED` SQL++ never proves a mutation did not happen.

### 16.4. "CAS Makes Every Command Idempotent"

False: CAS checks only the version at write time. Two sequential increments reading the latest CAS both succeed and increment twice. Use **command ID deduplication**, or turn the command into setting an absolute value where appropriate.

### 16.5. "DELETE Is Idempotent, So Sending Emails Every Time Is Fine"

False: an idempotent HTTP verb does not protect notifications, refunds, or outbox events. Deduplicate by delete command/event ID and retain outcomes or tombstones long enough.

### 16.6. "Same `Idempotency-Key` Always Means the Same Request"

False: keys can be reused with different payloads, actors, endpoints, or API versions. Scope must include tenant/actor/operation and fingerprints must be compared; mismatched payloads must return conflict.

### 16.7. "Just Catch Every Error and Retry"

False: timeouts can leave an **unknown outcome**; transaction callbacks can retry; external side effects do not roll back with Couchbase. Retry selectively by error class with backoff, retry caps, and reconciliation.

### 16.8. "A `PROCESSING` Receipt with TTL Is a Distributed Lock"

False: TTL provides no fencing; a stalled old worker can resume past lease timeout. Use CAS/lease generations, conditional writes, and effect deduplication. For long workflows, use durable state machines and reconciliation.

### 16.9. "Keeping Receipts Forever Makes the System Safe"

Not quite: storing unbounded responses and sensitive fields introduces privacy risks, index/storage bloat, and schema drift issues. Pick a justified retention window, strip unnecessary personal data, and keep hashes/opaque IDs when sufficient for audits.

### 16.10. "Keep Retrying `409`/`412` Until It Succeeds"

Conflicts may mean **another command legitimately updated the resource**; never drop preconditions to force a write. Re-read state, verify whether the command still makes sense, and return an error when stale intent is no longer valid.

## 17. Architectural Decisions by Use Case

| Use case | Use first | When you need more |
| --- | --- | --- |
| Create standalone document, no side effects | Stable key + `insert` + fingerprint | Separate receipt if exact response replay is required |
| POST creating order + event | Receipt + Order + Outbox in one transaction | Consumer inbox, provider idempotency |
| Set field in one document | Read/validate + `replace` with CAS | Command receipt if client requires exact result replay |
| Update counter / delta | Atomic mutation if concurrency fits | **Mandatory deduplication** by command ID on retries |
| State machine transition | Aggregate method + CAS | Receipt/outbox for commands/events and side effects |
| Simple resource delete, no recreate | KV `remove`, clear 204/404 policy | CAS if `If-Match` is required |
| Delete with refunds/releases/recreate risk | Tombstone + command ID + CAS | Transaction/outbox/saga, retention |
| Multi-document invariant under one Couchbase owner | Transaction with stable IDs | Retry/unknown-outcome handling and reconciliation |
| Side effects outside Couchbase | Saga/outbox + provider idempotency API | Inbox/deduplication, monitoring |

**Match guarantees to risk:** a display-name endpoint does not need a complex saga. Conversely, you cannot rely on `upsert` and a hope that "the client sends only once" when charging cards or deducting stock.

## 18. Implementation and Operations Checklist

### 18.1. Command Contract

1. Is the **effect type** defined: create-only, absolute set, delta, transition, hard delete, or soft delete?
2. What is the **retry scope**: tenant, actor, operation type, resource, key, and API version?
3. Do clients generate **fresh keys for new commands**, keep keys on retry, and meet entropy/length rules?
4. Is the payload fingerprint computed from a **normalized command** independent of meaningless JSON key order?
5. Does same key + different payload return conflict, and same key + same payload replay/handle per state?
6. Are `PENDING`/`UNKNOWN`, dedupe windows, and outcome-lookup contracts clearly defined?
7. When using `If-Match`, are `412`/`428` and receipt interactions specified?
8. Do HTTP responses return stable resource IDs/`Location` without recalculating prices or timestamps on retry?

### 18.2. Persistence / Couchbase

1. Do create-only paths use **`insert`**, never accidentally calling `upsert` and overwriting existing records?
2. Do updates check tenant/actor, invariants, and CAS/`@Version`, with conflicts classified cleanly?
3. Do deletes prevent deleting newer generations and respond consistently per policy?
4. Do receipt claims use **atomic insert**, never `exists + save`?
5. Are receipt, resource, and outbox atomic when **invariants demand it**, with compatible transaction manager/callbacks?
6. Are stable IDs, price snapshots, and `eventId` locked **before transaction attempts**?
7. Are retryable callbacks free of external APIs, fresh random IDs, and uncontrolled shared mutable objects?
8. Does commit ambiguity trigger reconciliation instead of assuming rollback?
9. Are CAS metadata and domain revisions kept separate without manually incrementing CAS?
10. Do TTL/expiry settings never shorten the promised dedupe window or reset unexpectedly during replaces/migrations?

### 18.3. Security and Data Lifecycle

1. Is tenant/actor scope derived from an authenticated principal rather than unverified client JSON/headers?
2. Is a user guessing another user's key blocked **before replaying receipts/results**?
3. Do fingerprints/receipts/outbox contain PII or payment data, and are encryption/redaction/retention policies applied?
4. Are rate limits in place against clients flooding millions of random receipt keys?
5. Do hard deletes/tombstones satisfy data erasure and audit requirements without over-retaining PII?
6. Do logs/traces use correlation IDs **without printing full `Idempotency-Key`**, raw payloads, or provider secrets?

### 18.4. Observability and Recovery

Monitor at minimum:

| Metric / signal | What it helps detect |
| --- | --- |
| `idempotency.hit` | Retry/replay rate |
| `idempotency.key_conflict` | Key reused for different payload, client bug, or abuse |
| `idempotency.in_progress_age` | Stuck claims or overly slow workflows |
| `idempotency.unknown_outcome` | Timeouts / commit ambiguity requiring reconciliation |
| `cas.conflict` | Multiple writers contending on one document |
| `transaction.retry`, `transaction.abort` | Contention, timeouts, durability issues |
| `outbox.oldest_pending_age` | Events at risk of not publishing |
| `consumer.duplicate_event` | At-least-once deliveries requiring deduplication |
| `receipt.expired_vs_retry` | Retries arriving past the retention window |
| `api.create_latency_p95/p99` | Cost of receipt reads, transactions, and queries |

An operational procedure when a receipt is stuck in `UNKNOWN`:

1. Look up by **stable receipt key / command ID** within proper authorization scope.
2. Inspect receipt, Order, and outbox states via appropriate APIs; never rely solely on `NOT_BOUNDED` SQL++.
3. If commit evidence with matching fingerprint exists, mark/replay `SUCCEEDED` using safe CAS/transactional updates.
4. If definite failure evidence exists, apply retry/compensation policy.
5. If evidence remains inconclusive, keep `UNKNOWN`, alert/escalate, and run bounded reconciliation retries; **never create a brand-new order automatically**.
6. Audit the reason and timestamp of state resolution; never manually edit receipts without an audit trail.

## 19. Practice Exercises

### Exercise 1 — Classifying Idempotency

Given commands `setNote("A")`, `quantity += 2`, `deleteResource(id)`, `addTagToSet("hot")`, and `capturePayment(100000)`, which are **state-idempotent**? Which still need receipts/idempotency to guard **side effects**?

**Suggested answer:** `setNote`, resource deletion, and set insertion can be state-idempotent; increment and capture are not by default. Any command triggering events, emails, or payments still requires use-case deduplication; identical final state does not guarantee identical side effects.

### Exercise 2 — Fixing Duplicate POST Creation

The server currently runs:

```java
String id = UUID.randomUUID().toString();
repository.save(new OrderDocument(id, request));
```

Clients retry after timeouts. Add `Idempotency-Key`, scope keys by tenant/actor/operation, and specify insert-only, fingerprinting, and duplicate-key handling.

**Hint:** derive deterministic resource/receipt keys from command IDs with atomic insert-if-absent; matching key/fingerprint replays, mismatched fingerprint returns `409`; never change IDs on retry.

### Exercise 3 — Receipts and Transactions

Order placement must create `Order`, `CommandReceipt`, and `OutboxEvent`. If three separate `insert` calls run independently, list at least two crash points leaving partial state and design a fix.

**Suggested answer:** crashing after Order but before receipt leaves retries unaware the order exists; crashing after receipt but before outbox loses downstream events. Wrap in a Couchbase transaction within the same boundary, or use saga/reconciliation across external systems.

### Exercise 4 — Why CAS Alone Is Insufficient for Increments

A counter document updates with CAS, and each `+1` request succeeds upon re-reading the latest CAS. A client retries the same command twice; what happens? Show how to track `commandId` alongside the mutation.

**Answer:** it increments twice because CAS guards only concurrent races. You need a unique receipt/inbox by ID—either inside the same transaction as the counter or embedded in the same document under CAS with a bounded storage policy.

### Exercise 5 — Repeated DELETE and ABA

Order X is deleted, then another service recreates X for a new order. A stale DELETE retry arrives later. Why is HTTP-idempotent DELETE **insufficient** to protect the new generation? Propose combining generations, CAS, tombstones, or non-reused IDs.

**Hint:** without receipts/generations, stale retries cannot distinguish old X from new X. Bind delete commands to resource version/generation and retain tombstones long enough.

### Exercise 6 — PATCH with `If-Match`

A customer sends `PATCH shippingNote` with an old ETag; the first request actually succeeded, though its response was lost. A retry with the same ETag receives `412`. Does this contradict state-idempotency of `set`? How can you replay the outcome of **the same command** without overwriting newer commands?

**Suggested answer:** no contradiction; `412` enforces the precondition while setting the same value remains state-idempotent. A command-ID receipt can store the first outcome; permissions and fingerprints are verified before replay rather than bypassing CAS to re-apply.

### Exercise 7 — `PriceCatalog` Changes Prices Mid-Retry

A POST with key/payload creates an order totaling 250,000 VND, but the client misses the response. The SKU price rises to 275,000 VND before the retry. If the Service recalculates prices every attempt, what bugs arise? List the minimum data to store for replay.

**Hint:** store request fingerprint, `orderId`, price snapshot/total, and initial response result. Retries must neither create a second order nor silently alter the unit price of the prior command.

### Exercise 8 — Commit Ambiguity

A transaction creating order/receipt/outbox times out at commit. The worker cannot tell whether it committed or rolled back. Design an investigation flow using stable keys and `SUCCEEDED`, `UNKNOWN`, `FAILED` states. Why does a SQL++ query missing the order immediately **not** prove rollback?

**Suggested answer:** commit outcomes can remain unknown to the client while secondary indexes lag; inspect KV/receipt/transaction state with bounded reconciliation retries. Never generate new IDs or re-run payments while unresolved.

### Exercise 9 — Deduplicating Across 48 Hours

Clients may retry for up to 48 hours, yet receipt TTL is only 30 minutes. What scenario creates duplicates? How would you configure `dedupeUntil`, receipt TTL, tombstone retention, and resource keys to satisfy the contract?

**Hint:** the dedupe window must at least match the retry SLA plus reasonable skew; define clear post-TTL semantics. Stable IDs/command mappings can extend protection beyond receipt retention where domain rules fit.

### Exercise 10 — Real Concurrency Testing

A mock unit test counts `orders.insert` being called once. Does that prove a two-pod deployment will not create duplicates? Design an integration test with two concurrent HTTP requests, a real Couchbase instance, unique receipt keys, order/outbox counts, and conflict/pending branches.

**Answer:** mock unit tests do not model database-level atomic inserts across two processes. You need concurrency integration tests and fault injection at commit/response boundaries asserting stored database effect counts.

### Exercise 11 — Analyzing the PUT Option

An API lets clients pick `orderId` and send:

```http
PUT /api/orders/ord-client-42
If-None-Match: *
```

Distinguish how `If-None-Match: *` prevents overwriting existing resources from how to replay **the same response**. If creation succeeded initially and the client retries, the precondition no longer holds. What else is needed to tell a legitimate retry apart from another client colliding on the same ID?

**Hint:** verify tenant/actor, fingerprint, and receipt/result or authorized GET; never drop `If-None-Match` to upsert blindly.

### Exercise 12 — Reactive Design

Write `Mono<CreateResult>` using the reactive SDK with fixed IDs, `Mono.defer`, and `onErrorResume(DocumentExistsException.class,...)`. Explain why `JsonObject` must be snapshotted and why unconditional `.retry()` is dangerous. Write `StepVerifier` tests for duplicate keys with matching vs. differing fingerprints.

## 20. Conclusion

**Idempotency is a property of the effects a system guarantees when an intent is re-sent, not just an HTTP method name.** With Spring Data Couchbase, start with small, rigorous choices:

- **Create:** keep IDs/command keys stable, use insert-only, verify fingerprints, and replay results; add receipts/transactions/outbox when one request produces multiple effects.
- **Update:** separate absolute sets from increments/deltas, guard concurrent writes with CAS/`@Version`, and use command IDs to prevent applying non-idempotent effects twice.
- **Delete:** define repeated-DELETE behavior, account for tombstones/TTL/ABA, and never issue duplicate refunds or events.
- **Network failures:** timeouts and commit ambiguity do not mean mutations failed. Reconcile using stable keys rather than re-running workflows with fresh IDs.
- **Operations:** use KV insert/get for deduplication, reserve indexes/SQL++ for search and monitoring, cap retries, monitor pending/unknown states, and test with truly concurrent requests.

When crossing external systems like payment gateways or message brokers, Couchbase transactions **do not automatically guarantee system-wide exactly-once execution**. Pair outbox/sagas with provider idempotency keys, treat duplicate delivery as normal, and enforce **exactly-once business effects within your published scope**.

## 21. Reference Documentation

- [RFC 9110 — Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#name-idempotent-methods): semantics of HTTP `PUT`, `DELETE`, and retries.
- [RFC 9110 — Conditional Requests, If-Match](https://www.rfc-editor.org/rfc/rfc9110.html#name-if-match): ETags and conditional writes.
- [RFC 6585 — 428 Precondition Required](https://www.rfc-editor.org/rfc/rfc6585.html#section-3): when APIs require preconditions.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `insert`, `upsert`, `replace`, `remove`, CAS, and expiry.
- [Couchbase Java SDK — Sub-document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): single-document atomic mutations and application limits.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): `transactions().run`, transaction callbacks, retries, and commit ambiguity.
- [Couchbase Java SDK — Transaction Concepts](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html): atomicity, staged mutations, and visibility.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Id`, `@Version`, and optimistic locking.
- [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): entity insert/update/replace and fluent APIs.
- [Spring Data Couchbase — Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html): transaction managers and repository/template participation.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): scan consistency, named parameters, and the Query Service.
- [Couchbase Server — Indexing Overview](https://docs.couchbase.com/server/current/indexes/indexing-overview.html): secondary indexes and `EXPLAIN`.
