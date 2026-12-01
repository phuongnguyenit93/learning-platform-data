# Representing Entities with Variable Attributes and Document Versions

An important characteristic of the **document model** in NoSQL is the ability to represent entities whose attributes are not completely identical. Within the same product catalog, a phone has RAM capacity and screen size; a shirt has size and material; and a product may gain new specifications years after the system has been in production. When storing data as documents, we can organize these attributes into fields, nested objects, or arrays without requiring every document to share the exact same fixed set of fields.

However, there are two problems that must be kept separate:

1. **Variable entity attributes:** entities of the same kind have optional attributes, entity subgroups have specialized fields, or structural data rules change over time.
2. **Versioned documents:** the application needs to know which structural version a document conforms to, how many times it has been updated, or whether previous states must be retained for lookup and auditing.

These two problems often appear together, yet **"flexible schema" does not mean "no schema,"** and **"versioned document" can carry several distinct meanings**. Failing to distinguish them leads to errors when reading older documents, lost updates under concurrent writes, or stored history that cannot reconstruct the desired state.

## 1. How Does a Document Represent an Entity?

A **document** typically contains field-name–value pairs and may include nested objects and arrays. JSON is a common display format; some DBMSs such as MongoDB store documents in **BSON**, with their own data types and rules.

Example of a phone in a product catalog:

~~~json
{
  "_id": "P-1001",
  "type": "phone",
  "name": "Phone A",
  "status": "ACTIVE",
  "price": {
    "amount": 8500000,
    "currency": "VND"
  },
  "attributes": {
    "ramGb": 8,
    "storageGb": 256,
    "screenInches": 6.5,
    "supportsEsim": true
  }
}
~~~

A shirt product resides in the same `products` collection but has a different set of attributes:

~~~json
{
  "_id": "P-2001",
  "type": "shirt",
  "name": "Shirt B",
  "status": "ACTIVE",
  "price": {
    "amount": 320000,
    "currency": "VND"
  },
  "attributes": {
    "size": "M",
    "material": "cotton",
    "color": "navy",
    "careInstructions": ["wash-cold", "do-not-bleach"]
  }
}
~~~

Both documents share a **common core**: `_id`, `type`, `name`, `status`, `price`. The `attributes` section captures characteristics specific to each product type. With this representation, the application can read all commonly needed information for a product in a single lookup by ID.

### "Entity" Does Not Mean "One Document" in Every Situation

An *entity* is a business concept with a relatively stable identity: customer, product, contract, order. A *document* is the representation and storage unit provided by the DBMS. Often one entity maps to one document, but not always:

- An order can contain an array of line items **embedded** inside the same document.
- A customer can have a profile document, a set of addresses, and many transaction documents linked by ID.
- An entity can have a **current-state document** alongside multiple **version history** documents.
- A reporting document can aggregate information across multiple entities and serve as **derived data**, rather than an authoritative source of record.

Therefore, before deciding whether to embed or split, identify the **unit of reads/writes, atomic update boundaries, frequency of change, and document size**.

## 2. Three Common Kinds of Attribute Changes

Not every attribute change carries the same meaning. They can be grouped into three scenarios:

| Scenario | Example | Design Challenge |
| --- | --- | --- |
| **Differences across entities** | Phones have RAM, shirts have size | Representing entity groups that do not share every field |
| **Attributes appearing or disappearing over a lifecycle** | A new product has no reviews yet; after sales it gets `averageRating` | Distinguishing missing, not applicable, unknown, and real values |
| **Field structure/semantics changing across system versions** | `priceVnd` changing to `price.amount` + `price.currency` | Reading older documents, migrating data, maintaining compatibility |

For example, within the same phone category:

~~~json
{
  "_id": "P-1002",
  "type": "phone",
  "name": "Phone C",
  "attributes": {
    "ramGb": 12,
    "storageGb": 512
  }
}
~~~

This document **does not have `supportsEsim`**. You should not automatically conclude the device does not support eSIM; the information may not have been entered yet, the attribute may not apply, or an older data version may not have had that field. The right handling depends on business conventions and the schema.

Another kind of change is when a product was originally represented as:

~~~json
{
  "_id": "P-1001",
  "name": "Phone A",
  "priceVnd": 8500000
}
~~~

After expanding to multiple currencies, the application moves to:

~~~json
{
  "_id": "P-1001",
  "name": "Phone A",
  "price": {
    "amount": 8500000,
    "currency": "VND"
  }
}
~~~

This is a **schema change**. If the new application only reads `price.amount` while the database still contains documents that only have `priceVnd`, results may be missing or fail. A flexible schema lets both representations coexist at the storage layer; the application must still handle the difference.

## 3. Ways to Represent Entities with Heterogeneous Attributes

### 3.1. Placing All Attributes at the Same Level

Example:

~~~json
{
  "_id": "P-1001",
  "type": "phone",
  "name": "Phone A",
  "ramGb": 8,
  "storageGb": 256,
  "screenInches": 6.5
}
~~~

The advantage is a concise document with direct access paths: `ramGb`, `storageGb`. Drawbacks emerge when the system has hundreds of product groups: core and specialized attributes mix together, identical field names may carry different meanings, and it becomes hard to tell which fields belong to which product type.

