# Designing Order Keys and Handling Duplicate Creation Requests in Spring Data Couchbase

> **Chapter:** Hands-on Exercises  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase access layer with Spring Data using document mapping, repository, `CouchbaseTemplate`, and SQL++; combining buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to manage performance, consistency, and operability.

## 1. Objectives and Deliverables

This exercise solves a very real-world scenario: **a user clicks "Place Order" twice, an HTTP client retries after a timeout, or two application instances receive the same order-creation command concurrently**. The goal is not merely "avoiding duplicate ID generation," but establishing a *business contract* that identifies which requests are genuinely the same operation.

After completing this exercise, you will be able to:

1. Design a stable order document key with tenant namespacing and no exposed personal data.
2. Distinguish **document ID**, **order number**, **Idempotency-Key**, and **request fingerprint**.
3. Canonicalize a request into a deterministic representation before hashing the fingerprint.
4. Use a **create-only `insert`** operation instead of `existsById` followed by `save/upsert`.
5. Combine Spring Data `@Document`, `@Id`, `@Version`, `@Scope`, and `@Collection` with `CouchbaseTemplate.insertById`.
6. Use `CouchbaseRepository.findById` (KV) to read back the record upon encountering a duplicate.
7. Return **201 Created** for a new command, **200 OK** for a replay with the same content, and **409 Conflict** when a key is reused with different content.
8. Classify **ambiguous** timeout errors without prematurely assuming the operation did not occur.
9. Write integration tests covering duplicate requests, two competing requests, mismatched payloads, and timeouts.
10. Understand the limits of single-document idempotency: multi-document transactions, external payments, expiry, backup/DR, and business deduplication are not solved automatically.

### 1.1. HTTP Deliverable

~~~http
POST /tenants/LAB1/orders
Idempotency-Key: checkout-20261125-a1b2c3
Content-Type: application/json

{
  "customerCode": "CUS001",
  "sku": "BOOK001",
  "quantity": 2
}
~~~

From a valid request, the API creates exactly **one order document** in the Couchbase collection `sales.orders`. Resending the same tenant, key, and payload will **return the already created order** instead of creating a second one. Sending the same key with a changed `quantity` must be rejected.

### 1.2. Success Criteria

| Test Case | Expected Outcome |
|---|---|
| First order creation with a new key | `201 Created`, includes `orderId` |
| Replay with the same key and business payload | `200 OK`, same `orderId`, no extra order created |
| Replay with the same key but different payload | `409 Conflict`, original document is not overwritten |
| Same payload but a different key | Treated as a **distinct command** under this lesson's contract |
| Two concurrent requests with the same key | At most one insert succeeds; the other must be handled in a controlled duplicate/pending/unknown path |
| Ambiguous mutation timeout | No new ID generated; never conclude it definitely did not commit |
| KV `get(id)` finds a matching document | Can reconcile current state; never use stale SQL++ to deny existence |

**Scope:** a single `OrderDocument` stores the core of the create-order command. This exercise does not execute inventory deduction, payment charging, or real email sending. Those side effects require separate workflows/transactions/idempotency.

## 2. Why Does Standard CRUD Easily Create Duplicate Orders?

Suppose a client sends:

~~~text
T0: User clicks Place Order.
T1: Server generates UUID-A, inserts order::UUID-A.
T2: Couchbase saves order A.
T3: HTTP response is lost; client sees a timeout.
T4: User clicks again or gateway retries automatically.
T5: Server generates UUID-B, inserts order::UUID-B.
T6: Two orders exist for a single checkout.
~~~

**Couchbase did nothing wrong**: `UUID-A` and `UUID-B` are two different document IDs. The database only saw two valid insert requests; it has no way of knowing the business intends them to be treated as **one command**.

This situation can also happen when:

- A mobile app times out and the user taps again.
- A gateway/load balancer retries a POST due to an upstream disconnect.
- A consumer redelivers an unacknowledged message.
- A background job runs twice.
- Two service instances process the same checkout key concurrently.
- The Java SDK dispatches a mutation, but the response never reaches the caller.

To prevent duplicates, **the identity of a business command must remain stable across retries**; the identity of each HTTP attempt can differ.

## 3. Four Identifiers That Must Not Be Conflated

| Identifier | Purpose | Changes on Retry of the Same Command? |
|---|---|---|
| **Idempotency-Key** | Caller attaches a key to a single business command | **No** |
| **Document ID** | KV key for Couchbase routing and ensuring no two documents share the same ID in a collection | **No** |
| **Order number** | Customer-facing code following business rules | No, once created |
| **Request/trace ID** | Tracks a single HTTP attempt in logs | **Possibly yes** |

This lab chooses a design where **the document ID is derived from tenant + Idempotency-Key**. This allows using `insert` as an **atomic command registration on a single key**.

~~~text
Tenant: LAB1
Idempotency-Key: checkout-20261125-a1b2c3
Hash: SHA-256 of the Idempotency-Key itself

Document ID:
order::LAB1::<64 hex characters of SHA-256>
~~~

Do not store the raw Idempotency-Key inside the document key. Customer data, email, or phone numbers must not appear in the key either.

### 3.1. Why Not Use Email or Cart Contents as the ID?

One person can place two identical orders on two different days. If `email+sku+quantity` is used as the document ID, two independent commands would collide, causing a valid request to be misclassified as a retry. Conversely, in the same checkout, if the payload changes, **a new order must not be silently created under the same key**.

**The Idempotency-Key identifies the command**, while the fingerprint identifies **the command's content**. Both concepts must coexist.

### 3.2. Couchbase Key Size Limits and Tenant Partitioning

Couchbase document keys have a size limit per SDK/Server, typically up to **250 bytes** for KV document IDs. With the `order::` prefix, a tenant ID of up to 32 ASCII characters, and a 64-character hex SHA-256 hash, lab keys stay short and predictable.

An ID is only unique within **one collection**. If two different collections contain the same key string, they are two independent documents. For multi-tenancy, the tenant prefix is an identity partitioning layer; **authorization must still be enforced separately**.

## 4. Idempotent Create Processing Flow

~~~mermaid
flowchart TD
    A["POST /tenants/{tenant}/orders<br/>Idempotency-Key"]
    B["Validate and normalize payload"]
    C["Derive deterministic document ID<br/>+ request fingerprint"]
    D["Couchbase KV INSERT create-only"]
    E{"Insert outcome?"}
    F["201 Created<br/>Return new order"]
    G["KV get by same ID"]
    H{"Tenant and fingerprint match?"}
    I["200 OK<br/>Return existing order"]
    J["409 Conflict<br/>Key bound to different content"]
    K["Unconfirmed outcome<br/>503/appropriate contract"]
    A --> B --> C --> D --> E
    E -->|"Success"| F
    E -->|"DocumentExists"| G
    E -->|"Ambiguous"| G
    E -->|"Other error"| K
    G --> H
    H -->|"Yes"| I
    H -->|"No"| J
    G -.->|"Unreadable / not yet visible"| K
~~~

This diagram illustrates only the decision path. Other errors must not be lumped into ambiguous automatically: validation, configuration, query, or keyspace errors require separate classification. When an insert is **ambiguous**, reading a matching document proves it **currently exists** in KV, but it is **not proof that the original mutation met every required durability level** across all configurations/fallbacks.

### 4.1. Race Conditions and the Linearization Point

If two instances A and B both call `insert(orderId)`, the server will not create two documents with the same ID in the same collection. One request may succeed, while the other receives a duplicate error, a pending error, or an ambiguous outcome depending on timing.

Do not rely on per-process Java locks to guard a single key; a lock in process A **does not coordinate** process B. The true decision point must be **the server-side create-only KV insert**.

## 5. Anti-Patterns to Recognize Before Writing Code

### 5.1. Wrong: Generating a New UUID on Every HTTP Attempt

~~~java
// WRONG if this is meant to be the identity of the same checkout.
String orderId = "order::" + UUID.randomUUID();
repository.save(new OrderDocument(/* ... */));
~~~

If the client retries, the ID changes → Couchbase sees a different document. A UUID is completely fine for **a new business command**, but it must be generated **once and preserved across retries**, not generated inside the handler per attempt of the same command.

### 5.2. Wrong: `existsById` Then `save`

~~~java
// WRONG: check-then-write is not atomic.
if (!repository.existsById(orderId)) {
    repository.save(order);
}
~~~

Two requests can both see non-existence and proceed. At-most-once creation is achieved only when the final operation has **insert-only semantics**; a pre-check does not guarantee that. If subsequent code calls upsert, the second request can even overwrite the first.

### 5.3. Wrong: Using `upsert` to "Fix Duplicate Creation Errors"

