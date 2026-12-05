# Idempotency Keys and Handling Duplicate Creation Requests in Spring Data Couchbase

## 1. The Problem: A Single Request May Be Executed Multiple Times

A Spring Boot application receives a create-order request:

```http
POST /api/orders
Idempotency-Key: 9c2e8f27-1d59-495b-b8b5-3f38a679fc19
Content-Type: application/json

{"customerId":"c-17","sku":"JAVA-101","quantity":1}
```

The server writes the order to Couchbase, but the network connection drops before the client receives the response. Not knowing whether the order was created, the client resends **the exact same request**. If the server generates a new UUID and creates the order again, the system may store two orders, send two notifications, or even charge payment twice.

```text
Attempt 1: POST -> order::acme::uuid-A -> written successfully -> response lost
Attempt 2: POST -> order::acme::uuid-B -> written again -> business duplicate
```

This is the **idempotency** problem: re-executing the same creation request must yield **one corresponding business outcome** rather than duplicating effects.

In Spring Data Couchbase, distinguish three items:

1. **Document ID**: the key of a business document, such as `order::acme::<orderUuid>`, mapped via `@Id`.
2. **Idempotency key**: a token representing **one specific intent/request** that the client or orchestration system must keep unchanged across retries.
3. **Deduplication record lookup key**: a document ID constructed by the server from tenant, operation, and idempotency key to store request processing state.

An idempotency key is not by default the Order's document ID. The two values may relate to one another, but they serve **two distinct purposes**: one identifies the request, while the other identifies the entity.

> **Goal:** design duplicate-creation handling with Couchbase KV and Spring Data, understand the atomicity of `insert-if-absent`, persist request markers, reuse business IDs, handle timeouts/CAS/TTL, and distinguish database deduplication from external side-effect handling.

## 2. What Does Idempotent Mean—and What Does It Not Mean?

For a creation API, the idempotency contract typically states: if the same principal/tenant, same operation type, same idempotency key, and same semantically meaningful payload are sent repeatedly within the validity window, the system treats them as **one logical request**. Subsequent calls receive the existing outcome or an in-progress status without creating extra entities.

Example:

```text
K1 + payload A  -> creates order O1 -> returns O1
K1 + payload A  -> replays result O1
K1 + payload B  -> reports conflict: token already used for different payload
K2 + payload A  -> new logical request; may create O2 if business rules allow
```

**Important boundaries:**

- Idempotency does **not** stop two requests with **different tokens** from creating the same entity under business rules. If SKU, email, or `externalOrderId` must be unique, enforce a separate uniqueness constraint.
- Idempotency does not guarantee "only one physical execution" of every line of code. Under retries and distributed failures, a step may run again; what must be guaranteed is **no unintended duplication of business effects**.
- You cannot promise "exactly once" for payments, emails, Kafka, or external services solely from a single Couchbase document. Side effects need their own idempotency mechanisms or transactional outbox patterns.
- Once a deduplication record expires via TTL or is deleted, the system may no longer remember the old token. The guarantee window therefore depends on **retention duration** and storage architecture.

## 3. Distinguishing the Three Key Layers

Suppose order O1 belongs to tenant `acme` and was created from request token `K1`:

```text
Client token:  K1 = 9c2e8f27-1d59-495b-b8b5-3f38a679fc19

KV idempotency record:
idem::acme::create-order::9c2e8f27-1d59-495b-b8b5-3f38a679fc19

KV business document:
order::acme::a8f0fc49-0c60-4c07-83f4-ab73a64dfed3
```

You can place the two document types in two separate collections:

```mermaid
flowchart TD
    R["POST /orders + Idempotency-Key K1"] --> A["Authenticate tenant and normalize request"]
    A --> K["Build deduplication key idem::acme::create-order::K1"]
    K --> I["Collection idempotency_records"]
    I -->|New| C["Claim storing requestFingerprint + stable orderId"]
    I -->|Exists| V["Compare fingerprint, read PENDING/COMPLETED state"]
    C --> O["Collection orders: order::acme::orderId"]
    O --> D["Update outcome on deduplication record"]
    V --> D
```

This layout is **an architectural choice**, not a Couchbase requirement to use two collections. What is mandatory is that document ID uniqueness is evaluated **per collection**, combined with race handling when multiple requests arrive concurrently.

### 3.1. Scope of an Idempotency Key

Do not use client token `K1` directly as a global key if two tenants could happen to generate the same token. A practical pattern:

```text
idem::<tenant-id>::<operation>::<opaque-client-token>
```

Examples:

```text
idem::acme::create-order::K1
idem::globex::create-order::K1
idem::acme::refund-order::K1
```

