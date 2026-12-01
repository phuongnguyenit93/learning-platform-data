# Serialization, Schema Versions, and Handling Missing or Unknown Fields

A Java application connected to a NoSQL database typically exchanges data using JSON, BSON, key–value structures, or a binary format such as Avro or Protocol Buffers. Early on, every document may match the current DTO structure. After a few releases, reality shifts:

- Documents written by older application versions still sit in the database.
- During a rolling deployment, old and new Java instances read and write the same dataset concurrently.
- Another service adds a field that the current application does not know about yet.
- Offline devices sync stale records weeks later.
- Some fields are absent, some hold `null`, and some have changed data types.
- SDKs or serializers may ignore unknown fields, supply defaults, or fail deserialization.

For example, profile version 1:

~~~json
{
  "tenantId": "tenant-A",
  "profileId": "P-100",
  "displayName": "An",
  "schemaVersion": 1
}
~~~

Version 2 adds timezone and contact preferences:

~~~json
{
  "tenantId": "tenant-A",
  "profileId": "P-100",
  "displayName": "An",
  "timeZone": "Asia/Ho_Chi_Minh",
  "contactPreferences": {
    "email": true,
    "push": false
  },
  "schemaVersion": 2
}
~~~

If an older Java version deserializes the v2 document into a DTO containing only `tenantId`, `profileId`, and `displayName`, and then **reserializes the entire document** to update the display name, `timeZone` and `contactPreferences` can vanish. The program throws no error, the database write succeeds, yet newer data was silently wiped out. This form of **data loss from schema evolution** is far harder to spot than a parse error.

This lesson in the **Java Integration** chapter of **NoSQL Database** explains serialization/deserialization, schema versions, missing/null/unknown field states, deployment compatibility, Java mapping, migrations, and testing. The focus goes beyond "can Jackson read JSON?" to **preserving data semantics while multiple application versions coexist**.

> **Principle:** Being able to read a document does not prove you can safely write it back intact; ignoring unknown fields can make sense at request boundaries, yet is dangerous at storage boundaries if the application performs full document replacement.

## 1. What Are Serialization and Deserialization?

**Serialization** converts in-memory Java data into a representation for storage or transmission. **Deserialization** reads that representation back into structures the program can process.

~~~mermaid
flowchart LR
    D["Domain object"] --> M["Persistence mapper"]
    M --> DTO["Persistence DTO / document"]
    DTO --> SER["Serializer / Codec"]
    SER --> DB["JSON / BSON / NoSQL storage"]
    DB --> DES["Deserializer / Codec"]
    DES --> VER["Schema version reader / upcaster"]
    VER --> DOM["Domain object"]
~~~

Example:

~~~java
public record Profile(
    String tenantId,
    String profileId,
    String displayName
) {}
~~~

A serializer turns it into:

~~~json
{
  "tenantId": "tenant-A",
  "profileId": "P-100",
  "displayName": "An"
}
~~~

However, conversion is not strictly symmetric: the database also stores metadata such as `_id`, ETag, TTL, partition keys, schema version, or fields added by newer versions.

### 1.1. Distinct Boundaries

| Boundary | Sender / receiver | Goal |
|---|---|---|
| HTTP request DTO | Client → Java API | Validate untrusted input |
| HTTP response DTO | Java API → Client | Public contract and security |
| Persistence DTO | Java service ↔ NoSQL | Storage schema/version mapping |
| Event DTO | Producer ↔ consumer | Compatibility across queues/CDC |
| Cache value | Java ↔ Redis/cache | Serialization, TTL, and invalidation |
| Backup/export | Storage ↔ migration tools | Preserve data and metadata accurately |

One model rarely fits every boundary. In particular, **request DTOs should never be persisted directly as database documents** merely because JSON fields look similar.

### 1.2. Codecs Differ from Domain Mappers

A codec knows how to convert Java, BSON, JSON, and native types. A domain mapper knows what `Money`, `OrderStatus`, invariants, and schema migrations mean. Letting a codec infer domain semantics from `null` or missing fields often introduces silent bugs.

### 1.3. "Schema-less" Does Not Mean "Schema-Free"

A NoSQL document store may not force every record into a rigid DDL, yet applications always hold **expectations about fields, types, relationships, and meaning**. The schema lives in code, validation rules, event contracts, or registries. Lacking a DB constraint does not erase the schema.

### 1.4. Serialization Is Part of the Data Contract

Changing Java `int` to `long`, renaming a field, or changing timezone representation can make old records unreadable or corrupt values even when the new class compiles cleanly.

## 2. Three Critical States: Missing, `null`, and Non-Null

For a JSON key, at least three states exist:

~~~json
{"profileId": "P-100"}
~~~

Field `nickname` **does not exist**.

~~~json
{"profileId": "P-100", "nickname": null}
~~~

Field `nickname` **is present and holds JSON `null`**.

~~~json
{"profileId": "P-100", "nickname": "Be An"}
~~~

Field `nickname` **has a string value**.

### 2.1. Semantics Table

| State | JSON | Possible meaning |
|---|---|---|
| Missing/absent | Key absent | Never sent, unknown historically, apply valid default |
| Explicit `null` | `"nickname": null` | Intentionally cleared or "none" per domain |
| Non-null value | `"nickname": "An"` | Concrete value |
| Unknown field | `"newFeature": ...` | Key exists, yet current reader lacks schema knowledge |
| Invalid type | `"age": "many"` | Known field name, wrong type/format |

**Unknown** is an orthogonal axis to missing/`null`: a field can be present with a valid type while **absent from an older model**.

### 2.2. Why Java DTOs Easily Lose the Distinction

~~~java
public record ProfilePatch(String nickname) {}
~~~

When deserializing `{}` and `{"nickname":null}`, `nickname` can become Java `null` in both cases depending on mapper configuration. If update logic checks only `patch.nickname() == null`, it cannot tell whether the caller **requested no change** or **asked to clear `nickname`**.

### 2.3. Primitives Are Even Riskier

~~~java
public record SubscriptionDto(boolean emailEnabled, int retryLimit) {}
~~~

A mapper may initialize `false`/`0` when fields are missing depending on constructor/config. Writing that DTO back can overwrite `emailEnabled=true` with `false`. For critical fields, use boxed types and explicit presence/validation semantics—never equate Java defaults with business defaults.

### 2.4. `null` Does Not Always Mean Delete

A `PUT` API might treat `null` as a value; JSON Merge Patch (RFC 7396) uses `null` to **remove the member** from the target object per standard semantics; JSON Patch (RFC 6902) defines an explicit `"remove"` operation. Never conflate these three contracts.

## 3. Unknown Fields: Unrecognized by the Reader, Yet Still Valuable Data

Suppose an older service knows:

~~~java
public record ProfileV1(
    String tenantId,
    String profileId,
    String displayName
) {}
~~~

while the database already contains:

~~~json
{
  "tenantId": "tenant-A",
  "profileId": "P-100",
  "displayName": "An",
  "timeZone": "Asia/Ho_Chi_Minh",
  "schemaVersion": 2
}
~~~

Reader V1 has three options:

1. **Strict reject:** reject unknown fields or unsupported schema versions.
2. **Ignore on read:** skip `timeZone` and process the known fields.
3. **Preserve as extensions:** retain unknown fields in a separate representation so they are not lost on write-through.

### 3.1. No Single Policy Fits Every Boundary

| Case | Typically suitable policy | Reason |
|---|---|---|
| Public create/update API | Strict allowlist or reject unknown | Prevent mass assignment / typos |
| Read-only consumer needing subset | Intentional ignore unknown | Forward compatibility when fields are added |
| Persistence reader doing full replace | Preserve unknown or forbid write | Avoid dropping newer fields |
| Event consumer | Ignore or preserve unknown per contract | Tolerate newer producers while validating |
| Payment/permission/security DTO | Strict or version-aware | New fields can change security decisions |
| Export/import round-trip | Controlled preservation of raw fields | Avoid truncating data |

### 3.2. Tolerant Reader Does Not Mean Tolerant Writer

An older service may **read** a v3 document to display a name, yet must not **overwrite the whole document** if it does not understand v3 field semantics. Instead, permit only patching fields owned by that service via CAS.

### 3.3. Ignoring Unknown Fields Is Not Validation

If a client misspells `"emial"` instead of `"email"`, silently ignoring unknown fields returns `200` while doing nothing. On input APIs, rejecting unknown fields catches client bugs early.

### 3.4. Preserving Unknowns Must Be Bounded

Retaining arbitrary unknown fields without limits bloats documents, risks leaking data, or collides with reserved fields. Enforce limits on size, depth, key naming, schema ownership, and trusted sources before round-tripping.

## 4. What Is `schemaVersion` For?

A versioned document:

~~~json
{
  "_id": "tenant-A/P-100",
  "schemaVersion": 3,
  "profileId": "P-100",
  "displayName": "An",
  "preferredLocale": "vi-VN"
}
~~~

`schemaVersion` identifies the **serialization structure and semantics** used by the writer so the reader knows how to decode or transform it.

