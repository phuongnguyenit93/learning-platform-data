# Document Versioning in a Database Without a Rigid Schema

## 1. Why Does Couchbase Have a Flexible Schema While Applications Still Need Versioning?

Couchbase stores JSON documents without requiring every document in the same collection to share the exact same field structure. In a system using Spring Data Couchbase, this makes it possible to add new attributes without running a relational-style `ALTER TABLE` statement. However, **having no rigid schema at the storage layer does not mean having no data contract**.

A training platform might store a learner in two forms:

**Old document — schema version 1 (v1):**

```json
{
  "documentType": "learner",
  "tenantId": "acme",
  "learnerId": "learner-17",
  "name": "Minh Anh",
  "phone": "+84-xxx",
  "active": true
}
```

**New document — schema version 2 (v2):**

```json
{
  "documentType": "learner",
  "schemaVersion": 2,
  "tenantId": "acme",
  "learnerId": "learner-17",
  "profile": {
    "displayName": "Minh Anh",
    "phoneNumber": "+84-xxx"
  },
  "preferences": {
    "emailUpdates": false
  },
  "active": true
}
```

If new code only reads `profile.displayName`, a v1 learner may show an empty name. If old code only updates `name`, a v2 document that no longer has the `name` field may cause the old service to write incorrect data. If a migration job replaces the body with JSON containing only the fields it recognizes, it can wipe out fields added by a newer service. These are **schema compatibility** bugs, not merely JSON parsing bugs.

In the **SPRING_DATA_COUCHBASE** module, managing data evolution must span the entire data access stack: document mapping, Repository, `CouchbaseTemplate`, SQL++, bucket/scope/collection, indexes, CAS, TTL, transactions, reactive APIs, and operations.

> **Principle:** the schema may be flexible in the database, but the contract between documents, applications, APIs, and migration tasks must be intentionally managed.

### 1.1. Lesson Objectives

After this lesson, learners can:

- Distinguish **schema version** from CAS/`@Version`, application release version, and update timestamps.
- Design the `schemaVersion` field and rules for documents that do not yet have that field.
- Read multiple document shapes during transition periods without corrupting data.
- Choose appropriately among **expand–migrate–contract**, lazy migration, backfill, or copy/dual-read.
- Write v1 → v2 transformations that preserve fields, are testable, and handle unconvertible cases.
- Apply CAS to schema updates while other writers remain active.
- Plan for indexes/SQL++, rollbacks, observability, TTL, transactions, and compatibility across application versions.

## 2. Four Easily Confused Types of “Version”

A document can simultaneously carry four types of version information:

| Concept | Example | Question it answers | Who manages it? |
| --- | --- | --- | --- |
| **Schema version** | `schemaVersion: 2` in JSON | Which structural contract does this body follow? | Application/migration process |
| **CAS / `@Version`** | 64-bit metadata token | Has the body changed since it was read? | Couchbase, mapped by Spring Data |
| **Application release** | `learning-api 3.4.0` | Which formats can the running code read/write? | Release process |
| **Business revision** | `policyRevision: 12` | Which approved iteration of business rules applies? | Domain/application |

**CAS is not a schema version.** A v1 document may be updated thousands of times; its CAS changes while `schemaVersion` remains 1. A v1 → v2 migration step changes CAS, but you cannot infer the schema version from a CAS value.

In Spring Data Couchbase:

```java
import org.springframework.data.annotation.Version;

@Version
private Long casVersion; // CAS metadata, not schemaVersion.
```

The format-management field should be a regular domain field:

```java
private Integer schemaVersion; // Can be stored in the JSON body.
```

If you name the schema version `version`, it easily collides semantically with `@Version` and causes confusion in APIs, mappers, or technical documentation. Clear naming such as **`schemaVersion`** and **`casVersion`** reduces that risk.

### 2.1. Why Does `updatedAt` Not Replace schemaVersion?

Timestamps can be affected by system clock skew, re-imports, or remain unchanged during schema edits. A document created a year ago might already be migrated to the new format; a new document might be created by an older application instance during a rolling deployment. Therefore, **creation/update timestamps do not determine the format**.

### 2.2. Does Every Document Need schemaVersion?

Not necessarily. If all readers and writers understand a single format and the data is short-lived, storing a separate version may not be worth the overhead. However, when documents are long-lived, accessed concurrently by multiple services/releases, undergo incompatible changes, or require long-running backfills, **an explicit version is a simple and verifiable tool**.

## 3. Classifying Schema Changes by Compatibility Level

Not every change requires a major migration:

| Change | Risk | Initial approach |
| --- | --- | --- |
| Add an **optional** field | Old readers usually ignore it; new readers must tolerate MISSING | Expand with valid defaults |
| Add a required field | Old documents lack a value | Keep temporarily optional, backfill, then enforce |
| Rename `name` to `profile.displayName` | Old readers and old queries may fail to read it | Dual-read/compatibility, migration |
| Change type `"120"` → `120` | Converters/queries/indexes may break | Convert with validation and error handling |
| Move flat fields into nested objects | DTOs/queries/indexes change | Expand, dual-read, backfill, contract |
| Split one document into multiple documents | Changes atomicity, keys, queries | Workflow/transactions and cutover |
| Change document ID/key format | Affects references, lookups, idempotency | Alias/redirect/dual-read; do not blindly “rename” |
| Change scope/collection | May require copying and switching writers | Route access / migrate data |
| Remove a field | Old readers/jobs may still depend on it | Contract only after verifying usage |
| Add or change a discriminator | Polymorphic mapping may break | Compatibility between converter and data |

When a change is only **a new optional field**, you may not need to update all documents immediately. When a change prevents old code from reading or writing, you must establish a **compatibility phase**.

### 3.1. MISSING Differs from NULL and Default Values

In JSON/Couchbase SQL++, a field can be:

- **MISSING**: does not exist in the document.
- **NULL**: exists, with value `null`.
- **An explicit value**: e.g., `false`, `0`, `""`, or an empty object.

Do not treat these three states as equivalent across all business logic.

For example:

```json
{"preferences": {"emailUpdates": false}}
```

`false` may represent an explicit user choice or an approved safe default assigned during migration; whereas a MISSING `preferences` field indicates no data exists yet. **Do not automatically turn a missing field into opt-in = true**, especially for privacy or marketing preferences.

In Java, a primitive `boolean` defaults to `false`, but `false` does not tell you whether the field was actually present in JSON or synthesized by the mapper. When you need to distinguish them, use a nullable type or deliberate converter/validation logic.

When you need **statistics** by version on legacy data, SQL++ can compute a fallback display value, for example:

```sql
SELECT META(d).id AS documentId,
       IFMISSINGORNULL(d.schemaVersion, 1) AS effectiveSchemaVersion
FROM `learning`.`training`.`learners` AS d
WHERE d.documentType = "learner";
```

`IFMISSINGORNULL` in a query only produces a **computed read-time representation**; it does not write `schemaVersion=1` into the document and does not verify that every versionless document is truly v1. Default rules must be validated against the actual data and document type before being used for migration.

