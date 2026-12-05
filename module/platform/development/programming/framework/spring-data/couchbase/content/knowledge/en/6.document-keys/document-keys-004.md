# Generating Keys with UUIDs or Business Attributes in Spring Data Couchbase

## 1. The Problem: Where Does a Document ID Come From?

In Couchbase, every document has a **document ID** used for key-value (KV) operations such as get, insert, replace, and remove. The ID must be unique within the **collection** containing the document. With Spring Data Couchbase, the property annotated with `@Id` maps to this ID; repositories can read directly via `findById(id)` when the application already knows the key.

When building the access layer, there are two common identity sources:

- **System-generated UUID**: produces a stable technical value with minimal coupling to business attributes. For example, `order::acme::cf54fb9b-9cfa-4ab1-81b9-7a025cd53b10`.
- **Business attribute**: uses an existing, sufficiently stable code, such as `currency::VND` or `product::acme::SKU-001`.

This choice directly affects how you **create**, **read back**, **handle retries**, **enforce uniqueness**, and **update business data**. A UUID lets an entity keep its ID when data changes; a business attribute lets you compute the ID directly from a code the API already knows. Both require clear uniqueness scope conventions and proper write semantics.

> **Goal:** determine which fields may serve as long-lived identifiers, how to generate IDs exactly once, and how to map them with `@Id`, repositories, KV APIs, and SQL++ queries in a Spring Data Couchbase application.

## 2. General Principles Before Choosing a Key Source

Regardless of whether a key originates from a UUID or a business attribute, it should satisfy the following:

| Criterion | Meaning | Example |
| --- | --- | --- |
| Unique within the collection | Two distinct entities must not share a document ID | `order::acme::<uuid>` |
| Stable | Editing name, email, or status does not change the ID | Do not put `status` into an order key |
| Retrievable | Read APIs know the ID or have a lookup path for it | `findById` when ID is known; SQL++ when only email is known |
| Clearly scoped | Distinguishes document types and tenants in a shared collection | `product::acme::SKU-001` |
| Consistently normalized | The same identifier produces the same key string | Uppercase SKU per contract |
| No exposure of sensitive data | IDs may appear in logs, traces, URLs, and ops tools | Do not embed emails/phone numbers directly |
| Bounded length | Couchbase caps document IDs at 250 bytes | Check UTF-8 length and reject oversized keys |

In the examples, `order` and `product` are **type prefixes**; `acme` is a tenant namespace. These are application conventions, not scopes or collections automatically created by Couchbase. The same ID can exist in **two different collections**, whereas within a single collection only one document can currently exist with that ID.

Do not treat the document key as an authorization mechanism: before building a key containing `tenantId`, the service must verify that the caller is permitted to access that tenant.

## 3. Generating Keys with UUIDs

A UUID (*Universally Unique Identifier*) is a 128-bit identifier. Generating a UUID fits when the application lacks a reliable business code, or when an entity must retain its identity even as business attributes change.

A version 4 UUID typically renders as a 36-character string:

```text
cf54fb9b-9cfa-4ab1-81b9-7a025cd53b10
```

In Java, `UUID.randomUUID()` generates a random UUID (version 4). The probability of two independent IDs colliding accidentally is vanishingly small when the random source works properly, yet a UUID **does not replace an existence-checked write operation** and is not an absolute proof that collisions can never occur.

### 3.1. When Is a UUID a Good Choice?

- A customer can change their email, phone number, or display code.
- Each order, payment attempt, history record, or event is a new entity.
- IDs are issued across multiple application instances without wanting to depend on a centralized counter.
- The system needs to return stable IDs for services, events, and reference links.
- Third-party business codes may be missing, duplicated, changed, or reused.

For example, two orders placed by the same customer are two separate purchases and must carry two distinct UUIDs:

```text
order::acme::cf54fb9b-9cfa-4ab1-81b9-7a025cd53b10
order::acme::d21ed76d-6a48-4faf-9151-f7b394e6a35f
```

The `customerId` field of both orders can be identical, because the customer is not the unique identifier for an **order**.

### 3.2. Issue the ID Once, Retain It Throughout the Lifecycle

A safe order-creation flow must distinguish **an order creation request** from **each retry execution of that request**:

```mermaid
flowchart TD
    A["Receive create-order request"] --> B["Check if request already has an idempotency record?"]
    B -->|Yes| C["Retrieve existing orderId / corresponding result"]
    B -->|No| D["Issue a new orderId once"]
    D --> E["Persist requestId → orderId mapping with proper mechanism"]
    E --> F["Create document with stable key"]
    C --> F
    F --> G{"Does insert already exist?"}
    G -->|No| H["Created successfully"]
    G -->|Yes| I["Verify whether this is a valid retry or a conflict"]
```

If a request times out after the document has already been written, the following code is **not idempotent** when re-executing the method:

```java
public String createOrderWithoutIdempotency(String tenantId) {
    UUID orderId = UUID.randomUUID();
    String key = "order::" + tenantId + "::" + orderId;
    // Every retry generates a different ID.
    return key;
}
```

To handle retries, the caller or orchestration layer must retain a previously issued `orderId`, or use a fixed `requestId`/idempotency key with a mechanism that stores and checks the request-to-result mapping. Do **not** simply put `customerId` alone into the key: a customer can validly place multiple orders.

### 3.3. Are Time-Ordered UUIDs Necessary?

Beyond UUID v4, many systems consider UUID v7 or ULID so IDs carry time information and sort neatly by encoding convention. They can be useful when the application wants IDs that tend to increase with time.

However, choosing UUID v7/ULID **does not automatically make Couchbase time-based queries faster**: Couchbase distributes documents by key; to find or paginate the newest orders, you still need a timestamp field in the body, SQL++ predicates, and an appropriate index. Only adopt a new ID format when the entire system and its libraries adhere to one shared ID generation and representation contract.

## 4. Generating Keys from Business Attributes

A **business key** comes from a value that already has meaning in the application domain, such as an ISO currency code, a class code guaranteed immutable, or a stable product code.

```text
currency::VND
currency::USD
product::acme::SKU-001
course::acme::JAVA-101
```

The main advantage is that the application **already knows the key when it knows the business code**. For example, an API fetching a product by `tenantId` and `sku` can build `product::<tenantId>::<sku>` and call KV `findById`. There is no need to run SQL++ just to look up a product's UUID.

### 4.1. Conditions for Using a Business Attribute as an ID

Use a business code as a document ID only when you can answer confidently:

1. **What is its uniqueness scope?** `SKU-001` can exist in two tenants. If sharing a collection, you need a tenant namespace or an equivalent collection-isolation policy.
2. **Is it immutable?** Can the code change due to business processes, naming-standard changes, or external system integrations?
3. **Can it be reused?** After deleting a product, can its SKU ever be assigned to another product?
4. **Is it always available on reads?** Do read APIs normally receive this code, or only an email, display name, or filters?
5. **How is it normalized?** Is the code sensitive to casing, whitespace, Unicode characters, or delimiter characters?
6. **Does it expose sensitive information?** Never put personal data or secrets into keys that are prone to being logged.

**Good example:** the `VND` code from a standard currency catalog, which is stable and routinely present on lookups.

**Example requiring caution:** a customer's email. Emails can change, be entered in different casing, contain personal data, and are not necessarily unique forever. Use a technical ID for the customer, store the email in the body, and design lookup and uniqueness enforcement separately.

**Risky example:** product SKU. Some businesses guarantee SKUs never change, while others allow editing SKUs. You cannot decide from the field name `sku`; you must rely on the **actual business contract**.

### 4.2. Keys from Multiple Business Attributes

When a single attribute is not unique but a combination of attributes is, you can form a string-based composite key:

```text
progress::acme::learner-17::course-42
balance::acme::warehouse-hcm::SKU-001
```

Here each component must be stable and delimited/escaped unambiguously. The following two variants are **two different keys** even if they might describe the same entity when the application skips normalization:

```text
product::acme::SKU-001
product::acme::sku-001
```

Be cautious about putting warehouse, store, status, or external codes into composite keys. If business rules allow moving a product from one warehouse to another while treating it as the same record, `warehouseId` should not be an immutable ID component for that record. Conversely, for a model with **one current balance per warehouse–product pair**, `warehouseId + productId` is a sound identifying combination.

## 5. Direct Comparison: UUID vs. Business Key

