# Identifier Conventions, Field Naming, and Contract Documentation

NoSQL is often described as having a **flexible schema**. That does not mean an application is free to store the same attribute under arbitrary names and types. When APIs, workers, import jobs, and analytics services share a collection, field names and data types form a **shared contract**. If one service renames `priceMinor` to `priceAmount`, its writes may still succeed while another service keeps reading the old field and computing wrong results.

Three core design questions:

1. **Identity:** Which key identifies a record? Is that key immutable, unique, and used consistently?
2. **Field names and types:** What does each value mean, which BSON/JSON type represents it, what is its unit, and what are its missing/null rules?
3. **Contract:** Who owns, writes, reads, validates, and changes the structure? How are new versions rolled out without breaking existing applications?

This lesson is part of **Data Types and Schema** in **NoSQL Databases**. Technical examples use MongoDB, BSON, and Java/Spring; the principles also apply to other document, key-value, and distributed NoSQL stores. Always verify the indexing, validator, transaction, and sharding rules of your actual engine before applying them.

## 1. A Seemingly Simple Document Carries Many Contracts

Suppose a multi-tenant commerce platform stores this document:

~~~javascript
{
  _id: "prod_01J9QK7M8X6V2N3P4R5T6W7Y8Z",
  tenantId: "shop-17",
  sku: "kb-red",
  skuKey: "KB-RED",
  name: "Red mechanical keyboard",
  status: "ACTIVE",
  price: {
    amountMinor: NumberLong("350000"),
    currency: "VND"
  },
  tags: ["keyboard", "mechanical"],
  dimensions: {
    widthMm: 360,
    heightMm: 42,
    depthMm: 130
  },
  createdAt: ISODate("2026-11-14T08:00:00Z"),
  updatedAt: ISODate("2026-11-14T08:00:00Z"),
  schemaVersion: 2
}
~~~

Questions that cannot be answered from BSON field names alone:

- Is `_id` exposed as the API ID, or strictly internal?
- Must `tenantId` come from the authenticated caller?
- Can `sku` change; which algorithm normalizes `skuKey`?
- Can two stores both use `KB-RED`?
- `price.amountMinor` is a 64-bit integer; can currency vary per product?
- Can `tags` be missing in legacy documents, and can it be `null`?
- Are `createdAt` and `updatedAt` client-supplied or server-assigned?
- Does a schema v1 reader understand `price` in schema v2?

Without documenting these rules, a “flexible schema” turns into **schema drift**: data keeps saving while producers and consumers interpret it differently.

### Contract Layers

~~~mermaid
flowchart TD
    A["HTTP API / Events"] --> B["Request validation and DTOs"]
    B --> C["Domain invariants + ownership"]
    C --> D["Persistence mapping"]
    D --> E["NoSQL document + indexes + validator"]
    E --> F["Read models, cache, analytics"]
    G["Data contract + versions + migrations"] --> A
    G --> B
    G --> C
    G --> D
    G --> E
    G --> F
~~~

A complete contract spans four dimensions: **structure**, **semantics**, **ownership**, and **evolution**. Storage validators protect many structural rules, yet cannot replace domain logic, authorization, or migration strategies.

## 2. Types of Keys That Must Not Be Conflated

| Key | Role | Examples | Crucial rule |
|---|---|---|---|
| **Technical ID** | Stable entity identifier | `_id`, UUID | Never changes when name or business code changes |
| **Business key** | User/external-facing code | SKU, `employeeCode` | May change; uniqueness scope must be explicit |
| **Normalized key** | Consistent business matching | `skuKey` | Identical algorithm across all writers |
| **Scope key** | Identifies owner or namespace | `tenantId` | Must be authorization-checked |
| **Reference key** | Points to a related entity | `customerId`, `productId` | Keep ID type and scope consistent |
| **External ID** | Maps external identity | `externalOrderId` | Usually needs provider/account namespace |
| **Idempotency key** | Identifies retried requests | `requestId` | Same intent must reuse the same key |
| **Partition/shard key** | Distributes data and load | `tenantId`, composite key | Chosen by access pattern, not uniqueness alone |

One field can serve multiple roles, yet **having a unique ID does not make it a good shard key**, and **a business key that looks unique is not automatically an immutable identifier**.

### Identity Differs from Current Attributes

A `Product` that changes its name or SKU is still the same `Product`. If product names serve as foreign references, renaming breaks links. Using a stable ID keeps historical `OrderLine`s pointing to the right `Product` even as the catalog changes.

**An ID is not a password.** Even if UUIDs are hard to guess, APIs must still verify the caller is authorized for that ID and tenant.

## 3. Choosing an ID Format and Keeping Types Consistent

Common formats:

| Format | Advantages | Considerations |
|---|---|---|
| UUID v4 | Distributed generation, no central counter | Size and index locality impact |
| UUID v7 | Time-ordered prefix, near-chronological sorting | Does not guarantee strict total order across all nodes |
| ULID | Time-sortable string if generated properly | Clock, encoding, monotonicity, and uniqueness |
| MongoDB `ObjectId` | Native BSON and MongoDB driver support | Do not treat as a secret or exact high-precision timestamp |
| Auto-increment integer | Short, human-readable | Sequence generator can bottleneck; predictable IDs |
| Prefix + opaque ID | Distinguishes entity types such as `prod_...` | Prefix alone does not guarantee uniqueness |

In this document, `_id` is a **BSON string** prefixed with `prod_`. If a project chooses BSON `ObjectId`, state that explicitly and align writers, readers, and API mappers.

Two documents:

~~~javascript
{ _id: ObjectId("507f1f77bcf86cd799439011") }
{ _id: "507f1f77bcf86cd799439011" }
~~~

have `_id` in two **different BSON types**. Querying with a string is not equivalent to querying with an `ObjectId`:

~~~javascript
db.products.findOne({
  _id: ObjectId("507f1f77bcf86cd799439011")
});

db.products.findOne({
  _id: "507f1f77bcf86cd799439011"
});
~~~

Never blindly convert IDs by stringifying and assuming all documents share the same type. When importing or merging datasets, contracts must protect uniqueness, old–new ID mappings, and all references.

### One ID or Two?

Some systems store both an internal `_id` and a public `productId`. That makes sense when swapping storage engines without altering API IDs, or when the two ID layers have separate lifecycles. However, it adds an extra index and the burden of keeping mappings consistent.

If `_id` fits well enough, use one stable identity and map field names at boundaries:

~~~text
Storage:  _id = "prod_01..."
API JSON: id = "prod_01..."
Event:    productId = "prod_01..."
~~~

Field names may differ across boundaries, yet they must point to **one entity identifier**.

## 4. Uniqueness Scope of Business Keys

“SKU must be unique” is insufficient to design an index. In a multi-tenant platform, two stores may independently create SKU `KB-RED`.

An unambiguous rule:

> Two distinct `Product`s belonging to the same `tenantId` must not share the same `skuKey`.

This maps to the composite key `(tenantId, skuKey)`. Depending on business rules, the constraint may cover all `Product`s, only `ACTIVE` products, or all codes ever issued historically.

Examples:

| Scenario | Valid? |
|---|---|
| Shop A, SKU `KB-RED`; Shop B, SKU `KB-RED` | Yes, if scoped per tenant |
| Shop A, two `ACTIVE` Products with SKU `KB-RED` | No |
| Shop A, `ARCHIVED` Product then new Product with same SKU | Depends on SKU reuse policy |
| Two providers both use `externalOrderId = 123` | Yes, if ID is unique only per provider |
| Two bookings for the same seat in different showtimes | Yes |
| Two active bookings for the same seat in the same showtime | No, violates reservation invariant |

Also distinguish **key uniqueness** from **operation idempotency**. A unique index on SKU blocks creating two duplicate products, yet if a client retries the same request after a timeout, the server must decide whether to return the prior result or raise a conflict. Idempotency has its own contract for namespace, TTL, and payload matching.

## 5. Normalizing Business Keys Before Comparison

The strings:

~~~text
"KB-RED"
"kb-red"
" KB-RED "
~~~

may represent the same logical SKU. Do not let each service invent its own comparison logic.

An illustrative ASCII SKU policy:

1. Trim leading/trailing whitespace.
2. Uppercase Latin letters.
3. Allow only `A-Z`, `0-9`, and hyphens.
4. Cap length at 40 characters.
5. Store `sku` for display, `skuKey` for matching/uniqueness.

~~~java
import java.util.Locale;
import java.util.regex.Pattern;

public final class SkuKey {
    private static final Pattern ALLOWED =
        Pattern.compile("[A-Z0-9-]{1,40}");

    private SkuKey() {}

    public static String from(String value) {
        if (value == null) {
            throw new IllegalArgumentException("SKU required");
        }

        String key = value.strip().toUpperCase(Locale.ROOT);

        if (!ALLOWED.matcher(key).matches()) {
            throw new IllegalArgumentException("Invalid SKU");
        }

        return key;
    }
}
~~~

This rule fits only ASCII SKUs under that specific alphabet. Never reuse it verbatim for emails, personal names, or general Unicode text. When supporting Unicode, define normalization, case folding, locale, and confusable characters. Changing the algorithm can cause two previously distinct codes to collide after normalization; migrations must detect and resolve collisions.

## 6. Naming Collections and Fields Consistently

A Java + MongoDB project might adopt:

| Element | Suggested convention | Examples |
|---|---|---|
| Collection | Plural noun, lowercase | `products`, `orders` |
| Field | `lowerCamelCase` | `tenantId`, `createdAt` |
| Reference ID | `Id` suffix | `customerId`, `providerId` |
| Comparison key | `Key` suffix | `skuKey`, `usernameKey` |
| Timestamp | `At` suffix | `confirmedAt`, `expiresAt` |
| Calendar date | `Date` suffix | `birthDate`, `dueDate` |
| Duration | Unit in name | `timeoutMs`, `leaseSeconds` |
| Size/distance | Explicit unit | `sizeBytes`, `distanceMeters` |
| Money | Value and unit | `price.amountMinor` + `currency` |
| Boolean | True/false predicate name | `isPublished`, `requiresApproval` |
| Enum | Stable state code | `status: "ACTIVE"` |
| Array | Plural noun | `tags`, `orderLines` |
| Version | Specify version kind | `schemaVersion`, `aggregateVersion` |

Either `camelCase` or `snake_case` works as long as all parties agree and mappers align. Avoid storing `created_at` in one collection and `createdAt` in another for the same concept without reason.

### Avoid Overly Generic Names

`value`, `data`, `flag`, `time`, `date`, and `price` rarely convey type and semantics. For example, `timeout` does not state milliseconds vs. seconds; `price` does not state currency or rounding rules.

### Dots and Dollar Signs in Field Names

MongoDB uses dots for **nested path access** and `$` for operators. Some versions allow storing field names containing those characters in specific contexts, yet limitations and friction remain across queries, imports/exports, and tooling.

For ordinary fields, avoid literal keys containing `.` or starting with `$` so they are never confused with query paths or operators. Prefer:

~~~json
{
  "contact": {
    "email": "demo@example.invalid"
  }
}
~~~

over storing a literal key named `"contact.email"` when modeling a nested object.

## 7. Nested Paths Are Part of the Contract

Fields describing a single value object can be grouped together:

~~~javascript
{
  price: {
    amountMinor: NumberLong("350000"),
    currency: "VND"
  },
  dimensions: {
    widthMm: 360,
    heightMm: 42,
    depthMm: 130
  }
}
~~~

Query using dot notation:

~~~javascript
db.products.find({
  "price.currency": "VND",
  "price.amountMinor": { $gte: NumberLong("300000") }
});
~~~

Changing `price.amountMinor` to `price.minorUnits` impacts queries, indexes, aggregations, mappers, APIs, and consumers. Thus **renaming a field is never just a Java variable refactor**.

Nested objects also need nullability definitions: must `price` always be an object or can it be null? If `price` is an object missing `currency`, what happens?

## 8. BSON Types Differ from JSON Types

JSON commonly uses string, number, boolean, array, object, and null. MongoDB uses **BSON**, adding `ObjectId`, `Date`, `Int32`, `Int64`, `Decimal128`, `Binary`, and more.

| Meaning | Appropriate storage type | Notes |
|---|---|---|
| String ID | BSON string | Never mix with `ObjectId` |
| Quantity | BSON int or long | Document bounds and Java types |
| Money in minor units | BSON long | Paired with currency and scale rules |
| Exact decimal | `Decimal128` per domain | Avoid binary `double` rounding drift |
| Absolute instant | BSON Date | Store UTC; convert for display timezone |
| Flag | BSON bool | `false` differs from missing |
| Enum | BSON string | Stable codes, not translated UI labels |
| List | BSON array | Element type, length, and order rules |
| Nested value | BSON object | Validate child fields |
| Binary | BSON binary or external storage | Watch size limits and security |

In JavaScript, `Number` has a bounded safe integer precision; BSON `Int64` has a wider range. When returning HTTP JSON to JavaScript clients, if integers may exceed safe range, define an explicit serialization rule (such as strings for certain values) rather than converting every `Int64` to a JavaScript number blindly.

### BSON Extended JSON Is Only a Typed Encoding

~~~json
{
  "price": {
    "amountMinor": { "$numberLong": "350000" },
    "currency": "VND"
  },
  "createdAt": {
    "$date": "2026-11-14T08:00:00Z"
  }
}
~~~

This is an Extended JSON example. Public HTTP APIs are not required to expose this Extended JSON structure; define a dedicated **API contract**.

## 9. Unit and Monetary Conventions

A numeric field without a clear unit easily causes logic bugs:

~~~javascript
{
  timeoutMs: 3000,
  leaseSeconds: 45,
  distanceMeters: 5000,
  widthMm: 360,
  temperatureC: 24.5,
  sizeBytes: NumberLong("1048576")
}
~~~

When units can vary per entity, an object representation can be used:

~~~json
{
  "serviceRadius": {
    "value": 5,
    "unit": "km"
  }
}
~~~

Each approach has trade-offs. Unit suffixes are simple and easy to query when the unit is fixed; unit objects are flexible yet require validation and conversion rules.

For money:

~~~javascript
{
  price: {
    amountMinor: NumberLong("350000"),
    currency: "VND"
  }
}
~~~

Define minor units per currency and business rules—never assume every currency has two decimal places. Never sum values of different currencies just because both use numbers.

Changing `timeoutSeconds` to `timeoutMs` is not just a rename: multiply by the conversion factor, check rounding/overflow, and update every consumer.

## 10. Timestamps Must Have Clear Semantics

| Field | Common meaning |
|---|---|
| `createdAt` | When the record/entity was created |
| `updatedAt` | When the record was last updated |
| `confirmedAt` | When the business action was confirmed |
| `eventTime` | When the event occurred at the source |
| `ingestedAt` | When the system received the event |
| `effectiveFrom` | When a rule takes effect |
| `expiresAt` | Expiration instant |
| `deletedAt` | Soft-deletion timestamp |
| `birthDate` | Calendar date, not necessarily with time |

Absolute instants should typically be stored as BSON `Date` in UTC and converted to local timezones at the presentation layer. Never store `"14/11/2026 15:00"` without a timezone and hope every service guesses right.

**Calendar dates** like birthdates have different semantics from instants. Use ISO `YYYY-MM-DD` strings or dedicated date types, with explicit conversion rules if needed.

### Event Time Differs from Ingestion Time

A device records an event at 08:00 while offline and uploads it at 09:00. If a dashboard asks “when did the event happen?”, use `eventTime`; if it asks “when did the platform receive it?”, use `ingestedAt`. A single vague `createdAt` skews reports.

### TTL Is Not a Business Deadline

If a reservation expires at 10:00, booking logic must enforce expiration on the write path. Background TTL cleanup runs asynchronously and does not guarantee deletion at the exact millisecond.

## 11. Null, Missing, Empty, and False Are Not Identical

In flexible NoSQL schemas:

~~~javascript
{ _id: "a" }
{ _id: "b", description: null }
{ _id: "c", description: "" }
{ _id: "d", description: "Valid description" }
~~~

These represent distinct states:

- **Missing:** field absent, e.g., legacy schema document or unprovided data.
- **Null:** field present with `null` per contract.
- **Empty:** string/array present yet holding zero elements.
- **Normal value:** contains valid content.

Remember MongoDB's query semantics:

~~~javascript
// Equality with null matches both null fields and missing fields.
db.products.find({ description: null });

