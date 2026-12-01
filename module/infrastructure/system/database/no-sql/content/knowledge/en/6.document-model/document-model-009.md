# Schema Validation and Cross-Field Constraints

One advantage of **document NoSQL** databases is that documents can have flexible structures: different product categories carry different attributes; a user profile contains a nested address; an order holds its list of line items right inside the document. However, **structural flexibility does not mean the application is free to store arbitrary garbage**. Without rules, the same `price` field might sometimes be a number and sometimes a string; `status = ACTIVE` might appear with `publishedAt` missing; or `startsAt` might come after `endsAt`.

**Schema validation** checks the shape and type validity of a document. **Cross-field constraints** check relationships among multiple values within the same document. These two layers complement each other: knowing that `startsAt` is a date and `endsAt` is a date does not prove `startsAt < endsAt`.

Within the **Document Model** topic, the goal is to identify data invariants, enforce them at the right layer, understand validator limitations in NoSQL, and roll out schemas operationally while still allowing the application to evolve over time.

> Running example: an e-commerce application stores promotional campaigns as documents in MongoDB. Each promotion has a code, discount kind, amount, start/end timestamps, status, and publication timestamp. MongoDB serves as a concrete illustration; other document databases vary in mechanisms and levels of support.

## 1. Flexible-Structure Documents Still Need a Data Contract

Consider a valid promotion:

~~~json
{
  "code": "NOVEMBER10",
  "kind": "PERCENT",
  "amount": 10,
  "startsAt": "2026-11-14T00:00:00Z",
  "endsAt": "2026-11-21T00:00:00Z",
  "status": "ACTIVE",
  "publishedAt": "2026-11-13T10:00:00Z"
}
~~~

The snippet above is **API interchange JSON**: timestamps are represented as ISO 8601 strings and `amount` is a JSON number. When persisted in MongoDB, the application may convert those values into **BSON Date** and **Decimal128**. **Request JSON, Java object types, and database BSON types are three distinct layers**; looking similar when printed does not mean they share the same type or precision.

The following document has multiple problems, even though syntactically it is valid JSON:

~~~json
{
  "code": "NOVEMBER10",
  "kind": "PERCENT",
  "amount": "10%",
  "startsAt": "2026-11-21T00:00:00Z",
  "endsAt": "2026-11-14T00:00:00Z",
  "status": "ACTIVE"
}
~~~

- `amount` is the string `"10%"` instead of a number per contract.
- `startsAt` occurs after `endsAt`.
- `status` is `ACTIVE` without `publishedAt`.

A schema that merely requires "`amount` is numeric; `startsAt` and `endsAt` are dates" still **misses the last two relational errors**. Conversely, temporal ordering rules do not replace type checking: comparing two unnormalized timestamp strings can produce wrong results.

### 1.1. Different Kinds of Rules

| Rule Category | Question | Example |
| --- | --- | --- |
| **Presence** | Which fields must appear? | Must have `code`, `kind`, `startsAt`, `endsAt` |
| **Type** | What type is the value? | `startsAt` is BSON Date, `amount` is Decimal128 |
| **Range/format** | Is a single value valid? | `amount >= 0`; `code` is non-empty |
| **Enum** | Is the value in the allowed set? | `kind` is `PERCENT` or `FIXED` |
| **Shape/nested** | How are nested objects/arrays structured? | Every `items` element has `sku` and `quantity` |
| **Cross-field** | Are fields within one document mutually consistent? | `startsAt < endsAt`; percent discount does not exceed 100 |
| **State transition** | Is the change from old state to new state valid? | Disallow direct `ARCHIVED -> ACTIVE` if business rules forbid it |
| **Cross-document** | Do multi-document invariants hold? | Unique promo code; never allocate a single remaining slot twice |

The final categories require different tools. **Not every business invariant can be expressed as a single-document schema.**

## 2. Distinguishing Schema Validation from Business Logic

Schemas generally answer: **"Is this record structurally allowed to exist in the data store?"** A business operation must also answer:

- Is the caller authorized to publish this promotion?
- Can `amount` be edited after the promotion has started?
- Does the promotional budget still have enough remaining quota for one more order?
- Is the code `NOVEMBER10` already used by another document?
- Is a stale update overwriting a newer change?

These questions may require authentication/authorization, reading prior state, checking multiple documents, atomic updates, or transactions. **A schema is a data-integrity guardrail**, not a complete domain engine.