~~~java
// WRONG for a Create-only contract.
template.upsertById(OrderDocument.class).one(order);
~~~

`upsert` means *create or replace*. When two different payloads share an ID, the later request can alter or erase the earlier request's data instead of returning 409.

### 5.4. Wrong: Treating Missing SQL++ Rows as Proof of Non-Creation

GSI updates asynchronously. `SELECT ... WHERE checkoutId = ...` with `NOT_BOUNDED` may not yet reflect a document just committed via KV. When the ID is known, use **KV `findById(id)`**. Even a single KV not-found during a pending/ambiguous SyncWrite is not enough to prove the prior write will not complete afterward.

## 6. Project and Lab Environment Setup

### 6.1. Stack and Tools

- Java 21 or a JDK compatible with your chosen Spring Boot version.
- Spring Boot with `Spring Web`, `Spring Data Couchbase`, `Validation`, and `Spring Boot Test`.
- Couchbase Server/Capella supporting buckets, scopes, and collections.
- Maven or Gradle with a compatible BOM generated by Spring Initializr.
- Couchbase Web Console or an admin tool **for lab use only**.
- HTTP client such as `curl`, IDE HTTP files, or Postman.

Do not arbitrarily pin mismatched versions of Spring Boot, Spring Data Couchbase, and the Couchbase Java SDK. Use a compatible BOM and verify method signatures against your actual dependencies.

### 6.2. Maven Dependencies

Example dependencies fragment in a project **already generated by Spring Initializr**:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-couchbase</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

This is a fragment, not a full `pom.xml`; the parent/BOM, Java version, and build plugins are provided by Initializr. This guide does not enforce a specific patch version without an actual build.

### 6.3. Java File Structure

~~~text
src/main/java/com/example/order/
  OrderApplication.java
  CreateOrderRequest.java
  OrderResponse.java
  OrderDocument.java
  OrderIdentity.java
  OrderRepository.java
  OrderService.java
  OrderController.java
  OrderExceptionHandler.java
src/main/resources/application.yml
src/test/java/com/example/order/
  OrderIdempotencyIT.java
~~~

Each Java snippet below is an independent file in `package com.example.order;`. Keep the exact class/record names and imports when copying into your project.

## 7. Keyspace and Order Data

In the lab, prepare:

~~~text
Bucket: commerce_lab
Scope:  sales
Collection: orders
Key example:
order::LAB1::407a...<64 hex chars>
~~~

Create the bucket/scope/collection using an authorized admin tool. The runtime account should have **Data Reader/Data Writer** permissions on the respective keyspace; do not use the lab admin account as the long-term application credential.

Do not create a primary index just to perform insert/findById: **KV does not need SQL++/GSI**. Only extension exercises searching by `status` or `customerCode` require an appropriate index.

### 7.1. Document Schema

A stored order looks like:

~~~json
{
  "tenantId": "LAB1",
  "customerCode": "CUS001",
  "sku": "BOOK001",
  "quantity": 2,
  "fingerprint": "e305...<SHA-256 hex>",
  "status": "CREATED",
  "createdAt": "2026-11-25T03:00:00Z"
}
~~~

`id` is the **Couchbase document key**; `@Version`/CAS is metadata and may not appear as a corresponding JSON field. Spring Data may add a `_class` discriminator; never run a SQL++ query lacking proper predicates and assume documents are missing.

### 7.2. Spring Boot Configuration

~~~yaml
spring:
  couchbase:
    connection-string: "${CB_CONNECTION_STRING}"
    username: "${CB_USERNAME}"
    password: "${CB_PASSWORD}"
  data:
    couchbase:
      bucket-name: commerce_lab

server:
  port: 8080
~~~

`CB_CONNECTION_STRING` on a local lab can be `couchbase://127.0.0.1`; Capella typically requires `couchbases://...` and a valid certificate trust chain. Do not disable TLS verification to "fix" handshake errors.

Application class:

~~~java
package com.example.order;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
~~~

## 8. DTO Design: Only the Client Decides Command Content

Do not allow callers to supply `id`, `fingerprint`, `createdAt`, `version`, or `status` when creating an order. Keep DTOs separate from the Entity.

~~~java
package com.example.order;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

public record CreateOrderRequest(
    @NotBlank
    @Pattern(regexp = "[A-Za-z0-9_-]{3,40}")
    String customerCode,

    @NotBlank
    @Pattern(regexp = "[A-Za-z0-9_-]{3,40}")
    String sku,

    @Min(1) @Max(1000)
    int quantity
) {}
~~~

The lab order has only one SKU and quantity to keep the focus on idempotency. Actual pricing, promotions, and inventory must be fetched/checked on the server—never trust prices sent from a client.

Response DTO:

~~~java
package com.example.order;

public record OrderResponse(
    String orderId,
    String tenantId,
    String customerCode,
    String sku,
    int quantity,
    String status,
    String version,
    String createdAt
) {}
~~~

The service needs to distinguish **a newly created order** from **an existing order being replayed**:

~~~java
package com.example.order;

public record CreateOrderResult(
    OrderResponse body,
    boolean newlyCreated
) {}
~~~

`newlyCreated=true` lets the controller return 201; `false` allows returning 200. These are **lab API rules**; production APIs may choose to replay the original status/body under a different contract as long as no new side effects are triggered.

## 9. Spring Data Entity: Mapping and CAS

~~~java
package com.example.order;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String customerCode;
    private String sku;
    private int quantity;
    private String fingerprint;
    private String status;
    private String createdAt;

    public OrderDocument() {}

    public OrderDocument(
            String id, String tenantId,
            String customerCode, String sku,
            int quantity, String fingerprint,
            String status, String createdAt) {
        this.id = id;
        this.tenantId = tenantId;
        this.customerCode = customerCode;
        this.sku = sku;
        this.quantity = quantity;
        this.fingerprint = fingerprint;
        this.status = status;
        this.createdAt = createdAt;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String getCustomerCode() { return customerCode; }
    public void setCustomerCode(String customerCode) {
        this.customerCode = customerCode;
    }

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }

    public int getQuantity() { return quantity; }
    public void setQuantity(int quantity) {
        this.quantity = quantity;
    }

    public String getFingerprint() { return fingerprint; }
    public void setFingerprint(String fingerprint) {
        this.fingerprint = fingerprint;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) {
        this.status = status;
    }

    public String getCreatedAt() { return createdAt; }
    public void setCreatedAt(String createdAt) {
        this.createdAt = createdAt;
    }
}
~~~

### 9.1. `@Version` Is Not a Business Counter

`@Version Long` represents the Couchbase CAS token, not a `version++` field. Spring Data populates CAS metadata on reads/writes; never set it manually to a timestamp or counter.

In this create-only exercise, `@Version` is not required for the uniqueness of `insert`, but it becomes useful later when updating `OrderDocument.status` via conditional `replace`. CAS **does not** replace durability or idempotency.

### 9.2. Do Not Apply TTL to Long-Lived Orders in the Lab

Orders are business records required for reconciliation; if you set a 60-second expiry, a legitimate retry at second 61 could create a duplicate order. This lab sets no TTL on `orders`. If you separate an idempotency record with a TTL, its retention must cover the entire retry/reconciliation window without breaking source data.

## 10. Designing the Key and Fingerprint Algorithm

Define clear rules:

- Tenant ID allows only ASCII characters in `[A-Z0-9_-]` after normalization; length 2–32.
- `Idempotency-Key` length 8–128, composed of `[A-Za-z0-9._~-]`, **case-sensitive**, and must not be trimmed or case-folded.
- `customerCode` and `sku` are trimmed and uppercased so domain-permitted formatting differences resolve to the same command.
- `quantity` is a positive integer; never compare raw JSON text.
- **Fingerprint includes a version prefix** so future schema changes maintain compatibility control.
- Hash with SHA-256; `orderId` hashes the Idempotency-Key, while `fingerprint` hashes the canonical payload.

### 10.1. Why Hash Two Different Things?

~~~text
tenant = LAB1
idempotencyKey = checkout-20261125-a1b2c3

orderId = "order::" + tenant + "::"
        + SHA256(idempotencyKey)

fingerprint = SHA256(
    version + tenant + normalized customerCode
    + normalized sku + quantity
)
~~~

When the same key is sent with a changed payload, **the document ID remains the same** while the fingerprint differs; that triggers **409 Conflict**. When the key differs, the ID differs even for identical payloads: a customer is allowed to place two identical orders when they are two intentional commands.

Do not claim SHA-256 guarantees security against key guessing: if an idempotency key has low entropy or is predictable, hashing does not replace access control. Production systems should require high-entropy keys and consider HMAC where enumeration resistance is needed.