This approach works well when there are few entity types, a small number of specialized fields, and clear naming conventions. It is not inherently wrong; what matters is that the application manages the fields and their types.

### 3.2. Separating the Core from an Extensible Attributes Section

Example:

~~~json
{
  "_id": "P-1001",
  "type": "phone",
  "name": "Phone A",
  "status": "ACTIVE",
  "attributes": {
    "ramGb": 8,
    "storageGb": 256,
    "screenInches": 6.5
  }
}
~~~

The core lets shared features (product listings, status, name, owner) access a uniform structure. The `attributes` section holds fields that depend on `type`.

Advantages:

- Clear boundary between **common attributes** and **specialized attributes**.
- New attributes can be introduced without adding fields to every document.
- Easy to apply `type`-specific validation rules in the application.

Trade-offs:

- You cannot assume every document contains every `attributes.*` path.
- Queries filtering or sorting on dynamic fields must account for indexes and data types.
- Different entity groups may require different schema validation rules, increasing application logic complexity.

### 3.3. Name–Value Attribute List

Some systems managing user-defined specifications represent them as:

~~~json
{
  "_id": "P-1001",
  "type": "phone",
  "attributes": [
    {
      "code": "ram",
      "value": 8,
      "unit": "GB"
    },
    {
      "code": "screen",
      "value": 6.5,
      "unit": "inch"
    }
  ]
}
~~~

This approach lets each attribute carry metadata such as `code`, `unit`, measurement source, recorded timestamp, or display label; however, querying "RAM of 8 GB or higher" is more complex than using a direct path like `attributes.ramGb`. If all values are stored as strings, such as `"8"` and `"16"`, numeric comparisons and sorting will be semantically wrong without type conversion.

When filtering on multiple attributes inside an array of objects, you must also ensure the conditions match **the same element** if that is a business requirement. For example, in MongoDB, the `$elemMatch` operator expresses same-element matching; exact syntax and indexing capabilities must be verified per product.

### 3.4. Splitting Document Types or Collections by Group

Another option is to store `phones` and `shirts` in separate collections, or keep separate extension documents linked to the product ID:

~~~text
products
  P-1001 → {name, status, price, type:"phone"}
  P-2001 → {name, status, price, type:"shirt"}

phone_specs
  P-1001 → {ramGb, storageGb, screenInches}

shirt_specs
  P-2001 → {size, material, color}
~~~

This approach can be useful when each group has significantly different query patterns, indexes, lifecycles, or access permissions. In return, querying full product details may require combining data from multiple places or making additional requests. **The document model does not force everything to be embedded into one giant document.**

### Choosing a Representation by Access Pattern

| Access Pattern | Option Worth Evaluating |
| --- | --- |
| Reading core profile and specialized attributes together | Document with a common core and nested `attributes` |
| Attributes with their own metadata, varying per user | Attribute array or attribute definition table/structure |
| Frequent filtering on RAM, storage, or dimensions | Explicitly typed fields and indexes on queried paths |
| Each product group has completely different update rules | Dedicated collections or separate extension documents |
| An attribute set grows unboundedly and updates very frequently | Consider splitting to avoid oversized documents and write contention |

You cannot decide based solely on the word "flexibility." You need to know how data will be **read by ID, filtered by attributes, partially updated, and how many distinct variants exist**.

## 4. Distinguishing Missing Fields, Null, Defaults, and Invalid Values

In data with optional attributes, the following four states are distinct:

~~~json
{"_id":"A", "attributes":{"warrantyMonths":12}}
{"_id":"B", "attributes":{"warrantyMonths":null}}
{"_id":"C", "attributes":{}}
{"_id":"D", "attributes":{"warrantyMonths":"unknown"}}
~~~

- **A:** has the numeric value 12.
- **B:** has the field with value `null`; you must define whether `null` means unknown, not applicable, or cleared.
- **C:** missing the field; could be not yet entered, from an older schema version, or not applicable.
- **D:** string value `"unknown"`; mismatches the numeric type if the schema expects warranty months as a number.

Do not conflate `null`, missing fields, `0`, empty strings, and `false`. For example:

- Warranty months equal to `0` may mean no warranty.
- Missing the warranty field may mean not yet specified.
- A `null` value may be used to represent "not applicable," if that is an agreed convention.

**Default values** must also have a clear source of truth: defaulted in the UI, in the document reader, in the business layer, or persisted into the store? If the system default later changes from 12 months to 6 months, should documents missing the warranty field receive the new default? That is a business decision, not merely a syntax detail.

### Caveat When Querying Missing Fields

Example in MongoDB:

~~~javascript
// Find documents where the attribute path exists.
db.products.find({
  "attributes.warrantyMonths": { $exists: true }
});

// Find documents where the value is numeric.
db.products.find({
  "attributes.warrantyMonths": { $type: "number" }
});
~~~

These two queries serve different purposes: `$exists` checks field presence (even when its value is `null`), whereas `$type` checks the value's type per MongoDB rules. A query using `{ field: null }` matches both null and missing fields in many cases; design intentionally to avoid inaccurate reporting.

## 5. Flexible Schemas Still Need a Structural Contract

A document DBMS may allow documents without a uniform set of columns. That **does not exempt you from defining a schema** at the business layer.

A contract for type `phone` might state:

~~~yaml
entityType: phone
requiredCoreFields:
  - _id
  - type
  - name
  - schemaVersion
  - revision
attributeRules:
  ramGb:
    type: integer
    min: 1
    required: true
  storageGb:
    type: integer
    min: 1
    required: true
  supportsEsim:
    type: boolean
    required: false
~~~

This is an **illustrative specification**, not a configuration file that MongoDB reads natively. To enforce it, the application must implement appropriate validation or translate the rules into a validator supported by the DBMS.

Validation can be applied across multiple layers:

1. **UI layer:** guides data entry with valid fields and provides early feedback.
2. **API/application:** validates business rules, conditional values based on `type`, versions, and update permissions.
3. **DBMS:** uses schema validation, constraints, or type checks if supported by the product; protects data when other clients write directly.
4. **Ingestion pipelines:** verifies data types, encodings, time-zone/unit conventions, and mapping rules.

Do not validate only in the UI, because data can also arrive via batch imports, other services, or administrative scripts.

### Per-Entity-Group Schemas

A heterogeneous collection typically needs conditional rules:

~~~text
type = "phone" → attributes.ramGb and storageGb are positive integers
type = "shirt" → attributes.size is in {S, M, L, XL}
type = "book"  → attributes.isbn follows book ISBN rules
~~~

Checking only that "`attributes` is an object" is not enough to enforce business rules. Conversely, forcing every product type to have `ramGb` makes no sense either. The solution is a **common core** paired with **type-specific schemas**, along with an explicit decision on unknown fields.

Allowing arbitrary keys inside `attributes` also introduces invalid field names, semantic duplicates, typos (`storageGb` vs. `storageGB`), oversized arbitrary payloads, and hard-to-manage indexes. A system with extensible attributes may need an **attribute registry**: code, type, unit, applicable categories, searchability, edit permissions, and definition version.

## 6. "Document Version" Has at Least Four Meanings

A field named `version` by itself is usually too ambiguous. In design, separate:

| Version Kind | Question It Answers | Example Field |
| --- | --- | --- |
| **Schema version** | Which data structure/semantics does this document follow? | `schemaVersion: 2` |
| **Technical edit revision** | How many times has the document been updated, to detect concurrent overwrites? | `revision: 7` |
| **Business version** | Which release of the product/contract/policy is this? | `businessVersion: "2026.2"` |
| **Historical version** | What was the document's state at an earlier point in time? | Snapshot with `entityId`, `revision`, `recordedAt` |

Example of a document carrying the first three metadata fields:

~~~json
{
  "_id": "P-1001",
  "type": "phone",
  "schemaVersion": 2,
  "revision": 7,
  "businessVersion": "2026.2",
  "name": "Phone A",
  "attributes": {
    "ramGb": 8,
    "storageGb": 256
  },
  "createdAt": "2026-09-01T08:00:00Z",
  "updatedAt": "2026-10-12T09:15:00Z"
}
~~~

- `schemaVersion = 2` states how to interpret the document's structure. Many documents can share the same schema version even if updated at different times.
- `revision = 7` indicates the logical modification count of **this specific document**. Revision changes on tracked updates, with the increment amount and trigger defined by the application contract.
- `businessVersion = "2026.2"` is the business product release. It may remain unchanged even when price or inventory changes, and may require its own independent entity if multiple product versions are sold concurrently.

**Do not equate `schemaVersion` with `revision`.** One schema version may apply to millions of documents; one document's revision may increment hundreds of times while its structure remains unchanged.

## 7. Schema Version: Supporting Old and New Documents Together

Suppose the application initially stored prices like this:

~~~json
{
  "_id": "P-1001",
  "schemaVersion": 1,
  "type": "phone",
  "name": "Phone A",
  "priceVnd": 8500000,
  "specifications": {
    "ramGb": 8
  }
}
~~~

Version 2 supports multiple currencies and consistent field names:

~~~json
{
  "_id": "P-1001",
  "schemaVersion": 2,
  "type": "phone",
  "name": "Phone A",
  "price": {
    "amount": 8500000,
    "currency": "VND"
  },
  "attributes": {
    "ramGb": 8
  }
}
~~~

A document DBMS can store both without altering a table in the traditional sense. However, the **reading program** must know how to handle them:

~~~text
                Document from DBMS
                        │
                schemaVersion?
                 /          \
                1            2
                │            │
         Convert to        Validate against
       current model        current model
                │            │
                └─────┬──────┘
                      ▼
          Product in application
         with uniform output shape
~~~

### Reading Older Versions with an Upcaster

Illustrative JavaScript example:

~~~javascript
function toCurrentProduct(doc) {
  switch (doc.schemaVersion ?? 1) {
    case 1:
      return {
        id: doc._id,
        type: doc.type,
        name: doc.name,
        price: {
          amount: doc.priceVnd,
          currency: "VND"
        },
        attributes: doc.specifications ?? {},
        schemaVersion: 2,
        revision: doc.revision ?? 1
      };

    case 2:
      return {
        id: doc._id,
        type: doc.type,
        name: doc.name,
        price: doc.price,
        attributes: doc.attributes ?? {},
        schemaVersion: 2,
        revision: doc.revision ?? 1
      };

    default:
      throw new Error("Unsupported product schema version");
  }
}
~~~