Do not build a giant database validator to replace the domain model. Conversely, if you validate only in an HTTP controller, an import script, a background job, or another service can write straight to the database and bypass every check the controller enforced.

## 3. Validation Enforcement Layers

An application typically relies on multiple defensive layers:

~~~mermaid
flowchart TD
    U["Client / API request"] --> A["API validation\nInput types, required fields, error messages"]
    A --> B["Domain validation\nBusiness invariants, state transitions, authorization"]
    B --> D["Database write\nAtomic update / transaction"]
    D --> V["Document schema validator\nShape and intra-document rules"]
    V --> S[("Document store")]
    I["Batch import / worker / other service"] --> D
~~~

This diagram illustrates separation of responsibilities; in reality the database evaluates its validator as part of the write execution path, not as an optional pre-check the app calls hoping the database accepts it.

| Layer | What to Validate | Strengths | Limitations |
| --- | --- | --- | --- |
| **Client/UI** | Required inputs, formatting, interactive hints | Fast feedback, good UX | Callers can bypass it; does not protect stored data |
| **API/DTO** | JSON parsing, types, lengths, input contracts | Catches errors at the boundary with clear status codes/messages | Workers/imports may bypass the API |
| **Domain/application** | Cross-field relations, old/new state, permissions, business rules | Expresses rich contextual rules | Multiple write paths may exist; must stay aligned |
| **Database document validator** | BSON types, required fields, enums, value ranges, supported document expressions | Shared guardrail across write paths covered by validation | Does not replace uniqueness, authorization, or cross-document transactions |
| **Index/atomic write/transaction** | Uniqueness, contention, state-dependent preconditions | Protects invariants under concurrent writes | Requires key design, transaction scoping, and conflict handling |
| **Migration & monitoring** | Historical records, schema drift after rollout | Surfaces data debt and enables safe evolution | Does not retroactively make existing records valid when new rules deploy |

Critical rules can be **expressed at more than one layer**, provided a single unified business contract governs them so one layer does not accept what another rejects.

## 4. Required, Optional, Missing, and Null Are Different

In the document model, a missing field and a field set to `null` are two distinct states:

~~~json
{ "name": "Desk Lamp" }
~~~

~~~json
{ "name": "Desk Lamp", "description": null }
~~~

~~~json
{ "name": "Desk Lamp", "description": "" }
~~~

In these three documents, `description` is respectively **absent**, **present with value null**, and **present with an empty string**. Depending on business semantics, they mean different things:

- **Missing:** legacy data predating the field, never entered, or not applicable.
- **Null:** the application explicitly recorded "no value / unspecified."
- **Empty:** the user supplied a defined string containing zero characters.

With MongoDB `$jsonSchema`, `required` checks that a field is **present**, without guaranteeing its value is non-`null`. To require a string, specify `bsonType: "string"`; if `null` is permitted, declare a type array including `"null"`.

~~~javascript
{
  $jsonSchema: {
    bsonType: "object",
    required: ["name"],
    properties: {
      name: { bsonType: "string", minLength: 1 },
      description: { bsonType: ["string", "null"] }
    }
  }
}
~~~

Here `description` is **optional**. When present, it may only be a string or null. `name` is required, must be a string, and must have at least one character; if whitespace-only strings must be rejected, add an appropriate rule such as trimming inputs or using a supported regex pattern.

**Key cautions:**

- Do not automatically strip every `null` into a missing field; doing so can alter update semantics.
- In PATCH APIs, "omitting a field" usually means **leave unchanged**, whereas "sending `null`" can mean **clear value**. Make this API contract explicit.
- `required` for nested objects must be placed at the matching nesting level; root-level `required` does not require child fields unless declared on the child object.

## 5. Schemas for Nested Documents and Arrays

Document databases let you group related data into a single document:

~~~json
{
  "orderId": "ORD-91",
  "customer": {
    "customerId": "U-8",
    "displayName": "Lan"
  },
  "items": [
    { "sku": "BOOK-1", "quantity": 2, "unitPriceMinor": 79000 },
    { "sku": "PEN-3", "quantity": 1, "unitPriceMinor": 12000 }
  ]
}
~~~

The schema can verify:

- `customer` must be an object containing a string `customerId`.
- `items` must be an array with at least one element.
- Each `items` element must be an object with `sku`, `quantity`, and `unitPriceMinor`.
- `quantity` must be a positive integer.
- `unitPriceMinor` must be a non-negative integer when money is stored in minor currency units.

Example MongoDB `$jsonSchema` ruleset:

~~~javascript
{
  $jsonSchema: {
    bsonType: "object",
    required: ["orderId", "customer", "items"],
    properties: {
      orderId: { bsonType: "string", minLength: 1 },
      customer: {
        bsonType: "object",
        required: ["customerId"],
        properties: {
          customerId: { bsonType: "string", minLength: 1 },
          displayName: { bsonType: "string" }
        }
      },
      items: {
        bsonType: "array",
        minItems: 1,
        items: {
          bsonType: "object",
          required: ["sku", "quantity", "unitPriceMinor"],
          properties: {
            sku: { bsonType: "string", minLength: 1 },
            quantity: { bsonType: "int", minimum: 1 },
            unitPriceMinor: { bsonType: "long", minimum: 0 }
          }
        }
      }
    }
  }
}
~~~

**Note on BSON numeric types:** a JSON literal `2` passing through a driver may serialize as BSON Int32, Int64, or another numeric type depending on mapping. `bsonType: "int"` and `bsonType: "long"` are distinct requirements. Verify what your driver actually writes; the example illustrates an agreed contract across writers.

Rules such as "order total equals sum of line items" or "`quantity` must match `reservedQuantity`" are **cross-field relationships** requiring additional check expressions or domain logic that preserves invariants on update.

### 5.1. Should Unknown Fields Be Rejected?

Some JSON Schema validators use `additionalProperties: false` to reject undeclared fields. The upside is catching typos such as `quanitty` instead of `quantity`. The downside is friction during schema evolution and multi-version rollouts.

In MongoDB, if you forbid undeclared fields, remember `_id` and any technical metadata added by drivers or the engine. Omitting `_id` from `properties` causes the validator to reject documents because `_id` is added automatically. Never flip on strict closed schemas mechanically.

An alternative is **strictly validating critical business fields while allowing controlled extensibility**, paired with monitoring for unexpected fields. The choice depends on compatibility needs and how many writers you control.

## 6. Cross-Field Constraints: Common Patterns

Field-by-field schemas inspect each value in isolation; cross-field constraints express relationships within a record.

### 6.1. Valid Time Intervals

Suppose a promotion has:

~~~text
startsAt = 2026-11-14T08:00:00Z
endsAt   = 2026-11-14T07:00:00Z
~~~

Both fields are valid timestamps, yet the interval is invalid if `startsAt < endsAt` is required.

**Pick a boundary convention:** half-open intervals `[startsAt, endsAt)` (inclusive start, exclusive end) help chain adjacent windows without boundary overlap. If zero-duration events are permitted, use `<=`; if strictly positive duration is required, use `<`. That is a domain decision.

### 6.2. Type-Dependent Values

~~~text
kind = PERCENT  => amount is in (0, 100]
kind = FIXED    => amount > 0, and currency must be specified
~~~

The value `amount = 120` is numerically valid yet invalid when `kind = PERCENT`. When `kind = FIXED`, upper bounds might depend on product price or external budget caps, so not every check fits inside a single-document validator.

**Currencies and percentages:** avoid computing critical monetary values with arbitrary binary floats. Use `Decimal128` or minor-unit integers paired with `currency` and explicit rounding rules. Storage contracts must align with calculation logic.

### 6.3. Status-Dependent Required Fields

~~~text
status = DRAFT    => publishedAt may be missing
status = ACTIVE   => publishedAt is required and must be a date
status = ARCHIVED => archivedAt may be required
~~~

The required field set depends on **the document's current status**. A static `required: ["publishedAt"]` fails because drafts should not need a publication timestamp yet. You need conditional cross-field rules.

This still differs from **state transitions**. A validator seeing `status = ACTIVE` with `publishedAt` present only verifies the **resulting state** is valid; it does not know whether the prior state was `ARCHIVED` or `DRAFT`. To forbid `ARCHIVED -> ACTIVE`, check the previous state via domain logic and conditional updates.

### 6.4. Derived Totals and Lists

For an order:

~~~text
subtotal = SUM(items.quantity * items.unitPriceMinor)
total    = subtotal - discountMinor + shippingMinor
~~~

These are invariants tying scalar fields and array elements inside the same document. They can be computed in the domain layer on create/edit and persisted alongside check expressions at the database where supported. Still, if `discountMinor` depends on an external campaign or `shippingMinor` comes from a fulfillment service, business logic must govern authoritative sources and price-lock timing.

For financial records, consider **storing snapshots of locked prices** and calculation rule versions rather than recomputing old orders from live product prices.

