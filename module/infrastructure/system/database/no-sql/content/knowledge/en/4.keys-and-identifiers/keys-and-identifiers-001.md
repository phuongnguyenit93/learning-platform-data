# Business Keys, Technical Keys, and Uniqueness Scope

In NoSQL databases, the question "which field should be used as the key?" is often more complex than picking an `_id` or a UUID. A record may have a **business identifier recognized by users**, a **stable technical identifier for system references**, a **partition key for data distribution**, and a **uniqueness constraint that only holds within a specific scope**.

For example, two independent stores may both sell a product with code `SP-001`. That code may be unique **within each store**, but not unique **across the entire platform**. A product can also change its sales code while remaining the same product. If you directly use the product code as the immutable identifier for all links, that code change can trigger cascading updates and corrupt historical records.

Good design thinking starts with three questions:

1. **Which key represents the business identity?** What rule are users and business processes using to identify "the same object"?
2. **Which key is stable for storage, referencing, and integration?** Does that value remain valid when the name, display code, or business structure changes?
3. **Unique within what scope and at what point in time?** System-wide, per tenant, per store, per campaign, or only among active records?

This lesson uses examples from document databases and distributed NoSQL systems. The capabilities for enforcing uniqueness, transactions, and partitioning vary by database engine; the MongoDB examples are concrete illustrations, not syntax applicable to every NoSQL database.

## 1. First, "key" can refer to different roles

| Concept | Primary purpose | Example | Questions to ask |
|---|---|---|---|
| **Business key** | Identifies an entity according to organizational or real-world rules | SKU, employee code, contract code, external order ID | Who issues the code, can it change, and can it be reused? |
| **Technical / surrogate key** | Provides a stable identifier for storage systems, APIs, and references | ObjectId, UUID, ULID, centrally issued numeric ID | Is the ID stable, sufficiently unique, and independent of business attributes? |
| **Primary / item key** | Locates or identifies an item according to the DB's data model | MongoDB `_id`; DynamoDB partition key + sort key | What does the DB guarantee for this key, and within what scope? |
| **Partition/shard key** | Determines how data is distributed | `tenantId`, `deviceId`, composite key | Does it distribute both storage volume and access load evenly? |
| **Composite key** | Combines multiple fields to identify an item or scope | `(tenantId, skuKey)` | What are the order, types, and normalization rules for each component? |
| **Reference key** | Connects logical relationships between documents/entities | `productId` in an order line | How is it handled when the target data is renamed or deleted? |
| **Idempotency key** | Identifies a repeated operation submission | `(tenantId, requestId)` | Should a duplicate request return the previous result or be rejected? |

**One field can serve multiple roles**, but the roles are not automatically identical. For example, `_id` is the document identifier in MongoDB, but it is not necessarily the order code sent to the customer. Similarly, a field used as a shard key is not guaranteed to be a unique business key.

It is important to distinguish between **identity** and **equality**:

- Two documents having the same display name does not mean they are the same entity.
- Two documents having the same business code in two different tenants can both be valid.
- A document whose business code changes can still retain the same identity.
- Receiving the same event twice does not necessarily create two business records.

## 2. Business keys: meaningful, but not inherently immutable

Business keys are usually issued by the organization, a partner, or a business process. Some examples:

- `sku`: a seller's merchandise management code.
- `employeeCode`: an employee code per company policy.
- `invoiceNumber`: an invoice number belonging to an issuing unit and numbering sequence.
- `externalOrderId`: an order ID in a partner's system.
- `username`: a login name under a service's policy.
- `email` or `phone`: contact information, sometimes used for login.

Business keys have clear strengths: they are easy to recognize and useful in business communication, duplicate checking, search, reconciliation, and integration. However, you need to clarify the following properties.

### 2.1. Who creates the key and who can modify it?

A SKU may be entered manually by the seller, generated sequentially by the system, or imported from inventory software. If the seller is allowed to change the SKU, the system must decide whether changing the code preserves `productId` or creates a new product. Typically, changing the code only updates an attribute of the same entity rather than replacing its technical identity.

Codes from partners can also change when a partner migrates systems, merges data, or fixes errors. In such cases, external linkage keys must be paired with the **issuing source** and an update policy.

### 2.2. Is the key truly unique?

"Unique email" sounds straightforward, but in practice you must determine:

- Can one email be associated with multiple sub-accounts or multiple tenants?
- Are uppercase and lowercase letters treated as equivalent?
- What policy governs Unicode in the domain and local-part?
- When an account is deleted, can the email be reused immediately or must it be held during a waiting period?
- Can a person change their email? If they do, how do historical transactions reference them?

Do not assume that email, phone number, or legal name is an immutable human identity. These attributes can change, be shared, be revoked, or be reassigned. If you use them for login or reconciliation, you must define rules for proving ownership, normalization, and reuse.

### 2.3. Is the key scoped by time?

A contract code issued per year might only be unique by `(organizationId, year, contractNo)`. Code `001` in 2025 and code `001` in 2026 can be two valid contracts.

If you omit the year from the key definition just because you assume "`contractNo` must be unique", the system will block valid records. Conversely, if legal or business regulations require that a code never be reused, allowing duplicates after deletion is wrong.

## 3. Technical keys: keeping identity stable

Technical keys usually have no direct business meaning. For example:

