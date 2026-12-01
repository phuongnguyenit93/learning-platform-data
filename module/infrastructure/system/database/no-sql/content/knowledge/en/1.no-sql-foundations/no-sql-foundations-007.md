# Flexible Schema, Data Rules, and Input Validation Responsibility

In relational database systems, table structure is usually declared upfront using columns, data types, and constraints. In many NoSQL databases, especially **document databases**, each record can hold different fields. That is an advantage when a business domain has many variants or evolves continuously. However, **a flexible schema does not mean data needs no rules**.

A system might allow storing arbitrary JSON and still run fine at first. Problems typically surface later: a field is sometimes a number and sometimes a string; code reading old data does not understand a new type; reports miscount; two processes generate duplicate codes; or an ingestion pipeline bypasses API validation. The design challenge is deciding **which parts can stay flexible, which parts must stay stable, who enforces each rule, and how structures evolve without breaking existing data**.

## 1. Understanding Schema Properly in NoSQL

**Schema** is the contract describing the shape and meaning of data: which fields exist, what types they have, which values are valid, how fields relate to one another, and how the application handles records across versions.

Do not conflate three concepts:

| Concept | Meaning | Key Takeaway |
|---|---|---|
| **Fixed schema** | The database requires a relatively uniform structure before writing data. | Changes usually go through an explicit schema-altering process. |
| **Flexible schema** | Records can differ in field sets or nested structures. | Still requires a contract for critical fields and supported variants. |
| **Schema-on-read** | Part of the structure is interpreted when the application reads or analyzes data. | Responsibility shifts to the reader; type and version mismatches do not vanish on their own. |

NoSQL is a broad category: key–value stores, document databases, wide-column stores, and graph databases differ in models and constraint capabilities. Examples in this lesson use **MongoDB** to illustrate a document database, without implying that all NoSQL engines support the same syntax, transactions, or JSON Schema.

### Example: Two Product Types in the Same Collection

A store sells books and devices. Every product has a code, name, price, and type; type-specific details differ.

~~~javascript
// MongoDB / mongosh: book document
{
  _id: "prd-001",
  sku: "BOOK-001",
  type: "book",
  name: "Introduction to Java",
  priceMinor: NumberLong("189000"),
  currency: "VND",
  schemaVersion: NumberInt(2),
  attributes: {
    author: "Nguyễn An",
    isbn: "9786040000001"
  }
}

// Device document in the same products collection
{
  _id: "prd-002",
  sku: "DEVICE-001",
  type: "device",
  name: "Mechanical Keyboard",
  priceMinor: NumberLong("850000"),
  currency: "VND",
  schemaVersion: NumberInt(2),
  attributes: {
    brand: "KeyLab",
    warrantyMonths: 12
  }
}
~~~

Here, `sku`, `type`, `name`, `priceMinor`, `currency`, and `schemaVersion` form the **stable core**. `attributes` holds data per product type. The discriminator field `type` tells the program which rules to apply.

The critical design decision is *making differences intentional*. If a product can arbitrarily replace `priceMinor` with `price`, `amount`, or a string like `"850.000đ"`, that is **schema drift**, not a controlled benefit of NoSQL.

> The example uses `priceMinor` as an integer representing the smallest currency unit defined by the system. For VND in this example, a price of 189,000 VND is stored as 189000. Systems supporting multiple currencies must define smallest-unit rules per currency; exact decimal types like MongoDB Decimal128 can also be used. Avoid storing money in floating-point types without a rounding policy.

## 2. Why Flexibility Is Needed, and the Limits of Flexibility

A flexible schema is useful when:

- **Entities have multiple variants:** books have ISBNs, devices have warranty periods, clothing has sizes.
- **Attributes do not appear uniformly:** shipping addresses may need a state/province field depending on country; certain settings apply only to a subset of customers.
- **Models evolve incrementally:** adding an optional attribute without immediately rewriting all older documents.
- **Nested data is read together:** a single document can hold detailed data tailored to query needs.

Yet every level of flexibility carries a cost:

| Decision | Benefit | Risk Without a Contract |
|---|---|---|
| Optional fields | Supports legacy records and heterogeneous needs | Cannot distinguish `missing`, `null`, and default values |
| Nested fields | Groups related data for convenient reads | Deep structures, hard to update or bound size |
| Variant-specific attributes | Extends many variants in one collection | Application reads wrong attributes or skips per-type rules |
| Denormalized data | Reduces queries and joins at read time | Copies can drift apart on updates |
| Allowing multiple document versions | Rolls out changes step by step | Readers must understand old versions during transition |

A helpful rule of thumb is **keep identity and business invariants stable; keep what genuinely varies across variants flexible**.

## 3. Designing the Data Contract: Shared Core and Extensions

Before creating a collection, describe the categories of rules to enforce.

### 3.1. Shape and Data-Type Rules

Example for the `products` collection:

- `sku`: non-empty string, used as the business code and must be unique.
- `type`: accepts only `book` or `device` within this example's scope.
- `name`: non-empty string.
- `priceMinor`: non-negative integer, stored consistently in the chosen numeric type.
- `currency`: a currency code supported by the system.
- `schemaVersion`: integer indicating record structure.
- `attributes`: object; contents depend on `type`.

Distinguish **missing field**, **field set to `null`**, and **field set to a valid value like `0` or an empty string**. They can carry different meanings. For example, `warrantyMonths: 0` can mean no warranty, whereas a missing `warrantyMonths` might mean the data has not been entered yet.

### 3.2. Variant-Specific Rules

Suppose there are two rules:

- For `type = "book"`: requires `attributes.author` and `attributes.isbn`.
- For `type = "device"`: requires `attributes.brand` and `attributes.warrantyMonths`, where warranty months is a non-negative integer.

Do not make every field inside `attributes` optional just to share a single DTO. Doing so lets a `device` document missing its brand or storing warranty as a string slip past superficial checks.

Common approaches:

1. **Per-type contracts:** each type has its own DTO/validator and maps into a shared document shape.
2. **Discriminator:** use `type` to branch validation and reading logic.
3. **Schema registry or versioned contracts:** useful when multiple services produce/consume data and need to publish changes.
4. **Bounded extension area:** allow only declared keys/types; fields used in filtering, sorting, or calculations should generally be governed more strictly than a free-form notes field.

### 3.3. Document Boundaries Are Also a Design Choice

NoSQL does not dictate that every relationship must be embedded in the same document.

For instance, an order can store line items and **a snapshot of names and prices at purchase time** directly inside the order because they are usually read together and must not change when current product prices change. On the other hand, `customerId` can reference a customer because the customer profile is an independently updated entity.

When deciding *embed* vs. *reference*, examine:

- Which data is usually read or updated together?
- Is atomic updating of multiple fields within one document required?
- Could a nested array grow without bound?
- What duplication level and synchronization policy are acceptable?
- How does the chosen database support transactions and document size limits?

Storing fields in the same document allows multiple updates to that single document to execute atomically in MongoDB. Rules spanning **multiple documents** still require dedicated consistency and concurrency strategies; never generalize single-document atomicity to the whole system.

## 4. Who Is Responsible for Input Validation?

A common mistake is asking "validate on the frontend or in the database?" In practice, each layer checks **different things** and reinforces the others.

| Layer | Primary Responsibility | Examples |
|---|---|---|
| **UI / client** | Early feedback, user guidance, reducing input errors | Display "Please enter name"; warn on negative price |
| **API boundary / DTO** | Verify request structure, types, and size limits; reject disallowed fields | `priceMinor` must be an integer; `sku` non-empty; reject fields outside contract |
| **Domain / application service** | Enforce business invariants, per-type rules, and permissions | Device needs `brand`; users only edit authorized products |
| **Database** | Enforce final constraints across all write paths applicable at DB level | Type/required-field validators; unique index for `sku` |
| **Imports, consumers, background jobs** | Validate data from non-HTTP sources; handle contract-violating events | Block or quarantine bad CSV rows; check event version |
| **Read paths and operations** | Read supported versions; detect legacy records, schema drift, and conversion errors | Version adapters, metrics on schema-invalid documents |

Rules in the **client** improve UX but provide no security boundary: requests can arrive from scripts, other services, or outdated clients. Rules in the **service** express business logic clearly yet can be bypassed by jobs writing straight to the database. Constraints in the **database** block certain invalid states even when a producer has bugs, though they lack context to verify every business rule.

