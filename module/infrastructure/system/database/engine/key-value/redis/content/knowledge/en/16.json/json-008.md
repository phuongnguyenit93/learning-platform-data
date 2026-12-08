# Application Schemas, Data Validation, and Version Migration for JSON in Redis

## 1. Why Can Valid JSON Still Break Your Application?

Redis is frequently used to cache objects, store session state, and share data across Java services. The same object can be stored as a **RedisJSON document** (when the server has JSON capability), a **String containing JSON text**, or a **Hash** with fields. Regardless of the choice, the application must still answer three questions:

1. **Schema:** what fields does the object have, what are their types, which fields are required, and what relationships hold between them?
2. **Data validation:** how do we reject missing, wrongly typed, business-invalid, or stale-version data?
3. **Version migration:** when the schema evolves, how is existing data in Redis read and updated safely without breaking running applications?

Consider a JSON String:

```json
{"id":"user-42","name":"An","active":true}
```

After a new deployment, Java code switches to requiring `displayName` and `status` with values `"ACTIVE"` or `"INACTIVE"`. The old JSON string is still **syntactically valid**, yet if new code immediately reads `displayName` as a required field, the application can crash or return wrong results.

**Redis does not know your object's business schema.** `SET` only writes String bytes. `HSET` writes Hash fields/values. JSON document capability can check JSON syntax and types for certain operations and paths, **but does not automatically enforce full JSON Schema or application business rules**.

The goal of this lesson is to establish an explicit data contract, place validation at key boundaries, and design safe version migrations.

## 2. Distinguishing Schema, JSON Syntax, Schema Version, and Revision

These concepts are related but not interchangeable:

| Concept | Question it answers | Example |
| --- | --- | --- |
| **JSON syntax** | Does the data obey JSON grammar? | `{"active":true}` is valid; `{active:true}` is invalid. |
| **Application schema** | Which fields/types/constraints are allowed on the object? | `id` is a non-empty string; `status` belongs to a defined set of values. |
| **Business validation** | Is the object valid under business rules? | A locked account cannot transition directly to active. |
| **`schemaVersion`** | Which **structural** version does the data follow? | `1` or `2`. |
| **`revision` / write version** | How many times has the object been modified, used for concurrency control? | `revision: 17`. |
| **API version** | Which external request/response contract version applies? | `/api/v2/users`. |

A data edit may increment `revision` from 17 to 18 **without changing** `schemaVersion = 2`. Conversely, migrating from schema 1 to 2 is a structural change and does not automatically mean API v2. Never overload a single ambiguous `version` field for both jobs.

**Three validation layers:**

```text
HTTP / message / data import
           |
           v
    (1) Parse JSON syntax
           |
           v
    (2) Validate schema
           |
           v
    (3) Validate business rules / authorization
           |
           v
        Write Redis
           |
           v
 Read Redis -> detect schemaVersion -> migrate if needed
           |
           v
  Validate result -> use in Java
```

Write-time validation reduces bad data entering Redis; read-time validation protects the application from old data, corrupted records, writes from other clients, or incomplete schema rollouts.

## 3. Running Example: User Profile From Schema v1 to v2

**Version 1** has flat fields:

```json
{
  "schemaVersion": 1,
  "id": "user-42",
  "name": "An",
  "active": true,
  "email": "an@example.invalid"
}
```

**Version 2** renames fields and introduces clearer nesting:

```json
{
  "schemaVersion": 2,
  "id": "user-42",
  "displayName": "An",
  "status": "ACTIVE",
  "contact": {
    "email": "an@example.invalid"
  },
  "preferences": {
    "marketingEmail": false
  }
}
```

Illustrative migration rules:

| V1 | V2 | Condition/policy |
| --- | --- | --- |
| `schemaVersion: 1` | `schemaVersion: 2` | Set to 2 only once the entire object has been converted and validated. |
| `id` | `id` | Identifier remains unchanged. |
| `name` | `displayName` | Reject missing or empty strings. |
| `active: true` | `status: "ACTIVE"` | Map Boolean using a deterministic rule. |
| `active: false` | `status: "INACTIVE"` | Never infer any other status. |
| `email` | `contact.email` | Preserve data after format/policy validation. |
| Absent | `preferences.marketingEmail: false` | Default value must be **business-approved**; never assume marketing consent. |

This example intentionally defaults the marketing-consent flag to `false`. For sensitive or regulated data, never default to `true`, and never treat “missing = opted in”.

In real deployments, also define handling for missing `email`, mistyped `name`, duplicate IDs, deleted accounts, and records that cannot be auto-migrated. Invalid records must go to an inspection/quarantine path rather than being silently turned into fake valid records.