~~~json
{
  "_id": "db-internal-opaque-id",
  "productId": "01992bd3-1e4d-7f0c-9c17-6c17d0a42210",
  "tenantId": "shop-17",
  "sku": "SP-001",
  "name": "Mechanical keyboard"
}
~~~

In this illustrative document:

- `_id` is the document identifier according to the chosen storage organization.
- `productId` is a technical ID used stably across APIs and references. It can be the same as `_id` if two ID layers are not needed.
- `tenantId` identifies the owning organization and the scope for many rules.
- `sku` is the business key; it can change according to business workflows.
- `name` is merely a descriptive attribute, unsuitable as an identity.

Having both `_id` and `productId` **is not mandatory**. If you maintain two identifiers, you must state a specific reason: for example, keeping internal storage IDs independent of the public API format, or needing to migrate between data stores without changing public IDs. Every additional ID brings extra indexes, mapping rules, and the risk of data drift.

### 3.1. What does a good technical key usually need?

- **Stability:** does not change when the name, SKU, or storage location changes.
- **Sufficient uniqueness within the target scope:** avoids collisions when multiple producers generate IDs concurrently.
- **Consistent transmission, storage, and comparison:** uniform data type and format across services.
- **Avoid embedding sensitive information in the ID unnecessarily:** public IDs should not expose government ID numbers, emails, or business model details.
- **A plan for scale and data ingestion:** do distributed IDs require a central sequence generator; are they safe when merging data?
- **Query compatibility:** the ID type affects index size, key length, and storage ordering depending on the engine.

### 3.2. Choosing a technical identifier format

| ID generation method | Strengths | Considerations |
|---|---|---|
| **UUID v4** | Distributed generation, hard to guess from sequential allocation | Relatively large size; randomness can affect locality of some indexes |
| **UUID v7** | Contains a timestamp component, roughly time-sortable | Still need to understand generation and collision mechanics; may leak approximate order/creation time |
| **ULID** | String format sortable by time when following the specification | Must standardize encoding, monotonicity within the same millisecond, and clock handling |
| **MongoDB ObjectId** | Fits the MongoDB ecosystem; generated distributedly in drivers | Does not represent exact wall-clock time or business identity; not a secret |
| **Auto-incrementing integer** | Short, human-readable, and offers good locality in some systems | Requires sequence coordination when distributed; predictable and can become a bottleneck |
| **Custom prefixed ID** | Easy to identify entity type, e.g., `prod_...` | Must ensure the generated portion is sufficiently unique with consistent format and validators |

No single format guarantees total correctness on its own. Even a UUID with a very low collision probability should still be combined with an appropriate key constraint at the storage layer, collision error handling, and a mechanism to detect duplicate requests.

**An ID is not a password or an access right.** Even if an ID is random, the service must still verify that the caller has permission to read or modify that resource.

## 4. Uniqueness scope: write it as a complete sentence

Saying "SKU is unique" is not enough to define an index. You must specify: **unique across which components, within which set of records, at what point in time, and under which comparison standard**.

Common patterns:

| Business requirement | Uniqueness scope | Example: are two identical values valid? |
|---|---|---|
| Platform-issued customer code | Across the entire customer set | No, if policy forbids reuse |
| Store-level SKU | `(tenantId, skuKey)` | Yes, when belonging to two different tenants |
| Employee code within a branch | `(companyId, branchId, employeeCodeKey)` | Yes, if in different branches and company policy allows it |
| Line number within an order | `(orderId, lineNumber)` | Yes, same lineNumber in a different order |
| Partner order code | `(providerId, externalOrderId)` | Yes, between two independent partners |
| Campaign coupon code | `(campaignId, couponCodeKey)` | Yes, if campaigns are different |
| SKU unique only among ACTIVE products | `(tenantId, skuKey)` on the subset `status = ACTIVE` | Possibly, among non-ACTIVE records depending on policy |
| Seat reservation in a screening | `(showtimeId, seatId)` on held/booked seats | No, for two valid bookings for the same seat |

Some cases must also account for **effective time intervals**. For instance, a meeting room cannot have two overlapping bookings during the same time range. A unique index on `(roomId, startAt)` only prevents two bookings with the exact same start time; it **does not block** a 09:00–10:00 booking and a 09:30–10:30 booking. Non-overlap rules require a dedicated data model and concurrency mechanism.

### Set-based uniqueness modeling

For each product `p` having `tenantId` and `skuKey`, the rule "SKU is unique within a tenant among active products" is expressed as:

\[
\forall p \ne q,\ 
(p.status = ACTIVE \land q.status = ACTIVE \land p.tenantId=q.tenantId)
\Rightarrow p.skuKey \ne q.skuKey
\]

Read in words: for any two distinct **ACTIVE** products belonging to the **same tenant**, their normalized SKU keys must differ.

This statement avoids three common misunderstandings: it does not forbid different tenants from using the same SKU; it does not compare raw unnormalized SKUs; and it applies only to the ACTIVE status. If the business demands that a code never be reused, remove the ACTIVE condition and track used codes in a registry with an explicit lifecycle.

## 5. End-to-end example: multi-tenant products

Consider an inventory management platform for multiple stores. A product has:

~~~json
{
  "_id": "opaque-document-id",
  "productId": "p-8472",
  "tenantId": "shop-17",
  "sku": " Sp-001 ",
  "skuKey": "SP-001",
  "name": "Mechanical keyboard",
  "status": "ACTIVE"
}
~~~

Here, `sku` can preserve how the user entered it for display purposes. `skuKey` is the **consistently normalized** value used for duplicate checking, code lookup, and building the unique index. The system must define the normalization steps prior to writing; an illustrative example could be trimming leading/trailing whitespace and uppercasing Latin characters using a fixed rule.

**Invariants to maintain:**

1. `productId` is the technical identifier, immutable throughout the product's lifetime.
2. `tenantId` is the ownership scope, never taken from the request payload if the caller is not authorized to choose a tenant.
3. Two ACTIVE products in the same tenant must not have the same `skuKey`.
4. Two different tenants are allowed to use the same `skuKey`.
5. Changing `sku` does not change `productId`, but the new code must be validated and references/business synchronization handled.
6. If non-ACTIVE products are allowed to share SKUs, there must be a defined rule when restoring them to ACTIVE.

A composite key is usually more sensible than assuming a SKU is inherently global. More importantly, you must recognize that **uniqueness scope and access scope are two separate concerns**: an index on `(tenantId, skuKey)` does not replace tenant authorization checks.

## 6. Normalizing business keys before evaluating uniqueness

Two strings that look nearly identical can be stored as different bytes:

~~~text
"SP-001"
"sp-001"
" SP-001 "
"SP-００１"   # full-width Unicode digits
"SP-001 "     # trailing space
~~~

If the business considers these the same code, a unique index on the raw string may fail to protect the intended rule.

### 6.1. Normalization policies must be explicitly published

A simple policy for ASCII-only SKUs might be:

1. Trim leading and trailing whitespace.
2. Allow only `A-Z`, `0-9`, and hyphens.
3. Convert ASCII letters to uppercase.
4. Enforce length limits and reject empty strings.
5. Store display `sku` and uniqueness-checking `skuKey` separately if needed.

~~~java
import java.util.Locale;
import java.util.regex.Pattern;

public final class SkuKey {
    private static final Pattern ALLOWED =
        Pattern.compile("[A-Z0-9-]{1,40}");

    private SkuKey() {}

    public static String from(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("SKU is required");
        }

        String normalized = raw.trim().toUpperCase(Locale.ROOT);

        if (!ALLOWED.matcher(normalized).matches()) {
            throw new IllegalArgumentException("Invalid SKU format");
        }

        return normalized;
    }
}
~~~

This is an **illustrative policy for ASCII SKUs**, not a universal solution for all languages or all identifiers. If Unicode is allowed, you must define Unicode normalization (NFC vs. NFKC), case folding, handling of lookalike characters, whitespace, and locale policies. Do not arbitrarily strip Vietnamese diacritics or collapse distinct characters unless the business permits it.

### 6.2. Distinguish normalization from semantic transformation

- Converting `"sp-001"` to `"SP-001"` can be valid when policy defines SKUs as case-insensitive.
- Stripping all hyphens into an empty string turns `"AB-12"` and `"A-B12"` into the same code; this is a business decision, not a harmless technical operation.
- Normalizing phone numbers to an international format requires region-aware parsing libraries; simply stripping non-numeric characters is insufficient to interpret numbers accurately.
- Emails have subtle rules around domains, local-parts, and provider behaviors. Do not blindly apply one provider's dot or plus-addressing rules to all addresses.

**The same normalization version must be used across all write paths**: APIs, imports, message consumers, migrations, and admin tools. If you update the normalization policy, anticipate the possibility that two previously distinct codes will collide after normalization.

## 7. Enforcing uniqueness in MongoDB

For an unsharded collection, MongoDB provides unique indexes to protect the uniqueness of indexed values within the collection. For example, requiring that two ACTIVE products in the same tenant cannot share a SKU:

~~~javascript
db.products.createIndex(
  { tenantId: 1, skuKey: 1 },
  {
    name: "uq_active_sku_per_tenant",
    unique: true,
    partialFilterExpression: { status: "ACTIVE" }
  }
);
~~~

Meaning:

- The combination `(tenantId, skuKey)` determines the comparison key.
- Only documents with `status: "ACTIVE"` fall within the scope of this unique index.
- One SKU can appear across multiple different tenants.
- Non-ACTIVE records can share the same SKU according to the index filter, but transitioning them back to ACTIVE will be checked.
- An index does not replace validation: every ACTIVE record must have valid, properly typed, and normalized `tenantId` and `skuKey`.

Sample data:

~~~javascript
db.products.insertMany([
  {
    _id: "doc-101",
    productId: "p-101",
    tenantId: "shop-17",
    sku: "SP-001",
    skuKey: "SP-001",
    name: "Mechanical keyboard",
    status: "ACTIVE"
  },
  {
    _id: "doc-102",
    productId: "p-102",
    tenantId: "shop-42",
    sku: "sp-001",
    skuKey: "SP-001",
    name: "Slim keyboard",
    status: "ACTIVE"
  }
]);
~~~

Both documents are valid because they belong to **two different tenants**. If you subsequently insert another ACTIVE document with `tenantId = "shop-17"` and `skuKey = "SP-001"`, the operation will be rejected by the unique index when the collection has the index operating as declared.