## 7. MongoDB Practice: `$jsonSchema` and Validation Expressions

MongoDB lets you attach a **validator** to a collection. `$jsonSchema` specifies BSON structure and type rules; supported **query expressions** can validate relationships among values inside the document.

The example below enforces all of these at once:

- Required fields `code`, `kind`, `amount`, `startsAt`, `endsAt`, `status`.
- `amount` stored as Decimal128 and non-negative.
- `startsAt` precedes `endsAt`.
- If `kind = PERCENT`, `amount` is at most 100.
- If `status = ACTIVE`, `publishedAt` must be present as a BSON Date.

~~~javascript
db.createCollection("promotions", {
  validator: {
    $and: [
      {
        $jsonSchema: {
          bsonType: "object",
          required: [
            "code", "kind", "amount",
            "startsAt", "endsAt", "status"
          ],
          properties: {
            code: {
              bsonType: "string",
              minLength: 1
            },
            kind: {
              enum: ["PERCENT", "FIXED"]
            },
            amount: {
              bsonType: "decimal",
              minimum: 0
            },
            startsAt: {
              bsonType: "date"
            },
            endsAt: {
              bsonType: "date"
            },
            status: {
              enum: ["DRAFT", "ACTIVE", "ARCHIVED"]
            },
            publishedAt: {
              bsonType: "date"
            }
          }
        }
      },
      {
        $expr: {
          $lt: ["$startsAt", "$endsAt"]
        }
      },
      {
        $expr: {
          $or: [
            { $ne: ["$kind", "PERCENT"] },
            { $lte: ["$amount", NumberDecimal("100")] }
          ]
        }
      },
      {
        $expr: {
          $or: [
            { $ne: ["$status", "ACTIVE"] },
            { $eq: [{ $type: "$publishedAt" }, "date"] }
          ]
        }
      }
    ]
  },
  validationLevel: "strict",
  validationAction: "error"
});
~~~

**Understanding each component:**

- `$jsonSchema` defines BSON shapes and types; MongoDB's keyword subset **is not identical to every JSON Schema draft**. Never paste an arbitrary JSON Schema file expecting keywords like `if/then/else` to behave identically to an application-side JSON Schema library.
- `$expr` evaluates supported aggregation expressions to compare fields within **the single document being validated**. Do not treat it as a cross-document join or transaction replacement.
- `validationLevel: "strict"` checks inserts and updates within validation scope; `validationAction: "error"` rejects non-conforming writes.
- Operators/expressions inside validators can have version-specific restrictions; verify against your exact MongoDB version, driver, and data shapes in production.

The `amount >= 0` rule is illustrative. If every discount must be strictly positive, enforce `amount > 0` at the appropriate layer. A `PERCENT` discount of 0 may be semantically meaningless even though it causes no arithmetic error; validation must reflect the real business contract.

### 7.1. Writing a Valid Document

MongoDB shell stores Date and Decimal128 in their corresponding BSON types:

~~~javascript
db.promotions.insertOne({
  code: "NOVEMBER10",
  kind: "PERCENT",
  amount: NumberDecimal("10"),
  startsAt: ISODate("2026-11-14T00:00:00Z"),
  endsAt: ISODate("2026-11-21T00:00:00Z"),
  status: "ACTIVE",
  publishedAt: ISODate("2026-11-13T10:00:00Z")
});
~~~

If the application sends `amount: "10"` as a string, it fails `bsonType: "decimal"`. If it sends `amount: 10` as another numeric type instead of Decimal128, check how your driver serializes BSON. **Database schemas do not auto-coerce types for your application.**

### 7.2. Writing an Invalid Document

~~~javascript
db.promotions.insertOne({
  code: "BAD-DATE",
  kind: "PERCENT",
  amount: NumberDecimal("120"),
  startsAt: ISODate("2026-11-22T00:00:00Z"),
  endsAt: ISODate("2026-11-21T00:00:00Z"),
  status: "ACTIVE"
});
~~~

This document violates **three rules**: percentage over 100, start after end, and missing `publishedAt` when `status = ACTIVE`. With validation active in `error` mode, the write is rejected.

The database returns error details describing rule violations; the application should translate these into meaningful client errors without leaking raw internal database details.

### 7.3. `validationLevel` and `validationAction`

These two settings serve distinct roles:

| Setting | Primary Meaning |
| --- | --- |
| `validationLevel: "strict"` | Validates inserts and all updates against configured rules |
| `validationLevel: "moderate"` | Validates inserts and updates to already-valid documents; exempts pre-existing invalid documents |
| `validationAction: "error"` | Rejects invalid writes when validation applies |
| `validationAction: "warn"` | Allows writes while logging validation violations per product behavior |

This is helpful when rolling out schema rules onto a collection with legacy data. However:

1. Switching to `warn` **does not make new data valid**; it only observes violations without blocking writes.
2. `moderate` **does not fix legacy documents** and does not guarantee all records eventually conform.
3. Privileged operations can bypass document validation when authorized. Control write permissions and import/migration workflows.
4. Creating or altering a validator **does not backfill or retroactively force existing stored documents to pass**. Run a separate audit/migration job for existing records.

Validators can be updated via admin commands such as `collMod`; manage them as versioned configuration in deployment pipelines rather than ad-hoc manual edits.

## 8. Application-Side Checks: Validating the Complete Object

Database validators are valuable, yet applications still need early error feedback and human-readable domain rules.

Java 21 example for an input object; this domain validation logic can be invoked right after DTO parsing/validation:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

enum PromotionKind { PERCENT, FIXED }
enum PromotionStatus { DRAFT, ACTIVE, ARCHIVED }

public record PromotionInput(
        String code,
        PromotionKind kind,
        BigDecimal amount,
        Instant startsAt,
        Instant endsAt,
        PromotionStatus status,
        Instant publishedAt
) {
    public void validate() {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("code must not be blank");
        }
        Objects.requireNonNull(kind, "kind is required");
        Objects.requireNonNull(amount, "amount is required");
        Objects.requireNonNull(startsAt, "startsAt is required");
        Objects.requireNonNull(endsAt, "endsAt is required");
        Objects.requireNonNull(status, "status is required");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount must be >= 0");
        }
        if (!startsAt.isBefore(endsAt)) {
            throw new IllegalArgumentException("startsAt must precede endsAt");
        }
        if (kind == PromotionKind.PERCENT
                && amount.compareTo(new BigDecimal("100")) > 0) {
            throw new IllegalArgumentException("percentage must be <= 100");
        }
        if (status == PromotionStatus.ACTIVE && publishedAt == null) {
            throw new IllegalArgumentException("active promotion needs publishedAt");
        }
    }
}
~~~

In Spring Boot, you can combine **Jakarta Bean Validation** (e.g., `@NotNull`, `@NotBlank`, `@Positive`, and custom class-level constraints) with a domain method like the one above. Class-level validation fits multi-field input rules; domain methods excel when checks depend on context such as caller identity, prior state, or permissions.

**Still, check-then-write can suffer race conditions.** Two requests can read valid state, pass validation, and then overwrite each other. Pair validation with atomic updates, optimistic version checks, unique indexes, or transactions suited to the invariant.

### 8.1. Partial Updates (PATCH) Require a Merge Step

Suppose the stored promotion is:

~~~json
{
  "startsAt": "2026-11-14T00:00:00Z",
  "endsAt": "2026-11-21T00:00:00Z"
}
~~~

The client sends:

~~~json
{
  "startsAt": "2026-11-22T00:00:00Z"
}
~~~

The PATCH payload omits `endsAt`, so you cannot validate only the **PATCH fields** in isolation and conclude the final document is valid. You must validate **the merged document after applying the change**. In MongoDB, updates subject to validation are checked against the post-update document within scope; still validate at the application layer to return clear domain errors.

A sound workflow:

~~~text
Read current state along with version
        ↓
Verify permissions and allowed edits
        ↓
Apply PATCH onto the complete model
        ↓
Validate cross-field constraints
        ↓
Conditional write on version + database validator
        ↓
On conflict: return 409 or retry per contract
~~~

If a request transitions `status` to `ACTIVE`, ensure `publishedAt` is set in the same valid write so the document never briefly sits in `ACTIVE` without a publication timestamp.

## 9. Single-Document Rules vs. Multi-Document Rules

A key limitation of document validators is that they see only **the single document being written**, with no awareness of the rest of the collection or other services.

### 9.1. Uniqueness: Use an Appropriate Index

If promotion `code` must be unique within a tenant, `$jsonSchema` is not enough:

~~~javascript
db.promotions.createIndex(
  { tenantId: 1, code: 1 },
  { unique: true }
);
~~~

A unique index lets the database enforce uniqueness under concurrent writes per index semantics. Clarify handling of null/missing values, collations, and tenant scope; if uniqueness applies only to ACTIVE promotions, you may need a partial unique index using a supported filter expression.

