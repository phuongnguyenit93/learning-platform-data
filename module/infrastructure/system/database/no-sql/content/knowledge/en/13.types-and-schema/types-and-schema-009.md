# Record-Level Schema Versioning and Read Compatibility

## 1. Why Can a NoSQL Database Contain Multiple Schemas Simultaneously?

In many NoSQL engines, two documents in the same collection, two items in the same table, or two values under the same key prefix may **not share the exact same set of fields and data types**. This helps while evolving an application incrementally, yet raises a critical question:

> When reading a record written three years ago, how does current code know which fields exist, which fields were renamed, and how to interpret old values?

Suppose a user profile system initially stored:

```json
{
  "_id": "U42",
  "name": "An Nguyen",
  "city": "Hà Nội",
  "schemaVersion": 1
}
```

Later, the engineering team evolved the data model:

```json
{
  "_id": "U42",
  "displayName": "An Nguyen",
  "address": {
    "city": "Hà Nội"
  },
  "notificationPreferences": {
    "emailEnabled": false
  },
  "schemaVersion": 3
}
```

At the same time, the database may still hold millions of legacy records because no migration ran yet. An older consumer or service may still rely on `name`. A batch import from archived files could also reintroduce version-1 records.

If code reads only `displayName` and assumes every record is already on version 3, user `U42` will appear with no name, even though the underlying record was valid under the format in effect when it was created.

**Embedding a schema version in records** lets readers select the right decoding logic, validate inputs, upcast to the current model, and fail safely when encountering unsupported formats.

This lesson belongs to *NoSQL Databases — Data Types and Schemas*, focusing on **data design**, **read compatibility**, **safe transformations**, and **multi-version rollouts**. There is no single mandatory mechanism across every NoSQL database: schema management differs across MongoDB, DynamoDB, Cassandra, Redis, document stores, and Avro/Protobuf systems.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish data-format `schemaVersion` from optimistic-locking versions and application versions.
2. Build readers that decode multiple record generations and return **a single unified internal model**.
3. Explain *backward*, *forward*, and *full compatibility* for readers and writers.
4. Classify safe, conditional, and breaking schema changes.
5. Design upcasters, lazy read-time migration, background migration, and batch migration.
6. Protect data when multiple application versions read and write concurrently.
7. Handle missing/null/unknown fields, legacy data types, corrupted records, and future versions.
8. Prepare test matrices, telemetry, and safe rollout procedures.

## 2. “Schema-less” Does Not Mean No Schema Is Needed

Some NoSQL databases allow writing documents or values without enforcing a rigid storage schema. Nevertheless, the application still has a **data contract**:

- `userId` identifies a user and must follow a valid format.
- `createdAt` is an instant with a defined timezone and unit.
- `balanceMinor` is an integer in the currency's smallest unit.
- `status` accepts only allowed states.
- `address.city` has a specific meaning and data type.
- Renamed or removed fields must still be interpreted properly when reading legacy records.

Schemas can be enforced at the database, serializer, API gateway, JSON Schema validator, schema registry, or domain layer. Without an explicit contract, two services can interpret the same field differently.

### 2.1. Three Levels to Distinguish

| Level | Examples | Role |
|---|---|---|
| **Physical / DB schema** | Collection validator, CQL table columns, indexes, item format | Governs what storage accepts and how data is accessed |
| **Message / record schema** | `schemaVersion: 3`, JSON Schema, Avro writer schema | Governs field names, types, and payload semantics |
| **Application domain model** | `UserProfile` with `displayName`, `address` | The structure current business logic works with |

**Multiple record schemas** can map into **one domain model**. Conversely, a single record schema can be interpreted by multiple domain services into different projections.

### 2.2. Pipeline Overview

```mermaid
flowchart LR
    DB["NoSQL: v1/v2/v3 records"] --> Decode["Read version and validate"]
    Decode --> Transform["Upcast/normalize per version"]
    Transform --> Current["Current domain model"]
    Current --> Business["Business logic, APIs, reports"]
```

By placing a translation layer at the read boundary, business code avoids scattering `if version == 1` branches everywhere. However, that layer must be tested thoroughly, as a single misinterpretation affects many records.

## 3. Where to Place `schemaVersion` and Which Scope to Choose?

### 3.1. Placing the Version Directly in the Document / Item

Example:

```json
{
  "_id": "U42",
  "schemaVersion": 3,
  "displayName": "An Nguyen",
  "address": {
    "city": "Hà Nội"
  }
}
```

Advantages:

- Each record is self-describing regarding which format to decode.
- Records of different versions can coexist in the same collection.
- Batch exports/imports carry metadata telling readers how to interpret them.
- Readers can track version distributions and detect unmigrated records.

Drawbacks:

- Metadata consumes bytes on every record.
- Writers must set/bump the version accurately whenever structure changes.
- Records can end up mislabeled with `schemaVersion = 3` while carrying v2 contents.
- Migrations and consumers still have to handle missing, wrong, or unsupported versions.

### 3.2. Using an Envelope Instead of Mixing Metadata Into Payload

Some systems prefer an envelope structure:

```json
{
  "recordType": "UserProfile",
  "schemaVersion": 3,
  "recordId": "U42",
  "payload": {
    "displayName": "An Nguyen",
    "address": {
      "city": "Hà Nội"
    }
  }
}
```

The benefit is a shared metadata header, making it easy to attach `recordType`, `schemaId`, and origin metadata. However, an envelope adds nesting depth and alters query/index paths if the database must filter on fields inside `payload`.

Neither option is universally superior. If the application frequently queries `displayName` or `address.city` directly in the DB, check field paths, indexing, and query support in your engine.

### 3.3. Each Record Type Has Its Own Version Sequence

Do not share one global `schemaVersion = 7` across all tables/collections if record types evolve independently.

Example:

```text
UserProfile      v3
Order            v5
InventoryItem    v2
PaymentEvent     v4
```

Version 3 of `UserProfile` has nothing to do with version 3 of `Order`. If stored in a shared keyspace or event log, use the pair (`recordType`, `schemaVersion`) or a unique `schemaId` with a clear contract.

### 3.4. Schema Version Differs from Record Revision

A record may contain:

```json
{
  "_id": "U42",
  "schemaVersion": 3,
  "revision": 27,
  "displayName": "An Nguyen"
}
```

These two fields serve different purposes:

| Field | When does it change? | Purpose |
|---|---|---|
| `schemaVersion` | Format structure or semantics change | Select decoder/upcaster |
| `revision` / `rowVersion` / `etag` | Every accepted business mutation, per contract | Detect concurrent writes via CAS |
| `appVersion` | Software/deployment version | Operational metadata, not record format |
| `eventVersion` | Contract of an event type | Decode events in logs or message buses |
| `schemaId` | ID in a schema registry | Look up concrete schema definitions, not necessarily a local counter |