In systems where multiple principals act under the same tenant, you may also need `authorizedClientId` or an application scope in the namespace depending on the API contract. Never take tenant/principal from an untrusted header and let a caller read someone else's outcome.

### 3.2. Tokens Must Be Stable Yet Free of Sensitive Data

Clients can generate a random UUID and **reuse that exact UUID on retries**. Do not use email addresses, card numbers, passwords, or entire payloads as idempotency keys. Tokens may appear in logs, internal URLs, or tracing tools.

Idempotency keys must be checked for length limits and character sets. In Couchbase, document IDs have a **250-byte UTF-8** limit; when combining the token with `idem::tenant::operation::`, check the **length of the entire ID**, not just the token.

Hard-to-guess tokens reduce guessing risk, but **do not replace authentication and authorization**. Never return another tenant's order contents merely because a client supplied a matching token.

## 4. Designing the Deduplication Record

An illustrative record for a create-order request:

```json
{
  "schemaVersion": 1,
  "tenantId": "acme",
  "operation": "create-order",
  "state": "PENDING",
  "requestFingerprint": "b43f...sha256...",
  "orderId": "a8f0fc49-0c60-4c07-83f4-ab73a64dfed3",
  "createdAt": "2026-11-25T03:30:00Z",
  "updatedAt": "2026-11-25T03:30:00Z"
}
```

When completed:

```json
{
  "schemaVersion": 1,
  "tenantId": "acme",
  "operation": "create-order",
  "state": "COMPLETED",
  "requestFingerprint": "b43f...sha256...",
  "orderId": "a8f0fc49-0c60-4c07-83f4-ab73a64dfed3",
  "httpStatus": 201,
  "createdAt": "2026-11-25T03:30:00Z",
  "updatedAt": "2026-11-25T03:30:01Z"
}
```

Each field's role:

| Field | Role | Notes |
| --- | --- | --- |
| `state` | Processing state: `PENDING`, `COMPLETED`, or failed per contract | Do not treat transient errors as permanent final outcomes |
| `requestFingerprint` | Compares the current request with the earlier one using the same token | Canonicalization must be deterministic |
| `orderId` | Business ID issued **once** when claiming | Retries reuse this ID |
| `httpStatus` / response | Supports returning a consistent outcome | Do not store unnecessary sensitive data |
| `schemaVersion` | Allows evolving the record format | Do not confuse with Couchbase CAS |
| `createdAt` / `updatedAt` | Observability and handling stuck records | Server-generated timestamps in UTC |

If the API must replay the exact original response, you can store the status and a sanitized response summary. If the response can be reconstructed from `orderId` and the contract does not require a byte-for-byte identical payload, you can read the business document to build the response; **define clearly how the API replays outcomes**.

**Avoid storing raw request bodies** unnecessarily in the record due to PII and size concerns. A fingerprint designed to detect "same token, different payload" is usually a better fit.

## 5. Fingerprints: Preventing Token Reuse Across Different Requests

Suppose the first call sends:

```json
{"customerId":"c-17","sku":"JAVA-101","quantity":1}
```

The next call uses the same idempotency key, but with `quantity = 5`. If the server merely sees the token exists and replays the old order without checking the payload, the client may never realize its second request was ignored. Hence, the server needs a **fingerprint of business meaning**.

### 5.1. Do Not Hash Raw JSON Arbitrarily

The following two JSON payloads can mean the exact same thing:

```json
{"sku":"JAVA-101","quantity":1}
```

```json
{"quantity":1,"sku":"JAVA-101"}
```

Hashing raw JSON bytes directly differs due to field ordering. Whitespace variations, numeric formats like `1`/`1.0`, or omitted default fields can also produce different hashes.

The right approach depends on the API contract:

1. Parse the request into a validated DTO.
2. Normalize values **defined as equivalent by business rules**, without arbitrarily stripping accents or lowercasing.
3. Include every field that affects the outcome: tenant, operation, customer, SKU, quantity, currency, finalized price, or other inputs.
4. Encode into an **unambiguous, versioned** representation.
5. Hash that representation using a suitable algorithm such as SHA-256.

If item order in an order matters, the fingerprint must preserve order; otherwise define a canonical sort before hashing. Never choose normalization logic based on JSON appearance without a business contract.

### 5.2. Deterministic Java Fingerprint Example

