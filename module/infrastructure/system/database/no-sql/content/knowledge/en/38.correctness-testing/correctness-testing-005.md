# Testing Schema Validation and Coexisting Data Versions

A Java product-catalog service stores data in MongoDB. Older documents hold `title` and `priceVnd`; a new application release switches to `name` and a `price` object while adding `schemaVersion: 2`. During a rolling deployment, some instances still run the old code while others run the new code. The system also has batch jobs writing legacy payloads, queued events replaying, and unbackfilled documents. One day bugs appear: the new application reads a v1 document and returns price `0`; the old application overwrites a v2 document and wipes its new fields; a PATCH API drops a required field without being blocked because the validator is configured in warn-only mode.

The challenge is not just defining a JSON Schema. It is **testing correctness when multiple data versions and multiple software versions run concurrently**: which records are permitted to exist, which readers must decode which versions, which writers may emit which formats, which invariants records must preserve across CREATE/UPDATE/UPSERT/DELETE, and when legacy support can safely be retired.

This lesson belongs to the **Correctness Testing** chapter in the **Database NoSQL** module. We combine **database schema validation, application validation, serialization/contract tests, compatibility matrices, migration/backfill, concurrency, and intentional negative fixtures** to prove the system never silently misreads, overwrites fields, or rejects valid data during phased rollouts.

> **Principle:** "A document is valid under the current schema" and "documents read and write correctly throughout an upgrade" are **two different propositions**. For a system to be correct, you must test both steady states and transitional states.

Examples are educational material, not production-ready configurations. Validator capabilities and parameter names vary by database, version, and deployment; always verify against your target engine's exact documentation.

## 1. Schema in NoSQL Does Not Mean a Single JSON Shape

Depending on the NoSQL model:

- **Document:** field shapes, BSON/JSON types, nested objects, arrays, validation rules, indexes, collations.
- **Key-value:** byte/JSON/Protobuf formats, key namespaces, TTLs, serialization versions, application-defined semantics.
- **Wide-column:** keyspaces, tables, column types, partition/clustering keys, schema agreement, TTLs, data-model contracts.
- **Graph:** node/edge/property types, business constraints, relationship representation versions.
- **Managed key-value/document:** service-enforced key schemas and indexes, while many payload fields are validated at the application layer.

A NoSQL database can accept heterogeneous documents **without guaranteeing that every reader interprets them properly**. Schema testing must span from on-disk storage to APIs and business logic.

## 2. Three Validation Layers and Their Responsibilities

| Layer | What It Controls | Typically Insufficient For |
|---|---|---|
| **Database / storage validator** | Field types, required fields, allowed values, document shape, engine-scoped constraints | Cross-document rules, full authz, which versions active readers actually support |
| **Application / domain validator** | Business invariants, authorization scope, transformations, command semantics | Writers bypassing the service or admin commands |
| **Serialization / contract validator** | Decoding v1/v2/v3, API/event compatibility, type mapping | Atomic writes, cluster-wide uniqueness, verifying DB persistence |

Test **each layer** and **the interactions between them**. If the API blocks bad input while a batch job writes directly to the DB, bad data still enters unless the DB enforces constraints. If the DB permits v1 documents while Java readers have dropped v1 support, the application still breaks.

## 3. Running Example: Three Shapes of `Product`

**Version 1 — legacy, no `schemaVersion` field:**

~~~json
{
  "_id": "p-101",
  "title": "Wooden Desk",
  "priceVnd": 125000,
  "active": true,
  "revision": 4
}
~~~

**Version 2 — new format:**

~~~json
{
  "_id": "p-101",
  "schemaVersion": 2,
  "name": "Wooden Desk",
  "price": {
    "amountVnd": 125000,
    "currency": "VND"
  },
  "lifecycle": "ACTIVE",
  "revision": 5
}
~~~

**Version 3 — extended categorization:**

~~~json
{
  "_id": "p-101",
  "schemaVersion": 3,
  "name": "Wooden Desk",
  "price": {
    "amountVnd": 125000,
    "currency": "VND"
  },
  "lifecycle": "ACTIVE",
  "tags": ["furniture", "indoor"],
  "revision": 6
}
~~~

These examples assume `amountVnd` is an integer VND amount without fractional-currency unit conversions. Production systems must explicitly specify numeric types, units, bounds, and business rounding rules.

## 4. Data Schema Version Differs from Update Revision

Distinguish:

- `schemaVersion`: which contract (v1/v2/v3) encodes the document.
- `revision`: the **per-entity** counter incremented on business mutations for concurrency control.
- `eventVersion`: version of the event envelope.
- `applicationVersion`: running binary/release version.
- `migrationVersion`: database schema migration execution state.
- `CDC position`: opaque change-stream cursor, not itself a business version.

A product can remain at `schemaVersion=2` across 100 updates while `revision` climbs from 5 to 105. Never use `schemaVersion` to detect lost updates. Conversely, `revision=100` does not reveal which schema version the document uses.

## 5. Unversioned Legacy Data Must Be Explicitly Defined

Many systems accumulate millions of records before introducing `schemaVersion`. You can define:

~~~text
If schemaVersion is absent and document matches legacy structure:
  read as v1.
If schemaVersion == 2:
  read as v2.
If schemaVersion == 3:
  read as v3.
If schemaVersion is null, string "2", number 4, or invalid:
  return a controlled data error.
~~~

Never treat **null** and **absent** as identical. Nor should you assume v1 simply because `name` is missing when the record might actually be a corrupted v2 document.

Test suites must cover unversioned legacy fixtures, explicit supported versions, and unsupported/corrupted versions.

## 6. "Valid" Must Be Defined per Operation Type

Different operations raise distinct questions:

- **Create:** is a writer still allowed to create v1 once v2 is standard?
- **Full replace:** are dropped old or new fields detected?
- **Partial update:** after PATCH, is the entire resulting document still valid?
- **Upsert:** do the update path and insert path produce the same schema?
- **Read:** can readers decode every version they commit to support?
- **Delete:** are tombstone, TTL, and retention semantics preserved?
- **Backfill:** is v1 → v2 conversion idempotent and value-preserving?
- **CDC replay:** can an older event roll back a newer document?
- **Restore:** are schemas, validators, and application releases compatible with the recovery point?

Testing only valid `POST` inserts proves nothing about schema validation across the remaining operations.

## 7. Define Business Invariants Before Choosing a Validator

Product example:

1. Product ID `_id` is non-empty and immutable after creation.
2. `amountVnd` is a non-negative integer within defined bounds.
3. `currency == "VND"` for this catalog.
4. `lifecycle` belongs to `ACTIVE`, `PAUSED`, `ARCHIVED`.
5. V1 `title` and v2/v3 `name` map to the same business name.
6. Never default price to `0` when missing or undecodable.
7. A product's tenant cannot be modified by unauthorized requests.
8. `revision` increments accurately on every successful business write.
9. V3 `tags` is a bounded string array that cannot bloat document size.
10. Product version must never regress due to an older writer.

Enforce each invariant at the **right boundary**: types/enums in validators; uniqueness via indexes/conditional writes; tenant authorization in service/DB policies; cross-record invariants via transactions or dedicated protocols.

## 8. Reader–Data Support Matrix

Suppose:

| Reader Release | v1 legacy | v2 | v3 |
|---|---|---|---|
| R1 old | Yes | Not guaranteed | No |
| R2 transitional | Yes | Yes | Only after compatibility testing |
| R3 expanded | Yes | Yes | Yes |
| R4 post-v1 sunset | No, explicit error | Yes | Yes |