### 4.1. Never Confuse `schemaVersion` with `entityVersion`

~~~json
{
  "schemaVersion": 3,
  "entityVersion": 42,
  "eventSequence": 87,
  "lastModifiedAt": "2026-11-14T08:00:00Z"
}
~~~

| Field | Purpose |
|---|---|
| `schemaVersion` | Structural/encoding version of the document |
| `entityVersion` | Optimistic concurrency control when updating an entity |
| `eventSequence` | Event ordering within an aggregate/stream |
| `lastModifiedAt` | Business or technical timestamp per clock policy |
| `_etag` or revision token | Conditional update token per product API |
| `routingEpoch` | Owner/tenant placement generation in a protocol |

Schema `3` does not mean the document was updated three times. `entityVersion` `42` does not mean the schema is v42.

### 4.2. When to Increment `schemaVersion`?

Whenever representation or semantics change such that readers need new logic: migrated renames, currency/money type changes, split nested objects, unit changes, incompatible enum encodings, or altered invariants.

Adding an optional field with a clear default may or may not bump the version depending on your schema evolution strategy; what matters is **consistent team rules and compatibility testing**.

### 4.3. Unknown Schema Version Differs from Unknown Fields

A V1 reader can ignore a new V2 field; however, if V2 changed `"amount"` from dollars to cents, ignoring unknown fields will not save you. A reader encountering an unknown `schemaVersion` may need to **reject critical operations** rather than deserializing and rewriting.

### 4.4. Version Metadata Must Be Trustworthy

Clients must not supply an arbitrary high `schemaVersion` to bypass validation. The persistence writer managed by the service sets the version per code; imported data must be validated and upcast per policy.

## 5. Backward, Forward, and Full Compatibility

With writers V1/V2 and readers V1/V2:

| Compatibility | Meaning |
|---|---|
| **Backward compatibility** | New reader V2 can read data written by old writer V1 |
| **Forward compatibility** | Old reader V1 can read data written by new writer V2 |
| **Full compatibility** | Both directions hold within the committed window |
| **Breaking change** | One direction fails to read or misinterprets meaning |

Do not confuse backward compatibility with "deploy new code and old data magically fixes itself" when defaults lack a valid source.

### 5.1. Adding an Optional Field

~~~text
V1: {name}
V2: {name, timeZone?}
~~~

V2 readers can read V1 if they handle missing `timeZone` properly. V1 readers can read V2 if they ignore unknown fields, **yet full replacement by a V1 writer drops `timeZone`**. Read compatibility **does not** equal write round-trip compatibility.

### 5.2. Renaming a Field

~~~text
V1: "fullName"
V2: "displayName"
~~~

A V2 reader reading only `displayName` sees missing names on V1 records. You need aliases/upcasters/dual-reads, migration, and cutover—not just renaming a Java field.

### 5.3. Changing Data Types

~~~text
V1: amount = 120.50 as floating-point.
V2: amountMinor = 12050 as integer cents.
~~~

Do not guess units or precision during conversion. If legacy records used floats, precision may already be lost; migrations must specify rounding, currency, auditing, and testing.

### 5.4. Changing Enums

~~~text
V1: status = PENDING | ACTIVE
V2: status = PENDING | ACTIVE | SUSPENDED
~~~

A strict V1 reader fails on `SUSPENDED`. A V1 reader mapping unknown enums to `ACTIVE` can grant unauthorized access. Handle unknown enums **according to domain risk**, not just Jackson flags.

### 5.5. Removing a Field

If a V2 writer stops writing `legacyEmail` while a V1 consumer still relies on it, the change is not forward-compatible. Deprecate, dual-read/dual-write where justified, or upgrade all readers before dropping the field.

## 6. Rolling Deployments Create Concurrent Multi-Version Execution

Rollouts are never instantaneous:

~~~text
T0: 100% services V1
T1: 20% V2, 80% V1
T2: 70% V2, 30% V1
T3: 100% V2
~~~

During T1 and T2, V1 and V2 read the same records. If V2 writes an incompatible schema, V1 fails to parse it. If V1 reads it yet performs a full replace, V1 wipes out V2 fields.

### 6.1. Reader/Writer Compatibility Matrix

| Reader | Writer data V1 | Writer data V2 |
|---|---|---|
| V1 | Normally guaranteed by V1 release | Must verify forward compatibility |
| V2 | Must verify backward compatibility | Target of V2 release |

A round-trip test converting JSON → DTO → JSON must verify **unknown field preservation**, not merely that reading throws no exception.

### 6.2. Deployment Ordering

Typically:

1. Deploy readers capable of reading both v1 and v2.
2. Switch writers to v2 once readers are ready.
3. Backfill/upgrade legacy data if required.
4. Only then remove v1 read paths once proven zero v1 records/consumers remain—including backups, offline clients, and queues.

For rollbacks, remember the V1 binary may come back after V2 has already written records. If V1 is not forward-compatible, rolling back code alone may be unsafe.

### 6.3. Define a Compatibility Window

You cannot promise infinite support for every format from five years ago. Define a reader compatibility horizon, mobile offline window, queue retention, and restore policy. This dictates how long upcasters and schema migration metadata must remain.

## 7. Jackson in Java: Strict vs Ignoring Unknowns

Jackson's `ObjectMapper` is widely used to deserialize JSON into Java DTOs:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.DeserializationFeature;

ObjectMapper mapper = new ObjectMapper();
mapper.configure(
    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
    true
);
~~~

A DTO:

~~~java
public record ProfileInput(
    String profileId,
    String displayName
) {}
~~~

When JSON includes `"timeZone"` absent from the DTO, strict configuration throws `UnrecognizedPropertyException`.

### 7.1. Intentionally Ignoring Unknown Fields

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record ProfileReadView(
    String profileId,
    String displayName
) {}
~~~

This annotation tells the deserializer to ignore unknown properties for this type. It **does not preserve** ignored fields when reserializing the DTO; those values are discarded from the object.

### 7.2. Global Lenient vs Local Strict

~~~java
mapper.configure(
    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
    false
);
~~~

Global settings affect many DTOs. A Spring Boot application's default or customized `ObjectMapper` can differ from plain Jackson. Never guess the mode from framework names; test your actual mapper configuration.

### 7.3. Known Field with Wrong Type Is Not "Unknown"

~~~json
{"profileId":"P-100","age":"unknown"}
~~~

`age` is a known field with an invalid value type. `ignoreUnknown=true` **does not** magically fix type errors. String-to-number/boolean coercions must be reviewed, restricted, or disabled when correctness matters.

### 7.4. Public API DTOs Should Often Be Strict

A client might send `"isAdmn":true` by typo or `"role":"ADMIN"` outside an allowlist. Leniently binding directly into a persistence entity invites mass assignment and silent bugs. Use dedicated input DTOs with explicit allowed fields, authorization, and validation.

## 8. Jackson: Inspecting Field Presence with `JsonNode`

For patches or schema migrations, `JsonNode` distinguishes missing keys from JSON `null` more clearly than plain records:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class PresenceExample {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static String classify(String json) throws Exception {
        JsonNode root = MAPPER.readTree(json);
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("expected object");
        }

        JsonNode nickname = root.get("nickname");
        if (nickname == null) {
            return "MISSING";
        }
        if (nickname.isNull()) {
            return "EXPLICIT_NULL";
        }
        if (!nickname.isTextual()) {
            return "INVALID_TYPE";
        }
        return "VALUE:" + nickname.textValue();
    }
}
~~~

### 8.1. `get` Differs from `path`

`get("field")` returns Java `null` when the field is absent from the object, and `NullNode` when the field holds JSON `null`. `path("field")` returns `MissingNode` when absent. Never write `root.path("age").asInt()` and mistake the fallback `0` for user-submitted input.

### 8.2. Validate Data Types Explicitly

`asText()` and convenience coercion methods can convert types or return defaults. For money, permissions, quantities, and timestamps, check `isTextual`/`isIntegralNumber` and ranges explicitly before converting.

### 8.3. Empty, Whitespace, and `null` Are Distinct States

`""`, `"   "`, `null`, and missing can carry different business meanings. For example, an empty nickname might clear it while an empty email is invalid. Never apply a blanket `trim().isEmpty() -> null` rule to every field.

### 8.4. Carry Presence into Application Commands

After deserialization, do not flatten a patch into a DTO of nullable fields if you need to distinguish `KEEP`/`SET`/`CLEAR`. Map it to a command model with explicit state.

## 9. Designing a Tri-State Patch Type in Java

An illustrative type:

~~~java
public sealed interface FieldPatch<T>
    permits FieldPatch.Keep,
            FieldPatch.SetValue,
            FieldPatch.Clear {

    record Keep<T>() implements FieldPatch<T> {}
    record SetValue<T>(T value) implements FieldPatch<T> {}
    record Clear<T>() implements FieldPatch<T> {}
}
~~~

Example:

~~~java
public record UpdateProfileCommand(
    String tenantId,
    String profileId,
    long expectedEntityVersion,
    FieldPatch<String> nickname
) {}
~~~