The product creation flow can be visualized as follows:

~~~mermaid
flowchart TD
    A[Client / data source] --> B[Validate request and access permissions]
    B --> C{Valid shape and types?}
    C -- No --> E[Return 400 error, do not write]
    C -- Yes --> D[Check variant-specific rules]
    D --> F{Satisfies business invariants?}
    F -- No --> G[Return business error]
    F -- Yes --> H[Normalize and write to database]
    H --> I{Validator / unique index passed?}
    I -- No --> J[Map DB error to appropriate response]
    I -- Yes --> K[Saved successfully]
~~~

### Some Rules Cannot Live in a Single Layer

**Uniqueness of `sku`.** A service can query "does this SKU exist yet?" to return a friendly message. Yet two concurrent requests can both observe that the SKU does not exist. **A unique index at the database is the true guard against concurrent write races.** The service must catch duplicate-key errors and return an appropriate response (typically HTTP 409 Conflict).

**Referential existence.** When storing `customerId`, checking in the service that the customer exists does not prevent the customer from being deleted moments later. You must define policies on deletion, relationships, transactions, orphaned references, and reconciliation. Do not assume every NoSQL engine automatically provides relational-style foreign keys.

**Multi-document rules.** For example, "total reserved amount must not exceed remaining credit limit" requires resolving concurrent updates. A simple read-then-write can fail even if each request is validated. Conditional updates, optimistic concurrency, DBMS-supported transactions, or event-driven coordination with compensation rules may be required.

## 5. MongoDB Example: Protecting the Core with Schema Validation and Indexes

MongoDB lets you create a collection with a `$jsonSchema` validator. This is one way to push **the minimal structural contract** down to the database layer.

~~~javascript
db.createCollection("products", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: [
        "sku", "type", "name", "priceMinor",
        "currency", "schemaVersion", "attributes"
      ],
      properties: {
        sku:           { bsonType: "string", minLength: 1 },
        type:          { enum: ["book", "device"] },
        name:          { bsonType: "string", minLength: 1 },
        priceMinor:    { bsonType: "long", minimum: 0 },
        currency:      { enum: ["VND"] },
        schemaVersion: { bsonType: "int", minimum: 1 },
        attributes:    { bsonType: "object" }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});

db.products.createIndex({ sku: 1 }, { unique: true });
~~~

In this example:

- `required` mandates that documents contain those fields; type rules in `properties` reject mistyped values.
- `bsonType: "long"` requires a 64-bit BSON integer for price; producers must encode this exact type, e.g., `NumberLong("189000")` in mongosh. A string `"189000"` is invalid.
- `enum` constrains supported product types and currencies in this *example*. Production systems must choose lists matching business requirements.
- `validationLevel: "strict"` enforces checks on writes per MongoDB's validator mechanism; `validationAction: "error"` rejects non-conforming operations. If using other options or validation-bypass privileges, understand their impact.
- `unique: true` enforces `sku` uniqueness. In sharded environments, indexes and shard keys have additional rules; designs must be checked against actual deployment topology.

**Intentional limitation:** the validator above only verifies that `attributes` is an object. It does **not** prove that a book has an ISBN or that a device has a valid warranty duration. More complex branches can be modeled using DB-supported validation expressions, yet variant business rules still belong explicitly in the domain service. In particular, ownership and access checks usually require user context unavailable to a DB validator.

If a collection already exists, do not re-run `createCollection` to "upgrade" the schema; MongoDB provides the `collMod` command to modify validators through an appropriate workflow. Adding a validator does not rewrite existing documents, and creating a unique index will fail if existing data already contains duplicate key values. Therefore, audit and clean existing data before tightening constraints.

### Example of Invalid Data

~~~javascript
{
  sku: "DEVICE-002",
  type: "device",
  name: "Wireless Mouse",
  priceMinor: "350000",           // Invalid: string instead of BSON long
  currency: "VND",
  schemaVersion: NumberInt(2),
  attributes: {
    warrantyMonths: -12          // Violates business rule; missing brand
  }
}
~~~