"Not guaranteed" means **do not route that data version to it** until compatibility is proven experimentally. Never assume a reader that ignores unknown fields is safe: if it writes the document back, it may **wipe those unknown fields**.

Every "Yes" cell in the matrix needs tests with concrete fixtures and operations—not merely checking that deserialization throws no exception.

## 9. Writer–Output Format Matrix

| Writer | Newly Created Format | Which Documents May It Update? |
|---|---|---|
| W1 old | v1 | Only v1, if permitted by routing/protocol |
| W2 transitional | v2 | v1/v2 per migration policy |
| W3 new | v3 | v1/v2/v3 via tested adapters |
| Background backfill | v2 or v3 | Only with a source-revision guard |
| CDC consumer | Target schema | Per ordering and idempotency contract |

A safe rollout aims to **prevent W1 from overwriting v2/v3**. Even if R1 can read shared fields from v2, a full document replacement from W1 will strip fields added by W2/W3.

## 10. Backward, Forward, and Full Compatibility

Always state the direction explicitly:

- **New reader reading old data:** backward data compatibility.
- **Old reader reading new data:** forward data compatibility.
- **Old writer updating new data:** write compatibility, harder than read compatibility.
- **New writer emitting events to old consumers:** event forward compatibility.
- **Readers handling multiple versions simultaneously:** mixed-version support.

Example:
~~~text
R2 can read v1 and v2.
W2 writes v2.
R1 cannot read v2.
~~~

If you deploy W2 before retiring all R1 instances, traffic hitting R1 will fail. The standard rule is **expand readers first, then switch writers**, never flipping both arbitrarily at once.

## 11. Expand – Migrate – Contract

~~~mermaid
flowchart LR
    A["V1 stable"] --> B["Expand readers/validators to understand v1+v2"]
    B --> C["Deploy v2 writers under control"]
    C --> D["Checkpoint-tracked backfill v1 -> v2"]
    D --> E["Reconcile/verify zero v1 remaining"]
    E --> F["Contract: block v1 writers, tighten validator"]
    F --> G["V2 stable"]
~~~

During the expand phase, legacy records remain live. Begin the contract phase only after proving:
- Zero legacy records remain in the target scope.
- Zero old producers, batch jobs, or CDC/retry replays still emit the old format.
- Old readers are decommissioned or safely isolated from v2 traffic.
- Backup/restore requirements for reading v1 snapshots are accounted for.
- Business metrics and error budgets are healthy.

**Never tighten the validator before legacy writes and data migration are completely resolved.**

## 12. MongoDB: Collection Validators Differ from App-Side JSON Schema

MongoDB collection validators support `$jsonSchema` using MongoDB's supported keywords and BSON types, validating writes per configuration.

Common rules:
- `bsonType`: BSON data types.
- `required`: required fields.
- `properties`: field definitions and nested objects.
- `enum`: allowed values.
- `minimum`: numeric lower bound.
- `additionalProperties`: controls extra fields when explicitly desired.

MongoDB is not a drop-in replacement for every generic JSON Schema library keyword/draft. Check **keyword support and BSON types for your server version**. Specifically, `NumberInt`, `NumberLong`, `Double`, and `Decimal128` must not be lumped together like JavaScript `Number` when precision matters.

## 13. MongoDB: Validator for v2

Example in `mongosh` in a test environment:

~~~javascript
db.createCollection("products_v2_test", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["schemaVersion", "name", "price", "lifecycle", "revision"],
      properties: {
        schemaVersion: { enum: [2] },
        name: { bsonType: "string", minLength: 1 },
        price: {
          bsonType: "object",
          required: ["amountVnd", "currency"],
          properties: {
            amountVnd: { bsonType: ["int", "long"], minimum: 0 },
            currency: { enum: ["VND"] }
          }
        },
        lifecycle: { enum: ["ACTIVE", "PAUSED", "ARCHIVED"] },
        revision: { bsonType: ["int", "long"], minimum: 0 }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});
~~~

Illustrative cases:
- V2 with all required fields and valid price: allowed.
- Missing `price`: rejected.
- `amountVnd: "125000"` as string: rejected.
- `lifecycle: "DELETED_FOREVER"`: rejected.
- Negative price: rejected.

This validator **does not enforce everything**: uniqueness requires indexes, tenant authorization requires authorized enforcement layers, and cross-document checks require other mechanisms.

## 14. MongoDB: Transitional Validator Allowing Both v1 and v2

During migration, a collection may need to allow **both unversioned v1 and explicit v2**. Conceptual example:

~~~javascript
db.createCollection("products_mixed_test", {
  validator: {
    $or: [
      {
        $and: [
          { schemaVersion: { $exists: false } },
          { $jsonSchema: {
              bsonType: "object",
              required: ["title", "priceVnd", "active", "revision"],
              properties: {
                title: { bsonType: "string", minLength: 1 },
                priceVnd: { bsonType: ["int", "long"], minimum: 0 },
                active: { bsonType: "bool" },
                revision: { bsonType: ["int", "long"], minimum: 0 }
              }
          }}
        ]
      },
      {
        $jsonSchema: {
          bsonType: "object",
          required: ["schemaVersion", "name", "price", "lifecycle", "revision"],
          properties: {
            schemaVersion: { enum: [2] },
            name: { bsonType: "string", minLength: 1 },
            lifecycle: { enum: ["ACTIVE", "PAUSED", "ARCHIVED"] },
            revision: { bsonType: ["int", "long"], minimum: 0 },
            price: {
              bsonType: "object",
              required: ["amountVnd", "currency"],
              properties: {
                amountVnd: { bsonType: ["int", "long"], minimum: 0 },
                currency: { enum: ["VND"] }
              }
            }
          }
        }
      }
    ]
  },
  validationLevel: "strict",
  validationAction: "error"
});
~~~

Key details:
- The v1 branch requires `schemaVersion` **not to exist**; `null` does not qualify as v1.
- The v2 branch requires explicit `schemaVersion: 2`.
- V3 is not yet permitted in this example.
- If forbidding extra fields, configure `additionalProperties` carefully, accounting for `_id` and valid system fields.
- In production, plan safe validator updates alongside existing records and concurrent writers.

An `$or` validator illustrates mixed-schema policy, not proof that every MongoDB deployment feature behaves identically across versions.

## 15. MongoDB: `validationLevel` and `validationAction` Must Be Tested

Distinguish:

- `validationLevel: "strict"`: applies validation to inserts and updates per engine semantics.
- `validationLevel: "moderate"`: applies special rules when updating existing documents that are already invalid; **never assume it validates every write**.
- `validationAction: "error"`: rejects writes violating the validator.
- `validationAction: "warn"`: permits writes while logging warnings per database mechanism.

When legacy invalid documents exist, `moderate` or `warn` helps during transitions—**yet fails any requirement stating "all new writes are strictly enforced" unless exact behavior is verified**.

Tests should verify **persisted outcomes**, not just API returns:
1. Insert invalid data.
2. Update a valid document into an invalid state.
3. Update an already-invalid document.
4. Run under each validation mode.
5. Read back the database and inspect logs/counters per observability setup.

## 16. MongoDB: Validation Bypass Privileges

Certain commands/tools support `bypassDocumentValidation` when the caller holds the required privilege. While helpful for imports or repairs, it also provides a backdoor for invalid data in production.

