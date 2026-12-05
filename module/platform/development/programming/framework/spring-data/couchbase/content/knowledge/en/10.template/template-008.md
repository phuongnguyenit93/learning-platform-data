# Applying CAS, Expiration Time, and Durability Requirements

## Learning Objectives

By the end of this lesson, you will be able to:

1. Explain **CAS (Compare-And-Swap)**, **TTL/expiry**, and **durability** as three distinct policies of key-value operations in Couchbase.
2. Use `@Version` and `CouchbaseOperations.save(…)` to protect read–modify–write operations against concurrent conflicts; recognize and handle `OptimisticLockingFailureException`.
3. Set expiration on an entity using `@Document(expiry = …)` or on a fluent operation using `withExpiry(Duration)`, while evaluating the impact of re-writing a document on existing expiry.
4. Choose an appropriate `DurabilityLevel` and use `withDurability(…)` on write branches to balance durability requirements, cluster resources, and response time.
5. Combine CAS, TTL, and durability in the same scenario, distinguishing ambiguous timeouts from CAS conflicts or expired documents.
6. Recognize when to use the Couchbase Java SDK, transactions, the reactive API, or separate index and query consistency designs.

**Module context:** `SPRING_DATA_COUCHBASE` builds the Couchbase access layer with Spring Data via document mapping, repositories, `CouchbaseTemplate`, and SQL++. The **Template** chapter targets concrete CRUD operations within bucket/scope/collection; this lesson focuses on three policies that strongly impact **data correctness, data lifecycle, and fault tolerance** of a document. No additional notes outside the module scope.

## 1. Three Independent Questions Before Every Write Operation

Consider three questions in a sales system:

- **CAS:** "Is this order still the exact version the user read before editing?"
- **TTL:** "How much longer is this temporary payment verification token allowed to live?"
- **Durability:** "Before reporting a write as successful, at what level must the cluster acknowledge the mutation?"

| Mechanism | What It Controls | Typical Use Case | What It Does Not Automatically Guarantee |
| --- | --- | --- | --- |
| **CAS / optimistic locking** | Version condition of **one document** | Two workers concurrently changing an order's status | Retention duration, replication, or multi-document transactions |
| **TTL / expiry** | When a document expires according to metadata | Sessions, tokens, caches, temporary locks | Lost-update prevention, permanent storage, or physical deletion at the exact second |
| **Durability** | Replication/persistence acknowledgment level for one mutation | Critical orders, transaction trails | CAS, business uniqueness, or updated query indexes |
| **Transaction** | Coordinates changes across multiple documents within a transactional boundary | Updating an order and inventory together | Automatically choosing appropriate TTL or durability for every business case |
| **SQL++ scan consistency** | Synchronization level of secondary indexes during queries | Writing KV then immediately filtering by `state` | CAS conditions, transactions, or durability |

An `insertById` or `upsertById` call can include TTL and durability. A `findById → save` flow can use CAS. However, adding TTL or durability **does not turn an `upsert` overwrite into a version-conditioned write**.

```mermaid
flowchart LR
    A["Read document + CAS A"] --> B["Apply business rules"]
    B --> C["Write with CAS A condition"]
    C --> D{"CAS still A?"}
    D -- "Yes" --> E["Mutation accepted"]
    D -- "No" --> F["Conflict: re-read or return 409"]
    E --> G["Apply expiry if configured"]
    E --> H["Wait for durability if requested"]
```

Conceptual diagram: CAS is the condition determining whether the mutation is accepted; expiry is lifecycle metadata; durability determines the success acknowledgment level. These mechanisms are processed by Couchbase within the respective operation, not necessarily as sequential execution steps following the diagram arrows.

## 2. Preparing Entities and Document Storage Locations

The example uses bucket `appdata`, scope `commerce`, and two collections `orders` and `checkout_tokens`:

```text
appdata
└── commerce
    ├── orders
    │   └── order::1001            (retained, needs CAS + durability)
    └── checkout_tokens
        └── checkout::1001         (temporary, needs TTL)
```

The bucket is chosen via Spring Boot configuration, for example:

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: app_user
    password: CHANGE_VIA_ENVIRONMENT
  data:
    couchbase:
      bucket-name: appdata