Mapping from JSON:

~~~java
import com.fasterxml.jackson.databind.JsonNode;

public final class PatchMapper {
    public static FieldPatch<String> nickname(JsonNode root) {
        JsonNode n = root.get("nickname");
        if (n == null) {
            return new FieldPatch.Keep<>();
        }
        if (n.isNull()) {
            return new FieldPatch.Clear<>();
        }
        if (!n.isTextual()) {
            throw new IllegalArgumentException("nickname must be string");
        }
        return new FieldPatch.SetValue<>(n.textValue());
    }
}
~~~

### 9.1. Do Not Overload Java `null` with Three Meanings

At the service layer, `Keep` leaves the field untouched, `SetValue` writes the new value, and `Clear` applies the domain's deletion/nil semantics. Adapters translate them into `$set`/`$unset`, update expressions, or CQL operations.

### 9.2. A Nullable Domain Field Differs from a Patch `null`

`Profile.nickname == null` in a domain object describes the current state (no nickname). A patch `nickname: null` is an **action requesting deletion** when defined by the API. Both involve `null` yet represent different concepts.

### 9.3. JSON Merge Patch and JSON Patch

Merge Patch example:

~~~json
{"nickname":null,"timeZone":"UTC"}
~~~

Per RFC 7396, `null` requests removing the member. JSON Patch uses explicit operations:

~~~json
[
  {"op":"remove","path":"/nickname"},
  {"op":"replace","path":"/timeZone","value":"UTC"}
]
~~~

Pick and document one API contract. JSON Patch also includes a `test` operation to assert representation preconditions, though do not confuse it with atomic commit-level CAS unless the server executes it atomically.

### 9.4. Patches Still Need `expectedVersion`

Two concurrent requests can edit `nickname` or related fields simultaneously. Use `entityVersion`/ETag/conditional predicates to prevent lost updates; patching alone does not guard every invariant.

## 10. Unknown Fields: Ignore, Reject, or Preserve?

This choice depends on **ownership and trust boundaries**.

### 10.1. Strict Public Input

~~~text
POST /profiles
Known fields: displayName, nickname, locale
Input contains: isAdmin=true
=> reject, do not silently mass-assign
~~~

Callers must not supply persistence metadata, permission roles, routing keys, or version fields unless the API explicitly grants them.

### 10.2. Tolerant Read-Only Projections

A service needing only `profileId` and `displayName` can ignore `timeZone` and `contactPreferences`. Since it never writes the base document back, ignoring extras usefully lowers coupling.

### 10.3. Preserving Unknowns for Round-Trips

If a component must read a future representation and write it back whole, it can retain a raw tree or extension map—**provided the source is trusted and reserved keys are guarded**.

### 10.4. Fail Closed on Critical Unknown Semantics

A V1 service that does not understand `accountState="SUSPENDED"` must never treat it as `ACTIVE` just to keep going. Reject the command with `UNSUPPORTED_SCHEMA_OR_STATE` and route to a newer service.

### 10.5. Unknown Data Owned by Another Service

A microservice should not rewrite or normalize fields owned by another service. Even when preserving raw fields, rewriting the entire document from a stale snapshot still overwrites fresh updates. Ownership and concurrency guards matter more than "preserving every unknown field."

## 11. Jackson: Preserving Unknown Properties in an Extension Map

A DTO can use `@JsonAnySetter` and `@JsonAnyGetter` to retain unmapped properties:

~~~java
import com.fasterxml.jackson.annotation.JsonAnyGetter;
import com.fasterxml.jackson.annotation.JsonAnySetter;
import com.fasterxml.jackson.databind.JsonNode;
import java.util.LinkedHashMap;
import java.util.Map;

public final class ProfileEnvelope {
    private String profileId;
    private String displayName;
    private final Map<String, JsonNode> extensions =
        new LinkedHashMap<>();

    public String getProfileId() { return profileId; }
    public void setProfileId(String value) { profileId = value; }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String value) { displayName = value; }

    @JsonAnySetter
    public void acceptUnknown(String name, JsonNode value) {
        if ("profileId".equals(name) || "displayName".equals(name)) {
            throw new IllegalArgumentException("reserved property");
        }
        if (name.startsWith("$") || name.contains(".")) {
            throw new IllegalArgumentException("invalid extension key");
        }
        extensions.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, JsonNode> unknownFields() {
        return Map.copyOf(extensions);
    }
}
~~~

### 11.1. This Is Not Automatic Schema Migration

An extension map helps round-trip fields unknown to the class. It **does not** verify whether an unknown field is safe, owned by this service, or compatible with newer business rules.

### 11.2. Immutable Maps and `null`

`Map.copyOf` rejects Java `null` keys and values; Jackson's `NullNode` is a non-null object when handled properly. Production implementations must enforce limits, reserved names, duplicate-key rules, size/depth bounds, and null policies.

### 11.3. Nested Unknown Fields

If a DTO has a nested `Address` class mapping only `city` while newer records add `geocode`, nested unknown fields are still lost unless nested objects also preserve extensions. Decide preservation **depth explicitly**, not just at top level.

### 11.4. Never Use Extension Maps Blindly on Public Requests

If a caller submits `"role":"ADMIN"` into an extension map and the service persists it verbatim, mass assignment occurs. Enable unknown-field preservation only for trusted persistence sources while keeping public inputs on strict DTOs.

### 11.5. Full Replacement Still Races

Even if a DTO preserves unknown fields, reading version 8 and writing the whole object after another writer committed version 9 causes a lost update. Always use CAS, atomic patches, or appropriate transactions.

## 12. Safer Approach: Patch Only Fields Owned by the Service

Instead of:

~~~text
read full document
deserialize into old DTO
change displayName
serialize full DTO
replace entire document
~~~

prefer where appropriate:

~~~text
atomic conditional PATCH:
    entity identity + tenant scope + expectedVersion
    SET displayName = newValue
    INCREMENT entityVersion
    preserve every unrelated persisted field
~~~

### 12.1. MongoDB Example

~~~javascript
db.profiles.updateOne(
  {
    _id: "tenant-A/P-100",
    tenantId: "tenant-A",
    entityVersion: 8
  },
  {
    $set: { displayName: "An Nguyen" },
    $inc: { entityVersion: 1 }
  }
);
~~~

`$set` modifies only the targeted field without deleting newer sibling fields. The predicate guards against stale versions. Inspect `matchedCount` and distinguish conflicts, not-found, and tenant-scope mismatches per contract.

### 12.2. When Full Replacement Is Still Needed

Sometimes you must replace an entire aggregate snapshot and validate all invariants together. In that case, readers must understand or preserve the supported schema scope, and writers must enforce CAS and explicit unknown-field policies. Never use a public HTTP response DTO as a storage replacement document.

### 12.3. Not All NoSQL Engines Patch Identically

DynamoDB has `UpdateExpression` while `PutItem` replaces the entire item; Cosmos DB offers patch operations and `If-Match` with ETag; CQL `UPDATE`/`UNSET`/`NULL` carry distinct semantics. Adapters must translate **intent** to the exact engine primitive.

## 13. `SchemaVersion` Readers: Apply Defaults Semantically

A solid reader typically:

1. Decodes the raw representation and validates basic structure.
2. Determines `schemaVersion` per policy.
3. Runs migrations/upcasters from supported older versions.
4. Validates required fields post-normalization.
5. Maps to domain types.
6. Retains enough metadata for safe updates.

### 13.1. Legacy Records Without `schemaVersion`

You may define:

~~~text
missing schemaVersion -> legacy v1
~~~

**Only do so** when verified that all records lacking this marker strictly conform to v1. If multiple legacy shapes exist, distinguish them via other markers or data attributes; assigning `1` blindly corrupts interpretation.

### 13.2. Explicit `null` for `schemaVersion`

`"schemaVersion":null` must not be treated like a missing key unless allowed by contract. It often indicates corrupted data needing repair or quarantine. Distinguish `null`, missing, non-integers, and unsupported future versions.

### 13.3. Unknown Future Schemas

A reader supporting up to v3 encounters v7:

~~~text
If operation is read-only and fields stable:
    may expose a supported limited projection.

If operation is a critical write:
    reject as UNSUPPORTED_SCHEMA_VERSION
    unless a documented compatibility path exists.
~~~

### 13.4. Never Downgrade Schema on Write

If a v2 service reads a v3 document and writes it back stamped `schemaVersion=2`, it does more than alter a marker: v3 fields may be stripped, leaving hard-to-repair corruption. Older readers must never silently downgrade records.

## 14. Upcasters: Transforming Old Documents to the Current Model

An **upcaster** converts an older representation into the newer logical representation at read time without necessarily rewriting stored records immediately.

For example, v1 used `fullName`, while v2 uses `displayName`:

~~~json
{"schemaVersion":1,"profileId":"P-100","fullName":"An"}
~~~

Reader v2 expects:

~~~json
{"schemaVersion":2,"profileId":"P-100","displayName":"An"}
~~~