This function builds a **unified in-memory read model**; it does not automatically modify the document stored in the DBMS. The convention "missing `schemaVersion` means v1" is only valid if the application knows for certain that legacy documents omitted this field. If a document is missing fields due to corrupted data, silently defaulting it to version 1 can mask bugs.

For monetary values, the `amount + currency` format still requires rules on minor units, rounding, and numeric types to avoid discrepancies; changing structure alone does not solve every business constraint.

### Different Kinds of Schema Changes

| Change | Example | What to Consider |
| --- | --- | --- |
| Adding an optional field | `supportsEsim` | Distinguishing missing field from false |
| Adding a required field | `currency` | How to backfill old data and define valid defaults |
| Renaming a field | `specifications` → `attributes` | Readers/migrations supporting both names during transition |
| Changing data type | `price: "8500000"` → number | Bad legacy data and existing queries/indexes |
| Splitting a field | `priceVnd` → `price.amount` + `price.currency` | Semantic transformation, not just a rename |
| Merging fields | `firstName` and `lastName` → `displayName` | Potential loss of ability to recover the original parts |
| Changing meaning | `discount: 10` from percentage to currency amount | Dangerous because name/type match while semantics differ |
| Changing embed/reference structure | Embedded `supplier` → `supplierId` | Requires extra lookup/join and consistency handling |

Whether a schema change is considered **backward-compatible** depends on both *readers* and *writers*. Adding an optional field can be safe for readers that ignore unknown fields, but breaking if readers use strict validation that rejects any unrecognized property.

## 8. Choosing a Schema Evolution Strategy

There are several strategies for keeping new applications and old data working together.

### 8.1. Read and Transform on Demand (*Lazy Migration*)

Keep old data in the DBMS and transform it to the current application structure when read. When an update occurs, the application can write the document back in the new schema.

**Advantages:** avoids migrating all data immediately; well-suited when old data is rarely accessed or the dataset is too large to migrate in one pass.

**Disadvantages:** complicates the read path; DBMS queries filtering directly on new fields will miss old documents, because the upcaster only runs **after documents are fetched**.

For example, a query filtering on `price.amount` will not find v1 documents that only have `priceVnd`, even if the application has `toCurrentProduct`. Complete results require querying both representations, building a normalized index/read model, or running a backfill.

### 8.2. Batch Migration (*Eager/Batch Migration*)

Run a job that reads v1 documents, transforms them, and writes them back as v2.

**Advantages:** once complete, the system can focus on a single structure; indexes and validation become easier to standardize.

**Disadvantages:** incurs CPU, I/O, write load, runtime duration, contention risks with live business updates, and requires handling partial migration failures.

A practical migration needs to:

1. Identify the input scope and the exact schema version to convert.
2. Transform each document **idempotently**: re-running must not further distort data.
3. Perform conditional writes to avoid overwriting concurrent user updates while the migration runs.
4. Track converted document counts, type-conversion errors, outlier records, and progress.
5. Verify that applications/consumers support the new structure before removing legacy support.

Never treat a single `updateMany` command as sufficient when historical data has heterogeneous shapes.

### 8.3. Write New Format While Supporting Both Old and New Reads

A common phased rollout:

~~~text
Phase 1: Readers understand v1 and v2; writers still write v1
Phase 2: Writers write v2; readers still understand v1 and v2
Phase 3: Backfill remaining v1 documents
Phase 4: Measure and verify no consumers still require v1
Phase 5: Remove v1 read logic when safe
~~~

If multiple service versions run concurrently during deployment, verify **forward/backward compatibility** between writers and readers. For instance, an older instance that only understands `priceVnd` can fail if a newer instance has just migrated a document to only have `price.amount`.

### 8.4. Writing Two Representations Concurrently (*Dual-Write Fields*)

For a short transition window, a document might carry both:

~~~json
{
  "_id": "P-1001",
  "schemaVersion": 2,
  "priceVnd": 8500000,
  "price": {
    "amount": 8500000,
    "currency": "VND"
  }
}
~~~

This keeps older readers working, but the two representations can **drift out of sync** on updates. You must define which field is the primary source of truth, rules for updating both together, and when the old field will be retired. Avoid extending dual-write indefinitely, as it turns one document into two competing sources of values.

## 9. Revision: Protecting Concurrent Updates with Optimistic Concurrency

Another issue separate from schema version is **overwriting someone else's changes** (*lost update*).

Suppose a product currently looks like:

~~~json
{
  "_id": "P-1001",
  "schemaVersion": 2,
  "revision": 7,
  "name": "Phone A",
  "attributes": {
    "ramGb": 8,
    "storageGb": 256
  }
}
~~~

Two users edit concurrently:

~~~text
User A reads revision 7                 User B reads revision 7
   │                                      │
   ▼                                      ▼
Changes name to "Phone A Plus"          Changes ramGb to 12
   │                                      │
   ▼                                      ▼
Overwrites full doc as revision 8       Overwrites doc from stale read
                                          │
                                          ▼
                             Can lose User A's change
~~~

A common solution is **optimistic concurrency control (OCC)**: the client sends the revision it read, and the DBMS updates only if the current revision still matches. If it no longer matches, the application reports a conflict or re-reads and resolves it.

MongoDB example using a conditional update on **a single document**:

~~~javascript
const expectedRevision = 7;

