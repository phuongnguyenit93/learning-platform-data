# Natural Keys, Surrogate Keys, and Composite Keys in Spring Data Couchbase

## 1. Three Ways to Identify Documents Solve Three Different Problems

In Couchbase, each document has a **document ID (key)** that is unique within a **collection**. Key-value (KV) operations such as `get`, `insert`, `replace`, and `remove` take that ID to access the document directly. With Spring Data Couchbase, the property annotated with `@Id` maps to the document ID; `CouchbaseRepository<T, String>.findById(id)` lets you read by a known ID.

When designing keys, there are typically three options:

1. **Natural key:** uses an existing business identifier, such as a country code or a product code guaranteed never to change.
2. **Surrogate key:** uses a technical identifier independent of business data, such as a UUID generated once when creating a customer.
3. **Composite key:** combines multiple components that together identify a document, such as `tenantId + learnerId + courseId` for learning progress.

These are **key design strategies at the application layer**. Regardless of which you choose, Couchbase still takes a single document ID (typically a string), rather than a multi-column primary key as phrased in relational databases. A document can use a **surrogate key inside a composite key**: `order::<tenantId>::<orderUuid>` is a string-structured composite key in which `orderUuid` is a surrogate identifier.

> **First question:** When the application calls an API to read a document, what information does it already have to compute **exactly one ID**? Only then should you evaluate stability, uniqueness scope, and the cost of changing keys.

## 2. Natural Keys: When Business Identifiers Are Reliable Enough

A natural key is derived from an attribute that already distinguishes the entity in the business domain. For example, a currency catalog collection can use `currency::VND` and `currency::USD`; the application reads directly using the known ISO code without looking up another field.

```text
currency::VND
currency::USD
product::acme::sku-2026-001
```

In the product example, `product::acme::sku-2026-001` is only truly a good natural key if the system **guarantees that the SKU never changes, is never reused, and is unique within tenant `acme`**. Many businesses allow SKUs to change, merge products, or reuse codes: in that case, an SKU is not stable enough to serve as the primary key.

### When Should You Use One?

- The attribute already exists before document creation and is always present in read APIs.
- The identifier is **immutable or subject to a very rare, tightly controlled change policy**.
- The uniqueness scope is clearly defined: across the entire collection, per tenant, or per data source.
- Values are short, normalizable, and contain no sensitive information.

### Risks to Evaluate

| Risk | Consequence | Mitigation |
| --- | --- | --- |
| Business code changes | Changing the document ID can break links and caches | Use a surrogate key if the code can change |
| Code is only unique within a tenant | Two tenants produce the same key | Include `tenantId` or isolate collections by architecture |
| Code is reused | Easy to conflate old and new data | Add a non-reusable identifier |
| Inconsistent normalization | `SKU-1` and `sku-1` create two different documents | Define a clear canonical convention for each code type |
| Email or phone number as ID | Exposes personal data in logs and forces ID changes when data changes | Store that attribute in the body; use a surrogate key |

Natural keys are convenient for KV lookups, but they do not make other document attributes act as access keys. For instance, using an SKU as the ID does not let you find all products in the `electronics` category via a single KV lookup.

## 3. Surrogate Keys: Prioritizing Durable Identity

A surrogate key (also called an artificial key) is issued by the system and **carries no direct business meaning**. With Couchbase, a common pattern is a UUID:

```text
customer::acme::c9da286b-4fce-4a73-a3b7-9e23d8ac6764
order::acme::67f82002-d746-4f75-8a24-96727c901c97
```

Advantages:

- The key stays unchanged when the customer updates their email, display name, phone number, or external code.
- IDs can be generated in the application without calling the database for sequential numbers.
- Multiple integrated systems do not have to agree on a single shared business code.
- Serves cleanly as a stable reference from other documents, events, and caches.

Trade-off: if the input is an email or external customer code, the application **does not yet know the UUID**, so it must query via SQL++ with an appropriate index or maintain a secondary-key mapping with consistent rules.

```text
API input: tenantId + email
           │
           ▼
Look up customer by tenantId + normalizedEmail (SQL++ and index)
           │
           ▼
Obtain document ID: customer::<tenantId>::<uuid>
           │
           ▼
Subsequent operations use KV by the known ID
```