Illustrative upcaster:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

public interface DocumentUpcaster {
    int sourceVersion();
    ObjectNode upcast(ObjectNode source);
}

public final class ProfileV1ToV2 implements DocumentUpcaster {
    @Override
    public int sourceVersion() { return 1; }

    @Override
    public ObjectNode upcast(ObjectNode source) {
        ObjectNode result = source.deepCopy();
        JsonNode oldName = result.get("fullName");

        if (!result.has("displayName")) {
            if (oldName == null || !oldName.isTextual()) {
                throw new IllegalArgumentException(
                    "legacy fullName is required"
                );
            }
            result.set("displayName", oldName.deepCopy());
        }

        result.remove("fullName");
        result.put("schemaVersion", 2);
        return result;
    }
}
~~~

### 14.1. Idempotency and Version Preconditions

Upcaster v1→v2 must run only on verified v1 documents. Invoking it again on v2 must never drop data. Enforce version preconditions in the pipeline and test every transition.

### 14.2. Never Invent Guessed Defaults

If v1 stored `total` without a currency, an upcaster must not default to `USD` simply because the newer app deploys in the US. Determine historical currency from schema contracts, tenant settings at that time, or a classified data migration.

### 14.3. Upcast-on-Read vs Backfill

Upcasters transform in-memory on each read. Backfills rewrite stored records to cut read overhead and retire legacy shapes. If an upcaster writes back on read, treat that write-back as a full mutation requiring CAS, retries, durability, and load budgeting.

### 14.4. No External Side Effects Inside Upcasters

Upcasters must be deterministic for a given input and policy. Never call a payment gateway or send an email during deserialization; reading a record must never trigger business side effects.

### 14.5. Multi-Step Chaining

~~~text
v1 --upcast--> v2 --upcast--> v3 --map--> CurrentDomain
~~~

Give each step dedicated test fixtures and converter/migration versioning. Readers must reject versions lacking a valid migration path rather than coercing blindly.

## 15. Java: Strict `schemaVersion` Parsing

A helper focused strictly on **version detection**:

~~~java
import com.fasterxml.jackson.databind.JsonNode;

public final class SchemaVersionReader {
    private static final int CURRENT = 3;

    public static int version(JsonNode root) {
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("document must be object");
        }

        JsonNode value = root.get("schemaVersion");
        if (value == null) {
            // Explicitly documented: legacy documents without marker are v1.
            return 1;
        }

        if (!value.isIntegralNumber() || !value.canConvertToInt()) {
            throw new IllegalArgumentException("invalid schemaVersion");
        }

        int result = value.intValue();
        if (result < 1) {
            throw new IllegalArgumentException("unsupported legacy version");
        }
        if (result > CURRENT) {
            throw new UnsupportedOperationException(
                "future schema version: " + result
            );
        }
        return result;
    }
}
~~~

Here `schemaVersion:null` is rejected rather than treated as missing. Mapping missing to `1` is an **explicit assumption documented for this example**; in real systems, apply it only once verified against historical data.

### 15.1. Range and Type

`"schemaVersion":"3"` is a string and is not coerced to an integer here. `schemaVersion=3.0` may be parsed as floating-point by Jackson and is likewise rejected. Keep validation rules uniform rather than letting services guess differently.

### 15.2. Do Not Turn Version Errors into Not-Found

If a record exists yet fails to parse, returning `404` can cause callers to create duplicates or delete wrongly. Return a clear error category such as `UNSUPPORTED_SCHEMA` and log safe diagnostics.

### 15.3. Never Let Clients Dictate Storage `schemaVersion`

Request DTOs may carry an API version. Storage `schemaVersion` must be set by the application writer; external imports must be validated and converted before persistence.

## 16. Enums Over Time: Avoid Dangerous Permission or State Defaults

Suppose:

~~~java
public enum AccountState {
    ACTIVE,
    SUSPENDED,
    CLOSED
}
~~~

A newer release adds `REVIEW_REQUIRED`. An older reader does not recognize it.

### 16.1. Strict Rejection Can Be Safer

For authorization, payments, fraud, or lifecycle state machines, unrecognized values should often **fail closed**. Mapping an unknown enum to `ACTIVE` can grant access wrongly.

### 16.2. Jackson Enum Fallback Has Limits

Some Jackson configurations support:

~~~java
import com.fasterxml.jackson.annotation.JsonEnumDefaultValue;

public enum DisplayTheme {
    LIGHT,
    DARK,

    @JsonEnumDefaultValue
    UNKNOWN
}
~~~

With `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE` enabled per version/config, unknown literals map to `UNKNOWN`. This works well for UI themes, yet you **must not** use a generic `UNKNOWN` to pretend `AccountState` is safe for authorization decisions.

### 16.3. Preserve Unrecognized Literals

If reading and rewriting data, keeping only `UNKNOWN` loses the original string `"SOLARIZED"`. Store `rawValue` alongside or retain the raw document, depending on contract.

### 16.4. `toString()` Is Not a Safe Wire Contract

Overriding `enum.toString()` for localized UI display can silently alter serialized storage formats if a serializer uses `toString()`. Use explicit wire values/annotations and tests.

## 17. Numbers, Money, Timestamps, and Unicode During Deserialization

### 17.1. Large Integers

Java `int` is 32-bit; NoSQL documents can store 64-bit or arbitrary-precision numbers depending on type. Calling `asInt()` on large numbers is unsafe. Check bounds and use `long` or `BigInteger` as appropriate.

### 17.2. Decimals and Money

~~~java
import java.math.BigDecimal;

BigDecimal amount = new BigDecimal("120.50");
~~~

Avoid `new BigDecimal(0.1)` when exact decimal values are required. For money, integer minor units paired with currency are often more stable across JSON; define rounding and scale explicitly.

### 17.3. BSON `Decimal128` Differs from Java `double`

Converting `Decimal128` to `double` loses precision. Map directly to the domain `Money` type and test boundary values. Never assume JSON numbers and BSON numeric types are interchangeable.

### 17.4. Timestamps and Timezones

~~~json
{"createdAt":"2026-11-14T08:00:00Z"}
~~~

Distinguish an absolute `Instant` from a zoneless `LocalDateTime`. Storing a recurring meeting like "09:00 every Monday in Hanoi" needs a timezone ID and recurrence semantics, not just a single epoch timestamp.

### 17.5. Jackson Java Time

Jackson supports `java.time` types like `Instant` and `OffsetDateTime` via `JavaTimeModule`. Standardize serialization format (ISO string vs epoch), precision, and config—never assume defaults match across every Spring/Jackson version.

### 17.6. Unicode

Two visually identical strings can differ in Unicode normalization; standardize usernames and unique-key normalization policies. Avoid normalizing Unicode on read and then full-replacing an unowned document, inadvertently mutating IDs or names.

### 17.7. Binary Data

BSON binary, base64 JSON, and Java `byte[]` follow different conventions. Validate size and content types, and never accept raw secrets through unguarded API DTOs.

## 18. MongoDB Java: BSON, POJO Codecs, and Type Differences

MongoDB stores BSON, not plain JSON. BSON includes `ObjectId`, `Date`, `Binary`, `Decimal128`, and explicit integer widths. The MongoDB Java driver uses codec registries and POJO mapping, whereas Jackson handles JSON HTTP or optional mapping.

### 18.1. Do Not Assume Jackson Mapping Equals BSON Codecs

A field annotated with `@JsonProperty("display_name")` for Jackson is not automatically mapped identically by MongoDB's POJO codec unless configured accordingly. Choose mappers intentionally and test both HTTP and persistence serialization.

### 18.2. `null` and Missing

A BSON document missing a field differs from one holding explicit BSON `null`. Query operators and indexes handle both per product semantics. Adapters must not flatten them if the domain distinguishes them.

### 18.3. `_id` and `ObjectId`

Java APIs may expose string public IDs while the database uses `ObjectId` or compound tenant keys. Define safe conversions; never let the driver mint a brand-new ID when reserializing an existing entity whose key was omitted.

### 18.4. Unknown Fields + Replacement

Reading a document via a POJO codec that maps only known fields and calling `replaceOne` strips newer fields. Use targeted `$set`/`$unset`, raw `Document` preservation, or schema-aware mapping with CAS.

### 18.5. Database-Side Schema Validation

If a MongoDB collection enforces JSON Schema validation, Java DTO validation and database rules can fall out of sync during rolling deployments. Expand DB constraints first, deploy readers/writers, and tighten only after legacy records migrate.

### 18.6. `_etag`/`entityVersion` Is Not `schemaVersion`

Never use `schemaVersion` as `expectedVersion` for concurrency checks, since `schemaVersion` remains constant across hundreds of mutations. Keep a dedicated data/business revision token.

## 19. DynamoDB Java: `AttributeValue` and Field Preservation

With AWS SDK for Java v2, DynamoDB defines native attribute-value types (`S`, `N`, `BOOL`, `L`, `M`, `NULL`, etc.). The Enhanced Client maps Java beans/immutable classes via annotations and converters.

