# Type Prefixes, Namespaces, and Collision-Avoidance Rules in Spring Data Couchbase

## 1. A Document Key Should Clearly State Who It Belongs To

In Couchbase, a **document ID (document key)** uniquely identifies a document **within a collection**. When the application calls KV `get`, `insert`, `replace`, or `remove`, Couchbase locates the document by that ID within the selected collection. Spring Data Couchbase maps this ID via the `@Id` field and provides access via `CouchbaseRepository.findById(id)`.

As the number of document types, tenants, and services grows, relying on short codes like `12345` or `current` easily leads to **key collisions**: two distinct entities accidentally produce the same ID inside a collection. A convention with **type prefixes** and **namespaces** expresses the identity scope right inside the key string.

For example, a multi-tenant commerce application has the following documents:

```text
order::acme::9b2e4b42-8d6c-42a0-b495-2cf33f8e5d7e
cart::acme::customer-17
order::globex::9b2e4b42-8d6c-42a0-b495-2cf33f8e5d7e
customer::acme::customer-17
```

These four keys differ by **entity type**, **tenant**, or **stable identifier**, even when some components overlap.

This lesson focuses on designing document key strings for the Couchbase access layer with Spring Data: choosing prefix structures, distinguishing application namespaces from Couchbase namespaces, detecting collisions, writing a key factory, and operating the convention as the system evolves.

## 2. Physical Namespaces vs. Namespaces Inside Document IDs

Couchbase organizes data along the hierarchy **bucket → scope → collection → document**. This structure is the namespace managed by Couchbase. Document ID uniqueness is evaluated **within a collection**, not across the entire cluster.

```mermaid
flowchart TD
    B["Bucket: commerce"] --> S["Scope: sales"]
    S --> C1["Collection: shared"]
    S --> C2["Collection: audit"]
    C1 --> K1["order::acme::o-101"]
    C1 --> K2["customer::acme::c-101"]
    C2 --> K3["order::acme::o-101"]
```

In the diagram, document ID `order::acme::o-101` can exist in both `shared` and `audit` because they are separate collections. Conversely, within `shared` itself, two documents cannot exist with that same ID at the same time.

| Classification level | Who manages it? | Role |
| --- | --- | --- |
| Bucket | Couchbase / operations | Data container, resource configuration, and operational policies |
| Scope | Couchbase / operations | Group of related collections |
| Collection | Couchbase / application | Unit of ID uniqueness and many access and index configurations |
| Prefix `order::` | Application convention | Distinguishes document types stored in a shared collection |
| Namespace `acme::` | Application convention | Adds tenant or business-domain scope to the ID |
| ID `o-101` | Business convention | Identifies a specific entity |

**Prefixes do not create new collections.** `order::acme::o-101` and `customer::acme::o-101` still reside in the same collection if configured to store there.

**Separate collections do not need prefixes for physical uniqueness.** However, prefixes can still be useful for logs, migrations, and shared conventions. Consider redundancy: if a repository already stores `Order` in the `orders` collection, the `order::` prefix is an organizational choice, not a Couchbase requirement.

### 2.1. Which Parts Should Appear in the Key?

A common pattern for a **collection shared across multiple document types and multiple tenants** is:

```text
<kind>::<tenant-id>::<stable-entity-id>
```

In another system, you might choose:

```text
<tenant-id>::<kind>::<stable-entity-id>
```

Either ordering can be valid if it is **defined once and used consistently**. Choose based on operations, debugging, key generation across services, and compatibility; do not treat prefix position as an automatic data-filtering mechanism.

You do not necessarily need to embed every bucket, scope, or collection level into the ID. In particular, `dev`/`prod` environments are normally already separated by infrastructure configuration. If you add them to keys, have a clear reason, because changing any component changes the ID.

## 3. Type Prefixes

A document type prefix is typically a short, fixed name for **an entity type or document role**:

```text
customer::acme::c-17
order::acme::o-88
cart::acme::c-17
payment::acme::p-88
idempotency::acme::create-order-req-456
```

Prefixes offer three main benefits:

1. **Prevent cross-type collisions:** `order::acme::17` and `customer::acme::17` never accidentally share an ID.
2. **Readable logs and operational tools:** operators can recognize the document type directly from the ID.
3. **Standardization across services:** teams share an explicit identity contract instead of concatenating strings differently in each place.