The validator above rejects this because `priceMinor` has the wrong type. Even if the price is fixed to `NumberLong("350000")`, the document still **violates the device business contract**: `brand` is missing and `warrantyMonths` is negative. That is why per-`type` validation in the application or matching conditional DB rules is needed.

## 6. Java/Spring Boot Example: Validating at the API Boundary

In a Java application, a straightforward approach is creating dedicated request models per variant with explicit contracts. Example endpoint for creating a **device**:

~~~java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;

public record CreateDeviceRequest(
    @NotBlank String sku,
    @NotBlank String name,
    @NotNull @PositiveOrZero Long priceMinor,
    @NotBlank String brand,
    @NotNull @Min(0) Integer warrantyMonths
) {}
~~~

A controller uses `@Valid @RequestBody CreateDeviceRequest request` to trigger Bean Validation when a validation provider is configured. The service maps the strongly typed DTO into a MongoDB document with `type = "device"`, `attributes.brand`, and `attributes.warrantyMonths`. The server sets `schemaVersion` itself; do not trust arbitrary metadata supplied by clients.

The record above only handles **structural validation**:

- `@NotBlank` ensures string fields contain non-whitespace characters per the annotation's contract.
- `@NotNull` prevents missing boxed numbers.
- `@PositiveOrZero` allows zero price if business rules permit.
- `@Min(0)` requires non-negative warranty months.

The service still checks business-meaningful rules: SKU length and normalization, pricing policies, allowed brands, authorization rules; then maps database errors (like duplicate SKUs) into consistent API errors.

For a single endpoint handling multiple product types, use a **typed polymorphic DTO** discriminated by `type`. If using `Map<String, Object>` to accept `attributes`, include a variant-specific conversion and validation step before writing. A map accepting arbitrary values unvalidated forfeits much of Java's type-system safety.

### Does Normalization Differ from Silently "Fixing" Bad Data?

Suppose a user enters SKU `" book-001 "`. You can publish a rule normalizing it to `"BOOK-001"`, then check uniqueness. Normalization rules must stay consistent with search and indexes; trimming only on the frontend without trimming in the service can create two distinct identities.

Conversely, never silently coerce `priceMinor: "abc"` into `0` or quietly replace `warrantyMonths: -1` with `0`. That **changes data semantics**, hiding upstream input bugs. Return an actionable error:

~~~json
{
  "code": "INVALID_PRODUCT",
  "message": "Invalid device information",
  "fields": [
    { "field": "warrantyMonths", "message": "Must be greater than or equal to 0" }
  ]
}
~~~

This is an **illustrative error contract**, not Spring Boot's default error format. Never echo raw internal database errors or sensitive details back to clients.

## 7. Classifying Rules by Strength

When saying "valid data," distinguish these levels:

| Rule Type | Question to Answer | Examples | Typically Responsible Layer |
|---|---|---|---|
| **Syntactic** | Can the payload be parsed? | Valid JSON syntax, within size limits | API gateway / parser |
| **Structural** | Right fields and right types? | `priceMinor` is an integer; `type` is in enum | DTO + DB validator |
| **Semantic** | Do values and field combinations make sense? | `device` must have `brand`; non-negative warranty | Domain service, partly DB |
| **Identity / uniqueness** | Does it conflict with another record? | No duplicate `sku` | Unique index + service error handling |
| **Referential / cross-document** | Are relationships consistent? | `customerId` exists per policy | Service + concurrency/transaction mechanism |
| **Access control** | Who is allowed to perform this action? | Only store owners can change prices | AuthN/AuthZ in API/service |
| **Version compatibility** | Do producers and consumers understand the data? | Reader v2 understands v1 documents | Mappers/adapters, deployment contract |

The same data can be type-valid yet business-invalid. `warrantyMonths: 9999` is a non-negative integer; it may still violate warranty policy. Conversely, sound business rules cannot replace type checking and input source validation.

### Do Not Forget Read-Time Data

Suppose an application previously stored:

~~~json
{ "sku": "BOOK-OLD", "priceMinor": "189000" }
~~~

If current reader code expects an integer, range filters, sorting, or arithmetic may break. Fixing the validator today does not erase past records. Consumers need one of three explicit policies: **read and convert supported legacy formats**, **quarantine malformed records for remediation**, or **reject with observable metrics**. Never silently alter numbers or drop documents without a policy.

