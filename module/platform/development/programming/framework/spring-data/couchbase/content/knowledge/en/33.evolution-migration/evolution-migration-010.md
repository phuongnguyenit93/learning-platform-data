# Testing Legacy Data, Backups, and Recovery Plans for Failed Migrations

In the **SPRING_DATA_COUCHBASE** module, application data typically consists of **JSON documents** mapped by Spring Data Couchbase via `@Document`, `@Id`, `@Scope`, `@Collection`, and `CouchbaseRepository`/`CouchbaseTemplate`. Unlike changing one Java class and running unit tests, **data migrations** must deal with documents written by multiple application releases, missing fields, inconsistent types, varying expirations/TTLs, and concurrent updates from a live system.

A migration can run through 100% of its batches and still corrupt data: the converter set the wrong `tenantId`, dropped unknown extension fields, misconverted monetary amounts, reset TTLs, or overwrote fresh updates with stale snapshots. Conversely, **a backup finishing with success does not prove recoverability**: you must verify scope coverage, access permissions, snapshot consistency, restore execution in an isolated environment, and how to handle writes that occurred after the backup timestamp.

This lesson belongs to the **Evolution and Migration** chapter and focuses on three tightly linked pillars:

1. **Testing legacy data** and ensuring applications read and write accurately while multiple document generations coexist.
2. **Verifiable backups** capable of supporting recovery if scripts, mappings, or operator actions drop or corrupt data.
3. **Recovery plans with explicit decision gates**, distinguishing application binary rollbacks, forward data repairs (forward fixes), and restoring data from backups.

The running example upgrades customer documents in Couchbase from v1 to v2 while continuing to serve live requests during the transition. The same principles apply when changing buckets/scopes/collections, splitting one document into many, backfilling SQL++ indexes, normalizing TTLs, or changing CAS usage.

> **Core principle:** Call a migration safe only when you know **which documents were migrated, which remain unmigrated, which app versions can still read them, which backup can actually be restored, and what happens to writes arriving after that backup**.

## 1. Learning Objectives

After completing this lesson, you will be able to:

- Build a **legacy data inventory** across keyspaces, document types, `schemaVersion`, JSON type distributions, TTLs, and anomalies.
- Design **golden fixtures** covering v0/v1/v2 data, missing fields, `null`s, mistyped fields, Unicode text, and unrecognized documents.
- Write **idempotent, lossless converters** and separate business validation from database write operations.
- Understand why `@Version`/CAS prevents stale overwrites yet never replaces backups.
- Test migrations while **users keep writing**, including CAS conflicts, crash-resume recovery, and full batch re-runs.
- Distinguish **backups**, **exports**, **replication**, and **rollback scripts**; never treat a JSON export file as a full cluster backup.
- Plan `cbbackupmgr` usage across versions, storage locations, permissions, retention, and restore drills.
- Calculate **RPO/RTO** and recognize when a full restore would lose valid post-backup writes.
- Design **expand → migrate/backfill → verify → cutover → contract** workflows with an explicit rollback window.
- Choose among **application rollbacks**, **selective data repair**, **forward fixes**, and **isolated-environment restores**.
- Verify related metadata: bucket/scope/collection, indexes, RBAC, transaction ATRs, TTL, CAS, and query consistency.
- Build a test matrix and go/no-go checklist before promoting a Spring Data Couchbase schema change.

## 2. Running Scenario: Customer Document v1 → v2

Suppose a customer management system stores documents in:

```text
Bucket: appdata
Scope: crm
Collection: customers

Key: customer::tenant-a::C001
```

v1 document:

```json
{
  "docType": "customer",
  "schemaVersion": 1,
  "tenantId": "tenant-a",
  "name": "Nguyễn Văn An",
  "email": "an@example.test",
  "status": "ACTIVE",
  "loyaltyPoints": 150
}
```

The new version groups profile and contact information:

```json
{
  "docType": "customer",
  "schemaVersion": 2,
  "tenantId": "tenant-a",
  "name": "Nguyễn Văn An",
  "email": "an@example.test",
  "profile": {
    "displayName": "Nguyễn Văn An"
  },
  "contact": {
    "emailRaw": "an@example.test"
  },
  "status": "ACTIVE",
  "loyaltyPoints": 150
}
```

During the **expand** phase, we **temporarily retain the v1 fields** `name` and `email` so older applications can still read documents. Only after verifying zero v1 readers or writers remain should you consider **contracting** old fields—a high-risk change requiring its own backup and rollback plan.

### 2.1. Why Not Split Given Name and Family Name Automatically?

`name = "Nguyễn Văn An"` cannot be split reliably by a generic heuristic across every personal name, especially across multilingual naming conventions. Therefore v2's `displayName` **preserves the original string** rather than guessing `firstName`/`lastName` and corrupting user records.

This is a key testing rule: **migrations must never fabricate data that cannot be reliably inferred**.

### 2.2. Practical Objectives

- v1 APIs continue reading data while the new app rolls out.
- v2 APIs read both v1 and v2 documents during the transition window.
- Migrations can re-run without inflating `loyaltyPoints` or deleting unknown fields.
- Every document either reaches valid v2 shape or lands in an investigable error list.
- If migration breaks data, you have a path to **halt writes, restore, or repair forward** without erasing valid writes that landed during the transition.

## 3. Do Not Confuse the Java Schema With Stored Data Schemas

Spring Data Couchbase may map a class:

```java
@Document
@Scope("crm")
@Collection("customers")
public class CustomerDocument {

    @Id
    private String id;

    private String tenantId;
    private String name;
    private String email;
    private String status;
    private long loyaltyPoints;

    @Version
    private Long version;
}
```

Simply changing the Java code to:

```java
private Profile profile;
private Contact contact;
```

**does not transform existing documents into the new JSON**. Documents missing `profile`/`contact` may deserialize as `null` or throw errors depending on converters, constructors, and validation.

### 3.1. Risks From Primitive Fields

When legacy data lacks `loyaltyPoints`, a primitive `long` can silently materialize as `0` in certain mapping paths. That easily causes a document **without a recorded value** to be mistaken for one holding **0 points**.

On compatible read paths, prefer the `Long` wrapper or a model distinguishing **MISSING / NULL / VALID / INVALID**. Never assign business defaults without approved rules and data profiling.

### 3.2. `@Version` Is Not `schemaVersion`

These are separate concepts:

| Field | Purpose |
| --- | --- |
| `schemaVersion` in JSON | Indicates the application's data-structure generation |
| Spring Data Couchbase `@Version Long` | CAS metadata for optimistic locking in supported operations |
| SDK `GetResult.cas()` | Document-level stale-write check token |
| Migration run version | Code/policy version of the backfill job |
| API version | HTTP/DTO contract; may differ from `schemaVersion` |

Never set `@Version` to `schemaVersion`, never increment CAS manually, and never use CAS tokens to decide whether a document is v1 or v2.

## 4. First Principle: Inventory Before Mutating

Before running any script, catalog:

- **Environments:** production/staging/test, clusters, and versions of Couchbase Server, SDK, Spring Data, Spring Boot, and JDK.
- **Keyspaces:** buckets, scopes, collections, document types, key patterns, and tenants.
- **Actual schemas:** v0/v1/v2 versions, versionless documents, missing fields, `null`s, and mistyped values.
- **Scale:** document counts, average/max sizes, tenant skew, create/update/delete rates.
- **TTL/expiration:** permanent vs. expiring documents; which lifetimes must stay intact.
- **Indexes:** secondary indexes, Query Service load, and index build states.
- **Readers/writers:** which app versions read/write, and which workers, batches, or event consumers depend on old fields.
- **Business constraints:** uniqueness, CAS, statuses, linked keys, totals/counters, tenant access boundaries.
- **Backup/restore:** latest backup, retention, last restore drill, and measured completion times.
- **External integrations:** CDC/streams, Kafka/outboxes, caches, search indexes, and external writers.

Never start from the assumption “every document matches one Java class” merely because the Repository currently maps one entity.

## 5. Inventorying `schemaVersion` With SQL++

Example keyspace query:

```sql
SELECT IFMISSINGORNULL(c.schemaVersion, "MISSING") AS versionLabel,
       COUNT(1) AS documentCount
FROM `appdata`.`crm`.`customers` AS c
WHERE c.docType = "customer"
GROUP BY IFMISSINGORNULL(c.schemaVersion, "MISSING");
```

Illustrative output:

| versionLabel | documentCount |
| --- | ---: |
| `MISSING` | 850 |
| `1` | 125,000 |
| `2` | 2,100 |
| `"legacy"` | 17 |

**Never ignore the 850 versionless documents or the 17 documents with a string version.** Classify them by actual structure and decide whether to convert, quarantine, or remediate manually.

### 5.1. Filter Clauses Are Assumptions

The query above uses `WHERE c.docType = "customer"`, so it **skips documents missing `docType`**. If historical data lacks discriminators, supplement inventory with key-pattern checks, controlled scans, upstream key lists, or auxiliary reports.

Never declare full data coverage based solely on a query filtering only “clean” documents.