## 4. JSON Schema: Defining a Tool-Checkable Contract

**JSON Schema** describes structural constraints on JSON documents. The example below uses JSON Schema Draft 2020-12 syntax for schema v2:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.invalid/learning/user-profile.v2.schema.json",
  "title": "UserProfileV2",
  "type": "object",
  "required": ["schemaVersion", "id", "displayName", "status", "contact", "preferences"],
  "properties": {
    "schemaVersion": {
      "type": "integer",
      "const": 2
    },
    "id": {
      "type": "string",
      "minLength": 1,
      "maxLength": 128
    },
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 120
    },
    "status": {
      "type": "string",
      "enum": ["ACTIVE", "INACTIVE"]
    },
    "contact": {
      "type": "object",
      "properties": {
        "email": {
          "type": "string",
          "format": "email",
          "maxLength": 254
        }
      },
      "additionalProperties": false
    },
    "preferences": {
      "type": "object",
      "required": ["marketingEmail"],
      "properties": {
        "marketingEmail": {
          "type": "boolean"
        }
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
```

In this example, `schemaVersion` must be integer 2, `status` must be one of two defined values, and names cannot be empty. `contact.email` is **optional** because it is not in `contact`'s `required` list; if present, it must be a string. If a real product requires an email, add `"required": ["email"]` to `contact` per business decision.

**Important note on `format`:** in JSON Schema Draft 2020-12, some validators treat `format: "email"` purely as an annotation unless format assertion is explicitly enabled. Never conclude email syntax is enforced just by reading the schema. Validator settings, draft version, and business email rules must be tested.

### When to use `additionalProperties: false`?

Strict mode catches typos like `displayname` instead of `displayName`. However, it can **break compatibility during multi-version rollouts**: a new writer adds a field, and an old reader blocking unknown fields rejects the record.

Two approaches:

- **Strict schema:** fits fully controlled data flows where versions are coordinated and users cannot add arbitrary fields.
- **Reader tolerating unknown fields:** fits rolling deployments; still validates critical fields and never relies on unknown fields for security decisions.

Choose intentionally. Do not “turn off all validation” just to get past rollout errors, and do not enforce `additionalProperties: false` on every reader without a forward-compatibility plan.

### JSON Schema does not replace business validation

An object with `status: "ACTIVE"` matching the enum can still violate business rules if the account is banned in the primary database. Likewise, a string `id` does not verify that the ID belongs to the requesting tenant.

Schema validates data shape; access control, ownership, cross-record relationships, and valid state transitions must be enforced at the service layer and authoritative data store.

## 5. Does Redis Enforce JSON Schema on JSON.SET?

**Do not assume so.** Redis separates two concepts:

- **Redis String containing JSON:** `SET` only writes bytes; Redis does not check whether those bytes are valid JSON.
- **JSON documents with `JSON.*` commands:** Redis requires valid JSON according to the JSON feature's format; commands perform certain type and path checks, **but do not automatically enforce the application JSON Schema** described above.

`JSON.SET` and `JSON.GET` exist only when the server registers JSON capability (e.g., RedisJSON/Redis Stack or a distribution with equivalent support), not on every standalone Redis instance.

Verify on a test server:

```redis
INFO server
COMMAND INFO JSON.SET JSON.GET JSON.NUMINCRBY
```

If `JSON.SET` is absent, use Redis String or Hash and validate schemas in Java; do not attempt `JSON.*` examples on an unsupported server. If using Redis JSON with search indexes, define index configuration separately. **Having an index does not imply unique constraints, foreign keys, or automatic JSON Schema validation** like a relational database.

### Example of a business-invalid yet syntactically valid JSON document

On a server supporting `JSON.*`:

```redis
JSON.SET lab:profile:schema-test $ '{"schemaVersion":2,"id":"user-42","displayName":"","status":"UNKNOWN","contact":{},"preferences":{"marketingEmail":false}}'
JSON.GET lab:profile:schema-test $
```

The object above is syntactically valid JSON **yet fails** schema v2 because `displayName` is empty and `status` is not in the enum. Never rely on Redis returning `OK` to conclude business data is valid.

Generally, applications should validate **before writing**, and validate again **after migrating or when reading high-risk data**.

## 6. Layered Validation: From HTTP to Redis and Back

A maintainable validation pipeline typically includes these layers:

| Layer | Responsibility | Example errors |
| --- | --- | --- |
| **Transport/parsing** | Check Content-Type, request size, JSON syntax, depth limits. | Unclosed JSON braces, oversized payload. |
| **Schema** | Check `required`, types, enums, length bounds, object/array shape. | `schemaVersion="2"` is a string instead of integer. |
| **Semantic/business** | Check cross-field invariants, valid states, deadlines, policies. | Banned account requesting status ACTIVE. |
| **Authorization/tenant** | Verify caller permission on target object/key. | User in tenant A editing tenant B's profile. |
| **Concurrency** | Check revision/update preconditions if needed. | Two requests read revision 17 and overwrite each other. |
| **Storage response** | Handle Redis errors, timeouts, key types, TTL/ACL. | `WRONGTYPE`, `NOPERM`, `MOVED`, or connection loss. |
| **Read/migration** | Check existing data version; migrate or reject per policy. | Redis still holds schemaVersion 1 while service expects v2. |

### Never treat validation as a substitute for security

Bound sizes of fields like `displayName`, array element counts, JSON depth, and total document size. A syntactically valid payload with millions of elements can strain Java CPU/heap during parsing or consume large Redis memory.

Validate user/tenant IDs at the service layer before constructing Redis keys. Redis ACLs can restrict key patterns, but cannot automatically enforce domain permissions across fields inside a shared JSON key.

Never log entire JSON payloads containing personal info or tokens on validation errors; log error codes, field paths, and sanitized trace IDs for diagnosis.

### Normalize before or after validation?

Rules like trimming whitespace from names or normalizing email case alter data. Establish a clear order:

```text
Parse -> allowed normalization -> validate schema -> validate business rules -> write
```

Do not strip unknown fields or silently alter sensitive data just to pass schema validation if doing so drops data. For imported legacy records, report dropped or transformed fields during migration.

## 7. Schema Versioning: Where to Place the Version Identifier?

A common pattern places `schemaVersion` **at the document root**, present in every record:

```json
{
  "schemaVersion": 2,
  "id": "user-42",
  "displayName": "An",
  "status": "ACTIVE",
  "contact": {},
  "preferences": {"marketingEmail": false}
}
```

On read, the application decides:

```text
schemaVersion == CURRENT
    -> validate, use directly

schemaVersion < CURRENT and a supported upgrade path exists
    -> migrate step by step, validate result, use

schemaVersion > CURRENT
    -> reader is too old; do not overwrite

schemaVersion missing / wrong type / no upgrade path
    -> report data error or route to data remediation
```

**Never assume “missing `schemaVersion` = version 1”.** Allow that inference only when legacy data can be reliably identified via key namespace, creation timestamp, legacy contract, or other metadata. Otherwise, a corrupted String could be mistaken for v1 and mis-migrated.

### `schemaVersion` differs from `revision`

Example:

```json
{
  "schemaVersion": 2,
  "revision": 18,
  "id": "user-42",
  "displayName": "An",
  "status": "ACTIVE",
  "contact": {},
  "preferences": {"marketingEmail": false}
}
```

`schemaVersion` describes **structure**. `revision` can be used for optimistic concurrency control. If keeping a revision inside the payload, update it alongside content using appropriate atomic/conditional operations; reading revision and writing back client-side does not prevent race conditions on its own.

Another option is versioned key namespaces, such as `profile:v1:user-42` and `profile:v2:user-42`. This helps when two versions must coexist, though it does not replace documenting schemas inside records or managing TTL/cutover.

## 8. Backward and Forward Compatibility in Rolling Deployments

Java applications do not always update across all instances simultaneously. During a deployment window, you may have:

```text
Instance A: older software version, reading/writing schema 1
Instance B: newer software version, reading/writing schema 2
Redis: v1 and v2 records coexisting
```

**Backward compatibility:** newer readers can read records written by older writers.

**Forward compatibility:** older readers can read data written by newer writers, at least for fields they know and unchanged constraints.

For instance, renaming `name` to `displayName` while an old instance still reads `name` can break that instance. Changing `active: true` to `status: "ACTIVE"` is also a **type and semantic change**, which cannot be solved merely by tolerating unknown fields.

### Expand–Migrate–Contract Pattern

1. **Expand reader:** deploy a new version that reads both v1 and v2; convert old records into the unified in-memory domain model.
2. **Expand writer if needed:** during transition, keep writing a format old readers still understand, or perform controlled dual-writes.
3. **Migrate:** convert existing records in batches or lazily on read, with validation and retries.
4. **Observe:** track v1/v2 ratios, validation/migration error counts, latency, and consistency.
5. **Contract:** remove v1 support, legacy fields, and old namespaces only after confirming no legacy readers/writers remain.

A simpler way to avoid complex dual-writes is **deploying v1/v2-capable readers first**, waiting until all old instances are replaced, and then enabling v2 writes. Choose the strategy based on your system's compatibility constraints and deployment tooling.

Never bump `schemaVersion` to 2 when only changing one field while leaving remaining fields in v1 shape: that creates a “half-baked” record violating the v2 contract.

## 9. Migrating via Pure Functions: v1 → v2 → v3

A highly testable design writes **each migration step as a deterministic function** with explicit inputs:

```text
JSON v1
  |
  +--> minimal validation per v1 rules
  |
  v
migrateV1ToV2
  |
  +--> full validation per v2 rules
  |
  v
JSON v2
  |
  +--> migrateV2ToV3 (when v3 arrives)
  |
  v
JSON v3
```

Desirable properties:

- **Deterministic:** given the same input and policy, always produces the same output; never rely on randomness or current time unless time is passed explicitly.
- **No silent data loss:** important fields being dropped or reinterpreted must have explicit policies and tests.
- **Idempotent at orchestration level:** if a record is already v2, do not rerun v1→v2; if a job retries after timeout, inspect current state first.
- **Explicit error path:** mistyped data, unsupported versions, or invariant violations must be logged/flagged rather than patched with fabricated values.
- **Do not pretend migrations are reversible:** a migration that drops old fields cannot roll back data without a source copy or dual-write.

### Example of an unsafe migration rule

```text
if active is missing:
    status = "ACTIVE"   # Wrong: silently activates accounts with missing state.
```

Instead of guessing sensitive state, separate verified legacy records (`active` Boolean) from schema-broken records (`active` missing or wrong type). Migrate only the former; send the latter to an error-handling flow.

### When to use the source of truth?

If Redis is purely a **cache**, the cleanest approach is often **invalidating old keys and rebuilding v2 caches from the primary database** instead of writing complex in-place Redis migrations. However, if Redis holds the sole state of a critical workflow or stream, deleting and rebuilding is not trivial; you need dedicated backup, durability, and reconciliation strategies.

## 10. RedisJSON Example: Reading Version, Upgrading, and Re-Checking

The following commands run only on **servers supporting `JSON.*`**. Sample data uses dedicated keys:

```redis
JSON.SET lab:profile:json:migrate $ '{"schemaVersion":1,"id":"user-42","name":"An","active":true,"email":"an@example.invalid"}'
JSON.GET lab:profile:json:migrate '$.schemaVersion'
JSON.GET lab:profile:json:migrate $
```

With `$`-prefixed JSONPath, results may be wrapped in a **match array**. For example, querying `$.schemaVersion` can return `[1]`, not a bare integer. The client must decode according to the running RedisJSON version's contract.

Once **the application has validated v1 and converted everything to v2**, the root document can be rewritten:

```redis
JSON.SET lab:profile:json:migrate $ '{"schemaVersion":2,"id":"user-42","displayName":"An","status":"ACTIVE","contact":{"email":"an@example.invalid"},"preferences":{"marketingEmail":false}}'
JSON.GET lab:profile:json:migrate '$.schemaVersion'
JSON.GET lab:profile:json:migrate '$.displayName'
```

`JSON.SET ... $` writes the JSON value at root; **it does not run application migration functions or JSON Schema validation**. This sequential example only illustrates the desired outcome; **it is not concurrency-safe** if another client edits the document between reading and writing. The next section explains contention control.

### When to update individual paths instead of replacing root?

If only `displayName` needs changing, `JSON.SET key '$.displayName' '"An"'` can fit. When a migration transforms **multiple coupled fields**, updating paths across several separate commands can expose intermediate states to readers; in that case, use a single conditional root replacement, transaction, or infrastructure-supported script.

Never rely on Redis returning `OK` to conclude domain invariants have been verified. Redis validates commands, not service-level validation and authorization.

## 11. String JSON and Hash: Schemas Must Live in Application Contracts

If the server lacks RedisJSON support, you can still version with Strings or Hashes.

### String containing JSON

```redis
SET lab:profile:string:v1 '{"schemaVersion":1,"id":"user-42","name":"An","active":true}' EX 3600
GET lab:profile:string:v1
TTL lab:profile:string:v1
```

The application parses the JSON String, checks `schemaVersion`, migrates to v2, validates the result, and writes back. **Do not** blindly run `SET key newJson` during migration without considering TTL: standard `SET` clears the previous TTL on overwrite.

Redis supports `SET key value KEEPTTL` in compatible versions to keep the existing expiration on overwrite. If a new deadline is required, use `SET ... EX/PX/EXAT/PXAT` per business rules; never accidentally extend cache lifetime solely because of a schema migration.

### Redis Hash

A Hash can also store `schemaVersion` as a field:

```redis
HSET lab:profile:hash:v1 schemaVersion "1" id "user-42" name "An" active "true"
HGET lab:profile:hash:v1 schemaVersion
HGETALL lab:profile:hash:v1
```

Hash fields are byte strings. `schemaVersion "1"` in a Hash is **not** a JSON Number; on read, the application must parse and verify it. Migration can use multi-field `HSET` in **one command**, paired with `HDEL` to remove obsolete fields if needed. However, `HSET` and `HDEL` are two separate commands; when an entire schema change must be atomic, use a transaction/script or a new key namespace with a cutover plan.

**Never convert the same key name from Hash to String/JSON document while legacy readers are still active.** `GET` on a Hash or `HGET` on a String returns `WRONGTYPE`. When changing storage types, pick a new key like `profile:v2:user-42` and switch read/write paths deliberately.

## 12. Preventing Lost Updates When Migration and User Requests Write Concurrently

Failure timeline when a migration service runs unprotected read–modify–write:

```text
T1  Migration reads v1: name="An"
T2  User request updates name to "An Tran"
T3  Migration builds v2 from stale v1, writes v2: displayName="An"

=> User's newer update is overwritten by stale data.
```

An **individual command-atomic** `JSON.SET` or `SET` does not prevent lost updates caused by reading and computing beforehand.

### Optimistic locking with WATCH/MULTI/EXEC

For a String JSON or RedisJSON key, you can apply:

```text
1. WATCH profile:key
2. GET profile:key                    (or JSON.GET on supporting servers)
3. Parse, check version, migrate, and validate in the application
4. MULTI
5. SET profile:key <v2> KEEPTTL       (or JSON.SET key $ <v2>)
6. EXEC

If another client modified the key between WATCH -> EXEC:
  EXEC aborts/does not execute -> re-read and retry within bounded limits.
```

This pattern requires **the same connection** for `WATCH` and `EXEC`, without interleaving other requests on that connection. In Redis Cluster, keys inside a transaction must satisfy hash slot constraints. If the key expired or vanished, handle that as a distinct state; do not assume cache migration succeeded and accidentally create a permanent v2 key.

In practice, distinguish:

- **Concurrency control:** `WATCH` detects modifications during processing to avoid silent overwrites.
- **Schema correctness:** validators check v2 before sending writes.
- **TTL correctness:** `KEEPTTL` or explicit deadline policies avoid unintended lifetime extensions.
- **Domain correctness:** business state transitions may still require checking the primary database or multiple keys.

Do not assume single-key `WATCH` solves multi-system transactions. When SQL and Redis are involved, define the source of truth, idempotency, retries, and cross-system error handling.

### Updating multiple fields in the same document

For JSON document migrations involving `name -> displayName`, `active -> status`, and `email -> contact.email`, overwriting **the entire valid v2 document in one command** with `WATCH`/appropriate conditions usually preserves invariants much better than firing scattered `JSON.SET` calls and bumping `schemaVersion` last.

Write `schemaVersion:2` **only when all new fields are present and valid**. Using multiple commands to convert requires coordinating atomicity or making readers handle intermediate states—which adds complexity and bugs.

## 13. Java with Jackson: Validate Then Migrate with Pure Functions

The example below shows **manual validation of core fields** and migrating JSON v1 to v2. It illustrates the technique and **does not replace a full JSON Schema validator** for all application constraints. To run JSON Schema Draft 2020-12, choose a Java library supporting that draft and configure `format` assertion per requirements.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

public class ProfileSchemaMigration {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static void main(String[] args) throws Exception {
        String input = """
                {
                  "schemaVersion": 1,
                  "id": "user-42",
                  "name": "An",
                  "active": true,
                  "email": "an@example.invalid"
                }
                """;

        JsonNode source = MAPPER.readTree(input); // Syntax parsing only.
        JsonNode migrated = toCurrentVersion(source);
        validateV2(migrated);
        System.out.println(MAPPER.writeValueAsString(migrated));
    }

    static JsonNode toCurrentVersion(JsonNode source) {
        if (!source.isObject() || !source.path("schemaVersion").isInt()) {
            throw new IllegalArgumentException("Missing/invalid schemaVersion");
        }

        int version = source.path("schemaVersion").intValue();
        if (version == 2) {
            return source; // Caller must still validate.
        }
        if (version != 1) {
            throw new IllegalArgumentException("Unsupported schema version: " + version);
        }

        requireText(source, "id");
        requireText(source, "name");
        JsonNode active = source.get("active");
        if (active == null || !active.isBoolean()) {
            throw new IllegalArgumentException("active must be boolean");
        }
        JsonNode email = source.get("email");
        if (email != null && !email.isNull() && !email.isTextual()) {
            throw new IllegalArgumentException("email must be string if present");
        }

        ObjectNode v2 = MAPPER.createObjectNode();
        v2.put("schemaVersion", 2);
        v2.put("id", source.get("id").asText());
        v2.put("displayName", source.get("name").asText());
        v2.put("status", active.booleanValue() ? "ACTIVE" : "INACTIVE");

        ObjectNode contact = v2.putObject("contact");
        if (email != null && !email.isNull()) {
            contact.put("email", email.asText());
        }
        v2.putObject("preferences").put("marketingEmail", false);
        return v2;
    }

    static void validateV2(JsonNode doc) {
        if (!doc.isObject() || !doc.path("schemaVersion").isInt()
                || doc.path("schemaVersion").intValue() != 2) {
            throw new IllegalArgumentException("Expected schema version 2");
        }
        requireText(doc, "id");
        requireText(doc, "displayName");
        String status = requireText(doc, "status");
        if (!status.equals("ACTIVE") && !status.equals("INACTIVE")) {
            throw new IllegalArgumentException("Invalid status");
        }
        JsonNode contact = doc.get("contact");
        JsonNode prefs = doc.get("preferences");
        if (contact == null || !contact.isObject()
                || prefs == null || !prefs.isObject()
                || !prefs.path("marketingEmail").isBoolean()) {
            throw new IllegalArgumentException("Invalid nested fields");
        }
    }

    private static String requireText(JsonNode object, String field) {
        JsonNode value = object.get(field);
        if (value == null || !value.isTextual() || value.asText().isBlank()) {
            throw new IllegalArgumentException("Invalid field: " + field);
        }
        return value.asText();
    }
}
```

**Key observations:**

- `readTree` confirms text parses as JSON, **does not** validate schema.
- `toCurrentVersion` rejects unknown versions and mistyped v1 data instead of silently fixing them.
- v2 records are returned as-is if the version already matches, **yet still validated**; never blindly trust any document with `schemaVersion:2`.
- `validateV2` is an abridged example; production must enforce full validator/DTO constraints, length bounds, email checks, unknown-field rules, permissions, and business invariants.
- The pure function only **produces migrated data in memory**. Writing back to Redis must go through optimistic locking/transactions or the controlled write flows discussed earlier.

The Java snippet uses text blocks and `String.isBlank()`, requiring a supporting JDK (e.g., JDK 17). `ObjectMapper` requires a matching Jackson library. Do not mistake illustrative conversion code for a complete migration job with batching, metrics, retries, or rollback.

## 14. TTL, Cache Invalidation, and Deciding Between Migrate vs. Rebuild

Redis uses **key-level** TTL for String JSON, Hash, and standard JSON documents. When changing schemas, decide whether migration should extend key lifetimes.

| Scenario | Option to consider | Risk |
| --- | --- | --- |
| Cache has 20s TTL left, migrated on read | Preserve original deadline if only changing structure. | Plain `SET` wipes TTL, turning cache into permanent key. |
| Cache nearly expired, primary data source available | Invalidate and recache from source with fresh TTL if business allows. | Extra source load; must guard against cache stampedes. |
| State lives solely in Redis | Controlled migration with validation and recovery. | Deleting keys to rebuild can lose unrecoverable data. |
| Data actively updated by old writers | Defer migration or use compatibility/dual-write. | Old writers can overwrite new documents even after migration succeeds. |
| v1 and v2 keys coexist simultaneously | Separate TTL/retention for both; clear read-fallback rules. | Old keys linger forever or get reused post-cutover. |

**Specifically:** `SET newJson KEEPTTL` preserves a String's existing expiration on supporting servers, but only applies when reusing the same key and migration semantics match. When creating a new key `profile:v2:...`, **explicitly set a TTL for the new key**, since `KEEPTTL` has no prior expiration to inherit.

For JSON documents, do not assume every `JSON.SET` command mirrors String `SET` TTL behavior identically. Check `PTTL key` before/after on your actual version and operation type, especially when migrating root or recreating keys.

If retention is tied to a fixed point in time (e.g., 7 days after order completion), derive remaining TTL/absolute deadline from an authoritative source instead of resetting 7 days on every migration pass.

## 15. Planning Backfills and Zero-Downtime Rollouts

With millions of records, never run a hot tight loop scanning the entire keyspace and rewriting everything at once. A typical plan includes:

**Phase 1 — Measure and prepare**

- Measure v1/v2 ratios, key counts to migrate, document sizes, and malformed data cases.
- Check persistence/replication, memory limits, retention windows, and rollback feasibility.
- Build migration tests using sanitized real-world sample records.
- Define migration IDs, job state, metrics, and circuit-breaker error thresholds.

**Phase 2 — Expand read capability**

- Deploy readers supporting both v1 and v2, validating before use.
- Decouple `toCurrentVersion` from storage I/O so it can be unit-tested independently.
- Hold off enabling v2-only writes until old readers are no longer impacted.

**Phase 3 — Batch backfill**

- Scan keys within bounded scope using rate-limited `SCAN` if discovery is needed (never `KEYS *` in production).
- **`SCAN` is not a snapshot and may return duplicates or miss keys changing mid-scan.** Jobs must be idempotent and include a verification pass.
- Cap keys/second, CPU, bandwidth, and batch size; pause if p95/p99 latency or error rate crosses thresholds.
- When encountering v1, read, migrate, validate, and write back under contention control.
- Record counts of `migrated`, `already_v2`, `invalid`, `conflict_retry`, `expired`, and `failed` for reconciliation.

**Phase 4 — Switch writers and retire legacy support**

- Enable v2 writers only once old instances and background jobs stop writing v1.
- Monitor for newly appearing v1 records post-cutover to catch forgotten writers.
- After a verified compatibility window, remove v1 code and legacy key namespaces.
- Keep an **executable** rollback plan: if writers already rely on v2 fields that cannot be downgraded, rolling back to old software may be unsafe.

### Lazy Migration on Read vs. Batch Migration?

| Approach | Pros | Cons |
| --- | --- | --- |
| **Lazy migration on read** | Processes only active keys; avoids scanning entire cache. | Adds latency to first read; cold keys may stay on v1 indefinitely. |
| **Eager batch migration** | Measurable progress and controllable reconciliation metrics. | Adds Redis load; requires checkpoints, retries, and handling non-snapshot scans. |
| **Invalidate and rebuild cache** | Simple when primary database is authoritative. | Increases cache misses; risks origin load spikes. |
| **Planned dual-read/dual-write** | Supports multiple versions coexisting. | Complex write ordering, partial branch failures, and reconciliation. |

Choose a combination suited to data criticality and scale. Short-lived caches do not need backfilling if keys will naturally expire before new writers take over, **provided** old/new readers are coordinated properly.

## 16. Post-Migration Verification and Rollback Readiness

A migration is not complete merely because Redis returned `OK` or `EXEC` succeeded. Perform **multi-layer readback and reconciliation**:

| Check | How to perform | Purpose |
| --- | --- | --- |
| Format | Re-parse written documents. | Catch serialization bugs or wrong key types. |
| Version | Confirm `schemaVersion == 2`. | Ensure no partial state is marked v2. |
| Schema | Run v2 validator on readback data. | Confirm required/enum/type/bound rules. |
| Business invariants | Cross-check critical fields against primary data source. | Ensure IDs, statuses, and key facts remain intact. |
| TTL | Compare `PTTL`/deadlines against policy. | Prevent expiring keys becoming permanent or shifting deadlines. |
| Concurrency | Check conflict/retry counts and records overwritten by old writers. | Catch silent lost updates. |
| Metrics | Track remaining v1 counts, errors, latency, and memory. | Confirm safe rollout. |

**Software rollback** is only safe if older readers/writers still understand migrated records. **Data rollback** may require v1 backups, event logs, or rebuilding from the source of truth; it is not automatic if v2 dropped fields that cannot be reconstructed.

For caches, deleting migrated entries and rebuilding can serve as rollback. For Redis-only business state, define explicit backup/restore and consistency checkpoints rather than treating `DEL` as a rollback strategy.

## 17. Common Errors and Remedies

| Symptom | Possible cause | Remedy |
| --- | --- | --- |
| `JSON.SET` returns `OK`, yet data violates schema. | Redis does not enforce application JSON Schema automatically. | Validate in Java before writes and on read/migration. |
| New reader fails on legacy records. | Renamed fields or changed types without migration/dual-read. | Deploy dual-version readers first. |
| `schemaVersion: "2"` fails parsing. | String `"2"` differs from integer `2` in JSON. | Enforce strict type checking; avoid loose coercion. |
| Old writer drops `status` after migration. | Deployed v2 writer before replacing v1 writers. | Coordinate expand–migrate–contract and monitor new v1 writes. |
| Migration overwrites newly updated name. | Read–modify–write without optimistic locking. | Use `WATCH`/CAS or appropriate transaction structures. |
| Cache stops expiring. | Overwrote String with `SET` without keeping/setting TTL. | Use `KEEPTTL` or exact deadline; verify with `PTTL`. |
| New key disappears on old TTL. | Copied TTL policy unsuitable for new model. | Derive v2 retention from business rules rather than copying blindly. |
| Old validator rejects new fields. | `additionalProperties: false` during multi-version window. | Relax reader or use controlled compatibility contracts. |
| Record with `schemaVersion:99` downgraded to v2. | Old reader blindly overwrites unknown version. | Reject or route to newer service; never overwrite. |
| Hash after conversion throws `WRONGTYPE`. | Changed key type while keeping same key name with old clients running. | Use versioned namespaces and planned cutover. |
| `SCAN` runs forever or processes duplicates. | `SCAN` is not a snapshot; keyspace mutates. | Batch with checkpoints, idempotency, and final sweep. |
| Migrated data is wrong despite green tests. | Tests used only clean fixtures, missing dirty legacy data. | Add tests for null/missing/unknown enums/timestamps/bounds. |
| RedisJSON works in test yet fails in production. | Deployments differ in capability or ACLs. | Run `COMMAND INFO`, check versions and permissions per environment. |

## 18. Exercises and Self-Assessment

### Exercise A — Design Schema and Flag Invalid Data

Given schema v2 from Section 4, evaluate these JSON documents:

```json
{"schemaVersion":2,"id":"user-42","displayName":"An","status":"ACTIVE","contact":{},"preferences":{"marketingEmail":false}}
```

```json
{"schemaVersion":"2","id":"user-42","displayName":"","status":"UNKNOWN","contact":{},"preferences":{"marketingEmail":"false"}}
```

Is the first document valid when `email` is optional? Which constraints does the second document violate? Explain why a JSON parser accepts both while a schema validator accepts only the structurally compliant one.

### Exercise B — Migrating v1 to v2

Given record:

```json
{"schemaVersion":1,"id":"user-77","name":"Binh","active":false}
```

Construct the v2 version with `displayName`, `status`, `contact`, and `preferences` per the sample policy. Explain why `contact` can be an empty object and why `marketingEmail` must not default to `true`.

Trace `toCurrentVersion` on `schemaVersion:99`, `active:"false"`, and `name:null`. Which cases should be rejected instead of auto-repaired?

### Exercise C — Contention and TTL Analysis

A v1 JSON String has 30 seconds of TTL left. Migration reads the record, a user concurrently renames themselves, and migration writes v2 200 ms later.

1. Draw the timeline leading to a lost update.
2. Write the steps `WATCH` → `GET` → validate/migrate → `MULTI` → `SET ... KEEPTTL` → `EXEC`.
3. If `EXEC` aborts due to conflict, what should happen to the stale read data?
4. If the key expired before writing, should it be recreated immediately?
5. How do you check `PTTL` to verify lifetimes weren't accidentally extended?

### Exercise D — Zero-Downtime Rolling Deployment

Suppose 12 Java instances read/write Redis concurrently, half running v1 software. Propose the sequence for:

- Adding readers understanding v1/v2.
- When to turn on v2 writers.
- Handling lingering v1 records.
- Metrics proving no old writers remain.
- Plan for unmigratable records.
- Sufficient conditions to remove v1 support and legacy namespaces.

### Self-Check Questions

1. Does a successful JSON parse mean an object complies with the business schema?
2. Does RedisJSON automatically enforce `required`, `enum`, and `additionalProperties` from an application's JSON Schema?
3. Do `schemaVersion` and `revision` share the same meaning?
4. Why shouldn't versionless records always be interpreted as v1?
5. What problems can `additionalProperties: false` cause during a rolling deployment?
6. Why can migrating `name` to `displayName` before replacing old readers cause failures?
7. How should a safe v1→v2 migration handle a non-Boolean `active` value?
8. What kind of lost update does `WATCH` prevent, and which non-Redis transactions does it not solve?
9. Why can calling `SET key newJson` during migration wipe out TTL?
10. When should you invalidate/rebuild a cache instead of backfilling every Redis key?
11. Why validate v2 records on read even when `schemaVersion` is already 2?
12. Is a software rollback always equivalent to a data schema rollback?

## 19. Conclusion

When storing JSON in Redis, **schemas are the application's responsibility**: Redis String, Hash, and JSON documents never replace business validation. Separate JSON syntax from schema, `schemaVersion` from `revision`, and validate both at write boundaries and when reading potentially outdated data.

Migration strategies should use deterministic migration functions, validate after every step, and follow **expand–migrate–contract** so Java instances never drift out of contract. When writing back to Redis, guard concurrent updates, TTL, key types, and access permissions; with Redis Cluster, account for hash slot constraints on multi-key transactions/scripts. Rely on metrics, readback verification, and tested rollback paths before declaring a version upgrade complete.