The pattern "query if code exists, then insert if absent" **does not prevent races** when two processes query before either inserts. A unique index or atomic conditional operation is the reliable barrier.

### 9.2. Quantity Invariants: Use Conditional Writes

A promotion has `remainingUses = 1`. Two concurrent requests both attempt to consume one use.

Never do:

~~~text
Request A reads remainingUses = 1
Request B reads remainingUses = 1
Both check > 0
Both set remainingUses = 0
=> Can grant two uses when quota is only one
~~~

For an invariant within **a single document**, use an atomic conditional update:

~~~javascript
const result = db.promotions.updateOne(
  { _id: "PROMO-1", remainingUses: { $gt: 0 } },
  { $inc: { remainingUses: -1 } }
);

if (result.matchedCount === 0) {
  // No remaining uses left or promotion does not exist.
}
~~~

The predicate and decrement execute atomically in the database. If you must simultaneously create a separate `redemption` record and enforce "one use per user," the invariant spans multiple documents. Then redesign document boundaries, add unique indexes, use transactions, or build a verifiably idempotent workflow.

### 9.3. Dependencies on External Data

"`productId` must exist," "discount cannot exceed current item price," and "caller is authorized to edit this tenant" depend on other entities or caller context. They cannot be solved solely via JSON Schema on the promotion document.

For mutable referenced data, define **the authoritative source, snapshot/lock timing, consistency guarantees, and concurrent change handling**. A read model or cache may suffice for display, yet not always for transactional decisions.

## 10. Schema Evolution: Changing Rules When Data Already Exists

Document databases are often chosen for structural evolvability. That exact property means schema validation needs a clear rollout strategy.

Version 1 example:

~~~json
{
  "code": "NOVEMBER10",
  "amount": 10
}
~~~

New version:

~~~json
{
  "schemaVersion": 2,
  "code": "NOVEMBER10",
  "kind": "PERCENT",
  "amount": 10,
  "currency": null
}
~~~

If the new application immediately requires `kind` in every document, legacy records will fail validation. Meanwhile, an older worker still running during deployment may write documents without `kind`. Manage the transition deliberately.

### 10.1. The Expand → Migrate → Enforce Pattern

1. **Expand:** deploy code that reads both old and new shapes; temporarily permit both in validation if needed. New writes begin emitting the new fields per contract.
2. **Migrate/backfill:** migrate legacy documents in safe batches, recording checkpoints, progress metrics, and unconvertible edge cases.
3. **Enforce:** once all relevant app versions are compatible and existing records are migrated, tighten validators to reject invalid writes.
4. **Retire:** remove legacy compatibility branches once no writer or reader depends on them.

Never demand a "one-shot schema flip" while multiple writers are live. Rollouts must handle **the overlap window where old and new versions run side by side**, including late-arriving events processed by consumers.

### 10.2. Example: Renaming and Restructuring a Field

Suppose `discountPercent` evolves into `amount` plus `kind`:

~~~text
V1: { discountPercent: 10 }
V2: { kind: "PERCENT", amount: Decimal128("10") }
~~~

During transition, options include:

- New readers support V1 and V2; new writers emit only V2.
- Temporarily dual-write if older readers/writers truly need it, carefully handling divergence between the two fields.
- Backfill V1 to V2 with verification checks.
- Only afterward tighten validators and remove V1 support.

Tagging `schemaVersion` helps branch read and migration logic, yet **it does not automatically guarantee documents are valid**. Validators still need to describe allowed versions or transition states, and records carrying wrong versions must be detected.

### 10.3. New Rules May Be Unsatisfiable for Legacy Data

Some historical gaps cannot be fixed by inventing defaults:

- Legacy records lack `currency`, while amounts might be VND or USD.
- Old timestamps used local server time without recording an offset.
- `amount` sometimes meant percentage and sometimes flat currency without a `kind` discriminator.
- Old `status` records lack audit events to recover `publishedAt`.

When missing facts cannot be inferred safely, keep historical records under a distinct legacy version, flag them as "requires remediation," or run an owner-led data cleanup. **Never fabricate default values just to make a record look valid.**

## 11. Open Schema or Closed Schema?

When choosing validator strictness, classify the data first:

| Document Category | Usually Useful Approach | Reason |
| --- | --- | --- |
| Orders, payments, inventory | Strict validation of key fields and invariants | Bad values carry severe business impact |
| Customizable profiles with rich attributes | Strict core fields, structured extension section | Supports diverse data shapes per context |
| Immutable published events | Explicit schema version, compatible readers | Consumers may process events across versions |
| Multi-category product catalog | Type discriminator + per-group schema | Each product group has distinct specs |
| Logs/telemetry | Uniform core fields, optional metadata | Diverse, fast-changing producers |

Example of extensible attributes:

~~~json
{
  "productId": "P-42",
  "category": "BOOK",
  "name": "Databases",
  "attributes": {
    "author": "A. Writer",
    "pageCount": 320
  }
}
~~~

For `category = BOOK`, `author` and `pageCount` may be required. For `category = ELECTRONICS`, `voltage` or `warrantyMonths` may be required. This is a **conditional schema** keyed by discriminator. Depending on your database, you can:

- Express valid variants using supported schema branches.
- Use validator expressions for straightforward relationships.
- Enforce complex conditional rules in the domain layer while protecting the core in the database.

Avoid dumping everything into `Map<String, Object>` with zero rules: that hurts search, indexing, migrations, and API predictability.

## 12. Document Update Pitfalls

### 12.1. Full-Document Overwrites Can Drop New Fields

Suppose service A runs an older build, reads a document, and writes back the whole object; meanwhile service B added `publishedAt` or `auditMetadata`. When A saves its stale copy, the new fields vanish.

Countermeasures include:

- Use field-level updates (`$set` only modified fields) instead of full replacements where suitable.
- Use `version` and optimistic concurrency to reject stale overwrites.
- Manage schema compatibility across writers during rollouts.
- Use database validators to block missing required fields; note that **validators still cannot prevent dropping valid optional fields** without extra rules.

### 12.2. Do Not Split Dependent Fields Across Non-Atomic Writes

If an order moves from `DRAFT` to `CONFIRMED` while requiring `confirmedAt`, two separate writes expose an inconsistent intermediate state:

~~~text
UPDATE status = CONFIRMED
UPDATE confirmedAt = now()
~~~

If a validator requires `confirmedAt` whenever status is CONFIRMED, the first write fails. That is a **useful signal** that dependent fields should be updated in **the same atomic update operation** when supported by the database.

~~~javascript
db.orders.updateOne(
  { _id: "ORD-91", status: "DRAFT" },
  {
    $set: {
      status: "CONFIRMED",
      confirmedAt: new Date()
    },
    $inc: { version: 1 }
  }
);
~~~

This assumes the rest of the document is valid and `CONFIRMED` is a valid transition from `DRAFT`. If `matchedCount = 0`, distinguish missing record from state conflict and handle per API contract.

### 12.3. Invariants May Depend on Prior State

A validator checks the final document:

~~~text
status = ARCHIVED, archivedAt present  → valid
~~~

Yet it cannot tell whether transitioning from `CANCELLED` to `ARCHIVED` was permitted, or who initiated it. Preconditions such as **`prior status = DRAFT`** belong in the atomic update filter when required by business rules; the validator guarantees the final shape.

## 13. Systematic Validation Testing

A few successful inserts do not prove the data contract holds. Test across these categories:

| Category | Example Input | Expectation |
| --- | --- | --- |
| Missing | No `code` | Rejected if required |
| Null | `startsAt: null` | Rejected when BSON Date is required |
| Wrong type | `amount: "10"` | Rejected when Decimal128 is required |
| Numeric bounds | `amount = -1`, `0`, `100`, `100.01` for PERCENT | Matches boundary rules exactly |
| Time bounds | `startsAt == endsAt`; `startsAt > endsAt` | Rejected if positive duration is required |
| State conditions | `ACTIVE` missing `publishedAt` | Rejected |
| Nested | Empty `items`, missing `quantity`, mistyped element | Rejected per array schema |
| PATCH | Changing only `startsAt` making final interval invalid | Rejected at domain/database layer |
| Concurrency | Two writers sharing same version or last quota of 1 | Only writes meeting atomic conditions succeed |
| Backward compatibility | V1 docs read by V2 reader; V1 writer during rollout | Defined behavior or intentional rejection |
| Alternate write paths | Import jobs, consumers, admin scripts | Never silently produce contract-breaking records |

Test **single-field** and **cross-field** rules in unit tests at the domain layer, then run integration tests against a real database for BSON serialization, validators, transactions, unique indexes, and atomic updates. Mock objects in unit tests do not prove your driver serializes `BigDecimal` as Decimal128 or that the server runs the intended validator version.