Test:
- Regular service accounts **cannot** bypass validation.
- Migration principals hold strictly approved, scoped privileges only when needed.
- Bypass operations carry auditing, TTLs, and narrow scope.
- Bypassed records are re-checked via validator/backfill.
- Bypass privileges are revoked once migration finishes.
- Backup restores are not assumed to contain only post-validation documents.

**Collection validators do not protect against authorized principals allowed to bypass them**; access control and change governance are integral to correctness.

## 17. Missing, Null, Empty, and Wrong Type Are Four Distinct Cases

For field `name`:

~~~json
{"schemaVersion":2}
{"schemaVersion":2,"name":null}
{"schemaVersion":2,"name":""}
{"schemaVersion":2,"name":19}
~~~

If `required: ["name"]` only checks existence, `null` passes presence checks; add `bsonType: "string"`. Empty strings require `minLength` or domain validation. Number `19` must be blocked by type checking.

Never automatically convert:
~~~text
Missing price -> 0.
Invalid currency -> VND.
Unknown enum -> ACTIVE.
~~~

inside a parser without business approval, as corrupt data turns into **fake valid values**. Tests must verify parsers fail explicitly or quarantine records.

## 18. Numeric Types and Precision Issues

Payloads may look identical in JSON:
~~~json
{"priceVnd":125000}
~~~

Yet BSON or source APIs may encode `Int32`, `Int64`, `Double`, or `Decimal128`. Across Java and JavaScript, test:
- Values near 32-bit integer limits.
- Values exceeding JavaScript `Number`'s safe integer range.
- Decimal precision and rounding.
- Negative values, zero, and extreme upper bounds.
- String `"125000"` from imports.
- `NaN`/`Infinity` if input paths can produce and accept them.
- Overflow during addition or multiplication.
- Type mismatches after serialize/deserialize cycles.

Define a **canonical unit and type**: e.g., 64-bit integer VND amount within business bounds. Never let one writer store `Long` and another store `Double` merely because display strings look alike.

## 19. Enum Evolution Is Not Simply Adding a Value

Suppose v2 `lifecycle` supports only:
~~~text
ACTIVE, PAUSED, ARCHIVED
~~~

W3 adds `DISCONTINUED`. Reader R2 may:
- Throw an exception.
- Fall back to a wrong default like `ACTIVE`.
- Drop the record.
- Render an unknown state.

Test each behavior. Safe strategies:
- Block W3 from emitting the new value while R2 is still active.
- Expand readers first to handle unknown enums safely if business permits.
- Use feature flags and traffic gating.
- Relax/update schema validators only after client compatibility is proven.

Never map `DISCONTINUED` to `ACTIVE` just to avoid throwing exceptions—that changes business semantics.

## 20. Unknown Fields: Ignoring on Read May Be Fine; Wiping on Write Is Not

V2 document:
~~~json
{
  "schemaVersion":2,
  "name":"Wooden Desk",
  "price":{"amountVnd":125000,"currency":"VND"},
  "lifecycle":"ACTIVE",
  "metadata":{"origin":"supplier-import"}
}
~~~

A reader needing only `name` and `price` can ignore `metadata`. Yet if it deserializes into a DTO lacking `metadata` and calls `replaceOne` on the full document, `metadata` vanishes.

Tests must distinguish:
- **Tolerant read:** safely ignores unrecognized fields.
- **Preserving write:** PATCHes only permitted fields.
- **Full replacement:** requires a complete contract-compliant document or is forbidden for older writers.
- **Unknown-field policy:** when to reject unknown inputs to block payload injection.

A tolerant reader is not automatically a compatible writer.

## 21. Nested Objects and Arrays Have Specific Edge Cases

V3 `tags`:

~~~json
{"schemaVersion":3,"tags":["furniture","indoor"]}
~~~

Cases to test:
- `tags` missing.
- `tags: null`.
- `tags: []`.
- `tags` containing `null`, numbers, or objects.
- Duplicate tags.
- Overly long tags or empty strings.
- Unexpected nested object fields.
- Whether array ordering is significant.
- Document size exceeding engine limits.
- Deterministic backfill rules for legacy tags.

Database validators can enforce array types and bounds depending on engine; business rules may also require uniqueness and Unicode normalization beyond simple validator checks.

## 22. Partial Updates Must Leave the Whole Document Valid

A PATCH:

~~~javascript
db.products.updateOne(
  { _id: "p-101" },
  { $unset: { name: "" } }
);
~~~

With strict validation, removing required `name` from a v2 document must be rejected. If validation is too loose or a writer bypasses it, corrupted state enters the DB.

Tests:
- `$set` a valid field.
- `$unset` a required field.
- `$set` a wrong type inside a nested object.
- Replace part of `price` and accidentally drop `currency`.
- Update multiple individually valid fields whose combination is invalid.
- Concurrent PATCHes on the same document.
- Matched update with zero modification.
- Missing document.

**A syntactically valid update payload can still produce an invalid business state** if validation inspects only the request DTO rather than the resulting state.

## 23. Full Replace Is a Common Source of Field Loss

Scenario:

~~~text
R1 reads old document.
W2 updates to schema v2, adding price.currency.
R1 still holds old DTO in memory.
R1 replaces the entire document using old DTO data.
~~~

Without a version guard, the document suffers a **schema downgrade** or loses fields.

A safer update pattern:

~~~javascript
db.products.updateOne(
  { _id: "p-101", revision: 5, schemaVersion: 2 },
  {
    $set: { name: "New Wooden Desk" },
    $inc: { revision: 1 }
  }
);
~~~

This is a conceptual conditional update. Callers must inspect `matchedCount`; `0` indicates a stale revision, schema mismatch, or missing record. Never retry blindly by stripping the revision predicate.

## 24. Upsert: Insert and Update Branches Can Produce Two Different Schemas

Example:

~~~javascript
db.products.updateOne(
  { _id: "p-200" },
  {
    $set: { name: "Small Chair" },
    $setOnInsert: {
      schemaVersion: 2,
      lifecycle: "ACTIVE",
      price: { amountVnd: NumberLong("55000"), currency: "VND" },
      revision: NumberLong("0")
    }
  },
  { upsert: true }
);
~~~

This illustrates an upsert. If the document already exists in v1, `$setOnInsert` does not run; `$set` adds `name` while leaving `title`, `priceVnd`, and absent `schemaVersion`—creating a hybrid document.

Tests must cover:
- Upsert when key is absent.
- Upsert when v1 exists.
- Upsert when v2 exists.
- Upsert when v3 exists.
- Two writers upserting the same key concurrently.
- Races with `DELETE`/TTL.
- Index uniqueness and retry outcomes.

**Sharing one upsert code path for create and update does not guarantee clean schema transitions.**

## 25. CAS and Revisions Prevent Lost Updates, Not Schema Errors

Suppose:
~~~text
A reads revision=4.
B reads revision=4.
A updates price, commits revision=5.
B updates lifecycle based on revision=4.
~~~

If B writes unconditionally, A's change is lost. CAS:
~~~text
UPDATE only IF revision=4.
~~~

B receives a conflict and must re-read schema-compliant state before computing its new mutation.

However, CAS **does not validate price types, enums, or required fields**. Combine:
- Concurrency preconditions.
- DB and application schema validation.
- Business invariant validation.
- Authorization.

## 26. Schema Migrations Must Be Idempotent and Version-Guarded