### 5.2. Indexes and Scan Consistency

```sql
CREATE INDEX ix_customer_migration
ON `appdata`.`crm`.`customers` (
    docType,
    schemaVersion
);
```

This is an illustrative index; evaluate queries, versions, capacity, and index-build impact before creating it in live environments. **Without a matching secondary index, SQL++ queries may fail or perform costly full scans.**

While new writes arrive, secondary indexes update asynchronously. `REQUEST_PLUS` enforces request-time scan consistency **for that query**, yet **does not turn separate count queries into one global snapshot** and never replaces controlling active writers.

## 6. Distinguish MISSING, NULL, Wrong Type, and Invalid Meaning

Four non-equivalent documents:

```json
{"docType":"customer", "name":"Nguyễn Văn An"}
```

```json
{"docType":"customer", "name":null}
```

```json
{"docType":"customer", "name":42}
```

```json
{"docType":"customer", "name":" "}
```

| Case | Risk | Suggested policy |
| --- | --- | --- |
| `name` MISSING | Missing historical field | Use fallback only if approved by rules |
| `name=null` | Deliberate state or importer bug | Keep distinct from MISSING during investigation |
| `name=42` | Wrong type | Quarantine; never coerce numbers into human names |
| `name=" "` | Invalid semantics despite valid type | Explicitly define whether blank/whitespace is allowed |
| Non-standard email | Legacy data/validation gap | Never silently alter emails or delete users |
| `schemaVersion="2"` | Version stored as wrong type | Explicit repair rule; do not treat like number `2` |
| Pre-existing non-object `profile` | Converter may crash | Never overwrite unconditionally |

Migrations must separate **safely convertible data** from **data needing investigation**. Faulty records must never be hidden via `onErrorContinue` or arbitrary defaults.

## 7. Building Golden Fixtures for Legacy Data

A strong fixture suite reflects **anonymized real-world data** and edge cases, not just one hand-crafted happy-path JSON document.

| Fixture | Input | Expected outcome |
| --- | --- | --- |
| `legacy-v1-happy` | String `name` and `email` | v2 with `profile.displayName` and `contact.emailRaw` intact |
| `legacy-v0-no-version` | Missing `schemaVersion`, valid v1 fields | Convertible once legacy fingerprint is confirmed |
| `already-v2` | `schemaVersion=2`, valid v2 data | No-op; avoid unnecessary rewrites |
| `legacy-missing-name` | Missing `name` | Quarantine or approved fallback |
| `legacy-null-email` | `email=null` | Explicit null contract; never synthesize string `"null"` |
| `legacy-wrong-name-type` | `name` is number/array | Quarantine |
| `legacy-extra-fields` | Has `customAttributes` unknown to new class | Preserve fields intact |
| `legacy-unicode` | Vietnamese diacritics and multi-byte chars | Preserved byte-for-byte in meaning |
| `legacy-invalid-date` | Timestamp lacking timezone | Never guess timezone |
| `legacy-expiring` | 10-minute remaining TTL | Never turns into a permanent document |
| `legacy-expired` | Document may expire mid-job | Handle not-found; never resurrect |
| `legacy-concurrent-update` | CAS changes between get and replace | Bounded retry with re-read |
| `legacy-missing-type` | Missing `docType` | Classify using approved rules |
| `v2-partial` | Version 2 yet missing new fields | Flag invalid; never treat version label as sole proof |
| `future-v3` | Version higher than app supports | Never silently downgrade |
| `mixed-tenant` | Key says `tenant-a`, body says `tenant-b` | Quarantine / security alert |

Include fixtures for both **documents written badly by old bugs** and **unfamiliar shapes**. Never put real production names, emails, addresses, or sensitive data into public test suites.

## 8. Invariants Before, After, and Throughout Migration

Never check only `schemaVersion=2`. Explicitly state what **must remain preserved**:

1. Document keys stay unchanged when the goal is purely adding fields.
2. `tenantId` stays unchanged and matches key naming rules.
3. `loyaltyPoints` never changes, overflows, or turns negative if forbidden by domain rules.
4. `status` never flips between `ACTIVE` and `DISABLED`.
5. `name` stays identical in `profile.displayName`, preserving Unicode and meaningful whitespace.
6. `email` stays identical in `contact.emailRaw`; if normalized emails are added, store them in a **separate** policy-governed field.
7. Out-of-scope fields such as `customAttributes` **are never deleted**.
8. TTL-bearing documents do not become permanent; expiration metadata stays preserved per contract.
9. Migrating a document twice produces no changes after the first run.
10. All post-cutover writers obey the new schema and never reintroduce v1.

### 8.1. Metamorphic / Idempotency Tests

If `M` is the v1 → v2 converter:

\[
M(M(d)) = M(d)
\]

over valid documents. And for every preserved invariant \(I\):

\[
I(d) = I(M(d))
\]

for attributes that must not change.

These test **converter properties**. They do not by themselves prove backups or database writes are safe.

## 9. Safe Deployment Path: Expand → Migrate → Verify → Cutover → Contract

```mermaid
flowchart TD
    A["Inventory legacy + risk assessment"] --> B["Deploy v1/v2-compatible readers"]
    B --> C["Take backup and run restore rehearsal"]
    C --> D["Backfill with checkpoints + CAS"]
    D --> E["Verify counts + samples + invariants"]
    E --> F{"Go / No-go"}
    F -->|"NO-GO"| G["Stop job, roll back app / selective repair"]
    F -->|"GO"| H["Gradually switch read paths to v2"]
    H --> I["Monitor errors and drift"]
    I --> J["Block legacy writers"]
    J --> K["Contract v1 fields after rollback window"]
```

**Expand** before deleting: new apps read both formats while new writes can temporarily carry both v1 and v2 fields.

**Migrate/backfill** after compatible readers are live: update legacy data in batches with checkpoints and CAS.

**Verify** prior to cutover: check record counts, invariants, error rates, sample deep-diffs, expirations, and remaining active writers.

**Cutover** incrementally: feature flags, tenant canaries, close monitoring, and an intact rollback path.

**Contract** only once the rollback window closes and zero clients read old fields. This is usually the **hardest step to reverse**.

## 10. Compatible Reads Must Work Before Migration Starts

A v2 service must accept v1 documents without fabricating bad values:

```text
readCustomer(id):
    raw = KV get(id)

    if schemaVersion == 2 and shape valid:
        parseV2(raw)
    else if schemaVersion == 1 or accepted legacy fingerprint:
        parseLegacyView(raw)
    else:
        reject/quarantine/raise migration-compatibility error
```

Never solve this with:

```java
CustomerDocument doc = repository.findById(id).orElseThrow();
return doc.getProfile().getDisplayName(); // NPE if profile is MISSING.
```

Instead, build an **anti-corruption layer / compatibility adapter** mapping v1 and v2 into a validated domain view. Once legacy data is handled cleanly, the new app can deploy **before the backfill job**, eliminating risky simultaneous cutovers.

### 10.1. Never Let Mappers Silently Swallow Anomalous Types

If JSON stores `loyaltyPoints = "150"` as a string while the domain expects `long`, never assume every converter coerces it safely. Inspect types and raise data errors unless an approved conversion rule exists.

### 10.2. Distinguish Unknown Schemas From Missing Documents

An unsupported v3 document is not `404 NOT_FOUND`. If a service encounters v3 or unparseable shapes, emit a dedicated **compatibility/data-quality** error, measure and investigate it—never delete or overwrite the document to “fix an NPE.”

## 11. Illustrative Converter: Preserving Old Fields During Expand

The Java snippet below illustrates transforming **JSON structure** on a valid v1 document with zero I/O.

```java
package com.example.crm.migration;

import com.couchbase.client.java.json.JsonObject;

public final class CustomerV2Converter {

    private CustomerV2Converter() {}

    public static JsonObject convert(JsonObject source) {
        if (!"customer".equals(source.getString("docType"))) {
            throw new IllegalArgumentException(
                    "Invalid customer document type");
        }

        Integer version = source.getInt("schemaVersion");

        if (version != null && version > 2) {
            throw new IllegalArgumentException(
                    "Cannot downgrade future schema");
        }

        if (version != null && version == 2) {
            validateV2(source);
            return source; // No-op; writer does not need to replace.
        }

        String oldName = source.getString("name");
        if (oldName == null || oldName.isBlank()) {
            throw new IllegalArgumentException(
                    "Legacy customer is missing valid name");
        }

        // Illustrative deep-copy via JSON serialization;
        // verify special numeric/custom types on your serializer.
        JsonObject result =
                JsonObject.fromJson(source.toString());

        JsonObject profile = result.getObject("profile");
        if (profile == null) {
            profile = JsonObject.create();
        }

        String existing = profile.getString("displayName");
        if (existing != null && !existing.equals(oldName)) {
            throw new IllegalArgumentException(
                    "Legacy name conflicts with existing profile");
        }

        profile.put("displayName", oldName);
        result.put("profile", profile);

        String email = source.getString("email");
        if (email != null) {
            JsonObject contact = result.getObject("contact");
            if (contact == null) {
                contact = JsonObject.create();
            }

            String current = contact.getString("emailRaw");
            if (current != null && !current.equals(email)) {
                throw new IllegalArgumentException(
                        "Legacy email conflicts with existing contact");
            }

            contact.put("emailRaw", email);
            result.put("contact", contact);
        }

        // Keep legacy name/email during expand phase.
        result.put("schemaVersion", 2);
        validateV2(result);
        return result;
    }

    private static void validateV2(JsonObject document) {
        JsonObject profile = document.getObject("profile");
        if (profile == null
                || profile.getString("displayName") == null
                || profile.getString("displayName").isBlank()) {
            throw new IllegalArgumentException(
                    "V2 is missing profile.displayName");
        }
    }
}
```

