# Compatible Reads When Adding, Renaming, or Changing Field Types in Spring Data Couchbase

## 1. Context: JSON Has No Rigid Schema, Yet Readers Still Have a Data Contract

A training platform using **Spring Data Couchbase** stores millions of learner documents. Across multiple releases, documents in the same bucket/scope/collection can carry different structures:

**Legacy shape (v1)** — name and progress in the old format:

```json
{
  "documentType": "learner",
  "tenantId": "acme",
  "learnerId": "learner-17",
  "name": "Minh Anh",
  "progressPercent": "75",
  "active": true
}
```

**New shape (v2)** — renamed field, changed type, and added preference:

```json
{
  "documentType": "learner",
  "schemaVersion": 2,
  "tenantId": "acme",
  "learnerId": "learner-17",
  "profile": {
    "displayName": "Minh Anh"
  },
  "progressPercent": 75,
  "preferences": {
    "emailUpdates": false
  },
  "active": true
}
```

Three changes happen simultaneously:

1. **Adding a field:** `preferences.emailUpdates` may be absent from older documents.
2. **Renaming/relocating:** `name` becomes `profile.displayName`.
3. **Changing type:** `progressPercent` changes from numeric string `"75"` to JSON integer `75`.

Couchbase does not force every JSON document in a collection to change shape at the same time. That is why the application must know how to **correctly read both old and new data** during upgrades. If you simply edit the Java class and deploy, typical failures occur:

- New readers display an empty name because older documents lack `profile`.
- Converters expect `progressPercent` as `Integer`, while old data still stores a `String`.
- A primitive `boolean` defaults to `false`, preventing code from distinguishing an explicit false from an absent field.
- Readers fall back to `name` even when a v2 document intentionally cleared `displayName`.
- An API succeeds in reading via fallback, yet saving the entity back drops unmapped fields.
- Older writers write the v1 structure back onto v2 documents during a rolling deployment.

**Compatible reading** means identifying the format of incoming data, transforming permitted shapes into a **canonical read model**, preserving business meaning, and rejecting data that cannot be safely interpreted.

> **Key takeaway:** a tolerant reader is not a reader that “guesses some value.” When structure is missing, conflicting, or mistyped, you must have a transparent policy: valid defaults, conditional fallbacks, explicit errors, or data quarantine.

This lesson belongs to the **Evolution and Migration** chapter of the `SPRING_DATA_COUCHBASE` module: building Couchbase access layers with document mapping, repositories, `CouchbaseTemplate`, SQL++, buckets/scopes/collections, indexes, TTL, CAS, transactions, and Reactive APIs.

### Objectives

After this lesson, you will be able to design readers supporting v1/v2, distinguish MISSING from NULL, add fields safely, resolve renames and dual-field drift, normalize type-changed data without losing meaning; choose between SDK JSON adapters, Spring Data converters/projections, and SQL++ for each purpose; plan rolling rollouts, write contract tests, and protect write paths with CAS.

## 2. How Compatible Reads Differ From Rewriting Documents via Migration

You must distinguish two actions:

**Read-time normalization (upcast):**

```text
v1 or v2 JSON in Couchbase
           |
           v
  Compatibility reader
           |
           v
  Canonical v2 LearnerReadModel
           |
           v
   API / read-only domain
```

This step **only transforms in memory**. The document in Couchbase may remain v1; CAS, expiry, and stored content are not altered by a read.

**Persistent migration:**

```text
GET JSON + CAS -> convert to v2 -> REPLACE with CAS -> store v2 JSON
```

This step is an actual mutation, can encounter conflicts, affects TTL, and must be coordinated. A compatible reader keeps the application working **before and during** migration; it does not automatically replace backfill work.

| Property | Compatible reader | Persistent migration |
| --- | --- | --- |
| Modifies JSON in Couchbase? | No | Yes |
| Changes CAS? | Not just from reading | Yes when mutation succeeds |
| Needs write conflict handling? | No in read-only step | Yes |
| Needs TTL/preserve-expiry policy? | No in read-only step | Yes |
| Can accept multiple versions in parallel? | Yes | Depends on phase |
| Handles mistyped future documents? | Must detect/reject intentionally | Must never blindly downgrade |
| Eliminates all legacy docs? | No | Can, with sufficient backfill |

Doing **GET followed by automatic save inside a converter** is an anti-pattern: read operations unexpectedly become mutations, increasing latency, changing CAS, and risking retry storms.

## 3. Distinguishing `schemaVersion` From CAS, `@Version`, and API Version

A document may contain:

```json
{
  "schemaVersion": 2,
  "progressPercent": 75
}
```

The `schemaVersion` field belongs to the **application's JSON contract**: it indicates which structural layout should be used to interpret fields.

Couchbase also maintains CAS metadata; in Spring Data:

```java
import org.springframework.data.annotation.Version;

@Version
private Long casVersion;
```

CAS checks whether the document changed between read and write. It does not increment sequentially by schema version number, and it is not a timestamp.

| Version | Managed by | Used for |
| --- | --- | --- |
| `schemaVersion` | Application/migration | Selecting v1, v2... readers/transformers |
| CAS, mapped via `@Version` | Couchbase/Spring Data | Preventing stale writes |
| API version | HTTP/client contract | Defining request/response payloads |
| Application release | Deployment process | Indicating which schemas a binary supports |
| Domain revision | Business logic | Tracking policy approval revisions if needed |

A v1 document can be updated hundreds of times and remain v1. Conversely, a v1 → v2 migration changes CAS, yet you cannot infer `schemaVersion` from a CAS value.

**Do not write:**

```java
@Version
private Long schemaVersion; // Wrong: treated as CAS version metadata.
```

Define two separate fields if you need to both write and read across multiple schemas.

## 4. MISSING, NULL, Wrong Type, and Defaults: Four Different Situations

In Couchbase JSON/SQL++, a field can be:

- **MISSING:** the field is absent from the JSON.
- **NULL:** the field is present with JSON value `null`.
- **Correct type, valid value:** e.g., `false`, `0`, `""`, or an object.
- **Wrong type/invalid value:** e.g., `"yes"` when a boolean is expected, `150` when progress percentage must be 0–100.

Examples:

```json
{"documentType":"learner"}
```

```json
{"documentType":"learner","preferences":null}
```

```json
{"documentType":"learner","preferences":{"emailUpdates":false}}
```

```json
{"documentType":"learner","preferences":{"emailUpdates":"false"}}
```

Never collapse all four into the same outcome without considering business meaning.

### 4.1. Per-Field Policy Table

| Field | MISSING | NULL | Wrong type | Valid value |
| --- | --- | --- | --- | --- |
| `name` on v1 | Reject/quarantine if required | Reject | Reject | Non-empty string |
| `profile.displayName` on v2 | Reject if required | Reject | Reject | Non-empty string |
| `progressPercent` | Can be treated as *unknown*, not 0 | *Unknown* per policy | Reject | Integer 0–100 |
| `preferences.emailUpdates` | Default `false` **if policy approved** | Reject or separate policy | Reject | Boolean |
| `schemaVersion` | Possibly legacy v1 **if proven** | Do not equate with MISSING | Reject | Supported version |