| Criterion | UUID | Business Attribute |
| --- | --- | --- |
| ID source | System-generated | Existing business data |
| Example | `order::acme::<uuid>` | `product::acme::SKU-001` |
| On creation | Issue a UUID once and retain it | Validate and normalize the code |
| On KV read | Must know the UUID | Can compute directly from the known code |
| When business code changes | ID usually stays unchanged | May have to migrate the document to a new ID |
| On retry | Must reuse the UUID or idempotency key | Key can be recomputed, but replay control is still needed |
| Business-rule duplicate prevention | Needs a separate mechanism for unique email/SKU | Key arbitrates contention on the same code, if scoped right |
| Multi-tenant scoping | Prefix/namespace as needed | Prefix/namespace is usually critical |
| ID predictability | UUID v4 is harder to guess than sequential codes | Codes may be guessable; authorization is still mandatory |
| Main drawback | Requires ID lookup when only external attributes are known | Depends on immutability and code reuse policy |

You can **combine both**: `order::acme::<uuid>` is a key combining a prefix/namespace with a UUID, and `progress::acme::<learnerUuid>::<courseUuid>` is a key combining two surrogate identifiers. "UUID or business?" refers only to **the source of the identifying segment**; it does not forbid prefixes and namespaces.

## 6. Writing a KeyFactory for Both Approaches in Java

A single place for constructing keys ensures services, repositories, APIs, and background jobs follow the same rule. This example intentionally requires tenant and SKU to already be normalized; if the application accepts other forms, normalize at the input boundary and verify that two distinct valid codes never collapse into one.

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;

public final class DocumentKeys {
    private static final int MAX_KEY_BYTES = 250;

    private static final Pattern TENANT =
            Pattern.compile("[a-z0-9][a-z0-9-]{0,39}");
    private static final Pattern SKU =
            Pattern.compile("[A-Z0-9][A-Z0-9._-]{0,63}");

    private DocumentKeys() {}

    // UUID issued once in the creation use case.
    public static String order(String tenantId, UUID orderId) {
        Objects.requireNonNull(orderId, "orderId");
        String value = "order::" + tenant(tenantId) + "::" + orderId;
        return checkLength(value);
    }

    // Business attribute: SKU guaranteed immutable by the system.
    public static String productBySku(String tenantId, String sku) {
        Objects.requireNonNull(sku, "sku");
        if (!SKU.matcher(sku).matches()) {
            throw new IllegalArgumentException("SKU is unnormalized or invalid");
        }
        String value = "product::" + tenant(tenantId) + "::" + sku;
        return checkLength(value);
    }

    private static String tenant(String value) {
        Objects.requireNonNull(value, "tenantId");
        if (!TENANT.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid tenantId");
        }
        return value;
    }

    private static String checkLength(String value) {
        int bytes = value.getBytes(StandardCharsets.UTF_8).length;
        if (bytes > MAX_KEY_BYTES) {
            throw new IllegalArgumentException("Document ID exceeds 250 bytes");
        }
        return value;
    }
}
```

Usage:

```java
UUID id = UUID.randomUUID(); // Issued once for an entity.
String orderKey = DocumentKeys.order("acme", id);

String productKey = DocumentKeys.productBySku("acme", "SKU-001");

// Once the key is issued at creation, subsequent reads/writes reuse the same UUID.
String sameOrderKey = DocumentKeys.order("acme", id);
assert orderKey.equals(sameOrderKey);
```

Points to remember:

- Do not call `UUID.randomUUID()` inside `order(tenantId, orderId)`, because a shared key factory must be **pure and deterministic** for a given set of inputs.
- If the API does not yet have `orderId`, decide **where it is generated and persisted** at the use-case layer.
- Do not turn an SKU into an ID by arbitrarily stripping whitespace or special characters; doing so can collapse two distinct codes into one.
- For non-ASCII characters, use unambiguous encoding/escaping and always check the length in **UTF-8 bytes** of the full document ID.
- A prefix such as `product::` does not automatically create a `products` collection; bucket/scope/collection configuration remains separate.

## 7. Spring Data Couchbase: `@Id` Receives the Constructed Key

Assume the application has configured the repository for the exact bucket/scope/collection storing orders. The entity has a string ID, while the UUID and business attributes are kept in the body for convenient querying or display.

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class OrderDocument {
    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String orderId;

    @Field
    private String customerId;

    @Field
    private String externalOrderCode;

    @Field
    private Instant createdAt;

    @Version
    private Long version;

    protected OrderDocument() {}

    public OrderDocument(String id, String tenantId, String orderId,
                         String customerId, String externalOrderCode) {
        this.id = id;
        this.tenantId = tenantId;
        this.orderId = orderId;
        this.customerId = customerId;
        this.externalOrderCode = externalOrderCode;
        this.createdAt = Instant.now();
    }

    public String getId() {
        return id;
    }
}
```

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