## 4. Version Field Conventions and Default Versions for Legacy Data

A simple convention:

```json
{
  "documentType": "learner",
  "schemaVersion": 2,
  "tenantId": "acme",
  "learnerId": "learner-17"
}
```

Rules:

1. `schemaVersion` is a **positive integer** describing the contract of the **document type**.
2. Each conversion step specifies its source and target, e.g., `Learner v1 → Learner v2`.
3. New writers write the **specific version they support**, not an ambiguous “latest”.
4. Readers must decide whether to accept `v1`, `v2`, or an unknown future version.
5. Legacy documents lacking the version field should only be treated as `v1` when that convention has been proven true for the **entire relevant dataset**.
6. Never downgrade a future-version document and write it back, as that can drop new fields.

**There is no mandatory cluster-wide schemaVersion table.** A single collection may hold multiple document types, and each type can evolve independently. For instance, Learner v2 has nothing to do with Order v2.

### 4.1. Rules for Documents Without a Version

Suppose a legacy collection contains two JSON shapes. You must not assume every document missing `schemaVersion` is Learner v1 if the collection also contains audit events or enrollments.

Use a reliable identifying filter:

```sql
SELECT META(d).id AS documentId,
       d.documentType,
       d.schemaVersion
FROM `learning`.`training`.`learners` AS d
WHERE d.documentType = "learner"
  AND d.tenantId = $tenantId;
```

If legacy data also lacks `documentType`, identify the document shape via key namespace, collection, distinguishing fields, or a verified manifest. **Do not invent a heuristic rule and overwrite non-matching documents.**

## 5. An Understandable and Testable v1 → v2 Evolution Model

Suppose the system decides:

- `name` moves to `profile.displayName`.
- `phone` moves to `profile.phoneNumber`.
- Add `preferences.emailUpdates` with a business-approved default of `false`.
- Preserve `documentType`, `tenantId`, `learnerId`, `active`, and unknown fields.
- Set `schemaVersion = 2` **after** constructing a valid v2 body.

### 5.1. Conversion Rules

```text
Input v1:
  name="Minh Anh"
  phone="+84-xxx"
  active=true

Output v2:
  profile.displayName="Minh Anh"
  profile.phoneNumber="+84-xxx"
  preferences.emailUpdates=false
  active=true
  schemaVersion=2
```

There is no business sense in turning an empty `name` into `"Unknown"` without an explicit rule; if required data is missing, **quarantine the document for handling** or apply an approved data-cleansing policy.

### 5.2. Pure Upcast Function at the JSON Boundary

A controllable approach is to transform JSON at the adapter layer, separating schema-conversion logic from database write logic:

```java
import com.couchbase.client.java.json.JsonObject;

public final class LearnerV1ToV2 {
    private LearnerV1ToV2() {}

    public static JsonObject convert(JsonObject source) {
        Integer declared = source.getInt("schemaVersion");
        int version = declared == null ? 1 : declared;

        if (version == 2) {
            // Keep v2 as is; do not downgrade.
            return JsonObject.fromJson(source.toString());
        }
        if (version != 1) {
            throw new UnsupportedSchemaVersionException(version);
        }
        if (!"learner".equals(source.getString("documentType"))) {
            throw new IllegalArgumentException("Not a learner");
        }

        String name = source.getString("name");
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Learner v1 is missing name");
        }

        // Copy the entire JSON first; do not mutate source.
        JsonObject target = JsonObject.fromJson(source.toString());

        JsonObject profile = JsonObject.create()
            .put("displayName", name)
            .put("phoneNumber", source.getString("phone"));

        target.put("profile", profile);
        target.put("preferences", JsonObject.create()
            .put("emailUpdates", false));

        target.removeKey("name");
        target.removeKey("phone");
        target.put("schemaVersion", 2);
        return target;
    }
}

final class UnsupportedSchemaVersionException
        extends RuntimeException {
    UnsupportedSchemaVersionException(int version) {
        super("Unsupported learner schemaVersion=" + version);
    }
}
```

This conversion function:

- Does not read/write Couchbase: easy to unit test.
- Copies the JSON instead of building an object from just a few fields, reducing the risk of losing unexpected data.
- Does not synthesize or alter CAS.
- Accepts only known versions and document types.
- Can be called repeatedly on v2 without causing unintended content changes by convention.
- Intentionally avoids turning data missing `name` into a seemingly valid v2 document.

**Limitation requiring further design:** if a v1 document already contains `profile` or `preferences` due to inconsistent legacy writers, this function could overwrite those fields. Production code needs conflict-resolution rules between old and new fields, anomaly detection, and tests covering all real-world variants.

### 5.3. Do Not Remove Legacy Fields Too Early

The function above demonstrates a **full upcast** to v2 after deciding to stop relying on old fields. During a rolling deployment where v1 writers are still active, you may need a phase that **retains `name` and `phone`**, or uses a controlled dual-read/dual-write contract. Do not apply a “v2 only” function directly across all data while services that only understand v1 are still running.

## 6. Distinguishing Read-Time Conversion from Persistent Migration

**Read upcasting**: when reading a v1 body, build a v2-structured view/domain object **in memory**, without necessarily writing the document back to Couchbase.

**Persistent migration**: actually writing the v2 document to the database, changing the body and CAS, and potentially affecting TTL, indexes, audit logs, and other writers.

```mermaid
flowchart LR
    A["Document v1 in Couchbase"] --> B["v1/v2-compatible reader"]
    B --> C["In-memory upcast"]
    C --> D["Current domain model"]
    A -. "Separate backfill/migration" .-> E["Persisted v2 document"]
    E --> B
```

Advantages of **read upcast**:

- Deploy code that reads the new format first, reducing dependency on backfill speed.
- Enables rolling deployments and rollback for certain changes.
- Avoids generating mutations or altering TTL just because someone called GET on a document.
- Can detect invalid versions and report structured errors.

Limitations:

- Every legacy read incurs conversion overhead.
- If many v1 documents remain, complex queries/indexes must support both shapes.
- Writing the document back requires a clear strategy to avoid downgrades or field loss.
- Not sufficient on its own to delete old code until migration completes or legacy writers are retired.

### 6.1. Do Not Automatically “Migrate on Every Read” Without Safeguards

Rewriting a document inside a GET can:

- Cause an unexpected mutation spike under heavy read traffic.
- Change CAS and cause another active writer's update to conflict.
- Affect expiry/TTL and metadata.
- Cause timeouts/latency spikes on read-only endpoints.
- Trigger a retry storm if multiple readers upgrade the same document simultaneously.

If you want lazy migration, you must establish **a budget, CAS condition, observability, and recovery**; never just drop a `save` call inside a getter.

## 7. Common Schema Evolution Strategies