**Critical conditions:**

- This example assumes `schemaVersion` is an **integer or missing**. If stored as string `"2"`, SDK getters may throw type errors; jobs must classify and quarantine rather than silently skipping.
- Protect `source.getObject("profile")` in case the field is an array or string; route mistyped data to quarantine rather than coercing arbitrary values.
- If `name` and `profile.displayName` disagree, never pick “whichever”; enforce a source-of-truth policy.
- `JsonObject.fromJson(source.toString())` illustrates cloning simple JSON and does not guarantee preserving every extended numeric representation across all serializers. Deep-diff test specialized payloads.
- **Never delete old fields** during the expand phase so v1 apps do not break if you roll back a deploy.

### 11.1. Single-Document Converters Do Not Need Multi-Document Transactions

Pure JSON conversion is a single-document function. For **one document at a time**, CAS-guarded replace prevents overwriting concurrent updates. Only when splitting a customer into **multiple documents sharing an invariant** must you evaluate multi-document transactions and API support boundaries.

## 12. Backfill Writes With CAS to Preserve Newer Updates

Single-document SDK pattern:

```java
package com.example.crm.migration;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.json.JsonObject;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class CustomerBackfill {

    private final Collection customers;

    public CustomerBackfill(Collection customers) {
        this.customers = customers;
    }

    public void migrateOne(String documentKey) {
        GetResult result = customers.get(documentKey);
        JsonObject current = result.contentAsObject();

        Integer version = current.getInt("schemaVersion");
        if (version != null && version == 2) {
            // Validate shape to catch broken v2, then no-op.
            CustomerV2Converter.convert(current);
            return;
        }

        JsonObject updated =
                CustomerV2Converter.convert(current);

        customers.replace(
                documentKey,
                updated,
                replaceOptions()
                        .cas(result.cas())
                        .preserveExpiry(true));
    }
}
```

**API/version warning:** check `ReplaceOptions.preserveExpiry(true)` and expiry preservation on your exact Couchbase Server and Java SDK versions. If your combination lacks support, pick a tested alternative update path or preserve expiration via an appropriate API. **Never delete `preserveExpiry` and assume TTL stays untouched.**

### 12.1. Why Is CAS Needed?

Timeline:

```text
T1 Backfill: get customer C001, points=150, CAS=A
T2 Application: update points=180, CAS=B
T3 Backfill: replace whole old JSON with points=150, CAS=A
```

With CAS, T3 is rejected instead of overwriting 180 back down to 150. On a CAS mismatch:

1. Record the conflict against the key and migration run.
2. Re-read the **latest document**.
3. Re-run the converter over the new data.
4. Retry with **bounds and backoff**.
5. On repeated conflicts, route the key to a retry queue/quarantine rather than stalling the entire job.

### 12.2. Never Retry With the Same Old Snapshot

Wrong:

```java
for (int i = 0; i < 5; i++) {
    try {
        customers.replace(id, oldUpdatedJson,
                replaceOptions().cas(oldCas));
        break;
    } catch (RuntimeException ignored) {
        // Still reusing oldCas and oldUpdatedJson.
    }
}
```

The right approach is **re-reading and re-converting from fresh state** after verifying the exception is retryable. Never catch every exception indiscriminately: permissions, invalid payloads, and CAS conflicts require distinct handling.

### 12.3. Spring Data `@Version` Also Does Not Replace Shape Validation

`@Version Long` detects stale writes on supported Repository and Template operations. Yet if a v2 mapper drops old fields **before saving**, CAS only confirms “no concurrent writer intervened”—it **does not prove the transformation preserved data**.

That is why migrations facing unfamiliar payloads should inspect raw JSON and run round-trip tests rather than blindly loading a new entity and calling `save`.

## 13. Preserving TTL: Test Expiration Metadata Explicitly

Couchbase documents may carry **expiration/TTL**, such as sessions, verification codes, reservations, or temporary data. If backfills replace documents without preserving expiration, a document meant to expire in 10 minutes can turn permanent or receive an unintended TTL.

### 13.1. Pre- and Post-Migration Expiration Tests

In a test environment:

1. Insert a legacy document with a near-term expiry, e.g., ~10 minutes.
2. Read back its expiration via your version's supported API/metadata and record it pre-migration.
3. Run the backfill.
4. Read expiration back post-migration.
5. Assert expiration was neither cleared nor extended outside policy, allowing tolerance for resolution and processing time.
6. Verify the document actually expires per policy on a matching fixture.

**Never assert exact millisecond equality** when servers or APIs round expiry values or expose coarse resolution.

### 13.2. Documents Can Expire Between Scan and Replace

A key listed by SQL++ at T1 can expire by T2. When `get` returns not found, never `upsert` a document reconstructed from an old snapshot to “fix” it—that **resurrects validly expired data**.

### 13.3. Customer TTLs Differ From Migration Checkpoint Retention

Customer TTL is a business data retention rule. Migration run/checkpoint retention is operational metadata. Never apply the same default expiry to both, and never let checkpoints expire before resumption or audits finish.

## 14. Batched Backfills: Checkpoints, Idempotency, and Restarts

A safe backfill tracks run identity, batches, and counters:

```json
{
  "migrationId": "customer-v1-to-v2",
  "runId": "run-2026-11-25-a",
  "sourceKeyspace": "appdata.crm.customers",
  "targetVersion": 2,
  "status": "RUNNING",
  "lastCheckpoint": "opaque-cursor-or-last-key",
  "scanned": 125850,
  "converted": 125000,
  "skippedAlreadyV2": 2100,
  "quarantined": 17,
  "casConflicts": 312
}
```

Numbers are illustrative; in real reports, define counters so **resuming a batch never double-counts keys**, or expose two distinct metric families: execution attempts vs. unique keys handled.

### 14.1. Recommended Batch Loop

```text
initializeMigrationRun(runId, targetVersion)

for each page of document keys from a stable scan strategy:
    for each key:
        try:
            raw = kv.get(key)
            classify(raw)
            if already valid v2: record SKIPPED
            else:
                converted = convert(raw)
                kv.replace(key, converted, CAS + expiry policy)
                record CONVERTED
        catch CAS conflict:
            bounded re-read/recompute/retry
        catch invalid legacy:
            quarantine key + reason
        catch transient infrastructure:
            retry with backoff / pause batch
    persist checkpoint + batch summary
    emit progress metrics

after scan:
    run catch-up / reconciliation for concurrent writers
    run verification gates
    mark VERIFIED only when gates pass
```

### 14.2. Checkpoints Are Not Proof Every Write Committed

If the process crashes **after replace yet before saving the checkpoint**, resuming may revisit that key. Therefore converters must be **idempotent**, and `already valid v2` must be a safe no-op.

Conversely, writing checkpoints **before replace** lets crashes skip keys permanently. Always persist checkpoints **after** confirmed processing and pair with final catch-up scans to detect gaps.

### 14.3. Proper Pagination Over a Mutating Dataset

Using `OFFSET` in SQL++ while documents change can **skip or duplicate keys** as row positions shift. Prefer key/cursor pagination, persisted inventory manifests, or tool-supported scan/stream APIs.

Even keyset pagination must specify **how newly created/deleted keys and late writes are handled**. Never claim replacing `OFFSET` with `lastKey` produces an immutable snapshot.

## 15. Load Limiting So Migrations Never Topple Production

- Size batches for Couchbase p95 latency and cluster headroom, not just worker RAM.
- Enforce **rate limits, max concurrency, and backpressure**.
- Keep the read–convert–replace window short to minimize CAS conflicts.
- Never run a multi-hour multi-document transaction across an entire backfill.
- Monitor Index/Query Service load during SQL++ inventory; KV reads/writes load the Data Service.
- Bound retries with jitter/backoff and circuit-break/pause when the cluster overloads.
- Watch read/write latency, queue depth, timeouts, conflicts, mutation rate, and error distribution.
- Provide a kill switch that **halts new migration writes** without taking down user-facing traffic.

### 15.1. Multi-Document Migrations Need Different Boundaries

If v1 customers will be **split into separate profile and preference documents** that must exist together, single-key CAS replace is insufficient. Evaluate per-customer transactions or an expand workflow with state markers and reconciliation when atomicity isn't supported across the boundary.

Never wrap millions of customers in one transaction; keep units **small, retryable, and independently verifiable**.