Even so, a prefix is not the sole guarantee of data type. A string prefixed with `order::` could still be written with a malformed body if the write layer does not enforce structure. When multiple document types share a collection, also store a type field such as `docType` for validation, queries, and appropriate indexes.

### 3.1. Naming Prefixes

| Prefer | Avoid | Why |
| --- | --- | --- |
| `order`, `customer`, `cart` | Uncontracted abbreviations like `o`, `x` | Easier to understand in logs and debugging |
| Fixed values in code | Accepting arbitrary `kind` directly from requests | Prevents callers from creating unexpected namespaces |
| Names reflecting stable entities | Screen names or temporary endpoint names | UI/API can change while the document remains the same entity |
| Consistent lowercase convention | Mixing `Order` and `order` | Avoids generating two different IDs differing only by case |
| Separating business documents from auxiliary keys | Prefixing everything with `user` | Avoids confusing real customers with reservations or idempotency records |

For example, an email reservation document should use `email-reservation::...`, not `customer::...`, if that document is not an actual customer entity.

## 4. Tenant and Business-Domain Namespaces

In a multi-tenant application, the same business ID can appear across multiple customers:

```text
order::tenant-a::ord-204
order::tenant-b::ord-204
```

If both live in the same collection, placing the tenant in the key ensures the two entities have distinct IDs. For data with other identity boundaries, the namespace can be an organization, store, business region, or data source, provided the **uniqueness scope** is documented as a clear rule.

| Context | Design to consider | Notes |
| --- | --- | --- |
| One collection storing multiple tenants and types | `<kind>::<tenant>::<id>` | Use the verified internal tenant |
| One collection per tenant | `<kind>::<id>` or still include tenant | ID is already unique per collection; tenant in key is optional |
| One collection per entity type | `<tenant>::<id>` | Entity type is already separated by collection |
| One tenant with multiple stores; codes unique only per store | `<kind>::<tenant>::<store>::<id>` | Only add `store` if it is truly an immutable part of identity |
| Aggregated data from systems with overlapping IDs | `<kind>::<source>::<id>` | Clearly define `source` as a stable identity scope |

**A namespace is not an authorization mechanism.** An ID containing `tenant-a` does not prove the user is allowed to read that tenant. The service must obtain the tenant from the authentication/authorization context and verify access rights before constructing or using the key; never trust a client-supplied tenant string without verification.

**Nor does a namespace guarantee that documents of the same tenant are stored physically close together.** Couchbase distributes documents by hashing the full key; a shared prefix does not keep a tenant's data on the same partition, and it does not provide a KV API to list all keys for a tenant.

## 5. Formal Rules: Making Key Composition Unambiguous

A good convention can be written as a grammar:

```text
document-key = kind "::" tenant "::" stable-id

kind       = a value from an application-defined catalog
tenant     = normalized internal tenant identifier
stable-id  = immutable identifier within tenant and kind scope
```

You must simultaneously specify the **character set**, **length**, **casing**, **Unicode**, **delimiter**, and **key construction rules**.

### 5.1. Collisions Caused by Delimiters

Suppose components are joined by `::`, yet a user can include `::` inside a component itself:

```text
["order", "acme::sales", "o-12"] -> order::acme::sales::o-12
["order", "acme", "sales::o-12"] -> order::acme::sales::o-12
```

Two different input tuples produce the **same key string**. The simplest fix is to restrict every dynamic component to a safe character set, such as lowercase ASCII letters, digits, `-`, and `_`. If business rules require supporting delimiters or arbitrary Unicode, use an unambiguous encoding, such as URL-safe Base64 applied consistently per component or an explicit length-prefixed representation. You cannot merely replace `::` with `:` and consider the problem solved.

### 5.2. Collisions Caused by Improper Normalization

Cases that require explicit decisions:

- Are `Acme` and `acme` the same tenant or different tenants? If the same tenant, normalize at the boundary with a single rule; if different, do not lowercase automatically.
- Are `a-b` and `ab` distinct? Do not strip punctuation arbitrarily.
- Two visually identical Unicode strings can have different byte representations. If Unicode is accepted, specify a Unicode normalization form and apply it before building the key.
- Never truncate an overly long ID. Two different strings can collide after truncation.
- Do not use overly short hashes or hashes without collision control to represent critical business IDs.

Couchbase caps document IDs at **250 bytes**, so the UTF-8 byte length of the entire string is what must be checked, not just the Java character count.