| Strategy | How it works | Pros | Risks/Conditions |
| --- | --- | --- | --- |
| **Read-old/write-new** | Readers understand v1/v2; all new writes use v2 | Gradually converts active data | Rarely accessed documents stay v1 |
| **Lazy migration** | Upgrades v1 on access according to policy | Avoids an immediate full scan | Contention with traffic, latency/TTL impact |
| **Eager backfill** | Job scans legacy documents and writes v2 | Measurable progress, proactive completion | Cluster/index load, conflicts, restarts |
| **Expand–migrate–contract** | Allow both formats, migrate gradually, drop old later | Fits rolling deployments/rollbacks | Cost of maintaining compatibility |
| **Copy to new collection** | Write v2 documents to a new keyspace then cut over | Isolates risk, allows parallel testing | Complex dual-write/CDC/cutover |
| **Dual-read** | Try reading new format/key first, fall back to old | Supports key/collection migration | Precedence rules and consistency |
| **Dual-write** | One logical mutation writes both old and new | Bridges transition period | Hard to keep atomic, drift, partial commit errors |
| **On-demand projection** | Use converters/queries for a unified view | No immediate rewrite needed | Long-lived legacy data, query cost |

**The choice must be based on real conditions:** data volume, document lifetime, read/write capabilities of each service, TTL constraints, rollback requirements, and cross-document invariants.

### 7.1. Generally Prefer Expand–Migrate–Contract

```mermaid
flowchart TD
    A["Expand: deploy reader supporting v1 and v2"] --> B["Switch new writers to v2 behind feature flag"]
    B --> C["Migrate: backfill/lazy-upgrade old data"]
    C --> D{"Remaining v1 or v1 writers?"}
    D -->|Yes| E["Monitor, fix data, continue backfill"]
    E --> C
    D -->|No| F["Contract: remove v1 read/write paths and legacy fields"]
    F --> G["Clean up old indexes, alerts, and compatibility code"]
```

Order matters: **compatible readers go out before writers producing the new format**; only afterward do you remove old fields and read paths. Reversing this order can prevent old code from reading new data or cause it to strip v2 fields.

## 8. Compatibility Matrix Between Application and Document Versions

Suppose A1 only knows v1 `name`, A2 understands both v1/v2, and A3 only understands v2:

| Application | Read v1 | Read v2 | Write v1 | Write v2 |
| --- | --- | --- | --- | --- |
| **A1 — legacy** | Yes | Uncertain, risk of errors | Yes | No |
| **A2 — bridge** | Yes, upcast | Yes | Possible under transition policy | Yes |
| **A3 — v2 only** | No | Yes | No | Yes |

A safe rolling deployment sequence is typically:

1. Roll out A2 across **all reader paths**.
2. Verify A1 writers have stopped, or enforce a sufficiently strong compatibility convention before writing v2.
3. Enable the v2 writer.
4. Backfill v1 documents.
5. Measure remaining v1 documents and converter errors.
6. Only once no v1 documents or legacy writers remain, deploy A3 and remove old branches.

If A1 is still running while A2 already removes `name` when writing v2, A1 may continue writing stale data or losing information. A “write v2” feature flag must have explicit enabling prerequisites; never assume every rolling deployment is compatible by default.

### 8.1. Bounded Forward Compatibility

An A2 release that only supports up to v2 should not treat a `schemaVersion=3` document as v2 and overwrite it. It could accidentally wipe out fields added by A3.

A safe policy for unknown future versions is:

- Read and throw `UnsupportedSchemaVersionException` or route to an approved read-only path.
- Never write the whole document when the format is not understood.
- Monitor the count of future-version documents encountered by older services.
- Include compatibility rules in deployment and rollback tests.

If the organization requires forward-compatible readers, it must explicitly define which fields can be ignored and which write paths **must not corrupt unknown data**.

## 9. Spring Data Couchbase Mapping When Multiple Formats Coexist

Spring Data Couchbase provides document mapping between JSON and Java entities. Example of a v2 entity:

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
    private Preferences preferences;
    private Boolean active;

    protected LearnerDocument() {}

    public String getId() { return id; }
    public Long getCasVersion() { return casVersion; }
    public Integer getSchemaVersion() { return schemaVersion; }
    public String getTenantId() { return tenantId; }
    public Profile getProfile() { return profile; }

    public record Profile(String displayName, String phoneNumber) {}
    public record Preferences(Boolean emailUpdates) {}
}
```

Key points to note:

- `schemaVersion` is a **business JSON field**.
- `casVersion` is managed by `@Version`; it does not need to—and should not—be treated as a regular schema JSON field.
- The v2 entity has `profile`, whereas v1 documents only have `name`; the default converter cannot automatically know that “name must map to profile.displayName” without compatibility logic.
- A valid `@Version` **does not guarantee the schema mapping is correct**.
- `@Id` identifies the document key; it also cannot automatically recognize a legacy key format after documents move collections or keys.

### 9.1. Ways to Read Legacy Data with Spring Data

You can design an adapter using one of these options:

1. **Separate v1 and v2 DTOs** at the storage boundary, then map to a single current domain model.
2. **Custom reading converter**, used only when inputs, outputs, and CAS/ID metadata are strictly verified against the actual Spring Data Couchbase contract.
3. **KV SDK reading raw JSON**, upcasting to the canonical format in an adapter, then mapping to the domain.
4. **Query projections for read-only views**—do not pass partial projections as persistence entities to `save`.

Each approach has trade-offs. A custom converter might populate entity fields properly, yet if it drops ID/CAS, stale-update protection disappears. Therefore, test **both data and metadata** when converting from raw documents to entities.

### 9.2. Do Not Use `@Version` to Hold schemaVersion

Anti-pattern:

```java
@Version
private Long schemaVersion; // SEMANTICALLY WRONG in Spring Data Couchbase.
```

The annotated field is interpreted under Spring Data's version/CAS mechanism, not as the application's JSON structural version number. Use two separate fields when you need both concepts.

## 10. Repository, Template, and SDK Are Different Write Paths

A migration system may combine:

- `CouchbaseRepository<LearnerDocument, String>`.
- `CouchbaseTemplate` entity operations.
- SDK `Collection.get/replace/mutateIn`.
- SQL++ `UPDATE` or a backfill job.
- Reactive repositories and reactive SDK.

Every write path needs to be checked:

| Question | Significance |
| --- | --- |
| Can it read both v1 **and** v2? | Prevents losing legacy data |
| Does it preserve the ID/CAS of the read snapshot? | Prevents lost updates |
| Does it preserve unknown fields? | Prevents partial-body replace from dropping data |
| Does it target the right bucket/scope/collection? | Prevents migrating the wrong keyspace |
| Does it preserve TTL/expiry? | Prevents resurrecting or prematurely expiring docs |
| Does it preserve type discriminator/mapping metadata? | Prevents Spring Data from failing to resolve entities |
| Does it retry the right error types? | CAS mismatch differs from commit-ambiguous timeouts |
| Does it block future schemaVersions? | Prevents older writers from downgrading data |

It is not enough for “the converter to run without throwing”—you must prove **the post-update record preserves invariants, metadata, and concurrent writers' data**.

### 10.1. `CouchbaseTemplate.save` and Repository Versioned Save

Entity save paths that support `@Version` can use CAS to prevent stale updates. However, do not assume **every** Template overload, every SDK upsert, or SQL++ UPDATE automatically honors `@Version`. Verify the exact API behavior against your deployed dependency version.

A direct migration via SDK `replace` can be safe when passing CAS; an application-written SQL++ UPDATE needs its own concurrency predicate and does not automatically inherit `@Version` from a Java entity class.

## 11. Safe In-Place Migration Using CAS

While other writers remain active, a migration job must never do:

```text
GET v1 document
convert to v2
unconditionally UPSERT v2 document
```

Between GET and UPSERT, the learner might have been updated by a user. Unconditionally upserting the body derived from the old snapshot erases the concurrent update. This is the classic **lost update** bug during migration.

Conditional approach:

```mermaid
sequenceDiagram
    participant M as Migration worker
    participant W as Application writer
    participant C as Couchbase
    M->>C: get(K)
    C-->>M: learner v1, CAS c0
    M->>M: upcast v1 -> v2 in memory
    W->>C: replace(K, new body, CAS c0)
    C-->>W: OK, CAS c1
    M->>C: replace(K, v2, CAS c0)
    C-->>M: CasMismatchException
    M->>C: get(K) on retry
    C-->>M: new body, CAS c1
    M->>M: re-validate schema + content then upcast