```

In a real application, the password must come from an environment variable or secret manager; the snippet above is a placeholder illustrating property placement, **not** to be used as an actual password. The scope and collections must exist, and the connecting account must have appropriate RBAC permissions.

### 2.1. Entity with CAS

```java
package com.example.commerce;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Field
    private String customerId;

    @Field
    private String status;

    @Field
    private long totalVnd;

    @Version
    private long version;

    public OrderDocument() {}

    public OrderDocument(String id, String customerId,
                         String status, long totalVnd) {
        this.id = id;
        this.customerId = customerId;
        this.status = status;
        this.totalVnd = totalVnd;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getCustomerId() { return customerId; }
    public void setCustomerId(String value) { customerId = value; }

    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }

    public long getTotalVnd() { return totalVnd; }
    public void setTotalVnd(long value) { totalVnd = value; }

    public long getVersion() { return version; }
    // Do not create a version setter for business code.
}
```

`@Id` identifies the document key and `@Field` defines JSON properties. `@Version` maps Couchbase's **CAS**, typically populated when reading the entity via Spring Data; this value is **not an auto-incrementing version field** managed by the application. The example uses `long` per Spring Data documentation; other supported types can be used if compatible with your dependency version.

Never let a controller set `version` from a request number and save it as a business value. When verifying version conditions from HTTP clients, use an explicit ETag/If-Match contract or validation mechanism rather than trusting arbitrary user-supplied CAS values.

### 2.2. Entity with Expiration

```java
package com.example.commerce;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document(expiry = 900)  // 900 seconds = 15 minutes
@Scope("commerce")
@Collection("checkout_tokens")
public class CheckoutToken {

    @Id
    private String id;

    @Field
    private String orderId;

    @Field
    private String state;

    public CheckoutToken() {}

    public CheckoutToken(String id, String orderId, String state) {
        this.id = id;
        this.orderId = orderId;
        this.state = state;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getOrderId() { return orderId; }
    public void setOrderId(String value) { orderId = value; }

    public String getState() { return state; }
    public void setState(String value) { state = value; }
}
```

`@Document(expiry = 900)` describes the default expiration policy for mutations executed by Spring Data on this entity. Do not confuse the annotation with an `expiresAt` field inside the JSON. By default, `expiry` is in seconds; configuration can change the unit or use `expiryExpression` if supported by your library version.

**Why two different entities?** Orders must be retained according to business rules, whereas confirmation tokens should automatically expire. Applying TTL to all orders just because tokens have an expiration is a data lifecycle design error.

## 3. How Does CAS Work?

### 3.1. From Read to Conditional Write

Every Couchbase document has a CAS, a metadata value that changes after a mutation. When a client reads a document, it receives the content and current CAS. When sending a CAS-conditioned mutation, Couchbase accepts it only if the supplied CAS still matches the current CAS.

```text
Document: order::1001, status=NEW, CAS=A

Worker A reads → status=NEW, CAS=A
Worker B reads → status=NEW, CAS=A

Worker A writes status=PAID with CAS=A → SUCCEEDS, CAS=B
Worker B writes status=CANCELLED with CAS=A → CAS MISMATCH

Worker B must re-read status=PAID and re-apply state transition rules.
```

This solves **lost updates**: a worker relying on a stale read will not silently overwrite a subsequent mutation, provided the write command actually enforces the CAS condition.

- CAS is an **opaque** token: do not interpret it as a timestamp or sequential version number.
- CAS protects **one document** written conditionally; it does not lock the entire collection.
- CAS can change when metadata such as expiry changes, even if the JSON payload did not change.
- Comparing CAS beforehand in the application with `if` and then calling `upsert` is insufficient: a race exists between check and write. The condition must be checked by the server on the mutation itself.

### 3.2. Optimistic Locking with @Version and save

Spring Data Couchbase automatically copies the document's CAS into the `@Version` field when reading via Template or repository. When saving the entity back, optimistic locking can reject a stale CAS with `OptimisticLockingFailureException`.

```java
package com.example.commerce;

import java.util.NoSuchElementException;

import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Service;

@Service
public class OrderStateService {

    private final CouchbaseOperations operations;

    public OrderStateService(CouchbaseOperations operations) {
        this.operations = operations;
    }