### 5.3. Do Not Put Volatile Attributes into the Identity Namespace

If the ID contains `status`, `updatedAt`, display name, or address, every data change can produce a new key. A namespace must rely on **durable identity boundaries**.

```text
Prefer: order::acme::9b2e4b42-8d6c-42a0-b495-2cf33f8e5d7e
Avoid:  order::acme::pending::2026-11-25::9b2e4b42-8d6c-42a0-b495-2cf33f8e5d7e
```

A creation date should appear in the key only when that date is a **required immutable component of identity** (for example, daily aggregates), not because you want to filter documents by date via KV.

## 6. A Centralized KeyFactory for a Java Application

The example below uses a **fixed prefix catalog**, rejects unnormalized components, and enforces UTF-8 byte length. The regex constraints illustrate a convention for **internal ASCII identifiers**; systems using internationalized IDs will need a different policy.

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;

public final class DocumentKeyFactory {

    private static final int MAX_KEY_BYTES = 250;
    private static final Pattern TENANT =
            Pattern.compile("[a-z0-9][a-z0-9-]{0,39}");
    private static final Pattern BUSINESS_ID =
            Pattern.compile("[a-z0-9][a-z0-9_-]{0,79}");

    public enum Kind {
        ORDER("order"),
        CART("cart"),
        CUSTOMER("customer"),
        EMAIL_RESERVATION("email-reservation");

        private final String prefix;

        Kind(String prefix) {
            this.prefix = prefix;
        }
    }

    private DocumentKeyFactory() {}

    public static String order(String tenantId, UUID orderId) {
        Objects.requireNonNull(orderId, "orderId");
        return key(Kind.ORDER, tenantId, orderId.toString());
    }

    public static String cart(String tenantId, String customerId) {
        return key(Kind.CART, tenantId, customerId);
    }

    public static String key(Kind kind, String tenantId, String stableId) {
        Objects.requireNonNull(kind, "kind");
        String tenant = requirePart(tenantId, TENANT, "tenantId");
        String id = requirePart(stableId, BUSINESS_ID, "stableId");

        String value = kind.prefix + "::" + tenant + "::" + id;
        if (value.getBytes(StandardCharsets.UTF_8).length > MAX_KEY_BYTES) {
            throw new IllegalArgumentException("Document key exceeds 250 bytes");
        }
        return value;
    }

    private static String requirePart(String value, Pattern pattern,
                                      String fieldName) {
        Objects.requireNonNull(value, fieldName);
        if (!pattern.matcher(value).matches()) {
            throw new IllegalArgumentException(fieldName + " is invalid");
        }
        return value;
    }
}
```

Usage example:

```java
UUID orderId = UUID.fromString(
        "9b2e4b42-8d6c-42a0-b495-2cf33f8e5d7e");

String orderKey = DocumentKeyFactory.order("acme", orderId);
// order::acme::9b2e4b42-8d6c-42a0-b495-2cf33f8e5d7e

String cartKey = DocumentKeyFactory.cart("acme", "customer-17");
// cart::acme::customer-17
```

The `key` method does not automatically lowercase inputs: if upstream systems have canonicalization rules, apply them consistently **before** calling it. Rejecting input that violates the contract is usually safer than silently collapsing distinct IDs into one.

To handle emails or external codes with arbitrary characters, do **not** force them into the regex above by stripping characters. Switch to a stable surrogate identifier, or design a one-to-one encoding used consistently across the entire system.

## 7. Spring Data Couchbase Mapping and Using the ID in the Right Collection

Suppose the application's repository is configured to access bucket `commerce`, scope `sales`, collection `shared`; this same collection stores multiple document types, so `docType` sits in the body to support queries.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class OrderDocument {
    @Id
    private String id;

    @Field
    private String docType;

    @Field
    private String tenantId;

    @Field
    private String orderId;

    @Version
    private Long version;

    protected OrderDocument() {}

    public OrderDocument(String id, String tenantId, String orderId) {
        this.id = id;
        this.docType = "order";
        this.tenantId = tenantId;
        this.orderId = orderId;
    }

    public String getId() {
        return id;
    }
}
```

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

```java
import java.util.Optional;
import java.util.UUID;

public class OrderReader {
    private final OrderRepository repository;

    public OrderReader(OrderRepository repository) {
        this.repository = repository;
    }

    public Optional<OrderDocument> getOrder(String authorizedTenantId,
                                            UUID orderId) {
        String documentId =
                DocumentKeyFactory.order(authorizedTenantId, orderId);
        return repository.findById(documentId);
    }
}
```