In a real system, you also need a constraint for `productId` matching its chosen scope. For example, if `productId` must be unique across the whole collection:

~~~javascript
db.products.createIndex(
  { productId: 1 },
  { name: "uq_product_id", unique: true }
);
~~~

If `productId` is only unique per tenant, replace this with an appropriate composite index and ensure APIs/reference relationships always carry `tenantId`. Do not let an "ID that looks random" substitute for a required uniqueness constraint.

### 7.1. Missing fields, `null`, and partial indexes

You cannot ignore missing data simply because an index has `unique: true`. For a single-field unique index in MongoDB, missing fields and `null` values affect the indexed key; you cannot automatically store unlimited documents missing that field. For compound indexes, combinations of values and missing fields also have specific behaviors.

There are three distinct design choices:

- **Require the key:** use schema validation and input checks so every constrained document has a valid value.
- **Apply uniqueness only to a subset:** use a partial index with a business-meaningful condition, such as `status = ACTIVE`.
- **Allow truly optional values:** explicitly define whether `missing`, `null`, an empty string, and a default value are treated as the same or different.

The partial index in the example relies on `status` and **does not automatically guarantee** that an ACTIVE document always has `skuKey`. A system with malformed data can still encounter conflicts on documents missing that field. Validation policies must be designed alongside indexes.

### 7.2. Soft delete and reactivation

Suppose product `p-101` with SKU `SP-001` is marked `DELETED`. Under the partial unique index, the system can create a new ACTIVE product `p-999` with the same SKU. Later, trying to restore `p-101` to ACTIVE will hit a conflict.

Therefore, you must explicitly decide:

- Is SKU reuse allowed after deletion?
- Is there a retention/hold period for the code?
- When a restore hits a code that is already in use, should the system rename the code, abort the operation, or merge data?
- Which product should historical orders still point to?

If a SKU **must never be reused** even after the product is deleted, a partial unique index on ACTIVE alone **does not meet the requirement**. In that case, you must keep the constraint across all records or maintain a registry/tombstone of issued codes.

### 7.3. Unique indexes and sharding

When a collection is sharded, MongoDB's unique index rules are constrained by the chosen shard key. You cannot assume an arbitrary unique index can enforce cluster-wide uniqueness. Under many configurations, a unique index must have the **shard key as a prefix**, and enforcing uniqueness on `_id` has important caveats when `_id` is not the shard key.

For example, if you choose a shard key starting with `tenantId`, verify whether the `(tenantId, skuKey)` index satisfies the constraints of your MongoDB version and sharding strategy. If the shard key is a different combination or uses hashed sharding, unique index options may be restricted.

Consequently, **uniqueness scope design and shard key selection must go hand in hand**. If you need global uniqueness on a key that cannot be enforced by an index in your topology, you must design a consistent key-allocation/claim mechanism, a different partitioning model, or an architectural change. Never promise "system-wide uniqueness" just because creating an index succeeded in an unsharded environment.

## 8. Checking duplicates in the service layer is insufficient under concurrency

A commonly seen implementation:

~~~text
1. SELECT to check whether the SKU already exists
2. If it does not exist, INSERT the product
~~~

Two near-simultaneous requests can both observe "does not exist" and then both write. This is a **check-then-act race**.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database
    A->>DB: Find SKU SP-001 (does not exist yet)
    B->>DB: Find SKU SP-001 (does not exist yet)
    DB-->>A: Not found
    DB-->>B: Not found
    A->>DB: Insert SP-001
    B->>DB: Insert SP-001
    DB-->>A: Success
    DB-->>B: Duplicate key (unique index)
~~~

If **there is no real uniqueness enforcement** at the write layer, both inserts can succeed. A pre-check query helps provide a friendly message, but it **is not the final safeguard**.

The proper handling with MongoDB when the constraint applies:

1. Normalize the SKU in the service.
2. Determine the tenant from the authenticated context.
3. Write the document.
4. Let the unique index block concurrent conflicts.
5. Catch the duplicate-key error in the service and map it to a meaningful business error, such as HTTP `409 Conflict`.
6. If the request can be retried, consider an idempotency key to distinguish a retried request from two separate creation requests.

Java/Spring pseudo-code example:

~~~java
public Product createProduct(CreateProductRequest request, TenantContext tenant) {
    String skuKey = SkuKey.from(request.sku());

    Product product = new Product(
        createTechnicalId(),
        tenant.id(),
        request.sku(),
        skuKey,
        request.name(),
        "ACTIVE"
    );

    try {
        return productRepository.insert(product);
    } catch (DuplicateKeyException exception) {
        throw new BusinessConflictException(
            "SKU is already in use in this store"
        );
    }
}
~~~

This is **illustrative flow code**; classes like `Product`, `TenantContext`, and business exceptions must be defined in a real project. If multiple unique indexes exist, distinguish which index caused the error so you do not return a misleading message (for example, a duplicate `productId` should not always be interpreted as a duplicate SKU). Do not rely on unstable database error message text as a business contract.

## 9. Partition keys differ from unique keys

Many distributed NoSQL systems use a partition/shard key to distribute data and route queries. Uniqueness constraints are a separate problem.

A good partition key requires considering:

- Is the cardinality of active key values high enough?
- Are reads and writes distributed evenly across keys?
- Could an extremely large tenant or product create a hot partition?
- Can critical queries locate the target partition efficiently?
- Does the key change frequently?
- Are index creation, transactions, and unique constraints restricted by the partitioning scheme?

For example, using `tenantId` as the partition key makes tenant-scoped queries convenient in some models, but a huge tenant can cause skewed load. Using `productId` provides better spread across many products, but aggregate queries per tenant may need to scan multiple partitions.

**Do not pick a shard key just because it is unique.** A highly unique key can still penalize critical queries; a query-friendly key can concentrate load in one place.

### 9.1. Distinguish limitations across database engines

| System / model | Where are identity and uniqueness typically guaranteed? | What to verify before designing |
|---|---|---|
| **MongoDB** | `_id`, unique indexes; subject to shard key constraints when sharded | Sharding mode, shard key prefix, partial indexes, `_id` scope |
| **Amazon DynamoDB** | Item primary key: partition key or partition key + sort key pair | Uniqueness of other attributes is not provided by GSIs; requires conditional writes or a claim/transaction pattern |
| **Apache Cassandra** | Primary key consisting of partition key and clustering columns, identifying a row | Writing the same primary key can upsert/overwrite; evaluate `IF NOT EXISTS` and lightweight transaction costs when unique creation is required |
| **Redis** | Depends on data type and conditional commands like `SET NX` | A Redis key/lock does not automatically serve as a durable source of truth for another DB's business invariants |
| **Graph DB** | Depends on the engine, constraints on node/edge properties | Node type names, label scopes, and unique constraint semantics |

In DynamoDB specifically, a table with `PK = tenantId` and `SK = productId` only enforces uniqueness for the **pair** `(tenantId, productId)` of that item. It does not prevent two items in the same tenant from sharing the same `skuKey` field. If the SKU must be unique, you can design a claim item keyed by `(tenantId, skuKey)` using appropriate conditional writes/transactions, or change how primary keys are constructed. A global secondary index does not automatically enforce uniqueness on indexed values.

### 9.2. Example composite key design in DynamoDB

An application might store an item with:

~~~text
PK = TENANT#shop-17
SK = PRODUCT#p-101
skuKey = SP-001
~~~

The pair `(PK, SK)` uniquely identifies the item, but product `p-102` with `SK = PRODUCT#p-102` and the same `skuKey = SP-001` can still be created unless the application adds a blocking mechanism.

Another pattern uses a dedicated claim item:

~~~text
PK = TENANT#shop-17
SK = SKU#SP-001
ownerProductId = p-101
~~~

The application uses a **conditional create** so only one request wins this claim, combined with a transaction to coordinate creating both the product and the claim if atomicity is required. You must also design the paths for **SKU changes, deletion/restoration, retries, and partial failures**; a claim item that is not updated in sync will cause the system to report a code as taken even when its corresponding owner is no longer valid.

This is a **modeling pattern**, not a complete DynamoDB command. Conditions, transaction limits, and read/write consistency guarantees must be checked against the documentation of the actual service version.

## 10. Identifiers in relationships between documents

In NoSQL, references do not inherently carry foreign keys as in relational databases. Therefore, choosing the right reference key is critical.

Suppose an order stores:

~~~json
{
  "orderId": "ord-7008",
  "tenantId": "shop-17",
  "lines": [
    {
      "productId": "p-101",
      "skuAtPurchase": "SP-001",
      "nameAtPurchase": "Mechanical keyboard",
      "quantity": 2,
      "unitPriceMinor": 450000
    }
  ]
}
~~~

In this example:

- `productId` identifies the corresponding product by its stable identity.
- `skuAtPurchase`, `nameAtPurchase`, and `unitPriceMinor` store a **snapshot of transaction data**, because the product's current attributes may change later.
- `tenantId` attached to the order expresses ownership scope; if `productId` is only unique per tenant, reference lookups must include `(tenantId, productId)`.

If you use the SKU directly as the sole reference, changing the SKU can prevent old orders from finding the product, or worse, point to a different product when the code is reused.

### When target data is deleted

The design must specify:

- Is hard deletion of a referenced record allowed?
- Do old orders still need to display the purchased product?
- Are soft deletes, tombstones, or snapshot data used?
- How are orphaned references handled?
- Are transactions or conditional updates needed when updating multiple documents?

Do not assume a technical key automatically guarantees referential integrity. It provides the **foundation for stable identification**; existence and consistency policies remain the responsibility of the application and database design.

## 11. Changing a business key while preserving identity

Suppose a store changes product `p-101`'s SKU from `SP-001` to `KB-001`. The sensible flow:

~~~text
productId = p-101             (unchanged)
tenantId  = shop-17           (unchanged)
sku       = SP-001 -> KB-001  (changed)
skuKey    = SP-001 -> KB-001  (normalized and uniqueness checked)
~~~

Steps to consider:

1. Verify the actor has permission to change the code within the right tenant.
2. Normalize the new code using the same policy as creation.
3. Check relevant business rules, e.g., whether the SKU is involved in in-flight orders.
4. Use an update operation protected by the database's uniqueness mechanism against concurrent updates.
5. If syncing with other systems, emit an event carrying the stable `productId` along with old/new code details per contract.
6. Retain change history or aliases if external systems might still reference the old code.

Example update in MongoDB:

~~~javascript
db.products.updateOne(
  { tenantId: "shop-17", productId: "p-101", status: "ACTIVE" },
  {
    $set: {
      sku: "KB-001",
      skuKey: "KB-001"
    }
  }
);
~~~

This command illustrates the **value transition**; the application must handle `matchedCount = 0`, uniqueness errors, user permissions, and concurrent conflicts. If multiple writers can modify the record, add a version/optimistic concurrency mechanism so a stale operation does not overwrite a newer one.

### Aliases and reusing old codes

If external systems continue sending `SP-001` for a few months, you can maintain an alias table/collection:

~~~json
{
  "tenantId": "shop-17",
  "aliasKey": "SP-001",
  "productId": "p-101",
  "validFrom": "2026-10-01T00:00:00Z",
  "validTo": null
}
~~~

However, the system must have clear rules if another product later wants to reuse `SP-001`: is the old code still an active alias or has it been released? Is overlap between an **alias** and a **current code** allowed? If not, you need a shared uniqueness space or a claim mechanism capable of checking both types, not just separate unique indexes per collection.

## 12. Business keys from external systems

When receiving events or importing data from partners, a single `externalId` is rarely enough to form a unique identifier:

~~~json
{
  "provider": "marketplace-A",
  "externalOrderId": "12345",
  "tenantId": "shop-17",
  "orderId": "ord-7008"
}
~~~

You must determine the actual scope of `externalOrderId`:

- Is it unique across an entire `provider`?
- Is it issued independently per seller/account on the partner's side?
- Is it preserved across test and production environments?
- Can the partner reuse or change it?
- Is the same code sent when an event is redelivered?

The definition might need to be `(provider, providerAccountId, externalOrderId)` instead of `externalOrderId` alone.

### Mapping records are a business asset

An integration model might maintain:

~~~json
{
  "sourceSystem": "marketplace-A",
  "sourceAccount": "seller-17",
  "sourceId": "12345",
  "internalOrderId": "ord-7008"
}
~~~

The mapping set must have a unique constraint matching the defined source scope. `internalOrderId` preserves the internal system identity, allowing partners to change code formats or integration systems to be upgraded without rewriting every internal reference.

When two events refer to an order, the application must know whether they describe the **same entity** or two distinct entities colliding due to an overly narrow scope. This is an integration contract decision and cannot be solved by generating a new UUID for every event.

## 13. An idempotency key does not replace a business key

An order creation request may succeed on the server, yet the client loses connectivity before receiving the response. The client resends the same request. If the server generates a new `orderId` and writes again, the system may create two orders even though the user only intended to create one.

An **idempotency key** identifies the re-execution of **the same logical operation**:

~~~http
POST /orders
Idempotency-Key: req-8da3e77a
Content-Type: application/json

{"cartId":"cart-451"}
~~~

The system must define the **key scope**, such as `(tenantId, clientId, idempotencyKey)`, the retention duration for the result, which parameters belong to the original request, and how to handle the same key reused with a different payload.

One way to view it:

| Key type | Question it answers | Example |
|---|---|---|
| `orderId` | "Which order is this?" | `ord-7008` |
| `externalOrderId` | "What does the partner call this order?" | `12345` within the right source/account |
| `idempotencyKey` | "Is this the same order-creation request being retried?" | `req-8da3e77a` |
| `tenantId` | "Which organization scope does this operation belong to?" | `shop-17` |

For idempotent requests, the server can persist an `IN_PROGRESS / COMPLETED` state along with the response or determined result; retries must be synchronized so they do not concurrently proceed to create duplicates. An idempotency key should not be treated as a permanent business key if it has a limited retention TTL, nor does it replace a uniqueness constraint for real order codes.

## 14. Technical keys, authorization, and privacy

A common security vulnerability is querying a resource by its public ID without scoping by tenant:

~~~javascript
// Missing tenant scope in a multi-tenant API.
db.products.findOne({ productId: "p-101" });
~~~

A query better suited to a tenant-scoped model looks like:

~~~javascript
db.products.findOne({
  tenantId: authenticatedTenantId,
  productId: "p-101"
});
~~~

`authenticatedTenantId` must come from an authenticated and authorized context, never trusted directly from a client-supplied parameter without verification. Random, hard-to-guess IDs are **not enough** to prevent cross-tenant data leaks.

In addition:

- Do not embed sensitive personal information into public IDs unnecessarily.
- Do not rely on "nobody can guess this UUID" as access control.
- Do not use a mutable business key like email as a system-wide reference key when a more stable option exists.
- Consider logging/auditing implications when returning business keys containing sensitive data.
- If an identifier embeds a timestamp or sequential number, decide whether leaking approximate operational scale is acceptable.

Indexes speed up data retrieval and prevent certain collisions, but they **do not enforce access policies on their own**.

## 15. Which invariants cannot be protected by a simple unique index?

### 15.1. Non-overlapping time intervals

Two bookings for the same room must not overlap:

~~~text
Booking A: room 7, 09:00–10:00
Booking B: room 7, 09:30–10:30
~~~

Even though the two bookings have different `bookingId`s and different `startAt` times, they still conflict. A unique index on `(roomId, startAt)` will not stop them.

Solutions depend on the model: splitting into fixed slots with unique keys, conditional reservations, logical locks, or DB-supported transactions/constraints. You must also account for concurrent requests and cancellation/release rules.