// Missing field only.
db.products.find({ description: { $exists: false } });

// Present field, including null.
db.products.find({ description: { $exists: true } });

// Field with BSON type null.
db.products.find({ description: { $type: "null" } });
~~~

Field contracts must specify **required**, **nullable**, defaults, and old-reader behavior on missing fields. Boolean `isPublished: false` is not always equivalent to missing `isPublished`; missing may mean “status unknown” or “created before the field existed.”

## 12. Arrays Need More Detailed Contracts Than Just `array`

An array contract must specify:

- Element type: string, number, or object?
- Are `null` elements allowed?
- Does element order carry meaning?
- Are duplicate elements permitted?
- Maximum element count?
- Is an empty array `[]` valid?
- Must individual elements be edited, paginated, or queried independently?
- Who owns the elements and their lifecycle?

Example:

~~~javascript
{
  tags: ["keyboard", "mechanical"],
  workflowSteps: [
    { stepId: "s1", position: 1, name: "Prepare" },
    { stepId: "s2", position: 2, name: "Verify" }
  ]
}
~~~

If `workflowSteps` order matters, define whether `position` can collide and how steps reorder. When steps have stable identity, targeting by `stepId` is far safer than array index when updating.

Unbounded arrays bloat documents and create hot-document contention. For continuously growing reviews, events, or logs, use a separate collection with references instead of embedding everything inside `Product`.

## 13. Enums and State Machines

Suppose `status` takes values:

~~~text
DRAFT
ACTIVE
ARCHIVED
~~~

The contract must not stop at “string.” It must document:

- Valid codes and the meaning of each code.
- Default initial status on creation.
- Permitted state transitions.
- Who is authorized to perform each transition.
- How old readers behave upon encountering a new code such as `SUSPENDED`.
- Whether transitions require timestamps and audit logs.

Never use localized UI labels like `"On sale"` as stored enum values if multiple languages or consumers depend on stable codes.

If multiple booleans such as `isActive` and `isArchived` represent mutually exclusive states, contradictory combinations can arise. An explicit enum is usually cleaner unless flags are genuinely independent.

## 14. Data Dictionary: Contract Table for `Product`

| Field | BSON type | Required | Nullable? | Semantics and rules |
|---|---|---|---|---|
| `_id` | string | Yes | No | Global technical ID, immutable |
| `tenantId` | string | Yes | No | Owning tenant; authorization-checked |
| `sku` | string | Yes | No | Display code, mutable per business rules |
| `skuKey` | string | Yes | No | Normalized key, unique per tenant |
| `name` | string | Yes | No | Current name, length-bounded |
| `status` | enum string | Yes | No | `DRAFT`, `ACTIVE`, `ARCHIVED` |
| `price.amountMinor` | long | Yes | No | Non-negative minor units |
| `price.currency` | string | Yes | No | Currency code per policy |
| `tags` | string array | No | No per contract | Labels; legacy readers may default to `[]` |
| `dimensions.widthMm` | int | No | No per contract | Width in millimeters |
| `createdAt` | date | Yes | No | Server-assigned on creation |
| `updatedAt` | date | Yes | No | Server-updated on write |
| `schemaVersion` | int | Yes | No | Storage structure version |

Beyond the table, document invariants that types alone cannot capture:

- `skuKey` must equal the canonicalized form of `sku`.
- `tenantId` comes from the authenticated and authorized context.
- `createdAt` cannot change after creation.
- `status` follows the state machine.
- `price.currency` and `amountMinor` form a valid pair.
- Whether an SKU can be reused after a product is `ARCHIVED`.
- Data retention, security classification, and all downstream consumers.

## 15. A Contract Document in YAML

~~~yaml
contract:
  name: ProductDocument
  version: 2
  owner: CatalogService
  storage:
    engine: MongoDB
    collection: products
  identity:
    field: _id
    bsonType: string
    scope: global
    immutable: true
  tenancy:
    field: tenantId
    source: authenticatedContext
  businessKey:
    fields: [tenantId, skuKey]
    unique: true
    normalization: "trim + uppercase ASCII SKU v1"
    reuseAfterArchive: false
  fields:
    _id: { type: string, required: true, nullable: false }
    tenantId: { type: string, required: true, nullable: false }
    sku: { type: string, required: true, nullable: false }
    skuKey: { type: string, required: true, nullable: false }
    name: { type: string, required: true, nullable: false }
    status:
      type: string
      required: true
      enum: [DRAFT, ACTIVE, ARCHIVED]
    price:
      type: object
      required: true
      children:
        amountMinor: { type: int64, required: true, minimum: 0 }
        currency: { type: string, required: true }
    tags:
      type: "string[]"
      required: false
      defaultForLegacyRead: []
    createdAt: { type: datetime-utc, required: true, immutable: true }
    updatedAt: { type: datetime-utc, required: true }
    schemaVersion: { type: int32, required: true }
  consumers:
    - ProductDetailApi
    - SearchProjection
    - PricingPipeline
~~~

This is a **documentation template**, not YAML automatically enforced by MongoDB. Enforce it via validators, indexes, DTOs, domain logic, query mappers, and migrations.

## 16. Protecting Structure with MongoDB `$jsonSchema`

A MongoDB validator checks required fields, types, and basic constraints. Example creating a new collection:

~~~javascript
db.createCollection("products", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: [
        "_id", "tenantId", "sku", "skuKey",
        "name", "status", "price",
        "createdAt", "updatedAt", "schemaVersion"
      ],
      properties: {
        _id: {
          bsonType: "string",
          minLength: 1
        },
        tenantId: {
          bsonType: "string",
          minLength: 1
        },
        sku: {
          bsonType: "string",
          minLength: 1
        },
        skuKey: {
          bsonType: "string",
          pattern: "^[A-Z0-9-]{1,40}$"
        },
        name: {
          bsonType: "string",
          minLength: 1,
          maxLength: 200
        },
        status: {
          enum: ["DRAFT", "ACTIVE", "ARCHIVED"]
        },
        price: {
          bsonType: "object",
          required: ["amountMinor", "currency"],
          properties: {
            amountMinor: {
              bsonType: "long",
              minimum: 0
            },
            currency: {
              bsonType: "string",
              pattern: "^[A-Z]{3}$"
            }
          }
        },
        tags: {
          bsonType: "array",
          items: { bsonType: "string" }
        },
        createdAt: {
          bsonType: "date"
        },
        updatedAt: {
          bsonType: "date"
        },
        schemaVersion: {
          bsonType: "int",
          minimum: 1
        }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});
~~~

This example assumes `_id` is a string, `price.amountMinor` is BSON `Int64`, and `schemaVersion` is BSON `Int32`. Writes using wrong types or missing required fields are rejected per configuration.

### Limits of Database Validators

Validators protect much of the **structural schema**, yet do not automatically guarantee:

- Properly scoped SKU uniqueness under concurrency.
- That `skuKey` actually matches the normalized form of `sku`.
- That `tenantId` belongs to an authorized caller.
- That status transitions follow the business state machine.
- That concurrent updates do not cause lost updates.
- Deletion/restoration lifecycles and audit trails.
- API, event, and downstream consumer contracts.

Never treat the database validator as the entire contract. For legacy collections, inventory records before tightening validators to avoid unexpected write failures.

## 17. Unique Indexes and Concurrency

When SKUs cannot be reused within the same tenant, create:

~~~javascript
db.products.createIndex(
  { tenantId: 1, skuKey: 1 },
  {
    unique: true,
    name: "uq_products_tenant_sku"
  }
);
~~~

A unique index guards against two concurrent requests inserting the same SKU. Checking with a query before inserting **is insufficient**, because both requests can observe “not found.”

~~~text
Request A: lookup SKU -> not found
Request B: lookup SKU -> not found
Request A: insert -> succeeds
Request B: insert -> duplicate-key error
~~~

The service must translate duplicate-key errors into a business error, such as HTTP 409, without leaking internal details.

**Note:** in sharded MongoDB collections, unique indexes have constraints tied to the shard key and cluster configuration. Never promise cluster-wide uniqueness simply because an index works on an unsharded collection.

This index covers all Products, including `ARCHIVED`. If business rules allow reusing an SKU after archiving, define the lifecycle and consider a conditional partial index plus conflict rules on restore. Never change uniqueness scope without updating the contract.

## 18. API Contracts Are Not Verbatim Copies of BSON

Storage document:

~~~javascript
{
  _id: "prod_01J9QK7M8X6V2N3P4R5T6W7Y8Z",
  tenantId: "shop-17",
  skuKey: "KB-RED",
  price: {
    amountMinor: NumberLong("350000"),
    currency: "VND"
  },
  schemaVersion: 2
}
~~~

API response:

~~~json
{
  "id": "prod_01J9QK7M8X6V2N3P4R5T6W7Y8Z",
  "sku": "kb-red",
  "name": "Red mechanical keyboard",
  "status": "ACTIVE",
  "price": {
    "amountMinor": 350000,
    "currency": "VND"
  }
}
~~~

The API need not expose `skuKey`, `schemaVersion`, or `tenantId` when they are internal details. Document the mapping explicitly:

| Storage | API | Rule |
|---|---|---|
| `_id` string | `id` string | Identity unchanged |
| BSON `long` | JSON integer or string | Respects client numeric range |
| BSON `Date` | ISO 8601 string | Includes timezone |
| `skuKey` | Omitted | Internal canonicalization |
| `tenantId` | Optionally omitted | Scope still enforced server-side |
| `schemaVersion` | Optional/omitted | Distinct from API version |

Never expose raw NoSQL documents merely because they resemble JSON. The API is a boundary with its own security, compatibility, and semantics.

## 19. Java/Spring: DTO Validation at the API Boundary

A Java request DTO:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.PositiveOrZero;
import java.util.List;

public record CreateProductRequest(
    @NotBlank String sku,
    @NotBlank String name,
    @NotNull @Valid PriceRequest price,
    List<@NotBlank String> tags
) {}

record PriceRequest(
    @NotNull @PositiveOrZero Long amountMinor,
    @NotBlank @Pattern(regexp = "[A-Z]{3}") String currency
) {}
~~~

This handles input shape validation. The server must still:

1. Extract `tenantId` from the authenticated context.
2. Derive `skuKey` using the unified normalization policy.
3. Generate `_id` in the chosen format.
4. Enforce business invariants and valid initial state.
5. Write exact BSON types, timestamps, and `schemaVersion`.
6. Catch duplicate-key errors on concurrent inserts.
7. Handle retries/idempotency if required by the API contract.

Import jobs or event consumers may bypass HTTP controllers, so enforce validation in domain/service and database layers rather than relying solely on Jakarta Bean Validation.

### Mapping IDs

A Spring Data MongoDB entity might look like:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import java.time.Instant;

@Document("products")
public class ProductDocument {
    @Id
    private String id;

    private String tenantId;
    private String sku;
    private String skuKey;
    private String name;
    private String status;
    private Instant createdAt;
    private Instant updatedAt;
    private Integer schemaVersion;

    // Constructors, getters/setters, and price value object
    // added per implementation.
}
~~~