**Do not generate a new UUID on every retry.** If an order creation request times out, generating a new ID on retry can create an extra order. You must reuse the previously issued ID or implement a stable idempotency key and deduplication mechanism. Nor does a UUID replace duplicate checks on email or business codes.

### Choosing a Surrogate Identifier Format

- **Random UUID:** easy to generate in a distributed manner with minimal infrastructure dependencies; mind its length and preserve the ID intact.
- **Time-ordered UUID or ULID:** can be useful for sorting by creation time at the application layer, though it requires a consistent library/convention, clock handling, and uniqueness guarantees; **do not infer SQL++ query ordering or KV scan performance solely from ID ordering**.
- **Auto-incrementing number:** human-readable, but requires a safe allocation mechanism across multiple instances; avoid reading the maximum value and adding one, which causes collisions under concurrent writes.

For Spring Data applications, constructing keys explicitly in the service layer makes clear **who issues the ID and how the ID is reused**. `@Id` does not mean Couchbase will automatically generate a UUID for every document.

## 4. Composite Keys: Identifying a Unique Relationship or State

A composite key combines attributes that establish uniqueness. For example, each learner has only **one** progress document per course within a tenant:

```text
course-progress::acme::learner-17::course-42
```

An inventory model has **one** current stock balance per warehouse and SKU pair:

```text
stock-balance::acme::warehouse-hcm::sku-07
```

With these two models, APIs that already know all components can compute the ID to read or update directly. Composite keys are especially suitable when the combination of components describes **a single current state** or a one-to-one relationship per combination.

However, the same learner can have **multiple attempts** at an exam. If the key were only `examAttempt::<tenant>::<learner>::<exam>`, attempts would share the same ID. You need to add an immutable `attemptId` or use a surrogate key for each attempt:

```text
exam-attempt::acme::74f1d1d8-d42e-44d8-ab1c-883fc670c692
```

### Specific Pitfalls of Composite Keys

1. **Missing components:** wanting to fetch progress while knowing only `learnerId` does not let you build the key for each `courseId`; you must use a query/index or maintain a linked list of IDs.
2. **Mutable components:** changing `courseId` or `warehouseId` changes the document ID; this requires a data migration workflow and reference updates.
3. **Ambiguous string concatenation:** `a::bc` and `ab::c` must be represented with clear delimiter/escaping rules, never raw `a + b + c` concatenation.
4. **Delimiters inside data:** if `::` is allowed inside component IDs, it must be escaped/encoded in a **one-to-one** manner; otherwise restrict the character set upfront.
5. **Overly long keys:** Couchbase document IDs have a **250-byte** limit; UTF-8 byte length is not the same as visible character count. Never truncate keys arbitrarily, as doing so can cause collisions.

Do not confuse a **composite key** with a **composite index**. `course-progress::tenant::learner::course` is an ID string. An index on `(tenantId, learnerId, courseId)` is a SQL++ query structure over fields inside the document. The two concepts serve different access paths.

## 5. Quick Selection Matrix by Data Characteristics

| Criterion | Natural Key | Surrogate Key | Composite Key |
| --- | --- | --- | --- |
| Identity source | Business value | System-generated technical value | Combination of multiple values |
| Example | `currency::VND` | `customer::acme::<uuid>` | `progress::acme::learner-17::course-42` |
| KV lookup | Good if the API knows the business code | Good when the API already has the technical ID | Good when the API knows **all** components |
| Business attribute change | Risk of needing to change the ID | Usually does not affect the ID | Changing a key component forces an ID change |
| Uniqueness scope | By business domain rules | By ID issuance mechanism and namespace | By chosen combination |
| Best fit | Reference catalogs with immutable codes | Customers, orders, events | Current cart, per-pair progress, per-pair balance |
| Main challenge | Ensuring codes truly never change | Requires secondary lookup by business code | Normalization, length limits, and component changes |

The three types can be combined: `order::<tenantId>::<orderUuid>` has both a **composite namespace** and a **surrogate ID** for the order entity. Distinguish the question "business ID or technical ID?" from "which components belong in the document key string?".