**Never use `schemaVersion` for optimistic locking.** Two requests can edit the same record under schema v3 while `schemaVersion` remains `3`. If updates only check `schemaVersion = 3`, both can overwrite each other.

### 3.5. Choose Clear Version Types and Rules

A straightforward convention:

- Positive integers `1, 2, 3, ...`.
- Each version is **an immutable documented format**.
- A released version must never silently change its meaning.
- New writers emit the new format with the matching version number.
- New readers declare which versions are supported and how to upcast to the current model.

Some systems use schema identifier strings or schema fingerprints instead of integers; what matters is **uniqueness, stability, and reliable schema lookup**.

## 4. Example of a Record Type Evolving Across Three Versions

We use `UserProfile` to illustrate.

### 4.1. Version 1: Flat Data

```json
{
  "_id": "U42",
  "schemaVersion": 1,
  "name": "An Nguyen",
  "city": "Hà Nội"
}
```

Definition:

- `name`: display name, required, string.
- `city`: city, required, string.
- `schemaVersion`: `1`.

### 4.2. Version 2: Renamed and Restructured

```json
{
  "_id": "U42",
  "schemaVersion": 2,
  "displayName": "An Nguyen",
  "address": {
    "city": "Hà Nội"
  }
}
```

Changes:

1. `name` renamed to `displayName`.
2. `city` moved to `address.city`.

This change is **not automatically compatible with v1 readers**. V1 code reading `name` hits a missing field. V2 code likewise needs an upcaster to read v1 records.

### 4.3. Version 3: Adding Notification Preferences

```json
{
  "_id": "U42",
  "schemaVersion": 3,
  "displayName": "An Nguyen",
  "address": {
    "city": "Hà Nội"
  },
  "notificationPreferences": {
    "emailEnabled": false
  }
}
```

Version 3 adds `notificationPreferences`. In this example, the **business rule** when upcasting pre-v3 records is not to opt users into email automatically: set `emailEnabled = false`. That is a product-specific choice, not a universal default for every new field.

If v3 adds a field for marketing consent or access permissions, defaults must comply with business and legal policies—never pick a convenient value just to make code run.

### 4.4. Evolution Table

| Aspect | v1 | v2 | v3 |
|---|---|---|---|
| Display name | `name` | `displayName` | `displayName` |
| City | `city` | `address.city` | `address.city` |
| Notification preferences | Absent | Absent | `notificationPreferences` |
| Current reader | Needs upcasting | Needs upcasting | Reads directly after validation |
| Current writer | No longer writes | No longer writes | Always writes v3 |

The reader's goal is to return a **Canonical UserProfile** containing `displayName`, `address.city`, and `notificationPreferences.emailEnabled` regardless of the stored record's original version.

## 5. Backward and Forward Compatibility: Always State the Direction

“Backward-compatible” is often used inconsistently across teams. To avoid confusion, this lesson defines directions in terms of **reader and writer**:

- **Backward compatibility:** a **new reader** can read data written by an **old writer**.
- **Forward compatibility:** an **old reader** can read data written by a **new writer**, at least within guaranteed behavior.
- **Full compatibility:** both directions hold within the defined scope.

Registries like Avro/Confluent define dedicated compatibility modes, including transitive and non-transitive variants. Always consult the official semantics of your specific tool.

### 5.1. Reader–Writer Matrix

Assuming each writer produces records in its own version:

| Reader \ Writer | Writer v1 | Writer v2 | Writer v3 |
|---|---|---|---|
| Reader v1 | Native support | Needs compatibility protection | Needs compatibility protection |
| Reader v2 | Needs v1 upcast | Native support | Must handle v3 / unknown fields |
| Reader v3 | Upcast v1→v2→v3 | Upcast v2→v3 | Native support |

Reader v3 usually aims to read **every version still within retention**. However, if writer v3 deploys while reader v1 still runs, either reader v1 must handle the new format or the system must prevent new writers from emitting breaking formats until older readers are upgraded.

### 5.2. Is “Adding an Optional Field” Always Safe?

Not necessarily. Suppose a new writer adds:

```json
{
  "schemaVersion": 3,
  "displayName": "An Nguyen",
  "preferredLocale": "vi-VN"
}
```

An old reader using only `displayName` may keep working if its deserializer **ignores unknown fields**. Yet if the old reader enforces strict validation rejecting unknown properties, it fails.

Even more dangerously: the old reader loads the document, updates `displayName`, and **overwrites the entire document** using the old schema. It can wipe out `preferredLocale` written by the new writer even though reading succeeded.

Therefore, compatibility must cover both the **read path** and the **read-modify-write path**.

### 5.3. Renaming Fields Has High Breakage Risk

When renaming `name` to `displayName`, old readers fail to recognize the new name. A two-phase rollout can be used:

1. Writers temporarily write both `name` and `displayName` if both share exact semantics and data policy permits it.
2. New readers understand both, prioritizing one canonical source by rule.
3. Upgrade all readers and run migrations.
4. Stop writing `name` once confident no consumers depend on it.
5. Delete the legacy field later.

**Dual fields are not free:** updating only one field makes the two drift apart. Define the canonical field and synchronization rules for the transition window.

## 6. Classifying Schema Changes and Risks

| Change | Example | Risk level | Approach |
|---|---|---|---|
| Add field with safe default | `preferredLocale` | Usually low if readers ignore unknown fields | Meaningful default; test old readers |
| Add required field | `countryCode` | High for legacy data | Backfill or evidence-backed derivation rule |
| Rename field | `name` → `displayName` | High | Upcaster, temporary dual fields |
| Move field | `city` → `address.city` | High | Structural transformation |
| Remove field | Drop `legacyCode` | High if consumers still read it | Deprecation and consumer inventory |
| Change type | `age` string → integer | High | Validated parsing and error-data handling |
| Change unit | `amount` VND → minor units or cents | Very high without clear currency | Attach explicit unit/currency and version |
| Change enum meaning | `ACTIVE` gains new meaning | High even though type stays string | Introduce new value or version |
| Split one field | `fullName` → `givenName`/`familyName` | Potentially irreversible | Do not guess names; preserve original if needed |
| Merge fields | `line1` + `line2` → `addressText` | Can lose structure | Define order, escaping, migration |
| Change identifier | `username` → `userId` | Very high for references/indexes | Mapping-table migration and sync |
| Split collection | One document → multiple documents | High for transactions/consistency | Pick source of truth and workflow |
| Add new event type | `UserMerged` | Depends on consumers | Unknown-event handling |
| Change timestamp format | Local time → UTC | Very high without source timezone | Identify source timezone; fail if indeterminate |

**Same data type does not guarantee same semantics.** `price: 100` can be misread if an older version stored major Dong while a newer version stores minor units or another currency. Using integers or numbers does not convey financial units by itself.

### 6.1. Missing, Null, and Empty Values Differ

In JSON/document models:

```json
{ "name": "An" }
```

differs from:

```json
{ "name": "An", "phone": null }
```

and differs from:

```json
{ "name": "An", "phone": "" }
```