### 19.1. Distinguishing Absent Attributes from `NULL` Attributes

An item omitting `nickname` differs natively from `"nickname": {"NULL": true}`. Mapping to plain Java `null` in a simple DTO erases that distinction.

### 19.2. `PutItem` Differs from `UpdateItem`

`PutItem` writes a full item per API semantics; if the Java mapper drops attributes unknown to the reader, full puts erase newer fields. `UpdateItem` with targeted expressions modifies only selected attributes.

### 19.3. Enhanced Client and `null`s

Verify how `null`, empty values, and `ignoreNulls` behave for your exact API overload and SDK version; never assume a Java `null` means "leave unchanged," "delete attribute," or "write `NULL`." Define explicit patch operations and inspect wire requests in tests.

### 19.4. Number Representation

DynamoDB `N` travels as a string representation, not a raw JSON number. Parse with `BigDecimal`/`BigInteger` or `long` per domain and enforce precision/range. Never silently coerce money through floating-point.

### 19.5. Conditional Updates

To stop older writers from overwriting newer fields, condition on `entityVersion` and restrict update expressions to fields owned by that writer. Cross-item atomicity/idempotency must fit supported transaction bounds.

### 19.6. GSIs and Schema Evolution

Adding an indexed attribute means legacy items will not appear in the new GSI query path until backfilled. Reading old objects cleanly in Java does not guarantee GSI queries will find unmigrated items.

## 20. Cosmos DB, Couchbase, Cassandra, and Redis

### 20.1. Cosmos DB for NoSQL

JSON documents, partition keys, and ETags coexist. Replacing a whole item from an old DTO drops newer fields; patch operations paired with `If-Match` where supported are safer. ETag is an optimistic concurrency token, **not `schemaVersion`**.

### 20.2. Couchbase

JSON documents use SDK transcoders/serializers. Sub-document mutations alter a path without rewriting the full document; CAS tokens guard against lost updates. Full-document round-trips still risk dropping unknown fields if POJOs omit them.

### 20.3. Cassandra/ScyllaDB

CQL column schemas and Java driver codecs carry distinct rules. `NULL` can trigger deletions/tombstones, while `UNSET` in prepared statements leaves the column untouched per contract. Never expect a nullable Java bean alone to express `SET` vs `NULL` vs `UNSET`.

### 20.4. Redis

Redis stores strings, binaries, hashes, or RedisJSON (when the module is installed). When serializing objects as JSON strings, the server is unaware of `schemaVersion` or unknown fields; adapters own migrations, TTLs, and atomic updates. A naive `GET`–deserialize–`SET` cycle drops unknown fields and loses concurrent updates unless protected by CAS, Lua, transactions, or versioning.

### 20.5. Multi-Backend Adapters Do Not Guarantee Identical Semantics

Migrating a service from MongoDB to DynamoDB may expose the same `Profile` Java object yet differ in numeric types, absent/`null`, update primitives, consistency, tokens, and indexing. Test **data equivalence and semantics**, not only interface compilation.

## 21. JSON, BSON, Protobuf, Avro: How Schema Evolution Differs

| Format | Representation | Schema evolution notes |
|---|---|---|
| JSON | Text key–value by field name | Unknown properties, missing/`null`, coercion |
| BSON | Typed binary document | Native numeric/date/`ObjectId`/binary types |
| Protobuf | Numbered fields, wire types | Never reuse field numbers; defaults/presence/unknown fields |
| Avro | Writer/reader schema resolution | Defaults, type promotions, unions, aliases, registry policy |
| CQL row | Column schema / typed bindings | Nullable/missing, prepared statements, migrations |
| Redis bytes | App-defined encoding | Self-managed version headers, serializers, migrations |

### 21.1. Protocol Buffers

Example:

~~~proto
syntax = "proto3";

message ProfileEvent {
  string profile_id = 1;
  string display_name = 2;
  optional string nickname = 3;
}
~~~

Field numbers are part of the wire contract. **Never reuse removed field numbers with a different meaning**, and mark removed numbers/names `reserved`. In `proto3`, scalar presence depends on `optional`, message fields, `oneof`, and compiler/runtime versions; never treat `""` as proof of whether a field was sent.

### 21.2. Unknown Fields in Protobuf

Many Protobuf runtimes retain unknown fields across binary parsing and serialization, though behavior depends on language/runtime, transforms, and JSON conversions. Never rely on round-trip preservation without testing the real serialization path.

### 21.3. Avro Schema Resolution

New readers read old writers via schema resolution rules. New fields on the reader need suitable defaults if older writers omit them per compatibility rules. Field renames can use aliases where supported. Never confuse Avro read defaults with physically rewriting stored records.

### 21.4. Schema Registries

A registry can enforce backward/forward/full compatibility for event schemas. However, a registry cannot verify **business invariants**, timezone conversions, numeric precision, or consumer side effects. Domain tests remain essential.

### 21.5. JSON Envelopes and Event Versions

~~~json
{
  "eventId": "evt-100",
  "eventType": "ProfileUpdated",
  "eventSchemaVersion": 2,
  "aggregateId": "P-100",
  "payload": {
    "displayName": "An",
    "nickname": null
  }
}
~~~

`eventSchemaVersion` is distinct from the database document's `schemaVersion`; they evolve independently. Long-lived events in queues may be replayed by newer consumers, requiring event upcasters or version-aware handlers.

## 22. Tolerant Readers and the "Robustness Principle" Have Limits

A consumer that tolerates unknown fields eases rolling deployments. Yet "accept anything" is dangerous:

- Field typos become silent no-ops.
- A JSON payload carrying a new authorization field gets ignored instead of altering decisions.
- String `"true"` silently coerces to boolean `true` against the API contract.
- Duplicate JSON keys may be resolved differently across parsers.
- Huge unknown payloads cause memory pressure or DoS.

### 22.1. Validate Before Domain Use

A safe flow:

~~~text
trusted/authorized source?
    -> parse with bounded size/depth
    -> check schemaVersion
    -> upcast known versions
    -> validate type/range/invariants
    -> map to domain
~~~

### 22.2. Strict Public Ingress, Controlled Tolerant Trusted Persistence

No single Jackson configuration has to govern both public REST requests and database reads. Use separate `ObjectMapper`/reader policies per boundary so you never "fix compatibility" by weakening public input security.

### 22.3. Never Use Unknown Fields to Bypass Ownership

A DTO with an extension map should preserve unknown fields only from trusted persistence sources—never serialize arbitrary client extras into privileged documents. Enforce allowlists and authentication.

## 23. Semantic Defaults: Apply Only When Certain

Suppose V2 adds:

~~~json
{
  "newsletterOptIn": false
}
~~~

If V1 lacked the field, defaulting to `false` is valid **only if prior policy never opted users in**. If consent was simply never recorded before, you may need `UNKNOWN` rather than guessing `false` or `true`.

### 23.1. Three Ways to Apply Defaults

1. **Read-time default:** reader projects a logical value without modifying stored records.
2. **Write-time default:** new writers populate the field explicitly on new entities.
3. **Backfill:** migration updates older records backed by verified evidence or policy.

All three carry different costs and risks; they are not interchangeable.

### 23.2. `null` Does Not Default to Missing

A user may intentionally set `nickname:null`; if a reader applies `"Anonymous"` to both missing and `null`, it erases the ability to express an explicitly cleared state.

### 23.3. Defaults Change Over Time

If an organization's default locale shifts from `vi-VN` to `en-US`, old documents missing `locale` may render differently across releases if every read evaluates today's default. Store versioned defaults at creation time or backfill before changing defaults.

### 23.4. Defaults Are Part of the Contract

Document, test, and migrate defaults just like any other field. A silent Jackson default is not a reliable business decision.

## 24. Presence and Updates via APIs

Consider `PATCH /profiles/P-100`:

~~~json
{"nickname":null}
~~~

Under JSON Merge Patch, this deletes `nickname`. Under a custom PATCH DTO where `null` means "no change," it means the exact opposite. Document the API contract explicitly.

### 24.1. `PUT` and `PATCH`

**`PUT` full replacement** carries the full representation per contract; missing fields risk deletion if the server replaces wholesale. **`PATCH`** conveys partial changes, yet still requires explicit merge/remove semantics, validation, and atomicity.

### 24.2. `@JsonInclude(Include.NON_NULL)` Does Not Fix Semantics

Omitting nulls during serialization can erase explicit-delete intent if downstream endpoints expect explicit `null`. Serialization annotations control formatting, not business specifications.

### 24.3. Nullability Annotations Do Not Automatically Enforce Validation

`@NotNull`, `@JsonProperty(required=true)`, Jackson constructor validation, and Bean Validation behave differently depending on library, config, and invocation path. Never assume annotations alone reject missing/`null` values across every mapper.

### 24.4. Test Presence Across Both Request and Persistence

An app may parse PATCH cleanly, only for the adapter to map `Clear` to Java `null` while an Enhanced Client ignores nulls (leaving the field undeleted), or map `Keep` to `null` (accidentally deleting it). Test end-to-end operation semantics.