## 11. OrderIdentity: Normalization Independent of Request Attempts

This is a pure Java helper that runs without a Couchbase connection:

~~~java
package com.example.order;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Locale;
import java.util.regex.Pattern;

public final class OrderIdentity {
    private static final Pattern TENANT =
        Pattern.compile("[A-Z0-9_-]{2,32}");
    private static final Pattern KEY =
        Pattern.compile("[A-Za-z0-9._~-]{8,128}");
    private static final Pattern CODE =
        Pattern.compile("[A-Z0-9_-]{3,40}");

    private OrderIdentity() {}

    public record NewOrder(
        String orderId,
        String tenantId,
        String customerCode,
        String sku,
        int quantity,
        String fingerprint
    ) {}

    public static NewOrder of(
            String rawTenant,
            String idempotencyKey,
            CreateOrderRequest body) {

        String tenant = uppercase(rawTenant);
        if (!TENANT.matcher(tenant).matches()) {
            throw new IllegalArgumentException("Invalid Tenant ID");
        }
        if (idempotencyKey == null ||
                !KEY.matcher(idempotencyKey).matches()) {
            throw new IllegalArgumentException(
                "Invalid Idempotency-Key");
        }
        if (body == null) {
            throw new IllegalArgumentException("Missing body");
        }

        String customer = uppercase(body.customerCode());
        String sku = uppercase(body.sku());
        if (!CODE.matcher(customer).matches() ||
                !CODE.matcher(sku).matches()) {
            throw new IllegalArgumentException(
                "Invalid customerCode/sku");
        }
        if (body.quantity() < 1 || body.quantity() > 1000) {
            throw new IllegalArgumentException(
                "quantity must be in [1,1000]");
        }

        // Include tenant in ID to isolate namespace without exposing raw key.
        String orderId = "order::" + tenant
                + "::" + sha256Hex(idempotencyKey);

        // Length framing eliminates string-concatenation ambiguity,
        // and the version prefix supports future schema evolution.
        String canonical = "order-create-v1\n"
                + framed(tenant)
                + framed(customer)
                + framed(sku)
                + body.quantity() + "\n";

        return new NewOrder(
            orderId, tenant, customer, sku,
            body.quantity(), sha256Hex(canonical)
        );
    }

    private static String uppercase(String value) {
        return value == null
            ? ""
            : value.trim().toUpperCase(Locale.ROOT);
    }

    private static String framed(String value) {
        return value.length() + ":" + value + "\n";
    }

    public static String sha256Hex(String value) {
        try {
            byte[] bytes = MessageDigest
                .getInstance("SHA-256")
                .digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(bytes);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }
}
~~~

### 11.1. What This Algorithm Guarantees

- Two attempts with the same tenant/key → identical `orderId`.
- Two payloads equivalent after normalization → identical fingerprint.
- Same key but different quantity → different fingerprint.
- Two different tenants → distinct identity keyspaces.
- Validated codes avoid delimiters or unpredictable Unicode in `tenant`, and hashing keeps ID length fixed.

### 11.2. What It Does *Not* Automatically Guarantee

- Two different idempotency keys cannot represent the same order: **no business deduplication yet**.
- Email/payment/stock external side effects do not repeat: **no workflow protection yet**.
- Displayed strings are secure identifiers across authentication: **no authorization yet**.
- Zero data loss if the cluster is lost: **requires durability/backup/DR**.
- Canonicalization version can change effortlessly without affecting old retries: **requires a compatibility policy**.

### 11.3. When the Request Schema Evolves

If you add `coupon`, `deliveryAddress`, or `currency`, decide whether that field alters the business command. Any field that matters must be included in the fingerprint; otherwise, a caller could reuse the same key with new content and have it treated as a replay.

When changing the canonical format, preserve the ability to compare older requests within the replay window—for instance via a versioned canonicalizer or by storing the applied fields/hash version on the record. Never roll out a new fingerprint format and suddenly return 409 for all in-flight retries.

## 12. Repository and Template: Separating Create and Read Paths

Repository:

~~~java
package com.example.order;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
~~~

`findById(orderId)` reads by KV ID via the Data Service and requires no GSI. `save` can choose insert or replace based on entity state and `@Version`, but to make the **create-only contract easy to audit**, this exercise uses `CouchbaseTemplate.insertById`:

~~~java
OrderDocument inserted = template
    .insertById(OrderDocument.class)
    .one(newDocument);
~~~

This split is intentional:

| Task | API | Meaning |
|---|---|---|
| Register a new create-order command | `CouchbaseTemplate.insertById` | Atomic create-only on a single document ID |
| Inspect an existing order on duplicate | `OrderRepository.findById` | KV get by ID, independent of GSI |
| Update status later | `repository.save` with CAS or `Template.replaceById` | Prevents lost updates |
| Search by status/customerCode | Derived SQL++ query or template query | Requires GSI and appropriate scan consistency |
| Create or overwrite unconditionally | `upsertById` | **Unsuitable** for the order-creation contract in this lesson |

### 12.1. Spring Data Mapping Still Applies

Because Template is invoked with `OrderDocument.class`, the framework applies `@Id`, `@Scope`, `@Collection`, and mapping converters. Do not mix raw SDK `JsonObject` calls with Spring entities assuming every annotation applies identically across both paths.

### 12.2. Minimum Bucket Durability

In a 1-Data-node / 0-replica lab, use default create-only writes to learn idempotency; this does **not** prove node-loss resilience. To test `MAJORITY` or `PERSIST_TO_MAJORITY`, you need a supporting bucket type/topology/replica count and must configure the level on entity metadata, Template, or SDK for the operation. Durability is a **write acknowledgment requirement**, not a substitute for single-ID creation.

## 13. OrderService: Distinguishing Creation, Replay, and Conflict

`OrderService` calls `insertById` to store **exactly one document per ID**, then uses repository `findById` when reconciling duplicate requests.

~~~java
package com.example.order;

import java.time.Instant;
import java.util.Locale;
import java.util.Optional;

import com.couchbase.client.core.error.AmbiguousTimeoutException;
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.core.error.DurabilityAmbiguousException;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final CouchbaseTemplate template;
    private final OrderRepository repository;

    public OrderService(CouchbaseTemplate template,
                        OrderRepository repository) {
        this.template = template;
        this.repository = repository;
    }

    public CreateOrderResult create(
            String rawTenant,
            String idempotencyKey,
            CreateOrderRequest request) {
        OrderIdentity.NewOrder identity =
                OrderIdentity.of(rawTenant, idempotencyKey, request);

        OrderDocument candidate = new OrderDocument(
            identity.orderId(),
            identity.tenantId(),
            identity.customerCode(),
            identity.sku(),
            identity.quantity(),
            identity.fingerprint(),
            "CREATED",
            Instant.now().toString()
        );

        try {
            // Create-only: never check exists then upsert.
            OrderDocument saved = template
                    .insertById(OrderDocument.class)
                    .one(candidate);
            return new CreateOrderResult(toResponse(saved), true);
        } catch (RuntimeException failure) {
            if (hasCause(failure, DocumentExistsException.class)
                    || hasCause(failure, DuplicateKeyException.class)) {
                return inspectExisting(identity);
            }
            if (hasCause(failure, AmbiguousTimeoutException.class)
                    || hasCause(failure, DurabilityAmbiguousException.class)) {
                // Response may have been lost AFTER the server committed.
                return inspectExisting(identity);
            }
            // Auth, config, or other network errors are not assumed
            // to be duplicate or ambiguous.
            throw failure;
        }
    }

    public OrderResponse get(String rawTenant, String orderId) {
        String tenant = rawTenant == null
            ? ""
            : rawTenant.trim().toUpperCase(Locale.ROOT);

        if (!tenant.matches("[A-Z0-9_-]{2,32}")
                || orderId == null
                || !orderId.matches(
                    "order::[A-Z0-9_-]{2,32}::[a-f0-9]{64}")
                || !orderId.startsWith(
                    "order::" + tenant + "::")) {
            throw new NotFound("Order not found.");
        }

        OrderDocument existing = repository.findById(orderId)
                .orElseThrow(() ->
                    new NotFound("Order not found."));
        if (!tenant.equals(existing.getTenantId())) {
            throw new NotFound("Order not found.");
        }
        return toResponse(existing);
    }