Backfill v1 → v2:
~~~text
Read legacy Product.
Validate v1.
Transform to v2.
Apply only if source state/revision still matches.
Record progress.
~~~

Pseudocode example:

~~~javascript
function toV2(old) {
  if (old.schemaVersion !== undefined) {
    throw new Error("EXPECTED_LEGACY_V1");
  }
  if (typeof old.title !== "string" || old.title.length === 0) {
    throw new Error("INVALID_LEGACY_TITLE");
  }
  if (!Number.isSafeInteger(old.priceVnd) || old.priceVnd < 0) {
    throw new Error("INVALID_LEGACY_PRICE");
  }
  return {
    schemaVersion: 2,
    name: old.title,
    price: { amountVnd: old.priceVnd, currency: "VND" },
    lifecycle: old.active ? "ACTIVE" : "PAUSED"
  };
}
~~~

This JavaScript snippet illustrates transformation logic; for BSON `Int64` values beyond JavaScript's safe-integer range, use proper 64-bit handling rather than unsafe coercion.

## 27. Backfill Must Check Source Revision at Commit Time

Timeline:
~~~text
T0: Migrator reads v1, revision=4.
T1: API updates name, revision=5.
T2: Migrator writes v2 from snapshot revision=4.
~~~

If T2 overwrites unconditionally, the new name is lost.

MongoDB pattern:

~~~javascript
const patch = toV2(legacy);
const result = db.products.updateOne(
  {
    _id: legacy._id,
    schemaVersion: { $exists: false },
    revision: legacy.revision
  },
  {
    $set: patch,
    $unset: { title: "", priceVnd: "", active: "" },
    $inc: { revision: 1 }
  }
);

if (result.matchedCount === 0) {
  // Another writer changed state or schema; re-read and decide.
}
~~~

A single-document update applies field changes atomically within MongoDB's document boundary, though business semantics should still be verified post-conversion. When invariants span multiple documents, use multi-document transactions or appropriate coordination.

## 28. Scanning for Backfill While the Source Is Still Taking Writes

Do not rely on simple offset pagination over a mutating dataset:

~~~text
Page 1: skip 0 limit 1000.
Concurrent insert/delete.
Page 2: skip 1000 limit 1000.
~~~

Records can be skipped or processed twice.

Prefer:
- Snapshot cursors / consistent reads where supported.
- Key-range scans over stable keys.
- Per-shard/partition checkpoints.
- Coverage counts and reconciliation.
- Bounded concurrency and QPS.
- CDC/outbox to capture ongoing writes.
- Idempotent retries keyed by schema/revision.
- Quarantining untransformable records.

Completing a scan does not prove zero legacy records remain if old writers keep creating new v1 records.

## 29. Source of Truth During Coexistence

Define clearly:
~~~text
Production MongoDB: authoritative source.
Migration worker: transforms valid documents with version guards.
Search/Redis: read models or caches, never source-schema authorities.
CDC: propagates committed changes downstream.
~~~

When two applications write two schemas to the same collection, enforce clear rules:
- Which writers may emit v1, v2, or v3.
- Whether schema downgrades are forbidden.
- Who increments `revision`.
- Whether background writes pass through validation.
- What privileges direct DB/admin write paths hold.

Never let clients choose arbitrary schema versions just by supplying `schemaVersion` in payloads.

## 30. CDC Events and Replays Are Versioned Too

Old event:

~~~json
{
  "eventType": "ProductUpdated",
  "eventSchemaVersion": 1,
  "productId": "p-101",
  "priceVnd": 125000
}
~~~

New event:

~~~json
{
  "eventType": "ProductUpdated",
  "eventSchemaVersion": 2,
  "productId": "p-101",
  "price": {"amountVnd":125000,"currency":"VND"}
}
~~~

If a consumer handles only v2, replaying last month's queue will fail. Test:
- Consumer v2 reading both v1 and v2 events.
- Replayed v1 event never overwriting a newer-revision v2 document.
- Duplicates and retries producing zero extra effects.
- `DELETE`/tombstones handled accurately.
- Whether full-document after-images or deltas contain enough data to transform.
- Checkpoints saved only after durable target application.

**Database records and event-history records can follow independent version lifecycles.**

## 31. Never Equate Event Version with Source Document Version

A `schemaVersion=3` document may still emit an `eventSchemaVersion=1` envelope if the event contract did not change. Conversely, a v2 event might describe a mutation against a v1 document during migration.

Name and document each clearly:
~~~text
eventSchemaVersion
documentSchemaVersion
sourceRevision
operationId
eventId
~~~

If a consumer compares `eventSchemaVersion` to decide which update is newer, that is a severe ordering bug. Ordering must rely on **source revision, event log position, or an ordered protocol**, never serialization format version.

## 32. `DELETE`, TTL, and Tombstones During Migration

A v1 key is read for backfill and then deleted:
~~~text
T0 backfill reads document v1.
T1 source DELETES document.
T2 CDC applies DELETE.
T3 backfill writes v2 from stale snapshot.
~~~

Without tombstones or version gates, the deleted record resurrects.

Test:
- `DELETE` before backfill.
- `DELETE` after snapshot read but before target write.
- `DELETE` event arriving before vs. after an upsert.
- TTL expiry vs. explicit `DELETE` semantics.
- Soft deletes preserving status and retention.
- Resnapshot after CDC cursor expiry.

In document version history, distinguish **business-state deletion from physical storage cleanup**.

## 33. Schema Validation Does Not Enforce Uniqueness

Two products:
~~~json
{"_id":"p-1","tenantId":"t-1","externalSku":"sku-9"}
{"_id":"p-2","tenantId":"t-1","externalSku":"sku-9"}
~~~

Each document passes JSON Schema individually, yet business rules require unique `(tenantId, externalSku)`.

Require:
- Unique indexes or conditional writes within engine-supported scope.
- Awareness of sharding constraints on uniqueness.
- Concurrent create tests.
- Upsert conflict tests.
- Legacy duplicate cleanup before building unique indexes.
- Partial/sparse index tests where used.

**Single-document validity and cross-document uniqueness are separate contracts.**

## 34. Validation Does Not Enforce Tenant Isolation

A schema-valid document belonging to the wrong tenant:

~~~json
{
  "_id":"p-101",
  "tenantId":"tenant-B",
  "schemaVersion":2,
  "name":"Wooden Desk",
  "price":{"amountVnd":125000,"currency":"VND"},
  "lifecycle":"ACTIVE"
}
~~~

Passes schema checks yet must never be created by a tenant A principal.

Tests must verify:
- Tenant filters derived from verified auth contexts.
- Blocking updates attempting to change `tenantId`.
- Never trusting client-supplied `tenantId` alone.
- Read/write authorization tests across every supported schema version.
- Backfills never merging cross-tenant keys.
- Raw error messages never leaking another tenant's data.
- Storage validation does not substitute for service authorization.

## 35. Both "Strict Readers" and "Tolerant Readers" Have Their Place

**Strict reader:** rejects non-conforming data; ideal on financial and authorization decision paths.

**Tolerant reader:** accepts unknown fields or documented older/newer versions; ideal during rolling upgrades and for event consumers.

However, **tolerance must have boundaries**:
- Unknown optional field: safe to ignore when reading.
- Unknown lifecycle enum: may require failing safely.
- Missing required price: never default to `0`.
- Unsupported version: fail explicitly instead of guessing.
- Type mismatch: quarantine and alert rather than silently coercing.