## 16. Handling v1 Writers Running Alongside Migration Jobs

Systems have API pods, scheduled jobs, message consumers, and admin scripts. If an old writer keeps emitting v1 bodies after migration upgraded C001 to v2, it can **wipe out v2 fields via full-document replace** or write fresh v1 documents.

### 16.1. Common Transition Strategies

| Strategy | Benefit | Risk |
| --- | --- | --- |
| Stop writes in maintenance window | Easy snapshots and verification | Downtime / queued backlog |
| Deploy compatible readers/writers first | Minimizes downtime | Must test two data generations |
| Dual-field writes in one document | Old and new apps both read cleanly | Fields drift if writers aren't synchronized |
| Write v2 canonical, v1 reader adapter | Clear single source of truth | Unsupported v1 apps cannot roll back |
| Dual-write across two collections | Supports keyspace moves | Needs transactions/outbox/reconciliation; not auto-atomic |
| CDC/change stream/catch-up | Shrinks lag during online backfill | Requires contracts, checkpoints, and version guards |
| Blue/green keyspaces | Cleaner cutover and restore | Double storage cost and write sync |

Never pick `dual-write` purely because it sounds safe. Two independent `collection.upsert` calls to old and new collections can **commit one side and fail the other**.

### 16.2. Write-Contract Cutoff Gate

Before cutover:

- Identify the **lowest application version** still running.
- Verify every writer honors v2 compatibility.
- Block or upgrade batch scripts touching legacy fields.
- Define handling for writes arriving between final scan and cutover.
- Prepare **catch-up and reconciliation** once writers adopt the new policy.

## 17. Compatibility Testing Between Old and New Releases

Build a matrix:

| Reader | Writer | Document | Expected outcome |
| --- | --- | --- | --- |
| App v1 | App v1 | v1 | Baseline behavior |
| App v2 | App v1 | v1 | v2 reads cleanly with clear validation |
| App v2 | App v2 | v2 | Happy path |
| App v1 | App v2 | v2 with legacy fields | v1 still reads during rollback window |
| App v2 | Backfill | v1 converted to v2 | Zero lost business fields |
| App v1 | Backfill | v2 | Neither crashes nor strips fields if writers aren't blocked |
| App v2 | Unknown v3 | v3 | Rejected; never silently downgraded |
| API pod v2 | Legacy worker | v2 overwritten by old worker | Tests catch regression |
| Admin/export | v2 | v2 | Round-trip preserves fields |
| Reactive reader | Concurrent backfill | v1/v2 | No leaked errors or bad CAS writes |

### 17.1. Rehearse Code Rollbacks Before Cutover

Before cutting over, run an **actual v1 build** against backfilled v2 data. If v1 fails to read or write cleanly, binary rollback is **not viable** even if you still keep old container images.

Classify rehearsal outcomes explicitly:

- **Safe app rollback:** v1 proven for both reading and writing v2 data.
- **Read-only app rollback only.**
- **App rollback unsafe:** requires forward fix or controlled reverse migration.

## 18. Test Automation: Assertions Matter More Than Line Coverage

A converter can hit high branch coverage while corrupting values. Organize tests across:

1. **Parsing/type validation:** missing, null, mistyped, unknown versions.
2. **Business invariants:** tenant, status, points, and displayName remain uncorrupted.
3. **Idempotency:** converting twice leaves the output identical.
4. **Losslessness:** unknown fields, nested arrays/objects, and Unicode survive expand phases.
5. **CAS/concurrency:** concurrent app edits between get and replace.
6. **TTL:** expiry never resets; expired documents never resurrect.
7. **Spring Data mapping:** v2 entities read legacy docs through adapters.
8. **SQL++:** index/scan consistency and inventorying docs missing discriminators.
9. **Resume/retry:** worker crashes after writing before checkpointing.
10. **Backup/restore:** isolated restore, data verification, and app boot.
11. **Cutover/rollback:** feature flag reverts and writer version enforcement.
12. **Security:** tenant isolation and zero data leaks in backups/diagnostics.

**Every critical test must specify fixture, action, injected fault, and expected final state.**

## 19. Unit Testing Converters: Valid v1 Data

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

import com.couchbase.client.java.json.JsonObject;

class CustomerV2ConverterTest {

    @Test
    void convertsLegacyNameWithoutChangingBusinessFields() {
        JsonObject input = JsonObject.create()
                .put("docType", "customer")
                .put("schemaVersion", 1)
                .put("tenantId", "tenant-a")
                .put("name", "Nguyễn Văn An")
                .put("email", "an@example.test")
                .put("loyaltyPoints", 150)
                .put("customAttributes",
                        JsonObject.create()
                                .put("segment", "silver"));

        JsonObject output = CustomerV2Converter.convert(input);

        assertEquals(2, output.getInt("schemaVersion"));
        assertEquals("Nguyễn Văn An",
                output.getObject("profile")
                        .getString("displayName"));
        assertEquals("Nguyễn Văn An",
                output.getString("name"));
        assertEquals("an@example.test",
                output.getObject("contact")
                        .getString("emailRaw"));
        assertEquals(150,
                output.getInt("loyaltyPoints"));
        assertEquals("silver",
                output.getObject("customAttributes")
                        .getString("segment"));
    }

    @Test
    void reRunningConverterIsIdempotent() {
        JsonObject input = JsonObject.create()
                .put("docType", "customer")
                .put("schemaVersion", 1)
                .put("name", "Nguyễn Văn An");

        JsonObject once = CustomerV2Converter.convert(input);
        JsonObject twice = CustomerV2Converter.convert(once);

        assertEquals(once, twice);
    }

    @Test
    void refusesUnsupportedFutureVersion() {
        JsonObject future = JsonObject.create()
                .put("docType", "customer")
                .put("schemaVersion", 3)
                .put("name", "Nguyễn Văn An");

        assertThrows(IllegalArgumentException.class,
                () -> CustomerV2Converter.convert(future));
    }
}
```

This illustrates **test expectations and structure**, not a substitute for running builds against real project dependencies. Property-based testing can also generate random nested fields to prove the converter drops nothing out of scope.

### 19.1. Do Not Assert Only `schemaVersion`

A test checking only `schemaVersion==2` can still pass when `loyaltyPoints` vanished or `tenantId` changed. Assert the **full set of invariants**, not merely a marker proving the job touched the document.

## 20. CAS Integration Test: Writers Must Not Be Overwritten

Simulation:

1. Backfill reads C001 at CAS A with `loyaltyPoints=150`.
2. App updates C001 to `loyaltyPoints=180`, yielding CAS B.
3. Backfill tries `replace` with CAS A.
4. The operation must **detect a stale write** rather than overwriting 180 back to 150.
5. Backfill re-reads B, converts the fresh payload, and retries per policy.
6. Finally C001 holds schema v2 **and** `loyaltyPoints=180`.

### 20.1. CAS Errors Do Not Mean Data Errors

A CAS conflict during online backfill often means live app writers are operating normally. Jobs must distinguish **retryable conflicts** from **invalid documents** or **permission failures**.

### 20.2. Never Run New Entity `save` on Unfamiliar Legacy Documents

If a new Spring Data class omits old fields, full-document `save` drops them. Tests must inspect raw JSON before and after and compare every untouched field—not rely solely on entity getters.

## 21. Crash/Restart Integration Test: Safe Job Resumption

Simulate a 100-key batch:

```text
Keys 1..40 already replaced as v2
Process crashes before writing the new checkpoint
Keys 41..100 not yet processed
```

After restart:

- The job may re-read keys 1..40.
- The v2 converter must **no-op**, avoiding unnecessary writes or CAS churn.
- Keys 41..100 convert per policy.
- Zero customers are duplicated or dropped.
- Final counts reflect **unique keys/outcomes**, never blindly summing raw attempts.
- Checkpoints track progress while **final verification certifies completion**.

### 21.1. Crash After Checkpoint Before Mutation Is a Different Failure

If code writes a checkpoint before mutations truly finish, restarting **skips** unmigrated keys permanently. Always checkpoint **after** confirmed processing, backed by catch-up scanners to surface gaps.

## 22. When Does a Migration Need Multi-Document Transactions?

Not every migration needs transactions. Adding v2 fields **on the same key** is typically well-protected by single-document CAS replace.

However, when splitting:

```text
customer::C001  { profile, preferences }
```

into:

```text
customer::C001   { profileReference }
profile::C001    { ... }
preferences::C001 { ... }
```

and business invariants require all three to coexist/link atomically, evaluate **transactions via SDK `ctx`** or a two-phase workflow with markers and reconciliation where cross-boundary atomicity isn't available.

### 22.1. Never Open One Transaction for an Entire Backfill Campaign

```text
Wrong expectation:
  BEGIN
  migrate 1,000,000 documents
  COMMIT