### 15.2. One active account per verified identity

A rule like "each person may have only one account" cannot be inferred from email, because one person can have multiple emails and multiple people can share a contact address. Identity must be defined according to authentication policies and applicable regulations; a unique index only protects an attribute **already designated as a key**.

### 15.3. Gapless sequential numbering

The requirement "sequential numbers with no gaps" differs from "unique numbers". In distributed systems, sequential numbering can create hot spots, and rollbacks or retries can leave gaps; a unique constraint does not guarantee a contiguous sequence. If invoice numbers are subject to strict regulations, design a dedicated numbering, period-closing, and voiding workflow rather than assuming UUIDs or auto-increment will suffice.

### 15.4. Records created at most once across their entire lifetime

If you hard-delete a document and later recreate it with the same business key, the collection's unique index no longer sees the old record. To forbid reuse permanently, you must retain history or keep a tombstone/registry for as long as required.

## 16. Migrating from a natural key to a technical key in an existing system

A system might initially use `sku` as `_id`:

~~~json
{
  "_id": "SP-001",
  "name": "Mechanical keyboard"
}
~~~

Once multi-tenancy and SKU editing are introduced, this model causes conflicts:

- Two tenants both use `SP-001`.
- Editing a SKU alters the storage identity, breaking references.
- Legacy events or URLs still using `SP-001` no longer clearly identify which product they mean.
- Load distribution may be suboptimal if the identifier is tied to business rules.

A migration plan might include:

1. **Define the target model:** immutable `productId`, explicit `tenantId`, `skuKey`, and concrete uniqueness scope.
2. **Audit existing data:** find duplicate, missing, or mistyped SKUs, codes that collide after normalization, or records missing a tenant.
3. **Generate technical identifiers for each entity:** ensure idempotency across migration retries; record the `oldKey -> newId` mapping.
4. **Update readers and APIs:** support the new identifier, with temporary backward compatibility for old codes if needed.
5. **Switch writers:** all new write paths use the new model, normalization rules, and properly scoped uniqueness.
6. **Migrate references:** update or backfill reference keys in orders, events, caches, and integrated systems according to plan.
7. **Create appropriate indexes/validators:** tighten constraints only after data and write paths meet the conditions, checking sharding restrictions.
8. **Observe and retire old keys:** monitor legacy consumers, lookup errors, code collisions, and conflicts; remove compatibility paths once no dependencies remain.

In MongoDB, a document's `_id` is immutable once created. If you want to change `_id`, you cannot treat it as a simple update; you may have to create a new document, update references, and transition storage in a controlled manner. Thus, using a business key as `_id` has long-term consequences.

### Commonly overlooked migration pitfalls

If `"SP-001"` and `"sp-001"` previously coexisted, deploying an uppercased `skuKey` turns both into `SP-001`. Creating the unique index will fail or block new writes. You need a practical conflict-resolution policy: merge, rename, separate by tenant, or quarantine invalid records. Never blindly delete duplicate records without confirming they represent the same entity.

## 17. API design when both business keys and technical keys exist

An API should generally use the technical ID for direct operations on an entity:

~~~http
GET /tenants/shop-17/products/p-101
PATCH /tenants/shop-17/products/p-101
~~~

Searching by SKU serves as a lookup capability:

~~~http
GET /tenants/shop-17/products?sku=SP-001
~~~

This separation offers several benefits:

- URLs identified by `productId` do not change when the SKU changes.
- Users can search for products by their familiar business SKU.
- When a SKU is reused per policy, historical links using `productId` still point to the right entity.
- The system easily distinguishes **ID not found** from **code not found**.

However, if the architecture uses tenant-scoped IDs, routes and every query must carry the proper tenant. Do not assume `productId` is automatically global if policy only guarantees uniqueness within a tenant.

**Suggested status codes:**

- `400 Bad Request`: the code fails input format validation.
- `404 Not Found`: the resource does not exist within the scope the caller is permitted to access; security policies may mask access-denial differences.
- `409 Conflict`: the new business code conflicts with a uniqueness constraint.
- `422 Unprocessable Content`: the API contract may use this for syntactically valid requests that fail business-semantic conditions, depending on system conventions.

These codes are API design suggestions; align them with your product's overall error conventions.

## 18. Common design mistakes

**"Having `_id` means we don't need to think about business keys."** `_id` identifies the document, but it does not stop two products in the same tenant from having the same SKU. SKU invariants require their own constraint.

**"Making SKU unique across the whole collection is definitely right."** In multi-tenant systems, each tenant may be allowed to share codes. You must specify the exact `(tenantId, skuKey)` scope.

**"I already queried for duplicates before inserting."** Two concurrent requests can both pass the query check. Write-layer constraints and concurrency error handling are the essential protection.

**"UUID is the primary key, so no other indexes are needed."** UUID handles identity, but queries by business code and uniqueness constraints on that code still must be designed.

**"Using a hash key automatically gives cluster-wide uniqueness."** Hashing maps keys to partitions; uniqueness still depends on primary keys, indexes, conditional writes, and engine rules.

**"Email is always an immutable user identifier."** Emails can change, be shared, and have varying comparison policies. Using a stable `userId` for references is usually far less risky.