Base choices on business impact rather than setting `ignoreUnknown=true` everywhere.

## 36. Java: Adapter Supporting Multiple Schema Versions

Illustrative snippet, not complete framework code:

~~~java
record PriceView(long amountVnd, String currency) {}

PriceView parsePrice(Document doc) {
    Object version = doc.get("schemaVersion");

    if (version == null && !doc.containsKey("schemaVersion")) {
        // Legacy v1: verify exact type; never coerce missing to 0.
        Object value = doc.get("priceVnd");
        if (!(value instanceof Number number)) {
            throw new InvalidStoredProductException("INVALID_V1_PRICE");
        }
        return new PriceView(number.longValue(), "VND");
    }

    if (Integer.valueOf(2).equals(version)
            || Integer.valueOf(3).equals(version)) {
        Document price = doc.get("price", Document.class);
        if (price == null || !price.containsKey("amountVnd")) {
            throw new InvalidStoredProductException("INVALID_PRICE");
        }
        Object amount = price.get("amountVnd");
        if (!(amount instanceof Number number)) {
            throw new InvalidStoredProductException("INVALID_PRICE_TYPE");
        }
        String currency = price.getString("currency");
        return new PriceView(number.longValue(), currency);
    }

    throw new UnsupportedSchemaVersionException(String.valueOf(version));
}
~~~

This illustrates **version-routing logic** only; it omits numeric precision/range checks, enum/currency validation, full null safety, and business schema rules. Tests must verify those checks explicitly; never assume `Number.longValue()` handles every BSON numeric type safely.

## 37. Java: Never Mask Errors with Silent Defaults

Anti-pattern:

~~~java
long price = Optional.ofNullable(document.getLong("priceVnd"))
        .orElse(0L);
~~~

When a v2 document lacks `priceVnd`, the price silently becomes `0` with no exception. That is **silent data corruption on the read path**, even though the database stored the record properly.

Better practice:
- Parse according to `schemaVersion`.
- Throw a typed error when a required field is missing.
- Emit error metrics tagged by version and operation.
- Never log raw PII or full documents.
- Maintain a quarantine and backfill workflow.
- Never pass fabricated default values to checkout or payment flows.

For non-critical display fields, documented fallbacks may be acceptable, provided tests confirm invariants remain intact.

## 38. Java: Contract Tests Between Writers and Readers

Test sketch:

~~~java
@Test
void readerV2CanReadLegacyV1() {
    Document legacy = fixture("product-v1.json");
    ProductView result = readerV2.read(legacy);
    assertEquals("Wooden Desk", result.name());
    assertEquals(125000L, result.priceVnd());
}

@Test
void readerRejectsUnknownVersion() {
    Document future = new Document("schemaVersion", 99);
    assertThrows(UnsupportedSchemaVersionException.class,
        () -> readerV2.read(future));
}
~~~

`product-v1.json` is an illustrative fixture name; no external file outside this lesson is implied.

Required tests:
- Writer W2 produces documents accepted by the DB validator.
- R2 decodes all v1 and v2 fixtures.
- W2 preserves optional metadata during PATCHes.
- R1 never receives v2 records unless proven compatible.
- R3 handles v1/v2/v3 per policy.
- Unsupported or corrupted versions fail cleanly in a controlled way.

## 39. Golden Fixtures Need Diversity, Not Just One Happy Case

A practical fixture catalog:
~~~text
v1-minimal-valid
v1-with-extra-legacy-fields
v1-missing-price
v1-price-as-string
v1-empty-title
v2-minimal-valid
v2-full-valid
v2-null-name
v2-missing-currency
v2-unknown-lifecycle
v2-negative-price
v2-extra-fields
v3-valid-tags
v3-tags-wrong-type
v3-empty-tags
unknown-version
version-null
mixed-v1-v2-fields
~~~

Every fixture needs documented expected outcomes:
- Valid stored state?
- Which readers can decode it?
- Which writers can update it?
- How does migration transform it?
- Which HTTP error or quarantine code applies?
- Is any business meaning lost?

**Negative fixtures matter just as much as positive ones**, since validation only proves its worth when rejecting bad inputs.

## 40. Required Test Matrix by Operation

| Operation | v1 Data | v2 Data | v3 Data | Invalid Input |
|---|---|---|---|---|
| `INSERT` | Per legacy-writer policy? | Must be valid | Only when v3 enabled | Rejected |
| `FIND` / read | Appropriate adapter | Exact values | Only supporting readers | Clear error |
| `UPDATE $set` | No invalid hybrid | Preserves full invariant | Preserves future fields | Rejected |
| `UPDATE $unset` | Required legacy fields | Required new fields | Required new fields | Rejected |
| `REPLACE` | Blocks downgrade | Preserves metadata | Preserves tags | Rejected |
| `UPSERT` missing | Emits designated schema | Emits designated schema | Per feature flag | No half-valid doc |
| `UPSERT` existing | No half-v2 injection | Does not break v2 | Does not break v3 | Clear conflict |
| `DELETE` / TTL | No resurrection | No resurrection | No resurrection | Policy enforced |
| `MIGRATE` | v1 → v2 idempotent | No-op / skip | No downgrade | Quarantined |
| `CDC REPLAY` | Event adapter applied | Idempotent | Version-aware | Dead-letter / alert |

This is a test-plan template; tailor it to actual write paths and permissions in each project. In particular, full replacement is often disallowed altogether to reduce risk.

## 41. Testing Transaction Boundaries and Mid-Flight Failures

A workflow:
~~~text
Update product schema.
Update inventory projection.
Publish ProductChanged event.
~~~

If the three steps are not atomic:
- Product reaches v2 while projection stays v1.
- Event publishes even though DB rolled back.
- DB commits, then publisher crashes before sending.
- Consumer receives the event twice.

Test:
- Crashes after each step.
- Network timeouts / unknown commit outcomes.
- Retries with the same `operationId`.
- Atomic outbox where supported.
- Event deduplication.
- Reconciliation paths.
- Business APIs never reading lagging projections for hard invariants.

Document schema validation **does not make a multi-record or cross-system workflow atomic**.

## 42. Property-Based Testing for Version Adapters

Instead of only static fixtures, generate broad valid documents:
- Short and long Unicode names.
- Zero and max prices.
- Empty and full tag arrays.
- Varying nested metadata.
- All valid enums.
- V1 with and without optional fields.
- Combinations of `revision` and `schemaVersion`.

Verify properties:

\[
\operatorname{parseV2}(\operatorname{encodeV2}(x))=x
\]

within business model `x`, and:

\[
\operatorname{canonical}(\operatorname{migrateV1toV2}(d))
=\operatorname{canonical}(d)
\]

where `canonical` abstracts away intentional representation differences.

Never compare raw JSON bytes when the new schema renames or reorders fields; compare **semantics**.

## 43. Metamorphic Testing Without a Simple Oracle

Useful invariants:
- Adding an optional field never alters the business price.
- Reordering JSON object fields never changes the result.
- Running the same migration twice leaves business state identical after the first run.
- Sorting `tags` when the domain treats them as a set produces equivalent normalized results.
- Converting v1 `active=true` to v2 `lifecycle=ACTIVE` preserves eligibility.
- Changing the timezone offset of the same `Instant` preserves the business timestamp.
- Changing writer versions per policy never decrements `revision`.