The service takes the issued UUID and builds the ID according to one convention:

```java
import java.util.Optional;
import java.util.UUID;

public class OrderService {
    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    // orderId is issued at the business boundary and retained across retries.
    public OrderDocument create(String authorizedTenantId, UUID orderId,
                                String customerId, String externalOrderCode) {
        String key = DocumentKeys.order(authorizedTenantId, orderId);
        OrderDocument order = new OrderDocument(
                key, authorizedTenantId, orderId.toString(),
                customerId, externalOrderCode);
        return orders.save(order);
    }

    public Optional<OrderDocument> findById(String authorizedTenantId,
                                            UUID orderId) {
        return orders.findById(
                DocumentKeys.order(authorizedTenantId, orderId));
    }
}
```

In this example, `authorizedTenantId` is assumed to have already been verified from the authenticated context. `@Id` is the document ID; **do not assume a JSON `id` field exists in the body**. If you need the ID in SQL++, use `META(alias).id` or store a dedicated business attribute.

The snippet uses `save` to illustrate entity and repository mapping. **Do not assume `save` always carries insert-if-absent semantics.** When two requests with the same key attempt creation concurrently, you need an existence-checked insert operation and conflict handling (Section 8). `@Version` supports CAS-based version control in appropriate Spring Data operations, but it does not replace uniqueness checks on creation.

### 7.1. Using a Business Key with Spring Data