A value `progressPercent=0` means the learner has completed no lessons; an absent `progressPercent` may mean the old system did not track it yet. Using a nullable `Integer` in the read model preserves that distinction.

For privacy/marketing fields, **never default opt-in to true**. Using `false` in this lesson is an illustrative policy chosen to avoid silently granting marketing consent; real systems must still comply with valid consent records and applicable regulations.

### 4.2. SQL++ Only Aids Interpretation; It Does Not Repair Data

Example showing fallback values when a field is MISSING:

```sql
SELECT l.learnerId,
       IFMISSING(l.preferences.emailUpdates, FALSE) AS emailUpdates
FROM `learning`.`training`.`learners` AS l
WHERE l.documentType = "learner";
```

`IFMISSING` applies the fallback only when the expression is MISSING; it does not treat NULL as MISSING. If business rules treat both as absent, consider `IFMISSINGORNULL`, recognizing that it is a **contract decision**, not a default “data repair” mechanism.

**The SQL++ functions above only produce a read projection; they do not backfill documents or change CAS.** SQL++ queries must also account for mistyped fields, nested paths, or future versions according to real requirements.

## 5. Adding a Field: Expand First, Tighten Later

Suppose you want to add:

```json
"preferences": {
  "emailUpdates": false
}
```

Do not immediately require every document to contain `preferences.emailUpdates` in new code. Instead:

1. Define exact value semantics for MISSING, NULL, and wrong types.
2. Deploy readers that accept old documents and apply allowed fallbacks.
3. Switch new writers to emit the field explicitly.
4. Measure how many documents still lack the field.
5. Perform a conditional backfill if queries/indexes or new rules require the field to be present.
6. Only afterward enforce the field as required in storage/validation.

### 5.1. Java Wrappers Prevent Confusing MISSING With false

If a Spring Data model uses:

```java
private boolean emailUpdates;
```

then the object receives `false` via Java's default value even when the JSON omits the field. When you need to distinguish data origin, use:

```java
private Boolean emailUpdates;
```

and perform normalization at the **adapter/domain boundary**, instead of scattering defaults across every getter and setter.

If you only need the effective value for display and policy permits MISSING→false, a primitive `boolean` in a normalized *read model* is fine. However, it must not be used to claim the field exists in the database.

### 5.2. Never Let a Read Default Become a Write Default

Suppose a v1 document omits `emailUpdates`, and the reader returns `false` to the API. If a controller updates the name and saves back a new entity constructed from the read model, the database may silently gain `emailUpdates=false` while losing other unmapped fields.

An **effective-value view** is not a **full persistence snapshot**. To write, load the full document + CAS and apply an explicit command, or run a dedicated migration workflow.

## 6. Renaming or Moving a Field: Source Precedence Rules Are Required

A change that looks straightforward in Java can corrupt data:

```text
v1: name = "Minh Anh"
v2: profile.displayName = "Minh Anh"
```

Do not simply write:

```java
return profile != null ? profile.getDisplayName() : name;
```

because:

- `profile` may exist while `displayName` is MISSING or NULL.
- During dual-write, both `name` and `profile.displayName` can coexist with different values.
- A v1 writer might update `name` after a v2 writer updated `profile.displayName`.
- A v2 document that intentionally cleared `displayName` must not silently recover a stale `name`.
- A future v3 version might use a different field and must not be arbitrarily interpreted by a v2 reader.

### 6.1. Source of Truth by Version

A testable policy:

| Version | Authoritative field | Other field if present | When the two fields conflict |
| --- | --- | --- | --- |
| v1/legacy | `name` | `profile.displayName` is a compatibility copy | Report drift/quarantine or reconcile per rule |
| v2 | `profile.displayName` | `name` is only a legacy mirror if present | Report drift, or use v2 source and alert per policy |
| Unknown v3 | Do not guess | Do not read/write blindly | Reject or read-only per contract |

For high-value data, **report drift instead of silently picking one field**. If availability demands prioritizing one, document the rule clearly, measure fallback counts, and define when the fallback will be retired.

### 6.2. Dual-Read vs. Dual-Write

**Dual-read:** the reader accepts both `name` and `profile.displayName` per contract.

**Dual-write:** the writer updates both fields to serve both old and new applications. Dual-write within **a single document** can be performed in one atomic mutation; dual-write across **two documents/collections** requires transactions or separate reconciliation.

**Dual-write is strictly a transitional strategy.** It can create drift if an older writer updates `name` without updating `profile`. Establish an authoritative writer and a clear cutover time.

### 6.3. When Can the Old Field Be Removed?

Only when every active reader and writer—including batch jobs, consumers, offline clients, and rollback targets—no longer depends on legacy `name`. A new API displaying `profile` successfully does not mean you can delete the old field immediately.

## 7. Changing Types: Conversions Must Preserve Meaning

Converting `progressPercent` from string `"75"` to JSON number `75` looks trivial, yet you must handle:

```text
"75"    -> 75     (valid under v1)
"075"   -> ?      (should normalization allow leading zeros?)
"75.5"  -> ?      (should it round?)
"75%"   -> ?      (is the % sign supported?)
""      -> ?      (missing or invalid?)
" 75 "  -> ?      (should whitespace be trimmed?)
-1      -> ?      (out of range)
101     -> ?      (out of range)
null    -> ?      (unknown or invalid?)
```

A strict policy:

- v1: accept **canonical integer decimal strings** from `"0"` to `"100"`, with no `%` sign, whitespace, leading zeros, or decimal fraction.
- v2: accept **JSON numbers representing integers** 0–100; reject strings.
- MISSING/NULL: return `null` in the read model if business logic distinguishes *unknown* from 0.
- Wrong type/out of range: return a typed/coded error; never silently coerce or clamp.

This policy is an **illustrative design example**; a real legacy dataset might require supporting additional forms previously allowed by the system. Profile your data before finalizing parsing rules.

### 7.1. Avoid Lossy Conversions

- Do not call `Integer.parseInt` and clamp 101 down to 100 without a business rule.
- Do not take a `double` and silently round `75.5` to 76.
- Do not call `toString()` to accept booleans or objects as numeric progress.
- For money, never use `double` to convert amounts; specify currency units (VND, cents, etc.) and use integer minor units or `BigDecimal` with an explicit scale.
- For timestamps, confirm timezone and unit (milliseconds vs. seconds) before converting types.
- For IDs, never convert to numbers if leading zeros or precision could be lost.

Changing a type is **changing data semantics**, not merely changing a Java type annotation.

## 8. Designing an Immutable Canonical Read Model

To avoid scattering `if (schemaVersion == 1)` branches across domain logic, define a shared read model:

```java
public record LearnerReadModel(
        String tenantId,
        String learnerId,
        String displayName,
        Integer progressPercent,  // null denotes unknown per policy.
        boolean emailUpdates,     // normalized effective value.
        boolean active,
        int sourceSchemaVersion
) {}
```

This model **is not an entity for `repository.save`**. It represents data for reading and does not necessarily carry all original fields, CAS, type discriminator, unknown fields, or expiry.

A dedicated adapter handles:

```mermaid
flowchart TD
    A["KV GET / repository / query"] --> B["Check documentType + schemaVersion"]
    B --> C{"Supported version?"}
    C -->|v1| D["Read name, progress string"]
    C -->|v2| E["Read profile.displayName, progress number"]
    C -->|No| F["Unsupported schema; do not downgrade"]
    D --> G["Validate and normalize"]
    E --> G
    G --> H["Canonical LearnerReadModel"]
    G -->|Wrong type/drift| I["Structured error / quarantine"]
```

**Placing compatibility logic at one stable boundary** is far easier to test than giving every controller, query, or template its own fallback behavior.

## 9. Java SDK `JsonObject`: Controlled Reading of Mixed Data

The Couchbase Java SDK lets you inspect JSON objects directly. The example below uses **type inspection on JSON values** instead of expecting a Java mapper to handle every format automatically.

### 9.1. Error Type for Incompatible Data

```java
public final class IncompatibleLearnerDocument
        extends RuntimeException {

    public IncompatibleLearnerDocument(String reason) {
        super(reason);
    }
}
```

In production, attach error codes and correlation IDs; never include raw documents containing PII in exceptions or HTTP responses.

### 9.2. Separating Parsing Policies Into Clear Functions

```java
import com.couchbase.client.java.json.JsonObject;

public final class LearnerCompatibilityReader {
    private LearnerCompatibilityReader() {}

    public static LearnerReadModel normalize(JsonObject doc) {
        if (!"learner".equals(doc.get("documentType"))) {
            throw new IncompatibleLearnerDocument(
                "Document is not a learner");
        }

        int version = readVersion(doc);
        String name = readName(doc, version);
        Integer progress = readProgress(doc, version);
        boolean emailUpdates = readEmailPreference(doc);
        boolean active = requireBoolean(doc, "active");

        return new LearnerReadModel(
            requireString(doc, "tenantId"),
            requireString(doc, "learnerId"),
            name,
            progress,
            emailUpdates,
            active,
            version);
    }

    private static int readVersion(JsonObject doc) {
        if (!doc.containsKey("schemaVersion")) {
            // Valid only if this collection/type defines MISSING = v1.
            return 1;
        }

        Object raw = doc.get("schemaVersion");
        // Accept only 1 or 2 as a JSON number; do not coerce Strings.
        if (raw instanceof Number n) {
            if (n.doubleValue() == 1d) return 1;
            if (n.doubleValue() == 2d) return 2;
        }

        throw new IncompatibleLearnerDocument(
            "Unsupported or mistyped schemaVersion");
    }

    private static String readName(JsonObject doc, int version) {
        String legacy = optionalString(doc, "name");

        JsonObject profile = optionalObject(doc, "profile");
        String modern = profile == null
            ? null
            : optionalString(profile, "displayName");

        String authoritative = version == 1 ? legacy : modern;
        String other = version == 1 ? modern : legacy;

        if (authoritative == null || authoritative.isBlank()) {
            throw new IncompatibleLearnerDocument(
                "Missing required name in schema v" + version);
        }

        if (other != null && !other.equals(authoritative)) {
            // During rollout, controlled reconciliation may be chosen.
            throw new IncompatibleLearnerDocument(
                "Drift between legacy name and new name");
        }

        return authoritative;
    }

    private static Integer readProgress(JsonObject doc, int version) {
        if (!doc.containsKey("progressPercent") ||
            doc.get("progressPercent") == null) {
            return null; // Unknown; do not silently default to 0.
        }

        Object raw = doc.get("progressPercent");

        if (version == 1) {
            if (!(raw instanceof String s) ||
                !s.matches("0|[1-9][0-9]?|100")) {
                throw new IncompatibleLearnerDocument(
                    "v1 progressPercent must be an integer string 0-100");
            }
            return Integer.parseInt(s);
        }

        if (!(raw instanceof Number n)) {
            throw new IncompatibleLearnerDocument(
                "v2 progressPercent must be a JSON number");
        }

        double value = n.doubleValue();
        if (!Double.isFinite(value) ||
            value < 0 || value > 100 || value != Math.rint(value)) {
            throw new IncompatibleLearnerDocument(
                "v2 progressPercent must be an integer 0-100");
        }

        return (int) value;
    }

    private static boolean readEmailPreference(JsonObject doc) {
        if (!doc.containsKey("preferences")) {
            return false; // Absent default per illustrative policy.
        }

        JsonObject preferences = requireObject(doc, "preferences");

        if (!preferences.containsKey("emailUpdates")) {
            return false;
        }

        Object raw = preferences.get("emailUpdates");
        if (!(raw instanceof Boolean value)) {
            throw new IncompatibleLearnerDocument(
                "emailUpdates must be a boolean; null is not accepted");
        }

        return value;
    }

    private static boolean requireBoolean(JsonObject doc, String field) {
        Object raw = doc.get(field);
        if (raw instanceof Boolean value) return value;

        throw new IncompatibleLearnerDocument(
            "Missing or mistyped boolean: " + field);
    }

    private static String requireString(JsonObject doc, String field) {
        Object raw = doc.get(field);
        if (raw instanceof String s && !s.isBlank()) return s;

        throw new IncompatibleLearnerDocument(
            "Missing or mistyped string: " + field);
    }

    private static String optionalString(JsonObject doc, String field) {
        if (!doc.containsKey(field)) return null;

        Object raw = doc.get(field);
        if (raw == null) return null;
        if (raw instanceof String s) return s;

        throw new IncompatibleLearnerDocument(
            "Mistyped string: " + field);
    }

    private static JsonObject optionalObject(JsonObject doc, String field) {
        if (!doc.containsKey(field)) return null;

        Object raw = doc.get(field);
        if (raw == null) return null;
        if (raw instanceof JsonObject object) return object;

        throw new IncompatibleLearnerDocument(
            "Mistyped object: " + field);
    }

    private static JsonObject requireObject(JsonObject doc, String field) {
        JsonObject result = optionalObject(doc, field);
        if (result != null) return result;

        throw new IncompatibleLearnerDocument(
            "Missing required object: " + field);
    }
}
```

This snippet targets **Java 17+** (records, pattern matching for `instanceof`), using Couchbase SDK `JsonObject` and the fixed data policy defined in this lesson. It is written to **fail fast** on future schemas, name drift, or invalid types.

### 9.3. Reviewing the Decisions in the Code

- `schemaVersion` **MISSING** is treated as v1 **only because the example contract specifies it**. `schemaVersion: null` is rejected rather than silently treated as v1.
- `v1.progressPercent` accepts only canonical strings; `v2.progressPercent` accepts only integer numbers. This catches writers using the wrong format.
- v2 `profile.displayName` is authoritative; if legacy `name` is present, it must match or enter drift handling.
- MISSING `emailUpdates` evaluates to `false`; explicit NULL or `"false"` is rejected.
- MISSING or NULL `progressPercent` evaluates to **unknown**, never defaulting to 0.
- Normalization returns only a read model; it **does not write to Couchbase, nor alter CAS or expiry**.
- If the legacy dataset uses other progress formats, update the policy via data profiling and testing; never make the parser blindly permissive.

## 10. Which Approach Should You Choose With Spring Data Mapping?