These checks catch subtler defects than asserting "no exception thrown."

## 44. Safe Fuzzing of Malformed Inputs

Generate mutated variants:
- Remove a required field.
- Replace a string field with an object or array.
- Set an enum to an unknown string.
- Nest objects 100 levels deep if depth limits exist.
- Oversized arrays.
- Malformed or differently normalized Unicode strings.
- Numeric overflows.
- Typo-like near-duplicate field names.
- Duplicate logical IDs.
- String `schemaVersion` instead of numeric.

Verify:
- Parsers never crash uncontrollably.
- Databases block invalid writes per contract.
- APIs never return false success.
- No memory/CPU denial of service.
- Logs never leak raw sensitive fixtures.

Run fuzzing strictly in isolated, resource-bounded environments; never fire adversarial payloads at production.

## 45. Engine-Specific Practice: MongoDB

Reliable integration tests run against the matching real database version (via containers or approved test clusters), not solely mocked collections.

Tests to include:
1. Create collection with validator.
2. Insert valid v1/v2 records per rollout phase.
3. Insert invalid types, enums, and missing fields.
4. Exercise update, replace, and upsert across both branches.
5. Toggle `validationAction`/`validationLevel` in test environments and check persisted outcomes.
6. Test unique indexes alongside validators.
7. Test `bypassDocumentValidation` privileges.
8. Test concurrent revision conflicts.
9. Test migration + Change Streams / CDC if used.
10. Verify index and schema metadata after backup/restore.

Mock Java repositories rarely reproduce `$jsonSchema`, BSON types, atomic updates, or index uniqueness accurately.

## 46. Cassandra: Schema Evolution and Schema Agreement

Cassandra uses explicit table schemas; altering column types, partition/clustering keys, or table layouts differs fundamentally from adding a JSON field in a document store.

Test:
- `ALTER TABLE` behavior supported by your version.
- Schema agreement across nodes before deploying new queries.
- Old and new client drivers/serializers.
- Newly added columns absent in older rows (null/missing semantics per API).
- UDT and type changes where applicable.
- Replication strategies, TTLs, tombstones, and consistency.
- Backfilling new tables or denormalized views.
- Multi-partition data when workflows span partitions.
- Never trying to alter a live partition key in place via `ALTER`.

For new query patterns, it is often safer to **create a new table, backfill, and phase over reads/writes** rather than mutating old tables in place.

## 47. DynamoDB: Key/Index Schemas and App-Side Validation

DynamoDB enforces key schemas, index keys, and item attribute types, yet does not force every item to carry identical business attributes.

For example, v1 holds:
~~~json
{"pk":"PRODUCT#101","priceVnd":125000}
~~~

while v2 holds:
~~~json
{
  "pk":"PRODUCT#101",
  "schemaVersion":2,
  "price":{"amountVnd":125000,"currency":"VND"}
}
~~~

Test:
- Key types and constraints.
- App validators on missing/null attributes.
- `ConditionExpression` blocking stale revision overwrites.
- Transactional writes when invariants span items.
- GSI keys and eventual update propagation.
- Streams image formats for v1/v2.
- TTL attributes and expiration semantics.
- IAM permissions and tenant scoping.
- Backfill `Scan`/`Query` under concurrent writes.

The existence of a GSI does not mean legacy items carry the attributes needed to appear in it; test sparse-index behavior against your exact index definition.

## 48. Redis: Application- and Serialization-Owned Schemas

Redis holds strings, hashes, lists, or JSON via modules and app conventions. Identical key prefixes do not guarantee identical value formats.

Example:
~~~text
product:101 -> v1 JSON: {"title":"Wooden Desk","priceVnd":125000}
product:102 -> v2 JSON: {"schemaVersion":2,"name":"Wooden Desk",...}
~~~

Test:
- Codecs decoding both v1 and v2.
- Never overwriting v2 with legacy serialization.
- TTL not unintentionally reset during migrations.
- Lua scripts and transactions making safe assumptions about hash fields.
- Cache invalidation key namespaces.
- Races between stale cache fills and newer writes.
- Redis Cluster hash-slot placement for multi-key operations.
- ACLs blocking legacy producers from writing deprecated schemas.

When Redis is purely a cache, flushing/rebuilding **under a safe plan** is an option—provided the origin has capacity and stampede protection. When Redis holds authoritative state, enforce stricter correctness guards.

## 49. CouchDB: `validate_doc_update`, Revisions, and Conflicts

In setups using design-document validation (`validate_doc_update` per CouchDB version semantics), distinguish:
- Validation of new vs. updated documents.
- `oldDoc` and `newDoc` passed to the validator.
- User/security context.
- Revision conflicts.
- `_changes` feed and replicated revisions.
- Design document version rollouts.
- Deletion and purge behavior.
- Pre-existing records predating a new rule.

Never assume the validator sees one global serial update order across replicas if concurrent revisions are allowed. Test conflicting revisions and deterministic winner/merge policies per contract.

## 50. Managed Services and Schema Registries Do Not Replace Integration Tests

A schema registry or event contract checks Avro/JSON/Protobuf compatibility, yet:
- Database items/documents can still diverge from event envelopes.
- A schema-valid event can still produce an invalid DB state.
- Compatibility checkers verify syntax/schema rules, not semantic conversions.
- Readers may harbor dangerous defaults.
- Partial updates, TTLs, or sink transactions can corrupt state.

Combine **contract tests + DB integration tests + end-to-end migration tests**, never relying on just one.

## 51. Testing Backups, Restores, and Historical Data

Restoring to an older recovery point can reintroduce:
- Legacy v1 documents.
- Event records using event schema v1.
- Older index and validator definitions.
- Differing permission/role configurations.
- Incompatible background jobs.

Test after restore:
1. Can current readers decode old recovery snapshots?
2. Can migration scripts still be re-executed safely?
3. Can backfill resume cleanly?
4. Which validator applies to the restored state?
5. Can current writers emit valid updates?
6. Are CDC checkpoints aligned with the recovery point?
7. Are business invariants and tenant isolation preserved?

**Retiring v1 in live production does not automatically permit deleting v1 decoders from every recovery tool.**

## 52. Canaries and Shadow Reads During Rollouts

Before switching writers:
- Serve real user traffic from the proven stable reader.
- Shadow-read with the new adapter against the same document and revision.
- Compare normalized business outputs: name, price, lifecycle.
- Trigger zero writes or side effects from shadow code.
- Log mismatches by `schemaVersion` and `errorCode`, never sensitive raw documents.
- Track counts of old vs. new versions in scope.
- Enable v2 writers only after reader coverage and error budgets pass.

Account for concurrency in shadow reads: two reads at slightly different times can observe different revisions, causing **false mismatches**. Compare at the same source revision or use snapshots/controlled fixtures where needed.

## 53. Observability Metrics for Data Versions

| Metric | What It Answers |
|---|---|
| `documents_by_schema_version` | How many v1/v2/v3 documents remain? |
| `reads_by_version` | Which versions do readers actually encounter? |
| `decode_failures_by_version` | Any type mismatches after deployment? |
| `validation_rejections` | What is the database blocking? |
| `validation_warnings` | Are invalid writes slipping through? |
| `legacy_writer_attempts` | Are legacy producers still writing? |
| `schema_downgrade_attempts` | Is any writer regressing versions? |
| `backfill_processed/skipped/failed` | Migration progress |
| `backfill_revision_conflicts` | Concurrent update collisions? |
| `cdc_apply_failures` | Is incremental sync dropping updates? |
| `unknown_version_count` | Any out-of-contract schemas? |
| `shadow_read_mismatches` | Does the new adapter diverge? |
| `quarantine_oldest_age` | How long have broken records been stuck? |
| `constraint_violations` | Uniqueness / business invariants |
| `schema_config_drift` | Does live validator config match approved spec? |