## 25. When a Stored Document's Schema Is Newer Than Running Code

A document has `schemaVersion=5`, while the running service knows up to v3. Three strategies:

| Strategy | When usable | Risk |
|---|---|---|
| Fail closed | Critical writes, state machines, authorization | Can reduce availability |
| Limited read-only projection | UI needs a few stable fields | Omits newer semantic context |
| Opaque preserve + safe patch | Schema owner allows independent field edits | Still requires CAS and trust boundaries |

### 25.1. Never Silently Rewrite Back to Schema v3

If a V3 service performs full replacement from a V3 DTO, it strips V5 fields. When facing an unknown future schema, critical writes should fail with `UNSUPPORTED_SCHEMA_VERSION` or route to a compatible writer.

### 25.2. Versions Tied to Tenants or Documents

During gradual migrations, one tenant may still be on v1 while another is on v3—or documents within the same tenant may vary. Never infer record format purely from the deployed application version.

### 25.3. Feature Flags Are Insufficient While Old Writers Run Concurrently

Flipping a V3 flag on one node does not stop V1 nodes from executing full replacements. Enforce read/write compatibility and proper rollout ordering.

### 25.4. Record Unsupported Schemas Explicitly

Never retry 100 times on the same reader that cannot handle v5; it is a terminal compatibility failure for that binary. Emit dashboards/alerts and trigger canary rollback plans.

## 26. Schema Migration: Expand–Migrate–Contract

A path to replace `fullName` with `displayName`:

~~~mermaid
flowchart TD
    A["V1: fullName"] --> B["Expand readers: accept fullName/displayName"]
    B --> C["Deploy writers V2 with safe compatibility"]
    C --> D["Backfill old records in batches"]
    D --> E["Check coverage, lag, old writers"]
    E --> F["Contract: stop accepting fullName when safe"]
~~~

### 26.1. Expand Readers First

New readers understand both fields and define deterministic precedence if both exist. Never pick randomly if `fullName` and `displayName` conflict; specify the migration rule.

### 26.2. Writer Phase

While V1 still needs to read, migrations sometimes perform **controlled dual-writes to both fields on the same record** alongside version/ETag checks and a clear primary source. Never confuse dual-writing two fields in one atomic document update with dual-writing two independent databases.

### 26.3. Checkpointed Backfills

Scan via an appropriate index/range, throttle throughput, retry idempotently, and log checkpoints and metrics. Every backfill update needs CAS or guarded patching so it never overwrites concurrent user edits.

### 26.4. Validate Real Data

Do not merely count documents. Verify missing vs `null`, invalid types, timezone/currency edge cases, and unmigrated tenants.

### 26.5. Contract Only After Proof

Remove legacy fields and upcasters only once proven no readers, writers, queues, backups, or offline clients require the old format within your retention window. Retiring compatibility code too early breaks restores and replays.

### 26.6. Rollback

If V2 code rolls back after V2 already wrote new data, V1 may fail to parse it. Rollout plans need backward/forward-compatible intermediate releases or roll-forward fixes—never assume "redeploying the old binary" is automatically safe.

## 27. Backfills and Optimistic Concurrency

A migration worker reads:

~~~json
{
  "profileId": "P-100",
  "schemaVersion": 1,
  "fullName": "An",
  "entityVersion": 8
}
~~~

Before the worker writes, the user updates their name to "An Nguyen", advancing `entityVersion` to 9. If the worker replaces the whole document from snapshot version 8, the user's edit is lost.

### 27.1. Update Only While Preconditions Still Hold

~~~text
IF schemaVersion=1
   AND entityVersion=8
THEN migrate fields and advance entityVersion
ELSE re-read and re-evaluate
~~~

Do not check only `schemaVersion`; business attributes may have mutated within the same schema version.

### 27.2. Chunked Migrations

Never hold a giant transaction or lock over an entire collection. Batch by partition/tenant with throttling, checkpoints, reconciliation, and rollback plans, staying within request size and quota limits.

### 27.3. Idempotent Migrations

Each step must detect whether a record was already migrated so monetary or timestamp conversions never apply twice. Applying a `×100` v1→v2 conversion twice turns `12.5` into `125000`.

### 27.4. Do Not Turn the Read Path into an Unbounded Batch Migrator

Upcasting in memory on read is often fine, whereas auto-writing back on every read creates load spikes and write conflicts. Separate backfills give quota control, visibility, and bounded blast radius.

## 28. Event/Schema Evolution and Outboxes

A V3 database document can emit a V1 event payload:

~~~json
{
  "eventType": "ProfileUpdated",
  "eventSchemaVersion": 1,
  "aggregateId": "P-100",
  "payload": {
    "displayName": "An"
  }
}
~~~

Event schema versions do not have to match document schema versions; consumers evolve at independent speeds.

### 28.1. Which Versions Do Producers and Consumers Support?

New consumers may read older events from queues or replays, needing backward compatibility/upcasters. New producers may add fields before old consumers deploy, needing forward compatibility or rollout gates.

### 28.2. Unknown Event Enums

If `OrderStatusChanged` adds `ON_HOLD`, a V1 consumer must never treat `ON_HOLD` as `PAID` via a fallback default. Route to a DLQ/unsupported-event monitor or use an appropriate generic projection.

### 28.3. Schema Registries Do Not Replace Domain Review

A registry checks Avro/Protobuf structural compatibility rules, yet cannot prove adding an `authorizationDecision` field is safe when older consumers ignore it.

### 28.4. Event Versions and Idempotency

`eventId` must remain stable across redeliveries; `eventSchemaVersion` describes payload layout; `aggregateVersion` orders business events. Never overload a single `version` field for all three.

### 28.5. Raw CDC Payloads Can Mix Schemas

Database change streams can emit v1 and v3 documents side by side. Integration layers should deserialize version-aware and publish typed domain events with stable contracts rather than forcing every downstream consumer to understand full storage history.

## 29. Validation, Security, and Untrusted Data

### 29.1. Mass Assignment

An API receives:

~~~json
{
  "displayName": "An",
  "role": "ADMIN",
  "tenantId": "tenant-B"
}
~~~

Binding directly into a persistence document and saving lets callers alter privileged fields. Keep input DTOs and allowed-field lists separate from storage serializers, and enforce resource/tenant authorization.

### 29.2. Duplicate JSON Keys

~~~json
{"role":"USER","role":"ADMIN"}
~~~

This payload contains duplicate keys; parsers vary in picking first vs last value or rejecting. On security-sensitive APIs, enable duplicate-key detection/rejection and align parser behavior across gateways, apps, and databases to prevent parser differentials.

### 29.3. Oversized or Deeply Nested Documents

An unknown field holding a massive array or deeply nested object drives memory exhaustion. Enforce maximum body size, nesting depth, field count, and tenant quotas at boundaries.

### 29.4. Polymorphic Deserialization

Never enable unrestricted polymorphic typing for untrusted JSON. If using subtype discriminators, enforce an explicit allowlist of subtypes and validate type names against schema to prevent arbitrary class instantiation.

### 29.5. Sensitive History

Retaining raw unknown fields or legacy schema versions may preserve PII removed from current models. Apply retention, access control, backup, and erasure workflows to history and extension storage too.

### 29.6. Encryption and Schema Evolution

Changing encrypted field formats or key identifiers requires migration-aware decoders and key-rotation plans. Never log plaintext on deserialization errors, and never let clients pick security metadata.

## 30. Compatibility Testing: Versioned Fixtures

Test suites must include **raw serialized fixtures** representing real stored data—not just constructing Java objects and round-tripping through the current mapper.

~~~text
fixtures/
    profile-v1-minimal.json
    profile-v1-null-nickname.json
    profile-v2-new-field.json
    profile-v3-unknown-enum.json
    profile-invalid-version.json
    profile-invalid-type.json
~~~

### 30.1. Minimum Test Cases

| Test | Goal |
|---|---|
V1 without `schemaVersion` | Legacy default applies only if contract allows |
Missing field | Reader applies valid default / preserves presence |
Explicit `null` field | Not confused with missing |
V3 unknown field | Ignore/reject/preserve properly per boundary |
Nested unknown field | No data loss on round-trip |
Invalid type | No dangerous coercion |
Unknown enum | Fails closed or intentional fallback |
Large decimal | No precision loss or overflow |
Timestamp timezone | Exact offset/instant semantics |
Duplicate keys | Consistent parser policy |
Old-reader full replace | Does not drop newer fields accidentally |
Concurrent write/migration | CAS prevents lost updates |
Version v999 | Neither downgraded nor mutated |
Mixed-version rollout | Old/new reader–writer matrix |
CDC/event replay | Consumers read historical events accurately |
Tenant auth + unknown field | No mass assignment or privilege escalation |

### 30.2. JUnit Example Using Jackson `JsonNode`

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

class SchemaCompatibilityTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void missingAndNullAreDifferent() throws Exception {
        JsonNode missing = mapper.readTree("{}");
        JsonNode explicit = mapper.readTree("{\"nickname\":null}");