This is a **mapping skeleton**, not a complete class. Control Java-to-BSON conversion rules—especially `Long`, enums, `ObjectId`/string, and nested value objects.

## 20. Field Ownership and Write Authority

A contract should record who is authoritative for changing each field:

| Field | Owner | Change path |
|---|---|---|
| `name` | Catalog | `UpdateProductName` |
| `sku`/`skuKey` | Catalog | `ChangeSku` with normalization + uniqueness |
| `status` | Product domain | Valid state transitions |
| `price` | Pricing/Catalog per architecture | `ChangePrice` with currency |
| `tenantId` | Tenancy | Creation/ownership transfer workflow |
| `createdAt` | Persistence/domain | Set only on creation |
| `updatedAt` | Persistence/domain | Updated on successful write |
| `schemaVersion` | Migration/writer | Matches stored shape |

A search projection may hold a copy of `name` yet must never mutate the source `Product`. If a `Product` is archived, search indexes may lag briefly; critical transactional writes must validate against the authoritative source rather than trusting projections.

## 21. Never Conflate Different Types of Versions

| Field | Meaning |
|---|---|
| `schemaVersion` | Which structural version does the document currently follow? |
| `aggregateVersion` | State change sequence, usable to prevent lost updates |
| `eventSchemaVersion` | Event payload format version |
| `apiVersion` | Client-facing API contract |
| `normalizationPolicyVersion` | Business-key canonicalization rule version |
| `embeddingModelVersion` | Vector embedding model version if applicable |

`schemaVersion = 2` does not prevent two requests from reading the same `Product` and overwriting each other. For optimistic concurrency, condition on the state version:

~~~javascript
db.products.updateOne(
  {
    _id: "prod_01J9QK7M8X6V2N3P4R5T6W7Y8Z",
    aggregateVersion: NumberLong("17")
  },
  {
    $set: { name: "Mechanical keyboard new edition" },
    $inc: { aggregateVersion: NumberLong("1") },
    $currentDate: { updatedAt: true }
  }
);
~~~

If `matchedCount = 0`, the record changed concurrently or no longer exists. Distinguish and handle conflicts rather than treating it as a success.

## 22. Adding New Fields Should Not Break Old Readers

Suppose `Product` v1 lacks `tags`, and v2 introduces `tags: []`.

Rollout sequence:

1. Define array semantics, item types, and nullability.
2. New readers handle documents missing `tags` per compatibility policy.
3. New writers start persisting `tags` consistently.
4. Backfill v1 records if needed.
5. Track the ratio of documents missing the field.
6. Only once all relevant writers/consumers align, consider making it required in validators.
7. Retire legacy fallbacks according to schedule.

An “optional” field does not guarantee compatibility if old readers use strict parsers or mishandle unknown fields.

### Backward and Forward Compatibility

- **Backward:** new readers can read data written by old writers.
- **Forward:** old readers can read data written by new writers.
- **Full:** both directions hold within the committed scope.

Verify via consumer contract tests rather than guessing from the word “optional.”

## 23. Renaming a Field Is a Multi-Step Migration

V1:

~~~javascript
{
  priceMinor: NumberLong("350000")
}
~~~

V2:

~~~javascript
{
  price: {
    amountMinor: NumberLong("350000"),
    currency: "VND"
  }
}
~~~

A safe transition workflow:

~~~mermaid
flowchart TD
    A["Readers support v1 and v2"] --> B["New writers write v2"]
    B --> C["Backfill v1 documents"]
    C --> D["Reconcile values and versions"]
    D --> E["Stop legacy writers"]
    E --> F["Tighten validators"]
    F --> G["Remove v1 fallbacks"]
~~~

If temporarily dual-writing `priceMinor` and `price.amountMinor`, maintain one decision source and write both within the same atomic scope. Never let two independent code paths update them separately and drift.

If V1 lacked `currency`, migrations must determine the **business-accurate** currency—never stamp one fixed currency blindly across multi-currency datasets.

## 24. Changing String to Number: Silent Risks

Legacy data:

~~~javascript
{
  price: {
    amountMinor: "350000",
    currency: "VND"
  }
}
~~~

New data:

~~~javascript
{
  price: {
    amountMinor: NumberLong("350000"),
    currency: "VND"
  }
}
~~~

Strings and numbers do not share comparison/indexing semantics. Never assume numeric queries work properly across unmigrated string values.

Migration steps:

- Inventory document counts by BSON type.
- Detect malformed strings, negatives, overflows, or separator punctuation.
- Convert accurately with checkpoints and resumability.
- Reconcile counts and totals before and after.
- Switch all writers to the new type.
- Tighten validators and drop legacy read paths when safe.

Renaming a field while using the wrong **unit** can be even riskier than changing types, because validators may not catch it.

## 25. New Enum Values Need a Consumer Compatibility Plan

V1 has `DRAFT`, `ACTIVE`, `ARCHIVED`. V2 adds `SUSPENDED`.

An old reader might:

- Throw an error on an unknown enum value.
- Silently ignore the new status.
- Wrongly default to `ACTIVE`.
- Display an unknown label yet keep operating.

Before writers emit `SUSPENDED`, establish policies for old consumers—especially around access control, payments, and transaction states. In security-sensitive contexts, unknown enums should **fail closed** rather than defaulting to permissive access.

## 26. Event Contracts Have Their Own Versions

Example event:

~~~json
{
  "eventId": "evt-1201",
  "eventType": "ProductRenamed",
  "eventSchemaVersion": 1,
  "aggregateId": "prod_01J9QK7M8X6V2N3P4R5T6W7Y8Z",
  "tenantId": "shop-17",
  "occurredAt": "2026-11-14T08:05:00Z",
  "aggregateVersion": 18,
  "data": {
    "oldName": "Red mechanical keyboard",
    "newName": "Red mechanical keyboard new edition"
  }
}
~~~

Event contracts must define source, identity, tenant scope, type, timestamp, schema version, ordering, deduplication, replay, and retention.

A document at `schemaVersion: 2` **does not require** events to carry `eventSchemaVersion: 2`. The two formats evolve on independent lifecycles despite describing related domain state.

## 27. Schema Migrations Affect More Than Just the Collection

~~~mermaid
flowchart TD
    A["Field contract changes"] --> B["Documents + validators"]
    A --> C["Indexes + queries"]
    A --> D["Java models + mappers"]
    A --> E["HTTP APIs"]
    A --> F["Events + CDC"]
    A --> G["ETL + reports"]
    A --> H["Caches + read models"]
    A --> I["Backfills + monitoring"]
~~~

Updating only a Java class without updating MongoDB indexes/queries or a downstream dashboard reading the old field causes silent errors.

A migration decision record should capture:

- Change owner.
- Affected producers and consumers.
- Compatibility with prior versions.
- Deployment sequence.
- Backfill, reconciliation, and deprecation milestones.
- Rollback conditions.
- Metrics proving whether legacy writers/readers remain.

## 28. Inventory Existing Data Before Tightening Validation

A collection might hold all of these simultaneously:

~~~javascript
{ priceMinor: 350000 }
{ price: { amountMinor: "350000", currency: "VND" } }
{ price: { amountMinor: NumberLong("350000"), currency: "VND" } }
{ price: null }
{ /* missing price */ }
~~~

Before enabling strict validators or unique indexes, measure:

1. Document counts per `schemaVersion`?
2. Which fields are missing or have off-contract BSON types?
3. Which business keys collide after normalization?
4. Are there records that cannot be converted automatically?
5. Are old writers still writing legacy formats?
6. Which indexes and queries still depend on old fields?
7. Can backfills rerun safely without duplicating side effects?
8. How will post-migration data integrity be verified?

Never expect a validator to repair legacy records. It only enforces write checks per configuration; remediation and migration must still be executed explicitly.

## 29. Verifying Contracts with Tests

| Test category | Scenario |
|---|---|
| Identity | Two ID representations (`ObjectId` vs. string) are never mixed |
| Serialization | Java `Long` writes BSON `long` |
| API mapping | `_id` maps to `id` per contract |
| Required/nullable | Missing `name`, `null` name, and empty `name` handled properly |
| Unique scope | Two tenants with same SKU allowed; same tenant duplicate blocked |
| Concurrency | Two concurrent inserts of same SKU cannot both succeed |
| Normalization | `" kb-red "` and `"KB-RED"` yield the exact same key |
| Numeric | Large integers are not rounded inaccurately |
| Date | UTC timestamps round-trip cleanly |
| Enum | Readers handle unknown statuses per policy |
| Migration | Readers decode committed historical schemas |
| Security | Tenant A API cannot read or mutate Tenant B data |
| Events | Consumers tolerate duplicates and out-of-order delivery per contract |

SKU conflict tests belong in test environments—never insert intentional duplicates in production.

### Test Beyond the Happy Path

Include fixtures for:

- Unexpected literal dots/dollars in field names.
- `null` inside arrays or sub-objects.
- Timestamps missing timezones on parse.
- Unsupported currencies.
- Large documents and oversized arrays.
- Clients sending server-owned fields like `tenantId` or `schemaVersion`.
- Unmigrated old versions or legacy writes arriving post-cutover.

## 30. Privacy and Retention Belong to the Field Contract

Example:

~~~yaml
field: customer.email
owner: IdentityService
purpose: "Contact information per product policy"
classification: personal-data
allowedWriters:
  - IdentityService
allowedReaders:
  - AuthorizedProfileApi
  - NotificationService
copyPolicy: "Do not copy to public search card"
retention: "Per approved policy"
deletion: "Per applicable deletion or redaction workflow"
~~~

Duplicating sensitive data into caches, events, or read models multiplies the surfaces you must govern. Minimize stored fields, assign owners, and implement deletion/redaction across all copies.

Never embed emails, government IDs, or personal details into public IDs without careful justification.

## 31. Dynamic Field Names and Query Security

Letting clients pass arbitrary field names or operators to construct MongoDB queries exposes unintended queries or internal paths.

Use an allowlist mapping:

~~~text
API sort field      -> MongoDB field
name                -> name
createdAt           -> createdAt
price               -> price.amountMinor
~~~

Allow only filters, operators, and sorts declared in the API contract. `tenantId` must come from authenticated, authorized context—never from a client-editable query parameter.

An unguessable ID or schema validator never replaces authorization checks.

## 32. When Must Two Schemas Coexist?

You may have un-updated mobile apps, event consumers on different release schedules, import jobs using old writers, or unbackfilled historical datasets.

Transition strategies:

- **On-read adapter:** readers decode v1 and v2 into a shared domain model.
- **Eager migration:** backfill all v1 records before tightening constraints.
- **Lazy migration:** upgrade v1 to v2 on rewrite or read per policy.
- **Dual-read/dual-write:** short-lived, backed by one clear source and reconciliation.
- **Projection rebuild:** reconstruct read models from authoritative sources after schema changes.

Every transition strategy needs a deadline and exit criteria. Maintaining v1 support forever without tracking accumulates code complexity and hard-to-manage data.