Spring Data Couchbase provides document mapping and Repositories, yet a Java `Integer` field does not automatically convert arbitrary legacy JSON strings into integers according to complex business rules. You can choose among these approaches depending on needs:

| Approach | Best suited when | Watch out for |
| --- | --- | --- |
| Single-schema repository entity | Data is uniform or changes are purely additive | Readers may fail on old renames/types |
| Custom reading converter at the mapping boundary | You want one entity/domain type from old/new JSON | Verify ID, CAS, discriminator, unknown fields, and write converters |
| SDK KV reading `JsonObject` → compatibility reader → view | You need strict control over malformed data, renames, complex type conversion | Do not pass partial views to `repository.save` |
| SQL++ projection for read-only search/reports | Only a few display fields are needed | Queries do not replace write converters |

When you need both mixed-schema reads and updates, a safe pattern is **fetching the full document + CAS via KV**, normalizing into a domain/read model, while retaining the **raw body** for conditional mutations; never serialize a partial read model back as the whole document.

### 10.1. Versioned Entity for Normalized Data

Example of a v2 entity once backfill nears completion:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class LearnerDocument {
    @Id
    private String id;

    @Version
    private Long casVersion;

    private Integer schemaVersion;
    private String documentType;
    private String tenantId;
    private String learnerId;
    private Profile profile;
    private Integer progressPercent;
    private Preferences preferences;
    private Boolean active;

    protected LearnerDocument() {}

    public String getId() { return id; }
    public Long getCasVersion() { return casVersion; }

    public record Profile(String displayName) {}
    public record Preferences(Boolean emailUpdates) {}
}
```

This model maps the v2 format; if a v1 document only has `name` and a string progress value, **do not assume** default JSON-to-class mapping will automatically relocate fields or convert types properly.

`casVersion` holds CAS metadata when mapping supports it. `schemaVersion` is separate JSON data. A misconfigured converter can return an entity with all business fields populated while dropping CAS or ID, silently disabling optimistic locking on updates.

### 10.2. Entity Queries Differ From Projection DTOs

A custom `@Query` may select only fields needed for display; that result works as a screen projection, but must not be treated as a full entity to save.

If a query returns an entity intended for updates, ensure Spring Data populates ID/CAS metadata per your exact dependency mechanism—for instance, supported entity selection such as `#{#n1ql.selectEntity}`—and verify in tests that `@Id`/`@Version` are loaded.

**Never attach a fresh CAS onto an entity built from a partial projection**: the server may accept the write while wiping out every field omitted by the projection.

## 11. SDK Adapter: Keep ID and CAS Separate From the Read Model

A reader returns a normalized `LearnerReadModel`, yet this model **is insufficient to update the full document**: it lacks unknown fields, type metadata, expiry, and write-version details.

If the service needs to perform updates, hold snapshot metadata separately without turning the read model into a persistence entity.

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;

public record LearnerSnapshot(
    String documentId,
    long cas,
    LearnerReadModel view
) {}

public final class LearnerReadService {
    private final Collection learners;

    public LearnerReadService(Collection learners) {
        this.learners = learners;
    }

    public LearnerSnapshot findById(
            String authorizedDocumentId,
            String trustedTenantId) {

        GetResult observed = learners.get(authorizedDocumentId);
        LearnerReadModel view =
            LearnerCompatibilityReader.normalize(
                observed.contentAsObject());

        if (!trustedTenantId.equals(view.tenantId())) {
            throw new SecurityException(
                "Not authorized to view another tenant's document");
        }

        return new LearnerSnapshot(
            authorizedDocumentId,
            observed.cas(),
            view);
    }
}
```

Notes:

- The document ID must be constructed from or validated against an authenticated tenant. An unauthorized caller must not be able to read data simply by guessing an ID.
- CAS is document metadata at GET time, not `schemaVersion`.
- `LearnerReadModel` is for reading; it does not preserve all unknown fields.
- To update, fetch the current raw body/CAS or use a write adapter that preserves full data and versioning.
- Pass 64-bit CAS values over HTTP as **opaque string tokens**, not JavaScript numbers.

### 11.1. Anti-Pattern: Saving a View as a Complete Entity

```java
LearnerSnapshot snapshot = readService.findById(id, tenant);

// Bad pseudocode: the DTO is a display view missing metadata and fields.
LearnerDocument reconstructed =
    mapViewToPersistenceEntity(snapshot.view());

repository.save(reconstructed);
```

`mapViewToPersistenceEntity` is undefined here and only illustrates a design flaw. The reconstructed entity may lack CAS and drop fields absent from the view. Attaching the latest CAS onto a partial body still **does not turn a partial body into a full snapshot**.

## 12. Compatible SQL++ Projections for Lists or Reports

A query can project display names across both formats:

```sql
SELECT
    META(l).id AS documentId,
    l.learnerId,
    CASE
        WHEN l.schemaVersion = 2 THEN l.profile.displayName
        ELSE l.name
    END AS displayName,
    IFMISSING(l.preferences.emailUpdates, FALSE) AS emailUpdates
FROM `learning`.`training`.`learners` AS l
WHERE l.tenantId = $tenantId
  AND l.documentType = "learner"
  AND (
      l.schemaVersion IS MISSING
      OR l.schemaVersion IN [1, 2]
  );
```

**Scope:** this query is a **read-only projection** over an inventoried dataset. The ELSE branch applies only to legacy/v1 because the WHERE clause constrains versions. This query does not check dual-name drift, progress types, or explicit NULL `emailUpdates` the way the Java adapter does. Never treat these rows as full persistence entities to save.

`$tenantId` must be bound as a query parameter from an authorized tenant. Keyspaces must come from configuration/allowlists; never concatenate client-supplied bucket/scope/collection names directly.

### 12.1. Why Can Unconditional `COALESCE`/`IFMISSINGORNULL` Be Dangerous?

```sql
SELECT IFMISSINGORNULL(l.profile.displayName, l.name)
       AS displayName
FROM `learning`.`training`.`learners` AS l;
```

This expression is convenient for UI, yet it:

1. Cannot tell whether the authoritative source is v1 or v2.
2. Can mask malformed v2 documents by falling back to the old name.
3. Does not detect when the two fields disagree.
4. Does not block future schemaVersions.
5. Conflates NULL with MISSING even when business logic distinguishes them.

If you adopt such a fallback to prioritize availability, document it explicitly as **temporary compatibility behavior**, track fallback/drift metrics, and set a retirement plan.

### 12.2. Queries Do Not Lock Documents for Updates

SQL++ results are only an **observed snapshot**. Another writer can modify the body right after SELECT. When updating:

```text
SQL++ finds candidate IDs
    -> KV GET full body + CAS
    -> compatibility reader + business validation
    -> CAS mutation if writing is needed
```

Scan consistency options such as `REQUEST_PLUS` satisfy specific index-visibility needs, but **do not lock documents after SELECT**, do not prevent stale writes, and do not replace transactions.

### 12.3. Indexes for Old and New Fields

When queries move from `name` to `profile.displayName`:

- Which index does the old query use?
- Does the new index cover nested fields and v2 predicates?
- Are documents with MISSING fields excluded by index selection?
- Are two indexes or query branches needed during transition?
- Has the new index finished building before enabling the new query?
- What do `EXPLAIN` and latency look like on a mixed-schema dataset?

Do not drop legacy indexes just because the new UI works; reporting pipelines and legacy batch jobs may still rely on them.

## 13. Spring Data Repository and `CouchbaseTemplate` With Mixed Schemas

A v2 repository entity is straightforward once data is uniform:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface LearnerRepository
        extends CouchbaseRepository<LearnerDocument, String> {
}
```