**"With soft delete, old codes can be reused safely."** Reusability depends on restore workflows, aliases, historical references, and lifecycle rules.

**"Just adding `tenantId` to the document isolates the data."** Every read, write, search, cache, and authorization check must consistently enforce the tenant. An index is not authorization.

**"Just generate a new ID on every import."** Importing the same entity twice can create duplicate records. You need properly scoped source-key mapping or an appropriate idempotency mechanism.

**"Changing a business key is just updating one field."** That code may be used in integrations, events, historical data, caches, or legacy URLs. Review the full reference contract.

## 19. Applied exercises

### Exercise A — Employee codes across multiple companies

An HR SaaS platform serves two companies, A and B. Both have an employee with code `NV-100`.

**Question:** Is it appropriate to use `employeeCode` as the collection-wide `_id`? What should the uniqueness scope be?

**Reasoning:** If codes are issued independently by each company, `employeeCode` is not globally unique. Use a stable technical `employeeId` and enforce uniqueness on `(companyId, employeeCodeKey)`. Rules for code changes and reuse after employee departure must be defined separately.

### Exercise B — Two requests registering the same username

Two near-simultaneous requests attempt to register `"Minh"` and `"minh"`. Policy requires usernames to be case-insensitive across the entire application.

**Question:** What must the system protect?

**Reasoning:** Normalize both into `usernameKey` using the published policy; enforce a system-wide unique constraint. Checking in the service layer can provide early feedback, but it is not enough; you must handle duplicate-key errors under concurrent writes. Do not extrapolate the username policy to emails or legal names.

### Exercise C — Campaign-specific coupon codes

Marketing runs two campaigns, `SUMMER` and `WINTER`, and wants both to have the code `WELCOME`.

**Question:** Which unique index accurately expresses the requirement?

**Reasoning:** If the code is entered in a context where the campaign is already selected, `(campaignId, couponCodeKey)` may be the right scope. If users enter the code into a generic checkout box without picking a campaign, two identical codes create ambiguity; you may need uniqueness across all currently active campaigns or an explicit resolution rule.

### Exercise D — Product code allowed to change

A product already appears in 5,000 order lines. The seller changes its SKU.

**Question:** If order lines reference the SKU, what can go wrong? What should be stored in the order line?

**Reasoning:** The old SKU may become unresolvable or be reused for a different product. Store the stable product identifier (and tenant if needed) along with a snapshot of the code, name, and price at the time of purchase to keep transaction history meaningful.

### Exercise E — Ingesting data from two partners

Two marketplaces both emit order events with `externalOrderId = "123"`. One marketplace also has multiple seller accounts.

**Question:** Which mapping key prevents duplicate imports without merging unrelated orders?

**Reasoning:** You must identify the true source and scope: at least `(provider, externalOrderId)` or `(provider, providerAccountId, externalOrderId)`. Technical `internalOrderId` serves as the stable internal identity. Event retries can use the same mapping combined with proper idempotency.

## 20. A decision workflow for designing NoSQL keys

When creating a new entity or collection, you can follow this sequence:

1. **Define entity identity:** what makes two records the same object over time?
2. **List business keys:** who issues them, who uses them, and where can they change, be reused, or collide?
3. **Write out the uniqueness scope:** global, per tenant, per organizational branch, per campaign, per status, or per time interval.
4. **Define the comparison standard:** casing, Unicode, whitespace, diacritics, formatting, and handling of missing values.
5. **Choose a stable technical identifier:** consider generation method, API format, privacy, and migration readiness.
6. **Choose the partition/shard key based on access patterns:** while checking the engine's uniqueness limits and transaction capabilities.
7. **Place constraints at the write layer:** unique index, conditional write, claim/transaction, or another suitable mechanism accounting for concurrent requests.
8. **Design references and history:** choose reference IDs, snapshots, aliases, soft deletes, and restore policies.
9. **Design imports and integrations:** scope of external IDs, duplicate handling, and idempotency.
10. **Test edge cases:** two concurrent requests, code changes, duplicate imports, reuse after deletion, sharding, and normalization policy updates.

You can document the key design decisions with a concise contract:

~~~yaml
entity: Product
technicalIdentity:
  field: productId
  stability: immutable
businessIdentity:
  displayField: sku
  normalizedField: skuKey
  scope: [tenantId]
  appliesWhen: "status == ACTIVE"
  reuseAfterDelete: "allowed only after explicit business review"
storageIdentity:
  mongoIdField: _id
references:
  orderLine: [tenantId, productId]
concurrency:
  enforcement: "unique index or equivalent mechanism supported by topology"
  conflictResponse: "409 for duplicate active SKU"
normalization:
  policy: "trim + uppercase ASCII; validate format"
lifecycle:
  skuCanChange: true
  productIdCanChange: false
~~~

This is a **contract expression template**, not a YAML configuration automatically executed by MongoDB or a framework. Each component must be translated into consistent code, indexes, validators, and operational procedures.

The core mindset of this lesson is that **business keys express an organization's identification rules, technical keys keep identity stable, and uniqueness scope states precisely which records cannot share a value**. In NoSQL, this must be designed explicitly because data partitioning schemes and uniqueness guarantees vary widely across database engines. Choosing the right keys keeps data consistent as the system scales across multiple tenants, concurrent write streams, multiple providers, and evolving business processes.