const updated = db.products.findOneAndUpdate(
  {
    _id: "P-1001",
    revision: expectedRevision
  },
  {
    $set: {
      name: "Phone A Plus",
      updatedAt: new Date()
    },
    $inc: {
      revision: 1
    }
  },
  {
    returnDocument: "after"
  }
);

if (updated === null) {
  throw new Error("Document was modified or does not exist");
}
~~~

Key points:

- The filter includes both `_id` and `revision`; the operation matches only if the document is still at the expected revision.
- `$set` updates the intended fields rather than replacing the entire document from a stale snapshot.
- `$inc` increments the revision within **the same update command**.
- If no matching document is found, the application must handle the conflict or missing record rather than silently treating the update as successful.

This example illustrates MongoDB semantics; exact return details of `findOneAndUpdate` may vary by driver and version options. When using a driver API, verify results against that driver's actual contract.

### Field-Level Updates Avoid Some Conflicts but Do Not Replace OCC

Suppose A only updates `name` and B only updates `attributes.ramGb` with separate `$set` commands. In some cases both operations succeed without losing each other's changes. However, if a business rule requires checking that "RAM and price must change together," field-level updates alone do not protect the full invariant.

**When to use OCC?** Whenever a client reads data, edits it, and saves it back, and overwriting a newer state is unacceptable. OCC is especially valuable for admin forms, configuration editors, profiles, and multi-device updates.

**When a conflict occurs:** options include returning HTTP `409 Conflict`, asking the user to reload, showing a diff, or automatically merging when business rules are well-defined. Blindly retrying by overwriting the newer version defeats the entire purpose.

### Do Not Let Revision Turn into SchemaVersion

If a product's name is edited 100 times, `revision` may reach 107 while `schemaVersion` remains 2. If the structure changes from v2 to v3, `schemaVersion` increments per the data contract; `revision` may also increment if the migration writes a document change and concurrency control requires it. The two numbers do not need to match.

## 10. Storing Version History: Current State, Snapshots, and Business Releases

Having a **revision for conflict detection** does not automatically mean the system retains all prior states. If only the current document is stored, updating from revision 7 to 8 means revision 7's contents may no longer exist.

When business requirements ask to view "the contract before editing," "the product price at order time," or "who changed which specification," **history** must be designed explicitly.

### 10.1. Storing Only the Current Document

~~~text
products
  P-1001 → revision=8, current state
~~~

Advantages: simple reads/writes and low storage footprint. Limitations: cannot recover revision 7 solely from the current document. `updatedAt` tells you when the latest update occurred, not what the previous values were.

### 10.2. Current Document Plus an Immutable Snapshot Collection

~~~text
products (current)
  P-1001 → revision=8

product_revisions (history)
  (P-1001, 6) → snapshot v6
  (P-1001, 7) → snapshot v7
  (P-1001, 8) → snapshot v8
~~~

Example of a history record:

~~~json
{
  "entityId": "P-1001",
  "revision": 7,
  "schemaVersion": 2,
  "recordedAt": "2026-10-12T09:15:00Z",
  "changedBy": "operator:U42",
  "changeReason": "Updated product configuration",
  "snapshot": {
    "type": "phone",
    "name": "Phone A",
    "attributes": {
      "ramGb": 8,
      "storageGb": 256
    }
  }
}
~~~

A unique key on `(entityId, revision)` prevents duplicate historical versions. Storing full snapshots makes reading the state at any revision straightforward, though it consumes storage if every minor edit writes the full document. When storage must be reduced, consider storing *diffs/deltas* with periodic snapshots, at the trade-off of more complex state reconstruction.

**Consistency caveat:** if the application writes `products` and then writes `product_revisions` in two independent statements, a failure in between can leave the current state updated without history recorded. If complete history is required, design transactions or change-capture/outbox mechanisms appropriate to your DBMS. An atomic single-document update does not make updates across two collections atomic.

### Update Pattern with History Recording

At the algorithmic level:

~~~text
Input: productId, expectedRevision, patch, actor

BEGIN TRANSACTION (if supported by the DBMS and deployment)
  1. Find document by productId and expectedRevision.
  2. If no match → report conflict, abort transaction.
  3. Apply patch per schema and business rules.
  4. Increment revision, update updatedAt/updatedBy.
  5. Save new state to products.
  6. Write snapshot (entityId, newRevision) to product_revisions.
COMMIT

After commit:
  - If needed, emit change event via a reliable mechanism.
  - If commit fails, do not report the update as succeeded.
~~~

The algorithm above **is not executable syntax**. Different document systems support different transaction semantics and limits; implementations must account for retries, network errors, write concerns, and publishing events outside transactions.

### 10.3. Business Versions as Independent Entities

Not every "version" is merely a technical snapshot. For instance, a contract may have official releases `v1` and `v2`; both may need to coexist because users signed `v1` and legal rules forbid altering signed terms.

A design could look like:

~~~text
contracts
  C-1001 → {currentBusinessVersion:"v2"}

contract_versions
  (C-1001, "v1") → {terms:..., publishedAt:..., immutable:true}
  (C-1001, "v2") → {terms:..., publishedAt:..., immutable:true}
~~~

Here `businessVersion` carries **business-workflow meaning**, not just a write counter. Fixing a typo in a draft, changing approval status, and publishing a new official version can be three operations governed by different rules.