Possible semantics:

- **Missing:** the old format never had this field.
- **Null:** the field is known, yet the user intentionally omitted or cleared it.
- **Empty string:** the user entered an empty string, which may or may not be valid.

Upcasters must decide per field. **Never blindly apply defaults to every `null`**, because `null` may represent an intentional business choice.

### 6.2. Never Change Units Silently

Consider two records:

```json
{ "schemaVersion": 1, "amount": 125000 }
```

```json
{ "schemaVersion": 2, "amountMinor": 125000, "currency": "VND" }
```

If version 1 stored VND Dong and version 2 defines `amountMinor` in each currency's minor unit, conversion cannot blindly multiply by 100 across all currencies. Domain-agreed currency, scale, and rounding rules are required.

For any indeterminate conversion, it is safer to **preserve the original record and flag it for review** rather than silently emitting a plausible-looking wrong number.

## 7. Versioned Readers: A Unified Decoding Gateway

A common pattern is an **upcaster chain**: transforming records step-by-step from v1 to v2 to v3. The business layer only sees v3.

```mermaid
flowchart TD
    A["Read raw record"] --> B{"schemaVersion?"}
    B -->|"v1"| C["Upcast v1 → v2"]
    C --> D["Upcast v2 → v3"]
    B -->|"v2"| D
    B -->|"v3"| E["Validate v3"]
    D --> E
    B -->|"Missing / invalid / >3"| X["Apply legacy/error/unknown policy"]
    E --> F["Map to domain model"]
    F --> G["Execute business logic"]
```

### 7.1. Detailed Steps

1. **Read raw** via an appropriate API without forcing direct deserialization into a v3-only model.
2. **Check record type** if the keyspace/collection holds multiple record types.
3. **Read version:** verify type and supported range; never silently alter unknown versions.
4. **Validate per original version** before or inside the upcaster, at least for fields required by conversion.
5. **Transform step-by-step** in order, e.g., v1→v2→v3.
6. **Validate v3** to prevent bad data from entering the domain.
7. **Construct an immutable domain object** or internal model protected against unintended mutation.
8. **Attach diagnostic metadata** if needed (such as source version and categorized migration warnings) without polluting business APIs.

### 7.2. Why Small Incremental Steps Instead of One Monolithic Converter?

One upcaster per version step:

```text
v1 --upcast1to2--> v2 --upcast2to3--> v3
```

gives each schema change its own contract and unit tests. When v4 arrives, add `v3to4` rather than rewriting all v1 logic. Note that long chains can add CPU cost if many old versions remain; in that case, run background migrations or add a verified shortcut step while preserving source conversion specs.

### 7.3. Upcasters Should Have No Side Effects

A good upcaster is nearly a pure function:

```text
upcast(rawRecord) -> normalizedRecord
```

It should never:

- Write back to the database without concurrency controls.
- Call payment APIs or emit events.
- Stamp current wall-clock time onto fields requiring source timestamps without explicit rules.
- Generate different random IDs on each read of the same record when that ID is meant to be durable.
- Silently drop unrecognized fields and overwrite the record.

That way, identical inputs always yield identical outputs, simplifying testing, debugging, and repeatable migrations.

## 8. Java/Jackson Example: Normalizing v1, v2, and v3 into v3

This sample illustrates **how to structure an upcaster**, independent of any specific NoSQL database. Assume Java 17 with Jackson Databind.

### 8.1. Input Payloads

Version 1:

```json
{
  "_id": "U42",
  "schemaVersion": 1,
  "name": "An Nguyen",
  "city": "Hà Nội"
}
```

Version 2:

```json
{
  "_id": "U42",
  "schemaVersion": 2,
  "displayName": "An Nguyen",
  "address": {
    "city": "Hà Nội"
  }
}
```

Version 3:

```json
{
  "_id": "U42",
  "schemaVersion": 3,
  "displayName": "An Nguyen",
  "address": {
    "city": "Hà Nội"
  },
  "notificationPreferences": {
    "emailEnabled": false
  }
}
```

### 8.2. Version-Checked Normalizer

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

public final class UserProfileSchemaReader {
    private static final int CURRENT_SCHEMA = 3;

    private final ObjectMapper mapper = new ObjectMapper();

    public ObjectNode normalize(String json) throws Exception {
        JsonNode root = mapper.readTree(json);

        if (!(root instanceof ObjectNode)) {
            throw new IllegalArgumentException(
                "UserProfile must be a JSON object"
            );
        }

        // Do not mutate the raw tree returned by the parser.
        ObjectNode record = ((ObjectNode) root).deepCopy();
        int version = readVersion(record);

        while (version < CURRENT_SCHEMA) {
            switch (version) {
                case 1:
                    record = fromV1ToV2(record);
                    version = 2;
                    break;
                case 2:
                    record = fromV2ToV3(record);
                    version = 3;
                    break;
                default:
                    throw new IllegalArgumentException(
                        "Unsupported old version: " + version
                    );
            }
        }

        validateV3(record);
        return record;
    }

    private int readVersion(ObjectNode record) {
        JsonNode version = record.get("schemaVersion");
        if (version == null || !version.isIntegralNumber()) {
            throw new IllegalArgumentException(
                "Missing or invalid schemaVersion type"
            );
        }

        if (!version.canConvertToInt()) {
            throw new IllegalArgumentException(
                "schemaVersion out of integer range"
            );
        }

        int number = version.intValue();
        if (number < 1 || number > CURRENT_SCHEMA) {
            throw new IllegalArgumentException(
                "Unsupported schemaVersion: " + number
            );
        }

        return number;
    }

    private String requiredText(ObjectNode obj, String field) {
        JsonNode value = obj.get(field);
        if (value == null || !value.isTextual()) {
            throw new IllegalArgumentException(
                "Invalid required field: " + field
            );
        }
        return value.textValue();
    }

    private ObjectNode fromV1ToV2(ObjectNode old) {
        String name = requiredText(old, "name");
        String city = requiredText(old, "city");

        ObjectNode next = old.deepCopy();
        next.put("displayName", name);

        ObjectNode address = mapper.createObjectNode();
        address.put("city", city);
        next.set("address", address);

        next.remove("name");
        next.remove("city");
        next.put("schemaVersion", 2);
        return next;
    }

    private ObjectNode fromV2ToV3(ObjectNode old) {
        String name = requiredText(old, "displayName");
        JsonNode address = old.get("address");

        if (address == null || !address.isObject()
                || !address.hasNonNull("city")
                || !address.get("city").isTextual()) {
            throw new IllegalArgumentException(
                "Invalid address.city"
            );
        }

        ObjectNode next = old.deepCopy();
        ObjectNode preferences = mapper.createObjectNode();

        // Example business rule: legacy records do not enable email automatically.
        preferences.put("emailEnabled", false);

        next.set("notificationPreferences", preferences);
        next.put("schemaVersion", 3);
        return next;
    }