Never attach raw `_id`, email, or tenant IDs to metric labels if cardinality or PII is uncontrolled.

## 54. When Is It Safe to Block v1 Writes?

Gates for entering the contract phase:
- All W1 app instances are replaced or write-fenced.
- Direct DB writers, imports, and cron jobs are upgraded.
- CDC consumers and replay queues no longer emit v1 downgrades.
- Remaining legacy documents are backfilled and reconciled.
- The v2-only validator is tested against real workloads and payloads.
- Measured read paths no longer depend on v1 in live production scope.
- Backup/DR tooling still retains decoders/migrations for old recovery points.
- Rollback/rollforward plans and owners are assigned.

Treat switching from "validator accepts v1+v2" to "v2-only" as a **risky production change**, not an untested config tweak.

## 55. Runbook: New Reader Returns Price `0`

1. Safely identify affected product versions and data sources.
2. Check whether code called `getLong("priceVnd")` on a v2 document.
3. Check whether the parser defaults missing prices to zero.
4. Inspect BSON types and currency/units.
5. Guard risky pricing paths with fail-safe behavior.
6. Fix the adapter to dispatch properly by `schemaVersion`.
7. Add fixtures for v1, v2, null, missing, and string prices.
8. Verify end-to-end responses and domain invariants.
9. Monitor decode failures and roll out via canary.
10. Never bulk-edit valid stored data merely because a reader had a bug.

## 56. Runbook: Validator Rejects Writes After Rollout

1. Inspect live validator version and config in the database.
2. Inspect writer release versions and emitted `schemaVersion`.
3. Check BSON types, required fields, enums, and nested objects.
4. Check `validationLevel` and `validationAction`.
5. Check upsert insert branch vs. update branch.
6. Check for stale legacy writers and direct batch jobs.
7. Analyze sampled, sanitized failure codes.
8. If caused by bad config, roll back or roll forward via change control.
9. Never enable cluster-wide validation bypass indefinitely to "put out the fire."
10. Add an integration test covering the failing write path.

## 57. Runbook: v1 → v2 Backfill Conflicts

1. Distinguish `matchedCount=0` caused by revision vs. schema mismatch.
2. Re-read the record with appropriate consistency.
3. If already v2/v3, never downgrade it.
4. If v1 advanced in revision, transform from the newer revision.
5. If legacy data is invalid, quarantine it with an assigned owner.
6. Apply bounded, idempotent retries.
7. Throttle batch sizes and QPS to protect production SLOs.
8. Respect `DELETE`, tombstones, and TTLs.
9. Reconcile state, counts, and version distributions.
10. Track per-range checkpoints and halt if conflict rates spike abnormally.

## 58. Runbook: v3 Data Reaches a v1 App

1. Identify which writer and feature flag emitted v3.
2. Check deployment ordering and read routing.
3. Inspect the old app's deserialization and replacement behavior.
4. Stop downgrading writers using fencing or ACLs if necessary.
5. Check whether affected records lost fields or regressed versions.
6. Reconcile against authoritative sources, audits, and change feeds.
7. Fix reader/writer compatibility before reopening traffic.
8. Never map new enums to dangerous fallback states.
9. Add deployment-matrix tests and canary checks.
10. Feed the incident back into the contract-phase gate checklist.

## 59. Common Misconceptions

| Misconception | Why It Is Wrong | Reality |
|---|---|---|
| NoSQL has no schema | Schemas exist in data and apps | Define explicit contracts |
| One validator is enough | Multiple writers and business rules exist | Multi-layer testing |
| Schema-valid implies reader-safe | Readers can inject bad defaults | Contract tests |
| `schemaVersion` equals `revision` | Different purposes | Separate schema vs. mutation |
| Missing and null are identical | Distinct semantics | Test separately |
| Numeric string and `Int64` are equal | Precision and codecs differ | Typed validation |
| Ignoring unknown fields means full compatibility | Full replace strips fields | Read/write matrix |
| New enums are harmless to old apps | Old switch/default logic can misbehave | Test old readers |
| Adding an index validates schema | Indexes cover only narrow constraints | Validator + indexes |
| Validators block cross-tenant access | Validators lack full auth context | Authorization tests |
| `moderate` validates every update | Special rules for invalid legacy docs | Test each mode |
| `warn` blocks invalid writes | Usually logs warnings only | Verify persisted state |
| All imports pass through validators | Bypass privileges or tools exist | Security & integration tests |
| Patching one field is always safe | Resulting state may break invariants | Full-document invariants |
| Upsert insert = update | `$setOnInsert` skips existing docs | Test both branches |
| CAS prevents schema errors | CAS handles concurrency only | Combine with validation |
| Tolerant reader = tolerant writer | Writers can downgrade records | Field preservation / guards |
| Deploy v2 writers before readers | Old readers fail on v2 | Expand readers first |
| One happy-path fixture suffices | Misses null, invalid, unknown versions | Negative fixtures |
| Migration only checks record counts | Prices, enums, TTLs may break | Semantic reconciliation |
| Finishing backfill means zero v1 left | Old writers still emit v1 | Writer inventory & fencing |
| CDC replays arrive once | At-least-once and retries occur | Idempotency |
| Event `schemaVersion` is commit order | Unrelated to order | Source revision / log position |
| `DELETE` needs no testing | Records can resurrect | Tombstones & versions |
| Redis with JSON means DB schema | Usually app-managed | Codec & TTL tests |
| Cassandra behaves like a document DB | Wide-column schemas & partition keys | Engine-specific tests |
| DynamoDB validates every attribute | Business attributes are app-defined | Application validators |
| Mock DB replaces integration tests | Fails to model BSON/indexes/atomicity | Real-engine tests |
| Restoring latest backup is enough | Older backups hold legacy schemas | DR contracts |
| New reader not throwing means success | May silently default price to `0` | Assert business values |
| Client-supplied `schemaVersion` is trustworthy | Clients can spoof strange versions | Server-controlled writers |

## 60. Practice Exercises

### Exercise 1 — Three Schema Layers

List the database validator, application/domain validator, and serialization contract for a NoSQL `Product`. Give an example bug that each layer alone fails to block.

### Exercise 2 — Three Coexisting Versions

Given `Product` v1 (`title`/`priceVnd`), v2 (`name`/`price`), and v3 (adding `tags`), design a reader/writer compatibility matrix and safety criteria for every cell.

### Exercise 3 — `schemaVersion` vs. `revision`

A document is at `schemaVersion=2, revision=19`; a price update advances `revision` to `20`. Explain why `schemaVersion` stays `2` and which field guards CAS.

### Exercise 4 — Unversioned Legacy Records

Some old documents lack `schemaVersion`, while some corrupted newer documents have `schemaVersion=null`. Design a parser that does not conflate the two.

### Exercise 5 — MongoDB v2 Validator

Write a `$jsonSchema` requiring `name`, `price.amountVnd`, `price.currency`, and `lifecycle`, while blocking negative prices, invalid currencies, and wrong types.

### Exercise 6 — Mixed-Schema Validator