In this example, `authorizedTenantId` is the tenant ID verified by the authorization layer. **The right key in the wrong collection still does not point to the same document**: the repository and `CouchbaseTemplate` must be configured for the correct bucket/scope/collection, or use collection/scope annotations as supported by your Spring Data version.

Similarly, with the Couchbase SDK, operations must target the exact `Collection`:

```java
// SDK example: bucket "commerce", scope "sales", collection "shared".
com.couchbase.client.java.Collection shared =
        cluster.bucket("commerce").scope("sales").collection("shared");

String key = DocumentKeyFactory.order("acme", orderId);
var result = shared.get(key);
```

In terms of identity, a document is uniquely identified by **(bucket, scope, collection, key)** within a cluster/endpoint context. Logging only `key` can be misleading if the same ID appears in multiple collections; include collection context when investigating incidents.

## 8. Preventing Write-Time Collisions: Even a Good Key Needs the Right Operation

Two kinds of errors are often conflated:

- **Identity collision:** two different entities compute to the same key string due to flawed design rules, missing namespaces, or broken normalization.
- **Duplicate creation of the same entity:** two concurrent requests or a retried request generate the same key because they target the same entity. This may be a valid idempotency scenario or a business error.

For **create-only without overwriting**, use KV `insert` to detect whether the key already exists:

```java
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public void createIfAbsent(Collection collection, String key,
                           String tenantId, String orderId) {
    JsonObject body = JsonObject.create()
            .put("docType", "order")
            .put("tenantId", tenantId)
            .put("orderId", orderId);

    try {
        collection.insert(key, body);
    } catch (DocumentExistsException e) {
        throw new IllegalStateException("Document ID already exists: " + key, e);
    }
}
```

This is a standalone SDK snippet illustrating `insert-if-absent` semantics. When combining the SDK with Spring Data, keep the body format and mapping metadata consistent with your entities; do not assume every minimal document written via the SDK can be read by every configured repository.

**Do not** use a `findById(key)` → if empty then `save(...)` pattern to guarantee a single creator succeeds: two requests can both see empty before either writes. And do not assume every `repository.save(...)` call guarantees insert-if-absent regardless of entity state.

Rules for handling `insert` when the document already exists:

1. If creating **a different entity** that collided on ID, this is an identity bug or conflict that must be rejected.
2. If this is a **retry of the same request**, check the idempotency key or persisted state to return a meaningful result rather than generating a new ID and repeating the business action.
3. When updating an existing document, use **CAS / `@Version`** if write conflicts must be detected. CAS manages concurrency versioning; it does not replace ID uniqueness.

If the ID has a TTL and the document has expired, `insert` with the old ID can succeed again. Thus, `insert-if-absent` constrains the **currently existing** state, not the permanent history of an ID.

## 9. Prefixes Are Not Indexes or Key-Listing Mechanisms

A common misconception is that KV can retrieve all `order::acme::*` documents. Couchbase's KV API is optimized for **one exact key**; convention-based prefixes do not create a wildcard key-listing KV operation.

Suppose you need the 20 most recent orders for tenant `acme`. Store the filter and sort attributes in the body, then design a **SQL++ index** for that workload:

```sql
-- Bucket commerce, scope sales, collection shared are illustrative.
CREATE INDEX ix_shared_order_tenant_created
ON `commerce`.`sales`.`shared`(tenantId, createdAt DESC)
WHERE docType = "order";
```

```sql
SELECT META(d).id AS documentId, d.orderId, d.createdAt
FROM `commerce`.`sales`.`shared` AS d
WHERE d.docType = "order"
  AND d.tenantId = $tenantId
ORDER BY d.createdAt DESC
LIMIT 20;
```