    private CreateOrderResult inspectExisting(
            OrderIdentity.NewOrder identity) {

        final Optional<OrderDocument> found;
        try {
            // KV by ID; bypasses SQL++/GSI.
            found = repository.findById(identity.orderId());
        } catch (RuntimeException readFailure) {
            throw new Unconfirmed(
                "Unable to verify order creation outcome.",
                readFailure
            );
        }

        if (found.isEmpty()) {
            // Previous mutation may still be pending on timeout.
            throw new Unconfirmed(
                "Document not visible during reconciliation, outcome unknown."
            );
        }

        OrderDocument existing = found.get();
        if (!identity.tenantId().equals(existing.getTenantId())
                || !identity.fingerprint().equals(
                    existing.getFingerprint())) {
            throw new Conflict(
                "Idempotency-Key already bound to a different payload."
            );
        }

        // No second insert, no change to createdAt.
        return new CreateOrderResult(toResponse(existing), false);
    }

    private static boolean hasCause(
            Throwable root, Class<? extends Throwable> expected) {
        Throwable cursor = root;
        for (int i = 0; i < 16 && cursor != null; i++) {
            if (expected.isInstance(cursor)) return true;
            if (cursor.getCause() == cursor) break;
            cursor = cursor.getCause();
        }
        return false;
    }

    private static OrderResponse toResponse(OrderDocument doc) {
        return new OrderResponse(
            doc.getId(),
            doc.getTenantId(),
            doc.getCustomerCode(),
            doc.getSku(),
            doc.getQuantity(),
            doc.getStatus(),
            String.valueOf(doc.getVersion()),
            doc.getCreatedAt()
        );
    }

    public static class Conflict extends RuntimeException {
        public Conflict(String message) { super(message); }
    }

    public static class NotFound extends RuntimeException {
        public NotFound(String message) { super(message); }
    }

    public static class Unconfirmed extends RuntimeException {
        public Unconfirmed(String message) { super(message); }
        public Unconfirmed(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
~~~

### 13.1. Why Not Use `repository.save` for Create?

In Spring Data Couchbase, `save` chooses insert or replace based on entity state and `@Version`. That is convenient for CRUD, but in an idempotency exercise we want **create-only** intent to be unmistakable in code. `template.insertById(OrderDocument.class).one(candidate)` expresses that intent directly. If you use Repository `save` on new entities, thoroughly test insert semantics and duplicate-ID exceptions in your Spring Data version.

### 13.2. Why Classify Exceptions Selectively?

Spring Data may translate or wrap SDK exceptions. `hasCause` inspects for `DocumentExistsException`/`DuplicateKeyException` and the two ambiguous groups. Other exceptions propagate; never catch every `DataAccessException` and convert it into 409 or a replay. If duplicate errors are translated to another class in your framework version, **adjust after running integration tests** and document why.

### 13.3. Why Does Replay Not Overwrite?

The second insert fails, and the service reads the existing document. The fresh timestamp generated in `candidate` must not overwrite the original `createdAt`. If another business workflow has legitimately advanced `status` to `PAID`, replay returns **the current state** rather than forcing it back to `CREATED`.

### 13.4. Limits of a Single KV Readback

In the ambiguous branch, reading a record with a matching fingerprint proves it **is currently present in KV**, but **does not prove the prior mutation satisfied every durability level** under all configurations/fallbacks. A single not-found read also does not prove the prior write will never commit if a SyncWrite is still pending. When uncertain, the service throws `Unconfirmed` so the caller keeps the same key and the reconciliation workflow continues.

## 14. Controller: REST 201 Created and 200 Replay

~~~java
package com.example.order;

import java.net.URI;
import jakarta.validation.Valid;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/tenants/{tenantId}/orders")
public class OrderController {
    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @PathVariable String tenantId,
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest body) {

        CreateOrderResult result =
            service.create(tenantId, key, body);

        URI location = URI.create(
            "/tenants/" + result.body().tenantId()
                + "/orders/" + result.body().orderId()
        );

        if (result.newlyCreated()) {
            return ResponseEntity.created(location)
                .body(result.body());
        }
        return ResponseEntity
            .status(HttpStatus.OK)
            .location(location)
            .body(result.body());
    }

    @GetMapping("/{orderId}")
    public OrderResponse get(
            @PathVariable String tenantId,
            @PathVariable String orderId) {
        return service.get(tenantId, orderId);
    }
}
~~~

### 14.1. Required Idempotency-Key

If the header is missing, Spring MVC returns 400. If the key violates the regex or length constraints, `OrderIdentity` rejects it before any mutation runs. HTTP header names are case-insensitive, whereas **the header value is case-sensitive**. Clients must preserve the exact value across all retries of the same checkout.

### 14.2. Tenant in the URL Is Not Authorization

The lab code checks that the document belongs to the tenant supplied by the caller, but it **lacks authentication/authorization**. In production, derive or verify the tenant against an authenticated user identity/session; never let a caller access another tenant simply by changing the URL.

## 15. ExceptionHandler: Separating Conflict from Unconfirmed Outcomes

~~~java
package com.example.order;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderExceptionHandler {

    @ExceptionHandler(OrderService.Conflict.class)
    public ResponseEntity<ProblemDetail> conflict(
            OrderService.Conflict error) {
        return fail(HttpStatus.CONFLICT,
            "ORDER_KEY_CONFLICT",
            "Idempotency-Key is already bound to different content.");
    }

    @ExceptionHandler(OrderService.NotFound.class)
    public ResponseEntity<ProblemDetail> missing(
            OrderService.NotFound error) {
        return fail(HttpStatus.NOT_FOUND,
            "ORDER_NOT_FOUND", "Order not found.");
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ProblemDetail> invalid(
            IllegalArgumentException error) {
        return fail(HttpStatus.BAD_REQUEST,
            "INVALID_ORDER_REQUEST", "Invalid request.");
    }

    @ExceptionHandler(OrderService.Unconfirmed.class)
    public ResponseEntity<ProblemDetail> unconfirmed(
            OrderService.Unconfirmed error) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Order creation outcome could not be verified. "
                + "Keep the same Idempotency-Key."
        );
        body.setProperty("code", "ORDER_OUTCOME_UNCONFIRMED");
        return ResponseEntity
            .status(HttpStatus.SERVICE_UNAVAILABLE)
            .header("Retry-After", "2")
            .body(body);
    }