```mermaid
flowchart TD
    A["Need to identify a document"] --> B{"Immutable, unique, and safe business code available?"}
    B -->|Yes| C{"Do read APIs usually know this code?"}
    C -->|Yes| D["Consider a natural key"]
    C -->|No| E["Consider a surrogate key + lookup index"]
    B -->|No| F{"Does each component combination have exactly one state?"}
    F -->|Yes| G{"Are all components stable and available at read time?"}
    G -->|Yes| H["Consider a composite key"]
    G -->|No| E
    F -->|No| E
    D --> I["Verify uniqueness, authorization, and retry behavior"]
    E --> I
    H --> I
```

## 6. Spring Data Couchbase Example: Representing All Three Key Types

Assume the application has an appropriate bucket/scope/collection configured for each repository. The examples below use Java and Spring Data Couchbase with service-generated IDs, making identity decisions explicit.

### 6.1. Centralizing Normalization and ID Construction

```java
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;

public final class Keys {
    // Illustrative convention: internal IDs normalized to lowercase ASCII.
    private static final Pattern COMPONENT =
            Pattern.compile("[a-z0-9][a-z0-9_-]{0,39}");

    private Keys() {}

    private static String checked(String value, String name) {
        Objects.requireNonNull(value, name);
        if (!COMPONENT.matcher(value).matches()) {
            throw new IllegalArgumentException(name + " is invalid");
        }
        return value;
    }

    // Natural key: standard currency code pre-validated by the application.
    public static String currency(String isoCode) {
        Objects.requireNonNull(isoCode, "isoCode");
        if (!isoCode.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency code");
        }
        return "currency::" + isoCode;
    }

    // Surrogate key with tenant namespace.
    public static String customer(String tenantId, UUID customerId) {
        Objects.requireNonNull(customerId, "customerId");
        return "customer::" + checked(tenantId, "tenantId")
                + "::" + customerId;
    }

    // Composite key for a unique state per combination.
    public static String courseProgress(String tenantId,
                                        String learnerId,
                                        String courseId) {
        return "course-progress::" + checked(tenantId, "tenantId")
                + "::" + checked(learnerId, "learnerId")
                + "::" + checked(courseId, "courseId");
    }
}
```

This example method **rejects** unnormalized input instead of silently changing case. Applications should normalize identifiers at data boundaries according to explicit policy, especially when business codes are case-sensitive. The `COMPONENT` convention also deliberately excludes `:` to prevent delimiter ambiguity. Lengths are bounded in the example; if you use another convention, check the byte limit of the entire key.

### 6.2. Mapping the Entity with `@Id`

Even with the composite key `courseProgress(...)`, Spring Data Couchbase still needs only **one** `@Id` field:

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class CourseProgressDocument {
    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String learnerId;

    @Field
    private String courseId;

    @Field
    private int completedPercent;

    @Field
    private Instant updatedAt;

    @Version
    private Long version;

    protected CourseProgressDocument() {}

    public CourseProgressDocument(String id, String tenantId,
                                  String learnerId, String courseId,
                                  int completedPercent) {
        this.id = id;
        this.tenantId = tenantId;
        this.learnerId = learnerId;
        this.courseId = courseId;
        this.completedPercent = completedPercent;
        this.updatedAt = Instant.now();
    }

    public String getId() { return id; }
}
```

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CourseProgressRepository
        extends CouchbaseRepository<CourseProgressDocument, String> {
}
```

```java
import java.util.Optional;

public class CourseProgressService {
    private final CourseProgressRepository repository;

    public CourseProgressService(CourseProgressRepository repository) {
        this.repository = repository;
    }

    public Optional<CourseProgressDocument> load(String tenantId,
                                                  String learnerId,
                                                  String courseId) {
        String key = Keys.courseProgress(tenantId, learnerId, courseId);
        return repository.findById(key);
    }

    public CourseProgressDocument create(String tenantId,
                                         String learnerId,
                                         String courseId) {
        String key = Keys.courseProgress(tenantId, learnerId, courseId);
        CourseProgressDocument doc = new CourseProgressDocument(
                key, tenantId, learnerId, courseId, 0);
        return repository.save(doc);
    }
}
```