        assertNull(missing.get("nickname"));
        assertTrue(explicit.has("nickname"));
        assertTrue(explicit.get("nickname").isNull());
    }

    @Test
    void acceptsDocumentedLegacyVersion() throws Exception {
        JsonNode legacy = mapper.readTree(
            "{\"profileId\":\"P-100\",\"fullName\":\"An\"}"
        );
        assertEquals(1, SchemaVersionReader.version(legacy));
    }

    @Test
    void rejectsExplicitNullSchemaVersion() throws Exception {
        JsonNode bad = mapper.readTree("{\"schemaVersion\":null}");
        assertThrows(
            IllegalArgumentException.class,
            () -> SchemaVersionReader.version(bad)
        );
    }

    @Test
    void rejectsUnknownFutureSchemaForCriticalReader()
        throws Exception {
        JsonNode future = mapper.readTree("{\"schemaVersion\":99}");
        assertThrows(
            UnsupportedOperationException.class,
            () -> SchemaVersionReader.version(future)
        );
    }
}
~~~

`SchemaVersionReader` is the sample class from Section 15; this test skeleton illustrates intent and does not replace real adapter/SDK integration tests. Per the authoring guidelines for this lesson, **do not run JUnit or Content QA**.

### 30.3. Tests Must Not Only Round-Trip Through the Same Writer

If the current mapper ignores a field, serializing and deserializing an object produced by that same mapper will never exercise unknown fields. Use historical fixtures from old/new writers or payloads crafted with deliberate unknowns.

### 30.4. Golden Data and Migration Checks

Keep fixtures for every deployed format. Whenever upgrading serializers, run the compatibility matrix automatically and compare domain semantics—not just JSON whitespace or key order.

## 31. Java: Preserving Unknown Fields When Working with `JsonNode`

If an application must preserve the raw document while changing one field, tree copying is straightforward:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

public final class ProfileTreeEditor {
    private final ObjectMapper mapper = new ObjectMapper();

    public String updateDisplayName(String json, String newName)
        throws Exception {

        JsonNode parsed = mapper.readTree(json);
        if (!(parsed instanceof ObjectNode original)) {
            throw new IllegalArgumentException("object expected");
        }

        int version = SchemaVersionReader.version(original);
        if (version > 3) {
            throw new IllegalArgumentException("schema not supported");
        }
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("invalid displayName");
        }

        ObjectNode result = original.deepCopy();
        result.put("displayName", newName);

        // This only transforms an in-memory representation.
        // Do not save via full replace without a correct CAS contract.
        return mapper.writeValueAsString(result);
    }
}
~~~

### 31.1. This Preserves Raw Fields Conditionally

If JSON includes an unknown `contactPreferences`, copying the tree keeps it in the output. Still, **persisting the whole tree** requires ownership checks, trusted sources, size/depth validation, and conditional updates in the database.

### 31.2. Do Not Bump `schemaVersion` Just for Updating `displayName`

If a v1 document has not been upcast to v2, writing a v2 field while leaving `schemaVersion=1` creates a hybrid format. Either route through the migration pipeline or patch only fields compatible with the contract.

### 31.3. Never Overwrite After a Stale Read

Two writers can both copy a v3 tree and edit different fields. If both perform full replacements without CAS, the second wipes out the first's edit. Targeted patches or guarded updates are safer whenever sufficient.

### 31.4. Preserving Bytes Does Not Preserve Every Semantic

Serializers may reorder keys, normalize numbers, or alter timestamp formatting even when `JsonNode` retains keys. If cryptographic signatures or canonical hashes are required, enforce an explicit canonical serialization rule.

## 32. Observability and Schema Evolution Operations

| Metric / trace | Question |
|---|---|
| Documents by `schemaVersion` | How many v1/v2/v3 records remain? |
| Deserialization failures | Which version or type is failing? |
| Unknown field counts | Which producer is emitting new fields? |
| Unknown enum counts | Are unrecognized states arriving? |
| Missing required field rate | Legacy records or broken writers? |
| Upcaster latency | Is the read path slowing down? |
| Backfill progress | Which checkpoint has migration reached? |
| CAS conflicts during migration | Are concurrent writers colliding? |
| Old-version writer rate | Has the rolling deployment finished? |
| Projection/index lag | Are queries missing unbackfilled records? |
| Schema validation rejects | Did a deploy break writes? |
| Full-replace operations | Is there risk of wiping newer fields? |
| Event schema versions | Are consumers ready? |
| Quarantined records | How much data cannot be safely decoded? |

### 32.1. Never Treat Critical Unknown Fields as Metrics-Only

If an unknown field affects permissions, money, or state machines, metrics help—yet the service must **halt the unsafe operation**. Monitoring does not substitute for correctness.

### 32.2. Alert by Rate and Tenant

A tenant holding many legacy records can heat up the upcaster path; monitor error rates and p99, not just raw counts. Avoid using unbounded `entityId` values as metric labels.

### 32.3. Protect PII in Diagnostics

Logging field names, versions, and safe IDs is usually sufficient. Never dump full customer profiles or secrets when parsers fail.

### 32.4. Connect Deployment Health to Schema Health

`serviceUp=true` does not prove a service handles every document version. A canary may pass HTTP health checks yet fail on a legacy subtype; combine fixture tests with real error metrics.

## 33. Operational Workflow for a Schema Change

1. **Identify the boundary:** API request, persistence document, event, cache, or backup?
2. **Write the current schema contract:** types, nullability, optionality, defaults, ownership, version.
3. **Build a reader–writer compatibility matrix** across all supported versions.
4. **Evaluate unknown fields:** ignore, preserve, or reject per boundary.
5. **Evaluate business semantics:** new enums, currencies, consent, permissions, state transitions.
6. **Define version markers:** separate `schemaVersion`, `entityVersion`, ETag, and `eventVersion`.
7. **Build evidence-backed upcasters/defaults**, never implicit coercions.
8. **Author old/new fixtures**, covering missing, `null`, unknown, malformed, and nested fields.
9. **Separate public DTOs from persistence DTOs** where mass assignment is a risk.
10. **Prefer targeted conditional writes**; avoid full replacements by older readers.
11. **Deploy backward-compatible readers first** before writers emit the new schema.
12. **Run checkpointed backfills with CAS** when storage migration is required.
13. **Audit legacy writers**, especially rollback candidates and offline workers.
14. **Monitor version and unknown-field errors** to catch incompatible models.
15. **Contract/drop legacy fields only with proof** across backlogs, backups, and offline windows.
16. **Maintain rollback/roll-forward plans** that never strand newer data unreadable.
17. **Review privacy/retention** for legacy fields and snapshots.
18. **Test on the real SDK/backend** when absent/`null`/patch/replace semantics are product-specific.

### 33.1. Sample Schema Policy

~~~yaml
entity: Profile
storageFormat: JSON-or-BSON
currentSchemaVersion: 3

versionPolicy:
  missingSchemaMarker: "legacy-v1-only-if-verified"
  explicitNullSchemaMarker: "reject"
  futureVersion: "no-critical-writes"
  entityVersion: "separate CAS counter"

fields:
  nickname:
    missing: "use documented legacy meaning"
    null: "represents no nickname"
    patchNull: "clear under the selected PATCH contract"
  timeZone:
    missing: "no assumption unless policy defines one"
    unknownToOldReader: "preserve or forbid full replacement"

readers:
  supportedVersions: [1, 2, 3]
  upcast: "v1 -> v2 -> v3"
  publicInputUnknown: "reject"
  readOnlyProjectionUnknown: "ignore-with-telemetry"

writers:
  schemaVersion: 3
  updateMode: "targeted conditional patch"
  fullReplace: "only with compatible schema and CAS"

testing:
  historicalFixtures: "required"
  mixedVersionDeployment: "required"
  nullMissingUnknown: "required"
  concurrencyMigration: "required"
~~~

This is only a review template. Policies must be validated against real business rules, SDK versions, and production data rather than copied blindly.

## 34. Common Misconceptions

### "NoSQL has no schema, so it needs no versioning"

False. Java readers still expect field names, types, enums, and semantics. Even when not enforced by the DB engine, the schema exists.

### "Missing and `null` are the same"

False for PATCH, defaulting, validation, auditing, and business meaning.

### "Simply ignoring unknown fields gives forward compatibility"

Insufficient. Reads may pass while full replacement erases those fields, or a new field alters business semantics.

### "Jackson `ignoreUnknown` preserves new fields"

No. It only skips them during deserialization; it does not retain them for reserialization.

### "Renaming a Java field does not affect stored data"

It becomes a breaking change if the wire/storage name changes without aliases or upcasters.

### "Adding an optional field is always safe"

Only when defaults, validation, reader–writer compatibility, and ownership align; older writers can still delete it.

### "`schemaVersion` and `entityVersion` are the same"

No. They serve structural evolution and optimistic concurrency respectively.

### "A higher `schemaVersion` means the newest record"

No. A v2 record may be updated repeatedly after another v3 record was created.