## 8. Evolving Schema While Still Reading Old Data

This is where NoSQL's flexibility meets data stewardship. Suppose v1 stored `warrantyMonths` directly at the document root, while v2 moves it under `attributes`.

**Version 1:**

~~~json
{
  "sku": "DEVICE-OLD",
  "type": "device",
  "warrantyMonths": 12,
  "schemaVersion": 1
}
~~~

**Version 2:**

~~~json
{
  "sku": "DEVICE-OLD",
  "type": "device",
  "attributes": {
    "warrantyMonths": 12,
    "brand": "KeyLab"
  },
  "schemaVersion": 2
}
~~~

A reader during transition can handle both shapes:

~~~javascript
function getWarrantyMonths(document) {
  if (document.schemaVersion === 1) {
    return document.warrantyMonths;
  }
  if (document.schemaVersion === 2) {
    return document.attributes?.warrantyMonths;
  }
  throw new Error("Unsupported product schema version");
}
~~~

This snippet illustrates a *version adapter* only. In production, readers must also validate the result and required fields, and define how documents lacking `schemaVersion` are handled.

### Safe Migration Sequence

1. **Publish the new contract:** specify new fields, types, required fields, and the meaning of `schemaVersion`.
2. **Deploy compatible readers:** support reading both old and new versions; ensure relevant consumers are updated.
3. **Switch writers:** begin producing documents in the new version; if multiple service versions run concurrently, design compatible writes or sync strategies.
4. **Backfill historical data:** convert convertible documents; log missing info or dirty records for deliberate remediation.
5. **Observe and tighten constraints:** confirm no legacy writers remain, add needed validators/indexes; check application impact before rejecting old shapes.
6. **Remove compatibility code when safe:** only after confirming neither stored data nor consumers rely on the old schema.

Adding a new **optional** field is typically far safer than renaming fields, changing types, changing semantics, or making an existing field required. A seemingly tiny change—like switching `priceMinor` from integer to string—can break filters, sorts, aggregations, indexes, and arithmetic simultaneously.

**Common trap:** enabling a strict v2-only validator before completing the backfill. Business-valid updates to v1 documents can be rejected because the legacy document itself fails the new schema. Validation strictness, existing data, and rollout sequence must be designed together.

## 9. Data Rules Directly Affect Queries and Performance

A schema is a contract for both **writes** and **reads**.

Suppose a collection holds these values:

~~~json
{ "priceMinor": 90000 }
{ "priceMinor": 120000 }
{ "priceMinor": "90000" }
~~~

A numeric filter, sort, or sum will not automatically interpret the string `"90000"` as the number `90000`. Mixed types across records can lead to wrong result sets or unpredictable extra processing.

Questions to weigh during schema design:

- Which fields are frequently filtered, sorted, or aggregated? They need stable names, types, and semantics.
- Which indexes serve core queries? Indexing arbitrary, unconstrained attributes drives up storage and write costs.
- Could documents bloat or nested arrays grow unboundedly? Plan pagination or entity extraction where appropriate.
- Is data duplicated to speed up reads? If so, **which copy is the source of truth**, when are copies updated, and how is drift detected?
- Are queries run on `type`-specific `attributes`? Dedicated indexes, partial indexes, or separate collections may be needed depending on query frequency and DB limits.

Records of the same broad category do not always belong in one collection. When variants differ drastically in lifecycle, query patterns, security policies, and growth rates, separating collections can yield cleaner contracts and leaner indexes.

## 10. Write Paths Go Beyond the HTTP API

In real systems, data enters via forms, mobile apps, CSV imports, message brokers, sync jobs, admin scripts, or internal services.

Thus, saying "we already validate in the controller" is not enough. Account for every **write path**:

- **HTTP requests:** validate payload, authenticate/authorize, check business rules, then write.
- **Bulk imports:** parse/validate every row; keep error reports distinguishing rejected vs. accepted rows; decide whether partial imports are permitted.
- **Event consumers:** verify version, payload, and idempotency; handle duplicate events and retries without duplicating records.
- **Data-fix jobs:** follow the new contract, write audit logs, and handle unconvertible records explicitly.
- **Direct database access:** restrict write privileges and apply validators/indexes matching required protection levels.