## 33. Practice Exercises

### Exercise A — Lookalike IDs

A collection holds one document with a 24-hex-character `ObjectId` `_id` and another with a 24-hex-character `string` `_id`.

**Question:** Does querying with a string match both documents?

**Hint:** No. BSON `ObjectId` and `string` are different types. Contracts must standardize on one type, and migrations must reconcile legacy IDs and references.

### Exercise B — Multi-Tenant SKUs

Two stores both want SKU `KB-RED`. A developer creates a unique index solely on `skuKey`.

**Question:** Is the index right?

**Hint:** No, if uniqueness is scoped per tenant. You need a `(tenantId, skuKey)` index and normalization rules. Mind sharding constraints as well.

### Exercise C — Timeouts

One version stored `timeout = 30` meaning seconds; a newer version treats it as milliseconds.

**Question:** Why is this dangerous even though the type remains a number?

**Hint:** The field changed semantics without validators detecting it. Include explicit units in names like `timeoutMs` and run a conversion/compatibility migration.

### Exercise D — Missing Tags

V1 documents lack `tags`, while v2 readers expect a required list.

**Question:** In what order should changes deploy?

**Hint:** Readers support missing fields per policy, new writers populate properly, backfill runs, legacy ratios are monitored, and validators tighten last.

### Exercise E — Null and Missing

Can `{ deletedAt: null }` return documents missing `deletedAt`?

**Hint:** Yes. Combine `$exists` and `$type` if business logic must match only fields explicitly present with BSON null.

### Exercise F — Schema Version and Concurrent Writes

Two requests both read a `Product` with `schemaVersion = 2` and edit its name concurrently.

**Question:** Does `schemaVersion` prevent lost updates?

**Hint:** No. Use `aggregateVersion`/revision checks or appropriate conditional updates.

### Exercise G — New Enum Value

A new writer starts emitting `SUSPENDED`, while old readers only understand `DRAFT`, `ACTIVE`, `ARCHIVED`.

**Question:** What must be prepared?

**Hint:** Consumer contracts, safe fallbacks, unknown-enum policies, tests, and rollout ordering. Security-relevant statuses must never default to `ACTIVE`.

### Exercise H — Historical Prices

`Product` currently costs 500,000, while an older `OrderLine` locked in 350,000.

**Question:** Should `OrderLine` be updated to match `Product.price`?

**Hint:** No, if `unitPriceMinor` captures the price at purchase time. Business snapshots differ from cached/projected copies that must stay in sync.

## 34. Checklist for Standardizing a New NoSQL Collection Contract

1. **Identify the entity:** What does each document represent and which aggregate does it belong to?
2. **Identify owners:** Who can create/update/delete, and which fields are server-assigned?
3. **Design identity:** ID type, uniqueness scope, immutability, and public representation.
4. **Design business keys:** Namespace, normalization, uniqueness, and reuse policy.
5. **Choose naming conventions:** Collections, fields, unit suffixes, timestamps, and enums.
6. **Write the schema:** BSON types, requiredness, nullability, defaults, arrays/objects, and bounds.
7. **Document semantics:** Units, states, lifecycle, permissions, sensitivity, and retention.
8. **Place safeguards:** DTO validation, domain rules, DB validators, unique/conditional constraints.
9. **Define mappings:** Storage, API JSON, events, and read models.
10. **Choose indexes:** Query shapes, shard keys, write amplification, and uniqueness scope.
11. **Plan evolution:** `schemaVersion`, migrations, compatibility, deprecation, and rollback.
12. **Add tests and monitoring:** Schema mismatches, duplicate keys, legacy ratios, consumer errors, and migration progress.

A strong contract is more than valid sample JSON. It documents **what every value means, who may change it, how it is read, and how correctness holds across versions**.

## 35. Mistakes to Avoid

**“NoSQL is flexible so no schema is needed.”** Schemas still exist as expectations in code, queries, indexes, and consumers.

**“Field names are purely cosmetic.”** Field names are query paths, index keys, mappers, and part of business semantics.

**“Having `_id` guarantees uniqueness for every key.”** SKUs, external IDs, and idempotency keys each have their own scopes.

**“`ObjectId` and string look the same when printed.”** BSON types still differ and affect queries.

**“Price is a number so units aren't needed.”** Currency, minor units, and rounding rules are part of the contract.

**“Missing, `null`, and empty are identical.”** They can yield different query results and business meanings.

**“Validators solve all invariants.”** Authorization, concurrency, state machines, and uniqueness require additional mechanisms.

**“Renaming a Java field renames the DB field.”** Collections, indexes, ETL, events, and API consumers may still read the old name.

**“`schemaVersion` prevents lost updates.”** It describes structure, unlike `aggregateVersion`.

**“Adding optional fields is always compatible.”** Strict consumers and serializers can reject or strip them.

**“Migration finishing with zero errors means success.”** Reconciliation, detecting rogue old writers, and measuring leftover legacy records are still needed.

**“Random IDs are sufficient security.”** Access control and tenant isolation must be enforced independently.

## 36. Conclusion

**Identifier conventions** establish stable entity identity and clear uniqueness scopes for business keys. **Field naming conventions** ensure all producers and consumers agree on types, units, timestamps, nullability, and semantics. **Contract documentation** ties those choices to ownership, validation, APIs, indexes, migrations, and testing.

Flexible schemas are a capability of NoSQL, yet **consistently designed and enforced data contracts are what allow systems to evolve long-term**. When every field has clear semantics, IDs follow stable rules, and changes roll out compatibly, teams leverage NoSQL flexibility without sacrificing data correctness.