## 11. Time and History: Two Kinds of "When"

When storing historical documents, distinguish:

- **Recorded/transaction time:** when the data was saved into the system.
- **Effective/valid time:** when a value is considered true in reality or under a contract.

For example, a price takes effect on November 1, while staff enter the change on October 28:

~~~json
{
  "productId": "P-1001",
  "businessVersion": "price-2026-11",
  "priceVnd": 9000000,
  "recordedAt": "2026-10-28T04:00:00Z",
  "effectiveFrom": "2026-11-01T00:00:00+07:00"
}
~~~

In this case, `recordedAt` differs from `effectiveFrom`. If you ask "when did the system **learn about** the new price?", use recorded time; if you ask "what price was **in effect** at 9:00 AM on November 2?", examine effective time.

A system storing both time axes moves toward **bitemporal data**, though simply having two timestamp fields does not automatically answer every historical query. You must define rules for corrections, non-overlapping validity intervals, time zones, and deterministic selection of the active record at any point in time.

### Change History Differs from an Event Log

Example:

~~~text
Snapshot revision 7:
  status = PAID
  shippingAddress = "Da Nang"

Events:
  OrderPaid
  ShippingAddressCorrected
~~~

A snapshot states **what the state is**; events state **what happened**. In an event-sourced design, events can be the authoritative source for reconstructing state, with the current document serving as a projection. Adding a snapshot history collection alone does not turn an architecture into event sourcing.

## 12. Indexes and Queries When Attributes, Schemas, or Versions Change

Documents with many variants make indexing strategy even more important.

For example, in MongoDB, an application searches for phones with at least 8 GB of RAM:

~~~javascript
db.products.createIndex({
  type: 1,
  "attributes.ramGb": 1
});

db.products.find({
  type: "phone",
  "attributes.ramGb": { $gte: 8 }
});
~~~

An index on `attributes.ramGb` can accelerate this specific query. However, `shirt` documents lack this field; legacy documents may store RAM under `specifications.ramGb`; and malformed documents might store `"8GB"` instead of the number 8.

Issues to address:

- **Consistent field names:** `ramGb`, `ramGB`, and `ram_gb` are three distinct paths.
- **Consistent data types:** the number 8 and the string `"8"` do not behave identically in comparisons.
- **Paths across schema versions:** an index on the new field name does not automatically cover queries against the old field name.
- **Optional fields:** indexes can be paired with existence filters or `type` filters, though their storage/write cost must be measured.
- **Arrays and nested fields:** the DBMS may create multikey indexes; understand same-element predicate semantics and index limitations.
- **Unpredictable attributes:** some DBMSs support wildcard indexes, but overly broad indexes consume storage and write throughput; they do not replace query design.

For example, MongoDB supports a wildcard index on fields inside `attributes`:

~~~javascript
db.products.createIndex({
  "attributes.$**": 1
});
~~~

This is a **MongoDB-specific capability**, not a universal feature across all document DBMSs. It can fit flexible ad-hoc filters, but you must weigh filter frequency, sorting behavior, specialized index types, index size, and data churn.

### Querying by Revision

For a history collection, a unique index/key such as:

~~~javascript
db.product_revisions.createIndex(
  { entityId: 1, revision: 1 },
  { unique: true }
);

db.product_revisions.find({
  entityId: "P-1001"
}).sort({ revision: -1 }).limit(10);
~~~

supports retrieving the most recent versions of an entity. If the application asks for "state at time T," indexes on `recordedAt` or `effectiveFrom` and proper version-selection logic may matter more than revision numbers.

**Avoid storing an ever-growing `snapshots` array inside a single document** for every edit. Documents have DBMS-imposed size limits, and updating or reading the entire history becomes expensive; storing each revision as its own record generally enables cleaner pagination, retention, and indexing.

## 13. Partial Updates, Full Document Replacement, and Consistency

With a document DBMS, distinguish three operations:

1. **Updating a single field:** e.g., changing `attributes.ramGb`.
2. **Replacing the entire document:** the client sends back the complete new JSON.
3. **Updating multiple related documents:** e.g., updating a product and its history record, or a product and a read index in another collection.

MongoDB example:

~~~javascript
db.products.updateOne(
  { _id: "P-1001", revision: 7 },
  {
    $set: {
      "attributes.ramGb": 12,
      updatedAt: new Date()
    },
    $inc: { revision: 1 }
  }
);
~~~

Updating by path leaves other fields in the same document intact. Still, if business logic couples two fields—for instance, `ramGb` must be compatible with `modelCode`—the application must validate that invariant on update.

**Do not assume multi-document atomicity by default.** Some document DBMSs support multi-document transactions with specific constraints; some distributed deployments limit atomicity scope. In MongoDB, single-document updates are atomic, whereas coordinating multiple documents with all-or-nothing guarantees requires an explicit transaction.

### Preventing Overwrites from Stale Clients

In a product editing form, a client might load revision 7 and keep the form open for 15 minutes. Meanwhile, another service updates the product to revision 8. If the stale client submits a full-document replacement without checking the revision, fields updated by the other service can be wiped out.

An API contract can require:

~~~http
PATCH /products/P-1001
If-Match: "7"
Content-Type: application/json