```

Overly broad transactions trigger timeouts, contention, and metadata bloat; they are not an “undo button” for huge jobs. **Scope transactions to small aggregates**, while the overall job relies on checkpoints, idempotency, and recovery plans.

### 22.2. Transaction Callbacks Can Be Retried

Never write export files, send emails, publish messages, or mutate external databases **inside an SDK transaction callback**. When callbacks retry, external side effects do not roll back. Use outboxes/side-effect orchestration whenever schema changes emit events.

## 23. Distinguish Backups, Exports, Replication, and Audit Logs

| Mechanism | Primary purpose | What must NEVER be assumed |
| --- | --- | --- |
| **Supported Couchbase backup tool** | Stores scoped data/metadata for recovery | Recoverability isn't proven until a restore drill passes |
| **JSON export via `cbexport` or scripts** | Extracts/loads data for analysis or transforms | Not a full backup with CAS, TTL, indexes, and RBAC |
| **XDCR/replication** | Copies changes to another cluster | Bad data or accidental deletes replicate too; not a historical backup |
| **Storage snapshots** | Infrastructure-level recovery points | Consistency must be verified per engine/topology and restore runbook |
| **Application audit/outbox** | Traces business intent, events, and changes | Not a full backup of JSON/keyspaces |
| **Git / release artifacts** | Restores code and config | Does not restore data modified by scripts |
| **Migration journal/checkpoint** | Resume and reconciliation | Does not restore prior JSON bodies unless archived or backed up |

Exporting 500 documents as fixtures **does not prove** 125,000 documents have a restorable backup. And an XDCR replica can faithfully mirror data corrupted by a buggy migration.

## 24. Designing Backups Before Running a Migration

Before the first batch, confirm:

1. **Scope:** which buckets, scopes, and collections are modified, plus sibling collections sharing invariants.
2. **Timing:** backup completes prior to destructive mutations; record timestamps, `runId`, and release tags.
3. **Consistency:** do writers need quiescing, or do you have capture/reconciliation to restore business contracts?
4. **Retention:** retain multiple generations so bad runs never overwrite or purge good backups.
5. **Storage:** sufficient capacity, fault isolation, encryption, least privilege, no exposed passwords.
6. **Metadata coverage:** does your tool/version back up and restore buckets, indexes, scopes/collections, users/roles, cluster settings, and transaction metadata?
7. **Recovery:** passed restore rehearsal in an isolated environment with measured actual RTO?
8. **Post-backup writes:** catch-up/log/replay mechanism ready, or loss accepted within RPO?
9. **Owners and runbooks:** go/no-go approvers, personnel authorized to restore, and incident channels.
10. **Evidence:** backup IDs/paths, counts, sizes, checksums/manifests where supported, and verification logs.

**Backups are only one piece of recovery.** Without a plan for writes occurring after backup time, your rollback plan is incomplete.

## 25. `cbbackupmgr`: Illustrating Backup Repository Setup

Couchbase provides `cbbackupmgr` for backup/restore workflows on supporting versions and editions. Illustrative command structure:

```bash
# ILLUSTRATIVE ENVIRONMENT: inspect --help and docs for your exact version.
# Never store passwords directly in shell history.

cbbackupmgr config \
  --archive /secure-backups/couchbase \
  --repo before-customer-v2

cbbackupmgr backup \
  --archive /secure-backups/couchbase \
  --repo before-customer-v2 \
  --cluster couchbase://source-cluster.example \
  --username "$CB_USER" \
  --password "$CB_PASS"

cbbackupmgr list \
  --archive /secure-backups/couchbase \
  --repo before-customer-v2
```

**Note:** syntax, edition prerequisites, secure credential passing, licensing, include/exclude flags, encryption, schedules, and metadata scope vary across versions. Before production use, check `--help` and official docs for your exact version. These commands **were not executed while authoring this lesson**.

### 25.1. Recording a Specific Backup

After backup succeeds, log at least:

```text
migrationId: customer-v1-to-v2
sourceCluster: source-cluster.example
archive: /secure-backups/couchbase
repository: before-customer-v2
backupTimestamp: <exact timestamp from tool>
toolVersion: <cbbackupmgr version>
sourceServerVersion: <Couchbase Server version>
scope: <buckets / scopes / collections covered>
verifyStatus: RESTORE_DRILL_PENDING
operator: <team or service identity>
```

Never set `verifyStatus=PASSED` solely because `backup` exited 0. Restore into an isolated environment and verify first.

### 25.2. Passwords and Backup Files Are Sensitive Data

`--password "$CB_PASS"` is purely illustrative. In production, account for **secrets managers, version-supported stdin/credential flags, process listings, CI logs, and shell history**. Backups can contain PII and secrets inside stored documents—enforce encryption and strict read/delete controls matching production sensitivity.

## 26. Backup Consistency While Applications Keep Writing

When backups run alongside live writes, documents can be captured at **different points in time** depending on backup mechanics and version features. Never assume a multi-collection backup forms an **application-wide consistent transaction snapshot** unless the tool explicitly guarantees that contract.

Example:

```text
T0: Account A = 100, Account B = 100.
T1: Backup reads Account A.
T2: Business transaction transfers 40 from A to B.
T3: Backup reads Account B.
```

If the backup does not provide the required cross-document snapshot, restored data may need **reconciliation** for multi-document invariants. This timeline illustrates the class of risk to evaluate; verify actual guarantees for your exact backup tool and version.

### 26.1. Mitigating Consistency Risk

- When an **application-consistent recovery point** is required, schedule a maintenance window / write quiesce.
- Without pausing writes, maintain a **journal, change capture, or business-level reconciliation by transfer/order IDs**.
- List every collection that must restore together.
- Ensure backup I/O never pushes production past latency or resource limits.
- Restore and execute invariant checks to prove the backup's real value.

Never write “backup is an ACID snapshot” in a runbook without documentation and test proof.

## 27. Restore Rehearsals: A Backup Only Counts If It Restores

Rehearsals require an **isolated cluster/namespace**—never run test restores directly against production.

Illustrative command structure:

```bash
# Run ONLY on an isolated, approved lab cluster.
# Verify options and target topology for your exact version.

cbbackupmgr restore \
  --archive /secure-backups/couchbase \
  --repo before-customer-v2 \
  --cluster couchbase://restore-lab.example \
  --username "$RESTORE_USER" \
  --password "$RESTORE_PASS"
```

Depending on version, restores may require backup ranges, bucket remapping, target setup, and additional flags. **Never copy this verbatim to production.** Review docs on restored objects, target collisions, permissions, indexes, and metadata scope.

### 27.1. Test Restore Runbook

1. Verify backup source and timestamp.
2. Provision an isolated test target with matching Services, capacity, and compatible version.
3. Verify secrets, RBAC, and archive read permissions.
4. Execute restore with approved flags.
5. Reconcile document counts, key patterns, and schema versions.
6. Check TTL/expiration on verifiable fixtures.
7. Verify indexes, scopes/collections, query readiness, and permissions.
8. Run `@SpringBootTest` / integration tests with the rollback target app version.
9. Verify business invariants against expected fixtures.
10. Record **actual restore duration**, encountered errors, and go/no-go status.
11. Securely purge lab data per security policy.

### 27.2. What Restores Should Never Silently Promise

Never assume backups/restores automatically include:

- All cluster-level settings, certificates, users/roles, and secrets.
- Every index immediately queryable without builds.
- Application-consistent snapshots across buckets while writers stay live.
- Data living outside Couchbase (Kafka, PostgreSQL, object storage).
- Events or commands arriving **after the backup timestamp**.

Verify actual coverage against your **exact tools, versions, and configuration**.

## 28. RPO and RTO: Quantifying Recovery Cost

Two core metrics:

**RPO (Recovery Point Objective):** maximum age of recent data loss tolerable upon recovery, usually expressed in **time**.

**RTO (Recovery Time Objective):** maximum elapsed time permitted to restore service to an acceptable state.

Example:

```text
Backup completes at 09:00.
Migration begins at 09:30.
Critical bug discovered at 10:15.
If restoring the 09:00 backup verbatim:
  Valid changes after 09:00 risk being lost.