    public OrderDocument markPaid(String id) {
        OrderDocument current = operations
                .findById(OrderDocument.class)
                .one(id);

        if (current == null) {
            throw new NoSuchElementException("Order not found: " + id);
        }

        if (!"NEW".equals(current.getStatus())) {
            throw new IllegalStateException(
                    "Only orders in NEW status can be paid");
        }

        current.setStatus("PAID");
        return operations.save(current);
    }
}
```

The flow above requires an existing document: read → check status → edit → write. Because the entity has `@Version` mapped from CAS on read, `save` uses Spring Data's optimistic locking mechanism for the subsequent write.

When concurrent updates occur, the exception is **the intended outcome of the safeguard**, not necessarily a Couchbase failure requiring an alert. How the application handles it depends on business rules:

- Return `409 Conflict` if the client must reload the order and decide.
- Re-read the state and re-run the **entire business rule** with bounded retries if the operation permits it.
- If another task has already paid the order, do not blindly write "PAID" again or trigger a second payment from stale data: payment business logic still needs idempotency.

### 3.3. A Safe Retry Must Recompute State

Illustrative bounded-retry example; assumes only updating the status field and triggering no side effects like calling a payment gateway inside the loop:

```java
public OrderDocument markPaidWithRetry(String id) {
    for (int attempt = 1; attempt <= 3; attempt++) {
        OrderDocument current = operations
                .findById(OrderDocument.class).one(id);

        if (current == null) {
            throw new NoSuchElementException("Order not found: " + id);
        }

        if ("PAID".equals(current.getStatus())) {
            return current; // Idempotent handling for this status.
        }
        if (!"NEW".equals(current.getStatus())) {
            throw new IllegalStateException(
                    "Cannot transition to PAID from " + current.getStatus());
        }

        current.setStatus("PAID");
        try {
            return operations.save(current);
        } catch (OptimisticLockingFailureException conflict) {
            if (attempt == 3) {
                throw conflict;
            }
            // Next iteration will read the fresh CAS and status.
        }
    }
    throw new IllegalStateException("Unreachable branch");
}
```

In production, add backoff/jitter if conflicts occur frequently, monitor retry counts, and ensure side-effect operations (payments, sending emails) are coordinated via corresponding idempotency/transactional mechanisms. Never retry indefinitely with the same entity holding a stale CAS.

### 3.4. Differences Among insert, upsert, replace, and save

| Write Method | Existence Condition | Version Condition |
| --- | --- | --- |
| `insertById(T.class).one(entity)` | Creates only if ID does not exist yet | ID non-existence is checked by the server |
| `upsertById(T.class).one(entity)` | Creates new or replaces | Must not be assumed to check old CAS automatically |
| `replaceById(T.class).one(entity)` | ID must exist to replace | Can be combined with CAS depending on API/mapping; existence alone is insufficient |
| `save(entity)` with read `@Version` | Spring Data chooses write path based on state/version | Has optimistic locking mechanism documented in Spring Data reference |

For complex CAS checks or combining `preserveExpiry`, you can use `ReplaceOptions.cas(…)` from the Couchbase Java SDK; see section 7. When choosing an operation, distinguish **must only create**, **must exist**, and **must preserve the exact version**.

## 4. TTL/Expiry: Document Lifecycle

TTL determines when a document is considered expired by Couchbase. It fits temporary sessions, tokens, caches, abandoned carts, or test data. Upon expiration, the document can no longer be read as a valid document; physical deletion and resource reclamation may happen asynchronously on the server.

### 4.1. Setting Expiration Per Insert

```java
import java.time.Duration;

CheckoutToken token = new CheckoutToken(
        "checkout::1001", "order::1001", "PENDING");

CheckoutToken created = operations
        .insertById(CheckoutToken.class)
        .withExpiry(Duration.ofMinutes(15))
        .one(token);
```

`withExpiry(Duration)` is an option on fluent operations that support expiry. Even when the entity already has `@Document(expiry = 900)`, explicitly specifying 15 minutes on the operation emphasizes caller intent; you do not need to repeat it on every call if the default policy suffices.

**Note:** Expiration is managed by Couchbase via metadata, not via `createdAt + duration` in JSON unless you implement custom logic. If you want to display an accurate expiration time to users, store or derive an appropriate business timestamp per the application contract and account for clock skew.

### 4.2. Annotation Expiry and Dynamic Configuration

Common approaches:

```java
// Fixed value in seconds.
@Document(expiry = 900)
class TemporarySession { /* mapping fields */ }

// Seconds can be resolved from a Spring property source.
@Document(expiryExpression = "${session.ttl.seconds}")
class ConfigurableSession { /* mapping fields */ }
```

In a real application, these two classes only illustrate annotation usage; add `@Id`, scope, collection, and mapped fields to make complete entities. `expiryExpression` resolves values from Spring property sources as supported by Spring Data, **not arbitrary SpEL expressions**. Never specify both `expiry` and `expiryExpression` on the same entity.

### 4.3. Hierarchical Expiration Rules

Actual expiry is also influenced by bucket and collection settings:

| Level | Setting | Meaning |
| --- | --- | --- |
| Document | Expiry on mutation or from annotation | Policy applied to a single document |
| Collection | `maxExpiry` | Constraint/default policy for documents in the collection |
| Bucket | `maxExpiry` | Bucket-level policy if inherited by the collection |
| Operation | `withExpiry(Duration)` or SDK expiry option | Sets expiration on the write command if supported |

Details regarding `maxExpiry=0`, `maxExpiry=-1`, inheritance behavior, and precedence order depend on your Couchbase Server/SDK version. Specifically, do not assume `0` at every level always means "forever"; inspect the actual bucket/collection configuration.

### 4.4. Re-Writing a Document Can Change Its TTL

Common pitfall: **a new mutation can modify or clear the previous expiry**, depending on the API and options. If a token is created with a 15-minute expiry and the user refreshes it after 10 minutes, choose one of two policies:

1. **Fixed lifetime from creation:** still expires at the original deadline, not extended by a refresh.
2. **Sliding expiration:** each valid user activity extends the lifetime by another 15 minutes.

These two policies differ in security and user experience. Never rely on the implicit default behavior of an `upsert` or `replace` call to decide silently.

In the Couchbase Java SDK, `preserveExpiry(true)` can be used when a mutation must **keep the existing expiration timestamp**. To extend it, explicitly set a new expiry, for example via `touch` or a mutation with the corresponding expiry option.

### 4.5. Expiry Does Not Replace Business State

Automatic document expiration works well for caches/sessions, whereas paid orders usually need a dedicated retention policy. If deletion is required only after `status=PROCESSED`, valid tenant, and 30 days elapsed, simple TTL may be unable to express every condition; a controlled cleanup job or state-machine model is needed instead.

Expiry can cause an entity just read to disappear before the next write. A subsequent `replace` fails because the ID no longer exists. **Do not automatically fall back to `upsert`** to work around it, as that can accidentally resurrect data intentionally expired by policy.

## 5. Durability: Acknowledgment Level Before Considering a Write Successful

Normally, a KV write goes to the active Data Service node; the cluster continues replication/persistence per Couchbase mechanics. If stronger durability is required, the client waits for Couchbase to confirm the mutation reached a certain durability level before reporting success.

### 5.1. DurabilityLevel Tiers

| Level | Primary Acknowledgment Condition | Trade-off |
| --- | --- | --- |
| `NONE` | No extra durable write requirement beyond standard write acknowledgment | Lower latency; does not wait for enhanced replication/persistence |
| `MAJORITY` | Mutation is held in memory by a **majority of relevant replicas**, per cluster majority rules | Waits for cluster acknowledgment, typically slower than `NONE` |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Reaches in-memory majority **and** persisted to disk on the active vBucket | Adds disk I/O cost on the active node |
| `PERSIST_TO_MAJORITY` | Persisted to disk across a majority of relevant replicas | Usually highest latency cost and requires suitable topology/disks |

Do not assume `MAJORITY` always means "2 nodes": majority depends on the bucket's replica count and topology. For ephemeral buckets, disk-persistence levels are unsuitable. Both the cluster and Couchbase Server must support the requested durable write type.

### 5.2. Fluent Option on a Write Operation

```java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

OrderDocument order = new OrderDocument(
        "order::1001", "customer::42", "NEW", 350_000L);

OrderDocument written = operations
        .insertById(OrderDocument.class)
        .withDurability(DurabilityLevel.MAJORITY)
        .one(order);
```

Using `insertById` avoids silently overwriting an order with the same ID. `withDurability` adds a replication acknowledgment requirement before the operation is considered successful; it does not alter `insert`'s duplicate-key rule.

Spring Data can also read default durability from `@Document(durabilityLevel = DurabilityLevel.MAJORITY)` or an equivalent annotation. Per-operation overrides are helpful when specific mutations require higher guarantees than the baseline; before deploying, verify server/bucket durability settings and the behavior of your library version.

### 5.3. Durability Is Not "Faster Writes" or "A Transaction"

Enabling `PERSIST_TO_MAJORITY` can increase latency and timeouts on a heavily loaded cluster. Moreover, durability alone does not solve:

- **Lost updates** when two workers call `upsert` without CAS.
- **Queries not yet seeing a newly written document**, because secondary indexes update asynchronously.
- **Atomicity of two mutations across two documents**.
- **Preventing duplicate business processing** when a client retries after a timeout.

Therefore, never use a high durability level as a substitute for CAS, transactions, or idempotency.

## 6. Combining Expiry and Durability on the Same Fluent Operation

A temporary verification token might need both a 15-minute TTL and Couchbase majority write confirmation before returning. The fluent API lets you pass multiple options in one call.

```java
import java.time.Duration;
import com.couchbase.client.core.msg.kv.DurabilityLevel;

CheckoutToken token = new CheckoutToken(
        "checkout::1002", "order::1002", "PENDING");

CheckoutToken stored = operations
        .insertById(CheckoutToken.class)
        .withExpiry(Duration.ofMinutes(15))
        .withDurability(DurabilityLevel.MAJORITY)
        .inScope("commerce")
        .inCollection("checkout_tokens")
        .one(token);
```

**Watch the builder order.** In modern Spring Data Couchbase fluent interfaces, `withExpiry` returns a builder that still supports `withDurability`; `withDurability` returns a builder supporting `inScope`; then `inCollection` leads to the terminal. Thus the order in the example matters to the Java type system: not every method is callable after every other method. When `@Scope`/`@Collection` are already configured on the entity, the final two override calls can be omitted.

Trade-offs of the call above:

- If ID `checkout::1002` already exists, `insert` reports a conflict regardless of TTL or durability settings.
- If the cluster cannot satisfy majority within the timeout, a durability error or timeout can occur.
- If the write succeeded but the response was lost, a retry can hit a duplicate ID; reconcile using an idempotency key.
- A 15-minute TTL does not mean the token is valid to use regardless of business state: the service must still validate the token, order status, and usage timestamp.

### 6.1. Need TTL, CAS, and Durability Together?

A harder scenario: a session has a fixed expiry from creation; later a worker updates its state and needs to preserve expiry, verify CAS, and require majority. Option combinations may go beyond the fluent builder's simple contract. In that case, use the SDK for that specialized operation or check `withOptions(…)` on the corresponding Template branch.

Do not split it into "read CAS → upsert without CAS → touch expiry" assuming it equals a single mutation protecting all conditions. Splitting introduces race windows, changes network round-trips, and can drop expiry during the write.

## 7. SDK Operation with CAS + preserveExpiry + Durability

The Couchbase Java SDK provides `GetResult.cas()` and `ReplaceOptions` to tune a single mutation with multiple conditions. Here is an example for an existing session or token document when you need to:

- Read the latest state and CAS.
- Validate business state.
- Replace the JSON conditioned on the current CAS.
- Preserve the **existing expiration timestamp**.
- Wait for majority durability.

```java
package com.example.commerce;

import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public class CheckoutTokenUpdater {

    private final Collection tokenCollection;

    public CheckoutTokenUpdater(Cluster cluster) {
        this.tokenCollection = cluster.bucket("appdata")
                .scope("commerce")
                .collection("checkout_tokens");
    }

    public void markUsed(String id) {
        GetResult loaded = tokenCollection.get(id);
        JsonObject body = loaded.contentAsObject();

        if (!"PENDING".equals(body.getString("state"))) {
            throw new IllegalStateException(
                    "Token is no longer in PENDING state");
        }

        body.put("state", "USED");

        tokenCollection.replace(
                id,
                body,
                replaceOptions()
                        .cas(loaded.cas())
                        .preserveExpiry(true)
                        .durability(DurabilityLevel.MAJORITY));
    }
}
```

**Meaning of each option:**

- `cas(loaded.cas())`: if another worker updated the document, the mutation fails with a CAS mismatch.
- `preserveExpiry(true)`: replaces content while preserving the existing expiry (does not silently extend or clear the token's lifetime).
- `durability(MAJORITY)`: confirms the mutation at cluster majority before completing.
- `replace(…)`: requires the ID to exist; if the token already expired, no new document is created.

Using the SDK directly means this code operates on `JsonObject` and **does not automatically run Spring Data converters, entity mappings, or Template callbacks**. Never mix SDK and Template logic without clearly defining who manages `@Version` and expiry metadata.

### 7.1. What If a Mutation Fails?

| Situation | Possible Symptoms | Right Action |
| --- | --- | --- |
| CAS no longer matches | `CasMismatchException` in SDK or optimistic locking failure in Spring Data | Re-read, check state, and decide on bounded retry |
| Document expired or deleted | `DocumentNotFoundException`/corresponding not-found error | Treat token as invalid; do not resurrect via upsert |
| Durability not reached in time | Durability error or timeout, potentially ambiguous result | Reconcile state before retrying; inspect topology |
| Account lacks collection permissions | Access permission error | Fix RBAC in environment or app permissions; do not retry forever |
| JSON/mapping error | Decoding error or schema mismatch | Check payload/schema and migration policy |

Exact exception names at the Spring Data layer may differ after error translation from the SDK. Distinguish normal business errors from infrastructure failures, and log enough context to investigate without leaking token contents.

## 8. TTL, CAS, and Durability in Real-World Scenarios

### 8.1. Creating a New Order

**Requirement:** Unique ID, does not auto-expire, requires majority write acknowledgment.

Implementation approach:

```java
OrderDocument created = operations
        .insertById(OrderDocument.class)
        .withDurability(DurabilityLevel.MAJORITY)
        .one(new OrderDocument(
                "order::1003", "customer::43", "NEW", 890_000L));
```

Do not attach a TTL to `OrderDocument` if order retention rules require long-term storage. After creation, `@Version` enables subsequent updates to detect CAS conflicts.

### 8.2. Updating an Order with Two Write Sources

**Requirement:** Staff must not overwrite a payment result just updated by another worker.

Implementation approach: `findById → check state → save(entity with @Version)`. On CAS conflict, re-read. Do not replace `save` with `upsertById` without a version-control strategy.

### 8.3. Temporary Payment Token

**Requirement:** Expires after 15 minutes; when redeemed, preserve expiry and prevent two workers from simultaneously confirming the token.

Implementation approach: create the token with `insertById + withExpiry`; on update use SDK `replace` with `cas` and `preserveExpiry(true)`; consider majority if policy demands it. Although CAS prevents two updates succeeding from the same stale read, **payments external to Couchbase still require idempotency** to avoid calling the payment gateway twice.

### 8.4. Session Extended on User Activity

**Requirement:** After each valid interaction, extend lifetime by another 15 minutes.

Implementation approach: use an explicit sliding expiry policy via a mutation with a new expiry, `touch`, or `getAndTouch` when appropriate. If state and CAS also need checking simultaneously, choose an API with clear concurrency conditions; do not use `touch` as a substitute for session authentication.

### 8.5. Data Snapshots from a Source System

**Requirement:** Can create or replace the whole document, provided the source system is authoritative.

Implementation approach: `upsertById` can fit, though if another source also updates the same document, design conflict resolution or CAS. Durability only changes acknowledgment strength; it does not decide which source is allowed to overwrite.

## 9. TTL Is Not Scan Consistency and CAS Is Not a Transaction

A SQL++ filter such as `WHERE state = "USED"` can go through the Query Service and secondary indexes, whereas `findById` accesses KV by ID. After a KV mutation succeeds, SQL++ queries may not see the document yet due to asynchronous index updates. When fresher visibility is needed, use scan consistency such as `REQUEST_PLUS` where supported by the query API.

However:

- `REQUEST_PLUS` does not stop another worker from modifying the document after the query finishes.
- CAS does not enforce collection-wide uniqueness or multi-document updates.
- Durability does not make SQL++ queries immediately synchronous.
- TTL does not undo side effects already sent to payment services or queues.
- Two separate Template calls do not implicitly gain atomicity like a multi-document transaction.

When a workflow like "pay order and decrement inventory" must preserve cross-document invariants, consider Couchbase Transactions with appropriate retry and commit-outcome handling; CAS can still help on individual operations, but does not replace that transaction.

## 10. Reactive API and Similar Decisions

`ReactiveCouchbaseOperations` exposes corresponding fluent operations whose terminals emit Reactor publishers:

```java
import java.time.Duration;
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import org.springframework.data.couchbase.core.ReactiveCouchbaseOperations;
import reactor.core.publisher.Mono;

public class ReactiveCheckoutTokenWriter {