```

**CAS only protects the migration job if other writers do not perform unconditional overwrites.** If an SDK `upsert` without CAS is still writing old-format bodies, that writer can downgrade the document after migration succeeds. Concurrency policies and writer transitions must be updated before or alongside migration.

### 11.1. Java SDK Code for a Version Upgrade Attempt

```java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class LearnerMigrationWorker {
    private final Collection learners;

    public LearnerMigrationWorker(Collection learners) {
        this.learners = learners;
    }

    public boolean migrateOneAttempt(String documentId) {
        GetResult observed = learners.get(documentId);
        JsonObject source = observed.contentAsObject();

        Integer rawVersion = source.getInt("schemaVersion");
        int schemaVersion = rawVersion == null ? 1 : rawVersion;

        if (schemaVersion == 2) {
            return false; // Already migrated; no mutation needed.
        }
        if (schemaVersion != 1) {
            throw new UnsupportedSchemaVersionException(schemaVersion);
        }

        JsonObject upgraded = LearnerV1ToV2.convert(source);

        // Must use the CAS of the exact body that was upcast.
        // preserveExpiry(true) must be verified on the deployed SDK/version.
        learners.replace(
            documentId,
            upgraded,
            replaceOptions()
                .cas(observed.cas())
                .preserveExpiry(true));

        return true;
    }
}
```

This snippet:

- Does not increment CAS manually; CAS comes from `GetResult.cas()`.
- Transforms JSON **in memory** before mutating.
- Replaces the document only if the version has not changed.
- Skips rewriting documents that are already v2, avoiding wasted mutations.
- Preserves expiry according to the chosen SDK option; must be tested with real TTLs.
- An attempt may encounter `CasMismatchException`, `DocumentNotFoundException`, or a timeout.

**Accuracy note:** verify the exact syntax and behavior of `preserveExpiry(true)` on your deployed Java SDK version. If legacy data carries a TTL, avoid resetting its expiration timestamp even on successful CAS writes. If a new expiry policy is applied upon schema upgrade, document that business decision explicitly.

### 11.2. Retrying After CAS Mismatch: Re-read From Scratch

A proper retry loop:

```java
import com.couchbase.client.core.error.CasMismatchException;

public boolean migrateWithBoundedRetry(String documentId) {
    final int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return migrateOneAttempt(documentId);
        } catch (CasMismatchException conflict) {
            if (attempt == maxAttempts) {
                throw conflict;
            }
            // Production: short backoff, jitter, overall deadline.
        }
    }

    throw new IllegalStateException("Unreachable branch");
}
```

This method assumes it is in the same class as `migrateOneAttempt`. After each conflict, the function **re-reads the body and CAS** before deciding whether migration is still needed. Never re-issue `replace` with an upcast body from an older snapshot, and never fetch a new CAS and apply it to an old body.

To reduce contention when backfilling on a busy cluster, bound concurrency, retry count, and mutation rate. Do not retry a hot key indefinitely.

### 11.3. Upcast Idempotency vs. Request Idempotency

A proper converter should produce the same v2 format when invoked repeatedly on an already-v2 document. However, a migration request that times out is **not guaranteed to have committed or failed**.

After a timeout:

1. Re-read the document by ID.
2. Inspect the current version and invariants.
3. If it is already valid v2, the migration goal can be considered achieved.
4. If it is still v1, re-evaluate and decide whether to retry.
5. If the document disappeared/expired via TTL, handle according to lifecycle policy.
6. Do not re-emit side effects outside Couchbase without reconciliation.

Never assume “CAS mismatch means the previous migration write succeeded”; another writer could have changed CAS.

## 12. Properties of a Reliable Converter/Migration

A good converter needs the following properties:

**Deterministic** — the same input produces the same output, unless business rules specify auxiliary data with a clear version and source.

**Re-runnable** — after a partial run, the job can resume without corrupting already-upgraded documents.

**Validated** — documents missing `name`, with malformed `profile` types, invalid tenants, or unfamiliar schema versions are not turned into bogus “successful v2” documents.

**Loss-aware** — explicitly documents which fields are removed, renamed, type-converted, or dropped.

**CAS-safe** — never drops concurrent writers' changes on write.

**Observable** — tracks counts of migrated/skipped/conflicted/rejected/failed documents and traces failed IDs.

**Backwards-compatible during rollout** — does not remove old fields before all required readers have switched over.

### 12.1. Handling Unknown Fields

Suppose writer A added:

```json
{
  "preferredLanguage": "vi"
}
```

to a v1 learner before migration ran. A converter that constructs the v2 body from only six fixed fields would lose `preferredLanguage`. Copying the original JSON and updating the target fields preserves unknown fields.

However, **preserving unknown fields does not mean every field should remain forever**. Some fields may be secrets, data that must not be copied, or deprecated for compliance/legal reasons. The migration policy must specify which fields are retained, removed, encrypted/relocated, and why.

### 12.2. Handling v1 Information That Conflicts With v2

For example, a document during dual-write has both:

```json
{
  "name": "Minh Anh",
  "profile": {
    "displayName": "Minh A."
  }
}
```

Do not blindly overwrite `profile.displayName` with `name` or vice versa. Define a *source of truth* rule and precedence order per rollout stage.

Options include:

- If version=1, `name` is authoritative; `profile` must be reconciled.
- If version=2, `profile.displayName` is authoritative; `name` is only a compatibility copy.
- If the two sources differ outside known rules, quarantine the document for operator review.

These rules must be tested, not merely described in prose.

## 13. Expand: Adding the New Schema Without Breaking Old Readers

The **expand** phase creates compatibility headroom to transition data gradually.

For example, to migrate `name` to `profile.displayName`:

1. New readers still read v1 `name`.
2. New readers prefer `profile.displayName` on v2.
3. New writers may temporarily also write the legacy field per policy if v1 readers still exist.
4. New queries/DTOs do not assume every document has `profile`.
5. Metrics track the v1/v2 ratio and fallback errors.
6. A feature flag lets you disable the v2 writer if anomalies are detected.

At this stage, **do not delete `name` everywhere** just because a new build landed on one server: older workers, offline devices, scheduled jobs, message consumers, or another cluster may still rely on it.

### 13.1. Dual-Write Has Consistency Costs

When a writer stores both `name` and `profile.displayName` in the **same document**, both fields can be updated in **a single atomic document mutation** (whole-document replace with CAS or an appropriate multi-spec sub-document operation).

If writing two fields across **two different documents/collections**, independent mutations are not automatically atomic. You will need transactions or a reconciliation/cutover mechanism depending on the architecture.

In all cases, define an authoritative source and drift-handling rules. “Write both just to be safe” is insufficient if another writer only updates one side.

## 14. Migrate: Large-Scale Batched Backfill

Backfills must be designed as **pausable and resumable jobs**. Never load an entire collection into memory and replace every body at once.

A practical pipeline:

```mermaid
flowchart LR
    A["Query candidate v1 IDs"] --> B["Small batches with checkpoint"]
    B --> C["KV GET body + CAS"]
    C --> D{"Valid version and data?"}
    D -->|No| E["Quarantine + metric"]
    D -->|Yes| F["Pure upcast v1→v2"]
    F --> G["KV replace with CAS + TTL policy"]
    G -->|Success| H["Checkpoint/result"]
    G -->|CAS conflict| I["Bounded retry + fresh GET"]
    I --> C
    G -->|Timeout| J["Reconcile current state"]
    J --> C