{
  "attributes": {
    "ramGb": 12
  }
}
~~~

This illustrates the **version-checking concept** at the API layer. HTTP `If-Match` uses an entity tag (*ETag*) per standard semantics; a system may encode the revision as an ETag, provided it defines and issues ETags and matching rules properly. The endpoint and payload above are API design examples, not a built-in MongoDB API.

## 14. Evolving Schemas Safely When Multiple Services Read the Data

A collection may be consumed by APIs, search indexing pipelines, data sync jobs, analytics, and batch processes. When a schema changes, each consumer may upgrade on a different schedule.

Example data flow:

~~~text
              products collection
                     │
         ┌───────────┼─────────────┐
         ▼           ▼             ▼
     Product API   Search index   Analytics ETL
       (v2)          (v1)            (v1)
~~~

If `priceVnd` is immediately replaced by `price.amount` as soon as the Product API upgrades to v2, Search and Analytics still reading v1 may see missing data. A schema rollout process should include:

- **Inventory readers/writers:** services, scripts, batch jobs, export tools, and reports.
- **Check compatibility:** do older clients tolerate new fields? Do they still write old fields and drop new ones?
- **Use multi-phase deployment:** deploy readers supporting multiple versions, then new writers, then backfill data, and finally remove legacy support.
- **Define source of truth:** if two temporary representations coexist, which one is authoritative?
- **Track progress:** v1/v2 document ratios, upcast errors, index status, consumer lag, reconciliation results.
- **Handle malformed records:** documents lacking enough information to migrate must be reported, quarantined, or handled via business rules—never filled with fabricated values.

If the new schema allows user-defined attributes, evaluate the impact on exports and downstream consumers. Arbitrary field names could collide with reserved system fields or cause unbounded growth in indexed paths.

## 15. Security, Retention, and Auditability of Versioned Documents

Storing historical snapshots increases data volume and sometimes preserves **information that was edited or deleted from the current document**. This affects access control, data protection, and policy-driven deletion requirements.

For example, if a user updates their shipping address and the system retains all snapshots, the old address remains in the history collection. Clearly define:

1. Who can read and who can modify **history**?
2. Are any fields excluded from snapshots, such as access tokens or secrets?
3. How long is history retained? Are there rules for deleting or masking sensitive data?
4. When the schema evolves, can older snapshots still be decoded and displayed accurately?
5. If the current document is deleted per a valid request, how are related replicas, indexes, backups, and snapshots handled?
6. Are `changedBy`, `changeReason`, and `recordedAt` recorded from a trusted server source rather than self-reported by clients?

For strict audit requirements, simply storing mutable snapshot records in a collection is usually insufficient to prove history has not been tampered with. You need access controls, tamper-evident storage, immutability protections, or reconciliation mechanisms matching actual compliance needs. These must be designed intentionally; they do not emerge automatically from a `revision` field.

## 16. Comprehensive Scenario: A Product Profile Evolving Across Versions

Suppose a store sells phones, laptops, and accessories. Initially, each product only has a name, a VND price, and a few specs. Six months later, the system must support multiple currencies, brands, type-specific attributes, and edit history for reconciliation.

A current document might be designed as:

~~~json
{
  "_id": "P-1001",
  "tenantId": "T-01",
  "type": "phone",
  "schemaVersion": 2,
  "revision": 8,
  "name": "Phone A Plus",
  "status": "ACTIVE",
  "price": {
    "amount": 9000000,
    "currency": "VND"
  },
  "attributes": {
    "ramGb": 12,
    "storageGb": 256,
    "supportsEsim": true
  },
  "createdAt": "2026-09-01T08:00:00Z",
  "updatedAt": "2026-11-01T03:00:00Z"
}
~~~

The design plan can include:

1. **Stable identity:** `_id` is the product code, `tenantId` scopes ownership; authentication and authorization are still enforced at the appropriate layer.
2. **Common core:** `type`, `name`, `status`, `price`, timestamps.
3. **Specialized attributes:** `attributes` validated against the schema for each `type`, with explicit types and units.
4. **Schema version:** `schemaVersion` records how to read the document; readers support v1/v2 during the transition.
5. **Concurrency revision:** `revision` increments on updates per contract; conditional updates prevent stale overwrites.
6. **History:** a `product_revisions` collection stores snapshots keyed by `entityId` and `revision` if business needs require viewing prior versions.
7. **Query-driven indexes:** ID for detail lookups; `tenantId + type + status` for listings; `attributes.ramGb` if filtering phones by RAM is needed.
8. **Migration:** backfill v1 documents after new readers are deployed, controlling conflicts and tracking failed documents.

### Example Document Read Questions

**"What specifications does product P-1001 currently have?"** → read the current document by `_id`, interpret it based on `schemaVersion`, and display `attributes` according to `type`.

**"Find phones with at least 8 GB RAM in tenant T-01."** → query by `tenantId`, `type`, and `attributes.ramGb`; ensure older documents are covered, or clearly state the scope of migrated data.

**"Who changed RAM from 8 GB to 12 GB?"** → `revision = 8` alone cannot answer this; you need history with actor/timestamp/diff or a corresponding audit event.

**"How do we preserve all changes when two admins edit a product concurrently?"** → use conditional updates on revision with a conflict-handling policy, or an appropriate transaction mechanism.