```

If RPO permits at most 5 minutes of loss while the backup is 75 minutes old, **a full restore from that backup alone violates RPO** unless viable replay/catch-up exists.

### 28.1. Estimate From Measured Data, Not Guesswork

Sample measured rehearsal:

```text
Fetch archive:        8 min
Provision cluster:   12 min
Restore data:        25 min
Rebuild indexes:     10 min
Verify app:           7 min
Cut over traffic:     5 min
----------------------------
Total:               67 min
```

These are **illustrative timings**, not a Couchbase benchmark. Real RTO includes decision/approval/prep overhead and remediation work—not just the runtime of `cbbackupmgr restore`.

### 28.2. Recovery May Require Forward Replay

To preserve valid post-backup transactions, you typically must:

- Locate a **verified** event, journal, CDC, or write log source.
- Separate mutations caused by the buggy migration from valid business mutations.
- Replay needed mutations with idempotency keys and ordering/sequences.
- Reconcile invariants and external side effects before reopening traffic.

Never blindly replay a log that also contains the buggy migration job's corrupt mutations.

## 29. Three Rollback Tiers: Application, Data Repair, and Full Restore

| Approach | Best suited when | Risks / Conditions |
| --- | --- | --- |
| **Application / feature-flag rollback** | New schema stays compatible with old readers/writers | Old app may strip new fields on write; must test |
| **Forward fix / selective repair** | Broken documents can be pinpointed and repaired accurately | Needs CAS, journals, and verification |
| **Designed reverse migration** | Reliable lossless inverse transform exists | Not every transform is invertible |
| **Restore backup to lab, selectively copy** | Recover pre-bug payloads for affected keys | Must avoid overwriting valid post-backup updates |
| **Production full restore** | Widespread data corruption; RPO/RTO and runbook permit | Risks losing recent writes; requires quiesce/reconciliation |
| **Blue/green switch** | Synced and verified target keyspace exists | Must handle drift, in-flight requests, writer ownership |

**Prefer the least destructive rollback that satisfies recovery goals.** If 50 customers had one v2 field mangled, never reflexively restore the entire bucket and wipe out thousands of valid post-backup orders.

### 29.1. App Rollback Differs From Data Rollback

Rolling back container images v2 → v1 does not revert migrated documents back to v1. If v1 cannot understand v2 documents, rolling back the app can worsen the outage.

### 29.2. Reverse Migrations Can Be Lossy

If v2 split one field or dropped legacy fields, merely “flipping `schemaVersion=1`” **does not restore lost data**. Only backups or journals holding the original source values allow true restoration.

## 30. Recovery Decision Matrix by Incident Type

| Symptom | Preferred action |
| --- | --- |
| A few mistyped legacy docs rejected by converter | Quarantine, leave docs intact, investigate |
| CAS conflicts during backfill | Bounded re-read/recompute/retry |
| Job crashes mid-batch | Resume from checkpoints + idempotent scan |
| App v2 fails reading v1 | Roll back feature flag/compat reader; pause rollout |
| App v1 fails reading v2 | Do not blindly roll back binary; forward-fix or deploy bridge reader |
| Wrong v2 profile while v1 field remains intact | CAS-guarded selective repair from v1 field |
| v1 field already deleted and unrecoverable from v2 | Restore original data to lab; reconcile with journal |
| Mass TTL resets | Stop job; assess expiry/retention repair |
| Wrong bucket/scope/collection | Stop writers; inventory both source and target before touching anything |
| Large-scale data corruption | Declare incident; quiesce writes if needed; prepare restore/replay |
| Query timeouts due to unready indexes | Fix indexes/query plans; do not assume data vanished |
| Wrong results due to index lag | Adjust scan consistency and verify KV/snapshots |
| Backup command succeeded yet restore fails | **NO-GO**; insufficient rollback evidence |
| Valid writes exist post-backup | Do not full-restore without a write-loss/replay plan |

Never dump every error into `catch (Exception) { restoreBackup(); }`. **Restoring is a high-risk operation** and must follow root-cause and impact classification.

## 31. Selective Repair Must Not Overwrite Valid Updates

Suppose the 09:00 backup has C001 `loyaltyPoints=150`. At 09:30 the user validly earns 30 points → 180. At 10:00 migration corrupts `profile.displayName`.

Restoring the **entire document** from backup does:

```text
profile.displayName: fixed properly
loyaltyPoints:       180 -> 150   (VALID UPDATE LOST)
```

A safer evidence-based procedure:

1. Restore the backup into a **lab cluster**.
2. Extract the pre-migration `name` field.
3. Read **current** C001 with CAS.
4. Verify tenant, key, and record history, confirming only the profile field needs repair.
5. Use a supported patch/sub-document mutation or CAS replace to fix **only the affected field**.
6. Assert `loyaltyPoints` stays 180 and TTL stays intact.
7. Log repair `runId`, before/after digests, and approver.

**Never treat backup fields as newer** than live data; backups are evidence of a past point in time.

### 31.1. Sub-Document Mutations Help, Yet Don't Solve Everything

Couchbase sub-document APIs can patch a specific JSON path without replacing the whole document, depending on version and operation. Still enforce **CAS/conditions and validation** whenever users can edit the same field. Never skip concurrency checks just because a patch is small.

## 32. Never Use Backups to Mask Wrong-Keyspace Bugs

Suppose the old app reads:

```text
appdata.crm.customers
```

while the new job was misconfigured to:

```text
appdata._default._default
```

The same key `customer::tenant-a::C001` in two collections represents **two separate documents**.

Before running migration:

- Log and verify **actual bucket, scope, and collection**, not only key prefixes.
- Compare document counts and sample keys across exact source and target.
- Check Spring Data `@Scope`/`@Collection`, `CouchbaseTemplate` config, and SDK `Collection` handles.
- Never auto-create new buckets/collections to “fix not-found” caused by missing permissions or misconfiguration.
- In restore plans, separate **keyspace moves** from **in-place schema changes**.

Moving data locations can be a **distinct migration** from changing JSON shapes, deserving its own `runId`, tests, and rollback plan when risk is high.

## 33. Index Migration and Query Readiness

Moving `name` to `profile.displayName` often requires updating indexes:

```sql
CREATE INDEX ix_customer_profile_display
ON `appdata`.`crm`.`customers` (
    docType,
    profile.displayName
);
```

Never drop the old index immediately while app v1 still queries `name`. Typical sequence:

1. Create the new index and monitor build progress and resources.
2. Verify v2 queries using `EXPLAIN`/query plans.
3. Backfill enough data so the new index covers targets.
4. Canary v2 queries with appropriate scan consistency.
5. Shift read paths and monitor latency and results.
6. Drop the old index only after the rollback window closes and v1 queries stop.

### 33.1. Never Verify Completion With One SQL++ Count

To certify “125,000 v1 documents migrated,” combine:

- Inventory scans grouped by `schemaVersion` **under appropriate scan consistency**.
- Key-based KV sampling.
- Quarantined and skipped key lists.
- Field value/digest invariants.
- Monitoring for **writers still emitting v1 after verification**.

Secondary index lag or one lingering old writer producing v1 can invalidate a pre-cutover count within seconds.

## 34. Backups, Transactions, and ATR Metadata

Couchbase distributed transactions use metadata such as **Active Transaction Records (ATR)** and cleanup processes. Migrations using multi-document transactions must check:

- SDK/Server versions and transaction support for the operations used.
- Permissions on both business keyspaces and metadata/ATR.
- Behavior of in-flight transactions during backup, cutover, or rollback.
- Whether restore is supported cleanly in the target's current state.
- Visibility of committed/staged documents per SDK/Server contract.
- Never delete ATR documents manually to “unblock a migration.”

### 34.1. Quiescing Means More Than Stopping One HTTP Endpoint

When pausing writes for a clean restore or verification point, account for **background jobs, scheduled tasks, stream consumers, admin tools, and sibling services** touching the same bucket/scope/collection.

An app that stopped serving HTTP traffic while a Kafka worker keeps consuming can continue writing v1/v2, skewing snapshots and cutovers.

## 35. Testing Application Rollback Against v2 Data

A rehearsal:

1. Deploy app v2 + compatibility layer in restore-lab.
2. Import/backfill a mixed v1/v2 dataset.
3. Run v2 API happy paths.
4. Toggle feature flags back to v1 read paths.
5. Deploy app v1 or the actual rollback candidate binary.
6. Execute reads and writes against **v2 documents retaining legacy fields**.
7. Verify app v1 does not strip `profile`/`contact` when saving documents.
8. Verify app v2 still reads those documents afterward.
9. Document explicitly whether compatibility is **read-only** or **read-write**.
10. On failure, mark **ROLLBACK_APP_UNSAFE** and block production promotion.

### 35.1. Why “Keeping Old Fields” Is Not Enough

A v1 writer saving full documents from a class lacking `profile` can **overwrite and erase new fields**. Always test **v1 writes**—not just v1 reads—before claiming application rollback is safe.

## 36. Testing Backups and Restores on TTL-Bearing Data

Recovery fixtures should include:

```text
C001: v1, no expiration
C002: v1, short TTL
C003: v2, nested customAttributes
C004: deleted before backup
C005: deleted after backup
C006: updated after backup
```

Questions to verify:

- Do C001 and C003 retain exact contents after restore?
- Does C002 preserve expiry per your backup tool/version contract, or require explicit expiration handling?
- Did C004 stay deleted rather than resurrecting?
- C005 and C006 are post-backup changes; does the runbook handle their delta via replay/repair?
- Are indexes and permissions ready for apps/queries on the target?
- Remember document CAS after restore can **differ** from pre-backup CAS—never reuse stale CAS tokens for mutations.
- Does the restored set match the **backup manifest and scope**?

**Not all backup tools restore TTLs, CAS, and indexes identically.** Know exactly which metadata your tool preserves and design tests or repairs for anything excluded.

## 37. Risks When Running Migrations on Real Sensitive Data

- Backups and exports can hold names, emails, addresses, and sensitive attributes.
- Prefer **synthetic** or anonymized fixtures in shared test suites.
- Isolate restore-lab networking and permissions; never let lab apps send real emails or charge payments.
- Never log raw JSON of failed customer records containing PII.
- Quarantine logs should record **key, reason code, field path, `runId`, and digest** rather than storing raw documents outside secure vaults.
- Enforce encryption, secret management, key rotation, and retention on backups.
- Grant migration/restore accounts least privilege rather than cluster-wide admin rights unless required.
- Verify tenant and keyspace on every record before copying or repairing to prevent **cross-tenant leakage**.

A “successful rollback” that leaks PII in a test environment is still a severe security incident.

## 38. Monitoring During Backfill and Cutover

Metrics to track:

| Metric | Meaning |
| --- | --- |
| `migration_scanned_unique_keys` | Unique keys scanned, never double-counted on resume |
| `migration_converted_total` | Documents actually written as v2 |
| `migration_skipped_v2_total` | Documents already valid v2 |
| `migration_quarantined_total` | Documents unconvertible automatically |
| `migration_cas_conflicts_total` | Contention with concurrent writers |
| `migration_retry_attempts_total` | Retries executed, distinct from unique converted |
| `migration_not_found_total` | Keys gone via delete/expiry or stale scan |
| `migration_invalid_type_total` | Mistyped data errors |
| `migration_verify_mismatch_total` | Invariant or digest mismatches |
| `migration_legacy_writes_detected` | Apps/workers still creating v1 post-cutover |
| `migration_batch_latency_p95` | Batch execution impact |
| `couchbase_kv_error_rate` | Data Service infrastructure errors |
| `couchbase_query_latency_p95` | Query/index readiness |
| `backup_age_hours` | Age of latest backup |
| `restore_drill_last_success` | Outcome of latest restore rehearsal |
| `recovery_estimated_rpo` | Exposure window for post-backup writes |
| `recovery_tested_rto` | Measured restore duration |

### 38.1. Set Stop Criteria Before Starting

Example approval criteria:

- **Any** cross-tenant, balance, or sensitive-data corruption → **STOP**.
- Parse error rate exceeds profiled data baseline → **PAUSE / NO-GO**.
- CAS conflicts surge and degrade app latency → throttle or pause.
- A batch of documents receives wrong TTLs → stop and evaluate selective repair.
- Unverified backup restore drill or unproven app rollback → **NO-GO for destructive cutover**.
- Legacy writers continue emitting v1 past cutoff → keep compatibility active; do not contract.

Specific percentage thresholds must come from your system's **baseline and SLOs**, never copied blindly from lesson examples.

## 39. Fault-Injection Drill: Migration Halts Mid-Run

Repeatable test design:

```text
Input:
  1,000 v1 customers
  50 v2 customers
  10 invalid
  20 customers receiving concurrent updates