However, mixed v1/v2 data imposes three requirements:

1. **Mapping:** are old/new fields properly mapped to the domain/view?
2. **Metadata:** do entities read for update carry the real ID and CAS?
3. **Preservation:** does saving preserve fields absent from converters or projections?

Do not assume adding `@Field` to a new property automatically migrates legacy documents or converts types per business rules.

### 13.1. Mapping Annotations Do Not Replace a Version-Aware Reader

An annotation mapping a JSON name to a Java property cannot express:

```text
v1 -> name, string progress
v2 -> profile.displayName, numeric progress
both name and profile present but differing -> drift
missing preference -> false per policy
future schema -> reject
```

You can implement custom reading converters using Spring Data Couchbase APIs, provided you verify the exact signatures, conversion context, ID/CAS metadata, type discriminator, and write-back behavior on your actual dependency version.

### 13.2. Template Is a Mapping Layer, Yet Not All APIs Behave Identically

A Template operation reading an entity may pass through converters, whereas an application-written custom query/projection returns only selected fields. A Template entity save on a versioned entity may enforce `@Version`, whereas fluent upserts or custom SQL++ UPDATEs do not automatically inherit class-level CAS checks.

| Read path | Usable for compatible reads? | What to verify |
| --- | --- | --- |
| Repository `findById` | Yes with supporting converter | Correct ID/CAS and schema/type |
| Template entity read | Yes with supporting converter | Scope, collection, mapping |
| Repository custom `@Query` returning entity | Conditionally | SELECT includes full body + metadata |
| SQL++ projection DTO | Yes, read-only | No whole-document save |
| SDK KV GET + compatibility reader | Yes | Keep raw body/CAS separate for writes |
| Reactive SDK GET | Yes | Do not trigger mutations on read |

### 13.3. Entity Queries vs. Projection Queries

Spring Data Couchbase provides entity-selection constructs such as `#{#n1ql.selectEntity}` in supporting versions. For custom queries returning entities to update, test that:

- `@Id` holds the exact document key.
- `@Version` holds CAS and is non-null.
- Full body and type mapping are complete.
- The query does not SELECT only partial fields.
- A stale entity is rejected after another writer modifies the document.

**A query executing without errors does not prove subsequent saves enforce optimistic locking.**

## 14. Writing After Reading: Never Downgrade or Drop New Fields

A race condition example:

```text
T0 A GETs learner v1, normalizes name -> view.profile.displayName
T1 B updates name/progress in the v1 document
T2 A saves a whole body reconstructed from the view
```

If A uses an unguarded `upsert` without CAS, it can overwrite B. If it passes the old CAS, the server rejects it—yet even a matching CAS **does not prove a body built from a view contains every field**.

### 14.1. v2 Writer Pattern: Modifying Only Permitted Fields

The example below intentionally requires the document to **already be v2**, rather than silently migrating v1 when a user renames themselves.

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class LearnerNameWriter {
    private final Collection learners;

    public LearnerNameWriter(Collection learners) {
        this.learners = learners;
    }

    public long renameCurrentV2(
            String documentId,
            String trustedTenantId,
            String nextName) {

        if (nextName == null || nextName.isBlank()) {
            throw new IllegalArgumentException("Invalid new name");
        }

        GetResult observed = learners.get(documentId);
        JsonObject body = observed.contentAsObject();

        LearnerReadModel current =
            LearnerCompatibilityReader.normalize(body);

        if (!trustedTenantId.equals(current.tenantId())) {
            throw new SecurityException("Wrong tenant");
        }
        if (current.sourceSchemaVersion() != 2) {
            throw new IllegalStateException(
                "v2 writer requires an already-migrated document");
        }

        JsonObject profile = body.getObject("profile");
        profile.put("displayName", nextName);

        // Keep legacy mirror only while rollout contract requires it.
        if (body.containsKey("name")) {
            body.put("name", nextName);
        }

        return learners.replace(
            documentId,
            body,
            replaceOptions()
                .cas(observed.cas())
                .preserveExpiry(true))
            .cas();
    }
}
```

Key takeaways: load body and CAS from the same snapshot, validate through the reader, mutate the raw body rather than saving a DTO, and enforce CAS on the final mutation. Preserve TTL when required by policy, and still honor `If-Match` if users submit stale forms.

### 14.2. What If the Document Is Still v1?

- **Write as v1:** suits the bridge phase while writers still emit the old format.
- **Migrate with CAS then write:** clearly separate the version-upgrade workflow, re-read, and apply the command.
- **Reject/enqueue:** suits cases where migration needs extra data or operator supervision.

Never turn every GET into a surprise migration write. Read-time normalization is a read-only operation.

## 15. Rolling Deployment: Readers Before Writers

A rollout plan can include:

1. Deploy the **bridge reader** supporting v1/v2, failing clearly on malformed/future docs.
2. Inventory all APIs, batches, jobs, consumers, and clients still depending on old fields.
3. Update writers so they never downgrade schemas or upsert stale bodies.
4. Enable write-v2 via a feature flag once no affected v1-only readers remain.
5. Incrementally backfill legacy documents with CAS and checkpoints.
6. Monitor version distribution, fallback hits, drift, and invalid cases.
7. Contract: stop writing old fields and remove v1 readers only after zero dependencies remain.

### 15.1. Compatibility Matrix

| Binary | Read v1 | Read v2 | Write v1 | Write v2 |
| --- | --- | --- | --- | --- |
| A1 legacy | Yes | Not guaranteed | Yes | No |
| A2 bridge | Yes | Yes | Conditionally per rollout | Yes |
| A3 v2-only | No | Yes | No | Yes |

Never deploy A3 while v1 documents remain; never enable the v2 writer if A1 can misread v2 and overwrite it with a v1 body.

**Compatible reads do not guarantee compatible writes.** Audit both the read contract **and** the write contract separately.

### 15.2. Preserving Rollback Capability

Once v2 documents exist, rolling back to A1 (which only understands v1) can break reads across the system. Keep a **bridge** version capable of reading v2 as your rollback target, or maintain a proven-safe compatibility mirror.

Rolling back code does not roll back data. Reverse transformations can lose information.

## 16. Dual-Field Drift: Detect Before Picking a Source

Example data:

```json
{
  "schemaVersion": 2,
  "name": "Minh Anh",
  "profile": {
    "displayName": "Minh A."
  }
}
```

Three ways to handle it:

- **Quarantine/fail closed:** refuse to return a value when the authoritative source is ambiguous.
- **Prefer the v2 field and emit a drift metric:** only when business rules prioritize partial read availability.
- **Reconcile:** determine the source of truth and synchronize the legacy mirror using a CAS mutation.

Never unconditionally pick “whichever field is non-null.”

A query to help locate documents with mismatched names:

```sql
SELECT META(l).id AS documentId,
       l.name AS legacyName,
       l.profile.displayName AS modernName