### "Just map unknown enums to `ACTIVE`"

Dangerous for access control, payments, or state transitions.

### "Every JSON number can safely convert to `double`"

Conversion loses precision, especially for money and large integers.

### "`@NotNull` guarantees every parser rejects missing fields"

Not by default. Requires properly wired Bean Validation or mapper configuration.

### "`@JsonInclude(NON_NULL)` fixes all PATCH bugs"

No. It can strip explicit-`null` intent.

### "Full document replacement is always simplest"

It risks dropping unknown fields or concurrent updates. Targeted CAS patches are usually safer for partial edits.

### "With `JsonNode.deepCopy`, data loss is impossible"

Race conditions, schema semantic mismatches, reserved keys, and normalization differences still exist.

### "ETag is a schema version"

No. ETag is primarily a resource revision token per API semantics.

### "An upcaster can guess the currency of old records"

Never without evidence of units/currency; fail or consult historical sources instead.

### "Backfills can overwrite everything because it's a migration"

Migrations still race with live user writes; use CAS, checkpoints, and idempotent logic.

### "Old binaries can always be rolled back"

Not if new writers already wrote schemas that the old binary cannot understand.

### "An Avro/Protobuf registry guarantees business compatibility"

Registries check structural schema rules, not domain invariants or security semantics.

### "Unknown API properties can safely sit in an extension map"

Not without allowlists and authorization; risks mass assignment.

### "MongoDB BSON and JSON have identical types"

No. BSON has distinct native types and conversion rules.

### "A Java `null` in DynamoDB always means remove"

Cannot be assumed generally; depends on API/mapper/options and operation.

### "TTL deletes records at the exact `expiresAt` instant"

Not necessarily. Business expiration and physical cleanup are separate mechanisms.

### "Testing Java serialize–deserialize round-trips is enough"

No, because it never exercises historical raw fixtures, unknown fields, or vendor wire quirks.

## 35. Practice Exercises

### Exercise 1 — Missing vs `null`

Given three payloads `{}`, `{"nickname":null}`, and `{"nickname":"An"}`, design a `KEEP`/`CLEAR`/`SET` result type for PATCH and specify defaulting on full-document reads.

### Exercise 2 — Lost Unknown Field

A V1 Java DTO has only `name`; V2 documents add `timeZone`. Trace how a V1 read–replace deletes `timeZone`, and propose two mitigations (targeted patch/CAS or schema-aware preservation).

### Exercise 3 — Strict vs Lenient

Design unknown-field policies for a User creation API, a read-only search projection, a database updater, and an event consumer. Justify each for security and correctness.

### Exercise 4 — Schema vs Entity Version

A document has `schemaVersion=3`, `entityVersion=42`, and `eventSequence=100`. Explain each field's purpose. Why shouldn't `schemaVersion` act as a CAS token?

### Exercise 5 — Compatibility Matrix

V1 `{name}`, V2 `{name, timeZone?}`. Check backward/forward read compatibility, then explain why a V1 full replacement still breaks V2.

### Exercise 6 — Renaming a Field

Migrate `fullName` to `displayName` during a rolling deployment. Design dual readers, writer rollout, backfill migration, conflict resolution, and field retirement.

### Exercise 7 — JSON `null` and Merge Patch

Compare `PUT`, RFC 7396 Merge Patch, and RFC 6902 JSON Patch when deleting `nickname`; show how each represents the operation and when to use CAS.

### Exercise 8 — Java `JsonNode`

Write a method distinguishing missing `age`, JSON `null`, valid integer, and invalid string type without calling `asInt()` before type/range checks.

### Exercise 9 — Jackson `ignoreUnknown`

A class uses `@JsonIgnoreProperties(ignoreUnknown=true)`. It reads JSON containing an unknown `loyaltyTier`. Explain what state is lost on deserialization and why a round-trip deletes the field.

### Exercise 10 — Extension Maps

Design `@JsonAnySetter` to preserve unknown properties from trusted storage while rejecting reserved keys, excessive field counts, or public input tampering.

### Exercise 11 — New Enum Value

`AccountState` adds `SUSPENDED`. An older reader knows only `ACTIVE`/`CLOSED`. Compare strict rejection, `UNKNOWN` fallback, and defaulting to `ACTIVE`; pick a policy for authorization.

### Exercise 12 — Decimal Conversion

A document stores amount `120.50` and currency. Propose a Java `Money` type, JSON/BSON mapping, and precision/rounding tests when converting to minor units.

### Exercise 13 — Timezones

V1 stores `"createdAt":"2026-11-14 08:00"` without an offset; V2 uses ISO `Instant`. Can it be converted accurately? List the context required before migrating.

### Exercise 14 — `SchemaVersion` Validation

A reader supports v1–v3. Classify missing marker, explicit `null`, `"schemaVersion":"3"`, and values `0`, `3`, `99`; state which must be rejected.

### Exercise 15 — Upcaster

Write a Java upcaster from v1 `fullName` → v2 `displayName` without mutating input and with a version guard. Design tests for missing `fullName`, both fields present, and empty strings.

### Exercise 16 — Backfill Race

A worker reads `entityVersion=8`, and a user writes version `9` before the worker migrates. Write conditional-update/retry pseudocode preventing loss of the user edit.

### Exercise 17 — Nested Unknowns

A V1 DTO knows `address.city`; V2 adds `address.geocode`. Explain why a top-level extension map alone fails when the nested DTO drops unknown child fields.

### Exercise 18 — DynamoDB Mapping

Explain differences among absent attributes, `NULL`, `PutItem`, and `UpdateItem`. Design tests for nullable Java fields going through the Enhanced Client.

### Exercise 19 — MongoDB Codecs

A service uses Jackson annotations while persisting through the MongoDB POJO codec. What must be verified so field names, `ObjectId`, `Decimal128`, `Date`, and unknown fields do not shift unexpectedly?

### Exercise 20 — Cassandra CQL

Distinguish "not binding / `UNSET` a column" from "writing `NULL` / deleting a column" in the driver API. Why can't a plain nullable DTO express both intents?

### Exercise 21 — Redis JSON

A service stores an entire object as a JSON string in Redis and runs `GET`–deserialize–`SET` to update `nickname`. Identify lost-update and unknown-field risks, and propose an atomic/version-aware alternative.

### Exercise 22 — Protobuf

A message drops field number `3` and later reuses `3` with a different meaning. Why is this dangerous? Propose `reserved` and field-presence policies.

### Exercise 23 — Avro

A V2 reader adds a field with a default to read V1 writers. Explain backward compatibility under schema resolution and which business defaults should not be guessed.

### Exercise 24 — Event Versions

An event has `eventSchemaVersion=2` and `aggregateVersion=87`; the database document has `schemaVersion=4`. Distinguish all three and design a replay consumer reading V1 events.

### Exercise 25 — Rollback

During a rolling deployment, V2 writers already wrote a new schema. Analyze why rolling back to the V1 binary can fail or strip newer fields. Propose a rollout using compatible readers/writers and feature gates.

### Exercise 26 — Security

An API allows unknown field `role=ADMIN` into an extension map and persists it directly to the database. Identify the mass-assignment vulnerability and design input allowlists/ownership checks.

### Exercise 27 — Test Fixtures

Assemble a raw JSON/BSON fixture suite for missing, `null`, unknown, invalid type, future schema, decimal precision, new enum, and nested unknown fields. Why is serializing and deserializing only current Java objects insufficient?

### Exercise 28 — Multi-Tenant Migration

Tenant A has 5 million v1 documents while Tenant B is already on v3. Design a bucketed backfill with rate limiting, checkpoints, CAS conflict handling, rollback, and metrics.

### Exercise 29 — Schema Contract Review

Write a `schema-policy.yml` for `Profile` specifying version markers, `null`/missing semantics, unknown policies across input/storage/events, writer behavior, migration horizon, and test evidence.

### Exercise 30 — Comprehensive Scenario

A V1 Java service reads a V3 document containing `fraudHold=true`, maps an unknown enum to `ACTIVE`, and performs a full document replacement when updating `displayName`. Identify every simultaneous failure: future-schema ignorance, unsafe security default, unknown-field loss, concurrency race, and rollback hazard. Design a safer read/write path.

---

**Conclusion:** Serialization in Java is not merely turning objects into JSON or BSON; it is a **living data contract spanning code versions, replicas, and deployments**. Distinguish **missing fields**, **`null` fields**, **valued fields**, and **unknown fields**—never letting mapper defaults decide business semantics silently. `schemaVersion` governs structural evolution, while `entityVersion`/ETag governs concurrent writes and `eventSequence` orders events. To upgrade safely, design **backward/forward compatibility**, version-aware readers/upcasters, strict public ingress, controlled tolerant persistence reads, targeted conditional updates, and checkpointed migrations. **Being able to read a newer document does not prove an older writer can save it back without data loss.** Historical fixtures, real-adapter tests, schema-version observability, and rollback plans are essential to prevent silent corruption as NoSQL and Java evolve together.