A product document can use its normalized, immutable SKU directly as part of the ID:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class ProductDocument {
    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String sku;

    @Field
    private String displayName;

    protected ProductDocument() {}

    public ProductDocument(String tenantId, String sku, String displayName) {
        this.id = DocumentKeys.productBySku(tenantId, sku);
        this.tenantId = tenantId;
        this.sku = sku;
        this.displayName = displayName;
    }

    public String getId() {
        return id;
    }
}
```

Reading with the repository when `tenantId` and `sku` are known:

```java
String key = DocumentKeys.productBySku("acme", "SKU-001");
var product = productRepository.findById(key);
```

Here `productRepository` represents a correspondingly configured `CouchbaseRepository<ProductDocument, String>`. If business rules allow changing an SKU, this model requires a key migration plan; a more resilient approach is usually `product::<tenant>::<productUuid>` while keeping SKU in the body.

## 8. Safe Creation: UUIDs Do Not Replace `insert-if-absent`

With either key source, **duplicate IDs on creation** must be handled explicitly.

The Couchbase Java SDK provides KV `insert(key, value)`: the insert succeeds only if the document ID does not yet exist in the selected collection. If the ID already exists, the SDK throws `DocumentExistsException`.

```java
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public void insertOrderIfAbsent(Collection collection, String key,
                                String tenantId, String orderId) {
    JsonObject body = JsonObject.create()
            .put("tenantId", tenantId)
            .put("orderId", orderId)
            .put("docType", "order");

    try {
        collection.insert(key, body);
    } catch (DocumentExistsException e) {
        throw new IllegalStateException("Document ID already exists: " + key, e);
    }
}
```

This is a **standalone SDK-level example** demonstrating write semantics; if the application mixes the SDK and Spring Data for the same entity, keep the body structure and mapping metadata consistent. Do not assume this minimal body can be read by every repository without the corresponding configuration/fields.

Do not use an `existsById(key)` → `save(document)` flow to enforce a single creator: two concurrent requests can both observe that the document does not exist before either writes. `upsert` is also inappropriate when the goal is to **prevent overwriting an existing key**.

### 8.1. Guarding Against UUID Collisions and Duplicate Requests

Random UUID v4 collisions are extremely unlikely. Still, the system must:

- Prevent overwrites on create-new flows using an existence-checked insert.
- Handle duplicate-ID errors explicitly, whether caused by an ID generation bug, misconfiguration, or a retried request.
- For flows requiring idempotency, determine a stable `requestId` and check previously executed results; generate a new UUID only when you know for certain this is **a new entity**.

**Do not treat the same ID as meaning the same business request.** If two requests intentionally carry the same key but differ in body or authorization, the application must detect and handle the conflict.

### 8.2. Is the Business Attribute Truly Unique?

If you use `product::acme::SKU-001`, two product creation attempts with the same SKU contend on **the same key**; `insert` ensures only one creation succeeds in that collection.

If you use `customer::acme::<uuid>` yet emails must be unique per tenant, two different UUIDs can still be created with the same email. In that case, you need an independent uniqueness mechanism for email, for example:

```text
customer::acme::<customerUuid>
email-reservation::acme::<opaque-email-token>
```

The reservation document is created via `insert` using the normalized email; `opaque-email-token` should avoid exposing the email in IDs/logs (a plain hash can be probed if the value domain is small; consider HMAC with a secret key where appropriate). If creating the customer and the reservation must be atomic, design a supported transaction or compensation/recovery flow. Creating a secondary key alone does not provide cross-document atomicity.

A standard SQL++ index serves fast lookups; it **does not enforce a unique constraint** the way a unique index in a relational database does.

## 9. Reading by Business Attribute When the Document Key Is a UUID

If an API only knows `tenantId` and `externalOrderCode`, while the document key uses `orderUuid`, the application cannot call `findById` yet. It must look up the ID using SQL++ and an index:

```sql
-- Example bucket commerce, scope sales, collection orders.
CREATE INDEX ix_orders_tenant_external_code
ON `commerce`.`sales`.`orders`(tenantId, externalOrderCode);
```

```sql
SELECT META(o).id AS documentId, o.orderId, o.externalOrderCode
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.externalOrderCode = $externalOrderCode;
```

The application binds parameters `$tenantId` and `$externalOrderCode` via the query API, never concatenating user data into SQL++ strings. This query depends on the index and may experience index sync lag depending on the consistency level; if you already have the document ID and need to read a single document right after writing, KV is usually simpler.

If `externalOrderCode` must be unique per tenant, the query above only handles **lookup**; it does not prevent concurrent duplicate-creation races. You need uniqueness enforcement on the write path such as a reservation document or a key convention based on an immutable business code.

### 9.1. Listing and Sorting Still Require Indexes

Neither UUIDs nor business-code IDs turn KV into a prefix-listing API. For example, to list the 20 newest orders:

```sql
CREATE INDEX ix_orders_tenant_created
ON `commerce`.`sales`.`orders`(tenantId, createdAt DESC);
```

```sql
SELECT META(o).id AS documentId, o.createdAt, o.customerId
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
ORDER BY o.createdAt DESC
LIMIT 20;
```

Store `createdAt` in the body and check `EXPLAIN`/performance on realistic data. Do not rely on lexicographical ordering of UUIDs or prefix conventions to infer sorting behavior from KV operations.

In Spring Data, `CouchbaseTemplate`, repository queries, and Reactive APIs serve these access paths in different styles, yet **decisions about key source, stability, and uniqueness scope do not change**. A reactive flow in particular must take care not to generate a new UUID on every subscription/retry and duplicate business actions.

## 10. Real-World Model: Choosing the Right Key Source per Document Type

Assume a learning system with multiple tenants and several shared collections:

| Document | Available data | Recommended key | Reason |
| --- | --- | --- | --- |
| `Currency` | ISO currency code | `currency::VND` | Standard, stable code |
| `Course` | Course code may change | `course::<tenant>::<courseUuid>` | Keeps ID when marketing code changes |
| `Customer` | Email and phone number can change | `customer::<tenant>::<customerUuid>` | Decouples identity from PII |
| `Enrollment` | A learner re-enrolls multiple times | `enrollment::<tenant>::<enrollmentUuid>` | Each enrollment is a distinct entity |
| `CourseProgress` | One current state per learner–course pair | `progress::<tenant>::<learnerId>::<courseId>` | Stable combination, all parts known at read time |
| `InventoryBalance` | One balance per warehouse–item pair | `balance::<tenant>::<warehouseId>::<productId>` | Immutable combination describing one state |
| `Order` | One new order, subject to retries | `order::<tenant>::<orderUuid>` | UUID issued once, idempotent |

These recommendations depend on one assumption: every code used in a composite key must be **immutable**, and each key tuple represents only one document. If `courseId` or `warehouseId` can change, redesign the identity model rather than merely changing the string concatenation template.

### 10.1. Exercise: Order Codes from Partners

A payment platform receives orders from two partners: `partnerA` and `partnerB`. Both may send the same `externalOrderCode = 10001`. The same partner may resend a request on timeout. Users need to look up orders by partner code, while both partners must be allowed to have their own separate orders.

Consider two options:

**Option A — composite business key:**

```text
order::<tenant>::<partnerId>::<externalOrderCode>
```

This option makes sense if partners guarantee order codes never change and are never reused within a partner's scope, and every read request supplies all three values. New writes use `insert`; retries with the same key must be checked against the request payload or an idempotency record.

**Option B — UUID as primary key:**

```text
order::<tenant>::<orderUuid>
external-order-reservation::<tenant>::<partnerId>::<externalOrderCode>
```

This option keeps the primary key stable when partner integrations change codes, but requires managing the external-code reservation/mapping and consistency when creating two documents. With either option, enforce tenant authorization checks and define a policy for when a partner sends the same code with a different payload.

## 11. Design, Testing, and Operations Checklist

1. **Define entity identity:** under which matching attributes are an `order`, `cart`, `progress`, or `event` considered the same entity?
2. **Distinguish key sources:** choose UUIDs when business codes are volatile; choose business attributes when there is a uniqueness and immutability contract and APIs know the code.
3. **Define scope:** tenant, document type, collection; never look at `id` alone while ignoring the actual collection.
4. **Define normalization:** case sensitivity, allowed characters, delimiter escaping, and 250-byte total length check.
5. **Place ID generation explicitly:** UUID issued once per entity; key factory accepts the issued UUID and operates deterministically.
6. **Design create/retry:** use insert-if-absent when required; implement idempotency if requests can replay; handle duplicates meaningfully.
7. **Control change:** can business codes change or be reused; if so, consider surrogate keys and an explicit migration path.
8. **Control updates:** CAS or `@Version` when lost updates must be avoided; TTL can allow a previously existing ID to be reused after expiration.
9. **Design queries:** when APIs do not know the ID, store searchable fields in the body, create suitable SQL++ indexes, and verify consistency levels.
10. **Control security:** keep PII/secrets out of keys; unguessable IDs do not replace authorization.
11. **Test:** identical inputs produce identical keys, different tenants/types produce distinct keys; two concurrent `insert` calls for the same ID handle conflict; retries do not create new entities; changing attributes does not alter the ID when using UUIDs.

A minimal unit test for `DocumentKeys`:

```java
UUID id = UUID.fromString("cf54fb9b-9cfa-4ab1-81b9-7a025cd53b10");

String first = DocumentKeys.order("acme", id);
String repeated = DocumentKeys.order("acme", id);
String otherTenant = DocumentKeys.order("globex", id);

assert first.equals(repeated);
assert !first.equals(otherTenant);
assert DocumentKeys.productBySku("acme", "SKU-001")
        .equals("product::acme::SKU-001");
```

The `assert` snippet illustrates checking determinism; in real Java unit tests, use JUnit assertions. `insert` contention and reading data via repositories require integration tests against Couchbase rather than relying solely on string-building unit tests.

## Conclusion

For Spring Data Couchbase, **UUIDs** fit when an entity needs identity decoupled from business attributes or is created repeatedly; **business-attribute keys** fit when codes are readily available, normalized, unique, and stable within the right scope. Regardless of the source, construct IDs through a consistent key factory, map via `@Id`, retain issued IDs for reads and retries, use insert-if-absent when overwrites must be prevented, and design separate SQL++/indexed queries for lookups where the document ID is unknown. These decisions directly govern CAS, TTL, transactions, collection modeling, and the long-term operability of a Couchbase system.