FROM `learning`.`training`.`learners` AS l
WHERE l.documentType = "learner"
  AND l.schemaVersion = 2
  AND l.name IS NOT MISSING
  AND l.profile.displayName IS NOT MISSING
  AND l.name != l.profile.displayName;
```

The query is only a signal; NULLs, whitespace, Unicode normalization, and type mismatches must be checked separately. Never log raw learner names onto public dashboards.

## 17. Reactive Readers: Normalize Inside the Publisher, Never Auto-Mutate

Reactive APIs do not change the schema contract. Reactive Couchbase Java SDK example:

```java
import com.couchbase.client.java.Collection;
import reactor.core.publisher.Mono;

public final class ReactiveLearnerReadService {
    private final Collection learners;

    public ReactiveLearnerReadService(Collection learners) {
        this.learners = learners;
    }

    public Mono<LearnerSnapshot> findById(
            String documentId,
            String trustedTenantId) {

        return learners.reactive().get(documentId)
            .map(observed -> {
                LearnerReadModel view =
                    LearnerCompatibilityReader.normalize(
                        observed.contentAsObject());

                if (!trustedTenantId.equals(view.tenantId())) {
                    throw new SecurityException("Wrong tenant");
                }

                return new LearnerSnapshot(
                    documentId, observed.cas(), view);
            });
    }
}
```

The publisher can emit distinct error signals that must not be lumped together:

- `DocumentNotFoundException`: the document no longer exists or expired via TTL.
- `IncompatibleLearnerDocument`: the schema cannot be safely interpreted.
- Authorization errors: the caller is not allowed to read this learner.
- Infrastructure/timeout errors: do not yet establish that the document is malformed.

Never use `onErrorResume` to swallow all errors and return a fake `LearnerReadModel`: a mistyped or nameless learner must not appear as a valid profile.

### 17.1. Retrying GET Does Not Fix Malformed JSON

A transient GET failure can be retried per resilience policy. However, `schemaVersion=99` or `progressPercent="seventy-five"` is a **data/contract error** that will not vanish on repeated retries.

If you want lazy migration in a Reactive pipeline, that is **a separate mutation**: it requires CAS, a TTL policy, and semantically sound full-cycle retries—never hide it inside a GET mapper.

### 17.2. Avoid Side Effects in Streams That May Resubscribe

A reactive publisher can be subscribed to multiple times. If a GET `map` step also sends emails, creates audit records, or rewrites the document, side effects can repeat. Keep the compatibility reader a **pure function** so it is safe to resubscribe and easy to test.

## 18. Type Changes With Real-World Data: Money, Timestamps, and IDs

Converting progress is straightforward because integers 0–100 have a well-defined domain. Other types are riskier:

| Conversion | Questions to answer | Risk |
| --- | --- | --- |
| `"125000"` → monetary amount | VND, cents, or which minor unit? | Wrong transaction value |
| `"2026-11-25"` → timestamp | Timezone and start-of-day vs. end-of-day? | Wrong registration deadline |
| Epoch seconds → millis | Was the v1 unit verified accurately? | Off by 1,000x |
| `"0017"` → number `17` | Are leading zeros part of identity? | Altered ID |
| Array tags → Set | Do ordering and duplicates carry meaning? | Lost order |
| String enum → Java enum | Unknown enum values in future versions? | Old readers crash |
| `0/1` → boolean | Was there an old contract for 0/1? | Wrong state semantics |
| String score `"75.5"` → integer | Is rounding permitted? | Lost precision |

Never build a generic converter using `String.valueOf` or `Double.parseDouble` and guess semantics. For money, use integer minor units or `BigDecimal` with explicit scale/rounding policy; for timestamps, establish format and timezone; for IDs, keep strings if leading zeros matter.

### 18.1. JSON Numbers and Integer Values

The illustrative `readProgress` function accepts v2 JSON numbers with **mathematically integer values** 0–100 (such as `75` or `75.0` once parsed into a number). If the contract requires distinguishing **raw text** `75` from `75.0`, parsed JSON numbers may already lose that distinction; add validation at the appropriate boundary instead of relying solely on `Number.doubleValue()`.

Bounding the domain to 0–100 makes `double` integer checking safe in this example. Do not reuse that technique for 64-bit monetary values or large IDs where precision loss occurs.

## 19. Backfill and Write Paths Do Not Replace Compatible Reads

A v1 → v2 migration can:

1. Query candidate IDs with `schemaVersion` MISSING/v1.
2. KV GET body + CAS close to the write time.
3. Validate and transform JSON using tested rules.
4. Replace with CAS and the expiry policy.
5. Retry CAS conflicts using a **fresh GET**, never retrying a stale body.
6. Record checkpoints/quarantines and rerun until contract criteria are satisfied.

While migration is still running, compatible readers must still understand **both formats**. An 80%-complete backfill does not allow removing the v1 branch.

### 19.1. Never Run `UPDATE SET schemaVersion=2` Alone

```sql
UPDATE `learning`.`training`.`learners` AS l
SET l.schemaVersion = 2
WHERE l.documentType = "learner"
  AND l.schemaVersion = 1;
```

For the `name` → `profile.displayName` and string → number evolution, this statement is **data-corrupting**: it flips the version label without transforming the body. v2 readers will then encounter MISSING or mistyped fields.

Updating the version must happen atomically alongside transforming the body. Application-written SQL++ UPDATEs also do not automatically inherit Spring Data `@Version`/CAS, requiring an explicit concurrency policy.

### 19.2. Migration Must Never Drop Concurrent Updates From Other Writers

```mermaid
sequenceDiagram
    participant M as Migration
    participant A as Application
    participant C as Couchbase
    M->>C: GET K v1 CAS c0
    C-->>M: name=Minh Anh, progress="75", c0
    A->>C: Update name using CAS c0
    C-->>A: OK, CAS c1
    M->>C: replace(v2 from c0 body, CAS c0)
    C-->>M: CAS mismatch
    M->>C: GET latest K
    C-->>M: updated name, CAS c1
    M->>M: re-normalize/re-convert on new body
```

An SDK writer calling `upsert` without CAS can break this safety even after migration finishes. Therefore, govern **all writers** during schema transitions—not just the migration job.

### 19.3. TTL and Deleted Documents

Reading does not change TTL; migration can alter expiry depending on operation and options. When using SDK `replace` and needing to preserve expiry, verify `preserveExpiry(true)` on your actual SDK/version and test with documents carrying TTLs.

If a document expires or is deleted between GET and mutation, never clear the version and blindly insert. If the key is later reused for a new lifecycle, a delayed migration request must never overwrite the new lifecycle.

## 20. Compatible Readers in Multi-Document Workflows

A learner could be split into:

```text
learner::acme::learner-17
    |
    +-- learner-profile::acme::learner-17
    +-- learner-preferences::acme::learner-17