    private final ReactiveCouchbaseOperations operations;

    public ReactiveCheckoutTokenWriter(
            ReactiveCouchbaseOperations operations) {
        this.operations = operations;
    }

    public Mono<CheckoutToken> create(CheckoutToken token) {
        return operations.insertById(CheckoutToken.class)
                .withExpiry(Duration.ofMinutes(15))
                .withDurability(DurabilityLevel.MAJORITY)
                .one(token);
    }
}
```

`Mono<CheckoutToken>` is not a `CheckoutToken` directly. The operation executes when the publisher is subscribed; if a write publisher is subscribed repeatedly without control, the insert command can run multiple times with the same ID. Never call `block()` on a WebFlux event loop to obtain a synchronous value.

When using `Mono.timeout(…)`, it only bounds pipeline wait time; do not assume the mutation on Couchbase Server is rolled back. Reactive retries also require bounds, idempotency, and distinguishing CAS conflicts, expired documents, and ambiguous timeouts just like the imperative API.

## 11. Timeouts and Ambiguous Outcome States

For durable writes, operations may need to wait for replication or persistence. The client can time out while the server has already accepted or completed the mutation. A common sequence of events:

```text
Client -> INSERT token::01 with MAJORITY -> Data Service
                                            |
                                            | mutation accepted
                                            | confirming durable write
Client <- timeout (no final confirmation)

Client retries INSERT token::01 -> may hit ID already exists
```

At this point, you cannot immediately conclude "the first attempt failed" from the timeout alone; nor can you conclude business success solely from the duplicate ID on retry. Re-read state, check the idempotency key or business source of truth, and then decide on retrying. Distinguish ambiguous vs. unambiguous timeouts via exception types provided by the SDK/Template.

For CAS conflicts, retrying with **the exact same stale CAS** is usually pointless; re-read and re-apply business logic. For expired tokens, recreating them via upsert can violate security policies, so report invalid rather than silently resurrecting them.

Stronger durability generally needs timeouts suited to workload and topology. Do not raise timeouts indefinitely to mask a cluster with missing replicas, slow disks, or overload.

## 12. Decision Table and Common Mistakes

| Need or Error | Mechanism/API to Check | What to Verify |
| --- | --- | --- |
| Two workers edit the same order | `@Version` + `save` or SDK CAS | Fails on stale CAS; retry must re-read |
| Create new but duplicate ID | `insertById` | Blocks overwrite directly at server |
| Must replace existing document and preserve expiry | `replace` with `preserveExpiry` | May require SDK/appropriate `withOptions` |
| Session disappears unexpectedly | `@Document(expiry)`, `withExpiry`, bucket/collection `maxExpiry` | Actual expiry rules, whether any mutation refreshes it |
| Token must not revive after TTL | `replace`/CAS instead of arbitrary `upsert` | If not found, report invalid token |
| Write needs protection against node failure | `withDurability` | Replica count, cluster config, disk tier, latency |
| Query misses newly written change | SQL++ index/scan consistency | Try KV by ID or `REQUEST_PLUS` |
| Two documents must commit or roll back together | Couchbase Transactions | Do not rely on two independent KV calls |
| Write times out after sending request | Idempotency, audit, reconciliation | Do not assume server rolled back |
| Repeated updates have wrong TTL | `preserveExpiry` or explicit new expiry | Choose fixed-expiry vs. sliding-expiry |
| Using CAS as an incrementing version number | Fix domain model | CAS is opaque metadata token |
| High durability pushes p99 up | Monitor replication/disk/timeouts | Choose compatible SLA and acknowledgment level |

**Operational observability:** track metrics by mutation type (insert, upsert, replace), p50/p95/p99 latencies, CAS errors, document-not-found errors, ambiguous timeout counts, durability levels, TTL-enabled mutation counts, and retry rates. Traces should safely attach document ID, scope/collection, and operation type; avoid logging tokens, payment payloads, or sensitive information.

## 13. Verified Hands-On Lab

Prepare Couchbase Server with bucket `appdata`, scope `commerce`, and collections `orders` and `checkout_tokens`. Use test data only.

1. **Entities:** Create `OrderDocument` with `@Version` and `CheckoutToken` with `@Document(expiry = 900)`. Verify Spring Data maps to the right collections.
2. **Basic CAS:** Insert `order::lab-01`, read from two threads concurrently; each thread modifies status and calls `save`. Observe that only one mutation using the old CAS can succeed.
3. **Retry:** Design `markPaidWithRetry` to re-read the entity after conflict. Prove the retry does not overwrite a status that has already transitioned to an invalid state.
4. **TTL:** Insert `checkout::lab-01` with `withExpiry(Duration.ofSeconds(30))` and observe after expiration. Never use production documents to test short expiries.
5. **Preserve expiry:** Using the SDK, read the token, update the `state` field with `ReplaceOptions.cas(…).preserveExpiry(true)`, and verify the expiration deadline was not extended.
6. **Sliding expiry:** Try `touch`/`getAndTouch` on a test token and record the new expiration time; compare with fixed expiry.
7. **Durability:** Compare latencies of `NONE` and `MAJORITY` when the cluster has sufficient replicas; if using a disk-backed bucket, also observe `MAJORITY_AND_PERSIST_TO_ACTIVE` as environment permits.
8. **Combination:** Insert a token using `withExpiry(…).withDurability(…).one(token)`; check fluent ordering via IDE/Javadoc and read back the document.
9. **Timeouts:** Simulate delay or network failure in a test environment; distinguish timeout from CAS mismatch and document not found. Propose a result reconciliation method.
10. **Architecture:** Describe why the mechanisms above do not replace Couchbase Transactions when concurrently updating an order and inventory.

### Self-Check Questions

- What is CAS, where does it come from, and why should you not manually assign a version number?
- Can an `upsertById` call overwrite another worker's change even with `MAJORITY` enabled? Why?
- Is TTL stored in JSON or metadata? Why can a document expire after being read but before `replace`?
- How does fixed expiry differ from sliding expiry?
- What problem does `preserveExpiry(true)` solve when replacing a document?
- On what acknowledgment conditions do `MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, and `PERSIST_TO_MAJORITY` differ?
- Why might a durable write timeout require reconciliation instead of blind retries?
- Can CAS, durability, and `REQUEST_PLUS` replace a transaction updating two documents?
- When using `ReactiveCouchbaseOperations`, why must you control how many times a write publisher is subscribed?

## Official References

- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Spring Data Couchbase — Modeling entities, expiry, and optimistic locking](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html).
- [Spring Data Couchbase Javadoc — ExecutableInsertByIdOperation](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/ExecutableInsertByIdOperation.html).
- [Spring Data Couchbase Javadoc — ExecutableReplaceByIdOperation](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/ExecutableReplaceByIdOperation.html).
- [Spring Data Couchbase Javadoc — WithExpiry and WithDurability](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/support/package-summary.html).
- [Couchbase Java SDK — KV operations, CAS, TTL, durability](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html).
- [Couchbase Java SDK — Durability and expiry](https://docs.couchbase.com/java-sdk/current/concept-docs/data-durability-acid-transactions.html).
- [Couchbase Server — Durability](https://docs.couchbase.com/server/current/learn/data/durability.html).

> **Version boundary:** Examples express common APIs of modern Spring Data Couchbase/Couchbase Java SDK. Before integrating, cross-check the Javadoc of your locked dependency version, cluster `maxExpiry` and durability settings, and run integration tests for CAS/expiry/timeout conditions in a representative environment. This lesson was completed at the Markdown authoring step (STEP 4); deep academic QA takes place in STEP 6.