    private ResponseEntity<ProblemDetail> fail(
            HttpStatus status, String code, String detail) {
        ProblemDetail body =
            ProblemDetail.forStatusAndDetail(status, detail);
        body.setProperty("code", code);
        return ResponseEntity.status(status).body(body);
    }
}
~~~

`Retry-After: 2` is an illustrative policy, **not a guarantee that the mutation will complete in two seconds**. `503 ORDER_OUTCOME_UNCONFIRMED` does not mean "the order was not created"; it signals a state **requiring reconciliation**.

Other unclassified timeout, connection, or configuration errors follow standard error handling and must never be automatically converted into 409. To return `202 Accepted`, you need a durable inbox/queue that genuinely persisted the command plus a status endpoint; a Couchbase timeout alone does not establish that contract.

## 16. Sending the First HTTP Request and Replaying the Same Command

### 16.1. First Attempt

~~~http
POST /tenants/LAB1/orders HTTP/1.1
Host: localhost:8080
Idempotency-Key: checkout-20261125-a1b2c3
Content-Type: application/json

{
  "customerCode": "CUS001",
  "sku": "BOOK001",
  "quantity": 2
}
~~~

Illustrative response:

~~~http
HTTP/1.1 201 Created
Location: /tenants/LAB1/orders/order::LAB1::<SHA256_HEX>
Content-Type: application/json
~~~

~~~json
{
  "orderId": "order::LAB1::<SHA256_HEX>",
  "tenantId": "LAB1",
  "customerCode": "CUS001",
  "sku": "BOOK001",
  "quantity": 2,
  "status": "CREATED",
  "version": "<CAS_TOKEN>",
  "createdAt": "2026-11-25T03:00:00Z"
}
~~~

`<SHA256_HEX>` and `<CAS_TOKEN>` are placeholders in the sample response; in practice, the server returns the real key hash and CAS value.

### 16.2. Replay with the Same Tenant, Key, and Payload

~~~http
POST /tenants/LAB1/orders HTTP/1.1
Host: localhost:8080
Idempotency-Key: checkout-20261125-a1b2c3
Content-Type: application/json

{
  "customerCode": "CUS001",
  "sku": "BOOK001",
  "quantity": 2
}
~~~

Expect `200 OK`, the same `orderId`, and the same `createdAt` as the original; **no second insert succeeds**.

### 16.3. Reusing the Key with a Different Payload

~~~http
POST /tenants/LAB1/orders HTTP/1.1
Host: localhost:8080
Idempotency-Key: checkout-20261125-a1b2c3
Content-Type: application/json

{
  "customerCode": "CUS001",
  "sku": "BOOK001",
  "quantity": 5
}
~~~

Expect `409 Conflict`, error code `ORDER_KEY_CONFLICT`, and the original document retaining `quantity=2`.

### 16.4. Same Payload with a New Key

Using `Idempotency-Key: checkout-20261125-NEWREQ` produces a new `orderId`; this is treated as a **new order** under this lesson's contract. If your product needs to block duplicates when a client accidentally mints a new key per click, fix the client to preserve the command key across retries or add business deduplication policies; Couchbase cannot guess the caller's intent.

## 17. Lookup by ID Without GSI

The deduplication path in this exercise:

~~~text
tenant + Idempotency-Key
    -> deterministic document ID
    -> Couchbase KV INSERT
    -> on duplicate, KV GET by the same ID
    -> compare tenant and fingerprint
~~~

No secondary index is needed for `insert`/`findById`. If you add searching by customer or status, you then need SQL++/GSI:

~~~sql
CREATE INDEX ix_orders_customer_status
ON `commerce_lab`.`sales`.`orders`
    (tenantId, customerCode, status);
~~~

~~~sql
SELECT META(o).id AS orderId, o.customerCode, o.status
FROM `commerce_lab`.`sales`.`orders` AS o
WHERE o.tenantId = "LAB1"
  AND o.customerCode = "CUS001"
  AND o.status = "CREATED";
~~~

GSI updates asynchronously from DCP. Therefore, a `NOT_BOUNDED` SQL++ query missing a new order **does not prove** the mutation failed. `REQUEST_PLUS` waits for a fresher index, but it does not strengthen the durability of the prior mutation. To reconcile a command whose ID is known, use KV get—not a default SQL++ query.

## 18. Two Concurrent Requests: What Is Actually Guaranteed?

~~~mermaid
sequenceDiagram
    participant A as App instance A
    participant B as App instance B
    participant KV as Couchbase Data Service
    A->>KV: INSERT order::LAB1::HASH
    B->>KV: INSERT order::LAB1::HASH
    KV-->>A: SUCCESS
    KV-->>B: DOCUMENT_EXISTS or another timing-dependent status
    B->>KV: GET by same ID
    KV-->>B: Order created by A
    Note over A,B: Fingerprint matches -> replay
~~~

This is the typical case—it does **not** guarantee B always receives duplicate immediately. If a SyncWrite is pending, a caller may encounter `DurableWriteInProgressException`, a timeout, an ambiguous error, or an unreadable state. Concurrency tests must verify the **final state**, while recording intermediate outcomes.

### 18.1. Why a Lock Inside One Pod Is Insufficient

~~~java
// Cannot coordinate requests arriving at pod B:
synchronized (this) {
    // protects only a single JVM instance
}
~~~

Idempotency via `insert` on a deterministic key is a **database-side** property that works across multiple application instances. When a command spans multiple documents atomically, a single-key insert does not replace transactions.

### 18.2. What Tests Must Verify

- Same tenant, key, and payload → same key/document ID.
- Never create two documents for the same ID/command.
- Replay does not alter `createdAt`.
- A different payload with the same key never follows "last write wins."
- Pending/ambiguous outcomes are flagged for verification and never retried with a different ID.
- If the backend fails, never return a fake 201.

## 19. Unit Testing the Identity Algorithm Without Couchbase

Verify the pure Java logic first. A test that needs neither Spring Boot nor a server catches normalization/key-derivation bugs before moving to complex concurrency scenarios.

~~~java
package com.example.order;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderIdentityTest {

    @Test
    void sameKeyAndCanonicalPayloadHaveSameIdentity() {
        String key = "checkout-20261125-a1b2c3";

        var first = OrderIdentity.of(
            "lab1", key,
            new CreateOrderRequest("cus001", "book001", 2)
        );
        var retry = OrderIdentity.of(
            "LAB1", key,
            new CreateOrderRequest("CUS001", "BOOK001", 2)
        );

        assertEquals(first.orderId(), retry.orderId());
        assertEquals(first.fingerprint(), retry.fingerprint());
        assertEquals("LAB1", first.tenantId());
    }

    @Test
    void sameKeyDifferentPayloadRetainsIdButChangesFingerprint() {
        String key = "checkout-20261125-a1b2c3";
        var original = OrderIdentity.of(
            "LAB1", key,
            new CreateOrderRequest("CUS001", "BOOK001", 2)
        );
        var altered = OrderIdentity.of(
            "LAB1", key,
            new CreateOrderRequest("CUS001", "BOOK001", 5)
        );

        assertEquals(original.orderId(), altered.orderId());
        assertNotEquals(
            original.fingerprint(), altered.fingerprint());
    }

    @Test
    void differentKeysAndTenantsHaveDifferentIds() {
        var body = new CreateOrderRequest(
            "CUS001", "BOOK001", 2
        );

        var one = OrderIdentity.of(
            "LAB1", "checkout-key-00001", body);
        var anotherKey = OrderIdentity.of(
            "LAB1", "checkout-key-00002", body);
        var anotherTenant = OrderIdentity.of(
            "LAB2", "checkout-key-00001", body);

        assertNotEquals(one.orderId(), anotherKey.orderId());
        assertNotEquals(one.orderId(), anotherTenant.orderId());
    }

    @Test
    void invalidKeyIsRejectedBeforeDatabaseCall() {
        assertThrows(IllegalArgumentException.class, () ->
            OrderIdentity.of(
                "LAB1", "bad key with spaces",
                new CreateOrderRequest("CUS001", "BOOK001", 2)
            )
        );
    }
}
~~~

**Expectation:** this entire suite runs without Couchbase. It proves **determinism of the key/fingerprint functions**, not atomic `insert`, Spring Data mapping, or server timeout behavior.

### 19.1. Expanding Unit Test Coverage

Add cases for:

- `Idempotency-Key` differing only in letter case → different key (per the case-sensitive contract).
- SKU `"book001"` vs `"BOOK001"` → identical fingerprint (because the lab intentionally normalizes it).
- Different tenant with the same key → different `orderId`.
- `quantity=0`, overly long tenant, empty key, or newline characters → rejected.
- A new fingerprint field in schema version 2 → does not accidentally collide with schema v1.

## 20. Integration Testing Against the Couchbase Lab: Same Key, Same Payload

To verify atomic insert and Spring Data exception mapping, run integration tests **against an authorized lab bucket** with dedicated collection and credentials; never point default CI at production.

~~~java
package com.example.order;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@EnabledIfEnvironmentVariable(named = "RUN_CB_IT", matches = "true")
class OrderIdempotencyIT {
    @Autowired OrderService service;
    @Autowired OrderRepository repository;