```

This is no longer a field rename inside one JSON body. A compatible reader may need to dual-read across one or more collections, pick an authoritative source, and reconcile fields.

However, an operation that must simultaneously create profile + preferences and update learner status **cannot protect the whole workflow with single-document CAS**. Evaluate Couchbase distributed ACID transactions, state machines, or sagas/reconciliation based on atomicity needs.

### 20.1. Transaction Callbacks and Side Effects

A transaction callback may be re-executed when the SDK retries conflicts per contract. Never send emails, invoke payment gateways, or generate new operation IDs per attempt. Mutations requiring atomicity must genuinely use the transaction-aware context; an external KV call does not join the commit simply by sitting inside the same Java method.

### 20.2. Never “Read Compatibly” by Mixing Out-of-Sync State

If a dual-reading reader fetches the profile from a newer state and preferences from an older snapshot, the resulting domain view may not represent a consistent business state. For cross-document invariants, use transactions/coordination or explicitly document the consistency guarantees of the read model.

## 21. Unit Testing the Compatibility Contract With JUnit 5

A reader with v1/v2 branches should be tested like an **input truth table**, not just a single happy path.

```java
import static org.junit.jupiter.api.Assertions.*;

import com.couchbase.client.java.json.JsonObject;
import org.junit.jupiter.api.Test;

class LearnerCompatibilityReaderTest {

    private static JsonObject base() {
        return JsonObject.create()
            .put("documentType", "learner")
            .put("tenantId", "acme")
            .put("learnerId", "learner-17")
            .put("active", true);
    }

    @Test
    void v1WithoutVersionReadsLegacyNameAndStringProgress() {
        JsonObject source = base()
            .put("name", "Minh Anh")
            .put("progressPercent", "75");

        LearnerReadModel view =
            LearnerCompatibilityReader.normalize(source);

        assertEquals(1, view.sourceSchemaVersion());
        assertEquals("Minh Anh", view.displayName());
        assertEquals(Integer.valueOf(75), view.progressPercent());
        assertFalse(view.emailUpdates());
    }

    @Test
    void v2ReadsNestedNameAndNumericProgress() {
        JsonObject source = base()
            .put("schemaVersion", 2)
            .put("profile", JsonObject.create()
                .put("displayName", "Minh Anh"))
            .put("progressPercent", 75)
            .put("preferences", JsonObject.create()
                .put("emailUpdates", true));

        LearnerReadModel view =
            LearnerCompatibilityReader.normalize(source);

        assertEquals(2, view.sourceSchemaVersion());
        assertEquals("Minh Anh", view.displayName());
        assertEquals(Integer.valueOf(75), view.progressPercent());
        assertTrue(view.emailUpdates());
    }

    @Test
    void missingProgressIsUnknownNotZero() {
        JsonObject source = base()
            .put("name", "Minh Anh");

        LearnerReadModel view =
            LearnerCompatibilityReader.normalize(source);

        assertNull(view.progressPercent());
    }

    @Test
    void oldAndNewNameDriftIsRejected() {
        JsonObject source = base()
            .put("schemaVersion", 2)
            .put("name", "Minh A.")
            .put("profile", JsonObject.create()
                .put("displayName", "Minh Anh"));

        assertThrows(
            IncompatibleLearnerDocument.class,
            () -> LearnerCompatibilityReader.normalize(source));
    }

    @Test
    void futureVersionIsNotInterpretedAsV2() {
        JsonObject source = base()
            .put("schemaVersion", 3)
            .put("profile", JsonObject.create()
                .put("displayName", "Minh Anh"));

        assertThrows(
            IncompatibleLearnerDocument.class,
            () -> LearnerCompatibilityReader.normalize(source));
    }