```

### 14.1. SQL++ to Find Legacy Candidates

Example:

```sql
SELECT META(l).id AS documentId,
       l.tenantId,
       l.schemaVersion
FROM `learning`.`training`.`learners` AS l
WHERE l.documentType = "learner"
  AND (
      l.schemaVersion IS MISSING
      OR l.schemaVersion = 1
  );
```

When collection names or type discriminators differ, use the actual contract. Never concatenate arbitrary tenant inputs or keyspaces into SQL strings. Use query parameters for values, and restrict keyspaces to allowed configuration values.

Pay close attention to:

- **MISSING** is not the same as NULL. If policy also treats NULL as v1, include `IS NULL` and test against real data.
- Index-backed queries may not automatically cover documents missing the indexed key field. Check the **index definition, EXPLAIN output, and actual data**.
- Query results are a **candidate list**, not a lock. Always perform a KV GET before writing.
- Using `REQUEST_PLUS` only addresses scan-consistency visibility; it does not prevent another writer from intervening after the query.
- Never treat a single `SELECT COUNT(*)` run as absolute proof that all documents are migrated while v1 writers are still active.

### 14.2. Avoid OFFSET Pagination on a Mutating Dataset

If a backfill pages using:

```sql
SELECT META(l).id
FROM `learning`.`training`.`learners` AS l
WHERE l.schemaVersion = 1
LIMIT 100 OFFSET 100;
```

then once the first page is upgraded to v2, the `WHERE schemaVersion = 1` result set shrinks. `OFFSET 100` on the next page may **skip** unprocessed documents.

Safer alternatives:

- Keyset pagination with a **stable cursor by ID**, backed by a verified query/index.
- Batch scans/chunks across predefined key partitions.
- A queue holding candidate IDs to upgrade, with deduplication/checkpointing.
- Repeated sweeps until completion criteria are met and legacy writers are stopped.

Illustrative keyset example (verify against your index and query plan):

```sql
SELECT RAW META(l).id
FROM `learning`.`training`.`learners` AS l
WHERE l.documentType = "learner"
  AND (l.schemaVersion IS MISSING OR l.schemaVersion = 1)
  AND META(l).id > $lastId
ORDER BY META(l).id
LIMIT $batchSize;
```

If during the scan a legacy document is created or updated at an ID **less than the cursor**, it may be missed in that pass. Therefore, **stop v1 writers from producing new legacy data before finalizing**, or run subsequent reconciliation passes.

### 14.3. Checkpointing and Restartability

A job should persist progress externally or in a designated state store:

```json
{
  "migrationId": "learner-schema-v1-to-v2-2026",
  "collection": "learning.training.learners",
  "lastProcessedId": "learner::acme::learner-01700",
  "attempted": 1700,
  "migrated": 1650,
  "alreadyCurrent": 30,
  "conflicted": 15,
  "rejected": 5
}
```

This is an example of **business job state**, not Couchbase-managed metadata. When running multiple workers, partition/cursor per worker to avoid overwriting a shared checkpoint.

Checkpoints should be updated **after** batch outcomes are properly recorded. If the job crashes between a mutation and checkpointing, the next run may reprocess a document; the upcast function and version check must handle that safely.

### 14.4. Rate Limiting and Backpressure

Do not fire a million concurrent `replace` calls and hope the cluster balances itself. Configure:

- Worker count / concurrency limit.
- Batch size and mutation rate.
- Memory bounds; never hold full bodies for the entire collection.
- Timeouts/deadlines and retry budgets.
- Backoff/jitter on CAS conflicts or throttling.
- Alerts on CPU, disk, network, index lag, and KV latency.
- Off-peak execution windows and a feature flag to pause/stop.

Never trade correctness for speed. If increased contention degrades user requests, the job must be able to throttle down or pause.

## 15. Contract: Remove Legacy Formats Only With Evidence

The **contract** phase carries the highest risk because it removes old read/write paths.

Recommended prerequisites:

1. No service version remains that **understands only v1**.
2. No worker, job, or event consumer can recreate v1 documents.
3. Dashboards show v1 and invalid document counts at zero or within policy-approved thresholds.
4. Remaining v1 documents have been resolved or covered by an approved exception list.
5. Queries, indexes, DTOs, APIs, caches, and analytics pipelines no longer depend on legacy fields.
6. A code rollback plan exists that **does not require a lossy data rollback**.
7. Production-like tests have verified both mixed-schema and v2-only execution.
8. Snapshots/backups and recovery procedures meet system requirements.

Only then:

- Stop writing legacy `name`/`phone`.
- Migrate any stragglers.
- Remove compatibility branches and unnecessary legacy indexes.
- Update data contracts and operational documentation.

If a long-offline client still sends a v1 payload, the server must handle it via upcasting/validation or reject it with a clear error. Never allow an old payload to downgrade a v2 document.

## 16. Indexes and SQL++ While v1 and v2 Coexist

An old query:

```sql
SELECT l.learnerId, l.name
FROM `learning`.`training`.`learners` AS l
WHERE l.tenantId = $tenantId;
```

will return `MISSING` for `name` on v2 documents.

A transitional read-only view can use:

```sql
SELECT l.learnerId,
       CASE
           WHEN l.schemaVersion = 2
                THEN l.profile.displayName
           ELSE l.name
       END AS displayName