**Do not confuse validation with data repair**: if `kind` is missing, never auto-guess `PERCENT` just because `amount <= 100`; it could be a 50,000 VND flat discount on a small item. Migrations must rely on verified sources to restore true semantics.

## 14. Observing and Operating Schema Validation

Strict validators are powerful, yet deploying them without observability can turn a schema change into widespread write failures.

Metrics to monitor:

- **Validation rejections** broken down by service, collection, rule, and application version.
- **Percentage of legacy documents non-conforming** to the target schema ahead of migration.
- **Backfill throughput, failed records, retries, and checkpoints** to avoid reprocessing the same data repeatedly.
- **Write/unique-index/optimistic-version conflicts** to separate bad data from normal contention.
- **Write latency and throughput** after adding complex validator expressions, since expressions consume compute.
- **Reader/writer compatibility** while multiple versions run concurrently.

Error messages should be actionable—such as "`endsAt` must be after `startsAt`" or "`amount` must be between 0 and 100 when `kind=PERCENT`"—without logging raw documents containing sensitive data or exposing internal database details to clients.

A safe rollout strategy typically inventories existing data, deploys compatible readers, optionally runs in observation/warn mode where supported, cleans up historical data, and only then enforces write rejection. Verify every write path emits the new schema before tightening rules.

### 14.1. Schema Documentation as a Living Contract

Maintain a versioned specification such as:

~~~text
Collection: promotions
Schema version: 2
Required: code, kind, amount, startsAt, endsAt, status
Types: code string; kind enum; amount decimal; startsAt/endsAt date
Cross-field: startsAt < endsAt
Conditional: kind=PERCENT => amount <= 100
Conditional: status=ACTIVE => publishedAt is Date
Unique scope: (tenantId, code) via unique index
State transition: DRAFT -> ACTIVE -> ARCHIVED
Concurrency: optimistic version or atomic condition
Migration: V1 and V2 read/write rules, backfill steps
Owner: promotions domain team
~~~

These lines are not executable validator syntax. They serve as a **shared contract so domain, API, database, and migration teams interpret rules consistently**. When multiple services interact, clarify who owns changes to that contract.

## 15. Practice Exercise

A booking management application stores documents shaped like:

~~~json
{
  "bookingId": "B-201",
  "roomId": "R-08",
  "checkIn": "2026-12-01T14:00:00Z",
  "checkOut": "2026-12-03T10:00:00Z",
  "status": "CONFIRMED",
  "confirmedAt": "2026-11-14T09:10:00Z",
  "guestCount": 2,
  "payment": {
    "currency": "VND",
    "totalMinor": 1800000
  }
}
~~~

Business requirements:

- Every booking has `bookingId`, `roomId`, `checkIn`, `checkOut`, `status`, and `guestCount`.
- `guestCount` is a positive integer; `checkIn < checkOut`.
- `status` is one of `DRAFT`, `CONFIRMED`, or `CANCELLED`.
- When `status = CONFIRMED`, `confirmedAt` must exist.
- If `payment` is present, it must include `currency` and a valid total amount.
- Two **CONFIRMED** bookings cannot overlap on the same room and time range.

Answer the following:

1. Which rules can be expressed with `required`, type checks, enums, or numeric bounds?
2. Which rules require comparing **two fields** within the same document?
3. Can a single-document validator on `bookings` prevent **two different bookings** from overlapping on the same room and dates? If not, how must the booking workflow or storage model change?
4. For a PATCH modifying only `checkIn`, why must you validate the post-update document?
5. If the schema changes to require `payment.currency` while historical records lack this field, how would you roll out the change step by step?
6. When two requests confirm bookings concurrently, how do you prevent both from passing a "check room availability" step and both committing?

**Solution guide:** Document shape and field types are protected by schema validation; `checkIn < checkOut` and `CONFIRMED => confirmedAt` are cross-field constraints; **preventing overlapping room bookings** spans multiple bookings and requires a reservation model with atomic/transactional operations, logical locking, or an appropriate synchronization mechanism. API-layer checks provide clear error responses, while database guardrails and concurrency controls protect against bad writes from other paths.

The core lesson of schema validation in document NoSQL is **defining clearly which states are valid to persist, including relationships among fields**. When rules depend on legacy data, other documents, or caller permissions, extend beyond schema validation to **domain validation, unique indexes, atomic updates, and transactions**. A flexible document model pays off long-term only when that flexibility is governed by an enforceable, evolvable data contract.