In this example, the ` around the keyspace name are **SQL++ syntax backticks** once materialized. Parameter `$tenantId` must be bound via the query API; never concatenate client values directly into SQL++ strings.

Note that the entity in Section 7 did not define `createdAt` because it was focused on ID mapping. To run this query, actual documents **must store `createdAt`**, alongside creating the right index and checking the `EXPLAIN` plan and index consistency characteristics. If you need to immediately read a just-written document whose ID is known, direct KV lookup is usually more appropriate.

Do not make `LIKE "order::acme::%"` on `META().id` the default for all order listings. That SQL++ expression still runs through the query/index engine and needs an appropriate index plan; it does not turn into a KV prefix scan.

## 10. Managing Namespace Changes Across Versions

Changing from `order::o-101` to `order::acme::o-101` is **changing the document ID**, not merely changing a label in the body. By the same logic, prepending `v2::` to a key creates a new identifier.

A controlled migration path:

1. **Define the new rule** and publish which services write/read keys.
2. **Stop new writes under the old rule** or design a coordinated dual-write strategy to avoid two independent copies diverging.
3. **Copy/migrate data** to the new keys; verify payloads, TTLs to preserve, and references.
4. **Switch read paths** according to the rollout schedule, optionally supporting fallback reads of old keys temporarily when compatibility is needed.
5. **Thoroughly verify** links, caches, events, retries, and data counts before deleting old keys.

Depending on atomicity requirements, you may need supported transactions or a compensation workflow because changing keys typically spans multiple operations. Do not assume editing an entity's `@Id` performs an automatic document rename in Couchbase.

If you are only changing the **JSON structure inside the document**, consider a `schemaVersion` field in the body; do not change the key prefix/ID just because a Java model adds fields. Key namespaces should remain stable far longer than routine schema evolutions.

## 11. Testing the Key Construction Contract

Cases that should be verified with unit tests for the factory and integration tests for KV paths:

| Test | Expectation |
| --- | --- |
| Generate `order` and `customer` with the same business ID | Two distinct keys in the same collection |
| Same order ID across two tenants | Two distinct keys |
| Same valid inputs across repeated calls | Exact same key |
| Component containing `::` or invalid characters | Rejected or encoded according to rules |
| Uppercase tenant in a lowercase-only system | Rejected at key factory; normalization occurs at the agreed boundary |
| Empty value, `null`, key over 250 bytes | Rejected |
| Two concurrent `insert` calls for the same key | One succeeds, the other receives an existence conflict |
| Repository pointing to the wrong collection | Cannot read the same document even with matching key |
| Listing by tenant | Uses query/index and does not expect KV wildcards |
| Changing status or updating timestamp | Does not change the document ID |

Short test idea example:

```java
UUID sameId = UUID.fromString(
        "9b2e4b42-8d6c-42a0-b495-2cf33f8e5d7e");

String acmeOrder = DocumentKeyFactory.order("acme", sameId);
String globexOrder = DocumentKeyFactory.order("globex", sameId);

assert !acmeOrder.equals(globexOrder);
assert acmeOrder.equals(DocumentKeyFactory.order("acme", sameId));
```

Java's `assert` statement only executes when the JVM has assertions enabled; in real automated tests, use JUnit assertions. Factory unit tests verify string determinism, while write contention behavior must be verified in integration tests against Couchbase.

### Practice Exercise

A learning platform stores `Course`, `Enrollment`, and `Progress` together in the `learning` collection. Different tenants can use the same course code such as `JAVA-101`. Each learner has only one progress record per course, but can re-enroll in a course multiple times. APIs usually know `tenantId`, `learnerId`, and `courseId`.

**Task:** propose prefixes/namespaces for the three document types; indicate which type needs an additional generated identifier to avoid collisions; name one query that cannot be solved with a KV prefix.

**Hint:**

```text
course::acme::java-101
enrollment::acme::<enrollmentUuid>
progress::acme::<learnerId>::<courseId>
```

For `Enrollment`, each enrollment is a distinct entity, so use an immutable `enrollmentUuid`. For `Progress`, the composite pattern makes sense if business rules maintain a single aggregate progress record per learner–course pair; component encoding must be controlled. To list **all learners who have not completed** a course, store `tenantId`, `courseId`, and `completionStatus` in the body, then use SQL++ with an appropriate index.

## Conclusion

**Type prefixes** distinguish document types; **namespaces** clarify tenant or identity domains; **key construction rules** must prevent ambiguity, bad normalization, and write-time collisions. In Spring Data Couchbase, these form an application-layer contract expressed as the `@Id` string operating inside Couchbase's actual collection boundary. A solid design features a shared key factory, stable keys, explicit authorization boundaries, proper `insert` write semantics, and dedicated SQL++/indexed queries for listing needs. As a result, adding tenants, services, and document types will not invalidate existing IDs or overwrite each other's data.