    @Test
    void stringProgressInV2IsRejected() {
        JsonObject source = base()
            .put("schemaVersion", 2)
            .put("profile", JsonObject.create()
                .put("displayName", "Minh Anh"))
            .put("progressPercent", "75");

        assertThrows(
            IncompatibleLearnerDocument.class,
            () -> LearnerCompatibilityReader.normalize(source));
    }
}
```

This example assumes JUnit 5 and the reader classes from earlier sections exist in your project; this is a **test skeleton** and Gradle execution is not part of authoring this lesson.

### 21.1. Minimum Edge-Case Matrix

| Input | Expected behavior |
| --- | --- |
| `schemaVersion` MISSING, valid `name` | v1 if confirmed by legacy contract |
| `schemaVersion:null` | Reject per current policy |
| `schemaVersion:"2"` | Reject; do not coerce string to number |
| `schemaVersion:3` | Unsupported future; do not downgrade |
| v2 missing `profile` | Reject |
| v2 profile has `displayName:null` | Reject |
| v2 has matching name and displayName | Accept during valid dual-write |
| v2 name/displayName differ | Drift; reject/quarantine |
| v1 `progressPercent:"0"` | 0 |
| v1 `progressPercent:"075"` | Reject per canonical string policy |
| v1 `progressPercent:"75%"` | Reject |
| v2 `progressPercent:75` | 75 |
| v2 `progressPercent:75.5` | Reject |
| v2 `progressPercent:101` | Reject |
| progress MISSING | Unknown/null, never default to 0 |
| preferences MISSING | False per illustrative policy |
| preferences NULL or string emailUpdates | Reject |
| documentType other than learner | Do not read as learner |
| mistyped tenantId or learnerId | Reject |
| Unicode data in name | Preserve as-is; do not lossily normalize |

### 21.2. Tests Must Be Order-Independent and Avoid Mutating Source Objects

Testing a pure reader should not mutate the source JSON. Serialize the source before/after or assert original fields to prove read normalization does not rewrite inputs.

If a converter uses caching, test documents of alternating versions sequentially to verify fallback state from one call does not leak through reused objects.

## 22. Integration Testing With Spring Data/SDK and Concurrency

Unit tests only verify the normalization function. Integration tests must ensure **correct bucket/scope/collection, converters, queries, CAS, and TTL**.

Test cases:

1. Insert a v1 document without `schemaVersion` using the SDK; GET via the compatibility adapter must return the right read model.
2. Insert a v2 document; GET returns the same accurate read model without migrating.
3. Read v1 via configured Spring Data path: verify mappers/converters preserve ID/CAS if the entity is used for updates.
4. Check whether SQL++ read-only queries return the right `displayName` for both v1 and v2; verify MISSING index behavior and query plans.
5. Another writer modifies the body between GET and CAS replace; the stale write must be rejected while newer data remains intact.
6. Document TTL expires between GET and write; update-only paths must not resurrect the document.
7. A legacy writer attempts to overwrite v2; guards prevent downgrading or dropping unknown fields.
8. GET calls on bridge instances during rolling deployment never trigger mutations or alter expiry.
9. If HTTP GET emits an ETag, the token must align with the versioned representation, and client `If-Match` headers must not be ignored on stale form edits.
10. Reactive pipelines emit proper error signals for malformed/unsupported versions rather than defaulting the whole object silently.

### 22.1. Verifying GET Is Truly Read-Only

A strong test can check:

```text
SDK GET K -> CAS c0
Call compatible reader multiple times
SDK GET K -> CAS c1
Assert c1 == c0, assuming no other writers
```

CAS must not change solely from in-memory reading and normalization. Ensure no concurrent test mutations occur, and never compare CAS as a monotonic counter.

### 22.2. Do Not Assert Only the Response JSON

If the view returns the right `displayName` yet a subsequent writer save drops v2 fields, the system is still broken. Regression suites must verify:

- Stored JSON body after write.
- Unknown fields retained per policy.
- ID/CAS mapped accurately.
- No updates on wrong-tenant documents.
- TTL and expiry unaltered outside policy.
- Unknown version errors never ignored.

## 23. Observability: Knowing When the Compatibility Branch Can Be Removed

Maintaining a multi-schema reader is deliberate technical debt. Metrics tell you when that debt is paid off:

- `learner_read_by_schema_version`: v1, v2, unknown.
- `missing_schema_version_count` and `null_schema_version_count`.
- `compatibility_fallback_hits` by field/call path.
- `legacy_name_drift_count`: mismatched v1/v2 names.
- `invalid_progress_type_count`: type/range errors.
- `unsupported_future_schema_count`.
- `legacy_writer_activity` after cutover.
- `reader_validation_failures` and percentage of affected requests.
- `migration_backfill_progress` and unmigrated document count.
- `stale_write_conflicts`, timeout reconciliations, TTL side effects.
- Index/query latency for mixed-schema projections.

Structured log example:

```text
event=compatible_read_validation_failed
documentType=learner
sourceSchemaVersion=2
field=profile.displayName
reason=LEGACY_MODERN_DRIFT
requestId=<correlation-id>
```

Never log names, phone numbers, tokens, or raw JSON containing PII. Document IDs may also embed identifying data; use correlation IDs or policy-approved tokenized IDs.

### 23.1. Criteria for Removing Legacy Branches

Do not drop v1 support simply because no errors appeared for one day. Confirm that:

- Remaining v1 data has been migrated or handled per policy.
- No A1 binaries/legacy writers remain producing v1.
- Offline clients or delayed consumers cannot write the old format.
- Queries/indexes/DTOs in downstream systems have transitioned.
- The rollback target can read v2.
- v2-only regression tests and a runbook for unexpected legacy docs exist.

Without measurements on remaining data and old writers, keep the compatibility branch **active**.

## 24. Exercise: Three Concurrent Changes

Suppose a system holds 5 million learner documents. Half lack `schemaVersion`. A1 instances understand only `name` and string `progressPercent`; A2 understands v1/v2; new writers emit v2. The collection still holds v1 profiles missing progress, v2 documents with mistyped progress, and a few documents with conflicting `name` and `profile`.

**Questions:**

1. Propose a contract for `schemaVersion` MISSING, NULL, and future versions.
2. Define the effective value of `preferences.emailUpdates` when missing vs. when NULL.
3. Write the read logic for `name`/`profile.displayName`; never silently pick one on drift.
4. Normalize `"0"`, `"75"`, `"075"`, `"75%"`, `75.5`, and `101` per version.
5. Why shouldn't `Integer.parseInt(String.valueOf(raw))` be used across all formats?
6. Why must the read model never be used as the save entity?
7. Write a SQL++ projection displaying `displayName` for both v1 and v2, filtered to valid versions.
8. Why can `IFMISSINGORNULL` mask a malformed v2 document?
9. Order deploying bridge readers, enabling v2 writers, backfilling, and removing old fields.
10. Explain how to guarantee CAS and TTL safety while backfilling alongside live traffic.
11. If an old writer still upserts v1 JSON after v2 writes begin, what happens?
12. Why is rolling back to binary A1 unsafe?
13. Propose unit/integration tests and metrics to monitor.
14. If a future schema v3 appears, how should a v2 reader respond?

**Hints:** source schema must be determined by document type, never guessed from timestamps; MISSING differs from NULL; renames need an authoritative field; type changes require domain and unit validation. Bridge readers come first, yet writers must be guarded against downgrades and lost updates. Projections are read-only; writes need raw body/CAS and business checks.

## 25. Checklist for Implementing Compatible Reads

1. Are the document type and schemaVersion conventions clearly defined?
2. Is schemaVersion kept distinct from CAS/`@Version` and API releases?
3. Are policies defined for MISSING, NULL, wrong types, and future versions?
4. Do newly added fields have **business-approved** defaults?
5. Is missing progress distinguished from progress=0?
6. Does the reader determine the authoritative field per version on renames?
7. Are name/profile drift detection and handling implemented?
8. Is it clear when to use `IFMISSING` instead of `IFMISSINGORNULL`?
9. Does type conversion validate units, range, format, overflow, and precision?
10. Is arbitrary coercion across strings/numbers/booleans blocked?
11. Is a canonical read model separated from persistence entities?
12. Is the compatibility reader pure/read-only without auto-saving?
13. Do custom Spring Data converters preserve ID/CAS/discriminator when writing is needed?
14. Do custom `@Query` entity queries return complete body and metadata?
15. Are SQL++ projections version-bounded and strictly read-only?
16. Are queries/indexes tested against documents MISSING nested fields?
17. Do Repository/Template/SDK paths target the right bucket/scope/collection?
18. Do all snapshot-based writers enforce CAS on the final mutation?
19. Is attaching a fresh CAS to a partial or stale body prohibited?
20. Are legacy writers blocked before v2 writes are enabled broadly?
21. Are an A1–A2–A3 reader/writer matrix and feature flags in place?
22. Does the rollback target understand v2?
23. Does backfill include checkpoints, bounded retries, and TTL preservation?
24. Do reactive GET paths handle schema errors distinctly without side effects?
25. Are tests covering wrong tenant, malformed JSON, null, drift, and unknown versions?
26. Do tests confirm GET never alters CAS or TTL?
27. Do tests verify concurrent writes and preservation of unknown fields?
28. Are dashboards tracking v1/v2 distribution, fallbacks, drift, and future schemas?
29. Are explicit exit criteria defined for dropping legacy branches/indexes?
30. Is PII protected across logs, test fixtures, and exports?

## References

- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): document mapping, repositories, converters, templates, and reactive support.
- [Spring Data Couchbase — Object Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity-mapping.html): entity mapping and JSON data.
- [Spring Data Couchbase — Repository Queries](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository-queries.html): entity/projection queries and metadata.
- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, CAS, replace, expiry.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): query parameters, results, and scan consistency.
- [Couchbase SQL++ Language Reference](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): `MISSING`, `NULL`, `CASE`, `IFMISSING`, predicates, and metadata.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transactions for cross-document schema changes.
- [Project Reactor Reference](https://projectreactor.io/docs/core/release/reference/): handling error signals and publisher resubscription.

## Conclusion

**Compatible reading when adding, renaming, or changing field types is a data interpretation contract, not ad-hoc fallback handling.** With Spring Data Couchbase, define `schemaVersion` and MISSING/NULL rules, read names from each version's authoritative field, convert types with explicit range/unit validation, and normalize all supported formats into one canonical read model. Separate read normalization from persistent migration: a GET should never rewrite JSON behind the scenes. SQL++ projections work well for display; when updates are needed, keep the full body and CAS from the same snapshot rather than saving partial DTOs or attaching fresh CAS onto stale bodies. During rollouts, deploy bridge readers before v2 writers, guard against downgrades, track drift and fallback metrics, and remove legacy branches only with evidence. **A solid compatibility reader lets your application serve legacy data without masking schema errors or losing new data.**