Action:
  run backfill through 300 keys
  kill test worker before checkpoint
  restart with same runId/checkpoint policy
  keep app writing concurrently

Assert:
  converter causes zero side effects on replay
  v2 documents are never downgraded
  business fields from concurrent updates survive
  invalid keys sit in quarantine
  TTL policies hold
  job finishes with clear unique-key counts and outcomes
```

Never assert only “job exit code 0.” If 10 invalid documents remain, accurate status is **COMPLETED_WITH_QUARANTINE** or **BLOCKED** per approval rules—never mark `SUCCESS_ALL` prematurely.

## 40. Fault-Injection Drill: Good Backup, Yet Data Rollback Loses Writes

Deliberately construct this scenario:

1. Backup holds C001 `loyaltyPoints=150`.
2. Post-backup, the app validly adds points to `180`.
3. Migration writes wrong `profile.displayName`.
4. Someone proposes restoring the entire document from backup.
5. Tests expose that `loyaltyPoints` would regress to `150`.
6. Update runbook: CAS-guarded selective repair of the profile field, or replay increments from a trusted journal.
7. After repair, assert `loyaltyPoints=180` and accurate `profile.displayName`.
8. Reconcile all affected keys before reopening traffic.

This is a **recovery-plan test**, not a converter test. It demonstrates why **backups are not an undo button** for a live database receiving concurrent writes.

## 41. Fault-Injection Drill: Moving Keyspaces and Dual-Writes

Suppose splitting:

```text
FROM: appdata.crm.customers
TO:   appdata.identity.profiles
```

Required tests:

- Copy customer C001 to target with accurate key and payload mapping.
- Both source and target share `tenantId` and immutable invariants.
- App edits source mid-copy → target catches up rather than staying stale.
- If one write succeeds and the other fails → detection/reconciliation triggers; never assume dual-writes are atomic.
- If using Couchbase transactions across both docs, verify scope/version, metadata/ATR, and operation support.
- Reader cutover waits until target verification and late writes settle.
- Rolling readers back to source requires proof that source **stayed synchronized**; otherwise rollback serves stale data.
- Delete source only after retention windows and verified backups.

### 41.1. Never Set `schemaVersion=2` as a Substitute for Completed Copy

If the target profile is still missing, setting a version marker on the source is insufficient. Use an explicit **migration state mechanism** or transaction protecting source/target, paired with per-key verification.

## 42. Incident Procedure When Migration Corrupts Data

```mermaid
flowchart TD
    A["Detect data mismatch"] --> B["STOP migration writers"]
    B --> C["Scope impact + timeline + runId"]
    C --> D["Preserve evidence, backups, checkpoints, logs"]
    D --> E{"Can writers continue safely?"}
    E -->|"No"| F["Quiesce writes / read-only"]
    E -->|"Yes"| G["Maintain compatibility + canary"]
    F --> H{"Selective repair possible from trusted source?"}
    G --> H
    H -->|"Yes"| I["Selective CAS-safe repair / forward fix"]
    H -->|"No"| J["Restore into lab + assess RPO/RTO"]
    J --> K["Reconcile/replay valid writes"]
    I --> L["Verify invariants + TTL + keyspace"]
    K --> L
    L --> M{"Go / No-go"}
    M -->|"GO"| N["Reopen traffic gradually + monitor"]
    M -->|"NO-GO"| O["Maintain data protection + escalate"]