    private void validateV3(ObjectNode record) {
        requiredText(record, "_id");
        requiredText(record, "displayName");

        JsonNode address = record.get("address");
        if (address == null || !address.isObject()
                || !address.get("city").isTextual()) {
            throw new IllegalArgumentException("Invalid address.city");
        }

        JsonNode pref = record.get("notificationPreferences");
        if (pref == null || !pref.isObject()
                || !pref.has("emailEnabled")
                || !pref.get("emailEnabled").isBoolean()) {
            throw new IllegalArgumentException(
                "Invalid notificationPreferences.emailEnabled"
            );
        }

        if (record.path("schemaVersion").asInt() != CURRENT_SCHEMA) {
            throw new IllegalArgumentException("Invalid target version");
        }
    }
}
```

Key takeaways from the code:

- `readVersion` strictly validates version type/value; it does not assume string `"3"` equals integer `3`.
- `deepCopy` keeps the upcaster from mutating the raw parsed document directly.
- v1→v2 only renames and restructures two well-defined fields.
- v2→v3 adds `emailEnabled = false` per stated policy.
- `validateV3` guarantees the returned object meets minimum domain invariants.

This sample **omits** full schema validation, authorization, input size caps, domain error classification, logging, metrics, performance tuning, and exhaustive unknown-field handling. Empty-string semantics, Unicode normalization, and ID formats also require separate contracts.

### 8.3. Preserving Unknown Fields on Read Does Not Authorize Writing Them Back

In the example, `deepCopy` retains fields not explicitly removed. This avoids data loss when **normalizing for reads**, yet does not imply every unknown field is valid or safe to write back.

Separate two layers:

1. **Read normalization:** convert domain-needed fields while optionally holding unknown metadata in raw form.
2. **Write serialization:** write only per the current writer schema, with an explicit unknown-field preservation policy if round-tripping is required.

If an older reader loads a document with new fields and overwrites the whole document using an older domain object, new fields get wiped. Use field-level patches, version/CAS, or restrict writes to new writers during transitions.

## 9. When `schemaVersion` Is Missing, Invalid, or Newer Than the Reader Supports

### 9.1. Records Missing a Version

Such records may be **legacy** data created before metadata was introduced. Never assume every record missing `schemaVersion` is v1, because it could be:

- An actual legacy v1 record.
- A record corrupted by a buggy serializer/write path.
- Another record type stored in the wrong collection.
- Truncated payload or incomplete import.
- A new record missing metadata due to a deployment bug.

To support legacy records, define a **bounded identification rule**, e.g.:

> In `user_profiles`, only for records created before the migration cutoff that contain `name` and `city` of the required types, a missing version may be treated as legacy v1.

Attach tests, metrics, and a retirement date to this rule. After migration finishes, switch to rejecting versionless records.

### 9.2. Future Versions

Reader v3 encounters:

```json
{
  "_id": "U42",
  "schemaVersion": 4,
  "displayName": "An Nguyen",
  "profileFlags": {
    "verified": true
  }
}
```

Never treat v4 as v3 merely because familiar fields appear. Version 4 might have changed the meaning of a field in ways reader v3 does not understand.

Options:

| Policy | When appropriate | Risk |
|---|---|---|
| **Reject / raise unsupported version** | High-value business data or potentially breaking changes | Requests fail; reader upgrade needed |
| **Bounded read-only projection** | Stable contract published for core fields across versions | May miss newer semantics |
| **Raw pass-through** | Gateways or archival services not needing domain decoding | Must not mutate payload |
| **Quarantine and alert** | Invalid data or unexpected versions | Needs operational triage |
| **Rollback writer** | New deployment accidentally emitted an unsupported format | Already-written v4 records remain; code rollback does not revert them to v3 |

**Never downgrade an unknown future version merely by editing the `schemaVersion` number.** That changes the label without changing the payload, creating silent bugs.

### 9.3. Corrupted Data Must Not Be “Guessed” Into Valid Data

For example, v1 has `city` as an object instead of a string, or v2 lacks `displayName`. The upcaster should classify the error, recording ID/type/version and cause, rather than substituting `"unknown"` unless business rules permit it.

Options include:

- Returning a clear error code to the API.
- Routing the record to a remediation queue.
- Temporarily displaying non-sensitive fields with a warning.
- Running a reviewed migration tool to repair records.
- Preserving raw values for audit without destroying evidence.

Never log raw payloads containing personal data or secrets just for debugging. Metrics should count by error category without putting user IDs into high-cardinality labels.

## 10. Three Primary Migration Strategies

### 10.1. Lazy Migration on Read — Without Immediate Writeback

Readers always upcast old records in memory; writers write v3 whenever a record is updated.

```text
Read v1 -> Upcast in memory -> Business uses v3
                                         |
                                         +-- No update -> v1 remains in DB
                                         |
                                         +-- Valid update -> Write v3 via CAS
```

Advantages:

- Avoids an immediate full-database migration.
- Lets you deploy new readers first, then upgrade writers gradually.
- Frequently accessed records naturally migrate upon valid mutations.
- Reduces blast radius compared to a mass overwrite job.

Limitations:

- Rarely read records stay v1 for a long time.
- Readers must carry legacy upcasting logic indefinitely.
- Database queries and indexes must still handle both v1 and v3 during transition.
- Adding writeback on read paths impacts latency and creates races without CAS.

**“Lazy migration” does not mandate write side effects.** Pure read-time upcasting and “migrate-on-read with writeback” are two distinct variants.

### 10.2. Migrate-on-Read with Writeback

Upon reading v1 and upcasting to v3, the application attempts to write the v3 record back to the database, shortening the lifespan of older versions.

However, if a reader reads v1 at T1, another writer updates the record at T2, and the reader writes back at T3, writeback can **overwrite newer changes**.

Use a concurrency guard such as `revision`, ETag, or version token. `schemaVersion` alone is insufficient if multiple updates occur within the same schema version.

Pseudocode:

```text
raw = GET(recordId)   // raw: schemaVersion=1, revision=19
normalized = upcastToV3(raw)

CAS_REPLACE(
    key = recordId,
    expectedRevision = 19,
    expectedSchemaVersion = 1,
    newDocument = normalized with revision=20
)

if conflict:
    // Record changed concurrently: discard writeback, reload if needed.
    // Never overwrite with stale snapshot.
```

Depending on the DB, field-level updates may be preferable to avoid dropping unknown fields. Clarify source of truth, concurrent conflict handling, and when new writers may emit v3.

### 10.3. Batch / Eager Migration

A background job scans old records:

```text
for page in records where schemaVersion < 3:
    for record in page:
        normalized = upcastToV3(record)
        conditionalWrite(record.id, expectedRevision, normalized)
    checkpoint(page)