Write `$or` logic accepting unversioned legacy v1 and explicit v2 while rejecting hybrid documents missing required fields.

### Exercise 7 — `strict` vs. `moderate`

Seed an intentionally invalid legacy document and test inserts/updates under both `validationLevel` modes in a test environment. Measure write outcomes and explain your policy choice.

### Exercise 8 — `warn` vs. `error`

A team enabled `validationAction=warn` believing invalid writes were blocked. Design integration tests proving the persisted outcome.

### Exercise 9 — Bypass Privileges

A migration principal holds `bypassDocumentValidation`. Design privilege boundaries, auditing, post-migration validation, and revocation steps.

### Exercise 10 — Missing / Null / Type

For `name`, list test cases for missing, `null`, empty string, integer, and valid Unicode. Specify expected outcomes in both DB and Java reader.

### Exercise 11 — Numeric Precision

An import job wrote large prices as `Double`, while another writer wrote `Int64`. Design tests exposing precision loss and canonical type enforcement.

### Exercise 12 — New Enum Value

W3 adds `lifecycle=DISCONTINUED`, while R2 understands only `ACTIVE`/`PAUSED`/`ARCHIVED`. Design a rollout that never surfaces a fake `ACTIVE` status.

### Exercise 13 — Unknown Fields and Replace

An old reader ignores new `metadata` and performs a full replace. Demonstrate the field loss and propose PATCH/conditional updates.

### Exercise 14 — Nested Arrays

V3 adds `tags`. Create positive and negative fixtures: missing, `null`, `[]`, duplicates, wrong types, oversized tags, and normalization.

### Exercise 15 — Partial Update

A PATCH runs `$unset: {name: ""}`. What should the DB validator and business API do? Verify full document state after the update.

### Exercise 16 — Upsert on Existing v1

An upsert uses `$setOnInsert` for `schemaVersion=2` but matches an existing v1 document. Why does it create a hybrid, and how do you fix it?

### Exercise 17 — Lost Updates

Two Java instances read `revision=4` and update concurrently. Design conditional updates, conflict handling, and safe retries.

### Exercise 18 — Backfill CAS

The migrator reads v1 at `revision=4`, and the API updates to `revision=5` before the migrator writes. Write the filter/guard preventing data loss.

### Exercise 19 — Idempotent Migration

Run the v1 → v2 conversion twice. What should the valid result look like? State the conditions so the second run skips without bumping `revision` unnecessarily.

### Exercise 20 — Source Writer Inventory

A batch job keeps creating v1 records after the team thinks backfill finished. Design metrics and permissions to detect and block legacy writes.

### Exercise 21 — CDC Replay

Consumer v2 must handle v1 and v2 event schemas. Design event adapters and source-revision guards preventing state regressions.

### Exercise 22 — Tombstones and TTLs

Backfill reads a record, then the source issues `DELETE`; CDC delivers the delete to the target before the snapshot upsert lands. Design resurrection prevention.

### Exercise 23 — Uniqueness

Two products share `(tenantId, externalSku)` with different `_id`s. Why is JSON Schema insufficient? Choose a unique index and test concurrent inserts.

### Exercise 24 — Tenant Isolation

A schema-valid document carries another tenant's `tenantId`. Design API/security tests covering the migration period.

### Exercise 25 — Property-Based Testing

Write three properties covering v2 encode/decode, v1 → v2 transformation, and normalized business state. Generate boundary inputs.

### Exercise 26 — Fuzzing

Create 12 malformed input variants spanning missing fields, nulls, BSON types, nested arrays, numeric overflows, and unknown fields; state expected failure modes.

### Exercise 27 — MongoDB Integration Tests

A mocked repository passes all tests, yet production rejects v2 inserts. Design tests using a real DB engine, validators, unique indexes, and BSON types.

### Exercise 28 — Cassandra Schema Agreement

A rolling upgrade adds a new column in Cassandra while older clients still run. Design tests for schema agreement, nulls, driver compatibility, and backfill.

### Exercise 29 — DynamoDB GSI

A new GSI indexes only items carrying a new attribute missing from legacy items. Design coverage verification and migration tests.

### Exercise 30 — Redis Serialization

Redis stores v1 and v2 JSON under the same key prefix. Design codec tests, TTL preservation, and protections against old writers overwriting v2.

### Exercise 31 — CouchDB Revisions

A new validator is deployed while legacy documents and conflict revisions exist. Design update, replication, and conflict tests tailored to the deployment.

### Exercise 32 — Backup / Restore

A recovery snapshot contains schema v1 while the current app reads only v3. Design a restore drill and migration/decoder compatibility plan.

### Exercise 33 — Observability

Design a dashboard tracking `schemaVersion`, read/decode failures, validator rejections/warnings, stale writer attempts, backfill conflicts, and unknown versions while bounding metric label cardinality.

### Exercise 34 — Rolling Deployment

Build a timeline: expand readers → enable mixed validator → enable v2 writers → backfill → verify → block v1 writers → tighten validator. Define GO/NO-GO gates for each phase.

### Exercise 35 — Comprehensive Test Design

A platform uses a Java API, MongoDB catalog, DynamoDB preferences, Redis cache, and Cassandra events, plus legacy batch jobs. Design:

1. Data/schema versions and compatibility policy.
2. Positive and negative fixtures per engine.
3. DB validators, domain validators, and serializer adapters.
4. CRUD, UPSERT, PATCH, REPLACE, and DELETE tests.
5. CAS, concurrency, and stale-writer protection.
6. Backfill, CDC, version guards, and tombstones.
7. Index uniqueness and tenant authorization.
8. Shadow reads, rollout gates, and metrics.
9. Backup/restore compatibility for legacy records.
10. Conditions for retiring v1 and rollback/rollforward plans.

### Exercise 36 — Critiquing an Unsafe Plan

A team proposes:

~~~text
NoSQL is schemaless, so no validator is needed.
Test only INSERT of one clean v2 document.
If the new reader sees missing price, return 0.
Switch writers to v2 before upgrading old readers.
Set validationAction=warn and assume invalid writes are blocked.
Backfill replaceOne needs no revision guard.
It's fine if the old batch job still creates v1.
Combine schemaVersion and revision into a single number.
Upsert uses setOnInsert, so existing v1 automatically becomes v2.
Once v1 count hits 0 once, delete all v1 decoders,
including from old backup restore tools.
~~~

Identify every flaw and rewrite the plan to cover **schema validation, mixed-version read/write compatibility, invalid inputs, concurrency, migration, recovery, and contract-phase gates**.

---

**Conclusion:** Schema-validation testing in NoSQL does not stop at verifying the database accepts a well-typed document. During upgrades, **multiple data versions and multiple application versions coexist**; you must therefore test **reader/writer compatibility matrices, unversioned legacy records, null/type/enum/nested cases, CRUD/UPSERT/PATCH/REPLACE, uniqueness, tenant isolation, CAS, and migration/backfill/CDC**. Schema version describes format, whereas revision protects concurrent writes; neither replaces the other. Roll out via **expand readers → allow controlled mixed schemas → switch writers → backfill and reconcile → block legacy writers → contract validator**, backed by negative fixtures, real DB integration tests, property-based tests, shadow reads, and observability. **Never treat "no exception thrown," "validator in warn mode," or "matching record counts" as proof of correctness.** A system is safe only when every committed version is interpreted accurately, every write path preserves invariants, and recovery from historical data remains proven.