```

### 42.1. Immediate Actions

1. Activate kill switches to stop **migration writers** and any writer actively corrupting data.
2. Do not delete or sweep documents with untested “fix scripts.”
3. Record **`runId`, start/end timestamps, commit/change windows, key ranges, app release versions, and impacted tenants**.
4. Preserve backups, journals, and diagnostics under strict access policies.
5. Cross-check against trusted sources of truth to classify the corruption.
6. Choose app rollback, selective repair, forward fix, or full restore **based on recent writes and RPO/RTO**.
7. Rehearse the chosen fix in an isolated lab or gated canary.
8. Reopen traffic only once critical invariants and freshness are verified.

### 42.2. Never “Fix” Bugs by Blindly Re-Running the Migration

If the converter logic itself is buggy, re-running can corrupt unaffected documents or cement wrong values as the source of truth. **Stop, audit logic, write tested fixes**, and only then resume.

## 43. Troubleshooting Matrix

| Symptom | Likely cause | Action |
| --- | --- | --- |
| Job reports full count yet app v2 hits NPE | Partial v2 docs; converter lacked validation | Validate shape, quarantine, compat reader |
| Queries miss v0 legacy docs | Query filters `docType` absent on v0 | Expand inventory safely |
| Unknown fields vanish after `save` | Entity mapper drops unmapped fields | Raw JSON round-trip tests, selective patching |
| `loyaltyPoints` drops after backfill | Overwrote stale snapshot | Enforce CAS, re-read on conflict, repair via journal |
| Docs live longer than expected | TTL reset on replace | Check `preserveExpiry` and repair expirations |
| Deleted/expired docs “resurrect” | Job upserted key from stale snapshot | Never upsert from old snapshot; handle not-found |
| `schemaVersion` reverts to v1 | Legacy writer still running | Upgrade/block writer and run catch-up |
| Query counts disagree | Index lag or uncovered scan | Scan consistency, KV sampling, quiesce |
| Backfill skips keys | `OFFSET` on mutating set or bad checkpoint | Keyset/scan strategy + reconciliation |
| Excessive CAS conflicts | Slow batch under heavy writes | Lower concurrency, bounded recompute |
| Cluster latency spikes | Query/index builds or batch overload | Rate limit/pause and watch SLOs |
| Data restores yet app fails to start | Missing indexes, config, RBAC, or Services | Follow restore drill checklist |
| Backup exists yet `restore` fails | Corrupt archive, RBAC, version, or missing target | **NO-GO**; fix runbook and re-drill |
| v1 app rollback strips new fields | v1 full-document save | Read-write compatibility testing |
| Data restore loses recent transactions | Backup older than valid writes | Evaluate RPO, replay, or selective repair |
| Same key holds different data across collections | Wrong keyspace or mapping | Inventory exact bucket/scope/collection |
| CAS tokens fail after restore | Metadata/CAS changed | Re-read CAS; never reuse pre-restore tokens |
| Transaction cleanup fails | ATR metadata permissions or version | Check RBAC/SDK; never manually delete ATRs |
| Lab backup exposes PII | Missing isolation, masking, or RBAC | Secure archives and test environments |

## 44. Pre-Migration Go/No-Go Checklist

### 44.1. Data Profiling

- [ ] Exact keyspaces and relevant document types identified.
- [ ] Inventory covers versions, missing/null/wrong-type fields, tenants, TTLs, and counts.
- [ ] Anonymized golden fixtures exist, including malformed legacy and future versions.
- [ ] Preserved invariants, modified fields, and untouched fields clearly specified.
- [ ] Source-of-truth and quarantine/repair rules approved.

### 44.2. Code and Compatibility

- [ ] New app reads both v1 and v2 documents cleanly.
- [ ] Migration converter is idempotent and fabricates no uninferable data.
- [ ] Zero unknown fields lost during the expand phase.
- [ ] CAS handles concurrent writes with bounded retries.
- [ ] TTL/expiry verified on exact target versions.
- [ ] Spring Data mapping/`@Version` never confused with `schemaVersion`.
- [ ] Rollback app candidate tested for **both reads and writes** against v2 data.
- [ ] Legacy jobs, consumers, and writers fully inventoried.

### 44.3. Backup and Recovery

- [ ] Backup covers exact scope with clear archive, repo, version, and timestamp.
- [ ] Backups protected with encryption, least privilege, and retention.
- [ ] **Restore drill passed on an isolated lab cluster.**
- [ ] Actual RTO measured; RPO accepted or replay plan verified.
- [ ] Indexes, Services, RBAC, TTLs, and app readiness checked post-restore.
- [ ] Selective repair / forward-fix plan ready for localized errors.
- [ ] Full restore runbook covers quiescing, approvals, and post-backup write reconciliation.
- [ ] Never relying on XDCR or JSON exports as sole backup if recovery goals aren't met.

### 44.4. Operations and Cutover

- [ ] Backfill includes rate limits, max concurrency, checkpoints, and a kill switch.
- [ ] Catch-up and final verification account for live writers.
- [ ] Canaries, feature flags, and a defined rollback window exist.
- [ ] Stop criteria cover mismatches, errors, SLO breaches, and legacy writes.
- [ ] Monitoring tracks duplicates, CAS conflicts, quarantines, drift, and backup age.
- [ ] Approvers, maintenance windows, on-call staff, and incident channels assigned.
- [ ] Legacy field contraction **not started** until rollback is proven unnecessary.

## 45. Hands-On Labs

Set up a **test Couchbase** environment at `appdata.crm.customers` without raw production PII.

**Lab 1 — Legacy inventory.** Create v0/v1/v2 docs including missing `schemaVersion`. Write queries counting versions and show how docs lacking `docType` get missed by the sample query.

**Lab 2 — Golden fixtures.** Create 12 fixtures covering null, wrong types, Unicode, extra fields, TTLs, and future versions; specify expected outcomes for each.

**Lab 3 — v1→v2 converter.** Implement a function adding `profile.displayName`/`contact.emailRaw` while preserving `name`/`email` and business fields.

**Lab 4 — Idempotency.** Assert `convert(convert(doc))` equals `convert(doc)` across valid fixtures.

**Lab 5 — Losslessness.** Add nested `customAttributes` unknown to the new entity class; prove the converter never deletes it.

**Lab 6 — CAS concurrency.** After the job calls `get`, have the app update points; job's `replace` with old CAS must fail, then re-read and convert accurately.

**Lab 7 — TTL.** Insert short-TTL docs, run backfill, and verify expiration policy is preserved.

**Lab 8 — Resume.** Crash after a batch write before checkpointing; restart and confirm zero double-conversions or skipped keys.

**Lab 9 — Live writers.** Run v1 and v2 app writers concurrently, catch v1 stripping v2 fields, and fix the compatibility policy.

**Lab 10 — Backup metadata.** Create a backup manifest recording timestamp, source/target, tool version, bucket scope, and RPO.

**Lab 11 — Restore drill.** Back up using a supported tool, restore into a lab, and run Spring Data integration tests.

**Lab 12 — Field preservation.** Use the restore lab to deep-diff pre-migration and v2 docs, allowlisting only permitted additions/changes.

**Lab 13 — Binary rollback.** Deploy app v1 against v2 data, test both reads and writes, and classify rollback as safe, read-only, or unsafe.

**Lab 14 — RPO.** Backup at 09:00, bug at 10:15; calculate the exposure window for lost writes under full restore and design replay.

**Lab 15 — Selective repair.** Backup has `points=150`, live has `points=180`; repair only the broken `displayName` without losing the 30 new points.

**Lab 16 — Keyspace migration.** Copy a subset of customers to `identity.profiles` and build a catch-up test when writers update source mid-copy.

**Lab 17 — SQL++ indexes.** Create indexes for `schemaVersion` and `profile`, inspect `EXPLAIN`, and evaluate `REQUEST_PLUS` and query readiness.

**Lab 18 — Quarantine.** Collect invalid document keys with reason codes without logging raw PII.

**Lab 19 — Stop criteria.** Implement a kill switch triggered by invariant mismatches or TTL resets; practice pause/resume.

**Lab 20 — Recovery rehearsal.** Simulate migration corrupting a field across 50 keys; choose selective repair or full restore and justify via RPO/RTO.

**Lab 21 — Incident report.** Write a runbook covering detection, containment, evidence, recovery, verification, and reopening traffic.

Never run destructive backup/restores, fault injections, or large migrations in production. All labs must use isolated, resettable data sources and scoped permissions.

## 46. Self-Check Questions

1. Why does updating a Java entity not automatically update document schemas in Couchbase?
2. How does `schemaVersion` differ from `@Version`/CAS?
3. Why must you distinguish MISSING, NULL, and mistyped values?
4. Which records does a SQL++ query filtering `docType="customer"` miss?
5. Why shouldn't `name` be split automatically into `firstName`/`lastName` for every customer?
6. Why are golden fixtures from anonymized legacy data necessary?
7. What mathematical property defines an idempotent converter?
8. Why is asserting only `schemaVersion=2` insufficient?
9. How can a converter accidentally drop `customAttributes`?
10. Why use CAS when backfilling data concurrently updated by apps?
11. On a CAS conflict, should you retry the old snapshot or re-read?
12. Why doesn't `@Version Long` prove the converter preserved business semantics?
13. What risk arises if `replace` resets document TTLs?
14. Why shouldn't you upsert a key that expired during scanning?
15. What bug occurs if checkpoints are written prior to mutations?
16. Why does `OFFSET` pagination over a mutating dataset risk skipping keys?
17. Which updates does a final catch-up pass resolve?
18. What is the benefit of deploying compatible readers before backfilling?
19. Why isn't dual-writing across two collections automatically atomic?
20. How can a v1 rollback binary read v2 cleanly yet still corrupt data on writes?
21. Why should contracting/deleting old fields wait until after the rollback window?
22. How do backups differ from JSON exports?
23. Why doesn't XDCR replace historical backups?
24. Does a backup exiting with code 0 prove restoring works?
25. Which data and configs must a restore rehearsal verify?
26. What consistency issue occurs when backing up while writers remain active?
27. How does RPO differ from RTO?
28. With a 09:00 backup and a 10:15 failure, what risks being lost on a full restore?
29. Why can selective repair be safer than restoring whole documents?
30. Should old CAS tokens from before a restore ever be reused?
31. Do backups automatically cover all indexes, RBAC, and secrets?
32. Does a single-document migration always require multi-document transactions?
33. Is migrating one million documents inside a single transaction appropriate?
34. What is the difference between an app rollback and a data rollback?
35. Why doesn't a lossless reverse migration always exist?
36. How do you detect legacy writers still producing v1 post-cutover?
37. When should you declare NO-GO even when happy-path migration tests passed?
38. How do you keep sensitive PII out of backups, restore labs, and logs?
39. When migration drops a field while valid writers keep updating, how do you reconcile?
40. What evidence is required before declaring migration complete and deleting old fields?

## 47. Takeaways

**Testing migrations means testing historical data, not just new code.** A collection can hold multiple document generations, missing fields, wrong types, unexpected TTLs, and JSON written by un-upgraded workers. Inventory the data, define invariants, build golden fixtures, write **idempotent, lossless converters**, and enforce CAS so live updates are never overwritten.

**Only a restorable backup is a trustworthy backup.** Before migrating, document scope, timestamps, retention, security isolation, RPO/RTO, and **restore rehearsals**. Never equate `cbexport`, replication/XDCR, or a zero exit code with guaranteed verbatim recovery. Full restores risk wiping valid post-backup transactions; choose selective repair, forward fixes, or controlled replay where appropriate.

**Application rollbacks do not roll back data.** Revert to an older binary only after testing **both reads and writes against the new schema**. Never strip legacy fields before the rollback window ends, and never call a migration complete merely because the batch cursor reached the end while quarantined docs, legacy writers, or unverified drift remain.

Finally, recovery plans must be **rehearsed in isolated environments** against realistic faults: CAS conflicts, crashes before checkpoints, TTL resets, old apps wiping new fields, restores losing post-backup writes, and wrong keyspaces. A migration meets production standards when backed by **accurate data evidence, safe stop controls, recovery within RPO/RTO, and clear operational ownership**.