```

Appropriate when:

- You want to retire old formats within a bounded timeframe.
- You need indexes/queries available only on the new schema.
- Data must be normalized before launching a feature.
- The dataset fits batch migration within operational budgets.

Risks:

- Large scans compete for I/O and CPU against production traffic.
- Records mutate concurrently during migration.
- Workers can double-process, time out, or lose checkpoints.
- Unconvertible invalid records must be quarantined separately.
- Running a one-off batch without stopping old writers lets old writers **re-insert v1 records** afterward.
- Backups/snapshots/restores can reintroduce legacy records.

Include progress metrics, checkpoints, idempotency, conflict handling, backoff, rate limits, and a rollback plan.

### 10.4. Dual Read, Dual Write, and Cutover

During transition, you can use:

- **Dual read:** readers support both `name` and `displayName`.
- **Dual write:** writers temporarily write both fields or both representations.
- **Cutover:** once all consumers understand the new format, stop legacy writes, migrate leftovers, and remove legacy code.

Avoid letting dual writes create divergent state. When both `name` and `displayName` exist and disagree, define explicit precedence, erroring, or reconciliation—never pick arbitrarily based on parser traversal order.

## 11. MongoDB Example: Finding and Migrating Records by Version

Commands in this section use **MongoDB shell syntax** to illustrate query patterns, not universal syntax across all document stores.

### 11.1. Counting Current Versions

```javascript
db.user_profiles.aggregate([
  {
    $group: {
      _id: "$schemaVersion",
      total: { $sum: 1 }
    }
  },
  { $sort: { _id: 1 } }
]);
```

A group `_id: null` can include both missing fields and explicit `null` values depending on data; add existence and type checks if you must distinguish them.

For huge datasets, full-collection aggregation is expensive. Use write-pipeline metrics or controlled sampling while documenting measurement coverage.

### 11.2. Reading Records Requiring Migration

```javascript
db.user_profiles.find(
  { schemaVersion: { $in: [1, 2] } },
  { _id: 1, schemaVersion: 1, revision: 1 }
).limit(100);
```

This finds a candidate batch. `limit(100)` alone is not reliable pagination for long-running jobs; use sorted keyset pagination or cursors per MongoDB contracts, backed by appropriate indexes to avoid costly full scans.

### 11.3. CAS When Writing Version 3

Suppose the source record has `schemaVersion = 2` and `revision = 19`, and the upcaster produces `normalizedV3` with `revision = 20`:

```javascript
const result = db.user_profiles.replaceOne(
  {
    _id: "U42",
    schemaVersion: 2,
    revision: 19
  },
  {
    _id: "U42",
    schemaVersion: 3,
    revision: 20,
    displayName: "An Nguyen",
    address: { city: "Hà Nội" },
    notificationPreferences: {
      emailEnabled: false
    }
  }
);

if (result.matchedCount === 0) {
  // Record changed or no longer exists.
  // Reload and re-evaluate; never overwrite newer changes.
}
```

This example assumes **source records already carry a `revision` field**. If legacy records lack `revision`, bootstrap versioning carefully with predicates distinguishing missing/null and guarding concurrent writers. Never initialize `revision = 0` blindly and assume races are prevented.

`replaceOne` also risks dropping fields omitted from the replacement document. To preserve extension fields, base migrations on raw records, field policies, and validation—or use targeted updates when appropriate.

### 11.4. Schema Validation Differs from Reader Migration

A MongoDB collection can enforce validation rules on new writes. However, validators **do not automatically repair** existing legacy records. Configure transitional validation policies permitting multiple versions, or migrate records before tightening validators.

Before switching writers exclusively to v3, verify:

- Do all writers stamp `schemaVersion = 3` accurately?
- Do bulk imports or backfills still emit v1/v2?
- Does the validator block bad writes while still permitting legacy reads?
- Are old records migrated or covered by a remediation plan?
- Have indexes and queries shifted to the new field paths?

## 12. Writing Data While Multiple Versions Coexist

### 12.1. New Readers Are Not Enough If Old Writers Keep Running

Deployment scenario:

1. Service A v3 understands `displayName`.
2. Service B v1 still writes `name`.
3. A migration job upgrades many records to v3.
4. Service B overwrites records back into v1 format.

To converge purely on v3, control **every producer/writer**: APIs, workers, event consumers, batch imports, and admin tools.

An operational rollout plan:

- Deploy new readers across all services first.
- Add v3 write support, keeping it disabled if incompatible v1 readers remain.
- Upgrade or disable legacy writers.
- Run migrations and watch v1/v2 counts drop.
- Enable validators/guards blocking legacy schema writes.
- Remove old upcasters only after no remaining data or consumers require them.

### 12.2. Read-Time Upcasting Does Not Fix Database Queries

Suppose reader v3 maps v1's `city` to `address.city`. Yet this query:

```javascript
db.user_profiles.find({
  "address.city": "Hà Nội"
});
```

will not find v1 records that only store `city: "Hà Nội"`. Upcasters run **after the database selects records**; they do not rewrite old queries into new ones.

Transitional options:

- Query both field paths temporarily, backed by suitable indexes.
- Backfill the new field before switching queries to it.
- Maintain a dedicated projection/read model for querying.
- Avoid relying on unnormalized fields for critical filters until migration finishes.

Record-decoding compatibility and **query/index compatibility** are two distinct problems.

### 12.3. Expand–Migrate–Contract

A common sequence:

```mermaid
flowchart TD
    A["Expand: readers accept v1/v2/v3"] --> B["Deploy all readers"]
    B --> C["Enable v3 writers, block legacy writers"]
    C --> D["Migrate old records in CAS batches"]
    D --> E["Verify records & queries/indexes"]
    E --> F["Contract: remove legacy fields/code"]