    @Test
    void replayReturnsOriginalOrderAndChangedPayloadConflicts() {
        String key = "test-" + UUID.randomUUID();
        var payload = new CreateOrderRequest(
            "CUS001", "BOOK001", 2
        );

        CreateOrderResult created =
            service.create("LAB1", key, payload);
        String id = created.body().orderId();

        try {
            assertTrue(created.newlyCreated());

            CreateOrderResult replay =
                service.create("LAB1", key, payload);

            assertFalse(replay.newlyCreated());
            assertEquals(id, replay.body().orderId());
            assertEquals(
                created.body().createdAt(),
                replay.body().createdAt()
            );

            assertThrows(OrderService.Conflict.class, () ->
                service.create(
                    "LAB1", key,
                    new CreateOrderRequest(
                        "CUS001", "BOOK001", 5
                    )
                )
            );

            OrderDocument original =
                repository.findById(id).orElseThrow();
            assertEquals(2, original.getQuantity());
        } finally {
            // Delete the document only when the test ID is known for certain.
            // If the outcome was ambiguous, preserve evidence for reconciliation
            // before cleanup.
            repository.deleteById(id);
        }
    }
}
~~~

This guide does not execute this test; learners must supply `CB_CONNECTION_STRING`, `CB_USERNAME`, `CB_PASSWORD`, bucket `commerce_lab`/scope `sales`/collection `orders`, and set `RUN_CB_IT=true` in a test environment.

### 20.1. Contract Test for Both REST and Persistence

The test above invokes the service directly: it verifies insert/readback and business decisions. To verify HTTP status codes 201/200/409, add `MockMvc`/`WebTestClient` or run the HTTP request sequence in section 16.

### 20.2. Duplicate Exception Must Be Verified

If the second call throws an exception other than `DocumentExistsException` or `DuplicateKeyException`, the test fails. That is helpful: inspect the **actual Spring Data exception translation** and update `hasCause` for your version rather than silently switching the handler to a catch-all.

### 20.3. A Test Name Does Not Mean "Passed Execution"

A `@Test` block in documentation is **sample code**, not proof of cluster/test execution. Formal conclusions should only be drawn after running against concrete dependency versions and saving test reports.

## 21. Testing Two Truly Competing Commands

Running sequential requests does not verify races when two app instances insert simultaneously. Create concurrent clients **only in the lab**, with bounded load:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

// Assume service and repository are injected.
String key = "parallel-test-" + java.util.UUID.randomUUID();
var payload = new CreateOrderRequest(
    "CUS001", "BOOK001", 2
);
var identity = OrderIdentity.of("LAB1", key, payload);

var executor = Executors.newFixedThreadPool(2);
var start = new CountDownLatch(1);

Callable<Object> call = () -> {
    start.await();
    try {
        return service.create("LAB1", key, payload);
    } catch (RuntimeException error) {
        // Record the full classification for reporting;
        // do not assume every request succeeds.
        return error;
    }
};

try {
    Future<Object> a = executor.submit(call);
    Future<Object> b = executor.submit(call);
    start.countDown();

    Object resultA = a.get(10, TimeUnit.SECONDS);
    Object resultB = b.get(10, TimeUnit.SECONDS);

    // Inspect resultA/resultB and error classes here.
    // Key assertion: the FINAL state for this exact ID
    // cannot contain two documents.
    var stored = repository.findById(
        identity.orderId()).orElseThrow();

    assert stored.getFingerprint()
        .equals(identity.fingerprint());
} finally {
    executor.shutdownNow();
}
~~~

**This snippet illustrates concurrency logic**, not a complete JUnit test. In real tests, use `Assertions.assertEquals` instead of Java's `assert` keyword (which can be disabled), record both outcomes, and clean up after reconciliation.

### 21.1. What Matters More Than Counting HTTP 200s

`Unconfirmed`, timeouts, or pending-write errors can occur depending on timing. The fact that two callers do not both immediately receive 200 **does not prove** the server created duplicates. What matters is:

- Only one document exists per key.
- The final document has the expected fingerprint.
- Any unknown state is persisted for proper retry/reconciliation.
- No external side effects are replayed outside the database.

### 21.2. Do Not Generate Unbounded Test Load

An idempotency concurrency test does not require 10,000 requests/s. Start with two callers, then scale within limits while watching SDK/cluster metrics; avoid overloading the lab and falsely concluding that insert is non-atomic.

## 22. Lab Simulation of Response Loss and Ambiguous Timeouts

A real failure is not merely "a node goes down"; a response can be lost **after commit**.

~~~mermaid
sequenceDiagram
    participant Client as API client
    participant Service as Order service
    participant Data as Couchbase Data Service
    Client->>Service: POST + Idempotency-Key K
    Service->>Data: INSERT orderId(K)
    Data->>Data: Commit document
    Data--xService: Response fails to reach caller
    Service-->>Client: Timeout / unconfirmed state
    Client->>Service: Retry with same K and payload
    Service->>Data: INSERT orderId(K)
    Data-->>Service: Document exists
    Service->>Data: KV get(orderId(K))
    Data-->>Service: Order with matching fingerprint
    Service-->>Client: 200, return original record
~~~

Use only **lab-approved test proxies/fault injection**—never isolate nodes or cut production networks for demonstrations. If simulating via service mocks, explicitly note that it tests only the business state machine and **does not prove the real SDK/server emits `AmbiguousTimeoutException` for a specific fault**.

### 22.1. Cases That Must Be Separated

| Scenario | Correct Interpretation |
|---|---|
| Response lost after commit, readback finds record | Existing record available for reconciliation; replay under the same key |
| Request never dispatched, unambiguous timeout | Can retry in a controlled manner with the same key |
| SyncWrite still pending when caller times out | One KV not-found is insufficient to conclude failure |
| Backend temporarily unreachable after timeout | Return unconfirmed state; never change the ID |
| Not enough replicas for majority | May fail durability; never silently downgrade the level |
| HTTP gateway returns 504 before SDK times out | HTTP timeout does not reliably cancel a KV mutation |

### 22.2. Reconciliation Needs Durable State for Long Workflows

The example `OrderService.Unconfirmed` is returned within the current HTTP request. If the business must continue reconciling automatically after an app crash, you need an **order-state record or durable inbox** with an owner, deadline, retry policy, and alerting. Simply throwing an exception and logging does not guarantee the command will be processed later.

## 23. Pitfall of Reactive Retries Generating IDs Inside Subscription

If an application uses `ReactiveCouchbaseTemplate` or the reactive Couchbase Java SDK, a `Mono` is a publisher that can be subscribed to multiple times. The pattern below is dangerous:

~~~java
// ANTI-PATTERN: every subscription generates a new ID.
Mono<?> unsafe = Mono.defer(() ->
    orders.reactive().insert(
        "order::" + java.util.UUID.randomUUID(),
        json,
        insertOptions()
    )
).retryWhen(reactor.util.retry.Retry.max(3));
~~~

If the first attempt committed and the response was lost, a retry can create a second document. The right design computes a **stable ID outside the publisher** from tenant + Idempotency-Key so every subscription reuses the same ID. Even then, `retryWhen` must not blindly retry every exception because pending/ambiguous outcomes require reconciliation.

### 23.1. A Controlled Alternative

~~~java
String stableId = OrderIdentity.of(
    tenantId, idempotencyKey, request
).orderId();

Mono<?> controlled = orders.reactive().insert(
    stableId, json, insertOptions()
).retryWhen(
    reactor.util.retry.Retry.backoff(
        2, java.time.Duration.ofMillis(150)
    ).filter(error ->
        error instanceof
        com.couchbase.client.core.error.UnambiguousTimeoutException
    )
);
~~~

This snippet is an **illustrative reactive Java SDK example**, assuming `orders`, `json`, `insertOptions`, and inputs are properly declared/imported. In production, coordinate total deadlines, cancellation, duplicate handling, error translation, and business reconciliation.

### 23.2. `Mono.timeout` Is Not Equivalent to Rollback

A `Mono.timeout` or cancelled HTTP request causes the caller to stop waiting while the server may already have received and committed the mutation. **Cancellation does not automatically guarantee no side effects occurred.**

## 24. TTL and Document Deletion Can Break Idempotency

This exercise keeps `OrderDocument` without TTL. Suppose a team tries to "keep data light" by enabling a 24-hour TTL:

~~~text
T0: Create orderId(K), server returns 201.
T1: TTL expires, document is deleted.
T2: Client/gateway resends K very late.
T3: INSERT orderId(K) succeeds again.
T4: Old business command may be re-executed.
~~~

TTL is not an idempotency policy. A common production design retains the **order record** long-term per retention rules and, if a separate marker is used, keeps the **idempotency record** for at least the maximum possible replay window.

### 24.1. Soft Delete vs. Physical Delete

If a user cancels an order, you can transition `status=CANCELLED` instead of deleting permanently so the same key continues pointing to the processed command. When GDPR/retention mandates physical deletion, evaluate replay consequences and design a tombstone or deduplication ledger aligned with data policies.

### 24.2. Reusing Keys After Expiration

If the business declares "an idempotency key is valid for 24 hours," semantics may change once that period passes. Define this explicitly: retain records long enough so real network retries or queued messages cannot accidentally create duplicate orders. Never set a TTL shorter than the network/gateway retry window.

## 25. What Does Durability Protect in This Exercise?

A default `insert` may return success without waiting for synchronous durability if the bucket minimum does not require stricter guarantees. To ensure a confirmed order can survive a Data node loss when supported by topology, choose `MAJORITY` or a persistence level matching your RPO:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

// With CouchbaseTemplate and a supporting cluster:
OrderDocument inserted = template
    .insertById(OrderDocument.class)
    .withDurability(DurabilityLevel.MAJORITY)
    .one(candidate);
~~~

**Preconditions:** bucket type, number of Data nodes/replicas, disk/network health, minimum durability, and fallback policy must support the requested level. One Data node with 0 replicas cannot protect data if that sole node is completely lost, even though majority is technically 1/1.

| Question | Mechanism |
|---|---|
| Can two documents share the same ID? | KV `insert` create-only |
| Does an HTTP retry of the same command create a different ID? | Deterministic ID + Idempotency-Key |
| Is the same key with a different payload blocked? | Fingerprint + conflict |
| How many copies/persistence acks before write succeeds? | Durability level + bucket policy |
| Does read-by-ID see the new record right after commit? | KV get from Data Service |
| Is a SQL++ query by status fresh enough? | GSI/DCP and query scan consistency |
| Do two concurrent updates overwrite each other improperly? | CAS/`@Version` |
| Is data preserved if the whole cluster is lost? | Backup/DR beyond single-mutation scope |

Never raise durability to fix a `409 Conflict`; never use `REQUEST_PLUS` as a substitute for idempotency.

## 26. Case Study A — Double-Click When the Client Generates a New Key Each Time

**Context:** The frontend generates `Idempotency-Key: UUID.randomUUID()` **directly inside the HTTP send function**. The user clicks twice rapidly.

~~~text
Click 1 -> key K1 -> order::LAB1::SHA256(K1)
Click 2 -> key K2 -> order::LAB1::SHA256(K2)

Two distinct IDs -> two valid new commands under the contract.
~~~

**Mistake:** blaming `CouchbaseTemplate.insertById` because two orders were created.

**Redesign:** generate the key when starting **a checkout session/command**, persist it across double-clicks, offline retries, and gateway timeouts; only generate a new key when the user intentionally starts a fresh order. Disabling the button while waiting is helpful UX, but it **does not replace** idempotency across multiple pods, flaky networks, or browser reloads.

**Assertion:** two HTTP attempts for the same checkout keep the same key; the backend holds only one document ID.

## 27. Case Study B — One Key Reused for Two Different Carts

**Context:** The client keeps the key from a previous checkout, changes `sku`/`quantity`, and submits again.

~~~text
Tenant: LAB1, Key: K
Request 1: sku=BOOK001, quantity=2
Request 2: sku=BOOK001, quantity=5
~~~

Both requests yield the same `orderId` but **different fingerprints**.

**Correct behavior:** request 1 creates the record; request 2 reads the record after the duplicate error and returns `409 ORDER_KEY_CONFLICT` without overwriting `quantity=2`.

**Mistake:** using `upsert` or checking only order ID without checking fingerprint, allowing request 2 to mutate request 1 or be misclassified as a replay despite different content.

**Lesson:** Idempotency-Key protects command identity; the fingerprint protects **the content bound to that key**.

## 28. Case Study C — Gateway Returns 504 After Couchbase Already Committed

**Context:** Data Service committed the order, but the network dropped the response. The gateway returns 504 to the app, which retries later.

**Possible observations:**

| Retry Attempt | What the App Knows | Action |
|---|---|---|
| `insert` returns `DocumentExists` | Key already exists | KV get + fingerprint; if matching, replay |
| `insert` returns ambiguous timeout | Outcome uncertain | Attempt safe readback, then reconcile if needed |
| `get` finds matching document | Document currently exists | Can return current order per contract |
| `get` does not see document yet | Possibly pending/failover | Do not conclude the prior mutation definitely failed to commit |
| `get` finds different fingerprint | Key already used for another command | Conflict; do not overwrite |

**Common mistake:** response timeout → delete old key → generate new UUID → re-trigger payment. Instead, preserve the key, classify the error, guard side effects, and run a reconciliation workflow.

## 29. Case Study D — Different Tenants Using the Same Idempotency-Key

**Context:** Tenant LAB1 and tenant LAB2 both send key `checkout-20261125-a1b2c3`.

Because the document ID includes the tenant namespace:

~~~text
order::LAB1::<SHA256(K)>
order::LAB2::<SHA256(K)>
~~~

the two commands do not collide. However, merely prefixing the tenant in the ID **does not** replace access control. If a LAB1 user changes the URL to LAB2 and the API does not check the security principal, they can submit or read LAB2 data.

**Remediation:** obtain tenant from the authentication context, enforce RBAC, and verify ownership in the service. If using SQL++ list queries, always include a tenant predicate and matching permissions; avoid `findAll` returning all tenants.

## 30. Complete Test Matrix

| ID | Condition | Input/Variable | Outcome to Verify |
|---|---|---|---|
| T01 | New command | Tenant LAB1, key K1, payload P1 | 201, single document ID created |
| T02 | Sequential replay | Tenant LAB1, key K1, payload P1 | 200, same ID and `createdAt` |
| T03 | Reused key | LAB1, K1, payload P2 | 409, P1 unchanged |
| T04 | Valid new command | LAB1, K2, payload P1 | New ID, not treated as retry |
| T05 | Different tenant | LAB2, K1, payload P1 | Different ID from LAB1 |
| T06 | Intentional normalization | `cus001` vs `CUS001` | Same fingerprint per lab rules |
| T07 | Case-sensitive key | `Key-Abc123` vs `key-Abc123` | Different IDs |
| T08 | Missing header | No `Idempotency-Key` | 400 before mutation |
| T09 | Invalid key | Contains spaces or too long | 400 before mutation |
| T10 | Invalid quantity | `0` or over 1000 | 400 before mutation |
| T11 | Two concurrent callers | Same K/P | One final document; no overwrite |
| T12 | Concurrency, differing payloads | Same K, P1/P2 | One payload wins insert; other gets conflict/pending handled |
| T13 | SDK response lost post-commit | Lab fault proxy | Retry with same key creates no duplicate |
| T14 | Pending SyncWrite/ambiguous | Lab fault injection | Single not-found not treated as rollback |
| T15 | Index lag | KV record exists, SQL++ `NOT_BOUNDED` misses it | Reconcile via KV by ID |
| T16 | App restart | K/P retained across restart | Replay still returns same document |
| T17 | Retention | Delete/expire record in lab | Document replay risk after retention |
| T18 | Authorization | LAB1 user accesses LAB2 | Rejected once security is wired |
| T19 | Durability | Cluster with proper replicas | Requested/effective level and p99 recorded |
| T20 | External side effect | Mock payment/idempotent consumer | One business command does not duplicate charges/events |

### 30.1. Items T11/T12 Do Not Require Every Caller to Get 200 Immediately

Under contention or pending SyncWrites, one caller may encounter a temporary error. Acceptance criteria should verify **no duplicate records or corrupted payloads** and **unknown outcomes are reconciled**, rather than forcing every attempt to return HTTP success within an impossible deadline.

### 30.2. Only Run T13/T14 in Approved Environments

Never block networks or trigger hard failovers in production for learning. If using a proxy to simulate response loss, document that it simulates only **the lost-response window** and does not reproduce every detail of real server failover.

## 31. Security, Observability, and Operations

### 31.1. Securing Idempotency-Keys and Document Keys

- Never use email, phone number, access token, password, or raw payment data as the document ID.
- Callers should generate `Idempotency-Key` values with sufficient entropy, bounded length, and safe characters.
- SHA-256 hides the raw key in the document ID, but it is **not encryption/HMAC**; low-entropy keys can still be guessed.
- Scope tenants in keys and bind authorization to the authenticated principal.
- Apply rate/concurrency limits per tenant/client to prevent flooding millions of keys and documents.
- Do not log raw keys, full fingerprints, or request bodies containing PII unless policy permits and fields are redacted.
- Enforce environment-appropriate TLS and secret storage; never use admin credentials for the runtime app.

### 31.2. Sample Logging/Tracing

~~~text
timestamp=2026-11-25T03:10:00Z
service=order-api
operation=CREATE_ORDER
tenant=LAB1
keyHashPrefix=redacted
documentIdHash=redacted
attemptId=req-98765
decision=REPLAY_MATCH
httpStatus=200
databasePath=KV_INSERT_THEN_KV_GET
durationMs=...
retryClassification=DUPLICATE
~~~

This is a suggested schema; the SDK does not emit all of these fields automatically. Each HTTP attempt can have a distinct correlation ID while keeping the stable business/deduplication ID intact.

### 31.3. Recommended Metrics

| Metric/SLI | Purpose |
|---|---|
| `order_create_new_total` | Count of newly created commands |
| `order_replay_match_total` | Count of recognized valid retries |
| `order_key_conflict_total` | Key reused with a different fingerprint |
| `order_unconfirmed_total` | Unknown outcomes requiring reconciliation |
| `order_reconciliation_open` | Open unresolved backlog |
| KV insert/find p95, p99 | Data Service latency |
| SDK retries/timeouts | Network/cluster health |
| HTTP 201/200/409/503 | API contract and user impact |
| Duplicate payment/event count | Correctness of business side effects |

These metric names are **application-level suggestions**, not built-in Couchbase Server defaults. Do not measure business duplicates solely via `DocumentExistsException`, because response loss and replays produce multiple outcome types.

### 31.4. Operational Boundaries When 503 Rates Spike

If ambiguous outcomes increase:

1. Check cluster/node/replica health and timeouts across HTTP, gateway, and SDK.
2. Verify whether bucket minimum durability or fallback settings changed.
3. Bound retries/backoff to prevent retry storms.
4. Ensure all commands awaiting reconciliation retain stable IDs and fingerprints.
5. Never downgrade `MAJORITY` to `NONE` just to "silence endpoint errors" without evaluating RPO.
6. Escalate to DBA/SRE when replication/persistence fails to meet requirements.
7. Verify business outcomes after an incident rather than only checking that error rates dropped.

## 32. Extensions with Stronger Business Constraints

### 32.1. Independent Unique Order Number

`orderId` is the Couchbase document key, while a customer-facing order number might look like `ORD-2026-000123`. If order numbers come from a separate sequence/counter, guard uniqueness/atomicity and retries; **never assume a UUID or hash key produces sequential numbers**.

### 32.2. Inventory Reservation

Inserting an order does not simultaneously deduct inventory. To guarantee no overselling, use CAS or transactions for inventory or an idempotent reservation workflow. Two separate KV writes both using `PERSIST_TO_MAJORITY` do not automatically provide multi-document atomicity.

### 32.3. Payments and Outbox

If `POST /orders` also charges payment, that external action sits outside Couchbase's transaction boundary. Pass an idempotency key to the payment gateway and reconcile gateway references. When publishing events, consider the outbox/inbox pattern, idempotent consumers, and durable retries—never re-send emails or re-charge merely due to an HTTP timeout.

### 32.4. Cross-Region Recovery

Durability and intra-cluster replicas are not backup/DR. If an entire cluster or site is lost, you need backup/restore, cross-cluster replication with appropriate semantics, and measured RPO/RTO. Hashing an idempotency key only recomputes identity; it **cannot restore lost documents**.

### 32.5. When Command Records Must Be Separate from Order Documents

Some systems prefer visible document keys not to depend on `Idempotency-Key`. In that case, you can store:

~~~text
idempotency::<tenant>::<hash(key)> -> orderId, fingerprint, status
order::<ULID/UUID>                 -> order body
~~~

However, **two documents require atomicity/coordination** so no marker exists pointing to an uncreated order. Consider Couchbase Transactions when available, alongside recovery/reconciliation. This exercise chooses **a single document ID derived from the key** to reduce atomicity complexity and highlight insert-only behavior.

## 33. Self-Practice Exercises

### Exercise A — Key Design

Design a document key so two tenants can use the same `Idempotency-Key` without colliding. Why should email/phone never be embedded in the key?

### Exercise B — Fingerprint

Given the same key and a payload with a different `quantity`: should you create a new order, return a replay, or return conflict? Why hash canonical content instead of raw JSON text?

### Exercise C — Check-Then-Write

Two pods both read `existsById=false`. Why is there a race condition? Replace it with the exact KV operation and describe the expected outcomes.

### Exercise D — Same Payload, Different Keys

A user intentionally buys the same product in the same quantity twice. Why should two different keys still create two valid orders?

### Exercise E — Version/CAS

What does `@Version` help with when updating order status? Does it prevent duplicate creation like `insert`? Does it turn writes into majority persistence?

### Exercise F — Exception Translation

Spring Data Template throws a `DataAccessException` wrapping `DocumentExistsException`. How do you classify it without treating TLS or permission errors as duplicates?

### Exercise G — Ambiguous Timeout

The SDK times out after the request reached the server. A single KV get returns not-found. Can you conclude the write did not commit? Outline the handling state machine.

### Exercise H — Two Concurrent Callers

Design a concurrency test for both matching and mismatched payloads under the same key. What assertions must hold on the **final database state**?

### Exercise I — Retention

If an order document is physically deleted after one day, what can a late retry with the same key cause? Describe protections aligned with retention/idempotency contracts.

### Exercise J — Reactive Retry

Why is `Mono.defer(() -> insert(randomUUID(), body))` + `retryWhen` dangerous? Compute the document ID before creating the publisher and select proper retry classification.

### Exercise K — GSI Freshness

KV `findById` returns the order, while `NOT_BOUNDED` SQL++ does not see it yet. Is this a durability failure? Choose the right read operation for reconciliation.

### Exercise L — Saga

If the order insert succeeds but the payment gateway times out, should you retry the charge with a new key? Design an order/payment reconciliation step referencing the same operation ID.

### Exercise M — Multi-Tenant Security

Tenants LAB1 and LAB2 can use the same key; should a LAB1 user be allowed to GET a LAB2 order if they know its ID? Where must checks be added?

### Exercise N — Business Acceptance

Write an acceptance rubric covering 201/200/409/503, invalid headers, concurrent requests, failover, and controlling external side effects.

## 34. Acceptance Checklist

- [ ] Separate lab bucket/scope/collection exists, isolated from production data.
- [ ] Spring Boot/Java SDK versions are compatible under the BOM.
- [ ] Credentials, TLS, and runtime RBAC are properly configured.
- [ ] `Idempotency-Key` is required and generated once **per business command**.
- [ ] Idempotency key remains identical across HTTP retries, double-clicks, and app restarts.
- [ ] Key enforces length/character limits and adequate entropy per threat model.
- [ ] `orderId` is derived from tenant + `hash(key)` without raw PII.
- [ ] `fingerprint` is hashed from a versioned canonical business payload.
- [ ] Same key/payload → same ID/fingerprint; same key/different payload → conflict.
- [ ] Creation uses **`insertById`**, not check-then-upsert.
- [ ] Duplicates are read back via **KV `findById`**, not stale SQL++.
- [ ] Replay returns the original/current record without executing a second insert.
- [ ] HTTP returns 201 for new, 200 for replay, 409 for mismatch, and 503 for unconfirmed per contract.
- [ ] Ambiguous timeouts are never conflated with unambiguous timeouts or duplicates.
- [ ] No new ID is generated while a write outcome remains unverified.
- [ ] A reconciliation policy with clear ownership exists when workflows span beyond one HTTP request.
- [ ] If using SyncWrites, bucket replicas/topology satisfy the durability level.
- [ ] TTL is not enabled arbitrarily in ways that allow old keys to be reused.
- [ ] Unit tests cover identity/fingerprint, and integration tests cover create/replay/conflict.
- [ ] Concurrency tests verify the **final database state**, not only HTTP status codes.
- [ ] `upsert`, local locks, or GSI indexes are never used in place of create-only atomicity.
- [ ] CAS is used for post-creation updates; transactions are used across multiple documents when needed.
- [ ] Payment/event delivery implements separate idempotency/reconciliation.
- [ ] Tenant authentication/authorization prevents cross-tenant access.
- [ ] Metrics/logs avoid leaking keys/PII while retaining correlation for investigation.
- [ ] Backup/DR and retention align with order RPO/RTO.

## 35. Summary

**An order-creation request is processed idempotently when the system gives the business command a stable identity—not merely because the database has UUIDs or replicas.** This exercise uses `tenant + Idempotency-Key` to derive a deterministic `OrderDocument.id` and uses `CouchbaseTemplate.insertById` to enforce create-only semantics on a key. `OrderRepository.findById` provides KV readback on duplicates or when reconciling unknown outcomes.

**The fingerprint is the mandatory second layer:** the same key and canonical payload must return the existing order, while the same key with a different payload must be rejected. `@Version`/CAS supports conditional updates afterward but does not replace create-only insert; durability protects committed mutations but does not make HTTP requests idempotent; SQL++ scan consistency waits for indexes but does not replace KV readback by ID.

When encountering an ambiguous timeout, do not assume "it failed." Keep the key, inspect the existing record, bound retries, and reconcile until a business outcome is confirmed. Systems involving inventory, payments, event buses, or multiple clusters must extend this pattern with transactions/workflows, outboxes, idempotency, and DR. **At-most-one order document per key does not automatically mean exactly-once execution for all side effects.**

## Official References

1. [Spring Data Couchbase — Template and Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): fluent `insertById`, `replaceById`, and durability options.
2. [Spring Data Couchbase — Repository](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): ID-based CRUD, mapping, and query derivation.
3. [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, `@Version`, and CAS.
4. [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): `@Scope`, `@Collection`, and keyspace.
5. [Spring Boot — Couchbase Auto-Configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html): `spring.couchbase.*` and bucket name.
6. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `insert`, `replace`, document IDs, mutation options, CAS.
7. [Couchbase Java SDK — Error Handling](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): ambiguous/unambiguous timeouts, retries, and idempotence.
8. [Couchbase Server — Durability](https://docs.couchbase.com/server/current/learn/data/durability.html): synchronous durability, majority, persistence, and failure behavior.
9. [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): query/index consistency; distinguishing from KV.
10. [Spring Data Couchbase — API Reference](https://docs.spring.io/spring-data/couchbase/reference/): API reference by version.

**Lesson limitation:** code and test snippets are instructional materials; they have not been built, run as integration tests, or executed against a real Couchbase cluster during authoring. Verify Spring Data/SDK/Server versions, transaction semantics, exception translation, and security before applying them in environments with real data. Specialized Content QA belongs to a separate STEP 6 phase.