Example using Java 17+ and a simple three-field DTO. Inputs are already validated and canonicalized at the API layer.

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class RequestFingerprints {
    private RequestFingerprints() {}

    public static String createOrder(String authorizedTenantId,
                                     String customerId,
                                     String sku,
                                     int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        try {
            MessageDigest sha = MessageDigest.getInstance("SHA-256");
            addPart(sha, "create-order:v1");
            addPart(sha, authorizedTenantId);
            addPart(sha, customerId);
            addPart(sha, sku);
            addPart(sha, Integer.toString(quantity));
            return HexFormat.of().formatHex(sha.digest());
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }

    private static void addPart(MessageDigest digest, String part) {
        if (part == null) {
            throw new IllegalArgumentException("Fingerprint part must not be null");
        }
        byte[] bytes = part.getBytes(StandardCharsets.UTF_8);
        digest.update(ByteBuffer.allocate(4).putInt(bytes.length).array());
        digest.update(bytes);
    }
}
```

Each segment is written with its **length**, avoiding concatenation collisions like `("ab","c")` vs. `("a","bc")`. The string `create-order:v1` distinguishes contract versions; if canonicalization changes, plan compatibility for unexpired idempotency records.

**Example limitation:** this method omits many fields of a real order such as price, discounts, currency, or line items. In production, include every input that determines the business effect. A SHA-256 fingerprint is solely for **comparing requests**, not a global uniqueness constraint, and should not be treated as secrecy protection for guessable data.

## 6. Safe Deduplication Key Construction in Java

A centralized factory ensures every instance handles the same token identically:

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.regex.Pattern;

public final class IdempotencyKeys {
    private static final Pattern TENANT =
        Pattern.compile("[a-z0-9][a-z0-9-]{0,39}");
    private static final Pattern TOKEN =
        Pattern.compile("[A-Za-z0-9_-]{16,128}");

    private IdempotencyKeys() {}

    public static String forCreateOrder(
            String authorizedTenantId,
            String clientToken) {
        Objects.requireNonNull(authorizedTenantId, "tenantId");
        Objects.requireNonNull(clientToken, "clientToken");

        if (!TENANT.matcher(authorizedTenantId).matches()) {
            throw new IllegalArgumentException("Invalid tenantId");
        }
        if (!TOKEN.matcher(clientToken).matches()) {
            throw new IllegalArgumentException(
                "Idempotency-Key must contain 16-128 safe characters");
        }

        String id = "idem::" + authorizedTenantId
                  + "::create-order::" + clientToken;

        if (id.getBytes(StandardCharsets.UTF_8).length > 250) {
            throw new IllegalArgumentException("Document ID exceeds 250 bytes");
        }
        return id;
    }
}
```

This pattern targets short, sufficiently random ASCII tokens containing no sensitive data. If the system accepts Unicode tokens or other formats, enforce unambiguous encoding/escaping and check byte length after assembly.

The HTTP layer extracts the `Idempotency-Key` header, authenticates the tenant, and calls the factory. Do not accept a different token in the header on each retry if the client intends the same logical action.

## 7. Using KV `insert-if-absent` to Claim First-Writer Ownership

Within a collection, Couchbase KV `Collection.insert(documentId, content)` creates a document only if the ID **does not yet exist**. If two concurrent requests call `insert` for the same key, only one can successfully create that document; the other receives `DocumentExistsException`.

This is the foundation for an **idempotency claim**:

```mermaid
flowchart TD
    A["Request K + fingerprint F"] --> B["KV insert PENDING idempotency record"]
    B -->|Succeeds| C["Obtain claim and stable orderId"]
    B -->|DocumentExists| D["KV get existing record"]
    D --> E{"Does fingerprint match?"}
    E -->|No| X["409 Conflict: token used for different payload"]
    E -->|Yes| S{"State?"}
    S -->|COMPLETED| R["Return stored outcome"]
    S -->|PENDING| P["202/409 in progress or recover per contract"]
    C --> O["Create order using the claim's exact orderId"]
    O --> M["Mark COMPLETED and store outcome"]
```

**Key insight:** the claim must not store only a `locked=true` flag while discarding the outcome target. It must store the **stable business document identifier** (for example, `orderId`) so after a timeout or crash, recovery can resume the exact same work without creating a new order.

### 7.1. Claim Example with the Couchbase Java SDK

The example below uses a 24-hour TTL for illustration; this is **not** a default value or universal recommendation. Retention policy must reflect your retry window and business rules.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;

import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

public final class IdempotencyClaims {
    public record ClaimResult(boolean created,
                              String orderId,
                              String state) {}

    public static ClaimResult claimOrRead(
            Collection idempotencyCollection,
            String idempotencyDocumentKey,
            String authorizedTenantId,
            String fingerprint) {

        // UUID generated for this claim attempt; only the WINNING claim's ID is used.
        String proposedOrderId = UUID.randomUUID().toString();
        String now = Instant.now().toString();

        JsonObject pending = JsonObject.create()
            .put("schemaVersion", 1)
            .put("tenantId", authorizedTenantId)
            .put("operation", "create-order")
            .put("state", "PENDING")
            .put("requestFingerprint", fingerprint)
            .put("orderId", proposedOrderId)
            .put("createdAt", now)
            .put("updatedAt", now);

        try {
            idempotencyCollection.insert(
                idempotencyDocumentKey,
                pending,
                insertOptions().expiry(Duration.ofHours(24)));

            return new ClaimResult(true, proposedOrderId, "PENDING");
        } catch (DocumentExistsException alreadyExists) {
            GetResult found = idempotencyCollection.get(
                idempotencyDocumentKey);
            JsonObject previous = found.contentAsObject();

            if (!authorizedTenantId.equals(previous.getString("tenantId"))) {
                throw new IllegalStateException("Invalid tenant scope");
            }
            if (!fingerprint.equals(previous.getString("requestFingerprint"))) {
                throw new IllegalArgumentException(
                    "Idempotency-Key already used for a different payload");
            }

            return new ClaimResult(
                false,
                previous.getString("orderId"),
                previous.getString("state"));
        }
    }
}
```

This example intentionally shows only **claiming or reading an existing record**. It omits HTTP authorization, writing the order, recovery, ambiguous network errors, and completion. When a request loses the `insert` race, the new UUID it proposed must be **discarded**; only the `orderId` persisted inside the winning record is valid.

In practice, between `DocumentExistsException` and `get`, the record could expire or be deleted. Handlers must distinguish `DocumentNotFoundException`, transient errors, and retention boundaries, retrying under a safe policy rather than concluding the order was definitely never created.

**Do not use `get(key)` → if missing → `upsert(record)` to claim.** Two parallel requests can both see missing, and `upsert` can overwrite the other request's claim. The atomicity of `insert-if-absent` on **a single document ID** is what makes this contention safe.

## 8. Creating the Order with the Claimed ID and Completing the Record

After a successful claim, the service takes the **exact** `orderId` from the idempotency record:

```java
String orderKey = "order::" + authorizedTenantId
                + "::" + claimResult.orderId();
```

If the first request created the order but crashed before updating the idempotency record, a retry reads `PENDING`, retrieves the same `orderId`, and proceeds against **the exact same `orderKey`**. Another order `insert` therefore cannot create a second order under a different ID.

Standalone KV operation example:

```java
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public void insertOrderUsingClaim(
        Collection ordersCollection,
        String authorizedTenantId,
        String orderId,
        String idempotencyDocumentKey,
        String customerId,
        String sku,
        int quantity) {

    String orderKey = "order::" + authorizedTenantId + "::" + orderId;
    JsonObject order = JsonObject.create()
        .put("docType", "order")
        .put("tenantId", authorizedTenantId)
        .put("orderId", orderId)
        .put("idempotencyRecordId", idempotencyDocumentKey)
        .put("customerId", customerId)
        .put("sku", sku)
        .put("quantity", quantity);

    try {
        ordersCollection.insert(orderKey, order);
    } catch (DocumentExistsException alreadyCreated) {
        // This could be a retry or a real collision.
        // MUST read back and verify tenantId, orderId,
        // idempotencyRecordId, and related data/identity.
        throw alreadyCreated;
    }
}
```

The `DocumentExistsException` branch **deliberately does not assume success automatically**: production code must read the stored document, compare markers/identity, and confirm it belongs to **the same request**. The snippet above illustrates only the existence-checked write path, not a complete service.

### 8.1. Marking `COMPLETED` with CAS

Once the order is confirmed created (or verified to exist for a retry), the idempotency record can transition to `COMPLETED`.

Couchbase uses **CAS (Compare-and-Swap)** to prevent lost updates when two workers modify the same document. With the SDK, read the record with its CAS and conditionally `replace`:

```java
import java.time.Instant;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public void completeIdempotencyRecord(
        Collection idempotencyCollection,
        String recordKey,
        String expectedOrderId) {

    GetResult found = idempotencyCollection.get(recordKey);
    JsonObject record = found.contentAsObject();

    if (!expectedOrderId.equals(record.getString("orderId"))) {
        throw new IllegalStateException("Claim identity changed");
    }
    if ("COMPLETED".equals(record.getString("state"))) {
        return; // In practice, also verify the stored outcome.
    }
    if (!"PENDING".equals(record.getString("state"))) {
        throw new IllegalStateException("Invalid state");
    }

    record.put("state", "COMPLETED")
          .put("httpStatus", 201)
          .put("updatedAt", Instant.now().toString());

    // CAS prevents this worker from overwriting a concurrent update.
    // preserveExpiry avoids accidentally clearing/resetting TTL on replace.
    idempotencyCollection.replace(
        recordKey,
        record,
        replaceOptions().cas(found.cas()).preserveExpiry(true));
}
```

If CAS mismatches, handle the error, re-read the record, and verify the outcome before retrying. Never use an infinite retry loop; enforce backoff and bounded attempts. Also verify that your SDK version supports the expiry options as expected.

For APIs that must replay the exact original outcome, you can also store a response summary stripped of sensitive fields. Ensure `COMPLETED` is saved **only after** the business effect is confirmed successful.

### 8.2. Why Is `PENDING` Alone Still Not Enough?

If a worker crashes right after creating `PENDING`, subsequent requests may see that state until TTL expires. You need a **recovery policy**:

- Track which worker owns the record, with a lease/deadline or a way to detect stalled work.
- During recovery, always reuse **the `orderId` already issued in the record**.
- If the order already exists, verify its identity and complete the record; if absent and conditions are safe, create it using that exact `orderKey`.
- If multiple recovery workers exist, claim ownership via CAS/lease or make every write step conditional so side effects are not repeated.
- When an outcome is **unknown** (network lost before knowing whether the server committed), inspect durable state before attempting a new write.

If order creation triggers payments or emails, an expired lease alone does not prove the old worker stopped running. You need fencing or idempotent downstream operations to prevent duplicate side effects.

## 9. Transaction or State Machine?

In the non-transactional flow, the following sequence can occur:

```text
T1: insert idempotency PENDING       -> succeeds
T2: insert order                     -> succeeds
T3: connection lost before COMPLETED -> T3 outcome unknown
T4: client retries K1                -> reads PENDING
T5: check fixed orderKey             -> matching order already exists
T6: mark COMPLETED and replay O1
```

This is why persisting `orderId` **right at claim time** enables recovery.

If creating the Order and recording the idempotency record must be atomic, consider **Couchbase distributed transactions** across supported operations and collections using the API of your SDK/Spring Data version. Within a suitable transaction, reading/writing the deduplication record and creating the order share a single commit boundary, reducing intermediate states.

Yet transactions have limits:

1. Only operations **actually participating in the transaction** are protected by it.
2. It does not automatically protect emails, payment gateways, message brokers, or services outside Couchbase.
3. Transactions may retry callbacks on conflict: callbacks must not trigger non-idempotent external side effects.
4. When a response is lost after commit, the client still needs a lookup mechanism under the same idempotency key.
5. Verify transaction timeouts, permissions, consistency, and feature support on your running version.

For multi-step workflows with external side effects, **state machine + outbox + downstream idempotency** is usually more realistic than assuming one transaction spans every system.

### 9.1. Atomic on One Key Does Not Mean Atomic Across Keys

`Collection.insert(idempotencyKey, pending)` is atomic for **creating one document**. It does not simultaneously create `orderKey`. Intermediate states are real and must be designed for and monitored.

This distinguishes:

- **Dedup claim:** a single idempotency document exists for the same token.
- **Business effect:** the order, payment, and related changes are applied consistently.
- **Result replay:** the client receives the outcome of the same request.

A system needs all three for a creation API to behave reliably under retries.

## 10. What Should the HTTP Contract Return?

An idempotent API should explicitly publish responses for each scenario rather than leaving them to HTTP framework defaults.

| Scenario | Possible response | Meaning |
| --- | --- | --- |
| New token, created successfully | `201 Created` and ID/Location | One order was created |
| Existing token, matching fingerprint, completed | Return defined status/body (can replay `201`) | No extra order created |
| Existing token, matching fingerprint, in progress | `202 Accepted` or `409 Conflict` with retry guidance | Does not start a separate independent flow |
| Existing token, different fingerprint | `409 Conflict` | Cannot reuse one token for two intents |
| Malformed token | `400 Bad Request` | No record created |
| Unauthenticated / unauthorized for tenant | `401/403` per API policy | Does not leak another tenant's outcome |
| System error with unknown commit outcome | Return transient error and allow safe lookup/retry | Do not assume "not created" |

This is an **example contract**, not a single mandatory list of status codes. Specify how clients retain tokens, validity windows, when to retry, and whether `Retry-After` headers or status-lookup endpoints are used.

For an in-progress token, you can return an `operationId`/status URL for polling. Never issue a new order UUID on status checks.

### 10.1. Distinguishing Request Retries from "Create Another"

Two purchases of the same SKU with the same quantity **can be two completely valid orders**. The client must send two different idempotency keys when placing two independent orders. Conversely, after a timeout when resending the same order placement, it must keep the same key.

Therefore, never use `hash(payload)` as **the entire idempotency key** for order creation: two valid orders with identical payloads would wrongly collapse into one. Fingerprints exist to **compare payloads under the same token**, not to replace the token.

## 11. TTL and Retention Windows: Avoid "Forgetting" Too Early

Couchbase supports document **expiration/TTL**. For idempotency records, TTL bounds storage growth, yet it also defines a guarantee boundary.

Suppose records are retained for 24 hours:

```text
10:00 Day D:   K1 creates O1
10:05 Day D:   retry K1 -> replays O1
10:00 Day D+1: record K1 expires
10:01 Day D+1: retry K1 -> may be treated as a new token
```

If the business order still exists while record K1 has vanished, a replay after TTL could issue another UUID and create O2. Therefore:

- Choose a TTL longer than your real retry and asynchronous processing window.
- Never let a `PENDING` record expire while work might still be running without a clear recovery process.
- When the requirement is "never create duplicates for the same `externalOrderId`," use a **business constraint more durable than TTL**, such as a reservation document keyed by normalized `externalOrderId`.
- Consider long-term retention of `request -> order` mappings for high-financial-risk or audited flows.
- Define explicit policy when receiving an expired token again: return an expired error, treat as a new request, or look up by business ID. Never leave this behavior to chance.

**Expiry is not a promise of exact physical deletion timing.** Idempotency logic must not rely on a document disappearing at an exact millisecond.

### 11.1. CAS, `@Version`, and TTL Solve Different Problems

| Mechanism | What it protects | What it does not protect on its own |
| --- | --- | --- |
| KV `insert` | Prevents overwriting an existing document with the same key | Does not constrain two different keys |
| CAS or Spring Data `@Version` | Prevents overwriting newer edits when updating one document | Does not prevent repeating external side effects |
| TTL | Limits document retention duration | Does not guarantee idempotency after record loss |
| Transaction | Atomicity for participating supported operations | Does not cover services outside Couchbase |
| Fingerprint | Detects token reuse with a different payload | Does not enforce email/order code uniqueness |
| Authorization | Blocks cross-tenant/unauthorized access | Does not replace the deduplication claim |

## 12. Spring Data Couchbase: Where Does Idempotency Belong?

In a Spring Data Couchbase module, separate responsibilities cleanly:

- **Controller / API layer:** extract `Idempotency-Key`, authenticate the user, and resolve the authorized tenant.
- **Application service:** normalize requests, compute fingerprints, manage request state, and replay outcomes.
- **Idempotency store:** use KV `insert-if-absent`, `get`, and CAS-guarded `replace` on the record collection.
- **Order repository / `CouchbaseTemplate`:** read/write business documents by stable ID.
- **Outbox / worker (if any):** emit events or execute external side effects with retry-safe semantics.

Spring Data business entity model:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class OrderDocument {
    @Id
    private String id;

    private String tenantId;
    private String orderId;
    private String customerId;
    private String sku;
    private int quantity;
    private String idempotencyRecordId;

    @Version
    private Long version;

    protected OrderDocument() {}

    public OrderDocument(String id, String tenantId, String orderId,
                         String customerId, String sku, int quantity,
                         String idempotencyRecordId) {
        this.id = id;
        this.tenantId = tenantId;
        this.orderId = orderId;
        this.customerId = customerId;
        this.sku = sku;
        this.quantity = quantity;
        this.idempotencyRecordId = idempotencyRecordId;
    }

    public String getId() { return id; }
}
```

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

**Note on mixing direct SDK calls with Spring Data:** the minimal JSON SDK snippets above illustrate KV semantics, not proof that repositories will map them into `OrderDocument` under every configuration. Entity type metadata, converters, and collections must match. In production, choose one consistent write path or ensure SDK-created bodies satisfy Spring Data's mapping.

### 12.1. Why Isn't `repository.save(...)` Alone a Complete Idempotency Solution?

Common mistake:

```java
// Conceptually flawed if trying to deduplicate retries of the same request.
String orderId = UUID.randomUUID().toString();
OrderDocument order = new OrderDocument(
    "order::acme::" + orderId,
    "acme", orderId, "c-17", "JAVA-101", 1, null);

orderRepository.save(order);
```

If this method re-runs on a retry, it generates a new `orderId`. Nor does `save` provide the HTTP contract "same token → same outcome."

Likewise, `existsById(key)` followed by `save(order)` has a race between two requests. Achieving idempotency requires **claiming the record via a conditional write**, persisting a stable order ID, protecting updates with CAS/transactions where needed, and storing/replaying outcomes.

### 12.2. Reactive APIs: Avoid Generating UUIDs on Every Resubscription

In Reactor, a publisher can be resubscribed or retried. If UUID generation sits inside the re-executed segment, one logical request can receive multiple IDs.

```java
// Illustrates the risk: each subscription issues a new UUID.
Mono.defer(() -> {
    String orderId = UUID.randomUUID().toString();
    return writeOrder(orderId);
});
```

This snippet illustrates the hazard, not a complete service: `writeOrder` represents an operation returning a publisher.

The safe mental model is to establish the idempotency key from the request, claim/recover **a durably persisted `orderId`**, and pass that same `orderId` down the entire reactive chain. `retryWhen(...)` is not a deduplication mechanism; it re-runs the publisher, so every side effect must be retry-safe.

**Blocking vs. reactive does not change the identity or transaction contract.** Only the execution flow style changes.

## 13. Idempotency with External Systems: Payments and Events

Suppose after saving the order, the service calls a payment gateway:

```text
Claim K1 -> Create Order O1 -> Charge 100,000 VND -> timeout waiting for response
```

At this point Couchbase knows O1 exists, yet **cannot know for sure** whether the payment gateway charged the customer. Calling charge again without gateway-level idempotency risks charging twice.

Measures to consider:

1. If the provider supports an idempotency key, pass **one stable key** for the same payment operation—never generate a new token on retries.
2. Use an immutable business payment ID / transaction ID to query the outcome.
3. For asynchronous events, use a **transactional outbox** within supported storage boundaries or retry-safe event publishing; consumers also need idempotency.
4. Never send irreversible emails, charges, or one-shot publishes inside a transaction callback that can be re-executed.
5. Model `UNKNOWN`/`RECONCILING` states when outcomes cannot be verified immediately rather than blindly retrying non-idempotent actions.

No single KV `insert` makes Couchbase and an external payment system atomic together. Each side effect needs its own integration contract.

## 14. Failure Scenarios and Safe Responses

| Scenario | Observed state | Safe handling |
| --- | --- | --- |
| Two K1 requests arrive concurrently | Both contend on `idem::...::K1` | KV `insert` grants one claim; the other reads state |
| K1 resent with different payload | Different fingerprint | Reject per contract, e.g., 409 |
| Response lost after claim | Record `PENDING`, Order creation uncertain | Read claim, reuse `orderId`, recover |
| Response lost after creating Order | Claim `PENDING`, `orderKey` may exist | Verify `orderKey`/identity then complete |
| Two workers attempt to complete | Record CAS may change | Re-read, verify outcome, retry safely only |
| Record expires before old request finishes | Claim could be recreated with new ID | TTL/recovery/fencing must prevent this |
| Different tokens with same `externalOrderId` | Two different idem records | Separate business uniqueness constraint |
| Payment provider timeout | External outcome unknown | Use provider idempotency or reconciliation |
| Key contains PII or is too long | Sensitive logs, Couchbase error | Validate token; use safe opaque tokens |
| Wrong collection for idempotency store | Misses old claims | Consistent bucket/scope/collection configuration |
| System runs two independent clusters | Each cluster could accept a claim | Coordination/routing or cross-cluster uniqueness mechanism |
| New service changes key/fingerprint rules | Old claims unrecognized | Versioning, compatibility, and migration |

### 14.1. Avoid Logging Sensitive Data

You may log `requestId`, authorized tenant, operation, state, latency, error codes, and a hashed/HMAC-derived or redacted token per policy. Never log raw payment payloads, secrets, or idempotency keys containing personal data. Tracing should distinguish **one HTTP attempt** from **one logical request** so retries of the same key can be correlated.

## 15. Observability and Operations

A reliable idempotency solution should measure:

- New claim count and duplicate-token request rate.
- Token reuse attempts with mismatched fingerprints.
- `PENDING` records exceeding expected processing thresholds.
- Successful recoveries and cases where an order already existed before the claim reached `COMPLETED`.
- CAS conflicts and KV timeout/temporary failure errors.
- Records expiring via TTL while work or retries remain queued.
- Tenant/permission mismatches and wrong-collection errors.
- Rate of external side effects retried, rejected, or requiring reconciliation.

A **"rising `DocumentExistsException`" metric is not necessarily an outage**: it can simply reflect valid retries. Classify valid duplicates, payload conflicts, and data collisions separately.

For performance, the hot path for a known idempotency key should use an **exact KV lookup**, avoiding unnecessary SQL++. If you want an operational dashboard of stuck claims by `tenantId`, `state`, and `createdAt`, store those fields in the body and create a dedicated SQL++ index:

```sql
CREATE INDEX ix_idem_state_created
ON `commerce`.`sales`.`idempotency_records`(
    state, createdAt
);
```

```sql
SELECT META(r).id AS recordId, r.tenantId, r.operation,
       r.state, r.createdAt
FROM `commerce`.`sales`.`idempotency_records` AS r
WHERE r.state = "PENDING"
  AND r.createdAt < $cutoff;
```

Operational queries depend on index state and consistency level; never use an eventually consistent index query as the primary concurrency lock. **Claim with KV `insert`**, while SQL++ handles monitoring or batch lookups.

## 16. Exercise: Subscription-Creation Webhook

A SaaS product receives webhooks from two partners, `partner-a` and `partner-b`. Each partner issues an `eventId` unique within its own scope; they may resend an event after a timeout. On receiving an event, the system creates a Subscription in Couchbase, sends a confirmation email, and updates another billing system.

**Tasks:**

1. Design the idempotency document key so both partners using the same `eventId` never collide.
2. Choose which fields go into the fingerprint and how to handle the same `eventId` with a different payload.
3. Describe the recovery flow when the Subscription was created but the process crashed before updating the claim.
4. Explain why a 1-hour TTL may be insufficient if partners retry over 7 days.
5. Explain why email/billing cannot be guaranteed exactly once solely by a Couchbase `insert`.

**Solution hint:** use `idem::<tenant>::subscription-webhook::<partnerId>::<eventId>` with unambiguous component encoding; derive tenant from the authenticated/authorized connection, not solely from the webhook body. Include the operation version and all fields materially affecting the subscription in the fingerprint. The claim stores an immutable `subscriptionId` for recovery. When Subscription exists while the record is still `PENDING`, read by `subscriptionId`, verify identity, and complete. Retain records at least as long as the partner's retry policy or maintain long-term business mappings. Email and billing need their own idempotency, outbox/consumer deduplication, or reconciliation.

## 17. Checklist for Implementing Idempotent Creation APIs

1. Does the **key scope** include tenant, operation, and principal/client where business rules require?
2. Do headers/tokens enforce format and length bounds without containing PII?
3. Is the idempotency record's document ID checked against the **250-byte UTF-8** limit?
4. Do clients reuse **the same token across retries of the same intent** and use a fresh token for independent intents?
5. Are fingerprints built from validated inputs with versioned canonicalization and all meaningful fields?
6. Is same-token/different-payload rejected as a conflict rather than silently replaying the wrong outcome?
7. Do claims use KV `insert-if-absent` instead of `get` → `upsert`?
8. Do claim records store a **stable business ID** to recover after crashes/timeouts?
9. Do all retries creating the business document use the exact claimed ID rather than generating a new UUID?
10. Are stuck `PENDING` records, ownership/leases, and concurrent recovery handled without repeating side effects?
11. Is completion protected by CAS or an appropriate transaction?
12. Do you verify an existing document's identity before treating `DocumentExistsException` as a valid retry?
13. Is there a plan for ambiguous commit errors, expired TTL records, and late-arriving requests?
14. Are separate business uniqueness constraints enforced if two distinct tokens could duplicate an email or `externalOrderId`?
15. Are replay HTTP statuses/responses specified and sanitized of sensitive data?
16. Do Spring Data `@Id`, repositories, `CouchbaseTemplate`, and SDK calls target the exact same collection and mapping?
17. Do reactive retries avoid generating new IDs and do transaction callbacks avoid non-idempotent side effects?
18. Do payments, emails, and external events have dedicated downstream idempotency/outbox/reconciliation?
19. Are there tests for parallel requests, post-commit disconnects, CAS conflicts, timeouts, TTL, and restarts?
20. Are there dashboards and alerts for long-lived `PENDING` records and duplicate/conflict rates?

## 18. References

- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `insert`, `get`, `replace`, expiry, and CAS operations.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): multi-document transaction model in the Couchbase SDK.
- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): document mapping, `@Id`, repositories, templates, and data operations.
- [Couchbase SQL++ Reference](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): queries and indexes for investigating and reporting deduplication records.

## Conclusion

**An idempotency key identifies a logical request, not necessarily the business entity's document ID.** In Spring Data Couchbase, the practical approach is to build a deduplication document ID scoped by tenant/operation/token, use Couchbase KV `insert-if-absent` to claim it, store a fingerprint and an **immutable** business ID, and complete the outcome with CAS control or an appropriate transaction. When a retry occurs, the application must read back the stored state instead of generating a new UUID and creating duplicate data. TTL, replay policy, stuck-record recovery, authorization checks, business uniqueness constraints, and idempotency for systems outside Couchbase are all indispensable for keeping creation APIs consistent under timeouts, contention, and distributed failures.