```

In multi-service environments, inventory **which services read and write** before contracting. Never delete legacy fields just because the main API upgraded while a cron job or low-frequency consumer still relies on them.

### 12.4. Rollback After New Writers Have Emitted Data

Rolling back application v3 to v2 can leave v2 unable to decode v3 records already written. Before releasing new writers, plan:

- Do old readers have sufficient forward compatibility?
- If not, can you roll back while retaining a compatibility reader layer?
- Can v3 writes be paused safely while diagnosing issues?
- Is there a lossless downcast script?
- If downcasting loses data, is there a scoped backup/restore procedure?

**Rolling back code does not roll back stored data schemas.** Already-written records persist with their own lifecycle after deployment.

## 13. How Schemas in JSON Differ from Avro and Protobuf

Putting `schemaVersion` directly in JSON is a self-managed format pattern. Many event/message platforms instead use schema registries or binary schema formats.

### 13.1. JSON Documents

JSON does not enforce fields, types, or versions on its own. An application might store:

```json
{
  "recordType": "Order",
  "schemaVersion": 2,
  "orderId": "O100",
  "totalMinor": 150000
}
```

Readers must know what `Order v2` means, check presence/types, and transform versions per internal contracts. JSON Schema validates shape, yet **schema validation does not automatically generate semantic migrations**.

### 13.2. Avro

Avro pairs writer schemas with reader schemas during decoding; schema resolution supports certain evolution rules such as newly added fields with Avro defaults. In registry-backed systems, messages often carry a **schema ID** to look up the writer schema.

Key points:

- Readers must identify the exact writer schema rather than guessing from raw bytes.
- Changes are valid only when they satisfy both compatibility rules and business semantics.
- Schema defaults are part of the contract—not license to fabricate missing authoritative data.
- Registry compatibility modes can check against the prior version or all historical versions (transitive), depending on configuration.

A schema ID in an envelope and `schemaVersion` in a JSON document share the goal of guiding decoding, yet differ in execution mechanics.

### 13.3. Protocol Buffers

Protobuf identifies fields by **field number** and wire type, not text names alone. Renaming a field preserves wire format if the field number and semantics stay unchanged, whereas changing field numbers or reusing deleted numbers is dangerous.

Key rules:

- Never reuse deleted field numbers; declare `reserved` as appropriate.
- Exercise care when changing types, `oneof` structures, and field meanings.
- Unknown fields may be handled differently across runtimes and JSON transcoding; test your libraries.
- Never equate “binary parser decoded it” with “application understands the new semantics.”

Protobuf does not eliminate business versioning. Semantic changes still require explicit versions or new message types even when wire-compatible.

### 13.4. Event Logs Need Retention Policies Too

With Kafka/event streams, a new consumer may replay old events from years ago. When event contracts evolve, schema registries and upcasters must continue decoding everything still inside log/backup retention.

Some changes fit creating a **new event type** better than bumping a version silently, especially when event meaning changes fundamentally. Define event identity, ordering, idempotency, and version-based handler routing.

## 14. Read Compatibility Is More Than Successful Deserialization

A reader can parse JSON cleanly and still execute the wrong business logic.

### 14.1. Compatibility Layers to Evaluate

| Layer | Question |
|---|---|
| **Syntactic compatibility** | Can JSON/binary be parsed? |
| **Structural compatibility** | Are required fields in the expected types and paths? |
| **Semantic compatibility** | Do values keep the same units, ranges, and meaning? |
| **Behavioral compatibility** | Does business logic handle new states properly? |
| **Read/write compatibility** | Does an old reader editing and saving preserve new fields? |
| **Query compatibility** | Do indexes, filters, sorts, and aggregations match records across all versions? |
| **Operational compatibility** | Are migrations, backups, replays, rollbacks, and mixed deployments safe? |

Tests that only assert “deserialization does not throw” cover only the very first layer.

### 14.2. Expanding Enums

Version 1 has:

```text
status = ACTIVE | INACTIVE
```

Version 2 adds:

```text
status = SUSPENDED
```

An old reader can parse `"SUSPENDED"` as a string, yet if code runs:

```text
if status == ACTIVE:
    grantAccess()
else:
    deleteAccount()
```

suspended users may have their accounts deleted. That is a **behavioral compatibility bug**, not a parser error.

Enum designs need explicit policies for unknown values: fail closed for permissions, quarantine unknown states, or map to `UNKNOWN` while retaining the raw value for auditing. Never force an unrecognized state into an arbitrary business state.

### 14.3. Timestamps and Timezones

Suppose v1 stored `"2026-11-14 08:00"` without a timezone, while v2 stores `"2026-11-14T08:00:00Z"`. If v1 records originated across multiple timezones, you cannot convert them accurately merely by appending `Z`.

Upcasters need source timezone metadata or must quarantine indeterminate records. For critical records like financial transactions, guessing timezones corrupts event ordering and business cutoffs.

### 14.4. Numbers and Precision

Converting `amount` from decimal strings to floating-point risks precision loss. Converting 64-bit `long` to JavaScript `Number` rounds large integers. Choose appropriate numeric types, specify units and rounding, and test boundary values.

## 15. Schema Versions Inside Nested Structures

A large document may contain sub-objects evolving independently:

```json
{
  "recordType": "Order",
  "schemaVersion": 4,
  "orderId": "O100",
  "shippingAddress": {
    "city": "Hà Nội",
    "countryCode": "VN"
  },
  "payment": {
    "provider": "X",
    "paymentSchemaVersion": 2,
    "method": "CARD"
  }
}
```

Should `payment` also carry its own version?

**Possibly yes**, if `payment` is an independent sub-payload produced/decoded by multiple systems under its own contract. However, too many nested versions add complexity.

Guidelines:

- If parts always change and deploy together, one top-level document version usually suffices.
- If a sub-part comes from another service with its own lifecycle, it may warrant its own `recordType`/`schemaId`.
- Never attach versions to individual fields just to avoid designing compatibility.
- When documents embed payloads serialized under different formats, clarify boundaries before normalizing.

A top-level `schemaVersion = 4` does not necessarily describe embedded binary blobs or events carrying independent contracts.

## 16. When Migrations Span Multiple Locations

Suppose user profiles previously stored `city` in the main record and must move to an `addresses` collection supporting multiple addresses. A single-record upcaster is insufficient because the new schema creates separate items and updates references.

### 16.1. Choosing the Source of Truth During Transition

A plan:

1. Declare whether `user_profiles` or `addresses` is the source of truth in each phase.
2. Add writers supporting the new format while maintaining compatibility contracts.
3. Backfill addresses into the new collection with stable IDs and idempotency.
4. Switch readers to the new source after verifying data and consistency.
5. Stop legacy writers from recreating the legacy field.
6. Delete the legacy field once unneeded and rollback plans are verified.

This is a **data-model and access-path migration**, not merely incrementing `schemaVersion`.

### 16.2. Indexes and Projections Must Evolve Together

If old data sits in `city` and new data sits in `address.city`, update indexes, queries, caches, and analytics projections accordingly.

Common bugs:

- App readers understand v1/v3, yet reporting queries filter only on `address.city`.
- Search indexes still index only `city`.
- Event consumers receive new versions yet write projections back in the old schema.
- List APIs return v3, yet export APIs read raw v1 documents bypassing normalization.
- Batch jobs run once and miss old records restored later from backups.

Audit compatibility **across every read and write path**, not just the busiest endpoint.

## 17. Resilience and Consistency During Migrations

### 17.1. Migration Jobs Must Be Idempotent

If a job converts v1→v3 successfully yet misses the ACK, rerunning must not corrupt data. Use:

- Preconditions on `schemaVersion = 1` or `2` combined with source `revision` or ETag.
- Migration operation IDs when a step has side effects outside one record.
- No resetting defaults or timestamps on retries.
- Deterministic upcasters.
- Checkpoints handling expired tokens/cursors cleanly.
- Quarantining unconvertible records instead of swallowing errors.

Checking version alone may be insufficient if concurrent writes happen within the same version; guard with `revision`/ETag or protocols ensuring no legacy writers race.

### 17.2. Read-Repair and Migrate-on-Read Impact Latency

If every read of v1 writes back v3, a **read-heavy** workload turns **read+write-heavy**. On hot keys, concurrent readers racing to migrate can cause write contention or exhaust write capacity.

Mitigations:

- Upcast in memory only; migrate separately in the background.
- Sample or rate-limit CAS writebacks.
- Offload writebacks to idempotent background queues.
- Treat CAS conflicts as normal no-ops without infinite retries.
- Never hide mutations inside deserialization logic called under read-only expectations.

### 17.3. Record Version Updated While Metadata/Replicas Lag

In distributed stores, a replica read may return an older version briefly depending on consistency contracts. Readers must keep supporting old formats until replication and migration guarantees permit retiring them.

If workflows require read-your-writes or immediate migration visibility, choose the appropriate read consistency. Never conclude “the whole DB is v3” merely because a scan job finished once.

### 17.4. Snapshots, Backups, and Restores

Once the application deletes v1 upcasters, restoring a backup containing v1 records can break application reads. Before removing v1 support, check:

- Retention of backups, snapshots, and event logs.
- Environments running copies of older datasets.
- Restore runbooks and migration scripts for restored data.
- Version compatibility of import/export tools.

Schema reader support may need to outlive legacy records inside the primary cluster.

## 18. Compatibility Testing with Data Matrices

### 18.1. Golden Fixtures per Version

Maintain test fixtures across versions and edge cases:

```text
fixtures/user-profile/
    v1-minimal.json
    v1-with-legacy-field.json
    v2-minimal.json
    v2-with-unknown-extension.json
    v3-minimal.json
    v3-null-optional.json
    invalid-version-type.json
    unknown-v4.json
    malformed-v2.json