FROM `learning`.`training`.`learners` AS l
WHERE l.tenantId = $tenantId
  AND l.documentType = "learner";
```

**This is a compatibility query**; it does not replace migration logic, does not preserve data on save, and must be tested with missing fields, NULLs, wrong types, and future schemaVersions.

### 16.1. Moving Flat Fields to Nested Objects Affects Indexes

Before migration, an index may serve lookups by `name`; after migration, queries on `profile.displayName` may require a new index. A safe plan:

1. Create the new index suited for v2 queries and verify it is built and ready.
2. Check `EXPLAIN` and measure latency.
3. Deploy v1/v2-compatible queries or route traffic in a controlled manner.
4. Backfill data.
5. Once no v1 dependencies remain, drop legacy indexes as appropriate.

Do not drop old indexes immediately upon deploying the new query. Background jobs or reporting tools may still reference the legacy fields.

### 16.2. MISSING Can Skew Counts or Filters

Depending on the index definition, documents lacking the indexed key field may not be indexed like documents that have a value. For queries inventorying v1 documents missing `schemaVersion`, **verify the index actually covers MISSING values**, rather than just testing against v2 data and assuming it looks good.

Use a test dataset containing:

- `schemaVersion` MISSING.
- `schemaVersion` NULL.
- `schemaVersion` = 1.
- `schemaVersion` = 2.
- Unknown version.
- Other document types in the same collection.
- Expired and wrong-tenant documents (to verify query policy).

### 16.3. SQL++ UPDATE Does Not Automatically Use Spring Data `@Version`

A statement like:

```sql
UPDATE `learning`.`training`.`learners` AS l
SET l.schemaVersion = 2
WHERE l.schemaVersion = 1;
```

**is not a valid migration** for this example. It merely flips the version label without transforming `name/phone` into `profile`, misleading v2 readers into thinking the body was upgraded.

Furthermore, application-written SQL++ mutations do not automatically inherit CAS conditions from `@Version` annotations on Java entities. For concurrent mutations, define an explicit concurrency policy; for complex per-document transformations, SDK KV GET + CAS replace is generally easier to verify.

## 17. TTL, Expiration, and Deleted Documents During Migration

A learner document may expire under a retention policy (e.g., sessions, temporary profiles) or be deleted per business request.

```text
T0 migration GET K -> body v1, CAS c0
T1 K expires via TTL or is deleted by another worker
T2 migration REPLACE K, CAS c0
```

The replace command may return not-found. Do not null out the version and call `insert` to “resurrect” an expired or deleted document unless business rules define an explicit recreation workflow.

### 17.1. Preserving Expiry Does Not Mean Preserving Access Rights

A migration job must check:

- Does the document have a TTL or is it persistent?
- Does the `replace` mutation preserve expiry or reset it?
- Is there a bucket max TTL or collection-level TTL policy?
- Is the document still permitted to be accessed/migrated after a user deletion request?
- Are there tombstones or separate retention policies?
- If a document is recreated under the same key, does it still represent the same business identity?

CAS is a concurrency/versioning mechanism; it does not manage data retention, privacy, or expiry by itself.

### 17.2. Migration Can Alter Expiration Time If Unchecked

Even a small metadata change like setting `schemaVersion` is a mutation. If the write method resets TTL, the job can inadvertently extend or shorten data lifetimes. Test with short- and long-TTL documents, and verify how preserve-expiry works with your SDK version and bucket/collection configuration.

## 18. Reactive Migration: Do Not Treat Resubscription as “Exactly Once”

A reactive system may need to upgrade versions when encountering legacy documents. With the reactive SDK, the pipeline reads body/CAS, upcasts, and performs a conditional write:

```java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

import java.time.Duration;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class ReactiveLearnerMigration {
    private final Collection collection;

    public ReactiveLearnerMigration(Collection collection) {
        this.collection = collection;
    }

    public Mono<Boolean> migrate(String id) {
        return Mono.defer(() ->
                collection.reactive().get(id)
                    .flatMap(observed -> {
                        var body = observed.contentAsObject();
                        Integer v = body.getInt("schemaVersion");

                        if (v != null && v == 2) {
                            return Mono.just(false);
                        }

                        var upgraded = LearnerV1ToV2.convert(body);

                        return collection.reactive().replace(
                                id, upgraded,
                                replaceOptions()
                                    .cas(observed.cas())
                                    .preserveExpiry(true))
                            .thenReturn(true);
                    }))
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(30))
                    .filter(CasMismatchException.class::isInstance)
                    .onRetryExhaustedThrow(
                        (spec, signal) -> signal.failure()));
    }
}
```

Important points:

- `Mono.defer` and `retryWhen` wrap **the entire GET → upcast → CAS replace** sequence; each retry re-reads body/CAS.
- Converter errors, unsupported versions, permission errors, and not-found errors must not be retried by default like CAS mismatches.
- Commit-ambiguous timeouts require reconciliation with a fresh GET and a dedicated policy, rather than being lumped with `CasMismatchException`.
- Do not send emails or trigger external side effects inside a pipeline that may resubscribe.
- Bound concurrency at the `Flux` level during batch runs; never use unbounded `flatMap`.

If a Reader needs to return data immediately while the migration write fails, policy may allow **succeeding the read via upcast even when the upgrade write fails**. Those are two distinct outcomes; do not fail a GET solely because a background migration hit a conflict, unless the contract strictly requires persisting v2 before returning data.

## 19. Document Splitting, Merging, and Multi-Document Transactions

Upgrading `name` to `profile.displayName` within the **same document** can use a single CAS mutation. Larger structural changes may require creating new documents:

```text
learner::acme::learner-17
    ↓ split