`findById` uses the document ID. `@Version` supports CAS-based version control when writing appropriately managed entities. The `create` snippet focuses on illustrating **how the key is constructed**; `save` should not be treated as an "insert only when key does not exist" contract in every situation. If business logic requires unique reservation under concurrent writes, you need an insert operation with an existence precondition (see Section 7).

For a customer entity using a **surrogate key**, the service creates `UUID customerId = UUID.randomUUID()` **once** when accepting the creation command and then calls `Keys.customer(tenantId, customerId)`. That ID must be returned to the caller or persisted in processing state so subsequent reads, updates, and retries reuse it. Attributes such as `email` and `displayName` reside in the document body; updating them does not require changing the ID.

## 7. Uniqueness and Concurrency: Keys Do Not Replace Write Semantics

### 7.1. Creating New Documents with the KV `insert` Operation

Couchbase guarantees that only one document exists with a given ID within a collection at a time. To prevent two concurrent create commands from accidentally overwriting each other, you can use the Java SDK's KV `insert`; if the key already exists, the SDK throws `DocumentExistsException`:

```java
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public void insertProgress(Collection collection, String tenantId,
                           String learnerId, String courseId) {
    String key = Keys.courseProgress(tenantId, learnerId, courseId);
    JsonObject body = JsonObject.create()
            .put("tenantId", tenantId)
            .put("learnerId", learnerId)
            .put("courseId", courseId)
            .put("completedPercent", 0);

    try {
        collection.insert(key, body);
    } catch (DocumentExistsException ex) {
        throw new IllegalStateException("Progress already exists", ex);
    }
}
```

This is a standalone SDK-level example to clarify *insert-if-absent* semantics. When combining direct SDK operations with Spring Data-managed entities, keep the JSON format, entity type metadata, and update path consistent; do not assume the minimal body above can be read by every configured repository. In a complete application, choose the write mechanism suited to your stack, map duplicate-key errors to business outcomes, and verify retry/idempotency behavior.

### 7.2. Surrogate Keys Do Not Automatically Enforce Email Uniqueness

For example, a customer has ID `customer::acme::<uuid>`, yet the system requires **each email to belong to only one customer per tenant**. Two separate requests can generate two UUIDs, so `insert` for the customer succeeds for both unless an additional email check is enforced.

One approach is to create a **unique reservation document** keyed by the normalized email:

```text
customer::acme::<customerUuid>
email-reservation::acme::<opaque-email-identifier>
```

Here, `opaque-email-identifier` should be generated deterministically while avoiding exposing the email in IDs/logs; predictable inputs are not effectively protected by a plain hash alone. Use `insert` on the reservation so only one request claims the email. If creating/updating the customer and the reservation must succeed or fail as a single atomic action, design a supported transaction or a compensation and recovery workflow. Naming a secondary key **does not create a transaction automatically**.

A SQL++ query with an index on `normalizedEmail` speeds up finding a customer, but **a standard secondary index does not enforce uniqueness** the way a relational unique constraint does.

### 7.3. CAS, TTL, and Key Changes

- **CAS / `@Version`:** handles concurrent update conflicts on the same document. Whether the document key is natural, surrogate, or composite, a unique key alone does not prevent lost updates.
- **TTL:** governs document lifecycle; after expiration or deletion, an ID can be reused. You must distinguish between "ID has been used before" and "ID currently exists."
- **Key changes:** Couchbase does not automatically migrate references when the application changes its document ID convention. Typically you must create new documents under the new keys, update references and read paths, verify, and only then clean up old keys.

## 8. SQL++ Queries When the Document Key Is Unknown

Suppose the customer's surrogate key is `customer::acme::<uuid>`, while the API only receives `externalCustomerCode`. Keep `tenantId` and `externalCustomerCode` as separate fields in the body and create an appropriate index:

```sql
-- Bucket/scope/collection names are illustrative.
CREATE INDEX ix_customer_tenant_external_code
ON `commerce`.`sales`.`customers`(tenantId, externalCustomerCode);
```

```sql
SELECT META(c).id AS documentId, c.*
FROM `commerce`.`sales`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.externalCustomerCode = $externalCustomerCode;
```