```

Reader test logic:

```text
for each supported fixture:
    actual = normalize(fixture)
    assert schemaVersion(actual) == 3
    assert required domain properties preserve exact semantics
    assert raw fixture was not mutated

for each invalid/unsupported fixture:
    assert error is properly categorized
    assert no writeback or side effects occurred
```

Do not test only happy paths. A malformed legacy record can sit untouched in storage for years until an inactive user logs back in.

### 18.2. Reader–Writer Matrix

| Test | Expectation |
|---|---|
| Reader v3 reads v1 fixture | Normalizes cleanly to domain v3 |
| Reader v3 reads v2 fixture | Normalizes cleanly |
| Reader v3 reads v3 fixture | Validates and uses directly |
| Reader v2 reads record written by writer v3 | Follows forward compatibility contract, or rollout is blocked |
| Reader v3 reads `schemaVersion = 4` | Fails safe or returns bounded projection per policy |
| Record missing version | Accepted only if matching declared legacy rule |
| Record with string version | Rejected or handled strictly per contract |
| `null` instead of missing | Never silently coerced to a misleading default |
| Upcaster run twice on same input | Deterministic identical output |
| CAS writeback hits conflict | Never overwrites newer update |
| Legacy writer runs after migration | Blocked or detected/reconciled |
| Export/import and v1 backup restore | Supported by reader/migration tooling |
| Query on new field | Returns correct records during mixed-version phase |

### 18.3. Property-Based Testing and Production Audits

Where feasible, add:

- **Property-based tests:** generate valid old-schema records and assert normalization invariants.
- **Round-trip tests:** deserialize → update allowed field → serialize without dropping unrelated fields.
- **Differential tests:** compare API responses across semantically equivalent v1/v2/v3 records.
- **Anonymized production audits:** sample sanitized records to uncover unexpected legacy shapes.
- **Canaries:** route a small fraction of real reads through new readers, watching errors/latency before full rollout.
- **Migration dry-runs:** count convertible records, invalid records, and fields at risk of loss.

Remember that dry-runs validate only the sampled snapshot and conditions; they do not stop an un-upgraded writer from writing legacy records afterward.

## 19. Telemetry for Schema Evolution

Useful metrics:

| Metric | Helps answer |
|---|---|
| `records_by_schema_version` | How many v1/v2/v3 records remain in the DB? |
| `reader_upcast_count` | How many legacy conversions are readers performing? |
| `reader_unsupported_version_count` | Did a new writer deploy ahead of readers or is bad data present? |
| `schema_validation_error_count` | Which missing/mistyped cases occur? |
| `migration_attempted/succeeded/failed` | How is the migration job progressing? |
| `migration_cas_conflict_count` | Are concurrent writes or workers colliding? |
| `legacy_writer_detected_count` | Is some service still emitting old versions? |
| `migration_oldest_record_age` | How old are remaining legacy records? |
| `reader_p95/p99_latency` | What latency overhead does upcasting add? |
| `quarantine_record_count` | How many records need manual remediation? |

Never put individual user or document IDs into metric labels, which causes high cardinality and leaks data. Use access-controlled logs or diagnostic events for reference IDs when investigating.

### 19.1. “Migration Complete” Must Be Measurable

Require all of the following simultaneously:

1. Zero writers still emitting legacy records.
2. Every record in scope is at the target version or logged in a managed exception list.
3. Related queries, indexes, and projections work accurately on the new fields.
4. Key counts and business invariants are reconciled.
5. Restore/import paths for legacy backups have verified compatibility.
6. Zero consumers still depend on legacy fields before removing code/fields.

“The job finished” alone is never sufficient grounds to delete compatibility logic.

## 20. Common Mistakes

| Mistake | Why it is wrong | Prevention |
|---|---|---|
| Omitting versions because DB is “schema-less” | Readers cannot distinguish formats once data evolves | Define schema contracts and metadata |
| Using `schemaVersion` as an optimistic-lock counter | Concurrent updates in the same schema share the same version | Use dedicated `revision`/ETag |
| Assuming every versionless record is v1 | Masks bugs on newly written records | Accept legacy only under explicit preconditions |
| Bumping version without updating payload | Mislabeled records mislead readers | Keep writers and validators synchronized |
| Renaming fields and deploying writers first | Old readers break or misread | Expand readers first, deploy writers afterward |
| Assuming adding fields is always compatible | Strict parsers error or old writers drop new fields | Test both reads and write round-trips |
| Defaulting consent/permission flags to `true` | Can violate business or legal policies | Defaults must be explicitly approved and meaningful |
| Coercing all parse errors to empty strings | Silently hides corrupted data | Validate, categorize errors, quarantine |
| Upcasting and writing back with unconditional PUT | Overwrites newer concurrent writes | Use CAS/revision and proper conflict handling |
| Testing only readers, not DB queries | Queries on new fields miss unmigrated records | Align migration, indexes, and queries |
| Assuming migration completion makes rollback safe | Target-version records already live in storage | Design data-compatible rollbacks |
| Deleting upcasters as soon as v1 writes stop | Backups and event logs may still hold v1 | Account for retention and restore |
| Forgetting batch/consumer writers | Un-upgraded writers reintroduce legacy shapes | Inventory all producers and add guards |
| Side effects inside upcasters | Retries/repeated reads trigger unintended actions | Keep converters pure and deterministic |
| Downgrading unknown v4 by changing its version number | Corrupts future semantics | Fail safe or follow explicit compatibility contracts |

## 21. Practice Exercises

### Exercise 1 — Designing Versioning for Orders

A v1 record:

```json
{
  "orderId": "O-101",
  "schemaVersion": 1,
  "amount": 250000,
  "status": "PENDING"
}
```

V2 plans to add `currency` and rename `amount` to `amountMinor`.

**Tasks:**

1. What facts must be known before converting `amount` to `amountMinor`?
2. Why must you not automatically multiply or divide by 100 without a currency contract?
3. Which must deploy first: writers or readers?
4. While v1 records remain in the DB, how must a v2 total-revenue query handle them?

**Hint:** You must know the unit and currency of v1 `amount`, rounding/precision rules, and malformed records. New readers must support v1 before v2 writers emit incompatible shapes; DB queries cannot assume every record already contains `amountMinor`.

### Exercise 2 — Distinguishing `schemaVersion` from `revision`

Two clients read:

```json
{
  "_id": "U42",
  "schemaVersion": 3,
  "revision": 10,
  "displayName": "An"
}
```

Client A updates the name to “An Nguyễn”; Client B updates the address, and both plan to write the full document.

**Question:** Which field selects the parser and which blocks lost updates? What should Client B do when losing CAS?

**Hint:** The parser uses `schemaVersion = 3`; CAS uses `revision = 10`. After A writes revision 11, B must reload and reapply its address edit to the new revision rather than writing its stale snapshot.

### Exercise 3 — New Reader, Legacy Query

V1 uses `city`; v2 uses `address.city`. Readers already have a v1→v2 upcaster.

**Question:** Does a DB query filtering only `address.city = "Hà Nội"` retrieve v1 records? Propose how to transition the query.

**Hint:** Not automatically. Query both paths with appropriate indexes or backfill the new field before cutting over. Upcasters run only after the DB retrieves records.

### Exercise 4 — Future Version

A v3 service reads a `schemaVersion = 4` record where `status` has a new value `LOCKED`.

**Tasks:** Explain why v4 must not be treated as v3; propose two handling policies depending on business needs and their impact on availability.

**Hint:** Fail safely and require upgrading readers; or return a bounded projection of contract-stable fields without making authorization/financial decisions on unknown states. Never downgrade by editing the version number.

### Exercise 5 — Building a Compatibility Matrix

An organization runs v1 and v2 readers and prepares to introduce a v3 writer.

**Tasks:** Build a reader v1/v2/v3 × writer v1/v2/v3 matrix across all active services. Mark supported pairs, failures, and cases needing dual fields. Determine a rollout order that preserves safe rollback.

**Hint:** Start by inventorying all readers and writers. Enable v3 writers only once all readers handle v3 per contract, or legacy readers are retired. If rolling back app code after v3 records exist in the DB, keep a compatible reader layer.

### Exercise 6 — Concurrent Migration

A job reads a record with `schemaVersion=2`, `revision=19` and upcasts to v3. Concurrently, a service updates `displayName` and bumps `revision` to 20.

**Question:** Why is `replaceOne({_id, schemaVersion: 2}, normalizedV3)` insufficient? Write a better CAS filter and describe handling when `matchedCount` is 0.

**Hint:** The filter must guard `revision` or a DB-supported concurrency token. On conflict, reload; if already v3, skip or verify, and if still v2 with a newer revision, recompute the upcast from the latest state.

### Exercise 7 — Writing Golden Fixtures

For `UserProfile` v1/v2/v3 from Section 4, list at least eight essential fixtures/test cases.

**Hint:** Valid v1, valid v2, valid v3, accepted vs. rejected versionless legacy records, string-typed version, future v4, missing required fields, null vs. missing, unknown extension fields, Unicode, oversized inputs, and CAS writeback conflict.

## 22. Reusable Schema Evolution Workflow

A schema change cycle should follow:

1. **Define current format:** list fields, types, semantics, defaults, and invariants.
2. **Describe the change:** which fields are added/removed/renamed/rescaled; is any data lost?
3. **Assign a new version or schema ID:** keep format mappings immutable.
4. **Write upcasters/validators:** handle missing/invalid/unknown fields and legacy data.
5. **Add golden fixtures and a reader–writer matrix:** test both reads and read-modify-writes.
6. **Inventory all consumers/producers:** APIs, workers, batches, streams, exports/imports, admin tools.
7. **Deploy compatible readers first:** monitor errors and latency.
8. **Deploy guarded new writers:** prevent invalid formats or legacy writes after cutover.
9. **Run migrations if needed:** use CAS, idempotency, checkpoints, and throttling.
10. **Switch queries/indexes/projections:** verify zero legacy records or consumers are missed.
11. **Verify completion criteria:** metrics, reconciliation, backup/restore, and rollback.
12. **Retire legacy support deliberately:** only after retention windows and old read paths are clear.

This workflow does not mean every change requires immediate physical migration. A small optional field may only need compatible readers and validators; changing identifiers or currency units may demand multi-step backfills, audits, and cutovers.

## 23. Official Reference Documentation

For concrete implementation details, consult the documentation for your exact database, serializer, schema registry, SDK, and version:

- [MongoDB Documentation](https://www.mongodb.com/docs/manual/) — document model, validation, update/replace, transactions, indexing, and migration patterns.
- [Amazon DynamoDB Developer Guide](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html) — item attributes, conditional writes, transactions, consistency, and SDK mapping.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — schema management, CQL columns, data modeling, and migration limitations.
- [Redis Documentation](https://redis.io/docs/latest/) — key/value formats, application-managed serialization, atomic updates, and TTL.
- [Apache Avro Specification](https://avro.apache.org/docs/current/specification/) — writer/reader schema resolution, defaults, and schema evolution.
- [Protocol Buffers Language Guide](https://protobuf.dev/programming-guides/proto3/) — field numbers, reserved fields, presence, and compatibility.
- [JSON Schema Documentation](https://json-schema.org/learn) — validation and expressing JSON contracts.

Product behavior can change across versions. Registry compatibility modes such as `BACKWARD` or `FULL_TRANSITIVE` must be interpreted strictly according to that tool's official contract rather than guessed from plain English.

## 24. Conclusion

**A record's schema version is a data-interpretation contract**, not merely a deployment counter. It tells readers how to understand historical field names, types, and semantics—normalizing older records into the current model or safely rejecting records outside supported bounds.

Good design separates `schemaVersion` from `revision`, keeps upcasters testable and side-effect-free, distinguishes missing/null/unknown data, and guards writebacks with conditional updates or CAS. When multiple services operate concurrently, deploy compatible readers before breaking writers, monitor legacy writers, and evolve queries, indexes, and backups alongside payloads.

**The decisive question is not simply “can the reader parse the JSON?”, but “is every record still sitting in the database, logs, and backups interpreted with accurate semantics while multiple application versions coexist?”** When that answer is backed by contracts, migrations, and tests, a NoSQL system can evolve its schema without sacrificing data correctness.