When inputs come from untrusted sources, also validate **length limits, nesting depth, array element counts, allowed keys, and types**. For instance, never splice a client-supplied filter object straight into MongoDB query operators; construct queries in the application from explicitly allow-listed fields and operations. This protects query security and prevents clients from accidentally or deliberately triggering expensive queries.

## 11. Synthesis Scenario: Adding a "Digital Course" Product

The system currently has `book` and `device`. The product team wants to add `digitalCourse` with `attributes.durationMinutes` and `attributes.accessDays`.

If you merely insert `"digitalCourse"` into a sample document and write it to the database, several failures can occur:

1. The validator restricts `type` to the two older types, so the document is rejected.
2. DTOs or services use an old enum and fail to recognize the new type.
3. The detail screen only knows how to render books or devices.
4. Revenue reports filter by a fixed list of `type` values and silently omit digital courses.
5. Event consumers may fail to parse the new structure even though the record saved successfully.

A complete change requires designing **the new variant's contract**:

| Component | What Must Be Decided |
|---|---|
| Core data | Keep `sku`, `name`, `priceMinor`, `currency`, `schemaVersion` with unchanged types |
| Variant attributes | `durationMinutes`, `accessDays`: strictly positive integers or allow 0? When are they required? |
| API validation | Add DTO/validator for `digitalCourse` and corresponding error messages |
| Database | Expand valid `type` set and any additional constraints needed |
| Readers / queries | Add UI rendering, processing, filtering, and index support |
| Legacy data | Older type documents remain readable; do not force them to carry the new type's attributes |
| Integrations | Agree on how producers/consumers identify types and versions |

This perspective explains why schema changes in NoSQL are sometimes simple as a **storage operation** yet remain a scoped change across the **system contract**.

## 12. Anti-Patterns Worth Remembering

**"Because it's NoSQL, every field should be optional."** If SKU, price, or product type can be absent arbitrarily, every reader is forced to guess meaning. Distinguish intentional optional attributes from missing data caused by bugs.

**"Validating on the frontend is enough."** Other APIs, scripts, and jobs bypass the frontend. Server boundaries must defend their own contracts.

**"DB validators handle all business logic."** Validators suit certain data constraints, yet have no awareness of user permissions, approval workflows, or multi-document conditions.

**"Checking SKU in the service first prevents duplicates."** Two concurrent requests can both pass the check. A DB unique constraint stops write collisions within the index's scope.

**"Flexible schema means changing types whenever you want."** Mixing numbers and strings directly breaks arithmetic, queries, indexes, aggregations, and deserialization.

**"Adding a validator fixes all old data."** Validators govern acceptance of writes according to configuration; existing data requires its own audit, migration, and error-handling plan.

**"Just embed everything to avoid JOINs."** Oversized documents or documents updated frequently by many flows degrade efficiency and cause contention. Document boundaries must follow access patterns and desired consistency.

## 13. How to Reason When Facing a New Requirement

Instead of asking first "does this collection allow adding fields?", answer these questions in order:

1. **What is the record's identity?** Which field identifies it and must be unique?
2. **What are the invariants?** Which types, value domains, cross-field relationships, and size limits must be protected?
3. **Which variants are truly supported?** What is shared, and what is specific per `type`?
4. **Who can write?** Include APIs, events, imports, migrations, and admin tools.
5. **Who can read?** Which client/service versions and query patterns must continue working?
6. **What happens if two operations run concurrently?** Which conditions require indexes, conditional updates, or transactions?
7. **How will schema changes roll out?** How are readers, writers, backfills, validators, and compatibility removal coordinated?

A responsible NoSQL contract usually takes this form:

~~~text
Stable core
  + Clearly defined variants
  + Rules at API boundary and domain layer
  + Database constraints for invariants needing protection
  + Multi-version reading and data migration mechanisms
  + Monitoring non-API write paths
= Controlled flexibility
~~~

The essence of NoSQL thinking is **deliberately choosing where to apply structure and constraints**. A database may allow two differing documents; that does not mean the application may interpret those two documents in contradictory ways. Good design preserves agility for product evolution while keeping data trustworthy for every program that reads, writes, and analyzes it.