The application binds parameter values via the SQL++ API rather than concatenating query strings directly. With the composite key for progress, if the admin screen needs to list all progress records for a learner, use an index on `tenantId`, `learnerId`, and the sort attribute instead of assuming KV can list documents by ID prefix.

Indexed queries have different consistency characteristics from direct KV operations. If a business flow needs to read just-written data immediately via SQL++, choose an appropriate query consistency level and check the cost; when the key is already known, KV `findById` is usually the simpler read path. Whether using repositories, `CouchbaseTemplate`, or reactive APIs, **the key strategy and uniqueness scope remain the same**; the main difference lies in how calls are invoked and asynchronous results are handled.

## 9. Practical Design Scenarios

A multi-tenant e-commerce platform using Couchbase has the following entities:

| Entity | Business requirement | Recommended approach | Reason |
| --- | --- | --- | --- |
| `Currency` | Look up by standard currency code, rarely changes | `currency::<isoCode>` | Business code is stable and known at read time |
| `Customer` | Customer can change email/phone number | `customer::<tenant>::<uuid>` | ID is independent of mutable attributes |
| Current `ShoppingCart` | Each customer has one current cart per tenant | `cart::<tenant>::<customerUuid>` | Combination identifies exactly one document |
| `Order` | Each order placement is a new entity; needs safe retries | `order::<tenant>::<orderUuid>` | UUID issued once, retained across retries |
| `StockBalance` | One current balance per warehouse and item | `balance::<tenant>::<warehouseId>::<productId>` | Immutable combination identifies one state |
| `OrderEvent` | One order has multiple events | `order-event::<tenant>::<eventUuid>` | Avoids key collisions across events |

Note that `cart::<tenant>::<customerUuid>` is a composite key **containing a surrogate ID**. `StockBalance` can run into issues if `warehouseId` or `productId` is unstable; you must decide whether to migrate keys or switch to technical IDs before designing the API.

### Practice Exercise

Design storage for `UserSubscription` in a SaaS application under three conditions: a user has multiple subscriptions over their history, **at most one subscription is active at any point in time**, and the API needs fast lookup by `(tenantId, userId)`.

**Analysis:** use `subscription::<tenant>::<subscriptionUuid>` for each historical record because a user can have multiple plans. You can maintain `active-subscription::<tenant>::<userId>` as a pointer/current-state document if direct KV lookup is needed. Do not use only `subscription::<tenant>::<userId>` for history because plans would share the same key. Enforcing "at most one active subscription" requires conditional write rules and transaction coordination or appropriate concurrency control; merely running a check query before inserting is vulnerable to race conditions.

## 10. Checklist Before Finalizing a Document Key

1. **Scope:** In which collection must the ID be unique? Is tenant included in the key? If collections already isolate tenants, are prefixes still needed?
2. **Stability:** Can any component change, be reused, or be reissued externally?
3. **Access path:** Do read APIs already know all components to compute the key, or are SQL++/indexes needed?
4. **Conventions:** Are there rules for character sets, canonicalization, delimiters, 250-byte limit checks, and invalid character handling?
5. **Security:** Does the key expose emails, phone numbers, business secrets, or data that must stay out of logs? Is the tenant authorized before access?
6. **Concurrent writes:** Where do creates use insert-if-absent semantics; do updates use CAS where needed; do retries reuse IDs/idempotency keys?
7. **Query model:** Are filter/sort fields stored in the body with appropriate SQL++ indexes?
8. **Operations:** How will key changes, deletions, TTL, events, and cross-document references be managed?

## Conclusion

In Spring Data Couchbase, **natural keys** fit when business codes are durable and known at read time; **surrogate keys** let entities preserve identity when business details change; **composite keys** express a combination that uniquely identifies a state or relationship. These three choices are not mutually exclusive: you can use a surrogate ID inside a tenant-namespaced composite key string. Whichever approach you choose, keep `@Id` stable, centralize key normalization, distinguish KV lookups from indexed SQL++ queries, and explicitly design concurrent write semantics, CAS, TTL, and idempotency. This provides the foundation for the Couchbase access layer to stay consistent as the application and data scale.