learner-profile::acme::learner-17
learner-preferences::acme::learner-17
```

If creating the two new documents and updating the old document's state must happen in **a single atomic commit**, CAS on the old document is not enough.

Options:

- **Couchbase distributed ACID transactions** when the operations/environment support them and atomicity is required.
- **State machine + dual-read/cutover** for long-running, recoverable migrations and systems outside Couchbase.
- **Saga/compensation** when migration spans multiple services.
- **Outbox** for post-commit events with downstream deduplication.

### 19.1. Transaction Callbacks Can Be Retried

A transaction callback may be re-invoked when the SDK handles conflicts or transient failures per contract. Therefore:

- Do not generate a new ID on every attempt for the same learner.
- Do not send emails/webhooks inside the callback.
- Do not publish external events without an outbox/idempotency mechanism.
- Do not call non-transactional SDK operations directly inside the block and assume they will roll back.
- Verify that all operations requiring atomicity use the transaction-aware API properly.

SchemaVersion does not turn a batch migration into a single transaction. For millions of documents, one giant transaction is impractical; prefer **per-document or small-batch migrations with checkpoints**, unless specific cross-document atomic invariants require otherwise.

## 20. Changing Collection or Key Formats Carries Higher Risk Than Changing Fields

For example, moving learner documents from:

```text
learning._default._default / learner-17
```

to:

```text
learning.training.learners / learner::acme::learner-17
```

There is no universal logical “rename key” operation that automatically updates all references, caches, queries, events, and idempotency keys across the system. You must plan:

1. Identify the authoritative source and ID mapping.
2. Update readers to check the new key first, falling back to the old key when policy permits.
3. Copy/migrate documents while preserving relation and tenant metadata.
4. Synchronize new changes occurring during the transition window.
5. Verify counts, hash/field equality, or domain invariants.
6. Cut over writers to the new collection/key format.
7. Retire the old fallback path and delete legacy data according to retention policy.

**Dual-write is not automatically atomic.** If a writer updates old and new collections via two independent mutations, one may succeed while the other fails. When atomicity is needed, evaluate supported transactions; for prolonged migrations, you may need an event log/CDC, reconciliation, and a cutover window.

### 20.1. TTL and the Same ID Do Not Prove the Same Entity

A new document created under an old key after the previous document was deleted can represent a different lifecycle. A delayed migration event must never “sync” stale data from the previous lifecycle and overwrite the new entity.

Use stable business identities, operation IDs, or appropriate tombstones.

## 21. Unit Testing Converters

A converter is the best place to test data variants quickly and thoroughly. JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.couchbase.client.java.json.JsonObject;
import org.junit.jupiter.api.Test;

class LearnerSchemaConverterTest {

    @Test
    void convertsV1ToV2WithoutLosingUnknownFields() {
        JsonObject old = JsonObject.create()
            .put("documentType", "learner")
            .put("tenantId", "acme")
            .put("learnerId", "learner-17")
            .put("name", "Minh Anh")
            .put("phone", "+84-xxx")
            .put("active", true)
            .put("preferredLanguage", "vi");

        JsonObject now = LearnerV1ToV2.convert(old);

        assertEquals(2, now.getInt("schemaVersion"));
        assertEquals("Minh Anh",
            now.getObject("profile").getString("displayName"));
        assertEquals(false,
            now.getObject("preferences").getBoolean("emailUpdates"));
        assertEquals("vi", now.getString("preferredLanguage"));
        assertNull(now.getString("name"));

        // Conversion must not mutate the source object.
        assertEquals("Minh Anh", old.getString("name"));
    }

    @Test
    void unknownFutureVersionMustNotBeDowngraded() {
        JsonObject future = JsonObject.create()
            .put("documentType", "learner")
            .put("schemaVersion", 99)
            .put("name", "Unknown");

        assertThrows(
            UnsupportedSchemaVersionException.class,
            () -> LearnerV1ToV2.convert(future));
    }
}
```

This is a unit test skeleton; it requires a project with the Couchbase SDK/JUnit and the exact converter class. Add test cases for:

- `schemaVersion` MISSING and NULL per policy.
- v1/v2 idempotency.
- Empty/wrong-type `name`.
- Pre-existing `profile` differing from `name`.
- Unknown fields retained or stripped per the defined allowlist/blocklist.
- Nested `preferences` containing unknown values.
- Unicode and multilingual data.
- Never inferring consent or privileges from missing values.

## 22. Integration Testing CAS and Rolling Migrations

Converter unit tests **do not prove** the job uses CAS properly. You need integration tests against a real Couchbase instance and the exact dependencies being deployed.

### 22.1. Migrating a Document Without Concurrent Writers

1. Insert a v1 document missing `schemaVersion`.
2. Run the job's GET + convert + CAS replace.
3. GET again; verify v2, unchanged ID, properly transformed fields, and unknown fields handled per policy.
4. If the document has a TTL, assert expiry remains within the expected test tolerance.
5. Invoke the job again; verify `alreadyCurrent` result and no rewrite of v2 data.
6. Verify the Spring Data v2 reader materializes the entity properly with `@Id`/`@Version` populated when using mapping.

### 22.2. Concurrent Writer: Migration Must Not Overwrite Newer Data

Key steps:

```text
T0 Migration GET K v1, CAS c0
T1 App writer GET K c0
T2 App writer updates phone and REPLACE CAS c0 -> c1
T3 Migration REPLACE body upcast from c0, CAS c0 -> mismatch
T4 Migration re-reads K c1 and upcasts the new phone
T5 Migration REPLACE CAS c1 -> success, schemaVersion=2
```

Assertions:

- The app writer's new phone remains in `profile.phoneNumber`.
- No field reverts to snapshot c0 values.
- Final version is 2.
- The job records a valid conflict/retry.

If the app writer uses an unguarded `upsert` without CAS at T2 or T5, the job cannot protect itself alone. This is why a unified concurrency policy must be deployed before backfilling.

### 22.3. Testing “Vanished Document” and “Future Version”

- Delete or expire a document via TTL after GET and before replace.
- Verify migration does not re-insert the deleted document.
- Create a v3 document and confirm the v1→v2 worker **does not rewrite or downgrade it**.
- Test wrong tenant/type and verify no unintended migration occurs.
- Inject a timeout after mutation and verify reconciliation instead of double writes or duplicate side effects.
- Mix v1 and v2 documents and confirm query/backfill does not skip items due to MISSING index scan behavior.

### 22.4. Rollout Test Matrix

| Case | Expected outcome |
| --- | --- |
| A2 reads v1 | Valid domain/view via upcast |
| A2 reads v2 | No destructive upcast applied |
| A1 reads v2 before cutover | Blocked by rollout policy or satisfied via backwards-compatible contract |
| Writer A2 updates v1 | Safely writes v2 per policy, preserving CAS |
| Worker v1→v2 runs again | No redundant mutation when already v2 |
| Reader encounters `schemaVersion=99` | Does not downgrade; reports clear error |
| Index lacks schemaVersion | Backfill query still finds all via verified plan/index |
| Writer modifies doc after GET | CAS prevents overwrite |
| TTL expires between GET/replace | Document is not resurrected |
| Wrong type/tenant document | Not migrated |
| Collection/key change | No lost references or duplicates |
| Multi-document migration step fails | Transaction/compensation preserves invariants |
| App rollback after writing v2 | Readers still understand v2 or unsafe rollback is blocked |
| Reactive retry | Fresh GET per attempt, no repeated side effects |

## 23. Operational Observability for a Migration

A migration dashboard should include:

- `documents_by_schema_version` broken down by document type/tenant/collection.
- Count of documents with `MISSING`/`NULL` schemaVersion per legacy policy.
- Totals for attempted/migrated/already-current/rejected/unknown-version.
- CAS conflict and retry counts.
- Timeouts/ambiguous outcomes requiring reconciliation.
- P50/P95/P99 latency of GET/convert/replace.
- Migration throughput, cursor/checkpoint progress, and observed ETA.
- Field validation failures, type mismatches, and drift between legacy/new fields.
- Impact on user traffic: KV latency, error rate, index lag.
- Count of v1 writers still active after cutover.
- Fallback rate of v1/v2 readers.
- Domain invariants: no lost learners, enrollments, preferences, or tenant permissions.

Structured log example:

```text
event=schema_migration_attempt
migrationId=learner-v1-to-v2
documentType=learner
sourceVersion=1
targetVersion=2
outcome=CAS_CONFLICT
attempt=2
requestId=<correlation-id>
```

Do not log JSON containing phone numbers, personal data, or credentials. Document IDs may contain sensitive identifiers; when needed, log truncated or hashed IDs per policy.

### 23.1. When Must Migration Be Paused?

- CAS conflict rates elevate latency on critical user requests.
- Signs of field loss or drift between v1 and v2 appear.
- New readers report spikes in unsupported/invalid documents.
- A legacy writer continues creating v1 after write-v2 cutover.
- Backfill queries/indexes fail to cover MISSING documents.
- Retries/timeouts cross thresholds with unresolved ambiguous commits.
- TTLs are being reset outside policy.
- The cluster lacks capacity or shows signs of instability.

A safe migration must support **pause/resume**, not an unstoppable fire-and-forget command.

## 24. Rollback Does Not Mean Downgrading Data

Once v2 documents have been written, rolling back application A2 to A1 may leave A1 unable to read v2. Therefore, a solid rollback strategy requires:

1. **Keeping readers compatible** with already-written data, even when disabling the v2 writer.
2. Controlling the v2 writer via a feature flag.
3. Avoiding automatic v2 → v1 “downcasts” when information would be lost or new fields cannot be represented.
4. Using backups/snapshots/reconciliation when true data recovery is required.
5. Contracting legacy fields only after the safe rollback window has passed.

There are two distinct rollback operations:

- **Code rollback:** reverting to the previous binary while still reading existing data.
- **Data rollback:** rewriting the old format body; this can drop new fields and is not always valid.

If the schema change is lossy, v2 data **has no lossless inverse conversion**. Never claim “we can just run the reverse script” without a complete recovery plan.

## 25. Case Study: Migrating `name` to `profile.displayName`

A system has one million learner documents. v1 data lacks `schemaVersion`, v1 code uses `name`, and v2 code uses `profile.displayName`. Some learners have TTLs, several workers write using SDK `upsert`, and the system uses a multi-hour rolling update.

**Questions:**

1. Why can't you just rename the Java field `name` to `profile.displayName` and deploy?
2. Distinguish `schemaVersion` from `@Version`/CAS in this scenario.
3. Design a convention for documents missing `schemaVersion`; when is assuming MISSING=1 unsafe?
4. Order the expand–migrate–contract steps for services running concurrently.
5. Specify the fields required in v2 and the rule if a v1 document lacks `name`.
6. Why is running `UPDATE SET schemaVersion=2` before transforming the body wrong?
7. Why can an unguarded SDK `upsert` without CAS lose data during backfill?
8. Should the backfill use OFFSET or checkpoint/keyset pagination? Why?
9. How do you preserve TTL when calling replace?
10. After a migration timeout, how should you decide whether to retry?
11. If splitting one document into two documents, should you use CAS or a transaction?
12. If rolling back to old code that cannot read v2, what is the safe approach?
13. Which metrics/tests prove no v1 documents remain?
14. How must a document arriving with schemaVersion=3 be handled?

**Hints:** deploy compatible readers before v2 writers, standardize `schemaVersion` per type, backfill in batches with CAS. Never bump the version without transforming the structure. Protect expiry, eliminate blind SDK upserts, verify `MISSING`/index behavior, use operation IDs and reconciliation for ambiguous outcomes, and keep code readers compatible during rollback.

## 26. Pre-Release Checklist for Schema Migration

1. Are the document type and schemaVersion clearly documented for each format?
2. Is schemaVersion kept distinct from CAS/`@Version` and application releases?
3. Are policies defined for MISSING, NULL, unknown, and future versions?
4. Do readers handle both old and new formats during the rollout window?
5. Is the v2 writer enabled only after all required consumers are compatible?
6. Is a source of truth defined when dual-writing two fields?
7. Is the converter deterministic, idempotent, validated, and tested for data loss?
8. Are unknown fields preserved or stripped according to an approved policy?
9. Do you avoid defaulting sensitive data or unverified user consent?
10. Are documents of the wrong type, tenant, or collection excluded?
11. Are the ID and CAS from the same snapshot preserved at the final mutation?
12. Is CAS replace used for in-place migration while writers are active?
13. Have all unconditional SDK upserts capable of downgrading data been stopped or fixed?
14. Do CAS retries perform a fresh GET, revalidate, and enforce a retry budget?
15. Do commit-ambiguous timeouts use reconciliation rather than blind retries?
16. Is TTL/preserve-expiry controlled so expired documents are never resurrected?
17. Does the backfill SQL++ query capture documents with MISSING/NULL schemaVersion?
18. Have EXPLAIN plans, indexes, and query visibility been verified?
19. Is OFFSET pagination avoided on shrinking candidate sets?
20. Are checkpointing, partitioning, and safe pause/resume implemented?
21. Are throughput/concurrency bounded and production impact monitored?
22. Are type changes, nested fields, and malformed data tested?
23. Are Repository/Template/SDK mappings and version metadata tested?
24. When splitting/merging documents, is a transaction or consistent workflow used?
25. Is there a strategy for copy/dual-read/dual-write and keyspace cutover?
26. Have legacy events/clients been tested so they do not downgrade new data?
27. Are feature flags and a code rollback plan ready after v2 writes begin?
28. Is the criterion for removing legacy fields/indexes clearly defined?
29. Are dashboards tracking version distribution, drift, conflicts, and invalid docs?
30. Are backup, audit, authorization, and PII protection checklists in place?
31. Is there a runbook for handling and repairing quarantined documents?
32. Do integration tests verify invariants under concurrent migration?

## References

- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): document mapping, repositories, template, optimistic locking, and reactive support.
- [Spring Data Couchbase — Object Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity-mapping.html): field mapping, metadata, types, and entity conversion.
- [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): entity read/write paths and mapping.
- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, `replace`, CAS, expiry options, and KV errors.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): path-level operations for partial document transformations.
- [Couchbase SQL++ Reference](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): `SELECT`, `UPDATE`, `MISSING`, and metadata.
- [Couchbase Indexing](https://docs.couchbase.com/server/current/learn/services-and-indexes/indexes/indexes.html): indexes and query plan selection.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): multi-document transactions for structural migrations.

## Conclusion

**A JSON database without a rigid schema still requires explicit document version contracts.** The `schemaVersion` field describes the data structure, whereas CAS/`@Version` protects a single mutation against concurrent writers; neither replaces the other. In Spring Data Couchbase, deploy compatible readers before new-format writers, transform data with tested converters, migrate in batches with CAS and checkpoints, control TTLs and indexes, and preserve unknown fields safely. Only remove legacy code and fields after old writers are retired and live data is verified. When multiple documents or collections share a business invariant, use appropriate transactions or workflows; when requests time out, rely on idempotency and reconciliation. **A successful migration does not merely increment schemaVersion—it preserves data, access rights, document lifecycles, and operational continuity throughout the transition.**