**"If a phone's attributes change, do past orders change too?"** → depends on whether orders embed a snapshot of product info at purchase time or reference the live product document. For price/tax/item-name details that must remain immutable per transaction, explicitly store **point-in-time purchase data** instead of always reading live catalog values.

## 17. Pitfalls to Avoid

| Common Misconception | More Accurate Understanding |
| --- | --- |
| "Document DBMSs don't need schemas." | Schemas still exist as data contracts, validation, and business rules, even when the DBMS allows flexible structures. |
| "Documents in the same collection can have arbitrary types without affecting the app." | Missing, mistyped, or mismatched fields can break queries, indexes, and downstream consumers. |
| "Having `updatedAt` means we have versioning." | A timestamp neither preserves old snapshots nor prevents lost updates. |
| "`schemaVersion` increments on every edit." | Schema version tracks structural format; `revision` increments per document edit. |
| "`revision` is history." | Revision is a counter/condition for update checks; reading past states requires separate history storage. |
| "All edits must overwrite the entire document." | Many DBMSs support updating a single path/field, though atomicity and business invariants still apply. |
| "With an upcaster, querying the new field finds all old documents." | Upcasters run after reading; the DBMS still filters against the stored representation. |
| "Keeping all snapshots is always safe." | Snapshots carry storage costs, sensitive data, access-control needs, and retention policies. |
| "Changing schemas does not affect indexes." | Field names, types, and structures change, making old indexes/queries ineffective or wrong. |
| "MongoDB automatically resolves all update conflicts." | Single operations are atomic, but read-modify-write flows across clients still require OCC or equivalent mechanisms. |

## 18. Practice Exercises

### Exercise 1 — Attributes Varying by Type

A system has three product types: phones (RAM, storage), shirts (size, material), and books (ISBN, page count). Design a document structure with a common core and `attributes`. Indicate which fields are required for all products and which are required only for specific `type` values.

**Hint:** use `_id`, `type`, `name`, `status` as the core; validate `attributes` by type. Do not require shirts to have `ramGb` or phones to have `isbn`.

### Exercise 2 — Distinguishing Missing and Null

Three phone documents have `supportsEsim` set to `true`, `null`, and completely missing, respectively. Describe the possible business interpretations and explain why the last two cases should not default to `false`.

**Hint:** `null` and missing can mean "unknown," "not applicable," "not yet entered," or "legacy data version." A schema contract is needed to interpret them.

### Exercise 3 — Two Kinds of Versions

A document has `schemaVersion = 3` and `revision = 45`. A staff member edits only the product name. Under standard OCC design, which value should change? A week later, the system changes the price structure to a new object format. Which values need to be considered for change?

**Hint:** editing the name typically increments `revision` without changing `schemaVersion`; changing the schema updates `schemaVersion`, and the migration may also increment `revision` if it counts as a tracked write under the update contract.

### Exercise 4 — Querying Legacy Documents

A collection has 30% v1 documents using `priceVnd` and 70% v2 documents using `price.amount`. One screen queries only `price.amount >= 1000000`. Why might results be incomplete even though the application knows how to upcast v1?

**Hint:** the filter executes inside the DBMS against stored fields before the upcaster runs. You need a query covering both versions, a migration, or a normalized read model.

### Exercise 5 — Lost Update

Two admins read a product at revision 8; one changes the name, the other changes RAM. Both replace the entire document. Describe the lost-update scenario and propose a conditional update filter using `_id` and `revision`.

**Hint:** the first request succeeds while revision is 8 and bumps it to 9; the second request filtering on revision 8 matches nothing and must report a conflict instead of silently overwriting.

### Exercise 6 — Guaranteed History

Legal compliance requires viewing every published version of a contract. Is storing only the current `contracts` document with an incrementing `revision` sufficient? If a separate history collection is added, what happens if writing the current document succeeds while writing history fails?

**Hint:** not sufficient; you must store immutable published versions and ensure consistency between the primary record and history per your architecture, alongside access-control and retention rules.

## 19. Decision Framework for Variable-Attribute Documents

For each entity type, you can write a short specification:

~~~yaml
entity: Product
identity: "_id (stable per tenant)"
commonFields:
  - tenantId
  - type
  - name
  - status
variantFields: "attributes, validated according to type"
currentSchemaVersion: 2
schemaCompatibility: "Readers accept v1 and v2 during migration"
concurrency:
  mechanism: "Optimistic revision check"
  conflictHandling: "Reject stale edits and request reload/merge"
history:
  enabled: true
  storage: "Separate immutable snapshots keyed by entityId + revision"
  retention: "According to product/business policy"
queries:
  - "Find by _id"
  - "List by tenantId + type + status"
  - "Filter phones by attributes.ramGb"
migration:
  strategy: "Read both, write new, backfill old"
~~~

This is a **design document template**, not a ready-made DBMS configuration. Before deployment, specify concrete validation schemas, transaction guarantees, authorization mechanisms, load metrics, and recovery plans.

The core principle is to separate three decisions: **how variable attributes are represented**, **how schemas are interpreted and migrated across releases**, and **which mechanism tracks edits and history**. A sound NoSQL document design relies not merely on the ability to add arbitrary fields, but on stable identity, explicit data contracts, safe update operations, and accurate querying across versions.
